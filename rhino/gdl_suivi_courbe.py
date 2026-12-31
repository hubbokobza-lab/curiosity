# -*- coding: utf-8 -*-
"""Moulure, corniche, pieds et cadre suivent leur courbe : ce que ces quatre outils ont en commun, au-dessus de gdl_lien.

gdl_lien tient le lien, les copies et l'annulation. Ici : l'objet refait avec ses réglages, sans laisser son ancien bloc dans le fichier, et le
lien donné à un objet posé avant la 0.5.4 quand on valide ses options.

Un module s'y branche par
    relire_lien(doc, obj, crv, values) -> (values, Transform)     # lève gdl_lien.Refus si la forme est impossible
    prendre_lien(doc, curve_ids) : return gdl_suivi_courbe.prendre(doc, module, curve_ids)
    spec() ; au besoin definition_lien(doc, values) -> index et etiqueter_lien(attr, values) à la place de gdl_core
et, à la pose, par gdl_suivi_courbe.lier(doc, attr, cid), puis gdl_lien.poser au lieu de AddInstanceObject."""
from __future__ import division, print_function, absolute_import
import json
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_core as core
import gdl_lien


def pose(obj):
    """Place donnée à l'objet par sa courbe (gdl_lien.noter) ; celle qu'il a, s'il n'en a pas."""
    p = gdl_lien._place(obj)
    return gdl_lien._xf(p["xf"]) if p else obj.InstanceXform


def ecarte(a, b, doc):
    """Vrai si deux places diffèrent d'une façon visible."""
    eps = max(2 * doc.ModelAbsoluteTolerance, 1e-5 * core.unit_factor(doc))
    return any(abs(a[i, j] - b[i, j]) > (eps if j == 3 else 1e-6) for i in range(3) for j in range(4))


def lier(doc, attr, cid):
    """À la pose : l'objet suit la courbe cid."""
    g = gdl_lien._guid(str(cid))
    return g is not None and gdl_lien.lier(doc, attr, g)


def _courbe(doc, obj):
    g = gdl_lien._guid((obj.Attributes.GetUserString(gdl_lien.CLE_COURBE) or "").partition("|")[0])
    c = doc.Objects.FindId(g) if g is not None else None
    return c if c is not None and not c.IsDeleted and isinstance(c.Geometry, rg.Curve) else None


def reglages(obj):
    return json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")


def refaire(doc, obj, c, mod):
    """L'objet refait d'après la courbe c, avec ses réglages et si possible sous son identifiant. Lève gdl_lien.Refus."""
    values, xf = mod.relire_lien(doc, obj, c.Geometry, reglages(obj))
    ancien = obj.InstanceDefinition
    copies = dict((o.InstanceDefinition.Id, o.InstanceDefinition) for o in ancien.GetObjects() or []
                  if isinstance(o, rdo.InstanceObject) and u" cintré " in o.InstanceDefinition.Name)
    attr = obj.Attributes.Duplicate()
    if hasattr(mod, "definition_lien"):
        idx = mod.definition_lien(doc, values)
        mod.etiqueter_lien(attr, values)
    else:
        s = mod.spec()
        idx = core.ensure_definition(doc, s, values)[0]
        core._tag(attr, s, values)
    if idx < 0:
        raise gdl_lien.Refus(u"rien à construire sur cette courbe")
    lier(doc, attr, c.Id)
    oid = gdl_lien._remplacer(doc, obj, idx, xf, attr)
    if ancien.Index != idx and core.effacer_bloc(doc, ancien, mod.ID):
        for d in copies.values():
            core.effacer_bloc(doc, d)
    return oid


def _dire(t):
    Rhino.RhinoApp.WriteLine(u"Curiosity : " + t)


def prendre(doc, mod, curve_ids=None):
    """Refait les objets du module dont la courbe a changé (celles de curve_ids, ou toutes). Rend le bilan de gdl_lien."""
    res, nom = {"ok": 0, "regeneres": 0, "refus": [], "orphelins": 0, "inconnus": 0}, mod.spec()["name"].lower()
    for o, lien in gdl_lien.objets_lies(doc, curve_ids):
        if o.Attributes.GetUserString(core.USER_ID) != mod.ID:
            continue
        st, crv = gdl_lien.etat(doc, o, lien)
        if st == "ok" or crv is None:
            res[{"ok": "ok", "inconnu": "inconnus"}.get(st, "orphelins")] += 1
            continue
        try:
            refaire(doc, o, _courbe(doc, o), mod)
            res["regeneres"] += 1
        except Exception as ex:                  # Refus, ou géométrie que Rhino n'a pas su construire : l'objet reste
            t = (u"%s" % ex).rstrip(u". ")
            res["refus"].append(t)
            _dire(u"%s laissé tel quel, %s. Il se refera dès que la courbe conviendra." % (nom, t))
    return res


def valider(doc, oid, mod):
    """Après validation des options : un objet posé avant cette version reçoit son lien, si sa courbe existe encore. Rend l'identifiant."""
    obj = doc.Objects.FindId(oid) if oid else None
    if obj is None or obj.Attributes.GetUserString(core.USER_ID) != mod.ID or obj.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE):
        return oid
    c = _courbe(doc, obj)
    if c is None:
        return oid
    try:
        _v, xf = mod.relire_lien(doc, obj, c.Geometry, reglages(obj))
        if ecarte(xf, obj.InstanceXform, doc):       # déplacé, copié, ou courbe retouchée depuis : on ne le fait pas sauter
            _dire(u"%s n'est plus à la place de sa courbe : il ne la suit pas." % mod.spec()["name"].lower())
            return oid
        return refaire(doc, obj, c, mod)
    except Exception as ex:
        _dire(u"%s ne suit pas sa courbe : %s" % (mod.spec()["name"].lower(), ex))
        return oid


def a_jour(doc, obj, mod):
    """Avant d'ouvrir ses options : l'objet remis d'accord avec sa courbe (une copie reçoit la sienne)."""
    if not obj.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE):
        return obj
    prendre(doc, mod, [(obj.Attributes.GetUserString(gdl_lien.CLE_COURBE) or "").partition("|")[0]])
    return doc.Objects.FindId(obj.Id) or obj


def modifier(oid, mod, choisir_type=None):
    """Options d'un objet posé, puis son lien (valider)."""
    import scriptcontext as sc
    obj = sc.doc.Objects.FindId(oid)
    if obj is not None:
        a_jour(sc.doc, obj, mod)
    return valider(sc.doc, core.edit_object(mod.spec(), oid, choisir_type), mod)
