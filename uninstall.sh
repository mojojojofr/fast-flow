#!/usr/bin/env bash
set -euo pipefail
if (( EUID == 0 )); then echo "Use your regular desktop account." >&2; exit 1; fi
dest="$HOME/.local/share/fast-flow"
if [[ ! -f "$dest/integrate.py" || ! -f "$dest/app.py" || -L "$dest" ]]; then
    echo "No standalone Fast Flow installation found at $dest" >&2
    exit 1
fi
/usr/bin/python3 "$dest/integrate.py" remove
rm -rf -- "$dest"
echo "Removed Fast Flow. Preferences and dictionary retained in ~/.config/fast-flow/."
