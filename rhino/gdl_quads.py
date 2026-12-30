# -*- coding: utf-8 -*-
"""Des quadrilatères plutôt que des triangles dans les maillages que Curiosity écrit lui-même.

    reunir(m)              réunit deux à deux les triangles voisins d'un maillage Rhino ; rend m
    reunir_faces(S, F)     la même chose sur des listes (sommets, faces), sans Rhino ; rend la nouvelle liste de faces

Deux triangles sont réunis quand ils forment un quadrilatère convexe et presque plan : au plus ANGLE entre leurs normales, et
aucun coin à plus de COIN. Aucun sommet n'est déplacé, ajouté ni retiré : silhouette, normales et images restent telles quelles.
Ils doivent partager les deux mêmes sommets, donc rien n'est réuni à travers une arête vive (ses sommets sont doublés). Une face
franchement gauche reste en deux triangles.

L'ordre compte : on prend toujours le triangle qui a le moins de voisins possibles. Un éventail (bout de tube, disque) se
vide ainsi sans reste, là où ConvertTrianglesToQuads de Rhino en laisse un tiers.
"""
from __future__ import division, print_function, absolute_import
import math

ANGLE = 8.0       # degrés entre les deux normales : pôles des volumes bombés compris
COIN = 179.0      # degrés : au-delà, le quadrilatère serait un triangle avec un point au milieu d'un côté
_COS, _SIN = math.cos(math.radians(ANGLE)), math.sin(math.radians(COIN))


def _normale(p, q, r):
    ux, uy, uz, vx, vy, vz = q[0] - p[0], q[1] - p[1], q[2] - p[2], r[0] - p[0], r[1] - p[1], r[2] - p[2]
    n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    l = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
    return (n[0] / l, n[1] / l, n[2] / l) if l > 1e-14 else None


def _convexe(P, n):
    """Quatre points tournant dans le sens de n, sans coin plat ni rentrant."""
    for i in range(4):
        a, b, c = P[i - 1], P[i], P[(i + 1) % 4]
        ux, uy, uz, vx, vy, vz = b[0] - a[0], b[1] - a[1], b[2] - a[2], c[0] - b[0], c[1] - b[1], c[2] - b[2]
        s = (uy * vz - uz * vy) * n[0] + (uz * vx - ux * vz) * n[1] + (ux * vy - uy * vx) * n[2]
        if s <= _SIN * math.sqrt((ux * ux + uy * uy + uz * uz) * (vx * vx + vy * vy + vz * vz)):
            return False
    return True


def paires(point, T):
    """[(i, j, (a, b, c, d))] : triangles à réunir et leur quadrilatère. point(k) -> (x, y, z) ; T : triplets d'indices."""
    normales = [_normale(point(a), point(b), point(c)) for a, b, c in T]
    demi = {}
    for i, t in enumerate(T):
        if normales[i] is not None:
            for k in range(3):
                demi[(t[k], t[(k + 1) % 3])] = (i, t[(k + 2) % 3])
    voisins = [{} for _t in T]
    for (a, b), (i, c) in demi.items():
        autre = demi.get((b, a))
        if autre is None or a > b or autre[0] == i:
            continue
        j, d = autre                       # triangles a b c et b a d : quadrilatère a d b c
        u, v = normales[i], normales[j]
        if d == c or u[0] * v[0] + u[1] * v[1] + u[2] * v[2] < _COS:
            continue
        n = (u[0] + v[0], u[1] + v[1], u[2] + v[2])
        l = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
        if _convexe([point(a), point(d), point(b), point(c)], (n[0] / l, n[1] / l, n[2] / l)):
            voisins[i][j] = voisins[j][i] = (a, d, b, c)
    out, pile = [], sorted((i for i in range(len(T)) if voisins[i]), key=lambda i: (-len(voisins[i]), -i))
    while pile:
        i = pile.pop()
        if not voisins[i]:
            continue
        j = min(voisins[i], key=lambda x: (len(voisins[x]), x))
        out.append((i, j, voisins[i][j]))
        for x in (i, j):
            for y in voisins[x]:
                if y != i and y != j:
                    del voisins[y][x]
                    if len(voisins[y]) == 1:      # plus qu'une possibilité : à traiter tout de suite
                        pile.append(y)
            voisins[x] = {}
    return out


def reunir_faces(S, F):
    tri = [i for i, f in enumerate(F) if len(f) == 3]
    if len(tri) < 2:
        return F
    F, morts = list(F), set()
    for i, j, q in paires(lambda k: S[k], [F[i] for i in tri]):
        F[tri[i]] = q
        morts.add(tri[j])
    return [f for i, f in enumerate(F) if i not in morts] if morts else F


def reunir(m):
    """Maillage Rhino, sur place. Les normales des sommets et les images ne sont pas touchées."""
    import System
    if m.Faces.TriangleCount < 2:
        return m
    plat = list(m.Faces.ToIntArray(False))
    tri = [i // 4 for i in range(0, len(plat), 4) if plat[i + 2] == plat[i + 3]]
    V, vus = m.Vertices, {}

    def point(k):
        p = vus.get(k)
        if p is None:
            q = V.Point3dAt(k)
            p = vus[k] = (q.X, q.Y, q.Z)
        return p
    morts = []
    for i, j, (a, b, c, d) in paires(point, [plat[4 * i:4 * i + 3] for i in tri]):
        m.Faces.SetFace(tri[i], a, b, c, d)
        morts.append(tri[j])
    if morts:
        m.Faces.DeleteFaces(System.Array[System.Int32](morts))
        m.FaceNormals.ComputeFaceNormals()
    return m
