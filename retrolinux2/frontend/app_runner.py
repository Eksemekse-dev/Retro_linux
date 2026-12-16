#!/usr/bin/env python3
"""Launch user-selected AppImage or shell applications in an existing X11 session.

This helper does not start an X server. It expects the frontend/session to provide
DISPLAY and (when needed) XAUTHORITY. Applications run as the current unprivileged
user; this is a compatibility launcher, not a security sandbox.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys


class LaunchError(RuntimeError):
    """Raised when an application cannot be launched safely."""


def elf_machine(path: Path) -> int:
    """Return ELF e_machine after validating a 64-bit AArch64-compatible ELF header."""
    try:
        with path.open("rb") as stream:
            header = stream.read(64)
    except OSError as exc:
        raise LaunchError(f"Cannot read application: {exc}") from exc
    if len(header) < 64 or header[:4] != b"\x7fELF":
        raise LaunchError("AppImage runtime is not a valid ELF executable.")
    if header[4] != 2:
        raise LaunchError("AppImage runtime is not a 64-bit ELF executable.")
    if header[5] not in (1, 2) or header[6] != 1:
        raise LaunchError("AppImage has an invalid ELF header.")
    byte_order = "<" if header[5] == 1 else ">"
    return struct.unpack(f"{byte_order}H", header[18:20])[0]


def _prepare_appimage_tmpdir(env: dict[str, str]) -> str | None:
    """Avoid extracting large AppImages into the 128 MB /tmp tmpfs."""
    current = env.get("TMPDIR", "")
    if current and current != "/tmp":
        return current
    userdata = Path(env.get("RETRO_USERDATA", "/userdata"))
    if not userdata.is_dir():
        return current or None
    cache_dir = Path(env.get("RETRO_APPIMAGE_CACHE", str(userdata / "cache/appimages")))
    tmp_dir = cache_dir / "tmp"
    try:
        tmp_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(tmp_dir, 0o1777)
        for stale in tmp_dir.glob("appimage_extracted_*"):
            shutil.rmtree(stale, ignore_errors=True)
        return str(tmp_dir)
    except OSError:
        return current or None


PROXYCHAINS_LIB = "/usr/lib/libproxychains4.so"


def route_through_proxy(env: dict[str, str]) -> None:
    """Send every TCP connection and name lookup of the app through SOCKS5.

    The console has no network interface when the internet comes from the
    iPhone app, so programs that ignore proxy variables (Qt, Java, curl-less
    tools) cannot even resolve a host name. proxychains-ng hooks the libc
    calls instead, so no program has to cooperate.
    """
    socks = env.get("ALL_PROXY") or env.get("all_proxy") or ""
    if not socks.startswith("socks5") or "LD_PRELOAD" in env:
        return
    lib = env.get("RETRO_PROXYCHAINS_LIB", PROXYCHAINS_LIB)
    if not os.path.exists(lib):
        return
    address = socks.split("://", 1)[1].rstrip("/")
    host, _, port = address.rpartition(":")
    config = Path(env.get("TMPDIR", "/tmp")) / "retro-proxychains.conf"
    try:
        config.write_text(
            "strict_chain\nproxy_dns\nremote_dns_subnet 224\n"
            "tcp_read_time_out 20000\ntcp_connect_time_out 10000\n"
            "localnet 127.0.0.0/255.0.0.0\n[ProxyList]\n"
            f"socks5 {host or '127.0.0.1'} {port or '1080'}\n",
            encoding="utf-8")
    except OSError:
        return
    env["LD_PRELOAD"] = lib
    env["PROXYCHAINS_CONF_FILE"] = str(config)
    env["PROXYCHAINS_QUIET_MODE"] = "1"


def prepare_launch(path: Path, environment: dict[str, str]) -> tuple[list[str], Path, dict[str, str]]:
    """Validate a selected file and return argv, working directory and environment."""
    path = path.expanduser()
    if path.name == "AppRun":
        # An unpacked AppImage: AppRun is usually a link to the real program,
        # so it must not be resolved to its target name.
        app = path.absolute()
        if not app.is_file() or not os.access(app, os.X_OK):
            raise LaunchError(f"AppRun is missing or not executable: {path}")
        env = environment.copy()
        if not env.get("DISPLAY"):
            raise LaunchError("No X11 DISPLAY is available. Start the X11 session first.")
        env.setdefault("GDK_BACKEND", "x11")
        env.setdefault("QT_QPA_PLATFORM", "xcb")
        env.setdefault("SDL_VIDEODRIVER", "x11")
        env["APPDIR"] = str(app.parent)
        route_through_proxy(env)
        return [str(app)], app.parent, env
    try:
        app = path.resolve(strict=True)
    except OSError as exc:
        raise LaunchError(f"Application does not exist: {path}") from exc
    if not app.is_file():
        raise LaunchError("Selected application is not a regular file.")
    if not os.access(app, os.X_OK):
        raise LaunchError("File is not executable. Set its executable permission first.")

    env = environment.copy()
    if not env.get("DISPLAY"):
        raise LaunchError("No X11 DISPLAY is available. Start the X11 session first.")

    # Select X11 backends for toolkits that otherwise try Wayland.
    env.setdefault("GDK_BACKEND", "x11")
    env.setdefault("QT_QPA_PLATFORM", "xcb")
    env.setdefault("SDL_VIDEODRIVER", "x11")

    suffix = app.suffix.lower()
    if suffix == ".sh":
        # Execute the script directly so its own shebang selects sh, bash, etc.
        command = [str(app)]
    elif suffix == ".appimage":
        if elf_machine(app) != 183:
            raise LaunchError("This AppImage is not AArch64/ARM64; Retro Linux targets ARM64.")
        command = [str(app)]
        # H700 images may not provide FUSE. Extraction is the safe default;
        # opt into FUSE only when the target image has a working FUSE setup.
        if env.get("RETRO_APPIMAGE_USE_FUSE") != "1":
            command.append("--appimage-extract-and-run")
            tmpdir = _prepare_appimage_tmpdir(env)
            if tmpdir:
                env["TMPDIR"] = tmpdir
    else:
        raise LaunchError("Supported formats are .AppImage and .sh.")

    route_through_proxy(env)
    return command, app.parent, env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Launch an AppImage or shell script in X11.")
    parser.add_argument("application", type=Path, help="Path to a .AppImage or .sh file")
    parser.add_argument("--confirm", action="store_true",
                        help="Confirm that you trust this application and want to execute it")
    parser.add_argument("arguments", nargs=argparse.REMAINDER,
                        help="Passed on to the application unchanged")
    args = parser.parse_args(argv)
    if not args.confirm:
        parser.error("execution requires --confirm after reviewing/trusting the file")
    try:
        command, cwd, env = prepare_launch(args.application, dict(os.environ))
        command += args.arguments
        print(f"Starting {args.application} in X11...", flush=True)
        code = subprocess.run(command, cwd=cwd, env=env, check=False).returncode
        if code == 127:
            tmpdir = env.get("TMPDIR", "/tmp")
            try:
                free_mb = shutil.disk_usage(tmpdir).free // (1024 * 1024)
            except OSError:
                free_mb = -1
            has_bash = Path("/bin/bash").exists()
            print(
                f"Retro Linux app launcher: exit 127 (TMPDIR={tmpdir}, free={free_mb}MB, bash={has_bash})",
                file=sys.stderr,
                flush=True,
            )
        return code
    except LaunchError as exc:
        print(f"Retro Linux app launcher: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Retro Linux app launcher: cannot start application: {exc}", file=sys.stderr)
        return 127


if __name__ == "__main__":
    raise SystemExit(main())
