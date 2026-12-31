#!/bin/bash
# Construit le paquet Rhino (yak) : lanceur .rhp + code Python. Usage : tools/paquet.sh [--test|--public]
set -euo pipefail
W="$(cd "$(dirname "$0")/.." && pwd)"
DOTNET="${DOTNET:-$HOME/.dotnet/dotnet}"
YAK="${YAK:-/Applications/Rhino 9.app/Contents/Resources/bin/yak}"
OUT="$W/dist/paquet"
VERSION="$(sed -n 's/^version: *//p' "$W/plugin/manifest.yml")"

sed -i '' "s#<Version>.*</Version>#<Version>$VERSION</Version>#" "$W/plugin/Curiosity.csproj"
python3 "$W/tools/verif_py27.py"
python3 -B "$W/tools/test_gestionnaires.py"
python3 -B "$W/tools/test_vignettes.py"
python3 -B "$W/tools/test_palette.py"
"$DOTNET" build "$W/plugin/Curiosity.csproj" -c Release -o "$W/plugin/bin" --nologo -v q

rm -rf "$OUT"; mkdir -p "$OUT/python/gdl" "$OUT/python/rhino"
cp "$W/plugin/bin/Curiosity.rhp" "$W/plugin/manifest.yml" "$OUT/"
cp "$W/gdl/"*.py "$OUT/python/gdl/"
cp "$W/rhino/"*.py "$OUT/python/rhino/"
cp -R "$W/rhino/vignettes" "$W/rhino/textures_mobilier" "$W/rhino/palette" "$OUT/python/rhino/"   # images du sélecteur, matières du mobilier, palette (boutons, icônes, macros)
mkdir -p "$OUT/python/data/images"; cp "$W/data/images/sources.csv" "$OUT/python/data/images/"  # liste de la banque d'images des cadres
cp "$W/NOTICE" "$OUT/"
[ -f "$W/plugin/icon.png" ] && cp "$W/plugin/icon.png" "$OUT/" || true

cd "$OUT"
"$YAK" build --platform any
ls -la "$OUT"/*.yak
PKG="$(ls -t "$OUT"/*.yak | head -1)"
case "${1:-}" in
  --test)   "$YAK" push --source https://test.yak.rhino3d.com "$PKG" ;;
  --public) "$YAK" push "$PKG" ;;
esac
