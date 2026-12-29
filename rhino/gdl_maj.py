#! python 3
# -*- coding: utf-8 -*-
"""Commande « GDLMiseAJour » : vérifie tout de suite la dernière version des objets sur GitHub."""
from __future__ import print_function
import os, sys
d = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.expanduser("~/Desktop/GDL-Rhino/rhino")
# Le plugin peut lire le code d'un autre dossier (CuriosityDev : main, recette, une branche) : on met ce
# dossier en tête et on oublie les modules Curiosity déjà chargés depuis un autre dossier.
_racine = os.path.dirname(d)
for _p in (d, _racine):
    while _p in sys.path:
        sys.path.remove(_p)
sys.path.insert(0, d)
sys.path.insert(0, _racine)  # la racine d'abord : le paquet gdl/ passe avant rhino/gdl.py
_noms = set(f[:-3] for f in os.listdir(d) if f.endswith(".py")) | set(["gdl"])
for _n, _m in list(sys.modules.items()):
    _f = getattr(_m, "__file__", None)
    if _f and _n.split(".")[0] in _noms and not os.path.abspath(_f).startswith(_racine + os.sep):
        del sys.modules[_n]
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import gdl_lib
gdl_lib.mettre_a_jour()
