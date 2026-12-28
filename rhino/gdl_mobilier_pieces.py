# -*- coding: utf-8 -*-
"""Mobilier d'après photos : quatre pièces relevées sur des images de catalogue.

    chaise_tube       chaise en tube cintré, dossier boudin          réglage : hauteur d'assise
    fauteuil_boudins  fauteuil bas à quatre boudins cintrés          réglage : nombre de boudins
    lampe_plissee     lampe de table, abat-jour plissé sur boule     réglage : diamètre
    table_cannelee    table basse ronde à plateau creusé, pied côtelé réglages : diamètre, hauteur

La correspondance avec les photos est tenue à part, hors du dépôt.

Mêmes conventions que gdl_mobilier (dont ce module reprend les outils) : mètres, X largeur,
Y profondeur avec l'avant en y = 0, Z hauteur, maillages fermés, trois niveaux de détail.
Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
from gdl_mobilier import tube, anneau, encombrement, _fini, DETAILS

ID = "MOBILIER2"
PREFIX = ID + ":"
VERSION = "mobp1"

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

# côtés des tubes, points par mètre, pas des révolutions, points par boudin
FINESSE = {
    "silhouette": {"cotes": 6, "lin": 18, "tour": 16, "boudin": 6},
    "intermediaire": {"cotes": 12, "lin": 60, "tour": 40, "boudin": 12},
    "complet": {"cotes": 20, "lin": 140, "tour": 80, "boudin": 24},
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
                           ((0.915, 1.0186), 0.460, 0.286), ((0.9925, 0.0), 0, 0)], f["lin"] * 0.6)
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
            rr = R + (am if j % 2 == 0 else -am) + dr
            w = math.pi * j / plis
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
    """Plateau rond creusé en plat, chant très arrondi ; pied en bulbe à douze côtes saillantes."""
    det, f = _finesse(reglages)
    A, H = dims["A"], dims["ZZYZX"]
    k = A / 0.80
    cx = cy = A / 2.0
    R = A / 2.0
    e = 0.066                                # épaisseur au bord
    out = []

    # plateau : dessous plat, chant en demi-ovale, lèvre, creux
    n = {"silhouette": 3, "intermediaire": 7, "complet": 14}[det]
    pr = [(0, H - e), (R - 0.060, H - e)]
    for i in range(1, n + 1):                # chant bas : long arrondi
        t = math.pi / 2 * i / n
        pr.append((R - 0.060 + 0.060 * math.sin(t), H - 0.030 - (e - 0.030) * math.cos(t)))
    for i in range(1, n + 1):                # chant haut : arrondi serré
        t = math.pi / 2 * i / n
        pr.append((R - 0.026 + 0.026 * math.cos(t), H - 0.030 + 0.030 * math.sin(t)))
    for i in range(1, n + 1):                # doucine vers le creux
        t = i / float(n)
        pr.append((R - 0.030 - 0.034 * t, H - 0.017 * t * t * (3 - 2 * t)))
    pr.append((0, H - 0.017))
    out.append((tour(cx, cy, pr, int(f["tour"] * (1 if det == "silhouette" else 1.5))), CHENE_CLAIR, "solid"))

    # pied : douze pans légèrement plats, une côte fine à chaque angle
    ht = H - e + 0.002
    cotes = 12
    sect = 2 * math.pi / cotes
    if det == "silhouette":
        loc = [0.0]
    elif det == "intermediaire":
        loc = [-4.5, -1.6, 0.0, 1.6, 4.5, 15.0]
    else:
        loc = [-9.0, -5.0, -3.2, -2.2, -1.2, 0.0, 1.2, 2.2, 3.2, 5.0, 9.0, 15.0]

    def rayon(z):
        t = z / ht
        if t < 0.24:
            return (0.1235 - 0.0065 * ((0.24 - t) / 0.24) ** 2) * k
        return (0.1235 - 0.0400 * ((t - 0.24) / 0.76) ** 2.1) * k

    def saillie(z):                          # la côte s'efface en bas (abattue) et file vers le haut
        t = z / ht
        return 0.0078 * k * min(1.0, 0.25 + t / 0.05) * (1 - 0.35 * t)
    nz = {"silhouette": 5, "intermediaire": 14, "complet": 36}[det]
    zs = [0.0, 0.004, 0.010] + [0.022 + (ht - 0.022) * i / float(nz) for i in range(nz + 1)]
    if det == "silhouette":
        zs = [ht * i / float(nz) for i in range(nz + 1)]
    an = []
    for z in zs:
        ro, sa = rayon(z), saillie(z)
        if z < 0.010 and det != "silhouette":
            ro -= 0.0025 * (1 - z / 0.010)
        ligne = []
        for i in range(cotes):
            for d in loc:
                w = math.radians(d)
                u = sect / 2 - abs(w)
                rr = ro * math.cos(sect / 2) / math.cos(u)
                rr += sa * math.exp(-(d / 2.0) ** 2)
                t = i * sect + w
                ligne.append(rg.Point3d(cx + rr * math.cos(t), cy + rr * math.sin(t), z))
        an.append(ligne)
    m = grille_fermee(an, rg.Point3d(cx, cy, 0), rg.Point3d(cx, cy, ht))
    m.Unweld(math.radians(50), True)
    out.append((m, CHENE_CLAIR, "solid"))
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
}


def _disposable(cle, detail="intermediaire"):
    p = PIECES[cle]
    reg = dict(p["reglages"])
    reg["detail"] = detail
    return {"nom": p["nom"], "objet": p["objet"], "tailles": [p["taille"]], "reglages": reg,
            "libelle": "%s (%s)" % (p["nom"], p["famille"].lower()), "famille": p["famille"],
            "encombrement": encombrement}


DISPOSABLES = [_disposable(c) for c in ("chaise_tube", "fauteuil_boudins", "lampe_plissee", "table_cannelee")]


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
    elif cle == "table_cannelee":
        B = A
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
    else:
        gen = [P("A", "Diamètre", "length", 0.80, 0.45, 1.20), P("ZZYZX", "Hauteur", "length", 0.45, 0.30, 0.75)]
    gen.append(P("detail", "Niveau de détail", "choice", "complet", options=list(DETAILS)))
    return {
        "id": PREFIX + cle, "name": p["nom"], "dialog_title": "Options : %s" % p["nom"].lower(),
        "general": gen, "tabs": [], "constrain": None, "version": VERSION,
        "build": lambda values: construire(cle, values),
        "meta": {"source": "Dessiné par Curiosity", "licence": "Curiosity"},
    }
