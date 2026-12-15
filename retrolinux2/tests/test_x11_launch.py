import os
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
X11_LAUNCH = PROJECT / "scripts/x11-launch.sh"
BROWSER = PROJECT / "scripts/browser.sh"


class X11LaunchTests(unittest.TestCase):
    def test_x11_launch_starts_mock_xorg_and_exports_proxy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sock_dir = root / "x11"
            sock_dir.mkdir()
            (root / "userdata/logs").mkdir(parents=True)
            (root / "userdata/home").mkdir(parents=True)
            status_file = root / "iphone-status"
            status_file.write_text("connected", encoding="utf-8")

            # Use a free display number :99 or custom socket check?
            # x11-launch checks /tmp/.X11-unix/X<id>; pick a unique display number for parallel safety.
            disp_num = f":{(os.getpid() % 50) + 40}"
            disp_id = disp_num[1:]
            sock_path = Path(f"/tmp/.X11-unix/X{disp_id}")
            if sock_path.exists():
                sock_path.unlink()

            mock_xorg = root / "mock-xorg.sh"
            mock_xorg.write_text(
                f"#!/bin/sh\npython3 -c \"import socket,time; s=socket.socket(socket.AF_UNIX); s.bind('/tmp/.X11-unix/X{disp_id}'); s.listen(1); time.sleep(10)\"\n",
                encoding="utf-8",
            )
            os.chmod(mock_xorg, 0o755)

            mock_app = root / "mock-app.sh"
            out_file = root / "env.txt"
            mock_app.write_text(
                f"#!/bin/sh\nprintf '%s|%s\\n' \"$DISPLAY\" \"$HTTP_PROXY\" > '{out_file}'\n",
                encoding="utf-8",
            )
            os.chmod(mock_app, 0o755)

            # Find a free port for the HTTP bridge
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                http_port = s.getsockname()[1]

            env = dict(
                os.environ,
                RETRO_X11_DISPLAY=disp_num,
                RETRO_XORG_BIN=str(mock_xorg),
                RETRO_OPENBOX_BIN=str(root / "no-openbox"),
                RETRO_XSETROOT_BIN=str(root / "no-xsetroot"),
                RETRO_HTTP_BRIDGE=str(PROJECT / "frontend/http_socks_bridge.py"),
                RETRO_IPHONE_STATUS=str(status_file),
                RETRO_HTTP_PROXY_PORT=str(http_port),
                HOME=str(root / "userdata/home"),
            )
            try:
                proc = subprocess.run([str(X11_LAUNCH), str(mock_app)], env=env, capture_output=True, text=True, timeout=15)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(out_file.read_text().strip(), f"{disp_num}|http://127.0.0.1:{http_port}")
            finally:
                if sock_path.exists():
                    sock_path.unlink()

    def test_browser_writes_netsurf_proxy_choices(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            home.mkdir()
            status = root / "status"
            status.write_text("connected", encoding="utf-8")
            mock_ns = root / "netsurf-gtk"
            out = root / "url.txt"
            mock_ns.write_text(f"#!/bin/sh\necho \"$1\" > '{out}'\n", encoding="utf-8")
            os.chmod(mock_ns, 0o755)

            env = dict(
                os.environ,
                HOME=str(home),
                RETRO_USERDATA=str(root / "userdata"),
                RETRO_SD2=str(root / "sd2"),
                RETRO_IPHONE_STATUS=str(status),
                RETRO_NETSURF_BIN=str(mock_ns),
                RETRO_HTTP_PROXY_PORT="1083",
            )
            proc = subprocess.run([str(BROWSER), "https://www.google.com"], env=env, check=True)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(out.read_text().strip(), "https://www.google.com")
            choices = (home / ".netsurf/Choices").read_text(encoding="utf-8")
            self.assertIn("http_proxy:1", choices)
            self.assertIn("http_proxy_port:1083", choices)


if __name__ == "__main__":
    unittest.main()
