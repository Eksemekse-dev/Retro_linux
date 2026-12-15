import SwiftUI
import UniformTypeIdentifiers

struct FilesView: View {
    @ObservedObject var bridge: FileBridgeServer

    @State private var currentPath = ""
    @State private var entries: [RemoteFileEntry] = []
    @State private var isLoading = false
    @State private var errorMessage = ""
    @State private var infoBanner = ""

    @State private var showingImporter = false
    @State private var showingNewFolder = false
    @State private var newFolderName = ""

    @State private var editingTarget: EditingFile?
    @State private var deleteTarget: RemoteFileEntry?
    @State private var renameTarget: RemoteFileEntry?
    @State private var renameInput = ""

    private let quickDirs = ["", "roms", "ports", "config", "saves", "logs"]

    var body: some View {
        NavigationView {
            VStack(spacing: 0) {
                statusBar
                quickBar
                if !bridge.transferProgress.isEmpty {
                    HStack {
                        ProgressView()
                        Text(bridge.transferProgress).font(.caption)
                    }
                    .padding(.vertical, 6)
                }
                if !errorMessage.isEmpty {
                    Text(errorMessage)
                        .font(.footnote)
                        .foregroundStyle(.red)
                        .padding(.horizontal)
                        .padding(.vertical, 6)
                } else if !infoBanner.isEmpty {
                    Text(infoBanner)
                        .font(.footnote)
                        .foregroundStyle(.green)
                        .padding(.horizontal)
                        .padding(.vertical, 6)
                }

                List {
                    if !currentPath.isEmpty {
                        Button {
                            navigate(to: FileBridgePath.parent(of: currentPath))
                        } label: {
                            Label(".. (Wstecz)", systemImage: "arrow.uturn.backward")
                        }
                    }

                    ForEach(entries) { entry in
                        row(for: entry)
                            .swipeActions(edge: .trailing) {
                                Button(role: .destructive) {
                                    deleteTarget = entry
                                } label: {
                                    Label("Usuń", systemImage: "trash")
                                }
                            }
                            .contextMenu {
                                if !entry.isDir && FileBridgePath.isEditableText(entry.name) {
                                    Button {
                                        openEditor(for: entry)
                                    } label: {
                                        Label("Edytuj tekst", systemImage: "pencil")
                                    }
                                }
                                Button {
                                    renameTarget = entry
                                    renameInput = entry.name
                                } label: {
                                    Label("Zmień nazwę", systemImage: "character.cursor.ibeam")
                                }
                                Button(role: .destructive) {
                                    deleteTarget = entry
                                } label: {
                                    Label("Usuń", systemImage: "trash")
                                }
                            }
                    }
                }
                .listStyle(.plain)
                .overlay {
                    if isLoading {
                        ProgressView("Wczytywanie…")
                            .padding()
                            .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 12))
                    } else if entries.isEmpty && bridge.isConnected {
                        Text("Katalog jest pusty.")
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .navigationTitle("Pliki konsoli")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItemGroup(placement: .navigationBarTrailing) {
                    Button {
                        showingNewFolder = true
                    } label: {
                        Image(systemName: "folder.badge.plus")
                    }
                    .disabled(!bridge.isConnected)

                    Button {
                        showingImporter = true
                    } label: {
                        Image(systemName: "square.and.arrow.up")
                    }
                    .disabled(!bridge.isConnected)

                    Button {
                        refresh()
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    .disabled(!bridge.isConnected)
                }
            }
            .onAppear {
                if bridge.isConnected && entries.isEmpty {
                    refresh()
                }
            }
            .onChange(of: bridge.isConnected) { connected in
                if connected {
                    refresh()
                } else {
                    entries = []
                }
            }
            .fileImporter(isPresented: $showingImporter, allowedContentTypes: [.item]) { result in
                handleImport(result)
            }
            .alert("Nowy folder", isPresented: $showingNewFolder) {
                TextField("Nazwa folderu", text: $newFolderName)
                Button("Utwórz") { createFolder() }
                Button("Anuluj", role: .cancel) { newFolderName = "" }
            }
            .alert("Zmień nazwę", isPresented: Binding(
                get: { renameTarget != nil },
                set: { if !$0 { renameTarget = nil } }
            )) {
                TextField("Nowa nazwa", text: $renameInput)
                Button("Zapisz") { confirmRename() }
                Button("Anuluj", role: .cancel) { renameTarget = nil }
            }
            .alert("Usunąć z konsoli?", isPresented: Binding(
                get: { deleteTarget != nil },
                set: { if !$0 { deleteTarget = nil } }
            )) {
                Button("Usuń", role: .destructive) { confirmDelete() }
                Button("Anuluj", role: .cancel) { deleteTarget = nil }
            } message: {
                Text(deleteTarget?.name ?? "")
            }
            .sheet(item: $editingTarget) { target in
                TextEditorSheet(file: target) { updated in
                    saveEditedFile(path: target.path, content: updated)
                }
            }
        }
    }

    private var statusBar: some View {
        HStack(spacing: 8) {
            Circle()
                .fill(bridge.isConnected ? Color.green : Color.orange)
                .frame(width: 10, height: 10)
            Text(bridge.statusMessage)
                .font(.caption)
                .lineLimit(1)
            Spacer()
            Text(currentPath.isEmpty ? "/userdata" : "/userdata/\(currentPath)")
                .font(.caption.monospaced())
                .foregroundStyle(.secondary)
                .lineLimit(1)
        }
        .padding(.horizontal)
        .padding(.vertical, 8)
        .background(Color(.secondarySystemBackground))
    }

    private var quickBar: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(quickDirs, id: \.self) { dir in
                    Button(dir.isEmpty ? "userdata" : dir) {
                        navigate(to: dir)
                    }
                    .buttonStyle(.bordered)
                    .tint(currentPath == dir ? .accentColor : .secondary)
                    .controlSize(.small)
                }
            }
            .padding(.horizontal)
            .padding(.vertical, 6)
        }
    }

    @ViewBuilder
    private func row(for entry: RemoteFileEntry) -> some View {
        Button {
            if entry.isDir {
                navigate(to: FileBridgePath.join(currentPath, entry.name))
            } else if FileBridgePath.isEditableText(entry.name) {
                openEditor(for: entry)
            } else {
                renameTarget = entry
                renameInput = entry.name
            }
        } label: {
            HStack(spacing: 12) {
                Image(systemName: iconName(for: entry))
                    .foregroundStyle(entry.isDir ? .blue : .secondary)
                    .frame(width: 24)
                VStack(alignment: .leading, spacing: 2) {
                    Text(entry.name)
                        .foregroundStyle(.primary)
                        .lineLimit(1)
                    if !entry.isDir {
                        Text(ByteCountFormatter.string(fromByteCount: entry.size, countStyle: .file))
                            .font(.caption2)
                            .foregroundStyle(.secondary)
                    }
                }
                Spacer()
                if entry.isDir {
                    Image(systemName: "chevron.right")
                        .font(.caption)
                        .foregroundStyle(.tertiary)
                } else if FileBridgePath.isEditableText(entry.name) {
                    Image(systemName: "pencil")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }
        }
    }

    private func iconName(for entry: RemoteFileEntry) -> String {
        if entry.isDir { return "folder.fill" }
        if entry.name.lowercased().hasSuffix(".sh") { return "terminal" }
        if FileBridgePath.isEditableText(entry.name) { return "doc.text" }
        return "doc"
    }

    private func navigate(to path: String) {
        currentPath = FileBridgePath.clean(path)
        refresh()
    }

    private func refresh() {
        guard bridge.isConnected else { return }
        isLoading = true
        errorMessage = ""
        Task {
            do {
                let items = try await bridge.list(path: currentPath)
                entries = items
            } catch {
                errorMessage = error.localizedDescription
            }
            isLoading = false
        }
    }

    private func handleImport(_ result: Result<URL, Error>) {
        do {
            let source = try result.get()
            let accessed = source.startAccessingSecurityScopedResource()
            defer { if accessed { source.stopAccessingSecurityScopedResource() } }
            let data = try Data(contentsOf: source, options: .mappedIfSafe)
            let remotePath = FileBridgePath.join(currentPath, source.lastPathComponent)
            errorMessage = ""
            infoBanner = ""
            Task {
                do {
                    try await bridge.uploadData(path: remotePath, data: data)
                    infoBanner = "Wysłano: \(source.lastPathComponent)"
                    refresh()
                } catch {
                    errorMessage = error.localizedDescription
                }
            }
        } catch {
            errorMessage = "Nie udało się otworzyć pliku: \(error.localizedDescription)"
        }
    }

    private func openEditor(for entry: RemoteFileEntry) {
        let remotePath = FileBridgePath.join(currentPath, entry.name)
        isLoading = true
        errorMessage = ""
        Task {
            do {
                let data = try await bridge.readFile(path: remotePath)
                guard let text = String(data: data, encoding: .utf8) else {
                    throw FileBridgeError.encodingError
                }
                editingTarget = EditingFile(path: remotePath, name: entry.name, text: text)
            } catch {
                errorMessage = error.localizedDescription
            }
            isLoading = false
        }
    }

    private func saveEditedFile(path: String, content: String) {
        Task {
            do {
                try await bridge.writeText(path: path, text: content)
                infoBanner = "Zapisano zmiany na konsoli."
                refresh()
            } catch {
                errorMessage = error.localizedDescription
            }
        }
    }

    private func createFolder() {
        let target = FileBridgePath.join(currentPath, newFolderName)
        newFolderName = ""
        guard !target.isEmpty else { return }
        Task {
            do {
                try await bridge.mkdir(path: target)
                refresh()
            } catch {
                errorMessage = error.localizedDescription
            }
        }
    }

    private func confirmRename() {
        guard let target = renameTarget else { return }
        let oldPath = FileBridgePath.join(currentPath, target.name)
        let newPath = FileBridgePath.join(currentPath, renameInput)
        renameTarget = nil
        guard !newPath.isEmpty, oldPath != newPath else { return }
        Task {
            do {
                try await bridge.rename(path: oldPath, newPath: newPath)
                refresh()
            } catch {
                errorMessage = error.localizedDescription
            }
        }
    }

    private func confirmDelete() {
        guard let target = deleteTarget else { return }
        let path = FileBridgePath.join(currentPath, target.name)
        deleteTarget = nil
        Task {
            do {
                try await bridge.delete(path: path)
                infoBanner = "Usunięto: \(target.name)"
                refresh()
            } catch {
                errorMessage = error.localizedDescription
            }
        }
    }
}

private struct EditingFile: Identifiable {
    let id = UUID()
    let path: String
    let name: String
    let text: String
}

private struct TextEditorSheet: View {
    let file: EditingFile
    let onSave: (String) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var text: String

    init(file: EditingFile, onSave: @escaping (String) -> Void) {
        self.file = file
        self.onSave = onSave
        _text = State(initialValue: file.text)
    }

    var body: some View {
        NavigationView {
            TextEditor(text: $text)
                .font(.system(.body, design: .monospaced))
                .padding(8)
                .navigationTitle(file.name)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("Anuluj") { dismiss() }
                    }
                    ToolbarItem(placement: .confirmationAction) {
                        Button("Zapisz na konsoli") {
                            onSave(text)
                            dismiss()
                        }
                    }
                }
        }
    }
}
