# Retro Linux Firmware Sender (iOS)

This SwiftUI app selects a `.update` package and exports a copy through the iOS Files document picker. The user must choose the console's `RETROSHARE` volume if iOS exposes it as an external USB drive.

## Internet for the console (USB cable)

The "Internet" tab runs a SOCKS5 proxy on the iPhone's loopback port 17080. On the console `usbmuxd` and `iproxy` forward its `127.0.0.1:1080` to that port over the cable; no `ipheth` kernel driver and no Personal Hotspot are used. Keep the app in the foreground.

Only programs that use the proxy get Internet access (TCP): `curl`, and ports started from the launcher (`ALL_PROXY` is set for them). `ping`, UDP and programs without proxy support do not. Not yet verified on physical hardware.

## Build

GitHub Actions workflow: `.github/workflows/ios-firmware-sender.yml`.

The workflow builds an **unsigned IPA** on a macOS runner and uploads it as an Actions artifact. An unsigned IPA is a build artifact, not directly installable on a normal iPhone. Installation requires signing with an Apple Developer certificate and a matching provisioning profile.

## Current limitations

- The app accepts `.update` packages only. It deliberately rejects raw `.img` images; writing a whole SD-card image while the console is booted from that same card is unsafe.
- This app does not itself create a USB connection. The RG35XX Plus must expose a compatible USB mass-storage volume to iOS. The existing RNDIS USB gadget is not a mass-storage implementation, and simultaneous gadget-function support has not been verified on the stock H700 kernel.
- The console-side USB mass-storage gadget and a verified, atomic `.update` installer are not yet implemented. Until those components exist and are tested on the hardware, this app is only the iOS file-selection/export front end; it does not complete a firmware update.
