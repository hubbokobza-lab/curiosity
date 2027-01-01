# -*- coding: utf-8 -*-
"""Portes construites, posées, suivies et annulées par le vrai gdl_porte avec le vrai RhinoCommon, sans ouvrir Rhino.

    python3 -B tools/hors_rhino.py tools/hors_rhino/porte.py <dossier du code> <sortie.json> volumes|gestes

Lancé par tools/test_porte_pose.py. « volumes » : chaque pièce est un solide fermé, valide et à l'endroit. « gestes » : poser, modifier, déplacer,
copier, supprimer, changer la courbe ; pour chacun, un Ctrl+Z et un Ctrl+Y. Les booléens manquent hors de Rhino : le percement est imité, le
mur note seulement où sont ses portes. Le vrai trou se voit dans Rhino (tools/rhino_essai_porte.py)."""
from __future__ import division, print_function
import io
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto
import Rhino
CODE, SORTIE, QUOI = sys.argv[1:4]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem, doc.ModelAbsoluteTolerance = Rhino.UnitSystem.Meters, 0.0001
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_mur
import gdl_mur_hote as HO
import gdl_fenetre_courbe as FC
import gdl_menuiserie as A
import gdl_porte as G
import gdl_lien
import fenetre_contour as C
import fenetre_mur as M
import porte_plan as P

n = lambda v: round(float(str(v)), 4)
fautes, faits = [], []

CAS = [("battante", {}), ("tirée, droite", {"mouvement": "tire", "main": "droite", "angle": 90.0}), ("panneaux", {"decor": "panneaux", "rangs": 3, "colonnes": 2, "poignee": "bouton"}),
       ("vitrée cintrée", {"decor": "vitre", "rangs": 4, "colonnes": 2, "forme": "cintre"}), ("panneaux en anse", {"decor": "panneaux", "forme": "anse", "angle": 45.0}),
       ("mi-vitrée", {"decor": "mivitre", "poignee": "tirage"}), ("persiennée", {"decor": "persienne"}),
       ("d'entrée", {"usage": "entree", "ep": 0.056, "seuil": True, "bati": 0.06, "mur": 0.35, "imposte": 0.5, "lateral": "deux"}),
       ("double", {"type": "double", "angle": 90.0, "ouvre2": True}), ("double inégale", {"type": "double", "egaux": False, "decor": "panneaux"}),
       ("applique", {"type": "applique", "course": 50.0}), ("applique, rail vu", {"type": "applique", "rail": "derriere", "cache": False, "decor": "panneaux", "poignee": "tirage"}),
       ("galandage", {"type": "galandage", "mur": 0.12, "course": 100.0}), ("passage", {"type": "passage"}), ("passage cintré", {"type": "passage", "forme": "cintre", "mur": 0.4}),
       ("mur courbe", {"guide": "arc 5", "mur": 0.2}), ("mur courbe, cintrée", {"guide": "arc 6", "mur": 0.25, "forme": "cintre", "decor": "panneaux"}), ("cuvette", {"poignee": "cuvette"})]


def envers(b):
    """None si aucune face plane n'est au bord de la boîte, sinon vrai quand l'une d'elles regarde vers le dedans. Le maillage ne sert pas :
    hors de Rhino, le mailleur oriente mal les bouts d'une extrusion."""
    bb, vu = b.GetBoundingBox(True), None
    for i in range(b.Faces.Count):
        f = b.Faces[i]
        q, d = f.PointAt(f.Domain(0).Mid, f.Domain(1).Mid), FC._normale(b, i)
        for axe in "XYZ":
            c = n(getattr(d, axe))
            for bord, s in ((bb.Max, 1), (bb.Min, -1)):
                if abs(c) > 0.999 and abs(n(getattr(q, axe)) - n(getattr(bord, axe))) < 2e-4:
                    vu = vu or c * s < 0
    return vu


def volumes():
    total = mesures = 0
    for nom, v in CAS:
        reg = G.normaliser(dict(v))
        r = G.calcul(reg)
        L = G.pieces(reg)
        vols = [q for q in L if q[2] != "plan"]
        if len(vols) != len(r["pieces"]):
            fautes.append(u"%s : %d pièces calculées, %d construites" % (nom, len(r["pieces"]), len(vols)))
        for b, _rgb, role in vols:
            total += 1
            if not b.IsValid or not b.IsSolid:
                fautes.append(u"%s : %s %s" % (nom, role, "invalide" if not b.IsValid else "ouvert"))
                continue
            w = envers(b)
            if w is not None:
                mesures += 1
                if w:
                    fautes.append(u"%s : %s à l'envers" % (nom, role))
        for t in G.trou(reg, 1.0, 0.0):
            total += 1
            if not t.IsValid or not t.IsSolid:
                fautes.append(u"%s : trou invalide ou ouvert" % nom)
            if n(t.GetBoundingBox(True).Min.Z) > -0.01:
                fautes.append(u"%s : le trou ne descend pas sous le pied du mur" % nom)
        faits.append(nom)
    # le vantail construit est bien là où le calcul le met
    for v in ({"angle": 90.0}, {"angle": 60.0, "main": "droite", "mouvement": "tire"}, {"type": "applique", "course": 100.0}):
        reg = G.normaliser(v)
        r = G.calcul(reg)
        bb = rg.BoundingBox.Empty
        for b, _c, role in G.pieces(reg):
            if role == "vantail":
                bb.Union(b.GetBoundingBox(True))
        w = r["vantaux"][0]
        X = [P.deplacer(r["mouvements"][0], (x, y, z)) for x, z in C.points(w["contour"]) for y in (w["y0"], w["y1"])]
        for lu, voulu in ((bb.Min.X, min(q[0] for q in X)), (bb.Max.X, max(q[0] for q in X)), (bb.Min.Y, min(q[1] for q in X)), (bb.Max.Y, max(q[1] for q in X)), (bb.Min.Z, min(q[2] for q in X))):
            if abs(n(lu) - voulu) > 2e-4:
                fautes.append(u"%s : vantail à %.4f au lieu de %.4f" % (v, n(lu), voulu))
    # un bloc du dessin : mis à la taille du vantail ; une poignée garde la sienne
    for nom, bb in (("porte essai", rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(2, 0.3, 5))), ("poignee essai", rg.BoundingBox(rg.Point3d(-0.1, -0.05, -0.01), rg.Point3d(0.02, 0, 0.01)))):
        doc.InstanceDefinitions.Add(nom, "", rg.Point3d.Origin, [rg.Box(bb).ToBrep()], [rdo.ObjectAttributes()])
    for v in ({}, {"mouvement": "tire", "main": "droite"}):
        reg = G.normaliser(dict(v, decor="bloc", bloc_vantail="bloc:porte essai", poignee="bloc", bloc_poignee="bloc:poignee essai"))
        r = G.calcul(reg)
        L = [q for q in G.pieces(reg) if isinstance(q[0], rg.InstanceReferenceGeometry)]
        if len(L) != 3:
            fautes.append(u"blocs : %d posés au lieu de 3" % len(L))
        for g, _c, role in L:
            d = doc.InstanceDefinitions.FindId(g.ParentIdefId)
            b = d.GetObjects()[0].Geometry.Duplicate()
            b.Transform(g.Xform)
            b = b.GetBoundingBox(True)
            w, e = r["vantaux"][0], C.boite(r["vantaux"][0]["contour"])
            if role == "vantail":
                for lu, voulu in ((b.Min.X, e[0]), (b.Max.X, e[2]), (b.Min.Z, e[1]), (b.Max.Z, e[3]), (b.Min.Y, min(w["y0"], w["y1"])), (b.Max.Y, max(w["y0"], w["y1"]))):
                    if abs(n(lu) - voulu) > 2e-4:
                        fautes.append(u"bloc vantail : %.4f au lieu de %.4f" % (n(lu), voulu))
            else:                                       # posée sur le parement, sans entrer dans le vantail, la prise vers les paumelles
                y0, y1 = sorted((w["y0"], w["y1"]))
                if n(b.Min.Y) < y1 - 2e-4 and n(b.Max.Y) > y0 + 2e-4:
                    fautes.append(u"bloc poignée dans le vantail")
                axe = (w["contour"] and (e[0] if w["s"] < 0 else e[2])) - w["s"] * P.ENTRAXE
                if (n(b.Center.X) - axe) * w["s"] > 0:
                    fautes.append(u"bloc poignée tournée vers la rive libre (%s)" % v)
    faits.append("blocs")
    return {"pieces": total, "orientees": mesures}


# ----------------------------------------------------------------------------
# Gestes (voir tools/hors_rhino/fenetre_annuler.py)
# ----------------------------------------------------------------------------
E = 0.1
MUR_BREP = rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(20, E, 3))).ToBrep()


def face_plane(brep, crv):
    L = []
    for i, f in FC._faces(brep):
        ok, plan = f.TryGetPlane(1e-6)
        L.append((max(abs(n(plan.DistanceTo(p))) for p in FC._echantillons(crv, 16)), i, f))
    e, i, f = min(L, key=lambda q: q[:2])
    return e, f


class Mur(object):
    def IsPointInside(self, p, tol, strict):
        return 0 <= n(p.X) <= 20 and 0 <= n(p.Y) <= E and 0 <= n(p.Z) <= 3

    def GetBoundingBox(self, exact):
        return MUR_BREP.GetBoundingBox(exact)


def percer(d, outil, dire=None):
    L = sorted([n(o.InstanceXform[i, 3]) for i in range(3)] + [o.InstanceDefinition.Name[-8:]] for o in outil.fenetres(d))
    m, t = d.Objects.FindId(MUR), json.dumps(L)
    if m.Attributes.GetUserString(HO.CLE) != t:
        d.Objects.Replace(MUR, m.Geometry.Duplicate())
        a = d.Objects.FindId(MUR).Attributes.Duplicate()
        a.SetUserString(HO.CLE, t)
        d.Objects.ModifyAttributes(MUR, a, True)
    return {}


V = lambda: sc.sticky[A.VEILLE]


def etat():
    out = []
    for o in doc.Objects.GetObjectList(rdo.ObjectEnumeratorSettings()):
        a = o.Attributes
        if o.ObjectType == rdo.ObjectType.InstanceReference:
            out.append(["porte", str(o.Id), [n(o.InstanceXform[i, j]) for i in range(3) for j in range(4)], o.InstanceDefinition.Name, a.GetUserString(gdl_lien.CLE_COURBE), a.GetUserString(FC.POSE)])
        elif o.ObjectType == rdo.ObjectType.Curve:
            out.append(["courbe", str(o.Id), gdl_lien.empreinte(o.Geometry)])
        else:
            out.append(["mur", str(o.Id), a.GetUserString(HO.CLE)])
    return sorted(out, key=lambda q: [str(x) for x in q])


def geste(f, enregistre):
    r = doc.BeginUndoRecord("geste") if enregistre else 0
    avant = etat()
    f()
    if r:
        apres = etat()
        for e in apres:
            if e not in avant:
                V().noter(doc.Objects.FindId(gdl_lien._guid(e[1])), doc)
        if set(e[1] for e in avant if e[0] != "courbe") - set(e[1] for e in apres):
            V().signaler(doc, int(r))
        doc.EndUndoRecord(r)
    V().faire()
    V().faire()


def touche(f):
    f()
    if doc.CurrentUndoRecordSerialNumber:
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)
    V().faire()
    V().faire()


def essai(nom, f, verifier, enregistre=True):
    avant = etat()
    geste(f, enregistre)
    apres = etat()
    if avant == apres:
        fautes.append(u"%s : rien n'a changé" % nom)
    if not verifier():
        fautes.append(u"%s : résultat faux" % nom)
    if FC.a_suivre(doc):
        fautes.append(u"%s : porte et courbe en désaccord" % nom)
    for tour in (1, 2):
        touche(doc.Undo)
        if etat() != avant:
            fautes.append(u"%s : un Ctrl+Z ne suffit pas (tour %d)" % (nom, tour))
        touche(doc.Redo)
        if etat() != apres:
            fautes.append(u"%s : un Ctrl+Y ne suffit pas (tour %d)" % (nom, tour))
    faits.append(nom)


def portes():
    return [o for o in doc.Objects.GetObjectList(rdo.ObjectEnumeratorSettings()) if G.est_porte(o)]


def rect(x0, x1, h, z0=0.0):
    L = [rg.Point3d(x, 0, z) for x, z in ((x0, z0), (x1, z0), (x1, h), (x0, h), (x0, z0))]
    return rg.PolylineCurve(L)


def refuse(nom, f, mot):
    try:
        f()
        fautes.append(u"%s : accepté" % nom)
    except G.Refus as ex:
        if mot not in u"%s" % ex:
            fautes.append(u"%s : raison inattendue, %s" % (nom, ex))
    faits.append(nom)


def gestes():
    global MUR
    gdl_mur.mur_solide = lambda b, p: (p, rg.Vector3d(0, -1, 0), E)
    FC.face_sous, HO.mettre_a_jour = face_plane, percer
    G._projeter = lambda face, pt: rg.Point3d(pt.X, 0, pt.Z)
    FC._mur_de = lambda d, o: Mur()
    vrai = G._dans_le_mur
    G._dans_le_mur = lambda brep, *a, **k: vrai(Mur(), *a, **k)
    MUR = doc.Objects.AddBrep(MUR_BREP)
    A.veiller()
    etat_ = {}
    reg = lambda i: G.reglages(doc.Objects.FindId(i))

    def poser():
        etat_["a"] = G.poser_au_point(doc, {"type": "battante"}, MUR, rg.Point3d(3, 0, 0))
    pose = lambda: len(portes()) == 1 and abs(n(portes()[0].InstanceXform[0, 3]) - 3) < 1e-6 and abs(n(portes()[0].InstanceXform[2, 3])) < 1e-6 and reg(etat_["a"])["mur"] == E
    essai("poser au point", poser, pose, False)

    def changer():
        G.appliquer(doc, etat_["a"], reg(etat_["a"]), dict(reg(etat_["a"]), vantail=0.93, mouvement="tire", decor="panneaux"))
    essai("modifier", changer, lambda: doc.Objects.FindId(etat_["a"]) is not None and reg(etat_["a"])["vantail"] == 0.93 and reg(etat_["a"])["mouvement"] == "tire", False)
    essai("changer de type", lambda: G.appliquer(doc, etat_["a"], reg(etat_["a"]), dict(reg(etat_["a"]), type="applique")), lambda: reg(etat_["a"])["type"] == "applique", False)
    essai(u"déplacer", lambda: doc.Objects.Transform(etat_["a"], rg.Transform.Translation(4, 0, 0), True), lambda: abs(n(portes()[0].InstanceXform[0, 3]) - 7) < 1e-6)
    essai("copier", lambda: doc.Objects.Transform(etat_["a"], rg.Transform.Translation(3, 0, 0), False), lambda: len(portes()) == 2)
    essai("supprimer", lambda: doc.Objects.Delete(etat_["a"], True), lambda: len(portes()) == 1)
    c = doc.Objects.AddCurve(rect(13.0, 14.0, 2.2))

    def sur_courbe():
        etat_["b"] = G.poser_sur_courbe(doc, c, {"type": "battante"})
    essai("poser sur une courbe", sur_courbe, lambda: abs(reg(etat_["b"])["l"] - 1.0) < 1e-4 and abs(reg(etat_["b"])["h"] - 2.2) < 1e-4, False)
    essai(u"courbe changée", lambda: doc.Objects.Replace(c, rect(13.0, 14.3, 2.3)), lambda: abs(reg(etat_["b"])["l"] - 1.3) < 1e-4 and abs(reg(etat_["b"])["h"] - 2.3) < 1e-4)
    essai(u"courbe déplacée", lambda: doc.Objects.Transform(c, rg.Transform.Translation(1, 0, 0), True), lambda: abs(n(doc.Objects.FindId(etat_["b"]).InstanceXform[0, 3]) - 14.65) < 1e-4)
    essai("options, courbe gardée", lambda: G.appliquer(doc, etat_["b"], reg(etat_["b"]), dict(reg(etat_["b"]), decor="vitre")), lambda: reg(etat_["b"])["decor"] == "vitre" and reg(etat_["b"])["forme"] == M.COURBE, False)
    d = doc.Objects.AddCurve(rect(1.0, 2.0, 2.2, 0.15))
    oid = G.poser_sur_courbe(doc, d, {})
    if abs(reg(oid)["h"] - 2.2) > 1e-4:
        fautes.append(u"courbe à 15 cm du sol : porte de %.3f m" % reg(oid)["h"])
    d = doc.Objects.AddCurve(rect(1.0, 2.0, 2.2, 0.9))
    refuse("courbe haute", lambda: G.poser_sur_courbe(doc, d, {}), u"pied du mur")
    refuse("bout de mur", lambda: G.poser_au_point(doc, {}, MUR, rg.Point3d(0.2, 0, 0)), u"sort du mur")
    refuse("galandage sans place", lambda: G.poser_au_point(doc, {"type": "galandage"}, MUR, rg.Point3d(0.7, 0, 0)), u"")
    return {}


res = {}
try:
    res = {"volumes": volumes, "gestes": gestes}[QUOI]()
except Exception:
    fautes.append(traceback.format_exc()[-1800:])
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(json.dumps(dict(res, faits=faits, fautes=[u"%s" % x for x in fautes]), ensure_ascii=False) + u"")
