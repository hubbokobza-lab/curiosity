#! python 3
# -*- coding: utf-8 -*-
"""Essai dans Rhino : blocs coupés au contour, calage et recouvrement d'une façade percée. Le banc hors de Rhino n'a pas de booléens.

    _-RunPythonScript "<dépôt>/tools/rhino_essai_blocs_coupes.py"

LOTS (variable d'environnement CURIOSITY_LOT, tous par défaut) : droite, ronde, reliefs, cadres, grand. Tout se passe dans un document sans fenêtre, refermé à la fin : rien n'est touché dans le document ouvert."""
from __future__ import division, print_function
import os
import shutil
import sys
import tempfile
import time
import traceback
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = 1000.0
TROUS = [(.8, .7, 1.7, 1.6)]


def charger():
    sys.path[:0] = [os.path.join(ICI, "rhino"), ICI]
    import curiosity
    import gdl_mur_rideau as MR
    if not os.path.abspath(MR.__file__).startswith(ICI):
        raise ValueError("un autre dossier de Curiosity est déjà chargé : " + MR.__file__)
    return curiosity, MR


def pave(a, b):
    return rg.Box(rg.BoundingBox(rg.Point3d(*[c * K for c in a]), rg.Point3d(*[c * K for c in b]))).ToBrep()


def cadre(x0, z0, x1, z1):
    return rg.PolylineCurve([rg.Point3d(x * K, 0, z * K) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1), (x0, z0))])


def perce(L, H, contours):
    b = max(rg.Brep.CreatePlanarBreps([cadre(0, 0, L, H)] + contours, .01), key=lambda q: q.GetArea())
    f = b.Faces[0]
    if f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid).Y > 0:
        b.Flip()
    return b


def essai(doc, curiosity, MR, lots):
    faits, fautes = [], []

    def verifie(ok, quoi):
        (faits if ok else fautes).append(quoi)
    doc.InstanceDefinitions.Add("Relief", "", rg.Point3d.Origin, [pave((0, 0, 0), (1, .02, 1)), pave((.3, -.04, .3), (.7, 0, .7))])
    doc.InstanceDefinitions.Add("Ouvert", "", rg.Point3d.Origin, [pave((0, 0, 0), (1, .02, 1)).Faces[0].DuplicateFace(False), pave((0, -.02, 0), (1, 0, 1))])
    creux = rg.Brep.CreateBooleanDifference([pave((0, 0, 0), (1, .06, 1))], [pave((-.1, .01, .1), (1.1, .05, .9))], .01)
    doc.InstanceDefinitions.Add("Creux", "", rg.Point3d.Origin, creux)
    m = rg.Mesh.CreateFromBox(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(K, .03 * K, K)), 2, 1, 2)
    m.Vertices.CombineIdentical(True, True)
    doc.InstanceDefinitions.Add("Maillage", "", rg.Point3d.Origin, [m])
    rond = rg.ArcCurve(rg.Circle(rg.Plane(rg.Point3d(1.5 * K, 0, 1.3 * K), rg.Vector3d.YAxis), .55 * K))

    def mur(brep, outil="mur-rideau", **r):
        oid = doc.Objects.AddBrep(brep)
        t0 = time.time()
        ids = curiosity.poser(outil, oid, **r)
        mid = doc.Objects.FindId(ids[0]).Attributes.GetUserString(MR.MR_ID)
        return MR.pieces_du_mur(doc, mid), time.time() - t0

    def panneaux(L):
        out = []
        for o in L:
            if o.Attributes.GetUserString(MR.MR_ROLE).startswith("panneau"):
                if isinstance(o, Rhino.DocObjects.InstanceObject):
                    for q in o.InstanceDefinition.GetObjects():
                        g = q.Geometry.Duplicate()
                        g.Transform(o.InstanceXform)
                        out.append((g, True))
                else:
                    out.append((o.Geometry, False))
        return out
    solide = lambda g: g.IsClosed if isinstance(g, rg.Mesh) else g.ToBrep().IsSolid if isinstance(g, rg.Extrusion) else g.IsSolid
    volume = lambda g: abs(rg.VolumeMassProperties.Compute(g).Volume) / K ** 3
    SANS = {"montant_src": "aucun", "traverse_src": "aucun", "bord": "", "largeurs": "600", "hauteurs": "500", "joint": 0.0, "bloc_bord": "couper"}
    F = u"mur-rideau:Façade"
    for nom, contours, aire in ((u"baie droite", [cadre(*q) for q in TROUS], 3 * 2.5 - .9 * .9), (u"baie ronde", [rond], 3 * 2.5 - 3.14159265 * .55 ** 2)):
        if nom.split()[-1] not in lots:
            continue
        # relief continu de 2 cm : le volume dit si rien n'est perdu ni étiré
        doc.InstanceDefinitions.Add("Plat " + nom, "", rg.Point3d.Origin, [pave((0, 0, 0), (1, .02, 1))])
        for outil in ("mur-rideau", F):
            L, t = mur(perce(3, 2.5, contours), outil, **dict(SANS, panneau_src="bloc:Plat " + nom, calage=0))
            P = panneaux(L)
            v = sum(volume(g) for g, _b in P)
            coupes = [g for g, b in P if not b]
            verifie(coupes and all(solide(g) for g, _b in P), u"%s, %s : %d blocs dont %d coupés, tous fermés (%.1f s)" % (nom, outil, len(P), len(coupes), t))
            # sans le départ « Façade », les panneaux s'arrêtent à 15 mm du bord et de la baie, avec ou sans coupe
            a = aire if outil == F else 2.97 * 2.47 - (.93 * .93 if nom.endswith("droite") else 3.14159265 * .565 ** 2)
            verifie(abs(v - a * .02) < .004 * a * .02, u"%s, %s : volume %.5f m3, attendu %.5f" % (nom, outil, v, a * .02))
    for bloc in ("Relief", "Creux", "Maillage") if "reliefs" in lots else ():
        for r in ({}, {"recouvrement": .05, "calage": 1}):
            L, t = mur(perce(3, 2.5, [cadre(*q) for q in TROUS]), F, **dict(SANS, panneau_src="bloc:" + bloc, **r))
            P = panneaux(L)
            n = len([1 for _g, b in P if not b])
            verifie(n and all(solide(g) for g, _b in P), u"%s %s : %d pièces, %d coupées, toutes fermées" % (bloc, sorted(r), len(P), n))
            dans = [1 for g, _b in P if g.GetBoundingBox(True).Min.X / K > .81 and g.GetBoundingBox(True).Max.X / K < 1.69 and g.GetBoundingBox(True).Min.Z / K > .71 and g.GetBoundingBox(True).Max.Z / K < 1.59]
            verifie(not dans, u"%s : rien dans la baie" % bloc)
    if "cadres" in lots:
        # avec des cadres
        L, t = mur(perce(3, 2.5, [cadre(*q) for q in TROUS]), **dict(SANS, montant_src="", traverse_src="", panneau_src="bloc:Relief"))
        P = panneaux(L)
        verifie([1 for _g, b in P if not b] and all(solide(g) for g, _b in P), u"avec montants et traverses : blocs coupés et fermés")
        # un bloc avec une surface ouverte ne se coupe pas : repli, dit, rien ne manque
        a, _t = mur(perce(3, 2.5, [cadre(*q) for q in TROUS]), **dict(SANS, panneau_src="bloc:Ouvert"))
        b, _t = mur(perce(3, 2.5, [cadre(*q) for q in TROUS]), **dict(SANS, panneau_src="bloc:Ouvert", bloc_bord="etirer"))
        verifie(len(a) == len(b) and all(isinstance(o, Rhino.DocObjects.InstanceObject) for o in a), u"bloc ouvert : étiré, comme sans le réglage")
        verifie(doc.InstanceDefinitions.Find("Relief").GetObjects().Length == 2, u"le bloc du dessin n'a pas changé")
    if "grand" in lots:
        # poids et vitesse d'un grand mur
        oid = rg.PlaneSurface(rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis), rg.Interval(0, 22 * K), rg.Interval(0, 10.5 * K)).ToBrep()
        L, t = mur(oid, F, largeurs="220", hauteurs="105", joint=.004, calage=0)
        faits.append(u"grand mur : %d pièces en %.1f s" % (len(L), t))
        # enregistré, rouvert, porteuses effacées : encore modifiable
        d = tempfile.mkdtemp()
        chemin = os.path.join(d, "grand.3dm")
        doc.WriteFile(chemin, Rhino.FileIO.FileWriteOptions())
        faits.append(u"fichier : %.1f Mo" % (os.path.getsize(chemin) / 1e6))
        doc2 = Rhino.RhinoDoc.OpenHeadless(chemin)
        try:
            sc.doc = doc2
            mid = L[0].Attributes.GetUserString(MR.MR_ID)
            P = MR.pieces_du_mur(doc2, mid)
            for o in [o for o in P if o.Attributes.GetUserString(MR.MR_PARAMS)]:
                doc2.Objects.Delete(o.Id, True)
            P = MR.pieces_du_mur(doc2, mid)
            t0 = time.time()
            ids = curiosity.modifier(P[0].Id, joint=.006)
            verifie(len(ids) == len(L) and MR.reglages_blocs(MR.pieces_du_mur(doc2, mid)[3])["joint"] == .006,
                    u"grand mur rouvert, porteuses effacées : modifié en %.1f s" % (time.time() - t0))
        finally:
            sc.doc = doc
            doc2.Dispose()
            shutil.rmtree(d)
    return faits, fautes


def main():
    lots = (os.environ.get("CURIOSITY_LOT") or "droite ronde reliefs cadres grand").split()
    avant, doc = sc.doc, Rhino.RhinoDoc.CreateHeadless(None)
    doc.ModelUnitSystem = Rhino.UnitSystem.Millimeters
    doc.ModelAbsoluteTolerance = .01
    sc.doc = doc
    try:
        faits, fautes = essai(doc, *(charger() + (lots,)))
    except Exception:
        faits, fautes = [], [traceback.format_exc()]
    finally:
        sc.doc = avant
        doc.Dispose()
    for t in faits:
        print("  " + t)
    for t in fautes:
        print("FAUTE : " + t)
    print("Blocs coupés : %d contrôles, %d faute(s)" % (len(faits) + len(fautes), len(fautes)))


if __name__ == "__main__":
    main()
