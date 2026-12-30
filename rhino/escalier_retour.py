# -*- coding: utf-8 -*-
"""Escalier : le retournement côté jour, en plan et en hauteur (Python pur, testable sans Rhino).

    K = Contour(P, sens, large)     le côté jour P, ses angles remplacés par des arcs, et tout ce qui lui est parallèle
    L = choisir(faire, ks, mode)    la ligne d'un garde-corps ou d'une main courante aux tournants : à plat, en hélice, ou noyau

Au retournement, le côté jour ne mesure presque rien alors que la rampe doit passer de la hauteur d'une volée à celle de l'autre. Deux règles :

- en plan, la rampe, son chaperon et la main courante sont parallèles à un même tracé fait de droites et d'arcs. Un jour étroit donne un
  demi-cercle, un jour large deux quarts de cercle. Les coupes en travers sont d'équerre à ce tracé : le dessus y est horizontal ;
- en hauteur, une forme franche. À plat : la ligne traverse le palier de niveau. En hélice : elle y monte régulièrement. Noyau : chaque
  rampe s'arrête contre un pilier, à sa hauteur.
"""
from __future__ import division, print_function, absolute_import
import math
import escalier_plan as ep

ANCIEN, AUTO, PLAT, HELICE, NOYAU = "ancien", "auto", "plat", "helice", "noyau"
CHOIX = [(AUTO, "Automatique"), (PLAT, "À plat"), (HELICE, "En hélice"), (NOYAU, "Noyau"),
         (ANCIEN, "Comme avant la 0.5.3 (escalier déjà posé)")]
NOM = {PLAT: "à plat", HELICE: "en hélice", NOYAU: "noyau"}
VIF = math.radians(35)      # un angle plus ouvert est une facette d'une courbe
DEMI = 0.40                 # jour jusqu'où le retournement est un demi-cercle ; au-delà, deux quarts de cercle
MORSURE = 0.10            # ce qu'un demi-cercle prend sur les volées et qu'un petit décalage de la seconde rachète
RAYON = 0.15                # rayon côté jour d'un quart de cercle
JOUR_HELICE = 0.20        # en dessous, une rampe qui monte dans le demi-cercle se vrille : rayon intérieur trop petit
JOUR_MINI = 0.10            # en dessous, les deux chaperons se toucheraient presque : un seul mur, plein
RACCORDS = (0.15, 0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.015, 0.0)     # ce que la partie de niveau prend sur les volées, pour arrondir l'angle ; 0,75 fois la première couvre MORSURE + 1 cm
EPS = 1e-9


def _vers(p, q):
    d = ep._dist(p, q) or 1.0
    return ((q[0] - p[0]) / d, (q[1] - p[1]) / d)


def cotes(marches, c):
    """Le côté c d'un bout à l'autre, sans point en double ni point aligné."""
    P = []
    for mc in marches:
        for p in mc[c]:
            if not P or ep._dist(P[-1], p) > 1e-4:
                P.append((p[0], p[1]))
    out = P[:1]
    for i in range(1, len(P)):
        if i < len(P) - 1:
            a, b = _vers(out[-1], P[i]), _vers(P[i], P[i + 1])
            if a[0] * b[0] + a[1] * b[1] > 1 - 1e-7:
                continue
        out.append(P[i])
    return out


class Contour(object):
    """Droites et arcs parallèles au côté jour ; un angle vers les marches reste vif, coupé à l'onglet. sens : 1 quand les marches sont à droite du tracé (côté gauche), -1 à gauche.
    large : épaisseur de la rampe ; les abscisses de base sont mesurées sur sa face côté marches. net : pas d'arrondi côté jour ; rmax :
    plus grand rayon côté jour (un garde-corps posé sur les marches ne doit pas couper leur angle).
    tours : [dict(i, j (pièces du premier au dernier arc), demi, jour)]."""

    def __init__(self, P, sens, large, net=False, rmax=DEMI / 2.0):
        self.sens, self.large, self.P = sens, large, P
        D = [_vers(a, b) for a, b in zip(P, P[1:])]
        long = [ep._dist(a, b) for a, b in zip(P, P[1:])]
        coins = {}
        for i in range(1, len(P) - 1):
            a, b = D[i - 1], D[i]
            x = math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1])
            if abs(x) > math.pi - 1e-3:
                x = math.pi * sens
            if x * sens > VIF:                                           # il tourne vers le jour
                coins[i] = x
        R, demi = {}, {}
        for i in sorted(coins):
            if abs(coins[i]) > math.pi - 0.3:                            # deux volées dos à dos, sans jour
                R[i], demi[i] = 0.0, (i, i)
            elif i + 1 in coins and long[i] <= 2 * rmax + 1e-6 and abs(coins[i] + coins[i + 1]) > math.radians(150):
                r = long[i] / 2.0 / math.tan(abs(coins[i]) / 2.0)
                if abs(coins[i] - coins[i + 1]) < 1e-3 and min(long[i - 1], long[i + 1]) > long[i] / 2.0:
                    R[i] = R[i + 1] = r
                    demi[i] = demi[i + 1] = (i, i + 1)
        for i in coins:
            if i not in R:
                R[i] = 0.0 if net else min(RAYON, rmax, 0.45 * min(long[i - 1], long[i]) / math.tan(abs(coins[i]) / 2.0))
        self.pieces, self.tours, p, pris = [], [], P[0], {}
        for i in range(1, len(P)):
            if i == len(P) - 1:
                self._droite(p, P[i], D[i - 1])
                continue
            if i not in coins:                                           # il tourne vers les marches, ou à peine : à l'onglet
                a, b = D[i - 1], D[i]
                k = -math.tan(math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]) / 2.0) * sens
                l = min(0.5 * ep._dist(p, P[i]), 0.45 * long[i], 1.3 * (large + 0.15) * abs(k) + 0.02)
                q = (P[i][0] - a[0] * l, P[i][1] - a[1] * l)
                if ep._dist(p, q) > 1e-6:
                    self._droite(p, q, a)
                for o, d, x in ((q, a, 1), (P[i], b, -1)):               # la coupe pivote d'équerre à la bissectrice, puis revient
                    self.pieces.append(("onglet", o, d, (d[1] * sens, -d[0] * sens), l, k, x))
                p = (P[i][0] + b[0] * l, P[i][1] + b[1] * l)
                continue
            t = R[i] * math.tan(min(abs(coins[i]), math.pi - 0.3) / 2.0)
            q = (P[i][0] - D[i - 1][0] * t, P[i][1] - D[i - 1][1] * t)
            if ep._dist(p, q) > 1e-6:
                self._droite(p, q, D[i - 1])
            n = (D[i - 1][1] * sens, -D[i - 1][0] * sens)                # vers les marches
            C = (q[0] - n[0] * R[i], q[1] - n[1] * R[i])
            self.pieces.append(("arc", C, math.atan2(n[1], n[0]), coins[i], R[i]))
            k = len(self.pieces) - 1
            if demi.get(i, (i, i))[0] < i:
                self.tours[-1]["j"] = k
            else:
                self.tours.append(dict(i=k, j=k, demi=i in demi, jour=2 * R[i], coin=P[i]))
            p = (P[i][0] + D[i][0] * t, P[i][1] + D[i][1] * t)
        self._cum = {}
        self._u = {}

    def _droite(self, p, q, d):
        self.pieces.append(("droite", p, d, (d[1] * self.sens, -d[0] * self.sens), ep._dist(p, q)))

    def cumul(self, e):
        """Abscisse du début de chaque pièce, et du bout, à la distance e du côté jour."""
        if e not in self._cum:
            S = [0.0]
            for x in self.pieces:
                S.append(S[-1] + (x[4] if x[0] == "droite" else max(1e-6, x[4] - x[5] * e) if x[0] == "onglet" else max(0.0, x[4] + e) * abs(x[3])))
            self._cum[e] = S
        return self._cum[e]

    def _piece(self, s, e):
        S = self.cumul(e)
        i = 0
        while i < len(self.pieces) - 1 and s > S[i + 1]:
            i += 1
        return i, s - S[i], S[i + 1] - S[i]

    def point(self, s, e, base=None):
        """Point à la distance e du côté jour, sur la coupe d'abscisse s (mesurée à la distance base, e par défaut)."""
        i, x, l = self._piece(s, e if base is None else base)
        t = self.pieces[i]
        if t[0] == "droite":
            return (t[1][0] + t[2][0] * x + t[3][0] * e, t[1][1] + t[2][1] * x + t[3][1] * e)
        if t[0] == "onglet":
            y = max(1e-6, t[4] - t[5] * e) * x / (l or 1.0) + (t[4] - max(1e-6, t[4] - t[5] * e) if t[6] < 0 else 0.0)
            return (t[1][0] + t[2][0] * y + t[3][0] * e, t[1][1] + t[2][1] * y + t[3][1] * e)
        a = t[2] + t[3] * x / (l or 1.0)
        return (t[1][0] + math.cos(a) * (t[4] + e), t[1][1] + math.sin(a) * (t[4] + e))

    def change(self, s, e, f):
        """L'abscisse, à la distance f, de la coupe d'abscisse s à la distance e. Hors du tracé, la même longueur en plus."""
        i, x, l = self._piece(s, e)
        S = self.cumul(f)
        if self.pieces[i][0] == "droite" or not 0.0 <= x <= l:
            return S[i] + x
        return S[i] + (S[i + 1] - S[i]) * x / (l or 1.0)

    def croise(self, a, b, e=None):
        """(distance depuis a, abscisse) du point où la ligne qui va de a vers b traverse le tracé à la distance e."""
        e = self.large if e is None else e
        S, d, mieux, n = self.cumul(e), _vers(a, b), None, len(self.pieces)
        for i, t in enumerate(self.pieces):
            if t[0] != "arc":
                k = d[0] * t[3][0] + d[1] * t[3][1]
                if k < 1e-6:
                    continue
                x = (e - (a[0] - t[1][0]) * t[3][0] - (a[1] - t[1][1]) * t[3][1]) / k
                s = (a[0] + d[0] * x - t[1][0]) * t[2][0] + (a[1] + d[1] * x - t[1][1]) * t[2][1]
                l = t[4] if t[0] == "droite" else max(1e-6, t[4] - t[5] * e)
                s -= t[4] - l if t[0] == "onglet" and t[6] < 0 else 0.0
                if (s < -1e-7 and i) or (s > l + 1e-7 and i < n - 1):
                    continue
                s = s if i in (0, n - 1) else min(max(s, 0.0), l)
            else:
                r = t[4] + e
                w = (a[0] - t[1][0], a[1] - t[1][1])
                k, q = w[0] * d[0] + w[1] * d[1], w[0] * w[0] + w[1] * w[1] - r * r
                if k * k - q < 0:
                    continue
                x = -k + math.sqrt(k * k - q)
                y = math.atan2(w[1] + d[1] * x, w[0] + d[0] * x) - t[2]
                y = math.atan2(math.sin(y), math.cos(y)) * (1 if t[3] > 0 else -1)
                y = y + 2 * math.pi if y < -math.pi / 2.0 else y
                if not -1e-7 <= y <= abs(t[3]) + 1e-7:
                    continue
                s = min(max(y, 0.0), abs(t[3])) * r
            if x > -1e-6 and (mieux is None or x < mieux[0]):
                mieux = (x, S[i] + s)
        return mieux

    # -- sur une bande : u est le rang d'une marche (escalier_construction.Bande) ------------------------------
    def rang(self, B, c, u):
        """(distance, le long du nez, du bord du jour à la face de la rampe ; abscisse de cette face), au rang u."""
        x = self._u.get(u)
        if x is None:
            a, b = B.bord(c, u), B.bord("droite" if c == "gauche" else "gauche", u)
            x = self.croise(a, b)
            if x is None:                                                # ne devrait pas arriver : d'équerre
                x = (self.large, self.cumul(self.large)[-1] * u / B.N)
            self._u[u] = x
        return x

    def rang_de(self, B, c, s, a=0.0, b=None):
        """Le rang dont la ligne passe par l'abscisse s."""
        b = float(B.N) if b is None else b
        for _i in range(44):
            m = (a + b) / 2.0
            if self.rang(B, c, m)[1] < s:
                a = m
            else:
                b = m
        return (a + b) / 2.0

    def rang_du_point(self, B, c, p, u):
        """Le rang, près de u, dont la ligne passe par le point p."""
        o = "droite" if c == "gauche" else "gauche"

        def f(x):
            a, b = B.bord(c, x), B.bord(o, x)
            return ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) * self.sens
        x = f(u)
        if abs(x) < 1e-9:
            return u
        q, pas = u, 0.02
        while pas < 2.5:                                                 # un point en avant de la ligne est à gauche d'elle, vue du jour
            y = min(max(u + (pas if x > 0 else -pas), 0.0), float(B.N))
            if (f(y) > 0) != (x > 0):
                break
            if y in (0.0, float(B.N)):
                return y
            q, pas = y, pas * 1.6
        else:
            return u
        for _i in range(34):
            m = (q + y) / 2.0
            if (f(m) > 0) == (x > 0):
                q = m
            else:
                y = m
        return (q + y) / 2.0

    def arcs(self, t, e):
        """Abscisses, à la distance e, du début et de la fin du tour t."""
        S = self.cumul(e)
        return S[t["i"]], S[t["j"] + 1]

    def polyligne(self, e, avant=0.0, apres=0.0, pas=8):
        """[(point, abscisse)] : le tracé à la distance e, prolongé aux deux bouts, les arcs en segments (pas par quart de cercle)."""
        S, X = self.cumul(e), [-avant]
        for i, t in enumerate(self.pieces):
            n = 1 if t[0] != "arc" else max(2, int(round(pas * abs(t[3]) / (math.pi / 2.0))))
            X += [S[i] + (S[i + 1] - S[i]) * (k + 1.0) / n for k in range(n)]
        X[-1] += apres
        out = []
        for x in X:
            p = self.point(x, e)
            if not out or ep._dist(p, out[-1][0]) > 1e-5:
                out.append((p, x))
        return out


def etroit(t):
    """Vrai si les deux volées se partagent un seul mur."""
    return t["demi"] and t["jour"] < JOUR_MINI - 1e-6


def paliers_tournants(marches, nez, tours):
    """Rangs des paliers où le côté jour tourne. nez : abscisses, sur le tracé ; tours : [(début, fin)] sur le même tracé."""
    out = []
    for k, mc in enumerate(marches[:-1]):
        if mc["type"] == "palier" and [1 for a, b in tours if a < nez[k + 1] + 1e-6 and b > nez[k] - 1e-6]:
            out.append(k)
    return out


def bonne(L):
    return not L.secours and not L.depasse


def arcs_de(ks, nez, arcs):
    """[(palier, première marche suivante, début, fin de ce qui tourne)], en abscisses, pour les paliers ks."""
    out = []
    for k in ks:
        I = [x for x in arcs if x[0] < nez[k + 1] + 1e-6 and x[1] > nez[k] - 1e-6]
        out.append((nez[k], nez[k + 1], I[0][0], I[-1][1]))
    return out


def vrille(t):
    """Vrai si une rampe ne peut pas monter dans ce tour sans se tordre."""
    return t["jour"] < (JOUR_HELICE if t["demi"] else 2 * 0.07) - 1e-6


def choisir(faire, ks, mode, tours=(), helice=True):
    """faire(niveau, helice) -> escalier_ligne.Ligne ; ks : paliers où le côté jour tourne ; tours : arcs_de() ; helice : faux si la rampe
    s'y tordrait. (ligne, forme). Automatique : à plat si tout ce qui tourne est de niveau, sinon en hélice, sinon à plat sur le palier."""
    plat = None
    if ks and mode in (AUTO, PLAT):
        for r in (None,) + RACCORDS:                                     # tout l'arc, sinon ce qu'il peut prendre sur les volées
            if r is None:
                Z = [(a - 0.02, b + 0.02, a, b) for _x, _y, a, b in tours]
            else:
                Z = [(max(a, x - r), min(b, y + r), max(a, x - 0.75 * r), min(b, y + 0.75 * r)) for x, y, a, b in tours]
            L = faire(Z, ())
            if bonne(L):
                plat = (L, PLAT)
                entier = all(z[2] <= t[2] + 1e-6 and z[3] >= t[3] - 1e-6 for z, t in zip(Z, tours))
                if mode == PLAT or entier:
                    return plat
                break
    L = faire((), ks)
    return (L, HELICE) if not plat or helice and bonne(L) else plat


def decalage(v, h, g, jour=None):
    """De combien la seconde volée part après la première, le long du jour. Le réglage, ou le moins qui permette de tourner à plat.
    jour : largeur du jour d'un demi-tour ; None dans un quart. L'arc commence un peu avant la dernière marche : il doit être de niveau aussi."""
    if v.get("retour", ANCIEN) == ANCIEN:
        return 0.0
    d, rampe, main = max(0.0, v.get("decalage", 0.0)), v.get("rampe") in ("jour", "deux"), v.get("mc_jour") or "aucune"
    if v.get("ligne_gc") != "tendue" or v["retour"] not in ((AUTO, PLAT) if rampe else (PLAT,)) or not rampe and main == "aucune":
        return min(d, g)
    H = v.get("h_mc", 0.90)
    fourchette = max(0.0, 1.0 - H) if not rampe and main == "garde_corps" else 0.20      # escalier_mains._bornes
    posee = 0.05 if main == "garde_corps" else 0.07                       # escalier_mains._axe
    rmax = DEMI / 2.0 if rampe else 1.5 * posee
    r = min(RAYON, rmax) if jour is None or jour > 2 * rmax else jour / 2.0
    e = r + (v.get("ep_rampe", 0.15) + (0.10 if main != "aucune" else 0.0) if rampe else posee)
    m = 0.0 if rampe and jour is not None and jour < JOUR_MINI - 1e-6 else e * math.asin(r / e)
    if v["retour"] == AUTO and m > MORSURE + 0.01:                       # jour large : en hélice, sans rien décaler
        return min(d, g)
    return max(min(d, g), min(1.5 * g, g * (1.0 - (fourchette - 0.005) / h) + 2 * m + 0.03), 0.0)
