import Combine
import Foundation
import Network

/// A small SOCKS5 server for the console. It listens on the loopback interface
/// only: the console reaches it through the USB cable (usbmux), and nothing on
/// the Wi-Fi network can use it. Names are resolved and connections are made by
/// the iPhone, over whatever Internet connection it has.
final class ProxyServer: ObservableObject {
    // Not 1080: proxy and VPN apps often hold that one. The console forwards
    // to this number (S23iphone-internet).
    static let port: UInt16 = 17080

    @Published private(set) var status = "Uruchamianie…"
    @Published private(set) var connections = 0
    @Published private(set) var total = 0

    private let queue = DispatchQueue(label: "pl.retrolinux.proxy")
    private var listener: NWListener?
    private var sessions: [ObjectIdentifier: ProxySession] = [:]

    /// Starts the listener unless it is already there. A second listener on the
    /// same port would fail with "Address already in use".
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
                switch state {
                case .ready:
                    self.publish("Gotowe. Podłącz konsolę kablem.")
                case .failed(let error):
                    if case .posix(.EADDRINUSE) = error {
                        self.publish("Port \(Self.port) zajmuje inna aplikacja. Wyłącz proxy lub VPN.")
                    } else {
                        self.publish("Błąd serwera: \(error.localizedDescription)")
                    }
                    self.listener = nil
                    listener.cancel()
                    // iOS may drop the listener in the background: try again.
                    self.queue.asyncAfter(deadline: .now() + 2) {
                        if self.listener == nil { self.listen() }
                    }
                default:
                    break
                }
            }
            listener.newConnectionHandler = { [weak self] connection in
                self?.accept(connection)
            }
            self.listener = listener
            listener.start(queue: queue)
        } catch {
            publish("Nie można uruchomić serwera: \(error.localizedDescription)")
        }
    }

    private func accept(_ connection: NWConnection) {
        let session = ProxySession(client: connection, queue: queue)
        let key = ObjectIdentifier(session)
        sessions[key] = session
        session.onClose = { [weak self] in
            self?.sessions[key] = nil
            self?.publishCount()
        }
        publishCount()
        DispatchQueue.main.async { self.total += 1 }
        session.start()
    }

    private func publish(_ text: String) {
        DispatchQueue.main.async { self.status = text }
    }

    private func publishCount() {
        let count = sessions.count
        DispatchQueue.main.async { self.connections = count }
    }
}

/// One SOCKS5 CONNECT request (RFC 1928, no authentication).
private final class ProxySession {
    var onClose: (() -> Void)?

    private let client: NWConnection
    private var server: NWConnection?
    private let queue: DispatchQueue
    private var finishedDirections = 0
    private var closed = false

    init(client: NWConnection, queue: DispatchQueue) {
        self.client = client
        self.queue = queue
    }

    func start() {
        client.stateUpdateHandler = { [weak self] state in
            if case .failed = state { self?.close() }
        }
        client.start(queue: queue)
        readGreeting()
    }

    private func read(_ count: Int, then: @escaping ([UInt8]) -> Void) {
        client.receive(minimumIncompleteLength: count, maximumLength: count) { [weak self] data, _, _, _ in
            guard let self, !self.closed else { return }
            guard let data, data.count == count else { return self.close() }
            then([UInt8](data))
        }
    }

    private func readGreeting() {
        read(2) { head in
            guard head[0] == 5, head[1] > 0 else { return self.close() }
            self.read(Int(head[1])) { methods in
                guard methods.contains(0) else { return self.reply([5, 0xFF], thenClose: true) }
                self.reply([5, 0], thenClose: false)
                self.readRequest()
            }
        }
    }

    private func readRequest() {
        read(4) { head in
            guard head[0] == 5 else { return self.close() }
            guard head[1] == 1 else { return self.fail(7) }  // only CONNECT
            switch head[3] {
            case 1:
                self.read(4) { bytes in
                    self.readPort(host: bytes.map(String.init).joined(separator: "."))
                }
            case 3:
                self.read(1) { length in
                    guard length[0] > 0 else { return self.close() }
                    self.read(Int(length[0])) { name in
                        self.readPort(host: String(decoding: name, as: UTF8.self))
                    }
                }
            case 4:
                self.read(16) { bytes in
                    let groups = stride(from: 0, to: 16, by: 2).map {
                        String(UInt16(bytes[$0]) << 8 | UInt16(bytes[$0 + 1]), radix: 16)
                    }
                    self.readPort(host: groups.joined(separator: ":"))
                }
            default:
                self.fail(8)
            }
        }
    }

    private func readPort(host: String) {
        read(2) { bytes in
            guard let port = NWEndpoint.Port(rawValue: UInt16(bytes[0]) << 8 | UInt16(bytes[1])) else {
                return self.fail(1)
            }
            self.connect(host: NWEndpoint.Host(host), port: port)
        }
    }

    private func connect(host: NWEndpoint.Host, port: NWEndpoint.Port) {
        let server = NWConnection(host: host, port: port, using: .tcp)
        self.server = server
        var connected = false
        server.stateUpdateHandler = { [weak self] state in
            guard let self, !self.closed else { return }
            switch state {
            case .ready:
                guard !connected else { return }
                connected = true
                self.reply([5, 0, 0, 1, 0, 0, 0, 0, 0, 0], thenClose: false)
                self.pipe(from: self.client, to: server)
                self.pipe(from: server, to: self.client)
            case .waiting, .failed:
                if connected { self.close() } else { self.fail(4) }
            default:
                break
            }
        }
        server.start(queue: queue)
    }

    private func pipe(from source: NWConnection, to target: NWConnection) {
        source.receive(minimumIncompleteLength: 1, maximumLength: 65536) { [weak self] data, _, isComplete, error in
            guard let self, !self.closed else { return }
            let last = isComplete || error != nil
            target.send(content: data,
                        contentContext: last ? .finalMessage : .defaultMessage,
                        isComplete: last,
                        completion: .contentProcessed { [weak self] sendError in
                guard let self, !self.closed else { return }
                if sendError != nil || error != nil { return self.close() }
                if !last { return self.pipe(from: source, to: target) }
                self.finishedDirections += 1
                if self.finishedDirections == 2 { self.close() }
            })
        }
    }

    private func reply(_ bytes: [UInt8], thenClose: Bool) {
        client.send(content: Data(bytes), completion: .contentProcessed { [weak self] error in
            if thenClose || error != nil { self?.close() }
        })
    }

    private func fail(_ code: UInt8) {
        reply([5, code, 0, 1, 0, 0, 0, 0, 0, 0], thenClose: true)
    }

    private func close() {
        guard !closed else { return }
        closed = true
        client.cancel()
        server?.cancel()
        onClose?()
    }
}
