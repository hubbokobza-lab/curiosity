# -*- coding: utf-8 -*-
"""Céramiques et verres posés avec le vrai RhinoCommon, seuls puis par une disposition.   Lancé par tools/test_terre.py."""
from __future__ import division, print_function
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
u = sys.argv[2] if len(sys.argv) > 2 else "cm"
doc.ModelUnitSystem, K = {"cm": (Rhino.UnitSystem.Centimeters, 100.0), "m": (Rhino.UnitSystem.Meters, 1.0)}[u]
doc.ModelAbsoluteTolerance = 1e-5 * K
import curiosity
import gdl_disposer
import gdl_matieres as MA
import gdl_terre as G
import terre_plan as C

fautes = []


def dit(ok, quoi):
    print((u"  ok      " if ok else u"  FAUTE   ") + quoi)
    if not ok:
        fautes.append(quoi)


def essai():
    for i, (c, nom) in enumerate(G.E.MODELES):
        oid = curiosity.poser("ceramique:" + c, (i * K, 0, 0))[0]
        o = doc.Objects.FindId(oid)
        b = o.Geometry.GetBoundingBox(True)
        t = C.taille(C.valeurs(c))
        dit(abs((b.Max.Z - b.Min.Z) / K - t[2]) < 0.004 and abs(b.Min.Z) < 1e-3 * K, u"%s : hauteur %.3f m, posé au sol" % (nom, (b.Max.Z - b.Min.Z) / K))
        ms = [p.Geometry for p in o.InstanceDefinition.GetObjects()]
        dit(all(m.IsValid and m.Faces.TriangleCount <= 0.08 * m.Faces.Count for m in ms), u"%s : %d maillage(s) acceptés, en quadrilatères" % (nom, len(ms)))
        mats = [doc.Materials[p.Attributes.MaterialIndex] for p in o.InstanceDefinition.GetObjects()]
        dit(all(m.Name.startswith("Curiosity") for m in mats), u"%s : matière %s" % (nom, ", ".join(sorted(set(m.Name for m in mats)))))
        if C.valeurs(c)["matiere"] in C.VERRES:
            dit(all(m.PhysicallyBased.Opacity < 0.7 for m in mats), nom + u" : transparent")
    oid = curiosity.poser("ceramique:tasse", (0, 3 * K, 0))[0]
    curiosity.modifier(oid, anse="", matiere="celadon", hauteur=0.10)
    o = [q for q in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectType.InstanceReference) if q.InsertionPoint.Y > 2 * K][0]
    b = o.Geometry.GetBoundingBox(True)
    dit(o.InstanceDefinition.ObjectCount == 1 and abs((b.Max.Z - b.Min.Z) / K - .1) < .004, u"une tasse modifiée : anse retirée, 10 cm de haut")
    reg = gdl_disposer.registre()
    dit(all(n in reg for _c, n in G.E.MODELES), u"les pièces sont proposées à la disposition")
    geo = gdl_disposer._executer(gdl_disposer.GEN + u"Bol", {"A": .20, "B": .20, "ZZYZX": .09}, 3)
    bb = geo[0][0].GetBoundingBox(True)
    dit(abs(bb.Max.X - bb.Min.X - .20) < .01 and abs(bb.Max.Z - .09) < .004, u"un bol à la taille demandée par la disposition")
    dit(len(MA.MATERIAUX) > 60, u"matières connues")


try:
    essai()
except Exception:
    fautes.append("arrêt")
    print(traceback.format_exc())
print("%d faute(s)" % len(fautes))
