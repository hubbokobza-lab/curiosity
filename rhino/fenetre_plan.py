# -*- coding: utf-8 -*-
"""Fenêtre dessinée d'après une courbe : dormant, découpage, ouvrants possibles, pièces. Python pur, sans Rhino.

Repère : x le long du mur, y vers le haut, z dans l'épaisseur, vers l'intérieur ; z = 0 est la face extérieure du dormant.
Tout se compte vu de l'intérieur, d'où l'on ouvre : x augmente vers la droite de qui est dans la pièce.

Un ouvrant pivote d'un bloc. Il touche son dormant si un point de son bord, au départ de la rotation, passe par un rayon plus grand
que la place laissée par le jeu : voir _frottement. Les seuils de taille sont des usages de menuiserie, pas des règles écrites."""
from __future__ import division, print_function, absolute_import
import math
import fenetre_contour as C
import fenetre_petits_bois as PB
import fenetre_guillotine as GU

EP = 0.07               # épaisseur du dormant
MENEAU = 0.07           # montants et traverses intermédiaires
VERRE = 0.024           # double vitrage
PARCLOSE, RECUL = 0.018, 0.003
JEU = 0.006             # entre ouvrant et dormant
VANTAIL, EP_VANTAIL = 0.055, 0.055
FEUILLURE = 0.018       # part de l'ouvrant à frapper qui entre dans le dormant ; le reste est en saillie dans la pièce
BATTUE = 0.012          # recouvrement de l'ouvrant par la battue du dormant : sans elle, on verrait le jour par le jeu
BALAI = 0.034           # de part et d'autre de l'axe d'un pivotant, l'ouvrant balaie les deux faces : un joint brosse y remplace la battue
POINTE = 0.02           # largeur de vantail, près d'une pointe côté paumelles, où le chant est abattu : non contrôlée
PAUMELLES = 0.35        # côté droit nécessaire pour deux paumelles
MINI_L, MINI_H = 0.30, 0.35
MAXI_L, MAXI_H = 1.40, 2.60
MAXI_PIVOT = 2.40
DELARDER = 0.003        # accroc admis au bout d'une pointe d'un pivotant : le menuisier y abat le chant ; l'outil le signale
EQUILIBRE = 0.60        # petite part / grande part de part et d'autre de l'axe d'un pivotant
UTILE = 0.40            # plus petit côté d'un ouvrant inscrit
MINI_VERRE = 0.004      # m2 : en dessous, un reste de compartiment est rempli

FIXE, BATTANT_G, BATTANT_D, OSCILLO_G, OSCILLO_D, SOUFFLET, PIVOT, BASCULE = "fixe", "battant_g", "battant_d", "oscillo_g", "oscillo_d", "soufflet", "pivot", "bascule"
GUILLOTINE = "guillotine"            # jamais proposée d'elle-même : l'outil la pose si on la choisit
TYPES = [(FIXE, u"Fixe"), (BATTANT_G, u"Battant, paumelles à gauche"), (BATTANT_D, u"Battant, paumelles à droite"),
         (OSCILLO_G, u"Oscillo-battant, à gauche"), (OSCILLO_D, u"Oscillo-battant, à droite"), (SOUFFLET, u"Soufflet"),
         (PIVOT, u"Pivotant, axe vertical"), (BASCULE, u"Basculant, axe horizontal"), (GUILLOTINE, u"Guillotine")]
NOMS = dict(TYPES)
AUTO = "auto"

LARGE = 1.00            # au-delà, deux vantaux plutôt qu'un
BATTEMENT = 0.05

DEFAUTS = {"cadre": 0.06, "decoupage": "auto", "vantaux": 1, "montants_fixes": False, "traverses": "", "choix": {}, "retrait": 0.10,
           "colonnes": 1, "rangs": 1, "petit_bois": PB.LARGEUR, "placement": "egal", "rangs_suite": "",
           "ouverture": 0.0, "deux_chassis": False, "rencontre": 0.0}
DECOUPAGES = [("auto", u"Le mieux pour cette forme"), ("fixe", u"Fixe, sans découpage"), ("aucun", u"D'un seul tenant"), ("grille", u"Montants et traverses"),
              ("inscrit_court", u"Ouvrant inscrit, tenu au plus court"), ("inscrit", u"Ouvrant inscrit, entre deux montants")]
INSCRITS = ("inscrit_court", "inscrit")


class Refus(Exception):
    """La fenêtre ne peut pas être faite avec cette courbe (phrase à montrer)."""


# ----------------------------------------------------------------------------
# Ce qui peut s'ouvrir
# ----------------------------------------------------------------------------
def _tourner(P, sens):
    """Ramène au cas « axe à gauche ». Rend une polyligne dans le sens direct."""
    if sens == "g":
        return P
    if sens == "d":
        return [(-x, y) for x, y in reversed(P)]
    return [(y, x) for x, y in reversed(P)]            # "b" : le bas devient la gauche


def _niveaux(P, n=240):
    a, b = min(p[1] for p in P), max(p[1] for p in P)
    # des niveaux resserrés aux deux bouts, là où une pointe se joue
    return [a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * (i + 0.5) / n)) for i in range(n)]


def _frottement(w, d, jeu):
    """De combien le bord d'un ouvrant, à la distance w de l'axe et à la profondeur d derrière lui, dépasse la place laissée (m)."""
    return math.sqrt(w * w + d * d) - w - jeu


def _axe_droit(boucle, sens):
    """Longueur du côté droit qui porterait les paumelles, à l'extrême gauche de la forme tournée ; (longueur, x) ou None."""
    P = _tourner(C.points(boucle), sens)
    x0 = min(p[0] for p in P)
    for a, b in zip(P, P[1:] + P[:1]):
        if abs(a[0] - x0) < 1e-6 and abs(b[0] - x0) < 1e-6 and abs(a[1] - b[1]) > 0.02:
            return abs(a[1] - b[1]), x0
    return None


def _frapper(vide, vantail, sens):
    """None si l'ouvrant à frapper (paumelles à gauche, à droite, en bas) est possible, sinon la raison."""
    quoi, ou = (u"horizontal", u"en bas") if sens == "b" else (u"vertical", u"à gauche" if sens == "g" else u"à droite")
    axe = _axe_droit(vantail, sens)
    if axe is None:
        return u"pas de côté droit %s %s pour les paumelles" % (quoi, ou)
    if axe[0] < PAUMELLES:
        return u"côté droit de %.0f cm %s : il en faut %.0f pour deux paumelles" % (100 * axe[0], ou, 100 * PAUMELLES)
    K, V = _tourner(C.points(vide), sens), _tourner(C.points(vantail), sens)
    x0, pire = axe[1], (0.0, 0.0)
    for y in _niveaux(V):
        S, D = C.sections(V, 1, y), C.sections(K, 1, y)
        for b in S[1::2]:
            suite = [q for q in D if q >= b - 1e-6]
            if suite and b - x0 > POINTE:
                f = _frottement(b - x0 + JEU / 2, FEUILLURE, suite[0] - b)
                pire = max(pire, (f, y))
    if pire[0] > 1e-4:
        return u"le vantail accrocherait le dormant de %.0f mm en tournant" % math.ceil(1000 * pire[0])
    return None


def _accroc(L, xm):
    """De combien un ouvrant pivotant sur x = xm toucherait le dormant ; L : [(coupe de l'ouvrant, coupe du vide)] niveau par niveau."""
    pire = 0.0
    for S, T in L:
        for w, j in ((xm - S[0], S[0] - T[0]), (S[1] - xm, T[1] - S[1])):
            if w >= 0:
                pire = max(pire, _frottement(w, EP_VANTAIL / 2, j))
            else:                         # tout l'ouvrant est du même côté de l'axe : ce bord revient vers l'axe avant de sortir du dormant
                w, p = -w, EP / 2         # le milieu du chant sort du dormant à racine(w2 - p2) de l'axe ; plus près que p, il n'en sort jamais
                pire = max(pire, (w - math.sqrt(w * w - p * p) if w > p else w + EP_VANTAIL / 2) - j)
    return pire if pire > 1e-4 else 0.0


def _pivoter(vide, vantail, sens):
    """(None ou raison, position de l'axe, chant à délarder en m) : ouvrant pivotant sur un axe qui passe par son centre de gravité, ou à 6 % de là au plus
    si cela lui évite de toucher le dormant."""
    K, V = _tourner(C.points(vide), sens), _tourner(C.points(vantail), sens)
    A = X = 0.0
    for a, b in zip(V, V[1:] + V[:1]):
        c = a[0] * b[1] - b[0] * a[1]
        A, X = A + c / 2, X + (a[0] + b[0]) * c / 6
    xm = X / A
    L = [(C.sections(V, 1, y), C.sections(K, 1, y)) for y in _niveaux(V)]
    if any(len(S) != 2 or len(T) != 2 for S, T in L):
        return u"un creux du contour passe devant l'axe : l'ouvrant ne pourrait pas tourner", xm, 0.0
    large = max(p[0] for p in V) - min(p[0] for p in V)
    pire, xm = min((_accroc(L, xm + i * 0.01 * large), abs(i), xm + i * 0.01 * large) for i in range(-6, 7))[::2]
    if pire:                                  # la place juste se joue parfois à quelques millimètres
        pire, xm = min((_accroc(L, xm + i * 0.001 * large), abs(i), xm + i * 0.001 * large) for i in range(-9, 10))[::2]
    G = D = 0.0
    n = 400
    lo, hi = min(p[1] for p in V), max(p[1] for p in V)
    for i in range(n):
        S = C.sections(V, 1, lo + (hi - lo) * (i + 0.5) / n)
        if len(S) == 2:
            G, D = G + max(0.0, xm - S[0]), D + max(0.0, S[1] - xm)
    if min(G, D) < EQUILIBRE * max(G, D):
        return u"contour trop dissymétrique de part et d'autre de l'axe", xm, 0.0
    if pire > DELARDER:
        return u"l'ouvrant accrocherait le dormant de %.0f mm en tournant" % math.ceil(1000 * pire), xm, 0.0
    return None, xm, pire


def possibles(boucle):
    """{type: None ou raison} pour un compartiment (vide entre dormant et montants), et {type: position de l'axe} des pivotants,
    avec {(type, "delarder"): m} : ce qu'il faut abattre du chant au bout d'une pointe."""
    out, axes = {FIXE: None}, {}
    V = C.decaler(boucle, JEU)
    I = C.decaler(boucle, JEU + VANTAIL + PARCLOSE)
    x0, y0, x1, y1 = C.boite(boucle)
    l, h = x1 - x0, y1 - y0
    tous = None
    if len(V) != 1 or len(I) != 1 or C.aire(I[0]) < 0.02:
        tous = u"trop étroit : le cadre de l'ouvrant ne laisse pas de vitrage" if not I or len(V) == len(I) == 1 else u"un étranglement couperait le cadre de l'ouvrant"
    elif l < MINI_L or h < MINI_H:
        tous = u"trop petit : %.0f x %.0f cm, il faut %.0f x %.0f" % (100 * l, 100 * h, 100 * MINI_L, 100 * MINI_H)
    for t, sens in ((BATTANT_G, "g"), (BATTANT_D, "d"), (SOUFFLET, "b")):
        trop = l > (MAXI_H if sens == "b" else MAXI_L) or h > (MAXI_L if sens == "b" else MAXI_H)
        out[t] = tous or ((u"trop grand : %.2f x %.2f m, au plus %.2f x %.2f" % ((l, h) + ((MAXI_H, MAXI_L) if sens == "b" else (MAXI_L, MAXI_H)))).replace(u".", u",") if trop else
                          _frapper(boucle, V[0], sens))
    for t, b in ((OSCILLO_G, BATTANT_G), (OSCILLO_D, BATTANT_D)):
        out[t] = out[b] or (None if out[SOUFFLET] is None else u"ne peut pas basculer : " + out[SOUFFLET])
    for t, sens in ((PIVOT, "g"), (BASCULE, "b")):
        if tous or max(l, h) > MAXI_PIVOT:
            out[t] = tous or (u"trop grand pour pivoter : au plus %.2f m" % MAXI_PIVOT).replace(u".", u",")
        else:
            out[t], axes[t], axes[t, "delarder"] = _pivoter(boucle, V[0], sens)
    trop = l > MAXI_L or h > MAXI_H
    out[GUILLOTINE] = tous or GU.mesurer(boucle)[1] or ((u"trop grand : %.2f x %.2f m, au plus %.2f x %.2f" % (l, h, MAXI_L, MAXI_H)).replace(u".", u",") if trop else None)
    return out, axes


def prefere(P, gauche=True):
    """Ouverture que l'outil propose : battant si un côté le permet, paumelles côté dormant ; sinon pivotant ; sinon fixe."""
    a, b = (BATTANT_G, BATTANT_D) if gauche else (BATTANT_D, BATTANT_G)
    for t in (a, b, PIVOT, BASCULE, SOUFFLET):
        if P[t] is None:
            return t
    return FIXE


def rectangle_inscrit(boucle, n=36):
    """Plus grand rectangle utile (x0, y0, x1, y1) dans un compartiment, ou None. Il laisse passer les montants autour de lui."""
    P = C.points(boucle)
    x0, _y0, x1, _y1 = C.boite(boucle)
    X = [x0 + (x1 - x0) * (i + 0.5) / n for i in range(n)]
    S = [C.sections(P, 0, x) for x in X]
    mieux = None
    for i in range(n):
        lots = [(a, b) for a, b in zip(S[i][::2], S[i][1::2])]
        for j in range(i, n):
            if j > i:
                lots = [(max(a, c), min(b, d)) for a, b in lots for c, d in zip(S[j][::2], S[j][1::2]) if min(b, d) - max(a, c) > UTILE + 2 * MENEAU]
            if not lots:
                break
            l = X[j] - X[i] - 2 * MENEAU
            if l < UTILE or l > MAXI_L:
                continue
            for a, b in lots:
                h = b - a - 2 * MENEAU
                if UTILE <= h <= MAXI_H and (mieux is None or l * h > mieux[0] + 1e-6):
                    mieux = (l * h, X[i] + MENEAU, a + MENEAU, X[j] - MENEAU, b - MENEAU)
    return mieux[1:] if mieux else None


# ----------------------------------------------------------------------------
# Découpage
# ----------------------------------------------------------------------------
def hauteurs(texte):
    """Hauteurs des traverses « 0,90 ; 2,10 », en mètres depuis le bas de la fenêtre."""
    out = []
    for m in ("%s" % texte).replace(";", " ").split():
        try:
            out.append(float(m.replace(",", ".")))
        except ValueError:
            pass
    return sorted(set(out))


def _grille(zones, X, Y):
    """Coupe les zones par des montants (x0, x1) continus et des traverses (y0, y1) entre eux.
    X : [(x0, x1)] ; Y : f(colonne) -> [(y0, y1)]. Rend (montants, traverses, [(colonne, rang, boucle)])."""
    M, T, K = [], [], []
    bords = [None] + [v for q in X for v in q] + [None]
    for a, b in X:
        if b > a:                    # largeur nulle : deux vantaux battent l'un contre l'autre
            M += C.bande(zones, 0, a, b)
    for c in range(len(X) + 1):
        Z = C.bande(zones, 0, bords[2 * c], bords[2 * c + 1])
        L = [None] + [v for q in Y(c) for v in q] + [None]
        for a, b in Y(c):
            T += C.bande(Z, 1, a, b)
        for r in range(len(Y(c)) + 1):
            K += [(c, r, b) for b in C.bande(Z, 1, L[2 * r], L[2 * r + 1])]
    return M, T, K


def _autour(zones, inscrit, court):
    """Découpe autour du rectangle inscrit, qui reste le compartiment (1, 1). court : le rectangle est tenu à chaque coin par un seul bout de barre,
    du côté où le bord est le plus près ; sinon deux montants vont d'un bord à l'autre."""
    a, b, c, g = inscrit
    if not court:
        return _grille(zones, [(a - MENEAU, a), (c, c + MENEAU)], lambda col: [(b - MENEAU, b), (g, g + MENEAU)] if col == 1 else [])
    P = [C.points(z) for z in zones]
    m, X, Y = MENEAU / 2, (a - MENEAU, c + MENEAU), (b - MENEAU, g + MENEAU)

    def reste(axe, val, de, sens):
        """Du coin au bord, dans un sens."""
        return min([sens * (v - de) for q in P for v in C.sections(q, axe, val) if sens * (v - de) > -m] or [0.0])
    # couche[i][j] : au coin i (gauche, droite), j (bas, haut), la barre part à l'horizontale
    couche = [[reste(1, (b - m, g + m)[j], X[i], 2 * i - 1) <= reste(0, (a - m, c + m)[i], Y[j], 2 * j - 1) + 0.005 for j in (0, 1)] for i in (0, 1)]

    def coupe(x0, x1, y0, y1):
        return C.bande(C.bande(zones, 0, x0, x1), 1, y0, y1)
    M, T, K = coupe(X[0], a, b, g) + coupe(c, X[1], b, g), [], []
    for j, (y0, y1) in enumerate(((Y[0], b), (g, Y[1]))):
        T += coupe(None if couche[0][j] else X[0], None if couche[1][j] else X[1], y0, y1)
        for i, (x0, x1) in enumerate(((X[0], a), (c, X[1]))):
            if not couche[i][j]:
                M += coupe(x0, x1, Y[1] if j else None, None if j else Y[0])
        K += [(1, 2 * j, q) for q in coupe(None if couche[0][j] else a, None if couche[1][j] else c, Y[1] if j else None, None if j else Y[0])]
    for i in (0, 1):
        K += [(2 * i, 1, q) for q in coupe(X[1] if i else None, None if i else X[0], b if couche[i][0] else None, g if couche[i][1] else None)]
    return M, T, K + [(1, 1, q) for q in coupe(a, c, b, g)]


def fenetre(contour, reg=None, interdit=None):
    """Tout ce qu'il faut pour dessiner et poser la fenêtre d'un contour. Lève Refus.
      pieces         [{role, contour, trous, z0, z1, compartiment}]
      compartiments  [{cle, boucle, possibles, retenu, raison, axe}]
      traits         [(points, genre)] : symboles d'ouverture vus de l'intérieur
      solution       phrase : comment cette forme s'ouvre ; notes [phrases]
    interdit : raison pour laquelle rien ne peut s'ouvrir (châssis cintré)."""
    r = dict(DEFAUTS)
    r.update(reg or {})
    contour = C.orienter(contour)
    e = r["cadre"]
    x0, y0, x1, y1 = C.boite(contour)
    if min(x1 - x0, y1 - y0) < 0.25:
        raise Refus(u"cette courbe est trop petite pour une fenêtre (%.0f x %.0f cm, il faut au moins 25 cm)." % (100 * (x1 - x0), 100 * (y1 - y0)))
    C.verifier(contour, Refus)
    zones = [b for b in C.decaler(contour, e) if C.decaler(b, PARCLOSE, MINI_VERRE)]
    if not zones:
        raise Refus(u"un cadre de %.0f cm remplit toute cette courbe : la dessiner plus large, ou réduire le cadre." % (100 * e))
    notes = []
    if len(zones) > 1:
        notes.append(u"La courbe se resserre : le vitrage est en %d parties." % len(zones))
    d, n = r["decoupage"], max(1, int(r["vantaux"]))
    if interdit:
        possibles_ = lambda b: (dict((t, None if t == FIXE else interdit) for t, _n in TYPES), {})
    else:
        possibles_ = possibles
    entiere = possibles_(zones[0]) if len(zones) == 1 else (dict((t, None if t == FIXE else u"la courbe se resserre") for t, _n in TYPES), {})
    inscrit = rectangle_inscrit(zones[0]) if d in ("auto",) + INSCRITS and not interdit else None
    trav, fixes = hauteurs(r["traverses"]), r["montants_fixes"]
    if d == "auto":
        d, n = _mieux(zones, entiere[0], inscrit) if not interdit else ("aucun", 1)
        trav, fixes = [], False
    if d in INSCRITS and inscrit is None:
        d = "aucun"
        if not interdit:
            notes.append(u"Aucun rectangle d'au moins %.0f cm ne tient dans cette courbe." % (100 * UTILE))
    paires, unions = set(), []        # colonnes c dont le vantail bat contre celui de c + 1
    if d in INSCRITS:
        M, T, K = _autour(zones, inscrit, d == "inscrit_court")
    elif d == "grille":
        Y = [(y0 + v - MENEAU / 2, y0 + v + MENEAU / 2) for v in trav if e < v < y1 - y0 - e]
        M, T, K, paires, unions = _vantaux(zones, n, Y, fixes or bool(interdit), r["choix"] or {})
    else:
        M, T, K = [], [], [(0, i, z) for i, z in enumerate(zones)]
    pieces, comp, traits = [], [], []

    def piece(role, c, trous, za, zb, k=None, fil=None):
        pieces.append({"role": role, "contour": c, "trous": trous, "z0": za, "z1": zb, "compartiment": k})
        if fil:
            pieces[-1]["fil"] = fil
    piece("dormant", contour, zones, 0.0, EP)
    for b in M:
        piece("montant", b, [], 0.0, EP)
    for b in T:
        piece("traverse", b, [], 0.0, EP)
    vus = {}
    for c, rang, b in K:
        if not C.decaler(b, PARCLOSE, MINI_VERRE):       # reste trop petit pour un vitrage : plein
            piece("remplissage", b, [], 0.0, EP)
            continue
        cle = "%d.%d" % (c, rang)
        vus[cle] = vus.get(cle, 0) + 1
        if vus[cle] > 1:
            cle += ".%d" % vus[cle]
        P, axes = entiere if d in ("aucun", "fixe") and len(zones) == 1 else possibles_(b)
        choix = (r["choix"] or {}).get(cle, AUTO)
        auto = prefere(P, c % 2 == 0)
        if d == "fixe" or d in INSCRITS and (c, rang) != (1, 1):      # seul l'ouvrant inscrit s'ouvre de lui-même
            auto = FIXE
        t = auto if choix == AUTO or choix not in P else choix
        raison = None
        if P[t] is not None:
            notes.append(u"%s impossible ici (%s) : compartiment fixe." % (NOMS[t], P[t]))
            t = FIXE
        if t == FIXE:
            raison = u"choisi fixe, d'un seul vitrage" if d == "fixe" and choix == AUTO else pourquoi_fixe(P) if all(v is not None for k, v in P.items() if k not in (FIXE, GUILLOTINE)) else \
                (u"laissé fixe autour de l'ouvrant inscrit" if d in INSCRITS and choix == AUTO else u"choisi fixe")
        if axes.get((t, "delarder")):
            notes.append(u"Ouvrant pivotant : chant à délarder de %d mm au bout de sa pointe, pour qu'il passe." % math.ceil(1000 * axes[t, "delarder"]))
        comp.append({"cle": cle, "boucle": b, "possibles": P, "retenu": t, "raison": raison, "axe": axes.get(t)})
        if t == GUILLOTINE:
            dit, comp[-1]["guillotine"] = GU.remplir(pieces, traits, b, cle, r)
            notes += [n for n in dit if n not in notes]
            continue
        _remplir(piece, traits, b, t, axes.get(t), cle, (c - 1) not in paires)
        if c not in paires and c - 1 not in paires:
            _feuillure(piece, b, t, axes.get(t), cle)
    for c, b in unions:                   # deux vantaux dos à dos : une seule battue autour des deux, le battement ferme le milieu
        if C.decaler(b, JEU + BATTUE):
            _feuillure(piece, b, BATTANT_G, None, "%d.0" % c)
    for c in sorted(paires):              # le battement, porté par le vantail de gauche
        for z in zones:
            for b in C.decaler(z, JEU):
                xm = max(C.boite(q[2])[2] for q in K if q[0] == c)
                bords = [None] + [v for q in Y for v in (q[0] - JEU, q[1] + JEU)] + [None]
                for lo, hi in zip(bords[::2], bords[1::2]):
                    for q in C.bande(C.bande([b], 0, xm - BATTEMENT / 2, xm + BATTEMENT / 2), 1, lo, hi):
                        piece("battement", q, [], EP - FEUILLURE + EP_VANTAIL, EP - FEUILLURE + EP_VANTAIL + 0.012, "%d.0" % c)
                    for q in C.bande(C.bande([b], 0, xm - JEU, xm + JEU), 1, lo, hi):      # entre les deux chants, en retrait pour garder leur ligne : de biais, on verrait par-dessus le battement
                        piece("joint", q, [], EP - FEUILLURE + 0.01, EP - FEUILLURE + 0.03, "%d.0" % c)
    ouvrants = [q for q in comp if q["retenu"] != FIXE]
    nus = [q["cle"] for q in comp if d in INSCRITS and not q["cle"].startswith("1.1")]        # autour d'un ouvrant inscrit, les fixes restent d'un seul carreau
    notes += PB.poser(pieces, lambda k: None if k in nus else r["colonnes"], lambda _k: PB.rangs(r["rangs"], r["placement"], r["rangs_suite"]), r["petit_bois"], PARCLOSE,
                      [q["cle"] for q in ouvrants])
    if d in INSCRITS and ouvrants:
        s = u"ouvrant rectangulaire inscrit, fixes autour (d'un seul tenant : %s)" % pourquoi_fixe(entiere[0])
    elif ouvrants:
        s = _enumerer([q["retenu"] for q in ouvrants])
    else:
        s = u"fixe (%s)" % (comp[0]["raison"] if comp else u"")
    return {"pieces": pieces, "compartiments": comp, "traits": traits, "solution": s, "notes": notes, "contour": contour, "decoupage": d,
            "entiere": entiere[0], "inscrit": inscrit}


def _vantaux(zones, n, Y, fixes, choix):
    """Grille de n vantaux. Deux vantaux voisins qui s'ouvrent dos à dos battent l'un contre l'autre ; sinon un montant fixe les sépare."""
    zx0, zx1 = min(C.boite(z)[0] for z in zones), max(C.boite(z)[2] for z in zones)
    paires = set() if fixes else set(range(0, n - 1, 2))
    while True:
        m = [0.0 if i in paires else MENEAU for i in range(n - 1)]
        l = (zx1 - zx0 - sum(m)) / n
        if l < 0.12:
            raise Refus(u"trop de vantaux pour cette largeur : %d dans %.2f m." % (n, zx1 - zx0))
        X, x = [], zx0
        for w in m:
            X.append((x + l, x + l + w))
            x += l + w
        M, T, K = _grille(zones, X, lambda col: Y)
        non = set()
        for c in paires:
            for q, bons, u in ((c, (BATTANT_G, OSCILLO_G), True), (c + 1, (BATTANT_D, OSCILLO_D), False)):
                for col, rang, b in K:
                    if col != q or not C.decaler(b, PARCLOSE, MINI_VERRE):
                        continue
                    P = possibles(b)[0]
                    t = choix.get("%d.%d" % (col, rang), AUTO)
                    t = prefere(P, u) if t == AUTO or t not in P else t
                    if t not in bons or P[t] is not None:
                        non.add(c)
        if not non:
            simples = [i for i in range(n) if i - 1 not in paires]           # colonne de gauche de chaque baie, une fois les paires réunies
            U = _grille(zones, [q for i, q in enumerate(X) if i not in paires], lambda col: Y)[2] if paires else []
            return M, T, K, paires, [(simples[c], b) for c, _r, b in U if simples[c] in paires]
        paires -= non


def _mieux(zones, P, inscrit):
    """(découpage, vantaux) proposés. D'un seul tenant si la forme s'ouvre ; deux vantaux ou plus si elle est large et que chacun bat ;
    sinon un ouvrant rectangulaire inscrit ; sinon fixe."""
    x0, x1 = min(C.boite(z)[0] for z in zones), max(C.boite(z)[2] for z in zones)
    t = prefere(P)
    if x1 - x0 > LARGE:
        n = max(2, int(math.ceil((x1 - x0) / LARGE)))
        n += n % 2
        try:
            K = _vantaux(zones, n, [], False, {})[2]
        except Refus:
            K = []
        if K and all(possibles(b)[0][BATTANT_D if c % 2 else BATTANT_G] is None for c, _r, b in K if C.decaler(b, PARCLOSE, MINI_VERRE)):
            return "grille", n
    if t != FIXE or inscrit is None:
        return "aucun", 1
    return "inscrit_court", 1


COURTS = {BATTANT_G: u"battant", BATTANT_D: u"battant", OSCILLO_G: u"oscillo-battant", OSCILLO_D: u"oscillo-battant", SOUFFLET: u"soufflet",
          PIVOT: u"pivotant, axe vertical", BASCULE: u"basculant, axe horizontal", GUILLOTINE: u"guillotine"}


def _enumerer(types):
    """« 2 battants », « soufflet, 2 pivotants, axe vertical »…"""
    n = {}
    for t in types:
        n[COURTS[t]] = n.get(COURTS[t], 0) + 1
    return u" ; ".join(c if q == 1 else u"%d %ss%s" % ((q,) + (c.split(u",")[0], c[len(c.split(u",")[0]):])) for c, q in sorted(n.items()))


def pourquoi_fixe(P):
    """Une phrase : pourquoi rien ne s'ouvre."""
    a, b = P[BATTANT_G], P[PIVOT]
    if a == b or b is None:
        return a or u""
    if a and P[BATTANT_D] and a.replace(u"à gauche", u"").strip() == P[BATTANT_D].replace(u"à droite", u"").strip():
        a = a.replace(u" à gauche", u"")
    return u"%s ; %s" % (a, b)


def _vitrer(piece, boucles, z, ep, cle):
    """Vitrage au milieu de l'épaisseur ep, tenu par une parclose de chaque côté."""
    m = z + ep / 2
    for b in boucles:
        J = C.decaler(b, PARCLOSE, MINI_VERRE)
        piece("vitrage", b, [], m - VERRE / 2, m + VERRE / 2, cle)
        piece("parclose", b, J, z + RECUL, m - VERRE / 2, cle)
        piece("parclose", b, J, m + VERRE / 2, z + ep - RECUL, cle)


def _bloc(x0, y0, x1, y1):
    q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [C.segment(a, b) for a, b in zip(q, q[1:] + q[:1])]


def _entre(b, dedans, axe, lo, hi):
    """Ce qui est entre deux contours emboîtés et entre lo et hi (None : sans borne), en morceaux sans trou : [(contour, axe du fil)]."""
    def chaines(boucles):
        out = []
        for q in C.bande(boucles, axe, lo, hi):
            coupe = [c.droit and any(v is not None and all(abs(p[axe] - v) < 1e-6 for p in c.pts) for v in (lo, hi)) for c in q]
            if True not in coupe:
                continue
            i = coupe.index(True)
            L = []
            for c, k in zip(q[i:] + q[:i], coupe[i:] + coupe[:i]):
                if k:
                    L.append([])
                else:
                    L[-1].append(c)
            out += [m for m in L if m]
        return out
    ecart = lambda m, n: sum(math.hypot(p[0] - q[0], p[1] - q[1]) for p, q in ((m[0].pts[0], n[0].pts[0]), (m[-1].pts[-1], n[-1].pts[-1])))
    I, out = chaines(dedans), []
    for m in chaines([b]):
        if not I:
            break
        n = min(I, key=lambda q: ecart(m, q))
        L = m + [C.segment(m[-1].pts[-1], n[-1].pts[-1])] + [c.inverse() for c in reversed(n)] + [C.segment(n[0].pts[0], m[0].pts[0])]
        if C.aire(L) > 1e-7:
            out.append((L, C.points(m) + [m[-1].pts[-1]]))
    return out


def _feuillure(piece, b, t, axe, cle):
    """Ce qui ferme le jeu entre un ouvrant et son dormant, sur tout le tour. Un ouvrant à frapper s'appuie, côté rue, sur une battue. Un pivotant a la
    sienne du côté rue pour la part qui entre dans la pièce, du côté pièce pour celle qui sort, et un joint brosse au droit de l'axe."""
    if t == FIXE:
        return
    J = C.decaler(b, JEU + BATTUE)
    if t not in (PIVOT, BASCULE):
        piece("battue", b, J, RECUL, EP - FEUILLURE, cle)
        return
    a, z = 0 if t == PIVOT else 1, (EP - EP_VANTAIL) / 2
    for lo, hi, za, zb in ((axe + BALAI, None, RECUL, z), (None, axe - BALAI, EP - z, EP - RECUL)):
        for q, fil in _entre(b, J, a, lo, hi):
            piece("battue", q, [], za, zb, cle, fil)
    for q, fil in _entre(b, C.decaler(b, JEU), a, axe - BALAI, axe + BALAI):
        piece("joint", q, [], z + RECUL, EP - z - RECUL, cle, fil)


def _remplir(piece, traits, b, t, axe, cle, poignee=True):
    if t == FIXE:
        _vitrer(piece, [b], 0.0, EP, cle)
        return
    V = C.decaler(b, JEU)[0]
    J = C.decaler(b, JEU + VANTAIL)
    pivot = t in (PIVOT, BASCULE)
    z = (EP - EP_VANTAIL) / 2 if pivot else EP - FEUILLURE
    piece("ouvrant", V, J, z, z + EP_VANTAIL, cle)
    _vitrer(piece, J, z, EP_VANTAIL, cle)
    x0, y0, x1, y1 = C.boite(V)
    P = C.points(V)
    f = z + EP_VANTAIL
    pm = VANTAIL / 2
    if pivot:
        v = t == PIVOT
        S = C.sections(P, 0 if v else 1, axe)
        a, c = S[0], S[-1]
        m = (a + c) / 2 if v else axe
        q = C.sections(P, 1, m if v else axe)
        traits.append(([(axe, a), (axe, c)] if v else [(a, axe), (c, axe)], "axe"))
        # demi-losange : le côté qui vient dans la pièce
        bout = (max(q), m) if v else max(P, key=lambda p: p[1])
        traits.append(([(axe, a), bout, (axe, c)] if v else [(a, axe), bout, (c, axe)], "ouverture"))
        if v:
            bouts = [((x, m), 90) for x in (max(q) - pm, min(q) + pm)]
        else:
            bouts = [((k(P, key=lambda p: p[1])[0], y), 0) for k, y in ((max, y1 - pm), (min, y0 + pm))]
        piece("poignee", _poignee(P, V, J, bouts), [], f, f + 0.03, cle)
        return
    sens = {BATTANT_G: "g", OSCILLO_G: "g", BATTANT_D: "d", OSCILLO_D: "d", SOUFFLET: "b"}[t]
    Q = _tourner(P, sens)
    ax = min(p[0] for p in Q)
    ys = [p[1] for a, c in zip(Q, Q[1:] + Q[:1]) if abs(a[0] - ax) < 1e-6 and abs(c[0] - ax) < 1e-6 for p in (a, c)]
    a, c = min(ys), max(ys)
    mi = (a + c) / 2
    loin = max(C.sections(Q, 1, mi))
    ret = {"g": lambda x, y: (x, y), "d": lambda x, y: (-x, y), "b": lambda x, y: (y, x)}[sens]
    # le triangle : pointe au milieu des paumelles, base au bord opposé
    opp = max(p[0] for p in Q)
    haut, bas = _coin(Q, ax, opp, 1), _coin(Q, ax, opp, -1)
    traits.append(([ret(*bas), ret(ax, mi), ret(*haut)], "ouverture"))
    if t in (OSCILLO_G, OSCILLO_D):
        h2, b2 = _coin(_tourner(P, "b"), y0, y1, 1), _coin(_tourner(P, "b"), y0, y1, -1)
        traits.append(([(b2[1], b2[0]), ((x0 + x1) / 2, y0), (h2[1], h2[0])], "ouverture"))
    for y in (a + 0.15 * (c - a), c - 0.15 * (c - a)):         # paumelles à cheval sur le bord, côté dormant
        p, q = ret(ax - JEU - 0.012, y - 0.045), ret(ax + 0.006, y + 0.045)
        piece("paumelle", _bloc(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])), [], EP, EP + 0.012, cle)
    if not poignee:                       # croisée : une seule poignée, sur le vantail qui s'ouvre le premier
        return
    piece("poignee", _poignee(P, V, J, [(ret(loin - pm, mi), 0 if sens == "b" else 90)]), [], f, f + 0.03, cle)


def _plaque(centre, angle):
    """Platine de poignée, 130 x 22 mm, tournée de angle (degrés)."""
    a = math.radians(angle)
    u, v = (0.065 * math.cos(a), 0.065 * math.sin(a)), (-0.011 * math.sin(a), 0.011 * math.cos(a))
    q = [(centre[0] + i * u[0] + j * v[0], centre[1] + i * u[1] + j * v[1]) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return [C.segment(a, b) for a, b in zip(q, q[1:] + q[:1])]


def _poignee(P, V, J, bouts):
    """Platine posée tout entière sur le cadre de l'ouvrant V (points P, vitrage J). bouts : [(centre, angle)] par ordre de préférence, le premier qui
    convient ; sinon l'endroit du cadre le plus proche du premier bout où elle tient, couchée le long du cadre."""
    trous = [C.points(b) for b in J]

    def tient(centre, angle):
        K = [q for c in _plaque(centre, angle) for q in (c.pts[0], ((c.pts[0][0] + c.pts[1][0]) / 2, (c.pts[0][1] + c.pts[1][1]) / 2))]
        return all(C.dedans(q, P) and C.distance(q, P) > 0.002 and not any(C.dedans(q, t) for t in trous) for q in K)
    for c, a in bouts:
        if tient(c, a):
            return _plaque(c, a)
    (x, y), _a = bouts[0]
    L = [(math.hypot(p[0] - x, p[1] - y), p, math.degrees(math.atan2(t[1], t[0]))) for b in C.decaler(V, VANTAIL / 2) for c in b
         for p, t in ([(((c.pts[0][0] * (9 - i) + c.pts[1][0] * i) / 9, (c.pts[0][1] * (9 - i) + c.pts[1][1] * i) / 9), c.tan[0]) for i in range(10)] if c.droit
                      else zip(c.pts, c.tan))]
    for _d, p, a in sorted(L):
        if tient(p, a):
            return _plaque(p, a)
    return _plaque(*bouts[0])


def _coin(Q, ax, opp, s):
    """Point du bord le plus loin de l'axe et le plus haut (s = 1) ou le plus bas (s = -1) : bout du triangle d'ouverture."""
    l, h = opp - ax, max(p[1] for p in Q) - min(p[1] for p in Q)
    return max(Q, key=lambda p: (p[0] - ax) / l + s * p[1] / h)
