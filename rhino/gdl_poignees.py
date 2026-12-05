# -*- coding: utf-8 -*-
"""Poignées des objets Curiosity dans Rhino (prototype).

Les poignées sont celles qu'Archicad montre en rose : les HOTSPOT éditables du script GDL
(voir gdl/poignees.py). Le plugin C# (CuriosityGrips) les affiche comme des points de contrôle ;
ce module calcule leurs positions et applique un glissement :
  preparer()   : écrit les positions des prises dans l'objet (texte utilisateur GDL_POIGNEES) ;
  appliquer()  : lit le glissement demandé par le plugin (variable CURIOSITY_POIGNEE),
                 met à jour les paramètres et reconstruit l'objet.
"""
from __future__ import division, print_function, absolute_import
import json
import scriptcontext as sc
import rhinoscriptsyntax as rs
import System
import gdl_core as core
import gdl_lib
from gdl.interp import Interpreter
from gdl import poignees as P

USER_PRISES = "GDL_POIGNEES"
VARIABLE = "CURIOSITY_POIGNEE"


def _objet(oid):
    obj = sc.doc.Objects.FindId(oid) if oid else None
    if obj is None or not isinstance(obj, __import__("Rhino").DocObjects.InstanceObject):
        return None, None
    nom = obj.Attributes.GetUserString(core.USER_ID) or ""
    if not nom.startswith(gdl_lib.PREFIX):
        return None, None
    return obj, nom[len(gdl_lib.PREFIX):]


def _valeurs(obj, spec):
    vals = core.defaults_of(spec["tabs"], spec["general"])
    vals.update(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))
    return vals


def prises_de(part_name, values, ecartees=None):
    """Prises utilisables ; les poignées fausses (voir P.verifier) vont dans la liste ecartees."""
    lib = gdl_lib.library()
    part = lib.find(part_name)
    if part is None:
        return []
    env = dict((k.lower(), v) for k, v in part.params.defaults.items())
    env.update(dict((k.lower(), v) for k, v in (values or {}).items()))
    gardees, rejet = P.verifier(P.prises(P.hotspots_objet(Interpreter, lib, part, values)), env)
    if ecartees is not None:
        ecartees.extend(rejet)
    return gardees


def _ecrire(obj, prises):
    attr = obj.Attributes.Duplicate()
    attr.SetUserString(USER_PRISES, P.serialiser(prises))
    sc.doc.Objects.ModifyAttributes(obj, attr, True)


def _effacer(obj):
    if obj.Attributes.GetUserString(USER_PRISES):
        attr = obj.Attributes.Duplicate()
        attr.SetUserString(USER_PRISES, None)
        sc.doc.Objects.ModifyAttributes(obj, attr, True)


def preparer(ids=None):
    """Calcule et range les prises des objets Curiosity sélectionnés. Rend le nombre d'objets prêts."""
    n = 0
    for oid in ids or rs.SelectedObjects() or []:
        obj, nom = _objet(oid)
        if obj is None:
            continue
        spec = gdl_lib.spec_for(nom)
        if spec is None:
            continue
        ecartees = []
        prises = prises_de(nom, _valeurs(obj, spec), ecartees)
        if ecartees:
            print("Curiosity : %s, %d poignée(s) écartée(s), elles ne correspondent pas à leur paramètre : %s." % (
                spec["name"], len(ecartees), ", ".join(sorted(set(p for p, _r in ecartees)))))
        if not prises:
            _effacer(obj)
            print("Curiosity : « %s » n'a pas de poignée utilisable ; régler ses dimensions dans la fenêtre d'options." % spec["name"])
            continue
        _ecrire(obj, prises)
        n += 1
        print("Curiosity : %s, %d poignées (%s)." % (
            spec["name"], len(prises),
            ", ".join(sorted(set(g["param"] for _p, l in prises for g in l)))))
    return n


def _demande():
    """« guid|i:x,y,z|i:x,y,z » -> (guid, {i: (x, y, z)})"""
    txt = System.Environment.GetEnvironmentVariable(VARIABLE) or ""
    System.Environment.SetEnvironmentVariable(VARIABLE, None)
    morceaux = txt.split("|")
    if len(morceaux) < 2:
        return None, {}
    dep = {}
    for m in morceaux[1:]:
        i, xyz = m.split(":")
        dep[int(i)] = tuple(float(c) for c in xyz.split(","))
    return System.Guid(morceaux[0]), dep


def appliquer():
    oid, dep = _demande()
    obj, nom = _objet(oid)
    if obj is None or not dep:
        return None
    spec = gdl_lib.spec_for(nom)
    if spec is None:
        return None
    vals = _valeurs(obj, spec)
    prises = prises_de(nom, vals)
    nouv = P.nouvelles_valeurs(prises, dep, vals)
    if not nouv:
        return None
    k = core.unit_factor(sc.doc)
    for p, v in sorted(nouv.items()):
        avant = vals.get(p)
        unite = "°" if any(g["kind"] == P.ANGLE for _q, l in prises for g in l if g["param"] == p.lower()) else ""
        if unite:
            print("Curiosity : %s %.1f° -> %.1f°" % (p, avant or 0, v))
        else:
            print("Curiosity : %s %.4g -> %.4g %s" % (p, (avant or 0) * k, v * k, core.unit_label(sc.doc)))
        vals[p] = v
    vals = spec["constrain"](vals, sorted(nouv)[0])
    # lancé hors commande : tout (reconstruction et nouvelles prises) dans un seul enregistrement,
    # pour qu'un seul Ctrl+Z revienne à l'objet d'avant
    undo = sc.doc.BeginUndoRecord("Curiosity : poignée")
    try:
        new_id = core.remplacer_instance(obj, spec, vals)
        if new_id is not None:
            _ecrire(sc.doc.Objects.FindId(new_id), prises_de(nom, vals))
    finally:
        if undo:
            sc.doc.EndUndoRecord(undo)
    if new_id is not None:
        rs.SelectObject(new_id)
    sc.doc.Views.Redraw()
    return new_id
