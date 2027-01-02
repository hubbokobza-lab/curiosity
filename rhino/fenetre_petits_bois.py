# -*- coding: utf-8 -*-
"""Petits bois de l'outil Fenêtre : les barres qui partagent un vitrage en carreaux. Python pur, sans Rhino.

Ce qui est dessiné : un petit bois rapporté sur chaque face du double vitrage, qui reste d'un seul tenant. Les verticaux filent d'un bord à l'autre,
les horizontaux sont coupés entre eux. Chaque barre est découpée par la forme du vitrage ; une barre qui laisserait un éclat de carreau est retirée.

Sources. Deux dessins de croisée : plusieurs carreaux dans la largeur du vantail, ou « à glaces », un seul carreau de large et deux ou trois
traverses (Roubo, L'Art du menuisier, p. 98). Largeur : 30 à 35 mm vers 1900 (docs/generateur-fenetre.md) ; 28 mm, valeur de départ, est une cote du
commerce : usage, à vérifier."""
from __future__ import division, print_function, absolute_import
import fenetre_contour as C

LARGEUR = 0.028
RECUL = 0.005           # derrière le nu du châssis
MINI = 0.05             # plus petit côté d'un carreau, et plus courte barre
ECLAT = 0.03            # un morceau de carreau partout plus mince que cela n'est pas un carreau
PLACEMENTS = [("egal", u"Rangs égaux"), ("suite", u"Hauteurs à la suite")]


def suite(texte):
    """Hauteurs relatives des rangs, du bas vers le haut : « 2 ; 1 ; 1 » ou « 60 ; 30 ; 30 »."""
    out = []
    for m in ("%s" % texte).replace(";", " ").split():
        try:
            v = float(m.replace(",", "."))
        except ValueError:
            continue
        if 0 < v < 1e6:
            out.append(v)
    return out[:12]


def rangs(n, placement="egal", texte=""):
    """Parts de chaque rang, du bas vers le haut."""
    return (suite(texte) if placement == "suite" else None) or [1.0] * max(1, int(n))


def axes(a, b, parts, p):
    """Milieux des barres de largeur p qui partagent [a, b] en carreaux de ces proportions ; (milieux, plus petit carreau)."""
    libre, out, x = (b - a - (len(parts) - 1) * p) / sum(parts), [], a
    for q in parts[:-1]:
        x += q * libre + p
        out.append(x - p / 2)
    return out, min(parts) * libre


def _mince(b):
    x0, y0, x1, y1 = C.boite(b)
    if min(x1 - x0, y1 - y0) < ECLAT:
        return True
    return not (len(b) == 4 and all(c.droit for c in b)) and not C.decaler(b, ECLAT / 2)


def _bandes(boucles, axe, L, d):
    """Ce qui reste entre les barres de milieux L, de demi-largeur d."""
    B = [None] + [v for x in L for v in (x - d, x + d)] + [None]
    return [C.bande(boucles, axe, a, b) for a, b in zip(B[::2], B[1::2])]


def _touche(a, b, y, e=1e-4):
    """Vrai si a, sous le niveau y, et b, au-dessus, se touchent."""
    S, T = C.sections(C.points(a), 1, y - e), C.sections(C.points(b), 1, y + e)
    return any(min(q, s) - max(p, r) > 1e-3 for p, q in zip(S[::2], S[1::2]) for r, s in zip(T[::2], T[1::2]))


def _colonne(S, Y, d):
    """Barres horizontales d'une bande de vitrage S entre deux verticaux : ([contours], retirées)."""
    K = [(k, c) for k, L in enumerate(_bandes([S], 1, Y, d)) for c in L]
    chef = list(range(len(K)))

    def racine(i):
        while chef[i] != i:
            i = chef[i]
        return i
    gros = [not _mince(c) for _k, c in K]
    barres, non = [], 0
    for k, y in enumerate(Y):
        for b in C.bande([S], 1, y - d, y + d):
            V = [i for i, (q, c) in enumerate(K) if q == k and _touche(c, b, y - d) or q == k + 1 and _touche(b, c, y + d)]
            x0, _y0, x1, _y1 = C.boite(b)
            if x1 - x0 < MINI or len(set(K[i][0] for i in V)) < 2:
                non += 1
                for i in V[1:]:
                    chef[racine(i)] = racine(V[0])
            else:
                barres.append((x1 - x0, b, V))
    while True:                                # un éclat rejoint son voisin : la barre qui les sépare s'en va
        bons = set(racine(i) for i, g in enumerate(gros) if g)
        L = [q for q in barres if any(racine(i) not in bons for i in q[2])]
        if not L:
            return [b for _l, b, _v in barres], non
        q = min(L, key=lambda q: q[0])
        barres.remove(q)
        non += 1
        for i in q[2][1:]:
            chef[racine(i)] = racine(q[2][0])


def quadriller(J, X, Y, p):
    """Barres de largeur p posées sur les vitrages J (à l'intérieur des parcloses), aux milieux X et Y : ([(contour, ligne du fil)], retirées)."""
    d, out, X, non = p / 2, [], list(X), 0

    def mauvais():
        Z = _bandes(J, 0, X, d)
        for i, x in enumerate(X):
            S = C.bande(J, 0, x - d, x + d)
            hauts = [b[3] - b[1] for b in map(C.boite, S)]
            if not S or min(hauts) < MINI or not Z[i] or not Z[i + 1] or any(_mince(c) for c in Z[i] + Z[i + 1]):
                yield x
    B = [C.boite(b) for b in J]
    milieu = (min(b[0] for b in B) + max(b[2] for b in B)) / 2
    while X:
        L = list(mauvais())
        if not L:
            break
        X.remove(max(L, key=lambda x: round(abs(x - milieu), 6)))
        non += 1
    for x in X:
        for b in C.bande(J, 0, x - d, x + d):
            q = C.boite(b)
            out.append((b, [(x, q[1]), (x, q[3])]))
    for L in _bandes(J, 0, X, d):
        for S in L:
            barres, n = _colonne(S, Y, d)
            non += n
            for b in barres:
                q = C.boite(b)
                y = (q[1] + q[3]) / 2
                out.append((b, [(q[0], y), (q[2], y)]))
    return out, non


def poser(pieces, nombres, parts, p, parclose, ouvrants=()):
    """Ajoute les petits bois aux pièces d'une fenêtre, sur chaque vitrage déjà posé. nombres : f(compartiment) -> colonnes, ou None pour aucun ;
    parts : f(compartiment) -> parts des rangs. Les vitrages d'un même rang du découpage partagent les mêmes niveaux, pris sur ceux qui s'ouvrent s'il y en a
    (ouvrants). Rend les phrases à montrer."""
    lots, notes = {}, []
    for i, q in enumerate(pieces):
        if q["role"] == "vitrage" and nombres(q["compartiment"]) is not None:
            J = C.decaler(q["contour"], parclose)
            if J:
                # les deux parcloses suivent leur vitrage : du nu de l'une au nu de l'autre, l'épaisseur du châssis
                lots.setdefault((q["compartiment"], q.get("chassis", "")), []).append((J, q, pieces[i + 1]["z0"], pieces[i + 2]["z1"]))
    niveaux, petits, non = {}, None, 0
    for (k, c), L in lots.items():
        B = [C.boite(b) for q in L for b in q[0]]
        niveaux.setdefault((k.split(".")[1] if "." in k else k, c), []).append((k in ouvrants, min(b[1] for b in B), max(b[3] for b in B)))
    for (k, c), L in sorted(lots.items()):
        n, R = nombres(k), parts(k)
        if n * len(R) < 2:
            continue
        N = niveaux[k.split(".")[1] if "." in k else k, c]
        N = [q for q in N if q[0]] or N
        B = [C.boite(b) for q in L for b in q[0]]
        Y, h = axes(min(q[1] for q in N), max(q[2] for q in N), R, p)
        X, l = axes(min(b[0] for b in B), max(b[2] for b in B), [1.0] * n, p)
        if n > 1 and l < MINI or len(R) > 1 and h < MINI:
            petits = min([petits or (1e9, 0, 0), (l * h, l, h)])
            continue
        for J, v, za, zb in L:
            barres, m = quadriller(J, X, Y, p)
            non += m
            for b, fil in barres:
                for z0, z1, rue in ((za + RECUL - 0.003, v["z0"], True), (v["z1"], zb - RECUL + 0.003, False)):
                    q = {"role": "petit_bois", "contour": b, "trous": [], "z0": z0, "z1": z1, "compartiment": k, "fil": fil, "rue": rue}
                    if c:
                        q["chassis"] = c
                    pieces.append(q)
    if petits:
        notes.append(u"Petits bois non posés : des carreaux de %.0f x %.0f cm sont trop petits ; en réduire le nombre." % (100 * max(petits[1], 0), 100 * max(petits[2], 0)))
    if non:
        notes.append(u"Petits bois : %d barre%s en moins près du bord, pour ne pas laisser d'éclat de carreau." % (non, u"s" if non > 1 else u""))
    return notes
