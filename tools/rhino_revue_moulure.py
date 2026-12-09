# -*- coding: utf-8 -*-
"""Revue de l'outil Moulure dans Rhino, à lancer par _-RunPythonScript (IronPython) ou par
tools/rhino_revue_moulure_py3.py (Python 3). Pose à x = -300 m, sur le calque « revue moulure » : les
12 formes prédéfinies, un profil dessiné, un élément 3D répété (trois ajustements, courbe libre, angles),
des motifs d'angle et de bout. Écrit travail/revue/pieds-corniches/moulure_<moteur>.txt, deux captures,
puis retire tout (sauf si garder.txt existe dans ce dossier)."""
from __future__ import division, print_function, absolute_import
import sys, os, time, io, traceback
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
for nom in list(sys.modules):
    if nom.startswith("gdl"):
        del sys.modules[nom]
SORTIE = os.path.join(os.path.dirname(os.path.dirname(RACINE)), "travail", "revue", "pieds-corniches")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
JOURNAL = os.path.join(SORTIE, "moulure_%s.txt" % MOTEUR)
CALQUE = "revue moulure"
_lignes = []
ETAT = {}


def dire(txt):
    _lignes.append(txt)
    with io.open(JOURNAL, "w", encoding="utf-8") as f:
        f.write(u"\n".join(_lignes) + u"\n")


def principal():
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import System
    import gdl_core as core
    import gdl_corniches as CO
    import gdl_moulure as MO
    doc = sc.doc
    k = core.unit_factor(doc)
    dire(u"Revue moulure, %s, %s, document « %s », %s par mètre" % (
        MOTEUR, time.strftime("%d/%m %H:%M"), doc.Name or "Sans titre", k))
    ETAT["objets"] = set(o.Id for o in doc.Objects)
    ETAT["defs"] = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    X0, Y0 = -300.0, 0.0
    calque = doc.Layers.FindByFullPath(CALQUE, -1)
    if calque < 0:
        lay = rdo.Layer()
        lay.Name = CALQUE
        calque = doc.Layers.Add(lay)
    attr0 = rdo.ObjectAttributes()
    attr0.LayerIndex = calque
    bilan = {"objets": 0, "defauts": 0}
    groupes = {}

    def P(x, y, z=0.0):
        return rg.Point3d((X0 + x) * k, (Y0 + y) * k, z * k)

    def poly(pts, ferme=False):
        q = [P(*p) for p in pts]
        if ferme:
            q.append(q[0])
        return rg.PolylineCurve(q)

    def controler(oid, nom, dt):
        obj = doc.Objects.FindId(oid)
        n = [0, 0, 0, 0]   # pièces, breps ouverts, invalides, faces

        def voir(defn):
            for o in defn.GetObjects():
                if isinstance(o, rdo.InstanceObject):
                    voir(o.InstanceDefinition)
                    continue
                g = o.Geometry
                n[0] += 1
                if isinstance(g, rg.Brep):
                    n[3] += g.Faces.Count
                    n[1] += 0 if g.IsSolid else 1
                if not g.IsValid:
                    n[2] += 1
        voir(obj.InstanceDefinition)
        bb = obj.Geometry.GetBoundingBox(True)
        ok = n[0] > 0 and not n[1] and not n[2]
        bilan["objets"] += 1
        bilan["defauts"] += 0 if ok else 1
        dire(u"%-6s %-52s %3d pièces, %4d faces, ouvertes %d, invalides %d | %.2f × %.2f × %.2f m | %.2f s" % (
            "OK" if ok else u"DÉFAUT", nom, n[0], n[3], n[1], n[2], (bb.Max.X - bb.Min.X) / k,
            (bb.Max.Y - bb.Min.Y) / k, (bb.Max.Z - bb.Min.Z) / k, dt))
        return bb

    def moulure(groupe, nom, forme, crv, valeurs=None):
        t0 = time.time()
        cid = doc.Objects.AddCurve(crv, attr0)
        try:
            v = {"forme": forme}
            v.update(valeurs or {})
            oid = MO.creer(MO.spec(forme), cid, v, False)
            if oid is None:
                dire(u"REFUS  %s" % nom)
                bilan["defauts"] += 1
                return
            bb = controler(oid, nom, time.time() - t0)
            groupes.setdefault(groupe, rg.BoundingBox.Empty)
            b = groupes[groupe]
            b.Union(bb)
            groupes[groupe] = b
        except Exception:
            bilan["defauts"] += 1
            dire(u"ERREUR %s\n%s" % (nom, traceback.format_exc()))

    def bloc(nom, geos, couleur):
        a = rdo.ObjectAttributes()
        a.ObjectColor = System.Drawing.Color.FromArgb(*couleur)
        a.ColorSource = rdo.ObjectColorSource.ColorFromObject
        ech = rg.Transform.Scale(rg.Point3d.Origin, k)
        for g in geos:
            g.Transform(ech)
        doc.InstanceDefinitions.Add(nom, "essai", rg.Point3d.Origin, geos, [a] * len(geos))
        return "bloc:" + nom

    # ---------------------------------------------------------------- formes prédéfinies
    dire(u"\n== Formes prédéfinies sur une ligne brisée ouverte (onglet, retours)")
    for i, (cle, f) in enumerate(MO.FORMES):
        x, y = (i % 4) * 1.5, (i // 4) * 1.2
        moulure("A", f[0], cle, poly([(x, y, 0.3), (x + 0.9, y, 0.3), (x + 0.9, y + 0.6, 0.3)]))

    # ---------------------------------------------------------------- profil dessiné
    dire(u"\n== Profil dessiné (droites et arc), accroche au coin bas côté support")
    pc = rg.PolyCurve()
    q = lambda x, y: rg.Point3d((X0 - 2 + x) * k, (Y0 + y) * k, 0)
    pc.Append(rg.LineCurve(q(0, 0), q(0, 0.10)))
    pc.Append(rg.LineCurve(q(0, 0.10), q(0.07, 0.10)))
    pc.Append(rg.LineCurve(q(0.07, 0.10), q(0.07, 0.08)))
    pc.Append(rg.ArcCurve(rg.Arc(q(0.07, 0.08), q(0.035, 0.055), q(0.02, 0.02))))
    pc.Append(rg.LineCurve(q(0.02, 0.02), q(0.02, 0)))
    pc.Append(rg.LineCurve(q(0.02, 0), q(0, 0)))
    doc.Objects.AddCurve(pc, attr0)
    segs, refus = CO.decrire_profil(pc, q(0, 0), k)
    dire(u"%-6s profil lu : %s" % ("OK" if segs else u"DÉFAUT", ("%d segments" % len(segs)) if segs else refus))
    if segs:
        y = 4.0
        moulure("B", u"profil dessiné, ligne brisée ouverte", MO.DESSINE,
                poly([(0, y, 0.3), (1.2, y, 0.3), (1.2, y + 0.8, 0.3)]), {"profil_libre": segs})
        moulure("B", u"profil dessiné, échelle 0,5, rectangle fermé", MO.DESSINE,
                poly([(2, y, 0.3), (3, y, 0.3), (3, y + 0.6, 0.3), (2, y + 0.6, 0.3)], True),
                {"profil_libre": segs, "echelle": 0.5})
        moulure("B", u"profil dessiné, cercle Ø 0,90", MO.DESSINE,
                rg.ArcCurve(rg.Circle(rg.Plane(P(4.3, y + 0.45, 0.3), rg.Vector3d.ZAxis), 0.45 * k)),
                {"profil_libre": segs})

    # ---------------------------------------------------------------- élément 3D répété
    dire(u"\n== Élément 3D répété (motif de 0,20 m : socle et demi-sphère)")
    socle = rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(0.20, 0.03, 0.06))).ToBrep()
    boule = rg.Sphere(rg.Point3d(0.10, 0.03, 0.03), 0.025).ToBrep()
    motif = bloc("essai motif", [socle, boule], (198, 162, 84))
    coin = bloc("essai angle", [rg.Box(rg.BoundingBox(rg.Point3d(-0.05, -0.02, 0), rg.Point3d(0.05, 0.08, 0.09))).ToBrep()],
                (112, 76, 50))
    bout = bloc("essai bout", [rg.Sphere(rg.Point3d(0.03, 0.02, 0.03), 0.04).ToBrep()], (30, 30, 32))
    y = 6.5
    droite = lambda yy: rg.LineCurve(P(0, yy, 0.3), P(2.05, yy, 0.3))
    moulure("C", u"élément, droite 2,05 m, étirer", MO.ELEMENT, droite(y), {"element": motif})
    moulure("C", u"élément, droite 2,05 m, espacer au pas de 0,30", MO.ELEMENT, droite(y + 0.3),
            {"element": motif, "pas": 0.30, "ajustement": "espacer"})
    moulure("C", u"élément, droite 2,05 m, couper le dernier", MO.ELEMENT, droite(y + 0.6),
            {"element": motif, "ajustement": "couper"})
    libre = rg.Curve.CreateInterpolatedCurve([P(0, y + 1.2, 0.3), P(0.7, y + 1.7, 0.3), P(1.5, y + 1.1, 0.3),
                                              P(2.2, y + 1.8, 0.3)], 3)
    moulure("C", u"élément déformé sur une courbe libre", MO.ELEMENT, libre, {"element": motif})
    moulure("C", u"élément déformé autour d'un cercle Ø 1,00", MO.ELEMENT,
            rg.ArcCurve(rg.Circle(rg.Plane(P(3.4, y + 0.6, 0.3), rg.Vector3d.ZAxis), 0.5 * k)), {"element": motif})
    moulure("C", u"élément sur un rectangle, motif d'angle", MO.ELEMENT,
            poly([(4.6, y, 0.3), (6.0, y, 0.3), (6.0, y + 0.9, 0.3), (4.6, y + 0.9, 0.3)], True),
            {"element": motif, "motif_angle": coin})
    moulure("C", u"élément sur une ligne brisée, sans motif d'angle", MO.ELEMENT,
            poly([(4.6, y + 1.4, 0.3), (5.6, y + 1.4, 0.3), (5.6, y + 2.2, 0.3)]), {"element": motif})

    # ---------------------------------------------------------------- motifs d'angle et de bout
    dire(u"\n== Profil balayé avec motif d'angle et motifs de bout")
    y = 10.0
    moulure("D", u"doucine, motif d'angle et motifs de bout", "corniche_doucine",
            poly([(0, y, 0.3), (1.4, y, 0.3), (1.4, y + 0.9, 0.3)]), {"motif_angle": coin, "motif_bout": bout})
    moulure("D", u"gradins fermés, motif d'angle", "corniche_gradins",
            poly([(2.2, y, 0.3), (3.4, y, 0.3), (3.4, y + 0.8, 0.3), (2.2, y + 0.8, 0.3)], True),
            {"motif_angle": coin, "inverser": 1})
    moulure("D", u"plinthe droite, de l'autre côté", "plinthe_droite",
            poly([(4.2, y, 0.0), (5.4, y, 0.0), (5.4, y + 0.8, 0.0)]), {"inverser": 1})

    # ---------------------------------------------------------------- interface
    dire(u"\n== Interface")
    try:
        import gdl_modulation_fenetre as MF
        sp = MO.spec()
        tabs = list(sp["tabs"]) + [t for t in [MF.onglet(sp)] if t]
        dlg = core.OptionsDialog(sp["dialog_title"], sp["general"], tabs, core.defaults_of(sp["tabs"], sp["general"]),
                                 k, core.unit_label(doc), sp["constrain"], None, None)
        dire(u"OK     fenêtre construite, onglets : %s ; réglages : %s" % (
            ", ".join(t for t, _p in tabs), ", ".join(p.label for p in sp["tabs"][0][1])))
        try:
            dlg.Dispose()
        except Exception:
            pass
        dire(u"OK     sélecteur : %d formes" % len(MO.familles()[MO.CATEGORIE]["Moulure"]))
    except Exception:
        bilan["defauts"] += 1
        dire(u"ERREUR interface\n%s" % traceback.format_exc())
    dire(u"\nBilan : %(objets)d objets posés, %(defauts)d défauts" % bilan)

    # ---------------------------------------------------------------- captures
    vue = None
    for v in doc.Views:
        if v.ActiveViewport.IsPerspectiveProjection:
            vue = v
            break
    vue = vue or doc.Views.ActiveView
    vp = vue.ActiveViewport
    camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
    mode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
    try:
        for nom, cles, d in (("moulure_profils", ("A", "B"), (-0.5, -1.0, -0.35)),
                             ("moulure_elements", ("C", "D"), (-0.45, -1.0, 0.75))):
            bb = rg.BoundingBox.Empty
            for c in cles:
                if c in groupes:
                    bb.Union(groupes[c])
            if not bb.IsValid:
                continue
            v = rg.Vector3d(*d)
            v.Unitize()
            vp.Camera35mmLensLength = 50.0
            vp.SetCameraLocations(bb.Center, bb.Center + v * bb.Diagonal.Length * 1.05)
            vue.Redraw()
            taille = System.Drawing.Size(1700, 1000)
            bmp = vue.CaptureToBitmap(taille, mode) if mode is not None else vue.CaptureToBitmap(taille)
            bmp.Save(os.path.join(SORTIE, "%s_%s.png" % (nom, MOTEUR)))
        dire(u"Captures dans %s" % SORTIE)
    finally:
        vp.SetCameraLocations(camera[1], camera[0])
        vp.Camera35mmLensLength = camera[2]


def nettoyer():
    import scriptcontext as sc
    doc = sc.doc
    if "objets" not in ETAT:
        return
    for o in list(doc.Objects):
        if o.Id not in ETAT["objets"]:
            doc.Objects.Delete(o, True)
    for _passe in range(6):
        for d in list(doc.InstanceDefinitions):
            if d is not None and not d.IsDeleted and d.Id not in ETAT["defs"] and not d.InUse(0):
                doc.InstanceDefinitions.Delete(d.Index, True, True)
    try:
        i = doc.Layers.FindByFullPath(CALQUE, -1)
        if i >= 0:
            doc.Layers.Delete(i, True)
    except Exception:
        pass
    restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in ETAT["defs"]]
    dire(u"Nettoyage : %d objets avant, %d maintenant ; définitions restantes : %s" % (
        len(ETAT["objets"]), len(list(doc.Objects)), restes))
    doc.Views.Redraw()


try:
    principal()
except Exception:
    dire(u"ERREUR générale\n%s" % traceback.format_exc())
try:
    if not os.path.exists(os.path.join(SORTIE, "garder.txt")):
        nettoyer()
except Exception:
    dire(u"ERREUR nettoyage\n%s" % traceback.format_exc())
dire(u"FIN")
