# -*- coding: utf-8 -*-
"""Essai de la lecture IFC, sans Rhino. IfcOpenShell doit être installé (voir docs/ifc.md).

    python3 -B tools/test_ifc.py                     # fichier d'exemple fabriqué ici, puis contrôles
    python3 -B tools/test_ifc.py --grand 1000        # en plus, durée sur un fichier de 1000 murs percés
    python3 -B tools/test_ifc.py --ecrire essai.ifc  # garde le fichier d'exemple (pour l'essai dans Rhino)
    python3 -B tools/test_ifc.py --lire projet.ifc   # lit un vrai fichier et donne ses chiffres

L'exemple est en millimètres : mur 5 × 0,2 × 3 m percé d'une baie 1,2 × 1,2 m, dalle, fenêtre à deux
matières, un second mur sans matière à l'étage, une pièce (IfcSpace) à ignorer.
"""
from __future__ import print_function
import argparse, os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import ifc_lecture as L


class Exemple(object):
    """Fabrique un petit IFC4 avec les seules entités de base ; longueurs en mm."""
    def __init__(self):
        ios = L.charger()
        self.guid = ios.guid.new
        f = self.f = ios.file(schema="IFC4")
        self.zero = f.createIfcCartesianPoint((0., 0., 0.))
        self.contexte = f.createIfcGeometricRepresentationContext(
            None, "Model", 3, 1e-5, f.createIfcAxis2Placement3D(self.zero))
        unites = f.createIfcUnitAssignment([f.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE"),
                                            f.createIfcSIUnit(None, "PLANEANGLEUNIT", None, "RADIAN")])
        projet = f.createIfcProject(self.guid(), None, "Essai", None, None, None, None, [self.contexte], unites)
        bat = f.createIfcBuilding(self.guid(), None, "Bâtiment", ObjectPlacement=self.repere(0, 0, 0))
        self.rdc = f.createIfcBuildingStorey(self.guid(), None, "RDC", ObjectPlacement=self.repere(0, 0, 0))
        self.r1 = f.createIfcBuildingStorey(self.guid(), None, "R+1", ObjectPlacement=self.repere(0, 0, 3000))
        f.createIfcRelAggregates(self.guid(), None, None, None, projet, [bat])
        f.createIfcRelAggregates(self.guid(), None, None, None, bat, [self.rdc, self.r1])

    def repere(self, x, y, z, parent=None):
        p = self.f.createIfcAxis2Placement3D(self.f.createIfcCartesianPoint((float(x), float(y), float(z))))
        return self.f.createIfcLocalPlacement(parent, p)

    def boite(self, x, y, z, dx, dy, dz):
        f = self.f
        centre = f.createIfcAxis2Placement2D(f.createIfcCartesianPoint((x + dx / 2., y + dy / 2.)))
        profil = f.createIfcRectangleProfileDef("AREA", None, centre, float(dx), float(dy))
        base = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0., 0., float(z))))
        return f.createIfcExtrudedAreaSolid(profil, base, f.createIfcDirection((0., 0., 1.)), float(dz))

    def colorer(self, solide, r, v, b):
        f = self.f
        rendu = f.createIfcSurfaceStyleShading(f.createIfcColourRgb(None, r, v, b), 0.)
        f.createIfcStyledItem(solide, [f.createIfcSurfaceStyle("Matière", "BOTH", [rendu])])
        return solide

    def poser(self, classe, nom, repere, solides, etage=None):
        f = self.f
        forme = f.createIfcProductDefinitionShape(None, None, [
            f.createIfcShapeRepresentation(self.contexte, "Body", "SweptSolid", solides)])
        e = f.create_entity(classe, GlobalId=self.guid(), Name=nom, ObjectPlacement=repere, Representation=forme)
        if etage is not None:
            f.createIfcRelContainedInSpatialStructure(self.guid(), None, None, None, [e], etage)
        return e

    def percer(self, mur, repere, solide):
        baie = self.poser("IfcOpeningElement", "Baie", repere, [solide])
        self.f.createIfcRelVoidsElement(self.guid(), None, None, None, mur, baie)
        return baie

    def pset(self, element, nom, **valeurs):
        f = self.f
        props = [f.createIfcPropertySingleValue(k, None, f.create_entity(t, v), None) for k, (t, v) in valeurs.items()]
        jeu = f.createIfcPropertySet(self.guid(), None, nom, None, props)
        f.createIfcRelDefinesByProperties(self.guid(), None, None, None, [element], jeu)


def petit(x0=1000):
    """x0 : abscisse du mur en mm (l'essai dans Rhino le pose loin de l'origine)."""
    x = Exemple()
    f, r = x.f, x.repere(x0, 2000, 0)
    mur = x.poser("IfcWall", "Mur A", r, [x.colorer(x.boite(0, 0, 0, 5000, 200, 3000), 0.8, 0.4, 0.2)], x.rdc)
    x.pset(mur, "Pset_WallCommon", IsExternal=("IfcBoolean", True), FireRating=("IfcLabel", "REI 60"),
           ThermalTransmittance=("IfcThermalTransmittanceMeasure", 0.24))
    genre = f.createIfcWallType(x.guid(), None, "Béton 20", PredefinedType="STANDARD")
    f.createIfcRelDefinesByType(x.guid(), None, None, None, [mur], genre)
    baie = x.percer(mur, r, x.boite(1000, -50, 900, 1200, 300, 1200))
    cadre = x.colorer(x.boite(1000, 80, 900, 1200, 40, 100), 0.1, 0.1, 0.1)
    verre = x.colorer(x.boite(1000, 95, 1000, 1200, 10, 1100), 0.5, 0.7, 0.9)
    fenetre = x.poser("IfcWindow", "Fenêtre 1", r, [cadre, verre])  # étage connu par la baie seulement
    f.createIfcRelFillsElement(x.guid(), None, None, None, baie, fenetre)
    x.poser("IfcSlab", "Dalle", r, [x.colorer(x.boite(0, 0, -250, 5000, 4000, 250), 0.6, 0.6, 0.6)], x.rdc)
    x.poser("IfcWall", None, x.repere(x0, 2000, 3000), [x.boite(0, 0, 0, 5000, 200, 3000)], x.r1)
    x.poser("IfcSpace", "Pièce", r, [x.boite(0, 200, 0, 5000, 3800, 3000)], x.rdc)
    return f


def grand(n):
    x = Exemple()
    for i in range(n):
        r = x.repere(6000 * (i % 40), 5000 * (i // 40), 0)
        mur = x.poser("IfcWall", "Mur %d" % i, r, [x.boite(0, 0, 0, 5000, 200, 3000)], x.rdc)
        x.percer(mur, r, x.boite(1000, -50, 900, 1200, 300, 1200))
        x.pset(mur, "Pset_WallCommon", IsExternal=("IfcBoolean", True))
    return x.f


def volume(e):
    """Volume signé d'un maillage fermé, en m³ : juste seulement si toutes les faces sont bien tournées."""
    import numpy as np
    a, b, c = (e["sommets"][e["faces"][:, i]] for i in range(3))
    return float((a * np.cross(b, c)).sum() / 6)


def proche(a, b, tol=1e-6):
    return abs(a - b) < tol


def controler(f):
    produits, ecartes = L.trier(f)
    es = dict((e["nom"], e) for e in L.elements(f, produits))
    assert ecartes == {"IfcSpace": 1, "IfcOpeningElement": 1}, ecartes
    assert sorted(es) == ["Dalle", "Fenêtre 1", "IfcWall", "Mur A"], sorted(es)
    assert proche(L.unite(f), 0.001)
    mur, dalle, fen, haut = es["Mur A"], es["Dalle"], es["Fenêtre 1"], es["IfcWall"]
    # unités (mm -> m), repère monde, baie percée
    assert proche(volume(mur), 5 * .2 * 3 - 1.2 * .2 * 1.2), volume(mur)
    assert proche(volume(dalle), 5 * 4 * .25), volume(dalle)
    assert proche(volume(fen), 1.2 * .04 * .1 + 1.2 * .01 * 1.1), volume(fen)
    assert all(proche(a, b) for a, b in zip(mur["sommets"].min(axis=0), (1, 2, 0)))
    assert all(proche(a, b) for a, b in zip(haut["sommets"].max(axis=0), (6, 2.2, 6)))
    # rangement
    assert (mur["etage"], fen["etage"], haut["etage"]) == ("RDC", "RDC", "R+1"), (mur["etage"], fen["etage"])
    assert L.chemin_calque(mur, "IFC - x") == ("IFC - x", "IfcWall")
    assert L.chemin_calque(haut, "IFC - x", True) == ("IFC - x", "R+1", "IfcWall")
    # couleurs : celle du mur ; la fenêtre prend celle du verre, plus étendu ; rien sans matière
    assert mur["couleur"] == (204, 102, 51), mur["couleur"]
    assert fen["couleur"] == (128, 178, 230) or fen["couleur"] == (128, 179, 230), fen["couleur"]
    assert haut["couleur"] is None, haut["couleur"]
    # propriétés
    t = dict(L.textes(mur))
    assert t["Classe"] == "IfcWall" and t["Type"] == "Béton 20" and len(t["GlobalId"]) == 22, t
    assert t["Pset_WallCommon.IsExternal"] == "oui" and t["Pset_WallCommon.FireRating"] == "REI 60", t
    assert t["Pset_WallCommon.ThermalTransmittance"] == "0.24" and not any(k.endswith(".id") for k in t), t
    # classes ignorées au choix ; une classe mère écarte ses sous-classes
    assert L.lire_classes("IfcSpace, IfcWall;IfcSlab") == ("IfcSpace", "IfcWall", "IfcSlab")
    assert len(L.trier(f, ())[0]) == 6
    assert L.trier(f, ("ifcbuildingelement", "IfcSpace", "IfcOpeningElement"))[0] == []
    assert list(L.elements(f, [])) == []
    return len(es)


def chiffres(f, titre):
    t = time.time()
    produits, ecartes = L.trier(f)
    es = list(L.elements(f, produits))
    classes = {}
    for e in es:
        classes[e["classe"]] = classes.get(e["classe"], 0) + 1
    print("%s : %d éléments sur %d, %d triangles, %.2f s" % (
        titre, len(es), len(produits), sum(len(e["faces"]) for e in es), time.time() - t))
    print("  classes : %s ; ignorées : %s" % (classes, ecartes))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--grand", type=int, metavar="N")
    ap.add_argument("--ecrire", metavar="FICHIER")
    ap.add_argument("--lire", metavar="FICHIER")
    a = ap.parse_args()
    print("Python %d.%d, IfcOpenShell %s" % (sys.version_info[0], sys.version_info[1], L.charger().version))
    chemin = a.ecrire or os.path.join(tempfile.mkdtemp(), "essai.ifc")
    petit().write(chemin)
    t = time.time()
    n = controler(L.ouvrir(chemin))  # relu depuis le disque, comme dans Rhino
    print("Exemple : %d éléments, contrôles OK, %.2f s" % (n, time.time() - t))
    if a.ecrire:
        print("Écrit : " + os.path.abspath(chemin))
    if a.grand:
        chiffres(grand(a.grand), "Grand fichier")
    if a.lire:
        chiffres(L.ouvrir(a.lire), os.path.basename(a.lire))
