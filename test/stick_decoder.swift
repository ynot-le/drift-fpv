// Prüft ios/StickDecoder.swift ohne iPhone: Sticks und Tasten der RC-N1 aus DUML-Rahmen (Push 06/05, Abfrage 06/01 und 06/27).
//   d=$(mktemp -d); cp test/stick_decoder.swift $d/main.swift; swiftc $d/main.swift ios/StickDecoder.swift -o $d/t && $d/t
// Tasten (docs/2026-12-25-dji-abzug-design.md): Push frame[23] & 0xF8 erst ab n ≥ 26, Abfrage 06/27 (58 B) b1 bis b4 wie
// usatenko/DjiMini2RCasJoystick, aber nur aus frame[29] (frame[28] ist vermutlich der Modusschalter). Ein Rohbit zählt erst,
// nachdem es einmal losgelassen gesehen wurde. Ab dem ersten Druck kommt ein 6. Wert: Bit 1 Abzug, Bit 64 Kennung der RC-N1,
// solange ein Weg die Tasten meldet (sonst nach StickDecoder.tastenFrist Antworten auf 06/01 wieder 5 Werte, Autofeuer).
// Rückkehr, Modusschalter, Rad-Info und frame[23] & 0x07 schießen nie. Dazu Statuszeile: stickTypen, rohAnzeige, antwort27.
import Foundation

var fehler = 0
func pruefe<T: Equatable>(_ name: String, _ ist: T, _ soll: T) {
    if ist == soll { print("OK   " + name) } else { fehler += 1; print("FEHL " + name + ": ist \(ist), soll \(soll)") }
}

// Antwortrahmen der Fernsteuerung: 55 ‹Länge› 04 ‹Kopfprüfsumme›, 06 → 0A, Folgenummer, Antwort 0x80, Befehlssatz 06, Befehl, Nutzlast, CRC16
var folgenummer: UInt16 = 0
func rahmen(_ befehl: UInt8, _ nutzlast: [UInt8]) -> [UInt8] {
    folgenummer &+= 1
    let n = 13 + nutzlast.count
    var b: [UInt8] = [0x55, UInt8(n & 0xFF), UInt8(0x04 | n >> 8)]
    b.append(StickDecoder.header(b[...]))
    b += [0x06, 0x0A, UInt8(folgenummer & 0xFF), UInt8(folgenummer >> 8), 0x80, 0x06, befehl] + nutzlast
    let summe = StickDecoder.crc(b)
    return b + [UInt8(summe & 0xFF), UInt8(summe >> 8)]
}
func le(_ w: Int) -> [UInt8] { [UInt8(w & 0xFF), UInt8(w >> 8)] }
// Push 06/05: Querruder 1100, Höhenruder 1200, Gas 1300, Seitenruder 1400, Rad 1024 (frame[11…20]),
// dann Rad-Info frame[21], Schalter frame[22] (Rückkehr 0x08, Modus 0x30, Fußraste 0xC0), Tasten frame[23], Bandbreite frame[24]
let sticks = le(1100) + le(1200) + le(1300) + le(1400) + le(1024)
let fuenf = [1400, 1300, 1100, 1200, 1024]
func push(_ tasten: UInt8, radInfo: UInt8 = 0, schalter: UInt8 = 0, bandbreite: UInt8? = nil) -> [UInt8] {
    rahmen(0x05, sticks + [radInfo, schalter, tasten] + (bandbreite.map { [$0] } ?? []))
}
// Abfrage 06/01 (38 B): Werte an frame[13], [16], [19], [22], [25] wie bisher, dieselben Sticks wie im Push
func abfrage01() -> [UInt8] {
    var p = [UInt8](repeating: 0, count: 25)
    for (o, w) in zip([13, 16, 19, 22, 25], [1100, 1200, 1300, 1400, 1024]) { p[o - 11] = UInt8(w & 0xFF); p[o - 10] = UInt8(w >> 8) }
    return rahmen(0x01, p)
}
// Abfrage 06/27 (58 B): frame[28] (hoch, bei usatenko mit drei Stellungen 0x00/0x10/0x20), frame[29] (tief, die Tasten),
// frame[27] (vorne). Mit befehl ein anderer 58-B-Rahmen aus Befehlssatz 06, mit laenge eine andere Länge.
func abfrage27(_ hoch: UInt8, _ tief: UInt8, vorne: UInt8 = 0, befehl: UInt8 = 0x27, laenge: Int = 58) -> [UInt8] {
    var p = [UInt8](repeating: 0, count: laenge - 13)
    if laenge >= 32 { p[27 - 11] = vorne; p[28 - 11] = hoch; p[29 - 11] = tief }
    return rahmen(befehl, p)
}
// Jeder Rahmen ein eigener ingest-Aufruf, wie ein eigener Lesevorgang am iPhone
func lies(_ d: inout StickDecoder, _ rs: [[UInt8]]) -> [[Int]?] { rs.map { d.ingest($0) } }
func zustand(_ d: StickDecoder) -> [Int] { [d.knoepfe, d.tasteGesehen ? 1 : 0] }
func hex(_ b: UInt8) -> String { String(format: "0x%02X", b) }

pruefe("Testdaten: Push 26 und 27 B, Abfrage 38 und 58 B",
       [push(0).count, push(0, bandbreite: 0).count, abfrage01().count, abfrage27(0, 0).count], [26, 27, 38, 58])
pruefe("Testdaten: Tastenbyte an frame[23]", push(0xA5)[23], 0xA5)

// push_ohne_taste
var d = StickDecoder()
pruefe("push_ohne_taste: frame[23] = 0 → genau 5 Werte", d.ingest(push(0)), fuenf)
pruefe("push_ohne_taste: knoepfe 0, keine Taste gesehen", zustand(d), [0, 0])

// push_fn und push_losgelassen
d = StickDecoder()
pruefe("push_fn: erst 0, dann frame[23] = 0x10 → 6. Wert 65", lies(&d, [push(0), push(0x10)]), [fuenf, fuenf + [65]])
pruefe("push_fn: knoepfe 0x10, Taste gesehen", zustand(d), [0x10, 1])
pruefe("push_losgelassen: danach frame[23] = 0 → 6. Wert 64", d.ingest(push(0)), fuenf + [64])
pruefe("push_losgelassen: knoepfe 0, bleibt bei 6 Werten", zustand(d), [0, 1])
pruefe("push_losgelassen: erneut gedrückt → 65, wieder los → 64", lies(&d, [push(0x10), push(0)]), [fuenf + [65], fuenf + [64]])

// push_jedes_bit: je neuer Decoder, erst 0, dann das Bit, dann wieder 0
for bit: UInt8 in [0x08, 0x10, 0x20, 0x40, 0x80] {
    var e = StickDecoder()
    let r = lies(&e, [push(0), push(bit)])
    let k = e.knoepfe
    pruefe("push_jedes_bit: " + hex(bit) + " → 65, knoepfe " + hex(bit), [r[0] ?? [], r[1] ?? [], [k]], [fuenf, fuenf + [65], [Int(bit)]])
    pruefe("push_jedes_bit: " + hex(bit) + " losgelassen → 64", e.ingest(push(0)), fuenf + [64])
}
d = StickDecoder()
pruefe("push_zwei_tasten: 0x18 → 65", lies(&d, [push(0), push(0x18)]), [fuenf, fuenf + [65]])
pruefe("push_zwei_tasten: knoepfe 0x18", d.knoepfe, 0x18)
pruefe("push_zwei_tasten: eine losgelassen → 65, knoepfe 0x08", [d.ingest(push(0x08)) ?? [], [d.knoepfe]], [fuenf + [65], [0x08]])

// push_untere_bits: frame[23] & 0x07 im Wechsel mit 0
d = StickDecoder()
let unten: [UInt8] = [0, 0x01, 0, 0x02, 0, 0x04, 0, 0x07, 0, 0x07]
pruefe("push_untere_bits: 0x01, 0x02, 0x04, 0x07 → nie ein 6. Wert", lies(&d, unten.map { push($0) }), Array(repeating: fuenf, count: unten.count))
pruefe("push_untere_bits: knoepfe 0, keine Taste gesehen", zustand(d), [0, 0])

// push_rueckkehr_modus_rad: frame[22], frame[21] und die Bandbreite frame[24] im Wechsel mit 0
d = StickDecoder()
var schalterRahmen = [[UInt8]]()
for s: UInt8 in [0x08, 0x30, 0x10, 0x20, 0xC0, 0xFF] { schalterRahmen += [push(0), push(0, schalter: s)] }
schalterRahmen += [push(0), push(0, radInfo: 0xFF), push(0), push(0, radInfo: 0x80), push(0), push(0, radInfo: 0xFF, schalter: 0xFF)]
schalterRahmen += [push(0, bandbreite: 0), push(0, bandbreite: 0xFF), push(0, bandbreite: 0), push(0, radInfo: 0xFF, schalter: 0xFF, bandbreite: 0xFF)]
pruefe("push_rueckkehr_modus_rad: Rückkehr 0x08, Modus 0x30, Fußraste 0xC0, Rad-Info 0xFF, Bandbreite 0xFF → nie ein 6. Wert",
       lies(&d, schalterRahmen), Array(repeating: fuenf, count: schalterRahmen.count))
pruefe("push_rueckkehr_modus_rad: knoepfe 0, keine Taste gesehen", zustand(d), [0, 0])

// dauerhaft_gesetztes_bit, zugleich „Taste beim Verbinden gehalten“
d = StickDecoder()
pruefe("dauerhaft_gesetztes_bit: neuer Decoder, frame[23] = 0x80 dreimal → 5 Werte", lies(&d, [push(0x80), push(0x80), push(0x80)]), [fuenf, fuenf, fuenf])
pruefe("dauerhaft_gesetztes_bit: knoepfe 0, keine Taste gesehen", zustand(d), [0, 0])
pruefe("dauerhaft_gesetztes_bit: dann 0 → 5 Werte", d.ingest(push(0)), fuenf)
pruefe("dauerhaft_gesetztes_bit: dann 0x80 → 65", d.ingest(push(0x80)), fuenf + [65])
d = StickDecoder()
let lange = lies(&d, (0..<600).map { _ in push(0xF8) })
pruefe("dauerhaft_gesetztes_bit: 600 Rahmen mit 0xF8 → nie ein 6. Wert", lange.filter { $0 != fuenf }.count, 0)
pruefe("dauerhaft_gesetztes_bit: 600 Rahmen mit 0xF8 → knoepfe 0, keine Taste gesehen", zustand(d), [0, 0])
// Frei gesehen je Bit: 0x80 bleibt gehalten und zählt nie, 0x10 wechselt und zählt
d = StickDecoder()
pruefe("je_bit: 0x80 gehalten, 0x10 wechselt → nur 0x10 schießt", lies(&d, [push(0x80), push(0x90), push(0x80), push(0x90)]),
       [fuenf, fuenf + [65], fuenf + [64], fuenf + [65]])
pruefe("je_bit: knoepfe nur 0x10", d.knoepfe, 0x10)

// push_kurz: n = 23 (nur Sticks), 24 (mit Rad-Info), 25 (mit Schaltern). frame[23] fehlt dort oder ist ein Byte der Prüfsumme.
// Die Folgenummer ändert die Prüfsumme. Die Testdaten sind nur tauglich, wenn ein Bit aus 0xF8 an frame[23] erst 0 und später 1 ist:
// Ein Decoder, der frame[23] schon bei n = 24 oder 25 liest, hätte dann geschossen.
func wechselt(_ rs: [[UInt8]]) -> Bool {
    var frei = 0
    for r in rs { let b = Int(r[23]) & 0xF8; if b & frei != 0 { return true }; frei |= ~b & 0xF8 }
    return false
}
for (n, rest) in [(23, [UInt8]()), (24, [0]), (25, [0, 0])] {
    var e = StickDecoder()
    let rs = (0..<40).map { _ in rahmen(0x05, sticks + rest) }
    pruefe("push_kurz: Testdaten haben \(n) B", Set(rs.map(\.count)), [n])
    if n > 23 { pruefe("push_kurz: Testdaten tauglich, frame[23] wechselt bei n = \(n)", wechselt(rs), true) }
    pruefe("push_kurz: n = \(n) → immer 5 Werte", lies(&e, rs), Array(repeating: fuenf, count: rs.count))
    pruefe("push_kurz: n = \(n) → knoepfe 0, keine Taste gesehen", zustand(e), [0, 0])
}

// push_27: mit Bandbreite
d = StickDecoder()
pruefe("push_27: n = 27 mit Bandbreite → Tasten gelesen wie bei 26", lies(&d, [push(0, bandbreite: 0x5A), push(0x40, bandbreite: 0x5A)]), [fuenf, fuenf + [65]])
pruefe("push_27: knoepfe 0x40", d.knoepfe, 0x40)
pruefe("push_27: stickTyp 05/27", d.stickTyp, "05/27")

// abfrage_weg: 06/01 liefert die Sticks, 06/27 nur die Tasten, der 6. Wert kommt mit dem nächsten 06/01
d = StickDecoder()
pruefe("abfrage_weg: 06/01 → 5 Werte", d.ingest(abfrage01()), fuenf)
pruefe("abfrage_weg: 06/27 liefert keine Stickwerte", d.ingest(abfrage27(0x10, 0)), nil)
pruefe("abfrage_weg: frame[29] = 0 → beim nächsten 06/01 5 Werte", d.ingest(abfrage01()), fuenf)
pruefe("abfrage_weg: 06/27 mit frame[29] = 0x80 liefert keine Stickwerte", d.ingest(abfrage27(0x10, 0x80)), nil)
pruefe("abfrage_weg: knoepfe 0x200, Taste gesehen", zustand(d), [0x200, 1])
pruefe("abfrage_weg: frame[29] = 0x80 → beim nächsten 06/01 6. Wert 65", d.ingest(abfrage01()), fuenf + [65])
pruefe("abfrage_weg: Taste bleibt bis zur nächsten 06/27-Antwort", d.ingest(abfrage01()), fuenf + [65])
_ = d.ingest(abfrage27(0x10, 0))
pruefe("abfrage_weg: losgelassen → beim nächsten 06/01 6. Wert 64", d.ingest(abfrage01()), fuenf + [64])
pruefe("abfrage_weg: 06/01 und 06/27 in einem Lesevorgang → der 6. Wert zeigt den neuesten Stand", d.ingest(abfrage01() + abfrage27(0x10, 0x80)), fuenf + [65])

// abfrage_jede_taste: b1 (0x1060) → 0x100, b2 (0x1080) → 0x200, b3 (0x1004) → 0x400, b4 (0x1002) → 0x800
for (tief, bit) in [(UInt8(0x60), 0x100), (0x80, 0x200), (0x04, 0x400), (0x02, 0x800)] {
    var e = StickDecoder()
    _ = lies(&e, [abfrage27(0x10, 0), abfrage27(0x10, tief)])
    let k = e.knoepfe
    pruefe("abfrage_jede_taste: 0x10" + String(format: "%02X", tief) + " → knoepfe " + String(format: "0x%X", bit) + ", 6. Wert 65", [[k], e.ingest(abfrage01()) ?? []], [[bit], fuenf + [65]])
}
d = StickDecoder()
_ = lies(&d, [abfrage27(0x10, 0), abfrage27(0x10, 0xE6)])
pruefe("abfrage_alle_tasten: 0x10E6 → knoepfe 0xF00", d.knoepfe, 0xF00)

// abfrage_b1_braucht_0x60
d = StickDecoder()
_ = lies(&d, [abfrage27(0x10, 0), abfrage27(0x10, 0x20)])
pruefe("abfrage_b1_braucht_0x60: 0x1020 → keine Taste", [[d.knoepfe], d.ingest(abfrage01()) ?? []], [[0], fuenf])
_ = d.ingest(abfrage27(0x10, 0x40))
pruefe("abfrage_b1_braucht_0x60: 0x1040 → keine Taste", [[d.knoepfe], d.ingest(abfrage01()) ?? []], [[0], fuenf])
_ = d.ingest(abfrage27(0x10, 0x60))
pruefe("abfrage_b1_braucht_0x60: 0x1060 → Taste", [[d.knoepfe], d.ingest(abfrage01()) ?? []], [[0x100], fuenf + [65]])

// abfrage_schalter: frame[28] zählt nicht (usatenko t1: drei Stellungen 0x00/0x10/0x20, vermutlich der Modusschalter C/N/S).
// Die Tasten gehen in jeder Stellung, ein Wechsel bei gehaltener Taste ändert nichts, frame[28] allein schießt nie.
for hoch: UInt8 in [0x00, 0x10, 0x20] {
    var e = StickDecoder()
    _ = lies(&e, [abfrage27(hoch, 0), abfrage27(hoch, 0x80)])
    let k = e.knoepfe
    pruefe("abfrage_schalter: frame[28] = " + hex(hoch) + ", frame[29] = 0x80 → knoepfe 0x200, 6. Wert 65", [[k], e.ingest(abfrage01()) ?? []], [[0x200], fuenf + [65]])
}
d = StickDecoder()
_ = lies(&d, [abfrage27(0x10, 0), abfrage27(0x10, 0x80)])
var gehalten = [[Int]]()
for hoch: UInt8 in [0x10, 0x20, 0x00, 0x10] { _ = d.ingest(abfrage27(hoch, 0x80)); gehalten.append([d.knoepfe] + (d.ingest(abfrage01()) ?? [])) }
pruefe("abfrage_schalter: Taste gehalten, Schalter 0x10 → 0x20 → 0x00 → 0x10 → knoepfe bleibt 0x200, immer 65",
       gehalten, Array(repeating: [0x200] + fuenf + [65], count: 4))
d = StickDecoder()
var nurSchalter = [[Int]?]()
for hoch: UInt8 in [0x00, 0x10, 0x20, 0x10, 0x00, 0xFF, 0x00, 0x30] { _ = d.ingest(abfrage27(hoch, 0)); nurSchalter.append(d.ingest(abfrage01())) }
pruefe("abfrage_schalter: nur frame[28] wechselt (0x00/0x10/0x20/0xFF/0x30), frame[29] = 0 → nie ein 6. Wert", nurSchalter, Array(repeating: fuenf, count: 8))
pruefe("abfrage_schalter: knoepfe 0, keine Taste gesehen", zustand(d), [0, 0])
d = StickDecoder()
var vorneWechselt = [[Int]?]()
for vorne: UInt8 in [0x00, 0xFF, 0x00, 0x80, 0x00] { _ = d.ingest(abfrage27(0x10, 0, vorne: vorne)); vorneWechselt.append(d.ingest(abfrage01())) }
pruefe("abfrage_schalter: frame[27] wechselt → nie ein 6. Wert", vorneWechselt, Array(repeating: fuenf, count: 5))
// Bits von frame[29] außerhalb der Tasten (0x19) zählen nie
d = StickDecoder()
var fremdeBits = [[Int]?]()
for tief: UInt8 in [0, 0x01, 0, 0x08, 0, 0x10, 0, 0x19] { _ = d.ingest(abfrage27(0x10, tief)); fremdeBits.append(d.ingest(abfrage01())) }
pruefe("abfrage_fremde_bits: frame[29] = 0x01, 0x08, 0x10, 0x19 → nie ein 6. Wert", fremdeBits, Array(repeating: fuenf, count: 8))

// abfrage_rohbit_dauerhaft: frei gesehen je Rohbit von frame[29], nicht je abgeleiteter Taste. Ein dauerhaft gesetztes 0x80
// schießt auch dann nicht, wenn frame[28] dazwischen wechselt; eine beim Verbinden gehaltene Taste nicht nach einem Schalterwechsel
d = StickDecoder()
var dauerhaft = [[Int]?]()
for hoch: UInt8 in [0x10, 0x00, 0x10, 0x10, 0x20, 0x10] { _ = d.ingest(abfrage27(hoch, 0x80)); dauerhaft.append(d.ingest(abfrage01())) }
pruefe("abfrage_rohbit_dauerhaft: 0x80 immer gesetzt, frame[28] 0x10/0x00/0x20 → immer genau 5 Werte", dauerhaft, Array(repeating: fuenf, count: 6))
pruefe("abfrage_rohbit_dauerhaft: knoepfe 0, keine Taste gesehen", zustand(d), [0, 0])
d = StickDecoder()
var gehaltenSchalter = [[Int]?]()
for hoch: UInt8 in [0x20, 0x20, 0x10, 0x10] { _ = d.ingest(abfrage27(hoch, 0x80)); gehaltenSchalter.append(d.ingest(abfrage01())) }
pruefe("abfrage_gehalten_schalter: beim Verbinden gehalten, Schalter 0x20 → 0x10 → nie ein 6. Wert", gehaltenSchalter, Array(repeating: fuenf, count: 4))
// b1 braucht beide Rohbits 0x60 frei gesehen: Ist 0x20 von Anfang an gesetzt, zählt b1 nie (die übrigen Tasten schon)
d = StickDecoder()
var b1Dauer = [[Int]?]()
for tief: UInt8 in [0x20, 0x60, 0x20, 0x60] { _ = d.ingest(abfrage27(0x10, tief)); b1Dauer.append(d.ingest(abfrage01())) }
pruefe("abfrage_b1_dauerhaftes_0x20: 0x20 von Anfang an, 0x40 wechselt → b1 zählt nie", b1Dauer, Array(repeating: fuenf, count: 4))
_ = d.ingest(abfrage27(0x10, 0xA0))
pruefe("abfrage_b1_dauerhaftes_0x20: b2 (0x80) daneben zählt", [[d.knoepfe], d.ingest(abfrage01()) ?? []], [[0x200], fuenf + [65]])

// abfrage_dauerhaft: b2 schon beim Verbinden gesetzt → zählt erst nach dem Loslassen
d = StickDecoder()
_ = lies(&d, [abfrage27(0x10, 0x80), abfrage27(0x10, 0x80), abfrage27(0x10, 0x80)])
pruefe("abfrage_dauerhaft: 0x1080 von Anfang an → keine Taste, 5 Werte", [[d.knoepfe], d.ingest(abfrage01()) ?? []], [[0], fuenf])
_ = lies(&d, [abfrage27(0x10, 0), abfrage27(0x10, 0x80)])
pruefe("abfrage_dauerhaft: nach dem Loslassen zählt sie", [[d.knoepfe], d.ingest(abfrage01()) ?? []], [[0x200], fuenf + [65]])

// Push und Abfrage zugleich: jeder Weg setzt nur seine eigenen Bits
d = StickDecoder()
_ = lies(&d, [push(0), abfrage27(0x10, 0), abfrage27(0x10, 0x80)])
pruefe("beide_wege: Push ohne Taste lässt die 06/27-Taste stehen", [d.ingest(push(0)) ?? [], [d.knoepfe]], [fuenf + [65], [0x200]])
_ = d.ingest(abfrage27(0x10, 0))
pruefe("beide_wege: 06/27 losgelassen → 64", [d.ingest(push(0)) ?? [], [d.knoepfe]], [fuenf + [64], [0]])

// poll_unveraendert: Bytes des alten Codes vor der Änderung (gleich dem Linux-Projekt usatenko: send_duml 0x0a → 0x06, 0x40, 06/01)
let alt: [UInt8] = [0x55, 0x0D, 0x04, 0x33, 0x0A, 0x06, 0x34, 0x12, 0x40, 0x06, 0x01, 0x76, 0x75]
pruefe("poll_unveraendert: poll(0x1234)", StickDecoder.poll(0x1234), alt)
pruefe("poll_unveraendert: poll(0x1234, wrapped: true)", StickDecoder.poll(0x1234, wrapped: true), [0x55, 0xCC, 0x49, 0x57, 0x0D, 0x00, 0x00, 0x00] + alt)
var gleich = 0
for id: UInt16 in [0, 1, 5, 6, 0x1234, 0x34EB, 0xFFFE, 0xFFFF] {
    for w in [false, true] where StickDecoder.abfrage(id, befehl: 1, wrapped: w) == StickDecoder.poll(id, wrapped: w) { gleich += 1 }
}
pruefe("poll_unveraendert: abfrage(id, befehl: 1, wrapped:) == poll(id, wrapped:) für 8 Nummern × roh/wrapped", gleich, 16)

// abfrage_27
let a27 = StickDecoder.abfrage(0x1234, befehl: 0x27)
pruefe("abfrage_27: Länge 13, frame[10] = 0x27", [a27.count, Int(a27[10])], [13, 0x27])
pruefe("abfrage_27: Kopf und CRC gültig", [StickDecoder.header(a27[0..<3]) == a27[3], StickDecoder.crc(a27[0..<11]) == UInt16(a27[11]) | UInt16(a27[12]) << 8], [true, true])
pruefe("abfrage_27: Leseanfrage wie poll, nur Befehl und CRC anders", Array(a27[0..<10]), Array(alt[0..<10]))
pruefe("abfrage_27: Bytes wie im Linux-Projekt usatenko (send_duml 0x0a → 0x06, 0x40, 06/27)", a27, [0x55, 0x0D, 0x04, 0x33, 0x0A, 0x06, 0x34, 0x12, 0x40, 0x06, 0x27, 0x42, 0x31])
pruefe("abfrage_27: wrapped mit 55 CC-Umschlag", StickDecoder.abfrage(0x1234, befehl: 0x27, wrapped: true), [0x55, 0xCC, 0x49, 0x57, 0x0D, 0x00, 0x00, 0x00] + a27)

// befehl_fuer
pruefe("befehl_fuer: Anfragen 1 … 12", (1...12).map { StickDecoder.befehl(fuer: UInt16($0)) }, [1, 1, 1, 1, 1, 0x27, 1, 1, 1, 1, 1, 0x27])
let befehle = (1...600).map { StickDecoder.befehl(fuer: UInt16($0)) }
pruefe("befehl_fuer: 600 Anfragen → 500 × 06/01 und 100 × 06/27, nichts anderes",
       [befehle.filter { $0 == 1 }.count, befehle.filter { $0 == 0x27 }.count], [500, 100])

// stick_typ
d = StickDecoder()
pruefe("stick_typ: neuer Decoder → leer", d.stickTyp, "")
_ = d.ingest(push(0))
pruefe("stick_typ: nach Push 26 → 05/26", d.stickTyp, "05/26")
_ = d.ingest(abfrage01())
pruefe("stick_typ: nach 06/01 → 01/38", d.stickTyp, "01/38")
_ = d.ingest(abfrage27(0x10, 0))
pruefe("stick_typ: 06/27 ändert ihn nicht", d.stickTyp, "01/38")
pruefe("stick_typ: 06/27 ändert lastRCType nicht (Diagnose zeigt die Stickantwort), antwort27 eigens", [d.lastRCType, d.antwort27], ["01/38", "27/58 00 10 00"])
_ = d.ingest(rahmen(0x01, [UInt8](repeating: 4, count: 26)))
pruefe("stick_typ: lastRCType zeigt weiter jede andere 06-Antwort (01/39), stickTyp nur gültige Stickpakete", [d.lastRCType, d.stickTyp], ["01/39", "01/38"])
// stick_typ_ungueltig: ein verworfenes Stickpaket ändert stickTyp und stickTypen nicht
d = StickDecoder()
_ = d.ingest(abfrage01())
_ = d.ingest(rahmen(0x05, le(249) + Array(sticks[2...]) + [0, 0, 0]))
pruefe("stick_typ_ungueltig: nach 06/01 ein Push mit Querruder 249 → stickTyp bleibt 01/38", [d.stickTyp] + d.stickTypen, ["01/38", "01/38"])

// stick_typen: Paketarten der Verbindung, sortiert, für die Statuszeile („Paket 01/38 + 05/26“ statt Wechsel je Lesevorgang)
d = StickDecoder()
pruefe("stick_typen: neuer Decoder → leer", d.stickTypen, [])
_ = d.ingest(push(0))
pruefe("stick_typen: nach Push 26 → [05/26]", d.stickTypen, ["05/26"])
_ = lies(&d, [abfrage01(), push(0), abfrage01(), push(0), abfrage27(0x10, 0)])
pruefe("stick_typen: Push und 06/01 im Wechsel, dazu 06/27 → [01/38, 05/26], stickTyp das letzte Stickpaket", [d.stickTypen, [d.stickTyp]], [["01/38", "05/26"], ["05/26"]])
_ = d.ingest(push(0, bandbreite: 0))
pruefe("stick_typen: neue Länge (05/27) kommt dazu", d.stickTypen, ["01/38", "05/26", "05/27"])
_ = lies(&d, [23, 24, 25].map { n in rahmen(0x05, sticks + [UInt8](repeating: 0, count: n - 23)) })
pruefe("stick_typen: höchstens 4 Arten", d.stickTypen, ["01/38", "05/23", "05/26", "05/27"])
d = StickDecoder()
pruefe("stick_typen: neue Verbindung → leer", d.stickTypen, [])

// roh_anzeige: Rohbytes der Tasten für die Statuszeile (ungefiltert, hex)
d = StickDecoder()
pruefe("roh_anzeige: neuer Decoder → leer", d.rohAnzeige, "")
_ = d.ingest(push(0x80, schalter: 0x10))
pruefe("roh_anzeige: Push 26 → Roh frame[22] frame[23]", d.rohAnzeige, "Roh 10 80")
_ = d.ingest(push(0x48, radInfo: 0xFF, schalter: 0x38, bandbreite: 0x5A))
pruefe("roh_anzeige: Push 27 → Roh frame[22] frame[23] (ohne Rad-Info und Bandbreite)", d.rohAnzeige, "Roh 38 48")
_ = d.ingest(rahmen(0x05, sticks + [0, 0x30]))
pruefe("roh_anzeige: Push 25 → nur frame[22]", d.rohAnzeige, "Roh 30")
_ = d.ingest(rahmen(0x05, sticks + [0]))
pruefe("roh_anzeige: Push 24 → leer (frame[22] gehört zur Prüfsumme)", d.rohAnzeige, "")
_ = d.ingest(rahmen(0x05, sticks))
pruefe("roh_anzeige: Push 23 → leer", d.rohAnzeige, "")
d = StickDecoder()
_ = d.ingest(abfrage01())
pruefe("roh_anzeige: Abfrageweg ohne Antwort auf 06/27", d.rohAnzeige, "27 ohne Antwort")
_ = d.ingest(abfrage27(0x10, 0x80, vorne: 0x01))
pruefe("roh_anzeige: 06/27 mit 58 B → 27/58 frame[27] frame[28] frame[29]", [d.rohAnzeige, d.antwort27], ["27/58 01 10 80", "27/58 01 10 80"])
_ = d.ingest(abfrage27(0x10, 0x80, laenge: 57))
pruefe("roh_anzeige: 06/27 mit 57 B → nur 27/57", d.rohAnzeige, "27/57")
d = StickDecoder()
_ = lies(&d, [push(0, schalter: 0x10), abfrage01(), abfrage27(0x20, 0x04)])
pruefe("roh_anzeige: beide Wege → Push und 06/27", d.rohAnzeige, "Roh 10 00 · 27/58 00 20 04")
d = StickDecoder()
_ = d.ingest(abfrage27(0x10, 0))
pruefe("roh_anzeige: 06/27 vor dem ersten Sticksignal (Diagnose)", [d.rohAnzeige, d.lastRCType], ["27/58 00 10 00", ""])

// neu_verbunden: ein neuer StickDecoder beginnt wieder bei 5 Werten
d = StickDecoder()
_ = lies(&d, [push(0), push(0x10)])
pruefe("neu_verbunden: alter Decoder hat 6 Werte", d.ingest(push(0))?.count, 6)
d = StickDecoder()
pruefe("neu_verbunden: StickDecoder() neu → 5 Werte", d.ingest(push(0)), fuenf)
pruefe("neu_verbunden: knoepfe 0, keine Taste gesehen", zustand(d), [0, 0])

// abfrage_stumm: Bleiben die Antworten auf 06/27 aus, gelten ihre Tasten nach tastenFrist Antworten auf 06/01 als losgelassen,
// und ohne lesbaren Weg kommen wieder 5 Werte (Autofeuer): weder Dauerfeuer noch ohne Abzug
let frist = StickDecoder.tastenFrist
pruefe("abfrage_stumm: tastenFrist 30", frist, 30)
d = StickDecoder()
_ = lies(&d, [abfrage27(0x10, 0), abfrage27(0x10, 0x80)])
let stumm = (1...frist).map { _ in d.ingest(abfrage01()) }
pruefe("abfrage_stumm: gedrückt, dann \(frist - 1) × 06/01 ohne 06/27 → 65", stumm.prefix(frist - 1).filter { $0 != fuenf + [65] }.count, 0)
pruefe("abfrage_stumm: die \(frist). Antwort auf 06/01 → 5 Werte, knoepfe 0", [stumm.last ?? nil, [d.knoepfe]], [fuenf, [0]])
pruefe("abfrage_stumm: bleibt bei 5 Werten", lies(&d, [abfrage01(), abfrage01()]), [fuenf, fuenf])
_ = d.ingest(abfrage27(0x10, 0x80))
pruefe("abfrage_stumm: 06/27 wieder da, Taste weiter gehalten → 65 ohne erneutes Loslassen", d.ingest(abfrage01()), fuenf + [65])
_ = d.ingest(abfrage27(0x10, 0))
pruefe("abfrage_stumm: losgelassen → 64", d.ingest(abfrage01()), fuenf + [64])
d = StickDecoder()
_ = lies(&d, [abfrage27(0x10, 0), abfrage27(0x10, 0x80), abfrage27(0x10, 0)])
let losStumm = (1...frist).map { _ in d.ingest(abfrage01()) }
pruefe("abfrage_stumm: losgelassen, dann stumm → 64 bis zur Frist, danach 5 Werte (Autofeuer statt ohne Abzug)",
       [losStumm[frist - 2], losStumm[frist - 1]], [fuenf + [64], fuenf])
// Im normalen Takt (fünfmal 06/01, einmal 06/27) bleibt der Weg lesbar
d = StickDecoder()
_ = lies(&d, [abfrage27(0x10, 0), abfrage27(0x10, 0x80)])
var takt = [[Int]?]()
for _ in 0..<40 { takt += lies(&d, Array(repeating: abfrage01(), count: 5)); _ = d.ingest(abfrage27(0x10, 0x80)) }
pruefe("abfrage_stumm: Takt 5 × 06/01, 1 × 06/27, Taste gehalten → 200 × 65", takt.filter { $0 != fuenf + [65] }.count, 0)

// push_stumm: Laufen beide Wege und bleibt der Push aus, gelten seine Tasten nach tastenFrist Antworten auf 06/01 als losgelassen
d = StickDecoder()
_ = lies(&d, [push(0), push(0x10)])
let pushStumm = (1...frist).map { _ in d.ingest(abfrage01()) }
pruefe("push_stumm: Push-Taste gedrückt, dann nur noch 06/01 → 65 bis zur Frist, danach 5 Werte",
       [pushStumm[frist - 2], pushStumm[frist - 1], [d.knoepfe]], [fuenf + [65], fuenf, [0]])
_ = d.ingest(push(0x10))
pruefe("push_stumm: Push wieder da, Taste gehalten → 65", [d.ingest(push(0x10)) ?? [], [d.knoepfe]], [fuenf + [65], [0x10]])
// Nur der Push (ohne 06/01) wird nie stumm
d = StickDecoder()
_ = lies(&d, [push(0), push(0x10), push(0)])
let nurPush = lies(&d, (0..<200).map { _ in push(0) })
pruefe("push_stumm: nur Push, 200 Rahmen nach dem Loslassen → immer 64", nurPush.filter { $0 != fuenf + [64] }.count, 0)
// beide_lesbar: Push lesbar, 06/27 stumm mit zuletzt gedrückter Taste → kein Dauerfeuer, weiter 6 Werte vom Push
d = StickDecoder()
_ = lies(&d, [push(0), abfrage27(0x10, 0), abfrage27(0x10, 0x80)])
let beide = (1...frist).map { _ in d.ingest(push(0) + abfrage01()) }
pruefe("beide_lesbar: 06/27-Taste gedrückt, dann nur Push und 06/01 → 65 bis zur Frist, danach 64 (Push meldet weiter)",
       [beide[frist - 2], beide[frist - 1], [d.knoepfe]], [fuenf + [65], fuenf + [64], [0]])

// abfrage_laenge: 06/27 mit anderer Länge als 58 B zählt nie und stürzt nicht ab (14 B: frame[28] gibt es nicht)
for n in [14, 31, 57, 59] {
    var e = StickDecoder()
    _ = e.ingest(abfrage27(0x10, 0))
    let r = e.ingest(abfrage27(0x10, 0x80, laenge: n))
    pruefe("abfrage_laenge: 06/27 mit \(n) B → keine Stickwerte, knoepfe 0, antwort27 27/\(n)", [r == nil ? 1 : 0, e.knoepfe, e.antwort27 == "27/\(n)" ? 1 : 0], [1, 0, 1])
    pruefe("abfrage_laenge: 06/27 mit \(n) B → beim nächsten 06/01 5 Werte", e.ingest(abfrage01()), fuenf)
}
// abfrage_nur_27: andere 58-B-Rahmen aus Befehlssatz 06 liefern keine Tasten
for befehl: UInt8 in [0x26, 0x28, 0x01] {
    var e = StickDecoder()
    _ = lies(&e, [abfrage27(0x10, 0, befehl: befehl), abfrage27(0x10, 0x80, befehl: befehl)])
    pruefe("abfrage_nur_27: 06/" + String(format: "%02X", befehl) + " mit 58 B → keine Taste", [[e.knoepfe], e.ingest(abfrage01()) ?? []], [[0], fuenf])
}
// beide_wege_frei_getrennt: Ein Weg gibt die Rohbits des anderen nicht frei
d = StickDecoder()
_ = lies(&d, [abfrage27(0x10, 0x80), abfrage27(0x10, 0x80), push(0), abfrage27(0x10, 0x80)])
pruefe("beide_wege_frei_getrennt: 06/27 0x80 seit dem Verbinden, dazwischen Push 0 → keine Taste", [[d.knoepfe], d.ingest(abfrage01()) ?? []], [[0], fuenf])
d = StickDecoder()
_ = lies(&d, [push(0x90), push(0x90), abfrage27(0x10, 0)])
pruefe("beide_wege_frei_getrennt: Push 0x90 seit dem Verbinden, dazwischen 06/27 0 → keine Taste", [d.ingest(push(0x90)) ?? [], zustand(d)], [fuenf, [0, 0]])

// Bisherige Prüfungen unverändert: Bereich 250 … 1800, Rad außerhalb → 1024, Längen, Umschlag, geteilte Lesevorgänge
d = StickDecoder()
pruefe("bisher: Querruder 249 → kein Sticksignal", d.ingest(rahmen(0x05, le(249) + Array(sticks[2...]) + [0, 0, 0])), nil)
pruefe("bisher: Rad 2000 → 1024", d.ingest(rahmen(0x05, Array(sticks[0..<8]) + le(2000) + [0, 0, 0])), fuenf)
pruefe("bisher: Push mit 22 B → kein Sticksignal", d.ingest(rahmen(0x05, Array(sticks[0..<9]))), nil)
var kaputt = abfrage01(); kaputt[13] ^= 1
pruefe("bisher: falsche Prüfsumme → kein Sticksignal", d.ingest(kaputt), nil)
pruefe("bisher: 06/01 mit 37 oder 39 B → kein Sticksignal", [d.ingest(rahmen(0x01, [UInt8](repeating: 4, count: 24))) == nil, d.ingest(rahmen(0x01, [UInt8](repeating: 4, count: 26))) == nil], [true, true])
let teil = push(0)
pruefe("bisher: Rahmen über zwei Lesevorgänge verteilt", [d.ingest(Array(teil[0..<10])) == nil ? 1 : 0, d.ingest(Array(teil[10...])) == fuenf ? 1 : 0], [1, 1])
pruefe("bisher: 55 CC-Umschlag vor dem Rahmen", [d.ingest([0x55, 0xCC, 0x49, 0x57, 26, 0, 0, 0] + push(0)) == fuenf ? 1 : 0, d.mobileHeader ? 1 : 0], [1, 1])
// Ein verworfener Push (Stick außerhalb) zählt auch für die Tasten nicht
d = StickDecoder()
_ = lies(&d, [push(0), rahmen(0x05, le(249) + Array(sticks[2...]) + [0, 0, 0x10])])
pruefe("bisher: Push mit Stick außerhalb → Taste zählt nicht", zustand(d), [0, 0])

print(fehler == 0 ? "alle Prüfungen bestanden" : "\(fehler) Prüfungen fehlgeschlagen")
exit(fehler == 0 ? 0 : 1)
