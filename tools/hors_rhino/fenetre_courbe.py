# -*- coding: utf-8 -*-
"""Fenêtres d'après une courbe, faites par le vrai gdl_fenetre_courbe avec le vrai RhinoCommon, sans ouvrir Rhino.

    python3 -B tools/hors_rhino.py tools/hors_rhino/fenetre_courbe.py <dossier du code> <entrées.json> <sortie.json>

Lancé par tools/test_fenetre_courbe.py. Pour chaque fenêtre : volumes fermés, écart du cadre au décalage exact, relecture d'une courbe
posée sur un mur ; et, sur demande, les maillages de rendu pour une image."""
from __future__ import division, print_function
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto
import Rhino

CODE, ENTREES, SORTIE = sys.argv[1:4]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = Rhino.RhinoDoc.CreateHeadless(None)
sc.doc.ModelUnitSystem, sc.doc.ModelAbsoluteTolerance = Rhino.UnitSystem.Meters, 0.0001
import math
import Rhino.Geometry as rg
import gdl_mur
import gdl_fenetre_courbe as G
import fenetre_contour as C
import fenetre_formes as F
import fenetre_mur as M
import fenetre_plan as W

n = lambda v: float(str(v))


def maillage(b):
    p = rg.MeshingParameters(0.6)
    p.RefineGrid, p.SimplePlanes, p.MaximumEdgeLength, p.MinimumEdgeLength = True, False, 0.06, 0.0005
    p.Tolerance = 0.0002
    V, N, T = [], [], []
    for m in rg.Mesh.CreateFromBrep(b, p) or []:
        o = len(V)
        for i in range(m.Vertices.Count):
            q, r = m.Vertices[i], m.Normals[i]
            V.append([round(n(q.X), 5), round(n(q.Y), 5), round(n(q.Z), 5)])
            N.append([round(n(r.X), 4), round(n(r.Y), 4), round(n(r.Z), 4)])
        for i in range(m.Faces.Count):
            q = m.Faces[i]
            T.append([o + q.A, o + q.B, o + q.C] + ([o + q.D] if q.IsQuad else []))
    return {"v": V, "n": N, "f": T}


def volume(b):
    """Volume d'un solide, d'après son maillage : AreaMassProperties et GetVolume manquent hors de Rhino."""
    v = 0.0
    m = maillage(b)
    for f in m["f"]:
        P = [m["v"][i] for i in f]
        for q, r in zip(P[1:], P[2:]):
            a = P[0]
            v += (a[0] * (q[1] * r[2] - q[2] * r[1]) - a[1] * (q[0] * r[2] - q[2] * r[0]) + a[2] * (q[0] * r[1] - q[1] * r[0])) / 6.0
    return v


def envers(b, role):
    """Le volume est-il retourné ? Barres : d'après leur maillage, complet. Le reste (le mailleur saute les faces découpées) : la face la plus
    haute regarde en haut, ou la plus avancée vers la rue regarde la rue."""
    if role in ("paroi", "encadrement"):
        return volume(b) <= 0
    L = []
    for i in range(b.Faces.Count):
        f = b.Faces[i]
        u, v = f.Domain(0).Mid, f.Domain(1).Mid
        p, d = f.PointAt(u, v), f.NormalAt(u, v)
        a, c = (n(p.Z), n(d.Z)) if role == "bavette" else (n(p.Y), n(d.Y))
        if abs(c) > 0.7:
            L.append((a, c))           # NormalAt tient déjà compte de OrientationIsReversed
    return max(L)[1] < 0 if L else False


def ecart_cadre(reg):
    """Écart (mm) entre la largeur du cadre et celle demandée, mesuré sur les courbes que Rhino reçoit : chacune est suivie point par
    point, et la distance prise à la corde la plus proche de l'autre (0,002 mm d'erreur au plus). ClosestPoint ne répond pas hors de Rhino."""
    r = G.calcul(reg)
    p, pire = r["fenetre"]["pieces"][0], 0.0

    def suivre(b, m):
        L = []
        for c in b:
            q = G.courbe(c, 0.0)
            d, m2 = q.Domain, 1 if c.droit else m
            L += [q.PointAt(d.ParameterAt(i / float(m2))) for i in range(m2)]
        return [(n(q.X), n(q.Z)) for q in L]
    dehors, P = suivre(p["contour"], 1500), C.pointes(p["contour"])
    for t in p["trous"]:
        for q in suivre(t, 150):
            # près d'une pointe rentrante le cadre fait un onglet : plus large que demandé, c'est voulu
            if not any(a > 180 and math.hypot(q[0] - c[0], q[1] - c[1]) < 3 * reg["cadre"] for c, a in P):
                pire = max(pire, abs(C.distance(q, dehors) - reg["cadre"]))
    return 1000 * pire


def mur_simule(brep, pt):
    """gdl_mur.mur_solide sans les intersections, absentes hors de Rhino : normale de la face, épaisseur connue."""
    for _i, f in G._faces(brep):
        ok, u, v = f.ClosestPoint(pt)
        if f.PointAt(u, v).DistanceTo(pt) < 1e-3:
            d = f.NormalAt(u, v)
            return f.PointAt(u, v), rg.Vector3d(d), EPAISSEUR
    return None


def relire(e):
    """Une courbe posée sur la façade d'un vrai volume de mur, relue : le contour rendu est-il celui de départ ?"""
    global EPAISSEUR
    EPAISSEUR, R = e["mur"], e["rayon"]
    if R:
        a = 1.2
        s = 1 if R > 0 else -1
        r = abs(R)
        c = rg.Point3d(3, 5, 0)
        dehors = rg.Arc(rg.Circle(rg.Plane(c, rg.Vector3d.XAxis, rg.Vector3d.YAxis), r), rg.Interval(-a, a)).ToNurbsCurve() if e.get("libre") else \
            rg.ArcCurve(rg.Arc(rg.Circle(rg.Plane(c, rg.Vector3d.XAxis, rg.Vector3d.YAxis), r), rg.Interval(-a, a)))
        dedans = rg.ArcCurve(rg.Arc(rg.Circle(rg.Plane(c, rg.Vector3d.XAxis, rg.Vector3d.YAxis), r - s * EPAISSEUR), rg.Interval(-a, a)))
        x = lambda t: c + rg.Vector3d(math.cos(t / r), math.sin(t / r), 0) * r
        n0 = rg.Vector3d(s, 0, 0)
        sens = -1 if s > 0 else 1                  # x vers la droite, vu de l'intérieur
    else:
        dehors = rg.LineCurve(rg.Point3d(-3, 0, 0), rg.Point3d(3, 0, 0))
        dedans = rg.LineCurve(rg.Point3d(-3, EPAISSEUR, 0), rg.Point3d(3, EPAISSEUR, 0))
        x = lambda t: rg.Point3d(t, 0, 0)
        n0, sens = rg.Vector3d(0, -1, 0), -1
    dedans.Reverse()
    pc = rg.PolyCurve()
    for q in (dehors, rg.LineCurve(dehors.PointAtEnd, dedans.PointAtStart), dedans, rg.LineCurve(dedans.PointAtEnd, dehors.PointAtStart)):
        pc.Append(q)
    pc.MakeClosed(1e-6)
    ex = rg.Extrusion.Create(pc, 3.0, True)
    if ex.PathTangent.Z < 0:
        ex = rg.Extrusion.Create(pc, -3.0, True)
    mur = ex.ToBrep(True)
    if mur.SolidOrientation == rg.BrepSolidOrientation.Inward:
        mur.Flip()
    gdl_mur.mur_solide = mur_simule
    b = C.deplacer(F.prete(e["forme"], *e["taille"]), 0.4, 0.9)
    crv = rg.PolyCurve()
    for q in b:
        if q.droit and not R:
            crv.Append(rg.LineCurve(x(sens * q.pts[0][0]) + rg.Vector3d(0, 0, q.pts[0][1]), x(sens * q.pts[1][0]) + rg.Vector3d(0, 0, q.pts[1][1])))
            continue
        P = q.pts if not q.droit else [(q.pts[0][0] + (q.pts[1][0] - q.pts[0][0]) * i / 40.0, q.pts[0][1] + (q.pts[1][1] - q.pts[0][1]) * i / 40.0) for i in range(41)]
        L = [x(sens * p[0]) + rg.Vector3d(0, 0, p[1]) for p in P]
        def tg(p, t):
            h = 1e-5
            v = (x(sens * (p[0] + h * t[0])) - x(sens * (p[0] - h * t[0]))) / (2 * h)
            return rg.Vector3d(v.X, v.Y, t[1])
        crv.Append(rg.Curve.CreateInterpolatedCurve(L, 3, rg.CurveKnotStyle.Chord, tg(P[0], q.tan[0]), tg(P[-1], q.tan[-1])))
    crv.MakeClosed(1e-5)
    face = mur.Faces[0]                        # la façade ; le choix de la face (face_sous) ne se vérifie que dans Rhino
    lu, p, nn = G.lire_courbe(sc.doc, crv, mur, face, False)
    A, B = C.points(C.orienter(C.decoder(lu["contour"]))), C.points(C.deplacer(b, -0.4, -0.9))
    att = x(sens * 0.4)
    return {"ecart": 1000 * max(C.distance(q, B) for q in A), "retour": 1000 * max(C.distance(q, A) for q in B), "pointes": len(C.pointes(C.decoder(lu["contour"]))),
            "attendues": len(C.pointes(b)), "guide": lu["guide"][:14], "origine": 1000 * n(p.DistanceTo(rg.Point3d(att.X, att.Y, 0.9))), "mur": lu["mur"]}


def face_plane(brep, crv):
    """gdl_fenetre_courbe.face_sous pour un mur droit : BrepFace.ClosestPoint rend toujours zéro hors de Rhino."""
    L = []
    for _i, f in G._faces(brep):
        ok, plan = f.TryGetPlane(1e-6)
        L.append((max(abs(n(plan.DistanceTo(p))) for p in G._echantillons(crv, 16)), _i, f))
    e, _i, f = min(L, key=lambda q: q[:2])
    return e, f


def suivre(unite, k):
    """Une courbe posée sur un mur, puis changée : le bloc est-il refait à la bonne place ? Le mur n'est pas percé, faute de booléens."""
    global EPAISSEUR
    import gdl_lien
    import gdl_menuiserie
    EPAISSEUR = 0.3 * k
    sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
    doc.ModelUnitSystem, doc.ModelAbsoluteTolerance = unite, 0.0001 * k
    vrais, gdl_mur.mur_solide, G.face_sous = (gdl_mur.mur_solide, G.face_sous), \
        lambda b, p: (p, rg.Vector3d(0, -1, 0), EPAISSEUR), face_plane
    try:
        mur = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(4 * k, 0.3 * k, 2.8 * k))).ToBrep())
        plan = lambda x: rg.Plane(rg.Point3d(x * k, 0, 1.5 * k), rg.Vector3d(0, -1, 0))
        cid = doc.Objects.AddCurve(rg.Circle(plan(2.0), 0.5 * k).ToNurbsCurve())
        oid = G.poser_sur_courbe(doc, cid, {}, [mur])

        def lu():
            L = gdl_menuiserie._MOI.fenetres(doc)
            r, x = G.reglages(L[0]), L[0].InstanceXform
            return [len(L), r["l"], r["h"], r["mur"], n(x.M03) / k, n(x.M13) / k, n(x.M23) / k]
        avant = lu()
        axes = [plan(2.2).XAxis, plan(2.2).YAxis]
        a, b = (0.4, 0.6) if abs(axes[1].Z) > 0.5 else (0.6, 0.4)
        doc.Objects.Replace(cid, rg.Ellipse(plan(2.2), a * k, b * k).ToNurbsCurve())
        r = gdl_lien.mettre_a_jour(doc, None, False)
        return {"avant": avant, "apres": lu(), "refaits": r["regeneres"], "refus": r["refus"]}
    finally:
        gdl_mur.mur_solide, G.face_sous = vrais


with io.open(ENTREES, encoding="utf-8") as f:
    E = json.loads(f.read())
out = {"fenetres": [], "relues": []}
for e in E["fenetres"]:
    reg = G.normaliser(e["reglages"])
    s = {"nom": e["nom"]}
    try:
        axes = []
        P = G.pieces(reg, axes)
        r = G.calcul(reg)
        s["axes"] = [len(axes) == len(P), sum(1 for q, a in zip(P, axes) if a is None and tuple(q[1]) in [m[2] for m in G.FI.BOIS])]
        s["pieces"] = [{"role": q[2], "couleur": list(q[1]), "bon": bool(q[0].IsValid and q[0].IsSolid), "faces": q[0].Faces.Count, "envers": envers(q[0], q[2])} for q in P]
        s["attendues"] = len(r["pieces"]) + len(r["bavette"]) + len(r["barres"])
        s["cadre"] = ecart_cadre(reg)
        t = G.trou(reg, 1.0, -0.9)
        s["trou"] = [bool(b.IsValid and b.IsSolid) for b in t]
        q = t[0].GetBoundingBox(True) if t else None
        s["boite_trou"] = [n(v) for v in (q.Min.X, q.Min.Y, q.Min.Z, q.Max.X, q.Max.Y, q.Max.Z)] if t else []
        s["solution"], s["constats"] = r["fenetre"]["solution"], r["fenetre"]["notes"] + r["constats"]
        s["raisons"] = [[q["cle"], q["retenu"], q["raison"]] for q in r["fenetre"]["compartiments"]]
        if e.get("image"):
            for q, d in zip(P, s["pieces"]):
                d["maillage"] = maillage(q[0])
            s["trou_maillage"] = [maillage(b) for b in t]
    except W.Refus as ex:
        s["refus"] = u"%s" % ex
    out["fenetres"].append(s)
for e in E["relues"]:
    out["relues"].append(relire(e))
if E.get("suivi"):
    out["suivi"] = [suivre(Rhino.UnitSystem.Meters, 1.0), suivre(Rhino.UnitSystem.Millimeters, 1000.0)]
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"" + json.dumps(out, ensure_ascii=False))
