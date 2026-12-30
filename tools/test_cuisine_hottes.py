# -*- coding: utf-8 -*-
"""Formes des hottes (rhino/cuisine_hottes.py), sans Rhino : volumes fermés, quadrilatères, cotes tenues, rien qui dépasse
du plafond ni ne descende sous la distance demandée.

    python3 -B tools/test_cuisine_hottes.py"""
from __future__ import division, print_function, unicode_literals
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import cuisine_facades as CF
import cuisine_hottes as CH

fautes, essais = [], 0
for cle, nom, lieu, forme, largeur in CH.MODELES:
    for k in (0.8, 1.0, 1.25):
        for zp in (2.4, 2.6, 3.2):
            for ecart in (0.55, CH.DISTANCE, 0.75):
                essais += 1
                plan = 0.94
                q = {"L": largeur * k, "z0": plan + ecart, "zp": zp, "y": -0.32, "a": -1.6, "b": 2.0, "plan": plan}
                lot = forme(q)
                ou = "%s, largeur %.2f, plafond %.2f, distance %.2f : " % (cle, largeur * k, zp, ecart)
                for i, (S, F, mat, _p) in enumerate(lot.morceaux):
                    if CF.ouvertures(S, F):
                        fautes.append(ou + "morceau %d (%s) ouvert" % (i, mat))
                    if CF.volume(S, F) <= 0:
                        fautes.append(ou + "morceau %d (%s) retourné" % (i, mat))
                    if any(len(set(f)) != 4 for f in F):
                        fautes.append(ou + "morceau %d (%s) : une face n'a pas quatre sommets" % (i, mat))
                a, b = lot.boite_hors_tout()
                if b[2] > zp + 1e-6:
                    fautes.append(ou + "dépasse du plafond")
                if cle != "plan" and a[2] < q["z0"] - 0.0011:
                    fautes.append(ou + "descend à %.3f" % a[2])
                if lieu == "mur" and b[1] > 1e-6:
                    fautes.append(ou + "entre dans le mur")
                if lieu == "mur" and a[1] < -0.60:
                    fautes.append(ou + "déborde du plan de travail")
                attendu = q["b"] - q["a"] if cle in ("coffre", "tablette") else q["L"]
                if cle != "plan" and abs(b[0] - a[0] - attendu) > 0.005:
                    fautes.append(ou + "largeur %.3f au lieu de %.3f" % (b[0] - a[0], attendu))
                if lot.faces() > 4000:
                    fautes.append(ou + "%d faces" % lot.faces())
print("\n".join(fautes[:20]))
print("%d hottes essayées, %d faute(s)" % (essais, len(fautes)))
sys.exit(1 if fautes else 0)
