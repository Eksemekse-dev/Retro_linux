// Runs the two servers on a Mac for the CI test. Starting twice must be harmless.
import Foundation

let file = URL(fileURLWithPath: "/tmp/proxy-test.update")
try Data((0..<3_000_000).map { UInt8(truncatingIfNeeded: $0 &* 31) }).write(to: file)

let proxy = ProxyServer()
proxy.start()
proxy.start()
let updates = UpdateServer()
updates.offer(file)
updates.start()
updates.start()
RunLoop.main.run(until: Date().addingTimeInterval(120))
