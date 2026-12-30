#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fenêtre d'après une courbe : poser, déplacer, copier, supprimer, changer les options, déformer la courbe ; pour chaque geste, un seul Ctrl+Z
remet la fenêtre, sa courbe et le trou, et un seul Ctrl+Y les refait.

    python3 -B tools/test_fenetre_annuler.py        (10 s ; Mac avec Rhino 9, sans l'ouvrir)

C'est la vraie annulation de Rhino, mais ni le clavier ni le Gumball : voir tools/hors_rhino/fenetre_annuler.py pour ce qui est imité.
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
p = subprocess.run([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "fenetre_annuler.py"), os.path.dirname(ICI), s],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
if not os.path.exists(s):
    print("NON l'essai s'est arrêté :\n" + p.stdout.decode("utf-8", "replace")[-1500:])
    sys.exit(1)
with io.open(s, encoding="utf-8") as f:
    r = json.load(f)
for x in r["fautes"]:
    print("NON " + x)
print("Annuler, rétablir : %d gestes (%s), %d faute(s)." % (len(r["faits"]), ", ".join(r["faits"]), len(r["fautes"])))
sys.exit(1 if r["fautes"] else 0)
