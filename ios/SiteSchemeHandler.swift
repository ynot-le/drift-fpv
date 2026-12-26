import Foundation
import WebKit

// Liefert den Ordner Site unter drift://app/ aus. Anders als bei file:// bekommt die Seite
// einen echten Ursprung, damit fetch, GLB, HDR und WebGL-Texturen ohne Server funktionieren.
// Start und Stop ruft WebKit auf dem Hauptthread auf. Auch alle Antworten gehen dort hinaus,
// nur das Lesen läuft im Hintergrund. Nach einem Stop wird die Aufgabe nie mehr angesprochen,
// sonst beendet WebKit die App mit einer Ausnahme.
final class SiteSchemeHandler: NSObject, WKURLSchemeHandler {
    static let scheme = "drift"
    static let host = "app"          // Nicht ändern: Bestzeiten im localStorage hängen an drift://app.
    static let start = URL(string: "drift://app/index.html")!
    static let chunk = 1 << 20
    // Nur diese beiden Dateien liefert er aus Dokumente statt aus Site: Flugbuch und Messprotokoll (src/flugbuch.js liest sie).
    static let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    static let flightLog = "flugbuch.jsonl", frameLog = "messung.csv"

    static func owns(_ url: URL) -> Bool {
        url.scheme?.lowercased() == scheme && url.host?.lowercased() == host
    }

    private struct File { let url: URL; let size: Int }
    private let root: URL
    private let rootPath: String
    private let reader = DispatchQueue(label: "drift.site", qos: .userInitiated, attributes: .concurrent)
    private var active = [ObjectIdentifier: WKURLSchemeTask]()   // nur Hauptthread
    var openTasks: Int { active.count }

    init(root: URL) {
        self.root = root
        rootPath = Self.canonical(root) ?? root.resolvingSymlinksInPath().path
    }

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        let id = ObjectIdentifier(task)
        active[id] = task
        let request = task.request
        reader.async { [weak self] in self?.open(request, id) }
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {
        active[ObjectIdentifier(task)] = nil
    }

    // MARK: Anfrage (Hintergrund)

    private func open(_ request: URLRequest, _ id: ObjectIdentifier) {
        let method = request.httpMethod?.uppercased() ?? "GET"
        guard let url = request.url, Self.owns(url) else { return refuse(404, request, id) }
        guard method == "GET" || method == "HEAD" else { return refuse(405, request, id, ["Allow": "GET, HEAD"]) }
        guard let file = locate(url), let handle = try? FileHandle(forReadingFrom: file.url) else {
            return refuse(404, request, id)
        }
        var headers = ["Content-Type": Self.mime(file.url.pathExtension),
                       "Accept-Ranges": "bytes",
                       "Cache-Control": "no-cache",
                       "X-Content-Type-Options": "nosniff"]
        var status = 200
        var part = 0..<file.size
        switch Self.range(request.value(forHTTPHeaderField: "Range"), size: file.size) {
        case .whole: break
        case .part(let r):
            status = 206
            part = r
            headers["Content-Range"] = "bytes \(r.lowerBound)-\(r.upperBound-1)/\(file.size)"
        case .invalid:
            try? handle.close()
            return refuse(416, request, id, ["Content-Range": "bytes */\(file.size)"])
        }
        headers["Content-Length"] = String(part.count)
        let response = HTTPURLResponse(url: url, statusCode: status, httpVersion: "HTTP/1.1", headerFields: headers)!
        do { try handle.seek(toOffset: UInt64(part.lowerBound)) } catch { return fail(error, handle, id) }
        let left = method == "HEAD" ? 0 : part.count
        DispatchQueue.main.async { [weak self] in
            guard let self = self, let task = self.active[id] else { try? handle.close(); return }
            task.didReceive(response)
            self.continueReading(handle, left, id)
        }
    }

    // Immer nur ein Stück im Speicher: erst ausliefern, dann das nächste lesen.
    private func continueReading(_ handle: FileHandle, _ left: Int, _ id: ObjectIdentifier) {
        guard left > 0 else {
            try? handle.close()
            active.removeValue(forKey: id)?.didFinish()
            return
        }
        reader.async { [weak self] in
            autoreleasepool {
                do {
                    guard let data = try handle.read(upToCount: min(Self.chunk, left)), !data.isEmpty else {
                        throw URLError(.cannotDecodeRawData)
                    }
                    DispatchQueue.main.async {
                        guard let self = self, let task = self.active[id] else { try? handle.close(); return }
                        task.didReceive(data)
                        self.continueReading(handle, left - data.count, id)
                    }
                } catch { self?.fail(error, handle, id) }
            }
        }
    }
    private func fail(_ error: Error, _ handle: FileHandle, _ id: ObjectIdentifier) {
        try? handle.close()
        DispatchQueue.main.async { [weak self] in self?.active.removeValue(forKey: id)?.didFailWithError(error) }
    }
    private func refuse(_ status: Int, _ request: URLRequest, _ id: ObjectIdentifier, _ extra: [String: String] = [:]) {
        print("[DRIFT] \(status) \(request.url?.absoluteString ?? "")")
        let headers = extra.merging(["Content-Type": "text/plain; charset=utf-8", "Content-Length": "0"]) { a, _ in a }
        let response = HTTPURLResponse(url: request.url ?? Self.start, statusCode: status, httpVersion: "HTTP/1.1", headerFields: headers)!
        DispatchQueue.main.async { [weak self] in
            guard let task = self?.active.removeValue(forKey: id) else { return }
            task.didReceive(response)
            task.didFinish()
        }
    }

    // MARK: Pfade

    private static func canonical(_ url: URL) -> String? {
        (try? url.resourceValues(forKeys: [.canonicalPathKey]))?.canonicalPath
    }
    // Der Pfad muss nach Auflösung aller Verweise genau dort liegen, wo die URL ihn nennt.
    // Das sperrt .. und Links nach außen und meldet falsche Groß-/Kleinschreibung
    // schon auf dem Mac, nicht erst auf dem iPhone.
    private func locate(_ url: URL) -> File? {
        guard let path = URLComponents(url: url, resolvingAgainstBaseURL: false)?.percentEncodedPath else { return nil }
        var parts = [String]()
        for raw in path.split(separator: "/") {
            guard let part = String(raw).removingPercentEncoding, !part.hasPrefix("."),
                  !part.contains(where: { $0 == "/" || $0 == "\\" || $0 == "\0" }) else { return nil }
            parts.append(part)
        }
        if parts.isEmpty { parts = ["index.html"] }
        let relative = parts.joined(separator: "/")
        let own = relative == Self.flightLog || relative == Self.frameLog
        let file = (own ? Self.documents : root).appendingPathComponent(relative)
        guard own || Self.canonical(file) == rootPath + "/" + relative,
              let info = try? file.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
              info.isRegularFile == true, let size = info.fileSize else { return nil }
        return File(url: file, size: size)
    }

    // MARK: Range und MIME

    enum Span: Equatable { case whole, part(Range<Int>), invalid }
    // Ein einzelner Bereich. Mehrfachbereiche und Unlesbares werden wie erlaubt ganz beantwortet.
    static func range(_ header: String?, size: Int) -> Span {
        guard let header = header?.replacingOccurrences(of: " ", with: "").lowercased(),
              header.hasPrefix("bytes="), !header.contains(",") else { return .whole }
        let ends = header.dropFirst(6).split(separator: "-", omittingEmptySubsequences: false)
        guard ends.count == 2 else { return .whole }
        if ends[0].isEmpty {
            guard let n = Int(ends[1]) else { return .whole }
            return n > 0 && size > 0 ? .part(max(0, size - n)..<size) : .invalid
        }
        guard let first = Int(ends[0]) else { return .whole }
        let last: Int
        if ends[1].isEmpty { last = size - 1 }
        else if let n = Int(ends[1]) {
            guard n >= first else { return .whole }
            last = min(n, size - 1)
        } else { return .whole }
        return first < size ? .part(first..<(last + 1)) : .invalid
    }
    static func mime(_ ext: String) -> String {
        switch ext.lowercased() {
        case "html", "htm": return "text/html; charset=utf-8"
        case "js", "mjs": return "text/javascript; charset=utf-8"
        case "css": return "text/css; charset=utf-8"
        case "json", "map": return "application/json; charset=utf-8"
        case "txt", "md": return "text/plain; charset=utf-8"
        case "wasm": return "application/wasm"
        case "glb": return "model/gltf-binary"
        case "gltf": return "model/gltf+json"
        case "hdr": return "image/vnd.radiance"
        case "exr": return "image/x-exr"
        case "ktx2": return "image/ktx2"
        case "ktx": return "image/ktx"
        case "astc": return "image/astc"
        case "jpg", "jpeg": return "image/jpeg"
        case "png": return "image/png"
        case "webp": return "image/webp"
        case "avif": return "image/avif"
        case "svg": return "image/svg+xml"
        case "woff2": return "font/woff2"
        case "woff": return "font/woff"
        case "mp3": return "audio/mpeg"
        case "m4a": return "audio/mp4"
        case "wav": return "audio/wav"
        case "ogg": return "audio/ogg"
        case "mp4": return "video/mp4"
        default: return "application/octet-stream"
        }
    }
}
