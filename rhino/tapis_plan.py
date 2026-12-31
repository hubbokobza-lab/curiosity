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
du brin. La couleur du dessin vient donc avec l'image, sans rien calculer brin par brin. Ses normales sont celles du tapis, à
peine penchées de son côté, comme pour l'herbe : il prend la lumière du tapis, pas celle de ses facettes, et de loin le dessin reste entier.
Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import math
import natif
import random

PLAFOND = 600000          # faces de brins au plus par tapis : au-delà, la densité est réduite
LOURD = 450000            # au-delà, la fenêtre conseille le ras seul
FACES = {"brins": 6, "boucle": 3}
LISSE = 0.20              # part du côté de la mèche dans sa normale ; le reste regarde vers le haut
FAMILLES, PAR_FAMILLE = 48, 16     # brins tirés d'avance : seize sens, trois penchants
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


def _pont(A, B, autres):
    """(i, j) : le plus court segment de A[i] à B[j] qui ne traverse aucun contour."""
    C = sorted(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2, i, j) for i, a in enumerate(A) for j, b in enumerate(B))
    for _d, i, j in C:
        a, b = A[i], B[j]
        if not any(_coupe(a, b, L[k - 1], L[k]) or dedans_segment(a, b, L[k]) for L in autres for k in range(len(L))):
            return i, j
    return C[0][1], C[0][2]


def dedans_segment(a, b, q):
    """q est-il sur le segment ab, bouts exclus ?"""
    ux, uy, vx, vy = b[0] - a[0], b[1] - a[1], q[0] - a[0], q[1] - a[1]
    l = ux * ux + uy * uy
    s = ux * vx + uy * vy
    return 1e-9 * l < s < l * (1 - 1e-9) and abs(ux * vy - uy * vx) < 1e-9 * max(1e-9, math.sqrt(l))


def _nets(R, S, bx, by):
    """Morceaux d'une maille de la grille, d'après les contours coupés à son cadre (R : suites d'indices dans S), qui y repassent
    sur eux-mêmes. -> [suite d'indices], chacune un polygone simple, ses trous reliés par une fente."""
    tous, E = set(k for I in R for k in I), {}
    for I in R:
        for q in range(len(I)):
            suite = [I[q - 1], I[q]]
            for axe, L in ((0, bx), (1, by)):
                for c in L:
                    a, b = S[suite[0]], S[suite[-1]]
                    if len(suite) == 2 and abs(a[axe] - c) < 1e-9 and abs(b[axe] - c) < 1e-9:      # sur le cadre : coupé à chaque sommet
                        u, v = a[1 - axe], b[1 - axe]
                        m = [k for k in tous if abs(S[k][axe] - c) < 1e-9 and min(u, v) + 1e-9 < S[k][1 - axe] < max(u, v) - 1e-9]
                        suite[1:1] = sorted(m, key=lambda k: abs(S[k][1 - axe] - u))
            for a, b in zip(suite, suite[1:]):
                if E.get((b, a), 0) > 0:           # aller et retour : rien entre les deux
                    E[(b, a)] -= 1
                else:
                    E[(a, b)] = E.get((a, b), 0) + 1
    sort = {}
    for (a, b), n in E.items():
        if n:
            sort.setdefault(a, []).extend([b] * n)
    pleins, vides = [], []
    while sort:
        a0 = a = min(sort)
        I, d = [], None
        while a in sort:
            L = sort[a]
            if len(L) > 1 and d is not None:       # carrefour : le plus à gauche, pour ne jamais se croiser
                f = lambda b: math.atan2(d[0] * (S[b][1] - S[a][1]) - d[1] * (S[b][0] - S[a][0]), d[0] * (S[b][0] - S[a][0]) + d[1] * (S[b][1] - S[a][1]))
                b = max(L, key=f)
            else:
                b = min(L)
            L.remove(b)
            if not L:
                del sort[a]
            I.append(a)
            d, a = (S[b][0] - S[a][0], S[b][1] - S[a][1]), b
            if a == a0:
                break
        if len(I) > 2:
            s = aire([S[k] for k in I])
            (pleins if s > 0 else vides).append(I)
    for H in sorted(vides, key=lambda H: -max(S[k][0] for k in H)):
        Q = [S[k] for k in H]
        for n, I in enumerate(pleins):
            C = [S[k] for k in I]
            if dedans(C, *Q[0]):
                i, j = _pont(C, Q, [C] + [[S[k] for k in h] for h in vides])
                pleins[n] = I[:i + 1] + H[j:] + H[:j + 1] + I[i:]
                break
    return pleins


def pavage(P, V, pas, trous=()):
    """Polygone P découpé par une grille. V : un vecteur par sommet, repris aux points ajoutés sur le bord ; trous : [(polygone
    tourné à l'inverse, vecteurs)]. -> (sommets, faces, [(indices du bord dans l'ordre, vecteurs)], le contour puis les trous).
    Tout voisin partage ses sommets."""
    x0, y0, x1, y1 = boite(P)
    X, Y = _lignes(x0, x1, pas), _lignes(y0, y1, pas)

    def tour(P, V, ferme=True):            # bord : un sommet de plus à chaque ligne de la grille franchie
        Q, W, n = [], [], len(P)
        for i in range(n if ferme else n - 1):
            cote(Q, W, P[i], P[(i + 1) % n], V[i], V[(i + 1) % n])
        return Q, W

    def cote(Q, W, a, b, va, vb):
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

    x_, y_ = X, Y
    for essai in range(12):                # une ligne qui passe à moins de 0,03 mm d'un sommet ferait une face de largeur nulle dans Rhino : grille décalée
        contours = [tour(P, V)] + [tour(H, U) for H, U in trous]
        if min(math.hypot(C[i][0] - C[i - 1][0], C[i][1] - C[i - 1][1]) for C, _W in contours for i in range(len(C))) > 3e-5:
            break
        d = pas * 0.013 * (essai + 1)
        X, Y = [x_[0]] + [x + d for x in x_[1:-1]] + [x_[-1]], [y_[0]] + [y + 0.7 * d for y in y_[1:-1]] + [y_[-1]]
    S, F, cle = [], [], {}

    def sommet(q):
        k = (int(round(q[0] * 1e6)), int(round(q[1] * 1e6)))
        for kk in (k, (k[0] - 1, k[1]), (k[0] + 1, k[1]), (k[0], k[1] - 1), (k[0], k[1] + 1)):
            if kk in cle:
                return cle[kk]
        cle[k] = len(S)
        S.append(q)
        return cle[k]
    bords = [([sommet(q) for q in C], W) for C, W in contours]
    for j in range(len(Y) - 1):
        bandes = [B for B in (_couper(_couper(C, 1, Y[j], False), 1, Y[j + 1], True) for C, _W in contours) if len(B) > 2]
        for i in range(len(X) - 1):
            R = []
            for B in bandes:
                c = _couper(_couper(B, 0, X[i], False), 0, X[i + 1], True)
                I = [sommet(q) for q in c] if len(c) > 2 else []
                I = [k for q, k in enumerate(I) if k != I[q - 1]]
                if len(I) > 2:
                    R.append(I)
            if len(R) == 1 and len(R[0]) == 4 and len(set(R[0])) == 4:
                coins = [S[k] for k in R[0]]
                if all((coins[t][0] - coins[t - 1][0]) * (coins[(t + 1) % 4][1] - coins[t][1]) -
                       (coins[t][1] - coins[t - 1][1]) * (coins[(t + 1) % 4][0] - coins[t][0]) > 1e-13 for t in range(4)):
                    F.append(tuple(R[0]))
                    continue
            for I in _nets(R, S, (X[i], X[i + 1]), (Y[j], Y[j + 1])):
                F.extend(tuple(I[k] for k in t) for t in _oreilles([S[k] for k in I]))
    return S, F, bords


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
    def __init__(self, P, epaisseur, x=0.0, y=0.0, angle=0.0, franges=None, rampe=RAMPE, trous=()):
        self.x, self.y, self.c, self.s = x, y, math.cos(angle), math.sin(angle)
        self.P = [self.monde(*p) for p in P]
        self.trous = [[self.monde(*p) for p in H] for H in trous]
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


def _nappe(m, P, b, e=0.0, rampe=0.0, trous=(), dessous=None, franges=False):
    m.Ajouter(natif.reels([float(c) for p in P for c in p[:2]]), natif.reels([float(c) for c in b]), float(e), float(rampe),
              natif.reels([float(c) for H in trous for p in H for c in p[:2]]), natif.entiers([len(H) for H in trous]), dessous, bool(franges))


class Appui(object):
    """Hauteur du sol sous un tapis, d'après ceux qui sont dessous (Pose, du premier posé au dernier).
    Au-dessus d'un tapis : son dessus. À côté : une pente douce jusqu'à ce qu'il y a plus bas."""
    def __init__(self, poses, marge=0.03):
        self.poses, self.marge = list(poses), marge
        self._natif = None

    def natif(self):
        """Le même appui dans le plugin (plugin/Formes.cs), ou None. Fait au premier appel : la pile est alors complète."""
        if self._natif is None or self._natif[0] != natif.ACTIF:
            m = natif.moteur("Nappes", 1)
            if m is not None:
                m.Marge = self.marge
                for p in self.poses:
                    dessous = p.appui.natif() if p.appui else None
                    for P, b, e in p.nappes:
                        _nappe(m, P, b, e, p.rampe, p.trous, dessous)
            self._natif = (natif.ACTIF, m)
        return self._natif[1]

    def __call__(self, x, y):
        m = self.natif()
        if m is not None:
            return m.Hauteur(x, y, JEU)
        h = 0.0
        for p in self.poses:
            for P, b, e in p.nappes:
                # une pente ne dépasse jamais cette portée
                porte = self.marge + p.rampe * 0.12
                if x < b[0] - porte or x > b[2] + porte or y < b[1] - porte or y > b[3] + porte:
                    continue
                trou = next((H for H in p.trous if dedans(H, x, y)), None) if p.trous else None
                if trou is None and dedans(P, x, y):
                    t = (p.appui(x, y) if p.appui else 0.0) + e + JEU
                else:
                    d, qx, qy = proche(trou or P, x, y)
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


class Relief(object):
    """Hauteurs d'une surface qui ondule, lues sur une grille {"x0", "y0", "pas", "nx", "h"} et raccordées sans pli."""
    def __init__(self, r):
        self.x0, self.y0, self.pas, self.nx, self.h = float(r["x0"]), float(r["y0"]), float(r["pas"]), int(r["nx"]), r["h"]
        self.ny = len(self.h) // self.nx

    def __call__(self, x, y):
        a, b = (x - self.x0) / self.pas, (y - self.y0) / self.pas
        i, j = max(0, min(self.nx - 2, int(math.floor(a)))), max(0, min(self.ny - 2, int(math.floor(b))))
        u, v = _poids(min(1.0, max(0.0, a - i))), _poids(min(1.0, max(0.0, b - j)))
        s = 0.0
        for q in range(4):
            jj = max(0, min(self.ny - 1, j + q - 1)) * self.nx
            s += v[q] * sum(u[p] * self.h[jj + max(0, min(self.nx - 1, i + p - 1))] for p in range(4))
        return s


def _poids(t):
    """Catmull-Rom : passe par les quatre valeurs, sans pli d'une maille à l'autre."""
    return (0.5 * t * (-1 + t * (2 - t)), 0.5 * (2 + t * t * (3 * t - 5)), 0.5 * t * (1 + t * (4 - 3 * t)), 0.5 * t * t * (t - 1))


PENTE_MAXI, RAYON_MINI = 20.0, 0.60       # degrés, mètres : au-delà, un tapis posé ne suivrait pas la surface


def relever(points, n, contour_, trous=()):
    """Surface donnée par une grille de points [(x, y, z)] (rangs de n) -> (relief, raison du refus) ; l'un des deux est None.
    points est dans le repère du tapis. Seul ce qui est dans le contour est jugé."""
    m = len(points) // n
    x0, y0, x1, y1 = boite(contour_)
    pas = max(0.05, max(x1 - x0, y1 - y0) / 28.0)
    nx, ny = int(math.ceil((x1 - x0) / pas)) + 3, int(math.ceil((y1 - y0) / pas)) + 3
    x0, y0 = x0 - pas, y0 - pas
    G = [None] * (nx * ny)
    for j in range(m - 1):
        for i in range(n - 1):
            a, b, c, d = points[j * n + i], points[j * n + i + 1], points[(j + 1) * n + i + 1], points[(j + 1) * n + i]
            for t in ((a, b, c), (a, c, d)):
                (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
                s = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
                if abs(s) < 1e-14:
                    continue
                for q in range(max(0, int(math.ceil((min(ay, by, cy) - y0) / pas - 1e-6))), min(ny - 1, int((max(ay, by, cy) - y0) / pas + 1e-6)) + 1):
                    for p in range(max(0, int(math.ceil((min(ax, bx, cx) - x0) / pas - 1e-6))), min(nx - 1, int((max(ax, bx, cx) - x0) / pas + 1e-6)) + 1):
                        x, y = x0 + p * pas, y0 + q * pas
                        u = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / s
                        v = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / s
                        if u < -1e-6 or v < -1e-6 or u + v > 1 + 1e-6:
                            continue
                        z = az + u * (bz - az) + v * (cz - az)
                        k = q * nx + p
                        if G[k] is not None and abs(G[k] - z) > 0.25 * pas:
                            return None, u"La surface passe par-dessus elle-même : un tapis ne la suivrait pas."
                        G[k] = z
    if not any(z is not None for z in G):
        return None, u"La surface est illisible."
    while None in G:                       # autour de la surface, on la prolonge de proche en proche
        H = list(G)
        for q in range(ny):
            for p in range(nx):
                if G[q * nx + p] is not None:
                    continue
                L = []
                for dp, dq in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    p1, q1, p2, q2 = p + dp, q + dq, p + 2 * dp, q + 2 * dq
                    if 0 <= p1 < nx and 0 <= q1 < ny and G[q1 * nx + p1] is not None:
                        z = G[q1 * nx + p1]
                        z2 = G[q2 * nx + p2] if 0 <= p2 < nx and 0 <= q2 < ny else None
                        L.append(z if z2 is None else 2 * z - z2)
                if L:
                    H[q * nx + p] = sum(L) / len(L)
        G = H
    pente, courbe = 0.0, 0.0
    for q in range(1, ny - 1):
        for p in range(1, nx - 1):
            x, y = x0 + p * pas, y0 + q * pas
            if not dedans(contour_, x, y) or any(dedans(T, x, y) for T in trous):
                continue
            k = q * nx + p
            gx, gy = (G[k + 1] - G[k - 1]) / (2 * pas), (G[k + nx] - G[k - nx]) / (2 * pas)
            pente = max(pente, math.hypot(gx, gy))
            courbe = max(courbe, abs(G[k + 1] + G[k - 1] - 2 * G[k]) / pas ** 2, abs(G[k + nx] + G[k - nx] - 2 * G[k]) / pas ** 2)
    if math.degrees(math.atan(pente)) > PENTE_MAXI:
        return None, u"La surface est trop en pente par endroits (%d degrés, %d au plus) : un tapis n'y tiendrait pas à plat." % (round(math.degrees(math.atan(pente))), PENTE_MAXI)
    if courbe > 1.0 / RAYON_MINI:
        return None, u"La surface se plie trop fort (rayon d'environ %d cm, %d au moins) : le tapis ne suit qu'une ondulation douce." % (round(100.0 / courbe), round(100 * RAYON_MINI))
    return {"x0": round(x0, 4), "y0": round(y0, 4), "pas": round(pas, 6), "nx": nx, "h": [round(z, 4) for z in G]}, None


class Tapis(object):
    """Réglages lus une fois, et les fonctions communes aux pièces."""
    def __init__(self, r, pose=None):
        self.r = r
        g = lambda n, d: d if r.get(n) in (None, "") else r[n]
        self.P = contour(g("forme", "rectangle"), float(g("largeur", 2.0)), float(g("longueur", 3.0)), r.get("points"))
        self.b = boite(self.P)
        # les trous tournent à l'inverse du contour : rentrer dans la matière se fait du même côté
        self.trous = [H if aire(H) < 0 else H[::-1] for H in ([(float(p[0]), float(p[1])) for p in H] for H in r.get("trous") or ())] if g("forme", "rectangle") == "courbe" else []
        self.relief = Relief(r["relief"]) if r.get("relief") and g("forme", "rectangle") == "courbe" else None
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

    def contours(self, d=0.0):
        """Le contour, puis les trous, rentrés de d dans la matière : [(polygone, vecteurs de retrait)]."""
        out = []
        for P in [self.P] + self.trous:
            V = onglets(P)
            out.append(([(p[0] + d * v[0], p[1] + d * v[1]) for p, v in zip(P, V)] if d else P, V))
        return out

    def aire(self):
        return aire(self.P) + sum(aire(H) for H in self.trous)

    def sol(self, x, y):
        """Hauteur du dessous du tissu en un point de son repère."""
        z = self.ond(x, y) if self.ond else 0.0
        if self.relief is not None:
            return z + self.relief(x, y)
        if self.appui is not None:
            z = max(z * 0.5, 0.0) + self.appui(*self.pose.monde(x, y))
        return z

    def uv(self, x, y):
        b = self.b
        return (x - b[0]) / (b[2] - b[0]), (y - b[1]) / (b[3] - b[1])

    def pas(self):
        if self.appui is not None and self.appui.poses:
            return 0.024
        if self.ond is not None or self.relief is not None:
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
    d0 = prof[0][0]
    C = t.contours(d0)
    pas = t.pas()
    S2, F2, bords = pavage(C[0][0], C[0][1], pas, C[1:])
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

    def anneau(k, u=None):
        """Un tour par contour, à l'étape k du profil."""
        d, z = prof[k]
        return [[point(S2[i][0] + (d - d0) * w[0], S2[i][1] + (d - d0) * w[1], z, u) for i, w in zip(bord, W)] for bord, W in bords]

    def relier(A, B):
        for a, b in zip(A, B):
            n = len(a)
            F.extend((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]) for i in range(n))
    out = []
    if coupe is None:
        prec = [[haut[i] for i in bord] for bord, _W in bords]
        for k in range(1, len(prof)):
            a = anneau(k)
            relier(prec, a)
            prec = a
        out.append(_piece("Tapis", mat, S, F, UV))
        S, UV, F = [], [], []
    else:
        out.append(_piece("Tapis", mat, S, F, UV))
        S, UV, F = [], [], []
        prec = anneau(0)
        for k in range(1, len(prof)):
            a = anneau(k)
            relier(prec, a)
            prec = a
        out.append(_piece("Galon" if t.bord == "galon" else "Ourlet", "bord", S, F, UV))
        S, UV, F = [], [], []
    # dessous : même découpage, retourné ; le dernier anneau du bord et le pourtour du dessous
    bas = [point(x, y, 0.0) for x, y in S2]
    F.extend(tuple(bas[i] for i in reversed(f)) for f in F2)
    relier(anneau(len(prof) - 1), [[bas[i] for i in bord] for bord, _W in bords])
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
    s = max(1e-6, t.aire())
    voulus = s * float(r.get("poil_densite") or 12000.0)
    f = FACES[t.poil]
    n = min(voulus, PLAFOND / float(f))
    return {"voulus": int(voulus) * f, "faces": int(n) * f, "brins": int(n), "densite": n / s, "reduit": n < voulus * 0.999}


def brins(t, dessus=()):
    """[maillage] : un seul pour tous les brins, ou un par laine quand r["_cases"] = (nx, ny, cases) donne le dessin. dessus : [(contour dans le repère du tapis, franges ?, trous)] des
    tapis posés par-dessus ; il n'y pousse rien, et les brins de leur bord se couchent."""
    c = compte(t.r)
    if not c["brins"]:
        return []
    r = t.r
    rnd = random.Random(t.graine * 1009 + 17)
    alea, H = rnd.random, t.haut
    boucle = t.poil == "boucle"
    pas = 1.0 / math.sqrt(c["densite"])
    larg = float(r.get("poil_largeur") or 0.005) if not boucle else max(0.0045, 0.62 * pas)
    larg = min(max(larg, 0.8 * pas), 1.6 * pas) if not boucle else larg          # ni trous entre les mèches, ni gros bâtons
    incl = math.tan(math.radians(min(65.0, float(r.get("poil_inclinaison") or 0.0))))
    direc = math.radians(float(r.get("poil_direction") if r.get("poil_direction") is not None else -90.0))
    desordre = float(r.get("poil_desordre") if r.get("poil_desordre") is not None else 0.6)
    gx, gy = incl * math.cos(direc), incl * math.sin(direc)
    # bibliothèque de formes : un brin est tiré dedans, bien plus vite que de le calculer. Une famille penche d'un côté.
    formes = []
    for k_ in range(FAMILLES * PAR_FAMILLE):
        fam = k_ // PAR_FAMILLE
        a, pen = 6.2832 * alea(), desordre * (0.25, 0.65, 1.05)[fam % 3]
        z_ = 6.2832 * (fam // 3) / (FAMILLES // 3)
        lx = gx + pen * math.cos(z_) + desordre * 0.45 * (alea() - 0.5)
        ly = gy + pen * math.sin(z_) + desordre * 0.45 * (alea() - 0.5)
        h = H * (1.0 - 0.30 * desordre * alea())
        h *= 1.0 / math.sqrt(1.0 + 0.6 * (lx * lx + ly * ly))        # un brin couché n'est pas plus long
        f, nn = [], []
        if boucle:                      # une arche large, qui part du pied et y revient
            wx, wy = 0.5 * larg * math.cos(a), 0.5 * larg * math.sin(a)
            ux, uy = 0.55 * larg * -math.sin(a), 0.55 * larg * math.cos(a)
            ex, ey = 0.35 * lx * h, 0.35 * ly * h
            for q, z, e_ in ((-1.0, -0.001, 0.0), (-0.72, 0.78 * h, 0.7), (0.72, 0.78 * h, 0.7), (1.0, -0.001, 0.0)):
                for s in (-1.0, 1.0):
                    f.append((q * ux + s * wx + e_ * ex, q * uy + s * wy + e_ * ey, z + (0.22 * h if abs(q) < 0.9 and s > 0 else 0.12 * h if abs(q) < 0.9 else 0.0)))
                    nn.append(_norme(LISSE * (q * ux + s * wx) / larg, LISSE * (q * uy + s * wy) / larg, 1.0))
        else:
            # une mèche de laine : trois pans, courbée à mi-hauteur, effilée. Un ruban plat montrerait son envers, éclairé à l'envers
            R = 0.5 * larg
            px_, py_ = 0.22 * lx, 0.22 * ly                          # la courbure se voit un peu dans la lumière, zone par zone
            for q, z, e_ in ((1.0, -0.001, 0.0), (0.92, 0.62 * h, 0.40)):
                for i in range(3):
                    ux, uy = math.cos(a + 2.0944 * i), math.sin(a + 2.0944 * i)
                    f.append((e_ * lx * h + q * R * ux, e_ * ly * h + q * R * uy, z))
                    nn.append(_norme(LISSE * ux + e_ * px_, LISSE * uy + e_ * py_, 1.0))
            f.append((lx * h, ly * h, h))
            nn.append(_norme(px_, py_, 1.0))
        formes.append((f, [z for m in nn for z in m]))
    # l'ombre au pied : l'image d'un nœud est claire au milieu, sombre au coin ; la mèche va du coin (pied) au milieu (pointe)
    kx, ky = r.get("_noeuds") or (0, 0)
    ombre = (0.44, 0.44, 0.44, 0.2, 0.2, 0.2, 0.0) if not boucle else (0.44, 0.44, 0.0, 0.0, 0.0, 0.0, 0.44, 0.44)
    zones = [(rnd.uniform(5.0, 9.0), rnd.uniform(5.0, 9.0), rnd.uniform(0, 6.28)), (rnd.uniform(-22.0, -12.0), rnd.uniform(12.0, 22.0), rnd.uniform(0, 6.28)),
             (rnd.uniform(30.0, 55.0), rnd.uniform(-55.0, 55.0), rnd.uniform(0, 6.28))]
    sin, tour = math.sin, FAMILLES // 3
    ns = len(formes[0][0])
    I = [C for C, _V in t.contours(retrait_poils(t) + 0.12 * pas)]
    x0, y0, x1, y1 = boite(I[0])
    # une pièce par laine : à sa couleur, elle montre le dessin même hors du mode Rendu, et Rhino en trace les arêtes de cette couleur
    cas = r.get("_cases")
    lots, seul = {}, ([], [], [])
    b = t.b
    ku, kv = 1.0 / (b[2] - b[0]), 1.0 / (b[3] - b[1])
    ny = max(1, int(round((y1 - y0) / pas)))
    plat = t.appui is None and t.ond is None and t.relief is None
    # la hauteur du sol est lue sur une grille, pas brin par brin
    sol = None if plat else _grille(t, x0, y0, x1, y1, 0.02 if t.appui is not None else 0.06)
    # près d'un tapis posé dessus, un brin se couche d'autant plus qu'il en est proche : sa pointe ne l'atteint jamais.
    # Sous ses franges, et sous l'extrême bord, il est écrasé plus bas que l'épaisseur vue par le tapis du dessus.
    gene = [(q[0], boite(q[0]), q[1], q[2] if len(q) > 2 else ()) for q in dessus]
    bas = 0.8 * ECRASE
    marge = max(0.5 * larg, 0.55 * larg if boucle else 0.0) * 1.42 + 0.002
    lean = max(math.hypot(w[0], w[1]) for f, _n in formes for w in f) if gene else 1.0
    portee = marge + lean
    voisins = natif.moteur("Nappes", 1) if gene else None
    if voisins is not None:
        for Q, bb, fr, vides in gene:
            _nappe(voisins, Q, bb, trous=vides, franges=fr)
    for j in range(ny):
        yj = y0 + (y1 - y0) * (j + 0.5) / ny
        ab = intervalles(I[0], yj) if len(I) == 1 else sorted(x for C in I for x in intervalles(C, yj))
        for q in range(0, len(ab) - 1, 2):
            n = int(round((ab[q + 1] - ab[q]) / pas))
            dec = alea()
            for i in range(n):
                x = ab[q] + (ab[q + 1] - ab[q]) * (i + 0.15 + 0.7 * ((dec + 0.618 * j) % 1.0 if 0 < i < n - 1 else 0.5)) / n + 0.6 * pas * (alea() - 0.5)
                y = yj + 0.8 * pas * (alea() - 0.5)
                u, v = (x - b[0]) * ku, (y - b[1]) * kv
                px, py = (x, y) if t.def_ is None else t.place(x, y)
                # le sens et le penchant glissent doucement d'une zone à l'autre, avec un rien de désordre
                w1, w2, w3 = [sin(p_ * px + q_ * py + o_) for p_, q_, o_ in zones]
                t_ = 0.5 + 0.35 * (w1 + 0.7 * w2) + 0.12 * w3 + 0.10 * alea()
                g_ = 1.5 + 1.1 * w2 * w1 + 0.9 * w3 + 0.8 * (alea() - 0.5)
                fam = 3 * (int(t_ * tour) % tour) + (0 if g_ < 1.0 else 1 if g_ < 2.0 else 2)
                f, nn = formes[fam * PAR_FAMILLE + int(alea() * PAR_FAMILLE)]
                k = 1.0
                if voisins is not None:
                    k = voisins.Gene(px, py, portee, marge, lean, bas)
                for Q, bb, fr, vides in gene if voisins is None else ():
                    if px < bb[0] - portee or px > bb[2] + portee or py < bb[1] - portee or py > bb[3] + portee:
                        continue
                    vide = next((H for H in vides if dedans(H, px, py)), None)
                    d = proche(vide or Q, px, py)[0]
                    if vide is None and dedans(Q, px, py):
                        if not fr and d > 0.008:
                            k = 0.0
                            break
                        d = 0.0
                    k = min(k, max(bas, (d - marge) / lean))
                if k == 0.0:
                    continue
                z = t.e if plat else t.e + sol(px, py)
                if cas is None:
                    S, UV, N = seul
                else:
                    c_ = cas[2][min(cas[1] - 1, max(0, int((1.0 - v) * cas[1]))) * cas[0] + min(cas[0] - 1, max(0, int(u * cas[0])))]
                    if c_ not in lots:
                        lots[c_] = ([], [], [])
                    S, UV, N = lots[c_]
                if k < 1.0:
                    for w in f:
                        q_ = k if w[2] > 0.0 else 1.0
                        S += (px + w[0] * q_, py + w[1] * q_, z + w[2] * q_)
                else:
                    for w in f:
                        S += (px + w[0], py + w[1], z + w[2])
                if t.relief is None:
                    N += nn
                else:                      # sur une surface qui ondule, la lumière est celle de la pente
                    gx_, gy_ = 20.0 * (sol(px + 0.025, py) - sol(px - 0.025, py)), 20.0 * (sol(px, py + 0.025) - sol(px, py - 0.025))
                    for q_ in range(0, len(nn), 3):
                        N += _norme(nn[q_] - gx_, nn[q_ + 1] - gy_, nn[q_ + 2])
                if kx:
                    u, v = (int(u * kx) + 0.5) / kx, (int(v * ky) + 0.5) / ky
                    for o_ in ombre:
                        UV += (u - o_ / kx, v - o_ / ky)
                else:
                    UV += (u, v) * ns
    out = []
    for c_, (S, UV, N) in sorted(lots.items()) if cas is not None else [(None, seul)]:
        nb = len(S) // (3 * ns)
        if boucle:
            F = [q for k in range(0, nb * 8, 8) for q in ((k, k + 1, k + 3, k + 2), (k + 2, k + 3, k + 5, k + 4), (k + 4, k + 5, k + 7, k + 6))]
        else:
            F = [q for k in range(0, nb * 7, 7) for q in ((k, k + 1, k + 4, k + 3), (k + 1, k + 2, k + 5, k + 4), (k + 2, k, k + 3, k + 5), (k + 3, k + 4, k + 6), (k + 4, k + 5, k + 6), (k + 5, k + 3, k + 6))]
        out.append(dict(_piece("Boucles" if boucle else "Poils", "velours", S, F, UV, N), laine=c_))
    return out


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
    p = Pose(P, t.total() + 0.0016 + float(r.get("ondulation") or 0.0), x, y, angle, nappe_franges(t), float(r.get("rampe") or RAMPE), t.trous)
    p.reglages = r
    return p


def fabriquer(r, pose=None, dessus=()):
    """Pièces d'un tapis, dans son repère. pose : sa Pose, après empiler() ; dessus : les Pose posées par-dessus."""
    t = Tapis(r, pose)
    poils = t.poil != "ras" and r.get("affichage") != "ras"
    out = piece_corps(t, "fond" if poils else "velours")
    if poils:
        Q = [([pose.local(*p) for p in N[0]], k > 0, [[pose.local(*p) for p in H] for H in q.trous]) for q in dessus for k, N in enumerate(q.nappes)] if pose is not None else []
        out += brins(t, Q)
    f = franges(t)
    if f:
        out.append(f)
    return out


def faces(pieces):
    return sum(len(p["F"]) for p in pieces)
