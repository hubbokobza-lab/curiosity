# -*- coding: utf-8 -*-
"""Essai hors Rhino du calcul de banquette (rhino/banquette_plan.py) : chaque pièce balayée doit
être un volume fermé (chaque arête partagée par deux faces), sur une droite, un L, une courbe libre
et une courbe fermée, pour toutes les options d'angles et de bouts.   python3 tools/test_banquette.py"""
from __future__ import division, print_function
import sys, os, math, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import banquette_plan as B

BASE = {"hauteur_socle": 0.10, "retrait_socle": 0.05, "hauteur_assise": 0.45, "epaisseur_coussin": 0.12,
        "hauteur_dossier": 1.0, "profondeur_assise": 0.5, "epaisseur_dossier": 0.10, "inclinaison": 8.0,
        "largeur_motif": 0.12, "relief": 0.025}


def valeurs(mod):
    def f(t, i, p):
        d = dict(BASE)
        if mod:
            d["hauteur_dossier"] = 1.0 + 0.2 * math.sin(2 * math.pi * 2 * t)
            d["profondeur_assise"] = 0.5 + 0.08 * math.cos(2 * math.pi * t)
            d["largeur_motif"] = 0.10 + 0.10 * t
        return d
    return f


def ferme(V, F):
    """Nombre d'arêtes qui ne sont pas partagées par exactement deux faces (sommets confondus soudés)."""
    cle = {}
    idx = []
    for p in V:
        k = (round(p[0], 6), round(p[1], 6), round(p[2], 6))
        idx.append(cle.setdefault(k, len(cle)))
    ar = {}
    for f in F:
        g = [idx[i] for i in f]
        g = [a for k, a in enumerate(g) if a != g[k - 1]]
        if len(set(g)) < 3:
            continue
        for k in range(len(g)):
            e = tuple(sorted((g[k], g[k - 1])))
            ar[e] = ar.get(e, 0) + 1
    return sum(1 for n in ar.values() if n != 2)


droite = {"pts": [(0, 0), (4, 0)], "coins": [], "ferme": 0}
el = {"pts": [(0, 0), (3, 0), (3, 2.5)], "coins": [1], "ferme": 0}
libre = {"pts": [(x * 0.1, 0.6 * math.sin(x * 0.1 * 1.1)) for x in range(61)], "coins": [], "ferme": 0}
carre = {"pts": [(0, 0), (4, 0), (4, 3), (0, 3)], "coins": [0, 1, 2, 3], "ferme": 1}
cercle = {"pts": [(2 * math.cos(math.radians(a)), 2 * math.sin(math.radians(a))) for a in range(0, 360, 5)],
          "coins": [], "ferme": 1}
serre = {"pts": [(0.4 * math.cos(math.radians(a)), 0.4 * math.sin(math.radians(a))) for a in range(0, 181, 5)],
         "coins": [], "ferme": 0}

mauvais = 0
n = 0
t0 = time.time()
for nom, tr in (("droite", droite), ("L", el), ("libre", libre), ("carré", carre), ("cercle", cercle)):
    for inv in (0, 1):
        for angle in B.ANGLES:
            for bout in B.BOUTS:
                for md, ma in (("lisse", "lisse"), ("cannelures", "coussins"), ("capitonne", "lisse")):
                    for mod in ((0, 1) if md == "cannelures" else (0,)):
                        v = {"trace": tr, "inverser": inv, "angle": angle, "rayon": 0.3, "debut": bout, "fin": bout,
                             "motif_dossier": md, "motif_assise": ma, "passepoil": 1, "boutons": 1, "appui": "socle",
                             "_module": mod, "coussins_poses": 1, "coussins_entraxe": 0.6, "coussins_taille": 0.45,
                             "biseau_largeur": 0.25, "angle_bloc_avant": 0.8, "angle_bloc_apres": 0.8}
                        r = B.plan(v, valeurs(mod), True)
                        n += 1
                        if r["refus"]:
                            if not (nom == "cercle" and inv == 0) and nom != "carré":
                                print("REFUS inattendu", nom, inv, angle, bout, r["refus"])
                                mauvais += 1
                            continue
                        for pn, _c, V, F in r["pieces"]:
                            if pn == "boutons":
                                continue
                            o = ferme(V, F)
                            if o:
                                mauvais += 1
                                print("OUVERT", nom, "inv", inv, angle, bout, md, "mod", mod, pn, o)
r = B.plan({"trace": serre, "inverser": 0}, valeurs(0))
print("demi-cercle de 40 cm, assise dedans :", r["refus"] or "ACCEPTÉ (anormal)")
r = B.plan({"trace": {"pts": [(0, 0), (2, 0), (2, 0.5), (4, 0.5)], "coins": [1, 2], "ferme": 0}, "inverser": 0}, valeurs(0))
print("baïonnette de 50 cm :", r["refus"] or "ACCEPTÉ")
r = B.plan({"trace": cercle, "inverser": 0, "motif_dossier": "cannelures"}, valeurs(0))
print("cercle :", r["refus"] or r["infos"])
# coussins posés : fosse carrée de 4 m (assise dedans), 4 côtés garnis, aucun coussin dans un angle
fosse = {"pts": [(0, 0), (4, 0), (4, 4), (0, 4)], "coins": [0, 1, 2, 3], "ferme": 1}
bas = dict(BASE, hauteur_assise=0.34, profondeur_assise=0.78, hauteur_dossier=0.66, epaisseur_dossier=0.22,
           inclinaison=16.0, epaisseur_coussin=0.20, hauteur_socle=0.05, largeur_motif=0.85, relief=0.03)
r = B.plan({"trace": fosse, "motif_dossier": "coussins", "motif_assise": "coussins", "appui": "socle",
            "coussins_poses": 1, "coussins_entraxe": 0.62, "coussins_taille": 0.48}, lambda t, i, p: bas)
print("fosse carrée de 4 m :", r["refus"] or r["infos"])
if r["refus"] or not r["infos"]["coussins"] or any(ferme(V, F) for pn, _c, V, F in r["pieces"]):
    mauvais += 1
    print("DÉFAUT fosse")

# modulation par l'interface (objet continu : M.loi sans indice, comme M.valeur), bornes respectées
import gdl_modulation as M
mod = {"actif": 1, "modules": [], "liens": []}
m = M.nouveau_module("lfo", mod["modules"])
m.update({"forme": "sinus", "periodes": 2.0, "bipolaire": 1})
mod["modules"].append(m)
mod["liens"].append(M.nouveau_lien(m["nom"], "banquette", "hauteur_dossier", M.cible("hauteur_dossier", "", 0.85, 1.28, unite="m")[2]))
vals = {"modulation": mod}
loi = M.loi(vals, courbe=[[x, y, 0.0] for x, y in libre["pts"]])
hs = [loi("banquette", None, None, k / 40.0, 0.0, dict(BASE), None)["hauteur_dossier"] for k in range(41)]
hv = [M.valeur(vals, "banquette", "hauteur_dossier", k / 40.0, base=1.0) for k in range(41)]
print("modulation : hauteur du dossier de %.2f à %.2f m" % (min(hs), max(hs)))
if hs != hv or min(hs) < 0.85 - 1e-9 or max(hs) > 1.28 + 1e-9 or max(hs) - min(hs) < 0.3:
    mauvais += 1
    print("DÉFAUT modulation")
print("%d cas, %d défauts, %.1f s" % (n, mauvais, time.time() - t0))
sys.exit(1 if mauvais else 0)
