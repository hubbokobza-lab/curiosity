#! python 3
# -*- coding: utf-8 -*-
"""Essai Rhino du module Courbure (07/12), à lancer par _-RunPythonScript (Python 3 ; la copie avec
« #! python 2 » en première ligne tourne en IronPython).
Garde-corps posés à x = −50 m et au-delà (loin du tri d'Hubert), sur le calque « Curiosity modulation » :
1. courbe en S (NURBS), hauteur des poteaux entre 0,90 et 1,20 m pilotée par la courbure, les deux sens ;
2. même S, virages à gauche seulement, puis à droite seulement ;
3. polyligne en zigzag avec lissage de 1,5 m.
Contrôle : hauteur de chaque poteau face à la courbure du tracé en ce point. Une capture, puis tout est
retiré (objets, définitions, calque) et la vue rendue."""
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

doc = sc.doc
moteur = "IronPython" if sys.platform == "cli" else "Python %d.%d" % sys.version_info[:2]
print("Essai courbure (%s) dans « %s »" % (moteur, doc.Name or "Sans titre"))
SORTIE = os.path.join(RACINE, "travail", "revue", "modulation")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
avant_objets = set(o.Id for o in doc.Objects)
avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
calque = doc.Layers.FindName("Curiosity modulation")
calque_idx = calque.Index if calque is not None else doc.Layers.Add("Curiosity modulation", System.Drawing.Color.FromArgb(40, 110, 200))
k = core.unit_factor(doc)
spec = GC.spec("Barreaux")
B = M.cible("hauteur", "", 0.9, 1.2, 0.05)[2]

# Courbes d'entrée (m), construites comme le fait creer() : polyligne(crv) puis points relatifs
s_crv = rg.Curve.CreateInterpolatedCurve([rg.Point3d(x * k, y * k, 0) for x, y in
                                          ((0, 0), (4, 0), (7, 2), (9, 5), (11, 8), (14, 10), (18, 10))], 3)
zz = rg.PolylineCurve([rg.Point3d(x * k, y * k, 0) for x, y in ((0, 0), (5, 0), (8, 3), (12, 3), (12, 8))])
cas = [("S, les deux sens", s_crv, {}, 0.0),
       ("S, à gauche seulement", s_crv, {"sens": "gauche"}, 0.0),
       ("S, à droite seulement", s_crv, {"sens": "droite"}, 0.0),
       ("zigzag sans lissage", zz, {}, 0.0),
       ("zigzag, lissage 1,5 m", zz, {"lissage": 1.5}, 0.0)]
t_tot = time.time()
for n, (nom, crv, reglages, _r) in enumerate(cas):
    pts = GC.polyligne(crv, doc)
    o = pts[0]
    values = core.defaults_of(spec["tabs"], spec["general"])
    values["courbe"] = [[round(x - o[0], 6), round(y - o[1], 6), round(z - o[2], 6)] for (x, y, z) in pts]
    values["entraxe"] = 1.0
    m = dict(M.nouveau_module("courbure"), nom="Courbure 1", **reglages)
    values["modulation"] = {"actif": 1, "modules": [m], "liens": [M.nouveau_lien("Courbure 1", GC.GENERATEUR, "hauteur", B)]}
    t0 = time.time()
    v2 = spec["constrain"](values)
    idx, defname = core.ensure_definition(doc, spec, v2)
    attr = Rhino.DocObjects.ObjectAttributes()
    attr.LayerIndex = calque_idx
    core._tag(attr, spec, v2)
    dx, dy = -50.0 - 22.0 * (n % 3), 14.0 * (n // 3)
    oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(dx * k, dy * k, 0), attr)
    defn = doc.InstanceDefinitions[idx]
    pieces = [0]

    def compter(d):
        for x in d.GetObjects():
            if isinstance(x, Rhino.DocObjects.InstanceObject):
                compter(x.InstanceDefinition)
            else:
                pieces[0] += 1
    compter(defn)
    # poteaux : (u, courbure signée au point, hauteur)
    trace = rg.PolylineCurve([rg.Point3d(x * k, y * k, z * k) for x, y, z in values["courbe"]])
    L = trace.GetLength()
    C = M.courbe_de(values["courbe"])
    ligne = []
    for x in defn.GetObjects():
        if not isinstance(x, Rhino.DocObjects.InstanceObject):
            continue
        nm = x.InstanceDefinition.Name + " " + (x.InstanceDefinition.Description or "")
        bb = x.Geometry.GetBoundingBox(True)
        if "oteau" in nm and abs(bb.Min.Z) / k < 0.01:
            c = bb.Center
            ok, t = trace.ClosestPoint(rg.Point3d(c.X, c.Y, 0))
            u = trace.GetLength(rg.Interval(trace.Domain.Min, t)) / L if ok and t > trace.Domain.Min else 0.0
            ligne.append((round(u, 2), round(C.signee(u, m.get("lissage") or 0.0), 2), round((bb.Max.Z - bb.Min.Z) / k, 2)))
    ligne.sort()
    hs = [h for _u, _c, h in ligne]
    print("%s : %d pièces en %.1f s, %d poteaux de %.2f à %.2f m" % (nom, pieces[0], time.time() - t0, len(ligne), min(hs), max(hs)))
    print("   (u, courbure 1/m, hauteur) : %s" % ligne)
print("Total : %.1f s" % (time.time() - t_tot))

vue = doc.Views.ActiveView
vp = vue.ActiveViewport
camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
try:
    boite = rg.BoundingBox.Empty
    for x in doc.Objects:
        if x.Id not in avant_objets:
            boite.Union(x.Geometry.GetBoundingBox(True))
    vp.ZoomBoundingBox(boite)
    vue.Redraw()
    chemin = os.path.join(SORTIE, "courbure_%s.png" % ("ipy" if sys.platform == "cli" else "py3"))
    vue.CaptureToBitmap(System.Drawing.Size(1400, 800)).Save(chemin)
    print("Capture : %s" % chemin)
finally:
    vp.SetCameraLocations(camera[1], camera[0])
    vp.Camera35mmLensLength = camera[2]

for x in list(doc.Objects):
    if x.Id not in avant_objets:
        doc.Objects.Delete(x, True)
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
