# -*- coding: utf-8 -*-
"""Argile et verre : pièces creuses faites au tour, sans Rhino. En mètres, l'axe est z, le pied est à z = 0.

La pièce se décrit par quelques points, dans les mots du potier : pied, talon, panse, épaule, col, lèvre. Le profil du dehors passe par
eux ; celui du dedans en est écarté de l'épaisseur de paroi. Anse, bec, couvercle et bouton sont en option.

    v = valeurs("vase_epaule", hauteur=0.32)       réglages d'un modèle (MODELES), complétés et bornés
    morceaux(v)       [(nom, sommets, faces)] : corps, anse, couvercle, chacun fermé, en quadrilatères ; avec une coulure, le corps est
                      en deux morceaux, « corps » et « coulure », qui se touchent bord à bord
    dehors(v), dedans(v)      les deux profils [(r, z)], du bas vers le haut

Essai : python3 -B tools/test_terre.py"""
from __future__ import division, print_function, absolute_import
import math
import random
import tour_plan as T

PI = math.pi
EP_MINI, FOND = 0.0015, 1.35          # paroi la plus fine ; le fond est plus épais qu'elle
FINESSES = {"silhouette": (20, 16), "intermediaire": (36, 28), "complet": (56, 44)}      # points du tour, points du profil

# nom -> (libellé, minimum, maximum). Diamètres et hauteurs en mètres ; « part » : hauteur du point, en part de la hauteur totale.
REGLAGES = {
    "hauteur": (u"Hauteur", 0.015, 1.20), "pied": (u"Diamètre du pied", 0.015, 0.60), "talon": (u"Hauteur du talon", 0.0, 0.10),
    "panse": (u"Diamètre de la panse", 0.02, 0.80), "z_panse": (u"Hauteur de la panse (part)", 0.05, 0.98),
    "col": (u"Diamètre du col", 0.012, 0.80), "z_col": (u"Hauteur du col (part)", 0.06, 0.99),
    "levre": (u"Diamètre de la lèvre", 0.014, 0.80), "epaisseur": (u"Épaisseur de la paroi", EP_MINI, 0.02),
    "irregularites": (u"Irrégularités de tournage", 0.0, 1.0),
}
ORDRE = ["hauteur", "pied", "talon", "panse", "z_panse", "col", "z_col", "levre", "epaisseur", "irregularites"]
ANSES = [("", u"Sans"), ("une", u"Une anse"), ("deux", u"Deux anses")]


def _m(cle, nom, matiere, h, pied, talon, panse, zp, col, zc, levre, ep, **k):
    v = {"hauteur": h, "pied": pied, "talon": talon, "panse": panse, "z_panse": zp, "col": col, "z_col": zc, "levre": levre, "epaisseur": ep,
         "irregularites": 0.0, "anse": "", "bec": 0, "couvercle": 0, "bouton": 1, "coulure": "", "matiere": matiere, "graine": 1, "jambe": 0.0}
    v.update(k)
    return cle, nom, v


# Formes dessinées pour Curiosity : aucune ne reprend un modèle édité.
MODELES = [
    _m("vase_epaule", u"Vase à épaule haute", "gres", .34, .11, .006, .22, .68, .085, .93, .105, .006, irregularites=.35),
    _m("vase_boule", u"Vase boule", "email_blanc", .24, .10, .005, .25, .47, .070, .90, .080, .006, irregularites=.2),
    _m("vase_cylindre", u"Vase droit", "terre", .30, .13, .0, .142, .55, .135, .92, .140, .007, irregularites=.4),
    _m("vase_poire", u"Vase poire", "celadon", .30, .09, .008, .165, .28, .046, .82, .076, .005, irregularites=.2),
    _m("vase_sol", u"Jarre de sol", "terre", .70, .24, .010, .44, .60, .24, .91, .29, .012, irregularites=.6),
    _m("soliflore", u"Soliflore", "email_noir", .20, .060, .003, .095, .24, .018, .72, .024, .004, irregularites=.15),
    _m("bol", u"Bol", "gres", .075, .060, .008, .138, .82, .143, .93, .146, .004, irregularites=.35),
    _m("bol_large", u"Grand saladier", "email_ocre", .12, .11, .010, .27, .85, .280, .95, .285, .006, irregularites=.35),
    _m("coupe", u"Coupe sur pied", "email_blanc", .14, .10, .0, .25, .88, .262, .95, .268, .005, jambe=.42, irregularites=.2),
    _m("assiette", u"Assiette", "gres", .026, .15, .004, .235, .55, .262, .90, .270, .0045, irregularites=.3),
    _m("tasse", u"Tasse à anse", "email_bleu", .085, .055, .004, .084, .45, .080, .85, .082, .0035, anse="une", irregularites=.2),
    _m("pichet", u"Pichet", "email_ocre", .24, .105, .004, .165, .36, .090, .82, .108, .005, anse="une", bec=1, irregularites=.3),
    _m("cruche", u"Cruche à deux anses", "terre", .36, .13, .006, .25, .52, .090, .84, .112, .007, anse="deux", irregularites=.5),
    _m("pot_couvert", u"Pot couvert", "celadon", .19, .115, .005, .185, .50, .118, .95, .122, .005, couvercle=1, irregularites=.2),
    _m("bougeoir", u"Bougeoir", "email_noir", .16, .115, .0, .118, .06, .034, .60, .046, .006, irregularites=.15, plein=.72),
    _m("pied_lampe", u"Pied de lampe", "gres", .38, .15, .006, .24, .42, .055, .90, .058, .006, irregularites=.3, coulure="bleu"),
    _m("bouteille", u"Bouteille", "verre_vert", .31, .078, .0, .082, .30, .029, .80, .031, .003),
    _m("carafe", u"Carafe", "verre", .26, .115, .0, .150, .20, .044, .74, .082, .003),
    _m("verre_eau", u"Verre à eau", "verre", .095, .062, .0, .074, .60, .076, .90, .077, .0022),
    _m("verre_pied", u"Verre à pied", "verre", .205, .072, .0, .086, .70, .074, .92, .066, .0018, jambe=.46),
    _m("vase_verre", u"Vase soufflé", "verre_ambre", .26, .095, .0, .185, .42, .074, .88, .104, .004),
    _m("photophore", u"Photophore", "verre_givre", .11, .075, .0, .108, .48, .086, .92, .090, .003),
]
NOMS = dict((c, n) for c, n, _v in MODELES)

# (clé, nom, couleur, rugosité, opacité) ; couleur None : verre clair ou fumé de gdl_matieres
MATIERES = [
    ("terre", u"Terre cuite", (186, 102, 66), .90, 1.0), ("terre_blanche", u"Terre blanche", (226, 215, 196), .90, 1.0),
    ("gres", u"Grès brut", (146, 130, 112), .75, 1.0), ("gres_noir", u"Grès noir", (58, 54, 50), .80, 1.0),
    ("email_blanc", u"Émail blanc mat", (236, 233, 224), .55, 1.0), ("email_noir", u"Émail noir brillant", (28, 28, 31), .10, 1.0),
    ("email_bleu", u"Émail bleu brillant", (44, 76, 118), .12, 1.0), ("email_ocre", u"Émail ocre brillant", (190, 132, 54), .14, 1.0),
    ("celadon", u"Émail vert d'eau", (158, 186, 168), .15, 1.0),
    ("verre", u"Verre clair", None, .05, .28), ("verre_vert", u"Verre vert", (92, 138, 104), .05, .42),
    ("verre_ambre", u"Verre ambre", (190, 122, 46), .05, .45), ("verre_bleu", u"Verre bleu", (70, 112, 168), .05, .42),
    ("verre_fume", u"Verre fumé", None, .05, .55), ("verre_givre", u"Verre givré", (232, 238, 238), .55, .60),
]


# émail versé par le haut : il descend en langues inégales. (clé, nom, couleur, rugosité)
COULURES = [("", u"Sans", None, 0), ("bleu", u"Émail bleu", (40, 78, 104), .14), ("blanc", u"Émail blanc", (240, 237, 229), .16),
            ("brun", u"Émail brun", (78, 46, 30), .12), ("vert", u"Émail vert", (84, 112, 82), .14)]
VERRES = [m[0] for m in MATIERES if m[0].startswith("verre")]


def valeurs(cle, **reglages):
    for c, _n, v in MODELES:
        if c == cle:
            return accorder(dict(v, **reglages))
    raise ValueError(u"modèle inconnu : %s" % cle)


def accorder(v):
    """Réglages complétés, bornés et tenus ensemble : la panse sous le col, le col sous la lèvre, la paroi moins épaisse que le col."""
    w = dict(MODELES[0][2], anse="", bec=0, couvercle=0, bouton=1, coulure="", jambe=0.0, plein=0.0)
    w.update((k, x) for k, x in v.items() if x is not None)
    for k, (_l, a, b) in REGLAGES.items():
        w[k] = min(b, max(a, float(w[k])))
    w["talon"] = min(w["talon"], 0.2 * w["hauteur"])
    if w["jambe"]:
        w["jambe"] = min(0.75, max(0.15, float(w["jambe"])))
    w["z_panse"] = min(w["z_panse"], 0.93)
    w["z_col"] = min(0.985, max(w["z_col"], w["z_panse"] + 0.04))
    w["epaisseur"] = min(w["epaisseur"], 0.30 * min(w["col"], w["levre"], w["pied"]), 0.22 * w["hauteur"])
    w["epaisseur"] = max(min(EP_MINI, 0.30 * w["col"]), w["epaisseur"])
    return w


# ----------------------------------------------------------------------------
# Profils
# ----------------------------------------------------------------------------
def _corps(v):
    """[(r, z)] de la partie creuse seule, du pied (ou du haut de la jambe) à la lèvre."""
    h, z0 = v["hauteur"], v["jambe"] * v["hauteur"]
    n = 44
    zt = z0 + v["talon"]
    if v["jambe"]:             # le fond part de la jambe, à plat
        rj = max(0.0055, 0.05 * v["panse"])
        return [(rj, z0)] + _tendre([(rj, z0), (0.5 * v["panse"], z0 + v["z_panse"] * (h - z0)),
                                     (0.5 * v["col"], z0 + v["z_col"] * (h - z0)), (0.5 * v["levre"], h)], n)[1:]
    out = [(0.5 * v["pied"], 0.0)]
    r1 = 0.5 * v["pied"] * (0.94 if v["talon"] else 1.0)
    if v["talon"]:
        out.append((0.5 * v["pied"], 0.6 * v["talon"]))
    zp = max(zt + 0.02 * h, v["z_panse"] * h)
    zc = max(zp + 0.03 * h, v["z_col"] * h)
    return out + _tendre([(r1, zt), (0.5 * v["panse"], zp), (0.5 * v["col"], zc), (0.5 * v["levre"], h)], n)[0 if v["talon"] else 1:]


PLEIN = 0.50          # longueur des poignées de Bézier, en part de la hauteur du morceau : plus grand, la panse est plus ronde


def _tendre(pts, n):
    """Courbe pleine par ces points, morceau par morceau : verticale là où la pièce est la plus large ou la plus serrée, inclinée ailleurs
    (un bol qui s'ouvre jusqu'au bord n'a pas de ressaut)."""
    P = list(pts)
    m = len(P)
    pente = [0.0] * m
    for i in range(1, m - 1):
        a, b = [(P[k + 1][0] - P[k][0]) / max(1e-9, P[k + 1][1] - P[k][1]) for k in (i - 1, i)]
        pente[i] = 2.0 * a * b / (a + b) if a * b > 0 else 0.0
    out = [P[0]]
    for i in range(m - 1):
        (r0, z0), (r1, z1) = P[i], P[i + 1]
        dz, dr = z1 - z0, r1 - r0
        a = (r0 + 0.52 * dr, z0 + 0.22 * dz) if i == 0 else (r0 + PLEIN * dz * pente[i], z0 + PLEIN * dz)
        b = (r1 - 0.5 * dr, z1 - 0.40 * dz) if i == m - 2 and m > 2 else (r1 - PLEIN * dz * pente[i + 1], z1 - PLEIN * dz)
        k = max(6, int(round(n * dz / (P[-1][1] - P[0][1]))))
        for j in range(1, k + 1):
            t = j / float(k)
            u = 1.0 - t
            c = (u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3)
            out.append(tuple(c[0] * w + c[1] * x + c[2] * y + c[3] * q for w, x, y, q in zip((r0, z0), a, b, (r1, z1))))
    return out


def ecarter(pts, e):
    """Profil écarté de e vers l'axe, sans boucle : chaque point du dedans reste à e au moins de toute la paroi."""
    out = []
    n = len(pts)
    for i, (r, z) in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        dr, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dr, dz) or 1.0
        q = (r - e * dz / L, z + e * dr / L)
        if q[0] <= 0.0005:
            continue
        if min(_distance(q, pts[k], pts[k + 1]) for k in range(n - 1)) < 0.985 * e:
            continue
        if out and q[1] < out[-1][1] - 1e-9 and q[0] < out[-1][0]:
            continue
        out.append(q)
    return out


def _distance(p, a, b):
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = ux * ux + uy * uy
    t = 0.0 if L < 1e-18 else min(1.0, max(0.0, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / L))
    return math.hypot(p[0] - a[0] - t * ux, p[1] - a[1] - t * uy)


def dehors(v):
    """Profil du dehors, jambe comprise."""
    c = _corps(v)
    if not v["jambe"]:
        return c
    h, rp, rj = v["jambe"] * v["hauteur"], 0.5 * v["pied"], c[0][0]
    e = max(0.0018, 0.6 * v["epaisseur"])
    return [(rp, 0.0), (rp, e)] + T.lisser([(rp, e * 1.001, -14.0), (0.42 * rp + 0.58 * rj, e + 0.10 * h), (rj, 0.42 * h), (rj * 1.02, h)], 16)[1:-1] + c


def dedans(v):
    c = _corps(v)
    e = v["epaisseur"]
    fond = c[0][1] + FOND * e
    if v["plein"]:             # pied massif : seul le haut est creusé
        fond = v["plein"] * v["hauteur"]
        droit = 0.5 * min(v["col"], v["levre"]) - e
        return [(droit * 0.96, fond), (droit, v["hauteur"])]
    (ra, za), (rb, zb) = c[-2], c[-1]
    L = math.hypot(rb - ra, zb - za)
    haut = (max(0.001, rb - e * (zb - za) / L), zb + e * (rb - ra) / L)            # d'équerre à la paroi : une lèvre évasée garde son épaisseur
    q = [p for p in ecarter(c, e) if p[1] > fond + 0.15 * e and math.hypot(p[0] - haut[0], p[1] - haut[1]) > 0.25 * e and p[1] < max(haut[1], zb)]
    q.append(haut)
    r0 = max(0.0008, q[0][0] - 0.8 * (q[0][1] - fond) - 0.15 * e)
    r0, d = min(r0, q[0][0]), dehors(v)
    while r0 > 0.002 and min(_distance((r0, fond), a, b) for a, b in zip(d, d[1:])) < 0.99 * e:       # le coin du fond ne perce pas le talon
        r0 *= 0.97
    return [(r0, fond)] + q


def _levre(a, b, n=4):
    """Demi-rond qui relie le dehors au dedans par-dessus la lèvre."""
    cr, cz, ur, uz = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0, (a[0] - b[0]) / 2.0, (a[1] - b[1]) / 2.0
    return [(cr + ur * math.cos(t) - 0.8 * uz * math.sin(t), cz + uz * math.cos(t) + 0.8 * ur * math.sin(t)) for t in [PI * i / n for i in range(1, n)]]


def _echantillon(pts, n):
    """Au plus n points, serrés où la courbe tourne : on retire ceux qui n'apportent rien."""
    pts = list(pts)
    while len(pts) > n:
        i = min(range(1, len(pts) - 1), key=lambda i: _distance(pts[i], pts[i - 1], pts[i + 1]))
        del pts[i]
    return pts


# ----------------------------------------------------------------------------
# Volumes
# ----------------------------------------------------------------------------
def _onde(v):
    """f(angle, z) -> facteur du rayon : main du potier (anneaux et léger faux-rond), tirée de la graine. 1 partout à zéro."""
    a = v["irregularites"]
    if a <= 0:
        return lambda t, z: 1.0
    g = random.Random(int(v.get("graine") or 1))
    p = [g.uniform(0, 2 * PI) for _i in range(6)]
    h = v["hauteur"]
    tours = max(5.0, h / 0.012)
    return lambda t, z: 1.0 + a * (0.006 * math.sin(2 * t + p[0] + 1.5 * z / h) + 0.005 * math.sin(3 * t + p[1] - 2.5 * z / h) +
                                   0.0045 * math.sin(2 * PI * tours * min(1.0, z / h) + t + p[2]) * math.sin(PI * min(1.0, z / h)) ** 0.5 +
                                   0.006 * math.sin(4.2 * z / h + p[3]) * math.sin(PI * min(1.0, z / h)))


def _bec(v):
    """f(angle, z) -> avancée du bec, en mètres : la lèvre est tirée d'un côté (vers -x)."""
    if not v["bec"]:
        return lambda t, z: 0.0
    h, L = v["hauteur"], 0.42 * v["levre"] / 2.0

    def f(t, z):
        s = max(0.0, (z / h - 0.80) / 0.20)
        d = abs((t - PI + PI) % (2 * PI) - PI)
        return L * s * s * math.exp(-(d / 0.36) ** 2) - 0.16 * L * s * s * math.exp(-((d - 0.75) / 0.3) ** 2)
    return f


def morceaux(v, finesse="complet"):
    n, m = FINESSES[finesse]
    ext, inte = _echantillon(dehors(v), m + (10 if v["jambe"] else 0)), _echantillon(dedans(v), int(0.7 * m))
    prof = ext + _levre(ext[-1], inte[-1], 4 if finesse != "silhouette" else 2) + list(reversed(inte))
    th = [2 * PI * j / n for j in range(n)]
    onde, bec = _onde(v), _bec(v)
    rangs = [[(max(0.0004, r * onde(t, z) + bec(t, min(z, v["hauteur"]))), z) for t in th] for r, z in prof]
    if v["coulure"]:
        i = _couler(v, rangs, ext, th, onde, bec)
    S, F = T._fermer(rangs, [th] * len(rangs))
    if v["coulure"]:           # le dedans et la lèvre sont émaillés, le dehors jusqu'au bord de la coulure
        c = (len(rangs) - 1) * n
        out = [("corps",) + _garder(S, F[:i * n] + F[c:c + n // 2]), ("coulure",) + _garder(S, F[i * n:c] + F[c + n // 2:])]
    else:
        out = [("corps", S, F)]
    if v["anse"]:
        for s in ((1.0,) if v["anse"] == "une" else (1.0, -1.0)):
            out.append(("anse",) + anse(v, s, finesse))
    if v["couvercle"]:
        out.append(("couvercle",) + couvercle(v, n))
    return out


def _garder(S, F):
    """Les faces F et leurs seuls sommets."""
    ou = {}
    for f in F:
        for a in f:
            ou.setdefault(a, len(ou))
    return [S[a] for a in sorted(ou, key=ou.get)], [tuple(ou[a] for a in f) for f in F]


def _couler(v, rangs, ext, th, onde, bec):
    """Déplace les rangs du dehors pour que l'un d'eux suive le bord de l'émail versé par le haut ; rend le numéro de ce rang."""
    h, z0 = v["hauteur"], v["jambe"] * v["hauteur"]
    g = random.Random(77 + int(v.get("graine") or 1))
    langues = [(2 * PI * (k + g.uniform(-.3, .3)) / 7.0, g.uniform(.15, 1.0), g.uniform(.13, .26)) for k in range(7)]
    H = h - z0
    bord = lambda t: z0 + H * (0.70 - 0.30 * max(a * math.exp(-(((t - c + PI) % (2 * PI) - PI) / l) ** 2) for c, a, l in langues))
    m = len(ext)
    i = min(range(1, m - 1), key=lambda q: abs(ext[q][1] - (z0 + 0.62 * H)))
    zi, bas = ext[i][1], max(z0 + v["talon"], ext[1][1]) + 1e-6
    for q in range(1, m - 1):
        z = ext[q][1]
        if z <= bas:
            continue
        for j, t in enumerate(th):
            b = max(bas + 0.02 * H, bord(t))
            w = bas + (z - bas) * (b - bas) / (zi - bas) if q <= i else b + (z - zi) * (h - b) / (h - zi)
            rangs[q][j] = (max(0.0004, rayon_a(ext, w) * onde(t, w) + bec(t, w)), w)
    return i


def taille(v):
    """(largeur, profondeur, hauteur) hors tout."""
    P = [p for _n, S, _F in morceaux(v, "silhouette") for p in S]
    return tuple(max(p[i] for p in P) - min(p[i] for p in P) for i in range(3))


def rayon_a(pts, z):
    """Rayon du profil à la hauteur z."""
    for a, b in zip(pts, pts[1:]):
        if min(a[1], b[1]) - 1e-9 <= z <= max(a[1], b[1]) + 1e-9 and abs(a[1] - b[1]) > 1e-9:
            return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
    return pts[-1][0]


def anse(v, sens, finesse):
    """Boucle aplatie, du col à la panse ; ses deux bouts épousent la paroi et y entrent sans la traverser."""
    c, h, e = _corps(v), v["hauteur"], v["epaisseur"]
    haut, bas = min(0.90, v["z_col"] + 0.02) * h, max(0.18, 0.72 * v["z_panse"]) * h
    ra, rb = rayon_a(c, haut), rayon_a(c, bas)
    large = min(0.034, max(0.011, 0.11 * h))
    ep = 0.42 * large
    sortie = min(0.055, max(0.024, 0.13 * h))
    H = haut - bas
    ventre = max(rayon_a(c, bas + 0.05 * i * H) for i in range(14))        # ce que l'anse doit contourner
    pic, zp = max(ra + sortie, 0.35 * ra + 0.65 * rb + sortie, ventre + 0.70 * sortie), haut - 0.36 * H
    P = [[(ra - 0.45 * e, haut), (ra + 0.62 * (pic - ra), haut + 0.10 * H), (pic, zp + 0.24 * H), (pic, zp)],
         [(pic, zp), (pic, zp - 0.34 * H), (rb + 0.75 * sortie, bas + 0.13 * H), (rb - 0.45 * e, bas)]]
    k = {"silhouette": 8, "intermediaire": 16, "complet": 26}[finesse]
    axe = _bezier(P, k)
    cotes = 12 if finesse == "complet" else 8
    S, F = [], []
    N = len(axe)
    for i, (r, z) in enumerate(axe):
        a, b = axe[max(0, i - 1)], axe[min(N - 1, i + 1)]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        nr, nz = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        s = abs(2.0 * i / (N - 1) - 1.0)
        g = 1.0 + 0.35 * s ** 4
        for j in range(cotes):
            t = 2 * PI * j / cotes
            x, y = 0.5 * ep * g * math.cos(t), 0.5 * large * g * math.sin(t)
            X, Z = r + nr * x, z + nz * x
            fond = math.sqrt(max(0.0, (rayon_a(c, Z) - 0.45 * e) ** 2 - y * y))       # à mi-paroi
            S.append((sens * (fond if i in (0, N - 1) else max(X, fond)), sens * y, Z))
    for i in range(N - 1):
        for j in range(cotes):
            q = (j + 1) % cotes
            F.append((i * cotes + j, (i + 1) * cotes + j, (i + 1) * cotes + q, i * cotes + q))
    for i, inv in ((0, 0), (N - 1, 1)):
        o = len(S)
        S.append((sens * axe[i][0], 0.0, axe[i][1]))
        for j in range(0, cotes, 2):
            f = (o, i * cotes + j, i * cotes + (j + 1) % cotes, i * cotes + (j + 2) % cotes)
            F.append(tuple(reversed(f)) if inv else f)
    if T.volume(S, F) < 0:
        F = [tuple(reversed(f)) for f in F]
    return S, F


def _bezier(morceaux_, k):
    """Points d'une suite de courbes de Bézier, 2,5 k par morceau."""
    out, n = [morceaux_[0][0]], 5 * k // 2
    for A, B, C_, D in morceaux_:
        for i in range(1, n + 1):
            t = i / float(n)
            w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
            out.append(tuple(sum(q * p[j] for q, p in zip(w, (A, B, C_, D))) for j in (0, 1)))
    return out


def couvercle(v, n):
    """Couvercle bombé posé sur la lèvre, une feuillure qui entre dans le col, et son bouton d'un seul tenant, s'il en a un."""
    e, h, R = v["epaisseur"], v["hauteur"], 0.5 * v["levre"]
    b = dedans(v)[-1]
    z0 = max([h, b[1]] + [z for _r, z in _levre(_corps(v)[-1], b, 8)])          # posé sur l'arrondi de la lèvre
    d, bt = 0.30 * R, max(0.008, 0.20 * R)
    jeu = max(0.004, min(r for r, z in dedans(v) if z > h - 2.5 * e) - 0.0012)
    p = [(jeu - e, z0 - 1.6 * e), (jeu, z0 - 1.6 * e), (jeu, z0), (R + 0.3 * e, z0), (R + 0.3 * e, z0 + 0.6 * e)]
    for i in range(1, 9):
        a = PI / 2.0 * i / 9.0
        p.append(((R + 0.3 * e - 0.45 * bt) * math.cos(a) + 0.45 * bt, z0 + 0.6 * e + d * math.sin(a)))
    zt = z0 + 0.6 * e + d
    if not v["bouton"]:
        p = p[:5] + [(max(0.0005, (R + 0.3 * e) * math.cos(PI / 2.0 * i / 12.0)), z0 + 0.6 * e + d * math.sin(PI / 2.0 * i / 12.0)) for i in range(1, 13)]
        th = [2 * PI * j / n for j in range(n)]
        return T._fermer([[q] * n for q in p], [th] * len(p))
    p.append((0.45 * bt, zt))
    for i in range(1, 9):
        a = -1.1 + (PI / 2.0 + 1.1) * i / 8.0
        p.append((max(0.0005, bt * math.cos(a)), zt + 0.89 * bt + bt * math.sin(a)))
    th = [2 * PI * j / n for j in range(n)]
    return T._fermer([[q] * n for q in p], [th] * len(p))
