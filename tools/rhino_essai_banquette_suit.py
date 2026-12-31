#! python 3
# -*- coding: utf-8 -*-
"""Banquette qui suit sa courbe, dans Rhino : temps de chaque modèle et images avant / après un point tiré.

Lancer : _-RunPythonScript "<branche>/tools/rhino_essai_banquette_suit.py"
Ouvre son propre document, laissé ouvert ; ne touche à aucun autre. Sorties : travail/revue/banquette/suit/.
L'essai appelle gdl_lien.mettre_a_jour lui-même : il ne dit rien de l'écoute du plugin."""
from __future__ import division, print_function
import io, json, os, sys, time, traceback
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for p in (os.path.join(RACINE, "rhino"), RACINE):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
for n, m in list(sys.modules.items()):
    f = getattr(m, "__file__", None) or ""
    if "curiosity" in f.lower() and f.endswith(".py") and n != "__main__":
        del sys.modules[n]
import Rhino
import Rhino.Geometry as rg
import System
import scriptcontext as sc

SORTIE = os.path.join(RACINE, "travail", "revue", "banquette", "suit")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
R = {"rhino": str(Rhino.RhinoApp.Version), "python": sys.version.split()[0], "temps": [], "fautes": []}
ancien = sc.doc
MARQUE = "essai_banquette_suit"
# le document d'un passage précédent est repris : un seul reste ouvert
doc = next((d for d in Rhino.RhinoDoc.OpenDocuments() if d.Strings.GetValue(MARQUE)), None)
if doc is not None:
    Rhino.RhinoDoc.ActiveDoc = doc
    doc.Objects.Clear()          # ce document n'est qu'à l'essai
else:
    doc = Rhino.RhinoDoc.Create(None)


def courbe(P, x0, y0, k):
    return rg.PolylineCurve([rg.Point3d((x + x0) * k, (y + y0) * k, 0) for x, y in P])


def image(nom, x0, y0, k):
    v = doc.Views.ActiveView
    v.ActiveViewport.SetProjection(Rhino.Display.DefinedViewportProjection.Perspective, None, False)
    cible = rg.Point3d((x0 + 2.6) * k, (y0 - 1.2) * k, 0.3 * k)
    v.ActiveViewport.SetCameraLocations(cible, cible + rg.Vector3d(-3.0 * k, 6.5 * k, 5.5 * k))
    v.ActiveViewport.ConstructionGridVisible = v.ActiveViewport.ConstructionAxesVisible = False
    mode = Rhino.Display.DisplayModeDescription.GetDisplayMode(Rhino.Display.DisplayModeDescription.RenderedId)
    v.ActiveViewport.DisplayMode = mode          # après SetProjection, qui remet l'affichage par défaut
    for _i in range(2):
        v.Redraw()
        Rhino.RhinoApp.Wait()
        b = v.CaptureToBitmap(System.Drawing.Size(1200, 760), mode)
    b.Save(os.path.join(SORTIE, nom + ".png"), System.Drawing.Imaging.ImageFormat.Png)


try:
    if doc is None:
        raise RuntimeError("document neuf refusé")
    sc.doc = doc
    doc.Strings.SetString(MARQUE, "1")
    doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
    import gdl_core as core, gdl_lien, gdl_banquette as Q
    k = core.unit_factor(doc)
    U = [(0, 0), (0, -2.5), (4, -2.5), (4, 0)]
    V = [(0, 0), (0, -2.5), (5.6, -2.5), (4.6, 0)]
    for n, m in enumerate(Q.MODELES):
        y0 = -8.0 * n
        c = doc.Objects.AddCurve(courbe(U, 0, y0, k))
        t = time.time()
        oid = Q.poser(doc, c, Q.spec(m), None, False)
        pose = time.time() - t
        if oid is None:
            R["fautes"].append(m + " : pose refusée")
            continue
        if n == 1:
            image("1_avant", 0, y0, k)
        durees = []
        for P in (V, U, V):
            doc.Objects.Replace(c, courbe(P, 0, y0, k))
            t = time.time()
            r = gdl_lien.mettre_a_jour(doc, [c], bavard=False)
            durees.append(round(time.time() - t, 3))
            if r["regeneres"] != 1:
                R["fautes"].append("%s : %s" % (m, r["refus"]))
        o = doc.Objects.FindId(oid)
        if o is None:
            R["fautes"].append(m + " : identifiant perdu")
        if n == 1:
            image("2_apres_point_tire", 0, y0, k)
        R["temps"].append([m, round(pose, 3), durees, Q.resume(json.loads(o.Attributes.GetUserString(core.USER_PARAMS)))])
        # courbe NURBS vraie, que le banc hors de Rhino ne sait pas mesurer
        f = lambda h: rg.Curve.CreateInterpolatedCurve([rg.Point3d((12 + x) * k, (y0 + y) * k, 0) for x, y in ((0, 0), (2, h), (4.5, 0.2), (7, h))], 3)
        c = doc.Objects.AddCurve(f(0.4))
        oid = Q.poser(doc, c, Q.spec(m), None, False)
        if n == 1:
            image("3_courbe_libre_avant", 13, y0 + 1, k)
        doc.Objects.Replace(c, f(0.7))
        t = time.time()
        r = gdl_lien.mettre_a_jour(doc, [c], bavard=False)
        R["temps"].append([m + ", courbe libre", None, [round(time.time() - t, 3)], ""])
        if oid is None or r["regeneres"] != 1:
            R["fautes"].append("%s, courbe libre : %s" % (m, r["refus"]))
        if n == 1:
            image("4_courbe_libre_apres", 13, y0 + 1, k)
except Exception:
    R["fautes"].append(traceback.format_exc())
finally:
    sc.doc = ancien
R["fini"] = 1
with io.open(os.path.join(SORTIE, "resultat.json"), "w", encoding="utf-8") as f:
    f.write(json.dumps(R, ensure_ascii=False, indent=1))
print("Banquette qui suit : %d faute(s)" % len(R["fautes"]))
