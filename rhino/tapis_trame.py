# -*- coding: utf-8 -*-
"""Tapis : les motifs réglables (damier, rayures, losanges, chevrons, cercles, filets). Python pur, aucun import de Rhino.

La trame est celle du mur-rideau, calculée par le même module (mur_rideau_trame) avec les mêmes réglages : suites de tailles, rythmes,
décalages, alternance de types A, B, C, qui sont ici des laines. Un motif n'est que ce qu'on peint dans une maille.
Laines : A, B, C, puis le fond (la marge, et ce qui reste autour d'un losange ou d'un cercle)."""
from __future__ import division, print_function, absolute_import
import math
import mur_rideau_trame as MT

MOTIFS = ("damier", "rayures", "losanges", "chevrons", "cercles", "filets")
FOND = 3
ECART = 0.01               # aucune maille plus étroite, en mètres, à côté d'un décalage
MAILLES_MAX = 40000
RYTHME = tuple(n + c for c in "uv" for n in ("rythme_", "proportions_", "mini_", "maxi_", "plancher_", "tirage_"))
DECALAGE = ("decalage_u", "decalage_u_libre", "decalage_v", "decalage_v_libre")
CLES = ("largeurs", "hauteurs", "marge", "permuter", "alternance", "alternance_suite", "figure", "pente", "filets", "filet_largeur", "filet_ecart") + RYTHME + DECALAGE


def divisions(r, L, cle, sens, marge):
    """Divisions d'un côté, en fractions. r["_metre"] : la longueur, en mètres, d'une unité du dessin (les suites sont écrites dans cette unité)."""
    t = [max(0.01, x * float(r.get("_metre") or 1.0)) for x in MT.tailles(r.get(cle))] or [0.25]
    return MT.travees(L, t, marge, r, sens, 1.0)[0]


def mailles(r, motif, l, h):
    """[(i, j, x0, y0, x1, y1)] en mètres, centrées sur le tapis, i en largeur et j en longueur (à l'inverse si « permuter »)."""
    if motif == "filets":
        return []
    if r.get("permuter"):
        l, h = h, l
    marge = min(max(0.0, float(r.get("marge") or 0.0)), 0.45 * min(l, h))
    PU = divisions(r, l, "largeurs", "u", marge)
    if motif == "rayures":
        PV, fu, fv = [marge / h, 1.0 - marge / h], 0.0, 0.0
    else:
        PV = divisions(r, h, "hauteurs", "v", marge)
        fu, fv = (0.0, 0.0) if motif == "chevrons" else (MT.fraction(r, "decalage_u"), MT.fraction(r, "decalage_v"))
    if (len(PU) - 1) * (len(PV) - 1) > MAILLES_MAX:
        return []
    return [(i, j, (a - 0.5) * l, (b - 0.5) * h, (c - 0.5) * l, (d - 0.5) * h) for i, j, a, b, c, d in MT.cellules(PU, PV, fu, fv, ECART / l, ECART / h)]


def figures(r, motif, l, h):
    """[(polygone, laine)] à peindre dans l'ordre, sur le fond."""
    M, out = mailles(r, motif, l, h), []
    k = min(1.0, max(0.1, float(r.get("figure") or 100) / 100.0))
    if motif == "chevrons" and M:
        # une pointe par travée : les bandes montent puis descendent. Elles commencent plus bas que le tapis et finissent plus haut
        bas, haut = min(c[3] for c in M), max(c[5] for c in M)
        cols = sorted(set((c[0], c[2], c[4]) for c in M))
        rangs = sorted(set((c[1], c[3], c[5]) for c in M))
        p = float(r.get("pente") or 0) / 100.0
        nr, monte = len(rangs), max(p * (b - a) for _i, a, b in cols)
        tours = int(math.ceil(monte / max(1e-6, haut - bas)))
        for i, a, b in cols:
            u, v = (0.0, -p * (b - a)) if i % 2 else (-p * (b - a), 0.0)
            for q in range(tours + 1):
                for j, c, d in rangs:
                    c, d = c + q * (haut - bas), d + q * (haut - bas)
                    P = _borne([(a, c + u), (b, c + v), (b, d + v), (a, d + u)], bas, haut)
                    if P:
                        out.append((P, MT.type_de(r, i, j + q * nr)))
    for i, j, x0, y0, x1, y1 in M if motif != "chevrons" else ():
        t = MT.type_de(r, i, j)
        cx, cy, a, b = (x0 + x1) / 2.0, (y0 + y1) / 2.0, k * (x1 - x0) / 2.0, k * (y1 - y0) / 2.0
        if motif == "losanges":
            P = [(cx - a, cy), (cx, cy - b), (cx + a, cy), (cx, cy + b)]
        elif motif == "cercles":
            n = 48
            P = [(cx + a * math.cos(2 * math.pi * q / n), cy + b * math.sin(2 * math.pi * q / n)) for q in range(n)]
        else:
            P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        out.append((P, t))
    return [([(y, x) for x, y in P], t) for P, t in out] if r.get("permuter") else out


def _borne(P, bas, haut):
    """Morceau d'un polygone convexe entre deux ordonnées."""
    for s, c in ((1.0, bas), (-1.0, haut)):
        Q = []
        for a, b in zip(P[-1:] + P[:-1], P):
            da, db = s * (a[1] - c), s * (b[1] - c)
            if da * db < 0:
                t = da / (da - db)
                Q.append((a[0] + t * (b[0] - a[0]), c))
            if db >= 0:
                Q.append(b)
        P = Q
        if len(P) < 3:
            return None
    return P


def bandes_filets(r):
    """Filets, du bord vers l'intérieur : [(distance au bord, largeur, laine)]."""
    d, out = max(0.0, float(r.get("marge") or 0.0)), []
    e, v = max(0.002, float(r.get("filet_largeur") or 0.02)), max(0.0, float(r.get("filet_ecart") or 0.0))
    for q in range(max(1, min(4, int(r.get("filets") or 1)))):
        out.append((d, e, 1 + q % 2))
        d += e + v
    return out


def peindre(motif):
    def f(T, _graine, r):
        if motif == "filets":
            fait = 0.0
            for d, e, c in bandes_filets(r):
                L = [dict(l=d - fait, fond=0)] if d - fait > 1e-9 else []
                T.bandes(L + [dict(l=max(e, 1.05 * T.noeud), fond=c)], fait)
                fait = d + e
            return
        for P, c in figures(r, motif, T.l, T.h):
            T.poly(P, c)
        m = float(r.get("marge") or 0.0)
        if m > 0 and T.P is not None:             # la marge suit le contour, pas la boîte
            T.bandes([dict(l=m, fond=FOND)])
    f.reglable = True
    return f


def sans_effet(r, motif):
    """Réglages sans effet pour ce modèle (None : pas un motif réglable)."""
    if motif not in MOTIFS:
        return set(CLES) | set(["autre_tirage_u", "autre_tirage_v", "aide_decalage"])
    s = set()
    if motif == "filets":
        return set(CLES) - set(["marge", "filets", "filet_largeur", "filet_ecart"]) | set(["autre_tirage_u", "autre_tirage_v", "aide_decalage"]) | (
            set(["filet_ecart"]) if int(r.get("filets") or 1) < 2 else set())
    s.update(("filets", "filet_largeur", "filet_ecart"))
    if motif not in ("losanges", "cercles"):
        s.add("figure")
    if motif != "chevrons":
        s.add("pente")
    if motif == "rayures":
        s.add("hauteurs")
    for c in "uv":
        y = r.get("rythme_" + c) or MT.REGULIER
        if motif == "rayures" and c == "v":
            s.update(n + "v" for n in ("rythme_", "proportions_", "mini_", "maxi_", "plancher_", "tirage_", "autre_tirage_"))
            continue
        s.update([] if y == MT.PROPORTIONS else ["proportions_" + c])
        s.update([] if y in (MT.ALTERNE, MT.PROGRESSIF, MT.ALEATOIRE) else ["mini_" + c, "maxi_" + c, "plancher_" + c])
        s.update([] if y == MT.ALEATOIRE else ["tirage_" + c, "autre_tirage_" + c])
        s.update([] if abs(float(r.get("decalage_" + c) or 0.0) - MT.LIBRE) < 1e-9 else ["decalage_%s_libre" % c])
    s.update(DECALAGE + ("aide_decalage",) if motif in ("rayures", "chevrons") else ())
    s.update([] if r.get("alternance") else ["alternance_suite"])
    return s


def laines_vues(r, motif):
    """Laines (rangs, à partir de 0) que le motif montre avec ces réglages."""
    if motif == "filets":
        return set([0, 1] + ([2] if int(r.get("filets") or 1) > 1 else []))
    v = set(MT.types(r))
    if motif in ("losanges", "cercles") or float(r.get("marge") or 0.0) > 0:
        v.add(FOND)
    return v
