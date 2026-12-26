import Cocoa
import WebKit
// wie App.swift: loadFileURL, offline; Fenster wird nie angezeigt
let a=CommandLine.arguments;let folder=URL(fileURLWithPath:a[1],isDirectory:true);let out=a[2];let map=a[3]
class D:NSObject,WKNavigationDelegate,WKScriptMessageHandler{var w:WKWebView!
 func userContentController(_ u:WKUserContentController,didReceive m:WKScriptMessage){guard let s=m.body as? String else{return}
  if s.hasPrefix("data:"){try? Data(base64Encoded:String(s.split(separator:",")[1]))!.write(to:URL(fileURLWithPath:out));print("PNG",out);exit(0)}else{print(s)}}}
let app=NSApplication.shared;app.setActivationPolicy(.prohibited)
let d=D();let c=WKWebViewConfiguration();c.userContentController.add(d,name:"drift")
let js="""
const L=m=>webkit.messageHandlers.drift.postMessage(String(m));addEventListener('error',e=>L('ERR '+e.message));addEventListener('unhandledrejection',e=>L('REJ '+e.reason));
const ce=console.error,cw=console.warn;console.error=(...x)=>{L('console.error '+x.join(' '))};console.warn=(...x)=>L('warn '+x.join(' '));
localStorage.setItem('drift-1',JSON.stringify({map:\(map)}));const T=performance.now();for(const k of['getImageData','drawImage']){const P=CanvasRenderingContext2D.prototype,o=P[k];P[k]=function(...a){const t=performance.now(),r=o.apply(this,a),e=performance.now()-t;if(e>500)L(k+' '+Math.round(e)+' ms');return r}};for(const k of['linkProgram','getProgramParameter','texImage2D','texSubImage2D']){const P=WebGL2RenderingContext.prototype,o=P[k];P[k]=function(...a){const t=performance.now(),r=o.apply(this,a),e=performance.now()-t;if(e>500)L(k+' '+Math.round(e)+' ms');return r}};const _d=Image.prototype.decode;let n=0;setTimeout(()=>L('t1s '+document.visibilityState+' '+(document.querySelector('#loading')?.textContent)+' hidden='+document.querySelector('#loading')?.hidden),1000);setTimeout(()=>L('t20s hidden='+document.querySelector('#loading')?.hidden+' up='+!!window.__up+' glb='+window.__up?.stats.glb+' conv='+window.__up?.stats.converted),20000);Image.prototype.decode=function(){const i=++n;return _d.call(this).then(x=>{L('decode ok '+i);return x})};
window.requestAnimationFrame=f=>setTimeout(()=>{f(performance.now());if(!window.__x&&window.__r){window.__x=1;const c=document.querySelector('#view');L(location.protocol+' canvas '+c.width+'x'+c.height+(window.__up?' calls '+__up.renderer.info.render.calls+' tri '+__up.renderer.info.render.triangles+' '+JSON.stringify(__up.stats):'')+' ms '+Math.round(performance.now()-T)+' GL '+c.getContext('webgl2').getParameter(37446));L(c.toDataURL('image/png'))}},16);
setInterval(()=>{if(document.querySelector('#loading')?.hidden&&!window.__r){window.__r=1;dispatchEvent(new Event('resize'))}else if(/fehl/.test(document.querySelector('#loading')?.textContent))L('LOAD '+document.querySelector('#loading').textContent)},500);
"""
c.userContentController.addUserScript(WKUserScript(source:js,injectionTime:.atDocumentStart,forMainFrameOnly:true))
c.preferences.inactiveSchedulingPolicy = .none
let act=ProcessInfo.processInfo.beginActivity(options:[.userInitiated,.latencyCritical],reason:"test")
let win=NSWindow(contentRect:NSRect(x:0,y:0,width:852,height:393),styleMask:.borderless,backing:.buffered,defer:true)
let w=WKWebView(frame:NSRect(x:0,y:0,width:852,height:393),configuration:c);win.contentView=w;d.w=w
w.loadFileURL(folder.appendingPathComponent("index.html"),allowingReadAccessTo:folder)
DispatchQueue.main.asyncAfter(deadline:.now()+150){print("TIMEOUT");exit(2)}
app.run()
