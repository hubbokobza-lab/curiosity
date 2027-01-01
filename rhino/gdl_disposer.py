# -*- coding: utf-8 -*-
"""Disposition dans une emprise : l'outil commun pour ne pas placer les objets un par un.

On trace une courbe fermée (ou on prend une surface plane), on la sélectionne, et Curiosity la remplit :
cadres au mur, vitrines dans une pièce (mode serré, voir gdl_emprise.serre), luminaires sur une trame,
végétation (mode semis, gdl_emprise.semis). Le résultat est UN objet Curiosity (un bloc) fait
d'instances de blocs : une définition par élément et par taille, réutilisée.

Éléments disposés (jusqu'à trois, A B C, mélangés selon leurs proportions) :
    ""              gabarit : simple boîte à la taille demandée (pour essayer une disposition)
    "gdl:<objet>"   objet de la bibliothèque : à sa propre taille (encombrement tiré de l'objet) quand
                    on ne donne pas de tailles, sinon mis à la taille de sa place (A, B, ZZYZX)
    "groupe:<type>" un groupe de gdl_dispositions à ses réglages de départ (table et chaises autour,
                    canapé et fauteuils face à face, lit et chevets, poste de travail…), posé comme un
                    seul élément : l'écart entre éléments est alors le passage libre entre groupes
    "bloc:<nom>"    bloc Rhino du modèle, posé à sa taille (ou ajusté)
    "gen:<nom>"     élément d'un générateur branché (cadres, végétation…) : voir docs/disposition-interface.md

L'interface pour brancher un générateur est enregistrer() ci-dessous. Le plan : sol ou plafond (à plat :
l'empreinte de l'élément est son plan X Y, Z vers le haut), mur (debout : l'empreinte est sa face X Z,
son dos -> le mur, son avant -Y vers la pièce), comme les objets d'Archicad.
"""
from __future__ import division, print_function, absolute_import
import math, json, time, random
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import System
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_constance as C
import gdl_core as core
from gdl_core import P
import gdl_repartition as R
import gdl_modulation as M
import gdl_emprise as E
import gdl_lien
import gdl_plan
import gdl_luminaires
import gdl_suivi
import gdl_vegetation_pose as S

ID = "CURIOSITY-Emprise"
PREFIX = "EMPRISE:"
FAMILLE = "Disposition dans une emprise"
ROLE = "disposition"            # rôle des réglages du générateur dans la modulation
GEN = "gen:"
LIEN_COURBE = "Curiosity Emprise"  # texte utilisateur : id de la courbe d'emprise (régénération)
VERSION = "1"
GROUPE = "groupe:"
ELEMENTS = ("a", "b", "c", "d", "e")
LETTRES = ("A", "B", "C", "D", "E")

# ----------------------------------------------------------------------------
# Interface des éléments disposables (docs/disposition-interface.md)
# ----------------------------------------------------------------------------
_REGISTRE = {}
MOBILIER = ("gdl_mobilier", "gdl_mobilier_pieces", "gdl_luminaires")
MODULES = MOBILIER + ("gdl_cadres", "gdl_vegetation", "gdl_armoire", "gdl_terre")  # modules qui fournissent DISPOSABLES


def enregistrer(nom, objet, tailles=None, reglages=None, encombrement=None, libelle=None, famille=None,
                variantes=1):
    """Branche un élément de générateur.

    objet(dims, reglages) -> [(géométrie Rhino en mètres, (r, g, b), kind)]
        dims : {"A": largeur, "B": profondeur, "ZZYZX": hauteur} en mètres (convention Archicad :
        X largeur, Y profondeur avec l'avant en -Y, Z hauteur). À plat, A et B sont l'empreinte au sol ;
        sur un mur, A et ZZYZX sont la face vue et B l'épaisseur.
    tailles : [(A, B, ZZYZX)] proposées par défaut (la première sert au semis).
    reglages : dict passé tel quel à objet (style, essence…).
    encombrement(dims, reglages) -> (A, B, ZZYZX) : boîte réelle, si elle diffère de dims (évite un calcul).
    famille : rubrique de la liste à cocher (« Arbres », « Assises »…). Par défaut, le texte entre
        parenthèses à la fin du libellé (« Chêne (arbre) » -> « Arbre »), sinon « Éléments de générateurs ».
    variantes : nombre de variantes de l'élément. Chaque place en tire une au hasard (tirage
        reproductible : même graine, même résultat), passée dans reglages["variante"] (0 à n - 1).
    """
    _REGISTRE[nom] = {"nom": nom, "objet": objet, "tailles": list(tailles or [(0.5, 0.5, 0.5)]),
                      "reglages": dict(reglages or {}), "encombrement": encombrement,
                      "libelle": libelle or nom, "famille": famille or _famille_du_libelle(libelle or nom),
                      "variantes": max(1, int(variantes or 1)), "ordre": len(_REGISTRE)}


def _famille_du_libelle(lab):
    lab = (lab or "").strip()
    if lab.endswith(")") and "(" in lab:
        f = lab[lab.rindex("(") + 1:-1].strip()
        if f:
            return f[0].upper() + f[1:]
    return "Éléments de générateurs"


def _charger_modules():
    for m in MODULES:
        try:
            mod = __import__(m)
        except ImportError:
            continue
        except Exception as ex:
            print("Disposition : module %s inutilisable (%s)" % (m, ex))
            continue
        elements = getattr(mod, "disposables", None)       # calculés à la demande, ou liste toute faite
        for e in (elements() if elements else getattr(mod, "DISPOSABLES", ())) or ():
            try:
                enregistrer(**e)
                _REGISTRE[e["nom"]]["module"] = m
            except Exception as ex:
                print("Disposition : élément de %s refusé (%s)" % (m, ex))


def registre():
    if not _REGISTRE:
        _charger_modules()
    return _REGISTRE


# ----------------------------------------------------------------------------
# Sources
# ----------------------------------------------------------------------------
def _gen(source):
    """« gen:Cadre » (ou « gdl:gen:Cadre », tel que le rend le choix de bloc) -> nom, sinon None."""
    s = source or ""
    if s.startswith(R.GDL):
        s = s[len(R.GDL):]
    return s[len(GEN):] if s.startswith(GEN) else None


def _groupe(source):
    """« groupe:table_rect » (ou « gdl:groupe:… ») -> type de gdl_dispositions, sinon None."""
    s = source or ""
    if s.startswith(R.GDL):
        s = s[len(R.GDL):]
    return s[len(GROUPE):] if s.startswith(GROUPE) else None


def _nature(source):
    if _gen(source) is not None:
        return "gen", _gen(source)
    if _groupe(source) is not None:
        return "groupe", _groupe(source)
    t, nom = R.nature(source)
    if t is None and not (source or "").startswith(R.SELECTION):
        return "gabarit", ""
    return t, nom


def _executer(source, dims, variante=0):
    """[(géométrie en mètres, couleur, kind)] de l'élément à ces dimensions."""
    t, nom = _nature(source)
    if t == "gabarit":
        A, B, Z = dims.get("A", 0.5), dims.get("B", 0.5), dims.get("ZZYZX", 0.5)
        return [(core.box(-A / 2, A / 2, -B / 2, B / 2, 0, Z), (205, 190, 160), "solid")]
    if t == "gen":
        e = registre().get(nom)
        if e is None:
            print("Disposition : élément « %s » non branché." % nom)
            return []
        reg = dict(e["reglages"])
        if isinstance(variante, tuple):
            reg.update(variante)                  # tableaux : l'image de cette place (gdl_cadres.tirages)
        elif variante:
            reg["variante"] = int(variante)
        return e["objet"](dict(dims), reg)
    if t == "gdl":
        import gdl_dispositions
        return gdl_dispositions._run(nom, dict((k, v) for k, v in dims.items() if v))
    return []


def _definition(doc, source, dims, variante=0):
    t, nom = _nature(source)
    if t == "bloc":
        return R.definition(doc, source)
    if t == "groupe":
        return _ensemble(doc, nom, {})
    cle = sorted((k, round(v, 4)) for k, v in dims.items() if v)
    src = R.GDL + ("gabarit" if t == "gabarit" else (GEN + nom if t == "gen" else nom))
    if variante:
        cle = cle + [("variante", variante if isinstance(variante, tuple) else int(variante))]
    habiller = None
    module = (registre().get(nom) or {}).get("module") if t == "gen" else None
    if module in MOBILIER:
        from gdl_matieres import habiller
    elif module == "gdl_vegetation":
        import gdl_vegetation
        habiller = gdl_vegetation.habiller
        cle = cle + [gdl_vegetation.VERSION]        # les blocs d'avant, sans matériau, ne sont pas repris
    return R.definition(doc, src, lambda _n: _executer(source, dims, variante), cle, habiller)


def _vignette(nom):
    """Vignette du choix de bloc (nom GDL, ou « gen:… »)."""
    if nom.startswith(GROUPE):
        d = _definition(sc.doc, nom, {})   # même définition que celle posée ensuite
        if d is None:
            return []
        return [(rg.InstanceReferenceGeometry(d.Id, rg.Transform.Identity), (150, 150, 150), "bloc")]
    if nom.startswith(GEN):
        e = registre().get(nom[len(GEN):])
        if e is None:
            return []
        A, B, Z = e["tailles"][0]
        return e["objet"]({"A": A, "B": B, "ZZYZX": Z}, dict(e["reglages"]))
    import gdl_dispositions
    return gdl_dispositions._vignette(nom)


def _tailles(texte, debout, epaisseur):
    """« 0.4x0.5 0.3x0.3 » (largeur × hauteur sur un mur, largeur × profondeur à plat) -> [(A, B, ZZYZX)]."""
    out = []
    for t in (texte or "").replace(",", ".").replace(";", " ").split():
        try:
            a, b = [float(x) for x in t.lower().replace("×", "x").split("x")[:2]]
        except ValueError:
            continue
        if a > 0 and b > 0:
            out.append((a, epaisseur, b) if debout else (a, b, epaisseur))
    return out


def _encombrement(el):
    """Boîte (A, B, ZZYZX) d'un élément du mélange à sa première taille : celle que déclare son
    générateur (encombrement), sinon la taille elle-même."""
    src, tl = el[0], el[1]
    e = registre().get(_gen(src) or "") if _gen(src) else None
    if e is not None and e.get("encombrement"):
        try:
            d = tl[0]
            b = e["encombrement"]({"A": d[0], "B": d[1], "ZZYZX": d[2]}, dict(e["reglages"]))
            if b and len(b) == 3:
                return tuple(float(x) for x in b)
        except Exception as ex:
            print("Disposition : encombrement de %s illisible (%s)" % (src, ex))
    return tl[0]


def _empreinte(dims, debout):
    return (dims[0], dims[2]) if debout else (dims[0], dims[1])


# ----------------------------------------------------------------------------
# Fenêtre d'options
# ----------------------------------------------------------------------------
TAILLES_CADRES = "0.3x0.4 0.4x0.3 0.5x0.7 0.6x0.45 0.25x0.25 0.8x0.6"
PRESETS = {
    # éléments de la branche cadres (gdl_cadres.DISPOSABLES) : baguette, image tirée de la banque libre
    "cadres": {"mode": "serre", "strategie": "salon", "ecart": 0.06, "marge": 0.1,
               "element_a": GEN + "Cadre : Baguette chêne", "proportion_a": 2.0,
               "tailles_a": TAILLES_CADRES, "epaisseur_a": 0.025,
               "element_b": GEN + "Cadre : Baguette noire, grand passe-partout", "proportion_b": 1.0,
               "tailles_b": "0.4x0.5 0.5x0.7 0.5x0.4", "epaisseur_b": 0.025,
               "element_c": GEN + "Cadre : Dorée à gorge", "proportion_c": 0.5,
               "tailles_c": "0.5x0.6 0.7x0.5", "epaisseur_c": 0.04},
    "vitrines": {"mode": "serre", "strategie": "tasse", "ecart": 0.9, "marge": 0.6, "element_a": GEN + "Bibliothèque à montants",
                 "tailles_a": "1.5x0.37 0.9x0.37", "epaisseur_a": 1.89},
    "luminaires": {"mode": "semis", "repartition": "trame", "pas_u": 2.0, "pas_v": 2.0, "orientation": "verticale", "densite": 0.25, "distance": 1.5, "marge": 0.6,
                   "suspendre": 1, "element_a": GEN + "Suspension en feutre plissé",
                   "tailles_a": "0.5x0.5", "epaisseur_a": 1.25},
    "luminaires_ligne": {"mode": "ligne", "pas": 1.2, "marge": 0.3, "suspendre": 1, "element_a": GEN + "Suspension dôme"},
    "luminaires_grappe": {"mode": "semis", "repartition": "aleatoire", "densite": 8.0, "distance": 0.3, "marge": 0.05, "maximum": 7,
                          "suspendre": 1, "var_hauteur": 0.4, "element_a": GEN + "Suspension globe à filets"},
    "appliques": {"mode": "rangee", "hauteur": 1.7, "pas": 1.2, "marge": 0.3, "element_a": GEN + "Rivage 29"},
    "vegetation": {"mode": "semis", "repartition": "aleatoire", "densite": 1.5, "distance": 0.6, "marge": 0.2,
                   "var_taille": 0.3, "var_rotation": 180.0, "tailles_a": "0.5x0.5", "epaisseur_a": 0.8,
                   "tailles_b": "0.3x0.3", "epaisseur_b": 0.4, "proportion_b": 1.0,
                   "sans_contact": 0, "variantes": 4},
    # mobilier de Curiosity, à sa propre taille (tailles vides). Le groupe compte déjà ses chaises : la marge
    # est le recul derrière elles (0,5 m), l'écart le passage entre deux groupes (0,9 m). Avec 0,9 et 1,0 m,
    # une pièce de 8 × 6 m ne recevait qu'une table.
    "tables": {"mode": "serre", "strategie": "grille", "ecart": 0.9, "marge": 0.5, "element_a": GROUPE + "table_rect"},
    "salons": {"mode": "serre", "strategie": "tasse", "ecart": 0.9, "marge": 0.5, "element_a": GROUPE + "canape",
               "element_b": GROUPE + "table_ronde", "proportion_b": 1.0},
    "contour": {"mode": "contour", "marge": 0.3, "ecart": 0.4, "passage": 0.9, "element_a": GEN + "Canapé droit",
                "element_b": GEN + "Fauteuil club", "proportion_b": 1.0},
}
VARIANTES = [("cadres", "Cadres au mur (serré, accrochage salon)"), ("vitrines", "Bibliothèques dans une pièce (serré, tassé)"),
             ("luminaires", "Luminaires sur une trame (semis)"),
             ("luminaires_ligne", "Luminaires alignés le long d'une courbe"),
             ("luminaires_grappe", "Grappe de suspensions à hauteurs variées"), ("appliques", "Rangée d'appliques sur un mur"),
             ("vegetation", "Végétation (semis aléatoire)"),
             ("tables", "Tables et chaises en groupes (passage de 0,9 m)"),
             ("salons", "Salons : canapé et fauteuils face à face, tables rondes"),
             ("contour", "Mobilier le long des murs (canapés, fauteuils)")]


# ----------------------------------------------------------------------------
# Réglages de l'ensemble répété (table et ses chaises, salon…) : ceux de gdl_dispositions, sous le nom « <type>__<réglage> »
# ----------------------------------------------------------------------------
SEP = "__"
TABLES = ("table_rect", "table_ronde")
TAILLE_GROUPE = {"table_rect": (2.773, 1.773, 0.878)}      # m : encombrement aux réglages de départ, pour compter sans fabriquer (tools/test_propositions.py le vérifie)
ONGLETS = {"canape": "Salon", "lit": "Lit", "chaises": "Rangs", "sieges": "Rangs", "poste": "Bureaux", "ilot": "Bureaux", "lineaire": "Bureaux"}
# réglages d'abord, par titre ; le reste suit sous « Réglages fins »
TETE = {"table_rect": [("Chaises", ["chaise", "par_cote", "par_bout"]), ("Table", ["table", "longueur", "largeur"])],
        "table_ronde": [("Chaises", ["chaise", "nb_chaises"]), ("Table", ["table", "diametre"])],
        "canape": [("Canapés", ["canape", "canape_longueur", "canape_face"]), ("Fauteuils", ["fauteuil", "fauteuil_gauche", "fauteuil_droit"]),
                   ("Table basse", ["table_basse", "table_longueur", "table_largeur"])]}


def ensembles(values):
    """Types de gdl_dispositions employés par ces réglages, dans l'ordre des éléments."""
    import gdl_coches
    out = []
    for src in [s for s, _p in gdl_coches.normaliser(values.get("coches"))] + [values.get("element_" + e) for e in ELEMENTS]:
        t = _groupe(src)
        if t and t not in out:
            out.append(t)
    return out


def _reglables(types):
    """Types dont la fenêtre porte les réglages : une table ronde se change en rectangulaire sur place, et inversement."""
    return (list(TABLES) if [t for t in types if t in TABLES] else []) + [t for t in types if t not in TABLES]


def _onglets_ensembles(types):
    """[(titre, réglages)] à mettre en tête de la fenêtre."""
    import gdl_dispositions as GD
    out = []
    for t in types:
        sp = GD.spec(t)
        ps = [p for ttl, q in sp["tabs"] if ttl != "Variation" for p in q]
        for p in ps:
            p.name = t + SEP + p.name
        if t in TABLES:
            if not out:
                out.append(("Table et chaises", [P("forme_table", "Forme de la table", "choice", "table_rect",
                                                   options=[("table_rect", "Rectangulaire"), ("table_ronde", "Ronde")])]))
            out[0][1].extend(ps)
        else:
            out.append((ONGLETS[t] if ONGLETS[t] not in [x[0] for x in out] else GD.TYPES[t]["famille"], ps))
    return out


def reglages_ensemble(t, values):
    """Réglages de l'ensemble t dans cette disposition ; un objet posé avant qu'ils existent a ceux de départ."""
    import gdl_dispositions as GD
    sp = GD.spec(t)
    v = core.defaults_of(sp["tabs"], sp["general"])
    v.update((n, values[t + SEP + n]) for n in v if t + SEP + n in values)
    return v


def _ensemble(doc, t, values):
    """Définition de bloc de l'ensemble t."""
    import gdl_dispositions as GD
    if t not in GD.TYPES:
        print("Disposition : groupe « %s » inconnu." % t)
        return None
    idx, _n = core.ensure_definition(doc, GD.spec(t), reglages_ensemble(t, values))
    return doc.InstanceDefinitions[idx] if idx >= 0 else None


def _contraindre_ensembles(values, changed):
    import gdl_coches
    import gdl_dispositions as GD
    v = dict(values)
    if changed == "forme_table" and v.get("forme_table") in TABLES:      # la table change de forme : l'élément répété aussi
        neuf = v["forme_table"]
        swap = lambda s: s[:s.rindex(":") + 1] + neuf if _groupe(s) in TABLES else s
        for e in ELEMENTS:
            if v.get("element_" + e):
                v["element_" + e] = swap(v["element_" + e])
        if v.get("coches"):
            v["coches"] = [[swap(s), p] for s, p in gdl_coches.normaliser(v["coches"])]
    types = ensembles(v)
    tables = [t for t in types if t in TABLES]
    if "forme_table" in v and tables and v["forme_table"] not in tables:
        v["forme_table"] = tables[0]
    for t in types:
        prefixe = t + SEP
        if not [n for n in v if n.startswith(prefixe)]:
            continue
        r = GD._contraindre(t, reglages_ensemble(t, v), changed[len(prefixe):] if changed.startswith(prefixe) else "")
        v.update((prefixe + n, x) for n, x in r.items() if prefixe + n in v)
    return v


def _habiller(spec_, types):
    """L'habillage de la disposition, avec un premier onglet par ensemble réglable : pièces, nombre, dimensions, plan coté."""
    import gdl_dispositions as GD
    h = gdl_plan.habillage_emprise(_dernier)
    if not types:
        return h
    noms = dict((ttl, [p.name for p in ps]) for ttl, ps in spec_["tabs"])
    propres = dict((t, gdl_plan.habillage_mobilier(t, GD.spec(t), GD.TYPES[t]["repete"], {})) for t in types)
    memo = {}

    def plan(ts):
        def dessin(v, W, Ht):
            t = next((x for x in ts if x in ensembles(v)), None)
            if t is None or not _dernier.get("n"):
                return []
            r = reglages_ensemble(t, v)
            if memo.get("r") != (t, r):
                GD.build(t, r)
                p = GD._dernier["plan"]
                memo.update(r=(t, r), plan=p and dict(p, cotes=[(t + SEP + c[0],) + tuple(c[1:]) for c in p["cotes"]]))
            return gdl_plan.dessiner(memo["plan"], W, Ht)
        return dessin
    tete = []
    for ttl, ps in spec_["tabs"]:
        ts = [t for t in types if [n for n in noms[ttl] if n.startswith(t + SEP)]]
        if not ts:
            continue
        groupes = [("", ["forme_table"])] if "forme_table" in noms[ttl] else []
        for t in ts:
            siens = [n for n in noms[ttl] if n.startswith(t + SEP)]
            pris = []
            for g, ns in TETE.get(t, []):
                groupes.append((g, [t + SEP + n for n in ns]))
                pris += groupes[-1][1]
            groupes.append(("Réglages fins" if pris else "", [n for n in siens if n not in pris]))
        tete.append((ttl, "meuble", groupes))
        h["schemas"][ttl] = plan(ts)
    h["onglets"] = tete + h["onglets"]
    h["lettres"] = dict(h["lettres"], **dict((t + SEP + n, l) for t in types for n, l in propres[t]["lettres"].items()))
    base, controle = h["sans_effet"], h["controle"]

    def sans_effet(v):
        s, la = set(base(v)), ensembles(v)
        for t in types:
            s.update(t + SEP + n for n in (propres[t]["sans_effet"](reglages_ensemble(t, v)) if t in la else reglages_ensemble(t, v)))
        if len([t for t in la if t in TABLES]) != 1:
            s.add("forme_table")
        return s

    def compte(v):
        c, poses = controle(v), _dernier.get("ensembles") or {}
        n = sum(poses.values())
        if n and n == _dernier.get("n"):
            c["titre"] = "%d ensembles posés" % n if n > 1 else "1 ensemble posé"
        assises = [GD.places_assises(t, reglages_ensemble(t, v)) * k for t, k in poses.items() if t in TABLES]
        if assises:
            dit = "%d places à table." % sum(assises) if sum(assises) > 1 else "%d place à table." % sum(assises)
            c["texte"] = dit + (" " + c["texte"] if c["texte"] else "")
        return c
    h["sans_effet"], h["controle"] = sans_effet, compte
    return h


def _groupes():
    try:
        import gdl_dispositions as GD
    except Exception:
        return []
    return [(GROUPE + t, "Groupe : " + GD.TYPES[t]["famille"]) for t in GD.ORDRE]


def familles_coches():
    """[(famille, [(source, libellé)])] de la liste à cocher : éléments des générateurs par famille
    (mobilier : chaises, canapés… ; végétation : arbres, arbustes…), puis groupes de mobilier."""
    fams, ordre = {}, []
    for n, e in sorted(registre().items(), key=lambda x: (x[1].get("ordre", 0), x[0])):
        f = e.get("famille") or "Éléments de générateurs"
        if f not in fams:
            fams[f] = []
            ordre.append(f)
        lab = e["libelle"]
        if lab.endswith(")") and "(" in lab:   # la famille est déjà dans la rubrique
            lab = lab[:lab.rindex("(")].strip()
        fams[f].append((GEN + n, lab))
    out = [(f, fams[f]) for f in ordre]
    gr = _groupes()
    if gr:
        out.append(("Groupes de mobilier", [(src, lab.replace("Groupe : ", "")) for src, lab in gr]))
    return out


def _composants():
    return [(GEN + n, e["libelle"]) for n, e in sorted(registre().items())] + _groupes()


def _images():
    import gdl_cadre_images as IMG
    return [("", "Celles de chaque modèle"), (IMG.DOSSIER, "Mon dossier d'images…"), (IMG.TOUS, "Au hasard, tous motifs")] + list(IMG.MOTIFS)


def _champ_dossier(dlg, p, v):
    import gdl_cadre
    return gdl_cadre.ChoixFichier.pour_dossier("images")(dlg, p, v)


def _tirages(places, elems, values, graine):
    """{numéro de place: réglages de son image} pour les tableaux du mur ; {} sans tableau."""
    L = []
    for i, p in enumerate(places):
        e = registre().get(_gen(elems[p[0]][0])) if _nature(elems[p[0]][0])[0] == "gen" else None
        if e and e.get("module") == "gdl_cadres":
            L.append((i, {"A": p[1][0], "B": p[1][1], "ZZYZX": p[1][2]}, e["reglages"]))
    if not L:
        return {}
    import gdl_cadres
    import Rhino
    return dict(zip([x[0] for x in L], gdl_cadres.tirages([x[1:] for x in L], graine, values.get("images") or "", values.get("images_dossier") or "",
                                                         lambda t: Rhino.RhinoApp.WriteLine(t))))


def _tabs():
    import gdl_fenetre as F
    import gdl_coches
    elements = [gdl_coches.liste_coches("coches", "Éléments à disposer : cochez-en autant que voulu (part de chacun "
                                        "dans le mélange à droite)", familles_coches, None),
                P("variantes", "Variantes par élément (arbres non identiques…)", "int", 1, 1, 12),
                P("images", "Images des tableaux", "choice", "", options=_images()),
                P("images_dossier", "Dossier d'images", "widget", "", options=_champ_dossier)]
    for k, lab in zip(ELEMENTS, LETTRES):
        elements += [
            F.choix_bloc("element_" + k, "Élément " + lab, _composants(), _vignette,
                         "Gabarit (simple boîte)" if k == "a" else "Pas d'élément " + lab, ""),
            P("proportion_" + k, "Part de l'élément %s dans le mélange" % lab, "real", 1.0 if k == "a" else 0.0, 0.0, 100.0),
            P("tailles_" + k, "Tailles %s, en m (largeur x hauteur ou profondeur ; vide : taille de l'objet)" % lab,
              "string", ""),
            P("epaisseur_" + k, "%s : épaisseur (mur) ou hauteur (sol)" % lab, "length", 0.5, 0.001, 10.0),
        ]
        for p in elements[-4:]:  # emplacements A à E : réglages avancés (objet hors liste, tailles imposées)
            core.avance(p)
    elements.append(core.avance(P("ajuster", "Mettre les blocs Rhino aux tailles demandées", "bool", 0)))
    return [
        ("Emprise", [
            P("mode", "Mode", "choice", "serre", options=[("serre", "Serré : remplir sans chevaucher (cadres, vitrines, groupes)"),
                                                         ("contour", "Le long du contour : adossé au mur, face vers l'intérieur"),
                                                         ("semis", "Semis : points répartis (luminaires, végétation)"),
                                                         ("ligne", "Le long d'une courbe, à pas régulier (ouverte ou fermée)"),
                                                         ("rangee", "Rangée sur un mur, à la même hauteur (appliques)")]),
            P("marge", "Marge au bord de l'emprise", "length", 0.05, 0.0, 50.0),
            P("graine", "Tirage n° (changer pour une autre variante)", "int", 1, 0, 99999),
            P("maximum", "Nombre maximal d'éléments (0 : sans limite)", "int", 0, 0, 20000),
            P("suspendre", "Plafond : suspendre les éléments sous le plan", "bool", 0),
            P("longueur", "Suspensions : hauteur totale, câble compris (0 : celle de la pièce)", "length", 0.0, 0.0, 4.0),
            P("orientation", "Sous un plafond en pente", "choice", "normale",
              options=[("normale", "Perpendiculaire au plan"), ("verticale", "Vertical")]),
            P("var_hauteur", "Suspensions : câbles de longueurs variées (±)", "length", 0.0, 0.0, 2.0),
            core.avance(P("retourner", "Poser de l'autre côté du plan (mur)", "bool", 0)),
        ]),
        ("Serré", [
            P("strategie", "Stratégie", "choice", "rangees", options=list(E.STRATEGIES)),
            P("ecart", "Écart entre éléments", "length", 0.05, 0.0, 5.0),
            P("alignement", "Alignement dans une rangée", "choice", "bas", options=list(E.ALIGNEMENTS)),
            P("axe", "Salon : hauteur de l'axe (0 bas, 1 haut)", "real", 0.5, 0.0, 1.0),
        ]),
        ("Contour", [
            P("pas", "Pas d'un élément au suivant (0 : largeur + écart)", "length", 0.0, 0.0, 50.0),
            P("hauteur", "Rangée : hauteur du centre, depuis le bas du mur", "length", 1.7, 0.0, 20.0),
            P("cote", "Le long d'une courbe : place des éléments", "choice", "axe", options=list(E.COTES)),
            P("rangs", "Le long d'une courbe : nombre de files parallèles", "int", 1, 1, 50),
            P("entraxe", "Entraxe des files", "length", 1.0, 0.05, 50.0),
            P("quinconce", "Une file sur deux décalée d'un demi-pas", "bool", 0),
            P("retrait", "Retrait du mur au dos des éléments", "length", 0.0, 0.0, 5.0),
            P("passage", "Passage libre devant chaque élément", "length", 0.9, 0.0, 5.0),
        ]),
        ("Semis", [
            P("repartition", "Répartition", "choice", "aleatoire", options=list(E.REPARTITIONS)),
            P("densite", "Densité (éléments par m²)", "real", 1.0, 0.0, 50.0),
            P("distance", "Distance minimale entre deux éléments", "length", 0.5, 0.02, 20.0),
            P("nb_u", "Trame, sens U : nombre de rangs (0 : d'après le pas)", "int", 0, 0, 500),
            P("pas_u", "Trame, sens U : pas (0 : réparti, ou d'après la densité)", "length", 0.0, 0.0, 50.0),
            P("nb_v", "Trame, sens V : nombre de rangs (0 : d'après le pas)", "int", 0, 0, 500),
            P("pas_v", "Trame, sens V : pas (0 : réparti, ou d'après la densité)", "length", 0.0, 0.0, 50.0),
            P("sans_contact", "Éléments sans contact (chacun tenu à son propre encombrement)", "bool", 1),
            P("recouvrement", "Sans contact : recouvrement admis (0,3 : les houppiers se chevauchent de 30 %)",
              "real", 0.0, 0.0, 0.9),
            P("var_taille", "Variation de taille (0,2 : ± 20 %)", "real", 0.0, 0.0, 0.9),
            P("var_rotation", "Variation de rotation (± °)", "real", 0.0, 0.0, 180.0),
            core.avance(P("rotation", "Rotation de base (°)", "real", 0.0, -360.0, 360.0)),
            core.avance(P("desordre", "Trame : désordre (0 à 1)", "real", 0.0, 0.0, 1.0)),
        ]),
        ("Éléments", elements),
    ]


def _autour(values, nom, defaut, pas, facteur=2.0):
    """Bornes proposées d'un réglage modulable : de valeur / facteur à valeur × facteur, tenues dans
    gdl_emprise.BORNES (l'utilisateur les change dans le branchement)."""
    v = _f(values, nom, defaut) or defaut
    lo, hi, _p = E.BORNES[nom]
    return max(lo, v / facteur), min(hi, v * facteur)


def cibles(values):
    """Ce que la modulation fait varier : les réglages de la disposition, évalués en chaque point
    (u, v : position dans l'emprise, de 0 à 1 ; p : position en mètres dans son plan). Bornes et pas
    par défaut déclarés par M.cible (docs/modulation-interface.md), autour des valeurs réglées."""
    taille = M.cible("taille", "Taille (échelle)", 0.7, 1.3, 0.05)
    n = max(1, len(_lettres_definies(values)))
    choix = M.cible("choix", "Objet choisi (1 = premier coché, 2 = deuxième…)", 1, max(2, n), 1, entier=True)
    rotation = M.cible("rotation", "Rotation", -180.0, 180.0, 15.0, unite="°")
    mode = values.get("mode") or "serre"
    if mode == "serre":
        e0, e1 = _autour(values, "ecart", 0.1, 0.01)
        params = [M.cible("ecart", "Écart entre éléments", e0, e1, 0.01, unite="m"), taille, choix]
    elif mode == "contour":
        e0, e1 = _autour(values, "ecart", 0.1, 0.01)
        p1 = max(1.0, 2 * _f(values, "pas", 0.0))
        params = [M.cible("pas", "Pas d'un élément au suivant", 0.0, min(50.0, p1), 0.05, unite="m"),
                  M.cible("ecart", "Écart entre éléments", e0, e1, 0.01, unite="m"),
                  M.cible("retrait", "Retrait du mur", 0.0, 0.5, 0.01, unite="m"),
                  M.cible("rotation", "Rotation", -15.0, 15.0, 5.0, unite="°"), choix]
    else:
        d0, d1 = _autour(values, "densite", 1.0, 0.0)
        m0, m1 = _autour(values, "distance", 0.5, 0.0)
        params = [M.cible("densite", "Densité (éléments par m²)", d0, d1, 0.05),
                  M.cible("distance", "Distance minimale", m0, m1, 0.05, unite="m"),
                  taille, rotation, choix]
    return [(ROLE, "Disposition", params)]


def _lettres_definies(values):
    """Éléments du mélange, dans l'ordre du réglage « choix » : les cochés, puis les emplacements A à E."""
    import gdl_coches
    n = [src for src, _p in gdl_coches.normaliser(values.get("coches"))]
    n += [e for e in ELEMENTS if values.get("element_" + e)]
    return n or ["a"]


# ----------------------------------------------------------------------------
# Construction
# ----------------------------------------------------------------------------
def _f(v, n, d):
    try:
        return float(v.get(n)) if v.get(n) is not None else d
    except (TypeError, ValueError):
        return d


def _xf_colonnes(cx, cy, cz, o):
    """Transformation de matrice colonnes cx, cy, cz (images de X, Y, Z) et de translation o."""
    t = rg.Transform(1.0)
    for r in range(3):  # M00… plutôt que t[r, c] : même écriture sous IronPython et pythonnet
        for c, v in enumerate((cx[r], cy[r], cz[r], o[r])):
            setattr(t, "M%d%d" % (r, c), float(v))
    return t


OUVERTE = "La courbe est ouverte : seul le mode « Le long d'une courbe » s'y pose. Fermez-la, ou reprenez ce mode."
PAS_UN_MUR = "Une rangée se pose sur un mur : désignez sa face, ou un contour fermé tracé dessus."

_dernier = {"n": 0, "t": 0.0, "msg": "", "plan": None}   # plan : gdl_plan, pour la fenêtre d'options


def build(values, compter=False):
    """compter : rend seulement les places trouvées, sans fabriquer aucun bloc (refus_pose)."""
    t0 = time.time()
    doc = sc.doc
    k = core.unit_factor(doc)
    _dernier.update({"n": 0, "plan": None, "ensembles": {}})
    mode = values.get("mode") or "serre"
    ouverte = bool(values.get("ouverte"))
    try:
        if mode == "ligne":              # la courbe elle-même, vue de dessus : pas besoin qu'elle entoure une surface
            pts_ = [tuple(p) for p in values.get("emprise") or []]
            o, ex, ey, n, debout = (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), False
            poly = [(p[0], p[1]) for p in pts_]
            if len(pts_) < 2:
                raise E.Refus("La courbe est illisible.")
        elif ouverte:
            raise E.Refus(OUVERTE)
        else:
            o, ex, ey, n, poly, debout = E.plan_local(values.get("emprise") or [], bool(values.get("retourner", 0)))
            if mode == "rangee" and not debout:
                raise E.Refus(PAS_UN_MUR)
    except E.Refus as ex_:
        _dernier["msg"] = str(ex_)
        return []
    if mode == "contour" and debout:
        _dernier["msg"] = ("Le mode « le long du contour » se pose au sol ou au plafond : sur un mur, "
                           "prenez le mode serré.")
        return []
    # éléments : source, tailles (A, B, ZZYZX), part, lettre (0 = A), naturel (objet à sa propre taille)
    import gdl_coches
    entrees = [(src, part, "", 0.5) for src, part in gdl_coches.normaliser(values.get("coches"))]
    for e in ELEMENTS:   # emplacements A à E (réglages avancés), après les éléments cochés
        src = values.get("element_" + e) or ""
        if not src and not (e == "a" and not entrees):
            continue   # A vide (gabarit) seulement quand rien n'est coché
        entrees.append((src, max(0.0, _f(values, "proportion_" + e, 1.0 if e == "a" else 0.0)),
                        values.get("tailles_" + e), _f(values, "epaisseur_" + e, 0.5)))
    elems = []
    for li, (src, part, txt, ep) in enumerate(entrees):
        if src.startswith(R.SELECTION):
            continue
        tl = _tailles(txt, debout, ep)
        nat = _nature(src)[0]
        naturel = False
        if nat == "bloc" and not (values.get("ajuster") and tl):
            d = R.definition(doc, src)
            if d is None:
                continue
            bb = R.boite(d, k)
            if not bb.IsValid:
                continue
            g = bb.Diagonal
            tl = [(g.X, g.Y, g.Z)]
        if nat == "gen" and not tl:
            tl = list((registre().get(_gen(src)) or {}).get("tailles") or [])
        if compter and nat == "groupe" and _groupe(src) in TAILLE_GROUPE:
            tl = [TAILLE_GROUPE[_groupe(src)]]
        if nat in ("gdl", "groupe") and not tl:
            # encombrement tiré de l'objet : exécuté à ses réglages par défaut, boîte mesurée
            d = _ensemble(doc, _groupe(src), values) if nat == "groupe" else _definition(doc, src, {})
            bb = R.boite(d, k) if d is not None else None
            if bb is None or not bb.IsValid:
                print("Disposition : élément %s vide, ignoré (%s)." % (LETTRES[li], src))
                continue
            g = bb.Diagonal
            tl = [(g.X, g.Y, g.Z)]
            naturel = True
        if not tl:
            tl = [(0.5, 0.5, 0.5)]
        elems.append((src, tl, part, li, naturel))
    if not elems:
        _dernier["msg"] = "Aucun élément à disposer."
        return []
    parts = [x[2] for x in elems]
    if sum(parts) <= 0:
        parts = [1.0] * len(elems)
    bx0, by0, bx1, by1 = E.boite(poly)
    W, H = max(1e-9, bx1 - bx0), max(1e-9, by1 - by0)
    mod = M.lire(values.get("modulation"))
    actif = bool(mod.get("actif")) or (isinstance(values.get("modulation"), dict) and values["modulation"].get("version") == 2)
    loi = M.loi(values) if actif else None

    def _uv(x, y, u):
        return ((x - bx0) / W if u is None else u), (y - by0) / H

    def reglage(nom, x, y, i, base, u=None):
        if loi is None:
            return base
        uu, vv = _uv(x, y, u)
        vals = loi(ROLE, i, 0, uu, vv, {nom: base}, (x, y, 0.0))
        return vals.get(nom, base)

    def couleur(x, y, i):
        if loi is None:
            return None
        uu, vv = _uv(x, y, None)
        return loi(ROLE, i, 0, uu, vv, {}, (x, y, 0.0)).get(M.COULEUR)

    def choix(x, y, i, u=None):
        """Élément imposé par la modulation (réglage « choix », 1 = premier élément coché…), sinon None."""
        if loi is None:
            return None
        uu, vv = _uv(x, y, u)
        c = loi(ROLE, i, 0, uu, vv, {"choix": 0}, (x, y, 0.0)).get("choix", 0)
        try:
            li = int(round(float(c))) - 1
        except (TypeError, ValueError):
            return None
        return li if 0 <= li < len(elems) else None

    def element(rng, x, y, i, u=None):
        ke = choix(x, y, i, u)
        return E.choisir(rng, parts) if ke is None else ke

    graine = int(values.get("graine") or 0)
    marge = _f(values, "marge", 0.05)
    # surface découpée : rien dans les trous ni à cheval sur leur bord
    trous = []
    for t in values.get("trous") or []:
        try:
            q = [(E._dot(E._sub(tuple(p), o), ex), E._dot(E._sub(tuple(p), o), ey)) for p in t]
        except Exception:
            q = []
        if len(q) >= 3:
            trous.append(q)
    nums = None      # semis repris d'un contour précédent : numéro de chaque élément, dont dépendent sa variante et son câble
    niveaux = []     # mode ligne : hauteur de la courbe sous chaque élément
    places = []  # (indice d'élément, dims (A, B, ZZYZX), x, y, rotation°, échelle)
    if mode == "serre":
        def tirer(rng, i):
            # position encore inconnue : le choix modulé suit l'indice (séquenceurs, euclidien, « un sur n »)
            ke = element(rng, bx0, by0, i, 0.0)
            tl = elems[ke][1]
            d = tl[rng.randrange(len(tl))]
            w, h = _empreinte(d, debout)
            return (ke, d), w, h
        for (ke, d), cx, cy, w, h in E.serre(poly, tirer, values.get("strategie") or "rangees",
                                             _f(values, "ecart", 0.05), marge, graine,
                                             int(values.get("maximum") or 0), values.get("alignement") or "bas",
                                             _f(values, "axe", 0.5), reglage, (_f(values, "pas_u", 0.0), _f(values, "pas_v", 0.0)),
                                             (int(values.get("nb_u") or 0), int(values.get("nb_v") or 0))):
            # taille modulée : w, h ont changé, la troisième dimension suit
            w0, h0 = _empreinte(d, debout)
            s = w / w0 if w0 > 1e-9 else 1.0
            if elems[ke][4]:
                places.append((ke, d, cx, cy, 0.0, s))  # objet à sa taille : mis à l'échelle
            else:
                dims = (w, d[1] * s, h) if debout else (w, h, d[2] * s)
                places.append((ke, dims, cx, cy, 0.0, 1.0))
    elif mode == "contour":
        def tirer_c(rng, i, x, y, u):
            ke = element(rng, x, y, i, u)
            tl = elems[ke][1]
            d = tl[rng.randrange(len(tl))]
            return (ke, d), d[0], d[1]
        for (ke, d), cx, cy, rot, w, dp in E.contour(poly, tirer_c, _f(values, "pas", 0.0), _f(values, "retrait", 0.0),
                                                     _f(values, "ecart", 0.05), marge, _f(values, "passage", 0.9),
                                                     graine, int(values.get("maximum") or 0), reglage):
            places.append((ke, d, cx, cy, rot, 1.0))
    elif mode in ("ligne", "rangee"):
        def tirer_l(rng, i):
            ke = element(rng, bx0, by0, i, 0.0)
            tl = elems[ke][1]
            d = tl[rng.randrange(len(tl))]
            return ((ke, d),) + tuple(_empreinte(d, debout))
        pas, ecart, maxi = _f(values, "pas", 0.0), _f(values, "ecart", 0.05), int(values.get("maximum") or 0)
        if mode == "ligne":
            try:
                poses = E.ligne(pts_, tirer_l, pas, ecart, marge, values.get("cote") or "axe", _f(values, "retrait", 0.0),
                                not ouverte, graine, maxi, int(values.get("rangs") or 1), _f(values, "entraxe", 1.0),
                                bool(values.get("quinconce", 0)))
            except E.Refus as ex_:
                _dernier["msg"] = str(ex_)
                return []
            for (ke, d), x, y, z, rot in poses:
                places.append((ke, d, x, y, rot + _f(values, "rotation", 0.0), 1.0))
                niveaux.append(z)
        else:
            for (ke, d), x, y, _w, _h in E.rangee(poly, tirer_l, _f(values, "hauteur", 1.7), pas, ecart, marge, graine, maxi, trous):
                places.append((ke, d, x, y, 0.0, 1.0))
    else:
        # sans débord : le centre reste à une demi-diagonale de l'élément (le plus grand, à sa plus
        # grande taille) du bord de l'emprise, quelle que soit sa rotation
        vt = _f(values, "var_taille", 0.0)
        smax = E.borner("taille", 1.0 + vt) if loi is None else E.BORNES["taille"][1]
        # rayon de chaque élément : demi-diagonale de son empreinte (encombrement déclaré s'il y en a),
        # à sa plus grande taille. Chacun reste à son rayon du bord ; « sans contact » tient deux
        # éléments à la somme de leurs rayons (moins le recouvrement admis), pas à celle du plus grand.
        rayons = [0.5 * math.hypot(*_empreinte(_encombrement(x), debout)) * smax for x in elems]
        sans_contact = bool(values.get("sans_contact", 1))
        garde = None
        if values.get("depart") and _seme_libre(values) and loi is None:
            garde = _semis(values, poly, o, ex, ey, n, parts, _f(values, "densite", 1.0), _f(values, "distance", 0.5), marge, graine,
                           int(values.get("maximum") or 0), vt, _f(values, "rotation", 0.0), _f(values, "var_rotation", 0.0), rayons,
                           max(0.0, min(1.0, _f(values, "recouvrement", 0.0))) if sans_contact else 1.0)
        if garde:
            nums = garde[1]
        for i, (ke, x, y, rot, s) in enumerate(garde[0] if garde else E.semis(poly, parts, values.get("repartition") or "aleatoire",
                                                       _f(values, "densite", 1.0), _f(values, "distance", 0.5),
                                                       marge, graine,
                                                       int(values.get("maximum") or 0), _f(values, "desordre", 0.0),
                                                       _f(values, "var_taille", 0.0), _f(values, "rotation", 0.0),
                                                       _f(values, "var_rotation", 0.0), reglage, rayons,
                                                       _f(values, "recouvrement", 0.0) if sans_contact else 1.0,
                                                       (_f(values, "pas_u", 0.0), _f(values, "pas_v", 0.0)),
                                                       (int(values.get("nb_u") or 0), int(values.get("nb_v") or 0)))):
            c = choix(x, y, i)
            if c is not None:
                ke = c
            tl = elems[ke][1]
            places.append((ke, tl[0], x, y, rot, s))
    if not places:
        _dernier["plan"] = gdl_plan.plan_emprise(values, poly, [], [])
        _dernier.update({"n": 0, "t": time.time() - t0, "defs": 0,
                         "msg": ("rien ne tient dans l'emprise avec ces passages (marge de %.2f m au bord, %s de %.2f m entre éléments) : "
                                 "réduisez-les, ou agrandissez l'emprise." % (
                                     (marge, "distance", _f(values, "distance", 0.5)) if mode == "semis" else
                                     (marge, "pas", _f(values, "pas", 0.0)) if mode in ("ligne", "rangee") else
                                     (marge, "écart", _f(values, "ecart", 0.05)))).replace(".", ",", 2)})
        return []
    otes = 0
    if trous and mode not in ("ligne", "rangee"):
        gardees, restent = [], []
        for ip, pl_ in enumerate(places):
            ke, dims, x, y, rot, s = pl_
            try:
                w, h = _empreinte(dims if len(dims) == 3 else _encombrement(elems[ke]), debout)
            except Exception:
                w, h = _empreinte(_encombrement(elems[ke]), debout)
            if E.touche_trou(E.rectangle(x, y, max(w * s, 0.01), max(h * s, 0.01), rot), trous):
                otes += 1
            else:
                gardees.append(pl_)
                restent.append(nums[ip] if nums else ip)
        places = gardees
        nums = restent if nums else None
    if compter:
        return places
    _dernier["plan"] = gdl_plan.plan_emprise(values, poly, trous, [
        (ke, w * s, h * s, x, y, rot) for ke, dims, x, y, rot, s in places for w, h in (_empreinte(dims, debout),)])
    out = []
    defs = {}
    ajuster = bool(values.get("ajuster", 0))
    suspendre = bool(values.get("suspendre", 0)) and not debout
    nvar = max(1, int(values.get("variantes") or 1))
    vh, varies = _f(values, "var_hauteur", 0.0) if suspendre else 0.0, 0
    haut = _f(values, "longueur", 0.0) if suspendre else 0.0
    images = _tirages(places, elems, values, graine)
    for i, (ke, dims, x, y, rot, s) in enumerate(places):
        src = elems[ke][0]
        nat, num = _nature(src)[0], nums[i] if nums else i
        lim = gdl_luminaires.hauteurs(_gen(src)) if (vh > 1e-6 or haut > 1e-6) and nat == "gen" else None
        if lim:                     # le câble seul change ; au pas de 5 cm, pour que des suspensions se partagent un bloc
            z = haut or dims[2]
            if vh > 1e-6:
                z = round((z + random.Random(graine * 7919 + num).uniform(-vh, vh)) / 0.05) * 0.05
            dims = (dims[0], dims[1], min(lim[1], max(lim[0], z)))
            varies += 1
        naturel = elems[ke][4]
        # variante tirée par place (reproductible : graine et numéro), éléments de générateur seulement
        nv = max(nvar, (registre().get(_gen(src)) or {}).get("variantes", 1)) if nat == "gen" else 1
        var = random.Random(graine * 100003 + num).randrange(nv) if nv > 1 else 0
        var = images.get(i) or var
        cle = (ke, "naturel", var) if naturel else (ke, tuple(round(v, 4) for v in dims), var)
        if cle not in defs:
            dd = {} if naturel else {"A": dims[0], "B": dims[1], "ZZYZX": dims[2]}
            defs[cle] = _ensemble(doc, _groupe(src), values) if nat == "groupe" else _definition(doc, src, dd, var)
        d = defs[cle]
        if d is None:
            continue
        col = couleur(x, y, i)
        if col:
            d = M.teinter(doc, d, col)
        bb = R.boite(d, k)
        if not bb.IsValid:
            continue
        c = bb.Center
        # recalage dans le repère de l'élément : centré sur son empreinte, posé sur le plan
        if debout:
            cal = rg.Transform.Translation(-c.X, -bb.Max.Y, -c.Z)  # dos contre le mur
        elif suspendre:
            cal = rg.Transform.Translation(-c.X, -c.Y, -bb.Max.Z)  # dessus contre le plafond
        else:
            cal = rg.Transform.Translation(-c.X, -c.Y, -bb.Min.Z)
        g = bb.Diagonal
        sx = sy = sz = s
        if nat == "bloc" and ajuster:
            sx = s * dims[0] / g.X if g.X > 1e-9 else s
            if debout:
                sz = s * dims[2] / g.Z if g.Z > 1e-9 else s
            else:
                sy = s * dims[1] / g.Y if g.Y > 1e-9 else s
        ech = rg.Transform.Scale(rg.Plane.WorldXY, sx, sy, sz)
        p = (x, y, niveaux[i]) if niveaux else E.vers_3d(o, ex, ey, x, y)
        mn = (-n[0], -n[1], -n[2])
        axes = _xf_colonnes(ex, mn, ey, p) if debout else _xf_colonnes(ex, ey, n, p)
        if not debout and mode == "semis" and suspendre and values.get("orientation") == "verticale" and abs(n[2]) < 0.999:
            plat = math.hypot(ex[0], ex[1]) or 1.0          # plafond en pente : les axes à l'horizontale
            u = (ex[0] / plat, ex[1] / plat, 0.0)
            axes = _xf_colonnes(u, (-u[1], u[0], 0.0), (0.0, 0.0, 1.0), p)
        tourne = rg.Transform.Rotation(math.radians(rot), rg.Vector3d(n[0], n[1], n[2]), rg.Point3d(p[0], p[1], p[2]))
        xf = core.xf_mul(tourne, axes, ech, cal)
        out.append(R.reference(d, xf, k))
        if nat == "groupe":
            _dernier["ensembles"][_groupe(src)] = _dernier["ensembles"].get(_groupe(src), 0) + 1
    _dernier.update({"n": len(out), "t": time.time() - t0,
                     "msg": ("%d élément(s) retiré(s) des trous de la surface" % otes) if otes else
                     "ces éléments n'ont pas de câble réglable : leurs hauteurs restent égales" if vh > 1e-6 and not varies else "", "defs": len(set(id(v) for v in defs.values()))})
    return out


# ----------------------------------------------------------------------------
# Emprise : courbe ou surface sélectionnée
# ----------------------------------------------------------------------------
PLANE = "L'emprise doit être une courbe fermée plane ou une surface plane (sol, mur, plafond, face d'un volume)."


def _points(crv, k):
    """Sommets (mètres) d'une courbe fermée, sans répéter le premier ; 600 au plus."""
    ok, pl = crv.TryGetPolyline()
    if not ok:
        plc = crv.ToPolyline(0.005 * k, math.radians(5.0), 0.0, 0.0)
        if plc is None:
            raise E.Refus("Contour impossible à découper en segments. " + PLANE)
        ok, pl = plc.TryGetPolyline()
    pts = [(p.X / k, p.Y / k, p.Z / k) for p in pl]
    if len(pts) > 1 and pl.IsClosed:
        pts = pts[:-1]
    if len(pts) > 600:
        pas = int(math.ceil(len(pts) / 600.0))
        pts = pts[::pas]
    return pts


def _newell(pts):
    nx = ny = nz = 0.0
    for a, b in zip(pts, pts[1:] + pts[:1]):
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return (nx, ny, nz)


def lire_emprise(doc, oid, face=None, ouverte=False):
    """Emprise lue sur l'objet oid : (contour, trous, face) en mètres. Courbe fermée, surface plane
    (trous relevés), ou courbe ouverte si ouverte=True, extrusion, ou face d'une polysurface ou d'un volume (face : son indice ; sans
    indice, un objet d'une seule face est pris tel quel). Lève E.Refus, avec ce qu'il faut faire."""
    k = core.unit_factor(doc)
    import System
    if oid and not isinstance(oid, System.Guid):   # lien mémorisé : identifiant en texte
        try:
            oid = System.Guid(str(oid))
        except Exception:
            oid = None
    obj = doc.Objects.FindId(oid) if oid else None
    if obj is None:
        raise E.Refus("L'emprise est introuvable dans le document (courbe ou surface effacée, ou désignée dans "
                      "un autre document ouvert). Tracez-la de nouveau ou cliquez dans la fenêtre du bon "
                      "document, puis relancez Curiosity.")
    g = obj.Geometry
    if isinstance(g, rg.Curve):
        if not g.IsClosed and not ouverte:
            raise E.Refus("La courbe n'est pas fermée : fermez-la (commande Fermer ou JoindreCourbes), "
                          "ou désignez une surface plane.")
        return _points(g, k), [], None
    if not isinstance(g, (rg.Brep, rg.Extrusion, rg.Surface)):
        raise E.Refus("Cet objet ne convient pas. " + PLANE)
    brep = g if isinstance(g, rg.Brep) else g.ToBrep()
    if brep is None or brep.Faces.Count < 1:
        raise E.Refus("Surface illisible. " + PLANE)
    nf = brep.Faces.Count
    if face is None:
        if nf > 1:
            raise E.Refus("Cet objet a %d faces : cliquez la face à remplir (le dessus d'une dalle, la face "
                          "d'un mur). %s" % (nf, PLANE))
        face = 0
    face = int(face)
    if face < 0 or face >= nf:
        raise E.Refus("La face désignée n'existe plus sur cet objet. Désignez-la de nouveau.")
    f = brep.Faces[face]
    if not f.IsPlanar(max(doc.ModelAbsoluteTolerance, 0.001 * k)):
        raise E.Refus("Cette surface n'est pas plane. " + PLANE)
    ext = f.OuterLoop.To3dCurve() if f.OuterLoop is not None else None
    if ext is None:
        raise E.Refus("Le bord de cette surface est illisible. " + PLANE)
    pts = _points(ext, k)
    trous = []
    for boucle in f.Loops:
        if boucle.LoopType == rg.BrepLoopType.Inner:
            c = boucle.To3dCurve()
            if c is not None:
                trous.append(_points(c, k))
    if nf > 1:
        # face d'un volume : la normale sortante donne le côté de la pose (cadres vers la pièce)
        u, v = f.Domain(0).Mid, f.Domain(1).Mid
        nrm = f.NormalAt(u, v)
        if f.OrientationIsReversed:
            nrm = -nrm
        nw = _newell(pts)
        if nw[0] * nrm.X + nw[1] * nrm.Y + nw[2] * nrm.Z < 0:
            pts = pts[::-1]
    return pts, trous, (face if nf > 1 else None)


def emprise_de(doc, oid, face=None):
    """Points (mètres) du contour de la courbe fermée, de la surface plane ou de la face oid. Lève E.Refus."""
    return lire_emprise(doc, oid, face)[0]


def courbe_ouverte(doc, oid):
    obj = doc.Objects.FindId(oid)
    return obj is not None and isinstance(obj.Geometry, rg.Curve) and not obj.Geometry.IsClosed


def refus(doc, oid, face, mode):
    """L'objet oid peut-il recevoir une disposition de ce mode ? Rend la raison, ou None."""
    try:
        pts = lire_emprise(doc, oid, face, mode == "ligne")[0]
        if mode == "ligne":
            E.ligne(pts, lambda r, i: (0, 0.1, 0.1), 1.0)
        elif not E.plan_local(pts)[5] and mode == "rangee":
            return PAS_UN_MUR
    except E.Refus as ex:
        return str(ex)
    return None


def refus_pose(doc, oid, face, variante):
    """Comme refus, et les places sont comptées avec les réglages de départ : None s'il en tient au moins une."""
    s = spec(variante)
    v = core.defaults_of(s["tabs"], s["general"])
    non = refus(doc, oid, face, v.get("mode"))
    if non:
        return non
    pts, trous, _f2 = lire_emprise(doc, oid, face, v.get("mode") == "ligne")
    v.update(emprise=[list(p) for p in pts], trous=[list(t) for t in trous], ouverte=int(courbe_ouverte(doc, oid)))
    return None if build(v, True) else u"rien n'y tient avec les passages habituels"


def famille(values):
    """Ce que pose une disposition, d'après ses éléments : "cadres", "vegetation", "luminaires" ou "mobilier" ; None si rien
    ne le dit (gabarits, blocs du dessin). Le bouton de cette famille rouvre l'objet."""
    import gdl_coches
    for src in [s for s, _p in gdl_coches.normaliser(values.get("coches"))] + [values.get("element_" + e) for e in ELEMENTS]:
        nom = _gen(src)
        if nom is not None:
            m = (registre().get(nom) or {}).get("module")
            return {"gdl_cadres": "cadres", "gdl_vegetation": "vegetation"}.get(m) or (
                "luminaires" if gdl_luminaires._texte(nom) in gdl_luminaires.noms() else "mobilier")
        if _groupe(src) is not None:
            return "mobilier"
    return None


def lire_lien(texte):
    """Lien mémorisé « id » ou « id|face » -> (id en texte, face ou None)."""
    t = (texte or "").strip()
    if "|" in t:
        a, b = t.split("|", 1)
        try:
            return a.strip(), int(b)
        except ValueError:
            return a.strip(), None
    return t, None


def ecrire_lien(oid, face=None):
    return "%s|%d" % (oid, face) if face is not None else str(oid)


def designer(doc, invite, plusieurs="Cet objet a plusieurs faces : cliquez la face à remplir", courbes=True, vide=False):
    """Désigne l'emprise : (id, face ou None), ou None si l'utilisateur renonce. Une courbe fermée ou une
    surface déjà sélectionnée est prise ; sur une polysurface ou un volume, on clique la face voulue
    (ou Ctrl+Maj+clic avant de lancer la commande). vide : Entrée est acceptée, et rend False."""
    import Rhino.Input.Custom as ric

    def demander(texte, pre):
        go = ric.GetObject()
        go.SetCommandPrompt(texte)
        go.GeometryFilter = rdo.ObjectType.Curve | rdo.ObjectType.Surface if courbes else rdo.ObjectType.Surface
        go.SubObjectSelect = True
        go.GroupSelect = False
        go.EnablePreSelect(pre, True)
        go.DeselectAllBeforePostSelect = False
        go.AcceptNothing(vide)
        r = go.Get()
        if vide and r == Rhino.Input.GetResult.Nothing:
            return False
        if r != Rhino.Input.GetResult.Object or go.ObjectCount < 1:
            return None
        ref = go.Object(0)
        face = None
        try:
            ci = ref.GeometryComponentIndex
            if ci.ComponentIndexType == rg.ComponentIndexType.BrepFace and ci.Index >= 0:
                face = int(ci.Index)
        except Exception:
            face = None
        return ref.ObjectId, face

    r = demander(invite, True)
    if not r:
        return r
    oid, face = r
    obj = doc.Objects.FindId(oid)
    g = obj.Geometry if obj is not None else None
    if face is None and isinstance(g, (rg.Brep, rg.Extrusion)):
        b = g if isinstance(g, rg.Brep) else g.ToBrep()
        if b is not None and b.Faces.Count > 1:   # volume pris en entier : quelle face ?
            doc.Objects.UnselectAll()
            doc.Views.Redraw()
            r = demander(plusieurs, False)
            if not r:
                return None
            oid, face = r
    return oid, face


def _relatif(pts, o):
    return [[round(x - o[0], 6), round(y - o[1], 6), round(z - o[2], 6)] for (x, y, z) in pts]


def _seme_libre(values):
    return values.get("mode") == "semis" and (values.get("repartition") or "aleatoire") == "aleatoire"


def _reporter(values, pts, trous, f):
    """Le contour a changé de forme : nouvelle emprise, dans le repère f de l'objet. Un semis au hasard garde le contour de son premier
    tirage (« depart »), pour que ses éléments restent en place (gdl_constance)."""
    avant, neuve = values.get("emprise") or [], C.dans(f, pts)
    d = values.pop("depart", None)
    if _seme_libre(values):
        graine = int(values.get("graine") or 0)
        ref = d["emprise"] if d and d.get("graine") == graine else avant if d is None else neuve    # autre tirage demandé : semis neuf
        if ref and not C.pareil(ref, neuve, 2e-5):
            values["depart"] = {"emprise": ref, "graine": graine}
    values["emprise"] = neuve
    values["trous"] = [C.dans(f, t) for t in trous]


def _semis(values, poly, o, ex, ey, n, proportions, densite, distance, marge, graine, maximum, var_taille, rotation, var_rotation, rayons, recouvrement):
    """Semis au hasard d'une emprise retouchée : (éléments, numéros). Ceux du premier tirage encore dedans restent en place ; les vides sont
    complétés. None si le premier contour ne peut pas servir."""
    if (values["depart"] or {}).get("graine") != graine:
        return None
    try:
        o0, ex0, ey0, n0, poly0, _d = E.plan_local(values["depart"]["emprise"], bool(values.get("retourner", 0)))
    except (E.Refus, KeyError, TypeError):
        return None
    if E._dot(n0, n) < 0.999:
        return None
    base = E.semis(poly0, proportions, "aleatoire", densite, distance, marge, graine, maximum, 0.0, var_taille, rotation, var_rotation, None, rayons, recouvrement)
    if not base:
        return None
    ici = lambda q: (lambda p: (E._dot(E._sub(p, o), ex), E._dot(E._sub(p, o), ey)))(E.vers_3d(o0, ex0, ey0, q[0], q[1]))
    depart = [ici((b[1], b[2])) + (b[0],) for b in base]
    dmin = max(0.01, distance)
    besoins = dict((t, max(marge, rayons[t])) for t in range(len(proportions)) if proportions[t] > 0)
    borne = int(maximum or 0) or 20000
    cible, cible0 = [min(borne, int(round(E.borner("densite", densite) * abs(E.aire(q))))) for q in (poly, poly0)]
    tot = sum(max(0.0, p) for p in proportions) or 1.0
    nombres = dict((t, int(round(cible * p / tot))) for t, p in enumerate(proportions) if p > 0)       # comme E.semis
    gardes, neufs = C.suite(S.Zone([poly]), depart, besoins,
                            lambda a, b: max(dmin, (rayons[a] + rayons[b]) * (1.0 - recouvrement)), graine, maximum=borne, nombres=nombres,
                            case=math.sqrt(abs(E.aire(poly0)) / max(1, cible0)))
    out, nums = [], []
    for i in sorted(gardes):
        out.append((base[i][0], gardes[i][0], gardes[i][1]) + tuple(base[i][3:]))
        nums.append(i)
    for x, y, t, _b, num in neufs:
        rng = random.Random(int(C.hasard(graine, *num) * 2147483647))    # sous 2^31 : au-delà, IronPython change de graine à chaque lancement
        s = E.borner("taille", 1.0 + (rng.uniform(-1, 1) * var_taille if var_taille else 0.0))
        out.append((t, x, y, E.borner("rotation", rotation + (rng.uniform(-1, 1) * var_rotation if var_rotation else 0.0)), s))
        nums.append(100000 + int(C.hasard(graine, 5, *num) * 1e6))
    return out, nums


def apres_options(values, doc):
    import gdl_dispositions as GD
    values = R.resoudre_selections(doc, values, ["element_" + e for e in ELEMENTS] +
                                   [t + SEP + r for t in ensembles(values) for r in GD.tous_les_roles(t)])
    if values is None:
        return None
    # régénération : la courbe d'emprise a pu changer depuis la pose
    cid, face = lire_lien(values.get("courbe_id"))
    if cid:
        try:
            import System
            ligne = values.get("mode") == "ligne"
            pts, trous, _f2 = lire_emprise(doc, System.Guid(cid), face, ligne)
            values["ouverte"] = int(ligne and courbe_ouverte(doc, System.Guid(cid)))
            _reporter(values, pts, trous, gdl_suivi.repere_de(values))
        except E.Refus:
            pass  # courbe, surface ou face disparue : on garde le contour mémorisé
        except Exception as ex:
            print("Disposition : emprise non relue (%s)" % ex)
        values["suit"] = 1      # posée avant de suivre son contour : ses réglages changent, donc elle est refaite et reçoit le lien
    return values


# ----------------------------------------------------------------------------
# La disposition suit son contour (gdl_suivi)
# ----------------------------------------------------------------------------
def _textes(values):
    """Le lien, écrit avec les réglages à chaque pose et à chaque modification."""
    if not values.get("courbe_id"):
        return {}
    f = gdl_suivi.repere_de(values)
    return dict(gdl_suivi.textes(sc.doc, [values["courbe_id"]], gdl_suivi.repere(sc.doc, f, f[3])), **{LIEN_COURBE: values["courbe_id"]})


def _refaire(doc, obj, liens, pose):
    values = json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")
    guid, face = gdl_suivi.separer(liens[0])
    mode = values.get("mode") or "serre"
    try:
        pts, trous, face = lire_emprise(doc, guid, face, mode == "ligne")
        non = refus(doc, guid, face, mode)
        if non:
            raise E.Refus(non)
    except E.Refus as ex:
        raise gdl_lien.Refus(u"%s" % ex)
    f0 = gdl_suivi.lire_repere(doc, pose) or gdl_suivi.repere_de(values)
    f, bloc = C.raccorder(values.get("emprise") or [], pts, f0)
    if bloc and not C.pareil([C.dans(f, t) for t in trous], values.get("trous") or [], 1e-3):
        bloc = False
    if not bloc:                       # déplacé ou tourné en bloc : la disposition part avec lui, telle quelle
        f = f0
        values["ouverte"] = int(mode == "ligne" and courbe_ouverte(doc, guid))
        _reporter(values, pts, trous, f)
    values["courbe_id"], values["suit"] = liens[0], 1
    gdl_suivi.ranger_repere(values, f)
    spec_ = spec(None, values)
    attr = obj.Attributes.Duplicate()
    core._tag(attr, spec_, values)
    xf = gdl_suivi.repere(doc, f, f[3])
    if bloc:
        return gdl_lien._remplacer(doc, obj, obj.InstanceDefinition.Index, xf, attr)
    new_id = gdl_suivi.refaire_bloc(doc, obj, gdl_suivi.nom_definition(doc, spec_, values), spec_["dialog_title"],
                                    lambda: core.geometries(doc, spec_, values), xf, attr)
    if new_id is None:
        raise gdl_lien.Refus(_dernier["msg"] or "rien ne tient dans l'emprise")
    return new_id


def prendre_lien(doc, curve_ids=None):
    """Appelé par gdl_lien : les dispositions dont le contour a changé sont refaites."""
    return gdl_suivi.prendre(doc, curve_ids, ID, lambda o: [t for t in [(o.Attributes.GetUserString(LIEN_COURBE) or "").strip()] if t],
                             _refaire, u"la disposition")


INVITES = {None: "Emprise : courbe fermée, surface plane ou face d'un volume à remplir",
           "ligne": "Courbe le long de laquelle poser, ouverte ou fermée (au plafond pour des suspensions)",
           "rangee": "Mur : cliquez sa face, ou un contour fermé tracé dessus"}


def creer(spec_, cid=None, values=None):
    """cid : emprise déjà désignée — (id, face ou None) pour le pilotage sans fenêtre, ou l'identifiant ou le
    lien « id|face » d'un objet déjà posé (« Changer de type… ») ; sinon on la demande. values : réglages repris."""
    doc = sc.doc
    values = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    mode = values.get("mode")
    if cid is None:
        choix = designer(doc, INVITES.get(mode, INVITES[None]))
    elif isinstance(cid, (tuple, list)):
        choix = (cid[0], cid[1])
    else:
        choix = lire_lien(str(cid))
    if not choix:
        return None
    oid, face = choix
    if not isinstance(oid, System.Guid):    # lien relu : texte
        oid = System.Guid(str(oid))
    try:
        pts, trous, face = lire_emprise(doc, oid, face, mode == "ligne")
        o = tuple(sum(p[c] for p in pts) / len(pts) for c in range(3))
        non = refus(doc, oid, face, mode)
        if non:
            raise E.Refus(non)
    except E.Refus as ex:
        rs.MessageBox("Disposition impossible : %s" % ex, 0, "Disposition dans une emprise")
        return None
    values["ouverte"] = int(courbe_ouverte(doc, oid))
    values["emprise"] = _relatif(pts, o)
    values["origine"] = [round(c, 6) for c in o]
    values["trous"] = [_relatif(t, o) for t in trous]
    values["courbe_id"] = ecrire_lien(oid, face)
    if trous:
        print("Disposition : la surface a %d trou(s) ; rien n'y sera posé." % len(trous))
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    values = spec_["apres_options"](values, doc)
    if values is None:
        return None
    M.remettre_bornes()
    idx, _name = core.ensure_definition(doc, spec_, values)
    if _dernier["msg"]:
        print("Disposition : " + _dernier["msg"])
    print("Disposition : %d éléments (%d blocs différents), %.1f s." % (_dernier["n"], _dernier.get("defs", 0), _dernier["t"]))
    k = core.unit_factor(doc)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    new_id = gdl_suivi.signer(doc, doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), attr))
    doc.Views.Redraw()
    return new_id


def _constrain(values, changed=""):
    mod = values.get("modulation")
    if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("cables") \
            and not mod.get("liens"):  # onglet laissé tel quel : même bloc que sans lui
        values = dict(values)
        values.pop("modulation")
    values = _contraindre_ensembles(values, changed)
    if (values.get("mode") or "serre") == "serre" and [n for n in gdl_plan.TRAME if values.get(n)]:
        if changed == "strategie" and values.get("strategie") != "grille":     # une autre stratégie n'a pas de rangs réglés
            values.update((n, 0) for n in gdl_plan.TRAME)
        else:                                                                  # des rangs réglés font une grille
            values["strategie"] = "grille"
    return values


def _coches_vegetation():
    """Cochés au départ de la variante Végétation : le premier sujet de chacune des trois premières
    familles de la branche végétation (un arbre, un arbuste, un buisson…), plus nombreux à mesure
    qu'ils sont petits. Vide si la branche n'est pas chargée (gabarits A et B)."""
    fams, ordre = {}, []
    for n, e in sorted(registre().items(), key=lambda x: (x[1].get("ordre", 0), x[0])):
        if e.get("module") != "gdl_vegetation":
            continue
        if e["famille"] not in fams:
            fams[e["famille"]] = n
            ordre.append(e["famille"])
    out = [[GEN + fams[f], float(2 ** i)] for i, f in enumerate(ordre[:3])]
    return out or None


def spec(preset=None, values=None):
    """values : réglages d'un objet posé, pour que la fenêtre porte aussi ceux des ensembles qu'il répète."""
    base = dict(PRESETS.get(preset or "", {}))
    types = ensembles(dict(base, **(values or {})))
    base["forme_table"] = next((t for t in types if t in TABLES), "table_rect")
    types = _reglables(types)
    tabs = _onglets_ensembles(types) + _tabs()
    if preset == "vegetation":
        base["coches"] = _coches_vegetation()
    for _t, ps in tabs:
        for p in ps:
            if p.name in base:
                p.default = base[p.name]
    return {
        "id": ID, "name": FAMILLE, "dialog_title": "Options : disposition dans une emprise",
        "general": [], "tabs": tabs, "constrain": _constrain, "build": build, "creer": creer,
        "roles": tuple("element_" + e for e in ELEMENTS), "version": VERSION,
        "apres_options": apres_options, "texte_utilisateur": _textes, "modulation": cibles, "habillage": lambda s: _habiller(s, types),
        "meta": {"source": "Curiosity : disposition serrée ou en semis dans une emprise", "licence": "CC BY 4.0"},
    }


def familles():
    """Entrées du sélecteur, une par usage, chacune dans la catégorie de ce qu'elle pose (gdl_catalogue.DISPOSITIONS)."""
    import gdl_catalogue
    out = {}
    for v, lab in VARIANTES:
        out.setdefault(gdl_catalogue.DISPOSITIONS[v], {}).setdefault(FAMILLE, []).append(
            (lab, PREFIX + v, None, "Essentiel", "Curiosity"))
    return out
