# -*- coding: utf-8 -*-
"""Volumes que l'outil Fenêtre retire d'un mur, faits par gdl_mur et relevés face par face.

    python3 -B tools/hors_rhino.py tools/hors_rhino/baie.py <dossier du code> <entrées.json> <sortie.json>

Lancé par tools/test_baie.py."""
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
import math
import Rhino.Geometry as rg
import gdl_mur


def releve(b):
    """Une ligne par face : plane, cylindrique ou autre, et le plus grand écart entre la normale de rendu et celle de la surface."""
    out, maillages = [], rg.Mesh.CreateFromBrep(b, rg.MeshingParameters.Default)      # un maillage par face, dans l'ordre
    for k, f in enumerate(b.Faces):
        genre = "plane" if f.IsPlanar(1e-5) else "cylindre" if f.IsCylinder(1e-5) else "autre"
        pire = 0.0
        for m in list(maillages or [])[k:k + 1]:
            m.FaceNormals.ComputeFaceNormals()
            for i in range(m.Faces.Count):
                q, n = m.Faces[i], rg.Vector3d(m.FaceNormals[i])
                pire = max([pire] + [rg.Vector3d.VectorAngle(n, rg.Vector3d(m.Normals[j])) for j in (q.A, q.B, q.C, q.D)])
        out.append([genre, math.degrees(pire)])
    return out


def boite(b):
    b = b.GetBoundingBox(True)
    return [b.Min.X, b.Min.Y, b.Min.Z, b.Max.X, b.Max.Y, b.Max.Z]


with io.open(ENTREES, encoding="utf-8") as f:
    e = json.loads(f.read())
out = {"volumes": []}
for trous, pied in e["volumes"]:
    out["volumes"].append([{"solide": b.IsSolid and b.IsValid, "faces": releve(b), "boite": boite(b)} for b in gdl_mur.volumes_trous(trous, 1.0, pied)])
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"" + json.dumps(out))
