# -*- coding: utf-8 -*-
"""Formes prêtes de l'outil Fenêtre. Chacune rend un contour (fenetre_contour) de largeur l et de hauteur h, centré en x, posé sur y = 0.
Python pur, sans Rhino."""
from __future__ import division, print_function, absolute_import
import math
import fenetre_contour as C

FORMES = [("rectangle", u"Rectangle"), ("cintre", u"Cintre"), ("anse", u"Anse de panier"), ("rond", u"Rond"), ("carre_arrondi", u"Carré arrondi"),
          ("goutte", u"Goutte"), ("feuille", u"Feuille")]
RONDES = ("rond",)          # largeur = hauteur


def _poly(pts):
    return [C.segment(a, b) for a, b in zip(pts, pts[1:] + pts[:1])]


def rectangle(l, h):
    x = l / 2
    return _poly([(-x, 0.0), (x, 0.0), (x, h), (-x, h)])


def cintre(l, h):
    """Plein cintre ; plus basse que large, un arc surbaissé d'un tiers de la hauteur."""
    x = l / 2
    f = min(x, h * 0.6)
    r = (x * x + f * f) / (2 * f)
    a = math.degrees(math.atan2(h - (h - r) - f, x))
    a = math.degrees(math.asin(max(-1.0, min(1.0, (r - f) / r))))
    return [C.segment((-x, 0.0), (x, 0.0)), C.segment((x, 0.0), (x, h - f)), C.arc(0.0, h - r, r, a, 180.0 - a), C.segment((-x, h - f), (-x, 0.0))]


def anse(l, h, fleche=None):
    """Trois arcs tangents (le tracé de l'ancien outil : gdl_menuiserie_plan._anse)."""
    x = l / 2
    f = min(fleche or 0.3 * l, x * 0.98, h * 0.7)
    c = math.sqrt(x * x + f * f)
    r = c / (2 * x) * (c - x + f)
    cy = x * (x - r) / f
    R, y0 = f + cy, h - f
    a = math.degrees(math.atan2(cy, x - r))
    return [C.segment((-x, 0.0), (x, 0.0)), C.segment((x, 0.0), (x, y0)), C.arc(x - r, y0, r, 0.0, a), C.arc(0.0, y0 - cy, R, a, 180.0 - a),
            C.arc(r - x, y0, r, 180.0 - a, 180.0), C.segment((-x, y0), (-x, 0.0))]


def rond(l, h=None):
    return [C.arc(0.0, l / 2, l / 2, -90.0, 270.0)]


def ovale(l, h):
    return [C.fonction(lambda t: (l / 2 * math.sin(t), h / 2 - h / 2 * math.cos(t)), 0.0, 2 * math.pi)]


def carre_arrondi(l, h, n=4.0):
    """Côtés tendus et coins très ronds d'une seule courbe (superellipse) : ni segment, ni raccord."""
    def f(t):
        c, s = math.cos(t), math.sin(t)
        k = (abs(c) ** n + abs(s) ** n) ** (-1.0 / n)
        return l / 2 * k * s, h / 2 - h / 2 * k * c
    return [C.fonction(f, 0.0, 2 * math.pi)]


def rectangle_arrondi(l, h, r):
    x, r = l / 2, min(r, l / 2 - 1e-3, h / 2 - 1e-3)
    return [C.segment((-x + r, 0.0), (x - r, 0.0)), C.arc(x - r, r, r, -90.0, 0.0), C.segment((x, r), (x, h - r)), C.arc(x - r, h - r, r, 0.0, 90.0),
            C.segment((x - r, h), (-x + r, h)), C.arc(-x + r, h - r, r, 90.0, 180.0), C.segment((-x, h - r), (-x, r)), C.arc(-x + r, r, r, 180.0, 270.0)]


def _bezier(*B):
    def f(t):
        P = B
        while len(P) > 1:
            P = [(p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])) for p, q in zip(P, P[1:])]
        return P[0]
    return f


def _suite(fs):
    """Un seul côté lisse fait de plusieurs Bézier qui se prolongent."""
    P, T = [], []
    for f in fs:
        c = C.fonction(f, 0.0, 1.0)
        P += c.pts[1 if P else 0:]
        T += c.tan[1 if T else 0:]
    return C.Cote(P, T)


def goutte(l, h):
    """Ventre rond en bas, une pointe en haut."""
    x, y, k = l / 2, 0.5 * l if h > l else 0.45 * h, 0.5523
    y = min(y, 0.48 * h)
    return [_suite([_bezier((0.0, h), (0.30 * x, h - 0.36 * (h - y)), (x, y + 0.45 * (h - y)), (x, y)), _bezier((x, y), (x, y - k * y), (k * x, 0.0), (0.0, 0.0)),
                    _bezier((0.0, 0.0), (-k * x, 0.0), (-x, y - k * y), (-x, y)), _bezier((-x, y), (-x, y + 0.45 * (h - y)), (-0.30 * x, h - 0.36 * (h - y)), (0.0, h))]
                   ).inverse()]


def feuille(l, h):
    """Deux arcs qui se rejoignent en deux pointes, en haut et en bas."""
    x, y = l / 2, h / 2
    if x >= y:
        x = y * 0.999
    r = (x * x + y * y) / (2 * x)
    a = math.degrees(math.asin(y / r))
    return [C.arc(x - r, y, r, -a, a), C.arc(r - x, y, r, 180.0 - a, 180.0 + a)]


def _libre(l, h, coef):
    """Courbe fermée sans pointe : rayon donné par quelques harmoniques, ramenée à l x h."""
    f = lambda t: ((1 + sum(a * math.cos(k * t) + b * math.sin(k * t) for k, a, b in coef)) * math.cos(t),
                   (1 + sum(a * math.cos(k * t) + b * math.sin(k * t) for k, a, b in coef)) * math.sin(t))
    P = [f(2 * math.pi * i / 3000) for i in range(3000)]
    x0, x1 = min(p[0] for p in P), max(p[0] for p in P)
    y0, y1 = min(p[1] for p in P), max(p[1] for p in P)
    return [C.fonction(lambda t: ((f(t)[0] - (x0 + x1) / 2) * l / (x1 - x0), (f(t)[1] - y0) * h / (y1 - y0)), 0.0, 2 * math.pi)]


def galet(l, h):
    return _libre(l, h, [(1, 0.10, 0.06), (2, 0.07, -0.05), (3, 0.03, 0.02)])


def libre(l, h):
    return _libre(l, h, [(2, 0.10, 0.08), (3, -0.09, 0.07), (4, 0.03, 0.0)])


def creux(l, h):
    """Quatre lobes et des creux profonds entre eux."""
    return _libre(l, h, [(2, 0.06, 0.0), (4, 0.0, 0.36), (5, 0.04, 0.03)])


def ogive(l, h):
    x = l / 2
    y0 = h - x * math.sqrt(3.0)
    return [C.segment((-x, 0.0), (x, 0.0)), C.segment((x, 0.0), (x, y0)), C.arc(-x, y0, l, 0.0, 60.0), C.arc(x, y0, l, 120.0, 180.0), C.segment((-x, y0), (-x, 0.0))]


def trapeze(l, h, bas):
    return _poly([(-l / 2, 0.0), (l / 2, 0.0), (l / 2, bas), (-l / 2, h)])


def triangle(l, h):
    return _poly([(-l / 2, 0.0), (l / 2, 0.0), (0.0, h)])


def en_l(l, h, a, b):
    x = l / 2
    return _poly([(-x, 0.0), (x, 0.0), (x, b), (-x + a, b), (-x + a, h), (-x, h)])


def prete(nom, l, h):
    """Contour d'une forme de FORMES."""
    return C.orienter({"rectangle": rectangle, "cintre": cintre, "anse": anse, "rond": rond, "carre_arrondi": carre_arrondi, "goutte": goutte,
                       "feuille": feuille}[nom](l, h))
