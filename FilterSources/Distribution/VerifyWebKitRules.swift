import AppKit
import CryptoKit
import Foundation
import WebKit

@main
struct VerifyWebKitRules {
    // Only WebKit rejecting the input may trigger withdrawal. File I/O,
    // signature errors, setup and store cleanup failures are separate.
    static let rejected: Int32 = 42
    static let native = ["ads.json", "privacy.json", "strong.json"]

    private struct Manifest: Decodable {
        struct Entry: Decodable {
            let name: String
            let byteCount: Int
            let sha256: String
        }
        let format: Int
        let version: String
        let files: [Entry]
    }

    private static func signedLists(_ directory: URL, day: String) throws -> [URL] {
        let manifest = try Data(contentsOf: directory.appendingPathComponent("manifest.json"))
        let signature = try Data(contentsOf: directory.appendingPathComponent("manifest.sig"))
        let value = ProcessInfo.processInfo.environment["NAGI_FILTER_PUBLIC_KEY"] ?? ""
        guard let data = Data(base64Encoded: value.trimmingCharacters(in: .whitespacesAndNewlines)),
              try Curve25519.Signing.PublicKey(rawRepresentation: data).isValidSignature(signature, for: manifest)
        else { throw CocoaError(.fileReadCorruptFile) }
        let list = try JSONDecoder().decode(Manifest.self, from: manifest)
        let expected = Set(native + ["advanced.txt", "nagi-site-ads.txt"])
        guard list.format == 1, list.version == day,
              day.range(of: #"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"#, options: .regularExpression) != nil,
              list.files.count == expected.count, Set(list.files.map(\.name)) == expected
        else { throw CocoaError(.fileReadCorruptFile) }
        let release = directory.appendingPathComponent("releases").appendingPathComponent(day)
        for entry in list.files {
            let contents = try Data(contentsOf: release.appendingPathComponent(entry.name))
            guard !contents.isEmpty, contents.count == entry.byteCount,
                  SHA256.hash(data: contents).map({ String(format: "%02x", $0) }).joined() == entry.sha256
            else { throw CocoaError(.fileReadCorruptFile) }
        }
        print("\(day) verified signature and \(list.files.count) file hashes")
        return native.map { release.appendingPathComponent($0) }
    }

    @MainActor
    static func main() async {
        do {
            let arguments = Array(CommandLine.arguments.dropFirst())
            let files: [URL]
            if arguments.first == "--signed" {
                guard arguments.count == 3 else { throw CocoaError(.fileReadInvalidFileName) }
                files = try signedLists(URL(fileURLWithPath: arguments[1]), day: arguments[2])
            } else {
                // The build tool also checks the native lists before signing.
                guard !arguments.isEmpty else { throw CocoaError(.fileReadInvalidFileName) }
                files = arguments.map { URL(fileURLWithPath: $0) }
            }
            _ = NSApplication.shared
            guard let store = WKContentRuleListStore.default() else { throw CocoaError(.fileReadUnknown) }
            for input in files {
                let data = try String(contentsOf: input, encoding: .utf8)
                let identifier = "nagi-filter-publish-\(UUID().uuidString)"
                do {
                    guard try await store.compileContentRuleList(forIdentifier: identifier, encodedContentRuleList: data) != nil
                    else { throw CocoaError(.fileReadUnknown) }
                } catch let error as WKError where error.code == .contentRuleListStoreCompileFailed {
                    FileHandle.standardError.write(Data("WebKit rejected \(input.lastPathComponent): \(error)\n".utf8))
                    exit(rejected)
                }
                try await store.removeContentRuleList(forIdentifier: identifier)
                print("WebKit compiled \(input.lastPathComponent)")
            }
        } catch {
            FileHandle.standardError.write(Data("Verification incomplete: \(error)\n".utf8))
            exit(1)
        }
    }
}
