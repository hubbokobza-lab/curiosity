# -*- coding: utf-8 -*-
"""Essai hors Rhino de rhino/gdl_document.py et de sa présence en tête des scripts lancés par le plugin.
    python3 tools/test_document.py"""
from __future__ import print_function
import io, os, re, sys, types

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RACINE, "rhino"))


class Doc(object):
    def __init__(self, n):
        self.RuntimeSerialNumber = n


class _RD(object):
    ActiveDoc = None


Rhino = types.ModuleType("Rhino")
Rhino.RhinoDoc = type("RhinoDoc", (Doc,), {"ActiveDoc": None})
sc = types.ModuleType("scriptcontext")
sc.doc = None
sys.modules["Rhino"], sys.modules["scriptcontext"] = Rhino, sc
import gdl_document

a, b = Rhino.RhinoDoc(1), Rhino.RhinoDoc(2)
echecs = []


def verifier(nom, cond):
    if not cond:
        echecs.append(nom)


Rhino.RhinoDoc.ActiveDoc = b
sc.doc = a                                   # resté sur un autre document ouvert
verifier("autre document", gdl_document.actif() is b and sc.doc is b)
sc.doc = object()                            # autre chose qu'un document (Grasshopper…)
verifier("pas un document", gdl_document.actif() is b and sc.doc is b)
meme = Rhino.RhinoDoc(2)
sc.doc = meme                                # déjà le bon : on n'y touche pas
verifier("déjà le bon", gdl_document.actif() is b and sc.doc is meme)
Rhino.RhinoDoc.ActiveDoc = None
sc.doc = a
verifier("aucun document actif", gdl_document.actif() is a and sc.doc is a)

# chaque script lancé par une commande du plugin appelle gdl_document.actif() avant ses autres modules
cs = io.open(os.path.join(RACINE, "plugin", "Curiosity.cs"), encoding="utf-8").read()
scripts = sorted(set(re.findall(r'RunPython\("([\w.]+\.py)"', cs)) | set(["cadre_maj.py", "banquette_maj.py"]))
for f in scripts:
    s = io.open(os.path.join(RACINE, "rhino", f), encoding="utf-8").read()
    i = s.find("gdl_document.actif()")
    m = re.search(r"^import (gdl_(?!document)\w+|rhinoscriptsyntax|scriptcontext)", s, re.M)
    verifier("%s : gdl_document.actif() absent ou trop tard" % f, i >= 0 and (m is None or i < m.start()))

if echecs:
    print("ÉCHEC : " + " ; ".join(echecs))
    sys.exit(1)
print("Document actif : 4 cas, %d scripts du plugin OK" % len(scripts))
