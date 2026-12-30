# -*- coding: utf-8 -*-
"""Formes des hottes (rhino/cuisine_hottes.py), sans Rhino : volumes fermés, quadrilatères, cotes tenues, rien qui dépasse
du plafond ni ne descende sous la distance demandée.

    python3 -B tools/test_cuisine_hottes.py"""
from __future__ import division, print_function, unicode_literals
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import cuisine_facades as CF
import cuisine_hottes as CH

fautes, essais = [], 0
for cle, nom, lieu, forme, largeur in CH.MODELES:
    for k in (0.8, 1.0, 1.25):
        for zp in (2.4, 2.6, 3.2):
            for ecart in (0.55, CH.DISTANCE, 0.75):
                essais += 1
                plan = 0.94
                q = {"L": largeur * k, "z0": plan + ecart, "zp": zp, "y": -0.32, "a": -1.6, "b": 2.0, "plan": plan}
                lot = forme(q)
                ou = "%s, largeur %.2f, plafond %.2f, distance %.2f : " % (cle, largeur * k, zp, ecart)
                for i, (S, F, mat, _p) in enumerate(lot.morceaux):
                    if CF.ouvertures(S, F):
                        fautes.append(ou + "morceau %d (%s) ouvert" % (i, mat))
                    if CF.volume(S, F) <= 0:
                        fautes.append(ou + "morceau %d (%s) retourné" % (i, mat))
                    if len(set(tuple(round(c, 5) for c in p) for p in S)) != len(S):
                        fautes.append(ou + "morceau %d (%s) : sommets confondus" % (i, mat))
                    if any(len(set(f)) != 4 for f in F):
                        fautes.append(ou + "morceau %d (%s) : une face n'a pas quatre sommets" % (i, mat))
                a, b = lot.boite_hors_tout()
                if b[2] > zp + 1e-6:
                    fautes.append(ou + "dépasse du plafond")
                if cle != "plan" and a[2] < q["z0"] - 0.0011:
                    fautes.append(ou + "descend à %.3f" % a[2])
                if lieu == "mur" and b[1] > 1e-6:
                    fautes.append(ou + "entre dans le mur")
                if lieu == "mur" and a[1] < -0.60:
                    fautes.append(ou + "déborde du plan de travail")
                attendu = q["b"] - q["a"] if cle in ("coffre", "tablette") else q["L"]
                if cle != "plan" and abs(b[0] - a[0] - attendu) > 0.005:
                    fautes.append(ou + "largeur %.3f au lieu de %.3f" % (b[0] - a[0], attendu))
                if lot.faces() > 4000:
                    fautes.append(ou + "%d faces" % lot.faces())
# Dans une cuisine : place, meubles hauts remplacés, plafond, îlot, colonnes
import gdl_cuisine_plan as C


def cuisine(pts=((0, 0), (4.2, 0)), modules=None, **v):
    v = dict({"facades": "lisse"}, **v)
    r = CF.reglages(v, {"H": 0.9, "ep": 0.04, "deb": 0.02, "prof": 0.6, "ecart": 0.6, "angle": 1.0})
    ilot = CF.est_ilot(v, list(pts))
    mods, _c = C.placements(list(pts), C.accorder(modules, list(pts), 0.6, 1.0, "plaques" if ilot else None), 0.6, 1.0)
    return r, mods, CH.implanter(r, mods, bool(v.get("hauts", 1)) and not ilot, C.GRAND)


def verifie(ok, texte):
    global essais
    essais += 1
    if not ok:
        fautes.append(texte)


for v in ({}, {"ilot": 1}, {"facades": CF.ORIGINE, "hotte_mur": "voile"}, {"hotte_ilot": "coupole"}, {"ilot": 1, "hotte_mur": "voile"}):
    pts = ((0, 0), (2.4, 0)) if v.get("ilot") else ((0, 0), (4.2, 0))
    verifie(cuisine(pts, **v)[2] == ({}, set()), "%s : une hotte est dessinée sans avoir été choisie" % v)
for cle in ("voile", "coffre", "tablette", "plan"):
    for hauts in (0, 1):
        for plafond in (0.0, 1.8, 2.3, 2.6, 4.0):
            for pts in (((0, 0), (4.2, 0)), ((0, 0), (3.6, 0), (3.6, -2.4)), ((0, 0), (1.8, 0))):
                r, mods, (lots, sans) = cuisine(pts, hotte_mur=cle, hauts=hauts, plafond=plafond)
                ou = "%s, hauts %d, plafond %.1f, %d murs : " % (cle, hauts, plafond, len(pts) - 1)
                feux = [p for p in mods if p["m"]["type"] == "plaques"]
                verifie(len(lots) == len(feux), ou + "%d hotte(s) pour %d plaque(s)" % (len(lots), len(feux)))
                if cle == "plan":
                    verifie(not sans, ou + "un meuble haut est retiré")
                    continue
                for p in feux:
                    lot, dx = lots[(p["i"], p["k"])]
                    a, b = lot.boite_hors_tout()
                    s = p["s0"] + dx
                    murs = [q for q in mods if q["i"] == p["i"]]
                    verifie(s + a[0] > murs[0]["s0"] - 1e-6 and s + b[0] < murs[-1]["s1"] + 1e-6, ou + "sort du mur")
                    verifie(a[2] > 0.94 + 0.5, ou + "trop basse (%.2f)" % a[2])
                    if plafond >= 2.3 and cle != "tablette":
                        verifie(abs(b[2] - plafond) < 0.005, ou + "ne monte pas au plafond (%.2f)" % b[2])
                    for q in murs:                 # aucun meuble haut laissé dans la hotte
                        if (q["i"], q["k"]) not in sans and q["m"]["type"] not in C.GRAND:
                            verifie(q["s1"] < s + a[0] + 0.002 or q["s0"] > s + b[0] - 0.002, ou + "un meuble haut traverse la hotte")
                        if q["m"]["type"] in C.GRAND:
                            verifie(q["s1"] < s + a[0] + 0.002 or q["s0"] > s + b[0] - 0.002, ou + "la hotte entre dans une colonne")
for cle in ("coupole", "plan"):
    _r, mods, (lots, sans) = cuisine(((0, 0), (2.4, 0)), ilot=1, hotte_ilot=cle)
    verifie(len(lots) == 1 and not sans, "îlot, %s : %d hotte(s)" % (cle, len(lots)))
_r, mods, (lots, _s) = cuisine(hotte_mur="voile", largeur_hotte=0.9)
a, b = list(lots.values())[0][0].boite_hors_tout()
verifie(abs(b[0] - a[0] - 0.9) < 0.005, "largeur choisie non tenue")
for l in (0.6, 0.8, 0.9):                          # aspiration dans le plan : la fente ne touche aucun foyer
    r = cuisine(hotte_mur="plan")[0]
    for S, _F, mat, _p in CF.table_cuisson(l, r).morceaux:
        if mat == "foyer":
            verifie(min(abs(p[0] - l / 2.0) for p in S) > CF.FENTE / 2.0 + 0.005, "foyer sur la fente, plaque de %.1f" % l)
            x0, x1, y0, y1 = CF.plaque(l, r)
            verifie(all(x0 < p[0] < x1 and y0 < p[1] < y1 for p in S), "foyer hors de la plaque de %.1f" % l)
print("\n".join(fautes[:20]))
print("%d hottes essayées, %d faute(s)" % (essais, len(fautes)))
sys.exit(1 if fautes else 0)
