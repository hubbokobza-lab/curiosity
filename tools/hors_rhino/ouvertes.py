# -*- coding: utf-8 -*-
"""Pose les outils qui suivent une courbe sur des courbes ouvertes et fermées, hors de Rhino, et dit si une pièce relie
les deux bouts (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/ouvertes.py <dossier du code> <cas.json> <sortie.json>

Lancé par tools/test_courbes_ouvertes.py, qui donne les cas : {"nom", "outil", "courbe", "reglages"}, et au besoin
"surface": hauteur de la surface élevée sur la courbe (mur-rideau), "transposee": u et v échangés. Le bloc BLOC est
dans le document : un réglage peut le nommer. L'outil « le_long » essaie gdl_repartition.le_long seul.

Mesure. Des sondes sont placées sur la corde qui va de la fin au début de la courbe, là où elle s'écarte de la courbe
(plus de ECART en plan, ou de la profondeur « large » de l'outil), à plusieurs hauteurs. « pont » : nombre de pièces qui passent à moins de PRES d'une sonde. Une
courbe ouverte n'en a aucune ; une courbe fermée n'a pas de corde, et l'on vérifie à l'inverse que tout son tour est
garni (« trous » : nombre de points de la courbe sans pièce à moins de GARNI).

Hors de Rhino, ClosestPoint et GetLength ne marchent pas sur une NURBS (réponse fausse, sans erreur) : la distance à un
solide est calculée ici, sur le contour de ses faces. L'outil « temoin » vérifie que la mesure voit bien un pont."""
from __future__ import division, print_function
import io
import json
import math
import os
import sys
import time
import traceback

CAS, SORTIE = sys.argv[2:4]


def _banc():
    """Le banc commun (doublures d'Eto, document sans fenêtre, balayage remplacé), sans sa boucle sur les entrées."""
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc.py")
    with io.open(chemin, encoding="utf-8") as f:
        t = f.read()
    ns = {"__name__": "banc", "__file__": chemin}
    exec(compile(t[:t.rindex("\nmain()")].encode("utf-8") if str is bytes else t[:t.rindex("\nmain()")], chemin, "exec"), ns)
    return ns


B = _banc()
rg, sc, curiosity, System = B["rg"], B["sc"], B["curiosity"], B["System"]
K = curiosity.core.unit_factor(sc.doc)                     # les cas sont en mètres, le document en millimètres
ECART, PRES, GARNI = 0.05 * K, 0.015 * K, 0.25 * K
HAUTEURS = [(0.05 + 0.1 * i) * K for i in range(12)]


def courbe(d):
    """Description (mètres) -> courbe Rhino, dans l'unité du document."""
    P = [rg.Point3d(p[0] * K, p[1] * K, p[2] * K) for p in d.get("points", [])]
    t = d["type"]
    if t == "polyligne":
        return rg.PolylineCurve(P)
    if t == "arc":
        return rg.ArcCurve(rg.Arc(P[0], P[1], P[2]))
    if t == "cercle":
        return rg.ArcCurve(rg.Circle(rg.Plane.WorldXY, d["rayon"] * K))
    if t == "spline":
        return rg.Curve.CreateInterpolatedCurve(P, 3)
    if t == "spline_fermee":
        return rg.Curve.CreateInterpolatedCurve(P + P[:1], 3, rg.CurveKnotStyle.ChordPeriodic)
    if t == "points_de_controle":
        return rg.NurbsCurve.Create(False, 3, P)
    if t == "polycourbe":
        pc = rg.PolyCurve()
        for m in d["morceaux"]:
            pc.Append(courbe(m))
        return pc
    raise ValueError(t)


BLOC = "essai courbes ouvertes"


def bloc():
    """Un bloc du dessin, pour les éléments « bloc » : une boîte de 30 x 4 x 80 cm, posée sur son origine."""
    if sc.doc.InstanceDefinitions.Find(BLOC) is None:
        b = rg.Mesh.CreateFromBox(rg.BoundingBox(rg.Point3d(0, -0.02 * K, 0), rg.Point3d(0.3 * K, 0.02 * K, 0.8 * K)), 1, 1, 1)
        sc.doc.InstanceDefinitions.Add(BLOC, "", rg.Point3d.Origin, [b], [B["rdo"].ObjectAttributes()])


def suivi_droit():
    """Garde-corps qui suit sa courbe : balayage et cintrage ne marchent pas hors de Rhino. On prend le repli du produit
    (Echec : l'élément est posé droit, tronçon par tronçon) ; la courbe exacte, une NURBS sans longueur ici, est relue en
    polyligne serrée. Les poteaux, les tronçons et leurs bouts restent ceux du vrai code."""
    import gdl_garde_corps_courbe as GC
    vraie = GC.lire

    def lire(d):
        c = vraie(d)
        if c is None:
            return None
        P = echantillon(c, 300)
        if P[0].DistanceTo(P[-1]) < 1e-9:
            P[-1] = P[0]
        return rg.PolylineCurve(P)

    def refus(*_a):
        raise GC.Echec("hors de Rhino")
    GC.lire, GC.balayer, GC.Cintrage = lire, refus, refus


def le_long(n=3000):
    """Polylignes au hasard : nombre de celles dont le dernier élément n'est pas au bout du tracé."""
    import random
    import gdl_repartition as R
    random.seed(7)
    rate = 0
    for _i in range(n):
        b = rg.Point3d(random.uniform(1, 9), random.uniform(0, 5), 0)
        d = rg.Point3d(b.X + random.uniform(1, 5), b.Y + random.uniform(-3, 3), random.uniform(0, 1))
        for sommets in (False, True):
            ps = R.le_long([rg.Point3d(0, 0, 0), b, d], random.uniform(0.3, 2.0), sommets=sommets)
            if ps[-1][0].DistanceTo(d) > 1e-6 or ps[0][0].DistanceTo(rg.Point3d.Origin) > 1e-6:
                rate += 1
    return {"pont": rate, "trous": 0, "pieces": 2 * n, "ferme": False}


def echantillon(c, n=400):
    dom = c.Domain
    return [c.PointAt(dom.ParameterAt(i / n)) for i in range(n + 1)]


def _plan(a, b):
    return math.hypot(a.X - b.X, a.Y - b.Y)


def sondes(c, large):
    """Points de la corde fin -> début qui s'écartent de la courbe, à la hauteur de la corde (la courbe peut être en pente)."""
    E = echantillon(c)
    a, b = c.PointAtEnd, c.PointAtStart
    out = []
    for i in range(1, 60):
        p = a + (b - a) * (i / 60.0)
        if min(_plan(p, q) for q in E) > large:
            out.append(p)
    return out


def pieces(geo, xf, vus):
    """Pièces de l'objet posé, blocs ouverts : (géométrie, sa place)."""
    if isinstance(geo, rg.InstanceReferenceGeometry):
        x = rg.Transform.Multiply(xf, geo.Xform)
        for o in sc.doc.InstanceDefinitions.FindId(geo.ParentIdefId).GetObjects():
            pieces(o.Geometry, x, vus)
        return
    if isinstance(geo, (rg.Extrusion, rg.Surface)):
        geo = geo.ToBrep()
    if isinstance(geo, (rg.Mesh, rg.Brep)):
        vus.append((geo, xf))


class Pan(object):
    """Polygone plan, trous compris : boucles de points, dans l'espace."""
    def __init__(self, boucles):
        self.boucles = boucles
        x = y = z = 0.0
        b = boucles[0]
        for p, q in zip(b, b[1:] + b[:1]):       # normale de Newell
            x += (p[1] - q[1]) * (p[2] + q[2])
            y += (p[2] - q[2]) * (p[0] + q[0])
            z += (p[0] - q[0]) * (p[1] + q[1])
        n = math.sqrt(x * x + y * y + z * z)
        self.n = (x / n, y / n, z / n) if n > 1e-9 else None
        self.min = [min(p[k] for p in b) for k in range(3)]
        self.max = [max(p[k] for p in b) for k in range(3)]

    def hauteur(self, p):
        o = self.boucles[0][0]
        return sum(self.n[k] * (p[k] - o[k]) for k in range(3))

    def pres(self, p, d):
        if any(p[k] < self.min[k] - d or p[k] > self.max[k] + d for k in range(3)):
            return False
        for b in self.boucles:
            for a, c in zip(b, b[1:] + b[:1]):
                v = [c[k] - a[k] for k in range(3)]
                l2 = sum(e * e for e in v)
                s = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, sum(v[k] * (p[k] - a[k]) for k in range(3)) / l2))
                if sum((a[k] + v[k] * s - p[k]) ** 2 for k in range(3)) < d * d:
                    return True
        if self.n is None or abs(self.hauteur(p)) >= d:
            return False
        i, j = [(1, 2), (0, 2), (0, 1)][max(range(3), key=lambda k: abs(self.n[k]))]
        h = self.hauteur(p)
        x, y = p[i] - h * self.n[i], p[j] - h * self.n[j]
        dedans = False
        for b in self.boucles:
            for a, c in zip(b, b[1:] + b[:1]):
                if (a[j] > y) != (c[j] > y) and x < (c[i] - a[i]) * (y - a[j]) / (c[j] - a[j]) + a[i]:
                    dedans = not dedans
        return dedans


def _pt(p, xf):
    q = rg.Point3d(p)
    q.Transform(xf)
    return (q.X, q.Y, q.Z)


def _face(f, xf):
    """Face -> Pan : son contour si elle est plane, sinon une grille de facettes."""
    boucles = []
    for lp in f.Loops:
        b = []
        for tr in lp.Trims:
            e = tr.Edge
            if e is None:
                continue
            n = 1 if e.IsLinear(0.001 * K) else 16
            q = [e.PointAt(e.Domain.ParameterAt(i / n)) for i in range(n + 1)]
            b.extend((q[::-1] if tr.IsReversed() else q)[:-1])
        if len(b) > 2:
            boucles.append([_pt(q, xf) for q in b])
    s, du, dv = f.UnderlyingSurface(), f.Domain(0), f.Domain(1)
    if boucles:
        boucles.sort(key=lambda b: -max(max(p[k] for p in b) - min(p[k] for p in b) for k in range(3)))     # le bord d'abord
        pan = Pan(boucles)
        milieux = [_pt(s.PointAt(du.ParameterAt(u), dv.ParameterAt(v)), xf) for u in (0.2, 0.5, 0.8) for v in (0.2, 0.5, 0.8)]
        if pan.n is not None and max(abs(pan.hauteur(p)) for p in milieux + [q for b in boucles for q in b]) < 0.002 * K:
            return [pan]

    def longueur(g):
        q = [_pt(g(i / 24.0), xf) for i in range(25)]
        return sum(math.sqrt(sum((a[k] - b[k]) ** 2 for k in range(3))) for a, b in zip(q, q[1:]))
    nu = longueur(lambda x: s.PointAt(du.ParameterAt(x), dv.Mid))
    nv = longueur(lambda x: s.PointAt(du.Mid, dv.ParameterAt(x)))
    nu, nv = [max(2, min(100, int(l / (0.15 * K)) + 1)) for l in (nu, nv)]
    G = [[_pt(s.PointAt(du.ParameterAt(i / nu), dv.ParameterAt(j / nv)), xf) for j in range(nv + 1)] for i in range(nu + 1)]
    out = []
    for i in range(nu):
        for j in range(nv):
            a, b, c, d = G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1]
            out += [Pan([[a, b, c]]), Pan([[a, c, d]])]
    return out


class Piece(object):
    """Une pièce à sa place, et la réponse à « passe-t-elle à moins de d du point p ? »."""
    def __init__(self, g, xf):
        self.maille = None
        if isinstance(g, rg.Mesh):
            self.maille = g.DuplicateMesh()
            self.maille.Transform(xf)
            bb = self.maille.GetBoundingBox(True)
            self.min, self.max = (bb.Min.X, bb.Min.Y, bb.Min.Z), (bb.Max.X, bb.Max.Y, bb.Max.Z)
            return
        self.pans = [p for i in range(g.Faces.Count) for p in _face(g.Faces[i], xf)]
        self.min = [min(p.min[k] for p in self.pans) for k in range(3)]
        self.max = [max(p.max[k] for p in self.pans) for k in range(3)]

    def pres(self, p, d):
        if any(p[k] < self.min[k] - d or p[k] > self.max[k] + d for k in range(3)):
            return False
        if self.maille is not None:
            o = rg.Point3d(*p)
            return self.maille.ClosestPoint(o).DistanceTo(o) < d
        return any(q.pres(p, d) for q in self.pans)


def mesurer(ids, c, ferme, large=None, haut=None, monte=None):
    """large, haut : profondeur et hauteur de l'objet (m) ; monte : hauteur atteinte par un objet qui monte sur une courbe à plat."""
    vus = []
    for i in ids:
        o = sc.doc.Objects.FindId(i)
        if o is not None:
            pieces(o.Geometry, rg.Transform.Identity, vus)
    M = [Piece(g, xf) for g, xf in vus]
    r = {"pieces": len(vus)}
    H = [h for h in HAUTEURS if haut is None or h < haut * K]
    Z = [0.02 * K, 0.1 * K, 0.5 * K, 0.9 * K]
    if monte:
        H = Z = [0.1 * K * i for i in range(1, int(monte * 10))]
    if not ferme:
        S = sondes(c, (large or 0.0) * K or ECART)
        P = [(p.X, p.Y, p.Z + z) for p in S for z in H]
        r["sondes"] = len(S)
        touchees = [m for m in M if any(m.pres(p, PRES) for p in P)]
        r["pont"] = len(touchees)
        r["ponts"] = [[round(x / K, 2) for x in list(m.min) + list(m.max)] for m in touchees[:6]]
    # tout le long de la courbe, une pièce à portée, à une hauteur au moins
    vides = []
    for p in echantillon(c, 120):
        if not any(m.pres((p.X, p.Y, p.Z + z), max(GARNI, (large or 0.0) * K)) for z in Z for m in M):
            vides.append([round(p.X / K, 2), round(p.Y / K, 2), round(p.Z / K, 2)])
    r["trous"], r["vides"] = len(vides), vides[:5]
    return r


def temoin(c, pont):
    """Un muret de 1 m sur la courbe, plus un panneau de la fin au début si pont, posés dans un bloc cisaillé comme un
    panneau de garde-corps en pente : la mesure doit le voir."""
    P = echantillon(c, 60)
    ids = []
    for a, b in list(zip(P, P[1:])) + ([(c.PointAtEnd, c.PointAtStart)] if pont else []):
        L = _plan(a, b)
        d = sc.doc.InstanceDefinitions.Add("temoin %d" % sc.doc.InstanceDefinitions.Count, "", rg.Point3d.Origin,
                                           [rg.Box(rg.Plane.WorldXY, rg.Interval(0, L), rg.Interval(-5, 5), rg.Interval(0, K)).ToBrep()],
                                           [B["rdo"].ObjectAttributes()])
        x = rg.Transform.Multiply(rg.Transform.Translation(a.X, a.Y, a.Z),
                                  rg.Transform.Rotation(math.atan2(b.Y - a.Y, b.X - a.X), rg.Vector3d.ZAxis, rg.Point3d.Origin))
        x = rg.Transform.Multiply(x, rg.Transform.Shear(rg.Plane.WorldXY, rg.Vector3d(1, 0, (b.Z - a.Z) / L), rg.Vector3d(0, 1, 0),
                                                        rg.Vector3d(0, 0, 1)))
        ids.append(sc.doc.Objects.AddInstanceObject(d, x))
    return ids


def entree(d, c):
    """Objet d'entrée ajouté au document : la courbe, ou la surface élevée sur elle."""
    if not d.get("surface"):
        return sc.doc.Objects.AddCurve(c)
    s = rg.Surface.CreateExtrusion(c, rg.Vector3d(0, 0, d["surface"] * K))
    if d.get("transposee"):
        s = s.Transpose()
    return sc.doc.Objects.AddSurface(s)


def main():
    """Une ligne JSON par cas, écrite au fur et à mesure : si Rhino s'arrête net (balayage), l'appelant reprend après."""
    with io.open(CAS, encoding="utf-8") as f:
        cas = json.loads(f.read())
    B["SOUDER"] = False
    B["preparer"]()
    suivi_droit()
    bloc()
    for d in cas:
        with io.open(SORTIE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"debut": d["nom"]}, ensure_ascii=False) + u"\n")
        r = {"nom": d["nom"]}
        try:
            if d["outil"] == "le_long":
                r.update(le_long())
            else:
                c = courbe(d["courbe"])
                ferme = bool(c.IsClosed)
                r["ferme"] = ferme
                avant = set(o.Id for o in sc.doc.Objects)
                reglages = dict((str(k), v) for k, v in d.get("reglages", {}).items())
                t0 = time.time()
                ids = temoin(c, d["pont"]) if d["outil"] == "temoin" else curiosity.poser(d["outil"], entree(d, c), **reglages)
                t1 = time.time()
                r.update(mesurer([i for i in ids], c, ferme, d.get("large"), d.get("surface"), d.get("monte")))
                r["temps"] = [round(t1 - t0, 1), round(time.time() - t1, 1)]
                r["messages"] = [u"%s" % m for m in getattr(ids, "messages", ())][-3:]
                for o in [o for o in sc.doc.Objects if o.Id not in avant]:
                    sc.doc.Objects.Delete(o, True)
        except Exception:
            r["echec"] = traceback.format_exc()[-500:]
        with io.open(SORTIE, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False, default=int) + u"\n")


main()
