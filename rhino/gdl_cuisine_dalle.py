# -*- coding: utf-8 -*-
"""Plan de travail de cuisine à bouts en biais (coupe d'onglet d'une retombée) ou arrondis : à part de gdl_cuisine pour
être essayé avec RhinoCommon hors de Rhino (tools/hors_rhino/cuisine.py)."""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
import cuisine_facades as CF


def _contour(contour, rayons, z):
    """Courbe fermée d'un contour, ses sommets arrondis par de vrais arcs."""
    n = len(contour)
    P = lambda p: rg.Point3d(p[0], p[1], z)
    entree, sortie, arcs = [], [], []
    for i in range(n):
        c = CF.arrondi_au_sommet(contour[i - 1], contour[i], contour[(i + 1) % n], rayons.get(i, 0.0))
        if c is None:
            entree.append(contour[i])
            sortie.append(contour[i])
            arcs.append(None)
            continue
        p, q, o, R = c
        m = (0.5 * (p[0] + q[0]) - o[0], 0.5 * (p[1] + q[1]) - o[1])
        k = R / math.hypot(m[0], m[1])
        entree.append(p)
        sortie.append(q)
        arcs.append(rg.ArcCurve(rg.Arc(P(p), P((o[0] + m[0] * k, o[1] + m[1] * k)), P(q))))
    out = rg.PolyCurve()
    for i in range(n):
        if arcs[i] is not None:
            out.Append(arcs[i])
        out.Append(rg.LineCurve(P(sortie[i]), P(entree[(i + 1) % n])))
    return out


def dalle_biaise(haut, bas, trous, z0, h, rayons=None):
    """Dalle à sommets arrondis, ou à dessus et dessous différents (onglet). Sans onglet, une extrusion pleine, à vrais
    arcs ; avec un onglet, les faces sont assemblées une à une et un arrondi à l'autre bout est fait de facettes."""
    tol = 1e-5
    z1 = z0 + h
    rayons = rayons or {}
    percements = []
    for t in trous:
        ok, pl = t.TryGetPolyline()
        if ok:
            percements.append([(p.X, p.Y) for p in pl][:-1])
    ligne = lambda b, z: rg.PolylineCurve([rg.Point3d(x, y, z) for x, y in list(b) + [b[0]]])
    if haut == bas:
        out = []
        for b in rg.Brep.CreatePlanarBreps([_contour(haut, rayons, z0)] + [ligne(b, z0) for b in percements], tol) or []:
            ext = b.Faces[0].CreateExtrusion(rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, h)), True)
            if ext is not None:
                out.append(ext)
        return out
    haut, bas = CF.arrondir(haut, rayons), CF.arrondir(bas, rayons)
    faces = []
    for contour, z in ((haut, z1), (bas, z0)):
        faces.extend(rg.Brep.CreatePlanarBreps([ligne(b, z) for b in [contour] + percements], tol) or [])
    for dessus, dessous in [(haut, bas)] + [(b, b) for b in percements]:
        n = len(dessus)
        for i in range(n):
            j = (i + 1) % n
            faces.append(rg.Brep.CreateFromCornerPoints(
                rg.Point3d(dessus[i][0], dessus[i][1], z1), rg.Point3d(dessus[j][0], dessus[j][1], z1),
                rg.Point3d(dessous[j][0], dessous[j][1], z0), rg.Point3d(dessous[i][0], dessous[i][1], z0), tol))
    return list(rg.Brep.JoinBreps([f for f in faces if f is not None], tol * 10) or [])
