#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
[[ $(uname -m) == x86_64 ]] || { echo 'This build script targets x86_64.' >&2; exit 1; }
(( EUID != 0 )) || { echo 'Run as regular user.' >&2; exit 1; }
for c in python3 curl; do command -v "$c" >/dev/null || { echo "Missing $c" >&2; exit 1; }; done
B="$PWD/.build-linux"; mkdir -p "$B" release
python3 -m venv "$B/venv"
P="$B/venv/bin/python"
"$P" -m pip install -r requirements.txt 'pyinstaller>=6,<7' 'imageio-ffmpeg==0.6.0'
"$P" app/automask.py
"$P" -m unittest discover -p 'test_*.py'
"$P" -m PyInstaller --noconfirm --clean --onedir --name Tendies-Studio --distpath "$B/dist" --workpath "$B/work" --specpath "$B" --collect-all onnxruntime --collect-all imageio_ffmpeg --copy-metadata imageio-ffmpeg --add-data "$PWD/assets/models:assets/models" --add-data "$PWD/assets/template.tendies:assets" --add-data "$PWD/assets/icon.png:assets" --add-data "$PWD/docs/QUICKSTART_EN.md:docs" --add-data "$PWD/docs/QUICKSTART_RU.md:docs" --add-data "$PWD/docs/THIRD_PARTY_NOTICES.md:docs" "$PWD/app/studio.py"
A=$(mktemp -d "$B/AppDir.XXXXXX"); mkdir -p "$A/usr/bin"
cp -a "$B/dist/Tendies-Studio/." "$A/usr/bin/"
cp assets/icon.png "$A/tendies-studio.png"
cp assets/icon.png "$A/.DirIcon"
cat > "$A/tendies-studio.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Tendies Studio
Exec=Tendies-Studio
Icon=tendies-studio
Categories=Graphics;Video;
Terminal=false
DESKTOP
cat > "$A/AppRun" <<'RUN'
#!/bin/sh
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
# Bundled FFmpeg is exposed to code using shutil.which('ffmpeg').
export PATH="$HERE/usr/bin:$PATH"
exec "$HERE/usr/bin/Tendies-Studio" "$@"
RUN
chmod +x "$A/AppRun"
FF=$(find "$A/usr/bin/_internal/imageio_ffmpeg/binaries" -type f -name 'ffmpeg*' ! -name '*.exe' -print -quit)
[[ -n "$FF" && -x "$FF" ]] || { echo 'Bundled FFmpeg missing' >&2; exit 1; }
ln -sfn "${FF#"$A/usr/bin/"}" "$A/usr/bin/ffmpeg"
"$FF" -version >/dev/null
mkdir -p "$A/usr/share/doc/tendies-studio"
cp -r LICENSE docs/licenses docs/THIRD_PARTY_NOTICES.md docs/QUICKSTART_EN.md docs/QUICKSTART_RU.md "$A/usr/share/doc/tendies-studio/"
"$P" -m pip freeze > "$A/usr/share/doc/tendies-studio/versions.txt"
"$FF" -buildconf > "$A/usr/share/doc/tendies-studio/FFmpeg-build.txt" 2>&1
TOOL=${APPIMAGETOOL:-$B/appimagetool-x86_64.AppImage}
if [[ ! -x "$TOOL" ]]; then
 curl --fail --location --retry 3 https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage -o "$TOOL"
 chmod +x "$TOOL"
fi
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$A" "$PWD/release/Tendies-Studio-9.2.1-x86_64.AppImage"
(cd release; sha256sum Tendies-Studio-9.2.1-x86_64.AppImage > Tendies-Studio-9.2.1-x86_64.AppImage.sha256)
echo 'AppImage ready in release/'
