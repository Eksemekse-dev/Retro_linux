"""Menu screens."""
from __future__ import annotations

import math
import os
import struct
import subprocess
import tempfile
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__, device, launcher, library, mapper, paths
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
        self._usb_event_seen = ""
        self._usb_notice = ""
        self._usb_notice_until = 0.0

    def t(self, key: str, **values) -> str:
        table = TEXT.get(self.settings["language"], TEXT["pl"])
        return table[key].format(**values)

    def header(self, title: str) -> None:
        self.screen.fill(BG)
        self.screen.fill(PANEL, 0, 0, WIDTH, 56)
        self.screen.text(20, 11, title, ACCENT, PANEL, "bold", 420)
        status = "  ".join(x for x in (device.battery(), device.network_status(), device.clock()) if x)
        self.screen.text(WIDTH - 20 - self.screen.font.width(status, "normal"), 16, status, DIM, PANEL)

    def footer(self, text: str) -> None:
        self.screen.fill(PANEL, 0, HEIGHT - 40, WIDTH, 40)
        self.screen.text(20, HEIGHT - 34, text, DIM, PANEL, max_width=600)

    def _usb_popup(self) -> None:
        event = device.usb_internet_event()
        if event and event != self._usb_event_seen:
            self._usb_event_seen = event
            self._usb_notice = ("USB Internet: połączono z internetem"
                                if event.split(":", 1)[0] == "connected"
                                else "USB Internet: brak internetu — sprawdź ICS w Windows")
            self._usb_notice_until = time.monotonic() + 7.0
        if not self._usb_notice or time.monotonic() >= self._usb_notice_until:
            return
        success = self._usb_notice.startswith("USB Internet: połączono")
        color = (35, 105, 65) if success else (125, 48, 48)
        self.screen.fill(color, 18, HEIGHT - 96, WIDTH - 36, 48)
        self.screen.text(28, HEIGHT - 84, self._usb_notice, (255, 255, 255), color, "bold", WIDTH - 56)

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
        self._usb_popup()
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

    def menu(self, title: str, build: Callable, root: bool = False, empty: tuple = ()) -> None:
        index, redraw, items = 0, True, []
        while not self.quit:
            if redraw:
                items = build()
                index = max(0, min(index, len(items) - 1))
                self.draw_list(title() if callable(title) else title, items, index, empty)
            pressed = self.input.poll(1.0)
            redraw = True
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

    def home(self) -> None:
        def build():
            return [Item(self.t("games"), self.systems, "›"), Item(self.t("ports"), self.ports, "›"),
                    Item("Aplikacje (AppImage)", self.appimages, "›"),
                    Item(self.t("settings"), self.options, "›"),
                    Item("RetroArch", self.run_retroarch, "›"),
                    Item(self.t("power"), self.power, "›")]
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
        if system.runtime == "libretro" and not (paths.CORES / system.core).is_file():
            self.message(system.name, [self.t("nocore")])
            return
        if system.runtime == "ppsspp" and not Path(paths.PPSSPP).is_file():
            self.message(system.name, ["Brak emulatora PPSSPP."])
            return
        self.message(game.name, [self.t("loading"), self.t("ingame")], wait=False)
        try:
            code = launcher.run_game(system, game)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            self.input.drain()
            self.message(game.name, [str(error)])
            return
        self.input.drain()
        log = paths.LOGS / ("psp.log" if system.runtime == "ppsspp" else "game.log")
        if code:
            self.message(game.name, [self.t("failed", code=code)] + self.tail(log))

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

    def appimages(self) -> None:
        """A starts an app; holding A opens its button mapping."""
        index = 0
        hint = "A: uruchom • przytrzymaj A: przyciski • B: wróć"
        while not self.quit:
            found = library.appimages()
            index = max(0, min(index, len(found) - 1))
            self.draw_list("Aplikacje", [Item(a.name, detail=hint) for a in found], index, (
                "Brak aplikacji. Wrzuć pliki .AppImage (aarch64) do:",
                str(paths.ROMS / "appimage")))
            for button in self.input.poll(1.0):
                if button == "b":
                    return
                if not found:
                    continue
                if button in ("up", "down"):
                    index = (index + (1 if button == "down" else -1)) % len(found)
                elif button == "a":
                    if self.long_press("a"):
                        self.mapping_menu(found[index])
                    else:
                        self.run_appimage(found[index])
                    break

    def long_press(self, button: str, seconds: float = 0.7) -> bool:
        start = time.monotonic()
        while button in self.input.held and not self.quit:
            if time.monotonic() - start >= seconds:
                return True
            self.input.poll(0.05)
        return False

    def mapping_menu(self, app: library.Entry) -> None:
        mapping = mapper.load(app.path)
        names = list(mapper.TARGETS)

        def cycle(button):
            def adjust(step):
                mapping[button] = names[(names.index(mapping[button]) + step) % len(names)]
                mapper.save(app.path, mapping)
            return adjust

        def build():
            hint = "Lewo/prawo: zmień • B: wróć (zapisane)"
            return [Item(button.upper(), value=mapper.TARGETS[mapping[button]][0],
                         adjust=cycle(button), detail=hint) for button in mapper.BUTTONS]

        self.input.drain()
        self.menu("Przyciski: " + app.name, build)

    def run_appimage(self, app: library.Entry) -> None:
        problem = library.appimage_problem(app.path)
        if problem:
            self.message(app.name, [problem])
            return
        try:
            staged = launcher.stage_appimage(app.path)
        except OSError as error:
            self.message(app.name, [str(error)])
            return
        log = paths.LOGS / "appimage.log"
        self.message(app.name, [self.t("loading"), "Menu + Start zamyka aplikację."], wait=False)
        try:
            device_ = mapper.VirtualDevice(mapper.load(app.path))
            mapper.open_nodes()
        except OSError as error:
            device_ = None
            print(f"uinput: {error}", flush=True)
        try:
            process = launcher.spawn([str(staged), "--appimage-extract-and-run"],
                                      paths.USERDATA, log,
                                      {"APPIMAGE_EXTRACT_AND_RUN": "1"})
        except (OSError, KeyError, subprocess.SubprocessError) as error:
            if device_:
                device_.close()
            self.message(app.name, [str(error)])
            return
        self.input.drain()
        if device_:
            self.input.listener = device_.button
        try:
            while process.poll() is None:
                self.input.poll(0.016 if device_ and device_.moving else 0.2)
                if device_:
                    device_.tick()
                if "menu" in self.input.held and "start" in self.input.held:
                    launcher.stop(process)
        finally:
            self.input.listener = None
            if device_:
                device_.close()
        self.input.drain()
        self.message(app.name, [self.t("done", code=process.returncode)] + self.tail(log))

    def run_retroarch(self) -> None:
        binary = Path(paths.RETROARCH)
        if not binary.is_file():
            self.message("RetroArch", ["RetroArch nie jest zainstalowany."])
            return
        config = paths.RETROARCH_CONFIG
        config.parent.mkdir(parents=True, exist_ok=True)
        if not config.exists():
            save_dir, state_dir = paths.SAVES / "retroarch", paths.STATES / "retroarch"
            config.write_text(
                'menu_driver = "rgui"\n'
                'video_driver = "gl"\n'
                'video_context_driver = "egl"\n'
                'video_fullscreen = "true"\n'
                'video_smooth = "false"\n'
                'audio_driver = "alsa"\n'
                'input_driver = "linuxraw"\n'
                'input_autodetect_enable = "true"\n'
                f'system_directory = "{paths.BIOS}"\n'
                f'libretro_directory = "{paths.CORES}"\n'
                f'savefile_directory = "{save_dir}"\n'
                f'savestate_directory = "{state_dir}"\n',
                encoding="utf-8")
        log = paths.LOGS / "retroarch.log"
        self.message("RetroArch", ["Uruchamianie…", "Menu + Start zamyka emulator."], wait=False)
        try:
            process = launcher.spawn([str(binary), "--menu", "--fullscreen", "--config", str(config)],
                                     paths.USERDATA, log)
        except (OSError, subprocess.SubprocessError) as error:
            self.message("RetroArch", [str(error)])
            return
        self.input.drain()
        while process.poll() is None:
            self.input.poll(0.1)
            if "menu" in self.input.held and "start" in self.input.held:
                launcher.stop(process)
        self.input.drain()
        self.message("RetroArch", [self.t("done", code=process.returncode)] + self.tail(log))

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
            usb_state = device.usb_internet_status()
            usb_label = {
                "connected": "Połączono",
                "connecting": "Łączenie…",
                "no_internet": "Brak internetu",
                "no_dhcp": "Brak adresu IP",
                "unsupported": "Brak obsługi w kernelu",
                "waiting": "Oczekiwanie na PC",
            }.get(usb_state, "Rozłączono" if usb_state in ("disconnected", "stopped") else usb_state)
            return [
                Item(self.t("volume"), value=f"{device.volume()}%", adjust=volume),
                Item(self.t("brightness"), value=f"{self.settings['brightness']}%", adjust=brightness),
                Item(self.t("language"), language, self.settings["language"].upper(), language),
                Item(self.t("wifi"), self.wifi, detail="wifi.txt"),
                Item("Internet USB (Windows)", self.usb_status, usb_label,
                     detail="USB-C do PC • Windows: włącz Udostępnianie połączenia internetowego"),
                Item("Internet z iPhone", self.iphone_internet,
                     {"connected": "Połączono", "no_app": "Otwórz aplikację",
                      "no_device": "Brak iPhone'a"}.get(device.iphone_proxy_status(), "—"),
                     detail="Kabel USB • aplikacja Retro Linux na iPhonie"),
                Item("Aktualizacja z iPhone", self.iphone_update, detail="Plik .update • gry i zapisy zostają"),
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

    def usb_status(self) -> None:
        state = device.usb_internet_status()
        lines = ["Status: " + state, "Windows: włącz Udostępnianie połączenia internetowego."]
        lines += self.tail(paths.LOGS / "usb-internet.log", 5)
        self.message("Internet USB (Windows)", lines)

    def iphone_internet(self) -> None:
        self.message("Internet z iPhone", [
            "Podłącz iPhone, otwórz aplikację Retro Linux",
            "i dotknij „Zaufaj”. Czekam do 30 sekund..."
        ], wait=False)
        device.command("/etc/init.d/S23iphone-internet", "restart")
        self.input.drain()
        self.message("Internet z iPhone", self.tail(paths.LOGS / "iphone-internet.log", 8))

    def iphone_update(self) -> None:
        index = 0
        while not self.quit:
            hint = "W aplikacji na iPhonie wybierz plik .update"
            self.draw_list("Zaktualizować system?",
                           [Item(self.t("no"), detail=hint), Item(self.t("yes"), detail=hint)], index)
            pressed = self.input.poll(15.0)
            if "b" in pressed or ("a" in pressed and index == 0):
                return
            if "a" in pressed:
                break
            if "up" in pressed or "down" in pressed:
                index ^= 1
        if self.quit:
            return
        self.message("Aktualizacja z iPhone", [
            "Pobieram i sprawdzam plik...", "Nie wyłączaj konsoli i nie odłączaj kabla."
        ], wait=False)
        log = paths.LOGS / "update.log"
        try:
            with open(log, "wb") as output:
                result = subprocess.run(["/usr/sbin/retro-update"], stdout=output,
                                        stderr=subprocess.STDOUT, timeout=960)
            code = result.returncode
        except (OSError, subprocess.SubprocessError):
            code = 1
        self.input.drain()
        self.message("Aktualizacja z iPhone", self.tail(log, 6))
        if code == 0:
            self.shutdown("reboot")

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
            self._usb_popup()
            self.screen.present()
            self.input.last_raw = ""
            self.input.poll(1.0)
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
            f"/userdata: {free}", f"Gry (RETROSHARE): {device.space('/share')}"])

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
