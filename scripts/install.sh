#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if (( EUID == 0 )); then echo 'Run as your regular user, not root.' >&2; exit 1; fi
D="${XDG_DATA_HOME:-$HOME/.local/share}/tendies-studio"
BIN="$HOME/.local/bin"
APP="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
printf '\n  Tendies Studio 9.2.3 | Linux installer\n\n'
. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in
  *ubuntu*|*debian*) sudo apt-get update; sudo apt-get install -y python3 python3-venv ffmpeg libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0 libdbus-1-3 fonts-dejavu-core;;
  *fedora*) sudo dnf install -y python3 python3-pip ffmpeg-free mesa-libEGL mesa-libGL libxkbcommon-x11 xcb-util-cursor dejavu-sans-fonts;;
  *arch*|*cachyos*) sudo pacman -S --needed python python-pip ffmpeg libglvnd libxkbcommon-x11 xcb-util-cursor ttf-dejavu;;
  *) echo 'Unsupported automatic package installation. Install Python 3, venv, FFmpeg and Qt runtime libraries manually.';;
esac
command -v python3 >/dev/null; command -v ffmpeg >/dev/null
mkdir -p "$D" "$BIN" "$APP"
printf '\n[1/3] Python environment\n'
python3 -m venv "$D/.venv"
"$D/.venv/bin/python" -m pip install -r requirements.txt
"$D/.venv/bin/python" app/automask.py "$D/assets/models/u2netp.onnx"
printf '\n[2/3] Application files\n'
mkdir -p "$D/app" "$D/assets" "$D/docs"
install -m 644 app/*.py "$D/app/"
install -m 644 assets/icon.png assets/icon.ico assets/template.tendies "$D/assets/"
install -m 644 docs/*.md "$D/docs/"
install -m 644 LICENSE "$D/LICENSE"
cp -r docs/licenses "$D/docs/"
install -m 755 scripts/uninstall.sh "$D/uninstall.sh"
printf '#!/usr/bin/env bash\nexec %q %q "$@"\n' "$D/.venv/bin/python" "$D/app/studio.py" > "$BIN/tendies-studio"
chmod +x "$BIN/tendies-studio"
printf '\n[3/3] Desktop integration\n'
cat > "$APP/tendies-studio.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Tendies Studio
Comment=Motion design for iPhone wallpapers
Exec="$BIN/tendies-studio"
Icon=$D/assets/icon.png
Terminal=false
Categories=Graphics;Video;
StartupNotify=true
EOF
# Remove obsolete launcher only; keep previous project and settings data.
rm -f -- "$APP/xsibn-tendies-studio-3.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$APP" || true
printf '\nInstalled successfully. Open Tendies Studio from your app menu.\nCLI: %s/tendies-studio\n' "$BIN"
