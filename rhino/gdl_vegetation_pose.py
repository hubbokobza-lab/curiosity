# -*- coding: utf-8 -*-
"""Végétation : où planter, en Python pur.

Le semis dans un contour est celui de l'outil commun (gdl_emprise.semis : densité, distance
minimale, marge, densité modulée). Ce fichier n'ajoute que ce que l'outil commun ne fait pas :
l'alignement le long d'une courbe ouverte (le_long) et la pose sur un relief (surface relevée en
grille d'altitudes, sur_grille).

Tout est en mètres. Une position : (x, y, z, u, v), u et v entre 0 et 1 pour la modulation
(u : le long de la courbe ; u, v : place dans le rectangle englobant du massif).
"""
from __future__ import division, print_function, absolute_import
import math
import gdl_emprise as E

MAXIMUM = 20000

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


def massif(poly, densite, dmin, graine=1, facteur=None, marge=0.0, z_de=None, z=0.0):
    """Semis dans un contour fermé (sommets), « densite » sujets par m², par gdl_emprise.semis.
    facteur(u, v, point) -> densité relative (modulation ; 1 : la densité réglée).
    z_de(x, y) -> altitude, ou None pour refuser le point (hors de la surface) ; sinon z."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, y0 = min(xs), min(ys)
    lx, ly = max(1e-9, max(xs) - x0), max(1e-9, max(ys) - y0)

    def alt(x, y):
        return z if z_de is None else z_de(x, y)

    def moduler(nom, x, y, i, base):
        if nom != "densite":
            return None
        a = alt(x, y)
        return base * facteur((x - x0) / lx, (y - y0) / ly, (x, y, z if a is None else a))
    reglage = moduler if facteur is not None else None
    pts = E.semis([(p[0], p[1]) for p in poly], [1.0], "aleatoire", densite, dmin, marge, graine, MAXIMUM,
                  reglage=reglage)
    out = []
    for p in pts:
        a = alt(p[1], p[2])
        if a is not None:
            out.append((p[1], p[2], a, (p[1] - x0) / lx, (p[2] - y0) / ly))
    return out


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


def sur_grille(g, densite, dmin, graine=1, facteur=None):
    """Semis sur une surface relevée en grille : les sujets suivent le relief ; les points tombés
    hors de la surface (trous, bords découpés) sont écartés."""
    x0, y0 = g["x0"], g["y0"]
    x1, y1 = x0 + g["dx"] * (g["nx"] - 1), y0 + g["dy"] * (g["ny"] - 1)
    return massif([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], densite, dmin, graine, facteur, 0.0,
                  lambda x, y: altitude_grille(g, x, y))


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
