#! python 3
# -*- coding: utf-8 -*-
"""Végétation, dispositions et parterre suivent leur contour : temps et images dans Rhino, sans fenêtre ni question.

Lancer : _-RunPythonScript "<branche>/tools/rhino_essai_suivi.py"
Ouvre SON document, y pose tout, et le laisse ouvert (rien n'est touché dans les autres). Pour chaque outil : pose sur un contour, image,
un point tiré, gdl_lien.mettre_a_jour chronométré, image. Images et journal : travail/revue/suivi/. Ce script appelle mettre_a_jour lui-même : il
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

    def poly(L, dy, ferme=True):
        q = [rg.Point3d(p[0] * k, (p[1] + dy) * k, (p[2] if len(p) > 2 else 0) * k) for p in L]
        return rg.PolylineCurve(q + q[:1] if ferme else q)

    def image(nom, ids, plan):
        try:
            b = rg.BoundingBox.Empty
            for i in ids:
                b.Union(doc.Objects.FindId(i).Geometry.GetBoundingBox(True))
            if nom.endswith("avant"):          # même cadrage avant et après, avec de la marge pour le point tiré
                b.Inflate(b.Diagonal.X * 0.22, b.Diagonal.Y * 0.22, 0)
                image.cadre = b
            b, vp = image.cadre, vue.ActiveViewport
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
            bmp = vue.CaptureToBitmap(System.Drawing.Size(1100, 760))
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
    dy = -sc.sticky.get("curiosity_essai_suivi_dy", 0.0)            # à côté des passages d'avant
    sc.sticky["curiosity_essai_suivi_dy"] = 800.0 - dy
    for outil, L, L2, plan in cas:
        ferme = len(L) > 2
        try:
            t0 = time.time()
            c = doc.Objects.AddCurve(poly(L, dy, ferme))
            o = System.Guid(str(curiosity.poser(outil, str(c))[0]))
            t1 = time.time()
            nb = lambda: doc.Objects.FindId(o).InstanceDefinition.ObjectCount
            n0 = nb()
            nom = outil.replace(":", "_")
            if plan:
                image(nom + "_1_avant", [c, o], True)
            doc.Objects.Replace(c, poly(L2, dy, ferme))
            t2 = time.time()
            r = gdl_lien.mettre_a_jour(doc, [str(c)], False)
            t3 = time.time()
            n1 = nb()
            if plan:
                image(nom + "_2_apres", [c, o], True)
            doc.Objects.Transform(c, rg.Transform.Translation(3 * k, 0, 0), True)
            t4 = time.time()
            r2 = gdl_lien.mettre_a_jour(doc, [str(c)], False)
            t5 = time.time()
            dire(u"%-28s %5d -> %5d pièces dans le bloc ; pose %.2f s ; point tiré %.2f s ; déplacé %.2f s%s" % (
                outil, n0, n1, t1 - t0, t3 - t2, t5 - t4, u"" if r["regeneres"] == r2["regeneres"] == 1 else u" ; ÉCHEC %s %s" % (r, r2)))
        except Exception:
            dire(u"%s : ÉCHEC %s" % (outil, traceback.format_exc()[-700:]))
        dy += 45.0
    try:
        S, S2 = [(0, 0), (12, 0), (12, 15), (0, 15)], [(0, 0), (12, 0), (16, 19), (0, 15)]
        c, s = doc.Objects.AddCurve(poly(S, dy)), doc.Objects.AddCurve(poly([(3, 1), (9, 1)], dy, False))
        o = System.Guid(str(curiosity.poser("parterre", (str(c), str(s)))[0]))
        n0 = doc.Objects.FindId(o).InstanceDefinition.ObjectCount
        image("parterre_1_avant", [c, o], True)
        doc.Objects.Replace(c, poly(S2, dy))
        t0 = time.time()
        r = gdl_lien.mettre_a_jour(doc, [str(c)], False)
        dire(u"parterre %d -> %d ; point tiré %.2f s (%s refait)" % (n0, doc.Objects.FindId(o).InstanceDefinition.ObjectCount, time.time() - t0, r["regeneres"]))
        image("parterre_2_apres", [c, o], True)
    except Exception:
        dire(u"parterre : ÉCHEC %s" % traceback.format_exc()[-700:])


avant = sc.doc
try:
    mien = Rhino.RhinoDoc.FromRuntimeSerialNumber(System.UInt32(sc.sticky.get("curiosity_essai_suivi") or 0))       # le mien, d'un passage d'avant
    if mien is None:
        mien = Rhino.RhinoDoc.Create(None)
    if mien is None or (avant is not None and mien.RuntimeSerialNumber == avant.RuntimeSerialNumber):
        dire(u"ARRÊT : pas de document à moi, rien n'a été fait.")
    else:
        sc.doc = mien
        sc.sticky["curiosity_essai_suivi"] = mien.RuntimeSerialNumber
        essai(mien)
except Exception:
    dire(traceback.format_exc())
finally:
    sc.doc = avant
    with io.open(os.path.join(SORTIE, "journal.txt"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(journal) + u"\nFIN\n")
