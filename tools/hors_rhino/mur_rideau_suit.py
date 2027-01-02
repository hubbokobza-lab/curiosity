# -*- coding: utf-8 -*-
"""Le mur-rideau suit sa surface : vrai RhinoCommon, vraie annulation, sans ouvrir Rhino (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/mur_rideau_suit.py <dossier du code> - <sortie.json>

Lancé par tools/test_mur_rideau_suit.py. Les événements de Rhino ne partent pas dans un document sans fenêtre : l'essai fait lui-même ce que
fait le plugin (Curiosity.cs, LienCourbes) après chaque changement de surface, annulations comprises : gdl_lien.mettre_a_jour, sans
enregistrement dans l'annulation. Le Gumball, le clavier et l'ordre réel des événements restent à voir dans Rhino."""
from __future__ import division, print_function
import io
import json
import math
import os
import sys
import traceback

SORTIE = sys.argv[3]
chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc.py")
with io.open(chemin, encoding="utf-8") as f:
    t = f.read()
t = t[:t.rindex("\nmain()")]
B = {"__name__": "banc", "__file__": chemin}
exec(compile(t.encode("utf-8") if str is bytes else t, chemin, "exec"), B)
rg, rdo, sc, curiosity = B["rg"], B["rdo"], B["sc"], B["curiosity"]
B["preparer"]()
import System
import gdl_lien
import gdl_mur_rideau as MR
doc = sc.doc
K = curiosity.core.unit_factor(doc)
fautes, faits = [], []


def verifie(ok, texte):
    faits.append(texte)
    if not ok:
        fautes.append(texte)


def plan(L=6.0, H=3.0, x=0.0, y=0.0):
    return rg.PlaneSurface(rg.Plane(rg.Point3d(x * K, y * K, 0), rg.Vector3d.XAxis, rg.Vector3d.ZAxis), rg.Interval(0, L * K), rg.Interval(0, H * K)).ToBrep()


def onde(a=0.3, L=6.0, H=3.0, nu=13, nv=7):
    P = [rg.Point3d(L * K * i / (nu - 1), a * math.sin(2 * math.pi * i / (nu - 1)) * K, H * K * j / (nv - 1)) for i in range(nu) for j in range(nv)]
    return rg.NurbsSurface.CreateFromPoints(P, nu, nv, 3, 3).ToBrep()


def dalle(L=6.0, H=3.0, e=0.3, x=0.0):
    return rg.Box(rg.BoundingBox(rg.Point3d(x * K, 0, 0), rg.Point3d((x + L) * K, e * K, H * K))).ToBrep()


va = lambda x=0.0, y=0.0, z=0.0: rg.Transform.Translation(x * K, y * K, z * K)
mur = lambda oid: doc.Objects.FindId(oid).Attributes.GetUserString(MR.MR_ID)
n4 = lambda v: round(float(str(v)), 3)


def photo(m):
    """Le mur entier : identifiant, rôle, calque, boîte, réglages. Deux photos égales : le même mur."""
    out = []
    for o in MR._pieces(doc, m):
        bb, a = o.Geometry.GetBoundingBox(True), o.Attributes
        out.append((str(o.Id), a.GetUserString(MR.MR_ROLE), int(a.LayerIndex), tuple(n4(c) for p in (bb.Min, bb.Max) for c in (p.X, p.Y, p.Z)), a.GetUserString(MR.MR_PARAMS)))
    return sorted(out)


def cellules(m):
    return len([o for o in MR.pieces_du_mur(doc, m) if (o.Attributes.GetUserString(MR.MR_ROLE) or "").startswith("panneau")])


def boite(m):
    b = rg.BoundingBox.Empty
    for o in MR.pieces_du_mur(doc, m):
        b.Union(o.Geometry.GetBoundingBox(True))
    return b


def suivre(ids=None):
    """Ce que fait le plugin au premier moment libre."""
    avant = doc.UndoRecordingEnabled
    doc.UndoRecordingEnabled = False
    try:
        return gdl_lien.mettre_a_jour(doc, ids, False)
    finally:
        doc.UndoRecordingEnabled = avant


def geste(f, s):
    r = doc.BeginUndoRecord("geste")
    f()
    doc.EndUndoRecord(r)
    return suivre([s])


def touche(f, s):
    f()
    if doc.CurrentUndoRecordSerialNumber:
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)
    return suivre([s])


def poser(brep, outil="mur-rideau", face=None, **r):
    oid = doc.Objects.AddBrep(brep)
    ids = curiosity.poser(outil, oid if face is None else (oid, face), **r)
    return oid, mur(ids[0])


def effacer(*ids):
    for m in ids:
        for o in MR._pieces(doc, m):
            doc.Objects.Delete(o, True, True)


def essai(nom, f):
    try:
        f()
    except Exception:
        fautes.append(u"%s : %s" % (nom, traceback.format_exc()))


def suivi(nom, brep, change, **r):
    """Pose, change la surface, puis annule et refait deux fois."""
    s, m = poser(brep, **r)
    a = photo(m)
    verifie(suivre([s])["ok"] == 1 and photo(m) == a, nom + u" : à la pose, rien à refaire")
    res = geste(lambda: change(s), s)
    b = photo(m)
    verifie(res["regeneres"] == 1 and not res["refus"] and a != b, nom + u" : refait une fois %s" % res)
    verifie([q[4] for q in b][0] == a[0][4] and len(set(q[4] for q in b)) == 1, nom + u" : ses réglages gardés")
    communs = set(q[1] for q in a) & set(q[1] for q in b)
    ida, idb = dict((q[0], q[1]) for q in a), dict((q[0], q[1]) for q in b)
    verifie(set(i for i in ida if ida[i] in communs and i not in idb) == set() or len(b) != len(a), nom + u" : mêmes identifiants")
    for tour in (1, 2):
        touche(doc.Undo, s)
        verifie(photo(m) == a, nom + u" : un seul Ctrl+Z ramène le mur (tour %d)" % tour)
        touche(doc.Redo, s)
        verifie(photo(m) == b, nom + u" : un seul Ctrl+Maj+Z le refait (tour %d)" % tour)
    return s, m, a, b


def deplacer():
    s, m, a, b = suivi(u"déplacer", plan(), lambda s: doc.Objects.Transform(s, va(2, 1), True))
    verifie(len(a) == len(b) and all(abs(q[3][0] - p[3][0] - 2 * K) < .01 * K for p, q in zip(a, b)), u"déplacer : toutes les pièces de 2 m")
    effacer(m)


def etirer():
    s, m, a, b = suivi(u"étirer", plan(6), lambda s: doc.Objects.Replace(s, plan(9)))
    verifie(len(b) > len(a) and abs(boite(m).Max.X - 9 * K) < .1 * K, u"étirer : plus de travées, jusqu'au bout")
    effacer(m)


def onduler():
    s, m, a, b = suivi(u"onduler", onde(.3), lambda s: doc.Objects.Replace(s, onde(.6)))
    verifie(abs((boite(m).Max.Y - boite(m).Min.Y) - 1.2 * K) < .25 * K, u"onduler : le mur prend la nouvelle flèche")
    effacer(m)
    s, m, a, b = suivi(u"plat devenu courbe", plan(), lambda s: doc.Objects.Replace(s, onde(.3)))
    effacer(m)


def tourner():
    xf = rg.Transform.Rotation(math.radians(30), rg.Vector3d.ZAxis, rg.Point3d.Origin)
    s, m, a, b = suivi(u"tourner", plan(), lambda s: doc.Objects.Transform(s, xf, True))
    verifie(len(a) == len(b), u"tourner : même nombre de pièces")
    effacer(m)


def ouvrants():
    """Des tailles étoilées : châssis, panneau et poignée suivent avec le mur."""
    r = {"largeurs": "%g, %g*, %g" % (K, K, K), "hauteurs": "%g, %g*, %g" % (K, K, K), "ouvrant_angle": 30}
    n = lambda m, q: len([o for o in MR.pieces_du_mur(doc, m) if (o.Attributes.GetUserString(MR.MR_ROLE) or "").startswith(q)])
    s, m, a, b = suivi(u"ouvrants, déplacer", plan(), lambda s: doc.Objects.Transform(s, va(2, 1), True), **r)
    verifie(n(m, "chassis") == n(m, "poignee") == 2 and len(a) == len(b) and all(abs(q[3][0] - p[3][0] - 2 * K) < .01 * K for p, q in zip(a, b)), u"ouvrants : tout se déplace")
    effacer(m)
    s, m, a, b = suivi(u"ouvrants, étirer", plan(6), lambda s: doc.Objects.Replace(s, plan(9)), **r)
    verifie(n(m, "chassis") == n(m, "poignee") == 3, u"ouvrants, étirer : un ouvrant de plus")
    effacer(m)

    # châssis, puis poignée, puis panneau de l'ouvrant remplacés à la main par un bloc : à leur place, tournés comme ce qu'ils remplacent
    doc.InstanceDefinitions.Add("Autre", "", rg.Point3d.Origin, [rg.Box(rg.BoundingBox(rg.Point3d.Origin, rg.Point3d(K, K * .03, K))).ToBrep()])
    for role in ("chassis|1|1", "poignee|1|1", "panneau|1|1"):
        s, m = poser(plan(3), **r)
        la = lambda: [o for o in MR.pieces_du_mur(doc, m) if o.Attributes.GetUserString(MR.MR_ROLE) == role]
        v = la()[0].Geometry.GetBoundingBox(True)
        opt = dict(MR.reglages_blocs(la()[0]), surcharges={role: "BLOC:Autre"})
        for o in MR.pieces_du_mur(doc, m):
            a = o.Attributes.Duplicate()
            a.SetUserString(MR.MR_PARAMS, json.dumps(opt))
            doc.Objects.ModifyAttributes(o.Id, a, True)
        MR._refaire(doc, MR.pieces_du_mur(doc, m)[0])
        w = la()[0].Geometry.GetBoundingBox(True) if la() else rg.BoundingBox.Empty
        e = [round((q - p) / K, 3) for p, q in ((v.Min.X, w.Min.X), (v.Max.X, w.Max.X), (v.Min.Z, w.Min.Z), (v.Max.Z, w.Max.Z), (v.Min.Y, w.Min.Y), (v.Max.Y, w.Max.Y))]
        verifie(len(la()) == 1 and isinstance(la()[0], rdo.InstanceObject) and la()[0].InstanceDefinition.Name == "Autre", u"ouvrant, %s remplacé par un bloc" % role)
        verifie(max(abs(q) for q in e) < .08, u"ouvrant, %s remplacé : à sa place %s" % (role, e))
        effacer(m)


def boiseries():
    s, m, a, b = suivi(u"boiseries", plan(4), lambda s: doc.Objects.Replace(s, plan(4, 2.6)), outil="mur-rideau:Boiseries")
    effacer(m)


def volume():
    faces = [i for i, f in enumerate(dalle().Faces) if abs(f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid).Y) > .9]
    devant = min(faces, key=lambda i: dalle().Faces[i].GetBoundingBox(True).Center.Y)
    s, m, a, b = suivi(u"face d'un volume", dalle(), lambda s: doc.Objects.Replace(s, dalle(8)), face=devant)
    verifie(boite(m).Max.Y < .15 * K and abs(boite(m).Max.X - 8 * K) < .1 * K, u"face d'un volume : la même face")
    # une face de moins (dessus retiré), dans un autre ordre
    q = dalle(8)
    haut = [i for i, f in enumerate(q.Faces) if f.GetBoundingBox(True).Min.Z > 2.9 * K][0]
    q = rg.Brep.JoinBreps([q.Faces[i].DuplicateFace(False) for i in reversed(range(6)) if i != haut], .001)[0]
    r = geste(lambda: doc.Objects.Replace(s, q), s)
    verifie(r["regeneres"] == 1 and boite(m).Max.Y < .15 * K, u"volume retouché, faces dans un autre ordre : la bonne face %s" % r)
    q = rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(8 * K, .3 * K, 3 * K))).ToBrep().Faces[haut].DuplicateFace(False)
    av = photo(m)
    r = geste(lambda: doc.Objects.Replace(s, q), s)
    verifie(r["refus"] and photo(m) == av, u"face disparue : le mur reste %s" % r)
    effacer(m)


def cases():
    """Pièce remplacée à la main, calque et masquage d'une pièce, dégroupage."""
    s, m = poser(plan())
    choisi = "panneau|2|0"
    i, j = choisi.split("|")[1:]
    idx = doc.InstanceDefinitions.Add("A moi", "", rg.Point3d.Origin, [rg.Box(rg.BoundingBox(rg.Point3d.Origin, rg.Point3d(K, K * .1, K))).ToBrep()])
    o = MR.pieces_du_mur(doc, m)[0]
    opt = dict(MR.reglages_blocs(o), surcharges={choisi: "BLOC:A moi"})
    for o in MR.pieces_du_mur(doc, m):
        a = o.Attributes.Duplicate()
        a.SetUserString(MR.MR_PARAMS, json.dumps(opt))
        doc.Objects.ModifyAttributes(o.Id, a, True)
    MR._refaire(doc, MR.pieces_du_mur(doc, m)[0])
    ou = lambda: [o for o in MR.pieces_du_mur(doc, m) if isinstance(o, rdo.InstanceObject) and o.InstanceDefinition.Name == "A moi"]
    verifie(len(ou()) == 1 and ou()[0].Attributes.GetUserString(MR.MR_ROLE) == choisi, u"case remplacée : posée")
    c = doc.Layers.Add("A part", System.Drawing.Color.Red)
    p = ou()[0]
    a = p.Attributes.Duplicate()
    a.LayerIndex, a.Mode = c, rdo.ObjectMode.Hidden
    doc.Objects.ModifyAttributes(p.Id, a, True)
    n = cellules(m)
    geste(lambda: doc.Objects.Transform(s, va(0, 0, 1), True), s)
    verifie(cellules(m) == n and len(ou()) == 1 and ou()[0].Attributes.GetUserString(MR.MR_ROLE) == choisi and ou()[0].Id == p.Id, u"case remplacée : à sa place après un déplacement")
    verifie(ou()[0].Attributes.LayerIndex == c and ou()[0].Attributes.Mode == rdo.ObjectMode.Hidden, u"pièce rangée et masquée par l'utilisateur : le reste")
    geste(lambda: doc.Objects.Replace(s, plan(9, 3)), s)
    verifie(cellules(m) > n and [q.Attributes.GetUserString(MR.MR_ROLE) for q in ou()] == [choisi], u"case remplacée, plus de travées : même rang, compté depuis le départ")
    geste(lambda: doc.Objects.Replace(s, plan(1.2, 3)), s)
    verifie(int(i) < 1 or not ou(), u"case remplacée, travée disparue : la pièce part avec elle")
    geste(lambda: doc.Objects.Replace(s, plan(6, 3)), s)
    verifie(len(ou()) == 1, u"case remplacée : revient avec sa travée")
    g = set(q for o in MR.pieces_du_mur(doc, m) for q in o.Attributes.GetGroupList() or [])
    verifie(len(g) == 1, u"un seul groupe après cinq mises à jour")
    effacer(m)


def refus():
    s, m = poser(plan())
    a = photo(m)
    for nom, b in ((u"surface trop étroite", plan(.05)), (u"surface immense", plan(900, 60))):
        r = geste(lambda: doc.Objects.Replace(s, b), s)
        verifie(len(r["refus"]) == 1 and not r["regeneres"] and photo(m) == a, u"%s : le mur reste, %s" % (nom, r["refus"]))
    r = geste(lambda: doc.Objects.Replace(s, plan(7)), s)
    verifie(r["regeneres"] == 1 and abs(boite(m).Max.X - 7 * K) < .1 * K, u"surface redevenue bonne : le mur la rejoint")
    # Échap pendant le calcul
    a, vrai = photo(m), MR._Progression.avance
    MR._Progression.avance = lambda self: True
    r = geste(lambda: doc.Objects.Replace(s, plan(8)), s)
    MR._Progression.avance = vrai
    verifie(r["refus"] and photo(m) == a, u"Échap : le mur reste")
    verifie(suivre()["regeneres"] == 1, u"CuriosityRegenerer le rattrape")
    # surface effacée
    a = photo(m)
    doc.Objects.Delete(s, True)
    r = suivre()
    verifie(r["orphelins"] == 1 and photo(m) == a, u"surface effacée : le mur reste %s" % r)
    effacer(m)


def copier(ids, xf):
    """La commande Copier de Rhino : mêmes textes, identifiants neufs, un groupe neuf."""
    g, out = doc.Groups.Add(), []
    for i in ids:
        c = doc.Objects.Transform(i, xf, False)
        a = doc.Objects.FindId(c).Attributes.Duplicate()
        a.RemoveFromAllGroups()
        a.AddToGroup(g)
        doc.Objects.ModifyAttributes(c, a, True)
        out.append(c)
    return out


def copies():
    s, m = poser(plan())
    P = [o.Id for o in MR.pieces_du_mur(doc, m)]
    tourne = rg.Transform.Multiply(va(0, 10), rg.Transform.Rotation(math.radians(40), rg.Vector3d.ZAxis, rg.Point3d.Origin))
    c1, s1 = copier(P, va(0, 5)), doc.Objects.Transform(s, va(0, 5), False)
    c2, s2 = copier(P, tourne), doc.Objects.Transform(s, tourne, False)
    c3 = copier(P, va(0, -5))                                                  # sans sa surface
    fige = lambda c: [(str(i), n4(doc.Objects.FindId(i).Geometry.GetBoundingBox(True).Min.X)) for i in c]
    avant = [fige(c) for c in (c1, c2, c3)]
    r = geste(lambda: doc.Objects.Replace(s, plan(9)), s)
    verifie(r["regeneres"] == 1 and abs(boite(m).Max.X - 9 * K) < .1 * K, u"copies : l'original suit sa surface %s" % r)
    verifie([fige(c) for c in (c1, c2, c3)] == avant, u"copies : elles n'ont pas bougé, aucune effacée")
    m1, m2, m3 = [mur(c[0]) for c in (c1, c2, c3)]
    verifie(len(set([m, m1, m2, m3])) == 4 and all(len(set(mur(i) for i in c)) == 1 for c in (c1, c2, c3)), u"copies : quatre murs à part")
    lien = lambda c: (doc.Objects.FindId(c[0]).Attributes.GetUserString(gdl_lien.CLE_COURBE) or "").partition("|")[0]
    verifie(lien(c1) == str(s1) and lien(c2) == str(s2) and lien(c3) == "", u"copies : chacune à la copie de sa surface, ou à aucune")
    a = photo(m)
    r = geste(lambda: doc.Objects.Transform(s1, va(0, 0, 2), True), s1)
    verifie(r["regeneres"] == 1 and abs(boite(m1).Min.Z - 2 * K) < .1 * K and photo(m) == a, u"copie : elle suit la sienne, l'original non %s" % r)
    r = geste(lambda: doc.Objects.Transform(s2, va(0, 0, 1), True), s2)
    verifie(r["regeneres"] == 1 and len(MR.pieces_du_mur(doc, m2)) == len(c2), u"copie tournée : elle suit la sienne %s" % r)
    # réglages changés par script sur une copie jamais séparée
    c4 = copier([o.Id for o in MR.pieces_du_mur(doc, m)], va(0, 20))
    s4 = doc.Objects.Transform(s, va(0, 20), False)
    ids = curiosity.modifier(c4[0], largeurs="%g" % (1.2 * K))
    verifie(photo(m) == a and boite(mur(ids[0])).Min.Y > 19 * K, u"copie modifiée : à sa place, original intact")
    effacer(m, m1, m2, m3, mur(ids[0]))


def coller():
    """Couper-coller sur place : identifiants neufs, plus d'original ; puis la surface change."""
    s, m = poser(plan())
    P = [o.Id for o in MR.pieces_du_mur(doc, m)]
    c = copier(P, va())
    for i in P:
        doc.Objects.Delete(i, True)
    r = geste(lambda: doc.Objects.Replace(s, plan(8)), s)
    m2 = [x for x in [doc.Objects.FindId(i) for i in c] if x is not None]
    verifie(r["regeneres"] == 1 and abs(boite(m).Max.X - 8 * K) < .1 * K and not m2, u"mur collé sur place : il suit encore, sans doublon %s" % r)
    effacer(m)


def ensemble():
    """Deux murs et un garde-corps : chacun pour soi ; mur déplacé seul ; mur d'avant."""
    s = doc.Objects.AddBrep(plan())
    m1, m2 = mur(curiosity.poser("mur-rideau", s)[0]), mur(curiosity.poser("mur-rideau:Boiseries", s)[0])
    r = geste(lambda: doc.Objects.Replace(s, plan(8)), s)
    verifie(r["regeneres"] == 2 and all(abs(boite(m).Max.X - 8 * K) < .1 * K for m in (m1, m2)), u"deux murs sur la même surface : tous deux refaits %s" % r)
    for o in MR.pieces_du_mur(doc, m1):
        doc.Objects.Transform(o.Id, va(0, 3), True)
    a = photo(m1)
    verifie(suivre()["regeneres"] == 0 and photo(m1) == a, u"mur déplacé seul : il reste où on l'a mis")
    geste(lambda: doc.Objects.Replace(s, plan(7)), s)
    verifie(boite(m1).Max.Y < 1 * K, u"mur déplacé seul : il revient sur sa surface quand elle change (comme le garde-corps)")
    effacer(m2)
    for o in MR.pieces_du_mur(doc, m1):               # tel que le posait la 0.5.3
        a = o.Attributes.Duplicate()
        for c in (gdl_lien.CLE_COURBE, gdl_lien.CLE_EMPREINTE, MR.MR_PIECE, MR.MR_REPERE):
            a.DeleteUserString(c)
        doc.Objects.ModifyAttributes(o.Id, a, True)
    a = photo(m1)
    r = geste(lambda: doc.Objects.Replace(s, plan(8)), s)
    verifie(r["regeneres"] == 0 and photo(m1) == a, u"mur d'avant : il ne bouge pas")
    ids = curiosity.modifier(MR.pieces_du_mur(doc, m1)[0].Id, largeurs="%g" % K)
    verifie(mur(ids[0]) == m1 and abs(boite(m1).Max.X - 8 * K) < .1 * K, u"mur d'avant, options validées : sur sa surface")
    r = geste(lambda: doc.Objects.Replace(s, plan(6)), s)
    verifie(r["regeneres"] == 1 and abs(boite(m1).Max.X - 6 * K) < .1 * K, u"puis il suit")
    # garde-corps : le socle commun le sert comme avant
    c = doc.Objects.AddCurve(rg.LineCurve(rg.Point3d(0, -5 * K, 0), rg.Point3d(4 * K, -5 * K, 0)))
    g = curiosity.poser("garde-corps", c)[0]
    r = geste(lambda: doc.Objects.Replace(c, rg.LineCurve(rg.Point3d(0, -5 * K, 0), rg.Point3d(6 * K, -5 * K, 0))), c)
    o = doc.Objects.FindId(g)
    verifie(r["regeneres"] == 1 and o is not None and o.Geometry.GetBoundingBox(True).Max.X > 5.8 * K, u"garde-corps : il suit toujours sa courbe")
    effacer(m1)


def nappe(change=(), dx=2.7, dz=1.4):
    """Surface libre de 4 x 4 points de contrôle (celle de la démo de la palette) ; change : [(rang du point, déplacement)]."""
    P = [[dx * i, 0.0, dz * j] for i in range(4) for j in range(4)]
    for r, d in change:
        P[r] = [a + b for a, b in zip(P[r], d)]
    return rg.NurbsSurface.CreateFromPoints([rg.Point3d(*[c * K for c in p]) for p in P], 4, 4, 3, 3).ToBrep()


def formes(m):
    """{rôle: (calque, type, sommets en place)} : la géométrie des pièces, blocs ouverts, sans leurs identifiants."""
    out = {}

    def sommets(g, xf):
        if isinstance(g, rg.InstanceReferenceGeometry):
            d = doc.InstanceDefinitions.FindId(g.ParentIdefId)
            t = rg.Transform.Multiply(xf, g.Xform)
            return [p for x in d.GetObjects() for p in sommets(x.Geometry, t)]
        P = [rg.Point3d(v.Location) for v in g.Vertices] if isinstance(g, rg.Brep) else [rg.Point3d(v) for v in g.Vertices] if isinstance(g, rg.Mesh) else []
        for q in P:
            q.Transform(xf)
        return [tuple(round(float(c) / K, 4) + 0.0 for c in (q.X, q.Y, q.Z)) for q in P]
    for o in MR._pieces(doc, m):
        r = o.Attributes.GetUserString(MR.MR_ROLE)
        out.setdefault(r, []).append((int(o.Attributes.LayerIndex), type(o.Geometry).__name__, sorted(sommets(o.Geometry, rg.Transform.Identity))))
    return dict((r, sorted(v)) for r, v in out.items())


def ecart(a, b):
    """Plus grand écart en mm entre deux murs, ou None s'ils n'ont pas les mêmes pièces."""
    if sorted(a) != sorted(b):
        return None
    pire = 0.0
    for r in a:
        if len(a[r]) != len(b[r]):
            return None
        for p, q in zip(a[r], b[r]):
            if p[:2] != q[:2] or len(p[2]) != len(q[2]):
                return None
            pire = max([pire] + [1000.0 * abs(u - v) for s, t in zip(p[2], q[2]) for u, v in zip(s, t)])
    return pire


MILIEU, COIN = (6, (0.0, -1.0, 0.0)), (15, (0.2, 1.0, 0.2))
LIBRES = [(u"point du milieu tiré de 1 m", [MILIEU]), (u"puis un coin du haut", [MILIEU, COIN]),
          (u"vrillée", [(15, (0, 1.5, 0)), (11, (0, 1.0, 0)), (3, (0, -1.5, 0)), (7, (0, -0.5, 0))]),
          (u"bord du haut décalé du bas", [(r, (0.8, -1.2, 0)) for r in (3, 7, 11, 15)]),
          (u"gestes de la démo", [(6, (0.9, -3.0, 0.3)), (15, (0.2, 2.6, 0.2))])]


def libre():
    """Surface libre dont on tire les points dans l'espace : le mur suivi est celui d'une pose neuve."""
    for titre, r in ((u"réglages d'origine", {}), (u"démo", {"hauteurs": "1400"}), (u"facettes", {"mode": 0, "forme": 0, "hauteurs": "1050", "largeurs": "1000"})):
        s, m = poser(nappe(), **r)
        for nom, change in LIBRES:
            res = geste(lambda: doc.Objects.Replace(s, nappe(change)), s)
            t, n = poser(nappe(change), **r)
            e = ecart(formes(m), formes(n))
            verifie(res["regeneres"] == 1 and e is not None and e < 0.2, u"surface libre, %s, %s : comme une pose neuve (écart %s mm, %d et %d pièces) %s" % (titre, nom, e, len(MR._pieces(doc, m)), len(MR._pieces(doc, n)), res))
            verifie(not [q for q in formes(m) if q.startswith("analyse")], u"surface libre, %s, %s : aucune plaque de couleur" % (titre, nom))
            effacer(n)
            doc.Objects.Delete(t, True)
        effacer(m)
    s, m = poser(nappe([MILIEU]), analyse=1, forme=0, mode=0, hauteurs="1400")
    couleurs = lambda: len([q for q in formes(m) if q.startswith("analyse")])
    n = couleurs()
    geste(lambda: doc.Objects.Replace(s, nappe([MILIEU, COIN])), s)
    verifie(n > 0 and couleurs() > 0, u"mur posé avec ses panneaux colorés : il les garde en suivant")
    curiosity.modifier(MR.pieces_du_mur(doc, m)[0].Id, largeurs="%g" % K)
    verifie(couleurs() > 0, u"mur posé avec ses panneaux colorés : il les garde quand on change un autre réglage")
    effacer(m)


for nom, f in (("deplacer", deplacer), ("etirer", etirer), ("onduler", onduler), ("tourner", tourner), ("ouvrants", ouvrants), ("boiseries", boiseries), ("volume", volume), ("cases", cases),
               ("refus", refus), ("copies", copies), ("coller", coller), ("ensemble", ensemble), ("libre", libre)):
    essai(nom, f)
with io.open(SORTIE, "wb") as f:
    f.write((u"%s" % json.dumps({"fautes": fautes, "faits": faits}, ensure_ascii=False)).encode("utf-8"))
