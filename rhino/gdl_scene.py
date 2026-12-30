# -*- coding: utf-8 -*-
"""Conversion d'une scène neutre (gdl.scene) en géométrie Rhino.

Les coupes (cutplane, cutpoly...) sont lues par l'interpréteur mais pas encore
appliquées ici.
"""
from __future__ import division, print_function, absolute_import
import math, colorsys, unicodedata, zlib
import Rhino.Geometry as rg
import gdl_quads

TOL = 1e-4


def xform(m):
    t = rg.Transform(1.0)
    for r in range(4):
        for c in range(4):
            t[r, c] = m[r * 4 + c]
    return t


# Teintes sobres par numéro de matériau GDL, pour les pièces d'Archicad que gardent les générateurs. Choisies d'après
# ce que ces pièces habillent (poignée, caisson, plan de travail...), et non lues dans la table d'Archicad.
METAL, INOX, VERRE = (138, 142, 146), (190, 194, 197), (184, 203, 208)
TEINTES = {
    0: METAL,                 # matériau de construction non résolu : poteaux, lisses, cadres
    10: (96, 98, 100),        # socle
    11: METAL,                # poignées, cadres, mécanismes
    13: INOX, 44: INOX, 47: (158, 162, 165),
    15: (236, 234, 229), 60: (236, 234, 229),    # façades
    18: (216, 212, 204),      # caissons
    16: (150, 146, 140), 23: (150, 146, 140),    # plans de travail
    19: (52, 53, 55), 40: (52, 53, 55),          # plaques, joints noirs
    24: VERRE, 29: VERRE, 34: (244, 238, 214),              # vitrage ; éclairage de la hotte
    45: (112, 115, 118), 130: (74, 76, 78),      # rupteur, joint
}
# Pièces dont le matériau reste à 0 alors qu'elles ne sont pas en métal : {objet ou macro : teinte}
TEINTES_PIECE = {"Panneau MR 27": VERRE, "Panneau angle MR 27": VERRE, "CWPanelComposite": (205, 208, 209),
                 u"Panneau Bo\u00eete MR 27": (205, 208, 209), "Panel 3D_m": (205, 208, 209)}


def _numero(mat):
    try:
        return int(float(mat))
    except (TypeError, ValueError):
        return None


def material_rgb(mat, source=None):
    """Couleur d'une forme : teinte de sa pièce ou de son matériau ; à défaut, un gris stable par matériau."""
    n = _numero(mat)
    if n == 0 and source:
        source = unicodedata.normalize("NFC", u"%s" % source)
        if source in TEINTES_PIECE:
            return TEINTES_PIECE[source]
    if n in TEINTES:
        return TEINTES[n]
    c = zlib.crc32(("%s" % mat).encode("utf-8")) & 0xffffffff     # signé sous Python 2
    r, g, b = colorsys.hls_to_rgb((c % 360) / 360.0, 0.60 + (c // 360 % 5) * 0.05, 0.06)
    return (int(r * 255), int(g * 255), int(b * 255))


def _solid(b):
    if b is None:
        return None
    try:
        if b.SolidOrientation == rg.BrepSolidOrientation.Inward:
            b.Flip()
    except Exception:
        pass
    return b


def _cap(b):
    if b is None:
        return None
    c = b.CapPlanarHoles(TOL)
    return _solid(_reparer(c if c is not None else b))


def _reparer(b):
    """Brep rendu invalide par une coupe (couture mal codée : montant du dormant des portes
    battantes après les CUTPLANE de DoorFrame) : on tente Repair, sans rien changer s'il est valide."""
    if b is None or b.IsValid:
        return b
    try:
        c = b.DuplicateBrep()
        if c.Repair(TOL) and c.IsValid:
            return c
    except Exception:
        pass
    # sinon : faces recopiées une à une puis rejointes (les coutures sont recalculées)
    try:
        faces = [b.Faces[i].DuplicateFace(False) for i in range(b.Faces.Count)]
        j = rg.Brep.JoinBreps([f for f in faces if f is not None and f.IsValid], TOL)
        if j and len(j) == 1 and j[0].IsValid:
            c = j[0]
            if not c.IsSolid:
                c = c.CapPlanarHoles(TOL) or c
            if c.IsValid:
                return c
    except Exception:
        pass
    return b


def _sans_doublons(pts, fermer=False):
    """Retire les points consécutifs confondus : un segment nul rend la polyligne invalide."""
    out = []
    for q in pts:
        if not out or q.DistanceTo(out[-1]) > TOL:
            out.append(q)
    if fermer and out:
        if len(out) > 1 and out[-1].DistanceTo(out[0]) <= TOL:
            out.pop()
        out.append(out[0])
    return out


def _closed_curve(pts, z=0.0):
    p3 = _sans_doublons([rg.Point3d(x, y, z) for (x, y) in pts], fermer=True)
    return rg.PolylineCurve(p3)


def _planar(contours, z=0.0):
    crvs = [_closed_curve(c, z) for c in contours if len(c) >= 3]
    if not crvs:
        return []
    res = rg.Brep.CreatePlanarBreps(crvs, TOL)
    return list(res) if res else []


def _extrude_faces(contours, vec):
    out = []
    path = rg.LineCurve(rg.Point3d.Origin, rg.Point3d(vec[0], vec[1], vec[2]))
    for pb in _planar(contours):
        for f in pb.Faces:
            b = f.CreateExtrusion(path, True)
            if b is not None:
                out.append(_solid(b))
    return out


def _revolution(pts, axis, angle, on_axis, start=0.0):
    """Brep de révolution d'un contour fermé (liste de Point3d sans répétition du premier).

    Un côté du contour posé sur l'axe donnerait une face dégénérée (Brep invalide) : on ouvre
    le contour à cet endroit, ses deux bouts sur l'axe deviennent des pôles, que
    Brep.CreateFromRevSurface sait traiter."""
    n = len(pts)
    if n == 2:
        # contour réduit à un segment (vitrages courbes de la Porte tambour) : on fait tourner le
        # segment ouvert, ce qui donne une surface ; refermé (a, b, a) il donnerait un Brep invalide
        rs = rg.RevSurface.Create(rg.PolylineCurve(list(pts)), axis, start, start + angle)
        if rs is None:
            return None
        return rg.Brep.CreateFromRevSurface(rs, False, False) or rs.ToBrep()
    cut = None
    for i in range(n):
        if on_axis(pts[i]) and on_axis(pts[(i + 1) % n]):
            cut = i
            break
    if cut is not None and n >= 3:
        seq = [pts[(cut + 1 + j) % n] for j in range(n)]   # commence et finit sur l'axe
        crv = rg.PolylineCurve(seq)
    else:
        crv = rg.PolylineCurve(list(pts) + [pts[0]])
    rs = rg.RevSurface.Create(crv, axis, start, start + angle)
    b = _cap(rg.Brep.CreateFromRevSurface(rs, False, False) or rs.ToBrep()) if rs is not None else None
    if b is not None and b.IsValid and b.IsSolid:
        return b
    # sinon, construction d'origine (contour fermé) : on garde la meilleure des deux
    rs0 = rg.RevSurface.Create(rg.PolylineCurve(list(pts) + [pts[0]]), axis, start, start + angle)
    b0 = _cap(rs0.ToBrep()) if rs0 is not None else None
    return b0 if b0 is not None else b


def _revolve_z(profile_pts, resol):
    pts = _sans_doublons([rg.Point3d(x, 0, z) for (x, z) in profile_pts], fermer=True)[:-1]
    if len(pts) < 2:
        return None
    return _revolution(pts, rg.Line(rg.Point3d.Origin, rg.Point3d(0, 0, 1)), 2 * math.pi,
                       lambda q: abs(q.X) < 1e-9 and abs(q.Y) < 1e-9)


def _frame_at(p, t):
    t = rg.Vector3d(t)
    t.Unitize()
    up = rg.Vector3d(0, 0, 1)
    if abs(t * up) > 0.999:
        x = rg.Vector3d(1, 0, 0)
    else:
        y = up - t * (t * up)
        y.Unitize()
        x = rg.Vector3d.CrossProduct(y, t)
    y = rg.Vector3d.CrossProduct(t, x)
    return rg.Plane(p, x, y)


def _sweep(profile, path_pts):
    # points consécutifs confondus (fréquents dans les TUBE) : segment nul, le balayage échoue
    pts = []
    for q in path_pts:
        if not pts or q.DistanceTo(pts[-1]) > TOL:
            pts.append(q)
    path_pts = pts
    if len(path_pts) < 2 or len(profile) < 2:
        return []
    rail = rg.PolylineCurve(path_pts)
    t = path_pts[1] - path_pts[0]
    pl = _frame_at(path_pts[0], t)
    shape = rg.PolylineCurve([pl.PointAt(u, w) for (u, w) in profile] + [pl.PointAt(*profile[0])])
    res = rg.Brep.CreateFromSweep(rail, shape, False, TOL)
    return [_cap(b) for b in res] if res else []


def _tube_rond(sections):
    """Tube rond coudé, calculé par garde_corps_pieces.coudes : une face par tronçon. None si Rhino ne le ferme pas."""
    ronds = []
    for c, u, v in sections:
        t = rg.Transform.Identity
        for i in range(3):
            t[i, 0], t[i, 1], t[i, 3] = u[i], v[i], c[i]
        n = rg.Vector3d.CrossProduct(rg.Vector3d(*u), rg.Vector3d(*v))
        t[0, 2], t[1, 2], t[2, 2] = n.X, n.Y, n.Z
        rond = rg.Circle(rg.Plane.WorldXY, 1.0).ToNurbsCurve()
        if not rond.Transform(t):
            return None
        ronds.append(rond)
    faces = [rg.NurbsSurface.CreateRuledSurface(a, b) for a, b in zip(ronds, ronds[1:])]
    if any(f is None for f in faces):
        return None
    res = rg.Brep.JoinBreps([f.ToBrep() for f in faces], TOL)
    b = _cap(res[0]) if res and len(res) == 1 else None
    return b if b is not None and b.IsValid and b.IsSolid else None


def _texte(p):
    """Texte 3D : contours des lettres (police du style), mis à la hauteur voulue et extrudés selon z."""
    import Rhino
    try:
        ds = Rhino.DocObjects.DimensionStyle()
        try:
            ds.Font = Rhino.DocObjects.Font(p.get("font") or "Arial")
        except Exception:
            pass
        ds.TextHeight = 1.0
        te = rg.TextEntity.Create(p["text"], rg.Plane.WorldXY, ds, False, 0.0, 0.0)
        crvs = list(te.CreateCurves(ds, False, 1.0, 0.0) or [])
    except Exception:
        return []
    if not crvs:
        return []
    bb = rg.BoundingBox.Empty
    for c in crvs:
        bb.Union(c.GetBoundingBox(True))
    ht = bb.Max.Y - bb.Min.Y
    if ht <= 0:
        return []
    # hauteur des majuscules ramenée à la taille du style, coin bas-gauche placé selon l'ancrage
    k = p["height"] / ht
    a = int(p.get("anchor") or 1)  # 1 haut-gauche … 9 bas-droite
    x0, y0 = -p["width"] * ((a - 1) % 3) / 2.0, -p["height"] * (2 - (a - 1) // 3) / 2.0
    w = (bb.Max.X - bb.Min.X) * k
    x0 = x0 * w / p["width"] if p["width"] else x0
    t = rg.Transform.Multiply(rg.Transform.Translation(x0, y0, 0),
                              rg.Transform.Multiply(rg.Transform.Scale(rg.Point3d.Origin, k),
                                                    rg.Transform.Translation(-bb.Min.X, -bb.Min.Y, 0)))
    for c in crvs:
        c.Transform(t)
    faces = rg.Brep.CreatePlanarBreps(crvs, TOL) or []
    d = p.get("thick") or 0.0
    if abs(d) < 1e-9:
        return list(faces)
    path = rg.LineCurve(rg.Point3d.Origin, rg.Point3d(0, 0, d))
    out = []
    for pb in faces:
        for f in pb.Faces:
            b = f.CreateExtrusion(path, True)
            if b is not None:
                out.append(_solid(b))
    return out


def shape_to_geometry(s):
    p, k = s.params, s.kind
    out = []
    if k == "block":
        a, b, c = p["a"], p["b"], p["c"]
        bb = rg.BoundingBox(rg.Point3d(min(0, a), min(0, b), min(0, c)), rg.Point3d(max(0, a), max(0, b), max(0, c)))
        if bb.IsValid and a and b and c:
            out.append(rg.Box(bb).ToBrep())
        elif [bool(a), bool(b), bool(c)].count(True) == 2:
            # BLOCK d'épaisseur nulle : Archicad le dessine comme un rectangle plat
            # (lames des Stores californiens : brick wc, 0, h)
            if not a:
                q = [(0, 0, 0), (0, b, 0), (0, b, c), (0, 0, c)]
            elif not b:
                q = [(0, 0, 0), (a, 0, 0), (a, 0, c), (0, 0, c)]
            else:
                q = [(0, 0, 0), (a, 0, 0), (a, b, 0), (0, b, 0)]
            pts = [rg.Point3d(*v) for v in q]
            out.extend(rg.Brep.CreatePlanarBreps([rg.PolylineCurve(pts + [pts[0]])], TOL) or [])
    elif k == "cylind":
        if p["r"] and p["h"]:
            out.append(rg.Cylinder(rg.Circle(rg.Plane.WorldXY, abs(p["r"])), p["h"]).ToBrep(True, True))
    elif k == "cone":
        b = _revolve_z([(0, 0), (abs(p["r1"]), 0), (abs(p["r2"]), p["h"]), (0, p["h"])], 0)
        out.append(b)
    elif k == "sphere":
        out.append(rg.Sphere(rg.Point3d.Origin, abs(p["r"])).ToBrep())
    elif k == "ellips":
        r, h = abs(p["r"]), p["h"]
        n = 16
        pts = [(0, 0)] + [(r * math.cos(math.pi / 2 * i / n), h * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
        out.append(_revolve_z(pts, n))
    elif k in ("prism", "cprism"):
        if p["h"]:
            out.extend(_extrude_faces(s.contours, (0, 0, p["h"])))
    elif k == "extrude":
        out.extend(_extrude_faces(s.contours, p["vec"]))
    elif k == "revolve":
        alpha = math.radians(p["alpha"] or 360)
        a0 = math.radians(p.get("start") or 0.0)
        for c in s.contours:
            pts = _sans_doublons([rg.Point3d(x, y, 0) for (x, y) in c], fermer=True)[:-1]
            if len(pts) >= 2:
                b = _revolution(pts, rg.Line(rg.Point3d.Origin, rg.Point3d(1, 0, 0)), alpha,
                                lambda q: abs(q.Y) < 1e-9, a0)
                if b is not None:
                    out.append(b)
    elif k == "tube":
        path = [rg.Point3d(x, y, z) for (x, y, z, _a) in p["path"]][1:-1]
        rond = _tube_rond(p["sections"]) if p.get("sections") else None
        for c in s.contours:
            out.extend([rond] if rond is not None else _sweep(c, path))
    elif k == "sweep":
        crvs = []
        n = max(1, len(p["path"]) - 1)
        for i, (x, y, z) in enumerate(p["path"]):
            f = 1.0 + (p["scale"] - 1.0) * i / n
            ang = math.radians(p["alpha"] * i / n)
            for c in s.contours[:1]:
                pts = [rg.Point3d(x + f * (u * math.cos(ang) - w * math.sin(ang)),
                                  y + f * (u * math.sin(ang) + w * math.cos(ang)), z) for (u, w) in c]
                crvs.append(rg.PolylineCurve(pts + [pts[0]]))
        if len(crvs) >= 2:
            res = rg.Brep.CreateFromLoft(crvs, rg.Point3d.Unset, rg.Point3d.Unset, rg.LoftType.Straight, False)
            out.extend(_cap(b) for b in (res or []))
    elif k == "elbow":
        r1, a, r2 = p["r1"], math.radians(p["alpha"]), abs(p["r2"])
        mid = rg.Point3d(r1 - r1 * math.cos(a / 2), 0, r1 * math.sin(a / 2))
        end = rg.Point3d(r1 - r1 * math.cos(a), 0, r1 * math.sin(a))
        arc = rg.ArcCurve(rg.Arc(rg.Point3d.Origin, mid, end))
        res = rg.Brep.CreatePipe(arc, r2, False, rg.PipeCapMode.Flat, True, TOL, 0.01)
        out.extend(_solid(b) for b in (res or []))
    elif k == "poly":
        out.extend(_planar(s.contours))
    elif k == "plane":
        pts = [rg.Point3d(*q) for q in p["points"]]
        if len(pts) >= 3:
            res = rg.Brep.CreatePlanarBreps([rg.PolylineCurve(pts + [pts[0]])], TOL)
            out.extend(res or [])
    elif k == "ruled":
        a = [rg.Point3d(*q) for q in p["top"]]
        b = [rg.Point3d(*q) for q in p["bottom"]]
        if len(a) >= 2 and len(a) == len(b):
            res = rg.Brep.CreateFromLoft([rg.PolylineCurve(a), rg.PolylineCurve(b)], rg.Point3d.Unset,
                                         rg.Point3d.Unset, rg.LoftType.Straight, False)
            parts = list(res or [])
            # faces de fermeture demandées par le masque : bit 1 = 1re courbe, bit 2 = 2e courbe
            mask = int(p.get("mask") or 0)
            for bit, pts in ((1, a), (2, b)):
                if mask & bit and len(pts) >= 3:
                    loop = pts if pts[0].DistanceTo(pts[-1]) < 1e-9 else pts + [pts[0]]
                    cap = rg.Brep.CreatePlanarBreps([rg.PolylineCurve(loop)], TOL)
                    parts.extend(cap or [])
            # bande et couvercles soudés en un seul solide : sinon, dans les coussins empilés
            # (FurnitureCushionMacro), le couvercle d'une bande et le fond de la suivante font deux pièces confondues
            joined = rg.Brep.JoinBreps(parts, TOL) if len(parts) > 1 else None
            out.extend(list(joined) if joined else parts)
    elif k == "body":
        m = rg.Mesh()
        for v in p["vertices"]:
            m.Vertices.Add(*v)
        for ring in p["polygons"]:
            ids = [i - 1 for i in ring]
            for j in range(1, len(ids) - 1):
                m.Faces.AddFace(ids[0], ids[j], ids[j + 1])
        m.Faces.CullDegenerateFaces()   # facettes nulles : maillage déclaré invalide (fa_barcelonaCushion…)
        m.Normals.ComputeNormals()
        m.Compact()
        out.append(gdl_quads.reunir(m))
    elif k == "text":
        out.extend(_texte(p))
    elif k == "line":
        a, b = p["points"]
        out.append(rg.LineCurve(rg.Point3d(*a), rg.Point3d(*b)))
    elif k == "pline":
        pts = [rg.Point3d(*q) for q in p["points"]]
        if p.get("closed") and pts:
            pts.append(pts[0])
        if len(pts) >= 2:
            out.append(rg.PolylineCurve(pts))
    elif k == "csg":
        out.extend(_csg(p["tree"]))
    t = xform(s.matrix)
    res = []
    for g in out:
        if g is None:
            continue
        if not g.Transform(t):
            try:
                g = g.ToNurbs() if hasattr(g, "ToNurbs") else g
                g.Transform(t)
            except Exception:
                continue
        if isinstance(g, rg.Brep) and t.Determinant < 0:
            g = _solid(g)   # une symétrie (MUL -1) retourne le solide : normales vers l'intérieur
        res.append(g)
    if s.cuts:
        try:
            # les découpes ne savent couper que des Breps : on convertit les maillages concernés
            res = [(_as_brep(g) or g) if isinstance(g, rg.Mesh) else g for g in res]
            res = apply_cuts(res, s.cuts)
        except Exception:
            pass
    return res


# ----------------------------------------------------------------------------
# Groupes solides GDL (ADDGROUP / SUBGROUP / ISECTGROUP)
# ----------------------------------------------------------------------------
def _as_brep(g):
    if isinstance(g, rg.Brep):
        return g
    if isinstance(g, rg.Mesh):
        return rg.Brep.CreateFromMesh(g, True)
    return None


def _within(parts, ref):
    """Morceaux d'un booléen qui restent dans la boîte de la pièce de départ.
    Une différence ou une intersection ne peut pas en sortir : le reste est un résultat dégénéré."""
    if not parts:
        return parts
    bb = ref.GetBoundingBox(True)
    bb.Inflate(max(1e-3, bb.Diagonal.Length * 0.01))
    return [r for r in parts if bb.Contains(r.GetBoundingBox(True), False)]


def _inside(x, cutters):
    """Vrai si le centre de x est dans l'un des solides cutters (pièce réellement enlevée)."""
    c = x.GetBoundingBox(True).Center
    for b in cutters:
        try:
            if b.IsSolid and b.IsPointInside(c, TOL, False):
                return True
        except Exception:
            pass
    return False


def _csg(t):
    """Arbre de groupe -> liste de Breps. Si un booléen échoue, on garde l'opérande gauche."""
    if t[0] == "leaf":
        out = []
        for sh in t[1]:
            for g in shape_to_geometry(sh):
                b = _as_brep(g)
                if b is not None:
                    if not b.GetUserString(_TEINTE) and _numero(sh.material):
                        b.SetUserString(_TEINTE, "%d,%d,%d" % material_rgb(sh.material, sh.source))
                    out.append(b)
        return out
    a, b = _csg(t[1]), _csg(t[2])
    if t[0] == "add":
        return a + b
    if not a:
        return []
    if t[0] == "sub":
        # une surface ouverte ou invalide (bonde d'Evier Belfast) fait échouer toute la différence
        b = [y for y in b if y.IsValid and y.IsSolid]
        if not b:
            return a
        enleve = rg.BoundingBox.Empty
        for y in b:
            enleve.Union(y.GetBoundingBox(True))
        enleve.Inflate(TOL)
        out = []
        for x in a:
            try:
                res = rg.Brep.CreateBooleanDifference([x], b, TOL)
            except Exception:
                res = None
            ok = _within(list(res), x) if res else []
            if ok:
                out.extend(_teindre(ok, x))
            elif res or res is None or not _inside(x, b) or not enleve.Contains(x.GetBoundingBox(True), False):
                # échec (RhinoCommon rend souvent une liste vide) : on garde la pièce, sauf si elle tient
                # tout entière dans le volume enlevé (le centre d'une cuve creuse est dans son creux)
                out.append(x)
        return out
    # isect
    if not b:
        return []
    try:
        res = rg.Brep.CreateBooleanIntersection(a, b, TOL)
    except Exception:
        res = None
    ok = [r for r in (res or []) if any(_within([r], x) for x in a)]
    if not ok:
        return a
    for r in ok:
        _teindre([r], next(x for x in a if _within([r], x)))
    return ok


_TEINTE = "Curiosity teinte"     # couleur de la pièce d'un assemblage (vitrage d'un vantail), le temps des booléens


def _teindre(pieces, origine):
    t = origine.GetUserString(_TEINTE)
    if t:
        for q in pieces:
            q.SetUserString(_TEINTE, t)
    return pieces


def scene_to_geometry(scene):
    """Liste (géométrie, couleur, kind) au format attendu par gdl_core."""
    out, failed = [], {}
    for s in scene.shapes:
        try:
            geos = shape_to_geometry(s)
        except Exception:
            geos = []
        if not geos:
            failed[s.kind] = failed.get(s.kind, 0) + 1
        rgb = material_rgb(s.material, s.source)
        for g in geos:
            t = g.GetUserString(_TEINTE) if s.kind == "csg" else None
            if t:
                g.DeleteUserString(_TEINTE)
                out.append((g, tuple(int(v) for v in t.split(",")), "solid"))
                continue
            out.append((g, rgb, "line" if isinstance(g, rg.Curve) else "solid"))
    return out, failed


# ----------------------------------------------------------------------------
# Coupes GDL
# ----------------------------------------------------------------------------
BIG = 50.0


def _cut_plane(c):
    """Plan dont la normale pointe vers la partie à enlever (repère local de la coupe)."""
    a = list(c["args"])
    var = c.get("variant") or 1
    if var == 2 and a:
        a = [a[0]]
    side = 0
    if len(a) >= 4:
        side = int(a[3])
        a = a[:3]
    if len(a) >= 5:
        a = a[:3]
    if not a or all(abs(x) < 1e-12 for x in a[:3]):
        pl = rg.Plane(rg.Point3d.Origin, rg.Vector3d(0, 0, 1))
    elif len(a) == 1:
        t = math.radians(a[0])
        pl = rg.Plane(rg.Point3d.Origin, rg.Vector3d(0, -math.sin(t), math.cos(t)))
    else:
        # plan d'intersections x/X + y/Y + z/Z = 1 ; coordonnée nulle = parallèle à l'axe
        X = a[0]
        Y = a[1]
        Z = a[2] if len(a) > 2 else 0.0
        nuls = [abs(v) < 1e-12 for v in (X, Y, Z)]
        if len(a) > 2 and sum(nuls) == 1:
            # trois points (X,0,0), (0,Y,0), (0,0,Z) : une valeur nulle est l'origine, et le plan passe
            # par elle (Archicad : « addz épaisseur » puis « cutplane 1,1,0 » coupe à plat ; Chevron courbe RM)
            i = nuls.index(True)
            pl = rg.Plane(rg.Point3d.Origin, rg.Vector3d(*[1.0 if j == i else 0.0 for j in range(3)]))
            if side % 2 == 1:
                pl.Flip()
            return pl
        n = rg.Vector3d(1.0 / X if abs(X) > 1e-12 else 0.0,
                        1.0 / Y if abs(Y) > 1e-12 else 0.0,
                        1.0 / Z if abs(Z) > 1e-12 else 0.0)
        L = n.Length
        if L < 1e-12:
            return None
        o = rg.Point3d(n.X / (L * L), n.Y / (L * L), n.Z / (L * L))   # point du plan le plus proche de l'origine
        pl = rg.Plane(o, n)   # normale côté opposé à l'origine
    if side % 2 == 1:
        pl.Flip()
    return pl


def _tube(c):
    pts = c.get("contour") or []
    if len(pts) < 3:
        return None
    v = rg.Vector3d(*c["vec"])
    if v.Length < 1e-12:
        v = rg.Vector3d(0, 0, 1)
    v.Unitize()
    ext = c.get("extent", "infinite")
    if c["kind"] == "cutform" and c.get("method", 1) != 1:
        return None
    d = c.get("d", 0.0) or 0.0
    if ext == "infinite":
        z0, z1 = -BIG, BIG
    elif ext == "finite":
        z0, z1 = 0.0, d
    else:
        z0, z1 = d, BIG if c["kind"] == "cutpolya" else -BIG
    if c["kind"] == "cutpoly":
        z0, z1 = -BIG, BIG
    lo, hi = min(z0, z1), max(z0, z1)
    base = [rg.Point3d(x, y, 0) + v * lo for (x, y) in pts]
    crv = rg.PolylineCurve(base + [base[0]])
    srf = rg.Surface.CreateExtrusion(crv, v * (hi - lo))
    if srf is None:
        return None
    b = srf.ToBrep().CapPlanarHoles(TOL)
    return _solid(b)


def _apply_cut(geo, c):
    if not isinstance(geo, rg.Brep):
        return [geo]
    t = xform(c["matrix"])
    if c["kind"] == "cutplane":
        pl = _cut_plane(c)
        if pl is None:
            return [geo]
        # Plane.Transform recalcule la normale par X × Y : une symétrie (mulz -1…) ne la retournerait pas.
        o = rg.Point3d(pl.Origin); q = o + pl.Normal
        o.Transform(t); q.Transform(t)
        n = q - o
        if n.Length < 1e-12:
            return [geo]
        pl = rg.Plane(o, n)
        parts = geo.Trim(pl, TOL)
        if parts is None or len(parts) == 0:
            # entièrement d'un côté : on teste un point
            bb = geo.GetBoundingBox(True)
            return [] if pl.DistanceTo(bb.Center) > 0 else [geo]
        return [_cap(p) for p in parts]
    cutter = _tube(c)
    if cutter is None:
        return [geo]
    cutter.Transform(t)
    # symétrie : le solide coupant se retourne, et la différence rendrait alors l'intersection
    # (Table de chevet 03, Table de billard : tiroirs et plateau remplacés par un coin)
    cutter = _solid(cutter)
    geo = _solid(geo)
    if not geo.IsSolid and cutter.IsSolid:
        return _split_surface(geo, cutter, bool(c.get("outside")))
    try:
        if c.get("outside"):
            res = rg.Brep.CreateBooleanIntersection(geo, cutter, TOL)
        else:
            res = rg.Brep.CreateBooleanDifference(geo, cutter, TOL)
    except Exception:
        res = None
    if res:
        ok = _within(list(res), geo)
        return ok if ok else [geo]
    # Liste vide : Rhino la rend aussi bien en cas d'échec que quand la découpe ne touche pas la pièce.
    # On ne supprime la pièce que si son centre est bien du côté enlevé.
    inside = _inside(geo, [cutter])
    if c.get("outside"):
        return [geo] if (res is None or inside) else []
    return [] if (res is not None and inside) else [geo]


def _split_surface(geo, cutter, outside):
    """Coupe d'une surface ouverte (PLANE, POLY… : pieds en tôle de la Table de bistrot métallique).
    Le booléen de Rhino ne sait pas soustraire un volume d'une surface : on la découpe par le
    volume et on garde les morceaux hors du volume (dedans si la coupe garde l'extérieur)."""
    try:
        parts = geo.Split(cutter, TOL)
    except Exception:
        parts = None
    if not parts:
        # pas d'intersection : la surface est entièrement d'un côté
        return [geo] if _inside(geo, [cutter]) == outside else []
    keep = []
    for p in parts:
        m = rg.Mesh.CreateFromBrep(p, rg.MeshingParameters.FastRenderMesh)
        pts = []
        for mm in (m or []):
            for i in range(mm.Faces.Count):
                pts.append(mm.Faces.GetFaceCenter(i))
        if not pts:
            continue
        dedans = sum(1 for q in pts if cutter.IsPointInside(q, TOL, True))
        if (dedans * 2 > len(pts)) == outside:
            keep.append(p)
    return keep


def apply_cuts(geos, cuts):
    for c in cuts:
        out = []
        for g in geos:
            out.extend(x for x in _apply_cut(g, c) if x is not None)
        geos = out
    return geos
