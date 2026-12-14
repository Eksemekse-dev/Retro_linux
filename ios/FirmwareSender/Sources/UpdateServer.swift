import Combine
import Foundation
import Network

/// Serves the chosen update file to the console: GET /update on loopback.
/// The console reaches it through the USB cable (iproxy 1081 -> 17081).
final class UpdateServer: ObservableObject {
    static let port: UInt16 = 17081

    @Published private(set) var activity = ""

    private let queue = DispatchQueue(label: "pl.retrolinux.update")
    private var listener: NWListener?
    private var file: URL?

    func offer(_ url: URL?) {
        queue.sync { file = url }
        publish("")
    }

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
                    self.publish("Błąd serwera: \(error.localizedDescription)")
                    self.listener = nil
                    listener.cancel()
                    self.queue.asyncAfter(deadline: .now() + 2) {
                        if self.listener == nil { self.listen() }
                    }
                }
            }
            listener.newConnectionHandler = { [weak self] connection in
                guard let self else { return }
                connection.start(queue: self.queue)
                self.readRequest(connection, received: Data())
            }
            self.listener = listener
            listener.start(queue: queue)
        } catch {
            publish("Nie można uruchomić serwera: \(error.localizedDescription)")
        }
    }

    private func readRequest(_ connection: NWConnection, received: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 4096) { [weak self] data, _, isComplete, error in
            guard let self else { return }
            let request = received + (data ?? Data())
            if request.range(of: Data("\r\n\r\n".utf8)) != nil {
                self.respond(connection, request: String(decoding: request, as: UTF8.self))
            } else if isComplete || error != nil || request.count > 8192 {
                connection.cancel()
            } else {
                self.readRequest(connection, received: request)
            }
        }
    }

    private func respond(_ connection: NWConnection, request: String) {
        if request.hasPrefix("GET /health ") {
            let ready = self.file != nil
            let status = ready ? "200 OK" : "503 Service Unavailable"
            let body = ready ? "ready\n" : "waiting-for-file\n"
            let response = "HTTP/1.1 \(status)\r\nContent-Type: text/plain\r\nContent-Length: \(body.utf8.count)\r\nConnection: close\r\n\r\n\(body)"
            connection.send(content: Data(response.utf8), contentContext: .finalMessage,
                            isComplete: true, completion: .contentProcessed { _ in connection.cancel() })
            return
        }
        guard request.hasPrefix("GET /update "), let file,
              let handle = try? FileHandle(forReadingFrom: file),
              let size = (try? FileManager.default.attributesOfItem(atPath: file.path))?[.size] as? Int
        else {
            let missing = "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
            connection.send(content: Data(missing.utf8), contentContext: .finalMessage,
                            isComplete: true, completion: .contentProcessed { _ in connection.cancel() })
            return
        }
        let head = "HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\n"
            + "Content-Length: \(size)\r\nConnection: close\r\n\r\n"
        connection.send(content: Data(head.utf8), completion: .contentProcessed { [weak self] error in
            if error != nil { return connection.cancel() }
            self?.sendBody(connection, handle: handle, sent: 0, size: size)
        })
    }

    private func sendBody(_ connection: NWConnection, handle: FileHandle, sent: Int, size: Int) {
        let chunk = (try? handle.read(upToCount: 65536)) ?? nil
        guard let chunk, !chunk.isEmpty else {
            try? handle.close()
            publish(sent == size ? "Wysłano na konsolę." : "Wysyłanie przerwane.")
            connection.send(content: nil, contentContext: .finalMessage, isComplete: true,
                            completion: .contentProcessed { _ in connection.cancel() })
            return
        }
        connection.send(content: chunk, completion: .contentProcessed { [weak self] error in
            guard let self else { return }
            if error != nil {
                try? handle.close()
                self.publish("Wysyłanie przerwane.")
                return connection.cancel()
            }
            let total = sent + chunk.count
            if total / 1_000_000 != sent / 1_000_000 {
                self.publish("Wysyłanie aktualizacji: \(total * 100 / max(size, 1))%")
            }
            self.sendBody(connection, handle: handle, sent: total, size: size)
        })
    }

    private func publish(_ text: String) {
        DispatchQueue.main.async { self.activity = text }
    }
}
