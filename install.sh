#!/usr/bin/env bash
# Link rocky into ~/.local/bin so `rocky` works from anywhere.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$HOME/.local/bin"
ln -sfn "$here/bin/rocky" "$HOME/.local/bin/rocky"
chmod +x "$here/bin/rocky" "$here"/commands/*.sh
echo "linked ~/.local/bin/rocky -> $here/bin/rocky"
