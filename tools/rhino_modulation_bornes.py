#! python 3
# -*- coding: utf-8 -*-
"""Essai Rhino des bornes et pas (06/12), à lancer par _-RunPythonScript (Python 3 ; la copie sans la
première ligne tourne en IronPython).

1. Garde-corps sur le calque « Curiosity modulation » : hauteur par un LFO entre 0,90 et 1,20 m par pas
   de 5 cm, rotation des barreaux par un séquenceur euclidien E(3, 8) entre 0 et 45°, couleur des
   poteaux par un séquenceur à 8 pas en curseurs. Contrôle : hauteurs dans l'intervalle et sur le pas,
   main courante qui suit, rotations prises.
2. Onglet Modulation construit dans une fenêtre NON modale (sc.sticky["curiosity_modulation_essai"]),
   laissée ouverte pour la capture ; la fermer en relançant le script avec CURIOSITY_FERMER=1 ou par
   tools/rhino_modulation_bornes_fermer (voir la fin).
Capture dans travail/revue/modulation/bornes_*.png, puis tout ce qui a été posé est retiré, le calque
supprimé et la vue rendue."""
from __future__ import division, print_function, absolute_import
import sys, os, time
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
import gdl_garde_corps as GC

CLE = "curiosity_modulation_essai"
ancienne = sc.sticky.get(CLE)
if ancienne is not None:  # fenêtre d'un essai précédent
    try:
        ancienne.Close()
    except Exception:
        pass
    sc.sticky.pop(CLE, None)
if os.environ.get("CURIOSITY_FERMER"):
    print("Fenêtre d'essai fermée")
    raise SystemExit

doc = sc.doc
moteur = "IronPython" if sys.platform == "cli" else "Python %d.%d" % sys.version_info[:2]
print("Essai bornes et pas (%s) dans « %s »" % (moteur, doc.Name or "Sans titre"))
SORTIE = os.path.join(RACINE, "travail", "revue", "modulation")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
avant_objets = set(o.Id for o in doc.Objects)
avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
calque = doc.Layers.FindName("Curiosity modulation")
if calque is None:
    calque_idx = doc.Layers.Add("Curiosity modulation", System.Drawing.Color.FromArgb(40, 110, 200))
else:
    calque_idx = calque.Index
k = core.unit_factor(doc)

spec = GC.spec("Barreaux")
values = core.defaults_of(spec["tabs"], spec["general"])
values["courbe"] = [[0, 0, 0], [6, 0, 0], [6, 3, 0]]
values["entraxe"] = 0.6
cibles = GC.cibles(values)
b_h = M.bornes_de(cibles, GC.GENERATEUR, "hauteur")
print("Bornes déclarées : hauteur %s" % b_h)
seq = dict(M.nouveau_module("sequenceur"), nom="Séquenceur 1", nombre=5, mode="curseurs")
seq.update(dict(("valeur%d" % q, v) for q, v in zip(range(1, 6), (0.0, 0.25, 0.5, 0.75, 1.0))))
values["modulation"] = {
    "actif": 1,
    "modules": [dict(M.nouveau_module("lfo"), nom="LFO 1", periodes=2.0, bipolaire=1),
                dict(M.nouveau_module("euclidien"), nom="Euclidien 1", pas=8, impulsions=3),
                seq],
    "liens": [M.nouveau_lien("LFO 1", GC.GENERATEUR, "hauteur", b_h),
              M.nouveau_lien("Euclidien 1", "barreau", "rotation", dict(M.bornes_de(cibles, "barreau", "rotation"), min=0.0, max=45.0, pas=45.0)),
              dict(M.nouveau_lien("Séquenceur 1", "poteau", M.COULEUR, M.bornes_de(cibles, "poteau", M.COULEUR)),
                   couleur_a=[40, 110, 200], couleur_b=[230, 60, 60])]}

t0 = time.time()
v2 = spec["constrain"](values)
idx, nom = core.ensure_definition(doc, spec, v2)
attr = Rhino.DocObjects.ObjectAttributes()
attr.LayerIndex = calque_idx
core._tag(attr, spec, v2)
oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(0, -60 * k, 0), attr)
obj = doc.Objects.FindId(oid)
defn = doc.InstanceDefinitions[idx]
pieces = [0]


def compter(d):
    for o in d.GetObjects():
        if isinstance(o, Rhino.DocObjects.InstanceObject):
            compter(o.InstanceDefinition)
        else:
            pieces[0] += 1
compter(defn)
print("Garde-corps posé en %.1f s, %d pièces : %s" % (time.time() - t0, pieces[0], nom))

hauteurs, rotations, couleurs = [], set(), set()
for o in defn.GetObjects():
    if not isinstance(o, Rhino.DocObjects.InstanceObject):
        continue
    n = o.InstanceDefinition.Name + " " + (o.InstanceDefinition.Description or "")
    bb = o.Geometry.GetBoundingBox(True)
    if M.PREFIXE_TEINTE in n:
        c = o.InstanceDefinition.GetObjects()[0].Attributes.ObjectColor
        couleurs.add((c.R, c.G, c.B))
    if "oteau" in n and abs(bb.Min.Z) / k < 0.01:
        hauteurs.append(round((bb.Max.Z - bb.Min.Z) / k, 3))
    if "oteau" in n and abs(bb.Min.Z) / k >= 0.01:  # barreaux : même composant que les poteaux, posés au-dessus de la lisse basse
        x = o.InstanceXform
        import math
        rotations.add(int(round(math.degrees(math.atan2(x.M10, x.M00)))) % 180)
    if "main courante" in n.lower():
        print("Main courante : z de %.3f à %.3f m" % (bb.Min.Z / k, bb.Max.Z / k))
hors = [h for h in hauteurs if not (0.9 - 0.002 <= h <= 1.2 + 0.002)]
hors_pas = [h for h in hauteurs if abs((h - 0.9) / 0.05 - round((h - 0.9) / 0.05)) > 0.05]
print("Poteaux : %d, hauteurs %s" % (len(hauteurs), sorted(set(hauteurs))))
print("  hors de 0,90..1,20 : %s ; hors du pas de 5 cm : %s" % (hors, hors_pas))
print("Barreaux : orientations (°, modulo 180 ; deux directions du tracé, 0 et 90) %s" % sorted(rotations))
print("Poteaux teintés : %d couleurs %s" % (len(couleurs), sorted(couleurs)))

# Continu : profil de la hauteur le long du tracé, sans indice
print("Profil continu (u, hauteur) : %s" % [(round(u, 3), v) for u, v in M.echantillonner(v2, GC.GENERATEUR, "hauteur", 8, base=1.0)])

# Capture du garde-corps
vue = doc.Views.ActiveView
vp = vue.ActiveViewport
camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
try:
    vp.ZoomBoundingBox(obj.Geometry.GetBoundingBox(True))
    vue.Redraw()
    chemin = os.path.join(SORTIE, "bornes_garde_corps_%s.png" % ("ipy" if sys.platform == "cli" else "py3"))
    vue.CaptureToBitmap(System.Drawing.Size(1200, 700)).Save(chemin)
    print("Capture : %s" % chemin)
finally:
    vp.SetCameraLocations(camera[1], camera[0])
    vp.Camera35mmLensLength = camera[2]

# Nettoyage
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
restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in avant_defs]
print("Nettoyage : %d objets avant, %d maintenant ; définitions restantes : %s ; calque : %s" %
      (len(avant_objets), len(list(doc.Objects)), restes, doc.Layers.FindName("Curiosity modulation") is not None))
vue.Redraw()

# Onglet Modulation dans une fenêtre non modale (pour le regarder ; rien n'est posé par elle)
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_modulation_fenetre as MF
ed_ = MF.EditeurModulation().configurer(v2["modulation"], GC.cibles)
ed_.actualiser(v2)
for l in ed_.mod["liens"]:  # graphe de chaque branchement : valeurs dans les bornes
    genre, data = ed_._courbe_lien(l)
    if genre == "courbe":
        print("Graphe %s -> %s : de %s à %s" % (l["module"], l["param"], min(data), max(data)))
f = ef.Form()
f.Title = "Essai Curiosity : onglet Modulation (fenêtre d'essai, à fermer)"
f.Content = ed_
f.Resizable = True
f.ClientSize = ed.Size(920, 580)
f.Owner = Rhino.UI.RhinoEtoApp.MainWindow
f.Show()
sc.sticky[CLE] = f
print("Fenêtre d'essai ouverte (non modale)")
