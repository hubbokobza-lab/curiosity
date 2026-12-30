# -*- coding: utf-8 -*-
"""Façades de cuisine dessinées en code (rhino/cuisine_facades.py), hors de Rhino.

    python3 -B tools/test_cuisine_facades.py

Chaque meuble, à chaque modèle de façade, chaque prise de main et chaque découpe : morceaux fermés, faces tournées
vers le dehors, rien que des quadrilatères, le meuble dans sa case. Puis les règles : prise de main qui ne va pas
avec la façade, meubles hauts sans poignée, poignée incrustée ramenée dans une petite façade.
"""
from __future__ import print_function
import math
import os
import sys

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
import cuisine_facades as F

ERREURS = []


def verifie(ok, texte):
    print(("ok   " if ok else "ÉCHEC ") + texte)
    if not ok:
        ERREURS.append(texte)


def meubles(r):
    out = [("bas %s %g" % (d, l), F.module_bas(l, r, d), l) for d, _l in F.DECOUPES + [("integre", "")] for l in (0.3, 0.45, 0.6, 0.9, 1.2)]
    out += [("haut %g" % l, F.module_haut(l, r), l) for l in (0.3, 0.6, 0.9)]
    out += [("sur hotte %g" % l, F.sur_hotte(l, r), l) for l in (0.6, 0.9)]
    out += [("colonne %g four %d" % (l, f), F.module_colonne(l, r, f), l) for l in (0.45, 0.6, 0.9) for f in (0, 1)]
    out += [("fileuse", F.fileuse(0.07, r), 0.07), ("coin bas", F.coin_bas(r), None), ("coin haut", F.coin_haut(r), None),
            ("étagère", F.etagere(0.6, r), 0.6), ("joue", F.joue(r), F.JOUE)]
    return out


fautes, n, faces_max = [], 0, (0, "")
for fa, _l in F.FACADES:
    for pr, _l in F.PRISES:
        for teinte in (F.COMME, "laiton"):
            for reglages in ({}, {"hauteur_plinthe": 0.0, "hauteur_bas": 0.75, "profondeur": 0.55, "hauteur_hauts": 0.4}):
                r = F.reglages(dict(reglages, facades=fa, prise=pr, teinte_prises=teinte))
                for nom, lot, l in meubles(r):
                    if lot.faces() > faces_max[0]:
                        faces_max = (lot.faces(), "%s, %s, %s" % (nom, fa, pr))
                    for S, Fa, mat, piece in lot.morceaux:
                        n += 1
                        if F.ouvertures(S, Fa) or F.volume(S, Fa) <= 0 or any(len(f) != 4 for f in Fa):
                            fautes.append((fa, pr, nom, piece))
                    if l is not None:
                        a, b = lot.boite_hors_tout()
                        if a[0] < -1e-9 or b[0] > l + 1e-9 or b[1] > 1e-9 or a[1] < -(max(r["prof"], r["ph"]) + 0.04):
                            fautes.append((fa, pr, nom, "hors de sa case", a, b))
verifie(not fautes, "%d morceaux fermés, bien orientés, en quadrilatères, chaque meuble dans sa case%s"
        % (n, " : %s" % fautes[:4] if fautes else ""))
fautes = []
for fa, _l in F.FACADES:                   # hotte encastrée : le meuble au-dessus continue ses voisins et cache le corps de la hotte
    for hh in (0.4, 0.7, 1.0):
        for ph in (0.3, 0.35, 0.45):
            r = F.reglages({"facades": fa, "hauteur_hauts": hh, "profondeur_hauts": ph})
            (a, b), (va, vb) = F.sur_hotte(0.6, r).boite_hors_tout(), F.module_haut(0.6, r).boite_hors_tout()
            dos = max(max(p[1] for p in S) for S, _F, m_, _p in F.sur_hotte(0.6, r).morceaux if m_ == "facade" and _p != "joue")
            if abs(b[2] - vb[2]) > 0.002 or abs(a[1] - va[1]) > 1e-6 or not F.BANDEAU <= a[2] < F.BANDEAU + 0.005 or dos > -F.corps_de_hotte(r):
                fautes.append((fa, hh, ph, a, b, va, vb, dos))
            bas = min(min(p[2] for p in S) for S, _F, m_, _p in F.sur_hotte(0.6, r).morceaux if _p in ("caisson", "joue"))
            if bas < F.CORPS_HOTTE:
                fautes.append((fa, hh, ph, "caisson dans la hotte", bas))
verifie(not fautes, "meuble au-dessus de la hotte encastrée : même dessus et même façade que ses voisins, corps de la hotte caché%s" % (" : %s" % (fautes[:2],) if fautes else ""))
verifie(faces_max[0] <= 4000, "meuble le plus lourd : %d faces (%s)" % faces_max)

# îlot, jambage : géométrie pure
import gdl_cuisine_plan as C
pts = [(0.0, 0.0), (2.4, 0.0)]
fautes = []
for dos, _l in F.DOS:
    for jb, _l in F.BOUTS:
        v = {"facades": "montants", "prise": "levre", "ilot": 1, "dos": dos, "jambage": jb, "assises": 0.3}
        r = F.reglages(v, {"ep": 0.04, "deb": 0.02})
        disp = C.accorder(None, pts, r["prof"], r["angle"], "plaques")
        plans, lots, credences = F.plan_de_travail(C, pts, disp, r)
        for lot, _o, _d in lots:
            for S, Fa, _m, piece in lot.morceaux:
                if F.ouvertures(S, Fa) or F.volume(S, Fa) <= 0 or any(len(f) != 4 for f in Fa):
                    fautes.append((dos, jb, piece))
        if credences or len(plans) != 1:
            fautes.append((dos, jb, "plan"))
        haut, bas, _r = plans[0]
        yb = F.epaisseur_dos(r) + 0.3
        if abs(max(p[1] for p in haut) - yb) > 1e-9 or abs(min(p[1] for p in haut) + 0.62) > 1e-9:
            fautes.append((dos, jb, "profondeur du plan", haut))
        xh, xb = max(p[0] for p in haut), max(p[0] for p in bas)
        if jb in ("fin", "deux") and not (abs(xh - 2.44) < 1e-9 and abs(xb - 2.4) < 1e-9):
            fautes.append((dos, jb, "onglet", xh, xb))
        if jb == "aucun" and abs(xh - xb) > 1e-9:
            fautes.append((dos, jb, "bout droit"))
verifie(not fautes, "îlot : dos, flancs et retombées fermés en quadrilatères, plan à la bonne profondeur, onglet net %s" % fautes[:3])
types = [m["type"] for m in C.accorder(None, pts, 0.6, 1.0, "evier")["troncons"][0]]
verifie("evier" in types and "frigo" not in types and "lave_vaisselle" not in types, "îlot composé : des meubles bas et l'évier (%s)" % types)
mur = F.reglages({"facades": "lisse", "jambage": "fin"}, {"ep": 0.02})
plans, lots, cred = F.plan_de_travail(C, pts, C.accorder(None, pts, 0.6, 1.0), mur)
verifie(len(cred) == 1 and len(lots) == 1 and max(p[0] for p in plans[-1][0]) > 2.4, "linéaire contre un mur : retombée au bout, crédence gardée")

# arrondis : meubles de bout et d'angle, contours, crédence
def sains(lot):
    return [q for S, Fa, _m, q in lot.morceaux if F.ouvertures(S, Fa) or F.volume(S, Fa) <= 0 or any(len(f) != 4 for f in Fa)]


fautes, n = [], 0
for fa, _l in F.FACADES:
    for pr in F.COMPATIBLE[fa]:
        for rm in (0.1, 0.3, 0.55):
            r = F.reglages({"facades": fa, "prise": pr, "angles_arrondis": 1, "bouts_arrondis": "deux", "rayon_meubles": rm})
            for nom, lot in [("bout %s %g %s" % (b, l, d), F.module_bout(l, r, b, d)) for b in ("debut", "fin") for l in (0.3, 0.6, 0.9)
                             for d in ("portes", "casseroliers")] + [("coin", F.coin_bas(r)), ("coin haut", F.coin_haut(r))]:
                n += len(lot.morceaux)
                a, b = lot.boite_hors_tout()
                if sains(lot) or (nom[:4] == "bout" and (a[0] < -0.036 or b[0] > float(nom.split()[2]) + 0.036 or b[1] > 1e-9)):
                    fautes.append((fa, pr, rm, nom, sains(lot)[:2], a, b))
verifie(not fautes, "meubles de bout et d'angle arrondis : %d morceaux fermés, en quadrilatères %s" % (n, fautes[:2]))
c = F.arrondir([(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)], {1: 0.3})
verifie(len(c) == 16 and abs(F._aire(c) - (2.0 - 0.09 * (1 - 3.14159265 / 4))) < 1e-3, "sommet arrondi : arc tangent, bonne aire")
for bouts in (["debut"], ["fin"], ["debut", "fin"]):
    for tr in ([(0.0, 0.0), (2.4, 0.0)], [(0.0, 0.0), (2.4, 0.0), (2.4, -2.0)]):
        lot = F.credence_arrondie(C.bande(tr, 0.0, sum(s[2] for s in C.segments(tr)), 0.02), 0.38, 0.15, bouts)
        verifie(not sains(lot) and abs(lot.boite_hors_tout()[1][2] - 0.38) < 1e-9, "crédence arrondie %s, %d murs" % (bouts, len(tr) - 1))
v = {"facades": "lisse", "prise": "gorge", "bouts_arrondis": "fin", "angles_arrondis": 1, "rayon_meubles": 0.3}
r = F.reglages(v, {"ep": 0.02, "deb": 0.02})
trace = [(0.0, 0.0), (3.6, 0.0), (3.6, -2.7)]
disp = C.accorder(None, trace, 0.6, 1.0)
disp["troncons"][1] = [C.module("bas", 0.6), C.module("bas", 0.6), C.module("bas", 0.45), C.module("fileuse", 0.05)]
plans, lots, cred = F.plan_de_travail(C, trace, disp, r)
ronds = F.bouts_arrondis(C, trace, C.placements(trace, disp, 0.6, 1.0)[0], r)
verifie(sorted(str(x) for x in ronds.values()) == ["('fin', 0.5)", "None"] and len(plans[-1][2]) == 2,
        "bout arrondi : la fileuse est reprise par le meuble, le plan suit le bout et l'angle (%s)" % plans[-1][2])

# angle de transition : morceaux sains, ni chevauchement ni jour, portes et tiroirs voisins ouverts sans heurt
def separes(P, Q, eps=1e-4):
    """Vrai si deux polygones convexes ne se recouvrent pas (axes séparateurs)."""
    for A in (P, Q):
        for i in range(len(A)):
            u = (A[i][1] - A[i - 1][1], A[i - 1][0] - A[i][0])
            l = math.hypot(*u)
            if l < 1e-9:
                continue
            a = [(p[0] * u[0] + p[1] * u[1]) / l for p in P]
            b = [(p[0] * u[0] + p[1] * u[1]) / l for p in Q]
            if min(a) > max(b) - eps or min(b) > max(a) - eps:
                return True
    return False


def en_place(o, d, P):
    return [(o[0] + d[0] * x - d[1] * y, o[1] + d[1] * x + d[0] * y) for x, y in P]


def coin_de(deg, L=3.0):
    a = math.radians(deg)
    return [(-L, 0.0), (0.0, 0.0), (L * math.cos(a), L * math.sin(a))]


TRACES = [("%d" % s, coin_de(s)) for q in range(30, 151, 15) for s in (-q, q)]
TRACES += [("%d, presque droit" % s, coin_de(s)) for s in (-8, -2, 2, 8)]
TRACES += [("L", [(0, 0), (3.6, 0), (3.6, -2.4)]), ("U", [(0, -2.4), (0, 0), (3.2, 0), (3.2, -2.4)]), ("Z", [(0, 0), (2.7, 0), (2.7, -2.2), (5.2, -2.2)]),
           ("Z étroit", [(0, 0), (2.7, 0), (2.7, -0.9), (5.2, -0.9)]), ("U court", [(0, -2.4), (0, 0), (1.45, 0), (1.45, -2.4)])]
fautes, chocs, jours, n, essais = [], [], [], 0, 0
for sortant in ("vif", "coupe", "arrondi"):
    for fa, pr in (("lisse", "gorge"), ("lisse", "barre"), ("montants", "levre"), ("cannelee", "bouton"), ("tasseaux", "aucune")):
        r = F.reglages({"facades": fa, "prise": pr, "angles": "transition", "angle_sortant": sortant, "decoupe": "casseroliers"})
        p, sa = r["prof"], r["angle"].saillie
        for nom, pts in TRACES:
            essais += 1
            pts = C.normaliser(pts)
            disp = C.accorder(None, pts, p, r["angle"])
            mods, coins = C.placements(pts, disp, p, r["angle"])
            rect = lambda q, y0, y1, x0=0.0, x1=None: en_place(q["o"], q["d"], [(x0, y0), (float(q["m"]["l"]) if x1 is None else x1, y0),
                                                                                (float(q["m"]["l"]) if x1 is None else x1, y1), (x0, y1)])
            poses = [q for q in mods if not q.get("absorbe")]
            pleins = [(("m", q["i"], q["k"]), [rect(q, -p, 0.0)]) for q in poses]
            for c in coins:
                for haut in (False, True):
                    for S, Fa, mat, piece in F.coin_transition(r, c, "casseroliers", haut).morceaux:
                        n += 1
                        if F.ouvertures(S, Fa) or F.volume(S, Fa) <= 0 or any(len(f) != 4 for f in Fa):
                            fautes.append((nom, fa, sortant, piece))
                contour, _cotes = F.plan_angle(r, c)
                if contour:
                    pleins.append((("c", c["c"]), [[contour[0], contour[i], contour[i + 1]] for i in range(1, len(contour) - 1)
                                                   if abs(F._aire([contour[0], contour[i], contour[i + 1]])) > 1e-6]))
                # la face de la pièce commence et finit exactement où celles des voisins s'arrêtent
                face = contour[2:-1] or None
                for t, bout in ((c["i"], 0), (c["j"], 1)):
                    v = [q for q in poses if q["i"] == t]
                    if v and face:
                        q = v[-1] if bout == 0 else v[0]
                        g = rect(q, -p, 0.0)[1 if bout == 0 else 0]
                        f = face[0] if bout == 0 else face[-1]
                        if math.hypot(g[0] - f[0], g[1] - f[1]) > 1e-6:
                            jours.append((nom, fa, sortant, c["c"], g, f))
            for i, (ka, A) in enumerate(pleins):
                for kb, B in pleins[i + 1:]:
                    if any(not separes(a, b) for a in A for b in B):
                        chocs.append(("chevauchement", nom, fa, sortant, ka, kb))
            # une porte à la fois, charnière d'un côté ou de l'autre, entrouverte puis à 90 degrés ; un tiroir tiré de 50 cm
            for c in coins:
                # presque droit : comme entre deux meubles d'un mur droit, où la poignée est loin de la charnière
                sa = 0.0 if c["nature"] == "onglet" else r["angle"].saillie
                for t, autre, bout in ((c["i"], c["j"], -1), (c["j"], c["i"], 0)):
                    v = [q for q in poses if q["i"] == t]
                    if not v or v[bout]["m"]["type"] == "fileuse":
                        continue
                    q = v[bout]
                    l = float(q["m"]["l"])
                    fermes = [P for k, L_ in pleins if k == ("c", c["c"]) for P in L_] + [rect(w, -p - sa, 0.0) for w in poses if w["i"] == autre]
                    w = l / 2.0 if l > 0.65 else l
                    ouverts = [[(0.0, -p - 0.5 - sa), (l, -p - 0.5 - sa), (l, -p), (0.0, -p)]]
                    for x0, s in ((0.0, 1.0), (l, -1.0)):
                        for deg in (30, 60, 90):
                            b = math.radians(deg)
                            u, e = (s * math.cos(b), -math.sin(b)), (-s * math.sin(b), -math.cos(b))    # le long du vantail ; vers sa face vue
                            h = F.E + sa
                            a0 = (x0 + (s * F.E if deg == 90 else 0.0), -p)
                            ouverts.append([a0, (a0[0] + u[0] * w, a0[1] + u[1] * w), (a0[0] + u[0] * w + e[0] * h, a0[1] + u[1] * w + e[1] * h),
                                            (a0[0] + e[0] * h, a0[1] + e[1] * h)])
                    for P in ouverts:
                        if any(not separes(en_place(q["o"], q["d"], P), B, 1e-3) for B in fermes):
                            chocs.append(("ouverture", nom, fa, pr, sortant, t))
                            break
verifie(not fautes, "angle de transition : %d morceaux fermés, en quadrilatères%s" % (n, " : %s" % fautes[:3] if fautes else ""))
verifie(not jours, "angle de transition : aucun jour entre la pièce et les meubles voisins%s" % (" : %s" % jours[:3] if jours else ""))
verifie(not chocs, "%d linéaires en L, U et Z, angles de 30 à 150 degrés : ni chevauchement, ni porte ou tiroir voisin qui heurte%s"
        % (essais, " : %d, %s" % (len(chocs), chocs[:6]) if chocs else ""))
r = F.reglages({"facades": "lisse", "angles": "transition"})
messages = [C.alertes_angles(C.normaliser(q), 0.6, r["angle"]) for _n, q in TRACES[-5:]]
verifie(not messages[0] and not messages[1] and messages[3] and messages[4], "segment trop court : fermé par un fileur, et la fenêtre le dit (%s)" % messages[3][0])
verifie(C.coins_du_trace([(0, 0), (3, 0), (3, -3)]) == [("angle", 1.0, 1.0)] and "mini" not in dir(F.reglages({})["angle"]),
        "sans le réglage (cuisine déjà posée) : les meubles d'angle d'avant")

# table de cuisson : dans son meuble, rien sous le plan ni devant la façade
fautes = []
for l in (0.6, 0.8, 0.9):
    for reg in ({}, {"profondeur": 0.5, "epaisseur": 0.02}, {"epaisseur": 0.08}):
        r = F.reglages(dict(reg, facades="lisse"))
        lot = F.table_cuisson(l, r)
        a, b = lot.boite_hors_tout()
        x0, x1, y0, y1 = F.plaque(l, r)
        t = F.decoupe_plaque(l, r)
        if (a[0] < 0 or b[0] > l or a[1] < -r["prof"] + 0.03 or b[1] > -0.02 or a[2] < r["H"] or b[2] > r["H"] + r["ep"] + 0.006
                or not (x0 < t[0] < t[1] < x1 and y0 < t[2] < t[3] < y1)
                or any(F.ouvertures(S, Fa) or F.volume(S, Fa) <= 0 or any(len(q) != 4 for q in Fa) for S, Fa, _m, _p in lot.morceaux)):
            fautes.append((l, reg, a, b))
verifie(not fautes, "table de cuisson : posée sur le plan, son corps dans l'épaisseur, le verre couvre la découpe %s" % fautes[:2])

# image du plan : à l'échelle, sans rupture au pli du chant ni de la retombée, et le fil descend dans la retombée
fautes = []
for nom, pts in (("droit", [(0, 0), (2.4, 0)]), ("tourné", [(1, 1), (1 + 1.8, 1 + 2.4)]), ("L", [(0, 0), (3.6, 0), (3.6, -2.4)])):
    r = F.reglages({"facades": "lisse", "jambage": "deux", "ilot": 0})
    disp = C.accorder(None, pts, 0.6, r["angle"], "plaques")
    rep, haut = F.repere_plan(pts), r["H"] + r["ep"]
    _plans, lots, _c = F.plan_de_travail(C, pts, disp, r)
    n = 0
    for lot, o, d in lots:
        for S, Fa, mat, piece in lot.morceaux:
            if piece != "jambage":
                continue
            n += 1
            S2, F2, UV = F.plaquer_plan(S, Fa, lot.fil[0], lot.fil[1], True, lot.fil[2])
            for f in F2:
                for i in range(4):
                    p, q = f[i], f[(i + 1) % 4]
                    vrai = math.sqrt(sum((S2[p][k] - S2[q][k]) ** 2 for k in range(3)))
                    if abs(math.hypot(UV[p][0] - UV[q][0], UV[p][1] - UV[q][1]) - vrai) > 1e-6 and abs(F.gdl_fil._normale([S2[j] for j in f])[2]) < 1e-6:
                        fautes.append((nom, "échelle", vrai))
                for j in f:                     # arête commune avec le dessus : la même image
                    x, y, z = S2[j]
                    if abs(z - haut) < 1e-9 and abs(F.gdl_fil._normale([S2[m] for m in f])[2]) < 0.1:
                        w = (o[0] + d[0] * x - d[1] * y, o[1] + d[1] * x + d[0] * y, z)
                        sens = lot.fil[2][0][0]
                        if abs(x * sens - r["ep"]) < 1e-9:
                            t = F.fil_du_plan(w, (0, 0, 1), rep, haut)
                            if math.hypot(t[0] - UV[j][0], t[1] - UV[j][1]) > 1e-6:
                                fautes.append((nom, "rupture", t, UV[j]))
    if not n:
        fautes.append((nom, "pas de retombée"))
for d in ((1, 0), (0.6, 0.8)):
    rep = ((0.0, 0.0), d)
    for s in (1, -1):                           # chant avant, chant arrière
        m = (d[1] * s, -d[0] * s, 0.0)
        p = (d[0] * 0.7 + m[0] * 0.3, d[1] * 0.7 + m[1] * 0.3)
        a, b = F.fil_du_plan(p + (0.94,), (0, 0, 1), rep, 0.94), F.fil_du_plan(p + (0.94,), m, rep, 0.94)
        c = F.fil_du_plan(p + (0.90,), m, rep, 0.94)
        if math.hypot(a[0] - b[0], a[1] - b[1]) > 1e-9 or abs(math.hypot(c[0] - b[0], c[1] - b[1]) - 0.04) > 1e-9 or abs(c[1] - b[1]) > 1e-9:
            fautes.append(("chant", d, s))
verifie(not fautes, "image du plan de travail : échelle vraie, continue sur les chants et dans la retombée %s" % fautes[:3])
# plan en bois à angles : une pièce par mur, coupée d'onglet, le fil dans le sens du mur
fautes, n = [], 0
aire = lambda c: abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(c, c[1:] + c[:1]))) / 2.0
for angle in (-135, -110, -90, -60, -30, 30, 60, 90, 110, 135):
    for sortant in ("vif", "pan", "arrondi"):
        for angles in ("transition", "meuble"):
            for u in (0, 1):
                a = math.radians(angle)
                pts = [(0.0, 0.0), (3.0, 0.0), (3.0 + 3.2 * math.cos(a), 3.2 * math.sin(a))]
                if u and abs(angle) in (60, 90):
                    pts.append((pts[-1][0] + 3.0 * math.cos(2 * a), pts[-1][1] + 3.0 * math.sin(2 * a)))
                r = F.reglages({"facades": "lisse", "angles": angles, "angle_sortant": sortant, "teinte_plan": "noyer", "joues": "deux", "angles_arrondis": 1,
                                "jambage": "fin" if u else "aucun", "teinte_facades": "blanc", "rayon_plan": 0.1}, {"deb": 0.02})
                for plan in F.plan_de_travail(C, pts, C.accorder(None, pts, 0.6, r["angle"]), r)[0]:
                    n += 1
                    q = F.branches_plan(pts, plan)
                    tout = aire(F.arrondir(plan[0], plan[2], 48))
                    parts = [aire(F.arrondir(h, R, 24)) for h, _b, R, _t, _s in q]
                    if abs(sum(parts) - tout) > 2e-4 or min(parts) < 0.05:
                        fautes.append((angle, sortant, angles, u, "aire", tout, parts))
                    if any(len(h) != len(b) for h, b, _R, _t, _s in q) or len(set(x[4] for x in q)) != len(q) or None in [x[4] for x in q]:
                        fautes.append((angle, sortant, angles, u, "branches", [x[4] for x in q]))
                    murs = sum(1 for v in pts[1:-1] if any(math.hypot(v[0] - p[0], v[1] - p[1]) < 1e-6 for p in plan[0]))
                    if len(q) != murs + 1:
                        fautes.append((angle, sortant, angles, u, "coupes", len(q), murs))
verifie(n > 100 and not fautes, "plan en bois : une pièce par mur, sans perte de matière, sur %d plans (%d fautes) %s" % (n, len(fautes), fautes[:3]))
pts = [(0, 0), (3, 0), (3, -3)]
r = F.reglages({"facades": "lisse", "teinte_plan": "noyer", "angles": "transition"})
plan = F.plan_de_travail(C, pts, C.accorder(None, pts, 0.6, r["angle"]), r)[0][0]
carre = lambda x, y, c: [(x - c, y - c), (x + c, y - c), (x + c, y + c), (x - c, y + c)]
verifie([x[3] for x in F.branches_plan(pts, plan, [carre(1, -0.3, 0.2), carre(2.7, -2, 0.2)])] in ([[0], [1]], [[1], [0]])
        and len(F.branches_plan(pts, plan, [carre(2.7, -0.3, 0.2)])) == 1, "plan en bois : chaque découpe va à sa pièce, et l'onglet n'en traverse aucune")
verifie(not F.reglages({"facades": "lisse", "teinte_plan": "travertin"})["plan_bois"] and not F.reglages({"teinte_plan": "noyer"})["plan_bois"],
        "plan de pierre et cuisine d'origine : un seul morceau, comme avant")

r = F.reglages({"facades": "lisse"})
verifie(all(any(p == "joue" and m == "facade" for _S, _F, m, p in lot.morceaux) for lot in (F.module_colonne(0.6, r), F.module_haut(0.6, r))),
        "côtés des colonnes et des meubles hauts dans la teinte des façades")

# fil du bois : chaque morceau le long de son plus grand côté, échelle vraie, façades réglables et continues
import gdl_fil


def etire(S, F, UV):
    """Plus grand écart entre une arête et sa longueur sur l'image."""
    pire = 0.0
    for f in F:
        for i, j in zip(f, f[1:] + f[:1]):
            a = sum((S[i][q] - S[j][q]) ** 2 for q in range(3)) ** 0.5
            b = sum((UV[i][q] - UV[j][q]) ** 2 for q in range(2)) ** 0.5
            pire = max(pire, abs(a - b))
    return pire


def long_du_fil(S, F, UV, axe):
    """Toute arête parallèle à l'axe donné est parallèle au fil de l'image, hors des bouts du morceau."""
    for f in F:
        for i, j in zip(f, f[1:] + f[:1]):
            d = [abs(S[i][q] - S[j][q]) for q in range(3)]
            if d[axe] > 1e-6 and sum(d) - d[axe] < 1e-9 and abs(abs(UV[i][1] - UV[j][1]) - d[axe]) > 1e-9:
                return False
    return True


for nom, dims, axe in (("montant", (0.02, 0.02, 0.8), 2), ("traverse", (0.9, 0.02, 0.03), 0), ("plinthe en retour", (0.02, 0.9, 0.1), 1), ("joue", (0.02, 0.6, 0.9), 2)):
    S_, F_, UV_ = gdl_fil.poser(*F.boite(0.0, dims[0], 0.0, dims[1], 0.0, dims[2]))
    verifie(etire(S_, F_, UV_) < 1e-9 and long_du_fil(S_, F_, UV_, axe), "fil du bois : %s le long de son plus grand côté, à l'échelle" % nom)
pire, n = 0.0, 0
for fa, _l in F.FACADES:
    for fil in ("vertical", "horizontal"):
        r = F.reglages({"facades": fa, "prise": F.COMPATIBLE[fa][0], "fil_facades": fil, "angles_arrondis": 1, "rayon_meubles": 0.3})
        for lot in (F.module_bas(0.6, r, "casseroliers"), F.coin_bas(r), F.module_bout(0.6, r)):
            for S_, F_, m_, p_, UV_ in lot.habille(r, set(["facade"])):
                if m_ == "facade":
                    n += len(F_)
                    pire = max(pire, etire(S_, F_, UV_))
verifie(pire < 0.004, "fil du bois : façades planes, cintrées, à cadre, à l'échelle vraie (%d faces, écart %.1f mm)" % (n, pire * 1000))
r = F.reglages({"facades": "lisse", "prise": "gorge", "fil_facades": "horizontal"})
a, b = [[c for c in F.module_bas(0.6, r, "casseroliers").habille(r, set(["facade"]), s) if c[2] == "facade"][0] for s in (0.0, 0.6)]
fa = max(c[1] for c in a[4]); fb = min(c[1] for c in b[4] if c[1] > 0.3)
verifie(abs(fa - 0.6) < 0.03 and abs(fb - 0.6) < 0.03, "fil horizontal : l'image continue d'un meuble au suivant (%.3f, %.3f)" % (fa, fb))
verifie(F.sens_du_fil(r, "facade_colonnes", "facade")[0] == gdl_fil.DEBOUT and F.sens_du_fil(r, "facade", "facade")[0] == gdl_fil.COUCHE
        and F.sens_du_fil(r, "facade", "montant")[0] is None, "colonnes toujours debout, montants selon leur longueur")

# évier sous plan : cuve fermée, dans le meuble, sous une découpe plus petite qu'elle
r = F.reglages({"facades": "lisse", "prise": "gorge", "evier_pose": "sous_plan"}, {"ep": 0.02})
for l in (0.45, 0.6, 0.8, 1.2):
    lot, bas = F.evier_sous_plan(l, r), F.module_bas(l, r, "portes", evier=True)
    x0, x1, y0, y1 = F.cuve(l, r)
    a, b = lot.boite_hors_tout()
    coupe = [1 for S_, _F, m_, _p in bas.morceaux if m_ == "caisson" and max(p[2] for p in S_) > r["H"] - F.CUVE
             and max(p[0] for p in S_) > x0 and min(p[0] for p in S_) < x1 and max(p[1] for p in S_) > y0 and min(p[1] for p in S_) < y1]
    verifie(r["sous_plan"] and not sains(lot) and not sains(bas) and not coupe and 0 < a[0] and b[0] < l and x1 - x0 > 0.3 and y1 < -0.05
            and a[2] > r["H"] - 0.21, "évier sous plan, meuble de %g cm : cuve libre, morceaux fermés" % (l * 100))

# une façade et une teinte par groupe
v = {"facades": "lisse", "prise": "cuvette", "teinte_facades": "noyer", "facades_hauts": "cannelee", "teinte_hauts": "blanc", "teinte_colonnes": "sauge"}
r, coul = F.reglages(v), F.couleurs(v)
verifie(F.pour(r, "hauts")["facade"] == "cannelee" and F.pour(r, "hauts")["prise"] == "chant" and F.pour(r, "colonnes")["facade"] == "lisse"
        and r["prise"] == "cuvette", "façade par groupe : la prise de main s'accorde à celle du groupe, comme les bas à défaut")
mats = set(m for _S, _F, m, _p in F.teinter(F.module_haut(0.6, F.pour(r, "hauts")), "hauts").morceaux)
verifie(mats == set(["facade_hauts", "caisson"]) and coul["facade_hauts"] == F.couleur(F.TEINTES, "blanc") and coul["prise_colonnes"] == coul["facade_colonnes"]
        == F.couleur(F.TEINTES, "sauge") and F.couleurs({"teinte_facades": "noyer"})["facade_hauts"] == coul["facade"], "teinte par groupe (%s)" % sorted(mats))

r = F.reglages({"facades": "lisse", "prise": "gorge"})
lot = F.module_bas(0.6, r, "tiroirs")
z = sorted(set(round(min(p[2] for p in S), 4) for S, _F, mat, _p in lot.morceaux if mat == "gorge"))
verifie(len(z) == 3 and abs(z[-1] - (0.9 - F.GORGE)) < 1e-6, "trois tiroirs à gorge : une gorge sous le plan, une entre chaque tiroir (%s)" % z)
a, b = F.module_bas(0.6, r).boite_hors_tout()
verifie(abs(a[1] + 0.6) < 1e-9 and abs(b[2] - 0.9) < 1e-9 and abs(a[2]) < 1e-9, "meuble bas : 60 cm de profondeur façade comprise, 90 cm de haut")
a, b = F.module_colonne(0.6, r).boite_hors_tout()
verifie(abs(b[2] - (0.9 + 0.04 + 0.6 + 0.7)) < 1e-9, "colonne alignée sur le dessus des meubles hauts (%.2f m)" % b[2])
verifie(len(F.module_bas(0.9, r).morceaux) == len(F.module_bas(0.6, r).morceaux) + 1, "au-delà de 65 cm : deux portes")

verifie(F.reglages({"facades": "cannelee", "prise": "cuvette"})["prise"] == "chant"
        and F.reglages({"facades": "montants", "prise": "gorge"})["prise"] == "levre",
        "prise de main qui ne va pas avec la façade : remplacée (cannelée : chant ; montants : lèvre)")
verifie(all(p in [k for k, _l in F.PRISES] for ps in F.COMPATIBLE.values() for p in ps)
        and sorted(F.COMPATIBLE) == sorted(k for k, _l in F.FACADES), "chaque modèle de façade a ses prises de main permises")
verifie(F.reglages({})["facade"] == F.ORIGINE, "cuisine sans réglage de façade (posée avant la 0.5.3) : façades de la bibliothèque")
rc = F.reglages({"facades": "lisse", "prise": "cuvette", "teinte_prises": "laiton"})
haut = F.module_haut(0.6, rc)
verifie(not [1 for _S, _F, mat, _p in haut.morceaux if mat == "prise"] and haut.boite_hors_tout()[0][2] < -0.01,
        "meuble haut : pas de poignée, la porte descend sous le caisson")
bas = F.module_bas(0.6, rc)
verifie(len([1 for _S, _F, mat, _p in bas.morceaux if mat == "prise"]) == 1, "poignée incrustée en laiton : une cuvette de métal par façade")
verifie(F.place_cuvette(0.05, 0.05, 0.02, 0.02, 0.024, 0.0) is None and F.place_cuvette(0.3, 0.1, 0.29, 0.09, 0.015, 0.036) is not None,
        "poignée incrustée : ramenée dans la façade, abandonnée si la façade est trop petite")
c = F.couleurs({"teinte_facades": "noyer", "teinte_plan": "marbre"})
verifie(c["facade"] == F.couleur(F.TEINTES, "noyer") and c["prise"] == c["facade"] and c["credence"] == c["plan"] == (232, 230, 226),
        "teintes : prises de main comme les façades, crédence comme le plan, à défaut d'autre choix")
cles = [rgb for liste in (F.TEINTES, F.PLANS, F.METAUX) for _k, _l, rgb in liste]
try:
    sys.path.insert(0, ICI)
    import faux_rhino
    faux_rhino.installer()                 # un Rhino simulé, pour lire gdl_matieres
    import gdl_matieres
    manque = [rgb for rgb in cles + [F.CAISSON, F.VERRE_NOIR] if rgb not in gdl_matieres.MATERIAUX]
    verifie(not manque, "chaque teinte a son matériau de rendu%s" % (" : manque %s" % manque if manque else ""))
except Exception as ex:
    print("SAUTÉ : matériaux de rendu non relus (%s)" % ex)

# Avec le vrai RhinoCommon et IronPython, sans ouvrir Rhino (Mac, Rhino 9 installé) : sauté ailleurs
import json
import subprocess
import tempfile
import hors_rhino
if "--sans-rhinocommon" in sys.argv or hors_rhino.manque():
    print("SAUTÉ : maillages non construits avec RhinoCommon (%s)" % (hors_rhino.manque() or "demandé"))
else:
    sortie = os.path.join(tempfile.mkdtemp(), "cuisine.json")
    subprocess.call([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "cuisine.py"),
                     os.path.normpath(os.path.join(ICI, "..")), sortie], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(sortie):
        verifie(False, "RhinoCommon : le banc n'a rien rendu")
    else:
        with open(sortie) as f:
            d = json.load(f)
        verifie(not d["fautes"] and d["morceaux"] > 300, "RhinoCommon et IronPython : %d maillages valides, fermés, en quadrilatères (%d faces), "
                "image du bois posée sur %d façades%s" % (d["morceaux"], d["faces"], d["images"], " : %s" % d["fautes"][:3] if d["fautes"] else ""))

print("\n%d échec(s)" % len(ERREURS))
sys.exit(1 if ERREURS else 0)
