# -*- coding: utf-8 -*-
"""Luminaires relevés sur plans cotés : suspensions, lustres, appliques, lampes et lampadaires.

Suspension : le bas de l'abat-jour est à z = 0, la hauteur comprend le câble. Applique : le mur est au fond (y = B).
Dessin autour de l'axe x = 0, puis calage aux cotes relevées. Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
from gdl_mobilier_outils import PI, ellipse, grille_fermee, fiche, choix, longueur, _lisse
from gdl_mobilier_assises import BOIS, METAUX, TRESSES, ESSENCE, TRESSE
from gdl_matieres import (OPALE, PAPIER, CORDON, LAITON_SATINE as LAITON, MARBRE, MARBRE_NOIR, TRAVERTIN, ACIER_NOIR, METAL, VERRE_FUME,
                          TOILE_ECRUE, LAQUE_CREME, PORCELAINE, RIVAGE_29, RIVAGE_22, RIVAGE_20X50, RIVAGE_BAGUE)

METAUX = dict(METAUX, laiton=LAITON)
METAL_L = choix("acier", "Métal", ("noir", "Noir"), ("laiton", "Laiton"), ("blanc", "Blanc"), ("sable", "Sable"), ("chrome", "Chromé"))
METAL_J = choix("acier", "Métal", ("laiton", "Laiton"), ("noir", "Noir"), ("blanc", "Blanc"), ("sable", "Sable"), ("chrome", "Chromé"))


def cable(h=1.20, mini=0.45):
    return longueur("ZZYZX", "Hauteur, câble compris", h, mini, 4.00)


def tourne(m, deg, axe, c):
    m.Transform(rg.Transform.Rotation(math.radians(deg), rg.Vector3d(*axe), rg.Point3d(*c)))
    return m


def abat(e, x, y, prof, mat, ep=0.0012, pas=60, arete=35):
    """Abat-jour ouvert : profil extérieur [(r, z)] de bas en haut."""
    return e.anneau(x, y, list(prof) + [(max(0.0008, r - ep), z) for r, z in prof[::-1]], mat, pas, arete)


def fil(e, x, y, z, r=0.0025, rosace=0.05, mat=CORDON):
    """Câble du dessus de l'abat-jour au plafond, et sa rosace."""
    e.tube([(x, y, z), (x, y, e.Z - 0.004)], r, mat, 8)
    if rosace:
        rosace = min(rosace, e.A / 2.0)
        e.tour(x, y, [(0, e.Z - 0.026), (rosace * 0.86, e.Z - 0.026), (rosace, e.Z - 0.018), (rosace, e.Z), (0, e.Z)], e.mat("acier", METAUX, ACIER_NOIR), 32)


def cyl(e, x, y, r, z0, z1, mat, pas=40, c=0.0015):
    return e.tour(x, y, [(0, z0), (r - c, z0), (r, z0 + c), (r, z1 - c), (r - c, z1), (0, z1)], mat, pas)


def ampoule(e, x, z, r, deg=0.0, y=0.0, verre=OPALE, douille=None, ld=0.045, rd=0.018):
    """Douille et ampoule ronde pendues en (x, y, z), le haut de la douille ; deg : tournées dans le plan x-z."""
    d = douille or e.mat("acier", METAUX)
    P = [cyl(e, x, y, rd, z - ld, z, d, 24)]
    n = e.nb(12, 6)
    c = z - ld - r * 1.18
    prof = [(0, c - r)] + [(r * math.sin(PI * i / (n + 2.0)), c - r * math.cos(PI * i / (n + 2.0))) for i in range(1, n)] + [(rd * 0.8, z - ld - 0.004), (rd * 0.8, z - ld + 0.004), (0, z - ld + 0.004)]
    P.append(e.tour(x, y, prof, verre, 32, None))
    if deg:
        for m in P:
            tourne(m, deg, (0, 1, 0), (x, y, z))
    return P


def dome(r, h, n, z=0.0, col=0.0, expo=2.0):
    """Quart d'ovale, du bord bas (r, z) au col (col, z + h)."""
    out = []
    for i in range(n + 1):
        w = PI / 2 * i / n
        out.append((max(col, r * math.cos(w) ** (2.0 / expo)), z + h * math.sin(w) ** (2.0 / expo)))
        if col and out[-1][0] <= col:
            break
    return out


# ----------------------------------------------------------------------------
# Suspensions
# ----------------------------------------------------------------------------
def suspension_disque(e):
    m = e.mat("acier", METAUX)
    r = 0.275
    abat(e, 0, 0, [(r - 0.012, 0), (r - 0.002, 0.004), (r, 0.012), (r * 0.93, 0.040), (r * 0.70, 0.062), (r * 0.40, 0.082), (0.055, 0.100), (0.030, 0.112), (0.026, 0.132), (0.010, 0.140)], m, 0.002, 80)
    e.galette(ellipse(0, 0, r - 0.045, r - 0.045, e.pair(64, 16)), 0.020, 0.026, OPALE)
    cyl(e, 0, 0, 0.009, 0.135, 0.165, m, 20)
    fil(e, 0, 0, 0.16)


def suspension_coupe(e):
    m, r = e.mat("acier", METAUX), 0.175
    n = e.nb(12, 5)
    P = [(0, 0)] + [(r * math.sin(PI / 2 * i / n) ** 0.92, 0.145 * (1 - math.cos(PI / 2 * i / n))) for i in range(1, n + 1)] + [(r, 0.165), (r - 0.004, 0.176), (r * 0.70, 0.193), (0.06, 0.205), (0, 0.205)]
    e.tour(0, 0, P, OPALE, 64, None)
    cyl(e, 0, 0, 0.060, 0.202, 0.212, m)
    cyl(e, 0, 0, 0.024, 0.21, 0.30, m)
    fil(e, 0, 0, 0.295)


def _fonte(e, x, z, forme, m, y=0.0):
    """Petit abat-jour de fonte, son bas à la cote z ; rend la cote du dessus."""
    if forme == "cone":
        P = [(0.060, 0), (0.0595, 0.004), (0.016, 0.080), (0.0085, 0.094), (0.0080, 0.118), (0.002, 0.119)]
    elif forme == "cloche":
        P = [(0.045, 0)] + [(q, h + 0.006) for q, h in dome(0.045, 0.052, 8, 0.0, 0.014)] + [(0.012, 0.066), (0.0085, 0.078), (0.0080, 0.098), (0.002, 0.099)]
    else:
        P = [(0.034, 0), (0.0338, 0.004), (0.0325, 0.080), (0.028, 0.094), (0.015, 0.104), (0.0085, 0.114), (0.0080, 0.136), (0.002, 0.137)]
    abat(e, x, y, [(q, z + h) for q, h in P], m, 0.0022, 40)
    h = P[-1][1]
    e.globe(x, y, z + 0.022, 0.018, OPALE, 12)
    e.tube([(x + 0.007, y, z + h - 0.012), (x + 0.017, y, z + h - 0.012)], 0.004, m, 10)
    return z + h


FONTE = {"cone": (0.12, 0.12), "cloche": (0.09, 0.09), "fut": (0.068, 0.068), "balance": (0.66, 0.12)}


def suspension_fonte(e):
    m, f = e.mat("acier", METAUX), e.v["format"]
    if f != "balance":
        fil(e, 0, 0, _fonte(e, 0, 0, f, m) - 0.004)
        return
    a, b = -0.285, 0.270
    zc = _fonte(e, b, 0.0, "cone", m)
    zg = _fonte(e, a, 0.075, "cloche", m)
    zm = 0.265
    e.fer([((a, 0, zg - 0.004), 0, 0), ((a, 0, zm), 0.012, 0.55), ((-0.004, 0, zm + 0.036), 0, 0)], 0.0045, m)
    e.fer([((b, 0, zc - 0.004), 0, 0), ((b, 0, zm), 0.012, 0.55), ((0.004, 0, zm + 0.036), 0, 0)], 0.0045, m)
    cyl(e, 0, 0, 0.007, zm + 0.024, zm + 0.085, m, 20)
    fil(e, 0, 0, zm + 0.08)


def _cloche(e, x, r, h, m, y=0.0):
    n, pas = (e.nb(12, 5), 64) if r > 0.2 or e.v["format"] != "rampe" else (e.nb(8, 5), 44)
    abat(e, x, y, [(r, 0), (r, 0.004), (r - 0.004, 0.006)] + [(q * (r - 0.005) / r, z) for q, z in dome(r, h, n, 0.006, 0.024)] + [(0.004, h + 0.006)], m, 0.0015, pas)
    cyl(e, x, y, 0.021, h, h + 0.050, m, 24)
    cyl(e, x, y, 0.024, h + 0.048, h + 0.058, m, 24)
    cyl(e, x, y, 0.008, h + 0.056, h + 0.085, m, 16)
    e.globe(x, y, h - 0.045, 0.030, OPALE, 12)
    return h + 0.08


def suspension_dome(e):
    f, m = e.v["format"], e.mat("acier", METAUX)
    if f != "rampe":
        fil(e, 0, 0, _cloche(e, 0, float(f) / 200.0, 0.15 if f == "45" else 0.092, m))
        return
    for x in (-0.605, 0, 0.605):
        z = _cloche(e, x, 0.122, 0.092, m)
        e.tube([(x, 0, z - 0.01), (x, 0, z + 0.05)], 0.006, m)
    e.tube([(-0.63, 0, z + 0.045), (0.63, 0, z + 0.045)], 0.008, m)
    for x in (-0.605, 0.605):
        fil(e, x, 0, z + 0.05, 0.003, 0.0 if x else 0.05, m)
    e.bloc(-0.64, 0.64, -0.02, 0.02, e.Z - 0.02, e.Z, m)


def suspension_tente(e):
    m, r = e.mat("acier", METAUX), float(e.v["format"]) / 200.0
    k = r / 0.20
    abat(e, 0, 0, [(r, 0.030), (r - 0.001, 0.033), (r * 0.70, 0.030 + 0.110 * k), (r * 0.52, 0.030 + 0.180 * k), (r * 0.42, 0.030 + 0.202 * k), (r * 0.30, 0.030 + 0.210 * k), (0.010, 0.030 + 0.212 * k)], m, 0.0015, 72)
    zt = 0.030 + 0.21 * k
    e.tube([(0, 0, 0.010), (0, 0, zt)], 0.0035, m)
    e.tour(0, 0, [(0, 0), (0.009, 0.001), (0.012, 0.006), (0.006, 0.014), (0.004, 0.030), (0, 0.030)], m, 24)
    cyl(e, 0, 0, 0.030, zt - 0.10, zt - 0.002, OPALE)
    cyl(e, 0, 0, 0.005, zt - 0.002, zt + 0.035, m, 16)
    fil(e, 0, 0, zt + 0.03)


def suspension_tournee(e):
    k = 1.0 if e.v["format"] == "grande" else 0.72
    mat, m = e.mat("bois", BOIS), e.mat("acier", METAUX)
    P = [(0.0445, 0), (0.0440, 0.003), (0.0360, 0.160), (0.0350, 0.163), (0.022, 0.184), (0.0145, 0.194), (0.0140, 0.200), (0.0115, 0.340), (0.0105, 0.342), (0.002, 0.342)]
    abat(e, 0, 0, [(q * k, z * k) for q, z in P[:4]], m, 0.0015, 48)
    abat(e, 0, 0, [(q * k, z * k) for q, z in P[3:]], mat, 0.003, 40)
    e.globe(0, 0, 0.06 * k, 0.028 * k, OPALE, 12)
    fil(e, 0, 0, 0.338 * k)


def suspension_echancree(e):
    """Cloche à pans fuyants, une échancrure ronde fermée de verre fumé."""
    m = e.mat("acier", METAUX)
    n = e.pair(64, 20)
    N = e.nb(10, 5)

    def P(w, v):
        c, s = math.cos(w), math.sin(w)
        r0, r1 = 0.102, 0.030
        z = 0.022 + 0.178 * v
        r = r0 - 0.014 * v if v < 0.72 else (r0 - 0.0101) + (r1 - r0 + 0.0101) * ((v - 0.72) / 0.28)
        x = r * c
        p = 0.092 - 0.55 * max(0.0, z - 0.105)     # pan coupé à gauche
        return rg.Point3d(max(-p, x), r * s, z)
    for mat in (m,):
        an = [[P(2 * PI * j / n, i / float(N)) for j in range(n)] for i in range(N + 1)]
        de = [[rg.Point3d(q.X * 0.97, q.Y * 0.97, q.Z - 0.001) for q in L] for L in an[::-1]]
        g = grille_fermee(an + de)
        g.Unweld(math.radians(35), True)
        e.pose(g, mat)
    abat(e, 0, 0, [(0.098, 0.004), (0.098, 0.020)], VERRE_FUME, 0.004)
    abat(e, 0, 0, [(0.105, 0), (0.105, 0.004)], m, 0.012)
    tourne(e.tour(0, 0, [(0, 0), (0.046, 0), (0.047, 0.002), (0.046, 0.004), (0, 0.004)], VERRE_FUME, 40), -78, (0, 1, 0), (0, 0, 0)).Translate(-0.092, 0, 0.105)
    e.globe(0, 0, 0.09, 0.035, OPALE, 12)
    fil(e, 0, 0, 0.198)


def suspension_jupe(e):
    """Fût de laiton brossé, bord en vague, réflecteur clair qui dépasse."""
    m = e.mat("acier", METAUX)
    n, N = e.pair(48, 16), e.nb(8, 4)

    def P(w, v, d=0.0):
        z0 = 0.036 + 0.014 * math.cos(2 * w)
        z = z0 + (0.255 - z0) * v
        r = 0.0675 - 0.022 * (z - 0.022) / 0.233 - d
        return rg.Point3d(r * math.cos(w), r * math.sin(w), z)
    an = [[P(2 * PI * j / n, i / float(N)) for j in range(n)] for i in range(N + 1)]
    an.append([rg.Point3d(0.040 * math.cos(2 * PI * j / n), 0.040 * math.sin(2 * PI * j / n), 0.262) for j in range(n)])
    an.append([rg.Point3d(0.012 * math.cos(2 * PI * j / n), 0.012 * math.sin(2 * PI * j / n), 0.264) for j in range(n)])
    an.append([rg.Point3d(0.010 * math.cos(2 * PI * j / n), 0.010 * math.sin(2 * PI * j / n), 0.258) for j in range(n)])
    an += [[P(2 * PI * j / n, i / float(N), 0.0018) for j in range(n)] for i in range(N, -1, -1)]
    g = grille_fermee(an)
    g.Unweld(math.radians(35), True)
    e.pose(g, m)
    abat(e, 0, 0, [(0.055, 0), (0.055, 0.12)], METAUX["blanc"], 0.002, 48)
    e.globe(0, 0, 0.05, 0.03, OPALE, 12)
    e.tour(0, 0, [(0, 0.262), (0.013, 0.262), (0.008, 0.325), (0.008, 0.340), (0, 0.340)], m, 24)
    fil(e, 0, 0, 0.335)


def suspension_tube(e):
    m = e.mat("acier", METAUX)
    ampoule(e, 0, 0.092, 0.0315, 0, 0, OPALE, m, 0.014, 0.020)
    cyl(e, 0, 0, 0.025, 0.088, 0.218, m, 40)
    for s in (-1, 1):
        e.tube([(s * 0.012, -0.0265, 0.198), (s * 0.012, 0.0265, 0.198)], 0.004, CORDON, 10)
    fil(e, 0, 0, 0.215, 0.0035)


def suspension_ligne(e):
    """Tube horizontal lumineux par-dessous, deux bagues de bout, deux câbles jusqu'au plafond."""
    m, a, r = e.mat("acier", METAUX), e.A / 2.0, 0.0125
    e.tube([(-a, 0, r + 0.001), (a, 0, r + 0.001)], r, m, 24)
    e.bloc(-a + 0.030, a - 0.030, -0.007, 0.007, 0.0, 0.006, OPALE, 0.001)
    for s in (-1, 1):
        fil(e, s * (a - 0.055), 0, 2 * r - 0.002, 0.0015, 0.0125)


def suspension_borne(e):
    m = e.mat("acier", METAUX)
    abat(e, 0, 0, [(0.055, 0), (0.0548, 0.003), (0.031, 0.128), (0.030, 0.130), (0.004, 0.131)], m, 0.002, 48)
    cyl(e, 0, 0, 0.030, 0.128, 0.136, m)
    e.globe(0, 0, 0.032, 0.026, OPALE, 12)
    e.fer([((-0.012, 0, 0.132), 0, 0), ((-0.012, 0, 0.165), 0.012, 0.6), ((0.012, 0, 0.165), 0.012, 0.6), ((0.012, 0, 0.132), 0, 0)], 0.003, m)
    fil(e, 0, 0, 0.162, 0.0045)


def suspension_opale(e):
    m, r = e.mat("acier", METAUX), 0.225
    abat(e, 0, 0, [(r, 0), (r - 0.001, 0.006), (r * 0.80, 0.100), (r * 0.62, 0.165), (r * 0.50, 0.198), (r * 0.30, 0.208), (0.016, 0.210)], OPALE, 0.004, 72)
    e.globe(0, 0, 0.115, 0.055, OPALE, 14)
    cyl(e, 0, 0, 0.040, 0.206, 0.262, m)
    fil(e, 0, 0, 0.26)


# ----------------------------------------------------------------------------
# Boules de verre
# ----------------------------------------------------------------------------
BOULE = {"suspension": (0.20, 0.20, None), "rampe": (1.25, 0.20, None), "table": (0.22, 0.20, 0.41), "potence": (0.20, 0.325, 0.455), "applique": (0.20, 0.22, 0.20)}


def lampe_boule(e):
    f, m, r = e.v["format"], e.mat("acier", METAUX), 0.0985
    if f == "suspension":
        e.globe(0, 0, r, r, OPALE, 26)
        cyl(e, 0, 0, 0.028, 2 * r - 0.006, 2 * r + 0.004, m)
        cyl(e, 0, 0, 0.007, 2 * r, 2 * r + 0.12, m, 20)
        fil(e, 0, 0, 2 * r + 0.115)
    elif f == "rampe":
        for i in range(4):
            x = -0.5265 + 0.351 * i
            e.globe(x, 0, r, r, OPALE, 18)
            cyl(e, x, 0, 0.028, 2 * r - 0.006, 2 * r + 0.004, m, 28)
            cyl(e, x, 0, 0.007, 2 * r, 0.32 if i in (1, 2) else 0.45, m, 16)
        e.tube([(-0.5265, 0, 0.32), (0.5265, 0, 0.32)], 0.0065, m)
        for x in (-0.5265, 0.5265):
            fil(e, x, 0, 0.445, 0.0025, 0.0)
        e.bloc(-0.545, 0.545, -0.022, 0.022, e.Z - 0.022, e.Z, m)
    elif f == "table":
        e.tour(0, 0, [(0, 0), (0.10, 0), (0.110, 0.006), (0.109, 0.012), (0.09, 0.016), (0, 0.018)], m, 64)
        cyl(e, 0, 0, 0.0065, 0.015, 0.41 - 2 * r, m, 20)
        cyl(e, 0, 0, 0.028, 0.41 - 2 * r - 0.004, 0.41 - 2 * r + 0.008, m)
        e.globe(0, 0, 0.41 - r, r, OPALE, 26)
    elif f == "applique":
        B, z = 0.22, 0.10
        e.globe(0, r, z, r, OPALE, 26)
        for P in ([(0, 0), (0.024, 0), (0.024, 0.02), (0, 0.02)], [(0, 0.012), (0.080, 0.012), (0.084, 0.018), (0.080, B - 2 * r + 0.004), (0, B - 2 * r + 0.004)]):
            tourne(e.tour(0, 0, P, m, 48), -90, (1, 0, 0), (0, 0, 0)).Translate(0, 2 * r - 0.004, z)
    else:
        B = 0.325
        e.globe(0, r, r, r, OPALE, 26)
        cyl(e, 0, r, 0.028, 2 * r - 0.006, 2 * r + 0.004, m)
        cyl(e, 0, r, 0.007, 2 * r, 0.455, m, 20)
        e.tube([(0, r, 0.325), (0, B - 0.012, 0.325)], 0.0065, m)
        tourne(e.tour(0, 0, [(0, 0), (0.078, 0), (0.082, 0.006), (0.078, 0.024), (0, 0.024)], m, 48), -90, (1, 0, 0), (0, 0, 0)).Translate(0, B - 0.024, 0.325)


LIGNES = {"marbre": (0.19, 0.19, 0.32), "metal": (0.17, 0.17, 0.29), "petite": (0.14, 0.14, 0.22), "sol": (0.39, 0.39, 1.50), "suspension": (0.23, 0.23, None)}


def lampe_lignes(e):
    """Lampe façon lampe à huile : globe opale cerclé de fins filets, corps cylindrique et molette."""
    f, m = e.v["format"], e.mat("acier", METAUX)
    A, _b, Z = LIGNES[f]
    corps = e.mat("pierre", {"blanc": MARBRE, "noir": MARBRE_NOIR, "travertin": TRAVERTIN}) if f in ("marbre", "sol") else m
    r = A / 2.0
    if f == "suspension":
        a, z0, hg = r, 0.0, 0.245
    elif f == "sol":
        a, z0, hg = r, Z - 0.285, 0.285
    else:
        a, z0, hg = r, Z - 1.10 * A, 1.10 * A
    n = e.nb(26, 9)
    ez = 2.3
    P = []
    for i in range(n + 1):
        w = PI * i / n
        c = math.cos(w)
        P.append((a * math.sin(w) ** (2 / ez) if 0 < i < n else 0.0, z0 + hg / 2.0 - hg / 2.0 * (1 if c >= 0 else -1) * abs(c) ** (2 / ez)))
    e.tour(0, 0, P, OPALE, 56, None)
    if e.fin:
        for q in (0.26, 0.42, 0.58, 0.74):
            c = 1 - 2 * q
            rr = a * (1 - abs(c) ** ez) ** (1 / ez)
            z = z0 + hg * q
            e.anneau(0, 0, [(rr - 0.002, z - 0.0016), (rr + 0.0004, z - 0.0016), (rr + 0.0004, z + 0.0016), (rr - 0.002, z + 0.0016)], VERRE_FUME, 56)
    if f == "suspension":
        cyl(e, 0, 0, 0.048, hg - 0.006, hg + 0.075, m)
        e.tube([(0.045, 0, hg + 0.04), (0.060, 0, hg + 0.04)], 0.008, LAITON)
        fil(e, 0, 0, hg + 0.07)
    elif f == "sol":
        cyl(e, 0, 0, 0.105, 0, 0.30, corps, 60, 0.004)
        cyl(e, 0, 0, 0.010, 0.298, z0 + 0.01, m, 20)
        cyl(e, 0, 0, 0.040, z0 - 0.004, z0 + 0.010, m)
        tourne(cyl(e, 0, 0, 0.016, 0, 0.022, LAITON), 90, (1, 0, 0), (0, 0, 0)).Translate(0, -0.103, 0.255)
    else:
        rc = 0.33 * A
        cyl(e, 0, 0, rc, 0, z0 - 0.006, corps, 56, 0.004)
        cyl(e, 0, 0, rc * 0.62, z0 - 0.012, z0 + 0.012, LAITON)
        e.tube([(rc - 0.004, 0, z0 * 0.55), (rc + 0.016, 0, z0 * 0.55)], 0.009, LAITON)


# ----------------------------------------------------------------------------
# Lanternes de papier
# ----------------------------------------------------------------------------
PAPIERS = {"lampadaire": (0.302, 0.302, 1.30), "lampadaire_bas": (0.30, 0.30, 0.83), "table": (0.18, 0.18, 0.495), "portable": (0.20, 0.20, 0.47),
           "suspension": (0.30, 0.30, None), "suspension_petite": (0.18, 0.18, None), "grappe": (0.612, 0.570, None), "grappe_petite": (0.374, 0.349, None),
           "applique": (0.117, 0.10, 0.30), "plafonnier": (0.50, 0.50, 0.203), "horizontale": (1.403, 0.182, None)}


def _lanterne(e, x, y, r, z0, z1, pas=44):
    """Cylindre de papier cerclé de fines baguettes."""
    P = [(0, z0 + 0.004), (r - 0.012, z0 + 0.004)]
    if e.fin:
        nc = max(6, int((z1 - z0) / 0.024))
        for i in range(nc):
            a, b = z0 + (z1 - z0) * i / nc, z0 + (z1 - z0) * (i + 1) / nc
            P += [(r, a + 0.0012), (r - 0.0022, (a + b) / 2.0)]
        P.append((r, z1 - 0.0012))
    else:
        P += [(r, z0), (r, z1)]
    P += [(r - 0.012, z1 - 0.004), (0, z1 - 0.004)]
    e.tour(x, y, P, PAPIER, pas, 60)


def lanterne_papier(e):
    f, m = e.v["format"], e.mat("acier", METAUX)
    A, B, Z = PAPIERS[f]
    if f in ("lampadaire", "lampadaire_bas", "table", "portable"):
        pied = {"lampadaire": 0.08, "lampadaire_bas": 0.08, "table": 0.045, "portable": 0.05}[f]
        cyl(e, 0, 0, A * (0.35 if A > 0.25 else 0.33), 0, pied + 0.01, m, 48)
        _lanterne(e, 0, 0, A / 2.0, pied, Z - (0.045 if f == "portable" else 0), 48)
        if f == "portable":
            e.tube([(-0.05 * math.cos(PI * i / 8), 0, Z - 0.05 + 0.048 * math.sin(PI * i / 8)) for i in range(9)], 0.002, m, 8)
    elif f.startswith("suspension"):
        h = 0.75 if A > 0.25 else 0.45
        _lanterne(e, 0, 0, A / 2.0, 0, h, 48)
        cyl(e, 0, 0, 0.008, h - 0.006, h + 0.018, m, 16)
        fil(e, 0, 0, h + 0.012)
    elif f.startswith("grappe"):
        g = f == "grappe"
        r, h = (0.15, 0.625) if g else (0.0905, 0.45)
        d = A / 2.0 - r
        for x, y in ((-d, 0), (d, 0), (0, -(B - 2 * r))):
            _lanterne(e, x, y, r, 0, h, 36)
        yc = -d * 0.577
        for x, y in ((-d, 0), (d, 0), (0, -(B - 2 * r))):
            e.tube([(x, y, h - 0.004), (x, y, h + 0.02), (0, yc, h + 0.02)], 0.004, m)
        cyl(e, 0, yc, 0.007, h + 0.01, h + 0.125, m, 16)
        fil(e, 0, yc, h + 0.12)
    elif f == "applique":
        _lanterne(e, 0, 0.05, 0.05, 0.02, 0.28, 36)
        for z in (0.0, 0.281):
            e.bloc(-0.0585, 0.0585, 0.0, 0.10, z, z + 0.019, m, 0.002, 0.03)
        e.bloc(-0.03, 0.03, 0.088, 0.10, 0.01, 0.29, m)
    elif f == "plafonnier":
        _lanterne(e, 0, 0, 0.25, 0, 0.185, 64)
        cyl(e, 0, 0, 0.10, 0.18, 0.203, m)
    else:
        L, r = A / 2.0, 0.091
        k = len(e.out)
        _lanterne(e, 0, 0, r, -L, L, 40)
        for q, _c, _k in e.out[k:]:
            tourne(q, 90, (0, 1, 0), (0, 0, 0)).Translate(0, 0, r)
        for x in (-0.45, 0.45):
            fil(e, x, 0, 2 * r - 0.004, 0.0015, 0.0, m)
        e.bloc(-0.47, 0.47, -0.02, 0.02, e.Z - 0.022, e.Z, m)


# ----------------------------------------------------------------------------
# Lustres
# ----------------------------------------------------------------------------
ETOILE = {"46": (0.47, 0.44), "76": (0.75, 0.72), "96": (0.94, 0.90)}


def lustre_etoile(e):
    m, f = e.mat("acier", METAUX), e.v["format"]
    amp = f == "46" or e.v["ampoules"] == "oui"
    r = (ETOILE[f][0] - (0.076 if amp else 0.036)) / 1.902
    z = 0.152
    for i in range(5):
        w = PI / 2 + 2 * PI * i / 5
        c, s = math.cos(w), math.sin(w)
        e.fer([((0.02 * c, 0.02 * s, z), 0, 0), ((r * c, r * s, z), 0.022, 0.55), ((r * c, r * s, z - 0.034), 0, 0)], 0.0048, m)
        ampoule(e, r * c, z - 0.030, 0.0365 if amp else 0.012, 0, r * s, OPALE, m, 0.040)
    e.bloc(-0.036, 0.036, -0.036, 0.036, z - 0.022, z + 0.022, m, 0.006, 0.012)
    cyl(e, 0, 0, 0.008, z + 0.02, z + 0.044, m, 16)
    fil(e, 0, 0, z + 0.04)


ARBRE = {"5": (0.77, 0.06, 0.55), "6": (1.01, 0.06, 1.11)}


def lustre_arbre(e):
    """Branches articulées dans un même plan, une ampoule au bout de chacune."""
    m, f = e.mat("acier", METAUX), e.v["format"]
    A, _b, H = ARBRE[f]
    if f == "5":
        N = {"a": (0.10, 0.525), "b": (0.10, 0.375), "c": (-0.115, 0.250)}
        T = [("a", "b"), ("b", "c")]
        X = [("a", (0.345, 0.525)), ("b", (0.345, 0.232)), ("c", (-0.425, 0.430)), ("c", (-0.115, 0.0))]
    else:
        N = {"a": (-0.115, 1.08), "b": (-0.115, 0.715), "c": (0.11, 0.590), "d": (0.11, 0.235)}
        T = [("a", "b"), ("b", "c"), ("c", "d")]
        X = [("a", (0.275, 1.08)), ("b", (-0.505, 0.505)), ("c", (0.405, 0.755)), ("d", (-0.185, 0.070)), ("d", (0.505, 0.035))]
    for a, b in T:
        e.tube([(N[a][0], 0, N[a][1]), (N[b][0], 0, N[b][1])], 0.006, m)
    for x, z in [N[c] for c in sorted(N)]:     # toujours dans le même ordre
        e.globe(x, 0, z, 0.017, m, 10)
    for a, (x, z) in X:
        x0, z0 = N[a]
        d = math.hypot(x - x0, z - z0)
        u, v = (x - x0) / d, (z - z0) / d
        L = d - 0.145
        e.tube([(x0, 0, z0), (x0 + u * L, 0, z0 + v * L)], 0.006, m)
        ampoule(e, x0 + u * L, z0 + v * L, 0.030, math.degrees(math.atan2(-u, -v)), 0, OPALE, m, 0.058)
    x, z = N["a"]
    cyl(e, x, 0, 0.007, z + 0.01, z + 0.045, m, 16)
    fil(e, x, 0, z + 0.04, 0.0025, 0.03)


DIABOLO = {"3": (0.54, 0.49, None), "5": (0.64, 0.61, None), "applique": (0.125, 0.23, 0.25)}


def _diabolo(e, x, y, m, k=1.0):
    P = [(0.0625, 0), (0.0625, 0.002), (0.033, 0.110), (0.031, 0.113), (0.031, 0.137), (0.033, 0.140), (0.0625, 0.248), (0.0625, 0.25)]
    abat(e, x, y, [(q * k, z * k) for q, z in P], m, 0.002, 40)
    e.anneau(x, y, [(q * k, z * k) for q, z in ((0.029, 0.112), (0.034, 0.112), (0.034, 0.138), (0.029, 0.138))], LAITON, 40)
    for z in (0.055, 0.195):
        e.globe(x, y, z * k, 0.024 * k, OPALE, 12)


def lustre_diabolos(e):
    f, m = e.v["format"], e.mat("acier", METAUX)
    if f == "applique":
        _diabolo(e, 0, 0.0625, m)
        e.tube([(0, 0.09, 0.125), (0, 0.215, 0.125)], 0.006, LAITON)
        tourne(cyl(e, 0, 0, 0.0525, 0, 0.02, LAITON), -90, (1, 0, 0), (0, 0, 0)).Translate(0, 0.21, 0.125)
        return
    n = int(f)
    R = 0.245 if n == 3 else 0.2715
    for i in range(n):
        w = -PI / 2 + 2 * PI * i / n
        x, y = R * math.cos(w), R * math.sin(w)
        _diabolo(e, x, y, m)
        q = (R - 0.030) / R
        e.tube([(0 if n == 3 else 0.05 * math.cos(w), 0 if n == 3 else 0.05 * math.sin(w), 0.125), (x * q, y * q, 0.125)], 0.006, LAITON)
        s = 0.08 if n == 3 else 0.66
        e.tube([(x * s, y * s, 0.128), (0.03 * math.cos(w), 0.03 * math.sin(w), e.Z - 0.03)], 0.0025, CORDON, 6)
    if n == 5:
        k = e.pair(56, 16)
        e.tube([((R - 0.03) * math.cos(2 * PI * i / k), (R - 0.03) * math.sin(2 * PI * i / k), 0.125) for i in range(k)], 0.006, LAITON, 8, True)
        e.anneau(0, 0, [(0.04, 0.119), (0.05, 0.119), (0.05, 0.131), (0.04, 0.131)], LAITON, 32)
    else:
        cyl(e, 0, 0, 0.03, 0.115, 0.135, LAITON)
    cyl(e, 0, 0, 0.055, e.Z - 0.045, e.Z, LAITON)


# ----------------------------------------------------------------------------
# Ampoules nues, appliques, lampes de bureau
# ----------------------------------------------------------------------------
NUE = {"longue": (0.10, 0.62, 0.56), "courte": (0.09, 0.18, 0.21), "potence": (0.15, 0.15, 0.33), "tige": (0.16, 0.12, 0.923), "demi_lune": (0.17, 0.085, None)}


def _reflecteur(e, r, c, mat):
    """Demi-boule creuse ouverte vers l'avant, posée derrière l'ampoule."""
    n = e.nb(10, 4)
    m = abat(e, 0, 0, dome(r, r * 0.82, n, 0.0, 0.004), mat, 0.0015, 56)
    tourne(m, -90, (1, 0, 0), (0, 0, 0)).Translate(*c)


def lampe_ampoule(e):
    f, m = e.v["format"], e.mat("acier", METAUX)
    if f in ("longue", "courte"):
        l = f == "longue"
        B, Z = NUE[f][1], NUE[f][2]
        r = 0.0475 if l else 0.030
        y0 = r
        zc = Z - 0.006
        cr = 0.06 if l else 0.03
        e.fer([((0, y0, zc - (0.095 if l else 0.055)), 0, 0), ((0, y0, zc), cr, 0.55), ((0, B - 0.022, zc), 0.03, 0.55), ((0, B - 0.022, zc - (0.12 if l else 0.085)), 0, 0)], 0.005, m, 12)
        ampoule(e, 0, zc - (0.09 if l else 0.05), r, 0, y0, OPALE, m, 0.045 if l else 0.035)
        tourne(cyl(e, 0, 0, NUE[f][0] / 2.0, 0, 0.010, m, 48), -90, (1, 0, 0), (0, 0, 0)).Translate(0, B - 0.010, zc - (0.065 if l else 0.05))
        cyl(e, 0, B - 0.022, 0.008, zc - (0.12 if l else 0.085), zc - 0.03, m, 16)
        e.tube([(0, B - 0.022, 0), (0, B - 0.022, zc - 0.08)], 0.003, CORDON, 8)
    elif f == "potence":
        e.fer([((-0.069, -0.069, 0.005), 0, 0), ((0.069, -0.069, 0.005), 0.008, 0.55), ((0.069, 0.069, 0.005), 0.008, 0.55), ((-0.069, 0.069, 0.005), 0.008, 0.55), ((-0.069, 0.069, 0.325), 0.012, 0.55), ((0.0, 0.0, 0.325), 0.012, 0.55), ((0.0, 0.0, 0.285), 0, 0)], 0.005, m, 12)
        ampoule(e, 0, 0.29, 0.0475, 0, 0, OPALE, m)
    elif f == "tige":
        Z = 0.923
        _reflecteur(e, 0.08, (0, 0.0, 0.08), m)
        ampoule(e, 0, 0.215, 0.042, 0, 0, OPALE, m, 0.055, 0.024)
        cyl(e, 0, 0, 0.008, 0.21, Z - 0.02, m, 20)
        for z in (0.24, 0.48, 0.86):
            e.globe(0, 0, z, 0.014, m, 10)
        cyl(e, 0, 0, 0.055, Z - 0.02, Z, m)
    else:
        _reflecteur(e, 0.085, (0, 0.012, 0.085), m)
        ampoule(e, 0, 0.222, 0.034, 0, 0.025, OPALE, m, 0.055, 0.018)
        cyl(e, 0, 0.025, 0.006, 0.22, 0.245, m, 16)
        fil(e, 0, 0.025, 0.24, 0.0025, 0.03)


BUREAU = {"grande": (0.16, 0.33, 0.38), "petite": (0.17, 0.30, 0.21)}


def lampe_bureau(e):
    f, m = e.v["format"], e.mat("acier", METAUX)
    A, B, Z = BUREAU[f]
    r = A / 2.0
    abat(e, 0, r, [(r, Z - 0.080), (r, Z - 0.077)] + [(q, z) for q, z in dome(r - 0.001, 0.074, e.nb(12, 5), Z - 0.076, 0.003)], m, 0.0015, 56)
    e.globe(0, r + 0.01, Z - 0.052, 0.028, OPALE, 12)
    zt = Z - 0.045
    if f == "grande":
        e.fer([((0, 2 * r + 0.045, zt), 0, 0), ((0, 2 * r + 0.092, zt), 0.025, 0.55), ((0, B - 0.006, 0.030), 0.03, 0.55), ((0, B - 0.13, 0.018), 0, 0)], 0.0055, m, 12)
        e.galette([(x, y + B - 0.095) for x, y in ellipse(0, 0, 0.062, 0.062, e.pair(48, 16))], 0, 0.016, m)
        y1 = 2 * r + 0.048
    else:
        y1 = 2 * r + 0.045
        cyl(e, 0, B - 0.065, 0.0065, 0.018, zt + 0.012, m, 16)
        e.galette([(x, y + B - 0.0655) for x, y in ellipse(0, 0, 0.065, 0.065, e.pair(48, 16))], 0, 0.018, m)
        e.tube([(0, y1 - 0.006, zt), (0, B - 0.050, zt)], 0.006, m)
    tourne(cyl(e, 0, 0, 0.022, 0, 0.058, m, 32), -90, (1, 0, 0), (0, 0, 0)).Translate(0, y1 - 0.058, zt)


def applique_cone(e):
    m, B = e.mat("acier", METAUX), 0.18
    z = _fonte(e, 0, 0, "cone", m, 0.060)
    zt = z + 0.010
    e.tube([(0, 0.060, z - 0.004), (0, 0.060, zt)], 0.0045, m)
    e.tube([(0, 0.032, zt + 0.004), (0, B - 0.012, zt + 0.004)], 0.0055, m)
    tourne(e.tour(0, 0, [(0, 0), (0.060, 0), (0.0625, 0.004), (0.0625, 0.014), (0, 0.014)], m, 56), -90, (1, 0, 0), (0, 0, 0)).Translate(0, B - 0.014, zt + 0.004)


CARREE = {"49": (0.23, 0.23, 0.49), "30": (0.56, 0.145, 0.30), "24": (0.34, 0.145, 0.235)}


def lampe_carree(e):
    """Boîte de toile ou d'opale tenue par quatre arêtes de bois, socle de bois."""
    f = e.v["format"]
    A, B, Z = CARREE[f]
    mat, a, b = e.mat("bois", BOIS), A / 2.0, B / 2.0
    zs = {"49": 0.19, "30": 0.095, "24": 0.075}[f]
    sx, sy = {"49": (0.040, 0.040), "30": (0.135, 0.040), "24": (0.08, 0.040)}[f]
    e.bloc(-sx, sx, -sy, sy, 0, zs, mat, 0.003)
    e.bloc(-a, a, -b, b, zs - 0.002, zs + 0.012, mat, 0.003, 0.012)
    e.bloc(-a + 0.010, a - 0.010, -b + 0.010, b - 0.010, zs + 0.012, Z, PAPIER, 0.003, 0.014)
    for s in (-1, 1):
        for t in (-1, 1):
            e.bloc(s * (a - 0.010) - 0.007, s * (a - 0.010) + 0.007, t * (b - 0.010) - 0.007, t * (b - 0.010) + 0.007, zs + 0.008, Z, mat, 0.003)


VASE = {"57": (0.35, 0.35, 0.57), "37": (0.35, 0.35, 0.365), "20": (0.12, 0.12, 0.20)}


def lampe_vase(e):
    """Corps de grès émaillé et abat-jour conique de toile."""
    f = e.v["format"]
    A, _b, Z = VASE[f]
    r = A / 2.0
    g = e.mat("gres", {"noir": MARBRE_NOIR, "creme": LAQUE_CREME, "travertin": TRAVERTIN})
    if f == "57":
        V, ha, col = [(0.046, 0), (0.050, 0.004), (0.060, 0.06), (0.075, 0.16), (0.080, 0.22), (0.076, 0.265), (0.056, 0.293), (0.030, 0.303), (0.024, 0.310)], 0.24, 0.55
    elif f == "37":
        V, ha, col = [(0.048, 0), (0.052, 0.003), (0.074, 0.035), (0.090, 0.085), (0.0925, 0.120), (0.085, 0.155), (0.055, 0.180), (0.024, 0.190), (0.022, 0.196)], 0.15, 0.33
    else:
        V, ha, col = [(0.026, 0), (0.030, 0.003), (0.041, 0.035), (0.048, 0.070), (0.048, 0.090), (0.040, 0.110), (0.020, 0.118), (0.018, 0.122)], 0.072, 0.80
    e.tour(0, 0, [(0, 0)] + V + [(0, V[-1][1])], g, 56, None)
    e.tube([(0, 0, V[-1][1] - 0.004), (0, 0, Z - ha + 0.05)], 0.006 if f != "20" else 0.004, LAITON)
    abat(e, 0, 0, [(r, Z - ha), (r * col, Z)], TOILE_ECRUE, 0.0015, 64)
    e.galette(ellipse(0, 0, r * col - 0.003, r * col - 0.003, e.pair(48, 16)), Z - 0.012, Z - 0.009, OPALE)
    e.globe(0, 0, Z - ha + (0.07 if f != "20" else 0.032), 0.030 if f != "20" else 0.018, OPALE, 12)


def lampe_champignon(e):
    p = e.mat("pierre", {"travertin": TRAVERTIN, "blanc": MARBRE, "noir": MARBRE_NOIR})
    m, r = e.mat("acier", METAUX), 0.12
    e.tour(0, 0, [(0, 0), (0.049, 0), (0.050, 0.002), (0.042, 0.206), (0, 0.206)], p, 56)
    abat(e, 0, 0, [(r - 0.004, 0.206), (r, 0.212), (r, 0.225), (r * 0.94, 0.258), (r * 0.80, 0.276), (r * 0.60, 0.284), (0.036, 0.287), (0.003, 0.288)], m, 0.002, 64)
    e.galette(ellipse(0, 0, r - 0.006, r - 0.006, e.pair(56, 16)), 0.208, 0.214, OPALE)
    e.anneau(0, 0, [(0.026, 0.286), (0.034, 0.286), (0.034, 0.300), (0.026, 0.300)], m, 40)


def lampe_disque(e):
    m, r = e.mat("acier", METAUX), 0.106
    cyl(e, 0, 0, 0.0375, 0, 0.137, e.mat("corps", {"opale": OPALE, "metal": m}), 48, 0.003)
    abat(e, 0, 0, [(r, 0.154), (r * 0.97, 0.158), (r * 0.70, 0.168), (r * 0.36, 0.175), (0.003, 0.177)], m, 0.002, 64)
    e.fer([((-0.033, 0, 0.004), 0, 0), ((-0.033, 0, 0.232), 0.033, 0.55), ((0.033, 0, 0.232), 0.033, 0.55), ((0.033, 0, 0.004), 0, 0)], 0.003, m, 10)


def lampe_poignee(e):
    m = e.mat("acier", METAUX)
    cyl(e, 0, 0, 0.0665, 0, 0.024, m, 56, 0.003)
    e.tour(0, 0, [(0, 0.022), (0.064, 0.022), (0.065, 0.055), (0.061, 0.090), (0.048, 0.114), (0.026, 0.124), (0, 0.126)], OPALE, 56, None)
    n = e.nb(14, 6)
    e.saucisse([(-0.0665, 0, 0.004), (-0.0665, 0, 0.09)] + [(-0.0665 * math.cos(PI * i / n), 0, 0.1775 + 0.0665 * math.sin(PI * i / n)) for i in range(n + 1)] + [(0.0665, 0, 0.09), (0.0665, 0, 0.004)], 0.002, 0.026, m, 8, 5.0, (0, 1, 0), 0.0)


def lampe_cone(e):
    m = e.mat("acier", METAUX)
    e.tour(0, 0, [(0, 0), (0.055, 0), (0.056, 0.002), (0.055, 0.005), (0, 0.005)], m, 56)
    e.tube([(0, 0, 0.004), (0, 0, 0.15)], 0.004, m)
    q = abat(e, 0, 0, [(0.074, 0), (0.003, 0.122)], m, 0.0015, 56)
    tourne(q, -24, (1, 0, 0), (0, 0, 0)).Translate(0, -0.044, 0.142)
    e.globe(0, -0.012, 0.165, 0.020, OPALE, 12)
    e.tube([(0, 0, 0.145), (0, 0.004, 0.19)], 0.004, m)


SOCLE = {"boule": (0.10, 0.10, 0.17), "tambour": (0.12, 0.12, 0.18)}


def lampe_socle(e):
    f = e.v["format"]
    c = e.mat("corps", {"chene": BOIS["chene"], "noyer": BOIS["noyer"], "marbre": MARBRE, "laiton": LAITON, "noir": ACIER_NOIR})
    if f == "boule":
        cyl(e, 0, 0, 0.036, 0, 0.081, c, 48)
        e.globe(0, 0, 0.12, 0.050, OPALE, 24)
    else:
        cyl(e, 0, 0, 0.036, 0, 0.110, c, 48)
        cyl(e, 0, 0, 0.006, 0.108, 0.132, LAITON, 20)
        e.tour(0, 0, [(0, 0.130), (0.058, 0.130), (0.060, 0.132), (0.060, 0.170), (0.056, 0.174), (0.030, 0.178), (0, 0.180)], OPALE, 56)


def lampe_galet(e):
    p = e.mat("pierre", {"travertin": TRAVERTIN, "blanc": MARBRE, "noir": MARBRE_NOIR})
    e.tour(0, 0, [(0, 0), (0.074, 0), (0.080, 0.003), (0.095, 0.020), (0.100, 0.036), (0.100, 0.051), (0.097, 0.054), (0, 0.054)], p, 64, 50)
    e.tour(0, 0, [(0, 0.052), (0.072, 0.052), (0.098, 0.062), (0.100, 0.066), (0.096, 0.115), (0.084, 0.148), (0.060, 0.176), (0.030, 0.188), (0, 0.190)], OPALE, 64, 50)


def lampe_phare(e):
    m = e.mat("acier", METAUX)
    e.globe(0, 0.052, 0.178, 0.052, OPALE, 22)
    tourne(cyl(e, 0, 0, 0.026, 0, 0.012, m, 36), 20, (1, 0, 0), (0, 0, 0)).Translate(0, 0.066, 0.122)
    e.tube([(0, 0.068, 0.130), (0, 0.125, 0.006)], 0.006, m, 14)
    e.tube([(0, 0.108, 0.048), (0, 0.020, 0.018)], 0.005, m, 12)
    e.tube([(-0.065, 0.018, 0.018), (0.065, 0.018, 0.018)], 0.018, m, 28)


VISIERE = {"table": (0.12, 0.27, 0.52), "sol": (0.13, 0.29, 1.20)}


def lampe_visiere(e):
    f, m = e.v["format"], e.mat("acier", METAUX)
    A, B, Z = VISIERE[f]
    r = A / 2.0
    p = e.mat("pierre", {"travertin": TRAVERTIN, "blanc": MARBRE, "noir": MARBRE_NOIR})
    yb = B - r
    cyl(e, 0, yb, r - 0.002, 0, 0.012, m, 48)
    cyl(e, 0, yb, r, 0.010, 0.058, p, 56, 0.003)
    yt = B - 2 * r - 0.012
    e.fer([((0, yt + 0.03, 0.045), 0, 0), ((0, yt, 0.045), 0.02, 0.55), ((0, yt, Z - 0.045), 0.02, 0.55), ((0, yt + 0.045, Z - 0.012), 0, 0)], 0.0055, m, 12)
    n = e.nb(12, 5)
    q = abat(e, 0, 0, [(r, 0), (r, 0.003)] + [(w, z) for w, z in dome(r - 0.001, 0.062, n, 0.004, 0.003)], m, 0.0015, 56)
    tourne(q, 28, (1, 0, 0), (0, 0, 0)).Translate(0, 0.055, Z - 0.082)
    e.globe(0, 0.050, Z - 0.062, 0.022, OPALE, 10)
    e.tube([(0, 0.075, Z - 0.050), (0, yt, Z - 0.062)], 0.006, m)


AILE = {"table": (0.27, 0.46, 0.56), "sol": (0.27, 0.47, 1.18), "mur": (0.25, 0.42, 0.45)}


def lampe_aile(e):
    """Deux ailes de métal courbées au-dessus d'une source ronde, tige coudée."""
    f, m = e.v["format"], e.mat("acier", METAUX)
    A, B, Z = AILE[f]
    r = 0.115
    y1 = B - r if f != "mur" else B - 0.030
    a = A / 2.0
    zt = Z - 0.008
    e.fer([((0, y1, 0.018 if f != "mur" else 0.0), 0, 0), ((0, y1, zt), 0.055, 0.55), ((0, 0.035, zt), 0, 0)], 0.007, m, 14)
    if f == "mur":
        tourne(cyl(e, 0, 0, 0.06, 0, 0.02, m, 48), -90, (1, 0, 0), (0, 0, 0)).Translate(0, B - 0.02, 0.13)
    else:
        e.tour(0, B - r, [(0, 0), (r - 0.002, 0), (r, 0.003), (r, 0.015), (r - 0.003, 0.018), (0, 0.018)], m, 64)
    L = 0.265
    for s in (-1, 1):
        def aile(u, v, s=s):                 # u : le long, v : du faîte au bord
            t = 2 * u - 1
            d = 0.5 * L * (1 - 0.25 * v ** 3)
            return rg.Point3d(s * (0.004 + (a - 0.004) * v * (1 - 0.10 * abs(t) ** 4)), 0.5 * L + t * d, zt - 0.006 - 0.070 * v)
        e.nappe(aile, 18, 8, 0.002, m, False)
    e.galet(0.045, 0.045, 0.030, lambda x, y, z: rg.Point3d(x, 0.5 * L + y, zt - 0.045 + z), OPALE)


def liseuse_arc(e):
    """Arc de tube planté dans un bloc de pierre, petit abat-jour conique."""
    m = e.mat("acier", METAUX)
    p = e.mat("pierre", {"travertin": TRAVERTIN, "blanc": MARBRE, "noir": MARBRE_NOIR})
    A, Z = 0.588, 1.36
    x1 = A / 2.0 - 0.075
    e.galette([(x + x1 - 0.053, y) for x, y in ellipse(0, 0, 0.128, 0.128, e.pair(56, 16), 2.6)], 0, 0.085, p, 0.012)
    n = e.nb(20, 7)
    R = 0.195
    P = [(x1, 0, 0.08), (x1, 0, 0.6), (x1, 0, Z - R - 0.006)]
    P += [(x1 - R + R * math.cos(PI * i / n), 0, Z - R - 0.006 + R * math.sin(PI * i / n)) for i in range(1, n + 1)]
    e.tube(P, 0.0055, m, 14)
    xb = P[-1][0]
    zb = P[-1][2] - 0.05
    e.tube([P[-1], (xb, 0, zb)], 0.0055, m, 14)
    q = abat(e, 0, 0, [(0.105, -0.165), (0.104, -0.162), (0.022, 0), (0.003, 0.003)], m, 0.0018, 56)
    tourne(q, 6, (0, 1, 0), (0, 0, 0)).Translate(xb, 0, zb + 0.01)
    e.globe(xb - 0.010, 0, zb - 0.10, 0.03, OPALE, 12)


# ----------------------------------------------------------------------------
# Tressages
# ----------------------------------------------------------------------------
def _cotes(e, prof, n, r, mat, cercles=(), cx=0.0, cy=0.0, k=9):
    """Fils verticaux qui suivent un profil [(r, z)], et cercles qui les tiennent."""
    k = max(3, e.nb(k, 4))
    P = [_lisse(prof, i / float(k)) for i in range(k + 1)]
    n = max(12, e.nb(n, 12))
    for j in range(n):
        w = 2 * PI * j / n
        e.tube([(cx + q * math.cos(w), cy + q * math.sin(w), z) for q, z in P], r, mat, 4)
    m = e.pair(40, 16)
    for t in cercles:
        q, z = _lisse(prof, t)
        e.tube([(cx + q * math.cos(2 * PI * i / m), cy + q * math.sin(2 * PI * i / m), z) for i in range(m)], r * 1.25, mat, 6, True)


TRESSEES = {"poire": 0.544, "toupie": 0.607, "cloche": 0.470, "fut": 0.280, "seau": 0.266}


def suspension_tressee(e):
    f, t = e.v["format"], e.mat("tresse", TRESSES)
    if f == "poire":
        P = [(0.150, 0), (0.225, 0.045), (0.268, 0.17), (0.250, 0.30), (0.165, 0.43), (0.095, 0.54), (0.070, 0.68)]
        n, C = 60, (0, 0.27, 1.0)
    elif f == "toupie":
        P = [(0.175, 0), (0.262, 0.05), (0.3005, 0.14), (0.290, 0.235), (0.180, 0.310), (0.092, 0.37), (0.080, 0.492)]
        n, C = 66, (0, 0.32, 0.6, 1.0)
    elif f == "cloche":
        P = [(0.2315, 0), (0.2315, 0.10), (0.215, 0.165), (0.130, 0.205), (0.060, 0.240), (0.050, 0.315)]
        n, C = 56, (0, 0.3, 1.0)
    elif f == "fut":
        P = [(0.137, 0), (0.132, 0.16), (0.124, 0.32), (0.114, 0.484)]
        n, C = 54, (0, 0.5, 1.0)
    else:
        P = [(0.130, 0), (0.122, 0.11), (0.112, 0.22), (0.100, 0.343)]
        n, C = 48, (0, 0.5, 1.0)
    _cotes(e, P, n, 0.0027, t, C)
    h = P[-1][1]
    rc = P[-1][0]
    e.tube([(-rc, 0, h - 0.004), (rc, 0, h - 0.004)], 0.003, METAL)
    cyl(e, 0, 0, 0.018, h - 0.075, h + 0.004, METAL, 24)
    e.globe(0, 0, h - 0.115, 0.042, OPALE, 14)
    fil(e, 0, 0, h)


SARI = {"50": (0.32, 0.32, 0.491), "115": (0.40, 0.40, 1.128), "160": (0.40, 0.40, 1.63)}


def lampadaire_tresse(e):
    f, t, m = e.v["format"], e.mat("tresse", TRESSES), e.mat("acier", METAUX)
    A, _b, Z = SARI[f]
    r = A / 2.0
    h = 0.365 if f == "50" else 0.455
    z0 = Z - h
    P = [(r * 0.45, z0), (r * 0.80, z0 + 0.10 * h), (r * 0.97, z0 + 0.30 * h), (r * 0.985, z0 + 0.55 * h), (r * 0.90, z0 + 0.80 * h), (r * 0.70, z0 + 0.94 * h), (r * 0.42, Z - 0.004)]
    nr = 26 if e.fin else 10
    k = e.pair(40, 16)
    for i in range(nr + 1):
        q, z = _lisse(P, i / float(nr))
        e.tube([(q * math.cos(2 * PI * j / k), q * math.sin(2 * PI * j / k), z) for j in range(k)], 0.0030, t, 4, True)
    for j in range(6):
        w = 2 * PI * (j + 0.5) / 6
        e.tube([((q - 0.004) * math.cos(w), (q - 0.004) * math.sin(w), z) for q, z in [_lisse(P, i / 8.0) for i in range(9)]], 0.003, m, 6)
    e.globe(0, 0, z0 + h * 0.45, 0.055, OPALE, 16)
    e.tube([(0, 0, z0 - 0.004), (0, 0, z0 + h * 0.35)], 0.008, m)
    ze = z0 - 0.004 if f == "50" else z0 - 0.012
    for w in (0, 1):
        c, s = math.cos(PI / 2 * w), math.sin(PI / 2 * w)
        e.tube([(-(r - 0.010) * c, -(r - 0.010) * s, ze), ((r - 0.010) * c, (r - 0.010) * s, ze)], 0.007, m)
        if f != "50":
            e.tube([(-(r - 0.010) * c, -(r - 0.010) * s, 0.10), ((r - 0.010) * c, (r - 0.010) * s, 0.10)], 0.005, m)
        for g in (-1, 1):
            e.tube([(g * (r - 0.0095) * c, g * (r - 0.0095) * s, 0), (g * (r - 0.0095) * c, g * (r - 0.0095) * s, z0 + 0.07 * h)], 0.0095, m, 14)


def lanterne_tressee(e):
    """Grosse lanterne tressée à anse, à poser dehors."""
    t, m = e.mat("tresse", TRESSES), e.mat("acier", METAUX)
    P = [(0.150, 0.004), (0.205, 0.05), (0.226, 0.17), (0.227, 0.33), (0.215, 0.45), (0.170, 0.525), (0.135, 0.545)]
    _cotes(e, P, 84, 0.0030, t, (0.0, 0.18, 0.5, 0.82, 1.0), k=10)
    e.galette(ellipse(0, 0, 0.150, 0.150, e.pair(48, 16)), 0, 0.010, m)
    cyl(e, 0, 0, 0.060, 0.01, 0.17, OPALE, 40, 0.006)
    n = e.nb(18, 7)
    e.tube([(-0.135 * math.cos(PI * i / n), 0, 0.54 + 0.136 * math.sin(PI * i / n)) for i in range(n + 1)], 0.0055, m, 10)


# ----------------------------------------------------------------------------
# Rivage : trois appliques éditées par Boîte à Part, dessinées par Bouchaud Architectes. Cotes de fabrication, reprises
# de editeurs/Boîte à Part/build_rivage.py ; le globe et son col d'après le plan de fabrication et les photos. Aucune mise à l'échelle.
# ----------------------------------------------------------------------------
RIVAGE = {"29": (0.145, 0.29, RIVAGE_29), "22": (0.11, 0.22, RIVAGE_22), "20x50": (0.10, 0.50, RIVAGE_20X50)}   # rayon ou demi-largeur, longueur, terrazzo
R_TROU, R_SERRE, R_GLOBE, R_COL, R_BAGUE = 0.0511 / 2, 0.0511 / 2 - 0.0025, 0.095 / 2, 0.037 / 2, 0.136 / 2
S_BAGUE, S_PLAQUE, CHANFREIN = 0.050, 0.010, 0.010       # saillie de la bague, épaisseur de l'abat-jour, retrait du chanfrein
X_GLOBE = S_BAGUE + S_PLAQUE + 0.0525            # le globe avance de 10 cm devant l'abat-jour
SAILLIE = X_GLOBE + R_GLOBE
IMAGE_RIVAGE = 0.006                             # l'image déborde d'autant du contour : la place du chanfrein et du chant dépliés


def _portee(modele, deg):
    """Du centre de la lampe à celui du demi-cercle bas de la plaque, dans le plan du mur."""
    r, l = RIVAGE[modele][:2]
    a = math.radians(deg)
    return (l - 2 * r) * math.sin(a), -(l - 2 * r) * math.cos(a)


def _taille_rivage(modele):
    def f(v):
        r, (u, h) = RIVAGE[modele][0], _portee(modele, float(v.get("rotation") or 0.0))
        return abs(u) + 2 * r, SAILLIE, abs(h) + 2 * r
    return f


def _terrazzo_plaque(m, r, d):
    """Image de la plaque, à l'échelle, centre de la lampe au centre du demi-cercle haut. La face est projetée ; le chanfrein et le
    chant sont dépliés dans la continuité : ni étirement ni couture sur ce qui se voit."""
    pente = math.sqrt(CHANFREIN ** 2 + 0.007 ** 2)
    c = r + IMAGE_RIVAGE
    m.TextureCoordinates.Clear()
    for i in range(m.Vertices.Count):
        p, n = m.Vertices[i], m.Normals[i]
        x, y, z = float(p.X), float(p.Y), float(p.Z)
        yc = max(-d, min(0.0, y))
        q = math.sqrt(x * x + (y - yc) ** 2)
        k = 1.0
        if n.Z > -0.5 and q > r - CHANFREIN - 1e-5:
            haut = S_BAGUE + S_PLAQUE - z             # sous la face : 0, 7 mm au bas du chanfrein, 10 mm au dos
            k = (r - CHANFREIN + min(1.0, haut / 0.007) * pente + max(0.0, haut - 0.007)) / q
        m.TextureCoordinates.Add((x * k + c) / (2 * c), (yc + (y - yc) * k + d + c) / (2 * c + d))
    return m


def _bague_terrazzo(pas):
    """Bague de 5 cm contre le mur : image enroulée, points doublés à la fermeture du tour et aux arêtes."""
    m, tour_, v = rg.Mesh(), 2 * PI * R_BAGUE, 0.0
    P = [(R_BAGUE, 0), (R_BAGUE, S_BAGUE), (R_BAGUE - 0.010, S_BAGUE), (R_BAGUE - 0.010, 0)]
    lg = [abs(P[i][0] - P[i - 3][0]) + abs(P[i][1] - P[i - 3][1]) for i in range(4)]
    for (r0, z0), (r1, z1), l in zip(P, P[1:] + P[:1], lg):
        b = m.Vertices.Count
        for r, z, t in ((r0, z0, v), (r1, z1, v + l)):
            for j in range(pas + 1):
                a = 2 * PI * (j % pas) / pas
                m.Vertices.Add(rg.Point3d(r * math.cos(a), r * math.sin(a), z))
                if r0 == r1:
                    n = (math.cos(a) * (1 if z1 > z0 else -1), math.sin(a) * (1 if z1 > z0 else -1), 0)
                else:
                    n = (0, 0, 1 if r1 < r0 else -1)
                m.Normals.Add(rg.Vector3f(*n))
                m.TextureCoordinates.Add(j / float(pas), t / (2 * S_BAGUE + 0.020))
        for j in range(pas):
            m.Faces.AddFace(b + j, b + j + 1, b + pas + 2 + j, b + pas + 1 + j)
        v += l
    return m


def rivage(modele):
    r, l, terrazzo = RIVAGE[modele]

    def dessin(e):
        deg = float(e.v.get("rotation") or 0.0)
        # à plat, z = saillie hors du mur, axe de la lampe à l'origine ; le mur est mis debout à la fin
        e.pose(_bague_terrazzo(e.pair(60, 12)), RIVAGE_BAGUE)
        z0, z1, z2 = S_BAGUE, S_BAGUE + 0.003, S_BAGUE + S_PLAQUE           # 3 mm droits, puis chanfrein de 7 x 10 mm
        n, k, d = e.pair(48, 8), e.nb(8, 3), l - 2 * r

        def contour(q):
            haut = [(q * math.cos(PI * i / n), q * math.sin(PI * i / n)) for i in range(n + 1)]
            bas = [(q * math.cos(PI + PI * i / n), -d + q * math.sin(PI + PI * i / n)) for i in range(n + 1)]
            if d < 1e-6:                         # rond : pas de côtés droits, pas de point double
                return haut[:-1] + bas[:-1]
            return haut + [(-q, -d * (i / float(k)) ** 1.5) for i in range(1, k)] + bas + [(q, -d * (1 - i / float(k)) ** 1.5) for i in range(1, k)]

        def anneau(P, z):
            return [rg.Point3d(x, y, z) for x, y in P]
        grand, petit = contour(r), contour(r - CHANFREIN)
        trou = [(R_TROU * x / math.sqrt(x * x + y * y), R_TROU * y / math.sqrt(x * x + y * y)) for x, y in petit]    # un point par rayon : la face reste en quadrilatères
        m = grille_fermee([anneau(trou, z0), anneau(grand, z0), anneau(grand, z1), anneau(petit, z2), anneau(trou, z2)])
        m.Unweld(math.radians(30), True)
        e.pose(_terrazzo_plaque(m, r, d), terrazzo)
        e.anneau(0, 0, [(R_SERRE, z2 - 0.0025), (R_TROU, z2 - 0.0025), (R_TROU, z2 + 0.0015), (R_SERRE, z2 + 0.0015)], LAITON, 48)
        if e.fin:                                # la douille, qu'on devine entre le col et le laiton
            e.tour(0, 0, [(0, 0.002), (R_SERRE - 0.0005, 0.002), (R_SERRE - 0.0005, z2 - 0.004), (0, z2 - 0.004)], ACIER_NOIR, 32)
        a0, g = math.asin(R_COL / R_GLOBE), e.nb(22, 8)
        zc = X_GLOBE - R_GLOBE * math.cos(a0)    # le col entre dans le globe
        prof = [(0, z2 - 0.0035), (R_COL, z2 - 0.0035), (R_COL, zc - 0.0025), (R_COL + 0.0007, zc - 0.0006)]
        prof += [(R_GLOBE * math.sin(a), X_GLOBE - R_GLOBE * math.cos(a)) for a in [a0 + 0.07 + (PI - a0 - 0.07) * i / g for i in range(g)]] + [(0, SAILLIE)]
        e.tour(0, 0, prof, PORCELAINE, 56, 60)
        u, h = _portee(modele, deg)
        for m, _c, _k in e.out:
            if deg:
                tourne(m, deg, (0, 0, 1), (0, 0, 0))
            tourne(m, 90, (1, 0, 0), (0, 0, 0))
            m.Translate(r - min(0.0, u), SAILLIE, r - min(0.0, h))
    return dessin


def _rivage(modele, params=()):
    f = _taille_rivage(modele)
    p = fiche("Rivage " + modele, "Luminaires", rivage(modele), f({}), params, f)
    p["tete"] = True                             # avant les autres luminaires de la sélection
    p["phrase"] = "Applique murale en terrazzo de coquillages, éditée par Boîte à Part, dessinée par Bouchaud Architectes. Le mur est au fond."
    p["meta"] = {"source": "Cotes de fabrication", "author": "Bouchaud Architectes, édition Boîte à Part",
                 "licence": "Libre d'usage pour décrire, représenter et prescrire",
                 "comment": "Prescription, devis, échantillons : manon@boiteapart.com"}
    return p


PIERRE = choix("pierre", "Pierre", ("blanc", "Marbre blanc"), ("noir", "Marbre noir"), ("travertin", "Travertin"))
PIERRE_T = choix("pierre", "Pierre", ("travertin", "Travertin"), ("blanc", "Marbre blanc"), ("noir", "Marbre noir"))


def _haut(T):
    """Dimensions par format ; Z absent du tableau : la hauteur réglée, câble compris."""
    def f(v):
        d = T[v["format"]]
        z = d[2] if len(d) > 2 else None
        return d[0], d[1], (z if z is not None else float(v["ZZYZX"]))
    return f


def _p(*a, **k):
    return fiche(a[0], "Luminaires", a[1], a[2], a[3], k.get("dims"), True)


PIECES = {
    "rivage_29": _rivage("29"),
    "rivage_22": _rivage("22"),
    "rivage_20x50": _rivage("20x50", [("rotation", "Rotation de la plaque (degrés)", "real", 0.0, 0.0, 359.0, None)]),
    "suspension_disque": _p("Suspension disque", suspension_disque, (0.55, 0.55, 1.20), [METAL_L, cable()]),
    "suspension_coupe": _p("Suspension en coupe opale", suspension_coupe, (0.35, 0.35, 1.20), [METAL_J, cable()]),
    "suspension_fonte": _p("Petite suspension de fonte", suspension_fonte, (0.12, 0.12, 0.70), [choix("format", "Forme", ("cone", "Cône"), ("cloche", "Cloche"), ("fut", "Fût"), ("balance", "Balance, deux abat-jour")), METAL_L, cable(0.70)], dims=_haut(FONTE)),
    "suspension_dome": _p("Suspension dôme", suspension_dome, (0.45, 0.45, 1.20), [choix("format", "Format", ("45", "Ø 45 cm"), ("24", "Ø 24 cm"), ("rampe", "Rampe de trois")), METAL_L, cable()], dims=_haut({"45": (0.45, 0.45), "24": (0.24, 0.24), "rampe": (1.46, 0.244)})),
    "suspension_tente": _p("Suspension tente", suspension_tente, (0.40, 0.40, 1.20), [choix("format", "Format", ("40", "Ø 40 cm"), ("28", "Ø 28 cm")), METAL_L, cable()], dims=_haut({"40": (0.40, 0.40), "28": (0.28, 0.28)})),
    "suspension_tournee": _p("Suspension à manche de bois", suspension_tournee, (0.09, 0.09, 0.70), [choix("format", "Format", ("grande", "Grande, 34 cm"), ("petite", "Petite, 25 cm")), ESSENCE, METAL_L, cable(0.70)], dims=_haut({"grande": (0.09, 0.09), "petite": (0.064, 0.064)})),
    "suspension_echancree": _p("Suspension à pan échancré", suspension_echancree, (0.21, 0.21, 0.70), [METAL_L, cable(0.70)]),
    "suspension_jupe": _p("Suspension à bord en vague", suspension_jupe, (0.135, 0.135, 0.70), [METAL_J, cable(0.70)]),
    "suspension_tube": _p("Suspension à cordon noué", suspension_tube, (0.063, 0.063, 0.70), [METAL_L, cable(0.70)]),
    "suspension_borne": _p("Petite suspension conique", suspension_borne, (0.11, 0.11, 0.70), [METAL_L, cable(0.70)]),
    "suspension_ligne": _p("Suspension en tube horizontal", suspension_ligne, (1.35, 0.025, 1.20), [longueur("A", "Longueur", 1.35, 0.60, 3.00), METAL_L, cable()]),
    "suspension_opale": _p("Suspension en verre opale", suspension_opale, (0.45, 0.45, 1.20), [METAL_J, cable()]),
    "suspension_tressee": _p("Suspension tressée", suspension_tressee, (0.544, 0.544, 1.50), [choix("format", "Forme", ("poire", "Poire, Ø 54"), ("toupie", "Toupie, Ø 61"), ("cloche", "Cloche, Ø 47"), ("fut", "Fût, Ø 28"), ("seau", "Seau, Ø 27")), TRESSE, cable(1.50, 0.75)], dims=_haut(dict((k, (d, d)) for k, d in TRESSEES.items()))),
    "lampe_boule": _p("Luminaire à boule de verre", lampe_boule, (0.22, 0.20, 0.41), [choix("format", "Format", ("table", "Lampe à poser"), ("suspension", "Suspension"), ("rampe", "Rampe de quatre boules"), ("potence", "Applique à potence"), ("applique", "Applique ou plafonnier")), METAL_J, cable()], dims=_haut(BOULE)),
    "lampe_lignes": _p("Lampe globe à filets", lampe_lignes, (0.19, 0.19, 0.32), [choix("format", "Format", ("marbre", "À poser, socle de marbre"), ("metal", "À poser, socle de métal"), ("petite", "Petite, sans fil"), ("sol", "Lampadaire"), ("suspension", "Suspension")), PIERRE, METAL_J, cable()], dims=_haut(LIGNES)),
    "lanterne_papier": _p("Lanterne de papier", lanterne_papier, (0.302, 0.302, 1.30), [
        choix("format", "Format", ("lampadaire", "Lampadaire, 130 cm"), ("lampadaire_bas", "Lampadaire bas, 83 cm"), ("table", "Lampe à poser"), ("portable", "Lampe sans fil"), ("suspension", "Suspension, Ø 30"), ("suspension_petite", "Suspension, Ø 18"),
              ("grappe", "Grappe de trois, 61 cm"), ("grappe_petite", "Grappe de trois, 37 cm"), ("applique", "Applique"), ("plafonnier", "Plafonnier"), ("horizontale", "Suspension horizontale")), METAL_L, cable(1.50, 0.85)], dims=_haut(PAPIERS)),
    "lustre_etoile": _p("Lustre à cinq bras", lustre_etoile, (0.75, 0.72, 1.00), [choix("format", "Format", ("76", "Ø 76 cm"), ("46", "Ø 46 cm"), ("96", "Ø 96 cm")), choix("ampoules", "Ampoules rondes", ("oui", "Oui"), ("non", "Non")), METAL_J, cable(1.00)], dims=_haut(ETOILE)),
    "lustre_arbre": _p("Lustre à branches articulées", lustre_arbre, (0.77, 0.06, 1.40), [choix("format", "Format", ("5", "Quatre ampoules, 77 cm"), ("6", "Cinq ampoules, 101 cm")), METAL_J, cable(1.40, 1.20)], dims=_haut(dict((k, d[:2]) for k, d in ARBRE.items()))),
    "lustre_diabolos": _p("Lustre à diabolos", lustre_diabolos, (0.54, 0.49, 0.85), [choix("format", "Format", ("3", "Trois lumières"), ("5", "Cinq lumières"), ("applique", "Applique")), METAL_L, cable(0.85)], dims=_haut(DIABOLO)),
    "lampe_ampoule": _p("Applique et lampe à ampoule nue", lampe_ampoule, (0.10, 0.62, 0.56), [
        choix("format", "Format", ("longue", "Applique, bras de 62 cm"), ("courte", "Applique, bras de 18 cm"), ("potence", "Lampe à poser"), ("tige", "Plafonnier à tige"), ("demi_lune", "Suspension à demi-lune")), METAL_J, cable(0.90)], dims=_haut(NUE)),
    "applique_cone": _p("Applique à cône de fonte", applique_cone, (0.125, 0.18, 0.196), [METAL_L]),
    "lampe_bureau": _p("Lampe de bureau à demi-coupe", lampe_bureau, (0.16, 0.33, 0.38), [choix("format", "Format", ("grande", "38 cm"), ("petite", "21 cm")), METAL_J], dims=_haut(BUREAU)),
    "lampe_carree": _p("Lampe boîte à arêtes de bois", lampe_carree, (0.23, 0.23, 0.49), [choix("format", "Format", ("49", "Haute, 49 cm"), ("30", "Large, 56 cm"), ("24", "Moyenne, 34 cm")), ESSENCE], dims=_haut(CARREE)),
    "lampe_vase": _p("Lampe à corps de grès", lampe_vase, (0.35, 0.35, 0.57), [choix("format", "Format", ("57", "57 cm"), ("37", "37 cm"), ("20", "Sans fil, 20 cm")), choix("gres", "Corps", ("creme", "Crème"), ("noir", "Noir"), ("travertin", "Sable"))], dims=_haut(VASE)),
    "lampe_champignon": _p("Lampe champignon", lampe_champignon, (0.24, 0.24, 0.30), [PIERRE_T, METAL_J]),
    "lampe_disque": _p("Lampe à disque et poignée", lampe_disque, (0.212, 0.212, 0.235), [choix("corps", "Corps", ("opale", "Verre opale"), ("metal", "Métal")), METAL_L]),
    "lampe_poignee": _p("Lampe à anse", lampe_poignee, (0.135, 0.135, 0.245), [METAL_L]),
    "lampe_cone": _p("Lampe à cône incliné", lampe_cone, (0.148, 0.170, 0.253), [METAL_L]),
    "lampe_socle": _p("Lampe à socle cylindrique", lampe_socle, (0.10, 0.10, 0.17), [choix("format", "Forme", ("boule", "Boule"), ("tambour", "Tambour")), choix("corps", "Socle", ("chene", "Chêne"), ("noyer", "Noyer"), ("marbre", "Marbre"), ("laiton", "Laiton"), ("noir", "Noir"))], dims=_haut(SOCLE)),
    "lampe_galet": _p("Lampe galet", lampe_galet, (0.20, 0.20, 0.19), [PIERRE_T]),
    "lampe_phare": _p("Lampe à deux appuis", lampe_phare, (0.13, 0.135, 0.23), [METAL_J]),
    "lampe_visiere": _p("Lampe à visière", lampe_visiere, (0.12, 0.27, 0.52), [choix("format", "Format", ("table", "À poser, 52 cm"), ("sol", "Lampadaire, 120 cm")), PIERRE, METAL_J], dims=_haut(VISIERE)),
    "lampe_aile": _p("Lampe à deux ailes", lampe_aile, (0.27, 0.46, 0.56), [choix("format", "Format", ("table", "À poser, 56 cm"), ("sol", "Lampadaire, 118 cm"), ("mur", "Applique")), METAL_L], dims=_haut(AILE)),
    "liseuse_arc": _p("Liseuse en arc", liseuse_arc, (0.588, 0.256, 1.36), [PIERRE_T, METAL_L]),
    "lampadaire_tresse": _p("Lampadaire tressé", lampadaire_tresse, (0.40, 0.40, 1.128), [choix("format", "Hauteur", ("115", "113 cm"), ("50", "49 cm"), ("160", "163 cm")), TRESSE, METAL_L], dims=_haut(SARI)),
    "lanterne_tressee": _p("Lanterne tressée", lanterne_tressee, (0.458, 0.458, 0.681), [TRESSE, METAL_L]),
}
