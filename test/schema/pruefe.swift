import Cocoa
import WebKit
// Prüft ios/SiteSchemeHandler.swift im echten WebKit. Fenster wird nie angezeigt.
// Aufruf: pruefe <site> <seite> [bild.png] [drift-1-JSON]
let a = CommandLine.arguments
let handler = SiteSchemeHandler(root: URL(fileURLWithPath: a[1], isDirectory: true))
func ram() -> Int {
    var i = task_vm_info_data_t(); var n = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / 4)
    _ = withUnsafeMutablePointer(to: &i) { p in p.withMemoryRebound(to: integer_t.self, capacity: Int(n)) { task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &n) } }
    return Int(i.phys_footprint) >> 20
}
var peak = 0
final class D: NSObject, WKNavigationDelegate, WKScriptMessageHandler {
    var blocked = [String]()
    func webView(_ w: WKWebView, decidePolicyFor n: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let ok = n.request.url.map(SiteSchemeHandler.owns) ?? false
        if !ok { blocked.append(n.request.url?.absoluteString ?? "?"); print("gesperrt", blocked.last!) }
        decisionHandler(ok ? .allow : .cancel)
    }
    func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) { print("NAV", e.localizedDescription) }
    func userContentController(_ u: WKUserContentController, didReceive m: WKScriptMessage) {
        guard let s = m.body as? String else { return }
        if s.hasPrefix("data:") {
            try! Data(base64Encoded: String(s.split(separator: ",")[1]))!.write(to: URL(fileURLWithPath: a[3])); print("Bild", a[3])
        } else if s.hasPrefix("ENDE") {
            DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
                print(s, "| offene Aufgaben:", handler.openTasks, "| RAM-Spitze Handlerprozess:", peak, "MB | gesperrte Navigationen:", self.blocked.count)
                exit(s == "ENDE 0" && handler.openTasks == 0 ? 0 : 1)
            }
        } else { print(s) }
    }
}
setvbuf(stdout, nil, _IOLBF, 0)
let app = NSApplication.shared; app.setActivationPolicy(.prohibited)
let d = D(), c = WKWebViewConfiguration()
c.websiteDataStore = .nonPersistent()
c.preferences.inactiveSchedulingPolicy = .none
c.setURLSchemeHandler(handler, forURLScheme: SiteSchemeHandler.scheme)
c.userContentController.add(d, name: "drift")
var js = """
window.LOG=m=>webkit.messageHandlers.drift.postMessage(String(m));
addEventListener('error',e=>LOG('FEHLER '+(e.message||e.target?.src||e.target?.href)),true);
addEventListener('unhandledrejection',e=>LOG('FEHLER '+e.reason));
{const c=console.error;console.error=(...x)=>LOG('console.error '+x.join(' '))}
"""
if a.count > 4 { js += """
localStorage.setItem('drift-1',JSON.stringify(\(a[4])));
window.requestAnimationFrame=f=>setTimeout(()=>{f(performance.now());if(window.__r===1){window.__r=2;const c=document.querySelector('#view');
LOG(location.href+' '+c.width+'x'+c.height+' geladen nach '+Math.round(performance.now())+' ms');LOG(c.toDataURL('image/png'));LOG('ENDE 0')}},16);
setInterval(()=>{const l=document.querySelector('#loading');if(l?.hidden&&!window.__r){window.__r=1;dispatchEvent(new Event('resize'))}else if(/fehl/i.test(l?.textContent)&&!l.hidden){LOG(l.textContent);LOG('ENDE 1')}},500);
""" }
c.userContentController.addUserScript(WKUserScript(source: js, injectionTime: .atDocumentStart, forMainFrameOnly: true))
let act = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .latencyCritical], reason: "test")
let frame = NSRect(x: 0, y: 0, width: 852, height: 393)
let win = NSWindow(contentRect: frame, styleMask: .borderless, backing: .buffered, defer: true)
let w = WKWebView(frame: frame, configuration: c); win.contentView = w; w.navigationDelegate = d
w.load(URLRequest(url: URL(string: "drift://app/" + a[2])!))
Timer.scheduledTimer(withTimeInterval: 0.02, repeats: true) { _ in peak = max(peak, ram()) }
DispatchQueue.main.asyncAfter(deadline: .now() + 100) { print("ZEIT ABGELAUFEN"); exit(2) }
app.run()
