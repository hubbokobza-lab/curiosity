# -*- coding: utf-8 -*-
"""Maillage de rendu des solides posés par Curiosity.

    finir(doc, geoms, attrs)          à appeler juste avant de donner des pièces au document (bloc ou objet) : chaque solide
                                      reçoit un maillage de rendu en quadrilatères. Seul endroit où cela se fait.
    maillage_leger(doc, attr, rgb)    réglages de maillage de la pièce : ceux que Rhino reprend s'il doit remailler

Rhino garde le maillage qu'on lui donne (affichage, rendu, bloc, déplacement, copie, fichier) tant qu'on ne lui demande pas de
remailler ; il refait alors le sien, avec les réglages de la pièce. gdl_quads.VERSION entre dans le nom des blocs : un objet
déjà posé garde son maillage jusqu'à ce qu'on le modifie, une nouvelle pose ne reprend pas l'ancien bloc."""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
import gdl_core as core
import natif
import gdl_quads

_dit = []
PLI = math.radians(1.0)
REPETE = 20       # faces : à partir de là, chercher si le même solide a déjà été maillé coûte moins que de le refaire
LOIN = 50         # m : au-delà, mailler près de l'origine
_FAITS = {}       # (unité, faces, arêtes, sommets) -> [(points, maillages)] des derniers solides maillés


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


def finir(doc, geoms, attrs):
    """Donne à chaque solide de geoms son maillage de rendu en quadrilatères ; rend (geoms, attrs)."""
    def rater(ex):                       # la pièce garde le maillage que Rhino lui fera
        if len(_dit) < 2:
            _dit.extend((1, 1))
            print("Curiosity : maillage en quadrilatères non fait (%s)" % ex)
    suites = {}                          # solides du même genre : l'un après l'autre, le second peut être la copie du premier
    for i, (g, a) in enumerate(zip(geoms, attrs)):
        if isinstance(g, rg.Brep):
            try:
                if a.CustomMeshingParameters is None:
                    maillage_leger(doc, a)
                suites.setdefault(_genre(g, i), []).append((g, a))
            except Exception as ex:
                rater(ex)

    def suite(L):
        for g, a in L:
            try:
                _mailler(doc, g, a)
            except Exception as ex:
                rater(ex)
    natif.chacun(suite, sorted(suites.values(), key=lambda L: -sum(g.Faces.Count for g, _a in L)))
    import gdl_matieres
    try:
        gdl_matieres.poser_images(doc, geoms, attrs, core.unit_factor(doc))     # images choisies par l'utilisateur, pour tous les outils
    except Exception as ex:
        print(u"Curiosity : image non posée (%s)" % ex)
    return geoms, attrs


def _genre(b, i):
    """Clé des solides qui peuvent être copies l'un de l'autre : même taille à 0,1 % près, mêmes nombres. Les petits se maillent chacun pour soi."""
    if b.Faces.Count < REPETE:
        return i
    d = b.GetBoundingBox(False).Diagonal
    return (b.Faces.Count, b.Edges.Count, b.Vertices.Count) + tuple(round(q, 6) for q in (d.X, d.Y, d.Z))


def _points(b):
    """Sommets et milieux d'arêtes : deux solides faits de la même façon, à une translation près, ont les mêmes écarts."""
    return [v.Location for v in b.Vertices] + [e.PointAtNormalizedLength(0.5) for e in b.Edges]


def _deplacement(P, Q, tol):
    """Translation qui mène les points P aux points Q, ou None."""
    d = Q[0] - P[0]
    return d if all((q - p - d).MaximumCoordinate < tol for p, q in zip(P, Q)) else None


def _mailles(b, p, k):
    """Maillages des faces. Loin de l'origine, les sommets d'un maillage perdent leur précision et Rhino découpe sans fin les pièces cintrées
    (à 130 m : 48 s au lieu de 0,8 s pour un mur ondulé) : on maille près de l'origine, puis on remet en place."""
    c = b.GetBoundingBox(False).Center
    if max(abs(c.X), abs(c.Y), abs(c.Z)) < LOIN * k:
        return rg.Mesh.CreateFromBrep(b, p)
    d = rg.Vector3d(c)
    b = b.DuplicateBrep()
    b.Translate(-d)
    ms = rg.Mesh.CreateFromBrep(b, p)
    for m in ms or ():
        m.Translate(d)
    return ms


def _mailler(doc, b, attr):
    p = attr.CustomMeshingParameters
    if p is None:
        return
    b.Faces.SplitKinkyFaces(PLI, True)          # Rhino le fait à l'ajout, et perdrait le maillage donné
    n, k = b.Faces.Count, core.unit_factor(doc)
    P = _points(b) if n >= REPETE else None      # barreaux et poteaux ornés : la même forme, plusieurs fois dans la pièce
    if len(_FAITS) > 100:
        _FAITS.clear()
    memes = _FAITS.setdefault((k, n, b.Edges.Count, b.Vertices.Count), []) if P else []
    for Q, modele in list(memes):
        d = _deplacement(Q, P, 1e-6 * k)
        if d is not None:
            for f, m in zip(b.Faces, modele):
                m = m.DuplicateMesh()
                m.Translate(d)
                f.SetMesh(rg.MeshType.Render, m)
            return
    if P and all(f.IsPlanar(1e-5 * k) for f in b.Faces) and all(e.IsLinear(1e-5 * k) for e in b.Edges):
        p.JaggedSeams = True      # que des facettes planes à bords droits : rien à raccorder d'une face à l'autre, deux fois plus rapide
    ms = _mailles(b, p, k)
    if not ms or len(ms) != n:      # une face n'a pas pris : à Rhino de juger
        return
    for f, m in zip(b.Faces, ms):
        if m.Faces.Count > 1:
            gdl_quads.reunir(m, m.Faces.TriangleCount > 0 and f.IsPlanar(1e-5 * k))
        f.SetMesh(rg.MeshType.Render, m)
    if P:
        del memes[:-7]
        memes.append((P, list(ms)))
