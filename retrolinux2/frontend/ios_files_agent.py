#!/usr/bin/env python3
"""Reverse-tunnel file management agent for Retro Linux iOS app over iproxy (:1082 -> :17082)."""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import stat
import sys
import time
from pathlib import Path, PurePosixPath

CHUNK_SIZE = 65536
MAX_READ_BYTES = 2 * 1024 * 1024


class SandboxError(ValueError):
    """Raised when a client tries to access a path outside /userdata."""


def allowed_roots(userdata_root: Path, share_root: Path | None = None) -> list[Path]:
    roots = [Path(os.path.realpath(userdata_root))]
    if share_root is None:
        env_share = os.environ.get("RETRO_SHARE", "/share")
        share_root = Path(env_share) if env_share else None
    if share_root is not None and share_root.exists():
        # S11userdata symlinks /userdata/{roms,logs,bios,config,ports} -> /share/...
        share_real = Path(os.path.realpath(share_root))
        for sub in ("roms", "logs", "bios", "config", "ports"):
            link = userdata_root / sub
            if link.is_symlink():
                try:
                    target = Path(os.path.realpath(link))
                    if target == share_real or share_real in target.parents:
                        if share_real not in roots:
                            roots.append(share_real)
                        break
                except OSError:
                    pass
    return roots


def normalize_rel_path(raw: str) -> PurePosixPath:
    cleaned = (raw or "").strip().replace("\\", "/").lstrip("/")
    if not cleaned or cleaned == ".":
        return PurePosixPath(".")
    parts: list[str] = []
    for part in cleaned.split("/"):
        if not part or part == ".":
            continue
        if part == "..":
            raise SandboxError("Nieprawidłowa ścieżka ('..' jest zabronione).")
        parts.append(part)
    return PurePosixPath(*parts) if parts else PurePosixPath(".")


def resolve_safe_path(userdata_root: Path, raw_path: str, share_root: Path | None = None) -> tuple[PurePosixPath, Path]:
    rel = normalize_rel_path(raw_path)
    roots = allowed_roots(userdata_root, share_root)
    candidate = userdata_root if rel == PurePosixPath(".") else userdata_root / Path(*rel.parts)
    real = Path(os.path.realpath(candidate))
    if not any(real == r or r in real.parents for r in roots):
        raise SandboxError("Dostęp poza katalog /userdata jest zablokowany.")
    return rel, real


def _is_port_script(rel: PurePosixPath) -> bool:
    return bool(rel.parts) and rel.parts[0] == "ports" and rel.name.lower().endswith(".sh")


def _list_dir(userdata_root: Path, raw_path: str, share_root: Path | None = None) -> dict:
    rel, target = resolve_safe_path(userdata_root, raw_path, share_root)
    if not target.exists():
        raise FileNotFoundError(f"Katalog nie istnieje: {rel}")
    if not target.is_dir():
        raise NotADirectoryError(f"To nie jest katalog: {rel}")
    entries = []
    for child in target.iterdir():
        try:
            st = child.stat()
            is_dir = stat.S_ISDIR(st.st_mode)
            entries.append(
                {
                    "name": child.name,
                    "is_dir": is_dir,
                    "size": 0 if is_dir else int(st.st_size),
                    "mtime": int(st.st_mtime),
                    "perms": oct(stat.S_IMODE(st.st_mode))[2:],
                }
            )
        except OSError:
            continue
    entries.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
    return {"ok": True, "path": "" if rel == PurePosixPath(".") else rel.as_posix(), "entries": entries}


def _mkdir(userdata_root: Path, raw_path: str, share_root: Path | None = None) -> dict:
    rel, target = resolve_safe_path(userdata_root, raw_path, share_root)
    if rel == PurePosixPath("."):
        raise SandboxError("Podaj nazwę katalogu.")
    target.mkdir(parents=True, exist_ok=True)
    return {"ok": True, "path": rel.as_posix()}


def _delete(userdata_root: Path, raw_path: str, share_root: Path | None = None) -> dict:
    rel, target = resolve_safe_path(userdata_root, raw_path, share_root)
    if rel == PurePosixPath("."):
        raise SandboxError("Nie można usunąć głównego katalogu /userdata.")
    roots = allowed_roots(userdata_root, share_root)
    if target in roots:
        raise SandboxError("Nie można usunąć punktu montowania.")
    if not target.exists() and not target.is_symlink():
        raise FileNotFoundError(f"Nie znaleziono: {rel}")
    if target.is_dir() and not target.is_symlink():
        shutil.rmtree(target)
    else:
        target.unlink()
    return {"ok": True, "path": rel.as_posix()}


def _rename(userdata_root: Path, raw_old: str, raw_new: str, share_root: Path | None = None) -> dict:
    rel_old, src = resolve_safe_path(userdata_root, raw_old, share_root)
    rel_new, dst = resolve_safe_path(userdata_root, raw_new, share_root)
    if rel_old == PurePosixPath(".") or rel_new == PurePosixPath("."):
        raise SandboxError("Nieprawidłowa nazwa docelowa.")
    if not src.exists():
        raise FileNotFoundError(f"Brak pliku: {rel_old}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.replace(src, dst)
    if dst.is_file() and _is_port_script(rel_new):
        os.chmod(dst, 0o755)
    return {"ok": True, "path": rel_new.as_posix()}


class BufferedLineReader:
    def __init__(self, sock: socket.socket) -> None:
        self.sock = sock
        self.buf = bytearray()

    def readline(self, limit: int = 1024 * 1024) -> bytes | None:
        while True:
            idx = self.buf.find(b"\n")
            if idx != -1:
                line = bytes(self.buf[:idx])
                del self.buf[: idx + 1]
                return line
            if len(self.buf) > limit:
                raise ValueError("Nagłówek polecenia jest za długi.")
            chunk = self.sock.recv(CHUNK_SIZE)
            if not chunk:
                return None
            self.buf.extend(chunk)

    def read_to_file(self, size: int, handle) -> None:
        remaining = size
        if self.buf and remaining > 0:
            take = min(len(self.buf), remaining)
            handle.write(self.buf[:take])
            del self.buf[:take]
            remaining -= take
        while remaining > 0:
            chunk = self.sock.recv(min(CHUNK_SIZE, remaining))
            if not chunk:
                raise ConnectionError("Połączenie przerwane podczas odbierania pliku.")
            handle.write(chunk)
            remaining -= len(chunk)


def _send_json(sock: socket.socket, payload: dict) -> None:
    sock.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))


def handle_connection(sock: socket.socket, userdata_root: Path, share_root: Path | None = None) -> None:
    reader = BufferedLineReader(sock)
    _send_json(sock, {"type": "hello", "device": "RG35XX Plus", "root": str(userdata_root)})
    while True:
        line = reader.readline()
        if line is None:
            return
        if not line.strip():
            continue
        req_id = ""
        try:
            req = json.loads(line.decode("utf-8"))
            req_id = str(req.get("id", ""))
            op = req.get("op", "")

            if op == "ping":
                _send_json(sock, {"id": req_id, "ok": True, "device": "RG35XX Plus"})
            elif op == "list":
                res = _list_dir(userdata_root, req.get("path", ""), share_root)
                res["id"] = req_id
                _send_json(sock, res)
            elif op == "mkdir":
                res = _mkdir(userdata_root, req.get("path", ""), share_root)
                res["id"] = req_id
                _send_json(sock, res)
            elif op == "delete":
                res = _delete(userdata_root, req.get("path", ""), share_root)
                res["id"] = req_id
                _send_json(sock, res)
            elif op == "rename":
                res = _rename(userdata_root, req.get("path", ""), req.get("new_path", ""), share_root)
                res["id"] = req_id
                _send_json(sock, res)
            elif op == "read":
                rel, target = resolve_safe_path(userdata_root, req.get("path", ""), share_root)
                if not target.is_file():
                    raise FileNotFoundError(f"Plik nie istnieje: {rel}")
                size = target.stat().st_size
                if size > MAX_READ_BYTES:
                    raise ValueError(f"Plik jest za duży do edycji ({size} B > {MAX_READ_BYTES} B).")
                _send_json(sock, {"id": req_id, "ok": True, "path": rel.as_posix(), "size": size})
                with open(target, "rb") as handle:
                    while True:
                        chunk = handle.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        sock.sendall(chunk)
            elif op in ("write", "upload"):
                size = int(req.get("size", -1))
                if size < 0:
                    raise ValueError("Nieprawidłowy rozmiar pliku.")
                rel, target = resolve_safe_path(userdata_root, req.get("path", ""), share_root)
                if rel == PurePosixPath("."):
                    raise SandboxError("Podaj ścieżkę pliku.")
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_name(f".{target.name}.ios-tmp")
                try:
                    with open(tmp, "wb") as handle:
                        reader.read_to_file(size, handle)
                    mode = 0o755 if _is_port_script(rel) else 0o644
                    os.chmod(tmp, mode)
                    os.replace(tmp, target)
                finally:
                    if tmp.exists():
                        try:
                            tmp.unlink()
                        except OSError:
                            pass
                _send_json(
                    sock,
                    {
                        "id": req_id,
                        "ok": True,
                        "path": rel.as_posix(),
                        "size": size,
                        "chmod": oct(mode)[2:],
                    },
                )
            else:
                _send_json(sock, {"id": req_id, "ok": False, "error": f"Nieznana operacja: {op}"})
        except Exception as exc:
            _send_json(sock, {"id": req_id, "ok": False, "error": str(exc)})


def main() -> int:
    host = os.environ.get("RETRO_IOS_FILES_HOST", "127.0.0.1")
    port = int(os.environ.get("RETRO_IOS_FILES_PORT", "1082"))
    userdata = Path(os.environ.get("RETRO_USERDATA", "/userdata"))
    userdata.mkdir(parents=True, exist_ok=True)

    running = True

    def _stop(*_args) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    while running:
        try:
            with socket.create_connection((host, port), timeout=10.0) as sock:
                sock.settimeout(None)
                handle_connection(sock, userdata)
        except OSError:
            if not running:
                break
            time.sleep(2.0)
        except Exception as exc:
            print(f"ios_files_agent error: {exc}", file=sys.stderr, flush=True)
            time.sleep(2.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
