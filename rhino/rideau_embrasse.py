# -*- coding: utf-8 -*-
"""L'embrasse d'un rideau : la corde qui part d'un rectangle dessiné autour d'un vantail et se resserre jusqu'à sa boucle, tenue au mur par
un point fixe ; et la tête du vantail, fixe sur son rail ou qui coulisse. Python pur ; le tissu lui-même est simulé par rideau_chute.py.

La corde est un contour convexe, décrit par sa distance dans COTES directions. Entre le rectangle et la boucle serrée, ces distances passent
de l'un à l'autre en ligne droite : le contour reste convexe et sa longueur diminue régulièrement. Le tissu ne peut pas en sortir."""
from __future__ import division, print_function, absolute_import
import math

PI = math.pi
COTES = 24
DIRS = [(math.cos(2 * PI * k / COTES), math.sin(2 * PI * k / COTES)) for k in range(COTES)]
EPAIS = {"voilage": 0.003, "lin": 0.006, "coton": 0.005, "velours": 0.010, "occultant": 0.008}     # un tissu froncé, air compris
CORDON = 0.005               # rayon de la corde
PATERE = 0.025               # la corde passe à cette distance du mur
# tangente de l'angle à partir duquel la tête cède et coulisse ; ordres de grandeur, réglés à l'œil
GLISSE = {"rail": 0.08, "anneaux": 0.22, "oeillets": 0.32, "passe": 0.70}


def glisse(v):
    """Des glisseurs de rail filent, des anneaux frottent, des œillets davantage ; un fourreau froncé reste presque en place."""
    return GLISSE[v["tete"] if v["tete"] in GLISSE else "rail" if v["tringle"] in ("rail", "encastre") else "anneaux"]


BANDE = 0.028                # demi-hauteur sur laquelle la corde tient le tissu


def enveloppe(P):
    """Contour convexe de points du plan, dans le sens direct."""
    P = sorted(set((round(x, 6), round(y, 6)) for x, y in P))
    if len(P) < 3:
        return P

    def moitie(Q):
        out = []
        for p in Q:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return moitie(P) + moitie(P[::-1])


def tour(P):
    return sum(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(P, P[1:] + P[:1]))


def serrage(tissu, largeur, doublure, voulu=0.0):
    """Tour du vantail dans la corde : celui demandé, sinon un tissu bien tenu sans être écrasé."""
    if voulu > 0.0:
        return voulu
    return 1.25 * 2.0 * math.sqrt(PI * largeur * EPAIS[tissu] * (1.5 if doublure else 1.0))


class Corde(object):
    """depart : le rectangle, [(x, y)] ; z : sa hauteur ; ancre : le point fixe, en plan ; centre, rayon : la boucle serrée."""

    def __init__(self, depart, z, ancre, centre, rayon):
        self.z, self.ancre, self.centre, self.rayon = z, ancre, centre, rayon
        self.ouvert = [max(x * a + y * b for x, y in depart) for a, b in DIRS]
        self.serrer(rayon)

    def serrer(self, rayon):
        """Boucle d'arrivée : un rond de ce rayon, relié au point fixe."""
        c, p = self.centre, self.ancre
        self.ferme = [max(c[0] * a + c[1] * b + rayon, p[0] * a + p[1] * b) for a, b in DIRS]

    def etendre(self, P):
        """Un rectangle dessiné trop juste s'ouvre assez pour contenir ces points du tissu."""
        self.ouvert = [max(h, max(x * a + y * b for x, y in P) + 0.01) for h, (a, b) in zip(self.ouvert, DIRS)]

    def course(self):
        return max(a - b for a, b in zip(self.ouvert, self.ferme))

    def fixer(self, part, depuis=None):
        """La corde à cette part de sa course (0 ouverte, 1 serrée)."""
        self.h = [a + (b - a) * part for a, b in zip(depuis or self.ouvert, self.ferme)]

    def plans(self, x, y, z):
        """Plans qui gardent un point dans la corde, s'il est à sa hauteur."""
        if abs(z - self.z) > BANDE:
            return []
        out = []
        for h, (a, b) in zip(self.h, DIRS):
            e = x * a + y * b - h
            if e > -0.02:
                out.append((x - e * a, y - e * b, z, -a, -b, 0.0))
        return out

    def natif(self, moteur):
        """plans(), dit au plugin (plugin/Tissu.cs)."""
        import natif
        c = natif.moteur("CordeTissu", 0)
        c.Regler(self.z, BANDE, natif.reels(self.h), natif.reels([q for d in DIRS for q in d]))
        moteur.Obstacle(c)


def tete(s0, large, mini, s, rayon, chute, rail, glisse_=GLISSE["anneaux"]):
    """(début, largeur) de la tête d'un vantail retenu en s, à « chute » sous le rail. Fixe : inchangée. Coulisse : les anneaux glissent vers
    l'embrasse tant que le tissu les tire de biais plus que leur frottement ; ils s'arrêtent, au pire, serrés les uns contre les autres."""
    if rail == "fixe":
        return s0, large
    t = glisse_ * max(0.0, chute)
    a, b = max(s0, s - rayon - t), min(s0 + large, s + rayon + t)
    l = min(large, max(mini, b - a))
    if l > b - a:
        a = min(max((a + b) / 2.0 - l / 2.0, s0), s0 + large - l)
    return a, l


def coupe(V, F, z):
    """Points où des faces traversent la hauteur z, en plan."""
    out = []
    for f in F:
        for a, b in zip(f, f[1:] + f[:1]):
            p, q = V[a], V[b]
            if a < b and (p[2] - z) * (q[2] - z) < 0.0:
                t = (z - p[2]) / (q[2] - p[2])
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def dessiner(m, coupe_, ancre, z, n=8):
    """La corde autour du tissu, jusqu'au point fixe. Rend le tour du vantail et la longueur de la boucle."""
    E, B = enveloppe(coupe_), enveloppe(list(coupe_) + [ancre])
    c = (sum(p[0] for p in B) / len(B), sum(p[1] for p in B) / len(B))
    # élargie du rayon de la corde : somme du contour et d'un petit rond
    B = enveloppe([(x + CORDON * 1.05 * a, y + CORDON * 1.05 * b) for x, y in B for a, b in DIRS[::2]])
    P = []
    for a, b in zip(B, B[1:] + B[:1]):                    # points serrés dans les tournants, espacés sur les brins droits
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if not P or math.hypot(a[0] - P[-1][0], a[1] - P[-1][1]) > 0.003:
            P.append(a)
        k = int(d / 0.05)
        P += [(a[0] + (b[0] - a[0]) * i / (k + 1.0), a[1] + (b[1] - a[1]) * i / (k + 1.0)) for i in range(1, k + 1)]
    lignes, N = [], len(P)
    for i in range(N):
        a, b = P[i - 1], P[(i + 1) % N]
        tx, ty = b[0] - a[0], b[1] - a[1]
        q = math.hypot(tx, ty) or 1.0
        nx, ny = ty / q, -tx / q
        lignes.append([(P[i][0] + CORDON * math.cos(w) * nx, P[i][1] + CORDON * math.cos(w) * ny, z + CORDON * math.sin(w)) for w in [2 * PI * j / n for j in range(n)]])
    m.grille(lignes + lignes[:1], ferme=True, envers=True)
    return tour(E), tour(B)


def patere(m, p, n, z, k=12):
    """Rosace et bouton au point fixe. p : point au mur, en plan ; n : direction de la pièce."""
    t, lignes = (-n[1], n[0]), []
    for d, r in ((0.0, 0.020), (0.004, 0.020), (0.006, 0.006), (0.034, 0.006), (0.036, 0.013), (0.044, 0.014), (0.050, 0.009), (0.051, 0.0008)):
        lignes.append([(p[0] + n[0] * d + t[0] * r * math.cos(w), p[1] + n[1] * d + t[1] * r * math.cos(w), z + r * math.sin(w)) for w in [2 * PI * j / k for j in range(k)]])
    m.grille(lignes, ferme=True)
