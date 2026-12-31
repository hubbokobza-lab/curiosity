# -*- coding: utf-8 -*-
"""Pose des coussins avec le vrai RhinoCommon, dans un document sans fenêtre (tools/hors_rhino.py ; lancé par tools/test_coussins.py).
Une ligne « OK » ou « FAUX » par contrôle : pose sur un meuble, blocs, coutures, supports, reprise, forme modifiée, matières, refus."""
from __future__ import division, print_function
import io
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(ICI, "..", ".."))
sys.argv[1:] = [RACINE, "", ""]
chemin = os.path.join(ICI, "banc.py")
with io.open(chemin, encoding="utf-8") as f:
    t = f.read()
B = {"__name__": "banc", "__file__": chemin}
exec(compile(t[:t.rindex("\nmain()")].encode("utf-8"), chemin, "exec"), B)
import Rhino.Geometry as rg  # noqa: E402
import Rhino.DocObjects as rdo  # noqa: E402
import scriptcontext as sc  # noqa: E402
import gdl_coussin as CO  # noqa: E402
import gdl_core as core  # noqa: E402
import gdl_lien  # noqa: E402

doc = sc.doc
K = core.unit_factor(doc)


def dit(vrai, quoi):
    sys.stdout.write((u"%s %s\n" % (u"OK" if vrai else u"FAUX", quoi)).encode("utf-8"))
    sys.stdout.flush()


def pt(x, y, z=0.0):
    return rg.Point3d(x * K, y * K, z * K)


def rect(x, y, z, a, b):
    return rg.PolylineCurve([pt(x, y, z), pt(x + a, y, z), pt(x + a, y + b, z), pt(x, y + b, z), pt(x, y, z)])


def boite(x0, y0, z0, x1, y1, z1):
    return rg.Box(rg.BoundingBox(pt(x0, y0, z0), pt(x1, y1, z1))).ToBrep()


def bas(oid):
    return doc.Objects.FindId(oid).Geometry.GetBoundingBox(True).Min.Z / K


def valeurs(**k):
    s = CO.spec()
    return dict(core.defaults_of(s["tabs"], s["general"]), finesse="legere", **k)


def poser(formes, supports, **k):
    T, ko = CO.taches_de(doc, [doc.Objects.FindId(i) for i in formes], supports, valeurs(**k))
    r = CO.executer(doc, T, False)
    return r["faits"], ko + r["refus"]


# un meuble en bloc, imbriqué dans un autre bloc et déplacé : l'assise est à 0,42
a = rdo.ObjectAttributes()
i0 = doc.InstanceDefinitions.Add("Corps", "", rg.Point3d.Origin, [boite(0, 0, 0, 1.6, 0.85, 0.42), boite(0, 0.6, 0.42, 1.6, 0.85, 0.9)], [a, a])
i1 = doc.InstanceDefinitions.Add("Meuble", "", rg.Point3d.Origin, [rg.InstanceReferenceGeometry(doc.InstanceDefinitions[i0].Id, rg.Transform.Identity)], [a])
meuble = doc.Objects.FindId(doc.Objects.AddInstanceObject(i1, rg.Transform.Translation(3 * K, 2 * K, 0)))

surface = doc.Objects.Add(rg.Brep.CreateFromCornerPoints(pt(3.1, 2.1, 0.5), pt(3.55, 2.1, 0.5), pt(3.55, 2.55, 0.5), pt(3.1, 2.55, 0.5), 0.001))
cercle = doc.Objects.AddCircle(rg.Circle(pt(4.2, 2.3, 0.6), 0.22 * K))
faits, ko = poser([surface, cercle], [meuble], passepoil=1, bouton="centre")
dit(len(faits) == 2 and not ko, u"une surface et un cercle : deux coussins %s" % ko)
for n, i in enumerate(faits):
    dit(-0.006 < bas(i) - 0.42 < 0.012, u"coussin %d posé sur l'assise du bloc imbriqué (%.1f mm)" % (n + 1, 1000 * (bas(i) - 0.42)))
o = doc.Objects.FindId(faits[0])
Q = dict((q.Name, q) for q in o.InstanceDefinition.GetObjects())
dit(sorted(Q) == sorted([u"Dessus", u"Dessous", u"Passepoil", u"Boutons"]), u"quatre pièces nommées")
dit(all(q.Geometry.IsValid for q in Q.values()), u"maillages valides pour Rhino")
m = Q[u"Dessus"].Geometry.DuplicateMesh()
m.Append(Q[u"Dessous"].Geometry)
m.Vertices.CombineIdentical(True, True)
dit(m.IsClosed, u"dessus et dessous cousus : volume fermé")
faces = sum(q.Geometry.Faces.Count for q in Q.values())
tri = sum(q.Geometry.Faces.TriangleCount for q in Q.values())
dit(tri < 0.12 * faces and Q[u"Passepoil"].Geometry.IsClosed, u"%d faces, %d triangles, passepoil fermé" % (faces, tri))
T = [Q[u"Dessus"].Geometry.TextureCoordinates[i] for i in range(Q[u"Dessus"].Geometry.TextureCoordinates.Count)]
large = (max(t.X for t in T) - min(t.X for t in T)) * CO._cote_image(CO._couleur(valeurs(), "dessus"))
dit(abs(large - 0.45) < 1e-4, u"image du tissu à l'échelle vraie (%.3f m pour 0,45)" % large)

# un troisième posé au-dessus du premier : il ne le traverse pas
dessus = doc.Objects.Add(rect(3.12, 2.1, 0.75, 0.45, 0.45))
(trois,), ko = poser([dessus], [meuble])
dit(bas(trois) > 0.47, u"posé sur le coussin déjà là (dessous à %.3f)" % bas(trois))
v3 = CO._reglages(doc.Objects.FindId(trois))
dit(v3["ordre"] == 3 and "source" not in v3 and "recalculer" not in v3, u"ordre de pose enregistré")

# recalcul sans rien changer : le même coussin
nom = doc.Objects.FindId(trois).InstanceDefinition.Name
r = CO.recalculer(doc, [doc.Objects.FindId(trois)], None, False)
dit(doc.Objects.FindId(r["faits"][0]).InstanceDefinition.Name == nom, u"recalculé : même forme, même bloc")
trois = r["faits"][0]

# déplacé à la main puis recalculé : il retombe là où il est
doc.Objects.Transform(trois, rg.Transform.Translation(0.7 * K, 0, 0.3 * K), True)
r = CO.recalculer(doc, [doc.Objects.FindId(trois)], None, False)
trois = r["faits"][0]
bb = doc.Objects.FindId(trois).Geometry.GetBoundingBox(True)
dit(abs((bb.Min.X + bb.Max.X) / 2 / K - 4.045) < 0.04, u"déplacé : le plan suit (centre à %.3f)" % ((bb.Min.X + bb.Max.X) / 2 / K))

# la forme de départ change : seul son coussin est refait, au même endroit relatif
doc.Objects.Replace(surface, rg.Brep.CreateFromCornerPoints(pt(3.1, 2.1, 0.5), pt(3.7, 2.1, 0.5), pt(3.7, 2.45, 0.5), pt(3.1, 2.45, 0.5), 0.001))
res = gdl_lien.mettre_a_jour(doc, None, False)
dit(res["regeneres"] == 1 and res["ok"] == 2 and not res["refus"], u"forme modifiée : un coussin refait (%s)" % json.dumps(dict((c, q) for c, q in res.items() if c != "secondes")))
un = next(o for o in CO.coussins(doc) if CO._reglages(o)["ordre"] == 1)
bb = un.Geometry.GetBoundingBox(True)
dit(0.5 < (bb.Max.X - bb.Min.X) / K < 0.62, u"il a la nouvelle largeur (%.3f)" % ((bb.Max.X - bb.Min.X) / K))
dit(gdl_lien.mettre_a_jour(doc, None, False)["regeneres"] == 0, u"plus rien à refaire ensuite")

# matières seules
g = un.InstanceDefinition.GetObjects()[0].Geometry
n = CO._rehabiller(doc, un, dict(CO._reglages(un), tissu_dessus="anthracite"))
q = [q for q in doc.Objects.FindId(n).InstanceDefinition.GetObjects() if q.Name == u"Dessus"][0]
dit(tuple((q.Attributes.ObjectColor.R, q.Attributes.ObjectColor.G, q.Attributes.ObjectColor.B)) == CO.GM.TISSU_ANTHRACITE
    and q.Geometry.Vertices.Count == g.Vertices.Count, u"matière changée sans calcul")
dit(len([d for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Name.startswith("COUSSIN_")]) == 3, u"les blocs abandonnés sont effacés")

# refus
for quoi, geo in ((u"courbe ouverte", rg.LineCurve(pt(0, 0), pt(1, 0))), (u"volume", boite(0, 0, 0, 1, 1, 1)), (u"trop petit", rect(0, 0, 0, 0.03, 0.03)),
                  (u"pas plane", rg.PolylineCurve([pt(0, 0), pt(1, 0), pt(1, 1, 0.4), pt(0, 1), pt(0, 0)]))):
    x = CO.refus(doc, geo)
    dit(bool(x), u"refusé, %s : %s" % (quoi, x))
B_ = CO.build(valeurs(bouton="capiton", passepoil=1))
dit(len(B_) == 4 and all(p[0].IsValid for p in B_), u"aperçu de la fenêtre : %d pièces" % len(B_))
dit(True, u"FIN")
