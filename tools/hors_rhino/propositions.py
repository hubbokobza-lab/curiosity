# -*- coding: utf-8 -*-
"""Lit des sélections avec le vrai gdl_selection, en tire les propositions, et les pose avec les vrais outils, hors de Rhino.

    python3 -B tools/hors_rhino.py tools/hors_rhino/propositions.py <dossier du code> <formes au hasard> <graine> <sortie.json>

Lancé par tools/test_propositions.py. Pour chaque sélection, type ou au hasard, chaque proposition est posée pour de bon par
curiosity.poser, avec ses réglages de départ. Ne se posent pas ici : la fenêtre (pas de booléens) et ce qui fait cliquer une face d'un
volume. Hors de Rhino, la longueur d'une courbe libre vaut zéro et BrepFace.ClosestPoint aussi : un refus dû à cette longueur est compté à
part, et l'épaisseur du mur et la face sous la courbe sont doublées (à voir dans Rhino)."""
from __future__ import division, print_function
import io
import json
import math
import os
import random
import sys
import time
import traceback

NOMBRE, GRAINE, SORTIE = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc.py")
with io.open(chemin, encoding="utf-8") as f:
    t = f.read()
B = {"__name__": "banc", "__file__": chemin}
exec(compile(t[:t.rindex("\nmain()")].encode("utf-8") if str is bytes else t[:t.rindex("\nmain()")], chemin, "exec"), B)
B["SOUDER"] = False
rg, sc, curiosity, System = B["rg"], B["sc"], B["curiosity"], B["System"]
import gdl_propositions as P
import gdl_selection as S
B["preparer"]()
import gdl_fenetre_courbe as G
import gdl_disposer as D


def face_plane(brep, crv):
    L = []
    for i, f in G._faces(brep):
        ok, plan = f.TryGetPlane(1e-6)
        L.append((max(abs(float(str(plan.DistanceTo(p)))) for p in G._echantillons(crv, 16)), i, f))
    e, _i, f = min(L, key=lambda q: q[:2])
    return e, f


def mur_mince(b, k):
    bb = b.GetBoundingBox(True)
    return min(bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y) < S.MINCE * k


def mur_droit(brep, pt):
    """gdl_mur.mur_solide pour le mur des essais, tourné vers -y."""
    bb = brep.GetBoundingBox(True)
    return pt, rg.Vector3d(0, -1, 0), bb.Max.Y - bb.Min.Y


G.face_sous, S._est_un_mur, G.gdl_mur.mur_solide = face_plane, mur_mince, mur_droit
doc = sc.doc
k = curiosity.core.unit_factor(doc)
NOMS = {u"TOUR": u"profil", u"MAIN": u"escalier", u"CADRE": u"cadre"}


def pts(l, ferme=False):
    q = [rg.Point3d(p[0] * k, p[1] * k, (p[2] if len(p) > 2 else 0.0) * k) for p in l]
    return rg.PolylineCurve(q + q[:1] if ferme else q)


def rect(a, b, z=0.0, tour=0.0, debout=False, x=0.0, y=0.0):
    c, s = math.cos(tour), math.sin(tour)
    if debout:
        return pts([(x, y, z), (x + a * c, y + a * s, z), (x + a * c, y + a * s, z + b), (x, y, z + b)], True)
    return pts([(x + u * c - v * s, y + u * s + v * c, z) for u, v in ((0, 0), (a, 0), (a, b), (0, b))], True)


def boite(x0, y0, z0, x1, y1, z1):
    return rg.Brep.CreateFromBox(rg.BoundingBox(rg.Point3d(x0 * k, y0 * k, z0 * k), rg.Point3d(x1 * k, y1 * k, z1 * k)))


def face(a, b, c, d):
    return rg.NurbsSurface.CreateFromCorners(*[rg.Point3d(p[0] * k, p[1] * k, p[2] * k) for p in (a, b, c, d)]).ToBrep()


def cercle(r, z=0.0):
    return rg.ArcCurve(rg.Circle(rg.Point3d(0, 0, z * k), r * k))


def libre(l, ferme=False):
    q = [rg.Point3d(p[0] * k, p[1] * k, (p[2] if len(p) > 2 else 0.0) * k) for p in l]
    return rg.Curve.CreateInterpolatedCurve(q + q[:1], 3, rg.CurveKnotStyle.ChordPeriodic) if ferme else rg.Curve.CreateInterpolatedCurve(q, 3)


L4 = [(0, 0), (2.6, 0), (2.6, 1.8)]
FORMES = [      # (nom, géométries, choix attendus)
    (u"ligne brisée au sol, 4,40 m", [pts(L4)], [u"GARDE-CORPS", u"BANQUETTE", u"CUISINE", u"MAIN", u"MOULURE", u"VEGETATION"]),
    (u"ligne droite au sol, 1,20 m", [pts([(0, 0), (1.2, 0)])], [u"GARDE-CORPS", u"BANQUETTE", u"CUISINE"]),
    (u"courbe libre au sol", [libre([(0, 0), (2, 1), (4, -0.5), (6, 0.6)])], [u"GARDE-CORPS", u"BANQUETTE", u"MAIN"]),
    (u"ligne en pente", [pts([(0, 0, 0), (4, 0, 2.4)])], [u"GARDE-CORPS", u"MOULURE"]),
    (u"ligne au plafond", [pts([(0, 0, 2.6), (5, 0, 2.6), (5, 4, 2.6)])], [u"MOULURE", u"EMPRISE:luminaires_ligne"]),
    (u"rectangle au sol, 0,80 x 1,60 m", [rect(0.8, 1.6)], [u"PIEDS", u"CUISINE:Îlot"]),
    (u"rectangle au sol, 2 x 4 m", [rect(2.0, 4.0)], [u"MAIN:GDL_Escalier|tremie", u"CUISINE:Îlot"]),
    (u"pièce, 5 x 7 m", [rect(5.0, 7.0)], [u"EMPRISE:tables", u"GARDE-CORPS", u"EMPRISE:vegetation"]),
    (u"contour où aucune table ne tient", [pts([(5.4, 0), (4.7, 3.9), (0.5, 3.1), (0, 1.5)], True)], [u"GARDE-CORPS", u"EMPRISE:vegetation"]),
    (u"cercle au sol, rayon 0,60 m", [cercle(0.6)], [u"PIEDS"]),
    (u"contour au plafond, 5 x 4 m", [rect(5.0, 4.0, 2.7)], [u"EMPRISE:luminaires", u"MOULURE"]),
    (u"rectangle dressé, 0,60 x 0,80 m", [rect(0.6, 0.8, 1.2, debout=True)], [u"CADRE"]),
    (u"contour dressé, 4 x 2,50 m", [rect(4.0, 2.5, 0.0, debout=True)], [u"EMPRISE:cadres", u"EMPRISE:appliques", u"MOULURE"]),
    (u"surface verticale plane", [face((0, 0, 0), (5, 0, 0), (5, 0, 3), (0, 0, 3))], [u"MUR-RIDEAU:Mur-rideau", u"RIDEAU", u"MUR-RIDEAU:Boiseries", u"EMPRISE:appliques", u"EMPRISE:cadres"]),
    (u"surface horizontale", [face((0, 0, 0), (6, 0, 0), (6, 5, 0), (0, 5, 0))], [u"EMPRISE:tables", u"EMPRISE:vegetation"]),
    (u"volume, mur de 20 cm", [boite(0, 0, 0, 5, 0.2, 2.7)], [u"FENETRE", u"PORTE", u"MUR-RIDEAU:Boiseries"]),
    (u"dalle", [boite(0, 0, -0.2, 6, 5, 0)], [u"EMPRISE:tables"]),
    (u"trois points", [rg.Point(rg.Point3d(i * 3 * k, 0, 0)) for i in range(3)], [u"VEGETATION"]),
    (u"salle et ligne de scène", [rect(12.0, 15.0), pts([(3, 1), (9, 1)])], [u"PARTERRE"]),
    (u"rectangle sur un mur sélectionné", [boite(0, 10, 0, 5, 10.2, 2.7), rect(1.2, 1.4, 0.9, debout=True, x=1.5, y=10.0)], [u"FENETRE"]),
]


def ajouter(geos):
    out = []
    for g in geos:
        i = (doc.Objects.AddCurve(g) if isinstance(g, rg.Curve) else doc.Objects.AddBrep(g) if isinstance(g, rg.Brep) else doc.Objects.AddPoint(g.Location))
        out.append(doc.Objects.FindId(i))
    return out


def outil(choix):
    p, _s, v = choix.partition(u":")
    if p in (u"PARTERRE", u"RIDEAU"):          # une seule variante, sans nom
        return p.lower()
    if p == u"MAIN":
        v = v.partition(u"|")[2]
        return u"escalier:" + v
    return NOMS.get(p, p.lower()) + u":" + v


def entree(s, choix):
    """Entrée pour curiosity.poser ; None quand l'outil fait cliquer une face ou perce un mur."""
    if choix.startswith((u"FENETRE", u"PORTE")) or s["genre"] == P.VOLUME and not choix.startswith(u"VEGETATION"):
        return None
    ids = [str(o.Id) for o in s["objets"]]
    return ids if len(ids) > 1 else ids[0]


def hasard(g):
    """Une forme quelconque : souvent à la limite de ce que les outils prennent."""
    n, z, e = g.choice([2, 2, 3, 4, 5, 6]), g.choice([0, 0, 0, 0.8, 2.6, 3.2]), 10 ** g.uniform(-1.0, 1.2)
    q = [(g.uniform(-e, e), g.uniform(-e, e), z) for _i in range(n)]
    genre = g.choice("lllllrrrrrdcsspofFmm")
    if genre == "l":
        return pts(q)
    if genre == "r":
        return rect(e * g.uniform(0.3, 1.0), e * g.uniform(0.3, 1.0), z, g.uniform(0, 3), g.random() < 0.4)
    if genre == "d":
        return pts([(0, 0, z), (e, 0.2 * e, z + g.choice([0, 0, 0.0005, 0.01, e, 20 * e]))])
    if genre == "c":
        return cercle(e, z)
    if genre == "s":
        return libre(q + [(e, 1.2 * e, z)])
    if genre == "p":
        return pts([(a, b, z + g.uniform(0, 0.5)) for a, b, _z in q] + [(e, e, z)])
    if genre == "o":
        return pts([(e * r * math.cos(i * 0.7), e * r * math.sin(i * 0.7), z) for i, r in enumerate(g.uniform(0.4, 1) for _j in range(9))], True)
    if genre == "f":
        return face((0, 0, z), (e, 0, z), (e, 0.3 * e, z + g.choice([0, 0.5 * e])), (0, 0.3 * e, z))
    if genre == "F":
        return face((0, 0, z), (e, 0.1, z), (e, 0.1, z + 2.5), (0, 0, z + 2.5))
    return pts(q + [(e, e, z)], True)


def faux_refus(texte, geo):
    """Refus dû à GetLength, nul hors de Rhino sur une courbe libre."""
    return isinstance(geo, rg.NurbsCurve) and (u"0,00 m" in texte or u"longueur nulle" in texte or u"trop courte." in texte)


def cintre_vide(texte):
    """Garde-corps cintré sur une ligne brisée : même cause, la courbe convertie y a une longueur nulle."""
    return u"'NoneType' object has no attribute 'Translate'" in texte


def poser(s, choix, geo):
    e = entree(s, choix)
    if e is None:
        return u"non posé ici"
    t1 = time.time()
    try:
        plus = {}
        if choix == u"TOUR:courbe":                # l'axe se clique : ici, à 3 cm de la courbe
            import gdl_tour
            plus["axe"] = gdl_tour.axe_pres(s["objets"][0].Geometry, doc, 0.03)
        ids = curiosity.poser(outil(choix), e, **plus)
        for i in ids:
            doc.Objects.Delete(i, True)
        if choix.startswith(u"EMPRISE") and not D._dernier["n"]:
            return u"REFUS rien n'y tient"
        return u"%d objet(s), %.1f s" % (len(ids), time.time() - t1)
    except Exception as ex:
        m = u"%s" % ex
        return u"non jugé hors de Rhino" if faux_refus(m, geo) or cintre_vide(m) else u"REFUS " + m[:400]


def ecrire():
    with io.open(SORTIE, "w", encoding="utf-8") as h:        # au fur et à mesure : un arrêt net laisse voir où
        h.write(json.dumps(r, ensure_ascii=False))


def essayer(nom, geos, attendus):
    objets = ajouter(geos)
    f = {"nom": nom, "attendus": attendus, "poses": {}, "ecartes": {}}
    t0 = time.time()
    try:
        s = S.lire(doc, objets)
        f["lecture"] = round(time.time() - t0, 3)

        def essai(c):
            m = S.essai(doc, s, c)
            if m and faux_refus(m, geos[0]):
                return None
            if m:
                f["ecartes"][c] = m
            return m
        p = P.propositions(s, None, essai)
        f["temps"] = round(time.time() - t0, 3)
        f.update(titre=p["titre"], detail=p["detail"], presque=p["presque"], vide=p["vide"], cartes=[c["choix"] for c in p["cartes"]])
        for c in f["cartes"]:
            f["poses"][c] = poser(s, c, geos[0])
    except Exception:
        f["erreur"] = traceback.format_exc()[-1500:]
    for o in objets:
        doc.Objects.Delete(o, True)
    return f


def grosse():
    """Durée de la lecture : 5 000 courbes sélectionnées ; puis une courbe sur un mur, dans un dessin de 2 000 volumes."""
    lignes = ajouter([pts([(i, 0), (i, 5)]) for i in range(5000)])
    t0 = time.time()
    P.propositions(S.lire(doc, lignes))
    a = time.time() - t0
    ajouter([boite(3 * i, 50, 0, 3 * i + 2, 50.2, 2.7) for i in range(2000)])
    c = ajouter([rect(0.8, 1.2, 0.9, debout=True, x=30.5, y=50.0)])
    t0 = time.time()
    s = S.lire(doc, c)
    return {"5 000 courbes": round(a, 2), "2 000 volumes": round(time.time() - t0, 2), "sur_mur": s["sur_mur"]}


def taille_groupe(t):
    s = D.spec("tables")
    g = D.R.boite(D._ensemble(doc, t, curiosity.core.defaults_of(s["tabs"], s["general"])), k).Diagonal
    return [round(float(str(x)), 3) for x in (g.X, g.Y, g.Z)]


r = {"formes": [], "hasard": [], "grosse": None, "groupes": dict((t, [taille_groupe(t), list(v)]) for t, v in D.TAILLE_GROUPE.items())}
if GRAINE == 0:                      # une seule des passes lancées ensemble fait les formes types
    for nom, geos, attendus in FORMES:
        r["formes"].append(essayer(nom, geos, attendus))
        ecrire()
g = random.Random(2026 + GRAINE)
for i in range(NOMBRE):
    r["hasard"].append(essayer(u"graine %d, forme %d" % (GRAINE, i), [hasard(g)], []))
    ecrire()
if GRAINE == 0:
    r["grosse"] = grosse()
r["fini"] = True
ecrire()
