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

Couleurs, matériaux et images : gdl_matieres. fil() pose les coordonnées des bois débités.

La correspondance avec les photos est tenue à part, hors du dépôt.

Mêmes conventions que gdl_mobilier (dont ce module reprend les outils) : mètres, X largeur,
Y profondeur avec l'avant en y = 0, Z hauteur, maillages fermés, trois niveaux de détail.
Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
import os
import gdl_mobilier
import gdl_quads
from gdl_mobilier import tube, anneau, _fini, DETAILS
from gdl_matieres import (CHROME, CUIR_NOIR, CAOUTCHOUC, LAINE, PLISSE, CORDON, BOULE,
                          METAL, OPALE, CHENE_CLAIR, CERISIER, NOYER_FONCE, TISSU_GRIS, INOX,
                          ACIER_NOIR, STRATIFIE, FEUTRE, LAITON, TRAVERTIN, NOYER_FIL, NOYER_RAMAGES,
                          VELOURS, VELOURS_FRONCE, LAQUE_GRISE, POIGNEE, PIED_FONCE, COQUE, LIN, LINGE, CUIR_ANTHRACITE, CHENE_BRUT, TOILE_ECRUE, TISSU, PAILLE,
                          TISSU_ANTHRACITE, VELOURS_TAUPE, LAQUE_CREME, LAQUE_ORANGE, CUIR, TECK, TOILE_SABLE, habiller, plaquer_tout)

ID = "MOBILIER2"
PREFIX = ID + ":"
VERSION = "mobp25"

FEUILLES = 0.464                             # largeur de l'image du noyer ramageux : 2 feuilles, 29 lamelles

# Budget : 8 000 faces au plus par pièce au niveau complet.
# côtés des tubes, points par mètre, pas des révolutions, points par boudin
FINESSE = {
    "silhouette": {"cotes": 6, "lin": 18, "tour": 16, "boudin": 6},
    "intermediaire": {"cotes": 12, "lin": 60, "tour": 40, "boudin": 12},
    "complet": {"cotes": 14, "lin": 84, "tour": 60, "boudin": 10},
}


def _finesse(reglages):
    d = (reglages or {}).get("detail") or "intermediaire"
    if d not in FINESSE:
        d = "intermediaire"
    return d, FINESSE[d]


# ----------------------------------------------------------------------------
# Outils
# ----------------------------------------------------------------------------
def _au_milieu(p, anneau):
    """Ce pôle est-il dans le plan de ses quatre points ? (sinon il bombe la face : on le garde)"""
    a, b, c, d = anneau
    n = rg.Vector3d.CrossProduct(c - a, d - b)
    return n.Unitize() and max(abs((q - a) * n) for q in (b, p)) < 1e-5


def _eventail(p, C):
    """L'éventail autour de p se réunit-il tout entier en quadrilatères ? Vrai pour un disque, faux pour un contour allongé."""
    n = len(C)
    a, b, c = C[0], C[n // 3], C[2 * n // 3]
    k = gdl_quads._normale(a, b, c)
    return n % 2 == 0 and k is not None and any(
        all(gdl_quads._convexe([p, C[i], C[(i + 1) % n], C[(i + 2) % n]], k) for i in range(d, n, 2)) for d in (0, 1))


def _bouchon(p, anneau):
    """Faces [(i, j, k, l)] d'un bouchon plat cousu d'un bord à l'autre, ou None s'il faut garder le pôle p : bouchon bombé,
    contour rond (l'éventail y est déjà bon) ou creux. Les bandes les plus courtes, en travers de la pièce, sont préférées."""
    n = len(anneau)
    if n < 6 or n % 2:
        return None
    C, o = [(q.X, q.Y, q.Z) for q in anneau], (p.X, p.Y, p.Z)
    k = gdl_quads._normale(C[0], C[n // 3], C[2 * n // 3])
    if k is None or max(abs(sum((q[i] - o[i]) * k[i] for i in range(3))) for q in C) > 1e-5 or _eventail(o, C):
        return None

    def bandes(s):
        return [((s + i) % n, (s + i + 1) % n, (s - 2 - i) % n, (s - 1 - i) % n) for i in range(n // 2 - 1)]
    essais = sorted((sum(math.sqrt(sum((x - y) ** 2 for x, y in zip(C[f[1]], C[f[2]]))) for f in bandes(s)), s) for s in range(n // 2))
    for _l, s in essais:
        F = bandes(s)
        if all(gdl_quads._convexe([C[i] for i in f], k) for f in F):
            return F
    return None


def grille_fermee(anneaux, bas=None, haut=None):
    """Maillage fermé d'une pile d'anneaux de même nombre de points ; bas et haut : points des
    deux pôles, laissés de côté quand le bouchon plat se coud en quadrilatères (_bouchon). Sans pôles, le dernier anneau se raccorde au premier (corps creux)."""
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
    if bas is not None and n == 4 and _au_milieu(bas, anneaux[0]) and _au_milieu(haut, anneaux[-1]):
        m.Faces.AddFace(3, 2, 1, 0)          # quatre coins : une seule face, sans point au milieu
        m.Faces.AddFace(4 * k - 4, 4 * k - 3, 4 * k - 2, 4 * k - 1)
    elif bas is not None:
        for p, a, d, sens in ((bas, anneaux[0], 0, -1), (haut, anneaux[-1], (k - 1) * n, 1)):
            F = _bouchon(p, a)
            if F is None:
                p = m.Vertices.Add(p)
                F = [(p, j, (j + 1) % n) for j in range(n)]
                for f in F:
                    m.Faces.AddFace(*(f[0], d + f[1], d + f[2]) if sens > 0 else (f[0], d + f[2], d + f[1]))
            else:
                for f in F:
                    m.Faces.AddFace(*[d + i for i in f[::sens]])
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
    n = {"silhouette": 8, "intermediaire": 18, "complet": 26}[det]
    t0 = math.asin(0.0725 / 0.0755)
    pr = [(0, 0.0)]
    for i in range(n + 1):
        t = -t0 + (math.pi / 2 + t0) * i / float(n)
        pr.append((max(0.0, rs * math.cos(t)), zb + rs * kz / k * math.sin(t)))
    pr[-1] = (0, zb + rs * kz / k)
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
        zt = zb + rs * kz / k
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
    n = {"silhouette": 3, "intermediaire": 7, "complet": 9}[det]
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
    pas = {"silhouette": 24, "intermediaire": 60, "complet": 84}[det]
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
    nz = {"silhouette": 5, "intermediaire": 14, "complet": 26}[det]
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
        for i, q in enumerate((nor + [(0, 0, -1), (0, 0, 1)])[:m.Vertices.Count]):
            m.Normals.SetNormal(i, q[0], q[1], q[2])
    elif not n:
        m.Unweld(math.radians(20), True)
    return m


def bande(devant, derriere, z0, z1, pose=None):
    """Prisme fermé entre deux lignes (x, y) de même longueur, parcourues dans le même sens."""
    n = len(devant)
    m = rg.Mesh()
    for z in (z0, z1):
        for x, y in list(devant) + list(derriere):
            m.Vertices.Add(pose(x, y, z) if pose else rg.Point3d(x, y, z))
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


def cadrer(m, n):
    """Coordonnées de texture d'un coussin(…, n, …) : l'image entière d'une couture à l'autre."""
    c = [0.5 + 0.497 * math.sin(math.pi / 2 * (2.0 * q / n - 1)) for q in range(n + 1)]
    m.TextureCoordinates.Clear()
    for s in (1, -1):                        # même ordre que les points du coussin
        for j in range(n + 1):
            for i in range(n + 1):
                if s > 0 or not (i in (0, n) or j in (0, n)):
                    m.TextureCoordinates.Add(c[i], c[j])
    return m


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
    nc = {"silhouette": 3, "intermediaire": 10, "complet": 17}[det]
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
    if (reglages or {}).get("dossier") == "oui":
        # deux tiges vissées derrière les pieds arrière, un bandeau de bois cintré
        xt, yt, r = 0.120, cy + 0.158, 0.0065
        for s in (-1, 1):
            l = ligne_cintree([((cx + s * 0.146, cy + 0.152, H - 0.130), 0, 0), ((cx + s * 0.142, yt, H - 0.010), 0.05, 0.6),
                               ((cx + s * xt, yt + 0.042, H + DOSSIER_BAR - 0.012), 0, 0)], f["lin"])
            out.append((tube([rg.Point3d(*p) for p in l], r, f["cotes"]), ACIER_NOIR, "solid"))
        nd = {"silhouette": 6, "intermediaire": 14, "complet": 28}[det]
        pente = (yt + 0.042 - yt) / (DOSSIER_BAR - 0.002)

        def bandeau(x, y):
            z = H + DOSSIER_BAR - 0.048 + 0.048 * y
            X = 0.178 * x
            return rg.Point3d(cx + X, yt + pente * (z - H + 0.010) - r - 0.0065 - 1.5 * (X * X - xt * xt), z)
        out.append((fil(plaque(bandeau, nd, 0.013, 7.0), 0, 1.0, 0.4), CERISIER, "solid"))
    return out


DOSSIER_BAR = 0.230                          # le dossier dépasse l'assise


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
    par = {"silhouette": 4, "intermediaire": 8, "complet": 12}[det]
    nt = plis * par
    ns = {"silhouette": 3, "intermediaire": 8, "complet": 13}[det]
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
def _globe(cx, cy, zg, R, hg, det, f):
    """Globe aplati : superellipse de révolution."""
    ng = {"silhouette": 8, "intermediaire": 20, "complet": 40}[det]
    e = 2.0 / 2.55
    pr = [(0, zg - hg / 2.0)]
    for i in range(1, ng):
        t = -math.pi / 2 + math.pi * i / ng
        s = math.sin(t)
        pr.append((R * math.cos(t) ** e, zg + hg / 2.0 * (1 if s > 0 else -1) * abs(s) ** e))
    pr.append((0, zg + hg / 2.0))
    return tour(cx, cy, pr, f["tour"])


def lampadaire_globe(dims, reglages):
    """Socle cylindrique de pierre, tige mince de laiton, globe de verre opale aplati."""
    det, f = _finesse(reglages)
    A, H = dims["A"], dims["ZZYZX"]
    cx = cy = A / 2.0
    arc = (reglages or {}).get("forme") == "arc"
    if arc:                                  # le socle à gauche, le globe au bout de l'arc
        cx, cy, Rg = 0.150, dims["B"] / 2.0, dims["B"] / 2.0
    out = []
    n = {"silhouette": 1, "intermediaire": 3, "complet": 5}[det]

    def cylindre(r, z0, z1, c):
        pr = [(0, z0)] + [(r - c + c * math.sin(math.pi / 2 * i / n), z0 + c - c * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
        pr += [(r - c + c * math.cos(math.pi / 2 * i / n), z1 - c + c * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
        m = tour(cx, cy, pr + [(0, z1)], f["tour"], 50)
        return m
    zs = 0.315
    if arc:                                  # socle plus large et plus bas, pour le contrepoids
        zs = 0.200
        out.append((cylindre(0.150, 0.0, zs, 0.006), TRAVERTIN, "solid"))
        out.append((cylindre(0.017, zs - 0.001, zs + 0.006, 0.002), LAITON, "solid"))
        xg = dims["A"] - Rg
        hg = 0.286 * Rg / 0.195
        zh = H - 0.260 * H / 1.90            # dessus du globe
        zd = 0.50 * H                        # départ de l'arc
        nb = max(8, int(1.1 * f["lin"] * 0.5))
        r = 0.0085
        k = 0.5523
        l = _droite((cx, cy, zs), (cx, cy, zd), max(2, nb // 3))
        xs = cx + 0.60 * (xg - cx)           # sommet de l'arc
        l += _cubique((cx, cy, zd), (cx, cy, zd + k * (H - r - zd)), (xs - k * (xs - cx), cy, H - r), (xs, cy, H - r), nb)
        l += _cubique((xs, cy, H - r), (xs + k * (xg - xs), cy, H - r), (xg, cy, zh + (H - zh) * 0.55), (xg, cy, zh), nb // 2) + [(xg, cy, zh)]
        out.append((tube([rg.Point3d(*p) for p in l], r, f["cotes"]), LAITON, "solid"))
        cx = xg
        out.append((cylindre(0.045, zh - 0.008, zh + 0.010, 0.002), LAITON, "solid"))
        out.append((_globe(cx, cy, zh - hg / 2.0, Rg, hg, det, f), OPALE, "solid"))
        return out
    out.append((cylindre(0.100, 0.0, zs, 0.006), TRAVERTIN, "solid"))
    hg = 0.286                               # hauteur du globe
    zg = H - hg / 2.0
    out.append((cylindre(0.017, zs - 0.001, zs + 0.006, 0.002), LAITON, "solid"))
    out.append((tube([rg.Point3d(cx, cy, zs), rg.Point3d(cx, cy, H - hg)], 0.0078, f["cotes"]), LAITON, "solid"))
    out.append((cylindre(0.054, H - hg - 0.007, H - hg + 0.008, 0.002), LAITON, "solid"))
    out.append((_globe(cx, cy, zg, A / 2.0, hg, det, f), OPALE, "solid"))
    if det != "silhouette":                  # bouton du variateur
        z = zs - 0.075
        y = cy - 0.100
        out.append((tube([rg.Point3d(cx, y + 0.012, z), rg.Point3d(cx, y - 0.008, z), rg.Point3d(cx, y - 0.010, z)],
                         [0.018, 0.018, 0.0165], f["cotes"] + 8), LAITON, "solid"))
    return out


# ----------------------------------------------------------------------------
# Table à plateau sur piètement croisé
# ----------------------------------------------------------------------------
def _table_plateau_droite(dims, det, f):
    """La table à plateau, carrée ou rectangulaire à coins ronds : mêmes rebord, fond et fers."""
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    cx, cy = A / 2.0, B / 2.0
    rc = 0.11
    nc = {"silhouette": 3, "intermediaire": 8, "complet": 16}[det]
    q = 0.004                                # retrait : les fers dépassent un peu du chant
    ligne = _rect(q, A - q, q, B - q, rc, nc)
    n = max(2, NIVEAU[det])
    he, le = 0.034, 0.016
    pr = [(le, H - he + 0.002), (le - 0.002, H - he), (0.004, H - he), (0.001, H - he + 0.003), (0.0, H - 0.010)]
    pr += [(le / 2.0 - le / 2.0 * math.cos(math.pi * i / (2 * n)), H - 0.007 + 0.007 * math.sin(math.pi * i / (2 * n))) for i in range(2 * n + 1)]
    m = grille_fermee([[rg.Point3d(x - u * d, y - v * d, z) for x, y, u, v in ligne] for d, z in pr])
    m.TextureCoordinates.Clear()             # le fil suit le rebord, en miroir
    lg = [0.0]
    for a, b in zip(ligne, ligne[1:]):
        lg.append(lg[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    tout = lg[-1] + math.hypot(ligne[0][0] - ligne[-1][0], ligne[0][1] - ligne[-1][1])
    dv = 0.0
    for i, (d, z) in enumerate(pr):
        dv += math.hypot(d - pr[i - 1][0], z - pr[i - 1][1]) if i else 0.0
        for l in lg:
            m.TextureCoordinates.Add(dv, min(l, tout - l))
    m.Unweld(math.radians(35), True)
    out = [(m, CHENE_CLAIR, "solid")]
    zp = H - 0.014
    fond = [(x - u * (le - 0.001), y - v * (le - 0.001)) for x, y, u, v in ligne]
    m = grille_fermee([[rg.Point3d(x, y, z) for x, y in fond] for z in (zp - 0.010, zp)], rg.Point3d(cx, cy, zp - 0.010), rg.Point3d(cx, cy, zp))
    m.Unweld(math.radians(30), True)
    out.append((m, STRATIFIE, "solid"))
    if det != "silhouette":                  # prise de noyer au milieu du petit côté droit
        x = A - q
        out.append((fil(bloc(x - le - 0.0012, x + 0.0012, cy - 0.040, cy + 0.040, H - 0.024, H + 0.0012, 0.001, n), 90), NOYER_FONCE, "solid"))
    # fers, d'un coin arrondi au coin opposé
    r = 0.0055
    k = rc * (1 - math.sqrt(0.5))
    dx, dy = cx - q - k, cy - q - k          # milieu de l'arrondi du coin
    L = math.hypot(dx, dy) + 0.003
    zt = H - 0.012
    for i, dz in ((0, 0.0), (1, 2 * r - 0.0005)):
        c, s = dx / math.hypot(dx, dy), dy / math.hypot(dx, dy) * (1 if i == 0 else -1)
        zd = 0.016 + r
        demi = [((L, zt), 0, 0), ((L, r - 0.004), 0.030, 0.62), ((L - 0.055, r - 0.004), 0.019, 0.62), ((L - 0.090, zd), 0.019, 0.6)]
        prof = ligne_cintree(demi + [((-a, z), d, h) for (a, z), d, h in reversed(demi)], f["lin"] * 1.6)
        pts = [rg.Point3d(cx + t * c, cy + t * s, z + dz * max(0.0, 1.06 - math.hypot(t, 0.02) / (L - 0.09))) for t, z in prof]
        bas = min(p.Z for p in pts) - r
        pts = [rg.Point3d(p.X, p.Y, p.Z - bas * max(0.0, 1 - p.Z / 0.08)) for p in pts]
        out.append((tube(pts, r, max(6, f["cotes"] * 3 // 4)), INOX, "solid"))
    return out


def table_plateau(dims, reglages):
    """Plateau rond à rebord de bois, posé sur deux fers cintrés qui se croisent au centre et
    touchent le sol par quatre boucles."""
    det, f = _finesse(reglages)
    A, H = dims["A"], dims["ZZYZX"]
    if (reglages or {}).get("forme") in ("carree", "rectangulaire"):
        return _table_plateau_droite(dims, det, f)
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
    np_ = max(2, int((reglages or {}).get("portes") or 2))
    lp = (A - 2 * mo) / np_
    images = max(1, int(round(lp / FEUILLES)))
    nl = 29 * images
    for k in range(np_):
        x0 = mo + k * lp + (0.001 if k else 0.0)
        x1 = mo + (k + 1) * lp - (0.001 if k < np_ - 1 else 0.0)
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
            xm = mo + (k + 1) * lp - 0.031 if k % 2 == 0 and k < np_ - 1 else mo + k * lp + 0.031      # prises par deux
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
# Outils : contreplaqué galbé, garnitures balayées
# ----------------------------------------------------------------------------
def plaque(pose, n, ep, contour=2.0):
    """Plaque mince d'épaisseur ep, bord fermé à arête nette. Son plan est une superellipse d'exposant
    contour (2 : ellipse, plus grand : plus carré ; ou (côté y > 0, côté y < 0)) ; pose(x, y), de -1 à 1, donne le point du milieu."""
    def plan(i, j):
        s, t = 2.0 * i / n - 1, 2.0 * j / n - 1
        x, y = s * math.sqrt(1 - t * t / 2.0), t * math.sqrt(1 - s * s / 2.0)      # carré -> disque
        d = math.hypot(x, y)
        if d < 1e-9:
            return 0.0, 0.0
        e = (contour[0] if y > 0 else contour[1]) if isinstance(contour, tuple) else contour
        k = 1.0 / (abs(x / d) ** e + abs(y / d) ** e) ** (1.0 / e)
        return x * k, y * k

    def normale(x, y):
        e = 1e-3
        a = pose(x + e, y) - pose(x - e, y)
        return _unitaire(rg.Vector3d.CrossProduct(a, pose(x, y + e) - pose(x, y - e)))
    m = rg.Mesh()
    w = n + 1
    dessus, dessous = [], []
    for j in range(w):
        for i in range(w):
            x, y = plan(i, j)
            p, q = pose(x, y), normale(x, y)
            dessus.append(p + q * (ep / 2.0))
            dessous.append(p - q * (ep / 2.0))
    for p in dessus + dessous:
        m.Vertices.Add(p)
    o = w * w
    for j in range(n):
        for i in range(n):
            q = [j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i]
            m.Faces.AddFace(*q)
            m.Faces.AddFace(*[o + k for k in q[::-1]])
    # chant : sommets à lui, l'arête reste vive
    tour_ = [i for i in range(w)] + [j * w + n for j in range(1, w)] + [n * w + i for i in range(n - 1, -1, -1)] + [j * w for j in range(n - 1, 0, -1)]
    c = m.Vertices.Count
    for k in tour_:
        m.Vertices.Add(dessous[k])
        m.Vertices.Add(dessus[k])
    nt = len(tour_)
    for k in range(nt):
        a, b = c + 2 * k, c + 2 * ((k + 1) % nt)
        m.Faces.AddFace(a, b, b + 1, a + 1)
    return _fini(m, souder=False)


def _unitaire(v):
    v = rg.Vector3d(v)
    v.Unitize()
    return v


def balayage(chemin, demi, z0, z1, r, n, pose=None):
    """Garniture d'épaisseur 2 x demi, de z0 à z1, qui suit une ligne en plan ; arêtes et bouts arrondis
    de rayon r (n pas par arrondi) ; pose(x, y, z) -> point : déformation."""
    zc, h = (z0 + z1) / 2.0, (z1 - z0) / 2.0
    sec = [(x, y) for x, y, _u, _v in _rect(-demi, demi, -h, h, max(r, 0.0005), n)]
    ns = len(chemin)
    st = []
    for i, (x, y) in enumerate(chemin):
        a, b = chemin[max(0, i - 1)], chemin[min(ns - 1, i + 1)]
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        st.append((x, y, (b[0] - a[0]) / l, (b[1] - a[1]) / l, 0.0))
    if n:                                    # bouts : la section rentre en quart de rond
        def bout(s, sens):
            out = []
            for i in range(n):
                t = math.pi / 2 * i / n
                av = r * math.cos(t)
                out.append((s[0] + sens * s[2] * av, s[1] + sens * s[3] * av, s[2], s[3], r * (1 - math.sin(t))))
            return out
        st = bout(st[0], -1) + st + bout(st[-1], 1)[::-1]
    an = []
    for x, y, tx, ty, d in st:
        ku, kz = (demi - d) / demi, (h - d) / h
        an.append([rg.Point3d(x - ty * u * ku, y + tx * u * ku, zc + v * kz) for u, v in sec])
    pose = pose or (lambda x, y, z: rg.Point3d(x, y, z))
    m = grille_fermee([[pose(p.X, p.Y, p.Z) for p in l] for l in an], pose(st[0][0], st[0][1], zc), pose(st[-1][0], st[-1][1], zc))
    if not n:
        m.Unweld(math.radians(30), True)
    return m


def _pts(l):
    return [rg.Point3d(*p) for p in l]


def _accoudoirs(reglages):
    return (reglages or {}).get("accoudoirs") == "oui"


# ----------------------------------------------------------------------------
# Chaise empilable
# ----------------------------------------------------------------------------
def chaise_empilable(dims, reglages):
    """Deux étriers de tube noir, assise et dossier en contreplaqué galbé, dossier porté par deux
    tiges. Les étriers s'évasent vers le bas : les chaises s'empilent."""
    det, f = _finesse(reglages)
    c, lin = f["cotes"], f["lin"]
    cx, B, dz = dims["A"] / 2.0, dims["B"], dims["ZZYZX"] - 0.76
    r = 0.008
    zt = 0.436 + dz                          # axe des traverses, sous l'assise
    out = []

    def acier(l, ray=r, cotes=c):
        out.append((tube(_pts(l), ray, cotes), ACIER_NOIR, "solid"))
    for bas, haut, y0, y1 in ((0.196, 0.186, 0.030, 0.085), (0.212, 0.200, B - 0.012, 0.365)):
        acier(ligne_cintree([((cx - bas, y0, 0.004), 0, 0), ((cx - haut, y1, zt), 0.045, 0.6),
                             ((cx + haut, y1, zt), 0.045, 0.6), ((cx + bas, y0, 0.004), 0, 0)], lin))
        if det != "silhouette":
            for s in (-1, 1):
                out.append((tube(_pts([(cx + s * bas, y0, 0.0), (cx + s * bas, y0 + (y1 - y0) * 0.03, 0.014)]), 0.0095, c), CAOUTCHOUC, "solid"))
    # tiges du dossier : sous l'assise, puis cintrées vers le haut
    xt, yt = 0.084, 0.400
    pente = 0.20
    zh = 0.728 + dz

    def fond(z):                             # axe des tiges
        return yt + pente * (z - zt)
    for s in (-1, 1):
        acier(ligne_cintree([((cx + s * xt, 0.075, zt), 0, 0), ((cx + s * xt, yt, zt), 0.045, 0.6),
                             ((cx + s * xt, fond(zh), zh), 0, 0)], lin))
    n = {"silhouette": 6, "intermediaire": 14, "complet": 28}[det]
    ep = 0.010

    def assise(x, y):
        # creusée au milieu, relevée derrière, nez qui plonge
        z = zt + r + ep / 2.0 + 0.010 * x * x
        z += 0.012 * max(0.0, y) ** 2 - 0.040 * max(0.0, -y - 0.30) ** 1.7 * (1 - 0.30 * x * x)
        large = 0.222 * (1.0 + 0.03 * y)
        return rg.Point3d(cx + large * x, 0.215 + 0.197 * y, z)
    out.append((fil(plaque(assise, n, ep, (4.0, 2.4)), 0), NOYER_FONCE, "solid"))

    def dossier(x, y):
        large = 0.232 * (0.975 + 0.025 * y)
        z = 0.676 + dz + 0.078 * y + 0.007 * (1 - x * x) * max(0.0, y)
        X = large * x
        return rg.Point3d(cx + X, fond(z) - r - ep / 2.0 - 1.05 * (X * X - xt * xt), z)
    out.append((fil(plaque(dossier, n, ep, (14.0, 2.7)), 0, 1.0, 0.3), NOYER_FONCE, "solid"))
    if det != "silhouette":                  # rivets
        for s in (-1, 1):
            for z in (0.650 + dz, 0.706 + dz):
                y = fond(z)
                out.append((tube(_pts([(cx + s * xt, y - r - ep - 0.0022, z), (cx + s * xt, y, z)]), 0.0050, c), ACIER_NOIR, "solid"))
    if _accoudoirs(reglages):
        za = 0.655 + dz
        for s in (-1, 1):
            acier(ligne_cintree([((cx + s * 0.110, 0.099, zt), 0, 0), ((cx + s * 0.262, 0.120, zt), 0.028, 0.6),
                                 ((cx + s * 0.262, 0.085, za), 0.045, 0.6), ((cx + s * 0.262, fond(za) + 0.012, za), 0.090, 0.6),
                                 ((cx + s * xt, fond(za) + 0.012, za), 0, 0)], lin))
            x = cx + s * 0.262
            out.append((fil(bloc(x - 0.019, x + 0.019, 0.135, 0.345, za + r - 0.002, za + r + 0.012, 0.003 if NIVEAU[det] else 0.0, NIVEAU[det], 0.016),
                            90), NOYER_FONCE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Chaise tapissée
# ----------------------------------------------------------------------------
def chaise_tapissee(dims, reglages):
    """Assise et dossier garnis en trois coussins cousus, passepoil sur les bords, pieds droits en tube."""
    det, f = _finesse(reglages)
    c, lin = f["cotes"], f["lin"]
    cx, dz, n = dims["A"] / 2.0, dims["ZZYZX"] - 0.82, NIVEAU[det]
    zs = 0.432 + dz                          # couture de l'assise
    la = 0.250                               # demi-largeur de l'assise
    ld = 0.232                               # demi-largeur du dossier
    ya, yb = 0.012, 0.485                    # nez et fond de l'assise
    t = math.radians(9.0)
    hd = 0.375                               # hauteur du dossier le long de sa pente
    pli = 0.150                              # couture entre reins et dos
    out = []
    nc = {"silhouette": 4, "intermediaire": 12, "complet": 18}[det]

    def nez(x, y):                           # l'assise descend un peu devant et se creuse au milieu
        q = max(0.0, 1.0 - y / 0.16)
        return zs - 0.016 * q * q + 0.004 * (x / la) ** 2

    def assise(u, v, w):
        y = (ya + yb) / 2.0 + v
        w = w if w > 0 else w * 0.42
        return rg.Point3d(cx + u, y, nez(u, y) + w)
    out.append((cadrer(coussin(2 * la, yb - ya, 0.152, nc, assise, 0.010), nc), VELOURS_FRONCE, "solid"))

    y0, z0 = yb - 0.030, zs + 0.012

    def dos(large0, large1, s0, s1, gonfle):
        def pose(u, v, w):
            q = (v - 0.0) / (s1 - s0) + 0.5            # 0 en bas, 1 en haut
            k = large0 + (large1 - large0) * min(1.0, q * 1.6)
            s = s0 + q * (s1 - s0)
            w = w * gonfle if w > 0 else w * 0.42
            creux = 0.016 * (u / 0.5) ** 2             # les bords viennent un peu vers l'avant
            return rg.Point3d(cx + 2 * u * k, y0 + s * math.sin(t) - (w + creux) * math.cos(t), z0 + s * math.cos(t) + w * math.sin(t))
        return coussin(1.0, s1 - s0, 0.122, nc, pose, 0.0)
    out.append((cadrer(dos(la, ld, 0.0, pli, 1.0), nc), VELOURS_FRONCE, "solid"))
    out.append((cadrer(dos(ld, ld, pli, hd, 0.92), nc), VELOURS_FRONCE, "solid"))

    # passepoil : tour de l'assise, tour du dossier
    if det != "silhouette":
        rp = 0.0042
        nb = 8 if det == "intermediaire" else 24
        bord = []
        cotes_ = [((-la, ya), (la, ya)), ((la, ya), (la, yb)), ((la, yb), (-la, yb)), ((-la, yb), (-la, ya))]
        for (xa, yy), (xb, yz) in cotes_:
            for i in range(nb):
                x, y = xa + (xb - xa) * i / float(nb), yy + (yz - yy) * i / float(nb)
                bord.append(rg.Point3d(cx + x * 1.004, y + (0.004 if y == ya and abs(x) > la - 0.001 else 0.0), nez(x, y)))
        out.append((tube(bord, rp, max(6, c // 2), ferme=True), VELOURS, "solid"))
        haut = []

        def bd(s, sx):
            k = la + (ld - la) * min(1.0, 1.6 * s / pli)
            return rg.Point3d(cx + sx * (k + 0.001), y0 + s * math.sin(t) - 0.016 * math.cos(t), z0 + s * math.cos(t))
        for i in range(2 * nb + 1):
            haut.append(bd(hd * i / (2.0 * nb), -1))
        for i in range(1, nb):
            x = -1 + 2.0 * i / nb
            haut.append(rg.Point3d(cx + x * ld, y0 + hd * math.sin(t) - 0.016 * x * x * math.cos(t), z0 + hd * math.cos(t)))
        for i in range(2 * nb, -1, -1):
            haut.append(bd(hd * i / (2.0 * nb), 1))
        out.append((tube(haut, rp, max(6, c // 2)), VELOURS, "solid"))

    # piètement : cadre et quatre pieds droits
    r = 0.008
    zc = zs - 0.030
    xp, yp0, yp1 = la - 0.028, ya + 0.042, yb - 0.030
    for x in (-xp, xp):
        for y in (yp0, yp1):
            out.append((tube(_pts([(cx + x, y, 0.0), (cx + x, y, zc + 0.004)]), r, c), ACIER_NOIR, "solid"))
        out.append((tube(_pts([(cx + x, yp0, zc), (cx + x, yp1, zc)]), r * 0.96, c), ACIER_NOIR, "solid"))
    for y in (yp0, yp1):
        out.append((tube(_pts([(cx - xp, y, zc), (cx + xp, y, zc)]), r * 0.96, c), ACIER_NOIR, "solid"))
    out.append((bloc(cx - xp - 0.006, cx + xp + 0.006, yp0 - 0.020, yp1 + 0.012, zc, zs - 0.013, 0.004 if n else 0.0, n), ACIER_NOIR, "solid"))
    if _accoudoirs(reglages):
        za, xa = 0.650 + dz, la + 0.034
        yf = y0 + (za - z0) * math.tan(t)
        for s in (-1, 1):
            l = ligne_cintree([((cx + s * xp, 0.110, zc), 0, 0), ((cx + s * xa, 0.110, zc), 0.025, 0.6),
                               ((cx + s * xa, 0.095, za), 0.045, 0.6), ((cx + s * xa, yf + 0.018, za), 0.030, 0.6),
                               ((cx + s * (ld - 0.03), yf + 0.018, za), 0, 0)], lin)
            out.append((tube(_pts(l), r, c), ACIER_NOIR, "solid"))
            nm = {"silhouette": 1, "intermediaire": 4, "complet": 8}[det]
            q = [(cx + s * xa, 0.155 + 0.235 * i / 16.0, za) for i in range(17)] if nm > 1 else [(cx + s * xa, 0.155, za), (cx + s * xa, 0.390, za)]
            ray = [0.0165 * min(1.0, 0.55 + 0.45 * math.sin(math.pi / 2 * min(1.0, min(i, len(q) - 1 - i) / 2.0))) for i in range(len(q))] if nm > 1 else 0.0165
            out.append((tube(_pts(q), ray, c), VELOURS, "solid"))
    return out


# ----------------------------------------------------------------------------
# Petit fauteuil bridge
# ----------------------------------------------------------------------------
def fauteuil_bridge(dims, reglages):
    """Piètement de tubes jumelés qui montent jusqu'aux accotoirs, garniture enveloppante en U,
    coussins d'assise et de dossier."""
    det, f = _finesse(reglages)
    c, lin, n = f["cotes"], min(64, f["lin"]), NIVEAU[det]
    A, B, Z = dims["A"], dims["B"], dims["ZZYZX"]
    r = 0.0090
    zr = 0.335                               # axe de la ceinture
    y0, y1 = r, B - r
    out = []
    for s in (0, 1):
        for x in (r, 3 * r + 0.0003):
            X = A - x if s else x
            l = ligne_cintree([((X, y0, 0.0), 0, 0), ((X, y0, Z - r), 0.050, 0.56), ((X, y1, Z - r), 0.050, 0.56), ((X, y1, 0.0), 0, 0)], lin)
            out.append((tube(_pts(l), r, c), ACIER_NOIR, "solid"))
        x = A - 3 * r if s else 3 * r        # traverse latérale de la ceinture
        out.append((tube(_pts([(x, y0, zr), (x, y1, zr)]), r * 0.9, c), ACIER_NOIR, "solid"))
    xi = 3 * r + 0.0003
    for y in (y0, y1):                       # ceinture avant et arrière, cintrée dans les pieds
        l = ligne_cintree([((xi, y, zr - 0.075), 0, 0), ((xi, y, zr), 0.040, 0.56), ((A - xi, y, zr), 0.040, 0.56), ((A - xi, y, zr - 0.075), 0, 0)], lin)
        out.append((tube(_pts(l), r * 0.97, c), ACIER_NOIR, "solid"))
    zb = zr + r

    # garniture en U
    demi = 0.034
    xg = 4 * r + demi + 0.002
    R = 0.085
    pas = {"silhouette": 2, "intermediaire": 6, "complet": 12}[det]
    ch = [(xg, y0 + 0.020), (xg, (y0 + B) / 2.0)]
    yf = B - 2 * r - 0.004 - demi
    ch += [(xg + R * (1 - math.cos(a)), yf - R + R * math.sin(a)) for a in [math.pi / 2 * i / pas for i in range(pas + 1)]]
    ch.append((A / 2.0, yf))
    ch += [(A - x, y) for x, y in ch[-2::-1]]
    out.append((balayage(ch, demi, zb - 0.003, Z - 0.006, 0.022 if n else 0.0, n), CUIR_ANTHRACITE, "solid"))

    # assise : plateau garni, puis coussin au nez en pente
    ar = 0.012 if n else 0.0
    out.append((bloc(4 * r, A - 4 * r, y0 - 0.004, B - 0.06, zb - 0.007, zb + 0.030, ar, n), CUIR_ANTHRACITE, "solid"))
    xa = xg + demi - 0.004
    hc = 0.082
    za = zb + 0.024

    def nez(x, y, z):
        q = max(0.0, min(1.0, (z - za) / hc))
        d = max(0.0, 1.0 - (y - y0) / 0.20)
        bombe = 0.010 * (1 - (2 * (x - xa) / (A - 2 * xa) - 1) ** 2) * q
        x += (1 if x > A / 2.0 else -1) * (1 - q) ** 1.5 * min(1.0, 1.6 * d) * (xa - 4 * r - 0.004) * min(1.0, abs(x - A / 2.0) / (A / 2.0 - xa))
        return rg.Point3d(x, y - 0.012 + 0.060 * q * d, z + bombe)
    ca = bloc(xa, A - xa, y0 + 0.002, yf - demi + 0.004, za, za + hc, 0.016 if n else 0.0, n, pose=nez, nz=4)
    out.append((ca, CUIR_ANTHRACITE, "solid"))
    # coussin de dossier, posé contre le fond
    nc = {"silhouette": 4, "intermediaire": 12, "complet": 18}[det]
    t = math.radians(7.0)
    L, H = A - 2 * xa - 0.050, 0.222

    def dos(u, v, w):
        w = w if w > 0 else w * 0.5
        s = v + H / 2.0
        return rg.Point3d(A / 2.0 + u, yf - demi - 0.050 + s * math.sin(t) - w * math.cos(t), za + hc - 0.012 + s * math.cos(t) + w * math.sin(t))
    out.append((coussin(L, H, 0.080, nc, dos, 0.006), CUIR_ANTHRACITE, "solid"))
    if det == "complet":                     # surpiqûres : liserés aux bords du coussin de dossier
        bord = []
        for (ua, va), (ub, vb) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            for i in range(20):
                u, v = ua + (ub - ua) * i / 20.0, va + (vb - va) * i / 20.0
                k = 0.006 * (abs(u) * abs(v)) ** 6
                bord.append(dos(u * (1 - k) * L / 2.0, v * (1 - k * L / H) * H / 2.0, 0.0))
        out.append((tube(bord, 0.0026, 8, ferme=True), CUIR_ANTHRACITE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Guéridon
# ----------------------------------------------------------------------------
def gueridon(dims, reglages):
    """Plateau rond mince sur quatre tubes réunis au centre, qui s'ouvrent en pieds galbés."""
    det, f = _finesse(reglages)
    c, lin, pas = f["cotes"], f["lin"], f["tour"]
    A, Z = dims["A"], dims["ZZYZX"]
    cx = A / 2.0
    ep = 0.022
    out = []
    a = 0.0025 if NIVEAU[det] else 0.0
    R = cx
    out.append((tour(cx, cx, [(0, Z - ep), (R - a, Z - ep), (R, Z - ep + a), (R, Z - 0.0012 - a), (R - a, Z - 0.0012), (0, Z - 0.0012)] if a
                     else [(0, Z - ep), (R, Z - ep), (R, Z - 0.0012), (0, Z - 0.0012)], pas * 2, 30), ACIER_NOIR, "solid"))
    rp = R - 0.0016                          # dessus stratifié, posé dans le chant noir
    out.append((tour(cx, cx, [(0, Z - 0.004), (rp, Z - 0.004), (rp, Z), (0, Z)], pas * 2, 30), STRATIFIE, "solid"))
    out.append((tour(cx, cx, [(0, Z - ep - 0.006), (0.085, Z - ep - 0.006), (0.085, Z - ep + 0.001), (0, Z - ep + 0.001)], pas, 30), ACIER_NOIR, "solid"))
    r = 0.0095
    d = r * math.sqrt(2) + 0.0008            # tubes jointifs autour de l'axe
    pied = 0.400 * A
    zg = min(0.31, 0.42 * Z)                 # départ du galbe
    nb = max(5, int(0.16 * lin))
    prof = _droite((d, Z - ep - 0.004), (d, zg), max(2, int(0.35 * lin)))
    m = (0.42 * pied, 0.60 * zg)
    prof += _cubique((d, zg), (d, 0.79 * zg), (0.18 * pied, 0.68 * zg), m, nb)
    prof += _cubique(m, (0.76 * pied, 0.49 * zg), (pied, 0.30 * zg), (pied, 0.008), 2 * nb) + [(pied, 0.008)]
    for k in range(4):
        w = math.radians(45 + 90 * k)
        l = [(cx + q * math.cos(w), cx + q * math.sin(w), z) for q, z in prof]
        out.append((tube(_pts(l), r, c), ACIER_NOIR, "solid"))
        if det != "silhouette":
            p = l[-1]
            out.append((tube(_pts([(p[0], p[1], 0.0), (p[0], p[1], 0.010)]), r + 0.0015, c), CAOUTCHOUC, "solid"))
    return out


# ----------------------------------------------------------------------------
# Bibliothèque à montants
# ----------------------------------------------------------------------------
def bibliotheque_montants(dims, reglages):
    """Tablettes de chêne enfilées sur des montants ronds noirs, pieds à patin ; en bas, un caisson à
    portes coulissantes, en option."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    c, n = f["cotes"], NIVEAU[det]
    A, B, Z = dims["A"], dims["B"], dims["ZZYZX"]
    nb = max(3, int(rg_.get("tablettes") or 6))
    caisson = rg_.get("caisson", "oui") != "non"
    ep = 0.022
    bord = 0.046                             # axe des montants depuis le bout
    travees = max(1, int(round((A - 2 * bord) / 0.75)))
    xs = [bord + (A - 2 * bord) * i / float(travees) for i in range(travees + 1)]
    ys = (0.060, B - 0.060)
    haut = Z - 0.032                         # dessus de la dernière tablette
    # dessus des tablettes ; la travée au-dessus du caisson suit le rythme 25, 35, 25, 25
    if caisson:
        z0, z1 = 0.200 + ep, 0.672
        reste = nb - 2
        poids = [25.0, 35.0, 25.0, 25.0] if reste == 4 else [1.0] * reste
        zs, q = [z0, z1], 0.0
        for p in poids:
            q += p
            zs.append(z1 + (haut - z1) * q / sum(poids))
    else:
        zs = [0.200 + ep + (haut - 0.200 - ep) * i / float(nb - 1) for i in range(nb)]
    out = []
    ar = 0.005 if n else 0.0
    for i, z in enumerate(zs):
        out.append((fil(bloc(0.0, A, 0.0, B, z - ep, z, ar, n, 0.016), 0, 1.0, 0.37 * i, 0.61 * i), CHENE_CLAIR, "solid"))
    r = 0.0125
    for x in xs:
        for y in ys:
            out.append((tube(_pts([(x, y, 0.010), (x, y, Z - 0.004)]), r, c), ACIER_NOIR, "solid"))
            if det == "silhouette":
                continue
            pas = f["tour"] // 2
            out.append((tour(x, y, [(0, 0), (0.024, 0), (0.024, 0.005), (0.014, 0.012), (0, 0.012)], pas, 30), ACIER_NOIR, "solid"))
            for z in zs:                     # bagues sous et sur chaque tablette
                out.append((tour(x, y, [(0, z - ep - 0.010), (0.0165, z - ep - 0.010), (0.0165, z - ep + 0.001), (0, z - ep + 0.001)], pas, 30), ACIER_NOIR, "solid"))
            z = zs[-1]
            out.append((tour(x, y, [(0, z - 0.001), (0.0175, z - 0.001), (0.0175, z + 0.018), (0.013, Z), (0, Z)], pas, 30), ACIER_NOIR, "solid"))
    if caisson:
        a, b = zs[0], zs[1] - ep
        e = 0.018
        for x in (0.012, A - 0.012 - e):     # joues
            out.append((fil(bloc(x, x + e, 0.012, B - 0.012, a, b, 0.0, 0), "z"), CHENE_CLAIR, "solid"))
        out.append((fil(bloc(0.012 + e, A - 0.012 - e, B - 0.024, B - 0.014, a, b, 0.0, 0), 0), CHENE_CLAIR, "solid"))
        xa, xb = 0.012 + e + 0.001, A - 0.013 - e
        np_ = max(2, travees)
        large = (xb - xa + 0.024 * (np_ - 1)) / np_
        for i in range(np_):                 # portes en deux plans, à recouvrement
            x = xa + i * (large - 0.024)
            y = 0.016 if i % 2 == 0 else 0.032
            out.append((bloc(x, x + large, y, y + 0.012, a + 0.002, b - 0.002, 0.0015 if n else 0.0, n), LAQUE_GRISE, "solid"))
            if det != "silhouette":
                for xp in (x + 0.040, x + large - 0.040):
                    zp = (a + b) / 2.0
                    # poignée : rainure sombre à bouts ronds
                    out.append((bloc(xp - 0.006, xp + 0.006, y - 0.0008, y + 0.004, zp - 0.032, zp + 0.032, 0.0, 0), POIGNEE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Outils : volumes mous, courbes lisses
# ----------------------------------------------------------------------------
def galet(a, b, c, plan, coupe, n, pose):
    """Coussin plein centré à l'origine, demi-axes a, b, c ; plan et coupe : exposants des superellipses
    (2 : ellipse, plus grand : plus carré) ; pose(x, y, z) -> point."""
    pas, k = 4 * n, max(4, n)

    def se(w, e):
        s, t = math.cos(w), math.sin(w)
        return (1 if s >= 0 else -1) * abs(s) ** (2.0 / e), (1 if t >= 0 else -1) * abs(t) ** (2.0 / e)
    an = []
    for i in range(1, 2 * k):
        r, z = se(-math.pi / 2 + math.pi * i / (2.0 * k), coupe)
        an.append([pose(a * r * p, b * r * q, c * z) for p, q in [se(2 * math.pi * j / pas, plan) for j in range(pas)]])
    return grille_fermee(an, pose(0, 0, -c), pose(0, 0, c))


def _lisse(pts, t):
    """Point d'une courbe de Catmull-Rom passant par pts, t de 0 à 1 (prolongée en ligne droite)."""
    n = len(pts) - 1
    i = min(n - 1, max(0, int(t * n)))
    u = t * n - i
    p1, p2 = pts[i], pts[i + 1]
    p0 = pts[i - 1] if i else tuple(2 * a - b for a, b in zip(p1, p2))
    p3 = pts[i + 2] if i + 2 <= n else tuple(2 * b - a for a, b in zip(p1, p2))
    if u < 0 or u > 1:
        q = _lisse(pts, 0.0 if u < 0 else 1.0)
        d = _lisse(pts, 0.01 if u < 0 else 0.99)
        k = (-t if u < 0 else t - 1) / 0.01
        return tuple(a + (a - b) * k for a, b in zip(q, d))
    return tuple(0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                 for a, b, c, d in zip(p0, p1, p2, p3))


# ----------------------------------------------------------------------------
# Chaise coque
# ----------------------------------------------------------------------------
def chaise_coque(dims, reglages):
    """Coque moulée d'une pièce, bords relevés, sur un piètement fin : quatre pieds ou luge."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    c, lin = f["cotes"], f["lin"]
    cx = dims["A"] / 2.0
    # profil au milieu : nez, assise, creux des reins, dossier (y, z)
    prof = [(0.030, 0.428), (0.095, 0.446), (0.205, 0.438), (0.320, 0.428), (0.415, 0.452), (0.462, 0.540),
            (0.484, 0.655), (0.506, 0.760), (0.524, 0.822)]
    n = {"silhouette": 8, "intermediaire": 18, "complet": 26}[det]
    ep = 0.006

    def coque(x, y):
        t = (y + 1) / 2.0
        py, pz = _lisse(prof, t)
        a, b = _lisse(prof, t - 0.10), _lisse(prof, t + 0.10)      # normale adoucie : pas de cran à la hanche
        l = _dist(a, b)
        ny, nz = -(b[1] - a[1]) / l, (b[0] - a[0]) / l        # vers la personne assise
        releve = 0.026 + 0.046 * math.exp(-((t - 0.56) / 0.24) ** 2)
        d = releve * abs(x) ** 2.4
        demi = 0.234 - 0.030 * max(0.0, t - 0.55) / 0.45
        return rg.Point3d(cx + demi * x * (1 - 0.05 * abs(x) ** 3), py + ny * d, pz + nz * d)
    out = [(plaque(coque, n, ep, (3.0, 3.4)), COQUE, "solid")]
    r = 0.0075

    def sous(y):                             # axe d'une traverse tangente au dessous de la coque
        t = min(range(200), key=lambda i: abs(_lisse(prof, i / 400.0)[0] - y)) / 400.0
        return _lisse(prof, t)[1] - ep / 2.0 - r + 0.0008
    ya, yr = 0.130, 0.325
    za, zr = sous(ya), sous(yr)

    def acier(l):
        out.append((tube(_pts(l), r, c), ACIER_NOIR, "solid"))
    if rg_.get("pietement") == "luge":
        for s in (-1, 1):
            acier(ligne_cintree([((cx, ya, za), 0, 0), ((cx + s * 0.180, ya, za), 0.040, 0.6), ((cx + s * 0.212, 0.050, r), 0.045, 0.6),
                                 ((cx + s * 0.212, 0.490, r), 0.045, 0.6), ((cx + s * 0.180, yr, zr), 0.040, 0.6), ((cx, yr, zr), 0, 0)], lin))
        if det != "silhouette":              # patins
            for s in (-1, 1):
                for y in (0.115, 0.425):
                    out.append((bloc(cx + s * 0.212 - 0.0095, cx + s * 0.212 + 0.0095, y - 0.016, y + 0.016, 0.0, 0.010, 0.002, NIVEAU[det]), CAOUTCHOUC, "solid"))
    else:
        for y, z, yp in ((ya, za, 0.035), (yr, zr, 0.500)):
            acier(ligne_cintree([((cx - 0.225, yp, 0.004), 0, 0), ((cx - 0.160, y, z), 0.040, 0.6),
                                 ((cx + 0.160, y, z), 0.040, 0.6), ((cx + 0.225, yp, 0.004), 0, 0)], lin))
            if det != "silhouette":
                for s in (-1, 1):
                    out.append((tube(_pts([(cx + s * 0.225, yp, 0.0), (cx + s * 0.2234, yp + (y - yp) * 0.025, 0.012)]), 0.009, c), CAOUTCHOUC, "solid"))
    if det != "silhouette":                  # platines de fixation sous la coque
        for y, z in ((ya, za), (yr, zr)):
            for s in (-1, 1):
                out.append((tour(cx + s * 0.075, y, [(0, z - 0.002), (0.013, z - 0.002), (0.013, z + r), (0, z + r)], f["tour"] // 2, 30), ACIER_NOIR, "solid"))
    return out


# ----------------------------------------------------------------------------
# Fauteuil lounge
# ----------------------------------------------------------------------------
PROFONDEUR_REPOSE = 0.60                     # place prise devant le fauteuil par le repose-pieds


def boudin(cx, cy, ra, rb, avance, demi, haut, bout, nb, pas, pose):
    """Boudin en fer à cheval, ouvert vers y = 0 : axe en plan de demi-axes ra et rb, prolongé de avance
    degrés, épaisseur 2 x demi, hauteur haut, bouts en galet sur la longueur bout ; pose(x, y, h) -> point."""
    def axe(w):
        u, v = math.cos(w), math.sin(w)
        return cx + ra * (1 if u > 0 else -1) * abs(u) ** 0.8, cy + rb * (1 if v > 0 else -1) * abs(v) ** 0.8
    fin = [axe(math.radians(-avance + (180.0 + 2 * avance) * i / 400.0)) for i in range(401)]
    s_ = [0.0]
    for (xa, ya), (xb, yb) in zip(fin, fin[1:]):
        s_.append(s_[-1] + math.hypot(xb - xa, yb - ya))
    tout, nr = s_[-1], max(3, nb // 5)
    pos = [bout * (1 - math.cos(math.pi / 2 * i / nr)) for i in range(nr)]
    pos += [bout + (tout - 2 * bout) * i / float(nb) for i in range(nb + 1)] + [tout - q for q in pos[::-1]]
    an, j, m = [], 0, haut / 2.0
    for q in pos:
        while j < 399 and s_[j + 1] < q:
            j += 1
        t = (q - s_[j]) / (s_[j + 1] - s_[j])
        x, y = [fin[j][i] + t * (fin[j + 1][i] - fin[j][i]) for i in (0, 1)]
        tx, ty = [(fin[min(400, j + 4)][i] - fin[max(0, j - 4)][i]) for i in (0, 1)]
        d = math.hypot(tx, ty)
        k = math.sqrt(max(0.0, 1 - (1 - min(1.0, min(q, tout - q) / bout)) ** 2))
        if k < 0.001:
            an.append(pose(x, y, m))
            continue
        ligne = []
        for i in range(pas):
            w = 2 * math.pi * i / pas
            u, v = math.cos(w), math.sin(w)
            u, v = (1 if u > 0 else -1) * abs(u) ** 0.8, (1 if v > 0 else -1) * abs(v) ** 0.8
            ligne.append(pose(x + ty / d * demi * k * u, y - tx / d * demi * k * u, m + m * k * v))
        an.append(ligne)
    return grille_fermee(an[1:-1], an[0], an[-1])


def fauteuil_lounge(dims, reglages):
    """Assise basse et épaisse, dossier enveloppant incliné, portés par deux flancs de bois clair ;
    repose-pieds assorti en option."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    n = NIVEAU[det]
    A = dims["A"]
    cx = A / 2.0
    avec = rg_.get("repose_pieds") == "oui"
    y0 = PROFONDEUR_REPOSE if avec else 0.0
    ng = {"silhouette": 3, "intermediaire": 8, "complet": 16}[det]
    out = []

    def flancs(xm, ya, yb, larges):
        """Deux flancs : un bandeau arrondi en haut, deux pieds pleins dessous."""
        for s in (-1, 1):
            xe = xm * s
            def pose(x, y, z, s=s, xe=xe):
                return rg.Point3d(cx + xe - s * x, y0r + y, z)
            # le bandeau suit le galbe de l'assise : ses deux bouts reviennent vers l'intérieur
            rb, m = 0.046 if n else 0.0, {"silhouette": 4, "intermediaire": 8, "complet": 16}[det]
            ch = [(0.046 + 0.055 * (2.0 * i / m - 1) ** 2, ya + rb + (yb - ya - 2 * rb) * i / float(m)) for i in range(m + 1)]
            b = balayage(ch, 0.048, 0.212, 0.352, rb, n + 2 if n else 0, pose)
            out.append((fil(b, 90, 1.0, 0.2 * s), CHENE_BRUT, "solid"))
            for y1, y2 in larges:
                out.append((fil(bloc(0.040, 0.104, y1, y2, 0.0, 0.250, 0.020 if n else 0.0, n, 0.030 if n else None, pose=pose), "z", 1.0, 0.3 * s + y1), CHENE_BRUT, "solid"))
    y0r = y0
    flancs(cx, 0.150, 0.680, ((0.115, 0.350), (0.480, 0.690)))

    # assise : galet épais, dessus incliné vers l'arrière
    a, b = cx - 0.078, 0.350

    def assise(x, y, z):
        z = z * (1.0 if z < 0 else 1.0 + 0.10 * (1 - (x / a) ** 2))
        return rg.Point3d(cx + x, y0 + 0.370 + y, 0.294 + z - 0.045 * (y / b) * (0.5 + 0.5 * z / 0.088))
    out.append((galet(a, b, 0.092, 3.0, 3.2, ng, assise), TOILE_ECRUE, "solid"))

    # dossier : gros boudin en fer à cheval, plus haut au milieu, incliné
    demi = 0.080
    ra, rb = cx - 0.030 - demi, 0.300
    nb = {"silhouette": 8, "intermediaire": 20, "complet": 40}[det]
    def dossier(x, y, h):                    # incliné, un peu plus bas aux bouts
        q = max(0.0, min(1.0, (y - 0.24) / 0.43))
        q = q * q * (3 - 2 * q)
        h *= 0.88 + 0.12 * q
        return rg.Point3d(x, y0 + y + 0.34 * h * q, 0.325 + h)
    pas = 4 * max(3, ng // 2 + 2)
    out.append((boudin(cx, 0.375, ra, rb, 8.0, demi, 0.335, 0.110, nb, pas, dossier), TOILE_ECRUE, "solid"))

    if avec:                                 # repose-pieds, centré devant
        y0r = 0.0
        flancs(0.330, 0.070, 0.410, ((0.090, 0.390),))
        out.append((galet(0.258, 0.230, 0.080, 3.0, 3.2, ng, lambda x, y, z: rg.Point3d(cx + x, 0.240 + y, 0.292 + z * (1.0 if z < 0 else 1.0 + 0.12 * (1 - (x / 0.258) ** 2)))), TOILE_ECRUE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Canapé d'angle
# ----------------------------------------------------------------------------
PROF_ANGLE = 0.95                            # profondeur des modules


def canape_angle(dims, reglages):
    """Modules bas posés au sol : un angle, des modules droits sur les deux ailes, un accoudoir au bout
    de la grande aile ; arêtes très arrondies, coussins bombés, coutures fines."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    n = NIVEAU[det]
    A, B = dims["A"], dims["B"]
    droite = rg_.get("cote") == "droite"
    P, ed, hs, hd = PROF_ANGLE, 0.235, 0.395, 0.710
    nc = {"silhouette": 3, "intermediaire": 10, "complet": 16}[det]
    ar = 0.030 if n else 0.0
    jeu = 0.0010
    rp = 0.0022
    out = []

    def poser(x, y, z):                      # l'angle est à gauche ; à droite, on passe en miroir
        return rg.Point3d(A - x if droite else x, y, z)

    def couture(pts, ferme=True):
        if det == "complet":
            out.append((tube([poser(*p) for p in pts], rp, 6, ferme=ferme), LIN, "solid"))

    def assise(x0, x1, y0, y1):
        x0, x1, y0, y1 = x0 + jeu, x1 - jeu, y0 + jeu, y1 - jeu
        L, l = x1 - x0, y1 - y0
        xm, ym = (x0 + x1) / 2.0, (y0 + y1) / 2.0

        def creux(u, v):                     # la couture s'affaisse un peu au milieu des bords
            return -0.008 * (1 - abs(2 * u / L) ** 2.5) - 0.008 * (1 - abs(2 * v / l) ** 2.5)
        out.append((coussin(L, l, 0.180, nc, lambda u, v, w: poser(xm + u, ym + v, hs + 0.012 + creux(u, v) + (w if w > 0 else w * 0.7)), 0.004), LIN, "solid"))
        m = 12
        bord = []
        for (a, b), (c, d) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            for i in range(m):
                u, v = (a + (c - a) * i / float(m)) * L / 2.0, (b + (d - b) * i / float(m)) * l / 2.0
                bord.append((xm + u, ym + v, hs + 0.012 + creux(u, v)))
        couture(bord)

    def corps(x0, x1, y0, y1, z, r):         # caisse continue d'une aile : pas de joint entre modules
        out.append((bloc(x0, x1, y0, y1, 0.012, z, r, n, pose=poser), LIN, "solid"))

    def mur(p0, p1, sens):
        """Coussin de dossier ou d'accoudoir de p0 à p1, gonflé vers sens (axe, signe)."""
        x0, x1, y0, y1 = p0[0] + jeu, p1[0] - jeu, p0[1] + jeu, p1[1] - jeu
        axe, s = sens
        z0 = hs + 0.030
        h = hd - 0.030 - z0
        l = (y1 - y0) if axe == "x" else (x1 - x0)
        m = (y0 + y1) / 2.0 if axe == "x" else (x0 + x1) / 2.0
        q = ((x1 if s > 0 else x0) if axe == "x" else (y1 if s > 0 else y0)) - s * 0.010

        def face(u, v, w):
            w = w if w > 0 else w * 0.3
            z = z0 + h / 2.0 + v - (0.010 * (1 - abs(2 * u / l) ** 2.5) if v > 0 else 0.0)
            return poser(q + s * w, m + u, z) if axe == "x" else poser(m + u, q + s * w, z)
        out.append((coussin(l - 0.004, h, 0.165, nc, face, 0.010), LIN, "solid"))

    # caisses : assises et dossiers des deux ailes, accoudoir ; elles se recouvrent dans l'angle
    rm = 0.058 if n else 0.0
    corps(ed - 0.04, A - ed + 0.04, B - P, B - ed + 0.04, hs - 0.004, ar)
    corps(ed - 0.04, P, 0.0, B - P + 0.08, hs - 0.004, ar)
    corps(0.0, A, B - ed, B, hd, rm)
    corps(0.0, ed, 0.0, B - ed + 0.14, hd, rm)
    corps(A - ed, A, B - P, B - ed + 0.14, hd, rm)
    # module d'angle
    assise(ed, P, B - P, B - ed)
    mur((0.0, B - P), (ed, B - ed), ("x", 1))
    mur((0.0, B - ed), (P, B), ("y", -1))
    # grande aile, le long du dossier du fond
    bras = ed
    reste = A - P - bras
    k = max(1, int(round(reste / 0.90)))
    for i in range(k):
        a, b = P + reste * i / float(k), P + reste * (i + 1) / float(k)
        assise(a, b, B - P, B - ed)
        mur((a, B - ed), (b, B), ("y", -1))
    mur((A - bras, B - P), (A, B), ("x", -1))
    # retour
    reste = B - P
    k = max(1, int(round(reste / 0.90)))
    for i in range(k):
        a, b = reste * i / float(k), reste * (i + 1) / float(k)
        assise(ed, P, a, b)
        mur((0.0, a), (ed, b), ("x", 1))
    return out


# ----------------------------------------------------------------------------
# Lit
# ----------------------------------------------------------------------------
def lit(dims, reglages):
    """Cadre mince sur pieds fuselés, matelas, couette, oreillers ; tête garnie, tête de bois ou sans."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    n = NIVEAU[det]
    A, B = dims["A"], dims["B"]
    cx = A / 2.0
    double = A > 1.25
    tete = rg_.get("tete") or "garnie"
    ar = 0.004 if n else 0.0
    out = []
    yt = B - (0.150 if tete == "garnie" else 0.040 if tete == "bois" else 0.010)      # tête du matelas
    z0, z1 = 0.185, 0.235                    # cadre
    e = 0.028
    for y in (0.0, yt - e):
        out.append((bloc(0.0, A, y, y + e, z0, z1, ar, n), LAQUE_GRISE, "solid"))
    for x in (0.0, A - e):
        out.append((bloc(x, x + e, e - 0.002, yt - e + 0.002, z0 + 0.0005, z1 - 0.0005, ar, n), LAQUE_GRISE, "solid"))
    out.append((bloc(e - 0.002, A - e + 0.002, e - 0.002, yt - e + 0.002, z1 - 0.022, z1 - 0.004, 0.0, 0), LAQUE_GRISE, "solid"))
    xs = [0.030, A - 0.030] + ([cx] if double else [])
    for x in xs:
        for y in (0.030, yt - 0.030):
            d = 0.012 if y < 1 else -0.012
            out.append((tube(_pts([(x, y - d, 0.0), (x, y, z0 + 0.012)]), [0.0085, 0.0150], f["cotes"]), LAQUE_GRISE, "solid"))

    # matelas
    zm0, zm1 = z1 - 0.004, 0.455
    m0, m1 = 0.012, A - 0.012
    out.append((bloc(m0, m1, 0.012, yt - 0.004, zm0, zm1, 0.045 if n else 0.0, n, 0.060 if n else None), LINGE, "solid"))
    if det == "complet":                     # galons du matelas
        for z in (zm0 + 0.045, zm1 - 0.045):
            c = [(x, y) for x, y, _u, _v in _rect(m0 - 0.001, m1 + 0.001, 0.011, yt - 0.003, 0.060, 6)]
            out.append((tube([rg.Point3d(x, y, z) for x, y in c], 0.004, 6, ferme=True), LINGE, "solid"))

    # couette : nappe épaisse qui retombe sur trois côtés
    nd = {"silhouette": 8, "intermediaire": 22, "complet": 28}[det]
    ep = 0.034
    yh = yt - 0.560                          # haut de la couette, sous les oreillers
    hx = (m1 - m0) / 2.0 + 0.012
    pan = 0.170                              # retombée
    rc = 0.055
    zc = zm1 + ep / 2.0 + 0.002

    def chute(d):
        """Distance développée au-delà du bord plat -> (avance horizontale, descente), avec un arrondi."""
        if d <= 0:
            return d, 0.0
        w = d / rc
        if w < math.pi / 2:
            return rc * math.sin(w), rc * (1 - math.cos(w))
        return rc + 0.03 * (d - rc * math.pi / 2), rc + (d - rc * math.pi / 2)

    def nappe(haut, bas, large, dessus, pied):
        """Nappe de haut à bas (y), qui retombe sur les côtés, et au pied si pied > 0."""
        hy = (haut - bas) / 2.0

        def pose(x, y):
            X = abs(x) * (large + pan) - (large - rc)
            a, da = chute(X)
            Y = (hy + pied / 2.0) * (1 - y) - (2 * hy - rc if pied else 9.0)
            b, db = chute(Y)
            if da > 0 and db > 0:            # coin : la chute tourne en rond au lieu de se croiser
                d = math.hypot(X, Y)
                a, da = chute(d)
                a, b = a * X / d, a * Y / d
                db = da
            px = (1 if x > 0 else -1) * (large - rc + a) if x else 0.0
            py = haut - (2 * hy - rc + b) if pied else haut - hy * (1 - y)
            d = max(da, db)
            z = dessus - d + (0.006 * math.sin(3.1 * x + 1.7 * y) * math.sin(5.3 * y + 0.8) * max(0.0, 1 - d / rc) if pied else 0.0)
            q = min(1.0, max(0.0, (d - rc) / 0.10)) if pied else 0.0
            px += (1 if x > 0 else -1) * (0.007 * q * math.sin(17.0 * y) if da > db else 0.0)
            py -= 0.007 * q * math.sin(15.0 * x) if db > da else 0.0
            return rg.Point3d(cx + px, py, z)
        return pose
    out.append((plaque(nappe(yh, 0.0, hx, zc, pan), nd, ep, 24.0), LAINE, "solid"))
    # drap rabattu sur le haut de la couette
    pan -= 0.012
    out.append((plaque(nappe(yh + 0.045, yh - 0.235, hx + ep / 2.0 + 0.016, zc + ep / 2.0 + 0.014, 0.0), nd, 0.010, 40.0), LINGE, "solid"))

    # oreillers
    nc = {"silhouette": 4, "intermediaire": 12, "complet": 18}[det]
    lo = min(0.68, (A - 0.10) / (2.0 if double else 1.0) - 0.03)
    t = math.radians(24)
    for x in ((cx - lo / 2.0 - 0.02, cx + lo / 2.0 + 0.02) if double else (cx,)):
        def oreiller(u, v, w, x=x):
            w = w * (1.0 if w > 0 else 0.75)
            return rg.Point3d(x + u, yt - 0.265 + v * math.cos(t) - w * math.sin(t), zm1 + 0.150 + v * math.sin(t) + w * math.cos(t))
        out.append((coussin(lo, 0.460, 0.165, nc, oreiller, 0.022), LINGE, "solid"))

    # tête
    if tete == "garnie":
        out.append((bloc(0.0, A, B - 0.030, B, z0, 0.955, ar, n), TISSU_GRIS, "solid"))
        k = 2 if double else 1
        for i in range(k):
            xa = cx if k == 1 else A * (i + 0.5) / 2.0

            def coussin_tete(u, v, w, xa=xa):
                w = w if w > 0 else w * 0.35
                return rg.Point3d(xa + u, B - 0.052 - w, 0.628 + v)
            out.append((coussin(A / float(k) - 0.004, 0.680, 0.185, nc, coussin_tete, 0.012), TISSU_GRIS, "solid"))
    elif tete == "bois":
        out.append((fil(bloc(0.0, A, B - 0.032, B, z0, 0.900, ar, n), 0), CHENE_CLAIR, "solid"))
    return out


# ----------------------------------------------------------------------------
# Chaise paillée
# ----------------------------------------------------------------------------
def chaise_paillee(dims, reglages):
    """Montants ronds, dossier à traverses cintrées, assise en corde tressée à quatre pans."""
    det, f = _finesse(reglages)
    c, lin, n = f["cotes"], f["lin"], NIVEAU[det]
    A, B, Z = dims["A"], dims["B"], dims["ZZYZX"]
    cx, r = A / 2.0, 0.0165
    xa, ya, xb, hs = A / 2.0 - r, r, 0.212, 0.440
    out = []
    profil = [(0.0, 0.428), (0.22, 0.408), (0.44, 0.404), (0.60, 0.424), (0.79, 0.470)]

    def recul(z):                            # montant arrière : droit en bas, renversé au-dessus de l'assise
        for (z0, y0), (z1, y1) in zip(profil, profil[1:]):
            if z <= z1 or z1 == 0.79:
                return y0 + (y1 - y0) * (z - z0) / (z1 - z0)

    def rond(l):                             # bouts chanfreinés
        a, b = l[0], l[-1]
        if not n:
            return tube(_pts(l), r, c)
        k = 0.003 / _dist(l[-2], b)
        l = l[:-1] + [tuple(q + (p - q) * k for p, q in zip(l[-2], b)), b]
        return tube(_pts(l), [r] * (len(l) - 1) + [r - 0.003], c)
    for s in (-1, 1):
        out.append((rond([(cx + s * xa, ya, 0.0), (cx + s * xa, ya, 0.455)]), CHENE_CLAIR, "solid"))
        m = {"silhouette": 4, "intermediaire": 8, "complet": 14}[det]
        pts = []
        for i in range(m + 1):
            z = Z * i / float(m)
            pts.append((cx + s * xb, (recul(max(0.0, z - 0.05)) + recul(z) + recul(z + 0.05)) / 3.0, z))
        out.append((rond(pts), CHENE_CLAIR, "solid"))

    # traverses du dossier, cintrées vers l'arrière
    nt = 2 + int(round((Z - 0.79) / 0.13))
    m = {"silhouette": 4, "intermediaire": 8, "complet": 14}[det]
    for i in range(nt):
        z1 = Z - 0.022 - 0.086 * i
        y = recul(z1 - 0.022)
        ch = [(cx - xb + 2 * xb * j / float(m), y + 0.034 * (1 - (2.0 * j / m - 1) ** 2)) for j in range(m + 1)]
        t = balayage(ch, 0.0070, z1 - 0.044, z1, 0.004 if n else 0.0, min(n, 2))
        out.append((fil(t, 0, 1.0, 0.13 * i), CHENE_CLAIR, "solid"))

    # barreaux
    a = 0.004 if n else 0.0
    yb = recul(0.26)
    for x0, x1, y, z, e in ((cx - xa, cx + xa, ya, 0.335, 0.0075), (cx - xb, cx + xb, yb, 0.300, 0.0075)):
        out.append((fil(bloc(x0, x1, y - e, y + e, z - 0.016, z + 0.016, a, min(n, 2)), 0, 1.0, z), CHENE_CLAIR, "solid"))
    for s in (-1, 1):
        def biais(x, y, z, s=s):
            t = (y - ya) / (recul(0.18) - ya)
            return rg.Point3d(cx + s * (xa + (xb - xa) * t) + x, y, z)
        out.append((fil(bloc(-0.0075, 0.0075, ya, recul(0.18), 0.164, 0.196, a, min(n, 2), pose=biais), 90, 1.0, 0.2 * s), CHENE_CLAIR, "solid"))

    # assise : corde enroulée sur quatre traverses, creusée au milieu
    nc = {"silhouette": 4, "intermediaire": 12, "complet": 20}[det]
    y0, y1 = 0.002, recul(hs) + 0.012

    def corde(u, v, w):
        t = v + 0.5
        demi = xa + 0.004 + (xb - xa) * t
        q = (1 - abs(2 * u) ** 2) * (1 - abs(2 * v) ** 2)
        return rg.Point3d(cx + 2 * u * demi, y0 + (y1 - y0) * t, hs - 0.017 - 0.012 * q + w * (1 - 0.35 * q))
    out.append((cadrer(coussin(1.0, 1.0, 0.034, nc, corde, 0.055), nc), PAILLE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Chaise de bureau
# ----------------------------------------------------------------------------
def chaise_bureau(dims, reglages):
    """Assise en galet et dossier enveloppant sur colonne, étoile à cinq branches et roulettes."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    c, n = f["cotes"], NIVEAU[det]
    hs = float(rg_.get("hauteur_assise") or 0.47)
    cx, cy = dims["A"] / 2.0, 0.310
    ng = {"silhouette": 3, "intermediaire": 7, "complet": 11}[det]
    nb = {"silhouette": 8, "intermediaire": 16, "complet": 26}[det]
    out = []
    # assise
    zc = hs - 0.062
    out.append((galet(0.238, 0.235, 0.062, 2.7, 2.6, ng, lambda x, y, z: rg.Point3d(cx + x, cy - 0.020 + y, zc + z)), TISSU, "solid"))

    def dossier(x, y, h):                    # évasé vers le haut, un peu plus bas au milieu
        q = max(0.0, min(1.0, (y - cy) / 0.20))
        k = 1.0 + 0.13 * math.sin(math.pi / 2 * min(1.0, h / 0.26))
        return rg.Point3d(cx + (x - cx) * k, cy + (y - cy) * (1 + 0.16 * h / 0.34), hs - 0.050 + h * (1 - 0.035 * q))
    out.append((boudin(cx, cy, 0.226, 0.212, 14.0, 0.034, 0.355, 0.085, nb, 4 * max(3, ng // 2 + 2), dossier), TISSU, "solid"))

    # colonne
    zh = hs - 0.118                          # dessous de l'assise
    pt = f["tour"] // 2
    out.append((tour(cx, cy, [(0, zh - 0.022), (0.075, zh - 0.022), (0.085, zh - 0.012), (0.085, zh), (0, zh)], pt, 30), ACIER_NOIR, "solid"))
    out.append((tube(_pts([(cx, cy, 0.200), (cx, cy, zh - 0.015)]), 0.0145, c), CHROME, "solid"))
    out.append((tube(_pts([(cx, cy, 0.075), (cx, cy, 0.235)]), 0.0250, c), CHROME, "solid"))
    # étoile et roulettes
    ray = 0.285
    for i in range(5):
        w = math.radians(-90 + 72.0 * i + 36)
        ct, st = math.cos(w), math.sin(w)

        def branche(x, y, z, ct=ct, st=st):  # plus mince et plus basse au bout
            t = x / ray
            y *= 1 - 0.35 * t
            z = 0.112 - 0.030 * t + (z - 0.112) * (1 - 0.45 * t)
            return rg.Point3d(cx + x * ct - y * st, cy + x * st + y * ct, z)
        out.append((bloc(0.0, ray + 0.014, -0.022, 0.022, 0.086, 0.124, 0.007 if n else 0.0, min(n, 2), pose=branche), CHROME, "solid"))
        px, py = cx + ray * ct, cy + ray * st
        nr = {"silhouette": 8, "intermediaire": 14, "complet": 20}[det]
        for e in ((-0.013, 0.013) if det != "silhouette" else (0.0,)):
            q = 0.0095 if det != "silhouette" else 0.022
            jo = [(px - st * (e + d), py + ct * (e + d), 0.026) for d in (-q, q)]
            out.append((tube(_pts(jo), 0.026, nr), CAOUTCHOUC, "solid"))
        out.append((tube(_pts([(px, py, 0.026), (px, py, 0.082)]), 0.0060, max(6, c // 2)), ACIER_NOIR, "solid"))
    if _accoudoirs(rg_):
        za, xa = hs + 0.205, 0.325
        for s in (-1, 1):
            l = ligne_cintree([((cx + s * 0.060, cy - 0.030, zh - 0.008), 0, 0), ((cx + s * xa, cy - 0.030, zh - 0.008), 0.050, 0.6), ((cx + s * xa, cy - 0.030, za), 0, 0)], f["lin"])
            out.append((tube(_pts(l), 0.0110, c), CHROME, "solid"))
            out.append((bloc(cx + s * xa - 0.024, cx + s * xa + 0.024, cy - 0.150, cy + 0.085, za - 0.004, za + 0.020, 0.009 if n else 0.0, n, 0.022 if n else None), CAOUTCHOUC, "solid"))
    return out


# ----------------------------------------------------------------------------
# Bergère
# ----------------------------------------------------------------------------
def bergere(dims, reglages):
    """Haut dossier cintré à oreilles, appui de tête rapporté, joues qui partent du dossier et
    enveloppent l'assise, coque portée par un piètement de tube."""
    det, f = _finesse(reglages)
    c, lin, n = f["cotes"], f["lin"], NIVEAU[det]
    cx, Z = dims["A"] / 2.0, dims["ZZYZX"]
    nc = {"silhouette": 5, "intermediaire": 12, "complet": 20}[det]
    haut = Z - 0.115                         # haut du dossier au milieu ; les oreilles montent plus haut
    out = []

    def nappe(pose, ep, gonfle=None):
        """Garniture d'épaisseur ep de part et d'autre d'une nappe pose(u, v), u et v de -1 à 1."""
        def p(u, v, w):
            k = 0.045 * (abs(u) * abs(v)) ** 6           # coins arrondis
            u, v = u * (1 - k), v * (1 - k)
            e = 1e-3
            q = _unitaire(rg.Vector3d.CrossProduct(pose(u + e, v) - pose(u - e, v), pose(u, v + e) - pose(u, v - e)))
            return pose(u, v) + q * (w * ep + (gonfle(u, v) if gonfle and w > 0.05 else 0.0))
        return coussin(2.0, 2.0, 1.0, nc, p, 0.0)

    def dos(u, v):                           # incliné, cintré en plan de plus en plus vers le haut
        t = (v + 1) / 2.0
        z = 0.190 + (haut - 0.190) * t
        y = 0.480 + 0.412 * t - (0.030 + 0.125 * max(0.0, t)) * u * u
        return rg.Point3d(cx + u * (0.265 + 0.200 * max(0.0, t) ** 0.9), y, z + 0.150 * abs(u) ** 2.2 * t * t)
    out.append((nappe(dos, 0.080, lambda u, v: 0.030 * math.exp(-((v + 0.15) / 0.42) ** 2) * (1 - u * u)), TISSU_ANTHRACITE, "solid"))

    # appui de tête : bourrelet rapporté, bord bas débordant et creusé en sourire
    tb = (Z - 0.365 - 0.190) / (haut - 0.190)

    def tete(u, v):
        s = (v + 1) / 2.0
        bas = tb + 0.035 * u * u
        x, t = 0.955 * u, bas + (0.975 - bas) * s
        e = 1e-3
        q = _unitaire(rg.Vector3d.CrossProduct(dos(x + e, 2 * t - 1) - dos(x - e, 2 * t - 1), dos(x, 2 * t - 1 + e) - dos(x, 2 * t - 1 - e)))
        return dos(x, 2 * t - 1) + q * (0.052 * (1 - s) ** 0.8 * (1 - abs(u) ** 5) if s < 1 else 0.0)
    out.append((nappe(tete, 0.070), TISSU_ANTHRACITE, "solid"))

    # joues : hautes et écartées devant, elles se resserrent et entrent dans le dossier
    ne = 0.545
    for s in (-1, 1):
        def joue(x, y, z, s=s):
            t, h = y / ne, z / 0.300
            bas, sommet = 0.305 - 0.085 * t, 0.603 - 0.040 * t - 0.085 * t * t
            axe = (0.283 - 0.018 * t) + (0.102 - 0.050 * t) * h
            return rg.Point3d(cx + s * axe + x, y + 0.004 + 0.030 * (1 - h) * (1 - t), bas + (sommet - bas) * h)
        ar = 0.026 if n else 0.0
        out.append((bloc(-0.043, 0.043, 0.0, ne, 0.0, 0.300, ar, n, pose=joue, nz=1 if not n else 3), TISSU_ANTHRACITE, "solid"))
        if det != "silhouette":              # passepoil du devant
            tour_ = []
            for i in range(24):
                w = 2 * math.pi * i / 24
                u, v = math.cos(w), math.sin(w)
                k = 1.0 / (abs(u) ** 8 + abs(v) ** 8) ** 0.125
                tour_.append(joue(0.027 * u * k, 0.0, 0.150 + 0.133 * v * k))
            out.append((tube(tour_, 0.0032, 6, True), TISSU_ANTHRACITE, "solid"))

    # assise et ventre de la coque, entre les joues
    ng = {"silhouette": 3, "intermediaire": 6, "complet": 9}[det]
    for a, b, h, y0, z0, rec in ((0.268, 0.285, 0.060, 0.300, 0.335, 0.055), (0.262, 0.270, 0.055, 0.300, 0.275, 0.050)):
        def assise(x, y, z, b=b, y0=y0, z0=z0, rec=rec):
            t = (y + b) / (2 * b)
            return rg.Point3d(cx + x * (1 - 0.10 * t), y0 + y, z0 + z - rec * t)
        out.append((galet(a, b, h, 7.0, 3.4, ng, assise), TISSU_ANTHRACITE, "solid"))

    # piètement
    r = 0.0100

    def acier(l):
        out.append((tube(_pts(l), r, c), INOX, "solid"))
    acier(ligne_cintree([((cx - 0.370, 0.030, 0.004), 0, 0), ((cx - 0.305, 0.095, 0.262), 0.050, 0.6), ((cx - 0.130, 0.150, 0.198), 0.040, 0.6),
                         ((cx + 0.130, 0.150, 0.198), 0.040, 0.6), ((cx + 0.305, 0.095, 0.262), 0.050, 0.6), ((cx + 0.370, 0.030, 0.004), 0, 0)], lin))
    acier(ligne_cintree([((cx - 0.300, 0.610, 0.004), 0, 0), ((cx - 0.215, 0.500, 0.146), 0.045, 0.6),
                         ((cx + 0.215, 0.500, 0.146), 0.045, 0.6), ((cx + 0.300, 0.610, 0.004), 0, 0)], lin))
    for s in (-1, 1):
        acier([(cx + s * 0.150, 0.146, 0.202), (cx + s * 0.150, 0.500, 0.146)])
        if det != "silhouette":
            for x, y in ((0.370, 0.030), (0.300, 0.610)):
                out.append((tour(cx + s * x, y, [(0, 0.0), (0.019, 0.0), (0.019, 0.006), (0, 0.006)], f["tour"] // 3, 30), INOX, "solid"))
    return out


# ----------------------------------------------------------------------------
# Tabouret bas
# ----------------------------------------------------------------------------
def tabouret_bas(dims, reglages):
    """Assise ronde épaisse sur trois ou quatre pieds découpés en vagues à facettes."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    cx, Z = dims["A"] / 2.0, dims["ZZYZX"]
    k = cx / 0.187
    ep, a = 0.062, 0.006
    pr = [(0, Z - ep), (cx, Z - ep), (cx - 0.006, Z), (0, Z)]
    if NIVEAU[det]:
        pr = [(0, Z - ep), (cx - 0.003, Z - ep), (cx, Z - ep + 0.003), (cx - 0.005, Z - a), (cx - 0.007, Z - 0.002), (cx - 0.012, Z), (cx - 0.020, Z), (0, Z)]
    out = [(fil(tour(cx, cx, pr, f["tour"], 40), 0), PIED_FONCE, "solid")]
    # contour d'un pied : hauteur relative, rayon extérieur, rayon intérieur
    vague = [(0.0, 0.186, 0.120), (0.14, 0.186, 0.116), (0.34, 0.158, 0.110), (0.53, 0.179, 0.104), (0.64, 0.176, 0.101), (0.79, 0.150, 0.096), (0.90, 0.162, 0.093), (1.0, 0.146, 0.090)]
    if det == "silhouette":
        vague = [vague[0], vague[-1]]
    h = Z - ep + 0.002
    nb = int(rg_.get("pieds") or 3)
    for i in range(nb):
        w = math.radians(90 + 360.0 * i / nb + (45 if nb == 4 else 0))
        ct, st = math.cos(w), math.sin(w)

        def pose(x, y, z, ct=ct, st=st):
            return rg.Point3d(cx + x * ct - z * st, cx + x * st + z * ct, y)
        m = bande([(q[1] * k, q[0] * h) for q in vague], [(q[2] * k, q[0] * h) for q in vague], -0.021, 0.021, pose)
        out.append((fil(m, "z", 1.0, 0.21 * i), PIED_FONCE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Pouf
# ----------------------------------------------------------------------------
def pouf(dims, reglages):
    """Bourrelets empilés sur un socle en retrait : rond, ou ovale à deux gros bourrelets."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    ovale = rg_.get("forme") == "ovale"
    A, B, Z = dims["A"], dims["B"], dims["ZZYZX"]
    R, droit = B / 2.0, max(0.0, (A - B) / 2.0)
    nb = 2 if ovale else 4
    socle, h = 0.036, (Z - 0.036) / nb
    m = {"silhouette": 4, "intermediaire": 6, "complet": 8}[det]
    pas = f["tour"] // 4 * 4

    def contour(d, z):                       # à la distance d du bord
        out = []
        for i in range(pas):
            w = 2 * math.pi * (i + 0.5) / pas
            out.append(rg.Point3d(A / 2.0 + (droit if math.cos(w) > 0 else -droit) + (R - d) * math.cos(w), R + (R - d) * math.sin(w), z))
        return out
    pr = [(0.036, 0.0), (0.034, socle + 0.004)]
    pli = 0.024
    for i in range(nb):
        z0 = socle + h * i
        fin = i == nb - 1
        for j in range(1 if i else 0, m + 1):
            t = -math.pi / 2 + math.pi * j / m
            e = pli if t < 0 or not fin else 0.46 * h           # dessus : arrondi plus long
            pr.append((e * (1 - max(0.0, math.cos(t)) ** 0.7), z0 + h / 2.0 + h / 2.0 * math.sin(t)))
    pr += [(R * 0.62, Z + 0.003)]
    x = grille_fermee([contour(d, z) for d, z in pr], rg.Point3d(A / 2.0, R, 0.0), rg.Point3d(A / 2.0, R, Z + 0.004))
    x.Unweld(math.radians(60), True)
    return [(x, VELOURS_TAUPE, "solid")]


# ----------------------------------------------------------------------------
# Outils : bloc mou à coutures, façade moulée
# ----------------------------------------------------------------------------
def bloc_mou(x0, x1, y0, y1, z0, z1, n, gonfle, creux, pose):
    """Bloc garni : six faces bombées de gonfle, dont les coutures s'affaissent de creux entre les coins.
    Donne le maillage et les huit coutures visibles (le dessus et les montants) ; jamais sous z0."""
    m = rg.Mesh()
    ind = {}

    def point(t):
        q = [2.0 * i / n - 1 for i in t]
        d = [0.0, 0.0, 0.0]
        for k in range(3):
            if abs(q[k]) == 1 and (k < 2 or q[k] > 0):          # le dessous reste plan
                a, b = q[(k + 1) % 3], q[(k + 2) % 3]
                fa, fb = 1 - a * a, 1 - b * b
                d[k] = q[k] * (gonfle * (fa * fb) ** 0.6 - (creux if k == 2 else 0.3 * creux) * (fa * b ** 4 + fb * a ** 4))
        return pose((x0 + x1) / 2.0 + q[0] * (x1 - x0) / 2.0 + d[0], (y0 + y1) / 2.0 + q[1] * (y1 - y0) / 2.0 + d[1],
                    max(z0, (z0 + z1) / 2.0 + q[2] * (z1 - z0) / 2.0 + d[2]))

    def som(t):
        if t not in ind:
            ind[t] = m.Vertices.Add(point(t))
        return ind[t]
    for k in range(3):
        for c in (0, n):
            for i in range(n):
                for j in range(n):
                    q = []
                    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        t = [0, 0, 0]
                        t[k], t[(k + 1) % 3], t[(k + 2) % 3] = c, a, b
                        q.append(som(tuple(t)))
                    m.Faces.AddFace(*(q if c else q[::-1]))
    m = _fini(m, souder=False)
    m.Unweld(math.radians(40), True)
    haut = [(i, 0, n) for i in range(n)] + [(n, i, n) for i in range(n)] + [(n - i, n, n) for i in range(n)] + [(0, n - i, n) for i in range(n)]
    coutures = [([point(t) for t in haut], True)]
    coutures += [([point((a, b, i)) for i in range(n + 1)], False) for a in (0, n) for b in (0, n)]
    return m, coutures


def facade(x0, x1, z0, z1, y, ep, prise, n):
    """Façade de tiroir d'épaisseur ep, face avant en y, prise moulée dans la masse : anneaux emboîtés
    (largeur, hauteur, relief vers l'avant), du plus grand au fond ; arche : la prise s'ouvre vers le bas."""
    cx, cz = (x0 + x1) / 2.0, (z0 + z1) / 2.0
    if not n:
        return bloc(x0, x1, y, y + ep, z0, z1, 0.0, 0)
    n = 6 if n > 2 else 3
    arche = prise.get("arche")
    an = [[rg.Point3d(a, q, b) for a, b, _u, _v in _rect(x0 + d, x1 - d, z0 + d, z1 - d, 0.0008, n)] for q, d in ((y + ep, 0.0), (y + 0.0015, 0.0), (y, 0.0005))]
    zp = cz + prise.get("dz", 0.0)
    for l, h, rel in prise["anneaux"]:
        ligne = []
        for a, b, _u, _v in _rect(cx - l / 2.0, cx + l / 2.0, zp - h / 2.0, zp + h / 2.0, h / 2.0 - 0.0005, n):
            w = 1.0
            if arche:
                if b < zp:
                    b = zp - (zp - b) * 0.10
                w = max(0.0, min(1.0, (b - zp) / (h * 0.16)))
                w = w * w * (3 - 2 * w)
            ligne.append(rg.Point3d(a, y - rel * (w if rel > 0 else 1.0), b))
        an.append(ligne)
    m = grille_fermee(an, rg.Point3d(cx, y + ep, cz), rg.Point3d(cx, y - prise["anneaux"][-1][2], zp))
    m.Unweld(math.radians(38), True)
    return m


# ----------------------------------------------------------------------------
# Méridienne
# ----------------------------------------------------------------------------
def meridienne(dims, reglages):
    """Assise profonde posée au sol, dossier au fond et un seul accoudoir, assemblés en coupe d'onglet ;
    l'accoudoir file sur 1,08 m depuis l'arrière ; passepoils saillants aux arêtes."""
    rg_ = reglages or {}
    det, _f = _finesse(rg_)
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    droite = rg_.get("cote") == "droite"
    n = {"silhouette": 2, "intermediaire": 6, "complet": 12}[det]
    out = []

    def poser(x, y, z):
        return rg.Point3d(A - x if droite else x, y, z)

    def garnir(x0, x1, y0, y1, z0, z1, gonfle, creux, pose=poser):
        m, coutures = bloc_mou(x0, x1, y0, y1, z0, z1, n, gonfle, creux, pose)
        out.append((m, LIN, "solid"))
        if det == "complet":
            for l, ferme in coutures:
                out.append((tube(l, 0.0050, 5, ferme), LIN, "solid"))
    ep, long_ = 0.300, 1.080

    def dossier(x, y, z):                    # bout gauche coupé d'onglet
        c = max(0.0, min(ep, B - y))
        return poser(c + x * (A - c) / A, y, z)

    def accoudoir(x, y, z):                  # bout arrière coupé d'onglet
        y0 = B - long_
        return poser(x, y0 + (y - y0) * (long_ - max(0.0, min(ep, x))) / long_, z)
    garnir(0.006, A - 0.006, 0.006, B - 0.006, 0.0, 0.420, 0.020, 0.028)
    garnir(0.0, A - 0.016, B - ep, B - 0.010, 0.385, H, 0.016, 0.026, dossier)
    garnir(0.016, ep, B - long_, B, 0.385, H, 0.016, 0.022, accoudoir)
    return out


# ----------------------------------------------------------------------------
# Canapé capitonné
# ----------------------------------------------------------------------------
def largeur_capitonne(places):
    return 0.52 + 0.58 * int(places)


def canape_capitonne(dims, reglages):
    """Dossier et accoudoirs d'un seul tenant, à la même hauteur, roulés vers l'extérieur et capitonnés
    en losanges ; coussins d'assise plats, pieds tournés."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    n, c = NIVEAU[det], f["cotes"]
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    places = int(rg_.get("nb_places") or 3)
    out = []
    # ligne extérieure en plan, de l'avant gauche à l'avant droit, coins arrondis
    R = 0.285
    droit, quart = B - R, math.pi / 2 * R
    total = 2 * droit + 2 * quart + (A - 2 * R)

    def ligne(u):                            # point et normale vers l'intérieur
        u = max(0.0, min(total, u))
        if u > total / 2.0:
            x, y, nx, ny = ligne(total - u)
            return A - x, y, -nx, ny
        if u <= droit:
            return 0.0, u, 1.0, 0.0
        if u <= droit + quart:
            w = (u - droit) / R
            return R - R * math.cos(w), droit + R * math.sin(w), math.cos(w), -math.sin(w)
        return R + u - droit - quart, B, 0.0, -1.0

    # section : (vers l'intérieur, hauteur), du bas extérieur au bas intérieur
    rr = 0.112
    zc = H - rr
    debut = math.radians(212)
    fixe = [(0.050, 0.085), (0.050, 0.30), (0.045, zc + rr * math.sin(debut) - 0.02)]
    nr = {"silhouette": 3, "intermediaire": 4, "complet": 5}[det]
    a1 = math.radians(120)
    roule = [(rr + rr * math.cos(debut + (a1 - debut) * i / float(nr)), zc + rr * math.sin(debut + (a1 - debut) * i / float(nr))) for i in range(nr)]
    # partie capitonnée : du dessus du roulé jusqu'au bas du dossier intérieur
    a2 = math.radians(-8)
    arc, pente = rr * (a1 - a2), 0.235
    pas_q = 0.118

    def devant(t):                           # longueur depuis le dessus -> section et normale
        if t <= arc:
            w = a1 - t / rr
            return rr + rr * math.cos(w), zc + rr * math.sin(w), math.cos(w), math.sin(w)
        k = (t - arc) / pente
        return rr + rr * math.cos(a2) + 0.030 * k, zc + rr * math.sin(a2) - pente * k, 0.99, 0.13
    long_ = arc + pente
    div_p, div_q = {"silhouette": (0, 0), "intermediaire": (4, 2), "complet": (6, 3)}[det]
    if div_p:
        ts = [pas_q * j / float(div_q) for j in range(int(long_ / pas_q * div_q) + 1)]
    else:
        ts = [0.0, arc * 0.5, arc, long_]
    if long_ - ts[-1] > 0.012:
        ts.append(long_)
    # capitons : un nombre entier de losanges, symétrique
    cols = int(round(total / 0.170))
    pc = total / cols
    if div_p:
        us = [pc * i / float(div_p) for i in range(cols * div_p + 1)]
    else:
        us = [0.0, droit] + [droit + quart * i / 3.0 for i in (1, 2, 3)]
        us = us + [total - u for u in us[::-1]]
    # q = 0,5 au premier rang de boutons, deux rangs et demi plus bas on s'arrête
    rangs = 3

    def capiton(u, t):
        if not div_p:
            return 0.0
        p, q = u / pc, t / pas_q - 1.0 / 3 if div_q == 3 else t / pas_q - 0.5
        pad = (abs(math.sin(math.pi * (p + 0.5 * q))) * abs(math.sin(math.pi * (p - 0.5 * q)))) ** 0.55
        w = max(0.0, min(1.0, 1 + q / 0.4)) * max(0.0, min(1.0, 1 + (rangs - 0.6 - q) / 0.4))
        w *= max(0.0, min(1.0, min(u, total - u) / 0.05))
        return 0.044 * (pad * w + 0.70 * (1 - w)) - 0.030
    an = []
    for u in us:
        x, y, nx, ny = ligne(u)
        sec = fixe + roule
        pts = [(a, z) for a, z in sec]
        for t in ts:
            a, z, na, nz = devant(t)
            d = capiton(u, t)
            pts.append((a + na * d, z + nz * d))
        pts.append((0.262, 0.085))
        an.append([rg.Point3d(x + nx * a, y + ny * a, z) for a, z in pts])

    def pole(u):
        x, y, nx, ny = ligne(u)
        return rg.Point3d(x + nx * 0.13, y + ny * 0.13, 0.50)
    m = grille_fermee(an, pole(0.0), pole(total))
    m.Unweld(math.radians(62), True)
    out.append((m, CUIR, "solid"))
    if div_p:                                # boutons, au croisement des plis
        q0 = 1.0 / 3 if div_q == 3 else 0.5
        for k in range(rangs):
            t = (k + q0) * pas_q
            for i in range(cols + 1):
                u = pc * (i + (0.5 if k % 2 else 0.0))
                if u < 0.06 or u > total - 0.06:
                    continue
                x, y, nx, ny = ligne(u)
                a, z, na, nz = devant(t)
                p0 = rg.Point3d(x + nx * (a - na * 0.032), y + ny * (a - na * 0.032), z - nz * 0.032)
                p1 = rg.Point3d(x + nx * (a - na * 0.023), y + ny * (a - na * 0.023), z - nz * 0.023)
                out.append((tube([p0, p1], [0.0105, 0.0080], 6 if det == "complet" else 5), CUIR, "solid"))
    if det == "complet":                     # passepoil du devant des accoudoirs
        for l in (an[0], an[-1]):
            out.append((tube(l, 0.0038, 5, True), CUIR, "solid"))

    # ceinture et coussins
    ar = 0.012 if n else 0.0
    xi = 0.235
    out.append((bloc(xi, A - xi, 0.020, B - 0.20, 0.085, 0.300, ar, min(n, 2)), CUIR, "solid"))
    nc = {"silhouette": 3, "intermediaire": 8, "complet": 11}[det]
    L = (A - 2 * xi - 0.012) / places
    for i in range(places):
        xm = xi + 0.006 + (i + 0.5) * L
        ng = {"silhouette": 2, "intermediaire": 4, "complet": 5}[det]
        out.append((galet(L / 2.0 - 0.001, 0.335, 0.078, 9.0, 3.6, ng, lambda x, y, z, xm=xm: rg.Point3d(xm + x, 0.338 + y, 0.372 + z)), CUIR, "solid"))
        if det == "complet":
            for dz in (-0.030, 0.030):
                l = []
                for j in range(24):
                    w = 2 * math.pi * j / 24
                    u, v = math.cos(w), math.sin(w)
                    k = 1.0 / (abs(u) ** 9 + abs(v) ** 9) ** (1 / 9.0)
                    l.append(rg.Point3d(xm + (L / 2.0 - 0.0035) * u * k, 0.338 + 0.3325 * v * k, 0.372 + dz))
                out.append((tube(l, 0.0030, 5, True), CUIR, "solid"))
    # pieds tournés
    pr = [(0, 0.0), (0.020, 0.0), (0.026, 0.012), (0.034, 0.045), (0.030, 0.066), (0.036, 0.076), (0.036, 0.087), (0, 0.087)]
    if det == "silhouette":
        pr = [(0, 0.0), (0.022, 0.0), (0.036, 0.087), (0, 0.087)]
    xs = [0.13, A - 0.13] + ([A / 2.0] if places > 2 else [])
    for x in xs:
        for y in (0.075, B - 0.13):
            out.append((tour(x, y, pr, max(8, f["tour"] // 4), 50), PIED_FONCE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Chevet
# ----------------------------------------------------------------------------
def chevet(dims, reglages):
    """Deux joues jusqu'au sol, deux tiroirs suspendus entre elles, prises ovales moulées."""
    det, _f = _finesse(reglages)
    n = NIVEAU[det]
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    ej, ar = 0.022, 0.0015 if n else 0.0
    out = []
    for x in (0.0, A - ej):                  # joue à coin avant abattu
        prof = [(0.0, 0.0), (0.0, H - 0.014), (0.016, H)]
        dos = [(B, 0.0), (B, H - 0.014), (B, H)]
        out.append((bande([(p, z) for p, z in prof], [(p, z) for p, z in dos], x, x + ej, lambda a, b, c: rg.Point3d(c, a, b)), LAQUE_CREME, "solid"))
    zb, zh, yf = H - 0.330, H - 0.032, 0.006
    out.append((bloc(ej - 0.0005, A - ej + 0.0005, yf + 0.022, B - 0.004, zb, zh, ar, min(n, 2)), LAQUE_CREME, "solid"))
    l, h = A - 2 * ej - 0.004, (zh - zb) / 2.0
    prise = {"anneaux": [(l - 0.030, 0.110, 0.0), (l - 0.036, 0.104, 0.0), (l - 0.050, 0.088, 0.008), (l - 0.064, 0.075, 0.0125), (l - 0.074, 0.066, 0.0085), (l - 0.080, 0.060, -0.011), (l - 0.084, 0.056, -0.011)]}
    for i in range(2):
        z0 = zb + i * h
        out.append((facade(ej + 0.002, A - ej - 0.002, z0 + 0.0015, z0 + h - 0.0015, yf, 0.020, prise, n), LAQUE_CREME, "solid"))
    return out


# ----------------------------------------------------------------------------
# Bureau
# ----------------------------------------------------------------------------
def bureau(dims, reglages):
    """Plateau gainé sur un cadre de tube à quatre pieds, sabots de bois, caisson à tiroirs suspendu."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    n, c = NIVEAU[det], f["cotes"]
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    r = 0.0110
    out = []

    def inox(l):
        out.append((tube(_pts(l), r, c), INOX, "solid"))
    e = 0.006 if n else 0.0
    out.append((bloc(0.018, A - 0.018, 0.0, B, H - 0.050, H, 0.010 if n else 0.0, n, 0.020 if n else None), CUIR_NOIR, "solid"))
    for y in (0.034, B - 0.034):             # deux arceaux, l'angle cintré embrasse le bout du plateau
        inox(ligne_cintree([((r, y, 0.045), 0, 0), ((r, y, H - 0.016), 0.060, 0.6), ((A - r, y, H - 0.016), 0.060, 0.6), ((A - r, y, 0.045), 0, 0)], min(60, f["lin"])))
        for x in (r, A - r):
            out.append((tube(_pts([(x, y, 0.0), (x, y, 0.047)]), r + 0.0004, c), CHENE_CLAIR, "solid"))
    for x in (r, A - r):
        out.append((tube(_pts([(x, 0.034, 0.215), (x, B - 0.034, 0.215)]), 0.0075, c), INOX, "solid"))
    out.append((tube(_pts([(r, B * 0.62, 0.215), (A - r, B * 0.62, 0.215)]), 0.0075, c), INOX, "solid"))

    ou = rg_.get("caisson") or "gauche"
    if ou != "sans":
        l, z0, z1, y0, y1 = 0.330, 0.125, 0.605, 0.040, 0.450
        x0 = 0.050 if ou == "gauche" else A - 0.050 - l
        x1 = x0 + l
        ep = 0.014
        a = 0.0015 if n else 0.0
        q = min(n, 2)
        for u0, u1, w0, w1, sens in ((x0, x1, z1 - ep, z1, 0), (x0, x1, z0, z0 + ep, 0), (x0, x0 + ep, z0 + ep - 0.0005, z1 - ep + 0.0005, "z"), (x1 - ep, x1, z0 + ep - 0.0005, z1 - ep + 0.0005, "z")):
            out.append((fil(bloc(u0, u1, y0, y1, w0, w1, a, q), sens, 1.0, w0 + u0), CHENE_CLAIR, "solid"))
        out.append((fil(bloc(x0 + ep - 0.001, x1 - ep + 0.001, y0 + 0.022, y1 - 0.004, z0 + ep - 0.001, z1 - ep + 0.001, 0.0, 0), 0), CHENE_CLAIR, "solid"))
        hs = [0.115, 0.098, 0.059, 0.059, 0.059, 0.059]
        k = (z1 - z0 - 2 * ep) / sum(hs)
        z = z0 + ep
        prise = {"anneaux": [(0.076, 0.0205, 0.0), (0.074, 0.0185, 0.0), (0.071, 0.0155, -0.009), (0.069, 0.0135, -0.009)], "dz": 0.006}
        for i, h in enumerate(hs):
            m = facade(x0 + ep + 0.001, x1 - ep - 0.001, z + 0.001, z + h * k - 0.001, y0 + 0.004, 0.016, prise, n)
            out.append((fil(m, 0, 1.0, 0.17 * i), CHENE_CLAIR, "solid"))
            z += h * k
        for x in (x0 + 0.045, x1 - 0.045):
            for y in (y0 + 0.050, y1 - 0.050):
                out.append((tube(_pts([(x, y, z1 - 0.002), (x, y, H - 0.045)]), 0.0080, c), INOX, "solid"))
    return out


# ----------------------------------------------------------------------------
# Console
# ----------------------------------------------------------------------------
def console(dims, reglages):
    """Plateau étroit arrondi à un bout, porté par un fût oblong et par un panneau plein."""
    det, f = _finesse(reglages)
    n = NIVEAU[det]
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    ep, a = 0.030, 0.003 if n else 0.0
    pas = {"silhouette": 6, "intermediaire": 16, "complet": 28}[det]

    def dalle(x0, x1, y0, y1, z0, z1, ch):
        """Dalle dont le bout x0 est en demi-cercle, arêtes abattues de ch."""
        R = (y1 - y0) / 2.0
        an = []
        for d, z in (((ch, z0), (0.0, z0 + ch), (0.0, z1 - ch), (ch, z1)) if ch else ((0.0, z0), (0.0, z1))):
            l = [rg.Point3d(x1 - d, y1 - d, z)]
            for i in range(pas + 1):
                w = math.pi / 2 + math.pi * i / pas
                l.append(rg.Point3d(x0 + R + (R - d) * math.cos(w), (y0 + y1) / 2.0 + (R - d) * math.sin(w), z))
            an.append(l + [rg.Point3d(x1 - d, y0 + d, z)])
        m = grille_fermee(an, rg.Point3d((x0 + x1) / 2.0, (y0 + y1) / 2.0, z0), rg.Point3d((x0 + x1) / 2.0, (y0 + y1) / 2.0, z1))
        m.Unweld(math.radians(28), True)
        return m
    out = [(fil(dalle(0.0, A, 0.0, B, H - ep, H, a), 0), PIED_FONCE, "solid")]
    out.append((fil(dalle(0.030, A - 0.030, 0.030, B - 0.030, H - ep - 0.022, H - ep + 0.001, 0.0), 0, 1.0, 0.3), PIED_FONCE, "solid"))
    out.append((fil(bloc(A - 0.032, A - 0.002, 0.004, B - 0.004, 0.0, H - ep + 0.001, a / 2.0, min(n, 2)), "z", 1.0, 0.4), PIED_FONCE, "solid"))
    # fût : section oblongue, les deux faces longues planes
    lx, ly = 0.105, B / 2.0 - 0.032
    an = []
    m = pas // 2 * 2
    for z in (0.0, H - ep - 0.021):
        l = []
        for s in (1, -1):
            for i in range(m + 1):
                w = (0 if s > 0 else math.pi) + math.pi * i / m
                l.append(rg.Point3d(0.170 + lx * math.cos(w), B / 2.0 + s * (ly - lx) + lx * math.sin(w), z))
        an.append(l)
    fut = grille_fermee(an, rg.Point3d(0.170, B / 2.0, 0.0), rg.Point3d(0.170, B / 2.0, H - ep - 0.021))
    fut.Unweld(math.radians(35), True)
    out.append((fil(fut, "z", 1.0, 0.7), PIED_FONCE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Commode
# ----------------------------------------------------------------------------
TIROIR_COMMODE = 0.157


def commode(dims, reglages):
    """Tiroirs superposés laqués sur un socle, prises en arche moulées dans la façade."""
    det, _f = _finesse(reglages)
    n = NIVEAU[det]
    A, B = dims["A"], dims["B"]
    nb = int((reglages or {}).get("tiroirs") or 3)
    zs = 0.039
    H = zs + nb * TIROIR_COMMODE
    ar = 0.002 if n else 0.0
    out = [(bloc(0.0, A, 0.021, B, 0.0, H, ar, min(n, 2)), LAQUE_ORANGE, "solid"),
           (bloc(0.0, A, 0.002, 0.030, 0.0, zs - 0.004, ar, min(n, 2)), LAQUE_ORANGE, "solid")]
    k = min(1.0, A / 0.45)
    prise = {"arche": True, "dz": -0.024, "anneaux": [(0.216 * k, 0.140, 0.0), (0.208 * k, 0.134, 0.0), (0.182 * k, 0.116, 0.006), (0.160 * k, 0.099, 0.0195), (0.150 * k, 0.090, 0.0225),
                                                      (0.134 * k, 0.076, 0.0205), (0.124 * k, 0.068, -0.003), (0.120 * k, 0.064, -0.003)]}
    for i in range(nb):
        z0 = zs + i * TIROIR_COMMODE
        out.append((facade(0.001, A - 0.001, z0, z0 + TIROIR_COMMODE - 0.004, 0.0, 0.019, prise, n), LAQUE_ORANGE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Banc de lit
# ----------------------------------------------------------------------------
def banc_lit(dims, reglages):
    """Banc entièrement garni, à larges canaux verticaux qui passent par-dessus l'assise ; pieds bas."""
    det, f = _finesse(reglages)
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    z0 = 0.032
    nl = max(3, int(round(A / 0.171)))
    pas = A / nl
    par = {"silhouette": 2, "intermediaire": 6, "complet": 10}[det]
    na = {"silhouette": 2, "intermediaire": 4, "complet": 6}[det]

    def section(x, d):                       # rectangle à coins ronds, réduit de d
        out = []
        y0, y1, b, h = d, B - d, z0 + min(d, 0.030), H - d
        for cy, cz, rr, a0 in ((y1, h, 0.075, 0.0), (y0, h, 0.075, 90.0), (y0, b, 0.030, 180.0), (y1, b, 0.030, 270.0)):
            c = cy - rr if cy == y1 else cy + rr
            e = cz - rr if cz == h else cz + rr
            for i in range(na + 1):
                w = math.radians(a0 + 90.0 * i / na)
                out.append(rg.Point3d(x, c + rr * math.cos(w), e + rr * math.sin(w)))
        return out
    an = [section(0.0, 0.130), section(0.0, 0.062)]
    for i in range(nl):
        for j in range(par + 1):
            if i and not j:
                continue
            t = 0.5 - 0.5 * math.cos(math.pi * j / par)          # plus serré près des coutures
            creux = 0.062 if (i == 0 and t < 0.5) or (i == nl - 1 and t > 0.5) else 0.026
            q = abs(2 * t - 1)
            d = creux * (1 - math.sqrt(max(0.0, 1 - q ** 2.6)))
            if (i, j) in ((0, 0), (nl - 1, par)):
                continue
            an.append(section((i + t) * pas, d))
    an += [section(A, 0.062), section(A, 0.130)]
    m = grille_fermee(an, rg.Point3d(0.0, B / 2.0, 0.25), rg.Point3d(A, B / 2.0, 0.25))
    m.Unweld(math.radians(62), True)
    out = [(m, TOILE_ECRUE, "solid")]
    for x in (0.115, A - 0.115):
        for y in (0.095, B - 0.095):
            out.append((tour(x, y, [(0, 0.0), (0.030, 0.0), (0.034, 0.004), (0.034, 0.045), (0, 0.045)], max(8, f["tour"] // 2), 50), PIED_FONCE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Applique
# ----------------------------------------------------------------------------
def applique(dims, reglages):
    """Le mur est au fond (y = profondeur), le bas de la pièce à z = 0.
    bras : tube en double crosse et abat-jour conique ; demi-globe : verre opale sur platine."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    cx = A / 2.0
    out = []
    pas = f["tour"]
    if rg_.get("forme") == "demi-globe":
        n = {"silhouette": 4, "intermediaire": 10, "complet": 16}[det]

        def rond(profil, arete):             # révolution d'axe Y : (rayon, distance au mur)
            an = [[rg.Point3d(cx + q * math.cos(2 * math.pi * j / pas), B - d, H / 2.0 + q * math.sin(2 * math.pi * j / pas))
                   for j in range(pas)] for q, d in profil[1:-1]]
            m = grille_fermee(an, rg.Point3d(cx, B - profil[0][1], H / 2.0), rg.Point3d(cx, B - profil[-1][1], H / 2.0))
            m.Unweld(math.radians(arete), True)
            return m
        R, ep = A / 2.0, 0.016
        out.append((rond([(0, 0.0), (R - 0.001, 0.0), (R, 0.001), (R, ep - 0.002), (R - 0.002, ep), (0, ep)], 40), LAITON, "solid"))
        Rg, h = R - 0.008, B - ep
        pr = [(0, ep - 0.002), (Rg, ep - 0.002)]
        pr += [(Rg * math.cos(math.pi / 2 * i / n), ep + h * math.sin(math.pi / 2 * i / n)) for i in range(n)] + [(0, ep + h)]
        out.append((rond(pr, 60), OPALE, "solid"))
        return out

    k = H / 1.0
    r, R = 0.0062, 0.0600
    y0 = B - r                               # bout haut, contre le mur
    y1 = y0 - 2 * R                          # montant
    y2 = y1 - 0.114                          # crosse basse, dans l'axe du bas de l'abat-jour
    nb = {"silhouette": 4, "intermediaire": 10, "complet": 16}[det]
    zs0, zs1 = 0.150 * k, 0.880 * k
    l = [(cx, y0, 0.834 * k), (cx, y0, H - r - R)]
    l += [(cx, y0 - R + R * math.cos(math.pi * i / nb), H - r - R + R * math.sin(math.pi * i / nb)) for i in range(1, nb + 1)]
    q = (y1 - y2) / 2.0
    l += [(cx, y1, r + q + (H - 2 * r - R - q) * t) for t in (0.75, 0.5, 0.25, 0.0)]
    l += [(cx, y1 - q + q * math.cos(math.pi * i / nb), r + q - q * math.sin(math.pi * i / nb)) for i in range(1, nb + 1)]
    l += [(cx, y2, zs0 + 0.04), (cx, y2, zs0 + 0.10)]
    out.append((tube(_pts(l), r, f["cotes"]), ACIER_NOIR, "solid"))
    zm = 0.240 * k                           # attache murale
    out.append((bloc(cx - 0.030, cx + 0.030, B - 0.030, B, zm - 0.031, zm + 0.031, 0.002 if NIVEAU[det] else 0.0, min(NIVEAU[det], 2)), ACIER_NOIR, "solid"))
    out.append((tube(_pts([(cx, B - 0.028, zm), (cx, y1, zm)]), 0.0050, f["cotes"]), ACIER_NOIR, "solid"))

    # abat-jour : cône oblique, sa génératrice arrière longe le montant
    Rb, Rh = 0.110, 0.0635
    ya = y1 - r - 0.0015

    def rang(t, dr):
        q, z = Rb + (Rh - Rb) * t, zs0 + (zs1 - zs0) * t
        return [rg.Point3d(cx + (q - dr) * math.cos(2 * math.pi * j / pas), ya - q + (q - dr) * math.sin(2 * math.pi * j / pas), z) for j in range(pas)]
    m = grille_fermee([rang(0.0, 0.0), rang(1.0, 0.0), rang(1.0, 0.0015), rang(0.0, 0.0015)])
    m.Unweld(math.radians(35), True)
    out.append((m, TOILE_ECRUE, "solid"))
    if det != "silhouette":
        out.append((tube(_pts([(cx, y2, zs0 + 0.095), (cx, y2, zs0 + 0.150)]), 0.016, f["cotes"]), ACIER_NOIR, "solid"))
        out.append((_boule(cx, y2, zs0 + 0.190, 0.040, max(6, f["cotes"] // 2)), OPALE, "solid"))
        for z, q, yy in ((zs0 + 0.001, Rb, ya - Rb), (zs1 - 0.001, Rh, ya - Rh)):      # ourlets
            out.append((anneau(cx, yy, z, q - 0.0006, 0.0018, 5, pas), TOILE_ECRUE, "solid"))
    return out


def _boule(cx, cy, cz, R, n):
    pr = [(0, cz - R)] + [(R * math.sin(math.pi * i / n), cz - R * math.cos(math.pi * i / n)) for i in range(1, n)] + [(0, cz + R)]
    return tour(cx, cy, pr, 2 * n)


# ----------------------------------------------------------------------------
# Mobilier de terrasse en teck : chaise, bain de soleil
# ----------------------------------------------------------------------------
def chaise_terrasse(dims, reglages):
    """Bois massif : pieds avant à l'extérieur de l'assise, lattes d'assise creusées, trois lattes de
    dossier cintrées entre deux montants couchés vers l'arrière."""
    rg_ = reglages or {}
    det, _f = _finesse(rg_)
    n = min(NIVEAU[det], 2)
    A, B, H = dims["A"], dims["B"], dims["ZZYZX"]
    bras = _accoudoirs(rg_)
    p, zs = 0.036, 0.450
    ar = 0.004 if n else 0.0
    nx = {"silhouette": 3, "intermediaire": 8, "complet": 14}[det]
    out = []

    def bois(m):
        out.append((m, TECK, "solid"))
    zp = 0.647 if bras else zs
    for x in (0.0, A - p):
        bois(bloc(x, x + p, 0.0, p, 0.0, zp, ar, n))
    # montants arrière, couchés au-dessus de l'assise
    demi = 0.250
    yb, fuite = B - 0.075 - 0.034, 0.075

    def recul(z):
        return fuite * max(0.0, (z - 0.40) / (H - 0.40)) ** 1.15
    cx = A / 2.0
    for x in (cx - demi, cx + demi - 0.030):
        bois(bloc(x, x + 0.030, yb, yb + 0.034, 0.0, H, ar, n, None, lambda a, b, c: rg.Point3d(a, b + recul(c), c), {"silhouette": 3, "intermediaire": 6, "complet": 10}[det]))
    # traverse avant, dessous en arc
    def avant(x, y, z):
        t = 2 * (x - cx) / (A - 2 * p)
        return rg.Point3d(x, y, z + (0.012 * (1 - t * t) if z < zs - 0.03 else 0.0))
    bois(_poutre(p - 0.004, A - p + 0.004, 0.0115, zs - 0.066, zs - 0.004, nx, lambda x, y, z: avant(x, y + 0.017, z)))
    bois(_poutre(cx - demi + 0.028, cx + demi - 0.028, 0.0110, zs - 0.060, zs - 0.012, 2, lambda x, y, z: rg.Point3d(x, y + yb + 0.017, z)))
    # assise : deux longerons, lattes creusées
    xa = 0.222
    for x in (cx - xa, cx + xa - 0.040):
        bois(bloc(x, x + 0.040, 0.026, yb + 0.004, zs - 0.034, zs, ar, n))

    def creux(x, y, z, y0):
        t = (x - cx) / (xa - 0.04)
        return rg.Point3d(x, y0 + y, z - 0.013 * max(0.0, 1 - t * t))
    nb = 9
    pas = (yb - 0.004 - 0.034) / nb
    for i in range(nb):
        y0 = 0.034 + (i + 0.5) * pas
        bois(_poutre(cx - xa + 0.032, cx + xa - 0.032, pas / 2.0 - 0.0045, zs - 0.020, zs - 0.0005, nx, lambda x, y, z, y0=y0: creux(x, y, z, y0)))
    # dossier
    for i in range(3):
        z0 = H - 0.024 - 0.037 - i * 0.0665

        def cintre(x, y, z):
            t = (x - cx) / (demi - 0.03)
            return rg.Point3d(x, yb + 0.012 + recul(z) + y + 0.020 * max(0.0, 1 - t * t), z)
        bois(_poutre(cx - demi + 0.022, cx + demi - 0.022, 0.0085, z0, z0 + 0.037, nx, cintre))
    if bras:
        for s in (-1, 1):
            xf, xr = cx + s * (A / 2.0 - p / 2.0), cx + s * (demi - 0.012)

            def accoudoir(x, y, z, s=s, xf=xf, xr=xr):
                t = max(0.0, min(1.0, x / (yb + 0.030)))
                large = 0.030 - 0.007 * min(1.0, t / 0.35)
                xm = xf + (xr - xf) * t ** 1.3
                return rg.Point3d(max(0.0, min(A, xm + y / 0.030 * large)), x, z)
            bois(_poutre(-0.002, yb + 0.040, 0.030, 0.640, 0.664, nx, accoudoir))
    return out


def bain_soleil(dims, reglages):
    """Cadre bas en bois massif, deux panneaux de lattes ; le second se relève ; deux roues au pied arrière."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    n = min(NIVEAU[det], 2)
    A, H0 = dims["A"], 0.300
    ang = math.radians(float(rg_.get("inclinaison") or 0))
    ar = 0.004 if n else 0.0
    out = []

    def bois(m):
        out.append((m, TECK, "solid"))
    # pieds : à l'avant jusqu'au sol, à l'arrière jusqu'à l'axe des roues
    L, xp, p = 1.250, 0.050, 0.055
    zt = 0.268
    ya, za, R = 1.208, 0.094, 0.094
    for x in (xp, A - xp - p):
        bois(bloc(x, x + p, 0.0, p, 0.0, zt, ar * 2, n))
        bois(bloc(x, x + p, L - p - 0.014, L - 0.014, za - 0.024, zt, ar * 2, n))
        xi = x + 0.012
        bois(bloc(xi, xi + 0.030, p - 0.004, L - p - 0.010, 0.208, 0.262, ar, n))
    for y in (0.012, L - p - 0.002):
        bois(bloc(xp + p - 0.004, A - xp - p + 0.004, y, y + 0.030, 0.205, 0.262, ar, n))
    # panneaux
    x0, x1, ep, bord = 0.100, A - 0.100, 0.028, 0.080
    charn = 0.602

    def panneau(y0, y1, pose):
        for a, b, c, d in ((x0, x0 + bord, y0, y1), (x1 - bord, x1, y0, y1), (x0 + bord - 0.0005, x1 - bord + 0.0005, y0, y0 + bord), (x0 + bord - 0.0005, x1 - bord + 0.0005, y1 - bord, y1)):
            bois(bloc(a, b, c, d, H0 - ep, H0, 0.0022 if n else 0.0, n, None, pose))
        nb = 8
        pas = (y1 - y0 - 2 * bord) / nb
        for i in range(nb):
            y = y0 + bord + (i + 0.5) * pas
            bois(bloc(x0 + bord - 0.008, x1 - bord + 0.008, y - pas / 2.0 + 0.0085, y + pas / 2.0 - 0.0085, H0 - ep + 0.004, H0 - 0.002, 0.0022 if n else 0.0, n, None, pose))
    droit = lambda x, y, z: rg.Point3d(x, y, z)
    c, s = math.cos(ang), math.sin(ang)

    def leve(x, y, z):                       # tourne autour de l'arête haute du panneau d'assise
        u, w = y - charn, z - H0
        return rg.Point3d(x, charn + u * c - w * s, H0 + u * s + w * c)
    panneau(0.0, charn - 0.003, droit)
    panneau(charn, L, leve)
    if ang > 0.01:                           # béquille : deux montants et sa traverse
        u = 0.36
        haut = leve(0.0, charn + u, H0 - ep - 0.006)
        bas = rg.Point3d(0.0, min(L - 0.10, haut.Y + 0.10 + 0.16 * c), 0.246)
        for x in (x0 + 0.030, x1 - 0.030):
            bois(tube(_pts([(x, haut.Y, haut.Z), (x, bas.Y, bas.Z)]), 0.0115, 4 if det == "silhouette" else 8))
        bois(tube(_pts([(xp + 0.030, bas.Y, bas.Z), (A - xp - 0.030, bas.Y, bas.Z)]), 0.0115, 4 if det == "silhouette" else 8))
    # roues
    pas = f["tour"]

    def roue(profil, mat):                   # révolution d'axe X
        an = [[rg.Point3d(x, ya + q * math.cos(2 * math.pi * j / pas), za + q * math.sin(2 * math.pi * j / pas)) for j in range(pas)] for q, x in profil[1:-1]]
        m = grille_fermee(an, rg.Point3d(profil[0][1], ya, za), rg.Point3d(profil[-1][1], ya, za))
        m.Unweld(math.radians(35), True)
        out.append((m, mat, "solid"))
    for a, b in ((0.0, 0.040), (A - 0.040, A)):
        roue([(0, a + 0.006), (R - 0.022, a + 0.006), (R - 0.020, a), (R - 0.005, a), (R, a + 0.005), (R, b - 0.005), (R - 0.005, b), (R - 0.020, b), (R - 0.022, b - 0.006), (0, b - 0.006)], CAOUTCHOUC)
    out.append((tube(_pts([(0.001, ya, za), (A - 0.001, ya, za)]), 0.009, f["cotes"]), INOX, "solid"))
    return out


# ----------------------------------------------------------------------------
# Parasol
# ----------------------------------------------------------------------------
def parasol(dims, reglages):
    """Toile à huit pans, galbée jusqu'à une pointe, bordée de lambrequins ; mât central en bois, ou
    mât déporté en acier dont le bras passe au-dessus de la toile."""
    rg_ = reglages or {}
    det, f = _finesse(rg_)
    D, H = dims["A"], dims["ZZYZX"]
    deporte = rg_.get("mat") == "deporte"
    c, k = f["cotes"], D / 2.0
    pans = 8
    par = {"silhouette": 1, "intermediaire": 4, "complet": 6}[det]
    cx = cy = D / 2.0
    zt = H - (0.200 if deporte else 0.025)   # pointe de la toile
    # galbe (rayon / R, descente sous la pointe / R)
    cles = [(0.018, 0.0), (0.040, 0.085), (0.085, 0.150), (0.165, 0.215), (0.300, 0.290), (0.460, 0.365), (0.640, 0.450), (0.820, 0.545), (1.0, 0.655)]
    if det == "silhouette":
        cles = [cles[i] for i in (0, 2, 4, 6, 8)]
    elif det == "complet":
        g = []
        for i in range(len(cles) - 1):       # Catmull-Rom, un point de plus par intervalle
            a, b, d, e = cles[max(0, i - 1)], cles[i], cles[i + 1], cles[min(len(cles) - 1, i + 2)]
            g += [b, tuple((-a[q] + 9 * b[q] + 9 * d[q] - e[q]) / 16.0 for q in (0, 1))]
        cles = g + [cles[-1]]
    R = k

    def point(j, q, h, dr=0.0):              # j : rang autour, en sous-pans ; baleine tous les par
        w = 2 * math.pi * j / float(pans * par)
        v = (j % par) / float(par)           # place dans le pan
        a = math.pi / pans
        corde = math.cos(a) / math.cos((2 * v - 1) * a) if v else 1.0
        creux = 0.018 * R * 4 * v * (1 - v) * min(1.0, q / 0.5)
        rr = R * q * corde - dr
        return rg.Point3d(cx + rr * math.cos(w), cy + rr * math.sin(w), zt - h * R - creux - dr)
    ep = 0.0025
    nj = pans * par
    ext = [[point(j, q, h) for j in range(nj)] for q, h in cles]
    inte = [[point(j, max(q, 0.0125 / R + 0.004), h, ep) for j in range(nj)] for q, h in cles]
    m = grille_fermee(ext + inte[::-1])
    m.Unweld(math.radians(24), True)
    out = [(m, TOILE_SABLE, "solid")]
    # lambrequins : un par pan, coins du bas arrondis, fente entre deux
    nv = {"silhouette": 2, "intermediaire": 8, "complet": 14}[det]
    hl = 0.165 * R
    qb, hb = cles[-1]
    for i in range(pans):
        w0, w1 = 2 * math.pi * i / pans, 2 * math.pi * (i + 1) / pans
        a, b = (R * math.cos(w0), R * math.sin(w0)), (R * math.cos(w1), R * math.sin(w1))
        wm = (w0 + w1) / 2.0
        nx, ny = math.cos(wm), math.sin(wm)
        an = []
        for j in range(nv + 1):
            t = 0.006 + 0.988 * (0.5 - 0.5 * math.cos(math.pi * j / nv))
            u = 2 * t - 1
            bas = hl * (0.42 + 0.58 * max(0.0, 1 - abs(u) ** 7) ** 0.45)
            z = zt - hb * R - 0.018 * R * 4 * t * (1 - t)
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            onde = 0.010 * math.sin(3 * math.pi * t) * R
            an.append([rg.Point3d(cx + x + nx * e, cy + y + ny * e, zz) for e, zz in ((0.0, z + 0.001), (onde + 0.012 * R, z - bas), (onde + 0.012 * R - ep, z - bas), (-ep, z + 0.001))])

        def milieu(l):
            return rg.Point3d(sum(p.X for p in l) / 4.0, sum(p.Y for p in l) / 4.0, sum(p.Z for p in l) / 4.0)
        m = grille_fermee(an, milieu(an[0]), milieu(an[-1]))
        m.Unweld(math.radians(40), True)
        out.append((m, TOILE_SABLE, "solid"))
    # baleines et jambes de force
    bois = ACIER_NOIR if deporte else TECK
    zc = zt - 0.95 * R                       # coulisseau
    if det != "silhouette":
        for i in range(pans):
            w = 2 * math.pi * i / pans
            u, v = math.cos(w), math.sin(w)
            l = [(cx + u * R * q, cy + v * R * q, zt - h * R - 0.013) for q, h in cles if q > 0.07]
            l[-1] = (cx + u * R * 0.985, cy + v * R * 0.985, l[-1][2] + 0.002)
            out.append((tube(_pts([(cx + u * 0.02, cy + v * 0.02, zt - 0.20 * R)] + l[1:]), 0.0070, 6), bois, "solid"))
            out.append((tube(_pts([(cx + u * 0.03, cy + v * 0.03, zc), (cx + u * R * 0.50, cy + v * R * 0.50, zt - 0.385 * R - 0.018)]), 0.0060, 6), bois, "solid"))
        out.append((couronne(cx, cy, [(0.018, zc - 0.035), (0.036, zc - 0.035), (0.036, zc + 0.030), (0.018, zc + 0.030)], f["tour"] // 2), ACIER_NOIR, "solid"))
    pt = f["tour"]
    if not deporte:
        out.append((tube(_pts([(cx, cy, 0.030), (cx, cy, zt - 0.010)]), 0.0190, c), TECK, "solid"))
        out.append((_pointe(cx, cy, zt - 0.030, H, max(8, c)), TECK, "solid"))
        if det != "silhouette":
            zj = 0.52 * zt                   # manchon entre les deux moitiés du mât
            out.append((tube(_pts([(cx, cy, zj - 0.055), (cx, cy, zj + 0.055)]), 0.0205, c), INOX, "solid"))
        out.append((tour(cx, cy, [(0, 0.0), (0.255, 0.0), (0.260, 0.005), (0.260, 0.040), (0.250, 0.050), (0, 0.050)], pt, 40), TRAVERTIN, "solid"))
        out.append((tube(_pts([(cx, cy, 0.045), (cx, cy, 0.300)]), 0.0260, c), ACIER_NOIR, "solid"))
        return out
    # mât déporté : montant arrière, bras cintré, moyeu suspendu, embase lestée
    ym = D + 0.150
    out.append((tube(_pts([(cx, cy, zc - 0.050), (cx, cy, zt + 0.045)]), 0.0170, c), ACIER_NOIR, "solid"))
    rt = 0.028
    l = ligne_cintree([((cx, ym, 0.050), 0, 0), ((cx, ym, H - rt), 0.45, 0.6), ((cx, cy - 0.06, H - rt), 0, 0)], min(60, f["lin"]))
    out.append((tube(_pts(l), rt, c), ACIER_NOIR, "solid"))
    out.append((tube(_pts([(cx, cy, zt + 0.030), (cx, cy, H - rt)]), 0.0070, 6), ACIER_NOIR, "solid"))
    e = 0.004 if NIVEAU[det] else 0.0
    for x in (cx - 0.460, cx + 0.010):
        for y in (ym - 0.460, ym + 0.010):
            out.append((bloc(x, x + 0.450, y, y + 0.450, 0.0, 0.055, e, min(NIVEAU[det], 2)), TRAVERTIN, "solid"))
    out.append((tour(cx, ym, [(0, 0.050), (0.095, 0.050), (0.095, 0.064), (0, 0.064)], pt, 40), ACIER_NOIR, "solid"))
    return out


def _pointe(cx, cy, z0, z1, pas):
    """Embout tourné au sommet du mât."""
    h = z1 - z0
    return tour(cx, cy, [(0, z0), (0.017, z0), (0.017, z0 + 0.35 * h), (0.011, z0 + 0.50 * h), (0.0150, z0 + 0.72 * h), (0.010, z0 + 0.93 * h), (0, z1)], pas, 50)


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
    "chaise_empilable": {"nom": "Chaise empilable", "objet": chaise_empilable, "famille": "Chaises",
                         "taille": (0.48, 0.49, 0.76), "reglages": {"accoudoirs": "non"}},
    "chaise_tapissee": {"nom": "Chaise tapissée", "objet": chaise_tapissee, "famille": "Chaises",
                        "taille": (0.51, 0.53, 0.82), "reglages": {"accoudoirs": "non"}},
    "fauteuil_bridge": {"nom": "Petit fauteuil bridge", "objet": fauteuil_bridge, "famille": "Fauteuils",
                        "taille": (0.70, 0.60, 0.68), "reglages": {}},
    "gueridon": {"nom": "Guéridon à quatre branches", "objet": gueridon, "famille": "Tables",
                 "taille": (0.75, 0.75, 0.74), "reglages": {}},
    "bibliotheque_montants": {"nom": "Bibliothèque à montants", "objet": bibliotheque_montants, "famille": "Rangements",
                              "taille": (1.50, 0.37, 1.89), "reglages": {"tablettes": 6, "caisson": "oui"}},
    "chaise_coque": {"nom": "Chaise coque", "objet": chaise_coque, "famille": "Chaises",
                     "taille": (0.47, 0.54, 0.82), "reglages": {"pietement": "pieds"}},
    "fauteuil_lounge": {"nom": "Fauteuil lounge", "objet": fauteuil_lounge, "famille": "Fauteuils",
                        "taille": (0.84, 0.84, 0.66), "reglages": {"repose_pieds": "non"}},
    "canape_angle": {"nom": "Canapé d'angle", "objet": canape_angle, "famille": "Canapés",
                     "taille": (2.95, 1.90, 0.71), "reglages": {"cote": "gauche"}},
    "lit": {"nom": "Lit", "objet": lit, "famille": "Lits",
            "taille": (1.64, 2.16, 0.98), "reglages": {"largeur": "160", "tete": "garnie"}},
    "chaise_paillee": {"nom": "Chaise paillée", "objet": chaise_paillee, "famille": "Chaises",
                       "taille": (0.55, 0.51, 0.79), "reglages": {}},
    "chaise_bureau": {"nom": "Chaise de bureau", "objet": chaise_bureau, "famille": "Chaises",
                      "taille": (0.63, 0.64, 0.775), "reglages": {"hauteur_assise": 0.47, "accoudoirs": "non"}},
    "bergere": {"nom": "Bergère", "objet": bergere, "famille": "Fauteuils",
                "taille": (0.90, 0.90, 1.03), "reglages": {}},
    "tabouret_bas": {"nom": "Tabouret bas", "objet": tabouret_bas, "famille": "Tabourets",
                     "taille": (0.36, 0.36, 0.42), "reglages": {"pieds": 3}},
    "pouf": {"nom": "Pouf à bourrelets", "objet": pouf, "famille": "Tabourets",
             "taille": (0.42, 0.42, 0.41), "reglages": {"forme": "rond"}},
    "meridienne": {"nom": "Méridienne", "objet": meridienne, "famille": "Canapés",
                   "taille": (1.08, 1.50, 0.76), "reglages": {"cote": "gauche"}},
    "canape_capitonne": {"nom": "Canapé capitonné", "objet": canape_capitonne, "famille": "Canapés",
                         "taille": (largeur_capitonne(3), 0.92, 0.74), "reglages": {"nb_places": 3}},
    "chevet": {"nom": "Chevet", "objet": chevet, "famille": "Tables",
               "taille": (0.45, 0.375, 0.63), "reglages": {}},
    "bureau": {"nom": "Bureau", "objet": bureau, "famille": "Tables",
               "taille": (1.40, 0.70, 0.72), "reglages": {"caisson": "gauche"}},
    "console": {"nom": "Console", "objet": console, "famille": "Rangements",
                "taille": (1.00, 0.36, 0.84), "reglages": {}},
    "commode": {"nom": "Commode", "objet": commode, "famille": "Rangements",
                "taille": (0.60, 0.35, 0.51), "reglages": {"tiroirs": 3}},
    "banc_lit": {"nom": "Banc de lit", "objet": banc_lit, "famille": "Lits",
                 "taille": (1.20, 0.47, 0.47), "reglages": {}},
    "applique": {"nom": "Applique", "objet": applique, "famille": "Luminaires",
                 "taille": (0.22, 0.355, 1.00), "reglages": {"forme": "bras"}},
    "chaise_terrasse": {"nom": "Chaise de terrasse", "objet": chaise_terrasse, "famille": "Extérieur",
                        "taille": (0.51, 0.545, 0.81), "reglages": {"accoudoirs": "non"}},
    "bain_soleil": {"nom": "Bain de soleil", "objet": bain_soleil, "famille": "Extérieur",
                    "taille": (0.88, 1.31, 0.87), "reglages": {"inclinaison": "60"}},
    "parasol": {"nom": "Parasol", "objet": parasol, "famille": "Extérieur",
                "taille": (2.00, 2.00, 2.45), "reglages": {"mat": "central"}},
}
AVEC_BRAS = {"chaise_empilable": 0.545, "chaise_tapissee": 0.585, "chaise_bureau": 0.70, "chaise_terrasse": 0.63}      # largeur avec accoudoirs


# Pièces relevées sur plans cotés : leurs fiches portent leurs réglages (gdl_mobilier_outils.fiche). Importées ici, quand
# les outils ci-dessus existent déjà : elles s'en servent.
import gdl_mobilier_outils as outils
import gdl_mobilier_tables
import gdl_mobilier_assises
import gdl_mobilier_canapes
import gdl_mobilier_luminaires
import gdl_mobilier_rangements
import gdl_mobilier_fauteuils
MODULES = (gdl_mobilier_tables, gdl_mobilier_assises, gdl_mobilier_canapes, gdl_mobilier_luminaires, gdl_mobilier_rangements,
           gdl_mobilier_fauteuils)
for _m in MODULES:
    PIECES.update(_m.PIECES)


def encombrement(dims, reglages):
    """Boîte réelle (le canapé prend la largeur de ses places)."""
    places = (reglages or {}).get("places")
    if _accoudoirs(reglages):
        return (dims["A"] + 0.07, dims["B"], dims["ZZYZX"])
    if (reglages or {}).get("repose_pieds") == "oui":
        return (dims["A"], dims["B"] + PROFONDEUR_REPOSE, dims["ZZYZX"])
    return (largeur_cadre(places) if places else dims["A"], dims["B"], dims["ZZYZX"])


def _disposable(cle, detail="intermediaire"):
    p = PIECES[cle]
    reg = dict(p["reglages"])
    reg["detail"] = detail
    return {"nom": p["nom"], "objet": lambda d, r: plaquer_tout(p["objet"](d, r)), "tailles": [p["taille"]], "reglages": reg,
            "libelle": "%s (%s)" % (p["nom"], p["famille"].lower()), "famille": p["famille"],
            "encombrement": encombrement if p.get("params") is None else (lambda d, r: outils.dimensions(p, r) if p["dims"] else (d["A"], d["B"], d["ZZYZX"]))}


DISPOSABLES = [_disposable(c) for c in (
    "chaise_tube", "fauteuil_boudins", "lampe_plissee", "table_cannelee", "canape_cadre", "tabouret_haut",
    "suspension_feutre", "lampadaire_globe", "table_plateau", "enfilade_lamelles",
    "chaise_coque", "fauteuil_lounge", "canape_angle", "lit", "chaise_empilable", "chaise_tapissee", "fauteuil_bridge", "gueridon", "bibliotheque_montants",
    "chaise_paillee", "chaise_bureau", "bergere", "tabouret_bas", "pouf",
    "meridienne", "canape_capitonne", "chevet", "bureau", "console", "commode",
    "banc_lit", "applique", "chaise_terrasse", "bain_soleil", "parasol")]
DISPOSABLES += [_disposable(c) for m in MODULES for c in sorted(m.PIECES)]


def construire(cle, values=None):
    """[(maillage, rgb, kind)] de la pièce à ses réglages (valeurs de la fiche ou par défaut)."""
    p = PIECES[cle]
    v = dict(p["reglages"])
    v.update(values or {})
    if p.get("params") is not None:
        A, B, Z = outils.dimensions(p, v)
        return plaquer_tout(p["objet"]({"A": A, "B": B, "ZZYZX": Z}, v))
    A0, B0, Z0 = p["taille"]
    A, B, Z = float(v.get("A") or A0), B0, float(v.get("ZZYZX") or Z0)
    if cle == "fauteuil_boudins":
        A = 0.155 + 0.1517 * (int(v["boudins"]) - 1)
    elif cle == "lampe_plissee":
        B, Z = A, float(v.get("ZZYZX") or Z0 * A / A0)
    elif cle in ("table_cannelee", "table_plateau", "gueridon"):
        B = A if v.get("forme") != "rectangulaire" else float(v.get("B") or 0.60)
    elif cle == "suspension_feutre":
        B, Z = A, 0.58 * A / 0.95 + float(v.get("cable") or 0.60)
    elif cle == "canape_cadre":
        A = largeur_cadre(v.get("places") or 3)
    elif cle == "chaise_tube":
        Z = Z0 + float(v["hauteur_assise"]) - 0.488
    elif cle == "pouf" and v.get("forme") == "ovale":
        A, B, Z = (A if A >= 0.60 else 0.80), 0.42, 0.37
    elif cle == "tabouret_bas":
        B = A
    elif cle == "pouf":
        B = A
    elif cle == "chaise_bureau":
        A = AVEC_BRAS[cle] if _accoudoirs(v) else A0
    elif cle in AVEC_BRAS and _accoudoirs(v):
        A = AVEC_BRAS[cle]
    elif cle == "canape_angle":
        B = float(v.get("B") or B0)
    elif cle == "canape_capitonne":
        A = largeur_capitonne(v.get("nb_places") or 3)
    elif cle == "commode":
        B = 0.405 if int(v.get("tiroirs") or 3) > 4 else B0
    elif cle == "applique" and v.get("forme") == "demi-globe":
        A, B, Z = 0.25, 0.125, 0.25
    elif cle == "parasol":                   # la toile garde ses proportions, le mât sa hauteur sous toile
        B, Z = A, Z0 + 0.82 * (A - A0) / 2.0 + (0.175 if v.get("mat") == "deporte" else 0.0)
    elif cle == "lit":
        A = int(v.get("largeur") or 160) / 100.0 + 0.04
    elif cle == "lampadaire_globe" and v.get("forme") == "arc":
        A, B = 0.72 * Z, 0.32
    return plaquer_tout(p["objet"]({"A": A, "B": B, "ZZYZX": Z}, v))


def spec(cle):
    """Fiche pour le sélecteur : un ou deux réglages visibles et le niveau de détail."""
    if cle not in PIECES:
        return None
    from gdl_core import P
    p = PIECES[cle]
    if p.get("params") is not None:
        gen = [outils.matiere(p, P(q[0], q[1], q[2], q[3], q[4], q[5], options=q[6])) for q in p["params"]]
    elif cle == "chaise_tube":
        gen = [P("hauteur_assise", "Hauteur d'assise", "length", 0.488, 0.42, 0.80)]
    elif cle == "fauteuil_boudins":
        gen = [P("boudins", "Boudins", "choice", "4", options=[(str(i), "%d boudins" % i) for i in (3, 4, 5, 8, 12)])]
    elif cle == "lampe_plissee":
        gen = [P("A", "Diamètre", "length", 0.30, 0.20, 0.60), P("ZZYZX", "Hauteur", "length", 0.303, 0.24, 0.60)]
    elif cle == "canape_cadre":
        gen = [P("places", "Places", "choice", "3", options=[(str(i), "%d places" % i) for i in (2, 3, 4)])]
    elif cle == "tabouret_haut":
        gen = [P("ZZYZX", "Hauteur d'assise", "length", 0.76, 0.45, 0.85),
               P("dossier", "Dossier", "choice", "non", options=[("non", "Sans"), ("oui", "Avec")])]
    elif cle == "suspension_feutre":
        gen = [P("A", "Diamètre", "length", 0.95, 0.45, 1.40), P("cable", "Longueur de câble", "length", 0.60, 0.10, 4.00)]
    elif cle == "lampadaire_globe":
        gen = [P("forme", "Forme", "choice", "droit", options=[("droit", "Pied droit"), ("arc", "Arc")]),
               P("ZZYZX", "Hauteur", "length", 1.50, 1.00, 2.30)]
    elif cle == "table_plateau":
        gen = [P("forme", "Forme", "choice", "ronde", options=[("ronde", "Ronde"), ("carree", "Carrée"), ("rectangulaire", "Rectangulaire")]),
               P("A", "Longueur ou diamètre", "length", 0.65, 0.45, 1.40), P("B", "Largeur (rectangulaire)", "length", 0.60, 0.40, 1.00),
               P("ZZYZX", "Hauteur", "length", 0.38, 0.30, 0.60)]
    elif cle == "enfilade_lamelles":
        gen = [P("A", "Longueur", "length", 2.00, 1.20, 2.80),
               P("portes", "Portes", "choice", "2", options=[(str(i), "%d portes" % i) for i in (2, 3, 4)])]
    elif cle == "chaise_coque":
        gen = [P("pietement", "Piètement", "choice", "pieds", options=[("pieds", "Quatre pieds"), ("luge", "Luge")])]
    elif cle == "fauteuil_lounge":
        gen = [P("repose_pieds", "Repose-pieds", "choice", "non", options=[("non", "Sans"), ("oui", "Avec")])]
    elif cle == "canape_angle":
        gen = [P("cote", "Angle", "choice", "gauche", options=[("gauche", "À gauche"), ("droite", "À droite")]),
               P("A", "Longueur du dossier", "length", 2.95, 2.00, 5.00), P("B", "Longueur du retour", "length", 1.90, 1.55, 4.00)]
    elif cle == "lit":
        gen = [P("largeur", "Couchage", "choice", "160", options=[(q, q + " cm") for q in ("90", "140", "160", "180")]),
               P("tete", "Tête de lit", "choice", "garnie", options=[("garnie", "Garnie"), ("bois", "Bois"), ("sans", "Sans")])]
    elif cle == "meridienne":
        gen = [P("cote", "Accoudoir", "choice", "gauche", options=[("gauche", "À gauche"), ("droite", "À droite")]),
               P("A", "Largeur", "length", 1.08, 0.95, 1.60)]
    elif cle == "canape_capitonne":
        gen = [P("nb_places", "Places", "choice", "3", options=[(str(i), "%d places" % i if i > 1 else "Fauteuil") for i in (1, 2, 3, 4)])]
    elif cle == "chevet":
        gen = [P("A", "Largeur", "length", 0.45, 0.35, 0.65)]
    elif cle == "bureau":
        gen = [P("A", "Largeur", "length", 1.40, 1.10, 2.00),
               P("caisson", "Caisson", "choice", "gauche", options=[("gauche", "À gauche"), ("droite", "À droite"), ("sans", "Sans")])]
    elif cle == "console":
        gen = [P("A", "Longueur", "length", 1.00, 0.80, 1.80)]
    elif cle == "commode":
        gen = [P("A", "Largeur", "length", 0.60, 0.40, 1.20),
               P("tiroirs", "Tiroirs", "choice", "3", options=[(str(i), "%d tiroirs" % i) for i in range(2, 9)])]
    elif cle == "banc_lit":
        gen = [P("A", "Longueur", "length", 1.20, 0.80, 2.00)]
    elif cle == "applique":
        gen = [P("forme", "Forme", "choice", "bras", options=[("bras", "Bras et abat-jour"), ("demi-globe", "Demi-globe")])]
    elif cle == "bain_soleil":
        gen = [P("inclinaison", "Dossier", "choice", "60", options=[("0", "À plat"), ("30", "30°"), ("45", "45°"), ("60", "60°")])]
    elif cle == "parasol":
        gen = [P("mat", "Mât", "choice", "central", options=[("central", "Central"), ("deporte", "Déporté")]),
               P("A", "Diamètre", "length", 2.00, 1.60, 3.50)]
    elif cle == "chaise_bureau":
        gen = [P("hauteur_assise", "Hauteur d'assise", "length", 0.47, 0.42, 0.55),
               P("accoudoirs", "Accoudoirs", "choice", "non", options=[("non", "Sans"), ("oui", "Avec")])]
    elif cle == "chaise_paillee":
        gen = [P("ZZYZX", "Hauteur du dossier", "length", 0.79, 0.75, 1.10)]
    elif cle == "bergere":
        gen = [P("ZZYZX", "Hauteur du dossier", "length", 1.03, 0.95, 1.15)]
    elif cle == "tabouret_bas":
        gen = [P("pieds", "Pieds", "choice", "3", options=[("3", "3 pieds"), ("4", "4 pieds")]),
               P("ZZYZX", "Hauteur", "length", 0.42, 0.35, 0.50)]
    elif cle == "pouf":
        gen = [P("forme", "Forme", "choice", "rond", options=[("rond", "Rond"), ("ovale", "Ovale")]),
               P("A", "Diamètre ou longueur", "length", 0.42, 0.36, 1.20)]
    elif cle in AVEC_BRAS:
        gen = [P("accoudoirs", "Accoudoirs", "choice", "non", options=[("non", "Sans"), ("oui", "Avec")])]
    elif cle == "fauteuil_bridge":
        gen = [P("A", "Largeur", "length", 0.70, 0.60, 0.85)]
    elif cle == "gueridon":
        gen = [P("A", "Diamètre", "length", 0.75, 0.40, 0.90), P("ZZYZX", "Hauteur", "length", 0.74, 0.45, 1.10)]
    elif cle == "bibliotheque_montants":
        gen = [P("A", "Largeur", "length", 1.50, 0.60, 3.00), P("ZZYZX", "Hauteur", "length", 1.89, 1.10, 2.60),
               P("tablettes", "Tablettes", "choice", "6", options=[(str(i), "%d tablettes" % i) for i in range(4, 9)]),
               P("caisson", "Caisson bas", "choice", "oui", options=[("oui", "Avec"), ("non", "Sans")])]
    else:
        gen = [P("A", "Diamètre", "length", 0.80, 0.45, 1.20), P("ZZYZX", "Hauteur", "length", 0.45, 0.30, 0.75)]
    gen.append(P("detail", "Niveau de détail", "choice", "complet", options=list(DETAILS)))
    return {
        "id": PREFIX + cle, "name": p["nom"], "dialog_title": "Options : %s" % p["nom"].lower(),
        "general": gen, "tabs": [], "constrain": None, "version": VERSION,
        "build": lambda values: construire(cle, values), "habiller": habiller,
        "apercu": lambda values: gdl_mobilier.apercu(lambda v: construire(cle, v), values),
        "meta": p.get("meta") or {"source": "Modelé d'après photo" if p.get("params") is None else "Modelé d'après plan coté", "licence": "Curiosity"},
    }


# ----------------------------------------------------------------------------
# Mobilier mis à la place que lui donne une disposition (gdl_dispositions)
# ----------------------------------------------------------------------------
AUX_DIMENSIONS = ("table_plateau", "table_cannelee", "gueridon", "chevet", "bureau")   # dessinés à la taille demandée


def a_la_place(nom, dims=None):
    """(clé, module, (A, B, Z), réglages) de la pièce « nom » pour une place : les tables prennent la taille demandée,
    un canapé son nombre de places et un lit son couchage les plus proches, le reste garde sa taille."""
    for module in (gdl_mobilier, None):
        for cle, p in (module.PIECES if module else PIECES).items():
            if p["nom"] != nom:
                continue
            reg, d = dict(p["reglages"], detail="intermediaire"), dims or {}
            A, B, Z = p["taille"]
            large = d.get("A") or A
            plus_proche = lambda choix, largeur: min(choix, key=lambda n: abs(largeur(n) - large))
            if cle in AUX_DIMENSIONS:
                A, B, Z = large, d.get("B") or B, d.get("ZZYZX") or Z
                if cle == "table_plateau" and abs(A - B) > 0.001:
                    reg["forme"] = "rectangulaire"
            elif cle == "canape_droit":
                reg["places"] = plus_proche((2, 3, 4), gdl_mobilier.largeur_canape)
                A = gdl_mobilier.largeur_canape(reg["places"])
            elif cle == "canape_cadre":
                reg["places"] = plus_proche((2, 3, 4), largeur_cadre)
                A = largeur_cadre(reg["places"])
            elif cle == "canape_capitonne":
                reg["nb_places"] = plus_proche((2, 3, 4), largeur_capitonne)
                A = largeur_capitonne(reg["nb_places"])
            elif cle == "lit":
                n = plus_proche((90, 140, 160, 180), lambda c: c / 100.0 + 0.04)
                reg["largeur"], A = str(n), n / 100.0 + 0.04
            return cle, module, (A, B, Z), reg
    return None


def dessiner_a_la_place(nom, dims=None):
    """[(maillage, rgb, kind)] de la pièce « nom » à sa place, prête pour les matériaux."""
    t = a_la_place(nom, dims)
    if t is None:
        print("Mobilier : pièce « %s » inconnue." % nom)
        return []
    cle, module, (A, B, Z), reg = t
    return plaquer_tout((module.PIECES if module else PIECES)[cle]["objet"]({"A": A, "B": B, "ZZYZX": Z}, reg))


# ----------------------------------------------------------------------------
# Sélecteur : les pièces de ce module et celles de gdl_mobilier, dans une catégorie à part
# ----------------------------------------------------------------------------
CATEGORIE = "Mobilier"


def familles():
    """{catégorie: {nom: [(variante, choix, dossier, niveau, provenance)]}} ; vignettes : gdl_catalogue.image(choix)."""
    return {CATEGORIE: dict((p["nom"], [("", prefixe + cle, None, "Essentiel", "Curiosity")])
                            for prefixe, pieces in ((gdl_mobilier.PREFIX, gdl_mobilier.PIECES), (PREFIX, PIECES))
                            for cle, p in pieces.items())}


def spec_du_choix(nom):
    """Fiche d'un choix du sélecteur ou d'un objet posé (GDL_ID), None si ce n'est pas une de ces pièces."""
    for prefixe, f in ((gdl_mobilier.PREFIX, gdl_mobilier.spec), (PREFIX, spec)):
        if nom.startswith(prefixe):
            return f(nom[len(prefixe):])
    return None
