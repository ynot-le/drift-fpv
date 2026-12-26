import UIKit
import WebKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    private let game = Simulator()
    func application(_ application: UIApplication, didFinishLaunchingWithOptions options: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let w = UIWindow(frame: UIScreen.main.bounds)
        w.rootViewController = game
        window = w
        w.makeKeyAndVisible()
        return true
    }
    func applicationDidBecomeActive(_ application: UIApplication) {
        application.isIdleTimerDisabled = true
        game.link.start()
    }
    func applicationWillResignActive(_ application: UIApplication) {
        application.isIdleTimerDisabled = false
        game.suspend()
    }
    // Das Duell endet erst im Hintergrund, nicht schon beim Kontrollzentrum. Die Seite startet beim Zurückkehren selbst neu.
    func applicationDidEnterBackground(_ application: UIApplication) {
        game.duell.stop(grund:"hintergrund")
    }
}

final class Simulator: UIViewController, WKNavigationDelegate, WKScriptMessageHandler {
    let link = ControllerLink()
    // Duell zu zweit (DuellNetz.swift): Befehle kommen als duell;<JSON>, Ereignisse gehen gebündelt an window.driftDuell
    let duell = DuellNetz(queue:DispatchQueue(label:"drift.duell", qos:.userInitiated))
    private var duellPost = [String]()
    private var duellBusy = false
    private let pad = GamepadLink()
    private var web: WKWebView!
    private let site = SiteSchemeHandler(root: Bundle.main.resourceURL!.appendingPathComponent("Site",isDirectory:true))
    private var busy = false
    private var inputStatus = ""
    private var padStatus = ""
    private var clock: Taktprobe?
    private var triggers: Ausloeser?
    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }
    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge { .all }

    override func loadView() {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.userContentController.add(self, name:"drift")
        config.setURLSchemeHandler(site, forURLScheme:SiteSchemeHandler.scheme)
        web = WKWebView(frame:.zero,configuration:config)
        web.navigationDelegate = self
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.scrollView.bounces = false
        web.isOpaque = false
        web.backgroundColor = .black
        view = web
        // Ein verbundenes Gamepad hat Vorrang: Werte und Abbrüche der RC-N1-Suche (alle 6 s) kommen dann nicht durch
        link.onSample = { [weak self] sample, hz in
            guard let self = self, !self.pad.connected else { return }
            self.signal(sample, hz)
        }
        pad.onSample = { [weak self] sample, hz in self?.signal(sample, hz) }
        link.onStatus = { [weak self] message in
            self?.inputStatus = message
            self?.showStatus()
        }
        pad.onStatus = { [weak self] message in
            self?.padStatus = message
            self?.showStatus()
        }
        duell.melden = { [weak self] events in DispatchQueue.main.async { self?.duellMelden(events) } }
        loadSimulator()
        let arguments = ProcessInfo.processInfo.arguments
        guard arguments.contains("--takt") else { return }
        if arguments.contains("--ausloeser") { triggers = Ausloeser(ansicht: web) { [weak self] in self?.record($0) } }
        clock = Taktprobe { [weak self] gpu, cpu in
            self?.record(String(format:"messung;takt;gpu;%.3f;cpu;%.3f", gpu, cpu))
            self?.triggers?.wert(gpu)
        }
    }
    // Nur für Messungen per Kabel: Das Startargument --seite "map=berlin&test&messlauf=verlauf" hängt Parameter an die Startseite
    private var page: URL {
        let arguments = ProcessInfo.processInfo.arguments
        guard let i = arguments.firstIndex(of:"--seite"), i+1 < arguments.count,
              var parts = URLComponents(url:SiteSchemeHandler.start,resolvingAgainstBaseURL:false) else { return SiteSchemeHandler.start }
        parts.query = arguments[i+1]
        return parts.url ?? SiteSchemeHandler.start
    }
    private func loadSimulator() {
        web.load(URLRequest(url:page))
    }
    private func signal(_ sample: [Int]?, _ hz: Int) {
        guard !busy || sample == nil else { return }
        busy = true
        let values = sample.map { "[" + $0.map(String.init).joined(separator:",") + "]" } ?? "null"
        web.evaluateJavaScript("window.driftSignal?.(\(values),\(hz))") { [weak self] _,_ in self?.busy = false }
    }
    private func showStatus() {
        web.callAsyncJavaScript("window.driftStatus?.(statusText)", arguments:["statusText":padStatus.isEmpty ? inputStatus : padStatus], in:nil, in:.page, completionHandler:nil)
    }
    // Anders als bei driftSignal geht kein Ereignis verloren: Solange ein Aufruf läuft, wird gesammelt, danach kommt der Rest in einem Aufruf.
    private func duellMelden(_ events: [String]) {
        duellPost += events
        guard !duellBusy, !duellPost.isEmpty, let web = web else { return }
        duellBusy = true
        let call = "window.driftDuell?.([" + duellPost.joined(separator:",") + "])"
        duellPost.removeAll()
        web.evaluateJavaScript(call) { [weak self] _,_ in
            self?.duellBusy = false
            self?.duellMelden([])
        }
    }
    func suspend() {
        link.stop()
        web?.evaluateJavaScript("window.dispatchEvent(new Event('blur'))")
    }
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, let text = message.body as? String else { return }
        if text == "ready" { showStatus() } else if text.hasPrefix("messung;") { record(text) } else if text.hasPrefix("bild;") { savePicture(text) } else if text.hasPrefix("flug;") { logFlight(String(text.dropFirst(5))) } else if text.hasPrefix("duell;") { duell.befehl(String(text.dropFirst(6))) }
    }
    // Flugbuch (src/flugbuch.js): je Flugabschnitt eine Zeile JSON, nur angehängt, nie geändert. Die Seite liest die Datei über SiteSchemeHandler.
    private func logFlight(_ json: String) {
        guard json.utf8.count < 2_000, !json.contains(where:\.isNewline), (try? JSONSerialization.jsonObject(with:Data(json.utf8))) is [String: Any] else { return }
        append(json + "\n", to:SiteSchemeHandler.flightLog)
    }
    private func append(_ text: String, to name: String, limit: Int = .max) {
        let file = SiteSchemeHandler.documents.appendingPathComponent(name)
        guard ((try? file.resourceValues(forKeys:[.fileSizeKey]).fileSize) ?? 0) < limit, let out = OutputStream(url:file,append:true) else { return }
        out.open(); defer { out.close() }
        let bytes = [UInt8](text.utf8); out.write(bytes,maxLength:bytes.count)
    }
    // Bild aus dem Messlauf "bilder" (web/messlauf.js): bild;<name>;<JPEG als Base64> nach Dokumente/bild_<name>.jpg
    private func savePicture(_ text: String) {
        let parts = text.split(separator:";", maxSplits:2); guard parts.count == 3, let data = Data(base64Encoded:String(parts[2])) else { return }
        let name = parts[1].filter { $0.isLetter || $0.isNumber }
        try? data.write(to:SiteSchemeHandler.documents.appendingPathComponent("bild_\(name).jpg"))
    }
    // Messprotokoll für den Gerätetest: Zeit, Werte aus dem Spiel, Wärmestufe 0 bis 3, Stromsparmodus, Akku. Höchstens 2 MB.
    private func record(_ line: String) {
        UIDevice.current.isBatteryMonitoringEnabled = true
        let info = ProcessInfo.processInfo
        append("\(ISO8601DateFormatter().string(from:Date()));\(line.dropFirst(8));\(info.thermalState.rawValue);\(info.isLowPowerModeEnabled ? 1 : 0);\(Int(UIDevice.current.batteryLevel * 100))\n", to:SiteSchemeHandler.frameLog, limit:2_000_000)
    }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        // Die neu geladene Seite kennt das Duell nicht mehr: still abbauen, sie startet es selbst neu
        duell.stop(); duellPost.removeAll()
        loadSimulator()
    }
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = navigationAction.request.url else { decisionHandler(.cancel); return }
        if SiteSchemeHandler.owns(url) {
            decisionHandler(.allow)
        } else {
            if url.absoluteString == "https://www.openstreetmap.org/copyright" { UIApplication.shared.open(url) }
            decisionHandler(.cancel)
        }
    }
}
