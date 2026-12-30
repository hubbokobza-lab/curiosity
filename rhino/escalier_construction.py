# -*- coding: utf-8 -*-
"""Escaliers : ce qui porte les marches (Python pur, sans Rhino, testable en Python 3 comme en IronPython 2.7).

Paillasse, crémaillères, marches massives en pierre, massif, voûtes (sarrasine, algérienne, catalane, berceau rampant),
limon, rampe d'appui maçonnée, perrons. Méthode : « La maçonnerie et la taille de pierre », Compagnons du Devoir, tome 8,
chapitre « Les escaliers » (les pages sont citées à chaque règle ; le code et les formules sont d'ici).

Entrée : le plan d'escalier_plan.plan(). Sortie : une liste de volumes,
  {"role": r, "faces": [(points[u][v], degré u, degré v)]}   faces à points de contrôle (nœuds uniformes, extrémités tenues) ;
                                                             deux faces voisines ont les mêmes points sur leur bord commun ;
  {"role": r, "prisme": [(x, y)], "z0": z0, "z1": z1}        contour extrudé.
Rôles : « marches », « structure », « remplissage », « enduit » (plâtre sous les voûtes en brique), « appui » (limon, rampe), « chaperon ».

Repère courant : u avance d'une unité par marche (u = k au nez de la marche de rang k, compté de 0), v va de 0 (gauche) à 1 (droite).
L'« angle rentrant » est le pied de contremarche ; c'est de là que se mesure l'épaisseur d'une paillasse (p. 262).
"""
from __future__ import division, print_function, absolute_import
import math
import escalier_ligne as el
import escalier_plan as ep
import escalier_retour as er

BETON, LIMONS = "beton", "limons"
CREMAILLERE, PIERRE, MASSIF = "cremaillere", "pierre", "massif"
SARRASINE, ALGERIENNE, CATALANE, BERCEAU = "sarrasine", "algerienne", "catalane", "berceau"
CONSTRUCTIONS = [
    (BETON, "Paillasse béton"),
    (CREMAILLERE, "Limon à crémaillère en béton, marches rapportées"),
    (LIMONS, "Limons, marches et contremarches"),
    (PIERRE, "Marches massives en pierre"),
    (MASSIF, "Massif plein, marches en pierre"),
    (SARRASINE, "Voûte sarrasine (brique)"),
    (ALGERIENNE, "Voûte algérienne (brique)"),
    (CATALANE, "Voûte catalane (brique)"),
    (BERCEAU, "Vis sur voûte rampante (berceau)"),
]
NOM = dict(CONSTRUCTIONS)
VOUTES = (SARRASINE, ALGERIENNE, CATALANE, BERCEAU)
RAPPORTEES = (LIMONS, CREMAILLERE) + VOUTES                  # marches minces posées sur ce qui porte
AVEC_NEZ = RAPPORTEES + (PIERRE, MASSIF)
LIVRE = "Compagnons du Devoir, La maçonnerie et la taille de pierre, t. 8"

DELARDEE, RESSAUTS, DALLES = "delardee", "ressauts", "dalles"
AUCUN, JOUR, DEUX = "aucun", "jour", "deux"
PLATRE, APPARENTE = "platre", "apparente"                    # sous-face des voûtes en brique
RAMPANT, ARRONDI, REDANS = "rampant", "arrondi", "redans"
TENDUE, NEZ = "tendue", "nez"          # dessus d'un garde-corps : ligne la plus calme dans la fourchette, ou parallèle à chaque nez
SUIVI, TENDU = "suivi", "droit"      # bas d'une rampe : parallèle à la sous-face, ou une seule ligne droite

LISSAGE = 0.25          # demi-longueur sur laquelle les cassures des courbes développées sont adoucies
PENTE_MAXI = 1.2        # au collet très étroit, l'épaisseur verticale ne suit plus la pente : le livre corrige en la faisant varier (p. 263)
COLLET_VOUTE, COLLET_PLEIN = 0.10, 0.04      # arrondi quand plusieurs marches partent du même angle
COLLET_PALIER = 0.005     # au pivot d'un palier de quart tournant : juste assez pour une face, les rampes restent dans l'alignement des volées
PRISE_LIMON = 0.04      # les marches entrent de 3 à 5 cm dans le limon (p. 352)
CONTACT = 0.005         # ce qui porte les marches n'entre que de 5 mm dans la rampe ou le limon ; leurs dessous sont la même surface
PAS, PAS_FIN = 0.15, 0.03      # points de contrôle le long d'un tronçon ; serrés dès qu'une rampe doit suivre la même sous-face
MORTIER = 0.02
RAIDE = 2.5             # l'enduit, mesuré d'équerre, n'est pas compté plus de tant de fois à la verticale (naissance d'un berceau)
EPS = 1e-9
# Réglages de ce module et leurs valeurs par défaut (les objets posés avant la 0.5.2 ne les ont pas).
DEFAUTS = dict(
    structure=BETON, ep_paillasse=0.18, ep_marche=0.04, nez=0.01, contremarches=1, ep_contremarche=0.02, d_limon=0.05,
    nb_cremailleres=1, l_cremaillere=0.25,
    sous_face=DELARDEE, recouvrement=0.04, ep_talon=0.10, ep_dalle=0.10, encastrement=0.0, deux_murs=0,
    ep_voute=0.10, fleche_mur=0.10, fleche_angle=0.25, fleche_berceau=0.6, retrait_voute=0.02, enduit=PLATRE, ep_enduit=0.015, cote_jour="auto",
    limon=AUCUN, l_limon=0.12, retombee=0.0,
    rampe=AUCUN, ep_rampe=0.15, h_rampe=0.90, chaperon=RAMPANT, pilier=1, echiffre=0, montees="une",
    debord=0.0, forme_debord=SUIVI, ligne_gc=NEZ, retour=er.ANCIEN, decalage=0.0)      # un escalier posé avant ces réglages garde sa ligne et son tournant


def _lerp(a, b, t):
    return a + (b - a) * t


def _entre(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def _vers(p, q):
    d = ep._dist(p, q) or 1.0
    return ((q[0] - p[0]) / d, (q[1] - p[1]) / d)


def _plus(p, d, l):
    return (p[0] + d[0] * l, p[1] + d[1] * l)


# -- Faces à points de contrôle ----------------------------------------------------------------------
def noeuds(n, d):
    """Nœuds uniformes à extrémités tenues, sur [0, n - d] (convention complète : n + d + 1 valeurs)."""
    m = n - d
    return [0.0] * (d + 1) + [float(i) for i in range(1, m)] + [float(m)] * (d + 1)


def bases(n, d, x):
    """Valeurs en x des n fonctions de base de degré d."""
    U = noeuds(n, d)
    if x >= U[-1] - 1e-12:
        return [0.0] * (n - 1) + [1.0]
    N = [1.0 if U[i] <= x < U[i + 1] else 0.0 for i in range(n + d)]
    for k in range(1, d + 1):
        N = [((x - U[i]) / (U[i + k] - U[i]) * N[i] if U[i + k] > U[i] else 0.0)
             + ((U[i + k + 1] - x) / (U[i + k + 1] - U[i + 1]) * N[i + 1] if U[i + k + 1] > U[i + 1] else 0.0)
             for i in range(n + d - k)]
    return N


_GREV = {}


def greville(n, d):
    """(positions de 0 à 1 où prendre les points, bases en ces positions)."""
    if (n, d) not in _GREV:
        U, m = noeuds(n, d), float(n - d)
        g = [sum(U[i + 1:i + d + 1]) / d for i in range(n)]
        _GREV[(n, d)] = ([x / m for x in g], [bases(n, d, x) for x in g])
    return _GREV[(n, d)]


_LU = {}


def _bande_lu(n, d):
    """Le système de greville(n, d), factorisé une fois pour toutes (matrice à bande, sans pivot : elle est totalement positive).
    Rend, ligne par ligne, [(j, coefficient)] sous la diagonale, l'inverse du pivot, [(j, coefficient)] au-dessus."""
    if (n, d) not in _LU:
        A = [dict((j, x) for j, x in enumerate(L) if x) for L in greville(n, d)[1]]
        bas = [[] for _i in range(n)]
        for k in range(n):
            for i in range(k + 1, min(n, k + d + 1)):
                if A[i].get(k):
                    q = A[i].pop(k) / A[k][k]
                    bas[i].append((k, q))
                    for j, x in A[k].items():
                        if j > k:
                            A[i][j] = A[i].get(j, 0.0) - q * x
        _LU[(n, d)] = [(bas[i], 1.0 / A[i][i], [(j, x) for j, x in sorted(A[i].items()) if j > i]) for i in range(n)]
    return _LU[(n, d)]


def _controle(P, d):
    """Points de contrôle d'une courbe de degré d qui passe par les points P pris aux positions de greville()."""
    if d == 1:
        return list(P)
    F, C = _bande_lu(len(P), d), []
    for p, (bas, _q, _h) in zip(P, F):
        x, y, z = p
        for j, a in bas:
            c = C[j]
            x, y, z = x - a * c[0], y - a * c[1], z - a * c[2]
        C.append((x, y, z))
    for i in range(len(P) - 1, -1, -1):
        (x, y, z), (_b, q, haut) = C[i], F[i]
        for j, a in haut:
            c = C[j]
            x, y, z = x - a * c[0], y - a * c[1], z - a * c[2]
        C[i] = (x * q, y * q, z * q)
    return C


def _nappe(P, du, dv):
    """Points de contrôle d'une surface passant par la grille P[u][v]."""
    if dv > 1:
        P = [_controle(L, dv) for L in P]
    if du > 1:
        Q = [_controle([L[j] for L in P], du) for j in range(len(P[0]))]
        P = [[Q[j][i] for j in range(len(Q))] for i in range(len(P))]
    return P


# -- La bande : le plan de l'escalier, marche par marche ---------------------------------------------
class Bande(object):
    """Plan de l'escalier en coordonnées (u, v). retrait : ce que la bande perd de chaque côté, le long du nez
    (négatif : encastrement dans le mur) ; pivot : rayon de l'arrondi là où plusieurs marches partent du même point ;
    bords : {côté : retrait en fonction de u}, là où la bande s'arrête contre une rampe ou un limon."""

    def __init__(self, r, retrait=None, pivot=0.0, paliers=False, bords=None):
        self.bords, self.pas, self.base, self.juge = bords or {}, PAS, None, None
        self.tours = {}                               # {côté : escalier_retour.Contour}, là où la rampe suit des arcs
        self.m, self.h, self.g = r["marches"], r["h"], r["giron"]
        self.N = len(self.m)
        self.cotes = {}
        for c in ("gauche", "droite"):
            self.cotes[c] = [(mc[c], ep._cumul(mc[c])) for mc in self.m]
        re = retrait or {}
        self.ret = {}
        for c in ("gauche", "droite"):
            b = re.get(c, 0.0)
            piv = [pivot and self.cotes[c][k][1][-1] < 0.02 and (paliers or self.m[k]["type"] == "balancee") for k in range(self.N)]
            piv = [(COLLET_PALIER if self.m[k]["type"] == "palier" else pivot) if piv[k] else 0.0 for k in range(self.N)]
            au = [max(b, piv[k] if k < self.N else 0.0, piv[k - 1] if k else 0.0) if any(piv[max(0, k - 1):k + 1]) else b for k in range(self.N + 1)]
            self.ret[c] = au                          # retrait à chaque nez ; il varie en ligne droite dans une marche
        self._angles, self.obliques = {}, {}
        self._rangs = {}                              # les volumes voisins redemandent les mêmes rangs
        self.abscisses = dict((c, self._developpe(c)) for c in ("gauche", "droite"))

    def bord(self, c, u):
        k = min(max(int(math.floor(u + 1e-9)), 0), self.N - 1)
        P, S = self.cotes[c][k]
        return ep.point_a(P, S, (u - k) * S[-1])[0] if len(P) > 1 else P[0]

    def rang(self, ug, ud):
        """Les deux bouts de la ligne qui joint u = ug à gauche et u = ud à droite."""
        x = self._rangs.get((ug, ud))
        if x is None:
            if self.pas != PAS and abs(ug - ud) > 1e-9:       # rang en biais : ses bouts restent sur les bords de la bande
                x = (self.rang(ug, ug)[0], self.rang(ud, ud)[1])
            else:
                x = self._rang(ug, ud)
            self._rangs[(ug, ud)] = x
        return x

    def _rang(self, ug, ud):
        a, b = self.bord("gauche", ug), self.bord("droite", ud)
        d = _vers(a, b)
        return _plus(a, d, self.recul("gauche", ug)), _plus(b, d, -self.recul("droite", ud))

    def recul(self, c, u):
        """Ce que la bande perd du côté c au rang u, le long du nez."""
        if c in self.bords:
            return self.bords[c](u)
        k = min(int(u + 1e-9), self.N - 1)
        return _lerp(self.ret[c][k], self.ret[c][k + 1], u - k)

    def _developpe(self, c):
        """Longueur développée du côté c, relevée en 8 points par marche : [[(t, s)]]."""
        i, out, s, avant = (0 if c == "gauche" else 1), [], 0.0, None
        for k in range(self.N):
            S = self.cotes[c][k][1]
            T = sorted(set([j / 8.0 for j in range(9)] + [x / S[-1] for x in S if S[-1] > EPS]))
            L = []
            for t in T:
                p = self.rang(k + t, k + t)[i]
                s += ep._dist(avant, p) if avant else 0.0
                avant = p
                L.append((t, s))
            out.append(L)
        return out

    def s(self, c, u):
        k = min(max(int(math.floor(u + 1e-9)), 0), self.N - 1)
        L, t = self.abscisses[c][k], u - k
        for (t0, s0), (t1, s1) in zip(L, L[1:]):
            if t <= t1 + 1e-12 or t1 >= 1.0 - 1e-12:
                return s0 + (s1 - s0) * (t - t0) / ((t1 - t0) or 1.0)
        return L[-1][1]

    def long(self, c, k):
        return self.abscisses[c][k][-1][1] - self.abscisses[c][k][0][1]

    def part(self, c, k, d):
        """Fraction de la marche k que représente la longueur d côté c, une moitié au plus."""
        return min(0.5, d / max(self.long(c, k), 1e-6)) if self.long(c, k) > 0.02 else min(0.5, d / self.g)

    def coudes(self, k):
        """Fractions où un côté de la marche k fait un angle (plus de 12 degrés)."""
        out = []
        for c in ("gauche", "droite"):
            P, S = self.cotes[c][k]
            for i in range(1, len(P) - 1):
                a, b = _vers(P[i - 1], P[i]), _vers(P[i], P[i + 1])
                if a[0] * b[0] + a[1] * b[1] < math.cos(math.radians(12)):
                    out.append((c, S[i] / S[-1]))
        return out

    def angles(self, c):
        """Rangs des angles du côté c."""
        if c not in self._angles:
            self._angles[c] = [k + t for k in range(self.N) for cc, t in self.coudes(k) if cc == c]
        return self._angles[c]

    def angle_au_nez(self, c, k):
        """Vrai si le côté c fait un angle (plus de 12 degrés) au nez k."""
        P, Q = [[p for i, p in enumerate(L) if i == 0 or ep._dist(p, L[i - 1]) > 1e-6] for L in (self.cotes[c][k - 1][0], self.cotes[c][k][0])]
        if len(P) < 2 or len(Q) < 2:
            return False
        a, b = _vers(P[-2], P[-1]), _vers(Q[0], Q[1])
        return a[0] * b[0] + a[1] * b[1] < math.cos(math.radians(12))

    def largeur(self):
        return min(ep._dist(*self.rang(k, k)) for k in range(self.N))


def cote_jour(r, v):
    """« gauche » ou « droite » : le côté du jour. Le plus court ; à égalité (volée droite), la gauche."""
    if v.get("cote_jour") in ("gauche", "droite"):
        return v["cote_jour"]
    g, d = [sum(ep._longueur(m[c]) for m in r["marches"]) for c in ("gauche", "droite")]
    return "droite" if d < g - 0.01 else "gauche"


def autre(c):
    return "droite" if c == "gauche" else "gauche"


# -- Courbes développées : une par côté, adoucie (p. 262-263, 291) -----------------------------------
class Courbe(object):
    """Hauteur le long d'un côté : ligne des angles rentrants (quoi = « angle ») ou des nez (« nez »), cassures adoucies sur
    LISSAGE de part et d'autre ; toujours sous les angles rentrants, toujours au-dessus des nez."""

    def __init__(self, B, c, quoi, sur_palier=0.0):
        h, N, X = B.h, B.N, []
        for k, mc in enumerate(B.m):
            s0, s1 = B.abscisses[c][k][0][1], B.abscisses[c][k][-1][1]
            q = min(B.g, 0.6 * (s1 - s0))
            if mc["type"] == "palier" and quoi == "angle":
                X += [(s0, k * h), (s0 + q, (k + 1) * h), (s1, (k + 1) * h)]
            elif mc["type"] == "palier":
                z = (k + 1) * h
                X += [(s0, z + sur_palier), (s1 - q, z + sur_palier), (s1, z + (h if k < N - 1 else sur_palier))]
            else:
                z = k * h + (h if quoi == "nez" else 0.0)
                X += [(s0, z), (s1, z + h)]
        L = [X[0]]
        for p in X[1:]:
            if p[0] > L[-1][0] + 1e-6:
                L.append(p)
        self.X = L
        self.F = [0.0]                                   # intégrale de la ligne brisée, pour la moyenne glissante
        for (a, za), (b, zb) in zip(L, L[1:]):
            self.F.append(self.F[-1] + (b - a) * (za + zb) / 2.0)
        bas = quoi == "angle"
        S0, S1, w = L[0][0], L[-1][0], LISSAGE
        n = int(math.ceil((S1 - S0) / 0.025)) + 1
        self.S0, self.pas = S0, (S1 - S0) / (n - 1)
        q = int(math.ceil(w / self.pas))
        G = [S0 + (i - 2 * q) * self.pas for i in range(n + 4 * q)]
        E = [max(0.0, (self._moy(s) - self._brise(s)) * (1 if bas else -1)) for s in G]
        E = [0.0 if e < 1e-9 else e for e in E]
        M = [max(E[max(0, i - q):i + q + 1]) for i in range(len(E))]
        self.Z, self.p = [], []
        for i in range(n):
            j = i + 2 * q
            D = sum(M[j - q:j + q + 1]) / (2 * q + 1.0)
            self.Z.append(self._moy(G[j]) - (D if bas else -D))
            self.p.append((self._brise(G[j] + w) - self._brise(G[j] - w)) / (2 * w))

    def _k(self, s):
        L = self.X
        for i in range(len(L) - 2):
            if s <= L[i + 1][0]:
                return i
        return len(L) - 2

    def _brise(self, s):
        k = self._k(s)
        (a, za), (b, zb) = self.X[k], self.X[k + 1]
        return za + (zb - za) * (s - a) / (b - a)

    def _prim(self, s):
        k = self._k(s)
        a, za = self.X[k]
        return self.F[k] + (s - a) * (za + self._brise(s)) / 2.0

    def _moy(self, s):
        return (self._prim(s + LISSAGE) - self._prim(s - LISSAGE)) / (2 * LISSAGE)

    def _lire(self, T, s):
        x = (s - self.S0) / self.pas
        i = min(max(int(math.floor(x)), 0), len(T) - 2)
        return T[i] + (T[i + 1] - T[i]) * (x - i)

    def z(self, s):
        return self._lire(self.Z, s)

    def pente(self, s):
        return self._lire(self.p, s)


class Dessous(object):
    """Surface réglée entre les courbes développées des deux côtés, abaissée de l'épaisseur."""

    def __init__(self, B):
        self.B = B
        self.C = dict((c, Courbe(B, c, "angle")) for c in ("gauche", "droite"))
        self._lu = {}

    def cote(self, c, u, fixe, e):
        """Hauteur côté c : l'angle rentrant, moins fixe à la verticale, moins e perpendiculairement à la pente."""
        x = self._lu.get((c, u))
        if x is None:
            s = self.B.s(c, u)
            p = max(-PENTE_MAXI, min(PENTE_MAXI, self.C[c].pente(s)))
            x = self._lu[(c, u)] = (self.C[c].z(s), math.sqrt(1.0 + p * p))
        return x[0] - fixe - e * x[1]

    def z(self, ug, ud, v, fixe, e):
        return _lerp(self.cote("gauche", ug, fixe, e), self.cote("droite", ud, fixe, e), v)

    def pente(self, c, u):
        return self.C[c].pente(self.B.s(c, u))


class Vue(object):
    """La même surface, lue dans les coordonnées en travers d'une autre bande : l'escalier, plus étroit entre ses rampes, et les
    rampes elles-mêmes ont ainsi une seule sous-face, calculée une fois sur toute la largeur."""

    def __init__(self, D, B):
        self.D, self.B, self.C = D, B, D.C
        self._lu = {}

    def z(self, ug, ud, v, fixe, e):
        if abs(ug - ud) > 1e-9:
            return self._biais(ug, ud, v, fixe, e)
        x = self._lu.get((ug, ud))
        if x is None:
            x = self._lu[(ug, ud)] = _places(self.D.B.rang(ug, ud), self.B.rang(ug, ud))
        return self.D.z(ug, ud, _lerp(x[0], x[1], v), fixe, e)

    def _biais(self, ug, ud, v, fixe, e):
        """Rang en biais (joint d'une pierre, bout d'un enduit) : la hauteur est celle du rang droit qui passe au même point."""
        cle = (ug, ud, v)
        x = self._lu.get(cle)
        if x is None:
            R, q = self.D.B.rang, _entre(*(self.B.rang(ug, ud) + (v,)))

            def ecart(u):
                a, b = R(u, u)
                return (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])
            u = _racine(ecart, min(ug, ud), max(ug, ud))
            u = _lerp(ug, ud, v) if u is None else u
            x = self._lu[cle] = (u, _places(R(u, u), (q,))[0])
        return self.D.z(x[0], x[0], x[1], fixe, e)

    def cote(self, c, u, fixe, e):
        return self.z(u, u, 0.0 if c == "gauche" else 1.0, fixe, e)

    def pente(self, c, u):
        return self.D.pente(c, u)


def _places(R, Q):
    """Places des deux bouts de Q le long de R (0 à son bout gauche, 1 à son bout droit ; en dehors, au-delà)."""
    (a, b), l = R, max(ep._dist(*R), 1e-6)
    d = _vers(a, b)
    return [((q[0] - a[0]) * d[0] + (q[1] - a[1]) * d[1]) / l for q in Q]


# -- Volumes : une suite de tronçons, chacun avec un dessus et un dessous ----------------------------
class Troncon(object):
    """rang(t) -> (bout gauche, bout droit) ; haut(t, v), bas(t, v) ; t et v de 0 à 1. n : points le long du tronçon."""

    def __init__(self, rang, haut, bas, n=6):
        self.rang, self.haut, self.bas, self.n = rang, haut, bas, n
        self.droit = self._droit()

    def _droit(self):
        return _affine(lambda t: [x for p in self.rang(t) for x in p] + [f(t, v) for f in (self.haut, self.bas) for v in (0.0, 0.5, 1.0)])


def _affine(f):
    """Vrai si toutes les valeurs de f(t) varient en ligne droite de 0 à 1."""
    T = (0.0, 0.2, 0.45, 0.7, 1.0)
    L = [f(t) for t in T]
    return all(abs(a + (b - a) * t - x) < 2e-6 for t, W in zip(T, L) for a, b, x in zip(L[0], L[-1], W))


def _dedupe(Z):
    out = []
    for z in sorted(Z):
        if not out or z - out[-1] > 1e-6:
            out.append(z)
    return out


def corps(role, T, dv=1, nv=2, vs=None):
    """Volume fermé fait des tronçons T, bout à bout. Là où le dessus ou le dessous saute, une face verticale les raccorde, et
    les bords voisins sont découpés pour que toutes les arêtes se correspondent. dv, nv : degré et points en travers ;
    vs : place des points en travers (de 0 à 1)."""
    W = vs or greville(nv, dv)[0]
    N = []
    for t in T:
        du, n = (1, 2) if t.droit else (3, max(4, t.n))
        G = greville(n, du)[0]
        R = [t.rang(x) for x in G]
        xy = [[_entre(a, b, w) for w in W] for a, b in R]
        H = _nappe([[(p[0], p[1], t.haut(x, w)) for p, w in zip(L, W)] for x, L in zip(G, xy)], du, dv)
        Q = _nappe([[(p[0], p[1], t.bas(x, w)) for p, w in zip(L, W)] for x, L in zip(G, xy)], du, dv)
        Q = [[(p[0], p[1], max(p[2], 0.0) if p[2] < 1e-7 else p[2]) for p in L] for L in Q]
        N.append((du, H, Q))
    F, nT = [], len(T)

    def face(P, a, b):
        F.append((P, a, b))

    def mur(A, Z0, Z1, sens):
        """Face verticale au-dessus de la ligne A, entre les hauteurs Z0 et Z1 (une par point)."""
        if max(abs(x - y) for x, y in zip(Z0, Z1)) > 1e-7:
            P = [[(p[0], p[1], x), (p[0], p[1], y)] for p, x, y in zip(A, Z0, Z1)]
            face(P if sens else P[::-1], dv, 1)

    for i, (du, H, Q) in enumerate(N):
        face(H[::-1], du, dv)                                          # dessus
        face(Q, du, dv)                                                # dessous
        for j, sens in ((0, True), (len(W) - 1, False)):                # les deux flancs
            coupes = []
            for bout, k in ((0, i - 1), (-1, i + 1)):
                Z = [Q[bout][j][2], H[bout][j][2]]
                if 0 <= k < nT:
                    o = -1 if bout == 0 else 0
                    Z += [z for z in (N[k][2][o][j][2], N[k][1][o][j][2]) if Z[0] < z < Z[1]]
                coupes.append(_dedupe(Z))
            a, b = coupes
            if len(a) == 1 and len(b) == 1:
                continue
            G = greville(len(H), du)[0]
            q = max(len(a), len(b))
            a, b = a + [a[-1]] * (q - len(a)), b + [b[-1]] * (q - len(b))
            lignes = [[p[j][2] for p in Q]] + [[_lerp(a[k], b[k], x) for x in G] for k in range(1, q - 1)] + [[p[j][2] for p in H]]
            for bas_, haut_ in zip(lignes, lignes[1:]):
                P = [[(p[j][0], p[j][1], x), (p[j][0], p[j][1], y)] for p, x, y in zip(H, bas_, haut_)]
                face(P[::-1] if sens else P, du, 1)
        ligne = lambda L: [p[2] for p in L]
        if i == 0:
            mur(H[0], ligne(Q[0]), ligne(H[0]), True)
        if i == nT - 1:
            mur(H[-1], ligne(Q[-1]), ligne(H[-1]), False)
        else:
            H1, Q1 = N[i + 1][1][0], N[i + 1][2][0]
            for x, y, sens in ((ligne(H[-1]), ligne(H1), True), (ligne(Q1), ligne(Q[-1]), True)):
                if sum(y) < sum(x):
                    x, y, sens = y, x, False
                mur(H[-1], x, y, sens)
    F = [f for f in F if _grande(f[0])]
    return {"role": role, "faces": F}


_TRAME = {}


def _trame(n, d):
    """Bases aux points où l'aperçu coupe un bord de n points de contrôle et de degré d : les mêmes pour deux faces voisines."""
    if (n, d) not in _TRAME:
        m = 1 if n - d == 1 and d == 1 else max(3, n - d) if d > 1 else n - 1
        _TRAME[(n, d)] = [[(j, b) for j, b in enumerate(bases(n, d, (n - d) * i / float(m))) if b] for i in range(m + 1)]
    return _TRAME[(n, d)]


def maillage(faces):
    """(points, [(a, b, c, d)]) : le volume en facettes, points communs réunis, tourné vers l'extérieur. Pour l'aperçu : bien moins
    long que d'assembler des surfaces et de les mailler."""
    pts, rang, Q = [], {}, []
    for P, du, dv in faces:
        U, V, G = _trame(len(P), du), _trame(len(P[0]), dv), []
        for A in U:
            M = [[sum(b * P[i][j][x] for i, b in A) for x in (0, 1, 2)] for j in range(len(P[0]))]
            L = []
            for C in V:
                p = tuple(sum(b * M[j][x] for j, b in C) for x in (0, 1, 2))
                k = tuple(int(round(x * 19973.137)) for x in p)        # 0,05 mm ; pas un compte rond, où les arrondis hésitent
                if k not in rang:
                    rang[k] = len(pts)
                    pts.append(p)
                L.append(rang[k])
            G.append(L)
        for L, M in zip(G, G[1:]):
            for a, b, c, d in zip(L, M, M[1:], L[1:]):
                q = [x for i, x in enumerate((a, b, c, d)) if x != (a, b, c, d)[i - 1]]
                if len(set(q)) == len(q) >= 3:
                    Q.append(tuple(q) if len(q) == 4 else (q[0], q[1], q[2], q[2]))
    return pts, Q


def _grande(P):
    """Vrai si la face n'est pas réduite à une ligne (côté d'une marche qui finit en pointe)."""
    A = 0.0
    for L, M in zip(P, P[1:]):
        for a, b, c, d in zip(L, L[1:], M[1:], M):
            u, w = [c[i] - a[i] for i in range(3)], [d[i] - b[i] for i in range(3)]
            A += math.sqrt((u[1] * w[2] - u[2] * w[1]) ** 2 + (u[2] * w[0] - u[0] * w[2]) ** 2 + (u[0] * w[1] - u[1] * w[0]) ** 2)
    return A > 1e-9


def _racine(f, a, b):
    """Zéro de f entre a et b (dichotomie), ou None."""
    fa, fb = f(a), f(b)
    if (fa > 0) == (fb > 0):
        return None
    for _i in range(50):
        c = (a + b) / 2.0
        if (f(c) > 0) == (fa > 0):
            a = c
        else:
            b = c
    return (a + b) / 2.0


def portion(B, de, a, haut, bas, tr=None, n=6, sol=True, fondre=False):
    """Tronçons de la bande entre les rangs de = (u gauche, u droite) et a, coupés aux nez, aux coudes et au sol.
    haut, bas : fonctions de (u gauche, u droite, v). tr : place réelle dans le rang, (bout, bout) -> (bout, bout).
    fondre : réunit les tronçons droits qui se suivent, et les tronçons courbes qui se suivent (une seule surface lisse)."""
    ug, ud = lambda t: _lerp(de[0], a[0], t), lambda t: _lerp(de[1], a[1], t)
    K, durs = [0.0, 1.0], set()
    for x0, x1, c in ((de[0], a[0], "gauche"), (de[1], a[1], "droite")):
        if x1 - x0 < 1e-9:
            continue
        for k in range(int(math.floor(x0)), int(math.ceil(x1)) + 1):
            K.append((k - x0) / (x1 - x0))
            if 0 <= k < B.N:
                for cc, t in B.coudes(k):
                    if cc == c:
                        K.append((k + t - x0) / (x1 - x0))
                        durs.add(round(K[-1], 7))
                if B.pas != PAS and B.m[k]["type"] == "palier":       # un palier et une marche n'ont pas la même longueur : fondus, ils ondulent
                    durs.update(round((q - x0) / (x1 - x0), 7) for q in (k, k + 1))
            if B.pas != PAS and 0 < k < B.N and B.angle_au_nez(c, k):
                durs.add(round((k - x0) / (x1 - x0), 7))
    for c, C in (B.base or B).tours.items():               # début et fin des arcs du retournement
        x0, x1 = (de[0], a[0]) if c == "gauche" else (de[1], a[1])
        for u in C.ruptures:
            if x0 < u < x1:
                K.append((u - x0) / (x1 - x0))
                durs.add(round(K[-1], 7))
    if sol:
        for w in (0.0, 1.0):
            t = _racine(lambda t: bas(ug(t), ud(t), w), 0.0, 1.0)
            if t is not None:
                K.append(t)
                durs.add(round(t, 7))
    K = sorted(t for t in K if 0.0 <= t <= 1.0)
    K = [t for i, t in enumerate(K) if i == 0 or t - K[i - 1] > 1e-6]
    if K[-1] < 1.0:
        K[-1] = 1.0
    zb = (lambda g, d, w: max(0.0, bas(g, d, w))) if sol else bas

    def fait(t0, t1, n):
        f = lambda t: (ug(_lerp(t0, t1, t)), ud(_lerp(t0, t1, t)))
        rang = lambda t: B.rang(*f(t))
        # sur un palier, un tronçon peut faire 2 m : un point tous les 15 cm, sinon deux faces voisines ne se suivent plus
        S = B.base or B                                # l'escalier et sa rampe : autant de points, donc les mêmes bords
        long = max(abs(S.s(c, f(1.0)[i]) - S.s(c, f(0.0)[i])) for i, c in enumerate(("gauche", "droite")))
        n = max(n, min(20, 3 + int(long / PAS))) if B.pas == PAS else max(7, min(80, 3 + int(long / B.pas)))
        return Troncon((lambda t: tr(*(rang(t) + f(t)))) if tr else rang,
                       lambda t, w: haut(f(t)[0], f(t)[1], w), lambda t, w: zb(f(t)[0], f(t)[1], w), n)
    out = [(t0, t1, fait(t0, t1, n)) for t0, t1 in zip(K, K[1:])]
    if fondre:
        L, juge = [out[0]], (B.base or B).juge
        # contre une rampe, c'est la sous-face commune qui décide : les deux voisins fondent les mêmes tronçons
        droit = (lambda t0, t1, x: _affine(lambda t: juge(ug(_lerp(t0, t1, t)), ud(_lerp(t0, t1, t))))) if juge else lambda t0, t1, x: x.droit
        for t0, t1, x in out[1:]:
            p = L[-1]
            if round(t0, 7) not in durs and droit(p[0], p[1], p[2]) == droit(t0, t1, x):
                y = fait(p[0], t1, p[2].n + max(2, x.n - 3))
                if droit(p[0], t1, y) == droit(t0, t1, x):
                    L[-1] = (p[0], t1, y)
                    continue
            L.append((t0, t1, x))
        out = L
    return [x[2] for x in out]


def _montee(B, k):
    """Sens de la montée au nez de la marche k : perpendiculaire au nez, vers l'intérieur."""
    a, b = B.m[k]["av_g"], B.m[k]["av_d"]
    d = _vers(a, b)
    return (-d[1], d[0])


def _decale_rang(B, k, l):
    """Rang du nez k, avancé de l dans le sens de la montée (l négatif : vers le bas)."""
    a, b = B.rang(k, k)
    n = _montee(B, k)
    return _plus(a, n, l), _plus(b, n, l)


def _nez(B, k, nez, ep_nez):
    """Débord du nez : une bande droite devant la marche k."""
    z, p, q = (k + 1) * B.h, _decale_rang(B, k, -nez), B.rang(k, k)
    return Troncon(lambda t: (_entre(p[0], q[0], t), _entre(p[1], q[1], t)), lambda t, w: z, lambda t, w: z - ep_nez)


# -- Marches rapportées : dessus mince et contremarche ------------------------------------------------
def marches_rapportees(r, v, contremarches=True, B=None, enduites=False):
    """Dessus de marche avec son nez, contremarches ; communs aux limons, aux crémaillères et aux voûtes.
    B : bande où les marches s'arrêtent, quand un limon ou une rampe maçonnée les reçoit.
    enduites : pas de contremarche rapportée sur une voûte ; c'est l'enduit qui couvre la maçonnerie d'une marche à l'autre."""
    h, em, nez, ec = r["h"], v["ep_marche"], v["nez"], v["ep_contremarche"]
    out, M = [], r["marches"]
    if B:
        M = [_reduite(B, k) for k in range(B.N)]
    for mc in M:
        z = mc["niveau"] * h
        a, b = mc["av_g"], mc["av_d"]
        d = _vers(a, b)
        n = (-d[1], d[0])
        dalle = [_plus(a, n, -nez), _plus(b, n, -nez)] + ep.contour(mc)[2:]
        if ep._dist(a, mc["ar_g"]) < 1e-9:            # tournante ou palier d'angle : le point commun est repris à l'arrière
            dalle.append(a)
        out.append({"role": "marches", "prisme": dalle, "z0": z - em, "z1": z})
        if contremarches:
            out.append({"role": "enduit" if enduites else "marches", "prisme": [a, b, _plus(b, n, ec), _plus(a, n, ec)], "z0": z - h, "z1": z - em})
    if contremarches and M and not enduites:
        a, b = B.rang(B.N, B.N) if B else r["arrivee"]
        d = _vers(a, b)
        n = (d[1], -d[0])
        out.append({"role": "marches", "prisme": [a, b, _plus(b, n, ec), _plus(a, n, ec)], "z0": (r["n"] - 1) * h, "z1": r["n"] * h})
    return out


def _reduite(B, k):
    """La marche k, telle que la bande la coupe."""
    L = {}
    for i, c in enumerate(("gauche", "droite")):
        P, S = B.cotes[c][k]
        L[c] = [B.rang(k + t, k + t)[i] for t in ([x / S[-1] for x in S] if S[-1] > EPS else [0.0, 0.5, 1.0])]
    return ep._marche(B.m[k]["niveau"], B.m[k]["type"], L["gauche"][0], L["droite"][0], L["gauche"][-1], L["droite"][-1], L["gauche"], L["droite"])


# -- Marches massives en pierre (p. 265, 344-353) -----------------------------------------------------
def marches_pierre(B, D, v, forme, nez):
    """Un bloc par marche. Chacun repose sur le précédent de la longueur du recouvrement.
    délardée : dessous taillé suivant la pente, joints perpendiculaires à la sous-face ; à ressauts : section rectangulaire ;
    dalles : porte-à-faux, chaque dalle est libre."""
    h, N, rec, e = B.h, B.N, v["recouvrement"], v["ep_talon"]
    out = []
    ch = lambda k: (k + B.part("gauche", k, rec), k + B.part("droite", k, rec)) if k < N else (N, N)
    for k in range(N):
        z = (k + 1) * h
        haut = lambda g, d, w, z=z: z
        T = []
        if forme == DALLES:
            t = v["ep_dalle"]
            if nez > 0:
                T.append(_nez(B, k, nez, t))
            T += portion(B, (k, k), (k + 1, k + 1), haut, lambda g, d, w, z=z: z - t, sol=False)
            out.append(corps("marches", T))
            continue
        if nez > 0:
            T.append(_nez(B, k, nez, min(0.05, h / 3.0)))
        fin = ch(k + 1)
        if forme == RESSAUTS or (k == 0 and N == 1):
            T += portion(B, (k, k), fin, haut, lambda g, d, w, z=z: z - h, sol=False)
            out.append(corps("marches", T))
            continue
        sf = lambda g, d, w: D.z(g, d, w, 0.0, e)

        def pied(j, u):
            """Rang, plus loin, où le joint parti du bout du recouvrement atteint la sous-face."""
            x = []
            for c, q in (("gauche", u[0]), ("droite", u[1])):
                p = max(0.0, min(PENTE_MAXI, D.pente(c, q)))
                x.append(q + min(0.3, B.part(c, j, max(0.0, j * h - max(0.0, D.cote(c, q, 0.0, e))) * p / (1 + p * p))))
            return tuple(x)

        if k == 0:
            debut = (0, 0)
        else:
            debut = ch(k)
            T += portion(B, (k, k), debut, haut, lambda g, d, w, z=z: z - h, sol=False)
            p = pied(k, debut)
            T.append(_joint(B, debut, p, haut, lambda w, z=z: z - h, sf, bas=True))
            debut = p
        if k == N - 1:
            T += portion(B, debut, (N, N), haut, sf)
        else:
            T += portion(B, debut, fin, haut, sf)
            T.append(_joint(B, fin, pied(k + 1, fin), haut, lambda w, z=z: z, sf, bas=False))
        out.append(corps("marches", T))
    return out


def _joint(B, de, a, haut, z0, sf, bas):
    """Tronçon du joint : le plan incliné qui va de z0, au rang de, jusqu'à la sous-face, au rang a.
    bas : le joint est sous le bloc (il repose sur le précédent) ; sinon il est au-dessus (il reçoit le suivant)."""
    f = lambda t: (_lerp(de[0], a[0], t), _lerp(de[1], a[1], t))
    fin = lambda w: max(0.0, sf(a[0], a[1], w))
    p, q = B.rang(*de), B.rang(*a)
    rang = lambda t: (_entre(p[0], q[0], t), _entre(p[1], q[1], t))
    inc = lambda t, w: _lerp(z0(w), fin(w), t)
    plan = lambda t, w: _lerp(max(0.0, sf(de[0], de[1], w)), fin(w), t)
    if B.pas != PAS:                                   # contre une rampe, la vraie sous-face : au collet, la corde s'en écarte de 2 cm
        plan = lambda t, w: max(0.0, sf(f(t)[0], f(t)[1], w))
    return Troncon(rang, (lambda t, w: haut(f(t)[0], f(t)[1], w)) if bas else inc, inc if bas else plan)


# -- Ce qui porte ---------------------------------------------------------------------------------------
def massif(B, v):
    """Maçonnerie pleine jusqu'au sol, sous des marches qui se recouvrent (p. 264, 343, fig. 30 p. 359)."""
    h, N, rec, T = B.h, B.N, v["recouvrement"], []
    ch = lambda k: (k + B.part("gauche", k, rec), k + B.part("droite", k, rec)) if k < N else (N, N)
    for k in range(1, N):
        T += portion(B, ch(k), ch(k + 1), lambda g, d, w, z=k * h: z, lambda g, d, w: 0.0, sol=False)
    return [corps("remplissage", T)] if T else []


def paillasse(B, D, v):
    """Paillasse continue sous des marches balancées : sous-face réglée entre les deux courbes développées."""
    T = []
    for k in range(B.N):
        T += portion(B, (k, k), (k + 1, k + 1), lambda g, d, w, z=(k + 1) * B.h: z, lambda g, d, w: D.z(g, d, w, 0.0, v["ep_paillasse"]))
    return [corps("structure", T)]


def cremailleres(B, D, v):
    """Une ou deux nervures découpées au profil des marches, qui débordent de part et d'autre (p. 241, 290, 314)."""
    h, em, l = B.h, v["ep_marche"], v["l_cremaillere"]
    out = []
    for x in ((0.5,) if int(v["nb_cremailleres"]) == 1 else (0.2, 0.8)):
        def tr(a, b, _g, _d, x=x):
            d, c = _vers(a, b), _entre(a, b, x)
            return _plus(c, d, -l / 2.0), _plus(c, d, l / 2.0)
        T = []
        bas = lambda g, d, w, x=x: D.z(g, d, x, 0.0, v["ep_paillasse"])
        for k in range(B.N):
            q = (k + B.part("gauche", k, v["ep_contremarche"]), k + B.part("droite", k, v["ep_contremarche"])) if v["contremarches"] else (k, k)
            if v["contremarches"] and k > 0:
                T += portion(B, (k, k), q, lambda g, d, w, z=k * h: z, bas, tr)
            T += portion(B, q, (k + 1, k + 1), lambda g, d, w, z=(k + 1) * h - em: z, bas, tr)
        out.append(corps("structure", T))
    return out


def voute(B, D, v, quoi, jour, part=None, pris=(), zones=None):
    """Voûte continue sous les marches, remplissage au-dessus, socle plein au départ (p. 268-276). part : voir volumes().
    pris : côtés où une rampe ou un limon couvre la rive. zones : liste où ranger ce qu'on voit du dessous, voir SousFace."""
    em, e = v["ep_marche"], v["ep_voute"]
    h, N = B.h, B.N
    c0 = em + MORTIER                                  # du dessus de la marche à l'extrados, à l'angle rentrant
    mur = autre(jour)
    dv, nv, vs = 1, 2, None
    trav_b = trav_h = lambda g, d, w: 0.0
    fixe = c0
    if quoi == ALGERIENNE:
        # Au collet, la voûte passe deux hauteurs de marche et quelques centimètres sous la marche finie (p. 272), soit une
        # hauteur et 3 cm sous l'angle rentrant ; elle retombe vers le mur, davantage dans les angles.
        fixe = max(c0, h + 0.03 - e * math.sqrt(1.0 + min(1.0, h / B.g) ** 2))
        S = []
        for k in range(N):
            for c, t in B.coudes(k):
                if c == mur:
                    S.append(B.s(mur, k + t))
        f0, f1, dv, nv = v["fleche_mur"], max(v["fleche_mur"], v["fleche_angle"]), 3, 6

        def trav_b(g, d, w):
            s = B.s(mur, g if mur == "gauche" else d)
            x = max([math.cos(math.pi / 2 * min(1.0, abs(s - q) / 0.80)) ** 2 for q in S] or [0.0])
            y = min(1.0, max(0.0, w if jour == "gauche" else 1.0 - w))          # au-delà des bords, sous une rampe : comme au bord
            return (f0 + (f1 - f0) * x) * y * y
        trav_h = trav_b
    elif quoi == BERCEAU:
        # Berceau tournant entre le noyau et le mur : plein cintre, ou surbaissé (p. 274-276, 346-347).
        dv, nv = 3, 9
        vs = [(1.0 - math.cos(math.pi * x)) / 2.0 for x in greville(nv, dv)[0]]
        F = v["fleche_berceau"] * B.largeur() / 2.0
        arc = lambda w: 1.0 - math.sqrt(max(0.0, 1.0 - (2 * w - 1) ** 2))
        trav_b, trav_h = (lambda g, d, w: F * arc(w)), (lambda g, d, w: 0.6 * F * arc(w))
    if quoi == CATALANE:
        return _catalane(B, v, c0, e, part, pris, zones)
    ext = lambda g, d, w: D.z(g, d, w, fixe, 0.0) - trav_h(g, d, w)
    intr = lambda g, d, w: D.z(g, d, w, fixe, e) - trav_b(g, d, w)
    t = ep_enduit(v)

    def fini(g, d, w):
        """Sous-face de l'enduit : t d'équerre à la brique, dans les deux sens."""
        x = min(1.0, max(0.0, w))
        a, b = max(0.0, x - 0.02), min(1.0, x + 0.02)
        q = (trav_b(g, d, b) - trav_b(g, d, a)) / ((b - a) * max(0.1, ep._dist(*B.rang(g, d))))
        return intr(g, d, w) - (D.z(g, d, w, fixe, e) - D.z(g, d, w, fixe, e + t)) * min(RAIDE, math.sqrt(1.0 + q * q))
    u0 = _naissance(fini if t else intr, N)
    if t:
        out = _enduit(B, v, t, [(u0, N, ext, intr, fini)] if u0 < N else [], dv, nv, vs, part, pris, zones)
    else:
        if zones is not None:
            zones += [((0.0, 0.0), (u0, u0), AU_SOL), ((u0, u0), (N, N), intr)]
        if part == LIGNE:
            return []
        out = [corps("structure", portion(B, (u0, u0), (N, N), ext, intr, n=6, sol=False, fondre=True), dv, nv, vs)] if u0 < N else []
    return out + (_remplissage(B, v, ext, [(0.0, u0)], dv, nv, vs, fin=_bout(B, t)) if part not in (VU, LIGNE) else [])


def _bout(B, t):
    """Rang où la brique s'arrête à l'arrivée : l'enduit, épais de t, en couvre le bout."""
    return tuple(B.N - min(0.4, B.part(c, B.N - 1, t)) for c in ("gauche", "droite")) if t else (B.N, B.N)


def _enduit(B, v, t, volees, dv, nv, vs, part=None, pris=(), zones=None):
    """La voûte et son enduit au plâtre, découpés aux mêmes rangs pour que leur face commune soit la même. L'enduit couvre toute la
    brique qui n'est pas sous une marche : une couche continue du départ à l'arrivée, paliers compris, retournée sur le bout du
    socle, sur le ressaut entre deux volées et sur le bout de l'arrivée ; puis une rive de chaque côté.
    volees : [(rang de départ, rang d'arrivée, dessus de la voûte, sous-face de la brique, sous-face de l'enduit)] ; aucune si
    l'escalier est trop bas pour qu'une voûte sorte du sol. part : voir volumes()."""
    W = [i / 8.0 for i in range(9)]
    pas = lambda u, s: tuple(min(0.4, B.part(c, min(B.N - 1, int(u + 1e-9)) if s > 0 else int(math.ceil(u - 1e-9)) - 1, t)) for c in ("gauche", "droite"))
    h, em, bout = B.h, v["ep_marche"], _bout(B, t)
    S, out = [], []                                    # S : (de, à, sous-face de la brique, dessous de l'enduit)
    for i, (a, b, ext, brique, fini) in enumerate(volees):
        de, fin, deja = (a, a), (b, b) if b < B.N else bout, len(S)
        bas = lambda g, d, w, f=fini: max(0.0, f(g, d, w))
        tete = queue = None
        if i == 0 and a > 0 and max(fini(a, a, w) for w in W) > 0.02:
            tete = lambda g, d, w: 0.0                 # le bout du socle, là où la voûte est déjà haute
        elif i > 0 and max(fini(a, a, w) - volees[i - 1][4](a, a, w) for w in W) > 0.005:
            tete = lambda g, d, w, f=bas, p=volees[i - 1][4], a=a: max(0.0, min(f(g, d, w), p(a, a, w)))
        if i + 1 < len(volees) and max(fini(b, b, w) - volees[i + 1][4](b, b, w) for w in W) > 0.005:
            queue = lambda g, d, w, f=bas, p=volees[i + 1][4], b=b: max(0.0, min(f(g, d, w), p(b, b, w)))
        if tete:
            p = pas(a, 1)
            S.append((de, (a + p[0], a + p[1]), brique, tete))
            de = S[-1][1]
        if queue:
            p = pas(b, -1)
            fin = (b - p[0], b - p[1])
        S.append((de, fin, brique, bas))
        if queue:
            S.append((fin, (b, b), brique, queue))
        if part not in (VU, LIGNE):
            T = []
            for x, y, q, _b in S[deja:]:
                T += portion(B, x, y, ext, q, n=7, sol=False, fondre=True)
            out.append(corps("structure", T, dv, nv, vs))
    if part == CACHE:
        return out
    fini = volees[-1][4] if volees else None           # à l'arrivée, l'enduit monte jusque sous la dernière marche
    S.append((bout, (B.N, B.N), lambda g, d, w: B.N * h - em, (lambda g, d, w: max(0.0, fini(g, d, w))) if fini else AU_SOL))
    if zones is not None:
        zones += [((0.0, 0.0), S[0][0], AU_SOL)] + [(de, a, bas) for de, a, _h, bas in S]
    if part == LIGNE:
        return []
    T = []
    for de, a, haut, bas in S:
        T += portion(B, de, a, haut, bas, n=7, sol=False, fondre=True)
    out.append(corps("enduit", T, dv, nv, vs))
    for c in ("gauche", "droite"):                     # une rampe ou un limon descend jusqu'à la sous-face : il couvre la rive
        if c not in pris:
            out.append(_rive(B, v, t, S, c))
    return out


def _rive(B, v, t, S, c):
    """L'enduit d'un côté : une bande épaisse de t, de la sous-face finie au dessous des marches, une assise par marche."""
    i, w = (0, 0.0) if c == "gauche" else (1, 1.0)
    tr = _bandeau(B, c, -t, 0.0)
    zone = [((0.0, 0.0), S[0][0], lambda g, d, x: 0.0)] + [(de, a, bas) for de, a, _h, bas in S]
    h, em, T = B.h, v["ep_marche"], []
    for de, a, bas in zone:
        x, y = de[i], a[i]
        if y - x < 1e-6:
            continue
        f = lambda u, de=de, a=a, x=x, y=y: tuple(_lerp(de[j], a[j], (u - x) / (y - x)) for j in (0, 1))
        K = [x, y]
        for k in range(int(math.floor(x)), int(math.ceil(y))):       # une assise par marche, comme le remplissage
            K += [float(k)] + ([k + min(0.25, B.part(c, k, v["ep_contremarche"]))] if v["contremarches"] else [])
        K = _dedupe(u for u in K if x <= u <= y)
        for u0, u1 in zip(K, K[1:]):
            k = int((u0 + u1) / 2.0)
            sous = v["contremarches"] and (u0 + u1) / 2.0 < k + min(0.25, B.part(c, k, v["ep_contremarche"]))
            z = k * h if sous else (k + 1) * h - em
            if z > 1e-6:
                T += portion(B, f(u0), f(u1), lambda g, d, x, z=z: z, lambda g, d, x, f=bas: f(g, d, w), tr, sol=False)
    return corps("enduit", T)


def _naissance(intr, N):
    """Rang où la sous-face est sortie du sol sur toute la largeur : la voûte y prend naissance, sur le socle."""
    f = lambda u: min(intr(u, u, w) for w in (0.0, 0.05, 0.25, 0.5, 0.75, 0.95, 1.0))
    if f(0.0) > 0:
        return 0.0
    for i in range(1, 8 * N + 1):
        if f(i / 8.0) > 0:
            u = _racine(f, (i - 1) / 8.0, i / 8.0) + 1e-4
            u = u if abs(u - round(u)) > 0.02 else float(int(round(u)))
            return u if N - u > 0.5 else float(N)      # une demi-marche de voûte ne porte rien : tout est socle
    return float(N)


def _remplissage(B, v, ext, pleins, dv=1, nv=2, vs=None, rangs=None, fin=None):
    """Maçonnerie entre la voûte et les marches, une assise par marche (celles de rangs, ou toutes).
    pleins : (u, u) où elle descend au sol (le socle). fin : rang où elle s'arrête à l'arrivée."""
    h, em, ec, out = B.h, v["ep_marche"], v["ep_contremarche"], []
    for k in rangs or range(B.N):
        # au plus un quart de la marche : au collet, la voûte monte plus vite que l'épaisseur de la contremarche ne le permet
        q = (k + min(0.25, B.part("gauche", k, ec)), k + min(0.25, B.part("droite", k, ec))) if v["contremarches"] else (k, k)
        coupe = [u for p in pleins for u in p if k + 1e-6 < u < k + 1 - 1e-6]
        bornes = [k] + sorted(coupe) + [k + 1]
        for a, b in zip(bornes, bornes[1:]):
            plein = any(p[0] - 1e-6 <= a and b <= p[1] + 1e-6 for p in pleins)
            bas = (lambda g, d, w: 0.0) if plein else ext
            T = []
            m = q
            if v["contremarches"] and a == k:
                if max(q) >= b - 1e-6:                 # socle coupé dans l'épaisseur de la contremarche
                    m = (min(q[0], _lerp(a, b, 0.5)), min(q[1], _lerp(a, b, 0.5)))
                if k > 0:
                    T += portion(B, (k, k), m, lambda g, d, w, z=k * h: z, bas, sol=False)
            else:
                m = (max(a, min(q[0], _lerp(a, b, 0.5))), max(a, min(q[1], _lerp(a, b, 0.5)))) if a == k else (a, a)
            T += portion(B, m, fin if fin and b == B.N else (b, b), lambda g, d, w, z=(k + 1) * h - em: z, bas, sol=False)
            out.append(corps("remplissage", T, dv, nv, vs))
    return out


def _cintre(a, Lv, L, top, h, g, c0):
    """(hauteur de l'extrados à l'arrivée, creux au départ) d'un demi-berceau : z = zc - X (1 - s/L)². Une hauteur de marche plus
    bas que le palier, sinon la volée suivante repartirait trop bas ; assez de cintre pour rester sous les angles rentrants."""
    zc, X = top - h - c0 - 0.01, 0.0
    for q in range(41):
        s = Lv * q / 40.0
        X = max(X, (zc - (a * h + s * h / g - c0 - 0.01)) / (1.0 - s / L) ** 2)
    return zc, X


def _fonds_catalane(v, r):
    """Du dessus de chaque marche au dessous du demi-berceau qui la porte."""
    M, h, g, out, i = r["marches"], r["h"], r["giron"], [], 0
    c0, e = v["ep_marche"] + MORTIER, v["ep_voute"] + ep_enduit(v)
    while i < len(M):
        j = i
        while j < len(M) and M[j]["type"] != "palier":
            j += 1
        Lv = (j - i) * g
        Lp = ep.mesure_palier(M[j])[0] if j < len(M) else 1.0
        L = max(Lv + Lp, Lv + 0.30)
        zc, X = _cintre(i, Lv, L, ((j if j < len(M) else len(M)) + 1) * h, h, g, c0)
        for k in range(i, min(j + 1, len(M))):
            x = 1.0 - (k - i) * g / L                  # au nez de la marche, là où le berceau est le plus bas
            out.append((k + 1) * h - (zc - X * x * x - e * math.sqrt(1.0 + (2 * X * x / L) ** 2)))
        i = j + 1
    return out


def fonds(v, r):
    """Pour chaque marche, du dessus au point le plus bas de ce qui la porte. Sert à l'échappée."""
    v = dict(DEFAUTS, **v)
    v["structure"] = retenue(v, r)
    if v["structure"] == CATALANE:
        d = max(v["debord"] if v["rampe"] != AUCUN and not au_sol(v) and v["forme_debord"] == SUIVI else 0.0, v["retombee"] if v["limon"] != AUCUN else 0.0)
        return _fonds_tendus(v, r, [f + d for f in _fonds_catalane(v, r)])
    a, b = ep.dessous(v, r["h"], r["giron"])
    if lissee(v, r):
        b = max(a, b)                                  # sous un palier, la sous-face part de celle de la volée
    plus = [0.0]
    if v["structure"] != LIMONS:
        plus += [v["retombee"]] if v["limon"] != AUCUN else []
        plus += [v["debord"]] if v["rampe"] != AUCUN and not au_sol(v) and v["forme_debord"] == SUIVI else []
    a, b = a + max(plus), b + max(plus)
    M, F = r["marches"], []
    for i, m in enumerate(M):                          # contre un palier, le lissage descend un peu plus, vers l'angle
        coin = (v["structure"] not in (BETON, LIMONS) or lissee(v, r)) and any(x["type"] == "palier" for x in M[max(0, i - 1):i + 2])
        serre = v.get("forme") == ep.COURBE and m["type"] == "balancee"         # deux tournants proches sur une ligne dessinée
        F.append((b if m["type"] == "palier" else a) + (0.06 if coin else 0.04 if serre else 0.0))
    return _fonds_tendus(v, r, F)


def _fonds_tendus(v, r, F):
    """Une rampe à dessous droit passe plus bas que la sous-face, plus ou moins selon la marche."""
    if v["structure"] == LIMONS or v["rampe"] == AUCUN or au_sol(v) or v["forme_debord"] != TENDU:
        return F
    S = _sous_face(r, v)
    for c in _appuis(r, v, v["structure"])[1]:
        L = S.ligne(c)
        z = lambda k: max(0.0, L[0] * S.base.s(c, k) + L[1] - v["debord"]) if L else 0.0
        F = [max(f, (k + 1) * r["h"] - min(z(k), z(k + 1))) for k, f in enumerate(F)]
    return F


def _catalane(B, v, c0, e, part=None, pris=(), zones=None):
    """Un demi-berceau par volée (p. 269-271) : droit en travers, cintré dans la longueur, raide au départ, horizontal en arrivant
    au mur qui lui fait face ; le palier est pris dans la voûte. La volée suivante repart plus bas, sur la précédente."""
    h, N, out = B.h, B.N, []
    vol, i = [], 0
    while i < N:                                       # chaque volée avec le palier qui la suit
        j = i
        while j < N and B.m[j]["type"] != "palier":
            j += 1
        vol.append((i, min(j + 1, N), j))
        i = min(j + 1, N)
    P, t = [], ep_enduit(v)
    for a, b, j in vol:
        o, d = B.rang(a, a)[0], _montee(B, a)
        long = lambda p, o=o, d=d: (p[0] - o[0]) * d[0] + (p[1] - o[1]) * d[1]
        Lv = (j - a) * B.g
        if j < N and j >= a:
            L, top = max(long(p) for p in ep.contour(B.m[j])), (j + 1) * h
        else:                                          # dernière volée : le berceau finirait sous le plancher
            L, top = Lv + 1.0, (N + 1) * h
        L = max(L, Lv + 0.30)
        zc, X = _cintre(a, Lv, L, top, h, B.g, c0)

        def ext(g, d2, w, long=long, L=L, zc=zc, X=X):
            p = _entre(*(B.rang(g, d2) + (w,)))
            x = 1.0 - min(1.0, max(0.0, long(p) / L))
            return zc - X * x * x

        def intr(g, d2, w, ext=ext, long=long, L=L, X=X):
            p = _entre(*(B.rang(g, d2) + (w,)))
            x = 1.0 - min(1.0, max(0.0, long(p) / L))
            return ext(g, d2, w) - e * math.sqrt(1.0 + (2 * X * x / L) ** 2)
        P.append((a, b, ext, intr, (lambda g, d2, w, intr=intr, ext=ext: intr(g, d2, w) - (ext(g, d2, w) - intr(g, d2, w)) * t / e)))
    dv, nv = 3, 4
    pleins, E = [], []
    for a, b, ext, intr, fini in P:
        u0 = a
        if a == 0:
            u0 = _naissance(fini if t else intr, b)
            pleins = [(0.0, u0)]
        if u0 < b:
            E.append((u0, b, ext, (lambda g, d, w, f=intr: max(0.0, f(g, d, w))), fini))
        if zones is not None and not t:
            zones += ([((0.0, 0.0), (u0, u0), AU_SOL)] if a == 0 else []) + ([((u0, u0), (b, b), intr)] if u0 < b else [])
        if u0 < b and not t and part != LIGNE:
            out.append(corps("structure", portion(B, (u0, u0), (b, b), ext, lambda g, d, w, f=intr: max(0.0, f(g, d, w)),
                                                   n=7, sol=False, fondre=True), dv, nv))

    def dessus(k):
        for q in P:
            if q[0] <= k < q[1]:
                return q[2]
    if t:
        out += _enduit(B, v, t, E, dv, nv, None, part, pris, zones)
    for k in range(N if part not in (VU, LIGNE) else 0):
        out += _remplissage(B, v, dessus(k), pleins, dv, nv, rangs=(k,), fin=_bout(B, t))
    return out


# -- Limon, rampe d'appui -------------------------------------------------------------------------------
def _travers(B, c, u):
    """_oblique, sans à-coup : contre une rampe, la valeur d'un angle vif du bord se fond dans celles d'un tiers de marche alentour.
    Sinon deux surfaces voisines, qui n'ont pas les mêmes points, s'y écartent de quelques millimètres."""
    if B.pas == PAS:
        return _oblique(B, c, u)
    x = B.obliques.get((c, u))
    if x is None:
        x = _oblique(B, c, u)
        for q in B.angles(c):
            e = abs(u - q)
            if 2e-3 < e < 0.35:
                w = 1.0 - e / 0.35
                x += (_oblique(B, c, q) - _oblique(B, c, q + (4e-3 if u > q else -4e-3))) * w * w * (3.0 - 2.0 * w)
        B.obliques[(c, u)] = x
    return x


def _oblique(B, c, u):
    """Allongement à donner le long du nez pour qu'une épaisseur mesurée d'équerre au côté c soit juste, moyenne des deux
    côtés du point (la même valeur pour les deux tronçons qui s'y rejoignent)."""
    out, i = [], 0 if c == "gauche" else 1
    R = B.rang(u, u)
    w = _vers(R[i], R[1 - i])
    cotes, k = (-2e-3, 2e-3), int(round(u))
    if B.pas != PAS and abs(u - k) < 2e-3 and 0 < k < B.N and (B.m[k]["type"] == "palier") != (B.m[k - 1]["type"] == "palier"):
        cotes = cotes[:1] if B.m[k]["type"] == "palier" else cotes[1:]        # au bord d'un palier, la volée reste droite jusqu'au bout
    for x in cotes:
        q = min(max(u + x, 0.0), float(B.N))
        p = B.rang(q, q)[i]
        if ep._dist(p, R[i]) > 1e-7:
            t = _vers(p, R[i])
            out.append(1.0 / max(0.67, abs(t[0] * w[1] - t[1] * w[0])))
    return sum(out) / len(out) if out else 1.0


def _bandeau(B, c, e0, e1):
    """Place, le long du côté c, d'une bande comprise entre les distances e0 et e1 au bord (vers les marches)."""
    C = B.tours.get(c)
    if C:
        def coupe(a, b, g, d):                                # d'équerre au tracé, au rang où la ligne de la marche en atteint la face
            s = C.rang(B, c, g if c == "gauche" else d)[1]
            p, q = C.point(s, e0, C.large), C.point(s, e1, C.large)
            return (p, q) if c == "gauche" else (q, p)
        return coupe
    def tr(a, b, g, d):
        if B.pas != PAS and abs(g - d) > 1e-9:                # rang en biais : on mesure le long du rang droit du côté c
            g = d = g if c == "gauche" else d
            a, b = B.rang(g, g)
        f = _travers(B, c, g)
        if c == "gauche":
            w = _vers(a, b)
            return _plus(a, w, e0 * f), _plus(a, w, e1 * f)
        w = _vers(b, a)
        return _plus(b, w, e1 * f), _plus(b, w, e0 * f)
    return tr


def _pied_bandeau(B, tr, z0, z1, l):
    """Petit tronçon droit devant la première marche."""
    n = _montee(B, 0)
    q = tr(*(B.rang(0, 0) + (0, 0)))
    p = (_plus(q[0], n, -l), _plus(q[1], n, -l))
    return Troncon(lambda t: (_entre(p[0], q[0], t), _entre(p[1], q[1], t)), lambda t, w: z1(t, w), lambda t, w: z0(t, w))


AU_SOL = lambda g, d, w: 0.0


class SousFace(object):
    """Ce qu'on voit du dessous de l'escalier, lu par lui-même et par les rampes et limons maçonnés qui le bordent.
    base : la bande entière, du bord gauche au bord droit ; bande : celle qui reste entre les rampes et les limons ; D : leur sous-face
    commune ; zones : [(rang de départ, rang d'arrivée, hauteur(u gauche, u droite, place en travers de bande))], bout à bout, qui
    peuvent se suivre avec un ressaut ; en travers, une place hors de 0 à 1 est sous la rampe."""

    def __init__(self, r, v, s, jour, limons, rampes, retrait):
        self.r, self.v, self.s, self.jour = r, v, s, jour
        self.pris = tuple(limons) + tuple(rampes)
        self.base = Bande(r, None, COLLET_PLEIN, True)
        self.base.pas = PAS_FIN
        self.large = dict([(c, v["l_limon"]) for c in limons] + [(c, v["ep_rampe"]) for c in rampes])
        for c in self.pris:
            if c == jour:
                poser_tour(self.base, r, v, self.large[c])
        pierre = s == PIERRE and v["sous_face"] != DELARDEE           # blocs cachés derrière la rampe : ils y prennent appui
        self.bande = self.reduite(PRISE_LIMON if pierre else CONTACT, dict((c, x) for c, x in retrait.items() if c not in self.pris),
                                  COLLET_VOUTE if s in VOUTES else COLLET_PLEIN)
        self.pleine = Dessous(self.base)
        T = [_bandeau(self.base, c, self.creux(c), self.large[c]) for c in self.pris]
        self.base.juge = lambda g, d: ([x for q in self.base.rang(g, d) for x in q] + [x for tr in T for q in tr(*(self.base.rang(g, d) + (g, d))) for x in q]
                                       + [self.pleine.z(g, d, w, 0.0, 0.15) for w in (0.0, 1.0)])
        self.D = Vue(self.pleine, self.bande)
        self._zones, self._lignes = None, {}

    def creux(self, c):
        """Où commence la rampe, depuis le bord du jour : au bord, ou au milieu d'un jour trop étroit (un seul mur pour deux volées)."""
        return self.base.tours[c].creux if c in self.base.tours else 0.0

    def reduite(self, prise, retrait=None, pivot=COLLET_PLEIN):
        """La bande de l'escalier, qui entre de prise dans les rampes et les limons."""
        B = self.base

        def bord(c):
            if c in B.tours:
                return lambda u: B.tours[c].rang(B, c, u)[0] - prise
            return lambda u: B.recul(c, u) + self.large[c] * _travers(B, c, u) - prise
        R = Bande(self.r, retrait, pivot, True, dict((c, bord(c)) for c in self.pris))
        R.pas, R.base = PAS_FIN, B
        return R

    def zones(self, c):
        """Zones lues du côté c. Une pierre à ressauts ou en dalles n'a pas de sous-face continue : le bas de la rampe passe au ras de
        ses arêtes les plus basses."""
        v, s, N, h, D = self.v, self.s, self.base.N, self.base.h, self.D
        if s == PIERRE and v["sous_face"] != DELARDEE:
            w, dalle, B = (0.0 if c == "gauche" else 1.0), v["sous_face"] == DALLES, self.bande
            x = 0.0
            for k in range(N):
                u = (k + 1.0,) * 2 if dalle or k == N - 1 else (k + 1 + B.part("gauche", k + 1, v["recouvrement"]),
                                                                k + 1 + B.part("droite", k + 1, v["recouvrement"]))
                x = max(x, D.z(u[0], u[1], w, 0.0, 0.0) - ((k + 1) * h - (v["ep_dalle"] if dalle else h)))
            return [((0.0, 0.0), (N, N), lambda g, d, w: D.z(g, d, w, x, 0.0))]
        if self._zones is None:
            if s in VOUTES:
                Z = []
                voute(self.bande, D, v, s, self.jour, LIGNE, self.pris, Z)
                self._zones = [z for z in Z if max(z[1][0] - z[0][0], z[1][1] - z[0][1]) > 1e-6]
            else:
                e = v["ep_talon"] if s == PIERRE else v["ep_paillasse"]
                self._zones = [((0.0, 0.0), (N, N), lambda g, d, w: D.z(g, d, w, 0.0, e))]
        return self._zones

    def travers(self, c):
        """Place, en travers de l'escalier, d'un point de la rampe ou du limon du côté c, au rang u (w de 0 à 1 dans son épaisseur)."""
        tr, lu, B = _bandeau(self.base, c, self.creux(c), self.large[c]), {}, self.bande
        C = self.base.tours.get(c)
        if C:
            def lieu(u, w):                                # la marche qui passe sous ce point n'est pas toujours celle du rang : la coupe est d'équerre
                x = lu.get((u, w))
                if x is None:
                    p = _entre(*(tr(None, None, u, u) + (w,)))
                    face = w == (1.0 if c == "gauche" else 0.0)
                    y = u if face else C.rang_du_point(self.base, c, p, u)
                    x = lu[(u, w)] = (y, _places(B.rang(y, y), (p, p))[0])
                    if self.s == BERCEAU:
                        x = lu[(u, w)] = (y, min(x[1], 0.0) if c == "gauche" else max(x[1], 1.0))
                return x
            return lieu

        def place(u, w):
            x = lu.get(u)
            if x is None:
                x = _places(B.rang(u, u), tr(*(self.base.rang(u, u) + (u, u))))
                if self.s == BERCEAU:                  # la voûte part d'aplomb : la rampe se lit à sa naissance, pas 5 mm plus loin, déjà 3 cm plus haut
                    x = [min(q, 0.0) if c == "gauche" else max(q, 1.0) for q in x]
                lu[u] = x
            return u, _lerp(x[0], x[1], w)
        return place

    def ligne(self, c):
        """(pente, hauteur à l'origine) de la droite, le long du côté c développé, qui passe sous toute la sous-face, au plus près :
        elle la touche sans jamais monter au-dessus. None si l'escalier ne sort pas du sol."""
        if c in self._lignes:
            return self._lignes[c]
        P, place, i = [], self.travers(c), 0 if c == "gauche" else 1
        for de, a, f in self.zones(c):
            n = max(2, int(math.ceil(16 * (a[i] - de[i]))))
            for j in range(n + 1):
                u = _lerp(de[i], a[i], float(j) / n)
                z = min(f(x, x, y) for w in (0.0, 0.5, 1.0) for x, y in (place(u, w),) for x in (min(max(x, de[i]), a[i]),))
                if z > 1e-6:
                    P.append((self.base.s(c, u), z))
        H = []
        for p in sorted(P):                                # enveloppe basse
            while H and (p[0] - H[-1][0] < 1e-6 or len(H) > 1 and
                         (H[-1][0] - H[-2][0]) * (p[1] - H[-2][1]) <= (H[-1][1] - H[-2][1]) * (p[0] - H[-2][0])):
                if p[0] - H[-1][0] < 1e-6 and p[1] >= H[-1][1]:
                    break
                H.pop()
            else:
                H.append(p)
        L = None
        if len(H) == 1:
            L = (0.0, H[0][1])
        elif H:
            m = sum(p[0] for p in P) / len(P)              # le côté de l'enveloppe sous le milieu : l'écart moyen le plus petit
            for (s0, z0), (s1, z1) in zip(H, H[1:]):
                if s0 <= m <= s1:
                    L = ((z1 - z0) / (s1 - s0), z0 - s0 * (z1 - z0) / (s1 - s0))
        self._lignes[c] = L
        return L

    def bas(self, c, debord=0.0, forme=SUIVI):
        """[(de, à, bas)] : le dessous de la rampe ou du limon du côté c, debord plus bas que la sous-face."""
        if forme == TENDU:
            L, N, B, i = self.ligne(c), self.base.N, self.base, 0 if c == "gauche" else 1
            if L is None:
                return [((0.0, 0.0), (N, N), AU_SOL)]
            return [((0.0, 0.0), (N, N), lambda g, d, w: L[0] * B.s(c, (g, d)[i]) + L[1] - debord)]
        place, i = self.travers(c), 0 if c == "gauche" else 1

        def lue(f, u0, u1):
            def bas(g, d, w):
                u, y = place((g, d)[i], w)
                u = min(max(u, u0), u1)
                return f(u, u, y) - debord
            return bas
        return [(de, a, lue(f, de[i], a[i])) for de, a, f in self.zones(c)]


def _par_zones(B, c, zones, haut, tr, de=None, a=None, fondre=None):
    """Tronçons d'une rampe ou d'un limon, entre les rangs de et a de son côté, coupés aux limites des zones de son dessous."""
    i, T = (0 if c == "gauche" else 1), []
    for z0, z1, bas in zones:
        x, y = z0[i], z1[i]
        u0, u1 = max(x, de if de is not None else x), min(y, a if a is not None else y)
        if u1 - u0 < 1e-6:
            continue
        f = lambda u: tuple(_lerp(z0[j], z1[j], (u - x) / (y - x)) for j in (0, 1))
        T += portion(B, f(u0), f(u1), haut, bas, tr, fondre=de is None if fondre is None else fondre)
    return T


def limon(F, v, c):
    """Limon : bord supérieur au-dessus des nez, bord inférieur parallèle à la sous-face, retombée comprise (p. 241, 291, 351)."""
    B = F.base
    Z, l = Courbe(B, c, "nez"), 0.03
    haut = lambda g, d, w: Z.z(B.s(c, g if c == "gauche" else d)) + v["d_limon"]
    zones = F.bas(c, v["retombee"])
    tr = _bandeau(B, c, F.creux(c), v["l_limon"])
    p = Z.pente(0.0)
    T = [_pied_bandeau(B, tr, lambda t, w: max(0.0, zones[0][2](0, 0, w)), lambda t, w: haut(0, 0, w) - p * l * (1 - t), l)]
    return [corps("appui", T + _par_zones(B, c, zones, haut, tr))]


LIGNES = [(TENDUE, "Tendue : la plus calme dans la fourchette de hauteur"), (NEZ, "Suit chaque marche")]
H_PALIER = 1.00             # garde-corps sur un palier (NF P01-012, 5.1.4)
MAIN_BAS, MAIN_HAUT = 0.80, 1.00     # main courante, depuis le nez de marche (arrêtés du 24/12/2015, art. 6.1, et du 20/04/2017, art. 7-1)


def tendue(v):
    """Vrai si le dessus du garde-corps et la main courante suivent une ligne tendue."""
    return v.get("ligne_gc", NEZ) == TENDUE


def sur_palier(H):
    """Hauteur minimale sur un palier d'un garde-corps qui passe à H au moins au-dessus des nez."""
    return max(H, min(H_PALIER, H + 0.10))


def sous_rampe(v):
    """Hauteur de la main courante sous le dessus de la rampe : la rampe à sa hauteur minimale, la main courante est à la sienne."""
    return max(0.0, v.get("h_rampe", 0.90) - MAIN_BAS)


def ligne_rampe(r, v, c, B=None):
    """Ligne tendue du dessus de la rampe, côté c, sur la bande entière : (escalier_ligne.Ligne, bande).
    Hauteur minimale : celle du réglage au-dessus des nez, 1 m sur un palier. Aucun texte ne donne de maximum pour un mur plein : le
    couloir a la largeur de celui de la main courante (80 cm à 1 m), qui lui reste parallèle."""
    import escalier_mains as em
    if B is None:
        B = Bande(r, None, COLLET_PLEIN, True)
        if c == cote_jour(r, v):
            poser_tour(B, r, v, v.get("ep_rampe", 0.15))
    if B.tours.get(c) and B.tours[c].ligne:
        return B.tours[c].ligne, B
    H, N, A = v.get("h_rampe", 0.90), B.N, B.abscisses[c]
    nez = [(A[k][0][1], (k + 1) * B.h, B.m[k]["type"] == "palier") for k in range(N)] + [(A[-1][-1][1], (N + 1) * B.h, False)]
    if nez[-2][2]:                                                       # palier d'arrivée : de niveau jusqu'au bout
        nez.pop()
    cote = em.JOUR if c == cote_jour(r, v) else em.MUR
    cible = max(H, em.regl(v, "h_mc") + sous_rampe(v)) if em.mode(v, r, cote) != em.AUCUNE else H
    if [1 for a, b in zip(nez, nez[1:]) if a[2] and b[0] - a[0] > 0.02]:
        cible = max(cible, sur_palier(H))
    if B.tours.get(c):
        B.tours[c].ligne = _ligne_tour(r, v, c, B, H, min(cible, H + MAIN_HAUT - MAIN_BAS), em.axe_rampe(v, r, cote))
        return B.tours[c].ligne, B
    return el.tendre(el.couloir(nez, A[-1][-1][1], B.g, B.h, H, H + MAIN_HAUT - MAIN_BAS, sur_palier(H), min(cible, H + MAIN_HAUT - MAIN_BAS))), B


def tourne(r, v):
    """Vrai si le retournement côté jour est dessiné par escalier_retour."""
    return v.get("retour", er.ANCIEN) != er.ANCIEN and tendue(v) and not r.get("perron") and not r.get("fut")


def poser_tour(B, r, v, large):
    """Donne à la bande le tracé que suivent la rampe ou le limon du côté jour, s'il a des angles."""
    c = cote_jour(r, v)
    if not tourne(r, v) or (v.get("rampe", AUCUN) != AUCUN and v.get("chaperon") == REDANS):
        return
    P = er.cotes(r["marches"], c)
    pleine = v.get("rampe", AUCUN) != AUCUN
    for net in (False, True):                                # contre un noyau, les murs d'un angle vont jusqu'à l'angle
        C = er.Contour(P, 1 if c == "gauche" else -1, large, net) if len(P) > 1 else None
        if not C or not C.tours:
            return
        E = [t["jour"] for t in C.tours if er.etroit(t)] if pleine else []
        C.creux, C.ligne, C.forme = (-min(E) / 2.0 if E else 0.0), None, None
        B.tours[c] = C
        C.bouts = [[C.rang_de(B, c, s) for s in C.arcs(t, large)] for t in C.tours]
        C.ruptures = sorted(set(round(u, 9) for x in C.bouts for u in x))
        if not pleine or ligne_rampe(r, v, c, B)[0].forme != er.NOYAU or all(t["demi"] for t in C.tours):
            return


class LigneTour(object):
    """Dessus d'une rampe qui tourne : une ligne, ou une par volée quand un noyau les sépare. s : abscisse sur la ligne où l'on marche, à la
    distance e du jour (l'axe de la main courante, sinon la face de la rampe). au(u) : hauteur au rang u, la même dans toute l'épaisseur."""

    def __init__(self, C, B, c, e, L, coupes, forme, nez):
        self.C, self.B, self.c, self.e, self.L, self.coupes, self.forme = C, B, c, e, L, coupes, forme
        self.p = [p for l, _s in L for p in l.p]
        self.nez, self.secours = nez, any(l.secours for l, _s in L)
        self.hauteurs = [x for l, _s in L for x in l.hauteurs]
        D = [(l.depasse[0], l.depasse[1] + k) for (l, _s), k in zip(L, [0] + [q[2] for q in coupes]) if l.depasse]
        self.depasse = max(D) if D else None

    def _l(self, s):
        i = sum(1 for q in self.coupes if s > q[3])
        return self.L[i]

    def z(self, s):
        l, d = self._l(s)
        return l.z(s - d)

    def pente(self, s):
        l, d = self._l(s)
        return l.pente(s - d)

    def abscisse(self, u):
        return self.C.change(self.C.rang(self.B, self.c, u)[1], self.C.large, self.e)

    def au(self, u):
        return self.z(self.abscisse(u))

    @property
    def sommets(self):
        return [(s + d, z, x) for l, d in self.L for s, z, x in l.sommets]

    def points(self):
        return sorted(s + d for l, d in self.L for s in l.points())


def nez_tour(r, C, B, c, e):
    """[(abscisse à la distance e, hauteur, est un palier)] de chaque nez, plancher d'arrivée compris."""
    o, out = autre(c), []
    for k in range(B.N + 1):
        x = C.croise(B.bord(c, float(k)), B.bord(o, float(k)), e)
        s = x[1] if x else C.change(C.rang(B, c, float(k))[1], C.large, e)
        out.append((max(s, out[-1][0]) if out else s, (k + 1) * B.h, k < B.N and B.m[k]["type"] == "palier"))
    return out


def _ligne_tour(r, v, c, B, H, cible, e):
    C, mode = B.tours[c], v["retour"]
    nez, fin = nez_tour(r, C, B, c, e), C.cumul(e)[-1]
    if nez[-2][2]:
        nez.pop()
    haut, palier, arcs = H + MAIN_HAUT - MAIN_BAS, sur_palier(H), [C.arcs(t, e) for t in C.tours]
    ks = [k for k in er.paliers_tournants(B.m, [x[0] for x in nez] + [fin], arcs) if k < len(nez) - 1]
    faire = lambda niveau, helice: el.tendre(el.couloir(nez, fin, B.g, B.h, H, haut, palier, cible, niveau=niveau, helice=helice))
    if mode != er.NOYAU:
        tordu = [t for t in C.tours if er.vrille(t)]
        L, forme = er.choisir(faire, ks, mode, er.arcs_de(ks, [x[0] for x in nez], arcs), not tordu)
        if forme == er.PLAT or not (tordu or (mode == er.AUTO and not er.bonne(L))):
            C.forme = forme
            return LigneTour(C, B, c, e, [(L, 0.0)], [], forme, nez)
    C.forme, L, coupes, reste, k0 = er.NOYAU, [], [], nez, 0
    for a, b in arcs:                                                    # une ligne par volée, chacune sur ses propres nez
        I = [i for i, x in enumerate(nez) if a - 0.02 <= x[0] <= b + 0.02 and i >= k0]
        i, j = (I[0], I[-1]) if I else (max([0] + [q for q, x in enumerate(nez) if x[0] < a]),) * 2
        L.append((nez[k0:i + 1], nez[i][0]))
        coupes.append((a, b, j, (a + b) / 2.0))
        k0 = j
    L.append((nez[k0:], fin))
    out = []
    for i, (n, f) in enumerate(L):
        d = n[0][0] if i else 0.0
        n = [(s - d, z, p and not (i < len(L) - 1 and q == len(n) - 1)) for q, (s, z, p) in enumerate(n)]
        out.append((el.tendre(el.couloir(n, max(f - d, n[-1][0]), B.g, B.h, H, haut, palier, min(cible, haut))), d))
    return LigneTour(C, B, c, e, out, coupes, er.NOYAU, nez)


def _rampe_tour(F, v, c, zones):
    """La rampe côté jour quand elle tourne : d'un seul tenant autour du jour ; ou un mur par volée, et entre eux le nez arrondi qui ferme un
    jour trop étroit, ou le noyau où ils viennent mourir. (volumes, hauteur au départ)."""
    B, C, hc, ep_, deb = F.base, F.base.tours[c], 0.06, v["ep_rampe"], 0.03
    Z = ligne_rampe(F.r, v, c, B)[0]
    e0, i, l = C.creux, 0 if c == "gauche" else 1, 0.03
    tr, trc = _bandeau(B, c, e0, ep_), _bandeau(B, c, e0 if e0 or [t for t in C.tours if er.etroit(t)] else -deb, ep_ + deb)
    lu = {}

    def zc(g, d, w):
        u = (g, d)[i]
        if u not in lu:
            lu[u] = Z.au(u)
        return lu[u]
    dv, nv, f = (3, 5, lambda w: hc * (0.6 * (2 * w - 1) ** 2)) if v["chaperon"] == ARRONDI else (1, 2, lambda w: 0.0)
    haut, bas = lambda g, d, w: zc(g, d, w) - f(w), lambda g, d, w: zc(g, d, w) - hc
    pleins = [(x, t) for x, t in zip(C.bouts, C.tours) if C.forme == er.NOYAU or er.etroit(t)]
    U, out = [0.0] + [u for x, _t in pleins for u in x] + [float(B.N)], []
    for k in range(0, len(U), 2):
        a, b = U[k], U[k + 1]
        if b - a < 1e-6:
            continue
        out.append(corps("appui", _par_zones(B, c, zones, bas, tr, a, b, True)))
        p = Z.pente(0.0)
        T = [] if v["pilier"] or k else [_pied_bandeau(B, trc, lambda t, w: bas(0, 0, w) - p * l * (1 - t), lambda t, w: haut(0, 0, w) - p * l * (1 - t), l)]
        out.append(corps("chaperon", T + portion(B, (a, a), (b, b), haut, bas, trc, sol=False, fondre=True), dv, nv))
    for (a, b), t in pleins:
        noyau = C.forme == er.NOYAU
        z = max(zc(a, a, 0), zc(b, b, 0)) + (0.10 if noyau else 0.0)
        z0 = 0.0 if noyau or au_sol(v) else max(0.0, min(q(u, u, w) for j in range(13) for u in (_lerp(a, b, j / 12.0),) for x, y, q in zones
                                                         if x[i] - 1e-9 <= u <= y[i] + 1e-9 for w in (0.0, 0.5, 1.0)))
        P = pilier_tour(C, t, ep_)
        Q = pilier_tour(C, t, ep_ + deb, deb if noyau else 0.0)
        out.append({"role": "appui", "prisme": P, "z0": z0, "z1": z - hc})
        out.append({"role": "chaperon", "prisme": Q, "z0": z - hc, "z1": z})
    return out


def pilier_tour(C, t, R, recul=0.0):
    """Contour, dans le sens direct, du plein d'un retournement : un demi-disque entre deux volées, un disque dans un angle."""
    x = C.pieces[t["i"]]
    r = x[4] + R + 0.03                                       # les murs y entrent un peu
    if not t["demi"]:
        return [_plus(x[1], (math.cos(k * math.pi / 16), math.sin(k * math.pi / 16)), r) for k in range(32)]
    a, b = C.arcs(t, R)
    P = [C.point(a + (b - a) * k / 24.0, R) for k in range(25)]
    if recul:
        d = _vers(_entre(P[0], P[-1], 0.5), P[12])
        P = [_plus(P[0], d, -recul)] + P + [_plus(P[-1], d, -recul)]
    A = sum(P[k - 1][0] * P[k][1] - P[k][0] * P[k - 1][1] for k in range(len(P)))
    return P if A > 0 else P[::-1]


def rampe(F, v, c):
    """Rampe d'appui maçonnée (p. 266-269) : mur au-dessus des marches, chaperon qui déborde des deux côtés, pilier de départ.
    Son dessus est une ligne tendue (ligne_rampe), ou suit chaque nez, 10 cm plus haut sur les paliers (0,90 m et 1,00 m). Son dessous prolonge la sous-face de
    l'escalier, ou descend plus bas du débord demandé ; avec un mur d'échiffre, il va au sol."""
    B = F.base
    H, hc, ep_, deb, h = v["h_rampe"], 0.06, v["ep_rampe"], 0.03, B.h
    forme = v["chaperon"]
    Z = ligne_rampe(F.r, v, c, B)[0] if tendue(v) and forme != REDANS else None
    Z, H = (Z, 0.0) if Z else (Courbe(B, c, "nez", 0.10), H)
    u_ = lambda g, d: g if c == "gauche" else d
    tr, trc = _bandeau(B, c, 0.0, ep_), _bandeau(B, c, -deb, ep_ + deb)
    zones = [((0.0, 0.0), (B.N, B.N), AU_SOL)] if au_sol(v) else F.bas(c, v["debord"], v["forme_debord"])
    out, l = [], 0.03
    if B.tours.get(c):
        out = _rampe_tour(F, v, c, zones)
    elif forme == REDANS:
        T = []
        for k in range(B.N):
            z = (k + 1) * h + H + (0.10 if B.m[k]["type"] == "palier" else 0.0)
            T += _par_zones(B, c, zones, lambda g, d, w, z=z: z - hc, tr, k, k + 1)
            out.append(corps("chaperon", portion(B, (k, k), (k + 1, k + 1), lambda g, d, w, z=z: z, lambda g, d, w, z=z: z - hc, trc, sol=False)))
        out.append(corps("appui", T))
    else:
        zc = lambda g, d, w: Z.z(B.s(c, u_(g, d))) + H
        out.append(corps("appui", _par_zones(B, c, zones, lambda g, d, w: zc(g, d, w) - hc, tr)))
        dv, nv, f = (3, 5, lambda w: hc * (0.6 * (2 * w - 1) ** 2)) if forme == ARRONDI else (1, 2, lambda w: 0.0)
        haut, bas = lambda g, d, w: zc(g, d, w) - f(w), lambda g, d, w: zc(g, d, w) - hc
        p = Z.pente(0.0)
        T = [] if v["pilier"] else [_pied_bandeau(B, trc, lambda t, w: bas(0, 0, w) - p * l * (1 - t), lambda t, w: haut(0, 0, w) - p * l * (1 - t), l)]
        out.append(corps("chaperon", T + portion(B, (0, 0), (B.N, B.N), haut, bas, trc, sol=False, fondre=True), dv, nv))
    if v["pilier"]:
        s, z = max(0.24, ep_ + 0.08), (Z.z(0.0) if H == 0.0 else h + H) + 0.10
        a, b = tr(*(B.rang(0, 0) + (0, 0)))
        n, d = _montee(B, 0), _vers(a, b)
        m = _plus(ep._mil(a, b), n, -s / 2.0)
        carre = lambda q: [_plus(_plus(m, d, x * q), n, y * q) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        out.append({"role": "appui", "prisme": carre(s / 2.0), "z0": 0.0, "z1": z})
        out.append({"role": "chaperon", "prisme": carre(s / 2.0 + deb), "z0": z, "z1": z + hc})
        out.append(_pointe("chaperon", carre(s / 2.0 + deb), z + hc, m, z + hc + s / 3.0))
    return out


def _pointe(role, C, z, m, zm):
    """Pyramide : la pointe de diamant d'un pilier. C tourne dans le sens direct."""
    p, S = [(q[0], q[1], z) for q in C], (m[0], m[1], zm)
    F = [([[p[0], p[1]], [p[3], p[2]]], 1, 1)]
    for i in range(4):
        F.append(([[p[i], S], [p[(i + 1) % 4], S]], 1, 1))
    return {"role": role, "faces": F}


# -- Perrons (p. 244-245, 353-354) -----------------------------------------------------------------------
PERRON = "perron"
UNE, DEUX_MONTEES, RETOUR, TROIS, PANS, COURBE = "une", "deux", "retour", "trois", "pans", "courbe"
MONTEES = [
    (UNE, "Une montée (de face ou de côté)"),
    (DEUX_MONTEES, "Deux montées opposées, le long de la façade"),
    (RETOUR, "Retour d'équerre : deux montées, dans un angle"),
    (TROIS, "Trois montées, en avant de la façade"),
    (PANS, "À pans : demi-hexagone"),
    (COURBE, "Courbe : demi-cercle"),
]


def _polygone(L):
    """Polygone convexe, intersection des demi-plans x nx + y ny <= c ; chaque côté garde le rang de son demi-plan."""
    Q = [((-99.0, -99.0), None), ((99.0, -99.0), None), ((99.0, 99.0), None), ((-99.0, 99.0), None)]
    for i, (nx, ny, c) in enumerate(L):
        R = []
        for (p, cote), (q, _c) in zip(Q, Q[1:] + Q[:1]):
            a, b = p[0] * nx + p[1] * ny - c, q[0] * nx + q[1] * ny - c
            x = _entre(p, q, a / (a - b)) if (a > 0) != (b > 0) else None
            if a <= 0:
                R.append((p, cote))
                if b > 0:
                    R.append((x, i))
            elif b <= 0:
                R.append((x, cote))
        Q = R
    return Q


def _plans_perron(v, n, d):
    """(demi-plans du contour du perron à la distance d du palier, rangs des côtés où l'on monte)."""
    W, P, g = v["largeur"], ep.long_palier(v), v["giron"]
    x0 = (n - 1) * g
    t = v.get("montees", UNE)
    if t == PANS:
        a, m = W / 2.0 * math.cos(math.pi / 6), -W / 2.0
        X = x0 + a
        L = [(1.0, 0.0, X)]
        for k in (-1, 0, 1):
            nx, ny = -math.cos(k * math.pi / 3), math.sin(k * math.pi / 3)
            L.append((nx, ny, nx * X + ny * m + a + d))
        return L, (1, 2, 3)
    cotes = {UNE: (0,), DEUX_MONTEES: (0, 1), RETOUR: (0, 3), TROIS: (0, 2, 3)}[t]
    L = [(-1.0, 0.0, -x0), (1.0, 0.0, x0 + P), (0.0, 1.0, 0.0), (0.0, -1.0, W)]
    return [(a, b, c + (d if i in cotes else 0.0)) for i, (a, b, c) in enumerate(L)], cotes


def perron(r, v):
    """Marches en pierre qui se recouvrent, sur un massif ; la dernière est le palier. Un bloc par marche et par côté."""
    n, h, g, rec = r["n"], r["h"], r["giron"], v["recouvrement"]
    out = []
    if v.get("montees") == COURBE:
        W, X = v["largeur"], (n - 1) * g + v["largeur"] / 2.0
        c, R0 = (X, -W / 2.0), W / 2.0
        pt = lambda R, a: (c[0] - R * math.cos(a), c[1] + R * math.sin(a))
        z = lambda q: (lambda t, w: q)

        def disque(role, R, z0, z1):
            return corps(role, [Troncon(lambda t: (pt(R, t * math.pi / 2), pt(R, -t * math.pi / 2)), z(z1), z(z0), 9)])
        for k in range(1, n):
            Re, Ri = R0 + (n - k) * g, R0 + (n - k - 1) * g - rec
            out.append(corps("marches", [Troncon(lambda t, a=s0, Re=Re, Ri=Ri: (pt(Re, a + t * math.pi / 2), pt(Ri, a + t * math.pi / 2)), z(k * h), z((k - 1) * h), 9)
                                         for s0 in (-math.pi / 2, 0.0)]))
            out.append(disque("remplissage", Ri, (k - 1) * h, k * h))
        out.append(disque("marches", R0, (n - 1) * h, n * h))
        return out
    contour = lambda d: _polygone(_plans_perron(v, n, d)[0])
    cotes = _plans_perron(v, n, 0.0)[1]
    for k in range(1, n):
        E, I = contour((n - k) * g), contour((n - k - 1) * g - rec)
        for i in cotes:
            a, b = [[(Q[j][0], Q[(j + 1) % len(Q)][0]) for j in range(len(Q)) if Q[j][1] == i][0] for Q in (E, I)]
            out.append({"role": "marches", "prisme": [a[0], a[1], b[1], b[0]], "z0": (k - 1) * h, "z1": k * h})
        out.append({"role": "remplissage", "prisme": [p for p, _i in I], "z0": (k - 1) * h, "z1": k * h})
    out.append({"role": "marches", "prisme": [p for p, _i in contour(0.0)], "z0": (n - 1) * h, "z1": n * h})
    return out


# -- Choix, impossibilités, encombrement ---------------------------------------------------------------
def chevauche(r):
    """Vrai si l'escalier passe au-dessus de lui-même en plan."""
    P = [ep.contour(m) for m in r["marches"]]
    for i, m in enumerate(r["marches"]):
        a, b = ep._a_mi(m["gauche"], 0.5), ep._a_mi(m["droite"], 0.5)
        for w in (0.2, 0.5, 0.8):
            p = _entre(a, b, w)
            if any(abs(j - i) > 1 and ep._dans(q, p[0], p[1]) for j, q in enumerate(P)):
                return True
    return False


def raison(s, r):
    """Ce qui empêche la construction s sur ce plan, ou une chaîne vide."""
    if s == CATALANE and any(m["type"] == "balancee" for m in r["marches"]):
        return "des volées droites et des paliers seulement (p. 271) : ici des marches tournent"
    if s == MASSIF and chevauche(r):
        return "le massif descend jusqu'au sol, or cet escalier passe au-dessus de lui-même"
    return ""


REPLI = {CATALANE: SARRASINE, MASSIF: PIERRE}


def retenue(v, r):
    """Construction réellement dessinée : celle qu'on a choisie, ou la plus proche si ce plan ne la permet pas."""
    s = v.get("structure", BETON)
    return REPLI[s] if raison(s, r) else s


def ep_enduit(v):
    """Épaisseur de l'enduit au plâtre sous une voûte en brique ; 0 si la brique est apparente, ou sans voûte."""
    if v.get("structure") not in VOUTES or v.get("enduit", PLATRE) != PLATRE:
        return 0.0
    return v.get("ep_enduit", DEFAUTS["ep_enduit"])


def _epaisseur(v):
    """Épaisseur, perpendiculaire à la pente, entre l'angle rentrant et la sous-face."""
    s = v.get("structure", BETON)
    if s in (BETON, CREMAILLERE):
        return v.get("ep_paillasse", 0.18)
    if s == PIERRE:
        return v.get("ep_talon", 0.10)
    return v.get("ep_voute", 0.10) + ep_enduit(v) + v.get("ep_marche", 0.04) + MORTIER


def dessous(v, h, g):
    """Du dessus d'une marche au point le plus bas de ce qui la porte ; et la même chose pour un palier."""
    s, pente = v.get("structure", BETON), math.sqrt(1.0 + (h / max(g, 0.05)) ** 2)
    e = _epaisseur(v)
    if s in (PIERRE, MASSIF):
        f = v.get("sous_face", DELARDEE) if s == PIERRE else RESSAUTS
        if f == DALLES:
            return (h + v.get("ep_dalle", 0.10),) * 2  # l'arrière du bloc passe sous le nez de la marche suivante
        return (2 * h, 2 * h) if f == RESSAUTS else (h + e * pente, h + e * pente)
    if s == ALGERIENNE:
        x = max(h + e * pente, 2 * h + 0.03 + ep_enduit(v) * pente) + v.get("fleche_angle", 0.25)
        return x, x
    if s == BERCEAU:
        x = h + e * pente + v.get("fleche_berceau", 0.5) * v.get("largeur", 1.0) / 2.0 + (RAIDE - 1.0) * ep_enduit(v) * pente
        return x, x
    return h + e * pente, e if s == BETON else h + e * pente


def emprise(v):
    """Largeur prise sur le passage par la rampe et les limons maçonnés (la construction « limons » n'en a pas)."""
    if v.get("forme") == PERRON:
        return 0.0
    if v.get("structure") == LIMONS:
        return 0.0
    n = {AUCUN: 0, JOUR: 1, DEUX: 2}
    a, b = n[v.get("rampe", AUCUN)], n[v.get("limon", AUCUN)]
    return a * v.get("ep_rampe", 0.15) + max(0, b - a) * v.get("l_limon", 0.12)


def sans_contremarche(v, s):
    """Vrai si l'on voit le jour entre les marches : marches rapportées sans contremarche, ou dalles en porte-à-faux."""
    return (s in RAPPORTEES and not v.get("contremarches", 1)) or (s == PIERRE and v.get("sous_face") == DALLES)


def a_rampe(v, s):
    """Vrai si une rampe maçonnée est dessinée : elle tient lieu de garde-corps."""
    return v.get("rampe", AUCUN) != AUCUN and s != LIMONS and v.get("forme") != PERRON


def _appuis(r, v, s):
    """(limons, rampes) : côtés où il y en a."""
    jour = cote_jour(r, v)
    tous = {AUCUN: (), JOUR: (jour,), DEUX: (jour, autre(jour))}
    if s == LIMONS:
        return [], []
    rampes = tous[v["rampe"]]
    return [c for c in tous[v["limon"]] if c not in rampes], list(rampes)


def au_sol(v):
    """Vrai si la rampe descend jusqu'au sol : mur d'échiffre, ou massif plein."""
    return bool(v.get("echiffre")) or v.get("structure") == MASSIF


def lissee(v, r):
    """Vrai si la paillasse en béton est dessinée d'un tenant, sous-face adoucie entre volées et paliers : dès qu'une marche tourne, et
    dès qu'une rampe ou un limon la prolonge. Sinon ce sont des volées et des dalles à arêtes vives (escalier._beton)."""
    if v.get("structure", BETON) != BETON:
        return False
    if any(m["type"] == "balancee" for m in r["marches"]):
        return True
    return v.get("limon", AUCUN) != AUCUN or (v.get("rampe", AUCUN) != AUCUN and not au_sol(v))


def _sous_face(r, v):
    """SousFace d'un escalier bordé d'une rampe ou d'un limon, sinon None. v : complété, avec la construction retenue."""
    s = v["structure"]
    limons, rampes = _appuis(r, v, s)
    return SousFace(r, v, s, cote_jour(r, v), limons, rampes, _retrait(r, v, s, limons + rampes)) if limons or rampes else None


def _retrait(r, v, s, pris):
    """Retrait de ce qui porte les marches, des côtés que rien ne borde (négatif : pris dans le mur)."""
    jour, t, out = cote_jour(r, v), ep_enduit(v), {}
    for c in ("gauche", "droite"):
        if c in pris:
            continue
        if s in (PIERRE, MASSIF) and v["encastrement"] > 0 and (c != jour or (v["sous_face"] != DALLES and v["deux_murs"])):
            out[c] = -v["encastrement"]
        elif s in VOUTES and (t or c == jour):
            out[c] = (v["retrait_voute"] if c == jour else 0.0) + t       # le débord des marches se mesure à la face finie
    return out


def marches_reduites(r, v):
    """Marches coupées là où un limon ou une rampe les reçoit (pour les volées béton droites)."""
    v = dict(DEFAUTS, **v)
    v["structure"] = retenue(v, r)
    F = _sous_face(r, v)
    if F is None:
        return r["marches"]
    B = F.reduite(PRISE_LIMON)
    return [_reduite(B, k) for k in range(B.N)]


VU, CACHE, LIGNE = "vu", "cache", "ligne"


def volumes(r, v, part=None):
    """Tous les volumes de l'escalier, sauf les volées béton droites et les limons droits, que escalier.py sait déjà faire.
    part : VU, seulement ce qui se voit (l'aperçu se passe de la brique quand l'enduit la couvre toute) ; CACHE, seulement le reste."""
    v = dict(DEFAUTS, **v)
    if r.get("perron"):
        return perron(r, v) if part != CACHE else []
    s = retenue(v, r)
    v["structure"] = s
    t = ep_enduit(v)
    if part == CACHE and not t:
        return []
    jour = cote_jour(r, v)
    limons, rampes = _appuis(r, v, s)
    F, out, M = _sous_face(r, v), [], None
    pris = F.pris if F else ()
    B = F.bande if F else Bande(r, _retrait(r, v, s, ()), COLLET_VOUTE if s in VOUTES else COLLET_PLEIN, True)
    D = F.D if F else Dessous(B)                           # une seule sous-face : la rampe lit celle-ci
    if s in RAPPORTEES and F:
        M = F.reduite(PRISE_LIMON)
    if s in VOUTES:
        nues = t and not v["contremarches"]
        if nues:                                           # sans contremarche, l'enduit couvre aussi la face des marches
            v["contremarches"], v["ep_contremarche"] = 1, t
        if part != CACHE:
            out += marches_rapportees(r, v, v["contremarches"], M, nues)
        out += voute(B, D, v, s, jour, part, pris)
    elif s == CREMAILLERE:
        out += marches_rapportees(r, v, v["contremarches"], M) + cremailleres(B, D, v)
    elif s in (PIERRE, MASSIF):
        out += marches_pierre(B, D, v, RESSAUTS if s == MASSIF else v["sous_face"], v["nez"])
        if s == MASSIF:
            out += massif(B, v)
    elif lissee(v, r):
        out += paillasse(B, D, v)
    if part != CACHE:
        for c in limons:
            out += limon(F, v, c)
        for c in rampes:
            out += rampe(F, v, c)
    return out
