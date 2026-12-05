# -*- coding: utf-8 -*-
"""Pose « au plafond » des luminaires suspendus.

Dans Archicad, l'origine d'un lustre, d'un spot ou d'un ventilateur de plafond est au plafond et
l'objet pend dessous ; on le pose avec une élévation. Posé tel quel sur un plan au sol dans Rhino,
il s'enfoncerait sous le plancher. Ici, on clique le point au sol sous le luminaire et Curiosity
place le point haut de l'objet à la hauteur sous plafond demandée (2,50 m par défaut, retenue
d'une pose à l'autre). La géométrie de l'objet n'est pas modifiée.

Règle (vérifiable, pas de liste de noms) : objet Archicad (pas d'éditeur) de la catégorie Lampes Intérieures ou Éclairage,
dont la géométrie, avec les valeurs choisies, est tout entière à la cote de l'origine ou dessous
(point haut à 1 cm près de z = 0, point bas sous z = 0), et qui n'est pas un luminaire mural
(nom contenant « mural » : appliques, réglettes murales, posées au mur et non au plafond).
"""
from __future__ import division, print_function, absolute_import
import math, unicodedata
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_core
import gdl_lib

CATEGORIES = (u"Lampes Intérieures", u"Éclairage")
TOL_M = 0.01                 # m : tolérance sur le point haut
CLE = "curiosity_hauteur_plafond"
DEFAUT_M = 2.50


def candidat(spec):
    """Vrai si la catégorie et le nom de l'objet relèvent de la pose au plafond (test rapide)."""
    nom = spec.get("id", "")
    if not nom.startswith(gdl_lib.PREFIX):
        return False
    nom = nom[len(gdl_lib.PREFIX):]
    if u"mural" in unicodedata.normalize("NFC", u"%s" % nom).lower():
        return False
    p = gdl_lib.library().find(nom)
    # objets Archicad seulement : les objets d'éditeurs (Rivage…) gardent leur propre convention
    if p is None or gdl_lib.provenance(p.path) != gdl_lib.ARCHICAD:
        return False
    return gdl_lib.categorie_of(nom) in CATEGORIES


def point_haut(geos):
    """(z haut, z bas) en mètres d'une liste de géométries, ou None."""
    bb = rg.BoundingBox.Empty
    for g in geos:
        b = g.GetBoundingBox(True)
        if b.IsValid:
            bb.Union(b)
    return (bb.Max.Z, bb.Min.Z) if bb.IsValid else None


def suspendu(spec, values):
    """Vrai si l'objet, avec ces valeurs, pend sous son origine (règle du module)."""
    if not candidat(spec):
        return False
    try:
        zz = point_haut([g for g, _rgb, _k in spec["build"](values)])
    except Exception:
        return False
    return zz is not None and zz[0] <= TOL_M and zz[1] < -TOL_M


def _haut_definition(doc, idx):
    """Point haut de la définition de bloc, en unités du document."""
    idef = doc.InstanceDefinitions[idx]
    bb = rg.BoundingBox.Empty
    for o in idef.GetObjects():
        b = o.Geometry.GetBoundingBox(True)
        if b.IsValid:
            bb.Union(b)
    return bb.Max.Z if bb.IsValid else 0.0


def hauteur_sous_plafond():
    """Demande la hauteur sous plafond en mètres ; None si annulé. Retenue pendant la session."""
    h = sc.sticky.get(CLE, DEFAUT_M)
    v = rs.GetReal("Hauteur sous plafond, en m (le luminaire est accroché au plafond)", h, 0.5, 50.0)
    if v is None:
        return None
    sc.sticky[CLE] = v
    return v


def create(spec):
    """Comme gdl_core.create_object, avec pose au plafond si l'objet pend sous son origine."""
    doc = sc.doc
    values = gdl_core.defaults_of(spec["tabs"], spec["general"])
    values = gdl_core.ask_options(spec, values, doc)
    if values is None:
        return
    if not suspendu(spec, values):
        return _poser(doc, spec, values, None)
    h = hauteur_sous_plafond()
    if h is None:
        return
    return _poser(doc, spec, values, h)


def _poser(doc, spec, values, h):
    idx, _name = gdl_core.ensure_definition(doc, spec, values)
    if h is None:
        pt = rs.GetPoint("Point d'insertion (origine = coin avant gauche)")
    else:
        pt = rs.GetPoint("Point au sol sous le luminaire (pose à %.2f m sous plafond)" % h)
    if pt is None:
        return
    ang = 0.0
    p2 = rs.GetPoint("Direction (Entrée = sans rotation)", base_point=pt)
    if p2 is not None:
        ang = math.atan2(p2[1] - pt[1], p2[0] - pt[0])
    z = pt[2]
    if h is not None:
        # point haut de l'objet à la hauteur sous plafond, au-dessus du point cliqué
        z = pt[2] + h * gdl_core.unit_factor(doc) - _haut_definition(doc, idx)
    xf = rg.Transform.Multiply(rg.Transform.Translation(pt[0], pt[1], z),
                               rg.Transform.Rotation(ang, rg.Vector3d.ZAxis, rg.Point3d.Origin))
    attr = rdo.ObjectAttributes()
    gdl_core._tag(attr, spec, values)
    oid = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Views.Redraw()
    return oid
