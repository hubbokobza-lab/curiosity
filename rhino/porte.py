#! python 3
# -*- coding: utf-8 -*-
"""
Commande « CuriosityPorte » (bouton Porte) :
  - une porte est sélectionnée -> rouvre ses réglages, la refait et reperce le mur ;
  - une courbe fermée est sélectionnée -> la porte de cette forme, dans le mur où elle est posée ;
  - sinon -> ses réglages, puis un clic au pied du mur pour chaque porte.
Sans le plugin à jour :  _-RunPythonScript "<projet>/rhino/porte.py"
"""
from __future__ import division, print_function, absolute_import
import sys, os
d = os.path.dirname(os.path.abspath(__file__))
_racine = os.path.dirname(d)
for _p in (d, _racine):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)   # la racine d'abord : le paquet gdl/ passe avant rhino/gdl.py
for _n in list(sys.modules):  # code relu à chaque lancement, comme gdl.py
    if _n == "gdl" or _n.startswith("gdl.") or _n.startswith(("gdl_", "fenetre_", "porte_")):
        del sys.modules[_n]
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import rhinoscriptsyntax as rs
import gdl_porte

_sel = rs.SelectedObjects() or []
_portes = [o for o in _sel if gdl_porte.est_porte(rs.coercerhinoobject(o))]
if _portes:
    gdl_porte.modifier(_portes[0])
else:
    gdl_porte.commande(_sel)
