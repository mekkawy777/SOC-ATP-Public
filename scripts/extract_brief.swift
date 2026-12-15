import Foundation
import PDFKit

let url = URL(fileURLWithPath: CommandLine.arguments[1])
guard let document = PDFDocument(url: url) else { fatalError("Cannot open course brief") }
for number in [1, 2, 7, 11] {
    guard let content = document.page(at: number - 1)?.string else {
        fatalError("Cannot extract page \(number)")
    }
    print("## Course brief page \(number)\n\n\(content)\n")
}
