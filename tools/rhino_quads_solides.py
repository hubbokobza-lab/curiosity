#! python 3
# -*- coding: utf-8 -*-
"""Combien de triangles restent aux solides (Brep) posés ? À lancer dans Rhino : _-RunPythonScript, une minute au plus.

N'écrit rien dans le document ouvert : tout se passe dans un document sans fenêtre, refermé à la fin. Pour chaque outil dont la
géométrie est un solide :
    Rhino   le maillage que Rhino ferait avec les réglages de gdl_maillage_leger
    posé    celui que porte le solide dans le document, donné par gdl_maillage_leger.finir
Une ligne « posé » incomplète ou égale à la ligne « Rhino » : la passe ne s'est pas faite. Rapport : quads_solides.txt, dans le dossier
temporaire de Rhino (affiché à la fin). Ne pas appeler CreateMeshes ici : il efface le maillage donné et le refait."""
from __future__ import division, print_function
import os
import sys
import tempfile
import time
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rhino")]
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import curiosity
import gdl_maillage_leger

LIMITE = 60.0


def cas(m):
    p = lambda x, y, z=0.0: rg.Point3d(x * m, y * m, z * m)
    ligne = rg.LineCurve(p(0, 0), p(3, 0))
    rect = rg.Rectangle3d(rg.Plane.WorldXY, 0.9 * m, 0.45 * m).ToNurbsCurve()
    mur = rg.NurbsSurface.CreateFromCorners(p(0, 0), p(3, 0), p(3, 0, 2.6), p(0, 0, 2.6))
    return [("escalier:droit", p(0, 0)), ("escalier:quart_balance", p(4, 0)), ("garde-corps", ligne), ("garde-corps:Fonte", ligne), ("cuisine", ligne),
            ("mur-rideau", mur), ("moulure", ligne), ("pieds", rect), ("cadre", p(0, 0))]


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


def compte(ms):
    return "%7d tri %7d quad" % (sum(m.Faces.TriangleCount for m in ms), sum(m.Faces.QuadCount for m in ms))


def main():
    avant, lignes, t0 = sc.doc, [], time.time()
    sc.doc = Rhino.RhinoDoc.CreateHeadless(None)
    try:
        attr = rdo.ObjectAttributes()
        gdl_maillage_leger.maillage_leger(sc.doc, attr)
        for nom, entree in cas(curiosity.core.unit_factor(sc.doc)):
            if time.time() - t0 > LIMITE:
                lignes.append("arrêt : une minute écoulée")
                break
            try:
                r = curiosity.poser(nom, entree)
                r = [r] if isinstance(r, System.Guid) else list(r)
                bs = solides([sc.doc.Objects.FindId(i).Geometry for i in r], set(), [])
                a = [m for b in bs for m in rg.Mesh.CreateFromBrep(b, attr.CustomMeshingParameters) or []]
                l = [f.GetMesh(rg.MeshType.Render) for b in bs for f in b.Faces]
                sans = sum(1 for m in l if m is None)
                lignes.append("%-26s Rhino  %s" % (nom, compte(a)))
                lignes.append("%-26s posé   %s%s" % ("", compte([m for m in l if m]), ", %d face(s) sur %d SANS maillage" % (sans, len(l)) if sans else ""))
            except Exception as ex:
                lignes.append("%-26s %s" % (nom, ex))
    finally:
        sc.doc.Dispose()
        sc.doc = avant
    f = os.path.join(tempfile.gettempdir(), "quads_solides.txt")
    with open(f, "w", encoding="utf-8") as h:
        h.write("\n".join(lignes))
    print("\n".join(lignes))
    print(f)


main()
