# -*- coding: utf-8 -*-
"""Tapis : la forme et la matière, en Python pur (aucun import de Rhino). La pose est dans gdl_tapis.py.

Repère d'un tapis, en mètres : centre à l'origine, largeur en x, longueur en y (les franges sont aux deux bouts, en y),
sol à z = 0. Une pièce est un dictionnaire {"nom", "mat", "S", "F", "UV", "N"} : sommets, faces (3 ou 4 indices), coordonnées
d'image de 0 à 1 sur la boîte du tapis, normales (ou None : à calculer). S, UV et N sont des listes plates de nombres.

    contour(reglages)            polygone du tapis (rectangle, ovale, ou points d'une courbe)
    piece_corps, brins, franges  le tissu, les poils ou les boucles, les franges
    Appui(dessous)               hauteur du sol sous un tapis posé sur d'autres : les épaisseurs s'additionnent
    fabriquer(reglages, appui)   toutes les pièces d'un tapis

Pas de particules dans Rhino : un poil est un brin en maillage, dont les sommets ont tous pour coordonnées d'image le pied
du brin. La couleur du dessin vient donc avec l'image, sans rien calculer brin par brin.
Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import math
import random

PLAFOND = 400000          # faces de brins au plus par tapis : au-delà, la densité est réduite
LOURD = 300000            # au-delà, on propose de n'afficher que le ras
FACES = {"brins": 4, "boucle": 3}
JEU = 0.0015              # vide gardé entre deux tapis superposés
RAMPE = 6.0               # longueur de la pente d'un bord qui retombe, en nombre de fois la hauteur franchie
ECRASE = 0.25             # part de la hauteur des poils qui reste sous le poids d'un autre tapis
DOSSIER = 0.006           # épaisseur du dossier d'un tapis à poils


# ----------------------------------------------------------------------------
# Contours
# ----------------------------------------------------------------------------
def aire(P):
    return 0.5 * sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P)))


def contour(forme, largeur, longueur, points=None):
    """Polygone dans le sens direct. forme : "rectangle", "ovale" (rond si les côtés sont égaux) ou "courbe" (points)."""
    a, b = largeur / 2.0, longueur / 2.0
    if forme == "ovale":
        n = max(48, min(128, int(math.pi * (a + b) / 0.06) // 4 * 4))
        return [(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n)) for i in range(n)]
    if forme == "courbe" and points:
        P = [(float(p[0]), float(p[1])) for p in points]
        if len(P) > 1 and abs(P[0][0] - P[-1][0]) + abs(P[0][1] - P[-1][1]) < 1e-9:
            P = P[:-1]
        return P if aire(P) > 0 else P[::-1]
    return [(-a, -b), (a, -b), (a, b), (-a, b)]


def boite(P):
    return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)


def _unite(x, y):
    l = math.sqrt(x * x + y * y)
    return (x / l, y / l) if l > 1e-12 else (0.0, 0.0)


def onglets(P):
    """Vecteur de retrait de chaque sommet : le déplacer de d fois ce vecteur rentre les deux côtés voisins de d."""
    out, n = [], len(P)
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        u, v = _unite(b[0] - a[0], b[1] - a[1]), _unite(c[0] - b[0], c[1] - b[1])
        nx, ny = -u[1] - v[1], u[0] + v[0]
        q = (nx * nx + ny * ny) / 2.0                       # 1 + cos de l'angle
        if q < 0.12:
            nx, ny, q = -u[1], u[0], 1.0
        out.append((nx / q, ny / q))
    return out


def dedans(P, x, y):
    d, j = False, len(P) - 1
    for i in range(len(P)):
        yi, yj = P[i][1], P[j][1]
        if (yi > y) != (yj > y) and x < (P[j][0] - P[i][0]) * (y - yi) / (yj - yi) + P[i][0]:
            d = not d
        j = i
    return d


def proche(P, x, y):
    """(distance au contour, x, y du point le plus proche)"""
    best, bx, by = 1e30, 0.0, 0.0
    ax, ay = P[-1]
    for cx, cy in P:
        ux, uy = cx - ax, cy - ay
        l = ux * ux + uy * uy
        t = 0.0 if l < 1e-18 else ((x - ax) * ux + (y - ay) * uy) / l
        t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
        qx, qy = ax + t * ux, ay + t * uy
        d = (x - qx) * (x - qx) + (y - qy) * (y - qy)
        if d < best:
            best, bx, by = d, qx, qy
        ax, ay = cx, cy
    return math.sqrt(best), bx, by


def intervalles(P, y):
    """Abscisses où la droite d'ordonnée y traverse le contour, triées."""
    out = []
    ax, ay = P[-1]
    for cx, cy in P:
        if (ay > y) != (cy > y):
            out.append(ax + (cx - ax) * (y - ay) / (cy - ay))
        ax, ay = cx, cy
    out.sort()
    return out


def _couper(P, axe, c, garde_bas):
    """Morceau du polygone d'un côté de la droite x = c (axe 0) ou y = c (axe 1)."""
    out, n = [], len(P)
    for i in range(n):
        a, b = P[i - 1], P[i]
        da, db = a[axe] - c, b[axe] - c
        if garde_bas:
            da, db = -da, -db
        if (da > 0 and db < 0) or (da < 0 and db > 0):
            t = da / (da - db)
            q = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]
            q[axe] = c
            out.append(tuple(q))
        if db >= 0:
            out.append(b)
    return out


def _oreilles(P):
    """Triangles d'un polygone simple, dans le sens direct."""
    I, out = list(range(len(P))), []
    while len(I) > 3:
        for k in range(len(I)):
            a, b, c = P[I[k - 1]], P[I[k]], P[I[(k + 1) % len(I)]]
            s = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if s <= 1e-14:
                continue
            for j in I:
                q = P[j]
                if q in (a, b, c):
                    continue
                if all((v[0] - u[0]) * (q[1] - u[1]) - (v[1] - u[1]) * (q[0] - u[0]) >= 0 for u, v in ((a, b), (b, c), (c, a))):
                    break
            else:
                out.append((I[k - 1], I[k], I[(k + 1) % len(I)]))
                del I[k]
                break
        else:
            break                          # restes plats
    if len(I) == 3:
        a, b, c = (P[i] for i in I)
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 1e-14:
            out.append(tuple(I))
    return out


def _lignes(a, b, pas):
    n = max(1, int(math.ceil((b - a) / pas - 1e-9)))
    return [a + (b - a) * i / float(n) for i in range(n)] + [b]


def pavage(P, V, pas):
    """Polygone P découpé par une grille. V : un vecteur par sommet, repris aux points ajoutés sur le bord.
    -> (sommets, faces, bord : indices dans l'ordre, vecteurs du bord). Tout voisin partage ses sommets."""
    x0, y0, x1, y1 = boite(P)
    X, Y = _lignes(x0, x1, pas), _lignes(y0, y1, pas)
    Q, W, n = [], [], len(P)
    for i in range(n):                     # bord : un sommet de plus à chaque ligne de la grille franchie
        a, b, va, vb = P[i], P[(i + 1) % n], V[i], V[(i + 1) % n]
        ts = [(0.0, None, None)]
        for axe, L in ((0, X), (1, Y)):
            d = b[axe] - a[axe]
            if abs(d) > 1e-12:
                ts += [((c - a[axe]) / d, axe, c) for c in L if 1e-7 < (c - a[axe]) / d < 1 - 1e-7]
        ts.sort(key=lambda t: t[0])
        for t, axe, c in ts:
            q = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]
            if axe is not None:
                q[axe] = c
            if Q and abs(Q[-1][0] - q[0]) + abs(Q[-1][1] - q[1]) < 1e-7:
                continue
            Q.append(tuple(q))
            W.append((va[0] + t * (vb[0] - va[0]), va[1] + t * (vb[1] - va[1])))
    S, F, cle = [], [], {}

    def sommet(q):
        k = (int(round(q[0] * 1e6)), int(round(q[1] * 1e6)))
        for kk in (k, (k[0] - 1, k[1]), (k[0] + 1, k[1]), (k[0], k[1] - 1), (k[0], k[1] + 1)):
            if kk in cle:
                return cle[kk]
        cle[k] = len(S)
        S.append(q)
        return cle[k]
    bord = [sommet(q) for q in Q]
    for j in range(len(Y) - 1):
        bande = _couper(_couper(Q, 1, Y[j], False), 1, Y[j + 1], True)
        if len(bande) < 3:
            continue
        for i in range(len(X) - 1):
            c = _couper(_couper(bande, 0, X[i], False), 0, X[i + 1], True)
            R = []
            for q in c:
                k = sommet(q) if len(c) > 2 else 0
                if len(c) > 2 and (not R or R[-1] != k):
                    R.append(k)
            if len(R) > 1 and R[0] == R[-1]:
                R.pop()
            if len(R) < 3:
                continue
            coins = [S[k] for k in R]
            if len(R) == 4 and all((coins[t][0] - coins[t - 1][0]) * (coins[(t + 1) % 4][1] - coins[t][1]) -
                                   (coins[t][1] - coins[t - 1][1]) * (coins[(t + 1) % 4][0] - coins[t][0]) > 1e-13 for t in range(4)):
                F.append(tuple(R))
            else:
                F.extend(tuple(R[k] for k in t) for t in _oreilles(coins))
    return S, F, bord, W


# ----------------------------------------------------------------------------
# Fait main : bords pas tout à fait droits, tissu pas tout à fait plat
# ----------------------------------------------------------------------------
def deformation(ampleur, graine):
    """f(x, y) -> (dx, dy), lisse, d'au plus « ampleur » mètres. None s'il n'y en a pas."""
    if ampleur < 1e-5:
        return None
    r = random.Random(int(graine) * 131 + 7)
    ph = [r.uniform(0, 6.28) for _i in range(8)]
    fr = [r.uniform(0.7, 1.3) for _i in range(8)]

    def f(x, y):
        dx = 0.45 * math.sin(2.1 * fr[0] * y + ph[0]) + 0.3 * math.sin(5.3 * fr[1] * y + ph[1] + 0.8 * x) + 0.12 * math.sin(17 * fr[2] * y + ph[2])
        dy = 0.45 * math.sin(2.4 * fr[3] * x + ph[3]) + 0.3 * math.sin(5.9 * fr[4] * x + ph[4] + 0.8 * y) + 0.12 * math.sin(19 * fr[5] * x + ph[5])
        return ampleur * dx, ampleur * dy
    return f


def ondulation(ampleur, graine):
    """f(x, y) -> hauteur entre 0 et « ampleur » : un tissu jamais tout à fait plat."""
    if ampleur < 1e-5:
        return None
    r = random.Random(int(graine) * 257 + 3)
    o = []
    for f in (2.3, 3.7, 6.1, 9.0):
        a = r.uniform(0, 6.28)
        o.append((f * math.cos(a), f * math.sin(a), r.uniform(0, 6.28), 2.3 / f))
    t = sum(q[3] for q in o)

    def g(x, y):
        s = sum(k * math.sin(a * x + b * y + p) for a, b, p, k in o) / t
        return ampleur * max(0.0, s) ** 1.5
    return g


# ----------------------------------------------------------------------------
# Tapis superposés : hauteur du sol sous un tapis
# ----------------------------------------------------------------------------
class Pose(object):
    """Un tapis posé : son contour en place, ce qu'il ajoute en épaisseur, et ce qu'il y a dessous."""
    def __init__(self, P, epaisseur, x=0.0, y=0.0, angle=0.0, franges=None, rampe=RAMPE):
        self.x, self.y, self.c, self.s = x, y, math.cos(angle), math.sin(angle)
        self.P = [self.monde(*p) for p in P]
        self.epaisseur, self.rampe = epaisseur, rampe
        # les franges sont une seconde nappe, mince, qui déborde
        self.nappes = [(self.P, boite(self.P), epaisseur)]
        if franges:
            Q = [self.monde(*p) for p in franges[0]]
            self.nappes.append((Q, boite(Q), franges[1]))
        self.appui, self.dessous, self.dessus = None, [], []

    def monde(self, x, y):
        return self.x + self.c * x - self.s * y, self.y + self.s * x + self.c * y

    def local(self, x, y):
        x, y = x - self.x, y - self.y
        return self.c * x + self.s * y, -self.s * x + self.c * y


class Appui(object):
    """Hauteur du sol sous un tapis, d'après ceux qui sont dessous (Pose, du premier posé au dernier).
    Au-dessus d'un tapis : son dessus. À côté : une pente douce jusqu'à ce qu'il y a plus bas."""
    def __init__(self, poses, marge=0.03):
        self.poses, self.marge = list(poses), marge

    def __call__(self, x, y):
        h = 0.0
        for p in self.poses:
            for P, b, e in p.nappes:
                # une pente ne dépasse jamais cette portée
                porte = self.marge + p.rampe * 0.12
                if x < b[0] - porte or x > b[2] + porte or y < b[1] - porte or y > b[3] + porte:
                    continue
                if dedans(P, x, y):
                    t = (p.appui(x, y) if p.appui else 0.0) + e + JEU
                else:
                    d, qx, qy = proche(P, x, y)
                    t = (p.appui(qx, qy) if p.appui else 0.0) + e + JEU
                    u = (d - self.marge) / max(0.03, p.rampe * t)
                    t = 0.0 if u >= 1.0 else t if u <= 0.0 else t * 0.5 * (1.0 + math.cos(math.pi * u))
                if t <= 0.0:
                    continue
                k = 0.004                   # raccord arrondi entre deux pentes ; jamais plus bas que la plus haute
                m = max(0.0, k - abs(h - t)) if h > 0.0 else 0.0
                h = max(h, t) + m * m / (4.0 * k)
        return h


def empiler(poses):
    """Donne à chaque tapis posé l'appui formé par ceux qui le précèdent et le touchent. p.dessous et p.dessus : les tapis
    qui comptent pour lui."""
    for p in poses:
        p.dessous, p.dessus = [], []
    for i, p in enumerate(poses):
        p.dessous = [q for q in poses[:i] if se_touchent(p, q)]
        for q in p.dessous:
            q.dessus.append(p)
        p.appui = Appui(p.dessous) if p.dessous else None
    return poses


def _coupe(a, b, c, d):
    """Les segments ab et cd se croisent-ils ?"""
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def se_touchent(p, q):
    """Deux tapis posés ont-ils une surface commune, franges comprises ? Côte à côte, bord à bord : non."""
    for P, b, _e in p.nappes:
        for Q, c, _f in q.nappes:
            if b[0] >= c[2] - 1e-3 or c[0] >= b[2] - 1e-3 or b[1] >= c[3] - 1e-3 or c[1] >= b[3] - 1e-3:
                continue
            cx, cy = [(sum(u[i] for u in P) / len(P)) for i in (0, 1)], [(sum(u[i] for u in Q) / len(Q)) for i in (0, 1)]
            if dedans(Q, *cx) or dedans(P, *cy) or any(dedans(Q, *u) for u in P) or any(dedans(P, *u) for u in Q):
                return True
            if any(_coupe(P[i - 1], P[i], Q[j - 1], Q[j]) for i in range(len(P)) for j in range(len(Q))):
                return True
    return False


# ----------------------------------------------------------------------------
# Tissu
# ----------------------------------------------------------------------------
def _piece(nom, mat, S, F, UV, N=None):
    return {"nom": nom, "mat": mat, "S": S, "F": F, "UV": UV, "N": N}


class Tapis(object):
    """Réglages lus une fois, et les fonctions communes aux pièces."""
    def __init__(self, r, pose=None):
        self.r = r
        g = lambda n, d: d if r.get(n) in (None, "") else r[n]
        self.P = contour(g("forme", "rectangle"), float(g("largeur", 2.0)), float(g("longueur", 3.0)), r.get("points"))
        self.b = boite(self.P)
        self.graine = int(g("graine", 1))
        self.poil = g("poil", "ras")
        self.poil = "ras" if self.poil == "plat" else self.poil          # tissé à plat : pas de velours
        self.haut = float(g("poil_hauteur", 0.03)) if self.poil != "ras" else 0.0
        self.e = float(g("epaisseur", 0.012)) if self.poil == "ras" else DOSSIER
        self.def_ = deformation(float(g("irregularite", 0.0)), self.graine)
        self.ond = ondulation(float(g("ondulation", 0.0)), self.graine)
        self.bord = g("bord", "ourlet")
        self.galon = float(g("galon", 0.04))
        self.pose = pose
        self.appui = pose.appui if pose is not None else None

    def total(self):
        """Épaisseur qu'un tapis posé dessus voit : poils écrasés."""
        return self.e + (ECRASE * self.haut if self.haut else 0.0)

    def place(self, x, y):
        """Point du tapis neuf -> point du tapis posé (déformé), dans son repère."""
        if self.def_ is None:
            return x, y
        d = self.def_(x, y)
        return x + d[0], y + d[1]

    def sol(self, x, y):
        """Hauteur du dessous du tissu en un point de son repère."""
        z = self.ond(x, y) if self.ond else 0.0
        if self.appui is not None:
            z = max(z * 0.5, 0.0) + self.appui(*self.pose.monde(x, y))
        return z

    def uv(self, x, y):
        b = self.b
        return (x - b[0]) / (b[2] - b[0]), (y - b[1]) / (b[3] - b[1])

    def pas(self):
        if self.appui is not None and self.appui.poses:
            return 0.024
        if self.ond is not None:
            return 0.10
        if self.def_ is not None:
            return 0.12
        return 100.0 if len(self.P) == 4 else 0.25


def _profil_bord(t):
    """[(retrait depuis le bord, hauteur)] du tissu, du dessus vers le sol ; et l'indice où commence la pièce de bord."""
    e = t.e
    r = min(0.45 * e, 0.006)
    if t.bord == "ourlet":                  # fil enroulé autour de la lisière : un boudin, un peu plus haut que le tapis
        R = 0.5 * e + 0.0008
        P = [(2.0 * R, e)]
        for k in range(1, 8):
            a = math.pi * (0.5 + 0.28) - k * math.pi * (1.28) / 7.0
            P.append((R - R * math.cos(a), max(0.0, 0.5 * e + R * math.sin(a))))
        P.append((0.7 * R, 0.0))
        return P, 0
    if t.bord == "galon":                   # ruban cousu à cheval sur le bord
        h, g = e + 0.0014, t.galon
        return [(g, e), (g - 0.0008, h), (r, h), (0.3 * r, h - 0.3 * r), (0.0, h - r), (0.0, 0.0)], 0
    return [(r, e), (0.3 * r, e - 0.3 * r), (0.0, e - r), (0.0, 0.0)], None


def piece_corps(t, mat="velours"):
    """Le tissu : dessus, bord, dessous. Un volume fermé quand on réunit les pièces."""
    prof, coupe = _profil_bord(t)
    V = onglets(t.P)
    d0 = prof[0][0]
    I = [(p[0] + d0 * v[0], p[1] + d0 * v[1]) for p, v in zip(t.P, V)]
    pas = t.pas()
    S2, F2, bord, W = pavage(I, V, pas)
    S, UV = [], []
    sols = {}

    def point(x, y, z, u=None):
        px, py = t.place(x, y)
        k = (round(px, 6), round(py, 6))
        if k not in sols:
            sols[k] = t.sol(px, py)
        S.extend((px, py, sols[k] + z))
        UV.extend(t.uv(*(u or (x, y))))
        return len(S) // 3 - 1
    haut = [point(x, y, t.e) for x, y in S2]
    F = [tuple(haut[i] for i in f) for f in F2]
    n = len(bord)
    base = [S2[i] for i in bord]

    def anneau(k, u=None):
        d, z = prof[k]
        return [point(q[0] + (d - d0) * w[0], q[1] + (d - d0) * w[1], z, u) for q, w in zip(base, W)]
    out = []
    if coupe is None:
        prec = [haut[i] for i in bord]
        for k in range(1, len(prof)):
            a = anneau(k)
            F.extend((prec[i], a[i], a[(i + 1) % n], prec[(i + 1) % n]) for i in range(n))
            prec = a
        dernier = prec
        out.append(_piece("Tapis", mat, S, F, UV))
        S, UV, F = [], [], []
        dernier = None
    else:
        out.append(_piece("Tapis", mat, S, F, UV))
        S, UV, F = [], [], []
        prec = anneau(0)
        for k in range(1, len(prof)):
            a = anneau(k)
            F.extend((prec[i], a[i], a[(i + 1) % n], prec[(i + 1) % n]) for i in range(n))
            prec = a
        out.append(_piece("Galon" if t.bord == "galon" else "Ourlet", "bord", S, F, UV))
        S, UV, F = [], [], []
    # dessous : même découpage, retourné ; le dernier anneau du bord et le pourtour du dessous
    bas = [point(x, y, 0.0) for x, y in S2]
    F.extend(tuple(bas[i] for i in reversed(f)) for f in F2)
    a = anneau(len(prof) - 1)
    F.extend((a[i], bas[bord[i]], bas[bord[(i + 1) % n]], a[(i + 1) % n]) for i in range(n))
    out.append(_piece("Dessous", "dessous", S, F, UV))
    return out


# ----------------------------------------------------------------------------
# Poils et boucles
# ----------------------------------------------------------------------------
def retrait_poils(t):
    return {"galon": t.galon + 0.002, "ourlet": t.e + 0.002}.get(t.bord, 0.003)


def compte(r):
    """Ce que coûteront les brins, sans les calculer : {"voulus", "faces", "densite" retenue par m², "reduit"}."""
    t = Tapis(r)
    if t.poil == "ras" or r.get("affichage") == "ras":
        return {"voulus": 0, "faces": 0, "densite": 0.0, "reduit": False, "brins": 0}
    s = aire(t.P)
    voulus = s * float(r.get("poil_densite") or 12000.0)
    f = FACES[t.poil]
    n = min(voulus, PLAFOND / float(f))
    return {"voulus": int(voulus) * f, "faces": int(n) * f, "brins": int(n), "densite": n / s, "reduit": n < voulus * 0.999}


def brins(t, dessus=()):
    """Un seul maillage pour tous les brins. dessus : [(contour dans le repère du tapis, franges ?)] des
    tapis posés par-dessus ; il n'y pousse rien, et les brins de leur bord se couchent."""
    c = compte(t.r)
    if not c["brins"]:
        return None
    r = t.r
    rnd = random.Random(t.graine * 1009 + 17)
    alea, H = rnd.random, t.haut
    boucle = t.poil == "boucle"
    pas = 1.0 / math.sqrt(c["densite"])
    larg = max(float(r.get("poil_largeur") or 0.006), 0.92 * pas) if not boucle else max(0.0045, 0.62 * pas)
    incl = math.tan(math.radians(min(65.0, float(r.get("poil_inclinaison") or 0.0))))
    direc = math.radians(float(r.get("poil_direction") if r.get("poil_direction") is not None else -90.0))
    desordre = float(r.get("poil_desordre") if r.get("poil_desordre") is not None else 0.6)
    gx, gy = incl * math.cos(direc), incl * math.sin(direc)
    # bibliothèque de formes : un brin est tiré dedans, bien plus vite que de le calculer
    # Seize familles de trente-deux brins : ceux d'une même mèche penchent à peu près du même côté
    formes, familles = [], [(desordre * 1.7 * (alea() - 0.5), desordre * 1.7 * (alea() - 0.5)) for _k in range(16)]
    for _k in range(512):
        a = 6.2832 * alea()
        fx, fy = familles[_k // 32]
        lx, ly = gx + fx + desordre * 0.7 * (alea() - 0.5), gy + fy + desordre * 0.7 * (alea() - 0.5)
        h = H * (1.0 - 0.35 * desordre * alea())
        k = 1.0 / math.sqrt(1.0 + 0.5 * (lx * lx + ly * ly))        # un brin couché n'est pas plus long
        h *= k
        wx, wy = 0.5 * larg * math.cos(a), 0.5 * larg * math.sin(a)
        if boucle:                      # une arche large, qui part du pied et y revient
            ux, uy = 0.55 * larg * -math.sin(a), 0.55 * larg * math.cos(a)
            ex, ey = 0.35 * lx * h, 0.35 * ly * h
            f = []
            nn = []
            for q, z, e_ in ((-1.0, -0.001, 0.0), (-0.72, 0.78 * h, 0.7), (0.72, 0.78 * h, 0.7), (1.0, -0.001, 0.0)):
                for s in (-1.0, 1.0):
                    f.append((q * ux + s * wx + e_ * ex, q * uy + s * wy + e_ * ey, z + (0.22 * h if abs(q) < 0.9 and s > 0 else 0.12 * h if abs(q) < 0.9 else 0.0)))
                    m = _norme(q * ux / larg * 1.6 + s * wx / larg * 1.2, q * uy / larg * 1.6 + s * wy / larg * 1.2, 0.9)
                    nn.append(m)
        else:
            # une mèche de laine : trois pans et un bout fermé. Un simple ruban montrerait son envers, éclairé à l'envers
            f, nn, R = [], [], 0.5 * larg
            for q, z, e_, haut in ((1.0, -0.001, 0.0, 0.7), (0.86, h, 1.0, 1.1)):
                for i in range(3):
                    ux, uy = math.cos(a + 2.0944 * i), math.sin(a + 2.0944 * i)
                    f.append((e_ * lx * h + q * R * ux, e_ * ly * h + q * R * uy, z))
                    nn.append(_norme(0.7 * ux, 0.7 * uy, haut))
        formes.append((f, [z for m in nn for z in m]))
    ns = len(formes[0][0])
    V = onglets(t.P)
    d0 = retrait_poils(t) + 0.12 * pas
    I = [(p[0] + d0 * v[0], p[1] + d0 * v[1]) for p, v in zip(t.P, V)]
    x0, y0, x1, y1 = boite(I)
    S, UV, N = [], [], []
    b = t.b
    ku, kv = 1.0 / (b[2] - b[0]), 1.0 / (b[3] - b[1])
    ny = max(1, int(round((y1 - y0) / pas)))
    plat = t.appui is None and t.ond is None
    # la hauteur du sol est lue sur une grille, pas brin par brin
    sol = None if plat else _grille(t, x0, y0, x1, y1, 0.02 if t.appui is not None else 0.06)
    # près d'un tapis posé dessus, un brin se couche d'autant plus qu'il en est proche : sa pointe ne l'atteint jamais.
    # Sous ses franges, et sous l'extrême bord, il est écrasé plus bas que l'épaisseur vue par le tapis du dessus.
    gene = [(Q, boite(Q), fr) for Q, fr in dessus]
    bas = 0.8 * ECRASE
    marge = max(0.5 * larg, 0.55 * larg if boucle else 0.0) * 1.42 + 0.002
    lean = max(math.hypot(w[0], w[1]) for f, _n in formes for w in f) if gene else 1.0
    portee = marge + lean
    for j in range(ny):
        yj = y0 + (y1 - y0) * (j + 0.5) / ny
        ab = intervalles(I, yj)
        for q in range(0, len(ab) - 1, 2):
            n = int(round((ab[q + 1] - ab[q]) / pas))
            dec = alea()
            for i in range(n):
                x = ab[q] + (ab[q + 1] - ab[q]) * (i + 0.15 + 0.7 * ((dec + 0.618 * j) % 1.0 if 0 < i < n - 1 else 0.5)) / n + 0.6 * pas * (alea() - 0.5)
                y = yj + 0.8 * pas * (alea() - 0.5)
                u, v = (x - b[0]) * ku, (y - b[1]) * kv
                px, py = (x, y) if t.def_ is None else t.place(x, y)
                fam = (int((px + 0.012 * alea()) * 28.0) * 7 + int((py + 0.012 * alea()) * 28.0) * 13 + int((px + py) * 9.0) * 5) % 16
                f, nn = formes[fam * 32 + int(alea() * 32)]
                k = 1.0
                for Q, bb, fr in gene:
                    if px < bb[0] - portee or px > bb[2] + portee or py < bb[1] - portee or py > bb[3] + portee:
                        continue
                    d = proche(Q, px, py)[0]
                    if dedans(Q, px, py):
                        if not fr and d > 0.008:
                            k = 0.0
                            break
                        d = 0.0
                    k = min(k, max(bas, (d - marge) / lean))
                if k == 0.0:
                    continue
                z = t.e if plat else t.e + sol(px, py)
                if k < 1.0:
                    for w in f:
                        q_ = k if w[2] > 0.0 else 1.0
                        S += (px + w[0] * q_, py + w[1] * q_, z + w[2] * q_)
                else:
                    for w in f:
                        S += (px + w[0], py + w[1], z + w[2])
                N += nn
                UV += (u, v) * ns
    nb = len(S) // (3 * ns)
    if boucle:
        F = [q for k in range(0, nb * 8, 8) for q in ((k, k + 1, k + 3, k + 2), (k + 2, k + 3, k + 5, k + 4), (k + 4, k + 5, k + 7, k + 6))]
    else:
        F = [q for k in range(0, nb * 6, 6) for q in ((k, k + 1, k + 4, k + 3), (k + 1, k + 2, k + 5, k + 4), (k + 2, k, k + 3, k + 5), (k + 3, k + 4, k + 5))]
    return _piece("Boucles" if boucle else "Poils", "velours", S, F, UV, N)


def _norme(x, y, z):
    l = math.sqrt(x * x + y * y + z * z)
    return x / l, y / l, z / l


def _grille(t, x0, y0, x1, y1, pas):
    """Hauteur du sol sous le tapis, interpolée sur une grille."""
    m = 0.03
    x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m
    nx, ny = int((x1 - x0) / pas) + 2, int((y1 - y0) / pas) + 2
    G = [[t.sol(x0 + i * pas, y0 + j * pas) for i in range(nx)] for j in range(ny)]

    def f(x, y):
        a, b = (x - x0) / pas, (y - y0) / pas
        i, j = max(0, min(nx - 2, int(a))), max(0, min(ny - 2, int(b)))
        a, b = a - i, b - j
        r, s = G[j], G[j + 1]
        return (r[i] * (1 - a) + r[i + 1] * a) * (1 - b) + (s[i] * (1 - a) + s[i + 1] * a) * b
    return f


# ----------------------------------------------------------------------------
# Franges
# ----------------------------------------------------------------------------
EP_FRANGE = 0.005


def departs(t, ou, pas):
    """Départs des franges : [(x, y, direction vers l'extérieur)], à pas régulier sur les bouts, ou tout autour."""
    P, out, n = t.P, [], len(t.P)
    # suites de côtés qui portent des franges
    porte = []
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]
        u = _unite(b[0] - a[0], b[1] - a[1])
        porte.append(ou == "tous" or (ou == "deux" and abs(u[0]) > 0.80))
    if not any(porte):
        return out
    k0 = next((i for i in range(n) if porte[i] and not porte[i - 1]), 0)
    suites, cour = [], None
    for q in range(n):
        i = (k0 + q) % n
        if not porte[i]:
            cour = None
            continue
        a, b = P[i], P[(i + 1) % n]
        u = _unite(b[0] - a[0], b[1] - a[1])
        if cour is not None and cour[-1][2][0] * u[0] + cour[-1][2][1] * u[1] < 0.8:
            cour = None                     # un angle : les franges de chaque côté sont à lui
        if cour is None:
            cour = []
            suites.append(cour)
        cour.append((a, b, u))
    for c in suites:
        L = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b, _u in c)
        m = max(1, int(round(L / pas)))
        s, k, fait = [(i + 0.5) * L / m for i in range(m)], 0, 0.0
        for x in s:
            while True:
                a, b, u = c[k]
                l = math.hypot(b[0] - a[0], b[1] - a[1])
                if x <= fait + l or k == len(c) - 1:
                    break
                fait += l
                k += 1
            out.append((a[0] + u[0] * (x - fait), a[1] + u[1] * (x - fait), (u[1], -u[0])))
    return out


def franges(t):
    r = t.r
    ou = r.get("franges") or "aucune"
    if ou == "aucune":
        return None
    L = float(r.get("frange_longueur") or 0.08)
    nouees = (r.get("frange_type") or "nouees") == "nouees"
    pas = float(r.get("frange_pas") or 0.0) or (0.016 if nouees else 0.0045)
    des = float(r.get("frange_desordre") if r.get("frange_desordre") is not None else 0.5)
    rnd = random.Random(t.graine * 4001 + 5)
    al = lambda: 2.0 * rnd.random() - 1.0
    D = departs(t, ou, pas)
    if len(D) > 6000:
        D = departs(t, ou, pas * len(D) / 6000.0)
    S, F, UV = [], [], []
    ray = 0.0013
    sol = t.sol

    def fil(pts, r0):
        """Fil à trois pans le long de pts [(x, y, hauteur au-dessus du sol)], effilé au bout."""
        base, n = len(S) // 3, len(pts)
        for i, (x, y, z) in enumerate(pts):
            a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
            tx, ty = _unite(b[0] - a[0], b[1] - a[1])
            px, py = t.place(x, y)
            zz = z + sol(px, py)
            q = r0 * (1.0 if i < n - 1 else 0.55)
            S.extend((px - ty * q, py + tx * q, max(zz - 0.6 * q, zz - z + 0.0002), px + ty * q, py - tx * q, max(zz - 0.6 * q, zz - z + 0.0002), px, py, zz + q))
            UV.extend((0.5, 0.5) * 3)
        for i in range(n - 1):
            k = base + 3 * i
            F.extend(((k, k + 3, k + 5, k + 2), (k + 2, k + 5, k + 4, k + 1), (k + 1, k + 4, k + 3, k)))
        F.append((base + 3 * n - 3, base + 3 * n - 2, base + 3 * n - 1))

    def noeud(x, y, d, q):
        base = len(S) // 3
        nx, ny = -d[1], d[0]
        px, py = t.place(x, y)
        z0 = sol(px, py)
        for s, k in ((-1.0, 0.55), (0.0, 1.0), (1.0, 0.6)):
            for a in range(6):
                c, h = math.cos(a * math.pi / 3), math.sin(a * math.pi / 3)
                S.extend((px + d[0] * s * 1.2 * q + nx * c * k * q, py + d[1] * s * 1.2 * q + ny * c * k * q, z0 + max(0.0002, 0.8 * q + h * k * 0.8 * q)))
                UV.extend((0.5, 0.5))
        for i in range(2):
            for a in range(6):
                k, m = base + 6 * i, (a + 1) % 6
                F.append((k + a, k + m, k + 6 + m, k + 6 + a))
    ze = 0.45 * t.e
    for x, y, d in D:
        nx, ny = -d[1], d[0]
        dev = 0.10 * des * al()
        l = L * (1.0 - 0.14 * des * rnd.random())
        if nouees:
            kx, ky = 0.0125 * (1 + 0.15 * des * al()), 0.0
            cx, cy = x + d[0] * kx, y + d[1] * kx
            for i in range(3):               # les fils sortent de la lisière et se rejoignent au nœud
                e = (i - 1) * pas * 0.30
                fil([(x + nx * e - d[0] * 0.002, y + ny * e - d[1] * 0.002, ze), (cx + nx * e * 0.3, cy + ny * e * 0.3, 0.0022)], ray)
            noeud(cx, cy, d, 0.0034)
            brs = 5
            for i in range(brs):
                e = (i - (brs - 1) / 2.0) / (brs - 1)
                ecart, b = e * pas * 0.9 + 0.003 * des * al(), 0.006 * des * al()
                ll = l * (1.0 - 0.10 * des * rnd.random()) - kx
                pts = []
                for k in range(4):
                    s = k / 3.0
                    w = e * 0.003 * (1 - s) + ecart * s + dev * ll * s * s + b * math.sin(3.0 * s)
                    pts.append((cx + d[0] * ll * s + nx * w, cy + d[1] * ll * s + ny * w, 0.0016 + 0.0012 * rnd.random()))
                fil(pts, ray)
        else:
            b, w1 = 0.008 * des * al(), 0.010 * des * al()
            pts = []
            for k in range(5):
                s = k / 4.0
                w = w1 * s + dev * l * s * s + b * math.sin(3.6 * s)
                z = ze * max(0.0, 1.0 - 5.0 * s) + 0.0014 + 0.002 * rnd.random()
                pts.append((x + d[0] * (l * s - 0.002) + nx * w, y + d[1] * (l * s - 0.002) + ny * w, z))
            fil(pts, ray)
    return _piece("Franges", "frange", S, F, UV)


def nappe_franges(t):
    """(contour, épaisseur) de ce que couvrent les franges, pour les tapis posés dessus ; None sans franges."""
    ou = t.r.get("franges") or "aucune"
    if ou == "aucune":
        return None
    L = float(t.r.get("frange_longueur") or 0.08) * 1.05
    V = onglets(t.P)
    if ou == "tous":
        return [(p[0] - L * v[0], p[1] - L * v[1]) for p, v in zip(t.P, V)], EP_FRANGE + 0.003
    Q = []
    for p, v in zip(t.P, V):
        Q.append((p[0], p[1] - (L if v[1] > 0.3 else -L if v[1] < -0.3 else 0.0)))
    return Q, EP_FRANGE + 0.003


# ----------------------------------------------------------------------------
# Un tapis entier, un assemblage
# ----------------------------------------------------------------------------
def poser(r, x=0.0, y=0.0, angle=0.0):
    """Pose d'un tapis réglé, à empiler avec d'autres."""
    t = Tapis(r)
    # un tapis fait main déborde un peu de son contour : la pose prend le contour déformé
    P = t.P
    if t.def_ is not None:
        P = []
        for i in range(len(t.P)):
            a, b = t.P[i], t.P[(i + 1) % len(t.P)]
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.15))
            P += [t.place(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    # l'ourlet et le galon sont un peu plus hauts que le tissu ; l'ondulation aussi
    p = Pose(P, t.total() + 0.0016 + float(r.get("ondulation") or 0.0), x, y, angle, nappe_franges(t), float(r.get("rampe") or RAMPE))
    p.reglages = r
    return p


def fabriquer(r, pose=None, dessus=()):
    """Pièces d'un tapis, dans son repère. pose : sa Pose, après empiler() ; dessus : les Pose posées par-dessus."""
    t = Tapis(r, pose)
    poils = t.poil != "ras" and r.get("affichage") != "ras"
    out = piece_corps(t, "fond" if poils else "velours")
    if poils:
        Q = [([pose.local(*p) for p in N[0]], k > 0) for q in dessus for k, N in enumerate(q.nappes)] if pose is not None else []
        b = brins(t, Q)
        if b:
            out.append(b)
    f = franges(t)
    if f:
        out.append(f)
    return out


def faces(pieces):
    return sum(len(p["F"]) for p in pieces)
