#!/bin/bash
# Install MakeCode Arcade artwork into EmulationStation themes on a remote device.
#
# Usage (from repo root, via ~/bin/rexec or direct ssh):
#   bash tools/es_theme_assets/install.sh <host>                  # all themes present on the device
#   bash tools/es_theme_assets/install.sh <host> replica switch   # only selected themes
#
# Example:
#   bash tools/es_theme_assets/install.sh rgb30c
#   bash tools/es_theme_assets/install.sh r36s freeplay minimal-arkos
#
# Notes:
#   - Run from the repository root on the Windows host (Git Bash).
#   - The script copies assets/es-theme-* into /etc/emulationstation/themes/ over ssh,
#     chmod 777 (ArkOS/Debian themes are world-writable), then restarts ES.
#   - muOS (cubexx) is NOT supported: it uses its own theme system, not es-theme-*.
set -euo pipefail

HOST=${1:?usage: install.sh <host> [theme ...]}
shift || true

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
ASSETS="$ROOT/tools/es_theme_assets/assets"
REMOTE=/tmp/mca-theme-install
B=/etc/emulationstation/themes

if [ $# -gt 0 ]; then
    THEMES=("$@")
else
    THEMES=()
    for d in "$ASSETS"/es-theme-*; do
        THEMES+=("$(basename "$d" | sed 's/^es-theme-//')")
    done
fi

echo "=== Host: $HOST | themes: ${THEMES[*]} ==="

# Remote: clean staging area, list which themes actually exist
~/bin/rexec "$HOST" "rm -rf $REMOTE && mkdir -p $REMOTE"

COUNT=0
for t in "${THEMES[@]}"; do
    src="$ASSETS/es-theme-$t"
    [ -d "$src" ] || { echo "skip $t: no assets"; continue; }
    exists=$(~/bin/rexec "$HOST" "[ -d $B/es-theme-$t ] && echo yes || echo no" 2>/dev/null | tr -d '\r' | tail -1)
    if [ "$exists" != "yes" ]; then
        echo "skip $t: not installed on device"
        continue
    fi
    ~/bin/rexec "$HOST" "mkdir -p $REMOTE/es-theme-$t"
    scp -q -o BatchMode=yes -r "$src/." "$HOST:$REMOTE/es-theme-$t/"
    COUNT=$((COUNT+1))
    echo "staged $t"
done

[ "$COUNT" -gt 0 ] || { echo "nothing to install"; exit 1; }

# Remote: copy into place, fix permissions, restart ES.
# Upload the script instead of piping via heredoc -- nested heredocs through rexec are unreliable.
scp -q -o BatchMode=yes "$ROOT/tools/es_theme_assets/_remote_install.sh" "$HOST:/tmp/mca-theme-install.sh"
~/bin/rexec "$HOST" "bash /tmp/mca-theme-install.sh; rm -f /tmp/mca-theme-install.sh"

echo "done: $COUNT theme(s) installed on $HOST"
