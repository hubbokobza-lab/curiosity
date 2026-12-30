# -*- coding: utf-8 -*-
"""Construit les meubles de cuisine dessinés en code avec le vrai RhinoCommon et IronPython : Rhino accepte-t-il chaque
maillage, est-il fermé, tout en quadrilatères, et l'image du bois s'y pose-t-elle ? Lancé par tools/test_cuisine_facades.py.

    python3 -B tools/hors_rhino.py tools/hors_rhino/cuisine.py <dossier du code> <sortie.json>"""
from __future__ import division, print_function, unicode_literals
import io
import json
import os
import sys
import types

import System
_F, _D = System.IO.File, System.IO.Directory          # os.stat manque à IronPython hors de Rhino (voir banc.py)
os.path.isfile = lambda p: _F.Exists(p)
os.path.isdir = lambda p: _D.Exists(p)
os.path.exists = lambda p: _F.Exists(p) or _D.Exists(p)
CODE, SORTIE = sys.argv[1:3]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]

import Rhino.Geometry as rg
import cuisine_facades as CF
import gdl_matieres


def maillage(S, F):
    """Le même que gdl_cuisine._maillage (ce module-là demande les fenêtres de Rhino)."""
    m = rg.Mesh()
    for p in S:
        m.Vertices.Add(p[0], p[1], p[2])
    for f in F:
        m.Faces.AddFace(*f)
    m.Normals.ComputeNormals()
    m.Unweld(0.4, True)
    m.Compact()
    return m


out = {"morceaux": 0, "faces": 0, "fautes": [], "images": 0}
for fa, _l in CF.FACADES:
    for pr in CF.COMPATIBLE[fa]:
        r = CF.reglages({"facades": fa, "prise": pr, "teinte_prises": "laiton", "teinte_facades": "noyer"})
        coul = CF.couleurs({"teinte_prises": "laiton", "teinte_facades": "noyer"})
        for nom, lot in (("bas", CF.module_bas(0.6, r, "tiroir_porte")), ("haut", CF.module_haut(0.9, r)),
                         ("colonne", CF.module_colonne(0.6, r, True)), ("coin", CF.coin_bas(r))):
            for S, F, mat, piece in lot.par_matiere():
                m = maillage(S, F)
                m2 = gdl_matieres.plaquer_tout([(m, coul.get(mat, CF.CAISSON), piece)])[0][0]
                out["morceaux"] += 1
                out["faces"] += m2.Faces.Count
                pb = []
                if not m2.IsValid:
                    pb.append("non valide")
                if not m.IsClosed:
                    pb.append("ouvert")
                if m2.Faces.QuadCount != m2.Faces.Count or m2.Faces.Count != len(F):
                    pb.append("%d faces dont %d quadrilatères pour %d dessinées" % (m2.Faces.Count, m2.Faces.QuadCount, len(F)))
                if mat == "facade":
                    if m2.TextureCoordinates.Count != m2.Vertices.Count:
                        pb.append("image du bois non posée")
                    else:
                        out["images"] += 1
                if pb:
                    out["fautes"].append("%s, %s, %s, %s : %s" % (fa, pr, nom, piece, " ; ".join(pb)))
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(json.dumps(out, ensure_ascii=False))
print("cuisine : %d morceaux, %d faces, %d faute(s)" % (out["morceaux"], out["faces"], len(out["fautes"])))
