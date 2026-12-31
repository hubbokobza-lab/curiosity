# -*- coding: utf-8 -*-
"""Tapis superposés : où va chacun, et dans quel ordre. Python pur ; la pose est dans gdl_tapis_ensemble.py.

    placer(v)          [{rug, x, y, angle, largeur, longueur, forme, modele, rang}] du premier posé au dernier
    monter(places, f)  les Pose empilées (tapis_plan) ; f(place) rend les réglages de calcul d'un tapis

Un ensemble vit autour de l'origine. Les décalages réglés à la main s'ajoutent à la disposition choisie.
Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import math
import random
import tapis_plan as PL

MAXI = 6                  # tapis réglables un par un
MAXI_PATCH = 24           # morceaux d'un patchwork
FACES_MAXI = 700000       # brins de tout l'ensemble, en faces ; compte avant de retirer ceux qui sont cachés dessous
LOURD = 450000             # au-delà, la fenêtre conseille de tout poser ras
DISPOSITIONS = [("pile", u"Empilés, le plus grand dessous"), ("decale", u"Décalés, en suivant"), ("eventail", u"En éventail"),
                ("patchwork", u"Patchwork, dans une emprise"), ("hasard", u"Au hasard")]


def _n(v, c, d=0.0):
    x = v.get(c)
    return d if x in (None, "") else float(x)


def placer(v):
    n = max(1, min(MAXI, int(_n(v, "nombre", 3))))
    r = max(0.0, min(0.9, _n(v, "recouvrement", 35) / 100.0))
    des = math.radians(_n(v, "desordre", 6))
    rnd = random.Random(int(_n(v, "graine", 1)) * 71 + 5)
    fiche = lambda i: {"rug": i, "modele": v.get("modele_%d" % i), "forme": v.get("forme_%d" % i) or "rectangle",
                       "largeur": _n(v, "larg_%d" % i, 1.6), "longueur": _n(v, "long_%d" % i, 2.3), "x": 0.0, "y": 0.0, "angle": 0.0}
    T = [fiche(i) for i in range(1, n + 1)]
    dis = v.get("disposition") or "pile"
    if dis == "patchwork":
        return _patchwork(v, T, r, des, rnd)
    if dis == "pile":
        T.sort(key=lambda t: -t["largeur"] * t["longueur"])
        for i, t in enumerate(T):
            if i:
                b = T[i - 1]              # peu de recouvrement voulu : le petit tapis déborde davantage du grand
                t["x"] = b["x"] + (1 if i % 2 else -1) * (1.0 - r) * 0.42 * b["largeur"] * rnd.uniform(0.7, 1.0)
                t["y"] = b["y"] + (-1 if i % 4 < 2 else 1) * (1.0 - r) * 0.30 * b["longueur"] * rnd.uniform(0.6, 1.0)
                t["angle"] = rnd.uniform(-1, 1) * des
    elif dis == "decale":
        for i, t in enumerate(T):
            if i:
                b = T[i - 1]
                t["x"] = b["x"] + 0.5 * (b["largeur"] + t["largeur"]) * (1.0 - r)
                t["y"] = (-1 if i % 2 else 1) * 0.12 * b["longueur"] * rnd.uniform(0.6, 1.2)
            t["angle"] = rnd.uniform(-1, 1) * des
    elif dis == "eventail":
        ouv = math.radians(75.0) * (1.0 - r)
        for i, t in enumerate(T):
            a = ouv * (i / float(max(1, n - 1)) - 0.5) + rnd.uniform(-0.3, 0.3) * des
            d = 0.42 * t["longueur"]      # tous partent du même pied
            t["x"], t["y"], t["angle"] = d * math.sin(a), d * math.cos(a), -a
    else:
        for i, t in enumerate(T):
            if i:
                b, a = T[rnd.randrange(i)], rnd.uniform(0, 2 * math.pi)
                t["x"] = b["x"] + 0.5 * (b["largeur"] + t["largeur"]) * (1.0 - r) * math.cos(a)
                t["y"] = b["y"] + 0.5 * (b["longueur"] + t["longueur"]) * (1.0 - r) * math.sin(a)
            t["angle"] = rnd.uniform(-1, 1) * des * 2.0
    x0, y0, x1, y1 = _boite(T)
    for t in T:                           # l'ensemble est centré, puis chacun est poussé à la main
        i = t["rug"]
        t["x"] += _n(v, "dx_%d" % i) - (x0 + x1) / 2.0
        t["y"] += _n(v, "dy_%d" % i) - (y0 + y1) / 2.0
        t["angle"] += math.radians(_n(v, "rot_%d" % i))
    # un rang choisi place le tapis à ce rang ; les autres gardent leur ordre autour
    fixes = sorted([t for t in T if _n(v, "rang_%d" % t["rug"])], key=lambda t: _n(v, "rang_%d" % t["rug"]))
    T = [t for t in T if t not in fixes]
    for t in fixes:
        T.insert(int(_n(v, "rang_%d" % t["rug"])) - 1, t)
    for k, t in enumerate(T):
        t["rang"] = k + 1
    return T


def _boite(T):
    C = []
    for t in T:
        c, s = math.cos(t["angle"]), math.sin(t["angle"])
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x, y = a * t["largeur"] / 2.0, b * t["longueur"] / 2.0
            C.append((t["x"] + c * x - s * y, t["y"] + s * x + c * y))
    return PL.boite(C)


def _patchwork(v, T, r, des, rnd):
    """Des tapis posés en rangs dans l'emprise, chacun un peu sur ses voisins."""
    L, H = max(0.5, _n(v, "emprise_l", 4.0)), max(0.5, _n(v, "emprise_h", 5.0))
    ml, mh = sum(t["largeur"] for t in T) / len(T), sum(t["longueur"] for t in T) / len(T)
    k = 1.0 - 0.6 * r
    nx, ny = max(1, int(round(L / (ml * k)))), max(1, int(round(H / (mh * k))))
    while nx * ny > MAXI_PATCH:
        nx, ny = (nx - 1, ny) if nx * mh >= ny * ml and nx > 1 else (nx, max(1, ny - 1))
    pl, ph = L / nx, H / ny
    d = 0.5 * r
    out, grille = [], {}
    for j in range(ny):
        for i in range(nx):
            autour = [grille.get((i - 1, j)), grille.get((i, j - 1))]          # jamais deux voisins du même modèle
            t = dict(rnd.choice([q for q in T if q["modele"] not in autour] or T))
            grille[(i, j)] = t["modele"]
            # l'ensemble tient dans l'emprise : un tapis du bord ne déborde que vers l'intérieur
            x0 = -L / 2 + i * pl - (d * pl * rnd.uniform(0.5, 1.0) if i else 0.0)
            x1 = -L / 2 + (i + 1) * pl + (d * pl * rnd.uniform(0.5, 1.0) if i < nx - 1 else 0.0)
            y0 = -H / 2 + j * ph - (d * ph * rnd.uniform(0.5, 1.0) if j else 0.0)
            y1 = -H / 2 + (j + 1) * ph + (d * ph * rnd.uniform(0.5, 1.0) if j < ny - 1 else 0.0)
            t.update({"largeur": x1 - x0, "longueur": y1 - y0, "x": (x0 + x1) / 2.0, "y": (y0 + y1) / 2.0, "angle": rnd.uniform(-1, 1) * des * 0.6, "rug": len(out) + 1})
            out.append(t)
    rnd.shuffle(out)
    for i, t in enumerate(out):
        t["rang"] = i + 1
    return out


def monter(places, reglages):
    """Pose empilée de chaque tapis. Les brins de tout l'ensemble restent sous FACES_MAXI."""
    R = [reglages(t) for t in places]
    n = sum(PL.compte(r)["faces"] for r in R)
    if n > FACES_MAXI:
        for r in R:
            r["poil_densite"] = PL.compte(r)["densite"] * FACES_MAXI / float(n)
    P = []
    for t, r in zip(places, R):
        p = PL.poser(r, t["x"], t["y"], t["angle"])
        p.place = t
        P.append(p)
    return PL.empiler(P)
