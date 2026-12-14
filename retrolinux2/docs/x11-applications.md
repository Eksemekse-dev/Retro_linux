# X11 application launching

Retro Linux 2.0 includes a small launcher for user-selected `.AppImage` and
`.sh` files. It is intended to be called by the Applications view or manually
from a terminal:

```sh
python3 /userdata/retrolinux2/frontend/app_runner.py --confirm /userdata/apps/example.sh
# or
python3 /userdata/retrolinux2/frontend/app_runner.py --confirm /userdata/apps/example.AppImage
```

The convenience wrapper is `retrolinux2/scripts/run-app.sh`.

## Requirements

- An X11 server must already be running. The launcher does not start Xorg or
  another X server.
- The session must export a valid `DISPLAY`; preserve `XAUTHORITY` when the
  X server requires an authorization cookie.
- Applications run as the current unprivileged user. Do not run this launcher
  with sudo or as root.
- The selected file must be a regular executable file. Review its source and
  trust it before passing `--confirm`; shell scripts and AppImages can execute
  arbitrary code as the current user.
- AppImages must contain an AArch64/ARM64 ELF runtime. x86/x86_64 AppImages
  cannot run natively on the H700 target.
- AppImage applications may still fail when their required libraries, ABI,
  graphics stack, or FUSE support are missing. The launcher does not bundle
  dependencies or claim universal AppImage compatibility.

## X11 environment

The launcher inherits the current session environment, including `DISPLAY`,
`XAUTHORITY`, `XDG_RUNTIME_DIR`, and D-Bus variables when present. It defaults
common GUI toolkit selectors to X11 (`GDK_BACKEND=x11`,
`QT_QPA_PLATFORM=xcb`, and `SDL_VIDEODRIVER=x11`) without overriding values
explicitly configured by the session.

For AppImages on systems without a working FUSE setup, an operator may opt in
to the AppImage runtime's extraction mode by setting
`RETRO_APPIMAGE_EXTRACT_AND_RUN=1` in the environment. This still requires a
compatible AppImage runtime and writable temporary storage.

## Current project limitation

Retro Linux 2.0 is still a source scaffold. The repository does not yet provide
a verified H700 Xorg package configuration, display server startup service, or
bootable image. This launcher can use an existing X11 session but does not by
itself make the firmware an X11 desktop. The Applications frontend integration
and physical RG35XX Plus testing remain future work.
