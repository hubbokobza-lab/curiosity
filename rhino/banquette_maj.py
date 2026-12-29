#! python 3
# -*- coding: utf-8 -*-
"""Régénère les banquettes dont la courbe a été modifiée (commande à lancer après avoir retouché
une courbe : _-RunPythonScript "…/rhino/banquette_maj.py"). Si le texte du document
Curiosity/banquettes_maj contient des identifiants de courbes (séparés par « ; »), seules les
banquettes liées à ces courbes sont refaites : c'est l'entrée prévue pour le mécanisme commun de
mise à jour (Historique ou lien tenu par Curiosity, branche escaliers)."""
from __future__ import division, print_function, absolute_import
import sys, os, importlib
_reload = getattr(importlib, "reload", None) or reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
d = os.path.dirname(os.path.abspath(__file__))
if d not in sys.path:
    sys.path.insert(0, d)
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import scriptcontext as sc
import gdl_core
_reload(gdl_core)
import gdl_modulation
_reload(gdl_modulation)
import banquette_plan
_reload(banquette_plan)
import gdl_banquette
_reload(gdl_banquette)

doc = sc.doc
SECTION = "Curiosity"
ids = [i for i in (doc.Strings.GetValue(SECTION, "banquettes_maj") or "").split(";") if i]
doc.Strings.SetString(SECTION, "banquettes_maj", "")
n = gdl_banquette.recalculer(doc, ids or None)
print("Curiosity : %d banquette(s) régénérée(s)." % n)
doc.Views.Redraw()
