# -*- coding: utf-8 -*-
"""Maillage de rendu propre à une pièce : garde-corps et mur-rideau."""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
import gdl_core as core

_dit = []


def maillage_leger(doc, attr, rgb=None):
    """Maillage de rendu propre à la pièce. Les réglages du document limitent l'allongement des mailles : ils découpent en
    dizaines de morceaux une barre pourtant droite. Ici, une face plane reste une face, et un arrondi est suivi à 1 mm."""
    try:
        k = core.unit_factor(doc)
        p = rg.MeshingParameters()
        p.SimplePlanes = True
        p.JaggedSeams = False
        p.GridAspectRatio = 0.0                    # 0 : pas de limite
        p.GridAngle = p.RefineAngle = math.radians(15.0)
        p.RefineGrid = True
        p.Tolerance = 1e-3 * k
        p.MinimumEdgeLength = 5e-4 * k
        attr.CustomMeshingParameters = p           # Rhino 7.6 et suivants
        if hasattr(attr, "EnableCustomMeshingParameters"):   # Rhino 9
            attr.EnableCustomMeshingParameters = True
    except Exception as ex:
        if not _dit:
            _dit.append(1)
            print("Curiosity : maillage de rendu du document gardé (%s)" % ex)
