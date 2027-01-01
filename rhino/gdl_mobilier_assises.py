# -*- coding: utf-8 -*-
"""Chaises, tabourets et fauteuils relevés sur plans cotés et modèles : une fonction par pièce, sa fiche dans PIECES.

Les pièces sont dessinées autour de l'axe x = 0, l'avant vers y = 0, puis calées aux cotes relevées (fiche cale=True).
Voir gdl_mobilier_outils pour les outils. Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
from gdl_mobilier_outils import PI, ellipse, courbe, lisse_ferme, grille_fermee, fiche, choix, longueur, _lisse
from gdl_matieres import (CHENE_CLAIR, NOYER_FIL, PIED_FONCE, ACIER_NOIR, ACIER_BLANC, ACIER_SABLE, CHROME, CAOUTCHOUC,
                          TISSU, LAINE, TISSU_GRIS, TISSU_ANTHRACITE, CUIR, CUIR_NOIR, VELOURS_TAUPE, LIN, PEAU, COQUE,
                          RESINE_TRESSEE, ROTIN, CORDE_GRISE)

BOIS = {"chene": CHENE_CLAIR, "noyer": NOYER_FIL, "noir": PIED_FONCE}
ETOFFES = {"boucle": TISSU, "laine": LAINE, "gris": TISSU_GRIS, "anthracite": TISSU_ANTHRACITE, "cuir": CUIR, "noir": CUIR_NOIR,
           "taupe": VELOURS_TAUPE, "lin": LIN, "peau": PEAU}
_NOMS = {"boucle": "Bouclette", "laine": "Laine claire", "gris": "Tissu gris", "anthracite": "Laine anthracite", "cuir": "Cuir brun",
         "noir": "Cuir noir", "taupe": "Velours taupe", "lin": "Lin", "peau": "Peau de mouton"}
METAUX = {"noir": ACIER_NOIR, "blanc": ACIER_BLANC, "sable": ACIER_SABLE, "chrome": CHROME}
TRESSES = {"resine": RESINE_TRESSEE, "rotin": ROTIN, "corde": CORDE_GRISE}
ESSENCE = choix("bois", "Bois", ("chene", "Chêne"), ("noyer", "Noyer"), ("noir", "Teinté noir"))
METAL = choix("acier", "Acier", ("noir", "Noir"), ("blanc", "Blanc"), ("sable", "Sable"), ("chrome", "Chromé"))
TRESSE = choix("tresse", "Tressage", ("resine", "Résine"), ("rotin", "Rotin"), ("corde", "Corde grise"))


def etoffe(*cles):
    return choix("etoffe", "Garniture", *[(k, _NOMS[k]) for k in (cles or ("boucle", "gris", "anthracite", "cuir", "noir", "taupe"))])


# ----------------------------------------------------------------------------
# Piètements communs
# ----------------------------------------------------------------------------
def pieds(e, haut, bas, z, r0, r1, mat, z0=0.0, cotes=14):
    """Quatre pieds ronds. haut, bas : (x avant, y avant, x arrière, y arrière) en tête et au sol."""
    for s in (-1, 1):
        for i in (0, 2):
            e.fuseau((s * bas[i], bas[i + 1], z0), (s * haut[i], haut[i + 1], z), r0, r1, mat, cotes)


def pieds_bois(e, haut, bas, z, large, ep, mat, fin=0.7, expo=4.0):
    """Quatre pieds de bois à section méplate, plus minces au sol."""
    for s in (-1, 1):
        for i in (0, 2):
            p, q = (s * bas[i], bas[i + 1], 0.0), (s * haut[i], haut[i + 1], z)
            m = tuple((a + b) / 2.0 for a, b in zip(p, q))
            e.saucisse([p, m, q], lambda t: large * (fin + (1 - fin) * t), lambda t: ep * (fin + (1 - fin) * t), mat, 14, expo, (0, 1, 0), 0.0)


def luge(e, x, y0, y1, z, r, mat, xh=None, yh=(0.10, 0.08)):
    """Deux boucles de tube posées au sol, une par côté."""
    xh = xh or x
    for s in (-1, 1):
        e.fer([((s * xh, y0 + yh[0], z), 0, 0), ((s * x, y0, r), 0.05, 0.55), ((s * x, y1, r), 0.05, 0.55), ((s * xh, y1 - yh[1], z), 0, 0)], r, mat, 12)


def etoile(e, cy, z, rayon, mat, branches=4, roulettes=False, angle=45):
    """Colonne et branches coulées, patins ou roulettes."""
    h = 0.055 if roulettes else 0.0
    zc = 0.125 + h
    e.tube([(0, cy, zc - 0.02), (0, cy, z)], 0.024, mat, 24)
    for i in range(branches):
        w = math.radians(angle) + 2 * PI * i / branches
        c, s = math.cos(w), math.sin(w)
        P = [(0.0, zc), (0.35 * rayon, zc - 0.012), (0.75 * rayon, h + 0.055), (0.97 * rayon, h + 0.028)] + ([] if roulettes else [(rayon - 0.012, 0.0)])
        e.saucisse([(r * c, cy + r * s, q) for r, q in courbe(P, e.nb(12, 5))], lambda t: 0.034 - 0.010 * t, lambda t: 0.028 - 0.008 * t, mat, 10, 3.0, (0, 0, 1), 0.004)
        if roulettes:
            q = (0.95 * rayon * c, cy + 0.95 * rayon * s)
            e.tube([(q[0], q[1], 0.045), (q[0], q[1], h + 0.03)], 0.006, mat, 8)
            for k in (-1, 1):
                a, b = (q[0] - s * k * 0.006, q[1] + c * k * 0.006), (q[0] - s * k * 0.022, q[1] + c * k * 0.022)
                e.tube([(a[0], a[1], 0.025), (b[0], b[1], 0.025)], 0.025, CAOUTCHOUC, 20)


def pastille(e, cy, cz, L, H, ep, mat, incl=10, cintre=0.03, k=0.3, mou=True):
    """Dossier en galet : large de L, haut de H, incliné en arrière, cintré en plan (les bouts viennent vers l'avant)."""
    c, s = math.cos(math.radians(incl)), math.sin(math.radians(incl))
    P = [(cy + h * s, cz + h * c, L / 2.0, cintre) for h in (-H / 2.0, 0.0, H / 2.0)]
    e.coque(P, ep, mat, k, 16, 10, mou)


def assise_ronde(e, r, cy, z, ep, mat, mou=False):
    p = 0.35 * ep
    if mou:
        P = [(0, z - ep), (r - 0.012, z - ep), (r, z - 0.55 * ep), (r - 0.006, z - 0.22 * ep), (r - 0.03, z - 0.05 * ep), (0.6 * r, z), (0, z)]
    else:
        P = [(0, z - ep), (r - p, z - ep), (r, z - ep + p), (r, z - p), (r - 0.3 * p, z - 0.3 * p), (r - p, z), (0, z)]
    e.tour(0, cy, P, mat, 56)


# ----------------------------------------------------------------------------
# Chaises
# ----------------------------------------------------------------------------
RONDE = {"repas": (0.455, 0.51, 0.765, 0.46), "comptoir": (0.46, 0.54, 0.92, 0.635), "bar": (0.50, 0.55, 1.02, 0.735)}


def chaise_ronde(e):
    """Assise ronde sur deux arceaux de tube croisés, dossier au bout d'un tube qui passe sous l'assise."""
    A, B, _z, h = RONDE[e.v["hauteur"]]
    m, bois = e.mat("acier", METAUX), e.mat("bois", BOIS)
    r, c = 0.0085, A / 2.0
    q = 0.150
    for w in (0, 1):
        def P(u, z, w=w):
            return (u, c, z) if w else (0.0, c + u, z)
        e.fer([(P(-c + r, 0), 0, 0), (P(-q - 0.012, h - 0.042), 0.07, 0.55), (P(q + 0.012, h - 0.042), 0.07, 0.55), (P(c - r, 0), 0, 0)], r, m, 12)
    zt = h - 0.115 if h < 0.5 else h - 0.15
    d = q + (c - q) * (h - 0.04 - zt) / h + 0.006
    e.tube([(-d, c, zt), (d, c, zt)], 0.007, m)
    dos = 0.105 if e.v["dossier"] == "petit" else 0.175
    H = e.Z
    e.fer([((0, c - d, zt), 0, 0), ((0, B - 0.012, zt), 0.07, 0.55), ((0, B - 0.035, H - dos / 2.0), 0, 0)], 0.0085, m, 12)
    if h > 0.6:
        zb = 0.30 if h > 0.7 else 0.24
        rb = c - (c - q) * zb / h
        n = e.pair(48, 12)
        e.tube([(rb * math.cos(2 * PI * i / n), c + rb * math.sin(2 * PI * i / n), zb) for i in range(n)], 0.007, m, 10, True)
    g = e.v["garniture"] == "cuir"
    assise_ronde(e, 0.195 if h < 0.7 else 0.19, c, h, 0.020 if not g else 0.034, CUIR_NOIR if g else bois, g)
    pastille(e, B - 0.040, H - dos / 2.0, 0.225 if dos < 0.12 else 0.30, dos, 0.013 if not g else 0.026, CUIR_NOIR if g else bois, 7, 0.030, 0.34)


TABOURET3 = {"bas": (0.455, 0.47), "comptoir": (0.455, 0.65), "bar": (0.50, 0.75)}


def tabouret_rond(e):
    """Assise ronde sur deux arceaux de tube croisés."""
    A, h = TABOURET3[e.v["hauteur"]]
    m = e.mat("acier", METAUX)
    r, c, q = 0.0085, A / 2.0, 0.16
    for w in (0, 1):
        def P(u, z, w=w):
            return (u, c, z) if w else (0.0, c + u, z)
        e.fer([(P(-c + r, 0), 0, 0), (P(-q, h - 0.032 - 0.010 * w), 0.07, 0.55), (P(q, h - 0.032 - 0.010 * w), 0.07, 0.55), (P(c - r, 0), 0, 0)], r, m, 12)
        z = (h - 0.16) if h < 0.5 else 0.24 + 0.05 * w
        d = c - (c - q) * z / h
        e.tube([P(-d, z), P(d, z)], 0.007, m)
    assise_ronde(e, 0.195, c, h, 0.020, e.mat("bois", BOIS))


COQUE_P = {"repas": (0.53, 0.51, 0.80, 0.45), "comptoir": (0.494, 0.482, 0.945, 0.665), "bar": (0.509, 0.497, 1.045, 0.755)}


def chaise_plaquee(e):
    """Assise et dossier de contreplaqué moulé sur châssis de tube, avec ou sans accoudoirs, tapissés ou non."""
    A, B, Z, h = COQUE_P[e.v["hauteur"]]
    m, bois = e.mat("acier", METAUX), e.mat("bois", BOIS)
    g = e.v["garniture"]
    et = e.mat("etoffe", ETOFFES, TISSU_GRIS)
    r, r2 = 0.0095, 0.0075
    xb = A / 2.0 - r
    xh = 0.200
    bras = h < 0.5 and e.v["bras"] == "oui"
    for s in (-1, 1):
        e.fer([((s * xb, r, 0), 0, 0), ((s * xh, 0.055, h - 0.035), 0.06, 0.55), ((s * 0.17, B - 0.10, h - 0.055), 0, 0)], r, m, 12)
        e.fer([((s * xb, B - r, 0), 0, 0), ((s * 0.185, B - 0.055, h - 0.02), 0.05, 0.5), ((s * 0.150, B - 0.028, Z - 0.10), 0, 0)], r, m, 12)
        if bras:
            xa = 0.290
            e.fer([((s * 0.186, B - 0.055, h + 0.02), 0, 0), ((s * xa, B - 0.09, h + 0.175), 0.05, 0.55), ((s * (xa + 0.004), 0.155, h + 0.19), 0, 0)], r2, m, 10)
            e.saucisse([(s * xa, y, h + 0.20) for y in (0.14, 0.22, 0.30)], 0.042, 0.020, bois if g == "bois" else et, 12, 3.0)
    e.tube([(-xh, 0.09, h - 0.045), (xh, 0.09, h - 0.045)], r2, m)
    e.tube([(-0.17, B - 0.11, h - 0.055), (0.17, B - 0.11, h - 0.055)], r2, m)
    if h > 0.6:
        z = 0.325 if h > 0.7 else 0.225
        f = z / h
        xf = xb + (xh - xb) * f
        e.fer([(-xf, 0.03, z), (xf, 0.03, z)], r2, m)
        for s in (-1, 1):
            e.tube([(s * xf, 0.03, z), (s * xf, B - 0.03, z - 0.02)], r2, m)
        e.tube([(-xf, B - 0.03, z - 0.02), (xf, B - 0.03, z - 0.02)], r2, m)
    P = [(0.015, h - 0.022, 0.185, 0.004), (0.05, h - 0.004, 0.205, 0.008), (0.17, h - 0.012, 0.225, 0.014), (0.31, h - 0.022, 0.215, 0.018), (B - 0.075, h - 0.014, 0.190, 0.016)]
    e.coque(P, 0.012, bois, 0.32)
    if g != "bois":
        e.coque([(y, z + 0.018, x - 0.006, c) for y, z, x, c in P], 0.030, et, 0.32)
    pastille(e, B - 0.045, Z - 0.105, 0.46, 0.20, 0.011, bois, 9, 0.050, 0.30)
    if g == "tout":
        pastille(e, B - 0.064, Z - 0.106, 0.445, 0.188, 0.026, et, 9, 0.050, 0.30)


def chaise_travail(e):
    """Chaise de travail : assise et dossier moulés, deux montants plats, piètement à cinq roulettes."""
    A, B, Z, h = e.A, e.B, e.Z, 0.47
    m, bois = e.mat("acier", METAUX), e.mat("bois", BOIS)
    cy = 0.29
    etoile(e, cy, h - 0.045, 0.315, m, 5, True, 90)
    e.bloc(-0.09, 0.09, cy - 0.09, cy + 0.10, h - 0.055, h - 0.028, m, 0.006, 0.02)
    for s in (-1, 1):
        e.fer([((s * 0.06, cy + 0.02, h - 0.04), 0, 0), ((s * 0.10, 0.50, h - 0.035), 0.06, 0.5), ((s * 0.10, 0.545, Z - 0.11), 0, 0)], 0.008, m)
        if e.v["bras"] == "oui":
            e.fer([((s * 0.08, cy, h - 0.04), 0, 0), ((s * 0.27, cy, h - 0.03), 0.05, 0.55), ((s * 0.275, cy - 0.02, h + 0.20), 0, 0)], 0.009, m)
            e.saucisse([(s * 0.275, y, h + 0.21) for y in (cy - 0.12, cy, cy + 0.12)], 0.055, 0.024, CAOUTCHOUC, 12, 3.0)
    P = [(0.06, h - 0.022, 0.185, 0.004), (0.10, h - 0.004, 0.205, 0.008), (0.22, h - 0.012, 0.225, 0.014), (0.35, h - 0.020, 0.215, 0.018), (0.47, h - 0.012, 0.190, 0.016)]
    e.coque(P, 0.012, bois, 0.32)
    pastille(e, 0.545, Z - 0.112, 0.45, 0.215, 0.011, bois, 9, 0.050, 0.30)
    if e.v["garniture"] == "tapisse":
        et = e.mat("etoffe", ETOFFES)
        e.coque([(y, z + 0.018, x - 0.006, c) for y, z, x, c in P], 0.030, et, 0.32)
        pastille(e, 0.526, Z - 0.113, 0.435, 0.203, 0.026, et, 9, 0.050, 0.30)


# coque enveloppante : (largeur, profondeur, hauteur, hauteur d'assise)
def _env(v):
    bras = v["forme"] == "bras"
    h = v["hauteur"]
    if h == "repas":
        return (0.585, 0.575, 0.81) if bras else (0.50, 0.574, 0.81)
    if h == "comptoir":
        return (0.585, 0.557, 1.02) if bras else (0.525, 0.56, 1.02)
    return (0.585, 0.557, 1.11) if bras else (0.525, 0.56, 1.12)


def chaise_enveloppante(e):
    """Coque d'un seul tenant, avec ou sans accoudoirs, sur bois, tube, étoile fixe ou à roulettes."""
    A, B, Z = _env(e.v)
    bras = e.v["forme"] == "bras"
    h = Z - 0.36
    et = e.mat("coque", dict(ETOFFES, coque=COQUE, blanc=ACIER_BLANC))
    ep = 0.008 if e.v["coque"] in ("coque", "blanc") else 0.018
    zf = h - 0.030
    if bras:
        D = [(0, 0.030, h + 0.005), (0.17, 0.040, h + 0.012), (0.245, 0.085, h + 0.10), (0.272, 0.135, h + 0.20), (0.285, 0.25, h + 0.205), (0.262, 0.40, h + 0.255), (0.175, 0.525, h + 0.335), (0, 0.565, h + 0.355)]
        e.vasque(D, (0.27, zf), (0.17, 0.17), ep, et, 64, 11, 0.86, 0.004)
    else:
        D = [(0, 0.010, h - 0.004), (0.16, 0.022, h + 0.002), (0.225, 0.085, h + 0.010), (0.238, 0.20, h + 0.030), (0.236, 0.33, h + 0.11), (0.215, 0.455, h + 0.235), (0.135, 0.545, h + 0.335), (0, 0.565, h + 0.355)]
        e.vasque(D, (0.24, zf), (0.17, 0.17), ep, et, 64, 11, 0.80, 0.004)
    zs = zf - 0.010
    p = e.v["pied"] if e.v["hauteur"] == "repas" else ("bois" if e.v["pied"] == "bois" else "acier")
    x, y1 = A / 2.0 - 0.02, B - 0.035
    if bras:
        x = 0.24
    if p == "bois":
        mb = e.mat("bois", BOIS)
        pieds_bois(e, (0.165, 0.115, 0.150, 0.375), (x - 0.02, 0.035, x - 0.045, y1 - 0.02), zs, 0.036, 0.030, mb)
        for y in (0.115, 0.375):
            e.bloc(-0.16, 0.16, y - 0.012, y + 0.012, zs - 0.045, zs, mb, 0.003)
        for s in (-1, 1):
            e.bloc(s * 0.16 - 0.012, s * 0.16 + 0.012, 0.115, 0.375, zs - 0.04, zs - 0.004, mb, 0.003)
    elif p == "acier":
        m = e.mat("acier", METAUX)
        for s in (-1, 1):
            e.fer([((s * x, 0.02, 0), 0, 0), ((s * 0.17, 0.09, zs - 0.01), 0.05, 0.55), ((s * 0.15, 0.39, zs - 0.01), 0.05, 0.55), ((s * (x - 0.03), y1, 0), 0, 0)], 0.0095, m, 12)
        for y in (0.13, 0.35):
            e.tube([(-0.165, y, zs - 0.01), (0.165, y, zs - 0.01)], 0.007, m)
        if h > 0.6:
            z = 0.195
            f = z / zs
            e.fer([(-(x - (x - 0.17) * f), 0.02 + 0.07 * f, z), (x - (x - 0.17) * f, 0.02 + 0.07 * f, z)], 0.0085, m)
            for s in (-1, 1):
                e.tube([(s * (x - (x - 0.17) * f), 0.02 + 0.07 * f, z), (s * (x - 0.03 - (x - 0.18) * f), y1 - (y1 - 0.39) * f, z)], 0.0085, m)
    else:
        etoile(e, 0.27, zs, 0.345, e.mat("acier", METAUX), 4, p == "roulettes")
        e.bloc(-0.08, 0.08, 0.19, 0.35, zs - 0.008, zs + 0.004, e.mat("acier", METAUX), 0.002, 0.02)


LARGE_D = {"repas": (0.56, 0.57, 0.82, 0.47), "salon": (0.56, 0.64, 0.74, 0.42), "bascule": (0.56, 0.85, 0.74, 0.42)}


def chaise_dossier_large(e):
    """Assise galet et grand dossier moulé à oreilles sur quatre fers ; version basse ou à bascule."""
    A, B, Z, h = LARGE_D[e.v["format"]]
    m, bois = e.mat("acier", METAUX), e.mat("bois", BOIS)
    basc = e.v["format"] == "bascule"
    b0 = 0.10 if basc else 0.0
    bas = 0.03 if e.v["format"] == "repas" else 0.075         # pente de l'assise
    bs = 0.57 if e.v["format"] == "repas" else 0.64
    zs = 0.085 if basc else 0.0
    f = 0.0
    for s in (-1, 1):
        e.fer([((s * 0.165, b0 + f + 0.008, zs), 0, 0), ((s * 0.125, b0 + 0.075, h - 0.055), 0.03, 0.5), ((s * 0.125, b0 + bs - 0.10, h - 0.055 - bas), 0, 0)], 0.008, m)
        e.fer([((s * 0.165, b0 + bs - 0.008, zs), 0, 0), ((s * 0.140, b0 + bs - 0.10, h - 0.05 - bas), 0.03, 0.5), ((s * 0.130, b0 + bs - 0.045, Z - 0.13), 0, 0)], 0.008, m)
        if basc:
            n = e.nb(20, 6)
            e.saucisse([(s * 0.170, 0.85 * i / n, 0.016 + 0.105 * (2.0 * i / n - 1) ** 2) for i in range(n + 1)], 0.026, 0.032, bois, 12, 4.0, bout=0.01)
    for y, z in ((b0 + 0.11, h - 0.06), (b0 + bs - 0.11, h - 0.06 - bas)):
        e.tube([(-0.13, y, z), (0.13, y, z)], 0.007, m)
    e.tube([(-0.143, b0 + 0.045, 0.58 * h), (0.143, b0 + 0.045, 0.58 * h)], 0.006, m)
    et = e.mat("etoffe", ETOFFES)
    P = [(b0 + 0.005, h - 0.030, 0.17, -0.004), (b0 + 0.05, h - 0.006, 0.22, -0.002), (b0 + 0.20, h - 0.016 - 0.2 * bas, 0.262, 0.006), (b0 + 0.36, h - 0.028 - 0.7 * bas, 0.250, 0.012), (b0 + bs - 0.085, h - 0.030 - bas, 0.19, 0.012)]
    e.coque(P, 0.010, bois, 0.34)
    zb, yb = h - bas + 0.055, b0 + bs - 0.105
    H = Z - zb
    r = [(yb - 0.012, zb, 0.125, 0.030), (yb, zb + 0.10 * H / 0.33, 0.20, 0.085), (yb + 0.030, zb + 0.55 * H, 0.255, 0.125), (yb + 0.060, zb + 0.82 * H, 0.225, 0.055), (yb + 0.085, Z - 0.002, 0.175, 0.020)]
    e.coque(r, 0.010, bois, 0.30, 20, 16)
    if e.v["garniture"] == "tapisse":
        e.coque([(y, z + 0.017, x - 0.008, c) for y, z, x, c in P], 0.028, et, 0.34)
        e.coque([(y - 0.015, z, x - 0.010, c) for y, z, x, c in r], 0.024, et, 0.30, 20, 16)


def chaise_cintree(e):
    """Chaise de bois massif à dossier cintré, deux planchettes verticales ; accoudoirs en option."""
    bras = e.v["bras"] == "oui"
    B, Z, h, mat = 0.52, e.Z, 0.46, e.mat("bois", BOIS)
    xf, xb = 0.225, 0.180
    zt = 0.66 if bras else h - 0.02
    for s in (-1, 1):
        e.saucisse([(s * xf, 0.030, 0), (s * xf, 0.036, zt / 2.0), (s * xf, 0.040, zt)], 0.032, 0.034, mat, 12, 3.5, (0, 1, 0), 0.0)
        e.saucisse([(s * (xb + 0.015), B - 0.022, 0), (s * xb, B - 0.075, h), (s * (xb + 0.012), B - 0.030, Z - 0.03)], 0.032, lambda t: 0.034 - 0.008 * abs(2 * t - 1), mat, 12, 3.5, (0, 1, 0), 0.0)
        e.latte((s * (xf - 0.004), 0.04, h - 0.050), (s * xb, B - 0.08, h - 0.060), 0.022, 0.055, mat, (0, 0, 1))
        e.bloc(s * 0.072 - 0.052, s * 0.072 + 0.052, 0, 0.010, 0, 1, mat, 0.002, None,
               lambda x, y, z: rg.Point3d(x, B - 0.066 + 0.050 * z ** 1.6 + y - 0.9 * x * x, h - 0.03 + (Z - h - 0.02) * z), 4)
        if bras:
            e.saucisse([(s * (xf + 0.012), 0.015, 0.665), (s * (xf + 0.018), 0.20, 0.672), (s * (xb + 0.038), 0.38, 0.690), (s * (xb + 0.006), B - 0.045, 0.70)], 0.040, 0.026, mat, 12, 3.0, bout=0.012)
    e.latte((-xf, 0.042, h - 0.050), (xf, 0.042, h - 0.050), 0.022, 0.055, mat, (0, 0, 1))
    e.latte((-xb, B - 0.085, h - 0.060), (xb, B - 0.085, h - 0.060), 0.022, 0.050, mat, (0, 0, 1))
    n = e.nb(18, 6)
    e.saucisse([(0.245 * u, B - 0.010 - 0.075 * u * u, Z - 0.036) for u in [2.0 * i / n - 1 for i in range(n + 1)]], 0.026, lambda t: 0.070 - 0.028 * abs(2 * t - 1) ** 2, mat, 12, 3.0, bout=0.012)
    C = [(-0.232, 0.012), (0.232, 0.012), (0.192, B - 0.075), (-0.192, B - 0.075)]
    et = e.mat("assise", dict(ETOFFES, bois=mat))
    ep = 0.018 if e.v["assise"] == "bois" else 0.034
    e.coque([(C[0][1], h - 0.016, 0.225, 0.004), (0.10, h - 0.010, 0.232, 0.006), (0.27, h - 0.014, 0.216, 0.008), (C[2][1], h - 0.010, 0.195, 0.006)], ep, et, 0.08)


def chaise_boucle(e):
    """Coque de contreplaqué d'un trait, assise et dossier, sur deux boucles de bois lamellé en V renversé."""
    A, B, Z, mat = e.A, e.B, e.Z, e.mat("bois", BOIS)
    for s in (-1, 1):
        x = s * (A / 2.0 - 0.016)
        P = [(x, 0.016, 0.0), (x, 0.018, 0.22), (x, 0.030, 0.385), (x, 0.075, 0.447), (x, 0.135, 0.432), (x, 0.20, 0.335), (x, 0.31, 0.170), (x, 0.42, 0.0)]
        e.saucisse(courbe(P, e.nb(40, 12)), 0.030, 0.030, mat, 12, 5.0, (0, 1, 0.4), 0.0)
    Q = [(0.005, 0.440, 0.2075, 0), (0.05, 0.472, 0.2075, 0), (0.14, 0.473, 0.2075, 0), (0.26, 0.455, 0.2075, 0.002), (0.345, 0.452, 0.2075, 0.010), (0.392, 0.480, 0.2075, 0.018),
         (0.420, 0.56, 0.2075, 0.026), (0.452, 0.68, 0.2075, 0.030), (0.482, Z - 0.004, 0.2075, 0.032)]
    e.coque(Q, 0.011, mat, 0.02, 12, 40, False)
    g = e.v["garniture"]
    if g != "bois":
        et = e.mat("etoffe", ETOFFES)
        e.coque([(0.018, 0.478, 0.200, 0), (0.06, 0.488, 0.202, 0), (0.14, 0.488, 0.202, 0), (0.25, 0.471, 0.202, 0.002), (0.335, 0.468, 0.200, 0.008)], 0.022, et, 0.05, 12, 14)
        if g == "tout":
            e.coque([(0.383, 0.505, 0.200, 0.018), (0.405, 0.57, 0.202, 0.026), (0.437, 0.68, 0.202, 0.030), (0.466, Z - 0.012, 0.200, 0.032)], 0.022, et, 0.05, 12, 14)


def chaise_coque_haute(e):
    """Assise ronde de bois et grande coque de dossier arrondie, quatre pieds ronds, entretoise en H."""
    B, Z, h, mat = e.B, e.Z, 0.45, e.mat("bois", BOIS)
    et = e.mat("coque", dict(ETOFFES, bois=mat))
    haut, bas = (0.150, 0.095, 0.150, 0.340), (0.215, 0.030, 0.205, 0.435)
    pieds(e, haut, bas, h - 0.03, 0.011, 0.016, mat)
    f = 0.60
    L = [tuple(b + (a - b) * f for a, b in zip(haut, bas))][0]
    for s in (-1, 1):
        e.fuseau((s * L[0], L[1], f * h), (s * L[2], L[3], f * h), 0.009, 0.009, mat, 10)
    e.fuseau((-L[0], (L[1] + L[3]) / 2.0, f * h), (L[0], (L[1] + L[3]) / 2.0, f * h), 0.009, 0.009, mat, 10)
    e.coque([(0.0, h - 0.022, 0.17, 0), (0.06, h - 0.004, 0.225, 0.002), (0.20, h - 0.014, 0.236, 0.006), (0.34, h - 0.016, 0.222, 0.008), (0.43, h - 0.010, 0.18, 0.006)], 0.020, mat, 0.34)
    P = [(0.245, h + 0.012, 0.185, 0.02), (0.325, h + 0.10, 0.222, 0.09), (0.400, h + 0.20, 0.215, 0.115), (0.450, h + 0.29, 0.185, 0.085), (0.480, Z - 0.003, 0.130, 0.035)]
    e.coque(P, 0.010 if e.v["coque"] == "bois" else 0.024, et, 0.20, 20, 20)
    if e.v["coussin"] == "oui":
        e.coque([(0.03, h + 0.010, 0.16, 0), (0.12, h + 0.016, 0.200, 0.004), (0.24, h + 0.012, 0.200, 0.006), (0.33, h + 0.012, 0.165, 0.006)], 0.030, CUIR if e.v["coque"] == "bois" else et, 0.36)


CORDES = {"repas": (0.52, 0.50, 0.80, 0.45), "salon": (0.65, 0.57, 0.72, 0.40)}


def chaise_cordes(e):
    """Assise et dossier en cordons croisés, tendus sur cadres de tube."""
    A, B, Z, h = CORDES[e.v["format"]]
    m = e.mat("acier", METAUX)
    co = e.mat("corde", {"noir": CAOUTCHOUC, "naturel": ROTIN, "gris": CORDE_GRISE})
    ls, ld = (0.215, A / 2.0) if A < 0.6 else (0.25, A / 2.0)
    pente = 0.02 if A < 0.6 else 0.055
    pieds(e, (0.15, 0.10, 0.13, 0.33), (0.20, 0.02, 0.20, B - 0.05), h - 0.03, 0.008, 0.010, m)
    e.tube([(-0.15, 0.10, h - 0.03), (0.15, 0.10, h - 0.03)], 0.008, m)
    e.tube([(-0.13, 0.33, h - 0.035 - pente * 0.5), (0.13, 0.33, h - 0.035 - pente * 0.5)], 0.008, m)
    yb = B - 0.075
    zs = lambda y: h - pente * y / yb - 0.012 * math.sin(PI * min(1.0, y / yb))
    # cadre d'assise et cadre de dossier
    n = e.pair(48, 16)
    C = [(x, y, zs(y)) for x, y in ellipse(0, yb / 2.0 + 0.01, ls, yb / 2.0, n, 3.6)]
    e.tube(C, 0.008, m, 10, True)
    H = Z - h + pente - 0.03
    zc = Z - H / 2.0

    def dos(x, z):
        t = (z - zc) / (H / 2.0)
        return (x, B - 0.040 + 0.035 * t - 0.55 * x * x, z)
    D = [dos(x, z) for x, z in ellipse(0, zc, ld - 0.008, H / 2.0 - 0.008, n, 3.4)]
    e.tube(D, 0.008, m, 10, True)
    e.fer([(-0.11, 0.33, h - 0.04), (-0.11, B - 0.03, h - pente + 0.05)], 0.008, m)
    e.fer([(0.11, 0.33, h - 0.04), (0.11, B - 0.03, h - pente + 0.05)], 0.008, m)

    def demi(a, b, u):                      # demi-corde de la superellipse
        return b * max(0.0, 1 - min(1.0, abs(u) / a) ** 3.5) ** (1 / 3.5)
    k = 11 if e.fin else 5
    r = 0.0028
    for i in range(1, k + 1):
        x = ls * (2.0 * i / (k + 1) - 1)
        d = demi(ls, yb / 2.0, x)
        e.tube([(x, yb / 2.0 + 0.01 + d * q, zs(yb / 2.0 + d * q) + 0.004) for q in (-1, -0.5, 0, 0.5, 1)], r, co, 6)
        y = yb / 2.0 * (2.0 * i / (k + 1) - 1)
        d = demi(yb / 2.0, ls, y)
        e.tube([(-d, y + yb / 2.0 + 0.01, zs(y + yb / 2.0) - 0.002), (d, y + yb / 2.0 + 0.01, zs(y + yb / 2.0) - 0.002)], r, co, 6)
        a, b = ld - 0.008, H / 2.0 - 0.008
        x = a * (2.0 * i / (k + 1) - 1)
        d = demi(a, b, x)
        e.tube([dos(x, zc + d * q) for q in (-1, 0, 1)], r, co, 6)
        z = b * (2.0 * i / (k + 1) - 1)
        d = demi(b, a, z)
        P = [dos(d * q, zc + z) for q in (-1, -0.6, -0.2, 0.2, 0.6, 1)]
        e.tube([(p[0], p[1] - 0.004, p[2]) for p in P], r, co, 6)


# ----------------------------------------------------------------------------
# Chaises tressées
# ----------------------------------------------------------------------------
TRESSEE = {"basse": (0.57, 0.556, 0.77), "haute": (0.575, 0.557, 0.851), "comptoir": (0.57, 0.55, 1.015)}


def chaise_tressee(e):
    """Coque tressée à accoudoirs ; dossier bas ou haut ; pieds de bois, de tube ou porte-à-faux."""
    f = e.v["format"]
    A, B, Z = TRESSEE[f]
    t = e.mat("tresse", TRESSES)
    dz = 0.40 if f == "haute" else 0.32
    h = Z - dz
    b = 0.20
    a = A / 2.0 - 0.012
    D = [(0, 0.045, h + 0.004), (0.17, 0.050, h + 0.008), (0.232, 0.085, h + 0.085), (0.262, 0.115, h + b), (a, 0.24, h + b + 0.010), (a - 0.022, 0.38, h + b + 0.03 + 0.3 * (dz - 0.32)), (0.180, B - 0.055, h + dz - 0.035), (0, B - 0.018, h + dz - 0.010)]
    e.vasque(D, (0.26, h - 0.022), (0.20, 0.195), 0.010, t, 64, 11, 0.90, 0.006)
    F = D[2:]
    P = courbe([(-x, y, z) for x, y, z in F] + F[-2::-1], e.nb(48, 14))
    e.tube(P, 0.0115, t, 10)
    if e.v["pied"] == "porte" and f != "comptoir":
        m = e.mat("acier", METAUX)
        r = 0.0125
        for s in (-1, 1):
            e.fer([((s * 0.20, 0.42, h - 0.040), 0, 0), ((s * 0.205, 0.040, h - 0.045), 0.06, 0.55), ((s * 0.21, 0.020, r), 0.06, 0.55), ((s * 0.21, B - 0.03, r), 0, 0)], r, m, 12)
        e.tube([(-0.21, B - 0.03, r), (0.21, B - 0.03, r)], r, m)
        e.tube([(-0.20, 0.40, h - 0.040), (0.20, 0.40, h - 0.040)], 0.010, m)
        return
    ht, bs = (0.150, 0.13, 0.145, 0.38), (0.225, 0.045, 0.200, B - 0.045)
    if e.v["pied"] == "bois":
        mb = e.mat("bois", BOIS)
        pieds_bois(e, ht, bs, h - 0.030, 0.040, 0.028, mb)
        for y in (0.13, 0.38):
            e.bloc(-0.15, 0.15, y - 0.011, y + 0.011, h - 0.075, h - 0.030, mb, 0.003)
    else:
        mb = e.mat("acier", METAUX)
        pieds(e, ht, bs, h - 0.030, 0.0085, 0.011, mb)
        for y in (0.13, 0.38):
            e.tube([(-0.15, y, h - 0.040), (0.15, y, h - 0.040)], 0.009, mb)
    if f == "comptoir":
        k = 0.235 / h
        q = [b0 + (h0 - b0) * k for h0, b0 in zip(ht, bs)]
        e.tube([(-q[0], q[1], 0.235), (q[0], q[1], 0.235)], 0.009, METAUX["noir"])
        for s in (-1, 1):
            e.tube([(s * q[0], q[1], 0.235), (s * q[2], q[3], 0.235)], 0.009, METAUX["noir"])


PANIER = {"repas": (0.604, 0.577, 0.82), "comptoir": (0.604, 0.503, 0.862)}


def chaise_panier(e):
    """Corbeille ronde tressée, bord roulé, sur pieds de bois, luge de tube ou quatre fers."""
    A, B, Z = e.A, e.B, e.Z
    t = e.mat("tresse", TRESSES)
    h = 0.44
    a = A / 2.0 - 0.012
    D = [(0, 0.055, h + 0.055), (0.17, 0.080, h + 0.075), (0.262, 0.175, h + 0.135), (a, 0.31, h + 0.215), (0.250, 0.45, h + 0.305), (0.135, B - 0.030, h + 0.362), (0, B - 0.014, Z - 0.012)]
    e.vasque(D, (0.285, h - 0.028), (0.18, 0.17), 0.010, t, 60, 11, 0.98, 0.008)
    n = e.pair(60, 16)
    L = [tuple(q) for q in D] + [(-q[0], q[1], q[2]) for q in D[-2:0:-1]]
    e.tube(lisse_ferme(L, max(1, n // 12)), 0.0115, t, 10, True)
    p = e.v["pied"]
    zs = h - 0.034
    if p == "luge":
        luge(e, 0.215, 0.055, B - 0.075, zs, 0.0085, e.mat("acier", METAUX), 0.165, (0.075, 0.075))
        for y in (0.13, B - 0.15):
            e.tube([(-0.165, y, zs), (0.165, y, zs)], 0.0085, e.mat("acier", METAUX))
    elif p == "bois":
        mb = e.mat("bois", BOIS)
        pieds_bois(e, (0.145, 0.16, 0.140, 0.40), (0.215, 0.065, 0.205, B - 0.06), zs, 0.038, 0.028, mb)
        for y in (0.16, 0.40):
            e.bloc(-0.145, 0.145, y - 0.011, y + 0.011, zs - 0.045, zs, mb, 0.003)
    else:
        mb = e.mat("acier", METAUX)
        pieds(e, (0.150, 0.15, 0.145, 0.41), (0.215, 0.060, 0.205, B - 0.06), zs, 0.0085, 0.0105, mb)
        for y in (0.15, 0.41):
            e.tube([(-0.15, y, zs), (0.15, y, zs)], 0.009, mb)
    if e.v["coussin"] == "oui":
        e.tour(0, 0.285, [(0, h - 0.030), (0.175, h - 0.028), (0.205, h - 0.004), (0.200, h + 0.012), (0.17, h + 0.022), (0, h + 0.026)], LIN, 48)


CORDEE = {"repas": (0.48, 0.535, 0.815, 0.45), "comptoir": (0.48, 0.487, 0.959, 0.65), "bar": (0.49, 0.508, 1.128, 0.78)}


def chaise_filante(e):
    """Coque tressée d'une seule ligne, assise et dossier sans accoudoirs, sur pieds de bois ou de tube."""
    A, B, Z, h = CORDEE[e.v["hauteur"]]
    t = e.mat("tresse", TRESSES)
    d = B - 0.535
    H = Z - h
    P = [(0.004, h - 0.022, 0.185, 0.0), (0.045, h, 0.215, 0.004), (0.17, h - 0.012, 0.232, 0.014), (0.31 + d, h - 0.022, 0.232, 0.028), (0.405 + d, h + 0.010, 0.228, 0.045),
         (0.445 + d, h + 0.12 * H / 0.365, 0.222, 0.055), (0.468 + d, h + 0.62 * H, 0.212, 0.050), (0.505 + d, h + 0.90 * H, 0.190, 0.032), (0.528 + d, Z - 0.004, 0.150, 0.015)]
    e.coque(P, 0.013, t, 0.10, 18, 40)
    ht, bs = (0.150, 0.085, 0.145, 0.345 + d), (0.215, 0.030, 0.205, B - 0.050)
    zs = h - 0.030
    if e.v["pied"] == "bois":
        mb = e.mat("bois", BOIS)
        pieds_bois(e, ht, bs, zs, 0.038, 0.030, mb)
        for y in (0.085, 0.345 + d):
            e.bloc(-0.15, 0.15, y - 0.011, y + 0.011, zs - 0.045, zs, mb, 0.003)
        for s in (-1, 1):
            e.bloc(s * 0.147 - 0.011, s * 0.147 + 0.011, 0.085, 0.345 + d, zs - 0.045, zs - 0.002, mb, 0.003)
    else:
        mb = e.mat("acier", METAUX)
        pieds(e, ht, bs, zs, 0.0085, 0.011, mb)
        for y in (0.085, 0.345 + d):
            e.tube([(-0.15, y, zs - 0.008), (0.15, y, zs - 0.008)], 0.009, mb)
    if h > 0.6:
        z = 0.24 if h < 0.7 else 0.31
        k = z / zs
        q = [b0 + (h0 - b0) * k for h0, b0 in zip(ht, bs)]
        e.tube([(-q[0], q[1], z), (q[0], q[1], z)], 0.009, METAUX["noir"])
        for s in (-1, 1):
            e.tube([(s * q[0], q[1], z), (s * q[2], q[3], z)], 0.009, METAUX["noir"])


# ----------------------------------------------------------------------------
# Chaises de bois à dossier pastille ou volant
# ----------------------------------------------------------------------------
PASTILLE = {"repas": (0.48, 0.493, 0.818, 0.455), "comptoir": (0.43, 0.453, 1.038, 0.67), "bar": (0.43, 0.456, 1.138, 0.77), "salon": (0.704, 0.683, 0.734, 0.40)}


def _past(v):
    A, B, Z, _h = PASTILLE[v["format"]]
    return (0.586 if v["format"] == "repas" and v["bras"] == "oui" else A), B, Z


def chaise_pastille(e):
    """Chaise de bois à dossier ovale cintré ; accoudoirs en option ; tabouret haut ou fauteuil bas."""
    f = e.v["format"]
    A0, B, Z, h = PASTILLE[f]
    mat = e.mat("bois", BOIS)
    salon = f == "salon"
    bras = salon or (f == "repas" and e.v["bras"] == "oui")
    Hd = 0.235 if not salon else 0.29
    Ld = 0.45 if f == "repas" else (0.42 if not salon else 0.56)
    xf, xb = A0 / 2.0 - 0.022, A0 / 2.0 - 0.050
    if salon:
        xf, xb = 0.250, 0.225
    yb = B - 0.10
    ps = 0.0 if not salon else 0.055
    ea = 0.28 if not salon else 0.325
    zb = h + 0.21 if not salon else h + 0.185
    for s in (-1, 1):
        if bras:
            e.fuseau((s * ea, 0.035, 0), (s * ea, 0.055, zb), 0.013, 0.017, mat)
            e.fuseau((s * ea, B - 0.03, 0), (s * ea, yb - 0.02, zb), 0.013, 0.017, mat)
            e.saucisse([(s * ea, 0.02, zb + 0.010), (s * ea, 0.20, zb + 0.014), (s * ea, yb + 0.03, zb - 0.004)], 0.046, 0.024, mat, 12, 3.0, bout=0.014)
        else:
            e.fuseau((s * xf, 0.018, 0), (s * (xf - 0.012), 0.045, h - 0.02), 0.012, 0.018, mat)
            e.fuseau((s * xb, B - 0.018, 0), (s * xb, yb, h - 0.02), 0.012, 0.018, mat)
        e.latte((s * (xf - 0.012), 0.045, h - 0.045), (s * xb, yb, h - 0.045 - ps), 0.022, 0.042, mat, (0, 0, 1))
        y1, z1 = B - 0.052, Z - Hd * 0.45
        e.saucisse([(s * 0.10, yb - 0.06, h - 0.045 - ps), (s * 0.10, yb + 0.005, h + 0.03 - ps), (s * 0.10, y1 + 0.012, z1)], 0.030, 0.018, mat, 10, 3.5, (0, 1, 0), 0.0)
    if bras:
        for y, z in ((0.05, h - 0.045), (yb - 0.02, h - 0.045 - ps)):
            e.latte((-ea, y, z), (ea, y, z), 0.024, 0.044, mat, (0, 0, 1))
    else:
        e.latte((-xf + 0.012, 0.045, h - 0.045), (xf - 0.012, 0.045, h - 0.045), 0.022, 0.042, mat, (0, 0, 1))
        e.latte((-xb, yb, h - 0.045), (xb, yb, h - 0.045), 0.022, 0.042, mat, (0, 0, 1))
    if h > 0.6:
        z = 0.28 if h < 0.7 else 0.33
        for y, x in ((0.03, xf - 0.005), (B - 0.045, xb)):
            e.fuseau((-x, y, z), (x, y, z), 0.010, 0.010, mat, 10)
        for s in (-1, 1):
            e.fuseau((s * (xf - 0.005), 0.03, z + 0.05), (s * xb, B - 0.045, z + 0.05), 0.010, 0.010, mat, 10)
    g, et = e.v["assise"], e.mat("assise", dict(ETOFFES, bois=mat))
    w = min(A0 / 2.0, 0.25) - 0.008 if not salon else 0.275
    S = [(0.006, h - 0.014, w - 0.015, 0.002), (0.10, h - 0.006, w, 0.006), (0.26, h - 0.012 - ps / 2, w - 0.005, 0.010), (yb + 0.01, h - 0.006 - ps, w - 0.028, 0.010)]
    e.coque(S, 0.014, mat, 0.12)
    if g != "bois":
        e.coque([(y, z + (0.022 if not salon else 0.040), x - 0.004, c) for y, z, x, c in S], 0.036 if not salon else 0.075, et, 0.14)
    pastille(e, B - 0.068, Z - Hd / 2.0, Ld, Hd, 0.013, mat, 10 if not salon else 16, 0.055, 0.32)
    if g != "bois":
        pastille(e, B - 0.088, Z - Hd / 2.0, Ld - 0.03, Hd - 0.02, 0.026, et, 10 if not salon else 16, 0.052, 0.32)


def chaise_volant(e):
    """Chaise de bois à dossier court très cintré, les bouts relevés ; accoudoirs en option."""
    bras = e.v["bras"] == "oui"
    B, Z, h = e.B, e.Z, 0.45
    mat = e.mat("bois", BOIS)
    for s in (-1, 1):
        x = 0.215
        if bras:
            e.fuseau((s * 0.245, 0.030, 0), (s * 0.255, 0.060, h + 0.215), 0.012, 0.015, mat)
            e.saucisse(courbe([(s * 0.258, 0.03, h + 0.225), (s * 0.262, 0.20, h + 0.225), (s * 0.235, 0.36, h + 0.232), (s * 0.150, B - 0.055, h + 0.245)], e.nb(12, 4)), 0.040, 0.022, mat, 12, 3.0, bout=0.014)
        else:
            e.fuseau((s * x, 0.025, 0), (s * (x - 0.008), 0.055, h - 0.02), 0.012, 0.018, mat)
        e.saucisse(courbe([(s * 0.205, B - 0.030, 0), (s * 0.185, B - 0.090, h * 0.55), (s * 0.172, B - 0.105, h), (s * 0.150, B - 0.055, Z - 0.065)], e.nb(14, 5)), lambda t: 0.026 + 0.010 * math.sin(PI * t), lambda t: 0.024 + 0.012 * math.sin(PI * t), mat, 12, 2.4, (0, 1, 0), 0.0)
        e.latte((s * (0.207 if not bras else 0.248), 0.055, h - 0.045), (s * 0.174, B - 0.10, h - 0.050), 0.022, 0.044, mat, (0, 0, 1))
    e.latte((-0.245 if bras else -0.207, 0.055, h - 0.045), (0.245 if bras else 0.207, 0.055, h - 0.045), 0.022, 0.044, mat, (0, 0, 1))
    e.latte((-0.174, B - 0.10, h - 0.050), (0.174, B - 0.10, h - 0.050), 0.022, 0.040, mat, (0, 0, 1))
    n = e.nb(22, 7)
    L = 0.238
    e.saucisse([(L * u, B - 0.020 - 0.115 * u * u, Z - 0.062 + 0.022 * u * u) for u in [2.0 * i / n - 1 for i in range(n + 1)]], 0.022, lambda t: 0.105 - 0.055 * abs(2 * t - 1) ** 2.2, mat, 14, 2.6, bout=0.018)
    g = e.v["assise"]
    e.coque([(0.004, h - 0.012, 0.215, 0.002), (0.10, h, 0.236, 0.006), (0.26, h - 0.008, 0.222, 0.010), (B - 0.085, h, 0.185, 0.008)], 0.016 if g == "bois" else 0.042, e.mat("assise", dict(ETOFFES, bois=mat)), 0.16)


def chaise_arc(e):
    """Assise ronde sur croisillon et quatre pieds ronds, dossier en arc porté par les pieds arrière ; version basse rembourrée."""
    salon = e.v["format"] == "salon"
    A, B, Z = e.A, e.B, e.Z
    mat = e.mat("bois", BOIS)
    R = 0.216 if not salon else 0.312
    h = 0.45 if not salon else 0.39
    cy = R + 0.002
    q = R * 0.755
    hd = 0.105 if not salon else 0.20
    rp = 0.013 if not salon else 0.017
    for s in (-1, 1):
        e.fuseau((s * q * 1.04, cy - q * 1.04, 0), (s * q * 0.97, cy - q * 0.97, h - 0.015), rp * 0.85, rp, mat)
        y = B - 0.050 if not salon else B - 0.075
        e.fuseau((s * q * 1.04, cy + q * 1.10, 0), (s * q * 0.98, y, Z - hd * 0.45), rp * 0.85, rp, mat)
        e.latte((-s * q, cy - q, h - 0.045), (s * q, cy + q + 0.012, h - 0.045), 0.022, 0.036, mat, (0, 0, 1))
    g = e.v["assise"]
    if salon:
        assise_ronde(e, R, cy, h + 0.02, 0.095, e.mat("assise", dict(ETOFFES, bois=mat)), True)
    else:
        assise_ronde(e, R, cy, h, 0.022 if g == "bois" else 0.045, e.mat("assise", dict(ETOFFES, bois=mat)), g != "bois")
    a, b = A / 2.0 - 0.012, B - cy - 0.012
    ouv = 12 if not salon else -2
    n = e.nb(30, 8)
    ep = 0.018 if not salon else 0.055

    def arc(u, v):
        w = math.radians(ouv + (180 - 2 * ouv) * u)
        H = hd * (0.50 + 0.50 * math.sin(math.radians(180 * u)) ** 0.7)
        k = 1 + (0.02 if not salon else 0.04) * (v - 0.5)
        return rg.Point3d(-(a - ep / 2) * k * math.cos(w), cy + (b - ep / 2) * k * math.sin(w), Z - hd / 2.0 + H * (v - 0.5))
    e.nappe(arc, 34, 8, ep, mat if g == "bois" or not salon else e.mat("assise", dict(ETOFFES, bois=mat)), True)


# ----------------------------------------------------------------------------
# Fauteuils
# ----------------------------------------------------------------------------
def fauteuil_plaque(e):
    """Fauteuil bas de contreplaqué moulé, accoudoirs de tube à manchette de bois."""
    A, B, Z, h = e.A, e.B, e.Z, 0.415
    m, bois = e.mat("acier", METAUX), e.mat("bois", BOIS)
    et = e.mat("etoffe", ETOFFES)
    r = 0.0105
    for s in (-1, 1):
        e.fer([((s * 0.265, 0.03, 0), 0, 0), ((s * 0.225, 0.085, h - 0.055), 0.06, 0.55), ((s * 0.20, 0.46, h - 0.125), 0, 0)], r, m, 12)
        e.fer([((s * 0.250, B - 0.10, 0), 0, 0), ((s * 0.215, 0.445, h - 0.09), 0.07, 0.5), ((s * 0.185, B - 0.065, Z - 0.16), 0, 0)], r, m, 12)
        e.fer([((s * 0.215, 0.455, h - 0.06), 0, 0), ((s * 0.318, 0.42, h + 0.150), 0.05, 0.55), ((s * 0.322, 0.14, h + 0.165), 0, 0)], 0.0085, m)
        e.saucisse([(s * 0.322, y, h + 0.172) for y in (0.13, 0.24, 0.36)], 0.048, 0.022, bois if e.v["garniture"] != "tout" else et, 12, 3.0)
    for y, z in ((0.12, h - 0.065), (0.44, h - 0.12)):
        e.tube([(-0.21, y, z), (0.21, y, z)], 0.0085, m)
    P = [(0.012, h - 0.035, 0.235, 0.004), (0.06, h - 0.008, 0.268, 0.008), (0.20, h - 0.030, 0.285, 0.018), (0.35, h - 0.065, 0.275, 0.024), (0.485, h - 0.080, 0.235, 0.020)]
    e.coque(P, 0.012, bois, 0.32)
    D = [(0.475, h + 0.035, 0.215, 0.055), (0.515, h + 0.12, 0.262, 0.075), (0.565, h + 0.21, 0.262, 0.070), (0.615, Z - 0.004, 0.205, 0.040)]
    e.coque(D, 0.012, bois, 0.32)
    if e.v["garniture"] != "bois":
        e.coque([(y, z + 0.024, x - 0.006, c) for y, z, x, c in P], 0.042, et, 0.32)
        if e.v["garniture"] == "tout":
            e.coque([(y - 0.022, z + 0.006, x - 0.008, c) for y, z, x, c in D], 0.036, et, 0.32)


def fauteuil_enveloppant(e):
    """Coque enveloppante de salon à coussin d'assise, quatre pieds de bois et deux traverses cintrées."""
    A, B, Z, h = e.A, e.B, e.Z, 0.43
    et, mat = e.mat("etoffe", ETOFFES), e.mat("bois", BOIS)
    b0 = h - 0.115
    D = [(0, 0.045, b0 + 0.085), (0.20, 0.055, b0 + 0.10), (0.310, 0.080, b0 + 0.20), (0.350, 0.115, b0 + 0.285), (0.362, 0.27, b0 + 0.305), (0.335, 0.47, b0 + 0.35), (0.225, B - 0.075, Z - 0.075), (0, B - 0.028, Z - 0.022)]
    e.vasque(D, (0.33, b0), (0.235, 0.225), 0.030, et, 68, 12, 0.92, 0.0)
    e.coque([(0.050, h - 0.045, 0.235, 0.0), (0.14, h - 0.030, 0.258, 0.004), (0.32, h - 0.050, 0.262, 0.008), (0.545, h - 0.065, 0.215, 0.010)], 0.085, et, 0.26, 18, 20)
    pieds_bois(e, (0.215, 0.145, 0.195, 0.52), (0.270, 0.060, 0.255, B - 0.055), b0 - 0.012, 0.042, 0.034, mat)
    for y, z in ((0.145, b0 - 0.035), (0.50, b0 - 0.045)):
        e.bloc(-0.21, 0.21, y - 0.014, y + 0.014, z - 0.025, z + 0.022, mat, 0.004)
    for s in (-1, 1):
        e.latte((s * 0.205, 0.145, b0 - 0.040), (s * 0.195, 0.52, b0 - 0.050), 0.024, 0.040, mat, (0, 0, 1))


def fauteuil_jupe(e):
    """Dossier boudin en fer à cheval sur jupe de bois cintrée, luge de tube ou quatre pieds ; chaise ou fauteuil."""
    f = e.v["format"]
    ch = f == "chaise"
    A, B, Z = e.A, e.B, e.Z
    et, mat, m = e.mat("etoffe", ETOFFES), e.mat("bois", BOIS), e.mat("acier", METAUX)
    p = e.v["pied"]
    h = 0.485 if ch else 0.42
    ep = 0.115 if ch else 0.125
    AA = A - (0.0 if p == "pieds" else 0.03)
    ys = 0.30 if ch else 0.36
    H = 0.20 if ch else 0.225
    k = e.nb(46, 14)
    P = []
    a, b = AA / 2.0 - ep / 2.0, B - ep / 2.0 - ys
    fr = 24
    for i in range(k + 1):
        w = math.radians(-fr + (180 + 2 * fr) * i / float(k))
        s = max(0.0, math.sin(w))
        y = ys + (b if math.sin(w) > 0 else 0.62) * math.sin(w)
        P.append((-a * math.cos(w) * (1 if math.sin(w) > 0 else 0.985), y, Z - H / 2.0 - (0.115 if ch else 0.105) * (1 - s ** 1.4)))
    e.saucisse(P, ep, H, et, 18, 2.4, bout=0.07)
    # dossier intérieur, sous le boudin
    q = 0.72
    e.saucisse([(x * 0.93, ys + (y - ys) * 0.93, z - H * 0.52) for x, y, z in P[int(0.10 * k):int(0.90 * k) + 1]], ep * q, H * 0.8, et, 14, 2.6, bout=0.05)
    r = 0.275 if ch else 0.335
    cy = r + 0.005
    e.tour(0, cy, [(0, h - 0.15), (r - 0.045, h - 0.15), (r - 0.008, h - 0.115), (r, h - 0.075), (r - 0.012, h - 0.035), (r - 0.05, h - 0.010), (0.55 * r, h), (0, h)], et, 60)
    if p == "jupe":
        n = e.nb(40, 12)
        ax = []
        for i in range(n + 1):
            w = math.radians(-14 + 208.0 * i / n)
            ax.append((-math.cos(w), math.sin(w)))
        z1 = lambda t: P[0][2] + (Z - H - P[0][2]) * math.sin(PI * t) ** 1.3

        def jupe(u, v):
            i = min(n - 1, int(u * n))
            t = u * n - i
            x, y = (ax[i][0] + (ax[i + 1][0] - ax[i][0]) * t), (ax[i][1] + (ax[i + 1][1] - ax[i][1]) * t)
            ev = 1 + 0.085 * (1 - v)
            return rg.Point3d(x * (AA / 2.0 - 0.062) * ev, ys + y * (B - ys - 0.062 if y > 0 else 0.62) * ev, v * z1(u))
        e.nappe(jupe, 40, 4, 0.016, mat, False)
        e.tour(0, cy, [(0, h - 0.17), (r - 0.06, h - 0.17), (r - 0.06, h - 0.145), (0, h - 0.145)], mat, 40)
    elif p == "luge":
        r1 = 0.007
        n = 8 if e.fin else 4
        W = [math.radians(-10 + 200.0 * i / (n - 1)) for i in range(n)]
        for w in W:                          # arceaux ouverts en éventail
            for d in (-0.075, 0.075):
                x0, y0 = -math.cos(w + d), math.sin(w + d)
                xb, yb = x0 * (AA / 2.0 - 0.012), ys + y0 * (B - ys - 0.03)
                xh, yh = x0 * (AA / 2.0 - 0.055), ys + y0 * (B - ys - 0.075)
                e.tube([(xb, yb, 0.030), (xh, yh, P[0][2] + (Z - H - P[0][2]) * max(0.0, math.sin(w)))], r1, m, 8)
            R0, R1 = AA / 2.0 - 0.012, B - ys - 0.03
            Q = []
            for j in range(9):
                g = PI * j / 8.0
                dd = -0.075 * math.cos(g)
                Q.append((-math.cos(w + dd) * R0, ys + math.sin(w + dd) * R1, 0.030 - 0.022 * math.sin(g)))
            e.tube(Q, r1, m, 8)
        nn = e.nb(40, 12)
        e.tube([(-math.cos(w) * (AA / 2.0 - 0.012), ys + math.sin(w) * (B - ys - 0.03), r1) for w in [math.radians(-14 + 208.0 * i / nn) for i in range(nn + 1)]], r1, m, 8)
    else:
        for s in (-1, 1):
            x = AA / 2.0 - 0.035
            e.fer([((s * (x + 0.012), 0.10, 0), 0, 0), ((s * (x - 0.012), 0.155, P[0][2] + 0.03), 0.06, 0.55), ((s * (x - 0.05), B - 0.16, Z - H - 0.02), 0, 0)], 0.011, m, 12)
            e.tube([(s * (x - 0.02), B - 0.12, 0), (s * (x - 0.06), B - 0.17, Z - H)], 0.011, m, 12)
            e.tube([(s * x, 0.14, 0.19), (s * (x - 0.03), B - 0.14, 0.19)], 0.009, m)
        for y in (0.15, B - 0.15):
            e.tube([(-AA / 2.0 + 0.055, y, h - 0.16), (AA / 2.0 - 0.055, y, h - 0.16)], 0.009, m)


PAST_H = {"comptoir": (0.403, 0.452, 0.94, 0.65), "bar": (0.415, 0.457, 1.039, 0.75)}


def tabouret_pastille(e):
    """Tabouret haut : assise et dossier ovales, quatre pieds ronds et repose-pied."""
    A, B, Z, h = PAST_H[e.v["hauteur"]]
    mp_ = e.mat("bois", BOIS) if e.v["pied"] == "bois" else METAUX["noir"]
    g = e.v["assise"]
    et = e.mat("assise", dict(ETOFFES, bois=e.mat("bois", BOIS)))
    r = 0.012 if e.v["pied"] == "bois" else 0.0095
    ht, bs = (0.145, 0.075, 0.135, 0.345), (A / 2.0 - r, 0.015, A / 2.0 - 0.022, B - 0.035)
    pieds(e, ht, bs, h - 0.045, r, r * 1.15, mp_)
    for y in (0.075, 0.345):
        e.tube([(-0.145, y, h - 0.050), (0.145, y, h - 0.050)], r, mp_)
    z = 0.215 if h < 0.7 else 0.315
    k = z / (h - 0.045)
    q = [b0 + (h0 - b0) * k for h0, b0 in zip(ht, bs)]
    e.tube([(-q[0], q[1], z), (q[0], q[1], z)], 0.008, METAUX["noir"])
    for s in (-1, 1):
        e.tube([(s * q[0], q[1], z), (s * q[2], q[3], z)], 0.008, METAUX["noir"])
        e.fer([((s * 0.055, 0.22, h - 0.045), 0, 0), ((s * 0.055, B - 0.070, h - 0.040), 0.05, 0.55), ((s * 0.055, B - 0.030, h + 0.13), 0, 0)], 0.008, METAUX["noir"])
    e.coque([(0.004, h - 0.030, 0.150, 0.0), (0.05, h - 0.010, 0.185, 0.003), (0.19, h - 0.020, 0.196, 0.008), (0.32, h - 0.022, 0.180, 0.010), (0.40, h - 0.010, 0.145, 0.010)], 0.014 if g == "bois" else 0.040, et, 0.36)
    pastille(e, B - 0.045, Z - 0.115, 0.365, 0.23, 0.013 if g == "bois" else 0.036, et, 8, 0.045, 0.38)


def fauteuil_pastille(e):
    """Fauteuil bas : assise galbée et dossier ovale, un seul tube forme pieds avant et accoudoirs."""
    A, B, Z, h = e.A, e.B, e.Z, 0.40
    m, et = e.mat("acier", METAUX), e.mat("etoffe", ETOFFES)
    r = 0.0105
    for s in (-1, 1):
        x = A / 2.0 - r
        e.fer([((s * 0.10, 0.50, h - 0.055), 0, 0), ((s * x, 0.47, h - 0.02), 0.05, 0.55), ((s * x, 0.455, h + 0.195), 0.05, 0.55), ((s * x, 0.10, h + 0.205), 0.05, 0.55), ((s * (x - 0.05), 0.115, h - 0.03), 0.04, 0.5), ((s * 0.12, 0.14, h - 0.065), 0, 0)], r, m, 12, 90)
        e.tube([(s * 0.285, 0.012, 0), (s * 0.215, 0.13, h - 0.055)], r, m)
        e.tube([(s * 0.270, B - 0.055, 0), (s * 0.200, 0.46, h - 0.075)], r, m)
        e.fer([((s * 0.05, 0.40, h - 0.075), 0, 0), ((s * 0.05, B - 0.105, h - 0.045), 0.05, 0.5), ((s * 0.05, B - 0.050, h + 0.20), 0, 0)], 0.009, m)
    for y, z in ((0.13, h - 0.062), (0.46, h - 0.080)):
        e.tube([(-0.215, y, z), (0.215, y, z)], r, m)
    e.coque([(0.005, h - 0.050, 0.22, 0.0), (0.06, h - 0.020, 0.275, 0.004), (0.24, h - 0.038, 0.290, 0.014), (0.42, h - 0.065, 0.268, 0.020), (0.53, h - 0.060, 0.215, 0.018)], 0.055, et, 0.36, 18, 20)
    pastille(e, B - 0.078, Z - 0.195, 0.52, 0.39, 0.050, et, 13, 0.065, 0.40)


def fauteuil_oreilles(e):
    """Fauteuil à cadre de bois incliné : le tissu tendu entre deux montants forme le dossier, deux oreilles rondes."""
    A, B, Z, h = e.A, e.B, e.Z, 0.30
    mat, et = e.mat("bois", BOIS), e.mat("etoffe", ETOFFES)
    x = A / 2.0 - 0.020
    for s in (-1, 1):
        # montant oblique : du sol avant au sommet arrière ; pied arrière en contre-fiche
        e.saucisse([(s * (x - 0.02), 0.020, 0), (s * (x - 0.01), 0.31, 0.44), (s * x, B - 0.022 - 0.05, Z - 0.02)], 0.034, lambda t: 0.050 - 0.022 * abs(2 * t - 1), mat, 12, 3.5, (0, 1, 0), 0.0)
        e.saucisse([(s * (x - 0.075), B - 0.02, 0), (s * (x - 0.070), 0.45, 0.32), (s * (x - 0.06), 0.33, 0.53)], 0.030, lambda t: 0.042 - 0.016 * abs(2 * t - 1), mat, 12, 3.5, (0, 1, 0), 0.0)
        e.latte((s * (x - 0.055), 0.04, h - 0.075), (s * (x - 0.065), 0.56, h - 0.125), 0.030, 0.050, mat, (0, 0, 1))
        e.galet(0.105, 0.150, 0.036, lambda a, b, c, s=s: rg.Point3d(s * (0.255 + 0.6 * a), 0.352 - 0.55 * a + 0.52 * b - 0.6 * c, 0.555 + 0.82 * b + 0.35 * c), et, 2.4, 2.2)
    e.latte((-x + 0.06, 0.055, h - 0.080), (x - 0.06, 0.055, h - 0.080), 0.028, 0.045, mat, (0, 0, 1))
    e.latte((-x + 0.07, 0.54, h - 0.120), (x - 0.07, 0.54, h - 0.120), 0.028, 0.045, mat, (0, 0, 1))
    # dossier tendu, bord haut en creux
    def dos(u, v):
        a = 2 * u - 1
        z1 = Z - 0.02 - 0.155 * (1 - a * a)
        z = h - 0.03 + (z1 - h + 0.03) * v
        y = 0.31 + (B - 0.092 - 0.31) * (z - 0.44) / (Z - 0.46)
        return rg.Point3d(a * (x - 0.012), y + 0.045 * (1 - a * a), z)
    e.nappe(dos, 20, 16, 0.022, et)
    e.coque([(0.0, h - 0.028, 0.285, 0.0), (0.05, h, 0.300, 0.0), (0.22, h - 0.025, 0.300, 0.004), (0.42, h - 0.055, 0.285, 0.006)], 0.075, et, 0.12, 18, 16)


def fauteuil_coquille(e):
    """Coquille rembourrée dans un cadre de bois à accoudoirs, pieds fuselés."""
    A, B, Z, h = e.A, e.B, e.Z, 0.37
    mat, et = e.mat("bois", BOIS), e.mat("etoffe", ETOFFES)
    haut = e.v["dossier"] == "haut"
    x = A / 2.0 - 0.030
    for s in (-1, 1):
        e.saucisse([(s * (x - 0.045), 0.075, 0), (s * (x - 0.012), 0.115, 0.30), (s * (x - 0.004), 0.150, 0.55)], 0.034, lambda t: 0.028 + 0.018 * t, mat, 12, 2.6, (0, 1, 0), 0.0)
        e.saucisse([(s * (x - 0.075), B - 0.14 if not haut else B - 0.10, 0), (s * (x - 0.045), 0.52, 0.30), (s * (x - 0.012), 0.505, 0.505)], 0.032, lambda t: 0.028 + 0.016 * t, mat, 12, 2.6, (0, 1, 0), 0.0)
        e.saucisse(courbe([(s * (x + 0.006), 0.075, 0.545), (s * (x + 0.008), 0.18, 0.562), (s * x, 0.36, 0.535), (s * (x - 0.02), 0.56, 0.495)], e.nb(14, 4)), lambda t: 0.062 - 0.034 * t, 0.026, mat, 12, 2.6, bout=0.02)
        e.latte((s * (x - 0.022), 0.13, 0.255), (s * (x - 0.05), 0.53, 0.185), 0.026, 0.052, mat, (0, 0, 1))
    for y, z in ((0.14, 0.245), (0.51, 0.185)):
        e.latte((-x + 0.03, y, z), (x - 0.03, y, z), 0.024, 0.048, mat, (0, 0, 1))
    H = Z
    yt = B - 0.045
    P = [(0.035, h - 0.075, 0.215, 0.0), (0.075, h - 0.030, 0.255, 0.006), (0.22, h - 0.050, 0.275, 0.030), (0.40, h - 0.095, 0.270, 0.065), (0.515, h - 0.055, 0.268, 0.090),
         (0.575, h + 0.08, 0.268, 0.095), (0.575 + 0.5 * (yt - 0.575), h + 0.08 + 0.5 * (H - h - 0.08), 0.268, 0.080), (yt - 0.01, H - 0.055, 0.225, 0.045), (yt + 0.012, H - 0.022, 0.19, 0.03)]
    e.coque(P, lambda u, v: 0.055, et, 0.10, 22, 44)
    e.coque([(0.040, h - 0.030, 0.205, 0.0), (0.10, h - 0.002, 0.240, 0.004), (0.26, h - 0.030, 0.245, 0.012), (0.44, h - 0.065, 0.215, 0.018)], 0.055, et, 0.30, 16, 16)
    if haut:
        e.coque([(yt - 0.095, H - 0.235, 0.165, 0.030), (yt - 0.070, H - 0.15, 0.180, 0.034), (yt - 0.045, H - 0.065, 0.165, 0.030)], 0.045, et, 0.30, 14, 10)


def fauteuil_corolle(e):
    """Grande corolle rembourrée inclinée en arrière, coussin d'assise en langue, quatre pieds obliques."""
    A, B, Z, h = e.A, e.B, e.Z, 0.40
    mat, et = e.mat("bois", BOIS), e.mat("etoffe", ETOFFES)
    a = A / 2.0 - 0.03
    D = [(0, 0.085, h - 0.075), (0.21, 0.095, h - 0.060), (0.300, 0.17, h + 0.085), (0.375, 0.315, h + 0.215), (a, 0.52, h + 0.345), (0.375, 0.735, h + 0.455), (0.21, B - 0.055, Z - 0.045), (0, B - 0.030, Z - 0.020)]
    e.vasque(D, (0.345, 0.235), (0.215, 0.215), 0.040, et, 72, 13, 0.62, 0.0)
    e.coque([(0.050, h - 0.060, 0.20, 0.0), (0.12, h - 0.020, 0.245, 0.004), (0.30, h - 0.065, 0.250, 0.016), (0.47, h - 0.090, 0.225, 0.020), (0.60, h + 0.02, 0.185, 0.020)], 0.100, et, 0.26, 18, 26)
    e.galet(0.130, 0.060, 0.045, lambda x, y, z: rg.Point3d(x, 0.795 + 0.55 * y - 0.8 * z, Z - 0.135 + 0.85 * y + 0.55 * z), et, 2.2)
    pieds(e, (0.155, 0.22, 0.130, 0.47), (0.245, 0.030, 0.180, 0.63), 0.235, 0.014, 0.024, mat)


def fauteuil_boutons(e):
    """Fauteuil de mouton : dossier en ailes capitonné de cinq boutons, assise épaisse, pieds fuselés ; ou canapé deux places."""
    A, B, Z = e.A, e.B, e.Z
    mat, et = e.mat("bois", BOIS), e.mat("etoffe", ETOFFES)
    zb = 0.20
    a = A / 2.0
    ec = a - 0.404

    def dos(u, v):
        w = PI * u
        c, s = -math.cos(w), math.sin(w)
        z1 = Z - 0.02 - 0.115 * (1 - s) ** 0.8 - 0.030 * math.sin(2 * PI * min(u, 1 - u) * 2) ** 2 * (1 if 0.0 < min(u, 1 - u) < 0.25 else 0)
        z0 = zb + 0.055 + 0.060 * (1 - s)
        z = z0 + (z1 - z0) * v
        ev = 0.80 + 0.20 * v ** 1.1
        x = (a - 0.060 - ec) * ev * (1 if c >= 0 else -1) * abs(c) ** 0.72 + ec * max(-1.0, min(1.0, 2.2 * c))
        y = 0.265 + (B - 0.265 - 0.055) * (0.78 + 0.22 * v) * s ** 0.80 - 0.105 * (1 - s) * v
        return rg.Point3d(x, y, z)
    e.nappe(dos, 44, 16, lambda u, v: 0.095 - 0.025 * v, et)
    w = a - 0.108
    e.garni(-w, w, 0.0, 0.60, zb, zb + 0.185, et, 0.014, 0.0, 14)
    if e.fin:
        nb = 1 if A < 1.2 else 3
        for i, j in [(q, 1) for q in range(-nb, nb + 1)] + [(q + 0.5, 0) for q in range(-nb, nb)]:
            u, v = 0.5 + 0.085 * i / (1.0 if nb == 1 else 1.6), 0.50 + 0.22 * j
            q, d = dos(u, v), 0.045
            e.globe(q.X, q.Y - d, q.Z, 0.013, et, 8)
    pieds(e, (w - 0.055, 0.075, w - 0.075, 0.50), (w - 0.040, 0.045, w - 0.055, B - 0.13), zb + 0.02, 0.013, 0.024, mat)


def fauteuil_rouleaux(e):
    """Fauteuil et canapé bas : cadre de bois à gros pieds ronds, accoudoirs en rouleaux, assise et dossier suspendus."""
    A, B, Z = e.A, e.B, e.Z
    mat, et = e.mat("bois", BOIS), e.mat("etoffe", ETOFFES)
    x = A / 2.0
    xi = x - 0.185
    for s in (-1, 1):
        for y in (0.085, 0.50):
            if y < 0.3:
                e.tour(s * (x - 0.125), y, [(0, 0), (0.028, 0), (0.030, 0.003), (0.030, 0.43), (0, 0.43)], mat, 28)
            else:
                e.bloc(s * (x - 0.155), s * (x - 0.095), 0.42, 0.565, 0, 0.43, mat, 0.004)
        n = 7
        e.saucisse([(s * (x - 0.095), 0.0 + 0.62 * i / n, 0.462) for i in range(n + 1)], 0.190, 0.088, et, 18, 2.6, bout=0.05)
        e.latte((s * xi, 0.05, 0.29), (s * xi, 0.60, 0.20), 0.028, 0.07, mat, (0, 0, 1))
    e.latte((-x + 0.13, 0.085, 0.245), (x - 0.13, 0.085, 0.245), 0.028, 0.080, mat, (0, 0, 1))
    e.latte((-x + 0.13, 0.535, 0.185), (x - 0.13, 0.535, 0.185), 0.028, 0.080, mat, (0, 0, 1))
    w = xi - 0.002
    nb = 1 if A < 1.2 else 2
    for i in range(nb):
        c = (2 * i + 1 - nb) * w / nb
        l = w / nb
        def trans(P, c=c):
            m = e.coque(P, 0.115, et, 0.07, 14, 20)
            m.Translate(c, 0, 0)
        trans([(0.012, 0.335, l - 0.01, 0.0), (0.08, 0.355, l, 0.0), (0.30, 0.300, l, 0.0), (0.56, 0.245, l - 0.01, 0.0)])
        trans([(0.565, 0.315, l - 0.01, 0.0), (0.62, 0.44, l, 0.0), (0.685, 0.56, l, 0.0), (B - 0.055, Z - 0.025, l - 0.015, 0.0)])


THE = {"club": (0.70, 0.58, 0.78, 0.47), "lounge": (0.89, 0.70, 0.78, 0.47), "haut": (0.89, 0.71, 1.20, 0.43),
       "canape": (1.90, 0.71, 0.78, 0.47), "canape_haut": (1.90, 0.71, 1.20, 0.43)}


def fauteuil_alcove(e):
    """Alcôve rembourrée jusqu'au sol, dossier et accoudoirs d'une seule courbe, plinthe en retrait."""
    A, B, Z, h = THE[e.v["format"]]
    et = e.mat("etoffe", ETOFFES)
    haut = Z > 1
    a = A / 2.0
    R = min(a, B - 0.02)
    ec = a - R * (0.96 if a > 0.5 else 1.0) if a > 0.6 else 0.0
    pl = 0.045
    ep = 0.105
    bras = (Z - 0.08) if not haut else 0.78

    def plan(u, d):
        """Point du mur à la fraction u, à d à l'intérieur du nu extérieur."""
        w = PI * u
        c, s = -math.cos(w), math.sin(w)
        rx, ry = a - ec - d, B - d
        return ((1 if c >= 0 else -1) * rx * abs(c) ** 0.80 + ec * max(-1.0, min(1.0, 3.0 * c)), ry * s ** 0.86)

    def mur(u, v):
        x, y = plan(u, ep / 2.0)
        s = math.sin(PI * u)
        z1 = bras + (Z - bras) * (y / (B - ep / 2.0)) ** (0.8 if haut else 1.0) - 0.0
        return rg.Point3d(x, y, pl + (z1 - 0.004 - pl) * v)
    e.nappe(mur, 48, 14, ep, et)
    n = e.nb(36, 10)
    C = [plan(i / float(n), ep * 0.75) for i in range(n + 1)]
    av = 0.02
    # assise : même contour, l'avant légèrement bombé
    m = e.nb(10, 3)
    F = [(C[-1][0] + (C[0][0] - C[-1][0]) * i / float(m), -av - 0.030 * math.sin(PI * i / float(m)) + 0.02) for i in range(1, m)]
    Q = [(x, max(y, -av + 0.02)) for x, y in C][::-1]
    e.galette(Q + [(-x, y) for x, y in F], pl, h, et, 0.028, 0.004)
    e.galette([(x * 0.94, 0.03 + y * 0.94) for x, y in Q], 0, pl + 0.004, PIED_FONCE, 0)


def fauteuil_pivot(e):
    """Petit fauteuil rond pivotant : tambour d'assise et dossier demi-rond, plinthe en retrait."""
    A, B, Z, h = e.A, e.B, e.Z, 0.44
    et = e.mat("etoffe", ETOFFES)
    a, b = A / 2.0, B / 2.0
    ep = 0.105

    def mur(u, v):
        w = math.radians(-2 + 184 * u)
        s = max(0.0, math.sin(w))
        z0, z1 = h - 0.20, h + 0.02 + (Z - h - 0.02) * min(1.0, 1.30 * s) ** 0.62
        k = 1 - 0.04 * v
        return rg.Point3d(-(a - ep / 2.0) * k * math.cos(w), b + (b - ep / 2.0) * k * math.sin(w), z0 + (z1 - 0.004 - z0) * v)
    e.nappe(mur, 44, 16, lambda u, v: ep, et)
    P = [(0, 0.05), (0.86, 0.05), (0.90, 0.055), (0.985, 0.70 * h), (0.985, h - 0.035), (0.95, h - 0.012), (0.85, h), (0, h)]
    n = e.pair(64, 16)
    C = ellipse(0, b, a, b, n)
    e.pose(grille_fermee([[rg.Point3d(x * r, b + (y - b) * r, z) for x, y in C] for r, z in P[1:-1]], rg.Point3d(0, b, 0.05), rg.Point3d(0, b, h)), et)
    e.galette([(x * 0.78, b + (y - b) * 0.78) for x, y in C], 0, 0.054, PIED_FONCE, 0)


def fauteuil_galet(e):
    """Fauteuil rond très rembourré : dossier et accoudoirs d'un seul bourrelet, base pleine ; pivotant en option."""
    B, Z = e.B, e.Z
    A = e.A
    et = e.mat("etoffe", ETOFFES)
    h = 0.424
    z0 = 0.045
    ep = 0.20
    a, ys = A / 2.0 - ep / 2.0, 0.40
    k = e.nb(44, 14)
    P = []
    for i in range(k + 1):
        w = math.radians(-32 + 244.0 * i / k)
        s = math.sin(w)
        P.append((-a * math.cos(w) * (1.0 if s > 0 else 0.99), ys + (B - ep / 2.0 - ys) * s if s > 0 else ys + 0.50 * s, 0.0))
    H = lambda t: Z - z0 - 0.09 * (1 - math.sin(PI * t) ** 1.5)
    e.saucisse([(x, y, z0 + H(i / float(k)) / 2.0) for i, (x, y, _q) in enumerate(P)], ep, H, et, 22, 3.0, bout=0.10)
    r = A / 2.0 - ep * 0.62
    C = ellipse(0, 0.40, r, 0.395, e.pair(56, 16), 2.3)
    prof = [(0.92, z0), (0.99, z0 + 0.02), (1.0, 0.22), (1.0, h - 0.075), (0.975, h - 0.030), (0.91, h - 0.006), (0.80, h)]
    e.pose(grille_fermee([[rg.Point3d(x * q, 0.40 + (y - 0.40) * q, z) for x, y in C] for q, z in prof], rg.Point3d(0, 0.40, z0), rg.Point3d(0, 0.40, h + 0.004)), et)
    if e.v["pied"] == "pivot":
        e.tour(0, 0.42, [(0, 0), (0.25, 0), (0.25, 0.014), (0.10, 0.018), (0.10, z0 + 0.02), (0, z0 + 0.02)], ACIER_NOIR, 48)
    else:
        e.galette([(x * 0.86, 0.42 + (y - 0.40) * 0.86) for x, y in C], 0, z0 + 0.01, PIED_FONCE, 0)


def fauteuil_toile(e):
    """Châssis de tube et housse de toile : une assise suspendue et un dossier tendu ; fauteuil, 2 ou 3 places."""
    A, B, Z = e.A, e.B, e.Z
    m, et = e.mat("acier", METAUX), e.mat("etoffe", ETOFFES)
    r, x, h = 0.0125, A / 2.0 - 0.0125, 0.40 if A > 0.7 else 0.43
    for s in (-1, 1):
        e.fer([((s * x, 0.040, 0), 0, 0), ((s * x, 0.012, h + 0.155), 0.06, 0.55), ((s * x, B - 0.20, h + 0.165), 0, 0)], r, m, 14)
        e.tube([(s * x, B - 0.12, 0), (s * x, B - 0.20, h * 0.85)], r, m, 14)
        e.fer([((s * x, 0.05, h - 0.06), 0, 0), ((s * x, B - 0.25, h - 0.145), 0.09, 0.5), ((s * x, B - 0.020, Z - 0.030), 0, 0)], r, m, 14)
    for y, z in ((0.05, h - 0.06), (B - 0.24, h - 0.140), (B - 0.020, Z - 0.030)):
        e.tube([(-x, y, z), (x, y, z)], r, m, 14)
    gros = A > 0.7
    nb = max(1, int(round(A / 0.77)))
    l = (x - 0.018) / nb
    for i in range(nb):                      # un coussin d'assise et un dossier par place
        c = (2 * i + 1 - nb) * l
        P = [(0.010, h - 0.050, l - 0.004, 0), (0.09, h - 0.006, l, 0), (0.32, h - 0.050, l, 0), (B - 0.28, h - 0.115, l - 0.006, 0)]
        D = [(B - 0.300, h - 0.050, l - 0.035, 0), (B - 0.225, h + 0.11, l - 0.025, 0), (B - 0.130, h + 0.29, l - 0.030, 0), (B - 0.050, Z - 0.006, l - 0.045, 0)]
        for Q, ep in ((P, 0.150 if gros else 0.085), (D, 0.130 if gros else 0.070)):
            e.coque(Q, ep, et, 0.05, 16, 22).Translate(c, 0, 0)


def fauteuil_haut_tresse(e):
    """Chaise tressée d'un trait à haut dossier galbé, pieds carrés gainés du même tressage."""
    A, B, Z, h = e.A, e.B, e.Z, 0.46
    t = e.mat("tresse", TRESSES)
    for s in (-1, 1):
        e.latte((s * (A / 2.0 - 0.030), 0.030, 0), (s * (A / 2.0 - 0.030), 0.034, h - 0.02), 0.040, 0.040, t)
        e.latte((s * (A / 2.0 - 0.030), B - 0.12, 0), (s * (A / 2.0 - 0.030), B - 0.17, h - 0.02), 0.040, 0.040, t)
    e.bloc(-A / 2.0 + 0.008, A / 2.0 - 0.008, 0.008, B - 0.10, h - 0.085, h, t, 0.012, 0.02)
    P = [(B - 0.165, h - 0.06, A / 2.0 - 0.004, 0.010), (B - 0.150, h + 0.10, A / 2.0, 0.030), (B - 0.115, h + 0.26, A / 2.0 - 0.006, 0.036), (B - 0.045, Z - 0.05, A / 2.0 - 0.020, 0.024), (B - 0.018, Z - 0.004, A / 2.0 - 0.06, 0.01)]
    e.coque(P, 0.026, t, 0.06, 18, 24)


VICTOR = {"repas": (0.684, 0.62, 0.892), "salon": (0.798, 0.791, 0.892), "large": (0.812, 0.782, 0.910)}


def fauteuil_crosses(e):
    """Fauteuil tressé à dossier en gerbe et accoudoirs en crosse, bordé d'un boudin ; canapé deux places et demie."""
    A, B, Z = e.A, e.B, e.Z
    t = e.mat("tresse", TRESSES)
    h = 0.40
    a = A / 2.0
    zb = h + 0.225
    L = [(a - 0.052, 0.055, zb - 0.035), (a - 0.030, 0.085, zb), (a - 0.024, 0.22, zb + 0.012), (a - 0.045, 0.40, zb + 0.045), (a - 0.115, B - 0.13, zb + 0.155), (0.62 * a, B - 0.055, Z - 0.035), (0.30 * a, B - 0.024, Z - 0.014), (0, B - 0.018, Z - 0.012)]
    C = courbe([(-x, y, z) for x, y, z in L] + L[-2::-1], e.nb(56, 16))
    e.tube(C, 0.0165, t, 12)
    F = [(a - 0.075, 0.060), (a - 0.070, 0.12), (a - 0.070, 0.25), (a - 0.085, 0.40), (a - 0.150, B - 0.23), (0.55 * a, B - 0.17), (0.28 * a, B - 0.145), (0, B - 0.14)]
    S = courbe([(-x, y, h - 0.02) for x, y in F] + [(x, y, h - 0.02) for x, y in F[-2::-1]], len(C) - 1)

    def mur(u, v):
        p, q = _lisse(S, u), _lisse(C, u)
        g = 0.05 * math.sin(PI * v)
        return rg.Point3d(p[0] + (q[0] - p[0]) * v, p[1] + (q[1] - p[1]) * v - g * math.sin(PI * u), p[2] + (q[2] - p[2]) * v)
    e.nappe(mur, 44, 10, 0.012, t, False)
    fr = [(-a + 0.075, 0.03)] + [(p[0], p[1]) for p in S] + [(a - 0.075, 0.03)]
    e.galette(fr[::-1], h - 0.095, h - 0.004, t, 0.010)
    pieds(e, (a - 0.095, 0.060, 0.62 * a, B - 0.20), (a - 0.090, 0.030, 0.62 * a, B - 0.075), h - 0.09, 0.017, 0.022, t)
    nb = 1 if A < 1.2 else 2
    if e.v["coussin"] == "oui":
        w = a - 0.118
        for i in range(nb):
            x0, x1 = -w + 2 * w * i / nb, -w + 2 * w * (i + 1) / nb
            e.garni(x0 + 0.002, x1 - 0.002, 0.030, B - 0.265, h, h + 0.085, LIN, 0.014, 0.0, 12)


_choixbras = choix("bras", "Accoudoirs", ("non", "Sans"), ("oui", "Avec"))
_haut3 = choix("hauteur", "Hauteur", ("repas", "Repas"), ("comptoir", "Comptoir"), ("bar", "Bar"))
_g = lambda *o: choix("garniture", "Garnissage", *o)
_t3 = lambda T: (lambda v: T[v["hauteur"]][:3])
_f3 = lambda T: (lambda v: T[v["format"]][:3])


def _ronde(v):
    A, B, Z, _h = RONDE[v["hauteur"]]
    return A, B, Z + ({"repas": 0.035, "comptoir": 0.07, "bar": 0.07}[v["hauteur"]] if v["dossier"] == "grand" else 0.0)


def _jupe(v):
    if v["format"] == "chaise":
        return {"jupe": 0.74, "luge": 0.735, "pieds": 0.735}[v["pied"]], 0.651, 0.795
    return {"jupe": 0.868, "luge": 0.868, "pieds": 0.824}[v["pied"]], 0.803, 0.693


PIECES = {
    "chaise_ronde": fiche("Chaise ronde en tube", "Chaises", chaise_ronde, (0.455, 0.51, 0.765), [
        _haut3, choix("dossier", "Dossier", ("petit", "Petit"), ("grand", "Grand")), _g(("bois", "Bois"), ("cuir", "Cuir noir")), ESSENCE, METAL], _ronde, True),
    "tabouret_rond": fiche("Tabouret rond en tube", "Tabourets", tabouret_rond, (0.455, 0.455, 0.47), [
        choix("hauteur", "Hauteur", ("bas", "Bas, 47 cm"), ("comptoir", "Comptoir, 65 cm"), ("bar", "Bar, 75 cm")), ESSENCE, METAL], lambda v: (TABOURET3[v["hauteur"]][0], TABOURET3[v["hauteur"]][0], TABOURET3[v["hauteur"]][1]), True),
    "chaise_plaquee": fiche("Chaise en contreplaqué moulé", "Chaises", chaise_plaquee, (0.53, 0.51, 0.80), [
        _haut3, _choixbras, _g(("bois", "Bois"), ("assise", "Assise tapissée"), ("tout", "Tapissée")), etoffe("gris", "anthracite", "cuir", "noir", "boucle"), ESSENCE, METAL],
        lambda v: (0.63,) + COQUE_P["repas"][1:3] if v["hauteur"] == "repas" and v["bras"] == "oui" else COQUE_P[v["hauteur"]][:3], True),
    "chaise_travail": fiche("Chaise de travail à roulettes", "Chaises", chaise_travail, (0.64, 0.60, 0.79), [
        _choixbras, _g(("bois", "Bois"), ("tapisse", "Tapissée")), etoffe("gris", "anthracite", "noir"), ESSENCE, METAL], None, True),
    "chaise_enveloppante": fiche("Chaise à coque enveloppante", "Chaises", chaise_enveloppante, (0.50, 0.574, 0.81), [
        choix("forme", "Forme", ("simple", "Sans accoudoirs"), ("bras", "Avec accoudoirs")), _haut3, choix("pied", "Piètement", ("bois", "Bois"), ("acier", "Tube"), ("pivot", "Étoile"), ("roulettes", "Étoile à roulettes")),
        choix("coque", "Coque", ("coque", "Teintée"), ("blanc", "Blanche"), ("gris", "Tissu gris"), ("cuir", "Cuir brun"), ("noir", "Cuir noir")), ESSENCE, METAL], _env, True),
    "chaise_dossier_large": fiche("Chaise à grand dossier moulé", "Chaises", chaise_dossier_large, (0.56, 0.57, 0.82), [
        choix("format", "Format", ("repas", "Repas"), ("salon", "Basse"), ("bascule", "À bascule")), _g(("bois", "Bois"), ("tapisse", "Tapissée")), etoffe("gris", "anthracite", "cuir", "boucle"), ESSENCE, METAL], _f3(LARGE_D), True),
    "chaise_cintree": fiche("Chaise à dossier cintré", "Chaises", chaise_cintree, (0.52, 0.52, 0.78), [
        _choixbras, choix("assise", "Assise", ("bois", "Bois"), ("cuir", "Cuir brun"), ("noir", "Cuir noir"), ("gris", "Tissu gris")), ESSENCE], lambda v: (0.57 if v["bras"] == "oui" else 0.52, 0.52, 0.78), True),
    "chaise_boucle": fiche("Chaise à pieds en boucle", "Chaises", chaise_boucle, (0.475, 0.50, 0.78), [
        _g(("bois", "Bois"), ("assise", "Assise tapissée"), ("tout", "Tapissée")), etoffe("gris", "cuir", "noir", "boucle"), ESSENCE], None, True),
    "chaise_coque_haute": fiche("Chaise à dossier coque", "Chaises", chaise_coque_haute, (0.475, 0.485, 0.80), [
        choix("coque", "Dossier", ("bois", "Bois"), ("gris", "Tissu gris"), ("noir", "Cuir noir")), choix("coussin", "Galette d'assise", ("non", "Non"), ("oui", "Oui")), ESSENCE], None, True),
    "chaise_cordes": fiche("Chaise à cordes croisées", "Chaises", chaise_cordes, (0.52, 0.50, 0.80), [
        choix("format", "Format", ("repas", "Repas"), ("salon", "Basse et large")), choix("corde", "Cordes", ("noir", "Noires"), ("naturel", "Naturelles"), ("gris", "Grises")), METAL], _f3(CORDES), True),
    "chaise_tressee": fiche("Chaise à coque tressée", "Chaises", chaise_tressee, (0.57, 0.556, 0.77), [
        choix("format", "Format", ("basse", "Dossier bas"), ("haute", "Dossier haut"), ("comptoir", "Comptoir")), choix("pied", "Piètement", ("bois", "Bois"), ("acier", "Tube"), ("porte", "Porte-à-faux")), TRESSE, ESSENCE, METAL], _f3(TRESSEE), True),
    "chaise_panier": fiche("Chaise corbeille tressée", "Chaises", chaise_panier, (0.604, 0.577, 0.82), [
        choix("pied", "Piètement", ("bois", "Bois"), ("luge", "Luge"), ("acier", "Quatre tubes")), choix("coussin", "Coussin", ("non", "Non"), ("oui", "Oui")), TRESSE, ESSENCE, METAL], None, True),
    "chaise_filante": fiche("Chaise tressée sans accoudoirs", "Chaises", chaise_filante, (0.48, 0.535, 0.815), [
        _haut3, choix("pied", "Piètement", ("bois", "Bois"), ("acier", "Tube")), TRESSE, ESSENCE, METAL], _t3(CORDEE), True),
    "chaise_haut_tressee": fiche("Chaise tressée à haut dossier", "Chaises", fauteuil_haut_tresse, (0.457, 0.547, 0.905), [TRESSE], None, True),
    "chaise_pastille": fiche("Chaise à dossier ovale", "Chaises", chaise_pastille, (0.48, 0.493, 0.818), [
        choix("format", "Format", ("repas", "Repas"), ("comptoir", "Comptoir"), ("bar", "Bar"), ("salon", "Fauteuil bas")), _choixbras, choix("assise", "Garniture", ("bois", "Bois"), ("gris", "Tissu gris"), ("cuir", "Cuir brun"), ("noir", "Cuir noir"), ("boucle", "Bouclette")), ESSENCE], _past, True),
    "chaise_volant": fiche("Chaise à dossier en volant", "Chaises", chaise_volant, (0.484, 0.479, 0.792), [
        _choixbras, choix("assise", "Assise", ("bois", "Bois"), ("cuir", "Cuir brun"), ("noir", "Cuir noir"), ("gris", "Tissu gris")), ESSENCE], lambda v: (0.549 if v["bras"] == "oui" else 0.484, 0.479, 0.791), True),
    "chaise_arc": fiche("Chaise ronde à dossier en arc", "Chaises", chaise_arc, (0.488, 0.458, 0.759), [
        choix("format", "Format", ("repas", "Repas"), ("salon", "Fauteuil bas")), choix("assise", "Assise", ("bois", "Bois"), ("boucle", "Bouclette"), ("cuir", "Cuir brun"), ("gris", "Tissu gris")), ESSENCE], lambda v: (0.488, 0.458, 0.759) if v["format"] == "repas" else (0.688, 0.631, 0.695), True),
    "tabouret_ovale": fiche("Tabouret haut à dossier ovale", "Tabourets", tabouret_pastille, (0.403, 0.452, 0.94), [
        choix("hauteur", "Hauteur", ("comptoir", "Comptoir, 65 cm"), ("bar", "Bar, 75 cm")), choix("assise", "Garniture", ("gris", "Tissu gris"), ("bois", "Bois"), ("boucle", "Bouclette"), ("cuir", "Cuir brun")), choix("pied", "Pieds", ("bois", "Bois"), ("acier", "Acier noir")), ESSENCE], _t3(PAST_H), True),
    "fauteuil_ovale": fiche("Fauteuil bas à dossier ovale", "Fauteuils", fauteuil_pastille, (0.713, 0.642, 0.798), [etoffe("boucle", "gris", "anthracite", "cuir"), METAL], None, True),
    "fauteuil_plaque": fiche("Fauteuil bas en contreplaqué moulé", "Fauteuils", fauteuil_plaque, (0.69, 0.66, 0.71), [
        _g(("bois", "Bois"), ("assise", "Assise tapissée"), ("tout", "Tapissé")), etoffe("gris", "anthracite", "cuir", "noir", "boucle"), ESSENCE, METAL], None, True),
    "fauteuil_enveloppant": fiche("Fauteuil enveloppant", "Fauteuils", fauteuil_enveloppant, (0.76, 0.702, 0.806), [etoffe("gris", "boucle", "anthracite", "cuir", "noir"), ESSENCE], None, True),
    "fauteuil_jupe": fiche("Fauteuil fer à cheval", "Fauteuils", fauteuil_jupe, (0.868, 0.803, 0.693), [
        choix("format", "Format", ("fauteuil", "Fauteuil"), ("chaise", "Chaise")), choix("pied", "Piètement", ("jupe", "Jupe de bois"), ("luge", "Arceaux"), ("pieds", "Quatre tubes")), etoffe("boucle", "gris", "taupe", "cuir"), ESSENCE, METAL], _jupe, True),
    "fauteuil_oreilles": fiche("Fauteuil à oreilles rondes", "Fauteuils", fauteuil_oreilles, (0.713, 0.669, 0.906), [etoffe("peau", "boucle", "cuir", "gris"), ESSENCE], None, True),
    "fauteuil_coquille": fiche("Fauteuil coquille à accoudoirs", "Fauteuils", fauteuil_coquille, (0.72, 0.77, 0.72), [
        choix("dossier", "Dossier", ("bas", "Bas"), ("haut", "Haut")), etoffe("peau", "gris", "cuir", "noir", "boucle"), ESSENCE], lambda v: (0.72, 0.77, 0.72) if v["dossier"] == "bas" else (0.82, 0.81, 0.88), True),
    "fauteuil_corolle": fiche("Fauteuil corolle", "Fauteuils", fauteuil_corolle, (0.88, 0.91, 0.93), [etoffe("peau", "boucle", "gris", "anthracite"), ESSENCE], None, True),
    "fauteuil_boutons": fiche("Fauteuil à ailes et boutons", "Fauteuils", fauteuil_boutons, (0.808, 0.759, 0.755), [etoffe("peau", "boucle", "gris", "taupe"), ESSENCE], None, True),
    "canape_boutons": fiche("Canapé à ailes et boutons", "Canapés", fauteuil_boutons, (1.58, 0.76, 0.76), [etoffe("peau", "boucle", "gris", "taupe"), ESSENCE], None, True),
    "fauteuil_rouleaux": fiche("Fauteuil bas à rouleaux", "Fauteuils", fauteuil_rouleaux, (0.936, 0.774, 0.686), [longueur("A", "Largeur", 0.936, 0.90, 1.00), etoffe("boucle", "peau", "gris", "cuir"), ESSENCE], None, True),
    "canape_rouleaux": fiche("Canapé bas à rouleaux", "Canapés", fauteuil_rouleaux, (1.816, 0.773, 0.686), [longueur("A", "Longueur", 1.816, 1.40, 2.20), etoffe("boucle", "peau", "gris", "cuir"), ESSENCE], None, True),
    "fauteuil_alcove": fiche("Fauteuil alcôve", "Fauteuils", fauteuil_alcove, (0.89, 0.70, 0.78), [choix("format", "Format", ("lounge", "Large, 89 cm"), ("club", "Étroit, 70 cm"), ("haut", "Haut dossier")), etoffe("gris", "boucle", "taupe", "cuir", "anthracite")], _f3(THE), True),
    "canape_alcove": fiche("Canapé alcôve", "Canapés", fauteuil_alcove, (1.90, 0.71, 0.78), [choix("format", "Format", ("canape", "Dossier bas"), ("canape_haut", "Haut dossier")), etoffe("gris", "boucle", "taupe", "cuir", "anthracite")], _f3(THE), True),
    "fauteuil_pivotant": fiche("Fauteuil rond pivotant", "Fauteuils", fauteuil_pivot, (0.72, 0.70, 0.78), [choix("format", "Format", ("72", "Ø 72"), ("60", "Ø 60")), etoffe("gris", "boucle", "taupe", "cuir")], lambda v: (0.72, 0.70, 0.78) if v["format"] == "72" else (0.60, 0.58, 0.78), True),
    "fauteuil_galet": fiche("Fauteuil galbé à bourrelet", "Fauteuils", fauteuil_galet, (0.865, 0.77, 0.75), [choix("pied", "Pied", ("socle", "Socle"), ("pivot", "Pivotant")), etoffe("boucle", "gris", "taupe", "lin")], None, True),
    "fauteuil_toile": fiche("Fauteuil en tube et toile", "Fauteuils", fauteuil_toile, (0.788, 0.878, 0.837), [choix("format", "Format", ("salon", "Salon"), ("chaise", "Petit")), etoffe("lin", "boucle", "anthracite"), METAL], lambda v: (0.788, 0.878, 0.837) if v["format"] == "salon" else (0.632, 0.663, 0.784), True),
    "canape_toile": fiche("Canapé en tube et toile", "Canapés", fauteuil_toile, (2.332, 0.878, 0.837), [choix("format", "Format", ("3", "Trois places"), ("2", "Deux places")), etoffe("lin", "boucle", "anthracite"), METAL], lambda v: (2.332 if v["format"] == "3" else 1.56, 0.878, 0.837), True),
    "fauteuil_crosses": fiche("Fauteuil tressé à crosses", "Fauteuils", fauteuil_crosses, (0.798, 0.791, 0.892), [choix("format", "Format", ("salon", "Salon"), ("large", "Large")), choix("coussin", "Coussin", ("oui", "Oui"), ("non", "Non")), TRESSE], _f3(VICTOR), True),
    "canape_crosses": fiche("Canapé tressé à crosses", "Canapés", fauteuil_crosses, (1.598, 0.796, 0.904), [choix("coussin", "Coussins", ("oui", "Oui"), ("non", "Non")), TRESSE], None, True),
}
