# -*- coding: utf-8 -*-
"""
Pose des portes et fenêtres Archicad dans un mur.

Repère GDL d'une porte ou fenêtre : x le long du mur (centré sur l'ouverture), y vers le haut,
z dans l'épaisseur du mur (z = 0 : face côté ouverture). gdl_lib tourne la géométrie pour que
le bloc soit en z vers le haut : x le long du mur, y vers l'extérieur de la face côté ouverture,
le mur occupe y dans [-épaisseur, 0].

Trois façons de donner le mur :
  - un solide (polysurface, extrusion) : on clique sur sa face côté ouverture ; l'épaisseur
    est mesurée et le mur est percé ;
  - deux lignes (les deux faces du mur en plan) : la première est la face côté ouverture ;
  - une épaisseur saisie, puis deux points le long de la face et un clic côté ouverture.
Sans solide à percer (ou si le percement échoue), le volume d'ouverture est posé sur le
calque « GDL Ouvertures ».
"""
from __future__ import division, print_function, absolute_import
import math
import unicodedata
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
from System.Drawing import Color
import gdl_core as core
import gdl_mur_plan

OUVERTURES = "GDL Ouvertures"
EPAISSEURS = ("wall_thickness", "wall_start_thickness", "wall_end_thickness")


def est_fenetre(path):
    low = unicodedata.normalize("NFC", path).lower().replace("\\", "/")
    if est_frasui(path):
        return not low.rsplit("/", 1)[-1].startswith("porte")
    return "fenêtres" in low or "/windows/" in low


def est_frasui(path):
    """Menuiserie de la bibliothèque FRA-SUI : décrit elle-même son trou, cadre en retrait dans le mur."""
    return "fra-sui" in path.lower()


RETRAIT_FRASUI = 0.10   # m, de la face extérieure du mur au cadre (WIDO_SILL d'Archicad)


def retrait_defaut(path):
    if not est_frasui(path) or "/porte int" in unicodedata.normalize("NFC", path).lower().replace("\\", "/"):
        return 0.0
    return RETRAIT_FRASUI


def vers_z_haut():
    """Repère GDL des portes et fenêtres (y vers le haut) -> repère du bloc (z vers le haut)."""
    return rg.Transform.Rotation(math.pi / 2, rg.Vector3d.XAxis, rg.Point3d.Origin)


# ----------------------------------------------------------------------------
# Lecture du mur
# ----------------------------------------------------------------------------
def _horiz(v):
    v = rg.Vector3d(v.X, v.Y, 0)
    return v if v.Unitize() else None


def _brep_of(oid):
    o = sc.doc.Objects.FindId(oid)
    g = o.Geometry if o else None
    if isinstance(g, rg.Extrusion):
        g = g.ToBrep(True)
    return g if isinstance(g, rg.Brep) else None


def mur_solide(brep, pt):
    """Face cliquée -> (origine sur la face, normale sortante horizontale, épaisseur) ou None."""
    tol = sc.doc.ModelAbsoluteTolerance
    res = brep.ClosestPoint(pt, 0.0)
    if not res or not res[0]:
        return None
    cp, normal = res[1], res[5]
    n = _horiz(normal)
    if n is None:
        return None
    # normale sortante : un petit pas vers -n doit être dans la matière
    pas = max(10 * tol, 1e-3 * brep.GetBoundingBox(True).Diagonal.Length)
    if brep.IsSolid and not brep.IsPointInside(cp - n * pas, tol, False):
        n = -n
    # épaisseur : rayon vers l'intérieur, premier point de sortie après la face
    longueur = brep.GetBoundingBox(True).Diagonal.Length * 2
    ligne = rg.LineCurve(cp + n * pas, cp - n * longueur)
    ok, _crv, pts = Rhino.Geometry.Intersect.Intersection.CurveBrep(ligne, brep, tol)
    ds = sorted((cp - p) * n for p in (pts or []))
    ds = [d for d in ds if d > 10 * tol]
    if not ds:
        return None
    return cp, n, ds[0]


def mur_lignes(l1, l2, pt):
    """Deux lignes (faces du mur en plan), l1 côté ouverture, pt sur l1 -> (origine, normale, épaisseur)."""
    c1 = rs.coercecurve(l1)
    c2 = rs.coercecurve(l2)
    t = c1.ClosestPoint(pt)[1]
    o = c1.PointAt(t)
    u = _horiz(c1.TangentAt(t))
    q = c2.PointAt(c2.ClosestPoint(o)[1])
    n = rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, u)
    e = (q - o) * n
    if e < 0:
        e = -e
    else:
        n = -n
    return o, n, e


# ----------------------------------------------------------------------------
# Pose
# ----------------------------------------------------------------------------
def repere(origine, n):
    """Repère du bloc : x le long du mur, y = normale sortante côté ouverture, z vertical."""
    u = rg.Vector3d.CrossProduct(n, rg.Vector3d.ZAxis)
    return rg.Transform.ChangeBasis(rg.Plane(origine, u, n), rg.Plane.WorldXY)


def volume_ouverture(values, epaisseur, k, pied=None):
    """Boîte d'ouverture dans le repère du bloc (unités du document), un peu plus épaisse que le mur ;
    prolongée sous le pied du mur si elle s'y arrête (voir volumes_trous)."""
    lg = float(values.get("ac_wallhole_width") or values.get("A") or values.get("a") or 1.0) * k
    ht = float(values.get("ac_wallhole_height") or values.get("B") or values.get("b") or 1.0) * k
    m = 0.01 * k
    box = rg.Box(rg.Plane.WorldXY, rg.Interval(-lg / 2, lg / 2), rg.Interval(-epaisseur - m, m), rg.Interval(-0.02 * k if pied is not None and abs(pied) < 0.005 else 0, ht))
    return box.ToBrep()


def extruder(cotes, v):
    """Volume fermé d'un contour plan [courbes bout à bout] poussé de v (perpendiculaire au contour), avec une face par côté. Une
    polyligne extrudée d'un bloc par Surface.CreateExtrusion donne une seule face pliée, dont Rhino lisse l'ombrage aux angles."""
    contour = rg.PolyCurve()
    for c in cotes:
        contour.Append(c)
    contour.MakeClosed(1e-6)
    e = rg.Extrusion.Create(contour, v.Length, True)
    if e is not None and e.PathTangent * v < 0:      # l'extrusion suit la normale du contour, dont le sens dépend de son tracé
        e = rg.Extrusion.Create(contour, -v.Length, True)
    return e.ToBrep(True) if e is not None else None


def volumes_trous(trous, k, pied=None):
    """Trous décrits par l'objet (gdl.scene.ouvertures) -> solides dans le repère du bloc.
    pied (m) : hauteur du pied du mur dans ce repère ; un trou qui s'y arrête est prolongé dessous, sinon
    sa base se confond avec la face inférieure du mur et la soustraction rend un mur ouvert."""
    out = []
    for pts, z0, z1 in gdl_mur_plan.regrouper(trous, pied):
        P = lambda p: rg.Point3d(p[0] * k, -z0 * k, p[1] * k)
        b = extruder([rg.LineCurve(P(c[0]), P(c[1])) if len(c) == 2 else rg.ArcCurve(rg.Arc(P(c[0]), P(c[1]), P(c[2])))
                      for c in gdl_mur_plan.cotes(pts)], rg.Vector3d(0, -(z1 - z0) * k, 0))
        if b is None or not b.IsSolid:
            continue
        if b.SolidOrientation == rg.BrepSolidOrientation.Inward:
            b.Flip()
        out.append(b)
    return out


def _calque_ouvertures(doc):
    idx = doc.Layers.FindByFullPath(OUVERTURES, -1)
    if idx < 0:
        lay = rdo.Layer()
        lay.Name = OUVERTURES
        lay.Color = Color.FromArgb(200, 120, 60)
        idx = doc.Layers.Add(lay)
    return idx


def _soustraire(mur, trous, tol, solide):
    """Mur moins les volumes, un par un, sinon leur réunion ; None si le résultat n'est pas un seul volume sain."""
    def bon(res):
        return bool(res) and len(res) == 1 and res[0].IsValid and (res[0].IsSolid or not solide)

    brep = mur
    for trou in trous:
        res = rg.Brep.CreateBooleanDifference(brep, trou, tol)
        if not bon(res):
            break
        brep = res[0]
    else:
        return brep
    union = rg.Brep.CreateBooleanUnion(trous, tol) if len(trous) > 1 else None
    if union:
        res = rg.Brep.CreateBooleanDifference([mur], list(union), tol)
        if bon(res):
            return res[0]
    return None


def percer(doc, mur_id, trous):
    """Perce le mur (solide) d'un ou plusieurs volumes ; renvoie True si le mur a été remplacé."""
    if isinstance(trous, rg.Brep):
        trous = [trous]
    brep = _brep_of(mur_id)
    if brep is None:
        return False
    tol = doc.ModelAbsoluteTolerance
    solide = brep.IsSolid
    brep = _soustraire(brep, trous, tol, solide)
    if brep is None:
        return False
    if len(trous) > 1:
        brep.MergeCoplanarFaces(tol)
    return doc.Objects.Replace(mur_id, brep)


def demander_mur(path):
    """Interroge l'utilisateur. Renvoie (origine, normale, épaisseur, id du mur ou None) ou None."""
    mur = rs.GetObject("Mur hôte : polysurface ou extrusion (Entrée : deux lignes ou épaisseur)",
                       rs.filter.polysurface | rs.filter.extrusion | rs.filter.surface)
    if mur:
        brep = _brep_of(mur)
        if brep is None:
            return None
        # rhinoscriptsyntax n'a pas de GetPointOnObject : point contraint au mur par RhinoCommon.
        gp = Rhino.Input.Custom.GetPoint()
        gp.SetCommandPrompt("Position de l'ouverture, sur la face du mur côté ouverture")
        gp.Constrain(brep, -1, -1, False)
        if gp.Get() != Rhino.Input.GetResult.Point:
            return None
        pt = gp.Point()
        r = mur_solide(brep, rg.Point3d(pt))
        if r is None:
            rs.MessageBox("Impossible de mesurer l'épaisseur du mur à cet endroit.")
            return None
        o, n, e = r
        base = brep.GetBoundingBox(True).Min.Z
        return rg.Point3d(o.X, o.Y, base), n, e, mur
    mode = rs.GetString("Mur sans volume", "Lignes", ["Lignes", "Epaisseur"])
    if mode is None:
        return None
    if mode.lower().startswith("l"):
        l1 = rs.GetObject("Ligne de la face côté ouverture", rs.filter.curve)
        if not l1:
            return None
        l2 = rs.GetObject("Ligne de l'autre face du mur", rs.filter.curve)
        if not l2:
            return None
        pt = rs.GetPointOnCurve(l1, "Position de l'ouverture sur la première ligne")
        if pt is None:
            return None
        o, n, e = mur_lignes(l1, l2, rg.Point3d(pt))
        return o, n, e, None
    k = core.unit_factor(sc.doc)
    e = rs.GetReal("Épaisseur du mur (%s)" % core.unit_label(sc.doc), 0.2 * k, 0.001 * k)
    if e is None:
        return None
    p1 = rs.GetPoint("Position de l'ouverture, sur la face du mur côté ouverture")
    if p1 is None:
        return None
    p2 = rs.GetPoint("Direction du mur", base_point=p1)
    if p2 is None:
        return None
    u = _horiz(rg.Point3d(p2) - rg.Point3d(p1))
    if u is None:
        return None
    n = rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, u)
    p3 = rs.GetPoint("Cliquer du côté de l'ouverture", base_point=p1)
    if p3 is not None and (rg.Point3d(p3) - rg.Point3d(p1)) * n < 0:
        n = -n
    return rg.Point3d(p1), n, e, None


def poser(spec, values=None, mur=None, allege=None, inverse=False, retrait=None):
    """Pose une porte ou fenêtre. mur : (origine, normale, épaisseur, id) et allege (m) évitent les questions ;
    inverse : symétrie gauche / droite (sens d'ouverture) ; retrait (m) : cadre FRA-SUI en retrait de la
    face cliquée, qui est alors la face extérieure du mur."""
    doc = sc.doc
    k = core.unit_factor(doc)
    path = spec.get("path", "")
    if values is None:
        values = core.defaults_of(spec["tabs"], spec["general"])
        values = core.ask_options(spec, values, doc)
        if values is None:
            return None
    if mur is None:
        mur = demander_mur(path)
        if mur is None:
            return None
    o, n, e, mur_id = mur
    if allege is None:
        defaut = 0.9 if est_fenetre(path) else 0.0
        r = demander_allege(doc, defaut * k, inverse)
        if r is None:
            return None
        allege, inverse = r
    else:
        allege *= k
    values = dict(values)
    for key in EPAISSEURS:
        values[key] = round(e / k, 6)
    frasui = est_frasui(path)
    if retrait is None:
        retrait = retrait_defaut(path)
    if frasui:
        values["wido_sill"] = retrait
    idx, _name = core.ensure_definition(doc, spec, values)
    xf = repere(rg.Point3d(o.X, o.Y, o.Z + allege) - n * (retrait * k), n)
    if inverse:  # symétrie gauche / droite : la porte s'ouvre de l'autre côté (mêmes dimensions)
        xf = xf * rg.Transform.Mirror(rg.Plane.WorldYZ)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec, values)
    oid = doc.Objects.AddInstanceObject(idx, xf, attr)
    trous = []
    mur_brep = _brep_of(mur_id) if mur_id is not None else None
    pied = None if mur_brep is None else (mur_brep.GetBoundingBox(True).Min.Z - o.Z - allege) / k
    if frasui:
        trous = volumes_trous(spec["trous"](values, e / k, retrait), k, pied)
    trous = trous or [volume_ouverture(values, e, k, pied)]
    for trou in trous:
        trou.Transform(xf)
        if trou.SolidOrientation == rg.BrepSolidOrientation.Inward:
            trou.Flip()   # la symétrie retourne le volume
    if not (mur_id is not None and percer(doc, mur_id, trous)):
        a = rdo.ObjectAttributes()
        a.LayerIndex = _calque_ouvertures(doc)
        for trou in trous:
            doc.Objects.AddBrep(trou, a)
        if mur_id is not None:
            print("Curiosity : percement du mur impossible, volume d'ouverture posé sur le calque « %s »." % OUVERTURES)
    doc.Views.Redraw()
    print("Curiosity : %s posée%s. Le trou du mur ne suit pas les modifications de l'objet : "
          "pour le déplacer ou changer sa taille, annuler (Ctrl+Z) puis reposer."
          % (spec.get("name", "ouverture"), ", ouverture inversée" if inverse else ""))
    return oid


def demander_allege(doc, defaut, inverse=False):
    """Hauteur d'allège, avec l'option Ouverture (normale / inversée). Renvoie (allège, inversé) ou None."""
    import Rhino.Input.Custom as ric
    gn = ric.GetNumber()
    gn.SetCommandPrompt("Hauteur d'allège depuis le bas du mur (%s)" % core.unit_label(doc))
    gn.SetDefaultNumber(defaut)
    gn.AcceptNothing(True)
    opt = Rhino.Input.Custom.OptionToggle(bool(inverse), "Normale", "Inversee")
    while True:
        gn.ClearCommandOptions()
        gn.AddOptionToggle("Ouverture", opt)
        r = gn.Get()
        if r == Rhino.Input.GetResult.Option:
            continue
        if r == Rhino.Input.GetResult.Number:
            return gn.Number(), opt.CurrentValue
        if r == Rhino.Input.GetResult.Nothing:
            return defaut, opt.CurrentValue
        return None
