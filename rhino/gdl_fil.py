# -*- coding: utf-8 -*-
"""Le fil du bois : coordonnées d'image, en mètres, d'un morceau dessiné en code. Sans Rhino, commun à tous les outils.

    S2, F2, UV = poser(S, F)                     le fil suit la plus grande dimension du morceau
    S2, F2, UV = poser(S, F, DEBOUT)             le fil est vertical ; COUCHE : horizontal
    S2, F2, UV = poser(S, F, COUCHE, decal=s)    s : place du morceau le long du mur ; deux façades voisines se continuent
    S2, F2, UV = poser(S, F, COUCHE, cadre=c)    façade à cadre : montants debout, traverses couchées, panneau selon le sens

À appeler morceau par morceau, avant de les réunir : une fois réunis, on ne sait plus lequel est le plus long. S : sommets,
Z vers le haut, dans le repère du meuble. Les sommets sont doublés aux arêtes vives et là où l'image change de plan ; une
face cintrée est déroulée. UV : (en travers du fil, le long du fil). Les images de bois ont le fil vertical."""
from __future__ import division, print_function, absolute_import
import math

DEBOUT, COUCHE = "debout", "couche"
VIF = math.cos(0.4)         # au-delà de cet angle, une arête est vive
SUITE = 0.6                 # cosinus : jusque-là, l'image se déroule d'une face à la suivante


def _normale(P):
    n = [0.0, 0.0, 0.0]
    for i, a in enumerate(P):
        b = P[(i + 1) % len(P)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    l = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
    return n[0] / l, n[1] / l, n[2] / l


def poser(S, F, sens=None, decal=0.0, travers=0.0, cadre=0.0):
    N = [_normale([S[i] for i in f]) for f in F]
    cote = [abs(n[2]) < 0.7 for n in N]                  # faces verticales, ou presque
    T = []
    for n in N:
        l = math.hypot(n[0], n[1]) or 1.0
        T.append((-n[1] / l, n[0] / l))
    aretes = {}
    for k, f in enumerate(F):
        for i, a in enumerate(f):
            b = f[(i + 1) % len(f)]
            aretes.setdefault((min(a, b), max(a, b)), []).append((k, a))
    voisins = [[] for _f in F]
    for faces in aretes.values():
        if len(faces) == 2:
            (k, a), (l, _b) = faces
            if k != l and cote[k] == cote[l]:
                c = sum(x * y for x, y in zip(N[k], N[l]))
                voisins[k].append((l, a, c))
                voisins[l].append((k, a, c))
    # abscisse le long de la face, déroulée de proche en proche ; on part des faces les mieux alignées sur les axes
    h = lambda k, i: S[i][0] * T[k][0] + S[i][1] * T[k][1]
    glisse, lisse = [None] * len(F), [None] * len(F)
    for k0 in sorted(range(len(F)), key=lambda k: -round(max(abs(q) for q in N[k]), 6)):
        for table, seuil in ((glisse, SUITE), (lisse, VIF)):
            if table[k0] is not None:
                continue
            table[k0] = 0.0 if table is glisse else k0
            pile = [k0]
            while pile:
                k = pile.pop()
                for l, a, c in voisins[k]:
                    if table[l] is None and c > seuil:
                        table[l] = table[k] + h(k, a) - h(l, a) if table is glisse else k0
                        pile.append(l)
    mini = [min(p[i] for p in S) for i in range(3)]
    maxi = [max(p[i] for p in S) for i in range(3)]
    e = [b - a for a, b in zip(mini, maxi)]
    large = 0 if e[0] >= e[1] else 1
    if sens is None:
        sens = DEBOUT if e[2] >= e[large] else COUCHE
    encadre = cadre > 0.0 and min(e[large], e[2]) > 2 * cadre + 0.029
    S2, F2, UV, deja = [], [], [], {}
    for k, f in enumerate(F):
        s = sens
        if encadre:
            m = [sum(S[i][q] for i in f) / float(len(f)) for q in range(3)]
            if min(m[large] - mini[large], maxi[large] - m[large]) < cadre:
                s = DEBOUT
            elif min(m[2] - mini[2], maxi[2] - m[2]) < cadre:
                s = COUCHE
        face = []
        for i in f:
            cle = (i, lisse[k], s)
            if cle not in deja:
                p = S[i]
                if cote[k]:
                    a = h(k, i) + glisse[k] + decal
                    uv = (a, p[2]) if s == DEBOUT else (p[2], a)
                else:
                    a, b = p[large] + (decal if large == 0 else 0.0), p[1 - large] + (decal if large == 1 else 0.0)
                    uv = (a, b) if s == DEBOUT else (b, a)
                deja[cle] = len(S2)
                S2.append(tuple(p))
                UV.append((uv[0] + travers, uv[1]))
            face.append(deja[cle])
        F2.append(tuple(face))
    return S2, F2, UV
