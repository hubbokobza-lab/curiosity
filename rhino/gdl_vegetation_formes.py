# -*- coding: utf-8 -*-
"""Végétation : formes des plantes, en Python pur (aucun appel à Rhino : tools/test_vegetation.py).

Deux générateurs.

Arbres et arbustes : méthode de Weber et Penn (« Creation and Rendering of Realistic Trees »,
SIGGRAPH 1995), celle que reprend Sapling Tree Gen de Blender. Écrite ici d'après l'article, sans
rien reprendre du module de Blender. Un tronc, puis des niveaux de branches ; par niveau : nombre,
longueur (relative au parent, pondérée par la forme de la couronne), angle de départ, rotation
autour du parent, courbure par segment, divisions, effilement ; attraction verticale ; feuilles au
dernier niveau. Une « feuille » est ici un bouquet (un quadrilatère) : c'est ce qui tient le poids.

Touffes (herbe, graminées, vivaces, buissons) : des couches d'éléments types répétés autour d'un
pied avec variation : brins, feuilles, frondes, tiges fleuries, ou masse de feuillage (buisson).

Sortie : un Maillage par plante, en mètres, pied à l'origine, une partie par matière (bois,
feuilles, fleurs…). Trois niveaux de détail, avec un plafond de faces tenu (PLAFONDS) :
    silhouette      enveloppe de la couronne et tronc : plan masse
    intermediaire   charpente et gros bouquets
    complet         branches, rameaux et feuillage
"""
from __future__ import division, print_function, absolute_import
import math, random

VERSION = "2"
HAUT = (0.0, 0.0, 1.0)
DETAILS = [("silhouette", "Silhouette (plan masse)"), ("intermediaire", "Intermédiaire"),
           ("complet", "Feuillage complet")]
SAISONS = [("ete", "Été"), ("automne", "Automne"), ("hiver", "Hiver (caducs sans feuilles)")]
GENRES = [("arbre", "Arbre"), ("arbuste", "Arbuste"), ("touffe", "Touffe")]
# Les six familles demandées (le genre dit comment la plante est construite, la famille où on la range)
FAMILLES = [("arbre", "Arbres"), ("arbuste", "Arbustes"), ("buisson", "Buissons"), ("vivace", "Vivaces"),
            ("graminee", "Graminées"), ("herbe", "Herbe")]
_FAMILLE_TOUFFE = {"pelouse": "herbe", "prairie": "herbe", "stipa": "graminee", "miscanthus": "graminee",
                   "lavande": "vivace", "fougere": "vivace", "hosta": "vivace", "gaura": "vivace",
                   "buis": "buisson", "hortensia": "buisson"}
# Plafond de faces par plante (une face = un triangle ou un quadrilatère du maillage Rhino)
PLAFONDS = {
    "arbre": {"silhouette": 150, "intermediaire": 2500, "complet": 15000},
    "arbuste": {"silhouette": 150, "intermediaire": 1500, "complet": 8000},
    "touffe": {"silhouette": 40, "intermediaire": 400, "complet": 3000},
}
AUTOMNE = (204, 128, 44)
SEC = (190, 170, 120)


# ----------------------------------------------------------------------------
# Vecteurs (triplets)
# ----------------------------------------------------------------------------
def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _long(a):
    return math.sqrt(_dot(a, a))


def _unit(a, defaut=HAUT):
    l = _long(a)
    return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-12 else defaut


def _rot(v, axe, ang):
    """v tourné de ang (radians) autour de l'axe unitaire."""
    c, s = math.cos(ang), math.sin(ang)
    d = _dot(axe, v) * (1.0 - c)
    cr = _cross(axe, v)
    return (v[0] * c + cr[0] * s + axe[0] * d, v[1] * c + cr[1] * s + axe[1] * d,
            v[2] * c + cr[2] * s + axe[2] * d)


def _rot_repere(rep, axe, ang):
    return (_rot(rep[0], axe, ang), _rot(rep[1], axe, ang), _rot(rep[2], axe, ang))


def _tx(rep, ang):
    """Repère tourné autour de son propre axe x (sans produit vectoriel : c'est le calcul le plus
    répété du générateur)."""
    c, s = math.cos(ang), math.sin(ang)
    x, y, z = rep
    return (x, (y[0] * c + z[0] * s, y[1] * c + z[1] * s, y[2] * c + z[2] * s),
            (z[0] * c - y[0] * s, z[1] * c - y[1] * s, z[2] * c - y[2] * s))


def _ty(rep, ang):
    c, s = math.cos(ang), math.sin(ang)
    x, y, z = rep
    return ((x[0] * c - z[0] * s, x[1] * c - z[1] * s, x[2] * c - z[2] * s), y,
            (z[0] * c + x[0] * s, z[1] * c + x[1] * s, z[2] * c + x[2] * s))


def _tz(rep, ang):
    c, s = math.cos(ang), math.sin(ang)
    x, y, z = rep
    return ((x[0] * c + y[0] * s, x[1] * c + y[1] * s, x[2] * c + y[2] * s),
            (y[0] * c - x[0] * s, y[1] * c - x[1] * s, y[2] * c - x[2] * s), z)


def _melange(a, b, t):
    return tuple(int(round(a[k] + (b[k] - a[k]) * t)) for k in range(3))


# ----------------------------------------------------------------------------
# Maillage
# ----------------------------------------------------------------------------
class Maillage(object):
    """parts : {matière: (sommets, faces)} ; faces : triplets ou quadruplets d'indices."""

    def __init__(self):
        self.parts = {}
        self.ordre = []
        self.couleurs = {}
        self.hauteur = 0.0
        self.rayon = 0.0

    def part(self, matiere):
        if matiere not in self.parts:
            self.parts[matiere] = ([], [])
            self.ordre.append(matiere)
        return self.parts[matiere]

    def nb_faces(self):
        return sum(len(self.parts[m][1]) for m in self.ordre)

    def nb_sommets(self):
        return sum(len(self.parts[m][0]) for m in self.ordre)

    def mesurer(self):
        h = r = 0.0
        for m in self.ordre:
            for p in self.parts[m][0]:
                if p[2] > h:
                    h = p[2]
                d = p[0] * p[0] + p[1] * p[1]
                if d > r:
                    r = d
        self.hauteur, self.rayon = h, math.sqrt(r)


def _echantillon(pts, maxi):
    """Au plus maxi segments, extrémités gardées."""
    n = len(pts) - 1
    if n <= maxi or maxi < 1:
        return pts
    idx = sorted(set(int(round(i * n / float(maxi))) for i in range(maxi + 1)))
    return [pts[i] for i in idx]


def _cout_tube(nb_pts, cotes):
    return cotes * (nb_pts - 1)


POINTE = 0.04       # largeur gardée au bout d'un brin, d'une palme ou d'un rameau, en part de la largeur voisine


def _tube(part, pts, cotes):
    """Tube à facettes le long de pts = [(position, repère, rayon)] ; bout presque en pointe : autant de faces qu'une vraie
    pointe, mais à quatre côtés."""
    S, F = part
    n = len(pts)
    prec = None
    for i in range(n):
        p, rep, r = pts[i]
        if i == n - 1 and i:
            r = POINTE * pts[i - 1][2]
        base = len(S)
        for j in range(cotes):
            a = 2.0 * math.pi * j / cotes
            ca, sa = math.cos(a) * r, math.sin(a) * r
            S.append((p[0] + rep[0][0] * ca + rep[1][0] * sa, p[1] + rep[0][1] * ca + rep[1][1] * sa,
                      max(0.0, p[2] + rep[0][2] * ca + rep[1][2] * sa)))
        if prec is not None:
            for j in range(cotes):
                j2 = (j + 1) % cotes
                F.append((prec + j, prec + j2, base + j2, base + j))
        prec = base


def _losange(part, p, d, c, l, w):
    """Bouquet de feuilles : losange de longueur l (selon d) et de largeur w (selon c), une face."""
    S, F = part
    k = len(S)
    m = (p[0] + d[0] * l * 0.45, p[1] + d[1] * l * 0.45, p[2] + d[2] * l * 0.45)
    S.append(p)
    S.append((m[0] + c[0] * w * 0.5, m[1] + c[1] * w * 0.5, m[2] + c[2] * w * 0.5))
    S.append((p[0] + d[0] * l, p[1] + d[1] * l, p[2] + d[2] * l))
    S.append((m[0] - c[0] * w * 0.5, m[1] - c[1] * w * 0.5, m[2] - c[2] * w * 0.5))
    F.append((k, k + 1, k + 2, k + 3))


def _boule(part, c, rx, rz, tours=6, rangs=4, zmin=None):
    """Ellipsoïde à facettes (tours x rangs), coupé sous zmin."""
    S, F = part
    haut = len(S)
    S.append((c[0], c[1], c[2] + rz))
    anneaux = []
    for i in range(1, rangs):
        a = math.pi * i / rangs
        z = c[2] + rz * math.cos(a)
        r = rx * math.sin(a)
        if zmin is not None and z < zmin:
            z = zmin
        base = len(S)
        for j in range(tours):
            b = 2.0 * math.pi * j / tours
            S.append((c[0] + r * math.cos(b), c[1] + r * math.sin(b), z))
        anneaux.append(base)
    bas = len(S)
    S.append((c[0], c[1], max(c[2] - rz, zmin) if zmin is not None else c[2] - rz))
    for j in range(tours):
        F.append((haut, anneaux[0] + j, anneaux[0] + (j + 1) % tours))
    for a, b in zip(anneaux, anneaux[1:]):
        for j in range(tours):
            j2 = (j + 1) % tours
            F.append((a + j, b + j, b + j2, a + j2))
    for j in range(tours):
        F.append((bas, anneaux[-1] + (j + 1) % tours, anneaux[-1] + j))


def _boule_carree(part, c, r, rz, n):
    """Boule en quadrilatères seulement : un cube découpé n x n par face, gonflé sur la sphère (6 n² faces, sans pôle).
    n = 1 : le cube est posé sur un coin, pour se lire comme une boule à facettes et non comme une boîte."""
    S, F = part
    if n == 1:
        k = len(S)
        S.extend([(c[0], c[1], c[2] + rz), (c[0], c[1], c[2] - rz)])
        for j in range(6):
            a = math.pi * j / 3
            S.append((c[0] + 0.943 * r * math.cos(a), c[1] + 0.943 * r * math.sin(a), c[2] + (rz if j % 2 == 0 else -rz) / 3.0))
        for j in (0, 2, 4):
            F.append((k, k + 2 + j, k + 3 + j, k + 2 + (j + 2) % 6))
            F.append((k + 1, k + 3 + j, k + 2 + j, k + 2 + (j + 5) % 6))
        return
    vus = {}

    def sommet(q):
        if q not in vus:
            x, y, z = [math.tan(0.25 * math.pi * (2.0 * v / n - 1.0)) for v in q]
            l = r / math.sqrt(x * x + y * y + z * z)
            vus[q] = len(S)
            S.append((c[0] + x * l, c[1] + y * l, c[2] + z * l * rz / r))
        return vus[q]
    for axe in range(3):
        for bout in (0, n):
            for i in range(n):
                for j in range(n):
                    f = []
                    for u, v in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        q = [u, v]
                        q.insert(axe, bout)
                        f.append(sommet(tuple(q)))
                    F.append(tuple(f if (bout == n) == (axe != 1) else f[::-1]))


def _enveloppe(part, pts, bandes, secteurs, sol=False):
    """Silhouette : enveloppe des points autour de leur axe vertical moyen (rayon par bande de
    hauteur et par secteur). sol : la base est au sol (touffes), ouverte en dessous."""
    if len(pts) < 4:
        return
    S, F = part
    n = float(len(pts))
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    z0 = 0.0 if sol else min(p[2] for p in pts)
    z1 = max(p[2] for p in pts)
    if sol:   # touffe : le haut de la masse, pas la plus haute hampe
        zs = sorted(p[2] for p in pts)
        z1 = zs[int(0.92 * (len(zs) - 1))]
    if z1 - z0 < 1e-6:
        z1 = z0 + 0.01
    cases = [[[] for _s in range(secteurs)] for _b in range(bandes)]
    for p in pts:
        b = min(bandes - 1, max(0, int((p[2] - z0) / (z1 - z0) * bandes)))
        dx, dy = p[0] - cx, p[1] - cy
        s = int((math.atan2(dy, dx) + math.pi) / (2 * math.pi) * secteurs) % secteurs
        cases[b][s].append(math.sqrt(dx * dx + dy * dy))
    r = []
    for b in range(bandes):   # rayon : huit points sur dix sont dedans (pas la branche qui dépasse)
        ligne = []
        for s in range(secteurs):
            l = sorted(cases[b][s])
            ligne.append(l[int(0.8 * (len(l) - 1))] if l else 0.0)
        r.append(ligne)
    for b in range(bandes):  # lissage : un secteur vide ou une branche isolée ne font pas de pic
        moy = sum(r[b]) / secteurs
        ligne = r[b]
        r[b] = [0.45 * ligne[s] + 0.18 * (ligne[s - 1] + ligne[(s + 1) % secteurs]) + 0.09 * moy
                for s in range(secteurs)]
    rmax = max(max(l) for l in r) or 0.01
    if sol:   # touffe : une masse posée au sol, pas une gerbe sur un pied
        r = [[max(v, 0.6 * rmax) for v in ligne] for ligne in r]
    anneaux = []
    if sol:
        base = len(S)
        for s in range(secteurs):
            a = -math.pi + 2 * math.pi * (s + 0.5) / secteurs
            rr = max(r[0][s], 0.05 * rmax)
            S.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z0))
        anneaux.append(base)
    for b in range(bandes):
        z = z0 + (z1 - z0) * (b + 0.5) / bandes
        base = len(S)
        for s in range(secteurs):
            a = -math.pi + 2 * math.pi * (s + 0.5) / secteurs
            rr = max(r[b][s], 0.05 * rmax)
            S.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z))
        anneaux.append(base)
    for a, b in zip(anneaux, anneaux[1:]):
        for s in range(secteurs):
            s2 = (s + 1) % secteurs
            F.append((a + s, a + s2, b + s2, b + s))
    haut = len(S)
    S.append((cx, cy, z1))
    for s in range(secteurs):
        F.append((anneaux[-1] + s, anneaux[-1] + (s + 1) % secteurs, haut))
    if not sol:
        bas = len(S)
        S.append((cx, cy, z0))
        for s in range(secteurs):
            F.append((anneaux[0] + (s + 1) % secteurs, anneaux[0] + s, bas))


# ----------------------------------------------------------------------------
# Arbres : Weber et Penn
# ----------------------------------------------------------------------------
def rapport_forme(forme, r):
    """Longueur relative des branches selon leur place dans la couronne (r = 1 en bas, 0 en haut)."""
    r = max(0.0, min(1.0, r))
    if forme == 0:    # conique
        return 0.2 + 0.8 * r
    if forme == 1:    # sphérique
        return 0.2 + 0.8 * math.sin(math.pi * r)
    if forme == 2:    # hémisphérique
        return 0.2 + 0.8 * math.sin(0.5 * math.pi * r)
    if forme == 3:    # cylindrique
        return 1.0
    if forme == 4:    # cylindrique effilé
        return 0.5 + 0.5 * r
    if forme == 5:    # flamme
        return r / 0.7 if r <= 0.7 else (1.0 - r) / 0.3
    if forme == 6:    # conique inversé (parasol)
        return 1.0 - 0.8 * r
    return 0.5 + 0.5 * r / 0.7 if r <= 0.7 else 0.5 + 0.5 * (1.0 - r) / 0.3   # flamme douce


ARBRE_DEFAUT = {
    "forme": 1, "base": 0.25, "niveaux": 3, "ratio": 0.02, "ratio_puissance": 1.2, "evasement": 0.6,
    "troncs": 1, "ecart_troncs": 18.0, "hauteur_v": 0.1,
    "longueur": [1.0, 0.45, 0.45, 0.3], "longueur_v": [0.0, 0.08, 0.08, 0.0],
    "effilement": [1.0, 1.0, 1.0, 1.0], "segments": [8, 5, 3, 1],
    "courbe": [0.0, 0.0, 0.0, 0.0], "courbe_retour": [0.0, 0.0, 0.0, 0.0], "courbe_v": [15.0, 50.0, 40.0, 0.0],
    "divisions": [0.0, 0.0, 0.0, 0.0], "angle_division": [25.0, 25.0, 0.0, 0.0],
    "angle_division_v": [8.0, 8.0, 0.0, 0.0],
    "angle": [0.0, 55.0, 45.0, 45.0], "angle_v": [0.0, -15.0, 10.0, 10.0],
    "rotation": [0.0, 140.0, 140.0, 137.5], "rotation_v": [0.0, 25.0, 25.0, 0.0],
    "branches": [0, 20, 12, 0], "attraction": [0.0, 0.2, 0.2, 0.0],
    "feuilles": 10, "feuille_forme": "ovale", "feuille_taille": 0.35, "feuille_ratio": 0.6,
    "feuille_angle": 50.0, "caduc": 1, "palmes": 0, "palme_longueur": 3.0, "palme_largeur": 0.8,
    "couleurs": {"bois": (104, 86, 68), "feuilles": (86, 128, 62)},
}


class _Tige(object):
    __slots__ = ("niveau", "pts", "longueur", "rayon", "debut", "rel")

    def __init__(self, niveau, longueur, rayon, debut, rel):
        self.niveau, self.longueur, self.rayon, self.debut, self.rel = niveau, longueur, rayon, debut, rel
        self.pts = []

    def en(self, t):
        """(position, repère, rayon) à la fraction t de la tige entière."""
        n = len(self.pts) - 1
        f = (t - self.debut) / max(1e-9, 1.0 - self.debut) * n
        f = max(0.0, min(float(n), f))
        i = min(n - 1, int(f))
        a, b = self.pts[i], self.pts[i + 1]
        u = f - i
        return (_add(a[0], _mul(_sub(b[0], a[0]), u)), b[1], a[2] + (b[2] - a[2]) * u)


class Squelette(object):
    """Charpente d'un arbre : tiges, bouquets de feuilles, palmes."""

    def __init__(self, e, rnd, courbure=1.0, densite=1.0):
        self.e, self.rnd, self.courbure, self.densite = e, rnd, courbure, densite
        self.tiges, self.feuilles, self.palmes = [], [], []
        self.err = [0.0, 0.0, 0.0, 0.0]
        self.hauteur = e["hauteur"] * (1.0 + self._alea() * e["hauteur_v"])
        L = self.hauteur * e["longueur"][0]
        R = L * e["ratio"]
        nt = max(1, int(e["troncs"]))
        for k in range(nt):
            rep = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), HAUT)
            pos = (0.0, 0.0, 0.0)
            lon, ray = L, R
            if nt > 1:  # cépée : les troncs partent du sol en s'écartant
                tour = 2 * math.pi * (k + 0.3 * self._alea()) / nt
                rep = _rot_repere(rep, HAUT, tour)
                rep = _tx(rep, math.radians(e["ecart_troncs"] * (1.0 + 0.3 * self._alea())))
                pos = _mul(rep[1], -R * 0.8)
                lon = L * (1.0 - 0.25 * self.rnd.random())
                ray = R * 0.75
            self._pousser(0, pos, rep, lon, ray, 0, 1.0, 0.0)
        if e["palmes"]:
            self._couronne_palmes()
        # la couronne dépasse le tronc : facteur qui ramène l'arbre à sa hauteur (le même pour les
        # trois niveaux de détail, puisqu'il vient de la charpente)
        haut = max([p[0][2] for t in self.tiges for p in t.pts] + [q[2] for pl in self.palmes for q in pl[0]]
                   + [f[0][2] + f[1][2] * e["feuille_taille"] for f in self.feuilles])
        self.facteur = self.hauteur / haut if haut > 1e-6 else 1.0

    def _alea(self):
        return 2.0 * self.rnd.random() - 1.0

    def _rayon(self, tige, t):
        e = self.e
        r = tige.rayon * max(0.03, 1.0 - e["effilement"][tige.niveau] * t)
        if tige.niveau == 0 and e["evasement"]:
            r *= 1.0 + e["evasement"] * (100.0 ** max(0.0, 1.0 - 8.0 * t) - 1.0) / 100.0
        return r

    def _pousser(self, niveau, pos, rep, longueur, rayon, debut, rel, compens):
        e = self.e
        n = max(1, int(e["segments"][niveau]))
        seg = longueur / n
        tige = _Tige(niveau, longueur, rayon, debut / float(n), rel)
        self.tiges.append(tige)
        tige.pts.append((pos, rep, self._rayon(tige, debut / float(n))))
        fc = self.courbure if niveau >= 1 else 1.0
        c, cr, cv = e["courbe"][niveau], e["courbe_retour"][niveau], e["courbe_v"][niveau]
        att = e["attraction"][niveau]
        for i in range(debut, n):
            if cr:
                a = (c if i < n / 2.0 else cr) / (n / 2.0)
            else:
                a = c / float(n)
            a = a * fc + self._alea() * cv * fc / n + compens
            rep = _tx(rep, math.radians(a))
            rep = _ty(rep, math.radians(self._alea() * cv * fc * 0.5 / n))
            if att:  # attraction verticale : la tige se redresse (ou retombe si att < 0)
                z = rep[2]
                decl = math.acos(max(-1.0, min(1.0, z[2])))
                axe = _cross(z, HAUT)
                if _long(axe) > 1e-6:
                    ang = att * decl / n if att > 0 else att * (math.pi - decl) / n
                    rep = _rot_repere(rep, _unit(axe), ang)
            pos = _add(pos, _mul(rep[2], seg))
            if pos[2] < 0.03 and niveau > 0:
                pos = (pos[0], pos[1], 0.03)
            tige.pts.append((pos, rep, self._rayon(tige, (i + 1) / float(n))))
            if i < n - 1 and e["divisions"][niveau]:
                self.err[niveau] += e["divisions"][niveau]
                nd = int(self.err[niveau])
                self.err[niveau] -= nd
                for _k in range(nd):
                    decl = math.degrees(math.acos(max(-1.0, min(1.0, rep[2][2]))))
                    ad = e["angle_division"][niveau] + self._alea() * e["angle_division_v"][niveau]
                    ad = max(8.0, ad - 0.5 * decl)
                    r2 = _tz(rep, 2 * math.pi * self.rnd.random())
                    r2 = _tx(r2, math.radians(ad))
                    self._pousser(niveau, pos, r2, longueur, rayon, i + 1, rel, -0.5 * ad / (n - i - 1))
        if e["palmes"]:
            return tige
        if niveau + 1 < e["niveaux"]:
            self._ramifier(tige)
        else:
            self._feuiller(tige)
        return tige

    def _ramifier(self, tige):
        e = self.e
        nv = tige.niveau + 1
        base = e["base"] if tige.niveau == 0 else 0.08
        t0, t1 = max(base, tige.debut), 1.0
        if t1 - t0 < 0.03:
            return
        plein = e["branches"][nv] * (1.0 if tige.niveau == 0 else 0.25 + 0.75 * tige.rel)
        nb = int(round(plein * (t1 - t0) / (1.0 - base)))
        if tige.niveau > 0:
            nb = max(1, nb)
        tour = 360.0 * self.rnd.random()
        for j in range(nb):
            t = t0 + (t1 - t0) * (j + 0.5 + 0.3 * self._alea()) / nb
            pos, rep, r = tige.en(t)
            lon = e["longueur"][nv] * (1.0 + self._alea() * e["longueur_v"][nv])
            if tige.niveau == 0:
                rel = rapport_forme(e["forme"], (1.0 - t) / (1.0 - base))
                Lc = tige.longueur * lon * rel
            else:
                rel = 1.0 - 0.6 * t
                Lc = lon * tige.longueur * rel
            if Lc < 0.02 * self.hauteur:
                continue
            rc = min(tige.rayon * (Lc / tige.longueur) ** e["ratio_puissance"], r * 0.85)
            av = e["angle_v"][nv]
            if av >= 0:
                a = e["angle"][nv] + self._alea() * av
            else:  # angle plus ouvert en bas de la couronne, plus fermé en haut
                a = e["angle"][nv] + av * (1.0 - 2.0 * rapport_forme(0, (1.0 - t) / (1.0 - base))) \
                    + 4.0 * self._alea()
            rv = e["rotation"][nv]
            if rv >= 0:
                tour += rv + self._alea() * e["rotation_v"][nv]
                tr = tour
            else:  # branches à plat, d'un côté puis de l'autre
                tr = (90.0 if j % 2 else -90.0) + self._alea() * e["rotation_v"][nv]
            r2 = _tz(rep, math.radians(tr))
            r2 = _tx(r2, math.radians(a))
            self._pousser(nv, pos, r2, Lc, rc, 0, rel, 0.0)

    def _feuiller(self, tige):
        e = self.e
        nb = int(round(e["feuilles"] * self.densite * (0.35 + 0.65 * tige.rel)))
        if nb <= 0:
            return
        tour = 360.0 * self.rnd.random()
        for j in range(nb):
            t = 0.12 + 0.88 * (j + 0.5) / nb
            pos, rep, _r = tige.en(max(t, tige.debut))
            tour += 137.5
            r2 = _tz(rep, math.radians(tour))
            r2 = _tx(r2, math.radians(e["feuille_angle"] * (1.0 + 0.3 * self._alea())))
            d = r2[2]
            c = _cross(d, HAUT)   # le limbe regarde vers le haut : lisible en plan
            c = _unit(c, r2[0]) if _long(c) > 0.2 else r2[0]
            self.feuilles.append((pos, d, c, 1.0 + 0.25 * self._alea()))

    def _couronne_palmes(self):
        e = self.e
        nb = int(e["palmes"])
        for tronc in [t for t in self.tiges if t.niveau == 0]:
            sommet, rep, _r = tronc.pts[-1]
            tour = 2 * math.pi * self.rnd.random()
            for k in range(nb):
                tour += math.radians(137.5)
                f = (k + 0.5) / nb                       # 0 : jeune palme dressée ; 1 : vieille, retombante
                incl = 12.0 + 95.0 * f ** 1.1 + 6.0 * self._alea()
                L = e["palme_longueur"] * (0.75 + 0.25 * math.sin(math.pi * min(1.0, f + 0.25))) \
                    * (1.0 + 0.1 * self._alea())
                az = (math.cos(tour), math.sin(tour), 0.0)
                cote = (-math.sin(tour), math.cos(tour), 0.0)
                ret = (45.0 + 35.0 * f) * self.courbure
                pts, n, p = [sommet], 10, sommet
                for i in range(n):
                    a = math.radians(incl + ret * ((i + 0.5) / n) ** 1.5)
                    d = _add(_mul(HAUT, math.cos(a)), _mul(az, math.sin(a)))
                    p = _add(p, _mul(d, L / n))
                    pts.append(p)
                self.palmes.append((pts, cote, e["palme_largeur"]))


def _palme(part, pts, cote, largeur, segs):
    """Palme : deux limbes en V de part et d'autre de la nervure."""
    S, F = part
    pts = _echantillon(pts, segs)
    n = len(pts) - 1
    prec = None
    for i, p in enumerate(pts):
        t = i / float(n)
        w = largeur * 0.5 * (math.sin(math.pi * (0.1 + 0.9 * t)) ** 0.6 if i < n else POINTE)   # jamais nul : Rhino refuserait la face
        bas = (0.0, 0.0, -0.35 * w)
        k = len(S)
        S.append(p)
        S.append(_add(_add(p, _mul(cote, w)), bas))
        S.append(_add(_add(p, _mul(cote, -w)), bas))
        if prec is not None:
            F.append((prec, prec + 1, k + 1, k))
            F.append((prec, k, k + 2, prec + 2))
        prec = k


# côtés des tubes par niveau de tige, et segments gardés
_COTES = {"complet": [8, 5, 3, 3], "intermediaire": [5, 3, 3, 0], "silhouette": [5, 0, 0, 0]}
_SEGS = {"complet": [12, 6, 2, 1], "intermediaire": [5, 3, 1, 1], "silhouette": [3, 1, 1, 1]}
_PART_BOIS = {"complet": 0.4, "intermediaire": 0.4, "silhouette": 0.5}


def arbre(e, rnd, detail, plafond, courbure=1.0, densite=1.0, saison="ete"):
    sq = Squelette(e, rnd, courbure, densite)
    m = Maillage()
    couleurs = dict(e["couleurs"])
    nu = saison == "hiver" and e["caduc"]
    if saison == "automne" and e["caduc"]:
        couleurs["feuilles"] = _melange(couleurs["feuilles"], AUTOMNE, 0.75)
    m.couleurs = couleurs
    feuilles = [] if nu else sq.feuilles
    palmes = sq.palmes
    faces_feuille = 2 if e["feuille_forme"] == "aiguilles" else 1
    bois = m.part("bois")
    # -- bois : les tiges les plus grosses d'abord, dans la part du plafond réservée au bois
    reste = plafond if (nu or not (feuilles or palmes)) else int(plafond * _PART_BOIS[detail])
    if detail == "silhouette":
        reste = min(reste, plafond - 60)
    cotes, segs = _COTES[detail], _SEGS[detail]
    if nu and detail != "silhouette":   # arbre nu : on montre aussi les rameaux
        cotes = [cotes[0], cotes[1], 3, 3]
    for tige in sorted(sq.tiges, key=lambda t: (t.niveau, -t.rayon * t.longueur)):
        c = cotes[min(3, tige.niveau)]
        if not c:
            continue
        pts = _echantillon(tige.pts, segs[min(3, tige.niveau)])
        cout = _cout_tube(len(pts), c)
        if cout > reste:
            if tige.niveau == 0 and reste >= 3 * (len(pts) - 1):
                c = 3
                cout = _cout_tube(len(pts), c)
            else:
                continue
        _tube(bois, pts, c)
        reste -= cout
    libre = plafond - m.nb_faces()
    # -- silhouette : enveloppe du feuillage
    if detail == "silhouette":
        pts = [f[0] for f in sq.feuilles] + [_add(f[0], _mul(f[1], e["feuille_taille"])) for f in sq.feuilles]
        for p in sq.palmes:
            pts.extend(p[0])
        if nu:   # en hiver : pas de masse, quelques charpentières
            return _fin(m, sq.facteur)
        _enveloppe(m.part("feuilles"), pts, 5, 8)
        return _fin(m, sq.facteur)
    # -- palmes
    if palmes:
        fp = m.part("feuilles")
        sp = 10 if detail == "complet" else 4
        while sp > 2 and len(palmes) * sp * 2 > libre:
            sp -= 1
        for pts, cote, w in palmes[:max(0, libre // (2 * sp))]:
            _palme(fp, pts, cote, w, sp)
        return _fin(m, sq.facteur)
    # -- feuillage : s'il y a plus de bouquets que le plafond n'en laisse, on en garde un sur k,
    #    agrandis d'autant, pour que la couronne reste aussi couverte
    total = len(feuilles)
    if total:
        garde = min(total, libre // faces_feuille)
        if garde > 0:
            k = min(3.0, math.sqrt(total / float(garde)))
            fp = m.part("feuilles")
            l0, w0 = e["feuille_taille"] * k, e["feuille_taille"] * e["feuille_ratio"] * k
            for i in range(garde):
                pos, d, c, s = feuilles[int(i * total / float(garde))]
                if faces_feuille == 2:   # bouquet d'aiguilles : deux losanges croisés
                    _losange(fp, pos, d, c, l0 * s, w0 * s)
                    _losange(fp, pos, d, _unit(_cross(d, c), HAUT), l0 * s, w0 * s)
                else:
                    _losange(fp, pos, d, c, l0 * s, w0 * s)
    return _fin(m, sq.facteur)


def _fin(m, facteur=1.0):
    if facteur != 1.0:
        for nom in m.ordre:
            S = m.parts[nom][0]
            for i in range(len(S)):
                p = S[i]
                S[i] = (p[0] * facteur, p[1] * facteur, p[2] * facteur)
    for nom in m.ordre:   # rien sous le sol
        S = m.parts[nom][0]
        for i in range(len(S)):
            if S[i][2] < 0.0:
                S[i] = (S[i][0], S[i][1], 0.0)
    for nom in list(m.ordre):
        if not m.parts[nom][1]:
            del m.parts[nom]
            m.ordre.remove(nom)
    m.mesurer()
    return m


# ----------------------------------------------------------------------------
# Touffes
# ----------------------------------------------------------------------------
COUCHE_DEFAUT = {
    "genre": "brins", "nombre": 100, "hauteur": 0.4, "hauteur_v": 0.25, "largeur": 0.01,
    "ecart": 15.0, "ecart_v": 12.0, "retombee": 40.0, "retombee_v": 0.3, "rayon": 0.1,
    "segments": 3, "matiere": "feuilles", "petiole": 0.0,
    "epi": "", "epi_longueur": 0.06, "epi_rayon": 0.01, "epi_matiere": "fleurs", "feuilles_tige": 0,
    # massif
    "feuilles": 1000, "feuille_taille": 0.05, "ebouriffe": 0.2, "aplati": 1.0,
    "fleurs": 0, "fleur_rayon": 0.08,
}


def _epine(p0, az, incl, ret, L, n):
    """Ligne d'un brin : part de p0, penché de incl (degrés) vers l'azimut az, et retombe de ret."""
    rad = (math.cos(az), math.sin(az), 0.0)
    pts, dirs, p = [p0], [], p0
    for i in range(n):
        a = math.radians(incl + ret * ((i + 0.5) / n) ** 1.5)
        d = (rad[0] * math.sin(a), rad[1] * math.sin(a), math.cos(a))
        p = _add(p, _mul(d, L / n))
        if p[2] < 0.004:
            p = (p[0], p[1], 0.004)
        pts.append(p)
        dirs.append(d)
    return pts, dirs


def _profil(genre, t, petiole):
    if genre == "feuilles":       # limbe ovale au bout d'un pétiole
        if t < petiole:
            return 0.08
        u = (t - petiole) / max(1e-6, 1.0 - petiole)
        return max(0.0, math.sin(math.pi * u ** 0.75)) ** 0.7
    if genre == "frondes":        # lancéolé
        return max(0.0, math.sin(math.pi * (0.06 + 0.94 * t) ** 0.8)) ** 0.8
    if genre == "tiges":
        return 1.0
    return (1.0 - t) ** 0.6 if t < 1.0 else 0.0   # brin effilé


def _ruban(part, pts, cote, largeur, genre, petiole):
    S, F = part
    n = len(pts) - 1
    prec = None
    for i, p in enumerate(pts):
        w = largeur * 0.5 * max(POINTE, _profil(genre, i / float(n), petiole))   # le bout garde un rien de largeur : pas de triangle
        k = len(S)
        S.append(_add(p, _mul(cote, -w)))
        S.append(_add(p, _mul(cote, w)))
        if prec is not None:
            F.append((prec, prec + 1, k + 1, k))
        prec = k


def _fronde(part, pts, dirs, cote, largeur):
    """Fronde détaillée : un losange par segment, une penne de chaque côté de la nervure."""
    n = len(pts) - 1
    for i in range(n):
        a, b = pts[i], pts[i + 1]
        w = largeur * 0.5 * _profil("frondes", (i + 0.5) / n, 0.0)
        _losange(part, a, dirs[i], cote, _long(_sub(b, a)), 2 * w)


def _epi(part, forme, p, d, cote, l, r, fin):
    S, F = part
    k = len(S)
    if forme == "plumet" or (forme == "epi" and not fin):   # deux losanges croisés
        _losange(part, p, d, cote, l, 2 * r)
        _losange(part, p, d, _unit(_cross(d, cote), HAUT), l, 2 * r)
    elif forme == "epi":                                       # fuseau à quatre pans
        c2 = _unit(_cross(d, cote), HAUT)
        for t, g in ((0.0, POINTE), (0.4, 1.0), (1.0, POINTE)):
            for v in (cote, c2, _mul(cote, -1.0), _mul(c2, -1.0)):
                S.append(_add(_add(p, _mul(d, l * t)), _mul(v, r * g)))
        for a in (k, k + 4):
            for j in range(4):
                j2 = (j + 1) % 4
                F.append((a + j, a + j2, a + 4 + j2, a + 4 + j))
    elif forme == "boule":
        _boule_carree(part, _add(p, _mul(d, r)), r, r, 2 if fin else 1)
    else:                                                      # fleur à plat, tournée vers le haut
        c2 = _unit(_cross(HAUT, cote), (1.0, 0.0, 0.0))
        nb = 6 if fin else 4
        if fin:
            S.append(p)
        for j in range(nb):
            a = 2 * math.pi * j / nb
            S.append(_add(_add(p, _mul(cote, r * math.cos(a))), _add(_mul(c2, r * math.sin(a)), (0, 0, 0.25 * r))))
        if fin:                                                # trois pétales à quatre côtés
            F.extend((k, k + 1 + j, k + 2 + j, k + 1 + (j + 2) % 6) for j in (0, 2, 4))
        else:
            F.append((k, k + 1, k + 2, k + 3))


def _cout_epi(forme, fin):
    """Part du plafond comptée pour un épi. Une boule ou une fleur coûte moins depuis qu'elle est en quadrilatères ; on garde
    l'ancien compte, qui fixe le nombre de tiges : la plante garde sa densité, et s'allège."""
    if forme == "plumet" or (forme == "epi" and not fin):
        return 2
    if forme == "epi":
        return 8
    if forme == "boule":
        return 24 if fin else 8
    return 6 if fin else 4


def _cout_element(c, fin):
    """Faces d'un élément de la couche à ce niveau de détail."""
    g = c["genre"]
    n = c["segments"] if fin else max(1, min(2, c["segments"] // 2))
    if g == "frondes":
        return (2 * n, n) if fin else (n, n)
    if g == "tiges":
        ns = max(1, min(n, 3 if fin else 1))
        return (ns + (c["feuilles_tige"] if fin else c["feuilles_tige"] // 3)
                + (_cout_epi(c["epi"], fin) if c["epi"] else 0), ns)
    return (n, n)


def _couche(m, c, rnd, fin, part, courbure, densite):
    """Pose une couche d'éléments. part : nombre de faces accordé. Rend les points hauts."""
    g = c["genre"]
    if g == "massif":
        return _massif(m, c, rnd, fin, part, densite)
    cout, n = _cout_element(c, fin)
    voulu = max(1, int(round(c["nombre"] * densite)))
    nb = max(1, min(voulu, part // max(1, cout)))
    large = c["largeur"] * min(3.0, math.sqrt(voulu / float(nb)))
    P = m.part(c["matiere"])
    hauts = []
    for _i in range(nb):
        az = 2 * math.pi * rnd.random()
        rr = c["rayon"] * math.sqrt(rnd.random())
        p0 = (rr * math.cos(az), rr * math.sin(az), 0.0)
        # un brin du bord penche vers l'extérieur ; au centre, dans n'importe quel sens
        az2 = az + (1.0 - rr / max(1e-6, c["rayon"])) * math.pi * (2 * rnd.random() - 1)
        incl = max(0.0, c["ecart"] + c["ecart_v"] * (2 * rnd.random() - 1))
        ret = c["retombee"] * courbure * (1.0 + c["retombee_v"] * (2 * rnd.random() - 1))
        L = c["hauteur"] * (1.0 + c["hauteur_v"] * (2 * rnd.random() - 1))
        pts, dirs = _epine(p0, az2, incl, ret, L, n)
        tw = az2 + math.pi / 2 + 0.7 * (2 * rnd.random() - 1)
        cote = (math.cos(tw), math.sin(tw), 0.0)
        hauts.append(pts[-1])
        hauts.append(pts[len(pts) // 2])
        if g == "frondes" and fin:
            _fronde(P, pts, dirs, cote, large)
        elif g == "tiges":
            ns = max(1, min(n, 3 if fin else 1))
            _ruban(P, _echantillon(pts, ns), cote, large, "tiges", 0.0)
            nf = c["feuilles_tige"] if fin else c["feuilles_tige"] // 3
            for j in range(nf):
                t = 0.1 + 0.6 * (j + 0.5) / nf
                q = pts[min(len(pts) - 1, int(t * n))]
                b = 2 * math.pi * rnd.random()
                d = _unit((math.cos(b), math.sin(b), 0.6))
                _losange(P, q, d, _unit(_cross(d, HAUT), (1.0, 0.0, 0.0)), 0.07 * L + 0.02, 0.03 * L + 0.008)
            if c["epi"]:
                _epi(m.part(c["epi_matiere"]), c["epi"], pts[-1], dirs[-1], cote,
                     c["epi_longueur"], c["epi_rayon"], fin)
        else:
            _ruban(P, pts, cote, large, g, c["petiole"])
    return hauts


def _massif(m, c, rnd, fin, part, densite):
    """Buisson : feuilles posées sur un ellipsoïde, cœur sombre dessous, fleurs en boules."""
    R = c["rayon"]
    rz = c["hauteur"] * 0.5 * c["aplati"]
    centre = (0.0, 0.0, c["hauteur"] - rz)
    hauts = []
    coeur = 40
    nfl = int(c["fleurs"])
    cfl = 24 if fin else 8
    while nfl and nfl * cfl > part * 0.35:
        nfl -= 1
    reste = part - coeur - nfl * cfl
    voulu = max(1, int(round(c["feuilles"] * densite)))
    nb = max(0, min(voulu, reste))
    k = min(3.0, math.sqrt(voulu / float(max(1, nb))))
    fonce = tuple(int(v * 0.6) for v in m.couleurs.get(c["matiere"], (60, 100, 50)))
    m.couleurs.setdefault("ombre", fonce)
    _boule(m.part("ombre"), centre, R * 0.84, rz * 0.84, 8, 5, 0.0)
    P = m.part(c["matiere"])
    l = c["feuille_taille"] * k
    eb = c["ebouriffe"]
    for i in range(nb):   # répartition régulière sur la sphère (spirale de Fibonacci), puis désordre
        z = 1.0 - 1.9 * (i + 0.5) / nb
        a = i * 2.39996 + 0.5 * rnd.random()
        s = math.sqrt(max(0.0, 1.0 - z * z))
        n = (s * math.cos(a), s * math.sin(a), z)
        f = 1.0 - 0.12 * eb * rnd.random()
        p = (centre[0] + n[0] * R * f, centre[1] + n[1] * R * f, centre[2] + n[2] * rz * f)
        if p[2] < 0.01:
            continue
        t = _unit(_cross(n, (math.cos(a * 7.1), math.sin(a * 7.1), 0.3)), (1.0, 0.0, 0.0))
        d = _unit(_add(t, _mul(n, eb * (0.2 + rnd.random()))))
        _losange(P, _sub(p, _mul(d, l * 0.4)), d, _unit(_cross(d, n), HAUT), l, l * 0.7)
        if i % 9 == 0:
            hauts.append(_add(p, _mul(n, l * 0.3)))
    if nfl:
        F = m.part("fleurs")
        for i in range(nfl):
            z = 0.95 - 0.9 * (i + 0.5) / nfl
            a = i * 2.39996 + rnd.random()
            s = math.sqrt(max(0.0, 1.0 - z * z))
            p = (centre[0] + s * math.cos(a) * R, centre[1] + s * math.sin(a) * R, centre[2] + z * rz)
            _boule_carree(F, p, c["fleur_rayon"], c["fleur_rayon"] * 0.7, 2 if fin else 1)
            hauts.append((p[0], p[1], p[2] + c["fleur_rayon"]))
    return hauts


def touffe(e, rnd, detail, plafond, courbure=1.0, densite=1.0, saison="ete"):
    m = Maillage()
    couleurs = dict(e["couleurs"])
    if saison != "ete" and e.get("caduc"):
        for nom in list(couleurs):
            couleurs[nom] = _melange(couleurs[nom], SEC, 0.8 if saison == "hiver" else 0.4)
    m.couleurs = couleurs
    couches = []
    for c in e["couches"]:
        d = dict(COUCHE_DEFAUT)
        d.update(c)
        couches.append(d)
    fin = detail == "complet"
    budget = plafond if detail != "silhouette" else PLAFONDS["touffe"]["intermediaire"]
    # partage du plafond entre les couches, au prorata de ce qu'elles demandent
    demandes = []
    for c in couches:
        if c["genre"] == "massif":
            demandes.append(40 + c["feuilles"] * densite + c["fleurs"] * (24 if fin else 8))
        else:
            demandes.append(max(1, int(round(c["nombre"] * densite))) * _cout_element(c, fin)[0])
    total = float(sum(demandes)) or 1.0
    f = min(1.0, budget / total)
    hauts = []
    for c, dem in zip(couches, demandes):
        hauts.extend(_couche(m, c, rnd, fin, int(dem * f), courbure, densite))
    if detail == "silhouette":
        s = Maillage()
        s.couleurs = couleurs
        _enveloppe(s.part(couches[0]["matiere"]), hauts, 3, 6, True)
        return _fin(s)
    return _fin(m)


# ----------------------------------------------------------------------------
# Essences et modèles par défaut (références : docs/generateur-vegetation.md)
# envergure : diamètre adulte, sert aux valeurs par défaut de la disposition
# ----------------------------------------------------------------------------
ESPECES = {
    # ---- arbres
    "chene": {"genre": "arbre", "nom": "Chêne pédonculé", "latin": "Quercus robur", "hauteur": 14.0,
              "envergure": 12.0, "forme": 2, "base": 0.24, "ratio": 0.028, "ratio_puissance": 1.3,
              "evasement": 0.9, "longueur": [1.0, 0.55, 0.42, 0.3], "segments": [8, 6, 3, 1],
              "courbe": [0, 5, 10, 0], "courbe_retour": [0, -25, 0, 0], "courbe_v": [20, 70, 50, 0],
              "divisions": [0.3, 0.25, 0, 0], "angle_division": [28, 32, 0, 0],
              "angle": [0, 66, 50, 45], "angle_v": [0, -22, 12, 10], "branches": [0, 20, 17, 0],
              "attraction": [0, 0.45, 0.25, 0], "feuilles": 13, "feuille_taille": 0.5,
              "couleurs": {"bois": (98, 84, 70), "feuilles": (78, 118, 56)}},
    "bouleau": {"genre": "arbre", "nom": "Bouleau verruqueux", "latin": "Betula pendula", "hauteur": 12.0,
                "envergure": 6.0, "forme": 7, "base": 0.3, "ratio": 0.014, "evasement": 0.4,
                "longueur": [1.0, 0.36, 0.55, 0.3], "segments": [8, 5, 4, 1],
                "courbe": [0, -25, 0, 0], "courbe_v": [12, 40, 30, 0],
                "angle": [0, 52, 55, 45], "angle_v": [0, -14, 10, 10], "branches": [0, 34, 13, 0],
                "attraction": [0, 0.3, -0.45, 0], "feuilles": 11, "feuille_taille": 0.34,
                "feuille_ratio": 0.55, "feuille_angle": 75.0,
                "couleurs": {"bois": (228, 226, 216), "feuilles": (126, 164, 80)}},
    "pin_parasol": {"genre": "arbre", "nom": "Pin parasol", "latin": "Pinus pinea", "hauteur": 13.0,
                    "envergure": 11.0, "forme": 6, "base": 0.66, "ratio": 0.03, "evasement": 0.5,
                    "longueur": [1.0, 0.95, 0.4, 0.3], "segments": [8, 6, 3, 1],
                    "courbe": [0, 12, 0, 0], "courbe_v": [30, 40, 40, 0],
                    "divisions": [0, 0.35, 0, 0], "angle_division": [20, 40, 0, 0],
                    "angle": [0, 60, 42, 45], "angle_v": [0, -16, 15, 10], "branches": [0, 24, 20, 0],
                    "attraction": [0, 0.0, 0.7, 0], "feuilles": 12, "feuille_forme": "aiguilles",
                    "feuille_taille": 0.75, "feuille_ratio": 0.75, "feuille_angle": 35.0, "caduc": 0,
                    "couleurs": {"bois": (124, 88, 66), "feuilles": (60, 96, 58)}},
    "peuplier": {"genre": "arbre", "nom": "Peuplier d'Italie", "latin": "Populus nigra 'Italica'",
                 "hauteur": 22.0, "envergure": 4.0, "forme": 7, "base": 0.07, "ratio": 0.016,
                 "longueur": [1.0, 0.27, 0.5, 0.3], "segments": [10, 5, 3, 1],
                 "courbe": [0, -30, -10, 0], "courbe_v": [8, 25, 25, 0],
                 "angle": [0, 30, 28, 45], "angle_v": [0, -6, 6, 10], "branches": [0, 64, 9, 0],
                 "attraction": [0, 0.55, 0.45, 0], "feuilles": 10, "feuille_taille": 0.4,
                 "couleurs": {"bois": (112, 104, 92), "feuilles": (92, 136, 64)}},
    "palmier": {"genre": "arbre", "nom": "Palmier des Canaries", "latin": "Phoenix canariensis",
                "hauteur": 8.0, "envergure": 7.0, "niveaux": 1, "ratio": 0.036, "evasement": 0.5,
                "effilement": [0.2, 1, 1, 1], "segments": [6, 1, 1, 1], "courbe_v": [14, 0, 0, 0],
                "palmes": 30, "palme_longueur": 3.6, "palme_largeur": 0.9, "feuilles": 0, "caduc": 0,
                "couleurs": {"bois": (132, 108, 84), "feuilles": (70, 112, 58)}},
    "tilleul_rue": {"genre": "arbre", "nom": "Arbre de rue jeune (tilleul tige)", "latin": "Tilia cordata",
                    "hauteur": 6.5, "envergure": 3.5, "forme": 7, "base": 0.38, "ratio": 0.011,
                    "evasement": 0.3, "longueur": [1.0, 0.42, 0.5, 0.3], "segments": [6, 5, 3, 1],
                    "courbe": [0, -20, 0, 0], "courbe_v": [6, 35, 30, 0],
                    "angle": [0, 50, 45, 45], "angle_v": [0, -12, 10, 10], "branches": [0, 20, 11, 0],
                    "attraction": [0, 0.3, 0.2, 0], "feuilles": 11, "feuille_taille": 0.32,
                    "couleurs": {"bois": (96, 86, 76), "feuilles": (88, 136, 62)}},
    "cypres": {"genre": "arbre", "nom": "Cyprès de Provence", "latin": "Cupressus sempervirens",
               "hauteur": 11.0, "envergure": 2.0, "forme": 7, "base": 0.04, "ratio": 0.014,
               "longueur": [1.0, 0.12, 0.5, 0.3], "segments": [8, 4, 2, 1],
               "courbe": [0, -35, 0, 0], "courbe_v": [5, 15, 15, 0],
               "angle": [0, 32, 30, 45], "angle_v": [0, -6, 6, 10], "branches": [0, 80, 6, 0],
               "attraction": [0, 0.6, 0.5, 0], "feuilles": 8, "feuille_forme": "aiguilles",
               "feuille_taille": 0.42, "feuille_ratio": 0.6, "feuille_angle": 25.0, "caduc": 0,
               "couleurs": {"bois": (104, 88, 74), "feuilles": (48, 80, 54)}},
    # ---- arbustes
    "erable_japon": {"genre": "arbuste", "nom": "Érable du Japon", "latin": "Acer palmatum 'Atropurpureum'",
                     "hauteur": 3.5, "envergure": 4.0, "forme": 2, "base": 0.22, "ratio": 0.02,
                     "troncs": 3, "ecart_troncs": 20.0, "longueur": [1.0, 0.62, 0.5, 0.3],
                     "segments": [6, 5, 3, 1], "courbe": [0, 15, 0, 0], "courbe_v": [35, 60, 40, 0],
                     "angle": [0, 68, 55, 45], "angle_v": [0, -15, 10, 10], "rotation": [0, 140, -1, 137.5],
                     "branches": [0, 8, 10, 0], "attraction": [0, 0.1, 0.0, 0], "feuilles": 13,
                     "feuille_taille": 0.26, "feuille_ratio": 0.8, "feuille_angle": 80.0,
                     "couleurs": {"bois": (88, 72, 62), "feuilles": (156, 62, 48)}},
    "olivier": {"genre": "arbuste", "nom": "Olivier", "latin": "Olea europaea", "hauteur": 4.5,
                "envergure": 4.0, "forme": 1, "base": 0.3, "ratio": 0.045, "ratio_puissance": 1.5,
                "evasement": 1.2, "longueur": [1.0, 0.55, 0.45, 0.3], "segments": [6, 5, 3, 1],
                "courbe_v": [55, 70, 50, 0], "divisions": [0.45, 0.3, 0, 0], "angle_division": [30, 30, 0, 0],
                "angle": [0, 58, 50, 45], "angle_v": [0, -18, 12, 10], "branches": [0, 12, 13, 0],
                "attraction": [0, 0.25, 0.1, 0], "feuilles": 14, "feuille_taille": 0.24,
                "feuille_ratio": 0.4, "caduc": 0,
                "couleurs": {"bois": (112, 104, 92), "feuilles": (134, 150, 122)}},
    "amelanchier": {"genre": "arbuste", "nom": "Amélanchier en cépée", "latin": "Amelanchier lamarckii",
                    "hauteur": 4.5, "envergure": 3.5, "forme": 6, "base": 0.3, "ratio": 0.011,
                    "evasement": 0.2, "troncs": 4, "ecart_troncs": 14.0, "longueur": [1.0, 0.36, 0.5, 0.3],
                    "segments": [6, 4, 3, 1], "courbe": [0, -15, 0, 0], "courbe_v": [18, 40, 30, 0],
                    "angle": [0, 42, 45, 45], "angle_v": [0, -8, 10, 10], "branches": [0, 9, 8, 0],
                    "attraction": [0, 0.3, 0.1, 0], "feuilles": 10, "feuille_taille": 0.24,
                    "couleurs": {"bois": (110, 100, 92), "feuilles": (116, 156, 82)}},
    "laurier_tin": {"genre": "arbuste", "nom": "Laurier-tin", "latin": "Viburnum tinus", "hauteur": 2.0,
                    "envergure": 1.8, "forme": 1, "base": 0.1, "ratio": 0.012, "evasement": 0.2,
                    "troncs": 4, "ecart_troncs": 22.0, "longueur": [1.0, 0.5, 0.5, 0.3],
                    "segments": [5, 4, 2, 1], "courbe_v": [20, 40, 30, 0],
                    "angle": [0, 55, 50, 45], "angle_v": [0, -15, 10, 10], "branches": [0, 9, 9, 0],
                    "attraction": [0, 0.3, 0.2, 0], "feuilles": 12, "feuille_taille": 0.2,
                    "feuille_ratio": 0.6, "caduc": 0,
                    "couleurs": {"bois": (92, 80, 68), "feuilles": (56, 94, 56)}},
    # ---- touffes
    "pelouse": {"genre": "touffe", "nom": "Pelouse (plaque)", "latin": "gazon tondu, ray-grass et fétuques",
                "hauteur": 0.06, "envergure": 0.6, "couleurs": {"feuilles": (104, 150, 62)},
                "couches": [{"genre": "brins", "nombre": 1400, "hauteur": 0.06, "hauteur_v": 0.35,
                             "largeur": 0.006, "ecart": 14, "ecart_v": 14, "retombee": 25, "rayon": 0.34,
                             "segments": 2}]},
    "prairie": {"genre": "touffe", "nom": "Herbe haute (prairie)", "latin": "prairie de fauche, graminées mêlées",
                "hauteur": 0.45, "envergure": 0.6, "caduc": 1,
                "couleurs": {"feuilles": (122, 152, 70), "fleurs": (196, 180, 124)},
                "couches": [{"genre": "brins", "nombre": 420, "hauteur": 0.38, "hauteur_v": 0.4,
                             "largeur": 0.007, "ecart": 10, "ecart_v": 12, "retombee": 55, "rayon": 0.3,
                             "segments": 4},
                            {"genre": "tiges", "nombre": 45, "hauteur": 0.5, "largeur": 0.004, "ecart": 8,
                             "ecart_v": 8, "retombee": 25, "rayon": 0.28, "segments": 3, "epi": "epi",
                             "epi_longueur": 0.07, "epi_rayon": 0.008}]},
    "stipa": {"genre": "touffe", "nom": "Stipa cheveux d'ange", "latin": "Stipa tenuissima",
              "hauteur": 0.55, "envergure": 0.5, "caduc": 1,
              "couleurs": {"feuilles": (166, 176, 104), "fleurs": (216, 204, 156)},
              "couches": [{"genre": "brins", "nombre": 480, "hauteur": 0.5, "hauteur_v": 0.25,
                           "largeur": 0.004, "ecart": 12, "ecart_v": 14, "retombee": 85, "rayon": 0.07,
                           "segments": 4},
                          {"genre": "tiges", "nombre": 70, "hauteur": 0.58, "largeur": 0.003, "ecart": 12,
                           "ecart_v": 14, "retombee": 80, "rayon": 0.06, "segments": 4, "epi": "plumet",
                           "epi_longueur": 0.14, "epi_rayon": 0.006}]},
    "miscanthus": {"genre": "touffe", "nom": "Miscanthus (roseau de Chine)", "latin": "Miscanthus sinensis 'Gracillimus'",
                   "hauteur": 1.7, "envergure": 1.2, "caduc": 1,
                   "couleurs": {"feuilles": (112, 150, 78), "fleurs": (214, 190, 172)},
                   "couches": [{"genre": "brins", "nombre": 300, "hauteur": 1.45, "hauteur_v": 0.2,
                                "largeur": 0.012, "ecart": 7, "ecart_v": 9, "retombee": 85, "rayon": 0.16,
                                "segments": 6},
                               {"genre": "tiges", "nombre": 26, "hauteur": 1.75, "largeur": 0.006,
                                "ecart": 5, "ecart_v": 6, "retombee": 25, "rayon": 0.12, "segments": 4,
                                "epi": "plumet", "epi_longueur": 0.28, "epi_rayon": 0.03}]},
    "lavande": {"genre": "touffe", "nom": "Lavande", "latin": "Lavandula angustifolia", "hauteur": 0.5,
                "envergure": 0.6, "couleurs": {"feuilles": (146, 162, 138), "fleurs": (118, 96, 186)},
                "couches": [{"genre": "brins", "nombre": 300, "hauteur": 0.26, "hauteur_v": 0.25,
                             "largeur": 0.008, "ecart": 38, "ecart_v": 34, "retombee": 15, "rayon": 0.1,
                             "segments": 2},
                            {"genre": "tiges", "nombre": 130, "hauteur": 0.46, "hauteur_v": 0.15,
                             "largeur": 0.003, "ecart": 32, "ecart_v": 30, "retombee": 12, "rayon": 0.08,
                             "segments": 2, "epi": "epi", "epi_longueur": 0.07, "epi_rayon": 0.009}]},
    "fougere": {"genre": "touffe", "nom": "Fougère mâle", "latin": "Dryopteris filix-mas", "hauteur": 0.8,
                "envergure": 1.0, "couleurs": {"feuilles": (72, 128, 60)},
                "couches": [{"genre": "frondes", "nombre": 18, "hauteur": 0.9, "hauteur_v": 0.15,
                             "largeur": 0.24, "ecart": 22, "ecart_v": 10, "retombee": 75, "rayon": 0.05,
                             "segments": 12}]},
    "hosta": {"genre": "touffe", "nom": "Hosta", "latin": "Hosta sieboldiana", "hauteur": 0.55,
              "envergure": 0.9, "couleurs": {"feuilles": (84, 130, 108), "fleurs": (206, 196, 226)},
              "couches": [{"genre": "feuilles", "nombre": 26, "hauteur": 0.5, "hauteur_v": 0.2,
                           "largeur": 0.24, "petiole": 0.42, "ecart": 32, "ecart_v": 22, "retombee": 75,
                           "rayon": 0.06, "segments": 8},
                          {"genre": "tiges", "nombre": 4, "hauteur": 0.75, "largeur": 0.006, "ecart": 8,
                           "ecart_v": 8, "retombee": 15, "rayon": 0.05, "segments": 2, "epi": "epi",
                           "epi_longueur": 0.16, "epi_rayon": 0.02}]},
    "gaura": {"genre": "touffe", "nom": "Gaura (vivace fleurie)", "latin": "Gaura lindheimeri", "hauteur": 0.9,
              "envergure": 0.8, "couleurs": {"feuilles": (98, 132, 84), "fleurs": (244, 226, 232)},
              "couches": [{"genre": "tiges", "nombre": 60, "hauteur": 0.85, "hauteur_v": 0.25,
                           "largeur": 0.004, "ecart": 20, "ecart_v": 18, "retombee": 30, "rayon": 0.08,
                           "segments": 3, "feuilles_tige": 6, "epi": "fleur", "epi_rayon": 0.022},
                          {"genre": "brins", "nombre": 60, "hauteur": 0.25, "largeur": 0.014, "ecart": 40,
                           "ecart_v": 30, "retombee": 30, "rayon": 0.1, "segments": 2}]},
    "buis": {"genre": "touffe", "nom": "Buis taillé en boule", "latin": "Buxus sempervirens", "hauteur": 0.6,
             "envergure": 0.6, "couleurs": {"feuilles": (60, 102, 54)},
             "couches": [{"genre": "massif", "rayon": 0.3, "hauteur": 0.6, "feuilles": 2800,
                          "feuille_taille": 0.045, "ebouriffe": 0.15}]},
    "hortensia": {"genre": "touffe", "nom": "Hortensia", "latin": "Hydrangea macrophylla", "hauteur": 1.2,
                  "envergure": 1.4, "couleurs": {"feuilles": (70, 116, 62), "fleurs": (150, 170, 222)},
                  "couches": [{"genre": "massif", "rayon": 0.7, "hauteur": 1.2, "aplati": 0.9,
                               "feuilles": 1900, "feuille_taille": 0.14, "ebouriffe": 0.7, "fleurs": 26,
                               "fleur_rayon": 0.1}]},
}
ORDRE = ["chene", "bouleau", "pin_parasol", "peuplier", "palmier", "tilleul_rue", "cypres",
         "erable_japon", "olivier", "amelanchier", "laurier_tin",
         "pelouse", "prairie", "stipa", "miscanthus", "lavande", "fougere", "hosta", "gaura", "buis",
         "hortensia"]


def famille(cle):
    """Famille d'une essence : arbre, arbuste, buisson, vivace, graminee ou herbe."""
    g = ESPECES[cle]["genre"]
    return g if g != "touffe" else _FAMILLE_TOUFFE.get(cle, "vivace")


def de_famille(fam):
    """[(clé, nom)] des essences d'une famille."""
    return [(c, ESPECES[c]["nom"]) for c in ORDRE if famille(c) == fam]


def especes(genre=None):
    """[(clé, nom)] des essences, d'un genre (arbre, arbuste, touffe) ou de tous."""
    return [(c, ESPECES[c]["nom"]) for c in ORDRE if genre is None or ESPECES[c]["genre"] == genre]


def espece(cle):
    """Réglages complets d'une essence (défauts du genre complétés)."""
    e = ESPECES[cle]
    if e["genre"] == "touffe":
        return dict(e)
    out = dict(ARBRE_DEFAUT)
    out.update(e)
    return out


def plafond(cle, detail):
    return PLAFONDS[ESPECES[cle]["genre"]][detail]


def _graine(cle, graine, variante):
    return int(graine) * 7919 + int(variante) * 104729 + sum(ord(ch) for ch in cle) * 31


def generer(cle, detail="intermediaire", graine=1, variante=0, courbure=1.0, densite=1.0, saison="ete"):
    """Maillage d'une plante : essence, niveau de détail, graine et numéro de variante.
    courbure : facteur sur la courbure des branches ou la retombée des brins (1 = essence type) ;
    densite : facteur sur le feuillage (1 = essence type). Le plafond de faces est tenu."""
    e = espece(cle)
    rnd = random.Random(_graine(cle, graine, variante))
    maxi = plafond(cle, detail)
    if e["genre"] == "touffe":
        m = touffe(e, rnd, detail, maxi, courbure, densite, saison)
    else:
        m = arbre(e, rnd, detail, maxi, courbure, densite, saison)
    if m.nb_faces() > maxi:   # garde-fou : ne doit pas arriver (tools/test_vegetation.py)
        raise ValueError("%s %s : %d faces pour un plafond de %d" % (cle, detail, m.nb_faces(), maxi))
    return m
