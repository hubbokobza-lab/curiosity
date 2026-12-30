# -*- coding: utf-8 -*-
"""
Blocs sources d'un objet généré : empreinte et mise à jour (socle commun des générateurs).

Un générateur qui dessine avec des blocs du dessin (banquette : motif courant, angle, début, fin)
garde sur l'objet posé, dans le texte utilisateur CLE, l'empreinte de chaque bloc source au moment
de la pose : {rôle: {"source": "bloc:Nom", "empreinte": "…"}}. L'empreinte est une somme de contrôle
de la géométrie du bloc (types, points, couleurs, blocs imbriqués), pas seulement sa boîte : un bloc
retouché sans changer de taille est vu comme modifié.

    empreinte(doc, source)             -> texte, "" si le bloc n'existe pas
    releve(doc, values, roles)         -> ce qu'on écrit sur l'objet (dict)
    etat(doc, obj)                     -> {rôle: "inchangé" | "modifié" | "disparu" | "inconnu"}
    mettre_a_jour(doc, ids=None)       -> refait les objets dont un bloc source a changé

Pour brancher un générateur : une entrée dans GENERATEURS (GDL_ID -> module), dans son module
    ROLES_BLOCS                        les rôles qui portent une source « bloc:Nom »
    refaire_blocs(doc, obj) -> (identifiant ou None, message)   refait l'objet avec ses réglages
et dans son spec : "texte_utilisateur" qui écrit CLE = texte(releve(doc, values, ROLES_BLOCS)).

Les fonctions somme, comparer et phrase n'ont pas besoin de Rhino (tools/test_bloc_source.py).
Python 2.7 (Rhino 7) et 3 (Rhino 8/9).
"""
from __future__ import division, print_function, absolute_import
import json, hashlib, importlib

CLE = "Curiosity blocs"
PREFIXE = "bloc:"
INCHANGE, MODIFIE, DISPARU, INCONNU = u"inchangé", u"modifié", u"disparu", u"inconnu"

# id de spec (GDL_ID) -> module du générateur (ROLES_BLOCS, refaire_blocs)
GENERATEURS = {
    "BANQUETTE": "gdl_banquette",
}


# ----------------------------------------------------------------------------
# Sans Rhino
# ----------------------------------------------------------------------------
def _arrondi(x):
    r = round(float(x), 5)
    return 0.0 if r == 0 else r      # pas de « -0.0 »


def somme(elements):
    """Empreinte d'une liste d'éléments décrits par (type, [nombres], couleur, texte) : « n|boîte|somme ».
    L'ordre des éléments ne compte pas ; les nombres sont arrondis au centième de millimètre."""
    lignes = []
    mini, maxi = None, None
    for genre, nombres, couleur, texte in elements:
        nb = [_arrondi(x) for x in nombres]
        lignes.append(json.dumps([genre, nb, list(couleur or ()), texte or ""], sort_keys=True))
        for k in range(0, len(nb) - len(nb) % 3, 3):
            p = nb[k:k + 3]
            mini = p if mini is None else [min(a, b) for a, b in zip(mini, p)]
            maxi = p if maxi is None else [max(a, b) for a, b in zip(maxi, p)]
    lignes.sort()
    h = hashlib.sha1("\n".join(lignes).encode("utf-8")).hexdigest()[:16]
    boite = ",".join("%.4f" % x for x in (mini or [0, 0, 0]) + (maxi or [0, 0, 0]))
    return "%d|%s|%s" % (len(lignes), boite, h)


def comparer(ancien, actuel):
    """ancien : {rôle: {"source", "empreinte"}} relevé à la pose ; actuel : le même relevé aujourd'hui
    (empreinte "" : bloc absent du fichier). Rend {rôle: état} pour les rôles de l'objet."""
    out = {}
    for role, a in (actuel or {}).items():
        if not a.get("empreinte"):
            out[role] = DISPARU
            continue
        v = (ancien or {}).get(role)
        if not v or not v.get("empreinte") or v.get("source") != a.get("source"):
            out[role] = INCONNU
        else:
            out[role] = INCHANGE if v["empreinte"] == a["empreinte"] else MODIFIE
    return out


def a_refaire(etats):
    """True s'il faut refaire l'objet ; None si un bloc source a disparu (on ne touche à rien)."""
    if DISPARU in etats.values():
        return None
    return MODIFIE in etats.values() or INCONNU in etats.values()


def nom_de(source):
    s = source or ""
    return s[len(PREFIXE):] if s[:len(PREFIXE)].lower() == PREFIXE else s


def phrase(nom, etats, sources, libelles=None):
    """Ce qu'on dit d'un objet : nom (« Banquette »), ses états et ses sources par rôle."""
    lib = libelles or {}
    dit = lambda role: u"« %s » (%s)" % (nom_de((sources.get(role) or {}).get("source")), lib.get(role, role))
    if not etats:
        return u"%s : aucun bloc du dessin, rien à mettre à jour." % nom
    partis = [dit(r) for r in sorted(etats) if etats[r] == DISPARU]
    if partis:
        return (u"%s : le bloc %s n'existe plus dans le fichier ; elle est laissée telle quelle. Le redessiner "
                u"sous le même nom, ou en choisir un autre dans ses options." % (nom, ", ".join(partis)))
    changes = [dit(r) for r in sorted(etats) if etats[r] == MODIFIE]
    if changes:
        return u"%s : refaite depuis le bloc %s." % (nom, ", ".join(changes))
    if INCONNU in etats.values():
        return u"%s : posée avant le suivi des blocs, refaite par précaution." % nom
    return u"%s : rien n'a changé, ses blocs sont les mêmes qu'à la pose." % nom


def texte(releve_):
    return json.dumps(releve_ or {}, sort_keys=True)


def lu(texte_):
    try:
        d = json.loads(texte_ or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


# ----------------------------------------------------------------------------
# Avec Rhino
# ----------------------------------------------------------------------------
def _elements(doc, defn, xf=None, pile=()):
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    out = []
    for o in defn.GetObjects() or []:
        g = o.Geometry
        if isinstance(o, rdo.InstanceObject):
            d2 = o.InstanceDefinition
            x2 = o.InstanceXform if xf is None else rg.Transform.Multiply(xf, o.InstanceXform)
            if d2 is not None and d2.Id not in pile:      # bloc imbriqué : son contenu, à sa place
                out += _elements(doc, d2, x2, pile + (defn.Id,))
            continue
        if xf is not None:
            g = g.Duplicate()
            g.Transform(xf)
        pts = []
        if isinstance(g, rg.Extrusion):
            g = g.ToBrep()
        if isinstance(g, rg.Brep):
            pts = [v.Location for v in g.Vertices]
            for e in g.Edges:                              # une arête courbe se voit par son milieu
                pts.append(e.PointAt(e.Domain.Mid))
            extra = "%d faces" % g.Faces.Count
        elif isinstance(g, rg.Mesh):
            pts = [rg.Point3d(v) for v in g.Vertices]
            extra = "%d faces" % g.Faces.Count
        elif isinstance(g, rg.Curve):
            n = g.ToNurbsCurve()
            pts = [p.Location for p in n.Points] if n is not None else []
            extra = "fermee" if g.IsClosed else "ouverte"
        elif isinstance(g, rg.Point):
            pts, extra = [g.Location], ""
        else:
            extra = ""
        bb = g.GetBoundingBox(True)
        nombres = []
        for p in pts + [bb.Min, bb.Max]:
            nombres += [p.X, p.Y, p.Z]
        c = o.Attributes.DrawColor(doc)
        out.append((type(g).__name__, nombres, (c.R, c.G, c.B), extra))
    return out


def definition(doc, source):
    nom = nom_de(source)
    if not nom or (source or "")[:len(PREFIXE)].lower() != PREFIXE:
        return None
    d = doc.InstanceDefinitions.Find(nom)
    return None if d is None or d.IsDeleted else d


def empreinte(doc, source):
    """Empreinte du bloc « bloc:Nom » tel qu'il est dans le fichier ; "" s'il n'existe pas."""
    d = definition(doc, source)
    return "" if d is None else somme(_elements(doc, d))


def releve(doc, values, roles):
    """{rôle: {"source", "empreinte"}} pour les rôles qui désignent un bloc du dessin."""
    out = {}
    for role in roles:
        src = values.get(role) or ""
        if src[:len(PREFIXE)].lower() == PREFIXE:
            out[role] = {"source": src, "empreinte": empreinte(doc, src)}
    return out


def _generateur(obj):
    import gdl_core as core
    nom = GENERATEURS.get(obj.Attributes.GetUserString(core.USER_ID) or "")
    return importlib.import_module(nom) if nom else None


def _roles_utiles(mod, values):
    f = getattr(mod, "roles_blocs_utiles", None)
    return list(f(values)) if f else list(mod.ROLES_BLOCS)


def etat(doc, obj):
    """({rôle: état}, relevé actuel) d'un objet posé ; ({}, {}) s'il n'est pas d'un générateur à blocs."""
    import gdl_core as core
    mod = _generateur(obj)
    if mod is None:
        return {}, {}
    values = lu(obj.Attributes.GetUserString(core.USER_PARAMS))
    actuel = releve(doc, values, _roles_utiles(mod, values))
    return comparer(lu(obj.Attributes.GetUserString(CLE)), actuel), actuel


def mettre_a_jour(doc, ids=None, bavard=True):
    """Refait, avec leurs réglages, les objets dont un bloc source n'est plus celui de la pose.
    ids : identifiants d'objets posés (None : tous ceux du document). Rien n'est touché si un bloc
    source a disparu. Rend {"refaits": [ids], "a_jour": n, "disparus": n, "refus": n, "phrases": [...],
    "phrase": tout en une ligne}."""
    import Rhino.DocObjects as rdo
    import gdl_core as core
    voulu = set(str(i).lower() for i in ids) if ids is not None else None
    res = {"refaits": [], "a_jour": 0, "disparus": 0, "refus": 0, "phrases": []}
    for o in list(doc.Objects):
        if not isinstance(o, rdo.InstanceObject) or (voulu is not None and str(o.Id).lower() not in voulu):
            continue
        mod = _generateur(o)
        if mod is None:
            continue
        etats, actuel = etat(doc, o)
        if not etats and voulu is None:
            continue                      # objet sans bloc du dessin : on n'en parle pas dans un passage général
        nom = getattr(mod, "NOM_OBJET", u"Objet")
        dire = phrase(nom, etats, actuel, getattr(mod, "LIBELLES_ROLES", None))
        faire = a_refaire(etats) if etats else False
        if faire is None:
            res["disparus"] += 1
        elif not faire:
            res["a_jour"] += 1
        else:
            oid, message = mod.refaire_blocs(doc, o)
            if oid is None:
                res["refus"] += 1
                dire = u"%s : non refaite (%s)." % (nom, message)
            else:
                res["refaits"].append(oid)
        res["phrases"].append(dire)
    res["phrase"] = u" ".join(res["phrases"]) or u"Aucun objet fait de blocs du dessin."
    if bavard:
        for p in res["phrases"]:
            print(u"Curiosity : " + p)
    if res["refaits"]:
        doc.Views.Redraw()
    return res
