#! python 3
# -*- coding: utf-8 -*-
"""Commande « GDLMiseAJour » : vérifie tout de suite la dernière version des objets sur GitHub."""
from __future__ import print_function
import os, sys
d = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.expanduser("~/Desktop/GDL-Rhino/rhino")
if d not in sys.path:
    sys.path.insert(0, d)
import gdl_lib
gdl_lib.mettre_a_jour()
