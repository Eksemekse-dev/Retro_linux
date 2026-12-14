import SwiftUI
import UniformTypeIdentifiers
import UIKit
import CryptoKit

@main
struct RetroLinuxFirmwareSenderApp: App {
    var body: some Scene {
        WindowGroup {
            TabView {
                InternetView()
                    .tabItem { Label("Internet", systemImage: "network") }
                ContentView()
                    .tabItem { Label("Firmware", systemImage: "externaldrive") }
            }
        }
    }
}

struct ContentView: View {
    @State private var showingImporter = false
    @State private var exportURL: URL?
    @State private var status = "Wybierz paczkę aktualizacji .update."
    @State private var checksum = ""
    @State private var selectedName = ""

    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 18) {
                Image(systemName: "externaldrive.badge.arrow.up")
                    .font(.system(size: 48))
                    .frame(maxWidth: .infinity)
                    .padding(.top, 28)
                Text("Retro Linux Firmware")
                    .font(.title2.bold())
                    .frame(maxWidth: .infinity)
                Text("Przekaż paczkę aktualizacji na dysk RETROSHARE konsoli.")
                    .multilineTextAlignment(.center)
                    .frame(maxWidth: .infinity)
                Button {
                    showingImporter = true
                } label: {
                    Label("Wybierz plik .update", systemImage: "doc.badge.plus")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .padding(.top, 12)

                if !selectedName.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(selectedName).font(.headline)
                        Text("SHA-256").font(.caption.bold())
                        Text(checksum)
                            .font(.system(.caption2, design: .monospaced))
                            .textSelection(.enabled)
                    }
                    .padding()
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(.secondary.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
                }

                Text(status)
                    .font(.callout)
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)

                Spacer()
                Text("Wymaga, aby konsola udostępniała RETROSHARE jako pamięć USB. Sam kabel nie tworzy połączenia plikowego.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
            .padding()
            .navigationTitle("Wysyłanie firmware")
            .navigationBarTitleDisplayMode(.inline)
            .fileImporter(
                isPresented: $showingImporter,
                allowedContentTypes: [.data],
                allowsMultipleSelection: false
            ) { result in
                importPackage(result)
            }
            .sheet(item: Binding(
                get: { exportURL.map(ExportItem.init(url:)) },
                set: { exportURL = $0?.url }
            )) { item in
                ExportDocumentPicker(url: item.url) { success in
                    status = success
                        ? "Eksport zakończony. Wybierz wolumin RETROSHARE, jeśli jest widoczny w Plikach."
                        : "Eksport anulowany lub nieudany."
                    exportURL = nil
                }
                .ignoresSafeArea()
            }
        }
    }

    private func importPackage(_ result: Result<[URL], Error>) {
        do {
            let urls = try result.get()
            guard let source = urls.first else { return }
            guard source.pathExtension.lowercased() == "update" else {
                status = "Nieobsługiwany plik. Wybierz paczkę .update, nie surowy obraz .img."
                return
            }
            let accessed = source.startAccessingSecurityScopedResource()
            defer { if accessed { source.stopAccessingSecurityScopedResource() } }

            let destination = FileManager.default.temporaryDirectory
                .appendingPathComponent("retrolinux-" + UUID().uuidString + ".update")
            try FileManager.default.copyItem(at: source, to: destination)
            let data = try Data(contentsOf: destination, options: .mappedIfSafe)
            guard !data.isEmpty else {
                try? FileManager.default.removeItem(at: destination)
                status = "Wybrany plik jest pusty."
                return
            }
            selectedName = source.lastPathComponent
            checksum = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
            status = "Plik gotowy. W następnym oknie wybierz RETROSHARE jako miejsce eksportu."
            exportURL = destination
        } catch {
            status = "Nie udało się odczytać pliku: \(error.localizedDescription)"
        }
    }
}

private struct ExportItem: Identifiable {
    let id = UUID()
    let url: URL
}

private struct ExportDocumentPicker: UIViewControllerRepresentable {
    let url: URL
    let completion: (Bool) -> Void

    func makeCoordinator() -> Coordinator {
        Coordinator(completion: completion)
    }

    func makeUIViewController(context: Context) -> UIDocumentPickerViewController {
        let picker = UIDocumentPickerViewController(forExporting: [url], asCopy: true)
        picker.delegate = context.coordinator
        return picker
    }

    func updateUIViewController(_ controller: UIDocumentPickerViewController, context: Context) {}

    final class Coordinator: NSObject, UIDocumentPickerDelegate {
        let completion: (Bool) -> Void
        init(completion: @escaping (Bool) -> Void) { self.completion = completion }
        func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
            completion(!urls.isEmpty)
        }
        func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
            completion(false)
        }
    }
}
