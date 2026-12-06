#! python 3
# -*- coding: utf-8 -*-
"""Revue de la modulation dans Rhino (05/12), à lancer par _-RunPythonScript.

1. Neutralité : un garde-corps posé avec l'onglet Modulation laissé tel quel doit donner le même bloc
   (même nom de définition, mêmes pièces, même boîte) que sans la branche. Le script s'exécute depuis
   n'importe quel worktree (variable CURIOSITY_RACINE, sinon le sien) et écrit une ligne comparable
   dans travail/revue/modulation/neutre.txt.
2. Valeurs extrêmes (seulement si gdl_modulation existe) : amplitude énorme sur l'échelle en z et sur la
   hauteur, fréquence nulle, décalage très négatif -> aucune pièce sous le sol, hauteurs dans 0,3..3 m,
   message des valeurs bornées.
Pose 80 m sous l'origine, capture dans travail/revue/modulation/, puis retire tout (objets, définitions)
et rend la vue."""
from __future__ import division, print_function, absolute_import
import sys, os, time, io
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
import gdl_garde_corps as GC
try:
    import gdl_modulation as M
except ImportError:
    M = None

doc = sc.doc
SORTIE = os.path.join(RACINE, "travail", "revue", "modulation")  # travail : lien vers le dossier commun
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
branche = os.path.basename(RACINE)
moteur = "IronPython" if sys.platform == "cli" else "Python %d.%d" % sys.version_info[:2]
print("Revue modulation (%s, %s) dans « %s »" % (branche, moteur, doc.Name or "Sans titre"))
avant_objets = set(o.Id for o in doc.Objects)
avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
k = core.unit_factor(doc)


def compter(defn, n=None):
    """Nombre de pièces (géométries non bloc) d'une définition, blocs imbriqués compris."""
    n = n if n is not None else [0]
    for o in defn.GetObjects():
        if isinstance(o, Rhino.DocObjects.InstanceObject):
            compter(o.InstanceDefinition, n)
        else:
            n[0] += 1
    return n[0]


def poser(values, y, nom):
    t0 = time.time()
    values = spec["constrain"](values)
    idx, defname = core.ensure_definition(doc, spec, values)
    attr = Rhino.DocObjects.ObjectAttributes()
    core._tag(attr, spec, values)
    oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(0, y * k, -80 * k), attr)
    obj = doc.Objects.FindId(oid)
    dt = time.time() - t0
    bb = obj.Geometry.GetBoundingBox(True)
    pieces = compter(doc.InstanceDefinitions[idx])
    hauteurs = []
    for o in doc.InstanceDefinitions[idx].GetObjects():
        if isinstance(o, Rhino.DocObjects.InstanceObject) and "oteau" in (o.InstanceDefinition.Name + (o.InstanceDefinition.Description or "")):
            b = o.Geometry.GetBoundingBox(True)
            if abs(b.Min.Z) / k < 0.01:
                hauteurs.append(round((b.Max.Z - b.Min.Z) / k, 3))
    ligne = "%s | %s | %s | %d pièces | boîte z %.3f..%.3f, x %.3f..%.3f | %.1f s" % (
        nom, branche, defname, pieces, bb.Min.Z / k + 80, bb.Max.Z / k + 80, bb.Min.X / k, bb.Max.X / k, dt)
    print(ligne)
    if hauteurs:
        print("   poteaux : %d, de %.3f à %.3f m" % (len(hauteurs), min(hauteurs), max(hauteurs)))
    print("   Texte utilisateur Modulation : %r" % obj.Attributes.GetUserString("Modulation"))
    return ligne, bb


spec = GC.spec("Barreaux")
base = core.defaults_of(spec["tabs"], spec["general"])
base["courbe"] = [[0, 0, 0], [6, 0, 0], [6, 3, 0]]
lignes = []
# règle d936286 (gdl_core) : onglets dont les champs sont grisés tant que « Aucune variation » est choisi
import gdl_modulation_fenetre as MF
onglets = list(spec["tabs"]) + [t for t in [MF.onglet(spec)] if t]
inter = [t for t, ps in onglets if ps and ps[0].kind == "choice" and any(
    v == "" and str(l).startswith("Aucune variation") for v, l in (ps[0].options or []))]
print("Onglets : %s ; grisables par « Aucune variation » : %s" % ([t for t, _p in onglets], inter))
if hasattr(GC, "cibles"):
    for role, lab, params in GC.cibles(base):
        print("Cibles %s : %s" % (lab, ", ".join(c[0] for c in params)))
# 1. Neutralité : sans clé (comme sans la branche), puis avec l'onglet laissé tel quel (valeur par défaut)
l, _bb = poser(dict(base), 0, "sans onglet")
lignes.append(l)
if M is not None:
    l, _bb = poser(dict(base, modulation=M.vide()), 0, "onglet intact")
    lignes.append(l)
with io.open(os.path.join(SORTIE, "neutre.txt"), "a", encoding="utf-8") as f:
    for l in lignes:
        f.write(u"%s | %s\n" % (time.strftime("%H:%M"), l))

# 2. Valeurs extrêmes
if M is not None:
    lfo = lambda **kw: dict(M.nouveau_module("lfo"), nom="LFO", **kw)
    cas = [
        ("échelle z énorme (hors cibles : ignorée)", {"actif": 1, "modules": [lfo(periodes=2.0)],
                              "liens": [dict(M.nouveau_lien("LFO", "poteau", "echelle_z"), profondeur=1e6),
                                        dict(M.nouveau_lien("LFO", "barreau", "echelle_z"), profondeur=-1e6)]}),
        ("fréquence nulle, décalage -50 m", {"actif": 1, "modules": [lfo(periodes=0.0, phase=0.25)],
                              "liens": [dict(M.nouveau_lien("LFO", "barreau", "decalage_z"), profondeur=-50.0),
                                        dict(M.nouveau_lien("LFO", "poteau", "rotation"), profondeur=0.0)]}),
        ("hauteur énorme (patch)", {"actif": 1, "version": 2, "modules": [
            {"id": "l", "type": "lfo", "nom": "LFO", "params": {"freq": 1.0, "phase": 0.0, "largeur": 0.5, "bipolaire": 1}}],
            "cables": [{"de": ["l", "sin"], "vers": ["objet", "garde-corps/hauteur"], "att": 1000.0}], "cibles": {}}),
    ]
    for n, (nom, mod) in enumerate(cas):
        _l, bb = poser(dict(base, modulation=mod), 6 * (n + 1), nom)
        sous_sol = bb.Min.Z / k + 80
        print("   %s : point le plus bas %.3f m %s" % (nom, sous_sol, "OK" if sous_sol > -0.001 else "SOUS LE SOL"))

vue = doc.Views.ActiveView
vp = vue.ActiveViewport
camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
try:
    boite = rg.BoundingBox.Empty
    for o in doc.Objects:
        if o.Id not in avant_objets:
            boite.Union(o.Geometry.GetBoundingBox(True))
    vp.ZoomBoundingBox(boite)
    vue.Redraw()
    chemin = os.path.join(SORTIE, "revue_%s_%s.png" % (branche, "ipy" if sys.platform == "cli" else "py3"))
    vue.CaptureToBitmap(System.Drawing.Size(1400, 800)).Save(chemin)
    print("Capture : %s" % chemin)
finally:
    vp.SetCameraLocations(camera[1], camera[0])
    vp.Camera35mmLensLength = camera[2]

for o in list(doc.Objects):
    if o.Id not in avant_objets:
        doc.Objects.Delete(o, True)
for _passe in range(5):
    for d in list(doc.InstanceDefinitions):
        if d is not None and not d.IsDeleted and d.Id not in avant_defs and not d.InUse(0):
            doc.InstanceDefinitions.Delete(d.Index, True, True)
restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in avant_defs]
print("Nettoyage : %d objets avant, %d maintenant ; définitions restantes : %s" %
      (len(avant_objets), len(list(doc.Objects)), restes))
vue.Redraw()
