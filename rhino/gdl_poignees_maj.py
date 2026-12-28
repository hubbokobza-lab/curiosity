#! python 3
# -*- coding: utf-8 -*-
"""Lancé par le plugin à la fin d'un glissement de poignée : met à jour l'objet."""
from __future__ import division, print_function, absolute_import
import sys, os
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
import gdl_poignees
gdl_poignees.appliquer()
