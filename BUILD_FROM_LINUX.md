# Tendies Studio 7.7 — building both releases from Linux

Ubuntu/Debian x86-64, as a normal user:

```sh
sudo apt update
sudo apt install -y python3 python3-venv python3-pip curl binutils ffmpeg libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0 libdbus-1-3 fonts-dejavu-core wine wine64
bash build-appimage.sh
```

AppImage bundles Python, Qt, ONNX Runtime, the checked segmentation model, FFmpeg and app assets. It still needs compatible host glibc and graphical drivers/libraries. Build on the oldest distribution you intend to support (e.g. Ubuntu 22.04 with a supported newer Python, or Ubuntu 24.04). A build on a newer Ubuntu may not run on older releases. A graphical smoke test on a clean system is essential.

For Windows, download the **Windows installer (64-bit)** for Python 3.12.10 from https://www.python.org/downloads/release/python-31210/ and Inno Setup **6** from https://jrsoftware.org/isdl.php (check publisher and official hashes/signatures). Run:

```sh
bash build-windows-linux.sh ~/Downloads/python-3.12.10-amd64.exe ~/Downloads/innosetup-6.7.3.exe
```

Adjust filenames to match downloads. The script uses a dedicated Wine prefix; does not modify the default prefix. Windows Python and Inno are installed there, and PyInstaller runs under Windows Python. Wine compatibility varies; if Python/Qt/ONNX or Inno fails under Wine, build on a Windows VM or Windows CI runner using the original scripts. Some Wine distributions require i386 support for Inno 6. Do not run Wine as root. Neither build requires disabling antivirus or system protections.

Files appear under `release/`, with SHA-256 files. Build needs internet. These scripts have been syntax checked; actual packaging was not executed in the development sandbox because dependencies and network are unavailable. Test the final installer on clean Windows and AppImage on clean Linux before publication. Review THIRD_PARTY_NOTICES.md and corresponding-source requirements for the shipped binaries, plus model and template rights. Unsigned Windows installer may trigger SmartScreen.
