# -*- coding: utf-8 -*-
"""Calcul d'un coussin, en Python pur (ni Rhino, ni hasard) : le contour plat est doublé, cousu au bord, gonflé, puis il tombe
sur son support et s'y arrête. Le tissu est calculé par tissu.py. Mètres.

    r = regler({"finesse": "moyenne"})
    for avance, message in calculer(contour, repere, r, obstacle, resultat):   # générateur : afficher, lire Échap
        ...
    resultat["points"], resultat["dessus"], resultat["dessous"], resultat["plat"], resultat["couture"]

contour : [(x, y)] fermé, dans repere = (origine, u, v, n). obstacle : tissu.ContactMaillage ou tissu.Obstacles, ou None (le coussin reste où il est)."""
from __future__ import division
import math
import gdl_quads
import tissu

FINESSES = {"legere": (130, 1), "moyenne": (330, 1), "fine": (256, 2), "apercu": (80, 1)}       # mailles par face pendant la pose, puis divisions en quatre
PORTEE = 0.025
APPROCHE = 0.12            # hauteur d'où l'on descend vers le plan dessiné pour chercher le support
PAS_FIN = 1.0 / 900
PAS_PLIS = (220, 90)
PESANTEUR = 6.0            # un garnissage de fibre pèse peu : à 9,81, le coussin s'étale comme un sac de sable
DEFAUTS = {"gonflage": 80.0, "fermete": 50.0, "epaisseur": 0.15, "plis_couture": 50.0, "plis_coin": 20.0, "bouton": "aucun",
           "finesse": "moyenne", "passepoil": 0.0, "graine": 1}


class Refus(Exception):
    """Ce contour ne fait pas un coussin (message en français, avec la cause)."""


def regler(v=None):
    r = dict(DEFAUTS)
    r.update((c, q) for c, q in (v or {}).items() if q is not None)
    return r


# ----------------------------------------------------------------------------
# Le patron : un maillage à plat
# ----------------------------------------------------------------------------
def _long(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def aire2(C):
    return 0.5 * sum(C[i - 1][0] * C[i][1] - C[i][0] * C[i - 1][1] for i in range(len(C)))


def coins(C, seuil=28.0):
    """Rangs des sommets où le contour tourne franchement. Un arc finement découpé n'en a pas."""
    out, n = [], len(C)
    for i in range(n):
        a, b, c = C[i - 1], C[i], C[(i + 1) % n]
        u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        if abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))) > seuil:
            out.append(i)
    return out


def dedans(C, x, y):
    r = False
    for i in range(len(C)):
        (x0, y0), (x1, y1) = C[i - 1], C[i]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            r = not r
    return r


def _ecart(C, x, y):
    d = 1e9
    for i in range(len(C)):
        (x0, y0), (x1, y1) = C[i - 1], C[i]
        ux, uy = x1 - x0, y1 - y0
        q = ux * ux + uy * uy
        t = max(0.0, min(1.0, ((x - x0) * ux + (y - y0) * uy) / q)) if q else 0.0
        d = min(d, (x0 + t * ux - x) ** 2 + (y0 + t * uy - y) ** 2)
    return math.sqrt(d)


class Contour(object):
    """Le bord, repéré par sa longueur : un point ajouté au milieu d'une couture tombe sur la courbe, pas sur la corde."""

    def __init__(self, C):
        C = [(float(p[0]), float(p[1])) for p in C]
        C = [p for i, p in enumerate(C) if _long(C[i - 1], p) > 1e-6]
        if len(C) < 3:
            raise Refus(u"le contour n'a pas trois côtés")
        if _croise(C):
            raise Refus(u"le contour se recoupe")
        self.C = C if aire2(C) > 0 else C[::-1]
        self.aire = aire2(self.C)
        self.cumul = [0.0]
        for i in range(len(self.C)):
            self.cumul.append(self.cumul[-1] + _long(self.C[i], self.C[(i + 1) % len(self.C)]))
        self.tour = self.cumul[-1]
        self.coins = coins(self.C)

    def en(self, s):
        s %= self.tour
        a, b = 0, len(self.C)
        while b - a > 1:
            m = (a + b) // 2
            if self.cumul[m] <= s:
                a = m
            else:
                b = m
        p, q = self.C[a], self.C[(a + 1) % len(self.C)]
        t = (s - self.cumul[a]) / ((self.cumul[a + 1] - self.cumul[a]) or 1.0)
        return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t

    def cotes(self):
        """[(début, fin)] entre deux coins, en longueur ; un seul tour s'il n'y en a pas."""
        if not self.coins:
            return [(0.0, self.tour)]
        s = [self.cumul[i] for i in self.coins]
        return [(s[i], s[(i + 1) % len(s)] + (self.tour if i == len(s) - 1 else 0.0)) for i in range(len(s))]

    def droit(self, s0, s1):
        a, b = self.en(s0), self.en(s1 - 1e-9)
        l = _long(a, b)
        return l > 1e-6 and abs(s1 - s0 - l) < 0.002 * l


def _croise(C):
    n = len(C)

    def cote(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i in range(n):
        a, b = C[i - 1], C[i]
        x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        for j in range(i + 2, n):
            c, d = C[j - 1], C[j]
            if (i == 0 and j == n - 1) or max(c[0], d[0]) < x0 or min(c[0], d[0]) > x1 or max(c[1], d[1]) < y0 or min(c[1], d[1]) > y1:
                continue
            if cote(a, b, c) * cote(a, b, d) < 0 and cote(c, d, a) * cote(c, d, b) < 0:
                return True
    return False


def patron(contour, mailles):
    """Maillage à plat : {"plat": [(x, y)], "faces": triangles, "bord": {point: longueur sur le contour}, "axe": sens du droit fil}.
    Quatre côtés droits : une trame ; sinon une trame carrée coupée au contour."""
    c = contour
    h = math.sqrt(c.aire / mailles)
    cotes = c.cotes()
    droits = [q for q in cotes if c.droit(*q)]
    if droits:
        s0, s1 = max(droits, key=lambda q: round(q[1] - q[0], 6))
        a, b = c.en(s0), c.en(s1 - 1e-9)
        axe = math.atan2(b[1] - a[1], b[0] - a[0])
    else:
        axe = 0.0
    if len(cotes) == 4 and len(droits) == 4:
        A = [c.en(q[0]) for q in cotes]
        n = [max(4, int(round(max(cotes[k][1] - cotes[k][0], cotes[k + 2][1] - cotes[k + 2][0]) / h))) for k in (0, 1)]
        P, F, bord = [], [], {}
        for j in range(n[1] + 1):
            for i in range(n[0] + 1):
                u, v = i / n[0], j / n[1]
                P.append(tuple((1 - u) * (1 - v) * A[0][k] + u * (1 - v) * A[1][k] + u * v * A[2][k] + (1 - u) * v * A[3][k] for k in (0, 1)))
                r = len(P) - 1
                if j == 0 or i == n[0] or j == n[1] or i == 0:
                    k, t = (0, u) if j == 0 else (1, v) if i == n[0] else (2, 1 - u) if j == n[1] else (3, 1 - v)
                    bord[r] = cotes[k][0] + t * (cotes[k][1] - cotes[k][0])
        for j in range(n[1]):
            for i in range(n[0]):
                a = j * (n[0] + 1) + i
                b, d, e = a + 1, a + n[0] + 2, a + n[0] + 1
                # la diagonale part vers le coin le plus proche : un coin tenu par un seul triangle resterait plat
                F += [(a, b, d), (a, d, e)] if (i < n[0] / 2.0) == (j < n[1] / 2.0) else [(a, b, e), (b, d, e)]
        return {"plat": P, "faces": F, "bord": bord, "axe": axe}
    B, bord = [], {}
    for s0, s1 in cotes:
        n = max(2 if len(cotes) > 2 else 4 if len(cotes) == 2 else 8, int(round((s1 - s0) / h)))
        for i in range(n):
            bord[len(B)] = s0 + (s1 - s0) * i / n
            B.append(c.en(bord[len(B)]))
    cs, sn = math.cos(axe), math.sin(axe)
    T = [(x * cs + y * sn, -x * sn + y * cs) for x, y in B]
    x0, x1, y0, y1 = min(p[0] for p in T), max(p[0] for p in T), min(p[1] for p in T), max(p[1] for p in T)
    nx, ny = int((x1 - x0) / h), int((y1 - y0) / h)
    dx, dy = (x1 - x0 - nx * h) / 2.0, (y1 - y0 - ny * h) / 2.0
    P = list(B)
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = x0 + dx + i * h, y0 + dy + j * h
            x, y = u * cs - v * sn, u * sn + v * cs
            if dedans(B, x, y) and _ecart(B, x, y) > 0.6 * h:
                P.append((x, y))
    F = [f for f in delaunay(P) if dedans(B, sum(P[i][0] for i in f) / 3.0, sum(P[i][1] for i in f) / 3.0)
         and abs(aire2([P[i] for i in f])) > 1e-4 * h * h]
    vus = set((min(a, b), max(a, b)) for f in F for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])))
    if any((min(i, (i + 1) % len(B)), max(i, (i + 1) % len(B))) not in vus for i in range(len(B))) or len(tissu.bords(F)) != len(B):
        raise Refus(u"le contour est trop étroit par endroits pour cette finesse")
    return {"plat": P, "faces": F, "bord": bord, "axe": axe}


def delaunay(P):
    """Triangulation de Delaunay (Bowyer-Watson). Une trame carrée a ses points par quatre sur un cercle : chaque point est
    soulevé d'un rien, toujours le même, pour que le choix de la diagonale soit net."""
    x0, x1 = min(p[0] for p in P), max(p[0] for p in P)
    y0, y1 = min(p[1] for p in P), max(p[1] for p in P)
    d = max(x1 - x0, y1 - y0) or 1.0
    Q, n = [((p[0] - x0) / d, (p[1] - y0) / d) for p in P], len(P)
    Q += [(-40.0, -40.0), (41.0, -40.0), (0.5, 60.0)]
    Z = [x * x + y * y + (((i * 7919) % 1009) * 1e-9 if i < n else 0.0) for i, (x, y) in enumerate(Q)]
    T = {}

    def ajouter(a, b, c):
        ax, ay, az = Q[a][0], Q[a][1], Z[a]
        bx, by, bz = Q[b][0] - ax, Q[b][1] - ay, Z[b] - az
        cx, cy, cz = Q[c][0] - ax, Q[c][1] - ay, Z[c] - az
        w = bx * cy - by * cx
        # plan du triangle sur le paraboloïde : un point est dans le cercle s'il passe dessous
        T[(a, b, c)] = (ax, ay, az, (bz * cy - by * cz) / w, (bx * cz - bz * cx) / w)
    ajouter(n, n + 1, n + 2)
    for i in range(n):
        x, y, z = Q[i][0], Q[i][1], Z[i]
        mauvais = [t for t, (ax, ay, az, p, q) in T.items() if z - az < p * (x - ax) + q * (y - ay)]
        cotes = {}
        for t in mauvais:
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                cotes[e] = 1
            del T[t]
        for a, b in sorted(cotes):
            if (b, a) not in cotes:
                ajouter(a, b, i)
    return sorted(t for t in T if max(t) < n)


def sac(p, contour, r):
    """Le patron doublé et cousu : {"plat", "faces", "dessus", "dessous", "bord"}. Les points du bord servent aux deux faces."""
    n, plat, faces = len(p["plat"]), list(p["plat"]), p["faces"]
    renvoi = {}
    for i in range(n):
        if i in p["bord"]:
            renvoi[i] = i
        else:
            renvoi[i] = len(plat)
            plat.append(plat[i])
    dessous = [(renvoi[a], renvoi[c], renvoi[b]) for a, b, c in faces]
    # une arête coupée entre deux points du bord serait commune aux deux faces : la couture n'aurait plus deux côtés
    return {"plat": plat, "dessus": list(faces), "dessous": dessous, "bord": dict(p["bord"]), "axe": p["axe"]}


def _couper_les_ponts(p):
    """Une arête intérieure qui relie deux points du bord est coupée en son milieu."""
    B, F, P = p["bord"], list(p["faces"]), list(p["plat"])
    libres = set(tissu.bords(F))
    for a, b in [q for q in tissu.aretes(F)[0] if q[0] in B and q[1] in B and q not in libres]:
        m = len(P)
        P.append(((P[a][0] + P[b][0]) / 2.0, (P[a][1] + P[b][1]) / 2.0))
        G = []
        for f in F:
            if a in f and b in f:
                i = [k for k in range(3) if f[k] in (a, b) and f[(k + 1) % 3] in (a, b)][0]
                u, v, w = f[i], f[(i + 1) % 3], f[(i + 2) % 3]
                G += [(u, m, w), (m, v, w)]
            else:
                G.append(f)
        F = G
    return dict(p, plat=P, faces=F)


def volume_plein(contour):
    """Volume du sac gonflé à fond : formule connue du sac en papier, pour le rectangle de même aire et de même tour."""
    w = _largeur(contour)
    k = contour.aire / (w * w)
    return w ** 3 * (k / math.pi - 0.142 * (1.0 - 10.0 ** -k))


# ----------------------------------------------------------------------------
# Le calcul
# ----------------------------------------------------------------------------
def _tissu(P3, s, contour, r):
    """Tissu et liens du sac : droit fil raide, biais souple, couture froncée."""
    F = s["dessus"] + s["dessous"]
    t = tissu.Tissu(P3, F, masse=1.5, epaisseur=0.004, frottement=0.75, amorti=0.06)
    plat, bord = s["plat"], s["bord"]
    A, V = tissu.aretes(F)
    droit, biais, couture = [], [], []
    ax, ay = math.cos(s["axe"]), math.sin(s["axe"])
    for a, b in A:
        l = _long(plat[a], plat[b])
        if a in bord and b in bord:
            couture.append((a, b, l))
        else:
            q = abs((plat[b][0] - plat[a][0]) * ax + (plat[b][1] - plat[a][1]) * ay) / l
            (droit if q > 0.94 or q < 0.34 else biais).append((a, b, l))
    pf, pc = r["plis_couture"] / 100.0, r["plis_coin"] / 100.0
    au_coin = [contour.cumul[i] for i in contour.coins]
    rayon = 0.16 * math.sqrt(contour.aire)
    L = []
    for a, b, l in couture:
        m = _milieu(bord[a], bord[b], contour.tour)
        d = min([min(abs(m - q), contour.tour - abs(m - q)) for q in au_coin] or [1e9])
        L.append(l * (1.0 - 0.20 * pf - 0.30 * pc * max(0.0, 1.0 - d / rayon)))
    for q, k in ((droit, 1.0), (biais, 0.45)):
        t.lier([(a, b) for a, b, _l in q], [l for _a, _b, l in q], k)
    t.lier([(a, b) for a, b, _l in couture], L, 1.0)
    # la couture ne plie pas : seuls les plis de chaque face résistent
    n = len(plat)
    dessus = set(i for f in s["dessus"] for i in f) - set(bord)
    V = [(a, b) for a, b in V if (a in dessus) == (b in dessus) or a in bord or b in bord]
    if n:
        t.lier(V, [_long(plat[a], plat[b]) for a, b in V], 0.03, -1)
    B = boutons(s, contour, r)
    # le garnissage : dessus et dessous reliés par de la fibre, qui plafonne l'épaisseur et résiste à l'écrasement ; un gaz seul viderait les coins
    bas = dict((plat[i], i) for f in s["dessous"] for i in f if i not in bord)
    w = 0.5 * _largeur(contour)
    P, H = [], []
    for i in sorted(dessus):
        q = min(1.0, _ecart(contour.C, *plat[i]) / w)
        P.append((i, bas[plat[i]]))
        H.append(r["epaisseur"] * (q * (2.0 - q)) ** 0.6)
    pris = set(q for paires, _l in B for q in paires)
    # près de la couture, le tissu est libre : c'est là qu'il plisse
    libre = [k for k in range(len(P)) if P[k] not in pris and H[k] > 0.62 * r["epaisseur"]]
    t.lier([P[k] for k in libre], [H[k] for k in libre], 0.35, 1)
    bord_libre = [k for k in range(len(P)) if P[k] not in pris and H[k] <= 0.62 * r["epaisseur"]]
    t.lier([P[k] for k in bord_libre], [0.88 * r["epaisseur"]] * len(bord_libre), 0.35, 1)       # il ne gonfle pas plus haut que le milieu
    if not B:
        t.lier([P[k] for k in libre], [H[k] * (0.25 + 0.6 * r["gonflage"] / 100.0) for k in libre], 0.02 + 0.10 * r["fermete"] / 100.0, -1)
    for paires, l in B:
        t.lier(paires, [l] * len(paires), 0.6, 1)
    return t


def _armature(t, s, r, L=None, part=1.0):
    """Tenue du garnissage : sans elle, un coussin adossé se plie en deux comme un sac vide. Une cinquantaine de points gardent au moins
    la distance qu'ils ont dans le coussin gonflé. Rend les liens, à redonner au tissu affiné (les premiers points y gardent leur rang)."""
    if L is None:
        P, n = s["plat"], len(s["plat"])
        x0, x1, y0, y1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
        cases = {}
        haut = set(i for f in s["dessus"] for i in f)
        c = max(x1 - x0, y1 - y0) / 5.0
        for i in range(n):                   # un point par case et par face, le plus près du centre de la case
            u, v = (P[i][0] - x0) / c, (P[i][1] - y0) / c
            k = (i in haut, int(u), int(v))
            d = (round((u - k[1] - 0.5) ** 2 + (v - k[2] - 0.5) ** 2, 9), i)
            if k not in cases or d < cases[k]:
                cases[k] = d
        A = sorted(d[1] for d in cases.values())
        L = [(a, b, 0.97 * t.distance(a, b)) for i, a in enumerate(A) for b in A[i + 1:] if _long(P[a], P[b]) > 1.6 * c]
    t.lier([q[:2] for q in L], [q[2] for q in L], part * (0.05 + 0.15 * r["fermete"] / 100.0), -1)
    return L


def _largeur(contour):
    """Petit côté du rectangle de même aire et de même tour."""
    d = contour.tour ** 2 / 4.0 - 4.0 * contour.aire
    return (contour.tour / 2.0 - math.sqrt(d)) / 2.0 if d > 0 else math.sqrt(contour.aire)


def _milieu(a, b, tour):
    if abs(a - b) > tour / 2.0:
        a, b = min(a, b) + tour, max(a, b)
    return ((a + b) / 2.0) % tour


def centres(contour, r):
    """Places des boutons, à plat : aucun, un au centre, ou un capiton en quinconce."""
    if r["bouton"] == "aucun":
        return []
    C = contour.C
    x = sum(p[0] for p in C) / len(C)
    y = sum(p[1] for p in C) / len(C)
    if len(C) > 2:
        a = [C[i - 1][0] * C[i][1] - C[i][0] * C[i - 1][1] for i in range(len(C))]
        x = sum((C[i - 1][0] + C[i][0]) * a[i] for i in range(len(C))) / (3.0 * sum(a))
        y = sum((C[i - 1][1] + C[i][1]) * a[i] for i in range(len(C))) / (3.0 * sum(a))
    if r["bouton"] == "centre":
        return [(x, y)] if dedans(C, x, y) else []
    pas = max(0.12, min(0.2, math.sqrt(contour.aire) / 3.2))
    k = int(math.ceil(contour.tour / pas))
    ax = 0.0
    droits = [q for q in contour.cotes() if contour.droit(*q)]
    if droits:
        a, b = [contour.en(q) for q in max(droits, key=lambda q: round(q[1] - q[0], 6))]
        ax = math.atan2(b[1] - a[1], b[0] - a[0])
    out = []
    for j in range(-k, k + 1):
        for i in range(-k, k + 1):
            u, v = (i + 0.5 * (j % 2)) * pas, j * pas * 0.5
            q = (x + u * math.cos(ax) - v * math.sin(ax), y + u * math.sin(ax) + v * math.cos(ax))
            if dedans(C, *q) and _ecart(C, *q) > 0.6 * pas:
                out.append(q)
    return out


def boutons(s, contour, r):
    """[(paires dessus dessous, longueur du fil)]"""
    out = []
    if r["bouton"] == "aucun":
        return out
    haut = [i for i in sorted(set(i for f in s["dessus"] for i in f)) if i not in s["bord"]]
    bas = dict((s["plat"][i], i) for f in s["dessous"] for i in f)
    for c in centres(contour, r):
        L = sorted(haut, key=lambda i: (round(_long(s["plat"][i], c), 7), i))
        proches = [i for i in L if _long(s["plat"][i], c) < 0.012] or L[:1]
        out.append(([(i, bas[s["plat"][i]]) for i in proches], 0.02 if r["bouton"] == "centre" else 0.03))
    return out


def _bruit(graine):
    g = (int(graine) * 7919 + 12345) & 0x7fffffff
    while True:
        g = (g * 1103515245 + 12345) & 0x7fffffff
        yield (g >> 8) / float(1 << 22) - 1.0


def _subdiviser(s, P3, contour, obstacle=None):
    F, M = tissu.affiner(s["dessus"] + s["dessous"], len(P3))
    if obstacle is not None:
        obstacle.heriter(M, len(P3))
    plat, bord = tissu.milieux(s["plat"], M), dict(s["bord"])
    for k, (a, b) in enumerate(M):
        if a in bord and b in bord:
            i = len(P3) + k
            bord[i] = _milieu(bord[a], bord[b], contour.tour)
            plat[i] = contour.en(bord[i])
    n = 4 * len(s["dessus"])
    return dict(s, plat=plat, bord=bord, dessus=F[:n], dessous=F[n:]), _lisser_milieux(P3, s["dessus"] + s["dessous"], M)


def _lisser_milieux(P, F, M):
    """Milieux posés sur la surface courbe plutôt que sur la corde : moyenne des arêtes voisines (papillon simplifié)."""
    opp = {}
    for a, b, c in F:
        for i, j, k in ((a, b, c), (b, c, a), (c, a, b)):
            opp.setdefault((min(i, j), max(i, j)), []).append(k)
    Q = list(P)
    for a, b in M:
        o = opp[(a, b)]
        m = [(P[a][k] + P[b][k]) / 2.0 for k in range(3)]
        if len(o) == 2:
            u = []
            for c in o:
                u += [q for q in opp.get((min(a, c), max(a, c)), []) if q != b] + [q for q in opp.get((min(b, c), max(b, c)), []) if q != a]
            if len(u) == 4:
                m = [m[k] + (P[o[0]][k] + P[o[1]][k]) / 8.0 - sum(P[q][k] for q in u) / 16.0 for k in range(3)]
        Q.append(tuple(m))
    return Q


def _degager(P, plan, n, obstacle):
    """De combien reculer le coussin le long de n pour qu'aucun point ne soit entré dans l'obstacle, ni passé derrière une feuille.
    Chaque point est suivi depuis APPROCHE au-dessus du plan dessiné : le plan peut être à fleur du support, ou un peu dedans."""
    pas, mieux = 0.6 * PORTEE, 0.0
    for p, q in zip(P, plan):
        o = [q[k] + APPROCHE * n[k] for k in range(3)]
        d = [p[k] - o[k] for k in range(3)]
        m = max(1, int(math.ceil(math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2) / pas)))
        dehors, cote = False, {}
        for i in range(m + 1):
            x = [o[k] + d[k] * i / m for k in range(3)]
            e = 0.0
            for s, j, ferme in obstacle.signes(*x):
                if ferme and s < 0.0 or not ferme and s * cote.setdefault(j, s) < 0.0:
                    e = max(e, abs(s))
            if e <= 0.0:
                dehors = True
            elif dehors:                     # parti de dedans (un dossier épais), il faut d'abord en être sorti
                mieux = max(mieux, sum((x[k] - p[k]) * n[k] for k in range(3)) + e + 0.006)
                break
    return mieux


def _chute(P, obstacle, maxi=3.0):
    """Hauteur dont le coussin peut descendre d'un bloc avant d'approcher son support ; None s'il n'y a rien dessous."""
    pas, bas = 0.7 * PORTEE, None
    n = int(maxi / pas)
    # les points les plus bas de chaque case de 3 cm suffisent
    cases = {}
    for p in P:
        k = (int(math.floor(p[0] / 0.03)), int(math.floor(p[1] / 0.03)))
        if k not in cases or p[2] < cases[k][2]:
            cases[k] = p
    for k in sorted(cases):
        x, y, z = cases[k]
        for i in range(n if bas is None else bas):
            if obstacle(None, x, y, z - i * pas):
                bas = i
                break
    return None if bas is None else max(0.0, (bas - 1) * pas)


def calculer(C, repere, r, obstacle, res, tranche=0.04):
    """Générateur : (part de 0 à 1, message) ; remplit res à la fin. Lève Refus avant de commencer si le contour ne convient pas."""
    contour = C if isinstance(C, Contour) else Contour(C)
    if isinstance(obstacle, tissu.ContactMaillage):
        obstacle = tissu.Obstacles([obstacle])
    if obstacle is not None:
        obstacle.oublier()
    if math.sqrt(contour.aire) < 0.08:
        raise Refus(u"le contour est trop petit (moins de 8 cm de côté)")
    if math.sqrt(contour.aire) > 3.0:
        raise Refus(u"le contour est trop grand (plus de 3 m de côté)")
    O, U, V, N = repere
    if N[2] < -1e-6:
        N = tuple(-q for q in N)
    mailles, divisions = FINESSES.get(r["finesse"], FINESSES["moyenne"])
    p = _couper_les_ponts(patron(contour, mailles))
    s = sac(p, contour, r)
    g = _bruit(r["graine"])
    plan = [tuple(O[k] + U[k] * x + V[k] * y for k in range(3)) for x, y in s["plat"]]
    haut = set(i for f in s["dessus"] for i in f)
    sens = 1.0 if sum((U[(k + 1) % 3] * V[(k + 2) % 3] - U[(k + 2) % 3] * V[(k + 1) % 3]) * N[k] for k in range(3)) > 0 else -1.0
    e0 = 0.1 * math.sqrt(contour.aire)
    P3 = []
    for i, q in enumerate(plan):
        d = 0.0005 * next(g)
        if i not in s["bord"]:
            l = min(1.0, _ecart(contour.C, *s["plat"][i]) / e0)
            d += (1.0 if i in haut else -1.0) * sens * (0.003 + 0.3 * e0 * math.sqrt(l * (2.0 - l)))
        P3.append(tuple(q[k] + N[k] * d for k in range(3)))
    t = _tissu(P3, s, contour, r)
    # 1. gonfler dans le vide, sans poids
    plein, f = volume_plein(contour), r["fermete"] / 100.0
    t.gravite = (0.0, 0.0, 0.0)
    t.pression, t.fermete = 40.0 + 80.0 * f, 0.6 + 1.4 * f
    vise = plein * (0.25 + 0.75 * r["gonflage"] / 100.0)

    def suite(pas, de, a, message):
        for e in t.calculer(pas, tranche):
            yield de + (a - de) * e["part"], message
    t.volume_vise = vise
    for q in suite(130, 0.0, 0.2, u"gonflage"):
        yield q
    t.volume_vise = min(vise, t.volume * 1.02)       # la fibre a pu arrêter le gonflage avant
    res["epaisseur"], res["v0"] = _epaisseur(t, s), t.volume
    tenue = _armature(t, s, r)
    # 2. poser
    chute = 0.0
    if obstacle is not None:
        if abs(N[2]) < 0.15:                 # plan vertical : le support peut être d'un côté comme de l'autre
            N = min([N, tuple(-q for q in N)], key=lambda n: _degager(t.points(), plan, n, obstacle))
        d = _degager(t.points(), plan, N, obstacle)
        t.deplacer(*[N[k] * d for k in range(3)])
        chute = _chute(t.points(), obstacle)
        if chute is None:
            chute, obstacle = 0.0, None
            res["avis"] = u"rien sous ce coussin : il reste où il est dessiné"
        t.deplacer(0.0, 0.0, -chute)
    if obstacle is not None:
        t.contact, t.gravite = obstacle, (0.0, 0.0, -PESANTEUR)
        for q in suite(420, 0.21, 0.5, u"pose"):
            yield q
    # 3. plus fin
    vise = t.volume_vise
    p0, f0, g0 = t.pression, t.fermete, t.gravite
    for k in range(divisions):
        s, P3 = _subdiviser(s, t.points(), contour, obstacle)
        if k == 0:
            P3 = _amorcer(P3, s, contour, r)
        t = _tissu(P3, s, contour, r)
        _armature(t, s, r, tenue, 0.4)
        t.pression, t.fermete, t.gravite, t.volume_vise, t.contact = p0, f0, g0, vise, obstacle
        # pas court : poids et pression tirent quinze fois moins par pas, le tissu ne s'étire plus. Un tissu qui s'étire ne plisse pas.
        t.pas, t.seuil, t.amorti, t.cadence = PAS_FIN, 0.02, 0.12, 8
        for q in suite(PAS_PLIS[k] if r["finesse"] != "apercu" else 90, 0.5 + 0.25 * k, 1.0 if k == divisions - 1 else 0.75, u"plis"):
            yield q
    P = adoucir(t.points(), s["dessus"] + s["dessous"], s["bord"])
    if obstacle is not None:
        P = sortir(P, s["dessus"] + s["dessous"], obstacle)
    res.update(points=P, dessus=s["dessus"], dessous=s["dessous"], plat=s["plat"], couture=couture(s), volume=tissu.volume(P, s["dessus"] + s["dessous"]),
               repos=t.au_repos, vitesse=t.vitesse, chute=chute, sens=sens, contour=contour, axe=s["axe"])
    if sens < 0:
        res["dessus"], res["dessous"] = res["dessous"], res["dessus"]       # le dessus est celui qui regarde vers le haut
    yield 1.0, u"fini"


def _amorcer(P, s, contour, r):
    """Fronces de couture : la couture est plus courte que le tissu, il doit onduler. On lui donne l'onde de départ (sinon il se tasse
    dans son plan sans plisser) ; le calcul décide de ce qui en reste."""
    k = r["plis_couture"] / 100.0
    if k <= 0.0:
        return P
    F = s["dessus"] + s["dessous"]
    N = [[0.0] * 3 for _p in P]
    for f in F:
        n = tissu._produit(P, f)
        for i in f:
            for c in range(3):
                N[i][c] += n[c]
    g = _bruit(r["graine"] + 17)
    ondes = [(2.0 * math.pi * max(3, int(contour.tour / l * (1.0 + 0.15 * next(g)))) / contour.tour, math.pi * next(g), a)
             for l, a in ((0.050, 0.55), (0.068, 0.6), (0.105, 0.5))]
    fort = [(2.0 * math.pi * m / contour.tour, math.pi * next(g)) for m in (3, 5, 7)]       # par endroits plus, par endroits moins
    portee, dessus, Q = 0.30 * _largeur(contour), set(i for f in s["dessus"] for i in f), []
    for i, p in enumerate(P):
        d, u = _pied(contour, *s["plat"][i])
        if i in s["bord"] or d > portee:
            Q.append(p)
            continue
        t = d / portee
        a = 0.0075 * k * min(1.0, d / 0.02) * (1.0 - t) ** 1.5 * (1.0 + 0.45 * sum(math.sin(w * u + q) for w, q in fort) / 1.5)
        a *= sum(b * math.sin(w * u + q + (0.0 if i in dessus else 0.9)) for w, q, b in ondes)
        n = _unite(N[i])
        Q.append(tuple(p[c] + n[c] * a for c in range(3)))
    return Q


def _pied(contour, x, y):
    """(distance au bord, longueur sur le contour du point le plus proche)"""
    C, mieux = contour.C, (1e9, 0.0)
    for i in range(len(C)):
        (x0, y0), (x1, y1) = C[i], C[(i + 1) % len(C)]
        ux, uy = x1 - x0, y1 - y0
        q = ux * ux + uy * uy
        t = max(0.0, min(1.0, ((x - x0) * ux + (y - y0) * uy) / q)) if q else 0.0
        d = (x0 + t * ux - x) ** 2 + (y0 + t * uy - y) ** 2
        if d < mieux[0]:
            mieux = (d, contour.cumul[i] + t * math.sqrt(q))
    return math.sqrt(mieux[0]), mieux[1]


def _epaisseur(t, s):
    """La plus grande distance entre un point du dessus et le même point du dessous (un coin relevé ne compte pas)."""
    bas = dict((s["plat"][i], i) for f in s["dessous"] for i in f)
    return max(t.distance(i, bas[s["plat"][i]]) for f in s["dessus"] for i in f)


def couture(s):
    """Points du bord, dans l'ordre du contour."""
    return sorted(s["bord"], key=lambda i: s["bord"][i])


def adoucir(P, F, fixes, tours=2):
    """Fonds de plis arrondis : à cette finesse, un pli tient sur une maille et se rend comme une cassure. Chaque tour rapproche les points
    de leurs voisins puis les écarte d'autant (le volume reste). La couture ne bouge pas : les coins restent pointus."""
    voisins = [set() for _p in P]
    for f in F:
        for i in f:
            voisins[i].update(f)
    voisins = [sorted(v - set([i])) for i, v in enumerate(voisins)]
    for w in (0.45, -0.47) * tours:
        P = [p if i in fixes or not voisins[i] else tuple(p[k] + w * (sum(P[j][k] for j in voisins[i]) / len(voisins[i]) - p[k]) for k in range(3))
             for i, p in enumerate(P)]
    return P


def quadrilateres(P, plat, F, angle=27.0):
    """Triangles réunis d'après le patron à plat, où ce sont des carrés (sur la forme gonflée, le choix serait pris au hasard des plis).
    Une paire pliée de plus de angle degrés reste en deux triangles : Rhino la couperait par l'autre diagonale, d'où des facettes."""
    out = []
    for f in gdl_quads.reunir_faces([(x, y, 0.0) for x, y in plat], F):
        if len(f) == 4:
            u, v = gdl_quads._normale(P[f[0]], P[f[1]], P[f[2]]), gdl_quads._normale(P[f[0]], P[f[2]], P[f[3]])
            if u is None or v is None or sum(a * b for a, b in zip(u, v)) < math.cos(math.radians(angle)):
                out += [(f[0], f[1], f[2]), (f[0], f[2], f[3])]
                continue
        out.append(f)
    return out


def sortir(P, F, obstacle, marge=0.001):
    """Dernier contrôle : milieux d'arêtes et centres de faces hors du support (le calcul ne garantit que les points, à un rien près)."""
    P = [list(p) for p in P]
    A = tissu.aretes(F)[0]
    for _tour in range(4):
        bouge = False
        for lot in [(i,) for i in range(len(P))], A, F:
            for f in lot:
                m = [sum(P[i][k] for i in f) / len(f) for k in range(3)]
                r = obstacle(f[0], *m)
                for q in r or []:
                    d = marge - sum((m[k] - q[k]) * q[3 + k] for k in range(3))
                    if d > 1e-5:
                        bouge = True
                        for i in f:
                            for k in range(3):
                                P[i][k] += q[3 + k] * d
        if not bouge:
            break
    return [tuple(p) for p in P]


def passepoil(P, bord, rayon=0.004, cotes=6):
    """Cordon le long de la couture : (points, quadrilatères), fermé."""
    n, S, F = len(bord), [], []
    X = [P[i] for i in bord]
    A = [tuple((X[i - 1][k] + 2.0 * X[i][k] + X[(i + 1) % n][k]) / 4.0 for k in range(3)) for i in range(n)]
    b = (0.0, 0.0, 1.0)
    for i in range(n):
        d = _unite([A[(i + 1) % n][k] - A[i - 1][k] for k in range(3)])
        q = sum(b[k] * d[k] for k in range(3))
        b = _unite([b[k] - q * d[k] for k in range(3)])
        c = (d[1] * b[2] - d[2] * b[1], d[2] * b[0] - d[0] * b[2], d[0] * b[1] - d[1] * b[0])
        for j in range(cotes):
            w = 2.0 * math.pi * j / cotes
            S.append(tuple(X[i][k] + rayon * (math.cos(w) * b[k] + math.sin(w) * c[k]) for k in range(3)))
    # le repère tourne un peu en faisant le tour : on recolle au plus près
    e = min(range(cotes), key=lambda j: sum((S[(n - 1) * cotes][k] - S[j][k]) ** 2 for k in range(3)))
    for i in range(n):
        for j in range(cotes):
            a, c = i * cotes + j, i * cotes + (j + 1) % cotes
            k = ((i + 1) % n) * cotes
            m = e if i == n - 1 else 0
            F.append((a, k + (j + m) % cotes, k + (j + 1 + m) % cotes, c))
    return S, F


def boutons_en_relief(res, r, rayon=0.012, haut=0.005, cotes=12):
    """(points, faces) des boutons, une calotte de chaque côté ; None s'il n'y en a pas."""
    S, F = [], []
    P, plat = res["points"], res["plat"]
    for c in centres(res["contour"], r):
        for face in (res["dessus"], res["dessous"]):
            i = min(sorted(set(q for f in face for q in f)), key=lambda q: (round(_long(plat[q], c), 7), q))
            n = [0.0, 0.0, 0.0]
            for f in face:
                if min(_long(plat[q], c) for q in f) < 0.02:
                    m = tissu._produit(P, f)
                    n = [n[k] + m[k] for k in range(3)]
            n = _unite(n)
            u = _unite([n[1], -n[0], 0.0]) if abs(n[2]) < 0.9 else _unite([n[2], 0.0, -n[0]])
            v = tuple(n[(k + 1) % 3] * u[(k + 2) % 3] - n[(k + 2) % 3] * u[(k + 1) % 3] for k in range(3))
            # posé sur le tissu qui l'entoure : au fond du creux, on ne le verrait pas
            m = max([0.0] + [sum((P[q][k] - P[i][k]) * n[k] for k in range(3)) for f in face for q in f if tissu._dist(P[q], P[i]) < 1.1 * rayon])
            o = [P[i][k] + (m + 0.0005) * n[k] for k in range(3)]
            d = len(S)
            for a, h in ((1.0, 0.0), (0.92, 0.55), (0.55, 0.92)):
                for j in range(cotes):
                    w = 2.0 * math.pi * j / cotes
                    S.append(tuple(o[k] + rayon * a * (math.cos(w) * u[k] + math.sin(w) * v[k]) + haut * h * n[k] for k in range(3)))
            S.append(tuple(o[k] + haut * n[k] for k in range(3)))
            for j in range(cotes):
                e = (j + 1) % cotes
                F += [(d + q * cotes + j, d + q * cotes + e, d + (q + 1) * cotes + e, d + (q + 1) * cotes + j) for q in (0, 1)]
                if j % 2 == 0:             # sommet en quadrilatères : un sur deux points du cercle
                    F.append((d + 2 * cotes + j, d + 2 * cotes + e, d + 2 * cotes + (j + 2) % cotes, d + 3 * cotes))
    return (S, F) if S else None


def _unite(v):
    q = math.sqrt(sum(c * c for c in v))
    return tuple(c / q for c in v) if q > 1e-12 else (0.0, 0.0, 1.0)
