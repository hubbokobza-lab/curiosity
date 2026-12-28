# -*- coding: utf-8 -*-
"""Revue du garde-corps dans Rhino : un bloc quelconque à la place des barreaux, des panneaux, de la
main courante, sur une droite, un tracé en pente et une courbe libre.

Lancer avec _-RunPythonScript (IronPython 2.7, Rhino 9) depuis la branche garde-corps. Variables :
    GC_DEPOT   dossier du dépôt (par défaut : le dossier parent de tools/)
    GC_SORTIE  dossier des captures et du rapport (par défaut : travail/revue/garde-corps-blocs)

Règles d'essai dans le Rhino d'un autre (AGENTS.md §9) : tout est posé loin de l'origine (x < -200 m)
sur un calque à part ; le nettoyage final ne supprime que ce que ce script a créé, par identifiants
enregistrés à la création (objets, définitions, calque) ; la vue Perspective est remise comme avant.
"""
from __future__ import print_function, division
import os, sys, time, math, traceback

try:
    DEPOT = os.environ.get("GC_DEPOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    DEPOT = os.environ["GC_DEPOT"]
SORTIE = os.environ.get("GC_SORTIE") or os.path.join(DEPOT, "travail", "revue", "garde-corps-blocs")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
_log = open(os.path.join(SORTIE, "rapport.txt"), "w")


def ecrire(*a):
    _log.write(" ".join(str(x) for x in a) + "\n")
    _log.flush()


for p in (os.path.join(DEPOT, "rhino"), DEPOT):
    if p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
for m in list(sys.modules):
    if m == "gdl" or m.startswith("gdl.") or m.startswith("gdl_"):
        del sys.modules[m]

import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import System

doc = Rhino.RhinoDoc.ActiveDoc
objets, definitions, calque = [], [], [-1]   # créés par ce script : seuls à être supprimés
X0 = -250.0   # mètres


def nettoyer():
    for oid in objets:
        doc.Objects.Delete(oid, True)
    for idx in reversed(definitions):
        d = doc.InstanceDefinitions[idx]
        if d is not None and not d.IsDeleted:
            doc.InstanceDefinitions.Delete(idx, True, True)
    if calque[0] >= 0:
        doc.Layers.Delete(calque[0], True)


try:
    t0 = time.time()
    import gdl_core as core, gdl_lib, gdl_repartition as R, gdl_garde_corps as gc
    gdl_lib.library()
    k = core.unit_factor(doc)
    ecrire("dépôt", DEPOT, "| unité k", k, "| bibliothèque", round(time.time() - t0, 1), "s")

    # définitions créées pendant la pose (composants, garde-corps) : enregistrées à leur création
    def enregistrer(f, *a):
        avant = doc.InstanceDefinitions.Count
        r = f(*a)
        for i in range(avant, doc.InstanceDefinitions.Count):   # ajoutées par cet appel
            if i not in definitions:
                definitions.append(i)
        return r
    orig_ensure = core.ensure_definition

    def ensure(d_, spec, values):
        return enregistrer(orig_ensure, d_, spec, values)
    core.ensure_definition = ensure

    L = rdo.Layer()
    L.Name = "REVUE_GARDE_CORPS_BLOCS"
    L.Color = System.Drawing.Color.FromArgb(150, 150, 150)
    calque[0] = doc.Layers.Add(L)
    attr0 = rdo.ObjectAttributes()
    attr0.LayerIndex = calque[0]

    # bloc quelconque : un barreau torsadé (boîtes tournées), dessiné en vue de face, pied à l'origine
    def bloc_essai(nom, geoms):
        avant = doc.InstanceDefinitions.Count
        idx = doc.InstanceDefinitions.Add(nom, "Essai garde-corps", rg.Point3d.Origin, geoms,
                                          [attr0.Duplicate() for _g in geoms])
        if idx >= avant:
            definitions.append(idx)
        return idx
    torse = []
    for j in range(6):
        b = rg.Box(rg.Plane.WorldXY, rg.Interval(-0.012 * k, 0.012 * k), rg.Interval(-0.012 * k, 0.012 * k),
                   rg.Interval(j * 0.15 * k, (j + 1) * 0.15 * k)).ToBrep()
        b.Rotate(j * 0.4, rg.Vector3d.ZAxis, rg.Point3d.Origin)
        torse.append(b)
    torse.append(rg.Sphere(rg.Point3d(0, 0, 0.95 * k), 0.035 * k).ToBrep())
    bloc_essai("Essai barreau torsadé", torse)
    # panneau quelconque : un cadre et une croix, dessiné de face (X largeur, Z hauteur, Y épaisseur)
    pan = [rg.Box(rg.Plane.WorldXY, rg.Interval(0, 1.0 * k), rg.Interval(-0.01 * k, 0.01 * k),
                  rg.Interval(0, 0.05 * k)).ToBrep(),
           rg.Box(rg.Plane.WorldXY, rg.Interval(0, 1.0 * k), rg.Interval(-0.01 * k, 0.01 * k),
                  rg.Interval(0.75 * k, 0.8 * k)).ToBrep()]
    for xa in (0.0, 0.95):
        pan.append(rg.Box(rg.Plane.WorldXY, rg.Interval(xa * k, (xa + 0.05) * k), rg.Interval(-0.01 * k, 0.01 * k),
                          rg.Interval(0, 0.8 * k)).ToBrep())
    diag = rg.Box(rg.Plane.WorldXY, rg.Interval(-0.6 * k, 0.6 * k), rg.Interval(-0.008 * k, 0.008 * k),
                  rg.Interval(-0.02 * k, 0.02 * k)).ToBrep()
    for ang in (0.67, -0.67):
        dd = diag.DuplicateBrep()
        dd.Rotate(ang, rg.Vector3d.YAxis, rg.Point3d.Origin)
        dd.Translate(rg.Vector3d(0.5 * k, 0, 0.4 * k))
        pan.append(dd)
    bloc_essai("Essai panneau croix", pan)
    # main courante quelconque : un profil en T dessiné couché (longueur selon X)
    mc = [rg.Box(rg.Plane.WorldXY, rg.Interval(0, 1.0 * k), rg.Interval(-0.04 * k, 0.04 * k),
                 rg.Interval(-0.02 * k, 0.0)).ToBrep(),
          rg.Box(rg.Plane.WorldXY, rg.Interval(0, 1.0 * k), rg.Interval(-0.008 * k, 0.008 * k),
                 rg.Interval(-0.07 * k, -0.02 * k)).ToBrep()]
    bloc_essai("Essai main courante T", mc)

    P = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
    traces = [("droite", rg.PolylineCurve([P(0, 0), P(5, 0)])),
              ("pente", rg.PolylineCurve([P(0, 0, 0), P(5, 0, 1.5)])),
              ("libre", rg.Curve.CreateInterpolatedCurve([P(0, 0), P(2, 1.5), P(4, -0.5), P(6, 1)], 3))]
    CAS = [
        ("barreaux_bloc", "Barreaux", {"barreau_src": "bloc:Essai barreau torsadé"}),
        ("panneaux_bloc", "Panneaux", {"panneau_src": "bloc:Essai panneau croix"}),
        ("panneaux_bloc_proportions", "Panneaux", {"panneau_src": "bloc:Essai panneau croix",
                                                   "ajustement": "proportions"}),
        ("main_courante_bloc", "Barreaux", {"main_courante_src": "bloc:Essai main courante T"}),
        ("tout_bloc", "Barreaux", {"barreau_src": "bloc:Essai barreau torsadé",
                                   "poteau_src": "bloc:Essai barreau torsadé",
                                   "main_courante_src": "bloc:Essai main courante T",
                                   "bloc_hauteur": "tel_quel"}),
        ("par_defaut", "Barreaux", {}),
    ]
    poses = []
    for ci, (nom_cas, preset, reglages) in enumerate(CAS):
        for ti, (nom_t, crv) in enumerate(traces):
            o = rg.Point3d((X0 + ti * 9.0) * k, ci * 6.0 * k, 0)
            c2 = crv.DuplicateCurve()
            c2.Translate(rg.Vector3d(o))
            objets.append(doc.Objects.AddCurve(c2, attr0))
            spec = gc.spec(preset)
            values = core.defaults_of(spec["tabs"], spec["general"])
            values.update(reglages)
            pts = gc.polyligne(crv, doc)
            values["courbe"] = [[round(x, 6), round(y, 6), round(z, 6)] for (x, y, z) in pts]
            t = time.time()
            geo = enregistrer(gc.build, values)
            blocs = {}
            sous = 0
            bbt = rg.BoundingBox.Empty
            for g, _c, _k in geo:
                d = doc.InstanceDefinitions.FindId(g.ParentIdefId)
                blocs[d.Name] = blocs.get(d.Name, 0) + 1
                X = rg.Transform.Multiply(rg.Transform.Scale(rg.Point3d.Origin, k), g.Xform)
                bb = rg.BoundingBox.Empty
                for ob in d.GetObjects():
                    bb.Union(ob.Geometry.GetBoundingBox(X))
                bbt.Union(bb)
            idx, name = core.ensure_definition(doc, spec, values)
            a = attr0.Duplicate()
            core._tag(a, spec, values)
            oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o.X, o.Y, o.Z), a)
            objets.append(oid)
            essais = sorted((n, c) for n, c in blocs.items() if n.startswith("Essai"))
            ecrire("%s / %s : %.1f s, %d pièces, blocs d'essai %s, boîte z %.3f .. %.3f m"
                   % (nom_cas, nom_t, time.time() - t, len(geo), essais,
                      bbt.Min.Z / k if bbt.IsValid else 0, bbt.Max.Z / k if bbt.IsValid else 0))
            poses.append((nom_cas, nom_t, o, crv))
    doc.Views.Redraw()

    # captures : vue Perspective, remise comme avant à la fin
    view = doc.Views.Find("Perspective", False) or doc.Views.ActiveView
    vp = view.ActiveViewport
    cam0, cib0, lens0, mode0 = vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength, vp.DisplayMode
    try:
        try:
            m = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
            if m:
                vp.DisplayMode = m
        except Exception:
            pass
        for nom_cas, nom_t, o, crv in poses:
            bbc = crv.GetBoundingBox(True)
            cx, cy = o.X + bbc.Center.X, o.Y + bbc.Center.Y
            vp.SetCameraLocations(rg.Point3d(cx, cy, 0.8 * k), rg.Point3d(cx - 3.0 * k, cy - 6.5 * k, 2.6 * k))
            vp.Camera35mmLensLength = 35
            view.Redraw()
            vc = Rhino.Display.ViewCapture()
            vc.Width, vc.Height = 1200, 800
            vc.DrawAxes = vc.DrawGrid = False
            bmp = vc.CaptureToBitmap(view)
            if bmp is not None:
                f = os.path.join(SORTIE, "%s_%s.png" % (nom_cas, nom_t))
                bmp.Save(f)
                ecrire("capture", f)
    finally:
        vp.SetCameraLocations(cib0, cam0)
        vp.Camera35mmLensLength = lens0
        vp.DisplayMode = mode0
        view.Redraw()
    ecrire("fin", round(time.time() - t0, 1), "s")
except Exception:
    ecrire(traceback.format_exc())
finally:
    try:
        core.ensure_definition = orig_ensure
    except Exception:
        pass
    try:
        if not os.environ.get("GC_GARDER"):
            nettoyer()
            ecrire("nettoyage : %d objets, %d définitions, calque %d" % (len(objets), len(definitions), calque[0]))
    except Exception:
        ecrire("nettoyage :", traceback.format_exc())
    doc.Views.Redraw()
    _log.close()
