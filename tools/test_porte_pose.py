#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Porte : volumes de chaque type, puis poser, modifier, déplacer, copier, supprimer et suivre sa courbe, avec le vrai RhinoCommon.

    python3 -B tools/test_porte_pose.py        (Mac avec Rhino 9, sans l'ouvrir)

Voir tools/hors_rhino/porte.py pour ce qui est imité : le percement du mur surtout. Rend 2 si RhinoCommon n'est pas là."""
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
hors_rhino.construire()
dossier, rate = tempfile.mkdtemp(), 0
L = [(q, os.path.join(dossier, q + ".json")) for q in ("volumes", "gestes")]
P = [subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "porte.py"), os.path.dirname(ICI), s, q], stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for q, s in L]
for (q, s), p in zip(L, P):
    texte = p.communicate()[0].decode("utf-8", "replace")
    if not os.path.exists(s):
        print("NON %s, l'essai s'est arrêté :\n%s" % (q, texte[-1500:]))
        rate += 1
        continue
    with io.open(s, encoding="utf-8") as f:
        r = json.load(f)
    for x in r["fautes"]:
        print("NON " + x)
    rate += len(r["fautes"])
    print("%s : %d essais (%s)%s, %d faute(s)." % (q, len(r["faits"]), ", ".join(r["faits"]), " ; %d volumes, %d orientés" % (r["pieces"], r["orientees"]) if "pieces" in r else "", len(r["fautes"])))
sys.exit(1 if rate else 0)
