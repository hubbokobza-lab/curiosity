# -*- coding: utf-8 -*-
"""Moulure, corniche, table et cadre suivent leur courbe, avec la vraie annulation de Rhino, sans ouvrir Rhino.

    python3 -B tools/hors_rhino.py tools/hors_rhino/suivi_courbe.py <dossier du code>

Lancé par tools/test_suivi_courbe.py. Les événements d'objets ne partent pas dans un document sans fenêtre : l'essai fait lui-même ce que fait
plugin/Curiosity.cs quand une courbe suivie est remplacée (gdl_menuiserie.suivre_courbes, annulation coupée). Le clavier et le Gumball restent à voir
dans Rhino."""
from __future__ import division, print_function
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto  # noqa: F401
import Rhino
CODE = sys.argv[1]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem, doc.ModelAbsoluteTolerance = Rhino.UnitSystem.Centimeters, 0.001
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_core as core
import gdl_lien
import gdl_menuiserie as VEILLE
import gdl_suivi_courbe as S
import gdl_moulure as M
import gdl_corniches as C
import gdl_pieds as P
import gdl_cadre as K

VEILLE.veiller()
fautes, n = [], lambda v: round(float(str(v)), 4)
X = rg.Vector3d.XAxis
Z = rg.Vector3d.ZAxis


def ecarts(a, b):
    """Ce qui diffère entre deux états, en clair."""
    out = []
    da, db = dict((q[1], q) for q in a), dict((q[1], q) for q in b)
    for i in sorted(set(da) | set(db)):
        x, y = da.get(i), db.get(i)
        if x != y:
            out.append("%s %s : %s" % ((x or y)[0], i[:8], "manque" if y is None else "en trop" if x is None else
                                       "; ".join("%d %s -> %s" % (k, str(p)[:300], str(q)[:300]) for k, (p, q) in enumerate(zip(x, y)) if p != q)))
    return "\n            ".join(out)


def dit(ok, quoi):
    print((u"  ok      " if ok else u"  FAUTE   ") + quoi)
    if not ok:
        fautes.append(quoi)


def objets(genre):
    st = rdo.ObjectEnumeratorSettings()
    st.ObjectTypeFilter = genre
    return list(doc.Objects.GetObjectList(st))


INST, CRV = rdo.ObjectType.InstanceReference, rdo.ObjectType.Curve


def etat():
    """Tout ce qui se voit : place, forme et réglages des objets, forme des courbes."""
    out = []
    for o in objets(INST):
        d = o.InstanceDefinition
        b = boite(o.Id)
        out.append(["objet", str(o.Id), [n(o.InstanceXform[i, j]) for i in range(3) for j in range(4)], d.Name, d.IsDeleted, len(d.GetObjects()),
                    [round(float(str(v)), 2) for v in (b.Min.X, b.Min.Y, b.Min.Z, b.Max.X, b.Max.Y, b.Max.Z)],
                    o.Attributes.GetUserString(core.USER_PARAMS), o.Attributes.GetUserString(gdl_lien.CLE_COURBE), o.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE)])
    for o in objets(CRV):
        out.append(["courbe", str(o.Id), gdl_lien.empreinte(o.Geometry)])
    return sorted(out, key=str)


V = lambda: sc.sticky[VEILLE.VEILLE]
bilans = []
vrai_prendre = S.prendre


def _prendre(*a, **k):
    bilans.append(vrai_prendre(*a, **k))
    return bilans[-1]


S.prendre = _prendre


def repos(avant):
    """Rhino au repos : la veille, puis le plugin, puis la veille. Rend le bilan des objets refaits."""
    del bilans[:]
    V().faire()
    plugin(avant)
    V().faire()
    V().faire()
    return {"regeneres": sum(b["regeneres"] for b in bilans), "refus": sum([b["refus"] for b in bilans], [])}


def plugin(avant):
    """Le plugin : les courbes remplacées sont signalées, annulation coupée."""
    a = dict((q[1], q[2]) for q in avant if q[0] == "courbe")
    ids = [q[1] for q in etat() if q[0] == "courbe" and a.get(q[1], q[2]) != q[2]]
    if not ids:
        return None
    index = (doc.Strings.GetValue(gdl_lien.SECTION, gdl_lien.INDEX) or "").lower()
    ids = [i for i in ids if i.lower() in index]
    if not ids:
        return None
    e = doc.UndoRecordingEnabled
    doc.UndoRecordingEnabled = False
    try:
        return VEILLE.suivre_courbes(doc, ids)
    finally:
        doc.UndoRecordingEnabled = e


def geste(f):
    r, avant = doc.BeginUndoRecord("geste"), etat()
    f()
    for e in etat():                     # ce que Rhino dirait par ses événements
        if e not in avant:
            o = doc.Objects.FindId(gdl_lien._guid(e[1]))
            if e[0] == "courbe" and e[1] in [q[1] for q in avant]:
                V().remplacer(o, doc, o.Id)
            else:
                V().noter(o, doc)
    doc.EndUndoRecord(r)
    return repos(avant)


def touche(f):
    avant = etat()
    f()
    if doc.CurrentUndoRecordSerialNumber:
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)
    return repos(avant)


def aller_retour(nom, f, refus=False):
    """Un geste, puis deux fois Ctrl+Z et Ctrl+Maj+Z : tout revient, tout repart."""
    avant = etat()
    r = geste(f)
    apres = etat()
    dit(bool(r) and (bool(r["refus"]) if refus else r["regeneres"] > 0 and not r["refus"]), u"%s : %s" % (nom, r))
    for tour in (1, 2):
        touche(doc.Undo)
        dit(etat() == avant, u"%s : un Ctrl+Z ramène l'objet et la courbe (tour %d)" % (nom, tour))
        if etat() != avant:
            print("            " + ecarts(avant, etat()))
        touche(doc.Redo)
        dit(etat() == apres, u"%s : Ctrl+Maj+Z les refait (tour %d)" % (nom, tour))
    return r


def poly(pts):
    return doc.Objects.AddCurve(rg.PolylineCurve([rg.Point3d(*p) for p in pts]))


def tirer(cid, i, dx, dy, dz=0.0):
    def f():
        _ok, pl = doc.Objects.FindId(cid).Geometry.TryGetPolyline()
        L = [rg.Point3d(p) for p in pl]
        ferme = L[0].DistanceTo(L[-1]) < 1e-6
        L[i] = L[i] + rg.Vector3d(dx, dy, dz)
        if ferme and i == 0:
            L[-1] = L[0]
        doc.Objects.Replace(cid, rg.PolylineCurve(L))
    return f


def bouger(ids, xf):
    def f():
        for i in ids:
            doc.Objects.Transform(i, xf, True)
    return f


def copier(ids, xf, out):
    def f():
        del out[:]
        for i in ids:
            o = doc.Objects.FindId(i)
            g = o.Geometry.Duplicate()
            g.Transform(xf)
            out.append(doc.Objects.AddInstanceObject(o.InstanceDefinition.Index, xf * o.InstanceXform, o.Attributes.Duplicate())
                       if isinstance(o, rdo.InstanceObject) else doc.Objects.AddCurve(g, o.Attributes.Duplicate()))
    return f


def vals(oid):
    return S.reglages(doc.Objects.FindId(oid))


def _points(idef, xf):
    for q in idef.GetObjects():
        g = q.Geometry
        if isinstance(g, rg.InstanceReferenceGeometry):
            for p in _points(q.InstanceDefinition, xf * g.Xform):
                yield p
            continue
        for v in (g.Vertices if isinstance(g, (rg.Brep, rg.Mesh)) else ()):
            p = rg.Point3d(v.Location if isinstance(g, rg.Brep) else v)
            p.Transform(xf)
            yield p


def boite(oid):
    """Boîte des sommets (celle que Rhino donne d'un bloc est plus large, et change selon les cas)."""
    o = doc.Objects.FindId(oid)
    return rg.BoundingBox(list(_points(o.InstanceDefinition, o.InstanceXform)))


def pose_cadre(sp, cid, values=None, demander=False):
    doc_, k = doc, core.unit_factor(doc)
    plan, dims = K.rectangle(doc.Objects.FindId(cid).Geometry, doc, rg.Vector3d.YAxis)
    return K.poser(doc_, plan, dims[0] / k, dims[1] / k, values, 0, cid)


CAS = [
    (u"moulure", M, lambda c: M.creer(M.spec("corniche_doucine"), c, {"echelle": 1.5}, False), [(0, 0, 250), (400, 0, 250), (400, 300, 250)], 1, "echelle"),
    (u"corniche", C, lambda c: C.creer(C.spec("doucine"), c, {"corniche_hauteur": 0.2}, False), [(0, 0, 250), (400, 0, 250), (400, 300, 250), (0, 300, 250), (0, 0, 250)], 1, "corniche_hauteur"),
    (u"table", P, lambda c: P.creer(P.spec("fuseau"), c, {"pied_hauteur": 0.74, "pied_plateau": "plateau"}, False), [(0, 0, 74), (180, 0, 74), (180, 90, 74), (0, 90, 74), (0, 0, 74)], 1, "pied_hauteur"),
    (u"cadre", K, lambda c: pose_cadre(None, c, {"motif": K.IMG.AUCUNE, "baguette_largeur": 0.05}), [(0, 0, 100), (50, 0, 100), (50, 0, 170), (0, 0, 170), (0, 0, 100)], None, "baguette_largeur"),
]


def vider():
    for g in (INST, CRV):
        for o in objets(g):
            doc.Objects.Delete(o, True)
    doc.Strings.Delete(gdl_lien.SECTION, gdl_lien.INDEX)


for nom, mod, pose, pts, sommet, reglage in CAS:
    print(u"== " + nom)
    try:
        cid = poly(pts)
        ids = []
        geste(lambda: ids.append(pose(cid)))
        oid = ids[0]
        o = doc.Objects.FindId(oid)
        dit(gdl_lien.etat(doc, o, str(cid))[0] == "ok", u"posé, lié à sa courbe")
        v0, b0 = vals(oid)[reglage], boite(oid)
        if sommet is None:
            f = bouger([cid], rg.Transform.Scale(rg.Plane(rg.Point3d(0, 0, 100), X, Z), 1.4, 1.2, 1.0))
        else:
            f = tirer(cid, sommet, 60, -40)
        aller_retour(u"forme changée", f)
        dit(doc.Objects.FindId(oid) is not None and vals(oid)[reglage] == v0, u"même identifiant, réglage gardé")
        dit(boite(oid).Diagonal.Length > b0.Diagonal.Length + 5, u"l'objet a grandi avec sa courbe")
        frais = pose(cid)
        P1, P2 = [sorted((n(p.X), n(p.Y), n(p.Z)) for p in _points(doc.Objects.FindId(i).InstanceDefinition, doc.Objects.FindId(i).InstanceXform)) for i in (oid, frais)]
        dit(len(P1) == len(P2) and all(abs(x - y) < 0.01 for p, q in zip(P1, P2) for x, y in zip(p, q)), u"même objet qu'une pose neuve (%d sommets)" % len(P1))
        doc.Objects.Delete(frais, True)
        aller_retour(u"courbe déplacée", bouger([cid], rg.Transform.Translation(100, 50, 0)))
        aller_retour(u"courbe tournée", bouger([cid], rg.Transform.Rotation(0.4, Z, rg.Point3d.Origin)))
        aller_retour(u"courbe et objet déplacés ensemble", bouger([cid, oid], rg.Transform.Translation(-70, 20, 0)))
        aller_retour(u"courbe et objet tournés ensemble", bouger([cid, oid], rg.Transform.Rotation(0.3, Z, rg.Point3d.Origin)))
        aller_retour(u"courbe et objet agrandis ensemble", bouger([cid, oid], rg.Transform.Scale(rg.Point3d.Origin, 1.2)))
        # forme impossible
        e = [q for q in etat() if q[0] == "objet"]
        g = doc.Objects.FindId(cid).Geometry.Duplicate()
        if mod in (M, C):
            casse = lambda: doc.Objects.Replace(cid, rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 200)))
        else:
            casse = tirer(cid, 1, 30, 0, 45)
        aller_retour(u"forme impossible", casse, True)
        dit([q for q in etat() if q[0] == "objet"] == e, u"forme impossible : l'objet reste tel quel")
        r = geste(lambda: doc.Objects.Replace(cid, g))
        r = r or {}
        dit([q[2:] for q in etat() if q[0] == "objet"] == [q[2:] for q in e], u"courbe redevenue bonne : l'objet est le bon")
        aller_retour(u"puis retouchée", bouger([cid], rg.Transform.Scale(rg.Point3d.Origin, 1.1)))
        # copies
        cop = []
        geste(copier([cid, oid], rg.Transform.Translation(1000, 0, 0), cop))
        c2, o2 = cop
        b2 = boite(o2)
        aller_retour(u"original retouché après copie avec sa courbe", bouger([cid], rg.Transform.Translation(0, 40, 0)))
        dit(boite(o2).Center.DistanceTo(b2.Center) < 0.1, u"la copie n'a pas bougé")
        lien = lambda i: (doc.Objects.FindId(i).Attributes.GetUserString(gdl_lien.CLE_COURBE) or "").lower()
        dit(lien(o2) == str(c2).lower() and lien(oid) == str(cid).lower(), u"chacun sa courbe")
        aller_retour(u"copie retouchée", bouger([c2], rg.Transform.Translation(0, -30, 0)))
        geste(copier([cid, oid], rg.Transform.Translation(3000, 0, 0), cop))
        geste(bouger([cop[0]], rg.Transform.Translation(0, 25, 0)))
        dit(lien(cop[1]) == str(cop[0]).lower() and gdl_lien.etat(doc, doc.Objects.FindId(cop[1]), lien(cop[1]))[0] == "ok",
            u"copie dont la courbe est retouchée d'abord : elle la suit")
        geste(copier([oid], rg.Transform.Translation(0, 0, 500), cop))
        o3, b3 = cop[0], boite(cop[0])
        geste(bouger([cid], rg.Transform.Translation(5, 0, 0)))
        dit(not lien(o3) and boite(o3).Center.DistanceTo(b3.Center) < 0.1, u"copie sans sa courbe : reste en place, déliée")
        # objet déplacé seul
        geste(bouger([oid], rg.Transform.Translation(0, 0, 33)))
        z = boite(oid).Min.Z
        geste(bouger([cid], rg.Transform.Translation(5, 0, 0)))
        dit(abs(boite(oid).Min.Z - (z - 33)) < 0.1, u"objet déplacé seul : il revient sur sa courbe à la retouche suivante")
        # ancien objet : pas de lien
        a = doc.Objects.FindId(oid).Attributes.Duplicate()
        for c in (gdl_lien.CLE_EMPREINTE, gdl_lien.CLE_PLACE):
            a.DeleteUserString(c)
        a.SetUserString(C.COURBE, str(cid))
        doc.Objects.ModifyAttributes(oid, a, True)
        e = boite(oid)
        geste(bouger([cid], rg.Transform.Translation(20, 0, 0)))
        gdl_lien.mettre_a_jour(doc, None, False)
        dit(boite(oid).Center.DistanceTo(e.Center) < 1e-6, u"objet posé avant cette version : il ne bouge pas")
        geste(bouger([cid], rg.Transform.Translation(-20, 0, 0)))
        neuf = S.valider(doc, oid, mod)
        dit(gdl_lien.etat(doc, doc.Objects.FindId(neuf), lien(neuf))[0] == "ok", u"ses options validées, il suit sa courbe")
        aller_retour(u"ancien objet relié", bouger([cid], rg.Transform.Translation(20, 0, 0)))
        geste(lambda: doc.Objects.Delete(cid, True))
        r = gdl_lien.mettre_a_jour(doc, None, False)
        dit(doc.Objects.FindId(oid) is not None and r["orphelins"] >= 1, u"courbe effacée : l'objet reste")
        # la pose elle-même s'annule et se refait
        vider()
        cid = poly(pts)
        avant = etat()
        geste(lambda: ids.append(pose(cid)))
        apres = etat()
        geste(bouger([cid], rg.Transform.Scale(rg.Point3d.Origin, 1.2)))
        touche(doc.Undo)
        touche(doc.Undo)
        dit([q for q in etat() if q[0] == "objet"] == [], u"retouche puis pose annulées : plus d'objet")
        touche(doc.Redo)
        dit(etat() == apres, u"pose refaite : l'objet est entier")
    except Exception:
        fautes.append(nom)
        traceback.print_exc()
    vider()

print(u"== côté de la moulure")


def cote(oid, a, b):
    """Côté où dépasse la moulure le long du segment a-b vu de dessus : +1 à gauche de a vers b."""
    m, d = (a + b) * 0.5, b - a
    d.Unitize()
    g, c = rg.Vector3d.CrossProduct(Z, d), boite_locale(oid, m)
    return 1 if (c - m) * g > 0 else -1


def boite_locale(oid, m):
    """Centre des sommets de l'objet proches de m, dans le plan."""
    o, s, k = doc.Objects.FindId(oid), rg.Point3d(0, 0, 0), 0
    for q in o.InstanceDefinition.GetObjects():
        g = q.Geometry.Duplicate()
        g.Transform(o.InstanceXform)
        for e in g.Edges:
            p = e.PointAtStart
            s, k = s + rg.Vector3d(p), k + 1
    return s / k


for nom, mod, sp in ((u"moulure", M, M.spec("corniche_doucine")), (u"corniche", C, C.spec("doucine"))):
    try:
        A, B = rg.Point3d(0, 0, 0), rg.Point3d(400, 0, 0)
        cid = poly([(0, 0, 0), (400, 0, 0)])
        oid = mod.creer(sp, cid, {}, False)
        s0, b0 = cote(oid, A, B), boite(oid)
        geste(lambda: doc.Objects.Replace(cid, rg.LineCurve(B, A)))
        dit(cote(oid, A, B) == s0 and boite(oid).Center.DistanceTo(b0.Center) < 0.01, nom + u" : sens de la courbe inversé, rien ne bouge")
        geste(tirer(cid, 0, 50, 0))
        dit(cote(oid, A, B) == s0, nom + u" : puis retouchée, même côté")
        touche(doc.Undo)
        touche(doc.Undo)
        dit(cote(oid, A, B) == s0 and boite(oid).Center.DistanceTo(b0.Center) < 0.01, nom + u" : tout annulé, même côté")
        # contour qui se referme, dans les deux sens, puis se rouvre
        for sens in (1, -1):
            vider()
            q = [(0, 0, 0), (400, 0, 0), (400, 300, 0), (0, 300, 0), (0, 20, 0)][::sens]
            cid = poly(q)
            oid = mod.creer(sp, cid, {}, False)
            dedans = lambda: boite(oid).Max.X < 400.5
            d0 = dedans()
            ferme = [p for p in q if p != (0, 20, 0)]
            geste(lambda: doc.Objects.Replace(cid, rg.PolylineCurve([rg.Point3d(*p) for p in ferme + ferme[:1]])))
            d1 = dedans()
            geste(lambda: doc.Objects.Replace(cid, rg.PolylineCurve([rg.Point3d(*p) for p in q])))
            dit(d0 == d1 == dedans(), nom + u" : contour refermé puis rouvert (sens %d), même côté" % sens)
        # miroir de la courbe et de l'objet
        vider()
        cid = poly([(0, 0, 0), (400, 0, 0), (400, 300, 0)])
        oid = mod.creer(sp, cid, {}, False)
        b = boite(oid)
        geste(bouger([cid, oid], rg.Transform.Mirror(rg.Point3d(1000, 0, 0), X)))
        m = boite(oid)
        dit(abs(m.Min.X - (2000 - b.Max.X)) < 0.05 and abs(m.Max.Y - b.Max.Y) < 0.05 and abs(m.Min.Y - b.Min.Y) < 0.05, nom + u" : miroir avec sa courbe")
        touche(doc.Undo)
        dit(boite(oid).Center.DistanceTo(b.Center) < 0.01, nom + u" : miroir annulé")
        # sur un mur : la normale du plan change de signe en tournant
        vider()
        cid = poly([(0, 0, 0), (0, 0, 200), (300, 0, 200)])
        oid = mod.creer(sp, cid, {}, False)
        o = doc.Objects.FindId(oid)
        pts = lambda: [q.Geometry.Edges[0].PointAtStart for q in doc.Objects.FindId(oid).InstanceDefinition.GetObjects()]
        R = rg.Transform.Rotation(2.6, Z, rg.Point3d.Origin)
        attendu = rg.BoundingBox(list(_points(o.InstanceDefinition, R * o.InstanceXform)))
        geste(bouger([cid], R))
        dit(boite(oid).Center.DistanceTo(attendu.Center) < 0.1, nom + u" : courbe d'un mur tournée de 150 degrés, même face")
    except Exception:
        fautes.append(nom)
        traceback.print_exc()
    vider()

print("Bilan : %d faute(s)" % len(fautes))
