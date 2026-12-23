import Foundation
import Vision
import AppKit
// Prints one JSON line per recognized text line: text and box [x1,y1,x2,y2] in thousandths, origin top-left.
let path = CommandLine.arguments[1]
guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(1) }
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.usesLanguageCorrection = false
let h = VNImageRequestHandler(cgImage: cg, options: [:])
try h.perform([req])
var out: [[String: Any]] = []
for o in req.results ?? [] {
  guard let c = o.topCandidates(1).first else { continue }
  let b = o.boundingBox
  out.append(["text": c.string, "conf": c.confidence, "box": [Int(b.minX*1000), Int((1-b.maxY)*1000), Int(b.maxX*1000), Int((1-b.minY)*1000)]])
}
let d = try JSONSerialization.data(withJSONObject: out, options: [])
print(String(data: d, encoding: .utf8)!)
