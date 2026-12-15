import SwiftUI
import UniformTypeIdentifiers
import UIKit
import CryptoKit

@main
struct RetroLinuxFirmwareSenderApp: App {
    // All servers live as long as the app, whichever tab is shown.
    @StateObject private var proxy = ProxyServer()
    @StateObject private var updates = UpdateServer()
    @StateObject private var fileBridge = FileBridgeServer()
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            TabView {
                InternetView(proxy: proxy)
                    .tabItem { Label("Internet", systemImage: "network") }
                FilesView(bridge: fileBridge)
                    .tabItem { Label("Pliki", systemImage: "folder") }
                ContentView(updates: updates)
                    .tabItem { Label("Aktualizacja", systemImage: "arrow.down.circle") }
            }
            .onAppear { start() }
            .onChange(of: scenePhase) { phase in
                if phase == .active { start() }
            }
        }
    }

    private func start() {
        UIApplication.shared.isIdleTimerDisabled = true
        proxy.start()
        updates.start()
        fileBridge.start()
    }
}

struct ContentView: View {
    @ObservedObject var updates: UpdateServer
    @State private var showingImporter = false
    @State private var status = "Wybierz plik .update."
    @State private var selectedName = ""

    var body: some View {
        VStack(spacing: 18) {
            Image(systemName: "arrow.down.circle")
                .font(.system(size: 48))
            Text("Aktualizacja konsoli")
                .font(.title2.bold())
            Button {
                showingImporter = true
            } label: {
                Label("Wybierz plik .update", systemImage: "doc.badge.plus")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            if !selectedName.isEmpty {
                Text(selectedName).font(.headline)
            }
            Text(status)
                .multilineTextAlignment(.center)
            Text(updates.activity)
                .foregroundStyle(.secondary)
            Spacer()
            Text("Na konsoli: Ustawienia, potem Aktualizacja z iPhone. Gry, zapisy i ustawienia zostają.")
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
        .padding()
        .padding(.top, 28)
        .fileImporter(isPresented: $showingImporter, allowedContentTypes: [.data]) { result in
            importPackage(result)
        }
    }

    private func importPackage(_ result: Result<URL, Error>) {
        do {
            let source = try result.get()
            guard source.pathExtension.lowercased() == "update" else {
                status = "Wybierz plik .update, nie obraz .img ani archiwum .zip."
                return
            }
            let accessed = source.startAccessingSecurityScopedResource()
            defer { if accessed { source.stopAccessingSecurityScopedResource() } }
            let destination = FileManager.default.temporaryDirectory
                .appendingPathComponent("console.update")
            updates.offer(nil)
            try? FileManager.default.removeItem(at: destination)
            try FileManager.default.copyItem(at: source, to: destination)
            guard UpdatePackage.isValid(try Data(contentsOf: destination, options: .mappedIfSafe)) else {
                selectedName = ""
                status = "Plik jest uszkodzony albo nie jest aktualizacją Retro Linux."
                return
            }
            updates.offer(destination)
            selectedName = source.lastPathComponent
            status = "Plik gotowy. Uruchom aktualizację na konsoli."
        } catch {
            status = "Nie udało się odczytać pliku: \(error.localizedDescription)"
        }
    }
}

/// The footer written by image/make-update.py.
enum UpdatePackage {
    static func isValid(_ data: Data) -> Bool {
        guard data.count > 128 else { return false }
        let footer = String(decoding: data.suffix(128).filter { $0 != 0 }, as: UTF8.self)
        let fields = footer.split(whereSeparator: \.isWhitespace).map(String.init)
        guard fields.count == 4, fields[0] == "RETROLINUX-UPDATE1", fields[1] == "rg35xx-plus",
              Int(fields[3]) == data.count - 128 else { return false }
        let digest = SHA256.hash(data: data.prefix(data.count - 128))
        return digest.map { String(format: "%02x", $0) }.joined() == fields[2]
    }
}
