# -*- coding: utf-8 -*-
"""Tri du catalogue : pose tous les objets du périmètre dans le document ouvert, pour qu'Hubert
supprime ceux qui ne lui vont pas (tools/tri_relever.py relit ensuite ce qui reste).

À lancer dans Rhino (7 ou 9), par lots : chaque appel pose les N objets suivants et note où il
s'est arrêté dans un fichier d'état (JSON). Rien n'est supprimé.

- calque parent « Tri Curiosity », un sous-calque par catégorie ;
- un bloc Curiosity par objet (valeurs par défaut), posé sur le sol (point bas à z = 0),
  avec le texte utilisateur « curiosity_tri » = identifiant de l'objet ;
- une étiquette (point de texte) avec le nom, devant l'objet, groupée avec lui :
  supprimer l'objet d'un clic supprime aussi l'étiquette ;
- rangement : une bande par catégorie, de haut en bas ; dans une bande, des rangées de
  gauche à droite (longueur RANGEE), triées par famille puis par variante ;
- zone : à ECART à droite de tout ce que contient le document, en haut de son emprise.

Compatible IronPython 2.7 (pas de f-string, lectures en binaire).
"""
from __future__ import division, print_function, absolute_import
import io, json, os, unicodedata

TEXTE = "curiosity_tri"
TEXTE_ETIQUETTE = "curiosity_tri_etiquette"
TEXTE_TITRE = "curiosity_tri_titre"
PARENT = u"Tri Curiosity"
RANGEE = 24.0      # m : longueur d'une rangée
ECART_OBJ = 0.6    # m : entre deux objets d'une rangée
ECART_RANG = 1.0   # m : entre deux rangées (place de l'étiquette)
ECART_CAT = 3.0    # m : entre deux catégories
ECART = 50.0       # m : à droite du travail d'Hubert
EXCLUES = (u"Poly Haven",)   # modèles figés : 1,2 Go de .3dm texturés, hors de ce tri


def _nfc(s):
    return unicodedata.normalize("NFC", u"%s" % s)


def perimetre():
    """[(catégorie, famille, variante, nom, niveau, provenance)] dans l'ordre de pose."""
    import gdl_lib
    out = []
    F = gdl_lib.familles()
    for cat in sorted(F, key=lambda c: _nfc(c).lower()):
        for fam in sorted(F[cat], key=lambda f: _nfc(f).lower()):
            for var, nom, _d, niv, prov in F[cat][fam]:
                if prov in EXCLUES or nom.startswith(getattr(gdl_lib, "MAILLAGE", "\0")):
                    continue
                out.append((_nfc(cat), _nfc(fam), var, nom, niv, prov))
    return out


def _lire_json(chemin, defaut):
    if not os.path.exists(chemin):
        return defaut
    with io.open(chemin, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def _ecrire_json(chemin, obj):
    with io.open(chemin, "wb") as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8"))


def _calque(doc, nom, parent_id=None):
    import System
    import Rhino.DocObjects as rdo
    for l in doc.Layers:
        if l.IsDeleted or _nfc(l.Name) != _nfc(nom):
            continue
        if (parent_id is None and l.ParentLayerId == System.Guid.Empty) or l.ParentLayerId == parent_id:
            return l.Index
    l = rdo.Layer()
    l.Name = nom
    if parent_id is not None:
        l.ParentLayerId = parent_id
    return doc.Layers.Add(l)


def _zone(doc, k):
    """Coin haut gauche de la zone libre, en unités du document."""
    import Rhino.Geometry as rg
    bb = rg.BoundingBox.Empty
    for o in doc.Objects:
        if o.Attributes.GetUserString(TEXTE) or o.Attributes.GetUserString(TEXTE_ETIQUETTE) \
                or o.Attributes.GetUserString(TEXTE_TITRE):
            continue
        b = o.Geometry.GetBoundingBox(True)
        if b.IsValid:
            bb.Union(b)
    if not bb.IsValid:
        return 0.0, 0.0
    return bb.Max.X + ECART * k, bb.Max.Y


def _boite_def(doc, idx):
    import Rhino.Geometry as rg
    bb = rg.BoundingBox.Empty
    for o in doc.InstanceDefinitions[idx].GetObjects():
        b = o.Geometry.GetBoundingBox(True)
        if b.IsValid:
            bb.Union(b)
    return bb


def poser_lot(doc, etat_chemin, n=60, journal=None):
    """Pose les n objets suivants. Retourne l'état (dict) ; état['fini'] quand tout est posé."""
    import System
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import gdl_lib, gdl_core
    k = gdl_core.unit_factor(doc)
    etat = _lire_json(etat_chemin, None)
    if etat is None:
        x0, y0 = _zone(doc, k)
        etat = {"zone": [x0, y0], "unites_par_m": k, "i": 0, "cat": None,
                "x": x0, "y": y0, "haut_rangee": 0.0, "lignes": []}
    liste = perimetre()
    etat["total"] = len(liste)
    ip = _calque(doc, PARENT)
    parent = doc.Layers[ip].Id
    x0 = etat["zone"][0]
    fin = min(len(liste), etat["i"] + n)
    while etat["i"] < fin:
        cat, fam, var, nom, niv, prov = liste[etat["i"]]
        li = _calque(doc, cat, parent)
        if cat != etat["cat"]:
            # nouvelle bande : sous la précédente, titre à gauche
            if etat["cat"] is not None:
                etat["y"] -= etat["haut_rangee"] + ECART_RANG * k + ECART_CAT * k
            etat["x"], etat["haut_rangee"], etat["cat"] = x0, 0.0, cat
            a = rdo.ObjectAttributes()
            a.LayerIndex = ip
            a.SetUserString(TEXTE_TITRE, cat)
            t = rg.TextDot(cat, rg.Point3d(x0 - 2.0 * k, etat["y"], 0))
            t.FontHeight = 18
            doc.Objects.AddTextDot(t, a)
        ligne = {"identifiant": "", "nom": nom, "categorie": cat, "famille": fam,
                 "niveau": niv, "provenance": prov, "x": "", "y": "", "etat": ""}
        try:
            spec = gdl_lib.spec_for(nom)
            ligne["identifiant"] = spec["id"]
            vals = gdl_core.defaults_of(spec["tabs"], spec["general"])
            idx, _nm = gdl_core.ensure_definition(doc, spec, vals)
            bb = _boite_def(doc, idx) if idx >= 0 else rg.BoundingBox.Empty
        except Exception as ex:
            spec, idx, bb = None, -1, rg.BoundingBox.Empty
            ligne["etat"] = "erreur : %s" % ex
        if bb.IsValid:
            w, d = bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y
        else:
            w, d = 1.0 * k, 0.3 * k
        # rangée pleine : on passe à la suivante
        if etat["x"] > x0 and etat["x"] + w > x0 + RANGEE * k:
            etat["y"] -= etat["haut_rangee"] + ECART_RANG * k
            etat["x"], etat["haut_rangee"] = x0, 0.0
        cx, cy = etat["x"], etat["y"]
        ids = []
        a = rdo.ObjectAttributes()
        a.LayerIndex = li
        if bb.IsValid:
            gdl_core._tag(a, spec, vals)
            a.SetUserString(TEXTE, spec["id"])
            xf = rg.Transform.Translation(cx - bb.Min.X, cy - bb.Max.Y, -bb.Min.Z)
            oid = doc.Objects.AddInstanceObject(idx, xf, a)
            if oid != System.Guid.Empty:
                ids.append(oid)
            ligne["etat"] = ligne["etat"] or "posé"
        else:
            ligne["etat"] = ligne["etat"] or "aucune géométrie"
        # étiquette devant l'objet ; objet sans géométrie : l'étiquette seule porte l'identifiant
        e = rdo.ObjectAttributes()
        e.LayerIndex = li
        ident = (spec or {}).get("id", nom)
        if ids:
            e.SetUserString(TEXTE_ETIQUETTE, ident)
            texte = nom
        else:
            e.SetUserString(TEXTE, ident)
            texte = u"%s (%s)" % (nom, ligne["etat"])
        dot = rg.TextDot(texte, rg.Point3d(cx + min(w, 1.5 * k) / 2.0, cy - d - 0.35 * k, 0))
        dot.FontHeight = 11
        ids.append(doc.Objects.AddTextDot(dot, e))
        if len(ids) > 1:
            g = doc.Groups.Add()
            doc.Groups.AddToGroup(g, ids)
        ligne["x"] = round(cx / k, 2)
        ligne["y"] = round(cy / k, 2)
        etat["lignes"].append(ligne)
        etat["x"] = cx + max(w, 0.8 * k) + ECART_OBJ * k
        etat["haut_rangee"] = max(etat["haut_rangee"], d)
        etat["i"] += 1
        if journal is not None:
            journal.append((nom, ligne["etat"]))
    etat["fini"] = etat["i"] >= len(liste)
    _ecrire_json(etat_chemin, etat)
    doc.Views.Redraw()
    return etat


def ecrire_depart(etat, chemin):
    """travail/tri/depart.csv : identifiant ; nom ; catégorie ; position (m, depuis le coin de la zone)."""
    k = etat["unites_par_m"]
    zx, zy = etat["zone"][0] / k, etat["zone"][1] / k
    lignes = [u"identifiant;nom;categorie;famille;niveau;provenance;x_m;y_m;etat"]
    for l in etat["lignes"]:
        pos = (u"%.2f;%.2f" % (l["x"] - zx, l["y"] - zy)) if l["x"] != "" else u";"
        lignes.append(u";".join([l["identifiant"], l["nom"], l["categorie"], l["famille"],
                                 l["niveau"], l["provenance"]]) + u";" + pos + u";" + l["etat"])
    with io.open(chemin, "wb") as f:
        f.write((u"\n".join(lignes) + u"\n").encode("utf-8"))
