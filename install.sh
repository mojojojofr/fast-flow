#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ./dependencies.sh
if [[ ${1:-} == --plan ]]; then
    packages_for "${2:?Specify arch, ubuntu or fedora}"
    printf '%s\n' "${packages[*]}"
    exit
fi
if [[ $(uname -sm) != 'Linux x86_64' || $EUID -eq 0 ]]; then
    echo "Run as your regular user on x86-64 Linux." >&2
    exit 1
fi
source /etc/os-release
if [[ ${1:-} != --prepare ]]; then
    [[ -z ${1:-} ]] || { echo "Usage: ./install.sh [--plan DISTRO | --prepare DIR]"; exit 1; }
    desktop=${XDG_CURRENT_DESKTOP:-}
    if [[ ${desktop^^} != *GNOME* || -z ${DISPLAY:-} ]]; then
        echo "Open a terminal in your GNOME desktop with XWayland available." >&2
        exit 1
    fi
    systemctl --user is-active --quiet graphical-session.target || {
        echo "The graphical systemd user session is not active." >&2; exit 1; }
    if [[ -f /usr/lib/fast-flow/runtime_paths.py ]]; then
        echo "Fast Flow is installed through APT. Open Fast Flow or run fast-flow." >&2
        exit 1
    fi
    install_packages "$ID"
    /usr/bin/python3 -c 'import app, cairo'
    /usr/bin/python3 -c 'import indicator'
    command -v parec >/dev/null
    dest="$HOME/.local/share/fast-flow"
else
    dest=${2:?Provide an empty directory for the isolated installation test}
    [[ ! -e $dest ]] || { echo "Test directory already exists." >&2; exit 1; }
fi
mkdir -p "$dest"
dest=$(realpath "$dest")
work=$(mktemp -d)
stage=$(mktemp -d "$dest/.stage.XXXXXXXX")
trap 'rm -rf -- "$work" "$stage"' EXIT
echo "Preparing Fast Flow $(cat VERSION) for Linux"
uv_url=https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-unknown-linux-gnu.tar.gz
curl -fsSL --retry 3 "$uv_url" -o "$work/uv.tar.gz"
echo "5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9  $work/uv.tar.gz" | sha256sum -c -
tar -xzf "$work/uv.tar.gz" -C "$work" --strip-components=1 uv-x86_64-unknown-linux-gnu/uv
export UV_PYTHON_INSTALL_DIR="$dest/python"
export UV_NO_CONFIG=1
"$work/uv" python install --no-bin 3.12.16
"$work/uv" venv --no-project --relocatable --managed-python --python 3.12.16 "$stage/.venv"
"$work/uv" pip install --only-binary :all: --link-mode copy --python "$stage/.venv/bin/python" -r requirements.txt
"$stage/.venv/bin/python" -c 'import sherpa_onnx, onnxruntime, tokenizers, numpy'
echo "Verifying and downloading speech and grammar models (about 1.1 GiB)"
"$stage/.venv/bin/python" fetch_models.py "$dest/models"
install -m 644 runtime_paths.py app.py shortcuts.py backend.py cleanup.py engine.py indicator.py editor.py \
    delivery.py streaming.py grammar.py integrate.py VERSION README.md LICENSE THIRD_PARTY.md models.lock "$stage/"
install -m 755 launch.sh uninstall.sh "$stage/"
if [[ ${1:-} == --prepare ]]; then
    mv "$stage"/.venv "$stage"/* "$dest/"
    echo "Isolated install prepared at $dest"
    exit
fi
bash deploy.sh "$stage" "$dest"
