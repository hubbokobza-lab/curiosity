# -*- coding: utf-8 -*-
"""Essai hors Rhino des coussins réguliers (rhino/banquette_plan.py, coussins_decoupe = "reguliers") :
sur une droite, un L, un U, un arc et un carré fermé, les coussins d'une même portion droite sont
rectangulaires et tous de la même longueur, un joint les sépare, et chaque pièce est un volume fermé.
   python3 tools/test_banquette_coussins.py"""
from __future__ import division, print_function
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import banquette_plan as B

BASE = {"hauteur_socle": 0.10, "retrait_socle": 0.05, "hauteur_assise": 0.45, "epaisseur_coussin": 0.12,
        "hauteur_dossier": 1.0, "profondeur_assise": 0.5, "epaisseur_dossier": 0.10, "inclinaison": 8.0,
        "largeur_motif": 0.12, "relief": 0.025}
valeurs = lambda t, i, p: dict(BASE)


def ouvertes(V, F):
    cle, idx, ar = {}, [], {}
    for p in V:
        idx.append(cle.setdefault((round(p[0], 6), round(p[1], 6), round(p[2], 6)), len(cle)))
    for f in F:
        g = [idx[i] for i in f]
        g = [a for k, a in enumerate(g) if a != g[k - 1]]
        if len(set(g)) < 3:
            continue
        for k in range(len(g)):
            e = tuple(sorted((g[k], g[k - 1])))
            ar[e] = ar.get(e, 0) + 1
    return sum(1 for n in ar.values() if n != 2)


def arc(r, deg):
    return [(r * math.sin(math.radians(a)), r - r * math.cos(math.radians(a))) for a in range(0, deg + 1, 3)]

TRACES = [
    ("droite 4 m", {"pts": [(0, 0), (4, 0)], "coins": [], "ferme": 0}),
    ("L 3 x 2,5 m", {"pts": [(0, 0), (3, 0), (3, 2.5)], "coins": [1], "ferme": 0}),
    ("U 3 x 4 x 3 m", {"pts": [(0, 3), (0, 0), (4, 0), (4, 3)], "coins": [1, 2], "ferme": 0}),
    ("arc de 3 m de rayon", {"pts": arc(3.0, 120), "coins": [], "ferme": 0}),
    ("droite + arc + droite", {"pts": [(-2.5, 0)] + arc(2.5, 90) + [(2.5, 5.0)], "coins": [], "ferme": 0}),
    ("carré fermé 4,4 m", {"pts": [(0, 0), (0, 4.4), (4.4, 4.4), (4.4, 0)], "coins": [0, 1, 2, 3], "ferme": 1}),
]
mauvais = n = 0
for nom, tr in TRACES:
    for inv in (0, 1):
        for angle in ("onglet", "arrondi", "biseau", "module", "dossier"):
            for md, ma in (("coussins", "coussins"), ("capitonne", "lisse"), ("cannelures", "cannelures")):
                for bout in ("droite", "quart", "retour", "joue"):
                    v = {"trace": tr, "inverser": inv, "angle": angle, "rayon": 0.3, "biseau_largeur": 0.25,
                         "debut": bout, "fin": bout, "motif_dossier": md, "motif_assise": ma, "passepoil": 1,
                         "boutons": 1, "appui": "socle", "coussins_poses": 1, "coussins_entraxe": 0.6,
                         "coussins_decoupe": "reguliers", "coussin_longueur": 0.65, "coussin_joint": 0.01}
                    r = B.plan(v, valeurs, True)
                    n += 1
                    if r["refus"]:
                        continue
                    ici = []
                    for pn, _c, V, F in r["pieces"]:
                        if pn != "boutons" and ouvertes(V, F):
                            ici.append("pièce ouverte : %s" % pn)
                    cs = [c for c in r["coussins"] if c["assise"]]
                    if not cs:
                        ici.append("aucun coussin d'assise")
                    series, serie = [], []
                    for c in cs:
                        if c["genre"] != "droit" or (serie and abs(c["de"] - serie[-1]["a"] - 0.01) > 1e-6):
                            series.append(serie)
                            serie = []
                        if c["genre"] == "droit":
                            d = c["da"]
                            w = (c["pb"][0] - c["pa"][0], c["pb"][1] - c["pa"][1])
                            if abs(d[0] - c["db"][0]) + abs(d[1] - c["db"][1]) > 1e-9 or abs(w[0] * d[1] - w[1] * d[0]) > 1e-7:
                                ici.append("coussin droit non rectangulaire à %.2f m" % c["de"])
                            serie.append(c)
                    for serie in series + [serie]:
                        lg = [x["a"] - x["de"] for x in serie]
                        if lg and max(lg) - min(lg) > 1e-6:
                            ici.append("longueurs inégales sur une droite : %s" % ", ".join("%.3f" % x for x in lg))
                        if len(lg) > 1 and not (0.40 < lg[0] < 0.95):
                            ici.append("longueur de coussin hors mesure : %.3f" % lg[0])
                    if ici:
                        mauvais += 1
                        print("DÉFAUT", nom, "inversé" if inv else "", angle, md, bout, ";", " ; ".join(sorted(set(ici))))
for nom, tr in TRACES:
    v = {"trace": tr, "angle": "onglet", "debut": "droite", "fin": "droite", "motif_dossier": "coussins",
         "motif_assise": "coussins", "appui": "socle", "coussins_decoupe": "reguliers", "coussin_longueur": 0.65}
    r = B.plan(v, valeurs, True)
    if r["refus"]:
        v["inverser"] = 1
        r = B.plan(v, valeurs, True)
    cs = [c for c in r["coussins"] if c["assise"]]
    print("%-22s : %s" % (nom, " ".join("%s%s" % ({"droit": "", "angle": "A", "arc": "arc ", "onglet": "ong "}[c["genre"]],
                                               "" if c["genre"] == "angle" else "%.2f" % (c["a"] - c["de"])) for c in cs)))
print("%d cas, %d défauts" % (n, mauvais))
sys.exit(1 if mauvais else 0)
