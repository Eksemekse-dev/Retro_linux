#!/usr/bin/env python3
"""Lightweight HTTP/HTTPS-CONNECT to SOCKS5 bridge for X11 browsers and apps."""
from __future__ import annotations

import os
import select
import signal
import socket
import struct
import sys
import threading
from urllib.parse import urlsplit


def _recv_exact(sock: socket.socket, count: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < count:
        chunk = sock.recv(count - len(chunks))
        if not chunk:
            raise ConnectionError("Unexpected EOF from socket")
        chunks.extend(chunk)
    return bytes(chunks)


def open_socks5_tunnel(
    target_host: str,
    target_port: int,
    socks_host: str = "127.0.0.1",
    socks_port: int = 1080,
    timeout: float = 15.0,
) -> socket.socket:
    """Open a TCP stream to target_host:target_port via a SOCKS5 proxy."""
    host_bytes = target_host.encode("idna")
    if not host_bytes or len(host_bytes) > 255:
        raise ValueError(f"Invalid target host: {target_host!r}")
    upstream = socket.create_connection((socks_host, socks_port), timeout=timeout)
    try:
        upstream.settimeout(timeout)
        upstream.sendall(b"\x05\x01\x00")
        greeting = _recv_exact(upstream, 2)
        if greeting != b"\x05\x00":
            raise ConnectionError(f"SOCKS5 auth failed: {greeting!r}")
        request = b"\x05\x01\x00\x03" + bytes([len(host_bytes)]) + host_bytes + struct.pack(">H", target_port)
        upstream.sendall(request)
        header = _recv_exact(upstream, 4)
        if header[0] != 5 or header[1] != 0:
            raise ConnectionError(f"SOCKS5 connect failed: status={header[1]}")
        atyp = header[3]
        if atyp == 1:
            _recv_exact(upstream, 6)
        elif atyp == 3:
            length = _recv_exact(upstream, 1)[0]
            _recv_exact(upstream, length + 2)
        elif atyp == 4:
            _recv_exact(upstream, 18)
        else:
            raise ConnectionError(f"Unsupported SOCKS5 address type: {atyp}")
        upstream.settimeout(None)
        return upstream
    except Exception:
        upstream.close()
        raise


def _parse_host_port(authority: str, default_port: int) -> tuple[str, int]:
    authority = authority.strip()
    if authority.startswith("["):
        end = authority.find("]")
        if end == -1:
            raise ValueError(f"Malformed IPv6 authority: {authority!r}")
        host = authority[1:end]
        rest = authority[end + 1 :]
        port = int(rest[1:]) if rest.startswith(":") else default_port
        return host, port
    if ":" in authority:
        host, port_text = authority.rsplit(":", 1)
        return host, int(port_text)
    return authority, default_port


def _relay(a: socket.socket, b: socket.socket) -> None:
    sockets = [a, b]
    try:
        while sockets:
            readable, _, _ = select.select(sockets, [], [], 60.0)
            if not readable:
                continue
            for src in readable:
                dst = b if src is a else a
                try:
                    data = src.recv(65536)
                except OSError:
                    return
                if not data:
                    return
                dst.sendall(data)
    except OSError:
        pass


def _read_http_head(client: socket.socket) -> tuple[bytes, bytes]:
    buf = bytearray()
    while True:
        idx = buf.find(b"\r\n\r\n")
        if idx != -1:
            return bytes(buf[:idx]), bytes(buf[idx + 4 :])
        if len(buf) > 65536:
            raise ValueError("HTTP request header too large")
        chunk = client.recv(8192)
        if not chunk:
            raise ConnectionError("Client closed connection before headers")
        buf.extend(chunk)


def handle_client(client: socket.socket, socks_host: str, socks_port: int) -> None:
    upstream: socket.socket | None = None
    try:
        client.settimeout(15.0)
        head_bytes, leftover = _read_http_head(client)
        lines = head_bytes.split(b"\r\n")
        if not lines:
            return
        request_line = lines[0].decode("latin-1")
        parts = request_line.split(" ", 2)
        if len(parts) != 3:
            client.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
            return
        method, target, version = parts
        client.settimeout(None)

        if method.upper() == "CONNECT":
            host, port = _parse_host_port(target, 443)
            upstream = open_socks5_tunnel(host, port, socks_host, socks_port)
            client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            if leftover:
                upstream.sendall(leftover)
            _relay(client, upstream)
            return

        # Plain HTTP forward request
        headers: list[bytes] = []
        host_header = ""
        for raw_line in lines[1:]:
            lower = raw_line.lower()
            if lower.startswith(b"proxy-connection:"):
                continue
            if lower.startswith(b"host:"):
                host_header = raw_line.split(b":", 1)[1].decode("latin-1").strip()
            headers.append(raw_line)

        if target.startswith(("http://", "https://")):
            parsed = urlsplit(target)
            host, port = _parse_host_port(parsed.netloc, 80)
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
        else:
            if not host_header:
                client.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
                return
            host, port = _parse_host_port(host_header, 80)
            path = target

        upstream = open_socks5_tunnel(host, port, socks_host, socks_port)
        rebuilt = f"{method} {path} {version}\r\n".encode("latin-1") + b"\r\n".join(headers) + b"\r\n\r\n"
        upstream.sendall(rebuilt)
        if leftover:
            upstream.sendall(leftover)
        _relay(client, upstream)
    except Exception:
        try:
            client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
        except OSError:
            pass
    finally:
        if upstream is not None:
            try:
                upstream.close()
            except OSError:
                pass
        try:
            client.close()
        except OSError:
            pass


def serve(
    listen_host: str = "127.0.0.1",
    listen_port: int = 1083,
    socks_host: str = "127.0.0.1",
    socks_port: int = 1080,
) -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((listen_host, listen_port))
    server.listen(64)

    running = True

    def _stop(*_args) -> None:
        nonlocal running
        running = False
        try:
            server.close()
        except OSError:
            pass

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    while running:
        try:
            client, _ = server.accept()
        except OSError:
            break
        thread = threading.Thread(
            target=handle_client, args=(client, socks_host, socks_port), daemon=True
        )
        thread.start()


def main() -> int:
    listen_host = os.environ.get("RETRO_HTTP_PROXY_HOST", "127.0.0.1")
    listen_port = int(os.environ.get("RETRO_HTTP_PROXY_PORT", "1083"))
    socks_host = os.environ.get("RETRO_SOCKS_HOST", "127.0.0.1")
    socks_port = int(os.environ.get("RETRO_SOCKS_PORT", "1080"))
    serve(listen_host, listen_port, socks_host, socks_port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
