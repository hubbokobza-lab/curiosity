#! python 3
# -*- coding: utf-8 -*-
"""Lance le suivi des fenêtres (gdl_menuiserie.Veille) dans un fichier rouvert où aucun outil n'a encore servi.
Appelé par le plugin (plugin/Fenetres.cs) au premier mouvement d'une fenêtre ou d'un mur percé, une fois par session.
CURIOSITY_FENETRE : « numéro du document;numéro du pas d'annulation » de ce mouvement."""
from __future__ import print_function
import os, sys
d = os.path.dirname(os.path.abspath(__file__))
_racine = os.path.dirname(d)
for _p in (d, _racine):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)   # la racine d'abord : le paquet gdl/ passe avant rhino/gdl.py
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import System
import Rhino
import scriptcontext as sc
import gdl_menuiserie

if sc.sticky.get(gdl_menuiserie.VEILLE) is None:
    _n, _pas = (System.Environment.GetEnvironmentVariable("CURIOSITY_FENETRE") or "0;0").split(";")
    _doc = Rhino.RhinoDoc.FromRuntimeSerialNumber(int(_n)) if int(_n) else None
    gdl_menuiserie.signaler(_doc or sc.doc, int(_pas) or None)
