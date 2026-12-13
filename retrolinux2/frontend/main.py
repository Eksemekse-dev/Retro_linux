#!/usr/bin/env python3
"""Retro Linux 2.0 launcher entry point."""
from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path

# Installed layout: /usr/bin/retro-ui plus /usr/lib/retroui/retroui/.
for candidate in (Path(__file__).resolve().parent, Path("/usr/lib/retroui")):
    if (candidate / "retroui").is_dir():
        sys.path.insert(0, str(candidate))
        break

from retroui import device, paths  # noqa: E402
from retroui.app import App  # noqa: E402
from retroui.inputs import Input  # noqa: E402
from retroui.screen import Screen  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="draw one frame and exit")
    options = parser.parse_args()

    screen = Screen(paths.FRAMEBUFFER)
    inputs = Input()
    app = App(screen, inputs)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        if options.selftest:
            app.draw_list("Retro Linux", [], 0, ("selftest",))
            print("retro-ui selftest ok")
        else:
            device.set_brightness(app.settings["brightness"])
            app.home()
    finally:
        inputs.close()
        screen.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
