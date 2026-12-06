#! python 3
# -*- coding: utf-8 -*-
"""Appelé par le plugin quand l'Historique de Rhino rejoue un escalier (ligne de foulée modifiée).
Entrée : texte du document Curiosity/escaliers_maj (ids des courbes, séparés par « ; »)."""
from __future__ import division, print_function, absolute_import
import sys, os, importlib
_reload = getattr(importlib, "reload", None) or reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
d = os.path.dirname(os.path.abspath(__file__))
if d not in sys.path:
    sys.path.insert(0, d)
import scriptcontext as sc
import gdl_core
_reload(gdl_core)
import escalier_plan
_reload(escalier_plan)
import escalier
_reload(escalier)

doc = sc.doc
ids = [i for i in (doc.Strings.GetValue(escalier.SECTION, "escaliers_maj") or "").split(";") if i]
doc.Strings.SetString(escalier.SECTION, "escaliers_maj", "")
if ids:
    escalier.recalculer(doc, ids)
    doc.Views.Redraw()
