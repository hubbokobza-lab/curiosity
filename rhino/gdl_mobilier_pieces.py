# -*- coding: utf-8 -*-
"""Mobilier d'après photos : dix pièces relevées sur des images de catalogue.

    chaise_tube       chaise en tube cintré, dossier boudin          réglage : hauteur d'assise
    fauteuil_boudins  fauteuil bas à quatre boudins cintrés          réglage : nombre de boudins
    lampe_plissee     lampe de table, abat-jour plissé sur boule     réglage : diamètre
    table_cannelee    table basse ronde à plateau creusé, pied côtelé réglages : diamètre, hauteur
    canape_cadre      canapé à cadre de bois, coussins libres        réglage : 2, 3 ou 4 places
    tabouret_haut     tabouret à quatre pieds, cercle repose-pieds   réglage : hauteur
    suspension_feutre suspension en cône de feutre plissé            réglages : diamètre, câble
    lampadaire_globe  lampadaire, socle de pierre, globe opale       réglage : hauteur
    table_plateau     table à plateau, piètement de fer croisé       réglages : diamètre, hauteur
    enfilade_lamelles enfilade à portes à lamelles                   réglage : longueur

Matériaux de rendu : MATERIAUX les associe aux couleurs ; habiller(doc, attributs, rgb) les pose.
Textures de bois : TEXTURES, images dessinées par tools/textures_bois.py ; fil() pose leurs coordonnées.

La correspondance avec les photos est tenue à part, hors du dépôt.

Mêmes conventions que gdl_mobilier (dont ce module reprend les outils) : mètres, X largeur,
Y profondeur avec l'avant en y = 0, Z hauteur, maillages fermés, trois niveaux de détail.
Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import io
import math
import Rhino.Geometry as rg
import os
import gdl_mobilier
from gdl_mobilier import tube, anneau, _fini, DETAILS
from gdl_mobilier import BOIS_FONCE, CANNAGE, CUIR, PIED_FONCE, TISSU, CHENE

ID = "MOBILIER2"
PREFIX = ID + ":"
VERSION = "mobp5"

CHROME = (196, 200, 204)
CUIR_NOIR = (34, 34, 36)
CAOUTCHOUC = (28, 28, 28)
LAINE = (200, 196, 189)
PLISSE = (198, 172, 226)
CORDON = (242, 238, 246)
BOULE = (150, 92, 46)
METAL = (120, 118, 114)
OPALE = (250, 246, 236)
CHENE_CLAIR = (201, 164, 126)
CERISIER = (205, 158, 108)
NOYER_FONCE = (98, 62, 40)
TISSU_GRIS = (176, 176, 173)
INOX = (178, 179, 177)
ACIER_NOIR = (30, 30, 31)
STRATIFIE = (112, 113, 115)
FEUTRE = (236, 236, 230)
LAITON = (184, 143, 80)
TRAVERTIN = (222, 208, 186)
NOYER_FIL = (162, 120, 79)                   # bois à texture : une couleur à soi, une image chacun
NOYER_RAMAGES = (164, 122, 80)

# Matériaux de rendu, retrouvés par la couleur d'objet (chaque couleur n'a qu'un matériau) :
# nom, métal (0 à 1), rugosité, opacité, lumière propre (0 à 1).
MATERIAUX = {
    CHROME: ("Métal chromé", 1.0, 0.10, 1.0, 0.0),
    INOX: ("Inox brossé", 1.0, 0.34, 1.0, 0.0),
    LAITON: ("Laiton brossé", 1.0, 0.28, 1.0, 0.0),
    METAL: ("Métal mat", 1.0, 0.50, 1.0, 0.0),
    ACIER_NOIR: ("Acier laqué noir", 0.0, 0.35, 1.0, 0.0),
    CUIR_NOIR: ("Cuir noir", 0.0, 0.52, 1.0, 0.0),
    CAOUTCHOUC: ("Caoutchouc", 0.0, 0.85, 1.0, 0.0),
    LAINE: ("Tissu laine", 0.0, 1.0, 1.0, 0.0),
    TISSU_GRIS: ("Tissu gris", 0.0, 1.0, 1.0, 0.0),
    FEUTRE: ("Feutre", 0.0, 1.0, 1.0, 0.0),
    PLISSE: ("Papier plissé", 0.0, 0.90, 1.0, 0.0),
    CORDON: ("Cordon", 0.0, 0.90, 1.0, 0.0),
    BOULE: ("Céramique vernissée", 0.0, 0.22, 1.0, 0.0),
    OPALE: ("Verre opale", 0.0, 0.30, 1.0, 0.25),
    CHENE_CLAIR: ("Chêne clair", 0.0, 0.65, 1.0, 0.0),
    CERISIER: ("Bois miel", 0.0, 0.50, 1.0, 0.0),
    NOYER_FONCE: ("Noyer foncé", 0.0, 0.48, 1.0, 0.0),
    STRATIFIE: ("Stratifié mat", 0.0, 0.60, 1.0, 0.0),
    TRAVERTIN: ("Travertin", 0.0, 0.65, 1.0, 0.0),
    NOYER_FIL: ("Noyer de fil", 0.0, 0.55, 1.0, 0.0),
    NOYER_RAMAGES: ("Noyer ramageux", 0.0, 0.55, 1.0, 0.0),
    # pièces de gdl_mobilier
    BOIS_FONCE: ("Hêtre teinté", 0.0, 0.38, 1.0, 0.0),
    CANNAGE: ("Cannage", 0.0, 0.80, 1.0, 0.0),
    CUIR: ("Cuir patiné", 0.0, 0.62, 1.0, 0.0),
    PIED_FONCE: ("Bois noirci", 0.0, 0.45, 1.0, 0.0),
    TISSU: ("Bouclette", 0.0, 1.0, 1.0, 0.0),
    CHENE: ("Chêne", 0.0, 0.55, 1.0, 0.0),
}

TEXTURES = {NOYER_FIL: "noyer_fil.jpg", NOYER_RAMAGES: "noyer_ramages.jpg", CHENE_CLAIR: "chene_fil.jpg",
            CERISIER: "cerisier_fil.jpg", NOYER_FONCE: "noyer_fonce_fil.jpg", BOIS_FONCE: "hetre_fil.jpg"}
FEUILLES = 0.464                             # largeur de l'image du noyer ramageux : 2 feuilles, 29 lamelles

# côtés des tubes, points par mètre, pas des révolutions, points par boudin
FINESSE = {
    "silhouette": {"cotes": 6, "lin": 18, "tour": 16, "boudin": 6},
    "intermediaire": {"cotes": 12, "lin": 60, "tour": 40, "boudin": 12},
    "complet": {"cotes": 20, "lin": 140, "tour": 80, "boudin": 16},
}


def _finesse(reglages):
    d = (reglages or {}).get("detail") or "intermediaire"
    if d not in FINESSE:
        d = "intermediaire"
    return d, FINESSE[d]


# ----------------------------------------------------------------------------
# Outils
# ----------------------------------------------------------------------------
def grille_fermee(anneaux, bas=None, haut=None):
    """Maillage fermé d'une pile d'anneaux de même nombre de points ; bas et haut : points des
    deux pôles. Sans pôles, le dernier anneau se raccorde au premier (corps creux)."""
    m = rg.Mesh()
    n = len(anneaux[0])
    for a in anneaux:
        for p in a:
            m.Vertices.Add(p)
    k = len(anneaux)
    for i in range(k if bas is None else k - 1):
        i2 = (i + 1) % k
        for j in range(n):
            j2 = (j + 1) % n
            m.Faces.AddFace(i * n + j, i * n + j2, i2 * n + j2, i2 * n + j)
    if bas is not None:
        b, h = m.Vertices.Add(bas), m.Vertices.Add(haut)
        for j in range(n):
            j2 = (j + 1) % n
            m.Faces.AddFace(b, j2, j)
            m.Faces.AddFace(h, (k - 1) * n + j, (k - 1) * n + j2)
    return _fini(m, souder=False)


def fil(m, sens, large=1.0, u0=0.0, v0=0.0):
    """Coordonnées de texture en mètres ; sens du fil : "z", ou un angle en plan (0 : X, 90 : Y)."""
    m.TextureCoordinates.Clear()
    w = 0.0 if sens == "z" else math.radians(sens)
    c, s = math.cos(w), math.sin(w)
    for i in range(m.Vertices.Count):
        p, q = m.Vertices[i], m.Normals[i]
        a, b = p.X * c + p.Y * s, p.Y * c - p.X * s
        na, nb = abs(q.X * c + q.Y * s), abs(q.Y * c - q.X * s)
        bout = na > max(nb, abs(q.Z))
        if sens == "z":
            u, v = (b if bout else a), p.Z
        else:
            u, v = (b, p.Z) if bout else (b + p.Z, a)
        m.TextureCoordinates.Add((u - u0) / large, v - v0)
    return m


def fil_rond(m, cx, cy, profil, pas, R, debut=0, fin=None, segments=0):
    """Fil qui suit un cercle, sur les anneaux debut à fin d'une révolution (profil : [(r, z)] des
    anneaux). segments : l'anneau est fait de pièces droites chantournées, le fil s'y cintre."""
    lg = [0.0]
    for (r0, z0), (r1, z1) in zip(profil, profil[1:]):
        lg.append(lg[-1] + math.hypot(r1 - r0, z1 - z0))
    for i in range(debut, len(profil) if fin is None else fin):
        for j in range(pas):
            t = 2 * math.pi * j / pas
            t = t if t <= math.pi else 2 * math.pi - t
            u = lg[i]
            if segments:                     # joints décalés de 18 degrés, fil en miroir de part et d'autre
                d = math.pi / segments
                t = abs((2 * math.pi * j / pas - math.radians(18)) % (2 * d) - d)
                u -= 0.09 * R * t * t
            m.TextureCoordinates.SetTextureCoordinate(i * pas + j, rg.Point2f(u, R * t))
    return m


def tour(cx, cy, profil, pas, arete=None):
    """Révolution d'un profil [(r, z)] qui commence et finit sur l'axe (r = 0)."""
    an = []
    for r, z in profil[1:-1]:
        an.append([rg.Point3d(cx + r * math.cos(2 * math.pi * j / pas),
                              cy + r * math.sin(2 * math.pi * j / pas), z) for j in range(pas)])
    m = grille_fermee(an, rg.Point3d(cx, cy, profil[0][1]), rg.Point3d(cx, cy, profil[-1][1]))
    if arete:
        m.Unweld(math.radians(arete), True)
    return m


def _cubique(p0, p1, p2, p3, nb):
    """Points d'une courbe de Bézier cubique, sans le dernier ; points de dimension quelconque."""
    out = []
    for i in range(nb):
        t = i / float(nb)
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        out.append(tuple(a * w + b * x + c * y + d * z for w, x, y, z in zip(p0, p1, p2, p3)))
    return out


def _droite(p, q, nb):
    return [tuple(a + (b - a) * i / float(nb) for a, b in zip(p, q)) for i in range(nb)]


def _dist(p, q):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(p, q)))


def ligne_cintree(sommets, lin):
    """Polyligne dont chaque sommet intérieur (point, recul, tension) est remplacé par un cintre
    lisse : recul = longueur prise sur chaque côté, tension = longueur des poignées (0 à 1)."""
    pts = [s[0] for s in sommets]
    out = []
    courant = pts[0]
    for i in range(1, len(pts) - 1):
        p, d, h = sommets[i]
        a, b = pts[i - 1], pts[i + 1]
        la, lb = _dist(p, a), _dist(p, b)
        e = tuple(x + (y - x) * d / la for x, y in zip(p, a))
        s = tuple(x + (y - x) * d / lb for x, y in zip(p, b))
        out += _droite(courant, e, max(1, int(_dist(courant, e) * lin * 0.5)))
        he = tuple(x + (y - x) * h for x, y in zip(e, p))
        hs = tuple(x + (y - x) * h for x, y in zip(s, p))
        out += _cubique(e, he, hs, s, max(4, int(2 * d * lin)))
        courant = s
    out += _droite(courant, pts[-1], max(1, int(_dist(courant, pts[-1]) * lin * 0.5)))
    return out + [pts[-1]]


# ----------------------------------------------------------------------------
# Chaise en tube cintré
# ----------------------------------------------------------------------------
def chaise_tube(dims, reglages):
    """Un seul tube fait les deux pieds avant et porte le dossier ; un second, en U renversé, fait
    les pieds arrière ; un cerceau porte l'assise ronde et touche les quatre pieds."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    c, lin = f["cotes"], f["lin"]
    k = dims["A"] / 0.568                    # échelle en plan
    hs = float(rg_.get("hauteur_assise") or 0.488)
    dz = hs - 0.488
    r = 0.0125
    Rc = 0.205 * k                           # axe du cerceau
    cx, cy = dims["A"] / 2.0, Rc + r
    D = Rc + 2 * r - 0.001                   # axe des pieds : tangents au cerceau
    zc = 0.455 + dz
    out = []

    # tube avant : pied, cintre vers l'arrière et l'extérieur, puis demi-ellipse du dossier
    xa = 0.2135 * k
    ya = -math.sqrt(D * D - xa * xa)
    a, y0 = 0.2565 * k, 0.065 * k            # demi-largeur du dossier, début du boudin
    b = 0.305 * k - y0
    zd = 0.7755 + dz
    z1 = 0.545 + dz
    pied = _droite((xa, ya, 0.006), (xa, ya, z1), max(2, int(z1 * lin * 0.4)))
    cintre = _cubique((xa, ya, z1), (xa, ya, z1 + 0.135), (a, y0 - 0.115 * k, zd - 0.012), (a, y0, zd),
                      max(6, int(0.30 * lin)))
    nb = max(12, int(0.85 * lin))
    arc = [(a * math.cos(math.pi * i / nb), y0 + b * math.sin(math.pi * i / nb), zd) for i in range(nb + 1)]
    demi = pied + cintre
    ligne = demi + arc + [(-x, y, z) for x, y, z in reversed(demi)]
    P = lambda q: rg.Point3d(cx + q[0], cy + q[1], q[2])
    out.append((tube([P(q) for q in ligne], r, c), CHROME, "solid"))

    # boudin de cuir : bouts froncés, donc arrondis sur quelques millimètres
    rb = 0.0275
    nb2 = max(12, int(0.85 * lin))
    ang = [math.pi * i / nb2 for i in range(nb2 + 1)]
    da = 0.016 / a
    ang = [0.0, da * 0.12, da * 0.4, da] + [t for t in ang if da * 1.3 < t < math.pi - da * 1.3] \
        + [math.pi - da, math.pi - da * 0.4, math.pi - da * 0.12, math.pi]
    ray = [0.55, 0.78, 0.94, 1.0]
    rays = [rb * x for x in ray + [1.0] * (len(ang) - 8) + ray[::-1]]
    out.append((tube([P((a * math.cos(t), y0 + b * math.sin(t), zd)) for t in ang], rays, c), CUIR_NOIR, "solid"))

    # tube arrière : U renversé à angles largement cintrés, traverse à peine bombée vers l'arrière
    xr = 0.156 * k
    yr = math.sqrt(D * D - xr * xr)
    zt = 0.652 + dz
    U = ligne_cintree([((-xr, yr, 0.006), 0, 0), ((-xr, yr, zt), 0.075, 0.56),
                       ((xr, yr, zt), 0.075, 0.56), ((xr, yr, 0.006), 0, 0)], lin)
    U = [(x, y + 0.022 * max(0.0, 1 - (x / xr) ** 2), z) for x, y, z in U]
    out.append((tube([P(q) for q in U], r, c), CHROME, "solid"))

    # cerceau et assise bombée, posée dedans
    out.append((anneau(cx, cy, zc, Rc, r, c, max(16, int(2 * math.pi * Rc * lin * 0.7))), CHROME, "solid"))
    R = Rc - 0.002
    pr = [(0, zc - 0.010), (R * 0.93, zc - 0.010), (R * 0.985, zc + 0.002), (R, zc + 0.012), (R * 0.975, zc + 0.0195)]
    n = 3 if det == "silhouette" else 9
    for i in range(1, n):
        t = i / float(n)
        rr = R * 0.975 * (1 - t)
        pr.append((rr, zc + 0.0195 + 0.0135 * (1 - (rr / (R * 0.975)) ** 2.4)))
    pr.append((0, hs))
    out.append((tour(cx, cy, pr, f["tour"]), CUIR_NOIR, "solid"))

    # embouts
    if det != "silhouette":
        for x, y in ((xa, ya), (-xa, ya), (xr, yr), (-xr, yr)):
            out.append((tube([P((x, y, 0)), P((x, y, 0.009))], r + 0.0008, c), CAOUTCHOUC, "solid"))
    return out


# ----------------------------------------------------------------------------
# Fauteuil à boudins
# ----------------------------------------------------------------------------
def fauteuil_boudins(dims, reglages):
    """Boudins cintrés côte à côte : pied avant, assise en pente, dossier renversé, arche, pied
    arrière. Une seule section festonnée, balayée le long de la ligne de profil."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    nbb = int(rg_.get("boudins") or 4)
    r = 0.0775                               # rayon d'un boudin
    pas = 0.1517                             # entraxe : les boudins se pénètrent à peine
    ky, kz = dims["B"] / 1.07, dims["ZZYZX"] / 0.755

    # ligne de profil (y, z), relevée sur la vue de côté
    ligne = ligne_cintree([((0.0775, 0.0), 0, 0), ((0.086, 0.372), 0.195, 0.66), ((0.514, 0.232), 0.180, 0.66),
                           ((0.915, 1.0186), 0.460, 0.286), ((0.9925, 0.0), 0, 0)], f["lin"] * 0.5)
    ligne = [(y * ky, z * kz) for y, z in ligne]

    # bouts : la section se resserre sur 2 cm (tissu replié sous le pied)
    def stations():
        n = len(ligne)
        p0, p1, q0, q1 = ligne[0], ligne[1], ligne[-1], ligne[-2]
        if det == "silhouette":
            return [(p, 0.0) for p in ligne]
        l0, l1 = _dist(p0, p1), _dist(q0, q1)
        e = [(0.0, 0.012), (0.004, 0.005), (0.012, 0.0)]
        deb = [(tuple(a + (b - a) * d / l0 for a, b in zip(p0, p1)), s) for d, s in e]
        fin = [(tuple(a + (b - a) * d / l1 for a, b in zip(q0, q1)), s) for d, s in e]
        return deb + [(ligne[i], 0.0) for i in range(1, n - 1)] + fin[::-1]

    st = stations()
    nl = f["boudin"]                         # points par demi-boudin
    dem = math.asin(min(1.0, pas / 2.0 / r))  # demi-ouverture entre deux plis

    def dessus(retrait):
        """Contour supérieur (x, n) de gauche à droite, festonné ; n est nul aux deux bouts."""
        rr = r - retrait
        out = []
        for i in range(nbb):
            x0 = r + i * pas
            g = -math.pi / 2 if i == 0 else -dem
            d = math.pi / 2 if i == nbb - 1 else dem
            for j in range(nl + 1):
                if i > 0 and j == 0:
                    continue                 # pli commun avec le boudin précédent
                t = g + (d - g) * j / float(nl)
                out.append((x0 + rr * math.sin(t), rr * math.cos(t)))
        out[0] = (out[0][0], 0.0)
        out[-1] = (out[-1][0], 0.0)
        return out

    m = rg.Mesh()
    contours = []
    for i, (p, s) in enumerate(st):
        a = st[max(0, i - 1)][0]
        b = st[min(len(st) - 1, i + 1)][0]
        l = _dist(a, b)
        ty, tz = (b[0] - a[0]) / l, (b[1] - a[1]) / l
        if i < 3 or i >= len(st) - 3:        # pieds coupés à l'horizontale
            ty, tz = 0.0, (1.0 if tz > 0 else -1.0)
        ny, nz = -tz, ty                     # vers le dessus de l'assise
        h = dessus(s)
        sec = h + [(x, -n) for x, n in reversed(h[1:-1])]
        contours.append(len(h))
        for x, n in sec:
            m.Vertices.Add(x, p[0] + ny * n, p[1] + nz * n)
    nh = contours[0]
    ns = 2 * nh - 2
    for i in range(len(st) - 1):
        for j in range(ns):
            j2 = (j + 1) % ns
            m.Faces.AddFace(i * ns + j, i * ns + j2, (i + 1) * ns + j2, (i + 1) * ns + j)
    for i, sens in ((0, 1), (len(st) - 1, -1)):   # fonds : dessus relié au dessous
        o = i * ns
        for j in range(nh - 1):
            q = [o + j, o + j + 1, o + (ns - j - 1) % ns, o + (ns - j) % ns]
            if j == 0:
                q = [q[0], q[1], q[2]]
            elif j == nh - 2:
                q = [q[0], q[1], q[3]]
            if sens < 0:
                q = q[::-1]
            m.Faces.AddFace(*q)
    m = _fini(m, souder=False)
    if det != "silhouette":
        m.Unweld(math.radians(50), True)     # plis nets entre les boudins
    return [(m, LAINE, "solid")]


# ----------------------------------------------------------------------------
# Lampe à abat-jour plissé
# ----------------------------------------------------------------------------
def lampe_plissee(dims, reglages):
    """Boule vernissée et abat-jour conique plissé en accordéon, avec son cordon de fronce."""
    det, f = _finesse(reglages)
    k = dims["A"] / 0.30
    H = dims["ZZYZX"]
    kz = H / 0.303
    cx = cy = dims["A"] / 2.0
    out = []

    # boule, aplatie dessous
    rs, zb = 0.0755 * k, 0.0725 * kz
    n = {"silhouette": 8, "intermediaire": 18, "complet": 36}[det]
    t0 = math.asin(min(0.999, zb / rs))
    pr = [(0, 0.0)]
    for i in range(n + 1):
        t = -t0 + (math.pi / 2 + t0) * i / float(n)
        pr.append((max(0.0, rs * math.cos(t)), zb + rs * math.sin(t)))
    pr[-1] = (0, zb + rs)
    out.append((tour(cx, cy, pr, f["tour"], 60), BOULE, "solid"))

    # abat-jour : plis en dents de scie, deux peaux et leurs bords
    z0, z1 = 0.132 * kz, H
    R0, R1 = 0.1465 * k, 0.0830 * k          # rayons moyens en bas et en haut
    a0, a1 = 0.0035 * k, 0.0030 * k          # demi-profondeurs des plis
    ep = 0.0012
    plis = 24 if det == "silhouette" else 58

    def rang(z, dr):
        t = (z - z0) / (z1 - z0)
        R, am = R0 + (R1 - R0) * t, a0 + (a1 - a0) * t
        pts = []
        for j in range(2 * plis):
            # plis un peu irréguliers (pas et profondeur), surtout en bas ; toujours les mêmes
            irr = 1.0 - 0.6 * t
            pro = 1 + irr * (0.28 * math.sin(2.399 * j) + 0.18 * math.sin(0.61 * j + 1))
            rr = R + (am if j % 2 == 0 else -am) * pro + dr
            w = math.pi / plis * (j + irr * (0.26 * math.sin(1.713 * j + 0.5) + 0.14 * math.sin(16 * math.pi * j / (2 * plis))))
            pts.append(rg.Point3d(cx + rr * math.cos(w), cy + rr * math.sin(w), z))
        return pts
    niv = [0.0, 1.0] if det != "complet" else [0.0, 0.25, 0.5, 0.75, 1.0]
    zs = [z0 + (z1 - z0) * t for t in niv]
    m = grille_fermee([rang(z, 0.0) for z in zs] + [rang(z, -ep) for z in reversed(zs)])
    m.Unweld(math.radians(20), True)
    out.append((m, PLISSE, "solid"))

    if det != "silhouette":
        # cordon : un anneau au rayon moyen ; les plis le cachent une fois sur deux
        zc = H - 0.019 * kz
        t = (zc - z0) / (z1 - z0)
        out.append((anneau(cx, cy, zc, R0 + (R1 - R0) * t + 0.0008, 0.0011, 6, 2 * plis), CORDON, "solid"))
        # douille, ampoule et les trois bras qui portent l'abat-jour
        zt = zb + rs
        out.append((tube([rg.Point3d(cx, cy, zt - 0.004), rg.Point3d(cx, cy, zt + 0.035)], 0.014, f["cotes"]), METAL, "solid"))
        ra = 0.0225
        za = zt + 0.035 + ra * 0.92
        na = n // 2
        pa = [(0, za - ra)] + [(ra * math.cos(-math.pi / 2 + math.pi * i / na), za + ra * math.sin(-math.pi / 2 + math.pi * i / na))
                               for i in range(1, na)] + [(0, za + ra)]
        out.append((tour(cx, cy, pa, f["tour"] // 2), OPALE, "solid"))
        zp = zt + 0.030
        rp = R0 + (R1 - R0) * (zp - z0) / (z1 - z0) - a0 - ep
        for i in range(3):
            w = 2 * math.pi * i / 3 + 0.4
            out.append((tube([rg.Point3d(cx + q * math.cos(w), cy + q * math.sin(w), zp) for q in (0.010, rp + 0.001)],
                             0.0014, 6), METAL, "solid"))
    return out


# ----------------------------------------------------------------------------
# Table basse à pied côtelé
# ----------------------------------------------------------------------------
def table_cannelee(dims, reglages):
    """Plateau rond creusé en plat, chant très arrondi ; pied en bulbe à douze côtes vives."""
    det, f = _finesse(reglages)
    A, H = dims["A"], dims["ZZYZX"]
    k = A / 0.80
    cx = cy = A / 2.0
    R = A / 2.0
    e = 0.074                                # épaisseur au bord
    out = []

    # plateau : anneau au chant rond, puis fond plat en creux, à bord net
    n = {"silhouette": 3, "intermediaire": 7, "complet": 14}[det]
    pr = [(0, H - e), (R - 0.0443, H - e), (R - 0.044, H - e)]
    for i in range(1, n + 1):                # chant bas
        t = math.pi / 2 * i / n
        pr.append((R - 0.044 + 0.044 * math.sin(t), H - 0.034 - (e - 0.034) * math.cos(t)))
    for i in range(1, n + 1):                # chant haut
        t = math.pi / 2 * i / n
        pr.append((R - 0.030 + 0.030 * math.cos(t), H - 0.034 + 0.034 * math.sin(t)))
    for i in range(1, n + 1):                # pente vers le creux
        t = i / float(n)
        pr.append((R - 0.030 - 0.026 * t, H - 0.018 * t ** 1.5))
    fin = len(pr) - 1
    pr += [(R - 0.0563, H - 0.018), (0, H - 0.018)]
    pas = {"silhouette": 24, "intermediaire": 60, "complet": 120}[det]
    m = fil(tour(cx, cy, pr, pas), 0)
    fil_rond(m, cx, cy, pr[1:-1], pas, R, 1, fin, segments=6)
    m.Unweld(math.radians(25), True)
    out.append((m, CHENE_CLAIR, "solid"))

    # pied en bulbe : douze pans plats qui se relèvent en congé vers une côte à arête vive
    ht = H - e + 0.002
    cotes = 12
    sect = 2 * math.pi / cotes
    if det == "silhouette":
        loc = [0.0]
    elif det == "intermediaire":
        loc = [-6.0, -2.5, -0.5, 0.5, 2.5, 6.0, 15.0]
    else:
        loc = [-10.0, -6.0, -4.0, -2.5, -1.4, -0.5, 0.5, 1.4, 2.5, 4.0, 6.0, 10.0, 15.0]
    # rayon à l'arête des côtes, relevé sur la photo : hauteur relative, rayon
    releve = [(0.0, 0.1165), (0.09, 0.122), (0.28, 0.1265), (0.465, 0.1245), (0.65, 0.115), (0.82, 0.098), (0.94, 0.079), (1.0, 0.067)]

    def rayon(z):
        t = min(1.0, max(0.0, z / ht))
        i = max(q for q in range(len(releve) - 1) if releve[q][0] <= t)
        pt = [releve[max(0, min(len(releve) - 1, q))] for q in (i - 1, i, i + 1, i + 2)]
        d = pt[2][0] - pt[1][0]
        m1 = (pt[2][1] - pt[0][1]) / (pt[2][0] - pt[0][0]) * d
        m2 = (pt[3][1] - pt[1][1]) / (pt[3][0] - pt[1][0]) * d
        w = (t - pt[1][0]) / d
        return k * ((2 * w ** 3 - 3 * w * w + 1) * pt[1][1] + (w ** 3 - 2 * w * w + w) * m1
                    + (3 * w * w - 2 * w ** 3) * pt[2][1] + (w ** 3 - w * w) * m2)

    def saillie(z):
        t = z / ht
        return 0.0200 * k * min(1.0, 0.75 + t / 0.06) * (1 - 0.35 * t)
    nz = {"silhouette": 5, "intermediaire": 14, "complet": 36}[det]
    zs = [0.0, 0.004, 0.010] + [0.022 + (ht - 0.022) * i / float(nz) for i in range(nz + 1)]
    if det == "silhouette":
        zs = [ht * i / float(nz) for i in range(nz + 1)]
    an = []
    for z in zs:
        sa = saillie(z)
        ro = rayon(z) - (sa if det != "silhouette" else 0.0)
        if z < 0.010 and det != "silhouette":
            ro -= 0.0025 * (1 - z / 0.010)
        ligne = []
        for i in range(cotes):
            for d in loc:
                w = math.radians(d)
                u = sect / 2 - abs(w)
                rr = ro * math.cos(sect / 2) / math.cos(u)
                rr -= 0.0050 * k * (1 - (u / (sect / 2)) ** 2)      # pans creusés
                if det != "silhouette":
                    rr += sa * max(0.0, (6.0 - abs(d)) / 5.5) ** 2
                t = i * sect + w
                ligne.append(rg.Point3d(cx + rr * math.cos(t), cy + rr * math.sin(t), z))
        an.append(ligne)
    m = grille_fermee(an, rg.Point3d(cx, cy, 0), rg.Point3d(cx, cy, ht))
    m.Unweld(math.radians(50), True)
    m.TextureCoordinates.Clear()             # fil vertical, développé autour du pied, en miroir devant et derrière
    for i in range(m.Vertices.Count):
        p = m.Vertices[i]
        m.TextureCoordinates.Add(0.12 * k * abs(math.atan2(p.Y - cy, p.X - cx)), p.Z)
    out.append((m, CHENE_CLAIR, "solid"))
    return out


# ----------------------------------------------------------------------------
# Matériaux de rendu
# ----------------------------------------------------------------------------
IMAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures_mobilier")


_COPIES = {}


def image_locale(nom):
    """Copie de l'image sur le poste, à côté des objets téléchargés : les fichiers Rhino la retrouvent
    sans accès au dossier du module. À défaut, l'image du module.

    Le nom porte l'empreinte du contenu : une image redessinée ne remplace pas celle des anciens fichiers."""
    if nom in _COPIES and os.path.exists(_COPIES[nom]):
        return _COPIES[nom]
    source = os.path.join(IMAGES, nom)
    try:
        import hashlib
        import gdl_sync
        with io.open(source, "rb") as f:
            contenu = f.read()
        d = os.path.join(gdl_sync.dossier(), "textures")
        if not os.path.isdir(d):
            os.makedirs(d)
        base, ext = os.path.splitext(nom)
        copie = os.path.join(d, "%s_%s%s" % (base, hashlib.md5(contenu).hexdigest()[:8], ext))
        if not os.path.exists(copie) or os.path.getsize(copie) != len(contenu):
            with io.open(copie, "wb") as f:
                f.write(contenu)
        _COPIES[nom] = copie
        return copie
    except Exception:
        return source


def materiau(doc, rgb):
    """Indice du matériau physique de cette couleur dans le document (créé au besoin), ou -1."""
    fiche = MATERIAUX.get(tuple(int(q) for q in rgb))
    if fiche is None:
        return -1
    import Rhino
    nom, metal, rugosite, opacite, lumiere = fiche
    nom = u"Curiosity - " + (nom if isinstance(nom, type(u"")) else nom.decode("utf-8"))
    # Rhino recopie ensuite le matériau pour chaque morceau du bloc ; le panneau Matériaux n'en montre qu'un par nom
    for m in doc.Materials:
        if not m.IsDeleted and m.Name == nom:
            return m.Index
    m = Rhino.DocObjects.Material()
    m.Name = nom
    c = [q / 255.0 for q in rgb]
    m.DiffuseColor = _couleur(rgb)
    m.ToPhysicallyBased()
    p = m.PhysicallyBased
    p.BaseColor = Rhino.Display.Color4f(c[0], c[1], c[2], 1.0)
    p.Metallic = metal
    p.Roughness = rugosite
    p.Opacity = opacite
    if lumiere:
        p.Emission = Rhino.Display.Color4f(c[0] * lumiere, c[1] * lumiere, c[2] * lumiere, 1.0)
    image = TEXTURES.get(tuple(int(q) for q in rgb))
    if image:
        try:
            t = Rhino.DocObjects.Texture()
            t.FileName = image_locale(image)
            m.SetTexture(t, Rhino.DocObjects.TextureType.PBR_BaseColor)
            # Pour un fichier transmis : l'image entre dans la table du document. Rhino la ressort alors
            # dans un dossier propre à chaque ouverture ; sans cela, le bois est noir dès la deuxième.
            doc.Bitmaps.AddBitmap(t.FileName, True)
        except Exception as ex:              # sans image, il reste la couleur unie
            print("texture de bois indisponible : %s" % ex)
    return doc.Materials.Add(m)


def _couleur(rgb):
    from System.Drawing import Color
    return Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))


def habiller(doc, attributs, rgb):
    """Pose couleur d'objet et matériau de rendu sur des attributs d'objet."""
    import Rhino
    attributs.ObjectColor = _couleur(rgb)
    attributs.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
    i = materiau(doc, rgb)
    if i >= 0:
        attributs.MaterialIndex = i
        attributs.MaterialSource = Rhino.DocObjects.ObjectMaterialSource.MaterialFromObject
    return attributs


# ----------------------------------------------------------------------------
# Outils : pièces de bois, bandes, coussins
# ----------------------------------------------------------------------------
def _rect(x0, x1, y0, y1, rc, n):
    """Contour d'un rectangle à coins ronds, sens direct : [(x, y, nx, ny)] ; n = 0 : coins vifs."""
    out = []
    for cx, cy, a0 in ((x1 - rc, y1 - rc, 0.0), (x0 + rc, y1 - rc, 90.0), (x0 + rc, y0 + rc, 180.0), (x1 - rc, y0 + rc, 270.0)):
        for i in range(n + 1):
            a = math.radians(a0 + (90.0 * i / n if n else 45.0))
            c, s = math.cos(a), math.sin(a)
            if n:
                out.append((cx + rc * c, cy + rc * s, c, s))
            else:
                out.append((cx + rc * (1 if c > 0 else -1), cy + rc * (1 if s > 0 else -1), c, s))
    return out


def bloc(x0, x1, y0, y1, z0, z1, r, n, rc=None, pose=None, nz=1):
    """Bloc à arêtes arrondies de rayon r (n pas par arrondi, 0 : arêtes vives) ; rc : rayon des
    coins en plan ; pose(x, y, z) -> point : mise en place ou déformation, avec nz tranches."""
    rc = max(rc or r, r)
    niv = [(r * (1 - math.sin(math.pi / 2 * i / n)), z0 + r * (1 - math.cos(math.pi / 2 * i / n)),
            math.pi / 2 * i / n) for i in range(n + 1)] if n else [(0.0, z0, math.pi / 2)]
    mil = [(0.0, z0 + (z1 - z0) * i / float(nz), math.pi / 2) for i in range(1, nz)]
    niv = niv + mil + [(d, z0 + z1 - z, math.pi - a) for d, z, a in reversed(niv)]
    an, nor = [], []
    for d, z, a in niv:
        ligne = []
        for x, y, u, v in _rect(x0 + d, x1 - d, y0 + d, y1 - d, max(rc - d, 0.0003) if n else 0.0, n):
            ligne.append(rg.Point3d(x, y, z))
            nor.append((u * math.sin(a), v * math.sin(a), -math.cos(a)))
        an.append(ligne)
    b, h = rg.Point3d((x0 + x1) / 2.0, (y0 + y1) / 2.0, z0), rg.Point3d((x0 + x1) / 2.0, (y0 + y1) / 2.0, z1)
    if pose is not None:
        an = [[pose(p.X, p.Y, p.Z) for p in l] for l in an]
        b, h = pose(b.X, b.Y, b.Z), pose(h.X, h.Y, h.Z)
    m = grille_fermee(an, b, h)
    if n and pose is None:                   # normales exactes : faces planes, arêtes douces
        for i, q in enumerate(nor + [(0, 0, -1), (0, 0, 1)]):
            m.Normals.SetNormal(i, q[0], q[1], q[2])
    elif not n:
        m.Unweld(math.radians(20), True)
    return m


def bande(devant, derriere, z0, z1):
    """Prisme fermé entre deux lignes (x, y) de même longueur, parcourues dans le même sens."""
    n = len(devant)
    m = rg.Mesh()
    for z in (z0, z1):
        for x, y in list(devant) + list(derriere):
            m.Vertices.Add(x, y, z)
    k = 2 * n
    for i in range(n - 1):
        a, b, c, d = i, i + 1, n + i + 1, n + i
        m.Faces.AddFace(d, c, b, a)
        m.Faces.AddFace(k + a, k + b, k + c, k + d)
        m.Faces.AddFace(a, b, k + b, k + a)
        m.Faces.AddFace(c, d, k + d, k + c)
    for a, b in ((n, 0), (n - 1, 2 * n - 1)):
        m.Faces.AddFace(a, b, k + b, k + a)
    m = _fini(m, souder=False)
    m.Unweld(math.radians(20), True)
    return m


def couronne(cx, cy, profil, pas, arete=35):
    """Révolution d'un profil fermé [(r, z)] qui ne touche pas l'axe."""
    m = grille_fermee([[rg.Point3d(cx + r * math.cos(2 * math.pi * j / pas), cy + r * math.sin(2 * math.pi * j / pas), z)
                        for j in range(pas)] for r, z in profil])
    if arete:
        m.Unweld(math.radians(arete), True)
    return m


def coussin(L, P, H, n, pose, coin=0.02):
    """Coussin mou centré à l'origine (L en x, P en y, H d'épaisseur au milieu) : deux faces gonflées
    qui se rejoignent sur la couture, coins un peu rentrés ; pose(x, y, z) -> point."""
    m = rg.Mesh()
    w = n + 1
    ind = {}
    for s in (1, -1):
        for j in range(w):
            for i in range(w):
                if s < 0 and (i in (0, n) or j in (0, n)):
                    ind[s, i, j] = ind[1, i, j]          # couture partagée
                    continue
                # points resserrés vers les bords, où la courbure est forte
                u, v = [math.sin(math.pi / 2 * (2.0 * q / n - 1)) for q in (i, j)]
                k = coin * (abs(u) * abs(v)) ** 6
                g = max(0.0, (1 - abs(u) ** 7) * (1 - abs(v) ** 5)) ** 0.42
                ind[s, i, j] = m.Vertices.Add(pose(L / 2.0 * u * (1 - k), P / 2.0 * v * (1 - k * L / P), s * H / 2.0 * g))
    for j in range(n):
        for i in range(n):
            for s in (1, -1):
                q = [ind[s, i, j], ind[s, i + 1, j], ind[s, i + 1, j + 1], ind[s, i, j + 1]]
                m.Faces.AddFace(*(q if s > 0 else q[::-1]))
    return _fini(m, souder=False)


NIVEAU = {"silhouette": 0, "intermediaire": 2, "complet": 4}      # pas par arrondi d'arête


# ----------------------------------------------------------------------------
# Canapé à cadre de bois
# ----------------------------------------------------------------------------
def canape_cadre(dims, reglages):
    """Cadre de bois mince à quatre pieds, montants évasés chevillés devant des joues garnies,
    coussins libres d'assise et de dossier."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    n = NIVEAU[det]
    places = int(rg_.get("places") or 3)
    A, B = largeur_cadre(places), dims["B"]
    ej = 0.098                               # épaisseur des joues
    out = []
    ar = 0.004 if n else 0.0
    # pieds et montants : le montant avant s'évase de 4 à 7 cm au-dessus de la traverse
    xc = 0.046
    for s in (0, 1):
        for y0, y1 in ((0.020, 0.062), (B - 0.045, B - 0.002)):
            def montant(x, y, z, s=s):
                k = 1.0 + 0.85 * max(0.0, (z - 0.31) / 0.35)
                q = xc + (x - xc) * k
                if z > 0.31 and y > (y0 + y1) / 2.0 and y0 < 0.1:
                    y = y0 + (y - y0) * 0.75
                return rg.Point3d(A - q if s else q, y, z)
            out.append((fil(bloc(xc - 0.020, xc + 0.020, y0, y1, 0.0, 0.660, ar, n, pose=montant, nz=17), "z", 1.0, 0.2 * s + y0), CHENE_CLAIR, "solid"))
        # cheville apparente en tête du montant
        if det != "silhouette":
            x = A - xc if s else xc
            out.append((tube([rg.Point3d(x, 0.0185, 0.628), rg.Point3d(x, 0.035, 0.628)], 0.0125, f["cotes"]), CERISIER, "solid"))
    # traverses
    for y0, y1 in ((0.024, 0.052), (B - 0.040, B - 0.012)):
        out.append((fil(bloc(xc, A - xc, y0, y1, 0.234, 0.308, ar, n), 0), CHENE_CLAIR, "solid"))
    for x in (xc - 0.013, A - xc - 0.013):
        out.append((fil(bloc(x, x + 0.026, 0.04, B - 0.03, 0.234, 0.308, ar, n), 90), CHENE_CLAIR, "solid"))

    # garniture : joues, dossier fixe, plateau
    rj = 0.018 if n else 0.0
    for x in (0.0, A - ej):
        out.append((bloc(x, x + ej, 0.034, B - 0.030, 0.310, 0.680, rj, n), TISSU_GRIS, "solid"))
    out.append((bloc(ej - 0.02, A - ej + 0.02, B - 0.092, B - 0.008, 0.310, 0.680, rj, n), TISSU_GRIS, "solid"))
    out.append((bloc(xc + 0.02, A - xc - 0.02, 0.054, B - 0.06, 0.262, 0.312, ar, n), TISSU_GRIS, "solid"))

    # coussins
    nc = {"silhouette": 3, "intermediaire": 10, "complet": 22}[det]
    Lc = (A - 2 * ej) / places
    t = math.radians(14)
    for i in range(places):
        x = ej + (i + 0.5) * Lc
        # l'assise passe devant les montants sur les côtés
        d0 = 0.030 if i == 0 else 0.0
        d1 = 0.030 if i == places - 1 else 0.0
        xa, la = x + (d1 - d0) / 2.0, Lc + 0.004
        out.append((coussin(la, 0.66, 0.130, nc, lambda u, v, w, xa=xa: rg.Point3d(xa + u, 0.330 + v, 0.366 + w - 0.006 * (v / 0.33) ** 2)),
                    TISSU_GRIS, "solid"))
        lb = Lc - 0.004

        def dossier(u, v, w, x=x):
            # v : hauteur le long du coussin, w : épaisseur (l'avant gonfle, le haut s'affine)
            w = w * (1.06 - 0.26 * (v / 0.2 + 1) / 2.0)
            v = v - 0.010 * (u / (lb / 2.0)) ** 2 * (1 if v > 0 else 0)
            return rg.Point3d(x + u, B - 0.185 + v * math.sin(t) - w * math.cos(t), 0.580 + v * math.cos(t) + w * math.sin(t))
        out.append((coussin(lb, 0.385, 0.185, nc, dossier, 0.03), TISSU_GRIS, "solid"))
    return out


def largeur_cadre(places):
    return 0.195 + int(places) * 0.585


# ----------------------------------------------------------------------------
# Tabouret haut
# ----------------------------------------------------------------------------
def tabouret_haut(dims, reglages):
    """Assise ronde posée sur un croisillon ; quatre pieds méplats presque droits, à l'extérieur de
    l'assise, traversés par un cercle d'acier qui sert de repose-pieds."""
    det, f = _finesse(reglages)
    n = NIVEAU[det]
    A, H = dims["A"], dims["ZZYZX"]
    cx = cy = A / 2.0
    out = []
    ra, ea = 0.162, 0.034
    # assise : arête haute adoucie
    q = max(2, n)
    pr = [(0, H - ea), (ra - 0.004, H - ea), (ra, H - ea + 0.004)]
    pr += [(ra - 0.007 + 0.007 * math.cos(math.pi / 2 * i / q), H - 0.007 + 0.007 * math.sin(math.pi / 2 * i / q)) for i in range(q + 1)]
    pr.append((0, H))
    out.append((fil(tour(cx, cy, pr, f["tour"], 50), 0), CERISIER, "solid"))

    # pieds : l'axe passe de 21,3 cm au sol à 18,6 cm en tête
    zt = H - 0.022
    r0, r1 = 0.2125, 0.186
    angle0 = math.pi / 4

    def axe(z):
        return r0 + (r1 - r0) * z / zt
    for i in range(4):
        w = angle0 + i * math.pi / 2
        c, s = math.cos(w), math.sin(w)

        def pied(x, y, z, c=c, s=s):
            r = axe(z) + x
            return rg.Point3d(cx + r * c - y * s, cy + r * s + y * c, z)
        out.append((fil(bloc(-0.0155, 0.0155, -0.0185, 0.0185, 0.0, zt, 0.0025 if n else 0.0, n, rc=0.010, pose=pied), "z", 1.0, 0.13 * i), CERISIER, "solid"))
        # bras du croisillon, dessous en arc
        if i < 2:
            demi = axe(H - 0.06)

            def bras(x, y, z, c=c, s=s):
                if z < H - ea - 0.022:
                    z += 0.012 * max(0.0, 1 - (x / (demi * 0.85)) ** 2) * (H - ea - 0.022 - z) / 0.030
                return rg.Point3d(cx + x * c - y * s, cy + x * s + y * c, z)
            nx = 1 if det == "silhouette" else 14
            # le bras est monté en tranches le long de x pour suivre l'arc
            out.append((fil(_poutre(-demi, demi, 0.013, H - ea - 0.052, H - ea + 0.0005, nx, bras), 45 + 90 * i), CERISIER, "solid"))
    zr = 0.268 * H / 0.76
    out.append((anneau(cx, cy, zr, axe(zr) - 0.009, 0.0048, max(6, f["cotes"] // 2), f["tour"]), ACIER_NOIR, "solid"))
    return out


def _poutre(x0, x1, demi, z0, z1, nx, pose):
    """Poutre à section rectangulaire légèrement chanfreinée, en nx tranches le long de x."""
    c = 0.002
    sec = [(-demi + c, z0), (demi - c, z0), (demi, z0 + c), (demi, z1), (-demi, z1), (-demi, z0 + c)]
    an = [[pose(x0 + (x1 - x0) * i / float(nx), y, z) for y, z in sec] for i in range(nx + 1)]
    zm = (z0 + z1) / 2.0
    m = grille_fermee(an, pose(x0, 0, zm), pose(x1, 0, zm))
    m.Unweld(math.radians(30), True)
    return m


# ----------------------------------------------------------------------------
# Suspension en feutre
# ----------------------------------------------------------------------------
def suspension_feutre(dims, reglages):
    """Disque de feutre froncé en cône : les plis partent de la pointe, chaque génératrice garde la
    même longueur, donc le bord ondule aussi en hauteur, comme une vraie étoffe."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    A = dims["A"]
    k = A / 0.95
    cable = float(rg_.get("cable") or 0.60)
    H = 0.58 * k
    cx = cy = A / 2.0
    G = 0.698 * k                            # longueur des génératrices
    plis = 17
    par = {"silhouette": 4, "intermediaire": 8, "complet": 16}[det]
    nt = plis * par
    ns = {"silhouette": 3, "intermediaire": 8, "complet": 16}[det]
    ep = 0.003

    def rayon_rel(w):                        # rayon au bord / G ; plis irréguliers mais reproductibles
        u = w + 0.050 * math.sin(3 * w + 0.7) + 0.035 * math.sin(5 * w + 2.1)
        amp = 0.036 * (1 + 0.22 * math.sin(4 * w + 1.3) + 0.12 * math.sin(7 * w))
        o = math.cos(plis * u)
        return (0.432 + amp * (o + 0.10 * math.cos(2 * plis * u)) * 0.88) * k / G

    def rang(s, retrait):
        pts = []
        pli = min(1.0, s / 0.30) ** 0.8      # la pointe est lisse
        for j in range(nt):
            w = 2 * math.pi * j / nt
            sa = 0.432 * k / G * (1 - pli) + rayon_rel(w) * pli
            sa = min(0.98, sa)
            r = s * G * sa
            z = H + 0.004 - s * G * math.sqrt(1 - sa * sa)
            # pointe arrondie, et peau intérieure un peu dessous
            z -= 0.020 * k * max(0.0, 1 - s / 0.07) ** 2 + retrait * sa
            r = max(0.0005, r - retrait * math.sqrt(1 - sa * sa))
            pts.append(rg.Point3d(cx + r * math.cos(w), cy + r * math.sin(w), z))
        return pts
    ss = [0.02, 0.045] + [0.075 + 0.925 * (i / float(ns)) for i in range(ns + 1)]
    ss = [0.012] + ss
    ext = [rang(s, 0.0) for s in ss]
    inte = [rang(s, ep) for s in ss]
    m = grille_fermee(ext + inte[::-1])
    m.Unweld(math.radians(60), True)
    out = [(m, FEUTRE, "solid")]
    zp = H - 0.016 * k
    # bouchon de la pointe, câble
    out.append((tube([rg.Point3d(cx, cy, zp - 0.020), rg.Point3d(cx, cy, zp + 0.012)], 0.0085, f["cotes"]), METAL, "solid"))
    out.append((tube([rg.Point3d(cx, cy, zp), rg.Point3d(cx, cy, H + cable)], 0.0016, 6), CORDON, "solid"))
    if det != "silhouette":
        zd = zp - 0.13
        out.append((tube([rg.Point3d(cx, cy, zd), rg.Point3d(cx, cy, zp - 0.015)], 0.017, f["cotes"]), METAL, "solid"))
        ra, nn = 0.045, max(6, f["cotes"] // 2)
        za = zd - 0.036
        pa = [(0, za - ra)] + [(ra * math.sin(math.pi * i / nn), za - ra * math.cos(math.pi * i / nn)) for i in range(1, nn)] + [(0, za + ra)]
        out.append((tour(cx, cy, pa, f["tour"] // 2), OPALE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Lampadaire à globe
# ----------------------------------------------------------------------------
def lampadaire_globe(dims, reglages):
    """Socle cylindrique de pierre, tige mince de laiton, globe de verre opale aplati."""
    det, f = _finesse(reglages)
    A, H = dims["A"], dims["ZZYZX"]
    cx = cy = A / 2.0
    out = []
    n = {"silhouette": 1, "intermediaire": 3, "complet": 5}[det]

    def cylindre(r, z0, z1, c):
        pr = [(0, z0)] + [(r - c + c * math.sin(math.pi / 2 * i / n), z0 + c - c * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
        pr += [(r - c + c * math.cos(math.pi / 2 * i / n), z1 - c + c * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
        m = tour(cx, cy, pr + [(0, z1)], f["tour"], 50)
        return m
    zs = 0.315
    out.append((cylindre(0.100, 0.0, zs, 0.006), TRAVERTIN, "solid"))
    hg = 0.286                               # hauteur du globe
    zg = H - hg / 2.0
    out.append((cylindre(0.017, zs - 0.001, zs + 0.006, 0.002), LAITON, "solid"))
    out.append((tube([rg.Point3d(cx, cy, zs), rg.Point3d(cx, cy, H - hg)], 0.0078, f["cotes"]), LAITON, "solid"))
    out.append((cylindre(0.054, H - hg - 0.007, H - hg + 0.008, 0.002), LAITON, "solid"))
    # globe : superellipse
    ng = {"silhouette": 8, "intermediaire": 20, "complet": 40}[det]
    R, e = A / 2.0, 2.0 / 2.55
    pr = [(0, zg - hg / 2.0)]
    for i in range(1, ng):
        t = -math.pi / 2 + math.pi * i / ng
        s = math.sin(t)
        pr.append((R * math.cos(t) ** e, zg + hg / 2.0 * (1 if s > 0 else -1) * abs(s) ** e))
    pr.append((0, zg + hg / 2.0))
    out.append((tour(cx, cy, pr, f["tour"]), OPALE, "solid"))
    if det != "silhouette":                  # bouton du variateur
        z = zs - 0.075
        y = cy - 0.100
        out.append((tube([rg.Point3d(cx, y + 0.012, z), rg.Point3d(cx, y - 0.008, z), rg.Point3d(cx, y - 0.010, z)],
                         [0.018, 0.018, 0.0165], f["cotes"] + 8), LAITON, "solid"))
    return out


# ----------------------------------------------------------------------------
# Table à plateau sur piètement croisé
# ----------------------------------------------------------------------------
def table_plateau(dims, reglages):
    """Plateau rond à rebord de bois, posé sur deux fers cintrés qui se croisent au centre et
    touchent le sol par quatre boucles."""
    det, f = _finesse(reglages)
    A, H = dims["A"], dims["ZZYZX"]
    cx = cy = A / 2.0
    R = A / 2.0 - 0.004
    out = []
    pas = int(f["tour"] * (1.2 if det == "complet" else 1))
    # rebord : 16 mm de large, 34 mm de haut, dessus arrondi
    n = max(2, NIVEAU[det])
    he, le = 0.034, 0.016
    pr = [(R - le, H - he + 0.002), (R - le + 0.002, H - he), (R - 0.004, H - he), (R - 0.001, H - he + 0.003), (R, H - 0.010)]
    pr += [(R - le / 2.0 + le / 2.0 * math.cos(math.pi * i / (2 * n)), H - 0.007 + 0.007 * math.sin(math.pi * i / (2 * n))) for i in range(2 * n + 1)]
    m = fil_rond(fil(couronne(cx, cy, pr, pas, None), 0), cx, cy, pr, pas, R)
    m.Unweld(math.radians(35), True)
    out.append((m, CHENE_CLAIR, "solid"))
    zp = H - 0.014                           # dessus du fond
    out.append((tour(cx, cy, [(0, zp - 0.010), (R - le + 0.001, zp - 0.010), (R - le + 0.001, zp), (0, zp)], pas, 30), STRATIFIE, "solid"))
    # prise de noyer dans le rebord
    if det != "silhouette":
        nb = 8 if det == "intermediaire" else 16
        demi = 0.040 / R
        a0 = math.radians(22)
        ext = [(cx + (R + 0.0012) * math.cos(a0 + demi * (2.0 * i / nb - 1)), cy + (R + 0.0012) * math.sin(a0 + demi * (2.0 * i / nb - 1))) for i in range(nb + 1)]
        inte = [(cx + (R - le - 0.0012) * math.cos(a0 + demi * (2.0 * i / nb - 1)), cy + (R - le - 0.0012) * math.sin(a0 + demi * (2.0 * i / nb - 1))) for i in range(nb + 1)]
        out.append((fil(bande(ext, inte, H - 0.024, H + 0.0012), 112), NOYER_FONCE, "solid"))

    # fers : montée, boucle au sol, diagonale relevée ; le second passe au-dessus du premier
    r = 0.0055
    rl = R + 0.003                           # le fer est à demi noyé dans le chant
    zt = H - 0.012
    for i, dz in ((0, 0.0), (1, 2 * r - 0.0005)):
        w = math.pi / 4 + i * math.pi / 2
        zd = 0.016 + r
        demi = [((rl, zt), 0, 0), ((rl, r - 0.004), 0.030, 0.62), ((rl - 0.055, r - 0.004), 0.019, 0.62), ((rl - 0.090, zd), 0.019, 0.6)]
        prof = ligne_cintree(demi + [((-a, z), d, h) for (a, z), d, h in reversed(demi)], f["lin"] * 1.6)
        # le croisement : les diagonales du second fer montent un peu plus
        pts = [rg.Point3d(cx + s * math.cos(w), cy + s * math.sin(w), z + dz * max(0.0, 1.06 - math.hypot(s, 0.02) / (rl - 0.09))) for s, z in prof]
        bas = min(p.Z for p in pts) - r
        pts = [rg.Point3d(p.X, p.Y, p.Z - bas * max(0.0, 1 - p.Z / 0.08)) for p in pts]
        out.append((tube(pts, r, max(6, f["cotes"] * 3 // 4)), INOX, "solid"))
    return out


# ----------------------------------------------------------------------------
# Enfilade à portes à lamelles
# ----------------------------------------------------------------------------
def enfilade_lamelles(dims, reglages):
    """Caisson de bois à portes coulissantes en lamelles verticales, prises rectangulaires au
    milieu, quatre pieds tournés et fuselés."""
    det, f = _finesse(reglages)
    n = NIVEAU[det]
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    zb = 0.28
    ep, mo = 0.026, 0.072                    # épaisseur du caisson, largeur des montants
    ar = 0.0025 if n else 0.0
    out = []
    out.append((fil(bloc(0, A, 0, B, H - ep, H, ar, n), 0), NOYER_FIL, "solid"))
    out.append((fil(bloc(0, A, 0, B, zb, zb + ep, ar, n), 0, 1.0, 0.31, 0.4), NOYER_FIL, "solid"))
    for x in (0.0, A - mo):
        out.append((fil(bloc(x, x + mo, 0.0015, B, zb + ep - 0.001, H - ep + 0.001, ar, n), 0, 1.0, 0.17), NOYER_FIL, "solid"))
    out.append((fil(bloc(mo - 0.001, A - mo + 0.001, B - 0.012, B - 0.002, zb + ep - 0.001, H - ep + 0.001, 0.0, 0), 0), NOYER_FIL, "solid"))

    # portes : lamelles d'environ 16 mm, à peine bombées (au complet) ; l'image porte leurs joints,
    # car des rainures creusées, plus fines qu'un point à l'écran, donnaient un moiré
    yf, ye = 0.010, 0.018
    images = max(1, int(round((A / 2.0 - mo) / FEUILLES)))
    nl = 29 * images
    for k in (0, 1):
        x0 = mo if k == 0 else A / 2.0 + 0.001
        x1 = A / 2.0 - 0.001 if k == 0 else A - mo
        p = (x1 - x0) / nl
        if det == "complet":
            dev = [(x0 + i * p / 4.0, yf + (0.0005 if i % 4 == 0 else 0.000125 if i % 2 else 0.0))
                   for i in range(4 * nl + 1)]
        else:
            dev = [(x0, yf), (x1, yf)]
        m = bande(dev, [(x, yf + ye) for x, _y in dev], zb + ep + 0.001, H - ep - 0.001)
        out.append((fil(m, "z", (x1 - x0) / images, x0, 0.02), NOYER_RAMAGES, "solid"))
        # prise : platine claire et fente sombre
        if det != "silhouette":
            xm = A / 2.0 + (-1 if k == 0 else 1) * 0.031
            zm = zb + (H - zb) * 0.52
            out.append((bloc(xm - 0.022, xm + 0.022, yf - 0.003, yf + 0.004, zm - 0.029, zm + 0.029, 0.0012, n), INOX, "solid"))
            out.append((bloc(xm - 0.0045, xm + 0.0045, yf - 0.0036, yf + 0.002, zm - 0.018, zm + 0.018, 0.0012, n), ACIER_NOIR, "solid"))

    # pieds
    dx = 0.305 * A / 2.0
    for x in (dx, A - dx):
        for y in (0.085, B - 0.085):
            out.append((tube([rg.Point3d(x, y, 0.0), rg.Point3d(x, y, 0.003), rg.Point3d(x, y, 0.12), rg.Point3d(x, y, zb + 0.004)],
                             [0.0180, 0.0195, 0.0260, 0.0325], f["cotes"] + 4), NOYER_FONCE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Catalogue des pièces
# ----------------------------------------------------------------------------
PIECES = {
    "chaise_tube": {"nom": "Chaise en tube à dossier boudin", "objet": chaise_tube, "famille": "Chaises",
                    "taille": (0.568, 0.55, 0.803), "reglages": {"hauteur_assise": 0.488}},
    "fauteuil_boudins": {"nom": "Fauteuil bas à boudins", "objet": fauteuil_boudins, "famille": "Fauteuils",
                         "taille": (0.61, 1.07, 0.755), "reglages": {"boudins": 4}},
    "lampe_plissee": {"nom": "Lampe à abat-jour plissé", "objet": lampe_plissee, "famille": "Luminaires",
                      "taille": (0.30, 0.30, 0.303), "reglages": {}},
    "table_cannelee": {"nom": "Table basse à pied côtelé", "objet": table_cannelee, "famille": "Tables basses",
                       "taille": (0.80, 0.80, 0.45), "reglages": {}},
    "canape_cadre": {"nom": "Canapé à cadre de bois", "objet": canape_cadre, "famille": "Canapés",
                     "taille": (largeur_cadre(3), 0.77, 0.76), "reglages": {"places": 3}},
    "tabouret_haut": {"nom": "Tabouret haut à cercle", "objet": tabouret_haut, "famille": "Tabourets",
                      "taille": (0.47, 0.47, 0.76), "reglages": {}},
    "suspension_feutre": {"nom": "Suspension en feutre plissé", "objet": suspension_feutre, "famille": "Luminaires",
                          "taille": (0.95, 0.95, 1.18), "reglages": {"cable": 0.60}},
    "lampadaire_globe": {"nom": "Lampadaire à globe", "objet": lampadaire_globe, "famille": "Luminaires",
                         "taille": (0.39, 0.39, 1.50), "reglages": {}},
    "table_plateau": {"nom": "Table à plateau", "objet": table_plateau, "famille": "Tables basses",
                      "taille": (0.65, 0.65, 0.38), "reglages": {}},
    "enfilade_lamelles": {"nom": "Enfilade à lamelles", "objet": enfilade_lamelles, "famille": "Rangements",
                          "taille": (2.00, 0.49, 0.81), "reglages": {}},
}


def encombrement(dims, reglages):
    """Boîte réelle (le canapé prend la largeur de ses places)."""
    places = (reglages or {}).get("places")
    return (largeur_cadre(places) if places else dims["A"], dims["B"], dims["ZZYZX"])


def _disposable(cle, detail="intermediaire"):
    p = PIECES[cle]
    reg = dict(p["reglages"])
    reg["detail"] = detail
    return {"nom": p["nom"], "objet": p["objet"], "tailles": [p["taille"]], "reglages": reg,
            "libelle": "%s (%s)" % (p["nom"], p["famille"].lower()), "famille": p["famille"],
            "encombrement": encombrement}


DISPOSABLES = [_disposable(c) for c in (
    "chaise_tube", "fauteuil_boudins", "lampe_plissee", "table_cannelee", "canape_cadre", "tabouret_haut",
    "suspension_feutre", "lampadaire_globe", "table_plateau", "enfilade_lamelles")]


def construire(cle, values=None):
    """[(maillage, rgb, kind)] de la pièce à ses réglages (valeurs de la fiche ou par défaut)."""
    p = PIECES[cle]
    v = dict(p["reglages"])
    v.update(values or {})
    A0, B0, Z0 = p["taille"]
    A, B, Z = float(v.get("A") or A0), B0, float(v.get("ZZYZX") or Z0)
    if cle == "fauteuil_boudins":
        A = 0.155 + 0.1517 * (int(v["boudins"]) - 1)
    elif cle == "lampe_plissee":
        B, Z = A, Z0 * A / A0
    elif cle in ("table_cannelee", "table_plateau"):
        B = A
    elif cle == "suspension_feutre":
        B, Z = A, 0.58 * A / 0.95 + float(v.get("cable") or 0.60)
    elif cle == "canape_cadre":
        A = largeur_cadre(v.get("places") or 3)
    elif cle == "chaise_tube":
        Z = Z0 + float(v["hauteur_assise"]) - 0.488
    return p["objet"]({"A": A, "B": B, "ZZYZX": Z}, v)


def spec(cle):
    """Fiche pour le sélecteur : un ou deux réglages visibles et le niveau de détail."""
    if cle not in PIECES:
        return None
    from gdl_core import P
    p = PIECES[cle]
    if cle == "chaise_tube":
        gen = [P("hauteur_assise", "Hauteur d'assise", "length", 0.488, 0.42, 0.80)]
    elif cle == "fauteuil_boudins":
        gen = [P("boudins", "Boudins", "choice", "4", options=[(str(i), "%d boudins" % i) for i in (3, 4, 5, 8, 12)])]
    elif cle == "lampe_plissee":
        gen = [P("A", "Diamètre", "length", 0.30, 0.20, 0.60)]
    elif cle == "canape_cadre":
        gen = [P("places", "Places", "choice", "3", options=[(str(i), "%d places" % i) for i in (2, 3, 4)])]
    elif cle == "tabouret_haut":
        gen = [P("ZZYZX", "Hauteur", "length", 0.76, 0.45, 0.85)]
    elif cle == "suspension_feutre":
        gen = [P("A", "Diamètre", "length", 0.95, 0.45, 1.40), P("cable", "Longueur de câble", "length", 0.60, 0.10, 4.00)]
    elif cle == "lampadaire_globe":
        gen = [P("ZZYZX", "Hauteur", "length", 1.50, 1.00, 1.90)]
    elif cle == "table_plateau":
        gen = [P("A", "Diamètre", "length", 0.65, 0.45, 1.00), P("ZZYZX", "Hauteur", "length", 0.38, 0.30, 0.60)]
    elif cle == "enfilade_lamelles":
        gen = [P("A", "Longueur", "length", 2.00, 1.20, 2.80)]
    else:
        gen = [P("A", "Diamètre", "length", 0.80, 0.45, 1.20), P("ZZYZX", "Hauteur", "length", 0.45, 0.30, 0.75)]
    gen.append(P("detail", "Niveau de détail", "choice", "complet", options=list(DETAILS)))
    return {
        "id": PREFIX + cle, "name": p["nom"], "dialog_title": "Options : %s" % p["nom"].lower(),
        "general": gen, "tabs": [], "constrain": None, "version": VERSION,
        "build": lambda values: construire(cle, values), "habiller": habiller,
        "apercu": lambda values: gdl_mobilier.apercu(lambda v: construire(cle, v), values),
        "meta": {"source": "Modelé d'après photo", "licence": "Essai interne, ne pas diffuser"},
    }


# ----------------------------------------------------------------------------
# Sélecteur : les pièces de ce module et celles de gdl_mobilier, dans une catégorie à part
# ----------------------------------------------------------------------------
CATEGORIE = "Mobilier (essai)"
VIGNETTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vignettes_mobilier")


def familles():
    """{catégorie: {nom: [(variante, choix, dossier de la vignette, niveau, provenance)]}}"""
    return {CATEGORIE: dict((p["nom"], [("", prefixe + cle, os.path.join(VIGNETTES, cle), "Essentiel", CATEGORIE)])
                            for prefixe, pieces in ((gdl_mobilier.PREFIX, gdl_mobilier.PIECES), (PREFIX, PIECES))
                            for cle, p in pieces.items())}


def spec_du_choix(nom):
    """Fiche d'un choix du sélecteur ou d'un objet posé (GDL_ID), None si ce n'est pas une de ces pièces."""
    for prefixe, f in ((gdl_mobilier.PREFIX, gdl_mobilier.spec), (PREFIX, spec)):
        if nom.startswith(prefixe):
            return f(nom[len(prefixe):])
    return None
