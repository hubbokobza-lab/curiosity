# -*- coding: utf-8 -*-
"""Ce que l'aperçu dessine vraiment pour des fenêtres données : gdl_menuiserie.apercu, puis le découpage en traits de gdl_apercu.

    python3 -B tools/hors_rhino.py tools/hors_rhino/fenetre.py <dossier du code> <réglages.json> <sortie.json>

Lancé par tools/test_apercu_fenetre.py."""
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
