# -*- coding: utf-8 -*-
"""Garde-corps le long d'une courbe : le calcul, en Python pur (sans Rhino). Voir gdl_garde_corps_courbe pour la pose.

Une position est une abscisse : la longueur parcourue sur la courbe, en mètres. coupes : abscisses des angles
vifs, encadrées par 0 et la longueur totale.
Essai : python3 -B tools/test_garde_corps.py
"""
from __future__ import division, print_function, absolute_import
import math

TOL = 1e-6


def poteaux(coupes, entraxe, sommets=True, ferme=False):
    """Abscisses des poteaux : un à chaque angle vif (si sommets), les autres répartis à l'entraxe maximal, chaque
    portion entre deux angles séparément. Courbe fermée : le dernier serait le premier, il est omis."""
    c = list(coupes) if sommets else [coupes[0], coupes[-1]]
    out = [c[0]]
    for s0, s1 in zip(c, c[1:]):
        n = max(1, int(math.ceil((s1 - s0) / max(TOL, entraxe) - 1e-9)))
        out.extend(s0 + (s1 - s0) * j / n for j in range(1, n + 1))
    return out[:-1] if ferme else out


def troncons(posts, coupes):
    """[(début, fin)] entre poteaux consécutifs, recoupés aux angles vifs sans poteau : ni un panneau ni une file de
    barreaux ne traverse un angle."""
    bornes = sorted(list(posts) + list(coupes))
    out = []
    for s in bornes:
        if not out or s - out[-1] > TOL:
            out.append(s)
    return list(zip(out, out[1:]))


def barreaux(s0, s1, espacement):
    """Abscisses des barreaux entre deux poteaux : écart égal, au plus l'espacement demandé."""
    m = int((s1 - s0) / espacement)
    return [s0 + (s1 - s0) * j / (m + 1) for j in range(1, m + 1)]


def divisions(longueur, pas=0.1, mini=8, maxi=400):
    """Nombre d'intervalles pour relever une portion de courbe."""
    return int(max(mini, min(maxi, math.ceil(longueur / pas))))


def forme_locale(points, tangente):
    """Points relevés sur une portion -> mêmes points vus du premier, x selon la tangente en plan, au dixième de
    millimètre. Deux portions superposables (travées d'un même arc) ont la même forme : un seul bloc les sert."""
    n = math.hypot(tangente[0], tangente[1]) or 1.0
    c, s = tangente[0] / n, tangente[1] / n
    x0, y0, z0 = points[0]
    out = []
    for x, y, z in points:
        dx, dy = x - x0, y - y0
        # + 0.0 : pas de « -0.0 », qui changerait l'empreinte
        out.append([round(dx * c + dy * s, 4) + 0.0, round(dy * c - dx * s, 4) + 0.0, round(z - z0, 4) + 0.0])
    return out


def longs_segments(longueurs, rapport=3.0):
    """Tracé sans sa courbe d'origine (garde-corps d'avant la 0.5.2) : parmi les segments du découpage, ceux qui
    étaient des droites, nettement plus longs que le segment courant."""
    if len(longueurs) < 3:
        return [True] * len(longueurs)
    m = sorted(longueurs)[(len(longueurs) - 1) // 2]
    return [l > rapport * m for l in longueurs]
