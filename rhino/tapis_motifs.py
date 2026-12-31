# -*- coding: utf-8 -*-
"""Tapis : les modèles, dessinés par le code sur la grille des nœuds. Python pur, aucun import de Rhino.

Motifs traditionnels (berbères, persans, caucasiens, turkmènes, kilims, Art déco, années 70) composés ici ; aucun tapis
d'éditeur, aucune image. Chaque nœud est d'une seule laine : une courbe se dessine donc en escalier, comme sur un vrai tapis.
Les cotes sont en mètres, l'origine au centre, y vers le haut ; un motif garde sa taille et se répète plus ou moins quand le
tapis change de format. Les bordures suivent le contour, droit ou courbe.

Ajouter un modèle : une fonction f(T, g) qui peint la Toile T (g : tirage), et une ligne dans MODELES.
Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import math
import random
import tapis_laine as LA
import tapis_trame as TR

VERSION = "2"
PI = math.pi


# ----------------------------------------------------------------------------
# Toile
# ----------------------------------------------------------------------------
class Toile(object):
    def __init__(self, l, h, nx, ny, fond=0, P=None):
        self.l, self.h, self.nx, self.ny = l, h, nx, ny
        self.kx, self.ky = nx / l, ny / h
        self.g = bytearray([fond]) * (nx * ny)
        self.P = P                       # contour, s'il n'est pas le rectangle
        self.noeud = 1.0 / self.kx       # côté d'un nœud, en mètres

    # -- cases
    def col(self, x):
        return (x + self.l / 2.0) * self.kx - 0.5

    def lig(self, y):
        return (self.h / 2.0 - y) * self.ky - 0.5

    def x(self, i):
        return (i + 0.5) / self.kx - self.l / 2.0

    def y(self, j):
        return self.h / 2.0 - (j + 0.5) / self.ky

    def poly(self, contours, c):
        """Surface d'un polygone, ou de plusieurs (trous : règle pair-impair)."""
        if not contours:
            return
        if not isinstance(contours[0][0], (tuple, list)):
            contours = [contours]
        cotes, nx, g = {}, self.nx, self.g
        for P in contours:
            ax, ay = self.col(P[-1][0]), self.lig(P[-1][1])
            for q in P:
                bx, by = self.col(q[0]), self.lig(q[1])
                if ay != by:
                    (x0, y0, x1, y1) = (ax, ay, bx, by) if ay < by else (bx, by, ax, ay)
                    j0, j1 = max(0, int(math.ceil(y0))), min(self.ny - 1, int(math.ceil(y1)) - 1)
                    if j1 >= j0:
                        p = (x1 - x0) / (y1 - y0)
                        for j in range(j0, j1 + 1):
                            cotes.setdefault(j, []).append(x0 + p * (j - y0))
                ax, ay = bx, by
        car = bytearray([c])
        for j, L in cotes.items():
            L.sort()
            for k in range(0, len(L) - 1, 2):
                a, b = max(0, int(math.ceil(L[k]))), min(nx - 1, int(math.floor(L[k + 1])))
                if b >= a:
                    g[j * nx + a:j * nx + b + 1] = car * (b - a + 1)

    def disque(self, x, y, r, c, ry=None):
        n = max(8, min(48, int(8 + r * self.kx)))
        ry = ry or r
        self.poly([(x + r * math.cos(2 * PI * i / n), y + ry * math.sin(2 * PI * i / n)) for i in range(n)], c)

    def ligne(self, P, e, c, ferme=False):
        """Trait d'épaisseur e, au moins un nœud."""
        e = max(e, 1.05 * self.noeud) / 2.0
        Q = list(P) + ([P[0]] if ferme else [])
        for a, b in zip(Q, Q[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            l = math.hypot(dx, dy)
            if l < 1e-9:
                continue
            ux, uy = dx / l * e, dy / l * e
            self.poly([(a[0] - uy - 0.6 * ux, a[1] + ux - 0.6 * uy), (a[0] + uy - 0.6 * ux, a[1] - ux - 0.6 * uy),
                       (b[0] + uy + 0.6 * ux, b[1] - ux + 0.6 * uy), (b[0] - uy + 0.6 * ux, b[1] + ux + 0.6 * uy)], c)

    def rect(self, x0, y0, x1, y1, c):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c)

    def champ(self, f, x0=None, y0=None, x1=None, y1=None):
        """f(x, y) -> laine ou None, nœud par nœud."""
        i0, i1 = 0 if x0 is None else max(0, int(math.ceil(self.col(x0)))), self.nx - 1 if x1 is None else min(self.nx - 1, int(self.col(x1)))
        j0, j1 = 0 if y1 is None else max(0, int(math.ceil(self.lig(y1)))), self.ny - 1 if y0 is None else min(self.ny - 1, int(self.lig(y0)))
        X, g = [(i, self.x(i)) for i in range(i0, i1 + 1)], self.g
        for j in range(j0, j1 + 1):
            y, o = self.y(j), j * self.nx
            for i, x in X:
                c = f(x, y)
                if c is not None:
                    g[o + i] = c

    def miroir(self, en_x=True, en_y=True):
        """Le quart en haut à droite est repris sur les trois autres."""
        nx, ny, g = self.nx, self.ny, self.g
        if en_x:
            m = nx // 2
            for j in range(ny):
                o = j * nx
                g[o:o + m] = bytearray(reversed(g[o + nx - m:o + nx]))
        if en_y:
            for j in range(ny // 2):
                g[(ny - 1 - j) * nx:(ny - j) * nx] = g[j * nx:(j + 1) * nx]

    # -- bordures
    def bandes(self, liste, d0=0.0):
        """Bordures emboîtées depuis le bord : [dict(l=largeur, fond=laine, per=période, motif=f(t), coin=f(t))].
        motif peint une tuile per × l, l'intérieur du tapis en haut ; coin, un carré l × l dont l'angle du tapis est en bas à
        gauche. Une tuile est répétée un nombre entier de fois. Rend la largeur totale."""
        d = d0
        for b in liste:
            (self._bande_droite if self.P is None else self._bande_courbe)(b, d)
            d += b["l"]
        return d

    def _tuile(self, l, h, b, f):
        t = Toile(l, h, max(1, int(round(l * self.kx))), max(1, int(round(h * self.kx))), b.get("fond", 0))
        if f:
            f(t)
        return t

    def _bande_droite(self, b, d):
        w, L, H, nx, ny, g = b["l"], self.l, self.h, self.nx, self.ny, self.g
        per = b.get("per")
        cote = {}
        for nom, long_ in (("h", L - 2 * (d + w)), ("v", H - 2 * (d + w))):
            if long_ <= 0:
                return
            if per:
                n = max(1, int(round(long_ / per)))
                if b.get("impair") and n % 2 == 0:
                    n += 1
                cote[nom] = (long_, long_ / n, self._tuile(long_ / n, w, b, b.get("motif")))
            else:
                cote[nom] = (long_, None, None)
        coin = self._tuile(w, w, b, b.get("coin")) if per else None
        fond = b.get("fond", 0)
        i0, i1 = int(math.ceil(self.col(-L / 2 + d))), int(math.floor(self.col(L / 2 - d)))
        X = []
        for i in range(max(0, i0), min(nx - 1, i1) + 1):
            x = self.x(i)
            X.append((i, x, L / 2 - abs(x) - d))
        for j in range(ny):
            y = self.y(j)
            dy = H / 2 - abs(y) - d
            if dy < 0:
                continue
            o = j * nx
            for i, x, dx in X:
                if dy >= w and dx >= w:
                    continue
                if per is None:
                    g[o + i] = fond
                elif dy < w and dx < w:
                    t = coin
                    g[o + i] = t.g[max(0, min(t.ny - 1, t.ny - 1 - int(dy * self.kx))) * t.nx + min(t.nx - 1, int(dx * self.kx))]
                else:
                    if dy < w:
                        (lo, p, t), s, q = cote["h"], x if y > 0 else -x, dy
                    else:
                        (lo, p, t), s, q = cote["v"], -y if x > 0 else y, dx
                    if b.get("face"):            # motif orienté : les deux moitiés se font face
                        s = abs(s) if (lo / p) % 2 < 0.5 or (lo / p) % 2 > 1.5 else s
                    u = ((s + lo / 2) % p) / p
                    g[o + i] = t.g[max(0, min(t.ny - 1, t.ny - 1 - int(q * self.kx))) * t.nx + min(t.nx - 1, int(u * t.nx))]

    def _bords(self, prof):
        """Cases à moins de prof du contour : {case: (distance, abscisse le long du contour)}. Calculé une fois."""
        c = getattr(self, "_b", None)
        if c is not None and c[0] >= prof:
            return c[1], c[2]
        P, D, s, nx = self.P, {}, 0.0, self.nx
        for k in range(len(P)):
            a, b = P[k], P[(k + 1) % len(P)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            l = math.hypot(dx, dy)
            if l < 1e-9:
                continue
            ux, uy = dx / l, dy / l
            i0, i1 = max(0, int(self.col(min(a[0], b[0]) - prof))), min(nx - 1, int(self.col(max(a[0], b[0]) + prof)) + 1)
            j0, j1 = max(0, int(self.lig(max(a[1], b[1]) + prof))), min(self.ny - 1, int(self.lig(min(a[1], b[1]) - prof)) + 1)
            for j in range(j0, j1 + 1):
                y = self.y(j) - a[1]
                for i in range(i0, i1 + 1):
                    x = self.x(i) - a[0]
                    t = x * ux + y * uy
                    t = 0.0 if t < 0 else l if t > l else t
                    d = math.hypot(x - t * ux, y - t * uy)
                    if d <= prof:
                        q = D.get(j * nx + i)
                        if q is None or d < q[0]:
                            D[j * nx + i] = (d, s + t)
            s += l
        self._b = (prof, D, s)
        return D, s

    def _bande_courbe(self, b, d):
        D, S = self._bords(max(0.45, d + b["l"]))
        w, per, g, fond = b["l"], b.get("per"), self.g, b.get("fond", 0)
        if per:
            p = S / max(1, int(round(S / per)))
            t = self._tuile(p, w, b, b.get("motif"))
        for c, (dd, s) in D.items():
            q = dd - d
            if 0 <= q < w:
                g[c] = fond if per is None else t.g[max(0, t.ny - 1 - int(q * self.kx)) * t.nx + min(t.nx - 1, int((s % p) / p * t.nx))]


# ----------------------------------------------------------------------------
# Formes
# ----------------------------------------------------------------------------
def tr(P, x=0.0, y=0.0, a=0.0, k=1.0, mir=False):
    c, s = k * math.cos(a), k * math.sin(a)
    m = -1.0 if mir else 1.0
    return [(x + c * m * p[0] - s * p[1], y + s * m * p[0] + c * p[1]) for p in P]


def losange(x, y, a, b):
    return [(x + a, y), (x, y + b), (x - a, y), (x, y - b)]


def octogone(x, y, a, b, t=0.42):
    """Octogone de demi-côtés a et b, aux coins coupés."""
    u, v = a * (1 - t), b * (1 - t)
    return [(x + a, y - v), (x + a, y + v), (x + u, y + b), (x - u, y + b), (x - a, y + v), (x - a, y - v), (x - u, y - b), (x + u, y - b)]


def gradins(a, b, n):
    """Losange à gradins de demi-axes a, b, à n marches."""
    q = []
    for i in range(n):
        q += [(a * (n - i) / n, b * i / n), (a * (n - i) / n, b * (i + 1) / n)]
    P = q + [(-x, y) for x, y in reversed(q)]
    return P + [(-x, -y) for x, y in P]


def lobe(r, n, creux=0.25, p=1.0, ry=None, m=None, phase=0.0):
    """Rosace à n lobes."""
    m = m or n * 8
    out = []
    for i in range(m):
        a = 2 * PI * i / m
        q = 1.0 - creux + creux * abs(math.cos(n * a / 2.0 + phase)) ** p
        out.append((r * q * math.cos(a), (ry or r) * q * math.sin(a)))
    return out


def courbe(P, n=8):
    """Courbe lisse par ces points (Catmull-Rom)."""
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for k in range(n):
            t = k / float(n)
            out.append(tuple(0.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t ** 3) for q in (0, 1)))
    return out + [P[-1]]


def feuille(T, x, y, l, a, c, trait=None, courbure=0.25, large=0.17):
    """Feuille lancéolée, un peu courbe, qui part de (x, y) dans la direction a."""
    H, B = [], []
    for i in range(9):
        t = i / 8.0
        w = large * math.sin(PI * t ** 0.8)
        d = courbure * t * t
        H.append((t, d + w))
        B.append((t, d - w))
    P = H + B[::-1]
    if trait is not None:
        e = 1.3 * T.noeud / l
        G = [(-e, 0)] + [(p[0], p[1] + e) for p in H] + [(1 + 1.5 * e, courbure)] + [(p[0], p[1] - e) for p in B[::-1]]
        T.poly(tr(G, x, y, a, l), trait)
    T.poly(tr(P, x, y, a, l), c)


def fleur(T, x, y, r, c, coeur, trait=None, n=5, a=0.0):
    if trait is not None:
        T.poly(tr(lobe(r + 1.2 * T.noeud, n, 0.24), x, y, a), trait)
    T.poly(tr(lobe(r, n, 0.30), x, y, a), c)
    T.disque(x, y, max(0.36 * r, 0.8 * T.noeud), coeur)


def rosace(T, x, y, r, cs, n=8, a=0.0):
    """Rosace emboîtée ; cs : laines du dehors vers le cœur."""
    k = len(cs)
    for i, c in enumerate(cs):
        q = r * (1.0 - i / float(k)) ** 0.9
        T.poly(tr(lobe(q, n, 0.22 if i < 2 else 0.30, 0.8), x, y, a + (PI / n if i % 2 and i > 1 else 0.0)), c)


def palmette(T, x, y, r, a, cs, n=7):
    """Palmette persane, ouverte vers a : cs = (trait, pétales, revers, cœur, calice)."""
    def eventail(k, creux, bas):
        P = []
        m = n * 6
        for i in range(m + 1):
            t = -1.0 + 2.0 * i / m
            th = t * 2.15
            q = k * (1.0 - creux + creux * abs(math.cos(n * PI * t / 2.0)) ** 0.7) * (1.0 - 0.30 * abs(t) ** 2.2) * (1.12 if abs(t) < 1.0 / n else 1.0)
            P.append((q * math.cos(th), q * 0.86 * math.sin(th)))
        return P + [(-bas, 0.0)]
    e = 1.3 * T.noeud / r
    T.poly(tr(eventail(1.0 + e, 0.20, 0.62 + e), x, y, a, r), cs[0])
    T.poly(tr(eventail(1.0, 0.24, 0.60), x, y, a, r), cs[1])
    T.poly(tr(eventail(0.72 + 0.4 * e, 0.16, 0.42), x, y, a, r), cs[0])
    T.poly(tr(eventail(0.72 - 0.3 * e, 0.20, 0.40), x, y, a, r), cs[2])
    T.poly(tr([(0.46, 0), (0.18, 0.24), (-0.16, 0.13), (-0.26, 0), (-0.16, -0.13), (0.18, -0.24)], x, y, a, r), cs[3])
    for s in (1, -1):                    # calice
        T.poly(tr([(-0.55, 0), (-0.40, 0.10 * s), (-0.22, 0.52 * s), (-0.46, 0.42 * s)], x, y, a, r), cs[4])


def rinceau(T, x, y, r, a0, sens, cs, tours=1.35, e=0.0):
    """Tige en spirale autour de (x, y), avec ses feuilles et ses fleurs, et une palmette au centre.
    cs = (tige, feuille, fleur 1, cœur 1, fleur 2, cœur 2, trait)."""
    N = 44
    P = []
    for i in range(N + 1):
        t = i / float(N)
        q, a = r * (1.0 - 0.80 * t ** 0.85), a0 + sens * 2 * PI * tours * t
        P.append((x + q * math.cos(a), y + q * math.sin(a), a, q))
    T.ligne([p[:2] for p in P], e or 1.5 * T.noeud, cs[0])
    for k, i in enumerate(range(3, N - 5, 5)):
        px, py, a, q = P[i]
        s = 1 if k % 2 else -1
        dehors = a if s > 0 else a + PI
        l = 0.40 * r * (0.55 + 0.45 * q / r)
        if k % 3 == 1:
            d = 0.17 * r
            T.ligne([(px, py), (px + d * math.cos(dehors), py + d * math.sin(dehors))], 1.1 * T.noeud, cs[0])
            fleur(T, px + d * math.cos(dehors), py + d * math.sin(dehors), 0.115 * r, cs[2 + 2 * ((k // 3) % 2)], cs[3 + 2 * ((k // 3) % 2)], cs[6], 5, a)
        else:
            feuille(T, px, py, l, dehors + sens * 0.85, cs[1], None, 0.22 * sens * s, 0.15)
    return P[-1]


def botte(k=1.0):
    """Contour d'un boteh : une goutte ventrue dont la pointe se recourbe. Haut de 1, posé sur sa base."""
    G = courbe([(0.0, 0.0), (-0.28, 0.10), (-0.40, 0.34), (-0.33, 0.60), (-0.17, 0.83), (0.02, 1.0), (0.20, 1.05), (0.34, 0.97), (0.35, 0.83)], 5)
    D = courbe([(0.35, 0.83), (0.26, 0.90), (0.15, 0.87), (0.13, 0.77), (0.24, 0.65), (0.37, 0.48), (0.39, 0.29), (0.26, 0.09), (0.0, 0.0)], 5)
    return [(p[0] * k, p[1] * k) for p in G + D[1:-1]]


def crochets(T, P, n, l, c, e):
    """Crochets tournés vers l'extérieur le long d'une ligne brisée fermée."""
    m = len(P)
    ar = sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(m))
    for i in range(m):
        a, b = P[i], P[(i + 1) % m]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        k = max(1, int(round(L / n)))
        ux, uy = dx / L, dy / L
        vx, vy = (uy, -ux) if ar > 0 else (-uy, ux)
        for q in range(k):
            s = (q + 0.5) * L / k
            x, y = a[0] + ux * s, a[1] + uy * s
            g = 1 if s < L / 2 else -1
            T.ligne([(x, y), (x + vx * l, y + vy * l), (x + vx * l + ux * g * 0.7 * l, y + vy * l + uy * g * 0.7 * l)], e, c)


def zigzag(x0, x1, y0, y1, n, a, rnd=None, jeu=0.0):
    """Ligne brisée de n branches entre deux points, d'amplitude a."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    vx, vy = -dy / L, dx / L
    P = []
    for i in range(n + 1):
        t = i / float(n)
        s = a * (1 if i % 2 else -1)
        j = (lambda: rnd.uniform(-jeu, jeu)) if rnd else (lambda: 0.0)
        P.append((x0 + dx * t + vx * s + j(), y0 + dy * t + vy * s + j()))
    return P


def main_levee(T, P, e, c, rnd, jeu=0.006):
    """Trait à la main : il tremble et change d'épaisseur."""
    for a, b in zip(P, P[1:]):
        n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.06))
        Q = [(a[0] + (b[0] - a[0]) * i / n + rnd.uniform(-jeu, jeu) * (0 < i < n), a[1] + (b[1] - a[1]) * i / n + rnd.uniform(-jeu, jeu) * (0 < i < n)) for i in range(n + 1)]
        for p, q in zip(Q, Q[1:]):
            T.ligne([p, q], e * rnd.uniform(0.75, 1.2), c)


# ----------------------------------------------------------------------------
# Berbères
# ----------------------------------------------------------------------------
def berbere_losanges(T, g):
    """Réseau de losanges tracé à la main, noir sur écru, doublé par endroits."""
    r = random.Random(g * 31 + 5)
    nx = max(2, int(round(T.l / 0.60)))
    a = T.l / nx
    ny = max(2, int(round(T.h / (1.30 * a))))
    b = T.h / ny
    J = {}

    def V(i, j):
        if (i, j) not in J:
            J[(i, j)] = (-T.l / 2 + i * a / 2 + r.uniform(-0.05, 0.05) * a, -T.h / 2 + j * b / 2 + r.uniform(-0.05, 0.05) * b)
        return J[(i, j)]
    e = 0.026
    for j in range(-1, 2 * ny + 1):
        for i in range(-1, 2 * nx + 2):
            if (i + j) % 2 == 0:
                for s in (-1, 1):
                    main_levee(T, [V(i, j), V(i + s, j + 1)], e, 1, r)
    # quelques losanges doublés ou habités
    for j in range(1, 2 * ny):
        for i in range(0, 2 * nx + 1):
            if (i + j) % 2 and r.random() < 0.36:
                A, B, C, D = V(i + 1, j), V(i, j + 1), V(i - 1, j), V(i, j - 1)
                x, y = (A[0] + C[0]) / 2, (B[1] + D[1]) / 2
                if r.random() < 0.6:
                    P = [(x + (q[0] - x) * 0.50, y + (q[1] - y) * 0.50) for q in (A, B, C, D, A)]
                    main_levee(T, P, 0.8 * e, 1, r)
                else:
                    main_levee(T, [(x - 0.05, y), (x + 0.05, y)], e, 1, r, 0.002)
                    main_levee(T, [(x, y - 0.07), (x, y + 0.07)], e, 1, r, 0.002)


def berbere_brisees(T, g):
    """Lignes brisées serrées, larges et étroites, en travers du tapis."""
    r = random.Random(g * 77 + 1)
    n = max(3, int(round(T.l / 0.34)))
    y = -T.h / 2 - 0.25
    k = 0
    while y < T.h / 2 + 0.25:
        e = r.choice((0.018, 0.022, 0.030, 0.050))
        c = 1 if r.random() < 0.80 else 2
        P = []
        for i in range(2 * n + 1):
            P.append((-T.l / 2 + T.l * i / (2.0 * n), y + (0.075 if i % 2 else -0.075) + r.uniform(-0.007, 0.007)))
        P = [(P[0][0] - 0.05, P[0][1])] + P + [(P[-1][0] + 0.05, P[-1][1])]
        haut = [(p[0], p[1] + e / 2) for p in P]
        T.poly(haut + [(p[0], p[1] - e / 2) for p in reversed(P)], c)
        y += e / 2 + r.choice((0.032, 0.045, 0.045, 0.075))
        k += 1


def berbere_signes(T, g):
    """Signes de couleur semés sur l'écru : losanges, échelles, croix, lignes brisées. Rien n'est d'équerre."""
    r = random.Random(g * 13 + 2)
    L, H = T.l, T.h
    trait = lambda P, e, c: main_levee(T, P, e, c, r, 0.005)
    n = max(2, int(round(L / 0.55)))
    m = max(3, int(round(H / 0.52)))
    prec, haut = None, {}
    for j in range(m):
        for i in range(n):
            x, y = -L / 2 + (i + 0.5) * L / n + r.uniform(-0.05, 0.05), -H / 2 + (j + 0.5) * H / m + r.uniform(-0.04, 0.04)
            q = r.choice([s for s in "lllezzcpt" if s != prec and s != haut.get(i)])
            prec = haut[i] = q
            c, d = r.sample((1, 1, 2, 3, 4, 5), 2)
            a, b = 0.36 * L / n * r.uniform(0.85, 1.1), 0.40 * H / m * r.uniform(0.85, 1.1)
            if q == "l":
                for k, f in enumerate((1.0, 0.62, 0.28)):
                    P = losange(x, y, a * f, b * f)
                    if k == 2:
                        T.poly(P, d)
                    else:
                        trait(P + P[:1], 0.020, c if k == 0 else d)
            elif q == "e":
                for s in (-1, 1):
                    T.ligne([(x + s * 0.42 * a, y - b), (x + s * 0.42 * a, y + b)], 0.018, c)
                for k in range(7):
                    v = y - b + 2 * b * k / 6.0
                    T.ligne([(x - 0.42 * a, v), (x + 0.42 * a, v)], 0.017, d if k % 2 else c)
            elif q == "z":
                for s in (-0.5, 0.0, 0.5):
                    trait(zigzag(x + s * a, x + s * a, y - b, y + b, 6, 0.24 * a, r, 0.006), 0.020, c if s else d)
            elif q == "c":
                trait([(x - a, y - b), (x + a, y + b)], 0.022, c)
                trait([(x - a, y + b), (x + a, y - b)], 0.022, c)
                for s in (-1, 1):
                    T.poly(losange(x + s * 0.62 * a, y, 0.16 * a, 0.2 * b), d)
                    T.poly(losange(x, y + s * 0.62 * b, 0.16 * a, 0.2 * b), d)
            elif q == "p":
                for u in range(3):
                    for v in range(4):
                        T.poly(losange(x + (u - 1) * 0.6 * a + r.uniform(-.008, .008), y + (v - 1.5) * 0.52 * b, 0.032, 0.036), c if (u + v) % 2 else d)
            else:
                P = [(x - 0.8 * a, y - b), (x + 0.8 * a, y - b), (x, y)]
                T.poly(P, c)
                T.poly([(x - 0.8 * a, y + b), (x + 0.8 * a, y + b), (x, y)], d)
    # deux longues lignes brisées sur les côtés
    for s in (-1, 1):
        trait(zigzag(s * (L / 2 - 0.05), s * (L / 2 - 0.05), -H / 2, H / 2, int(H / 0.09), 0.022, r, 0.004), 0.016, 1)


# ----------------------------------------------------------------------------
# Persans
# ----------------------------------------------------------------------------
def filet(c, l=0.008):
    return dict(l=l, fond=c)


def _bordure_fleurie(fond, tige, feuil, pal, ros, l=0.20, per=0.42):
    """Grande bordure : palmettes et rosaces alternées sur une tige qui ondule."""
    def motif(t):
        A = 0.26 * l
        t.ligne([(-t.l / 2 + t.l * i / 40.0, A * math.sin(2 * PI * i / 40.0)) for i in range(41)], 1.8 * t.noeud, tige)
        for s in (-1, 1):
            x = s * t.l / 4
            for q in (-1, 1):
                feuille(t, x + q * 0.27 * l, s * -0.02 * l, 0.44 * l, PI / 2 * s + q * 0.9 + (PI if s > 0 else PI), feuil, None, 0.25 * q * s, 0.17)
                feuille(t, x + q * 0.40 * l, s * 0.10 * l, 0.30 * l, PI / 2 * s + q * 0.55, feuil, None, -0.2 * q * s, 0.17)
            if s > 0:
                palmette(t, x, -0.02 * l, 0.37 * l, PI / 2, pal)
            else:
                rosace(t, x, 0.0, 0.27 * l, ros, 8)
        for x in (0.0, -t.l / 2, t.l / 2):
            fleur(t, x, 0.0, 0.09 * l, ros[1], ros[-1], None, 5)

    def coin(t):
        for a in (0.0, PI / 2):
            feuille(t, 0, 0, 0.62 * l, a + 0.35 + (-0.0 if a == 0 else -0.7), feuil, None, 0.0, 0.14)
            feuille(t, 0, 0, 0.62 * l, a + PI, feuil, None, 0.0, 0.14)
        rosace(t, 0, 0, 0.36 * l, ros, 8)
        for x, y in ((l / 2, 0.0), (0.0, l / 2)):
            fleur(t, x, y, 0.09 * l, ros[1], ros[-1], None, 5)
    return dict(l=l, fond=fond, per=per, motif=motif, coin=coin)


def _bordure_petite(fond, tige, f1, f2, coeur, l=0.055, per=0.085):
    """Contre-bordure : petites fleurs sur une tige."""
    def motif(t):
        t.ligne([(-t.l / 2 + t.l * i / 20.0, 0.22 * l * math.sin(2 * PI * i / 20.0)) for i in range(21)], 1.2 * t.noeud, tige)
        fleur(t, t.l / 4, -0.10 * l, 0.27 * l, f1, coeur, None, 5)
        fleur(t, -t.l / 4, 0.10 * l, 0.20 * l, f2, coeur, None, 4)
    return dict(l=l, fond=fond, per=per, motif=motif, coin=lambda t: fleur(t, 0, 0, 0.34 * l, f1, coeur, None, 8))


def persan_medaillon(T, g):
    """Médaillon à lobes, pendentifs, écoinçons et rinceaux ; bordure de palmettes."""
    # laines : 0 rouge, 1 bleu nuit, 2 ivoire, 3 bleu clair, 4 or, 5 vert, 6 rose
    R, N, I, B, O, V, S = range(7)
    lb = min(0.21, 0.105 * T.l)
    bandes = [filet(N, 0.014), _bordure_petite(I, V, R, B, O, 0.24 * lb), filet(N), _bordure_fleurie(N, B, V, (I, R, S, O, V), (I, S, R, O), lb, 2.05 * lb), filet(I, 0.006), filet(R, 0.006),
              _bordure_petite(I, V, R, B, O, 0.24 * lb), filet(N)]
    d = sum(b["l"] for b in bandes)
    a, b = T.l / 2 - d, T.h / 2 - d
    cs = (N, V, I, R, B, O, N)
    r = 0.20 * min(1.0, a / 0.75)
    # rinceaux du champ
    X, j = [], 0
    nj = max(2, int(round(b / (1.72 * r))))
    pj = b / nj
    ni = max(2, int(round(a / (1.95 * r))))
    pi_ = a / ni
    for j in range(nj + 1):
        for i in range(ni + 1):
            x, y = i * pi_ + (0.5 * pi_ if j % 2 else 0.0), j * pj
            s = 1 if (i + j) % 2 else -1
            P = rinceau(T, x, y, 1.02 * r, PI / 2 * (i + j), s, cs)
            X.append((x, y, i, j))
    for x, y, i, j in X:
        if (i + j) % 2:
            palmette(T, x, y, 0.40 * r, PI / 2 if j % 2 else -PI / 2, (N, I, S, R, V))
        else:
            rosace(T, x, y, 0.29 * r, (N, B, I, O), 8)
    # écoinçons
    k = min(0.62 * a, 0.40 * b)

    def ecoincon(q, c):
        P = [(a + 0.01, b + 0.01)]
        n = 60
        for i in range(n + 1):
            t = i / float(n)
            th = PI + t * PI / 2
            w = q * (1.0 + 0.075 * abs(math.sin(4.5 * PI * t)) - 0.04) * (1.0 + 0.30 * abs(2 * t - 1) ** 1.8)
            P.append((a + 0.01 + w * math.cos(th), b + 0.01 + 1.25 * w * math.sin(th)))
        T.poly(P, c)
    for q, c in ((k * 1.03, I), (k * 1.0, N), (k * 0.965, O), (k * 0.945, N)):
        ecoincon(q, c)
    # garnir l'écoinçon
    cn = (B, V, I, R, S, O, N)
    masque = bytearray(T.g)
    for u, v, q, s in ((0.30, 0.30, 0.30, 1), (0.20, 0.82, 0.19, -1), (0.72, 0.20, 0.19, -1)):
        rinceau(T, a - u * k, b - v * k * 1.1, q * k, PI / 3, s, cn, 1.2)
    palmette(T, a - 0.30 * k, b - 0.33 * k, 0.15 * k, -2.2, (I, R, S, O, V))
    _hors(T, masque, N)
    # médaillon
    ma, mb = 0.60 * a, 0.44 * b
    if mb < ma:
        mb = min(0.8 * b, ma)
    def lobes(q):
        P = []
        for i in range(160):
            th = 2 * PI * i / 160
            w = q * (0.90 + 0.10 * abs(math.cos(8 * th)) ** 0.8) * (1.0 + 0.16 * abs(math.sin(th)) ** 14)
            P.append((ma * w * math.cos(th), mb * w * math.sin(th)))
        return P
    # pendentifs, dans l'axe
    y0 = mb * 1.14
    pr = min(0.12 * a + 0.03, 0.36 * (b - y0))
    if pr > 0.025:
        T.ligne([(0, mb), (0, y0 + 2.4 * pr)], 0.012, I)
        cart = [(0.0, -1.0), (0.55, -0.62), (1.0, 0.0), (0.55, 0.62), (0.0, 1.0), (-0.55, 0.62), (-1.0, 0.0), (-0.55, -0.62)]
        for q, c in ((1.12, I), (1.0, N), (0.80, O), (0.70, R)):
            T.poly(tr(cart, 0, y0 + 0.75 * pr, 0, pr * q), c)
        rosace(T, 0, y0 + 0.75 * pr, 0.40 * pr, (I, B, O), 6)
        palmette(T, 0, y0 + 2.2 * pr, 0.62 * pr, PI / 2, (N, I, S, R, V))
    for q, c in ((1.035, I), (1.0, N), (0.955, O), (0.935, N)):
        T.poly(lobes(q), c)
    masque = bytearray(T.g)
    n = 5
    for i in range(n + 1):
        th = PI / 2 * i / n
        q = 0.66
        rinceau(T, ma * q * math.cos(th), mb * q * math.sin(th), 0.26 * ma, th, 1 if i % 2 else -1, cn, 1.25)
    for i in range(n + 1):
        th = PI / 2 * i / n
        if i % 2 == 0:
            palmette(T, ma * 0.70 * math.cos(th), mb * 0.70 * math.sin(th), 0.105 * ma, th, (I, S, R, O, V))
    _hors(T, masque, N)
    for q, c in ((0.46, I), (0.435, R), (0.405, O), (0.39, R)):
        P = lobe(1.0, 12, 0.13, 0.8)
        T.poly([(x * ma * q, y * mb * q) for x, y in P], c)
    for i in range(12):
        th = 2 * PI * (i + 0.5) / 12
        fleur(T, 0.31 * ma * math.cos(th), 0.31 * mb * math.sin(th), 0.034 * ma, I if i % 2 else B, O, N, 5)
        feuille(T, 0.20 * ma * math.cos(th), 0.20 * mb * math.sin(th), 0.10 * ma, th, V, None, 0.0, 0.2)
    rosace(T, 0, 0, 0.21 * ma, (N, I, S, R, B, O), 12)
    T.miroir()
    T.bandes(bandes)


def _hors(T, masque, c):
    """Rend sa première couleur à tout ce qui déborde de la zone c du masque."""
    g = T.g
    for i in range(len(g)):
        if masque[i] != c:
            g[i] = masque[i]


def persan_botehs(T, g):
    """Semis de botehs en quinconce, tournés un rang sur deux ; trois bordures."""
    # 0 bleu nuit, 1 ivoire, 2 rouge, 3 or, 4 bleu clair, 5 vert
    N, I, R, O, B, V = range(6)
    lb = min(0.15, 0.085 * T.l)
    bandes = [filet(R, 0.016), _bordure_petite(I, V, R, B, O, 0.38 * lb), filet(N, 0.006), _bordure_fleurie(R, I, N, (N, I, B, O, V), (N, I, B, O), lb, 2.05 * lb), filet(N, 0.006),
              _bordure_petite(I, V, R, B, O, 0.38 * lb), filet(R, 0.010)]
    d = sum(b["l"] for b in bandes)
    a, b = T.l - 2 * d, T.h - 2 * d
    n = max(3, int(round(a / 0.150)))
    m = max(4, int(round(b / 0.128)))
    pa, pb = a / n, b / m
    k = 0.122
    P = botte()
    pc = [(x, y - 0.5) for x, y in P]
    for j in range(m + 1):
        for i in range(n + 1):
            x, y = -a / 2 + (i + (0.5 if j % 2 else 0.0)) * pa, -b / 2 + (j + 0.5) * pb
            mir = bool(j % 2)
            c1, c2 = ((R, I), (I, R), (B, N), (R, O))[(i + 2 * (j // 2)) % 4]
            T.poly(tr(pc, x, y, 0, k, mir), I if c1 != I else O)
            T.poly(tr(pc, x, y - 0.0, 0, k * 0.88, mir), c1)
            T.poly(tr([(u * 0.60, (v + 0.10) * 0.60 - 0.14) for u, v in pc], x, y, 0, k, mir), c2)
            s = -1 if mir else 1
            fleur(T, x - 0.01 * s, y - 0.21 * k, 0.105 * k, O if c2 != O else N, c1, None, 6)
            T.disque(x - 0.02 * s, y + 0.03 * k, 0.045 * k, c1)
            # tige et petites fleurs entre deux
            fx, fy = x + 0.5 * pa, y - 0.02
            T.ligne([(fx, fy - 0.035), (fx, fy + 0.030)], T.noeud, V)
            for q in (-1, 1):
                feuille(T, fx, fy - 0.02, 0.026, PI / 2 + q * 0.95, V, None, 0.0, 0.2)
            fleur(T, fx, fy + 0.034, 0.0135, R if c1 != R else B, O, None, 5)
    T.bandes(bandes)


def persan_heriz(T, g):
    """Grand médaillon anguleux à écoinçons ivoire, feuilles en dents de scie : le dessin rural, tout en droites."""
    # 0 brique, 1 bleu nuit, 2 ivoire, 3 bleu clair, 4 or, 5 vert, 6 rose
    R, N, I, B, O, V, S = range(7)
    lb = min(0.24, 0.115 * T.l)

    def tortue(t):
        l = t.h
        for s in (-1, 1):
            x = s * t.l / 4
            if s > 0:
                T1 = octogone(0, 0, 0.42 * l, 0.36 * l, 0.5)
                for q, c in ((1.0, I), (0.88, R), (0.58, I), (0.46, B)):
                    t.poly(tr(T1, x, 0, 0, q), c)
                for q in (-1, 1):
                    t.poly([(x + q * 0.42 * l, -0.05 * l), (x + q * 0.62 * l, 0.20 * l), (x + q * 0.54 * l, 0.0), (x + q * 0.62 * l, -0.20 * l), (x + q * 0.42 * l, 0.05 * l)], I)
                t.poly(losange(x, 0, 0.14 * l, 0.14 * l), O)
            else:
                for q, c in ((0.31, O), (0.24, N), (0.19, S), (0.09, I)):
                    t.poly(losange(x, 0, q * l * 1.05, q * l * 1.2), c)
                for q in (-1, 1):
                    for w in (-1, 1):
                        t.poly([(x + q * 0.12 * l, w * 0.24 * l), (x + q * 0.38 * l, w * 0.40 * l), (x + q * 0.34 * l, w * 0.24 * l), (x + q * 0.24 * l, w * 0.16 * l)], V if w > 0 else B)
        t.rect(-0.02 * l, -0.012 * l, 0.02 * l, 0.012 * l, I)

    def petite(l, fond, c1, c2):
        def m(t):
            t.poly(losange(0, 0, 0.30 * t.l, 0.36 * l), c1)
            t.poly(losange(0, 0, 0.13 * t.l, 0.16 * l), c2)
            for s in (-1, 1):
                t.poly([(s * t.l / 2, -0.30 * l), (s * t.l / 2 - s * 0.12 * t.l, 0.0), (s * t.l / 2, 0.30 * l)], c2)
        return dict(l=l, fond=fond, per=1.25 * l, motif=m, coin=lambda t: t.poly(losange(0, 0, 0.36 * l, 0.36 * l), c1))
    bandes = [filet(N, 0.016), petite(0.27 * lb, O, N, R), filet(N, 0.008), dict(l=lb, fond=N, per=2.1 * lb, motif=tortue,
              coin=lambda t: [t.poly(tr(octogone(0, 0, 0.36 * lb, 0.36 * lb, 0.5), 0, 0, 0, q), c) for q, c in ((1.0, I), (0.86, R), (0.55, I), (0.42, B))]),
              filet(I, 0.008), petite(0.27 * lb, O, N, R), filet(N, 0.010)]
    d = sum(b["l"] for b in bandes)
    a, b = T.l / 2 - d, T.h / 2 - d
    # écoinçons en gradins, ivoire
    n = 7
    ka, kb = 0.80 * a, 0.62 * b
    for q, c in ((1.0, N), (0.975, I)):
        P = [(a + 0.01, b + 0.01), (a + 0.01, b - kb * q)]
        for i in range(n):
            P += [(a - ka * q * i / n, b - kb * q * (n - i) / n), (a - ka * q * (i + 1) / n, b - kb * q * (n - i) / n)]
        P.append((a - ka * q, b + 0.01))
        T.poly(P, c)

    def grappe(x, y, k, an, c1, c2, c3, trait):
        """Fleur anguleuse avec ses deux feuilles dentées."""
        for s in (-1, 1):
            F = [(0.1, 0.12 * s), (0.45, 0.62 * s), (0.62, 0.55 * s), (0.80, 0.92 * s), (0.98, 0.78 * s), (1.22, 1.10 * s), (1.16, 0.62 * s), (0.92, 0.40 * s), (0.72, 0.36 * s), (0.52, 0.16 * s)]
            T.poly(tr(F, x, y, an, k), c3)
        K = [(1.0, 0.0), (0.66, 0.34), (0.24, 0.42), (-0.30, 0.24), (-0.30, -0.24), (0.24, -0.42), (0.66, -0.34)]
        T.poly(tr(K, x, y, an, 0.86 * k), trait)
        T.poly(tr(K, x, y, an, 0.70 * k), c1)
        T.poly(tr(K, x + 0.05 * k * math.cos(an), y + 0.05 * k * math.sin(an), an, 0.42 * k), c2)
        T.poly(losange(x + 0.1 * k * math.cos(an), y + 0.1 * k * math.sin(an), 0.09 * k, 0.09 * k), trait)
    u = 0.135 * min(1.25, a / 0.75)

    def tige(P, c=N):
        T.ligne(P, 0.012, c)

    def rameau(x, y, c1, c2, k=0.030):
        T.poly(losange(x, y, 1.25 * k, 1.25 * k), N)
        T.poly(losange(x, y, 0.95 * k, 0.95 * k), c1)
        T.poly(losange(x, y, 0.40 * k, 0.40 * k), c2)
    coin = bytearray(T.g)
    # l'écoinçon : une grande grappe sur la diagonale, deux rameaux qui en partent
    cx, cy = a - 0.30 * ka, b - 0.30 * kb
    tige([(a, b), (cx, cy)])
    tige([(a - 0.09 * ka, b - 0.62 * kb), (a - 0.09 * ka, b - 0.12 * kb), (a - 0.60 * ka, b - 0.09 * kb)])
    grappe(cx, cy, 1.55 * u, -PI / 2 - 0.75, R, B, V, N)
    grappe(a - 0.10 * ka, b - 0.60 * kb, 0.80 * u, -PI / 2, B, O, R, N)
    grappe(a - 0.58 * ka, b - 0.10 * kb, 0.80 * u, PI, B, O, R, N)
    for x, y, c in ((0.10, 0.36, R), (0.34, 0.09, R), (0.07, 0.86, B), (0.84, 0.06, B), (0.46, 0.30, O), (0.28, 0.52, O)):
        rameau(a - x * ka, b - y * kb, c, I)
    _hors(T, coin, I)
    # le champ : une tige à angles droits de chaque côté du médaillon
    coin = bytearray(T.g)
    tige([(0.0, 0.86 * b), (0.22 * a, 0.86 * b), (0.22 * a, 0.74 * b)])
    tige([(0.93 * a, 0.0), (0.93 * a, 0.20 * b), (0.80 * a, 0.20 * b), (0.80 * a, 0.27 * b)])
    tige([(0.22 * a, 0.74 * b), (0.42 * a, 0.60 * b), (0.42 * a, 0.50 * b)])
    grappe(0.0, 0.88 * b, 1.05 * u, -PI / 2, B, I, V, N)
    grappe(0.80 * a, 0.27 * b, 1.0 * u, PI / 2, I, S, V, N)
    grappe(0.22 * a, 0.735 * b, 0.95 * u, PI / 2 + 0.0, I, B, N, N)
    grappe(0.93 * a, 0.0, 0.85 * u, PI, O, N, N, N)
    for x, y, c in ((0.42, 0.50, S), (0.42, 0.60, I), (0.93, 0.20, B), (0.80, 0.14, O), (0.10, 0.70, S), (0.57, 0.44, I), (0.12, 0.96, O), (0.66, 0.36, B)):
        rameau(x * a, y * b, c, N)
    _hors(T, coin, R)
    # médaillon étoilé
    ma, mb = 0.66 * a, 0.46 * b
    if mb < 0.9 * ma:
        mb = min(0.8 * b, 0.9 * ma)
    E = [(1.0, 0.0), (0.80, 0.13), (0.86, 0.34), (0.62, 0.36), (0.60, 0.60), (0.38, 0.62), (0.32, 0.86), (0.13, 0.82), (0.0, 1.0)]
    E = E + [(-x, y) for x, y in E[-2::-1]]
    E = E + [(-x, -y) for x, y in E[1:-1]]
    T.ligne([(0, mb), (0, mb + 0.17 * b)], 0.014, N)
    for q, c in ((0.115, N), (0.092, I), (0.06, R), (0.03, O)):
        T.poly(losange(0, mb + 0.115 * b, 1.15 * q * a, 1.35 * q * a), c)
    for q, c in ((1.05, I), (1.0, N), (0.80, O), (0.775, N)):
        T.poly([(x * ma * q, y * mb * q) for x, y in E], c)
    for i in range(16):                   # fleurs carrées entre les deux étoiles
        th = 2 * PI * (i + 0.5) / 16
        T.poly(losange(0.70 * ma * math.cos(th) * 1.0, 0.70 * mb * math.sin(th), 0.034 * a, 0.034 * a), S if i % 2 else B)
    for q, c in ((0.60, I), (0.565, R)):
        T.poly([(x * ma * q, y * mb * q) for x, y in E], c)
    for i in range(8):
        th = 2 * PI * i / 8
        x, y = 0.36 * ma * math.cos(th), 0.36 * mb * math.sin(th)
        grappe(x, y, 0.105 * a, th, I if i % 2 else B, O, N, N)
    for q, c in ((0.25, N), (0.225, I), (0.17, B), (0.11, O), (0.05, R)):
        T.poly(octogone(0, 0, q * ma, q * ma * 1.1, 0.55), c)
    T.miroir()
    T.bandes(bandes)


# ----------------------------------------------------------------------------
# Caucase, Turkménistan
# ----------------------------------------------------------------------------
def caucasien(T, g):
    """Trois médaillons octogonaux à crochets, champ garni de petits signes, bordure de feuilles crénelées."""
    # 0 rouge, 1 bleu, 2 ivoire, 3 vert, 4 or, 5 brun noir
    R, B, I, V, O, N = range(6)
    lb = min(0.17, 0.10 * T.l)

    def calice(t):                       # la feuille crénelée et le verre, en ligne brisée
        l = t.h
        for s in (-1, 1):
            F = [(-0.10, -0.40), (0.02, -0.30), (0.0, -0.16), (0.16, -0.10), (0.12, 0.02), (0.30, 0.10), (0.24, 0.22), (0.36, 0.40), (0.14, 0.34), (0.08, 0.22), (-0.04, 0.20), (-0.02, 0.06), (-0.16, 0.0), (-0.10, -0.14), (-0.26, -0.24)]
            t.poly([(s * (x * l * 1.0 + 0.27 * t.l) * 1.0, y * l) for x, y in F], R if s > 0 else B)
        t.poly([(-0.20 * l, -0.34 * l), (0.20 * l, -0.34 * l), (0.07 * l, -0.02 * l), (0.24 * l, 0.36 * l), (-0.24 * l, 0.36 * l), (-0.07 * l, -0.02 * l)], O)
        t.poly([(-0.10 * l, 0.27 * l), (0.10 * l, 0.27 * l), (0.0, 0.05 * l)], N)
        t.poly(losange(0, -0.22 * l, 0.07 * l, 0.07 * l), N)
        for s in (-1, 1):
            t.poly(losange(s * t.l / 2, 0, 0.10 * l, 0.30 * l), V)

    def dents(l, c, f):
        return dict(l=l, fond=f, per=1.5 * l, motif=lambda t: t.poly([(-t.l / 2, -t.h / 2), (t.l / 2, -t.h / 2), (0, t.h / 2)], c), coin=lambda t: t.rect(-l, -l, l, l, c))
    bandes = [filet(N, 0.018), dents(0.022, B, I), filet(N, 0.006), dict(l=lb, fond=I, per=1.75 * lb, motif=calice, coin=lambda t: [t.poly(gradins(q * lb, q * lb, 4), c) for q, c in ((0.42, R), (0.28, I), (0.17, B))]),
              filet(N, 0.006), dents(0.022, R, O), filet(N, 0.010)]
    d = sum(b["l"] for b in bandes)
    a, b = T.l / 2 - d, T.h / 2 - d
    rnd = random.Random(g * 7 + 3)
    # petits signes du champ
    e = max(0.007, T.noeud)
    n, m = max(4, int(a / 0.062)), max(6, int(b / 0.070))
    for j in range(m + 1):
        for i in range(n + 1):
            x, y = (i + 0.35) * a / n, (j + 0.3) * b / m
            c, k = (I, O, I, V, B)[rnd.randrange(5)], rnd.randrange(4)
            if (i + j) % 2:
                continue
            if k == 0:
                T.poly(losange(x, y, 0.030, 0.030), c)
                T.poly(losange(x, y, 0.014, 0.014), N)
            elif k == 1:
                T.rect(x - 0.027, y - 0.006, x + 0.027, y + 0.006, c)
                T.rect(x - 0.006, y - 0.027, x + 0.006, y + 0.027, c)
            elif k == 2:
                for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    T.rect(x + u * 0.015 - 0.009, y + v * 0.015 - 0.009, x + u * 0.015 + 0.009, y + v * 0.015 + 0.009, c)
            else:
                T.poly(octogone(x, y, 0.028, 0.028, 0.5), c)
                T.poly(octogone(x, y, 0.014, 0.014, 0.5), R)
    n = max(1, int(round(2 * b / (1.45 * a))))
    n += 1 - n % 2 if n > 1 else 0
    pas = 2 * b / n
    ra, rb = 0.80 * a, 0.455 * pas
    for i in range(n):
        y = -b + (i + 0.5) * pas
        c, f = ((B, I), (I, B), (V, I))[abs(i - n // 2) % 3]
        P = octogone(0, y, ra, rb, 0.46)
        T.poly([(x * 1.035, y + (q - y) * 1.035) for x, q in P], N)
        T.poly(P, c)
        T.poly(octogone(0, y, 0.93 * ra, 0.92 * rb, 0.46), f)
        T.poly(octogone(0, y, 0.90 * ra, 0.885 * rb, 0.46), c)
        crochets(T, octogone(0, y, 0.62 * ra, 0.60 * rb, 0.46), 0.085, 0.042, f, 0.013)
        T.poly(octogone(0, y, 0.62 * ra, 0.60 * rb, 0.46), f)
        T.poly(octogone(0, y, 0.585 * ra, 0.56 * rb, 0.46), R)
        for s in (-1, 1):                # quatre losanges crochus en croix, et un carré à gradins au centre
            for u, v in ((s * 0.36 * ra, 0), (0, s * 0.35 * rb)):
                for q, k in ((0.13, I), (0.10, N), (0.075, O), (0.035, R)):
                    T.poly(losange(u, y + v, q * ra, q * ra), k)
        for q, k in ((0.22, N), (0.195, I), (0.15, B), (0.10, O), (0.05, N)):
            T.poly(tr(gradins(q * ra, q * ra, 4), 0, y), k)
    T.miroir()
    T.bandes(bandes)


def boukhara(T, g):
    """Rangs de guls octogonaux écartelés, petits guls en croix entre eux ; fond garance."""
    # 0 garance, 1 brun noir, 2 ivoire, 3 brique, 4 bleu
    R, N, I, O, B = range(5)
    lb = min(0.12, 0.075 * T.l)

    def carres(t):
        l = t.h
        for q, c in ((0.43, N), (0.39, I), (0.33, O), (0.25, N), (0.20, I), (0.12, R)):
            t.poly(octogone(0, 0, q * l, q * l, 0.45), c)
        for s in (-1, 1):
            for w in (-0.26, 0.0, 0.26):
                t.poly(losange(s * t.l / 2, w * l, 0.07 * l, 0.10 * l), I if w else O)

    def fine(l):
        return dict(l=l, fond=R, per=1.2 * l, motif=lambda t: [t.poly(losange(0, 0, 0.34 * l, 0.40 * l), I), t.poly(losange(0, 0, 0.17 * l, 0.2 * l), N)],
                    coin=lambda t: t.poly(losange(0, 0, 0.36 * l, 0.36 * l), I))
    bandes = [filet(N, 0.014), fine(0.026), filet(N, 0.005), filet(I, 0.005), dict(l=lb, fond=R, per=1.12 * lb, motif=carres, coin=carres), filet(I, 0.005), filet(N, 0.005), fine(0.026), filet(N, 0.006)]
    d = sum(b["l"] for b in bandes)
    a, b = T.l - 2 * d, T.h - 2 * d
    n, m = max(2, int(round(a / 0.36))), max(3, int(round(b / 0.235)))
    pa, pb = a / n, b / m
    A, C = 0.43 * pa, 0.40 * pb
    e = max(0.0045, 1.05 * T.noeud)

    def gul(x, y):
        P = [(1.0, -0.30), (1.0, 0.30), (0.80, 0.30), (0.80, 0.52), (0.58, 0.52), (0.58, 0.78), (0.32, 0.78), (0.32, 1.0)]
        P = P + [(-u, v) for u, v in reversed(P)]
        P = P[:16] + [(u, -v) for u, v in reversed(P[1:15])]
        T.poly([(x + u * A, y + v * C) for u, v in P], N)
        T.poly([(x + u * (A - e * 1.1), y + v * (C - e * 1.1)) for u, v in P], I)
        for u, v, c in ((1, 1, O), (-1, 1, I), (-1, -1, O), (1, -1, I)):          # écartelé
            Q = [(0.0, 0.0), (0.88, 0.0), (0.88, 0.24), (0.68, 0.24), (0.68, 0.46), (0.46, 0.46), (0.46, 0.70), (0.22, 0.70), (0.22, 0.90), (0.0, 0.90)]
            T.poly([(x + u * p * A, y + v * q * C) for p, q in Q], c)
            for p, q in ((0.55, 0.22), (0.24, 0.52)):                             # petits trèfles
                w = N if c == I else I
                T.poly(losange(x + u * p * A, y + v * q * C, 0.060 * A * 1.4, 0.095 * C * 1.4), w)
        T.rect(x - A, y - e / 2, x + A, y + e / 2, N)
        T.rect(x - e / 2, y - C, x + e / 2, y + C, N)
        for q, c in ((0.34, N), (0.29, R), (0.17, I), (0.08, B)):
            T.poly(octogone(x, y, q * A, q * C * 1.15, 0.5), c)

    def petit(x, y):
        k = 0.30 * pb
        for q, c in ((1.0, N), (0.80, B), (0.55, I), (0.30, O)):
            T.poly(losange(x, y, q * k * 1.15, q * k), c)
        for s in (-1, 1):
            T.rect(x + s * k * 1.05 - e / 2, y - 0.35 * k, x + s * k * 1.05 + e / 2, y + 0.35 * k, I)
            T.rect(x - 0.35 * k, y + s * k * 0.98 - e / 2, x + 0.35 * k, y + s * k * 0.98 + e / 2, I)
    for j in range(m + 1):
        for i in range(n + 1):
            petit(-a / 2 + i * pa, -b / 2 + j * pb)
    for j in range(m):
        for i in range(n):
            gul(-a / 2 + (i + 0.5) * pa, -b / 2 + (j + 0.5) * pb)
    T.bandes(bandes)


# ----------------------------------------------------------------------------
# Kilims
# ----------------------------------------------------------------------------
def kilim_losanges(T, g):
    """Losanges à gradins emboîtés, en quinconce, et bordure de peignes."""
    # 0 écru, 1 garance, 2 indigo, 3 ocre, 4 brun noir, 5 vert gris
    I, R, B, O, N, V = range(6)
    lb = min(0.13, 0.08 * T.l)
    peigne = lambda c1, c2: (lambda t: [t.poly([(-0.42 * t.l, -t.h / 2), (0.42 * t.l, -t.h / 2), (0.42 * t.l, -0.1 * t.h), (0.25 * t.l, -0.1 * t.h), (0.25 * t.l, 0.15 * t.h), (0.09 * t.l, 0.15 * t.h),
                                                (0.09 * t.l, 0.42 * t.h), (-0.09 * t.l, 0.42 * t.h), (-0.09 * t.l, 0.15 * t.h), (-0.25 * t.l, 0.15 * t.h), (-0.25 * t.l, -0.1 * t.h), (-0.42 * t.l, -0.1 * t.h)], c1),
                                        t.rect(-0.09 * t.l, -0.32 * t.h, 0.09 * t.l, -0.10 * t.h, c2)])
    bandes = [filet(N, 0.030), dict(l=lb, fond=I, per=1.05 * lb, motif=peigne(R, I), coin=lambda t: t.poly(gradins(0.42 * lb, 0.42 * lb, 3), B)), filet(N, 0.014)]
    d = sum(b["l"] for b in bandes)
    a, b = T.l - 2 * d, T.h - 2 * d
    n = max(1, int(round(a / 0.62)))
    pa = a / n
    m = max(2, int(round(b / (1.18 * pa))))
    pb = b / m
    jeux = [(N, R, I, B, O, N), (N, B, O, I, R, N), (N, O, B, I, N, R), (N, V, I, R, I, B)]
    marches = 9
    A, C = pa / 2, pb / 2
    for j in range(2 * m + 1):
        for i in range(n + 1):
            x, y = -a / 2 + (i + (0.5 if j % 2 else 0.0)) * pa, -b / 2 + j * C
            cs = jeux[(i + j * 2 + (j // 2)) % 4 if j % 2 else (i + j // 2 + 1) % 4]
            for k, c in enumerate(cs):
                q = 1.0 - (0.0, 0.10, 0.30, 0.42, 0.62, 0.80)[k]
                s = max(1, int(round(marches * q)))
                T.poly(tr(gradins(A * q, C * q, s), x, y), c)
            for s in (-1, 1):             # crochets dans la bande claire
                T.rect(x + s * 0.50 * A * 0.5 - 0.012, y - 0.012, x + s * 0.50 * A * 0.5 + 0.012, y + 0.012, cs[1])
    T.bandes(bandes)


def kilim_bandes(T, g):
    """Bandes en travers : unies, dentées, à losanges, à crochets ; symétriques autour du milieu."""
    # 0 terre cuite, 1 écru, 2 indigo, 3 ocre, 4 brun noir, 5 rose passé
    R, I, B, O, N, S = range(6)
    r = random.Random(g * 5 + 11)

    def dents(y, h, c, f, per):
        T.rect(-T.l / 2, y, T.l / 2, y + h, f)
        n = max(2, int(round(T.l / per)))
        for i in range(n):
            x = -T.l / 2 + (i + 0.5) * T.l / n
            T.poly([(x - T.l / n / 2, y), (x + T.l / n / 2, y), (x, y + h)], c)

    def losanges(y, h, f, cs, per):
        T.rect(-T.l / 2, y, T.l / 2, y + h, f)
        n = max(2, int(round(T.l / per)))
        w = T.l / n
        for i in range(n + 1):
            x = -T.l / 2 + i * w
            for q, c in zip((0.30, 0.18), (cs[1], f)):
                T.poly(tr(gradins(q * w, q * h * 1.4, 4), x, y + h / 2), c)
        for i in range(n):
            x = -T.l / 2 + (i + 0.5) * w
            for k, c in enumerate(cs):
                q = 0.47 - 0.115 * k
                T.poly(tr(gradins(q * w, q * h, max(2, 6 - k)), x, y + h / 2), c)

    def crochet(y, h, f, c, per):
        T.rect(-T.l / 2, y, T.l / 2, y + h, f)
        n = max(2, int(round(T.l / per)))
        w = T.l / n
        e = h / 7.0
        for i in range(n):
            x = -T.l / 2 + (i + 0.5) * w
            for s in (-1, 1):
                T.rect(x - 0.02 * w, y + e, x + 0.02 * w, y + h - e, c)
                T.ligne([(x, y + h / 2), (x + s * 0.30 * w, y + h / 2), (x + s * 0.30 * w, y + h - 1.5 * e), (x + s * 0.13 * w, y + h - 1.5 * e), (x + s * 0.13 * w, y + h - 2.8 * e)], e, c)
                T.ligne([(x + s * 0.30 * w, y + h / 2), (x + s * 0.30 * w, y + 1.5 * e), (x + s * 0.13 * w, y + 1.5 * e), (x + s * 0.13 * w, y + 2.8 * e)], e, c)
    suite = [("u", 0.05, R), ("d", 0.05, N, R), ("g", 0.24, I, (N, R, O)), ("D", 0.05, N, R), ("u", 0.06, R), ("f", 0.012, I), ("u", 0.03, B), ("f", 0.012, I), ("u", 0.05, R),
             ("c", 0.14, O, N), ("u", 0.05, R), ("f", 0.012, N), ("u", 0.03, S), ("f", 0.012, N), ("u", 0.05, R), ("d", 0.04, I, B), ("g", 0.20, B, (I, R, O)), ("D", 0.04, I, B),
             ("u", 0.06, R), ("f", 0.012, I), ("u", 0.03, O), ("f", 0.012, I)]
    y, k = -0.12, 0
    demi = T.h / 2
    while y < demi:
        s = suite[k % len(suite)]
        h = s[1]
        if s[0] in "uf":
            T.rect(-T.l / 2, y, T.l / 2, y + h, s[2])
        elif s[0] == "d":
            dents(y, h, s[3], s[2], 0.09)
        elif s[0] == "D":
            dents(y + h, -h, s[3], s[2], 0.09) if False else (T.rect(-T.l / 2, y, T.l / 2, y + h, s[2]),
                                                              [T.poly([(-T.l / 2 + (i + 0.0) * T.l / max(2, int(round(T.l / 0.09))), y + h), (-T.l / 2 + (i + 1.0) * T.l / max(2, int(round(T.l / 0.09))), y + h),
                                                                       (-T.l / 2 + (i + 0.5) * T.l / max(2, int(round(T.l / 0.09))), y)], s[3]) for i in range(max(2, int(round(T.l / 0.09))))])
        elif s[0] == "g":
            losanges(y, h, s[2], s[3], 0.30)
        else:
            crochet(y, h, s[2], s[3], 0.22)
        y += h
        k += 1
        if k == 3:                        # la bande du milieu est à cheval sur l'axe
            pass
    T.miroir(False, True)


def rayures(T, g):
    """Rayures inégales en travers, filets fins et grandes plages, comme une toile de laine."""
    r = random.Random(g * 3 + 19)
    y, avant = -T.h / 2, -1
    while y < T.h / 2:
        genre = r.random()
        if genre < 0.30:                  # une plage
            h, c = r.uniform(0.12, 0.30), r.choice((0, 0, 1))
        elif genre < 0.62:
            h, c = r.uniform(0.03, 0.08), r.choice((1, 2, 3))
        else:                              # groupe de filets
            c, f = r.choice((2, 3, 4)), 0 if avant != 0 else 1
            for _k in range(r.choice((2, 3, 3, 5))):
                T.rect(-T.l / 2, y, T.l / 2, y + 0.010, c)
                T.rect(-T.l / 2, y + 0.010, T.l / 2, y + 0.022, f)
                y += 0.022
            avant = f
            continue
        if c == avant:
            continue
        T.rect(-T.l / 2, y, T.l / 2, y + h, c)
        y, avant = y + h, c


def damier(T, g):
    """Damier tissé à la main : les carreaux ne sont pas tout à fait égaux."""
    r = random.Random(g * 23 + 9)
    n, m = max(3, int(round(T.l / 0.25))), max(3, int(round(T.h / 0.25)))
    X = [-T.l / 2 + T.l * i / n + (r.uniform(-0.014, 0.014) if 0 < i < n else 0.0) for i in range(n + 1)]
    Y = [-T.h / 2 + T.h * j / m + (r.uniform(-0.014, 0.014) if 0 < j < m else 0.0) for j in range(m + 1)]
    for j in range(m):
        for i in range(n):
            if (i + j) % 2:
                T.rect(X[i], Y[j], X[i + 1], Y[j + 1], 1)


# ----------------------------------------------------------------------------
# Art déco, années 70
# ----------------------------------------------------------------------------
def deco_eventails(T, g):
    """Éventails en écailles, rayonnants, cernés d'or ; double filet."""
    # 0 noir bleuté, 1 or, 2 ivoire, 3 vert canard
    N, O, I, V = range(4)
    d = 0.115
    a, b = T.l - 2 * d, T.h - 2 * d
    n = max(2, int(round(a / 0.42)))
    w = a / n
    R = w / 2
    pas = 0.5 * w
    m = int(math.ceil(b / pas)) + 2
    e = max(0.007, T.noeud)
    y0 = -b / 2 - ((m * pas - b) / 2.0) - R * 0.3
    for j in range(m, -1, -1):                       # du haut vers le bas : l'écaille du bas passe devant
        for i in range(-1, n + 1):
            x, y = -a / 2 + (i + (1.0 if j % 2 else 0.5)) * w, y0 + j * pas
            f = N if j % 2 else V
            T.disque(x, y, R, O)
            T.disque(x, y, R - e, f)
            T.disque(x, y, 0.80 * R, O)
            T.disque(x, y, 0.80 * R - e, f)
            for k in range(9):                        # rayons, plus larges vers le bord
                th = PI * (k + 0.5) / 9
                c, s = math.cos(th), math.sin(th)
                l, q = 0.72 * R, 0.030 * R
                T.poly([(x + 0.26 * R * c - 0.4 * q * s, y + 0.26 * R * s + 0.4 * q * c), (x + l * c - 2.4 * q * s, y + l * s + 2.4 * q * c), (x + (l + 0.035 * R) * c, y + (l + 0.035 * R) * s),
                        (x + l * c + 2.4 * q * s, y + l * s - 2.4 * q * c), (x + 0.26 * R * c + 0.4 * q * s, y + 0.26 * R * s - 0.4 * q * c)], I)
            T.disque(x, y, 0.23 * R, O)
            T.disque(x, y, 0.23 * R - e, f)
            T.disque(x, y, 0.09 * R, I)
    T.bandes([filet(N, 0.040), filet(O, 0.010), filet(N, 0.012), filet(O, 0.028), filet(N, 0.015), filet(I, 0.010)])


def deco_composition(T, g):
    """Composition des années 30 : grands disques décalés, bandes et aplats qui changent de couleur en se croisant."""
    # 0 sable, 1 tabac, 2 noir brun, 3 ivoire, 4 vert de gris, 5 brique
    L, H = T.l, T.h
    k = min(L / 2.0, H / 3.0)
    x1, y1, r1 = -0.14 * L, 0.17 * H, 0.66 * k
    x2, y2, r2 = 0.17 * L, -0.19 * H, 0.52 * k
    barre = -0.20 * L
    e = max(0.010, T.noeud)

    def f(x, y):
        d1, d2 = math.hypot(x - x1, y - y1), math.hypot(x - x2, y - y2)
        dans1, dans2, gauche = d1 < r1, d2 < r2, x < barre
        # peigne de filets, à droite en haut
        if 0.30 * L < x < 0.42 * L and y > 0.02 * H and not dans1:
            return 2 if int((x - 0.30 * L) / (0.12 * L) * 9) % 2 == 0 else 0
        if abs(d1 - r1 * 1.12) < e * 0.8 and x > barre:
            return 2
        if abs(d2 - r2 * 1.18) < e * 0.8 and not dans1 and y < y2 + 0.4 * r2:
            return 5
        if dans1 and dans2:
            return 3
        if dans1:
            if gauche:
                return 3 if d1 > 0.62 * r1 else 2
            if d1 < 0.62 * r1:
                return 5 if y < y1 else 1
            return 1 if y > y1 else 2
        if dans2:
            if d2 < 0.45 * r2:
                return 0 if x > x2 else 2
            return 4 if x < x2 else 1
        if gauche:
            return 4 if y < -0.05 * H else 1 if y < 0.36 * H else 2
        if -0.36 * H < y < -0.33 * H or -0.42 * H < y < -0.40 * H:
            return 2
        if y < -0.42 * H:
            return 3
        return 0
    T.champ(f)
    T.rect(barre - e / 2, -H / 2, barre + e / 2, H / 2, 2)
    T.bandes([filet(2, 0.022)])


def annees70_arrondis(T, g):
    """Carreaux arrondis emboîtés, quatre laines qui tournent d'un carreau à l'autre."""
    n = max(2, int(round(T.l / 0.50)))
    m = max(2, int(round(T.h / (T.l / n))))
    w, h = T.l / n, T.h / m
    jeux = ((0, 1, 2, 3), (3, 2, 1, 0), (2, 4, 3, 1), (1, 3, 4, 2))

    def rond(x, y, a, b, r, c):
        P = []
        for sx, sy, t0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
            for i in range(9):
                t = PI / 2 * (t0 + i / 8.0)
                P.append((x + sx * (a - r) + r * math.cos(t), y + sy * (b - r) + r * math.sin(t)))
        T.poly(P, c)
    for j in range(m):
        for i in range(n):
            x, y = -T.l / 2 + (i + 0.5) * w, -T.h / 2 + (j + 0.5) * h
            cs = jeux[(i % 2) + 2 * (j % 2)]
            T.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, cs[0])
            for q, r, c in ((0.88, 0.32, cs[1]), (0.62, 0.40, cs[2]), (0.35, 0.5, cs[3])):
                rond(x, y, q * w / 2, q * h / 2, 2 * r * q * w / 2 * 0.98, c)


def annees70_vagues(T, g):
    """Larges bandes parallèles qui tournent d'un bord à l'autre : un seul geste, cinq laines."""
    L, H = T.l, T.h
    b = 0.105 * L
    # axe en S : deux demi-tours
    R = 0.25 * H
    cx1, cy1 = -L / 2 + 0.10 * L, H / 2 - R - 0.02 * H
    cx2, cy2 = L / 2 - 0.10 * L, cy1 - 2 * R * 0.98
    R = (cy1 - cy2) / 2.0
    cs = (1, 2, 3, 4, 2)
    n = len(cs)

    x0, x1, ym = -0.10 * L, 0.10 * L, (cy1 + cy2) / 2.0

    def f(x, y):
        # distance signée au chemin : à droite en haut, demi-tour, à gauche au milieu, demi-tour, à droite en bas
        D = [y - (cy1 + R) if x <= x1 else math.hypot(x - x1, y - cy1) - R, y - (cy2 - R) if x >= x0 else R - math.hypot(x - x0, y - cy2)]
        if x0 <= x <= x1:
            D.append(ym - y)
        d = min(D, key=abs)
        k = int(math.floor(d / b + n / 2.0))
        return cs[k] if 0 <= k < n else 0
    T.champ(f)


# ----------------------------------------------------------------------------
# Catalogue des modèles
# ----------------------------------------------------------------------------
def _m(nom, laines, densite, peindre=None, format=(2.0, 3.0), **reglages):
    return {"nom": nom, "laines": laines, "densite": densite, "peindre": peindre, "format": format, "reglages": reglages}


POILU = dict(poil="brins", poil_hauteur=0.016, bord="ourlet", irregularite=0.012)
KILIM = dict(poil="plat", epaisseur=0.005, bord="coupe", franges="deux", frange_type="nouees", frange_longueur=0.07, irregularite=0.004, abrash=0.06)
PERSAN = dict(poil="ras", epaisseur=0.010, bord="ourlet", franges="deux", frange_type="nouees", frange_longueur=0.06, abrash=0.07, patine=0.10)
MODERNE = dict(poil="ras", epaisseur=0.013, bord="coupe", franges="aucune", abrash=0.0, patine=0.0)
def _motif(nom, cle, laines, **reglages):
    return _m(nom, laines, "tres_fin", TR.peindre(cle), **dict(dict(MODERNE, bord="ourlet", epaisseur=0.012), **reglages))


ABC = [(u"Couleur A", (226, 216, 196)), (u"Couleur B", (62, 58, 56)), (u"Couleur C", (176, 92, 62)), (u"Fond et marge", (206, 194, 172))]
_abc = lambda *q: [(n, q[i]) for i, (n, _c) in enumerate(ABC)]
MODELES = {
    "damier": _motif(u"Damier", "damier", ABC, largeurs_m=[0.25], hauteurs_m=[0.25], alternance="damier"),
    "rayures": _motif(u"Rayures", "rayures", _abc((228, 220, 204), (52, 74, 98), (188, 142, 84), (228, 220, 204)), largeurs_m=[0.10], alternance="u"),
    "losanges": _motif(u"Losanges", "losanges", _abc((92, 112, 98), (196, 158, 104), (62, 58, 56), (228, 219, 200)), largeurs_m=[0.25], hauteurs_m=[0.40], alternance="damier"),
    "chevrons": _motif(u"Chevrons", "chevrons", _abc((230, 222, 206), (120, 112, 104), (176, 92, 62), (230, 222, 206)), largeurs_m=[0.20], hauteurs_m=[0.06], alternance="v"),
    "cercles": _motif(u"Cercles", "cercles", _abc((190, 96, 62), (62, 84, 96), (220, 170, 90), (230, 220, 200)), largeurs_m=[0.25], hauteurs_m=[0.25], figure=80),
    "filets": _motif(u"Uni à filets", "filets", [(u"Champ", (216, 206, 186)), (u"Filet", (56, 62, 70)), (u"Second filet", (170, 96, 66))], marge=0.10),
    "uni": _m(u"Uni", [(u"Laine", (206, 194, 172))], "moyen", None, bord="ourlet", franges="aucune", abrash=0.03),
    "berbere_losanges": _m(u"Berbère à losanges", [(u"Fond", (229, 219, 198)), (u"Trait", (52, 42, 36))], "gros", berbere_losanges, **dict(POILU, franges="deux", frange_type="libres", frange_longueur=0.10)),
    "berbere_brisees": _m(u"Berbère à lignes brisées", [(u"Fond", (227, 217, 197)), (u"Trait", (50, 41, 37)), (u"Second trait", (150, 118, 86))], "gros", berbere_brisees, **dict(POILU, franges="aucune")),
    "berbere_signes": _m(u"Berbère aux signes de couleur", [(u"Fond", (230, 221, 202)), (u"Noir", (54, 45, 42)), (u"Garance", (178, 62, 48)), (u"Safran", (214, 152, 60)), (u"Indigo", (58, 86, 128)), (u"Rose", (206, 128, 122))],
                         "gros", berbere_signes, (1.6, 2.6), **dict(POILU, poil_hauteur=0.014, franges="deux", frange_type="libres", frange_longueur=0.08)),
    "persan_medaillon": _m(u"Persan à médaillon", [(u"Champ", (140, 36, 38)), (u"Médaillon", (28, 36, 66)), (u"Ivoire", (232, 218, 188)), (u"Bleu clair", (104, 138, 164)), (u"Or", (196, 150, 80)), (u"Vert", (92, 104, 72)), (u"Rose", (204, 134, 112))],
                           "tres_fin", persan_medaillon, **PERSAN),
    "persan_botehs": _m(u"Persan à semis de botehs", [(u"Champ", (30, 38, 64)), (u"Ivoire", (230, 216, 186)), (u"Rouge", (150, 46, 42)), (u"Or", (200, 156, 88)), (u"Bleu clair", (110, 144, 166)), (u"Vert", (104, 116, 82))],
                        "tres_fin", persan_botehs, (1.6, 2.3), **PERSAN),
    "persan_anguleux": _m(u"Persan à médaillon anguleux", [(u"Champ", (158, 62, 42)), (u"Bleu nuit", (34, 42, 66)), (u"Ivoire", (228, 212, 178)), (u"Bleu clair", (112, 142, 158)), (u"Or", (198, 150, 84)), (u"Vert", (98, 110, 82)), (u"Rose", (206, 142, 114))],
                          "fin", persan_heriz, (2.5, 3.5), **PERSAN),
    "caucasien": _m(u"Caucasien à trois octogones", [(u"Champ", (152, 44, 38)), (u"Bleu", (44, 66, 104)), (u"Ivoire", (230, 216, 184)), (u"Vert", (72, 102, 84)), (u"Or", (206, 158, 76)), (u"Brun noir", (44, 34, 32))],
                    "fin", caucasien, (1.6, 2.6), **PERSAN),
    "turkmene": _m(u"Turkmène à guls", [(u"Champ", (116, 32, 34)), (u"Brun noir", (36, 26, 30)), (u"Ivoire", (224, 206, 176)), (u"Brique", (178, 78, 50)), (u"Bleu", (46, 58, 88))],
                   "tres_fin", boukhara, **PERSAN),
    "kilim_losanges": _m(u"Kilim à losanges", [(u"Écru", (228, 214, 184)), (u"Garance", (168, 54, 42)), (u"Indigo", (46, 68, 104)), (u"Ocre", (206, 148, 66)), (u"Brun noir", (50, 40, 38)), (u"Vert gris", (112, 126, 104))],
                         "moyen", kilim_losanges, **KILIM),
    "kilim_bandes": _m(u"Kilim à bandes", [(u"Terre cuite", (176, 80, 52)), (u"Écru", (230, 217, 190)), (u"Indigo", (52, 72, 104)), (u"Ocre", (212, 160, 84)), (u"Brun noir", (54, 43, 40)), (u"Rose passé", (212, 158, 138))],
                       "moyen", kilim_bandes, (1.6, 2.6), **KILIM),
    "kilim_rayures": _m(u"Kilim à rayures", [(u"Écru", (226, 216, 196)), (u"Sable", (198, 176, 144)), (u"Brun", (96, 72, 56)), (u"Terre", (168, 96, 64)), (u"Bleu gris", (92, 110, 124))], "moyen", rayures, **dict(KILIM, frange_type="libres")),
    "berbere_damier": _m(u"Berbère à damier", [(u"Clair", (230, 220, 200)), (u"Foncé", (78, 60, 48))], "gros", damier, **dict(POILU, franges="aucune")),
    "deco_eventails": _m(u"Art déco à éventails", [(u"Noir bleuté", (26, 32, 42)), (u"Or", (190, 150, 86)), (u"Ivoire", (226, 212, 182)), (u"Vert canard", (30, 74, 78))], "fin", deco_eventails, **MODERNE),
    "deco_composition": _m(u"Art déco, composition", [(u"Sable", (212, 194, 162)), (u"Tabac", (142, 98, 60)), (u"Brun noir", (46, 36, 32)), (u"Ivoire", (234, 224, 202)), (u"Vert de gris", (118, 136, 122)), (u"Brique", (172, 82, 54))],
                           "fin", deco_composition, **MODERNE),
    "annees70_arrondis": _m(u"Années 70, carreaux arrondis", [(u"Brun", (78, 46, 32)), (u"Orange", (212, 108, 42)), (u"Crème", (238, 220, 180)), (u"Ocre", (222, 160, 62)), (u"Rouille", (158, 62, 34))], "moyen", annees70_arrondis, **dict(MODERNE, epaisseur=0.016)),
    "annees70_vagues": _m(u"Années 70, grande vague", [(u"Crème", (236, 220, 188)), (u"Brun", (84, 48, 34)), (u"Rouille", (170, 70, 38)), (u"Orange", (218, 118, 48)), (u"Miel", (228, 172, 84))], "moyen", annees70_vagues, **dict(MODERNE, epaisseur=0.016)),
}
REGLABLES = ["uni"] + list(TR.MOTIFS)                     # les plus simples d'abord
ORDRE = REGLABLES + ["berbere_losanges", "berbere_brisees", "berbere_signes", "berbere_damier", "persan_medaillon", "persan_botehs", "persan_anguleux", "caucasien", "turkmene",
         "kilim_losanges", "kilim_bandes", "kilim_rayures", "deco_eventails", "deco_composition", "annees70_arrondis", "annees70_vagues"]


def noeuds_max(modele):
    return LA.NOEUDS_MOTIF if modele in TR.MOTIFS else LA.NOEUDS_MAX


def regles(modele):
    """Réglages de trame que donne un motif réglable, tailles en mètres ({} pour un autre modèle)."""
    if modele not in TR.MOTIFS:
        return {}
    r = dict({"alternance_suite": "A, B"}, **dict((c, x) for c, x in MODELES[modele]["reglages"].items() if c in TR.CLES))
    for c in ("largeurs", "hauteurs"):
        r[c] = ", ".join("%g" % x for x in MODELES[modele]["reglages"].get(c + "_m", [0.25]))
    return r


def dessin(modele, largeur, longueur, par_metre, laines=None, contour=None, graine=1, reglages=None):
    """Grille de nœuds d'un modèle. contour : polygone du tapis s'il n'est pas rectangulaire (les bordures le suivent)."""
    M = MODELES[modele]
    nx, ny = LA.grille(largeur, longueur, par_metre, noeuds_max(modele))
    # contour quelconque : on dessine autour du centre de sa boîte
    P = contour
    if P:
        x0, x1 = min(p[0] for p in P), max(p[0] for p in P)
        y0, y1 = min(p[1] for p in P), max(p[1] for p in P)
        P = [(p[0] - (x0 + x1) / 2.0, p[1] - (y0 + y1) / 2.0) for p in P]
    T = Toile(largeur, longueur, nx, ny, 0, P)
    if getattr(M["peindre"], "reglable", False):
        T.g = bytearray([0 if modele == "filets" else TR.FOND]) * (nx * ny)
        M["peindre"](T, int(graine), dict(regles(modele), **(reglages or {})))
    elif M["peindre"]:
        M["peindre"](T, int(graine))
    return LA.Dessin(nx, ny, T.g, laines or [c for _n, c in M["laines"]])
