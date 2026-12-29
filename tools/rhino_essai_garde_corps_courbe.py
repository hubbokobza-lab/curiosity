# -*- coding: utf-8 -*-
"""Essai du garde-corps qui suit la courbe, dans Rhino, sans fenêtre : distances à la courbe dessinée, verticales,
validité, lien avec la courbe, garde-corps d'avant la 0.5.2, captures.

Lancer : _-RunPythonScript ".../tools/rhino_essai_garde_corps_courbe.py"
Travaille dans un document sans fenêtre, fermé à la fin : rien d'ouvert n'est touché.
Rapport et captures : travail/revue/garde-corps-courbe/essai*.txt, *.png. sc.sticky["gc_captures"] = 1 : avec les captures,
dans un document neuf avec fenêtre.
"""
from __future__ import print_function, division
import io, json, math, os, sys, time, traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
for p in (os.path.join(RACINE, "rhino"), RACINE):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
for m in list(sys.modules):
    if m == "gdl" or m.startswith(("gdl.", "gdl_", "garde_corps")):
        del sys.modules[m]

import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import System

_avant = sc.doc
CAPTURES = bool(sc.sticky.get("gc_captures", 0))   # demande un document avec fenêtre, vidé à la fin mais laissé ouvert
doc = Rhino.RhinoDoc.Create(None) if CAPTURES else Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
sc.doc = doc
SORTIE = os.path.join(RACINE, "travail", "revue", "garde-corps-courbe")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
journal, rates = [], []
FICHIER = "essai_captures.txt" if CAPTURES else "essai_ipy.txt" if sys.platform == "cli" else "essai.txt"


def w(t):
    journal.append(t)
    with io.open(os.path.join(SORTIE, FICHIER), "w", encoding="utf-8") as f:
        f.write(u"\n".join(journal) + u"\n")


def verifier(ok, t):
    w((u"  ok    " if ok else u"  RATÉ  ") + t)
    if not ok:
        rates.append(t)


def pieces(d, xf):
    """[(nom de la définition d'élément, géométrie dans le document)]"""
    out = []
    for o in d.GetObjects():
        if isinstance(o, rdo.InstanceObject):
            e = o.InstanceDefinition
            for _n, g in pieces(e, rg.Transform.Multiply(xf, o.InstanceXform)):
                out.append((e.Name, g))
        else:
            g = o.Geometry
            g = g.ToBrep() if isinstance(g, rg.Extrusion) else g.Duplicate()
            g.Transform(xf)
            out.append((d.Name, g))
    return out


def releve(g):
    """Points sur les arêtes et au milieu des faces."""
    if isinstance(g, rg.Mesh):
        return [rg.Point3d(v) for v in g.Vertices]
    pts = []
    for e in g.Edges:
        for i in range(9):
            pts.append(e.PointAt(e.Domain.ParameterAt(i / 8.0)))
    return pts


def main():
    import gdl_core as core, gdl_garde_corps as gc, gdl_garde_corps_courbe as GC, gdl_lien
    k = core.unit_factor(doc)
    P = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
    boite = lambda a, b, c, d, e, f: rg.Box(rg.Plane.WorldXY, rg.Interval(a * k, b * k), rg.Interval(c * k, d * k),
                                            rg.Interval(e * k, f * k)).ToBrep()
    # blocs du dessin : panneau à croix (de face), main courante en T couchée, barreau à boule, bloc imbriqué
    croix = [boite(0, 1, -.01, .01, 0, .05), boite(0, 1, -.01, .01, .75, .8), boite(0, .05, -.01, .01, .05, .75),
             boite(.95, 1, -.01, .01, .05, .75)]
    for a in (.67, -.67):
        b = boite(-.55, .55, -.008, .008, -.02, .02)
        b.Rotate(a, rg.Vector3d.YAxis, rg.Point3d.Origin)
        b.Translate(rg.Vector3d(P(.5, 0, .4)))
        croix.append(b)
    D = doc.InstanceDefinitions
    i0 = D.Add("Croix", "", rg.Point3d.Origin, croix)
    D.Add("Té", "", rg.Point3d.Origin, [boite(0, 1, -.04, .04, -.02, 0), boite(0, 1, -.008, .008, -.07, -.02)])
    D.Add("Boule", "", rg.Point3d.Origin, [boite(-.01, .01, -.01, .01, 0, .9), rg.Sphere(P(0, 0, .93), .03 * k).ToBrep()])
    D.Add("Imbriqué", "", rg.Point3d.Origin, [rg.InstanceReferenceGeometry(D[i0].Id, rg.Transform.Translation(.3 * k, 0, 0)),
                                              boite(0, .2, -.02, .02, 0, .8)])
    pc = rg.PolyCurve()
    pc.Append(rg.LineCurve(P(0, 0), P(3, 0)))
    pc.Append(rg.ArcCurve(rg.Arc(P(3, 0), rg.Vector3d.XAxis, P(5, 2))))
    pc.Append(rg.LineCurve(P(5, 2), P(8, 2)))         # angle vif, puis droite
    helice = rg.NurbsCurve.CreateSpiral(rg.Point3d.Origin, rg.Vector3d.ZAxis, P(3, 0), 2.7 * k * 2, .5, 3 * k, 3 * k)
    traces = [
        ("droite", rg.LineCurve(P(0, 0), P(5, 0))),
        ("angle", rg.PolylineCurve([P(0, 0), P(4, 0), P(4, 3)])),
        ("arc", rg.ArcCurve(rg.Arc(P(-3, 0), P(0, 3), P(3, 0)))),
        ("S", rg.Curve.CreateInterpolatedCurve([P(0, 0), P(2, 1.5), P(4, -.5), P(6, 1)], 3)),
        ("mixte", pc),
        ("cercle", rg.ArcCurve(rg.Circle(rg.Plane.WorldXY, 2 * k))),
        ("pente droite", rg.LineCurve(P(0, 0), P(5, 0, 1.5))),
        ("rampant tournant", helice),
        ("S en pente", rg.Curve.CreateInterpolatedCurve([P(0, 0), P(2, 1.5, .5), P(4, -.5, 1.1), P(6, 1, 1.8)], 3))]
    CAS = [("Panneaux", {}), ("Barreaux", {}), ("Lisses", {}), ("Panneaux", {"panneau_src": "bloc:Croix"}),
           ("Panneaux", {"panneau_src": u"bloc:Imbriqué", "ajustement": "proportions"}),
           ("Barreaux", {"barreau_src": "bloc:Boule", "main_courante_src": u"bloc:Té"})]

    def poser(crv, preset, reglages):
        spec = gc.spec(preset)
        v = core.defaults_of(spec["tabs"], spec["general"])
        v.update(reglages)
        v, o = gc.relire_courbe(doc, crv, v)
        idx, _n = core.ensure_definition(doc, spec, v)
        a = rdo.ObjectAttributes()
        core._tag(a, spec, v)
        cid = doc.Objects.AddCurve(crv)
        gdl_lien.lier(doc, a, cid)
        return cid, doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(rg.Vector3d(o)), a), v

    def mesurer(crv, oid):
        """(écart maximal en plan d'une pièce à la courbe, verticales gardées, pièces non valides ou ouvertes)."""
        plan = crv.DuplicateCurve()
        plan.Transform(rg.Transform.PlanarProjection(rg.Plane.WorldXY))
        ecart, mauvaises, haut, n, vol = {}, 0, {}, 0, 0.0
        obj = doc.Objects.FindId(oid)
        for nom, g in pieces(obj.InstanceDefinition, obj.InstanceXform):
            n += 1
            if isinstance(g, rg.Brep) and not (g.IsValid and g.IsSolid):
                mauvaises += 1
            role = "poteau" if "Poteau" in nom else "lisse" if "Lisse" in nom or u"Té" in nom else "panneau"
            if role == "panneau" and isinstance(g, rg.Brep):
                vol += g.GetVolume() / k ** 3
            for q in releve(g) if isinstance(g, (rg.Brep, rg.Mesh)) else []:
                s = rg.Point3d(q.X, q.Y, 0)
                ok, t = plan.ClosestPoint(s)
                ecart[role] = max(ecart.get(role, 0), s.DistanceTo(plan.PointAt(t)) / k)
                z = (q.Z - crv.PointAt(t).Z) / k      # hauteur au-dessus de la courbe
                a, b = haut.get(role, (1e9, -1e9))
                haut[role] = (min(a, z), max(b, z))
        haut["volume"] = (vol / (plan.GetLength() / k),) * 2 if vol else (0, 0)
        return ecart, mauvaises, haut, n

    poses, ouvertes0, vols = [], {}, {}
    for ci, (preset, reglages) in enumerate(CAS):
        for ti, (nom, crv0) in enumerate(traces):
            crv = crv0.DuplicateCurve()
            crv.Translate(rg.Vector3d(ti * 12 * k, ci * 12 * k, 0))
            t = time.time()
            cid, oid, v = poser(crv, preset, reglages)
            dt = time.time() - t
            ecart, mauvaises, haut, n = mesurer(crv, oid)
            titre = u"%s%s / %s" % (preset, u" " + u",".join(sorted(x[5:] for x in reglages.values() if x.startswith("bloc:"))) if reglages else u"", nom)
            if nom == "droite":
                ouvertes0[ci] = (mauvaises, n, dict(ecart), dict(haut))
            m0, n0, e0, h0 = ouvertes0[ci]
            # référence : la même pièce sur une droite, plus 1 cm (mesure au coin d'un angle, par la bissectrice)
            marge = .005 if nom not in ("angle", "mixte") else .03
            # hauteurs : celles de la droite, à 1 cm près (en pente : épaisseur x pente)
            tz = .01 if "pente" not in nom and "rampant" not in nom else .035
            if "proportions" in reglages.values():      # la taille dépend de la travée
                h0 = dict(h0, panneau=(.05, .95))
                tz = max(tz, .15)
            v, v0 = haut.pop("volume")[0], h0.pop("volume")[0] if "volume" in h0 else vols[ci]
            vols[ci] = v0
            # matière par mètre : la même que sur la droite (un élément étiré ou écrasé se verrait ici)
            meme_v = preset != "Panneaux" or "proportions" in reglages.values() or abs(v - v0) < .06 * v0
            memes_z = meme_v and all(abs(z[i] - h0[r][i]) < tz for r, z in haut.items() for i in (0, 1))
            ok = memes_z and all(e <= e0.get(r, 0) + marge for r, e in ecart.items()) and mauvaises * n0 <= m0 * n + n0
            verifier(ok, u"%-44s %.2f s, %3d pièces, %d ouvertes ou non valides, écart max à la courbe %s mm, volume %.5f m³/m, hauteurs %s" % (
                titre, dt, n, mauvaises, u", ".join(u"%s %.0f" % (r, e * 1000) for r, e in sorted(ecart.items())), v, u", ".join(u"%s %.2f à %.2f" % (r, z[0], z[1]) for r, z in sorted(haut.items()))))
            if gc._dernier_message[0]:
                verifier(False, u"message : " + gc._dernier_message[0])
                gc._dernier_message[0] = ""
            poses.append((ci, nom, crv, oid))

    w(u"Tracés droits : mêmes éléments aux mêmes places dans les deux réglages")
    for nom in ("droite", "angle", "pente droite"):
        crv = dict(traces)[nom]
        r = []
        for mode in (gc.SUIVRE, gc.FACETTES):
            v, _o = gc.relire_courbe(doc, crv, dict(core.defaults_of(gc.spec("Barreaux")["tabs"], []), sur_courbe=mode))
            r.append([(str(g.ParentIdefId), [round(g.Xform[i, j], 6) for i in range(4) for j in range(4)]) for g, _c, _k in gc.build(v)])
        verifier(r[0] == r[1] and len(r[0]) > 10, u"%s : %d éléments" % (nom, len(r[0])))

    w(u"Garde-corps posé en 0.5.1 (ni réglage ni courbe exacte)")
    s_crv = dict(traces)["S"].DuplicateCurve()
    s_crv.Translate(rg.Vector3d(0, -20 * k, 0))
    cid, oid, v = poser(s_crv, "Panneaux", {"sur_courbe": gc.FACETTES})
    vieux = dict(v)
    for c in ("sur_courbe", "courbe_exacte"):
        vieux.pop(c)
    o = doc.Objects.FindId(oid)
    a = o.Attributes.Duplicate()
    a.SetUserString(core.USER_PARAMS, json.dumps(vieux, ensure_ascii=not core.IRONPYTHON))
    doc.Objects.ModifyAttributes(oid, a, True)
    base = core.defaults_of(gc.spec()["tabs"], [])
    base.update(vieux)
    verifier(base["sur_courbe"] == gc.FACETTES, u"rouvert : « Facettes droites »")
    e = gc.apres_options(dict(base, sur_courbe=gc.SUIVRE), doc)
    verifier(bool(e.get("courbe_exacte")), u"passé à « Suivre » : la courbe du dessin est relue")
    c1, c2 = gc.trace(dict(base, sur_courbe=gc.SUIVRE), gc._points(vieux)).courbe, GC.lire(e["courbe_exacte"])
    d = max(c2.PointAt(c2.ClosestPoint(c1.PointAt(c1.Domain.ParameterAt(i / 200.0)))[1]).DistanceTo(c1.PointAt(c1.Domain.ParameterAt(i / 200.0))) for i in range(201))
    verifier(d < .01, u"sans la courbe du dessin : courbe approchée à %.1f mm" % (d * 1000))
    x = s_crv.DuplicateCurve()
    x.Transform(rg.Transform.Scale(rg.Point3d.Origin, 1 / k))
    x.Translate(rg.Point3d.Origin - x.PointAtStart)
    d = max(c2.PointAt(c2.Domain.ParameterAt(i / 99.0)).DistanceTo(x.PointAt(x.Domain.ParameterAt(i / 99.0))) for i in range(100))
    verifier(d < 1e-6, u"courbe rangée puis relue : à %.7f m" % d)

    w(u"Courbe modifiée après la pose (gdl_lien)")
    for mode in (gc.SUIVRE, gc.FACETTES):
        crv = dict(traces)["arc"].DuplicateCurve()
        crv.Translate(rg.Vector3d(20 * k, -20 * k, 0))
        cid, oid, v = poser(crv, "Panneaux", {"panneau_src": "bloc:Croix", "sur_courbe": mode})
        neuf = rg.Curve.CreateInterpolatedCurve([P(17, -20), P(20, -16), P(24, -19), P(27, -17)], 3)
        doc.Objects.Replace(cid, neuf)
        t = time.time()
        res = gdl_lien.mettre_a_jour(doc, [cid], bavard=False)
        neufs = [o for o, lien in gdl_lien.objets_lies(doc, [cid])]
        ecart, mauvaises, haut, n = mesurer(neuf, neufs[0].Id)
        verifier(res["regeneres"] == 1 and len(neufs) == 1 and (ecart["panneau"] < .02 or mode == gc.FACETTES),
                 u"%s : régénéré en %.2f s, écart du panneau à la nouvelle courbe %.0f mm" % (mode, time.time() - t, ecart["panneau"] * 1000))
        poses.append((mode, "modifiée", neuf, neufs[0].Id))

    if CAPTURES:
        capturer(poses, k)
    w(u"fin : %d raté(s)" % len(rates))


def capturer(poses, k):
    v = doc.Views.Find("Perspective", False)
    vp = v.ActiveViewport
    m = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
    if m:
        vp.DisplayMode = m
    for _c, _n, _crv, oid in poses:
        doc.Objects.Hide(oid, True)
    for ci, nom, crv, oid in poses:
        if nom in ("droite", "angle", "pente droite"):
            continue
        doc.Objects.Show(oid, True)
        bb = doc.Objects.FindId(oid).Geometry.GetBoundingBox(True)
        c = bb.Center
        vp.SetCameraLocations(c, c + rg.Vector3d(-3 * k, -6.5 * k, 4.5 * k))
        vp.Camera35mmLensLength = 32
        vc = Rhino.Display.ViewCapture()
        vc.Width, vc.Height, vc.DrawAxes, vc.DrawGrid = 1000, 660, False, False
        bmp = vc.CaptureToBitmap(v)
        if bmp is None:
            w(u"capture vide : %s %s" % (ci, nom))
            return
        doc.Objects.Hide(oid, True)
        bmp.Save(os.path.join(SORTIE, "%s_%s.png" % (ci, nom.replace(" ", "_"))))


try:
    main()
except Exception:
    w(u"ERREUR\n" + traceback.format_exc())
finally:
    sc.doc = _avant
    if CAPTURES:
        for _o in list(doc.Objects.GetObjectList(rdo.ObjectType.AnyObject)) + list(doc.Objects):
            doc.Objects.Delete(_o, True)
        for _t in range(4):
            for _d in [x for x in doc.InstanceDefinitions if x is not None and not x.IsDeleted]:
                doc.InstanceDefinitions.Delete(_d.Index, True, True)
        doc.Modified = False
    else:
        doc.Dispose()
