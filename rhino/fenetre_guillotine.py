# -*- coding: utf-8 -*-
"""Ouvrant à guillotine de l'outil Fenêtre : deux châssis superposés, dans deux plans, qui coulissent en hauteur. Python pur, sans Rhino.

Le châssis du haut est le plus près de la rue, celui du bas passe devant, côté pièce : l'eau qui descend sur l'un ne rentre pas derrière l'autre. À un châssis
mobile, seul celui du bas monte ; à deux, celui du haut descend aussi (Office québécois de la langue française, fiches « fenêtre à guillotine » à un et à deux
châssis mobiles). Les deux se recouvrent à la traverse de rencontre. Le châssis du bas glisse entre la face du dormant et une coulisse rapportée sur lui.
Ni contrepoids ni ressort ne sont dessinés. Les cotes ci-dessous sont des ordres de grandeur : usage, à vérifier avec le menuisier.

De la rue (z = 0) vers la pièce : battue, châssis du haut, baguette, châssis du bas, lèvre de la coulisse."""
from __future__ import division, print_function, absolute_import
import math
import fenetre_contour as C

EP = 0.050                        # épaisseur d'un châssis
Z_HAUT, Z_BAS = 0.014, 0.070      # face côté rue de chaque châssis ; celui du bas passe devant la face du dormant
LEVRE = 0.010                     # épaisseur de la lèvre qui retient le châssis du bas côté pièce
COULISSE = 0.018                  # part de la coulisse posée sur le dormant
MINI = 0.30                       # plus petite hauteur d'un châssis
COURSE = 0.20                     # plus petite course utile
BROSSE = (0.015, 0.035)           # joint entre les deux traverses de rencontre, sous le haut du châssis du bas


def mesurer(b):
    """Ce qu'il faut d'un vide b : ({x0, x1, y0, y1 : haut des côtés droits, haut}, None), ou (None, raison)."""
    import fenetre_plan as W
    x0, y0, x1, haut = C.boite(b)
    droits = []
    for x in (x0, x1):
        L = sorted((min(c.pts[0][1], c.pts[1][1]), max(c.pts[0][1], c.pts[1][1])) for c in b if c.droit and max(abs(p[0] - x) for p in c.pts) < 1e-5)
        if not L:
            return None, u"il faut deux côtés droits, verticaux et parallèles pour que le châssis coulisse"
        a, h = L[0]
        for p, q in L[1:]:
            if p < h + 1e-5:
                h = max(h, q)
        droits.append((a, h))
    bas = sum(abs(c.pts[1][0] - c.pts[0][0]) for c in b if c.droit and max(abs(p[1] - y0) for p in c.pts) < 1e-5)
    if bas < x1 - x0 - 1e-4 or max(a for a, _h in droits) > y0 + 1e-4:
        return None, u"il faut un bas droit et horizontal, d'un côté à l'autre, pour que le châssis ferme sur l'appui"
    y1 = min(h for _a, h in droits)
    P = C.points(b)
    if any(len(C.sections(P, 1, y0 + (y1 - y0) * (i + 0.5) / 60)) != 2 for i in range(60)):
        return None, u"un creux du contour descend devant le châssis qui monte"
    g = {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "haut": haut}
    for h, faut, quoi in ((y1 - y0, MINI + COURSE + 2 * W.JEU, u"côtés verticaux trop courts"), (haut - y0, 2 * MINI + 2 * W.JEU, u"pas assez haut")):
        if h < faut:
            return None, u"%s (%.0f cm) : il en faut %.0f pour deux châssis qui coulissent" % (quoi, 100 * h, math.ceil(100 * faut))
    return g, None


def regler(g, rencontre, deux, ouverture):
    """Traverse de rencontre (milieu, depuis y = 0), course, déplacements du bas et du haut, notes."""
    import fenetre_plan as W
    notes, d, j = [], W.VANTAIL / 2, W.JEU
    bas, droit, haut = g["y0"] + j, g["y1"] - j, g["haut"] - j
    lo, hi = bas + MINI - d, min(haut - MINI + d, droit - COURSE - d)
    y = g["y0"] + rencontre if rencontre else min((bas + haut) / 2, bas + (droit - bas) * 2 / 3)
    m = min(max(y, lo), hi)
    if rencontre and abs(m - y) > 5e-4:
        notes.append((u"Guillotine : traverse de rencontre ramenée à %.2f m du bas, pour garder deux châssis utiles et une course d'au moins %.0f cm." % (m - g["y0"], 100 * COURSE)).replace(u".", u",", 1))
    course = min(droit - (m + d), (m - d) - bas)
    if deux and g["haut"] - g["y1"] > 1e-4:
        deux = False
        notes.append(u"Guillotine : le haut n'est pas d'équerre, seul le châssis du bas coulisse.")
    c = course * min(max(ouverture, 0.0), 100.0) / 100.0
    return {"rencontre": m, "course": course, "monte": c / 2 if deux else c, "descend": c / 2 if deux else 0.0, "deux": deux}, notes


def remplir(pieces, traits, b, cle, reglages):
    """Pièces et flèches d'une guillotine dans le vide b. Rend (notes, ce que rend regler)."""
    import fenetre_plan as W
    g, _non = mesurer(b)
    r, notes = regler(g, reglages["rencontre"], reglages["deux_chassis"], reglages["ouverture"])
    x0, x1, y0, y1, m, d, j = g["x0"], g["x1"], g["y0"], g["y1"], r["rencontre"], W.VANTAIL / 2, W.JEU

    def piece(role, c, trous, za, zb, k=cle, fil=None, chassis=None, rue=None):
        p = {"role": role, "contour": c, "trous": trous, "z0": za, "z1": zb, "compartiment": k}
        for n, v in (("fil", fil), ("chassis", chassis), ("rue", rue)):
            if v is not None:
                p[n] = v
        pieces.append(p)
    J = C.decaler(b, j + W.BATTUE)
    piece("battue", b, J, W.RECUL, Z_HAUT - 0.001, rue=True)
    piece("battue", b, J, Z_HAUT + EP + 0.001, Z_BAS - 0.001, rue=False)
    V = C.decaler(b, j)
    for nom, lo, hi, z, dy in (("haut", m - d, None, Z_HAUT, -r["descend"]), ("bas", None, m + d, Z_BAS, r["monte"])):
        for c in C.bande(V, 1, lo, hi):
            c = C.deplacer(c, 0.0, dy)
            trous = C.decaler(c, W.VANTAIL)
            piece("ouvrant", c, trous, z, z + EP, chassis=nom)
            W._vitrer(lambda role, q, t, za, zb, k: piece(role, q, t, za, zb, k, chassis=nom, rue=za < z + EP / 2 if role == "parclose" else None), trous, z, EP, cle)
            p, q, s, t = C.boite(c)
            x = (p + s) / 2
            if nom == "bas" or r["deux"]:                                 # le sens : une flèche dans le vitrage
                u = 1 if nom == "bas" else -1
                l, yb = min(0.3 * (t - q), 0.35), (q + t) / 2
                traits.append(([(x, yb - u * l / 2), (x, yb + u * l / 2)], "ouverture"))
                traits.append(([(x - 0.05, yb + u * (l / 2 - 0.06)), (x, yb + u * l / 2), (x + 0.05, yb + u * (l / 2 - 0.06))], "ouverture"))
            if nom == "bas":                                              # prises sur la traverse basse, près des montants si elle est large
                for xp in ((p + (s - p) / 4, s - (s - p) / 4) if s - p > 0.70 else (x,)):
                    piece("poignee", W._plaque((xp, q + d), 0), [], z + EP, z + EP + 0.03, chassis=nom)
    haut = m + d + r["monte"]
    piece("joint", W._bloc(x0 + j + W.BATTUE + 0.001, haut - BROSSE[1], x1 - j - W.BATTUE - 0.001, haut - BROSSE[0]), [], Z_HAUT + EP + 0.0005, Z_BAS - 0.0005, rue=False)
    # coulisse : une joue de chaque côté, posée sur la face du dormant, et la lèvre qui retient le châssis ; dessous, l'appui
    z, r_ = Z_BAS + EP + 0.001, j + W.BATTUE
    for a, c, e in ((x0 - COULISSE, x0, x0 + r_), (x1, x1 + COULISSE, x1 - r_)):
        piece("coulisse", W._bloc(a, y0, c, y1), [], W.EP, z, rue=False)
        piece("coulisse", W._bloc(min(a, e), y0, max(c, e), y1), [], z, z + LEVRE, rue=False)
    piece("coulisse", W._bloc(x0 - COULISSE, y0 - COULISSE, x1 + COULISSE, y0), [], W.EP, z + LEVRE, rue=False)
    return notes, r
