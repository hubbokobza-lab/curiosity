#!/bin/bash
# Archicad 28 : conteneurs -> .gsm -> HSF (texte). Lecture seule sur Archicad.
AC="/Applications/Graphisoft/Archicad 28"
CONV="$AC/Archicad 28.app/Contents/MacOS/LP_XMLConverter.app/Contents/MacOS/LP_XMLConverter"
W="$HOME/Desktop/GDL-Rhino"
LOG="$W/convert.log"; : > "$LOG"
rm -rf "$W/gsm" "$W/hsf"; mkdir -p "$W/gsm" "$W/hsf"

run() { "$CONV" "$@" >> "$LOG" 2>&1; echo "   [$1] code $?" | tee -a "$LOG"; }

one() {
  src="$1"; name="$(basename "$src")"; name="${name%.*}"
  echo "== $name" | tee -a "$LOG"
  case "$src" in
    *.lcf)     run extractcontainer "$src" "$W/gsm/$name" ;;
    *.libpack) run extractpackage   "$src" "$W/gsm/$name"
               # un paquet peut contenir un .lcf : on l'extrait aussi
               find "$W/gsm/$name" -name "*.lcf" | while read -r l; do
                 run extractcontainer "$l" "${l%.lcf}_x"; done ;;
  esac
  echo "   $(find "$W/gsm/$name" -name '*.gsm' | wc -l) fichiers .gsm" | tee -a "$LOG"
  run l2hsf "$W/gsm/$name" "$W/hsf/$name"
  echo "   $(find "$W/hsf/$name" -type d | wc -l) objets HSF" | tee -a "$LOG"
}

one "$AC/Bibliothèque Archicad 28/Bibliothèque Objets 27.lcf"
one "$AC/Paquets de bibliothèque Archicad/Doors and Windows.libpack"
one "$AC/Paquets de bibliothèque Archicad/Stair and Railing.libpack"
# macro système appelée par 47 objets (poignées d'étirement uniquement), extraite des objets internes
"$CONV" extractcontainer "$AC/BuiltInLibraryParts.lcf" "$W/gsm/BuiltIn" >> "$LOG" 2>&1
T="$(mktemp -d)"; cp "$W/gsm/BuiltIn/Library/Resize_A_B_ZZYZX.gsm" "$T/"
run l2hsf "$T" "$W/hsf/BuiltIn Macros"; rm -rf "$T"
echo "Terminé. Dis-moi 'ok' dans le chat." | tee -a "$LOG"
