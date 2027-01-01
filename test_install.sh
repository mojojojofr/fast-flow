#!/usr/bin/env bash
# Check packaging without changing the running desktop.
set -euo pipefail
cd "$(dirname "$0")"
for script in *.sh packaging/*.sh packaging/fast-flow; do bash -n "$script"; done
for distro in arch ubuntu fedora; do
    plan=$(./install.sh --plan "$distro")
    [[ $plan == *gnome-settings-daemon* && $plan == *xdg-desktop-portal-gnome* ]]
done
if ./install.sh --plan unsupported >/dev/null 2>&1; then exit 1; fi
export GSETTINGS_BACKEND=memory
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export HOME="$work"
export XDG_DATA_HOME="$work/.local/share"
/usr/bin/python3 integrate.py
desktop="$work/.local/share/applications/io.local.FastFlow.desktop"
grep -q "$work/.local/share/fast-flow/launch.sh" "$desktop"
if command -v desktop-file-validate >/dev/null; then desktop-file-validate "$desktop"; fi
if [[ $(gnome-shell --version 2>/dev/null) =~ ^GNOME\ Shell\ (50|51)\. ]]; then
    uuid=fast-flow-holds@fast-flow.local
    for file in metadata.json extension.js; do
        cmp "$uuid/$file" "$XDG_DATA_HOME/gnome-shell/extensions/$uuid/$file"
    done
fi
echo "Installer checks passed."
