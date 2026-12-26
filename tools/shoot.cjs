const http=require('http'),fs=require('fs'),path=require('path'),{chromium}=require('playwright-core');
const mt={'.html':'text/html','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2'};
const srv=http.createServer((q,r)=>{const p=path.join(__dirname,decodeURIComponent(q.url.split('?')[0]));if(!p.startsWith(__dirname)||!fs.existsSync(p)||fs.statSync(p).isDirectory()){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':mt[path.extname(p)]||'application/octet-stream'});fs.createReadStream(p).pipe(r)});
(async()=>{await new Promise(r=>srv.listen(0,'127.0.0.1',r));const port=srv.address().port;
const b=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--use-angle=metal','--enable-gpu']});
const out=[];
try{for(const q of['hoch','handy'])for(const v of['orig','site_base','site_up'])for(const m of['parcours','berlin']){
 const c=await b.newContext({viewport:{width:852,height:393},deviceScaleFactor:3});const p=await c.newPage();const err=[];
 p.on('console',x=>['error','warning'].includes(x.type())&&err.push(x.text().slice(0,300)));p.on('pageerror',e=>err.push('PAGEERR '+e.message));
 await p.addInitScript(q=>{if(q==='hoch'&&!localStorage.getItem('drift-1'))localStorage.setItem('drift-1',JSON.stringify({shadow:true,resolution:120}));
  const P=WebGL2RenderingContext.prototype;window.__d={c:0,t:0,last:null};
  const w=(n,f)=>{const o=P[n];P[n]=function(...a){__d.c++;__d.t+=f(a);return o.apply(this,a)}};
  w('drawElements',a=>a[0]===4?a[1]/3:0);w('drawArrays',a=>a[0]===4?a[2]/3:0);w('drawElementsInstanced',a=>a[1]/3*a[4]);
  const R=window.requestAnimationFrame.bind(window);window.requestAnimationFrame=f=>R(t=>{__d.c=__d.t=0;f(t);if(__d.c)__d.last=[__d.c,__d.t]});},q);
 const t0=Date.now();await p.goto(`http://127.0.0.1:${port}/${v}/index.html?map=${m}&test`);
 await p.waitForFunction(()=>window.checkFlight||/fehlgeschlagen/.test(document.querySelector('#loading').textContent),null,{timeout:60000});const load=Date.now()-t0;
 await p.evaluate(()=>dispatchEvent(new Event('resize')));await p.waitForTimeout(700);
 const info=await p.evaluate(()=>{const c=document.querySelector('#view'),g=c.getContext('webgl2'),e=g.getExtension('WEBGL_debug_renderer_info');return{canvas:[c.width,c.height],draw:__d.last,gl:g.getParameter(e.UNMASKED_RENDERER_WEBGL),place:checkFlight().place,tri:checkFlight().triangles,up:window.__up?.stats,programs:window.__up?.renderer.info.programs.length}});
 await p.screenshot({path:`shots/${v}_${m}_${q}.png`});
 await p.addStyleTag({content:'body>*:not(canvas){visibility:hidden!important}'});await p.screenshot({path:`shots/${v}_${m}_${q}_clean.png`});
 // Flug mit simuliertem RC-Signal
 let fly=null;if(q==='handy'){await p.evaluate(()=>{window.__s=[1024,1300,1024,1500,1024];window.__iv=setInterval(()=>driftSignal(__s,50),20)});await p.waitForTimeout(300);await p.evaluate(()=>document.querySelector('#start').click());await p.waitForTimeout(2500);
  fly=await p.evaluate(()=>{const f=checkFlight();return{mode:f.mode,pos:f.position.map(x=>+x.toFixed(1)),speed:+f.speed.toFixed(1),time:+f.time.toFixed(2),fps:document.querySelector('#fps')?.textContent,draw:__d.last}});await p.screenshot({path:`shots/${v}_${m}_flug.png`});
  // Kartenwechsel
  await p.evaluate(()=>{document.querySelector('#hold').click();document.querySelector('#exit').click()});for(const i of[0,1,2,3,4]){await p.evaluate(i=>document.querySelector(`#spots [data-id="${i}"]`).click(),i);await p.waitForTimeout(400)}fly.switched=await p.evaluate(()=>checkFlight().place)}
 const o={q,v,m,load,...info,fly,err:[...new Set(err)]};out.push(o);console.log(JSON.stringify(o));await c.close()}
}finally{await b.close();srv.close()}
fs.writeFileSync('results.json',JSON.stringify(out,null,1));})().catch(e=>{console.error(e);process.exit(1)});
