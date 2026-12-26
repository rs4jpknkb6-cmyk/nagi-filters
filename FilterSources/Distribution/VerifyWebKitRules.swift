import AppKit
import Foundation
import WebKit

@main
struct VerifyWebKitRules {
    @MainActor
    static func main() async throws {
        _ = NSApplication.shared
        guard let store = WKContentRuleListStore.default() else { throw CocoaError(.fileReadUnknown) }
        for path in CommandLine.arguments.dropFirst() {
            let input = URL(fileURLWithPath: path)
            let data = try String(contentsOf: input, encoding: .utf8)
            let identifier = "nagi-filter-publish-\(UUID().uuidString)"
            guard try await store.compileContentRuleList(forIdentifier: identifier, encodedContentRuleList: data) != nil else {
                throw CocoaError(.fileReadCorruptFile)
            }
            try await store.removeContentRuleList(forIdentifier: identifier)
            print("WebKit compiled \(input.lastPathComponent)")
        }
    }
}
