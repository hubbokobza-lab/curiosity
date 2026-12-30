# -*- coding: utf-8 -*-
"""Essais du calcul des escaliers, hors Rhino : règles, trémies au hasard, cages minimales, formes d'avant.

    python3 -B tools/test_escalier.py                      # tout
    python3 -B tools/test_escalier.py regles | contenues | cages [usage] | hasard [nombre] [graine]     # par morceaux, en parallèle

Les mesures (giron, passage, chevauchement, somme des marches) sont refaites ici, sans les fonctions du générateur.
"""
from __future__ import division, print_function, absolute_import
import math, os, random, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rhino"))
import escalier_plan as ep
import escalier_mains as em
import escalier_tremie as et

fautes = []


def dire(ok, quoi):
    if not ok:
        fautes.append(quoi)
        print("ÉCHEC  " + quoi)


def aire(P):
    return sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P))) / 2.0


def dedans(P, x, y):
    k = False
    for i in range(len(P)):
        (x0, y0), (x1, y1) = P[i - 1], P[i]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            k = not k
    return k


def longueur(L):
    return sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(L, L[1:]))


def cles(v, res):
    return [x["regle"] for x in ep.alertes(v, res) if x["nature"] in ep.BLOQUANTES]


# -- 1. Règles : une valeur juste sous et juste sur chaque limite ---------------------------------
def droit(**k):
    v = dict(forme=ep.DROIT, sens=ep.GAUCHE, hauteur=2.80, largeur=1.40, nb_hauteurs=17, giron=0.28, reglement="collectif")
    v.update(k)
    return v


def regles():
    cas = [
        ("collectif", dict(hauteur=17 * 0.17), None), ("collectif", dict(hauteur=17 * 0.172), "hauteur"),
        ("collectif", dict(giron=0.27), "giron"), ("collectif", dict(largeur=1.20), None), ("collectif", dict(largeur=1.18), "passage"),
        ("individuel", dict(hauteur=17 * 0.18, giron=0.24, largeur=0.80), None), ("individuel", dict(giron=0.235), "giron"),
        ("individuel", dict(largeur=0.78), "passage"), ("collectif_existant", dict(largeur=1.0), None),
        ("collectif_existant", dict(largeur=0.98), "passage"),
        ("erp", dict(hauteur=17 * 0.16), None), ("erp", dict(hauteur=17 * 0.162), "hauteur"), ("erp", dict(hauteur=2.6, largeur=1.38), "passage"),
        ("erp", dict(hauteur=0.32, nb_hauteurs=2), "volée courte"), ("individuel", dict(hauteur=0.51, nb_hauteurs=3), "volée courte"),
        ("individuel", dict(hauteur=0.68, nb_hauteurs=4), None),
        ("collectif", dict(forme=ep.QUART, nb_avant=2), "volée courte"), ("collectif", dict(forme=ep.QUART, nb_avant=3), None),
        ("collectif", dict(forme=ep.QUART, nb_avant=13), "volée courte"), ("erp", dict(hauteur=27 * 0.155, nb_hauteurs=27, giron=0.30), "volée"),
        ("erp", dict(hauteur=26 * 0.155, nb_hauteurs=26, giron=0.30), None),          # 25 marches : le plancher n'en est pas une
        ("travail", dict(hauteur=17 * 0.17), None), ("travail", dict(hauteur=17 * 0.16, giron=0.37), "giron maxi"),
        ("travail", dict(hauteur=17 * 0.16, giron=0.27), "2h+g"), ("travail", dict(hauteur=17 * 0.16, largeur=1.40, giron=0.30), None),
        ("travail", dict(hauteur=17 * 0.16, largeur=1.38, giron=0.30), "passage"),
        ("individuel", dict(structure="limons", nez=0.02), "nez"), ("individuel", dict(structure="limons", nez=0.01), None),
        ("travail", dict(hauteur=17 * 0.16, giron=0.30, structure="limons", contremarches=0, nez=0.04), "recouvrement"),
        ("travail", dict(hauteur=17 * 0.16, giron=0.30, structure="limons", contremarches=0, nez=0.05), None),
        ("travail", dict(hauteur=17 * 0.16, largeur=0.88, giron=0.30), "passage"),
    ]
    for reg, k, attendu in cas:
        v = droit(reglement=reg, **k)
        c = cles(v, ep.plan(v))
        dire((attendu in c) if attendu else not c, "règle %s %s : attendu %s, trouvé %s" % (reg, k, attendu, c))
    for reg in [k for k, _l, r in ep.REGLES if r]:
        for a in ep.alertes(droit(reglement=reg, hauteur=6.0, giron=0.20, largeur=0.6), None):
            dire(a["source"] and a["texte"], "%s : écart sans source" % reg)
    # palier entre deux volées de même sens : plus de 1 m en ERP
    for L, bon in ((1.0, False), (1.05, True)):
        v = droit(forme=ep.PALIER, reglement="erp", hauteur=2.6, long_palier=L, giron=0.30, nb_avant=8)
        dire(("palier" not in cles(v, ep.plan(v))) == bon, "palier de %.2f m" % L)
    v = droit(forme=ep.DEMI, reglement="erp", hauteur=2.6, long_palier=1.2, jour=0.1, giron=0.30, nb_avant=8)
    dire("palier" in cles(v, ep.plan(v)), "palier de demi-tour moins profond que la largeur")
    # hélice : les limites tombent où dit le calcul. Fût de 40 cm au plus : 1,10 m ; au-delà : 1,20 m
    for rayon, W, bon in ((0.20, 1.10, True), (0.20, 1.09, False), (0.21, 1.10, False)):
        res = dict(fut=(0, 0, rayon), largeur=W)
        dire((em.libre(dict(reglement="collectif"), res) >= em.exige(dict(reglement="collectif"), res) - 1e-9) == bon, "passage %.2f autour d'un fût de rayon %.2f" % (W, rayon))
    # lieu de mesure
    r = ep.regle("collectif")
    dire(abs(ep.distance_foulee(r, 1.3, ep.JOUR60) - 0.60) < 1e-9 and abs(ep.distance_foulee(r, 1.3) - 0.80) < 1e-9, "lieu de mesure, collectif")
    dire(abs(ep.distance_foulee(ep.regle("erp"), 1.6, ep.MUR50) - 0.60) < 1e-9, "lieu de mesure imposé en ERP")
    dire(abs(ep.distance_foulee(ep.regle("individuel"), 0.8) - 0.45) < 1e-9, "lieu de mesure, logement de 80 cm")
    dire([x["regle"] for x in ep.alertes(droit(reglement="libre", hauteur=0.51, nb_hauteurs=3)) if x["regle"] != "2h+g"] == ["volée courte"],
         "deux marches de suite sans règlement choisi : conseil")
    # changer de programme remet les réglages en accord avec lui, d'où qu'on parte
    for reg in [k for k, _l, x in ep.REGLES if x]:
        for forme in (ep.DROIT, ep.PALIER, ep.QUART, ep.DEMI):
            for H in (2.5, 2.8, 3.3):
                for giron, W, nb in ((0.20, 0.70, 12), (0.28, 1.20, 17), (0.40, 0.90, 25)):
                    v = droit(forme=forme, hauteur=H, giron=giron, largeur=W, nb_hauteurs=nb, long_palier=0.9, jour=0.1, nez=0.03,
                              structure="limons", contremarches=nb % 2, reglement=reg)
                    c = cles(ep.adapter(v), ep.plan(v))
                    dire(not c, "programme %s, %s, H %.2f depuis %s : %s" % (reg, forme, H, (giron, W, nb), c))
    # passage au travail : sous 90 cm c'est le texte, entre 90 et 140 cm la plaquette
    for W, nature in ((0.88, ep.TEXTE), (0.95, ep.METIER)):
        v = droit(reglement="travail", hauteur=17 * 0.16, largeur=W, giron=0.30)
        dire([x["nature"] for x in ep.alertes(v) if x["regle"] == "passage"] == [nature], "nature du passage de %.2f" % W)
    # cage type de la plaquette : 2,80 x 2,80 m, noyau de 30 cm, passage de 125 cm, 18 degrés par marche : giron de 28 cm
    d = ep.distance_foulee(r, 1.25)
    dire(0.28 <= (0.15 + d) * math.radians(18) < 0.29, "cage type de la plaquette")
    E, x = et._un(et.HELICE, dict(tremie_a=2.80, tremie_b=2.80, hauteur=2.72, reglement="collectif"))
    dire(E is not None and E["passe"], "hélice dans la cage type de la plaquette : %s" % x)
    dire(E is not None and E["fut_rayon"] >= 0.15 and E["largeur"] >= 1.10, "noyau trop fin dans la cage type : %s" % (E and E["fut_rayon"]))
    # échappée et trémie à prévoir : droit, 16 hauteurs de 17,5 : (2,80 - 0,20 - 2,00) / 0,175 = 3 marches sous le plancher
    v = droit(hauteur=2.80, nb_hauteurs=16, giron=0.25, reglement="individuel")
    k, a, b = ep.tremie_a_prevoir(ep.plan(v), 0.20)
    dire(k == 3 and abs(a - 12 * 0.25) < 1e-6 and abs(b - 1.40) < 1e-6, "trémie à prévoir : %s %s %s" % (k, a, b))


# -- 2. Trémies au hasard --------------------------------------------------------------------------
def verifier(E, v, a, b):
    qui = "%s %.2f x %.2f H %.2f %s : " % (E["type_tremie"], a, b, v["hauteur"], v["reglement"])
    m, n = E["marches"], E["n"]
    dire([x["niveau"] for x in m] == list(range(1, n)), qui + "niveaux")
    dire(abs(n * E["h"] - v["hauteur"]) < 1e-9, qui + "somme des hauteurs")
    P = [ep.contour(x) for x in m]
    pts = [p for q in P for p in q]
    dire(E["sortie"] > 1e-3 or all(-1e-5 < x < a + 1e-5 and -1e-5 < y < b + 1e-5 for x, y in pts), qui + "sort de la trémie")
    for x, y in zip(m, m[1:]):
        dire(ep._dist(x["ar_g"], y["av_g"]) < 1e-6 and ep._dist(x["ar_d"], y["av_d"]) < 1e-6, qui + "marches %d et %d disjointes" % (x["niveau"], y["niveau"]))
    dire(all(aire(q) > 1e-4 for q in P), qui + "marche retournée ou nulle")
    if E.get("tour", 0) <= 360:                       # pas de chevauchement en plan : le centre d'une marche n'est que dans elle
        for i, q in enumerate(P):
            A = aire(q)
            c = [sum((q[k - 1][j] + q[k][j]) * (q[k - 1][0] * q[k][1] - q[k][0] * q[k - 1][1]) for k in range(len(q))) / (6 * A) for j in (0, 1)]
            dire(not any(k != i and dedans(o, c[0], c[1]) for k, o in enumerate(P)), qui + "marche %d recouverte" % (i + 1))
    if not E["passe"]:
        dire(any(x["nature"] in ep.BLOQUANTES and x["texte"] and x["source"] for x in E["alertes"]), qui + "refus sans raison")
        return
    r = et._regle(v)
    dire(r["hmin"] - 1e-3 <= E["h"] <= r["hmax"] + 1e-3, qui + "hauteur de marche")
    dire(v["reglement"] == "libre" or E["giron"] >= r["gmin"] - 1e-3, qui + "giron")
    suites = "".join("P" if x["type"] == "palier" else "m" for x in m).split("P")
    dire(min(len(x) for x in suites) >= 3, qui + "moins de 3 marches de suite")
    for mc in m:                                      # passage remesuré : au plus près, du jour au mur
        l = min(math.hypot(p[0] - q[0], p[1] - q[1]) for p in mc["gauche"] for q in mc["droite"])
        dire(l >= (r["l_fut"] if em.fut_fin(E) and r.get("l_fut") else r["lmin"]) - v.get("jeu", 0) * 2 - 2e-3, qui + "passage de %.3f à la marche %d" % (l, mc["niveau"]))
    if E["type_tremie"] in (et.HELICE, et.HELICE_J):  # giron remesuré : arc à la distance de la foulée
        f = ep.distance_foulee(r, E["largeur"], v["mesure_giron"])
        dire((E["fut_rayon"] + f) * E["alpha"] >= r["gmin"] - 1e-3, qui + "giron de l'hélice")
        dire(not r["gext"] or (E["fut_rayon"] + E["largeur"]) * E["alpha"] < r["gext"], qui + "giron au mur de l'hélice")
    elif E["type_tremie"] in (et.QUART_B, et.DEMI_FUT, et.DEMI_JOUR):
        ci = "gauche" if v["sens"] == ep.GAUCHE else "droite"
        C = [mc[ci] for mc in m]
        jour = C[0] + [p for q in C[1:] for p in q[1:]]
        droit_ = [m[0][ci][0]] + [p for p in jour[1:-1]] + [m[-1][ci][-1]]
        dire(abs(sum(longueur(q) for q in C) - longueur(droit_)) < 1e-6, qui + "somme des collets")
        k = 1 if E["type_tremie"] == et.QUART_B else 2
        f = ep.distance_foulee(r, E["largeur"], v["mesure_giron"])
        S = longueur(jour) + k * math.pi * f / 2      # la foulée fait le jour, plus un quart de rond par angle
        dire(abs(S / (n - 1) - E["giron"]) < 2e-3, qui + "foulée de %.3f pour %d girons de %.3f" % (S, n - 1, E["giron"]))


def au_hasard(nb, graine):
    R, compte, t0, pire = random.Random(graine), {}, time.time(), 0.0
    for i in range(nb):
        a, b = round(R.uniform(1.6, 6.0), 2), round(R.uniform(1.6, 5.0), 2)
        v = dict(tremie_a=a, tremie_b=b, hauteur=round(R.uniform(2.4, 4.2), 2), reglement=R.choice(["individuel", "collectif", "erp", "travail", "libre"]),
                 sens=R.choice([ep.GAUCHE, ep.DROITE]), retourner=R.choice([0, 1]), jeu=R.choice([0.0, 0.02]),
                 depart=R.choice([et.AUTO, et.AUTO, et.LONG, et.COURT]), mesure_giron=R.choice([k for k, _l in ep.MESURES]))
        t = time.time()
        L, non = et.proposer(v)
        pire = max(pire, time.time() - t)
        dire(len(L) + len(non) == len(et.TYPES) and all(non.values()), "un type sans réponse")
        for E in L:
            verifier(E, v, a, b)
            if E["passe"]:
                compte[E["type_tremie"]] = compte.get(E["type_tremie"], 0) + 1
    print("%d trémies en %.0f s (la plus longue : %.1f s) ; tracés conformes : %s"
          % (nb, time.time() - t0, pire, ", ".join("%s %d" % (t, compte.get(t, 0)) for t in et.ORDRE)))
    dire(all(compte.get(t) for t in et.ORDRE), "un type n'a jamais tenu : essai peu parlant")


# -- 3. Cages minimales ----------------------------------------------------------------------------
HAUTEURS = {"individuel": 2.80, "collectif": 2.80, "erp": 3.0, "travail": 3.2}


def cages(usages):
    for reg in usages:
        H = HAUTEURS[reg]
        r = ep.regle(reg)
        v = dict(tremie_a=1.5, tremie_b=1.0, hauteur=H, reglement=reg, mesure_giron=ep.MESURE_DEFAUT)
        for t in et.ORDRE:
            c = et.cage_mini(t, v)
            if c is None:
                dire(r["gext"] and t in (et.HELICE, et.QUART_B, et.DEMI_FUT, et.DEMI_JOUR), "%s %s : pas de cage trouvée" % (reg, t))
                continue
            w = dict(v, tremie_a=c[0], tremie_b=c[1])
            E, _x = et._un(t, w)
            dire(E is not None and E["passe"], "%s %s : ne tient pas dans sa cage %s" % (reg, t, c))
            # 4 cm de moins sur les deux côtés : ne tient plus
            E, _x = et._un(t, dict(v, tremie_a=c[0] - 0.04, tremie_b=c[1] - 0.04))
            dire(E is None or not E["passe"], "%s %s : tient encore 4 cm sous sa cage %s" % (reg, t, c))
            p = r["lmin"]
            if t == et.HELICE and r.get("l_fut"):
                p = r["l_fut"]
            if t in (et.DEMI_FUT, et.DEMI_JOUR):      # largeur : 2 passages + le fût ou le jour
                j = et.FUT_MINI if t == et.DEMI_FUT else et.JOUR_MINI
                dire(min(abs(x - (2 * p + j)) for x in c) < 0.0101, "%s %s : largeur de cage %s, formule %.2f" % (reg, t, c, 2 * p + j))
            if t == et.HELICE:                        # 2 x (rayon du noyau + passage)
                dire(any(abs(c[0] - 2 * (r0 + p)) < 0.03 for r0 in et.NOYAUX) or c[0] <= 2 * (et.NOYAUX[-1] + p), "%s hélice : %s" % (reg, c))
        # le droit : une longueur, connue d'avance
        c = et.cage_mini(et.DROIT, v)
        n = int(math.ceil(H / r["hmax"] - 1e-9))
        g = max(r["gmin"], 0.60 - 2 * H / n) if r["blondel"] in ep.BLOQUANTES else r["gmin"]
        dire(abs(c[0] - (n - 1) * g) < 0.0101 or c[0] < (n - 1) * g + 0.0101, "%s droit : %s au lieu de %.2f" % (reg, c, (n - 1) * g))


def contenues():
    """Une trémie qui contient la cage minimale n'est jamais refusée."""
    R = random.Random(3)
    for _i in range(12):
        v = dict(tremie_a=round(R.uniform(2, 5), 2), tremie_b=round(R.uniform(2, 4), 2), hauteur=2.9, reglement=R.choice(["individuel", "collectif", "travail"]))
        for t in et.ORDRE:
            c, (E, _x) = et.cage_mini(t, v), et._un(t, v)
            if c and c[0] <= max(v["tremie_a"], v["tremie_b"]) and c[1] <= min(v["tremie_a"], v["tremie_b"]):
                dire(E is not None and E["passe"], "%s refusé dans %.2f x %.2f, cage %s" % (t, v["tremie_a"], v["tremie_b"], c))


# -- 4. Formes d'avant, et ligne de foulée ----------------------------------------------------------
def avant():
    for forme, _lab in ep.FORMES[:5]:
        for sens in (ep.GAUCHE, ep.DROITE):
            v = droit(forme=forme, sens=sens, largeur=1.2, long_palier=1.2, jour=0.1, nb_balancees=3, nb_avant=0)
            res = ep.plan(v)
            dire([m["niveau"] for m in res["marches"]] == list(range(1, 17)), "forme %s : niveaux" % forme)
            dire(isinstance(ep.controle(v, res), list), "forme %s : contrôle" % forme)
    for pts in ([(0, 0), (4.2, 0)], [(0, 0), (2.4, 0), (2.4, 2.4)], [(0, 0), (2.2, 0), (2.2, 1.3), (0, 1.3)]):
        v = droit(forme=ep.COURBE, _foulee=pts, largeur=1.2, foulee_g=0.0, giron_min=0.10, nb_balancement=4)
        dire(not ep.bloquants(v), "ligne de foulée refusée")
        res = ep.plan(v)
        dire(len(res["marches"]) == 16 and abs(res["longueur"] - longueur(pts)) < 1e-9, "ligne de foulée : marches")
        for cote in ("gauche", "droite"):
            C = [m[cote] for m in res["marches"]]
            bord = C[0] + [p for q in C[1:] for p in q[1:]]
            dire(abs(sum(longueur(q) for q in C) - longueur(bord)) < 1e-6, "ligne de foulée : somme des marches côté " + cote)
        ep.alertes(v, res)


# -- 5. Défauts relevés en se servant de l'outil (29/12/2026) -----------------------------------------
def releves():
    # le type proposé n'a jamais de mur ni de volume plein au milieu : le jour est vide
    for a, b in ((4.0, 2.0), (3.0, 3.0)):
        for H in (2.5, 2.7, 2.8, 3.0, 3.2):
            for reg in ("individuel", "collectif", "erp", "travail", "libre"):
                v = dict(tremie_a=a, tremie_b=b, hauteur=H, reglement=reg, type_tremie=et.AUTO, forme=ep.TREMIE)
                try:
                    r = ep.plan(v)
                except et.Impossible:
                    continue
                dire(r["type_tremie"] != et.DEMI_FUT, "trémie %s x %s, %s, %s : mur au milieu proposé d'office" % (a, b, H, reg))
    # le mur d'échiffre demandé a une épaisseur de mur, et reste dans le jour
    C = [(1.0, 1.0), (3.0, 1.0), (3.0, 2.2), (1.0, 2.2)]
    aire = lambda P: abs(sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P)))) / 2.0
    dire(abs(sum(aire(P) for P in et.murs_du_jour(C, 0.15)) - (2.0 * 1.2 - 1.7 * 0.9)) < 1e-9, "mur du jour : quatre murs de 15 cm")
    dire(len(et.murs_du_jour([(0, 0), (2, 0), (2, 0.1), (0, 0.1)], 0.15)) == 1, "mur du jour étroit : un seul mur")
    # lignes de foulée à angle vif, réglages d'office : conformes
    for W, reg in ((1.2, "collectif"), (0.9, "individuel")):
        for pts in ([(0, 0), (3, 0), (3, 3)], [(0, 0), (3, 0), (3, -3)], [(0, 0), (2.4, 0), (2.4, 2.4)], [(0, 0), (3, 0), (3, 2)], [(0, 0), (2, 0), (2, 1.3), (0, 1.3)],
                    [(0, 0), (2.5, 0), (2.5, 2.5), (5, 2.5)], [(0, 0), (2.6, 0), (4.5, 1.9)]):
            v = droit(forme=ep.COURBE, _foulee=pts, largeur=W, reglement=reg, hauteur=2.8, foulee_g=0.0, giron_min=0.10, nb_balancement=4, balancement=ep.CONTINU)
            r = ep.regle(reg)
            v["nb_hauteurs"] = ep.nombre_blondel(2.8, ep.longueur_utile(v), r["hmax"], gmin=r["gmin"], gmax=r["gmax"] or 1.0)
            res = ep.plan(v)
            dire(not ep.controle(v, res), "ligne %s, %s : %s" % (pts, reg, ep.controle(v, res)))
            # girons égaux mesurés sur la foulée, marches jointives des deux côtés
            for x, y in zip(res["marches"], res["marches"][1:]):
                dire(ep._dist(x["ar_g"], y["av_g"]) < 1e-9 and ep._dist(x["ar_d"], y["av_d"]) < 1e-9, "ligne %s : marches disjointes" % (pts,))
            dire(min(min(longueur(m["gauche"]), longueur(m["droite"])) for m in res["marches"]) >= 0.06, "ligne %s, %s : collet trop étroit" % (pts, reg))
    # trop courte : l'outil dit de combien, et c'est vrai
    v = droit(forme=ep.COURBE, _foulee=[(0, 0), (1.5, 0), (1.5, 1.5)], largeur=0.9, reglement="individuel", hauteur=2.8, foulee_g=0.0, balancement=ep.CONTINU, nb_auto=1)
    dire("allonger la ligne de 0,80 m" in ep.remede_ligne(v), "remède : %s" % ep.remede_ligne(v))


if __name__ == "__main__":
    t = time.time()
    quoi = sys.argv[1] if len(sys.argv) > 1 else "tout"
    if quoi not in ("tout", "regles", "cages", "contenues", "hasard"):
        sys.exit("essai inconnu : " + quoi)
    if quoi in ("tout", "regles"):
        regles()
        avant()
        releves()
    if quoi in ("tout", "cages"):
        cages(sys.argv[2:] or ["individuel", "collectif", "erp", "travail"])
    if quoi in ("tout", "contenues"):
        contenues()
    if quoi in ("tout", "hasard"):
        au_hasard(int(sys.argv[2]) if len(sys.argv) > 2 else 20, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    print("%s, %s en %.0f s" % (quoi, "%d ÉCHEC(S)" % len(fautes) if fautes else "TOUT EST BON", time.time() - t))
    sys.exit(1 if fautes else 0)
