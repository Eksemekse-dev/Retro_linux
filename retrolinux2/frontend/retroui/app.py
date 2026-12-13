"""Menu screens."""
from __future__ import annotations

import math
import os
import struct
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__, device, launcher, library, paths
from .inputs import Input
from .screen import HEIGHT, WIDTH, Screen
from .strings import TEXT

BG, PANEL = (16, 18, 28), (30, 34, 52)
FG, DIM, ACCENT, ACCENT_FG = (235, 236, 242), (140, 146, 170), (255, 184, 60), (20, 20, 28)
ROW, TOP, VISIBLE = 40, 70, 9


@dataclass
class Item:
    label: str
    action: Callable | None = None
    value: str = ""
    adjust: Callable | None = None
    detail: str = ""


class App:
    def __init__(self, screen: Screen, inputs: Input) -> None:
        self.screen, self.input = screen, inputs
        self.settings = device.load_settings()
        self.quit = False

    def t(self, key: str, **values) -> str:
        table = TEXT.get(self.settings["language"], TEXT["pl"])
        return table[key].format(**values)

    # ---- drawing -----------------------------------------------------
    def header(self, title: str) -> None:
        self.screen.fill(BG)
        self.screen.fill(PANEL, 0, 0, WIDTH, 56)
        self.screen.text(20, 11, title, ACCENT, PANEL, "bold", 420)
        status = "  ".join(x for x in (device.battery(), device.network_status(), device.clock()) if x)
        self.screen.text(WIDTH - 20 - self.screen.font.width(status, "normal"), 16, status, DIM, PANEL)

    def footer(self, text: str) -> None:
        self.screen.fill(PANEL, 0, HEIGHT - 40, WIDTH, 40)
        self.screen.text(20, HEIGHT - 34, text, DIM, PANEL, max_width=600)

    def draw_list(self, title: str, items: list, index: int, empty: tuple = ()) -> None:
        self.header(title)
        if not items:
            for n, line in enumerate(empty):
                self.screen.text(30, 130 + n * 36, line, FG, BG, max_width=580)
        first = max(0, min(index - VISIBLE // 2, len(items) - VISIBLE))
        for row, item in enumerate(items[first:first + VISIBLE]):
            y = TOP + row * ROW
            selected = first + row == index
            bg, fg = (ACCENT, ACCENT_FG) if selected else (BG, FG)
            self.screen.fill(bg, 12, y, WIDTH - 24, ROW - 4)
            value_width = self.screen.font.width(item.value, "normal") if item.value else 0
            self.screen.text(24, y + 5, item.label, fg, bg, max_width=560 - value_width)
            if item.value:
                self.screen.text(WIDTH - 28 - value_width, y + 5, item.value, fg, bg)
        if len(items) > VISIBLE:
            span = VISIBLE * ROW
            size = max(12, span * VISIBLE // len(items))
            self.screen.fill(DIM, WIDTH - 8, TOP + (span - size) * first // (len(items) - VISIBLE), 4, size)
        adjustable = items and items[index].adjust
        detail = items[index].detail if items else ""
        self.footer(detail or self.t("hint_adjust" if adjustable else "hint"))
        self.screen.present()

    def message(self, title: str, lines: list, wait: bool = True) -> None:
        self.header(title)
        for n, line in enumerate(lines[:12]):
            self.screen.text(20, 72 + n * 30, line, FG, BG, max_width=600)
        self.footer("A / B" if wait else "")
        self.screen.present()
        while wait and not self.quit:
            if {"a", "b"} & set(self.input.poll(1.0)):
                break

    # ---- generic list loop -------------------------------------------
    def menu(self, title: str, build: Callable, root: bool = False, empty: tuple = ()) -> None:
        index, redraw, items = 0, True, []
        while not self.quit:
            if redraw:
                items = build()
                index = max(0, min(index, len(items) - 1))
                self.draw_list(title() if callable(title) else title, items, index, empty)
            pressed = self.input.poll(15.0)
            redraw = True  # also refreshes the clock and battery when idle
            for button in pressed:
                if button == "b" and not root:
                    return
                if button == "power" and not root:
                    self.power()
                elif button == "power":
                    self.power()
                elif button in ("volup", "voldown"):
                    device.set_volume(device.volume() + (5 if button == "volup" else -5))
                elif not items:
                    continue
                elif button in ("up", "down"):
                    index = (index + (1 if button == "down" else -1)) % len(items)
                elif button in ("l1", "r1"):
                    index = max(0, min(len(items) - 1, index + (VISIBLE if button == "r1" else -VISIBLE)))
                elif button in ("left", "right") and items[index].adjust:
                    items[index].adjust(1 if button == "right" else -1)
                elif button == "a" and items[index].action:
                    items[index].action()
                items = build()
                index = max(0, min(index, len(items) - 1))

    # ---- screens -----------------------------------------------------
    def home(self) -> None:
        def build():
            return [Item(self.t("games"), self.systems, "›"), Item(self.t("ports"), self.ports, "›"),
                    Item(self.t("settings"), self.options, "›"), Item(self.t("power"), self.power, "›")]
        self.menu("Retro Linux " + __version__, build, root=True)

    def systems(self) -> None:
        counts = {s.ident: len(library.games(s)) for s in library.SYSTEMS}

        def build():
            return [Item(s.name, lambda s=s: self.games(s), str(counts[s.ident]),
                         detail=self.t("ingame")) for s in library.SYSTEMS]
        self.menu(lambda: self.t("games"), build)

    def games(self, system: library.System) -> None:
        found = library.games(system)

        def build():
            return [Item(g.name, lambda g=g: self.start_game(system, g)) for g in found]
        self.menu(system.name, build, empty=(
            self.t("empty"), str(paths.ROMS / system.ident), f"SD2: /roms/{system.ident}"))

    def start_game(self, system: library.System, game: library.Entry) -> None:
        if not (paths.CORES / system.core).is_file():
            self.message(system.name, [self.t("nocore")])
            return
        self.message(game.name, [self.t("loading"), self.t("ingame")], wait=False)
        try:
            code = launcher.run_game(system, game)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            self.input.drain()
            self.message(game.name, [str(error)])
            return
        self.input.drain()
        if code:
            self.message(game.name, [self.t("failed", code=code)] + self.tail(paths.LOGS / "game.log"))

    @staticmethod
    def tail(path, lines: int = 9) -> list:
        try:
            with open(path, "rb") as handle:
                handle.seek(max(0, os.path.getsize(path) - 4096))
                return handle.read().decode("utf-8", "replace").splitlines()[-lines:]
        except OSError:
            return []

    def ports(self) -> None:
        found = library.ports()

        def build():
            return [Item(p.name, lambda p=p: self.confirm_port(p), detail=p.info) for p in found]
        self.menu(lambda: self.t("ports"), build, empty=(self.t("noports"), str(paths.PORTS)))

    def confirm_port(self, port: library.Entry) -> None:
        if port.runtime != "host":
            self.message(port.name, [self.t("chroot")])
            return
        choice = []
        index = 0
        while not self.quit and not choice:
            self.draw_list(self.t("run_q"), [Item(self.t("no"), detail=str(port.path)),
                                             Item(self.t("yes"), detail=str(port.path))], index)
            for button in self.input.poll(15.0):
                if button in ("up", "down"):
                    index ^= 1
                elif button == "b":
                    return
                elif button == "a":
                    choice.append(index)
        if choice == [1]:
            self.run_port(port)

    def run_port(self, port: library.Entry) -> None:
        log = paths.LOGS / "port.log"
        self.message(port.name, [self.t("loading"), self.t("stop")], wait=False)
        try:
            process = launcher.spawn(["/bin/sh", str(port.path)], port.path.parent, log)
        except (OSError, KeyError, subprocess.SubprocessError) as error:
            self.message(port.name, [str(error)])
            return
        while process.poll() is None:
            self.input.poll(0.2)
            if "menu" in self.input.held and "start" in self.input.held:
                launcher.stop(process)
        self.input.drain()
        self.message(port.name, [self.t("done", code=process.returncode)] + self.tail(log))

    def options(self) -> None:
        def volume(step):
            device.set_volume(device.volume() + 5 * step)

        def brightness(step):
            self.settings["brightness"] = max(5, min(100, self.settings["brightness"] + 5 * step))
            device.set_brightness(self.settings["brightness"])
            device.save_settings(self.settings)

        def language(step=1):
            self.settings["language"] = "en" if self.settings["language"] == "pl" else "pl"
            device.save_settings(self.settings)

        def build():
            return [
                Item(self.t("volume"), value=f"{device.volume()}%", adjust=volume),
                Item(self.t("brightness"), value=f"{self.settings['brightness']}%", adjust=brightness),
                Item(self.t("language"), language, self.settings["language"].upper(), language),
                Item(self.t("wifi"), self.wifi, detail="wifi.txt"),
                Item("Sparuj z iPhone", self.iphone_pair,
                     detail="USB • Hotspot osobisty • Zaufaj temu komputerowi"),
                Item(self.t("sound"), self.sound_test),
                Item(self.t("buttons"), self.button_test),
                Item(self.t("perms"), self.permissions),
                Item(self.t("about"), self.about),
            ]
        self.menu(lambda: self.t("settings"), build)

    def wifi(self) -> None:
        self.message("Wi-Fi", [self.t("working")], wait=False)
        device.command("/etc/init.d/S45retrowifi", "restart")
        self.input.drain()
        self.message("Wi-Fi", [f"{self.t('address')}: {device.address()}"] + self.tail(paths.LOGS / "wifi.log"))

    def iphone_pair(self) -> None:
        self.message("Sparuj z iPhone", [
            "Odblokuj iPhone i włącz Hotspot osobisty.",
            "Podlacz go przewodem USB i zaakceptuj „Zaufaj”.",
            "Trwa wykrywanie interfejsu i pobieranie adresu IP..."
        ], wait=False)
        device.command("/etc/init.d/S21iphone", "restart")

        details = []
        try:
            for entry in Path("/sys/class/net").iterdir():
                if entry.name == "lo":
                    continue
                try:
                    driver = (entry / "device" / "driver").resolve().name
                except OSError:
                    driver = ""
                if driver == "ipheth":
                    details.append("Interfejs iPhone: " + entry.name)
                    try:
                        result = subprocess.run(
                            ["ip", "-4", "-o", "addr", "show", "dev", entry.name],
                            capture_output=True, text=True, timeout=3
                        )
                        addresses = [line.split()[3] for line in result.stdout.splitlines()
                                     if len(line.split()) >= 4]
                        details.append("Adres IP: " + (", ".join(addresses) if addresses else "brak"))
                    except (OSError, subprocess.SubprocessError):
                        details.append("Nie można odczytać adresu IP")
                    break
            if not details:
                details.append("Nie wykryto interfejsu ipheth.")
        except OSError:
            details.append("Nie można odczytać interfejsów sieciowych.")

        details.extend(self.tail(paths.LOGS / "iphone-usb.log", 5))
        details.append("Status: " + device.network_status())
        self.input.drain()
        self.message("Sparuj z iPhone", details)

    def permissions(self) -> None:
        paths.PORTS.mkdir(parents=True, exist_ok=True)
        device.command("/usr/bin/retro-refresh-ports", str(paths.PORTS))
        self.message(self.t("ports"), ["✓ " + str(paths.PORTS)])

    def sound_test(self) -> None:
        level = device.volume() / 100
        with tempfile.NamedTemporaryFile(suffix=".wav") as handle:
            with wave.open(handle.name, "wb") as tone:
                tone.setnchannels(2)
                tone.setsampwidth(2)
                tone.setframerate(48000)
                tone.writeframes(b"".join(
                    struct.pack("<hh", *(int(12000 * level * math.sin(n * 2 * math.pi * f / 48000)),) * 2)
                    for f in (440, 660, 880) for n in range(14400)))
            self.message(self.t("sound"), [self.t("working")], wait=False)
            device.command("aplay", "-q", handle.name)
        self.input.drain()

    def button_test(self) -> None:
        history: list = []
        while not self.quit:
            self.header(self.t("buttons"))
            for n, line in enumerate(history[-10:]):
                self.screen.text(30, 72 + n * 32, line, FG, BG)
            self.footer(self.t("press"))
            self.screen.present()
            self.input.last_raw = ""
            self.input.poll(15.0)
            if self.input.last_raw:
                history.append(self.input.last_raw)
            if "menu" in self.input.held and "start" in self.input.held:
                self.input.drain()
                return

    def about(self) -> None:
        try:
            stat = os.statvfs(paths.USERDATA)
            free = f"{stat.f_bavail * stat.f_frsize / 1e9:.1f} / {stat.f_blocks * stat.f_frsize / 1e9:.1f} GB"
        except OSError:
            free = "—"
        uname = os.uname()
        self.message(self.t("about"), [
            "Retro Linux " + __version__, "Anbernic RG35XX Plus (H700)",
            f"Linux {uname.release} {uname.machine}", f"{self.t('address')}: {device.address()}",
            f"/userdata: {free}"])

    def power(self) -> None:
        def build():
            return [Item(self.t("poweroff"), lambda: self.shutdown("poweroff")),
                    Item(self.t("reboot"), lambda: self.shutdown("reboot"))]
        self.menu(lambda: self.t("power"), build)

    def shutdown(self, mode: str) -> None:
        self.message(self.t(mode), [self.t("working")], wait=False)
        os.sync()
        device.command(mode)
        self.quit = True
