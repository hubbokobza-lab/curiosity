# -*- coding: utf-8 -*-
"""
Fauteuil 2 : portage du script 3D GDL de « Fauteuil 2 27 » (Archicad 28, CC BY 4.0,
(c) GRAPHISOFT). Objet adapté pour Rhino ; noms de paramètres et formules conservés.
Modifications : géométrie reconstruite avec RhinoCommon (arcs en pans coupés, pas de
coupes booléennes, macro fa_cushion remplacée par un volume arrondi).
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
import gdl_core as core
import gdl_teintes
from gdl_core import P

pt = rg.Point3d

# -- Paramètres (paramlist.xml) -------------------------------------------------
GENERAL = [
    P("A", "Largeur", "length", 0.6, 0.3),
    P("B", "Profondeur", "length", 0.6, 0.3),
    P("zzyzx", "Hauteur", "length", 0.8, 0.355),
]

TABS = [
    ("Dimensions et encombrement minimum", [
        P("gs_seat_height", "Hauteur siège", "length", 0.4, 0.2),
        P("gs_min_space", "Encombrement minimum", "title"),
        P("MSFront", "Espace minimum devant", "length", 0.03, 0.0),
        P("MSSide", "Espace minumum sur côtés", "length", 0.15, 0.0),
        P("MSRear", "Espace minimum derrière", "length", 0.3, 0.0),
    ]),
    ("Représentation", [
        P("gs_3D_representation", "Représentation 3D", "title"),
        P("gs_shadow", "Ombre", "bool", 1),
        P("gs_resol", "Résolution", "int", 18, 3),
        P("gs_material", "Surfaces", "title"),
        P("gs_frame_mat", "Cadre", "color", [70, 70, 75]),
        P("gs_seat_mat", "Siège", "color", [120, 130, 150]),
        P("gs_arm_mat", "Accoudoirs", "color", [160, 120, 80]),
    ]),
    ("Description", [
        P("gs_list_cost", "Coût", "real", 0),
        P("gs_list_manufacturer", "Fabricant", "string", ""),
        P("gs_list_note", "Note/Remarques", "string", ""),
        P("gs_list_location", "Emplacement", "string", ""),
        P("gs_list_accessories", "Accessoires", "string", ""),
        P("FM_Type", "Type de groupe", "string", ""),
        P("FM_InventoryNumber", "Numéro inventaire", "string", ""),
        P("FM_SerialNumber", "Numéro de série", "string", ""),
        P("FM_ProductionYear", "Année de production", "string", ""),
        P("FM_ObjectWeight", "Poids de l'objet", "real", 0),
        P("FM_ObjectWeightUnit", "Unité poids de l'objet", "string", ""),
        P("gs_list_custom1", "Utilisateur 1", "string", ""),
        P("gs_list_custom2", "Utilisateur 2", "string", ""),
        P("gs_list_custom3", "Utilisateur 3", "string", ""),
        P("gs_list_custom4", "Utilisateur 4", "string", ""),
        P("gs_list_custom5", "Utilisateur 5", "string", ""),
    ]),
]


def constrain(v):
    """Bornes issues de vl.gdl : values 'a','b' >= 0.3 ; zzyzx >= 0.355 ;
    gs_seat_height dans [0.2, zzyzx-0.155] ; gs_resol >= 3."""
    v["A"] = max(v["A"], 0.3)
    v["B"] = max(v["B"], 0.3)
    v["zzyzx"] = max(v["zzyzx"], 0.355)
    v["gs_seat_height"] = min(max(v["gs_seat_height"], 0.2), v["zzyzx"] - 0.155)
    v["gs_resol"] = max(int(v["gs_resol"]), 3)
    for n in ("MSFront", "MSSide", "MSRear"):
        v[n] = max(v[n], 0.0)
    return v


# -- Géométrie (3d.gdl, niveau de détail « détaillé ») ----------------------------
def build(v):
    a, b0, zz = v["A"], v["B"], v["zzyzx"]
    sh = v["gs_seat_height"]
    rr = 0.015
    t = math.radians(10)
    off = sh - 0.4
    b = b0 + off * math.tan(t)                       # b=b+(gs_seat_height-0.4)*TAN(10)
    bb = (b - 0.045) / (0.60 - 0.045)
    az = zz - 0.25 - 0.04 * math.sin(t)
    ax = az * math.tan(t)
    H = 0.25 + off                                   # hauteur sous l'assise
    frame, seat, arm = [gdl_teintes.rgb(v[q], g) for q, g in (("gs_frame_mat", "metal"), ("gs_seat_mat", "etoffe"), ("gs_arm_mat", "bois"))]
    parts = []

    # Plateau d'assise (extrude 7 ... épaisseur 0.03, angles avant en pans coupés)
    poly = [pt(-0.03, rr, H), pt(-0.03 - rr, 0, H), pt(-b, 0, H), pt(-b, a, H),
            pt(-0.03 - rr, a, H), pt(-0.03, a - rr, H)]
    parts.append((core.prism(poly, rg.Vector3d(0, 0, 0.03)), arm, "solid"))

    # Coussin d'assise (fa_cushion : a=b-ax-0.03*TAN(10), b=a-4*rr, h=0.12, r1=0.02)
    ca = b - ax - 0.03 * math.tan(t)
    parts.append((core.box(-ca, 0, 2 * rr, 2 * rr + (a - 4 * rr), H + 0.03, H + 0.03 + 0.12, 0.02),
                  seat, "solid"))

    # Coussin de dossier (add / roty -100 / rotx 180, h=0.04, r1=r2=0.01)
    ca2 = az / math.cos(t) - off * math.cos(t)
    cb = a - 4 * rr
    cush = core.box(0, ca2, 0, cb, 0, 0.04, 0.01)
    X = core.xf_mul(rg.Transform.Translation(-(b - ax), a - 2 * rr, H),
                    rg.Transform.Rotation(math.radians(-100), rg.Vector3d.YAxis, pt(0, 0, 0)),
                    rg.Transform.Rotation(math.radians(180), rg.Vector3d.XAxis, pt(0, 0, 0)))
    cush.Transform(X)
    parts.append((cush, seat, "solid"))

    # Profil de l'accotoir (liste put/tube de 3d.gdl), x,z relatifs
    prof = [(0.0, 0.28), (-0.016703 * bb, 0.37473), (-0.019742 * bb, 0.391962),
            (-0.031711 * bb, 0.424847), (-0.049209 * bb, 0.455153),
            (-0.071703 * bb, 0.481962), (-0.098511 * bb, 0.504456),
            (-0.128818 * bb, 0.521954), (-0.161703 * bb, 0.533923),
            (-0.196167 * bb, 0.54), (-0.213665 * bb, 0.54), (-b, 0.54)]

    for y in (rr, a - rr):
        # trajet en trois tronçons : montant droit, coude lissé, retour droit
        # (une seule interpolation sur tout le profil gonfle le tronçon long)
        pts = [pt(-0.045 + x, y, z + off) for (x, z) in prof]
        elbow = core.rg.Curve.CreateInterpolatedCurve(pts[:-1], 3)
        poly = core.rg.PolyCurve()
        poly.Append(core.rg.LineCurve(pt(-0.045, y, H), pts[0]))
        poly.Append(elbow)
        poly.Append(core.rg.LineCurve(pts[-2], pts[-1]))
        parts.append((core.pipe_curve(poly, rr), arm, "solid"))

    # Joues d'accotoir (prism_ de 2*rr d'épaisseur)
    side = [pt(-0.045 + x, 0, z + off) for (x, z) in prof] + [pt(-0.045 - b, 0, 0.28 + off)]
    for y0 in (0.0, a - 2 * rr):
        poly = [pt(p.X, y0, p.Z) for p in side]
        parts.append((core.prism(poly, rg.Vector3d(0, 2 * rr, 0)), arm, "solid"))

    # Pieds avant (cone incliné de alpha) et arrière (inclinés de 10°)
    al = math.atan(0.025 / H)
    xx = rr / math.cos(al) - rr
    xxx = (0.51 + 0.045 - H) * math.tan(t)
    al2 = math.atan(xxx / H)
    xx2 = rr / math.cos(al2) - rr
    for y in (rr, a - rr):
        x0 = -0.02 - xx
        parts.append((core.pipe_line(pt(x0, y, 0), pt(x0 - 0.025, y, H), rr), frame, "solid"))
        x1 = -(b - ax) - xxx + rr + xx2
        parts.append((core.pipe_line(pt(x1, y, 0), pt(x1 + xxx, y, H), rr), frame, "solid"))

    # Repère local GDL (rotz 270) -> repère global : x_g = y_l, y_g = -x_l
    R = rg.Transform.Rotation(math.radians(270), rg.Vector3d.ZAxis, pt(0, 0, 0))
    out = []
    for g, c, kind in parts:
        if g is not None:
            g = g.Duplicate()
            g.Transform(R)
        out.append((g, c, kind))

    # Encombrement minimum (courbe repère, repère global : avant = -y)
    f, s, r = v["MSFront"], v["MSSide"], v["MSRear"]
    rect = rg.Polyline([pt(-s, -f, 0), pt(a + s, -f, 0), pt(a + s, b0 + r, 0),
                        pt(-s, b0 + r, 0), pt(-s, -f, 0)]).ToNurbsCurve()
    out.append((rect, None, "guide"))
    return out


META = {
    "author": "Graphisoft (objet d'origine), adapté pour Rhino",
    "licence": "CC BY 4.0",
    "keywords": "mobilier résidentiel",
    "comment": "Fauteuil avec encombrement minimum.",
    "source": "Fauteuil 2 27, Archicad 28 (MainGUID ED14E973-9449-4043-AEAC-A0D833B1A824)",
}

SPEC = {
    "meta": META,
    "id": "GDL_Fauteuil2",
    "name": "Fauteuil 2",
    "dialog_title": "Options chaise",       # UI_dialog du ui.gdl
    "general": GENERAL,
    "tabs": TABS,
    "constrain": constrain,
    "build": build,
}
