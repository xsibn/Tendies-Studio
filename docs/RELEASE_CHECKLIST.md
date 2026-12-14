# Tendies Studio 9.0 Stable

## Build on Windows x64
Install Python 3.12 or 3.13 x64 and Inno Setup 6 on the BUILD machine. Unpack this archive, run `scripts/build-installer.cmd`. Internet is needed to fetch build dependencies. On success: `installer/Tendies-Studio-9.0-Setup.exe`. The target computer does not need its own Python or FFmpeg. `scripts/build-exe.cmd` makes a portable folder (do not distribute the EXE alone from that folder).

## Release gates
- [ ] Build installer on Windows, check EXE icon and version metadata.
- [ ] Install on a clean Windows 11 x64 VM without Python/FFmpeg; disconnect internet after copying installer. Test app launch, both languages, bulk import, project save/reopen, MP4 export, .tendies export, uninstall/reinstall.
- [ ] Test exported wallpaper on iPhone. Known dark/tinted icon flicker; use light appearance as workaround.
- [ ] Review THIRD_PARTY_NOTICES.md, application licensing, exact corresponding source obligations and template provenance. Publish source/required notices and assets only after clearance. The source archive itself is not a license grant.
- [ ] Sign installer with publisher certificate if available. Unsigned builds may trigger SmartScreen. Do not instruct users to disable security.
- [ ] Compute SHA-256 using `Get-FileHash .\installer\Tendies-Studio-9.0-Setup.exe -Algorithm SHA256` and publish alongside verified download.

## Validation scope

All 83 tests passed on Windows. The author verified the full-frame and compact Orbit Gallery exports on iPhone. The two depth planes matched the reference pixel for pixel at 25% and 50% scale. Test other devices, clean Windows installation and Linux separately. The Windows installer is unsigned.
