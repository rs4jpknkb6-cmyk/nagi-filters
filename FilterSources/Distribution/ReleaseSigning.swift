import CryptoKit
import Foundation

let arguments = Array(CommandLine.arguments.dropFirst())
let environment = ProcessInfo.processInfo.environment

switch arguments.first {
case "keygen" where arguments.count == 3:
    let secret = URL(fileURLWithPath: arguments[1])
    let publicKey = URL(fileURLWithPath: arguments[2])
    let key = Curve25519.Signing.PrivateKey()
    // Create without replacing an existing key. The command never prints the secret.
    guard !FileManager.default.fileExists(atPath: secret.path),
          !FileManager.default.fileExists(atPath: publicKey.path) else { throw CocoaError(.fileWriteFileExists) }
    let permissions = umask(0o077)
    defer { umask(permissions) }
    try key.rawRepresentation.base64EncodedData().write(to: secret, options: .withoutOverwriting)
    try key.publicKey.rawRepresentation.base64EncodedData().write(to: publicKey, options: .withoutOverwriting)
case "sign" where arguments.count == 3:
    guard let encoded = environment["NAGI_FILTER_SIGNING_KEY"],
          let secret = Data(base64Encoded: encoded.trimmingCharacters(in: .whitespacesAndNewlines)) else {
        throw CocoaError(.fileReadNoPermission)
    }
    let key = try Curve25519.Signing.PrivateKey(rawRepresentation: secret)
    guard let expected = environment["NAGI_FILTER_PUBLIC_KEY"],
          Data(base64Encoded: expected.trimmingCharacters(in: .whitespacesAndNewlines)) == key.publicKey.rawRepresentation else {
        throw CocoaError(.fileReadCorruptFile)
    }
    let manifest = try Data(contentsOf: URL(fileURLWithPath: arguments[1]))
    try key.signature(for: manifest).write(to: URL(fileURLWithPath: arguments[2]), options: .withoutOverwriting)
default:
    FileHandle.standardError.write(Data("Usage: ReleaseSigning.swift keygen <private-file> <public-file> | sign <manifest> <signature>\n".utf8))
    exit(2)
}
