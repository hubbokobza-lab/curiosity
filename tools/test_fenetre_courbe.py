# -*- coding: utf-8 -*-
"""Outil Fenêtre d'après une courbe : largeur du cadre, compartiments, ce qui s'ouvre vraiment (chaque ouvrant est tourné pas à pas dans son
dormant), mur courbe, refus expliqués. Puis, avec le vrai RhinoCommon : volumes fermés et courbe relue sur un mur.

    python3 -B tools/test_fenetre_courbe.py        environ 40 s. Rend 0 : tout est bon ; 1 : une faute ; 2 : la partie Rhino n'a pas pu être vérifiée."""
from __future__ import division, print_function
import io
import json
import math
import multiprocessing
import os
import random
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(ROOT, "rhino"), ICI]
import fenetre_contour as C
import fenetre_formes as F
import fenetre_mur as M
import fenetre_plan as W
import hors_rhino

COURBES = [("rectangle", F.rectangle(1.2, 1.4)), ("large", F.rectangle(2.4, 1.4)), ("cintre", F.cintre(1.2, 1.6)), ("anse", F.anse(1.2, 1.45)),
           ("rond", F.rond(1.0)), ("ovale", F.ovale(1.3, 0.85)), ("carré arrondi", F.carre_arrondi(1.1, 1.1)),
           ("rectangle arrondi", F.rectangle_arrondi(0.95, 1.5, 0.32)), ("goutte", F.goutte(1.0, 1.4)), ("feuille", F.feuille(0.8, 1.5)),
           ("galet", F.galet(1.3, 1.1)), ("courbe libre", F.libre(1.4, 1.2)), ("contour à creux", F.creux(1.7, 1.7)), ("ogive", F.ogive(0.9, 1.7)),
           ("pente", F.trapeze(0.95, 1.6, 1.1)), ("triangle", F.triangle(1.6, 1.4)), ("L", F.en_l(1.8, 1.8, 0.7, 0.7))]
# ce que l'outil doit proposer de lui-même
ATTENDU = {"rectangle": ["battant_g", "battant_d"], "large": ["battant_g", "battant_d"] * 2, "cintre": ["battant_g", "battant_d"], "anse": ["battant_g", "battant_d"],
           "rond": ["pivot"], "ovale": ["pivot"], "carré arrondi": ["pivot"], "rectangle arrondi": ["battant_g"], "goutte": ["bascule"], "feuille": ["bascule"],
           "galet": ["pivot"], "courbe libre": ["battant_d"], "contour à creux": ["battant_d"], "ogive": ["battant_g"], "pente": ["battant_g"],
           "triangle": ["soufflet"], "L": ["battant_g", "battant_d"]}


def ecart(b, d):
    """Plus grand écart (mm) entre la largeur du cadre et d, hors des onglets d'un creux."""
    P, creux, pire = C.points(b), [p for p, a in C.pointes(b) if a > 180], 0.0
    for z in C.decaler(b, d):
        for p in C.points(z):
            if not any(math.hypot(p[0] - q[0], p[1] - q[1]) < 3 * d for q in creux):
                pire = max(pire, abs(C.distance(p, P) - d))
        if any(True for i, u, j, v in C.croisements(z) if i == j and 1.01 < abs(u - v) < len(z[i].pts) - 2.01):
            return 1e3
    return 1000 * pire


def touche(vide, t, axe):
    """De combien (mm) l'ouvrant entre dans son dormant quand on le tourne, pas à pas : contrôle indépendant du calcul de l'outil."""
    s = {W.BATTANT_G: "g", W.BATTANT_D: "d", W.SOUFFLET: "b", W.PIVOT: "g", W.BASCULE: "b"}[t]
    K, V = W._tourner(C.points(vide), s), W._tourner(C.points(C.decaler(vide, W.JEU)[0]), s)
    pivot = t in (W.PIVOT, W.BASCULE)
    x0 = axe if pivot else min(p[0] for p in V) - W.JEU / 2
    # profondeurs de l'ouvrant autour de l'axe, et du dormant
    D = [-W.EP_VANTAIL / 2, 0.0, W.EP_VANTAIL / 2] if pivot else [-W.FEUILLURE, 0.0]
    za, zb = (-W.EP / 2, W.EP / 2) if pivot else (-W.EP, 0.0)
    bas, haut = min(p[1] for p in V), max(p[1] for p in V)
    pire = 0.0
    for i in range(1, 160):                                # niveaux resserrés aux deux bouts : une pointe s'y joue
        y = bas + (haut - bas) * (0.5 - 0.5 * math.cos(math.pi * i / 160))
        S, T = C.sections(V, 1, y), C.sections(K, 1, y)
        for a, b in zip(S[::2], S[1::2]):
            if not pivot and b - a < W.POINTE + 0.01:      # chant abattu à la pointe
                continue
            for x in (a, b):
                u, v = next(((u, v) for u, v in zip(T[::2], T[1::2]) if u <= x <= v), (x, x))
                for d in D:
                    for q in range(1, 181):
                        r = math.radians(q / 2)
                        X, Z = (x - x0) * math.cos(r) - d * math.sin(r), (x - x0) * math.sin(r) + d * math.cos(r)
                        if za + 1e-9 < Z < zb - 1e-9 and (X + x0 - v > pire if x == b else u - X - x0 > pire):
                            pire = X + x0 - v if x == b else u - X - x0
    return 1000 * pire


def _pieces(nom, b, w, d):
    """Pour chaque découpage : la somme des morceaux fait le tout, les poignées sont sur leur cadre, « fixe » l'est."""
    f = []
    pleins = [p for p in w["pieces"] if p["role"] in ("montant", "traverse", "remplissage")]
    a = C.aire(b) - sum(C.aire(z) for z in C.decaler(b, 0.06)) + sum(C.aire(p["contour"]) for p in pleins) + sum(C.aire(q["boucle"]) for q in w["compartiments"])
    if abs(a - C.aire(b)) > 2e-4:
        f.append(u"%s, %s : %.1f cm2 manquent ou se recouvrent" % (nom, d, 1e4 * abs(a - C.aire(b))))
    if d == "fixe" and (any(q["retenu"] != W.FIXE for q in w["compartiments"]) or pleins):
        f.append(u"%s : fixe, sans découpage, mais découpé ou ouvrant" % nom)
    for p in w["pieces"]:
        if p["role"] == "poignee":
            o = next(q for q in w["pieces"] if q["role"] == "ouvrant" and q["compartiment"] == p["compartiment"])
            L = [u for c in p["contour"] for i in range(5) for u in [(c.pts[0][0] + (c.pts[1][0] - c.pts[0][0]) * i / 4, c.pts[0][1] + (c.pts[1][1] - c.pts[0][1]) * i / 4)]]
            if any(not C.dedans(u, C.points(o["contour"])) or any(C.dedans(u, C.points(t)) for t in o["trous"]) for u in L):
                f.append(u"%s, %s : poignée hors du cadre de l'ouvrant" % (nom, d))
    return f


def calcul():
    f = []
    for nom, b in COURBES:
        b = C.orienter(b)
        for d in (0.03, 0.06, 0.12, 0.2):
            e = ecart(b, d)
            if e > 0.15:
                f.append(u"%s, cadre de %.0f cm : %.2f mm d'écart" % (nom, 100 * d, e))
        for d in [q for q, _l in W.DECOUPAGES]:
            f += _pieces(nom, b, W.fenetre(b, {"decoupage": d}), d)
        w = W.fenetre(b)
        vu = [q["retenu"] for q in w["compartiments"] if q["retenu"] != W.FIXE]
        if nom != "large" and vu != ATTENDU[nom] or nom == "large" and len(vu) < 2:
            f.append(u"%s : %s au lieu de %s" % (nom, vu, ATTENDU[nom]))
        if any(q["retenu"] == W.FIXE and not q["raison"] for q in w["compartiments"]):
            f.append(u"%s : compartiment fixe sans raison" % nom)
        # les paumelles sont sur le dormant, pas sur un montant : rien entre elles et le bord
        bord = C.boite(b)
        for q in w["compartiments"]:
            k = C.boite(q["boucle"])
            if w["decoupage"] == "grille" and len(vu) == 2 and (q["retenu"] == W.BATTANT_G and k[0] - bord[0] > 0.1 or q["retenu"] == W.BATTANT_D and bord[2] - k[2] > 0.1):
                f.append(u"%s : paumelles au milieu" % nom)
        n = len([p for p in w["pieces"] if p["role"] == "poignee"])
        if vu == ["battant_g", "battant_d"] and n != 1:
            f.append(u"%s : %d poignées pour une croisée" % (nom, n))
    return f


def raccords():
    """Courbe lue dans Rhino : les tangentes des bouts peuvent être fausses d'un rien (vu le 30/12/2026, cintre refusé sur un mur courbe)."""
    f = []
    for nom, b in COURBES:
        b = C.orienter(b)
        for a in (-0.2, -0.01, 0.01, 0.2):
            u, v = math.cos(math.radians(a)), math.sin(math.radians(a))
            faux = [C.Cote(c.pts, [(t[0] * u - t[1] * v, t[0] * v + t[1] * u) if not c.droit and i == len(c.pts) - 1 else t for i, t in enumerate(c.tan)], c.droit, c.src)
                    for c in b]
            for d in (0.01, 0.06):
                x, y = [sum(C.aire(z) for z in C.decaler(q, d)) for q in (b, faux)]
                if abs(x - y) > 2e-4:
                    f.append(u"%s, tangente fausse de %.2f degrés : cadre de %.0f cm perdu (%.4f au lieu de %.4f m2)" % (nom, a, 100 * d, y, x))
    return f


def ouvertures(courbes=COURBES):
    """Ce que l'outil permet ne touche pas ; ce qu'il refuse parce que cela touche, touche."""
    f, permis, refuses = [], 0, 0
    for nom, b in courbes:
        for z in C.decaler(C.orienter(b), 0.06):
            P, axes = W.possibles(z)
            for t in (W.BATTANT_G, W.BATTANT_D, W.SOUFFLET, W.PIVOT, W.BASCULE):
                if P[t] is None:
                    permis += 1
                    e = touche(z, t, axes.get(t))
                    if e > 0.35 + (1000 * axes[t, "delarder"] + 0.65 if axes.get((t, "delarder")) else 0):      # signalé à l'utilisateur
                        f.append(u"%s, %s : permis, mais touche le dormant de %.1f mm" % (nom, t, e))
                elif u"accrocherait" in P[t]:
                    refuses += 1
                    if touche(z, t, axes.get(t)) < 0.2:
                        f.append(u"%s, %s : refusé (%s), mais ne touche rien" % (nom, t, P[t]))
    return f, permis, refuses


def hasard(graine=7, n=15):
    """Courbes au hasard, certaines très découpées : une fenêtre juste, ou un refus en clair ; jamais d'erreur."""
    f, g, refus = [], random.Random(graine), 0
    for i in range(n):
        coef = [(k, g.uniform(-1, 1) * a, g.uniform(-1, 1) * a) for k, a in ((2, 0.22), (3, 0.20), (4, 0.15), (5, 0.12), (7, 0.06))]
        b = C.orienter(F._libre(g.uniform(0.4, 2.6), g.uniform(0.4, 2.2), coef))
        for reg in ({}, {"decoupage": "grille", "vantaux": g.choice((2, 3)), "traverses": "0,9"}, {"cadre": g.uniform(0.03, 0.15), "decoupage": "inscrit"}, {"decoupage": "inscrit_court"}):
            try:
                w = W.fenetre(b, reg)
                for p in w["pieces"]:
                    if C.aire(p["contour"]) <= 0:
                        f.append(u"courbe au hasard %d : pièce retournée (%s)" % (i, p["role"]))
                e = ecart(b, dict(W.DEFAUTS, **reg)["cadre"])
                if e > 0.3:
                    f.append(u"courbe au hasard %d : cadre faux de %.2f mm" % (i, e))
            except W.Refus:
                refus += 1
            except Exception as ex:
                f.append(u"courbe au hasard %d, %s : %s %s" % (i, reg, type(ex).__name__, ex))
    return f, refus


def refus():
    f = []
    s = C.segment
    for nom, b in ((u"minuscule", F.rond(0.1)), (u"fine", F.rectangle(0.1, 1.5)),
                   (u"en huit", [s((0, 0), (1, 1)), s((1, 1), (1, 0)), s((1, 0), (0, 1)), s((0, 1), (0, 0))]),
                   (u"ouverte", [s((0, 0), (1, 0)), s((1, 0), (1, 1)), s((1, 1), (0.2, 0.3))])):
        try:
            W.fenetre(b)
            f.append(u"courbe %s acceptée" % nom)
        except W.Refus:
            pass
    return f


def murs():
    f = []
    g = M.Guide("arc 6")
    P = [(6 * math.sin(a / 100), 6 * math.cos(a / 100) - 6) for a in range(-20, 21)]
    h = M.Guide(C.coder([C.Cote(P, [(math.cos(a / 100), -math.sin(a / 100)) for a in range(-20, 21)])]))
    for t in (-1.0, -0.3, 0.0, 0.7, 1.1):
        if math.hypot(g.en(t)[0][0] - h.en(t)[0][0], g.en(t)[0][1] - h.en(t)[0][1]) > 1e-5 or abs(h.projeter(*g.en(t)[0]) - t) > 1e-5:
            f.append(u"guide libre différent de l'arc en %s" % t)
    for forme, (l, haut) in M.TAILLES.items():
        for R in (6.0, -6.0, 2.0):
            for percement in ("axe", "normal"):
                r = M.normaliser({"forme": forme, "l": l, "h": haut, "guide": "arc %s" % R, "percement": percement, "mur": 0.25})
                q = M.calculer(r)
                a, za, zb = M.baie(r, q)
                g = q["guide"]
                x = C.boite(q["fenetre"]["contour"])
                for s in (-l / 2, l / 2):
                    # le châssis tient dans la baie, sur toute son épaisseur
                    for z in (r["retrait"], r["retrait"] + W.EP):
                        libre = abs(g.en(s)[0][0] if percement == "axe" else g.au_plan(s, -z))
                        if max(-x[0], x[2]) > libre + 1e-5:
                            f.append(u"%s, rayon %s, %s : châssis plus large que la baie de %.1f mm" % (forme, R, percement, 1000 * (max(-x[0], x[2]) - libre)))
                    if not q["baie_suit"] and not (zb > g.en(s)[0][1] and za < g.en(s)[0][1] - 0.25):
                        f.append(u"%s, rayon %s : la baie ne traverse pas le mur au bord" % (forme, R))
    r = M.normaliser({"forme": "rond", "l": 1.0, "guide": "arc 6", "chassis": "suit"})
    if any(q["retenu"] != W.FIXE for q in M.calculer(r)["fenetre"]["compartiments"]):
        f.append(u"un châssis cintré s'ouvre")
    r = M.normaliser({"forme": "rectangle", "l": 2.0, "guide": "arc 1.6", "mur": 0.2})
    if not any(u"plus que son épaisseur" in c for c in M.calculer(r)["constats"]):
        f.append(u"écart entre châssis plan et mur non signalé")
    return f


def retournees():
    """« Retourner » : la baie ne bouge pas, la menuiserie reste dans la même tranche du mur, la poignée passe de l'autre côté."""
    f, n = [], 0
    cas = [({"forme": x, "l": l, "h": h}, x) for x, (l, h) in sorted(M.TAILLES.items())] + \
          [({"forme": "courbe", "contour": C.coder(C.orienter(b))}, nom) for nom, b in COURBES]
    aire = lambda b: sum(C.aire(q) for q in b)
    for base, nom in cas:
        for guide, chassis, percement in (("", "plane", "axe"), ("arc 8", "plane", "axe"), ("arc -8", "plane", "normal"), ("arc 8", "suit", "normal")):
            r = M.normaliser(dict(base, guide=guide, chassis=chassis, percement=percement, mur=0.30, retrait=0.08))
            nom_ = u"%s, %s %s, retournée" % (nom, guide or "droit", chassis)
            try:
                a = M.calculer(r)
            except W.Refus:
                continue
            try:
                t = M.calculer(dict(r, retourne=True))
            except W.Refus as ex:
                f.append(u"%s : refusée (%s)" % (nom_, ex))
                continue
            n += 1
            P, Q = C.points(M.baie(r, a, -0.9)[0]), C.points(M.baie(dict(r, retourne=True), t, -0.9)[0])
            if max([C.distance(p, Q) for p in P[::5]] + [C.distance(p, P) for p in Q[::5]]) > 1e-5 or M.baie(r, a)[1:] != M.baie(dict(r, retourne=True), t)[1:]:
                f.append(u"%s : la baie a bougé" % nom_)
            for x in (a, t):
                d = x["pieces"][0]
                if d["role"] != "dormant" or abs(d["z0"]) > 1e-9 or abs(d["z1"] - W.EP) > 1e-9 or max(C.distance(p, P if not guide else C.points(d["contour"])) for p in C.points(d["contour"])[::5]) > 1e-4:
                    f.append(u"%s : le dormant a bougé" % nom_)
            for x, dehors in ((a, False), (t, True)):
                for p in x["pieces"]:
                    if p["role"] == "poignee" and (p["z1"] <= 0 if not dehors else p["z0"] >= W.EP) or p["role"] == "poignee" and dehors != (p["z0"] < 0):
                        f.append(u"%s : poignée du mauvais côté" % nom_)
                    if aire([p["contour"]]) <= 0:
                        f.append(u"%s : %s à l'envers" % (nom_, p["role"]))
            sortes = [sorted(q["retenu"].replace("_g", "").replace("_d", "") for q in x["fenetre"]["compartiments"]) for x in (a, t)]
            if sortes[0] != sortes[1]:
                f.append(u"%s : autres ouvrants, %s puis %s" % (nom_, sortes[0], sortes[1]))
            c = M.coupe(dict(r, retourne=True))
            if len(c["mur"]) < 2 or not c["pieces"]:
                f.append(u"%s : plan vide" % nom_)
    # deux battants dont on a choisi le gauche oscillo-battant : après demi-tour, c'est toujours le même, et deux demi-tours ne changent rien
    r = M.normaliser({"forme": "rectangle", "l": 1.8, "h": 1.4, "decoupage": "grille", "vantaux": 3, "montants_fixes": True, "choix": {"0.0": W.OSCILLO_G, "1.0": W.SOUFFLET}})
    t = dict(r, retourne=True)
    t["choix"] = M.retourner_choix(r, t)
    if t["choix"] != {"2.0": W.OSCILLO_D, "1.0": W.SOUFFLET} or M.retourner_choix(t, r) != r["choix"]:
        f.append(u"choix des ouvrants perdus en retournant : %s" % t["choix"])
    if n < 60:
        f.append(u"seulement %d fenêtres retournées" % n)
    return f


def bavettes():
    """Posée sur un bas horizontal seulement, du côté de la rue, pente vers le dehors, sans toucher au mur ni monter devant l'ouvrant."""
    f = []
    attendu = {"rectangle": 1, "cintre": 1, "anse": 1, "rond": 0, "carre_arrondi": 0, "goutte": 0, "feuille": 0}
    for forme, (l, h) in sorted(M.TAILLES.items()):
        for guide, chassis, percement in (("", "plane", "axe"), ("arc 6", "plane", "axe"), ("arc 6", "plane", "normal"), ("arc -6", "suit", "normal"), ("arc -8", "plane", "axe")):
            for retourne in (False, True):
                reg = M.normaliser({"forme": forme, "l": l, "h": h, "guide": guide, "chassis": chassis, "percement": percement, "mur": 0.30, "retrait": 0.10, "retourne": retourne})
                nom = u"bavette, %s, mur %s, %s, %s%s" % (forme, guide or "droit", chassis, percement, u", retournée" if retourne else u"")
                try:
                    r = M.calculer(reg)
                except W.Refus:
                    continue
                B = r["bavette"]
                if bool(B) != bool(attendu[forme]):
                    f.append(u"%s : %d pièce(s)" % (nom, len(B)))
                if not B:
                    continue
                if min(C.aire(c) for c, _a, _b in B) <= 0:
                    f.append(u"%s : pièce à l'envers" % nom)
                x0, y0, x1, y1 = C.boite(B[0][0])
                rue, piece = (y0, y1) if retourne else (y1, y0)
                facade = reg["retrait"] - reg["mur"] if retourne else reg["retrait"]
                if not guide and (abs(abs(rue - facade) - reg["debord"]) > 1e-6 or abs((x1 - x0) - (l if forme != "anse" else x1 - x0)) > 1e-6):
                    f.append(u"%s : débord ou longueur faux" % nom)
                if r["pente"](rue) >= r["pente"](piece) or r["pente"](piece) + M.TOLE > reg["cadre"]:
                    f.append(u"%s : pente vers la pièce, ou tôle devant l'ouvrant" % nom)
                if not guide and r["pente"](facade) < -1e-9:
                    f.append(u"%s : entre dans le mur" % nom)
    sans = [M.normaliser({"forme": "rectangle", "bavette": False}), M.normaliser({"forme": "rectangle", "au_sol": True})]
    if any(M.calculer(r)["bavette"] for r in sans):
        f.append(u"bavette : posée malgré « non », ou sur une porte")
    libre = C.polygone([(0, 0), (1.2, 0), (1.5, 1), (0.4, 1.4)]) if hasattr(C, "polygone") else [C.segment(a, b) for a, b in (((0, 0), (1.2, 0)), ((1.2, 0), (1.5, 1)), ((1.5, 1), (.4, 1.4)), ((.4, 1.4), (0, 0)))]
    if not M.calculer(M.normaliser({"forme": "courbe", "contour": C.coder(C.orienter(libre)), "mur": 0.3}))["bavette"]:
        f.append(u"bavette : absente d'un contour libre à base plate")
    return f


AUTOUR = {"angle_int": 30.0, "angle_ext": 15.0, "encadrement": "deux", "mat_paroi_int": "enduit", "mat_paroi_ext": "pierre", "imposte": 0.4, "allege_vitree": 0.4,
          "mat_cadre": "chene", "mat_dehors": "libre", "mur": 0.35, "retrait": 0.12}
CREUX = {"angle_int": 0.0, "angle_ext": 0.0, "allege_vitree": 0.0, "enc_largeur": 0.02}      # tout ce que « contour à creux » accepte


def _tout(nom, b, **k):
    """Réglages d'une courbe d'essai avec toutes les nouveautés à la fois."""
    return dict(AUTOUR, forme="courbe", contour=C.coder(C.orienter(b)), **dict(CREUX if nom == u"contour à creux" else {}, **k))


def _dans_la_tole(r, P):
    """Profondeur (m) dont les points P du bloc entrent dans la bavette."""
    pire, T = 0.0, [(C.points(c), h0, h1) for c, h0, h1 in r["bavette"]]
    B_ = [(min(p[0] for p in Q), max(p[0] for p in Q), min(p[1] for p in Q), max(p[1] for p in Q)) for Q, _a, _b in T]
    for x, y, z in P:
        for (Q, h0, h1), b in zip(T, B_):
            h = z - r["pente"](y)
            if b[0] < x < b[1] and b[2] < y < b[3] and h0 < h < h1 and C.dedans((x, y), Q):
                pire = max(pire, min(C.distance((x, y), Q), h - h0, h1 - h))
    return pire


def appuis():
    """L'encadrement extérieur fait tout le tour d'un bas sans bavette ; avec une bavette, il la touche sans la traverser."""
    f, vus = [], {True: 0, False: 0}
    for nom, b in COURBES:
        for guide, chassis, percement in (("", "plane", "axe"), ("arc 6", "plane", "axe"), ("arc 6", "plane", "normal"), ("arc 6", "suit", "normal"), ("arc -6", "plane", "axe"), ("arc -6", "suit", "normal")):
            for v in ({}, {"retourne": True}, {"angle_ext": 15.0}, {"bavette": False}, {"allege_vitree": 0.3}):
                reg = M.normaliser(dict({"forme": "courbe", "contour": C.coder(C.orienter(b)), "guide": guide, "chassis": chassis, "percement": percement, "mur": 0.35, "retrait": 0.12,
                                         "encadrement": "ext", "enc_largeur": 0.04, "enc_saillie": 0.03}, **v))
                nom_ = u"%s %s %s %s %s" % (nom, guide or "droit", chassis, percement, v)
                try:
                    r = M.calculer(reg)
                except W.Refus:
                    continue
                L = [p["rives"] for p in r["barres"] if p["role"] == "encadrement"]
                vus[bool(r["bavette"])] += 1
                bas = C.boite(M.hors_tout(reg))[1]
                if not r["bavette"]:
                    if min(p[2] for R in L for p in R[1]) > bas - reg["enc_largeur"] + 2e-3 and not reg["angle_ext"]:
                        f.append(u"%s : l'encadrement ne couvre pas le bas" % nom_)
                    if max(math.sqrt(sum((x - y) ** 2 for x, y in zip(A[0][-1], B_[0][0]))) for A, B_ in zip(L, L[1:] + L[:1])) > 2e-3:
                        f.append(u"%s : encadrement interrompu" % nom_)
                    continue
                P = []
                for R in L:
                    n = len(R[0]) - 1
                    for i in range(n):
                        if min(q[i + k][2] for q in R for k in (0, 1)) > bas + 0.06:
                            continue
                        m = 60 if n == 1 else 4
                        for k in range(m + 1):
                            q = [[a + (c - a) * k / m for a, c in zip(e[i], e[i + 1])] for e in R]
                            for u in (0.0, 0.02, 0.05, 0.1, 0.5):
                                for w in (0.02, 0.3, 0.6, 0.98):
                                    P.append([(1 - w) * ((1 - u) * a + u * b_) + w * ((1 - u) * d + u * c) for a, b_, c, d in zip(*q)])
                e = _dans_la_tole(r, P)
                if e > 3e-4:
                    f.append(u"%s : encadrement et bavette se traversent de %.1f mm" % (nom_, 1000 * e))
    if min(vus.values()) < 50:
        f.append(u"trop peu de cas avec et sans bavette : %s" % vus)
    return f


def autour():
    """Imposte, allège vitrée, embrasure, encadrement, parois, bois : sur toutes les courbes, sans ouvrir Rhino."""
    import fenetre_baie as B
    f, n = [], 0
    neutre = M.calculer(M.normaliser({}))
    if neutre["barres"] or neutre["faces"] or any("axe" in p for p in neutre["pieces"]) or C.points(neutre["baie"]) != C.points(M.contour(M.normaliser({}))):
        f.append(u"une fenêtre sans nouveauté a changé")
    for nom, b in COURBES:
        for guide, chassis, retourne in (("", "plane", False), ("", "plane", True), ("arc 6", "plane", False), ("arc 6", "suit", True), ("arc -8", "plane", False)):
            reg = M.normaliser(_tout(nom, b, guide=guide, chassis=chassis, retourne=retourne))
            nom_ = u"%s %s %s%s, tout à la fois" % (nom, guide or "droit", chassis, u", retournée" if retourne else u"")
            try:
                r = M.calculer(reg)
            except W.Refus as ex:
                f.append(u"%s : refusée (%s)" % (nom_, ex))
                continue
            n += 1
            x0, y0, x1, y1 = C.boite(M.contour(reg))
            X0, Y0, X1, Y1 = C.boite(M.hors_tout(reg))
            if max(abs(X0 - x0), abs(X1 - x1), abs(Y0 - y0 + reg["allege_vitree"]), abs(Y1 - y1 - reg["imposte"])) > 1e-4:
                f.append(u"%s : la baie n'est pas agrandie d'autant" % nom_)
            w = r["fenetre"]
            aires = [C.aire(p["contour"]) for p in w["pieces"] if p["role"] == "dormant"]
            if abs(sum(aires) - C.aire(w["contour"])) > 2e-4:
                f.append(u"%s : fenêtre, imposte et allège se chevauchent ou laissent un vide de %.1f cm2" % (nom_, 1e4 * (sum(aires) - C.aire(w["contour"]))))
            vides = B.panneaux(M.contour(reg), reg["cadre"], reg["imposte"], reg["allege_vitree"])[1]
            if any(C.dedans(p, C.points(v)) for L in vides.values() for v in L for p in C.points(M.contour(reg))):
                f.append(u"%s : la fenêtre perce le vitrage de l'imposte ou de l'allège" % nom_)
            if [p for p in r["pieces"] if p.get("matiere") == "mat_cadre" and not p.get("axe")]:
                f.append(u"%s : bois sans fil" % nom_)
            if not guide and nom != u"contour à creux":          # largeur au nu du mur, de chaque côté
                for avant in (True, False):
                    prof = reg["retrait"] if avant else reg["mur"] - reg["retrait"] - W.EP
                    a = reg["angle_ext"] if avant != retourne else reg["angle_int"]
                    q = [p[0] for L in r["faces"][avant] for p in L]
                    if nom in ("rectangle", "large", "cintre", "rond", "ovale", "galet") and abs(max(q) - x1 - prof * math.tan(math.radians(a))) > 2e-3:
                        f.append(u"%s : embrasure de %.1f mm au lieu de %.1f" % (nom_, 1000 * (max(q) - x1), 1000 * prof * math.tan(math.radians(a))))
            for p in r["barres"]:
                if len(set(len(q) for q in p["rives"])) != 1 or len(p["rives"]) != 4:
                    f.append(u"%s : %s sans correspondance" % (nom_, p["role"]))
            if not any(p["role"] == "encadrement" and p["exterieur"] for p in r["barres"]) or not any(p["role"] == "encadrement" and not p["exterieur"] for p in r["barres"]):
                f.append(u"%s : encadrement absent d'un côté" % nom_)
    for v, mot in (({"imposte": 0.05}, u"imposte"), ({"allege_vitree": 0.05}, u"allège"), (dict(forme="courbe", contour=C.coder(C.orienter(dict(COURBES)[u"contour à creux"])), angle_int=40.0, mur=0.4), u"")):
        try:
            M.calculer(M.normaliser(v))
            f.append(u"accepté à tort : %s" % sorted(v))
        except W.Refus as ex:
            if len(u"%s" % ex) < 25 or mot not in u"%s" % ex:
                f.append(u"refus sans raison claire : %s" % ex)
    if not any(u"sécurité" in c for c in M.calculer(M.normaliser({"allege_vitree": 0.9, "au_sol": True}))["constats"]):
        f.append(u"allège vitrée jusqu'au sol : rien sur la chute ni sur le vitrage de sécurité")
    return f


def lancer_rhino():
    """Lance la vérification avec le vrai RhinoCommon, en quatre parts à la fois ; None s'il n'est pas là."""
    if hors_rhino.manque():
        return None
    hors_rhino.construire()
    ellipse = C.coder([C.fonction(lambda t: (5 * math.sin(t), 2.5 * math.cos(t) - 2.5), -0.4, 0.4)])
    E = []
    for forme, (l, h) in sorted(M.TAILLES.items()):
        for guide, chassis, percement in (("", "plane", "axe"), ("arc 6", "plane", "axe"), ("arc 6", "plane", "normal"), ("arc 6", "suit", "normal"), (ellipse, "suit", "normal")):
            E.append({"nom": u"%s, mur %s, %s, %s" % (forme, guide[:5] or "droit", chassis, percement),
                      "reglages": {"forme": forme, "l": l, "h": h, "guide": guide, "chassis": chassis, "percement": percement, "mur": 0.25}})
    for forme, (l, h) in sorted(M.TAILLES.items()):
        for guide, chassis in (("", "plane"), ("arc 6", "suit")):
            E.append({"nom": u"%s, mur %s, retournée" % (forme, guide or "droit"),
                      "reglages": {"forme": forme, "l": l, "h": h, "guide": guide, "chassis": chassis, "percement": "normal" if guide else "axe", "mur": 0.25, "retourne": True}})
    for nom, b in COURBES:
        E.append({"nom": nom, "reglages": {"forme": "courbe", "contour": C.coder(C.deplacer(C.orienter(b), 0, 0)), "mur": 0.3}})
    for nom, b in COURBES:
        for guide, chassis, retourne in (("", "plane", False), ("arc 6", "plane", True), ("arc -6", "plane", False), ("arc 6", "suit", False)):
            v = {"encadrement": "ext"} if guide == "arc -6" else {}
            E.append({"nom": u"%s, mur %s, %s, tout à la fois" % (nom, guide or "droit", chassis), "reglages": _tout(nom, b, guide=guide, chassis=chassis, retourne=retourne, **v)})
    # trou évasé d'un mur droit : ses dimensions exactes, un tronc de pyramide de chaque côté du châssis
    E.append({"nom": u"trou évasé", "reglages": dict(AUTOUR, l=1.2, h=1.4, appui_plat=False)})
    R = [{"forme": forme, "taille": M.TAILLES[forme], "mur": 0.25, "rayon": r} for forme in ("rectangle", "goutte", "rond", "cintre") for r in (0, 6, -6)]
    d, L = tempfile.mkdtemp(), []
    for i in range(4):
        e, s = os.path.join(d, "e%d.json" % i), os.path.join(d, "s%d.json" % i)
        with io.open(e, "w", encoding="utf-8") as f:
            f.write(u"" + json.dumps({"fenetres": E[i::4], "relues": R[i::4], "suivi": i == 0}))
        L.append((s, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "fenetre_courbe.py"), ROOT, e, s],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT)))
    return L


def relever(L):
    """(fautes, nombre de vérifications) de la partie Rhino, une fois finie."""
    if L is None:
        return None
    f, n = [], 0
    for s, p in L:
        dit = p.communicate()[0].decode("utf-8", "replace")
        if not os.path.exists(s) or not os.path.getsize(s):
            return [u"la partie Rhino s'est arrêtée : %s" % dit[-900:]], 0
        with io.open(s, encoding="utf-8") as g:
            r = json.loads(g.read())
        for q in r["fenetres"]:
            n += 1
            if q.get("refus"):
                f.append(u"%s : refusée (%s)" % (q["nom"], q["refus"]))
                continue
            ouverts = [p_["role"] for p_ in q["pieces"] if not p_["bon"]]
            if ouverts or len(q["pieces"]) != q["attendues"]:
                f.append(u"%s : %d pièces sur %d, ouvertes : %s" % (q["nom"], len(q["pieces"]), q["attendues"], ouverts))
            if q["trou"] != [True]:
                f.append(u"%s : volume de la baie ouvert ou absent" % q["nom"])
            if [p_ for p_ in q["pieces"] if p_["envers"]]:
                f.append(u"%s : pièces à l'envers : %s" % (q["nom"], sorted(set(p_["role"] for p_ in q["pieces"] if p_["envers"]))))
            if q["axes"] != [True, 0]:
                f.append(u"%s : pièces de bois sans fil %s" % (q["nom"], q["axes"]))
            if q["nom"] == u"trou évasé":
                k = [math.tan(math.radians(a)) * (d_ + M.RECOUVRE) for d_, a in ((0.12, 15.0), (0.35 - 0.12 - W.EP, 30.0))]
                bon = [-0.6 - max(k), 0.12 - 0.35 - M.RECOUVRE, -0.4 - max(k), 0.6 + max(k), 0.12 + M.RECOUVRE, 1.8 + max(k)]
                if max(abs(x - y) for x, y in zip(q["boite_trou"], bon)) > 1e-4:
                    f.append(u"trou évasé : %s au lieu de %s" % (q["boite_trou"], bon))
            if q["cadre"] > 0.15:
                f.append(u"%s : cadre faux de %.2f mm" % (q["nom"], q["cadre"]))
        for q in r.get("suivi", []):
            n += 1
            for vu, bon in ((q["avant"], [1, 1.0, 1.0, 0.3, 2.0, 0.1, 1.0]), (q["apres"], [1, 0.8, 1.2, 0.3, 2.2, 0.1, 0.9])):
                if q["refus"] or q["refaits"] != 1 or max(abs(a - b) for a, b in zip(vu, bon)) > 5e-4:
                    f.append(u"courbe changée : %s au lieu de %s %s" % (vu, bon, q["refus"]))
        for q in r["relues"]:
            n += 1
            if max(q["ecart"], q["retour"], q["origine"]) > 0.3 or q["pointes"] != q["attendues"] or q["mur"] != 0.25:
                f.append(u"courbe relue sur un mur (%s) : %s" % (q["guide"] or "droit", q))
    return f, n


def main():
    part = lancer_rhino()                      # tourne pendant le calcul
    p = multiprocessing.Pool(4)
    H, O, M_ = [p.apply_async(hasard, (g,)) for g in (7, 8, 9, 10)], [p.apply_async(ouvertures, (COURBES[i::3],)) for i in range(3)], p.apply_async(murs)
    A, B_ = p.apply_async(autour), p.apply_async(appuis)
    fautes = calcul() + bavettes() + retournees() + raccords() + refus() + M_.get() + A.get() + B_.get()
    H, O = [h.get() for h in H], [o.get() for o in O]
    p.close()
    fautes += sum([x[0] for x in H + O], [])
    permis, refuses, non = sum(o[1] for o in O), sum(o[2] for o in O), sum(h[1] for h in H)
    r = relever(part)
    if r is not None:
        fautes += r[0]
    for x in fautes:
        print(u"NON " + x)
    print(u"Fenêtre d'après une courbe : %d courbes, %d ouvrants tournés sans toucher, %d refus fondés, 240 fenêtres au hasard (%d refusées)." % (
        len(COURBES), permis, refuses, non))
    print(u"Avec RhinoCommon : %s." % (u"%d vérifications" % r[1] if r is not None else u"NON VÉRIFIÉ, introuvable sur ce poste : " + hors_rhino.manque()))
    print(u"%d faute(s)." % len(fautes))
    return False if fautes else None if r is None else True


if __name__ == "__main__":
    fait = main()
    sys.exit(2 if fait is None else 0 if fait else 1)      # 2 : une partie n'a pas été vérifiée
