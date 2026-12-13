# Retro Linux 2.0 architecture

## Goal

Build a small, maintainable Linux firmware for the Anbernic RG35XX Plus (Allwinner H700), with a Python-based controller-friendly frontend and independently managed emulators and ports.

This is a new userspace and product design, not a new Linux kernel written from scratch. Hardware enablement still depends on a compatible H700 boot chain, kernel, device tree, firmware, and board-specific configuration.

## Architecture

1. **Boot and hardware layer**
   - Reuse and audit the known RG35XX Plus boot-chain and board information from the pinned KNULLI source as a reference.
   - Select and pin a compatible kernel, device tree, U-Boot and firmware set.
   - Keep thermal management, regulator limits, storage layout and watchdog behavior intact.
   - No overclocking or bypass of thermal protections.

2. **Build system**
   - Buildroot with a project-owned external tree under `retrolinux2/external`.
   - Keep package selection minimal and reproducible.
   - Separate host build cache, downloaded sources, generated output and user data.
   - Do not rebuild emulators when only the Python frontend changes.

3. **Frontend**
   - Python 3 application under `retrolinux2/frontend`.
   - SDL2 and SDL2_ttf provide display, controller input, audio device access and text rendering.
   - SDL2 is accessed using Python's standard-library `ctypes`; no dependency on python-pygame.
   - Main views: Systems, Games, Ports, Applications, Network, Settings, Power.
   - START opens the system menu; BACK returns to the previous view.
   - Controller mappings must be detected and configured on the real device.

4. **Audio and controls**
   - Kernel configuration must enable the exact RG35XX Plus audio codec, I2S/DAI, amplifier and ALSA components identified during board audit.
   - ALSA userspace provides the mixer/device layer; SDL2 audio is used by the frontend and games.
   - The built-in speaker and headphone output must be tested separately, including volume/mute controls and safe mixer defaults.
   - SDL2 GameController/joystick APIs provide button and axis input. A user-editable mapping is stored in persistent config.
   - Validate physical buttons, d-pad behavior, hotplug if supported, and controller input while returning from an emulator.
   - Do not claim speaker or gamepad support until the actual hardware paths are verified.

5. **User data**
   - Persistent writable data is separate from the system image.
   - Proposed layout:
     ```
     /userdata/
       roms/{nes,snes,gb,gbc,gba,psx,psp,...}/
       bios/
       emulators/
       ports/
         *.sh
         <category>/<port-name>/*.sh
         chroot/
       apps/
         appimage/
       saves/
       states/
       screenshots/
       config/
       logs/
     ```
   - ROM and BIOS files are supplied by the user. The firmware does not bundle copyrighted games or proprietary BIOS files.

6. **Emulator manager**
   - A registry maps system IDs to executable paths, supported extensions, arguments and BIOS requirements.
   - Each emulator runs as a child process. The frontend suspends its own rendering while the emulator is active, then restores the menu on exit.
   - Emulator packages are versioned independently from the base system.
   - Candidate emulators must be evaluated for ARM64, H700 performance, controller support, audio/video output and license compatibility before inclusion.

7. **Ports manager and shell scripts**
   - The Ports view scans `/userdata/ports/` recursively for `.sh` entry points and displays scripts by folder/category.
   - A port can live directly in `ports/` or in a nested directory such as `ports/<category>/<port-name>/`.
   - A permission refresh helper sets directories to mode `0755`, `.sh` entry points to `0755`, and other regular files to `0644`; it never applies `0777`, setuid, setgid or file capabilities.
   - The helper runs after importing/copying ports and can be run again to repair permissions. New ports added later are handled on the next import/refresh.
   - The userdata filesystem must support Unix permission bits (for example ext4). FAT/exFAT may ignore or emulate chmod permissions.
   - Prefer a small metadata file beside each entry point (name, description, architecture, command and whether a compatibility root is required); do not infer arbitrary commands from filenames.
   - Never execute a discovered script automatically. Show its source location and request explicit user confirmation.
   - Run ports as a dedicated unprivileged account with a minimal environment, controlled working directory, output logging and a clean exit path.
   - Some legacy ports may require a shared compatibility chroot under `/userdata/ports/chroot/`. The launcher must use a fixed, administrator-managed root and an explicit per-port manifest; it must not accept a user-supplied chroot path or silently run scripts as root.
   - A chroot is filesystem isolation, not a complete security sandbox. Do not expose host credentials or unrestricted writable system paths to ports. Do not mount sensitive host paths into the compatibility root.
   - Validate scripts and their architecture/dependencies before adding them. The firmware does not bundle proprietary game data.

8. **Applications**
   - `/userdata/apps/` is the user application directory.
   - `/userdata/apps/appimage/` is a discovery/import directory, not a promise that every AppImage will run.
   - Accept only ARM64-compatible applications whose required ABI, libraries, FUSE/runtime model and permissions are supported. Prefer native Buildroot packages or a documented portable application format.
   - Never execute an imported file automatically.

9. **Network**
   - Wi-Fi management will use NetworkManager only if its footprint and H700 integration are acceptable; otherwise use wpa_supplicant plus a small project-owned service.
   - iPhone USB tethering requires the kernel ipheth driver plus userspace device pairing/trust, DHCP and routing. A kernel option alone is insufficient.
   - Network changes must be recoverable locally without requiring a network connection.

10. **Settings and safety**
    - Brightness, volume, Wi-Fi, language, controller mapping, UI theme, storage and system information.
    - Graceful shutdown and reboot through a privileged, narrowly scoped system service.
    - Do not expose arbitrary root shell commands through the frontend.

## Proposed repository layout

```
retrolinux2/
  external/
    external.desc
    external.mk
    Config.in
    configs/                 # added after board configuration is verified
    package/retro-ui/
  frontend/
    main.py
  ports/
    README.md
    examples/
  board/                     # H700 integration after boot-chain audit
  docs/
```

## Implementation phases

- **Phase 0 — scaffold:** architecture, external-tree skeleton and frontend entry point.
- **Phase 1 — hardware audit:** document exact boot chain, kernel, device tree, storage partitions, display, input, speaker/audio codec, amplifier, Wi-Fi and power behavior.
- **Phase 2 — bootable minimal image:** pinned Buildroot and H700 board integration; boot to a recovery-capable shell before adding the GUI.
- **Phase 3 — frontend and hardware I/O:** SDL2-based Python launcher, speaker/audio path, controller navigation and settings.
- **Phase 4 — emulators and ports:** add one emulator at a time; add recursive ports discovery and controlled script execution; verify performance and input on hardware.
- **Phase 5 — networking and apps:** Wi-Fi, iPhone tethering, application import and validation.
- **Phase 6 — release:** reproducible build, image inspection, checksum, recovery instructions and physical-device test report.

## Acceptance criteria

A release is not considered usable until it boots on the exact RG35XX Plus hardware, recognizes controls, renders correctly, plays audio through the built-in speaker and headphones, mounts persistent storage, launches and exits at least one legally supplied test ROM and one approved port, shuts down safely, and recovers from a failed frontend launch.

## Current status

The repository contains an initial architecture and source scaffold. No Buildroot defconfig, H700 boot integration, complete image, audio hardware test, controller hardware test, ports chroot, or physical-device test is claimed yet.
