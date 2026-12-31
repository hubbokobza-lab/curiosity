# -*- coding: utf-8 -*-
"""Le plugin (C#) et Python rendent-ils les mêmes nombres ? Lancé par tools/test_natif.py : dossier du code, plugin compilé, famille."""
from __future__ import division, print_function
import math
import os
import sys
import time
CODE, DLL, FAMILLE = sys.argv[1:4]
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(CODE, "rhino"), CODE, os.path.join(CODE, "tools")]
import sans_eto  # noqa: F401
import System
System.Reflection.Assembly.LoadFrom(DLL)
import natif
fautes = []


def comparer(nom, f):
    """f() deux fois : par le plugin, puis en Python. Égalité exacte."""
    out = []
    for actif in (True, False):
        natif.ACTIF = actif
        t = time.time()
        r = f()
        out.append((r, time.time() - t))
    (a, ta), (b, tb) = out
    print((u"  ok      " if a == b else u"  FAUTE   ") + u"%s : plugin %.2f s, Python %.2f s" % (nom, ta, tb))
    if a != b:
        fautes.append(nom)
        try:
            print(u"          écart %g" % max(abs(x - y) for p, q in zip(a[0], b[0]) for x, y in zip(p, q)))
        except Exception:
            print(u"          %r / %r" % (str(a)[:200], str(b)[:200]))


natif.ACTIF = True
if natif.moteur("MoteurTissu", 1) is None or natif.moteur("Calcul", 1) is None:
    print(u"  FAUTE   le plugin compilé ne donne pas ses moteurs")
    sys.exit(1)

if FAMILLE == "tissu":
    import tissu as T

    def drap(contact, soi=0.0, rails=False):
        def f():
            n = 14
            P = [(i * 0.03, j * 0.03, 0.12 + 0.004 * math.sin(i + 2 * j)) for j in range(n) for i in range(n)]
            F = [t for j in range(n - 1) for i in range(n - 1) for t in ((j * n + i, j * n + i + 1, j * n + i + n), (j * n + i + 1, j * n + i + n + 1, j * n + i + n))]
            t = T.Tissu(P, F)
            t.tisser()
            t.contact_soi = soi
            t.contact = contact() if contact else None
            if rails:
                t.glisser(0, (0, 0, 0.12), (0.2, 0, 0.12))
                t.tenir(n - 1)
            etats = [e["pas"] for e in t.calculer(90, 1e9)]
            t.avancer(7)
            t.deplacer(0.01, 0.0, 0.0)
            t.avancer(20)
            return t.points(), etats, t.vitesse, t.volume, t.fait, t.calme
        return f
    boite = ([(x, y, z) for z in (0.0, 0.05) for y in (0.1, 0.25) for x in (0.1, 0.3)], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    feuille = ([(-1, -1, 0), (1, -1, 0), (1, 1, 0.02), (-1, 1, 0.02)], [(0, 1, 2, 3)])
    comparer(u"drap libre, rail et point tenu", drap(None, rails=True))
    comparer(u"drap sur un plan", drap(lambda: T.contact_plan((0, 0, 0), (0, 0.1, 1))))
    comparer(u"drap sur une boîte et une feuille", drap(lambda: T.ContactMaillage([boite, feuille])))
    comparer(u"plusieurs obstacles", drap(lambda: T.Obstacles([T.ContactMaillage([boite]), T.ContactMaillage([feuille])])))
    comparer(u"contacts réunis", drap(lambda: T.contacts(T.contact_plan((0, 0, 0), (0, 0, 1)), T.ContactMaillage([boite]))))
    comparer(u"obstacle décrit en Python seulement", drap(lambda: lambda i, x, y, z: (x, y, 0.02 * math.sin(9 * x), 0.0, 0.0, 1.0)))
    comparer(u"drap qui se touche", drap(lambda: T.contact_plan((0, 0, 0), (0, 0, 1)), soi=0.024))
elif FAMILLE == "coussins":
    import test_coussins as TC
    import tissu as T

    def pose(nom):
        def f():
            boites, feuille, liste = TC.CAS[nom]
            support = T.ContactMaillage([TC.boite(*b) for b in boites] + ([feuille] if feuille else [])) if boites or feuille else None
            faits, out = [], []
            for contour, O, axes, reg in liste:
                ob = T.Obstacles(([support] if support else []) + [T.ContactMaillage([q]) for q in faits]) if support else None
                r = TC.faire(contour, O, axes, dict(reg, finesse="legere"), ob)
                faits.append((r["points"], r["dessus"] + r["dessous"]))
                out.append((r["points"], r["volume"], r["epaisseur"], r["chute"]))
            return [p for q in out for p in q[0]], [q[1:] for q in out]
        return f
    for nom in (u"carré sur le sol", u"deux adossés", u"pile de trois", u"capiton", u"sans support"):
        comparer(nom, pose(nom if nom in TC.CAS else nom.encode("utf-8")))
elif FAMILLE == "rideaux":
    import rideau_tissu as R
    import rideaux_essai as E

    def rideau(nom, **v):
        def f():
            r = E.calculer(nom, R, **dict(v, finesse="leger", chute="simulee"))
            return [p for m in r["mailles"] for p in m.V], len(r["mailles"])
        return f
    comparer(u"rideau droit qui traîne", rideau("traine"))
    comparer(u"rideau courbe qui traîne", rideau("courbe", allonge=0.2))
    E.CAS["ondule"] = ([(0.02 * i, 0.12 * math.sin(0.05 * i)) for i in range(121)],) + tuple(E.CAS["courbe"][1:])
    comparer(u"rideau sur un mur qui ondule", rideau("ondule", allonge=0.2))
    comparer(u"rideau retenu par une embrasse", rideau("embrasse"))
elif FAMILLE == "formes":
    import random
    import Rhino.Geometry as rg
    import gdl_quads as Q
    import rideau_tissu as R
    import tapis_plan as TP

    def grille(n, graine, bruit):
        r = random.Random(graine)
        S = [(i * 0.1 + bruit * r.random(), j * 0.1 + bruit * r.random(), 0.1 * math.sin(i * 0.4) + bruit * r.random()) for j in range(n) for i in range(n)]
        F = []
        for j in range(n - 1):
            for i in range(n - 1):
                a, b, c, d = j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i
                q = r.random()
                F += [(a, b, c), (a, c, d)] if q < 0.45 else [(a, b, d), (b, c, d)] if q < 0.9 else [(a, b, c, d)]
        r.shuffle(F)
        return S, F + [F[0], (0, 0, 1)]           # un doublon et une face nulle : les choix restent les mêmes
    for k, bruit in enumerate((0.0, 0.01, 0.03, 0.06)):
        S, F = grille(40, k, bruit)
        comparer(u"triangles réunis, bruit %.2f" % bruit, lambda: Q.reunir_faces(S, F))

    def maillage(loin):
        def f():
            m = rg.Mesh.CreateFromSphere(rg.Sphere(rg.Point3d(loin, 0, 0), 0.5), 40, 24)
            m.Faces.ConvertQuadsToTriangles()
            Q.reunir(m)
            return [tuple(f) for f in [(q.A, q.B, q.C, q.D) for q in m.Faces]]
        return f
    comparer(u"sphère réunie", maillage(0.0))
    comparer(u"sphère loin de l'origine", maillage(5e4))
    for k in range(6):
        r = random.Random(k)
        S, D, x = [], [], 0.0
        for i in range(400):
            x += 0.01 * (r.random() - 0.25)
            S.append(x)
            D.append(0.05 * math.sin(i * 0.3) + 0.02 * r.random())
        comparer(u"plis qui se croisent, %d" % k, lambda: sorted(R._traverses(S, D, 5)))

    def pile(trous):
        def f():
            r, P = random.Random(4), []
            for i in range(5):
                l, h = 1.2 + r.random(), 0.8 + r.random()
                C = [(-l / 2, -h / 2), (l / 2, -h / 2), (l / 2, h / 2), (-l / 2, h / 2)]
                fr = ([(x * 1.08, y) for x, y in C], 0.004) if i % 2 else None
                P.append(TP.Pose(C, 0.008 + 0.01 * r.random(), r.random(), r.random(), r.random(), fr, trous=[[(-0.1, -0.1), (-0.1, 0.1), (0.1, 0.1), (0.1, -0.1)]] if trous else ()))
            TP.empiler(P)
            return [(P[-1].appui or (lambda x, y: 0.0))(-0.8 + 0.05 * i, -0.8 + 0.05 * j) for i in range(60) for j in range(60)]
        return f
    comparer(u"cinq tapis empilés", pile(False))
    comparer(u"cinq tapis percés", pile(True))

    def poils():
        t = TP.Tapis({"largeur": 1.2, "longueur": 1.0, "poil": "brins", "poil_hauteur": 0.02, "poil_densite": 9000})
        carre = lambda x, y, c: [(x - c, y - c), (x + c, y - c), (x + c, y + c), (x - c, y + c)]
        return [(p["S"], p["F"], p["N"]) for p in TP.brins(t, [(carre(0.2, 0.1, 0.25), False, [carre(0.2, 0.1, 0.05)[::-1]]), (carre(0.2, 0.1, 0.28), True)])]
    comparer(u"brins au bord d'un tapis posé dessus", poils)
else:
    import ferronnerie_plan as F
    import Rhino.Geometry as rg
    import gdl_ferronnerie as FE
    for m in ("volutes_s", "volutes_c", "simple"):
        for pente in (0.0, 0.18):
            t = F.travee(F.reglages(m, hauteur=0.9), 1.27)
            comparer(u"plus grand vide, %s, pente %.2f" % (m, pente), lambda: F.plus_grand_vide(t, 0.0, 0.7, pente))

    class Cintrage(object):
        longueur = 1.27
        cible = rg.Surface.CreateExtrusion(rg.Curve.CreateInterpolatedCurve([rg.Point3d(*p) for p in ((0, 0, 0), (0.4, 0.15, 0.02), (0.8, 0.1, 0.05), (1.2, 0.3, 0.1))], 3),
                                           rg.Vector3d(0, 0, 1.0)).Transpose()
    Cintrage.cible.SetDomain(0, rg.Interval(0, 1.27))
    Cintrage.cible.SetDomain(1, rg.Interval(0, 1.0))
    droit = FE.executer("fer_volutes_s", {"r": F.reglages("volutes_s", hauteur=0.9), "cintre": True}, {"A": 1.27, "ZZYZX": 0.9})
    comparer(u"motif cintré", lambda: [(round(p.X, 9), round(p.Y, 9), round(p.Z, 9)) for m, _c, _k in FE.cintrer(droit, Cintrage) for p in m.Vertices.ToPoint3dArray()])
print(u"%d faute(s)" % len(fautes))
if fautes:
    sys.exit(1)
