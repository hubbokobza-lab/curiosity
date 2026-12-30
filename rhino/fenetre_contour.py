# -*- coding: utf-8 -*-
"""Contours lisses de l'outil Fenêtre : décalage, découpe par une droite, courbe à rendre à Rhino. Python pur, sans Rhino.

Un contour (boucle) est une liste de côtés, tournant dans le sens direct (la matière vide de la baie est à gauche). Un côté va
d'une pointe à la suivante ; il porte des points exacts de la courbe et leurs tangentes, assez serrés (PAS degrés) pour que tout se
calcule sur eux. Un décalage déplace chaque point le long de sa normale : les points restent exacts, rien n'est approché de proche en
proche. courbe() rend ensuite une spline cubique lisse, contrôlée contre ces points."""
from __future__ import division, print_function, absolute_import
import bisect
import math

PAS = 1.5             # degrés tournés entre deux points d'un côté courbe
RACCORD = 0.5             # degrés : sous cet angle, deux côtés se suivent sans pointe
EPS = 1e-9
FIN = 1e-6            # deux points confondus
JUSTE = 2e-5          # écart admis entre la spline rendue et la courbe (m)


class Cote(object):
    """pts, tan : points et tangentes unitaires ; droit : segment ; src : même valeur = même côté de départ (à recoller)."""
    __slots__ = ("pts", "tan", "droit", "src")

    def __init__(self, pts, tan, droit=False, src=None):
        self.pts, self.tan, self.droit, self.src = pts, tan, droit, src

    def inverse(self):
        return Cote(self.pts[::-1], [(-a, -b) for a, b in reversed(self.tan)], self.droit, self.src)


def segment(a, b, src=None):
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    t = ((b[0] - a[0]) / l, (b[1] - a[1]) / l) if l > 0 else (1.0, 0.0)
    return Cote([tuple(a), tuple(b)], [t, t], True, src)


def arc(cx, cy, r, a0, a1):
    """Arc de a0 à a1 (degrés, sens direct si a1 > a0)."""
    n = max(2, int(math.ceil(abs(a1 - a0) / PAS)))
    s = 1.0 if a1 > a0 else -1.0
    A = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    return Cote([(cx + r * math.cos(a), cy + r * math.sin(a)) for a in A], [(-s * math.sin(a), s * math.cos(a)) for a in A])


def fonction(f, t0, t1, n=2000):
    """Côté suivi par f(t) -> (x, y), rééchantillonné pour tourner de PAS degrés au plus entre deux points."""
    h = (t1 - t0) / n
    P = [f(t0 + i * h) for i in range(n + 1)]
    e = h * 1e-3
    T = []
    for i in range(n + 1):
        t = t0 + i * h
        a, b = (f(max(t0, min(t1, t - e))), f(max(t0, min(t1, t + e))))
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        T.append(((b[0] - a[0]) / l, (b[1] - a[1]) / l) if l > 0 else None)
    for i in range(n + 1):           # tangente nulle au bout : celle du voisin
        if T[i] is None:
            T[i] = next(q for q in (T[i + 1:] if i < n / 2 else T[:i][::-1]) if q is not None)
    return alleger(P, T)


def _tourne(u, v):
    return math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))


def alleger(P, T, pas=PAS, src=None):
    """Garde un point tous les pas degrés tournés, au moins huit, et assez pour que la corde ne quitte pas la courbe de plus de 0,05 mm."""
    n = len(P) - 1
    maxi = max(1, n // 8)
    K, s, l = [0], 0.0, 0.0
    for i in range(1, n + 1):
        s += abs(_tourne(T[i - 1], T[i]))
        l += math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])
        if s >= pas or i - K[-1] >= maxi or i == n or l * math.radians(s) > 4e-4:
            K.append(i)
            s = l = 0.0
    return Cote([P[i] for i in K], [T[i] for i in K], False, src)


def aire(boucle):
    P = points(boucle)
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1]))


def points(boucle):
    """Polyligne fermée, sans répéter le premier point."""
    out = []
    for c in boucle:
        out.extend(c.pts[:-1])
    return out


def orienter(boucle):
    """La même, dans le sens direct."""
    return boucle if aire(boucle) > 0 else [c.inverse() for c in reversed(boucle)]


def boite(boucle):
    P = points(boucle)
    return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)


def miroir(boucle):
    """La même, gauche et droite échangées, dans le sens direct."""
    return orienter([Cote([(-x, y) for x, y in c.pts], [(-a, b) for a, b in c.tan], c.droit, c.src) for c in boucle])


def deplacer(boucle, dx, dy):
    return [Cote([(x + dx, y + dy) for x, y in c.pts], list(c.tan), c.droit, c.src) for c in boucle]


def pointes(boucle, mini=3.0):
    """[(point, angle intérieur en degrés)] là où le contour change de direction ; plus de 180 : creux."""
    out = []
    for a, b in zip(boucle, boucle[1:] + boucle[:1]):
        t = _tourne(a.tan[-1], b.tan[0])
        if abs(t) > mini:
            out.append((a.pts[-1], 180.0 - t))
    return out


def dedans(p, P):
    ok, n = False, len(P)
    for i in range(n):
        a, b = P[i - 1], P[i]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            ok = not ok
    return ok


def distance(p, P):
    """Distance d'un point à la polyligne fermée P."""
    m, x, y = 1e30, p[0], p[1]
    ax, ay = P[-1]
    for bx, by in P:
        ux, uy = bx - ax, by - ay
        l = ux * ux + uy * uy
        t = ((x - ax) * ux + (y - ay) * uy) / l if l > 0 else 0.0
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        dx, dy = x - ax - t * ux, y - ay - t * uy
        d = dx * dx + dy * dy
        if d < m:
            m = d
        ax, ay = bx, by
    return math.sqrt(m)


def _croise(a, b, c, d):
    """Paramètres (s, t) du croisement de ab et cd, ou None."""
    ux, uy, vx, vy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    k = ux * vy - uy * vx
    if abs(k) < 1e-18:
        return None
    wx, wy = c[0] - a[0], c[1] - a[1]
    s, t = (wx * vy - wy * vx) / k, (wx * uy - wy * ux) / k
    return (s, t) if -EPS <= s <= 1 + EPS and -EPS <= t <= 1 + EPS else None


def croisements(chaines):
    """[(chaîne i, paramètre, chaîne j, paramètre)] : croisements entre côtés et d'un côté avec lui-même. Paramètre = rang + fraction."""
    S = []
    for i, c in enumerate(chaines):
        P = c.pts
        for k in range(len(P) - 1):
            a, b = P[k], P[k + 1]
            S.append((min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]), i, k))
    S.sort()
    out, actifs = [], []
    for s in S:
        actifs = [q for q in actifs if q[1] >= s[0] - EPS]
        for q in actifs:
            if q[3] < s[2] - EPS or q[2] > s[3] + EPS or (q[4] == s[4] and abs(q[5] - s[5]) <= 1):
                continue
            P, Q = chaines[q[4]].pts, chaines[s[4]].pts
            r = _croise(P[q[5]], P[q[5] + 1], Q[s[5]], Q[s[5] + 1])
            if r:
                out.append((q[4], q[5] + r[0], s[4], s[5] + r[1]))
        actifs.append(s)
    return out


def _en(c, u):
    """Point et tangente du côté c au paramètre u."""
    n = len(c.pts) - 1
    i = min(max(int(u), 0), n - 1)
    f = u - i
    p, q, s, t = c.pts[i], c.pts[i + 1], c.tan[i], c.tan[i + 1]
    x, y = s[0] + f * (t[0] - s[0]), s[1] + f * (t[1] - s[1])
    l = math.hypot(x, y) or 1.0
    return (p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1])), (x / l, y / l)


def _morceau(c, u, v):
    """Partie du côté c entre les paramètres u < v."""
    (a, ta), (b, tb) = _en(c, u), _en(c, v)
    P, T = [a], [ta]
    for i in range(int(math.floor(u)) + 1, int(math.ceil(v))):
        if math.hypot(c.pts[i][0] - P[-1][0], c.pts[i][1] - P[-1][1]) > FIN:
            P.append(c.pts[i])
            T.append(c.tan[i])
    if len(P) > 1 and math.hypot(b[0] - P[-1][0], b[1] - P[-1][1]) <= FIN:
        P.pop()
        T.pop()
    return Cote(P + [b], T + [tb], c.droit, c.src)


def _coller(cotes):
    """Réunit, dans une boucle, les morceaux voisins d'un même côté de départ quand ils se prolongent."""
    def suite(a, b):
        return a.src is not None and a.src == b.src and a.droit == b.droit and abs(_tourne(a.tan[-1], b.tan[0])) < 1.0
    out = []
    for c in cotes:
        if out and suite(out[-1], c):
            p = out.pop()
            c = segment(p.pts[0], c.pts[-1], c.src) if c.droit else Cote(p.pts + c.pts[1:], p.tan + c.tan[1:], False, c.src)
        out.append(c)
    if len(out) > 1 and suite(out[-1], out[0]):
        p, c = out.pop(), out[0]
        out[0] = segment(p.pts[0], c.pts[-1], c.src) if c.droit else Cote(p.pts + c.pts[1:], p.tan + c.tan[1:], False, c.src)
    return out


def decaler(boucle, d, mini=1e-4):
    """Boucles décalées de d vers l'intérieur : aucune si rien ne reste, plusieurs si un étranglement les sépare. mini : aire (m2)
    sous laquelle un îlot est négligé."""
    if abs(d) < 1e-9:
        return [list(boucle)]
    brut = []
    n = len(boucle)
    bouts = [[c.tan[0], c.tan[-1]] for c in boucle]
    for i in range(n):                          # côtés presque alignés (tangentes lues à un rien près) : même tangente, pour que le décalage se referme
        a, b = bouts[i][1], bouts[(i + 1) % n][0]
        if abs(_tourne(a, b)) < RACCORD:
            l = math.hypot(a[0] + b[0], a[1] + b[1])
            bouts[i][1] = bouts[(i + 1) % n][0] = ((a[0] + b[0]) / l, (a[1] + b[1]) / l)
    for i, c in enumerate(boucle):
        T = [bouts[i][0]] + list(c.tan[1:-1]) + [bouts[i][1]]
        brut.append(Cote([(p[0] - d * t[1], p[1] + d * t[0]) for p, t in zip(c.pts, T)], c.tan if c.droit else T, c.droit, i))
        s = boucle[(i + 1) % n]
        t = _tourne(c.tan[-1], s.tan[0])
        if t * d < 0 and abs(t) >= RACCORD:         # creux : les deux côtés s'écartent, on prolonge en onglet, ou en rond s'il est très aigu
            q, a, b = c.pts[-1], c.tan[-1], s.tan[0]
            if abs(t) < 100.0:
                l = abs(d) * math.tan(math.radians(abs(t)) / 2)
                e, f = brut[-1].pts[-1], (s.pts[0][0] - d * b[1], s.pts[0][1] + d * b[0])
                m = (e[0] + l * a[0], e[1] + l * a[1])
                brut += [segment(e, m, i if c.droit else None), segment(m, f, (i + 1) % n if s.droit else None)]
            else:
                a0 = math.degrees(math.atan2(d * a[0], -d * a[1]))
                brut.append(arc(q[0], q[1], abs(d), a0, a0 + t))
    P = points(boucle)
    marque = abs(d) - 1e-4 - 4e-5
    coupes = dict((i, []) for i in range(len(brut)))
    noeuds = []
    for i, u, j, v in croisements(brut):
        k = len(noeuds)
        noeuds.append(_en(brut[i], u)[0])
        coupes[i].append((u, k))
        coupes[j].append((v, k))
    # bouts qui se touchent : même noeud
    bouts = []
    for i, c in enumerate(brut):
        ids = []
        for p in (c.pts[0], c.pts[-1]):
            for k, q in bouts:
                if abs(q[0] - p[0]) < 2e-6 and abs(q[1] - p[1]) < 2e-6:
                    break
            else:
                k = ("b", len(bouts))
                bouts.append((k, p))
            ids.append(k)
        m = len(c.pts) - 1
        coupes[i] = [(0.0, ids[0])] + sorted(coupes[i], key=lambda q: q[0]) + [(float(m), ids[1])]
    arcs = []
    for i, c in enumerate(brut):
        for (u, a), (v, b) in zip(coupes[i], coupes[i][1:]):
            if v - u < 1e-9:
                if a != b:                      # croisement au bout du côté : les deux noeuds n'en font qu'un
                    arcs.append((a, b, None))
                continue
            m = _en(c, (u + v) / 2)[0]
            if (dedans(m, P) or d < 0) and distance(m, P) >= marque:
                arcs.append((a, b, _morceau(c, u, v)))
    # noeuds confondus
    chef = {}

    def racine(k):
        while chef.get(k, k) != k:
            k = chef[k]
        return k
    for a, b, m in arcs:
        if m is None or (len(m.pts) == 2 and math.hypot(m.pts[0][0] - m.pts[1][0], m.pts[0][1] - m.pts[1][1]) < FIN):
            chef[racine(a)] = racine(b)
    depart = {}
    for a, b, m in arcs:
        if m is not None and racine(a) != racine(b) or (m is not None and len(m.pts) > 4):
            depart.setdefault(racine(a), []).append((racine(b), m))
    out = []
    while depart:
        k0 = next(iter(depart))
        k, suite, vu = k0, [], {}
        while depart.get(k):
            vu[k] = len(suite)
            k2, m = depart[k].pop(0)
            if not depart[k]:
                del depart[k]
            suite.append(m)
            k = k2
            if k in vu:
                b = _coller(suite[vu[k]:])
                if aire(b) * (1 if d > 0 else 1) > mini:
                    out.append(b)
                break
        else:
            continue
    return sorted(out, key=lambda b: -aire(b))


def couper(boucles, axe, val, cote):
    """Garde ce qui est du côté cote (+1 : au-delà, -1 : en deçà) de la droite x = val (axe 0) ou y = val (axe 1)."""
    out = []
    for b in boucles:
        v = val
        while any(abs(p[axe] - v) < 1e-9 for c in b for p in c.pts):
            v += 1.7e-8
        S = []                           # morceaux gardés : [entrée, [côtés], sortie]
        cour, entier = None, True
        premier = None
        for c in b:
            g = [cote * (p[axe] - v) > 0 for p in c.pts]
            cuts = [i + (v - c.pts[i][axe]) / (c.pts[i + 1][axe] - c.pts[i][axe]) for i in range(len(g) - 1) if g[i] != g[i + 1]]
            bornes = [0.0] + cuts + [float(len(g) - 1)]
            dans = g[0]
            for i, (u, w) in enumerate(zip(bornes, bornes[1:])):
                if dans:
                    m = _morceau(c, u, w)
                    if i > 0:                # on entre
                        cour = [m.pts[0], [], None]
                        S.append(cour)
                    if cour is None:         # la boucle commence dedans
                        premier = cour = [None, [], None]
                        S.append(cour)
                    cour[1].append(m)
                    if i < len(bornes) - 2:
                        cour[2] = m.pts[-1]
                        cour = None
                if i < len(bornes) - 2:
                    dans = not dans
                    entier = False
        if entier:
            if S:
                out.append(b)
            continue
        if premier is not None:              # le dernier morceau continue le premier
            der = S[-1]
            if der is not premier and der[2] is None:
                der[1].extend(premier[1])
                der[2] = premier[2]
                S.remove(premier)
        o = 1 - axe
        X = sorted([(s[0][o], i, 0) for i, s in enumerate(S)] + [(s[2][o], i, 1) for i, s in enumerate(S)])
        paire = {}
        for a, z in zip(X[::2], X[1::2]):
            paire[a[1:]] = z[1:]
            paire[z[1:]] = a[1:]
        reste = set(range(len(S)))
        while reste:
            i = i0 = min(reste)
            L = []
            while i in reste:
                reste.discard(i)
                L.extend(S[i][1])
                j = paire[(i, 1)][0]
                L.append(segment(S[i][2], S[j][0]))
                i = j
            if i == i0 and aire(L) > 1e-6:
                out.append(_coller(L))
    return out


def bande(boucles, axe, a, b):
    """Ce qui est entre a et b ; None : sans borne."""
    if a is not None:
        boucles = couper(boucles, axe, a, 1)
    if b is not None:
        boucles = couper(boucles, axe, b, -1)
    return boucles


def sections(P, axe, val):
    """Coordonnées, triées, où la droite (axe 1 : y = val) coupe la polyligne fermée P : intérieur entre la 1re et la 2e, etc."""
    o, out = 1 - axe, []
    for a, b in zip(P, P[1:] + P[:1]):
        if (a[axe] > val) != (b[axe] > val):
            out.append(a[o] + (b[o] - a[o]) * (val - a[axe]) / (b[axe] - a[axe]))
    return sorted(out)


# ----------------------------------------------------------------------------
# Courbe lisse
# ----------------------------------------------------------------------------
def _spline(P, t0, t1):
    """Spline cubique C2 par les points P (n quelconque de coordonnées), tangentes unitaires aux bouts -> (noeuds, dérivées)."""
    n, dim = len(P) - 1, len(P[0])
    h = [math.sqrt(sum((b[k] - a[k]) ** 2 for k in range(dim))) for a, b in zip(P, P[1:])]
    U = [0.0]
    for x in h:
        U.append(U[-1] + x)
    M = [None] * (n + 1)
    M[0], M[n] = tuple(t0), tuple(t1)
    # h[i] m[i-1] + 2 (h[i-1] + h[i]) m[i] + h[i-1] m[i+1] = 3 (...)
    c, d = [0.0] * (n + 1), [M[0]] + [None] * n
    for i in range(1, n):
        a, b, g = h[i], 2 * (h[i - 1] + h[i]), h[i - 1]
        r = [3 * (h[i] * (P[i][k] - P[i - 1][k]) / h[i - 1] + h[i - 1] * (P[i + 1][k] - P[i][k]) / h[i]) for k in range(dim)]
        q = b - a * c[i - 1]
        c[i] = g / q
        d[i] = tuple((r[k] - a * d[i - 1][k]) / q for k in range(dim))
    for i in range(n - 1, 0, -1):
        M[i] = tuple(d[i][k] - c[i] * M[i + 1][k] for k in range(dim))
    return U, M


def _hermite(P, U, M, u):
    i = min(max(bisect.bisect_right(U, u) - 1, 0), len(U) - 2)
    h = U[i + 1] - U[i]
    t = (u - U[i]) / h
    a, b, c, d = (1 + 2 * t) * (1 - t) ** 2, t * (1 - t) ** 2 * h, t * t * (3 - 2 * t), t * t * (t - 1) * h
    return tuple(a * P[i][k] + b * M[i][k] + c * P[i + 1][k] + d * M[i + 1][k] for k in range(len(P[0])))


def _controle(P, U, M):
    """Points de contrôle B-spline (degré 3) et noeuds à la façon de Rhino (sans le premier ni le dernier)."""
    n, dim = len(P) - 1, len(P[0])
    N = [U[0]] * 3 + U[1:-1] + [U[-1]] * 3

    def fleur(i, a, b, c):         # forme polaire du morceau i
        h = U[i + 1] - U[i]
        a, b, c = (a - U[i]) / h, (b - U[i]) / h, (c - U[i]) / h
        B = (P[i], tuple(P[i][k] + M[i][k] * h / 3 for k in range(dim)), tuple(P[i + 1][k] - M[i + 1][k] * h / 3 for k in range(dim)), P[i + 1])
        for t in (a, b, c):
            B = [tuple((1 - t) * p[k] + t * q[k] for k in range(dim)) for p, q in zip(B, B[1:])]
        return B[0]
    C = []
    for j in range(n + 3):
        a, b, c = N[j], N[j + 1], N[j + 2]
        i = min(max(bisect.bisect_right(U, b) - 1, 0), n - 1)
        C.append(fleur(i, a, b, c))
    return C, N


def _ecart(Q, U, M, i, P, a, b):
    """Plus grand écart entre le morceau i de la spline et les points P[a+1:b], chacun projeté au plus près."""
    pire = 0.0
    for j in range(a + 1, b):
        u = U[i] + (j - a) / float(b - a) * (U[i + 1] - U[i])
        e = 1e-4 * (U[i + 1] - U[i])
        for _x in range(4):
            p, q = _hermite(Q, U, M, u), _hermite(Q, U, M, min(u + e, U[-1]))
            v = [(y - x) / e for x, y in zip(p, q)]
            s = sum(x * x for x in v)
            if s < 1e-12:
                break
            u = min(max(u + sum(x * (y - z) for x, y, z in zip(v, P[j], p)) / s, U[0]), U[-1])
        p = _hermite(Q, U, M, u)
        pire = max(pire, math.sqrt(sum((x - y) ** 2 for x, y in zip(p, P[j]))))
    return pire


def courbe(P, t0, t1, juste=JUSTE):
    """Spline cubique lisse par les points P (2D ou 3D), à juste près : (points de contrôle, noeuds, écart)."""
    Q, U, M, e = _interpoler(P, t0, t1, juste)
    return _controle(Q, U, M) + (e,)


def _interpoler(P, t0, t1, juste):
    """(points, paramètres, dérivées, écart). La spline ne passe que par les
    points utiles : une quinzaine pour un cercle ; on en ajoute là où elle s'écarte."""
    n = len(P) - 1
    I = sorted(set(int(round(i * n / 8.0)) for i in range(9)))
    while True:
        Q = [P[i] for i in I]
        U, M = _spline(Q, t0, t1)
        E = [_ecart(Q, U, M, i, P, a, b) for i, (a, b) in enumerate(zip(I, I[1:]))]
        plus = [(a + b) // 2 for a, b, e in zip(I, I[1:], E) if e > juste and b - a > 1]
        if not plus:
            return Q, U, M, max(E)
        I = sorted(set(I + plus))


def verifier(boucle, Refus):
    """Lève Refus si le contour se croise lui-même ou ne se referme pas."""
    for a, b in zip(boucle, boucle[1:] + boucle[:1]):
        if math.hypot(a.pts[-1][0] - b.pts[0][0], a.pts[-1][1] - b.pts[0][1]) > 1e-4:
            raise Refus(u"la courbe n'est pas fermée.")
    n = len(boucle)
    for i, u, j, v in croisements(boucle):
        m = len(boucle[i].pts) - 1
        k = len(boucle[j].pts) - 1
        voisins = (j == (i + 1) % n and u > m - 1e-6 and v < 1e-6) or (i == (j + 1) % n and v > k - 1e-6 and u < 1e-6)
        if not voisins and not (i == j and abs(u - v) > m - 1 - 1e-6 and n == 1 and min(u, v) < 1e-6 and max(u, v) > m - 1e-6):
            raise Refus(u"la courbe se croise elle-même.")


# ----------------------------------------------------------------------------
# D'un repère à l'autre, et au texte
# ----------------------------------------------------------------------------
def transformer(boucle, f, juste=1e-6):
    """Image d'un contour par f(x, y) -> (x, y). Un segment qui reste droit reste un segment."""
    out = []
    for c in boucle:
        P, n = c.pts, 48
        if c.droit:
            (ax, ay), (bx, by) = P
            P = [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n + 1)]
            T = [c.tan[0]] * (n + 1)
        else:
            T = c.tan
        Q, V, e = [f(*p) for p in P], [], 1e-5
        for (x, y), (u, v) in zip(P, T):
            a, b = f(x - e * u, y - e * v), f(x + e * u, y + e * v)
            l = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            V.append(((b[0] - a[0]) / l, (b[1] - a[1]) / l))
        d = droite(Q, juste)
        out.append(segment(Q[0], Q[-1], c.src) if d else Cote(Q, V, False, c.src))
    return out


def droite(Q, juste=1e-6):
    """Vrai si les points sont alignés."""
    (ax, ay), (bx, by) = Q[0], Q[-1]
    l = math.hypot(bx - ax, by - ay)
    return l > 1e-9 and all(abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) <= juste * l for x, y in Q)


def coder(cotes):
    """Texte court d'un contour ou d'une ligne : « s » et deux points, ou « c » et les points de passage avec leurs dérivées."""
    out = []
    n = lambda v: ("%.6f" % v).rstrip("0").rstrip(".")
    for c in cotes:
        if c.droit:
            out.append("s " + " ".join(n(v) for p in c.pts for v in p))
        else:
            Q, _U, M, _e = _interpoler(c.pts, c.tan[0], c.tan[-1], JUSTE)
            out.append("c " + " ".join(n(v) for q, m in zip(Q, M) for v in q + m))
    return ";".join(out)


def decoder(texte):
    out = []
    for m in texte.split(";"):
        g, V = m[0], [float(v) for v in m[1:].split()]
        if g == "s":
            out.append(segment((V[0], V[1]), (V[2], V[3])))
            continue
        L = [V[i:i + 4] for i in range(0, len(V), 4)]
        P, T = [], []
        for a, b in zip(L, L[1:]):
            h = math.hypot(b[0] - a[0], b[1] - a[1])
            q = 12
            for i in range(q + (b is L[-1])):
                t = i / q
                A = ((1 + 2 * t) * (1 - t) ** 2, t * (1 - t) ** 2 * h, t * t * (3 - 2 * t), t * t * (t - 1) * h)
                B = (6 * t * (t - 1) / h, (1 - t) * (1 - 3 * t), 6 * t * (1 - t) / h, t * (3 * t - 2))
                P.append(tuple(A[0] * a[k] + A[1] * a[k + 2] + A[2] * b[k] + A[3] * b[k + 2] for k in (0, 1)))
                d = [B[0] * a[k] + B[1] * a[k + 2] + B[2] * b[k] + B[3] * b[k + 2] for k in (0, 1)]
                l = math.hypot(*d) or 1.0
                T.append((d[0] / l, d[1] / l))
        out.append(alleger(P, T))
    for a, b in zip(out, out[1:] + out[:1]):        # l'arrondi du texte ne doit pas ouvrir le contour
        if math.hypot(a.pts[-1][0] - b.pts[0][0], a.pts[-1][1] - b.pts[0][1]) < 5e-6:
            a.pts[-1] = b.pts[0]
    return out
