# -*- coding: utf-8 -*-
"""Document de travail des scripts lancés par le plugin.

Sur Mac, Rhino garde plusieurs documents ouverts. scriptcontext.doc peut alors rester sur un autre
document que celui où l'utilisateur travaille : la désignation (rs.GetObject) se fait dans le document
actif, mais la recherche de l'objet (sc.doc.Objects.FindId, rs.coercecurve…) et la pose se font
ailleurs. Chaque script lancé par une commande du plugin appelle donc, avant tout le reste :

    import gdl_document
    gdl_document.actif()

Compatible Rhino 7 (IronPython 2.7), 8 et 9 (IronPython et Python 3)."""
from __future__ import division, print_function, absolute_import


def actif():
    """Met scriptcontext.doc sur le document actif et le rend (None s'il n'y en a pas)."""
    import Rhino
    import scriptcontext as sc
    doc = Rhino.RhinoDoc.ActiveDoc
    if doc is None:
        return sc.doc if isinstance(sc.doc, Rhino.RhinoDoc) else None
    actuel = sc.doc
    try:
        meme = isinstance(actuel, Rhino.RhinoDoc) and actuel.RuntimeSerialNumber == doc.RuntimeSerialNumber
    except Exception:
        meme = False
    if not meme:
        sc.doc = doc
    return doc
