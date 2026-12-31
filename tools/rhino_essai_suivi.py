#! python 3
# -*- coding: utf-8 -*-
"""Végétation, dispositions et parterre suivent leur contour : temps et images dans Rhino, sans fenêtre ni question.

Lancer : _-RunPythonScript "<branche>/tools/rhino_essai_suivi.py"
Ouvre SON document, y pose tout, titré, et le laisse ouvert (rien n'est touché dans les autres). Pour chaque outil, une ligne : à gauche l'objet
posé, à droite le même, dont un point du contour a été tiré puis gdl_lien.mettre_a_jour chronométré ; une image des deux. Images et journal : travail/revue/suivi/. Ce script appelle mettre_a_jour lui-même : il
ne vérifie ni l'écoute du plugin, ni Ctrl+Z (pour l'annulation : tools/test_suivi.py)."""
from __future__ import division, print_function, absolute_import
import io, os, sys, time, traceback
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (os.path.join(RACINE, "rhino"), RACINE):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
NOMS = set(f[:-3] for f in os.listdir(os.path.join(RACINE, "rhino")) if f.endswith(".py")) | set(["gdl"])
for n in list(sys.modules):
    if n.split(".")[0] in NOMS:
        del sys.modules[n]
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import System
SORTIE = os.path.join(RACINE, "travail", "revue", "suivi")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
journal = []


def dire(t):
    print(t)
    journal.append(t)


def essai(doc):
    import curiosity
    import gdl_core as core
    import gdl_lien
    doc.ModelUnitSystem, doc.ModelAbsoluteTolerance = Rhino.UnitSystem.Meters, 0.001
    k = core.unit_factor(doc)
    dire(u"Rhino %s, Python %s, unité %s" % (Rhino.RhinoApp.Version, sys.version.split()[0], doc.ModelUnitSystem))
    vue = next((v for v in doc.Views if v.ActiveViewport.IsPerspectiveProjection), None) or doc.Views.ActiveView

    def poly(L, dy=0.0, ferme=True):
        q = [rg.Point3d(p[0] * k, (p[1] + dy) * k, (p[2] if len(p) > 2 else 0) * k) for p in L]
        return rg.PolylineCurve(q + q[:1] if ferme else q)

    def image(nom, ids, plan):
        try:
            b = rg.BoundingBox.Empty
            for i in ids:
                b.Union(doc.Objects.FindId(i).Geometry.GetBoundingBox(True))
            vp = vue.ActiveViewport
            d = rg.Vector3d(0, 0, 1) if plan else rg.Vector3d(-0.35, -1, 0.9)
            if plan:
                vp.ChangeToParallelProjection(True)
                vp.SetCameraDirection(rg.Vector3d(0, 0, -1), False)
                vp.CameraUp = rg.Vector3d(0, 1, 0)
            else:
                vp.ChangeToPerspectiveProjection(True, 50.0)
                vp.SetCameraLocations(b.Center, b.Center + d * b.Diagonal.Length)
                vp.CameraUp = rg.Vector3d(0, 0, 1)
            vp.ZoomBoundingBox(b)
            mode = next((m for m in Rhino.Display.DisplayModeDescription.GetDisplayModes() if m.EnglishName == "Shaded"), None)
            if mode is not None:
                vp.DisplayMode = mode
            vue.Redraw()
            bmp = vue.CaptureToBitmap(System.Drawing.Size(1800, 700))
            bmp.Save(os.path.join(SORTIE, nom + ".png"))
        except Exception as ex:
            dire(u"   image %s impossible : %s" % (nom, ex))

    R, T = [(0, 0), (10, 0), (10, 6), (0, 6)], [(0, 0), (10, 0), (14, 8), (0, 6)]
    G, H = [(0, 0), (40, 0), (40, 25), (0, 25)], [(0, 0), (40, 0), (50, 32), (0, 25)]
    P, Q = [(0, 0), (12, 0), (12, 9), (0, 9)], [(0, 0), (12, 0), (16, 12), (0, 9)]
    mur = lambda a: [(0, 0, 0), (a, 0, 0), (a, 0, 2.7), (0, 0, 2.7)]
    haut = lambda L: [(x, y, 3.0) for x, y in L]
    cas = [("vegetation:lavande", R, T, 1), ("vegetation:olivier", G, H, 1), ("vegetation:pelouse", R, T, 0), ("vegetation:buis", G, H, 0), ("emprise:vegetation", P, Q, 1),
           ("emprise:tables", P, Q, 1), ("emprise:salons", P, Q, 0), ("emprise:vitrines", P, Q, 0), ("emprise:contour", P, Q, 0), ("emprise:luminaires", haut(P), haut(Q), 0),
           ("emprise:luminaires_grappe", haut(R), haut(T), 0), ("emprise:luminaires_ligne", haut(P)[:2], haut(Q)[1:3], 0), ("emprise:cadres", mur(5), mur(7), 0), ("emprise:appliques", mur(5), mur(8), 0)]

    def texte(t, x, y, h):
        e = rg.TextEntity.Create(t, rg.Plane(rg.Point3d(x * k, y * k, 0), rg.Vector3d.ZAxis), doc.DimStyles.Current, False, 0, 0)
        e.TextHeight = h * k
        doc.Objects.AddText(e)

    texte(u"Curiosity : végétation, dispositions et parterre suivent leur contour (31/12/2026)", 0, 24, 2.4)
    texte(u"À gauche, l'objet posé. À droite, le même après avoir tiré un point du contour. À regarder : les plantes de gauche se retrouvent-elles à droite, au même endroit ?", 0, 18, 1.2)
    lignes = [(o, [poly(A, 0, len(A) > 2)], [poly(B, 0, len(B) > 2)]) for o, A, B, _p in cas]
    scene = poly([(3, 1), (9, 1)], 0, False)
    lignes.append(("parterre", [poly([(0, 0), (12, 0), (12, 15), (0, 15)], 0), scene], [poly([(0, 0), (12, 0), (16, 19), (0, 15)], 0), scene]))
    y = 0.0
    for outil, A, B in lignes:
        haut = max(g.GetBoundingBox(True).Max.Y for g in A + B) / k
        y -= haut + 6.0
        AVANT, APRES = 0.0, max(24.0, max(g.GetBoundingBox(True).Max.X for g in A) / k + 10.0)
        try:
            nom, temps, tous = outil.replace(":", "_"), [], []
            for x in (AVANT, APRES):
                ici = rg.Transform.Translation(x * k, y * k, 0)
                ids = []
                for g in A:
                    g = g.DuplicateCurve()
                    g.Transform(ici)
                    ids.append(doc.Objects.AddCurve(g))
                t0 = time.time()
                o = System.Guid(str(curiosity.poser(outil, tuple(str(i) for i in ids) if len(ids) > 1 else str(ids[0]))[0]))
                temps.append(time.time() - t0)
                tous += ids + [o]
            nb = lambda: doc.Objects.FindId(o).InstanceDefinition.ObjectCount
            n0 = nb()
            g = B[0].DuplicateCurve()
            g.Transform(ici)
            doc.Objects.Replace(ids[0], g)
            t0 = time.time()
            res = gdl_lien.mettre_a_jour(doc, [str(ids[0])], False)
            temps.append(time.time() - t0)
            dire(u"%-28s %5d -> %5d pièces dans le bloc ; pose %.2f s ; point tiré %.2f s%s" % (
                outil, n0, nb(), temps[0], temps[2], u"" if res["regeneres"] == 1 else u" ; ÉCHEC %s" % res))
            texte(u"%s : posé, %d pièces" % (outil, n0), AVANT, y - 1.0, 0.6)
            texte(u"%s : point tiré, %d pièces, refait en %.2f s" % (outil, nb(), temps[2]), APRES, y - 1.0, 0.6)
            image(nom, tous, "cadres" not in outil and "appliques" not in outil)
        except Exception:
            dire(u"%s : ÉCHEC %s" % (outil, traceback.format_exc()[-700:]))
        y -= 4.0
    vue.ActiveViewport.ChangeToParallelProjection(True)
    vue.ActiveViewport.SetCameraDirection(rg.Vector3d(0, 0, -1), False)
    vue.ActiveViewport.CameraUp = rg.Vector3d(0, 1, 0)
    vue.ActiveViewport.ZoomExtents()


avant = sc.doc
try:
    mien = Rhino.RhinoDoc.Create(None)
    if mien is None or (avant is not None and mien.RuntimeSerialNumber == avant.RuntimeSerialNumber):
        dire(u"ARRÊT : pas de document à moi, rien n'a été fait.")
    else:
        sc.doc = mien
        essai(mien)
        dire(u"document %d, sans nom, laissé ouvert" % mien.RuntimeSerialNumber)
except Exception:
    dire(traceback.format_exc())
finally:
    sc.doc = avant
    with io.open(os.path.join(SORTIE, "journal.txt"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(journal) + u"\nFIN\n")
