#!/bin/sh
# Extract and decode the game-data CSV/TOML files from a Clash Royale Android package you have obtained yourself.
# Usage: sh datamine/tools/extract_apk_assets.sh <package.xapk or .apk> <out_dir>
# Needs unzip and Python 3 (plus the `zstandard` package for newer builds).
set -e
PKG="$1"; OUT="$2"
[ -f "$PKG" ] && [ -n "$OUT" ] || { echo "usage: $0 <package.xapk|.apk> <out_dir>"; exit 1; }
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
case "$PKG" in
  *.xapk)
    unzip -p "$PKG" manifest.json | grep -oE '"version_(name|code)":"[^"]*"' || true
    unzip -q -o "$PKG" install_time_asset_pack.apk com.supercell.clashroyale.apk -d "$WORK" 2>/dev/null || true ;;
  *) cp "$PKG" "$WORK/com.supercell.clashroyale.apk" ;;
esac
for a in "$WORK"/install_time_asset_pack.apk "$WORK"/com.supercell.clashroyale.apk; do
  [ -f "$a" ] && unzip -q -o "$a" 'assets/csv_logic/*' 'assets/csv_client/*' 'assets/version.number' -d "$WORK/raw" 2>/dev/null || true
done
python -I "$HERE/decode_sc.py" "$WORK/raw/assets" "$OUT"
echo "decoded into $OUT"
