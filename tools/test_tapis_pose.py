#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tapis posés avec le vrai RhinoCommon et IronPython : maillages, pile, courbe suivie, assemblages, un seul Ctrl+Z et un seul Ctrl+Y.

    python3 -B tools/test_tapis_pose.py        (une minute ; Mac avec Rhino 9, sans l'ouvrir)

C'est la vraie annulation de Rhino, mais ni les fenêtres d'options ni la souris.
Rend 2 si RhinoCommon n'est pas là."""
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
p = subprocess.run([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "tapis.py"), os.path.dirname(ICI), s],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
if not os.path.exists(s):
    print("NON l'essai s'est arrêté :\n" + p.stdout.decode("utf-8", "replace")[-1500:])
    sys.exit(1)
with io.open(s, encoding="utf-8") as f:
    r = json.load(f)
for x in r["fautes"]:
    print("NON " + x)
print("Tapis dans Rhino : %d gestes (%s), %d faute(s)." % (len(r["faits"]), ", ".join(r["faits"]), len(r["fautes"])))
sys.exit(1 if r["fautes"] else 0)
