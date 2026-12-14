# Retro Linux Firmware Sender (iOS)

This SwiftUI app selects a `.update` package and exports a copy through the iOS Files document picker. The user must choose the console's `RETROSHARE` volume if iOS exposes it as an external USB drive.

## Internet for the console (USB cable)

The "Internet" tab runs a SOCKS5 proxy on the iPhone's loopback port 17080. On the console `usbmuxd` and `iproxy` forward its `127.0.0.1:1080` to that port over the cable; no `ipheth` kernel driver and no Personal Hotspot are used. Keep the app in the foreground.

Only programs that use the proxy get Internet access (TCP): `curl`, and ports started from the launcher (`ALL_PROXY` is set for them). `ping`, UDP and programs without proxy support do not. Not yet verified on physical hardware.

## System updates

The "Aktualizacja" tab takes a `.update` file (artifact `retrolinux2-update` of the image workflow; unzip it first) and serves it on loopback port 17081. On the console, Settings, "Aktualizacja z iPhone" downloads it, verifies its SHA-256 and installs the new system at the next start. Games, saves and settings stay. The kernel and bootloader are not updated this way.

## Build

GitHub Actions workflow: `.github/workflows/ios-firmware-sender.yml`.

The workflow builds an **unsigned IPA** on a macOS runner and uploads it as an Actions artifact. An unsigned IPA is a build artifact, not directly installable on a normal iPhone. Installation requires signing with an Apple Developer certificate and a matching provisioning profile.
