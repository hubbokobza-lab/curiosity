# -*- coding: utf-8 -*-
"""Test des portes et fenêtres dans Rhino : un mur de 9 x 0,25 x 2,7 m, une fenêtre, une porte et la même porte inversée.

Dans Rhino :  _-RunPythonScript "<projet>/tools/rhino_mur_test.py"
Calque « Test mur » ; les objets sont posés sans questions (mêmes fonctions que la commande Curiosity).
"""
from __future__ import division, print_function, absolute_import
import os, sys
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    ROOT = os.environ.get("CURIOSITY_ROOT", "")
print("Test mur : dossier", ROOT or "(introuvable, définir CURIOSITY_ROOT)")
for d in (os.path.join(ROOT, "rhino"), ROOT):  # ROOT en tête : paquet gdl/ avant rhino/gdl.py
    if d not in sys.path:
        sys.path.insert(0, d)
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
# Rhino garde les modules déjà chargés, parfois depuis un autre dossier (autre branche, paquet installé) :
# on les oublie pour relire ceux de ce dossier.
for _n in list(sys.modules):
    if _n == "gdl" or _n.startswith("gdl.") or _n.startswith("gdl_"):
        del sys.modules[_n]
import gdl_lib, gdl_mur, gdl_core


def mur(doc, k, x0=0.0, longueur=9.0, ep=0.25, h=2.7):
    lay = doc.Layers.FindByFullPath("Test mur", -1)
    if lay < 0:
        l = rdo.Layer()
        l.Name = "Test mur"
        lay = doc.Layers.Add(l)
    a = rdo.ObjectAttributes()
    a.LayerIndex = lay
    box = rg.Box(rg.Plane.WorldXY, rg.Interval(x0 * k, (x0 + longueur) * k), rg.Interval(0, ep * k), rg.Interval(0, h * k))
    return doc.Objects.AddBrep(box.ToBrep(), a)


def main(noms=("Fenêtre 27", "Porte 27", "Porte 27"), ep=0.25):
    doc = sc.doc
    k = gdl_core.unit_factor(doc)
    wid = mur(doc, k, ep=ep)
    brep = gdl_mur._brep_of(wid)
    poses = []
    for i, nom in enumerate(noms):
        spec = gdl_lib.spec_for(nom)
        if spec is None:
            print("introuvable :", nom)
            continue
        values = gdl_core.defaults_of(spec["tabs"], spec["general"])
        x = (1.5 + 3.0 * i) * k
        r = gdl_mur.mur_solide(brep, rg.Point3d(x, 0, 1.0 * k))  # face y = 0, côté ouverture
        o, n, e = r
        oid = gdl_mur.poser(spec, values, (rg.Point3d(o.X, o.Y, 0), n, e, wid), allege=0.9 if gdl_mur.est_fenetre(spec.get("path", nom)) else 0.0, inverse=(i == 2))
        brep = gdl_mur._brep_of(wid)
        print(nom, "épaisseur mesurée %.3f" % (e / k), "->", oid)
        poses.append(oid)
    bb = doc.Objects.FindId(wid).Geometry.GetBoundingBox(True)
    bb.Inflate(1.0 * k)
    for v in doc.Views:
        v.ActiveViewport.ZoomBoundingBox(bb)
    doc.Views.Redraw()
    print("Test mur terminé :", len(poses), "objet(s) posé(s) sur le calque « Test mur »")
    return wid, poses


try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
