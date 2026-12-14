// Runs ProxyServer on a Mac for the CI test. Starting twice must be harmless.
import Foundation

let proxy = ProxyServer()
proxy.start()
proxy.start()
RunLoop.main.run(until: Date().addingTimeInterval(120))
