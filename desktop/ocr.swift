import Foundation
import Vision
import PDFKit

// Read only the requested pages of the local PDF. Emit one JSON object per page.
guard CommandLine.arguments.count == 3,
      let doc = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1])) else { exit(1) }
for arg in CommandLine.arguments[2].split(separator: ",") {
    autoreleasepool {
        guard let i = Int(arg), let page = doc.page(at: i) else { return }
        let bounds = page.bounds(for: .cropBox)
        let edge = max(bounds.width, bounds.height)
        guard edge.isFinite, edge > 0 else { return }
        let image = page.thumbnail(of: NSSize(width: 2100*bounds.width/edge,
                                               height: 2100*bounds.height/edge), for: .cropBox)
        guard let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else { return }
        let req = VNRecognizeTextRequest()
        req.recognitionLevel = .accurate
        req.recognitionLanguages = ["ko-KR", "en-US"]
        req.usesLanguageCorrection = true
        do {
            try VNImageRequestHandler(cgImage: cg).perform([req])
            let observations = req.results ?? []
            var rows: [(String, Double)] = []
            for obs in observations {
                guard let best = obs.topCandidates(1).first else { continue }
                let line = best.string
                let box = obs.boundingBox
                let height = Double(box.height)
                let pos = Double(box.midY)
                if line.count < 2 || best.confidence < 0.18 { continue }
                // A large printed line near the top is usually a stronger page anchor.
                let rank = height * (0.55 + 0.45 * pos) * (line.count >= 4 ? 1.0 : 0.8)
                rows.append((line, rank))
            }
            if let top = rows.indices.max(by: { rows[$0].1 < rows[$1].1 }) {
                let heading = rows.remove(at: top)
                rows.insert(heading, at: 0)
            }
            let lines = rows.map { $0.0 }
            let data = try JSONSerialization.data(withJSONObject: ["page": i, "text": lines.joined(separator: "\n")])
            print(String(decoding: data, as: UTF8.self))
        } catch { return }
    }
}
