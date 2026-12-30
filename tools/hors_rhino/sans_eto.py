# -*- coding: utf-8 -*-
"""Remplace Eto et Windows Forms par des doublures vides : les modules des outils se chargent avec le vrai RhinoCommon, sans fenêtre.
Répare aussi os.path, que cet IronPython n'a pas en entier. À importer en premier dans un script lancé par tools/hors_rhino.py."""
import os
import sys
import types

import System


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

_F, _D = System.IO.File, System.IO.Directory      # hors de Rhino, os.stat manque à IronPython
os.path.isdir = lambda p: _D.Exists(p)
os.path.isfile = lambda p: _F.Exists(p)
os.path.exists = lambda p: _F.Exists(p) or _D.Exists(p)
