import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

let arguments = CommandLine.arguments
if arguments.count != 4 {
    fatalError("Usage: render_pdf input.pdf page-number output.png")
}
guard let document = CGPDFDocument(URL(fileURLWithPath: arguments[1]) as CFURL),
      let pageNumber = Int(arguments[2]), let page = document.page(at: pageNumber) else {
    fatalError("PDF or page unavailable")
}
let bounds = page.getBoxRect(.mediaBox)
let rotated = abs(page.rotationAngle) % 180 == 90
let width = rotated ? bounds.height : bounds.width
let height = rotated ? bounds.width : bounds.height
let scale: CGFloat = 1.5
guard let context = CGContext(data: nil, width: Int(width * scale),
                              height: Int(height * scale), bitsPerComponent: 8,
                              bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
                              bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else {
    fatalError("Bitmap context unavailable")
}
context.setFillColor(CGColor(gray: 1, alpha: 1))
context.fill(CGRect(x: 0, y: 0, width: width * scale, height: height * scale))
context.scaleBy(x: scale, y: scale)
context.concatenate(page.getDrawingTransform(.mediaBox,
    rect: CGRect(x: 0, y: 0, width: width, height: height), rotate: 0, preserveAspectRatio: true))
context.drawPDFPage(page)
guard let image = context.makeImage(),
      let destination = CGImageDestinationCreateWithURL(
        URL(fileURLWithPath: arguments[3]) as CFURL, UTType.png.identifier as CFString, 1, nil
      ) else {
    fatalError("PNG destination unavailable")
}
CGImageDestinationAddImage(destination, image, nil)
if !CGImageDestinationFinalize(destination) { fatalError("PNG output failed") }
print("Rendered page \(pageNumber) of \(document.numberOfPages)")
