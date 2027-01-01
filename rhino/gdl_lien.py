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
L'annulation est tenue par gdl_menuiserie.suivre_courbes : un générateur n'ouvre pas de pas et ne coupe pas l'enregistrement.
et spec_lien(values) -> spec ; au besoin apres_lien(doc), appelé une fois tous les objets refaits. À la pose, appeler lier(doc, attr, curve_id), puis
poser(doc, idx, xf, attr) au lieu de AddInstanceObject (ou noter(doc, id) après).

Copies (separer_copies). La copie d'un objet garde les textes de l'original, donc son lien. Seul l'original suit la courbe ; l'objet déplacé seul est
toujours l'original, et revient sur sa courbe. Une copie faite avec sa courbe suit la courbe copiée ; sans elle, elle ne suit plus rien.
Un module qui range autre chose par objet a separer_copie(doc, obj, mouvement, courbe) -> bool, appelé après (courbe None : plus de lien ; False : le
générateur ne sait pas suivre cette copie, elle est détachée).

Rhino ignore la casse des clés de texte : « Curiosity Courbe » (banquette, corniche, pieds, cadre) et « Curiosity courbe » sont la même. Un objet qui
suit sa courbe a donc aussi une empreinte ; sans elle, il n'est ni modifié ni refait.

Python 2.7 (Rhino 7) et 3 (Rhino 8/9).
"""
from __future__ import division, print_function, absolute_import
import json, hashlib, importlib, re, time
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_core as core

CLE_COURBE = "Curiosity courbe"
CLE_EMPREINTE = "Curiosity courbe empreinte"
CLE_AUTRES = "Curiosity courbe autres"     # autres objets suivis (« ; ») : le sol d'un rideau
CLE_PLACE = "Curiosity courbe place"       # à qui est ce lien, où l'objet était posé, et la courbe d'alors (noter)
PERSONNE = "00000000-0000-0000-0000-000000000000"
SECTION = "Curiosity"
INDEX = "courbes_liees"        # doc.Strings : ids des courbes suivies (« ; »), lu par le plugin
MODIFIEES = "courbes_modifiees"  # doc.Strings : courbes à traiter, écrit par le plugin

# id de spec (GDL_ID) -> module du générateur (relire_courbe, spec_lien)
GENERATEURS = {
    "GDL_Escalier": "escalier",
    "GARDE-CORPS": "gdl_garde_corps",
    "CUISINE_PIECE": "gdl_cuisine",     # contre un mur ou en îlot : seul le plan de travail porte l'empreinte
    "FENETRE-COURBE": "gdl_fenetre_courbe",
    "PORTE": "gdl_porte",
    "COUSSIN": "gdl_coussin",           # sa forme de départ peut être une surface : il compare et refait lui-même
    "CURIOSITY-Rideau": "gdl_rideau_tissu",     # suit une surface et son sol, pas une courbe
    "TAPIS": "gdl_tapis",
    "VEGETATION": "gdl_vegetation",     # ces trois-là ont plusieurs supports, points et maillages compris (gdl_suivi)
    "CURIOSITY-Emprise": "gdl_disposer",
    "CURIOSITY-Parterre": "gdl_parterre",
    "BANQUETTE": "gdl_banquette",
    "MUR-RIDEAU": "gdl_mur_rideau",     # en plusieurs pièces, reconnues à MARQUE_MUR (identifiant) ; il s'occupe lui-même de ses murs
    "MOULURE": "gdl_moulure", "CORNICHE": "gdl_corniches", "PIEDS": "gdl_pieds", "CADRE": "gdl_cadre", "TOUR": "gdl_tour",     # par gdl_suivi_courbe
}
MARQUE_MUR = "Curiosity Mur-rideau"
# ceux-là reconnaissent eux-mêmes leurs copies : plusieurs supports (gdl_suivi), plusieurs pièces (gdl_mur_rideau.separer), un trou (gdl_fenetre_courbe)
COPIES_A_PART = ("FENETRE-COURBE", "PORTE", "VEGETATION", "CURIOSITY-Emprise", "CURIOSITY-Parterre", "MUR-RIDEAU")


class Refus(Exception):
    """L'objet ne peut pas être construit sur cette courbe (message en français, avec la cause)."""


def _module(spec_id):
    nom = GENERATEURS.get(spec_id)
    return importlib.import_module(nom) if nom else None


def identifiant(obj):
    """Générateur d'un objet : son GDL_ID, sauf pour une pièce de mur-rideau, qui porte celui de son composant, ou rien."""
    a = obj.Attributes
    return "MUR-RIDEAU" if a.GetUserString(MARQUE_MUR) else a.GetUserString(core.USER_ID)


def _suivable(g):
    return isinstance(g, (rg.Curve, rg.Surface, rg.Brep))      # une extrusion est une surface


def _empreinte_objet(g):
    """Empreinte d'une surface, d'un volume ou de tout autre objet : sommets, points des arêtes et des faces, boîte."""
    parts, pt = [type(g).__name__], lambda p: parts.append("%.5f,%.5f,%.5f" % (p.X, p.Y, p.Z))
    bb = g.GetBoundingBox(True)
    pt(bb.Min)
    pt(bb.Max)
    b = g if isinstance(g, rg.Brep) else g.ToBrep() if isinstance(g, rg.Surface) else None
    if b is not None:
        for v in b.Vertices:
            pt(v.Location)
        for e in b.Edges:
            for i in range(9):
                pt(e.PointAt(e.Domain.ParameterAt(i / 8.0)))
        for f in b.Faces:
            parts.append(str(f.OrientationIsReversed))
            for i in range(5):
                for j in range(5):
                    pt(f.PointAt(f.Domain(0).ParameterAt(i / 4.0), f.Domain(1).ParameterAt(j / 4.0)))
    elif isinstance(g, rg.Mesh):
        for i in range(0, g.Vertices.Count, max(1, g.Vertices.Count // 500)):
            pt(g.Vertices[i])
    return hashlib.md5(";".join(parts).encode("utf-8")).hexdigest()


def _empreinte_liens(doc, crv, autres):
    """Empreinte de l'objet suivi et des autres (un objet effacé compte aussi)."""
    t = empreinte(crv)
    for i in autres:
        o = doc.Objects.FindId(_guid(i)) if _guid(i) is not None else None
        t += "+" + (empreinte(o.Geometry) if o is not None and not o.IsDeleted else "absent")
    return t


def _autres(attr):
    return [i for i in (attr.GetUserString(CLE_AUTRES) or "").split(";") if i]


def empreinte(crv):
    """Empreinte de la géométrie de la courbe (degré, points de contrôle, nœuds), au micron près ; ou d'une surface."""
    if not isinstance(crv, rg.Curve):
        return _empreinte_objet(crv)
    n = crv.ToNurbsCurve()
    parts = [str(n.Degree), str(int(n.IsRational))]
    for i in range(n.Points.Count):
        p = n.Points[i]
        parts.append("%.6f,%.6f,%.6f,%.6f" % (p.Location.X, p.Location.Y, p.Location.Z, p.Weight))
    parts.append(",".join("%.6f" % n.Knots[i] for i in range(n.Knots.Count)))
    return hashlib.md5(";".join(parts).encode("utf-8")).hexdigest()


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
    import scriptcontext as sc
    import gdl_menuiserie
    if sc.sticky.get(gdl_menuiserie.VEILLE) is None:
        gdl_menuiserie.veiller()               # elle voit les copies au moment où on les fait


def lier(doc, attr, curve_id, autres=(), face=None):
    """À la pose : écrit sur les attributs de l'objet le lien vers sa courbe ou sa surface (et l'ajoute à l'index). autres : objets suivis en plus ;
    face : la face suivie d'un volume, le lien s'écrit alors « identifiant|face »."""
    obj = doc.Objects.FindId(curve_id)
    crv = obj.Geometry if obj is not None else None
    if not _suivable(crv):
        return False
    autres = [str(i) for i in autres]
    attr.SetUserString(CLE_COURBE, str(curve_id) + ("" if face is None else "|%d" % face))
    attr.SetUserString(CLE_AUTRES, ";".join(autres) or None)
    attr.SetUserString(CLE_EMPREINTE, _empreinte_liens(doc, crv, autres))
    for i in [curve_id] + autres:
        _indexer(doc, i)
    return True


def _points(g):
    """(nombre, points repris) d'une courbe ou d'un objet suivi : de quoi reconnaître sa copie, déplacée ou tournée."""
    if isinstance(g, rg.Curve):
        n = g.ToNurbsCurve()
        P = [n.Points[i].Location for i in range(n.Points.Count)]
    elif isinstance(g, rg.Mesh):
        P = [rg.Point3d(g.Vertices[i]) for i in range(g.Vertices.Count)]
    else:
        b = g if isinstance(g, rg.Brep) else g.ToBrep() if isinstance(g, rg.Surface) else None
        P = [v.Location for v in b.Vertices] if b is not None else list(g.GetBoundingBox(True).GetCorners())
    n = len(P)
    return n, [P[i] for i in sorted(set(int(j * (n - 1) / 15.0) for j in range(16)))] if n else []


def _forme(doc, ident):
    o = doc.Objects.FindId(_guid(ident)) if _guid(ident) is not None else None
    return _points(o.Geometry) if o is not None and not o.IsDeleted else None


def _place(obj):
    try:
        return json.loads(obj.Attributes.GetUserString(CLE_PLACE) or "null")
    except ValueError:
        return None


def noter(doc, oid):
    """L'objet vient d'être posé ou refait : son identifiant, sa place et la forme de ce qu'il suit. Une copie n'est pas prise pour l'original."""
    obj = doc.Objects.FindId(oid)
    if obj is None or not obj.Attributes.GetUserString(CLE_EMPREINTE) or not _copies_ici(obj):
        return oid
    a, avant = obj.Attributes.Duplicate(), _place(obj)
    ident = str(oid)
    if avant and avant["id"] != ident:
        o = doc.Objects.FindId(_guid(avant["id"]))
        if o is not None and not o.IsDeleted and (_place(o) or {}).get("id") == avant["id"]:
            ident = avant["id"]
    formes = []
    for i in [(a.GetUserString(CLE_COURBE) or "").partition("|")[0]] + _autres(a):
        f = _forme(doc, i)
        formes.append(f and [f[0], [[round(p.X, 6), round(p.Y, 6), round(p.Z, 6)] for p in f[1]]])
    a.SetUserString(CLE_PLACE, json.dumps({"id": ident, "xf": [obj.InstanceXform[i, j] for i in range(4) for j in range(4)], "formes": formes}))
    doc.Objects.ModifyAttributes(obj.Id, a, True)
    return oid


def poser(doc, idx, xf, attr):
    """Pose un objet lié (attr passé par lier) et note sa place. Rend son identifiant."""
    return noter(doc, doc.Objects.AddInstanceObject(idx, xf, attr))


def renoter(doc, ancien, nouveau):
    """« nouveau » remplace « ancien » dans le dessin (options validées) : le lien passe à lui."""
    o = doc.Objects.FindId(nouveau)
    p = _place(o) if o is not None else None
    if o is not None:
        import gdl_suivi
        if (o.Attributes.GetUserString(gdl_suivi.CLE_SIGNE) or "") == str(ancien):
            gdl_suivi.signer(doc, nouveau)
    if p and p["id"] == str(ancien):
        a = o.Attributes.Duplicate()
        a.SetUserString(CLE_PLACE, json.dumps(dict(p, id=str(nouveau))))
        doc.Objects.ModifyAttributes(nouveau, a, True)
    if str(ancien).lower() in [i.lower() for i in _index(doc)]:
        import gdl_coussin
        gdl_coussin.support_remplace(doc, ancien, nouveau)


# ----------------------------------------------------------------------------
# Copies
# ----------------------------------------------------------------------------
def _copies_ici(obj):
    i = identifiant(obj)
    return i in GENERATEURS and i not in COPIES_A_PART


def copie_possible(obj, ident=None):
    """Rapide, pour la veille : un objet lié qui n'est pas celui que son lien nomme."""
    a = obj.Attributes
    if not a.GetUserString(CLE_EMPREINTE) or not _copies_ici(obj):
        return False
    return (_place(obj) or {}).get("id") != str(ident or obj.Id)


def _xf(L):
    t = rg.Transform.Identity
    for i in range(16):
        t[i // 4, i % 4] = L[i]
    return t


def _pareil(a, b, eps):
    return all(abs(a[i, j] - b[i, j]) < (eps if j == 3 else 1e-5) for i in range(3) for j in range(4))


def _copies(doc):
    """[(copie, original ou None)]"""
    groupes, eps = {}, 0.001 * core.unit_factor(doc)
    for o, lien in objets_lies(doc):
        a = o.Attributes
        if not a.GetUserString(CLE_EMPREINTE) or not _copies_ici(o):
            continue
        p = _place(o)
        cle = p["id"] if p else (lien, a.GetUserString(core.USER_ID), a.GetUserString(core.USER_PARAMS), a.GetUserString(CLE_EMPREINTE))
        groupes.setdefault(cle, []).append((o, p))
    out = []
    for L in groupes.values():
        if L[0][1]:
            siens = [o for o, p in L if p["id"] == str(o.Id)]
            siens += [o for o, p in L if p["id"] != str(o.Id) and _pareil(_xf(p["xf"]), o.InstanceXform, eps)]
            out += [(o, siens[0] if siens else None) for o, _p in L if o not in siens]
        elif len(L) > 1:                       # posés avant la 0.5.4, sans place notée : l'original est le plus près de la courbe
            c = doc.Objects.FindId(_guid(L[0][0].Attributes.GetUserString(CLE_COURBE).partition("|")[0]))
            if c is None or c.IsDeleted:
                continue
            m = c.Geometry.GetBoundingBox(True).Center
            L = sorted([o for o, _p in L], key=lambda o: o.Geometry.GetBoundingBox(True).Center.DistanceTo(m))
            out += [(o, L[0]) for o in L[1:] if not _pareil(L[0].InstanceXform, o.InstanceXform, eps)]
    return out


def _jumelle(doc, forme, mouvement, sauf):
    """L'objet du dessin qui est cette forme (nombre, points) déplacée de ce mouvement, s'il n'y en a qu'un."""
    if not forme:
        return None
    n, P = forme[0], [rg.Point3d(p) for p in forme[1]]
    for i in range(len(P)):
        q = P[i]
        q.Transform(mouvement)
        P[i] = q
    eps, trouves = 0.001 * core.unit_factor(doc), []
    es = rdo.ObjectEnumeratorSettings()
    es.HiddenObjects = es.LockedObjects = True
    es.ObjectTypeFilter = rdo.ObjectType.Curve | rdo.ObjectType.Surface | rdo.ObjectType.Brep | rdo.ObjectType.Extrusion | rdo.ObjectType.Mesh
    for o in doc.Objects.GetObjectList(es):
        if str(o.Id).lower() == sauf.lower():
            continue
        if not isinstance(o.Geometry, rg.Curve):                # les points de contrôle d'une courbe peuvent sortir de sa boîte
            b = o.Geometry.GetBoundingBox(False)
            b.Inflate(eps)
            if not b.Contains(P[0]):
                continue
        m, Q = _points(o.Geometry)
        if m == n and len(P) == len(Q) and all(p.DistanceTo(q) < eps for p, q in zip(P, Q)):
            trouves.append(o.Id)
    return trouves[0] if len(trouves) == 1 else None


def _courbe_copiee(doc, obj, original):
    """(mouvement, courbe, [autres objets suivis], à refaire ?) de cette copie, ou None : sa courbe n'a pas été copiée avec elle."""
    a, p, essais = obj.Attributes, _place(obj), []
    ids = [a.GetUserString(CLE_COURBE).partition("|")[0]] + _autres(a)
    if original is not None:                   # tout juste copiée : même mouvement que la courbe d'aujourd'hui
        essais.append((obj.InstanceXform * _inverse(original.InstanceXform), [_forme(doc, i) for i in ids]))
    if p:                                      # l'original ou sa courbe a changé depuis : la courbe telle qu'elle était
        essais.append((obj.InstanceXform * _inverse(_xf(p["xf"])), [f and (f[0], [rg.Point3d(*q) for q in f[1]]) for f in p["formes"]]))
    for rang, (m, formes) in enumerate(essais):
        c = _jumelle(doc, formes[0], m, ids[0])
        if c is None:
            continue
        autres = []
        for i, f in zip(ids[1:], formes[1:]):
            j = _jumelle(doc, f, m, i)
            if j is None and abs(m[2, 3]) > 0.001 * core.unit_factor(doc):
                return None                    # copié à un autre étage sans son sol : on ne sait pas sur quoi il tombe
            autres.append(str(j) if j is not None else i)
        src = doc.Objects.FindId(_guid(ids[0]))
        perime = original is not None and rang == 0 and src is not None and a.GetUserString(CLE_EMPREINTE) != _empreinte_liens(doc, src.Geometry, ids[1:])
        return m, c, autres, perime
    return None


def _changer_ids(a, paires):
    """Remplace ces identifiants dans tous les textes de l'objet, réglages compris (surface d'un rideau, ligne de foulée…)."""
    textes = a.GetUserStrings()
    for cle in list(textes.AllKeys):
        t = neuf = textes[cle]
        for vieux, nouveau in paires:
            neuf = re.sub(re.escape(vieux), str(nouveau), neuf, flags=re.I)
        if neuf != t:
            a.SetUserString(cle, neuf)


def _detacher(doc, obj, mouvement):
    a = obj.Attributes.Duplicate()
    ident = a.GetUserString(CLE_COURBE).partition("|")[0]
    for cle in (CLE_COURBE, CLE_EMPREINTE, CLE_AUTRES, CLE_PLACE):
        a.DeleteUserString(cle)
    for cle in list(a.GetUserStrings().AllKeys):
        if a.GetUserString(cle).partition("|")[0].lower() == ident.lower():
            a.DeleteUserString(cle)            # ligne de foulée d'un escalier, courbe d'un îlot
    _changer_ids(a, [(ident, PERSONNE)])
    doc.Objects.ModifyAttributes(obj.Id, a, True)
    mod = _module(doc.Objects.FindId(obj.Id).Attributes.GetUserString(core.USER_ID))     # ModifyAttributes vide « a » de ses textes
    if hasattr(mod, "separer_copie"):
        mod.separer_copie(doc, doc.Objects.FindId(obj.Id), mouvement, None)


def a_separer(doc):
    """[(copie, original ou None, courbe copiée ou None)] ; vide : rien à faire."""
    L = [(o, q, _courbe_copiee(doc, o, q)) for o, q in _copies(doc)]
    noms = [_place(o)["id"] for o, q, _r in L if q is None]
    # sans original et seul de son nom : c'est lui, déplacé puis refait sous un autre identifiant ; il garde son lien
    return [(o, q, r) for o, q, r in L if r is not None or q is not None or noms.count(_place(o)["id"]) > 1]


def separer_copies(doc, bavard=True):
    """Donne à chaque copie la courbe copiée avec elle, ou la détache. Rend (suivent leur courbe, détachées)."""
    suivent = seules = 0
    for obj, original, r in a_separer(doc):
        a = obj.Attributes.Duplicate()
        lien = a.GetUserString(CLE_COURBE)
        m = r[0] if r else rg.Transform.Identity if original is None else obj.InstanceXform * _inverse(original.InstanceXform)
        if r is not None:
            m, c, autres, perime = r
            vieux = [lien.partition("|")[0]] + _autres(a)
            _changer_ids(a, [(v, n) for v, n in zip(vieux, [str(c)] + autres) if v.lower() != n.lower()])
            lier(doc, a, c, autres, face(obj))
            if perime:
                a.SetUserString(CLE_EMPREINTE, "a refaire")
            a.DeleteUserString(CLE_PLACE)
            doc.Objects.ModifyAttributes(obj.Id, a, True)
            mod = _module(doc.Objects.FindId(obj.Id).Attributes.GetUserString(core.USER_ID))     # ModifyAttributes vide « a » de ses textes
            if not hasattr(mod, "separer_copie") or mod.separer_copie(doc, doc.Objects.FindId(obj.Id), m, c):
                noter(doc, obj.Id)
                suivent += 1
                continue
        _detacher(doc, doc.Objects.FindId(obj.Id), m)
        seules += 1
    if bavard and suivent:
        print("Curiosity : %d copie(s) avec leur courbe, chacune suit la sienne." % suivent)
    if bavard and seules:
        print("Curiosity : %d copie(s) sans leur courbe, elles restent où elles sont et ne suivent plus rien." % seules)
    return suivent, seules


def objets_lies(doc, curve_ids=None):
    """[(objet, id de courbe)] des objets liés (à ces courbes si curve_ids est donné)."""
    voulus = set(str(i).lower() for i in curve_ids) if curve_ids else None
    out = []
    es = rdo.ObjectEnumeratorSettings()
    es.HiddenObjects = True    # sinon un objet caché ou verrouillé n'est jamais régénéré
    es.LockedObjects = True
    for o in doc.Objects.GetObjectList(es):
        lien = o.Attributes.GetUserString(CLE_COURBE)
        if lien and (voulus is None or lien.partition("|")[0].lower() in voulus or any(i.lower() in voulus for i in _autres(o.Attributes))):
            out.append((o, lien))
    return out


def etat(doc, obj, lien):
    """« ok », « modifiée », « supprimée » (courbe introuvable) ou « inconnu » (générateur non branché)."""
    if _module(identifiant(obj)) is None:
        return "inconnu", None
    if not obj.Attributes.GetUserString(CLE_EMPREINTE):
        return "inconnu", None             # posé avant le lien (même clé que « Curiosity Courbe »), ou meuble d'une cuisine : son plan suit pour lui
    g = _guid(lien.partition("|")[0])
    c = doc.Objects.FindId(g) if g is not None else None
    if c is None or not _suivable(c.Geometry):
        return "supprimée", None
    if obj.Attributes.GetUserString(CLE_EMPREINTE) == _empreinte_liens(doc, c.Geometry, _autres(obj.Attributes)):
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
        neuf = doc.Objects.AddInstanceObject(idx, xf, attr)
        doc.Objects.Delete(obj, True)
        renoter(doc, obj.Id, neuf)
        return noter(doc, neuf)
    delta = xf * _inverse(obj.InstanceXform)
    if not delta.IsIdentity:
        doc.Objects.Transform(obj.Id, delta, True)
    doc.Objects.ModifyAttributes(obj.Id, attr, True)
    return noter(doc, obj.Id)


def _inverse(xf):
    ok, inv = xf.TryGetInverse()
    return inv if ok else rg.Transform.Identity


def regenerer(doc, obj, crv):
    """Recalcule l'objet d'après sa courbe. Renvoie (True, id) ou (False, message)."""
    spec_id = identifiant(obj)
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
    attr.SetUserString(CLE_EMPREINTE, _empreinte_liens(doc, crv, _autres(attr)))
    idef = obj.InstanceDefinition
    refs = idef.GetReferences(0)
    propre = idef.Name.startswith(spec["id"] + " ") and (refs is None or len(refs) <= 1)
    if propre:   # définition propre à l'objet (escalier) : géométrie remplacée sur place
        geoms, attrs = core.geometries(doc, spec, values)
        doc.InstanceDefinitions.ModifyGeometry(idef.Index, geoms, attrs)
        return True, _remplacer(doc, obj, idef.Index, xf, attr)
    idx, _n = core.ensure_definition(doc, spec, values)   # définition partagée par valeurs
    oid = _remplacer(doc, obj, idx, xf, attr)
    if spec.get("bloc_unique") and idef.Index != idx:      # maillage lourd : l'ancien bloc ne reste pas dans le fichier
        core.effacer_bloc(doc, idef, spec["id"])
    return True, oid


def mettre_a_jour(doc, curve_ids=None, bavard=True):
    """Régénère les objets liés dont la courbe a changé. Renvoie un résumé (dict)."""
    t0, suites = time.time(), set()
    res = {"ok": 0, "regeneres": 0, "refus": [], "orphelins": 0, "inconnus": 0}
    seuls = set()
    separer_copies(doc, bavard)
    for obj, lien in sorted(objets_lies(doc, curve_ids), key=lambda q: identifiant(q[0]) == "COUSSIN"):     # après le meuble qui les porte
        spec_id = identifiant(obj)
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
                if hasattr(_module(identifiant(obj)), "apres_lien"):
                    suites.add(GENERATEURS[identifiant(obj)])
            else:
                res["refus"].append(info)
                if bavard:
                    print("Curiosity : objet non régénéré, impossible : %s. Annulez (Ctrl+Z) ou corrigez la courbe." % info.rstrip("."))
    import gdl_coussin
    r = gdl_coussin.suivre_supports(doc, bavard)
    res["regeneres"] += r["regeneres"]
    res["refus"] += r["refus"]
    for nom in sorted(suites):
        importlib.import_module(nom).apres_lien(doc)
    res["secondes"] = round(time.time() - t0, 3)
    if bavard and (res["regeneres"] or res["orphelins"]):
        print("Curiosity : %d objet(s) régénéré(s) d'après leur courbe%s (%.2f s)." % (
            res["regeneres"], (", %d dont la courbe a été supprimée" % res["orphelins"]) if res["orphelins"] else "",
            res["secondes"]))
    doc.Views.Redraw()
    return res
