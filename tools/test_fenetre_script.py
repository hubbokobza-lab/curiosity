#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Outil Fenêtre piloté par curiosity.py : une guillotine posée en un seul appel, tous les réglages donnés ensemble retenus, dans poser comme dans
modifier ; et les appels qui marchaient déjà donnent le même résultat qu'avant.

    python3 -B tools/test_fenetre_script.py        (20 s ; Mac avec Rhino 9, sans l'ouvrir)

Ce qui est imité : voir tools/hors_rhino/fenetre_script.py. Rend 2 si RhinoCommon n'est pas là."""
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
p = subprocess.run([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "fenetre_script.py"), os.path.dirname(ICI), s],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
if not os.path.exists(s):
    print("NON l'essai s'est arrêté :\n" + p.stdout.decode("utf-8", "replace")[-1500:])
    sys.exit(1)
with io.open(s, encoding="utf-8") as f:
    r = json.load(f)
for x in r["fautes"]:
    print("NON " + x)
print("Un seul appel : %d poses ou modifications (%s)." % (len(r["faits"]), ", ".join(r["faits"])))
print("Ordre des réglages : %d appels qui marchaient, inchangés ; %d qui en perdaient, comparés ; %d autres outils regardés." % (r["pareils"], r["corriges"], len(r["autres"])))
print("%d faute(s)." % len(r["fautes"]))
sys.exit(1 if r["fautes"] else 0)
