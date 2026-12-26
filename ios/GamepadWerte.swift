import Foundation

// Gamepad-Ausschläge (−1 … 1) in die Werte, die auch StickDecoder von der RC-N1 liefert:
// [links ←→, links ↑↓, rechts ←→, rechts ↑↓, Kamerarad], Mitte 1024, Vollausschlag ±660 (364 … 1684). In Mode 2 heißt das
// [Gieren, Schub, Rollen, Nicken]; andere Belegungen und Umkehr rechnet das Spiel um (src/belegung.js).
// Dazu kommt als 6. Wert, was an Tasten gedrückt ist (Bits, siehe tasten). Die RC-N1 schickt 5 Werte, ab dem ersten Tastendruck 6
// mit Bit 1 als Abzug und Bit 64 als ihrer Kennung (StickDecoder.kennungRC): Bit 64 hier nie vergeben.
// Keine eigene Totzone: GameController liefert die Achsen schon „deadzoned and saturated“ (GCControllerAxisInput.h),
// das Spiel zieht wie bei der RC-N1 noch 10 ab. Prüfung: test/gamepad.swift
enum GamepadWerte {
    static let mitte = 1024, hub = 660
    static func wert(_ v: Float) -> Int {
        guard v.isFinite else { return mitte }
        return mitte + Int((max(-1, min(1, v)) * Float(hub)).rounded())
    }
    // Je Stick erst x (←→), dann y (↑↓); y oben = +1 wie bei GameController
    static func probe(_ linksX: Float, _ linksY: Float, _ rechtsX: Float, _ rechtsY: Float, _ blick: Float, tasten: Int) -> [Int] {
        [wert(linksX), wert(linksY), wert(rechtsX), wert(rechtsY), wert(blick), tasten]
    }
    // Tasten als Bits: R1 = 1 (Abzug im Duell), L1 = 2, Kreuz = 4, Kreis = 8, Viereck = 16, Dreieck = 32 (64 ist die Kennung der RC-N1).
    // GameController benennt nach der Lage: buttonA = Kreuz, buttonB = Kreis, buttonX = Viereck, buttonY = Dreieck.
    static func tasten(r1: Bool, l1: Bool, kreuz: Bool, kreis: Bool, viereck: Bool, dreieck: Bool) -> Int {
        [r1, l1, kreuz, kreis, viereck, dreieck].enumerated().reduce(0) { $0 | ($1.element ? 1 << $1.offset : 0) }
    }
}
