#!/bin/sh
# Renders the README images from sources/samples.html into docs/images.
set -e
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p docs/images
for name in ${*:-cover glyphs cuts features ui}; do
  google-chrome --headless --user-data-dir="$tmp" --allow-file-access-from-files --hide-scrollbars \
    --window-size=1600,800 --force-device-scale-factor=2 --virtual-time-budget=3000 \
    --screenshot="docs/images/$name.png" "file://$PWD/sources/samples.html#$name" 2>/dev/null
done
