import Foundation
import UIKit
import ExternalAccessory

// One negotiated accessory channel at a time. Nur Leseanfragen: Sticks (06/01) und Tasten (06/27),
// nie Befehle an Fernsteuerung, Drohne oder Kamera.
final class ControllerLink: NSObject, StreamDelegate {
    private let manager = EAAccessoryManager.shared()
    private var session: EASession?
    private var timer: Timer?
    private var decoder = StickDecoder()
    private var queue = [UInt8]()
    private var sequence: UInt16 = 0
    private var lastFrame: TimeInterval = 0
    private var opened: TimeInterval = 0
    private var latest: [Int]?
    private var channelIndex = 0
    private var report = ""
    private var channel = ""
    private var diagnostics = [String]()
    private var received = 0, sent = 0
    private var wrapped = false
    private var refresh: TimeInterval = 0
    // Rohbytes der Tasten in der Statuszeile (StickDecoder.rohAnzeige): höchstens alle 0,25 s neu, damit die Zeile lesbar bleibt,
    // sofort nur zusammen mit einer Änderung von „Taste 0x…“ (rohKnoepfe), damit beide zusammenpassen
    private var roh = ""
    private var rohBis: TimeInterval = 0
    private var rohKnoepfe = 0
    var onSample: (([Int]?, Int) -> Void)?
    var onStatus: ((String) -> Void)? {
        didSet { if !report.isEmpty { onStatus?(report) } }
    }
    private var count = 0, rate = 0
    private var mark: TimeInterval = 0
    private var requesting = false
    private var active = false
    private var now: TimeInterval { ProcessInfo.processInfo.systemUptime }

    override init() {
        super.init()
        let center = NotificationCenter.default
        for name in [Notification.Name.EAAccessoryDidConnect, .EAAccessoryDidDisconnect] {
            center.addObserver(self, selector: #selector(accessoriesChanged(_:)), name: name, object: nil)
        }
        // Keep working if the app uses a scene delegate instead of AppDelegate callbacks.
        center.addObserver(self, selector:#selector(becameActive(_:)), name:UIApplication.didBecomeActiveNotification, object:nil)
        center.addObserver(self, selector:#selector(willResign(_:)), name:UIApplication.willResignActiveNotification, object:nil)
        manager.registerForLocalNotifications()
        DispatchQueue.main.async { [weak self] in
            if UIApplication.shared.applicationState == .active { self?.start() }
        }
    }
    private func status(_ text: String) {
        let line = "RC2 · " + text
        if report != line {
            report = line
            onStatus?(line)
            print("[DRIFT] " + line)
        }
    }
    @objc private func accessoriesChanged(_ notice:Notification) { changed() }
    @objc private func becameActive(_ notice:Notification) { start() }
    @objc private func willResign(_ notice:Notification) { stop() }
    func start() {
        guard !active else { return }
        active = true
        changed()
    }
    func stop() { active = false; close() }
    private func close() {
        timer?.invalidate()
        timer = nil
        for stream in [session?.inputStream as Stream?, session?.outputStream as Stream?].compactMap({$0}) {
            stream.delegate = nil
            stream.remove(from: .main, forMode: .common)
            stream.close()
        }
        session = nil
        decoder = StickDecoder()
        queue.removeAll()
        lastFrame = 0; count = 0; rate = 0
        received = 0; sent = 0; refresh = 0; wrapped = false
        requesting = false; latest = nil; roh = ""; rohBis = 0; rohKnoepfe = 0
        onSample?(nil,0)
    }
    private func changed() {
        guard active else { return }
        channelIndex = 0
        diagnostics = []
        connect()
    }
    private var summary: String {
        let rc = decoder.lastRCType.isEmpty ? "" : " · RC " + decoder.lastRCType
        // Antwort auf 06/27 eigens, damit „RC ‹TT/n›“ die Stickantwort zeigt
        let tasten = decoder.antwort27.isEmpty ? "" : " · " + decoder.antwort27
        return "\(channel) · \(received) B empfangen · \(sent) B gesendet · \(decoder.packets) Pakete" + rc + tasten
    }
    private func next(_ reason:String) {
        diagnostics.append(summary + " · " + reason)
        connect()
    }
    private func connect() {
        close()
        guard active else { return }
        let available = manager.connectedAccessories.filter { $0.isConnected }
        let names = ["com.dji.logiclink","com.dji.protocol","com.dji.common"]
        let channels = names.flatMap { name in
            available.filter { $0.protocolStrings.contains(name) }.map { ($0,name) }
        }
        while channelIndex < channels.count {
            let (device,name) = channels[channelIndex]
            channelIndex += 1
            channel = String(name.dropFirst(8))
            guard let s = EASession(accessory: device, forProtocol: name),
                  let input = s.inputStream, let output = s.outputStream else {
                diagnostics.append(channel+" · Kanal belegt oder nicht freigegeben")
                continue
            }
            session = s
            opened = now; mark = opened
            for stream: Stream in [input,output] {
                stream.delegate = self
                stream.schedule(in: .main, forMode: .common)
                stream.open()
            }
            status(channel+" · Verbunden, prüfe Stickdaten")
            let t = Timer(timeInterval: 1.0/60, repeats: true) { [weak self] _ in self?.tick() }
            timer = t
            RunLoop.main.add(t, forMode: .common)
            return
        }
        if channels.isEmpty {
            let dji = Set(available.flatMap { $0.protocolStrings }.filter { $0.hasPrefix("com.dji.") })
            if available.isEmpty { status("iOS meldet kein passendes Zubehör. iPhone entsperren und Kabel neu verbinden.") }
            else if dji.isEmpty { status("Zubehör erkannt, kein DJI-Kanal freigegeben.") }
            else { status("Andere DJI-Kanäle: "+dji.sorted().joined(separator:", ")) }
        } else {
            status(diagnostics.joined(separator:" | "))
        }
        // Allow a delayed iOS accessory handshake, including when DJI Fly releases the session.
        let t = Timer(timeInterval: 6, repeats:false) { [weak self] _ in self?.changed() }
        timer = t
        RunLoop.main.add(t,forMode:.common)
    }
    private func tick() {
        let t = now
        let age = t - opened
        if lastFrame > 0 && t - lastFrame >= 0.3 {
            status("Signal unterbrochen")
            changed()
            return
        }
        if lastFrame == 0 {
            if age > 5 {
                next(received == 0 ? "Keine Antwort" : "Keine lesbaren Stickwerte")
                return
            }
            if t >= refresh { status(summary); refresh = t + 0.75 }
            if age > 0.75 { requesting = true }
            if queue.isEmpty {
                // A raw channel stays raw. Try the mobile envelope on LogicLink,
                // then fall back to the original format if no frame comes back.
                wrapped = decoder.mobileHeader || (channel == "logiclink" && age < 2.8 && decoder.packets == 0)
            }
        }
        if requesting && queue.isEmpty {
            sequence &+= 1
            // Jede 6. Anfrage liest statt der Sticks (06/01) die Tasten (06/27), es werden nicht mehr Anfragen als bisher.
            // Kommt der Push früh genug, bleibt requesting aus und es geht weiter keine Anfrage hinaus.
            queue = StickDecoder.abfrage(sequence, befehl: StickDecoder.befehl(fuer: sequence), wrapped: wrapped)
        }
        if !queue.isEmpty,let output=session?.outputStream,output.hasSpaceAvailable {
            let n = queue.withUnsafeBufferPointer { output.write($0.baseAddress!, maxLength:$0.count) }
            if n < 0 { next("Schreibfehler"); return }
            if n > 0 { sent += n; queue.removeFirst(n) }
        }
        if let sticks = latest { latest=nil; onSample?(sticks,rate) }
    }
    func stream(_ stream: Stream, handle eventCode: Stream.Event) {
        guard active, stream === session?.inputStream || stream === session?.outputStream else { return }
        if eventCode == .endEncountered || eventCode == .errorOccurred { next("Kanal geschlossen"); return }
        guard eventCode == .hasBytesAvailable, let input=stream as? InputStream else { return }
        var bytes = [UInt8](repeating:0,count:4096)
        for _ in 0..<8 where input.hasBytesAvailable {
            let n=input.read(&bytes,maxLength:4096)
            if n<0 { next("Lesefehler"); return }
            if n==0 { break }
            received += n
            if let sample=decoder.ingest(Array(bytes.prefix(n))) {
                lastFrame=now; latest=sample; count+=1
                if lastFrame-mark >= 0.5 {
                    rate=Int((Double(count)/(lastFrame-mark)).rounded()); mark=lastFrame; count=0
                }
                // Paketart zeigt, welcher Weg läuft (05/26 Push, 01/38 Abfrage, beide „01/38 + 05/26“), dahinter die Rohbytes
                // der Tasten für den Gerätetest. Solange eine Taste gedrückt ist, ihre Bits.
                if lastFrame >= rohBis || decoder.knoepfe != rohKnoepfe {
                    roh = decoder.rohAnzeige; rohBis = lastFrame + 0.25; rohKnoepfe = decoder.knoepfe
                }
                let paket = decoder.stickTypen.joined(separator: " + ") + (roh.isEmpty ? "" : " · " + roh)
                let taste = decoder.knoepfe != 0 ? String(format: " · Taste 0x%X", decoder.knoepfe) : ""
                status("RC-N1 · "+channel+" · Sticksignal aktiv · Paket "+paket+taste)
            }
        }
    }
}
