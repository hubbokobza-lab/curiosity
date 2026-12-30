# -*- coding: utf-8 -*-
"""Volumes à retirer d'un mur : regroupement et tracé des contours. Python pur, sans Rhino (la géométrie est dans gdl_mur.py).

Un trou est (contour [(x, y)], z0, z1), en mètres, dans le repère de l'objet : y vers le haut, z dans l'épaisseur."""
from __future__ import division, print_function, absolute_import
import math

EPS = 1e-4
RECOUVRE = 0.01        # recouvrement de deux volumes qui se touchent, pour ne rien laisser entre eux
SOUS_LE_PIED = 0.02


def _memes(a, b):
    return len(a) == len(b) and all(abs(p[0] - q[0]) < EPS and abs(p[1] - q[1]) < EPS for p, q in zip(a, b))


def regrouper(trous, pied=None):
    """Mêmes vides, en moins de volumes et sans faces qui se touchent :
      - deux volumes de même contour, l'un derrière l'autre, n'en font qu'un (pas de joint au milieu du tableau) ;
      - un évidement situé juste sous un autre (l'appui sous la baie) monte dedans de RECOUVRE ;
      - un trou qui s'arrête au pied du mur est prolongé dessous, sinon la soustraction rend un mur ouvert."""
    out = []
    for pts, z0, z1 in sorted(trous, key=lambda t: t[1]):
        pts = [tuple(p) for p in pts]
        for t in out:
            if _memes(t[0], pts) and z0 <= t[2] + EPS:
                t[2] = max(t[2], z1)
                break
        else:
            out.append([pts, z0, z1])
    bornes = [(min(p[0] for p in t[0]), max(p[0] for p in t[0]), min(p[1] for p in t[0]), max(p[1] for p in t[0])) for t in out]
    for i, t in enumerate(out):
        x0, x1, bas, haut = bornes[i]
        if pied is not None and abs(bas - pied) < 0.005:
            t[0] = [(x, y - SOUS_LE_PIED if y - bas < EPS else y) for x, y in t[0]]
        for j, u in enumerate(out):
            a0, a1, dessous, _h = bornes[j]
            if i != j and abs(dessous - haut) < EPS and x0 > a0 - EPS and x1 < a1 + EPS and t[1] > u[1] - EPS and t[2] < u[2] + EPS:
                t[0] = [(x, y + RECOUVRE if haut - y < EPS else y) for x, y in t[0]]
                break
    return [(t[0], t[1], t[2]) for t in out]


def prolonger(trous, epaisseur, retrait, dehors, dedans):
    """Volumes débouchants, allongés de dehors et dedans : un mur courbe s'écarte de son épaisseur au droit des tableaux."""
    return [(pts, z0 - dehors if z0 < -retrait else z0, z1 + dedans if z1 > epaisseur - retrait else z1) for pts, z0, z1 in trous]


def debords(axe, bords):
    """(dehors, dedans) à ajouter aux volumes. axe, bords : distances (à la face extérieure, à la face intérieure) relevées dans
    l'axe de la baie et à ses deux tableaux. Dans un mur courbe, un tableau gagne d'un côté ce qu'il perd de l'autre ; sinon c'est
    un retour de mur, qu'on ne coupe pas."""
    out = [0.0, 0.0]
    for b in bords:
        if b is None:
            continue
        d = (b[0] - axe[0], b[1] - axe[1])
        if abs(d[0] + d[1]) <= 0.02 + 0.3 * max(abs(d[0]), abs(d[1])):
            out = [max(out[0], d[0]), max(out[1], d[1])]
    return tuple(v + 0.01 if v > 0.001 else 0.0 for v in out)


def _cercle(a, b, c):
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-9:
        return None
    A, B, C = [p[0] ** 2 + p[1] ** 2 for p in (a, b, c)]
    x = (A * (b[1] - c[1]) + B * (c[1] - a[1]) + C * (a[1] - b[1])) / d
    y = (A * (c[0] - b[0]) + B * (a[0] - c[0]) + C * (b[0] - a[0])) / d
    return x, y, math.hypot(a[0] - x, a[1] - y)


def cotes(pts):
    """Côtés du contour fermé : (a, b) pour un segment, (a, milieu, b) pour un arc. L'objet donne ses arcs en facettes égales : trois
    au moins, sur un même cercle et tournant de moins de 35° chacune, redeviennent un arc."""
    n = len(pts)
    lg = [math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1]) for i in range(n)]

    def tourne(i):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        return math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))

    def suit(i):           # le côté i prolonge-t-il l'arc du côté i - 1 ?
        return abs(lg[i] - lg[i - 1]) < 2e-5 and 0.05 < abs(tourne(i)) < 35.0

    depart = next((i for i in range(n) if not suit(i)), 0)
    out, i = [], 0
    while i < n:
        s = (depart + i) % n
        a, k, c = pts[s], 1, None
        while i + k < n and suit((s + k) % n):
            b = pts[(s + k + 1) % n]
            if c is None:
                c = _cercle(a, pts[(s + 1) % n], b)
            if c is None or abs(math.hypot(b[0] - c[0], b[1] - c[1]) - c[2]) > 5e-5:
                break
            k += 1
        if k >= 3:
            b = pts[(s + k) % n]
            t = math.radians(tourne((s + 1) % n)) * k / 2.0
            u, v = a[0] - c[0], a[1] - c[1]
            out.append((a, (c[0] + u * math.cos(t) - v * math.sin(t), c[1] + u * math.sin(t) + v * math.cos(t)), b))
        else:
            k = 1
            out.append((a, pts[(s + 1) % n]))
        i += k
    return out
