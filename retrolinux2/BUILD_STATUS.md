# Retro Linux 2.0 build status

**Current state: hardware bring-up / build-system integration. No flashable IMG exists.**

The Python/SDL2 frontend scaffold and Buildroot external package are present. Static validation checks the source tree and the nested Ports permission helper.

The pinned KNULLI submodule provides a known RG35XX Plus H700 hardware reference, including its legacy kernel configuration, device-specific DT, boot-package inputs and genimage layout. Those files are reference inputs, not proof that an independent Retro Linux image can boot.

Do not flash an experimental image until the independent Buildroot defconfig, kernel/boot packaging and final partition image have passed CI inspection. Physical hardware testing is still required for display, speaker, controls, Wi-Fi, storage, shutdown and thermals.

See [H700 bring-up notes](../docs/retrolinux2-h700-bringup.md).
