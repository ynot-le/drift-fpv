import Foundation
import UIKit
import GameController

// PS5-Controller (DualSense), PS4-, Xbox- oder MFi-Gamepad statt der RC-N1, über Apples GameController.
// Koppeln in den iOS-Einstellungen unter Bluetooth. Liefert 60-mal je Sekunde dieselben Werte wie die RC-N1
// (GamepadWerte), in der Reihenfolge der Sticks wie bei der RC-N1. Welche Achse auf welchem Stick liegt (Mode 1 bis 4, Umkehr), entscheidet das Spiel: Setup › Stick-Belegung.
// Kamerarad: R2 oder Steuerkreuz hoch = Blick hoch, L2 oder Steuerkreuz runter = Blick runter.
// Als 6. Wert gehen R1, L1, Kreuz, Kreis, Viereck und Dreieck mit (GamepadWerte.tasten); R1 ist der Abzug im Duell.
// Solange ein Gamepad verbunden ist, hat es Vorrang vor der RC-N1 (App.swift).
final class GamepadLink: NSObject {
    var onSample: (([Int]?, Int) -> Void)?
    var onStatus: ((String) -> Void)? {
        didSet { onStatus?(report) }
    }
    private(set) var connected = false
    private var pad: GCController?
    private var timer: Timer?
    private var running = false
    private var report = ""

    override init() {
        super.init()
        let center = NotificationCenter.default
        for name in [Notification.Name.GCControllerDidConnect, .GCControllerDidDisconnect] {
            center.addObserver(self, selector:#selector(changed(_:)), name:name, object:nil)
        }
        center.addObserver(self, selector:#selector(becameActive(_:)), name:UIApplication.didBecomeActiveNotification, object:nil)
        center.addObserver(self, selector:#selector(willResign(_:)), name:UIApplication.willResignActiveNotification, object:nil)
        DispatchQueue.main.async { [weak self] in
            self?.running = UIApplication.shared.applicationState == .active
            self?.update()
        }
    }
    // Beim Trennen steht der Controller laut GCController.h nicht sicher schon nicht mehr in controllers(); er kommt als notice.object
    @objc private func changed(_ notice:Notification) {
        update(ohne: notice.name == .GCControllerDidDisconnect ? notice.object as? GCController : nil)
    }
    @objc private func becameActive(_ notice:Notification) { running = true; update() }
    @objc private func willResign(_ notice:Notification) { running = false; update() }

    private func update(ohne weg: GCController? = nil) {
        let da = GCController.controllers().filter { $0 !== weg && $0.extendedGamepad != nil }
        // Den bisherigen Controller behalten, solange er da ist, sonst den ersten verbliebenen
        let found = da.first { $0 === pad } ?? da.first
        if found !== pad {
            let wechsel = pad != nil
            pad = found
            connected = found != nil
            report = found.map { Self.name($0) + " · verbunden" } ?? ""
            onStatus?(report)
            // Trennen oder Wechsel auf einen anderen Controller pausiert den Flug, statt Knüppelstellungen einfach weiterzugeben
            if wechsel { onSample?(nil, 0) }
        }
        if running, pad != nil {
            guard timer == nil else { return }
            let t = Timer(timeInterval:1.0/60, repeats:true) { [weak self] _ in self?.tick() }
            timer = t
            RunLoop.main.add(t, forMode:.common)
        } else {
            timer?.invalidate()
            timer = nil
        }
    }
    private func tick() {
        guard let g = pad?.extendedGamepad else { return }
        let blick = g.rightTrigger.value - g.leftTrigger.value + (g.dpad.up.isPressed ? 1 : 0) - (g.dpad.down.isPressed ? 1 : 0)
        let tasten = GamepadWerte.tasten(r1: g.rightShoulder.isPressed, l1: g.leftShoulder.isPressed, kreuz: g.buttonA.isPressed,
                                         kreis: g.buttonB.isPressed, viereck: g.buttonX.isPressed, dreieck: g.buttonY.isPressed)
        onSample?(GamepadWerte.probe(g.leftThumbstick.xAxis.value, g.leftThumbstick.yAxis.value,
                                     g.rightThumbstick.xAxis.value, g.rightThumbstick.yAxis.value, blick, tasten: tasten), 60)
    }
    private static func name(_ p: GCController) -> String {
        switch p.extendedGamepad {
        case is GCDualSenseGamepad: return "PS5-Controller"
        case is GCDualShockGamepad: return "PS4-Controller"
        case is GCXboxGamepad: return "Xbox-Controller"
        default: return p.vendorName ?? "Gamepad"
        }
    }
}
