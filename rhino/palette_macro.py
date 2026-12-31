#! python 3
# -*- coding: utf-8 -*-
"""Commandes « CuriosityMacro » (pose un outil avec des réglages enregistrés, sans fenêtre, sur la sélection) et
« CuriosityMacroEnregistrer » (l'objet sélectionné devient une macro). Voir rhino/gdl_palette.py et docs/palette.md."""
from __future__ import division, print_function, absolute_import
import math
import os
import sys
d = os.path.dirname(os.path.abspath(__file__))
_racine = os.path.dirname(d)
for _p in (d, _racine):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)   # la racine d'abord : le paquet gdl/ passe avant rhino/gdl.py
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import Rhino
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_palette
import curiosity

COURBE, SURFACE, POINT = rs.filter.curve, rs.filter.surface | rs.filter.polysurface | rs.filter.extrusion, rs.filter.point


def dire(t):
    rs.MessageBox(t, 0, "Curiosity")


def _un_point(invite):
    """(point, direction en degrés ou None) ; None si l'utilisateur renonce."""
    p = rs.GetPoint(invite)
    if p is None:
        return None
    q = rs.GetPoint("Direction (Entrée : celle par défaut)", p)
    return p, None if q is None else math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))


def _objets(invite, filtre, plusieurs=False):
    """Objets sélectionnés avant la commande s'ils conviennent, sinon on les demande."""
    r = rs.GetObjects(invite, filtre, preselect=True) if plusieurs else rs.GetObject(invite, filtre, preselect=True)
    return list(r) if plusieurs and r else r


def entrees(outil, variante, reglages):
    """[(entrée, réglages de pose)] pour curiosity.poser ; [] si l'utilisateur renonce."""
    if outil == "mur-rideau":
        import gdl_mur_rideau
        obj, face = gdl_mur_rideau.choisir_face(sc.doc)
        return [] if face is None else [((obj.Id, face.FaceIndex), {})]
    if outil == "emprise":
        import gdl_disposer
        mode = reglages.get("mode") or gdl_disposer.PRESETS.get(variante, {}).get("mode")
        r = gdl_disposer.designer(sc.doc, gdl_disposer.INVITES.get(mode, gdl_disposer.INVITES[None]))
        return [] if r is None else [(r[0], {} if r[1] is None else {"face": r[1]})]
    if outil == "parterre":
        import gdl_parterre
        r = gdl_parterre.designer(sc.doc)
        return [] if r is None else [((r[0][0], r[1]), dict({"poteaux": r[2]}, **({} if r[0][1] is None else {"face": r[0][1]})))]
    if outil == "rideau":
        import gdl_disposer
        import gdl_rideau_tissu
        r = gdl_disposer.designer(sc.doc, "Surface verticale du rideau, ou face d'un volume", "Cet objet a plusieurs faces : cliquez celle du rideau", False)
        sol = gdl_rideau_tissu.designer_sol(sc.doc) if r else False
        return [] if sol is False else [(r[0], {"face": r[1], "sol": sol})]
    if outil == "vegetation":
        r = _objets("Points, courbes ou surfaces à planter", COURBE | SURFACE | POINT, True)
        return [(r, {})] if r else []
    au_point = outil in ("mobilier", "disposition") or (outil == "escalier" and variante not in ("courbe", "tremie"))
    if outil == "cadre":
        au_point = not [o for o in rs.SelectedObjects() or [] if rs.IsCurve(o)]
    if au_point:
        r = _un_point("Centre du cadre, sur le mur" if outil == "cadre" else "Point de pose")
        return [] if r is None else [(r[0], {} if r[1] is None else {"direction": r[1]})]
    r = _objets("Courbes sur lesquelles poser" if outil != "pieds" else "Contours fermés sous lesquels poser", COURBE, True)
    return [(o, {}) for o in r or []]


def poser(nom):
    m = gdl_palette.macro(nom)
    if m is None:
        print(u"Curiosity : macro « %s » inconnue. Macros : %s." % (nom, u", ".join(x["nom"] for x in gdl_palette.macros())))
        return
    outil, _s, variante = m["outil"].partition(u":")
    faits, refus = [], []
    for entree, pose in entrees(outil, variante, m["reglages"]):
        try:
            faits += curiosity.poser(m["outil"], entree, **dict((str(k), v) for k, v in list(m["reglages"].items()) + list(pose.items())))
        except curiosity.Erreur as ex:
            refus.append(u"%s" % ex)
    sc.doc.Views.Redraw()
    if faits:
        rs.UnselectAllObjects()
        rs.SelectObjects(faits)     # prêt pour « Modifier l'objet sélectionné »
        print(u"Curiosity : « %s », %d objet(s) posé(s)." % (m["nom"], len(faits)))
    if refus:
        dire(u"Macro « %s » : rien n'a été posé sur %d entrée(s).\n\n%s" % (m["nom"], len(refus), u"\n".join(sorted(set(refus)))))


def enregistrer():
    sel = [o for o in rs.SelectedObjects() or []
           if rs.GetUserText(o, curiosity.core.USER_ID) or rs.GetUserText(o, "Curiosity Mur-rideau")]
    if not sel:
        dire(u"Sélectionnez d'abord un objet Curiosity : ses réglages deviendront la macro.")
        return
    try:
        o = curiosity.lire(sel[0])
    except curiosity.Erreur as ex:
        dire(u"%s" % ex)
        return
    bouton = gdl_palette.bouton_macro(o["outil"] + u":" + (o["variante"] or u""), o["reglages"])
    if bouton is None:
        dire(u"« %s » ne s'enregistre pas comme macro : cet outil demande un choix à chaque pose." % o["outil"])
        return
    outil = o["outil"] + (u":%s" % o["variante"] if o["variante"] else u"")
    defauts = dict((r["nom"], r["defaut"]) for r in curiosity.reglages(outil))
    nom = rs.StringBox(u"Nom de la macro", u"", "Curiosity")
    if not nom or not gdl_palette.normal(nom):
        return
    f = gdl_palette.ajouter({"bouton": bouton, "nom": nom, "outil": outil,
                             "reglages": gdl_palette.reglages_utiles(o["reglages"], defauts)})
    print(u"Curiosity : macro « %s » enregistrée dans %s. Clic droit sur le bouton de l'outil, ou commande CuriosityMacro." % (nom, f))


_d = gdl_palette.demande()
if "retenir" in _d:
    enregistrer()
elif "macro" in _d:
    poser(_d["macro"])
