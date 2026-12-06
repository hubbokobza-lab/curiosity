#! python 3
# -*- coding: utf-8 -*-
"""Essai de la modulation dans Rhino (garde-corps), à lancer par _-RunPythonScript.

Pose, 60 m sous l'origine, un garde-corps en L dont les poteaux ondulent en hauteur (LFO sur
la prise Hauteur ; l'échelle en z des poteaux, hors cibles, est ignorée avec un message), les barreaux tournent selon un bruit et passent du bleu à l'ocre (rampe u sur la
couleur) ; capture la vue dans travail/modulation_*.png, puis retire tout ce qu'il a ajouté
(objets et définitions de blocs) et rend la vue telle qu'elle était.
Variable d'environnement CURIOSITY_DIALOGUE=1 : ouvre aussi la fenêtre d'options (à fermer à la main).
Sans la ligne « #! python 3 » (copie *_ipy.py), Rhino 9 l'exécute en IronPython 2.7 comme Rhino 7."""
from __future__ import division, print_function, absolute_import
import sys, os, time
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(RACINE, "rhino"), RACINE):  # racine avant rhino/ : le paquet gdl, pas rhino/gdl.py
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import System
for nom in ("gdl_core", "gdl_repartition", "gdl_modulation", "gdl_fenetre", "gdl_modulation_fenetre", "gdl_patch", "gdl_patch_fenetre", "gdl_garde_corps"):
    if nom in sys.modules:
        del sys.modules[nom]
import gdl_core as core
import gdl_modulation as M
import gdl_garde_corps as GC

doc = sc.doc
moteur = "IronPython" if sys.platform == "cli" else "Python %d.%d" % sys.version_info[:2]
print("Essai modulation (%s) dans « %s »" % (moteur, doc.Name or "Sans titre"))
avant_objets = set(o.Id for o in doc.Objects)
avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)

spec = GC.spec("Barreaux")
values = core.defaults_of(spec["tabs"], spec["general"])
values["courbe"] = [[0, 0, 0], [6, 0, 0], [6, 3, 0]]
values["entraxe"] = 0.6
values["espacement"] = 0.15
values["modulation"] = {
    "actif": 1,
    "modules": [dict(M.nouveau_module("lfo"), nom="LFO 1", periodes=2.0),
                dict(M.nouveau_module("bruit"), nom="Bruit 1", echelle=0.15, graine=3),
                dict(M.nouveau_module("rampe"), nom="Rampe 1"),
                dict(M.nouveau_module("formule"), nom="Formule 1", expression="0.5*cos(2*pi*u)")],
    "liens": [dict(M.nouveau_lien("LFO 1", GC.GENERATEUR, "hauteur"), profondeur=0.35),
              dict(M.nouveau_lien("Formule 1", GC.GENERATEUR, "hauteur"), profondeur=0.2),
              dict(M.nouveau_lien("LFO 1", "poteau", "echelle_z"), profondeur=0.35),  # ignoré, avec message
              dict(M.nouveau_lien("Bruit 1", "barreau", "rotation"), profondeur=40.0),
              dict(M.nouveau_lien("Rampe 1", "barreau", M.COULEUR), profondeur=1.0,
                   couleur_a=[40, 110, 200], couleur_b=[230, 150, 40])]}

PATCH = {"actif": 1, "version": 2, "modules": [
    {"id": "lent", "type": "lfo", "nom": "LFO lent", "params": {"freq": 1.0, "phase": 0.0, "largeur": 0.5, "bipolaire": 0}},
    {"id": "rapide", "type": "lfo", "nom": "LFO rapide", "params": {"freq": 1.5, "phase": 0.0, "largeur": 0.5, "bipolaire": 1}},
    {"id": "seq", "type": "sequenceur", "nom": "Séquenceur", "params": dict([("pas%d" % k, [0.0, 1.0, 0.5][k % 3]) for k in range(1, 9)], longueur=3)},
    {"id": "q", "type": "quantifieur", "nom": "Quantifieur", "params": {"pas": 0.05}}],
    "cables": [{"de": ["lent", "sin"], "vers": ["rapide", "freq"], "att": 3.0},
               {"de": ["rapide", "sin"], "vers": ["q", "in"], "att": 0.35},
               {"de": ["q", "out"], "vers": ["objet", "garde-corps/hauteur"], "att": 1.0},
               {"de": ["seq", "out"], "vers": ["objet", "poteau/couleur"], "att": 1.0}],
    "cibles": {"garde-corps/hauteur": {"min": 0.6}, "poteau/couleur": {"couleur_a": [40, 110, 200], "couleur_b": [230, 60, 60]}}}
if os.environ.get("CURIOSITY_PATCH") or os.path.exists(os.path.join(RACINE, "travail", "modulation_patch.flag")):
    values["modulation"] = PATCH
    values["entraxe"] = 0.4
    print("Scénario patch (VCV Rack) : hauteur du garde-corps et couleur des poteaux")

if os.environ.get("CURIOSITY_DIALOGUE"):
    r = core.ask_options(spec, values, doc)
    print("Fenêtre : %s" % ("annulée" if r is None else "OK, modulation = %s" % M.resume((r or {}).get("modulation"))))

t0 = time.time()
values = spec["constrain"](values)
idx, nom = core.ensure_definition(doc, spec, values)
k = core.unit_factor(doc)
xf = rg.Transform.Translation(0, -60 * k, 0)
attr = Rhino.DocObjects.ObjectAttributes()
core._tag(attr, spec, values)
oid = doc.Objects.AddInstanceObject(idx, xf, attr)
obj = doc.Objects.FindId(oid)
print("Garde-corps posé en %.1f s : %s" % (time.time() - t0, nom))
print("Texte utilisateur Modulation : %s" % obj.Attributes.GetUserString("Modulation"))

# Contrôles : hauteurs des poteaux et couleurs des barreaux
defn = doc.InstanceDefinitions[idx]
hauteurs, couleurs, rot = [], [], set()
for o in defn.GetObjects():
    if not isinstance(o, Rhino.DocObjects.InstanceObject):
        continue
    n = o.InstanceDefinition.Name
    bb = o.Geometry.GetBoundingBox(True)
    if M.PREFIXE_TEINTE in n:
        c = o.InstanceDefinition.GetObjects()[0].Attributes.ObjectColor
        couleurs.append((c.R, c.G, c.B))
        rot.add(round(o.InstanceXform.M00, 3))
    poteau = "Poteau" in n or "Poteau" in (o.InstanceDefinition.Description or "")
    if poteau and abs(bb.Min.Z) / k < 0.01:  # poteaux : au sol (les barreaux partent de la lisse basse)
        hauteurs.append(round((bb.Max.Z - bb.Min.Z) / k, 3))
    elif "main courante" in n.lower() or "Lisse" in n:
        print("Main courante : z de %.3f à %.3f m" % (bb.Min.Z / k, bb.Max.Z / k))
print("Hauteurs des poteaux (m) : %s" % hauteurs)
print("Éléments teintés : %d, %d couleurs différentes, de %s à %s, %d orientations" %
      (len(couleurs), len(set(couleurs)), couleurs[0] if couleurs else None, couleurs[-1] if couleurs else None, len(rot)))

# Capture
vue = doc.Views.ActiveView
vp = vue.ActiveViewport
camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)  # rendue telle quelle à la fin
try:
    vp.ZoomBoundingBox(obj.Geometry.GetBoundingBox(True))
    vue.Redraw()
    dossier = os.path.join(RACINE, "travail")
    chemin = os.path.join(dossier, "modulation_%s%s.png" % ("patch_" if values["modulation"].get("version") == 2 else "",
                                                           "ipy" if sys.platform == "cli" else "py3"))
    bmp = vue.CaptureToBitmap(System.Drawing.Size(1200, 700))
    bmp.Save(chemin)
    print("Capture : %s" % chemin)
finally:
    vp.SetCameraLocations(camera[1], camera[0])
    vp.Camera35mmLensLength = camera[2]

# Nettoyage : tout ce que l'essai a ajouté
if not os.environ.get("CURIOSITY_GARDER"):
    for o in list(doc.Objects):
        if o.Id not in avant_objets:
            doc.Objects.Delete(o, True)
    for _passe in range(4):  # définitions imbriquées : les plus hautes d'abord
        for d in list(doc.InstanceDefinitions):
            if d is not None and not d.IsDeleted and d.Id not in avant_defs and not d.InUse(0):
                doc.InstanceDefinitions.Delete(d.Index, True, True)
    restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in avant_defs]
    print("Nettoyage : %d objets avant, %d maintenant ; définitions restantes : %s" %
          (len(avant_objets), len(list(doc.Objects)), restes))
vue.Redraw()
