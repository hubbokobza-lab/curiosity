# -*- coding: utf-8 -*-
"""Escalier et règlement, par les contraintes de la vraie fenêtre (Rhino remplacé par des doublures) :
1. choisir un usage donne un escalier conforme, pour chaque forme, chaque construction, avec ou sans rampe, sur une ligne et en trémie ;
2. un escalier hors norme se dessine quand même, garde ses valeurs, et l'écart est signalé avec sa source ;
3. la fiche dit ce qui n'est pas respecté, ce qui l'est, et ce qui reste à prévoir.
Lancer : python3 -B tools/test_escalier_regles.py"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV

TV.entrees()
import escalier as e
import escalier_construction as ec
import escalier_fiche as ef
import escalier_mains as em
import escalier_plan as ep
import escalier_tremie as et
import gdl_core as core

fautes, essais = [], [0]
USAGES = [k for k, _l, r in ep.REGLES if r]


def dire(ok, quoi):
    essais[0] += 1
    if not ok:
        fautes.append(quoi)
        print("ÉCHEC  " + quoi)


def neuf(general, tabs, **k):
    v = core.defaults_of(tabs, general)
    v.update(k)
    return dict(e.constrain(v, ""))


def change(v, **k):
    """Ce que fait la fenêtre : un réglage changé après l'autre."""
    for n, x in k.items():
        v[n] = x
        v = dict(e.constrain(v, n))
    return v


def ecarts(v):
    return dict((x["regle"], x) for x in ep.alertes(v, ep.plan(v)) if x["nature"] in ep.BLOQUANTES)


def conformes():
    for u in USAGES:
        for f, _l in e.FORMES_TYPES:
            for s, _n in ec.CONSTRUCTIONS:
                for plus in ({}, dict(rampe=ec.JOUR), dict(rampe=ec.DEUX, h_rampe=0.80), dict(contremarches=0, nez=0.03)):
                    v = neuf(e.GENERAL, e.TABS, forme=f, structure=s, **plus)
                    v = change(change(v, forme=f), reglement=u)
                    dire(not v["_bloque"] and "Conforme aux règles contrôlées" in v["verif"] and "N'EST PAS RESPECTÉ" not in v["fiche"],
                         "%s, %s, %s %s : %s" % (u, f, s, plus, v["verif"]))
        # changer la hauteur ensuite laisse l'escalier conforme
        for H in (2.50, 2.95, 3.40):
            v = change(change(neuf(e.GENERAL, e.TABS), reglement=u), hauteur=H)
            dire("Conforme" in v["verif"] or list(ecarts(v)) == ["2h+g"], "%s, hauteur %.2f : %s" % (u, H, v["verif"]))
        v = change(neuf(e.GENERAL_COURBE, e.TABS_COURBE, forme=ep.COURBE, _foulee=[(0, 0), (5.2, 0)]), reglement=u)
        dire("Conforme" in v["verif"], "%s, ligne droite : %s" % (u, v["verif"]))
        v = change(neuf(e.GENERAL_TREMIE, e.TABS_TREMIE, forme=ep.TREMIE, _tremie=[6.0, 3.6]), reglement=u)
        dire("Conforme" in v["verif"] and v["fiche"], "%s, trémie : %s" % (u, v["verif"]))


def hors_norme():
    """(usage, réglages imposés, règle, morceau de la source)."""
    cas = [
        ("collectif", dict(nb_hauteurs=14), "hauteur", "24/12/2015, art. 6.1"), ("collectif", dict(h_marche=0.20), "hauteur", "24/12/2015, art. 6.1"),
        ("collectif", dict(giron=0.25), "giron", "24/12/2015, art. 6.1"), ("collectif", dict(largeur=1.0), "passage", "24/12/2015, art. 6.1"),
        ("collectif", dict(structure=ec.LIMONS, contremarches=0), "contremarches", "24/12/2015, art. 6.1"),
        ("collectif", dict(structure=ec.PIERRE, sous_face=ec.DALLES), "contremarches", "24/12/2015, art. 6.1"),
        ("individuel", dict(nb_hauteurs=14), "hauteur", "24/12/2015, art. 12"), ("individuel", dict(giron=0.21), "giron", "24/12/2015, art. 12"),
        ("individuel", dict(largeur=0.70), "passage", "24/12/2015, art. 12"),
        ("collectif_existant", dict(largeur=0.90), "passage", "26/02/2007, art. 4"), ("collectif_existant", dict(nb_hauteurs=15), "hauteur", "26/02/2007, art. 4"),
        ("erp", dict(nb_hauteurs=16), "hauteur", "20/04/2017, art. 7-1"), ("erp", dict(largeur=1.20), "passage", "20/04/2017, art. 7-1"),
        ("erp", dict(structure=ec.LIMONS, contremarches=0), "recouvrement", "CO 51"), ("erp", dict(structure=ec.LIMONS, nez=0.03), "nez", "20/04/2017, art. 7-1"),
        ("erp", dict(forme=ep.QUART_BALANCE, trace_quart=ep.RAYONNANT), "balancement", "CO 56"),
        ("erp", dict(hauteur=4.5, forme=ep.DROIT), "volée", "CO 55"), ("erp_existant", dict(largeur=1.0), "passage", "08/12/2014, art. 7"),
        ("erp_existant", dict(nb_hauteurs=15), "hauteur", "08/12/2014, art. 7"),
        ("travail", dict(largeur=0.80), "passage", "R. 4216-5"), ("travail", dict(structure=ec.LIMONS, contremarches=0, nez=0.02), "recouvrement", "R. 4216-12"),
        ("collectif", dict(rampe=ec.JOUR, largeur=1.35, h_rampe=0.80), "garde-corps", "NF P01-012"),
    ]
    for u, k, regle, source in cas:
        v = change(change(neuf(e.GENERAL, e.TABS), reglement=u), **k)
        v = dict(e.constrain(v, "c_marches"))               # un autre réglage, puis la réouverture : la valeur voulue reste
        v = dict(e.constrain(v, ""))
        x = ecarts(v)
        qui = "%s %s" % (u, k)
        dire(all(abs(v[n] - a) < 0.006 if isinstance(a, float) else v[n] == a for n, a in k.items()), "%s : valeur demandée perdue" % qui)
        dire(regle in x and source in x[regle]["source"], "%s : %s attendu (%s), trouvé %s" % (qui, regle, source, sorted(x)))
        dire(not v["_bloque"] and "À revoir" in v["verif"], "%s : pas signalé, ou impossible à poser" % qui)
        dire("N'EST PAS RESPECTÉ" in v["fiche"] and source in v["fiche"], "%s : absent de la fiche" % qui)
    # sans règlement : rien d'exigé, tout se dessine
    v = change(neuf(e.GENERAL, e.TABS), reglement="libre", nb_hauteurs=13, giron=0.22, largeur=0.65)
    dire(not ecarts(v) and "Aucun règlement choisi" in v["fiche"] and "garde-corps" in v["fiche"] and v["nb_hauteurs"] == 13, "escalier ancien : " + v["verif"])


def fiches():
    veut = {"individuel": ["d'un côté : côté jour (sur garde-corps)"], "collectif": ["de chaque côté", "bande d'éveil", "2,20 m"],
            "collectif_existant": ["ce qu'on modifie"], "erp": ["CO 36", "2 unités de passage", "sur 3 cm"],
            "erp_existant": ["celles d'origine", "1 unité de passage"], "travail": ["R. 4227-10", "janvier 2027", "2 unités de passage"]}
    for u in USAGES:
        v = change(neuf(e.GENERAL, e.TABS), reglement=u)
        for mot in veut[u] + ["moins de 11 cm", "RESPECTÉ", "hauteur de marche"]:
            dire(mot in v["fiche"], "fiche %s : « %s » manque" % (u, mot))
    for W, n in ((0.89, 0), (0.90, 1), (1.39, 1), (1.40, 2), (1.79, 2), (1.80, 3), (2.40, 4), (3.00, 5)):
        dire(ef.unites(W) == n, "%.2f m : %d unités" % (W, ef.unites(W)))
    v = change(neuf(e.GENERAL, e.TABS), reglement="erp", largeur=3.0)
    dire("intermédiaire" in v["fiche"], "main courante intermédiaire au-delà de quatre unités")
    v = change(neuf(e.GENERAL_TREMIE, e.TABS_TREMIE, forme=ep.TREMIE, _tremie=[2.8, 2.8], hauteur=2.72), type_tremie=et.HELICE)
    dire("unique" in v["fiche"], "une seule main courante autour d'un noyau fin : " + v["verif"])
    v = change(neuf(e.GENERAL, e.TABS), reglement="collectif_existant", largeur=1.05)
    dire(not ecarts(v) and "l'impose" in v["fiche"], "passage réduit dans l'existant : " + v["verif"])


def paliers():
    """Volée plus longue que l'usage ne l'admet : un palier est proposé quand elle le devient, et la forme voulue ensuite est gardée."""
    vol = lambda v: ep.volees_de(ep.plan(v)["marches"])
    for u, source in (("erp", "CO 55"), ("erp_existant", "CO 55"), ("travail", "R. 4216-12")):
        vmax = ep.regle(u)["vmax"]
        for H in (4.5, 6.0, 8.0):
            v = change(change(neuf(e.GENERAL, e.TABS), reglement=u), hauteur=H)
            qui = "%s, %.2f m" % (u, H)
            dire(v["forme"] == ep.PALIER and max(vol(v)) <= vmax and min(vol(v)) >= 3, "%s : volées %s, forme %s" % (qui, vol(v), v["forme"]))
            dire("volée" not in ecarts(v) and "palier" not in ecarts(v), "%s : %s" % (qui, v["verif"]))
            dire("Palier intermédiaire ajouté" in v["verif"] and source in v["verif"], "%s : palier ajouté sans le dire : %s" % (qui, v["verif"]))
            dire("Palier intermédiaire ajouté" not in dict(e.constrain(dict(v), ""))["verif"], "%s : la phrase reste à la réouverture" % qui)
        # l'usage choisi sur un escalier déjà haut
        v = change(neuf(e.GENERAL, e.TABS, hauteur=4.5), reglement=u)
        dire(v["forme"] == ep.PALIER and max(vol(v)) <= vmax, "%s choisi à 4,50 m : volées %s" % (u, vol(v)))
        # le nombre de marches imposé : il est gardé, le palier vient quand même
        v = change(change(neuf(e.GENERAL, e.TABS, hauteur=4.5), reglement=u), nb_hauteurs=30)
        dire(v["nb_hauteurs"] == 30 and v["forme"] == ep.PALIER and max(vol(v)) <= vmax, "%s, 30 hauteurs : %s, volées %s" % (u, v["nb_hauteurs"], vol(v)))
        # l'escalier droit voulu ensuite : gardé, signalé avec le nombre de marches et la source, même en rouvrant l'objet
        v = change(change(change(neuf(e.GENERAL, e.TABS), reglement=u), hauteur=4.5), forme=ep.DROIT)
        v = dict(e.constrain(dict(e.constrain(v, "c_marches")), ""))
        x, k = ecarts(v), max(vol(v))
        dire(v["forme"] == ep.DROIT and "volée" in x and x["volée"]["mesure"] == k > vmax and source in x["volée"]["source"],
             "%s, droit voulu : forme %s, écarts %s" % (u, v["forme"], sorted(x)))
        dire("À revoir : volée trop longue : %d marches, %d au plus" % (k, vmax) in v["verif"] and "%d marches" % k in v["fiche"].split("RESPECTÉ")[1]
             and "N'EST PAS RESPECTÉ" in v["fiche"], "%s, droit voulu : %s" % (u, v["verif"]))
        # un palier mal placé : les marches sont réparties
        v = change(change(change(neuf(e.GENERAL, e.TABS), reglement=u), forme=ep.DEMI), hauteur=6.0, nb_avant=29)
        dire(max(vol(v)) > vmax, "%s, demi-tour, 29 marches avant le palier : volées %s" % (u, vol(v)))
        v = change(v, hauteur=6.1)
        dire(max(vol(v)) <= vmax and "réparties" in v["verif"], "%s, demi-tour puis hauteur : volées %s, %s" % (u, vol(v), v["verif"]))
        # plus de deux volées pleines : un seul palier ne suffit pas, l'écart reste dit
        v = change(change(neuf(e.GENERAL, e.TABS), reglement=u), hauteur=9.5)
        dire(max(vol(v)) > vmax and "volée" in ecarts(v), "%s, 9,50 m : volées %s, écarts %s" % (u, vol(v), sorted(ecarts(v))))
    # habitation : aucun texte ne limite la volée ; rien ne change, un conseil
    for u in ("individuel", "collectif", "collectif_existant"):
        v = change(change(neuf(e.GENERAL, e.TABS), reglement=u), hauteur=4.5)
        doux = [x["regle"] for x in ep.alertes(v, ep.plan(v)) if x["nature"] == ep.CONSEIL]
        dire(ep.regle(u)["vmax"] is None and v["forme"] == ep.DROIT and "volée longue" in doux and "volée" not in ecarts(v),
             "%s, 4,50 m : forme %s, conseils %s" % (u, v["forme"], doux))


if __name__ == "__main__":
    conformes()
    hors_norme()
    paliers()
    fiches()
    print("%d essais, %d fautes" % (essais[0], len(fautes)))
    sys.exit(1 if fautes else 0)
