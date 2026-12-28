#! python 3
# -*- coding: utf-8 -*-
"""Essai Rhino du retrait des modulateurs de l'interface (28/12), à lancer par _-RunPythonScript.

1. Aucune fenêtre d'options n'a plus d'onglet Modulation (MODULATION_VISIBLE faux).
2. Un garde-corps qui porte une modulation (hauteur par un LFO, 0,90 à 1,20 m) se pose et se
   régénère comme avant : mêmes hauteurs de poteaux que celles calculées par le moteur.
Posé à x = -250 m sur le calque « Curiosity modulation », puis tout est retiré."""
from __future__ import division, print_function, absolute_import
import sys, os
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
for nom in list(sys.modules):
    if nom.startswith("gdl"):
        del sys.modules[nom]
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import System
import gdl_core as core
import gdl_modulation as M
import gdl_modulation_fenetre as MF
import gdl_garde_corps as GC
import gdl_banquette as BQ
import gdl_cuisine as CU
import gdl_corniches as CO

doc = sc.doc
moteur = "IronPython" if sys.platform == "cli" else "Python %d.%d" % sys.version_info[:2]
print("Essai modulateurs cachés (%s) ; MODULATION_VISIBLE = %s" % (moteur, MF.MODULATION_VISIBLE))
for nom, sp in (("garde-corps", GC.spec("Barreaux")), ("banquette", BQ.spec()), ("cuisine", CU.spec()),
                ("corniches", CO.spec())):
    print("  onglet Modulation, %s : %s" % (nom, "présent" if MF.onglet(sp) else "absent"))

avant_objets = set(o.Id for o in doc.Objects)
avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
calque = doc.Layers.FindName("Curiosity modulation")
calque_idx = calque.Index if calque is not None else doc.Layers.Add("Curiosity modulation", System.Drawing.Color.FromArgb(40, 110, 200))
k = core.unit_factor(doc)
spec = GC.spec("Barreaux")
values = core.defaults_of(spec["tabs"], spec["general"])
values["courbe"] = [[0, 0, 0], [6, 0, 0], [6, 3, 0]]
values["entraxe"] = 0.6
b_h = M.bornes_de(GC.cibles(values), GC.GENERATEUR, "hauteur")
values["modulation"] = {"actif": 1, "modules": [dict(M.nouveau_module("lfo"), nom="LFO 1", periodes=2.0, bipolaire=1)],
                        "liens": [M.nouveau_lien("LFO 1", GC.GENERATEUR, "hauteur", b_h)]}


def poser(vals):
    v2 = spec["constrain"](vals)
    idx, nom = core.ensure_definition(doc, spec, v2)
    attr = Rhino.DocObjects.ObjectAttributes()
    attr.LayerIndex = calque_idx
    core._tag(attr, spec, v2)
    doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(-250 * k, 0, 0), attr)
    hs = []
    for o in doc.InstanceDefinitions[idx].GetObjects():
        if isinstance(o, Rhino.DocObjects.InstanceObject) and "oteau" in o.InstanceDefinition.Name:
            bb = o.Geometry.GetBoundingBox(True)
            if abs(bb.Min.Z) / k < 0.01:
                hs.append(round((bb.Max.Z - bb.Min.Z) / k, 3))
    return v2, nom, hs

v2, nom, h1 = poser(values)
print("Posé : %s ; poteaux %d, hauteurs %s" % (nom, len(h1), sorted(set(h1))))
# régénération : les valeurs relues de l'objet (dont values["modulation"]) reconstruisent la même chose
v3, nom2, h2 = poser(dict(v2))
print("Régénéré : même définition %s ; mêmes hauteurs %s" % (nom2 == nom, h1 == h2))
print("Modulation gardée dans les valeurs : %s" % bool(M.lire(v3.get("modulation"))["actif"]))

for o in list(doc.Objects):
    if o.Id not in avant_objets:
        doc.Objects.Delete(o, True)
for _passe in range(5):
    for d in list(doc.InstanceDefinitions):
        if d is not None and not d.IsDeleted and d.Id not in avant_defs and not d.InUse(0):
            doc.InstanceDefinitions.Delete(d.Index, True, True)
cl = doc.Layers.FindName("Curiosity modulation")
if cl is not None and calque is None:
    doc.Layers.Delete(cl.Index, True)
print("Nettoyage : %d objets avant, %d maintenant ; calque restant : %s" %
      (len(avant_objets), len(list(doc.Objects)), doc.Layers.FindName("Curiosity modulation") is not None))
doc.Views.Redraw()
