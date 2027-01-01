#! python 3
# -*- coding: utf-8 -*-
"""Portes posées pour de bon dans Rhino, par curiosity.py : chaque type dans un mur droit, deux dans des murs courbes, une d'après une courbe ;
puis modifier, déplacer, supprimer, changer la courbe. Le mur doit rester un solide fermé, et perdre exactement ce que les portes lui prennent.

Dans un document VIDE à soi :  _-RunPythonScript ".../tools/rhino_essai_porte.py"
Tout est laissé en place, pour être regardé. Rapport : sc.sticky["curiosity_essai_porte"]. Réglage facultatif, dans sc.sticky :
« curiosity_essai_porte_doc », numéro du document (RuntimeSerialNumber) quand ce n'est pas l'actif."""
import math
import os
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(ICI, ".."))
for _p in (os.path.join(RACINE, "rhino"), RACINE):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)
_noms = set(f[:-3] for f in os.listdir(os.path.join(RACINE, "rhino")) if f.endswith(".py")) | {"gdl"}
for _n in [n for n in sys.modules if n.split(".")[0] in _noms]:
    del sys.modules[_n]

import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc

_numero = sc.sticky.get("curiosity_essai_porte_doc")
doc = Rhino.RhinoDoc.FromRuntimeSerialNumber(_numero) if _numero else Rhino.RhinoDoc.ActiveDoc
sc.doc = doc
import curiosity
import gdl_menuiserie as veille
import gdl_porte as G

K = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
fautes, rapport = [], []
H = 2.8


def controle(ok, quoi):
    if not ok:
        fautes.append(quoi)


def volume(i):
    g = doc.Objects.FindId(i).Geometry
    b = g if isinstance(g, rg.Brep) else g.ToBrep()
    controle(b.IsSolid and b.IsValid, "mur ouvert ou invalide")
    return rg.VolumeMassProperties.Compute(b).Volume / K ** 3


def droit(y, l, e):
    return doc.Objects.AddBrep(rg.Box(rg.BoundingBox(rg.Point3d(0, y * K, 0), rg.Point3d(l * K, (y + e) * K, H * K))).ToBrep())


def courbe(x, y, r, e):
    """Mur en arc d'un tiers de tour, creux vers le haut du plan ; sa face bombée regarde vers -y."""
    c = [rg.ArcCurve(rg.Arc(rg.Plane(rg.Point3d(x * K, y * K, 0), rg.Vector3d.ZAxis), q * K, math.radians(120))) for q in (r, r - e)]
    for q in c:
        q.Rotate(math.radians(-150), rg.Vector3d.ZAxis, rg.Point3d(x * K, y * K, 0))
    j = rg.Curve.JoinCurves([c[0], rg.LineCurve(c[0].PointAtEnd, c[1].PointAtEnd), c[1], rg.LineCurve(c[1].PointAtStart, c[0].PointAtStart)])[0]
    b = rg.Surface.CreateExtrusion(j, rg.Vector3d(0, 0, H * K)).ToBrep().CapPlanarHoles(doc.ModelAbsoluteTolerance)
    if b.SolidOrientation == rg.BrepSolidOrientation.Inward:
        b.Flip()
    return doc.Objects.AddBrep(b)


def porte(nom, mur, p, type_, courbe_=False, **reglages):
    avant, t = volume(mur), time.time()
    i = curiosity.poser("porte:" + type_, p if courbe_ else (mur, rg.Point3d(*[v * K for v in p])), **reglages)[0]
    t = time.time() - t
    o = doc.Objects.FindId(i)
    reg = G.reglages(o)
    perdu, r = avant - volume(mur), G.calcul(reg)
    voulu = aire(r["baie"]) * reg["mur"]
    # mur courbe : la baie est mesurée sur la face ; la poche du galandage s'ajoute
    marge = 0.06 if reg["guide"] else 0.002
    if type_ != "galandage":
        controle(abs(perdu - voulu) < marge * voulu, "%s : le mur perd %.4f m3 au lieu de %.4f" % (nom, perdu, voulu))
    for q in o.InstanceDefinition.GetObjects():
        if isinstance(q.Geometry, rg.Brep):
            controle(q.Geometry.IsSolid and q.Geometry.SolidOrientation == rg.BrepSolidOrientation.Outward, "%s : pièce ouverte ou à l'envers" % nom)
    rapport.append("%s : %s ; passage %.1f cm ; %d pièces ; %.1f s" % (nom, G.P.dire_sens(reg), 100 * r["passage"]["largeur"], o.InstanceDefinition.ObjectCount, t))
    return i


def aire(contour):
    L = G.C.points(contour)
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(L, L[1:] + L[:1]))) / 2


def suivre():
    """Ce que fait la veille à la fin d'un geste ; ici, le script n'en attend pas le tour."""
    v = sc.sticky[veille.VEILLE]
    for _ in range(3):
        v.faire()


def main():
    veille.veiller()
    a = droit(0, 21, 0.2)
    i1 = porte("battante fermée", a, (1.5, 0, 0), "battante")
    porte("battante ouverte, panneaux", a, (3.5, 0, 0), "battante", angle=60.0, mouvement="tire", decor="panneaux")
    porte("double tiercée vitrée", a, (6.0, 0, 0), "double", egaux=False, decor="vitre", rangs=4, angle=70.0, mouvement="tire", main="droite")
    porte("applique", a, (10.0, 0, 0), "applique", course=60.0)
    porte("passage cintré", a, (13.0, 0, 0), "passage", forme="cintre")
    porte("battante cintrée persiennée", a, (15.5, 0, 0), "battante", forme="cintre", decor="persienne", angle=30.0, mouvement="tire")
    porte("entrée, imposte et jours", a, (18.5, 0, 0), "battante", usage="entree", imposte=0.4, lateral="deux", decor="mivitre", poignee="tirage")
    b = droit(4, 6, 0.12)
    porte("galandage entrouvert", b, (2.0, 4, 0), "galandage", course=50.0)
    c, d = courbe(6, 16, 6, 0.25), courbe(16, 13, 3.5, 0.2)
    i2 = porte("battante, mur courbe de 6 m", c, (6, 10, 0), "battante", angle=45.0, mouvement="tire", decor="panneaux")
    porte("cintrée, mur courbe de 3,5 m", d, (16, 9.5, 0), "battante", forme="cintre", angle=45.0, mouvement="tire")
    e = droit(20, 8, 0.2)
    q = doc.Objects.AddCurve(rg.PolylineCurve([rg.Point3d(x * K, 20 * K, z * K) for x, z in ((1, 0), (2, 0), (2, 2.2), (1, 2.2), (1, 0))]))
    i3 = porte("d'après une courbe", e, q, "battante", True, angle=40.0, mouvement="tire")
    i4 = porte("à déplacer", e, (4.5, 20, 0), "battante")
    i5 = porte("à supprimer", e, (7.0, 20, 0), "battante")
    # après coup
    plein = 21 * 0.2 * H
    v = volume(a)
    curiosity.modifier(i1, vantail=1.03, angle=80.0, mouvement="tire", decor="vitre")
    controle(G.reglages(doc.Objects.FindId(i1))["vantail"] == 1.03 and v - volume(a) > 0.05, "modifier : réglages ou trou")
    curiosity.modifier(i2, vantail=0.93)
    controle(G.reglages(doc.Objects.FindId(i2))["vantail"] == 0.93, "modifier, mur courbe")
    v = volume(e)
    doc.Objects.Transform(i4, rg.Transform.Translation(0.4 * K, 0, 0), True)
    suivre()
    controle(abs(volume(e) - v) < 1e-5, "déplacer : le trou change de taille")
    m, p = doc.Objects.FindId(e).Geometry, rg.Point3d(4.15 * K, 20.1 * K, K)
    controle(m.IsPointInside(p, 1e-6, True) and not m.IsPointInside(p + rg.Vector3d(0.75 * K, 0, 0), 1e-6, True), "déplacer : le trou n'a pas suivi")
    doc.Objects.Delete(i5, True)
    suivre()
    controle(doc.Objects.FindId(e).Geometry.IsPointInside(rg.Point3d(7 * K, 20.1 * K, K), 1e-6, True), "supprimer : le mur n'est pas rebouché")
    doc.Objects.Replace(q, rg.PolylineCurve([rg.Point3d(x * K, 20 * K, z * K) for x, z in ((1, 0), (2.3, 0), (2.3, 2.3), (1, 2.3), (1, 0))]))
    suivre()
    controle(abs(G.reglages(doc.Objects.FindId(i3))["l"] - 1.3) < 1e-4, "courbe changée : la porte n'a pas suivi")
    controle(volume(a) < plein, "mur")
    doc.Views.Redraw()


try:
    main()
except Exception:
    fautes.append(traceback.format_exc())
rapport.append("%d faute(s)" % len(fautes))
sc.sticky["curiosity_essai_porte"] = "\n".join(rapport + fautes)
print(sc.sticky["curiosity_essai_porte"])
