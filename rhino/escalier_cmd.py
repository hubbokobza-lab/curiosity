#! python 3
# -*- coding: utf-8 -*-
"""Appelé par la commande C# CuriosityEscalier : pose un escalier sur la ligne de foulée choisie.
Entrée : texte du document Curiosity/escalier_courbe (id de la courbe).
Sortie : Curiosity/escalier_objet (id de l'escalier posé, que le plugin rattache à l'Historique)."""
from __future__ import division, print_function, absolute_import
import sys, os, importlib
_reload = getattr(importlib, "reload", None) or reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
d = os.path.dirname(os.path.abspath(__file__))
if d not in sys.path:
    sys.path.insert(0, d)
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import System
import scriptcontext as sc
import gdl_core
_reload(gdl_core)
import escalier_plan
_reload(escalier_plan)
import escalier_tremie
_reload(escalier_tremie)
import escalier
_reload(escalier)

doc = sc.doc
doc.Strings.SetString(escalier.SECTION, "escalier_objet", "")
cid = doc.Strings.GetValue(escalier.SECTION, "escalier_courbe")
if cid:
    oid = escalier.poser_sur_courbe(doc, System.Guid(cid))
    if oid:
        doc.Strings.SetString(escalier.SECTION, "escalier_objet", str(oid))
