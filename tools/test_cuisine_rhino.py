#! python 3
# -*- coding: utf-8 -*-
# Test du générateur de cuisine dans Rhino : document neuf, tracé en L, pose sans fenêtre.
# Testé le 04/12/2026 dans Rhino 9 (Python 3) : 3 cuisines posées, premier calcul 235 s (chargement de la bibliothèque).
from __future__ import print_function
import sys, os, json, traceback, time
try:
    import Rhino  # noqa: F401
except ImportError:
    print("Se lance dans Rhino : rien n'a été vérifié.")
    sys.exit(2)
# Lancer dans un document neuf : -RunPythonScript, puis le chemin de ce fichier. Rapport à côté du fichier.
RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RAPPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache", "rapport_cuisine.txt")
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
sys.path.insert(0, os.path.join(RACINE, "rhino"))
sys.path.insert(0, RACINE)
for m in list(sys.modules):
    if m.startswith("gdl"):
        del sys.modules[m]
out = []
def log(*a):
    out.append(" ".join(str(x) for x in a))
    with open(RAPPORT, "w") as f:
        f.write("\n".join(out))
try:
    import scriptcontext as sc
    import Rhino, Rhino.Geometry as rg, Rhino.DocObjects as rdo
    doc = sc.doc
    log("document :", doc.Name, "objets :", doc.Objects.Count, "unité :", doc.ModelUnitSystem)
    import gdl_core as core, gdl_cuisine as K, gdl_cuisine_plan as C
    t = time.time()
    sp = K.spec()
    v = core.defaults_of(sp["tabs"], sp["general"])
    v["courbe"] = [[0, 0, 0], [3.6, 0, 0], [3.6, -2.4, 0]]
    v = K.constrain(v)
    for tr in v["modules"]["troncons"]:
        log("tronçon :", [(m["type"], m["l"]) for m in tr])
    geo = K.build(v)
    log("build : %d éléments en %.1f s" % (len(geo), time.time() - t))
    kinds = {}
    for g, col, k in geo:
        kinds[k] = kinds.get(k, 0) + 1
        if isinstance(g, rg.Brep) and not g.IsValid:
            log("BREP INVALIDE")
    log("genres :", kinds)
    idx, name = core.ensure_definition(doc, sp, v)
    attr = rdo.ObjectAttributes()
    core._tag(attr, sp, v)
    oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Identity, attr)
    bb = doc.Objects.FindId(oid).Geometry.GetBoundingBox(True)
    log("instance :", oid, "boîte :", bb.Min, bb.Max)
    # définitions des éléments
    for d in doc.InstanceDefinitions:
        if d is not None and not d.IsDeleted:
            b = rg.BoundingBox.Empty
            for o in d.GetObjects():
                b.Union(o.Geometry.GetBoundingBox(True))
            log("  déf %s : %d objets, %s" % (d.Name, len(d.GetObjects()), (b.Max - b.Min) if b.IsValid else "vide"))
    # remplacement d'un module par un bloc du modèle (une boîte)
    box = rg.Brep.CreateFromBox(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(0.5, 0.5, 0.7)))
    bi = doc.InstanceDefinitions.Add("Test caisson", "", rg.Point3d.Origin, [box], [rdo.ObjectAttributes()])
    v2 = json.loads(json.dumps(v))
    v2["modules"]["troncons"][0][3]["src"] = "bloc:Test caisson"
    v2["modules"]["troncons"][1][0]["l"] = 0.9
    v2["modules"]["troncons"][1][0]["epingle"] = 1
    v2 = K.constrain(v2)
    for tr in v2["modules"]["troncons"]:
        log("après échange :", [(m["type"], m["l"], m.get("src")) for m in tr])
    idx2, name2 = core.ensure_definition(doc, sp, v2)
    xf = rg.Transform.Translation(0, 5, 0)
    oid2 = doc.Objects.AddInstanceObject(idx2, xf, attr)
    log("deuxième cuisine :", oid2, name2)
    # tracé en I, pièce à gauche, sans hauts
    v3 = core.defaults_of(sp["tabs"], sp["general"])
    v3["courbe"] = [[0, 0, 0], [3.0, 0, 0]]
    v3["cote"] = "gauche"
    v3["hauts"] = 0
    v3 = K.constrain(v3)
    idx3, _n = core.ensure_definition(doc, sp, v3)
    doc.Objects.AddInstanceObject(idx3, rg.Transform.Translation(6, 0, 0), attr)
    log("cuisine en I :", [(m["type"], m["l"]) for m in v3["modules"]["troncons"][0]])
    doc.Views.Redraw()
    log("OK")
except Exception:
    log(traceback.format_exc())
