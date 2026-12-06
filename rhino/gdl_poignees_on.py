#! python 3
# -*- coding: utf-8 -*-
"""Lancé par la commande CuriosityPoignees : calcule les poignées des objets sélectionnés."""
from __future__ import division, print_function, absolute_import
import sys, os, importlib
_reload = getattr(importlib, "reload", None) or reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
d = os.path.dirname(os.path.abspath(__file__))
for _p in (d, os.path.dirname(d)):  # racine puis rhino/ en tête, avant une autre version installée
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

# modules déjà chargés depuis un autre dossier (autre version de Curiosity) : on les oublie
for _n in list(sys.modules):
    _f = getattr(sys.modules[_n], "__file__", None) or ""
    if (_n.startswith("gdl_") or _n == "gdl" or _n.startswith("gdl.")) and _f and \
            not os.path.abspath(_f).startswith(os.path.dirname(d)):
        del sys.modules[_n]
import gdl_core
_reload(gdl_core)
import gdl_lib
_reload(gdl_lib)
import gdl_poignees
_reload(gdl_poignees)
gdl_poignees.preparer()
