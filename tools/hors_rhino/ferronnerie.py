# -*- coding: utf-8 -*-
"""Garde-corps en ferronnerie posés avec le vrai RhinoCommon : droit, à angle, courbe, en pente, sans poteau, d'après des courbes.
Lancé par tools/test_ferronnerie.py."""
from __future__ import division, print_function
import json
import math
import os
import sys
import traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto  # noqa: F401
import Rhino
CODE = sys.argv[1]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
u = sys.argv[2] if len(sys.argv) > 2 else "cm"
doc.ModelUnitSystem, K = {"cm": (Rhino.UnitSystem.Centimeters, 100.0), "m": (Rhino.UnitSystem.Meters, 1.0)}[u]
doc.ModelAbsoluteTolerance = 1e-5 * K
import Rhino.Geometry as rg
import curiosity
import garde_corps_normes as GN
import gdl_core as core
import gdl_garde_corps as GC
import tour_plan as T

import gdl_garde_corps_courbe as CB
fautes = []


def courbes_hors_rhino():
    """Une NURBS n'a pas de longueur hors de Rhino : la courbe exacte est relue en ligne serrée, et la surface où l'on cintre est calculée
    ici, exactement. Le vrai cintrage de la courbe reste à voir dans Rhino ; la déformation du motif, elle, est la vraie."""
    import gdl_repartition as R
    vraie = CB.lire

    def lire(d):
        c = vraie(d)
        P = [c.PointAt(c.Domain.ParameterAt(i / 400.0)) for i in range(401)]
        if P[0].DistanceTo(P[-1]) < 1e-9:
            P[-1] = P[0]
        return rg.PolylineCurve(P)

    class Cintrage(object):
        def __init__(self, tr):
            c = tr.courbe
            n = 400
            P = [c.PointAtNormalizedLength(i / float(n)) for i in range(n + 1)]
            d = P[1] - P[0]
            self.pose = R.repere(P[0], rg.Vector3d(d.X, d.Y, 0))
            inv = self.pose.TryGetInverse()[1]
            for i in range(n + 1):
                q = rg.Point3d(P[i])
                q.Transform(inv)
                P[i] = q
            X = [0.0]
            for a, b in zip(P, P[1:]):
                X.append(X[-1] + math.hypot(b.X - a.X, b.Y - a.Y))
            self.P, self.X, self.longueur, self.cible = P, X, X[-1], self
            self.cle = [[round(p.X, 5), round(p.Y, 5), round(p.Z, 5)] for p in P[::20]]

        def Evaluate(self, x, z, _n):
            i = min(len(self.X) - 2, max(0, int(x / self.longueur * (len(self.X) - 1))))
            while i > 0 and self.X[i] > x:
                i -= 1
            while i < len(self.X) - 2 and self.X[i + 1] < x:
                i += 1
            a, b = self.P[i], self.P[i + 1]
            v = (b - a) / (self.X[i + 1] - self.X[i])
            q = a + v * (x - self.X[i])
            return True, rg.Point3d(q.X, q.Y, q.Z + z), [v]
    CB.lire, CB.Cintrage = lire, Cintrage


courbes_hors_rhino()
P3 = lambda *p: rg.Point3d(p[0] * K, p[1] * K, (p[2] if len(p) > 2 else 0.0) * K)
ligne = lambda *P: rg.PolylineCurve([P3(*p) for p in P])


def dit(ok, quoi):
    print((u"  ok      " if ok else u"  FAUTE   ") + quoi)
    if not ok:
        fautes.append(quoi)


def pieces(oid, xf=None, d=None):
    """[(nom du bloc, maillage posé)]"""
    if d is None:
        o = doc.Objects.FindId(oid)
        xf, d = o.InstanceXform, o.InstanceDefinition
    out = []
    for o in d.GetObjects():
        if isinstance(o, Rhino.DocObjects.InstanceObject):
            out += pieces(None, rg.Transform.Multiply(xf, o.InstanceXform), o.InstanceDefinition)
        else:
            g = o.Geometry.Duplicate()
            g.Transform(xf)
            out.append((d.Name, g))
    return out


def ferme(m):
    S, F = [], []
    for p in m.SplitDisjointPieces():
        S, F = T.souder([(q.X / K, q.Y / K, q.Z / K) for q in p.Vertices.ToPoint3dArray()], [(f.A, f.B, f.C, f.D) if f.IsQuad else (f.A, f.B, f.C) for f in p.Faces])
    return T.aretes_libres(F) == 0


def poser(nom, courbe, modele="fer_volutes_c", n=None, **k):
    oid = curiosity.poser("garde-corps:" + modele, courbe, **k)[0]
    v = json.loads(doc.Objects.FindId(oid).Attributes.GetUserString(core.USER_PARAMS))
    p = pieces(oid)
    motifs = [m for d, m in p if d.startswith(u"Curiosity élément fer ")]
    dit(all(m.IsValid for _d, m in p) and motifs and all(m.Faces.TriangleCount <= 0.08 * m.Faces.Count for m in motifs),
        u"%s : %d pièces acceptées, %d travées, %d faces la plus lourde" % (nom, len(p), len(motifs), max([m.Faces.Count for m in motifs] or [0])))
    if n:
        dit(len(motifs) == n, u"%s : %d travées pour %d" % (nom, len(motifs), n))
    return oid, v, p, motifs


def essai():
    oid, v, p, mo = poser(u"droit", ligne((0, 0), (4.5, 0)), n=3)
    b = rg.BoundingBox.Empty
    for _d, m in p:
        b.Union(m.GetBoundingBox(True))
    dit(abs(b.Max.Z / K - v["hauteur"]) < 1e-4 and abs(b.Min.Z) < 1e-4 * K, u"droit : %.3f m du sol au dessus de la main courante" % (b.Max.Z / K))
    dit(all(m.GetBoundingBox(True).Min.X >= 0.0149 * K + i * 1.5 * K for i, m in enumerate(sorted(mo, key=lambda m: m.GetBoundingBox(True).Min.X))),
        u"droit : le motif s'arrête au bord des poteaux")
    b = GN.bilan(GC.mesurer(v))
    dit(not b["fautes"], u"droit : conforme %s" % b["fautes"])
    # tous les modèles, avec les réglages de la norme
    for m, nom in GC.FE.E.NOMS[:-1]:
        oid, v, p, mo = poser(nom, ligne((0, 0), (2.9, 0)), "fer_" + m)
        b = GN.bilan(GC.mesurer(v))
        dit(not b["fautes"], u"%s : conforme, hauteur %.3f, pas %.3f %s" % (nom, v["hauteur"], v["fer_pas"], b["fautes"]))
        dit(all(ferme(q) for q in mo), nom + u" : fers fermés")
    # une largeur demandée trop grande : gardée, et signalée
    oid, v, p, mo = poser(u"trop ouvert", ligne((0, 0), (2.9, 0)), "fer_simple", repartition="main", fer_pas=0.20)
    b = GN.bilan(GC.mesurer(v))
    dit(v["fer_pas"] == 0.20 and any("dans le motif" in f for f in b["fautes"]), u"pas de 20 cm : gardé et signalé (%s)" % "; ".join(b["fautes"]))
    # angle, courbe, tour complet
    oid, v, p, mo = poser(u"à angle", ligne((0, 0), (2.8, 0), (2.8, 2.8)), n=4)
    dit(len([1 for d, _m in p if d.startswith(u"Curiosity élément fer_main")]) == 1, u"à angle : une main courante d'un seul tenant")
    R = 3.0
    arc = rg.ArcCurve(rg.Arc(P3(R, 0), P3(R * math.cos(.7), R * math.sin(.7)), P3(R * math.cos(1.4), R * math.sin(1.4))))
    oid, v, p, mo = poser(u"courbe", arc)
    ecarts = [abs(math.hypot(q.X, q.Y) / K - R) for m in mo for q in m.Vertices.ToPoint3dArray()]
    dit(max(ecarts) < 0.018, u"courbe : le motif suit l'arc à %.1f mm près, épaisseur comprise" % (1000 * max(ecarts)))
    ecarts = [abs(math.hypot(q.X, q.Y) / K - R) for d, m in p if d.startswith(u"Curiosity élément fer_main") for q in m.Vertices.ToPoint3dArray()]
    dit(ecarts and max(ecarts) < 0.022, u"courbe : la main courante aussi")
    oid, v, p, mo = poser(u"cercle", rg.ArcCurve(rg.Circle(rg.Plane.WorldXY, 1.6 * K)))
    dit(all(ferme(m) for d, m in p if d.startswith(u"Curiosity élément fer_main")), u"cercle : main courante refermée")
    # pente d'un escalier, puis pente courbe
    oid, v, p, mo = poser(u"en pente", ligne((0, 0), (2.8, 0, 1.75)), entraxe=1.5)
    bas = {}
    for m in mo:
        for q in m.Vertices.ToPoint3dArray():
            bas[round(q.X / K, 2)] = min(bas.get(round(q.X / K, 2), 9), q.Z / K - 0.625 * q.X / K)
    e = [x for x in bas.values() if x < 0.12]
    dit(e and max(e) - min(e) < 0.02, u"en pente : la traverse basse reste à %.3f - %.3f m au-dessus de la pente" % (min(e), max(e)))
    b = GN.bilan(GC.mesurer(v))
    dit(all("motif" not in f for f in b["fautes"]), u"en pente : vides du motif admis (pas %.3f) %s" % (v["fer_pas"], b["fautes"]))
    helice = rg.NurbsCurve.Create(False, 3, [P3(1.5 * math.cos(a * .03), 1.5 * math.sin(a * .03), .02 * a) for a in range(63)])
    oid, v, p, mo = poser(u"pente courbe", helice)
    ecarts = [abs(math.hypot(q.X, q.Y) / K - 1.5) for m in mo for q in m.Vertices.ToPoint3dArray()]
    dit(max(ecarts) < 0.02, u"pente courbe : le motif reste sur le cylindre à %.1f mm près" % (1000 * max(ecarts)))
    # sans poteau
    oid, v, p, mo = poser(u"sans poteau", ligne((0, 0), (2.9, 0)), "fer_simple", poteau_src="aucun")
    dit(not [1 for d, _m in p if d.startswith(u"Curiosity élément fer_poteau")] and not GN.bilan(GC.mesurer(v))["fautes"], u"sans poteau : un fer ferme chaque bout")
    # un seul au milieu
    oid, v, p, mo = poser(u"un seul au milieu", ligne((0, 0), (2.9, 0)), "fer_lyres", fer_rythme="centre")
    dit(not GN.bilan(GC.mesurer(v))["fautes"], u"un seul au milieu : conforme %s" % GN.bilan(GC.mesurer(v))["fautes"])
    # mes courbes : debout, puis à plat, puis refusées
    c = [ligne((5, 5, 0), (5.1, 5, .4), (5, 5, .8)), ligne((5.1, 5, 0), (5.0, 5, .4), (5.1, 5, .8)), ligne((5, 5, 0), (5, 5, .8))]
    oid, v, p, mo = poser(u"mes courbes, debout", ligne((0, 0), (2.9, 0)), "fer_libre", motif=c)
    dit(abs(v["fer_courbes"]["l"] - .1) < 1e-4 and abs(v["fer_courbes"]["h"] - .8) < 1e-4 and len(v["fer_courbes"]["p"]) == 3, u"mes courbes : module de 10 cm sur 80")
    dit(not GN.bilan(GC.mesurer(v))["fautes"], u"mes courbes : vides mesurés, conforme %s" % GN.bilan(GC.mesurer(v))["fautes"])
    c = [ligne((5, 5), (5.3, 5.8)), ligne((5.3, 5), (5, 5.8))]
    oid, v, p, mo = poser(u"mes courbes, à plat", ligne((0, 0), (2.9, 0)), "fer_libre", motif=c, repartition="main")
    dit(any("dans le motif" in f for f in GN.bilan(GC.mesurer(v))["fautes"]), u"mes courbes trop ouvertes : signalées")
    try:
        curiosity.poser("garde-corps:fer_libre", ligne((0, 0), (2.9, 0)), motif=[ligne((0, 0, 0), (.1, 0, .5)), ligne((0, 0, 0), (0, .1, .5))])
        dit(False, u"courbes hors d'un plan : refusées")
    except curiosity.Erreur as ex:
        dit(u"plan" in u"%s" % ex, u"courbes hors d'un plan : refusées, avec la raison")


try:
    essai()
except Exception:
    fautes.append("arrêt")
    print(traceback.format_exc())
print("%d faute(s)" % len(fautes))
