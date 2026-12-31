# -*- coding: utf-8 -*-
"""Dans Rhino, document vide et à soi : pose les rideaux d'essai par le vrai outil (la fenêtre d'options est validée telle quelle), mesure
faces et temps, essaie le lien avec la surface, enregistre des captures. À lancer par _-RunPythonScript.

sc.sticky["curiosity_rideau"] = {"doc": numéro du document, "sortie": dossier}. Sans document désigné, ou s'il n'est pas vide : rien n'est fait."""
from __future__ import division, print_function
import io
import json
import os
import sys
import time
import traceback
import scriptcontext as sc
import Rhino
import Rhino.Geometry as rg
import System

ICI = os.path.dirname(os.path.abspath(__file__))
RH = os.path.normpath(os.path.join(ICI, "..", "rhino"))
ordre = sc.sticky.get("curiosity_rideau") or {}
journal = []


def note(t):
    journal.append(t)


def essai(doc, sortie):
    neufs = set(sys.modules)
    for n in list(sys.modules):              # le Curiosity déjà chargé vient d'un autre dossier
        f = getattr(sys.modules[n], "__file__", None) or ""
        if os.path.exists(os.path.join(RH, n.split(".")[0] + ".py")) or n.split(".")[0] == "gdl":
            del sys.modules[n]
    chemin = list(sys.path)
    sys.path[:0] = [RH, os.path.join(RH, "..")]
    ancien, sc.doc = sc.doc, doc
    try:
        import gdl_core as core
        import gdl_lien
        import gdl_rideau_tissu as GR
        core.ask_options = lambda s, v, d, *a: s["constrain"](v)
        GR.rs.MessageBox = lambda *a: note(u"MESSAGE %s" % a[0])
        k = core.unit_factor(doc)
        pt = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)

        def calque(nom, rgb):
            c = Rhino.DocObjects.Layer()
            c.Name, c.Color = nom, System.Drawing.Color.FromArgb(*rgb)
            return doc.Layers.Add(c)
        surfaces, decor = calque(u"Rideau : surfaces d'entrée", (31, 97, 196)), calque(u"Rideau : murs et sol", (225, 222, 216))
        doc.Layers[surfaces].IsVisible = False
        a = Rhino.DocObjects.ObjectAttributes()
        a.LayerIndex = decor
        sol = doc.Objects.AddBrep(rg.Brep.CreatePlanarBreps(rg.PolylineCurve([pt(*p) for p in ((-1, -4), (31, -4), (31, 1.6), (-1, 1.6), (-1, -4))]), 0.001 * k)[0], a)
        a_f = Rhino.DocObjects.ObjectAttributes()
        a_f.LayerIndex = calque(u"Rideau : meuble derrière le voilage", (70, 60, 52))
        m = Rhino.DocObjects.Material()
        m.Name, m.DiffuseColor = u"Rideau : meuble d'essai", System.Drawing.Color.FromArgb(52, 42, 36)
        a_f.MaterialIndex, a_f.MaterialSource = doc.Materials.Add(m), Rhino.DocObjects.ObjectMaterialSource.MaterialFromObject
        a_s = Rhino.DocObjects.ObjectAttributes()
        a_s.LayerIndex = surfaces

        def plan(*P):
            return rg.Brep.CreatePlanarBreps(rg.PolylineCurve([pt(*p) for p in P + P[:1]]), 0.001 * k)[0]
        rond = rg.ArcCurve(rg.Circle(rg.Plane(pt(19.4, 0, 1.3), rg.Vector3d.YAxis), 0.3 * k))
        cadre = rg.PolylineCurve([pt(*p) for p in ((18.5, 0, 0.02), (20.3, 0, 0.02), (20.3, 0, 2.5), (18.5, 0, 2.5), (18.5, 0, 0.02))])
        arc = rg.Surface.CreateExtrusion(rg.ArcCurve(rg.Arc(pt(6.4, 0, 0.02), pt(7.7, -0.0 + 0.6, 0.02), pt(9.0, 0, 0.02))), rg.Vector3d(0, 0, 2.5 * k)).ToBrep()
        cas = [("plan_droit", plan((0, 0, 0.02), (1.8, 0, 0.02), (1.8, 0, 2.5), (0, 0, 2.5)), {}, 0.9),
               ("biais", plan((3.0, 0, 0.05), (5.0, 0, 0.95), (5.0, 0, 2.5), (3.0, 0, 2.5)), {"vantaux": 1, "tissu": "coton"}, 4.0),
               ("courbe", arc, {"tissu": "velours", "tete": "tuyau", "profondeur": 0.13, "irregularite": 0.34}, 7.7),
               ("entrouverts", plan((10.2, 0, 0.02), (12.6, 0, 0.02), (12.6, 0, 2.6), (10.2, 0, 2.6)), {"ouverture": 0.55, "teinte": "terre"}, 11.4),
               ("voilage", plan((13.8, 0, 0.01), (15.8, 0, 0.01), (15.8, 0, 2.5), (13.8, 0, 2.5)), {"tissu": "voilage", "tete": "vague", "tringle": "rail", "profondeur": 0.075}, 14.8),
               ("trou", max(rg.Brep.CreatePlanarBreps([cadre, rond], 0.001 * k), key=lambda b: b.Loops.Count), {"vantaux": 1, "tete": "oeillets", "teinte": "nuit"}, 19.4),
               ("traine", plan((21.4, 0, -0.15), (23.2, 0, -0.15), (23.2, 0, 2.5), (21.4, 0, 2.5)), {"tissu": "velours", "profondeur": 0.13, "irregularite": 0.34, "teinte": "ocre"}, 22.3),
               ("traine_longue", plan((24.4, 0, -0.40), (26.2, 0, -0.40), (26.2, 0, 2.5), (24.4, 0, 2.5)), {"doublure": 1}, 25.3),
               ("traine_ouverte", plan((27.4, 0, -0.20), (29.2, 0, -0.20), (29.2, 0, 2.5), (27.4, 0, 2.5)), {"ouverture": 0.6, "teinte": "terre", "finesse": "fin"}, 28.3)]
        poses, vue = {}, doc.Views.ActiveView
        for nom, b, reg, x in cas:
            sid = doc.Objects.AddBrep(b, a_s)
            f = b.Faces[0]
            n = f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid)
            avant = n.Y * (-1 if f.OrientationIsReversed else 1) < 0
            GR._memoire[:] = []
            cpu = System.Diagnostics.Process.GetCurrentProcess().TotalProcessorTime.TotalSeconds
            t = time.time()
            oid = GR.creer(GR.spec(), (sid, None, str(sol)), dict(reg, retourner=0 if avant else 1))
            t1 = time.time()
            cpu = System.Diagnostics.Process.GetCurrentProcess().TotalProcessorTime.TotalSeconds - cpu
            if not oid:
                note(u"%s : RIEN DE POSÉ" % nom)
                continue
            o = doc.Objects.FindId(oid)
            gs = [g.Geometry for g in o.InstanceDefinition.GetObjects()]
            faces, tri = sum(g.Faces.Count for g in gs), sum(g.Faces.TriangleCount for g in gs)
            poids = sum(g.MemoryEstimate() for g in gs) / 1e6
            valide = all(g.IsValid for g in gs)
            v = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
            ts = []
            for i in range(3):
                GR._memoire[:] = []
                t2 = time.time()
                GR.spec()["apercu"](dict(v, graine=v["graine"] + i))
                ts.append(time.time() - t2)
            bb, bs = o.Geometry.GetBoundingBox(True), b.GetBoundingBox(True)
            note(u"%s : pose %.2f s (processeur %.2f s), aperçu %.2f s ; %d faces, %d triangles, %.2f Mo, %s ; %s ; bas du tissu à %.1f cm, surface à %.1f cm" % (
                nom, t1 - t, cpu, min(ts), faces, tri, poids, u"valide" if valide else u"NON VALIDE", o.Attributes.GetUserString("Rideau"), bb.Min.Z / k * 100, bs.Min.Z / k * 100))
            poses[nom] = (sid, oid, x)
        doc.Objects.UnselectAll()
        # lien : la surface du plan droit s'élargit
        sid, oid, x = poses["plan_droit"]
        doc.Objects.Replace(sid, plan((0, 0, 0.02), (2.2, 0, 0.02), (2.2, 0, 2.5), (0, 0, 2.5)))
        r = gdl_lien.mettre_a_jour(doc, [sid], False)
        o = [q for q, _l in gdl_lien.objets_lies(doc, [sid])][0]
        bb = o.Geometry.GetBoundingBox(True)
        note(u"surface élargie de 1,80 à 2,20 m : %s ; rideau et tringle : %.2f m" % (r, (bb.Max.X - bb.Min.X) / k))
        for nom, (_s, _o, x) in poses.items():       # un mur derrière chacun
            y = 0.9 if nom in ("courbe", "voilage") else 0.16
            if nom == "voilage":                     # quelque chose de sombre derrière, pour juger la transparence
                doc.Objects.AddBrep(rg.Box(rg.BoundingBox(pt(x - 0.35, 0.4, 0), pt(x + 0.35, 0.8, 1.5))).ToBrep(), a_f)
            doc.Objects.AddBrep(rg.Box(rg.BoundingBox(pt(x - 1.45, y, 0), pt(x + 1.45, y + 0.1, 2.9))).ToBrep(), a)
        modes = [m for m in Rhino.Display.DisplayModeDescription.GetDisplayModes() if m.EnglishName in ("Rendered", "Arctic", "Shaded")]
        note(u"modes : %s" % ", ".join(m.EnglishName for m in modes))
        vp = vue.ActiveViewport
        vp.ChangeToPerspectiveProjection(True, 40.0)
        for mode in modes:
            vp.DisplayMode = mode
            for nom, (_s, _o, x) in poses.items():
                if mode.EnglishName != "Rendered" and nom not in ("plan_droit", "biais"):
                    continue
                for plan_, cible, oeil in (("", pt(x, 0, 1.3), pt(x - 1.8, -5.6, 1.7)), ("_tete", pt(x - 0.2, 0, 2.25), pt(x - 0.7, -1.4, 2.35)) if "traine" not in nom else ("_sol", pt(x - 0.3, 0, 0.18), pt(x - 0.8, -1.3, 0.95))):
                    if plan_ and mode.EnglishName != "Rendered":
                        continue
                    vp.SetCameraLocations(cible, oeil)
                    vue.Redraw()
                    im = vue.CaptureToBitmap(System.Drawing.Size(900, 900), mode)      # le mode donné ici : celui de la vue n'est pas toujours pris
                    im.Save(os.path.join(sortie, "%s%s_%s.png" % (nom, plan_, mode.EnglishName)))
        vp.DisplayMode = next(m for m in modes if m.EnglishName == "Rendered")
        vp.SetCameraLocations(pt(14.5, 0, 1.0), pt(8.0, -22.0, 6.0))
        doc.Views.Redraw()
    finally:
        sc.doc = ancien
        sys.path[:] = chemin
        for n in set(sys.modules) - neufs:
            del sys.modules[n]
        for n in list(sys.modules):          # rien de ce dossier ne reste chargé pour les commandes de l'utilisateur
            if (getattr(sys.modules[n], "__file__", None) or "").startswith(RH):
                del sys.modules[n]


if ordre:
    d = Rhino.RhinoDoc.FromRuntimeSerialNumber(ordre["doc"])
    try:
        if d is None or len(list(d.Objects)) > 0 or d.Path:
            note(u"Document absent, déjà enregistré ou non vide : rien n'est fait.")
        else:
            essai(d, ordre["sortie"])
            note(u"FINI")
    except Exception:
        note(u"%s" % traceback.format_exc())
    with io.open(os.path.join(ordre["sortie"], "journal.txt"), "w", encoding="utf-8") as h:
        h.write(u"\n".join(journal) + u"\n")
    sc.sticky.pop("curiosity_rideau", None)
