# -*- coding: utf-8 -*-
"""Plan de travail de cuisine à bouts en biais (coupe d'onglet d'une retombée) : à part de gdl_cuisine pour être
essayé avec RhinoCommon hors de Rhino (tools/hors_rhino/cuisine.py)."""
from __future__ import division, print_function, absolute_import
import Rhino.Geometry as rg


def dalle_biaise(haut, bas, trous, z0, h):
    """Dalle dont les bouts sont en biais (coupe d'onglet d'une retombée) : dessus, dessous et chants assemblés en
    un solide."""
    tol = 1e-5
    z1 = z0 + h
    faces = []
    percements = []
    for t in trous:
        ok, pl = t.TryGetPolyline()
        if ok:
            percements.append([(p.X, p.Y) for p in pl][:-1])
    for contour, z in ((haut, z1), (bas, z0)):
        boucles = [rg.PolylineCurve([rg.Point3d(x, y, z) for x, y in b + [b[0]]]) for b in [list(contour)] + percements]
        faces.extend(rg.Brep.CreatePlanarBreps(boucles, tol) or [])
    for dessus, dessous in [(list(haut), list(bas))] + [(t, t) for t in percements]:
        n = len(dessus)
        for i in range(n):
            j = (i + 1) % n
            faces.append(rg.Brep.CreateFromCornerPoints(
                rg.Point3d(dessus[i][0], dessus[i][1], z1), rg.Point3d(dessus[j][0], dessus[j][1], z1),
                rg.Point3d(dessous[j][0], dessous[j][1], z0), rg.Point3d(dessous[i][0], dessous[i][1], z0), tol))
    return list(rg.Brep.JoinBreps([f for f in faces if f is not None], tol * 10) or [])
