# -*- coding: utf-8 -*-
"""Ce que l'aperçu dessine vraiment pour des fenêtres données : gdl_menuiserie.apercu, puis le découpage en traits de gdl_apercu.

    python3 -B tools/hors_rhino.py tools/hors_rhino/fenetre.py <dossier du code> <réglages.json> <sortie.json>

Lancé par tools/test_apercu_fenetre.py."""
from __future__ import division, print_function
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto
import Rhino

CODE, ENTREES, SORTIE = sys.argv[1:4]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = Rhino.RhinoDoc.CreateHeadless(None)
import gdl_apercu
import gdl_menuiserie

with io.open(ENTREES, encoding="utf-8") as f:
    cas = json.loads(f.read())
out = []
for vals in cas:
    traits = []
    for geo, couleur, _genre in gdl_menuiserie.apercu(vals):
        for _m, lignes, _c in gdl_apercu._pieces(geo, couleur):
            traits += [[list(couleur), l.FromX, l.FromZ, l.ToX, l.ToZ] for l in lignes]
    out.append(traits)
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"" + json.dumps(out))
