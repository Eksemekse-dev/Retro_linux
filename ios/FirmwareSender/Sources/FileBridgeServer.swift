import Combine
import Foundation
import Network

struct RemoteFileEntry: Identifiable, Hashable {
    let name: String
    let isDir: Bool
    let size: Int64
    let mtime: TimeInterval
    let perms: String

    var id: String { name }
}

enum FileBridgeError: LocalizedError {
    case notConnected
    case protocolError(String)
    case remoteError(String)
    case encodingError

    var errorDescription: String? {
        switch self {
        case .notConnected:
            return "Konsola nie jest połączona po kablu USB."
        case .protocolError(let msg):
            return "Błąd protokołu: \(msg)"
        case .remoteError(let msg):
            return msg
        case .encodingError:
            return "Plik nie jest poprawnym tekstem UTF-8."
        }
    }
}

enum FileBridgePath {
    static let editableExtensions: Set<String> = [
        "txt", "conf", "cfg", "ini", "json", "sh", "py", "log", "md", "xml", "yaml", "yml"
    ]

    static func clean(_ path: String) -> String {
        let parts = path.split(separator: "/").filter { !$0.isEmpty && $0 != "." && $0 != ".." }
        return parts.joined(separator: "/")
    }

    static func join(_ dir: String, _ name: String) -> String {
        let cleanDir = clean(dir)
        let cleanName = name.replacingOccurrences(of: "/", with: "").trimmingCharacters(in: .whitespacesAndNewlines)
        if cleanName.isEmpty || cleanName == "." || cleanName == ".." {
            return cleanDir
        }
        return cleanDir.isEmpty ? cleanName : "\(cleanDir)/\(cleanName)"
    }

    static func parent(of path: String) -> String {
        let parts = clean(path).split(separator: "/")
        guard parts.count > 1 else { return "" }
        return parts.dropLast().joined(separator: "/")
    }

    static func isEditableText(_ filename: String) -> Bool {
        let ext = (filename as NSString).pathExtension.lowercased()
        return editableExtensions.contains(ext)
    }
}

/// Reverse-tunnel TCP bridge on 127.0.0.1:17082.
/// The RG35XX Plus connects via `iproxy 1082:17082` and executes JSON + binary file operations on `/userdata`.
final class FileBridgeServer: ObservableObject, @unchecked Sendable {
    static let port: UInt16 = 17082

    @Published private(set) var isConnected = false
    @Published private(set) var deviceName = ""
    @Published private(set) var statusMessage = "Oczekiwanie na konsolę po kablu…"
    @Published private(set) var transferProgress = ""

    private let queue = DispatchQueue(label: "pl.retrolinux.filebridge")
    private var listener: NWListener?
    private var connection: NWConnection?
    private var receiveBuffer = Data()
    private var pendingHandler: ((Result<(header: [String: Any], payload: Data?), Error>) -> Void)?
    private var pendingBinaryBytes: Int?
    private var pendingHeader: [String: Any]?
    private var nextID = 1

    func start() {
        queue.async { [weak self] in
            guard let self, self.listener == nil else { return }
            self.listen()
        }
    }

    private func listen() {
        let parameters = NWParameters.tcp
        parameters.allowLocalEndpointReuse = true
        parameters.requiredLocalEndpoint = .hostPort(
            host: "127.0.0.1", port: NWEndpoint.Port(rawValue: Self.port)!)
        do {
            let listener = try NWListener(using: parameters)
            listener.stateUpdateHandler = { [weak self, weak listener] state in
                guard let self, let listener, listener === self.listener else { return }
                if case .failed(let error) = state {
                    self.publishStatus(connected: false, device: "", message: "Błąd serwera plików: \(error.localizedDescription)")
                    self.listener = nil
                    listener.cancel()
                    self.queue.asyncAfter(deadline: .now() + 2) {
                        if self.listener == nil { self.listen() }
                    }
                }
            }
            listener.newConnectionHandler = { [weak self] conn in
                self?.accept(conn)
            }
            self.listener = listener
            listener.start(queue: queue)
        } catch {
            publishStatus(connected: false, device: "", message: "Nie można uruchomić mostka plików: \(error.localizedDescription)")
        }
    }

    private func accept(_ conn: NWConnection) {
        if let existing = connection {
            existing.cancel()
        }
        failPending(FileBridgeError.notConnected)
        connection = conn
        receiveBuffer.removeAll()
        pendingBinaryBytes = nil
        pendingHeader = nil

        conn.stateUpdateHandler = { [weak self, weak conn] state in
            guard let self, let conn, conn === self.connection else { return }
            switch state {
            case .failed, .cancelled:
                self.dropConnection(conn)
            default:
                break
            }
        }
        conn.start(queue: queue)
        readLoop(for: conn)
    }

    private func dropConnection(_ conn: NWConnection) {
        guard conn === connection else { return }
        connection = nil
        receiveBuffer.removeAll()
        pendingBinaryBytes = nil
        pendingHeader = nil
        failPending(FileBridgeError.notConnected)
        publishStatus(connected: false, device: "", message: "Oczekiwanie na konsolę po kablu…")
    }

    private func readLoop(for conn: NWConnection) {
        conn.receive(minimumIncompleteLength: 1, maximumLength: 65536) { [weak self, weak conn] data, _, isComplete, error in
            guard let self, let conn, conn === self.connection else { return }
            if let data, !data.isEmpty {
                self.receiveBuffer.append(data)
                self.processBuffer(for: conn)
            }
            if isComplete || error != nil {
                self.dropConnection(conn)
                return
            }
            self.readLoop(for: conn)
        }
    }

    private func processBuffer(for conn: NWConnection) {
        while true {
            if let expected = pendingBinaryBytes, let header = pendingHeader {
                guard receiveBuffer.count >= expected else { return }
                let start = receiveBuffer.startIndex
                let end = receiveBuffer.index(start, offsetBy: expected)
                let payload = Data(receiveBuffer[start..<end])
                receiveBuffer.removeSubrange(start..<end)
                pendingBinaryBytes = nil
                pendingHeader = nil
                completePending(.success((header, payload)))
                continue
            }

            guard let newlineIndex = receiveBuffer.firstIndex(of: 0x0A) else { return }
            let start = receiveBuffer.startIndex
            let lineData = Data(receiveBuffer[start..<newlineIndex])
            receiveBuffer.removeSubrange(start...newlineIndex)
            if lineData.isEmpty { continue }

            guard let json = try? JSONSerialization.jsonObject(with: Data(lineData)) as? [String: Any] else {
                completePending(.failure(FileBridgeError.protocolError("Nieprawidłowy JSON.")))
                continue
            }

            if (json["type"] as? String) == "hello" {
                let name = (json["device"] as? String) ?? "RG35XX Plus"
                publishStatus(connected: true, device: name, message: "Połączono z \(name) (/userdata)")
                continue
            }

            let ok = (json["ok"] as? Bool) ?? false
            if !ok {
                let msg = (json["error"] as? String) ?? "Nieznany błąd konsoli"
                completePending(.failure(FileBridgeError.remoteError(msg)))
                continue
            }

            if isExpectingBinaryRead, let size = json["size"] as? Int, size >= 0 {
                pendingHeader = json
                pendingBinaryBytes = size
                continue
            }
            completePending(.success((json, nil)))
        }
    }

    private var isExpectingBinaryRead = false

    private func failPending(_ error: Error) {
        guard let handler = pendingHandler else { return }
        pendingHandler = nil
        isExpectingBinaryRead = false
        DispatchQueue.main.async { handler(.failure(error)) }
    }

    private func completePending(_ result: Result<(header: [String: Any], payload: Data?), Error>) {
        guard let handler = pendingHandler else { return }
        pendingHandler = nil
        isExpectingBinaryRead = false
        DispatchQueue.main.async { handler(result) }
    }

    private func sendRPC(
        _ request: [String: Any],
        body: Data? = nil,
        expectBinaryRead: Bool = false,
        progress: ((Double) -> Void)? = nil
    ) async throws -> (header: [String: Any], payload: Data?) {
        try await withCheckedThrowingContinuation { continuation in
            queue.async { [weak self] in
                guard let self else {
                    return continuation.resume(throwing: FileBridgeError.notConnected)
                }
                guard let conn = self.connection else {
                    return continuation.resume(throwing: FileBridgeError.notConnected)
                }
                guard self.pendingHandler == nil else {
                    return continuation.resume(throwing: FileBridgeError.protocolError("Poprzednia operacja nadal trwa."))
                }
                var payloadDict = request
                payloadDict["id"] = String(self.nextID)
                self.nextID += 1

                guard var line = try? JSONSerialization.data(withJSONObject: payloadDict) else {
                    return continuation.resume(throwing: FileBridgeError.protocolError("Błąd serializacji."))
                }
                line.append(0x0A)

                self.isExpectingBinaryRead = expectBinaryRead
                self.pendingHandler = { result in
                    continuation.resume(with: result)
                }

                conn.send(content: line, completion: .contentProcessed { [weak self] error in
                    guard let self else { return }
                    if let error {
                        self.failPending(error)
                        return
                    }
                    if let body, !body.isEmpty {
                        self.sendBodyChunks(conn: conn, data: body, offset: 0, progress: progress)
                    } else {
                        progress?(1.0)
                    }
                })
            }
        }
    }

    private func sendBodyChunks(conn: NWConnection, data: Data, offset: Int, progress: ((Double) -> Void)?) {
        let total = data.count
        guard offset < total else {
            DispatchQueue.main.async {
                self.transferProgress = ""
                progress?(1.0)
            }
            return
        }
        let end = min(offset + 65536, total)
        let chunk = data.subdata(in: offset..<end)
        conn.send(content: chunk, completion: .contentProcessed { [weak self] error in
            guard let self else { return }
            if let error {
                self.failPending(error)
                return
            }
            let ratio = Double(end) / Double(max(total, 1))
            DispatchQueue.main.async {
                self.transferProgress = "Wysyłanie: \(Int(ratio * 100))%"
                progress?(ratio)
            }
            self.sendBodyChunks(conn: conn, data: data, offset: end, progress: progress)
        })
    }

    func list(path: String) async throws -> [RemoteFileEntry] {
        let (header, _) = try await sendRPC(["op": "list", "path": FileBridgePath.clean(path)])
        let rawEntries = (header["entries"] as? [[String: Any]]) ?? []
        return rawEntries.compactMap { item in
            guard let name = item["name"] as? String else { return nil }
            let isDir = (item["is_dir"] as? Bool) ?? false
            let size = (item["size"] as? NSNumber)?.int64Value ?? 0
            let mtime = (item["mtime"] as? NSNumber)?.doubleValue ?? 0
            let perms = (item["perms"] as? String) ?? ""
            return RemoteFileEntry(name: name, isDir: isDir, size: size, mtime: mtime, perms: perms)
        }
    }

    func readFile(path: String) async throws -> Data {
        let (_, payload) = try await sendRPC(["op": "read", "path": FileBridgePath.clean(path)], expectBinaryRead: true)
        return payload ?? Data()
    }

    func writeText(path: String, text: String) async throws {
        let data = Data(text.utf8)
        _ = try await sendRPC(["op": "write", "path": FileBridgePath.clean(path), "size": data.count], body: data)
    }

    func uploadData(path: String, data: Data, progress: ((Double) -> Void)? = nil) async throws {
        _ = try await sendRPC(["op": "upload", "path": FileBridgePath.clean(path), "size": data.count], body: data, progress: progress)
    }

    func mkdir(path: String) async throws {
        _ = try await sendRPC(["op": "mkdir", "path": FileBridgePath.clean(path)])
    }

    func delete(path: String) async throws {
        _ = try await sendRPC(["op": "delete", "path": FileBridgePath.clean(path)])
    }

    func rename(path: String, newPath: String) async throws {
        _ = try await sendRPC(["op": "rename", "path": FileBridgePath.clean(path), "new_path": FileBridgePath.clean(newPath)])
    }

    private func publishStatus(connected: Bool, device: String, message: String) {
        DispatchQueue.main.async {
            self.isConnected = connected
            self.deviceName = device
            self.statusMessage = message
            if !connected { self.transferProgress = "" }
        }
    }
}
