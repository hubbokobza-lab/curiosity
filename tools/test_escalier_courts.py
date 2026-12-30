# -*- coding: utf-8 -*-
"""Escaliers très courts, sans Rhino : chaque forme de 1 à 6 hauteurs, avec chaque construction, des deux côtés, avec ou sans
rampe et mains courantes. Rien ne plante (contraintes de la fenêtre, plan, volumes, mains courantes, schémas, contrôle), aucune
marche ne monte au-dessus de la hauteur à franchir, et une forme impossible est remplacée par la plus proche, ce qui est dit.
Lancer : python3 -B tools/test_escalier_courts.py     (1 min)"""
import os
import sys
import traceback

sys.dont_write_bytecode = True
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(RACINE, "tools"), os.path.join(RACINE, "rhino"), RACINE]
import test_vignettes as TV

TV.entrees()
import escalier as E
import escalier_construction as ec
import escalier_habillage as eh
import escalier_mains as em
import escalier_plan as ep
import gdl_core as core

W, HT = 470.0, 150.0
fautes, essais = [], [0]


def dire(ok, quoi):
    if not ok and quoi not in fautes:
        fautes.append(quoi)


def reglages(forme, plus):
    s = E.spec_variante(forme)
    v = dict(core.defaults_of(s["tabs"], s["general"]), forme=forme)
    v.update(plus)
    return s, v


def tout(s, v, changes):
    """Tout ce que fait la fenêtre puis la pose, sauf ce qui demande Rhino."""
    for c in changes:
        v = dict(s["constrain"](v, c))
    if v.get("_bloque"):
        return v, None
    res = ep.plan(v)
    for part in (ec.VU, ec.CACHE):
        ec.volumes(res, v, part)
    ec.marches_reduites(res, v)
    em.volumes(v, res)
    h = eh.habillage(s, E.sans_effet)
    for f in h["schemas"].values():
        f(v, W, HT)
    eh.controle(v)
    return v, res


def essai(nom, forme, plus, changes=("nb_hauteurs", "")):
    essais[0] += 1
    try:
        s, v = reglages(forme, plus)
        v, res = tout(s, v, changes)
    except Exception as ex:
        t = traceback.extract_tb(sys.exc_info()[2])[-1]
        dire(False, "%s : plante, %s: %s (%s ligne %d)" % (nom, type(ex).__name__, ex, os.path.basename(t.filename), t.lineno))
        return None, None
    if res is not None:
        n, M = res["n"], res["marches"]
        veut = n if res.get("perron") else n - 1
        dire(len(M) == veut, "%s : %d marches pour %d hauteurs" % (nom, len(M), n))
        dire(all(0 < m["niveau"] <= veut for m in M), "%s : niveaux %s" % (nom, [m["niveau"] for m in M]))
        dessinee = res.get("forme_dessinee")
        if dessinee and forme != ep.TREMIE:
            texte = eh.controle(v)["texte"]
            dire("Dessiné :" in texte and "Dessiné :" in v["verif"], "%s : forme remplacée sans le dire : %r" % (nom, texte))
    return v, res


FORMES = [f for f, _l in E.FORMES_TYPES]
for forme in FORMES:
    for n in range(1, 7):
        base = {"hauteur": round(max(n, 2) * 0.17, 4), "h_marche": 0.17, "nb_hauteurs": n}
        for s, _l in ec.CONSTRUCTIONS:
            for sens in (ep.GAUCHE, ep.DROITE):
                for plus in ({}, {"rampe": ec.DEUX, "limon": ec.DEUX}, {"mc_jour": em.MURALE, "mc_mur": em.MURALE}):
                    essai("%s de %d, %s %s %s" % (forme, n, s, sens, plus), forme, dict(base, structure=s, sens=sens, **plus))
        for u, _l, r in ep.REGLES:                       # chaque usage, avec la forme remise après lui
            essai("%s de %d, usage %s" % (forme, n, u), forme, dict(base, reglement=u), ("reglement", "nb_hauteurs", ""))
        if forme == ep.QUART_BALANCE:
            for trace in (ep.BALANCE, ep.RAYONNANT):
                for k in (2, 3, 5, 8):
                    essai("%s de %d, %s, %d rayonnantes" % (forme, n, trace, k), forme, dict(base, trace_quart=trace, nb_balancees=k))
        # réglée par la hauteur à franchir, comme on le fait à la souris
        essai("%s, hauteur %.2f" % (forme, n * 0.17), forme, {"hauteur": n * 0.17}, ("forme", "hauteur", ""))
# la forme voulue revient quand l'escalier redevient assez haut
s, v = reglages(ep.QUART_BALANCE, {"hauteur": 0.34, "h_marche": 0.17, "nb_hauteurs": 2})
v = tout(s, v, ("nb_hauteurs", ""))[0]
dire(v["forme"] == ep.QUART_BALANCE and v["nb_balancees"] == 3, "réglages du quart balancé perdus : %s, %s" % (v["forme"], v["nb_balancees"]))
v["nb_hauteurs"], v["hauteur"] = 17, 2.8
v, res = tout(s, v, ("hauteur", "nb_hauteurs", ""))
dire(not res.get("forme_dessinee") and sum(1 for m in res["marches"] if m["type"] == "balancee") >= 3, "quart balancé non retrouvé à 17 hauteurs")
# ligne de foulée et trémie minuscules : bloquées avec leur raison, sans planter
for n in range(1, 7):
    for L in (0.2, 0.3 * n, 0.5 * n):
        essai("courbe droite de %.1f, %d" % (L, n), ep.COURBE, {"_foulee": [(0.0, 0.0), (L, 0.0)], "hauteur": max(n, 2) * 0.17, "nb_hauteurs": n})
        essai("courbe coudée de %.1f, %d" % (L, n), ep.COURBE, {"_foulee": [(0.0, 0.0), (L, 0.0), (L, L)], "hauteur": max(n, 2) * 0.17,
                                                                  "nb_hauteurs": n}, ("nb_hauteurs", ""))
    for cage in ((0.8, 0.8), (1.6, 1.6), (3.0, 1.0)):
        essai("trémie %s, %d" % (cage, n), ep.TREMIE, {"_tremie": cage, "hauteur": max(n * 0.17, 0.3)}, ("hauteur", ""))

print("Escaliers courts : %d essais, %d faute(s)." % (essais[0], len(fautes)))
for x in fautes[:40]:
    print("  " + x)
sys.exit(1 if fautes else 0)
