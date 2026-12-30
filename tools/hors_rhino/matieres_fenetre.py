# -*- coding: utf-8 -*-
"""Couleur, matériau et calque de chaque pièce d'une fenêtre, par le vrai gdl_menuiserie.

    python3 -B tools/hors_rhino.py tools/hors_rhino/matieres_fenetre.py <dossier du code> <réglages.json> <sortie.json>

Lancé par tools/test_matieres_fenetre.py."""
from __future__ import division, print_function
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto

RACINE, ENTREES, SORTIE = sys.argv[1:4]
sys.path[:0] = [RACINE, os.path.join(RACINE, "rhino")]
import Rhino
import scriptcontext as sc
sc.doc = Rhino.RhinoDoc.CreateHeadless(None)
import gdl_menuiserie as F
import gdl_menuiserie_plan as M

with io.open(ENTREES, encoding="utf-8") as f:
    entrees = json.loads(f.read())
out = []
for reg in entrees:
    pieces = []
    for q in F.calcul(M.normaliser(reg))[0]:
        a = F.habiller(sc.doc, Rhino.DocObjects.ObjectAttributes(), q[1])
        m = sc.doc.Materials[a.MaterialIndex] if a.MaterialIndex >= 0 else None
        pieces.append([[int(c) for c in q[1]], u"%s" % (m.Name if m else ""), float(str(m.PhysicallyBased.Opacity)) if m else 1.0,
                       u"%s" % sc.doc.Layers[a.LayerIndex].Name, bool(getattr(q[0], "IsSolid", False))])
    out.append(pieces)
texte = u"" + json.dumps(out, ensure_ascii=False)
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(texte)
