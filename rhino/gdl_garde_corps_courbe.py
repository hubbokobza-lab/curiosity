# -*- coding: utf-8 -*-
"""Garde-corps qui suit la vraie courbe : tracé exact, panneaux et motifs cintrés, main courante balayée.

    c = lire(decrire(crv, k, origine))   courbe exacte rangée dans les réglages (mètres), et relue
    T = Trace(c, entraxe, sommets)       poteaux, tronçons entre poteaux
    f = Cintrage(troncon)                déforme ce qui est dessiné droit (x de 0 à f.longueur) sur le tronçon
    balayer(pieces, c, z)                section d'une lisse droite, balayée sur la courbe

Tout est en mètres. Le cintrage plaque le plan x-z d'un élément droit sur la surface verticale élevée sur la
courbe (SporphSpaceMorph) : les verticales restent verticales, l'épaisseur est gardée et la pente est suivie.
FlowSpaceMorph, employé par gdl_moulure, incline les verticales dès que la courbe monte ; il demande une courbe
à plat, ce qu'un rampant n'est pas.
"""
from __future__ import division, print_function, absolute_import
import hashlib, json, math
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import garde_corps_plan as GP
import gdl_maillage_leger
import gdl_quads
import gdl_repartition as R

VERSION = "1"
TOL = 1e-4                         # précision de la déformation et du balayage
FLECHE = 5e-4                      # une portion qui s'écarte moins de sa corde est droite
SEUIL_ANGLE = math.radians(10.0)   # même seuil que gdl_repartition.angles_vifs
Z0, Z1 = -1.0, 4.0                 # hauteurs couvertes par la surface d'appui


# ----------------------------------------------------------------------------
# Courbe exacte dans les réglages
# ----------------------------------------------------------------------------
def decrire(crv, k, o):
    """Courbe Rhino -> dictionnaire (NURBS, mètres, relative au point o en mètres). None pour une polyligne : ses
    sommets suffisent."""
    if crv.TryGetPolyline()[0]:
        return None
    n = crv.ToNurbsCurve()
    pts = []
    for i in range(n.Points.Count):
        p = n.Points[i]
        q = p.Location
        pts.append([round(q.X / k - o[0], 7), round(q.Y / k - o[1], 7), round(q.Z / k - o[2], 7), round(p.Weight, 9)])
    return {"degre": n.Degree, "points": pts, "noeuds": [round(n.Knots[i], 9) for i in range(n.Knots.Count)]}


def lire(d):
    """Dictionnaire de decrire() -> NurbsCurve (mètres), ou None."""
    try:
        pts = d["points"]
        rationnelle = any(abs(p[3] - 1.0) > 1e-9 for p in pts)
        n = rg.NurbsCurve(3, rationnelle, int(d["degre"]) + 1, len(pts))
        for i, p in enumerate(pts):
            n.Points.SetPoint(i, rg.Point3d(p[0], p[1], p[2]), float(p[3]))
        for i, t in enumerate(d["noeuds"]):
            n.Knots[i] = float(t)
        return n if n.IsValid else None
    except Exception:
        return None


def approcher(pts):
    """Courbe lissée par les sommets du découpage, pour un garde-corps posé avant que la courbe exacte soit gardée."""
    pc = rg.PolyCurve()
    coupes = [0] + R.angles_vifs(pts) + [len(pts) - 1]
    for i0, i1 in zip(coupes, coupes[1:]):
        q = pts[i0:i1 + 1]
        droits = GP.longs_segments([a.DistanceTo(b) for a, b in zip(q, q[1:])])
        i = 0
        while i < len(droits):
            j = i + 1
            if droits[i]:
                pc.Append(rg.LineCurve(q[i], q[j]))
            else:
                while j < len(droits) and not droits[j]:
                    j += 1
                t0 = q[i] - q[i - 1] if i > 0 else rg.Vector3d.Unset
                t1 = q[j + 1] - q[j] if j < len(droits) else rg.Vector3d.Unset
                for t in (t0, t1):
                    if t.IsValid:
                        t.Unitize()
                c = rg.Curve.CreateInterpolatedCurve(q[i:j + 1], 3, rg.CurveKnotStyle.Chord, t0, t1)
                pc.Append(c if c is not None else rg.PolylineCurve(q[i:j + 1]))
            i = j
    return pc.ToNurbsCurve()


# ----------------------------------------------------------------------------
# Tracé
# ----------------------------------------------------------------------------
def _derivee(c, t, cote):
    v = c.DerivativeAt(t, 1, cote)[1]
    v.Unitize()
    return v


class Troncon(object):
    """Portion de courbe entre deux poteaux (ou deux angles). a, b : ses bouts ; droit : à moins de FLECHE de sa corde."""
    def __init__(self, courbe, s0, s1):
        self.s0, self.s1 = s0, s1
        t0 = courbe.Domain.Min if s0 <= GP.TOL else courbe.LengthParameter(s0)[1]
        L = courbe.GetLength()
        t1 = courbe.Domain.Max if s1 >= L - GP.TOL else courbe.LengthParameter(s1)[1]
        self.courbe = courbe.Trim(t0, t1) or courbe.DuplicateCurve()
        self.a, self.b = self.courbe.PointAtStart, self.courbe.PointAtEnd
        self.droit = self.courbe.IsLinear(FLECHE)


class Trace(object):
    """Courbe, angles vifs, poteaux et tronçons."""
    def __init__(self, courbe, entraxe, sommets=True):
        self.courbe = courbe
        self.L = courbe.GetLength()
        self.ferme = courbe.IsClosed
        self.coupes = [0.0] + self._angles() + [self.L]
        self.s_poteaux = GP.poteaux(self.coupes, entraxe, sommets, self.ferme)

    def _angles(self):
        c, dom, out = self.courbe, self.courbe.Domain, []
        t = dom.Min
        for _i in range(10000):
            ok, t = c.GetNextDiscontinuity(rg.Continuity.G1_continuous, t, dom.Max)
            if not ok or t >= dom.Max - 1e-9:
                break
            u = _derivee(c, t, rg.CurveEvaluationSide.Below)
            v = _derivee(c, t, rg.CurveEvaluationSide.Above)
            if rg.Vector3d.VectorAngle(u, v) > SEUIL_ANGLE:
                out.append(c.GetLength(rg.Interval(dom.Min, t)))
        return out

    def point(self, s):
        """(point, tangente) à l'abscisse s ; à un angle, la tangente est celle de la portion qui commence."""
        dom = self.courbe.Domain
        if s >= self.L - GP.TOL:
            return self.courbe.PointAtEnd, _derivee(self.courbe, dom.Max, rg.CurveEvaluationSide.Below)
        t = dom.Min if s <= GP.TOL else self.courbe.LengthParameter(s)[1]
        for c in self.coupes[1:-1]:        # longueur -> paramètre : tomber exactement du bon côté de l'angle
            if abs(s - c) < GP.TOL:
                t = min(dom.Max, t + 1e-7 * dom.Length)
        return self.courbe.PointAt(t), _derivee(self.courbe, t, rg.CurveEvaluationSide.Above)

    def poteaux(self):
        return [self.point(s) for s in self.s_poteaux]

    def troncons(self):
        return [Troncon(self.courbe, a, b) for a, b in GP.troncons(self.s_poteaux, self.coupes)]

    def portions(self):
        """Portions entre deux angles vifs, poteaux ignorés (lisse en bloc). Un tour complet est coupé en deux : un
        élément déformé jusqu'à se rejoindre lui-même n'est plus un volume fermé."""
        c = self.coupes
        if self.ferme and len(c) == 2:
            c = [0.0, self.L / 2.0, self.L]
        return [Troncon(self.courbe, a, b) for a, b in zip(c, c[1:])]


# ----------------------------------------------------------------------------
# Cintrage d'un élément dessiné droit
# ----------------------------------------------------------------------------
class Cintrage(object):
    """Déformation d'un élément droit (x de 0 à longueur, z vers le haut, y = 0 sur la courbe) vers un tronçon.
    Le résultat est dans le repère local du tronçon : pose le remet en place. cle : ce qui distingue sa forme."""
    def __init__(self, tr):
        c = tr.courbe.ToNurbsCurve()
        plan = c.DuplicateCurve()
        plan.Transform(rg.Transform.PlanarProjection(rg.Plane.WorldXY))
        self.longueur = plan.GetLength()
        n = GP.divisions(self.longueur)
        # points à égale distance en plan : x de l'élément droit = longueur parcourue en plan
        ts = [plan.Domain.Min] + [plan.LengthParameter(self.longueur * i / n)[1] for i in range(1, n)] + [plan.Domain.Max]
        pts = [c.PointAt(t) for t in ts]
        d0, d1 = plan.TangentAtStart, plan.TangentAtEnd
        q = GP.forme_locale([(p.X, p.Y, p.Z) for p in pts], (d0.X, d0.Y))
        self.pose = R.repere(pts[0], d0)
        self.cle = [VERSION, q]
        ok, inv = self.pose.TryGetInverse()
        loc = [rg.Point3d(p) for p in pts]
        for p in loc:
            p.Transform(inv)
        t0, t1 = c.TangentAtStart, c.TangentAtEnd
        t0.Transform(inv)
        t1.Transform(inv)
        appui = rg.Curve.CreateInterpolatedCurve(loc, 3, rg.CurveKnotStyle.Chord, t0, t1)
        appui.Translate(rg.Vector3d(0, 0, Z0))
        # CreateExtrusion : première direction verticale, seconde le long de la courbe ; échangées pour suivre la base
        self.cible = rg.Surface.CreateExtrusion(appui, rg.Vector3d(0, 0, Z1 - Z0)).Transpose()
        self.cible.SetDomain(0, rg.Interval(0, self.longueur))
        self.cible.SetDomain(1, rg.Interval(Z0, Z1))
        self.base = rg.PlaneSurface(rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis),
                                    rg.Interval(0, self.longueur), rg.Interval(Z0, Z1))
        from Rhino.Geometry.Morphs import SporphSpaceMorph
        self.morph = SporphSpaceMorph(self.base, self.cible)
        self.morph.PreserveStructure = False
        self.morph.QuickPreview = False
        self.morph.Tolerance = TOL

    def deformer(self, g):
        """Copie déformée de g, ou None si Rhino n'y arrive pas."""
        g = g.ToBrep() if isinstance(g, rg.Extrusion) else g.Duplicate()
        if isinstance(g, rg.Brep):
            g.MakeDeformable()
        if not self.morph.Morph(g):
            return None
        return g if g.IsValid else None

    def pieces(self, geos):
        """[(géométrie, couleur, kind)] d'un composant -> les mêmes, cintrées. Lève Echec si une pièce résiste."""
        out = []
        for g, col, kind in geos:
            c = self.deformer(g)
            if c is None:
                raise Echec("une pièce n'a pas pu être cintrée")
            out.append((c, col, kind))
        return out

    def bloc(self, doc, d, xf, k):
        """Définition cintrée du bloc d, d'abord ajusté par xf (mètres). Attributs des pièces gardés."""
        nom = "%s%s cintré %s" % (R.PREFIXE_DEF, d.Name, _hash([d.Name, _empreinte(d), _matrice(xf), self.cle, gdl_quads.VERSION]))
        deja = doc.InstanceDefinitions.Find(nom)
        if deja is not None:
            return deja
        geoms, attrs = [], []
        _decomposer(d, rg.Transform.Multiply(xf, rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k)), geoms, attrs)
        out = []
        for g in geoms:
            c = self.deformer(g)
            if c is None:
                raise Echec("le bloc « %s » n'a pas pu être cintré" % d.Name)
            c.Transform(rg.Transform.Scale(rg.Point3d.Origin, k))
            out.append(c)
        if not out:
            raise Echec("le bloc « %s » n'a rien qui se cintre (ni surface, ni maillage, ni courbe)" % d.Name)
        gdl_maillage_leger.finir(doc, out, attrs)
        idx = doc.InstanceDefinitions.Add(nom, "Bloc « %s » cintré" % d.Name, rg.Point3d.Origin, out, attrs)
        return doc.InstanceDefinitions[idx] if idx >= 0 else None


def sans_isocurves(doc, attr, rgb=None):
    """Une surface déformée a beaucoup de nœuds : sans cela, Rhino dessine une grille sur les vitrages cintrés."""
    attr.WireDensity = -1


class Echec(Exception):
    """La déformation a échoué : l'élément est posé droit."""


def _hash(x):
    return hashlib.md5(json.dumps(x, sort_keys=True, ensure_ascii=not R.core.IRONPYTHON).encode("utf-8")).hexdigest()[:10]


def _matrice(xf):
    return [round(xf[i, j], 5) for i in range(3) for j in range(4)]


def _empreinte(d):
    """Contenu d'un bloc : change quand on le modifie (BlockEdit), pour ne pas reprendre une version périmée."""
    out = []
    for o in d.GetObjects():
        if isinstance(o, rdo.InstanceObject):
            out.append([_matrice(o.InstanceXform), _empreinte(o.InstanceDefinition)])
        else:
            out.append([str(o.Geometry.DataCRC(System.UInt32(0))), o.Attributes.ObjectColor.ToArgb(), o.Attributes.LayerIndex])
    return out


def _decomposer(d, xf, geoms, attrs):
    """Pièces déformables d'un bloc, blocs imbriqués compris. Textes, cotes et hachures sont laissés de côté."""
    for o in d.GetObjects():
        if isinstance(o, rdo.InstanceObject):
            _decomposer(o.InstanceDefinition, rg.Transform.Multiply(xf, o.InstanceXform), geoms, attrs)
            continue
        g = o.Geometry
        g = g.ToBrep() if isinstance(g, (rg.Extrusion, rg.Surface)) else g.Duplicate()
        if not isinstance(g, (rg.Brep, rg.Mesh, rg.Curve, rg.SubD)):
            continue
        g.Transform(xf)
        geoms.append(g)
        a = o.Attributes.Duplicate()
        sans_isocurves(None, a)
        attrs.append(a)


# ----------------------------------------------------------------------------
# Main courante et lisses : section balayée
# ----------------------------------------------------------------------------
def balayer(pieces, courbe, z):
    """pieces : lisse droite d'un mètre selon x [(brep, couleur, kind)] -> la même section balayée sur la courbe
    montée de z. La section reste d'aplomb ; les angles vifs sont coupés d'onglet. Lève Echec."""
    rail = courbe.DuplicateCurve()
    rail.Translate(rg.Vector3d(0, 0, z))
    t = rail.TangentAtStart
    cote = rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, t)
    if not cote.Unitize():
        raise Echec("la courbe part à la verticale")
    coupe = rg.Plane(rg.Point3d(0.5, 0, 0), rg.Vector3d.YAxis, rg.Vector3d.ZAxis)
    pose = rg.Transform.PlaneToPlane(coupe, rg.Plane(rail.PointAtStart, cote, rg.Vector3d.CrossProduct(t, cote)))
    out = []
    for g, col, kind in pieces:
        b = g if isinstance(g, rg.Brep) else rg.Brep.TryConvertBrep(g)
        ok, sections, _pts = Rhino.Geometry.Intersect.Intersection.BrepPlane(b, coupe, TOL)
        sections = [s for s in rg.Curve.JoinCurves(sections, TOL) if s.IsClosed] if ok and sections else []
        for s in sections:
            s.Transform(pose)
            sw = rg.SweepOneRail()
            sw.SetRoadlikeUpDirection(rg.Vector3d.ZAxis)
            sw.ClosedSweep = rail.IsClosed
            sw.SweepTolerance = TOL
            sw.MiterType = 1
            res = sw.PerformSweep(rail, s)
            for r in (res or []):
                c = r if rail.IsClosed else (r.CapPlanarHoles(TOL) or r)
                if c.SolidOrientation == rg.BrepSolidOrientation.Inward:
                    c.Flip()
                if not c.IsValid:
                    raise Echec("le balayage de la lisse n'est pas valide")
                out.append((c, col, kind))
    if not out:
        raise Echec("la section de la lisse n'a pas pu être balayée")
    return out
