# -*- coding: utf-8 -*-
"""Tableaux : une image par place dans une disposition, dossier d'images de l'utilisateur, cadres d'avant inchangés ; liste de la banque lisible.

    python3 -B tools/test_tableaux.py       (20 s, Mac avec Rhino 9, qui n'est pas ouvert ; rend 2 si la pose n'a pas pu être essayée)"""
from __future__ import print_function
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(ICI, "..", "rhino")]
import gdl_cadre_images as IMG      # noqa: E402
import hors_rhino                   # noqa: E402

fautes = []
L = IMG.liste()
for nom in ("id", "fichier", "page"):
    v = [l.get(nom) for l in L]
    if len(set(v)) != len(v) or not all(v):
        fautes.append("banque : « %s » vide ou en double" % nom)
for l in L:
    if l["motif"] not in dict(IMG.MOTIFS) or l["licence"] not in ("CC0 1.0", "Domaine public") or not l["url"].startswith("https://") or min(int(l["largeur"]), int(l["hauteur"])) < 200:
        fautes.append("banque : ligne à revoir, %s" % l["id"])
for m, _n in IMG.MOTIFS:
    if len(IMG.du_motif(m)) < 8:
        fautes.append("banque : moins de huit images pour « %s »" % m)
print("Banque : %d images" % len(L))
if not hors_rhino.manque():
    with tempfile.TemporaryDirectory() as d:
        sortie = os.path.join(d, "tableaux.txt")
        r = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "tableaux.py"), hors_rhino.RACINE, sortie, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(r.stdout.decode("utf-8", "replace")[-4000:])
        if not os.path.exists(sortie) or open(sortie).read().strip() != "0":
            fautes.append("pose : voir ci-dessus")
print("\n".join(fautes) or "TOUT EST BON")
sys.exit(1 if fautes else 2 if hors_rhino.manque() else 0)
