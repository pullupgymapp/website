// Lifts the foreground subject (hand + phone) out of a photo with Apple's Vision framework.
// Usage: swift lift.swift <in.jpg> <out-dir>
// Writes: lifted.png (RGBA, uncropped), mask-all.png, and mask-<n>.png for each instance.
import Foundation
import Vision
import CoreImage
import ImageIO

let args = CommandLine.arguments
let inURL = URL(fileURLWithPath: args[1])
let outDir = URL(fileURLWithPath: args[2], isDirectory: true)

let handler = VNImageRequestHandler(url: inURL, options: [:])
let request = VNGenerateForegroundInstanceMaskRequest()
try handler.perform([request])
guard let result = request.results?.first else {
    print("no subject found")
    exit(1)
}

let ctx = CIContext()
let srgb = CGColorSpace(name: CGColorSpace.sRGB)!
let gray = CGColorSpace(name: CGColorSpace.linearGray)!

print("instances:", Array(result.allInstances))
for i in result.allInstances {
    let m = try result.generateScaledMaskForImage(forInstances: IndexSet(integer: i), from: handler)
    let ci = CIImage(cvPixelBuffer: m)
    try ctx.writePNGRepresentation(of: ci, to: outDir.appendingPathComponent("mask-\(i).png"), format: .L8, colorSpace: gray)
    print("instance", i, "extent", ci.extent)
}

let all = try result.generateScaledMaskForImage(forInstances: result.allInstances, from: handler)
try ctx.writePNGRepresentation(of: CIImage(cvPixelBuffer: all), to: outDir.appendingPathComponent("mask-all.png"), format: .L8, colorSpace: gray)

let lifted = try result.generateMaskedImage(ofInstances: result.allInstances, from: handler, croppedToInstancesExtent: false)
try ctx.writePNGRepresentation(of: CIImage(cvPixelBuffer: lifted), to: outDir.appendingPathComponent("lifted.png"), format: .RGBA8, colorSpace: srgb)
print("done")
