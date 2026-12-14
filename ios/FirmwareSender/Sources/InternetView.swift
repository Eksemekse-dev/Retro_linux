import SwiftUI

struct InternetView: View {
    @ObservedObject var proxy: ProxyServer

    var body: some View {
        VStack(spacing: 18) {
            Image(systemName: "cable.connector")
                .font(.system(size: 48))
            Text("Internet dla konsoli")
                .font(.title2.bold())
            Text(proxy.status)
                .multilineTextAlignment(.center)
            Text("Połączenia z konsoli: \(proxy.total), otwarte: \(proxy.connections)")
                .foregroundStyle(.secondary)
            Spacer()
            Text("Zostaw tę aplikację otwartą. Po przejściu w tło iOS ją usypia i konsola traci Internet. Konsola korzysta z Wi-Fi lub danych komórkowych iPhone'a.")
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
        .padding()
        .padding(.top, 28)
    }
}
