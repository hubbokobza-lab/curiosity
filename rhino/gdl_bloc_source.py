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
Plus court, pour un objet dont la définition est partagée par réglages (garde-corps, moulure) :
    blocs_sources(values) -> {rôle: "bloc:Nom"}   à la place de ROLES_BLOCS, et dans la fiche sous la clé
"blocs_sources" : gdl_core écrit alors le relevé et met les empreintes dans le nom de la définition (sans
quoi un bloc retouché, à réglages égaux, reprendrait l'ancienne). refaire_blocs appelle reposer().
Objet fait de plusieurs pièces (mur-rideau) : une entrée dans MARQUES, et dans le module
    reglages_blocs(obj) -> réglages ; il n'est compté et refait qu'une fois.
MASCULIN = True dans le module accorde les phrases.

Les fonctions somme, comparer et phrase n'ont pas besoin de Rhino (tools/test_bloc_source.py).
Python 2.7 (Rhino 7) et 3 (Rhino 8/9).
"""
from __future__ import division, print_function, absolute_import
import json, hashlib, importlib, sys

CLE = "Curiosity blocs"
PREFIXE = "bloc:"
INCHANGE, MODIFIE, DISPARU, INCONNU = u"inchangé", u"modifié", u"disparu", u"inconnu"

# id de spec (GDL_ID) -> module du générateur (ROLES_BLOCS, refaire_blocs)
GENERATEURS = {
    "BANQUETTE": "gdl_banquette",
    "GARDE-CORPS": "gdl_garde_corps",
    "MOULURE": "gdl_moulure",
    "PIEDS": "gdl_pieds",
    "PORTE": "gdl_porte",
}
# objet fait de plusieurs pièces : texte utilisateur qui porte son identifiant, commun à ses pièces -> module
MARQUES = {
    "Curiosity Mur-rideau": "gdl_mur_rideau",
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


def phrase(nom, etats, sources, libelles=None, masculin=False):
    """Ce qu'on dit d'un objet : nom (« Banquette »), ses états et ses sources par rôle."""
    lib = libelles or {}
    e, elle = (u"", u"il") if masculin else (u"e", u"elle")
    dit = lambda role: u"« %s » (%s)" % (nom_de((sources.get(role) or {}).get("source")), lib.get(role, role))
    if not etats:
        return u"%s : aucun bloc du dessin, rien à mettre à jour." % nom
    partis = [dit(r) for r in sorted(etats) if etats[r] == DISPARU]
    if partis:
        return (u"%s : le bloc %s n'existe plus dans le fichier ; %s est laissé%s tel%s quel%s. Le redessiner "
                u"sous le même nom, ou en choisir un autre dans ses options."
                % (nom, ", ".join(partis), elle, e, u"" if masculin else u"le", u"" if masculin else u"le"))
    changes = [dit(r) for r in sorted(etats) if etats[r] == MODIFIE]
    if changes:
        return u"%s : refait%s depuis le bloc %s." % (nom, e, ", ".join(changes))
    if INCONNU in etats.values():
        return u"%s : posé%s avant le suivi des blocs, refait%s par précaution." % (nom, e, e)
    return u"%s : rien n'a changé, ses blocs sont les mêmes qu'à la pose." % nom


def texte(releve_):
    # IronPython (Rhino 7) : json.dumps échoue sur un nom de bloc accentué avec ensure_ascii=True (voir gdl_core)
    return json.dumps(releve_ or {}, sort_keys=True, ensure_ascii=sys.platform != "cli")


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
        out.append((type(g).__name__, nombres, (int(c.R), int(c.G), int(c.B)), extra))     # IronPython : json refuse un System.Byte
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
    return releve_sources(doc, dict((role, values.get(role)) for role in roles))


def releve_sources(doc, sources):
    """Le même relevé, depuis {rôle: source}. Une source qui n'est pas un bloc du dessin est ignorée."""
    out = {}
    for role, src in sources.items():
        src = src or ""
        if src[:len(PREFIXE)].lower() == PREFIXE:
            out[role] = {"source": src, "empreinte": empreinte(doc, src)}
    return out


def cle_empreintes(doc, sources):
    """Ce que les blocs sources ajoutent au nom d'une définition ; "" sans bloc du dessin (nom inchangé)."""
    r = releve_sources(doc, sources)
    return "|" + ";".join("%s=%s" % (k, r[k]["empreinte"]) for k in sorted(r)) if r else ""


def _marque(obj):
    """(texte utilisateur, identifiant) d'une pièce d'objet composé, ou None."""
    for cle in MARQUES:
        v = obj.Attributes.GetUserString(cle)
        if v:
            return cle, v
    return None


def _generateur(obj):
    import gdl_core as core
    nom = GENERATEURS.get(obj.Attributes.GetUserString(core.USER_ID) or "")
    if not nom:
        m = _marque(obj)
        nom = MARQUES[m[0]] if m else None
    return importlib.import_module(nom) if nom else None


def reposer(doc, obj, spec, values):
    """Objet refait avec les mêmes réglages, à la même place et si possible sous le même identifiant, dans une définition
    neuve ; l'ancienne et ses copies cintrées sont retirées si plus rien ne s'en sert. Rend (id ou None, raison)."""
    import Rhino.DocObjects as rdo
    import gdl_core as core
    import gdl_lien
    ancien = obj.InstanceDefinition
    copies = dict((o.InstanceDefinition.Id, o.InstanceDefinition) for o in ancien.GetObjects() or []
                  if isinstance(o, rdo.InstanceObject) and u" cintré " in o.InstanceDefinition.Name)
    idx, _nom = core.ensure_definition(doc, spec, values)
    if idx < 0:
        return None, u"rien à poser avec ses blocs actuels"
    attr = obj.Attributes.Duplicate()
    core._tag(attr, spec, values)
    attr.SetUserString("GDL_POIGNEES", None)     # positions périmées
    oid = gdl_lien._remplacer(doc, obj, idx, obj.InstanceXform, attr)
    if ancien.Index != idx and core.effacer_bloc(doc, ancien, spec["id"]):
        for d in copies.values():
            core.effacer_bloc(doc, d)
    return oid, ""


def _roles_utiles(mod, values):
    f = getattr(mod, "roles_blocs_utiles", None)
    return list(f(values)) if f else list(mod.ROLES_BLOCS)


def etat(doc, obj):
    """({rôle: état}, relevé actuel) d'un objet posé ; ({}, {}) s'il n'est pas d'un générateur à blocs."""
    import gdl_core as core
    mod = _generateur(obj)
    if mod is None:
        return {}, {}
    lire = getattr(mod, "reglages_blocs", None)
    values = lire(obj) if lire else lu(obj.Attributes.GetUserString(core.USER_PARAMS))
    f = getattr(mod, "blocs_sources", None)
    actuel = releve_sources(doc, f(values)) if f else releve(doc, values, _roles_utiles(mod, values))
    return comparer(lu(obj.Attributes.GetUserString(CLE)), actuel), actuel


def mettre_a_jour(doc, ids=None, bavard=True):
    """Refait, avec leurs réglages, les objets dont un bloc source n'est plus celui de la pose.
    ids : identifiants d'objets posés (None : tous ceux du document). Rien n'est touché si un bloc
    source a disparu. Rend {"refaits": [ids], "a_jour": n, "disparus": n, "refus": n, "phrases": [...],
    "phrase": tout en une ligne}."""
    vus = set()                           # objets faits de plusieurs pièces, déjà traités
    voulu = set(str(i).lower() for i in ids) if ids is not None else None
    res = {"refaits": [], "a_jour": 0, "disparus": 0, "refus": 0, "phrases": []}
    for o in list(doc.Objects):
        if voulu is not None and str(o.Id).lower() not in voulu:
            continue
        mod = _generateur(o)
        if mod is None:
            continue
        marque = _marque(o)
        if marque is not None:
            if marque in vus:
                continue
            vus.add(marque)
        etats, actuel = etat(doc, o)
        if not etats and voulu is None:
            continue                      # objet sans bloc du dessin : on n'en parle pas dans un passage général
        nom = getattr(mod, "NOM_OBJET", u"Objet")
        dire = phrase(nom, etats, actuel, getattr(mod, "LIBELLES_ROLES", None), getattr(mod, "MASCULIN", False))
        faire = a_refaire(etats) if etats else False
        if faire is None:
            res["disparus"] += 1
        elif not faire:
            res["a_jour"] += 1
        else:
            oid, message = mod.refaire_blocs(doc, o)
            if oid is None:
                res["refus"] += 1
                dire = u"%s : non refait%s (%s)." % (nom, u"" if getattr(mod, "MASCULIN", False) else u"e", message)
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
