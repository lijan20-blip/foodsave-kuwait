#!/usr/bin/env bash
# Builds the static customer web app (self-contained demo mode) into _site/ for GitHub Pages.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$ROOT/_site"
rm -rf "$OUT"; mkdir -p "$OUT/assets"
cp -r "$ROOT/web-app/." "$OUT/"
cp -r "$ROOT/assets/food" "$ROOT/assets/logos" "$OUT/assets/"
rm -f "$OUT/sw.js"            # service worker is for the server-hosted app only
touch "$OUT/.nojekyll"
echo "Built $(find "$OUT" -type f | wc -l) files into _site/"
