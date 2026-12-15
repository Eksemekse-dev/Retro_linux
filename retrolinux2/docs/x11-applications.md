# X11 application launching

Retro Linux 2.0 provides a command-line launcher for user-selected `.AppImage`
and `.sh` files. In the Buildroot target it is installed as
`/usr/bin/retro-run-app`:

```sh
retro-run-app --confirm /userdata/apps/example.sh
retro-run-app --confirm /userdata/apps/example.AppImage
```

For a source checkout, use `retrolinux2/scripts/run-app.sh` or run
`python3 retrolinux2/frontend/app_runner.py --confirm <file>`.

## Requirements

- An X11 server must already be running. The launcher does not start Xorg or another X server.
- The session must export a valid `DISPLAY`; preserve `XAUTHORITY` when the X server requires an authorization cookie.
- Applications run as the current unprivileged user. Do not run this launcher with sudo or as root.
- The selected file must be a regular executable file. Review its source and trust it before passing `--confirm`; shell scripts and AppImages can execute arbitrary code as the current user.
- Shell scripts are executed directly, so their shebang selects the interpreter (for example `/bin/sh` or `/bin/bash`).
- AppImages must contain a 64-bit AArch64/ARM64 ELF runtime. x86/x86_64 and 32-bit ARM AppImages are rejected.

## AppImage runtime mode

The launcher defaults to `--appimage-extract-and-run` because the H700 target may not have a working FUSE setup. This mode still requires a compatible AppImage runtime and writable temporary storage. If FUSE has been configured and verified on the target, set `RETRO_APPIMAGE_USE_FUSE=1` to use the normal AppImage mount path instead.

The launcher inherits the current session environment, including `DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, and D-Bus variables when present. It defaults common GUI toolkit selectors to X11 (`GDK_BACKEND=x11`, `QT_QPA_PLATFORM=xcb`, and `SDL_VIDEODRIVER=x11`) without overriding values explicitly configured by the session.

## Current project limitation

Retro Linux 2.0 is still a source scaffold. The repository does not yet provide a verified H700 Xorg package configuration, display server startup service, or bootable image. The packaged launcher can use an existing X11 session, but it does not by itself make the firmware an X11 desktop. Applications frontend integration and physical RG35XX Plus testing remain future work.
