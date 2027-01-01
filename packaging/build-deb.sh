#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1798639880}
umask 022
source dependencies.sh
packages_for ubuntu
version="$(cat VERSION)-1"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
app=$work/usr/lib/fast-flow
units=$work/usr/lib/systemd/user
mkdir -p "$work/DEBIAN" "$app" "$units/graphical-session.target.wants" dist
install -m644 app.py backend.py cleanup.py delivery.py editor.py engine.py fetch_models.py \
    grammar.py indicator.py integrate.py runtime_paths.py shortcuts.py streaming.py \
    VERSION THIRD_PARTY.md requirements.txt models.lock "$app/"
uuid=fast-flow-holds@fast-flow.local
ext="$work/usr/share/gnome-shell/extensions/$uuid"
install -d "$ext"
install -m644 "$uuid/extension.js" "$uuid/metadata.json" "$ext/"
install -Dm755 packaging/fast-flow "$work/usr/bin/fast-flow"
install -Dm644 LICENSE "$work/usr/share/doc/fast-flow/copyright"
install -Dm644 packaging/io.local.FastFlow.desktop "$work/usr/share/applications/io.local.FastFlow.desktop"
sed -e 's|%h/.local/share/fast-flow|/usr/lib/fast-flow|g' \
    -e '/^\[Unit\]/a ConditionPathExists=%h/.local/share/fast-flow-deb/ready' \
    fast-flow.service > "$units/fast-flow.service"
ln -s ../fast-flow.service "$units/graphical-session.target.wants/fast-flow.service"
deps=$(printf '%s\n' "${packages[@]}" curl python3-venv util-linux 'libadwaita-1-0 (>= 1.4)' | sort -u | paste -sd, -)
cat > "$work/DEBIAN/control" <<CONTROL
Package: fast-flow
Version: $version
Architecture: amd64
Maintainer: Fast Flow contributors <mojojojofr@users.noreply.github.com>
Section: sound
Priority: optional
Depends: $deps
Homepage: https://github.com/mojojojofr/fast-flow
Description: Local English voice dictation for Ubuntu GNOME
 Hold a shortcut to dictate, then release to paste. The first launch
 downloads the speech and grammar models into your user account.
CONTROL
chmod 755 "$work"
find "$work" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$work" "dist/fast-flow_${version}_amd64.deb"
