#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
(( EUID != 0 )) || { echo 'Run as regular user.' >&2; exit 1; }
for c in wine wineboot winepath; do command -v "$c" >/dev/null || { echo "Missing $c" >&2; exit 1; }; done
export WINEPREFIX="${TENDIES_WINEPREFIX:-$HOME/.local/share/tendies-studio-build/wine64}"
export WINEARCH=win64
mkdir -p .build-windows release
wineboot -u
# Install official Windows Python and Inno Setup into this isolated prefix first.
PY='C:\Python312\python.exe'
ISCC='C:\InnoSetup6\ISCC.exe'
if ! wine "$PY" --version; then
 [[ $# -ge 1 && -f "$1" ]] || { echo 'Pass the official Python 3.12 x64 installer as argument 1.' >&2; exit 1; }
 wine "$(winepath -w "$(realpath "$1")")" /quiet InstallAllUsers=0 'TargetDir=C:\Python312' Include_pip=1 Include_launcher=0 Include_test=0 PrependPath=0
fi
if [[ ! -f "$WINEPREFIX/drive_c/InnoSetup6/ISCC.exe" ]]; then
 [[ $# -ge 2 && -f "$2" ]] || { echo 'Pass official Inno Setup 6 installer as argument 2.' >&2; exit 1; }
 wine "$(winepath -w "$(realpath "$2")")" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER '/DIR=C:\InnoSetup6'
fi
wine "$PY" -m venv .build-windows/venv
P="$(winepath -w "$PWD/.build-windows/venv/Scripts/python.exe")"
wine "$P" -m pip install -r requirements.txt 'pyinstaller>=6,<7'
wine "$P" automask.py
wine "$P" check_ffmpeg.py
wine "$P" -m unittest discover -p 'test_*.py'
wine "$P" -m PyInstaller --collect-all onnxruntime --add-data 'models;models' --collect-all imageio_ffmpeg --copy-metadata imageio-ffmpeg --noconfirm --clean --windowed --name Tendies-Studio --icon icon.ico --version-file version_info.txt --add-data 'template.tendies;.' --add-data 'icon.png;.' --add-data 'QUICKSTART_EN.md;.' --add-data 'QUICKSTART_RU.md;.' --add-data 'THIRD_PARTY_NOTICES.md;.' --workpath .build-windows/work --specpath . studio.py
test -f dist/Tendies-Studio/Tendies-Studio.exe
test -f dist/Tendies-Studio/_internal/models/u2netp.onnx
wine "$P" collect_notices.py
wine "$ISCC" setup.iss
cp installer/Tendies-Studio-Setup.exe release/Tendies-Studio-Setup.exe
(cd release; sha256sum Tendies-Studio-Setup.exe > Tendies-Studio-Setup.exe.sha256)
echo 'Windows installer ready in release/'
