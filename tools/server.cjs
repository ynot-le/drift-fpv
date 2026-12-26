// Kleiner Server nur für diesen Rechner. node tools/server.cjs [port] [ordner]; auch als Modul.
const http = require('http'), fs = require('fs'), path = require('path');
const typ = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.woff2': 'font/woff2', '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.glb': 'model/gltf-binary', '.hdr': 'image/vnd.radiance' };
const server = (ordner, port = 0) => new Promise(ok => {
  const basis = path.resolve(ordner);
  const s = http.createServer((q, r) => {
    let p; try { p = path.join(basis, decodeURIComponent(q.url.split('?')[0])); } catch { r.writeHead(400); return r.end(); }
    if (p.endsWith(path.sep)) p += 'index.html';
    if (!p.startsWith(basis + path.sep) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { 'content-type': typ[path.extname(p)] || 'application/octet-stream', 'cache-control': 'no-cache' });
    fs.createReadStream(p).pipe(r);
  });
  s.listen(port, '127.0.0.1', () => ok(s));
});
module.exports = { server };
if (require.main === module) server(process.argv[3] || path.join(__dirname, '../site'), +process.argv[2] || 4173)
  .then(s => console.log(`http://127.0.0.1:${s.address().port}/index.html?map=berlin`));
