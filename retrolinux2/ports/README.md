# Retro Linux 2.0 ports

This directory documents the user-data ports layout. Installed firmware will scan `/userdata/ports/` recursively.

## Supported layout

```
/userdata/ports/
  quick-test.sh
  games/
    example-port/
      port.ini
      run.sh
  tools/
    diagnostics/
      port.ini
      run.sh
  chroot/
    rootfs/                 # optional managed compatibility root
```

A port entry point is a `.sh` file. A `port.ini` manifest should sit beside nested entry points and declare a display name, description, architecture and runtime mode. The launcher must show the path and ask before starting it.

## Runtime rules

- Scripts are never auto-executed just because they were copied into the folder.
- Run ports under a dedicated unprivileged account with a minimal environment.
- A legacy port can request the managed compatibility chroot in its manifest. The launcher uses only the fixed administrator-managed root at `/userdata/ports/chroot/rootfs`.
- Do not let a port choose an arbitrary chroot root or run as root by default.
- A chroot is not a full security sandbox. Keep sensitive host paths, credentials and unrestricted system write access out of it.
- Scripts and dependencies must be reviewed for ARM64 and the firmware's available libraries.

The sample port only prints a message. It does not demonstrate or enable chroot execution.
