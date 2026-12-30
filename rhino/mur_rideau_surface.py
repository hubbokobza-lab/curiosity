# -*- coding: utf-8 -*-
"""Mur-rideau qui suit une surface : cadres balayés et panneaux découpés dans la surface. Calcul seul, sans Rhino.

La surface arrive par une fonction pn(x, y) -> (point, normale unitaire), dans le plan développé W de gdl_mur_rideau.
Un volume est une liste de nappes : (degré u, degré v, contrôle[i][j]), à nœuds uniformes (voir noeuds) ; des nappes
voisines ont les mêmes points de contrôle sur leur bord commun, le volume est donc fermé par construction.

Le nombre de points est le plus petit qui garde l'écart à la vraie surface sous la tolérance : un montant droit a 2 points,
une vitre plane dans un sens n'est découpée que dans l'autre."""
from __future__ import division, print_function, absolute_import
import math

DIVISIONS = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128)


# ----------------------------------------------------------------------------
# Vecteurs
# ----------------------------------------------------------------------------
def plus(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


def moins(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scal(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vect(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norme(a):
    return math.sqrt(scal(a, a))


def unitaire(a):
    n = norme(a)
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-15 else (0.0, 0.0, 0.0)


# ----------------------------------------------------------------------------
# Interpolation cubique à nœuds uniformes
# ----------------------------------------------------------------------------
def degre(n):
    return 1 if n == 1 else 3


def noeuds(n):
    """Nœuds (convention de Rhino : ni le premier ni le dernier en trop) d'une nappe à n intervalles."""
    if n == 1:
        return [0.0, 1.0]
    return [0.0] * 3 + [float(i) for i in range(1, n)] + [float(n)] * 3


def _base(n, t):
    """(premier indice, 4 valeurs) des fonctions de base cubiques au paramètre t (0 à n)."""
    U = [0.0] + noeuds(n) + [float(n)]
    s = 3 + max(0, min(n - 1, int(math.floor(t))))
    N, g, d = [1.0], [0.0] * 4, [0.0] * 4
    for j in range(1, 4):
        g[j], d[j] = t - U[s + 1 - j], U[s + j] - t
        r, suite = 0.0, []
        for q in range(j):
            v = N[q] / (d[q + 1] + g[j - q])
            suite.append(r + d[q + 1] * v)
            r = g[j - q] * v
        N = suite + [r]
    return s - 3, N


_CONTROLE = {}


def _controle(n):
    """Matrice (points de contrôle) x (points d'interpolation). Les tangentes aux bouts sont estimées sur les points."""
    if n in _CONTROLE:
        return _CONTROLE[n]
    if n == 1:
        _CONTROLE[1] = [[1.0, 0.0], [0.0, 1.0]]
        return _CONTROLE[1]
    m = n + 3
    A, B = [[0.0] * m for _i in range(m)], [[0.0] * (n + 1) for _i in range(m)]
    for q in range(n + 1):
        i0, N = _base(n, float(q))
        for j in range(4):
            A[q][i0 + j] = N[j]
        B[q][q] = 1.0
    d = [-1.5, 2.0, -0.5] if n == 2 else [-11 / 6.0, 3.0, -1.5, 1 / 3.0]
    A[n + 1][0], A[n + 1][1] = -3.0, 3.0
    A[n + 2][m - 2], A[n + 2][m - 1] = -3.0, 3.0
    for q, x in enumerate(d):
        B[n + 1][q] = x
        B[n + 2][n - q] = -x
    for c in range(m):                                     # Gauss-Jordan
        p = max(range(c, m), key=lambda r: abs(A[r][c]))
        A[c], A[p], B[c], B[p] = A[p], A[c], B[p], B[c]
        x = A[c][c]
        A[c], B[c] = [v / x for v in A[c]], [v / x for v in B[c]]
        for r in range(m):
            f = A[r][c]
            if r != c and f:
                A[r] = [v - f * w for v, w in zip(A[r], A[c])]
                B[r] = [v - f * w for v, w in zip(B[r], B[c])]
    _CONTROLE[n] = B
    return B


def _somme(poids, pts):
    x = y = z = 0.0
    for w, p in zip(poids, pts):
        if w:
            x, y, z = x + w * p[0], y + w * p[1], z + w * p[2]
    return x, y, z


def interpoler(pts):
    """Points à intervalles réguliers -> points de contrôle."""
    return [_somme(l, pts) for l in _controle(len(pts) - 1)]


def evaluer(ctrl, n, t):
    """Point de la courbe au paramètre t (0 à n)."""
    if n == 1:
        return plus(ctrl[0], moins(ctrl[1], ctrl[0]), t)
    i, N = _base(n, t)
    return _somme(N, ctrl[i:i + 4])


def evaluer_nappe(nappe, s, t):
    """Point d'une nappe, s et t de 0 à 1."""
    nu, nv = intervalles(nappe)
    return evaluer([evaluer(l, nv, t * nv) for l in nappe[2]], nu, s * nu)


def intervalles(nappe):
    du, dv, c = nappe
    return (1 if du == 1 else len(c) - 3), (1 if dv == 1 else len(c[0]) - 3)


def _temoins(n):
    m = n * int(math.ceil(9.0 / n))
    return [(i + 0.5) / m for i in range(m)]


def diviser(f, tol, maxi=None):
    """f(t) -> liste de points (plusieurs courbes à la fois), t de 0 à 1. Rend (nombre d'intervalles, contrôle par
    courbe) : le plus petit nombre pour lequel aucune courbe interpolée ne s'écarte de plus de tol."""
    for n in DIVISIONS:
        cols = list(zip(*[f(i / float(n)) for i in range(n + 1)]))
        ctrl = [interpoler(c) for c in cols]
        if n >= (maxi or DIVISIONS[-1]):
            break
        if all(norme(moins(evaluer(c, n, t * n), v)) <= tol for t in _temoins(n) for c, v in zip(ctrl, f(t))):
            break
    return n, ctrl


# ----------------------------------------------------------------------------
# Cadres
# ----------------------------------------------------------------------------
class Axe(object):
    """Ligne de trame sur la surface : points de passage dans W, parcourus de t = 0 à 1 selon leur longueur.
    lisse : les points échantillonnent une courbe (bord détouré, trame en longueur d'arc), pas une ligne brisée."""

    def __init__(self, pn, pts, lisse=False):
        self.pn = pn
        L = [0.0]
        for a, b in zip(pts, pts[1:]):
            L.append(L[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        self.pts, self.L, self.cache = pts, L, {}
        self.m = [None] * len(pts)
        if lisse and len(pts) > 2:                        # tangentes de Catmull-Rom
            for i in range(len(pts)):
                a, b = max(0, i - 1), min(len(pts) - 1, i + 1)
                d = (L[b] - L[a]) or 1.0
                self.m[i] = ((pts[b][0] - pts[a][0]) / d, (pts[b][1] - pts[a][1]) / d)

    def w(self, t):
        """Point de W ; hors de 0 à 1, au bout."""
        s, L = min(1.0, max(0.0, t)) * self.L[-1], self.L
        i = 0
        while i < len(L) - 2 and L[i + 1] < s:
            i += 1
        h = (L[i + 1] - L[i]) or 1.0
        u, (a, b) = (s - L[i]) / h, self.pts[i:i + 2]
        if self.m[i] is None:
            return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
        u2, u3 = u * u, u * u * u
        c = (2 * u3 - 3 * u2 + 1, (u3 - 2 * u2 + u) * h, 3 * u2 - 2 * u3, (u3 - u2) * h)
        return tuple(c[0] * a[q] + c[1] * self.m[i][q] + c[2] * b[q] + c[3] * self.m[i + 1][q] for q in (0, 1))

    def repere(self, t):
        """(point, vitesse, tangente, normale) ; au-delà des bouts, l'axe continue tout droit."""
        if t in self.cache:
            return self.cache[t]
        q = min(1.0, max(0.0, t))
        P, N = self.pn(*self.w(q))
        e = 1e-3
        if q < e or q > 1.0 - e:                           # au bord : différence d'ordre 2, d'un seul côté
            g = 1.0 if q < e else -1.0
            a, b = self.pn(*self.w(q + g * e))[0], self.pn(*self.w(q + 2 * g * e))[0]
            V = tuple(g * (4 * a[i] - 3 * P[i] - b[i]) / (2 * e) for i in range(3))
        else:
            V = tuple(x / (2 * e) for x in moins(self.pn(*self.w(q + e))[0], self.pn(*self.w(q - e))[0]))
        T = unitaire(V)
        N = unitaire(plus(N, T, -scal(N, T)))
        if q != t:
            P = plus(P, V, t - q)
        self.cache[t] = P, V, T, N
        return self.cache[t]


def onglet(axe, bout, voisin):
    """Plan de coupe (normale) entre deux cadres : bissectrice de leurs tangentes ; None au-delà de 120 degrés.
    bout : 0 ou 1. voisin : (axe, bout) du cadre qui touche."""
    T = axe.repere(float(bout))[2]
    V = voisin[0].repere(float(voisin[1]))[2]
    if bout == voisin[1]:
        V = (-V[0], -V[1], -V[2])
    if scal(T, V) < -0.5:
        return None
    return unitaire(plus(T, V))


def cadre(axe, largeur, arriere, avant, tol, court=(0.0, 0.0), coupes=(None, None)):
    """Section rectangulaire balayée sur l'axe : nappes du volume, ou None si la surface est trop courbée pour elle (la
    section se croiserait) ou l'axe trop court. avant : saillie vers l'extérieur. court : raccourcis aux bouts.
    coupes : normales des plans de coupe d'onglet."""
    coins = [(-largeur / 2.0, -arriere), (largeur / 2.0, -arriere), (largeur / 2.0, avant), (-largeur / 2.0, avant)]
    bouts, exacts = [], []
    for q in (0, 1):
        P, V, T, N = axe.repere(float(q))
        v = norme(V)
        if v < 1e-9:
            return None
        X, l, e = vect(N, T), [], []
        for x, y in coins:
            d = court[q]
            m = coupes[q]
            if m is not None and abs(scal(T, m)) > 0.2:
                d = -scal(plus((X[0] * x, X[1] * x, X[2] * x), N, y), m) / scal(T, m) * (1 if q == 0 else -1)
            l.append(d / v if q == 0 else 1.0 - d / v)
            C = plus(plus(P, X, x), N, y)
            e.append(plus(C, T, d if q == 0 else -d) if m is not None else None)
        bouts.append(l)
        exacts.append(e)
    if any(b - a < 1e-6 for a, b in zip(*bouts)):
        return None

    def coin(i, t):
        P, V, T, N = axe.repere(bouts[0][i] + (bouts[1][i] - bouts[0][i]) * t)
        return plus(plus(P, vect(N, T), coins[i][0]), N, coins[i][1])
    # onglet : sur une surface qui vrille, le coin est ramené exactement dans le plan de coupe, l'écart s'éteint le long du cadre
    ecarts = [[moins(e, coin(i, float(q))) if e is not None else None for i, e in enumerate(exacts[q])] for q in (0, 1)]

    def f(t):
        out = []
        for i in range(4):
            p = coin(i, t)
            if ecarts[0][i] is not None:
                p = plus(p, ecarts[0][i], (1.0 - t) ** 3)
            if ecarts[1][i] is not None:
                p = plus(p, ecarts[1][i], t ** 3)
            out.append(p)
        return out
    n, c = diviser(f, tol)
    pas = max(24, 3 * n)
    avant_, T0 = f(0.0), None
    for i in range(1, pas + 1):                            # la section ne doit jamais reculer
        ici = f(i / float(pas))
        T0 = axe.repere((i - 0.5) / pas)[2]
        if any(scal(moins(p, q), T0) <= 0 for p, q in zip(ici, avant_)):
            return None
        avant_ = ici
    d = degre(n)
    nappes = [(d, 1, [[c[i][j], c[(i + 1) % 4][j]] for j in range(len(c[0]))]) for i in range(4)]
    for j in (0, -1):
        nappes.append((1, 1, [[c[0][j], c[1][j]], [c[3][j], c[2][j]]]))
    return nappes


# ----------------------------------------------------------------------------
# Panneaux
# ----------------------------------------------------------------------------
def panneau(pn, coins, retrait, epaisseur, tol, milieu=0.0):
    """Panneau découpé dans la surface entre les quatre coins (W, sens direct), en retrait de ses bords (longueur réelle),
    épaissi de part et d'autre (milieu : distance du milieu de l'épaisseur à la surface, vers l'extérieur) : nappes du volume, ou None si la maille est trop petite."""
    a, b, c, d = coins
    memo = {}

    def brut(s, t):
        k = (1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t
        return tuple(k[0] * a[q] + k[1] * b[q] + k[2] * c[q] + k[3] * d[q] for q in (0, 1))

    def marges(s, t):
        """Retrait en fraction de s et de t, mesuré perpendiculairement au bord de la maille."""
        e = 1e-3
        s0, s1, t0, t1 = max(0.0, s - e), min(1.0, s + e), max(0.0, t - e), min(1.0, t + e)
        S = [x / (s1 - s0) for x in moins(pn(*brut(s1, t))[0], pn(*brut(s0, t))[0])]
        T = [x / (t1 - t0) for x in moins(pn(*brut(s, t1))[0], pn(*brut(s, t0))[0])]
        aire = norme(vect(S, T)) or 1e-12
        return retrait * norme(T) / aire, retrait * norme(S) / aire

    def bords(q, x):
        if (q, x) not in memo:
            memo[q, x] = (marges(0.0, x)[0], marges(1.0, x)[0]) if q == "s" else (marges(x, 0.0)[1], marges(x, 1.0)[1])
        return memo[q, x]

    def f(s, t):
        s0, s1 = bords("s", t)
        t0, t1 = bords("t", s)
        P, N = pn(*brut(s0 + s * (1 - s0 - s1), t0 + t * (1 - t0 - t1)))
        return plus(P, N, milieu - epaisseur / 2.0), plus(P, N, milieu + epaisseur / 2.0)
    if any(sum(bords(q, x)) > 0.9 for q in "st" for x in (0.0, 0.5, 1.0)):
        return None
    lignes = (0.0, 0.25, 0.5, 0.75, 1.0)
    nu = diviser(lambda s: [p for t in lignes for p in f(s, t)], tol / 2.0, 32)[0]
    nv = diviser(lambda t: [p for s in lignes for p in f(s, t)], tol / 2.0, 32)[0]
    pts = [[f(i / float(nu), j / float(nv)) for j in range(nv + 1)] for i in range(nu + 1)]
    faces = []
    for z in (0, 1):
        g = [interpoler([p[z] for p in l]) for l in pts]
        faces.append(list(zip(*[interpoler(col) for col in zip(*g)])))
    F, G = faces
    du, dv = degre(nu), degre(nv)
    out = [(du, dv, [list(l) for l in F]), (du, dv, [list(l) for l in G])]
    for i in (0, -1):
        out.append((dv, 1, [[p, q] for p, q in zip(F[i], G[i])]))
        out.append((du, 1, [[l[i], m[i]] for l, m in zip(F, G)]))
    return out


# ----------------------------------------------------------------------------
# Faces de rendu prévues
# ----------------------------------------------------------------------------
def _segments(ctrl, n, tol, angle):
    """Segments d'une courbe pour rester à tol près et sous l'angle donné entre deux segments."""
    if n == 1:
        return 1
    m, total = 8, 0
    pts = [evaluer(ctrl, n, i / float(m)) for i in range(n * m + 1)]
    for i in range(n):
        q = pts[i * m:(i + 1) * m + 1]
        d = [unitaire(moins(y, x)) for x, y in zip(q, q[1:])]
        tour = sum(math.acos(max(-1.0, min(1.0, scal(x, y)))) for x, y in zip(d, d[1:])) * m / (m - 1.0)
        L = sum(norme(moins(y, x)) for x, y in zip(q, q[1:]))
        total += max(1, int(math.ceil(max(tour / angle, math.sqrt(L * tour / (8.0 * tol))) - 1e-6)))
    return total


def faces_prevues(nappes, tol, angle=math.radians(15.0)):
    """Quadrilatères du maillage de rendu attendu d'un volume."""
    out = 0
    for du, dv, c in nappes:
        nu, nv = intervalles((du, dv, c))
        su = max(_segments([l[j] for l in c], nu, tol, angle) for j in (0, len(c[0]) // 2, -1))
        sv = max(_segments(c[i], nv, tol, angle) for i in (0, len(c) // 2, -1))
        out += su * sv
    return out
