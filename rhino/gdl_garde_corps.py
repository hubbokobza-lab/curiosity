# -*- coding: utf-8 -*-
"""Garde-corps posé le long d'une courbe Rhino.

Dans Archicad, le garde-corps est un outil : il place ses composants (poteaux, main courante,
lisses, panneaux) et leur passe sa géométrie par des globales RAILING* (gdl/hote.py). Ici,
on fait de même : chaque rôle (poteau, main courante, lisse, panneau, barreau) est un bloc réparti le
long de la courbe. Réglage « Sur une courbe » : « Suivre la courbe » cintre panneaux, lisses et blocs sur le
tracé exact (gdl_garde_corps_courbe) ; « Facettes droites » découpe la courbe en polyligne et pose chaque
élément droit (gdl_repartition), comme avant la 0.5.2. Par défaut, ce bloc est le composant GDL
de la bibliothèque (Bibliothèque Objets 27 / 1.9 Garde-corps 27) exécuté avec son contexte d'hôte ;
on peut le remplacer par n'importe quel bloc du modèle ou par une géométrie sélectionnée.
L'ensemble forme un seul bloc, éditable comme les autres objets de Curiosity (commande Curiosity,
objet sélectionné).

Le tracé est stocké dans les paramètres de l'objet, en mètres, relatif au point d'insertion (« courbe » :
la polyligne ; « courbe_exacte » : la courbe elle-même, None si c'est une polyligne) : déplacer ou tourner le bloc déplace le garde-corps, modifier ses options
le reconstruit sur le même tracé.
"""
from __future__ import division, print_function, absolute_import
import math, os, sys, json, unicodedata
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_core as core
from gdl_core import P
import gdl_lib
import gdl_scene
import gdl_repartition as R
import gdl_modulation as M
import gdl_garde_corps_courbe as GC
import garde_corps_plan as GP
import garde_corps_normes as GN
import garde_corps_pieces as GF
import garde_corps_habillage
import gdl_matieres as GM
import gdl_finitions as FI
import gdl_teintes as T
import gdl_ferronnerie as FE
from gdl_maillage_leger import maillage_leger
from gdl import hote

ID = "GARDE-CORPS"
PREFIX = ID + ":"
CATEGORIE = "Garde-corps"
# Version du générateur : à monter à chaque correction de la géométrie (le nom des blocs change, un
# garde-corps posé avant est reconstruit à sa prochaine modification).
# 2 : poteaux répartis le long d'une courbe libre (plus un poteau par sommet du découpage) ;
#     panneaux qui suivent la pente du tracé.
# 3 : barreaux arrêtés sous la main courante (bosses du type Fonte).
# 4 : bloc quelconque par rôle (gdl_ajuste_bloc) ; lisse en bloc cisaillée selon la pente.
# 5 : panneaux, lisses, barreaux et blocs suivent la courbe (gdl_garde_corps_courbe).
# 6 : ronds en vrais cylindres et sphères, petits ornements simplifiés (garde_corps_pieces), maillage de rendu
#     propre aux pièces (maillage_leger).
# 7 : main courante et lisses rondes sur une ligne brisée : un cylindre par tronçon, coupé d'onglet.
# 8 : dernier poteau toujours au bout du tracé (gdl_repartition.le_long) ; un objet refermé est refait quand on le valide.
VERSION = "9"

# Composants Archicad (nom de l'objet -> libellé). Poteau profilé et garde-corps profilé demandent
# un profil complexe Archicad (REQUEST « Profile_default_boundingbox ») : non proposés.
POTEAUX = [("Poteau de garde-corps 27", "Poteau de garde-corps"), ("Poteau fer coulé 27", "Poteau fer coulé"),
           ("Poteau par révolution 27", "Poteau par révolution"), ("Pilastre 27", "Pilastre"),
           (FE.POTEAU, "Fer carré")]
LISSES = [("Lisse 27", "Lisse"), ("Lisse profilée 27", "Lisse profilée"), (FE.MAIN, "Fer plat mouluré")]
PANNEAUX = [("Panneau de garde-corps 27", "Panneau de garde-corps"), ("Panneau de mur 27", "Panneau de mur"),
            (FE.MOTIF, "Ferronnerie")]
AUCUN = ""
SANS = R.SANS       # « Aucun » dans la liste d'un élément : retiré, quel que soit le composant par défaut
COMPOSANTS = set(n for n, _l in POTEAUX + LISSES + PANNEAUX if n not in FE.NOMS)       # pièces d'Archicad
ROLES = ("poteau", "main_courante", "lisse", "panneau", "barreau")
# N'importe quel bloc à la place du composant : réglage « <rôle>_src » (Par défaut, un bloc du fichier,
# ou « Bloc du dessin… »). Par défaut : le composant réglé sous « <rôle> » (type choisi, avancé).
SOURCES = [("poteau", "Poteaux"), ("barreau", "Barreaux"), ("panneau", "Panneaux"),
           ("main_courante", "Main courante"), ("lisse", "Lisses intermédiaires")]
ETIRER_Z, TEL_QUEL = "etirer", "tel_quel"
SUIVRE, FACETTES = "suivre", "facettes"
NORME, MAIN = "norme", "main"    # hauteur, barreaux et lisses : calculés d'après la norme, ou réglés à la main
AUTRE = "gdl"  # onglet Variation : paramètre du composant GDL
G = R.GDL

# Types proposés dans le sélecteur : réglages de départ (tout reste modifiable dans les options)
PRESETS = {
    "Panneaux": {"panneau": G + "Panneau de garde-corps 27"},
    "Lisses": {"panneau": AUCUN, "nb_lisses": 9},
    "Barreaux": {"panneau": AUCUN, "barreau": G + "Poteau de garde-corps 27", "nb_lisses": 1, "espacement": 0.145},
    "Fonte": {"poteau": G + "Poteau fer coulé 27", "main_courante": G + "Lisse profilée 27", "panneau": AUCUN,
              "barreau": G + "Poteau fer coulé 27", "nb_lisses": 1, "entraxe": 1.2, "espacement": 0.115},
}
PRESETS.update(FE.presets(G))
VIGNETTE = {"Panneaux": "Panneau de garde-corps 27", "Lisses": "Lisse 27", "Barreaux": "Poteau de garde-corps 27",
            "Fonte": "Poteau fer coulé 27"}


def _general():
    """Au-dessus des onglets, toujours visible : ce que la norme dit du garde-corps réglé."""
    import gdl_fenetre as F
    return [F.constat("constat", "Norme garde-corps", constat, 620)]


def _vignette(role):
    """Aperçu d'un composant dans le choix de bloc : exécuté avec un contexte d'hôte type."""
    def f(nom):
        ctx = {"poteau": hote.poteau(1.0), "barreau": hote.poteau(1.0, hote.POST_BALUSTER),
               "panneau": hote.panneau(1.0, 0.1, 0.9),
               "lisse": hote.lisse([(0, 0, 0), (1, 0, 0)], hote.RAILING_RAIL),
               "main_courante": hote.lisse([(0, 0, 0), (1, 0, 0)], hote.RAILING_TOPRAIL)}.get(role)
        if nom not in COMPOSANTS:
            ctx = None  # autre objet Curiosity : contexte par défaut
        return _run(nom, ctx)
    return f


def source(values, role):
    """Élément posé pour un rôle : le bloc choisi (« <rôle>_src »), sinon le composant par défaut."""
    s = values.get(role + "_src") or ""
    if s == SANS:
        return AUCUN
    return s if R.nature(s)[0] == "bloc" else (values.get(role) or "")


NOM_OBJET, MASCULIN = u"Garde-corps", True      # phrases de gdl_bloc_source
LIBELLES_ROLES = {"poteau": u"poteaux", "barreau": u"barreaux", "panneau": u"panneaux", "main_courante": u"main courante",
                  "lisse": u"lisses"}


def blocs_sources(values):
    """{rôle: "bloc:Nom"} des blocs du dessin que le garde-corps emploie vraiment (gdl_bloc_source)."""
    return dict((r, source(values, r)) for r in ROLES if R.nature(source(values, r))[0] == "bloc"
                and (r != "lisse" or int(values.get("nb_lisses") or 0) > 0))


def refaire_blocs(doc, obj):
    """Garde-corps refait depuis ses blocs actuels, à sa place, réglages et lien avec sa courbe gardés : tailles recalées,
    copies cintrées refaites. Rend (identifiant, "") ou (None, raison)."""
    import gdl_bloc_source
    return gdl_bloc_source.reposer(doc, obj, spec(), json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))


def retire(values, role):
    return values.get(role + "_src") == SANS


TOUT_RETIRE = "Tous les éléments du garde-corps sont retirés : il ne reste rien à poser. En garder au moins un (onglet Éléments)."


def _rien(values):
    """Vrai si aucun rôle ne laisse d'élément à poser (un bloc encore à désigner compte)."""
    return not any(not retire(values, r) and (values.get(r + "_src") or values.get(r))
                   and (r != "lisse" or int(values.get("nb_lisses") or 0) > 0) for r in ROLES)


def _source_variee(values):
    return source(values, values.get("loi_role") or "")


def _choix_source(role, libelle, blocs):
    opts = [("", "Par défaut"), (SANS, "Aucun")] + [(R.BLOC + n, "Bloc « %s »" % n) for n in blocs]
    opts.append((R.SELECTION + role, "Bloc du dessin… (à désigner après OK)"))
    return P(role + "_src", libelle, "choice", "", options=opts)


def _tabs():
    import gdl_fenetre as F
    import gdl_ajuste_bloc as AB
    A = core.avance
    try:
        blocs = R._blocs_du_modele(sc.doc) if sc.doc is not None else []
    except Exception:
        blocs = []
    return [
        ("Tracé", [
            P("usage", "Bâtiment", "choice", GN.HABITATION, options=list(GN.USAGES)),
            P("hauteur_mode", "Hauteur", "choice", NORME,
              options=[(NORME, "Celle que la norme exige"), (MAIN, "Réglée à la main")]),
            P("hauteur", "Hauteur du garde-corps", "length", 1.0, 0.3, 3.0),
            P("entraxe", "Écart maximal entre poteaux", "length", 1.5, 0.2, 10.0),
            P("poteaux_sommets", "Un poteau à chaque angle", "bool", 1),
            P("sur_courbe", "Sur une courbe, panneaux et lisses", "choice", SUIVRE,
              options=[(SUIVRE, "Suivent la courbe (cintrés)"), (FACETTES, "Facettes droites entre poteaux")]),
            P("aide_courbe", "Verre : un panneau cintré n'est pas le même produit qu'un panneau plan ; il se fabrique "
              "sur mesure.", "title"),
            A(P("support", "Muret ou seuil sous le tracé : hauteur", "length", 0.0, 0.0, 3.0)),
            A(P("marche_h", "Marche ou estrade proche : hauteur (0 : aucune)", "length", 0.0, 0.0, 3.0)),
            A(P("marche_d", "Marche ou estrade proche : distance", "length", 0.0, 0.0, 10.0)),
        ]),
        ("Éléments", [_choix_source(r, lab, blocs) for r, lab in SOURCES] + [
            P("aide_bloc", AB.CONVENTION + ". X suit la courbe, dans le sens où elle est tracée ; Y va vers sa gauche.", "title"),
            P("aide_bloc_long", "Main courante, lisse : dessiner le profil couché, longueur selon X. Il est étiré sur toute sa "
              "portion, d'un angle à l'autre, puis cintré sur la courbe : un ornement s'allonge avec lui.", "title"),
            F.schema_bloc("schema_bloc", "Axes du bloc", "poteau, barreau, panneau", "main courante, lisse"),
            P("repartition", "Barreaux et lisses", "choice", NORME,
              options=[(NORME, "Espacés d'après les vides admis"), (MAIN, "Réglés à la main")]),
            P("nb_lisses", "Nombre de lisses intermédiaires", "int", 0, 0, 40),
            P("espacement", "Écart entre barreaux, d'axe en axe", "length", 0.11, 0.05, 1.0),
        ] + [A(x) for x in [
            F.choix_bloc("poteau", "Poteaux par défaut", POTEAUX, _vignette("poteau"), "Aucun poteau",
                         G + "Poteau de garde-corps 27"),
            F.choix_bloc("barreau", "Barreaux par défaut", POTEAUX, _vignette("barreau"), "Aucun barreau", AUCUN),
            F.choix_bloc("panneau", "Panneaux par défaut", PANNEAUX, _vignette("panneau"), "Aucun panneau", AUCUN),
            F.choix_bloc("main_courante", "Main courante par défaut", LISSES, _vignette("main_courante"), "Aucune",
                         G + "Lisse 27"),
            F.choix_bloc("lisse", "Lisses intermédiaires par défaut", LISSES, _vignette("lisse"), None,
                         G + "Lisse 27"),
            P("bloc_hauteur", "Poteau ou barreau en bloc", "choice", ETIRER_Z,
              options=[(ETIRER_Z, "Étiré à la hauteur du garde-corps"), (TEL_QUEL, "Gardé à sa taille")]),
            P("ajustement", "Bloc de panneau dans sa travée", "choice", AB.ETIRER, options=list(AB.MODES)),
        ]]),
        ("Motif", FE.champs()),
        ("Finitions", [
            P("panneau_bas", "Garde au sol des panneaux", "length", 0.05, 0.0, 3.0),
            P("panneau_retrait", "Jour sous la main courante", "length", 0.1, 0.0, 3.0),
            P("z_lisses", "Hauteur de la lisse basse", "length", 0.07, 0.0, 3.0),
            T.marquer(P("vitrage", "Panneaux : verre", "choice", "vitrage", options=[c[:2] for c in FI.GARDE_CORPS]), FI.couleur),
        ]),
    ]


HAUTEUR_MODULEE = (0.3, 3.0)  # mêmes limites que le réglage « Hauteur du garde-corps »
GENERATEUR = "garde-corps"  # rôle des réglages du générateur lui-même dans la modulation
ROLES_VARIABLES = [("poteau", "Poteaux"), ("barreau", "Barreaux"), ("panneau", "Panneaux")]
# Hauteur et altitude des éléments : réglées par le générateur (poteaux, barreaux et panneaux
# tiennent entre le sol, les lisses et la main courante). Les moduler élément par élément donnait un
# garde-corps faux (poteaux qui dépassent la main courante ou ne l'atteignent pas, pièces qui
# flottent) : seule la prise « Hauteur » du garde-corps les fait varier, et tout suit.
HORS_CIBLES = ("echelle", "echelle_z", "decalage_z", "zzyzx")
_ignores = set()


def cibles(values):
    """Ce que la modulation peut faire varier : pour chaque rôle posé élément par élément, les
    transformations (tout bloc) puis les paramètres numériques de son composant GDL."""
    import gdl_fenetre as F
    out = []
    for role, lab in ROLES_VARIABLES:
        src = source(values, role)
        t, nom = R.nature(src)
        if not t:
            continue
        params = [M.cible(n, l, **_sans_unite(M.BORNES_TRANSFO.get(n))) for n, l in R.TRANSFORMATIONS]
        if t == "gdl":
            base = _base(values)
            for n, l in F.parametres_numeriques(nom):
                v = base(role, n)
                entier = isinstance(v, int) or (n[:1] == "i" and n[1:2].isupper())
                params.append((n, l, M.bornes_auto(v, entier)))
        out.append((role, lab, [c for c in params if c[0].lower() not in HORS_CIBLES]))
    # « des entrées partout » : réglages du générateur évalués le long du tracé (bornes : un garde-corps
    # courant, de 90 cm à 1,20 m, par pas de 5 cm)
    out.append((GENERATEUR, "Garde-corps", [M.cible("hauteur", "Hauteur", 0.9, 1.2, 0.05, unite="m")]))
    return out


def _sans_unite(b):
    """Bornes -> arguments de M.cible (mini, maxi, pas, entier, unite)."""
    b = b or {"min": 0.0, "max": 1.0}
    return {"mini": b["min"], "maxi": b["max"], "pas": b.get("pas", 0.0), "entier": b.get("entier", False),
            "unite": b.get("unite", "")}


def _base(values):
    """Valeur réglée d'un paramètre de composant GDL (son défaut), pour la modulation additive."""
    def f(role, param):
        t, nom = R.nature(source(values, role))
        if t != "gdl":
            return None
        part = gdl_lib.library().find(nom)
        v = part.params.defaults.get(param.lower()) if part is not None else None
        return v if isinstance(v, (int, float)) else None
    return f


def lois(values):
    """Ancienne loi de l'onglet Variation (remplacé par Modulation le 05/12/2026) : lue pour les
    garde-corps posés avant, convertie en modulation à la prochaine ouverture des options."""
    role = values.get("loi_role") or ""
    param = values.get("loi_param") or ""
    if param == AUTRE:
        param = (values.get("loi_param_gdl") or "").strip()
    if not role or not param:
        return []
    return [{"role": role, "param": param, "type": values.get("loi_type") or "lineaire",
             "a": values.get("loi_a", 0.0), "b": values.get("loi_b", 1.0), "pas": values.get("loi_pas", 0.0),
             "points": values.get("loi_graphe"), "periodes": values.get("loi_periodes", 1.0),
             "attracteur": [values.get("loi_x", 0.0), values.get("loi_y", 0.0), 0.0],
             "rayon": values.get("loi_rayon", 1.0), "graine": values.get("loi_graine", 0)}]


# ----------------------------------------------------------------------------
# Composants GDL
# ----------------------------------------------------------------------------
def _run(nom, ctx, parametres=None):
    """Exécute un composant avec son contexte d'hôte -> [(géométrie, couleur, kind)] en mètres.
    parametres : valeurs imposées à des paramètres du composant (loi de variation)."""
    if nom in FE.NOMS:
        return FE.executer(nom, ctx, parametres)
    lib = gdl_lib.library()
    part = lib.find(nom)
    if part is None:
        print("Garde-corps : composant « %s » introuvable dans la bibliothèque." % nom)
        return []
    from gdl.interp import Interpreter
    scene = Interpreter(lib).run_part(part, overrides=parametres or None, hote=ctx)
    # Les composants tracent parfois un tube vide (un seul point utile : extrémité non dessinée) :
    # rien à convertir, ce n'est pas un échec.
    scene.shapes = [s for s in scene.shapes
                    if not (s.kind == "tube" and len(set(tuple(q[:3]) for q in s.params["path"][1:-1])) < 2)]
    geos, failed = _convertir(scene.shapes)
    if failed or scene.report["errors"]:
        print("Garde-corps %s : %d formes, non converties %s, erreurs %d"
              % (nom, len(scene.shapes), failed, len(scene.report["errors"])))
    return [g for g in geos if g[2] != "guide"]


class _Scene(object):
    """Une seule forme, au format attendu par gdl_scene.scene_to_geometry."""
    def __init__(self, forme):
        self.shapes = [forme]


_FORMES = {}      # clé d'une forme -> (pièces ramenées à l'origine, échecs), le temps de la commande


def _convertir(formes):
    """Formes GDL -> ([(géométrie, couleur, kind)], échecs). Chacune est d'abord allégée (garde_corps_pieces) ; une forme
    déjà convertie, à une autre hauteur ou dans un autre poteau, est recopiée."""
    out, echecs = [], {}
    if len(_FORMES) > 400:
        _FORMES.clear()
    for s in formes:
        cle, (x, y, z) = GF.cle(s), GF.position(s)
        if cle not in _FORMES:
            legere = GF.alleger(s)
            geos, rate = gdl_scene.scene_to_geometry(_Scene(legere))
            if legere is not s and (rate or not all(_ferme_ou_courbe(g[0]) for g in geos)):
                geos, rate = gdl_scene.scene_to_geometry(_Scene(s))      # forme d'origine
            for g in geos:
                g[0].Translate(rg.Vector3d(-x, -y, -z))
            _FORMES[cle] = geos, rate
        geos, rate = _FORMES[cle]
        for g, rgb, kind in geos:
            g = g.Duplicate()
            g.Translate(rg.Vector3d(x, y, z))
            out.append((g, rgb, kind))
        for k, n in rate.items():
            echecs[k] = echecs.get(k, 0) + n
    return out, echecs


def _ferme_ou_courbe(g):
    return g.IsValid and (not isinstance(g, rg.Brep) or g.IsSolid)


def _maillage_cintre(doc, attr, rgb=None):
    maillage_leger(doc, attr, rgb)
    GC.sans_isocurves(doc, attr, rgb)


_EPAISSEUR = {}


def _epaisseur(source):
    """Hauteur (m) d'une main courante GDL sous sa ligne d'appui : la lisse est tracée sous les
    points qu'on lui donne. Mesurée une fois par composant sur une lisse droite de 1 m."""
    nom = R.nature(source)[1]
    if nom not in _EPAISSEUR:
        bb = rg.BoundingBox.Empty
        for g in _run(nom, hote.lisse([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], hote.RAILING_TOPRAIL)):
            bb.Union(g[0].GetBoundingBox(True))
        _EPAISSEUR[nom] = max(0.0, -bb.Min.Z) if bb.IsValid else 0.0
    return _EPAISSEUR[nom]


def _epaisseur_mc(doc, src, pose):
    """Hauteur de la main courante sous sa ligne : composant GDL mesuré, ou section d'un bloc (la plus
    petite de ses dimensions X et Z : l'autre devient la longueur, voir gdl_ajuste_bloc.barre)."""
    t = R.nature(src)[0]
    if t == "gdl":
        return _epaisseur(src)
    if t == "bloc":
        d = R.definition(doc, src)
        bb = _boite_m(d, pose.k) if d is not None else None
        if bb is not None:
            dg = bb.Diagonal
            return min(dg.X, dg.Z)
    return 0.0


# ----------------------------------------------------------------------------
# Norme : mesures du garde-corps réglé (règles dans garde_corps_normes)
# ----------------------------------------------------------------------------
def _sections(values, doc):
    """Sections des éléments posés : {rôle: dimensions}, et ce qu'on ne sait pas juger."""
    out, reserves = {}, []
    blocs = []
    for role, table in (("poteau", GN.MONTANTS), ("barreau", GN.MONTANTS), ("lisse", GN.LISSES),
                        ("main_courante", GN.MAINS_COURANTES), ("panneau", {})):
        t, nom = R.nature(source(values, role))
        if not t or (role == "lisse" and not int(values.get("nb_lisses") or 0)):
            continue
        if t == "gdl" and nom == FE.MOTIF:
            out[role] = (0.0, 0.03)
            continue
        if t == "gdl" and (nom in table or role == "panneau"):
            out[role] = table.get(nom) or (0.0, GN.PROFONDEUR_PANNEAU)
            continue
        d = R.definition(doc, R.BLOC + nom) if t == "bloc" else None
        bb = _boite_m(d, core.unit_factor(doc)) if d is not None else None
        x, y, z = (bb.Diagonal.X, bb.Diagonal.Y, bb.Diagonal.Z) if bb is not None else (0.04, 0.04, 0.04)
        if role in ("poteau", "barreau") and d is not None:       # pièce du tour : le vide se mesure à son endroit le plus mince
            import gdl_tour_bloc
            mince = gdl_tour_bloc.largeur_mini(d)
            x, y = (mince, mince) if mince else (x, y)
        e = min(x, z)      # lisse en bloc : l'autre dimension devient la longueur
        out[role] = {"lisse": (e / 2.0, e / 2.0, y), "main_courante": (e, y)}.get(role, (x, y))
        blocs.append(dict(SOURCES)[role].lower())
    if blocs:
        reserves.append("vides et appuis propres aux éléments choisis (%s)" % ", ".join(blocs))
    return out, reserves


def _retrait_haut(values):
    """Jour laissé au-dessus des panneaux : aucun quand la main courante est retirée."""
    return 0.0 if retire(values, "main_courante") else float(values.get("panneau_retrait") or 0.0)


def _seules(values):
    """Vrai si les lisses remplissent seules le garde-corps (ni panneau, ni barreau). Un remplissage que l'utilisateur vient de
    retirer n'est pas remplacé par des lisses : il a demandé un vide, le constat le dit."""
    if any(retire(values, r) and values.get(r) for r in ("panneau", "barreau")):
        return False
    return bool(int(values.get("nb_lisses") or 0) > 0 and R.nature(source(values, "lisse"))[0]
                and not R.nature(source(values, "panneau"))[0] and not R.nature(source(values, "barreau"))[0])


def hauteurs_lisses(values, h, sections):
    """Hauteurs des lignes de lisses au-dessus du tracé. Main courante retirée : la lisse du haut la remplace."""
    n, z0 = int(values.get("nb_lisses") or 0), float(values.get("z_lisses") or 0.0)
    if n <= 0 or "lisse" not in sections:
        return []
    mc = sections.get("main_courante")
    if values.get("repartition") != NORME:
        return GN.lisses_avant(n, z0, h, bool(source(values, "main_courante")))
    libre = h - (mc[0] if mc else 0.0)
    if _seules(values):
        dessous, dessus, _p = sections["lisse"]
        sol = float(values.get("support") or 0.0)
        if mc:
            return GN.lisses_serrees(libre, dessous, dessus, sol)
        return GN.lisses_serrees(h - dessous - dessus, dessous, dessus, sol) + [round(h - dessus, 4)]
    return GN.lisses_egales(n, z0, libre)


def _longueurs(values, pts):
    """Longueurs des travées et (pente la plus faible, la plus forte) du tracé."""
    cumul, pentes = [0.0], []
    for a, b in zip(pts, pts[1:]):
        cumul.append(cumul[-1] + a.DistanceTo(b))
        pentes.append(abs(b.Z - a.Z) / max(1e-9, math.hypot(b.X - a.X, b.Y - a.Y)))
    if len(pts) < 2:
        return [], (0.0, 0.0)
    coupes = [0.0] + [cumul[i] for i in R.angles_vifs(pts)] + [cumul[-1]]
    posts = GP.poteaux(coupes, max(0.2, float(values.get("entraxe") or 1.5)), bool(values.get("poteaux_sommets", 1)))
    return [b - a for a, b in GP.troncons(posts, coupes)], (min(pentes), max(pentes))


def ferronne(values):
    """Vrai si la travée est remplie d'un motif de ferronnerie."""
    return R.nature(source(values, "panneau")) == ("gdl", FE.MOTIF)


def _jeu(values, sections):
    """De l'axe du poteau au bord du motif."""
    return sections.get("poteau", (0.0,))[0] / 2.0


def _motif(values, h, sections, longueurs, pentes, pas=False):
    """Le motif mesuré sur ses fers (ferronnerie_edit.mesure), ou le plus grand pas admis ; None s'il n'y a rien à mesurer."""
    bas, haut = float(values.get("panneau_bas") or 0.0), h - _retrait_haut(values)
    jeu = _jeu(values, sections)
    L = [x - 2 * jeu for x in longueurs or [1.5] if x - 2 * jeu > 0.05]
    if not ferronne(values) or haut - bas < 0.1 or not L:
        return None
    return (FE.E.pas_admis if pas else FE.E.mesure)(values, haut - bas, bas, L, pentes, float(values.get("support") or 0.0), int(not jeu))


def mesurer(values, h=None):
    """garde_corps_normes.Mesures du garde-corps réglé."""
    h = h0 = float(values.get("hauteur") or 1.0) if h is None else h
    s, reserves = _sections(values, sc.doc)
    longueurs, pentes = _longueurs(values, _points(values))
    mc, poteau, barreau = s.get("main_courante"), s.get("poteau", (0.0, 0.04)), s.get("barreau")
    zl = hauteurs_lisses(values, h, s)
    bas, haut = float(values.get("panneau_bas") or 0.0), h - _retrait_haut(values)
    b = None
    if barreau:
        pied = float(values.get("z_lisses") or 0.0) if zl else bas
        pas = max(0.05, float(values.get("espacement") or 0.11))
        vide = GN.vide_barreaux(longueurs or [1.5], pas, barreau[0], barreau[0] if retire(values, "poteau") else poteau[0])
        if "poteau" not in s and not retire(values, "poteau") and len(longueurs) > 1:     # rien à la place du poteau
            vide = max([vide] + [2.0 * L / (int(L / pas) + 1) - barreau[0] for L in longueurs])
        b = (vide, pied, h - (mc[0] if mc else 0.0))
    if M.lire(values.get("modulation"))["actif"] or lois(values):
        reserves.append("les éléments modulés")
    if not mc:       # la protection s'arrête en haut de ce qui reste
        hauts = [z + s["lisse"][1] for z in zl] + ([haut] if "panneau" in s and haut > bas else []) + ([b[2]] if b else [])
        h = max(hauts) if hauts else h
    return GN.Mesures(
        h, values.get("usage", GN.HABITATION), mc, [(z - s["lisse"][0], z + s["lisse"][1]) for z in zl],
        (bas, haut) if "panneau" in s and haut > bas else None, b,
        epaisseur=(mc or s.get("panneau") or poteau)[1], support=float(values.get("support") or 0.0),
        marche=(float(values.get("marche_h") or 0.0), float(values.get("marche_d") or 0.0)), pentes=pentes, reserves=reserves,
        motif=_motif(values, h0, s, longueurs, pentes))


def _calcules(values):
    """Réglages déduits de la norme : ceux que « Hauteur » et « Barreaux et lisses » laissent à l'outil."""
    v, out = dict(values), {}
    s = _sections(v, sc.doc)[0]
    if v.get("repartition") == NORME and "barreau" in s:
        lisse = float(v.get("z_lisses") or 0.0) + s["lisse"][1] if "lisse" in s else None
        voisin = s["barreau"][0] if retire(v, "poteau") else s.get("poteau", (0.0,))[0]
        out["espacement"] = GN.pas_barreaux(s["barreau"][0], voisin, lisse)
    v.update(out)
    if v.get("hauteur_mode") == NORME:
        sol = float(v.get("support") or 0.0)
        for _i in range(2):      # la hauteur change la place des lisses, donc les appuis
            out["hauteur"] = v["hauteur"] = max(0.3, round(GN.exigence(mesurer(v))[0] - sol, 3))
    if v.get("repartition") == NORME and ferronne(v):
        longueurs, pentes = _longueurs(v, _points(v))
        p = _motif(v, float(v.get("hauteur") or 1.0), s, longueurs, pentes, True)
        if p:
            out["fer_pas"] = v["fer_pas"] = p
            if v.get("hauteur_mode") == NORME:         # un motif resserré n'offre plus d'appui : la hauteur peut redescendre
                out["hauteur"] = max(0.3, round(GN.exigence(mesurer(v))[0] - float(v.get("support") or 0.0), 3))
    if v.get("repartition") == NORME and _seules(v):
        out["nb_lisses"] = len(hauteurs_lisses(v, float(v.get("hauteur") or 1.0), s))
    return out


CALCULE = "calcule"        # derniers réglages calculés, gardés avec l'objet : un autre chiffre vient de l'utilisateur


def appliquer_norme(values, changed=""):
    """Réglages calculés mis à jour. Un chiffre tapé par l'utilisateur est gardé : son réglage passe « à la main »."""
    v = dict(values)
    for c in ("constat", "schema_bloc"):
        v.pop(c, None)               # affichage, pas des réglages
    if changed in ("poteau", "main_courante") and not v.get(changed) and not v.get(changed + "_src"):
        v[changed + "_src"] = SANS       # « Aucun » choisi dans les réglages avancés : même effet que dans la liste
    if changed == "fer_modele":
        v.update(FE.E.depart(v["fer_modele"]))
    avant, k = v.get(CALCULE) or {}, core.unit_factor(sc.doc)
    departs = [p for p in PRESETS.values()]

    def calcule(c):
        x = float(v.get(c) or 0.0)
        # champ de longueur à une décimale : dans un document en mètres, 0,145 y devient 0,1
        d = x * k
        if abs(x - avant[c]) < 5e-4 or (c != "nb_lisses" and abs(d - round(d, 1)) < 1e-6 and abs(d - avant[c] * k) <= 0.05 + 1e-9):
            return True
        return c != changed and any(abs(x - p[c]) < 5e-4 for p in departs if c in p)     # type changé : son départ
    for mode, champs in (("hauteur_mode", ("hauteur",)), ("repartition", ("espacement", "nb_lisses", "fer_pas"))):
        if v.get(mode) == NORME and changed != mode:
            utiles = [c for c in champs if c in avant and (c != "espacement" or R.nature(source(v, "barreau"))[0])
                      and (c != "nb_lisses" or _seules(dict(v, nb_lisses=1))) and (c != "fer_pas" or ferronne(v))]
            if not all(calcule(c) for c in utiles):
                v[mode] = MAIN
    v[CALCULE] = _calcules(v)
    v.update(v[CALCULE])
    if not v[CALCULE]:
        v.pop(CALCULE)
    return v


def constat(values):
    """La phrase affichée au-dessus des onglets."""
    if _rien(values):
        return TOUT_RETIRE
    if not values.get("usage", GN.HABITATION):
        return GN.phrase(GN.bilan(GN.Mesures(1.0, GN.SANS)))
    return GN.phrase(GN.bilan(mesurer(values)))


def _points(values):
    pts = [rg.Point3d(*q) for q in values.get("courbe") or []]
    out = []
    for p in pts:  # sommets confondus retirés
        if not out or out[-1].DistanceTo(p) > 1e-6:
            out.append(p)
    return out


def _ferme(pts):
    return len(pts) > 3 and pts[0].DistanceTo(pts[-1]) < 1e-6


def _travees(pts, posts):
    """Couples de poteaux consécutifs sur un même segment droit (les panneaux ne tournent pas)."""
    out = []
    seq = list(posts)
    if _ferme(pts) and seq:
        seq.append(seq[0])
    for (a, _da), (b, _db) in zip(seq, seq[1:]):
        out.append((a, b))
    return out


VITRE = "Panneau de garde-corps 27"        # le composant dont la feuille est en verre ; l'autre est un panneau de mur


def _vitrer(pieces, rgb):
    """La feuille d'un panneau prend la couleur du verre ; ses attaches, bien plus petites, gardent la leur."""
    aires = []
    for g, _c, _kind in pieces:
        d = g.GetBoundingBox(True).Diagonal
        aires.append(d.X * d.Z)
    return [(g, rgb if a > 0.25 * max(aires) else c, kind) for (g, c, kind), a in zip(pieces, aires)]


class _Pose(object):
    """Pose des éléments d'un rôle : composant GDL (une définition par taille et par jeu de
    paramètres) ou bloc du modèle (ajusté à la cellule). La loi de variation donne, pour chaque
    occurrence, des transformations et des paramètres GDL."""
    def __init__(self, doc, out, pts, loi, vitrage=None, fer=FE.TEINTE):
        """vitrage : couleur du verre des panneaux (gdl_finitions) ; None : leur teinte d'avant. fer : couleur de la ferronnerie."""
        self.fer = fer
        self.doc, self.out, self.k = doc, out, core.unit_factor(doc)
        self.vitrage = vitrage
        self.loi = loi
        self.compte, self.tours = {}, {}
        self.courbe = rg.PolylineCurve(pts)
        self.L = max(1e-9, self.courbe.GetLength())

    def gdl(self, source):
        return R.nature(source)[0] == "gdl"

    def abscisse(self, p):
        """Position normalisée (0..1) du point p le long du tracé."""
        ok, t = self.courbe.ClosestPoint(p)
        dom = self.courbe.Domain
        return self.courbe.GetLength(rg.Interval(dom.Min, t)) / self.L if ok and t > dom.Min else 0.0

    def tournee(self, source, d, h):
        """La pièce du tour à la hauteur h, ou None pour un bloc dessiné (gdl_tour_bloc)."""
        cle = (source, round(h, 4))
        if cle not in self.tours:
            import gdl_tour_bloc
            self.tours[cle] = gdl_tour_bloc.a_hauteur(self.doc, d, h)
        return self.tours[cle]

    def poser(self, role, source, xf, ctx=None, cle=None, cellule=None, p=None, taille=None, bloc=None,
              cintrage=None, debout=None):
        """xf : repère de l'élément (mètres). Composant GDL : exécuté avec ctx. Bloc : ajusté à
        cellule = (X, Z, mode) exprimée dans ce repère. p : position pour la loi de variation.
        taille : dimensions GDL (A, B, ZZYZX) imposées à un objet Curiosity qui n'est pas un composant
        de garde-corps. bloc : bloc Rhino quelconque, fonction (boîte du bloc en mètres) -> transformation
        vers le repère de l'élément (gdl_ajuste_bloc) ; prioritaire sur cellule.
        cintrage : gdl_garde_corps_courbe.Cintrage ; l'élément, droit dans son repère, est déformé sur la
        courbe (xf est alors cintrage.pose). Lève GC.Echec si Rhino n'y arrive pas.
        debout : hauteur demandée à un poteau ou un barreau ; une pièce du tour y est refaite au lieu d'être étirée."""
        i = self.compte.get(role, 0)
        self.compte[role] = i + 1
        vals = {}
        if p is not None:
            vals = self.loi(role, i, 0, self.abscisse(p), 0.0, {}, p)
        couleur = vals.pop(M.COULEUR, None)  # modulation : couleur de l'élément
        for nom_p in list(vals):  # réglage d'avant la revue qui vise encore la hauteur d'un élément
            if nom_p.lower() in HORS_CIBLES:  # (pas « cle » : c'est la clé du bloc, paramètre de poser)
                vals.pop(nom_p)
                _ignores.add(M.LIBELLES.get(nom_p, nom_p))
        param = R.parametres_gdl(vals)
        xf = rg.Transform.Multiply(xf, R.transformation(vals))
        if self.gdl(source) and taille and R.nature(source)[1] not in COMPOSANTS:
            for n, v in taille.items():  # autre objet Curiosity : mis à la taille de sa place
                param.setdefault(n, v)
        if self.gdl(source):
            executer = lambda nom: _run(nom, ctx, param)
            fer = R.nature(source)[1] in FE.NOMS
            cle = [VERSION, cle, sorted(param.items())] if param else [VERSION, cle]
            if cintrage is not None:
                droit = executer
                executer = lambda nom: (FE.cintrer(droit(nom), cintrage) if fer else cintrage.pieces(droit(nom)))
                cle = [cle, cintrage.cle]
            if fer and self.fer != FE.TEINTE:
                noir = executer
                executer = lambda nom: FE.repeindre(noir(nom), self.fer)
                cle = [cle, "fer", list(self.fer), T.signature([self.fer])]
            habiller = GM.habiller if fer else _maillage_cintre if cintrage is not None else maillage_leger
            if self.vitrage and role == "panneau" and R.nature(source)[1] == VITRE:
                sans, mailler = executer, habiller
                executer = lambda nom: _vitrer(sans(nom), self.vitrage)
                cle = [cle, "verre", list(self.vitrage)] + [q for q in (T.signature([self.vitrage]),) if q]

                def habiller(doc, a, rgb):
                    mailler(doc, a, rgb)
                    if tuple(rgb) == self.vitrage:
                        FI.poser(doc, a, rgb)
            d = R.definition(self.doc, source, executer, cle, habiller)
            if d is not None:
                if couleur:
                    d = M.teinter(self.doc, d, couleur)
                self.out.append(R.reference(d, xf, self.k))
            return
        d = R.definition(self.doc, source)
        if d is None:
            return
        if debout and cintrage is None:      # pièce du tour : refaite à la hauteur, dés et bagues gardent leur forme
            tournee = self.tournee(source, d, debout)
            if tournee is not None:
                d, bloc, cellule = tournee, None, None
        bb = _boite_m(d, self.k) if bloc is not None else None
        if cintrage is not None and bb is not None:
            d, bloc = cintrage.bloc(self.doc, d, bloc(bb), self.k), None   # déjà ajusté
        if couleur:
            d = M.teinter(self.doc, d, couleur)
        if bloc is not None:
            if bb is None:
                return
            xf = rg.Transform.Multiply(xf, bloc(bb))
        elif cellule is not None:
            X, Z, mode = cellule
            xf = rg.Transform.Multiply(xf, R.ajuste(d, self.k, rg.Point3d.Origin, X, rg.Vector3d(0, 1, 0), Z, mode))
        self.out.append(R.reference(d, xf, self.k))


def _boite_m(d, k):
    """Boîte d'un bloc du modèle, en mètres (gdl_ajuste_bloc.boite est dans l'unité du document)."""
    import gdl_ajuste_bloc as AB
    bb = AB.boite(d)
    if bb is None:
        return None
    bb = rg.BoundingBox(bb.Min, bb.Max)
    bb.Transform(rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k))
    return bb


def _bloc_debout(hauteur, etirer=True):
    """Poteau, barreau : bloc posé debout, centré sur son axe en X, pied à z = 0 ; étiré à la hauteur
    (gdl_ajuste_bloc.barre) ou gardé à sa taille."""
    import gdl_ajuste_bloc as AB

    def f(bb):
        if etirer:
            return AB.barre(bb, hauteur)
        return rg.Transform.Translation(-bb.Center.X, 0.0, -bb.Min.Z)
    return f


def _bloc_panneau(largeur, hauteur, mode):
    import gdl_ajuste_bloc as AB
    return lambda bb: AB.case(bb, largeur, hauteur, mode or AB.ETIRER)


# barre de gdl_ajuste_bloc (longueur selon Z, section centrée en X) -> lisse couchée selon x
_COUCHER = ((0, 0, 1), (0, 1, 0), (-1, 0, 0))


def _bloc_lisse(longueur, dessous):
    """Main courante, lisse : bloc étiré sur la longueur du tronçon, section conservée. dessous : la
    section est sous la ligne (main courante, comme le composant) ; sinon centrée sur elle."""
    import gdl_ajuste_bloc as AB

    def f(bb):
        x = AB.barre(bb, longueur)
        rot = rg.Transform.Identity
        for r in range(3):
            for c in range(3):
                rot[r, c] = _COUCHER[r][c]
        x = rg.Transform.Multiply(rot, x)
        if dessous:
            b2 = rg.BoundingBox(bb.Min, bb.Max)
            b2.Transform(x)
            x = rg.Transform.Multiply(rg.Transform.Translation(0.0, 0.0, -b2.Max.Z), x)
        return x
    return f


_dernier_message = [""]


def trace(values, pts):
    """Trace de la courbe à suivre, ou None : facettes droites, ou tracé fait de droites avec un poteau à chaque
    angle (rien à cintrer)."""
    if values.get("sur_courbe") != SUIVRE:
        return None
    sommets = bool(values.get("poteaux_sommets", 1))
    if values.get("courbe_exacte"):
        c = GC.lire(values["courbe_exacte"])
    elif "courbe_exacte" in values:        # polyligne dessinée
        c = None
    else:                                  # posé avant la 0.5.2 : seul le découpage est connu
        c = GC.approcher(pts)
    if c is None:
        angles = R.angles_vifs(pts)
        if len(angles) == len(pts) - 2 and (sommets or not angles):
            return None
        c = rg.PolylineCurve(pts)
    return GC.Trace(c, max(0.2, float(values.get("entraxe") or 1.5)), sommets)


def build(values):
    pts = _points(values)
    if len(pts) < 2:
        return []
    tr = trace(values, pts)
    out = _build(values, pts, tr)
    if out is None:                        # hauteur modulée : main courante d'un poteau à l'autre, donc facettes
        out = _build(values, pts, None)
    return out


def _build(values, pts, tr):
    """tr : gdl_garde_corps_courbe.Trace (suivre la courbe) ou None (facettes droites)."""
    doc = sc.doc
    h = float(values.get("hauteur") or 1.0)
    entraxe = max(0.2, float(values.get("entraxe") or 1.5))
    out = []
    M.remettre_bornes()
    _ignores.clear()
    loi = M.loi(values, R.loi(lois(values)), _base(values))
    pose = _Pose(doc, out, pts, loi, FI.couleur(values.get("vitrage"), genre="verre"), FE.teinte(values))
    if tr is not None:
        pose.courbe, pose.L = tr.courbe, max(1e-9, tr.L)
        posts = tr.poteaux()
    else:
        posts = R.le_long(pts, entraxe, sommets=bool(values.get("poteaux_sommets", 1)))
    rates = []

    def cintre(troncon, f):
        """f(cintrage) pose un élément cintré sur le tronçon ; False si Rhino n'a pas pu (l'élément est posé droit)."""
        try:
            f(GC.Cintrage(troncon))
            return True
        except GC.Echec as ex:
            rates.append("%s" % ex)
            return False
    nommes = []

    def nommer(role):
        """Éléments posés depuis le dernier appel : leur pièce, que l'aperçu montre en bleu quand on la règle."""
        for i in range(len(nommes), len(out)):
            out[i] = (out[i][0], out[i][1], role)
            nommes.append(role)
    X1, Y1 = rg.Vector3d(1, 0, 0), rg.Vector3d(0, 1, 0)
    h0 = h

    def hauteur(p, i=0):
        """Hauteur du garde-corps au point p (modulée le long du tracé, sinon h)."""
        if p is None:
            return h0
        v = loi(GENERATEUR, i, 0, pose.abscisse(p), 0.0, {"hauteur": h0}, p).get("hauteur", h0)
        return round(M.garde_fou("hauteur", float(v), HAUTEUR_MODULEE), 4)
    h_poteaux = dict(((round(p.X, 6), round(p.Y, 6)), hauteur(p, k)) for k, (p, _d) in enumerate(posts))
    variable = any(abs(v - h0) > 1e-9 for v in h_poteaux.values())
    if variable and tr is not None:
        return None

    def h_travee(a, b, t):
        """Hauteur sous la main courante, droite d'un poteau à l'autre (t de 0 en a à 1 en b)."""
        ha = h_poteaux.get((round(a.X, 6), round(a.Y, 6)), h0)
        hb_ = h_poteaux.get((round(b.X, 6), round(b.Y, 6)), h0)
        return ha + (hb_ - ha) * t

    # Poteaux : un bloc posé à chaque position (un bloc du modèle est mis à la hauteur)
    etirer = (values.get("bloc_hauteur") or ETIRER_Z) != TEL_QUEL
    src = source(values, "poteau")
    if R.nature(src)[0]:
        for p, d in posts:
            hp = h_poteaux[(round(p.X, 6), round(p.Y, 6))]
            pose.poser("poteau", src, R.repere(p, d), hote.poteau(hp), ("poteau", round(hp, 4)),
                       (X1, rg.Vector3d(0, 0, hp), "z"), p, {"ZZYZX": hp}, bloc=_bloc_debout(hp, etirer), debout=hp if etirer else None)

    nommer("poteau")

    # Main courante et lisses. Composant GDL : une lisse continue sur tout le tracé (angles raccordés).
    # Bloc : un bloc par segment droit ou par portion courbe entre deux angles, étiré sur sa longueur.
    def lisse_bloc(src_, nom, a3, b3):
        """Bloc du modèle sur un tronçon a3 -> b3 (sa ligne) : étiré sur la longueur en plan, cisaillé
        selon la pente comme les panneaux. Sur une courbe, un bloc par segment du découpage."""
        v = b3 - a3
        Lh = math.hypot(v.X, v.Y)
        if Lh < 1e-6:
            return
        pente = rg.Transform.Shear(rg.Plane.WorldXY, rg.Vector3d(1, 0, (b3.Z - a3.Z) / Lh),
                                   rg.Vector3d(0, 1, 0), rg.Vector3d(0, 0, 1))
        pose.poser(nom, src_, rg.Transform.Multiply(R.repere(a3, v), pente),
                   bloc=_bloc_lisse(Lh, nom == "main courante"))

    # Facettes : lisses et main courante vont droit d'un poteau à l'autre, comme les panneaux et les barreaux. Un garde-corps posé
    # avant la 0.5.2 (sans « courbe_exacte ») garde les siennes, qui suivaient le découpage de la courbe.
    ligne = pts
    if tr is None and "courbe_exacte" in values and len(posts) > (2 if _ferme(pts) else 1):
        droites = _travees(pts, posts)
        ligne = [droites[0][0]] + [b for _a, b in droites]

    def lisse(source, z, kind, nom):
        if variable and nom == "main courante":  # hauteur modulée : la main courante suit les poteaux
            q = [(p.X, p.Y, p.Z + h_poteaux[(round(p.X, 6), round(p.Y, 6))]) for p, _d in posts]
            if _ferme(pts) and q and q[0] != q[-1]:
                q.append(q[0])
            if pose.gdl(source):
                pose.poser(nom, source, rg.Transform.Identity, {"ligne": q} if R.nature(source)[1] == FE.MAIN else hote.lisse(q, kind),
                           (nom, [[round(c, 4) for c in t] for t in q]))
                return
            for a, b in zip(q, q[1:]):  # bloc : un par travée, d'un haut de poteau à l'autre
                lisse_bloc(source, nom, rg.Point3d(*a), rg.Point3d(*b))
            return
        if R.nature(source) == ("gdl", FE.MAIN):
            if tr is not None:
                pl = tr.courbe.ToPolyline(0.0005, math.radians(3.0), 0.0, 0.0)
                q = [(p.X, p.Y, p.Z) for p in (pl.ToPolyline() if pl is not None else pts)]
            else:
                q = [(p.X, p.Y, p.Z) for p in ligne]
            d = R.definition(doc, source, lambda nom_: FE.repeindre(_run(nom_, {"ligne": q}), pose.fer),
                             [nom, FE.VERSION, [[round(c, 4) for c in t] for t in q]] + ([list(pose.fer), T.signature([pose.fer])] if pose.fer != FE.TEINTE else []), GM.habiller)
            if d is not None:
                out.append(R.reference(d, rg.Transform.Translation(0, 0, z), pose.k))
            return
        if pose.gdl(source):
            # la pièce est faite à la hauteur 0, puis montée : changer la hauteur ne la refait pas
            monte = rg.Transform.Translation(0, 0, z)
            if tr is not None and values.get("courbe_exacte", 1):   # vraie courbe : la section est balayée dessus
                droite = hote.lisse([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], kind)
                try:
                    d = R.definition(doc, source, lambda nom_: GC.balayer(_run(nom_, droite), tr.courbe, 0.0),
                                     [nom, "balayée", VERSION, GC.VERSION, kind, values.get("courbe_exacte") or
                                      values.get("courbe")], _maillage_cintre)
                    if d is not None:
                        out.append(R.reference(d, monte, pose.k))
                        return
                except GC.Echec as ex:
                    rates.append("%s" % ex)
            if R.nature(source)[1] not in COMPOSANTS:      # autre objet : il ne lit pas la ligne, il reste à son origine
                monte = rg.Transform.Identity
            q = [(p.X, p.Y, p.Z) for p in ligne]
            pose.poser(nom, source, monte, hote.lisse(q, kind),
                       (nom, [[round(c, 4) for c in t] for t in q]))
            return
        dz = rg.Vector3d(0, 0, z)
        if tr is not None:
            for t in tr.portions():
                if t.droit or not cintre(t, lambda f: pose.poser(
                        nom, source, rg.Transform.Multiply(rg.Transform.Translation(dz), f.pose),
                        bloc=_bloc_lisse(f.longueur, nom == "main courante"), cintrage=f)):
                    lisse_bloc(source, nom, t.a + dz, t.b + dz)
            return
        for a, b in zip(ligne, ligne[1:]):
            lisse_bloc(source, nom, a + dz, b + dz)

    src_mc = source(values, "main_courante")
    if R.nature(src_mc)[0]:
        lisse(src_mc, h, hote.RAILING_TOPRAIL, "main courante")
    nommer("main_courante")
    src_l = source(values, "lisse")
    n = int(values.get("nb_lisses") or 0) if R.nature(src_l)[0] else 0
    for z in hauteurs_lisses(values, h, _sections(values, doc)[0]) if n > 0 else []:
        lisse(src_l, z, hote.RAILING_RAIL, "lisse")
    nommer("lisse")

    # Panneaux et barreaux, travée par travée
    zb = float(values.get("panneau_bas") or 0.0)
    zh = h - _retrait_haut(values)
    travees = [(t.a, t.b, t) for t in tr.troncons()] if tr is not None else \
        [(a, b, None) for a, b in _travees(pts, posts)]
    src = source(values, "panneau")
    fer = ferronne(values)

    def contexte(L, cintre_=False):
        """(contexte, clé) d'un panneau large de L, d'axe en axe des poteaux."""
        if not fer:
            return hote.panneau(L, zb, zh), ("panneau", L, zb, zh)
        jeu = _jeu(values, _sections(values, doc)[0])
        c = {"r": FE.E.reglages(values, zh - zb, int(not jeu)), "jeu": jeu, "cintre": cintre_}
        return c, ("panneau", FE.VERSION, L, sorted(c["r"].items()), jeu, cintre_)
    if R.nature(src)[0] and zh > zb:
        def panneau_cintre(f, milieu):
            """Le panneau droit, large comme la portion de courbe est longue, déformé sur elle."""
            L = round(f.longueur, 4)
            if pose.gdl(src):
                composant = R.nature(src)[1] in COMPOSANTS
                xf = f.pose if composant else rg.Transform.Multiply(rg.Transform.Translation(0, 0, zb), f.pose)
                pose.poser("panneau", src, xf, *contexte(L, True), p=milieu,
                           taille={"A": L, "ZZYZX": zh - zb}, cintrage=f)
            else:
                pose.poser("panneau", src, rg.Transform.Multiply(rg.Transform.Translation(0, 0, zb), f.pose), p=milieu,
                           bloc=_bloc_panneau(L, zh - zb, values.get("ajustement")), cintrage=f)
        for a, b, t in travees:
            if t is not None and not t.droit:
                if t.s1 - t.s0 < 0.05 or cintre(t, lambda f: panneau_cintre(f, tr.point((t.s0 + t.s1) / 2.0)[0])):
                    continue
            v = b - a
            L = round(math.hypot(v.X, v.Y), 3)
            if L < 0.05:
                continue
            milieu = a + v * 0.5
            zh = min(h_travee(a, b, 0.0), h_travee(a, b, 1.0)) - _retrait_haut(values)
            if zh <= zb:
                continue
            # tracé en pente : le panneau suit la pente de sa travée (cisaillement vertical), au lieu de
            # rester horizontal et de s'enfoncer dans le sol du côté bas
            pente = rg.Transform.Shear(rg.Plane.WorldXY, rg.Vector3d(1, 0, (b.Z - a.Z) / L),
                                       rg.Vector3d(0, 1, 0), rg.Vector3d(0, 0, 1))
            if pose.gdl(src):
                xf = R.repere(a + rg.Vector3d(0, 0, 0 if R.nature(src)[1] in COMPOSANTS else zb), v)
                pose.poser("panneau", src, rg.Transform.Multiply(xf, pente),
                           *contexte(L), p=milieu, taille={"A": L, "ZZYZX": zh - zb})
            else:
                xf = R.repere(a + rg.Vector3d(0, 0, zb), v)
                pose.poser("panneau", src, rg.Transform.Multiply(xf, pente), p=milieu,
                           bloc=_bloc_panneau(L, zh - zb, values.get("ajustement")))
    nommer("panneau")
    src = source(values, "barreau")
    if R.nature(src)[0]:
        esp = max(0.05, float(values.get("espacement") or 0.11))
        zbas = float(values.get("z_lisses") or 0.0) if n > 0 else zb
        # du bas jusque sous la main courante. Le haut d'un barreau orné (poteau fer coulé : bouton,
        # chapiteau) dépassait d'une main courante profilée et faisait une bosse à chaque barreau.
        hb = h - zbas - _epaisseur_mc(doc, src_mc, pose)
        # poteaux retirés : un barreau prend la place de chacun, bouts compris ; l'écart reste le même sur toute la travée
        tous, faits = retire(values, "poteau"), set()
        if hb > 0.05:
            for a, b, t in travees:
                v = b - a
                # un barreau reste droit et vertical : sur une courbe, il est posé dessus et tourné selon elle
                places = [tr.point(s) for s in [t.s0] + GP.barreaux(t.s0, t.s1, esp) + [t.s1]] if t is not None else None
                m = len(places) - 2 if places is not None else int(v.Length / esp)
                for j in range(0, m + 2) if tous else range(1, m + 1):
                    p, v = places[j] if places is not None else (a + v * (j / (m + 1)), v)
                    if tous:
                        ici = (round(p.X, 4), round(p.Y, 4), round(p.Z, 4))
                        if ici in faits:
                            continue
                        faits.add(ici)
                    hbp = h_travee(a, b, j / (m + 1)) - zbas if variable else hb
                    if hbp <= 0.05:
                        continue
                    pose.poser("barreau", src, R.repere(p + rg.Vector3d(0, 0, zbas), v),
                               hote.poteau(hbp, hote.POST_BALUSTER), ("barreau", round(hbp, 4)),
                               (X1, rg.Vector3d(0, 0, hbp), "z"), p, {"ZZYZX": hbp},
                               bloc=_bloc_debout(hbp, etirer), debout=hbp if etirer else None)
    nommer("barreau")
    msg = M.message_bornes()
    if rates:
        msg = (msg + "\n" if msg else "") + "Garde-corps : %d élément(s) posé(s) droit(s), %s." % (
            len(rates), " ; ".join(sorted(set(rates))))
    if _ignores:
        msg = (msg + "\n" if msg else "") + ("Modulation : %s des éléments ignoré(e)s dans un garde-corps ; "
                                              "la hauteur se module par la prise « Garde-corps · Hauteur »."
                                              % ", ".join(sorted(_ignores)))
    if msg and msg != _dernier_message[0]:  # une fois par réglage, pas à chaque aperçu
        print(msg)
    _dernier_message[0] = msg
    return out


def _designer_bloc(doc, role):
    """« Bloc du dessin… » : un bloc posé dans le dessin (sa définition est reprise telle quelle), ou des
    objets, qui deviennent un bloc (point de base : coin bas gauche, au milieu de l'épaisseur). Même
    règle que le mur-rideau."""
    lab = dict(SOURCES).get(role, role).lower()
    ids = rs.GetObjects("Bloc du dessin (ou objets) à utiliser pour : %s du garde-corps" % lab, preselect=False)
    if not ids:
        return None
    if len(ids) == 1 and rs.IsBlockInstance(ids[0]):
        return R.BLOC + rs.BlockInstanceName(ids[0])
    bb = rs.BoundingBox(ids)
    if not bb:
        return None
    base = rg.Point3d(bb[0][0], (bb[0][1] + bb[6][1]) / 2.0, bb[0][2])
    nom0 = "Garde-corps %s" % lab
    nom, i = nom0, 2
    while doc.InstanceDefinitions.Find(nom) is not None:
        nom = "%s %d" % (nom0, i)
        i += 1
    geoms, attrs = [], []
    for oid in ids:
        o = doc.Objects.FindId(oid)
        if o is not None:
            geoms.append(o.Geometry.Duplicate())
            attrs.append(o.Attributes.Duplicate())
    if not geoms or doc.InstanceDefinitions.Add(nom, "Élément de garde-corps", base, geoms, attrs) < 0:
        return None
    return R.BLOC + nom


def apres_options(values, doc):
    """Tout retirer est refusé. Après OK : « Bloc du dessin… » -> bloc (désigné ou créé), puis « Géométrie à désigner » des
    composants par défaut. None si l'utilisateur annule."""
    if _rien(values):
        rs.MessageBox(TOUT_RETIRE, 0, "Curiosity")
        return None
    for role, _lab in SOURCES:
        if (values.get(role + "_src") or "").startswith(R.SELECTION):
            src = _designer_bloc(doc, role)
            if src is None:
                return None
            values[role + "_src"] = src
    if ferronne(values) and values.get("fer_modele") == FE.E.LIBRE and (values.pop("fer_autres", 0) or not values.get("fer_courbes")):
        c = FE.designer(doc)
        if c is None and not values.get("fer_courbes"):
            return None
        values = avec_courbes(values, c)
    if values.get("sur_courbe") == SUIVRE and "courbe_exacte" not in values:
        retrouver_courbe(doc, values)
    values = R.resoudre_selections(doc, values, ROLES)
    if values is not None and values.get("usage", GN.HABITATION):
        b = GN.bilan(mesurer(values))
        if b["fautes"]:            # rien n'empêche de poser hors norme : on le dit
            print("Garde-corps : " + GN.phrase(b).replace("\n", " "))
    return values


def avec_courbes(values, courbes):
    """Réglages avec ces courbes de motif (gdl_ferronnerie.lire_courbes), leur largeur prise pour pas."""
    if not courbes:
        return values
    v = dict(values, fer_courbes=courbes)
    v["fer_pas"] = FE.E.pas_libre(courbes, v, max(0.2, float(v.get("hauteur") or 1.0) - _retrait_haut(v) - float(v.get("panneau_bas") or 0.0)))
    return appliquer_norme(v, "")


def retrouver_courbe(doc, values):
    """Garde-corps posé avant la 0.5.2 et passé à « Suivre la courbe » : sa courbe, si elle est toujours dans le dessin
    et inchangée, est relue. Sinon, la courbe lissée par les sommets du découpage sert (GC.approcher)."""
    import gdl_lien
    k = core.unit_factor(doc)
    for obj, lien in gdl_lien.objets_lies(doc):
        if obj.Attributes.GetUserString(core.USER_ID) != ID:
            continue
        if json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}").get("courbe") != values.get("courbe"):
            continue
        etat, crv = gdl_lien.etat(doc, obj, lien)
        if etat == "ok":
            pts = polyligne(crv, doc)
            values["courbe_exacte"] = GC.decrire(crv, k, pts[0])
            return


def spec(preset=None):
    """preset : type du sélecteur (nouvelle pose). Sans lui, la fiche sert à rouvrir un objet posé : un réglage absent
    de l'objet y prend la valeur qui garde son aspect."""
    tabs = _tabs()
    base = PRESETS.get(preset, {}) if preset else {"sur_courbe": FACETTES, "hauteur_mode": MAIN, "repartition": MAIN, "vitrage": FI.SANS}
    general = _general()
    departs = core.defaults_of(tabs, [])       # avant le type : la fenêtre y revient quand on en choisit un autre
    for p in [q for _t, ps in tabs for q in ps]:
        if p.name in base:
            p.default = base[p.name]

    def constrain(values, changed=""):
        l = lois(values)
        if l and not M.lire(values.get("modulation"))["actif"]:  # ancienne Variation -> Modulation
            values = dict(values)
            values["modulation"] = M.depuis_loi(l[0])
            values["loi_role"] = ""
        mod = values.get("modulation")
        if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("cables") \
                and not mod.get("liens"):  # onglet laissé tel quel : mêmes valeurs (et même bloc) que sans lui
            values = dict(values)
            values.pop("modulation")
        return appliquer_norme(values, changed)

    return {
        "id": ID, "name": "Garde-corps" + (" " + preset if preset else ""),
        "dialog_title": "Options du garde-corps", "general": general, "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer, "roles": ROLES,
        "habillage": lambda s: garde_corps_habillage.habillage(sys.modules[__name__], departs),
        "blocs_sources": blocs_sources,
        "version": gdl_lib.version_moteur() + "+gc" + VERSION,
        "apres_options": apres_options,
        "modulation": cibles,
        # « Loi » vidée quand on retire la loi (sinon l'ancienne reste sur l'objet modifié)
        "texte_utilisateur": lambda values: {"Loi": json.dumps(lois(values)) if lois(values) else ""},
        "meta": {"source": "Composants 1.9 Garde-corps d'Archicad 28, assemblés par Curiosity",
                 "licence": "CC BY 4.0, (c) GRAPHISOFT, interprété et modifié"},
    }


# ----------------------------------------------------------------------------
# Sélecteur
# ----------------------------------------------------------------------------
def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {"Garde-corps": [(nom, PREFIX + nom, gdl_lib.dossier_piece(VIGNETTE[nom]), "Essentiel", "Curiosity")
                                        for nom in ("Panneaux", "Lisses", "Barreaux", "Fonte")],
                        "Ferronnerie": [(lab, PREFIX + FE.PREFIXE + m, None, "Essentiel", "Curiosity") for m, lab in FE.E.NOMS]}}


# ----------------------------------------------------------------------------
# Pose le long d'une courbe
# ----------------------------------------------------------------------------
def polyligne(crv, doc):
    """Courbe Rhino -> sommets en mètres (arcs et courbes libres découpés)."""
    k = core.unit_factor(doc)
    ok, pl = crv.TryGetPolyline()
    if not ok:
        tol = 0.01 * k  # écart maximal de 1 cm à la courbe
        pc = crv.ToPolyline(tol, math.radians(5.0), 0.0, 0.0)
        if pc is None:
            return None
        pl = pc.ToPolyline()
    return [(p.X / k, p.Y / k, p.Z / k) for p in pl]


def _ranger_courbe(values, crv, pts, k):
    """Tracé dans les réglages : sommets du découpage et courbe exacte, relatifs au premier point."""
    o = pts[0]
    values["courbe"] = [[round(x - o[0], 6), round(y - o[1], 6), round(z - o[2], 6)] for (x, y, z) in pts]
    values["courbe_exacte"] = GC.decrire(crv, k, o)


def creer(spec_, cid=None, values=None):
    """cid, values : courbe et réglages déjà connus (« Changer de type… »)."""
    doc = sc.doc
    cid = cid or rs.GetObject("Courbe du garde-corps (le garde-corps est posé sur la courbe)", rs.filter.curve,
                              preselect=True)
    if not cid:
        return None
    crv = rs.coercecurve(cid)
    pts = polyligne(crv, doc)
    if not pts or len(pts) < 2:
        rs.MessageBox("Courbe inutilisable pour un garde-corps.")
        return None
    o = pts[0]
    values = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    if ferronne(values) and values.get("fer_modele") == FE.E.LIBRE and not values.get("fer_courbes"):
        c = FE.designer(doc)                 # avant la fenêtre : l'aperçu montre le motif
        if c is None:
            return None
        values = avec_courbes(values, c)
    _ranger_courbe(values, crv, pts, core.unit_factor(doc))
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    values = spec_["apres_options"](values, doc)
    if values is None:
        return None
    idx, _name = core.ensure_definition(doc, spec_, values)
    k = core.unit_factor(doc)
    xf = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    import gdl_lien
    gdl_lien.lier(doc, attr, cid)   # le garde-corps suit sa courbe quand on la modifie
    new_id = gdl_lien.poser(doc, idx, xf, attr)
    doc.Views.Redraw()
    return new_id


# ----------------------------------------------------------------------------
# Lien courbe -> garde-corps (rhino/gdl_lien.py)
# ----------------------------------------------------------------------------
def spec_lien(values):
    return spec()


def relire_courbe(doc, crv, values):
    """Sommets du garde-corps recalculés d'après la courbe ; (values, origine). Refus si inutilisable."""
    import gdl_lien
    pts = polyligne(crv, doc)
    if not pts or len(pts) < 2:
        raise gdl_lien.Refus("courbe inutilisable pour un garde-corps (moins de deux points)")
    o = pts[0]
    values = dict(values)
    k = core.unit_factor(doc)
    _ranger_courbe(values, crv, pts, k)
    return values, rg.Point3d(o[0] * k, o[1] * k, o[2] * k)
