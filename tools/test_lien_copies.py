#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Copies d'objets liés à leur courbe (rhino/gdl_lien.separer_copies) : l'original suit la courbe d'origine, la copie faite avec sa courbe suit la
sienne, la copie seule ne bouge plus ; objet déplacé seul, copie tournée, objets posés avant la 0.5.4, courbe notée par un ancien outil.

    python3 -B tools/test_lien_copies.py [outil…]        (1 min ; Mac avec Rhino 9, sans l'ouvrir)

La fenêtre a son essai (test_fenetre_annuler.py). Ce qui est imité : voir tools/hors_rhino/lien_annuler.py. Rend 2 si RhinoCommon n'est pas là."""
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino

OUTILS = ["escalier", "garde-corps", "cuisine", "ilot", "tapis", "coussin", "rideau", "banquette", "tour"]
if hors_rhino.manque():
    print("NON VÉRIFIÉ : " + hors_rhino.manque())
    sys.exit(2)
hors_rhino.construire()
L = [(t, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "lien_copies.py"), os.path.dirname(ICI), t],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)) for t in sys.argv[1:] or OUTILS]
rates = 0
for t, p in L:
    s = p.communicate()[0].decode("utf-8", "replace")
    bilan = [l for l in s.splitlines() if l.startswith("ECHEC") or " essais, " in l]
    print("\n".join(bilan) if any(" essais, " in l for l in bilan) else "NON %s : l'essai s'est arrêté\n%s" % (t, s[-1500:]))
    rates += p.returncode != 0
sys.exit(1 if rates else 0)
