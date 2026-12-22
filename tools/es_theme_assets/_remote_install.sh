#!/bin/bash
# Remote half of install.sh -- staged assets are in /tmp/mca-theme-install
set -e
B=/etc/emulationstation/themes
R=/tmp/mca-theme-install
N=0
for d in "$R"/es-theme-*; do
  [ -d "$d" ] || continue
  t=$(basename "$d")
  echo "installing $t"
  cp -r "$d/." "$B/$t/"
  find "$d" -type f -printf '%P\n' | while read -r f; do
    chmod 777 "$B/$t/$f"
  done
  N=$((N+1))
done
rm -rf "$R"
sudo systemctl restart emulationstation
sleep 3
echo "ES: $(systemctl is-active emulationstation)"
echo "installed $N theme(s)"
find -L "$B" -iname '*makecode*' -type f | wc -l | xargs echo "total makecode assets on device:"
