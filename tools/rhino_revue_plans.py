# -*- coding: utf-8 -*-
u"""Revue des plans cotés dans les vraies fenêtres (Rhino 8 ou 9), avec leur vrai aperçu : dispositions dans une emprise, mobilier
groupé, végétation ; puis la pièce réglée en bleu (garde-corps, escalier). Relève le temps d'ouverture, celui de chaque réglage, et la part du plan ; montre chaque fenêtre puis la ferme.
Ne pose aucun objet, mais l'aperçu crée des définitions de bloc : à lancer dans un DOCUMENT NEUF ET VIDE, à fermer ensuite sans
l'enregistrer. S'arrête si le document contient un objet. Les définitions créées sont retirées par identifiant.
Réglages : sc.sticky["curiosity_plans"] = {"duree": 4, "seulement": ["tables", "massif"]}. Rapport : plans.txt à côté du paquet.
Lancer : _-RunPythonScript ".../tools/rhino_revue_plans.py" """
from __future__ import print_function, division
import io
import os
import sys
import time
import traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
for _p in (os.path.join(RACINE, "rhino"), RACINE):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

import Rhino
import scriptcontext as sc
import Eto.Forms as ef
import gdl_core as core
import gdl_disposer as GD
import gdl_dispositions as GM
import gdl_garde
import gdl_habillage
import gdl_vegetation as GV

R = sc.sticky.get("curiosity_plans") or {}
DUREE, SEULEMENT = float(R.get("duree", 4.0)), R.get("seulement")
lignes, fautes = [], []
SALLE = [[0, 0, 0], [9, 0, 0], [9, 4, 0], [6, 4, 0], [6, 7, 0], [0, 7, 0]]
MUR = [[0, 0, 0], [5, 0, 0], [5, 0, 2.6], [0, 0, 2.6]]
JARDIN = {"type": "ligne", "ferme": True, "pts": [[0, 0, 0], [40, 0, 0], [40, 25, 0], [12, 30, 0], [0, 20, 0]]}
ALLEE = {"type": "ligne", "ferme": False, "pts": [[0, 0, 0], [20, 3, 0], [40, 0, 0]]}


def cas():
    for t, _lab in GD.VARIANTES:
        yield t, GD.spec(t), {"emprise": MUR if t == "cadres" else SALLE, "trous": []}, ("marge", "graine")
    for t in GM.ORDRE:
        yield t, GM.spec(t), {}, ()
    yield "massif", GV.spec("bouleau"), {"supports": [JARDIN], "marge": 2.0}, ("graine", "densite")
    yield "alignement", GV.spec("chene"), {"supports": [ALLEE]}, ("entraxe",)


def montrer(nom, s, v, reglages):
    doc = sc.doc
    habits = gdl_habillage.pour(s)
    plan = [0.0]
    for onglet, f in list(habits["schemas"].items()):
        def chrono(vals, W, H, f=f):
            t = time.time()
            r = f(vals, W, H)
            plan[0] = time.time() - t
            return r
        habits["schemas"][onglet] = chrono
    t = time.time()
    repere = gdl_garde.marque()
    w = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], dict(core.defaults_of(s["tabs"], s["general"]), **v),
                           core.unit_factor(doc), core.unit_label(doc), s["constrain"], s["build"], None, habits)
    ouverture = time.time() - t
    rang = next((i for i, p in enumerate(w.pages) if p[0] in habits["schemas"]), 0)
    w._ouvrir(rang)
    temps = []
    for n in reglages:
        c = w.ctrl[n]
        t = time.time()
        c.Value = c.Value * 1.2 + (1 if n == "graine" else 0)
        w.changed = n
        w._refresh(None, None)
        temps.append(u"%s %.2f s" % (n, time.time() - t))
    cotes = [p[1] for p in w.schema.dessin if p[0] == "c"]
    lignes.append(u"%s : ouverture %.2f s, plan %.3f s, %d traits, cotes %s ; %s" % (
        nom, ouverture, plan[0], len(w.schema.dessin), u", ".join(cotes) or u"aucune", u" ; ".join(temps)))
    if not w.schema.dessin:
        fautes.append(u"%s : pas de plan" % nom)
    if plan[0] > 0.2:
        fautes.append(u"%s : plan en %.2f s" % (nom, plan[0]))
    m = ef.UITimer()
    m.Interval = DUREE

    def fin(sender, e):
        w.Close(False)
    m.Elapsed += gdl_garde.protege(fin, muet=True)
    m.Start()
    try:
        w.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
    finally:
        m.Stop()
        w.timer.Stop()
        gdl_garde.liberer(repere, w, w.timer, m)      # jamais w.Dispose() : une fenêtre cachée de plus à chaque fois (Mac)
        m.Dispose()


def bleues():
    """Pièce réglée en bleu : (nom, fiche, réglages, champs à régler l'un après l'autre)."""
    import escalier
    import gdl_garde_corps as GC
    yield "bleu garde-corps", GC.spec("Lisses"), {"courbe": [[0, 0, 0], [3, 0, 0], [3, 2, 0]]}, ("hauteur", "entraxe", "nb_lisses")
    yield "bleu escalier", escalier.spec_variante("quart_balance"), {"structure": escalier.LIMONS}, ("h_marche", "h_limon")


def montrer_bleues(nom, s, v, champs):
    """Chaque champ est réglé à son tour ; à l'écran, sa pièce doit être bleue et le reste garder sa teinte."""
    doc = sc.doc
    repere = gdl_garde.marque()
    vals = s["constrain"](dict(core.defaults_of(s["tabs"], s["general"]), **v)) if s["constrain"] else v
    w = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], vals, core.unit_factor(doc), core.unit_label(doc),
                           s["constrain"], s.get("apercu") or s["build"], None, gdl_habillage.pour(s))
    n = [0]

    def tic(sender, e):
        if n[0] >= len(champs):
            w.Close(False)
            return
        c = champs[n[0]]
        n[0] += 1
        w._ouvrir([i for i, p in enumerate(w.pages) if c in p[3]][0])
        w._viser(c)
        lignes.append(u"%s : %s, en bleu : %s ; pièces présentes : %s" % (
            nom, c, u", ".join(sorted(w.view._bleues())) or u"rien", u", ".join(sorted(w.view.traits_de))))
        if not w.view._bleues():
            fautes.append(u"%s : %s ne montre aucune pièce" % (nom, c))
    m = ef.UITimer()
    m.Interval = DUREE
    m.Elapsed += gdl_garde.protege(tic, muet=True)
    m.Start()
    try:
        w.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
    finally:
        m.Stop()
        w.timer.Stop()
        gdl_garde.liberer(repere, w, w.timer, m)      # jamais w.Dispose() : une fenêtre cachée de plus à chaque fois (Mac)
        m.Dispose()


def revue():
    doc = sc.doc
    if len(list(doc.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()))):
        fautes.append(u"document non vide : rien fait")
        return
    avant = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    try:
        for nom, s, v, reglages in cas():
            if SEULEMENT and nom not in SEULEMENT:
                continue
            try:
                montrer(nom, s, v, reglages)
            except Exception:
                fautes.append(u"%s : %s" % (nom, traceback.format_exc()))
        for nom, s, v, champs in bleues():
            if not SEULEMENT or nom in SEULEMENT:
                try:
                    montrer_bleues(nom, s, v, champs)
                except Exception:
                    fautes.append(u"%s : %s" % (nom, traceback.format_exc()))
    finally:
        for _passage in range(4):       # un bloc contenu dans un autre ne part qu'après lui
            for d in [d for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in avant]:
                core.effacer_bloc(doc, d)


try:
    revue()
except Exception:
    fautes.append(traceback.format_exc())
with io.open(os.path.join(RACINE, "plans.txt"), "w", encoding="utf-8") as f:
    f.write(u"\n".join(lignes + [u"%d faute(s)" % len(fautes)] + [u"%s" % x for x in fautes]))
print("plans.txt : %d faute(s)" % len(fautes))
