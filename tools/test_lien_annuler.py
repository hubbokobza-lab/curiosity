#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Objets liés à leur courbe (rhino/gdl_lien.py) : un seul Ctrl+Z rend la courbe et l'objet, un seul Ctrl+Maj+Z les refait, et rien n'est recalculé
pendant ce temps. Courbe tirée, courbe et objet déplacés ensemble, retour jusqu'avant la pose, deux objets sur une courbe, forme refusée, Échap,
courbe effacée ; copies, pour la végétation, la disposition et le parterre. « coussin-deplace » : la place d'un coussin déplacé avec ou
sans sa forme (coussin_deplacement.py).

    python3 -B tools/test_lien_annuler.py [outil…]        (2 min ; Mac avec Rhino 9, sans l'ouvrir)

La fenêtre a son essai (test_fenetre_annuler.py). C'est la vraie annulation de Rhino, mais ni le clavier ni le Gumball : voir
tools/hors_rhino/lien_annuler.py pour ce qui est imité. Rend 2 si RhinoCommon n'est pas là."""
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino

OUTILS = ["escalier", "garde-corps", "cuisine", "ilot", "tapis", "coussin", "rideau", "banquette", "mur-rideau", "boiseries", "coussin-deplace", "vegetation", "emprise", "parterre", "tour"]
if hors_rhino.manque():
    print("NON VÉRIFIÉ : " + hors_rhino.manque())
    sys.exit(2)
hors_rhino.construire()
L = [(t, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "lien_annuler.py"), os.path.dirname(ICI), t],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)) for t in sys.argv[1:] or OUTILS]
rates = 0
for t, p in L:
    s = p.communicate()[0].decode("utf-8", "replace")
    bilan = [l for l in s.splitlines() if l.startswith("ECHEC") or " essais, " in l]
    print("\n".join(bilan) if any(" essais, " in l for l in bilan) else "NON %s : l'essai s'est arrêté\n%s" % (t, s[-1500:]))
    rates += p.returncode != 0
sys.exit(1 if rates else 0)
