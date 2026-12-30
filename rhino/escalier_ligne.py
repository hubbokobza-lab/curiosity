# -*- coding: utf-8 -*-
"""Escalier : la ligne tendue d'un garde-corps ou d'une main courante (Python pur, testable sans Rhino).

    C = couloir(nez, fin, g, bas, haut, palier, cible)    ce qui est permis au-dessus de chaque nez, le long d'un côté développé
    L = tendre(C)                                         la ligne la plus calme dans ce couloir : L.z(s), L.pente(s), L.sommets

Un garde-corps qui passe à hauteur constante au-dessus de chaque nez ondule dès que les marches se resserrent ou s'élargissent. Ici les
nez ne donnent qu'un couloir. On y cherche d'abord le moins de segments droits possible ; à nombre égal, ceux qui restent le plus près
de la hauteur demandée, donc parallèles aux marches d'une volée droite. Les angles sont ensuite arrondis (raccords de courbure constante)
autant que le couloir le permet.

- Le bas du couloir est absolu : aucun point de la ligne ne passe dessous.
- Le haut ne cède que là où aucune ligne ne tient (marches trop serrées au collet) : L.depasse dit de combien et à quelle marche.
- La ligne ne redescend jamais. Sur un palier elle est de niveau, ou elle le traverse sans changer de pente si le couloir le permet.
"""
from __future__ import division, print_function, absolute_import
import math

RAIDE = 1.7                 # pente maximale au collet, choix de dessin ; plus si tout le côté est plus raide (vis autour d'un noyau mince)
SERRE = 0.05                # largeur laissée au couloir là où il est vide
JEU = 0.035                 # retrait du bord du couloir, pour qu'un angle puisse s'arrondir
RACCORD_PALIER = 0.30       # longueur maximale d'un raccord, de part et d'autre de l'angle : au bord d'un palier
RACCORD = 1.60              # dans une volée ou un tournant
SUITE = 0.6                 # part de la pente d'une volée au-dessous de laquelle une ligne en biais sur un palier est refusée
EPS = 1e-9


class Couloir(object):
    """s : stations ; bas, haut : couloir demandé ; mini, maxi : couloir où une ligne existe ; cible : hauteur préférée ;
    plats : [(s0, s1, obligatoire)] ; nez : [(s, z du nez)]."""


def couloir(nez, fin, g, h, bas, haut, palier, cible, plats=(), impose=None, bout=0.0, niveau=(), helice=()):
    """nez : [(s, z, est un palier)], dans l'ordre, l'arrivée comprise ; fin : abscisse du bout. bas, haut : hauteurs admises au-dessus d'un
    nez ; palier : hauteur minimale sur un palier ; cible : hauteur préférée au-dessus d'un nez. plats : parties de niveau obligées.
    bout : longueur dont une partie de niveau peut mordre sur la volée, pour que l'angle s'arrondisse.
    impose : f(rang) -> (hauteur préférée, écart admis dessous, dessus), pour une main courante qui suit le dessus d'une rampe ; None : libre.
    niveau : [(début, fin, début, fin)], parties de niveau à un tournant : raccords des angles compris, puis exclus.
    helice : rangs des paliers où la ligne monte régulièrement d'une volée à l'autre (escalier_retour)."""
    C, R = Couloir(), {}
    haut = max(haut, bas)

    def poser(s, lo, hi, c, u):
        s = round(s, 6)
        if s in R:
            a = R[s]
            R[s] = [max(a[0], lo), min(a[1], hi), max(a[2], c), u]
        else:
            R[s] = [lo, hi, c, u]
    N, C.plats = len(nez), [tuple(p) + (True,) for p in plats]
    s0, z0, _p = nez[0]
    if s0 > EPS:
        poser(0.0, z0 + bas, z0 + haut, z0 + cible, 0.0)
    for k in range(N):
        s, z, pal = nez[k]
        b = palier if pal else bas
        poser(s, z + b, z + max(haut, b), z + max(cible, b), float(k))
        s1 = nez[k + 1][0] if k < N - 1 else fin
        l = s1 - s
        if l < 0.02:
            continue
        if pal and k in helice and k < N - 1:
            for x in (0.25, 0.5, 0.75):
                poser(s + l * x, z + b, z + max(haut, b) + h * x, z + max(cible, b) * (1 - x) + (h + cible) * x, k + x)
        elif pal or k == N - 1:                                          # de niveau, puis la pente de la volée suivante
            q = (l if l < 1.3 * g else g) if k < N - 1 else 0.0         # palier de quelques centimètres, au pivot : la pente y continue
            ici = (z + b, z + max(haut, b), z + max(cible, b))
            for t in ((s1 - q) / 2.0 + s / 2.0, s1 - q) if l - q > EPS else ():
                poser(t, ici[0], ici[1], ici[2], k + (t - s) / l)
            if q:
                for x in (0.5,):
                    poser(s1 - q * x, ici[0], ici[1] + h * (1 - x), ici[2] + h * (1 - x), k + 1 - q * x / l)
            if pal and l - q > 0.05:
                C.plats.append((s, s1 - q, False))
        elif l > 0.05:
            for x in ((0.5,) if l < 0.45 else (0.25, 0.5, 0.75)):
                poser(s + l * x, z + h * x + bas, z + h * x + haut, z + h * x + cible, k + x)
    C.vifs = [tuple(p) for p in plats]                                   # là, la ligne est de niveau, raccords exclus
    if bout and len(C.plats) == 2 and len(C.vifs) == 2 and nez[-1][0] - nez[0][0] > 6 * bout:
        for t, vers in ((plats[0][1] + bout, 0), (plats[1][0] - bout, 1)):
            T = sorted(R)
            for a, b in zip(T, T[1:]):
                if a + 1e-3 < t < b - 1e-3:
                    x = (t - a) / (b - a)
                    R[round(t, 6)] = [p + (q - p) * x for p, q in zip(R[a], R[b])]
        C.plats = [(plats[0][0], plats[0][1] + bout, True), (plats[1][0] - bout, plats[1][1], True)]
    for a, b, a1, b1 in niveau:
        for t in (a, b):
            T = sorted(R)
            for p, q in zip(T, T[1:]):
                if p + 1e-3 < t < q - 1e-3:
                    x = (t - p) / (q - p)
                    R[round(t, 6)] = [y + (w - y) * x for y, w in zip(R[p], R[q])]
        C.plats = [p for p in C.plats if p[2] or p[1] < a - EPS or p[0] > b + EPS] + [(a, b, True)]
        C.vifs.append((a1, b1))
    S = sorted(R)
    C.s, C.h, C.g, C.nez = S, h, g, [(a, z) for a, z, _q in nez]
    C.bas, C.haut, cib = [R[s][0] for s in S], [R[s][1] for s in S], [R[s][2] for s in S]
    if impose:
        for i, s in enumerate(S):
            c = impose(R[s][3])
            if c is None:
                continue
            c, e, f = c
            if [1 for a, b, q in C.plats if q and a - 1e-6 <= s <= b + 1e-6]:    # de niveau : seulement tenu sous la rampe, au premier et au dernier nez
                if min(abs(s - nez[0][0]), abs(s - nez[-1][0])) < 1e-5:
                    C.haut[i] = min(C.haut[i], max(C.bas[i], c + f))
                continue
            C.bas[i], C.haut[i] = max(C.bas[i], min(C.haut[i], c - e)), min(C.haut[i], max(C.bas[i], c + f))
            cib[i] = c
    n, raide = len(S), max(RAIDE, 1.1 * (nez[-1][1] - nez[0][1]) / max(0.05, nez[-1][0] - nez[0][0]))
    C.raide = raide
    lo = list(C.bas)
    for i in range(1, n):                                                # la ligne ne redescend pas
        lo[i] = max(lo[i], lo[i - 1])
    for i in range(n - 2, -1, -1):                                       # ni ne monte plus raide que RAIDE
        lo[i] = max(lo[i], lo[i + 1] - raide * (S[i + 1] - S[i]))
    hi = list(C.haut)
    for i in range(n - 2, -1, -1):
        hi[i] = min(hi[i], hi[i + 1])
    for i in range(1, n):
        hi[i] = min(hi[i], hi[i - 1] + raide * (S[i] - S[i - 1]))
    C.mini, C.maxi = lo, [max(a, b if a <= b else b + SERRE) for a, b in zip(hi, lo)]
    C.cible = [min(max(c, a), b) for c, a, b in zip(cib, lo, C.maxi)]
    C.droits = [(a, b) for (a, _z, pal), (b, _y, _q) in zip(nez, nez[1:]) if not pal and abs(b - a - g) < 0.02 * g]   # volées droites
    C.poids = [(S[min(i + 1, n - 1)] - S[max(i - 1, 0)]) / 2.0 for i in range(n)]
    return C


def _ecart(C, S, i, j, z, p):
    """Somme des écarts au carré à la hauteur préférée, stations i (comprise) à j (exclue), sur la droite qui passe par (s_i, z)."""
    a, b = S[i], S[j]
    w, ws, wss, wc, wcs, wcc = [y - x for x, y in zip(a, b)]
    q = z - p * C.s[i]
    return q * q * w + 2 * q * p * ws + p * p * wss - 2 * q * wc - 2 * p * wcs + wcc


def _brisee(C, lo, hi):
    """Sommets [(s, z)] de la ligne brisée : le moins de segments, puis le plus près de la hauteur préférée. None si rien ne passe."""
    s, n = C.s, len(C.s)
    S, t = [(0.0,) * 6], [0.0] * 6
    for x, c, w in zip(s, C.cible, C.poids):
        t = [a + w * b for a, b in zip(t, (1.0, x, x * x, c, c * x, c * c))]
        S.append(tuple(t))
    total = max(1e-6, S[-1][0]) * 0.01                                   # 10 cm d'écart partout valent 1
    niv = [set([round(min(max(c, a), b), 7), round(a, 7), round(b, 7)] + [round(a + (b - a) * x, 7) for x in (0.25, 0.5, 0.75)])
           for c, a, b in zip(C.cible, lo, hi)]
    zones = []
    for a, b, force in C.plats:
        I = [i for i in range(n) if a - 1e-6 <= s[i] <= b + 1e-6]
        if len(I) < 2:
            continue
        x, y = max(lo[i] for i in I), min(hi[i] for i in I)
        zones.append((I[0], I[-1], force))
        if x <= y + EPS:
            Z = [round(min(max(C.cible[I[0]], x), y), 7)] + [round(x + (y - x) * q, 7) for q in (0, 0.25, 0.5, 0.75, 1.0)]
            for i in range(max(0, I[0] - 3), min(n, I[-1] + 4)):
                niv[i].update(z for z in Z if lo[i] - 1e-6 <= z <= hi[i] + 1e-6)
    pente = SUITE * C.h / C.g
    niv = [sorted(x) for x in niv]
    best = [dict((z, (0.0, None)) for z in niv[0])] + [{} for _i in range(n - 1)]
    for i in range(n - 1):
        for z, (cout, _a) in best[i].items():
            pmin, pmax = -1e-7, C.raide + 0.05
            for j in range(i + 1, n):
                d = s[j] - s[i]
                forces = [f for a, b, f in zones if i < b and j > a]
                for y in niv[j]:
                    p = (y - z) / d
                    if p < pmin - 1e-7 or p > pmax + 1e-7:
                        continue
                    if forces and abs(p) > 1e-6 and (any(forces) or p < pente):
                        continue
                    x = cout + 1.0 + 0.5 * _ecart(C, S, i, j, z, p) / total
                    v = best[j].get(y)
                    if v is None or x < v[0] - 1e-9:
                        best[j][y] = (x, (i, z))
                pmin, pmax = max(pmin, (lo[j] - z) / d), min(pmax, (hi[j] - z) / d)
                if pmin > pmax + 1e-7:
                    break
    if not best[-1]:
        return None
    z = min(best[-1], key=lambda q: best[-1][q][0])
    out, i = [], n - 1
    while True:
        out.append((s[i], z))
        a = best[i][z][1]
        if a is None:
            break
        i, z = a
    out = out[::-1]
    return [q for i, q in enumerate(out) if i in (0, len(out) - 1) or
            abs((q[1] - out[i - 1][1]) / (q[0] - out[i - 1][0]) - (out[i + 1][1] - q[1]) / (out[i + 1][0] - q[0])) > 1e-5]


def _lire(V, s):
    for (a, za), (b, zb) in zip(V, V[1:]):
        if s <= b:
            break
    return za + (zb - za) * (s - a) / (b - a)


def _affiner(C, V, lo, hi):
    """Déplace les sommets pour s'approcher de la hauteur préférée, sans quitter le couloir ni changer le nombre de segments."""
    def cout(V):
        if any(b[0] - a[0] < 0.02 or b[1] < a[1] - 1e-9 or b[1] - a[1] > (C.raide + 0.05) * (b[0] - a[0]) for a, b in zip(V, V[1:])):
            return None
        for a, b, force in C.plats:
            for (x0, y0), (x1, y1) in zip(V, V[1:]):
                if x0 < b - 1e-6 and x1 > a + 1e-6 and y1 - y0 > 1e-7 and (force or (y1 - y0) / (x1 - x0) < SUITE * C.h / C.g):
                    return None
        t, i = 0.0, 0
        for s, c, w, a, b in zip(C.s, C.cible, C.poids, lo, hi):
            while i < len(V) - 2 and s > V[i + 1][0]:
                i += 1
            z = V[i][1] + (V[i + 1][1] - V[i][1]) * (s - V[i][0]) / (V[i + 1][0] - V[i][0])
            if z < a - 1e-7 or z > b + 1e-7:
                return None
            t += w * (z - c) ** 2
        P = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(V, V[1:])]
        biais, i = 0.0, 0
        for a, b in C.droits:                                            # dans une volée droite, la ligne reste parallèle aux marches
            q = (a + b) / 2.0
            while i < len(V) - 2 and q > V[i + 1][0]:
                i += 1
            biais += (b - a) * (P[i] - C.h / C.g) ** 2
        doux = 0.0                                                       # un angle loin du bord du couloir s'arrondit davantage
        for i in range(1, len(V) - 1):
            d = P[i] - P[i - 1]
            if abs(P[i]) > 1e-6 and abs(P[i - 1]) > 1e-6 and abs(d) > 0.05:
                x, z = V[i]
                a = _lire(B1, x) - z if d > 0 else z - _lire(B0, x)
                doux += min(RACCORD, 4.0 * a / abs(d), (x - V[i - 1][0]) * 0.7, (V[i + 1][0] - x) * 0.7)
        return 30.0 * t / total + 2500.0 * biais / total + sum(abs(a - b) for a, b in zip(P, P[1:])) - 0.5 * doux
    total, B0, B1 = sum(C.poids) or 1.0, list(zip(C.s, lo)), list(zip(C.s, hi))
    m = cout(V)
    if m is None or abs(m) < 1e-9:
        return V
    groupes = []                                                         # un segment de niveau bouge d'un bloc
    for i, q in enumerate(V):
        if groupes and abs(V[groupes[-1][-1]][1] - q[1]) < 1e-7:
            groupes[-1].append(i)
        else:
            groupes.append([i])
    pas = 0.04
    while pas > 0.002:
        mieux = False
        essais = [([i], pas * q, 0.0) for i in range(1, len(V) - 1) for q in (2, -2)] + [(G, 0.0, pas * q) for G in groupes for q in (1, -1)]
        for i in range(len(V)):                                          # tout ce qui suit monte, descend ou s'avance ensemble
            essais += [(range(i, len(V)), 0.0, pas), (range(i, len(V)), 0.0, -pas)]
        essais += [([i, i + 1], pas * q, 0.0) for i in range(1, len(V) - 2) for q in (2, -2)]
        for G, ds, dz in essais:
            W = [(s + ds, z + dz) if i in G else (s, z) for i, (s, z) in enumerate(V)]
            x = cout(W)
            if x is not None and x < m - 1e-9:
                V, m, mieux = W, x, True
        if not mieux:
            pas /= 2.0
    i = 1
    while i < len(V) - 1:                                                # un angle qui ne se voit pas disparaît
        W = V[:i] + V[i + 1:]
        x = cout(W)
        if x is not None and x < m + 0.3:
            V, m = W, x
        else:
            i += 1
    return V


class Ligne(object):
    """Segments droits raccordés par des arcs de courbure constante (en développé). sommets : [(s, z, raccord)]."""

    def __init__(self, V, R):
        self.sommets = [(s, z, r) for (s, z), r in zip(V, R)]
        self.p = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(V, V[1:])]

    def _ou(self, s):
        V = self.sommets
        for i in range(1, len(V) - 1):
            a, z, r = V[i]
            if r > EPS and abs(s - a) < r:
                return i, True
            if s <= a:
                return i, False
        return len(V) - 1, False

    def z(self, s):
        i, arc = self._ou(s)
        a, z, r = self.sommets[i]
        if arc:
            p, q = self.p[i - 1], self.p[i]
            return z - p * r + p * (s - a + r) + (q - p) * (s - a + r) ** 2 / (4.0 * r)
        return z + self.p[i - 1] * (s - a)

    def pente(self, s):
        i, arc = self._ou(s)
        a, z, r = self.sommets[i]
        if arc:
            return self.p[i - 1] + (self.p[i] - self.p[i - 1]) * (s - a + r) / (2.0 * r)
        return self.p[i - 1]

    def points(self, arc=0.03):
        """Abscisses qui suffisent à dessiner la ligne : sommets vifs, et raccords coupés tous les arc de pente."""
        out = [self.sommets[0][0], self.sommets[-1][0]]
        for i, (s, _z, r) in enumerate(self.sommets[1:-1], 1):
            if r < 0.005:
                out.append(s)
            else:
                n = max(2, min(24, int(math.ceil(abs(self.p[i] - self.p[i - 1]) / arc))))
                out += [s - r + 2 * r * j / float(n) for j in range(n + 1)]
        return sorted(out)


def _raccords(C, V):
    """Longueur du raccord à chaque sommet : la plus grande qui tienne dans le couloir, pareille des deux côtés de l'angle."""
    n, R = len(V), [0.0] * len(V)
    P = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(V, V[1:])]
    fin = [C.s[0] + i * (C.s[-1] - C.s[0]) / 400.0 for i in range(401)]
    B = list(zip(C.s, C.mini))
    for i in range(1, n - 1):
        s, z = V[i]
        plat = abs(P[i - 1]) < 1e-6 or abs(P[i]) < 1e-6
        r = min([RACCORD_PALIER if plat else RACCORD] + [(b[0] - a[0]) * (1.0 if j in (0, n - 2) else 0.5)
                                                       for j, (a, b) in enumerate(zip(V, V[1:])) if j in (i - 1, i)])
        for a, b in C.vifs:
            if a - 1e-6 <= s <= b + 1e-6:
                r = 0.0
            elif s > b:
                r = min(r, s - b) if P[i - 1] < 1e-6 else r
            elif P[i] < 1e-6:
                r = min(r, a - s)
        while r > 0.005:
            L = Ligne(V, [r if j == i else 0.0 for j in range(n)])
            T = [q for q in C.s + fin if abs(q - s) < r]
            if all(L.z(q) > _lire(B, q) - 1e-7 for q in T) and all(L.z(x) < max(y, _lire(V, x)) + 1e-7 for x, y in zip(C.s, C.maxi) if abs(x - s) < r):
                break
            r *= 0.85
        R[i] = r if r > 0.005 else 0.0
    I = [i for i in range(1, n - 1) if R[i] and not [1 for a, b, f in C.plats if f and a - 0.02 <= V[i][0] <= b + 0.02] and (abs(P[i - 1]) < 1e-6 or abs(P[i]) < 1e-6)]
    for i in I:                                                          # les raccords d'un palier se ressemblent
        R[i] = min(R[j] for j in I)
    return R


def _copie(C, cible):
    D = Couloir()
    D.__dict__.update(C.__dict__)
    D.cible = cible
    return D


_LU = {}


def tendre(C):
    cle = (tuple(C.s), tuple(C.bas), tuple(C.haut), tuple(C.cible), tuple(C.plats), tuple(C.vifs))
    if cle in _LU:
        return _LU[cle]
    V = _brisee(C, C.mini, C.maxi)
    if V and len(V) < 2:                                                 # ce côté n'est qu'un point (le pivot d'un tournant sans volée)
        V = [V[0], (V[0][0] + 0.01, V[0][1])]
    secours = V is None
    libres = [q for q in (V or [])[1:-1] if not [1 for a, b, f in C.plats if f and a - 1e-6 <= q[0] <= b + 1e-6]]
    if secours:                                                          # ne devrait pas arriver : on suit alors le bas du couloir
        V = list(zip(C.s, C.mini))
    elif libres:                                                     # de la place pour arrondir, si elle ne coûte aucun segment
        for j in (JEU, JEU / 2.0):
            lo = [a + min(j, (b - a) / 3.0) for a, b in zip(C.mini, C.maxi)]
            hi = [b - min(j, (b - a) / 3.0) for a, b in zip(C.mini, C.maxi)]
            W = _brisee(C, lo, hi)
            if W and len(W) <= len(V):
                bords = [a + j - c for s, a, c in zip(C.s, C.mini, C.cible) if [1 for p, q, f in C.plats if not f and p - 1e-6 <= s <= q + 1e-6]]
                x = max([0.0] + bords)                                   # la place prise au bord d'un palier l'est sur tout l'escalier
                C = _copie(C, [min(max(c + x, a), b) for c, a, b in zip(C.cible, lo, hi)])
                V = _affiner(C, W, lo, hi)
                break
        else:
            V = _affiner(C, V, C.mini, C.maxi)
    else:
        V = _affiner(C, V, C.mini, C.maxi)
    L = Ligne(V, _raccords(C, V))
    # hauteurs réelles au-dessus des nez, et ce qui dépasse
    L.hauteurs = [L.z(s) - z for s, z in C.nez]
    L.depasse, L.secours = None, secours
    H = [(L.z(s) - b, s) for s, b in zip(C.s, C.haut)]
    x, s = max(H)
    if x > 0.005:
        L.depasse = (x, min(range(len(C.nez)), key=lambda k: abs(C.nez[k][0] - s)))
    if len(_LU) > 400:
        _LU.clear()
    _LU[cle] = L
    return L
