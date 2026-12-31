# -*- coding: utf-8 -*-
"""Rideaux posés sur de vraies surfaces de Rhino, hors de Rhino (tools/hors_rhino.py ; lancé par test_rideau_tissu.py) :

    python3 -B tools/hors_rhino.py tools/hors_rhino/rideau.py <dossier du code> - -

Lecture des surfaces, pose, maillages acceptés par Rhino, durée, rideau refait quand la surface ou le sol bouge, refus."""
from __future__ import division, print_function
import math
import os
import sys
ICI = os.path.join(sys.argv[1], "tools", "hors_rhino", "banc.py")
exec(compile(open(ICI).read().split("def longueur(")[0].replace("# -*- coding: utf-8 -*-", ""), ICI, "exec"))

import json
import time
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import System
import gdl_core as core
import gdl_lien
import gdl_type
import gdl_rideau_tissu as GR
import rideau_tissu as RT

doc = sc.doc
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
k = core.unit_factor(doc)
fautes, essais, messages = [], [0], []
GR.rs.MessageBox = lambda *a: messages.append(a[0])
core.ask_options = lambda s, v, d, *a: s["constrain"](v)       # la fenetre, validee telle quelle


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)
        print("ECHEC : " + texte.encode("utf-8"))


pt = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
pan = lambda *P: rg.Brep.CreatePlanarBreps(rg.PolylineCurve([pt(*p) for p in P + P[:1]]), 0.01)[0]
droit = lambda c, h: rg.Surface.CreateExtrusion(c, rg.Vector3d(0, 0, h * k)).ToBrep()
ARC = rg.ArcCurve(rg.Arc(pt(0, 0, 0.02), pt(1.3, 0.5, 0.02), pt(2.6, 0, 0.02)))
SURFACES = [
    (u"plan droit", pan((0, 0, 0.02), (1.8, 0, 0.02), (1.8, 0, 2.5), (0, 0, 2.5)), {}),
    (u"coupe en biais", pan((0, 0, 0.05), (2.0, 0, 0.95), (2.0, 0, 2.5), (0, 0, 2.5)), {"vantaux": 1, "tissu": "coton"}),
    (u"surface courbe", droit(ARC, 2.58), {"tissu": "velours", "tete": "tuyau", "profondeur": 0.13, "irregularite": 0.34}),
    (u"deux vantaux entrouverts", pan((0, 0, 0.02), (0, 2.4, 0.02), (0, 2.4, 2.6), (0, 0, 2.6)), {"ouverture": 0.55}),
    (u"voilage", pan((0, 0, 0.01), (1.4, 1.4, 0.01), (1.4, 1.4, 2.5), (0, 0, 2.5)), {"tissu": "voilage", "tete": "vague", "tringle": "rail", "profondeur": 0.075}),
    (u"tissu au sol", pan((5, 0, -0.15), (6.4, 0, -0.15), (6.4, 0, 2.5), (5, 0, 2.5)), {"tissu": "velours", "profondeur": 0.13, "finesse": "leger"}),
]
sol = doc.Objects.AddBrep(pan((-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)))
poses = {}
for nom, b, reg in SURFACES:
    verifie(b.IsValid, nom + u" : surface d'essai invalide")
    sid = doc.Objects.AddBrep(b)
    GR._memoire[:] = []
    t = time.time()
    GR.lire_surface(doc, sid)
    t1 = time.time()
    # sans simulation, sauf pour le rideau qui traine : le sol releve plus bas les ferait tous traîner
    oid = GR.creer(GR.spec(), (sid, None, str(sol)), dict(reg, chute="simulee" if nom == u"tissu au sol" else "calculee"))
    t2 = time.time()
    o = doc.Objects.FindId(oid) if oid else None
    if o is None:
        verifie(False, nom + u" : rien de pose (%s)" % messages[-1:])
        continue
    poses[nom] = (sid, oid)
    v = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
    ms = [g.Geometry for g in o.InstanceDefinition.GetObjects()]
    faces = sum(m.Faces.Count for m in ms)
    verifie(all(m.IsValid for m in ms) and sum(m.Faces.TriangleCount for m in ms) <= (0.08 * faces if nom == u"tissu au sol" else 0), nom + u" : maillage refuse, ou des triangles")
    verifie(ms[0].TextureCoordinates.Count == ms[0].Vertices.Count, nom + u" : image du tissu sans coordonnees")
    bb, bs = o.Geometry.GetBoundingBox(True), b.GetBoundingBox(True)
    verifie(abs(bb.Min.Z - max(0.0, bs.Min.Z)) < 0.6, nom + u" : bas a %.2f cm au lieu de %.2f" % (bb.Min.Z, bs.Min.Z))
    verifie(bb.Contains(bs.Center), nom + u" : rideau ailleurs que sa surface")
    t3 = time.time()
    GR._memoire[:] = []
    GR.spec()["apercu"](v)
    print("%-26s lecture %.2f s, pose %.2f s, apercu %.2f s, %d faces ; %s" % (nom.encode("utf-8"), t1 - t, t2 - t1, time.time() - t3, faces, GR.RT.annonce(GR.calcul(v)).encode("utf-8")))
    verifie(gdl_lien.etat(doc, o, str(sid))[0] == "ok", nom + u" : lien")

# la piece est du cote ou regarde la face
x = GR.lire_surface(doc, poses[u"plan droit"][0])[0]
n = doc.Objects.FindId(poses[u"plan droit"][0]).Geometry.Faces[0].NormalAt(0, 0)
g = RT.Ligne(x)
a, b = g.placer(0.5), g.placer(0.5, 1.0)
verifie(((b[0] - a[0]) * n.X + (b[1] - a[1]) * n.Y) > 0.9, u"avant du rideau : mauvais cote")

# la surface bouge, puis change de forme ; le sol monte, puis disparait
sid, oid = poses[u"plan droit"]
blocs = lambda: len([d for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted])
n0 = blocs()
b = doc.Objects.FindId(sid).Geometry.Duplicate()
b.Translate(rg.Vector3d(300, 40, 0))
doc.Objects.Replace(sid, b)
r = gdl_lien.mettre_a_jour(doc, [sid], False)
lie = lambda s: [o for o, _l in gdl_lien.objets_lies(doc, [s])]
o = lie(sid)[0]
verifie(r["regeneres"] == 1 and abs(o.InstanceXform.M03 - 300) < 0.01 and abs(o.InstanceXform.M13 - 40) < 0.01, u"surface deplacee : %s" % r)
doc.Objects.Replace(sid, pan((3, 0.4, 0.4), (5.2, 0.4, 0.02), (5.2, 0.4, 2.6), (3, 0.4, 2.6)))
r = gdl_lien.mettre_a_jour(doc, [sid], False)
o = lie(sid)[0]
bb = o.Geometry.GetBoundingBox(True)
verifie(r["regeneres"] == 1 and bb.Max.X > 515 and blocs() == n0, u"surface redessinee : %s, %d blocs au lieu de %d" % (r, blocs(), n0))
s2 = doc.Objects.FindId(sol).Geometry.Duplicate()
s2.Translate(rg.Vector3d(0, 0, 10))
doc.Objects.Replace(sol, s2)
r = gdl_lien.mettre_a_jour(doc, [sol], False)
verifie(r["regeneres"] == len(poses) and u"trai" in lie(sid)[0].Attributes.GetUserString("Rideau").replace(u"î", u"i"), u"sol monte de 10 cm : %s, %s" % (r, lie(sid)[0].Attributes.GetUserString("Rideau")))
doc.Objects.Delete(sol, True)
r = gdl_lien.mettre_a_jour(doc, None, False)
v = json.loads(lie(sid)[0].Attributes.GetUserString(core.USER_PARAMS))
verifie(not r["refus"] and abs(v["sol_objet"] - 0.10) < 1e-3, u"sol efface : son niveau est garde (%s, %s)" % (r, v["sol_objet"]))
verifie(gdl_lien.mettre_a_jour(doc, None, False)["regeneres"] == 0, u"rien n'a change : rien n'est refait")
doc.Objects.Replace(sid, pan((3, 0.4, 0), (5, 0.4, 0), (5, 1.4, 2.6), (3, 1.4, 2.6)))
r = gdl_lien.mettre_a_jour(doc, [sid], False)
verifie(len(r["refus"]) == 1 and len(lie(sid)) == 1 and "penche" in r["refus"][0], u"surface penchee : le rideau reste (%s)" % r)

# face d'un volume, surface trouee, surface retournee, extrusion, surface batie par interpolation
boite = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(pt(0, 5, 0), pt(3, 5.2, 2.7))).ToBrep())
fs = doc.Objects.FindId(boite).Geometry.Faces
i = [f.FaceIndex for f in fs if f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid).Y * (-1 if f.OrientationIsReversed else 1) < -0.9][0]
l, c = GR.lire_surface(doc, boite, i)
verifie(abs(RT.Ligne(l).longueur - 3.0) < 1e-6 and RT.Ligne(l).placer(1.0, 0.1)[1] < 5.0, u"face d'un mur : %s" % l)
verifie(u"plusieurs faces" in (GR.refus(doc, boite) or u""), u"volume entier : pas de face designee")
rond = rg.ArcCurve(rg.Circle(rg.Plane(pt(1, 0, 1.3), rg.Vector3d.YAxis), 0.3 * k))
bord = rg.PolylineCurve([pt(*p) for p in ((0, 0, 0), (2, 0, 0), (2, 0, 2.4), (0, 0, 2.4), (0, 0, 0))])
troue = max(rg.Brep.CreatePlanarBreps([bord, rond], 0.01), key=lambda q: q.Loops.Count)
if troue.Loops.Count == 2:                     # hors de Rhino, le trou n'est pas toujours retire
    l, c = GR.lire_surface(doc, doc.Objects.AddBrep(troue))
    verifie(len(c) == 2 and RT.Contour(c).troue, u"surface trouee : %d contours" % len(c))
else:
    print("saute : surface trouee (a voir dans Rhino)")
ext = doc.Objects.AddExtrusion(rg.Extrusion.Create(rg.LineCurve(pt(0, 0), pt(2, 0)), 250.0, False))
verifie(GR.refus(doc, ext) is None, u"extrusion : %s" % GR.refus(doc, ext))
onde = rg.Curve.CreateInterpolatedCurve([pt(0, 0), pt(1, 0.25), pt(2, 0), pt(3, 0.2)], 3)
haut = onde.DuplicateCurve()
q = [onde.PointAt(onde.Domain.ParameterAt(i / 2000.0)) for i in range(2001)]
vraie = sum(a.DistanceTo(b) for a, b in zip(q, q[1:])) / k        # GetLength rend 0 hors de Rhino
haut.Translate(rg.Vector3d(0, 0, 250))
b = rg.NurbsSurface.CreateRuledSurface(onde, haut).ToBrep()
sid = doc.Objects.AddBrep(b)
l, c = GR.lire_surface(doc, sid)
verifie(abs(RT.Ligne(l).longueur - vraie) < 0.003, u"surface ondulee : ligne de %.4f m au lieu de %.4f, %d points" % (RT.Ligne(l).longueur, vraie, len(l)))

# refus
for nom, b, mot in ((u"horizontale", pan((0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)), u"horizontale"),
                    (u"penchee", pan((0, 0, 0), (2, 0, 0), (2, 0.5, 2.4), (0, 0.5, 2.4)), u"penche de 12"),
                    (u"cylindre", rg.Cylinder(rg.Circle(pt(0, 0), 0.8 * k), 2.4 * k).ToBrep(False, False), u"tour complet"),
                    (u"etroite", pan((0, 0, 0), (0.1, 0, 0), (0.1, 0, 2.4), (0, 0, 2.4)), u"troite")):
    q = GR.refus(doc, doc.Objects.AddBrep(b)) or u""
    verifie(mot in q, u"%s : « %s »" % (nom, q))

# changer de type, puis modifier : meme place
sid, oid = poses[u"voilage"]
o = lie(sid)[0]
ch = gdl_type.Changeur(doc, o.Id, lambda: [], lambda c: GR.spec())
verifie(ch.outil == "RIDEAU" and ch.refus("RIDEAU:rideau") is None and ch.nature == gdl_type.SURFACE and ch.ecart is not None, u"changer de type : %s %s" % (ch.outil, ch.nature))
avant = o.InstanceXform
GR.core.options_ou_type = lambda s, v, d, c=None, b=None: (s, dict(v, tissu="lin", ouverture=0.3), None)
GR.core.rs.SelectObject = lambda i: None
nid = core.edit_object(GR.spec(), o.Id)
o = doc.Objects.FindId(nid)
v = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
verifie(v["ouverture"] == 0.3 and o.InstanceXform.Equals(avant) and gdl_lien.etat(doc, o, str(sid))[0] == "ok", u"modifier : meme place, toujours lie")
# embrasse : rectangle et point fixe suivis, rail fixe ou coulissant, rectangle deplace, refus
sid = doc.Objects.AddBrep(pan((0, 0, 0.02), (2, 0, 0.02), (2, 0, 2.5), (0, 0, 2.5)))
cadre = lambda x0, x1, z: rg.PolylineCurve([pt(x0, -0.2, z), pt(x1, -0.2, z), pt(x1, 0.12, z), pt(x0, 0.12, z), pt(x0, -0.2, z)])
rid = doc.Objects.AddCurve(cadre(-0.05, 0.98, 1.05))
devant = -1 if GR.RT.Ligne(GR.lire_surface(doc, sid)[0]).placer(0.0, 1.0)[1] < 0 else 1
emb = GR.embrasses_script(doc, sid, None, [(str(rid), pt(-0.12, -0.12 * devant, 1.05))])
GR._memoire[:] = []
t = time.time()
oid = GR.creer(GR.spec(), (sid, None, 0.0), dict(emb, finesse="leger", rail_g="fixe", rail_d="fixe"))
t = time.time() - t
o = doc.Objects.FindId(oid) if oid else None
verifie(o is not None, u"embrasse : rien de pose (%s)" % messages[-1:])
if o is not None:
    v = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
    ms = [g.Geometry for g in o.InstanceDefinition.GetObjects()]
    print("embrasse                   pose %.2f s, %d faces, %d triangles" % (t, sum(m.Faces.Count for m in ms), sum(m.Faces.TriangleCount for m in ms)))
    verifie(all(m.IsValid for m in ms), u"embrasse : maillage refuse")
    verifie(str(rid) in o.Attributes.GetUserString(gdl_lien.CLE_AUTRES), u"embrasse : rectangle non suivi")
    e = GR.calcul(v)["vantaux"]
    e = [q["embrasse"] for q in e if q["embrasse"]][0]
    verifie(abs(e["mur"] + 0.12) < 1e-3, u"embrasse : point fixe au mur (%s)" % e["mur"])
    z0 = v["embrasses"][0]["z"]
    doc.Objects.Replace(rid, cadre(-0.05, 0.98, 1.25))
    v2 = GR.relire(doc, v, v["origine"])
    verifie(abs(v2["embrasses"][0]["z"] - z0 - 0.20) < 1e-3 and abs(v2["embrasses"][0]["point"][2] - z0 - 0.20) < 1e-3, u"embrasse : rectangle remonte, point fixe compris")
    verifie(gdl_lien.etat(doc, o, str(sid))[0] != "ok", u"embrasse : le rectangle deplace doit refaire le rideau")
    doc.Objects.Delete(rid, True)
    v3 = GR.relire(doc, v2, v2["origine"])
    verifie(v3["embrasses"] == v2["embrasses"], u"embrasse : rectangle efface, place gardee")
    for c, mot in ((rg.LineCurve(pt(0, 0, 1), pt(1, 0, 1)), u"ferm"), (rg.PolylineCurve([pt(0, 0, 1), pt(1, 0, 1), pt(1, 0, 1.5), pt(0, 0, 1)]), u"horizontal")):
        try:
            GR.embrasses_script(doc, sid, None, [(str(doc.Objects.AddCurve(c)), None)])
            verifie(False, u"embrasse : pas de refus « %s »" % mot)
        except RT.Refus as ex:
            verifie(mot in u"%s" % ex, u"embrasse : refus « %s »" % ex)
print("RhinoCommon : %d essais, %d echec(s)" % (essais[0], len(fautes)))
System.Environment.Exit(1 if fautes else 0)
