import AVFoundation
import MetalKit
import UIKit

/// Nur mit Startargument --ausloeser (zusammen mit --takt): Sobald der Grafikchip langsam geworden ist, der Reihe nach erlaubte Schalter
/// betätigen und mitschreiben, ob einer ihn wieder schnell macht. Zeilen: ausloeser;<name>;Grafikprobe vorher;nachher;Urteil
final class Ausloeser {
    private struct Schalter { let name: String; let an: () -> Void; let aus: () -> Void }
    private var schalter = [Schalter]()
    private var werte = [Double](), nummer = 0, seit = -1, vorher = 0.0
    private let melden: (String) -> Void
    private var halten = [Any]()

    init(ansicht: UIView, melden: @escaping (String) -> Void) {
        self.melden = melden
        let nichts = Schalter(name: "Kontrolle", an: {}, aus: {})
        let app = UIApplication.shared
        schalter = [
            nichts,
            Schalter(name: "Bildschirmsperre neu setzen", an: { app.isIdleTimerDisabled = false; app.isIdleTimerDisabled = true }, aus: {}),
            Schalter(name: "Aktivität userInteractive", an: { [weak self] in self?.halten = [ProcessInfo.processInfo.beginActivity(options: [.userInteractive, .latencyCritical], reason: "Flug")] },
                     aus: { [weak self] in (self?.halten.first as? NSObjectProtocol).map(ProcessInfo.processInfo.endActivity); self?.halten = [] }),
            Schalter(name: "Bildtakt fest 60", an: { [weak self] in
                guard let self else { return }
                let l = CADisplayLink(target: self, selector: #selector(self.leer)); l.preferredFrameRateRange = CAFrameRateRange(minimum: 60, maximum: 60, preferred: 60); l.add(to: .main, forMode: .common); self.halten = [l]
            }, aus: { [weak self] in (self?.halten.first as? CADisplayLink)?.invalidate(); self?.halten = [] }),
            Schalter(name: "Haptik", an: { let h = UIImpactFeedbackGenerator(style: .soft); h.prepare(); h.impactOccurred(intensity: 0.4) }, aus: {}),
            nichts,
            Schalter(name: "Helligkeit", an: { let b = UIScreen.main.brightness; UIScreen.main.brightness = b > 0.5 ? b - 0.02 : b + 0.02; DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { UIScreen.main.brightness = b } }, aus: {}),
            Schalter(name: "Tonsitzung", an: { let s = AVAudioSession.sharedInstance(); try? s.setCategory(.playback, options: .mixWithOthers); try? s.setActive(true) }, aus: {}),
            Schalter(name: "eigene Metal-Ansicht", an: { [weak self] in
                let m = MTKView(frame: CGRect(x: 0, y: 0, width: 2, height: 2), device: MTLCreateSystemDefaultDevice()); m.preferredFramesPerSecond = 60; m.isUserInteractionEnabled = false
                let z = Zeichner(m.device); m.delegate = z; ansicht.addSubview(m); self?.halten = [m, z as Any]
            }, aus: { [weak self] in (self?.halten.first as? UIView)?.removeFromSuperview(); self?.halten = [] })
        ]
        if #available(iOS 18.0, *) {
            schalter.append(Schalter(name: "UIUpdateLink", an: { [weak self] in
                let l = UIUpdateLink(view: ansicht) { _, _ in }; l.requiresContinuousUpdates = true; l.wantsLowLatencyEventDispatch = true; l.wantsImmediatePresentation = true; l.isEnabled = true; self?.halten = [l]
            }, aus: { [weak self] in (self?.halten.first as? UIUpdateLink)?.isEnabled = false; self?.halten = [] }))
        }
        schalter.append(Schalter(name: "App öffnet sich selbst", an: { if let u = URL(string: "driftneu://weiter") { app.open(u) } }, aus: {}))
        schalter.append(nichts)
    }
    @objc private func leer() {}

    /// Kommt alle 2 s mit dem neuen Wert der Grafikprobe, auf dem Hauptthread
    func wert(_ gpu: Double) {
        werte.append(gpu)
        guard nummer < schalter.count, werte.count > 4, let schnell = werte.min() else { return }
        if seit < 0 {                                        // auf den Einbruch warten: zwei langsame Werte hintereinander
            guard werte.suffix(2).allSatisfy({ $0 > schnell * 1.7 }) else { return }
            vorher = gpu; seit = 0; schalter[nummer].an(); return
        }
        seit += 1
        guard seit == 3 else { return }                      // drei Werte danach zählen, rund 6 s
        let nachher = werte.suffix(2).min()!
        melden(String(format: "messung;ausloeser;%@;%.2f;%.2f;%@", schalter[nummer].name, vorher, nachher, nachher < schnell * 1.5 ? "wieder schnell" : "bleibt langsam"))
        schalter[nummer].aus(); nummer += 1; seit = -1
        if nummer == schalter.count { melden("messung;ausloeser;fertig") }
    }
    private final class Zeichner: NSObject, MTKViewDelegate {
        private let schlange: MTLCommandQueue?
        init(_ g: MTLDevice?) { schlange = g?.makeCommandQueue() }
        func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}
        func draw(in view: MTKView) {
            guard let b = schlange?.makeCommandBuffer(), let p = view.currentRenderPassDescriptor, let d = view.currentDrawable else { return }
            b.makeRenderCommandEncoder(descriptor: p)?.endEncoding(); b.present(d); b.commit()
        }
    }
}
