# -*- coding: utf-8 -*-
"""
gdl_mur_rideau : générateur de mur-rideau sur une surface Rhino, avec les composants
de la bibliothèque Archicad (Murs rideaux 27 : Cadre, Panneau, Porte MR, Fenêtre MR).

Dans Archicad, le mur-rideau est un élément système : c'est lui qui donne à chaque
composant son contexte (longueur et coupes des cadres, contour de la cellule des panneaux).
Ici ce contexte est calculé à partir d'une trame posée sur la surface.

Trois modes :
  - Suivre la surface (par défaut sur une surface courbe) : cadres balayés le long de la trame, panneaux
    découpés dans la surface puis épaissis (mur_rideau_surface). Volumes simples et légers, sans bloc.
    Sur une surface plane, c'est le mode facetté qui sert.
  - Facetté : un bloc Curiosity par composant, posé entre les nœuds de la trame (comme
    Archicad sur une surface courbe : montants et panneaux plans, par facettes).
    Chaque pièce reste modifiable avec la commande Curiosity.
  - Épousé : le mur est construit à plat puis déformé sur la surface (principe de
    FlowAlongSrf). Les pièces suivent la courbure mais ne sont plus des blocs.

Repères locaux des composants (GDL, mètres) :
  - Cadre : axe selon z (longueur ZZYZX), largeur selon x, y positif vers l'extérieur
    (capot), le plan des panneaux est y = 0.
  - Panneau : contour dans le plan xy (x horizontal, y vers le haut), z vers l'extérieur,
    origine au coin bas gauche du vitrage.
"""
from __future__ import division, print_function, absolute_import
import hashlib
import sys, os, json, math, uuid, unicodedata
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
from System.Drawing import Color
import gdl_core as core
import gdl_lib
import gdl_repartition as R
import gdl_type
import mur_rideau_surface as MS
import mur_rideau_trame as MT
import mur_rideau_ouvrant as MO
import mur_rideau_calepin as MC
import gdl_finitions as FI
import gdl_teintes as T
import garde_corps_normes as GN
import outils_habillage
from gdl_maillage_leger import finir, maillage_leger

IRONPYTHON = sys.platform == "cli"
MR_ID = "Curiosity Mur-rideau"           # identifiant du mur (commun à toutes ses pièces)
MR_PARAMS = "Curiosity Mur-rideau Options"
MR_CLE = "Curiosity Mur-rideau Cle"        # grand mur : clé de ces réglages dans les textes du document (section MR_ID)
MR_SOURCE = "Curiosity Mur-rideau Surface"  # "<id de l'objet>|<indice de face>"
MR_ROLE = "Curiosity Mur-rideau Rôle"       # "role|i|j" : pour remplacer une pièce après coup
MR_PIECE = "Curiosity Mur-rideau Pièce"     # "<id de la pièce>|x,y,z" à la pose : une copie faite dans Rhino a un autre identifiant
MR_REPERE = "Curiosity Mur-rideau Repère"   # {"faces", "points"} de la surface suivie : retrouve la face d'un volume retouché, ou la copie de la surface
PANNEAUX_MAX = 3000                         # au-delà, on demande avant de poser, et un mur qui suit sa surface reste tel quel
PIECES_MAX = 12000                          # le même plafond pour des panneaux pleins ou en bloc, sans cadre, sur un mur plan (voir plafond)
ALLEGER = 3000                              # au-delà, une pièce sur PORTEUSES garde le texte des réglages, 2 ko, au lieu de toutes
PORTEUSES = 50
BLOC = "BLOC:"                               # source = bloc Rhino du document plutôt qu'un objet GDL
CALQUE = "Mur-rideau"
DOSSIER = "Murs rideaux 27"
MODE_FACETTE, MODE_EPOUSE, MODE_SUIVRE = 0, 1, 2
TRAME_ARC, TRAME_ISO, TRAME_PARAM = 0, 1, 2          # découpage de la trame
FORME_TRIANGLES, FORME_PLANS, FORME_CINTRES = 0, 1, 2  # forme des panneaux
COUPE = "coupe"                                    # de même : les contours auxquels un bloc est coupé, dans le repère de la pièce
NAPPE = "nappe"                                    # dans les attributs d'un panneau en bloc : la surface de sa case, pas un texte à écrire
MR_ECART = "Curiosity Mur-rideau Écart de planéité (mm)"
VOLUME = "volume:"                                 # source d'une pièce calculée par mur_rideau_surface
# composants remplacés, sur une surface à suivre, par un volume de même section : les autres sont déformés
BALAYES = {"cadre": "Cadre 27", "panneau": "Panneau MR 27"}
# Panneau plein, dessiné par Curiosity : une plaque au nu du verre. La bibliothèque n'en a pas ; son « Panneau Boîte » est une
# vitrine saillante de 60 cm, employée à tort pour les boiseries jusqu'à la 0.5.2.
PLEIN = "plein"
# Ouvrant d'une case étoilée (mur_rideau_ouvrant) : son châssis et sa poignée, dessinés par Curiosity ; le panneau dedans reste celui du mur.
PIECE_CHASSIS, PIECE_POIGNEE = "chassis", "poignee"
DESSINES = (PLEIN, PIECE_CHASSIS, PIECE_POIGNEE)       # pas des objets de la bibliothèque
AFFICHAGE = ("constat", "constat_allege", "constat_ouvrants", "constat_calepin", "schema_bloc", "autre_tirage_u", "autre_tirage_v")      # dans la fenêtre, pas des réglages
NU_DU_VERRE = 0.01                                 # m, face extérieure du vitrage devant le plan des panneaux
TOL_SURFACE = 5e-4                                 # m, écart admis entre un volume balayé et la vraie surface
FEUILLURE = 0.015                                  # m, prise du panneau dans le cadre


# ----------------------------------------------------------------------------
# Composants disponibles
# ----------------------------------------------------------------------------
def _nfc(s):
    return unicodedata.normalize("NFC", s)


def composants():
    """{"Cadre": [noms], "Panneau": [...], "Porte": [...], "Fenêtre": [...]}"""
    out = {"Cadre": [], "Panneau": [], "Porte": [], "Fenêtre": []}
    for p in gdl_lib.library().objects():
        parts = _nfc(p.path).replace("\\", "/").split("/")
        if DOSSIER not in parts or len(parts) < 2:
            continue
        cat, nom = parts[-2], _nfc(p.name)
        if cat == "Cadre 27":
            out["Cadre"].append(p.name)
        elif cat == "Panneau 27":
            if nom.startswith("Porte"):
                out["Porte"].append(p.name)
            elif nom.startswith("Fenêtre") and "polygonale" not in nom:
                out["Fenêtre"].append(p.name)
            elif not any(x in nom for x in ("persienne", "pers ", "angle MR")):
                out["Panneau"].append(p.name)
    for v in out.values():
        v.sort(key=lambda n: (_nfc(n) not in (u"Cadre 27", u"Panneau MR 27", u"Porte MR 27", u"Fenêtre MR 27"), _nfc(n)))
    return out


def _court(n):
    if _nfc(n) == u"Panneau Boîte MR 27":
        return "Vitrine saillante (60 cm)"
    return n[:-3] if n.endswith(" 27") else n


# ----------------------------------------------------------------------------
# Options
# ----------------------------------------------------------------------------
ROLES = ("montant", "traverse", "bord", "panneau", "porte", "fenetre")
AUTRE = "gdl"


def _vignette(role):
    """Aperçu d'un composant dans le choix de bloc : cadre de 1 m, ou panneau d'une cellule de 1 x 1 m."""
    def f(nom):
        from gdl.interp import Interpreter
        import gdl_scene
        lib = gdl_lib.library()
        part = lib.find(nom)
        if part is None:
            return []
        if _nfc(part.path).replace("\\", "/").find(DOSSIER) < 0:
            vals = None   # autre objet Curiosity : ses valeurs par défaut
        elif role in ("montant", "traverse", "bord"):
            vals = _cadre(nom, rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1), rg.Vector3d(0, -1, 0),
                          {"largeur": 0.06, "profondeur": 0.15}, 1.0, "")[2]
        else:
            coins = [rg.Point3d(0, 0, 0), rg.Point3d(1, 0, 0), rg.Point3d(1, 0, 1), rg.Point3d(0, 0, 1)]
            n = rg.Vector3d(0, -1, 0)
            vals = _panneau(nom, coins, n, {"largeur": 0.06, "epaisseur": 0.028}, 1.0, "",
                            4 if role == "panneau" else 1)[2]
        geos, _f = gdl_scene.scene_to_geometry(Interpreter(lib).run_part(part, overrides=vals))
        return geos
    return f


FACADE = u"Façade"
ETIRER_BORD, COUPER = "etirer", "couper"
BLOCS_AU_BORD = [(ETIRER_BORD, "Étirés dans la partie qui reste"), (COUPER, "Coupés au contour")]
DEFORMATION = 5.0     # %, limite par défaut du calage
PRESETS = {
    # Boiseries : même générateur, réglé pour un lambris de panneaux pleins à joint creux, sans montants
    "Boiseries": {"largeurs_m": [0.6], "hauteurs_m": [2.5], "largeur": 0.05, "profondeur": 0.03,
                  "epaisseur_plein": 0.019, "analyse": 0, "panneau": PLEIN, "ossature": R.SANS, "joint": 0.006, "matiere": "chene",
                  "mode": MODE_FACETTE, "forme": FORME_TRIANGLES},
    # Façade : des éléments posés, à joint ouvert ou à recouvrement, sans cadre ; la trame se cale sur les baies
    FACADE: {"largeurs_m": [0.6], "hauteurs_m": [0.3], "largeur": 0.05, "profondeur": 0.03, "epaisseur_plein": 0.02, "analyse": 0, "panneau": PLEIN,
             "ossature": R.SANS, "bord": "", "joint": 0.008, "matiere": "pierre", "mode": MODE_FACETTE, "forme": FORME_TRIANGLES,
             "decalage_u": 0.5, "calage": 1, "bloc_bord": COUPER},
}


def _composant(noms, cherche):
    for n in noms:
        if cherche in _nfc(n).lower():
            return n
    return noms[0] if noms else ""


SOURCES = ("panneau", "montant", "traverse")
MATIERES = ("matiere_cadres", "matiere_panneau", "matiere_panneau_b", "matiere_panneau_c")
TYPES_PANNEAU = ("panneau", "panneau_b", "panneau_c")      # A, B, C de l'alternance (mur_rideau_trame)
JOINT = 0.01        # m, entre deux panneaux qui se touchent, sans cadre entre eux (réglage « joint » ; ceci pour un mur qui ne l'a pas)
TOUT_RETIRE = "Tous les éléments du mur-rideau sont retirés : il ne reste rien à poser. En garder au moins un (onglet Éléments)."


def sources(opt):
    """Réglages « Panneau / Montant / Traverse » -> source de chaque rôle (opt[role]) : le bloc choisi,
    sinon le composant par défaut (réglages avancés). Murs posés avant : opt[role] gardé tel quel."""
    for role in SOURCES:
        if role + "_src" in opt:
            src = opt.get(role + "_src") or ""
            opt[role] = "" if src == R.SANS else src if src else opt.get(role + "_gdl", opt.get(role, ""))
    vus = MT.types(opt)
    for i, role in enumerate(TYPES_PANNEAU[1:]):      # « Comme A » par défaut ; un type absent de la suite n'emploie rien
        src = opt.get(role + "_src") or ""
        opt[role] = "" if i + 1 not in vus or src == R.SANS else src or opt.get("panneau", "")
    return opt


def _migrer(base, ancien):
    """Options d'un mur posé avant les réglages Panneau / Montant / Traverse, ou avant que le mur suive la surface."""
    if ancien:
        for cle, avant in (("mode", MODE_FACETTE), ("forme", FORME_TRIANGLES), ("trame", TRAME_ARC)):
            if cle not in ancien:
                base[cle] = avant
        if "joint" not in ancien:              # posé avant le panneau plein : il garde son joint et ses composants
            base["joint"] = JOINT
    for role in SOURCES:
        if role + "_src" in ancien or role not in ancien:
            if ancien and role + "_src" not in ancien:
                base[role + "_src"] = ""
            continue
        v = ancien.get(role) or ""
        if R.nature(v)[0] == "bloc":
            base[role + "_src"] = v
        else:
            base[role + "_src"], base[role + "_gdl"] = "", v
    if ancien and int(ancien.get("decalage") or 1) > 1 and "decalage_u" not in ancien:
        for n in ("decalage_u", "decalage_v"):
            base.pop(n, None)
        MT.reprendre(base)
    for n in MATIERES if ancien else ():       # mur posé avant les matières : il garde ses teintes
        if n not in ancien:
            base[n] = FI.SANS
    return base


def _anciens(reglages):
    """Réglages d'avant la 0.5.3 donnés par script : « decalage » (sur n rangs) devient le décalage d'un sens."""
    r = dict(reglages)
    n, col = r.pop("decalage", None), r.pop("decalageSens", 0)
    if n is not None:
        v = MT.reprendre({"decalage": n, "decalageSens": col}) if int(n) > 1 else {"decalage_u": 0.0, "decalage_v": 0.0}
        for q in ("decalage_u", "decalage_v", "decalage_u_libre", "decalage_v_libre"):
            if q in v:
                r.setdefault(q, v[q])
    return r


def sans_variation(opt):
    """L'onglet « Variation » n'existe plus (0.5.3) : à l'ouverture de sa fenêtre, un mur qui en avait une revient à ses composants
    d'origine. Tant qu'on ne le rouvre pas, il garde son aspect, mise à jour de ses blocs comprise. Vrai s'il en avait une."""
    avait = bool(lois(opt))
    for n in [n for n in opt if n.startswith("loi_")]:
        del opt[n]
    return avait


def _designer_bloc(doc, role):
    """« Bloc du dessin… » : un bloc posé dans le dessin (sa définition est reprise telle quelle), ou des
    objets, qui deviennent un bloc (point de base : coin bas gauche, au milieu de l'épaisseur)."""
    ids = rs.GetObjects("Bloc du dessin (ou objets) à utiliser comme %s du mur-rideau" % role, preselect=False)
    if not ids:
        return None
    if len(ids) == 1 and rs.IsBlockInstance(ids[0]):
        return R.BLOC + rs.BlockInstanceName(ids[0])
    bb = rs.BoundingBox(ids)
    if not bb:
        return None
    base = rg.Point3d(bb[0][0], (bb[0][1] + bb[6][1]) / 2.0, bb[0][2])
    nom0 = "Mur-rideau %s" % role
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
    if not geoms or doc.InstanceDefinitions.Add(nom, "Élément de mur-rideau", base, geoms, attrs) < 0:
        return None
    return R.BLOC + nom


def params_rythme(s, quoi, plancher=0.3):
    """Réglages du rythme d'un côté ; ceux qui ne servent pas au rythme choisi sont masqués (outils_habillage, tapis_habillage)."""
    import gdl_fenetre as F
    P = core.P
    return [P("rythme_" + s, "Rythme : " + quoi.lower(), "choice", MT.REGULIER, options=list(MT.RYTHMES)),
            P("proportions_" + s, quoi + " : proportions, ex. 1, 2, 1", "string", "1, 2, 1"),
            P("mini_" + s, quoi + " : la plus petite (% de la moyenne)", "int", 60, 20, 100),
            P("maxi_" + s, quoi + " : la plus grande (% de la moyenne)", "int", 140, 100, 300),
            P("plancher_" + s, quoi + " : jamais moins de", "length", plancher, 0.05, 10.0),
            P("tirage_" + s, quoi + " : tirage n°", "int", 1, 0, 99999),
            F.bouton("autre_tirage_" + s, "Garder les bornes, changer l'ordre", "Un autre tirage", lambda v: {"tirage_" + s: MT.autre_tirage(v.get("tirage_" + s))})]


def params_decalages(u=0.0):
    P = core.P
    return [
        P("decalage_u", "Un rang sur deux, en u (fraction de travée)", "choice", u, options=list(MT.DECALAGES)),
        P("decalage_u_libre", "Décalage en u : valeur (0 à 0,95)", "real", 0.4, 0.05, 0.95),
        P("decalage_v", "Une travée sur deux, en v (fraction de rang)", "choice", 0.0, options=list(MT.DECALAGES)),
        P("decalage_v_libre", "Décalage en v : valeur (0 à 0,95)", "real", 0.4, 0.05, 0.95),
        P("aide_decalage", "Le décalage en u demande au moins deux rangs, le décalage en v au moins deux travées.", "title"),
    ]


def options_spec(comp, apercu=None, doc=None, preset=None):
    """Fenêtre d'options, comme les autres générateurs (gdl_fenetre). Peu de réglages visibles
    (tailles, rythme, décalages, alternance, marge) ; composants dans les réglages avancés ; finitions dans leur onglet.
    Les suites de tailles sont en unités du modèle."""
    import gdl_fenetre as F
    P, G, A = core.P, R.GDL, core.avance
    doc = doc or sc.doc
    k = core.unit_factor(doc)
    ul = core.unit_label(doc)
    base = PRESETS.get(preset or "", {})
    lst = lambda noms: [(n, _court(n[len(G):] if n.startswith(G) else n)) for n in noms]
    defaut = lambda noms: G + noms[0] if noms else ""
    panneau0 = defaut(comp["Panneau"])
    blocs = R._blocs_du_modele(doc) if doc is not None else []

    def autre(role, libelle):
        return P(role + "_src", libelle, "choice", "", options=[("", "Comme le panneau A"), (PLEIN, "Panneau plein"), (R.SANS, "Aucun (vide)")] + lst([G + n for n in comp["Panneau"]])
                 + [(R.BLOC + n, "Bloc « %s »" % n) for n in blocs] + [(R.SELECTION + role, "Bloc du dessin… (à désigner après OK)")])
    trame = [
        P("permuter", "Pose de la trame", "choice", 0, options=[(0, "Debout : montants verticaux"), (1, "Couchée : montants horizontaux")]),
        P("largeurs", "Largeurs des travées (%s), suite qui se répète : ex. 120, 60, 60" % ul, "string",
          _texte_suite([x * k for x in base.get("largeurs_m", [1.5])])),
        P("hauteurs", "Hauteurs des rangs (%s), suite qui se répète" % ul, "string",
          _texte_suite([x * k for x in base.get("hauteurs_m", [3.0])])),
        P("aide_etoile", "Une étoile après un nombre rend la taille ouvrante : 10, 50*, 10 en largeur et 10, 100*, 10 en hauteur, seule la "
          "case du milieu s'ouvre.", "title"),
        P("marge", "Marge au bord", "length", 0.0, 0.0, 100.0),
        P("recouvrement", "Recouvrement sur le rang du dessous", "length", 0.0, 0.0, 2.0),
        P("calage", "Caler la trame sur les baies", "bool", base.get("calage", 0)),
        P("calage_max", "Écart de taille admis pour tomber juste (%)", "real", DEFORMATION, 0.1, 25.0),
        P("mode", "Surface courbe : cadres", "choice", base.get("mode", MODE_SUIVRE),
          options=[(MODE_SUIVRE, "Suivent la surface"),
                   (MODE_FACETTE, "Droits, d'un nœud à l'autre"),
                   (MODE_EPOUSE, "Tout le mur déformé (lourd)")]),
        P("forme", "Surface courbe : panneaux", "choice", base.get("forme", FORME_CINTRES),
          options=[(FORME_CINTRES, "Suivent la surface (cintrés)"),
                   (FORME_TRIANGLES, "Facettes planes, triangulées si besoin"),
                   (FORME_PLANS, "Facettes planes, une par maille")]),
        P("ouvrant_type", "Ouverture (vue de l'intérieur)", "choice", MO.GAUCHE, options=list(MO.TYPES)),
        P("ouvrant_angle", "Angle d'ouverture (°)", "real", 0.0, 0.0, 90.0),
        P("ouvrant_forme", "Panneau plein ou bloc", "choice", MO.CHASSIS, options=list(MO.FORMES)),
        P("ouvrant_profil", "Largeur vue du châssis", "length", MO.PROFIL, 0.02, 0.2),
        P("ouvrant_jeu", "Jeu autour de l'ouvrant", "length", MO.JEU, 0.002, MO.JEU_MAXI),
    ] + ([F.constat("constat_ouvrants", "Ouvrants", apercu.texte_ouvrants), F.constat("constat_calepin", "Calepinage", apercu.calepin)]
         if hasattr(apercu, "texte_ouvrants") else []
         ) + params_rythme("u", "Largeurs") + params_rythme("v", "Hauteurs") + params_decalages(base.get("decalage_u", 0.0)) + [
        P("alternance", "Types de panneau", "choice", MT.UN_SEUL, options=list(MT.ALTERNANCES)),
        P("alternance_suite", "Suite qui se répète : A, B ou A, A, B ou A, B, C", "string", "A, B"),
        autre("panneau_b", "Panneau B"), autre("panneau_c", "Panneau C"),
    ] + ([F.constat("constat", "Planéité des panneaux", apercu.constat),
          F.constat("constat_allege", "Allège des fenêtres", apercu.allege)] if hasattr(apercu, "constat") else []) + [
        A(P("trame", "Découpage", "choice", TRAME_ISO,
            options=[(TRAME_ISO, "Isocourbes, pas en longueur réelle"),
                     (TRAME_ARC, "Longueurs égales sur chaque ligne (les lignes dévient)"),
                     (TRAME_PARAM, "Isocourbes, pas régulier en paramètre")])),
        A(P("inverser", "Inverser la face extérieure", "bool", 0)),
    ]
    import gdl_ajuste_bloc as AB

    def source(role, libelle):
        opts = [("", "Vitrage (par défaut)"), (PLEIN, "Panneau plein"), (R.SANS, "Aucun")] if role == "panneau" else [("", "Par défaut"), (R.SANS, "Aucun")]
        opts += [(R.BLOC + n, "Bloc « %s »" % n) for n in blocs]
        opts.append((R.SELECTION + role, "Bloc du dessin… (à désigner après OK)"))
        return P(role + "_src", libelle, "choice", base.get("panneau" if role == "panneau" else "ossature", ""), options=opts)
    elements = [
        source("panneau", "Panneau (type A)"),
        source("montant", "Montant"),
        source("traverse", "Traverse"),
        P("aide_bloc", AB.CONVENTION + " ; Y négatif : l'extérieur.", "title"),
        P("aide_bloc_long", "Montant, traverse : la plus grande dimension, X ou Z, devient la longueur. Le bloc est étiré sur "
          "elle : un ornement s'allonge avec lui.", "title"),
        F.schema_bloc("schema_bloc", "Axes du bloc", "panneau", "montant, traverse"),
    ] + [A(x) for x in [
        P("ajustement", "Bloc de panneau dans sa case", "choice", AB.ETIRER, options=list(AB.MODES)),
        P("bloc_bord", "Blocs au bord et autour des baies", "choice", base.get("bloc_bord", ETIRER_BORD), options=BLOCS_AU_BORD),
        F.choix_bloc("montant_gdl", "Montant par défaut", lst(comp["Cadre"]), _vignette("montant"), None, defaut(comp["Cadre"])),
        F.choix_bloc("traverse_gdl", "Traverse par défaut", lst(comp["Cadre"]), _vignette("traverse"), None, defaut(comp["Cadre"])),
        F.choix_bloc("bord", "Cadres de bord", lst(comp["Cadre"]), _vignette("bord"), "Aucun cadre de bord", base.get("bord", defaut(comp["Cadre"]))),
        F.choix_bloc("panneau_gdl", "Panneau par défaut", lst(comp["Panneau"]), _vignette("panneau"), "Aucun panneau", panneau0),
        P("ecart", "Écart de planéité admis", "length", 0.005, 0.0001, 1.0),
        P("analyse", "Colorer les panneaux selon leur écart de planéité", "bool", base.get("analyse", 0)),
        F.choix_bloc("porte", "Porte (rang du bas)", lst(comp["Porte"]), _vignette("porte"), "Aucune porte", ""),
        P("porteTravee", "Travée de la porte (0 = centre)", "int", 0, 0, 200),
        F.choix_bloc("fenetre", "Fenêtres (un rang)", lst(comp["Fenêtre"]), _vignette("fenetre"), "Aucune fenêtre", ""),
        P("fenetreRang", "Rang des fenêtres (1 = en bas)", "int", 2, 1, 200),
    ]]
    finitions = [
        P("largeur", "Largeur vue des cadres", "length", base.get("largeur", 0.06), 0.005, 0.5),
        P("profondeur", "Profondeur des cadres", "length", base.get("profondeur", 0.15), 0.005, 1.0),
        P("epaisseur", "Épaisseur du vitrage", "length", base.get("epaisseur", 0.028), 0.004, 0.3),
        P("epaisseur_plein", "Épaisseur des panneaux pleins", "length", base.get("epaisseur_plein", 0.04), 0.004, 0.3),
        P("retrait_plein", "Panneaux pleins : retrait derrière le nu du verre", "length", 0.0, 0.0, 0.3),
        P("joint", "Joint creux entre panneaux sans cadre", "length", base.get("joint", JOINT), 0.0, 0.05),
        T.marquer(P("matiere_cadres", "Montants, traverses et bords", "choice", base.get("matiere", "alu"), options=[c[:2] for c in FI.CADRES]),
                  FI.couleur, (FI.LIBRE, "couleur_cadres")),
        P("couleur_cadres", "Montants, traverses : couleur de la laque", "color", [60, 78, 72]),
    ]
    for s, lab in (("", "Panneaux"), ("_b", "Panneaux B"), ("_c", "Panneaux C")):
        finitions += [T.marquer(P("matiere_panneau" + s, lab + " : matière", "choice", base.get("matiere", FI.AUTO) if not s else FI.AUTO,
                                  options=[c[:2] for c in FI.PANNEAUX]), FI.couleur, (FI.LIBRE, "couleur_panneau" + s)),
                      P("couleur_panneau" + s, lab + " : couleur de la laque", "color", [160, 60, 50])]
    if preset == FACADE:             # ces deux-là se règlent avec la pose, en tête de la fenêtre
        for q in [q for q in finitions if q.name in ("joint", "epaisseur_plein")]:
            finitions.remove(q)
            trame.append(q)
    nom = preset or "Mur-rideau"
    return {"facade": preset == FACADE,
            "id": "MR:Mur-rideau", "name": nom, "dialog_title": "Options : " + nom.lower(),
            "general": [], "tabs": [("Trame", trame), ("Éléments", elements), ("Finitions", finitions)],
            "constrain": lambda v, c="": v, "build": apercu, "anciens": _anciens,
            "habillage": lambda s: outils_habillage.mur_rideau(s, apercu)}


def lois(vals):
    """La loi de l'ancien onglet « Variation » (murs posés avant la 0.5.3), au format de gdl_repartition (liste)."""
    role = vals.get("loi_role") or ""
    param = vals.get("loi_param") or ""
    if param == AUTRE:
        param = (vals.get("loi_param_gdl") or "").strip()
    if not role or not param:
        return []
    return [{"role": role, "param": param, "type": vals.get("loi_type") or "lineaire",
             "axe": vals.get("loi_axe") or "s",
             "a": vals.get("loi_a", 0.0), "b": vals.get("loi_b", 1.0), "pas": vals.get("loi_pas", 0.0),
             "points": vals.get("loi_graphe"), "periodes": vals.get("loi_periodes", 1.0),
             "attracteur": [vals.get("loi_x", 0.0), vals.get("loi_y", 0.0), 0.0],
             "rayon": vals.get("loi_rayon", 1.0), "graine": vals.get("loi_graine", 0)}]


# ----------------------------------------------------------------------------
# Surface : u horizontal, v vers le haut, du x dv = extérieur
# ----------------------------------------------------------------------------
def _pt(srf, u, v):
    return srf.PointAt(u, v)


def _derivees(srf, u, v):
    du0, dv0 = srf.Domain(0), srf.Domain(1)
    eu, ev = du0.Length * 1e-3, dv0.Length * 1e-3
    u1, u2 = max(du0.Min, u - eu), min(du0.Max, u + eu)
    v1, v2 = max(dv0.Min, v - ev), min(dv0.Max, v + ev)
    du = srf.PointAt(u2, v) - srf.PointAt(u1, v)
    dv = srf.PointAt(u, v2) - srf.PointAt(u, v1)
    return du, dv


def _mid(srf):
    return srf.Domain(0).Mid, srf.Domain(1).Mid


def _face_reduite(face):
    """Copie de la face dont la surface est réduite à la zone détourée (la trame part du bord
    de la face, pas de celui d'une surface d'origine beaucoup plus grande)."""
    try:
        b = face.DuplicateFace(False)
        b.Faces.ShrinkFaces()
        return b.Faces[0]
    except Exception:
        return face


def orienter(face, inverser=False, permuter=False):
    """Surface non découpée de la face, réorientée pour la trame."""
    srf = _face_reduite(face).UnderlyingSurface().Duplicate()
    um, vm = _mid(srf)
    pm = srf.PointAt(um, vm)
    nf = srf.NormalAt(um, vm)
    if face.OrientationIsReversed:
        nf.Reverse()
    du, dv = _derivees(srf, um, vm)
    vert = lambda d: abs(d.Z) / d.Length if d.Length > 0 else 0.0
    if vert(du) > vert(dv) + 1e-6:
        srf = srf.Transpose()
    if permuter:
        srf = srf.Transpose()
    um, vm = _mid(srf)
    d = srf.Domain(1)
    if srf.PointAt(um, d.Max).Z < srf.PointAt(um, d.Min).Z - 1e-9:
        srf = srf.Reverse(1)
    ok, s, t = srf.ClosestPoint(pm)
    du, dv = _derivees(srf, s, t)
    n = rg.Vector3d.CrossProduct(du, dv)
    if (n * nf < 0) != bool(inverser):
        srf = srf.Reverse(0)
    return srf


# ----------------------------------------------------------------------------
# Trame
#   Plan développé W : x = Lh . u normalisé, y = Lv . v normalisé (Lh, Lv : longueurs des
#   isocourbes médianes). C'est aussi le rectangle de référence du mode Épousé : la
#   déformation (SporphSpaceMorph) envoie W sur la surface en suivant ses paramètres.
#   La trame est une grille de nœuds (u, v) ; selon le découpage, ses lignes sont des
#   isocourbes, ou des lignes d'égale longueur d'arc (panneaux de taille régulière même
#   sur une surface déformée dans les deux sens).
# ----------------------------------------------------------------------------
def _long(srf, direction, c):
    crv = srf.IsoCurve(direction, c)
    return crv.GetLength() if crv is not None else 0.0


def _interp(xs, rows, x, idx):
    """Interpolation linéaire de rows[s][idx] en x (xs croissants)."""
    n = len(xs)
    if x <= xs[0]:
        return rows[0][idx]
    if x >= xs[-1]:
        return rows[-1][idx]
    lo, hi = 0, n - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if xs[m] <= x:
            lo = m
        else:
            hi = m
    f = (x - xs[lo]) / (xs[hi] - xs[lo])
    return rows[lo][idx] * (1.0 - f) + rows[hi][idx] * f


DECALE_LIGNES, DECALE_COLONNES = 0, 1


suite, _modules, _travees = MT.tailles, MT.modules, MT.travees      # le calcul est dans mur_rideau_trame, que les tapis emploient aussi


def _texte_suite(vals):
    return ", ".join(("%g" % v) for v in vals)


def _suite_opt(opt, cle, ancienne, k):
    """Suite de tailles d'une option (unités du modèle) ; murs posés avant les suites : trameH/trameV."""
    s = suite(opt.get(cle), k)
    if not s and opt.get(ancienne):
        s = [opt[ancienne] * k]
    return s


def _decale(pos, decal, ecart):
    """Divisions intérieures d'une rangée décalée de « decal » (fraction), sans morceau plus étroit
    que « ecart » contre une autre division ou un bord."""
    lo, hi = pos[0], pos[-1]
    cand = sorted(p + decal for p in pos[:-1])
    out = []
    for p in cand:
        if p <= lo + ecart or p >= hi - ecart:
            continue
        if out and p - out[-1] < ecart:
            continue
        out.append(p)
    return out


def _fusion(*listes):
    tout = sorted(set(round(p, 12) for l in listes for p in l))
    out = []
    for p in tout:
        if not out or p - out[-1] > 1e-9:
            out.append(p)
    return out


def _params_frac(srf, direction, c, fracs):
    """Paramètres (dans la direction donnée) aux fractions de longueur d'arc de l'isocourbe c."""
    dom = srf.Domain(direction)
    uni = [dom.ParameterAt(f) for f in fracs]
    crv = srf.IsoCurve(direction, c)
    if crv is None or crv.GetLength() < 1e-9:
        return uni
    try:
        import System
        ts = crv.NormalizedLengthParameters(System.Array[float](list(fracs)), 1e-8)
    except Exception:
        ts = None
    if ts is None or len(ts) != len(fracs):
        return uni
    cd = crv.Domain
    out = [dom.ParameterAt(cd.NormalizedParameterAt(t)) for t in ts]
    for q, f in enumerate(fracs):
        if f <= 0.0:
            out[q] = dom.Min
        elif f >= 1.0:
            out[q] = dom.Max
    return out


def _niveaux(srf, face, Lh, Lv, marge, k):
    """(boucles de la face dans W, abscisses, hauteurs à viser), en fractions de la longueur de l'isocourbe médiane, comme la trame."""
    region = _region(face, srf, {"Lh": Lh, "Lv": Lv, "marge": marge}, min(Lh, Lv) / 20.0)
    um, vm = _mid(srf)
    out = []
    for axe, L, c in ((0, Lh, vm), (1, Lv, um)):
        crv, dom = srf.IsoCurve(axe, c), srf.Domain(axe)
        total = crv.GetLength()
        frac = lambda w: 0.0 if w <= 0 else 1.0 if w >= L else crv.GetLength(rg.Interval(dom.Min, dom.ParameterAt(w / L))) / total
        out.append([frac(w) for w in MC.niveaux(region.loops, axe, 1e-4 * k, 0.05 * k)])
    return region.loops, out[0], out[1]


def _caler(srf, face, opt, k, Lh, Lv, marge):
    """Réglage « Caler la trame sur les baies » : {"u": calage, "v": …, "trous": boucles}, un sens absent s'il a un rythme. Longueurs dans W."""
    boucles, U, V = _niveaux(srf, face, Lh, Lv, marge, k)
    res = {"trous": boucles[1:]}
    for c, L, N, cle, vieux in (("u", Lh, U, "largeurs", "trameH"), ("v", Lv, V, "hauteurs", "trameV")):
        T_ = _suite_opt(opt, cle, vieux, k)
        if T_ and not opt.get("rythme_" + c):
            C = MC.caler(marge, L - marge, T_, [f * L for f in N], float(opt.get("calage_max") or DEFORMATION) / 100.0, 1e-3 * k)
            res[c] = dict(C, tailles=T_)
    return res


def _fin(opt):
    """Trame de petits éléments (calage, recouvrement, façade) : un morceau étroit est gardé, au lieu d'être réuni à son voisin."""
    return bool(opt.get("calage") or opt.get("recouvrement") or opt.get("preset") == FACADE)


def grille(srf, opt, k=None, face=None):
    """Trame du mur sur la surface, dans le plan développé W (x le long du mur, y en hauteur) :
    {"Lh", "Lv", "ni", "nj", "montants": [(a, b, i, j, court0, court1, continu)],
     "traverses": [...], "cellules": [(i, j, [4 coins])], "lignes": [(a, b)], "W": fonction}.
    Les montants suivent les « largeurs », les traverses les « hauteurs » ; rythme et décalages : mur_rideau_trame."""
    k = k or core.unit_factor(sc.doc)
    du, dv = srf.Domain(0), srf.Domain(1)
    um, vm = _mid(srf)
    Lh, Lv = _long(srf, 0, vm), _long(srf, 1, um)
    if Lh < 1e-9 or Lv < 1e-9:   # isocourbe médiane dégénérée (pointe) : longueur moyenne des bords
        Lh = Lh or max(_long(srf, 0, dv.Min), _long(srf, 0, dv.Max))
        Lv = Lv or max(_long(srf, 1, du.Min), _long(srf, 1, du.Max))
    marge = max(0.0, (opt.get("marge") or 0.0) * k)
    marge = min(marge, 0.45 * min(Lh, Lv))
    PU, mu = _travees(Lh, _suite_opt(opt, "largeurs", "trameH", k), marge, opt, "u", k)
    PV, mv = _travees(Lv, _suite_opt(opt, "hauteurs", "trameV", k), marge, opt, "v", k)
    ecart_u = 2.0 * opt.get("largeur", 0.06) * k / Lh
    ecart_v = 2.0 * opt.get("largeur", 0.06) * k / Lv
    calage = None
    if opt.get("calage") and face is not None:
        calage = _caler(srf, face, opt, k, Lh, Lv, marge)
        if "u" in calage:
            PU = [x / Lh for x in calage["u"]["pos"]]
            mu = PU[1] - PU[0]
        if "v" in calage:
            PV = [x / Lv for x in calage["v"]["pos"]]
            mv = PV[1] - PV[0]
    if _fin(opt):
        S_ = sources(dict(opt))
        ecart_u = (max(0.01, opt.get("largeur", 0.06)) if S_.get("montant") else 0.01) * k / Lh
        ecart_v = (max(0.01, opt.get("largeur", 0.06)) if S_.get("traverse") else 0.01) * k / Lv
    eu, ev = MT.etoiles_de(opt, "largeurs", "u"), MT.etoiles_de(opt, "hauteurs", "v")
    etoilees = set()                  # cases qui s'ouvrent : largeur et hauteur étoilées
    vieux, fu, fv = MT.ancien(opt), MT.fraction(opt, "decalage_u"), MT.fraction(opt, "decalage_v")
    n, par_col = vieux or (2 if fu or fv else 1, bool(fv))
    croise = not vieux and fu > 0 and fv > 0
    if croise:
        m, t = MT.croise(PU, PV, fu, fv, ecart_u, ecart_v)
        FU, FV = _fusion(PU, *m), _fusion(PV, *t)
    elif not vieux and n > 1:
        rangs = MT.rangees(PV, len(PU) - 1, fv, ecart_v) if par_col else MT.rangees(PU, len(PV) - 1, fu, ecart_u)
        FU, FV = (list(PU), _fusion(PV, *rangs)) if par_col else (_fusion(PU, *rangs), list(PV))
    elif n == 1 and eu and ev:
        # des étoiles, et rien de décalé : une travée étroite de la suite (10, 50*, 10) est gardée tant que ses deux cadres ne se touchent
        # pas. Sans étoile, le tri d'avant (deux largeurs de cadre) reste, pour ne pas changer un mur déjà posé.
        rangs = [_decale(PU, 0.0, ecart_u / 2.0)] * (len(PV) - 1)
        FU, FV = _fusion(PU, *rangs), list(PV)
    elif not par_col:
        rangs = [_decale(PU, (j % n) / float(n) * mu, ecart_u) for j in range(len(PV) - 1)]
        FU, FV = _fusion(PU, *rangs), list(PV)
    else:
        rangs = [_decale(PV, (i % n) / float(n) * mv, ecart_v) for i in range(len(PU) - 1)]
        FU, FV = list(PU), _fusion(PV, *rangs)
    FU = _fusion(FU, [0.0, 1.0])
    FV = _fusion(FV, [0.0, 1.0])
    iu = dict((round(f, 9), q) for q, f in enumerate(FU))
    iv = dict((round(f, 9), q) for q, f in enumerate(FV))
    mode = opt.get("trame", TRAME_ARC)
    if mode == TRAME_PARAM:
        Us = [du.ParameterAt(f) for f in FU]
        Vs = [dv.ParameterAt(f) for f in FV]
        uv_de = lambda a, b: (Us[a], Vs[b])
    elif mode == TRAME_ISO:
        Us = _params_frac(srf, 0, vm, FU)
        Vs = _params_frac(srf, 1, um, FV)
        uv_de = lambda a, b: (Us[a], Vs[b])
    else:
        # lignes d'égale longueur d'arc : u_a(v) place la fraction FU[a] sur chaque isocourbe en u,
        # v_b(u) la fraction FV[b] sur chaque isocourbe en v ; un nœud est le croisement des deux.
        nsv = max(9, min(41, 2 * len(PV) + 1))
        nsu = max(9, min(41, 2 * len(PU) + 1))
        vsamp = [dv.ParameterAt(s / float(nsv - 1)) for s in range(nsv)]
        usamp = [du.ParameterAt(s / float(nsu - 1)) for s in range(nsu)]
        U = [_params_frac(srf, 0, v, FU) for v in vsamp]
        V = [_params_frac(srf, 1, u, FV) for u in usamp]

        def uv_de(a, b):
            u = _interp(vsamp, U, vm, a)
            v = _interp(usamp, V, u, b)
            for _it in range(6):
                u2 = _interp(vsamp, U, v, a)
                v2 = _interp(usamp, V, u2, b)
                fini = abs(u2 - u) < 1e-9 * du.Length and abs(v2 - v) < 1e-9 * dv.Length
                u, v = u2, v2
                if fini:
                    break
            return u, v
    cache = {}

    def Wp(fu, fv):
        cle = (iu[round(fu, 9)], iv[round(fv, 9)])
        if cle not in cache:
            u, v = uv_de(*cle)
            cache[cle] = (Lh * du.NormalizedParameterAt(u), Lv * dv.NormalizedParameterAt(v))
        return cache[cle]

    def glissees(pos, rang, f, module):
        """Début de chaque travée dans la rangée n° rang, décalage compris, même celui qui n'est pas dessiné."""
        if vieux:
            return [p + (rang % n) / float(n) * module for p in pos[:-1]]
        return [a + (f if rang % 2 else 0.0) * (b - a) for a, b in zip(pos, pos[1:])]

    montants, traverses, cellules = [], [], []
    if croise:
        ni_, nj_ = len(PU) - 1, len(PV) - 1
        # un cadre va jusqu'à la vraie hauteur (ou abscisse) de celui contre lequel il s'arrête ; là où il file, la coupure est sans effet
        y = lambda i, j: PV[j] if j in (0, nj_) or not MT.montant_saute(i, j) else t[i][j]
        x = lambda i, j: PU[i] if i in (0, ni_) or MT.montant_saute(i, j) else m[i][j]
        for i in range(1, ni_):
            for j in range(nj_):
                montants.append((Wp(m[i][j], y(i, j)), Wp(m[i][j], y(i, j + 1)), i, j, MT.montant_saute(i, j), MT.montant_saute(i, j + 1), False))
        for j in range(1, nj_):
            for i in range(ni_):
                traverses.append((Wp(x(i, j), t[i][j]), Wp(x(i + 1, j), t[i][j]), i, j, not MT.montant_saute(i, j),
                                  not MT.montant_saute(i + 1, j), False))
        for i in range(ni_):
            for j in range(nj_):
                a, b, c, d = m[i][j], m[i + 1][j], t[i][j], t[i][j + 1]
                cellules.append((i, j, [Wp(a, c), Wp(b, c), Wp(b, d), Wp(a, d)]))
                if MT.etoilee(eu, i) and MT.etoilee(ev, j):
                    etoilees.add((i, j))
    elif not par_col:
        for j in range(len(PV) - 1):
            v0, v1 = PV[j], PV[j + 1]
            for q, c in enumerate(rangs[j]):
                montants.append((Wp(c, v0), Wp(c, v1), q + 1, j, n > 1, n > 1, False))
            cols = [PU[0]] + rangs[j] + [PU[-1]]
            for q in range(len(cols) - 1):
                cellules.append((q, j, [Wp(cols[q], v0), Wp(cols[q + 1], v0), Wp(cols[q + 1], v1), Wp(cols[q], v1)]))
                if eu and MT.etoilee(ev, j) and MT.etoilee(eu, MT.travee_de(glissees(PU, j, fu, mu), cols[q], cols[q + 1])):
                    etoilees.add((q, j))
        for j in range(1, len(PV) - 1):
            pts = _fusion([PU[0], PU[-1]], rangs[j - 1], rangs[j])
            for q in range(len(pts) - 1):
                traverses.append((Wp(pts[q], PV[j]), Wp(pts[q + 1], PV[j]), q, j, n == 1, n == 1, n > 1))
    else:
        for i in range(len(PU) - 1):
            u0, u1 = PU[i], PU[i + 1]
            for q, r in enumerate(rangs[i]):
                traverses.append((Wp(u0, r), Wp(u1, r), i, q + 1, True, True, False))
            lig = [PV[0]] + rangs[i] + [PV[-1]]
            for q in range(len(lig) - 1):
                cellules.append((i, q, [Wp(u0, lig[q]), Wp(u1, lig[q]), Wp(u1, lig[q + 1]), Wp(u0, lig[q + 1])]))
                if ev and MT.etoilee(eu, i) and MT.etoilee(ev, MT.travee_de(glissees(PV, i, fv, mv), lig[q], lig[q + 1])):
                    etoilees.add((i, q))
        for i in range(1, len(PU) - 1):
            pts = _fusion([PV[0], PV[-1]], rangs[i - 1], rangs[i])
            for q in range(len(pts) - 1):
                montants.append((Wp(PU[i], pts[q]), Wp(PU[i], pts[q + 1]), i, q, False, False, True))
    bord = [Wp(PU[0], PV[0]), Wp(PU[-1], PV[0]), Wp(PU[-1], PV[-1]), Wp(PU[0], PV[-1])]
    cotes = {}                        # ce que chaque décalage déplace, pour le schéma de la fenêtre
    if croise:
        l = next(((m[i][0], m[i][2], i) for i in range(1, len(PU) - 1) if len(PV) > 3 and abs(m[i][0] - m[i][2]) > 1e-9), None)
        if l:
            cotes["decalage_u"] = [Wp(min(l[:2]), PV[1]), Wp(max(l[:2]), PV[1])]
        l = next(((t[0][j], t[2][j], j) for j in range(1, len(PV) - 1) if len(PU) > 3 and abs(t[0][j] - t[2][j]) > 1e-9), None)
        if l:
            cotes["decalage_v"] = [Wp(PU[1], min(l[:2])), Wp(PU[1], max(l[:2]))]
    elif n > 1 and len(rangs) > 1 and rangs[1]:
        cotes["decalage_v" if par_col else "decalage_u"] = [Wp(PU[1], PV[0]), Wp(PU[1], rangs[1][0])] if par_col else [Wp(PU[0], PV[1]), Wp(rangs[1][0], PV[1])]
    return {"Lh": Lh, "Lv": Lv, "ni": len(PU) - 1, "nj": len(PV) - 1, "marge": marge,
            "montants": montants, "traverses": traverses, "cellules": cellules, "cadre": bord,
            "pas": min(mu * Lh, mv * Lv), "pasH": mu * Lh, "cotes": cotes,
            "etoilees": etoilees, "etoiles": (bool(eu), bool(ev)), "calage": calage, "croise": croise, "par_col": par_col}


# ----------------------------------------------------------------------------
# Géométrie plane (plan développé W et repères locaux)
# ----------------------------------------------------------------------------
def _unit(v):
    v = rg.Vector3d(v)
    v.Unitize()
    return v


def _aire(poly):
    a = 0.0
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        a += x0 * y1 - x1 * y0
    return a / 2.0


def _convexe(poly):
    n = len(poly)
    sgn = 0
    for i in range(n):
        (x0, y0), (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n], poly[(i + 2) % n]
        c = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
        if abs(c) < 1e-12:
            continue
        s = 1 if c > 0 else -1
        if sgn and s != sgn:
            return False
        sgn = s
    return True


def _inset(poly, d):
    """Contour (sens trigonométrique) décalé vers l'intérieur de d."""
    n = len(poly)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L   # normale à gauche = intérieur
        lines.append(((x0 + nx * d, y0 + ny * d), (dx, dy)))
    out = []
    for i in range(n):
        (p, r), (q, s) = lines[i - 1], lines[i]
        den = r[0] * s[1] - r[1] * s[0]
        if abs(den) < 1e-12 * (math.hypot(*r) * math.hypot(*s) or 1.0):
            out.append(q)
            continue
        t = ((q[0] - p[0]) * s[1] - (q[1] - p[1]) * s[0]) / den
        out.append((p[0] + t * r[0], p[1] + t * r[1]))
    return out


def _sans_petits_cotes(poly, d):
    """Retire les sommets qui font un côté plus court que d (bords de face détourée) : un côté
    minuscule ferait partir le retrait à l'infini."""
    pts = list(poly)
    change = True
    while change and len(pts) > 3:
        change = False
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            if math.hypot(b[0] - a[0], b[1] - a[1]) < d:
                # garde le sommet le plus « anguleux » des deux : on retire b
                del pts[(i + 1) % n]
                change = True
                break
    return pts


def _retrait(poly, d):
    """Contour décalé vers l'intérieur de d ; si un angle trop aigu fait sortir un sommet du
    contour, homothétie vers le centre à la place (panneau de bord en pointe)."""
    out = _inset(poly, d)
    if _aire(out) > 0 and all(_dedans([poly], x, y) for x, y in out):
        return out
    n = len(poly)
    cx, cy = sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n
    r = min(math.hypot(p[0] - cx, p[1] - cy) for p in poly) or 1.0
    f = max(0.0, 1.0 - d / r)
    return [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in poly]


def _sans_doublons(poly, eps):
    out = []
    for p in poly:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append(p)
    while len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def _debut_bas(poly):
    """Même contour, commençant au sommet le plus bas (puis le plus à gauche)."""
    i0 = min(range(len(poly)), key=lambda i: (round(poly[i][1], 9), poly[i][0]))
    return poly[i0:] + poly[:i0]


def _dp(pts, tol):
    """Indices conservés (Douglas-Peucker) d'une suite de Point3d."""
    n = len(pts)
    if n < 3:
        return list(range(n))
    keep = [False] * n
    keep[0] = keep[-1] = True
    pile = [(0, n - 1)]
    while pile:
        a, b = pile.pop()
        if b - a < 2:
            continue
        ln = rg.Line(pts[a], pts[b])
        dmax, im = -1.0, -1
        for i in range(a + 1, b):
            d = ln.DistanceTo(pts[i], True)
            if d > dmax:
                dmax, im = d, i
        if dmax > tol:
            keep[im] = True
            pile.append((a, im))
            pile.append((im, b))
    return [i for i in range(n) if keep[i]]


def _ecart(pts):
    """Écart de planéité : plus grande distance des sommets au plan moyen (normale de Newell,
    passant par le centre des sommets ; pour un quadrangle, les quatre écarts sont égaux)."""
    n = len(pts)
    if n < 4:
        return 0.0
    c = rg.Point3d(sum(p.X for p in pts) / n, sum(p.Y for p in pts) / n, sum(p.Z for p in pts) / n)
    nx = ny = nz = 0.0
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        nx += (a.Y - b.Y) * (a.Z + b.Z)
        ny += (a.Z - b.Z) * (a.X + b.X)
        nz += (a.X - b.X) * (a.Y + b.Y)
    L = math.sqrt(nx * nx + ny * ny + nz * nz)
    if L < 1e-15:
        return 0.0
    return max(abs(((p.X - c.X) * nx + (p.Y - c.Y) * ny + (p.Z - c.Z) * nz) / L) for p in pts)


def _plan_moyen(pts, vers):
    """(centre, normale unitaire tournée comme vers) du plan moyen des sommets : celui de _ecart."""
    n = len(pts)
    c = rg.Point3d(sum(p.X for p in pts) / n, sum(p.Y for p in pts) / n, sum(p.Z for p in pts) / n)
    v = rg.Vector3d(0, 0, 0)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        v = v + rg.Vector3d.CrossProduct(a - c, b - c)
    if v.Length < 1e-12 or abs(v * vers) < 1e-9 * v.Length:
        return c, vers
    v.Unitize()
    if v * vers < 0:
        v.Reverse()
    return c, v


def _triangles(Q):
    """Les deux triangles d'une maille coupée selon sa plus petite diagonale."""
    return [(0, 1, 2), (0, 2, 3)] if Q[0].DistanceTo(Q[2]) <= Q[1].DistanceTo(Q[3]) else [(0, 1, 3), (1, 2, 3)]


def _sortie(p3, maille, coupee, n=8):
    """Plus grande distance entre la surface et le panneau plan de la maille (ou ses deux triangles), sur toute la maille et
    pas seulement à ses coins : c'est ce dont le panneau sort du mur, ou s'y enfonce."""
    Q = [p3(q) for q in maille]
    if len(Q) != 4:
        return _ecart(Q)
    vers = rg.Vector3d.CrossProduct(Q[2] - Q[0], Q[3] - Q[1])
    tris = _triangles(Q) if coupee else [(0, 1, 2, 3)]
    plans = [_plan_moyen([Q[q] for q in t], vers) for t in tris]
    pire = 0.0
    for i in range(n + 1):
        for j in range(n + 1):
            s, t = i / float(n), j / float(n)
            w = (1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t
            p = p3(tuple(sum(w[q] * maille[q][a] for q in range(4)) for a in (0, 1)))
            cote = 0 if not coupee or (t <= s if tris[0] == (0, 1, 2) else s + t <= 1.0) else 1
            c, v = plans[cote]
            pire = max(pire, abs((p - c) * v))
    return pire


def _seg_inter(p, q, a, b):
    """(t, s) du croisement des segments pq et ab (bornes comprises), ou None."""
    rx, ry = q[0] - p[0], q[1] - p[1]
    sx, sy = b[0] - a[0], b[1] - a[1]
    den = rx * sy - ry * sx
    if abs(den) < 1e-18:
        return None
    wx, wy = a[0] - p[0], a[1] - p[1]
    t = (wx * sy - wy * sx) / den
    s = (wx * ry - wy * rx) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= s <= 1 + 1e-9:
        return t, s
    return None


def _dedans(loops, x, y):
    """Point dans la région (pair-impair sur toutes les boucles : les trous sont exclus)."""
    c = False
    for pts in loops:
        n = len(pts)
        j = n - 1
        for i in range(n):
            xi, yi = pts[i]
            xj, yj = pts[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                c = not c
            j = i
    return c


def _dist_seg(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay
    t = 0.0 if L2 < 1e-30 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


class _Region(object):
    """Contour de la face dans le plan développé W : boucles (la première extérieure)."""

    def __init__(self, loops, eps):
        self.loops = loops
        self.eps = eps
        self.segs = []
        for pts in loops:
            n = len(pts)
            for i in range(n):
                a, b = pts[i], pts[(i + 1) % n]
                self.segs.append((a, b, min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])))

    def proches(self, x0, x1, y0, y1):
        e = self.eps
        for s in self.segs:
            if s[3] < x0 - e or s[2] > x1 + e or s[5] < y0 - e or s[4] > y1 + e:
                continue
            yield s

    def dedans(self, x, y):
        return _dedans(self.loops, x, y)

    def au_bord(self, p):
        e = self.eps * 10
        return any(_dist_seg(p, s[0], s[1]) <= e for s in self.proches(p[0], p[0], p[1], p[1]))

    def decoupe(self, a, b):
        """Morceaux (t0, t1) du segment ab à l'intérieur de la région."""
        ts = [0.0, 1.0]
        for s in self.proches(min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])):
            r = _seg_inter(a, b, s[0], s[1])
            if r and 1e-9 < r[0] < 1 - 1e-9:
                ts.append(r[0])
        ts.sort()
        out = []
        for t0, t1 in zip(ts[:-1], ts[1:]):
            if t1 - t0 < 1e-9:
                continue
            m = (t0 + t1) / 2.0
            if self.dedans(a[0] + (b[0] - a[0]) * m, a[1] + (b[1] - a[1]) * m):
                if out and abs(out[-1][1] - t0) < 1e-9:
                    out[-1] = (out[-1][0], t1)
                else:
                    out.append((t0, t1))
        return out

    def etat(self, cell):
        """"plein", "vide" ou "partiel" pour une cellule convexe (sens trigonométrique)."""
        xs, ys = [p[0] for p in cell], [p[1] for p in cell]
        n = len(cell)
        cx, cy = sum(xs) / n, sum(ys) / n
        dedans = [self.dedans(x + (cx - x) * 1e-4, y + (cy - y) * 1e-4) for x, y in cell]
        bord = False
        for s in self.proches(min(xs), max(xs), min(ys), max(ys)):
            for i in range(n):
                r = _seg_inter(cell[i], cell[(i + 1) % n], s[0], s[1])
                if r and 1e-7 < r[0] < 1 - 1e-7 and 1e-7 < r[1] < 1 - 1e-7:
                    bord = True
                    break
            if bord:
                break
            # sommet du contour strictement dans la cellule (trou, pointe)
            if self._dans_cellule(cell, s[0]):
                bord = True
                break
        if not bord and all(dedans):
            return "plein"
        if not bord and not any(dedans):
            return "vide"
        return "partiel"

    def _dans_cellule(self, cell, p):
        n = len(cell)
        for i in range(n):
            a, b = cell[i], cell[(i + 1) % n]
            L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            if ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / L <= self.eps * 10:
                return False
        return True

    def decoupe_cellule(self, cell, tol):
        """Contours (sens trigonométrique) de cellule ∩ région, par les booléens de courbes de Rhino."""
        crv = lambda pts: rg.PolylineCurve([rg.Point3d(x, y, 0) for x, y in list(pts) + [pts[0]]])

        def booleen(f, a, b):
            try:
                return list(f(a, b, tol) or [])
            except TypeError:
                return list(f(a, b) or [])

        res = booleen(rg.Curve.CreateBooleanIntersection, crv(cell), crv(self.loops[0]))
        for trou in self.loops[1:]:
            suite = []
            for r in res:
                suite += booleen(rg.Curve.CreateBooleanDifference, r, crv(trou))
            res = suite
        out = []
        for r in res:
            ok, pl = r.TryGetPolyline()
            if not ok:
                pc = r.ToPolyline(0, 0, 0.1, 0.0, 0.0, tol, 0.0, 0.0, True)
                if pc is None:
                    continue
                ok, pl = pc.TryGetPolyline()
                if not ok:
                    continue
            pts = _sans_doublons([(p.X, p.Y) for p in pl], self.eps)
            if len(pts) < 3 or abs(_aire(pts)) < self.eps:
                continue
            if _aire(pts) < 0:
                pts.reverse()
            out.append(pts)
        # un contour contenu dans un autre est un trou (trou de la face tombé dans la cellule) :
        # le panneau garde son contour extérieur
        return [c for c in out if not any(d is not c and _dedans([d], *c[0]) for d in out)]


def _region(face, srf, G, pas):
    """Région de la face dans W. Face non détourée : le rectangle de la surface."""
    Lh, Lv = G["Lh"], G["Lv"]
    eps = 1e-7 * (Lh + Lv)
    m = G.get("marge") or 0.0
    rect = [(m, m), (Lh - m, m), (Lh - m, Lv - m), (m, Lv - m)]
    if face is None or face.IsSurface:
        return _Region([rect], eps)
    du, dv = srf.Domain(0), srf.Domain(1)
    ext, trous = [], []
    for lp in face.Loops:
        c = lp.To3dCurve()
        if c is None:
            continue
        segs = c.DuplicateSegments() or [c]
        pts = []
        for sg in segs:
            n = max(2, min(400, int(sg.GetLength() / (pas / 6.0)) + 1))
            ts = sg.DivideByCount(n, True) or [sg.Domain.Min, sg.Domain.Max]
            for t in list(ts)[:-1]:
                ok, u, v = srf.ClosestPoint(sg.PointAt(t))
                if ok:
                    pts.append((Lh * du.NormalizedParameterAt(u), Lv * dv.NormalizedParameterAt(v)))
        pts = _sans_doublons(pts, eps * 10)
        if len(pts) < 3:
            continue
        exterieur = lp.LoopType == rg.BrepLoopType.Outer
        if (_aire(pts) > 0) != exterieur:
            pts.reverse()
        (ext if exterieur else trous).append(pts)
    if not ext:
        return _Region([rect], eps)
    loops = ext[:1] + trous
    if m > 0:   # marge : contour ramené dans le rectangle intérieur
        loops = [q for q in (_dans_rect(lp, m, m, Lh - m, Lv - m) for lp in loops) if len(q) >= 3 and abs(_aire(q)) > eps]
        if not loops:
            return _Region([rect], eps)
    return _Region(loops, eps)


def _dans_rect(poly, x0, y0, x1, y1):
    """Polygone découpé par un rectangle (Sutherland-Hodgman), sens conservé."""
    def coupe(pts, dedans, inter):
        out = []
        for q in range(len(pts)):
            a, b = pts[q - 1], pts[q]
            if dedans(b):
                if not dedans(a):
                    out.append(inter(a, b))
                out.append(b)
            elif dedans(a):
                out.append(inter(a, b))
        return out

    def ix(x):
        return lambda a, b: (x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))

    def iy(y):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]), y)
    pts = list(poly)
    for dedans, inter in ((lambda p: p[0] >= x0, ix(x0)), (lambda p: p[0] <= x1, ix(x1)),
                          (lambda p: p[1] >= y0, iy(y0)), (lambda p: p[1] <= y1, iy(y1))):
        if not pts:
            break
        pts = coupe(pts, dedans, inter)
    return pts


def _r(x, nd=4):
    return round(float(x), nd)


def _plane_xf(origin, xaxis, yaxis):
    return rg.Transform.PlaneToPlane(rg.Plane.WorldXY, rg.Plane(origin, xaxis, yaxis))


# ----------------------------------------------------------------------------
# Pièces : (catégorie, nom de l'objet GDL, paramètres, transformation)
# ----------------------------------------------------------------------------
def loi_identite(role, i, j, s, t, vals, p=None):
    """Loi de variation par défaut. Une loi reçoit le rôle de la pièce, ses indices dans la trame,
    ses coordonnées normalisées (s horizontal, t vertical, 0..1) et ses paramètres ; elle rend les
    paramètres à utiliser (ex. profondeur d'un montant, opacité d'un panneau selon un attracteur)."""
    return vals


def _capot(opt):
    """Saillie du cadre devant le plan des panneaux (m)."""
    return min(0.05, opt["profondeur"] / 3.0)


def _epaisseur_pleine(opt, nu=NU_DU_VERRE):
    """(derrière, devant) d'un panneau plein, en mètres depuis le plan des panneaux, vers l'extérieur : au nu du verre moins le retrait,
    et toujours 3 mm au moins derrière la face des cadres, sans quoi les deux faces se confondraient (cadres plats des boiseries)."""
    devant = min(nu, _capot(opt) - 0.003) - (opt.get("retrait_plein") or 0.0)
    return devant - (opt.get("epaisseur_plein") or 0.04), devant


def _cadre(nom, p0, p1, normale, opt, k, cat, coupe0=None, coupe1=None):
    """coupe0, coupe1 : normale (repère du monde) du plan de coupe passant par p0 ou p1, tournée vers
    le cadre (coupe d'onglet) ; None : coupe droite."""
    a = p1 - p0
    L = a.Length
    if L < 1e-6:
        return None
    a.Unitize()
    n = normale - a * (normale * a)
    if n.Length < 1e-9:
        return None
    n.Unitize()
    x = rg.Vector3d.CrossProduct(n, a)
    Lm = L / k
    prof, larg = opt["profondeur"], opt["largeur"]
    capot = _capot(opt)
    vals = {
        "iDetlevel3D": 4, "ZZYZX": _r(Lm),
        "ac_frameWidth": _r(larg), "ac_frameDepth": _r(prof), "ac_frameBackDepth": _r(prof - capot),
        # coupes d'extrémité droites (plan de coupe : normale côté conservé, distance)
        "CWFRAME_TOP_CUTTYPE": 0, "CWFRAME_TOP_CUTPLANE": [0, 0, -1, _r(Lm)],
        "CWFRAME_BOTTOM_CUTTYPE": 0, "CWFRAME_BOTTOM_CUTPLANE": [0, 0, 1, 0],
    }

    def local(v, sens):
        v = rg.Vector3d(v)
        if not v.Unitize():
            return None
        d = [v * x, v * n, v * a]
        return d if d[2] * sens > 0.2 else None     # plan presque parallèle à l'axe : coupe droite
    d = local(coupe0, 1) if coupe0 is not None else None
    if d:
        vals["CWFRAME_BOTTOM_CUTPLANE"] = [_r(d[0], 6), _r(d[1], 6), _r(d[2], 6), 0]
    d = local(coupe1, -1) if coupe1 is not None else None
    if d:
        vals["CWFRAME_TOP_CUTPLANE"] = [_r(d[0], 6), _r(d[1], 6), _r(d[2], 6), _r(-d[2] * Lm, 6)]
    return (cat, nom, vals, _plane_xf(p0, x, n))


def _panneau(nom, pts, normale, opt, k, cat, detail=4):
    """pts : contour (Point3d, 3 sommets ou plus, le premier côté en bas), projeté sur le plan
    passant par le premier sommet, de normale « normale » (vers l'extérieur)."""
    q0 = pts[0]
    nrm = _unit(normale)
    X = pts[1] - q0
    X = X - nrm * (X * nrm)
    if X.Length < 1e-9:
        return None
    X.Unitize()
    Y = rg.Vector3d.CrossProduct(nrm, X)
    proj = [((q - q0) * X / k, (q - q0) * Y / k) for q in pts]
    if _aire(proj) < 0:
        proj.reverse()
    hw = opt["largeur"] / 2.0
    feuillure = min(0.015, hw * 0.6)
    proj = _sans_petits_cotes(proj, hw * 0.5)
    if len(proj) < 3 or _aire(proj) <= 1e-4:
        return None
    libre = _retrait(proj, hw)
    pan = _retrait(proj, hw - feuillure)
    if _aire(pan) <= 1e-4 or _aire(libre) <= 0:
        return None
    ox, oy = min(p[0] for p in pan), min(p[1] for p in pan)
    sh = lambda poly: [[_r(x - ox), _r(y - oy)] for (x, y) in poly]
    pan_s = sh(pan)
    A = max(p[0] for p in pan_s)
    B = max(p[1] for p in pan_s)
    if A <= 0.01 or B <= 0.01:
        return None
    vals = {
        "iDetlevel3D": detail, "A": _r(A), "B": _r(B), "panelThk": _r(opt["epaisseur"]),
        "AC_FrameAxisCoords": sh(proj), "AC_PanelCoords": pan_s, "AC_clampFreeRegionCoords": sh(libre),
    }
    if nom == PLEIN:
        z0, z1 = _epaisseur_pleine(opt)
        vals = {"A": _r(A), "B": _r(B), "contour": pan_s, "z0": _r(z0), "z1": _r(z1)}
    origine = q0 + X * (ox * k) + Y * (oy * k)
    return (cat, nom, vals, _plane_xf(origine, X, Y))


def _elargie(cell, gain, opt, region, echelle):
    """Maille de W agrandie de gain (unités du modèle) du côté où le cadre intérieur est retiré. Au bord du mur, rien ne change."""
    if gain <= 0:
        return cell
    out_ = [list(p) for p in cell]
    sx, sy = echelle(sum(p[0] for p in cell) / 4.0, sum(p[1] for p in cell) / 4.0)
    for a, b, absent, axe, d in ((0, 3, not opt["montant"], 0, -gain / sx), (1, 2, not opt["montant"], 0, gain / sx),
                                 (0, 1, not opt["traverse"], 1, -gain / sy), (3, 2, not opt["traverse"], 1, gain / sy)):
        if absent and not region.au_bord(((cell[a][0] + cell[b][0]) / 2.0, (cell[a][1] + cell[b][1]) / 2.0)):
            out_[a][axe] += d
            out_[b][axe] += d
    return [tuple(p) for p in out_]


def _joint(opt):
    return JOINT if opt.get("joint") is None else opt["joint"]


def _place_porte(opt, i, j, ni):
    """"porte", "fenetre" (réglages avancés) ou None : ce qui occupe cette maille entière."""
    porte_i = (opt.get("porteTravee") or 0) - 1
    if porte_i < 0 or porte_i >= ni:
        porte_i = ni // 2
    if opt.get("porte") and j == 0 and i == porte_i:
        return "porte"
    return "fenetre" if opt.get("fenetre") and j == (opt.get("fenetreRang") or 1) - 1 else None


def _epaisseur_bloc(nom, A, B, mode, k):
    """(derrière, devant) d'un bloc ajusté à une case A x B (m), en mètres depuis le plan des panneaux, ou None."""
    import gdl_ajuste_bloc as AB
    idef = sc.doc.InstanceDefinitions.Find(nom) if sc.doc else None
    bb = AB.boite(idef) if idef is not None else None
    if bb is None:
        return None
    d, s = bb.Diagonal, 1.0
    if mode == AB.PROPORTIONS and d.X > 1e-9 and d.Z > 1e-9:
        s = min(A * k / d.X, B * k / d.Z)
    return -bb.Max.Y * s / k, -bb.Min.Y * s / k          # dans le bloc, l'extérieur est du côté des Y négatifs


def ouvrants(srf, G, opt, k, region):
    """{(i, j): ouvrant, ou raison de n'en pas faire (mur_rideau_ouvrant.RAISONS)} des cases étoilées. opt : passé par sources().
    Un ouvrant : {"coins": case réduite où poser le panneau (Point3d), "normale", "tourne": Transform ou None, "chassis", "poignee":
    (paramètres, transformation) ou None, "traits": [suites de Point3d] pour l'aperçu, "W": centre}."""
    res = {}
    if not G["etoilees"]:
        return res
    Lh, Lv, surch = G["Lh"], G["Lv"], opt.get("surcharges") or {}
    du, dv = srf.Domain(0), srf.Domain(1)
    pt3 = lambda x, y: srf.PointAt(du.ParameterAt(x / Lh), dv.ParameterAt(y / Lv))
    hw, capot = opt["largeur"] / 2.0, _capot(opt)
    prise = min(FEUILLURE, hw * 0.6)
    jeu, profil = opt.get("ouvrant_jeu") or MO.JEU, opt.get("ouvrant_profil") or MO.PROFIL
    genre, angle = opt.get("ouvrant_type") or MO.GAUCHE, float(opt.get("ouvrant_angle") or 0.0)
    admis = max((opt.get("ecart") or 0.0) * k, sc.doc.ModelAbsoluteTolerance if sc.doc else 1e-6)
    suit = opt.get("mode") in (MODE_SUIVRE, MODE_EPOUSE)  # cadres courbes, ou droits d'un nœud à l'autre

    def echelle(x, y):
        hx, hy = Lh * 1e-3, Lv * 1e-3
        x0, x1, y0, y1 = max(0.0, x - hx), min(Lh, x + hx), max(0.0, y - hy), min(Lv, y + hy)
        return (pt3(x1, y) - pt3(x0, y)).Length / (x1 - x0) or 1.0, (pt3(x, y1) - pt3(x, y0)).Length / (y1 - y0) or 1.0

    def un(i, j, cell):
        nom = surch.get("panneau|%d|%d" % (i, j), opt[TYPES_PANNEAU[MT.type_de(opt, i, j)]]) or ""
        etat = region.etat(cell)
        if etat != "plein":
            return MO.COUPEE if etat == "partiel" else None
        if _place_porte(opt, i, j, G["ni"]):
            return MO.PRISE
        if not nom:
            return MO.VIDE
        bloc = R.nature(nom)[0] == "bloc" or nom.startswith(R.SELECTION)
        C = [pt3(*p) for p in cell]
        if opt.get("mode") != MODE_EPOUSE and opt.get("forme", FORME_TRIANGLES) == FORME_TRIANGLES and not bloc and _ecart(C) > admis:
            return MO.TRIANGLE
        forme = opt.get("ouvrant_forme") if bloc or nom == PLEIN else MO.CHASSIS
        poly = _elargie(cell, (hw + jeu - max(_joint(opt), jeu) / 2.0) * k, opt, region, echelle)
        Q = [pt3(*p) for p in poly]
        o, n = _plan_moyen(Q, _unit(rg.Vector3d.CrossProduct(Q[1] - Q[0], Q[3] - Q[0])))
        # repère vu de dehors : y vers le haut ; sur une nappe presque horizontale, selon v
        y = rg.Vector3d(0, 0, 1) if abs(n.Z) < 0.985 else Q[3] - Q[0]
        y = _unit(y - n * (y * n))
        x = rg.Vector3d.CrossProduct(y, n)
        plat = lambda p: ((p - o) * x / k, (p - o) * y / k)
        monde = lambda p: o + x * (p[0] * k) + y * (p[1] * k) + n * ((p[2] if len(p) > 2 else 0.0) * k)
        P, rangs = MO.ranger([plat(p) for p in Q])
        # épaisseur, d'après le panneau
        e = _epaisseur_pleine(opt) if nom == PLEIN else (NU_DU_VERRE - opt["epaisseur"], NU_DU_VERRE)
        if forme != MO.AFFLEURANT:
            e = MO.epaisseur(e, capot, opt["profondeur"] - capot)
        elif bloc:
            l, h = MO.largeurs(P)
            e = _epaisseur_bloc(R.nature(nom)[1], l - 2 * hw, h - 2 * hw, opt.get("ajustement"), k) or e
        # les cadres voisins suivent la surface : l'ouvrant plan doit rester dans leur épaisseur, et entre eux
        derriere, devant = max(opt["profondeur"] - capot + e[0], 0.005), max(capot - e[1], 0.005)
        serre = 0.0
        for a in range(4):
            p0, p1 = poly[a], poly[(a + 1) % 4]
            A, B = Q[a], Q[(a + 1) % 4]
            d = _unit(B - A)
            dedans = rg.Vector3d.CrossProduct(n, d)
            for q in range(9 if suit else 2):
                f = q / 8.0 if suit else float(q)
                v = pt3(p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f)
                if not -devant <= (v - o) * n / k <= derriere:
                    return MO.COURBE
                serre = max(serre, (v - A) * dedans / k)
        if serre > 0.015:
            return MO.COURBE
        T = MO.tracer(P, hw + (serre if serre > 1e-4 else 0.0), genre, forme, e, jeu, profil)
        if T == MO.PETITE:
            return T
        r = {"coins": None, "normale": n, "tourne": None, "chassis": None, "poignee": None, "traits": [], "W": (sum(p[0] for p in cell) / 4.0, sum(p[1] for p in cell) / 4.0)}
        # la case réduite : le panneau y est pris comme dans les montants ; affleurant, il va jusqu'au jeu
        case_ = MO.retrait(T["ext"], profil - hw if T["int"] else prise - hw)
        r["coins"] = [monde(case_[rangs.index(q)]) for q in range(4)]           # dans l'ordre de la maille : même sens du panneau qu'ailleurs
        ferme, tourne = T["axe"] is None or not angle, lambda p: p
        if not ferme:
            a, b = monde(T["axe"][0]), monde(T["axe"][1])
            r["tourne"] = rg.Transform.Rotation(math.radians(angle), b - a, a)
            tourne = lambda p: MO.tourner(p, T["axe"], angle)
        x0, y0 = min(p[0] for p in T["ext"]), min(p[1] for p in T["ext"])
        if T["int"]:
            s = lambda L: [[_r(p[0] - x0, 5), _r(p[1] - y0, 5)] for p in L]
            r["chassis"] = ({"A": _r(max(p[0] for p in T["ext"]) - x0), "B": _r(max(p[1] for p in T["ext"]) - y0), "ext": s(T["ext"]), "int": s(T["int"]),
                             "z0": _r(e[0]), "z1": _r(e[1])}, _plane_xf(monde((x0, y0)), x, y))
            r["bord"] = [monde(MO.retrait(T["ext"], prise - hw)[rangs.index(q)]) for q in range(4)]
        if T["poignee"]:
            (cx, cy), (tx, ty), z = [T["poignee"][q] for q in ("centre", "sens", "z")]
            X = x * ty - y * tx                             # largeur ; Y de la poignée : là où pointe la béquille ; z vers l'extérieur
            r["poignee"] = ({"A": _r(LARGEUR_POIGNEE), "B": _r(min(LONGUEUR_POIGNEE, MANCHE + T["poignee"]["place"]))},
                            _plane_xf(monde((cx, cy, z)) - X * (LARGEUR_POIGNEE / 2.0 * k) - (x * tx + y * ty) * (MANCHE * k), X, x * tx + y * ty))
        boucle = lambda L, z: [monde(tourne((p[0], p[1], z))) for p in L + L[:1]]
        r["traits"] = [boucle(T["ext"], e[1])] + ([boucle(T["int"], e[1])] if T["int"] else [])
        if T["symbole"]:
            r["traits"].append([monde(tourne((p[0], p[1], e[1]))) for p in T["symbole"]])
        return r
    for i, j, cell in G["cellules"]:
        if (i, j) in G["etoilees"]:
            v = un(i, j, cell)
            if v is not None:
                res[i, j] = v
    return res


def _phrase_ouvrants(opt, G, O):
    return MO.phrase(G["etoiles"][0], G["etoiles"][1], [q if not isinstance(q, dict) else None for q in O.values()],
                     opt.get("ouvrant_type") or MO.GAUCHE, float(opt.get("ouvrant_angle") or 0.0))


def _droite(srf, Lh, Lv):
    """Le plan déroulé W est-il le mur lui-même, sans échelle ni biais ? (rectangle, même percé ou détouré)"""
    du, dv = srf.Domain(0), srf.Domain(1)
    P = lambda a, b: srf.PointAt(du.ParameterAt(a), dv.ParameterAt(b))
    o, x, y, tol = P(0, 0), P(1, 0) - P(0, 0), P(0, 1) - P(0, 0), 1e-4 * (Lh + Lv)
    return abs(x.Length - Lh) < tol and abs(y.Length - Lv) < tol and abs(x * y) < tol * (Lh + Lv) and all(
        (P(a, b) - o - x * a - y * b).Length < tol for a in (0, .3, 1) for b in (0, .4, 1))


def _carreau(nom):
    """Un panneau que le recouvrement sait incliner : plein, ou bloc du dessin. Un vitrage reste droit."""
    return nom == PLEIN or R.nature(nom)[0] == "bloc"


def recouvrement(srf, G, opt, k, O=None):
    """{"r": recouvrement (unités du modèle, 0 s'il ne s'applique pas), "angles": {(i, j): inclinaison}, "sans": cases que rien ne recouvre, "devant",
    "texte"}. opt : passé par sources()."""
    res = {"r": 0.0, "angles": {}, "sans": set(), "devant": 0.0, "texte": ""}
    r = (opt.get("recouvrement") or 0.0) * k
    if r <= 0:
        return res
    surch = opt.get("surcharges") or {}
    nom = lambda i, j: surch.get("panneau|%d|%d" % (i, j), opt[TYPES_PANNEAU[MT.type_de(opt, i, j)]]) or ""
    noms = dict(((i, j), nom(i, j)) for i, j, _c in G["cellules"])
    carreaux = set(n for n in noms.values() if _carreau(n))

    def refus(pourquoi):
        return dict(res, texte="recouvrement sans effet, " + pourquoi + ".")
    if opt.get("permuter"):
        return refus("la trame est couchée : ses rangs sont verticaux")
    if not srf.IsPlanar(1e-4 * k) or not _droite(srf, G["Lh"], G["Lv"]):
        return refus("il demande un mur plan : sur une surface courbe les panneaux restent posés dessus, à joint ouvert")
    if opt["traverse"]:
        return refus("les traverses l'empêchent : choisir « Aucun » pour la traverse")
    if G["croise"]:
        return refus("il demande des rangs qui filent, ou des colonnes : un seul des deux décalages")
    if not carreaux:
        return refus("il vaut pour un panneau plein ou un bloc du dessin")
    e = opt.get("epaisseur_plein") or 0.04
    ep = 0.0
    hauteurs, suites = {}, {}
    for i, j, c in G["cellules"]:
        hauteurs[i, j] = c[3][1] - c[0][1]
        suites.setdefault(i if G["par_col"] else 0, {})[j] = hauteurs[i, j]
    for n in carreaux:
        if n == PLEIN:
            ep = max(ep, e)
        else:
            b = _epaisseur_bloc(R.nature(n)[1], (G["cellules"][0][2][1][0] - G["cellules"][0][2][0][0]) / k, max(hauteurs.values()) / k + r / k, opt.get("ajustement"), k)
            ep = max(ep, b[1] - b[0] if b else 0.0)
    angles = {}
    for c, s in suites.items():
        A = MC.incliner([s[j] for j in sorted(s)], r, ep * k, JEU_RECOUVREMENT * k)
        if A is None:
            return refus("un panneau de %s cm est trop épais pour une partie vue de %s cm" % (MC.nombre(ep * 100, 1), MC.nombre(min(s.values()) / k * 100, 1)))
        angles[c] = dict(zip(sorted(s), A))
    O = O or {}
    # rien à recouvrir sous une case dont la voisine du dessous n'est pas un panneau de ce genre
    autres = [(i, j, c[0][0], c[1][0]) for i, j, c in G["cellules"] if isinstance(O.get((i, j)), dict) or not _carreau(noms[i, j]) or _place_porte(opt, i, j, G["ni"])]
    par_rang = {}
    for i, j, a, b in autres:
        par_rang.setdefault(j, []).append((i, a, b))
    sans = set()
    for i, j, c in G["cellules"]:
        if j == 0 or any((not G["par_col"] or i2 == i) and min(b, c[1][0]) - max(a, c[0][0]) > 1e-3 * k for i2, a, b in par_rang.get(j - 1, ())):
            sans.add((i, j))
    A = [math.degrees(a) for s in angles.values() for a in s.values()]
    H = [h / k * 100 for h in hauteurs.values()]
    dit = lambda L, n: MC.nombre(min(L), n) if max(L) - min(L) < .6 * 10 ** -n else "%s à %s" % (MC.nombre(min(L), n), MC.nombre(max(L), n))
    res.update(r=r, sans=sans, angles=dict(((i, j), angles[i if G["par_col"] else 0][j]) for i, j, _c in G["cellules"]),
               devant=(_capot(opt) + 0.001) * k if opt["montant"] or opt["bord"] else 0.0,
               texte="recouvrement : %s cm vus, pièces de %s cm, inclinées de %s° pour reposer sur le rang du dessous" % (
                   dit(H, 2), dit([h + r / k * 100 for h in H], 2), dit(A, 1)))
    if autres:
        res["texte"] += " ; %d case(s) à vitrage, porte ou ouvrant restent droites" % len(autres)
    return res


JEU_RECOUVREMENT = 0.0005       # m, entre une pièce et celle sur laquelle elle repose


class _Net(object):
    """Panneaux sans cadre d'un mur plan : joint exact partout, recouvrement, coupe exacte au ras des baies."""

    def __init__(self, srf, G, opt, k, region, RC):
        self.opt, self.k, self.region, self.RC = opt, k, region, RC
        du, dv, Lh, Lv = srf.Domain(0), srf.Domain(1), G["Lh"], G["Lv"]
        P = lambda a, b: srf.PointAt(du.ParameterAt(a), dv.ParameterAt(b))
        self.o, self.x, self.y = P(0, 0), _unit(P(1, 0) - P(0, 0)), _unit(P(0, 1) - P(0, 0))
        self.n = rg.Vector3d.CrossProduct(self.x, self.y)
        self.bords = (G["marge"], G["marge"], Lh - G["marge"], Lv - G["marge"])
        self.tol = 1e-4 * k
        self.boucles = region.loops if MC.droites(region.loops, self.tol) else None
        if self.boucles:
            self.boucles = [[b for a, b, c in zip(B[-1:] + B[:-1], B, B[1:] + B[:1]) if not (
                abs(a[0] - c[0]) <= self.tol and abs(b[0] - c[0]) <= self.tol or abs(a[1] - c[1]) <= self.tol and abs(b[1] - c[1]) <= self.tol)] for B in self.boucles]

    def contours(self, x0, y0, x1, y1):
        if self.boucles:                 # sans etat() : il se trompe quand le côté d'une baie croise la case sur un point du contour échantillonné
            return MC.couper(x0, y0, x1, y1, self.boucles, self.tol)
        E = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        etat = self.region.etat(E)
        if etat == "plein":
            return [E]
        return [] if etat == "vide" else self.region.decoupe_cellule(E, self.region.eps * 10)

    def pieces(self, nom, i, j, cell, bloc):
        """[((catégorie, source, réglages, transformation), attributs)] d'une case."""
        k, opt, RC = self.k, self.opt, self.RC
        x0, y0, x1, y1 = cell[0][0], cell[0][1], cell[1][0], cell[3][1]
        jeu, rec = _joint(opt) / 2.0 * k, RC["r"] > 0
        angle = RC["angles"].get((i, j), 0.0)
        a0, a1 = x0 + (0 if abs(x0 - self.bords[0]) < self.tol else jeu), x1 - (0 if abs(x1 - self.bords[2]) < self.tol else jeu)
        if rec:
            b0, b1 = y0 - (0.0 if (i, j) in RC["sans"] else RC["r"]), y1
        else:
            b0, b1 = y0 + (0 if abs(y0 - self.bords[1]) < self.tol else jeu), y1 - (0 if abs(y1 - self.bords[3]) < self.tol else jeu)
        if a1 - a0 < 2e-3 * k or b1 - b0 < 2e-3 * k:
            return []
        utile = lambda P: max(p[1] for p in P) > y0 + self.tol and min(max(p[q] for p in P) - min(p[q] for p in P) for q in (0, 1)) > 2e-3 * k
        vus = [P for P in self.contours(a0, b0, a1, b1) if utile(P)]
        if not vus:
            return []
        s, c = math.sin(angle), math.cos(angle)
        y, n = self.y * c - self.n * s, self.n * c + self.y * s                # le haut de la pièce rentre, sa face regarde un peu vers le haut
        recul = (opt.get("retrait_plein") or 0.0) * k if nom == PLEIN else 0.0
        haut = lambda x: self.o + self.x * x + self.y * b1 + self.n * (RC["devant"] - recul if rec else 0.0)
        dans = lambda P, x: [(round((p[0] - x) / k, 5), round((p[1] - b1) / c / k, 5)) for p in P]      # depuis le haut du dos
        if nom == PLEIN:
            z = (0.0, opt.get("epaisseur_plein") or 0.04) if rec else _epaisseur_pleine(opt)
            out = []
            for P in vus:
                x = min(p[0] for p in P)
                Q = dans(P, x)
                bas = min(q[1] for q in Q)
                v = {"A": _r(max(q[0] for q in Q)), "B": _r(max(q[1] for q in Q) - bas), "contour": [[_r(q[0], 5), _r(q[1] - bas, 5)] for q in Q], "z0": _r(z[0]), "z1": _r(z[1])}
                out.append((("Panneaux", nom, v, _plane_xf(haut(x) + y * (bas * k), self.x, y)), {}))
            return out
        A, B = (a1 - a0) / k, (b1 - b0) / c / k
        e = _epaisseur_bloc(R.nature(nom)[1], A, B, opt.get("ajustement"), k) if rec else None
        o = haut(a0) - y * (B * k) + n * (-e[0] * k if e else 0.0)
        xf, entier = _plane_xf(o, self.x, y), abs(sum(_aire(P) for P in vus) - (a1 - a0) * (b1 - b0)) < self.tol * (a1 - a0 + b1 - b0)
        monte = lambda P: [(p[0], p[1] + B) for p in dans(P, a0)]
        if entier:
            return [(("Panneaux", nom, {"A": _r(A), "B": _r(B)}, xf), {})]
        m = 0.02 * k                                     # plus large que la pièce : la coupe ne passe pas dans ses côtés
        grand = [P for P in self.contours(a0 - m, b0 - m, a1 + m, b1 + m) if utile(P)]
        if opt.get("bloc_bord") == COUPER:
            return [(("Panneaux", nom, {"A": _r(A), "B": _r(B)}, xf), {COUPE: {"taille": [monte(P) for P in grand], "vus": [monte(P) for P in vus]}})]
        out = []
        for P in (monte(P) for P in vus):
            u, v = min(p[0] for p in P), min(p[1] for p in P)
            out.append((("Panneaux", nom, {"A": _r(max(p[0] for p in P) - u), "B": _r(max(p[1] for p in P) - v)}, _plane_xf(o + self.x * (u * k) + y * (v * k), self.x, y)), {}))
        return out


def plafond(srf, opt, k):
    """Combien de panneaux sans rien demander : bien plus quand ce ne sont que des pièces simples, qui se partagent quelques définitions."""
    opt = sources(dict(opt))
    simple = not (opt["montant"] or opt["traverse"] or opt["bord"] or opt.get("porte") or opt.get("fenetre")) and srf.IsPlanar(1e-4 * k)
    return PIECES_MAX if simple and all(not opt[n] or _carreau(opt[n]) for n in TYPES_PANNEAU) else PANNEAUX_MAX


def pieces(srf, opt, k, face=None, plat=False, loi=None):
    """Pièces du mur : (catégorie, source, paramètres, transformation, "role|i|j", à déformer, attributs).
    « À déformer » : la pièce est posée dans le plan développé W et sera déformée sur la surface
    (mode Épousé, ou panneaux cintrés). loi(role, i, j, s, t, vals, p) -> vals : voir loi_identite.
    opt["surcharges"] = {"role|i|j": source} remplace la source de pièces données.
    Rend aussi les panneaux pour l'analyse de planéité : [(sommets 3D, écart)]."""
    opt = sources(dict(opt))
    plane = srf.IsPlanar(1e-4 * k)
    if plane:                           # rien à suivre : composants d'origine, posés droits
        if opt.get("mode") == MODE_SUIVRE:
            opt["mode"] = MODE_FACETTE
            if opt.get("forme") == FORME_CINTRES:
                opt["forme"] = FORME_TRIANGLES
    suivre = opt.get("mode") == MODE_SUIVRE and not plat
    refus = [0]
    G = grille(srf, opt, k, face)
    ni, nj, Lh, Lv = G["ni"], G["nj"], G["Lh"], G["Lv"]
    du, dv = srf.Domain(0), srf.Domain(1)
    hw = opt["largeur"] / 2.0 * k
    forme = FORME_CINTRES if plat else opt.get("forme", FORME_TRIANGLES)
    admis = max((opt.get("ecart") or 0.0) * k, sc.doc.ModelAbsoluteTolerance if sc.doc else 1e-6)
    region = _region(face, srf, G, G["pas"])
    Z = rg.Vector3d(0, 0, 1)
    out, analyses = [], []
    loi = loi or loi_identite
    surch = opt.get("surcharges") or {}
    a_plat = plat
    Lhm, Lvm = Lh / k, Lv / k

    def uv(x, y):
        return du.ParameterAt(x / Lh), dv.ParameterAt(y / Lv)

    def pt3(x, y):
        return srf.PointAt(*uv(x, y))

    def nrm(x, y):
        a, b = _derivees(srf, *uv(x, y))
        return _unit(rg.Vector3d.CrossProduct(a, b))

    def pn(x, y):
        """Point et normale (vers l'extérieur) de la surface, pour mur_rideau_surface."""
        u, v = uv(x, y)
        p, n = srf.PointAt(u, v), srf.NormalAt(u, v)
        return (p.X, p.Y, p.Z), (n.X, n.Y, n.Z)

    def nature(role, i, j, nom):
        """Ce que devient une pièce sur une surface à suivre : "balaye" (volume léger), "bloc" (posé droit, sur le repère
        de sa maille), "deforme" (autre composant, ou composant qui varie)."""
        nom = surch.get("%s|%d|%d" % (role, i, j), nom) or ""
        if nom == PLEIN and role == "panneau":
            return "balaye"
        t, court = R.nature(nom)
        if t == "bloc":
            return "bloc"
        quoi = "panneau" if role == "panneau" else "cadre"
        return "balaye" if _nfc(court or nom) == BALAYES[quoi] and opt.get("loi_role") != role else "deforme"

    def ajoute_volume(nappes, cat, role, i, j, extra=None, plein=False):
        out.append((cat, VOLUME + (PLEIN if plein else "panneau" if role == "panneau" else "cadre"), nappes, None, "%s|%d|%d" % (role, i, j),
                    False, extra or {}))

    def en_W(x, y):
        """Échelles locales de W (unités du modèle par unité de W) : la pièce est dessinée à
        l'échelle réelle puis ramenée dans W, pour que la déformation lui rende ses dimensions."""
        hx, hy = Lh * 1e-3, Lv * 1e-3
        x0, x1 = max(0.0, x - hx), min(Lh, x + hx)
        y0, y1 = max(0.0, y - hy), min(Lv, y + hy)
        sx = (pt3(x1, y) - pt3(x0, y)).Length / (x1 - x0) if x1 > x0 else 1.0
        sy = (pt3(x, y1) - pt3(x, y0)).Length / (y1 - y0) if y1 > y0 else 1.0
        sx, sy = sx if sx > 1e-9 else 1.0, sy if sy > 1e-9 else 1.0
        return sx, sy, rg.Transform.Scale(rg.Plane.WorldXY, 1.0 / sx, 1.0 / sy, 1.0)

    def ajoute(piece, role, i, j, s, t, morph=False, pre=None, extra=None):
        if piece is None:
            return
        cat, nom, vals, xf = piece
        cle = "%s|%d|%d" % (role, i, j)
        nom = surch.get(cle, nom)
        if not nom:
            return   # « Aucun » : cellule ou cadre laissé vide
        p = rg.Point3d(s * Lhm, t * Lvm, 0.0)   # position sur le mur déroulé, en mètres
        try:
            vals = loi(role, i, j, s, t, dict(vals), p)
        except TypeError:
            vals = loi(role, i, j, s, t, dict(vals))
        # rotation, échelles, décalage : transformation de pose ; le reste va au composant GDL
        xv = R.transformation(vals)
        if not xv.IsIdentity:
            sc_ = rg.Transform.Scale(rg.Point3d.Origin, k)
            inv = rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k)
            xf = rg.Transform.Multiply(xf, rg.Transform.Multiply(sc_, rg.Transform.Multiply(xv, inv)))
        if pre is not None:
            xf = rg.Transform.Multiply(pre, xf)
        vals = R.parametres_gdl(vals)
        out.append((cat, nom, vals, xf, cle, morph, extra or {}))

    def cadre(nom, a, b, cat, role, i, j, court0, court1, avant=None, apres=None):
        """Cadre droit entre les points a et b de W, raccourci d'une demi-largeur aux bouts indiqués.
        avant, apres : points de W du cadre voisin (début du précédent, fin du suivant) ; les bouts
        sont alors coupés d'onglet sur la bissectrice de l'angle."""
        mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        pre = None
        plat = a_plat or (suivre and nature(role, i, j, nom) == "deforme")
        if plat:
            sx, sy, pre = en_W(mx, my)
            p0, p1, n = rg.Point3d(a[0] * sx, a[1] * sy, 0), rg.Point3d(b[0] * sx, b[1] * sy, 0), Z
        else:
            p0, p1, n = pt3(*a), pt3(*b), nrm(mx, my)
        ax = p1 - p0
        if ax.Length <= hw * (court0 + court1) + 1e-9:
            return
        ax.Unitize()
        if court0:
            p0 = p0 + ax * hw
        if court1:
            p1 = p1 - ax * hw
        c0 = c1 = None
        if avant is not None or apres is not None:
            P = (lambda q: rg.Point3d(q[0] * sx, q[1] * sy, 0)) if plat else (lambda q: pt3(*q))
            if avant is not None:
                v = p0 - P(avant)
                if v.Unitize() and v * ax > -0.5:      # angle de moins de 120° : onglet
                    c0 = v + ax
            if apres is not None:
                v = P(apres) - p1
                if v.Unitize() and v * ax > -0.5:
                    c1 = -(v + ax)
        ajoute(_cadre(nom, p0, p1, n, opt, k, cat, c0, c1), role, i, j, mx / Lh, my / Lv, plat, pre)

    lerp = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    # montants et traverses intérieurs, coupés par le contour de la face. Une suite continue
    # (traverses d'une trame décalée par rangées, montants d'une trame décalée par colonnes) est
    # posée en tronçons bout à bout, coupés d'onglet ; l'autre famille s'arrête contre elle.
    def balayer(axe, court, coupes=(None, None)):
        return MS.cadre(axe, 2.0 * hw, (opt["profondeur"] - _capot(opt)) * k, _capot(opt) * k, TOL_SURFACE * k,
                        court, coupes)

    def suivies(segs, nom, cat, role):
        """Cadres balayés sur la surface, d'un seul tenant tant que rien ne les coupe. Rend les segments restants : blocs,
        composants déformés, et lignes trop courbées pour la section."""
        reste, lignes_ = [], {}
        for s in segs:
            if nature(role, s[2], s[3], nom) == "balaye":
                lignes_.setdefault(s[2] if role == "montant" else s[3], []).append(s)
            else:
                reste.append(s)
        for l in lignes_.values():
            chaines = []
            for s in sorted(l, key=lambda s: s[0][1 if role == "montant" else 0]):
                a, b, i, j, c0, c1, _continu = s
                for t0, t1 in region.decoupe(a, b):
                    pa, pb = lerp(a, b, t0), lerp(a, b, t1)
                    c0_, c1_ = arret(c0, region.au_bord(pa), role), arret(c1, region.au_bord(pb), role)
                    troncon = (pa, pb, i, j, c0_, c1_, _continu)
                    if chaines and not c0_ and not chaines[-1]["c1"] and _proche(chaines[-1]["pts"][-1], pa, region.eps * 100):
                        chaines[-1]["pts"].append(pb)
                        chaines[-1]["c1"] = c1_
                        chaines[-1]["segs"].append(troncon)
                    else:
                        chaines.append({"pts": [pa, pb], "c0": c0_, "c1": c1_, "segs": [troncon], "i": i, "j": j})
            for c in chaines:
                v = balayer(MS.Axe(pn, c["pts"], True), (hw * bool(c["c0"]), hw * bool(c["c1"])))
                if v is None:
                    refus[0] += 1
                    reste.extend(c["segs"])
                else:
                    ajoute_volume(v, cat, role, c["i"], c["j"])
        return reste

    def arret(court, au_bord, role):
        """Un cadre s'arrête-t-il là, contre un autre ? Non si cet autre est retiré : il continue jusqu'au bout."""
        return bool(opt["bord"]) if au_bord else bool(court and opt["traverse" if role == "montant" else "montant"])

    def familles(segs, nom, cat, role):
        if not opt["traverse" if role == "montant" else "montant"]:      # plus rien ne coupe ces cadres : bout à bout
            segs = [s[:6] + (True,) for s in segs]
        if suivre and nom:
            segs = suivies(segs, nom, cat, role)
        suites = {}
        for a, b, i, j, c0, c1, continu in segs:
            for t0, t1 in region.decoupe(a, b):
                pa, pb = lerp(a, b, t0), lerp(a, b, t1)
                b0, b1 = region.au_bord(pa), region.au_bord(pb)
                if not continu:
                    c0_, c1_ = arret(c0, b0, role), arret(c1, b1, role)
                b0, b1 = b0 and bool(opt["bord"]), b1 and bool(opt["bord"])
                if continu:
                    suites.setdefault(j if role == "traverse" else i, []).append((pa, pb, i, j, b0, b1))
                else:
                    cadre(nom, pa, pb, cat, role, i, j, c0_, c1_)
        for chaine in suites.values():
            chaine.sort(key=lambda e: (e[0][0], e[0][1]) if role == "traverse" else (e[0][1], e[0][0]))
            for q, (pa, pb, i, j, b0, b1) in enumerate(chaine):
                lie0 = q > 0 and _proche(chaine[q - 1][1], pa, region.eps * 100)
                lie1 = q + 1 < len(chaine) and _proche(chaine[q + 1][0], pb, region.eps * 100)
                cadre(nom, pa, pb, cat, role, i, j, b0, b1,
                      chaine[q - 1][0] if lie0 else None, chaine[q + 1][1] if lie1 else None)

    familles(G["montants"], opt["montant"], "Montants", "montant")
    familles(G["traverses"], opt["traverse"], "Traverses", "traverse")

    # cadres de bord : le long du contour, coupés aux croisements de la trame et aux angles,
    # en segments droits qui ne s'écartent pas du contour de plus d'une demi-largeur
    lignes = [(e[0], e[1]) for e in G["montants"] + G["traverses"]]
    lignes = [(a, b, min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])) for a, b in lignes]
    def bord_suivi(L, boucle):
        """Cadre de bord balayé : un par côté, entre deux angles du contour. False si la section ne passe pas."""
        n = len(boucle)
        angles = []
        for e in range(n):
            a, o, b = boucle[e - 1], boucle[e], boucle[(e + 1) % n]
            v1, v2 = (o[0] - a[0], o[1] - a[1]), (b[0] - o[0], b[1] - o[1])
            l = math.hypot(*v1) * math.hypot(*v2)
            if l > 0 and (v1[0] * v2[0] + v1[1] * v2[1]) / l < math.cos(math.radians(25)):
                angles.append(e)
        if len(angles) < 2:                       # contour lisse : deux moitiés
            angles = [angles[0] if angles else 0]
            angles = sorted(set(angles + [(angles[0] + n // 2) % n]))
        runs = [[boucle[q % n] for q in range(a, b + 1)] for a, b in zip(angles, angles[1:] + [angles[0] + n])]
        axes = [MS.Axe(pn, r, True) for r in runs]
        m, volumes = len(axes), []
        for q, axe in enumerate(axes):
            v = balayer(axe, (0.0, 0.0), (MS.onglet(axe, 0, (axes[q - 1], 1)), MS.onglet(axe, 1, (axes[(q + 1) % m], 0))))
            if v is None:
                refus[0] += 1
                return False
            volumes.append(v)
        for q, (r, v) in enumerate(zip(runs, volumes)):
            vertical = abs(r[-1][1] - r[0][1]) / Lv > abs(r[-1][0] - r[0][0]) / Lh
            ajoute_volume(v, "Montants" if vertical else "Traverses", "bord", L, q)
        return True

    for L, boucle in enumerate(region.loops):
        n = len(boucle)
        if suivre and opt["bord"] and nature("bord", L, -1, opt["bord"]) == "balaye" and \
                not any(c.startswith("bord|%d|" % L) for c in surch) and bord_suivi(L, boucle):
            continue
        pts, noeuds = [], []
        for e in range(n):
            a, b = boucle[e], boucle[(e + 1) % n]
            p_, q_ = boucle[e - 1], b
            v1 = (a[0] - p_[0], a[1] - p_[1])
            v2 = (q_[0] - a[0], q_[1] - a[1])
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            angle = (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2) if l1 * l2 > 0 else 1.0
            pts.append(a)
            noeuds.append(angle < math.cos(math.radians(25)))
            x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
            hits = []
            for g in lignes:
                if g[3] < x0 or g[2] > x1 or g[5] < y0 or g[4] > y1:
                    continue
                r = _seg_inter(a, b, g[0], g[1])
                if r:
                    hits.append(r[0])
            for t in sorted(hits):
                if t <= 1e-9:
                    noeuds[-1] = True
                elif t < 1 - 1e-9:
                    pts.append(lerp(a, b, t))
                    noeuds.append(True)
        if not any(noeuds):
            pas = max(1, len(pts) // max(3, int(round(region_perimetre(boucle) / G["pasH"]))))
            for q in range(0, len(pts), pas):
                noeuds[q] = True
        idx = [q for q in range(len(pts)) if noeuds[q]]
        segs = []
        for a_i, b_i in zip(idx, idx[1:] + [idx[0] + len(pts)]):
            run = [pts[q % len(pts)] for q in range(a_i, b_i + 1)]
            run3 = [pt3(*p) for p in run]
            garde = _dp(run3, hw)
            for g0, g1 in zip(garde[:-1], garde[1:]):
                segs.append((run[g0], run[g1]))
        # le contour est fermé : chaque cadre est coupé d'onglet avec ses deux voisins
        for m, (a, b) in enumerate(segs):
            vertical = abs(b[1] - a[1]) / Lv > abs(b[0] - a[0]) / Lh
            avant, apres = (segs[m - 1][0], segs[(m + 1) % len(segs)][1]) if len(segs) > 1 else (None, None)
            cadre(opt["bord"], a, b, "Montants" if vertical else "Traverses", "bord", L, m, False, False,
                  avant, apres)

    # panneaux, porte, fenêtres
    def n_plein(poly, bord):
        return len(poly) == 4 and not bord

    def panneau(poly, nom, cat, det, role, i, j, triangulable, bord=False):
        if bord and len(poly) > 4:
            # panneau de bord : contour simplifié comme les cadres de bord (écart d'une demi-largeur),
            # sinon un bord courbe donnerait une multitude de sommets et des triangles effilés
            Q0 = [pt3(*p) for p in poly]
            far = max(range(len(poly)), key=lambda q: Q0[0].DistanceTo(Q0[q]))
            g1 = _dp(Q0[:far + 1], hw)
            g2 = _dp(Q0[far:] + [Q0[0]], hw)
            garde = g1 + [far + q for q in g2[1:-1]]
            if len(garde) >= 3:
                poly = [poly[q] for q in garde]
        Q = [pt3(*p) for p in poly]
        dev = _ecart(Q)
        genre = nature(role, i, j, nom) if role == "panneau" else "bloc"     # porte, fenêtre : toujours planes
        cintre = forme == FORME_CINTRES and not (suivre and genre == "bloc")
        if cintre and not a_plat and genre == "balaye" and n_plein(poly, bord):
            plein = surch.get("%s|%d|%d" % (role, i, j), nom) == PLEIN
            z0, z1 = _epaisseur_pleine(opt, opt["epaisseur"] / 2.0) if plein else (-opt["epaisseur"] / 2.0, opt["epaisseur"] / 2.0)
            v = MS.panneau(pn, poly, hw - min(FEUILLURE, opt["largeur"] / 2.0 * 0.6) * k, (z1 - z0) * k, TOL_SURFACE * k, (z0 + z1) / 2.0 * k)
            if v is not None:
                ajoute_volume(v, cat, role, i, j, None, plein)
                return
            cintre = False                        # maille plus petite que ses cadres
        nappe = None
        if role == "panneau" and suivre and forme == FORME_CINTRES and not plane and genre == "bloc" and n_plein(poly, bord):
            nappe = MS.panneau(pn, poly, hw - min(FEUILLURE, opt["largeur"] / 2.0 * 0.6) * k, 0.0, TOL_SURFACE * k)   # la découpe d'un vitrage
        coupee = triangulable and genre != "bloc" and forme == FORME_TRIANGLES and dev > admis and _convexe(poly)
        if not (cintre and suivre):
            analyses.append((Q, dev, "%s|%d|%d" % (role, i, j), _sortie(lambda q: pt3(*q), poly, coupee)))
        n_ = len(poly)
        cx, cy = sum(p[0] for p in poly) / n_, sum(p[1] for p in poly) / n_
        s, t = cx / Lh, cy / Lv
        extra = {MR_ECART: "%.1f" % (dev / k * 1000.0)}
        if nappe is not None:
            extra[NAPPE] = nappe[0]
        if cintre:
            sx, sy, pre = en_W(cx, cy)
            pts = [rg.Point3d(x * sx, y * sy, 0) for x, y in poly]
            ajoute(_panneau(nom, pts, Z, opt, k, cat, det), role, i, j, s, t, True, pre, extra)
            return
        nc = nrm(cx, cy)
        if not coupee and not plane:              # une seule facette : plan moyen de la maille. Celui de son premier coin,
            c0, nc = _plan_moyen(Q, nc)           # avec la normale de la surface, sortait du mur de plus du double de l'écart
            Q = [q - nc * ((q - c0) * nc) for q in Q]
        if coupee:
            tris = _triangles(Q) if n_ == 4 else [(0, q, q + 1) for q in range(1, n_ - 1)]
            for tri in tris:
                pts = [Q[q] for q in tri]
                nt = rg.Vector3d.CrossProduct(pts[1] - pts[0], pts[2] - pts[0])
                if nt * nc < 0:
                    nt.Reverse()
                ajoute(_panneau(nom, pts, nt, opt, k, cat, det), role, i, j, s, t, False, None, extra)
            return
        ajoute(_panneau(nom, Q, nc, opt, k, cat, det), role, i, j, s, t, False, None, extra)

    def elargie(cell):
        """Maille agrandie du côté où le cadre intérieur est retiré : le panneau va jusqu'au joint, au lieu de s'arrêter à la
        feuillure d'un cadre absent. Au bord du mur, le panneau garde son retrait."""
        gain = hw - min(FEUILLURE, opt["largeur"] / 2.0 * 0.6) * k - _joint(opt) / 2.0 * k
        return _elargie(cell, gain, opt, region, lambda x, y: en_W(x, y)[:2])

    O = ouvrants(srf, G, opt, k, region)
    RC = recouvrement(srf, G, opt, k, O)
    net = _Net(srf, G, opt, k, region, RC) if RC["r"] or (_fin(opt) and not (opt["montant"] or opt["traverse"] or opt["bord"])) else None
    if net is not None and not (plane and _droite(srf, Lh, Lv)):
        net = None
    if RC["texte"]:
        print("Mur-rideau : " + RC["texte"])
    for c, quoi in (("v", "rangs"), ("u", "travées")):
        if (G["calage"] or {}).get(c):
            C = G["calage"][c]
            print("Mur-rideau, calage : " + MC.phrase(C, C["tailles"], k / 100.0, quoi, float(opt.get("calage_max") or DEFORMATION) / 100.0))

    def couper(nom, cell, i, j):
        """Bloc d'une case découpée : posé comme dans la case entière, et coupé à ce qui en reste. False si la case ne s'y prête pas."""
        prise = min(FEUILLURE, opt["largeur"] / 2.0 * 0.6) * k
        Q = [pt3(*p) for p in elargie(cell)]
        c0, nc = _plan_moyen(Q, nrm(sum(p[0] for p in cell) / 4.0, sum(p[1] for p in cell) / 4.0))
        plat = lambda L: [q - nc * ((q - c0) * nc) for q in L]
        piece = _panneau(nom, plat(Q), nc, opt, k, "Panneaux")
        if piece is None:
            return False
        sx, sy = en_W(cell[0][0], cell[0][1])[:2]
        m = 2 * (hw - prise) + 0.02 * k              # contour pris plus large que la case : la coupe ne passe pas dans les côtés du bloc
        grand = [(cell[0][0] - m / sx, cell[0][1] - m / sy), (cell[1][0] + m / sx, cell[1][1] - m / sy), (cell[2][0] + m / sx, cell[2][1] + m / sy), (cell[3][0] - m / sx, cell[3][1] + m / sy)]
        ok, inv = piece[3].TryGetInverse()
        L = {"taille": [], "vus": []}
        for cle, contours in (("taille", region.decoupe_cellule(grand, region.eps * 10)), ("vus", region.decoupe_cellule(cell, region.eps * 10))):
            for poly in contours:
                q = _panneau(nom, plat([pt3(*p) for p in _debut_bas(poly)]), nc, opt, k, "Panneaux")
                if q is None:
                    continue
                pts = [inv * (q[3] * rg.Point3d(x * k, y * k, 0)) for x, y in q[2]["AC_PanelCoords"]]
                L[cle].append([(p.X / k, p.Y / k) for p in pts])
        if not ok or not L["taille"] or not L["vus"]:
            return False
        ajoute(piece, "panneau", i, j, cell[0][0] / Lh, cell[0][1] / Lv, False, None, {COUPE: L})
        return True

    def ouvrir(o, nom, i, j, cell):
        """L'ouvrant d'une case : le panneau dans sa case réduite, le châssis, la poignée, tournés ensemble. Jamais déformés."""
        s, t = o["W"][0] / Lh, o["W"][1] / Lv
        if not (forme == FORME_CINTRES and suivre):
            Q = [pt3(*p) for p in cell]
            analyses.append((Q, _ecart(Q), "panneau|%d|%d" % (i, j), _sortie(lambda q: pt3(*q), cell, False)))
        ajoute(_panneau(nom, o["coins"], o["normale"], opt, k, "Panneaux"), "panneau", i, j, s, t, False, o["tourne"])
        for role, cat in ((PIECE_CHASSIS, "Ouvrants"), (PIECE_POIGNEE, "Poignées")):
            if o[role] is None:
                continue
            vals, xf = o[role]
            autre = surch.get("%s|%d|%d" % (role, i, j))         # pièce remplacée à la main
            piece = (cat, role, vals, xf)
            if autre and R.nature(autre)[0] != "bloc":           # un panneau de la bibliothèque prend la place du châssis, pas de la poignée
                if role == PIECE_POIGNEE:
                    continue
                piece = _panneau(autre, o["bord"], o["normale"], opt, k, cat)
            ajoute(piece, role, i, j, s, t, False, o["tourne"])

    for i, j, cell in G["cellules"]:
        if True:  # noqa (indentation de l'ancienne double boucle)
            nom = surch.get("panneau|%d|%d" % (i, j), opt[TYPES_PANNEAU[MT.type_de(opt, i, j)]]) or ""
            bloc = R.nature(nom)[0] == "bloc"
            if net is not None and (bloc or nom == PLEIN) and not isinstance(O.get((i, j)), dict) and not _place_porte(opt, i, j, ni):
                for piece, extra in net.pieces(nom, i, j, cell, bloc):
                    ajoute(piece, "panneau", i, j, (cell[0][0] + cell[1][0]) / 2.0 / Lh, (cell[0][1] + cell[3][1]) / 2.0 / Lv, False, None, extra)
                continue
            etat = region.etat(cell)
            if etat == "vide":
                continue
            if isinstance(O.get((i, j)), dict):
                ouvrir(O[i, j], opt[TYPES_PANNEAU[MT.type_de(opt, i, j)]], i, j, cell)
                continue
            if bloc and etat != "plein" and not a_plat and opt.get("bloc_bord") == COUPER and couper(nom, cell, i, j):
                continue
            if etat == "plein":
                polys = [elargie(cell)]
            else:
                polys = region.decoupe_cellule(cell, region.eps * 10)
                if not polys:
                    cx = sum(p[0] for p in cell) / 4.0
                    cy = sum(p[1] for p in cell) / 4.0
                    polys = [cell] if region.dedans(cx, cy) else []
            for poly in polys:
                nom, cat, det, role = opt[TYPES_PANNEAU[MT.type_de(opt, i, j)]], "Panneaux", 4, "panneau"
                if etat == "plein":
                    place = _place_porte(opt, i, j, ni)
                    if place == "porte":
                        nom, cat, det, role = opt["porte"], "Portes", 1, "porte"
                    elif place:
                        nom, cat, det, role = opt["fenetre"], "Fenêtres", 1, "fenetre"
                else:
                    poly = _debut_bas(poly)
                panneau(poly, nom, cat, det, role, i, j, role == "panneau", etat != "plein")
    if refus[0]:
        print("Mur-rideau : surface trop courbée pour %d cadre(s) de cette section ; posés droits, d'un nœud à l'autre." % refus[0])
    if any(G["etoiles"]):
        print("Mur-rideau : " + _phrase_ouvrants(opt, G, O))
    return out, (ni + 1, nj + 1), analyses


def _proche(a, b, eps):
    return abs(a[0] - b[0]) <= eps and abs(a[1] - b[1]) <= eps


def region_perimetre(pts):
    n = len(pts)
    return sum(math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1]) for i in range(n))


def couleur_ecart(r):
    """Vert (plan) -> jaune (écart admis) -> rouge (trois fois l'écart admis)."""
    if r <= 1.0:
        f = max(0.0, r)
        return Color.FromArgb(int(60 + 180 * f), 190, 70)
    f = min(1.0, (r - 1.0) / 2.0)
    return Color.FromArgb(230, int(190 * (1.0 - f) + 40 * f), 60)

# ----------------------------------------------------------------------------
# Construction dans le document
# ----------------------------------------------------------------------------
_SPECS = {}


def _prisme(contour, z0, z1, rgb):
    """Contour (m, courbe ou points) épaissi de z0 à z1."""
    if isinstance(contour, (list, tuple)):
        pts = [rg.Point3d(p[0], p[1], z0) for p in contour]
        contour = rg.PolylineCurve(pts + pts[:1])
    e = rg.Extrusion.Create(contour, z1 - z0, True)
    if e is None:
        return []
    b = e.GetBoundingBox(True)
    if b.Min.Z < z0 - 1e-6:                     # Rhino extrude vers la normale du contour, qui peut être vers le bas
        e.Translate(0, 0, z0 - b.Min.Z)
    b = e.ToBrep()
    return [(b, rgb, "solid")] if b is not None else []


def _plaque(v):
    """Panneau plein : son contour, épaissi (repère du panneau, en mètres)."""
    return _prisme(v["contour"], v["z0"], v["z1"], FI.PLEIN_GDL)


def _chassis(v):
    """Châssis d'un ouvrant : quatre profils coupés d'onglet, chacun avec son fil."""
    E, N = v["ext"], v["int"]
    return [q for i in range(4) for q in _prisme([E[i], E[(i + 1) % 4], N[(i + 1) % 4], N[i]], v["z0"], v["z1"], FI.METAL_GDL)]


LARGEUR_POIGNEE, LONGUEUR_POIGNEE, MANCHE = 0.026, 0.165, 0.035        # m ; MANCHE : de son bout rond à l'axe de la béquille


def _oblong(x0, x1, y0, y1, z):
    """Contour à deux bouts ronds, allongé selon y."""
    r, m, c = (x1 - x0) / 2.0, (x0 + x1) / 2.0, rg.PolyCurve()
    p = lambda x, y: rg.Point3d(x, y, z)
    c.Append(rg.Line(p(x1, y0 + r), p(x1, y1 - r)))
    c.Append(rg.Arc(p(x1, y1 - r), p(m, y1), p(x0, y1 - r)))
    c.Append(rg.Line(p(x0, y1 - r), p(x0, y0 + r)))
    c.Append(rg.Arc(p(x0, y0 + r), p(m, y0), p(x1, y0 + r)))
    return c


def _bequille(v):
    """Poignée, côté intérieur (z négatif) : platine, tige et béquille."""
    l, a, n = LARGEUR_POIGNEE, MANCHE, FI.METAL_GDL
    tige = rg.Cylinder(rg.Circle(rg.Plane(rg.Point3d(l / 2.0, a, -0.046), rg.Vector3d(0, 0, 1)), 0.007), 0.038).ToBrep(True, True)
    return (_prisme(_oblong(0.0, l, 0.0, 2 * a, -0.009), -0.009, 0.0, n) + [(tige, n, "solid")]
            + _prisme(_oblong(l / 2.0 - 0.01, l / 2.0 + 0.01, a - 0.01, v["B"], -0.056), -0.056, -0.044, n))


_FICHE_PLEINE = {"id": "MR-plein", "dialog_title": "Panneau plein", "version": "1", "general": [], "tabs": [], "build": _plaque}
_FICHES = {PLEIN: _FICHE_PLEINE,
           PIECE_CHASSIS: dict(_FICHE_PLEINE, id="MR-chassis", dialog_title="Châssis ouvrant", build=_chassis),
           PIECE_POIGNEE: dict(_FICHE_PLEINE, id="MR-poignee", dialog_title="Poignée", build=_bequille)}


def _spec(nom):
    if nom in _FICHES:
        return _FICHES[nom]
    if nom not in _SPECS:
        _SPECS[nom] = gdl_lib.spec_for(nom)
    return _SPECS[nom]


def _valeurs(spec, vals):
    v = core.defaults_of(spec["tabs"], spec["general"])
    v.update(vals)
    return v


def _calque(doc, cat):
    parent = doc.Layers.FindByFullPath(CALQUE, -1)
    if parent < 0:
        lay = rdo.Layer()
        lay.Name = CALQUE
        parent = doc.Layers.Add(lay)
    full = CALQUE + "::" + cat
    idx = doc.Layers.FindByFullPath(full, -1)
    if idx < 0:
        couleurs = {"Montants": (90, 90, 95), "Traverses": (120, 120, 125), "Panneaux": (120, 170, 200),
                    "Portes": (150, 110, 80), "Ouvrants": (90, 90, 95), "Poignées": (70, 70, 74), "Fenêtres": (110, 150, 120)}
        lay = rdo.Layer()
        lay.Name = cat
        lay.ParentLayerId = doc.Layers[parent].Id
        c = couleurs.get(cat, (100, 100, 100))
        lay.Color = Color.FromArgb(c[0], c[1], c[2])
        idx = doc.Layers.Add(lay)
    return idx


def _marquer(attr, mur_id, opt, source, blocs=None):
    attr.SetUserString(MR_ID, mur_id)
    attr.SetUserString(MR_PARAMS, opt if not isinstance(opt, dict) else json.dumps(opt, sort_keys=True, ensure_ascii=not IRONPYTHON))
    attr.SetUserString(MR_SOURCE, source)
    if blocs:                      # empreinte des blocs du dessin employés (gdl_bloc_source)
        import gdl_bloc_source as BS
        attr.SetUserString(BS.CLE, blocs)


def _morphable(g):
    if isinstance(g, rg.Extrusion):
        g = g.ToBrep()
    else:
        g = g.Duplicate()
    try:
        if not g.IsDeformable:
            g.MakeDeformable()
    except Exception:
        pass
    return g


def _bbox_def(idef):
    bb = rg.BoundingBox.Empty
    for o in idef.GetObjects():
        bb.Union(o.Geometry.GetBoundingBox(True))
    return bb


def _repere(lignes):
    xf = rg.Transform.Identity
    for r in range(3):
        for c in range(3):
            xf[r, c] = lignes[r][c]
    return xf


# repère normalisé de gdl_ajuste_bloc (X largeur, Y épaisseur, Z hauteur) -> repères des composants
_VERS_PANNEAU = ((1, 0, 0), (0, 0, 1), (0, -1, 0))    # panneau : x = X, y = Z, z (extérieur) = -Y
_VERS_CADRE = ((-1, 0, 0), (0, -1, 0), (0, 0, 1))     # cadre : axe z = Z, y (extérieur) = -Y


def _xf_bloc(doc, idef, cat, vals, k, mode=None):
    """Bloc Rhino quelconque ajusté à la pièce (gdl_ajuste_bloc) : panneau -> case A x B (étiré, ou
    proportions gardées et centré) ; montant, traverse -> longueur ZZYZX, section conservée."""
    import gdl_ajuste_bloc as AB
    bb = AB.boite(idef)
    if bb is None:
        return None
    if cat in ("Montants", "Traverses"):
        return rg.Transform.Multiply(_repere(_VERS_CADRE), AB.barre(bb, vals["ZZYZX"] * k))
    x = AB.case(bb, vals["A"] * k, vals["B"] * k, mode or AB.ETIRER)
    return rg.Transform.Multiply(_repere(_VERS_PANNEAU), x)


class _Progression(object):
    """Barre de progression de Rhino et arrêt par Échap (sans effet hors de Rhino)."""

    def __init__(self, n, texte):
        self.n, self.i, self.ok = max(1, n), 0, False
        try:
            import Rhino.UI
            Rhino.UI.StatusBar.ShowProgressMeter(0, self.n, texte, True, True)
            self.ok = True
        except Exception:
            pass

    def avance(self):
        """Rend True si l'utilisateur a appuyé sur Échap."""
        self.i += 1
        if self.i % 5:
            return False
        if self.ok:
            try:
                import Rhino.UI
                Rhino.UI.StatusBar.UpdateProgressMeter(self.i, True)
            except Exception:
                pass
        try:
            import scriptcontext
            return bool(scriptcontext.escape_test(False, True))
        except Exception:
            return False

    def fin(self):
        if self.ok:
            try:
                import Rhino.UI
                Rhino.UI.StatusBar.HideProgressMeter()
            except Exception:
                pass


def _surface_de(nappe):
    """Nappe de mur_rideau_surface -> surface NURBS."""
    du, dv, c = nappe
    nu, nv = MS.intervalles((du, dv, c))
    s = rg.NurbsSurface.Create(3, False, du + 1, dv + 1, len(c), len(c[0]))
    for i, l in enumerate(c):
        for j, p in enumerate(l):
            s.Points.SetPoint(i, j, rg.Point3d(*p))
    for i, t in enumerate(MS.noeuds(nu)):
        s.KnotsU[i] = t
    for i, t in enumerate(MS.noeuds(nv)):
        s.KnotsV[i] = t
    return s


def _carre(coins):
    """Les quatre coins d'une case rangés (bas gauche, bas droite, haut droite, haut gauche) ; coins : dans le sens direct."""
    i = min(range(4), key=lambda q: coins[q][0] + coins[q][1])
    return [coins[(i + q) % 4] for q in range(4)]


def _nappe_de_case(vals, xf, k, nappe, tol):
    """Surface où mettre un bloc de panneau pour qu'il remplisse sa case : la nappe découpée dans le mur, ou les quatre coins de la case
    plane. None si la case est un rectangle plan à tol près : le bloc y est posé tel quel. xf : place du rectangle A x B."""
    A, B = vals["A"] * k, vals["B"] * k
    coins = vals.get("AC_PanelCoords") or []
    if nappe is None:
        if len(coins) != 4:
            return None                          # triangle, bord détouré : rectangle qui entoure la case
        q = []
        for x, y in _carre(coins):
            p = rg.Point3d(x * k, y * k, 0)
            p.Transform(xf)
            q.append((p.X, p.Y, p.Z))
        nappe = (1, 1, [[q[0], q[3]], [q[1], q[2]]])
    s, ecart = _surface_de(nappe), 0.0
    du, dv = s.Domain(0), s.Domain(1)
    for i in range(5):
        for j in range(5):
            p = rg.Point3d(A * i / 4.0, B * j / 4.0, 0)
            p.Transform(xf)
            ecart = max(ecart, p.DistanceTo(s.PointAt(du.ParameterAt(i / 4.0), dv.ParameterAt(j / 4.0))))
    z = rg.Vector3d(0, 0, 1)
    z.Transform(xf)
    if ecart < tol or s.NormalAt(du.Mid, dv.Mid) * z <= 0:
        return None
    return s


def _contenu_bloc(idef, xf, prof=0):
    """[(géométrie en place, attributs)] d'un bloc, blocs imbriqués compris."""
    out = []
    for o in idef.GetObjects() or []:
        if isinstance(o, rdo.InstanceObject):
            if prof < 8:
                out += _contenu_bloc(o.InstanceDefinition, rg.Transform.Multiply(xf, o.InstanceXform), prof + 1)
            continue
        if not isinstance(o.Geometry, (rg.Brep, rg.Extrusion, rg.Mesh, rg.Surface, rg.Curve, rg.SubD)):
            continue
        g = _morphable(o.Geometry)
        g.Transform(xf)
        out.append((g, o.Attributes))
    return out


def _habit(doc, attr, a):
    """Attributs d'un objet sorti de son bloc : sa couleur et sa matière, le calque et les textes du mur."""
    r, c = a.Duplicate(), doc.Layers[a.LayerIndex] if a.LayerIndex >= 0 else None
    r.LayerIndex = attr.LayerIndex
    r.RemoveFromAllGroups()
    if c is not None and a.ColorSource == rdo.ObjectColorSource.ColorFromLayer:
        r.ObjectColor, r.ColorSource = c.Color, rdo.ObjectColorSource.ColorFromObject
    if c is not None and a.MaterialSource == rdo.ObjectMaterialSource.MaterialFromLayer and c.RenderMaterialIndex >= 0:
        r.MaterialIndex, r.MaterialSource = c.RenderMaterialIndex, rdo.ObjectMaterialSource.MaterialFromObject
    textes = attr.GetUserStrings()
    for cle in textes.AllKeys:
        r.SetUserString(cle, textes[cle])
    return r


def _fleche(s):
    """Plus grand écart entre la surface d'une case et ses cordes, dans chaque sens et en diagonale."""
    du, dv, pire = s.Domain(0), s.Domain(1), 0.0
    P = [[s.PointAt(du.ParameterAt(i / 4.0), dv.ParameterAt(j / 4.0)) for j in range(5)] for i in range(5)]
    for L in P + [list(c) for c in zip(*P)] + [[P[i][i] for i in range(5)], [P[i][4 - i] for i in range(5)]]:
        for q in (1, 2, 3):
            pire = max(pire, L[q].DistanceTo(L[0] + (L[4] - L[0]) * (q / 4.0)))
    return pire


def _affiner_maillage(m, s, taille, tol, plafond=20000):
    """Maillage aux faces partagées en quatre jusqu'à suivre la surface s à tol près : la déformation ne porte que les sommets, et un
    grand côté resterait droit dans une case courbe. taille : plus petit côté de la case. Rend m s'il est déjà assez fin."""
    grand = 0.0
    for i in range(m.Faces.Count):
        f = m.Faces[i]
        q = [m.Vertices[j] for j in ((f.A, f.B, f.C, f.D) if f.IsQuad else (f.A, f.B, f.C))]
        grand = max([grand] + [a.DistanceTo(b) for a, b in zip(q, q[1:] + q[:1])])
    e, n, faces = _fleche(s) * min(1.0, grand / taille) ** 2, 0, m.Faces.Count
    while e > tol and n < 5 and faces * 4 <= plafond:
        e, n, faces = e / 4.0, n + 1, faces * 4
    for _ in range(n):
        r = rg.Mesh()
        V = [rg.Point3d(m.Vertices[i]) for i in range(m.Vertices.Count)]
        for p in V:
            r.Vertices.Add(p.X, p.Y, p.Z)
        uv, teint = m.TextureCoordinates.Count == len(V), m.VertexColors.Count == len(V)
        T = [m.TextureCoordinates[i] for i in range(len(V))] if uv else []
        C = [m.VertexColors[i] for i in range(len(V))] if teint else []
        milieux = {}

        def milieu(*q):
            cle = tuple(sorted(q))
            if cle not in milieux:
                d = float(len(q))
                V.append(rg.Point3d(sum(V[i].X for i in q) / d, sum(V[i].Y for i in q) / d, sum(V[i].Z for i in q) / d))
                milieux[cle] = r.Vertices.Add(V[-1].X, V[-1].Y, V[-1].Z)
                if uv:
                    T.append(rg.Point2f(sum(T[i].X for i in q) / d, sum(T[i].Y for i in q) / d))
                if teint:
                    C.append(Color.FromArgb(*[int(sum(getattr(C[i], c) for i in q) / d) for c in ("R", "G", "B")]))
            return milieux[cle]

        for i in range(m.Faces.Count):
            f = m.Faces[i]
            if f.IsQuad:
                a, b, c, d = f.A, f.B, f.C, f.D
                ab, bc, cd, da, o = milieu(a, b), milieu(b, c), milieu(c, d), milieu(d, a), milieu(a, b, c, d)
                for q in ((a, ab, o, da), (ab, b, bc, o), (o, bc, c, cd), (da, o, cd, d)):
                    r.Faces.AddFace(*q)
            else:
                a, b, c = f.A, f.B, f.C
                ab, bc, ca = milieu(a, b), milieu(b, c), milieu(c, a)
                for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)):
                    r.Faces.AddFace(*q)
        for t in T:
            r.TextureCoordinates.Add(t.X, t.Y)
        for c in C:
            r.VertexColors.Add(c)
        m = r
    return m


def _couper(doc, idef, xb, coupe, k, memo):
    """Contenu d'un bloc coupé aux contours : [(géométrie, attributs)] dans le repère de la pièce, ou None si une coupe n'est pas propre. Les mêmes
    coupes ne sont calculées qu'une fois."""
    cle = (idef.Index, tuple(round(xb[i, j], 6) for i in range(3) for j in range(4)), tuple(tuple((round(x, 5), round(y, 5)) for x, y in P) for P in coupe["taille"]))
    if cle in memo:
        return memo[cle]
    memo[cle] = None
    L, tol = _contenu_bloc(idef, xb), doc.ModelAbsoluteTolerance
    bb = rg.BoundingBox.Empty
    for g, _a in L:
        bb.Union(g.GetBoundingBox(True))
    outils = []
    for P in coupe["taille"]:
        d = _prisme([(x * k, y * k) for x, y in P], bb.Min.Z - 0.01 * k, bb.Max.Z + 0.01 * k, None)
        if not d:
            return None
        outils.append((P, d[0][0]))
    out = []
    for g, a in L:
        if isinstance(g, rg.SubD):
            g = g.ToBrep()
        b = g.GetBoundingBox(True)
        coins = (b.Min.X / k, b.Min.Y / k, b.Max.X / k, b.Max.Y / k)
        morceaux = []
        for P, outil in outils:
            place = MC.place(coins, P)
            if place == MC.DEHORS:
                continue
            if place == MC.DEDANS:
                morceaux.append(g.Duplicate())
                continue
            try:
                if isinstance(g, rg.Brep) and g.IsSolid:
                    r = rg.Brep.CreateBooleanIntersection(g, outil, tol)
                    if r is None or any(not q.IsSolid or not q.IsValid for q in r):
                        return None
                elif isinstance(g, rg.Mesh) and g.IsClosed:
                    m = rg.Mesh()
                    for q in rg.Mesh.CreateFromBrep(outil, rg.MeshingParameters.Default):
                        m.Append(q)
                    m.Vertices.CombineIdentical(True, True)
                    r = rg.Mesh.CreateBooleanIntersection([g], [m])
                    if r is None or any(not q.IsClosed for q in r):
                        return None
                else:
                    return None                       # surface ouverte ou courbe : pas de dedans, pas de coupe
            except Exception:
                return None
            r = list(r)
            if not r:                                 # Rhino rend une liste vide aussi bien pour « rien » que pour un échec
                return None
            morceaux += r
        out += [(q, a) for q in morceaux]
    memo[cle] = out
    return out


def _deformer(doc, lots):
    """Blocs de panneau portés sur la surface de leur case. lots : [(rôle, [(géométrie, attributs)], A, B, surface, attributs du mur)]."""
    def un(lot):
        _role, L, A, B, s, _attr = lot
        ref = rg.PlaneSurface(rg.Plane.WorldXY, rg.Interval(0, A), rg.Interval(0, B))
        ref.SetDomain(0, s.Domain(0))
        ref.SetDomain(1, s.Domain(1))
        m = rg.Morphs.SporphSpaceMorph(ref, s)
        m.PreserveStructure = m.QuickPreview = False
        m.Tolerance = doc.ModelAbsoluteTolerance
        for i, (g, a) in enumerate(L):
            if isinstance(g, rg.Mesh):
                g = _affiner_maillage(g, s, min(A, B), max(2.0 * m.Tolerance, min(A, B) / 500.0))    # 2 mm par mètre, dans la feuillure
                L[i] = (g, a)
            if m.Morph(g):
                if isinstance(g, rg.Mesh):
                    g.Normals.ComputeNormals()
            else:
                L[i] = None
    import natif
    natif.chacun(un, lots)
    poses = []
    for role, L, _A, _B, _s, attr in lots:
        L = [q for q in L if q is not None]
        habits = [_habit(doc, attr, a) for _g, a in L]
        finir(doc, [g for g, _a in L], habits)
        poses += [(role, g, None, h) for (g, _a), h in zip(L, habits)]
    return poses


def volume(nappes, tol):
    """Nappes de mur_rideau_surface -> polysurface fermée."""
    faces = [rg.Brep.CreateFromSurface(_surface_de(n)) for n in nappes]
    b = rg.Brep.JoinBreps([f for f in faces if f is not None], tol)
    if not b:
        return None
    b = b[0]
    if b.SolidOrientation == rg.BrepSolidOrientation.Inward:
        b.Flip()
    return b


def _teinte(nom):
    import gdl_scene
    return gdl_scene.material_rgb(0, _nfc(nom))


def _table(opt, role):
    """Matières d'une pièce (gdl_finitions.table) ; vide : elle garde ses teintes. role : « panneau|i|j »."""
    r, i, j = role.split("|")[:3]
    if r == PIECE_POIGNEE:
        return {FI.METAL_GDL: FI._matieres().METAL}
    s = ("", "_b", "_c")[MT.type_de(opt, int(i), int(j))] if r == "panneau" else ""
    return FI.table(opt.get("matiere_cadres"), opt.get("matiere_panneau" + s), opt.get("couleur_cadres"), opt.get("couleur_panneau" + s))


def _spec_habillee(spec, tab, cadre):
    """La fiche du composant avec ses matières ; elles entrent dans le nom du bloc. cadre : le fil suit l'axe z du profil."""
    if not tab:
        return spec
    axe = [rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1)] if cadre else None
    return dict(spec, habiller=FI.habilleur(tab), fil=lambda g, a, k: FI.fil(g, a, k, axe),
                version="%s+m%s" % (spec.get("version", ""), json.dumps(sorted((list(a), list(b)) for a, b in tab.items())) + T.signature(tab.values())))


def _axe_balaye(nappes):
    """Ligne médiane de la plus longue nappe d'une pièce balayée : la direction de son fil."""
    mieux = (0.0, None)
    for _du, _dv, c in nappes:
        for l in (c, list(zip(*c))):
            pts = [rg.Point3d(*[sum(p[q] for p in r) / len(r) for q in range(3)]) for r in l]
            L = sum(a.DistanceTo(b) for a, b in zip(pts, pts[1:]))
            if L > mieux[0]:
                mieux = (L, pts)
    return mieux[1]


def construire(doc, srf, opt, source, mur_id=None, face=None, loi=None):
    """Pose le mur-rideau, ou refait celui de mur_id ; rend (identifiant du mur, nombre de pièces par catégorie, ids).
    Tout est calculé avant de toucher au dessin : un arrêt par Échap ou une erreur laisse l'ancien mur en place."""
    k = core.unit_factor(doc)
    mur_id = mur_id or str(uuid.uuid4())
    plat = opt.get("mode", MODE_FACETTE) == MODE_EPOUSE
    liste, _dims, analyses = pieces(srf, opt, k, face, plat, loi)
    compte, poses = {}, []
    morph = None
    if any(p[5] for p in liste):
        G = grille(srf, opt, k, face)
        Lh, Lv = G["Lh"], G["Lv"]
        ref = rg.PlaneSurface(rg.Plane.WorldXY, rg.Interval(0, Lh), rg.Interval(0, Lv))
        ref.SetDomain(0, srf.Domain(0))
        ref.SetDomain(1, srf.Domain(1))
        morph = rg.Morphs.SporphSpaceMorph(ref, srf)
        morph.PreserveStructure = False
        morph.QuickPreview = False
        morph.Tolerance = doc.ModelAbsoluteTolerance
    import gdl_ajuste_bloc as AB
    import gdl_bloc_source as BS
    blocs = BS.releve_sources(doc, blocs_sources(opt))
    blocs = BS.texte(blocs) if blocs else None
    cache, ouverts, lots = {}, 0, []
    ecrit = json.dumps(opt, sort_keys=True, ensure_ascii=not IRONPYTHON)      # le même texte pour toutes les pièces
    coupes, entiers = {}, 0
    prog = _Progression(len(liste), "Mur-rideau : pose (Échap pour arrêter)")
    interrompu = False
    try:
        for cat, nom, vals, xf, role, plat, extra in liste:
            if prog.avance():
                interrompu = True
                break
            if nom.startswith(VOLUME):
                quoi = nom[len(VOLUME):]
                b = volume(vals, doc.ModelAbsoluteTolerance)
                if b is None or not b.IsSolid:
                    ouverts += 1
                if b is None:
                    continue
                compte[cat] = compte.get(cat, 0) + 1
                attr = rdo.ObjectAttributes()
                attr.LayerIndex = _calque(doc, cat)
                teinte = FI.PLEIN_GDL if quoi == PLEIN else tuple(_teinte(BALAYES[quoi]))
                attr.ObjectColor = Color.FromArgb(*teinte)
                attr.ColorSource = rdo.ObjectColorSource.ColorFromObject
                v = _table(opt, role).get(teinte)
                if v is not None:
                    FI.poser(doc, attr, v)
                attr.WireDensity = -1            # sans quoi Rhino dessine une grille sur les vitrages cintrés
                maillage_leger(doc, attr)
                attr.SetUserString("Curiosity Nom", {"panneau": "Panneau cintré", PLEIN: "Panneau plein cintré"}.get(quoi, "Cadre cintré"))
                _marquer(attr, mur_id, ecrit, source, blocs)
                attr.SetUserString(MR_ROLE, role)
                finir(doc, [b], [attr])
                FI.fil(b, attr, k, _axe_balaye(vals))
                poses.append((role, b, None, attr))
                continue
            if nom.lower().startswith("gdl:"):   # préfixes de rhino/gdl_repartition.py
                nom = nom[4:]
            if nom.lower().startswith("bloc:"):
                nom = BLOC + nom[5:]
            if nom.startswith(BLOC):
                idef = doc.InstanceDefinitions.Find(nom[len(BLOC):])
                xb = _xf_bloc(doc, idef, cat, vals, k, opt.get("ajustement")) if idef is not None else None
                if xb is None:
                    print("Mur-rideau : bloc introuvable ou vide « %s »" % nom[len(BLOC):])
                    continue
                compte[cat] = compte.get(cat, 0) + 1
                attr = rdo.ObjectAttributes()
                attr.LayerIndex = _calque(doc, cat)
                _marquer(attr, mur_id, ecrit, source, blocs)
                attr.SetUserString(MR_ROLE, role)
                for cle_, val_ in extra.items():
                    if cle_ not in (NAPPE, COUPE):
                        attr.SetUserString(cle_, val_)
                if extra.get(COUPE):
                    L = _couper(doc, idef, xb, extra[COUPE], k, coupes)
                    if L is not None:
                        habits = [_habit(doc, attr, a) for _g, a in L]
                        L = [g.Duplicate() for g, _a in L]
                        for g in L:
                            g.Transform(xf)
                        finir(doc, L, habits)
                        poses += [(role, g, None, h) for g, h in zip(L, habits)]
                        compte[cat] -= 0 if L else 1
                        continue
                    entiers += 1                      # pas de coupe propre : étiré dans ce qui reste, comme sans ce réglage
                    for P_ in extra[COUPE]["vus"]:
                        x0, y0 = min(p[0] for p in P_), min(p[1] for p in P_)
                        xb = _xf_bloc(doc, idef, cat, {"A": max(p[0] for p in P_) - x0, "B": max(p[1] for p in P_) - y0}, k, opt.get("ajustement"))
                        poses.append((role, idef.Index, rg.Transform.Multiply(rg.Transform.Multiply(xf, rg.Transform.Translation(x0 * k, y0 * k, 0)), xb), attr.Duplicate()))
                    continue
                if cat in ("Panneaux", "Ouvrants") and not plat and not lois(opt) and opt.get("ajustement") != AB.PROPORTIONS:
                    s_ = _nappe_de_case(vals, xf, k, extra.get(NAPPE), 0.0005 * k)
                    if s_ is not None:
                        lots.append((role, _contenu_bloc(idef, xb), vals["A"] * k, vals["B"] * k, s_, attr))
                        continue
                xg = rg.Transform.Multiply(xf, xb)
                if not plat:
                    poses.append((role, idef.Index, xg, attr))
                    continue
                for o in idef.GetObjects():
                    g = _morphable(o.Geometry)
                    g.Transform(xg)
                    if morph.Morph(g):
                        attr_ = attr.Duplicate()
                        finir(doc, [g], [attr_])
                        poses.append((role, g, None, attr_))
                continue
            spec = _spec(nom)
            if spec is None:
                print("Mur-rideau : composant introuvable « %s »" % nom)
                continue
            values = _valeurs(spec, vals)
            lay = _calque(doc, cat)
            compte[cat] = compte.get(cat, 0) + 1
            tab, est_cadre = _table(opt, role), role.split("|")[0] in ("montant", "traverse", "bord")
            if not plat:
                idx, _n = core.ensure_definition(doc, _spec_habillee(spec, tab, est_cadre), values)
                attr = rdo.ObjectAttributes()
                attr.LayerIndex = lay
                if nom not in DESSINES:      # pas un objet de la bibliothèque : il ne s'ouvre qu'avec son mur
                    core._tag(attr, spec, values)
                _marquer(attr, mur_id, ecrit, source, blocs)
                attr.SetUserString(MR_ROLE, role)
                for cle_, val_ in extra.items():
                    attr.SetUserString(cle_, val_)
                poses.append((role, idx, xf, attr))
                continue
            key = json.dumps([nom, values], sort_keys=True, ensure_ascii=not IRONPYTHON)
            if key not in cache:
                cache[key] = spec["build"](values)
            for geo, rgb, kind in cache[key]:
                if geo is None or kind == "guide":
                    continue
                g = _morphable(geo)
                g.Transform(rg.Transform.Scale(rg.Point3d.Origin, k))
                g.Transform(xf)
                if not morph.Morph(g):
                    m = None
                    if isinstance(g, rg.Brep):
                        ms = rg.Mesh.CreateFromBrep(g, rg.MeshingParameters.Default)
                        if ms:
                            m = rg.Mesh()
                            for x in ms:
                                m.Append(x)
                    if m is None or not morph.Morph(m):
                        continue
                    g = m
                attr = rdo.ObjectAttributes()
                attr.LayerIndex = lay
                attr.ObjectColor = Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))
                attr.ColorSource = rdo.ObjectColorSource.ColorFromObject
                FI.habilleur(tab)(doc, attr, rgb)
                attr.SetUserString("Curiosity Nom", _court(nom))
                _marquer(attr, mur_id, ecrit, source, blocs)
                attr.SetUserString(MR_ROLE, role)
                for cle_, val_ in extra.items():
                    attr.SetUserString(cle_, val_)
                finir(doc, [g], [attr])
                axe = None
                if est_cadre and vals.get("ZZYZX"):
                    axe = [xf * rg.Point3d(0, 0, vals["ZZYZX"] * k * q / 12.0) for q in range(13)]
                    axe = [morph.MorphPoint(q) for q in axe]
                FI.fil(g, attr, k, axe)
                poses.append((role, g, None, attr))
    finally:
        prog.fin()
    if interrompu:
        print("Mur-rideau : pose arrêtée par Échap, rien n'a changé.")
        doc.Views.Redraw()
        return mur_id, {}, []
    poses += _deformer(doc, lots)
    if ouverts:
        print("Mur-rideau : %d pièce(s) cintrée(s) ne sont pas des volumes fermés." % ouverts)
    if entiers:
        print("Mur-rideau : %d bloc(s) au contour n'ont pas pu être coupés proprement ; ils sont étirés dans la partie qui reste. Un bloc fait de volumes "
              "fermés se coupe mieux." % entiers)
    if analyses:
        poses += _analyse(doc, analyses, opt, k, mur_id, source, blocs)
    if len(poses) > ALLEGER:
        cle = hashlib.md5(ecrit.encode("utf-8")).hexdigest()[:16]
        doc.Strings.SetString(MR_ID, cle, ecrit)
        for q, p in enumerate(poses):
            p[3].SetUserString(MR_CLE, cle)
            if q % PORTEUSES:
                p[3].DeleteUserString(MR_PARAMS)
    ids = _deposer(doc, mur_id, poses, _lien(doc, source, face))
    doc.Views.Redraw()
    return mur_id, compte, ids


def _guid_piece(mur_id, role, n):
    """Identifiant de la n-ième pièce de ce rôle : toujours le même, pour qu'un mur refait garde ses pièces et que l'annulation les retrouve."""
    return System_Guid(str(uuid.uuid5(uuid.NAMESPACE_OID, str("%s|%s|%d" % (mur_id, role, n)))))


def _ancre(g, xf):
    """Un point de la pièce qui la suit dans tous ses déplacements."""
    if xf is not None:
        return rg.Point3d(xf.M03, xf.M13, xf.M23)
    if isinstance(g, rg.Brep) and g.Vertices.Count:
        return g.Vertices[0].Location
    if isinstance(g, rg.Mesh) and g.Vertices.Count:
        return rg.Point3d(g.Vertices[0])
    return g.GetBoundingBox(True).Min


def _ancre_de(o):
    return _ancre(None, o.InstanceXform) if isinstance(o, rdo.InstanceObject) else _ancre(o.Geometry, None)


def _texte_piece(oid, p):
    return "%s|%r,%r,%r" % (oid, p.X, p.Y, p.Z)


def _points_face(face):
    du, dv = face.Domain(0), face.Domain(1)
    return [face.PointAt(du.ParameterAt(i / 2.0), dv.ParameterAt(j / 2.0)) for i in range(3) for j in range(3)]


def _lien(doc, source, face):
    """Textes communs à toutes les pièces : lien vers la surface (gdl_lien) et repère de la face. Vide sans surface."""
    import gdl_lien
    oid, _s, fi = (source or "").partition("|")
    g = gdl_lien._guid(oid)
    if face is None or g is None or doc.Objects.FindId(g) is None:
        return {}
    a = rdo.ObjectAttributes()
    if not gdl_lien.lier(doc, a, g, face=int(fi or 0)):
        return {}
    d = dict((c, a.GetUserString(c)) for c in (gdl_lien.CLE_COURBE, gdl_lien.CLE_EMPREINTE))
    d[MR_REPERE] = json.dumps({"faces": face.Brep.Faces.Count, "points": [[p.X, p.Y, p.Z] for p in _points_face(face)]}, sort_keys=True)
    return d


def _calque_du_mur(doc, i):
    """Calque choisi par l'outil, et non par l'utilisateur : la pièce refaite prend celui d'une pose neuve (un vitrage cintré n'est pas sur
    celui d'un vitrage plan)."""
    c = doc.Layers[i].FullPath
    return c == FI.CALQUE_VITRAGE or c.startswith(CALQUE + "::")


def _deposer(doc, mur_id, poses, textes):
    """Met les pièces calculées dans le dessin. Une pièce qui existait garde son identifiant, le calque où on l'a rangée, ses groupes, et reste
    masquée ou verrouillée si elle l'était ; celles qui n'ont plus lieu d'être sont retirées. poses : (rôle, définition ou géométrie, transformation, attributs)."""
    anciennes = dict((str(o.Id), o) for o in pieces_du_mur(doc, mur_id)) if poses else {}
    listes = [set(o.Attributes.GetGroupList() or []) for o in anciennes.values()]
    if listes:                               # le mur a pu être dégroupé, ou rangé dans un autre groupe
        communs = set.intersection(*listes)
    else:
        communs = set([doc.Groups.Add("Mur-rideau " + mur_id[:8])]) if poses else set()
    rangs, neuves = {}, []
    for role, g, xf, attr in poses:
        rangs[role] = n = rangs.get(role, -1) + 1
        pid = _guid_piece(mur_id, role, n)
        o = anciennes.get(str(pid))
        if o is not None:
            attr.Mode = o.Attributes.Mode
            if not _calque_du_mur(doc, o.Attributes.LayerIndex):
                attr.LayerIndex = o.Attributes.LayerIndex
        for q in communs if o is None else o.Attributes.GetGroupList() or []:
            attr.AddToGroup(q)
        attr.ObjectId = pid
        attr.SetUserString(MR_PIECE, _texte_piece(pid, _ancre(g, xf)))
        for c, t in textes.items():
            attr.SetUserString(c, t)
        neuves.append((g, xf, attr))
    defs = _definitions(anciennes.values())
    for o in anciennes.values():
        doc.Objects.Delete(o, True, True)
    ids = [doc.Objects.Add(g, a) if xf is None else doc.Objects.AddInstanceObject(g, xf, a) for g, xf, a in neuves]
    for i, ident in defs:
        core.effacer_bloc(doc, doc.InstanceDefinitions[i], ident)
    return [i for i in ids if i is not None and str(i) != "00000000-0000-0000-0000-000000000000"]


def _phrase_ecart(devs, admis, k, forme, sortie=0.0):
    """Planéité des facettes, et quoi faire quand elles sont gauches. sortie : plus grande distance entre un panneau et la
    surface, courbure comprise."""
    hors = sum(1 for d in devs if d > admis)
    t = "écart de planéité des panneaux : %.1f mm au plus, %d sur %d au-delà de %.1f mm" % (
        max(devs) / k * 1000.0, hors, len(devs), admis / k * 1000.0)
    if sortie > max(admis, 1.02 * max(devs)):
        t += " ; entre un panneau et la surface courbe, jusqu'à %.0f mm" % (sortie / k * 1000.0)
    if not hors:
        return t + "."
    if forme == FORME_PLANS:
        return t + ". Un vitrage plan ne passe pas par ses quatre coins : choisir « Facettes planes, triangulées si besoin »."
    return t + (" : coupés en triangles." if forme == FORME_TRIANGLES else ".")


def _analyse(doc, analyses, opt, k, mur_id, source, blocs=None):
    """Écart de planéité : un maillage coloré par panneau (calque « Écart de planéité », à masquer
    à volonté), posé juste devant le vitrage, avec l'écart en attribut. Rend les pièces à déposer."""
    admis = max((opt.get("ecart") or 0.0) * k, doc.ModelAbsoluteTolerance)
    devs = [d for _q, d, _r, _s in analyses]
    hors = sum(1 for d in devs if d > admis)
    print("Mur-rideau : " + _phrase_ecart(devs, admis, k, opt.get("forme"), max(s for _q, _d, _r, s in analyses)))
    if not opt.get("analyse", 1) or not hors:
        return []     # tous les panneaux sont plans (à l'écart admis près) : rien à colorer
    lay = _calque(doc, "Écart de planéité")
    decal = (opt["epaisseur"] / 2.0 + 0.003) * k
    poses = []
    for Q, dev, role, _s in analyses:
        if len(Q) < 3:
            continue
        c = rg.Point3d(sum(q.X for q in Q) / len(Q), sum(q.Y for q in Q) / len(Q), sum(q.Z for q in Q) / len(Q))
        n = rg.Vector3d(0, 0, 0)
        for a in range(len(Q)):
            n += rg.Vector3d.CrossProduct(Q[a] - c, Q[(a + 1) % len(Q)] - c)
        if n.Length < 1e-12:
            continue
        n.Unitize()
        m = rg.Mesh()
        for q in Q:
            m.Vertices.Add(q + n * decal)
        for a in range(1, len(Q) - 1):
            m.Faces.AddFace(0, a, a + 1)
        m.Normals.ComputeNormals()
        attr = rdo.ObjectAttributes()
        attr.LayerIndex = lay
        attr.ObjectColor = couleur_ecart(dev / admis)
        attr.ColorSource = rdo.ObjectColorSource.ColorFromObject
        _marquer(attr, mur_id, opt, source, blocs)
        r = "analyse|" + role.split("|", 1)[1]
        attr.SetUserString(MR_ROLE, r)
        attr.SetUserString(MR_ECART, "%.1f" % (dev / k * 1000.0))
        poses.append((r, m, None, attr))
    return poses


def pieces_du_mur(doc, mur_id):
    """Pièces du mur, y compris masquées ou verrouillées (le calque « Écart de planéité » est fait pour être masqué)."""
    return [o for o in _pieces(doc, mur_id) if not _est_copie(o)]


def _pieces(doc, mur_id):
    """Pièces qui portent cet identifiant de mur, copies faites dans Rhino comprises."""
    es = rdo.ObjectEnumeratorSettings()
    es.HiddenObjects = es.LockedObjects = True
    return [o for o in doc.Objects.GetObjectList(es) if o.Attributes.GetUserString(MR_ID) == mur_id]


def _est_copie(o):
    t = o.Attributes.GetUserString(MR_PIECE)
    return bool(t) and t.partition("|")[0].lower() != str(o.Id).lower()


def _paquets(copies):
    """Les copies d'un mur, une liste par copie : chacune a ses groupes ; à défaut (mur dégroupé), le même décalage."""
    out = {}
    for o in copies:
        out.setdefault(tuple(sorted(o.Attributes.GetGroupList() or [])), []).append(o)
    listes = []
    for L in out.values():
        noms = [o.Attributes.GetUserString(MR_PIECE).partition("|")[0] for o in L]
        if len(set(noms)) == len(noms):
            listes.append(L)
            continue
        par = {}
        for o in L:
            d = _ancre_de(o) - _ancre_rangee(o)
            par.setdefault(tuple(int(round(c * 1e3)) for c in (d.X, d.Y, d.Z)), []).append(o)
        listes += par.values()
    return listes


def _ancre_rangee(o):
    return rg.Point3d(*[float(c) for c in o.Attributes.GetUserString(MR_PIECE).partition("|")[2].split(",")])


def _surface_notee(o):
    """{"faces", "points"} de la surface suivie, ou None (mur posé avant la 0.5.4)."""
    t = o.Attributes.GetUserString(MR_REPERE)
    if not t:
        return None
    d = json.loads(t)
    return {"faces": d["faces"], "points": [rg.Point3d(*p) for p in d["points"]]}


def _jumelle(doc, L):
    """(objet, face) de la surface qui est à cette copie du mur ce que la surface d'origine était au mur : copiée avec lui, tournée
    comprise. Les distances entre pièces et surface le disent, sans connaître le déplacement."""
    rep = _surface_notee(L[0])
    if rep is None:
        return None, None
    fi = int((L[0].Attributes.GetUserString(MR_SOURCE) or "|0").partition("|")[2] or 0)
    temoins = [L[0], L[len(L) // 3], L[2 * len(L) // 3], L[-1]]
    ici, avant = [_ancre_de(o) for o in temoins], [_ancre_rangee(o) for o in temoins]
    eps = max(10 * doc.ModelAbsoluteTolerance, 1e-6 * rep["points"][0].DistanceTo(rep["points"][-1]))
    es = rdo.ObjectEnumeratorSettings()
    es.HiddenObjects = es.LockedObjects = True
    es.ObjectTypeFilter = rdo.ObjectType.Surface | rdo.ObjectType.Brep | rdo.ObjectType.Extrusion
    for o in doc.Objects.GetObjectList(es):
        if o.Attributes.GetUserString(MR_ID):
            continue
        b = _brep_of(o.Geometry)
        if b is None or b.Faces.Count != rep["faces"] or fi >= b.Faces.Count:
            continue
        P = _points_face(b.Faces[fi])
        if all(abs(a.DistanceTo(p) - c.DistanceTo(q)) < eps for a, c in zip(ici, avant) for p, q in zip(P, rep["points"])):
            return o, b.Faces[fi]
    return None, None


def separer(doc, mur_id):
    """Un mur copié dans Rhino a les mêmes textes que l'original : refaire l'un effacerait l'autre. Chaque copie devient un mur à part :
    liée à la copie de sa surface si elle a été faite avec, sinon sans surface. Rend le nombre de copies séparées."""
    import gdl_lien
    P = _pieces(doc, mur_id)
    copies = [o for o in P if _est_copie(o)]
    if not copies:
        return 0
    paquets, n = _paquets(copies), 0
    seul = len(paquets) == 1 and len(copies) == len(P)        # couper-coller : plus d'original, le mur collé en prend la suite
    for L in paquets:
        o, face = _jumelle(doc, L)
        source = "" if o is None else "%s|%d" % (o.Id, face.FaceIndex)
        textes = {} if o is None else _lien(doc, source, face)
        en_place = all(_ancre_de(x).DistanceTo(_ancre_rangee(x)) < 10 * doc.ModelAbsoluteTolerance for x in L)
        if seul and (o is None or en_place) and face_source(doc, L[0].Attributes.GetUserString(MR_SOURCE) or "")[1] is not None:
            source, textes = None, {}                          # il suit toujours sa surface, même changée entre-temps
        neuf = mur_id if seul else str(uuid.uuid4())
        for x in L:
            a = x.Attributes.Duplicate()
            a.SetUserString(MR_ID, neuf)
            a.SetUserString(MR_PIECE, _texte_piece(x.Id, _ancre_de(x)))
            if source is not None:
                a.SetUserString(MR_SOURCE, source)
                for c in (gdl_lien.CLE_COURBE, gdl_lien.CLE_EMPREINTE, MR_REPERE):
                    a.SetUserString(c, textes.get(c))
            doc.Objects.ModifyAttributes(x.Id, a, True)
        n += 1
    return n


NOM_OBJET, MASCULIN = u"Mur-rideau", True       # phrases de gdl_bloc_source
LIBELLES_ROLES = {"panneau": u"panneaux", "panneau_b": u"panneaux B", "panneau_c": u"panneaux C", "montant": u"montants", "traverse": u"traverses", "bord": u"cadres de bord",
                  "porte": u"portes", "fenetre": u"fenêtres", "chassis": u"châssis", "poignee": u"poignées"}


def reglages_blocs(obj):
    return json.loads(texte_reglages(obj) or "{}")


def texte_reglages(obj):
    """Le texte des réglages du mur de cette pièce. Dans un grand mur, une pièce sur PORTEUSES le porte, pour une copie dans un autre fichier ;
    les autres n'en ont que la clé, et le texte est dans le document. La clé dépend du texte : après une annulation, elle mène encore aux bons
    réglages. None s'il n'est nulle part (quelques pièces copiées seules dans un autre fichier)."""
    a = obj.Attributes
    t = a.GetUserString(MR_PARAMS)
    if t:
        return t
    doc, cle, mid = obj.Document or sc.doc, a.GetUserString(MR_CLE), a.GetUserString(MR_ID)
    if cle:
        t = doc.Strings.GetValue(MR_ID, cle)
    if not t and mid:
        t = next((v for v in (o.Attributes.GetUserString(MR_PARAMS) for o in _pieces(doc, mid) if o.Attributes.GetUserString(MR_CLE) == cle) if v), None)
    return t or None


def blocs_sources(opt):
    """{rôle: "bloc:Nom"} des blocs du dessin du mur, pièces remplacées une à une comprises (gdl_bloc_source)."""
    opt = sources(dict(opt))
    out = dict((r, opt.get(r)) for r in ROLES + TYPES_PANNEAU[1:] if R.nature(opt.get(r))[0] == "bloc")
    seuls = sorted(set(s for s in (opt.get("surcharges") or {}).values() if R.nature(s)[0] == "bloc"))
    for i, s in enumerate(seuls):
        out[u"pièces remplacées" + (u" %d" % (i + 1) if i else u"")] = s
    return out


def _face_suivie(doc, o):
    """(objet, face) de la surface du mur. Un volume retouché peut avoir ses faces dans un autre ordre : si leur nombre a changé, la face
    la plus proche de celle qui portait le mur ; aucune si rien n'y ressemble."""
    source = o.Attributes.GetUserString(MR_SOURCE) or ""
    obj, face = face_source(doc, source)
    rep = _surface_notee(o)
    if rep is None or (face is not None and face.Brep.Faces.Count == rep["faces"]):
        return obj, face
    import gdl_lien
    g = gdl_lien._guid(source.partition("|")[0])
    obj = doc.Objects.FindId(g) if g is not None else None
    b = _brep_of(obj.Geometry) if obj is not None else None
    if b is None:
        return None, None
    P = rep["points"]
    d, i = min((sum(min(p.DistanceTo(q) for q in _points_face(f)) for p in P) / len(P), i) for i, f in enumerate(b.Faces))
    return (obj, b.Faces[i]) if d < 0.15 * P[0].DistanceTo(P[-1]) else (None, None)


def _refaire(doc, obj):
    """Mur refait sur l'état actuel de sa surface, réglages gardés. Rend (identifiant d'une pièce, "") ou (None, raison), rien n'est alors changé."""
    mur_id = obj.Attributes.GetUserString(MR_ID)
    o, face = _face_suivie(doc, obj)
    if face is None:
        return None, u"sa surface d'origine n'est plus dans le dessin" if o is None else u"sa face n'est plus dans le volume"
    source = obj.Attributes.GetUserString(MR_SOURCE) if o is None else "%s|%d" % (o.Id, face.FaceIndex)
    comp = composants()
    if not comp["Cadre"] or not comp["Panneau"]:
        return None, u"composants de mur-rideau introuvables"
    lu = reglages_blocs(obj)
    if not lu:
        return None, u"ses réglages sont restés dans le fichier d'origine"
    sp = options_spec(comp, None, doc, lu.get("preset"))
    opt = core.defaults_of(sp["tabs"], sp["general"])
    opt.update(lu)
    _migrer(opt, lu)
    sources(opt)
    for c in AFFICHAGE:
        opt.pop(c, None)
    srf = orienter(face, opt.get("inverser"), opt.get("permuter"))
    rs.EnableRedraw(False)
    try:
        _m, _compte, ids = construire(doc, srf, opt, source, mur_id, face, R.loi(lois(opt)))
    finally:
        rs.EnableRedraw(True)
    return (ids[0], "") if ids else (None, u"rien n'a été posé")


def refaire_blocs(doc, obj):
    """Mur refait depuis ses blocs actuels, réglages gardés (gdl_bloc_source). Rend (identifiant d'une pièce, "") ou (None, raison)."""
    if separer(doc, obj.Attributes.GetUserString(MR_ID)):
        obj = doc.Objects.FindId(obj.Id)
    return _refaire(doc, obj)


def prendre_lien(doc, curve_ids=None):
    """La surface a changé (gdl_lien) : chaque mur qui la suit est refait en entier, une fois. Refusé, il reste tel quel et on dit pourquoi ;
    il sera refait dès que la surface redeviendra bonne."""
    import gdl_lien
    res = {"ok": 0, "regeneres": 0, "refus": [], "orphelins": 0, "inconnus": 0}
    lus = lambda ids: set(o.Attributes.GetUserString(MR_ID) for o, _l in gdl_lien.objets_lies(doc, ids)) - set([None, ""])
    for m in lus(curve_ids):
        separer(doc, m)
    for m in sorted(lus(curve_ids)):
        o = pieces_du_mur(doc, m)[0]
        etat = gdl_lien.etat(doc, o, o.Attributes.GetUserString(gdl_lien.CLE_COURBE))[0]
        if etat != u"modifiée":
            res["ok" if etat == "ok" else "orphelins"] += 1
            continue
        try:
            oid, raison = _trop(doc, o)
            if not raison:
                oid, raison = _refaire(doc, o)
        except Exception as ex:
            oid, raison = None, u"la trame ne se construit pas sur cette forme (%s)" % ex
        if oid is None:
            res["refus"].append(raison)
            print(u"Curiosity : mur-rideau laissé tel quel, %s. Annulez (Ctrl+Z) ou corrigez la surface." % raison)
        else:
            res["regeneres"] += 1
    return res


def _trop(doc, o):
    """(None, raison) si la surface, étirée, demande plus de panneaux qu'on n'en pose sans demander."""
    _o, face = _face_suivie(doc, o)
    if face is None:
        return None, ""
    opt, k = reglages_blocs(o), core.unit_factor(doc)
    srf = orienter(face, opt.get("inverser"), opt.get("permuter"))
    if min(_long(srf, 0, _mid(srf)[1]), _long(srf, 1, _mid(srf)[0])) < 2 * opt.get("largeur", 0.06) * k:
        return None, u"la surface est plus étroite que ses cadres"
    n, opt = len(grille(srf, opt, k, face)["cellules"]), sources(dict(opt))
    return None, u"il lui faudrait %d panneaux" % n if n > plafond(srf, opt, k) else ""


def _definitions(objets):
    """{(définition, GDL_ID)} des pièces posées en blocs."""
    return set((o.InstanceDefinition.Index, o.Attributes.GetUserString(core.USER_ID)) for o in objets if isinstance(o, rdo.InstanceObject))


def supprimer(doc, mur_id):
    """Retire les pièces du mur et les blocs de composants devenus inutiles. Un bloc du dessin employé comme panneau, montant
    ou traverse reste dans le fichier, même si plus rien ne s'en sert (core.effacer_bloc)."""
    objets = pieces_du_mur(doc, mur_id)
    defs = _definitions(objets)
    for o in objets:
        doc.Objects.Delete(o, True, True)      # masquées et verrouillées comprises
    for i, ident in defs:
        core.effacer_bloc(doc, doc.InstanceDefinitions[i], ident)


def face_source(doc, source):
    """(objet, face) depuis "<id>|<indice>", ou (None, None)."""
    try:
        oid, fi = source.split("|")
        obj = doc.Objects.FindId(System_Guid(oid))
    except Exception:
        return None, None
    if obj is None or obj.IsDeleted:
        return None, None
    brep = _brep_of(obj.Geometry)
    if brep is None or int(fi) >= brep.Faces.Count:
        return None, None
    return obj, brep.Faces[int(fi)]


def System_Guid(s):
    import System
    return System.Guid(s)


def _brep_of(geo):
    if isinstance(geo, rg.Brep):
        return geo
    if isinstance(geo, rg.Extrusion):
        return geo.ToBrep()
    if isinstance(geo, rg.Surface):
        return geo.ToBrep()
    return None


# ----------------------------------------------------------------------------
# Commande
# ----------------------------------------------------------------------------
def choisir_face(doc):
    """(objet, face) : une surface, ou une face d'un volume (cliquée, ou prise avant par Ctrl+Maj+clic)."""
    import gdl_disposer
    r = gdl_disposer.designer(doc, "Surface du mur-rideau : surface, même ondulée, ou face d'un volume",
                              "Cet objet a plusieurs faces : cliquez celle du mur-rideau", False)
    if r is None:
        return None, None
    oid, i = r
    obj = doc.Objects.FindId(oid)
    brep = _brep_of(obj.Geometry) if obj is not None else None
    if brep is None or (i or 0) >= brep.Faces.Count:
        return None, None
    return obj, brep.Faces[i or 0]


def _apercu(srf, k, face=None):
    """Aperçu de la trame. build.constat(réglages) : la planéité des panneaux, en une phrase. face : la surface est réorientée selon « Pose
    de la trame » et « Inverser » ; sans elle (essais), srf sert telle quelle. Avant la 0.5.3 elle ne l'était pas : le réglage
    ne changeait rien dans la fenêtre, seulement à la pose."""
    plane = srf.IsPlanar(1e-4 * k)
    cache, sens = {}, {}

    def surface(opt):
        if face is None:
            return srf
        cle = (bool(opt.get("inverser")), bool(opt.get("permuter")))
        if cle not in sens:
            sens[cle] = orienter(face, *cle)
        return sens[cle]
    CLES = ["recouvrement", "calage", "calage_max", "preset", "montant_src", "traverse_src", "montant_gdl", "traverse_gdl", "montant", "traverse", "largeurs", "hauteurs", "trameH", "trameV", "marge", "decalage", "decalageSens", "largeur", "trame", "permuter", "inverser"] + [
        "decalage_" + n for n in ("u", "v", "u_libre", "v_libre")] + [n + s for n in ("rythme_", "proportions_", "mini_", "maxi_", "plancher_", "tirage_") for s in "uv"]

    def trame(opt):
        cle = json.dumps(dict((n, opt.get(n)) for n in CLES), sort_keys=True)
        if cle not in cache:
            cache.clear()
            s = surface(opt)
            cache[cle] = dict(grille(s, opt, k, face), srf=s, vue=vue(s, opt))
        return cache[cle]

    def vue(s, opt):
        """Point du plan déroulé -> point du schéma, vu de dehors : une trame couchée a ses travées dans la hauteur."""
        if not opt.get("permuter"):
            return lambda G, p: (p[0], p[1])
        um, vm = _mid(s)
        monte = _derivees(s, um, vm)[0].Z >= 0
        return lambda G, p: (G["Lv"] - p[1], p[0]) if monte else (p[1], G["Lh"] - p[0])

    def p3(G, q):
        s = G["srf"]
        return s.PointAt(s.Domain(0).ParameterAt(q[0] / G["Lh"]), s.Domain(1).ParameterAt(q[1] / G["Lv"]))

    CLES_O = CLES + ["profondeur", "epaisseur", "epaisseur_plein", "retrait_plein", "joint", "mode", "forme", "ecart", "ajustement", "porte", "porteTravee", "fenetre",
                     "fenetreRang", "alternance", "alternance_suite", "surcharges"] + [n + "_src" for n in SOURCES + TYPES_PANNEAU[1:]] + [
        n + "_gdl" for n in SOURCES] + list(SOURCES) + ["ouvrant_" + n for n in ("type", "angle", "forme", "profil", "jeu")]
    vus = {}

    def les_ouvrants(opt):
        """Les ouvrants de la trame, ceux mêmes que la pose dessinera."""
        G = trame(opt)
        if not G["etoilees"]:
            return {}
        cle = json.dumps(dict((n, opt.get(n)) for n in CLES_O), sort_keys=True)
        if cle not in vus:
            vus.clear()
            vus[cle] = ouvrants(G["srf"], G, sources(dict(opt)), k, _region(face, G["srf"], G, G["pas"]))
        return vus[cle]

    def texte_ouvrants(opt):
        return _phrase_ouvrants(opt, trame(opt), les_ouvrants(opt)) or "Aucune taille n'a d'étoile."

    def calepin(opt):
        """Calage et recouvrement : ce qu'ils font, ou pourquoi ils ne font rien."""
        G, s_ = trame(opt), sources(dict(opt))
        t = []
        for c, quoi in (("v", "rangs"), ("u", "travées")):
            if (G["calage"] or {}).get(c):
                C = G["calage"][c]
                t.append(MC.phrase(C, C["tailles"], k / 100.0, quoi, float(opt.get("calage_max") or DEFORMATION) / 100.0))
            elif G["calage"]:
                t.append("%s : un rythme est choisi, pas de calage" % quoi)
        q = recouvrement(G["srf"], G, s_, k, les_ouvrants(opt))["texte"]
        t = [x[0].upper() + x[1:] + ("" if x.endswith(".") else ".") for x in t + ([q] if q else [])]
        return " ".join(t) or "Trame répartie d'un bord à l'autre, sans tenir compte des baies."

    def build(opt):
        try:
            G = trame(opt)
        except Exception:
            return []
        c = G["cadre"]
        lignes = [(e[0], e[1], q) for q in ("montant", "traverse") for e in G[q + "s"]]
        bords = [(c[q], c[(q + 1) % 4], "bord") for q in range(4)]
        trous = []
        if face is not None and _fin(opt):      # petits éléments : la baie se voit, la trame s'y arrête
            if "trous" not in G:
                G["trous"] = _region(face, G["srf"], G, G["pas"]).loops[1:]
            trous = G["trous"]
            if trous:
                lignes = [(x, y, q) for a_, b_, q in lignes for x, y in MC.hors(a_, b_, trous)]
        droit = plane or opt.get("mode") == MODE_FACETTE
        n = 1 if droit else 12 if len(lignes) < 300 else 4      # une grande trame a des mailles courtes : moins de points
        out = []
        for (a, b, quoi), m in [(x, 1 if plane else 48) for x in bords] + [(x, n) for x in lignes]:
            pts = [p3(G, (a[0] + (b[0] - a[0]) * q / m, a[1] + (b[1] - a[1]) * q / m)) / k for q in range(m + 1)]
            crv = rg.Line(pts[0], pts[1]).ToNurbsCurve() if m == 1 else rg.PolylineCurve(pts)
            out.append((crv, (60, 60, 60), quoi))
        out += [(rg.PolylineCurve([p3(G, q) / k for q in P + P[:1]]), (60, 60, 60), "bord") for P in trous]
        for o in les_ouvrants(opt).values():
            for pts in o["traits"] if isinstance(o, dict) else ():
                out.append((rg.PolylineCurve([p / k for p in pts]), (60, 60, 60), "ouvrant"))
        return out

    def constat(opt):
        if not sources(dict(opt)).get("panneau"):
            return "Aucun panneau."
        if plane:
            return "Surface plane : tous les panneaux sont plans."
        if opt.get("forme") == FORME_CINTRES:
            return "Panneaux cintrés sur la surface : en verre, chacun se fabrique sur mesure."
        G = trame(opt)
        admis = max((opt.get("ecart") or 0.0) * k, 1e-6)
        devs = [_ecart([p3(G, q) for q in cell]) for _i, _j, cell in G["cellules"]]
        blocs = R.nature(sources(dict(opt)).get("panneau"))[0] == "bloc"      # un bloc n'est jamais coupé en triangles
        n = 8 if len(devs) < 300 else 2
        sortie = max([_sortie(lambda q: p3(G, q), c, opt.get("forme") == FORME_TRIANGLES and d > admis and not blocs, n)
                      for d, (_i, _j, c) in zip(devs, G["cellules"])] or [0.0])
        t = _phrase_ecart(devs or [0.0], admis, k, opt.get("forme"), sortie)
        return t[0].upper() + t[1:]

    def allege(opt):
        """Hauteur des fenêtres au-dessus du bas du mur, et ce que la norme demande."""
        if not opt.get("fenetre"):
            if not sources(dict(opt)).get("panneau"):
                return "Aucun panneau : devant un vide, un garde-corps est à prévoir."
            return "Aucune fenêtre. Un vitrage fixe devant un vide sert de garde-corps : sa résistance est à justifier."
        G, rang = trame(opt), (opt.get("fenetreRang") or 1) - 1
        z = [min(p3(G, q).Z for q in cell) for _i, j, cell in G["cellules"] if j == rang]
        if not z:
            return "Fenêtres : ce rang n'existe pas dans la trame."
        s = G["srf"]
        bas = min(s.PointAt(u, v).Z for u in (s.Domain(0).Min, s.Domain(0).Max) for v in (s.Domain(1).Min, s.Domain(1).Max))     # marge comprise
        return GN.allege((min(z) - bas) / k)
    build.constat, build.allege, build.trame, build.plane = constat, allege, trame, plane
    build.ouvrants, build.texte_ouvrants, build.calepin = les_ouvrants, texte_ouvrants, calepin
    return build


def choisir_source(doc, comp, roles):
    """Nouvelle source pour des pièces : composant GDL, bloc Rhino existant, ou géométrie
    sélectionnée transformée en bloc. Rend la chaîne de source, ou None."""
    panneau = any(r.split("|")[0] in ("panneau", "porte", "fenetre", PIECE_CHASSIS, PIECE_POIGNEE) for r in roles)
    gdl = comp["Panneau"] + comp["Porte"] + comp["Fenêtre"] if panneau else comp["Cadre"]
    blocs = sorted(d.Name for d in doc.InstanceDefinitions
                   if d is not None and not d.IsDeleted and ":" not in d.Name)
    items = ["Géométrie à sélectionner → nouveau bloc"] + ["Bloc : " + b for b in blocs] + [_court(n) for n in gdl]
    choix = rs.ListBox(items, "Remplacer %d pièce(s) par :" % len(roles), "Mur-rideau")
    if not choix:
        return None
    if choix == items[0]:
        ids = rs.GetObjects("Géométrie du nouveau bloc (elle sera mise à l'échelle de chaque pièce)")
        if not ids:
            return None
        nom = rs.StringBox("Nom du bloc", "Mur-rideau élément", "Mur-rideau")
        if not nom:
            return None
        bb = rs.BoundingBox(ids)
        base = bb[0] if bb else [0, 0, 0]
        nom = rs.AddBlock(ids, base, nom, False)
        return BLOC + nom if nom else None
    if choix.startswith("Bloc : "):
        return BLOC + choix[len("Bloc : "):]
    for n in gdl:
        if _court(n) == choix:
            return n
    return None


ID_SELECTEUR = "MUR-RIDEAU"
PREFIX = ID_SELECTEUR + ":"
CATEGORIE = "Murs-rideaux et boiseries"


def familles():
    """Entrées du sélecteur de Curiosity : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {"Murs-rideaux": [(nom, PREFIX + nom, gdl_lib.dossier_piece(vignette), "Essentiel", "Curiosity")
                                         for nom, vignette in (("Mur-rideau", "Panneau MR 27"), ("Boiseries", "Panneau Boîte MR 27"), (FACADE, "Panneau MR 27"))]}}


def spec_selecteur(nom):
    """Spec rendu au sélecteur : l'objet se pose sur une surface (« creer »), pas en un point."""
    preset = nom if nom in PRESETS else None
    return {"id": ID_SELECTEUR, "name": nom,
            "creer": lambda sp, objets=None: commande(preset=preset, objets=objets)}


def _face_preselection(doc, objets):
    """Surface ou polysurface à une seule face sélectionnée avant la commande : (objet, face)."""
    for oid in objets or []:
        o = doc.Objects.FindId(System_Guid(str(oid)))
        if o is None:
            continue
        b = _brep_of(o.Geometry)
        if b is not None and b.Faces.Count == 1:
            return o, b.Faces[0]
    return None, None


def commande(loi=None, preset=None, objets=None, choisir_type=None):
    doc = sc.doc
    comp = composants()
    if not comp["Cadre"] or not comp["Panneau"]:
        rs.MessageBox("Composants de mur-rideau introuvables dans la bibliothèque.")
        return
    k = core.unit_factor(doc)
    mur_id, opt, obj, face, roles, piece = None, None, None, None, [], None
    choisis = list(rs.SelectedObjects() or [])
    for mid in set(rs.GetUserText(oid, MR_ID) for oid in choisis):
        if mid:
            separer(doc, mid)      # une copie faite dans Rhino s'ouvre et se refait seule
    for oid in choisis:
        mid = rs.GetUserText(oid, MR_ID)
        if not mid or (mur_id and mid != mur_id):
            continue
        if mur_id is None:
            mur_id, piece = mid, oid
            opt = reglages_blocs(doc.Objects.FindId(oid))
            obj, face = _face_suivie(doc, doc.Objects.FindId(oid))
        r = rs.GetUserText(oid, MR_ROLE)
        if r:
            roles.append(r)
    if mur_id or objets:     # sinon, une face prise avant la commande reste sélectionnée pour choisir_face
        rs.UnselectAllObjects()
    remplacer = False
    if mur_id and roles:
        rep = rs.ListBox(["Modifier le mur-rideau (trame, composants)",
                          "Remplacer les %d pièce(s) sélectionnée(s)" % len(roles)],
                         "Mur-rideau sélectionné", "Mur-rideau")
        if not rep:
            return
        remplacer = rep.startswith("Remplacer")
    if face is None and not mur_id and objets:
        obj, face = _face_preselection(doc, objets)
    if face is None:
        if mur_id:
            print("Mur-rideau : surface d'origine introuvable, choisir une nouvelle surface.")
        obj, face = choisir_face(doc)
        if face is None:
            return
    preset = preset or (opt or {}).get("preset")
    sp0 = options_spec(comp, None, doc, preset)
    base = core.defaults_of(sp0["tabs"], sp0["general"])
    base.update(opt or {})
    _migrer(base, opt or {})
    if preset:
        base["preset"] = preset
    if remplacer:
        src = choisir_source(doc, comp, roles)
        if not src:
            return
        vals = dict(base)
        surch = dict(vals.get("surcharges") or {})
        for r in roles:
            surch[r] = src
        vals["surcharges"] = surch
        srf = orienter(face, vals.get("inverser"), vals.get("permuter"))
    else:
        if sans_variation(base):
            print("Mur-rideau : l'onglet Variation n'existe plus ; ce mur revient à ses composants d'origine si vous validez.")
        srf0 = orienter(face, base.get("inverser"), base.get("permuter"))
        spec = options_spec(comp, _apercu(srf0, k, face), doc, preset)
        import gdl_blocs_fenetre
        blocs = gdl_blocs_fenetre.pour(doc, piece)
        while True:
            vals = core.ask_options(spec, base, doc, preset or "Mur-rideau" if choisir_type and mur_id else None, blocs)
            if blocs is not None and blocs.refait and choisir_type:
                choisir_type.suivre(blocs.oid)      # la pièce sélectionnée a été remplacée ; le mur garde son identifiant
            if vals == core.SWAP:
                r = choisir_type(spec, base)
                if r and "fait" in r:
                    return [r["fait"]]
                if r:   # mur-rideau <-> boiseries : défauts du nouveau type, mêmes réglages changés
                    preset = r["valeurs"]["preset"]
                    nouveau = options_spec(comp, _apercu(srf0, k, face), doc, preset)
                    base = dict(gdl_type.reprendre(sp0, base, nouveau, True), preset=preset)
                    sp0 = spec = nouveau
                    blocs = None      # autre type : plus les blocs du mur posé
                continue
            if vals is None:
                return
            for c in AFFICHAGE:
                vals.pop(c, None)      # affichage, pas des réglages
            sources(vals)
            if not any(vals.get(r) for r in ROLES + TYPES_PANNEAU[1:]):
                rs.MessageBox(TOUT_RETIRE, 0, "Curiosity")
                base = vals
                continue
            for role in SOURCES + TYPES_PANNEAU[1:]:
                if (vals.get(role) or "").startswith(R.SELECTION) and (vals.get(role + "_src") or "").startswith(R.SELECTION):
                    src = _designer_bloc(doc, role)
                    if src is None:
                        return
                    vals[role] = vals[role + "_src"] = src
            if R.resoudre_selections(doc, vals, ROLES) is None:
                return
            srf = orienter(face, vals.get("inverser"), vals.get("permuter"))
            G = grille(srf, vals, k, face)
            n = len(G["cellules"])
            if n <= plafond(srf, vals, k) or rs.MessageBox("La trame donne %d panneaux : continuer ?" % n, 4 | 32) == 6:
                break
            base = vals
        vals.setdefault("surcharges", base.get("surcharges") or {})
    source = "%s|%d" % (obj.Id, face.FaceIndex)
    rs.EnableRedraw(False)
    try:               # l'ancien mur n'est retiré qu'une fois le nouveau calculé
        mur_id, compte, ids = construire(doc, srf, vals, source, mur_id, face, loi or R.loi(lois(vals)))
    finally:
        rs.EnableRedraw(True)
    print("Mur-rideau : " + ", ".join("%d %s" % (v, c.lower()) for c, v in sorted(compte.items())))
    return ids
