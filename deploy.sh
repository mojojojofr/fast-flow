#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
stage=${1:?Run ./install.sh}
dest=${2:?Run ./install.sh}
[[ "$dest" == "$(realpath "$HOME/.local/share/fast-flow")" && "$stage" == "$dest"/.stage.* ]]
units="$HOME/.config/systemd/user"
mkdir -p "$units"
backup=$(mktemp -d "$dest/.backup.XXXXXXXX")
old_active=0
old_enabled=0
if systemctl --user is-active --quiet fast-flow.service; then old_active=1; fi
if systemctl --user is-enabled --quiet fast-flow.service; then old_enabled=1; fi
if [[ -f $units/fast-flow.service ]]; then cp "$units/fast-flow.service" "$backup/unit"; fi
systemctl --user stop fast-flow.service 2>/dev/null || true
moved=()
restore() {
    trap - ERR
    set +e
    echo "Installation failed. Restoring previous application files." >&2
    systemctl --user stop fast-flow.service 2>/dev/null
    if (( !old_enabled )); then systemctl --user disable fast-flow.service 2>/dev/null; fi
    if [[ -f $backup/unit ]]; then
        cp "$backup/unit" "$units/fast-flow.service"
    else
        rm -f "$units/fast-flow.service"
        /usr/bin/python3 integrate.py remove
    fi
    for name in "${moved[@]}"; do
        if [[ -e $dest/$name ]]; then mv "$dest/$name" "$stage/"; fi
        if [[ -e $backup/$name ]]; then mv "$backup/$name" "$dest/"; fi
    done
    systemctl --user daemon-reload
    if (( old_active )); then systemctl --user start fast-flow.service; fi
    exit 1
}
trap restore ERR
for file in "$stage"/.venv "$stage"/*; do
    name=${file##*/}
    if [[ -e $dest/$name ]]; then mv "$dest/$name" "$backup/"; fi
    moved+=("$name")
    mv "$file" "$dest/"
done
"$dest/.venv/bin/python" -c 'import sherpa_onnx, onnxruntime, tokenizers'
install -m 644 fast-flow.service "$units/"
/usr/bin/python3 integrate.py
systemctl --user daemon-reload
systemctl --user enable --now fast-flow.service
sleep 2
systemctl --user is-active --quiet fast-flow.service
trap - ERR
rm -rf -- "$backup"
echo "Fast Flow is running. Open it from Applications to choose a microphone."
