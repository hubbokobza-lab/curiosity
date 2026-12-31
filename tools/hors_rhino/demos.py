# -*- coding: utf-8 -*-
"""Pose un outil sur chaque étape d'une courbe qu'on déforme, hors de Rhino, et rend les maillages (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/demos.py <dossier du code> <demande.json> <sortie.json>

Lancé par tools/demos_palette.py. Demande : {"outil", "reglages", "etapes": [[points de passage de la courbe, en mètres]]}.
Sortie : {"blocs": {clé: {"S": sommets, "F": faces}}, "etapes": [{"courbe": points, "pieces": [[clé, matrice 3 x 4]]}]}, en mètres.

La pose est celle du produit (curiosity.poser). Deux remplacements, hors de Rhino : le balayage de la main courante et de la
lisse (banc.balayer, même section, coupée d'onglet d'un point au suivant) et la courbe, relue en 300 segments (ouvertes.suivi_droit)."""
from __future__ import division, print_function
import io
import json
import os
import sys

DEMANDE, SORTIE = sys.argv[2:4]


def _ouvertes():
    """tools/hors_rhino/ouvertes.py sans sa boucle sur les cas : courbes et doublures."""
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ouvertes.py")
    with io.open(chemin, encoding="utf-8") as f:
        t = f.read()
    ns = {"__name__": "ouvertes", "__file__": chemin}
    exec(compile(t[:t.rindex("\nmain()")].encode("utf-8"), chemin, "exec"), ns)
    return ns


O = _ouvertes()
B, rg, sc, K = O["B"], O["rg"], O["sc"], O["K"]
blocs = {}


def matrice(x):
    return [round(x[i, j] / (K if j == 3 else 1.0), 6) for i in range(3) for j in range(4)]


def maillage(g):
    """Géométrie -> {"S", "F"} en mètres, ou None."""
    if isinstance(g, (rg.Extrusion, rg.Surface)):
        g = g.ToBrep()
    if isinstance(g, rg.Brep):
        m = rg.Mesh()
        for p in rg.Mesh.CreateFromBrep(g, rg.MeshingParameters.Default) or []:
            m.Append(p)
        g = m
    if not isinstance(g, rg.Mesh):
        return None
    return {"S": [[round(v.X / K, 5), round(v.Y / K, 5), round(v.Z / K, 5)] for v in g.Vertices],
            "F": [[f.A, f.B, f.C] + ([f.D] if f.IsQuad else []) for f in g.Faces]}


def pieces(geo, xf, out):
    """Pièces d'un objet posé, blocs ouverts : un maillage par définition, sa place par occurrence."""
    d = sc.doc.InstanceDefinitions.FindId(geo.ParentIdefId)
    x = rg.Transform.Multiply(xf, geo.Xform)
    for i, o in enumerate(d.GetObjects()):
        if isinstance(o.Geometry, rg.InstanceReferenceGeometry):
            pieces(o.Geometry, x, out)
            continue
        cle = "%s/%d" % (d.Id, i)
        if cle not in blocs:
            blocs[cle] = maillage(o.Geometry)
        if blocs[cle]:
            out.append([cle, matrice(x)])


def main():
    with io.open(DEMANDE, encoding="utf-8") as f:
        dem = json.loads(f.read())
    B["SOUDER"] = False
    B["preparer"]()
    O["suivi_droit"]()
    reglages = dict((str(k), v) for k, v in dem["reglages"].items())
    etapes = []
    for P in dem["etapes"]:
        c = O["courbe"]({"type": "spline", "points": P})
        ids = B["curiosity"].poser(dem["outil"], sc.doc.Objects.AddCurve(c), **reglages)
        r = {"courbe": [[round(v / K, 5) for v in (p.X, p.Y, p.Z)] for p in O["echantillon"](c, 160)], "pieces": []}
        for i in ids:
            pieces(sc.doc.Objects.FindId(i).Geometry, rg.Transform.Identity, r["pieces"])
        etapes.append(r)
    with io.open(SORTIE, "w", encoding="utf-8") as f:
        f.write(json.dumps({"blocs": blocs, "etapes": etapes}, ensure_ascii=False) + u"")


main()
