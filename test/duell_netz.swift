// Prüft ios/DuellNetz.swift auf dem Mac, ohne iPhone: zwei Instanzen finden sich per Bonjour (sonst direkt über 127.0.0.1),
// verbinden sich und lassen dabei Suche und Ankündigung ruhen, tauschen je 2000 Nachrichten gleichzeitig, messen die Laufzeit,
// lehnen eine zweite Verbindung ab, trennen, finden sich wieder und räumen auf.
//   d=$(mktemp -d); swiftc -O ios/DuellNetz.swift test/duell_netz.swift -o $d/duell_netz && $d/duell_netz
// Jede Prüfung eine Zeile OK oder FEHLER, am Ende ERGEBNIS. Exit-Code 1 bei Fehlern, nach 28 s harter Abbruch.
// DUELL_WEG=direkt $d/duell_netz prüft den Weg ohne Bonjour, auch wenn der Mac Bonjour erlaubt.
import Foundation
import Network

// Eine Instanz von DuellNetz mit dem Protokoll ihrer Ereignisse
final class Geraet: @unchecked Sendable {
    let netz: DuellNetz, id: String, name: String
    let rtt = DispatchSemaphore(value: 0)
    private let sperre = NSLock()
    private var log = [[String: Any]](), roh = [String]()
    private var zurueck = false

    init(_ kuerzel: String, name: String) {
        self.name = name
        id = String(format: "%016llx", UInt64.random(in: 1...UInt64.max))
        netz = DuellNetz(queue: DispatchQueue(label: "duell.test." + kuerzel))
        netz.melden = { [unowned self] ereignisse in self.aufnehmen(ereignisse) }
    }
    private func aufnehmen(_ ereignisse: [String]) {
        for e in ereignisse {
            let o = (try? JSONSerialization.jsonObject(with: Data(e.utf8))) as? [String: Any] ?? ["art": "unlesbar"]
            sperre.lock(); log.append(o); roh.append(e); let echo = zurueck; sperre.unlock()
            // Laufzeitmessung: die Gegenseite schickt "rtt:…" sofort zurück, der Absender gibt das Signal
            guard o["art"] as? String == "daten", let t = o["text"] as? String, t.hasPrefix("rtt:") else { continue }
            if echo { senden(t) } else { rtt.signal() }
        }
    }
    func befehl(_ o: [String: Any]) { netz.befehl(String(decoding: try! JSONSerialization.data(withJSONObject: o), as: UTF8.self)) }
    func senden(_ text: String) { befehl(["art": "senden", "text": text]) }
    func echo(_ an: Bool) { sperre.lock(); zurueck = an; sperre.unlock() }

    var stand: Int { sperre.lock(); defer { sperre.unlock() }; return log.count }
    var rohe: [String] { sperre.lock(); defer { sperre.unlock() }; return roh }
    func ereignisse(ab: Int = 0) -> [[String: Any]] { sperre.lock(); defer { sperre.unlock() }; return Array(log[min(ab, log.count)...]) }
    func arten(ab: Int = 0) -> [String] { ereignisse(ab: ab).map { $0["art"] as? String ?? "?" } }
    func anzahl(_ art: String, ab: Int = 0) -> Int { arten(ab: ab).filter { $0 == art }.count }
    func letztes(_ art: String, ab: Int = 0) -> [String: Any]? { ereignisse(ab: ab).last { $0["art"] as? String == art } }
    func grund(ab: Int = 0) -> String { letztes("getrennt", ab: ab)?["grund"] as? String ?? "–" }
    func daten(ab: Int) -> [String] { ereignisse(ab: ab).compactMap { $0["art"] as? String == "daten" ? $0["text"] as? String : nil } }
    func eintrag(_ id: String) -> [String: Any]? { (letztes("geraete")?["liste"] as? [[String: Any]] ?? []).first { $0["id"] as? String == id } }
    func sahJe(_ id: String) -> Bool { ereignisse().contains { ($0["liste"] as? [[String: Any]] ?? []).contains { $0["id"] as? String == id } } }
    var fehlertexte: [String] { ereignisse().compactMap { $0["art"] as? String == "fehler" ? $0["text"] as? String : nil } }
    // Ruhende Suche: die zuletzt gemeldete Liste ist leer (oder es kam nie eine)
    var listeLeer: Bool { (letztes("geraete")?["liste"] as? [Any])?.isEmpty ?? true }
    // Gemeldete Listen mit Geräten nach dem ersten verbunden ab der Marke ab und vor der Marke bis; nil ohne verbunden
    func volleListen(ab: Int, bis: Int) -> Int? {
        let e = Array(ereignisse(ab: ab).prefix(max(0, bis - ab)))
        guard let i = e.firstIndex(where: { $0["art"] as? String == "verbunden" }) else { return nil }
        return e[(i + 1)...].filter { $0["art"] as? String == "geraete" && !(($0["liste"] as? [Any])?.isEmpty ?? true) }.count
    }
}

// Eigene Bonjour-Suche neben den Instanzen: sieht, wer sich gerade ankündigt
final class Zuschauer: @unchecked Sendable {
    private let sperre = NSLock()
    private var namen = Set<String>()
    private let suche = NWBrowser(for: .bonjour(type: DuellNetz.typ, domain: nil), using: NWParameters())
    init() {
        suche.browseResultsChangedHandler = { [weak self] ergebnisse, _ in
            let jetzt = Set(ergebnisse.compactMap { r -> String? in
                if case .service(let name, _, _, _) = r.endpoint { return name }
                return nil
            })
            guard let self else { return }
            self.sperre.lock(); self.namen = jetzt; self.sperre.unlock()
        }
        suche.start(queue: DispatchQueue(label: "duell.test.zuschauer"))
    }
    func sieht(_ id: String) -> Bool { sperre.lock(); defer { sperre.unlock() }; return namen.contains(id) }
}

let zaehler = NSLock()
nonisolated(unsafe) var ok = 0, fehler = 0

func pruefe(_ bedingung: Bool, _ text: String, _ sonst: @autoclosure () -> String = "") {
    zaehler.lock(); if bedingung { ok += 1 } else { fehler += 1 }; zaehler.unlock()
    let mehr = bedingung ? "" : sonst()
    print((bedingung ? "OK " : "FEHLER ") + text + (mehr.isEmpty ? "" : " – " + mehr))
    fflush(stdout)
}
func ergebnis() -> Never {
    zaehler.lock(); let o = ok, f = fehler; zaehler.unlock()
    print("ERGEBNIS: \(o) OK, \(f) FEHLER")
    fflush(stdout)
    exit(f == 0 ? 0 : 1)
}
func warte(_ sekunden: Double, _ bis: () -> Bool) -> Bool {
    let ende = Date().addingTimeInterval(sekunden)
    while Date() < ende { if bis() { return true }; usleep(2_000) }
    return bis()
}
func ms(_ seit: Date) -> Int { Int((Date().timeIntervalSince(seit) * 1000).rounded()) }

// ~200 Byte wie ein Zustandspaket, mit allem, was beim Einbetten in JSON und JavaScript schiefgehen kann
func nachricht(_ von: String, _ i: Int) -> String {
    var s = "\(von)\(i)|Grüße aus Köln: „Drift“ \"zitiert\" \\ Rückstrich / Schrägstrich ✈️🛸 ßÄÖÜ\nZeile 2\tTab \u{2028}\u{2029}\u{0}|"
    while s.utf8.count < 200 { s += "x" }
    return s
}
func ersteAbweichung(_ ist: [String], _ soll: [String]) -> String {
    let i = zip(ist, soll).enumerated().first { $0.element.0 != $0.element.1 }?.offset ?? min(ist.count, soll.count)
    return "\(ist.count) von \(soll.count) angekommen, erste Abweichung bei Nr. \(i)"
}

@main
enum DuellNetzTest {
    static func main() {
        DispatchQueue.global().asyncAfter(deadline: .now() + 28) { pruefe(false, "Zeitlimit von 28 s überschritten"); ergebnis() }
        let beginn = Date(), nurDirekt = ProcessInfo.processInfo.environment["DUELL_WEG"] == "direkt"
        let a = Geraet("A", name: "Ännchen „A“"), b = Geraet("B", name: "Bär \"B\" 🛸")
        let d = Geraet("D", name: "Dora")                               // kommt nur mit Bonjour während der Verbindung dazu
        let zuschauer = Zuschauer()
        print("INFO A = \(a.id), B = \(b.id)")

        // 1. Dienst und Suche starten
        a.befehl(["art": "start", "id": a.id, "name": a.name, "v": 1])
        b.befehl(["art": "start", "id": b.id, "name": b.name, "v": 1])
        let bereit = warte(3) { a.anzahl("bereit") > 0 && b.anzahl("bereit") > 0 }
        let portB = b.netz.port ?? 0
        pruefe(bereit && portB > 0, "bereit: A und B bieten den Dienst an (B auf Port \(portB))", "A \(a.arten()), B \(b.arten())")
        guard bereit, portB > 0 else { ergebnis() }

        // 2. Finden per Bonjour, bis 6 s. DUELL_WEG=direkt prüft den Ausweichweg auch dann, wenn Bonjour geht.
        let t0 = Date()
        let bonjour = !nurDirekt && warte(6) { a.eintrag(b.id) != nil && b.eintrag(a.id) != nil }
        if bonjour {
            print("WEG Bonjour: A und B finden sich nach \(ms(t0)) ms über \(DuellNetz.typ), verbinden wird über den Bonjour-Endpunkt")
            let ea = a.eintrag(b.id), eb = b.eintrag(a.id)
            pruefe(ea?["name"] as? String == b.name && ea?["v"] as? Int == 1 && eb?["name"] as? String == a.name && eb?["v"] as? Int == 1,
                   "geraete: A sieht B und B sieht A, Name (mit Umlaut, Anführungszeichen, Emoji) und v=1 aus dem TXT-Eintrag", "A: \(String(describing: ea)), B: \(String(describing: eb))")
            pruefe(warte(3) { zuschauer.sieht(a.id) && zuschauer.sieht(b.id) }, "eine fremde Bonjour-Suche sieht A und B, solange keine Verbindung steht")
        } else {
            let meldungen = a.fehlertexte + b.fehlertexte
            print("WEG direkt über 127.0.0.1:\(portB): " + (nurDirekt ? "mit DUELL_WEG=direkt verlangt"
                  : "Bonjour hat in 6 s nichts gefunden (fehler: \(meldungen.isEmpty ? "keine" : meldungen.joined(separator: " | ")))"))
        }
        pruefe(!a.sahJe(a.id) && !b.sahJe(b.id), "eigenes Gerät steht nie in der eigenen Liste")

        // 3. Verbinden: A ruft, B antwortet. Nach einer Verbindung kündigen sich beide erst wieder an, A wählt erst, wenn es B wieder sieht.
        var suchzeit = 0
        func verbinden() -> Bool {
            let t = Date()
            if bonjour, !warte(6, { a.eintrag(b.id) != nil }) { return false }
            suchzeit = ms(t)
            let mA = a.stand, mB = b.stand
            if bonjour { a.befehl(["art": "verbinden", "id": b.id]) } else { a.netz.verbindenDirekt(host: "127.0.0.1", port: portB) }
            return warte(5) { (a.anzahl("verbunden", ab: mA) > 0 && b.anzahl("verbunden", ab: mB) > 0) || a.anzahl("getrennt", ab: mA) > 0 }
                && a.anzahl("verbunden", ab: mA) > 0
        }
        let mA3 = a.stand, mB3 = b.stand, t1 = Date()
        let verbunden = verbinden()
        let va = a.letztes("verbunden"), vb = b.letztes("verbunden")
        pruefe(verbunden && va?["rolle"] as? String == "ruf" && va?["id"] as? String == (bonjour ? b.id : "") && va?["name"] as? String == (bonjour ? b.name : ""),
               "verbunden auf A nach \(ms(t1)) ms: rolle ruf" + (bonjour ? ", id und name von B" : " (direkt gewählt: id und name leer)"),
               "A \(a.arten()), getrennt „\(a.grund())“, verbunden \(String(describing: va))")
        pruefe(verbunden && vb?["rolle"] as? String == "antwort" && vb?["id"] as? String == "" && vb?["name"] as? String == "",
               "verbunden auf B: rolle antwort, id und name leer", "B \(b.arten()), verbunden \(String(describing: vb))")
        guard verbunden else { ergebnis() }
        // Solange die Verbindung steht, ruhen Suche und Ankündigung (gegen Funk-Kanalwechsel); die Dienste nehmen weiter an
        let t3 = Date()
        let ruhig = warte(3) { a.listeLeer && b.listeLeer && (!bonjour || (!zuschauer.sieht(a.id) && !zuschauer.sieht(b.id))) }
        pruefe(ruhig && a.netz.port != nil && b.netz.port == portB,
               "während der Verbindung ruhen Suche und Ankündigung: A und B melden eine leere Liste"
               + (bonjour ? ", die fremde Suche sieht beide nach \(ms(t3)) ms nicht mehr" : "") + ", beide Dienste bleiben auf ihrem Port",
               "A \(a.ereignisse(ab: mA3)), B \(b.ereignisse(ab: mB3)), fremde Suche: A \(zuschauer.sieht(a.id)), B \(zuschauer.sieht(b.id))")

        // 4. Zweiter start mit gleicher id: nur den Zustand melden, die Suche ruht weiter
        let m4 = b.stand
        b.befehl(["art": "start", "id": b.id, "name": b.name, "v": 1])
        _ = warte(2) { b.anzahl("verbunden", ab: m4) > 0 }
        let arten4 = b.arten(ab: m4)
        pruefe(arten4.filter { $0 != "geraete" } == ["bereit", "verbunden"] && arten4.contains("geraete") && b.listeLeer && b.netz.port == portB
               && b.letztes("verbunden", ab: m4)?["rolle"] as? String == "antwort",
               "zweiter start mit gleicher id meldet nur den Zustand (bereit, geraete mit leerer Liste, verbunden), Dienst und Verbindung bleiben", "\(b.ereignisse(ab: m4))")
        if bonjour {
            // Neuer Name während der Verbindung: geht erst mit der nächsten Ankündigung nach dem Trennen hinaus (Prüfung in 10)
            let m4b = b.stand
            b.befehl(["art": "start", "id": b.id, "name": "Bär neu", "v": 1])
            _ = warte(2) { b.anzahl("verbunden", ab: m4b) > 0 }
            // Ein Dritter startet während der Verbindung. Die fremde Suche sieht ihn, A und B (auch nach den beiden start) nicht.
            let mA4 = a.stand, mB4 = b.stand, t4 = Date()
            d.befehl(["art": "start", "id": d.id, "name": d.name, "v": 1])
            let gesehen = warte(4) { zuschauer.sieht(d.id) }
            let dauer4 = ms(t4)
            usleep(1_000_000)                                           // Zeit genug, dass sich die Suchen sonst gefunden hätten
            pruefe(gesehen && a.stand == mA4 && b.stand == mB4 && !d.sahJe(a.id) && !d.sahJe(b.id) && !zuschauer.sieht(a.id) && !zuschauer.sieht(b.id),
                   "D startet während der Verbindung: die fremde Suche sieht D nach \(dauer4) ms; A und B melden auch 1 s später nichts, D findet weder A noch B, beide bleiben unangekündigt",
                   "D gesehen \(gesehen), A \(a.ereignisse(ab: mA4)), B \(b.ereignisse(ab: mB4)), D \(d.ereignisse()), fremde Suche: A \(zuschauer.sieht(a.id)), B \(zuschauer.sieht(b.id))")
            d.befehl(["art": "stop"])
        }

        // 5. 2000 Nachrichten in beide Richtungen gleichzeitig
        let n = 2000
        let mA5 = a.stand, mB5 = b.stand, t5 = Date()
        let gruppe = DispatchGroup()
        DispatchQueue.global().async(group: gruppe) { for i in 0..<n { a.senden(nachricht("A", i)) } }
        DispatchQueue.global().async(group: gruppe) { for i in 0..<n { b.senden(nachricht("B", i)) } }
        gruppe.wait()
        _ = warte(10) { a.anzahl("daten", ab: mA5) >= n && b.anzahl("daten", ab: mB5) >= n }
        let dauer5 = ms(t5)
        let beiB = b.daten(ab: mB5), beiA = a.daten(ab: mA5)
        let sollB = (0..<n).map { nachricht("A", $0) }, sollA = (0..<n).map { nachricht("B", $0) }
        pruefe(beiB == sollB, "\(n) Nachrichten A→B vollständig, in Reihenfolge, unverändert (Umlaute, Anführungszeichen, Emoji, Steuerzeichen, U+2028)", ersteAbweichung(beiB, sollB))
        pruefe(beiA == sollA, "\(n) Nachrichten B→A vollständig, in Reihenfolge, unverändert, gleichzeitig zur Gegenrichtung", ersteAbweichung(beiA, sollA))
        print("INFO je \(n) Nachrichten zu 200 Byte in beide Richtungen in \(dauer5) ms")
        let rohe = a.rohe + b.rohe
        pruefe(!rohe.contains { $0.contains("\u{2028}") || $0.contains("\u{2029}") } && !(a.arten() + b.arten()).contains("unlesbar"),
               "alle \(rohe.count) Ereignisse sind gültiges JSON, U+2028/2029 maskiert (direkt als JavaScript einsetzbar)")

        // 6. Laufzeit hin und zurück, 100-mal ein 200-Byte-Paket
        b.echo(true)
        var zeiten = [Double]()
        for k in 0..<100 {
            let t = DispatchTime.now().uptimeNanoseconds
            a.senden("rtt:\(k):" + String(repeating: "y", count: 190))
            guard a.rtt.wait(timeout: .now() + 1) == .success else { break }
            zeiten.append(Double(DispatchTime.now().uptimeNanoseconds - t) / 1e6)
        }
        b.echo(false)
        let z = zeiten.sorted()
        let wert = { (q: Double) in z.isEmpty ? "–" : String(format: "%.2f", z[min(z.count - 1, Int(Double(z.count) * q))]) }
        pruefe(z.count == 100, "Laufzeit (RTT) über \(bonjour ? "Bonjour-Verbindung" : "127.0.0.1") bei ruhender Suche, Hin und Rückweg durch beide Swift-Schichten, \(z.count) Messungen: "
               + "Median \(wert(0.5)) ms, min \(wert(0)) ms, 95 % \(wert(0.95)) ms, max \(wert(1)) ms", "nur \(z.count) von 100 Antworten")

        // 7. Größengrenze: über 64 KB verworfen, genau 64 KB und leere Nachricht kommen an
        let m7 = b.stand
        let genau = String(repeating: "ä", count: 32_768)              // 65 536 Byte
        a.senden(genau + "a"); a.senden(""); a.senden(genau); a.senden("ende")
        _ = warte(3) { b.daten(ab: m7).last == "ende" }
        let an7 = b.daten(ab: m7)
        pruefe(an7 == ["", genau, "ende"], "65 537 Byte verworfen, leere Nachricht und genau 65 536 Byte kommen an", "angekommen: \(an7.map { $0.utf8.count }) Byte")

        // 8. Zweite eingehende Verbindung wird abgelehnt, die erste bleibt
        let c = Geraet("C", name: "Dritter")
        let mA8 = a.stand, mB8 = b.stand, t8 = Date()
        c.netz.verbindenDirekt(host: "127.0.0.1", port: portB)
        let abgelehnt = warte(4) { c.anzahl("getrennt") > 0 }
        let dauer8 = ms(t8)
        usleep(300_000)
        pruefe(abgelehnt && c.anzahl("verbunden") == 0 && c.grund() == "abgelehnt", "zweite eingehende Verbindung abgelehnt: C meldet nach \(dauer8) ms getrennt (abgelehnt)", "C \(c.arten()) „\(c.grund())“")
        // Auch kein geraete: Die Suchen ruhen, selbst wenn sie sich ohne Bonjour-Wartezeit (DUELL_WEG=direkt) vorher nicht gefunden hatten
        pruefe(a.arten(ab: mA8).isEmpty && b.arten(ab: mB8).isEmpty, "A und B bekommen davon kein Ereignis", "A \(a.arten(ab: mA8)), B \(b.arten(ab: mB8))")
        let mA8b = a.stand, mB8b = b.stand
        a.senden("noch da A"); b.senden("noch da B")
        pruefe(warte(2) { a.daten(ab: mA8b) == ["noch da B"] && b.daten(ab: mB8b) == ["noch da A"] }, "erste Verbindung trägt weiter in beide Richtungen")

        // 9. Ohne Verbindung senden: still verworfen; ungültige id: fehler; unbekanntes Gerät: getrennt
        let m9 = c.stand
        c.senden("ins Leere")
        c.befehl(["art": "start", "id": "xyz", "name": "C"])
        c.befehl(["art": "verbinden", "id": "0123456789abcdef"])
        _ = warte(1) { c.anzahl("getrennt", ab: m9) > 0 }
        usleep(100_000)
        pruefe(c.arten(ab: m9) == ["fehler", "getrennt"] && c.letztes("fehler")?["text"] as? String == "ungültige id" && c.grund(ab: m9) == "nicht gefunden",
               "senden ohne Verbindung still verworfen; start mit ungültiger id: fehler „ungültige id“; verbinden zu unbekannter id: getrennt (nicht gefunden)", "C \(c.ereignisse(ab: m9))")

        // 10. trennen auf B: A merkt es, Suche und Ankündigung laufen wieder, A und B finden sich wieder
        let mA10 = a.stand, mB10 = b.stand, t10 = Date()
        b.befehl(["art": "trennen"])
        let weg = warte(3) { a.anzahl("getrennt", ab: mA10) > 0 && b.anzahl("getrennt", ab: mB10) > 0 }
        pruefe(weg && a.grund(ab: mA10) == "gegenseite" && b.grund(ab: mB10) == "trennen",
               "trennen auf B: A meldet nach \(ms(t10)) ms getrennt (gegenseite), B getrennt (trennen)", "A \(a.arten(ab: mA10)) „\(a.grund(ab: mA10))“, B \(b.arten(ab: mB10)) „\(b.grund(ab: mB10))“")
        let vollA = a.volleListen(ab: mA3, bis: mA10), vollB = b.volleListen(ab: mB3, bis: mB10)
        pruefe(vollA == 0 && vollB == 0, "während der ganzen Verbindung (Schritte 4 bis 9) meldeten A und B kein gefundenes Gerät",
               "Listen mit Geräten: A \(String(describing: vollA)), B \(String(describing: vollB))")
        if bonjour {
            let t10a = Date()
            let wieder = warte(6) { a.eintrag(b.id)?["name"] as? String == "Bär neu" && b.eintrag(a.id) != nil && zuschauer.sieht(a.id) && zuschauer.sieht(b.id) }
            pruefe(wieder, "nach dem Trennen laufen Suche und Ankündigung wieder: A und B finden sich nach \(ms(t10a)) ms, B mit dem während der Verbindung gesetzten Namen „Bär neu“",
                   "A sieht \(String(describing: a.eintrag(b.id))), B sieht A \(b.eintrag(a.id) != nil), fremde Suche: A \(zuschauer.sieht(a.id)), B \(zuschauer.sieht(b.id))")
            // Ohne Verbindung geht ein neuer Name gleich per TXT hinaus. Kurz nach einer Neuanmeldung braucht das am Mac 2 bis 4 s.
            let mA10a = a.stand, t10n = Date()
            b.befehl(["art": "start", "id": b.id, "name": b.name, "v": 1])
            pruefe(warte(8) { a.eintrag(b.id)?["name"] as? String == b.name } && a.arten(ab: mA10a).allSatisfy { $0 == "geraete" },
                   "neuer Name bei gleicher id ohne Verbindung kommt nach \(ms(t10n)) ms per TXT bei A an", "A \(a.ereignisse(ab: mA10a))")
        }
        let mA10b = a.stand, mB10b = b.stand
        let nochmal = b.netz.port == portB && verbinden()
        a.senden("wieder A"); b.senden("wieder B")
        pruefe(nochmal && warte(2) { a.daten(ab: mA10b) == ["wieder B"] && b.daten(ab: mB10b) == ["wieder A"] },
               "Dienst läuft nach trennen weiter: erneut verbunden, Nachrichten kommen an", "A \(a.arten(ab: mA10b)), B \(b.arten(ab: mB10b))")
        // Gegenprobe zu 8: Ist B frei, kommt C auf demselben Weg durch. Die Ablehnung oben war also die Besetzt-Regel.
        let mB10d = b.stand, mC10 = c.stand
        a.befehl(["art": "trennen"])
        _ = warte(2) { b.anzahl("getrennt", ab: mB10d) > 0 }
        c.netz.verbindenDirekt(host: "127.0.0.1", port: portB)
        let frei = warte(3) { c.anzahl("verbunden", ab: mC10) > 0 && b.anzahl("verbunden", ab: mB10d) > 0 }
        c.befehl(["art": "trennen"])
        _ = warte(2) { b.anzahl("getrennt", ab: mB10d) >= 2 }
        pruefe(frei && c.letztes("verbunden", ab: mC10)?["rolle"] as? String == "ruf" && b.letztes("verbunden", ab: mB10d)?["rolle"] as? String == "antwort"
               && b.grund(ab: mB10d) == "gegenseite",
               "Gegenprobe: ist B frei, verbindet sich C direkt über 127.0.0.1 und trennt wieder", "B \(b.arten(ab: mB10d)), C \(c.arten(ab: mC10)) „\(c.grund(ab: mC10))“")
        pruefe(verbinden(), "A und B wieder verbunden" + (bonjour ? " (A sah B \(suchzeit) ms nach dem Trennen von C wieder)" : ""))
        // verbinden während einer Verbindung: die alte endet (ersetzt), dann das Ergebnis der neuen
        let mA10c = a.stand, mB10c = b.stand
        a.befehl(["art": "verbinden", "id": "0123456789abcdef"])
        _ = warte(2) { a.anzahl("getrennt", ab: mA10c) >= 2 && b.anzahl("getrennt", ab: mB10c) > 0 }
        let gruendeA = a.ereignisse(ab: mA10c).compactMap { $0["art"] as? String == "getrennt" ? $0["grund"] as? String : nil }
        pruefe(gruendeA == ["ersetzt", "nicht gefunden"] && b.grund(ab: mB10c) == "gegenseite",
               "verbinden während einer Verbindung: A getrennt (ersetzt, dann nicht gefunden), B getrennt (gegenseite)", "A \(gruendeA), B „\(b.grund(ab: mB10c))“")
        pruefe(verbinden(), "danach wieder verbunden" + (bonjour ? " (A sah B nach \(suchzeit) ms wieder)" : ""))

        // 11. stop räumt auf
        let mA11 = a.stand, mB11 = b.stand
        b.befehl(["art": "stop"])
        let zu = warte(3) { a.anzahl("getrennt", ab: mA11) > 0 && b.anzahl("getrennt", ab: mB11) > 0 }
        pruefe(zu && b.grund(ab: mB11) == "stop" && a.grund(ab: mA11) == "gegenseite" && b.netz.port == nil,
               "stop auf B: B getrennt (stop), A getrennt (gegenseite), Dienst von B geschlossen", "A „\(a.grund(ab: mA11))“, B „\(b.grund(ab: mB11))“, Port \(String(describing: b.netz.port))")
        let mA11b = a.stand
        a.netz.stop(grund: "hintergrund")
        pruefe(warte(2) { a.anzahl("getrennt", ab: mA11b) > 0 } && a.grund(ab: mA11b) == "hintergrund" && a.netz.port == nil,
               "stop(grund: hintergrund) auf A ohne Verbindung: getrennt (hintergrund), Dienst geschlossen", "A \(a.arten(ab: mA11b))")
        let mC11 = c.stand
        c.netz.verbindenDirekt(host: "127.0.0.1", port: portB)
        pruefe(warte(3) { c.anzahl("getrennt", ab: mC11) > 0 } && c.anzahl("verbunden", ab: mC11) == 0 && c.grund(ab: mC11) == "nicht erreichbar",
               "alter Port von B nimmt nichts mehr an (C: getrennt, nicht erreichbar)", "C \(c.arten(ab: mC11)) „\(c.grund(ab: mC11))“")
        let mA11c = a.stand, mB11c = b.stand
        usleep(500_000)
        pruefe(a.stand == mA11c && b.stand == mB11c, "nach stop keine weiteren Ereignisse", "A \(a.arten(ab: mA11c)), B \(b.arten(ab: mB11c))")
        if bonjour {
            let texte = a.fehlertexte + b.fehlertexte + d.fehlertexte
            pruefe(texte.isEmpty, "keine fehler-Meldungen von A, B und D, auch nicht beim Ab- und Wiederanmelden der Dienste", "\(texte)")
        }

        print("INFO Laufzeit \(ms(beginn)) ms")
        ergebnis()
    }
}
