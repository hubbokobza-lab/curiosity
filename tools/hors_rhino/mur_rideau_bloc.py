# -*- coding: utf-8 -*-
# ruff: noqa: F821   (noms repris de mur_rideau_suit.py)
"""Panneau en bloc du dessin : il remplit sa case sans en dépasser, sur un mur courbe comme dans une case de travers.

    python3 -B tools/hors_rhino.py tools/hors_rhino/mur_rideau_bloc.py <dossier du code> <sortie.json>

Lancé par tools/test_mur_rideau_bloc.py. Le bloc : une plaque et, dans un bloc imbriqué, un relief ; une pièce verte par son calque, une rouge en propre."""
from __future__ import division, print_function
import io
import json
import os
import sys

CODE, SORTIE = sys.argv[1:3]
chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mur_rideau.py")
with io.open(chemin, encoding="utf-8") as f:
    t = f.read()
sys.argv = [sys.argv[0], CODE, "-", SORTIE]
t = t[:t.rindex("\nmain()")]
exec(compile(t.encode("utf-8") if str is bytes else t, chemin, "exec"))
B["preparer"]()
import Rhino.DocObjects as rdo
from System.Drawing import Color
import gdl_mur_rideau as MR

doc, res = sc.doc, {}
pave = lambda a, b: rg.Box(rg.BoundingBox(rg.Point3d(*[c * K for c in a]), rg.Point3d(*[c * K for c in b]))).ToBrep()
vert = doc.Layers.Add("vert", Color.FromArgb(10, 200, 30))
par_calque, rouge = rdo.ObjectAttributes(), rdo.ObjectAttributes()
par_calque.LayerIndex = vert
rouge.ObjectColor, rouge.ColorSource = Color.FromArgb(200, 10, 20), rdo.ObjectColorSource.ColorFromObject
# dessiné couché dans le plan XZ : X largeur, Z hauteur, Y épaisseur (l'extérieur du côté des Y négatifs)
relief = doc.InstanceDefinitions.Add("Relief", "", rg.Point3d.Origin, [pave((.3, -.04, .3), (.7, 0, .7))], [rouge])
n = doc.InstanceDefinitions.Add("Plaque", "", rg.Point3d.Origin, [pave((0, 0, 0), (1, .02, 1)), rg.InstanceReferenceGeometry(doc.InstanceDefinitions[relief].Id, rg.Transform.Identity)], [par_calque, rdo.ObjectAttributes()])

# la même plaque en maillage, un sommet par coin : pas un sommet au milieu de ses côtés
m = rg.Mesh()
for y in (0, .02):
    for x, z in ((0, 0), (1, 0), (1, 1), (0, 1)):
        m.Vertices.Add(x * K, y * K, z * K)
for q in ((0, 1, 2, 3), (7, 6, 5, 4), (1, 0, 4, 5), (2, 1, 5, 6), (3, 2, 6, 7), (0, 3, 7, 4)):
    m.Faces.AddFace(*q)
m.Unweld(0.2, True)
doc.InstanceDefinitions.Add("Maille", "", rg.Point3d.Origin, [m], [rouge])


def points(g):
    if isinstance(g, rg.Mesh):
        L = []                       # le long des arêtes : entre deux sommets, un bord droit quitte une case courbe
        for i in range(g.Faces.Count):
            f = g.Faces[i]
            q = [rg.Point3d(g.Vertices[j]) for j in ((f.A, f.B, f.C, f.D) if f.IsQuad else (f.A, f.B, f.C))]
            for a, b in zip(q, q[1:] + q[:1]):
                L += [a + (b - a) * (t / 4.0) for t in range(4)]
        return L
    return [e.PointAt(e.Domain.ParameterAt(q / 8.0)) for e in g.Edges for q in range(9)]


def mesurer(nom, mur, **reg):
    f = ONDES.get(mur) or (lambda x, z: 0.0)
    srf = surface(mur) if mur in ONDES else rg.NurbsSurface.CreateFromCorners(*[rg.Point3d(x * K, 0, z * K) for x, z in ((0, 0), (6, 0), (7.5, 3), (-1.5, 3))])
    b = srf.ToBrep()
    oid = doc.Objects.AddBrep(b)
    ids = curiosity.poser("mur-rideau", oid, **reg)
    out = {"panneaux": {}, "couleurs": [], "genres": {}}
    for i in ids:
        o = doc.Objects.FindId(i)
        role = o.Attributes.GetUserString(MR.MR_ROLE) or ""
        if not role.startswith("panneau"):
            continue
        L = dedans(o.InstanceDefinition, o.InstanceXform) if isinstance(o, rdo.InstanceObject) else [(o.Geometry.Duplicate(), o.Attributes, rg.Transform.Identity)]
        out["genres"][type(o.Geometry).__name__] = out["genres"].get(type(o.Geometry).__name__, 0) + 1
        for g, a, xf in L:
            g.Transform(xf)
            out["couleurs"].append([int(a.ObjectColor.R), int(a.ObjectColor.G), int(a.ObjectColor.B)])
            for p in points(g):
                x, y, z = p.X / K, p.Y / K, p.Z / K        # Surface.ClosestPoint ne répond rien hors de Rhino : la surface est connue par sa formule
                v = z / 3.0
                u = (x + 1.5 * v) / (6.0 + 3.0 * v) if mur == "trapeze" else x / 6.0
                out["panneaux"].setdefault(role, []).append([round(u, 5), round(v, 5), round(abs(y - f(x, z)), 4), round(x, 4), round(y, 4), round(z, 4)])
    out["couleurs"] = sorted(set(tuple(c) for c in out["couleurs"]))
    for i in list(ids) + [oid]:
        doc.Objects.Delete(i, True)
    res[nom] = out


vrai = mesurer


def mesurer(nom, mur, bloc="Plaque", **reg):
    vrai(nom + " verre", mur, **reg)            # le vitrage est découpé dans la surface : il dit où sont les coins de la case
    vrai(nom, mur, panneau_src="bloc:" + bloc, **reg)


H = {"largeurs": "%g" % (1.0 * K), "hauteurs": "%g" % (1.0 * K)}
try:
    mesurer("onde", "onde_uv", **H)
    mesurer("maillage", "onde_uv", "Maille", **H)
    mesurer("facettes", "onde_uv", mode=MR.MODE_FACETTE, forme=MR.FORME_PLANS, **H)
    mesurer("plan", "plan", **H)
    mesurer("proportions", "onde_uv", ajustement="proportions", **H)
    mesurer("trapeze", "trapeze", **H)
except Exception:
    import traceback
    res["echec"] = "%r" % traceback.format_exc()
with io.open(SORTIE, "wb") as f:
    f.write((u"%s" % json.dumps(res)).encode("utf-8"))
