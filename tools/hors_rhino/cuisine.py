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


def maillage(S, F, UV):
    """Le même que gdl_cuisine._maillage (ce module-là demande les fenêtres de Rhino)."""
    m = rg.Mesh()
    for p in S:
        m.Vertices.Add(p[0], p[1], p[2])
    for f in F:
        m.Faces.AddFace(*f)
    m.Normals.ComputeNormals()
    if UV is None:
        m.Unweld(0.4, True)
        m.Compact()
    else:
        gdl_matieres.coordonner(m, UV)
    return m


out = {"morceaux": 0, "faces": 0, "fautes": [], "images": 0}
for fa, _l in CF.FACADES:
    for pr in CF.COMPATIBLE[fa]:
        r = CF.reglages({"facades": fa, "prise": pr, "teinte_prises": "laiton", "teinte_facades": "noyer"})
        coul = CF.couleurs({"teinte_prises": "laiton", "teinte_facades": "noyer"})
        for nom, lot in (("bas", CF.module_bas(0.6, r, "tiroir_porte")), ("haut", CF.module_haut(0.9, r)),
                         ("colonne", CF.module_colonne(0.6, r, True)), ("coin", CF.coin_bas(r))):
            bois = set(q for q, rgb in coul.items() if gdl_matieres.oriente(rgb))
            for S, F, mat, piece, UV in lot.habille(r, bois, 1.2):
                m = maillage(S, F, UV)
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
# plan de travail à retombées : un seul solide fermé. Sans découpe d'évier : hors de Rhino, RhinoCommon ne perce pas
# une face plane (CreatePlanarBreps rend les deux contours à part), la découpe se vérifie dans Rhino.
import gdl_cuisine_plan as C
from gdl_cuisine_dalle import dalle_biaise
for ilot, arrondis in ((0, 0), (1, 0), (0, 1), (1, 1), (0, 2), (1, 2)):
    pts = [(0.0, 0.0), (2.4, 0.0)]
    r = CF.reglages({"facades": "lisse", "ilot": ilot, "jambage": ("deux", "aucun", "fin")[arrondis],
                      "rayon_plan": 0.2 if arrondis else 0.0}, {"ep": 0.04, "deb": 0.02})
    disp = C.accorder(None, pts, 0.6, 1.0, "evier" if ilot else None)
    haut, bas, rayons = CF.plan_de_travail(C, pts, disp, r)[0][-1]
    breps = dalle_biaise(haut, bas, [], 0.9, 0.04, rayons)
    if len(breps) != 1 or not breps[0].IsValid or not breps[0].IsSolid:
        out["fautes"].append("plan à retombées (îlot %d) : %d solide(s) %s" % (ilot, len(breps), [(b.Faces.Count, b.IsValid, b.IsSolid, sum(1 for e in b.Edges if str(e.Valence) == "Naked")) for b in breps]))
    else:
        out["faces"] += breps[0].Faces.Count
for sortant in ("vif", "pan", "arrondi"):           # plan en bois coupé d'onglet : chaque morceau est un solide fermé
    for y in (-2.6, 2.6):
        pts = [(0.0, 0.0), (3.0, 0.0), (3.0, y)]
        r = CF.reglages({"facades": "lisse", "angles": "transition", "angle_sortant": sortant, "teinte_plan": "noyer", "jambage": "fin"})
        for p in CF.plan_de_travail(C, pts, C.accorder(None, pts, 0.6, r["angle"]), r)[0]:
            for haut, bas, rayons, _t, _b in CF.branches_plan(pts, p):
                breps = dalle_biaise(haut, bas, [], 0.9, 0.04, rayons)
                if len(breps) != 1 or not breps[0].IsValid or not breps[0].IsSolid:
                    out["fautes"].append("plan en bois, angle %s (%g) : %d solide(s)" % (sortant, y, len(breps)))
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(json.dumps(out, ensure_ascii=False))
print("cuisine : %d morceaux, %d faces, %d faute(s)" % (out["morceaux"], out["faces"], len(out["fautes"])))
