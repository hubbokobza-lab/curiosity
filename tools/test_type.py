# -*- coding: utf-8 -*-
"""« Changer de type… » sans Rhino : chaque type du sélecteur est reconnu d'après ses réglages, et passer d'un type à un
autre du même outil garde l'entrée de l'objet (courbe, tracé…) et les dimensions changées, mais prend le style du nouveau.
Lancer : python3 -B tools/test_type.py"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV

cat, liste = TV.entrees()
import gdl_core as core
import gdl_type as T
from importlib import import_module as mod

MODULES = {"GARDE-CORPS": "gdl_garde_corps", "MOULURE": "gdl_moulure", "BANQUETTE": "gdl_banquette", "PIEDS": "gdl_pieds",
           "CADRE": "gdl_cadre", "EMPRISE": "gdl_disposer", "VEGETATION": "gdl_vegetation"}


def fiche(choix):
    o, _s, v = choix.partition(":")
    if o == "MAIN":
        return mod("escalier").spec_variante(v.partition("|")[2])
    if o == "CUISINE":
        return mod("gdl_cuisine")._spec_preset(choix)
    return mod(MODULES[o]).spec(v)


def defauts(s):
    return dict(core.defaults_of(s["tabs"], s["general"]), **(s.get("valeurs_initiales") or {}))


fautes, essais = [], 0
for outil in sorted(MODULES) + ["CUISINE", "MAIN"]:
    choix = [e["choix"] for e in liste if T.prefixe(e["choix"]) == outil]
    fiches = [(c, fiche(c)) for c in choix]
    print("%-12s %d types" % (outil, len(fiches)))
    for c, s in fiches:
        v = dict(defauts(s), trace="ENTREE")
        if outil == "MAIN":
            v["forme"] = c.partition("|")[2]
        essais += 1
        trouve = T.type_actuel(outil, v, fiches)
        if trouve != c:
            fautes.append("%s reconnu comme %s" % (c, trouve))
        pa = T.parametres(s)
        longueur = next((n for n, p in sorted(pa.items()) if p.kind == "length" and isinstance(p.hi, (int, float))
                         and (p.default or 0) * 1.01 < p.hi and p.default), None)
        if longueur:
            v[longueur] = pa[longueur].default * 1.01
        for c2, s2 in fiches:
            if outil == "MAIN" and c2 != c and (c + c2).count("|courbe") + (c + c2).count("|tremie"):
                continue    # entrées différentes (point, ligne de foulée, trémie) : jamais proposé
            essais += 1
            r = T.reprendre(s, v, s2, True)
            if r.get("trace") != "ENTREE":
                fautes.append("%s -> %s : l'entrée est perdue" % (c, c2))
            p2 = T.parametres(s2).get(longueur) if longueur else None
            if p2 is not None and p2.label == pa[longueur].label and T._convient(p2, v[longueur]) and r[longueur] != v[longueur]:
                fautes.append("%s -> %s : %s changé et non repris" % (c, c2, longueur))
            r.pop("trace")
            if outil == "MAIN":
                r.setdefault("forme", v["forme"])
            if T.type_actuel(outil, r, fiches) != c2:
                fautes.append("%s -> %s donne %s" % (c, c2, T.type_actuel(outil, r, fiches)))
print("%d essais, %d fautes" % (essais, len(fautes)))
for f in fautes[:40]:
    print("  " + f)
sys.exit(1 if fautes else 0)
