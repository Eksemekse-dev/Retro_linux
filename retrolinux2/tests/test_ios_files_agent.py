import json
import os
import socket
import stat
import tempfile
import threading
import unittest
from pathlib import Path

from frontend import ios_files_agent as agent


class IosFilesAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.userdata = self.root / "userdata"
        self.share = self.root / "share"
        self.userdata.mkdir()
        (self.share / "ports").mkdir(parents=True)
        (self.userdata / "config").mkdir()
        os.symlink(self.share / "ports", self.userdata / "ports")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_session(self, fn):
        server_sock, client_sock = socket.socketpair()
        thread = threading.Thread(
            target=agent.handle_connection,
            args=(server_sock, self.userdata, self.share),
            daemon=True,
        )
        thread.start()
        try:
            reader = client_sock.makefile("rwb")
            hello = json.loads(reader.readline().decode("utf-8"))
            self.assertEqual(hello["type"], "hello")
            fn(client_sock, reader)
        finally:
            client_sock.close()
            server_sock.close()
            thread.join(timeout=2)

    def test_crud_and_port_chmod(self) -> None:
        def check(sock, reader):
            sock.sendall(b'{"id":"1","op":"mkdir","path":"ports/mygame"}\n')
            res = json.loads(reader.readline())
            self.assertTrue(res["ok"], res)

            script = b"#!/bin/sh\necho hi\n"
            header = json.dumps({"id": "2", "op": "upload", "path": "ports/mygame/run.sh", "size": len(script)}).encode()
            sock.sendall(header + b"\n" + script)
            res = json.loads(reader.readline())
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["chmod"], "755")
            target = self.share / "ports/mygame/run.sh"
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o755)

            sock.sendall(b'{"id":"3","op":"list","path":"ports/mygame"}\n')
            res = json.loads(reader.readline())
            self.assertTrue(res["ok"])
            self.assertEqual([e["name"] for e in res["entries"]], ["run.sh"])

            sock.sendall(b'{"id":"4","op":"read","path":"ports/mygame/run.sh"}\n')
            res = json.loads(reader.readline())
            self.assertTrue(res["ok"])
            body = reader.read(res["size"])
            self.assertEqual(body, script)

            updated = b"#!/bin/sh\necho edited\n"
            sock.sendall(json.dumps({"id": "5", "op": "write", "path": "ports/mygame/run.sh", "size": len(updated)}).encode() + b"\n" + updated)
            res = json.loads(reader.readline())
            self.assertTrue(res["ok"])
            self.assertEqual((self.share / "ports/mygame/run.sh").read_bytes(), updated)

            sock.sendall(b'{"id":"6","op":"rename","path":"ports/mygame/run.sh","new_path":"ports/mygame/start.sh"}\n')
            res = json.loads(reader.readline())
            self.assertTrue(res["ok"])
            self.assertTrue((self.share / "ports/mygame/start.sh").is_file())

            sock.sendall(b'{"id":"7","op":"delete","path":"ports/mygame"}\n')
            res = json.loads(reader.readline())
            self.assertTrue(res["ok"])
            self.assertFalse((self.share / "ports/mygame").exists())

        self._run_session(check)

    def test_blocks_path_traversal_and_escape(self) -> None:
        outside = self.root / "secret.txt"
        outside.write_text("secret", encoding="utf-8")
        os.symlink(outside, self.userdata / "config/escape.txt")

        def check(sock, reader):
            sock.sendall(b'{"id":"1","op":"read","path":"../secret.txt"}\n')
            res = json.loads(reader.readline())
            self.assertFalse(res["ok"])

            sock.sendall(b'{"id":"2","op":"read","path":"config/escape.txt"}\n')
            res = json.loads(reader.readline())
            self.assertFalse(res["ok"])

            sock.sendall(b'{"id":"3","op":"delete","path":""}\n')
            res = json.loads(reader.readline())
            self.assertFalse(res["ok"])

        self._run_session(check)


if __name__ == "__main__":
    unittest.main()
