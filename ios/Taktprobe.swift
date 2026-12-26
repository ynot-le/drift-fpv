import Foundation
import Metal

/// Nur mit Startargument --takt: alle 2 s dieselbe kleine GPU- und CPU-Aufgabe. Wird eine davon langsamer, ist ihr Takt gesunken.
final class Taktprobe {
    private let schlange: MTLCommandQueue, rechnen: MTLComputePipelineState, ablage: MTLBuffer
    private let uhr = DispatchSource.makeTimerSource(queue: DispatchQueue(label: "takt", qos: .userInteractive))
    init?(melden: @escaping (_ gpu: Double, _ cpu: Double) -> Void) {
        let text = """
        kernel void last(device float *o [[buffer(0)]], uint i [[thread_position_in_grid]]) {
            float4 v = float4(float(i) * 0.001f, 0.3f, 0.7f, 1.0f);
            for (int n = 0; n < 4000; n++) v = metal::fract(v.yzwx * 1.00013f + float4(0.0003f, 0.0002f, 0.0001f, 0.0004f));
            o[i] = v.x;
        }
        """
        guard let g = MTLCreateSystemDefaultDevice(), let s = g.makeCommandQueue(), let a = g.makeBuffer(length: 16384 * 4, options: .storageModePrivate),
              let f = try? g.makeLibrary(source: text, options: nil).makeFunction(name: "last"), let r = try? g.makeComputePipelineState(function: f) else { return nil }
        schlange = s; ablage = a; rechnen = r
        uhr.schedule(deadline: .now() + 2, repeating: 2)
        uhr.setEventHandler { [weak self] in
            guard let self else { return }                    // kleinster von fünf Werten, sonst zählt die Konkurrenz mit dem Spiel mit
            let gpu = (0..<5).map { _ in self.gpu() }.min()!, cpu = (0..<5).map { _ in Self.cpu() }.min()!
            DispatchQueue.main.async { melden(gpu, cpu) }
        }
        uhr.resume()
    }
    private func gpu() -> Double {
        guard let b = schlange.makeCommandBuffer(), let e = b.makeComputeCommandEncoder() else { return .infinity }
        e.setComputePipelineState(rechnen); e.setBuffer(ablage, offset: 0, index: 0)
        e.dispatchThreads(MTLSize(width: 16384, height: 1, depth: 1), threadsPerThreadgroup: MTLSize(width: 64, height: 1, depth: 1))
        e.endEncoding(); b.commit(); b.waitUntilCompleted()
        return (b.gpuEndTime - b.gpuStartTime) * 1000
    }
    private static var x: UInt64 = 1                          // Ergebnis behalten, sonst streicht der Übersetzer die Schleife
    private static func cpu() -> Double {
        let a = clock_gettime_nsec_np(CLOCK_UPTIME_RAW); var y = x
        for _ in 0..<1_000_000 { y ^= y << 13; y ^= y >> 7; y ^= y << 17 }
        x = y; return Double(clock_gettime_nsec_np(CLOCK_UPTIME_RAW) - a) / 1e6
    }
}
