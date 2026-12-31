# -*- coding: utf-8 -*-
"""Tapis posés avec le vrai RhinoCommon et IronPython, sans ouvrir Rhino. Lancé par tools/test_tapis_pose.py.

    python3 -B tools/hors_rhino.py tools/hors_rhino/tapis.py <dossier du code> <sortie.json>"""
from __future__ import division, print_function
import io
import json
import math
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto
import Rhino
import System
CODE, SORTIE = sys.argv[1:3]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem, doc.ModelAbsoluteTolerance = Rhino.UnitSystem.Centimeters, 0.01      # des centimètres : l'unité d'un dessin d'agence
import Rhino.Geometry as rg
import gdl_lien
import gdl_tapis as T
import gdl_tapis_ensemble as G

K = 100.0
fautes, faits = [], []
pl = lambda x, y, z=0.0: rg.Plane(rg.Point3d(x * K, y * K, z * K), rg.Vector3d.ZAxis)


def verifier(ok, quoi):
    if not ok:
        fautes.append(quoi)


def pieces(oid):
    return list(doc.Objects.FindId(oid).InstanceDefinition.GetObjects())


def saines(oid, quoi):
    for p in pieces(oid):
        g = p.Geometry
        verifier(g.IsValid, quoi + " : maillage refusé par Rhino, " + p.Attributes.Name + ("" if g.IsValid else u" : %s" % str(g.IsValidWithLog()[1])[:200]))
        verifier(not g.Vertices.UseDoublePrecisionVertices, quoi + " : sommets en double, fichier deux fois plus lourd")
        verifier(p.Attributes.MaterialIndex >= 0, quoi + " : sans matière, " + p.Attributes.Name)
        verifier(g.TextureCoordinates.Count == g.Vertices.Count and g.Normals.Count == g.Vertices.Count, quoi + " : image ou normales incomplètes")


def haut(oid):
    return max(p.Geometry.GetBoundingBox(True).Max.Z for p in pieces(oid) if p.Attributes.Name == "Tapis") / K * 1000


def etat():
    return sorted([str(o.Id), o.InstanceDefinition.Name, [round(float(o.InstanceXform[i, j]), 3) for i in range(3) for j in range(4)],
                   o.Attributes.GetUserString(T.APPUI) or "", o.Attributes.GetUserString("GDL_PARAMS")] for o in doc.Objects if hasattr(o, "InstanceXform"))


def touche(f):
    f()
    if doc.CurrentUndoRecordSerialNumber:      # hors d'une commande, Rhino laisse ouvert le pas qu'il vient d'annuler
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)


def geste(nom, f):
    """Un pas d'annulation : un retour rend tout l'état d'avant, un rétablissement tout l'état d'après."""
    avant = etat()
    r = doc.BeginUndoRecord(nom)
    try:
        out = f()
    finally:
        doc.EndUndoRecord(r)
    apres = etat()
    verifier(avant != apres, nom + " : rien n'a changé")
    touche(doc.Undo)
    verifier(etat() == avant, nom + " : un Ctrl+Z ne remet pas tout")
    touche(doc.Redo)
    verifier(etat() == apres, nom + " : un Ctrl+Y ne refait pas tout")
    faits.append(nom)
    return out


def essai():
    r = lambda m, **k: T.reglages(m, **dict({"format": "libre"}, **k))
    ids = [geste("poser un tapis", lambda: T.placer(doc, r("rayures", largeur=2.0, longueur=3.0, ordre=1), pl(0, 0)))]
    v = r("berbere_signes", largeur=1.4, longueur=2.0, poil_densite=30)
    v["ordre"] = T.au_dessus(doc, v, pl(0.7, 0.3))
    verifier(v["ordre"] == 2, "le deuxième tapis n'est pas au-dessus")
    ids.append(geste("poser un tapis à poils dessus", lambda: T.placer(doc, v, pl(0.7, 0.3))))
    v = r("turkmene", largeur=1.2, longueur=1.7)
    v["ordre"] = T.au_dessus(doc, v, pl(0.9, -0.4))
    ids.append(geste("poser le troisième, le deuxième se couche", lambda: T.placer(doc, v, pl(0.9, -0.4))))
    for i in ids:
        saines(i, "pile")
    h = [haut(i) for i in ids]
    verifier(h[0] < h[1] < h[2], "les épaisseurs ne s'additionnent pas : %s" % h)
    verifier(T.remettre(doc) == 0, "pile à jour, et pourtant refaite")
    # un sol plus haut, juste au-dessus : autre pile
    e = T.placer(doc, r("uni", largeur=1.0, longueur=1.0), pl(0, 0, 0.5))
    verifier(T.remettre(doc) == 0 and haut(e) < 20, "un tapis de l'étage compte dans la pile du dessous")
    geste("retirer le tapis du dessous", lambda: (doc.Objects.Delete(ids[0], True), T.remettre(doc)))
    verifier(haut(ids[1]) < h[1] - 3, "le deuxième ne redescend pas")
    # modifier : même place, même identifiant
    o = doc.Objects.FindId(ids[2])
    new = geste("changer de modèle", lambda: T.placer(doc, dict(T.lire(o), modele="kilim_bandes", forme="ovale"), T.plan_de(o), o))
    verifier(T.lire(doc.Objects.FindId(new))["modele"] == "kilim_bandes", "le modèle n'a pas changé")
    # suivre sa courbe
    P = [rg.Point3d(x * K, y * K, 0) for x, y in ((8, 0), (11, 0), (11, 1.2), (9.5, 1.2), (9.5, 2.5), (8, 2.5), (8, 0))]
    c = doc.Objects.AddPolyline(P)
    plan, q = T.contour_de(doc.Objects.FindId(c).Geometry, doc)
    verifier(q["forme"] == "courbe" and abs(q["largeur"] - 3) < 1e-6 and abs(q["longueur"] - 2.5) < 1e-6, "contour en L mal lu : %s" % q)
    import Rhino.DocObjects as rdo
    a = rdo.ObjectAttributes()
    gdl_lien.lier(doc, a, c)
    t = T.placer(doc, r("deco_eventails", franges="tous", **q), plan, None, a)
    saines(t, "contour en L")
    P2 = [rg.Point3d(p.X + (100 if p.X > 1000 else 0), p.Y, 0) for p in P]
    doc.Objects.Replace(c, rg.PolylineCurve(P2))
    res = geste("suivre sa courbe", lambda: gdl_lien.mettre_a_jour(doc))
    o = [x for x in T.tapis_poses(doc) if x.Attributes.GetUserString(gdl_lien.CLE_COURBE)][0]
    verifier(res["regeneres"] == 1 and abs(T.lire(o)["largeur"] - 4) < 1e-6, "le tapis ne suit pas sa courbe : %s" % res)
    for quoi, crv in (("ouverte", rg.LineCurve(P[0], P[1])), ("debout", rg.Circle(rg.Plane.WorldZX, 100).ToNurbsCurve()), ("minuscule", rg.Circle(5).ToNurbsCurve())):
        verifier(T.refus(crv, doc), "courbe %s acceptée" % quoi)
    for quoi, crv, f in (("cercle", rg.Circle(100).ToNurbsCurve(), "ovale"), ("rectangle tourné", None, "rectangle")):
        if crv is None:
            crv = rg.Rectangle3d(rg.Plane.WorldXY, 200, 300).ToNurbsCurve()
            crv.Rotate(0.4, rg.Vector3d.ZAxis, rg.Point3d.Origin)
        x, q = T.contour_de(crv, doc)
        verifier(x is not None and q["forme"] == f, "%s non reconnu : %s" % (quoi, q))
        if f == "rectangle":
            verifier(abs(q["largeur"] - 2) < 1e-6 and abs(q["longueur"] - 3) < 1e-6 and abs(x.XAxis * rg.Vector3d.ZAxis) < 1e-9, "rectangle tourné : %s" % q)
    # motif réglable : tailles dans l'unité du dessin, dessin net, une pièce de poils par laine
    v = r("damier", largeur=2.0, longueur=3.0)
    verifier(v["largeurs"] == "25" and T.dessin(T.calcul(v)).cases.count(bytearray([0])) > 0, "damier : largeurs « %s » en centimètres" % v.get("largeurs"))
    D = T.dessin(T.calcul(v))
    n = sum(1 for i in range(1, D.nx) if D.cases[D.nx * (D.ny // 24) + i] != D.cases[D.nx * (D.ny // 24) + i - 1])
    verifier(n == 7, "damier de 25 cm sur 2 m : %d changements de couleur" % n)
    i = geste("damier à poils", lambda: T.placer(doc, dict(v, poil="brins", poil_hauteur=0.015, poil_densite=30, bord="galon"), pl(12, -5)))
    saines(i, "damier à poils")
    teintes = set(o.Attributes.ObjectColor.ToArgb() for o in doc.Objects.FindId(i).InstanceDefinition.GetObjects() if o.Attributes.Name == "Poils")
    verifier(len(teintes) == 2, "damier à poils : %d couleurs" % len(teintes))
    # surfaces : plane avec trou, ondulée, face d'un volume, et ce qui est refusé
    def bord(P):
        return rg.PolylineCurve([rg.Point3d(x * K, y * K, 0) for x, y in P])
    trou = rg.Circle(rg.Plane(rg.Point3d(1.0 * K, 1.0 * K, 0), rg.Vector3d.ZAxis), 0.4 * K).ToNurbsCurve()
    plane = rg.Brep.CreateTrimmedPlane(rg.Plane.WorldXY, bord([(0, 0), (3, 0), (3, 2), (0, 2), (0, 0)]))
    verifier(plane.Loops.AddPlanarFaceLoop(0, rg.BrepLoopType.Inner, [trou]) is not None and plane.Faces[0].Loops.Count == 2, "la surface d'essai n'a pas son trou")
    plan, q = T.lire_entree(plane, doc)
    verifier(q["forme"] == "courbe" and len(q["trous"]) == 1 and abs(T.PL.aire(q["points"]) - 6) < 1e-3 and q["relief"] is None, "surface trouée mal lue : %s" % q)
    def onde(a, pas=0.6):
        return rg.NurbsSurface.CreateFromPoints([rg.Point3d(x * pas * K, y * pas * K, a * K * math.sin(x * 1.3) * math.cos(y * 0.9)) for x in range(6) for y in range(6)], 6, 6, 3, 3)
    plan, q = T.lire_entree(onde(0.06), doc)
    verifier(plan is not None and q["relief"], "surface qui ondule refusée : %s" % q)
    dalle = rg.Box(rg.Plane.WorldXY, rg.Interval(0, 200), rg.Interval(0, 300), rg.Interval(0, 20)).ToBrep()
    dessus = [f.FaceIndex for f in dalle.Faces if f.PointAt(f.Domain(0).Mid, f.Domain(1).Mid).Z > 19][0]
    cote = [f.FaceIndex for f in dalle.Faces if 1 < f.PointAt(f.Domain(0).Mid, f.Domain(1).Mid).Z < 19][0]
    verifier(T.refus(dalle, doc) and T.refus(dalle, doc, dessus) is None and T.refus(dalle, doc, cote), "faces d'une dalle : %s, %s, %s" % (T.refus(dalle, doc), T.refus(dalle, doc, dessus), T.refus(dalle, doc, cote)))
    verifier(T.refus(onde(0.5), doc) and T.refus(rg.Sphere(rg.Point3d.Origin, 100).ToBrep(), doc), "surface trop pliée acceptée")
    x, q = T.lire_entree(dalle, doc, dessus)
    verifier(q["forme"] == "rectangle" and abs(x.Origin.Z - 20) < 1e-6, "dessus d'une dalle : %s" % q)
    import curiosity
    for nom, g, face, kw in (("surface trouée", plane, None, {}), ("surface qui ondule", onde(0.06).ToBrep(), None, {}), ("dessus d'une dalle", dalle, dessus, {"face": dessus})):
        c = doc.Objects.AddBrep(g)
        i = geste("tapis sur " + nom, lambda: curiosity.poser("tapis:chevrons", c, **kw))[0]
        i = i if isinstance(i, System.Guid) else System.Guid(str(i))
        saines(i, nom)
        o = doc.Objects.FindId(i)
        verifier(gdl_lien.face(o) == face and gdl_lien.etat(doc, o, o.Attributes.GetUserString(gdl_lien.CLE_COURBE))[0] == "ok", nom + " : lien %s, %s" % (o.Attributes.GetUserString(gdl_lien.CLE_COURBE), gdl_lien.etat(doc, o, o.Attributes.GetUserString(gdl_lien.CLE_COURBE))[0]))
        g2 = g.DuplicateBrep()
        g2.Transform(rg.Transform.Scale(rg.Plane.WorldXY, 1.2, 1.0, 1.0))
        doc.Objects.Replace(c, g2)
        t = T.lire(o)["largeur"]
        res = geste("suivre " + nom, lambda: gdl_lien.mettre_a_jour(doc))
        o = [x for x in T.tapis_poses(doc) if (x.Attributes.GetUserString(gdl_lien.CLE_COURBE) or "").startswith(str(c))][0]
        verifier(res["regeneres"] == 1 and abs(T.lire(o)["largeur"] / t - 1.2) < 0.02, "%s : le tapis ne suit pas, %s, %.3f puis %.3f" % (nom, res, t, T.lire(o)["largeur"]))
    # assemblages : un objet, puis séparés
    for m in G.ORDRE:
        v = G.reglages(m, poils="ras")
        i = geste("assembler " + m, lambda: G.poser(doc, v, pl(20, 0)))
        saines(i[0], m)
    n = len(T.tapis_poses(doc))
    o = doc.Objects.FindId(i[0])
    L = geste("séparer l'assemblage", lambda: G.poser(doc, dict(v, separes=1), T.plan_de(o), o))
    verifier(len(T.tapis_poses(doc)) == n + len(L) and len(L) > 2 and doc.Objects.FindId(i[0]) is None, "assemblage mal séparé")
    verifier(T.remettre(doc) == 0, "tapis séparés aussitôt refaits")
    # pilotage par script : poser, lire, modifier, à la même place
    import curiosity
    a = curiosity.poser("tapis:rayures", rg.Point3d(4000, 0, 0))
    place = T.plan_de(curiosity._objet(a[0])).Origin
    a = curiosity.modifier(a[0], franges="tous", largeur=1.5)
    q = curiosity.lire(a[0])
    verifier(q["outil"] == "tapis" and q["variante"] == "rayures" and q["reglages"]["franges"] == "tous" and abs(q["reglages"]["largeur"] - 1.5) < 1e-9, "tapis mal modifié par script")
    verifier(T.plan_de(curiosity._objet(a[0])).Origin.DistanceTo(place) < 1e-6, "tapis déplacé par la modification")
    a = curiosity.poser("tapis-superposes:kilims", rg.Point3d(5000, 0, 0), poils="ras")
    a = curiosity.modifier(a[0], nombre=2, disposition="pile")
    q = curiosity.lire(a[0])
    verifier(q["outil"] == "tapis-superposes" and q["reglages"]["nombre"] == 2 and q["reglages"]["disposition"] == "pile", "assemblage mal modifié par script")
    faits.append("poser et modifier par script")
    # aperçu de la fenêtre : léger
    for m, b in [(x, T.build(T.reglages(x))) for x in ("berbere_losanges", "persan_medaillon")] + [("ensemble", G.build(G.reglages("berberes")))]:
        f = sum(g.Faces.Count for g, _c, _n in b)
        verifier(0 < f < 90000, "aperçu %s : %d faces" % (m, f))


t0 = time.time()
try:
    essai()
except Exception:
    fautes.append(traceback.format_exc())
t = json.dumps({"fautes": [u"%s" % x for x in fautes], "faits": faits, "secondes": round(time.time() - t0, 1)}, ensure_ascii=False)
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"%s" % t)
