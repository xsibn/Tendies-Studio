#!/usr/bin/env bash
set -euo pipefail
D="${XDG_DATA_HOME:-$HOME/.local/share}/tendies-studio"
if [[ ( ! -f "$D/app/studio.py" && ! -f "$D/studio.py" ) || ! -f "$D/.venv/pyvenv.cfg" ]]; then echo 'Installation not found.'; exit 1; fi
rm -f -- "$HOME/.local/bin/tendies-studio" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/tendies-studio.desktop"
rm -rf -- "$D"
echo 'Application removed. Existing projects and settings were preserved.'
