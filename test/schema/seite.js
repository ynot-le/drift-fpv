import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
let bad = 0;
const ok = (n, v, x = '') => { if (!v) bad++; LOG((v ? 'ok     ' : 'FALSCH ') + n + (x === '' ? '' : ' · ' + x)); };
const st = async (u, o) => { try { return (await fetch(u, o)).status } catch (e) { return e.name } };
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
async function lauf() {
  const e = await (await fetch('erwartet.json')).json();
  ok('Ursprung', location.origin === 'drift://app', location.origin + ' · secure=' + isSecureContext);
  for (const [f, m] of Object.entries(e.mime)) {
    const r = await fetch(f); const n = (await r.arrayBuffer()).byteLength;
    ok('MIME ' + f, r.status === 200 && r.ok && r.headers.get('content-type') === m && n === +r.headers.get('content-length'), r.status + ' ' + r.headers.get('content-type') + ' ' + n + ' B');
  }
  // große Datei am Stück, Inhalt blockweise gegen die erwartete Summe
  let t = performance.now(), r = (await fetch('gross.bin')).body.getReader(), n = 0, sum = 0;
  for (;;) { const { done, value } = await r.read(); if (done) break; n += value.length; for (let i = 0; i < value.length; i += 1) sum = (sum + value[i]) >>> 0 }
  ok('Große Datei gestreamt', n === e.gross && sum === e.summe, (n / 1e6).toFixed(0) + ' MB in ' + Math.round(performance.now() - t) + ' ms');
  t = performance.now();
  const b = await (await fetch('gross.bin')).arrayBuffer();
  const ms = Math.round(performance.now() - t);
  ok('Große Datei als arrayBuffer', b.byteLength === e.gross && (!crypto.subtle || hex(await crypto.subtle.digest('SHA-256', b)) === e.sha), ms + ' ms, SHA-256 ' + (crypto.subtle ? 'geprüft' : 'nicht verfügbar'));
  // Range
  const rg = async (h, s, len, cr) => { const r = await fetch('gross.bin', { headers: { Range: h }, cache: 'no-store' }), d = new Uint8Array(await r.arrayBuffer()); ok('Range ' + h, r.status === s && d.length === len && r.headers.get('content-range') === cr, r.status + ' ' + d.length + ' B ' + r.headers.get('content-range')); return d };
  const d = await rg('bytes=5000000-5000009', 206, 10, `bytes 5000000-5000009/${e.gross}`);
  ok('Range-Inhalt', hex(d) === hex(b.slice(5000000, 5000010)));
  const z = await rg('bytes=-7', 206, 7, `bytes ${e.gross - 7}-${e.gross - 1}/${e.gross}`);
  ok('Range-Ende-Inhalt', hex(z) === hex(b.slice(-7)));
  await rg(`bytes=${e.gross - 3}-`, 206, 3, `bytes ${e.gross - 3}-${e.gross - 1}/${e.gross}`);
  await rg(`bytes=${e.gross}-`, 416, 0, `bytes */${e.gross}`);
  ok('HEAD', await st('gross.bin', { method: 'HEAD' }) === 200);
  ok('POST abgelehnt', await st('gross.bin', { method: 'POST', body: 'x' }) === 405);
  // Pfade
  for (const u of ['fehlt.glb', '%2e%2e/geheim.txt', '..%2fgeheim.txt', '%2e%2e%2fgeheim.txt', 'licenses/..%2f..%2fgeheim.txt', '..%5cgeheim.txt', 'link.txt', 'linkordner/geheim.txt', '.versteckt', 'UI.css', 'licenses', 'ui.css%00.js', '/%2fetc%2fpasswd', 'drift://app//etc/passwd'])
    ok('404 ' + u, await st(u) === 404);
  const fremd = await st('drift://anders/ui.css'); ok('Fremder Host', fremd !== 200, fremd);
  const datei = await st('file:///etc/hosts'); ok('file:// gesperrt', datei !== 200, datei);
  ok('Abfrage und Umlaut', await st('ui.css?v=2') === 200 && await st('Gr%C3%BC%C3%9Fe%20a.txt') === 200);
  ok('Leere Datei', (await (await fetch('leer.txt')).text()) === '');
  // Abbrüche zu vielen Zeitpunkten, dazu 200 gleichzeitige kleine Dateien
  let ab = 0;
  await Promise.all(Array.from({ length: 60 }, async (_, i) => { const c = new AbortController(); setTimeout(() => c.abort(), i * 7); try { await (await fetch('gross.bin?' + i, { signal: c.signal, cache: 'no-store' })).arrayBuffer() } catch { ab++ } }));
  ok('60 Abbrüche überstanden', ab > 40, ab + ' abgebrochen');
  t = performance.now();
  const v = await Promise.all(Array.from({ length: 200 }, async (_, i) => (await (await fetch('ui.css?' + i)).text()).length));
  ok('200 parallele Dateien', v.every(x => x === v[0] && x > 0), Math.round(performance.now() - t) + ' ms');
  // Three.js: GLB mit Bild, HDR, JPEG in WebGL, danach Pixel lesbar
  const g = await new GLTFLoader().loadAsync('probe.glb'); let m; g.scene.traverse(o => { if (o.isMesh) m = o });
  ok('GLB über GLTFLoader', m && m.geometry.attributes.position.count === 3 && m.material.map?.image.width === 64, 'Textur ' + m?.material.map?.image.width + ' px');
  const h = await new HDRLoader().loadAsync('probe.hdr');
  ok('HDR über HDRLoader', h.image.width === 64 && Math.abs(THREE.DataUtils.fromHalfFloat(h.image.data[0]) - 4) < .1, 'erster Wert ' + THREE.DataUtils.fromHalfFloat(h.image.data[0]));
  const tex = await new THREE.TextureLoader().loadAsync('probe.jpg'); tex.colorSpace = THREE.SRGBColorSpace;
  const R = new THREE.WebGLRenderer({ preserveDrawingBuffer: true }); R.setSize(64, 64); const s = new THREE.Scene(); s.background = tex;
  R.render(s, new THREE.PerspectiveCamera()); const gl = R.getContext(), px = new Uint8Array(4); gl.readPixels(9, 9, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
  ok('JPEG als WebGL-Textur', tex.image.width === 4096 && px[0] > 150 && px[2] < 90 && gl.getError() === 0, [...px].join(','));
  const cv = document.createElement('canvas'); cv.width = cv.height = 4; const x = cv.getContext('2d'); x.drawImage(tex.image, 0, 0, 4, 4);
  ok('Bild im 2D-Canvas lesbar', x.getImageData(0, 0, 1, 1).data[0] > 150);
  // Worker, WASM, Schrift, Speicher
  const wk = new Worker(URL.createObjectURL(new Blob(["onmessage=async e=>{try{postMessage((await fetch(e.data)).status)}catch(x){postMessage(x.name)}}"], { type: 'text/javascript' })));
  ok('Blob-Worker mit fetch', await new Promise(r => { wk.onmessage = e => r(e.data); wk.postMessage('drift://app/ui.css') }) === 200);
  ok('WASM-Streaming', !!(await WebAssembly.instantiateStreaming(fetch('leer.wasm'))).instance);
  const f = new FontFace('T', 'url(inter.woff2)'); await f.load(); ok('Schrift', f.status === 'loaded');
  ok('localStorage', localStorage.getItem('p') === 'da', 'nach Neuladen erhalten');
  // Navigation nach außen muss der Delegate sperren
  location.href = 'https://example.invalid/'; await new Promise(r => setTimeout(r, 300));
  location.href = 'file:///etc/hosts'; await new Promise(r => setTimeout(r, 300));
  LOG('ENDE ' + bad);
}
// Erster Aufruf: mitten in einer großen Übertragung neu laden, muss WebKit sauber abbrechen.
if (!localStorage.getItem('p')) { localStorage.setItem('p', 'da'); for (let i = 0; i < 6; i++) fetch('gross.bin?r' + i); setTimeout(() => location.reload(), 60) }
else lauf().catch(e => { LOG('FEHLER ' + e.stack); LOG('ENDE 99') });
