#! python 3
# -*- coding: utf-8 -*-
"""Quel réglage donne le moins de triangles aux solides (Brep) ? À lancer dans Rhino : _-RunPythonScript, une minute au plus.

N'écrit rien dans le document ouvert : tout se passe dans un document sans fenêtre, refermé à la fin. Pour chaque outil dont la
géométrie est un solide, maille ses pièces de quatre façons et compte triangles et quadrilatères :
    document   les réglages de rendu par défaut                léger    ceux de gdl_maillage_leger
    léger+réunis   puis gdl_quads.reunir sur le résultat       plan=1   faces planes à quatre côtés droits remplacées par une seule face
Dit aussi si un maillage donné par BrepFace.SetMesh est gardé une fois le solide dans le document : c'est la condition pour
employer les deux derniers. Rapport : quads_solides.txt, dans le dossier temporaire de Rhino (affiché à la fin)."""
from __future__ import division, print_function
import os
import sys
import tempfile
import time
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rhino")]
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import curiosity
import gdl_maillage_leger
import gdl_quads

LIMITE = 60.0


def cas(m):
    p = lambda x, y, z=0.0: rg.Point3d(x * m, y * m, z * m)
    ligne = rg.LineCurve(p(0, 0), p(3, 0))
    rect = rg.Rectangle3d(rg.Plane.WorldXY, 0.9 * m, 0.45 * m).ToNurbsCurve()
    return [("escalier:droit", p(0, 0)), ("escalier:quart_balance", p(4, 0)), ("garde-corps", ligne), ("cuisine", ligne),
            ("moulure", ligne), ("pieds", rect)]


def solides(ids, vus, out):
    for g in ids:
        if isinstance(g, rg.InstanceReferenceGeometry):
            if g.ParentIdefId not in vus:
                vus.add(g.ParentIdefId)
                solides([o.Geometry for o in sc.doc.InstanceDefinitions.FindId(g.ParentIdefId).GetObjects()], vus, out)
        elif isinstance(g, rg.Extrusion):
            out.append(g.ToBrep())
        elif isinstance(g, rg.Brep):
            out.append(g)
    return out


def quatre_droits(f):
    t = f.OuterLoop.Trims
    return f.Loops.Count == 1 and t.Count == 4 and f.IsPlanar(1e-3) and all(x.Edge is not None and x.Edge.IsLinear(1e-3) for x in t)


def compte(ms):
    return "%7d tri %7d quad" % (sum(m.Faces.TriangleCount for m in ms), sum(m.Faces.QuadCount for m in ms))


def main():
    avant, lignes, t0 = sc.doc, [], time.time()
    sc.doc = Rhino.RhinoDoc.CreateHeadless(None)
    try:
        attr = rdo.ObjectAttributes()
        gdl_maillage_leger.maillage_leger(sc.doc, attr)
        doc_p, leger_p = sc.doc.GetCurrentMeshingParameters(), attr.CustomMeshingParameters
        temoin = None
        for nom, entree in cas(curiosity.core.unit_factor(sc.doc)):
            if time.time() - t0 > LIMITE:
                lignes.append("arrêt : une minute écoulée")
                break
            try:
                r = curiosity.poser(nom, entree)
                bs = solides([sc.doc.Objects.FindId(i).Geometry for i in r], set(), [])
                a = [m for b in bs for m in rg.Mesh.CreateFromBrep(b, doc_p) or []]
                l = [m for b in bs for m in rg.Mesh.CreateFromBrep(b, leger_p) or []]
                lignes.append("%-26s document      %s" % (nom, compte(a)))
                lignes.append("%-26s léger         %s" % ("", compte(l)))
                u = [gdl_quads.reunir(m) for m in l]
                lignes.append("%-26s léger+réunis  %s" % ("", compte(u)))
                lignes.append("%-26s plan=1        %d faces sur %d à quatre côtés droits" % (
                    "", sum(1 for b in bs for f in b.Faces if quatre_droits(f)), sum(b.Faces.Count for b in bs)))
                temoin = temoin or (bs[0] if bs else None)
            except Exception as ex:
                lignes.append("%-26s %s" % (nom, ex))
        if temoin is not None:
            b = temoin.DuplicateBrep()
            for f in b.Faces:
                m = rg.Mesh()
                for x in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    m.Vertices.Add(f.PointAt(f.Domain(0).ParameterAt(x[0]), f.Domain(1).ParameterAt(x[1])))
                m.Faces.AddFace(0, 1, 2, 3)
                m.Normals.ComputeNormals()
                f.SetMesh(rg.MeshType.Render, m)
            o = sc.doc.Objects.FindId(sc.doc.Objects.AddBrep(b))
            if o is None:
                lignes.append("SetMesh : solide refusé par le document (valide : %s)" % b.IsValid)
            else:
                o.CreateMeshes(rg.MeshType.Render, sc.doc.GetCurrentMeshingParameters(), False)
                lignes.append("SetMesh : %d faces données, %s dans le document" % (b.Faces.Count, compte(list(o.GetMeshes(rg.MeshType.Render)))))
    finally:
        sc.doc.Dispose()
        sc.doc = avant
    f = os.path.join(tempfile.gettempdir(), "quads_solides.txt")
    with open(f, "w", encoding="utf-8") as h:
        h.write("\n".join(lignes))
    print("\n".join(lignes))
    print(f)


main()
