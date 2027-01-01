# -*- coding: utf-8 -*-
"""Rideau de tissu : une surface verticale, plane ou courbe, découpée ou non, devient un rideau plissé pendu à sa tringle. La surface est
le rideau en place vu de face : son bord découpé se retrouve au bas du rideau. On désigne ensuite le sol : le tissu qui le dépasse traîne.
Calcul : rideau_tissu.py ; fenêtre : rideau_tissu_habillage.py ; mode d'emploi : docs/generateur-rideau.md.
Sans rapport avec le mur-rideau (gdl_mur_rideau.py).

L'objet suit sa surface, son sol et les rectangles de ses embrasses (gdl_lien)."""
from __future__ import division, print_function, absolute_import
import json
import math
import Rhino
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_core as core
import gdl_disposer
import gdl_lien
import gdl_matieres as mt
import gdl_teintes
import rideau_tissu as RT
import rideau_tissu_habillage as RH
from gdl_core import P

ID = "CURIOSITY-Rideau"
PREFIX = "RIDEAU:"
NOM = "Rideau"
VERSION = "3"
PENCHE = 2.0                 # degrés : au-delà, la surface n'est plus verticale
ECART = 0.005                # la surface doit être à plomb de sa ligne à 5 mm près
TEINTES = [("", u"Celle du tissu", None), ("ecru", u"Toile écrue", mt.TOILE_ECRUE), ("blanc", u"Blanc", mt.LINGE), ("lin", u"Lin", mt.LIN),
           ("sable", u"Sable", mt.TOILE_SABLE), ("ocre", u"Ocre", mt.RIDEAU_OCRE), ("taupe", u"Taupe", mt.VELOURS_TAUPE),
           ("vert", u"Vert sapin", mt.RIDEAU_VERT), ("nuit", u"Bleu nuit", mt.RIDEAU_NUIT), ("terre", u"Terre cuite", mt.RIDEAU_TERRE),
           ("anthracite", u"Anthracite", mt.TISSU_ANTHRACITE)]
DU_TISSU = {"voilage": mt.VOILAGE, "lin": mt.LIN, "coton": mt.TOILE_ECRUE, "velours": mt.RIDEAU_VERT, "occultant": mt.RIDEAU_NUIT}
METAUX = [("laiton", u"Laiton satiné", mt.LAITON_SATINE), ("inox", u"Inox satiné", mt.INOX_SATINE), ("noir", u"Acier noir", mt.ACIER_NOIR),
          ("blanc", u"Blanc", mt.ACIER_BLANC)]
_dernier = {"calcul": None, "msg": ""}
_memoire = []


# ----------------------------------------------------------------------------
# Lire la surface
# ----------------------------------------------------------------------------
def _face(doc, oid, face=None):
    o = doc.Objects.FindId(oid) if oid is not None else None
    g = o.Geometry if o is not None and not o.IsDeleted else None
    if isinstance(g, rg.Surface) and not isinstance(g, rg.Brep):      # une extrusion est une surface pour Rhino
        g = g.ToBrep()
    if not isinstance(g, rg.Brep):
        raise RT.Refus(u"Désignez une surface verticale, ou la face d'un volume.")
    if face is None and g.Faces.Count > 1:
        raise RT.Refus(u"Cet objet a plusieurs faces : désignez celle du rideau.")
    if (face or 0) >= g.Faces.Count:
        raise RT.Refus(u"La face désignée n'existe plus.")
    return g.Faces[face or 0]


def _verticale(f):
    """Refuse une surface penchée ; rend la normale moyenne en plan, du côté extérieur de la face."""
    u, v, pire, nx, ny = f.Domain(0), f.Domain(1), 0.0, 0.0, 0.0
    n = 9
    for i in range(n):
        for j in range(n):
            a, b = u.ParameterAt((i + 0.5) / n), v.ParameterAt((j + 0.5) / n)
            if f.IsPointOnFace(a, b) == rg.PointFaceRelation.Exterior:
                continue
            q = f.NormalAt(a, b)
            if f.OrientationIsReversed:
                q.Reverse()
            pire = max(pire, abs(q.Z))
            nx, ny = nx + q.X, ny + q.Y
    a = math.degrees(math.asin(min(1.0, pire)))
    if a > 80.0:
        raise RT.Refus(u"Cette surface est horizontale : un rideau part d'une surface verticale.")
    if a > PENCHE:
        raise RT.Refus(u"Cette surface penche de %d° : un rideau pend à la verticale. Redressez-la, ou tracez-en une verticale." % round(a))
    return nx, ny


def _points(c, k, angle=0.06):
    """Points d'une courbe, en mètres : ses deux bouts si elle est droite."""
    out = []
    for m in (c.DuplicateSegments() or [c]):
        if m.IsLinear(1e-4 * k):
            t = [m.Domain.T0, m.Domain.T1]
        else:
            T = [m.TangentAt(m.Domain.ParameterAt(i / 32.0)) for i in range(33)]
            tour = sum(rg.Vector3d.VectorAngle(a, b) for a, b in zip(T, T[1:]))
            n = int(min(240, max(8, math.ceil(tour / angle), math.ceil(m.GetLength() / (0.20 * k)))))
            t = list(m.DivideByCount(n, True) or [])
            if m.IsClosed:
                t.append(m.Domain.T1)
        q = [m.PointAt(x) for x in t]
        q = [(p.X / k, p.Y / k, p.Z / k) for p in q]
        out += q[1:] if out and sum(abs(a - b) for a, b in zip(out[-1], q[0])) < 1e-6 else q
    return out


def _ligne(f, contours, k):
    """La ligne de la surface en plan, en mètres."""
    b = rg.Vector3d(0, 0, 0)
    ok, plan = f.TryGetPlane(1e-3 * k)
    if ok:
        b = rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, plan.Normal)
        b.Unitize()
        o = contours[0][0]
        s = [(p[0] - o[0]) * b.X + (p[1] - o[1]) * b.Y for c in contours for p in c]
        return [(o[0] + b.X * x, o[1] + b.Y * x) for x in (min(s), max(s))]
    srf = f.UnderlyingSurface()
    for d in (0, 1):                                  # l'autre direction doit monter tout droit
        droite = True
        for q in (0.1, 0.5, 0.9):
            m = srf.IsoCurve(1 - d, srf.Domain(d).ParameterAt(q)).GetBoundingBox(True).Diagonal
            droite = droite and math.hypot(m.X, m.Y) < 1e-3 * k and m.Z > 0.05 * k
        if droite:
            c = srf.IsoCurve(d, srf.Domain(1 - d).Mid)
            c = rg.Curve.ProjectToPlane(c, rg.Plane.WorldXY)
            break
    else:                                             # surface bâtie autrement : sa coupe à mi-hauteur
        B, c = srf.ToBrep(), None
        bb = B.GetBoundingBox(True)
        for q in (0.5, 0.35, 0.65, 0.2, 0.8):
            ok, cs, _p = rg.Intersect.Intersection.BrepPlane(B, rg.Plane(rg.Point3d(0, 0, bb.Min.Z + (bb.Max.Z - bb.Min.Z) * q), rg.Vector3d.ZAxis), 1e-3 * k)
            for x in (rg.Curve.JoinCurves(cs) if ok and cs else []):
                if c is None or x.GetLength() > c.GetLength():
                    c = x
        if c is None:
            raise RT.Refus(u"Cette surface n'a pas de coupe horizontale lisible.")
        c = rg.Curve.ProjectToPlane(c, rg.Plane.WorldXY)
    pts = [(p[0], p[1]) for p in _points(c, k)]
    if math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 0.01:
        raise RT.Refus(u"Cette surface fait le tour complet : coupez-la d'un côté, un rideau a deux bords.")
    return pts


def lire_surface(doc, oid, face=None):
    """(ligne en plan, contours dépliés [(s, z)]) en mètres, vus de la pièce : le côté où regarde la face."""
    f, k = _face(doc, oid, face), core.unit_factor(doc)
    nx, ny = _verticale(f)
    contours = []
    for l in f.Loops:
        c = l.To3dCurve()
        if c is not None:
            contours.append(_points(c, k))
    if not contours:
        raise RT.Refus(u"Le contour de la surface est illisible.")
    ligne = _ligne(f, contours, k)
    G = RT.Ligne(ligne)
    x, y = G.placer(G.longueur / 2.0, 1.0)            # l'avant de la ligne regarde-t-il du même côté que la face ?
    a, b = G.placer(G.longueur / 2.0)
    if (x - a) * nx + (y - b) * ny < 0.0:
        ligne = ligne[::-1]
        G = RT.Ligne(ligne)
    out = []
    for c in contours:
        q = []
        for x, y, z in c:
            s, e = G.projeter(x, y)
            if e > ECART:
                raise RT.Refus(u"Cette surface n'est pas à plomb : ses bords s'écartent de %d mm de sa ligne en plan." % round(e * 1000))
            q.append((s, z))
        out.append(q)
    return ligne, out


# ----------------------------------------------------------------------------
# Le sol
# ----------------------------------------------------------------------------
def lire_sol(doc, sol, ligne, boucles):
    """[(s, z)] en mètres. sol : None (bas de la surface), un niveau en mètres, ou l'identifiant d'un objet."""
    zs = [p[1] for b in boucles for p in b]
    if sol is None:
        return [(0.0, min(zs))]
    if isinstance(sol, (int, float)):
        return [(0.0, float(sol))]
    o, k = doc.Objects.FindId(gdl_lien._guid(str(sol))), core.unit_factor(doc)
    if o is None or o.IsDeleted:
        raise RT.Refus(u"Le sol désigné n'existe plus.")
    g = o.Geometry
    if isinstance(g, rg.Surface) and not isinstance(g, rg.Brep):
        g = g.ToBrep()
    elif hasattr(rg, "SubD") and isinstance(g, rg.SubD):
        g = rg.Mesh.CreateFromSubD(g, 3)
    if isinstance(g, rg.Point):
        return [(0.0, g.Location.Z / k)]
    bb = o.Geometry.GetBoundingBox(True)
    if bb.Max.Z - bb.Min.Z < 1e-4 * k or not isinstance(g, (rg.Brep, rg.Mesh)):       # de niveau, courbe ou bloc : son dessus
        return [(0.0, bb.Max.Z / k)]
    G, out = RT.Ligne(ligne), []
    s0, s1 = min(p[0] for b in boucles for p in b), max(p[0] for b in boucles for p in b)
    for i in range(17):
        s = s0 + (s1 - s0) * (i + 0.5) / 17.0
        for d in (0.03, 0.10, 0.25, -0.03):
            x, y = G.placer(s, d)
            p = [rg.Point3d(x * k, y * k, max(zs) * k)]
            t = rg.Intersect.Intersection.ProjectPointsToBreps([g], p, rg.Vector3d(0, 0, -1), 1e-3 * k) if isinstance(g, rg.Brep) \
                else rg.Intersect.Intersection.ProjectPointsToMeshes([g], p, rg.Vector3d(0, 0, -1), 1e-3 * k)
            z = [q.Z / k for q in t or [] if q.Z / k < max(zs) - 0.10]
            if z:
                out.append((s, max(z)))
                break
    if not out:
        raise RT.Refus(u"Le sol désigné n'est pas sous la surface. Désignez l'objet qui est dessous, ou un point au niveau du sol.")
    if max(z for _s, z in out) - min(z for _s, z in out) < 0.001:
        return out[:1]
    return out


def _contour_embrasse(doc, oid):
    """([(x, y)], hauteur) en mètres d'un rectangle d'embrasse : une courbe fermée à l'horizontale."""
    o, k = doc.Objects.FindId(gdl_lien._guid(str(oid))), core.unit_factor(doc)
    c = o.Geometry if o is not None and not o.IsDeleted else None
    if not isinstance(c, rg.Curve):
        raise RT.Refus(u"Le rectangle de l'embrasse n'est pas une courbe.")
    if not c.IsClosed:
        raise RT.Refus(u"Le rectangle de l'embrasse doit être fermé.")
    bb = c.GetBoundingBox(True)
    if bb.Max.Z - bb.Min.Z > 0.01 * k:
        raise RT.Refus(u"Le rectangle de l'embrasse doit être horizontal.")
    return [(p[0], p[1]) for p in _points(c, k)], (bb.Max.Z + bb.Min.Z) / 2.0 / k


def _reperer(ligne, P, point):
    """Le point fixe, par rapport à la ligne du rideau : (décalage depuis le milieu du rectangle, distance), pour le suivre s'ils bougent."""
    G = RT.Ligne(ligne)
    S = [G.reperer(*p)[0] for p in P]
    s, d = G.reperer(point[0], point[1])
    return [s - (min(S) + max(S)) / 2.0, d]


def lire_embrasses(doc, values, ligne):
    """Embrasses telles qu'elles sont dans le dessin, en mètres. Un rectangle effacé garde sa dernière place."""
    out, G, avant = [], RT.Ligne(ligne), values.get("embrasses") or []
    for i, e in enumerate(values.get("embrasse_objets") or []):
        o = doc.Objects.FindId(gdl_lien._guid(str(e["objet"])))
        if (o is None or o.IsDeleted) and i < len(avant):
            q = values["origine"]
            P, z = [(x + q[0], y + q[1]) for x, y in avant[i]["poly"]], avant[i]["z"] + q[2]
        else:
            P, z = _contour_embrasse(doc, e["objet"])
        p = None
        if e.get("ancre"):
            S = [G.reperer(*c)[0] for c in P]
            p = G.placer((min(S) + max(S)) / 2.0 + e["ancre"][0], e["ancre"][1]) + (z,)
        out.append({"poly": P, "z": z, "point": p})
    return out


def _ranger(values, ligne, boucles, sol, o=None, embrasses=()):
    """Géométrie lue -> réglages, dans le repère de l'objet : le début de la ligne, au bas de la surface."""
    if o is None:
        o = (ligne[0][0], ligne[0][1], min(p[1] for b in boucles for p in b))
    r = lambda x: round(x, 5) + 0.0
    values["ligne"] = [[r(x - o[0]), r(y - o[1])] for x, y in ligne]
    values["contours"] = [[[r(s), r(z - o[2])] for s, z in b] for b in boucles]
    values["sol"] = [[r(s), r(z - o[2])] for s, z in sol]
    values["embrasses"] = [{"poly": [[r(x - o[0]), r(y - o[1])] for x, y in e["poly"]], "z": r(e["z"] - o[2]),
                            "point": [r(a - b) for a, b in zip(e["point"], o)] if e["point"] else None} for e in embrasses]
    values["origine"] = [round(c, 6) for c in o]
    return values


def relire(doc, values, o=None):
    """Réglages remis d'accord avec la surface et le sol tels qu'ils sont. o : origine à garder. Lève Refus."""
    oid, face = gdl_disposer.lire_lien(values.get("surface"))
    ligne, boucles = lire_surface(doc, gdl_lien._guid(oid), face)
    return _ranger(dict(values), ligne, boucles, lire_sol(doc, values.get("sol_objet"), ligne, boucles), o, lire_embrasses(doc, values, ligne))


# ----------------------------------------------------------------------------
# Construire
# ----------------------------------------------------------------------------
class _Avance(object):
    """Avancement dans la barre d'état ; Échap arrête."""
    ouvert = False

    def __call__(self, part):
        try:
            if not self.ouvert:
                Rhino.UI.StatusBar.ShowProgressMeter(0, 100, u"Rideau : le tissu se pose (Échap : arrêter)", True, True)
                self.ouvert = True
            Rhino.UI.StatusBar.UpdateProgressMeter(int(100 * part), True)
            return bool(sc.escape_test(False, True))
        except Exception:                     # sans barre d'état (script, essai hors de Rhino), le calcul va au bout
            return False

    def fermer(self):
        if self.ouvert:
            Rhino.UI.StatusBar.HideProgressMeter()


def calcul(values, finesse=None):
    """Le rideau de ces réglages ; les derniers sont gardés (aperçu, bilan, pose). finesse : l'aperçu, qui ne simule pas la traîne."""
    v = dict((n, values.get(n, d)) for n, d in RT.DEFAUT.items())
    if finesse:
        v["finesse"], v["chute"] = finesse, "calculee"
    cle = json.dumps([v, values.get("ligne"), values.get("contours"), values.get("sol")], sort_keys=True, default=str)
    for c, r in _memoire:
        if c == cle:
            return r
    t = lambda q: [(p[0], p[1]) for p in q]
    avance = _Avance()
    try:
        res = RT.calculer(t(values["ligne"]), [t(b) for b in values["contours"]], t(values["sol"]), v, avance)
    except RT.rideau_chute.Arret:
        raise RT.Refus(u"calcul arrêté.")
    finally:
        avance.fermer()
    _memoire[:] = [(cle, res)] + _memoire[:2]
    return res


def _maillage(q):
    m = rg.Mesh()
    for x, y, z in q.V:
        m.Vertices.Add(x, y, z)
    for f in q.F:
        if len(f) == 4:
            m.Faces.AddFace(f[0], f[1], f[2], f[3])
        else:
            m.Faces.AddFace(f[0], f[1], f[2])
    for u, w in q.UV:
        m.TextureCoordinates.Add(u, w)
    m.Normals.ComputeNormals()
    return m


def _couleurs(v):
    t = DU_TISSU[v["tissu"]]
    if gdl_teintes.dynamique(v.get("teinte")):
        t = gdl_teintes.rgb(v["teinte"], "voilage" if v["tissu"] == "voilage" else "etoffe")
    elif v["tissu"] != "voilage" and v.get("teinte"):
        t = dict((c, rgb) for c, _n, rgb in TEINTES).get(v["teinte"]) or t
    return {"tissu": t, "doublure": mt.LINGE, "corde": mt.LIN if v["tissu"] != "lin" or v.get("teinte") else mt.VELOURS_TAUPE, "tringle": gdl_teintes.Table(dict((c, rgb) for c, _n, rgb in METAUX), "metal").get(v["metal"], mt.LAITON_SATINE)}


def _construire(values, finesse=None):
    _dernier.update({"calcul": None, "msg": ""})
    if not values.get("ligne"):
        return []
    try:
        res = calcul(values, finesse)
    except RT.Refus as ex:
        _dernier["msg"] = u"%s" % ex
        return []
    _dernier["calcul"], _dernier["simule"] = res, values.get("chute", "simulee") == "simulee" and not res["contour"].troue
    _dernier["attend"] = values.get("attache") == "nouveau" or (values.get("attache") == "oui" and not values.get("embrasses"))
    c = _couleurs(res["reglages"])
    pieces = [(_maillage(q), c[q.partie], q.partie) for q in res["mailles"]]
    for m, rgb, partie in pieces:      # seul le tissu a des coordonnées à lui ; une image sur la tringle est projetée à la pose
        if partie == "tringle" and gdl_teintes.image_de(rgb) is not None:
            m.TextureCoordinates.Clear()
    return mt.plaquer_tout(pieces)


def build(values):
    return _construire(values)


def _textes(values):
    try:
        res = calcul(values)
    except (RT.Refus, KeyError, TypeError):
        return {}
    return {"Rideau": u"%s ; %s" % (RT.au_sol(res), RT.annonce(res))}


# ----------------------------------------------------------------------------
# Désigner, poser, modifier
# ----------------------------------------------------------------------------
def designer_sol(doc):
    """None (bas de la surface), un niveau en mètres, un identifiant d'objet en texte, ou False si l'utilisateur renonce."""
    import Rhino.Input.Custom as ric
    doc.Objects.UnselectAll()
    go = ric.GetObject()
    go.SetCommandPrompt(u"Sol : objet, point ou hauteur (Entrée : au bas de la surface)")
    go.EnablePreSelect(False, True)
    go.SubObjectSelect = False
    go.AcceptNothing(True)
    go.AcceptNumber(True, True)
    go.AcceptPoint(True)
    r = go.Get()
    k, R = core.unit_factor(doc), Rhino.Input.GetResult
    if r == R.Object:
        return str(go.Object(0).ObjectId)
    if r == R.Point:
        return go.Point().Z / k
    if r == R.Number:
        return go.Number() / k
    return None if r == R.Nothing else False


def designer_embrasses(doc, values):
    """Après l'OK : un rectangle par vantail, puis son point fixe au mur. Rend les réglages ; sans rectangle, le rideau n'a pas d'embrasse."""
    import Rhino.Input.Custom as ric
    if values.get("attache") != "nouveau" and not (values.get("attache") == "oui" and not values.get("embrasse_objets")):
        return values
    v, pris, k, R = dict(values), [], core.unit_factor(doc), Rhino.Input.GetResult
    ligne, _b = lire_surface(doc, gdl_lien._guid(gdl_disposer.lire_lien(v["surface"])[0]), gdl_disposer.lire_lien(v["surface"])[1])
    for i in range(int(v["vantaux"])):
        doc.Objects.UnselectAll()
        go = ric.GetObject()
        go.SetCommandPrompt(u"Rectangle horizontal autour d'un vantail" + (u" (Entrée : pas d'autre)" if i else u" (Entrée : sans embrasse)"))
        go.GeometryFilter = rdo.ObjectType.Curve
        go.EnablePreSelect(False, True)
        go.SubObjectSelect = False
        go.AcceptNothing(True)
        if go.Get() != R.Object:
            break
        oid = str(go.Object(0).ObjectId)
        P, z = _contour_embrasse(doc, oid)
        gp = ric.GetPoint()
        gp.SetCommandPrompt(u"Point fixe de la corde, sur le mur (Entrée : au bord du vantail)")
        gp.AcceptNothing(True)
        r = gp.Get()
        e = {"objet": oid, "ancre": None}
        if r == R.Point:
            q = gp.Point()
            e["ancre"] = _reperer(ligne, P, (q.X / k, q.Y / k))
        elif r != R.Nothing:
            break
        pris.append(e)
    v["embrasse_objets"], v["attache"] = pris, "oui" if pris else ""
    return v


def embrasses_script(doc, oid, face, paires):
    """Réglages d'embrasse pour un script : paires [(identifiant du rectangle, Point3d ou None)]."""
    k, (ligne, _b) = core.unit_factor(doc), lire_surface(doc, oid, face)
    out = []
    for c, p in paires:
        P, _z = _contour_embrasse(doc, c)
        out.append({"objet": c, "ancre": _reperer(ligne, P, (p.X / k, p.Y / k)) if p is not None else None})
    return {"embrasse_objets": out, "attache": "oui"}


def refus(doc, oid, face=None):
    """Raison pour laquelle cette surface ne peut pas devenir un rideau, ou None."""
    try:
        ligne, boucles = lire_surface(doc, oid, face)
        RT.calculer(ligne, boucles, lire_sol(doc, None, ligne, boucles), dict(RT.DEFAUT, finesse="leger"))
    except RT.Refus as ex:
        return u"%s" % ex
    return None


def _lier(doc, attr, values):
    oid, _f = gdl_disposer.lire_lien(values["surface"])
    sol = values.get("sol_objet")
    autres = [sol] if sol is not None and not isinstance(sol, (int, float)) else []
    if values.get("attache") == "oui":
        autres += [e["objet"] for e in values.get("embrasse_objets") or [] if doc.Objects.FindId(gdl_lien._guid(str(e["objet"]))) is not None]
    gdl_lien.lier(doc, attr, gdl_lien._guid(oid), autres)


def creer(spec_, cid=None, values=None):
    """cid : identifiant, (surface, face) ou (surface, face, sol) déjà désignés ; sinon on les demande. values : réglages déjà connus."""
    doc = sc.doc
    values = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    sol = None
    if cid is None:
        r = gdl_disposer.designer(doc, u"Surface verticale du rideau, ou face d'un volume", u"Cet objet a plusieurs faces : cliquez celle du rideau", False)
        if r is None:
            return None
        oid, face = r
    else:
        cid = cid if isinstance(cid, (list, tuple)) else (cid, None)
        oid, face = gdl_lien._guid(str(cid[0])), cid[1] if len(cid) > 1 else None
        sol = cid[2] if len(cid) > 2 else None
    try:
        ligne, boucles = lire_surface(doc, oid, face)     # avant de demander le sol : un refus arrive tout de suite
        if cid is None:
            sol = designer_sol(doc)
            if sol is False:
                return None
        values["surface"], values["sol_objet"] = gdl_disposer.ecrire_lien(oid, face), sol
        values = _ranger(values, ligne, boucles, lire_sol(doc, sol, ligne, boucles), None, lire_embrasses(doc, values, ligne))
        calcul(values, "leger")
    except RT.Refus as ex:
        rs.MessageBox(u"Rideau impossible : %s" % ex, 0, "Curiosity")
        return None
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    values = RT.contraindre(values)
    try:
        values = designer_embrasses(doc, values)
        values = relire(doc, values)
        res = calcul(values)
    except RT.Refus as ex:
        rs.MessageBox(u"Rideau impossible : %s" % ex, 0, "Curiosity")
        return None
    idx, _name = core.ensure_definition(doc, spec_, values)
    k, o = core.unit_factor(doc), values["origine"]
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    _lier(doc, attr, values)
    new = gdl_lien.poser(doc, idx, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), attr)
    print(u"Rideau : %s ; %s." % (RT.au_sol(res), RT.annonce(res)))
    doc.Views.Redraw()
    return new


def apres_options(values, doc):
    """À l'OK d'un rideau posé : surface et sol relus, sans le déplacer."""
    v = RT.contraindre(values)
    try:
        v = designer_embrasses(doc, v)
        v = relire(doc, v, v.get("origine"))
    except RT.Refus as ex:                    # surface effacée ou devenue impossible : la forme mémorisée sert encore
        print(u"Rideau : surface d'origine non relue, l'ancienne est gardée (%s)" % ex)
    try:
        calcul(v)
    except RT.Refus as ex:
        rs.MessageBox(u"Rideau inchangé : %s" % ex, 0, "Curiosity")
        return None
    return v


# -- la surface ou le sol a changé (gdl_lien)
def relire_courbe(doc, _geo, values):
    try:
        v = relire(doc, values)
        calcul(v)
    except RT.Refus as ex:
        if values.get("sol_objet") is not None and u"sol" in (u"%s" % ex).lower() and doc.Objects.FindId(gdl_lien._guid(str(values["sol_objet"]))) is None:
            z = min(p[1] for p in values["sol"]) + values["origine"][2]      # sol effacé : on garde son niveau
            return relire_courbe(doc, _geo, dict(values, sol_objet=z))
        raise gdl_lien.Refus(u"%s" % ex)
    k, o = core.unit_factor(doc), v["origine"]
    return v, rg.Point3d(o[0] * k, o[1] * k, o[2] * k)


def spec_lien(_values):
    return spec()


# ----------------------------------------------------------------------------
# Fiche
# ----------------------------------------------------------------------------
def _tabs():
    d, L = RT.DEFAUT, "length"
    u = lambda c: [(a, b) for a, b in c]
    deux = lambda c: [(a, b) for a, b, _rgb in c]
    return [
        ("Tissu et plis", [gdl_teintes.marquer(P("tissu", u"Tissu", "choice", d["tissu"], options=u(RT.TISSUS)), DU_TISSU, libre=False, image=False), gdl_teintes.marquer(P("teinte", u"Couleur", "choice", d["teinte"], options=deux(TEINTES)), TEINTES),
                           P("doublure", u"Doublure", "bool", d["doublure"]),
                           P("tete", u"Tête", "choice", d["tete"], options=u(RT.TETES)), P("ampleur", u"Ampleur (largeur de tissu / largeur couverte)", "real", d["ampleur"], 1.0, 3.0),
                           P("profondeur", u"Profondeur des plis", L, d["profondeur"], 0.03, 0.30), P("irregularite", u"Irrégularité (0 à 1)", "real", d["irregularite"], 0.0, 1.0),
                           P("graine", u"Variante", "int", d["graine"], 1, 9999)]),
        ("Pose", [P("vantaux", u"Vantaux", "choice", d["vantaux"], options=u(RT.VANTAUX)), P("cote", u"Tiré du côté", "choice", d["cote"], options=u(RT.COTES)),
                  P("ouverture", u"Ouverture (0 fermé, 1 tiré)", "real", d["ouverture"], 0.0, 1.0),
                  P("allonge", u"Tissu ajouté en bas (négatif : retiré)", L, d["allonge"], -1.0, 2.0), P("chute", u"Tissu au sol", "choice", d["chute"], options=u(RT.CHUTES)), P("retourner", u"Pièce de l'autre côté", "bool", d["retourner"]),
                  P("attache", u"Embrasse", "choice", d["attache"], options=u(RT.ATTACHES)), P("corde", u"Tour serré (0 : automatique)", L, d["corde"], 0.0, 2.0),
                  P("rail_g", u"Tête, vantail de gauche", "choice", d["rail_g"], options=u(RT.RAILS)), P("rail_d", u"Tête, vantail de droite", "choice", d["rail_d"], options=u(RT.RAILS)),
                  P("finesse", u"Finesse du maillage", "choice", d["finesse"], options=u(RT.FINESSES))]),
        ("Tringle", [P("tringle", u"Tringle", "choice", d["tringle"], options=u(RT.TRINGLES)), gdl_teintes.marquer(P("metal", u"Métal", "choice", d["metal"], options=deux(METAUX)), METAUX),
                     P("diametre", u"Diamètre", L, d["diametre"], 0.010, 0.080), P("depasse", u"Dépassement de chaque côté", L, d["depasse"], 0.0, 0.60)]),
    ]


def spec(_nom=None):
    return {"id": ID, "name": NOM, "dialog_title": "Options : rideau", "general": [], "tabs": _tabs(), "constrain": RT.contraindre, "build": build,
            "apercu": lambda values: _construire(values, "leger"), "creer": creer, "version": VERSION, "habiller": mt.habiller, "bloc_unique": True,
            "apres_options": apres_options, "texte_utilisateur": _textes, "habillage": lambda s: RH.habillage(_dernier),
            "meta": {"source": "Curiosity : rideau de tissu d'après une surface verticale", "licence": "CC BY 4.0"}}


def familles():
    return {"Rideaux": {NOM: [(NOM, PREFIX + "rideau", None, "Essentiel", "Curiosity")]}}
