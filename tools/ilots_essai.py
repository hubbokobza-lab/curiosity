# -*- coding: utf-8 -*-
"""Courbes d'essai pour l'îlot de cuisine, en mètres : {nom: forme de cuisine_ilot}. Servent à test_cuisine_ilot.py et à
rendu_cuisine.py."""
from __future__ import division
import math
import cuisine_ilot as CI


def polyligne(P, ferme=True):
    P = list(P) + ([P[0]] if ferme else [])
    return {"ferme": int(ferme), "morceaux": [["d", [a, b]] for a, b in zip(P, P[1:])]}


def courbe(f, t0, t1, ferme=True, n=720):
    return {"ferme": int(ferme), "morceaux": [["c", CI.alleger([f(t0 + (t1 - t0) * i / n) for i in range(n + 1)])]]}


def _arc(c, R, a0, a1, n=180):
    return ["c", CI.alleger([(c[0] + R * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + R * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)])]


def arrondi(L, l, R):
    """Rectangle aux angles ronds."""
    return {"ferme": 1, "morceaux": [["d", [(R, 0), (L - R, 0)]], _arc((L - R, R), R, -90, 0), ["d", [(L, R), (L, l - R)]], _arc((L - R, l - R), R, 0, 90),
                                     ["d", [(L - R, l), (R, l)]], _arc((R, l - R), R, 90, 180), ["d", [(0, l - R), (0, R)]], _arc((R, R), R, 180, 270)]}


def lisse(P, ferme=True, n=60):
    """Courbe douce par des points (Catmull-Rom)."""
    N, out = len(P), []
    g = (lambda i: P[i % N]) if ferme else (lambda i: P[max(0, min(N - 1, i))])
    for i in range(N if ferme else N - 1):
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for k in range(n):
            t = k / float(n)
            out.append(tuple(0.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t ** 3) for q in (0, 1)))
    out.append(tuple(map(float, P[0] if ferme else P[-1])))
    return {"ferme": int(ferme), "morceaux": [["c", CI.alleger(out)]]}


FORMES = {
    "rectangle": polyligne([(0, 0), (2.7, 0), (2.7, 1.1), (0, 1.1)]),
    "L": polyligne([(0, 0), (2.8, 0), (2.8, 2.4), (1.75, 2.4), (1.75, 1.05), (0, 1.05)]),
    "trapeze": polyligne([(0, 0), (3.0, 0), (2.5, 1.15), (0.6, 1.15)]),
    "cercle": courbe(lambda t: (0.95 * math.cos(t), 0.95 * math.sin(t)), 0, 2 * math.pi),
    "ovale": courbe(lambda t: (1.5 * math.cos(t), 0.75 * math.sin(t)), 0, 2 * math.pi),
    "haricot": lisse([(0.0, 0.0), (0.9, -0.12), (1.9, 0.0), (2.5, 0.55), (2.25, 1.2), (1.6, 1.25), (1.05, 1.02), (0.45, 1.2), (-0.2, 1.1), (-0.45, 0.55)]),
    "arrondi": arrondi(2.6, 1.15, 0.25),
    "stade": arrondi(2.8, 1.1, 0.549),
    "libre": lisse([(0.0, 0.0), (1.3, -0.25), (2.6, 0.1), (3.1, 0.8), (2.4, 1.35), (1.2, 1.2), (0.1, 1.4), (-0.4, 0.7)]),
    "demi_lune": {"ferme": 1, "morceaux": [["d", [(-1.2, 0), (1.2, 0)]], _arc((0, 0), 1.2, 0, 180)]},
    "pointe": polyligne([(0, 0), (3.2, 0), (0, 1.5)]),
    "droite": polyligne([(0, 0), (2.4, 0)], False),
    "arc": {"ferme": 0, "morceaux": [_arc((0, 0), 2.0, 215, 325)]},
    "S": courbe(lambda t: (t, 0.45 * math.sin(2 * math.pi * t / 3.6)), 0, 3.6, False),
    "equerre": polyligne([(0, 0), (2.4, 0), (2.4, 2.0)], False),
}
