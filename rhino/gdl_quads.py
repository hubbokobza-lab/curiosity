# -*- coding: utf-8 -*-
"""Des quadrilatères plutôt que des triangles dans les maillages que Curiosity écrit lui-même.

    reunir(m)              réunit deux à deux les triangles voisins d'un maillage Rhino ; rend m
    reunir_faces(S, F)     la même chose sur des listes (sommets, faces), sans Rhino ; rend la nouvelle liste de faces
    coins(point, F)        les 3 ou 4 coins d'une face plane découpée en morceaux, ou None
    reunir(m, plan=True)   pour le maillage d'une face plane de solide : ses 3 ou 4 coins seulement, sinon comme reunir(m)

Deux triangles sont réunis quand ils forment un quadrilatère convexe et presque plan : au plus ANGLE entre leurs normales, et
aucun coin à plus de COIN. Aucun sommet n'est déplacé, ajouté ni retiré : silhouette, normales et images restent telles quelles.
Ils doivent partager les deux mêmes sommets, donc rien n'est réuni à travers une arête vive (ses sommets sont doublés). Une face
franchement gauche reste en deux triangles.

L'ordre compte : on prend toujours le triangle qui a le moins de voisins possibles. Un éventail (bout de tube, disque) se
vide ainsi sans reste, là où ConvertTrianglesToQuads de Rhino en laisse un tiers.
"""
from __future__ import division, print_function, absolute_import
import math
import sys
from collections import OrderedDict
import natif

VERSION = "q1"    # à changer quand le maillage des solides change : entre dans le nom des blocs (gdl_core, gdl_repartition, gdl_pieds)
ANGLE = 8.0       # degrés entre les deux normales : pôles des volumes bombés compris
COIN = 179.0      # degrés : au-delà, le quadrilatère serait un triangle avec un point au milieu d'un côté
DROIT = 1e-3      # sinus de l'angle au-dessous duquel un sommet du bord est sur un côté droit, pas à un coin
_DICT = dict if sys.version_info[0] > 2 else OrderedDict      # l'ordre d'entrée décide des paires : celui du plugin et de Python 3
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


def _moteur():
    m = natif.moteur("Quads", 1)      # plugin/Formes.cs : les mêmes paires, dans le même ordre
    if m is not None:
        m.Regler(_COS, _SIN)
    return m


def paires(point, T):
    """[(i, j, (a, b, c, d))] : triangles à réunir et leur quadrilatère. point(k) -> (x, y, z) ; T : triplets d'indices."""
    normales = [_normale(point(a), point(b), point(c)) for a, b, c in T]
    demi = _DICT()
    for i, t in enumerate(T):
        if normales[i] is not None:
            for k in range(3):
                demi[(t[k], t[(k + 1) % 3])] = (i, t[(k + 2) % 3])
    voisins = [_DICT() for _t in T]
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
    m = _moteur() if len(tri) > 50 else None
    if m is not None:
        L = natif.liste(m.Paires(natif.reels([float(c) for p in S for c in p[:3]]), natif.entiers([int(k) for i in tri for k in F[i]])))
        P = [(L[k], L[k + 1], tuple(L[k + 2:k + 6])) for k in range(0, len(L), 6)]
    else:
        P = paires(lambda k: S[k], [F[i] for i in tri])
    for i, j, q in P:
        F[tri[i]] = q
        morts.add(tri[j])
    return [f for i, f in enumerate(F) if i not in morts] if morts else F


def coins(point, F):
    """Une face plane à 3 ou 4 côtés droits, que Rhino a découpée parce que ses voisines ont des sommets sur ses côtés : ses
    coins, dans le sens des faces. None si elle a un trou, un côté courbe, plus de 4 côtés ou un coin rentrant."""
    demi = set()
    for f in F:
        for k in range(len(f)):
            demi.add((f[k - 1], f[k]))
    suite = {}
    for a, b in demi:
        if (b, a) not in demi:
            if a in suite:
                return None
            suite[a] = b
    if len(suite) < 3:
        return None
    tour, a = [], next(iter(suite))
    while a in suite:
        tour.append(a)
        a = suite.pop(a)
    if suite or a != tour[0]:
        return None
    P, garde = [point(a) for a in tour], []
    for i in range(len(P)):
        a, b, c = P[i - 1], P[i], P[(i + 1) % len(P)]
        ux, uy, uz, vx, vy, vz = b[0] - a[0], b[1] - a[1], b[2] - a[2], c[0] - b[0], c[1] - b[1], c[2] - b[2]
        w = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        l = math.sqrt((ux * ux + uy * uy + uz * uz) * (vx * vx + vy * vy + vz * vz))
        if ux * vx + uy * vy + uz * vz < 0 or math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]) > DROIT * l:
            garde.append(i)
            if len(garde) > 4:
                return None
    if len(garde) == 4:
        n = _normale(*[P[i] for i in garde[:3]])
        if n is None or not _convexe([P[i] for i in garde], n):
            return None
    if len(garde) < 3:
        return None
    for j, i in enumerate(garde):      # un arc coupé très fin passe le test de l'angle : ses points s'écartent de la corde
        a, k = P[garde[j - 1]], garde[j - 1]
        x, y, z = P[i][0] - a[0], P[i][1] - a[1], P[i][2] - a[2]
        l2 = x * x + y * y + z * z
        while (k + 1) % len(P) != i:
            k = (k + 1) % len(P)
            u, v, w = P[k][0] - a[0], P[k][1] - a[1], P[k][2] - a[2]
            c, d, e = y * w - z * v, z * u - x * w, x * v - y * u
            if c * c + d * d + e * e > (DROIT * l2) ** 2:
                return None
    return tuple(tour[i] for i in garde)


def _lecteur(m):
    """k -> (x, y, z) du sommet k. Lus d'un bloc, en simple précision, quand elle suffit : dix fois plus rapide qu'un par un."""
    V = m.Vertices
    c = list(V.ToFloatArray())
    x, y, z = c[0::3], c[1::3], c[2::3]
    if max(max(abs(min(t)), abs(max(t))) for t in (x, y, z)) < 1e3 * max(max(t) - min(t) for t in (x, y, z)):
        return list(zip(x, y, z)).__getitem__
    vus = {}

    def point(k):          # petite face loin de l'origine
        p = vus.get(k)
        if p is None:
            q = V.Point3dAt(k)
            p = vus[k] = (q.X, q.Y, q.Z)
        return p
    return point


def reunir(m, plan=False):
    """Maillage Rhino, sur place. Les normales des sommets et les images ne sont pas touchées."""
    import System
    if m.Faces.TriangleCount < (1 if plan and m.Faces.Count > 1 else 2):
        return m
    moteur = _moteur()
    if moteur is not None and not (plan and m.Faces.Count > 1):
        moteur.Reunir(m)
        return m
    plat = list(m.Faces.ToIntArray(False))
    tri = [i // 4 for i in range(0, len(plat), 4) if plat[i + 2] == plat[i + 3]]
    point = _lecteur(m)
    if plan and m.Faces.Count > 1:
        q = coins(point, [plat[i:i + (3 if plat[i + 2] == plat[i + 3] else 4)] for i in range(0, len(plat), 4)])
        if q is not None:
            m.Faces.Clear()
            m.Faces.AddFace(*q)
            m.Compact()
            m.FaceNormals.ComputeFaceNormals()
            return m
    if moteur is not None:
        moteur.Reunir(m)
        return m
    morts = []
    for i, j, (a, b, c, d) in paires(point, [plat[4 * i:4 * i + 3] for i in tri]):
        m.Faces.SetFace(tri[i], a, b, c, d)
        morts.append(tri[j])
    if morts:
        m.Faces.DeleteFaces(System.Array[System.Int32](morts))
        m.FaceNormals.ComputeFaceNormals()
    return m
