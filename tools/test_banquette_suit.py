#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Banquette qui suit sa courbe : côté du mur, réglages gardés, refus, copie, annulation, avec le vrai RhinoCommon et IronPython.

    python3 -B tools/test_banquette_suit.py        (Mac avec Rhino 9, sans l'ouvrir)

Ni la souris, ni l'écoute du plugin : l'essai appelle gdl_lien.mettre_a_jour lui-même. Rend 2 si RhinoCommon n'est pas là."""
import io
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino

if hors_rhino.manque():
    print("NON VÉRIFIÉ : " + hors_rhino.manque())
    sys.exit(2)
s = os.path.join(tempfile.mkdtemp(), "s.json")
p = subprocess.run([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "banquette.py"), os.path.dirname(ICI), s],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
if not os.path.exists(s):
    print("NON l'essai s'est arrêté :\n" + p.stdout.decode("utf-8", "replace")[-1500:])
    sys.exit(1)
with io.open(s, encoding="utf-8") as f:
    r = json.load(f)
for x in r["faits"]:
    print("  " + x + ("  (%.2f s)" % r["temps"][x] if x in r["temps"] else ""))
for x in r["fautes"]:
    print("NON " + x)
print("Banquette qui suit sa courbe : %d cas, %d faute(s)." % (len(r["faits"]), len(r["fautes"])))
sys.exit(1 if r["fautes"] else 0)
