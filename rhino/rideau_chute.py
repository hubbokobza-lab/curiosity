# -*- coding: utf-8 -*-
"""Le bas d'un rideau trop long, posé au sol par simulation (moteur : tissu.py ; note : docs/generateur-rideau.md). Python pur.

Seule la bande du bas est simulée : le tissu en trop et une cinquantaine de centimètres au-dessus, où les plis cèdent. Le haut reste
celui de rideau_tissu.py. La bande pend d'abord droit, puis le sol monte jusqu'à sa place : c'est le rideau qu'on descend, sans avoir à
déplacer ce qui le tient. Un calcul grossier donne la forme, un calcul fin (mailles deux fois plus petites) la termine.
Le tissu ne traverse ni le sol, ni lui-même, ni un mur supposé juste derrière ses plis. Même entrée, même résultat."""
from __future__ import division, print_function, absolute_import
import math
import tissu

FLEXION = {"voilage": 0.06, "lin": 0.14, "coton": 0.16, "velours": 0.30, "occultant": 0.35}
POIDS = {"voilage": 0.08, "lin": 0.25, "coton": 0.25, "velours": 0.45, "occultant": 0.40}
MONTEE = 0.55                # m/s, vitesse à laquelle le sol vient au tissu
EPAISSEUR = 0.003
BIAIS = 0.02                 # raideur du tissu en biais, avec une embrasse
CALME = 48                   # derniers pas, avec une embrasse
GLISSANT, FROTTE = 0.0, 0.25       # frottement avec une embrasse : le tissu doit remonter à travers la corde, puis tenir au sol
PENTE = 0.30                 # part du poids qui pousse vers la pièce pendant la descente : le tissu s'étale devant au lieu de s'entasser
# colonnes par pli et hauteur de maille du calcul grossier, calcul fin ou non
MAILLES = {"leger": (6, 0.045, False), "normal": (6, 0.042, True), "fin": (8, 0.032, True)}


class Arret(Exception):
    """Calcul arrêté par l'utilisateur."""


class Bande(object):
    """Le bas d'un vantail. place(c, l) : point du fil c à la longueur l du haut, tissu pendu droit ; a : longueur où la bande commence ;
    L : longueur de chaque fil ; U : place de chaque fil dans la largeur du tissu ; plis : nombre de plis."""

    def __init__(self, place, a, L, U, plis):
        self.place, self.a, self.L, self.U, self.plis = place, a, L, U, plis

    def fils(self, n):
        """n + 1 fils régulièrement espacés dans le tissu."""
        U, out, k = self.U, [], 0
        for i in range(n + 1):
            u = U[-1] * i / float(n)
            while k < len(U) - 1 and abs(U[k + 1] - u) <= abs(U[k] - u):
                k += 1
            if not out or k > out[-1]:
                out.append(k)
        return out


def _pente(t, P, i):
    """Pente de la courbe à la valeur i (parabole par trois points)."""
    n = len(P) - 1
    if n == 0:
        return (0.0, 0.0, 0.0)
    if i == 0 or i == n:
        j = 1 if i == 0 else n
        return tuple((P[j][k] - P[j - 1][k]) / (t[j] - t[j - 1]) for k in range(3))
    a, b = t[i] - t[i - 1], t[i + 1] - t[i]
    return tuple(((P[i][k] - P[i - 1][k]) / a * b + (P[i + 1][k] - P[i][k]) / b * a) / (a + b) for k in range(3))


def lisser(t, P, T):
    """Points de la courbe lisse qui passe par P aux valeurs t, lue aux valeurs croissantes T."""
    D, out, i = [_pente(t, P, j) for j in range(len(P))], [], 0
    for x in T:
        while i < len(t) - 2 and x > t[i + 1]:
            i += 1
        h = t[i + 1] - t[i]
        q = min(1.0, max(0.0, (x - t[i]) / h))
        a, b = (1 + 2 * q) * (1 - q) ** 2, q * (1 - q) ** 2 * h
        c, d = q * q * (3 - 2 * q), q * q * (q - 1) * h
        out.append(tuple(a * P[i][k] + b * D[i][k] + c * P[i + 1][k] + d * D[i + 1][k] for k in range(3)))
    return out


def _lire(grille, tc, tr, Tc, Tr):
    """Grille [rang][fil] relue à d'autres fils et à d'autres rangs."""
    G = [lisser(tc, r, Tc) for r in grille]
    cols = [lisser(tr, [r[c] for r in G], Tr) for c in range(len(Tc))]
    return [[cols[c][j] for c in range(len(Tc))] for j in range(len(Tr))]


def _proches(P, faces, e):
    """Paires de points plus proches que e, qui ne sont pas voisins dans le tissu."""
    A, Q = tissu.aretes(faces)
    pris = set(A) | set((min(p), max(p)) for p in Q)
    cases, out = {}, []
    for i, p in enumerate(P):
        k = tuple(int(math.floor(c / e)) for c in p)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for c in (-1, 0, 1):
                    for j in cases.get((k[0] + a, k[1] + b, k[2] + c), ()):
                        if (j, i) not in pris and tissu._dist(p, P[j]) < e:
                            out.append((j, i))
        cases.setdefault(k, []).append(i)
    return out


def _tisser(t, w, h, flexion):
    """Chaîne et trame tendues, biais souple : retenu de côté, un tissu se met de biais sans s'allonger."""
    p = lambda j, c: j * w + c
    t.lier([(p(j, c), p(j + 1, c)) for j in range(h - 1) for c in range(w)] + [(p(j, c), p(j, c + 1)) for j in range(h) for c in range(w - 1)], None, 1.0)
    t.lier([(p(j, c), p(j + 1, c + 1)) for j in range(h - 1) for c in range(w - 1)] + [(p(j, c + 1), p(j + 1, c)) for j in range(h - 1) for c in range(w - 1)], None, BIAIS)
    t.lier([(p(j, c), p(j + 2, c)) for j in range(h - 2) for c in range(w)] + [(p(j, c), p(j, c + 2)) for j in range(h) for c in range(w - 2)], None, flexion, -1)


def _contact(obstacle, monte, corde=None):
    """Ce que le tissu touche, le sol étant à monte[0] sous sa place. Quand l'obstacle se réduit à des plans, le plugin les lit lui-même."""
    if corde is None:
        def f(i, x, y, z):
            return obstacle(x, y, z, monte[0])
    else:
        def f(i, x, y, z):
            return obstacle(x, y, z, monte[0]) + corde.plans(x, y, z)
    if getattr(obstacle, "plans", None):
        def dire(moteur):
            for p in obstacle.plans(monte[0]):
                moteur.Plan(*p)
            if corde is not None:
                corde.natif(moteur)
        f.natif, f.mobile = dire, True
    return f


def _adoucir(X, etats, debuts, obstacle, tours=3, part=0.35):
    """Efface les pointes d'une maille ou deux, que le calcul laisse dans le tissu entassé ; le bord du haut ne bouge pas."""
    for _t in range(tours):
        Y = list(X)
        for o, (fils, rangs) in zip(debuts, etats):
            w, h = len(fils), len(rangs)
            for j in range(2, h):
                k = part * min(1.0, (j - 1) / 6.0)
                for c in range(w):
                    i = o + j * w + c
                    V = [X[i - w]] + ([X[i + w]] if j < h - 1 else [])
                    if 0 < c < w - 1:
                        V = V + [X[i - 1], X[i + 1]] if j < h - 1 else [X[i - 1], X[i + 1]]       # un bord ne se rétracte pas
                    elif j < h - 1:
                        pass
                    else:
                        continue
                    Y[i] = tuple(X[i][q] * (1.0 - k) + k * sum(p[q] for p in V) / len(V) for q in range(3))
        X = Y
    out = []
    for x, y, z in X:
        for p in obstacle(x, y, z, 0.0):
            d = EPAISSEUR - (x - p[0]) * p[3] - (y - p[1]) * p[4] - (z - p[2]) * p[5]
            if d > 0.0:
                x, y, z = x + d * p[3], y + d * p[4], z + d * p[5]
        out.append((x, y, z))
    return out


def _rangs(haut, maille, centre, bas):
    """Rangs d'un vantail simulé sur toute sa hauteur : serrés autour de la corde et au sol, espacés ailleurs. Parts de la hauteur."""
    x, out = 0.0, [0.0]
    while x < haut - 0.3 * maille:
        x += maille * (1.0 if abs(x - centre) < 0.22 or x > haut - bas else 1.7)
        out.append(x)
    return [q / out[-1] for q in out]


def tomber(bandes, obstacle, trop, nature, finesse="normal", avance=None, devant=(0.0, 0.0), corde=None):
    """obstacle(x, y, z, monte) : plans du sol et du mur, le sol étant « monte » plus bas que sa place. trop : plus grande longueur de tissu en
    trop. devant : direction de la pièce, en plan. avance(part) : appelée de temps en temps ; vraie, le calcul s'arrête (Arret).
    corde : embrasse (rideau_embrasse.Corde) d'un vantail seul, simulé de la tête au sol ; elle se resserre, puis le sol monte. Rend, par bande, une fonction lire(T) : T, parts de
    la hauteur de la bande (0 à 1) ; elle donne [rang][fil] pour tous les fils."""
    par_pli, maille, fin = MAILLES[finesse]
    haut = max(max(b.L) - b.a for b in bandes)
    if corde is None:
        maille = max(maille, haut / 34.0)
        n = max(5, int(math.ceil(haut / maille)))
        rangs = [i / float(n) for i in range(n + 1)]
    else:
        rangs = _rangs(haut, maille, corde.sous_tete, max(0.0, trop) + 0.3 if trop > 0.0 else 0.0)
    etats = [(b.fils(par_pli * b.plis), rangs) for b in bandes]
    trop = max(trop, -0.02)
    montee = int(math.ceil((trop + 0.02) / MONTEE * 240))
    grilles, ferme = None, 0
    if corde is not None:
        rayon = corde.rayon
    for tour in range(2 if fin else 1):
        if tour:
            neufs = [(b.fils(2 * par_pli * b.plis), sorted(rangs + [(p + q) / 2.0 for p, q in zip(rangs, rangs[1:])])) for b in bandes]
            grilles = [_lire(g, [b.U[c] for c in f], r, [b.U[c] for c in F], R) for b, g, (f, r), (F, R) in zip(bandes, grilles, etats, neufs)]
            etats = neufs
        P, F, tenus, debuts = [], [], [], []
        for b, (fils, rangs) in zip(bandes, etats):
            o, w = len(P), len(fils)
            debuts.append(o)
            P += [b.place(c, b.a + (b.L[c] - b.a) * r) for r in rangs for c in fils]
            tenus += range(o, o + 2 * w)                                   # deux rangs : le tissu repart dans le fil du haut
            for j in range(len(rangs) - 1):
                for c in range(w - 1):
                    q = (o + j * w + c, o + (j + 1) * w + c, o + (j + 1) * w + c + 1, o + j * w + c + 1)
                    F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])] if (j + c) % 2 else [(q[0], q[1], q[3]), (q[1], q[2], q[3])]
        t = tissu.Tissu(P, F, masse=POIDS[nature], epaisseur=EPAISSEUR, frottement=0.5, amorti=0.08 if tour else 0.05)
        if corde is None:
            t.tisser(1.0, FLEXION[nature])
        else:
            _tisser(t, len(etats[0][0]), len(etats[0][1]), FLEXION[nature])
        A = tissu.aretes(F)[0]
        e = 0.8 * sum(t.distance(a, b) for a, b in A) / len(A)
        if corde is not None:                                              # rangs espacés : l'écart se règle sur les colonnes, plus serrées
            e = min(e, 0.8 * bandes[0].U[-1] / (len(etats[0][0]) - 1.0))
        serres = _proches(P, F, e)                                         # plis déjà plus serrés que cela : ils ne se rapprochent pas
        if serres:
            t.lier(serres, None, 1.0, -1)
        t.contact_soi, t.cadence = e, 6
        for i in tenus:
            t.tenir(i)
        monte = [0.0 if tour else trop + 0.02]
        t.contact = _contact(obstacle, monte, corde)
        if corde is not None:
            w = len(etats[0][0])
            t.suspendre(range(w, 2 * w), [(bandes[0].U[c], 0.0, -(bandes[0].L[c] - bandes[0].a) * r) for r in etats[0][1] for c in etats[0][0]], 1.002)
            corde.serrer(max(rayon, math.sqrt(0.80 * w * e * e / math.pi)))        # le tissu serré occupe de la place
            depuis = None if not tour else [h for h in corde.h]
            corde.fixer(0.0, depuis)
            course = corde.course() if not tour else max(p - q for p, q in zip(depuis, corde.ferme))
            ferme = int(math.ceil(max(0.0, course) / (0.4 if tour else 0.8) * 240))
        if tour:
            t.placer([p for g in grilles for r in g for p in r])
        total, fait, base = (66 + ferme, 0, 0.6) if tour else (ferme + montee + (170 if corde is None else 300), 0, 0.0)
        while fait < total and not (t.au_repos and fait > ferme + montee):
            q = 9.81 * PENTE if ferme <= fait < ferme + montee and not tour else 0.0
            t.gravite = (devant[0] * q, devant[1] * q, -9.81)
            if corde is not None:
                t.frottement, t.amorti = (GLISSANT, 0.05) if fait < ferme else (GLISSANT if trop <= 0.0 else FROTTE, 0.05 if fait < ferme + montee + 120 else 0.12)
                if fait >= total - CALME:                                  # le contact du tissu sur lui-même fait vibrer les points : on apaise
                    t.amorti, t.contact_soi, t.iterations = 0.35, 0.6 * e, 2
            for _k in range(6):
                if ferme:
                    corde.fixer(min(1.0, (fait + _k + 1) / float(ferme)), depuis)
                if not tour:
                    monte[0] = max(0.0, (trop + 0.02) * (1.0 - max(0, fait + _k - ferme) / float(max(1, montee))))
                t.avancer(1)
            fait += 6
            if avance and avance(base + (1.0 - base if tour or not fin else 0.6) * min(1.0, fait / float(total))):
                raise Arret()
        X = t.points()
        if tour or not fin:
            X = _adoucir(X, etats, debuts, obstacle if corde is None else lambda x, y, z, m: obstacle(x, y, z, m) + corde.plans(x, y, z))
        grilles = [[X[o + j * len(f): o + (j + 1) * len(f)] for j in range(len(r))] for o, (f, r) in zip(debuts, etats)]

    def lecteur(b, g, fils, rangs):
        exact = [b.place(c, b.a) for c in range(len(b.U))]
        lu = lisser([b.U[c] for c in fils], g[0], b.U)
        ecart = [tuple(p[k] - q[k] for k in range(3)) for p, q in zip(exact, lu)]        # le détail des plis que la maille n'a pas suivi

        def lire(T):
            G = _lire(g, [b.U[c] for c in fils], rangs, b.U, T)
            for t_, r in zip(T, G):
                for c in range(len(r)):
                    q = max(0.0, 1.0 - t_ * (b.L[c] - b.a) / 0.25)
                    q = q * q * (3.0 - 2.0 * q)
                    if q:
                        r[c] = tuple(r[c][k] + q * ecart[c][k] for k in range(3))
            return G
        return lire
    return [lecteur(b, g, f, r) for b, g, (f, r) in zip(bandes, grilles, etats)]
