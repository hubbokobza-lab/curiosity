# -*- coding: utf-8 -*-
"""Îlot de cuisine d'après n'importe quelle courbe. Python pur, en mètres (la pose est dans gdl_cuisine.py).

Courbe fermée : le contour du plan de travail. Courbe ouverte : l'axe de l'îlot, avec une largeur.

Le principe : chaque épaisseur (façade, caisson, plinthe) est comprise entre deux contours décalés vers l'intérieur du
même tracé, la face des meubles, et chaque pièce est la portion de cette bande entre deux coupes. Deux voisines partagent
leur coupe : elles ne se croisent pas, et rien ne sort du plan de travail. Un décalage retire de lui-même ce qui
disparaît (petit rayon, pointe) ; les coupes suivent, parce que chaque point d'un contour décalé se souvient de son
abscisse sur la face.

    I = composer(forme, r, options)      forme : {"ferme": 1, "morceaux": [["d" ou "c", [(x, y), ...]], ...]}
    I["contour"], I["pieces"], I["trous"], I["avis"] ...   ; Refus(message) si la forme est impossible"""
from __future__ import division
import json
import math
import cuisine_facades as CF
import cuisine_hottes as CH

RANGEMENTS = [("tous", u"De tous les côtés"), ("devant", u"Devant seulement"), ("deux", u"Devant et derrière"), ("aucun", u"Aucun : panneaux pleins")]
REPAS = [("derriere", u"Derrière"), ("bouts", u"Aux bouts"), ("aucun", u"Aucun")]
SUR = [("plaques", u"Plaques de cuisson"), ("evier", u"Évier"), ("deux", u"Plaques et évier"), ("aucun", u"Rien")]

LARGE_MINI = 0.40         # largeur d'îlot sous laquelle il n'y a plus de meuble à faire
PAS = 0.60                # largeur visée d'un meuble
PROF_MINI = 0.30          # profondeur utile d'un meuble qui s'ouvre
RAYON_MINI = 0.45         # façade ouvrante la plus serrée
COIN = math.radians(20.0)
FLECHE, TOUR = 0.0005, math.radians(6.0)      # finesse des courbes : flèche, et virage d'une facette à l'autre
CAISSE = 0.018


class Refus(Exception):
    """L'îlot ne peut pas se faire sur cette courbe."""


# ----------------------------------------------------------------------------
# Polygones
# ----------------------------------------------------------------------------
def aire(P):
    return 0.5 * sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P)))


def _dist(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _unit(a, b):
    l = _dist(a, b)
    return (b[0] - a[0]) / l, (b[1] - a[1]) / l


def _vir(u, v):
    return math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])


def dedans(p, P):
    x, y, r = p[0], p[1], False
    for i in range(len(P)):
        a, b = P[i - 1], P[i]
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            r = not r
    return r


def au_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    q = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / q)) if q > 0 else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def au_bord(p, P):
    return min(au_segment(p, P[i - 1], P[i]) for i in range(len(P)))


def croise(a, b, c, d):
    """Paramètres (t, u) du croisement franc de ab et cd, ou None."""
    if max(a[0], b[0]) < min(c[0], d[0]) or max(c[0], d[0]) < min(a[0], b[0]) \
            or max(a[1], b[1]) < min(c[1], d[1]) or max(c[1], d[1]) < min(a[1], b[1]):
        return None
    rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    q = rx * sy - ry * sx
    if abs(q) < 1e-15:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / q
    u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / q
    return (t, u) if 0.0 < t < 1.0 and 0.0 < u < 1.0 else None


def simple(P):
    n = len(P)
    for i in range(n):
        for j in range(i + 2, n):
            if (j + 1) % n != i and croise(P[i], P[(i + 1) % n], P[j], P[(j + 1) % n]):
                return False
    return True


def _se_touchent(A, B):
    """Deux polygones se recouvrent-ils ? Un contact de bord à bord ne compte pas."""
    if max(p[0] for p in A) < min(p[0] for p in B) or max(p[0] for p in B) < min(p[0] for p in A) \
            or max(p[1] for p in A) < min(p[1] for p in B) or max(p[1] for p in B) < min(p[1] for p in A):
        return False
    def serre(P):
        c = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P))
        return [(c[0] + (p[0] - c[0]) * 0.97, c[1] + (p[1] - c[1]) * 0.97) for p in P]
    A, B = serre(A), serre(B)
    return any(croise(A[i - 1], A[i], B[j - 1], B[j]) for i in range(len(A)) for j in range(len(B))) \
        or dedans(A[0], B) or dedans(B[0], A)


def alleger(P):
    """Points d'une courbe relevée serré, réduits à ce qu'il faut : flèche d'un demi-millimètre, six degrés par facette."""
    out, i, n = [P[0]], 0, len(P)
    while i < n - 1:
        j = i + 1
        while j + 1 < n:
            k = j + 1
            tour = sum(abs(_vir(_unit(P[q - 1], P[q]), _unit(P[q], P[q + 1]))) for q in range(i + 1, k))
            if tour > TOUR or max(au_segment(P[q], P[i], P[k]) for q in range(i + 1, k)) > FLECHE:
                break
            j = k
        out.append(P[j])
        i = j
    return out


# ----------------------------------------------------------------------------
# Contour décalé
# ----------------------------------------------------------------------------
def decaler(P, D, plats=()):
    """Décale chaque côté d'un polygone direct de D[i] vers l'intérieur (négatif : vers l'extérieur), à arêtes vives.
    plats : sommets d'un axe parcouru aller et retour, où le bout est droit. Rend les boucles [[(x, y, sommet, côté)]] :
    le rang du sommet d'origine le plus proche, et celui du côté d'où vient l'arête qui suit (None : bout droit)."""
    for essai in range(4):                 # une symétrie exacte fait passer un croisement par un sommet : on l'écarte
        L = _decaler(P, [d * (1.0 + 3e-6 * essai) + 1.3e-7 * essai for d in D], plats)
        if L is not None:
            return L
    return []


def _decaler(P, D, plats):
    n = len(P)
    U = [_unit(P[i], P[(i + 1) % n]) for i in range(n)]
    V = []                                 # (point, sommet d'origine)
    E = []                                 # (rang de départ dans V, côté d'origine ou None)
    premiers = []
    for i in range(n):
        u, v, a, b, p = U[i - 1], U[i], D[i - 1], D[i], P[i]
        A = (p[0] - u[1] * a, p[1] + u[0] * a)
        B = (p[0] - v[1] * b, p[1] + v[0] * b)
        t = _vir(u, v)
        if i in plats:
            pts = [A, B]
        elif abs(t) < 1e-6:
            pts = [A] if abs(a - b) < 1e-9 else [A, B]
        else:
            q = u[0] * v[1] - u[1] * v[0]
            k = ((B[0] - A[0]) * v[1] - (B[1] - A[1]) * v[0]) / q
            M = (A[0] + u[0] * k, A[1] + u[1] * k)
            if abs(t) > math.radians(120.0) and t * a < 0:         # pointe retournée : un pan coupé à la même distance
                w = abs(a) * math.tan((abs(t)) / 4.0)
                pts = [(A[0] + u[0] * w, A[1] + u[1] * w), (B[0] - v[0] * w, B[1] - v[1] * w)]
            elif t * a > 0 and max(abs((M[0] - A[0]) * u[0] + (M[1] - A[1]) * u[1]), abs((M[0] - B[0]) * v[0] + (M[1] - B[1]) * v[1])) \
                    > 0.5 * min(_dist(P[i - 1], p), _dist(p, P[(i + 1) % n])):
                pts = [A, B]               # un côté voisin va disparaître : on laisse filer, le tri retire le trop
            else:
                pts = [M]
        premiers.append(len(V))
        for j, q in enumerate(pts):
            V.append((q, i))
            E.append(i if j == len(pts) - 1 else None)
    m = len(V)
    rang = list(range(m))                  # sommets confondus réunis
    for i in range(m):
        j = (i + 1) % m
        if _dist(V[i][0], V[j][0]) < 1e-7 and j:
            rang[j] = rang[i]
    coupes = [[] for _ in range(m)]
    X = []
    for i in range(m):
        a, b = V[i][0], V[(i + 1) % m][0]
        if rang[i] == rang[(i + 1) % m]:
            continue
        for j in range(i + 1, m):
            c, d = V[j][0], V[(j + 1) % m][0]
            if rang[j] == rang[(j + 1) % m] or rang[j] == rang[(i + 1) % m] or rang[(j + 1) % m] == rang[i]:
                continue
            z = croise(a, b, c, d)
            if z:
                if min(z[0], 1 - z[0]) * _dist(a, b) < 1e-8 or min(z[1], 1 - z[1]) * _dist(c, d) < 1e-8:
                    return None
                x = (a[0] + (b[0] - a[0]) * z[0], a[1] + (b[1] - a[1]) * z[0])
                X.append((x, i, j))
                coupes[i].append((z[0], m + len(X) - 1))
                coupes[j].append((z[1], m + len(X) - 1))
    suite = {}
    eps = 1e-10
    for i in range(m):
        k = (i + 1) % m
        if rang[i] == rang[k]:
            continue
        noeuds = [(0.0, rang[i])] + sorted(coupes[i]) + [(1.0, rang[k])]
        a, b = V[i][0], V[k][0]
        o = E[i]
        if o is not None and (b[0] - a[0]) * U[o][0] + (b[1] - a[1]) * U[o][1] <= 0:
            continue                       # côté retourné : il a disparu
        for (t0, n0), (t1, n1) in zip(noeuds, noeuds[1:]):
            t = (t0 + t1) / 2.0
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if o is None and V[i][1] in plats:
                loin = True
            else:
                loin = all(abs(D[j]) < 1e-12 or au_segment(p, P[j], P[(j + 1) % n]) >= abs(D[j]) - eps for j in range(n))
                if loin and not plats:
                    loin = dedans(p, P) == (max(D) > 0)
            if loin:
                if n0 in suite:
                    return None
                suite[n0] = (n1, i)
    boucles = []
    while suite:
        n0 = min(suite)
        B, x = [], n0
        while x in suite:
            y, i = suite.pop(x)
            if x < m:
                B.append((V[x][0], V[x][1], E[i]))
            else:                          # croisement : le sommet disparu du milieu
                q, i0, j0 = X[x - m]
                de, a_ = (j0, i0) if i == i0 else (i0, j0)       # côté d'arrivée, côté de départ
                s0, s1 = V[de][1] + 1, V[a_][1]
                s = (s0 + ((s1 - s0) % n) // 2) % n
                B.append((q, s, E[i]))
            x = y
        if x != n0:
            return None
        if len(B) > 2 and abs(aire([b[0] for b in B])) > 1e-6:
            boucles.append([(b[0][0], b[0][1], b[1], b[2]) for b in B])
    return sorted(boucles, key=lambda B: -abs(aire(B)))


# ----------------------------------------------------------------------------
# De la courbe au contour de l'îlot
# ----------------------------------------------------------------------------
def _suite(forme):
    """Sommets et genre de chaque côté d'une forme ; les côtés d'un millimètre sont oubliés."""
    P, G = [], []
    for genre, Q in forme["morceaux"]:
        for q in Q:
            q = (float(q[0]), float(q[1]))
            if P and _dist(P[-1], q) < 1e-3:
                continue
            if P:
                G.append(genre)
            P.append(q)
    if forme.get("ferme"):
        if len(P) > 1 and _dist(P[0], P[-1]) < 1e-3:
            P.pop()
        else:
            G.append("d")
    return P, G


def _courbes_en_polyligne(P, G, ferme):
    """Une polyligne serrée qui tourne doucement est une courbe."""
    n = len(G)
    out = list(G)
    for i in range(n):
        if G[i] == "d" and _dist(P[i], P[(i + 1) % len(P)]) < 0.4:
            t = []
            for a, b in ((i - 1, i), (i, i + 1)):
                if ferme or (a >= 0 and b < n):
                    a, b = a % n, b % n
                    t.append(abs(_vir(_unit(P[a], P[(a + 1) % len(P)]), _unit(P[b], P[(b + 1) % len(P)]))))
            if any(math.radians(1.0) < x < COIN for x in t) and all(x < COIN or x > math.radians(35) for x in t):
                out[i] = "c"
    return out


def contour(forme, largeur=1.0):
    """Contour direct du plan de travail : (sommets, genre de chaque côté, groupe ou None). Groupes d'une courbe ouverte :
    "devant" à droite du tracé, "derriere" à gauche, "bouts"."""
    P, G = _suite(forme)
    if forme.get("ferme"):
        if len(P) > 3 and not simple(P):
            raise Refus(u"le contour se recoupe lui-même : un îlot suit une courbe qui ne se croise pas")
        if len(P) < 3 or abs(aire(P)) < 0.05:
            raise Refus(u"la courbe est trop petite : il faut au moins %d cm de large" % round(LARGE_MINI * 100))
        G = _courbes_en_polyligne(P, G, True)
        if aire(P) < 0:
            P = P[::-1]
            G = [G[(len(G) - 2 - i) % len(G)] for i in range(len(G))]
        return P, G, None
    if len(P) < 2 or sum(_dist(a, b) for a, b in zip(P, P[1:])) < 0.6:
        raise Refus(u"la courbe est trop courte : il faut au moins 60 cm de long")
    if largeur < LARGE_MINI:
        raise Refus(u"l'îlot est trop étroit : il faut au moins %d cm de large" % round(LARGE_MINI * 100))
    if any(croise(P[i], P[i + 1], P[j], P[j + 1]) for i in range(len(P) - 1) for j in range(i + 2, len(P) - 1)):
        raise Refus(u"la courbe se recoupe elle-même")
    G = _courbes_en_polyligne(P, G, False)
    k = len(P)
    double = P + P[-2:0:-1]
    n = len(double)
    B = decaler(double, [-largeur / 2.0] * n, (0, k - 1))
    Q = [q[:2] for q in B[0]] if B else []
    trop = Refus(u"la courbe revient trop près d'elle-même pour un îlot de %d cm de large : réduisez la largeur, ou "
                 u"ouvrez la courbe" % round(largeur * 100))
    if len(B) != 1 or sum(1 for q in B[0] if q[3] is None) < 2 or aire(Q) <= 0 or not simple(Q):
        raise trop
    genres, groupes = [], []
    for q in B[0]:
        e = q[3]
        if e is None:
            genres.append("d")
            groupes.append("bouts" if q[2] in (0, k - 1) else "derriere")
        else:
            genres.append(G[e] if e < k - 1 else G[n - 1 - e])
            groupes.append("devant" if e < k - 1 else "derriere")
    return Q, genres, groupes


def _axe_principal(P, G):
    """Direction sortante du devant : celle du plus long côté droit, sinon la petite direction du contour ; vers le bas du
    plan à égalité."""
    n = len(P)
    bas = lambda v: -v[1] - 0.1 * v[0]
    longs, i = [], 0
    for i in range(n):
        if G[i] == "d":
            u, l, j = _unit(P[i], P[(i + 1) % n]), 0.0, i
            while G[j % n] == "d" and j < i + n and abs(_vir(u, _unit(P[j % n], P[(j + 1) % n]))) < 0.01:
                l += _dist(P[j % n], P[(j + 1) % n])
                j += 1
            longs.append((l, (u[1], -u[0])))
    env = max(max(p[0] for p in P) - min(p[0] for p in P), max(p[1] for p in P) - min(p[1] for p in P))
    if longs:
        m = max(l for l, _v in longs)
        if m > 0.3 * env:
            return max((v for l, v in longs if l > 0.98 * m), key=bas)
    a = aire(P)
    M = [0.0] * 5                          # moments du contour plein
    for i in range(n):
        (x0, y0), (x1, y1) = P[i - 1], P[i]
        q = x0 * y1 - x1 * y0
        M[0] += (x0 + x1) * q / 6.0
        M[1] += (y0 + y1) * q / 6.0
        M[2] += (x0 * x0 + x0 * x1 + x1 * x1) * q / 12.0
        M[3] += (y0 * y0 + y0 * y1 + y1 * y1) * q / 12.0
        M[4] += (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * q / 24.0
    gx, gy = M[0] / a, M[1] / a
    sx, sy, sxy = M[2] / a - gx * gx, M[3] / a - gy * gy, M[4] / a - gx * gy
    if math.hypot(sx - sy, 2 * sxy) < 0.04 * (sx + sy):
        return (0.0, -1.0)
    t = 0.5 * math.atan2(2 * sxy, sx - sy)
    v = (-math.sin(t), math.cos(t))
    return v if bas(v) > 0 else (-v[0], -v[1])


def _virages(P):
    n = len(P)
    U = [_unit(P[i], P[(i + 1) % n]) for i in range(n)]
    return U, [_vir(U[i - 1], U[i]) for i in range(n)]


def groupes(P, G, avant):
    """Groupe de chaque côté d'un contour fermé : "devant", "derriere" ou "bouts". Entre deux angles vifs, tout un côté va
    ensemble, sauf s'il fait presque le tour."""
    n = len(P)
    U, T = _virages(P)
    un = lambda x, y: (lambda c: "devant" if c > 0.6 else "derriere" if c < -0.6 else "bouts")(x * avant[0] + y * avant[1])
    seul = [un(u[1], -u[0]) for u in U]
    angles = [i for i in range(n) if abs(T[i]) > math.radians(35)]
    if len(angles) < 2:
        return seul, not angles
    out = [None] * n
    entier = True
    for a, b in zip(angles, angles[1:] + [angles[0] + n]):
        X = sum(_dist(P[i % n], P[(i + 1) % n]) * U[i % n][1] for i in range(a, b))
        Y = -sum(_dist(P[i % n], P[(i + 1) % n]) * U[i % n][0] for i in range(a, b))
        l = sum(_dist(P[i % n], P[(i + 1) % n]) for i in range(a, b))
        q = math.hypot(X, Y)
        for i in range(a, b):
            out[i % n] = un(X / q, Y / q) if q > 0.6 * l else seul[i % n]
        entier = entier and (q > 0.6 * l)
    return out, not entier


# ----------------------------------------------------------------------------
# Le corps : la face des meubles
# ----------------------------------------------------------------------------
class Corps(object):
    """Polygone direct de la face des meubles, avec le genre et le groupe de chaque côté, et ses contours décalés."""

    def __init__(self, P, G, Q):
        self.P, self.G, self.Q, self.n = P, G, Q, len(P)
        self.U, self.T = _virages(P)
        self.s = [0.0]
        for i in range(self.n):
            self.s.append(self.s[-1] + _dist(P[i], P[(i + 1) % self.n]))
        self.L = self.s[-1]
        self._anneaux = {}
        self.coins = [i for i in range(self.n) if abs(self.T[i]) > COIN
                      or (abs(self.T[i]) > math.radians(4.0) and "d" in (G[i - 1], G[i]))]
        N = []                              # normale rentrante à chaque sommet, moyenne sauf aux coins et contre une droite
        for i in range(self.n):
            u, v = self.U[i - 1], self.U[i]
            m = (u[0] + v[0], u[1] + v[1])
            l = math.hypot(*m) or 1.0
            N.append((-m[1] / l, m[0] / l))
        self.N = N

    def cote(self, s):
        """Rang du côté et place le long de ce côté, de 0 à 1."""
        s = s % self.L
        a, b = 0, self.n
        while b - a > 1:
            m = (a + b) // 2
            if self.s[m] <= s:
                a = m
            else:
                b = m
        return a, (s - self.s[a]) / (self.s[a + 1] - self.s[a])

    def point(self, s):
        i, t = self.cote(s)
        a, b = self.P[i], self.P[(i + 1) % self.n]
        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t

    def normale(self, s):
        """Normale rentrante, continue le long d'une courbe."""
        i, t = self.cote(s)
        j = (i + 1) % self.n
        droite = (-self.U[i][1], self.U[i][0])
        if self.G[i] == "d":
            return droite
        a = droite if i in self._raides() else self.N[i]
        b = droite if j in self._raides() else self.N[j]
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        l = math.hypot(x, y)
        return x / l, y / l

    def _raides(self):
        if not hasattr(self, "_r"):
            self._r = set(self.coins) | set(i for i in range(self.n) if self.G[i - 1] != self.G[i])
        return self._r

    def anneau(self, w):
        """Contour décalé de w vers l'intérieur : [(s, x, y, côté d'où vient l'arête qui suit)], dans l'ordre, s de la face."""
        k = round(w, 6)
        if k not in self._anneaux:
            if k <= 0:
                A = [(self.s[i], self.P[i][0], self.P[i][1], i) for i in range(self.n)]
            else:
                B = decaler(self.P, [k] * self.n)
                if len(B) != 1:
                    raise Refus(u"l'îlot est trop étroit par endroits")
                A = [(self.s[q[2]], q[0], q[1], q[3]) for q in B[0]]
                i = min(range(len(A)), key=lambda j: A[j][0])
                A = A[i:] + A[:i]
                if any(b[0] < a[0] for a, b in zip(A, A[1:])):
                    raise Refus(u"la forme est trop découpée")
            self._anneaux[k] = A
        return self._anneaux[k]

    def coupe(self, s, w):
        """Point de l'anneau w en face de l'abscisse s."""
        p = self.point(s)
        if w <= 0:
            if w == 0:
                return p
            n = self.normale(s)
            return p[0] + n[0] * w, p[1] + n[1] * w
        i, _t = self.cote(s)
        n = (-self.U[i][1], self.U[i][0])
        q = (p[0] + n[0] * w, p[1] + n[1] * w)
        A, s = self.anneau(w), s % self.L
        j = len(A) - 1
        while j >= 0 and A[j][0] > s + 1e-9:
            j -= 1
        if j >= 0 and abs(A[j][0] - s) < 1e-9:
            return A[j][1], A[j][2]
        a, b = A[j], A[(j + 1) % len(A)]
        if i != a[3]:                      # en face d'un côté qui a disparu : le sommet où il s'est effacé
            avant = a[3] is None or (i - a[3]) % self.n > self.n // 2
            return (a if avant else b)[1:3]
        dx, dy = b[1] - a[1], b[2] - a[2]
        t = max(0.0, min(1.0, ((q[0] - a[1]) * dx + (q[1] - a[2]) * dy) / (dx * dx + dy * dy)))
        return a[1] + dx * t, a[2] + dy * t

    def chaine(self, s0, s1, w):
        """[(s, (x, y))] de l'anneau w entre deux coupes."""
        out = [(s0, self.coupe(s0, w))]
        for tour in (0.0, self.L):
            for s, x, y, _e in self.anneau(w):
                if s0 + 1e-6 < s + tour < s1 - 1e-6 and _dist(out[-1][1], (x, y)) > 1e-6:
                    out.append((s + tour, (x, y)))
        fin = self.coupe(s1, w)
        while len(out) > 1 and _dist(out[-1][1], fin) < 1e-6:
            out.pop()
        if _dist(out[0][1], fin) < 1e-6 and len(out) == 1:
            return out                     # contre un angle, la bande finit en coin
        return out + [(s1, fin)]

    def bande(self, s0, s1, w0, w1, z0, z1):
        """Pièce comprise entre deux coupes, deux profondeurs et deux altitudes : (sommets, faces), volume
        fermé ; None au creux d'un angle, où elle disparaît."""
        A, B = self.chaine(s0, s1, w0), self.chaine(s0, s1, w1)
        n, m = len(A), len(B)
        if n < 2:
            return None
        S = [p + (z,) for z in (z0, z1) for _s, p in A + B]
        h = n + m
        F = [(0, n, h + n, h), (n - 1, h + n - 1, h + h - 1, h - 1)]        # les deux coupes
        F += [(i, h + i, h + i + 1, i + 1) for i in range(n - 1)]           # face avant
        F += [(n + i, n + i + 1, h + n + i + 1, h + n + i) for i in range(m - 1)]
        i = j = 0
        while i < n - 1 or j < m - 1:
            pas = min([abs(q[0] - p[0]) for q, p in zip(A[i + 1:i + 2] + B[j + 1:j + 2], (A[i:i + 1] if i < n - 1 else []) + B[j:j + 1])])
            if i < n - 1 and j < m - 1 and (abs(A[i + 1][0] - B[j + 1][0]) < 0.55 * pas or (i == n - 2 and j == m - 2)):
                f = (i, i + 1, n + j + 1, n + j)
                i, j = i + 1, j + 1
            elif j == m - 1 or (i < n - 1 and A[i + 1][0] < B[j + 1][0]):
                f = (i, i + 1, n + j)
                i += 1
            else:
                f = (i, n + j + 1, n + j)
                j += 1
            F += [f, tuple(h + q for q in reversed(f))]
        return S, [tuple(reversed(f)) for f in F]

    def virage(self, s0, s1):
        """Virage total et virage absolu de la face entre deux abscisses."""
        t = [self.T[i] for i in range(self.n) for k in (0.0, self.L) if s0 + 1e-6 < self.s[i] + k < s1 - 1e-6]
        return sum(t), sum(abs(x) for x in t)


def _corps(P, G, Q, r, repas):
    """La face des meubles : le contour en retrait du débord, et du débord d'assise du côté repas. Rend (Corps, assise
    réellement donnée, avis)."""
    avis = []
    deb = max(r["deb"], 0.004)
    a = r["assises"] if repas != "aucun" else 0.0
    avant = _axe_principal(P, G)
    lisse = False
    if Q is None:
        Q, lisse = groupes(P, G, avant)

    def reste(q, large):
        """Il reste de quoi faire des meubles : au moins cette largeur au plus large."""
        return q is not None and bool(decaler(q[0], [large / 2.0] * len(q[0])))

    def rentre(D):
        B = decaler(P, D)
        if not B:
            return None
        c = B[0]
        return [q[:2] for q in c], [G[q[3]] if q[3] is not None else "d" for q in c], [Q[q[3]] if q[3] is not None else "bouts" for q in c], len(B)
    base = rentre([deb] * len(P))
    if not reste(base, LARGE_MINI - 2 * deb - 0.02):
        raise Refus(u"la forme est trop étroite : il faut au moins %d cm de large" % round(LARGE_MINI * 100))
    corps, donne = base, 0.0
    if a > deb + 0.01:
        for essai in (a, 0.25, 0.20):
            if essai > a:
                continue
            if lisse:
                q = _dos_droit(base, avant, essai - deb, repas) or _dos_creuse(base, essai - deb, repas)
            else:
                q = rentre([essai if g == repas else deb for g in Q])
            if reste(q, 0.40):
                corps, donne = q, essai
                break
        if donne == 0.0:
            avis.append(u"Le côté repas ne tient pas : avec %d cm de débord, il ne resterait pas 40 cm de meubles" % round(min(a, 0.2) * 100))
        elif donne < a - 1e-6:
            avis.append(u"Débord du côté repas ramené à %d cm : au-delà, il ne resterait pas 40 cm de meubles" % round(donne * 100))
    if len(corps) > 3 and corps[3] > 1:
        avis.append(u"Une partie trop étroite de la courbe n'a que son plan de travail, sans meuble dessous")
    p, g, q = corps[:3]
    fond = max(r["rp"] + CF.PLINTHE, r.get("retrait", 0.0) + CF.E + CF.VIDE + CAISSE) + 0.004
    B = decaler(p, [fond] * len(p))
    if len(B) != 1:                         # un étranglement : on garde le plus grand morceau
        if not B:
            raise Refus(u"la forme est trop étroite : il faut au moins %d cm de large" % round(LARGE_MINI * 100))
        B2 = decaler([x[:2] for x in B[0]], [-fond] * len(B[0]))
        if len(B2) != 1 or any(not dedans(x, P) or au_bord(x, P) < 0.002 for x in B2[0]):
            raise Refus(u"la forme est trop étroite par endroits pour des meubles")
        src = [B[0][x[3]][3] if x[3] is not None else None for x in B2[0]]
        p, g, q = [x[:2] for x in B2[0]], ["d" if e is None else g[e] for e in src], ["bouts" if e is None else q[e] for e in src]
        avis.append(u"Une partie trop étroite de la courbe n'a que son plan de travail, sans meuble dessous")
    c = Corps(p, g, q)
    c.avant = avant
    return c, donne, avis


def _portion(p, g, q, repas):
    """Côtés du groupe repas d'un tour lisse : le plus long suivi, (premier, nombre) ou None."""
    n = len(p)
    if repas not in q or all(x == repas for x in q):
        return None
    best = None
    for i in range(n):
        if q[i] == repas and q[i - 1] != repas:
            k = 0
            while q[(i + k) % n] == repas:
                k += 1
            l = sum(_dist(p[(i + j) % n], p[(i + j + 1) % n]) for j in range(k))
            if best is None or l > best[0]:
                best = (l, i, k)
    return best


def _dos_droit(base, avant, a, repas):
    """Tour lisse et bombé du côté repas : les meubles s'arrêtent sur une ligne droite, le plan déborde en arc."""
    p, g, q = base[:3]
    b = _portion(p, g, q, repas)
    if b is None:
        return None
    n = len(p)
    _U, T = _virages(p)
    if any(T[(b[1] + j) % n] < -math.radians(1.0) for j in range(1, b[2])):
        return None
    if repas == "derriere":
        d = (-avant[0], -avant[1])
    else:
        x = (p[(b[1] + b[2]) % n][0] - p[b[1]][0], p[(b[1] + b[2]) % n][1] - p[b[1]][1])
        d = (-avant[1], avant[0])
        if x[1] * d[0] - x[0] * d[1] < 0:
            d = (-d[0], -d[1])
    h = [x[0] * d[0] + x[1] * d[1] for x in p]
    lim = max(h[(b[1] + j) % n] for j in range(b[2] + 1)) - a
    hors = [x > lim for x in h]
    monte = [i for i in range(n) if not hors[i - 1] and hors[i]]
    if len(monte) != 1:
        return None
    i0 = monte[0]
    k = 0
    while hors[(i0 + k) % n]:
        k += 1
    def sur(i, j):
        t = (lim - h[i]) / (h[j] - h[i])
        return p[i][0] + (p[j][0] - p[i][0]) * t, p[i][1] + (p[j][1] - p[i][1]) * t
    A, B = sur((i0 - 1) % n, i0), sur((i0 + k - 1) % n, (i0 + k) % n)
    P, G, Q = [A, B], ["d", g[(i0 + k - 1) % n]], [repas, q[(i0 + k - 1) % n]]
    for j in range(n - k):
        i = (i0 + k + j) % n
        P.append(p[i])
        G.append(g[i])
        Q.append(q[i])
    net = [i for i in range(len(P)) if _dist(P[i], P[(i + 1) % len(P)]) > 1e-4]
    P, G, Q = [P[i] for i in net], [G[i] for i in net], ["bouts" if Q[i] == repas and i != net[0] else Q[i] for i in net]
    return (P, G, Q, base[3]) if simple(P) else None


def _dos_creuse(base, a, repas):
    """Tour lisse et creux du côté repas : la face rentre progressivement, sans arête."""
    p, g, q = base[:3]
    b = _portion(p, g, q, repas)
    if b is None or b[0] < 0.9:
        return None
    n = len(p)
    U, _T = _virages(p)
    P, s = list(p), 0.0
    rampe = min(0.75, b[0] / 2.2)
    G = list(g)
    for j in range(b[2] + 1):
        i = (b[1] + j) % n
        t = min(1.0, min(s, b[0] - s) / rampe)
        k = a * t * t * (3 - 2 * t)
        m = (U[i - 1][0] + U[i][0], U[i - 1][1] + U[i][1])
        l = math.hypot(*m)
        P[i] = (p[i][0] - m[1] / l * k, p[i][1] + m[0] / l * k)
        if j < b[2]:
            G[i] = "c"
            s += _dist(p[i], p[(i + 1) % n])
    fin = decaler(P, [1e-5] * n)
    if not simple(P) or len(fin) != 1 or aire(P) < 0.5 * aire(p):
        return None
    return P, G, q, base[3]


# ----------------------------------------------------------------------------
# Découpage en meubles
# ----------------------------------------------------------------------------
def _decouper(c, r, ranges, seul=False):
    """Pièces de la face, bout à bout : [{"s0", "s1", "genre", "groupe"}]. genre : "angle" (pièce pleine autour d'un angle),
    "meuble" (à confirmer), "panneau" (côté sans rangement). seul : un seul appareil, au milieu d'un devant courbe, donc un nombre impair de meubles."""
    L = c.L
    ep = r.get("retrait", 0.0) + CF.E + CF.VIDE
    zones = []
    for i in c.coins:
        t = c.T[i]
        if t > 0:
            m = max(0.03, ep / math.tan((math.pi - t) / 2.0) + 0.004)
        else:
            m = max(0.05, CF.saillie(r) + 0.012)
        zones.append([c.s[i] - m, c.s[i] + m])
    # changements de courbe ou de groupe
    bornes = set()
    for i in range(c.n):
        if (c.G[i - 1], c.Q[i - 1]) != (c.G[i], c.Q[i]):
            bornes.add(c.s[i])
    zones.sort()
    fusion = []
    for z in zones:
        if fusion and z[0] < fusion[-1][1] + 0.12:
            fusion[-1][1] = max(fusion[-1][1], z[1])
        else:
            fusion.append(z)
    if len(fusion) > 1 and fusion[0][0] + L < fusion[-1][1] + 0.12:
        fusion[0][0] = fusion.pop()[0] - L
    if len(fusion) == 1 and fusion[0][1] - fusion[0][0] > L - 0.12:
        raise Refus(u"la forme est trop découpée : pas un côté assez long pour une façade")
    pieces = []
    if fusion:
        libres = [(a[1], b[0]) for a, b in zip(fusion, fusion[1:] + [[fusion[0][0] + L, 0]])]
        for z, l in zip(fusion, libres):
            pieces.append({"s0": z[0], "s1": z[1], "genre": "angle", "groupe": None})
            pieces.append({"s0": l[0], "s1": l[1], "genre": None})
    else:                                   # tour lisse : départ à un changement de groupe, sinon n'importe où
        d = min(bornes) if bornes else 0.0
        pieces.append({"s0": d, "s1": d + L, "genre": None})
    out = []
    for p in pieces:
        if p["genre"]:
            out.append(p)
            continue
        ici = sorted(b + k for b in bornes for k in (-L, 0.0, L) if p["s0"] + 1e-6 < b + k < p["s1"] - 1e-6)
        ici = [p["s0"]] + ici + [p["s1"]]
        k = 1
        while k < len(ici):                 # pas de tronçon de moins de 15 cm
            if len(ici) > 2 and ici[k] - ici[k - 1] < 0.15:
                ici.pop(k if k < len(ici) - 1 else k - 1)
                k = 1
            else:
                k += 1
        for a, b in zip(ici, ici[1:]):
            i, _t = c.cote((a + b) / 2.0)
            g = c.Q[i]
            range_ = g in ranges
            n = max(1, int(round((b - a) / PAS))) if range_ else max(1, int(math.ceil((b - a) / 1.2 - 1e-6)))
            _v, tour = c.virage(a, b)
            if not range_:
                n = max(n, int(math.ceil(tour / math.radians(60.0) - 1e-6)))
            if (b - a) / n > 0.95:
                n += 1
            if seul and g == "devant" and range_ and n % 2 == 0 and tour > math.radians(10):
                n += 1 if (b - a) / (n + 1) > 0.42 else -1
            for j in range(n):
                out.append({"s0": a + (b - a) * j / n, "s1": a + (b - a) * (j + 1) / n, "genre": "meuble" if range_ else "panneau", "groupe": g})
    return out


def _droit(c, a, b):
    """La face est-elle plane entre ces deux abscisses ?"""
    i, _t = c.cote(a + 1e-5)
    j, _t = c.cote(b - 1e-5)
    k = i
    while True:
        if c.G[k] != "d":
            return False
        if k == j:
            break
        k = (k + 1) % c.n
    return c.virage(a, b)[1] < 1e-3


def _emprise(c, p, prof):
    n = max(1, int(math.ceil((p["s1"] - p["s0"]) / 0.12))) if not p["droit"] else 1
    A = [p["s0"] + (p["s1"] - p["s0"]) * i / n for i in range(n + 1)]
    face = [c.point(s) for s in A]
    N = [c.normale(s) for s in A]
    if p["droit"]:
        i, _t = c.cote((p["s0"] + p["s1"]) / 2.0)
        N = [(-c.U[i][1], c.U[i][0])] * 2
    return face + [(q[0] + m[0] * prof, q[1] + m[1] * prof) for q, m in reversed(list(zip(face, N)))]


def _ouvrants(c, pieces, prof):
    """Confirme les meubles qui peuvent s'ouvrir : assez larges, assez profonds, sans mordre sur un autre. Les autres
    deviennent des pièces pleines, dont on garde la raison."""
    pris = []
    ordre = {"devant": 0, "derriere": 1, "bouts": 2}
    for p in sorted([p for p in pieces if p["genre"] == "meuble"], key=lambda q: (ordre[q["groupe"]], q["s0"])):
        l = p["s1"] - p["s0"]
        vir, tour = c.virage(p["s0"], p["s1"])
        p["prof"], raison = 0.0, None
        if l < 0.28:
            raison = u"trop étroit"
        elif not p["droit"] and (tour - abs(vir) > math.radians(4) or l / max(abs(vir), 1e-6) < RAYON_MINI):
            raison = u"courbe trop serrée"
        else:
            q = prof
            raison = u"pas assez de profondeur"
            while q > PROF_MINI - 1e-6:
                e = _emprise(c, p, q)
                k = len(e) // 2
                fond = sum(_dist(a, b) for a, b in zip(e[k:], e[k + 1:]))
                if fond > 0.4 * l and all(dedans(x, c.P) for x in e[k:]) and au_bord(e[k], c.P) > 0.01 and au_bord(e[-1], c.P) > 0.01 \
                        and simple(e) and not any(_se_touchent(e, x) for x in pris):
                    p["prof"], p["emprise"], raison = q, e, None
                    pris.append(e)
                    break
                q -= 0.05
        if raison:
            p["genre"], p["raison"] = "plein", raison
    return pieces


# ----------------------------------------------------------------------------
# Les pièces
# ----------------------------------------------------------------------------
def _repere(c, p):
    """Origine et direction du repère d'une pièce : sa coupe de départ, sa corde (son premier côté, pour un angle)."""
    a, b = c.point(p["s0"]), c.point(p["s1"])
    if p["genre"] == "angle":
        i, _t = c.cote(p["s0"])
        return a, c.U[i]
    return a, _unit(a, b)


def _local(S, o, d):
    return [((x - o[0]) * d[0] + (y - o[1]) * d[1], -(x - o[0]) * d[1] + (y - o[1]) * d[0], z) for x, y, z in S]


def _lot(c, p, r, voisins):
    """Le meuble ou la pièce pleine : façade, caisson, plinthe, dans son repère. voisins : vrais si la gorge et les rangs
    doivent filer à travers un angle."""
    lot = CF.Lot()
    a, b = p["s0"], p["s1"]
    o, d = p["o"], p["d"]
    H, hp, j = r["H"], r["hp"], CF.JEU / 2.0

    def bande(s0, s1, w0, w1, z0, z1, matiere, piece):
        if s1 - s0 > 1e-4 and z1 - z0 > 1e-4:
            b_ = c.bande(s0, s1, w0, w1, z0, z1)
            if b_:
                lot.ajoute((_local(b_[0], o, d), b_[1]), matiere, piece)
    ouvre, plat = p["genre"] == "meuble", p["droit"]
    panneau = p["genre"] == "panneau" or (p["genre"] == "angle" and not voisins)
    retrait = r.get("retrait", 0.0) if plat and p["genre"] != "angle" else 0.0
    wc = retrait + CF.E + CF.VIDE
    if hp > 0.005:
        bande(a, b, r["rp"], r["rp"] + CF.PLINTHE, 0.0, hp, "plinthe", "plinthe")
    if p["genre"] != "angle":              # derrière un angle, rien ne se voit
        bande(a + 0.002, b - 0.002, wc, wc + CAISSE, hp, H, "caisson", "caisson")
    decoupe = r["decoupe"] if r["decoupe"] in CF.PARTS else "portes"
    rf = dict(r, prof=0.0, retrait=retrait, mont=r.get("mont", 0.0) if retrait else 0.0)
    rangs = [("tiroir", hp, H)] if panneau else CF._rangs(decoupe, r)
    muet = dict(rf, prise="aucune")
    x0, x1, yf = 0.0, b - a, 0.0
    if plat and p["genre"] != "angle":
        x0, x1, yf = CF._montants(lot, b - a, hp, H, 0.0, rf)
    vus = [] if plat else [0.0] + [c.s[i] + k - a - j for i in range(c.n) for k in (0.0, c.L) if a + j + 2e-3 < c.s[i] + k < b - j - 2e-3] + [b - a - 2 * j]
    vus.sort()

    def place(u, w):
        q, n = c.point(a + u), c.normale(a + u)
        return _local([(q[0] + n[0] * w, q[1] + n[1] * w, 0.0)], o, d)[0][:2]
    for genre, z0, z1 in rangs:
        if r["prise"] == "gorge" and not panneau:
            bande(a, b, wc - 0.001, wc, z1, z1 + CF.GORGE, "gorge", "gorge")
        if p["genre"] == "angle":
            bande(a + j, b - j, 0.0, CF.E, z0 + j, z1 - j, "facade", "facade")
        elif plat and ouvre and genre == "porte":
            CF._portes(lot, x0, x1, z0, z1, yf, rf, "haut", None, "droite")
        elif plat:
            CF.facade(lot, x0, x1, z0, z1, yf, rf if ouvre else muet, "tiroir")
        else:
            CF.facade_cintree(lot, place, b - a, z0, z1, rf if ouvre else muet, 0.0, "haut", vus)
    return lot


# ----------------------------------------------------------------------------
# Plaque, évier, hotte
# ----------------------------------------------------------------------------
def _appareil(c, r, quoi, places, pris):
    """Où poser une plaque ou un évier : (repère, largeur, réglages, rectangle dans le plan), ou None. Le rectangle tient
    dans les meubles, à l'écart des façades ; pris : rectangles à éviter, avec la distance voulue."""
    A = [q[1:3] for q in c.anneau(0.055)]
    for prof, l in ((0.60, 0.60), (0.56, 0.60), (0.52, 0.60), (0.48, 0.60)):
        rr = dict(r, prof=prof)
        x0, x1, y0, y1 = CF.plaque(l, rr) if quoi == "plaques" else CF.cuve(l, rr)
        if quoi == "evier":
            y1 = min(-0.03, (y1 - 0.02) / 2.0 + 0.04)          # le mitigeur, derrière la cuve
        for s in places:
            i, _t = c.cote(s)
            n = c.normale(s)
            d = (n[1], -n[0])
            f = c.point(s)
            for e in [0.02 * k for k in range(0, 16)]:
                o = (f[0] + n[0] * (prof + e) - d[0] * l / 2.0, f[1] + n[1] * (prof + e) - d[1] * l / 2.0)
                R = [(o[0] + d[0] * x + n[0] * y, o[1] + d[1] * x + n[1] * y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
                if not all(dedans(q, A) for q in R) or any(croise(R[k - 1], R[k], A[m - 1], A[m]) for k in range(4) for m in range(len(A))):
                    continue
                if any(_se_touchent(R, q) or min(au_bord(x, q) for x in R) < m or min(au_bord(x, R) for x in q) < m for q, m in pris):
                    continue
                return {"o": o, "d": d, "l": l, "r": rr, "rect": R, "s": s}
    return None


def _places(c, pieces):
    """Abscisses à essayer pour un appareil : le milieu des meubles qui s'ouvrent, du devant d'abord, puis partout ailleurs
    que du côté repas."""
    out = []
    for g in ("devant", "derriere", "bouts"):
        ici = [p for p in pieces if p.get("groupe") == g and p["genre"] == "meuble"]
        out.append([(p["s0"] + p["s1"]) / 2.0 for p in ici])
    pas = [c.L * k / 72.0 for k in range(72)]
    return out[0], out[1] + out[2], pas


def _garnir(c, r, sur, pieces, repas):
    """Plaque et évier : ([(Lot, o, d)], trous du plan, avis, rectangles)."""
    lots, trous, avis, pris = [], [], [], []
    voulu = [q for q in ("plaques", "evier") if sur in (q, "deux")]
    devant, ailleurs, pas = _places(c, pieces)
    partout = [s for s in pas if c.Q[c.cote(s)[0]] == "devant"] + [s for s in pas if c.Q[c.cote(s)[0]] not in ("devant", repas)]
    mil = sum(devant) / len(devant) if devant else 0.0
    for k, quoi in enumerate(voulu):
        u, m = mil, len(devant)
        if len(voulu) == 2 and m > 2:       # l'un au premier tiers, l'autre au second
            u = devant[(m - 1) // 3 if k == 0 else m - 1 - (m - 1) // 3]
        q = None
        for places in (sorted(devant, key=lambda s: abs(s - u)), ailleurs + sorted(partout, key=lambda s: abs(s - u) if devant else 0)):
            for marge in (0.30, 0.12) if pris else (0.0,):
                q = q or _appareil(c, r, quoi, places, [(R, marge) for R in pris])
        nom, taille = (u"La plaque de cuisson", u"58 x 40 cm au moins") if quoi == "plaques" else (u"L'évier", u"50 x 40 cm, et son mitigeur")
        if q is None:
            avis.append(u"%s ne tient pas dans cette forme (il lui faut %s dans les meubles%s) : non posé%s" % (
                nom, taille, u", à côté de la plaque" if pris else u"", u"e" if quoi == "plaques" else u""))
            continue
        pris.append(q["rect"])
        o, d, l, rr = q["o"], q["d"], q["l"], q["r"]
        n = (-d[1], d[0])
        if quoi == "plaques":
            lots.append((CF.table_cuisson(l, rr), o, d))
            x0, x1, y0, y1 = CF.decoupe_plaque(l, rr)
            a0, a1, b0, b1 = CF.plaque(l, rr)
            ym, plan = (b0 + b1) / 2.0, r["H"] + r["ep"]
            h = r.get("hotte")
            if h == "plan":
                lots.append((CH.dans_le_plan({"y": ym, "plan": plan, "lg": min(0.45, b1 - b0 - 0.06)}), (o[0] + d[0] * l / 2.0, o[1] + d[1] * l / 2.0), d))
            elif h == "coupole":
                z0 = plan + r["hotte_z"]
                lots.append((CH.coupole({"L": r["hotte_l"] or 0.96, "z0": z0, "zp": max(r["plafond"] or r["Hc"], z0 + CH.HAUT_MINI), "y": ym}),
                             (o[0] + d[0] * l / 2.0, o[1] + d[1] * l / 2.0), d))
        else:
            lots.append((CF.evier_sous_plan(l, rr), o, d))
            x0, x1, y0, y1 = CF.cuve(l, rr)
        trous.append([(o[0] + d[0] * x + n[0] * y, o[1] + d[1] * x + n[1] * y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    return lots, trous, avis, pris


# ----------------------------------------------------------------------------
# L'îlot
# ----------------------------------------------------------------------------
def options(v):
    f = lambda k, d: float(v.get(k) if v.get(k) is not None else d)
    return {"largeur": f("largeur_ilot", 1.0), "rangements": v.get("rangements") or "tous", "repas": v.get("repas") or "derriere",
            "sur": v.get("sur_ilot") or "plaques", "retourne": (v.get("cote") or "droite") == "gauche"}


def composer(forme, r, opt):
    """Tout l'îlot : {"contour": sommets du plan, "genres", "groupes", "pieces": [{"lot", "o", "d", "genre", ...}],
    "appareils": [(Lot, o, d)], "trous", "avis", "axe": direction du fil du plan, "corps"}."""
    P, G, Q = contour(forme, opt["largeur"])
    if opt["retourne"]:
        if Q is not None:
            Q = [{"devant": "derriere", "derriere": "devant"}.get(q, q) for q in Q]
    repas = opt["repas"]
    if Q is None and opt["retourne"]:       # le devant passe de l'autre côté
        av = _axe_principal(P, G)
        Q2, lisse = groupes(P, G, (-av[0], -av[1]))
        c, donne, avis = _corps(P, G, None if lisse else Q2, r, repas) if not lisse else _corps_retourne(P, G, r, repas)
    else:
        c, donne, avis = _corps(P, G, Q, r, repas)
    if donne == 0.0:
        repas = "aucun"
    ranges = {"tous": ("devant", "derriere", "bouts"), "devant": ("devant",), "deux": ("devant", "derriere")}.get(opt["rangements"], ())
    ranges = tuple(g for g in ranges if g != repas)
    pieces = _decouper(c, r, ranges, opt["sur"] in ("plaques", "evier"))
    for p in pieces:
        p["droit"] = _droit(c, p["s0"], p["s1"])
        p["o"], p["d"] = _repere(c, p)
    _ouvrants(c, pieces, min(0.60, r["prof"]))
    n = len(pieces)
    for i, p in enumerate(pieces):
        voisins = all(pieces[k]["genre"] != "panneau" for k in ((i - 1) % n, (i + 1) % n))
        p["lot"] = _lot(c, p, r, voisins)
    if ranges and not any(p["genre"] == "meuble" for p in pieces):
        avis.append(u"Aucun meuble ne s'ouvre dans cette forme : les façades sont pleines")
    lots, trous, a2, rects = _garnir(c, r, opt["sur"], pieces, repas)
    av = c.avant
    return {"contour": P, "genres": G, "pieces": pieces, "appareils": lots, "trous": trous, "rects": rects, "avis": avis + a2,
            "axe": (-av[1], av[0]), "corps": c, "assises": donne}


def _corps_retourne(P, G, r, repas):
    """Tour lisse dont le devant est de l'autre côté : le même calcul, forme tournée d'un demi-tour puis remise en place."""
    c, donne, avis = _corps([(-x, -y) for x, y in P], G, None, r, repas)
    av = c.avant
    d = Corps([(-x, -y) for x, y in c.P], c.G, c.Q)
    d.avant = (-av[0], -av[1])
    return d, donne, avis


_DEJA = []          # derniers îlots calculés : la fenêtre demande le même pour l'aperçu, le schéma et le contrôle


def reglages(v):
    """Réglages de cuisine_facades pour un îlot libre ; toujours des façades dessinées par Curiosity."""
    f = lambda k, d: float(v.get(k) if v.get(k) is not None else d)
    v = dict(v, ilot=1)
    if (v.get("facades") or CF.ORIGINE) == CF.ORIGINE:
        v["facades"] = "lisse"
    r = CF.reglages(v, {"H": f("hauteur_bas", 0.9), "ep": f("epaisseur", 0.04), "deb": f("debord", 0.02), "prof": f("profondeur", 0.6)})
    r["ilot"] = True
    return r


def de_valeurs(v):
    """(îlot de composer, réglages) d'après les réglages de l'objet, « contour » compris. Lève Refus."""
    cle = json.dumps(v, sort_keys=True, default=str)
    for k, res in _DEJA:
        if k == cle:
            break
    else:
        r = reglages(v)
        try:
            res = (composer(v["contour"], r, options(v)), r)
        except Refus as ex:
            res = ex
        _DEJA.append((cle, res))
        del _DEJA[:-6]
    if isinstance(res, Refus):
        raise res
    return res


def repere_image(I):
    """Repère de l'image du plan de travail : son origine et la direction de son fil."""
    return I["contour"][0], I["axe"]


def resume(I):
    """Phrase sur ce qui a été fait."""
    m = len([p for p in I["pieces"] if p["genre"] == "meuble"])
    n = len(I["pieces"]) - m
    s = lambda q: u"s" if q > 1 else u""
    return u"%d meuble%s, %d pièce%s pleine%s" % (m, s(m), n, s(n), s(n))
