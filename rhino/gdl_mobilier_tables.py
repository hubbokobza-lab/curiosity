# -*- coding: utf-8 -*-
"""Tables, tables basses, guéridons et bancs relevés sur plans cotés. Une fonction par meuble, sa fiche dans PIECES ;
les variantes de taille d'un même meuble sont un réglage. Outils et conventions : gdl_mobilier_outils.
Compatible Rhino 7 (IronPython 2.7) et Rhino 9."""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
from gdl_matieres import (ACIER_BLANC, ACIER_NOIR, ACIER_SABLE, CHENE, CHENE_BRUT, CHENE_CLAIR, INOX, LAITON, MARBRE,
                          MARBRE_NOIR, NOYER_FIL, NOYER_FONCE, PIED_FONCE, TRAVERTIN, VERRE, CAOUTCHOUC)
from gdl_mobilier_outils import PI, bande, grille_fermee, choix, courbe, ellipse, fiche, lisse_ferme, longueur, rect, ruban, stade

PIERRES = {"marbre": MARBRE, "noir": MARBRE_NOIR, "travertin": TRAVERTIN}
BOIS = {"chene": CHENE_CLAIR, "noyer": NOYER_FIL, "noir": PIED_FONCE}
PIERRE = choix("matiere", "Pierre", ("marbre", "Marbre blanc"), ("noir", "Marbre noir"), ("travertin", "Travertin"))
ESSENCE = choix("bois", "Bois", ("chene", "Chêne"), ("noyer", "Noyer"), ("noir", "Teinté noir"))


def _tailles(table, cle="format"):
    """dims d'une fiche dont un réglage choisit la taille dans une table."""
    return lambda v: table[v[cle]]


# ----------------------------------------------------------------------------
# Blocs de pierre
# ----------------------------------------------------------------------------
BLOCS = {"bas": (1.00, 0.60, 0.27), "grand": (1.37, 0.76, 0.28), "cube": (0.40, 0.40, 0.40), "haut": (0.30, 0.30, 0.51),
         "socle": (0.30, 0.30, 0.75), "pont": (1.00, 0.35, 0.38)}


def bloc_pierre(e):
    """Panneaux de pierre assemblés d'onglet, sur quatre petits pieds en retrait ; le pont est une dalle sur deux joues."""
    mat, A, B, Z = PIERRES[e.v["matiere"]], e.A, e.B, e.Z
    if e.v["format"] == "pont":
        t = 0.030
        e.bloc(0, A, 0, B, Z - t, Z, mat, 0.0015)
        for x in (0.0, A - t):
            e.bloc(x, x + t, 0, B, 0, Z - t, mat, 0.0015)
        if e.fin:
            e.bloc(t, A - t, 0.02, B - 0.02, Z - t - 0.045, Z - t, mat, 0.0015)
        return
    p = 0.008
    e.bloc(0, A, 0, B, p, Z, mat, 0.0015)
    for x in (0.03, A - 0.03):
        for y in (0.03, B - 0.03):
            e.tour(x, y, [(0, 0), (0.012, 0), (0.012, p + 0.001), (0, p + 0.001)], CAOUTCHOUC, 16)


# ----------------------------------------------------------------------------
# Panneaux croisés à lumière oblongue
# ----------------------------------------------------------------------------
CROISES = {"40": (0.40, 0.40, 0.43), "50": (0.50, 0.50, 0.395), "120x45": (1.20, 0.45, 0.38),
           "rond120": (1.20, 1.20, 0.73), "rond150": (1.50, 1.50, 0.73), "210x110": (2.10, 1.10, 0.73), "280x110": (2.80, 1.10, 0.73)}


def _panneau_oblong(e, L, h, lu, z0, z1, ep, pose, mat):
    """Panneau de largeur L et de hauteur h, centré, percé d'une lumière à bouts ronds de largeur lu."""
    n = 4 * e.nb(8, 2)
    zc, d, r = (z0 + z1) / 2.0, (z1 - z0) / 2.0, lu / 2.0
    dedans, dehors = [], []
    for i in range(4 * n):
        w = 2 * PI * (i + 0.5) / (4 * n)
        c, s = math.cos(w), math.sin(w)
        dedans.append((r * c, zc + (d - r) * (1 if s > 0 else -1) + r * s))
        k = 1.0 / max(abs(c), abs(s))
        dehors.append((L / 2.0 * k * c, h / 2.0 + h / 2.0 * k * s))
    e.cadre(dehors, dedans, -ep / 2.0, ep / 2.0, mat, pose)


def panneaux_croises(e):
    """Plateau mince sur deux panneaux d'acier qui se croisent dans leur lumière ; tables longues : deux piètements en T."""
    f, A, B, Z = e.v["format"], e.A, e.B, e.Z
    acier = {"noir": ACIER_NOIR, "sable": ACIER_SABLE}[e.v["acier"]]
    dessus = {"acier": acier, "chene": CHENE_CLAIR, "marbre": MARBRE}[e.v["plateau"]]
    cx, cy = A / 2.0, B / 2.0
    t = 0.0045 if e.v["plateau"] == "acier" else 0.020
    rond = f in ("40", "50", "rond120", "rond150")
    if rond:
        e.tour(cx, cy, [(0, Z - t), (cx - 0.002, Z - t), (cx, Z - t + 0.0015), (cx, Z - 0.0015), (cx - 0.002, Z), (0, Z)], dessus, 72)
    else:
        e.bloc(0, A, 0, B, Z - t, Z, dessus, 0.0015)
    h = Z - t
    if rond:
        L = {"40": 0.395, "50": 0.355, "rond120": 0.86, "rond150": 0.92}[f]
        lu, m = (0.085, 0.052) if Z < 0.6 else (0.16, 0.11)
        ep = 0.004 if Z < 0.6 else 0.030
        for w in (45, 135) if Z > 0.6 else (0, 90):
            c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
            _panneau_oblong(e, L, h, lu, m, h - m, ep, lambda x, z, y, c=c, s=s: rg.Point3d(cx + x * c - y * s, cy + x * s + y * c, z), acier)
        return
    # deux T : un panneau en travers, un demi-panneau vers le bout de la table
    k = {"120x45": (0.223, 0.505, 0.255), "210x110": (0.334, 0.674, 0.68), "280x110": (0.334, 0.674, 0.68)}[f]
    if f == "280x110":
        k = (0.55, 0.89, 0.68)
    basse = Z < 0.6
    lu, m, ep = (0.085, 0.045, 0.020) if basse else (0.16, 0.11, 0.030)
    n = e.nb(12, 4)
    for s in (-1, 1):
        _panneau_oblong(e, k[2], h, lu, m, h - m, ep, lambda x, z, y, s=s: rg.Point3d(cx + s * k[0] + y, cy + x, z), acier)
        r = lu / 2.0
        bord = [(0.0, 0.0), (0.0, m)] + [(r * math.sin(PI / 2 * i / n), m + r * (1 - math.cos(PI / 2 * i / n))) for i in range(n + 1)]
        bord += [(q, h - z) for q, z in bord[::-1]]
        e.pose(bande(bord, [(k[1] - k[0], z) for _q, z in bord], -ep / 2.0, ep / 2.0,
                     lambda q, z, y, s=s: rg.Point3d(cx + s * (k[0] + q), cy + y, z)), acier)


# ----------------------------------------------------------------------------
# Tables basses de pierre et de bois
# ----------------------------------------------------------------------------
DUO = {"duo": (1.116, 0.896, 0.35), "grande": (0.80, 0.70, 0.35), "petite": (0.70, 0.53, 0.225)}


def duo_equerre(e):
    """Dalle en porte-à-faux sur une joue pleine et un voile en T : une table, ou deux tables imbriquées."""
    mat, t = PIERRES[e.v["matiere"]], 0.0178
    f = e.v["format"]
    if f != "petite":
        y0 = 0.196 if f == "duo" else 0.0
        e.bloc(t, 0.80, y0, y0 + 0.70, 0.35 - t, 0.35, mat, 0.001)
        e.bloc(0, t, y0, y0 + 0.70, 0, 0.35, mat, 0.001)
        e.bloc(t, 0.708, y0 + 0.341, y0 + 0.359, 0, 0.35 - t, mat, 0.001)
    if f != "grande":
        x0 = 0.4163 if f == "duo" else 0.0
        e.bloc(x0, x0 + 0.70, t, 0.53, 0.225 - t, 0.225, mat, 0.001)
        e.bloc(x0, x0 + 0.70, 0, t, 0, 0.225, mat, 0.001)
        e.bloc(x0 + 0.341, x0 + 0.359, t, 0.438, 0, 0.225 - t, mat, 0.001)


def plateau_bas(e):
    """Planche épaisse sur deux patins en retrait."""
    mat, t = BOIS[e.v["bois"]], 0.028
    e.bloc(0, e.A, 0, e.B, e.Z - t, e.Z, mat, 0.002)
    for x in (0.115 * e.A / 0.78, e.A - 0.115 * e.A / 0.78 - t):
        e.bloc(x, x + t, 0, e.B, 0, e.Z - t, mat, 0.002)


def table_haricot(e):
    """Plateau en haricot à bord tombé, quatre pieds en amande évasés vers le haut."""
    mat, A, B, Z = BOIS[e.v["bois"]], e.A, e.B, e.Z
    # contour relevé, de 0 à 1 dans l'emprise
    c = [(0.50, 0.265), (0.60, 0.24), (0.70, 0.165), (0.80, 0.06), (0.90, 0.02), (0.975, 0.115), (1.0, 0.30), (0.965, 0.50),
         (0.87, 0.70), (0.74, 0.86), (0.58, 0.965), (0.43, 0.99), (0.29, 0.935), (0.16, 0.81), (0.06, 0.62), (0.005, 0.40),
         (0.01, 0.20), (0.075, 0.055), (0.18, -0.005), (0.29, 0.045), (0.38, 0.15), (0.44, 0.23)]
    # le creux est à l'arrière ; paires de bord à bord : du bout droit au bout gauche
    n = e.nb(6, 2)
    P = lisse_ferme([(x * A, B - y * B) for x, y in c], n)
    k = 6 * n                                     # le tour commence au bout droit
    P = P[k:] + P[:k]
    P = P[::-1]
    if len(P) % 2:
        P = P[:-1]
    e.galette(P, Z - 0.035, Z, mat, 0.006, 0.012, paires=True)
    for x, y, w in ((0.115, 0.76, 48), (0.90, 0.75, -42), (0.24, 0.20, -50), (0.775, 0.235, 40)):
        c_, s_ = math.cos(math.radians(w)), math.sin(math.radians(w))
        cx, cy = x * A, y * B
        axe = ellipse(0, 0, 0.044, 0.017, e.pair(24, 8), 1.6)

        def pose(u, v, z, cx=cx, cy=cy, c_=c_, s_=s_):
            q = 0.72 + 0.28 * z / (Z - 0.03)
            return rg.Point3d(cx + q * (u * c_ - v * s_), cy + q * (u * s_ + v * c_), z)
        e.galette(axe, 0, Z - 0.030, mat, 0, 0, pose=pose, arete=50)


def table_poteaux(e):
    """Disque à chant arrondi sur trois gros poteaux ronds."""
    mat, r = BOIS[e.v["bois"]], e.A / 2.0
    Z, t = e.Z, 0.034
    a = 0.010
    q = [(a * (1 - math.cos(PI / 2 * i / 4.0)), a * (1 - math.sin(PI / 2 * i / 4.0))) for i in range(5)] if e.n else [(0, 0)]
    e.tour(r, r, [(0, Z - t)] + [(r - d, Z - t + z) for d, z in q[::-1]] + [(r - d, Z - z) for d, z in q] + [(0, Z)], mat, 88)
    for i in range(3):
        w = PI / 2 + 2 * PI * i / 3
        rp = 0.0505
        e.tour(r + (r - 0.054) * math.cos(w), r + (r - 0.054) * math.sin(w), [(0, 0), (rp - 0.002, 0), (rp, 0.002), (rp, Z - t), (0, Z - t)], mat, 40)


def table_cadre_bois(e):
    """Plateau à coins ronds sur quatre pieds cylindriques reliés par des traverses."""
    mat, A, B, Z = BOIS[e.v["bois"]], e.A, e.B, e.Z
    e.bloc(0, A, 0, B, Z - 0.022, Z, mat, 0.006, 0.07)
    p, r = 0.16, 0.040
    for x in (p, A - p):
        for y in (p, B - p):
            e.fuseau((x, y, 0), (x, y, Z - 0.022), r, r, mat, 24)
    for x in (p, A - p):
        e.bloc(x - 0.014, x + 0.014, p, B - p, 0.145, 0.245, mat, 0.004)
    for y in (p, B - p):
        e.bloc(p, A - p, y - 0.014, y + 0.014, 0.145, 0.245, mat, 0.004)


# ----------------------------------------------------------------------------
# Tables basses légères
# ----------------------------------------------------------------------------
def table_ovale(e):
    """Plateau à bouts ronds tenu entre quatre pieds qui affleurent ses longs côtés, ceinture mince."""
    A, B, Z = e.A, e.B, e.Z
    mat = BOIS[e.v["bois"]]
    dessus = MARBRE if e.v["plateau"] == "marbre" else mat
    b = 0.022
    e.galette(stade(0, A, b, B - b, e.nb(12, 4)), Z - 0.014, Z - 0.002, dessus, 0.002)
    xp = 0.245 * A
    for x in (xp, A - xp):
        for y in (0.0145, B - 0.0145):
            e.fuseau((x, y, 0), (x, y, Z), 0.0115, 0.0145, mat, 18)
        e.bloc(x - 0.009, x + 0.009, 0.0145, B - 0.0145, Z - 0.055, Z - 0.014, mat, 0.002)
    for y in (0.0145, B - 0.0145):
        e.bloc(xp, A - xp, y - 0.009, y + 0.009, Z - 0.055, Z - 0.014, mat, 0.002)


NONO = {"grande": (0.965, 0.60, 0.35), "petite": (0.75, 0.52, 0.25)}


def table_rebord(e):
    """Plateau de tôle à rebord relevé, sur quatre pieds de fil au milieu des côtés."""
    A, B, Z = e.A, e.B, e.Z
    mat = {"noir": ACIER_NOIR, "blanc": ACIER_BLANC, "sable": ACIER_SABLE}[e.v["acier"]]
    r = 0.006
    n = e.nb(12, 4)
    b, t = 2 * r, 0.003
    bord = 0.028
    e.galette(stade(b, A - b, b, B - b, n), Z - bord, Z - bord + t, mat, 0, 0)
    e.cadre(stade(b, A - b, b, B - b, n), stade(b + t, A - b - t, b + t, B - b - t, n), Z - bord, Z, mat)
    for x, y, dx, dy in ((r, B / 2.0, 1, 0), (A - r, B / 2.0, -1, 0), (A / 2.0, r, 0, 1), (A / 2.0, B - r, 0, -1)):
        m = (A / 2.0, B / 2.0, Z - bord - r)
        e.fer([((x, y, 0), 0, 0), ((x, y, Z - bord - r), 0.018, 0.55), m], r, mat)


GALETS = {"90": (0.90, 0.90), "120": (1.20, 1.20), "120x60": (1.20, 0.60)}


def table_disque_doux(e):
    """Plateau au dessous galbé, chant fin, sur des pieds ronds à patin."""
    A, B, Z = e.A, e.B, e.Z
    mat = BOIS[e.v["bois"]]
    n = e.pair(72, 16)
    ov = e.v["format"] == "120x60"

    def contour(d):
        return stade(d, A - d, d, B - d, n // 4) if ov else ellipse(A / 2.0, B / 2.0, A / 2.0 - d, B / 2.0 - d, n)
    pr = [(0.085, Z - 0.030), (0.040, Z - 0.026), (0.012, Z - 0.017), (0.002, Z - 0.010), (0.0, Z - 0.006), (0.002, Z - 0.001), (0.006, Z)]
    e.pose(grille_fermee([[rg.Point3d(x, y, z) for x, y in contour(d)] for d, z in pr], rg.Point3d(A / 2.0, B / 2.0, Z - 0.030), rg.Point3d(A / 2.0, B / 2.0, Z)), mat)
    if ov:
        pieds = [(x, y) for x in (0.15, A - 0.15) for y in (0.15, B - 0.15)]
    else:
        pieds = [(A / 2.0 + 0.72 * A / 2.0 * math.cos(w), B / 2.0 + 0.72 * B / 2.0 * math.sin(w)) for w in [PI / 4 + PI / 2 * i for i in range(4)]]
    for x, y in pieds:
        e.tour(x, y, [(0, 0), (0.027, 0), (0.029, 0.003), (0.027, 0.012), (0.016, 0.026), (0.0135, 0.045), (0.0135, Z - 0.026), (0, Z - 0.026)], mat, 24, 50)


EMPILEES = {"50": (0.53, 0.55, 0.43), "70": (0.73, 0.75, 0.38), "90": (0.90, 0.95, 0.33)}


def table_trois_montants(e):
    """Plateau rond pris entre trois montants extérieurs, relié plus bas par une ceinture circulaire."""
    D = {"50": 0.50, "70": 0.70, "90": 0.90}[e.v["format"]]
    mat, Z, r = BOIS[e.v["bois"]], e.Z, D / 2.0
    cx, cy = e.A / 2.0, e.B - r
    e.tour(cx, cy, [(0, Z - 0.022), (r - 0.003, Z - 0.022), (r, Z - 0.019), (r, Z - 0.003), (r - 0.003, Z), (0, Z)], mat, 80)
    e.anneau(cx, cy, [(r - 0.030, Z - 0.095), (r - 0.012, Z - 0.095), (r - 0.012, Z - 0.062), (r - 0.030, Z - 0.062)], mat, 80)
    for i in range(3):
        w = -PI / 2 + 2 * PI * i / 3
        c, s = math.cos(w), math.sin(w)

        def pose(x, y, z, c=c, s=s):
            q = r + 0.016 + x + 0.034 * (1 - min(1.0, z / (Z - 0.03))) * (1 if D < 0.8 else 0.7) - 0.018
            return rg.Point3d(cx + q * c - y * s, cy + q * s + y * c, z)
        # montant, et le tenon qui porte le plateau
        e.bloc(-0.012, 0.016, -0.021, 0.021, 0, Z - 0.004, mat, 0.005, 0.009, pose, 2)
        e.bloc(-0.075, 0.0, -0.013, 0.013, Z - 0.050, Z - 0.022, mat, 0.004, None, lambda x, y, z, c=c, s=s: rg.Point3d(cx + (r + x) * c - y * s, cy + (r + x) * s + y * c, z))


GALERIE = {"45": (0.43, 0.44, 0.47), "60": (0.43, 0.44, 0.62)}


def table_galerie(e):
    """Petite table pliante : plateau rond bordé d'une galerie aux trois quarts, compas de tube à trois pieds."""
    Z = e.Z
    h = Z - 0.02
    mat = LAITON if e.v["metal"] == "laiton" else ACIER_NOIR
    cx, r = e.A / 2.0, 0.205
    cy = e.B - r - 0.010
    e.tour(cx, cy, [(0, h - 0.010), (r, h - 0.010), (r, h), (0, h)], {"verre": VERRE, "noyer": NOYER_FIL}[e.v["plateau"]], 72)
    n = e.nb(48, 12)
    arc = [(cx + (r + 0.005) * math.cos(w), cy + (r + 0.005) * math.sin(w)) for w in [math.radians(-35 + 250.0 * i / n) for i in range(n + 1)]]
    for z in (h + 0.012, h - 0.018):
        e.tube([(x, y, z) for x, y in arc], 0.005, mat, 8)
    for q in (0, n // 3, 2 * n // 3, n):
        e.tube([(arc[q][0], arc[q][1], h - 0.018), (arc[q][0], arc[q][1], h + 0.012)], 0.004, mat, 8)
    e.fer([(cx, cy + 0.19, h - 0.016), (cx, cy - 0.10, h - 0.016)], 0.006, mat)
    # pied avant long, deux pieds arrière qui s'y articulent
    e.fer([((cx, cy + 0.11, h - 0.020), 0, 0), ((cx, cy - 0.02, h - 0.045), 0.05, 0.6), ((cx, 0.012, 0.0), 0, 0)], 0.0085, mat)
    zz = 0.60 * h
    yy = cy - 0.02 - (cy - 0.032) * (h - 0.045 - zz) / (h - 0.045)
    e.tube([(cx - 0.022, yy, zz), (cx + 0.022, yy, zz)], 0.012, mat)
    for s in (-1, 1):
        e.fer([((cx + s * 0.016, yy, zz), 0, 0), ((cx + s * 0.155, cy + 0.17, 0.045), 0.03, 0.6), ((cx + s * 0.175, cy + 0.195, 0.0), 0, 0)], 0.007, mat)


def table_triangle(e):
    """Table basse à trois côtés galbés et rabattus, trois pieds fuselés."""
    mat, A, B, Z = BOIS[e.v["bois"]], e.A, e.B, e.Z
    s = [(0.005, 0.045), (A - 0.005, 0.045), (A / 2.0, B)]
    P = []
    n = e.nb(14, 4)
    for i in range(3):
        a, b = s[i], s[(i + 1) % 3]
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        for j in range(n):
            t = j / float(n)
            g = 0.045 * 4 * t * (1 - t)
            P.append((a[0] + (b[0] - a[0]) * t + (b[1] - a[1]) / l * g, a[1] + (b[1] - a[1]) * t - (b[0] - a[0]) / l * g))
    e.galette(P, Z - 0.020, Z, mat, 0.004, 0.010)
    c = (A / 2.0, 0.045 + (B - 0.045) / 3.0)
    for x, y in s:
        q = (x + (c[0] - x) * 0.17, y + (c[1] - y) * 0.17)
        e.fuseau((q[0], q[1], 0), (q[0], q[1], Z - 0.018), 0.0085, 0.016, mat, 16)


def table_tambour(e):
    """Plateau épais en tambour, tourné, sur quatre pieds ronds entretoisés."""
    mat, r, Z = BOIS[e.v["bois"]], e.A / 2.0, e.Z
    h = 0.115
    e.tour(r, r, [(0, Z - h), (r - 0.008, Z - h), (r, Z - h + 0.008), (r, Z - 0.012), (r - 0.004, Z - 0.004), (r - 0.012, Z), (r - 0.030, Z - 0.004), (0, Z - 0.004)], mat, 88)
    e.tour(r, r, [(0, Z - 0.005), (0.018, Z - 0.005), (0.018, Z + 0.004), (0.014, Z + 0.008), (0, Z + 0.008)], LAITON, 28)
    for i in range(4):
        w = PI / 4 + PI / 2 * i
        x, y = r + 0.78 * r * math.cos(w), r + 0.78 * r * math.sin(w)
        e.fuseau((x, y, 0), (x, y, Z - h), 0.013, 0.013, mat, 16)
        if i < 2:
            e.tube([(x, y, 0.09), (2 * r - x, 2 * r - y, 0.09)], 0.007, mat)


def table_croisillon(e):
    """Table basse pliante : plateau à coins ronds sur deux paires de pieds croisés, patins et traverses."""
    mat, A, B, Z = BOIS[e.v["bois"]], e.A, e.B, e.Z
    e.bloc(0, A, 0, B, Z - 0.024, Z, mat, 0.005, 0.03)
    if e.fin:
        for y in (0.10, B - 0.10):
            e.bloc(0.20, A - 0.20, y - 0.022, y + 0.022, Z - 0.050, Z - 0.022, mat, 0.004)
    for x in (0.25, A - 0.25):
        for s, dx in ((1, -0.013), (-1, 0.013)):
            ya, yb = (0.07, B - 0.09) if s > 0 else (B - 0.07, 0.09)
            e.latte((x + dx, ya, 0.025), (x + dx, yb, Z - 0.035), 0.034, 0.023, mat, (1, 0, 0), 0.006)
        e.tube([(x - 0.030, B / 2.0, Z / 2.0 - 0.004), (x + 0.030, B / 2.0, Z / 2.0 - 0.004)], 0.008, LAITON, 14)
    for y in (0.07, B - 0.07):
        e.saucisse([(0.21, y, 0.020), (A / 2.0, y, 0.020), (A - 0.21, y, 0.020)], 0.040, 0.040, mat, 16, 2.4)


def table_cage(e):
    """Cage de tube : montants cintrés vers le socle, plateau carré à coins ronds posé dessus."""
    A, B, Z = e.A, e.B, e.Z
    mat = {"noir": ACIER_NOIR, "blanc": ACIER_BLANC}[e.v["acier"]]
    e.galette(rect(0, A, 0, B, 0.10, e.nb(8, 3)), Z - 0.012, Z, {"marbre": MARBRE, "noyer": NOYER_FIL, "acier": mat}[e.v["plateau"]], 0.002)
    r, k = 0.0042, 0.10
    zt = Z - 0.012 - r
    n = e.nb(8, 3)
    c = rect(r, A - r, r, B - r, k, n)
    e.tube([(x, y, zt) for x, y in c], r, mat, 8, True)
    for a in (0.095, 0.335):
        for u in ((lambda t, z, a=a: (t, a * B / 0.43, z)), (lambda t, z, a=a: (a * A / 0.43, t, z))):
            L = A
            e.fer([(u(r, zt), 0, 0), (u(r, r), k, 0.55), (u(L - r, r), k, 0.55), (u(L - r, zt), 0, 0)], r, mat, 8)


YEH = {"basse": (0.55, 0.32, 0.51), "haute": (0.40, 0.44, 0.79)}


def console_deux_pieds(e):
    """Tablette appuyée au mur par un dosseret en arc, deux pieds de tube inclinés. Le mur est en y = profondeur."""
    A, B = e.A, e.B
    h = 0.45 if e.v["format"] == "basse" else 0.71
    mat = {"noir": ACIER_NOIR, "blanc": ACIER_BLANC, "sable": ACIER_SABLE}[e.v["acier"]]
    n = e.nb(28, 8)
    if e.v["format"] == "basse":             # demi-lune
        P = [(A, B)] + [(A / 2.0 + A / 2.0 * math.cos(w), B - B * math.sin(w)) for w in [PI * i / n for i in range(1, n)]] + [(0, B)]
        P = P[::-1]
    else:
        P = rect(0, A, 0, B, 0.19, n // 3)
    e.galette(P, h - 0.004, h, mat, 0, 0)
    m = e.Z - h
    dos = [(0.04 * A, h)] + [(A / 2.0 - 0.46 * A * math.cos(w), h + m * math.sin(w)) for w in [PI * i / n for i in range(1, n)]] + [(0.96 * A, h)]
    e.galette(dos, 0, 0.004, mat, 0, 0, lambda x, z, y: rg.Point3d(x, B - y, z))
    for s in (-1, 1):
        e.tube([(A / 2.0 + s * 0.43 * A, 0.06, 0), (A / 2.0 + s * 0.30 * A, 0.24 * B + 0.05, h - 0.004)], 0.008, mat)


def banc_tablette(e):
    """Banc court à assise à coins doux, quatre pieds inclinés et un barreau d'entretoise."""
    mat, A, B, Z = BOIS[e.v["bois"]], e.A, e.B, e.Z
    c = ellipse(A / 2.0, B / 2.0, A / 2.0, B / 2.0, e.pair(64, 16), 4.5)
    e.galette(c, Z - 0.022, Z, mat, 0.006, 0.010)
    P = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = (A / 2.0 + sx * (0.455 * A), B / 2.0 + sy * 0.42 * B, 0.0)
            b = (A / 2.0 + sx * (0.36 * A), B / 2.0 + sy * 0.34 * B, Z - 0.020)
            e.fuseau(a, b, 0.0105, 0.0145, mat, 16)
            t = 0.74
            P[sx, sy] = tuple(q + (w - q) * t for q, w in zip(a, b))
    for sx in (-1, 1):
        e.tube([P[sx, -1], P[sx, 1]], 0.0075, mat)
    e.tube([tuple((a + b) / 2.0 for a, b in zip(P[-1, -1], P[-1, 1])), tuple((a + b) / 2.0 for a, b in zip(P[1, -1], P[1, 1]))], 0.0075, mat)


# ----------------------------------------------------------------------------
# Plateau galet sur deux coques galbées
# ----------------------------------------------------------------------------
COQUES = {"55x45": (0.55, 0.45, 0.34), "70x55": (0.70, 0.55, 0.34), "70x55h": (0.70, 0.55, 0.46), "100x60": (1.00, 0.60, 0.46), "240x120": (2.40, 1.20, 0.74)}


def table_coques(e):
    """Plateau en superellipse à dessous biseauté, porté par deux coques demi-rondes qui se resserrent vers le haut."""
    mat, A, B, Z = BOIS[e.v["bois"]], e.A, e.B, e.Z
    grand = A > 1.5
    t = 0.030 if grand else 0.020
    e.galette(ellipse(A / 2.0, B / 2.0, A / 2.0, B / 2.0, e.pair(96, 20), 2.7), Z - t, Z, mat, 0.003, t * 0.75)
    h = Z - t
    if grand:
        x0, l0, l1, lp = 0.40, 0.42, 0.34, 0.62
    elif A > 0.9:
        x0, l0, l1, lp = 0.155, 0.150, 0.125, 0.44
    else:
        x0, l0, l1, lp = A / 2.0 - 0.152 * A / 0.55 * 0.95, 0.145 * A / 0.55, 0.125 * A / 0.55, 0.60 * B
    n = e.nb(26, 8)
    ep = 0.030 if grand else 0.018
    for s in (-1, 1):
        axe = [(l0 * (1 - math.cos(q)), 0.5 * math.sin(q)) for q in [PI / 2 * (2.0 * i / n - 1) for i in range(n + 1)]]

        def pose(x, y, z, s=s):
            k = z / h
            l = l0 + (l1 - l0) * k
            return rg.Point3d(A / 2.0 + s * (x * l / l0 - (A / 2.0 - x0) + (l0 - l) * 0.6), B / 2.0 + y * lp * (1.0 - 0.14 * k), z)
        e.galette(ruban(axe, ep / 2.0), 0, h, mat, 0, 0, pose, True)


# ----------------------------------------------------------------------------
# Tables rondes
# ----------------------------------------------------------------------------
RALLONGES = {"0": 1.17, "1": 1.67, "2": 2.17}


def table_rallonges(e):
    """Table ronde qui s'allonge : demi-disques et rallonges de lames, quatre pieds en planche posés de biais."""
    mat, A, B, Z = BOIS[e.v["bois"]], e.A, e.B, e.Z
    r, t, j = B / 2.0, 0.030, 0.0008
    k = int(e.v["rallonges"])
    n = e.nb(40, 10)
    for s in (-1, 1):
        x = r if s < 0 else A - r
        P = [(x + s * (j + (r - j) * math.sin(PI * i / n)), r - s * r * math.cos(PI * i / n)) for i in range(n + 1)]
        e.galette(P, Z - t, Z, mat, 0.002, 0.016)
    for i in range(k):
        e.bloc(r + 0.50 * i + j, r + 0.50 * (i + 1) - j, 0, B, Z - t, Z, mat, 0.002)
    ax, ay = max(0.273, A / 2.0 - 0.383), 0.273
    for sx in (-1, 1):
        for sy in (-1, 1):
            w = PI / 4 * sx * sy
            c, s = math.cos(w), math.sin(w)
            e.bloc(-0.0175, 0.0175, -0.083, 0.083, 0, Z - t, mat, 0.004, 0.008,
                   lambda x, y, z, c=c, s=s, sx=sx, sy=sy: rg.Point3d(A / 2.0 + sx * ax + x * c - y * s, r + sy * ay + x * s + y * c, z))
    for y in (r - 0.20, r + 0.20):
        e.bloc(A / 2.0 - ax, A / 2.0 + ax, y - 0.014, y + 0.014, Z - t - 0.055, Z - t, mat, 0.003)
    if k == 2:
        e.fuseau((A / 2.0, r, 0), (A / 2.0, r, Z - t), 0.030, 0.030, mat, 24)


def table_pierre_taillee(e):
    """Table de café : plateau de pierre au chant éclaté, colonne et plaque de sol en acier."""
    mat, r, Z = PIERRES[e.v["matiere"]], e.A / 2.0, e.Z
    n = e.pair(64, 20)
    al = [0.5 + 0.5 * math.sin(12.9 * i + 3.1 * math.sin(4.7 * i)) for i in range(n)]
    t = 0.020
    an = []
    for d, z, q in ((0.012, Z - t, 0.9), (0.004, Z - 0.65 * t, 1.0), (0.0, Z - 0.35 * t, 0.7), (0.003, Z, 0.5)):
        an.append([rg.Point3d(r + (r - d - 0.012 * q * al[(i * (1 if q != 1.0 else 3)) % n]) * math.cos(2 * PI * i / n),
                              r + (r - d - 0.012 * q * al[(i * (1 if q != 1.0 else 3)) % n]) * math.sin(2 * PI * i / n), z) for i in range(n)])
    m = grille_fermee(an, rg.Point3d(r, r, Z - t), rg.Point3d(r, r, Z))
    m.Unweld(math.radians(18), True)
    e.pose(m, mat)
    e.tour(r, r, [(0, 0), (0.220, 0), (0.2225, 0.002), (0.2225, 0.006), (0.220, 0.008), (0, 0.008)], INOX, 64)
    e.tour(r, r, [(0, 0.008), (0.032, 0.008), (0.032, Z - t - 0.006), (0.15, Z - t - 0.006), (0.15, Z - t), (0, Z - t)], INOX, 40)


def gueridon_bras(e):
    """Colonne réglable à plateau rond, embase disque et petite tablette sur un bras."""
    r, Z = e.A / 2.0, e.Z
    mat = {"noir": ACIER_NOIR, "blanc": ACIER_BLANC}[e.v["acier"]]
    bois = BOIS[e.v["bois"]]
    x = r
    e.tour(x, r, [(0, 0), (0.195, 0), (0.197, 0.002), (0.197, 0.006), (0.195, 0.008), (0, 0.008)], mat, 60)
    e.tour(x, r, [(0, 0.008), (0.019, 0.008), (0.019, 0.40 * Z), (0.0225, 0.40 * Z), (0.0225, Z - 0.012), (0, Z - 0.012)], mat, 24)
    e.tour(x, r, [(0, Z - 0.012), (r - 0.008, Z - 0.012), (r, Z - 0.004), (r - 0.002, Z), (0, Z)], bois, 72)
    z = Z - 0.075
    e.fer([((x, r, z), 0, 0), ((x + 0.115, r, z + 0.008), 0, 0)], 0.007, mat)
    e.tour(x + 0.135, r, [(0, z + 0.010), (0.070, z + 0.010), (0.075, z + 0.022), (0, z + 0.014)], mat, 36)


def cube_arrondi(e):
    """Table d'appoint pleine : volume plaqué dont un angle est arrondi, plateau séparé par un joint creux."""
    mat, A, B, Z = BOIS[e.v["bois"]], e.A, e.B, e.Z
    n = e.nb(10, 3)
    for z0, z1, d in ((0.010, Z - 0.034, 0.0), (Z - 0.034, Z - 0.030, 0.006), (Z - 0.030, Z, 0.0)):
        P = [(A - d, d), (A - d, B - d)] + [(d + 0.09 - 0.09 * math.sin(PI / 2 * i / n), B - d - 0.09 + 0.09 * math.cos(PI / 2 * i / n)) for i in range(n + 1)] + [(d, d)]
        e.galette(P, z0, z1, mat, 0.0015 if not d else 0)
    for x in (0.03, A - 0.03):
        for y in (0.03, B - 0.03 if x > 0.1 else B - 0.10):
            e.tour(x, y, [(0, 0), (0.010, 0), (0.010, 0.011), (0, 0.011)], CAOUTCHOUC, 14)


# ----------------------------------------------------------------------------
# Fiches
# ----------------------------------------------------------------------------
ACIER3 = choix("acier", "Acier", ("noir", "Noir"), ("blanc", "Blanc"), ("sable", "Sable"))
PIECES = {
    "bloc_pierre": fiche("Table basse en bloc de pierre", "Tables basses", bloc_pierre, BLOCS["bas"], [
        choix("format", "Format", ("bas", "Bas, 100 × 60"), ("grand", "Grand, 137 × 76"), ("cube", "Cube, 40"), ("haut", "Haut, 30 × 51"), ("socle", "Socle, 30 × 75"), ("pont", "Pont, 100 × 35")), PIERRE], _tailles(BLOCS)),
    "gueridon_croise": fiche("Guéridon à panneaux croisés", "Tables basses", panneaux_croises, CROISES["40"], [
        choix("format", "Format", ("40", "Ø 40, haut 43"), ("50", "Ø 50, haut 39,5"), ("120x45", "120 × 45, haut 38")),
        choix("plateau", "Plateau", ("acier", "Acier"), ("chene", "Chêne"), ("marbre", "Marbre")), choix("acier", "Acier", ("noir", "Noir"), ("sable", "Sable"))], _tailles(CROISES)),
    "table_croisee": fiche("Table à panneaux croisés", "Tables", panneaux_croises, CROISES["210x110"], [
        choix("format", "Format", ("210x110", "210 × 110"), ("280x110", "280 × 110"), ("rond120", "Ø 120"), ("rond150", "Ø 150")),
        choix("plateau", "Plateau", ("chene", "Chêne"), ("marbre", "Marbre")), choix("acier", "Acier", ("noir", "Noir"), ("sable", "Sable"))], _tailles(CROISES)),
    "tables_equerre": fiche("Tables basses en équerre", "Tables basses", duo_equerre, DUO["duo"], [
        choix("format", "Composition", ("duo", "Les deux"), ("grande", "La grande"), ("petite", "La petite")),
        choix("matiere", "Pierre", ("travertin", "Travertin"), ("marbre", "Marbre blanc"), ("noir", "Marbre noir"))], _tailles(DUO)),
    "plateau_bas": fiche("Table basse à patins", "Tables basses", plateau_bas, (0.78, 0.475, 0.14), [longueur("A", "Longueur", 0.78, 0.60, 1.40), longueur("B", "Largeur", 0.475, 0.35, 0.80), ESSENCE]),
    "table_haricot": fiche("Table basse haricot", "Tables basses", table_haricot, (1.17, 0.78, 0.403), [longueur("A", "Longueur", 1.17, 0.90, 1.40), ESSENCE],
                           lambda v: (v["A"], v["A"] * 0.78 / 1.17, 0.403)),
    "table_poteaux": fiche("Table basse à trois poteaux", "Tables basses", table_poteaux, (1.00, 1.00, 0.336), [longueur("A", "Diamètre", 1.00, 0.60, 1.20), ESSENCE], lambda v: (v["A"], v["A"], 0.336)),
    "table_basse_cadre": fiche("Table basse à gros pieds ronds", "Tables basses", table_cadre_bois, (1.00, 1.00, 0.36), [longueur("A", "Longueur", 1.00, 0.70, 1.40), longueur("B", "Largeur", 1.00, 0.70, 1.20), ESSENCE]),
    "table_basse_ovale": fiche("Table basse à bouts ronds", "Tables basses", table_ovale, (1.30, 0.67, 0.35), [
        longueur("A", "Longueur", 1.30, 1.00, 1.60), choix("plateau", "Plateau", ("bois", "Bois"), ("marbre", "Marbre")), ESSENCE]),
    "table_basse_rebord": fiche("Table basse à rebord", "Tables basses", table_rebord, NONO["grande"], [choix("format", "Format", ("grande", "Grande, 96 × 60"), ("petite", "Petite, 75 × 52")), ACIER3], _tailles(NONO)),
    "table_basse_galbee": fiche("Table basse à dessous galbé", "Tables basses", table_disque_doux, (0.90, 0.90, 0.32), [
        choix("format", "Format", ("90", "Ø 90"), ("120", "Ø 120"), ("120x60", "120 × 60")), choix("hauteur", "Hauteur", ("0.32", "32 cm"), ("0.26", "26 cm"), ("0.20", "20 cm")), ESSENCE],
        lambda v: GALETS[v["format"]] + (float(v["hauteur"]),)),
    "table_trois_montants": fiche("Table basse à trois montants", "Tables basses", table_trois_montants, EMPILEES["70"], [
        choix("format", "Format", ("70", "Ø 70, haut 38"), ("50", "Ø 50, haut 43"), ("90", "Ø 90, haut 33")), ESSENCE], _tailles(EMPILEES)),
    "table_galerie": fiche("Table d'appoint à galerie", "Tables basses", table_galerie, GALERIE["45"], [
        choix("format", "Hauteur", ("45", "45 cm"), ("60", "60 cm")), choix("plateau", "Plateau", ("noyer", "Noyer"), ("verre", "Verre")), choix("metal", "Métal", ("laiton", "Laiton"), ("noir", "Noir"))], _tailles(GALERIE)),
    "table_triangle": fiche("Table basse triangulaire", "Tables basses", table_triangle, (0.46, 0.43, 0.41), [ESSENCE]),
    "table_tambour": fiche("Table basse tambour", "Tables basses", table_tambour, (0.65, 0.65, 0.38), [ESSENCE]),
    "table_croisillon": fiche("Table basse pliante", "Tables basses", table_croisillon, (1.30, 0.65, 0.46), [ESSENCE]),
    "table_cage": fiche("Table d'appoint cage", "Tables basses", table_cage, (0.43, 0.43, 0.32), [
        choix("plateau", "Plateau", ("marbre", "Marbre"), ("noyer", "Noyer"), ("acier", "Acier")), choix("acier", "Acier", ("noir", "Noir"), ("blanc", "Blanc"))]),
    "console_deux_pieds": fiche("Tablette de mur à deux pieds", "Tables basses", console_deux_pieds, YEH["basse"], [choix("format", "Hauteur", ("basse", "45 cm, demi-lune"), ("haute", "71 cm")), ACIER3], _tailles(YEH)),
    "banc_entretoise": fiche("Banc court à entretoise", "Tabourets", banc_tablette, (0.79, 0.38, 0.45), [longueur("A", "Longueur", 0.79, 0.45, 1.40), ESSENCE]),
    "table_coques": fiche("Table à pieds coques", "Tables", table_coques, COQUES["240x120"], [choix("format", "Format", ("240x120", "240 × 120")), ESSENCE], _tailles(COQUES)),
    "table_basse_coques": fiche("Table basse à pieds coques", "Tables basses", table_coques, COQUES["100x60"], [
        choix("format", "Format", ("100x60", "100 × 60, haut 46"), ("70x55", "70 × 55, haut 34"), ("70x55h", "70 × 55, haut 46"), ("55x45", "55 × 45, haut 34")), ESSENCE], _tailles(COQUES)),
    "table_rallonges": fiche("Table ronde à rallonges", "Tables", table_rallonges, (1.17, 1.17, 0.732), [choix("rallonges", "Rallonges", ("0", "Fermée"), ("1", "Une rallonge"), ("2", "Deux rallonges")), ESSENCE],
                             lambda v: (RALLONGES[v["rallonges"]], 1.17, 0.732)),
    "table_pierre_taillee": fiche("Table de café en pierre", "Tables", table_pierre_taillee, (0.614, 0.614, 0.739), [longueur("A", "Diamètre", 0.614, 0.50, 0.80), longueur("ZZYZX", "Hauteur", 0.739, 0.45, 1.10), PIERRE],
                                  lambda v: (v["A"], v["A"], v["ZZYZX"])),
    "gueridon_bras": fiche("Guéridon à tablette", "Tables basses", gueridon_bras, (0.45, 0.45, 0.55), [longueur("ZZYZX", "Hauteur", 0.55, 0.45, 0.75), choix("acier", "Acier", ("noir", "Noir"), ("blanc", "Blanc")), ESSENCE]),
    "cube_arrondi": fiche("Table d'appoint à angle rond", "Tables basses", cube_arrondi, (0.30, 0.30, 0.455), [ESSENCE]),
}
