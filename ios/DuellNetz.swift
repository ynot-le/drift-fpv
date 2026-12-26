import Foundation
import Network

// Duell zu zweit ohne Server und ohne Internet: Bonjour im WLAN und im Peer-to-Peer-WLAN, darüber WebSocket über TCP.
// Die Schicht transportiert nur Text, den Inhalt versteht die Seite. Nur Foundation und Network, damit sie auch auf dem Mac
// läuft (Prüfung: test/duell_netz.swift). App.swift reicht "duell;<JSON>" an befehl und gibt melden an window.driftDuell.
// Befehle:   start {id, name, v}   Dienst _driftduell._tcp anbieten (Name = id, TXT i/n/v) und suchen; gleiche id noch einmal: nur Zustand melden
//            verbinden {id}        gefundenes Gerät anwählen (rolle "ruf"); eine bestehende Verbindung endet vorher mit "ersetzt"
//            senden {text}         eine WebSocket-Textnachricht; ohne Verbindung oder über 64 KB still verworfen
//            trennen · stop        Verbindung schließen, Dienst und Suche laufen weiter · alles schließen
// Ereignisse: bereit · geraete {liste} · verbunden {id, name, rolle} · daten {text} · getrennt {grund} · fehler {text}
// getrennt kommt nur für Verbindungen, von denen die Seite weiß (selbst gewählt oder als verbunden gemeldet). Gründe: trennen, stop,
// hintergrund, gegenseite, abgelehnt (Gegenseite schon verbunden), nicht erreichbar, nicht gefunden, zeit, ersetzt, neustart, stau,
// lokales Netz nicht erlaubt, fehler: …
// Solange eine Verbindung steht, ruhen Suche und Ankündigung (geraete meldet dann eine leere Liste), der Dienst nimmt weiter an
// und lehnt zweite Anrufe ab. Nach dem Ende der Verbindung laufen beide wieder, die Geräte finden sich neu.
// Der ganze Zustand lebt auf queue, auch melden kommt dort an. befehl und stop dürfen von jedem Thread kommen.
final class DuellNetz: @unchecked Sendable {
    static let typ = "_driftduell._tcp"
    static let groesste = 65_536                        // Byte je Nachricht
    static let nichtErlaubt = "lokales Netz nicht erlaubt"
    // Je Ereignis ein JSON-Objekt, auch als JavaScript gültig. Vor dem ersten Befehl setzen.
    var melden: ([String]) -> Void = { _ in }

    private struct Geraet: Equatable { let id: String, name: String, v: Int }
    private let queue: DispatchQueue
    private var eigen = "", pilot = "", version = 1
    private var listener: NWListener?
    private var browser: NWBrowser?
    private var hoertZu = false                         // Dienst bereit und gemeldet
    private var ruht = false                            // Suche und Ankündigung ruhen, weil eine Verbindung steht
    private var dienstVerweigert = false, sucheVerweigert = false
    private var letzterFehler = ""
    private var ziele = [String: (endpunkt: NWEndpoint, name: String)]()
    private var liste: [Geraet]?                        // zuletzt gemeldet
    private var verbindung: NWConnection?
    private var rolle = "", gegenId = "", gegenName = ""
    private var offen = false                           // Verbindung bereit
    private var bekannt = false                         // die Seite weiß von ihr
    private var ausstehend = 0                          // Byte, die Network noch nicht abgenommen hat
    private var frist: DispatchWorkItem?

    init(queue: DispatchQueue) { self.queue = queue }

    func befehl(_ json: String) { queue.async { self.ausfuehren(json) } }
    // Alles schließen. Mit grund (App im Hintergrund) bekommt die Seite getrennt, sobald etwas lief, damit sie später neu startet.
    func stop(grund: String? = nil) { queue.async { self.abbauen(grund, sonst: grund) } }
    // Nur für Tests: direkt zu Host und Port wählen, falls Bonjour verweigert wird. Als ws://-Adresse: Mit einer bloßen
    // IP-Adresse als Endpunkt bricht Network den WebSocket-Aufbau ab (ECONNABORTED, am Mac geprüft), Bonjour-Endpunkte gehen.
    func verbindenDirekt(host: String, port: UInt16) {
        queue.async {
            if let c = self.verbindung { self.ende(c, "ersetzt") }
            guard let url = URL(string: "ws://\(host.contains(":") ? "[\(host)]" : host):\(port)/") else { return }
            self.oeffnen(NWConnection(to: .url(url), using: Self.parameter()), rolle: "ruf", id: "", name: "")
        }
    }
    // Nur für Tests: Port des Dienstes, nil ohne laufenden Dienst. Nicht aus melden heraus abfragen.
    var port: UInt16? { queue.sync { hoertZu ? listener?.port?.rawValue : nil } }

    // MARK: Befehle (queue)

    private func ausfuehren(_ json: String) {
        guard let b = (try? JSONSerialization.jsonObject(with: Data(json.utf8))) as? [String: Any], let art = b["art"] as? String else {
            return meldeFehler("Befehl unlesbar")
        }
        switch art {
        case "senden": if let text = b["text"] as? String { senden(text) }
        case "start": starten(b["id"] as? String ?? "", b["name"] as? String ?? "", b["v"] as? Int ?? 1)
        case "verbinden": waehlen(b["id"] as? String ?? "")
        case "trennen": if let c = verbindung { ende(c, "trennen") }
        case "stop": abbauen("stop", sonst: nil)
        default: meldeFehler("unbekannter Befehl: " + art)
        }
    }

    private func starten(_ id: String, _ name: String, _ v: Int) {
        guard Self.gueltig(id) else { return meldeFehler("ungültige id") }
        let wieder = id == eigen
        if !wieder {
            abbauen("neustart", sonst: nil)
            eigen = id; pilot = Self.kuerzen(name); version = (1...99).contains(v) ? v : 1
        } else if Self.kuerzen(name) != pilot {                 // gleiche id, neuer Name: nur den TXT-Eintrag nachziehen
            pilot = Self.kuerzen(name)
            if !ruht { listener?.service = dienst() }           // sonst beim Fortsetzen
        }
        if listener == nil { dienstStarten() }                  // auch nach einem Ausfall
        if browser == nil, !ruht { sucheStarten() }
        if wieder { zustandMelden() }
    }

    private func zustandMelden() {
        if hoertZu { melde(["art": "bereit"]) }
        if dienstVerweigert || sucheVerweigert { melde(["art": "fehler", "text": Self.nichtErlaubt]) }
        liste = liste ?? []
        meldeGeraete()
        if offen { melde(["art": "verbunden", "id": gegenId, "name": gegenName, "rolle": rolle]) }
    }

    private func waehlen(_ id: String) {
        if verbindung != nil, rolle == "ruf", gegenId == id { return }      // dorthin wird schon gewählt
        if let c = verbindung { ende(c, "ersetzt") }
        guard let ziel = ziele[id] else { return melde(["art": "getrennt", "grund": "nicht gefunden"]) }
        oeffnen(NWConnection(to: ziel.endpunkt, using: Self.parameter()), rolle: "ruf", id: id, name: ziel.name)
    }

    private func senden(_ text: String) {
        guard let c = verbindung, offen else { return }
        let daten = Data(text.utf8)
        guard daten.count <= Self.groesste else { return }
        ausstehend += daten.count
        guard ausstehend <= 4 << 20 else { return ende(c, "stau") }       // Gegenseite nimmt seit Langem nichts mehr ab
        let kontext = NWConnection.ContentContext(identifier: "text", metadata: [NWProtocolWebSocket.Metadata(opcode: .text)])
        c.send(content: daten, contentContext: kontext, isComplete: true, completion: .contentProcessed { [weak self, weak c] _ in
            guard let self, let c, self.verbindung === c else { return }
            self.ausstehend -= daten.count
        })
    }

    // Alles schließen. getrennt mit verbindungGrund, wenn die Seite von einer Verbindung weiß, sonst mit sonst, falls etwas lief.
    private func abbauen(_ verbindungGrund: String?, sonst: String?) {
        let lief = listener != nil || browser != nil || verbindung != nil
        var gesagt = false
        if let c = verbindung { gesagt = bekannt && verbindungGrund != nil; ende(c, verbindungGrund, fortsetzen: false) }
        if lief, !gesagt, let sonst { melde(["art": "getrennt", "grund": sonst]) }
        listener?.cancel(); listener = nil
        browser?.cancel(); browser = nil
        eigen = ""; pilot = ""; version = 1; hoertZu = false; ruht = false
        dienstVerweigert = false; sucheVerweigert = false; letzterFehler = ""
        ziele = [:]; liste = nil
    }

    // MARK: Dienst und Suche (queue)

    // TCP ohne Verzögerung und mit Keepalive, darüber WebSocket für die Nachrichtengrenzen. Peer-to-Peer-WLAN erlaubt.
    private static func parameter() -> NWParameters {
        let tcp = NWProtocolTCP.Options()
        tcp.noDelay = true
        tcp.enableKeepalive = true
        tcp.keepaliveIdle = 2; tcp.keepaliveInterval = 1; tcp.keepaliveCount = 3   // stumme Gegenseite nach etwa 5 s erkannt
        tcp.connectionDropTime = 8                      // unbestätigte Daten: nach 8 s aufgeben
        let p = NWParameters(tls: nil, tcp: tcp)
        p.includePeerToPeer = true
        let ws = NWProtocolWebSocket.Options()
        ws.autoReplyPing = true
        ws.maximumMessageSize = groesste                // nur Empfang; größere Rahmen beenden die Verbindung
        p.defaultProtocolStack.applicationProtocols.insert(ws, at: 0)
        return p
    }

    private func dienst() -> NWListener.Service {
        NWListener.Service(name: eigen, type: Self.typ, txtRecord: NWTXTRecord(["i": eigen, "n": pilot, "v": String(version)]))
    }

    private func dienstStarten() {
        do {
            let l = try NWListener(using: Self.parameter())
            l.service = ruht ? nil : dienst()
            l.stateUpdateHandler = { [weak self, weak l] s in
                guard let self, let l, self.listener === l else { return }
                self.dienstZustand(s)
            }
            l.newConnectionHandler = { [weak self, weak l] c in
                // Schon eine aktive Verbindung (vorbereitend oder bereit): die neue ablehnen
                guard let self, let l, self.listener === l, self.verbindung == nil else { return c.cancel() }
                self.oeffnen(c, rolle: "antwort", id: "", name: "")
            }
            listener = l
            l.start(queue: queue)
        } catch {
            meldeFehler("Dienst: \(error)")
        }
    }

    private func dienstZustand(_ s: NWListener.State) {
        switch s {
        case .ready:
            dienstVerweigert = false
            if !hoertZu { hoertZu = true; letzterFehler = ""; melde(["art": "bereit"]) }
        case .waiting(let e):
            hoertZu = false; dienstVerweigert = Self.verweigert(e)
            meldeFehler(e, "Dienst")
        case .failed(let e):
            hoertZu = false; dienstVerweigert = Self.verweigert(e)
            meldeFehler(e, "Dienst")
            listener?.cancel(); listener = nil          // der nächste start versucht es neu
        default: break
        }
    }

    private func sucheStarten() {
        let p = NWParameters()
        p.includePeerToPeer = true
        let b = NWBrowser(for: .bonjourWithTXTRecord(type: Self.typ, domain: nil), using: p)
        b.stateUpdateHandler = { [weak self, weak b] s in
            guard let self, let b, self.browser === b else { return }
            self.sucheZustand(s)
        }
        b.browseResultsChangedHandler = { [weak self, weak b] ergebnisse, _ in
            guard let self, let b, self.browser === b else { return }
            self.gefunden(ergebnisse)
        }
        browser = b
        b.start(queue: queue)
    }

    private func sucheZustand(_ s: NWBrowser.State) {
        switch s {
        case .ready:
            sucheVerweigert = false; letzterFehler = ""
        case .waiting(let e):
            sucheVerweigert = Self.verweigert(e)
            meldeFehler(e, "Suche")
        case .failed(let e):
            sucheVerweigert = Self.verweigert(e)
            meldeFehler(e, "Suche")
            browser?.cancel(); browser = nil
            gefunden([])
        default: break
        }
    }

    // Suchergebnisse ohne das eigene Gerät, nach id sortiert; gemeldet wird nur eine geänderte Liste
    private func gefunden(_ ergebnisse: Set<NWBrowser.Result>) {
        var neu = [String: (endpunkt: NWEndpoint, geraet: Geraet)]()
        for r in ergebnisse {
            guard case .service(let dienstName, _, _, _) = r.endpoint else { continue }
            var txt = NWTXTRecord()
            if case .bonjour(let t) = r.metadata { txt = t }
            let id = txt["i"] ?? dienstName
            guard Self.gueltig(id), id != eigen, dienstName != eigen, neu[id] == nil else { continue }
            neu[id] = (r.endpoint, Geraet(id: id, name: Self.kuerzen(txt["n"] ?? ""), v: Int(txt["v"] ?? "") ?? 0))
        }
        ziele = neu.mapValues { ($0.endpunkt, $0.geraet.name) }
        let jetzt = neu.values.map(\.geraet).sorted { $0.id < $1.id }
        guard jetzt != liste else { return }
        liste = jetzt
        meldeGeraete()
    }

    private func meldeGeraete() {
        melde(["art": "geraete", "liste": (liste ?? []).map { ["id": $0.id, "name": $0.name, "v": $0.v] as [String: Any] }])
    }

    // MARK: Verbindung (queue)

    private func oeffnen(_ c: NWConnection, rolle: String, id: String, name: String) {
        verbindung = c; self.rolle = rolle; gegenId = id; gegenName = name
        offen = false; bekannt = rolle == "ruf"; ausstehend = 0
        c.stateUpdateHandler = { [weak self, weak c] s in
            guard let self, let c, self.verbindung === c else { return }
            self.verbindungZustand(c, s)
        }
        // Nach 10 s ohne Verbindung aufgeben; hält auch eine hängende eingehende nicht ewig fest
        let f = DispatchWorkItem { [weak self, weak c] in
            guard let self, let c, self.verbindung === c, !self.offen else { return }
            self.ende(c, "zeit")
        }
        frist = f
        queue.asyncAfter(deadline: .now() + 10, execute: f)
        c.start(queue: queue)
    }

    private func verbindungZustand(_ c: NWConnection, _ s: NWConnection.State) {
        switch s {
        case .ready:
            guard !offen else { return }
            offen = true; bekannt = true
            frist?.cancel(); frist = nil
            melde(["art": "verbunden", "id": gegenId, "name": gegenName, "rolle": rolle])
            ruhen()
            empfangen(c)
        case .waiting(let e), .failed(let e): ende(c, Self.grund(e, aufbau: !offen))   // nicht warten und später überraschend verbinden
        case .cancelled: ende(c, "abgebrochen")
        default: break
        }
    }

    private func empfangen(_ c: NWConnection) {
        c.receiveMessage { [weak self, weak c] inhalt, kontext, _, fehler in
            guard let self, let c, self.verbindung === c else { return }
            if let fehler { return self.ende(c, Self.grund(fehler, aufbau: false)) }
            let meta = kontext?.protocolMetadata(definition: NWProtocolWebSocket.definition) as? NWProtocolWebSocket.Metadata
            switch meta?.opcode {
            case .text?: self.melde(["art": "daten", "text": String(decoding: inhalt ?? Data(), as: UTF8.self)])
            case .close?, nil: return self.ende(c, "gegenseite")           // Close-Rahmen, oder TCP ohne Rahmen zu Ende
            default: break                                                // Ping, Pong, binär: nichts für die Seite
            }
            self.empfangen(c)
        }
    }

    // Solange eine Verbindung steht, ruhen Suche und Ankündigung: Für sie wechselt das Peer-to-Peer-WLAN laufend den Funkkanal,
    // das gibt Laufzeitspitzen. Der Listener läuft weiter, ein zweiter Anruf wird wie bisher abgelehnt. Ohne start gibt es nichts zu tun.
    private func ruhen() {
        guard !eigen.isEmpty, !ruht else { return }
        ruht = true
        browser?.cancel(); browser = nil
        listener?.service = nil                         // Dienst abmelden, der Port bleibt offen
        ziele = [:]
        if liste?.isEmpty == false { liste = []; meldeGeraete() }   // die Seite soll keine veraltete Liste behalten
    }

    // Nach dem Ende der Verbindung wieder ankündigen und suchen
    private func fortsetzen() {
        guard ruht else { return }
        ruht = false
        if let l = listener { l.service = dienst() } else { dienstStarten() }
        if browser == nil { sucheStarten() }
    }

    // Beendet die aktive Verbindung. Ohne grund oder bei einer eingehenden, die noch nicht gemeldet war, still.
    private func ende(_ c: NWConnection, _ grund: String?, fortsetzen weiter: Bool = true) {
        guard verbindung === c else { return }
        if bekannt, let grund { melde(["art": "getrennt", "grund": grund]) }
        verbindung = nil; offen = false; bekannt = false; ausstehend = 0
        frist?.cancel(); frist = nil
        if weiter { fortsetzen() }
        guard case .ready = c.state else { return c.cancel() }
        // Sauber: Close-Rahmen, dann abbrechen; spätestens nach 1 s
        let meta = NWProtocolWebSocket.Metadata(opcode: .close)
        meta.closeCode = .protocolCode(.normalClosure)
        c.send(content: nil, contentContext: .init(identifier: "zu", metadata: [meta]), isComplete: true, completion: .contentProcessed { _ in c.cancel() })
        queue.asyncAfter(deadline: .now() + 1) { c.cancel() }
    }

    // MARK: Hilfen

    private func melde(_ e: [String: Any]) {
        guard let d = try? JSONSerialization.data(withJSONObject: e, options: [.sortedKeys, .withoutEscapingSlashes]) else { return }
        // U+2028/2029 sind in JSON erlaubt, in älterem JavaScript nicht: maskiert lässt sich der Text direkt in einen Aufruf setzen
        melden([String(decoding: d, as: UTF8.self).replacingOccurrences(of: "\u{2028}", with: "\\u2028").replacingOccurrences(of: "\u{2029}", with: "\\u2029")])
    }

    private func meldeFehler(_ e: NWError, _ wer: String) {
        meldeFehler(Self.verweigert(e) ? Self.nichtErlaubt : "\(wer): \(e)")
    }
    private func meldeFehler(_ text: String) {
        guard text != letzterFehler else { return }        // dieselbe Meldung nicht doppelt hintereinander
        letzterFehler = text
        melde(["art": "fehler", "text": text])
    }

    // Erlaubnis für das lokale Netz verweigert: kDNSServiceErr_PolicyDenied
    private static func verweigert(_ e: NWError) -> Bool {
        if case .dns(let code) = e { return code == -65570 }
        return false
    }

    // aufbau: noch nicht bereit. Schließt die Gegenseite dann, hat sie schon eine Verbindung und lehnt ab.
    private static func grund(_ e: NWError, aufbau: Bool) -> String {
        if verweigert(e) { return nichtErlaubt }
        switch e {
        case .posix(.ECONNRESET), .posix(.ECONNABORTED), .posix(.ENOTCONN), .posix(.EPIPE): return aufbau ? "abgelehnt" : "gegenseite"
        case .posix(.ECONNREFUSED), .posix(.EHOSTUNREACH), .posix(.ENETUNREACH), .posix(.EHOSTDOWN), .posix(.ENETDOWN), .dns: return "nicht erreichbar"
        case .posix(.ETIMEDOUT): return "zeit"
        case .posix(.ECANCELED): return "abgebrochen"
        default: return "fehler: \(e)"
        }
    }

    // 8 bis 16 Hex-Zeichen
    private static func gueltig(_ id: String) -> Bool {
        (8...16).contains(id.utf8.count) && id.utf8.allSatisfy { (48...57).contains($0) || (65...70).contains($0) || (97...102).contains($0) }
    }

    // Pilotname: höchstens 24 Zeichen und 200 Byte (ein TXT-Eintrag darf 255 Byte lang sein)
    private static func kuerzen(_ name: String) -> String {
        var r = "", bytes = 0
        for z in name.prefix(24) {
            bytes += z.utf8.count
            if bytes > 200 { break }
            r.append(z)
        }
        return r
    }
}
