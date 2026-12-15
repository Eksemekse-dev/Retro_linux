import socket
import struct
import threading
import unittest

from frontend import http_socks_bridge as bridge


class HttpSocksBridgeTests(unittest.TestCase):
    def test_connect_and_plain_http_through_mock_socks5(self) -> None:
        # Target HTTP echo server
        echo_srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        echo_srv.bind(("127.0.0.1", 0))
        echo_srv.listen(4)
        echo_port = echo_srv.getsockname()[1]

        # Minimal SOCKS5 server forwarding to 127.0.0.1:echo_port
        socks_srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        socks_srv.bind(("127.0.0.1", 0))
        socks_srv.listen(4)
        socks_port = socks_srv.getsockname()[1]

        proxy_srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        proxy_srv.bind(("127.0.0.1", 0))
        proxy_srv.listen(4)
        proxy_port = proxy_srv.getsockname()[1]

        stop = threading.Event()

        def run_echo():
            while not stop.is_set():
                try:
                    c, _ = echo_srv.accept()
                except OSError:
                    break
                with c:
                    data = c.recv(4096)
                    c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: " + str(len(data)).encode() + b"\r\n\r\n" + data)

        def run_socks():
            while not stop.is_set():
                try:
                    c, _ = socks_srv.accept()
                except OSError:
                    break
                def handle_s(conn):
                    try:
                        conn.recv(16)
                        conn.sendall(b"\x05\x00")
                        hdr = conn.recv(4)
                        atyp = hdr[3]
                        if atyp == 3:
                            ln = conn.recv(1)[0]
                            conn.recv(ln)
                        elif atyp == 1:
                            conn.recv(4)
                        port = struct.unpack(">H", conn.recv(2))[0]
                        target = socket.create_connection(("127.0.0.1", port))
                        conn.sendall(b"\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00")
                        try:
                            bridge._relay(conn, target)
                        finally:
                            target.close()
                    except OSError:
                        pass
                    finally:
                        conn.close()
                threading.Thread(target=handle_s, args=(c,), daemon=True).start()

        def run_proxy():
            while not stop.is_set():
                try:
                    c, _ = proxy_srv.accept()
                except OSError:
                    break
                threading.Thread(target=bridge.handle_client, args=(c, "127.0.0.1", socks_port), daemon=True).start()

        for fn in (run_echo, run_socks, run_proxy):
            threading.Thread(target=fn, daemon=True).start()

        try:
            with socket.create_connection(("127.0.0.1", proxy_port), timeout=5) as c:
                c.sendall(f"CONNECT example.invalid:{echo_port} HTTP/1.1\r\nHost: example.invalid:{echo_port}\r\n\r\n".encode())
                resp = c.recv(4096)
                self.assertIn(b"200 Connection Established", resp)
                c.sendall(b"PING-CONNECT")
                echoed = c.recv(4096)
                self.assertIn(b"PING-CONNECT", echoed)

            with socket.create_connection(("127.0.0.1", proxy_port), timeout=5) as c:
                c.sendall(f"GET http://example.invalid:{echo_port}/hello?a=1 HTTP/1.1\r\nHost: example.invalid:{echo_port}\r\n\r\n".encode())
                resp = c.recv(4096)
                self.assertIn(b"GET /hello?a=1 HTTP/1.1", resp)
        finally:
            stop.set()
            for s in (proxy_srv, socks_srv, echo_srv):
                s.close()


if __name__ == "__main__":
    unittest.main()
