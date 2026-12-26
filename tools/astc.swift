// Packt Farbbilder für die Grafikkarte: ASTC mit allen Verkleinerungsstufen. swift tools/astc.swift <4|8> <bild.jpg> <ziel.bin>
// Dateikopf: 5 x UInt32 klein-endig (Kennung "ASTM", Blockgröße, Breite, Höhe, Stufen), dann die Stufen ab der größten.
// ImageIO legt ASTC mit der untersten Bildzeile zuerst ab. Genau so braucht es WebGL, das Gepacktes nicht selbst drehen kann.
import Foundation
import ImageIO
import CoreGraphics
let a = CommandLine.arguments, block = Int(a[1])!
guard let q = CGImageSourceCreateWithURL(URL(fileURLWithPath: a[2]) as CFURL, nil), let bild = CGImageSourceCreateImageAtIndex(q, 0, nil) else { fatalError("nicht lesbar: " + a[2]) }
var aus = Data(), b = bild.width, h = bild.height, stufen = 0
let raum = CGColorSpace(name: CGColorSpace.sRGB)!
func packen(_ b: Int, _ h: Int) -> Data {
    let c = CGContext(data: nil, width: b, height: h, bitsPerComponent: 8, bytesPerRow: b * 4, space: raum, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
    c.interpolationQuality = .high
    // Profil ignorieren: Normalenkarten und ORM dürfen nicht umgerechnet werden, Farbe ist ohnehin sRGB
    c.draw(bild.copy(colorSpace: bild.colorSpace?.model == .rgb ? raum : CGColorSpaceCreateDeviceGray()) ?? bild, in: CGRect(x: 0, y: 0, width: b, height: h))
    let d = NSMutableData(), ziel = CGImageDestinationCreateWithData(d, "org.khronos.astc" as CFString, 1, nil)!
    let o: [CFString: Any] = [kCGImagePropertyASTCBlockSize: block == 8 ? kCGImagePropertyASTCBlockSize8x8 : kCGImagePropertyASTCBlockSize4x4, kCGImageDestinationLossyCompressionQuality: 1.0]
    CGImageDestinationAddImage(ziel, c.makeImage()!, o as CFDictionary)
    guard CGImageDestinationFinalize(ziel) else { fatalError("ASTC fehlgeschlagen") }
    let r = d as Data, soll = ((b + block - 1) / block) * ((h + block - 1) / block) * 16
    guard r.count == soll + 16, Int(r[4]) == block, Int(r[5]) == block else { fatalError("unerwartet: \(r.count) statt \(soll + 16), Block \(r[4])x\(r[5])") }
    return r.subdata(in: 16..<r.count)
}
while true { aus.append(packen(b, h)); stufen += 1; if b == 1 && h == 1 { break }; b = max(1, b / 2); h = max(1, h / 2) }
var kopf = Data("ASTM".utf8)
for w in [block, bild.width, bild.height, stufen] { var v = UInt32(w).littleEndian; kopf.append(Data(bytes: &v, count: 4)) }
try! (kopf + aus).write(to: URL(fileURLWithPath: a[3]))
print(a[3], bild.width, "x", bild.height, stufen, "Stufen", (kopf.count + aus.count) / 1024, "KB")
