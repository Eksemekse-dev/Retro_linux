# X11 application launching

Retro Linux 2.0 installs a command-line launcher for user-selected `.AppImage`
and `.sh` files as `/usr/bin/retro-run-app`:

```sh
retro-run-app --confirm /userdata/apps/example.sh
retro-run-app --confirm /userdata/apps/example.AppImage
```

The launcher requires an already-running X11 server and a valid `DISPLAY`.
It preserves session variables such as `XAUTHORITY`, `XDG_RUNTIME_DIR` and
D-Bus settings, and defaults common GUI toolkits to their X11 backends.

AppImages must be 64-bit AArch64/ARM64 ELF files. x86/x86_64 and 32-bit ARM
AppImages are rejected. Unless `RETRO_APPIMAGE_USE_FUSE=1` is set, the runner
uses `--appimage-extract-and-run` because FUSE is not guaranteed on the H700
target. The AppImage still needs a compatible runtime and writable temporary
storage.

Applications run as the current unprivileged user. The launcher is not a
security sandbox: shell scripts and AppImages can execute arbitrary code with
that user's permissions. Only run files you trust, and do not invoke the
launcher with sudo or as root.

## Important limitation

This package provides the application runner, not the X11 server. The current
RG35XX Plus image configuration does not yet install or start Xorg, a window
manager, or an X11 session. The runner cannot display anything until a separate
X11 session is implemented and verified on the device.
