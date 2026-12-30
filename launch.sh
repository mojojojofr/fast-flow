#!/usr/bin/env bash
set -e
systemctl --user start fast-flow.service
exec /usr/bin/python3 "$HOME/.local/share/fast-flow/app.py" "$@"
