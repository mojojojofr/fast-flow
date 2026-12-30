#!/usr/bin/env bash
# Download a clean source archive. Run as your desktop user.
set -euo pipefail
install_fast_flow() (
    if [[ $(uname -sm) != 'Linux x86_64' || $EUID -eq 0 ]]; then
        echo "Run as your regular user on x86-64 Linux." >&2
        exit 1
    fi
    local work
    work=$(mktemp -d)
    trap 'rm -rf -- "$work"' EXIT
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 \
        https://codeload.github.com/mojojojofr/fast-flow/tar.gz/refs/heads/main -o "$work/app.tar.gz"
    tar -xzf "$work/app.tar.gz" -C "$work" --strip-components=1
    bash "$work/install.sh" "$@"
)
install_fast_flow "$@"
