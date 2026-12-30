# -*- coding: utf-8 -*-
"""Façades de cuisine dessinées en code (rhino/cuisine_facades.py), hors de Rhino.

    python3 -B tools/test_cuisine_facades.py

Chaque meuble, à chaque modèle de façade, chaque prise de main et chaque découpe : morceaux fermés, faces tournées
vers le dehors, rien que des quadrilatères, le meuble dans sa case. Puis les règles : prise de main qui ne va pas
avec la façade, meubles hauts sans poignée, poignée incrustée ramenée dans une petite façade.
"""
from __future__ import print_function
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
verifie(c["facade"] == (162, 120, 79) and c["prise"] == c["facade"] and c["credence"] == c["plan"] == (232, 230, 226),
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
