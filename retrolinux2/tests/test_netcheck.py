import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sys
PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "frontend"))

from retroui import netcheck, paths  # noqa: E402


class NetcheckTests(unittest.TestCase):
    def test_google_test_passes_with_mock_probe(self) -> None:
        def fake_probe(url: str, proxy: str | None, timeout: float = 8.0):
            code = 204 if "generate_204" in url else 200
            return netcheck.ProbeResult(url, True, code, 42, f"HTTP {code} (42 ms)")

        with mock.patch("retroui.device.iphone_proxy_status", return_value="connected"), \
             mock.patch("retroui.device.network_status", return_value="iPhone • Internet"), \
             mock.patch("retroui.device.usb_mode", return_value="iphone"):
            ok, lines = netcheck.run_google_test(probe_fn=fake_probe)
        self.assertTrue(ok)
        text = "\n".join(lines)
        self.assertIn("Proxy iPhone", text)
        self.assertIn("HTTP 204 (42 ms)", text)
        self.assertIn("Połączenie z Google działa prawidłowo", text)

    def test_google_test_hints_when_adb_mode(self) -> None:
        def fake_fail(url: str, proxy: str | None, timeout: float = 8.0):
            return netcheck.ProbeResult(url, False, 0, 50, "timeout")

        with mock.patch("retroui.device.iphone_proxy_status", return_value="no_device"), \
             mock.patch("retroui.device.network_status", return_value="ADB"), \
             mock.patch("retroui.device.usb_mode", return_value="adb"):
            ok, lines = netcheck.run_google_test(probe_fn=fake_fail)
        self.assertFalse(ok)
        self.assertIn("PC ADB", "\n".join(lines))


if __name__ == "__main__":
    unittest.main()
