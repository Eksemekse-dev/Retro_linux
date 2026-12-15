// Runs the three iOS servers on a Mac for the CI test and checks FileBridgePath helpers.
import Foundation

assert(FileBridgePath.clean("/ports/../config//wifi.txt") == "ports/config/wifi.txt")
assert(FileBridgePath.join("roms/gba", "test.gba") == "roms/gba/test.gba")
assert(FileBridgePath.parent(of: "roms/gba/test.gba") == "roms/gba")
assert(FileBridgePath.isEditableText("run.sh"))
assert(!FileBridgePath.isEditableText("game.gba"))

let file = URL(fileURLWithPath: "/tmp/proxy-test.update")
try Data((0..<3_000_000).map { UInt8(truncatingIfNeeded: $0 &* 31) }).write(to: file)

let proxy = ProxyServer()
proxy.start()
proxy.start()

let updates = UpdateServer()
updates.offer(file)
updates.start()
updates.start()

let fileBridge = FileBridgeServer()
fileBridge.start()
fileBridge.start()

RunLoop.main.run(until: Date().addingTimeInterval(120))
