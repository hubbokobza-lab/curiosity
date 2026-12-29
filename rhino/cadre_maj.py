#! python 3
# -*- coding: utf-8 -*-
"""Régénère les cadres dont le rectangle a été modifié (taille ou position).
À lancer par _-RunPythonScript ; la commande Curiosity, cadre sélectionné, fait de même pour ce cadre."""
from __future__ import division, print_function, absolute_import
import sys, os
d = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.expanduser("~/Desktop/GDL-Rhino/rhino")
for _p in (d, os.path.dirname(d)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import gdl_cadre

n = gdl_cadre.mettre_a_jour()
print("Curiosity : %d cadre(s) remis sur leur rectangle." % n)
