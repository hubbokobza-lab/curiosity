# -*- coding: utf-8 -*-
"""Rideau de tissu : le calcul, sans Rhino. Rien à voir avec le mur-rideau (mur_rideau*.py).

L'entrée est une surface verticale, lue par gdl_rideau_tissu : sa ligne en plan, et ses contours dépliés en (s, z), s le long de la ligne
et z la hauteur. C'est le rideau en place, vu de face. Le tissu est plus large : « ampleur » fois.

Principe. À chaque hauteur, la coupe horizontale du rideau est une ligne qui garde la longueur du tissu : on ne dessine pas une
sinusoïde, on donne l'angle du tissu tout au long de sa largeur (theta), et la ligne s'en déduit. Un pli dont l'angle varie comme un
sinus est, de près, la forme que prend une bande souple qu'on resserre ; passé un certain resserrement, ses flancs se rejoignent
presque. La tête du rideau (pinces, œillets…) est une coupe, le milieu et le bas en sont deux autres, plus libres ; entre elles, on
mélange les angles et on remet chaque pli à sa largeur. La longueur du tissu est donc la même à toutes les hauteurs.

Le bord découpé de la surface coupe chaque fil vertical du tissu là où il le croise, vu de face, rideau fermé. Ouvert, le rideau garde
cette coupe. Mètres. Python 2.7 et 3, sans bibliothèque. Mode d'emploi : docs/generateur-rideau.md"""
from __future__ import division, print_function, absolute_import
import math
import random
import rideau_chute
import rideau_embrasse as EM
import natif
from bisect import bisect_right

PI = math.pi

TETES = [("pince", "Plis pincés"), ("plat", "Plis plats"), ("tuyau", "Tuyaux d'orgue"), ("oeillets", "Œillets"),
         ("passe", "Passe-tringle"), ("vague", "Vague")]
TISSUS = [("voilage", "Voilage"), ("lin", "Lin"), ("coton", "Coton"), ("velours", "Velours"), ("occultant", "Occultant")]
TRINGLES = [("ronde", "Tringle ronde"), ("rail", "Rail plat"), ("encastre", "Rail encastré au plafond"), ("aucune", "Aucune")]
VANTAUX = [(2, "Deux, qui s'ouvrent au milieu"), (1, "Un seul")]
COTES = [("gauche", "À gauche"), ("droite", "À droite")]
FINESSES = [("leger", "Léger"), ("normal", "Normal"), ("fin", "Fin")]
CHUTES = [("simulee", "Posé au sol (simulé)"), ("calculee", "Simplement couché (immédiat)")]
ATTACHES = [("", "Aucune"), ("oui", "Avec embrasse"), ("nouveau", "Avec embrasse, rectangle à redésigner")]
RAILS = [("coulisse", "Coulisse"), ("fixe", "Fixe")]
SUR_TRINGLE = ("oeillets", "passe")        # têtes traversées par la tringle : pas de rail possible

# profondeur des plis, irrégularité, froissement fin, largeur d'un pli serré (rideau tiré), hauteur de l'ourlet
REGLES_TISSU = {
    "voilage": (0.075, 0.50, 0.30, 0.022, 0.05),
    "lin": (0.095, 0.62, 0.42, 0.030, 0.08),
    "coton": (0.095, 0.42, 0.22, 0.030, 0.08),
    "velours": (0.130, 0.34, 0.08, 0.048, 0.10),
    "occultant": (0.115, 0.22, 0.05, 0.042, 0.08),
}
# bas de la tête, hauteur sur laquelle les plis se libèrent, liberté des plis plus bas
REGLES_TETE = {"pince": (0.09, 0.55, 1.0), "plat": (0.07, 0.60, 0.9), "tuyau": (0.08, 0.70, 0.7), "oeillets": (0.09, 0.90, 0.55),
               "passe": (0.05, 0.65, 1.15), "vague": (0.05, 1.20, 0.25)}

DEFAUT = {"tete": "pince", "tissu": "lin", "ampleur": 2.0, "profondeur": 0.095, "irregularite": 0.62, "graine": 1, "teinte": "",
          "vantaux": 2, "cote": "gauche", "ouverture": 0.0, "retourner": 0, "allonge": 0.0,
          "tringle": "ronde", "diametre": 0.028, "depasse": 0.12, "metal": "laiton",
          "doublure": 0, "finesse": "normal",
          "chute": "simulee",
          # attache : "oui" ou "" ; embrasses : [{"poly": [(x, y)], "z", "point": (x, y, z) ou None}], une par vantail au plus
          "attache": "", "embrasses": [], "corde": 0.0, "rail_g": "coulisse", "rail_d": "coulisse"}
JEU = 0.001                 # entre deux vantaux fermés
SOL = 0.002                 # le tissu qui traîne est posé, pas enfoncé
MAXI_COLONNES = 6000


class Refus(Exception):
    """Rideau impossible ; le texte dit ce qu'il faut corriger."""


def _doux(x):
    x = 0.0 if x < 0.0 else 1.0 if x > 1.0 else x
    return x * x * (3.0 - 2.0 * x)


# ----------------------------------------------------------------------------
# La ligne en plan
# ----------------------------------------------------------------------------
class Ligne(object):
    """Ligne du rideau en plan, parcourue de gauche à droite vue de la pièce. s : longueur le long de la ligne ; au-delà des bouts,
    elle continue tout droit. L'avant du rideau (la pièce) est à droite du sens de parcours."""

    def __init__(self, pts):
        P = [(float(p[0]), float(p[1])) for p in pts]
        self.P = [p for i, p in enumerate(P) if i == 0 or math.hypot(p[0] - P[i - 1][0], p[1] - P[i - 1][1]) > 1e-6]
        if len(self.P) < 2:
            raise Refus(u"La surface n'a pas de largeur.")
        self.S, T = [0.0], []
        for a, b in zip(self.P, self.P[1:]):
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            self.S.append(self.S[-1] + d)
            T.append(((b[0] - a[0]) / d, (b[1] - a[1]) / d))
        self.longueur = self.S[-1]
        self.T = [T[0]]
        for a, b in zip(T, T[1:]):
            x, y = a[0] + b[0], a[1] + b[1]
            n = math.hypot(x, y) or 1.0
            self.T.append((x / n, y / n))
        self.T.append(T[-1])
        self.droite = len(self.P) == 2

    def placer(self, s, d=0.0):
        """(x, y) du point à s le long de la ligne et à d devant elle."""
        S, n = self.S, len(self.S)
        i = min(max(bisect_right(S, s) - 1, 0), n - 2)
        l = S[i + 1] - S[i]
        q = (s - S[i]) / l
        a, b = self.P[i], self.P[i + 1]
        r = 0.0 if q < 0.0 else 1.0 if q > 1.0 else q
        tx = self.T[i][0] + (self.T[i + 1][0] - self.T[i][0]) * r
        ty = self.T[i][1] + (self.T[i + 1][1] - self.T[i][1]) * r
        k = math.sqrt(tx * tx + ty * ty) or 1.0
        return a[0] + (b[0] - a[0]) * q + d * ty / k, a[1] + (b[1] - a[1]) * q - d * tx / k

    def projeter(self, x, y):
        """(s, écart) du point de la ligne le plus proche de (x, y), à plat."""
        s, best, P, S = 0.0, None, self.P, self.S
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]
            u, v, l = b[0] - a[0], b[1] - a[1], S[i + 1] - S[i]
            q = ((x - a[0]) * u + (y - a[1]) * v) / (l * l)
            q = 0.0 if q < 0.0 else 1.0 if q > 1.0 else q
            ex, ey = x - a[0] - q * u, y - a[1] - q * v
            e = ex * ex + ey * ey
            if best is None or e < best:
                s, best = S[i] + q * l, e
        return s, math.sqrt(best)

    def reperer(self, x, y):
        """(s, d) d'un point quelconque, d compté vers la pièce ; au-delà des bouts, la ligne continue tout droit."""
        s, _e = self.projeter(x, y)
        for bout, sens in ((0.0, -1.0), (self.longueur, 1.0)):
            if abs(s - bout) < 1e-9:
                a, b = self.placer(bout), self.placer(bout + sens)
                s = bout + sens * max(0.0, (x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1]))
        a, b = self.placer(s), self.placer(s, 1.0)
        return s, (x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])

    def rayon_mini(self):
        r = 1e9
        for i in range(1, len(self.P) - 1):
            a = abs(math.atan2(self.T[i + 1][1], self.T[i + 1][0]) - math.atan2(self.T[i - 1][1], self.T[i - 1][0]))
            a = min(a, 2 * PI - a)
            if a > 1e-6:
                r = min(r, (self.S[i + 1] - self.S[i - 1]) / a)
        return r


# ----------------------------------------------------------------------------
# Le contour, vu de face
# ----------------------------------------------------------------------------
class Contour(object):
    """Contours fermés en (s, z). haut(s), bas(s) : bords du rideau ; trous(s) : intervalles vides entre les deux."""

    def __init__(self, boucles):
        segs, xs = [], set()
        for b in boucles:
            b = [(float(p[0]), float(p[1])) for p in b]
            if len(b) > 1 and math.hypot(b[0][0] - b[-1][0], b[0][1] - b[-1][1]) < 1e-7:
                b = b[:-1]
            for p, q in zip(b, b[1:] + b[:1]):
                xs.add(round(p[0], 5))
                if abs(p[0] - q[0]) > 1e-5:
                    segs.append((p, q) if p[0] < q[0] else (q, p))
        self.x = sorted(xs)
        self.x = [x for i, x in enumerate(self.x) if i == 0 or x - self.x[i - 1] > 2e-5]
        if len(self.x) < 2 or not segs:
            raise Refus(u"Le contour de la surface est illisible.")
        self.s0, self.s1 = self.x[0], self.x[-1]
        self.bandes = []
        for a, b in zip(self.x, self.x[1:]):
            m, c = (a + b) / 2.0, []
            for p, q in segs:
                if p[0] <= m < q[0]:
                    f = (q[1] - p[1]) / (q[0] - p[0])
                    c.append((p[1] + f * (m - p[0]), p[1] + f * (a - p[0]), p[1] + f * (b - p[0])))
            c.sort()
            if len(c) < 2:
                raise Refus(u"La surface est en plusieurs morceaux : faites un rideau par morceau.")
            self.bandes.append([(u, v) for _m, u, v in c])
        self.zmax = max(max(c[-1]) for c in self.bandes)
        self.zmin = min(min(c[0]) for c in self.bandes)
        self.troue = any(len(c) > 2 for c in self.bandes)
        self.rectangle = not self.troue and all(abs(v - self.zmax) < 1e-4 for c in self.bandes for v in c[-1]) \
            and all(abs(v - self.zmin) < 1e-4 for c in self.bandes for v in c[0])
        self._rail()

    def _bande(self, s):
        i = min(max(bisect_right(self.x, s) - 1, 0), len(self.bandes) - 1)
        a, b = self.x[i], self.x[i + 1]
        q = (s - a) / (b - a)
        return self.bandes[i], 0.0 if q < 0.0 else 1.0 if q > 1.0 else q

    def haut(self, s):
        c, q = self._bande(s)
        return c[-1][0] + (c[-1][1] - c[-1][0]) * q

    def bas(self, s):
        c, q = self._bande(s)
        return c[0][0] + (c[0][1] - c[0][0]) * q

    def trous(self, s):
        c, q = self._bande(s)
        z = [a + (b - a) * q for a, b in c]
        return [(z[i], z[i + 1]) for i in range(1, len(z) - 2, 2) if z[i + 1] - z[i] > 1e-4]

    def _rail(self):
        """Partie du bord haut qui porte la tringle : autour du point le plus haut, tant que le bord ne tombe pas à pic."""
        k = max(range(len(self.bandes)), key=lambda i: max(self.bandes[i][-1]))

        def tenue(i):
            a, b = self.bandes[i][-1]
            return abs(b - a) <= 3.0 * (self.x[i + 1] - self.x[i])
        i = j = k
        while i > 0 and tenue(i - 1) and abs(self.bandes[i - 1][-1][1] - self.bandes[i][-1][0]) < 0.03:
            i -= 1
        while j < len(self.bandes) - 1 and tenue(j + 1) and abs(self.bandes[j + 1][-1][0] - self.bandes[j][-1][1]) < 0.03:
            j += 1
        pts = [(self.x[i], self.bandes[i][-1][0])] + [(self.x[q + 1], self.bandes[q][-1][1]) for q in range(i, j + 1)]
        out = [pts[0]]
        for q in range(1, len(pts) - 1):           # points alignés : inutiles
            a, b, c = out[-1], pts[q], pts[q + 1]
            if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) > 1e-6:
                out.append(b)
        self.porte = out + [pts[-1]]

    def rail(self, s):
        """Hauteur de la tringle à s."""
        P = self.porte
        if s <= P[0][0]:
            return P[0][1]
        for a, b in zip(P, P[1:]):
            if s <= b[0]:
                return a[1] + (b[1] - a[1]) * (s - a[0]) / ((b[0] - a[0]) or 1.0)
        return P[-1][1]


def _racine(f, a, b, n=22):
    """f(a) > 0 ; plus petit écart à a où f change de signe, à peu près. b si f ne change pas de signe."""
    if f(b) > 0.0:
        return b
    for _i in range(n):
        m = (a + b) / 2.0
        if f(m) > 0.0:
            a = m
        else:
            b = m
    return (a + b) / 2.0


# ----------------------------------------------------------------------------
# La forme d'un pli
# ----------------------------------------------------------------------------
def _onde(x, vif):
    """Un tour de pli, x de 0 à 1 : un sinus, d'autant plus carré que « vif » est grand (flancs droits, retournements serrés)."""
    y = math.sin(2.0 * PI * x)
    return y if vif < 0.02 else math.tanh(vif * y) / math.tanh(vif)


def _moyenne(w, vif, n=48):
    """(largeur, profondeur) d'un demi-pli par mètre de tissu, pour un angle w au milieu des flancs."""
    c = s = 0.0
    for i in range(n):
        t = w * _onde((i + 0.5) / (2.0 * n), vif)
        c += math.cos(t)
        s += math.sin(t)
    return c / n, s / n


_TABLE = []


def pli(r):
    """(angle des flancs, vivacité, profondeur par mètre de demi-pli) d'un pli qui ramène le tissu à la part r de sa largeur."""
    if not _TABLE:
        for i in range(61):                       # du plat au plus serré ; la part r descend tout du long
            q = i / 60.0
            if q <= 0.6:
                w, v = 1.78 * math.sqrt(q / 0.6), 0.0
            else:
                e = (q - 0.6) / 0.4
                w, v = 1.78 - 0.19 * e, 7.0 * e * e
            _TABLE.append(_moyenne(w, v) + (w, v))
    r = min(1.0, max(_TABLE[-1][0], r))
    for a, b in zip(_TABLE, _TABLE[1:]):
        if r >= b[0]:
            q = (a[0] - r) / ((a[0] - b[0]) or 1.0)
            return a[2] + (b[2] - a[2]) * q, a[3] + (b[3] - a[3]) * q, a[1] + (b[1] - a[1]) * q
    return _TABLE[-1][2], _TABLE[-1][3], _TABLE[-1][1]


def nombre_de_plis(largeur, ampleur, profondeur):
    """Plis d'un vantau : ceux qui donnent la profondeur demandée, le tissu étant « ampleur » fois plus large."""
    if ampleur < 1.02:
        return max(2, int(round(largeur / 0.12)))
    p = pli(1.0 / ampleur)[2]
    n = int(round(largeur * ampleur * p / (2.0 * max(0.01, profondeur))))
    return max(2, min(400, n))


# ----------------------------------------------------------------------------
# Les coupes d'un vantau
# ----------------------------------------------------------------------------
def _pas(tete, finesse):
    """Places des colonnes dans un pli, de 0 à 1, resserrées là où le tissu tourne."""
    f = {"leger": 0, "normal": 1, "fin": 2}[finesse]
    if tete == "pince":
        a, d = (3, 4, 5)[f], (4, 6, 8)[f]
        return [("plat", a), ("doigts", 3 * d), ("plat", a)]
    if tete == "plat":
        return [("boite", (20, 28, 40)[f])]
    if tete == "passe":
        return [("egal", (18, 24, 36)[f])]
    n = (6, 9, 13)[f]                             # par demi-pli
    demi = []
    for i in range(n):
        q = i / float(n)
        demi.append(0.6 * q / 2.0 + 0.4 * _egal_angle(q))
    return demi + [0.5 + x for x in demi]


def _egal_angle(q):
    """Place, de 0 à 0,5, où un pli en sinus a déjà tourné de la part q de son virage : serré aux deux crêtes."""
    if q <= 0.5:
        return math.asin(2.0 * q) / (2.0 * PI)
    return 0.5 - math.asin(2.0 - 2.0 * q) / (2.0 * PI)


def _droit(th, vif):
    """Les mêmes angles, plus près d'être constants sur chaque flanc : le pli avance autant en tournant moins loin."""
    A = max(abs(t) for t in th)
    if vif < 0.05 or A < 1e-6:
        return th
    k = math.tanh(vif)
    return [A * math.tanh(vif * t / A) / k for t in th]


def _traverses(S, D, m):
    """Plis (rangs) où la ligne (S, D) se croise elle-même."""
    if all(b > a for a, b in zip(S, S[1:])):
        return set()
    n = natif.moteur("Plis", 1)               # plugin/Formes.cs : le même tri
    if n is not None:
        return set(natif.liste(n.Traverses(natif.reels(S), natif.reels(D), m)))
    pas, cases, out = max(1e-4, abs(S[-1] - S[0]) / len(S)) * 3.0, {}, set()
    for i in range(len(S) - 1):
        a, b, c, d = S[i], D[i], S[i + 1], D[i + 1]
        x0, x1, y0, y1 = min(a, c), max(a, c), min(b, d), max(b, d)
        for k in range(int(math.floor(x0 / pas)), int(math.floor(x1 / pas)) + 1):
            case = cases.setdefault(k, [])
            for j, e, f, g, h, u0, u1, v0, v1 in case:
                if j >= i - 1 or u1 < x0 or u0 > x1 or v1 < y0 or v0 > y1:
                    continue
                if ((c - a) * (f - b) - (d - b) * (e - a)) * ((c - a) * (h - b) - (d - b) * (g - a)) < 0.0 \
                        and ((g - e) * (b - f) - (h - f) * (a - e)) * ((g - e) * (d - f) - (h - f) * (c - e)) < 0.0:
                    out.update((i // m, j // m))
            case.append((i, a, b, c, d, x0, x1, y0, y1))
    return out


def _decale(P, e):
    """La ligne P, reculée de e derrière le tissu."""
    n, Q = len(P), []
    for i in range(n):
        a, b = P[max(0, i - 1)], P[min(n - 1, i + 1)]
        q = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        Q.append((P[i][0] + e * (b[1] - a[1]) / q, P[i][1] - e * (b[0] - a[0]) / q))
    return Q


def _serres(S, D, m, jeu=0.0008):
    """Plis qui se croisent, ou se touchent presque (moins de « jeu »)."""
    if all(b > a for a, b in zip(S, S[1:])):
        return set()
    n, P = len(S), list(zip(S, D))
    T = P + _decale(P, jeu)[::-1]
    return set((i if i < n else 2 * n - 1 - i) // m for i in _traverses([p[0] for p in T], [p[1] for p in T], 1))


class Coupes(object):
    """Un vantau : N + 1 colonnes (fils verticaux du tissu) et, à chaque niveau h sous la tringle, leur place (s, d) vue de dessus.
    largeur : place prise sur la tringle ; ferme : la même, rideau fermé. Le tissu mesure ampleur x ferme."""

    def __init__(self, ferme, largeur, hauteur, v, graine):
        self.v, self.ferme, self.largeur, self.hauteur = v, ferme, largeur, hauteur
        tete, ampleur = v["tete"], max(1.0, float(v["ampleur"]))
        self.tissu = ferme * ampleur
        self.n = nombre_de_plis(ferme, ampleur, float(v["profondeur"]))
        self.lam, self.pas, self.pas0 = self.tissu / self.n, largeur / self.n, ferme / self.n
        self.hasard = random.Random(int(graine))
        self._tetes(tete)
        self._colonnes()
        self._niveaux()
        self._calculer()

    # -- la tête
    def _tetes(self, tete):
        lam, p, p0 = self.lam, self.pas, self.pas0
        self.serre = min(1.0, max(0.0, 1.6 * (1.0 - p / p0)))       # 0 fermé, 1 bien tiré : la tête devient un accordéon
        # pinces : le tissu en trop, moins ce qui reste tendu entre deux pinces
        self.base = min(0.022, 0.25 * p0, 0.45 * p)
        self.tendu = max(0.0, min(p0 - self.base, lam * 0.9))
        self.a = self.tendu / (2.0 * lam)

    def _colonnes(self):
        """x : places des colonnes dans un pli (0 à 1), comptées en tissu."""
        g = _pas(self.v["tete"], self.v["finesse"])
        if isinstance(g[0], tuple):
            x = []
            for genre, n in g:
                a, b = {"plat": (0.0, self.a) if not x else (1.0 - self.a, 1.0), "doigts": (self.a, 1.0 - self.a),
                        "egal": (0.0, 1.0), "boite": (0.0, 1.0)}[genre]
                if genre == "boite":
                    x += self._places_boite(n)
                else:
                    x += [a + (b - a) * i / float(n) for i in range(n)]
            g = x
        self.m = len(g)
        if self.m * self.n > MAXI_COLONNES:
            raise Refus(u"Ce rideau demanderait %d plis : faites-en plusieurs, ou des plis plus profonds." % self.n)
        L = self.lam
        self.U = [(i + x) * L for i in range(self.n) for x in g] + [self.n * L]
        self.X = [((a + b) / 2.0) / L for a, b in zip(self.U, self.U[1:])]      # milieu de chaque morceau, en plis
        self.du = [b - a for a, b in zip(self.U, self.U[1:])]

    def _boite(self):
        """Pli plat : longueurs, en tissu, du dessous, du retour et des quatre retournements d'une moitié de pli."""
        r = 0.0035
        b = max(0.0, (self.lam - self.pas0) / 4.0 - 0.5 * PI * r / 2.0)
        return r, b

    def _places_boite(self, n):
        r, b = self._boite()
        L, tour = self.lam, PI * r
        if b <= 0.004:                            # pas assez de tissu pour replier : colonnes égales
            return [i / float(n) for i in range(n)]
        k = max(2, (n - 8) // 6)
        bornes = [(b, 2), (tour, k), (b, 2), (tour, k)]
        demi, u = [], 0.0
        for l, q in bornes:
            demi += [u + l * i / float(q) for i in range(q)]
            u += l
        face = max(1, n // 2 - len(demi))
        demi += [u + (L / 2.0 - u) * i / float(face) for i in range(face)]
        g = [x / L for x in demi]
        return g + [0.5] + [1.0 - x for x in reversed(g[1:])]

    def _angle_tete(self, X):
        """Angle du tissu en tête. X : place, en plis (partie entière : le pli)."""
        i = int(math.floor(X))
        x, tete, lam = X - i, self.v["tete"], self.lam
        w, vif, _p = pli(self.pas / lam)
        rond = w * _onde(x, vif)
        if tete in ("vague", "oeillets"):
            return rond
        if tete == "passe":
            j = min(2, int(3.0 * x))
            force = 0.75 + 0.5 * self.fronces[(3 * i + j) % len(self.fronces)]
            t = w * force * _onde(3.0 * x - j, vif)
        elif tete == "tuyau":
            c = 0.17                              # part du tissu qui revient en arrière entre deux tuyaux
            y = x if x <= 0.5 else 1.0 - x
            t = y / c if y < c else 1.0 - (y - c) / (0.5 - c)
            t = 1.95 * t * (1.0 if x <= 0.5 else -1.0)
        elif tete == "pince":
            a = self.a
            if x < a or x > 1.0 - a:              # tendu d'une pince à l'autre ; passe derrière quand on resserre
                y = x / a if x < a else -(1.0 - x) / a
                wt, vt, _p = pli(max(0.05, (self.pas - self.base) / max(self.tendu, 1e-6)))
                t = wt * _onde(abs(y) / 2.0, vt) * (1.0 if y > 0 else -1.0)
            else:                                 # trois doigts
                wf, vf, _p = pli(self.base / max(1e-6, lam * (1.0 - 2.0 * a)))
                t = wf * _onde(3.0 * (x - a) / (1.0 - 2.0 * a), vf)
        else:
            r, b = self._boite()
            if b <= 0.004:
                return rond
            u, q = (x if x <= 0.5 else 1.0 - x) * lam, PI * r
            if u < b:
                t = 0.0
            elif u < b + q:
                t = PI * (u - b) / q
            elif u < 2.0 * b + q:
                t = PI
            elif u < 2.0 * (b + q):
                t = PI * (1.0 - (u - 2.0 * b - q) / q)
            else:
                t = 0.0
            t *= 1.0 if x <= 0.5 else -1.0
        return t + (rond - t) * self.serre

    # -- plus bas : des plis qui se libèrent
    def _libre(self, irr, fin):
        """Angles d'une coupe libre : crêtes déplacées, plis inégaux, froissement. Les écarts sont bornés : un pli reste sous sa pince."""
        n, h = self.n, self.hasard
        t = lambda: h.uniform(-1.0, 1.0)
        pousse = irr * (1.0 - 0.40 * self.serre)
        Ub = [0.0] + [i + 0.30 * pousse * t() for i in range(1, n)] + [float(n)]
        Sb = [0.0] + [i + 0.24 * pousse * t() for i in range(1, n)] + [float(n)]
        penche = [0.16 * pousse * t() for _i in range(n)]
        rides = [(fin * (0.25 + 0.75 * h.random()), h.random(), h.choice((2, 3))) for _i in range(n)]
        r0, out = self.pas / self.lam, []
        i = 0
        for X in self.X:
            while i < n - 1 and X >= Ub[i + 1]:
                i += 1
            l = Ub[i + 1] - Ub[i]
            x = (X - Ub[i]) / l
            w, vif, _p = pli(min(1.0, r0 * (Sb[i + 1] - Sb[i]) / l))
            x = x + penche[i] * math.sin(PI * x) ** 2 / PI              # crête en avance ou en retard
            a, ph, k = rides[i]
            t_ = w * _onde(x, vif) + 0.30 * a * w * (1.0 - self.serre) * math.sin(2.0 * PI * (k * x + ph)) * math.sin(PI * x) ** 2
            out.append(max(-2.0, min(2.0, t_)))
        return out

    def _niveaux(self):
        """Hauteurs, sous la tringle, où la coupe est calculée."""
        H, (bas, _l, _f) = max(0.05, self.hauteur), REGLES_TETE[self.v["tete"]]
        f = {"leger": 1.6, "normal": 1.0, "fin": 0.6}[self.v["finesse"]]
        h, pas, x = [0.0, bas / 2.0, bas], 0.045 * f, bas
        while True:
            x += pas
            if x >= H - 0.5 * pas:
                break
            h.append(x)
            pas = min(0.26 * f, pas * 1.32)
        self.h = [q for q in h if q < H - 0.01] + [H]

    def _ligne(self, th):
        """(s, d) de chaque colonne quand le tissu suit ces angles."""
        s, d, S, D = 0.0, 0.0, [0.0], [0.0]
        for t, l in zip(th, self.du):
            s += math.cos(t) * l
            d += math.sin(t) * l
            S.append(s)
            D.append(d)
        return S, D

    def _mener(self, S, D, largeur):
        """Remet une coupe libre à sa largeur, et la ramène autour de la ligne."""
        L, n, m = self.tissu, self.n, self.m
        e = largeur - S[-1]
        S = [s + e * u / L for s, u in zip(S, self.U)]
        # dérive en profondeur : moyenne glissante sur un pli, retirée en entier aux bouts comme au milieu
        cum = [0.0]
        for i, l in enumerate(self.du):
            cum.append(cum[-1] + (D[i] + D[i + 1]) / 2.0 * l)
        moy = [(cum[(i + 1) * m] - cum[i * m]) / self.lam for i in range(n)]
        out = []
        for c, u in enumerate(self.U):
            q = u / self.lam - 0.5
            i = min(max(int(math.floor(q)), 0), n - 2)
            q = min(1.0, max(0.0, q - i))
            out.append(D[c] - moy[i] - (moy[i + 1] - moy[i]) * q)
        return S, out

    def _calculer(self):
        v, h = self.v, self.hasard
        irr, fin = float(v["irregularite"]), REGLES_TISSU[v["tissu"]][2]
        bas, libere, libre = REGLES_TETE[v["tete"]]
        self.fronces = [h.uniform(-1.0, 1.0) for _i in range(3 * self.n)]
        T = [self._angle_tete(x) for x in self.X]
        M, B = self._libre(irr * libre * 0.55, fin * 0.5), self._libre(irr * libre, fin)
        # le bas prolonge le milieu : mêmes plis, davantage dérangés
        B = [0.5 * a + 0.5 * b for a, b in zip(M, B)]
        cibles = [self._mener(*(self._ligne(t) + (self.largeur,))) for t in (T, M, B)]
        if v["tete"] == "passe":                  # le tissu passe devant la tringle
            devant = float(v["diametre"]) / 2.0 + 0.006 - min(cibles[0][1])
            cibles[0] = (cibles[0][0], [d + devant for d in cibles[0][1]])
        m = self.m
        H = self.h[-1]
        houle = [(h.uniform(0.6, 1.4), h.random(), h.uniform(0.15, 0.5), h.random()) for _i in range(3)]

        def coupe(niveau, vifs):
            b = _doux((niveau - bas) / libere)
            c = _doux((niveau - bas - 0.3 * libere) / max(0.5, H - bas - 0.3 * libere))
            p = (1.0 - b, b * (1.0 - c), b * c)
            th = [p[0] * x + p[1] * y + p[2] * z for x, y, z in zip(T, M, B)]
            S, D = [], []
            for i in range(self.n):               # pli par pli : il garde son tissu, et sa place sous la tringle
                a, z = i * m, (i + 1) * m
                s0, d0 = [sum(q * cib[k][a] for q, cib in zip(p, cibles)) for k in (0, 1)]
                s1, d1 = [sum(q * cib[k][z] for q, cib in zip(p, cibles)) for k in (0, 1)]
                xs, ys = self._caler(_droit(th[a:z], vifs[i]), self.du[a:z], s1 - s0, d1 - d0)
                S += [s0 + x for x in xs[:-1]]
                D += [d0 + y for y in ys[:-1]]
            S.append(s1)
            D.append(d1)
            amp = 0.010 * irr * libre * _doux((niveau - bas) / 1.2)          # le rideau ne pend pas dans un plan parfait
            if amp:
                D = [d + amp * sum(math.sin(2.0 * PI * (s / w + ph + niveau * g)) * q for (w, ph, g, _r), q in zip(houle, (0.5, 0.3, 0.2)))
                     for s, d in zip(S, D)]
            return S, D
        # un pli qui se traverse est refait avec des flancs plus droits : à la limite, il ne revient plus sur lui-même
        R = len(self.h)
        vifs = [[0.0] * self.n for _j in range(R)]
        C = [coupe(q, w) for q, w in zip(self.h, vifs)]
        for tour_ in range(10):                   # d'abord un jeu entre les plis, puis, à défaut, au moins aucun croisement
            juge = _serres if tour_ < 3 else _traverses
            fautifs = {}
            for j in range(R):
                entre = [C[j]]
                if j < R - 1:
                    entre.append(tuple([(x + y) / 2.0 for x, y in zip(C[j][k], C[j + 1][k])] for k in (0, 1)))
                for e, (S, D) in enumerate(entre):
                    for i in juge(S, D, m):
                        for w in (j, j + 1)[:e + 1]:
                            fautifs.setdefault(w, set()).add(min(i, self.n - 1))
            if not fautifs:
                break
            for j, plis_ in fautifs.items():
                for i in plis_:
                    q = max(1.2, vifs[j][i] * 1.8)
                    for w in range(R):            # et ses voisins d'au-dessus et d'au-dessous un peu, pour que le tissu file
                        vifs[w][i] = max(vifs[w][i], q * 0.55 ** abs(w - j))
            C = [coupe(q, w) for q, w in zip(self.h, vifs)]
        self.S, self.D = [c[0] for c in C], [c[1] for c in C]


    def _caler(self, th, du, ds, dd):
        """Le pli d'angles th, resserré ou ouvert pour avancer de ds ; le reste d'écart est réparti sur sa longueur."""
        L, haut = sum(du), max(abs(t) for t in th)
        k = 1.0
        if haut > 1e-6:
            lo, hi = 0.0, PI / haut
            for _i in range(14):
                f = fp = 0.0
                for t, l in zip(th, du):
                    f += math.cos(k * t) * l
                    fp -= math.sin(k * t) * t * l
                f -= ds
                if abs(f) < 1e-5 * L:
                    break
                if f > 0.0:
                    lo = k
                else:
                    hi = k
                k = k - f / fp if fp < -1e-9 else (lo + hi) / 2.0
                if not lo < k < hi:
                    k = (lo + hi) / 2.0
        s = d = u = 0.0
        X, Y, V = [0.0], [0.0], [0.0]
        for t, l in zip(th, du):
            s += math.cos(k * t) * l
            d += math.sin(k * t) * l
            u += l
            X.append(s)
            Y.append(d)
            V.append(u)
        ex, ey = (ds - s) / L, (dd - d) / L
        return [x + ex * q for x, q in zip(X, V)], [y + ey * q for y, q in zip(Y, V)]

    # -- lecture
    def lire(self, c, h):
        """(s, d) de la colonne c à la hauteur h sous la tringle."""
        H = self.h
        i = min(max(bisect_right(H, h) - 1, 0), len(H) - 2) if len(H) > 1 else 0
        if len(H) < 2:
            return self.S[0][c], self.D[0][c]
        q = (h - H[i]) / (H[i + 1] - H[i])
        q = 0.0 if q < 0.0 else 1.0 if q > 1.0 else q
        return self.S[i][c] + (self.S[i + 1][c] - self.S[i][c]) * q, self.D[i][c] + (self.D[i + 1][c] - self.D[i][c]) * q

    def pinces(self):
        """Colonnes où le rideau est accroché : devant chaque pli ; pour des œillets, à chaque passage de la tringle."""
        if self.v["tete"] == "oeillets":
            out = []
            for i in range(self.n):
                a = i * self.m
                for x in (0.25, 0.75):
                    out.append(a + min(range(self.m), key=lambda k: abs((self.U[a + k] - self.U[a]) / self.lam - x)))
            return out
        demi = min(range(self.m), key=lambda k: abs(self.U[k] / self.lam - 0.5))
        return [i * self.m + demi for i in range(self.n)]


# ----------------------------------------------------------------------------
# Le rideau entier
# ----------------------------------------------------------------------------
def _nombres(v):
    w = dict(DEFAUT, **v)
    for c in ("ampleur", "profondeur", "irregularite", "ouverture", "allonge", "diametre", "depasse", "corde"):
        w[c] = float(w[c])
    w["vantaux"], w["graine"] = int(w["vantaux"]), int(w["graine"])
    return w


def _retourne(ligne, boucles, sol):
    """La même surface vue de l'autre côté."""
    L = Ligne(ligne).longueur
    return list(reversed(ligne)), [[(L - s, z) for s, z in reversed(b)] for b in boucles], [(L - s, z) for s, z in reversed(sol)]


def _au_sol(sol, s):
    if s <= sol[0][0]:
        return sol[0][1]
    for a, b in zip(sol, sol[1:]):
        if s <= b[0]:
            return a[1] + (b[1] - a[1]) * (s - a[0]) / ((b[0] - a[0]) or 1.0)
    return sol[-1][1]


class Maille(object):
    """Points, faces (quatre indices) et coordonnées de tissu, en mètres : (largeur, longueur)."""

    def __init__(self, partie):
        self.partie, self.V, self.F, self.UV = partie, [], [], []

    def grille(self, lignes, uv=None, garde=None, ferme=False, envers=False):
        """lignes[j][c] : points ; garde(j, c) : 1, 0 pour ne pas faire la face, ou les coins (0 à 3) du seul triangle à garder."""
        n0, w = len(self.V), len(lignes[0])
        for j, l in enumerate(lignes):
            self.V.extend(l)
            self.UV.extend(uv[j] if uv else [(0.0, 0.0)] * w)
        for j in range(len(lignes) - 1):
            for c in range(w if ferme else w - 1):
                g = garde(j, c) if garde is not None else 1
                if not g:
                    continue
                e = (c + 1) % w
                f = (n0 + j * w + c, n0 + (j + 1) * w + c, n0 + (j + 1) * w + e, n0 + j * w + e)
                if g != 1:
                    f = tuple(f[i] for i in g)
                self.F.append(tuple(reversed(f)) if envers else f)


    def suite(self, i0, w, garde, lignes, uv, envers=False):
        """Continue la nappe sous un rang déjà posé (points i0 à i0 + w - 1) avec moins de colonnes : garde, celles qu'on conserve.
        Les points du rang sont communs : pas de joint visible ; le premier rang de faces compte des triangles."""
        n0, k = len(self.V), len(garde)
        for l, t in zip(lignes, uv):
            self.V.extend(l[c] for c in garde)
            self.UV.extend(t[c] for c in garde)
        F = []
        for q in range(k - 1):
            a, b, g, d = garde[q], garde[q + 1], n0 + q, n0 + q + 1
            m = (a + b) // 2
            if b == a + 1:
                F.append((i0 + a, g, d, i0 + b))
                continue
            F += [(i0 + c, g, i0 + c + 1) for c in range(a, m)] + [(i0 + m, g, d)] + [(i0 + c, d, i0 + c + 1) for c in range(m, b)]
        F += [(n0 + j * k + q, n0 + (j + 1) * k + q, n0 + (j + 1) * k + q + 1, n0 + j * k + q + 1) for j in range(len(lignes) - 1) for q in range(k - 1)]
        self.F.extend(tuple(reversed(f)) if envers else f for f in F)


def _mini(v, l):
    """Largeur d'un vantail tiré à fond."""
    amp = max(1.0, v["ampleur"])
    return min(0.9 * l, max(nombre_de_plis(l, amp, v["profondeur"]) * REGLES_TISSU[v["tissu"]][3], 0.125 * l * amp))


def _vantaux(v, C):
    """[(côté, s0, s1 rideau fermé, largeur prise, graine)]"""
    a, b, g = C.s0, C.s1, v["graine"]
    bouts = [("gauche", a, (a + b) / 2.0 - JEU / 2.0), ("droite", (a + b) / 2.0 + JEU / 2.0, b)] if v["vantaux"] == 2 else [(v["cote"], a, b)]
    out = []
    for i, (cote, x, y) in enumerate(bouts):
        l = y - x
        mini = _mini(v, l)
        out.append((cote, x, y, l + (mini - l) * min(1.0, max(0.0, v["ouverture"])), 7919 * g + 101 * i))
    return out


def _coupe_des_fils(C, K, s0, allonge):
    """Pour chaque colonne du vantau fermé : (écart de la tringle au haut du tissu, longueur du tissu), vus de face."""
    if C.rectangle:
        return [(0.0, C.zmax - C.zmin + allonge)] * len(K.U)
    out = []
    for c in range(len(K.U)):
        def ecart(h, bord, c=c):
            s = s0 + K.lire(c, h)[0]
            return C.rail(s0 + K.lire(c, 0.0)[0]) - h - bord(s)
        haut = 0.0 if ecart(0.0, C.haut) < 1e-4 else _racine(lambda h: ecart(h, C.haut), 0.0, K.hauteur)
        bas = _racine(lambda h: ecart(h, C.bas), haut, K.hauteur + 0.5) if ecart(haut, C.bas) > 0.0 else haut
        out.append((haut, max(0.003, bas - haut + allonge)))
    return out


def _tombe(l, L, libre, Dh):
    """Fil de longueur L dont « libre » tiennent au-dessus du sol : à l longueur du haut, (avance, descente, angle, part de profondeur).
    Le tissu en trop part vers la pièce. Mise en place seulement : la vraie forme au sol viendra de la simulation."""
    S = L - libre
    if S <= 0.0005:
        return 0.0, l, 0.0, 1.0
    R, q = Dh + 0.03, min(1.0, S / 0.10)
    phi = _racine(lambda a: S + Dh * q * math.sin(a) - R * (a - math.sin(a)), 0.0, PI / 2.0)
    pose = SOL + Dh * q * math.sin(phi)
    l0 = max(0.0, libre - pose - R * math.sin(phi))
    if l <= l0:
        return 0.0, l, 0.0, 1.0
    a = min(phi, (l - l0) / R)
    x, z, reste = R * (1.0 - math.cos(a)), l0 + R * math.sin(a), l - l0 - R * a
    if reste > 0.0:
        x, z = x + reste * math.sin(phi), z + reste * math.cos(phi)
    return x, min(z, libre - SOL), a, 1.0 - 0.45 * _doux(max(0.0, reste) / 0.25)


def calculer(ligne, boucles, sol, reglages, avance=None):
    """Le rideau. ligne : [(x, y)] en plan ; boucles : contours [(s, z)] ; sol : [(s, z)], au moins un point.
    Rend {"mailles", "ligne", "contour", "coupes", "vantaux", "tissu", "surplus", "garde_sol", "plis", …}. Lève Refus.
    Un rideau qui traîne est simulé (rideau_chute) si « chute » vaut "simulee" ; avance(part) : voir rideau_chute.tomber."""
    v = _nombres(reglages)
    sol = sorted((float(a), float(b)) for a, b in sol)
    if v["retourner"]:
        ligne, boucles, sol = _retourne(ligne, boucles, sol)
        sol.sort()
    G, C = Ligne(ligne), Contour(boucles)
    if C.s1 - C.s0 < 0.20:
        raise Refus(u"La surface est trop étroite pour un rideau (%d cm) : il en faut au moins 20." % round((C.s1 - C.s0) * 100))
    if C.zmax - C.zmin < 0.20:
        raise Refus(u"La surface est trop basse pour un rideau (%d cm) : il en faut au moins 20." % round((C.zmax - C.zmin) * 100))
    if max(z for _s, z in sol) > C.zmax - 0.10:
        raise Refus(u"Le sol désigné est au niveau du haut du rideau, ou au-dessus.")
    if G.rayon_mini() < 0.5 * v["profondeur"] + 0.05:
        raise Refus(u"La surface tourne trop court (rayon %d cm) pour des plis de %d cm." % (round(G.rayon_mini() * 100), round(v["profondeur"] * 100)))
    res = {"mailles": [], "ligne": G, "contour": C, "coupes": [], "vantaux": [], "fils": [], "reglages": v, "sol": sol, "esquisse": v["chute"] != "simulee"}
    H = C.zmax - C.zmin
    toile, doublure = Maille("tissu"), Maille("doublure")
    accroches, bas = [], []
    vantaux = _vantaux(v, C)
    retenus = _retenus(v, G, C, vantaux, sol)
    for rang, (cote, x, y, large, graine) in enumerate(vantaux):
        e = retenus.get(rang)
        s0 = x if cote == "gauche" else y - large
        if e:
            s0, large = EM.tete(s0, large, _mini(v, y - x), e["s"], e["rayon"], e["chute"], v["rail_g" if cote == "gauche" else "rail_d"] if v["tringle"] != "aucune" else "fixe", EM.glisse(v))
        K = Coupes(y - x, large, H, v, graine)
        F = K if abs(large - (y - x)) < 1e-9 or C.rectangle else Coupes(y - x, y - x, H, v, graine)
        fils = _coupe_des_fils(C, F, x, v["allonge"])
        if e:
            _embrasser(G, C, K, s0, fils, sol, v, toile, doublure, e, avance)
        else:
            _draper(G, C, K, s0, fils, sol, v, toile, doublure, F, x, bas)
        accroches += [(s0 + K.lire(c, 0.0)[0], K.lire(c, 0.0)[1], K, c) for c in K.pinces()]
        res["coupes"].append(K)
        res["fils"].append(fils)
        res["vantaux"].append({"cote": cote, "s0": s0, "largeur": large, "ferme": (x, y), "plis": K.n, "tissu": K.tissu, "embrasse": e})
    if bas:
        _poser_au_sol(G, sol, v, bas, toile, doublure, avance)
    res["mailles"].append(toile)
    if doublure.F:
        res["mailles"].append(doublure)
    for q in (_tringle(G, C, v), _accrocher(G, C, v, accroches), _fourreau(G, C, v, res), _corde(G, retenus)):
        if q is not None and q.F:
            res["mailles"].append(q)
    res["plis"] = sum(k.n for k in res["coupes"])
    res["tissu"] = sum(k.tissu for k in res["coupes"])
    res["profondeur"] = max(max(d) - min(d) for k in res["coupes"] for d in k.D[1:])
    gardes = [C.bas(s) - v["allonge"] - _au_sol(sol, s) for s in [C.s0 + (C.s1 - C.s0) * i / 60.0 for i in range(61)]]
    res["garde_sol"], res["surplus"] = max(0.0, min(gardes)), max(0.0, -min(gardes))
    res["hauteur"] = H + v["allonge"]
    res["ourlet"] = REGLES_TISSU[v["tissu"]][4]
    return res


def _draper(G, C, K, s0, fils, sol, v, toile, doublure, F, s0f, bas=None):
    """Tend le tissu d'un vantau sur ses coupes, jusqu'au bord découpé, puis jusqu'au sol."""
    n, longueurs = len(K.U), [f[1] for f in fils]
    ourlet = min(REGLES_TISSU[v["tissu"]][4], 0.25 * max(longueurs))
    Lm, Dh = max(longueurs), max(max(abs(d) for d in D) for D in K.D[1:])
    libres = []
    for c in range(n):
        s = s0 + K.lire(c, 0.0)[0]
        libres.append(C.rail(s) - fils[c][0] - _au_sol(sol, s0 + K.lire(c, K.hauteur)[0]))
    traine = any(L - l > 0.0005 for L, l in zip(longueurs, libres))
    if traine and v["chute"] == "simulee" and not C.troue:
        return _haut_du_drape(G, C, K, s0, fils, libres, v, toile, doublure, bas)
    niveaux = [h for h in K.h if h < Lm - ourlet - 0.03]
    if C.troue:                                    # des rangs plus serrés, pour suivre le bord du trou
        k = int(math.ceil((Lm - ourlet) / {"leger": 0.10, "normal": 0.06, "fin": 0.035}[v["finesse"]]))
        niveaux = [(Lm - ourlet) * i / float(k) for i in range(k)]
    P = [(h / (Lm - ourlet), 0) for h in niveaux]
    lignes = [("part", p) for p, _z in P]
    if traine:                                     # davantage de rangs là où le tissu se couche
        k = {"leger": 6, "normal": 9, "fin": 14}[v["finesse"]]
        lignes += [("fin", i / float(k)) for i in range(k)]
    lignes += [("ourlet", -0.004), ("ourlet", 0.0), ("ourlet", 0.004), ("bas", 0.0)]

    def longueur(c, genre, x):
        L = fils[c][1]
        o = min(ourlet, 0.4 * L)
        if genre == "part":
            l = x * (L - o)
            return min(l, max(0.0, min(libres[c], L - o) - Dh - 0.06) * x) if traine else l
        if genre == "fin":
            a = max(0.0, min(libres[c], L - o) - Dh - 0.06)
            return a + (L - o - 0.006 - a) * x if L - o - 0.006 > a else L - o - 0.006
        if genre == "ourlet":
            return max(0.0, L - o + x * min(1.0, L / 0.2))
        return L

    def point(c, l, recul=0.0, plus=0.0):
        """Point du fil c à la longueur l du haut ; recul : derrière le tissu, le long de sa normale."""
        h = fils[c][0] + l
        s, d = K.lire(c, h)
        if recul:
            a, b = K.lire(max(0, c - 1), h), K.lire(min(n - 1, c + 1), h)
            tx, ty = b[0] - a[0], b[1] - a[1]
            q = math.hypot(tx, ty) or 1.0
            s, d = s + recul * ty / q, d - recul * tx / q
        avance, bas, ang, part = _tombe(l, fils[c][1], libres[c], Dh)
        z0 = C.rail(s0 + K.lire(c, 0.0)[0]) - fils[c][0]
        x, y = G.placer(s0 + s, avance + d * part * math.cos(ang))
        z = z0 - bas + d * part * math.sin(ang) + plus
        if ang > 0.0:
            z = max(z, z0 - libres[c] + SOL)
        return x, y, z

    L = [[longueur(c, g, x) for c in range(n)] for g, x in lignes]
    garde = None
    if C.troue:
        L, vides = _percer(C, F, s0f, fils, L)
        garde = lambda j, c: vides[j][c]
    creux = [0.0018 if (g, x) == ("ourlet", 0.0) else 0.0 for g, x in lignes]       # la couture de l'ourlet marque le tissu
    pts = [[point(c, L[j][c], creux[j]) for c in range(n)] for j in range(len(L))]
    uv = [[(K.U[c], L[j][c]) for c in range(n)] for j in range(len(L))]
    toile.grille(pts, uv, garde)
    # retour de l'ourlet, derrière
    der = [len(L) - 1, len(L) - 4]
    if garde is None:
        toile.grille([[point(c, L[j][c] - (0.0015 if j == der[0] else 0.0), 0.003) for c in range(n)] for j in der],
                     [[(K.U[c], 2.0 * L[-1][c] - L[j][c]) for c in range(n)] for j in der])
    if int(v["doublure"]):
        bas_tete = REGLES_TETE[v["tete"]][0] + 0.02
        rangs = [j for j in range(len(L) - 4) if max(L[j]) > bas_tete] + [len(L) - 3]
        ecarts = []
        for j in rangs:
            ecarts.append(recul_doublure(K, fils[n // 2][0] + L[j][n // 2]))
        court = lambda j, c: L[j][c] if j != rangs[-1] else max(L[rangs[-2]][c] if len(rangs) > 1 else 0.0, L[-1][c] - 0.025)
        doublure.grille([[point(c, court(j, c), e) for c in range(n)] for j, e in zip(rangs, ecarts)],
                        [[(K.U[c], L[j][c]) for c in range(n)] for j in rangs],
                        (lambda j, c: vides[rangs[j]][c]) if garde else None, envers=True)


def _derriere(K, c, h, recul):
    """(s, d) du fil c à la hauteur h, décalé derrière le tissu le long de sa normale."""
    s, d = K.lire(c, h)
    if recul:
        a, b = K.lire(max(0, c - 1), h), K.lire(min(len(K.U) - 1, c + 1), h)
        tx, ty = b[0] - a[0], b[1] - a[1]
        q = math.hypot(tx, ty) or 1.0
        s, d = s + recul * ty / q, d - recul * tx / q
    return s, d


def _retenus(v, G, C, vantaux, sol):
    """Embrasses attribuées aux vantaux : {rang: {"z", "poly", "ancre", "s", "centre", "rayon", "chute"}}. Lève Refus."""
    out = {}
    if v["attache"] != "oui":
        return out
    for e in v["embrasses"]:
        P, z = [(float(p[0]), float(p[1])) for p in e["poly"]], float(e["z"])
        S = [G.reperer(*p)[0] for p in P]
        a, b = min(S), max(S)
        if C.troue:
            raise Refus(u"Une surface trouée ne peut pas être retenue par une embrasse.")
        prises = []
        for i, (cote, x, y, large, _g) in enumerate(vantaux):
            s0 = x if cote == "gauche" else y - large
            prises.append(((min(b, s0 + large) - max(a, s0)) / large, i, s0, large, cote))
        prises.sort(reverse=True)
        part, i, s0, large, cote = prises[0]
        if part < 0.5:
            raise Refus(u"Le rectangle de l'embrasse n'entoure aucun vantail : il doit en faire le tour, vu de dessus.")
        if len(prises) > 1 and prises[1][0] > 0.8:
            raise Refus(u"Le rectangle de l'embrasse entoure les deux vantaux : dessinez-en un par vantail.")
        if i in out:
            raise Refus(u"Deux embrasses entourent le même vantail : une seule est possible.")
        m = s0 + large / 2.0
        chute, haut = C.rail(m) - z, z - _au_sol(sol, m)
        if chute < 0.30:
            raise Refus(u"L'embrasse est trop haute : il faut au moins 30 cm sous la tringle.")
        if haut < 0.15 or z < C.bas(m) - v["allonge"] + 0.10:
            raise Refus(u"L'embrasse est trop basse : il faut au moins 15 cm sous elle.")
        amp = max(1.0, v["ampleur"])
        largeur = (vantaux[i][2] - vantaux[i][1]) * amp
        r = EM.serrage(v["tissu"], largeur, int(v["doublure"]), v["corde"]) / (2.0 * PI)
        if e.get("point"):
            sa, da = G.reperer(float(e["point"][0]), float(e["point"][1]))
        else:                                       # au bord du vantail, au mur supposé derrière les plis
            sa, da = (s0 - 0.04 if cote == "gauche" else s0 + large + 0.04), -(0.5 * v["profondeur"] + 0.05)
        db = da + EM.PATERE
        sens = 1.0 if m >= sa else -1.0
        s = sa + sens * min(abs(m - sa), r + 0.03)
        d = max(0.0, da + r + 0.008)
        out[i] = {"z": z, "poly": P, "mur": da, "sa": sa, "ancre": G.placer(sa, db), "s": s, "centre": G.placer(s, d), "rayon": r, "chute": chute, "cote": cote}
    return out


def _embrasser(G, C, K, s0, fils, sol, v, toile, doublure, e, avance):
    """Un vantail retenu par sa corde : simulé sur toute sa hauteur, ou seulement mis en place (aperçu, « immédiat »)."""
    n, f0 = len(K.U), len(toile.F)
    libres = [C.rail(s0 + K.lire(c, 0.0)[0]) - fils[c][0] - _au_sol(sol, s0 + K.lire(c, K.hauteur)[0]) for c in range(n)]
    corde = EM.Corde(e["poly"], e["z"], e["ancre"], e["centre"], e["rayon"])
    corde.sous_tete = e["chute"]
    if v["chute"] == "simulee":
        corde.etendre([G.placer(s0 + s, d) for s, d in (K.lire(c, e["chute"]) for c in range(n))])
        bas = []
        _haut_du_drape(G, C, K, s0, fils, libres, v, toile, doublure, bas, corde)
        _poser_au_sol(G, sol, v, bas, toile, doublure, avance, corde, e["mur"])
    else:
        _retenir_vite(G, C, K, s0, fils, sol, v, toile, e)
    q = EM.coupe(toile.V, toile.F[f0:], e["z"])
    if len(q) < 3:
        raise Refus(u"L'embrasse n'attrape pas le tissu à cette hauteur.")
    e["coupe"] = q


def _retenir_vite(G, C, K, s0, fils, sol, v, toile, e):
    """Le même vantail sans simulation : tissu tendu de la tête à la corde, plis repris dessous."""
    n, Dh = len(K.U), max(max(abs(d) for d in D) for D in K.D[1:])
    tete, r, sc = REGLES_TETE[v["tete"]][0], e["rayon"] * 0.92, e["s"]
    dc = G.reperer(*e["centre"])[1]
    k = {"leger": 26, "normal": 40, "fin": 64}[v["finesse"]]
    lignes, uv = [], []
    for j in range(k + 1):
        l_, t_ = [], []
        for c in range(n):
            haut, L = fils[c]
            Z = C.rail(s0 + K.lire(c, 0.0)[0]) - haut
            l = L * j / float(k)
            a = (K.lire(c, tete)[0] / K.largeur) * 2.0 - 1.0
            p = lambda h: K.lire(c, h)
            b = max(-1.0, min(1.0, p(0.6 * K.hauteur)[1] / Dh))
            sr, dr = sc + r * a * 0.95, dc + r * b * math.sqrt(max(0.02, 1.0 - 0.9 * a * a))
            vert = max(0.05, Z - tete - e["z"])
            biais = math.hypot(vert, s0 + p(tete)[0] - sr)
            if l <= tete:
                s, d = p(haut + l)
                s, z = s0 + s, Z - l
            elif l <= tete + biais:
                q = (l - tete) / biais
                s, d = p(haut + l)
                s, d, z = s0 + p(tete)[0] * (1.0 - q) + (sr - s0) * q, d * (1.0 - q * q) + dr * q * q, Z - tete - vert * q
            else:
                x = l - tete - biais
                q = _doux(x / 0.7)
                s, d, z = sr + r * a * 1.2 * q, dr + (0.8 * p(haut + l)[1] - dr) * q, e["z"] - x
                bas = _au_sol(sol, s) + SOL
                if z < bas:
                    d, z = d + min(0.6, bas - z), bas
            l_.append(G.placer(s, d) + (z,))
            t_.append((K.U[c], l))
        lignes.append(l_)
        uv.append(t_)
    toile.grille(lignes, uv)


def _corde(G, retenus):
    """Les cordes et leurs patères."""
    m = Maille("corde")
    for e in retenus.values():
        e["tour"], e["longueur"] = EM.dessiner(m, e["coupe"], e["ancre"], e["z"])
        a, b = G.placer(e["sa"], e["mur"]), G.placer(e["sa"], e["mur"] + 1.0)
        EM.patere(m, a, (b[0] - a[0], b[1] - a[1]), e["z"])
    return m


def _haut_du_drape(G, C, K, s0, fils, libres, v, toile, doublure, bas, corde=None):
    """Rideau qui traîne : le haut du tissu, jusqu'à une cinquantaine de centimètres du sol. La suite est mise de côté pour la simulation."""
    n, L = len(K.U), [f[1] for f in fils]
    trop = max(l - b for l, b in zip(L, libres))
    a = max(0.0, min(min(libres) - min(0.75, 0.42 + 0.5 * trop), 0.6 * min(L)))
    if corde is not None:
        a = min(REGLES_TETE[v["tete"]][0] + 0.02, 0.5 * min(L))
        corde.sous_tete -= a
    Z = [C.rail(s0 + K.lire(c, 0.0)[0]) - fils[c][0] for c in range(n)]

    def place(c, l, recul=0.0):
        s, d = _derriere(K, c, fils[c][0] + l, recul)
        x, y = G.placer(s0 + s, d)
        return x, y, Z[c] - l
    N = [h for h in K.h if h < a - 0.04] + [a]
    toile.grille([[place(c, l) for c in range(n)] for l in N], [[(u, l) for u in K.U] for l in N])
    b = {"K": K, "bande": rideau_chute.Bande(place, a, L, K.U, K.n), "trop": trop, "toile": len(toile.V) - n}
    if int(v["doublure"]):
        R = [l for l in N if l > REGLES_TETE[v["tete"]][0] + 0.02] or N[-1:]
        reculs = [recul_doublure(K, fils[n // 2][0] + l) for l in R]
        doublure.grille([[place(c, l, e) for c in range(n)] for l, e in zip(R, reculs)], [[(u, l) for u in K.U] for l in R], envers=True)
        b["doublure"] = len(doublure.V) - n
    bas.append(b)


def _poser_au_sol(G, sol, v, bas, toile, doublure, avance, corde=None, au_mur=0.0):
    """Simule ensemble le bas des vantaux, puis l'ajoute au tissu."""
    fond = min(min(min(d) for d in b["K"].D) for b in bas) - 0.02         # un mur juste derrière les plis
    fond = min(fond, au_mur)

    droite = len(G.P) == 2 and len(sol) == 1
    a0, b0 = G.placer(0.0, fond), G.placer(0.0, 1.0 + fond)
    mur = (a0[0], a0[1], 0.0, b0[0] - a0[0], b0[1] - a0[1], 0.0)

    def deux_plans(monte):
        return [(0.0, 0.0, sol[0][1] - monte, 0.0, 0.0, 1.0), mur]

    def obstacle(x, y, z, monte):
        if droite:                                                        # le cas courant : deux plans, sans projeter chaque point
            return deux_plans(monte)
        s, _e = G.projeter(x, y)
        a, b = G.placer(s, 0.0), G.placer(s, 1.0)
        nx, ny = b[0] - a[0], b[1] - a[1]
        return [(x, y, _au_sol(sol, s) - monte, 0.0, 0.0, 1.0), (a[0] + nx * fond, a[1] + ny * fond, z, nx, ny, 0.0)]

    def deux_plans_natifs(moteur, monte):
        for p in deux_plans(monte):
            moteur.Plan(*p)
    courbe = None if droite else natif.moteur("MurTissu", 1)              # plugin/Formes.cs : obstacle(), en C#
    if courbe is not None:
        courbe.Regler(natif.reels([c for p in G.P for c in p]), natif.reels(G.S), natif.reels([c for p in G.T for c in p]),
                      natif.reels([float(c) for p in sol for c in p[:2]]), float(fond))

    def mur_natif(moteur, monte):
        courbe.Monte = monte
        moteur.Obstacle(courbe)
    obstacle.natif = deux_plans_natifs if droite else mur_natif if courbe is not None else None
    m, q = G.placer(G.longueur / 2.0), G.placer(G.longueur / 2.0, 1.0)
    lus = rideau_chute.tomber([b["bande"] for b in bas], obstacle, max(b["trop"] for b in bas), v["tissu"], v["finesse"], avance, (q[0] - m[0], q[1] - m[1]), corde)
    pas, par_pli = {"leger": (0.045, 9), "normal": (0.028, 14), "fin": (0.018, 24)}[v["finesse"]]
    for b, lire in zip(bas, lus):
        B = b["bande"]
        haut = max(B.L) - B.a
        o = min(REGLES_TISSU[v["tissu"]][4], 0.25 * haut) / haut
        k = int(math.ceil(haut * (1.0 - o) / pas))
        garde = B.fils(par_pli * B.plis)
        T = [(1.0 - o) * i / float(k) for i in range(k)] + [1.0 - o - 0.004 / haut, 1.0 - o, 1.0 - o + 0.004 / haut]
        k = max(1, int(round(haut * o / pas)))
        T += [1.0 - o + o * i / float(k) for i in range(1, k + 1)]
        P = lire(T)

        def reculer(P, e, garde):
            """Les mêmes points, e derrière le tissu (e : par rang), jamais sous le sol."""
            out, w = [], len(P[0])
            for j, r in enumerate(P):
                if not e[j]:
                    out.append(list(r))
                    continue
                l = []
                for c in range(w):
                    p, q = r[max(0, c - 1)], r[min(w - 1, c + 1)]
                    h, g = P[max(0, j - 1)][c], P[min(len(P) - 1, j + 1)][c]
                    u, t = [q[i] - p[i] for i in range(3)], [g[i] - h[i] for i in range(3)]
                    m = [u[1] * t[2] - u[2] * t[1], u[2] * t[0] - u[0] * t[2], u[0] * t[1] - u[1] * t[0]]
                    q = e[j] / (math.sqrt(m[0] ** 2 + m[1] ** 2 + m[2] ** 2) or 1.0)
                    x, y, z = [r[c][i] + q * m[i] for i in range(3)]
                    l.append((x, y, max(z, _au_sol(sol, G.projeter(x, y)[0]) + garde)))
                out.append(l)
            return out
        couture = [0.0018 if abs(t - (1.0 - o)) < 1e-9 else 1e-9 if t else 0.0 for t in T]
        uv = [[(u, B.a + (B.L[c] - B.a) * t) for c, u in enumerate(B.U)] for t in T]
        toile.suite(b["toile"], len(B.U), garde, reculer(P, couture, SOL)[1:], uv[1:])
        if int(v["doublure"]):
            j = [i for i, t in enumerate(T) if i and t * haut < haut - 0.025]
            r0 = recul_doublure(b["K"], B.a)
            e = [r0 + (0.0025 - r0) * min(1.0, T[i] * haut / 0.2) for i in range(len(T))]
            Q = reculer(P, e, 0.001)
            doublure.suite(b["doublure"], len(B.U), garde, [Q[i] for i in j], [uv[i] for i in j], envers=True)


def _rayon(K, h):
    """Plus petit rayon des plis à la hauteur h."""
    P = [K.lire(c, h) for c in range(len(K.U))]
    r = 1.0
    for a, b, c in zip(P, P[1:], P[2:]):
        u, w = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        t = abs(math.atan2(u[0] * w[1] - u[1] * w[0], u[0] * w[0] + u[1] * w[1]))
        if t > 1e-3:
            r = min(r, 0.5 * (math.hypot(*u) + math.hypot(*w)) / t)
    return r


def recul_doublure(K, h):
    """Distance de la doublure derrière le tissu à la hauteur h : 6 mm, moins là où les plis sont serrés ; 1 mm au moins, quitte à ce
    qu'elle touche le tissu dans l'arête d'une pince."""
    P, e = [K.lire(c, h) for c in range(len(K.U))], min(0.006, 0.42 * _rayon(K, h))
    for _i in range(10):
        T = P + _decale(P, e)[::-1]
        if not _traverses([p[0] for p in T], [p[1] for p in T], 1):
            return e
        e *= 0.65
        if e < 0.001:
            break
    return 0.001


def _percer(C, F, s0, fils, L):
    """Trous de la surface : la rangée la plus proche vient au bord du trou, les faces dedans ne sont pas faites. Là où le bord passe
    d'une rangée à l'autre, il coupe une face en biais : on n'en garde que le triangle qui est dehors. Rend les rangées et, par face, ce que
    « garde » attend dans Maille.grille."""
    R, n = len(L), len(L[0])
    L = [list(l) for l in L]
    place = []
    for c in range(n):
        z0 = C.rail(s0 + F.lire(c, 0.0)[0]) - fils[c][0]
        s = s0 + F.lire(c, fils[c][0] + 0.5 * fils[c][1])[0]
        for bas, haut in C.trous(s):
            for bord in (z0 - haut, z0 - bas):
                j = min(range(1, R - 1), key=lambda j: abs(L[j][c] - bord))
                L[j][c] = min(max(bord, L[j - 1][c]), L[j + 1][c])
        place.append([(s0 + F.lire(c, fils[c][0] + L[j][c])[0], z0 - L[j][c]) for j in range(R)])
    vides = []
    for j in range(R - 1):
        rang = []
        for c in range(n - 1):
            q = (place[c][j], place[c][j + 1], place[c + 1][j + 1], place[c + 1][j])

            def dedans(*k):
                s, z = sum(q[i][0] for i in k) / len(k), sum(q[i][1] for i in k) / len(k)
                return any(a < z < b for a, b in C.trous(s))
            g = 0 if dedans(0, 1, 2, 3) else 1
            for i in range(4):
                a, b = (i, (i + 1) % 4, (i + 2) % 4), ((i + 2) % 4, (i + 3) % 4, i)
                if dedans(*b) and not dedans(*a) and not dedans(a[1]) and dedans(b[1]):
                    g = a
            rang.append(g)
        vides.append(rang)
    return L, vides


# ----------------------------------------------------------------------------
# Tringle, anneaux
# ----------------------------------------------------------------------------
def axe(C, v):
    """Hauteur de l'axe de la tringle au-dessus du haut du tissu (négatif : la tringle est dans le tissu)."""
    r = v["diametre"] / 2.0
    if v["tete"] == "oeillets":
        return -0.045
    if v["tete"] == "passe":
        return -0.035 - r
    return {"ronde": 2.0 * r + 0.014, "rail": 0.012, "encastre": 0.012}.get(v["tringle"], 0.0)


def _parcours(G, C, v, depasse):
    """Points (s, z) de la tringle, dépassements compris."""
    P, dz = C.porte, axe(C, v)
    s = [P[0][0] - depasse] + [p[0] for p in P]
    if not G.droite:
        s += [x for x in G.S if P[0][0] < x < P[-1][0]]
    s = sorted(s + [P[-1][0] + depasse])
    s = [x for i, x in enumerate(s) if i == 0 or x - s[i - 1] > 0.004]
    fin = [s[0]]
    for i in range(1, len(s) - 1):                 # plan et élévation droits : un seul morceau
        a, b, c = fin[-1], s[i], s[i + 1]
        pa, pb, pc = [G.placer(x) + (C.rail(x),) for x in (a, b, c)]
        u, w = [pb[k] - pa[k] for k in range(3)], [pc[k] - pa[k] for k in range(3)]
        n = math.sqrt(sum(x * x for x in w)) or 1.0
        t = sum(x * y for x, y in zip(u, w)) / (n * n)
        if math.sqrt(sum((x - t * y) ** 2 for x, y in zip(u, w))) > 0.0006:
            fin.append(b)
    return [(x, C.rail(x) + dz) for x in fin + [s[-1]]]


def _balayer(m, G, P, profil, bouts=True):
    """Profil fermé [(devant, haut)] le long de P [(s, z)] : la face avant du profil reste vers la pièce."""
    lignes = []
    for i, (s, z) in enumerate(P):
        tour = []
        for a, b in profil:
            x, y = G.placer(s, a)
            tour.append((x, y, z + b))
        lignes.append(tour)
    m.grille(lignes, ferme=True)
    if bouts:
        k = len(profil)
        for l, envers in ((lignes[0], False), (lignes[-1], True)):
            n0 = len(m.V)
            m.V.extend(l)
            m.UV.extend([(0.0, 0.0)] * k)
            for i in range(1, k // 2):             # bouchon en quadrilatères, par bandes
                f = (n0 + i - 1, n0 + i, n0 + k - 1 - i, n0 + (k - i) % k)
                f = f if len(set(f)) == 4 else tuple(q for w, q in enumerate(f) if q not in f[:w])
                m.F.append(tuple(reversed(f)) if envers else f)


def _cercle(r, n):
    return [(r * math.cos(2.0 * PI * (i + 0.5) / n), r * math.sin(2.0 * PI * (i + 0.5) / n)) for i in range(n)]


def _tringle(G, C, v):
    if v["tringle"] == "aucune":
        return None
    m = Maille("tringle")
    if v["tringle"] == "ronde":
        r, P = v["diametre"] / 2.0, _parcours(G, C, v, v["depasse"])
        _balayer(m, G, P, _cercle(r, 12))
        for bout, sens in ((P[0], -1.0), (P[-1], 1.0)):            # embout : une bague, puis une boule un peu aplatie
            R = 1.75 * r
            prof = [(0.0, 1.0), (0.0, 1.35), (0.6, 1.35), (0.6, 0.95)]
            prof += [(0.75 + 0.92 * 1.75 * (1.0 - math.cos(a)), max(0.02, 1.75 * math.sin(a))) for a in [PI * (0.2 + 0.8 * i / 7.0) for i in range(8)]]
            lignes = []
            for x, rr in prof:
                t = []
                for a, b in _cercle(rr * r, 12):
                    px, py = G.placer(bout[0] + sens * x * r, a)
                    t.append((px, py, bout[1] + b))
                lignes.append(t)
            m.grille(lignes, ferme=True, envers=sens < 0)
        return m
    # rails : un profil en C, ouvert dessous
    l, h, e, f = (0.016, 0.018, 0.0022, 0.0045) if v["tringle"] == "rail" else (0.015, 0.016, 0.0020, 0.0045)
    b = -0.012 + 0.004
    prof = [(-l / 2, b + h), (l / 2, b + h), (l / 2, b), (f / 2, b), (f / 2, b + e), (l / 2 - e, b + e), (l / 2 - e, b + h - e),
            (-l / 2 + e, b + h - e), (-l / 2 + e, b + e), (-f / 2, b + e), (-f / 2, b), (-l / 2, b)]
    if v["tringle"] == "encastre":                 # collerette au ras du plafond
        prof = prof[:2] + [(l / 2, b + e), (l / 2 + 0.008, b + e), (l / 2 + 0.008, b)] + prof[3:11] + [(-l / 2 - 0.008, b), (-l / 2 - 0.008, b + e), (-l / 2, b + e)]
    prof = list(reversed(prof))
    P = _parcours(G, C, v, 0.02)
    lignes = []
    for s, z in P:
        lignes.append([G.placer(s, a) + (z + q,) for a, q in prof])
    m.grille(lignes, ferme=True)
    return m


def _accrocher(G, C, v, accroches):
    """Anneaux d'une tringle, œillets du tissu, ou glisseurs d'un rail."""
    m = Maille("tringle")
    tete, tr = v["tete"], v["tringle"]
    if tete == "passe" or (tr == "aucune" and tete != "oeillets"):
        return None
    r, dz = v["diametre"] / 2.0, axe(C, v)

    def tore(s, d, z, R, q, tourne=(1.0, 0.0), n=12, k=6):
        """Anneau de rayon R et de section q, dans le plan perpendiculaire à « tourne » (s, d)."""
        lignes = []
        for i in range(n):
            a = 2.0 * PI * i / n
            l = []
            for j in range(k):
                b = 2.0 * PI * j / k
                rr, e = R + q * math.cos(b), q * math.sin(b)
                x, y = G.placer(s + e * tourne[0] - rr * math.cos(a) * tourne[1], d + e * tourne[1] + rr * math.cos(a) * tourne[0])
                l.append((x, y, z + rr * math.sin(a)))
            lignes.append(l)
        m.grille(lignes + lignes[:1], ferme=True, envers=True)
    n = {"leger": 8, "normal": 12, "fin": 18}[v["finesse"]]
    porte = (C.porte[0][0] - 0.001, C.porte[-1][0] + 0.001)
    for s, d, K, c in accroches:
        if not porte[0] <= s <= porte[1]:
            continue                               # tissu pendu à un bord oblique, hors de la tringle
        z = C.rail(s)
        if tete == "oeillets":
            a, b = K.lire(max(0, c - 1), 0.045), K.lire(min(len(K.U) - 1, c + 1), 0.045)
            t = (b[0] - a[0], b[1] - a[1])
            q = math.hypot(*t) or 1.0
            p = K.lire(c, 0.045)
            tore(s + p[0] - K.lire(c, 0.0)[0], p[1], z + dz, r + 0.007, 0.0035, (-t[1] / q, t[0] / q), n, 6)
        elif tr == "ronde":
            R = r + 0.0065
            tore(s, 0.0, z + dz + r - R + 0.0022, R, 0.0022, (1.0, 0.0), n, 5)
            _patte(m, G, s, d, z + dz - 2.0 * R + r, z - 0.012)
        else:
            _patte(m, G, s, d, z + dz - 0.006, z - 0.010)
    return m


def _patte(m, G, s, d, haut, bas):
    """Petit crochet : de la tringle (d = 0) à la tête du rideau."""
    l = []
    for z, dd in ((haut + 0.004, 0.0), ((haut + bas) / 2.0, 0.25 * d), (bas, 0.6 * d)):
        l.append([G.placer(s + a, dd + b) + (z,) for a, b in ((-0.0025, -0.0012), (-0.0025, 0.0012), (0.0025, 0.0012), (0.0025, -0.0012))])
    m.grille(l, ferme=True, envers=True)


def _fourreau(G, C, v, res):
    """Passe-tringle : le dos du fourreau, derrière la tringle. Le devant est le rideau lui-même."""
    if v["tete"] != "passe":
        return None
    m, r = Maille("tissu"), v["diametre"] / 2.0
    for K, va in zip(res["coupes"], res["vantaux"]):
        l = []
        for h, e in ((0.030, 0.0), (0.036, 0.75), (0.035 + r, 1.0), (0.034 + 2.0 * r, 0.75), (0.042 + 2.0 * r, 0.0)):
            t = []
            for c in range(len(K.U)):
                s, d = K.lire(c, h)
                x, y = G.placer(va["s0"] + s, d * (1.0 - e) + e * (0.35 * d - 2.0 * r - 0.012) - 0.003)
                t.append((x, y, C.rail(va["s0"] + s) - h))
            l.append(t)
        m.grille(l, [[(u, h) for u in K.U] for h in (0.0, 0.01, 0.02, 0.03, 0.04)])
    return m


# ----------------------------------------------------------------------------
# Ce que la simulation prendra (étape suivante)
# ----------------------------------------------------------------------------
def patron(res, rang=0):
    """Un vantau prêt pour rhino/tissu.py : {"u": places des fils, "longueurs", "tenues": colonnes accrochées, "sol"}. u et longueurs
    sont les mesures du tissu à plat, le surplus au sol compris : la forme de départ est la maille « tissu »."""
    K = res["coupes"][rang]
    return {"u": list(K.U), "longueurs": [f[1] for f in res["fils"][rang]], "tenues": K.pinces(), "sol": list(res["sol"])}


def _cm(x):
    t = ("%.1f" % (x * 100.0)).rstrip("0").rstrip(".") or "0"
    return u"%s cm" % t.replace(".", ",")


def au_sol(res):
    """Phrase sur le bas du rideau."""
    if res["surplus"] > 0.004:
        return u"Il traîne : %s de tissu au sol" % _cm(res["surplus"])
    if res["garde_sol"] <= 0.004:
        return u"Il affleure le sol"
    return u"Il est suspendu à %s du sol" % _cm(res["garde_sol"])


def annonce(res):
    m = lambda x: (u"%.2f" % x).replace(".", ",")
    tours = [va["embrasse"]["tour"] for va in res["vantaux"] if va.get("embrasse") and not res.get("esquisse")]      # l'aperçu n'a fait qu'esquisser le serrage
    return u"%d plis de %s ; tissu à plat : %s × %s m, ourlets en plus" % (res["plis"], _cm(res["profondeur"]), m(res["tissu"]), m(res["hauteur"])) + (
        u" ; serré à %s de tour" % u" et ".join(u"%.0f cm" % (100 * t) for t in tours) if tours else u"")


def contraindre(v, change=""):
    """Réglages remis d'accord : un tissu apporte ses plis, des œillets demandent une tringle."""
    v = dict(v)
    if change == "tissu":
        v["profondeur"], v["irregularite"] = REGLES_TISSU[v["tissu"]][:2]
        v["teinte"] = ""
    if v["tete"] in SUR_TRINGLE and v["tringle"] in ("rail", "encastre"):
        if change == "tringle":
            v["tete"] = "vague"                    # un rail ne traverse pas le tissu
        else:
            v["tringle"] = "ronde"
    return v


def sans_effet(v):
    s = set()
    if v.get("attache") != "oui":
        s.update(("corde", "rail_g", "rail_d"))
    elif int(v.get("vantaux", 2)) == 1:
        s.add("rail_d" if v.get("cote") == "gauche" else "rail_g")
    if v.get("tringle") == "aucune" and v.get("tete") != "oeillets":
        s.update(("rail_g", "rail_d"))
    if int(v.get("vantaux", 2)) == 2:
        s.add("cote")
    if v.get("tringle") != "ronde":
        s.update(("diametre", "depasse"))
        if v.get("tete") in SUR_TRINGLE:
            s.discard("diametre")
    if v.get("tringle") == "aucune" and v.get("tete") != "oeillets":
        s.add("metal")
    return s
