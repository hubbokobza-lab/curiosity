# -*- coding: utf-8 -*-
"""Pose les essais de rhino_revue_tables.py (plateau, assises, moulure) dans un document NEUF laissé ouvert, une
étiquette devant chacun, pour les regarder et les manipuler. À lancer par _-RunPythonScript. Les autres documents ne
sont pas touchés. Le document est enregistré dans travail/revue/pieds-corniches pour avoir un titre. Journal :
montrer_tables.txt. Aucune question, aucune fenêtre d'options."""
from __future__ import division, print_function, absolute_import
import os, sys, traceback
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc

_chemins, _doc = list(sys.path), sc.doc
_ICI = os.path.dirname(os.path.abspath(__file__))
if _ICI not in sys.path:
    sys.path.insert(0, _ICI)
sys.modules.pop("rhino_revue_tables", None)
sys.modules.pop("revue_commun", None)       # relu sur le disque : Rhino garde les modules d'un script à l'autre
import revue_commun
import rhino_revue_tables as revue
from revue_commun import SORTIE, dire, module_du_code, vivants
_modules = dict((n, m) for n, m in sys.modules.items() if module_du_code(n))
revue.X0, revue.Y0 = 0.0, 0.0
FICHIER = os.path.join(SORTIE, "Curiosity - essais tables, assises, moulure.3dm")


def cadrer(doc, boite):
    """Vue perspective en rendu, tout visible ; les autres vues cadrées aussi. Capture montrer_tables.png."""
    import System
    mode = Rhino.Display.DisplayModeDescription.FindByName("Rendered")
    for vue in doc.Views:
        vp = vue.ActiveViewport
        if vp.IsPerspectiveProjection:
            if mode is not None:
                vp.DisplayMode = mode
            v = rg.Vector3d(-0.15, -1.0, 1.1)
            v.Unitize()
            vp.SetCameraLocations(boite.Center, boite.Center + v * boite.Diagonal.Length * 1.5)
            doc.Views.ActiveView = vue
            taille = System.Drawing.Size(1800, 1200)
            bmp = vue.CaptureToBitmap(taille, mode) if mode is not None else vue.CaptureToBitmap(taille)
            bmp.Save(os.path.join(SORTIE, "montrer_tables.png"))
        else:
            vp.ZoomBoundingBox(boite)


def montrer():
    doc = Rhino.RhinoDoc.Create(None)
    doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
    sc.doc = doc
    revue.principal("montrer")
    k = 100.0
    for texte, bb in revue.LIBELLES:
        plan = rg.Plane(rg.Point3d(bb.Min.X, bb.Min.Y - 0.30 * k, 0), rg.Vector3d.ZAxis)
        doc.Objects.AddText(texte, plan, 0.10 * k, "Arial", False, False)
    boite = rg.BoundingBox.Empty
    for _x, bb in revue.LIBELLES:
        boite.Union(bb)
    cadrer(doc, boite)
    doc.Views.Redraw()
    dire(u"%d étiquettes, %d objets vivants ; enregistré : %s ; titre : %s" % (len(revue.LIBELLES), vivants(doc), doc.SaveAs(FICHIER), doc.Name))


revue_commun.ouvrir("montrer_tables.txt", revue.CALQUE)
try:
    montrer()
except Exception:
    dire(u"ERREUR générale\n%s" % traceback.format_exc())
finally:                        # modules, chemins et document de travail d'origine
    for n in [n for n in sys.modules if module_du_code(n)]:
        del sys.modules[n]
    sys.modules.update(_modules)
    sys.path[:] = _chemins
    sc.doc = _doc
dire(u"FIN")
