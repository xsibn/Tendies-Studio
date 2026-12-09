## 7.1 — Editor cutout

Choose the exact iPhone model next to the resolution preset. The Cutout checkbox toggles the non-exported display cutout in the editor and dual preview. Open interactive preview from the top toolbar or press F6. Model selection is shared between the editor and phone preview. Cutout dimensions are approximate.

# Tendies Studio 7.0 — Interactive Preview
Open **Phone Preview** beside the device selector, or use **Interactive Preview / iPhone** in the menu.
Choose an individual iPhone model. The simulator uses a native-pixel backing surface by default (uncheck Native pixels for half resolution). The device selection in this dialog is a preview preference, not an export-device change. Change the main editor device to set export geometry.
- Drag from the bottom upward to unlock. Release early to cancel.
- From Home, drag down from the top left for Notification Center, or from the top right for Control Center. Drag up to dismiss.
- Click the side button to lock/wake, or tap the sleeping screen. AOD is simulated only on supported profiles.
- Horizontal lock-screen swipes display placeholder widget/camera screens.
- Dark and iOS UI toggles affect the preview only. Full screen expands the window.
The simulator uses baked assets and endpoint poses from the same preprocessing as native export. It approximates transition easing, system overlays, notch shapes and AOD. It does not emulate Apple Core Animation or ProMotion, and does not guarantee frame rates or pixel-exact iOS rendering. FPS measures Qt paint events, so idle readings are low. Advanced CAML, video, animated effects and custom curves are not simulated by this native-export preview. The editor and MP4 renderer remain unchanged. No iOS UI elements are exported.

## Linux
Extract the archive and run `bash scripts/install.sh` as your regular user. The installer uses sudo for system dependencies and a per-user venv for Python packages. Internet is required. Ubuntu/Debian, Fedora and Arch-family package branches are provided, but not tested on each distribution. The launcher appears in the application menu; terminal command: `~/.local/bin/tendies-studio`. To uninstall run `bash ~/.local/share/tendies-studio/uninstall.sh` (or use your XDG data directory). Existing project/settings data is left in place. Do not store projects inside the installation directory. The old installation directory is retained for data compatibility.

## Windows
Run `scripts/install-windows.cmd` then `scripts/build-installer.cmd` on a Windows build machine. Distribute the resulting installer only after testing on clean Windows and satisfying third-party license obligations. The PyInstaller bundle retains Python and FFmpeg packaging. No Windows binary was built in this environment.
