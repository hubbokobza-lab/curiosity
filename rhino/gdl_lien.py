# -*- coding: utf-8 -*-
"""
Lien courbe -> objet généré, tenu par Curiosity (socle commun des générateurs).

Un générateur posé sur une courbe (escalier, garde-corps, cuisine, banquette…) garde sur l'objet :
  - l'identifiant de sa courbe ............ texte utilisateur CLE_COURBE
  - l'empreinte de la courbe à la pose .... texte utilisateur CLE_EMPREINTE
  - ses réglages .......................... GDL_PARAMS (comme tout objet Curiosity)
Quand la courbe change (points de contrôle, Gumball, Déplacer, Échelle…), l'objet est régénéré :
automatiquement par le plugin (événement « objet remplacé », voir plugin/Curiosity.cs), ou à la demande
(commande CuriosityRegenerer : tous les objets dont la courbe n'a plus la même empreinte).

Pour brancher un générateur : une entrée dans GENERATEURS, et dans son module
    (ou regenerer_lien(doc, obj, crv) -> (fait, id ou raison) pour un objet en plusieurs pièces)
    relire_courbe(doc, crv, values) -> (values, origine)   # origine : Point3d (unités du document), ou Transform si l'objet est orienté
qui recalcule les réglages tirés de la courbe et lève Refus(message) si l'objet est impossible ;
Un module qui a prendre_lien(doc, curve_ids) s'occupe lui-même de tous ses objets (la fenêtre : courbe et trou en un seul pas d'annulation).
et spec_lien(values) -> spec ; au besoin apres_lien(doc), appelé une fois tous les objets refaits. À la pose, appeler lier(doc, attr, curve_id) avant AddInstanceObject.

Python 2.7 (Rhino 7) et 3 (Rhino 8/9).
"""
from __future__ import division, print_function, absolute_import
import json, hashlib, importlib, time
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_core as core

CLE_COURBE = "Curiosity courbe"
CLE_EMPREINTE = "Curiosity courbe empreinte"
SECTION = "Curiosity"
INDEX = "courbes_liees"        # doc.Strings : ids des courbes suivies (« ; »), lu par le plugin
MODIFIEES = "courbes_modifiees"  # doc.Strings : courbes à traiter, écrit par le plugin

# id de spec (GDL_ID) -> module du générateur (relire_courbe, spec_lien)
GENERATEURS = {
    "GDL_Escalier": "escalier",
    "GARDE-CORPS": "gdl_garde_corps",
    "CUISINE_PIECE": "gdl_cuisine",     # îlot d'après une courbe : seul son plan de travail porte l'empreinte
    "FENETRE-COURBE": "gdl_fenetre_courbe",
    "TAPIS": "gdl_tapis",
}


class Refus(Exception):
    """L'objet ne peut pas être construit sur cette courbe (message en français, avec la cause)."""


def _module(spec_id):
    nom = GENERATEURS.get(spec_id)
    return importlib.import_module(nom) if nom else None


def empreinte(crv):
    """Empreinte de la géométrie de la courbe (degré, points de contrôle, nœuds), au micron près."""
    if not isinstance(crv, rg.Curve):
        return _empreinte_surface(crv)
    n = crv.ToNurbsCurve()
    parts = [str(n.Degree), str(int(n.IsRational))]
    for i in range(n.Points.Count):
        p = n.Points[i]
        parts.append("%.6f,%.6f,%.6f,%.6f" % (p.Location.X, p.Location.Y, p.Location.Z, p.Weight))
    parts.append(",".join("%.6f" % n.Knots[i] for i in range(n.Knots.Count)))
    return hashlib.md5(";".join(parts).encode("utf-8")).hexdigest()


def _empreinte_surface(g):
    """Empreinte d'une surface ou d'un volume : points relevés sur ses faces et sur ses arêtes, au micron près."""
    b = g if isinstance(g, rg.Brep) else g.ToBrep()
    P = [f.PointAt(f.Domain(0).ParameterAt(i / 6.0), f.Domain(1).ParameterAt(j / 6.0)) for f in b.Faces for i in range(7) for j in range(7)]
    P += [e.PointAt(e.Domain.ParameterAt(i / 7.0)) for e in b.Edges for i in range(8)]
    return hashlib.md5(";".join("%.6f,%.6f,%.6f" % (p.X, p.Y, p.Z) for p in P).encode("utf-8")).hexdigest()


def face(obj):
    """Face du volume que suit l'objet, ou None."""
    f = (obj.Attributes.GetUserString(CLE_COURBE) or "").partition("|")[2]
    return int(f) if f.isdigit() else None


def _guid(texte):
    import System
    try:
        return System.Guid(texte)
    except Exception:
        return None


def _index(doc):
    return [i for i in (doc.Strings.GetValue(SECTION, INDEX) or "").split(";") if i]


def _indexer(doc, curve_id):
    ids = _index(doc)
    if str(curve_id).lower() not in [i.lower() for i in ids]:
        ids.append(str(curve_id))
        doc.Strings.SetString(SECTION, INDEX, ";".join(ids))


def lier(doc, attr, curve_id, face=None, surface=False):
    """À la pose : écrit sur les attributs de l'objet le lien vers sa courbe (et l'ajoute à l'index). surface : une surface convient aussi,
    ou la face d'un volume ; le lien s'écrit alors « identifiant|face »."""
    obj = doc.Objects.FindId(curve_id)
    crv = obj.Geometry if obj is not None else None
    if not isinstance(crv, (rg.Curve, rg.Brep, rg.Extrusion, rg.Surface) if surface else rg.Curve):
        return False
    attr.SetUserString(CLE_COURBE, str(curve_id) + ("" if face is None else "|%d" % face))
    attr.SetUserString(CLE_EMPREINTE, empreinte(crv))
    _indexer(doc, curve_id)
    return True


def objets_lies(doc, curve_ids=None):
    """[(objet, id de courbe)] des objets liés (à ces courbes si curve_ids est donné)."""
    voulus = set(str(i).lower() for i in curve_ids) if curve_ids else None
    out = []
    es = rdo.ObjectEnumeratorSettings()
    es.HiddenObjects = True    # sinon un objet caché ou verrouillé n'est jamais régénéré
    es.LockedObjects = True
    for o in doc.Objects.GetObjectList(es):
        lien = o.Attributes.GetUserString(CLE_COURBE)
        if lien and (voulus is None or lien.partition("|")[0].lower() in voulus):
            out.append((o, lien))
    return out


def etat(doc, obj, lien):
    """« ok », « modifiée », « supprimée » (courbe introuvable) ou « inconnu » (générateur non branché)."""
    if _module(obj.Attributes.GetUserString(core.USER_ID)) is None:
        return "inconnu", None
    if obj.Attributes.GetUserString(core.USER_ID) == "CUISINE_PIECE" and not obj.Attributes.GetUserString(CLE_EMPREINTE):
        return "inconnu", None             # cuisine contre un mur, ou meuble d'un îlot : ne suit pas de lui-même
    g = _guid(lien.partition("|")[0])
    c = doc.Objects.FindId(g) if g is not None else None
    if c is None or not isinstance(c.Geometry, (rg.Curve, rg.Brep, rg.Extrusion, rg.Surface)):
        return "supprimée", None
    if obj.Attributes.GetUserString(CLE_EMPREINTE) == empreinte(c.Geometry):
        return "ok", c.Geometry
    return "modifiée", c.Geometry


def _remplacer(doc, obj, idx, xf, attr):
    """Pointe l'objet vers la définition idx avec la transformation xf, en gardant son identifiant si possible."""
    rep = getattr(doc.Objects, "ReplaceInstanceObject", None)
    if rep is not None and obj.InstanceDefinition.Index != idx:
        try:
            if rep(obj.Id, idx):
                obj = doc.Objects.FindId(obj.Id)
            else:
                rep = None
        except Exception:
            rep = None
    if rep is None and obj.InstanceDefinition.Index != idx:
        doc.Objects.Delete(obj, True)
        return doc.Objects.AddInstanceObject(idx, xf, attr)
    delta = xf * _inverse(obj.InstanceXform)
    if not delta.IsIdentity:
        doc.Objects.Transform(obj.Id, delta, True)
    doc.Objects.ModifyAttributes(obj.Id, attr, True)
    return obj.Id


def _inverse(xf):
    ok, inv = xf.TryGetInverse()
    return inv if ok else rg.Transform.Identity


def regenerer(doc, obj, crv):
    """Recalcule l'objet d'après sa courbe. Renvoie (True, id) ou (False, message)."""
    spec_id = obj.Attributes.GetUserString(core.USER_ID)
    mod = _module(spec_id)
    if mod is None:
        return False, "générateur %s non branché sur le lien de courbe" % spec_id
    if hasattr(mod, "regenerer_lien"):     # objet posé en plusieurs pièces : le générateur les refait ensemble
        return mod.regenerer_lien(doc, obj, crv)
    values = json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")
    try:
        values, origine = mod.relire_courbe(doc, crv, values)
    except Refus as ex:
        return False, str(ex)
    spec = mod.spec_lien(values)
    xf = origine if isinstance(origine, rg.Transform) else rg.Transform.Translation(rg.Vector3d(origine))
    attr = obj.Attributes.Duplicate()
    core._tag(attr, spec, values)
    attr.SetUserString(CLE_EMPREINTE, empreinte(crv))
    idef = obj.InstanceDefinition
    refs = idef.GetReferences(0)
    propre = idef.Name.startswith(spec["id"] + " ") and (refs is None or len(refs) <= 1)
    if propre:   # définition propre à l'objet (escalier) : géométrie remplacée sur place
        geoms, attrs = core.geometries(doc, spec, values)
        doc.InstanceDefinitions.ModifyGeometry(idef.Index, geoms, attrs)
        return True, _remplacer(doc, obj, idef.Index, xf, attr)
    idx, _n = core.ensure_definition(doc, spec, values)   # définition partagée par valeurs
    return True, _remplacer(doc, obj, idx, xf, attr)


def mettre_a_jour(doc, curve_ids=None, bavard=True):
    """Régénère les objets liés dont la courbe a changé. Renvoie un résumé (dict)."""
    t0, suites = time.time(), set()
    res = {"ok": 0, "regeneres": 0, "refus": [], "orphelins": 0, "inconnus": 0}
    seuls = set()
    for obj, lien in objets_lies(doc, curve_ids):
        spec_id = obj.Attributes.GetUserString(core.USER_ID)
        if spec_id in seuls:
            continue
        if hasattr(_module(spec_id), "prendre_lien"):
            seuls.add(spec_id)
            r = _module(spec_id).prendre_lien(doc, curve_ids) or {}
            for c in res:
                res[c] = res[c] + r.get(c, type(res[c])())
            continue
        st, crv = etat(doc, obj, lien)
        if st == "ok":
            res["ok"] += 1
        elif st == "supprimée":
            res["orphelins"] += 1
        elif st == "inconnu":
            res["inconnus"] += 1
        else:
            ok, info = regenerer(doc, obj, crv)
            if ok:
                res["regeneres"] += 1
                if hasattr(_module(obj.Attributes.GetUserString(core.USER_ID)), "apres_lien"):
                    suites.add(GENERATEURS[obj.Attributes.GetUserString(core.USER_ID)])
            else:
                res["refus"].append(info)
                if bavard:
                    print("Curiosity : objet non régénéré, impossible : %s. Annulez (Ctrl+Z) ou corrigez la courbe." % info.rstrip("."))
    for nom in sorted(suites):
        importlib.import_module(nom).apres_lien(doc)
    res["secondes"] = round(time.time() - t0, 3)
    if bavard and (res["regeneres"] or res["orphelins"]):
        print("Curiosity : %d objet(s) régénéré(s) d'après leur courbe%s (%.2f s)." % (
            res["regeneres"], (", %d dont la courbe a été supprimée" % res["orphelins"]) if res["orphelins"] else "",
            res["secondes"]))
    doc.Views.Redraw()
    return res
