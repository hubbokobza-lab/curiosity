# -*- coding: utf-8 -*-
"""Outil Fenêtre, petits bois et guillotine : une fenêtre sans ces réglages ressort identique à celle de la 0.5.8 ; les barres restent dans leur vitrage, ne se recouvrent pas,
ne laissent aucun éclat, s'alignent d'un vantail à l'autre et tiennent dans l'épaisseur du châssis ; les châssis d'une guillotine ne touchent rien, fermés, à demi et
tout ouverts, et ne laissent pas voir le jour ; ce qui ne peut pas coulisser est refusé avec sa raison ; volumes fermés avec le vrai RhinoCommon.

    python3 -B tools/test_fenetre_carreaux.py        (1 min ; rend 2 sans Rhino 9)"""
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

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)
sys.path[:0] = [os.path.join(ROOT, "rhino"), ICI]
import fenetre_contour as C
import fenetre_mur as M
import fenetre_petits_bois as PB
import fenetre_plan as W
import fenetre_reference
import hors_rhino
from test_fenetre_courbe import COURBES

PAS = 0.005


def formes():
    return [(f, {"forme": f, "l": l, "h": h, "mur": 0.35}) for f, (l, h) in sorted(M.TAILLES.items())] + [(n, {"forme": "courbe", "contour": C.coder(C.orienter(b)), "mur": 0.35}) for n, b in COURBES]


def trame(contours, boite):
    """Combien de contours couvrent chaque point d'une trame de 5 mm : {(i, j): nombre}."""
    x0, y0, _x1, y1 = boite
    out = {}
    for c in contours:
        P = C.points(c)
        b = C.boite(c)
        for j in range(int((b[1] - y0) / PAS), int((b[3] - y0) / PAS) + 1):
            S = C.sections(P, 1, y0 + (j + 0.5) * PAS + 1e-7)
            for a, z in zip(S[::2], S[1::2]):
                for i in range(int((a - x0) / PAS + 0.5), int((z - x0) / PAS + 0.5)):
                    out[i, j] = out.get((i, j), 0) + 1
    return out


def morceaux(points):
    """Parties d'un seul tenant d'un ensemble de points de la trame."""
    reste, out = set(points), []
    while reste:
        L = [reste.pop()]
        for i, j in L:
            for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if q in reste:
                    reste.discard(q)
                    L.append(q)
        out.append(L)
    return out


def epais(L):
    """Vrai si un carré de 20 mm tient dans ce morceau."""
    K, n = set(L), int(0.020 / PAS)
    return any(all((i + a, j + b) in K for a in range(n) for b in range(n)) for i, j in L)


def verifier(nom, v):
    """(fautes, barres, carreaux) d'une fenêtre à petits bois."""
    try:
        r = M.calculer(M.normaliser(v))
    except W.Refus as ex:
        return ([u"%s : refusée avec des petits bois seulement (%s)" % (nom, ex)] if not _refusee(v) else []), 0, 0
    P, f, nb, nc = r["fenetre"]["pieces"], [], 0, 0
    for g in [p for p in P if p["role"] == "vitrage"]:
        J = C.decaler(g["contour"], W.PARCLOSE)
        ici = [p for p in P if p["role"] == "petit_bois" and p["compartiment"] == g["compartiment"] and p.get("chassis") == g.get("chassis") and C.dedans(C.points(p["contour"])[0], C.points(g["contour"]))]
        rue, piece = [[p for p in ici if p["rue"] is k] for k in (True, False)]
        if sorted(C.boite(p["contour"]) for p in rue) != sorted(C.boite(p["contour"]) for p in piece):
            f.append(nom + u" : les deux faces du vitrage n'ont pas les mêmes barres")
        if not rue:
            continue
        nb += len(rue)
        bords = [C.points(b) for b in J]
        for p in rue:
            if any(not any(C.dedans(q, b) or C.distance(q, b) < 1e-5 for b in bords) for q in C.points(p["contour"])):
                f.append(nom + u" : une barre sort du vitrage")
        cadre = [p for p in P if p["role"] == ("ouvrant" if [1 for p in P if p["role"] == "ouvrant" and p["compartiment"] == g["compartiment"]] else "dormant")
                 and p["compartiment"] in (g["compartiment"], None) and p.get("chassis") == g.get("chassis")][:1]
        for q in ici:
            if cadre and (q["z0"] < cadre[0]["z0"] - 1e-9 or q["z1"] > cadre[0]["z1"] + 1e-9) or not (q["z1"] <= g["z0"] + 1e-9 or q["z0"] >= g["z1"] - 1e-9) or q["z1"] - q["z0"] < 0.004:
                f.append(nom + u" : une barre traverse le verre ou dépasse de son châssis")
        T, B = trame(J, C.boite(g["contour"])), trame([p["contour"] for p in rue], C.boite(g["contour"]))
        if max(B.values()) > 1:
            f.append(nom + u" : deux barres se recouvrent")
        L = morceaux([q for q in T if q not in B])
        L = [q for q in L if len(q) > 12]                       # au pas de la trame, un bord en biais laisse des points isolés
        nc += len(L)
        for q in L:
            if not epais(q):
                f.append(nom + u" : un éclat de carreau de %d cm2" % (len(q) * PAS * PAS * 1e4))
    return f, nb, nc


def _refusee(v):
    try:
        M.calculer(M.normaliser(dict((k, x) for k, x in v.items() if k not in ("colonnes", "rangs", "placement", "rangs_suite"))))
        return False
    except W.Refus:
        return True


def une(cas):
    nom, base = cas
    f, n, c = [], 0, 0
    for a, b in ((1, 3), (2, 2), (3, 4), (2, 6)):
        for k in ({}, {"decoupage": "fixe"}, {"decoupage": "grille", "vantaux": 2}, {"decoupage": "grille", "vantaux": 2, "traverses": "0,9"}, {"imposte": 0.5, "allege_vitree": 0.4, "imposte_colonnes": 4, "allege_colonnes": 2}):
            g = verifier(u"%s, %d x %d %s" % (nom, a, b, sorted(k.items())), dict(base, colonnes=a, rangs=b, **k))
            f, n, c = f + g[0], n + g[1], c + g[2]
    return f, n, c


def barres(v):
    w = M.calculer(M.normaliser(v))["fenetre"]
    return w, [p for p in w["pieces"] if p["role"] == "petit_bois"]


def regles():
    f = []

    def dire(ok, quoi):
        if not ok:
            f.append(quoi)
    rect = {"forme": "rectangle", "l": 1.2, "h": 2.1, "mur": 0.35, "decoupage": "grille", "vantaux": 2}
    w, B = barres(dict(rect, rangs=3))
    dire(len(B) == 8 and [q["retenu"] for q in w["compartiments"]] == [W.BATTANT_G, W.BATTANT_D], u"deux vantaux de trois carreaux : %d barres" % len(B))
    Y = sorted(set(round(C.boite(p["contour"])[1], 6) for p in B))
    dire(len(Y) == 2, u"deux vantaux : barres pas au même niveau %s" % Y)
    dire(all(abs(C.boite(p["contour"])[3] - C.boite(p["contour"])[1] - PB.LARGEUR) < 1e-9 for p in B), u"largeur d'une barre")
    for v, n in ((dict(rect, h=2.2, forme="cintre", colonnes=2, rangs=4), 3), (dict(rect, forme="anse", h=2.0, rangs=3), 2)):        # sous le cintre aussi
        w, B = barres(v)
        L = [set(round(C.boite(p["contour"])[1], 5) for p in B if p["compartiment"] == c and abs(p["fil"][0][1] - p["fil"][1][1]) < 1e-9) for c in ("0.0", "1.0")]
        dire(L[0] == L[1] and len(L[0]) == n, u"%s, deux vantaux : niveaux %s" % (v["forme"], L))
    J = [C.boite(C.decaler(p["contour"], W.PARCLOSE)[0]) for p in w["pieces"] if p["role"] == "vitrage"]
    w, B = barres(dict(rect, rangs=3, placement="suite", rangs_suite=u"2 ; 1,5 ; 1"))
    J = C.boite(C.decaler([p for p in w["pieces"] if p["role"] == "vitrage"][0]["contour"], W.PARCLOSE)[0])
    b = sorted(set((round(C.boite(p["contour"])[1], 6), round(C.boite(p["contour"])[3], 6)) for p in B))
    h = [b[0][0] - J[1], b[1][0] - b[0][1], J[3] - b[1][1]]
    dire(abs(h[0] / h[2] - 2) < 1e-3 and abs(h[1] / h[2] - 1.5) < 1e-3, u"hauteurs à la suite : %s" % h)
    w, B = barres(dict(rect, rangs=4, placement="suite", rangs_suite=u"n'importe quoi"))
    dire(len(B) == 12, u"suite illisible : rangs égaux attendus")
    w, B = barres(dict(rect, colonnes=8, rangs=3))
    dire(not B and [n for n in w["notes"] if "trop petits" in n], u"carreaux trop petits : ni retirés ni dits")
    w, B = barres(dict(rect, colonnes=1, rangs=1, imposte=0.5, imposte_colonnes=4))
    dire(len(B) == 6 and set(p["compartiment"] for p in B) == set(["imposte"]), u"imposte seule : %s" % [p["compartiment"] for p in B])
    for inscrit in W.INSCRITS:
        w, B = barres(dict(COURBE, decoupage=inscrit, colonnes=2, rangs=2))
        dire(B and set(p["compartiment"] for p in B) == set(["1.1"]), u"ouvrant inscrit : petits bois sur les fixes autour")
    for v in (dict(rect, colonnes=2, rangs=3, mat_dehors="blanc", mat_cadre="chene"), dict(rect, colonnes=2, rangs=3, mat_dehors="blanc", mat_cadre="chene", imposte=0.5, imposte_colonnes=3)):
        L = [p for p in M.calculer(M.normaliser(v))["pieces"] if p["role"] == "petit_bois"]
        dire(L and all(p.get("matiere") == ("mat_dehors" if p["rue"] else "mat_cadre") for p in L), u"matière côté rue : %s" % [(p["rue"], p.get("matiere")) for p in L][:4])
        dire(all(p.get("axe") for p in L if not p["rue"]), u"fil du bois manquant")
        for p in L:
            b = C.boite(p["contour"])
            if p.get("axe") and (abs(p["axe"][1][0] - p["axe"][0][0]) > 1e-6) != (b[2] - b[0] > b[3] - b[1]):
                f.append(u"fil du bois en travers de la barre")
                break
    return f


def _plein(p, y):
    """Où un trait horizontal traverse une pièce : [(x0, x1)]."""
    S = sorted(C.sections(C.points(p["contour"]), 1, y) + [s for t in p["trous"] for s in C.sections(C.points(t), 1, y)])
    return list(zip(S[::2], S[1::2]))


def chocs(P, cles, n=160):
    """Paires de pièces qui se pénètrent de plus d'un dixième de millimètre, l'une au moins étant d'un des compartiments cles."""
    out = set()
    B = [C.boite(p["contour"]) for p in P]
    y0, y1 = min(b[1] for b in B), max(b[3] for b in B)
    Y = sorted([y0 + (y1 - y0) * (i + 0.5) / n for i in range(n)] + [v for b in B for v in (b[1] + 2e-4, b[3] - 2e-4)])
    for y in Y:
        L = [(p, _plein(p, y)) for p, b in zip(P, B) if b[1] < y < b[3]]
        for i, (p, S) in enumerate(L):
            for q, T in L[:i]:
                if (p["compartiment"] in cles or q["compartiment"] in cles) and min(p["z1"], q["z1"]) - max(p["z0"], q["z0"]) > 1e-4 and any(min(b, d) - max(a, c) > 1e-4 for a, b in S for c, d in T):
                    out.add(tuple(sorted((p["role"], q["role"]))))
    return sorted(out)


def jour(P, axe, val, a, b, n=9000):
    """Rayons qui traversent la fenêtre sans rien toucher, dans la coupe par la droite (axe) = val, entre a et b ; jusqu'à 60 degrés de biais."""
    R = []
    for p in P:
        S = sorted(C.sections(C.points(p["contour"]), axe, val) + [s for t in p["trous"] for s in C.sections(C.points(t), axe, val)])
        R += [(s, t, p["z0"], p["z1"]) for s, t in zip(S[::2], S[1::2])]
    hasard, passe = random.Random(5), 0
    bords = [v for r in R for v in r[:2]]
    for _i in range(n):
        v, z, k = hasard.choice(bords) + hasard.uniform(-0.02, 0.02), hasard.uniform(0.0, 0.13), math.tan(math.radians(hasard.uniform(-60, 60)))
        o = v - k * z
        if not all(a < o + k * q < b for q in (0.0, 0.13)):
            continue
        passe += not any(max(o + k * c, o + k * d) >= s and min(o + k * c, o + k * d) <= t for s, t, c, d in R)
    return passe


G1 = {"0.0": W.GUILLOTINE}


def guillotine(cas):
    """(fautes, posées, refusées) d'une forme."""
    nom, base = cas
    f, n, non = [], 0, 0
    for k in ({"decoupage": "aucun"}, {"decoupage": "grille", "vantaux": 2, "choix": {"0.0": W.GUILLOTINE, "1.0": W.GUILLOTINE}}, {"decoupage": "grille", "vantaux": 2},
              {"decoupage": "aucun", "imposte": 0.5, "allege_vitree": 0.4}):
        for o, deux in ((0, False), (35, False), (100, False), (0, True), (100, True)):
            v = dict(dict(base, choix=G1, colonnes=2, rangs=2, ouverture=o, deux_chassis=deux), **k)
            qui = u"guillotine %s %s, ouverte à %d %%%s" % (nom, sorted(k), o, u", deux châssis" if deux else u"")
            try:
                r = M.calculer(M.normaliser(v))
            except W.Refus as ex:
                if not _refusee(dict(v, choix={})):
                    f.append(u"%s : refusée, %s" % (qui, ex))
                continue
            w = r["fenetre"]
            L = [q for q in w["compartiments"] if q["retenu"] == W.GUILLOTINE]
            if not L:
                non += 1
                q = w["compartiments"][0]
                if not q["possibles"][W.GUILLOTINE] or not any("Guillotine impossible" in t for t in w["notes"]):
                    f.append(qui + u" : refusée sans le dire")
                continue
            n += 1
            P = w["pieces"]
            c = chocs(P, [q["cle"] for q in L])
            if c:
                f.append(u"%s : %s se pénètrent" % (qui, c))
            if min(p["z0"] for p in P) < 0:
                f.append(qui + u" : une pièce dépasse côté rue")
            baie = C.points(w["contour"])
            if any(not C.dedans(q, baie) for p in P if p["role"] in ("coulisse", "ouvrant", "poignee") for q in C.points(p["contour"])):
                f.append(qui + u" : une pièce sort du cadre")
            if [p for p in P if p["role"] == "paumelle" and p["compartiment"] in [q["cle"] for q in L]] or len([p for p in P if p["role"] == "poignee" and p.get("chassis") == "bas"]) < len(L):
                f.append(qui + u" : paumelle, ou pas de prise")
            for q in L:
                x0, y0, x1, y1 = C.boite(q["boucle"])
                S = dict((c, [C.boite(p["contour"]) for p in P if p["role"] == "ouvrant" and p["compartiment"] == q["cle"] and p["chassis"] == c][0]) for c in ("bas", "haut"))
                g = q["guillotine"]
                libre = S["bas"][1] - (y0 + W.JEU)
                if abs(libre - g["course"] * o / 100.0 * (0.5 if g["deux"] else 1)) > 1e-6 or g["course"] < 0.2 - 1e-6 or S["haut"][1] < y0:
                    f.append(u"%s : monte de %.3f pour une course de %.3f" % (qui, libre, g["course"]))
                if len([p for p in P if p["role"] == "petit_bois" and p["compartiment"] == q["cle"] and p["chassis"] == "bas"]) % 2:
                    f.append(qui + u" : petits bois du bas")
                if o == 0:
                    if abs(S["bas"][3] - S["haut"][1] - W.VANTAIL) > 1e-6:
                        f.append(qui + u" : les traverses de rencontre ne se recouvrent pas")
                    sans = [p for p in P if p["role"] not in ("poignee", "petit_bois")]
                    vu = jour(sans, 0, (x0 + x1) / 2 + 0.011, *C.sections(baie, 0, (x0 + x1) / 2 + 0.011)[:2]) + sum(jour(sans, 1, y, x0 - 0.02, x1 + 0.02) for y in (y0 + 0.2, g["rencontre"] + 0.005, g["rencontre"] + 0.06))
                    if vu:
                        f.append(u"%s : fermée, le jour passe (%d rayons)" % (qui, vu))
    for q in verifier(u"guillotine %s" % nom, dict(base, choix=G1, decoupage="aucun", colonnes=3, rangs=2))[:1]:
        f += q
    return f, n, non


def regles_guillotine():
    f = []

    def dire(ok, quoi):
        if not ok:
            f.append(quoi)
    rect = {"forme": "rectangle", "l": 1.0, "h": 1.8, "mur": 0.35, "decoupage": "aucun", "choix": G1}
    lire = lambda **k: M.calculer(M.normaliser(dict(rect, **k)))["fenetre"]
    w = lire()
    q = w["compartiments"][0]
    dire(q["guillotine"]["monte"] == 0 and w["solution"] == u"guillotine", u"guillotine fermée d'origine : %s" % w["solution"])
    dire(abs(q["guillotine"]["rencontre"] - 0.9) < 1e-6, u"traverse de rencontre au milieu : %s" % q["guillotine"]["rencontre"])
    dire(abs(lire(rencontre=0.6)["compartiments"][0]["guillotine"]["rencontre"] - 0.66) < 1e-6, u"traverse de rencontre demandée à 60 cm du bas du vide")
    w = lire(rencontre=1.6)
    dire([n for n in w["notes"] if "ramenée" in n], u"traverse de rencontre trop haute, sans le dire")
    w = lire(forme="cintre", deux_chassis=True, ouverture=100)
    dire(not w["compartiments"][0]["guillotine"]["deux"] and [n for n in w["notes"] if "seul le châssis du bas" in n], u"haut cintré : il descend, ou cela n'est pas dit")
    for v, mot in (({"forme": "rond", "h": 1.0}, u"côtés droits"), ({"h": 0.6}, u"pas assez haut|trop courts"), ({"forme": "cintre", "l": 1.3, "h": 1.1}, u"trop courts"), ({"l": 1.9}, u"trop grand")):
        t = lire(**v)["compartiments"][0]["possibles"][W.GUILLOTINE]
        dire(t and any(m in t for m in mot.split("|")), u"%s : raison « %s »" % (sorted(v.items()), t))
    dire(all(W.prefere(q["possibles"]) != W.GUILLOTINE for q in lire()["compartiments"]), u"guillotine proposée d'elle-même")
    t = M.calculer(M.normaliser(dict(rect, guide="arc 6", chassis="suit")))["fenetre"]["compartiments"][0]
    dire(t["retenu"] == W.FIXE, u"guillotine dans un châssis cintré")
    a, b = [M.normaliser(dict(rect, retourne=k)) for k in (False, True)]
    dire(M.retourner_choix(a, b) == G1, u"retournée : la guillotine se perd")
    r = M.calculer(M.normaliser(dict(rect, mat_dehors="blanc", mat_cadre="chene", rangs=2)))["pieces"]
    dire(all(p["matiere"] == "mat_cadre" for p in r if p["role"] in ("coulisse", "joint")), u"coulisse à la couleur de la rue")
    dire(set(p["matiere"] for p in r if p["role"] == "parclose" and p.get("rue")) == set(["mat_dehors"]), u"parclose côté rue à la couleur de la pièce")
    return f


COURBE = {"forme": "courbe", "contour": C.coder(C.orienter(dict(COURBES)[u"contour à creux"])), "mur": 0.35}


def _comparer(c):
    return fenetre_reference.un(c)


def essais_rhino():
    """Réglages posés avec le vrai RhinoCommon."""
    L = []
    for nom, b in formes():
        L.append((u"%s 2 x 3" % nom, dict(b, colonnes=2, rangs=3)))
    for nom, b in formes():
        if nom in ("rectangle", "cintre", "anse", "ogive", "pente"):
            for o in (0, 60):
                L.append((u"%s, guillotine à %d %%" % (nom, o), dict(b, decoupage="aucun", choix=G1, colonnes=3, rangs=2, ouverture=o, mat_cadre="noyer", mat_dehors="blanc", retourne=bool(o))))
    L.append((u"guillotine, tout autour", dict({"forme": "rectangle", "l": 1.1, "h": 1.7, "mur": 0.4, "decoupage": "aucun", "choix": G1, "ouverture": 100, "imposte": 0.5, "angle_int": 25.0, "encadrement": "deux"})))
    L.append((u"guillotine, mur courbe", dict({"forme": "rectangle", "l": 1.1, "h": 1.7, "mur": 0.4, "decoupage": "aucun", "choix": G1, "ouverture": 50, "guide": "arc 6", "rangs": 2})))
    for m in fenetre_reference.MURS:
        for g in ("rectangle", "cintre", "rond"):
            l, h = M.TAILLES[g]
            L.append((u"%s, mur courbe %s" % (g, sorted(m.items())), dict({"forme": g, "l": l, "h": h, "mur": 0.35, "colonnes": 2, "rangs": 3, "mat_cadre": "chene", "mat_dehors": "blanc"}, **m)))
    return L


def lancer_rhino(L, parts=3):
    """[(processus, sortie, étiquettes)] ou None sans Rhino."""
    if hors_rhino.manque():
        return None
    hors_rhino.construire()
    d, out = tempfile.mkdtemp(), []
    for i in range(parts):
        e, s = [os.path.join(d, "%s%d.json" % (q, i)) for q in "es"]
        with io.open(e, "w", encoding="utf-8") as f:
            f.write(u"" + json.dumps({"fenetres": [{"nom": n, "reglages": v} for n, v in L[i::parts]], "relues": []}))
        out.append((subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "fenetre_courbe.py"), ROOT, e, s],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT), s))
    return out


def lire_rhino(P, roles):
    """(fautes, volumes) ; roles : pièces qui doivent être là."""
    f, n, vus = [], 0, set()
    for p, s in P:
        dit = p.communicate()[0].decode("utf-8", "replace")
        if p.returncode or not os.path.isfile(s):
            return [u"la partie Rhino a échoué : " + dit[-600:]], 0
        with io.open(s, encoding="utf-8") as g:
            for w in json.loads(g.read())["fenetres"]:
                if "refus" in w:
                    f.append(u"RhinoCommon, %s : %s" % (w["nom"], w["refus"]))
                    continue
                n += len(w["pieces"])
                vus |= set(q["role"] for q in w["pieces"])
                mal = sorted(set(q["role"] for q in w["pieces"] if not q["bon"] or q["envers"]))
                if mal or len(w["pieces"]) != w["attendues"] or not all(w["axes"][:1]) or w["axes"][1]:
                    f.append(u"RhinoCommon, %s : %s mal fermés, %d pièces pour %d, fil %s" % (w["nom"], mal, len(w["pieces"]), w["attendues"], w["axes"]))
    return f + [u"RhinoCommon : aucune pièce « %s »" % r for r in roles if r not in vus], n


def main():
    P = lancer_rhino(essais_rhino())
    p = multiprocessing.Pool(max(2, min(6, multiprocessing.cpu_count() - 3)))
    A = [p.apply_async(une, (c,)) for c in formes()]
    U = [p.apply_async(guillotine, (c,)) for c in formes()]
    R = p.map_async(_comparer, list(fenetre_reference.cas()), 8)
    f = regles() + regles_guillotine()
    A = [a.get() for a in A]
    U = [a.get() for a in U]
    f += sum([a[0] for a in A + U], [])
    if sum(a[1] for a in U) < 100 or sum(a[2] for a in U) < 100:
        f.append(u"guillotine : trop peu de cas essayés")
    with io.open(os.path.join(ICI, "references", "fenetre_058.json"), encoding="utf-8") as g:
        avant = json.loads(g.read())
    apres = dict(R.get())
    p.close()
    change = sorted(k for k in set(avant) | set(apres) if avant.get(k) != apres.get(k))
    f += [u"fenêtre d'avant changée : %s" % k for k in change[:10]] + ([u"%d fenêtres changées en tout" % len(change)] if len(change) > 10 else [])
    n = None
    if P is not None:
        g, n = lire_rhino(P, ("petit_bois", "coulisse"))
        f += g
    for x in f[:40]:
        print(u"NON " + x)
    print(u"Avant / après : %d fenêtres de la 0.5.8 comparées, %d changées." % (len(avant), len(change)))
    print(u"Petits bois : %d barres, %d carreaux comptés." % (sum(a[1] for a in A), sum(a[2] for a in A)))
    print(u"Guillotine : %d fenêtres sans choc ni jour, %d refus expliqués." % (sum(a[1] for a in U), sum(a[2] for a in U)))
    print(u"Avec RhinoCommon : %s." % (u"%d volumes" % n if n is not None else u"NON VÉRIFIÉ, introuvable sur ce poste : " + hors_rhino.manque()))
    print(u"%d faute(s)." % len(f))
    return 1 if f else 2 if n is None else 0


if __name__ == "__main__":
    sys.exit(main())
