# -*- coding: utf-8 -*-
"""Construit le mobilier d'après plan coté avec le vrai RhinoCommon, passe de quadrilatères comprise, à tous ses réglages : Rhino
accepte-t-il chaque maillage, est-il fermé, et reste-t-il peu de triangles ? Lancé par tools/test_mobilier.py.

    python3 -B tools/hors_rhino.py tools/hors_rhino/mobilier.py <dossier du code> <essais.json> <sortie.json>
    essais : [[clé, {réglage: valeur}], …]"""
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
CODE, ESSAIS, SORTIE = sys.argv[1:4]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]


class _Module(types.ModuleType):
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return type(str(n), (object,), {})


for _n in ("Eto", "Eto.Forms", "Eto.Drawing"):
    sys.modules[_n] = _Module(str(_n))
    sys.modules[_n].__path__ = []

import gdl_mobilier_pieces as mp

with io.open(ESSAIS, encoding="utf-8") as f:
    essais = json.loads(f.read())
out = []
for cle, reg in essais:
    pb, t, q = [], 0, 0
    try:
        for i, (m, _c, _k) in enumerate(mp.construire(cle, reg)):
            ok, dit = m.IsValidWithLog()
            t, q = t + m.Faces.TriangleCount, q + m.Faces.QuadCount
            if not ok:
                pb.append("maillage %d refusé par Rhino : %s" % (i, dit.strip()[:120]))
            elif not m.IsClosed:
                pb.append("maillage %d ouvert" % i)
    except Exception as ex:
        pb.append("ne se construit pas : %s" % ex)
    out.append([cle, reg, pb, t, q])
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write("%s" % json.dumps(out, ensure_ascii=False))
