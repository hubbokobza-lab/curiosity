#! python 3
# -*- coding: utf-8 -*-
"""
Commande « CuriosityFenetre » (bouton Fenêtre) :
  - une fenêtre est sélectionnée -> rouvre ses réglages, la refait et reperce le mur ;
  - une courbe fermée est sélectionnée, ou désignée -> la fenêtre de cette forme, dans le mur où elle est posée ;
  - Entrée, sans courbe -> une forme prête, ses réglages, puis un clic sur le mur.
Sans le plugin à jour :  _-RunPythonScript "<projet>/rhino/fenetre.py"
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
import gdl_menuiserie
import gdl_fenetre_courbe

_sel = rs.SelectedObjects() or []
_fen = [o for o in _sel if gdl_menuiserie.est_fenetre(rs.coercerhinoobject(o)) or gdl_fenetre_courbe.est_fenetre(rs.coercerhinoobject(o))]
if _fen and gdl_menuiserie.est_fenetre(rs.coercerhinoobject(_fen[0])):
    gdl_menuiserie.modifier(_fen[0])      # fenêtre posée avant la 0.5.3 : elle garde son moteur
elif _fen:
    gdl_fenetre_courbe.modifier(_fen[0])
else:
    gdl_fenetre_courbe.commande(_sel)
