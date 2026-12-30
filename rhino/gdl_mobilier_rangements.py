# -*- coding: utf-8 -*-
"""Rangements, miroirs et accessoires relevés sur plans cotés.

Une pièce murale a le mur au fond (y = B) et son bas à z = 0. Dessin autour de l'axe x = 0, puis calage aux cotes.
Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
from gdl_mobilier_outils import PI, ellipse, rect, grille_fermee, fiche, choix, longueur, _lisse
from gdl_mobilier_assises import BOIS, METAUX, TRESSES, ESSENCE, METAL, TRESSE
from gdl_mobilier_luminaires import METAL_J, abat, cyl, tourne, _haut
from gdl_mobilier_luminaires import METAUX as METAUX_L
from gdl_matieres import (ACIER_NOIR, ACIER_BLANC, MIROIR, VERRE, VERRE_FUME, CANNAGE, MARBRE, MARBRE_NOIR, TRAVERTIN, LAQUE_GRISE,
                          PIED_FONCE, LAITON_SATINE, INOX_SATINE as INOX, CAOUTCHOUC, CUIR)

FINITION = choix("bois", "Finition", ("noir", "Teinté noir"), ("chene", "Chêne"), ("noyer", "Noyer"), ("blanc", "Laqué blanc"), ("gris", "Laqué gris"))
FINI = dict(BOIS, blanc=ACIER_BLANC, gris=LAQUE_GRISE)


def debout(e, contour, y0, y1, mat, r=0.0015):
    """Plaque verticale : contour en (x, z), de y0 à y1."""
    return e.galette([(x, z) for x, z in contour], 0, y1 - y0, mat, r, None, lambda x, y, z: rg.Point3d(x, y1 - z, y))


# ----------------------------------------------------------------------------
# Meubles
# ----------------------------------------------------------------------------
CUBES = {"28": (0.28, 0.28, 0.28), "35": (0.35, 0.35, 0.35), "42": (0.42, 0.21, 0.42), "49": (0.49, 0.42, 0.49), "70": (0.35, 0.35, 0.70), "chaussures": (0.70, 0.21, 0.42)}
SOCLES = {"non": 0.0, "14": 0.14, "28": 0.28}


def cube_rangement(e):
    f, mat = e.v["format"], FINI[e.v["bois"]]
    A, B, H = CUBES[f]
    z0, a, t = SOCLES[e.v["socle"]], A / 2.0, 0.012
    fa = "porte" if f == "chaussures" else e.v["facade"]
    y0 = 0.014 if fa != "ouvert" else 0.0
    if z0:
        q = 0.007
        for s in (-1, 1):
            for y in (y0 + q, B - q):
                e.bloc(s * (a - q) - q, s * (a - q) + q, y - q, y + q, 0, z0, ACIER_NOIR, 0.001)
            e.bloc(s * (a - q) - q, s * (a - q) + q, y0 + 2 * q, B - 2 * q, z0 - 2 * q, z0, ACIER_NOIR, 0.001)
        for y in (y0 + q, B - q):
            e.bloc(-a + 2 * q, a - 2 * q, y - q, y + q, z0 - 2 * q, z0, ACIER_NOIR, 0.001)
    z1 = z0 + H
    for z in (z0, z1 - t):
        e.bloc(-a, a, y0, B, z, z + t, mat, 0.001)
    for s in (-1, 1):
        x = s * (a - t / 2.0)
        e.bloc(x - t / 2.0, x + t / 2.0, y0, B, z0 + t, z1 - t, mat, 0.001)
    e.bloc(-a + t, a - t, B - t, B - 0.001, z0 + t, z1 - t, mat, 0.0)
    w, j = a - t - 0.002, 0.002
    haut, bas = z1 - t - j, z0 + t + j
    n = {"70": 3, "49": 2}.get(f, 1)
    if fa == "ouvert":
        for i in range(1, n):
            z = bas + (haut - bas) * i / n
            e.bloc(-a + t, a - t, y0 + 0.006, B - t, z - t / 2.0, z + t / 2.0, mat, 0.001)
        return

    def poignee(z):
        tourne(e.tour(0, 0, [(0, 0), (0.006, 0), (0.006, 0.006), (0.011, 0.012), (0.011, 0.016), (0, 0.017)], mat, 24), 90, (1, 0, 0), (0, 0, 0)).Translate(0, y0 + 0.002, z)
    if fa == "porte":
        e.bloc(-w, w, y0 + 0.001, y0 + 0.016, bas, haut, mat, 0.001)
        poignee((bas + haut) / 2.0)
        return
    nt = {"28": 1, "35": 2, "42": 2, "49": 3, "70": 4}[f]
    k = nt if fa == "tiroirs" else 1
    pas = (haut - bas) / nt
    for i in range(k):
        zh = haut - pas * i
        e.bloc(-w, w, y0 + 0.001, y0 + 0.016, zh - pas + j, zh, mat, 0.001)
        poignee(zh - pas / 2.0)
    if k < nt:
        e.bloc(-a + t, a - t, y0 + 0.006, B - t, haut - pas - t, haut - pas, mat, 0.001)


VITRINE = {"haute": (0.705, 0.44, 1.68), "basse": (0.685, 0.44, 1.43)}


def vitrine_pieds(e):
    """Cabinet vitré à deux portes sur un piétement de bois détaché."""
    A, B, Z = VITRINE[e.v["format"]]
    mat, a = FINI[e.v["bois"]], A / 2.0
    zp = 0.55 if e.v["format"] == "haute" else 0.30
    y0, m = 0.024, 0.034
    for s in (-1, 1):
        for y in (y0 + 0.017, B - 0.017):
            e.fuseau((s * (a - 0.017), y, 0), (s * (a - 0.017), y, zp), 0.013, 0.017, mat, 18)
        e.bloc(s * (a - 0.017) - 0.011, s * (a - 0.017) + 0.011, y0 + 0.03, B - 0.03, zp - 0.045, zp - 0.005, mat)
    for y in (y0 + 0.017, B - 0.017):
        e.bloc(-a + 0.03, a - 0.03, y - 0.011, y + 0.011, zp - 0.045, zp - 0.005, mat)
    for z in (zp, Z - 0.024):
        e.bloc(-a, a, y0, B, z, z + 0.024, mat)
    for s in (-1, 1):
        for y in (y0 + m / 2.0 + 0.020, B - m / 2.0):
            e.bloc(s * (a - m / 2.0) - m / 2.0, s * (a - m / 2.0) + m / 2.0, y - m / 2.0, y + m / 2.0, zp + 0.024, Z - 0.024, mat)
        x = s * (a - 0.012)
        if e.v["portes"] == "canne":
            e.bloc(x - 0.003, x + 0.003, y0 + 0.05, B - 0.03, zp + 0.024, Z - 0.024, CANNAGE, 0.0)
        else:
            e.bloc(x - 0.002, x + 0.002, y0 + 0.05, B - 0.03, zp + 0.024, Z - 0.024, VERRE, 0.0)
    e.bloc(-a + 0.02, a - 0.02, B - 0.010, B - 0.002, zp + 0.02, Z - 0.02, mat, 0.0)
    b, h = zp + 0.027, Z - 0.027
    for s in (-1, 1):
        x0, x1 = (0.0015, a - 0.002) if s > 0 else (-a + 0.002, -0.0015)
        c = 0.030
        for u0, u1, v0, v1 in ((x0, x1, b, b + c), (x0, x1, h - c, h), (x0, x0 + c, b + c, h - c), (x1 - c, x1, b + c, h - c)):
            e.bloc(u0, u1, y0 + 0.001, y0 + 0.019, v0, v1, mat)
        if e.v["portes"] == "canne":
            e.bloc(x0 + c - 0.004, x1 - c + 0.004, y0 + 0.008, y0 + 0.012, b + c - 0.004, h - c + 0.004, CANNAGE, 0.0)
        else:                                # verre côtelé
            n = max(6, e.nb(14, 6))
            u0, u1 = x0 + c - 0.004, x1 - c + 0.004
            L = [(u0 + (u1 - u0) * i / (4.0 * n), y0 + 0.008 + 0.0022 * math.cos(PI / 2 * i)) for i in range(4 * n + 1)]
            e.galette(L + [(x, y0 + 0.014) for x, _y in L[::-1]], b + c - 0.004, h - c + 0.004, VERRE, 0.0, None, None, True)
        e.globe(s * 0.017, y0 - 0.012, (b + h) / 2.0, 0.011, LAITON_SATINE, 12)
        e.tube([(s * 0.017, y0 - 0.008, (b + h) / 2.0), (s * 0.017, y0 + 0.004, (b + h) / 2.0)], 0.004, LAITON_SATINE, 8)
    for i in (1, 2, 3):
        z = b + (h - b) * i / 4.0
        e.bloc(-a + 0.04, a - 0.04, y0 + 0.06, B - 0.012, z - 0.009, z + 0.009, mat)


CROISSANT = {"173": (1.50, 0.44, 1.73), "60": (1.50, 0.45, 0.60)}


def bibliotheque_croissant(e):
    """Tablettes droites tenues par deux joues en quart de rond."""
    f = e.v["format"]
    A, B, Z = CROISSANT[f]
    mat, a, ep = BOIS[e.v["bois"]], A / 2.0, 0.055
    n = e.nb(14, 6)
    R = B
    for s in (-1, 1):
        C = [(s * (a - R + R * math.cos(PI / 2 * i / n)), R * math.sin(PI / 2 * i / n)) for i in range(n + 1)]
        D_ = [(s * (a - R + (R - ep) * math.cos(PI / 2 * i / n)), (R - ep) * math.sin(PI / 2 * i / n)) for i in range(n + 1)]
        P = C + D_[::-1]
        if s < 0:
            P = P[::-1]
        e.galette(P, 0, Z, mat, 0.002, None, None, True)
    q = ep * 0.5
    T = [(a - q, 0.012)] + [(a - R + (R - q) * math.cos(PI / 2 * i / n), max(0.012, (R - q) * math.sin(PI / 2 * i / n))) for i in range(1, n + 1)]
    T = T + [(-x, y) for x, y in T[::-1]]
    k = 5 if f == "173" else 2
    for i in range(k):
        z = 0.14 + (Z - 0.05 - 0.14) * i / (k - 1.0)
        e.galette(T, z - 0.0125, z + 0.0125, mat, 0.0015)
    if e.v["dos"] == "oui":
        e.bloc(-a + R, a - R, B - 0.012, B, 0.10, Z - 0.02, mat)


HB = {"2": 0.583, "3": 0.957, "4": 1.331, "5": 1.705}


def etagere_batons(e):
    """Montants et traverses de bois carré qui se croisent et dépassent, tablettes posées."""
    nc, nr = int(e.v["travees"]), int(e.v["niveaux"])
    mat = BOIS[e.v["bois"]]
    tab = mat if e.v["tablettes"] == "bois" else {"noir": ACIER_NOIR, "blanc": ACIER_BLANC}[e.v["tablettes"]]
    A, B, Z = (0.734 if nc == 1 else 0.734 + 0.611 * (nc - 1)), 0.501, HB[e.v["niveaux"]]
    a, c = A / 2.0, 0.028
    X = [-a + 0.075 + (A - 0.15) * i / float(nc) for i in range(nc + 1)]
    Y = (0.060, B - 0.060)
    zs = [0.135 + 0.374 * i for i in range(nr)]
    for x in X:
        for y in Y:
            e.bloc(x - c / 2.0, x + c / 2.0, y - c / 2.0, y + c / 2.0, 0, Z, mat, 0.004)
            for z in zs:
                e.tube([(x - 0.012, y - (0.030 if y < 0.2 else -0.030) * 0.5, z + 0.004), (x + 0.012, y - (0.030 if y < 0.2 else -0.030) * 0.5, z + 0.004)], 0.004, ACIER_NOIR, 6) if e.fin and nc == 1 else None
    for z in zs:
        for y in Y:
            d = c * (1 if y > 0.2 else -1)
            e.bloc(-a, a, y - d - c / 2.0, y - d + c / 2.0, z - c, z, mat, 0.004)
        for x in X:
            e.bloc(x + c / 2.0, x + c * 1.5, 0, B, z - 2 * c, z - c, mat, 0.004)
        e.bloc(X[0] + c * 0.6, X[-1] - c * 0.6, Y[0] - c * 0.4, Y[1] + c * 0.4, z, z + 0.012, tab, 0.0015)


ACIERS = {"155": (1.55, 0.424), "94": (0.94, 0.37), "185": (1.85, 0.37)}
HZ = {"155": {"bas": 0.70, "moyen": 1.14, "haut": 1.58}, "94": {"bas": 0.68, "moyen": 0.68, "haut": 1.42}, "185": {"bas": 0.68, "moyen": 0.68, "haut": 1.42}}


def etagere_acier(e):
    """Étagère démontable : montants de tube, plateaux d'acier plié, croix aux flancs."""
    f, m = e.v["format"], METAUX[e.v["acier"]]
    A, B = ACIERS[f]
    H = e.v["hauteur"]
    Z = HZ[f][H]
    tab = m if e.v["plateaux"] == "acier" else BOIS[e.v["plateaux"]]
    a, r = A / 2.0, 0.008
    X = [-a + 0.012, a - 0.012] if f != "185" else [-a + 0.012, 0.0, a - 0.012]
    n = {0.70: 2, 1.14: 3, 1.58: 4, 0.68: 2, 1.42: 4}[Z]
    zs = [Z - 0.042 - i * (0.44 if f == "155" else 0.37 if n > 2 else 0.40) for i in range(n)]
    for x in X:
        for y in (0.012, B - 0.012):
            e.tube([(x, y, 0.006), (x, y, Z)], r, m, 14)
            cyl(e, x, y, 0.012, 0, 0.010, m, 20)
        for z in zs:
            e.tube([(x, 0.012, z + 0.016), (x, B - 0.012, z + 0.016)], 0.005, m, 8)
        for i in range(n - 1):
            if i % 2 == 0 or n == 2 or (n == 3 and i == 1):
                if n == 3 and i == 0:
                    continue
                e.tube([(x, 0.012, zs[i + 1] + 0.02), (x, B - 0.012, zs[i] + 0.012)], 0.004, m, 8)
    for x0, x1 in zip(X, X[1:]):
        for z in zs:
            e.bloc(x0 + 0.010, x1 - 0.010, 0.012, B - 0.012, z, z + (0.030 if tab == m else 0.020), tab, 0.002)


# ----------------------------------------------------------------------------
# Au mur
# ----------------------------------------------------------------------------
RIVE = {"51": 0.51, "79": 0.79, "118": 1.18, "150": 1.50}


def tablette_rive(e):
    """Tablette ou barre de mur ceinte d'un bandeau aux angles ronds, avec ou sans patères."""
    A = RIVE[e.v["format"]]
    barre = e.v["usage"] == "barre"
    B = 0.11 if barre else (0.13 if A < 0.6 else 0.204)
    mat, m, a = BOIS[e.v["bois"]], LAITON_SATINE, A / 2.0
    R, t, H = min(B - 0.012, 0.11), 0.009, 0.08
    n = e.nb(12, 5)

    def bord(d):
        q = R - d
        P = [(-a + d, B), (-a + d, R)] + [(-a + R - q * math.cos(PI / 2 * i / n), R - q * math.sin(PI / 2 * i / n)) for i in range(1, n + 1)]
        return P + [(-x, y) for x, y in P[::-1]]
    D_, I = bord(0.0), bord(t)
    e.galette((D_ + I[::-1]), 0, H, mat, 0.0012, None, None, True)
    e.bloc(-a + t, a - t, B - t, B, 0, H, mat, 0.001)
    if barre:
        e.bloc(-t / 2.0, t / 2.0, t, B - t, 0, H, mat, 0.001)
    else:
        e.galette(I, H - 0.026, H - 0.016, mat, 0.0)
    if barre or e.v["pateres"] == "oui":
        k = max(2, int(round((A - 0.12) / 0.08)))
        for i in range(k):
            x = -a + 0.085 + (A - 0.17) * i / (k - 1.0)
            y = B - t
            tourne(e.tour(0, 0, [(0, 0), (0.005, 0), (0.005, 0.014), (0.010, 0.022), (0.010, 0.026), (0, 0.027)], m, 20), 90, (1, 0, 0), (0, 0, 0)).Translate(x, y + 0.001, 0.028)


def panier_mural(e):
    """Tablette murale en corbeille de fil d'acier."""
    A, B, Z = e.A, e.B, e.Z
    m, a, r = METAUX[e.v["acier"]], A / 2.0, 0.003
    n = e.nb(8, 4)
    R = 0.10

    def plan(k):
        P = [(-a * k, B - r), (-a * k, R)] + [(-a * k + R - R * math.cos(PI / 2 * i / n), R - (R - r) * math.sin(PI / 2 * i / n)) for i in range(1, n + 1)]
        return P + [(-x, y) for x, y in P[::-1]]
    e.tube([(x, y, Z - r) for x, y in plan(0.992)], r, m, 8)
    e.tube([(-a + r, B - r, Z - r), (a - r, B - r, Z - r)], r, m, 8)
    nb = 9
    for i in range(nb):
        x = (-a + r) + (A - 2 * r) * i / (nb - 1.0)
        y = 0.004 if abs(x) < a - R else R - math.sqrt(max(0.0, R * R - (abs(x) - a + R) ** 2)) + 0.003
        xb = x * 0.62
        c = 0.10
        P = [(x, y, Z - r), (x, y, c)] + [(xb + (x - xb) * math.cos(PI / 2 * j / n) , y + 0.045 * (1 - math.cos(PI / 2 * j / n)), c - (c - r) * math.sin(PI / 2 * j / n)) for j in range(1, n + 1)] + [(xb, B - r, r)]
        e.tube(P, r * 0.8, m, 6)
        e.tube([(xb, B - r, r), (xb, B - r, Z - r)], r * 0.8, m, 6) if i in (0, nb - 1) else None
    e.tube([(-a * 0.61, B - r, r), (a * 0.61, B - r, r)], r, m, 8)
    if e.v["fond"] == "oui":
        e.galette([(x, y) for x, y in ellipse(0, B / 2.0 + 0.012, a * 0.60, B / 2.0 - 0.030, e.pair(40, 16), 4.0)], 0.007, 0.013, m, 0.001)


PATERES = {"grande": (0.37, 0.048, 0.24), "petite": (0.19, 0.048, 0.07)}


def patere_boules(e):
    f, m = e.v["format"], METAUX_L[e.v["acier"]]
    A, B, Z = PATERES[f]
    r = 0.024
    P = [(-0.161, 0.120), (0.161, 0.120), (-0.055, 0.216), (-0.055, 0.070), (0.055, 0.170), (0.055, 0.024)] if f == "grande" else [(-0.071, 0.024), (0.0, 0.046), (0.071, 0.024)]
    for x, z in P:
        tourne(e.tour(0, 0, [(0, 0), (0.007, 0), (0.007, 0.018), (0.018, 0.024), (0.024, 0.030), (0.022, 0.040), (0, 0.048)], m, 32), 90, (1, 0, 0), (0, 0, 0)).Translate(x, B, z)
    y = B - 0.006
    T = [((-0.161, 0.120), (0.161, 0.120)), ((-0.055, 0.216), (-0.055, 0.070)), ((0.055, 0.170), (0.055, 0.024))] if f == "grande" else [((-0.071, 0.024), (0.071, 0.024)), ((0, 0.046), (0, 0.024))]
    for p, q in T:
        e.tube([(p[0], y, p[1]), (q[0], y, q[1])], 0.005, m, 10)


def portemanteau(e):
    """Deux tubes sur un disque, des boules au bout de courtes traverses."""
    A, Z = e.A, e.Z
    m, p = METAUX[e.v["acier"]], {"noir": MARBRE_NOIR, "blanc": MARBRE, "acier": METAUX[e.v["acier"]]}[e.v["socle"]]
    c, r = A / 2.0, 0.009
    e.tour(0, c, [(0, 0), (c - 0.002, 0), (c, 0.003), (c, 0.017), (c - 0.003, 0.020), (0, 0.020)], p, 72)
    for x, zt, H in ((-0.055, Z, ((0, Z - 0.075), (1, Z - 0.21))), (0.055, Z - 0.11, ((1, Z - 0.17), (0, Z - 0.32)))):
        e.tube([(x, c, 0.018), (x, c, zt - 0.03)], r, m, 16)
        e.globe(x, c, zt - 0.022, 0.022, m, 14)
        for g, z in H:
            u, v = (1, 0) if g == 0 else (0, 1)
            L = 0.115
            xa = x + (0.0 if g else (-0.02 if x < 0 else 0.02))
            e.tube([(xa - L * u, c - L * v, z), (xa + L * u, c + L * v, z)], 0.006, m, 10)
            for s in (-1, 1):
                e.globe(xa + s * L * u, c + s * L * v, z, 0.020, m, 12)


# ----------------------------------------------------------------------------
# Miroirs
# ----------------------------------------------------------------------------
GLACES = {"rond110": (1.10, 0.021, 1.10), "rond60": (0.58, 0.021, 0.58), "rectangle": (0.534, 0.021, 1.584), "ovale": (0.40, 0.035, 1.30), "arche": (0.45, 0.016, 1.593), "bain": (0.50, 0.035, 0.70)}


def _forme(f, A, Z, d, n):
    """Contour (x, z) du miroir, en retrait de d."""
    a = A / 2.0
    if f.startswith("rond"):
        return ellipse(0, Z / 2.0, a - d, Z / 2.0 - d, 4 * n)
    if f == "ovale":
        return rect(-a + d, a - d, d, Z - d, a - d - 0.0005, n)
    if f == "arche":
        r = a - d
        return [(-r, d), (r, d)] + [(r * math.cos(PI * i / (2.0 * n)), Z - a + r * math.sin(PI * i / (2.0 * n))) for i in range(2 * n + 1)]
    return rect(-a + d, a - d, d, Z - d, (0.075 if f == "rectangle" else 0.020) - min(d, 0.012), n)


def miroir_mural(e):
    f = e.v["format"]
    A, B, Z = GLACES[f]
    m = METAUX_L[e.v["acier"]]
    n = e.nb(16, 5)
    tube = f in ("rond110", "rond60", "rectangle")
    debout(e, _forme(f, A, Z, 0.020 if tube else 0.003, n), B * 0.35, B * 0.35 + 0.004, MIROIR, 0.0)
    if tube:                                 # tube détaché autour de la glace, quatre attaches
        r = B / 2.0 - 0.003
        P = _forme(f, A, Z, r, n)
        e.tube([(x, r, z) for x, z in P], r, m, 10, True)
        for x, z in ((-A / 2.0 + 0.016, Z / 2.0), (A / 2.0 - 0.016, Z / 2.0), (0, 0.016), (0, Z - 0.016)):
            e.bloc(x - 0.010, x + 0.010, 0.004, B, z - 0.010, z + 0.010, m, 0.001)
        debout(e, _forme(f, A, Z, 0.024, n), B * 0.35 + 0.004, B - 0.002, ACIER_NOIR, 0.0)
    else:
        G, H = _forme(f, A, Z, 0.0, n), _forme(f, A, Z, 0.0045, n)
        an = [[rg.Point3d(x, y, z) for x, z in L] for L, y in ((G, B), (G, 0.0), (H, 0.0), (H, B))]
        g = grille_fermee(an)
        g.Unweld(math.radians(35), True)
        e.pose(g, m)
        debout(e, _forme(f, A, Z, 0.004, n), B * 0.35 + 0.004, B - 0.001, ACIER_NOIR, 0.0)


GLACE_SOL = {"poignee": (0.60, 0.035, 1.76), "chevalet": (0.42, 0.20, 1.73)}


def miroir_sol(e):
    f, m = e.v["format"], METAUX_L[e.v["acier"]]
    A, B, Z = GLACE_SOL[f]
    a, n = A / 2.0, e.nb(10, 4)
    if f == "poignee":
        h = 1.70
        C = rect(-a, a, 0.006, h, 0.03, n)
        e.tube([(x * (1 - 0.008 / a), B / 2.0, 0.006 + 0.008 + (z - 0.006) * (h - 0.022) / (h - 0.006)) for x, z in C], 0.008, m, 10, True)
        debout(e, rect(-a + 0.006, a - 0.006, 0.014, h - 0.008, 0.026, n), B * 0.35, B * 0.35 + 0.005, MIROIR, 0.0)
        debout(e, rect(-a + 0.006, a - 0.006, 0.014, h - 0.008, 0.026, n), B * 0.35 + 0.005, B - 0.003, ACIER_NOIR, 0.0)
        e.tube([(-0.085 * math.cos(PI * i / 10.0), B / 2.0, h - 0.010 + 0.064 * math.sin(PI * i / 10.0)) for i in range(11)], 0.006, CUIR, 10)
        for s in (-1, 1):
            e.bloc(s * 0.2 - 0.02, s * 0.2 + 0.02, 0, B, 0, 0.012, CAOUTCHOUC, 0.001)
    else:                                    # glace cintrée en appui, tablette pliée en triangle au dos
        debout(e, rect(-a + 0.012, a - 0.012, 0.012, Z - 0.012, 0.040, n), 0.004, 0.009, MIROIR, 0.0)
        debout(e, rect(-a + 0.012, a - 0.012, 0.012, Z - 0.012, 0.040, n), 0.009, 0.013, ACIER_NOIR, 0.0)
        e.tube([(x, 0.008, z) for x, z in rect(-a + 0.007, a - 0.007, 0.007, Z - 0.007, 0.045, n)], 0.007, m, 10, True)
        for z in (0.007, Z - 0.007):
            e.fer([((-a + 0.05, 0.008, z), 0, 0), ((0, B + 0.018, z), 0.05, 0.55), ((a - 0.05, 0.008, z), 0, 0)], 0.007, m)
        e.tube([(0, B - 0.028, 0.007), (0, B - 0.028, Z - 0.007)], 0.007, m, 10)


OMBRE = {"grand": (0.58, 0.186, 0.58), "moyen": (0.39, 0.12, 0.39), "petit": (0.19, 0.06, 0.19)}


def miroir_ombre(e):
    """Disque de miroir décollé du mur sur des gradins de plus en plus petits."""
    A, B, Z = OMBRE[e.v["format"]]
    r, c = A / 2.0, {"laiton": LAITON_SATINE, "noir": ACIER_NOIR, "blanc": ACIER_BLANC}[e.v["corps"]]
    P = [(0.0, 0.0), (0.45 * r, 0.0), (0.45 * r, 0.24 * B), (0.62 * r, 0.26 * B), (0.62 * r, 0.44 * B), (0.80 * r, 0.47 * B), (0.80 * r, 0.62 * B), (r, 0.66 * B), (r, 0.98 * B), (0.985 * r, B - 0.003), (0.0, B - 0.003)]
    tourne(e.tour(0, 0, P, c, 72), 90, (1, 0, 0), (0, 0, 0)).Translate(0, B, r)
    tourne(e.tour(0, 0, [(0, B - 0.004), (0.98 * r, B - 0.004), (0.98 * r, B), (0, B)], MIROIR, 72), 90, (1, 0, 0), (0, 0, 0)).Translate(0, B, r)


def miroir_table(e):
    """Petit miroir rond pivotant dans un bloc de marbre."""
    A, B, Z = e.A, e.B, e.Z
    p = {"blanc": MARBRE, "noir": MARBRE_NOIR, "travertin": TRAVERTIN}[e.v["pierre"]]
    r, a = 0.104, A / 2.0 - 0.006
    zc = Z - r
    n = e.nb(18, 7)
    R = r + 0.006
    w0 = math.asin(min(1.0, (zc - 0.160) / R)) if zc > 0.160 else 0.0
    g = [(R * math.cos(PI + w0 + (PI - 2 * w0) * i / n), zc + R * math.sin(PI + w0 + (PI - 2 * w0) * i / n)) for i in range(n + 1)]
    H = [(-a, g[0][1])] + g + [(a, g[-1][1])]
    e.galette([(x, 0.0) for x, _z in H] + H[::-1], 0.002, B - 0.002, p, 0.0, None, lambda x, y, z: rg.Point3d(x, B - z, y), True)
    tourne(e.tour(0, 0, [(0, 0), (r, 0), (r, 0.010), (0, 0.010)], LAITON_SATINE, 72), 90, (1, 0, 0), (0, 0, 0)).Translate(0, B / 2.0 + 0.005, zc)
    for s in (-1, 1):
        y = B / 2.0 - 0.005 if s < 0 else B / 2.0 + 0.006
        tourne(e.tour(0, 0, [(0, 0), (r - 0.003, 0), (r - 0.003, 0.0012), (0, 0.0012)], MIROIR, 72), 90, (1, 0, 0), (0, 0, 0)).Translate(0, y, zc)
        e.tube([(s * (r - 0.004), B / 2.0, zc - 0.004), (s * A / 2.0, B / 2.0, zc - 0.004)], 0.007, LAITON_SATINE, 14)
    e.bloc(-0.03, 0.03, 0.0, B, 0.0, 0.002, CAOUTCHOUC, 0.0)


# ----------------------------------------------------------------------------
# Accessoires
# ----------------------------------------------------------------------------
SERVIETTES = {"echelle": (0.60, 0.040, 1.77), "barre": (0.60, 0.07, 0.04)}


def porte_serviettes(e):
    f, m = e.v["format"], METAUX_L[e.v["acier"]]
    A, B, Z = SERVIETTES[f]
    a = A / 2.0
    if f == "barre":
        r = 0.012
        e.fer([((-a + 0.03, B, Z / 2.0), 0, 0), ((-a + r, 0.02, Z / 2.0), 0.02, 0.55), ((a - r, 0.02, Z / 2.0), 0.02, 0.55), ((a - 0.03, B, Z / 2.0), 0, 0)], r, m, 14)
        for s in (-1, 1):
            tourne(cyl(e, 0, 0, 0.02, 0, 0.008, m, 32), 90, (1, 0, 0), (0, 0, 0)).Translate(s * (a - 0.03), B, Z / 2.0)
        return
    h, r = 1.70, 0.012
    y = B / 2.0
    e.tube([(x, y, z) for x, z in rect(-a + r, a - r, r + 0.006, h - r, 0.05, e.nb(8, 4))], r, m, 14, True)
    for z in (0.40, 0.66, 0.92, 1.18, 1.42):
        e.tube([(-a + r, y, z), (a - r, y, z)], 0.008, m, 12)
    e.tube([(-0.075 * math.cos(PI * i / 10.0), y, h - 0.012 + 0.074 * math.sin(PI * i / 10.0)) for i in range(11)], 0.007, CUIR, 10)
    for s in (-1, 1):
        e.bloc(s * (a - 0.09) - 0.02, s * (a - 0.09) + 0.02, 0, B, 0, 0.012, CAOUTCHOUC, 0.001)


POUBELLE = {"4": (0.245, 0.310, 0.350), "7": (0.245, 0.310, 0.390), "11": (0.270, 0.345, 0.460), "20": (0.305, 0.367, 0.630), "30": (0.340, 0.410, 0.690)}


def poubelle_pedale(e):
    A, B, Z = POUBELLE[e.v["format"]]
    m = METAUX_L[e.v["acier"]] if e.v["acier"] != "inox" else INOX
    r = A / 2.0
    c = B - r
    zb = 0.050
    e.tour(0, c, [(0, 0.004), (r - 0.045, 0.004), (r - 0.015, 0.016), (r, 0.045), (r, zb)] + [(r, Z - 0.050), (0, Z - 0.050)], m, 72, 30)
    e.tour(0, c, [(0, Z - 0.048), (r, Z - 0.048), (r, Z - 0.014), (r - 0.004, Z - 0.009), (r * 0.6, Z - 0.002), (0, Z)], m, 72, 30)
    cyl(e, 0, c, r - 0.05, 0, 0.006, CAOUTCHOUC, 40)
    e.bloc(-0.011, 0.011, 0.012, c - r + 0.03, 0.040, 0.047, INOX, 0.001)
    e.bloc(-0.035, 0.035, 0.0, 0.034, 0.045, 0.055, CAOUTCHOUC, 0.003)


def porte_revues(e):
    """Deux feuilles d'acier en V coincées entre deux montants de marbre."""
    A, B, Z = e.A, e.B, e.Z
    m = METAUX_L[e.v["acier"]]
    p = {"blanc": MARBRE, "noir": MARBRE_NOIR, "travertin": TRAVERTIN}[e.v["pierre"]]
    a = A / 2.0
    yb, zb = 0.085, 0.085
    e.latte((0, yb, zb), (0, 0.003, Z - 0.001), A, 0.003, m, (0, 1, 0), 0.0, 9.0)
    e.latte((0, yb, zb), (0, B - 0.001, 0.170), A, 0.003, m, (0, 0, 1), 0.0, 9.0)
    for s in (-1, 1):
        x = s * (a - 0.055)
        for y0, y1, h in ((0.010, yb - 0.004, 0.145), (yb + 0.006, 0.225, 0.080)):
            e.bloc(x - 0.015, x + 0.015, y0, y1, 0, h if y0 > 0.05 else 0.088, p, 0.002)
        e.bloc(x - 0.0149, x + 0.0149, yb - 0.010, yb + 0.012, 0, 0.075, p, 0.0)


def corbeille_rubans(e):
    """Corbeille ovale de lames d'acier repliées sur le bord."""
    A, B, Z = e.A, e.B, e.Z
    m = METAUX[e.v["acier"]]
    n = 56 if e.fin else 24
    R0 = (B - 0.05) / 2.0
    L = A - B

    def pt(t, r):                            # contour en stade, t de 0 à 1
        per = 2 * L + 2 * PI * R0
        s = t * per
        if s < L:
            return -L / 2.0 + s, -r
        s -= L
        if s < PI * R0:
            w = -PI / 2 + s / R0
            return L / 2.0 + r * math.cos(w), r * math.sin(w)
        s -= PI * R0
        if s < L:
            return L / 2.0 - s, r
        w = PI / 2 + (s - L) / R0
        return -L / 2.0 + r * math.cos(w), r * math.sin(w)
    prof = [(0.148, 0.004), (0.156, 0.10), (0.164, 0.20), (0.172, 0.262), (0.184, 0.291), (B / 2.0, Z - 0.002)]
    for i in range(n):
        P, Q = [], []
        for r, z in prof:
            x, y = pt(i / float(n), r)
            P.append((x, B / 2.0 + y, z))
        x0, y0 = pt(i / float(n), 0.1)
        x1, y1 = pt(i / float(n), 0.2)
        e.saucisse(P, 0.011, 0.0025, m, 8, 5.0, (x1 - x0 + 1e-6, y1 - y0, 0.001), 0.0)
    e.galette([(x, B / 2.0 + y) for x, y in [pt(i / 48.0, 0.150) for i in range(48)]], 0.0, 0.006, m, 0.0)


ECHASSE = {"vase60": (0.30, 0.30, 0.60), "vase44": (0.22, 0.22, 0.44), "vase28": (0.15, 0.15, 0.28), "coupe29": (0.29, 0.29, 0.14), "coupe15": (0.155, 0.155, 0.14), "photophore": (0.30, 0.30, 0.17)}


def vase_echasses(e):
    """Verre soufflé tenu par quatre montants de laiton."""
    f = e.v["format"]
    A, _b, Z = ECHASSE[f]
    r, g = A / 2.0, 0.0035
    v = {"fume": VERRE_FUME, "clair": VERRE}[e.v["verre"]]
    R = r - 2 * g
    if f.startswith("vase"):
        zp, zc = 0.145 * Z, 0.385 * Z
        n = e.nb(10, 5)
        P = [(0.0, zp)] + [(R * math.sin(PI / 2 * i / n), zp + (zc - zp) * (1 - math.cos(PI / 2 * i / n))) for i in range(1, n + 1)] + [(R * 0.70, Z)]
        zt = 0.43 * Z
    elif f == "photophore":
        zp, zc, zt = 0.040, 0.085, 0.120
        n = e.nb(10, 5)
        P = [(0.0, zp)] + [(R * 0.55 + R * 0.45 * math.sin(PI / 2 * i / n), zp + 0.045 * (1 - math.cos(PI / 2 * i / n))) for i in range(0, n + 1)] + [(R, 0.115), (R * 0.93, 0.145), (R * 0.80, 0.163), (R * 0.60, Z)]
    else:
        zp = 0.035
        n = e.nb(10, 5)
        P = [(0.0, zp)] + [(R * math.sin(PI / 2 * i / n), zp + 0.070 * (1 - math.cos(PI / 2 * i / n))) for i in range(1, n + 1)] + [(R, Z)]
        zt = 0.115
    ep = 0.0025
    dedans = [(max(0.0, q - ep), z + (ep if q < R * 0.6 and i < 6 else 0)) for i, (q, z) in enumerate(P)]
    e.tour(0, 0, P + [(q, z) for q, z in dedans[::-1][:-1]] + [(0.0, zp + ep)], v, 56, 40)
    for i in range(4):
        w = PI / 2 * i
        e.tube([((r - g) * math.cos(w), (r - g) * math.sin(w), 0), ((r - g) * math.cos(w), (r - g) * math.sin(w), zt)], g, LAITON_SATINE, 12)
    for w in (0, PI / 2):
        e.tube([(-(r - g) * math.cos(w), -(r - g) * math.sin(w), zp - g), ((r - g) * math.cos(w), (r - g) * math.sin(w), zp - g)], g, LAITON_SATINE, 10)


JARDIN = {"95": (0.375, 0.375, 0.946), "65": (0.325, 0.325, 0.653), "45": (0.435, 0.435, 0.453), "36": (0.320, 0.320, 0.357)}


def jardiniere_tressee(e):
    A, _b, Z = JARDIN[e.v["format"]]
    t, m, r = TRESSES[e.v["tresse"]], METAUX[e.v["acier"]], A / 2.0
    h = {"95": 0.27, "65": 0.245, "45": 0.25, "36": 0.20}[e.v["format"]]
    z0 = Z - h
    q = r - 0.014
    e.tour(0, 0, [(0, z0), (q - 0.004, z0), (q, z0 + 0.004), (q, Z - 0.003), (q - 0.003, Z), (q - 0.012, Z), (q - 0.014, Z - 0.003), (q - 0.014, z0 + 0.03), (0, z0 + 0.03)], t, 64)
    for i in range(4):
        w = PI / 2 * i
        c, s = math.cos(w), math.sin(w)
        e.tube([((r - 0.007) * c, (r - 0.007) * s, 0), ((r - 0.007) * c, (r - 0.007) * s, Z - 0.02)], 0.007, m, 12)
    for w in (0, PI / 2):
        e.tube([(-(r - 0.007) * math.cos(w), -(r - 0.007) * math.sin(w), z0 - 0.006), ((r - 0.007) * math.cos(w), (r - 0.007) * math.sin(w), z0 - 0.006)], 0.006, m, 10)


def _r(nom, fn, taille, params, dims=None, famille="Rangements"):
    return fiche(nom, famille, fn, taille, params, dims, True)


def _cube(v):
    A, B, H = CUBES[v["format"]]
    return A, B, H + SOCLES[v["socle"]]


PIERRE = choix("pierre", "Marbre", ("blanc", "Blanc"), ("noir", "Noir"), ("travertin", "Travertin"))
PIECES = {
    "cube_rangement": _r("Cube de rangement", cube_rangement, (0.35, 0.35, 0.35), [
        choix("format", "Format", ("35", "35 × 35 cm"), ("28", "28 × 28 cm"), ("42", "42 × 42, prof. 21"), ("49", "49 × 49, prof. 42"), ("70", "35 × 70 cm"), ("chaussures", "Meuble à chaussures, 70 × 42")),
        choix("facade", "Façade", ("ouvert", "Ouvert"), ("porte", "Porte"), ("tiroir", "Un tiroir"), ("tiroirs", "Tiroirs")), choix("socle", "Piétement", ("non", "Sans"), ("14", "14 cm"), ("28", "28 cm")), FINITION], _cube),
    "vitrine_pieds": _r("Vitrine à deux portes sur pieds", vitrine_pieds, (0.705, 0.44, 1.68), [choix("format", "Format", ("haute", "168 cm"), ("basse", "143 cm")), choix("portes", "Portes", ("verre", "Verre côtelé"), ("canne", "Cannage")), FINITION], _haut(VITRINE)),
    "bibliotheque_croissant": _r("Bibliothèque à joues arrondies", bibliotheque_croissant, (1.50, 0.44, 1.73), [choix("format", "Hauteur", ("173", "173 cm"), ("60", "60 cm")), choix("dos", "Fond", ("non", "Ouvert"), ("oui", "Plein")), ESSENCE], _haut(CROISSANT)),
    "etagere_batons": _r("Étagère à montants croisés", etagere_batons, (0.734, 0.501, 0.957), [
        choix("travees", "Travées", ("1", "Une"), ("2", "Deux"), ("3", "Trois")), choix("niveaux", "Niveaux", ("3", "Trois"), ("2", "Deux"), ("4", "Quatre"), ("5", "Cinq")), choix("tablettes", "Tablettes", ("bois", "Bois"), ("noir", "Noires"), ("blanc", "Blanches")), ESSENCE],
        lambda v: (0.734 + 0.611 * (int(v["travees"]) - 1), 0.501, HB[v["niveaux"]])),
    "etagere_acier": _r("Étagère démontable en acier", etagere_acier, (1.55, 0.424, 1.14), [
        choix("format", "Largeur", ("155", "155 cm"), ("94", "94 cm"), ("185", "185 cm")), choix("hauteur", "Hauteur", ("moyen", "Moyenne"), ("bas", "Basse"), ("haut", "Haute")), choix("plateaux", "Plateaux", ("acier", "Acier"), ("chene", "Chêne"), ("noyer", "Noyer")), METAL],
        lambda v: ACIERS[v["format"]] + (HZ[v["format"]][v["hauteur"]],)),
    "tablette_rive": _r("Tablette murale à bandeau", tablette_rive, (0.79, 0.204, 0.08), [
        choix("format", "Largeur", ("79", "79 cm"), ("51", "51 cm"), ("118", "118 cm"), ("150", "150 cm")), choix("usage", "Usage", ("tablette", "Tablette"), ("barre", "Barre à patères")), choix("pateres", "Patères sous la tablette", ("non", "Non"), ("oui", "Oui")), ESSENCE],
        lambda v: (RIVE[v["format"]], 0.11 if v["usage"] == "barre" else (0.13 if RIVE[v["format"]] < 0.6 else 0.204), 0.08)),
    "panier_mural": _r("Tablette murale en fil d'acier", panier_mural, (0.39, 0.16, 0.34), [choix("fond", "Plateau", ("oui", "Oui"), ("non", "Non")), METAL]),
    "patere_boules": _r("Patère murale à boules", patere_boules, (0.37, 0.048, 0.24), [choix("format", "Format", ("grande", "Six têtes"), ("petite", "Trois têtes")), METAL], _haut(PATERES)),
    "portemanteau": _r("Portemanteau sur pied", portemanteau, (0.40, 0.40, 1.76), [choix("socle", "Socle", ("noir", "Marbre noir"), ("blanc", "Marbre blanc"), ("acier", "Acier")), METAL]),
    "miroir_mural": _r("Miroir mural", miroir_mural, (1.10, 0.021, 1.10), [
        choix("format", "Format", ("rond110", "Rond, Ø 110"), ("rond60", "Rond, Ø 58"), ("rectangle", "Rectangle, 53 × 158"), ("ovale", "Oblong, 40 × 130"), ("arche", "Arche, 45 × 159"), ("bain", "Salle de bains, 50 × 70")), METAL_J], _haut(GLACES), "Miroirs"),
    "miroir_sol": _r("Miroir à poser au sol", miroir_sol, (0.60, 0.035, 1.76), [choix("format", "Format", ("poignee", "À sangle, 60 × 176"), ("chevalet", "À dos coudé, 42 × 173")), METAL], _haut(GLACE_SOL), "Miroirs"),
    "miroir_ombre": _r("Miroir rond à gradins", miroir_ombre, (0.58, 0.186, 0.58), [choix("format", "Format", ("grand", "Ø 58"), ("moyen", "Ø 39"), ("petit", "Ø 19")), choix("corps", "Corps", ("laiton", "Laiton"), ("noir", "Noir"), ("blanc", "Blanc"))], _haut(OMBRE), "Miroirs"),
    "miroir_table": _r("Miroir de table à socle de marbre", miroir_table, (0.26, 0.03, 0.26), [PIERRE], None, "Miroirs"),
    "porte_serviettes": _r("Porte-serviettes", porte_serviettes, (0.60, 0.040, 1.77), [choix("format", "Format", ("echelle", "Échelle, 177 cm"), ("barre", "Barre murale, 60 cm")), METAL], _haut(SERVIETTES)),
    "poubelle_pedale": _r("Poubelle à pédale", poubelle_pedale, (0.305, 0.367, 0.63), [
        choix("format", "Contenance", ("20", "20 litres"), ("4", "4 litres"), ("7", "7 litres"), ("11", "11 litres"), ("30", "30 litres")), choix("acier", "Métal", ("noir", "Noir"), ("blanc", "Blanc"), ("inox", "Inox"), ("laiton", "Laiton"))], _haut(POUBELLE)),
    "porte_revues": _r("Porte-revues", porte_revues, (0.33, 0.31, 0.31), [PIERRE, METAL]),
    "corbeille_rubans": _r("Corbeille à lames d'acier", corbeille_rubans, (0.607, 0.407, 0.303), [METAL]),
    "vase_echasses": _r("Vase sur montants de laiton", vase_echasses, (0.30, 0.30, 0.60), [
        choix("format", "Forme", ("vase60", "Vase, 60 cm"), ("vase44", "Vase, 44 cm"), ("vase28", "Vase, 28 cm"), ("coupe29", "Coupe, Ø 29"), ("coupe15", "Coupe, Ø 15"), ("photophore", "Photophore")), choix("verre", "Verre", ("fume", "Fumé"), ("clair", "Clair"))], _haut(ECHASSE)),
    "jardiniere_tressee": _r("Cache-pot tressé sur pieds", jardiniere_tressee, (0.375, 0.375, 0.946), [choix("format", "Format", ("95", "95 cm"), ("65", "65 cm"), ("45", "45 cm"), ("36", "36 cm")), TRESSE, METAL], _haut(JARDIN), "Extérieur"),
}
