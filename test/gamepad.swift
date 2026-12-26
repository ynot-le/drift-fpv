// Prüft die Umrechnung Gamepad → RC-N1-Werte und die Tasten-Bits (ios/GamepadWerte.swift), ohne iPhone.
//   d=$(mktemp -d); cp test/gamepad.swift $d/main.swift; swiftc $d/main.swift ios/GamepadWerte.swift -o $d/t && $d/t
// Das Spiel (src/game.js, Klasse V8) nimmt 4 bis 6 ganze Zahlen (den 6. erst mit dem Duell-Zusammenbau, er landet in this.tasten).
// Sticks und Kamerarad von 250 bis 1800, Mitte 1024, Achse = Vorzeichen · min(1, max(0, |w − 1024| − 10) / 650); Kamerarad (A8): Totzone 24, Teiler 636.
import Foundation

var fehler = 0
func pruefe(_ name: String, _ ist: [Int], _ soll: [Int]) {
    if ist == soll { print("OK   " + name) } else { fehler += 1; print("FEHL " + name + ": ist \(ist), soll \(soll)") }
}
func achse(_ w: Int) -> Double { let s = Double(w - 1024); return (s < 0 ? -1 : 1) * min(1, max(0, abs(s) - 10) / 650) }
func tasten(_ bits: Int) -> Int {
    GamepadWerte.tasten(r1: bits & 1 != 0, l1: bits & 2 != 0, kreuz: bits & 4 != 0, kreis: bits & 8 != 0, viereck: bits & 16 != 0, dreieck: bits & 32 != 0)
}

pruefe("Mitte, keine Taste", GamepadWerte.probe(0, 0, 0, 0, 0, tasten: 0), [1024, 1024, 1024, 1024, 1024, 0])
pruefe("Vollausschlag", [GamepadWerte.wert(1), GamepadWerte.wert(-1)], [1684, 364])
// Keine eigene Totzone: GameController liefert innerhalb seiner Totzone schon genau 0
pruefe("kleiner Ausschlag kommt an", [GamepadWerte.wert(0.01), GamepadWerte.wert(-0.01)], [1031, 1017])
pruefe("halber Weg", [GamepadWerte.wert(0.5), GamepadWerte.wert(-0.5)], [1354, 694])
pruefe("über 1 und kaputte Werte", [GamepadWerte.wert(1.3), GamepadWerte.wert(-7), GamepadWerte.wert(.nan), GamepadWerte.wert(.infinity)], [1684, 364, 1024, 1024])
// Reihenfolge der Sticks wie bei der RC-N1: [links ←→, links ↑↓, rechts ←→, rechts ↑↓, Kamerarad, Tasten]; in Mode 2 links hoch = Schub, rechts hoch = Nicken vorwärts
pruefe("Reihenfolge Mode 2", GamepadWerte.probe(0.5, 1, -1, 0.3, 0, tasten: 0), [1354, 1684, 364, 1222, 1024, 0])
pruefe("Kamerarad begrenzt", [GamepadWerte.probe(0, 0, 0, 0, 2, tasten: 0)[4], GamepadWerte.probe(0, 0, 0, 0, -0.5, tasten: 0)[4], GamepadWerte.probe(0, 0, 0, 0, .nan, tasten: 0)[4]], [1684, 694, 1024])

// Tasten: jede einzeln, in der Reihenfolge R1 (Abzug im Duell), L1, Kreuz, Kreis, Viereck, Dreieck
let einzeln = (0..<6).map { i in
    GamepadWerte.tasten(r1: i == 0, l1: i == 1, kreuz: i == 2, kreis: i == 3, viereck: i == 4, dreieck: i == 5)
}
pruefe("Tasten einzeln: R1 1, L1 2, Kreuz 4, Kreis 8, Viereck 16, Dreieck 32", einzeln, [1, 2, 4, 8, 16, 32])
pruefe("Tasten kombiniert: keine, R1+Kreuz, L1+Dreieck, Kreis+Viereck, R1+L1, alle", [
    GamepadWerte.tasten(r1: false, l1: false, kreuz: false, kreis: false, viereck: false, dreieck: false),
    GamepadWerte.tasten(r1: true, l1: false, kreuz: true, kreis: false, viereck: false, dreieck: false),
    GamepadWerte.tasten(r1: false, l1: true, kreuz: false, kreis: false, viereck: false, dreieck: true),
    GamepadWerte.tasten(r1: false, l1: false, kreuz: false, kreis: true, viereck: true, dreieck: false),
    GamepadWerte.tasten(r1: true, l1: true, kreuz: false, kreis: false, viereck: false, dreieck: false),
    GamepadWerte.tasten(r1: true, l1: true, kreuz: true, kreis: true, viereck: true, dreieck: true)], [0, 5, 34, 24, 3, 63])
pruefe("alle 64 Kombinationen ergeben je ihren eigenen Wert", (0..<64).map(tasten), Array(0..<64))

// Die ersten 5 Werte hängen nicht an den Tasten: bei allen 64 Tastenwerten gleich der Umrechnung über wert(), der 6. Wert ist die Taste
let stellungen: [[Float]] = [[0, 0, 0, 0, 0], [0.5, 1, -1, 0.3, 0], [-1, 1, 1, -1, 1], [0.01, -0.01, 0.37, -0.73, -0.5], [.nan, 2, -7, .infinity, 0.2]]
var abweichungen = 0
for s in stellungen {
    let ohne = s.map(GamepadWerte.wert)
    for t in 0..<64 {
        let p = GamepadWerte.probe(s[0], s[1], s[2], s[3], s[4], tasten: tasten(t))
        if Array(p.prefix(5)) != ohne || p.count != 6 || p[5] != t { abweichungen += 1 }
    }
}
pruefe("erste 5 Werte bei \(stellungen.count) Stellungen × 64 Tastenwerten unverändert, 6. Wert = Tasten", [abweichungen], [0])

// Was das Spiel daraus macht
let voll = GamepadWerte.probe(-1, 1, 1, -1, 1, tasten: 63)
pruefe("im Spiel: Vollausschlag = ±1", voll.prefix(4).map { Int(achse($0)) }, [-1, 1, 1, -1])
pruefe("im Spiel: 6 Werte, Sticks und Kamerarad gültig, Tasten 0 … 63",
       [voll.count, voll.prefix(5).allSatisfy { (250...1800).contains($0) } ? 1 : 0, (0...63).contains(voll[5]) ? 1 : 0], [6, 1, 1])
print(fehler == 0 ? "alle Prüfungen bestanden" : "\(fehler) Prüfungen fehlgeschlagen")
exit(fehler == 0 ? 0 : 1)
