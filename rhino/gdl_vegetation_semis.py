# -*- coding: utf-8 -*-
"""Végétation : où planter. Semis PROVISOIRE, en Python pur, isolé dans ce fichier.

La branche « dispositions » prépare l'outil commun (semis : densité, distance minimale, mélange
d'espèces, variation de taille et de rotation). Quand il sera là, gdl_vegetation lui passera ses
blocs (gdl_vegetation.sources) et ce fichier disparaîtra ; rien d'autre n'en dépend.

Tout est en mètres. Une position : (x, y, z, u, v), u et v entre 0 et 1 pour la modulation
(u : le long de la courbe ; u, v : place dans le rectangle englobant du massif).
"""
from __future__ import division, print_function, absolute_import
import math


def longueur(pts):
    return sum(math.sqrt(sum((b[k] - a[k]) ** 2 for k in range(3))) for a, b in zip(pts, pts[1:]))


def _point_a(pts, cumul, s):
    for i in range(len(pts) - 1):
        if s <= cumul[i + 1] or i == len(pts) - 2:
            l = cumul[i + 1] - cumul[i]
            t = (s - cumul[i]) / l if l > 1e-12 else 0.0
            a, b = pts[i], pts[i + 1]
            return tuple(a[k] + (b[k] - a[k]) * t for k in range(3))


def le_long(pts, entraxe, facteur=None):
    """Sujets le long d'une ligne brisée, tous les « entraxe » mètres (extrémités comprises, écart
    ajusté pour tomber juste). facteur(u, point) -> densité relative (modulation) : l'écart local vaut
    entraxe / facteur ; sans facteur, écarts égaux."""
    cumul = [0.0]
    for a, b in zip(pts, pts[1:]):
        cumul.append(cumul[-1] + math.sqrt(sum((b[k] - a[k]) ** 2 for k in range(3))))
    L = cumul[-1]
    if L < 1e-9 or entraxe <= 0:
        return [tuple(pts[0]) + (0.0, 0.0)]
    out = []
    if facteur is None:
        n = max(1, int(round(L / entraxe)))
        for i in range(n + 1):
            p = _point_a(pts, cumul, L * i / n)
            out.append((p[0], p[1], p[2], i / float(n), 0.0))
        return out
    s = 0.0
    while s <= L + 1e-9 and len(out) < 20000:
        p = _point_a(pts, cumul, min(s, L))
        out.append((p[0], p[1], p[2], s / L, 0.0))
        s += entraxe / max(0.1, facteur(s / L, p))
    return out


def aire(pts):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, list(pts[1:]) + [pts[0]]))) / 2.0


def dedans(pts, x, y):
    """Point dans le polygone (projeté en plan) : règle pair-impair."""
    c = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        a, b = pts[i], pts[j]
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
        j = i
    return c


def _lancer(x0, y0, x1, y1, nombre, dmin, rnd, accepte, garder=None):
    """Lancer de fléchettes : « nombre » points au plus dans le rectangle, à dmin au moins les uns
    des autres, gardés si accepte(x, y) rend une altitude. garder(u, v, point) : probabilité (modulation
    de la densité)."""
    out = []
    pas = max(dmin, 1e-6)
    grille = {}
    essais, maxi = 0, max(200, nombre * 40)
    lx, ly = max(1e-9, x1 - x0), max(1e-9, y1 - y0)
    while len(out) < nombre and essais < maxi:
        essais += 1
        x, y = x0 + lx * rnd.random(), y0 + ly * rnd.random()
        u, v = (x - x0) / lx, (y - y0) / ly
        z = accepte(x, y)
        if z is None:
            continue
        if garder is not None and rnd.random() > garder(u, v, (x, y, z)):
            continue
        if dmin > 0:
            ci, cj = int(math.floor(x / pas)), int(math.floor(y / pas))
            proche = False
            for i in (ci - 1, ci, ci + 1):
                for j in (cj - 1, cj, cj + 1):
                    for q in grille.get((i, j), ()):
                        if (q[0] - x) ** 2 + (q[1] - y) ** 2 < dmin * dmin:
                            proche = True
            if proche:
                continue
            grille.setdefault((ci, cj), []).append((x, y))
        out.append((x, y, z, u, v))
    return out


def dans_contour(pts, densite, dmin, rnd, garder=None, marge=0.0, moyenne=1.0):
    """Semis dans un contour fermé (sommets), « densite » sujets par m². L'altitude est la moyenne
    de celles du contour. garder(u, v, point) : probabilité de garder un sujet (densité modulée), dont
    « moyenne » est la valeur moyenne (le nombre de sujets en tient compte)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    z = sum(p[2] for p in pts) / float(len(pts))
    nombre = int(round(aire(pts) * densite * moyenne))

    def accepte(x, y):
        if not dedans(pts, x, y):
            return None
        if marge > 0:
            for a, b in zip(pts, list(pts[1:]) + [pts[0]]):
                if _distance_segment(x, y, a, b) < marge:
                    return None
        return z
    return _lancer(min(xs), min(ys), max(xs), max(ys), nombre, dmin, rnd, accepte, garder)


def _distance_segment(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / l2)) if l2 > 1e-18 else 0.0
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


def altitude_grille(g, x, y):
    """Altitude sur une surface relevée en grille {x0, y0, dx, dy, nx, ny, z: [nx * ny, None hors
    surface]}, ou None hors de la surface."""
    fx, fy = (x - g["x0"]) / g["dx"], (y - g["y0"]) / g["dy"]
    i, j = int(math.floor(fx)), int(math.floor(fy))
    if i < 0 or j < 0 or i >= g["nx"] - 1 or j >= g["ny"] - 1:
        return None
    a, b = fx - i, fy - j
    z = g["z"]
    z00, z10 = z[j * g["nx"] + i], z[j * g["nx"] + i + 1]
    z01, z11 = z[(j + 1) * g["nx"] + i], z[(j + 1) * g["nx"] + i + 1]
    if z00 is None or z10 is None or z01 is None or z11 is None:
        return None
    return (z00 * (1 - a) + z10 * a) * (1 - b) + (z01 * (1 - a) + z11 * a) * b


def aire_grille(g):
    n = 0
    z, nx = g["z"], g["nx"]
    for j in range(g["ny"] - 1):
        for i in range(nx - 1):
            if None not in (z[j * nx + i], z[j * nx + i + 1], z[(j + 1) * nx + i], z[(j + 1) * nx + i + 1]):
                n += 1
    return n * g["dx"] * g["dy"]


def sur_grille(g, densite, dmin, rnd, garder=None, moyenne=1.0):
    """Semis sur une surface relevée en grille : les sujets suivent le relief."""
    nombre = int(round(aire_grille(g) * densite * moyenne))
    return _lancer(g["x0"], g["y0"], g["x0"] + g["dx"] * (g["nx"] - 1), g["y0"] + g["dy"] * (g["ny"] - 1),
                   nombre, dmin, rnd, lambda x, y: altitude_grille(g, x, y), garder)


def choisir(parts, rnd):
    """Tirage d'un indice selon des proportions (mélange d'espèces)."""
    total = float(sum(parts))
    if total <= 0:
        return 0
    x = rnd.random() * total
    for i, p in enumerate(parts):
        x -= p
        if x <= 0:
            return i
    return len(parts) - 1
