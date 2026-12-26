import Foundation

// Only RC telemetry. The computer's polling response and the mobile push packet
// use different channel layouts. Never pass incomplete samples to the game.
// Tasten (docs/2026-12-25-dji-abzug-design.md): Im Duell sollen die hinteren Tasten und der Auslöser schießen. Es zählen alle
// Tastenbits außer Rückkehr und Modusschalter, denn welche Taste welches Bit ist, zeigt erst das Gerät. Sobald eine Taste einmal
// gedrückt war, bekommt jedes Sticksignal einen 6. Wert: Bit 1 Abzug, Bit 64 Kennung der RC-N1. Vorher bleibt es bei 5 Werten,
// ebenso, solange kein Weg die Tasten lesbar meldet (tastenFrist): Dann schießt das Spiel wie ohne Tasten von selbst.
struct StickDecoder {
    static let abzugBit = 1
    static let kennungRC = 64
    // Meldet ein Weg (Push 06/05 ab 26 B oder Abfrage 06/27) seit so vielen gültigen 06/01-Antworten keine Tasten, gelten seine
    // Tasten als losgelassen und der Weg als stumm. Ist kein Weg lesbar, kommen wieder 5 Werte (Autofeuer): Bleibt 06/27 aus,
    // steht niemand ohne Abzug da, und eine zuletzt gedrückte Taste schießt nicht weiter. 30 Antworten sind bei 50 Hz etwa 0,6 s.
    static let tastenFrist = 30
    private var buffer = [UInt8]()
    private(set) var packets = 0
    private(set) var stickPackets = 0
    // Art der letzten Antwort aus Befehlssatz 06 außer 06/27 (Diagnose vor dem ersten Sticksignal: zeigt die Stickantwort)
    private(set) var lastRCType = ""
    // Art des letzten Stickpakets mit gültigen Werten, „05/26“ (Push) oder „01/38“ (Abfrage). 06/27 ändert sie nicht.
    private(set) var stickTyp = ""
    // Alle Arten gültiger Stickpakete dieser Verbindung, sortiert, höchstens 4. Für die Statuszeile: Laufen Push und Abfrage
    // nebeneinander, steht dort „01/38 + 05/26“, statt bei jedem Lesevorgang zu wechseln.
    private(set) var stickTypen = [String]()
    // Gedrückte, gültige Tasten. Push 06/05: frame[23] & 0xF8. Abfrage 06/27: b1 bis b4 als 0x100, 0x200, 0x400, 0x800.
    private(set) var knoepfe = 0
    // Eine Taste war schon gedrückt: ab dann 6 Werte, solange ein Weg lesbar ist. Ein neuer StickDecoder (neue Verbindung)
    // beginnt wieder bei 5.
    private(set) var tasteGesehen = false
    // Rohbytes für die Statuszeile (rohAnzeige): letzter gültiger Push frame[22] frame[23] (bei 25 B nur frame[22]),
    // letzte Antwort auf 06/27 als „27/58 ‹frame[27]› ‹frame[28]› ‹frame[29]›“, bei anderer Länge nur „27/‹n›“.
    private(set) var pushRoh = ""
    private(set) var antwort27 = ""
    // Rohbits, die schon einmal losgelassen (0) gesehen wurden, je Weg: Push frame[23] & 0xF8, Abfrage frame[29] & 0xE6.
    // Nur diese zählen: Ein dauerhaft gesetztes Bit schießt nie, eine beim Verbinden gehaltene Taste erst nach dem Loslassen.
    private var freiPush = 0, frei27 = 0
    // Gültige 06/01-Antworten seit der letzten Tastenmeldung je Weg (tastenFrist). Ohne Meldung gilt ein Weg als stumm.
    private var ohnePush = StickDecoder.tastenFrist, ohne27 = StickDecoder.tastenFrist
    // A mobile transport can wrap the same packet in a 55 CC header.
    // The parser below scans for the inner, checksummed frame in either format.
    private(set) var mobileHeader = false
    static func crc<C: Collection>(_ bytes: C, seed: UInt16 = 0x3692, polynomial: UInt16 = 0x8408) -> UInt16 where C.Element == UInt8 {
        var c = seed
        for b in bytes {
            c ^= UInt16(b)
            for _ in 0..<8 { c = (c >> 1) ^ ((c & 1 == 1) ? polynomial : 0) }
        }
        return c
    }
    static func header(_ bytes: ArraySlice<UInt8>) -> UInt8 {
        UInt8(truncatingIfNeeded: crc(bytes, seed: 0x77, polynomial: 0x8c))
    }
    // Same stick read request as controller.py. No commands to aircraft or camera.
    static func poll(_ id: UInt16, wrapped: Bool = false) -> [UInt8] {
        abfrage(id, befehl: 1, wrapped: wrapped)
    }
    // Leseanfrage an die Fernsteuerung (Befehlssatz 06) ohne Nutzlast. Nur für 06/01 (Sticks) und 06/27 („RC Detection Info Get“,
    // Tasten wie im Linux-Projekt usatenko/DjiMini2RCasJoystick), nie für Befehle.
    static func abfrage(_ id: UInt16, befehl: UInt8, wrapped: Bool = false) -> [UInt8] {
        var bytes: [UInt8] = [85,13,4]
        bytes.append(header(bytes[...]))
        bytes += [10,6,UInt8(truncatingIfNeeded:id),UInt8(id >> 8),64,6,befehl]
        let sum = crc(bytes)
        bytes += [UInt8(truncatingIfNeeded: sum), UInt8(sum >> 8)]
        if !wrapped { return bytes }
        return [0x55,0xcc,0x49,0x57,UInt8(bytes.count),0,0,0] + bytes
    }
    // Auf dem Abfrageweg ist jede 6. Anfrage 06/27 statt 06/01: Die Sticks kommen dann mit 50 statt 60 Anfragen/s.
    static func befehl(fuer anfrage: UInt16) -> UInt8 {
        anfrage % 6 == 0 ? 0x27 : 0x01
    }
    // Rohbytes der Tasten für die Statuszeile, damit der Gerätetest in einer Runde zeigt, was ankommt (ungefiltert, hex):
    // Push „Roh ‹frame[22]› ‹frame[23]›“, Abfrage „27/58 ‹frame[27]› ‹frame[28]› ‹frame[29]›“ (siehe antwort27), auf dem
    // Abfrageweg ohne jede Antwort auf 06/27 „27 ohne Antwort“. Mehrere Teile mit „ · “ getrennt, sonst leer.
    var rohAnzeige: String {
        var teile = [String]()
        if !pushRoh.isEmpty { teile.append("Roh " + pushRoh) }
        if !antwort27.isEmpty { teile.append(antwort27) }
        else if stickTypen.contains("01/38") { teile.append("27 ohne Antwort") }
        return teile.joined(separator: " · ")
    }
    private static func hex(_ bytes: ArraySlice<UInt8>) -> String {
        bytes.map { String(format: "%02X", $0) }.joined(separator: " ")
    }
    // „Frei gesehen“ je Rohbit: Ein Bit zählt erst, nachdem es einmal 0 war. Jeder Weg führt seine eigenen Rohbits.
    private static func freiGedrueckt(_ roh: Int, maske: Int, frei: inout Int) -> Int {
        let roh = roh & maske
        frei |= ~roh & maske
        return roh & frei
    }
    // Setzt die Tasten eines Wegs (maske), die des anderen Wegs bleiben stehen.
    private mutating func setze(_ gedrueckt: Int, maske: Int) {
        knoepfe = (knoepfe & ~maske) | gedrueckt
        if gedrueckt != 0 { tasteGesehen = true }
    }
    // 06/27 (58 B) wie bei usatenko, aber nur aus frame[29]: b1 0x60 (beide Bits), b2 0x80, b3 0x04, b4 0x02.
    // frame[28] zählt nicht: usatenko liest dort (t1 aus data[27:29]) einen Wert mit drei Stellungen 0x00, 0x10, 0x20,
    // vermutlich den Modusschalter C/N/S. Seine Masken 0x1060, 0x1080, 0x1004 und 0x1002 enthalten 0x10 und passen damit nur
    // in einer Stellung; der Modusschalter soll nie zählen. Frei gesehen wird je Rohbit von frame[29], nicht je Taste.
    // Welche Taste welches Bit ist, zeigt erst das Gerät. Die Rückkehrtaste kann eine davon sein.
    private mutating func detektion(_ frame: [UInt8], typ: String) {
        guard frame.count == 58 else { antwort27 = typ; return }
        antwort27 = typ + " " + Self.hex(frame[27...29])
        let g = Self.freiGedrueckt(Int(frame[29]), maske: 0xE6, frei: &frei27)
        let k = (g & 0x60 == 0x60 ? 0x100 : 0) | (g & 0x80 != 0 ? 0x200 : 0) | (g & 0x04 != 0 ? 0x400 : 0) | (g & 0x02 != 0 ? 0x800 : 0)
        setze(k, maske: 0xF00)
        ohne27 = 0
    }
    mutating func ingest(_ bytes: [UInt8]) -> [Int]? {
        buffer += bytes
        var latest: [Int]?
        var i = 0
        while i+4 <= buffer.count {
            if buffer[i] == 85 && buffer[i+1] == 0xcc &&
                ((buffer[i+2] == 0x30 && buffer[i+3] == 0x75) ||
                 (buffer[i+2] == 0x49 && buffer[i+3] == 0x57)) {
                if i+8 > buffer.count { break }
                if buffer[i+6] == 0 && buffer[i+7] == 0 {
                    mobileHeader = true
                    i += 8
                    continue
                }
            }
            guard buffer[i] == 85, buffer[i+2] >> 2 == 1,
                  Self.header(buffer[i..<(i+3)]) == buffer[i+3] else { i += 1; continue }
            let n = Int(buffer[i+1]) + Int(buffer[i+2] & 3)*256
            guard n >= 13 else { i += 1; continue }
            if i+n > buffer.count { break }
            let end = i+n
            let sum = UInt16(buffer[end-2]) | (UInt16(buffer[end-1]) << 8)
            guard Self.crc(buffer[i..<(end-2)]) == sum else { i += 1; continue }
            let frame = Array(buffer[i..<end])
            i = end
            packets += 1
            guard frame[9] == 6 else { continue }
            let typ = String(format: "%02X/%d", Int(frame[10]), n)
            // 06/27 trägt keine Sticks, nur die Tasten. Sie kommen mit dem nächsten Sticksignal ins Spiel.
            if frame[10] == 0x27 { detektion(frame, typ: typ); continue }
            lastRCType = typ
            if frame[10] == 1 || frame[10] == 5 { stickPackets += 1 }
            let offsets: [Int]
            if frame[10] == 5 && n >= 23 { offsets = [17,15,11,13,19] }
            else if frame[10] == 1 && n == 38 { offsets = [22,19,13,16,25] }
            else { continue }
            var values = offsets.map { Int(frame[$0]) | Int(frame[$0+1]) << 8 }
            guard values.prefix(4).allSatisfy({ (250...1800).contains($0) }) else { continue }
            if !(250...1800).contains(values[4]) { values[4] = 1024 }
            if frame[10] == 5 {
                // Push: frame[23] erst ab 26 B, bei 23 bis 25 B fehlt es oder gehört zur Prüfsumme. Nur custom2 0x08, custom1 0x10,
                // playback 0x20, shutter 0x40, record 0x80. Rad-Info frame[21] und Rückkehr/Modus frame[22] zählen nie.
                pushRoh = n >= 26 ? Self.hex(frame[22...23]) : n == 25 ? Self.hex(frame[22...22]) : ""
                if n >= 26 {
                    let g = Self.freiGedrueckt(Int(frame[23]), maske: 0xF8, frei: &freiPush)
                    setze(g, maske: 0xF8)
                    ohnePush = 0
                }
            } else {
                // Jede 06/01-Antwort macht beide Tastenmeldungen älter; ein stummer Weg gilt als losgelassen.
                ohnePush = min(ohnePush + 1, Self.tastenFrist)
                ohne27 = min(ohne27 + 1, Self.tastenFrist)
                if ohnePush >= Self.tastenFrist { knoepfe &= ~0xF8 }
                if ohne27 >= Self.tastenFrist { knoepfe &= ~0xF00 }
            }
            stickTyp = typ
            if !stickTypen.contains(typ) && stickTypen.count < 4 { stickTypen = (stickTypen + [typ]).sorted() }
            latest = values
        }
        if i > 0 { buffer.removeFirst(i) }
        // Der 6. Wert zeigt den Stand nach dem ganzen Lesevorgang, auch wenn die 06/27-Antwort nach dem Stickpaket kam.
        // Ist kein Weg lesbar, bleibt es bei 5 Werten, das Spiel schießt dann wie ohne Tasten von selbst.
        let lesbar = ohnePush < Self.tastenFrist || ohne27 < Self.tastenFrist
        guard tasteGesehen, lesbar, let werte = latest else { return latest }
        return werte + [(knoepfe != 0 ? Self.abzugBit : 0) | Self.kennungRC]
    }
}
