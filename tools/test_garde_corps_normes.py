# -*- coding: utf-8 -*-
"""Garde-corps et norme (rhino/garde_corps_normes.py), sans Rhino : chaque type posé par défaut est conforme, les cas hors
norme sont signalés avec leur raison. Les pièces réellement posées par gdl_garde_corps.build (doublure de Rhino) sont
mesurées à part, sans passer par le calcul contrôlé.
Lancer : python3 -B tools/test_garde_corps_normes.py [dossier hsf] [-v : tous les constats]
Avec la bibliothèque d'Archicad, les sections notées dans garde_corps_normes sont comparées aux pièces."""
from __future__ import print_function
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_garde_corps_hauteur as TH       # noqa : pose la doublure de Rhino

import gdl_core as core
import gdl_garde_corps as GC
import gdl_repartition as R
import garde_corps_normes as N

BAVARD = "-v" in sys.argv
essais, fautes = [0], []


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)


# ----------------------------------------------------------------------------
# Règles
# ----------------------------------------------------------------------------
def cas(attendu, texte, absent=(), **k):
    """Le constat signale chacun des mots attendus ([] : rien à corriger)."""
    b = N.bilan(N.Mesures(k.pop("hauteur", 1.0), **k))
    t = " ; ".join(b["fautes"])
    verifie(bool(b["fautes"]) == bool(attendu) and all(a in t for a in attendu) and not any(a in t for a in absent),
            "%s : %s" % (texte, t or "rien signalé"))
    return b


for e, h in ((0.04, 1.0), (0.25, 1.0), (0.26, 0.975), (0.35, 0.95), (0.40, 0.925), (0.45, 0.90), (0.50, 0.85), (0.51, 0.80)):
    verifie(N.hauteur_epaisseur(e, N.ERP)[0] == h, "épaisseur %s" % e)
    verifie(N.hauteur_epaisseur(e, N.HABITATION)[0] == (0.80 if e > 0.5 else 1.0), "habitation, épaisseur %s" % e)
MC, PLEIN = (0.04, 0.04), (0.05, 0.96)
cas([], "panneau plein de 1 m", main_courante=MC, panneau=PLEIN)
cas(["il faut 1,00 m", "R134-59"], "trop bas", hauteur=0.95, main_courante=MC, panneau=(0.05, 0.91))
cas([], "bureaux, 30 cm d'épaisseur", hauteur=0.975, usage=N.TRAVAIL, epaisseur=0.30, panneau=(0.0, 0.975))
cas(["il faut 1,00 m"], "logement, 30 cm d'épaisseur", hauteur=0.975, epaisseur=0.30, panneau=(0.0, 0.975))
cas([], "sans contrôle", hauteur=0.5, usage=N.SANS)
# muret : appui entre 10 et 60 cm ; plus haut, il compte dans la protection
cas(["il faut 1,40 m", "5.1.2"], "muret de 40 cm", hauteur=0.90, support=0.40, main_courante=MC, panneau=(0.0, 0.86))
cas([], "muret de 40 cm, 1 m au-dessus", support=0.40, main_courante=MC, panneau=PLEIN)
cas([], "muret de 70 cm, 30 cm au-dessus", hauteur=0.30, support=0.70, main_courante=MC, lisses=[(0.1, 0.14)])
cas([], "seuil de 5 cm, garde-corps mince", hauteur=0.95, support=0.05, main_courante=MC, panneau=(0.0, 0.91))
verifie(abs(N.exigence(N.Mesures(1.0, N.TRAVAIL, epaisseur=0.30, support=0.05, panneau=(0, 1)))[0] - 1.025) < 1e-9, "seuil, épais")
# marche proche : 40 cm de haut à 80 cm, il faut 1,20 m ; à 1,60 m, plus rien
cas(["il faut 1,20 m", "marche"], "marche proche", main_courante=MC, panneau=PLEIN, marche=(0.40, 0.80))
cas([], "marche à 1,60 m", main_courante=MC, panneau=PLEIN, marche=(0.40, 1.60))
# tableau de lecture d'un guide public (hauteur de la marche, distance, hauteur exigée), et très près : jamais plus que h + x
for x, y, h in ((0.10, 0.60, 1.10), (0.10, 0.70, 1.0), (0.30, 0.75, 1.15), (0.40, 0.80, 1.20), (0.60, 1.15, 1.05), (0.65, 0.60, 1.65),
                (0.65, 1.25, 1.0), (0.17, 0.30, 1.17), (0.17, 0.0, 1.17), (1.0, 0.0, 2.0), (1.01, 0.0, 1.0)):
    verifie(abs(N.marche_proche(1.0, x, y) - h) < 1e-9, "marche de %s à %s : %s, attendu %s" % (x, y, N.marche_proche(1.0, x, y), h))
verifie(abs(N.marche_proche(0.80, 0.20, 0.75) - 1.0) < 1e-9 and abs(N.marche_proche(0.80, 0.20, 0.90) - 0.90) < 1e-9, "marche, garde-corps épais")
cas(["il faut 1,17 m", "marche"], "marche contre le garde-corps", main_courante=MC, panneau=PLEIN, marche=(0.17, 0.0))
# vides
cas(["12 cm entre barreaux", "6.1"], "barreaux trop écartés", main_courante=MC, barreaux=(0.12, 0.05, 0.96))
cas([], "barreaux à 10,5 cm", main_courante=MC, barreaux=(0.105, 0.05, 0.96), lisses=[(0.05, 0.09)])
cas(["il faut 1,14 m", "la lisse à 0,14 m"], "lisse basse où le pied tient", main_courante=MC, barreaux=(0.105, 0.12, 0.96), lisses=[(0.10, 0.14)])
cas([], "même lisse, barreaux plus serrés", main_courante=MC, barreaux=(0.095, 0.12, 0.96), lisses=[(0.10, 0.14)])
cas(["vide de 15 cm entre 0,00 m et 0,15 m"], "jour en pied", main_courante=MC, panneau=(0.15, 0.96))
b = cas([], "jour en pied de 10 cm", main_courante=MC, panneau=(0.10, 0.96))
verifie(not b["reserves"], "jour en pied de 10 cm sur un sol plat : %s" % b["reserves"])
cas(["vide de 11 cm entre 0,00 m"], "jour en pied de 11 cm juste", main_courante=MC, panneau=(0.11, 0.96))
cas([], "15 cm au-dessus de 80 cm", main_courante=MC, panneau=(0.05, 0.81))
cas(["moins de 18 cm"], "19 cm au-dessus de 80 cm", hauteur=1.05, main_courante=MC, panneau=(0.05, 0.82))
cas(["vide de 16 cm", "moins de 11 cm"], "16 cm sous 80 cm", main_courante=MC, panneau=(0.05, 0.80 - 0.0001))
cas(["sert d'appui", "moins de 11 cm"], "trois lisses", main_courante=MC, lisses=[(0.10, 0.14), (0.43, 0.47), (0.76, 0.80)])
cas(["vide"], "poteaux seuls", main_courante=MC)
# escalier
RAMPANT = (0.6, 0.6)
cas([], "rampant à 90 cm", hauteur=0.90, main_courante=MC, panneau=(0.05, 0.86), pentes=RAMPANT)
for bas, dit in ((0.05, False), (0.08, True)):       # 8 cm à l'aplomb : 6,9 cm en travers de la pente
    b = cas([], "rampant, jour en pied", hauteur=0.90, main_courante=MC, panneau=(bas, 0.86), pentes=RAMPANT)
    verifie(any("sans limon" in r for r in b["reserves"]) == dit, "rampant, jour de %s : %s" % (bas, b["reserves"]))
cas(["nez de marche", "5.2"], "rampant à 85 cm", hauteur=0.85, main_courante=MC, panneau=(0.05, 0.81), pentes=RAMPANT)
cas(["il faut 1,00 m"], "rampant et palier à 90 cm", hauteur=0.90, main_courante=MC, panneau=(0.05, 0.86), pentes=(0.0, 0.6))
cas(["entre 0,80 m et 1,00 m", "art. 7-1"], "rampant d'ERP à 1,10 m", hauteur=1.10, usage=N.ERP, main_courante=MC, panneau=(0.05, 1.06), pentes=RAMPANT)
cas(["sans main courante", "R4227-10"], "rampant sans main courante", usage=N.TRAVAIL, panneau=(0.05, 1.0), pentes=RAMPANT)
cas([], "rampe d'accès à 5 %", main_courante=MC, panneau=PLEIN, pentes=(0.05, 0.05))
cas(["il faut 1,00 m"], "rampe de garage à 15 %, 90 cm", hauteur=0.90, main_courante=MC, panneau=(0.05, 0.86), pentes=(0.15, 0.15))
# lisses serrées : conformes à toutes les hauteurs et pour toutes les sections
for sec in ((0.02, 0.02), (0.05, 0.02), (0.006, 0.006), (0.005, 0.005), (0.06, 0.06)):
    for i in range(90, 301, 3):
        for s in (0.0, 0.08, 0.3, 0.7):
            h = i / 100.0
            z = N.lisses_serrees(h - 0.04, sec[0], sec[1], s)
            m = N.Mesures(h, main_courante=MC, lisses=[(x - sec[0], x + sec[1]) for x in z], support=s)
            f = [x for x in N.bilan(m)["fautes"] if not x.startswith("hauteur") or "la lisse" in x]
            verifie(not f, "lisses serrées, section %s, %s m, muret %s : %s" % (sec, h, s, f))
            verifie(all(b[0] >= a[1] - 1e-4 for a, b in zip(m.lisses, m.lisses[1:])), "lisses qui se chevauchent")
for b_, p in ((0.04, 0.04), (0.01, 0.01), (0.02, 0.05), (0.10, 0.04), (0.03, 0.0)):
    for t in (0.09, 0.14):
        pas = N.pas_barreaux(b_, p, t)
        pire = max(N.vide_barreaux([L / 100.0], pas, b_, p) for L in range(20, 300))
        verifie(pire < (0.10 if t > 0.1 else 0.11), "entraxe %s : vide %s" % (pas, pire))
verifie(N.phrase(N.bilan(N.Mesures(1.0, N.SANS))) == "Sans contrôle.", "phrase sans contrôle")


# ----------------------------------------------------------------------------
# Types du sélecteur, réglages par défaut
# ----------------------------------------------------------------------------
TRACES = {"droite": [[0, 0, 0], [4, 0, 0]], "L": [[0, 0, 0], [2.2, 0, 0], [2.2, 1.3, 0]], "arc": TH.trace,
          "rampant": [[0, 0, 0], [3.0, 0, 1.8]], "rampant et palier": [[0, 0, 0], [3.0, 0, 1.8], [4.5, 0, 1.8]]}


def regle(preset, courbe, **k):
    """Réglages tels que la fenêtre les rend : départ du type, contraintes, puis chaque réglage changé."""
    s = GC.spec(preset)
    f = s["constrain"]
    v = f(dict(core.defaults_of(s["tabs"], s["general"]), courbe=courbe, sur_courbe=GC.FACETTES), "")
    for n in sorted(k):
        v = f(dict(v, **{n: k[n]}), n)
    return v


places = []
R.repere = lambda p, d: places.append((p.X, p.Y, p.Z)) or TH.Xf(p.Z)
SOL = {"Poteau de garde-corps 27": 0.04, "Poteau fer coulé 27": 0.01}


def releve(v):
    """Ce que build pose vraiment : positions des poteaux et barreaux, hauteurs des lisses."""
    del places[:], TH.posees[:]
    GC.build(v)
    lisses = sorted(z for n, z in TH.posees if n.startswith("Lisse"))
    debout = [p for (n, _z), p in zip([q for q in TH.posees if not n_lisse(q[0])], places)]
    return lisses, debout


def n_lisse(nom):
    return nom.startswith("Lisse")


for preset in sorted(GC.PRESETS):
    s = GC.spec(preset)
    d = core.defaults_of(s["tabs"], s["general"])
    v = regle(preset, TRACES["droite"])
    for c in ("hauteur", "espacement", "nb_lisses"):
        verifie(c not in v.get(GC.CALCULE, {}) or abs(v[c] - d[c]) < 1e-9, "%s : départ %s = %s, calculé %s" % (preset, c, d[c], v[c]))
    for nom, courbe in sorted(TRACES.items()):
        for usage in (N.HABITATION, N.ERP, N.TRAVAIL):
            v = regle(preset, courbe, usage=usage)
            t = GC.constat(v)
            verifie("À corriger" not in t, "%s, %s, %s : %s" % (preset, nom, usage, t))
            verifie("constat" not in v and v["hauteur_mode"] == v["repartition"] == GC.NORME, "%s : réglages" % preset)
            if BAVARD and usage == N.HABITATION:
                print("%-9s %-18s %s" % (preset, nom, t.replace("\n", " | ")))
        if GC.ferronne(v):           # ses pièces, sans composant d'Archicad, sont mesurées par test_ferronnerie.py
            continue
        # mesure sur ce qui est posé
        lisses, debout = releve(v)
        mc = N.MAINS_COURANTES["Lisse profilée 27" if preset == "Fonte" else "Lisse 27"][0]
        verifie(abs(max(lisses) - v["hauteur"]) < 1e-9, "%s, %s : main courante" % (preset, nom))
        if preset in ("Barreaux", "Fonte") and nom in ("droite", "L", "rampant"):
            larg = 0.04 if preset == "Barreaux" else 0.01
            q = sorted(debout, key=lambda p: (p[0] + p[1], p[0]))
            pire = max(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(q, q[1:])) - larg
            verifie(0.05 < pire < 0.11 and len(q) > 20, "%s, %s : vide posé %.3f, %d pièces" % (preset, nom, pire, len(q)))
        if preset == "Lisses" and nom == "droite":
            bords = [0.0] + [x for z in lisses[:-1] for x in (z - 0.02, z + 0.02)] + [lisses[-1] - mc]
            jours = [(bords[i], bords[i + 1] - bords[i]) for i in range(0, len(bords), 2)]
            verifie(all(j < 0.05 for a, j in jours if a < 0.6) and all(j < 0.11 for a, j in jours), "Lisses posées : %s" % jours)
            verifie(len(lisses) - 1 == v["nb_lisses"], "nombre de lisses affiché")

# ----------------------------------------------------------------------------
# Hors norme : on dessine ce qui est demandé, et on le dit
# ----------------------------------------------------------------------------
D = TRACES["droite"]
v = regle("Panneaux", D, hauteur=0.8)
verifie(v["hauteur"] == 0.8 and v["hauteur_mode"] == GC.MAIN and "il faut 1,00 m" in GC.constat(v), "hauteur tapée : gardée et signalée")
v = regle("Barreaux", D, espacement=0.2)
verifie(v["espacement"] == 0.2 and v["repartition"] == GC.MAIN and "entre barreaux" in GC.constat(v), "écart tapé : gardé et signalé")
v = GC.spec("Barreaux")["constrain"](dict(v, repartition=GC.NORME), "repartition")
verifie(v["espacement"] == 0.145 and "À corriger" not in GC.constat(v), "retour au calcul")
v = regle("Lisses", D, nb_lisses=3)
verifie(v["nb_lisses"] == 3 and v["repartition"] == GC.MAIN and "sert d'appui" in GC.constat(v), "trois lisses : gardées et signalées")
v = regle("Panneaux", D, panneau=GC.AUCUN)
verifie("vide de" in GC.constat(v), "sans panneau")
v = regle("Panneaux", D, marche_h=0.4, marche_d=0.8)
verifie(v["hauteur"] == 1.2 and "À corriger" not in GC.constat(v), "marche proche : hauteur relevée (%s)" % v["hauteur"])
v = regle("Lisses", D, marche_h=0.4, marche_d=0.8)
verifie(v["hauteur"] == 1.2 and v["nb_lisses"] > 9 and "À corriger" not in GC.constat(v), "marche proche, lisses : %s" % GC.constat(v))
v = regle("Panneaux", D, support=0.7)
verifie(v["hauteur"] == 0.3 and "À corriger" not in GC.constat(v), "muret de 70 cm : %s, %s" % (v["hauteur"], GC.constat(v)))
v = regle("Barreaux", D, z_lisses=0.12)
verifie(v["espacement"] == 0.135 and "À corriger" not in GC.constat(v), "lisse basse remontée : barreaux resserrés (%s)" % v["espacement"])
v = regle("Barreaux", D, barreau=GC.G + "Poteau fer coulé 27")
verifie(v["espacement"] == 0.115 and v["repartition"] == GC.NORME, "autre barreau : écart recalculé")
# réglages donnés d'un coup par script (rhino/curiosity.py) : le chiffre donné l'emporte, dans n'importe quel ordre
s = GC.spec("Barreaux")
v = dict(s["constrain"](dict(core.defaults_of(s["tabs"], s["general"]), courbe=D), ""), usage=N.ERP, hauteur=1.1, espacement=0.2)
for n in ("usage", "hauteur", "espacement"):
    v = s["constrain"](v, n)
verifie((v["hauteur"], v["espacement"]) == (1.1, 0.2), "script : %s, %s" % (v["hauteur"], v["espacement"]))
# document en mètres : les champs de longueur n'ont qu'une décimale, l'écart calculé ne doit pas passer pour un choix
core.unit_factor = lambda doc: 1.0
v = s["constrain"](dict(core.defaults_of(s["tabs"], s["general"]), courbe=D), "")
v = s["constrain"](dict(v, espacement=0.1), "usage")
verifie(v["espacement"] == 0.145 and v["repartition"] == GC.NORME, "champ arrondi : %s" % v["espacement"])
# garde-corps posé avant : rien ne bouge, mais le constat est là
ancien = dict(core.defaults_of(GC.spec("Lisses")["tabs"], []), courbe=D, nb_lisses=3, z_lisses=0.12, sur_courbe=GC.FACETTES)
for c in ("usage", "hauteur_mode", "repartition", "support", "marche_h", "marche_d"):
    ancien.pop(c)
s = GC.spec()
v = s["constrain"](dict(core.defaults_of(s["tabs"], s["general"]), **ancien), "")
verifie(all(v[c] == ancien[c] for c in ("hauteur", "nb_lisses", "espacement", "z_lisses")), "garde-corps d'avant : réglages changés")
verifie(releve(v)[0] == releve(ancien)[0] == [0.12, 0.45, 0.78, 1.0], "garde-corps d'avant : lisses %s" % releve(v)[0])
verifie("sert d'appui" in GC.constat(v), "garde-corps d'avant : constat")


# changer de type : les réglages calculés sont refaits pour le nouveau type, un chiffre tapé reste
import gdl_type as T
for t1 in sorted(GC.PRESETS):
    for t2 in sorted(GC.PRESETS):
        f1, f2 = GC.spec(t1), GC.spec(t2)
        v = f2["constrain"](T.reprendre(f1, regle(t1, D), f2, True), "")
        verifie(v["repartition"] == v["hauteur_mode"] == GC.NORME and "À corriger" not in GC.constat(v), "%s -> %s : %s" % (t1, t2, GC.constat(v)))
        v = f2["constrain"](T.reprendre(f1, regle(t1, D, hauteur=1.15), f2, True), "")
        verifie(v["hauteur"] == 1.15, "%s -> %s : hauteur tapée perdue (%s)" % (t1, t2, v["hauteur"]))
# éléments retirés (« Aucun » dans la liste) : ce qui reste est posé, réparti, et jugé
S = GC.SANS
for nom, courbe in sorted(TRACES.items()):
    v = regle("Barreaux", courbe, poteau_src=S)
    lisses, debout = releve(v)
    verifie("À corriger" not in GC.constat(v), "%s, sans poteaux : %s" % (nom, GC.constat(v)))
    q = sorted(debout, key=lambda p: (p[0] + p[1], p[0]) if nom != "arc" else p[0])
    pire = max(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(q, q[1:])) - 0.04
    verifie(len(set(q)) == len(q) and pire < 0.11, "%s, sans poteaux : vide posé %.3f, %d barreaux" % (nom, pire, len(q)))
    verifie(all(min(math.hypot(p[0] - c[0], p[1] - c[1]) for p in q) < 1e-6 for c in (courbe[0], courbe[-1])), "%s : un barreau à chaque bout" % nom)
    for preset in sorted(GC.PRESETS):
        t = GC.constat(regle(preset, courbe, main_courante_src=S))
        attendu = nom.startswith("rampant")
        verifie(("sans main courante" in t) == attendu and ("À corriger" in t) == attendu, "%s, %s, sans main courante : %s" % (preset, nom, t))
for preset in ("Panneaux", "Lisses"):
    a, b = releve(regle(preset, D)), releve(regle(preset, D, poteau_src=S))
    verifie(a[0] == b[0] and len(b[1]) < len(a[1]), "%s, sans poteaux : le reste ne bouge pas" % preset)
    verifie("À corriger" not in GC.constat(regle(preset, D, poteau_src=S)), "%s, sans poteaux : constat" % preset)
# nom de chaque pièce, pour la montrer en bleu dans l'aperçu pendant qu'on la règle : autant d'éléments, dans l'ordre de la pose
for preset in ("Barreaux", "Lisses", "Panneaux"):
    del places[:], TH.posees[:]
    noms = [x[2] for x in GC.build(regle(preset, D))]
    verifie(len(noms) > 2 and set(noms) <= set(GC.ROLES) and "main_courante" in noms and {"Barreaux": "barreau", "Lisses": "lisse", "Panneaux": "panneau"}[preset] in noms,
            "%s : noms des pièces, %s" % (preset, sorted(set(noms))))
# hauteurs demandées aux pièces quand la main courante est retirée
import gdl.hote as H
poteau_, panneau_, demandes = H.poteau, H.panneau, []
H.poteau = lambda h, *a: demandes.append(("debout", round(h, 4))) or poteau_(h, *a)
H.panneau = lambda L, bas, haut: demandes.append(("panneau", round(haut, 4))) or panneau_(L, bas, haut)
for preset, avec, sans in (("Barreaux", 0.89, 0.93), ("Panneaux", 0.9, 1.0)):
    genre = "panneau" if preset == "Panneaux" else "debout"
    for v, attendu in ((regle(preset, D), avec), (regle(preset, D, main_courante_src=S), sans)):
        del demandes[:]
        GC._epaisseur_mc = lambda doc, src, pose: 0.04 if src else 0.0
        GC.build(v)
        verifie((genre, attendu) in demandes, "%s, main courante %s : %s" % (preset, v["main_courante_src"], sorted(set(demandes))))
H.poteau, H.panneau = poteau_, panneau_
v = regle("Lisses", D, main_courante_src=S)
verifie(abs(max(releve(v)[0]) + 0.02 - v["hauteur"]) < 1e-9, "sans main courante : la lisse du haut arrive à la hauteur du garde-corps")
v = regle("Barreaux", D, lisse_src=S)
verifie(len(releve(v)[0]) == 1 and "À corriger" not in GC.constat(v), "sans lisse : %s" % GC.constat(v))
for preset, role in (("Panneaux", "panneau"), ("Barreaux", "barreau"), ("Lisses", "lisse")):
    v = regle(preset, D, **{role + "_src": S})
    verifie("vide de" in GC.constat(v), "%s sans %s : %s" % (preset, role, GC.constat(v)))
    verifie(v["nb_lisses"] == regle(preset, D)["nb_lisses"], "%s sans %s : rien n'est ajouté à la place" % (preset, role))
v = regle("Panneaux", D, main_courante_src=S, hauteur=0.9)
verifie("hauteur 0,90 m" in GC.constat(v), "la hauteur se juge sur le haut des panneaux : %s" % GC.constat(v))
v = regle("Barreaux", D, poteau=GC.AUCUN)
verifie(v["poteau_src"] == S, "« Aucun poteau » des réglages avancés : même effet")
# garde-corps posé sans poteaux avant ce choix : mêmes barreaux, et le trou est signalé
v = dict(regle("Barreaux", D), poteau=GC.AUCUN)
verifie(len(releve(v)[1]) == len(releve(regle("Barreaux", D))[1]) - 4 and "entre barreaux" in GC.constat(v), "posé avant, sans poteaux : %s" % GC.constat(v))
# tout retirer : refusé
v = regle("Panneaux", D, **dict((r + "_src", S) for r in GC.ROLES))
dits = []
GC.rs.MessageBox = lambda t, *a: dits.append(t)
verifie(GC.constat(v) == GC.TOUT_RETIRE and GC.spec()["apres_options"](v, None) is None and dits == [GC.TOUT_RETIRE], "tout retiré : %s" % dits)
verifie(not GC._rien(regle("Panneaux", D, panneau_src=S, main_courante_src=S)), "poteaux seuls : acceptés")
v = regle("Barreaux", D, poteau_src=S)
w = GC.spec("Lisses")["constrain"](T.reprendre(GC.spec("Barreaux"), v, GC.spec("Lisses"), True), "")
verifie(w["poteau_src"] == S and "À corriger" not in GC.constat(w), "changer de type : les poteaux restent retirés")

# élément dont la section n'est pas connue (bloc, poteau par révolution) : pas de verdict sur ses vides, une réserve
v = regle("Barreaux", D, barreau=GC.G + "Poteau par révolution 27")
verifie("À vérifier : vides et appuis propres aux éléments choisis (barreaux)" in GC.constat(v), "élément inconnu : %s" % GC.constat(v))

# ----------------------------------------------------------------------------
# Mur-rideau : allège des fenêtres (rangs de 80 cm et 1,40 m, surface plane de 3 m, document en centimètres)
# ----------------------------------------------------------------------------
MR = TH.TM.MR
core.unit_factor = lambda doc: 100.0
sp = MR.options_spec(TH.TM.COMP, None, None)
opt = dict(core.defaults_of(sp["tabs"], sp["general"]), hauteurs="80, 140", fenetre="F")
apercu = MR._apercu(TH.TM.Surface(lambda x, z: 0.0, True), 100.0)
for plus, attendu in (({"fenetreRang": 2}, "à 0,80 m du bas du mur : en étage, barre d'appui"), ({"fenetreRang": 1}, "à 0,00 m"),
                      ({"fenetreRang": 2, "hauteurs": "95, 205"}, "suffisant en étage d'habitation"),
                      ({"fenetreRang": 2, "hauteurs": "110, 190"}, "rien à ajouter"), ({"fenetre": ""}, "Aucune fenêtre"),
                      ({"fenetreRang": 40}, "n'existe pas")):
    verifie(attendu in apercu.allege(dict(opt, **plus)), "allège %s : %s" % (plus, apercu.allege(dict(opt, **plus))))
noms = [p.name for _t, ps in MR.options_spec(TH.TM.COMP, apercu, None)["tabs"] for p in ps]
verifie("constat_allege" in noms and "constat" in noms, "mur-rideau : constats absents de la fenêtre")


# ----------------------------------------------------------------------------
# Sections notées dans le module, comparées aux vraies pièces
# ----------------------------------------------------------------------------
def sections(dossier):
    import tempfile
    from gdl import Library, Interpreter, hote, matrix as M
    import garde_corps_pieces as GF
    lib = Library([dossier], cache_file=os.path.join(tempfile.gettempdir(), "test_garde_corps_index.json"))

    def bornes(nom, ctx):
        """[(x, y, z)] des tubes de la pièce : leur boîte."""
        out = []
        for f in Interpreter(lib).run_part(lib.find(nom), hote=ctx).shapes:
            if f.kind != "tube" or len(GF._chemin(f)) < 2:
                continue
            p, q = GF._chemin(f)[:2]
            x, y, _axe, _L = GF._repere_tube(p[:3], q[:3])
            pts = [M.apply(f.matrix, [o[k] + c[0] * x[k] + c[1] * y[k] for k in range(3)]) for o in (p, q) for c in f.contours[0]]
            out.append([(min(a[k] for a in pts), max(a[k] for a in pts)) for k in range(3)])
        return out
    droite = lambda k: hote.lisse([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], k)
    for nom, (bas, haut, prof) in N.LISSES.items():
        if nom.startswith("fer_"):       # ferronnerie : dessinée par Curiosity, sans pièce d'Archicad (test_ferronnerie.py)
            continue
        (_x, y, z), = bornes(nom, droite(hote.RAILING_RAIL))
        verifie(all(abs(a - b) < 1e-3 for a, b in ((-z[0], bas), (z[1], haut), (y[1] - y[0], prof))), "section de %s : %s" % (nom, z))
        (_x, y, z), = bornes(nom, droite(hote.RAILING_TOPRAIL))
        verifie(abs(-z[0] - N.MAINS_COURANTES[nom][0]) < 1e-3 and abs(z[1]) < 1e-3, "main courante %s : %s" % (nom, z))
    for nom in ("Poteau fer coulé 27", "Pilastre 27"):
        fut = min(x[1] - x[0] for x, _y, z in bornes(nom, hote.poteau(1.0)) if z[1] - z[0] > 0.5)
        verifie(abs(fut - N.MONTANTS[nom][0]) < 1e-3, "fût de %s : %s" % (nom, fut))
    print("sections des composants : comparées aux pièces")


HSF = next((a for a in sys.argv[1:] if not a.startswith("-")), os.path.join(TH.TM.TV.RACINE, "hsf"))
if os.path.isdir(HSF):
    sections(HSF)
else:
    print("sections des composants : partie sautée, pas de dossier hsf")
print("%d essais, %d faute(s)" % (essais[0], len(fautes)))
for f in fautes[:30]:
    print("  " + f)
sys.exit(1 if fautes else 0)
