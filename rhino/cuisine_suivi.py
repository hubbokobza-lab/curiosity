# -*- coding: utf-8 -*-
"""Cuisine contre un mur : sa courbe a changé, que deviennent les meubles ? Calcul seul, sans Rhino (la pose est dans gdl_cuisine).

La règle, tronçon par tronçon (un tronçon = un mur entre deux angles) :
  - un module CHOISI garde sa largeur et son ordre : appareil, meuble épinglé, façade, élément ou dessus choisis (voir choisi) ;
    deux modules choisis qui se touchent restent collés ;
  - entre eux, les meubles bas de remplissage s'allongent ou se raccourcissent dans la même proportion que le mur, par pas de
    15 cm (60, au besoin 30, 45 ou 75) ; ce qui reste, moins de 30 cm, va à une fileuse en bout ;
  - un module choisi n'est jamais retiré : s'ils ne tiennent plus, la cuisine reste telle quelle (Refus) ;
  - un mur ajouté ou retiré : chaque module choisi va sur le mur le plus proche de l'endroit où il était, ou sur le suivant s'il
    n'y tient pas. Un mur neuf reçoit des meubles bas.
Le calcul part toujours de la cuisine telle que l'utilisateur l'a réglée (« départ »), pas de la dernière étape : allonger puis
raccourcir, ou annuler, rend exactement la cuisine d'avant."""
from __future__ import division, print_function, absolute_import
import copy
import math
import gdl_cuisine_plan as C

PAS, MINI, EPS = 0.15, 0.30, C.ARRONDI
PROFONDEUR = 3                         # départs gardés quand le nombre de murs change plusieurs fois


class Refus(Exception):
    """La cuisine ne tient pas sur cette courbe (message en français, avec la cause)."""


def choisi(m):
    """Module que la cuisine ne retire pas et ne retaille pas quand sa courbe change."""
    return not C.remplissage(m) or bool(m.get("decoupe"))


def _l(mods):
    return sum(float(m["l"]) for m in mods)


def _meubles(w):
    """(meubles bas d'une course de longueur w, reste) : des 60, puis 30 ou 45, ou le dernier élargi à 75."""
    n = int((w + EPS) // C.STANDARD)
    r = w - n * C.STANDARD
    out = [C.STANDARD] * n
    q = PAS * int((r + EPS) // PAS)
    if q >= MINI - EPS:
        out.append(q)
    elif q > 0 and out:
        out[-1] += q
    else:
        q = 0.0
    return [C.module("bas", x) for x in out], r - q


def _ajuster(w, cibles, place):
    """Longueurs w amenées au plus près de leurs cibles, par pas de 15 cm, sans dépasser la place : 0, ou 30 cm au moins."""
    w = list(w)
    while sum(w) > place + EPS:
        j = max([i for i in range(len(w)) if w[i] > 0], key=lambda i: (w[i] - cibles[i], i))
        w[j] = w[j] - PAS if w[j] - PAS >= MINI - EPS else 0.0
    while place - sum(w) >= PAS - EPS:
        libres = [i for i in range(len(w)) if cibles[i] > EPS and (w[i] > 0 or place - sum(w) >= MINI - EPS)]
        if not libres:
            break
        j = max(libres, key=lambda i: (cibles[i] - w[i], i))
        w[j] = w[j] + PAS if w[j] > 0 else MINI
    return w


def _assembler(courses, groupes, place):
    """courses[0], groupes[0], courses[1]… puis la fileuse."""
    out, reste = [], place
    for i, c in enumerate(courses):
        out += c
        reste -= _l(c)
        if i < len(groupes):
            out += groupes[i]
    if reste > 0.005:
        out.append(C.module("fileuse", reste))
    return out


def etirer(troncon, avant, apres):
    """Tronçon réglé pour une longueur libre `avant`, porté à `apres` (m). Lève Refus."""
    if abs(apres - avant) < EPS:
        return copy.deepcopy(troncon)
    fixes, courses = [], [[]]
    for m in copy.deepcopy(troncon):
        if choisi(m):
            fixes.append([m])
            courses.append([])
        elif m["type"] != "fileuse":
            courses[-1].append(m)
    tenu = sum(_l(g) for g in fixes)
    place = apres - tenu
    if place < -EPS and tenu - apres > max(0.0, tenu - avant) + EPS:      # il débordait déjà : pas pire qu'avant
        raise Refus(u"les modules choisis demandent %g cm, ce mur n'en laisse que %g" % (round(tenu * 100, 1), round(max(0.0, apres) * 100, 1)))
    place = max(0.0, place)
    longueurs = [_l(c) for c in courses]
    total = max(avant - tenu, sum(longueurs))
    if sum(longueurs) > EPS:
        cibles = [l * place / total for l in longueurs]
    else:                                  # que des modules choisis : les nouveaux meubles vont en bout
        cibles = [0.0] * (len(courses) - 1) + [place]
    w = []
    for l, c in zip(longueurs, cibles):    # une course qui bouge de moins de 15 cm garde ses meubles
        n = l + PAS * int(math.copysign(int((abs(c - l) + EPS) / PAS), c - l))
        w.append(n if n >= MINI - EPS or abs(n - l) < EPS else 0.0)
    w = _ajuster(w, cibles, place)
    neuves = [c if abs(x - l) < EPS else _meubles(x)[0] for c, x, l in zip(courses, w, longueurs)]
    return _assembler(neuves, fixes, place)


def _abscisse(p, a, d, l):
    s = max(0.0, min(l, (p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]))
    return s, math.hypot(p[0] - a[0] - d[0] * s, p[1] - a[1] - d[1] * s)


def reporter(disp, avant, apres, profondeur, cote_angle):
    """Le nombre de murs a changé. avant, apres : tracés dans le même repère (m). Lève Refus."""
    libres = C.libre(apres, profondeur, cote_angle)
    segs = C.segments(apres)
    place = [b - a for a, b in libres]
    murs = [[] for _s in segs]             # [(début voulu, rang d'origine, modules)]
    groupes = []
    for i, (t, (a, _b, _l1, d), (d0, _d1)) in enumerate(zip(disp["troncons"], C.segments(avant), C.libre(avant, profondeur, cote_angle))):
        x, colle = d0, False
        for m in copy.deepcopy(t):
            l = float(m["l"])
            if choisi(m):
                if colle:
                    groupes[-1][2].append(m)
                else:
                    groupes.append([a, d, [m], x])
                colle = True
            else:
                colle = False
            x += l
    for rang, (a, d, mods, x) in enumerate(groupes):
        l = _l(mods)
        c = (a[0] + d[0] * (x + l / 2.0), a[1] + d[1] * (x + l / 2.0))
        rep = []
        for j, (a2, _b2, l2, d2) in enumerate(segs):
            s, e = _abscisse(c, a2, d2, l2)
            rep.append((e + 0.5 * (1.0 - d[0] * d2[0] - d[1] * d2[1]), j, s))     # à distance égale, le mur de même sens
        for _e, j, s in sorted(rep):
            if sum(_l(g[2]) for g in murs[j]) + l <= place[j] + EPS:
                murs[j].append((s - libres[j][0] - l / 2.0, rang, mods))
                break
        else:
            raise Refus(u"les modules choisis ne tiennent plus sur ces murs (« %s » n'a pas de place)" % C.LIBELLE.get(mods[0]["type"], mods[0]["type"]))
    troncons = []
    for gs, L in zip(murs, place):
        gs.sort(key=lambda g: g[:2])
        p, x, vides = L - sum(_l(g[2]) for g in gs), 0.0, []
        for debut, _r, mods in gs:         # le vide devant chaque groupe, borné par la place
            vides.append(max(0.0, min(debut - x, p - sum(vides))))
            x += vides[-1] + _l(mods)
        vides.append(max(0.0, p - sum(vides)))
        w = [PAS * int((v + EPS) / PAS) for v in vides]
        w = _ajuster([v if v >= MINI - EPS else 0.0 for v in w], vides, p)
        troncons.append(_assembler([_meubles(v)[0] for v in w], [g[2] for g in gs], p))
    coins, natures = [], C.coins_du_trace(apres, profondeur, cote_angle)
    vieux = list(zip(sommets(avant), disp.get("coins") or []))
    for s, n in zip(sommets(apres), natures):
        pres = [c for q, c in vieux if math.hypot(q[0] - s[0], q[1] - s[1]) < 0.3]
        coins.append(copy.deepcopy(pres[0]) if pres else {"type": C.coin_neuf(n[0]), "src": "", "src_haut": ""})
    return troncons, coins


def sommets(pts):
    """Sommets qui portent un coin, dans l'ordre de C.coins_du_trace."""
    return list(pts[1:-1]) + ([pts[0]] if C.ferme(pts) else [])


def _genre(pts):
    return [len(pts), int(C.ferme(pts))]


def suivre(depart, disp, avant, apres, profondeur, cote_angle):
    """(disposition, départ) de la cuisine sur sa nouvelle courbe. disp, avant : la cuisine posée et son tracé ; apres : le nouveau
    tracé, dans le même repère (m, pièce à droite) ; depart : ce que le dernier appel a rendu, ou None si l'utilisateur a réglé la
    cuisine depuis. Lève Refus."""
    d = depart or {"trace": [list(p) for p in avant], "modules": copy.deepcopy(disp), "avant": None}
    e = d
    while e is not None and _genre(e["trace"]) != _genre(apres):
        e = e.get("avant")
    neuf = copy.deepcopy(disp)
    if e is None:                          # nombre de murs jamais vu : d'après la cuisine telle qu'elle est
        neuf["troncons"], neuf["coins"] = reporter(disp, avant, apres, profondeur, cote_angle)
        d = {"trace": [list(p) for p in apres], "modules": copy.deepcopy(neuf), "avant": d}
        q = d
        for _i in range(PROFONDEUR - 1):
            q = q.get("avant") or {}
        q["avant"] = None
    else:
        d, vu = e, e["modules"]
        vieux = C.libre(d["trace"], profondeur, cote_angle)
        neuf["troncons"] = []
        for i, (t, (a, b), (a2, b2)) in enumerate(zip(vu["troncons"], vieux, C.libre(apres, profondeur, cote_angle))):
            try:
                neuf["troncons"].append(etirer(t, b - a, b2 - a2))
            except Refus as ex:
                raise Refus(u"mur %d : %s" % (i + 1, ex))
        neuf["coins"] = copy.deepcopy(vu.get("coins") or [])
        for c, n0, n1 in zip(neuf["coins"], C.coins_du_trace(d["trace"], profondeur, cote_angle), C.coins_du_trace(apres, profondeur, cote_angle)):
            if n0[0] != n1[0] and not c.get("choisi"):      # l'angle a changé de nature : son meuble aussi
                c["type"] = C.coin_neuf(n1[0])
    neuf["signature"] = C.signature(apres)
    return neuf, d
