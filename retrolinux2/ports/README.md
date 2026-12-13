# Retro Linux 2.0 ports

The firmware scans the writable `/userdata/ports/` tree recursively for `.sh` entry points.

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
```

## Automatic permissions

When ports are imported or refreshed, the permission helper applies:

- Directories: `0755`.
- Shell entry points (`.sh`): `0755` (executable).
- Other regular files: `0644` (not executable by default).

This is intentionally not `0777`: ports do not need world-write permissions, setuid/setgid bits, file capabilities, or root privileges merely to launch.

The helper is repeatable and can repair permissions after copying a port. A newly copied port receives these modes on the next import/refresh. The underlying userdata filesystem must support Unix permission bits; FAT/exFAT may ignore chmod or present synthetic permissions.

## Runtime rules

- Scripts are never auto-executed just because they were copied into the folder. The user must select a port and confirm launch.
- A port should run as the normal frontend user, with only the permissions it needs.
- Do not run downloaded ports as root by default.
- Review scripts and dependencies for ARM64 and the firmware's available libraries.

The sample port only prints a message.
