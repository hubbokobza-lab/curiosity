# -*- coding: utf-8 -*-
"""Outil Fenêtre piloté par curiosity.py : tous les réglages donnés en un seul appel sont-ils retenus ?

    python3 -B tools/hors_rhino.py tools/hors_rhino/fenetre_script.py <dossier du code> <sortie.json>

Lancé par tools/test_fenetre_script.py. Vraies poses (RhinoCommon), dans un document en centimètres. Imités, car absents hors de Rhino : le percement,
la recherche de l'épaisseur du mur et le point le plus proche d'une face."""
from __future__ import division, print_function
import io
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto
import Rhino
CODE, SORTIE = sys.argv[1:3]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem, doc.ModelAbsoluteTolerance = Rhino.UnitSystem.Centimeters, 0.001
import Rhino.Geometry as rg
import curiosity
import gdl_core as core
import gdl_mur
import gdl_mur_hote as H
import gdl_fenetre_courbe as G

K, EP = 100.0, 0.35
n = lambda v: float(str(v))
fautes, faits = [], []


def controle(ok, quoi):
    if not ok:
        fautes.append(quoi)


class Face(object):
    """Façade plane du mur, en y = bas de sa boîte."""
    def __init__(self, f):
        self.f = f

    def __getattr__(self, nom):
        return getattr(self.f, nom)

    def ClosestPoint(self, p):
        return True, p.X, p.Z

    def PointAt(self, u, v):
        return rg.Point3d(u, self.f.GetBoundingBox(True).Min.Y, v)


class Mur(object):
    def __init__(self, g):
        self.g = g

    def GetBoundingBox(self, exact):
        return self.g.GetBoundingBox(exact)

    def IsPointInside(self, p, tol, strict):
        b = self.g.GetBoundingBox(True)
        return all(n(a) <= n(c) <= n(d) for a, c, d in ((b.Min.X, p.X, b.Max.X), (b.Min.Y, p.Y, b.Max.Y), (b.Min.Z, p.Z, b.Max.Z)))


def face_sous(brep, crv):
    for _i, f in G._faces(brep):
        b = f.GetBoundingBox(True)
        if n(b.Max.Y) - n(b.Min.Y) < 1e-3 and abs(n(b.Min.Y) - n(brep.GetBoundingBox(True).Min.Y)) < 1e-3:
            return 0.0, Face(f)


gdl_mur.mur_solide = lambda b, p: (rg.Point3d(p.X, b.GetBoundingBox(True).Min.Y, p.Z), rg.Vector3d(0, -1, 0), EP * K)
G.face_sous, H.mettre_a_jour = face_sous, lambda *a, **k: {}
vrai_dans = G._dans_le_mur
G._dans_le_mur = lambda brep, *a, **k: vrai_dans(Mur(brep), *a, **k)
MUR = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(20 * K, EP * K, 4 * K))).ToBrep())
GUILLOTINE = {"0.0": "guillotine"}


def retenu(nom, i, v):
    reg = G.reglages(doc.Objects.FindId(i))
    for c, x in v.items():
        if c != "allege":
            controle(reg[c] == x, u"%s : %s demandé %s, retenu %s" % (nom, c, x, reg[c]))
    faits.append(nom)
    return G.calcul(reg)["fenetre"]


def guillotine(nom, w, barres):
    q = w["compartiments"][0]
    controle(q["retenu"] == "guillotine" and q["guillotine"]["monte"] > 0.1, nom + u" : pas de guillotine ouverte (%s)" % q["retenu"])
    b = sum(1 for p in w["pieces"] if p["role"] == "petit_bois")
    controle(b == barres, nom + u" : %d petits bois au lieu de %d" % (b, barres))


# 1. en un seul appel
V = {"forme": "cintre", "l": 1.1, "h": 2.2, "allege": 0.6, "decoupage": "aucun", "choix": GUILLOTINE, "ouverture": 60.0, "colonnes": 2}
i = curiosity.poser("fenetre", (MUR, rg.Point3d(3 * K, 0, K)), **V)[0]
guillotine(u"guillotine cintrée en un seul appel", retenu(u"guillotine cintrée en un seul appel", i, V), 4)
V = {"forme": "rectangle", "l": 1.0, "h": 1.8, "decoupage": "aucun", "choix": GUILLOTINE, "ouverture": 70.0, "colonnes": 3, "rangs": 2, "deux_chassis": True}
j = curiosity.poser("fenetre", (MUR, rg.Point3d(6 * K, 0, K)), **V)[0]
guillotine(u"guillotine droite en un seul appel", retenu(u"guillotine droite en un seul appel", j, V), 20)
c = doc.Objects.AddCurve(rg.PolylineCurve([rg.Point3d(x * K, 0, z * K) for x, z in ((9, 0.8), (10, 0.8), (10, 2.5), (9, 2.5), (9, 0.8))]))
V = {"decoupage": "aucun", "choix": GUILLOTINE, "ouverture": 50.0}
k = curiosity.poser("fenetre", c, **V)[0]
guillotine(u"guillotine d'après une courbe", retenu(u"guillotine d'après une courbe", k, V), 0)
V = {"forme": "rond", "l": 0.8, "h": 0.8, "decoupage": "fixe", "colonnes": 2, "rangs": 2}
retenu(u"rond de 80 cm", curiosity.poser("fenetre", (MUR, rg.Point3d(12 * K, 0, K)), **V)[0], V)
V = {"forme": "anse", "l": 1.4, "h": 2.0, "decoupage": "grille", "vantaux": 2, "rangs": 3, "choix": {"0.0": "fixe"}}
retenu(u"anse, un vantail fixe", curiosity.poser("fenetre", (MUR, rg.Point3d(15 * K, 0, K)), **V)[0], V)
# 2. modifier, en un seul appel aussi ; un découpage seul oublie encore les choix, une forme seule reprend sa taille
V = {"decoupage": "aucun", "choix": GUILLOTINE, "ouverture": 40.0, "l": 1.2}
i = curiosity.modifier(i, forme="rectangle", h=1.9, **V)[0]
guillotine(u"modifiée en un seul appel", retenu(u"modifiée en un seul appel", i, dict(V, forme="rectangle", h=1.9)), 4)
i = curiosity.modifier(i, decoupage="fixe")[0]
controle(G.reglages(doc.Objects.FindId(i))["choix"] == {}, u"découpage changé seul : les anciens choix sont restés")
i = curiosity.modifier(i, forme="cintre")[0]
r = G.reglages(doc.Objects.FindId(i))
controle((r["l"], r["h"]) == G.M.TAILLES["cintre"], u"forme changée seule : taille %s x %s" % (r["l"], r["h"]))


# 3. tout appel dont les réglages étaient retenus donne le même résultat qu'avant
def avant(spec, values, demandes):
    """L'ordre de la 0.5.8 : celui des champs."""
    f = spec["constrain"]
    v = dict(core._call_constrain(f, dict(values), ""))
    v.update(demandes)
    for p in curiosity._champs(spec):
        if p.name in demandes:
            v = dict(core._call_constrain(f, v, p.name))
    return v


S, D = G.spec(), dict(G.M.DEFAUTS, allege=G.ALLEGE)
VALEURS = {"forme": ["rectangle", "cintre", "anse", "rond", "goutte", "feuille"], "l": [0.8, 1.0, 1.2], "h": [1.0, 1.35, 1.6, 2.1], "decoupage": ["auto", "aucun", "grille", "fixe"], "vantaux": [1, 2],
           "traverses": ["", "1.0"], "choix": [GUILLOTINE, {"0.0": "fixe"}], "colonnes": [1, 2], "rangs": [1, 3], "placement": ["egaux", "suite"], "retourne": [True, False], "ouverture": [0.0, 50.0],
           "imposte": [0.0, 0.4], "cadre": [0.06, 0.08], "encadrement": ["aucun", "deux"]}
tirage = random.Random(7)
pareils = corriges = 0
for _ in range(1500):
    d = dict((c, tirage.choice(VALEURS[c])) for c in tirage.sample(sorted(VALEURS), tirage.randint(1, 6)))
    a, rep = avant(S, D, d), curiosity._Reponses(d)
    b = rep.options(S, D, doc)
    if all(curiosity._egal(a[c], x) for c, x in d.items() if c in a):
        pareils += 1
        controle(a == b, u"résultat changé pour %s : %s" % (d, sorted(c for c in a if a[c] != b.get(c))))
    else:
        corriges += 1
        perdus = lambda v: set(c for c, x in d.items() if c in v and not curiosity._egal(v[c], x))
        controle(perdus(b) <= perdus(a), u"réglage perdu en plus pour %s : %s" % (d, sorted(perdus(b) - perdus(a))))
controle(pareils > 200 and corriges > 200, u"trop peu d'appels comparés : %d, %d" % (pareils, corriges))

# 4. aucun autre outil n'a demandé ce changement d'ordre
autres = []
for nom in sorted(curiosity.OUTILS):
    o = curiosity.OUTILS[nom]
    if nom == "fenetre":
        continue
    try:
        L = o["variantes"]() if o.get("variantes") else [("", "")]
        s = o["spec"](L[0][0]) if o.get("spec") else curiosity._mod(o["module"]).spec(L[0][0])
    except Exception:
        continue
    autres.append(nom)
    controle("reinitialisent" not in s, nom + u" : ordre des réglages changé")
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"" + json.dumps({"fautes": fautes, "faits": faits, "pareils": pareils, "corriges": corriges, "autres": autres}, ensure_ascii=False))
