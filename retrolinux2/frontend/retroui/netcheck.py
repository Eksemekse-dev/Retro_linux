"""Google connectivity tester for Retro Linux 2.0 (iPhone USB proxy, RNDIS, Wi-Fi)."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable

from . import device

DEFAULT_204_URL = "https://www.google.com/generate_204"
DEFAULT_WEB_URL = "https://www.google.com/"
PROXY_SOCKS5 = "socks5h://127.0.0.1:1080"


@dataclass
class ProbeResult:
    url: str
    ok: bool
    http_code: int
    latency_ms: int
    detail: str


def _curl_probe(url: str, proxy: str | None, timeout: float = 8.0) -> ProbeResult:
    cmd = [
        "curl",
        "-sS",
        "-L",
        "-o",
        "/dev/null",
        "--connect-timeout",
        str(int(timeout)),
        "-m",
        str(int(timeout + 2)),
        "-w",
        "%{http_code} %{time_total}",
    ]
    if proxy:
        cmd.extend(["-x", proxy])
    else:
        cmd.extend(["--noproxy", "*"])
    cmd.append(url)
    started = time.monotonic()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 4)
    except (OSError, subprocess.SubprocessError) as exc:
        return ProbeResult(url, False, 0, int((time.monotonic() - started) * 1000), str(exc))
    output = proc.stdout.strip().split()
    code = int(output[0]) if output and output[0].isdigit() else 0
    ms = int(float(output[1]) * 1000) if len(output) >= 2 else int((time.monotonic() - started) * 1000)
    if proc.returncode == 0 and 200 <= code < 400:
        return ProbeResult(url, True, code, ms, f"HTTP {code} ({ms} ms)")
    err = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else f"curl kod {proc.returncode}"
    detail = f"HTTP {code} ({err})" if code else err
    return ProbeResult(url, False, code, ms, detail)


def _urllib_probe(url: str, proxy: str | None, timeout: float = 8.0) -> ProbeResult:
    if proxy:
        return _curl_probe(url, proxy, timeout)
    started = time.monotonic()
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "RetroLinux-NetCheck/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ms = int((time.monotonic() - started) * 1000)
            code = getattr(resp, "status", 200)
            return ProbeResult(url, 200 <= code < 400, code, ms, f"HTTP {code} ({ms} ms)")
    except urllib.error.HTTPError as exc:
        ms = int((time.monotonic() - started) * 1000)
        return ProbeResult(url, False, exc.code, ms, f"HTTP {exc.code}")
    except (OSError, ValueError) as exc:
        ms = int((time.monotonic() - started) * 1000)
        return ProbeResult(url, False, 0, ms, str(exc))


def run_google_test(
    probe_fn: Callable[[str, str | None, float], ProbeResult] | None = None,
) -> tuple[bool, list[str]]:
    """Run multi-stage connectivity diagnostics against Google."""
    use_curl = shutil.which("curl") is not None
    if probe_fn is None:
        probe_fn = _curl_probe if use_curl else _urllib_probe

    url_204 = os.environ.get("RETRO_GOOGLE_204_URL", DEFAULT_204_URL)
    url_web = os.environ.get("RETRO_GOOGLE_WEB_URL", DEFAULT_WEB_URL)

    net_label = device.network_status()
    usb_mode = device.usb_mode()
    iphone_state = device.iphone_proxy_status()
    proxy = PROXY_SOCKS5 if iphone_state == "connected" else None

    year = time.localtime().tm_year
    clock_str = time.strftime("%Y-%m-%d %H:%M")

    r204 = probe_fn(url_204, proxy, 8.0)
    rweb = probe_fn(url_web, proxy, 8.0)
    overall_ok = r204.ok and rweb.ok

    lines = [
        f"Tryb sieci: {net_label} (USB: {usb_mode})",
        f"Kanał: {'Proxy iPhone (127.0.0.1:1080)' if proxy else 'Bezpośredni (Wi-Fi / RNDIS)'}",
        f"Zegar: {clock_str}" + (" (UWAGA: nieaktualny rok!)" if year < 2024 else ""),
        f"204 Check: {'✓ ' if r204.ok else '! '}{r204.detail}",
        f"Google HTTPS: {'✓ ' if rweb.ok else '! '}{rweb.detail}",
    ]
    if overall_ok:
        lines.append("✓ Połączenie z Google działa prawidłowo.")
    else:
        if usb_mode == "adb":
            lines.append("Wskazówka: USB-C jest w trybie PC ADB.")
        elif iphone_state != "connected" and "Offline" in net_label:
            lines.append("Podłącz iPhone z aplikacją lub połącz Wi-Fi.")
        elif year < 2024:
            lines.append("Błędny zegar blokuje HTTPS; połącz iPhone lub Wi-Fi.")
        else:
            lines.append("! Brak odpowiedzi z serwerów Google.")
    return overall_ok, lines


def main() -> int:
    ok, lines = run_google_test()
    for line in lines:
        print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
