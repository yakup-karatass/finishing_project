import PDFKit
import AppKit
let d = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1]))!
print("pages", d.pageCount)
for i in CommandLine.arguments[2].split(separator: ",").map({Int($0)!}) where i < d.pageCount {
  let p = d.page(at: i)!; let r = p.bounds(for: .mediaBox)
  let img = NSImage(size: NSSize(width: r.width*1.3, height: r.height*1.3))
  img.lockFocus(); NSColor.white.set(); NSRect(origin: .zero, size: img.size).fill()
  let ctx = NSGraphicsContext.current!.cgContext; ctx.scaleBy(x: 1.3, y: 1.3); p.draw(with: .mediaBox, to: ctx); img.unlockFocus()
  let rep = NSBitmapImageRep(data: img.tiffRepresentation!)!
  try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "p\(i+1).png"))
}
