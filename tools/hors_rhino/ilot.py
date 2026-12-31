# -*- coding: utf-8 -*-
"""Îlots de cuisine posés d'après de vraies courbes de Rhino, hors de Rhino (tools/hors_rhino.py ; lancé par test_cuisine_ilot.py) :

    python3 -B tools/hors_rhino.py tools/hors_rhino/ilot.py <dossier du code> - -

Pose, bord du plan lisse et fermé, îlot refait quand sa courbe change, copie qui ne suit plus rien, courbe refusée."""
from __future__ import division, print_function
import math
import os
import sys
ICI = os.path.join(sys.argv[1], "tools", "hors_rhino", "banc.py")
exec(compile(open(ICI).read().split("def longueur(")[0].replace("# -*- coding: utf-8 -*-", ""), ICI, "exec"))

import json
import Rhino
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import scriptcontext as sc
import System
import gdl_core as core
import gdl_cuisine as K
import gdl_lien
import cuisine_ilot as CI
import gdl_type

doc = sc.doc
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
k = core.unit_factor(doc)
fautes, essais, messages = [], [0], []
K.rs.MessageBox = lambda *a: messages.append(a[0])


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)
        print("ECHEC : " + texte.encode("utf-8"))


pt = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
nurbs = lambda P, ferme: rg.Curve.CreateInterpolatedCurve([pt(*p) for p in list(P) + (P[:1] if ferme else [])], 3,
                                                         rg.CurveKnotStyle.ChordPeriodic if ferme else rg.CurveKnotStyle.Chord)
HARICOT = [(0.0, 0.0), (0.9, -0.12), (1.9, 0.0), (2.5, 0.55), (2.25, 1.2), (1.6, 1.25), (1.05, 1.02), (0.45, 1.2), (-0.2, 1.1), (-0.45, 0.55)]


def assemble(*c):
    return rg.Curve.JoinCurves(c, 0.001)[0]


COURBES = {
    u"rectangle": rg.PolylineCurve([pt(*p) for p in ((0, 0), (2.7, 0), (2.7, 1.1), (0, 1.1), (0, 0))]),
    u"L": rg.PolylineCurve([pt(*p) for p in ((0, 0), (2.8, 0), (2.8, 2.4), (1.75, 2.4), (1.75, 1.05), (0, 1.05), (0, 0))]),
    u"cercle": rg.ArcCurve(rg.Circle(pt(5, 3), 0.95 * k)),
    u"ellipse": rg.Ellipse(rg.Plane.WorldXY, 1.5 * k, 0.75 * k).ToNurbsCurve(),
    u"haricot": nurbs(HARICOT, True),
    u"demi-lune": assemble(rg.LineCurve(pt(-1.2, 0), pt(1.2, 0)), rg.ArcCurve(rg.Arc(pt(1.2, 0), pt(0, 1.2), pt(-1.2, 0)))),
    u"droite": rg.LineCurve(pt(1, 1), pt(3.4, 1)),
    u"arc": rg.ArcCurve(rg.Arc(pt(-1.6, 0), pt(0, -0.8), pt(1.6, 0))),
    u"S": nurbs([(0, 0), (0.9, 0.45), (1.8, 0), (2.7, -0.45), (3.6, 0)], False),
}
poses = {}
for nom in sorted(COURBES):
    crv = COURBES[nom]
    verifie(K.refus_ilot(crv, doc) is None, u"%s : refusée : %s" % (nom, K.refus_ilot(crv, doc)))
    cid = doc.Objects.AddCurve(crv)
    oid = K.creer(K.spec(K.ILOT), cid, {"sur_ilot": "deux", "teinte_facades": "noyer", "teinte_plan": "chene"})
    o = doc.Objects.FindId(oid) if oid else None
    if o is None:
        verifie(False, nom + u" : rien de posé")
        continue
    poses[nom] = (cid, o)
    v = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
    ps = K.ensemble(doc, o)
    plans = [g.Geometry for g in o.InstanceDefinition.GetObjects() if isinstance(g.Geometry, rg.Brep)]
    I = CI.de_valeurs(v)[0]
    # hors de Rhino, CreatePlanarBreps ne retire pas les trous : il rend une dalle et un bouchon par trou
    verifie(1 <= len(plans) <= 1 + len(I["trous"]) and all(b.IsSolid and b.IsValid for b in plans), nom + u" : plan de travail fermé")
    bord = K._bord_lisse(I["contour"], I["genres"])
    verifie(bord is not None and bord.IsClosed, nom + u" : bord continu")
    if bord is not None and crv.IsClosed:   # le bord suit la courbe dessinée
        loin = 0.0                          # Curve.ClosestPoint ne marche pas hors de Rhino : distance à une ligne brisée fine
        fin = [bord.PointAt(bord.Domain.ParameterAt(i / 4000.0)) for i in range(4000)]
        fin = [(q.X, q.Y) for q in fin]
        for i in range(200):
            p = crv.PointAt(crv.Domain.ParameterAt(i / 200.0)) - crv.PointAtStart
            loin = max(loin, CI.au_bord((p.X / k, p.Y / k), fin))
        verifie(loin < 0.001, nom + u" : le plan s'écarte de %.2f mm de la courbe" % (loin * 1000))
    xf, dep = o.InstanceXform, crv.PointAtStart
    verifie(dep.DistanceTo(rg.Point3d(xf[0, 3], xf[1, 3], xf[2, 3])) < 1e-6 * k, nom + u" : posé sur sa courbe")
    mailles = [g.Geometry for p in ps for g in p.InstanceDefinition.GetObjects() if isinstance(g.Geometry, rg.Mesh)]
    verifie(mailles and all(m.IsValid for m in mailles), nom + u" : maillages valides")
    print("%-10s %2d pieces, %3d maillages, %s" % (nom.encode("utf-8"), len(ps), len(mailles), CI.resume(I).encode("utf-8")))
    verifie(gdl_lien.etat(doc, o, str(cid))[0] == "ok", nom + u" : lié à sa courbe")

# la courbe change : l'îlot suit, pas sa copie, faite sans la courbe (gdl_lien.separer_copies)
cid, o = poses[u"rectangle"]
n = len(list(doc.Objects.GetObjectList(rdo.ObjectEnumeratorSettings())))
for p in K.ensemble(doc, o):
    xf = rg.Transform.Multiply(rg.Transform.Translation(0, 6 * k, 0), rg.Transform.Multiply(rg.Transform.Rotation(0.5, rg.Point3d.Origin), p.InstanceXform))
    doc.Objects.AddInstanceObject(p.InstanceDefinition.Index, xf, p.Attributes.Duplicate())
cuisine = o.Attributes.GetUserString(K.T_CUISINE)
verifie(len(K.ensemble(doc, o)) * 2 == len(K.pieces_de(doc, cuisine)), u"copie : deux exemplaires distingués")
doc.Objects.Replace(cid, rg.PolylineCurve([pt(*p) for p in ((0, 0), (3.6, 0), (3.6, 1.3), (0, 1.3), (0, 0))]))
r = gdl_lien.mettre_a_jour(doc, [cid], False)
verifie(r["regeneres"] == 1 and not r["refus"], u"courbe changée : %s" % r)
la = lambda p: p.Geometry.GetBoundingBox(True)
plans = [p for p in K.pieces_de(doc, cuisine) if p.Attributes.GetUserString(K.T_CLE) == "plan"]
copies = [p for p in doc.Objects.GetObjectList(rdo.ObjectEnumeratorSettings()) if p.Attributes.GetUserString(K.T_CLE) == "plan"
          and p.Attributes.GetUserString(K.T_CUISINE) != cuisine and not p.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE)]
verifie(len(plans) == 1 and len(copies) == 1, u"courbe changée : l'îlot et sa copie sont encore là")
larg = round((la(plans[0]).Max.X - la(plans[0]).Min.X) / k, 2)
verifie(larg == 3.6, u"courbe changée : largeur %s" % larg)
verifie(la(copies[0]).Min.Y > 5 * k, u"la copie garde sa place")
verifie(gdl_lien.mettre_a_jour(doc, [cid], False)["ok"] == 1, u"après la mise à jour, tout est à jour")

# une forme refusée ne touche pas à l'îlot posé
doc.Objects.Replace(cid, rg.PolylineCurve([pt(*p) for p in ((0, 0), (3.6, 0), (3.6, 0.2), (0, 0.2), (0, 0))]))
avant = len(K.pieces_de(doc, cuisine))
r = gdl_lien.mettre_a_jour(doc, [cid], False)
verifie(len(r["refus"]) == 1 and len(K.pieces_de(doc, cuisine)) == avant, u"forme refusée : l'îlot reste (%s)" % r)

# refus avec leur raison
penche = rg.PolylineCurve([pt(0, 0, 0), pt(2, 0, 0), pt(2, 1, 0.5), pt(0, 0, 0)])
verifie(u"plat" in (K.refus_ilot(penche, doc) or u""), u"courbe penchée refusée")
verifie(K.creer(K.spec(K.ILOT), doc.Objects.AddCurve(penche)) is None and messages and u"plat" in messages[-1], u"refus dit à l'écran")
verifie(u"recoupe" in (K.refus_ilot(rg.PolylineCurve([pt(*p) for p in ((0, 0), (2, 0), (0, 1.2), (2, 1.3), (0, 0))]), doc) or u""), u"contour croisé refusé")

# réglages changés à la fenêtre, puis type : l'îlot reste un îlot sur une courbe, jamais une cuisine de mur
cid, o = poses[u"haricot"]
K.core.options_ou_type = lambda s, v, d, c=None, b=None: (s, dict(v, repas="aucun", epaisseur=0.06), None)
K.rs.SelectObject = lambda i: None
nid = K.changer(o.Id)
v = json.loads(doc.Objects.FindId(nid).Attributes.GetUserString(core.USER_PARAMS)) if nid else {}
verifie(v.get("epaisseur") == 0.06 and v.get("contour") and gdl_lien.etat(doc, doc.Objects.FindId(nid), str(cid))[0] == "ok", u"réglages changés : même courbe, toujours lié")
ch = gdl_type.Changeur(doc, nid, lambda: [], lambda c: None)
verifie(ch.refus(u"CUISINE:Îlot") is None and ch.refus(u"CUISINE:Complète") is not None, u"haricot : pas de cuisine de mur (%s)" % ch.refus(u"CUISINE:Complète"))
cid, o = poses[u"droite"]
ch = gdl_type.Changeur(doc, o.Id, lambda: [], lambda c: K._spec_preset(c))
verifie(ch.refus(u"CUISINE:Sans hauts") is None, u"droite : une cuisine de mur est possible")
verifie(ch.reposer(u"CUISINE:Îlot", K.spec(K.ILOT), ch.valeurs) is not None and not K.pieces_de(doc, o.Attributes.GetUserString(K.T_CUISINE)),
        u"remplacement : l'ancien îlot est retiré")
print("RhinoCommon : %d essais, %d echec(s)" % (essais[0], len(fautes)))
System.Environment.Exit(1 if fautes else 0)
