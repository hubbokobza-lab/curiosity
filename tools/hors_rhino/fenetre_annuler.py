# -*- coding: utf-8 -*-
"""Fenêtre d'après une courbe : un geste, UN Ctrl+Z, UN Ctrl+Y, avec la vraie annulation de Rhino, sans ouvrir Rhino.

    python3 -B tools/hors_rhino.py tools/hors_rhino/fenetre_annuler.py <dossier du code> <sortie.json>

Lancé par tools/test_fenetre_annuler.py. Après chaque geste la veille est appelée comme au repos, puis l'état entier du document (fenêtres, courbes,
mur) est comparé avant, après, annulé, refait. Le percement est imité (les booléens manquent hors de Rhino) : le mur est remplacé et note où
sont ses fenêtres, ce qui suffit à l'annulation. Les événements d'objets (ajouté, remplacé, supprimé) ne partent pas non plus dans un document
sans fenêtre : l'essai donne lui-même à la veille les objets changés ; ceux d'annulation, eux, sont les vrais. Le clavier, le Gumball et l'ordre réel des événements restent à voir dans Rhino."""
from __future__ import division, print_function
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto
import Rhino
CODE, SORTIE = sys.argv[1:3]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem, doc.ModelAbsoluteTolerance = Rhino.UnitSystem.Meters, 0.0001
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_mur
import gdl_mur_hote as H
import gdl_fenetre_courbe as G
import gdl_menuiserie as A
import gdl_lien
import fenetre_mur as M
import fenetre_plan as W

n = lambda v: round(float(str(v)), 4)
fautes, faits = [], []


def face_plane(brep, crv):               # BrepFace.ClosestPoint manque hors de Rhino
    L = []
    for i, f in G._faces(brep):
        ok, plan = f.TryGetPlane(1e-6)
        L.append((max(abs(n(plan.DistanceTo(p))) for p in G._echantillons(crv, 16)), i, f))
    e, i, f = min(L, key=lambda q: q[:2])
    return e, f


def percer(d, outil, dire=None):
    L = sorted([n(o.InstanceXform[i, 3]) for i in range(3)] + [o.InstanceDefinition.Name[-8:]] for o in outil.fenetres(d))
    m = d.Objects.FindId(MUR)
    t = json.dumps(L)
    if m.Attributes.GetUserString(H.CLE) != t:
        d.Objects.Replace(MUR, m.Geometry.Duplicate())
        a = d.Objects.FindId(MUR).Attributes.Duplicate()
        a.SetUserString(H.CLE, t)
        d.Objects.ModifyAttributes(MUR, a, True)
    return {}


gdl_mur.mur_solide = lambda b, p: (p, rg.Vector3d(0, -1, 0), 0.3)
G.face_sous, H.mettre_a_jour = face_plane, percer
MUR_BREP = rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(20, 0.3, 3))).ToBrep()


class Mur(object):               # IsPointInside manque aussi hors de Rhino
    def IsPointInside(self, p, tol, strict):
        return 0 <= n(p.X) <= 20 and 0 <= n(p.Y) <= 0.3 and 0 <= n(p.Z) <= 3

    def GetBoundingBox(self, exact):
        return MUR_BREP.GetBoundingBox(exact)


G._mur_de = lambda d, o: Mur()
vrai_dans = G._dans_le_mur
G._dans_le_mur = lambda brep, *a, **k: vrai_dans(Mur(), *a, **k)
MUR = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(20, 0.3, 3))).ToBrep())
A.veiller()
V = lambda: sc.sticky[A.VEILLE]


def etat():
    st = rdo.ObjectEnumeratorSettings()
    out = []
    for o in doc.Objects.GetObjectList(st):
        a = o.Attributes
        if o.ObjectType == rdo.ObjectType.InstanceReference:
            out.append(["fenetre", str(o.Id), [n(o.InstanceXform[i, j]) for i in range(3) for j in range(4)], o.InstanceDefinition.Name, a.GetUserString(gdl_lien.CLE_COURBE), a.GetUserString(G.POSE)])
        elif o.ObjectType == rdo.ObjectType.Curve:
            out.append(["courbe", str(o.Id), gdl_lien.empreinte(o.Geometry)])
        else:
            out.append(["mur", str(o.Id), a.GetUserString(H.CLE)])
    return sorted(out, key=lambda q: [str(x) for x in q])


def geste(f, enregistre=True):
    """Comme une commande de Rhino : un pas d'annulation, puis le repos (deux fois : rien ne doit rester à faire)."""
    r = doc.BeginUndoRecord("geste") if enregistre else 0
    avant = etat()
    out = f()
    if r:
        apres = etat()
        for e in apres:                  # ce que Rhino dirait par ses événements
            if e not in avant:
                V().noter(doc.Objects.FindId(gdl_lien._guid(e[1])), doc)
        if set(e[1] for e in avant if e[0] != "courbe") - set(e[1] for e in apres):
            V().signaler(doc, int(r))
        doc.EndUndoRecord(r)
    V().faire()
    V().faire()
    return out


def touche(f):
    ok = f()
    if doc.CurrentUndoRecordSerialNumber:
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)
    V().faire()
    V().faire()
    return ok


def essai(nom, f, verifier=None, enregistre=True):
    avant = etat()
    geste(f, enregistre)
    apres = etat()
    if avant == apres:
        fautes.append(u"%s : rien n'a changé" % nom)
    if verifier is not None and not verifier():
        fautes.append(u"%s : résultat faux" % nom)
    if G.a_suivre(doc):
        fautes.append(u"%s : fenêtre et courbe en désaccord" % nom)
    for tour in (1, 2):
        touche(doc.Undo)
        if etat() != avant:
            fautes.append(u"%s : un Ctrl+Z ne suffit pas (tour %d)" % (nom, tour))
        touche(doc.Redo)
        if etat() != apres:
            fautes.append(u"%s : un Ctrl+Y ne suffit pas (tour %d)" % (nom, tour))
    faits.append(nom)


plan = lambda x: rg.Plane(rg.Point3d(x, 0, 1.5), rg.Vector3d(0, -1, 0))
rond = lambda x, r: rg.Circle(plan(x), r).ToNurbsCurve()
va = lambda x, z=0: rg.Transform.Translation(x, 0, z)
fen = lambda: A._MOI.fenetres(doc)
centre = lambda o: n(o.Geometry.GetBoundingBox(True).Center.X)
courbe = lambda o: doc.Objects.FindId(gdl_lien._guid(o.Attributes.GetUserString(gdl_lien.CLE_COURBE)))
C1 = geste(lambda: doc.Objects.AddCurve(rond(2, .5)))
essai(u"poser", lambda: G.poser_sur_courbe(doc, C1, {}, [MUR]), lambda: len(fen()) == 1, False)
F1 = fen()[0].Id
f1 = lambda: doc.Objects.FindId(F1)
c1 = lambda: doc.Objects.FindId(C1)
essai(u"déplacer la fenêtre", lambda: doc.Objects.Transform(F1, va(1.5), True), lambda: n(f1().InstanceXform.M03) == 3.5 and centre(c1()) == 3.5)
essai(u"déformer la courbe", lambda: doc.Objects.Replace(C1, rg.Ellipse(plan(3.5), .4, .6).ToNurbsCurve()), lambda: abs(G.reglages(f1())["l"] - G.reglages(f1())["h"]) > .1)
essai(u"déplacer la courbe", lambda: doc.Objects.Transform(C1, va(1), True), lambda: n(f1().InstanceXform.M03) == 4.5)


def deux():
    doc.Objects.Transform(F1, va(.7), True)
    doc.Objects.Transform(C1, va(.7), True)


essai(u"déplacer fenêtre et courbe", deux, lambda: n(f1().InstanceXform.M03) == 5.2 and centre(c1()) == 5.2)
essai(u"copier la fenêtre", lambda: doc.Objects.Transform(F1, va(3), False), lambda: len(fen()) == 2 and sorted(centre(courbe(o)) for o in fen()) == [5.2, 8.2])


def copier_deux():
    doc.Objects.Transform(F1, va(6), False)
    doc.Objects.Transform(C1, va(6), False)


essai(u"copier fenêtre et courbe", copier_deux, lambda: len(fen()) == 3 and len(list(doc.Objects.GetObjectList(rdo.ObjectType.Curve))) == 3)
essai(u"changer les options", lambda: G.appliquer(doc, F1, G.reglages(f1()), dict(G.reglages(f1()), cadre=.09, retrait=.15, retourne=True)),
      lambda: G.reglages(f1())["cadre"] == .09 and n(f1().InstanceXform.M13) == .15 and centre(c1()) == 5.2, False)
TOUT = dict(imposte=.3, allege_vitree=.3, angle_int=30.0, angle_ext=10.0, encadrement="deux", mat_paroi_int="chene", mat_paroi_ext="pierre", mat_cadre="noyer", mat_dehors="libre")
essai(u"tout autour de la fenêtre", lambda: G.appliquer(doc, F1, G.reglages_poses(doc, f1()), dict(G.reglages_poses(doc, f1()), **TOUT)),
      lambda: all(G.reglages(f1())[c] == v for c, v in TOUT.items()) and centre(c1()) == 5.2, False)
essai(u"courbe déformée, tout autour gardé", lambda: doc.Objects.Replace(C1, rg.Circle(plan(5.2), .55).ToNurbsCurve()), lambda: G.reglages(f1())["imposte"] == .3 and abs(G.reglages(f1())["l"] - 1.1) < 1e-4)
essai(u"une autre matière de paroi", lambda: G.appliquer(doc, F1, G.reglages_poses(doc, f1()), dict(G.reglages_poses(doc, f1()), mat_paroi_int="enduit")), None, False)
for trop, mot in ((dict(imposte=2.0), u"en haut"), (dict(allege_vitree=2.0), u"pied du mur"), (dict(angle_int=70.0, appui_plat=False, imposte=.72), u"en haut")):
    avant = etat()
    try:
        G.appliquer(doc, F1, G.reglages_poses(doc, f1()), dict(G.reglages_poses(doc, f1()), **trop))
        fautes.append(u"hors du mur, accepté : %s" % sorted(trop))
    except G.Refus as ex:
        if mot not in u"%s" % ex:
            fautes.append(u"hors du mur : raison peu claire, %s" % ex)
    if etat() != avant:
        fautes.append(u"hors du mur, refusé, mais le dessin a changé : %s" % sorted(trop))
essai(u"revenir à la fenêtre seule", lambda: G.appliquer(doc, F1, G.reglages_poses(doc, f1()), dict(G.reglages_poses(doc, f1()), imposte=0, allege_vitree=0, angle_int=0, angle_ext=0, encadrement="aucun")),
      lambda: not G.calcul(G.reglages(f1()))["faces"] or G.reglages(f1())["imposte"] == 0, False)
essai(u"supprimer la fenêtre", lambda: doc.Objects.Delete(F1, True), lambda: len(fen()) == 2)
touche(doc.Undo)


def impossible():
    doc.Objects.Replace(C1, rg.Circle(plan(5.2), .03).ToNurbsCurve())


avant = etat()
geste(impossible)
if [e for e in etat() if e[0] != "courbe"] != [e for e in avant if e[0] != "courbe"]:
    fautes.append(u"courbe trop petite : la fenêtre a changé")
touche(doc.Undo)
if etat() != avant:
    fautes.append(u"courbe trop petite : un Ctrl+Z ne suffit pas")
# plusieurs gestes, tous annulés puis tous refaits, avec autre chose au milieu
debut = etat()
geste(lambda: doc.Objects.Transform(F1, va(.5), True))
geste(lambda: doc.Objects.AddCurve(rond(18, .2)))
geste(lambda: doc.Objects.Transform(F1, va(.5, .2), True))
fin = etat()
for _i in range(3):
    touche(doc.Undo)
if etat() != debut:
    fautes.append(u"trois gestes : trois Ctrl+Z ne ramènent pas au départ")
for _i in range(3):
    touche(doc.Redo)
if etat() != fin:
    fautes.append(u"trois gestes : trois Ctrl+Y ne les refont pas")
# fenêtre posée avant que sa pose soit notée, et déplacée sans suivi (fichier rouvert) : elle ne revient pas en arrière
a = f1().Attributes.Duplicate()
a.DeleteUserString(G.POSE)
doc.Objects.ModifyAttributes(F1, a, True)
V().a_faire = None
V().arreter()
x = n(f1().InstanceXform.M03)
doc.Objects.Transform(F1, va(-2), True)
r = gdl_lien.mettre_a_jour(doc, None, False)
if n(f1().InstanceXform.M03) != round(x - 2, 4) or centre(c1()) != round(x - 2, 4) or r["regeneres"]:
    fautes.append(u"fenêtre d'un fichier rouvert : revenue à son ancienne place, ou courbe restée en arrière (%s, %s)" % (n(f1().InstanceXform.M03), centre(c1())))
# dessin fait avec une version d'avant la battue : la fenêtre refaite aux mêmes réglages, puis une neuve aux mêmes réglages, ont la battue
VERSION, FEUILLURE = M.VERSION, W._feuillure


def battues(o):
    """(battues dans le bloc du dessin, battues que le calcul demande), reconnues à leur boîte."""
    k = lambda g: [n(getattr(p, c)) for b in [g.GetBoundingBox(True)] for p in (b.Min, b.Max) for c in "XYZ"]
    la = [k(q.Geometry) for q in o.InstanceDefinition.GetObjects()]
    veut = [k(b) for b, _c, role in G.pieces(G.reglages(o)) if role == "battue"]
    return len([q for q in veut if q in la]), len(veut)


for forme, x in ((lambda x: rond(x, .5), 11), (lambda x: rg.Rectangle3d(plan(x), rg.Interval(-.7, .7), rg.Interval(-.6, .6)).ToNurbsCurve(), 14)):
    M.VERSION, W._feuillure = u"1", lambda *a, **k: None
    G._CALCULS.clear()
    ancienne = G.poser_sur_courbe(doc, doc.Objects.AddCurve(forme(x)), {}, [MUR])
    ancienne = [o.Id for o in fen() if n(o.InstanceXform.M03) == x][0]
    M.VERSION, W._feuillure = VERSION, FEUILLURE
    G._CALCULS.clear()
    o = doc.Objects.FindId(ancienne)
    vieux = o.InstanceDefinition.Name
    if battues(o)[0] or not battues(o)[1]:
        fautes.append(u"ancien bloc : l'essai ne part pas d'une fenêtre sans battue %s" % (battues(o),))
    # une neuve pendant que l'ancien bloc est encore là, l'ancienne refaite, puis une autre neuve
    G.poser_sur_courbe(doc, doc.Objects.AddCurve(forme(x + 1.5)), {}, [MUR])
    G.remplacer(doc, o, G.reglages(o))
    G.poser_sur_courbe(doc, doc.Objects.AddCurve(forme(x + 5 if x < 12 else x + 4.5)), {}, [MUR])
    L = [o for o in fen() if n(o.InstanceXform.M03) in (x, x + 1.5, x + 5 if x < 12 else x + 4.5)]
    if len(L) != 3 or any(a != b or not b for a, b in map(battues, L)):
        fautes.append(u"ancien bloc : la fenêtre refaite ou la neuve n'a pas sa battue %s" % [(n(o.InstanceXform.M03), battues(o)) for o in L])
    if doc.InstanceDefinitions.Find(vieux) is not None:
        fautes.append(u"ancien bloc : resté dans le dessin alors qu'il ne sert plus")
faits.append(u"ancien bloc, fenêtre refaite puis neuve")
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"" + json.dumps({"fautes": fautes, "faits": faits}, ensure_ascii=False))
