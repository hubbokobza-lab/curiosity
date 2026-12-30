# -*- coding: utf-8 -*-
"""Revue dans Rhino, sans fenêtre ni question : mur-rideau sur surfaces ondulées (un sens, deux sens, face d'un volume,
surface trouée) et garde-corps à panneaux sur un arc et une courbe libre.

Lancer : _-RunPythonScript ".../tools/rhino_revue_surfaces.py"   (IronPython ; Python 3 : lanceur commençant par « #! python 3 »)
sc.sticky["gc_captures"] = 1 : dans un document neuf avec fenêtre, avec une image par cas ; il est vidé à la fin mais laissé
ouvert. Sinon, document sans fenêtre, fermé à la fin. Aucun document ouvert n'est touché.
Rapport et images : travail/revue/surfaces/

Mesures : volumes ouverts ou non valides, écart à la surface dessinée, faces de rendu faites par Rhino, durée de pose."""
from __future__ import print_function, division
import io, math, os, sys, time, traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
for p in (os.path.join(RACINE, "rhino"), RACINE):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
for m in list(sys.modules):
    if m == "gdl" or m.startswith(("gdl.", "gdl_", "garde_corps", "mur_rideau")):
        del sys.modules[m]

import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc

_avant = sc.doc
CAPTURES = "gc_captures" in sc.sticky and bool(sc.sticky["gc_captures"])
doc = Rhino.RhinoDoc.Create(None) if CAPTURES else Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
sc.doc = doc
SORTIE = os.path.join(RACINE, "travail", "revue", "surfaces")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
FICHIER = "revue-%s%s.txt" % ("ironpython" if sys.platform == "cli" else "python3", "-captures" if CAPTURES else "")
K = 100.0
journal, rates = [], []


def w(t):
    journal.append(t)
    with io.open(os.path.join(SORTIE, FICHIER), "w", encoding="utf-8") as f:
        f.write(u"\n".join(journal) + u"\n")


def verifier(ok, t):
    w((u"ok    " if ok else u"RATÉ  ") + t)
    if not ok:
        rates.append(t)


def P(x, y, z=0.0):
    return rg.Point3d(x * K, y * K, z * K)


def nappe(f):
    """Surface y = f(x, z) sur 6 x 3 m, par une grille de points."""
    nu, nv = 25, 13
    pts = [P(6.0 * i / (nu - 1), f(6.0 * i / (nu - 1), 3.0 * j / (nv - 1)), 3.0 * j / (nv - 1)) for i in range(nu) for j in range(nv)]
    return rg.NurbsSurface.CreateThroughPoints(pts, nu, nv, 3, 3, False, False)


def onde_u(x, z):
    return 0.30 * math.sin(2 * math.pi * x / 3.0)


def onde_uv(x, z):
    return 0.30 * math.sin(2 * math.pi * x / 3.0) * math.cos(math.pi * z / 3.0)


def volume_ondule():
    """Mur épais dont la face avant ondule : la plus grande face non plane."""
    c = rg.Curve.CreateInterpolatedCurve([P(6.0 * i / 24, onde_u(6.0 * i / 24, 0)) for i in range(25)], 3)
    fond = rg.PolylineCurve([c.PointAtEnd, P(6, 0.8), P(0, 0.8), c.PointAtStart])
    b = rg.Surface.CreateExtrusion(rg.Curve.JoinCurves([c, fond])[0], rg.Vector3d(0, 0, 3 * K)).ToBrep()
    b = b.CapPlanarHoles(doc.ModelAbsoluteTolerance)
    if b.SolidOrientation == rg.BrepSolidOrientation.Inward:
        b.Flip()
    return b


def trouee():
    b = nappe(onde_u).ToBrep()
    outil = rg.Surface.CreateExtrusion(rg.ArcCurve(rg.Circle(rg.Plane(P(3.2, -2, 1.5), rg.Vector3d.YAxis), 0.7 * K)),
                                       rg.Vector3d(0, 4 * K, 0)).ToBrep()
    return max(b.Split(outil, doc.ModelAbsoluteTolerance), key=lambda x: x.GetArea())


def rendu(o, cache):
    """(pièces, ouvertes ou non valides, faces de rendu), blocs compris."""
    if isinstance(o, rdo.InstanceObject):
        i = o.InstanceDefinition.Index
        if i not in cache:
            r = [rendu(q, cache) for q in o.InstanceDefinition.GetObjects()]
            cache[i] = tuple(sum(x[q] for x in r) for q in range(3))
        return cache[i]
    g = o.Geometry
    if isinstance(g, rg.Extrusion):
        g = g.ToBrep()
    if isinstance(g, rg.Mesh):
        return 1, 0, g.Faces.Count
    if not isinstance(g, rg.Brep):
        return 0, 0, 0
    o.CreateMeshes(rg.MeshType.Render, o.GetRenderMeshParameters(), False)
    return 1, int(not (g.IsValid and g.IsSolid)), sum(m.Faces.Count for m in o.GetMeshes(rg.MeshType.Render) or [])


def capturer(nom, ids):
    if not CAPTURES:
        return
    v = doc.Views.Find("Perspective", False)
    vp = v.ActiveViewport
    m = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
    if m:
        vp.DisplayMode = m
    bb = rg.BoundingBox.Empty
    for i in ids:
        bb.Union(doc.Objects.FindId(i).Geometry.GetBoundingBox(True))
    c = bb.Center
    vp.SetCameraLocations(c, c + rg.Vector3d(-0.45, -1.0, 0.35) * (bb.Diagonal.Length * 1.1))
    vp.Camera35mmLensLength = 35
    vc = Rhino.Display.ViewCapture()
    vc.Width, vc.Height, vc.DrawAxes, vc.DrawGrid = 1200, 800, False, False
    bmp = vc.CaptureToBitmap(v)
    if bmp is not None:
        bmp.Save(os.path.join(SORTIE, nom + ".png"))


def murs():
    import gdl_core as core, gdl_mur_rideau as MR
    comp = MR.composants()
    boite = lambda a, b, c, d, e, f: rg.Box(rg.Plane.WorldXY, rg.Interval(a * K, b * K), rg.Interval(c * K, d * K), rg.Interval(e * K, f * K)).ToBrep()
    doc.InstanceDefinitions.Add("Cassette", "", rg.Point3d.Origin, [boite(0, .8, -.01, .01, 0, 1.2), boite(.15, .65, -.06, -.01, .2, 1.0)])
    S = {"plan": nappe(lambda x, z: 0.0), "U": nappe(onde_u), "UV": nappe(onde_uv), "volume": volume_ondule(), "trou": trouee()}
    CAS = [("1-plan", "plan", {}), ("2-onde-U", "U", {}), ("3-onde-UV", "UV", {}),
           ("4-onde-U-facettes", "U", {"mode": MR.MODE_FACETTE, "forme": MR.FORME_TRIANGLES}),
           ("5-onde-UV-planes", "UV", {"mode": MR.MODE_FACETTE, "forme": MR.FORME_PLANS}),
           ("6-onde-UV-triangles", "UV", {"mode": MR.MODE_FACETTE, "forme": MR.FORME_TRIANGLES}),
           ("7-onde-UV-cadres-courbes-triangles", "UV", {"forme": MR.FORME_TRIANGLES}),
           ("8-onde-UV-blocs", "UV", {"panneau_src": "bloc:Cassette"}),
           ("9-onde-UV-quinconce", "UV", {"decalage": 2}), ("10-face-de-volume", "volume", {}), ("11-onde-U-trouee", "trou", {}),
           ("12-onde-UV-longueurs-egales", "UV", {"trame": MR.TRAME_ARC})]
    for nom, cle, reglages in CAS:
        try:
            b = S[cle] if isinstance(S[cle], rg.Brep) else S[cle].ToBrep()
            oid = doc.Objects.AddBrep(b)
            i = 0 if b.Faces.Count == 1 else max(range(b.Faces.Count), key=lambda q: 0 if b.Faces[q].IsPlanar(0.01) else 1)
            source = "%s|%d" % (oid, i)
            obj, face = MR.face_source(doc, source)
            sp = MR.options_spec(comp, None, doc)
            v = dict(core.defaults_of(sp["tabs"], sp["general"]), largeurs="120", hauteurs="150")
            v.update(reglages)
            srf = MR.orienter(face)
            constat = MR._apercu(srf, K).constat(v)
            t = time.time()
            traits = len(MR._apercu(srf, K)(v))
            ta = time.time() - t
            t = time.time()
            mid, compte, ids = MR.construire(doc, srf, v, source, None, face)
            t = time.time() - t
            cache, n, ouv, f, loin = {}, 0, 0, 0, 0.0
            for q in ids:
                o = doc.Objects.FindId(q)
                a, c, d = rendu(o, cache)
                n, ouv, f = n + a, ouv + c, f + d
                if o.Attributes.GetUserString("Curiosity Nom") == u"Panneau cintré":
                    for fa in list(o.Geometry.Faces)[:2]:          # les deux grandes faces
                        for x in range(1, 8):
                            p = fa.PointAt(fa.Domain(0).ParameterAt(x / 8.0), fa.Domain(1).ParameterAt(0.37))
                            ok, s_, t_ = srf.ClosestPoint(p)
                            loin = max(loin, abs(p.DistanceTo(srf.PointAt(s_, t_)) - v["epaisseur"] / 2.0 * K) / K)
            obj2, face2 = MR.face_source(doc, doc.Objects.FindId(ids[0]).Attributes.GetUserString(MR.MR_SOURCE))
            verifier(not ouv and loin < 2e-3 and face2 is not None and face2.FaceIndex == i,
                     u"%s : %s ; %d objets, %d volumes, %d ouverts, %d faces de rendu ; panneaux à %.1f mm de la surface ; pose %.2f s, "
                     u"aperçu %.2f s (%d traits)" % (nom, u", ".join(u"%d %s" % (x, c) for c, x in sorted(compte.items())), len(ids), n,
                                                     ouv, f, loin * 1000, t, ta, traits))
            w(u"      " + constat)
            capturer("mur-" + nom, ids)
            MR.supprimer(doc, mid)
            if reglages.get("panneau_src", "").startswith("bloc:"):      # plus posé nulle part : il doit rester dans le fichier
                verifier(doc.InstanceDefinitions.Find(reglages["panneau_src"][5:]) is not None,
                         u"%s : le bloc du dessin est gardé quand le mur est retiré" % nom)
            doc.Objects.Delete(oid, True)
        except Exception:
            verifier(False, nom + u"\n" + traceback.format_exc())


def garde_corps():
    import gdl_core as core, gdl_garde_corps as gc
    traces = [("arc", rg.ArcCurve(rg.Arc(P(-3, 0), P(0, 3), P(3, 0)))),
              ("courbe-libre", rg.Curve.CreateInterpolatedCurve([P(0, 0), P(2, 1.5), P(4, -.5), P(6, 1)], 3))]
    for nom, crv in traces:
        for mode in (None, gc.FACETTES):
            try:
                spec = gc.spec("Panneaux")
                v = core.defaults_of(spec["tabs"], spec["general"])
                if mode is None:
                    verifier(v["sur_courbe"] == gc.SUIVRE, u"garde-corps : suivre la courbe est le réglage par défaut")
                else:
                    v["sur_courbe"] = mode
                v, o = gc.relire_courbe(doc, crv, v)
                t = time.time()
                idx, _n = core.ensure_definition(doc, spec, v)
                oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(rg.Vector3d(o)))
                t = time.time() - t
                n, ouv, f = rendu(doc.Objects.FindId(oid), {})
                loin = 0.0
                for q in doc.InstanceDefinitions[idx].GetObjects():
                    if isinstance(q, rdo.InstanceObject) and "Panneau" in q.InstanceDefinition.Name:
                        for z in q.InstanceDefinition.GetObjects():
                            c = z.Geometry.GetBoundingBox(True).Center if mode else None
                            for e in ([] if mode else z.Geometry.Vertices):
                                c = rg.Point3d(e.Location)
                                c.Transform(q.InstanceXform)
                                c = c + rg.Vector3d(o)
                                ok, s_ = crv.ClosestPoint(rg.Point3d(c.X, c.Y, 0))
                                loin = max(loin, crv.PointAt(s_).DistanceTo(rg.Point3d(c.X, c.Y, 0)) / K)
                verifier(not ouv and loin < 0.05, u"garde-corps panneaux, %s, %s : %d volumes, %d ouverts, %d faces de rendu, sommets des "
                         u"panneaux à %.0f mm de la courbe au plus, %.2f s" % (nom, mode or "suivre", n, ouv, f, loin * 1000, t))
                capturer("garde-corps-%s-%s" % (nom, mode or "suivre"), [oid])
                doc.Objects.Delete(oid, True)
            except Exception:
                verifier(False, nom + u"\n" + traceback.format_exc())


try:
    w(u"Rhino %s, %s" % (Rhino.RhinoApp.Version, sys.version.split("\n")[0]))
    murs()
    garde_corps()
    w(u"fin : %d raté(s)" % len(rates))
except Exception:
    w(u"ERREUR\n" + traceback.format_exc())
finally:
    sc.doc = _avant
    if CAPTURES:                       # document créé ici : tout ce qu'il contient vient de ce script
        for _o in list(doc.Objects):
            doc.Objects.Delete(_o, True)
        for _t in range(4):
            for _d in [x for x in doc.InstanceDefinitions if x is not None and not x.IsDeleted]:
                doc.InstanceDefinitions.Delete(_d.Index, True, True)
        doc.Modified = False
    else:
        doc.Dispose()
