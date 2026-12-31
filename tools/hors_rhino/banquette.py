# -*- coding: utf-8 -*-
"""Banquette qui suit sa courbe, avec le vrai RhinoCommon et IronPython, sans ouvrir Rhino. Lancé par tools/test_banquette_suit.py.

    python3 -B tools/hors_rhino.py tools/hors_rhino/banquette.py <dossier du code> <sortie.json>"""
from __future__ import division, print_function
import io
import json
import math
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto
import Rhino
CODE, SORTIE = sys.argv[1:3]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem, doc.ModelAbsoluteTolerance = Rhino.UnitSystem.Centimeters, 0.01
import Rhino.Geometry as rg
import gdl_core as core
import gdl_lien
import gdl_banquette as Q

K = 100.0
fautes, faits, temps = [], [], {}


def verifier(ok, quoi):
    if not ok:
        fautes.append(quoi)


def ligne(P, ferme=False):
    P = list(P) + ([P[0]] if ferme else [])
    return rg.PolylineCurve([rg.Point3d(x * K, y * K, 0) for x, y in P])


def depart(modele):
    s = Q.spec(modele)
    v = core.defaults_of(s["tabs"], s["general"])
    v.update(s.get("valeurs_initiales") or {})
    return v


def poser(P, modele=u"Art déco cannelée", ferme=False, **regl):
    c = doc.Objects.AddCurve(P if isinstance(P, rg.Curve) else ligne(P, ferme))
    oid = Q.poser(doc, c, Q.spec(modele), regl, False)
    if oid is None:
        g = doc.Objects.FindId(c).Geometry
        raison = Q.lire_courbe(doc, g)[2] or Q._plan(Q.constrain(dict(depart(modele), trace=Q.lire_courbe(doc, g)[0])), False)["refus"]
        raise ValueError((u"pose refusée, %s : %s" % (modele, raison)).encode("utf-8"))
    return c, oid


def lire(oid):
    return json.loads(doc.Objects.FindId(oid).Attributes.GetUserString(core.USER_PARAMS))


def couvre(oid, x, y):
    """La banquette est-elle au-dessus de ce point du sol ? (la géométrie posée, pas les réglages)"""
    r = rg.Ray3d(rg.Point3d(x * K, y * K, 500), -rg.Vector3d.ZAxis)

    def dans(idef, xf):
        for p in idef.GetObjects():
            g = p.Geometry.Duplicate()
            if isinstance(g, rg.InstanceReferenceGeometry):
                if dans(doc.InstanceDefinitions.FindId(g.ParentIdefId), xf * g.Xform):
                    return True
            elif isinstance(g, rg.Mesh):
                g.Transform(xf)
                if rg.Intersect.Intersection.MeshRay(g, r) >= 0:
                    return True
        return False
    o = doc.Objects.FindId(oid)
    return dans(o.InstanceDefinition, o.InstanceXform)


def cote(oid, dedans, dehors, quoi):
    for x, y in dedans:
        verifier(couvre(oid, x, y), "%s : pas d'assise en (%.2f, %.2f)" % (quoi, x, y))
    for x, y in dehors:
        verifier(not couvre(oid, x, y), "%s : assise du mauvais côté en (%.2f, %.2f)" % (quoi, x, y))


def suivre(c, crv, quoi, attendu=1):
    if crv is not None:
        doc.Objects.Replace(c, crv)
    t = time.time()
    r = gdl_lien.mettre_a_jour(doc, [c], bavard=False)
    temps[quoi] = round(time.time() - t, 2)
    verifier(r["regeneres"] == attendu, "%s : %s" % (quoi, r))
    faits.append(quoi)
    return r


def etat():
    return sorted([str(o.Id), [round(float(o.InstanceXform[i, j]), 3) for i in range(3) for j in range(4)],
                   o.Attributes.GetUserString(core.USER_PARAMS), o.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE),
                   sum(p.Geometry.Vertices.Count for p in o.InstanceDefinition.GetObjects() if isinstance(p.Geometry, rg.Mesh))]
                  for o in doc.Objects if hasattr(o, "InstanceXform")) + sorted(
                      gdl_lien.empreinte(o.Geometry) for o in doc.Objects if isinstance(o.Geometry, rg.Curve))


def touche(f):
    f()
    if doc.CurrentUndoRecordSerialNumber:
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)


def essai():
    U = [(0, 0), (0, -2), (3, -2), (3, 0)]              # assise à gauche du sens de tracé : dans le U
    regl = dict(hauteur_dossier=1.02, couleur_tissu=[10, 90, 160], coussin_longueur=0.7, inclinaison=8.0)
    c, i = poser(U, **regl)
    cote(i, [(0.3, -1), (1.5, -1.7), (2.7, -1)], [(-0.3, -1), (1.5, -2.3), (3.3, -1)], "pose")
    r = gdl_lien.mettre_a_jour(doc, [c], bavard=False)
    verifier(r["ok"] == 1 and not r["regeneres"], "courbe inchangée, et pourtant refaite : %s" % r)
    n0 = Q._plan(lire(i), False)["infos"].get("coussins_assise")
    # 1. tirer un point, puis déplacer, tourner, agrandir
    U2 = [(0, 0), (0, -2), (4.4, -2), (4.4, 0)]
    suivre(c, ligne(U2), "tirer un côté")
    v = lire(i)
    verifier(doc.Objects.FindId(i) is not None, "l'identifiant a changé")
    for q in regl:
        verifier(v[q] == regl[q], "réglage perdu : %s = %s" % (q, v[q]))
    cote(i, [(0.3, -1), (2.2, -1.7), (4.1, -1)], [(-0.3, -1), (2.2, -2.3), (4.7, -1)], "tirer un côté")
    n1 = Q._plan(v, False)["infos"].get("coussins_assise")
    verifier(n1 > n0, "les coussins ne sont pas recalculés : %s puis %s" % (n0, n1))
    faits.append("coussins : %s puis %s" % (n0, n1))
    g = ligne(U2)
    g.Translate(700, 300, 0)
    suivre(c, g, "déplacer")
    cote(i, [(7.3, 2), (9.2, 1.3), (11.1, 2)], [(6.7, 2), (9.2, 0.7)], "déplacer")
    g = ligne(U2)
    g.Rotate(math.pi, rg.Vector3d.ZAxis, rg.Point3d.Origin)
    suivre(c, g, "tourner")
    cote(i, [(-0.3, 1), (-2.2, 1.7)], [(0.3, 1), (-2.2, 2.3)], "tourner")
    g = ligne(U2)
    g.Scale(1.5)
    suivre(c, g, "agrandir")
    cote(i, [(0.3, -1.5), (3.3, -2.7)], [(-0.3, -1.5), (3.3, -3.3)], "agrandir")
    # 2. le côté : point passé de l'autre côté, sens retourné deux fois, miroir seul, miroir avec l'objet
    c, i = poser([(20, 0), (23, 0), (23, 2)], angle="onglet")
    cote(i, [(21, 0.3)], [(21, -0.3)], "L")
    suivre(c, ligne([(20, 0), (23, 0), (23, -2)]), "bout du L tiré de l'autre côté")
    cote(i, [(21, 0.3), (23.3, -1)], [(21, -0.3), (22.7, -1)], "bout du L tiré de l'autre côté")
    suivre(c, ligne([(20, 0), (23, 0), (23, 2)]), "et ramené")
    for k in (1, 2):
        g = doc.Objects.FindId(c).Geometry.Duplicate()
        g.Reverse()
        suivre(c, g, "sens de la courbe retourné (%d)" % k)
        cote(i, [(21, 0.3), (22.7, 1.5)], [(21, -0.3), (23.3, 1.5)], "sens retourné (%d)" % k)
        verifier(not lire(i).get("inverser"), "sens retourné : « autre côté » coché sans raison")
        suivre(c, ligne([(20, 0), (23, 0), (23, 2.5 + k)][::-1 if k == 1 else 1]), "tirer après un sens retourné (%d)" % k)
        cote(i, [(21, 0.3), (22.7, 1.5)], [(21, -0.3), (23.3, 1.5)], "tirer après un sens retourné (%d)" % k)
    c, i = poser([(30, 0), (30, -2), (33, -2), (33, 0)])
    m = rg.Transform.Mirror(rg.Plane(rg.Point3d(0, 200, 0), rg.Vector3d.YAxis))
    g = doc.Objects.FindId(c).Geometry.Duplicate()
    g.Transform(m)
    suivre(c, g, "miroir de la courbe seule")
    cote(i, [(30.3, 5), (31.5, 5.7)], [(29.7, 5), (31.5, 6.3)], "miroir de la courbe seule")
    for nom, P, d, e in (("miroir d'une droite et de sa banquette", [(40, 0), (43, 0)], (41, 3.7), (41, 4.3)),
                         ("miroir d'un L et de sa banquette", [(50, 0), (53, 0), (53, 3)], (51, 3.7), (51, 4.3))):
        c, i = poser(P)
        g = doc.Objects.FindId(c).Geometry.Duplicate()
        g.Transform(m)
        doc.Objects.Replace(c, g)
        i = doc.Objects.Transform(i, m, True)
        cote(i, [d], [e], nom + " (avant de suivre)")
        suivre(c, None, nom)
        cote(i, [d], [e], nom)
        verifier(doc.Objects.FindId(i).InstanceXform.IsIdentity or abs(doc.Objects.FindId(i).InstanceXform.M11 - 1) < 1e-9, nom + " : objet resté retourné")
    # 3. courbe fermée, puis rouverte
    R4 = [(60, 0), (60, 4), (64, 4), (64, 0)]           # tracé dans le sens des aiguilles
    c, i = poser(R4, ferme=True)
    cote(i, [(60.3, 2), (62, 3.7)], [(59.7, 2), (62, 4.3)], "carré")
    suivre(c, ligne([(60, 0), (60, 5), (65, 5), (65, 0)], True), "tirer un carré")
    cote(i, [(60.3, 2), (62, 4.7)], [(59.7, 2), (62, 5.3)], "tirer un carré")
    suivre(c, ligne([(60, 0), (60, 5), (65, 5), (65, 0)]), "rouvrir le carré")
    cote(i, [(60.3, 2), (62, 4.7)], [(59.7, 2), (62, 5.3)], "rouvrir le carré")
    # 4. forme impossible : rien ne bouge ; elle se refait dès que la courbe redevient bonne
    c, i = poser([(70, 0), (74, 0)])
    avant = lire(i)
    for nom, g in (("trop courte", ligne([(70, 0), (70.2, 0)])), ("qui se recoupe", ligne([(70, 0), (74, 0), (74, 2), (72, -2)])),
                   ("en pente", rg.LineCurve(rg.Point3d(7000, 0, 0), rg.Point3d(7400, 0, 80)))):
        r = suivre(c, g, "courbe " + nom, 0)
        verifier(len(r["refus"]) == 1 and lire(i) == avant, "courbe %s : %s" % (nom, r))
    suivre(c, ligne([(70, 0), (75, 0)]), "courbe redevenue bonne")
    # 5. déplacée seule : elle revient sur sa courbe au changement suivant (comme le garde-corps)
    doc.Objects.Transform(i, rg.Transform.Translation(0, 500, 0), True)
    verifier(suivre(c, None, "banquette déplacée seule : reste où on l'a mise", 0)["ok"] == 1, "déplacée seule")
    cote(i, [(72, 5.3)], [(72, 0.3)], "déplacée seule")
    suivre(c, ligne([(70, 0), (75.5, 0)]), "puis courbe tirée : revient")
    cote(i, [(72, 0.3)], [(72, 5.3)], "revient sur sa courbe")
    # 6. deux banquettes sur la même courbe : dos à dos, toutes deux refaites
    c, i = poser([(80, 0), (83, 0)])
    j = Q.poser(doc, c, Q.spec("Japandi sur socle bois"), {"inverser": 1}, False)
    suivre(c, ligne([(80, 0), (85, 0)]), "deux banquettes sur une courbe", 2)
    cote(i, [(84.5, 0.3)], [(84.5, -0.3)], "première")
    cote(j, [(84.5, -0.3)], [(84.5, 0.3)], "seconde")
    # 7. copie de la courbe et de l'objet ensemble : ce qui se passe
    c2 = doc.Objects.Transform(c, rg.Transform.Translation(0, 1000, 0), False)
    i2 = doc.Objects.Transform(i, rg.Transform.Translation(0, 1000, 0), False)
    r = gdl_lien.mettre_a_jour(doc, [c2], bavard=False)
    faits.append("copie : la courbe copiée ne pilote rien (%d refait)" % r["regeneres"])
    r = suivre(c, ligne([(80, 0), (86, 0)]), "courbe d'origine tirée après une copie : la copie, faite avec sa courbe, n'est pas refaite", 2)
    y = doc.Objects.FindId(i2).InstanceXform.M13 / K
    faits.append("copie : la banquette copiée est à y = %.2f m après le changement de la courbe d'origine" % y)
    verifier(abs(y - 10) < 0.001, "la copie a bougé : y = %.3f" % y)
    verifier(doc.Objects.FindId(i2).InstanceDefinition.Index != doc.Objects.FindId(i).InstanceDefinition.Index, "copie et original partagent leur bloc")
    # 8. courbe effacée : l'objet reste
    doc.Objects.Delete(c, True)
    r = gdl_lien.mettre_a_jour(doc, bavard=False)
    verifier(r["orphelins"] == 2 and doc.Objects.FindId(i) is not None, "courbe effacée : %s" % r)
    faits.append("courbe effacée : l'objet reste")
    # 9. banquette d'avant : sans lien, elle ne bouge pas ; elle le reçoit quand on la refait
    c, i = poser([(90, 0), (93, 0)])
    a = doc.Objects.FindId(i).Attributes.Duplicate()
    for q in (gdl_lien.CLE_COURBE, gdl_lien.CLE_EMPREINTE):
        a.DeleteUserString(q)
    doc.Objects.ModifyAttributes(i, a, True)
    suivre(c, ligne([(90, 0), (94, 0)]), "banquette d'avant : ne bouge pas", 0)
    sp, v = Q._reglages(doc.Objects.FindId(i))
    v, _t, _r = Q._relire(doc, doc.Objects.FindId(i), v)
    i = Q._regenerer(doc, doc.Objects.FindId(i), sp, Q.constrain(v))      # ce que fait « OK » dans les options
    suivre(c, ligne([(90, 0), (95, 0)]), "banquette d'avant, options validées : suit")
    # 10. angles, bouts et blocs du dessin
    idx = doc.InstanceDefinitions.Add("Module essai", "", rg.Point3d.Origin, [rg.Mesh.CreateFromBox(rg.Box(rg.Plane.WorldXY, rg.Interval(0, 80), rg.Interval(0, 60), rg.Interval(0, 45)), 1, 1, 1)])
    for nom, regl in (("angle module et joues", dict(angle="module", debut="joue", fin="accoudoir")),
                      ("bloc du dessin", dict(motif="bloc", bloc_courant="BLOC:Module essai", pose_bloc="orienter"))):
        c, i = poser([(100, 0), (104, 0), (104, 4)], **regl)
        avant = lire(i)
        suivre(c, ligne([(100, 0), (105, 0), (105, 4)]), nom)
        v = lire(i)
        verifier(all(v.get(q) == avant.get(q) for q in avant if q not in ("trace", "origine", "verif")), nom + " : réglages changés : %s"
                 % [q for q in avant if v.get(q) != avant.get(q)])
        verifier(couvre(i, 104.7, 2), nom + " : ne suit pas")
        doc.Objects.Delete(i, True)
    # 11. annuler, rétablir : courbe et banquette dans le même pas
    c, i = poser([(110, 0), (113, 0), (113, 3)])
    avant = etat()
    n = doc.BeginUndoRecord("tirer")
    doc.Objects.Replace(c, ligne([(110, 0), (114, 0), (114, 3)]))
    gdl_lien.mettre_a_jour(doc, [c], bavard=False)
    doc.EndUndoRecord(n)
    apres = etat()
    touche(doc.Undo)
    verifier(etat() == avant, "un Ctrl+Z ne remet pas courbe et banquette")
    touche(doc.Redo)
    verifier(etat() == apres, "un Ctrl+Maj+Z ne refait pas tout")
    faits.append("un seul pas d'annulation, quand la mise à jour est dans le geste")
    # 12. tous les modèles, courbe libre : tirée, la banquette est celle qu'on poserait à neuf
    def forme(oid):
        o = doc.Objects.FindId(oid)
        return [[round(float(o.InstanceXform[r, s]), 3) for r in range(3) for s in range(4)]] + [
            [(round(float(p.X), 3), round(float(p.Y), 3), round(float(p.Z), 3)) for p in q.Geometry.Vertices] for q in o.InstanceDefinition.GetObjects()]
    for m in Q.MODELES:
        f = lambda h: rg.PolylineCurve([rg.Point3d((120 + t * 0.1) * K, h * math.sin(t * 0.09) * K, 0) for t in range(71)])   # le banc ne mesure pas une courbe NURBS
        c, i = poser(f(0.5), m)
        suivre(c, f(0.8), m)
        verifier(forme(i) == forme(Q.poser(doc, c, Q.spec(m), None, False)), m + " : différente d'une pose neuve")


try:
    essai()
except Exception:
    fautes.append(traceback.format_exc())
t = json.dumps({"fautes": [u"%s" % x for x in fautes], "faits": faits, "temps": temps}, ensure_ascii=False)
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"%s" % t)
