# -*- coding: utf-8 -*-
"""Cuisine contre un mur qui suit sa courbe, avec le vrai RhinoCommon et la vraie annulation, sans ouvrir Rhino (tools/hors_rhino.py ; lancé
par test_cuisine_suivi.py) :

    python3 -B tools/hors_rhino.py tools/hors_rhino/cuisine_suivi.py <dossier du code> - -

Les événements d'objets ne partent pas dans un document sans fenêtre : l'essai appelle lui-même la mise à jour, enregistrement coupé, comme le
plugin. Le Gumball, le clavier et l'ordre réel des événements restent à voir dans Rhino."""
from __future__ import division, print_function
import os
import sys
ICI = os.path.join(sys.argv[1], "tools", "hors_rhino", "banc.py")
exec(compile(open(ICI).read().split("def longueur(")[0].replace("# -*- coding: utf-8 -*-", ""), ICI, "exec"))

import json
import Rhino
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import scriptcontext as sc
import System
import gdl_core as core
import gdl_cuisine as K
import gdl_lien

doc = sc.doc
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
k = core.unit_factor(doc)
fautes, essais, messages = [], [0], []
K.rs.MessageBox = lambda *a: messages.append(a[0])
K.rs.SelectObject = lambda i: None


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)
        print("ECHEC : " + texte.encode("utf-8"))


n = lambda v, d=3: round(float(str(v)), d)
pt = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
ligne = lambda *P: rg.PolylineCurve([pt(*p) for p in P])
T = lambda x, y=0.0: rg.Transform.Translation(x * k, y * k, 0)
vals = lambda o: json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
cle = lambda o: o.Attributes.GetUserString(K.T_CLE)
cuisine = lambda o: o.Attributes.GetUserString(K.T_CUISINE)
toutes = lambda: [o for o in doc.Objects.GetObjectList(rdo.ObjectEnumeratorSettings()) if o.Attributes.GetUserString(core.USER_ID) == K.PIECE_ID]
plans = lambda: [o for o in toutes() if cle(o) == "plan"]


def etat(identifiants=False):
    """Ce qui se voit : chaque pièce, sa place et sa taille ; les courbes."""
    out = []
    for o in doc.Objects.GetObjectList(rdo.ObjectEnumeratorSettings()):
        b = o.Geometry.GetBoundingBox(True)
        q = [n(getattr(p, c) / k) for p in (b.Min, b.Max) for c in "XYZ"]
        vide = o.ObjectType == rdo.ObjectType.InstanceReference and (o.InstanceDefinition is None or o.InstanceDefinition.IsDeleted or not o.InstanceDefinition.GetObjects())
        out.append([cle(o) or "courbe", q, "VIDE" if vide else ""] + ([str(o.Id)] if identifiants else []))
    return sorted(out)


def geste(f, *courbes):
    r = doc.BeginUndoRecord("geste")
    f()
    doc.EndUndoRecord(r)
    return suite(*courbes)


def suite(*courbes):
    avant, doc.UndoRecordingEnabled = doc.UndoRecordingEnabled, False
    try:
        return gdl_lien.mettre_a_jour(doc, list(courbes), False)
    finally:
        doc.UndoRecordingEnabled = avant


def touche(f, *courbes):
    f()
    if doc.CurrentUndoRecordSerialNumber:
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)
    suite(*courbes)


def poser(crv, **v):
    c = doc.Objects.AddCurve(crv)
    r = doc.BeginUndoRecord("pose")
    oid = K.creer(K.spec(), c, v)
    doc.EndUndoRecord(r)
    return c, doc.Objects.FindId(oid)


def vider():
    for o in list(doc.Objects.GetObjectList(rdo.ObjectEnumeratorSettings())):
        doc.Objects.Delete(o, True)
    for d in list(doc.InstanceDefinitions):
        if d is not None and not d.IsDeleted:
            doc.InstanceDefinitions.Delete(d.Index, True, True)


# -- tirer un point : la cuisine suit, avec ses réglages, et chaque pièce garde son identifiant
C1, o = poser(ligne((0, 0), (4.8, 0)), teinte_facades="noyer", hotte_mur="voile")
g = doc.Groups.Add("essai", [p.Id for p in toutes()])
avant, ids, cid = etat(), dict((cle(p), str(p.Id)) for p in toutes()), cuisine(o)
verifie(gdl_lien.etat(doc, o, str(C1))[0] == "ok", u"la cuisine posée n'est pas liée à sa courbe")
r = geste(lambda: doc.Objects.Replace(C1, ligne((0, 0), (6.3, 0))), C1)
verifie(r["regeneres"] == 1 and not r["refus"], u"courbe allongée : %s" % r)
o = plans()[0]
b = o.Geometry.GetBoundingBox(True)
verifie(abs((b.Max.X - b.Min.X) / k - 6.3) < .08, u"plan de travail de %.2f m sur un mur de 6,30" % ((b.Max.X - b.Min.X) / k))
verifie(vals(o)["teinte_facades"] == "noyer" and vals(o)["hotte_mur"] == "voile" and cuisine(o) == cid, u"réglages ou identifiant de la cuisine perdus")
apres_ids = dict((cle(p), str(p.Id)) for p in toutes())
verifie(all(apres_ids.get(c) == i for c, i in ids.items()), u"des pièces ont changé d'identifiant")
verifie(all(g in list(p.Attributes.GetGroupList() or []) for p in toutes()), u"la cuisine groupée ne l'est plus")
apres = etat()
verifie(suite(C1)["ok"] == 1 and etat() == apres, u"à jour, et pourtant refaite")
for tour in (1, 2):
    touche(doc.Undo, C1)
    verifie(etat() == avant, u"tirer un point : un Ctrl+Z ne rend pas la cuisine et sa courbe (tour %d)" % tour)
    touche(doc.Redo, C1)
    verifie(etat() == apres, u"tirer un point : un Ctrl+Maj+Z ne refait pas tout (tour %d)" % tour)
touche(doc.Undo, C1)

# -- déplacer, tourner la courbe seule ; déplacer la courbe et la cuisine ensemble
for nom, xf in ((u"déplacer", T(3, 2)), (u"tourner", rg.Transform.Rotation(0.7, pt(1, 0))), (u"agrandir", rg.Transform.Scale(pt(0, 0), 1.5))):
    avant = etat()
    r = geste(lambda: doc.Objects.Transform(C1, xf, True), C1)
    verifie(r["regeneres"] == 1, u"%s : %s" % (nom, r))
    v, crv = vals(plans()[0]), doc.Objects.FindId(C1).Geometry
    x = plans()[0].InstanceXform
    verifie(crv.PointAtStart.DistanceTo(rg.Point3d(x[0, 3], x[1, 3], x[2, 3])) < .001 * k and abs(x[1, 0] - crv.TangentAtStart.Y) < 1e-4, nom + u" : la cuisine n'est pas sur sa courbe")
    apres = etat()
    touche(doc.Undo, C1)
    verifie(etat() == avant, nom + u" : un Ctrl+Z ne suffit pas")
    touche(doc.Redo, C1)
    verifie(etat() == apres, nom + u" : un Ctrl+Maj+Z ne suffit pas")
    touche(doc.Undo, C1)


def ensemble_():
    for p in toutes():
        doc.Objects.Transform(p.Id, T(0, 5), True)
    doc.Objects.Transform(C1, T(0, 5), True)


avant = etat()
geste(ensemble_, C1)
apres = etat()
verifie(len(apres) == len(avant) and all(n(q[1][1] - p[1][1]) == 5 for p, q in zip(avant, apres)), u"courbe et cuisine déplacées ensemble")
touche(doc.Undo, C1)
verifie(etat() == avant, u"courbe et cuisine ensemble : un Ctrl+Z laisse %d objets au lieu de %d" % (len(etat()), len(avant)))
touche(doc.Redo, C1)
verifie(etat() == apres, u"courbe et cuisine ensemble : un Ctrl+Maj+Z laisse %d objets au lieu de %d" % (len(etat()), len(apres)))
touche(doc.Undo, C1)

# -- courbe impossible : rien ne bouge, la raison est dite, et la cuisine repart dès que la courbe redevient bonne
formes = lambda: [e for e in etat(True) if e[0] != "courbe"]
avant = formes()
for nom, crv, mot in ((u"trop courte", ligne((0, 0), (2, 0)), u"240"), (u"arrondie", rg.ArcCurve(rg.Arc(pt(0, 0), pt(2, .5), pt(4, 0))), u"droits"), (u"penchée", ligne((0, 0), (4, 0, 1)), u"plat")):
    r = geste(lambda: doc.Objects.Replace(C1, crv), C1)
    verifie(len(r["refus"]) == 1 and mot in r["refus"][0] and formes() == avant, u"courbe %s : %s" % (nom, r))
geste(lambda: doc.Objects.Replace(C1, ligne((0, 0), (4.8, 0))), C1)
verifie([e[:3] for e in formes()] == [e[:3] for e in avant], u"courbe redevenue bonne : la cuisine d'avant n'est pas revenue")

# -- la cuisine déplacée seule reste où on la met, et revient sur sa courbe quand on la retouche (comme le garde-corps)
for p in toutes():
    doc.Objects.Transform(p.Id, T(0, 3), True)
verifie(suite(C1)["ok"] == 1 and plans()[0].Geometry.GetBoundingBox(True).Min.Y / k > 2, u"déplacée seule : elle n'est pas restée")
geste(lambda: doc.Objects.Replace(C1, ligne((0, 0), (5.4, 0))), C1)
verifie(len(plans()) == 1 and plans()[0].Geometry.GetBoundingBox(True).Max.Y / k < .1, u"déplacée seule puis courbe retouchée : elle n'est pas revenue")


# -- copies : avec sa courbe, chacune suit la sienne ; sans courbe, la copie devient une cuisine à part, qui ne bouge plus
def copier(xf, courbe):
    for p in toutes():
        if cuisine(p) == cid and abs(K._mouvement(p)[0, 3]) + abs(K._mouvement(p)[1, 3]) < .001 * k:
            doc.Objects.AddInstanceObject(p.InstanceDefinition.Index, rg.Transform.Multiply(xf, p.InstanceXform), p.Attributes.Duplicate())
    if courbe:
        c = doc.Objects.FindId(C1).Geometry.Duplicate()
        c.Transform(xf)
        return doc.Objects.AddCurve(c)


C2 = copier(rg.Transform.Multiply(T(0, 8), rg.Transform.Rotation(.4, pt(0, 0))), True)
copier(T(0, -8), False)
seule = lambda: [e for e in etat() if e[0] != "courbe" and e[1][4] < -5]
tournee = lambda: [e for e in etat() if e[0] != "courbe" and e[1][1] > 5]
s0, t0 = seule(), tournee()
r = geste(lambda: doc.Objects.Replace(C1, ligne((0, 0), (7.2, 0))), C1)
verifie(len(set(cuisine(p) for p in plans())) == 3 and len(plans()) == 3 and not r["refus"], u"copies : %d cuisines, %s" % (len(set(cuisine(p) for p in plans())), r))
verifie(seule() == s0 and tournee() == t0, u"la courbe de l'original a changé : une copie a bougé")
r = geste(lambda: doc.Objects.Transform(C2, T(0, 2), True), C2)
verifie(r["regeneres"] == 1 and seule() == s0 and all(n(b[1][1] - a[1][1], 2) == 2 for a, b in zip(t0, tournee())), u"la courbe copiée a bougé : sa cuisine ne la suit pas (%s)" % r)
o = [p for p in plans() if p.Geometry.GetBoundingBox(True).Max.Y / k < -5][0]
verifie(not o.Attributes.GetUserString(K.T_COURBE), u"copie sans courbe : encore liée")

# -- une copie qu'on règle ne touche pas à l'original
nb = len(toutes())
copier(T(20, 0), False)
o = [p for p in plans() if p.Geometry.GetBoundingBox(True).Min.X / k > 15][0]
fixe = [e for e in etat(True) if e[1][0] < 15]
K.core.options_ou_type = lambda s, v, d, c=None, b=None: (s, dict(v, hauts=0), None)
nid = K.changer(o.Id)
verifie(nid is not None and [e for e in etat(True) if e[1][0] < 15] == fixe, u"copie réglée : l'original a changé")
verifie(vals(doc.Objects.FindId(nid))["hauts"] == 0 and cuisine(doc.Objects.FindId(nid)) != cid, u"copie réglée : réglage perdu")

# -- courbe effacée : la cuisine reste
avant = formes()
doc.Objects.Delete(C1, True)
r = suite(C1)
verifie(formes() == avant and not r["regeneres"], u"courbe effacée : %s" % r)
vider()

# -- cuisine posée avant la 0.5.4 : sans lien, immobile ; elle le reçoit quand on valide ses options
C1, o = poser(ligne((0, 0), (3.6, 0), (3.6, -2.4)))
for p in toutes():
    a = p.Attributes.Duplicate()
    for c in (K.T_PLACE, gdl_lien.CLE_EMPREINTE):
        a.SetUserString(c, None)
    doc.Objects.ModifyAttributes(p.Id, a, True)
avant = formes()
r = geste(lambda: doc.Objects.Replace(C1, ligne((0, 0), (4.2, 0), (4.2, -2.4))), C1)
verifie(formes() == avant and not r["regeneres"], u"cuisine d'avant : elle a bougé")
copie = [(p.InstanceDefinition.Index, rg.Transform.Multiply(T(12), p.InstanceXform), p.Attributes.Duplicate()) for p in toutes()]
for c in copie:
    doc.Objects.AddInstanceObject(*c)
verifie(sorted(len(e[1]) for e in K.exemplaires(doc, cuisine(o))) == [len(avant)] * 2, u"cuisine d'avant et sa copie : pas distinguées")
K.changer(o.Id)
verifie(len(plans()) == 2, u"cuisine d'avant réglée : sa copie a disparu")
r = suite(C1)
verifie(r["regeneres"] >= 1 and len(plans()) == 2, u"cuisine d'avant, options validées : elle ne rejoint pas sa courbe (%s)" % r)
b = [p for p in plans() if p.InstanceXform[0, 3] < 5 * k][0].Geometry.GetBoundingBox(True)
verifie(abs(b.Max.X / k - 4.2) < .05, u"cuisine d'avant : %.2f m au lieu de 4,20" % (b.Max.X / k))

# -- un mur de plus, un de moins ; aucune pièce ne manque, aucun bloc ne traîne
geste(lambda: doc.Objects.Replace(C1, ligne((0, 0), (4.2, 0), (4.2, -2.4), (1.8, -2.4))), C1)
o = [p for p in plans() if p.InstanceXform[0, 3] < 5 * k][0]
verifie(len(vals(o)["modules"]["troncons"]) == 3, u"mur ajouté : %d murs" % len(vals(o)["modules"]["troncons"]))
blocs = len([d for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Name.startswith("CUISINE")])
verifie(blocs <= len(set(p.InstanceDefinition.Index for p in toutes())), u"%d blocs de cuisine pour %d pièces : des anciens restent" % (blocs, len(toutes())))
verifie(all(not e[2] for e in etat()), u"une pièce a perdu son bloc")
print("RhinoCommon : %d essais, %d echec(s)" % (essais[0], len(fautes)))
System.Environment.Exit(1 if fautes else 0)
