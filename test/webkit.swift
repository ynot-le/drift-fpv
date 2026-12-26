// Lädt das Spiel in einer unsichtbaren WKWebView (gleiche Maschine wie auf dem iPhone) und speichert ein Bild.
// Mit Ordner läuft es wie in der App über drift://app/ und ios/SiteSchemeHandler.swift, mit http-Adresse über einen Server.
//   d=$(mktemp -d); cp test/webkit.swift $d/main.swift; swiftc $d/main.swift ios/SiteSchemeHandler.swift -o $d/wk
//   $d/wk site ziel.png [x,y,z,lx,ly,lz] [map=berlin&test&fest]
import Cocoa
import WebKit
let a = CommandLine.arguments, ziel = a[2], punkt = a.count > 3 ? a[3] : "115,43,30,67,36,17"
class D: NSObject, WKScriptMessageHandler {
    func userContentController(_ u: WKUserContentController, didReceive m: WKScriptMessage) {
        guard let s = m.body as? String else { return }
        if s.hasPrefix("data:") { try? Data(base64Encoded: String(s.split(separator: ",")[1]))!.write(to: URL(fileURLWithPath: ziel)); print("BILD", ziel); exit(0) }
        print(s); fflush(stdout)
    }
}
let app = NSApplication.shared; app.setActivationPolicy(.prohibited)
let frage = a.count > 4 ? a[4] : "map=berlin&test&fest", http = a[1].hasPrefix("http")
let d = D(), c = WKWebViewConfiguration(); c.userContentController.add(d, name: "drift")
let dateien = SiteSchemeHandler(root: URL(fileURLWithPath: http ? "." : a[1])); c.setURLSchemeHandler(dateien, forURLScheme: SiteSchemeHandler.scheme)
let js = """
const L=m=>webkit.messageHandlers.drift.postMessage(String(m));addEventListener('error',e=>L('FEHLER '+e.message));addEventListener('unhandledrejection',e=>L('ABGELEHNT '+e.reason));
console.error=(...x)=>L('console.error '+x.join(' '));console.warn=(...x)=>L('console.warn '+x.join(' '));
// unsichtbare Fenster bekommen kein requestAnimationFrame
window.requestAnimationFrame=f=>setTimeout(()=>f(performance.now()),16);
const t0=performance.now();const warten=setInterval(()=>{if(!window.checkFlight)return;clearInterval(warten);L('geladen nach '+Math.round(performance.now()-t0)+' ms');const p=[\(punkt)];kameraTest(p.slice(0,3),p.slice(3),57);
const C=document.querySelector('#view'),o=C.toDataURL.bind(C),R=window.requestAnimationFrame;window.requestAnimationFrame=f=>setTimeout(()=>{window.kameraTest(p.slice(0,3),p.slice(3),57);f(performance.now());if(!window.__x&&checkFlight().grafik.aufrufe){window.__x=1;L(JSON.stringify(checkFlight().grafik));const b=o('image/png');L('GL-Fehler '+C.getContext('webgl2').getError());L(b)}},16)},200);
"""
c.userContentController.addUserScript(WKUserScript(source: js, injectionTime: .atDocumentStart, forMainFrameOnly: true))
c.preferences.inactiveSchedulingPolicy = .none
let akt = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .latencyCritical], reason: "test")
let win = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 852, height: 393), styleMask: .borderless, backing: .buffered, defer: true)
let w = WKWebView(frame: NSRect(x: 0, y: 0, width: 852, height: 393), configuration: c); win.contentView = w
w.load(URLRequest(url: URL(string: (http ? a[1] : "drift://app/index.html") + "?" + frage)!))
DispatchQueue.main.asyncAfter(deadline: .now() + 90) { print("ZEIT ABGELAUFEN"); exit(2) }
app.run()
