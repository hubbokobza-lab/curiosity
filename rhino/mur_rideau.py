#! python 3
# -*- coding: utf-8 -*-
"""
Commande « CuriosityMurRideau » :
  - une pièce d'un mur-rideau est sélectionnée -> rouvre ses options et le reconstruit ;
  - sinon -> demande une surface (ou une face de polysurface), puis la trame et les
    composants, et construit le mur-rideau.
"""
from __future__ import division, print_function, absolute_import
import sys, os, importlib
_reload = getattr(importlib, "reload", None) or reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
d = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.expanduser("~/Desktop/GDL-Rhino/rhino")
if d not in sys.path:
    sys.path.insert(0, d)
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import gdl_core
_reload(gdl_core)
import gdl_scene
_reload(gdl_scene)
import gdl_lib
_reload(gdl_lib)
import gdl_mur_rideau
_reload(gdl_mur_rideau)

gdl_mur_rideau.commande()
