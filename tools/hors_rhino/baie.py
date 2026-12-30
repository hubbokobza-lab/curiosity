# -*- coding: utf-8 -*-
"""Volumes que l'outil Fenêtre retire d'un mur, faits par gdl_mur et relevés face par face.

    python3 -B tools/hors_rhino.py tools/hors_rhino/baie.py <dossier du code> <entrées.json> <sortie.json>

Lancé par tools/test_baie.py."""
from __future__ import division, print_function
import io
import json
import os
import sys
import types


class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Doublure

    def __getitem__(cls, k):
        return Doublure

    def __iter__(cls):
        return iter(())

    def __or__(cls, o):
        return Doublure
    __ror__ = __and__ = __add__ = __mul__ = __or__


Doublure = _Meta("Doublure", (object,), {"__init__": lambda s, *a, **k: None, "__getattr__": lambda s, n: Doublure,
                                         "__call__": lambda s, *a, **k: Doublure()})


class _Module(types.ModuleType):
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Doublure


for _n in ("Eto", "Eto.Forms", "Eto.Drawing", "System.Windows", "System.Windows.Forms"):
    _m = _Module(_n)
    _m.__path__ = []
    sys.modules[_n] = _m
    if _n.startswith("Eto."):
        setattr(sys.modules["Eto"], _n.split(".")[1], _m)

import System
import Rhino
_F, _D = System.IO.File, System.IO.Directory      # hors de Rhino, os.stat manque à IronPython
os.path.isdir = lambda p: _D.Exists(p)
os.path.isfile = lambda p: _F.Exists(p)
os.path.exists = lambda p: _F.Exists(p) or _D.Exists(p)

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
