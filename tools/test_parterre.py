# -*- coding: utf-8 -*-
"""Parterre de sièges face à une scène (rhino/parterre_plan.py), sans Rhino : aucun siège hors de la salle, dans une allée, sur un poteau
ou trop près de la scène ; aucun chevauchement ; compteur exact ; règles signalées. Contrôles refaits ici, sans les fonctions du module.
Lancer : python3 -B tools/test_parterre.py [--planche fichier.svg]"""
from __future__ import print_function, division
import io
import math
import os
import random
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rhino"))
import parterre_plan as P

fautes, n_plans = [], 0


def verifier(ok, quoi):
    if not ok:
        fautes.append(quoi)


arc = lambda cx, cy, r, a0, a1, n: [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
rond = lambda cx, cy, r, n=72: arc(cx, cy, r, 0, 360, n)[:-1]
carre = lambda x, y, c: [(x - c / 2, y - c / 2), (x + c / 2, y - c / 2), (x + c / 2, y + c / 2), (x - c / 2, y + c / 2)]
RECT = [(0, 0), (14, 0), (14, 18), (0, 18)]
EN_L = [(0, 0), (18, 0), (18, 9), (10, 9), (10, 18), (0, 18)]
TRAPEZE = [(4, 0), (14, 0), (18, 16), (0, 16)]
RONDE = rond(9, 9, 9)
BOMBEE = arc(7, -4, 6.5, 145, 35, 24)
CREUSE = arc(7, 9, 8, 215, 325, 24)
SALLES = {"rectangulaire": (RECT, [(4, 1.5), (10, 1.5)]), "en L": (EN_L, [(2, 1), (8, 1)]), "trapèze": (TRAPEZE, [(6, 1.5), (12, 1.5)]),
          "ronde": (RONDE, [(5.5, 2.2), (12.5, 2.2)]), "rectangulaire, scène bombée": (RECT, BOMBEE), "rectangulaire, scène creuse": (RECT, CREUSE),
          "trapèze, scène bombée": (TRAPEZE, arc(9, -3, 5.5, 140, 40, 20)), "ronde, scène bombée": (RONDE, arc(9, -2, 5.0, 130, 50, 20)),
          "en L, scène bombée": (EN_L, arc(5, -4, 6, 120, 60, 16)), "scène brisée": (RECT, [(3, 1), (5, 2.2), (9, 2.2), (11, 1)])}


# -- contrôles écrits à part : échantillons de points sur chaque siège
def dans(poly, x, y):
    t = 0.0
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        a = math.atan2(by - y, bx - x) - math.atan2(ay - y, ax - x)
        t += (a + math.pi) % (2 * math.pi) - math.pi
    return abs(t) > math.pi


def au_segment(x, y, a, b):
    l2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
    t = max(0, min(1, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / l2)) if l2 else 0
    return math.hypot(x - a[0] - t * (b[0] - a[0]), y - a[1] - t * (b[1] - a[1]))


def bord(q, k=5, retrait=0.003):
    cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
    q = [(cx + (p[0] - cx) * (1 - retrait), cy + (p[1] - cy) * (1 - retrait)) for p in q]
    return [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for a, b in zip(q, q[1:] + q[:1]) for i in range(k)]


def separes(a, b):
    """Deux rectangles disjoints : une droite portée par un côté les sépare."""
    for q, o in ((a, b), (b, a)):
        cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
        for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
            f = lambda p: (x1 - x0) * (p[1] - y0) - (y1 - y0) * (p[0] - x0)
            s = 1 if f((cx, cy)) > 0 else -1
            if all(f(p) * s < 1e-5 for p in o):
                return True
    return False


def controler(nom, salle, poteaux, scene, reg):
    global n_plans
    n_plans += 1
    pl = P.calculer(salle, poteaux, scene, reg)
    v = pl["reglages"]
    tout = pl["sieges"] + pl["pmr"]
    for x in tout:
        b = bord(x["coins"])
        verifier(all(dans(salle, p[0], p[1]) for p in b), "%s : une place sort de la salle (%.2f, %.2f)" % (nom, x["x"], x["y"]))
        verifier(not [1 for p in b for q in poteaux if dans(q, p[0], p[1])] and
                 not [1 for q in poteaux for p in q if dans(x["coins"], p[0], p[1])], "%s : une place touche un poteau" % nom)
        verifier(min(au_segment(p[0], p[1], a, c) for p in b for a, c in zip(scene, scene[1:])) > v["recul"] - 0.01, "%s : une place à moins du recul de la scène" % nom)
        verifier(not [1 for p in b for q in pl["allees"] if dans(q, p[0], p[1]) and min(au_segment(p[0], p[1], a, c) for a, c in zip(q, q[1:] + q[:1])) > 0.004],
                 "%s : une place dans une allée centrale" % nom)
        if v["laterales"] == "deux" and v["laterale"] == v["fond"] and v["laterale"]:       # même largeur partout : plus de question de côté
            loin = [au_segment(p[0], p[1], a, c) for a, c in zip(salle, salle[1:] + salle[:1]) for p in b]
            av = pl["loc"]
            derriere = [d for (a, c) in zip(salle, salle[1:] + salle[:1]) for p in b for d in (au_segment(p[0], p[1], a, c),)
                        if ((a[0] + c[0]) / 2 - x["x"]) * (av[1][0] - av[0][0]) + ((a[1] + c[1]) / 2 - x["y"]) * (av[1][1] - av[0][1]) > 0.3]
            verifier(not derriere or min(derriere) > v["fond"] - 0.02 or v["forme"] != "droit", "%s : passage du fond ou des côtés mordu (%.2f m)" % (nom, min(derriere or [9])))
    cases = {}
    for x in tout:
        cases.setdefault((int(x["x"] // 2), int(x["y"] // 2)), []).append(x)
    for (i, j), l in cases.items():
        autour = [y for a in (-1, 0, 1) for b in (-1, 0, 1) for y in cases.get((i + a, j + b), ())]
        verifier(all(separes(x["coins"], y["coins"]) for x in l for y in autour if x is not y), "%s : deux places se chevauchent" % nom)
    for m in pl["bandes"]:             # allée transversale : aucun point d'une place entre ses deux bords
        for x in tout:
            for p in bord(x["coins"], 3):
                d = [min(au_segment(p[0], p[1], a, c) for a, c in zip(l, l[1:])) for l in m]
                verifier(not (max(d) < v["transversale"] - 0.02), "%s : une place dans une allée transversale" % nom)
    # morceaux de rang : deux voisins ont leurs milieux à moins de deux entraxes ; aucun morceau sous le minimum
    mini, pas = min(v["par_morceau"], v["par_rang"] or 99), 2 * max(v["entraxe"], v["largeur"]) - 0.02
    files = {}
    for x in pl["sieges"]:
        files.setdefault((x["rang"], x["bloc"]), []).append(x)
    for f in files.values():
        reste = list(f)
        while reste:
            m = [reste.pop()]
            for x in m:
                pres = [y for y in reste if math.hypot(x["x"] - y["x"], x["y"] - y["y"]) < pas]
                m += pres
                reste = [y for y in reste if y not in pres]
            verifier(len(m) >= mini, "%s : %d siège(s) isolé(s) en (%.1f, %.1f)" % (nom, len(m), m[0]["x"], m[0]["y"]))
    # une place PMR dite reliée a devant une de ses faces 0,80 m de sol libre ; les autres sont signalées
    for x in pl["pmr"]:
        if x["relie"]:
            c, bon = x["coins"], False
            for a, b, d in ((c[0], c[1], c[3]), (c[1], c[2], c[0]), (c[2], c[3], c[1]), (c[3], c[0], c[2])):
                l = math.hypot(d[0] - a[0], d[1] - a[1])
                hors = [(a[i] - d[i]) / l for i in (0, 1)]
                m = ((a[0] + b[0]) / 2 + hors[0] * 0.42, (a[1] + b[1]) / 2 + hors[1] * 0.42)
                cote = ((b[0] - a[0]) / math.hypot(b[0] - a[0], b[1] - a[1]), (b[1] - a[1]) / math.hypot(b[0] - a[0], b[1] - a[1]))
                for g in (0.0, -0.33, 0.33):
                    q = (m[0] + cote[0] * g, m[1] + cote[1] * g)
                    bon = bon or dans(salle, q[0], q[1]) and not [1 for y in tout if y is not x and math.hypot(y["x"] - q[0], y["y"] - q[1]) < 2
                                                                  and min(au_segment(q[0], q[1], e, f) for e, f in zip(y["coins"], y["coins"][1:] + y["coins"][:1])) < 0.33]
            verifier(bon, "%s : place PMR dite reliée, sans sol libre devant (%.1f, %.1f)" % (nom, x["x"], x["y"]))
    seules = [x for x in pl["pmr"] if not x["relie"]]
    verifier(bool(seules) == bool([c for c in P.constat(pl) if "sans accès" in c["texte"]]), "%s : place PMR sans accès, pas signalée" % nom)
    n = len(tout)
    verifier(P.compte(pl).startswith("%d place" % n) and (not pl["pmr"] or P.compte(pl).endswith("dont %d PMR" % len(pl["pmr"]))), "%s : compteur « %s »" % (nom, P.compte(pl)))
    if v["pmr_nombre"] == "texte":
        verifier(len(pl["pmr"]) >= P.pmr_exigees(n) or [c for c in P.constat(pl) if "PMR pour" in c["texte"]], "%s : PMR en moins, sans signal" % nom)
    if v["par_rang"]:
        rs = {}
        for x in pl["sieges"]:
            rs[x["rang"]] = rs.get(x["rang"], 0) + 1
        verifier(max(rs.values() or [0]) <= v["par_rang"], "%s : trop de places dans un rang" % nom)
    return pl


CAS = [("tel quel", {}), ("arc", {"forme": "arc", "quinconce": 1}), ("parallèle", {"forme": "parallele", "centrales": 2, "transversales": 1}),
       ("sans allée", {"centrales": 0, "laterales": "aucune", "fond": 0.0, "recul": 1.2}),
       ("trois allées", {"centrales": 3, "centrale": 1.2, "transversales": 2, "quinconce": 1, "pmr_place": "transversale"}),
       ("arc serré", {"forme": "arc", "rayon": 1.0, "entraxe": 0.5, "pmr_place": "devant"}), ("limité", {"nb_rangs": 5, "par_rang": 9, "pmr_place": "fond"})]
t0 = time.time()
for nom, (salle, scene) in sorted(SALLES.items()):
    cx, cy = sum(p[0] for p in salle) / len(salle), sum(p[1] for p in salle) / len(salle)
    for cas, reg in CAS:
        pots = [carre(cx + 2.5, cy, 0.4), rond(cx - 2.5, cy + 1, 0.25, 12)] if cas != "sans allée" else []
        pl = controler("%s, %s" % (nom, cas), salle, pots, scene, reg)
        verifier(len(pl["sieges"]) > 12, "%s, %s : %d sièges seulement" % (nom, cas, len(pl["sieges"])))
t_cas = time.time() - t0

# -- valeurs attendues, comptées à la main
pl = controler("main", [(0, 0), (10, 0), (10, 10), (0, 10)], [], [(0, 0), (10, 0)],
               {"recul": 1.0, "largeur": 0.5, "profondeur": 0.5, "entraxe": 0.5, "entre_rangs": 1.0, "centrales": 1, "centrale": 1.0, "laterales": "deux", "laterale": 1.0,
                "fond": 1.0, "pmr_nombre": "choisi", "nb_pmr": 0})
verifier(len(pl["sieges"]) == 112 and pl["rangs"] == 8, "10 x 10 : %d sièges en %d rangs au lieu de 112 en 8" % (len(pl["sieges"]), pl["rangs"]))
verifier(pl["mesures"] == {"passage": 0.5, "entre_deux": 7, "une_allee": 0, "sans_allee": 0}, "10 x 10 : mesures %s" % pl["mesures"])
verifier([p for p in P.constat(pl) if p["champ"] == "nb_pmr" and "il en faut 4" in p["texte"]], "112 places sans PMR : %s" % P.constat(pl))
for n, e in ((0, 0), (1, 2), (50, 2), (51, 3), (100, 3), (101, 4), (162, 5), (1000, 21), (1001, 20)):
    verifier(P.pmr_exigees(n) == e, "%d places : %d PMR au lieu de %d" % (n, P.pmr_exigees(n), e))
# l'allée transversale garde sa largeur entre deux dossiers et assises ; le recul est tenu au premier rang
pl = controler("transversale", RECT, [], [(4, 1.5), (10, 1.5)], {"transversales": 1, "transversale": 1.6, "recul": 2.5})
ys = sorted(set(round(s["y"], 4) for s in pl["sieges"]))
ec = [round(b - a, 4) for a, b in zip(ys, ys[1:])]
verifier(ec.count(round(1.6 + 0.55, 4)) == 1 and set(ec) == set([0.95, 2.15]) and abs(ys[0] - 0.275 - 4.0) < 1e-6, "transversale : écarts %s" % ec)
# passage étroit vers une place PMR
pl = controler("étroit", RECT, [], [(4, 1.5), (10, 1.5)], {"centrale": 1.0})
verifier([c for c in P.constat(pl) if c["champ"] == "centrale"], "allée de 1 m vers une place PMR : pas signalée (%s)" % pl["acces_pmr"])
verifier(not P.constat(controler("conforme", RECT, [], [(4, 1.5), (10, 1.5)], {})), "réglages de départ : une règle signalée")
for pot, dit in ((carre(7, 9, 0.4), ["centrale"]), (carre(3.5, 9, 0.4), [])):        # poteau dans l'allée, ou parmi les sièges
    c = [x["champ"] for x in P.conseils(controler("poteau", RECT, [pot], [(4, 1.5), (10, 1.5)], {})) if x["champ"] != "voir"]
    verifier(c == dit, "poteau en %s : %s" % (pot[0], c))
# vue : les places derrière un poteau ou un angle de mur sont ôtées, les autres restent ; un trou du sol ne cache rien
def vues(salle, pots, scene, x, y):
    """Part de la scène vue, calculée à part : 60 rayons, échantillonnés tous les 4 cm."""
    bon = 0
    for i in range(60):
        t = (i + 0.5) / 60
        p = (scene[0][0] + (scene[1][0] - scene[0][0]) * t, scene[0][1] + (scene[1][1] - scene[0][1]) * t)
        n = int(math.hypot(p[0] - x, p[1] - y) / 0.04)
        L = [(x + (p[0] - x) * k / n, y + (p[1] - y) * k / n) for k in range(1, n)]
        bon += not any(dans(q, a, b) for a, b in L for q in pots) and all(dans(salle, a, b) for a, b in L[:-3])
    return bon / 60.0


for nom, salle, pots, scene in (("poteau", RECT, [carre(4, 7, 0.6)], [(4, 1.5), (10, 1.5)]), ("salle en L", EN_L, [], [(17, 1), (17, 7)])):
    sans = controler(nom, salle, pots, scene, {"pmr_nombre": "choisi", "nb_pmr": 0, "par_morceau": 1})
    avec = controler(nom, salle, pots, scene, {"pmr_nombre": "choisi", "nb_pmr": 0, "par_morceau": 1, "voir": 1})
    la = set((round(s["x"], 3), round(s["y"], 3)) for s in avec["sieges"])
    otes = [s for s in sans["sieges"] if (round(s["x"], 3), round(s["y"], 3)) not in la]
    verifier(len(otes) == sans["caches"] == avec["caches"] and len(avec["sieges"]) + len(otes) == len(sans["sieges"]) and len(otes) >= 2, "vue, %s : %d ôtés, %d annoncés" % (nom, len(otes), sans["caches"]))
    verifier([c for c in P.conseils(sans) if c["champ"] == "voir"] and not [c for c in P.conseils(avec) if c["champ"] == "voir"], "vue, %s : conseil absent ou de trop" % nom)
    verifier(all(vues(salle, pots, scene, s["x"], s["y"]) < 0.56 for s in otes), "vue, %s : une place ôtée voyait la scène" % nom)
    verifier(all(vues(salle, pots, scene, s["x"], s["y"]) > 0.44 for s in avec["sieges"][::5]), "vue, %s : une place gardée ne voit pas la scène" % nom)
    p = controler(nom, salle, pots, scene, {"voir": 1, "par_morceau": 1})
    verifier(all(vues(salle, pots, scene, s["x"], s["y"]) > 0.44 for s in p["pmr"]), "vue, %s : une place PMR sans vue" % nom)
verifier(P.calculer(RECT, [carre(4, 7, 0.6)], [(4, 1.5), (10, 1.5)], {"voir": 1}, [])["caches"] == 0, "vue : un trou du sol cache la scène")
# sièges isolés : ôtés par défaut, gardés si l'on demande 1 ; places PMR devant : côte à côte, sans vider le rang
PETITE = {"largeur": 0.48, "profondeur": 0.49, "entraxe": 0.53, "quinconce": 1, "centrales": 2}
for f, salle, scene in (("arc", TRAPEZE, [(6, 1.5), (12, 1.5)]), ("arc", RECT[:2] + [(14, 16), (0, 16)], arc(7, -4, 6.5, 125, 55, 24))):
    a, b, c = [len(controler("morceaux de %d" % m, salle, [], scene, dict(PETITE, forme=f, par_morceau=m, pmr_nombre="choisi", nb_pmr=0))["sieges"]) for m in (1, 3, 6)]
    verifier(a > b > c, "morceaux de 1, 3, 6 : %d, %d, %d sièges" % (a, b, c))
pl = controler("PMR devant", [(0, 0), (8.5, 0), (8.5, 11), (0, 11)], [], [(2, 1), (6.5, 1)], {"nb_rangs": 7, "par_rang": 10, "centrales": 0, "pmr_place": "devant"})
verifier(pl["rangs"] == 7 and len(pl["pmr"]) == 3, "PMR devant : %d rangs, %d PMR" % (pl["rangs"], len(pl["pmr"])))
# accès des places PMR : au bord de l'allée quand il y en a une, signalées quand rien n'y mène
pl = controler("accès", RONDE, [], [(5.5, 2.2), (12.5, 2.2)], {"forme": "arc"})
q = pl["allees"][0]
verifier(all(min(au_segment(p[0], p[1], a, b) for p in x["coins"] for a, b in zip(q, q[1:] + q[:1])) < 0.1 for x in pl["pmr"]), "ronde : une place PMR loin de l'allée")
for nom, reg, n in (("sans aucune allée", {"centrales": 0, "laterales": "aucune", "fond": 0.0}, 9), ("allée de 0,70 m", {"centrale": 0.7, "laterales": "aucune", "fond": 0.0, "recul": 0.5}, 9),
                    ("allée de 0,95 m", {"centrale": 0.95, "laterales": "aucune", "fond": 0.0}, 0), ("latérales seules", {"centrales": 0}, 0)):
    pl = controler(nom, RECT, [], [(4, 1.5), (10, 1.5)], reg)
    s = len([1 for x in pl["pmr"] if not x["relie"]])
    verifier(s == min(n, len(pl["pmr"])), "%s : %d places PMR sans accès sur %d" % (nom, s, len(pl["pmr"])))
# allée coupée par un poteau en son milieu : le reste rejoint encore le tour de la salle ; sans tour, une moitié est signalée
pl = controler("allée coupée", RECT, [carre(7, 9, 1.2)], [(4, 1.5), (10, 1.5)], {"laterales": "aucune", "fond": 0.0})
verifier(all(x["y"] < 9 for x in pl["pmr"] if x["relie"]) or all(x["y"] > 9 for x in pl["pmr"] if x["relie"]), "allée coupée : des places reliées des deux côtés")
# quinconce : deux rangs qui se suivent sont décalés d'un demi-entraxe
pl = controler("quinconce", RECT, [], [(4, 1.5), (10, 1.5)], {"quinconce": 1, "pmr_nombre": "choisi", "nb_pmr": 0})
xs = [sorted(s["x"] for s in pl["sieges"] if s["rang"] == r) for r in (0, 1)]
verifier(all(abs(min(abs(x - y) for y in xs[0]) - 0.275) < 1e-6 for x in xs[1][2:-2]), "quinconce : rangs non décalés")
# la salle tourne : même compte ; la scène tracée dans l'autre sens aussi
base = controler("droite", TRAPEZE, [], [(6, 1.5), (12, 1.5)], {"forme": "arc"})
for a in (17, 90, 200):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    T = lambda ps: [(p[0] * c - p[1] * s + 30, p[0] * s + p[1] * c - 12) for p in ps]
    pl = controler("tournée de %d°" % a, T(TRAPEZE)[::-1], [], T([(12, 1.5), (6, 1.5)]), {"forme": "arc"})
    verifier(len(pl["sieges"]) == len(base["sieges"]) and len(pl["pmr"]) == len(base["pmr"]), "tournée de %d° : %d sièges au lieu de %d" % (a, len(pl["sieges"]), len(base["sieges"])))
    avant = [(x["x"] - math.sin(math.radians(x["rotation"])) * -1, x["y"] - math.cos(math.radians(x["rotation"]))) for x in pl["sieges"]]
    sc = T([(9, 1.5)])[0]
    verifier(all(math.hypot(p[0] - sc[0], p[1] - sc[1]) < math.hypot(x["x"] - sc[0], x["y"] - sc[1]) for p, x in zip(avant, pl["sieges"])), "tournée de %d° : un siège tourne le dos à la scène" % a)
# refus expliqués, salle trop petite sans plantage
for salle, scene in (([(0, 0), (1, 0)], [(0, 0), (1, 0)]), (RECT, [(1, 1)]), (RECT, rond(5, 5, 1) + [(6, 5)])):
    try:
        P.calculer(salle, [], scene, {})
        fautes.append("refus attendu")
    except P.Refus:
        pass
pl = P.calculer([(0, 0), (2, 0), (2, 2), (0, 2)], [], [(0, 0), (2, 0)], {})
verifier(not pl["sieges"] and not pl["pmr"] and P.constat(pl) == [], "salle de 2 m : %s" % P.compte(pl))

# -- au hasard, graine fixe
rng = random.Random(2026)
t1 = time.time()
while time.time() - t1 < 25 and n_plans < 260:
    k = rng.randrange(5, 9)
    salle = [(10 + rng.uniform(5, 11) * math.cos(2 * math.pi * i / k), 10 + rng.uniform(5, 11) * math.sin(2 * math.pi * i / k)) for i in range(k)]
    a = rng.uniform(0, 360)
    m = (10 + 4 * math.cos(math.radians(a)), 10 + 4 * math.sin(math.radians(a)))
    t = (-math.sin(math.radians(a)), math.cos(math.radians(a)))
    f = rng.choice((0.0, 0.0, 0.6, -0.6))
    scene = [(m[0] + t[0] * 2 * s + math.cos(math.radians(a)) * f * (s * s - 1), m[1] + t[1] * 2 * s + math.sin(math.radians(a)) * f * (s * s - 1)) for s in [i / 8.0 - 1 for i in range(17)]]
    reg = {"forme": rng.choice(("droit", "arc", "parallele")), "centrales": rng.randrange(4), "transversales": rng.randrange(3), "quinconce": rng.randrange(2),
           "entraxe": rng.uniform(0.5, 0.7), "entre_rangs": rng.uniform(0.6, 1.2), "rayon": rng.uniform(0.5, 15), "recul": rng.uniform(0, 3), "centrale": rng.uniform(0.6, 2),
           "laterales": rng.choice(("deux", "gauche", "droite", "aucune")), "laterale": rng.uniform(0, 2), "fond": rng.uniform(0, 2), "retourner": rng.randrange(2),
           "pmr_place": rng.choice(("allees", "devant", "fond", "transversale")), "transversale": rng.uniform(0.6, 2)}
    controler("hasard %d %s" % (n_plans, reg["forme"]), salle, [carre(rng.uniform(5, 15), rng.uniform(5, 15), 0.5) for _i in range(3)], scene, reg)
grande = [(0, 0), (30, 0), (30, 40), (0, 40)]
t2 = time.time()
pl = P.calculer(grande, [], [(8, 1), (22, 1)], {"forme": "arc", "centrales": 2, "transversales": 2})
t2 = time.time() - t2
verifier(t2 < 4.0 and len(pl["sieges"]) > 900, "grande salle : %.1f s, %d sièges" % (t2, len(pl["sieges"])))
print("Parterre : %d plans, %d fautes (cas : %.1f s ; salle de %d places : %.2f s)" % (n_plans, len(fautes), t_cas, len(pl["sieges"]) + len(pl["pmr"]), t2))
for f in sorted(set(fautes))[:40]:
    print("  " + f)
sys.exit(1 if fautes else 0)
