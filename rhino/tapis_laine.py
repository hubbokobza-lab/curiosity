# -*- coding: utf-8 -*-
"""Tapis : du dessin à l'image nouée, en Python pur (aucun import de Rhino, aucune bibliothèque ajoutée).

Un dessin est une grille de nœuds : nx par ny numéros de laine, première ligne en haut, et la liste des laines (r, v, b).
Il vient d'un motif (tapis_motifs.py) ou d'une image de l'utilisateur, ramenée à la grille (nouer). texture() en fait un
PNG où chaque nœud a son relief et sa nuance, et relief() l'image en gris du même relief, pour le rendu.
Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import math
import random
import struct
import zlib

COTE_MAX = 3000            # pixels au plus grand côté d'une image de tapis
NOEUDS_MAX = 420000        # nœuds au plus : au-delà, la grille est élargie
NOEUDS_MOTIF = 1600000     # pour un motif réglable : ses contours restent nets sur un grand tapis
NOUAGES = [("gros", u"Gros (60 nœuds au mètre)", 60), ("moyen", u"Moyen (120 nœuds au mètre)", 120),
           ("fin", u"Fin (200 nœuds au mètre)", 200), ("tres_fin", u"Très fin (280 nœuds au mètre)", 280)]


class Dessin(object):
    def __init__(self, nx, ny, cases, laines):
        self.nx, self.ny, self.cases, self.laines = nx, ny, cases, [tuple(int(v) for v in c) for c in laines]


def grille(largeur, longueur, par_metre, maxi=NOEUDS_MAX):
    """(nx, ny) nœuds pour ces dimensions, dans la limite de maxi."""
    d = min(float(par_metre), math.sqrt(maxi / max(1e-6, largeur * longueur)))
    return max(4, int(round(largeur * d))), max(4, int(round(longueur * d)))


# ----------------------------------------------------------------------------
# PNG
# ----------------------------------------------------------------------------
def png(chemin, largeur, hauteur, lignes, gris=False):
    """Écrit un PNG 8 bits ; lignes : suite de lignes d'octets, de haut en bas."""
    z = zlib.compressobj(4)
    corps = []
    for l in lignes:
        corps.append(z.compress(b"\x00" + l))
    corps.append(z.flush())

    def bloc(nom, d):
        return struct.pack(">I", len(d)) + nom + d + struct.pack(">I", zlib.crc32(nom + d) & 0xffffffff)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 0 if gris else 2, 0, 0, 0)) +
                bloc(b"IDAT", b"".join(corps)) + bloc(b"IEND", b""))
    return chemin


# ----------------------------------------------------------------------------
# Une image quelconque -> des nœuds
# ----------------------------------------------------------------------------
def fenetre(taille, rapport, cadrage="remplir", zoom=1.0, dx=0.0, dy=0.0):
    """Partie de l'image montrée, (u0, v0, u1, v1) de 0 à 1, v vers le bas. rapport : largeur / longueur du tapis.
    remplir : sans déformer, l'excédent est rogné ; etirer : l'image entière. dx, dy de -1 à 1 : décentrement."""
    if cadrage == "etirer" or not taille:
        w = h = 1.0
    else:
        r = taille[0] / float(taille[1])
        w, h = (rapport / r, 1.0) if r > rapport else (1.0, r / rapport)
    zoom = max(1.0, float(zoom or 1.0))
    w, h = w / zoom, h / zoom
    cx, cy = 0.5 + 0.5 * (1.0 - w) * max(-1.0, min(1.0, dx)), 0.5 + 0.5 * (1.0 - h) * max(-1.0, min(1.0, dy))
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


def reperes(nx, ny, largeur, longueur, taille, r):
    """Pour chaque nœud, où lire l'image : (colonnes, lignes, tournee) en parts de l'image. Les réglages r sont ceux de la
    fenêtre : cadrage (remplir, etirer, repeter), rotation (0, 90, 180, 270), zoom, decal_x, decal_y, repetition, miroir."""
    rot = int(float(r.get("rotation") or 0)) % 360
    tournee = rot in (90, 270)
    tw, th = (taille[1], taille[0]) if tournee else taille
    cad = r.get("cadrage") or "remplir"
    if cad == "repeter":
        pas = max(0.05, float(r.get("repetition") or 0.5))         # largeur d'une image répétée, en mètres
        pv = pas * th / float(tw)
        X = [((i + 0.5) / nx * largeur - largeur / 2.0) / pas + 0.5 for i in range(nx)]
        Y = [((j + 0.5) / ny * longueur - longueur / 2.0) / pv + 0.5 for j in range(ny)]
        if r.get("miroir"):
            pli = lambda t: (t % 2.0) if (t % 2.0) < 1.0 else 2.0 - (t % 2.0)
        else:
            pli = lambda t: t % 1.0
        X, Y = [pli(t) for t in X], [pli(t) for t in Y]
    else:
        u0, v0, u1, v1 = fenetre((tw, th), largeur / longueur, cad, r.get("zoom"), float(r.get("decal_x") or 0), float(r.get("decal_y") or 0))
        X = [u0 + (u1 - u0) * (i + 0.5) / nx for i in range(nx)]
        Y = [v0 + (v1 - v0) * (j + 0.5) / ny for j in range(ny)]
    if rot in (180, 270):
        X = [1.0 - t for t in X]
    if rot in (90, 180):
        Y = [1.0 - t for t in Y]
    return X, Y, tournee


def lire(octets, taille, pas_ligne, ordre, rep):
    """Couleur de chaque nœud dans une image en mémoire : liste de (r, v, b). octets : 3 ou 4 par pixel ; ordre : rang du
    rouge, du vert, du bleu et taille d'un pixel, ex. (2, 1, 0, 4). Quatre lectures par nœud, pour ne pas sauter un trait."""
    X, Y, tournee = rep
    w, h = taille
    R, V, B, n = ordre
    d = 0.25
    # une image tournée : la largeur du tapis suit la hauteur de l'image
    A, C = (h, w) if tournee else (w, h)

    def voisins(L, m):
        out = []
        for i, t in enumerate(L):
            p = abs(L[i + 1] - t) if i + 1 < len(L) else abs(t - L[i - 1]) if i else 1.0 / m
            p = min(p, 0.2)
            out.append((max(0, min(m - 1, int((t - d * p) * m))), max(0, min(m - 1, int((t + d * p) * m)))))
        return out
    XX, YY = voisins(X, A), voisins(Y, C)
    out = []
    if tournee:
        XX = [(a * pas_ligne, b * pas_ligne) for a, b in XX]
        for c, e in YY:
            c, e = c * n, e * n
            for a, b in XX:
                i, j, k, l = a + c, b + c, a + e, b + e
                out.append(((octets[i + R] + octets[j + R] + octets[k + R] + octets[l + R]) >> 2, (octets[i + V] + octets[j + V] + octets[k + V] + octets[l + V]) >> 2,
                            (octets[i + B] + octets[j + B] + octets[k + B] + octets[l + B]) >> 2))
        return out
    XX = [(a * n, b * n) for a, b in XX]
    for c, e in YY:
        c, e = c * pas_ligne, e * pas_ligne
        for a, b in XX:
            i, j, k, l = a + c, b + c, a + e, b + e
            out.append(((octets[i + R] + octets[j + R] + octets[k + R] + octets[l + R]) >> 2, (octets[i + V] + octets[j + V] + octets[k + V] + octets[l + V]) >> 2,
                        (octets[i + B] + octets[j + B] + octets[k + B] + octets[l + B]) >> 2))
    return out


def laines(pixels, n):
    """Les n laines qui rendent le mieux ces couleurs : la boîte la plus étendue est coupée en deux, puis on ajuste."""
    H = {}
    for r, v, b in pixels:
        k = (r >> 3 << 10) | (v >> 3 << 5) | (b >> 3)
        q = H.get(k)
        if q is None:
            H[k] = [1, r, v, b]
        else:
            q[0] += 1
            q[1] += r
            q[2] += v
            q[3] += b
    C = [(q[1] / float(q[0]), q[2] / float(q[0]), q[3] / float(q[0]), q[0]) for q in H.values()]
    n = max(2, int(n))
    if len(C) <= n:
        return [tuple(int(round(v)) for v in c[:3]) for c in C]
    poids = (0.55, 0.75, 0.4)             # l'œil voit mieux le vert

    def etendue(b):
        t = float(sum(c[3] for c in b))
        best = (0.0, 0)
        for a in range(3):
            m = sum(c[a] * c[3] for c in b) / t
            best = max(best, (sum(c[3] * (c[a] - m) ** 2 for c in b) * poids[a] ** 2, a))
        return best
    boites = [(etendue(C), C)]
    while len(boites) < n:
        boites.sort(key=lambda q: q[0][0])
        (e, a), b = boites.pop()
        if len(b) < 2 or e <= 0:
            boites.append(((0.0, 0), b))
            break
        t = float(sum(c[3] for c in b))
        m = sum(c[a] * c[3] for c in b) / t
        g, d = [c for c in b if c[a] <= m], [c for c in b if c[a] > m]
        if not g or not d:
            boites.append(((0.0, 0), b))
            break
        boites += [(etendue(g), g), (etendue(d), d)]
    moy = lambda b: tuple(sum(c[a] * c[3] for c in b) / float(sum(c[3] for c in b)) for a in range(3))
    L = [moy(b) for _e, b in boites]
    for _t in range(5):
        S = [[] for _l in L]
        for c in C:
            S[_proche(L, c[0], c[1], c[2])].append(c)
        L = [moy(b) if b else l for b, l in zip(S, L)]
    return [tuple(int(round(v)) for v in c) for c in L]


def _proche(L, r, v, b):
    best, k = 1e30, 0
    for i, (x, y, z) in enumerate(L):
        d = 0.30 * (r - x) * (r - x) + 0.56 * (v - y) * (v - y) + 0.16 * (b - z) * (b - z)
        if d < best:
            best, k = d, i
    return k


def nouer(pixels, nx, ny, n=12, melange=0.0):
    """Dessin à n laines. melange (0 à 1) : nœuds de deux laines mêlés pour rendre une teinte intermédiaire (l'erreur de
    chaque nœud passe à ses voisins) ; 0 : aplats francs."""
    L = laines(pixels, n)
    cache = {}

    def indice(r, v, b):
        k = (r >> 2 << 12) | (v >> 2 << 6) | (b >> 2)
        i = cache.get(k)
        if i is None:
            i = cache[k] = _proche(L, r, v, b)
        return i
    if melange <= 0.0:
        return Dessin(nx, ny, bytearray(indice(*p) for p in pixels), L)
    out = bytearray(nx * ny)
    m = float(melange)
    bas = [(0.0, 0.0, 0.0)] * (nx + 2)
    for j in range(ny):
        haut, bas = bas, [(0.0, 0.0, 0.0)] * (nx + 2)
        er = ev = eb = 0.0
        sens = range(nx) if j % 2 == 0 else range(nx - 1, -1, -1)
        p = 1 if j % 2 == 0 else -1
        for i in sens:
            q, h = pixels[j * nx + i], haut[i + 1]
            r, v, b = q[0] + er + h[0], q[1] + ev + h[1], q[2] + eb + h[2]
            r, v, b = 0.0 if r < 0 else 255.0 if r > 255 else r, 0.0 if v < 0 else 255.0 if v > 255 else v, 0.0 if b < 0 else 255.0 if b > 255 else b
            k = indice(int(r), int(v), int(b))
            out[j * nx + i] = k
            c = L[k]
            r, v, b = (r - c[0]) * m, (v - c[1]) * m, (b - c[2]) * m
            er, ev, eb = 0.44 * r, 0.44 * v, 0.44 * b
            h = bas[i + 1 - p]
            bas[i + 1 - p] = (h[0] + 0.19 * r, h[1] + 0.19 * v, h[2] + 0.19 * b)
            h = bas[i + 1]
            bas[i + 1] = (h[0] + 0.31 * r, h[1] + 0.31 * v, h[2] + 0.31 * b)
    return Dessin(nx, ny, out, L)


# ----------------------------------------------------------------------------
# Des nœuds -> une image
# ----------------------------------------------------------------------------
# relief d'un nœud selon le tissage : f(x, y) de 0 à 1 sur le nœud, colonne paire ou non
def _velours(x, y, p):
    return 1.0 - 0.10 * (abs(2 * x - 1) ** 3 + abs(2 * y - 1) ** 3)


def _plat(x, y, p):               # tissage plat : grains couchés, décalés d'une colonne à l'autre
    y = (y + 0.5 * p) % 1.0
    return 1.0 - 0.26 * abs(2 * y - 1) ** 2 - 0.16 * abs(2 * x - 1) ** 2


def _boucle(x, y, p):             # petit dôme cerné d'ombre
    y = (y + 0.5 * p) % 1.0
    d = (2 * x - 1) ** 2 + (2 * y - 1) ** 2
    return 1.0 - 0.46 * min(1.0, d) ** 1.3 + 0.05 * (0.5 - y)


def _meche(x, y, p):              # sous de vrais brins : clair au milieu du nœud, sombre aux coins, où ils ont le pied
    return 1.0 - PIED * min(1.0, 2.6 * max(abs(x - 0.5), abs(y - 0.5)) ** 1.5)


PIED = 0.22                       # assombrissement au pied d'une mèche
TISSAGES = {"meche": _meche, "velours": _velours, "plat": _plat, "boucle": _boucle}


def finesse(d, tissage="velours"):
    """Pixels par nœud, dans la limite de COTE_MAX."""
    voulu = 6 if tissage == "boucle" else 4
    return max(1, min(voulu, COTE_MAX // max(d.nx, d.ny)))


def texture(d, chemin, tissage="velours", graine=1, nuance=0.05, abrash=0.05, patine=0.0, lumiere=1.0):
    """PNG du tapis. nuance : écart de teinte d'un nœud à l'autre ; abrash : bandes un peu plus claires ou foncées, d'un bain
    de teinture à l'autre ; patine : couleurs passées ; lumiere : 0.5 pour l'ombre au pied des poils."""
    k, f = finesse(d, tissage), TISSAGES[tissage]
    rnd = random.Random(int(graine) * 97 + 11)
    NV = 8
    niv = [1.0 + nuance * (2.0 * (i + 0.5) / NV - 1.0) for i in range(NV)]
    # bains de teinture : la teinte glisse d'un bain au suivant, et les rangs s'y mêlent
    bains, ici = [], rnd.uniform(-6, 6)
    while len(bains) < d.ny:
        n, va = max(3, int(d.ny * rnd.uniform(0.03, 0.14))), rnd.uniform(-6, 6)
        pente = max(2, int(n * rnd.uniform(0.25, 0.9)))
        for q in range(n):
            t = min(1.0, q / float(pente))
            bains.append(max(-6, min(6, int(round(ici + (va - ici) * t + rnd.uniform(-1.0, 1.0))))))
        ici = va
    P = []
    for c in d.laines:
        g = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
        P.append([v + patine * (0.45 * (g - v) + 0.30 * (205 - v)) for v in c])
    tuiles = {}

    def rang(bain):
        """Quatre tables (une par ligne de pixels du nœud) et par parité de colonne : numéro de nœud nuancé -> octets."""
        T = tuiles.get(bain)
        if T is None:
            T = []
            for y in range(k):
                par = []
                for p in (0, 1):
                    tab = []
                    prof = [f((x + 0.5) / k, (y + 0.5) / k, p) if k > 1 else 1.0 for x in range(k)]
                    for c in P:
                        for v in niv:
                            q = v * (1.0 + abrash * bain / 6.0) * lumiere
                            tab.append(bytes(bytearray(max(0, min(255, int(z * q * m + 0.5))) for m in prof for z in c)))
                    par.append(tab)
                T.append(par)
            tuiles[bain] = T
        return T
    # le hasard est tiré une fois, dans une longue bande où chaque rang prend un morceau
    bande = [rnd.randrange(NV) for _i in range(d.nx * 2 + 4099)]

    def lignes():
        for j in range(d.ny):
            T = rang(bains[j])
            o = rnd.randrange(d.nx + 4000)
            N = [c * NV + a for c, a in zip(d.cases[j * d.nx:(j + 1) * d.nx], bande[o:o + d.nx])]
            for y in range(k):
                a, b = T[y]
                if tissage in ("velours", "meche") or k == 1:
                    yield b"".join([a[i] for i in N])
                else:
                    L = [None] * d.nx
                    L[0::2] = [a[i] for i in N[0::2]]
                    L[1::2] = [b[i] for i in N[1::2]]
                    yield b"".join(L)
    return png(chemin, d.nx * k, d.ny * k, lignes())


def relief(d, chemin, tissage="velours", graine=1):
    """Image en gris du relief des nœuds, même cadrage que la texture."""
    k, f = finesse(d, tissage), TISSAGES[tissage]
    rnd = random.Random(int(graine) * 193 + 1)
    NV = 6
    amp = {"velours": 60, "plat": 18, "boucle": 22}[tissage]
    base = {"velours": 1.0, "plat": 3.0, "boucle": 2.0}[tissage]
    T = []
    for y in range(k):
        par = []
        for p in (0, 1):
            creux = [235 * base * (1.0 - f((x + 0.5) / k, (y + 0.5) / k, p)) if k > 1 else 0.0 for x in range(k)]
            par.append([bytes(bytearray([max(0, min(255, int(235 - amp * n / float(NV) - q))) for q in creux])) for n in range(NV)])
        T.append(par)

    def lignes():
        for j in range(d.ny):
            N = [rnd.randrange(NV) for _i in range(d.nx)]
            for y in range(k):
                a, b = T[y]
                L = [None] * d.nx
                L[0::2] = [a[i] for i in N[0::2]]
                L[1::2] = [b[i] for i in N[1::2]]
                yield b"".join(L)
    return png(chemin, d.nx * k, d.ny * k, lignes(), True)
