# -*- coding: utf-8 -*-
"""Dispositions de mobilier : tables et chaises, rangs de sièges, salon, chambre, bureaux.

Les dispositions d'Archicad (1.1 Fournitures 27 / Dispositions mobilier 27) dessinent leurs chaises,
lits ou bureaux à l'intérieur de leur propre script : on ne peut pas en changer un élément. Ici,
l'arrangement est recalculé en Python et chaque élément est un bloc posé par gdl_repartition :

    rôle « chaise », « table », « siège », « lit », « bureau »…  ->  source
        "gdl:gen:<nom>" pièce du mobilier de Curiosity (par défaut), mise à la taille de sa place quand elle le peut
        "gdl:<objet>"  objet d'Archicad (dispositions posées avant la version légère)
        "bloc:<nom>"   bloc Rhino du modèle (posé tel quel, ou mis à la taille de sa place)
        ""             aucun

Convention de pose (comme Archicad) : la boîte du bloc est centrée sur sa place, posée au sol, et son
côté -Y (l'avant d'un objet Archicad : l'assise d'une chaise, le pied d'un lit) est tourné vers la
table, la scène ou l'occupant. Une table, un lit ou un bureau venus d'un bloc Rhino gardent leur
taille : les chaises, chevets et écrans se placent autour de leurs vraies dimensions.

La disposition entière est UN objet Curiosity (un bloc) : la commande Curiosity, objet sélectionné,
rouvre ses options pour changer l'arrangement ou remplacer un élément après coup. Un paramètre peut
varier le long de la répétition (onglet Variation) et l'élément répété peut alterner entre deux
sources (chaise A / chaise B).
"""
from __future__ import division, print_function, absolute_import
import math, json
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
import gdl_plan
import gdl_matieres
import gdl_mobilier_pieces

PREFIX_ID = "DISPOSITION-"   # identifiant des objets posés : DISPOSITION-<type>
PREFIX = "DISPOSITION:"      # choix du sélecteur
G = R.GDL
AUTRE = "gdl"                # onglet Variation : paramètre du composant GDL

# ----------------------------------------------------------------------------
# Éléments proposés : le mobilier de Curiosity (gdl_mobilier, gdl_mobilier_pieces). Le premier est la valeur par
# défaut. Les dispositions posées avec les anciens éléments d'Archicad gardent leur source « gdl:<objet> » : elles
# se redessinent tant que la bibliothèque complète est sur le poste.
# ----------------------------------------------------------------------------
GEN = "gen:"


def _m(*noms):
    return [(GEN + n, n) for n in noms]


CHAISES = _m("Chaise bistrot", "Chaise tapissée", "Chaise paillée", "Chaise coque", "Chaise empilable",
             "Chaise en tube à dossier boudin", "Petit fauteuil bridge")
PMR = []   # pas de fauteuil roulant dans le mobilier de Curiosity : la place reste vide, ou reçoit un bloc
TABLES_RECT = _m("Table à plateau", "Bureau")
TABLES_RONDES = _m("Guéridon à quatre branches")
CANAPES = _m("Canapé droit", "Canapé à cadre de bois", "Canapé capitonné")
FAUTEUILS = _m("Fauteuil club", "Fauteuil lounge", "Fauteuil bas à boudins", "Bergère", "Petit fauteuil bridge")
TABLES_BASSES = _m("Table à plateau", "Table basse à pied côtelé")
LITS = _m("Lit")
CHEVETS = _m("Chevet")
LAMPES = _m("Lampe à abat-jour plissé")
BUREAUX = _m("Bureau")
CHAISES_BUREAU = _m("Chaise de bureau", "Chaise coque", "Chaise tapissée")
ECRANS, CLOISONS = [], []   # rien d'équivalent : un bloc du dessin peut les fournir

MOTIFS = [("ab", "Une sur deux (A B A B…)"), ("aab", "Deux A, un B (A A B…)"), ("abb", "Un A, deux B (A B B…)"),
          ("rang", "Un rang sur deux")]
_MOTIF = {"ab": [0, 1], "aab": [0, 0, 1], "abb": [0, 1, 1], "rang": [0, 1]}

# ----------------------------------------------------------------------------
# Types : nom de la disposition,
# rôles (le premier répété peut alterner), réglages de départ.
# ----------------------------------------------------------------------------
TYPES = {
    "table_rect": {"famille": "Table haute rectangulaire",
                   "roles": ("chaise", "table", "pmr"), "repete": "chaise", "defaut": {}},
    "table_ronde": {"famille": "Table haute ronde",
                    "roles": ("chaise", "table", "pmr"), "repete": "chaise", "defaut": {}},
    "chaises": {"famille": "Disposition chaise",
                "roles": ("siege",), "repete": "siege", "defaut": {"siege": G + GEN + "Chaise tapissée"}},
    "sieges": {"famille": "Sièges public",
               "roles": ("siege",), "repete": "siege",
               "defaut": {"siege": G + GEN + "Chaise empilable", "rangs": 3, "par_rang": 5, "pas_rang": 0.9,
                          "largeur_place": 0.6, "gradin": 0.0}},
    "canape": {"famille": "Disposition canapé",
               "roles": ("fauteuil", "canape", "table_basse"), "repete": "fauteuil", "defaut": {}},
    "lit": {"famille": "Disposition lit",
            "roles": ("chevet", "lit", "lampe"), "repete": "chevet", "defaut": {}},
    "poste": {"famille": "Poste de travail de bureau unique",
              "roles": ("chaise", "bureau", "ecran", "cloison"), "repete": "chaise",
              "defaut": {"postes": 1, "double": 0, "cloison": ""}},
    "ilot": {"famille": "Ilôt de bureaux",
             "roles": ("chaise", "bureau", "ecran", "cloison"), "repete": "chaise",
             "defaut": {"postes": 2, "double": 1, "arrangement": "moulinet"}},
    "lineaire": {"famille": "Bureaux linéaires",
                 "roles": ("chaise", "bureau", "ecran", "cloison"), "repete": "chaise",
                 "defaut": {"postes": 2, "double": 1}},
}
# entrées du sélecteur : (type, nom), rangées par gdl_catalogue.DISPOSITIONS
VARIANTES = [("table_rect", "Table rectangulaire et ses chaises"), ("table_ronde", "Table ronde et ses chaises"),
             ("chaises", "Rangs de chaises"), ("sieges", "Rangs de sièges, public"), ("canape", "Salon"), ("lit", "Lit et chevets"),
             ("poste", "Poste de travail"), ("ilot", "Îlot de bureaux"), ("lineaire", "Bureaux en ligne")]
# catégories du sélecteur où prendre la pièce d'un rôle
_ASSISES, _TABLES, _LITS = (u"Chaises et tabourets", u"Fauteuils"), (u"Tables et bureaux",), (u"Lits et chevets",)
CATALOGUE = {"chaise": _ASSISES, "siege": _ASSISES, "table": _TABLES, "table_basse": _TABLES, "bureau": _TABLES, "fauteuil": (u"Fauteuils",),
             "canape": (u"Canapés",), "lit": _LITS, "chevet": _LITS, "lampe": (u"Luminaires",)}
ORDRE = ("table_rect", "table_ronde", "chaises", "sieges", "canape", "lit", "poste", "ilot", "lineaire")

LIBELLES = {"chaise": "Chaises", "table": "Table", "pmr": "Place PMR", "siege": "Sièges", "canape": "Canapé",
            "fauteuil": "Fauteuils", "table_basse": "Table basse", "lit": "Lit", "chevet": "Chevets",
            "lampe": "Lampes", "bureau": "Bureaux", "ecran": "Écrans", "cloison": "Cloisons"}


def _alt(role):
    return role + "_b"


# ----------------------------------------------------------------------------
# Composants GDL
# ----------------------------------------------------------------------------
def _run(nom, parametres=None):
    """Dessine un élément -> [(géométrie, couleur, kind)] en mètres : mobilier de Curiosity (« gen:<nom> »), ou objet
    d'Archicad d'une disposition posée avant la version légère."""
    if nom.startswith(GEN):
        return gdl_mobilier_pieces.dessiner_a_la_place(nom[len(GEN):], parametres)
    lib = gdl_lib.library()
    part = lib.find(nom)
    if part is None:
        print("Disposition : objet « %s » introuvable dans la bibliothèque." % nom)
        return []
    from gdl.interp import Interpreter
    scene = Interpreter(lib).run_part(part, overrides=parametres or None)
    geos, failed = gdl_scene.scene_to_geometry(scene)
    if failed or scene.report["errors"]:
        print("Disposition %s : %d formes, non converties %s, erreurs %d"
              % (nom, len(scene.shapes), failed, len(scene.report["errors"])))
    return [g for g in geos if g[2] != "guide"]


def _vignette(nom):
    return _run(nom)


def _taille_mobilier(nom, dims):
    """(largeur, profondeur, hauteur) réelles d'un « gen:<nom> » pour une place."""
    t = gdl_mobilier_pieces.a_la_place(nom[len(GEN):], dims)
    return t[2] if t else (0.0, 0.0, 0.0)


def _habiller(nom):
    return gdl_matieres.habiller if nom.startswith(GEN) else None


# ----------------------------------------------------------------------------
# Fenêtre d'options
# ----------------------------------------------------------------------------
def _bloc(F, role, libelle, composants, aucun=None, defaut=None):
    return F.choix_bloc(role, libelle, composants, _vignette, aucun,
                        (G + composants[0][0] if composants else "") if defaut is None else defaut, CATALOGUE.get(role, ()))


def _alternance(F, role, composants):
    """Seconde source de l'élément répété et motif d'alternance (repliés)."""
    return [core.avance(F.choix_bloc(_alt(role), "En alternance avec", composants, _vignette,
                                     "Pas d'alternance", "", CATALOGUE.get(role, ()))),
            core.avance(P(role + "_motif", "Motif d'alternance", "choice", "ab", options=list(MOTIFS)))]


def _tab_disposition(t):
    if t == "table_rect":
        return [
            P("longueur", "Longueur de la table", "length", 1.8, 0.4, 20.0),
            P("largeur", "Largeur de la table", "length", 0.8, 0.4, 5.0),
            P("hauteur", "Hauteur de la table", "length", 0.75, 0.3, 1.3),
            P("par_cote", "Chaises par grand côté", "int", 2, 0, 30),
            P("par_bout", "Chaises par petit côté", "int", 1, 0, 10),
            P("devant", "Chaises devant", "bool", 1),
            P("derriere", "Chaises derrière", "bool", 1),
            P("bout_gauche", "Chaises au bout gauche", "bool", 1),
            P("bout_droit", "Chaises au bout droit", "bool", 1),
            P("place_pmr", "Place PMR", "choice", "",
              options=[("", "Aucune"), ("droite", "Au bout droit"), ("gauche", "Au bout gauche")]),
            core.avance(P("ecart", "Écart entre chaise et table", "length", 0.03, -0.5, 1.0)),
        ]
    if t == "table_ronde":
        return [
            P("diametre", "Diamètre de la table", "length", 1.2, 0.4, 5.0),
            P("hauteur", "Hauteur de la table", "length", 0.75, 0.3, 1.3),
            P("nb_chaises", "Nombre de chaises", "int", 6, 0, 40),
            P("place_pmr", "Une place PMR (à la place de la première chaise)", "bool", 0),
            core.avance(P("angle", "Angle de la première chaise (°)", "real", 180.0, -360.0, 360.0)),
            core.avance(P("ecart", "Écart entre chaise et table", "length", 0.03, -0.5, 1.0)),
        ]
    if t in ("chaises", "sieges"):
        return [
            P("rangs", "Nombre de rangs", "int", 3, 1, 200),
            P("par_rang", "Sièges par rang", "int", 4, 1, 500),
            P("largeur_place", "Largeur d'une place (d'axe en axe)", "length", 0.6, 0.2, 3.0),
            P("pas_rang", "Écart entre rangs (d'axe en axe)", "length", 0.9, 0.3, 5.0),
            P("quinconce", "Rangs en quinconce", "bool", 0),
            P("rayon", "Rayon des rangs (0 : rangs droits)", "length", 0.0, 0.0, 500.0),
            core.avance(P("gradin", "Hauteur de gradin par rang", "length", 0.0, 0.0, 2.0)),
        ]
    if t == "canape":
        return [
            P("table_longueur", "Longueur de la table basse", "length", 1.0, 0.3, 4.0),
            P("table_largeur", "Largeur de la table basse", "length", 0.6, 0.3, 3.0),
            P("table_hauteur", "Hauteur de la table basse", "length", 0.45, 0.2, 1.0),
            P("canape_longueur", "Longueur du canapé", "length", 2.0, 0.8, 5.0),
            P("canape_face", "Un second canapé en face", "bool", 1),
            P("fauteuil_gauche", "Fauteuil à gauche", "bool", 1),
            P("fauteuil_droit", "Fauteuil à droite", "bool", 1),
            P("ecart", "Passage autour de la table", "length", 0.4, 0.0, 2.0),
        ]
    if t == "lit":
        return [
            P("lit_largeur", "Largeur du lit", "length", 1.8, 0.7, 2.4),
            P("lit_longueur", "Longueur du lit", "length", 2.0, 1.6, 2.4),
            P("cotes", "Chevets", "choice", "deux",
              options=[("deux", "Des deux côtés"), ("gauche", "À gauche"), ("droite", "À droite"), ("", "Aucun")]),
            P("lampes", "Une lampe sur chaque chevet", "bool", 1),
            core.avance(P("chevet_largeur", "Largeur d'un chevet", "length", 0.5, 0.2, 1.5)),
            core.avance(P("chevet_profondeur", "Profondeur d'un chevet", "length", 0.4, 0.2, 1.0)),
            core.avance(P("chevet_hauteur", "Hauteur d'un chevet", "length", 0.5, 0.2, 1.2)),
            core.avance(P("ecart", "Écart entre lit et chevet", "length", 0.0, 0.0, 1.0)),
        ]
    # bureaux
    out = [
        P("postes", "Postes par rangée", "int", 2, 1, 50),
        P("double", "Rangées face à face", "bool", 1),
    ]
    if t == "ilot":
        out.append(P("arrangement", "Arrangement de l'îlot", "choice", "moulinet",
                     options=[("moulinet", "En moulinet (4 postes)"), ("face", "Face à face")]))
    out += [
        P("bureau_longueur", "Longueur d'un bureau", "length", 1.5, 0.6, 4.0),
        P("bureau_profondeur", "Profondeur d'un bureau", "length", 0.6, 0.4, 1.5),
        P("bureau_hauteur", "Hauteur d'un bureau", "length", 0.75, 0.5, 1.3),
        core.avance(P("ecart", "Écart entre chaise et bureau", "length", 0.05, -0.5, 1.0)),
        core.avance(P("cloison_hauteur", "Hauteur des cloisons", "length", 1.15, 0.3, 2.5)),
        core.avance(P("ecran_recul", "Écran : distance au bord arrière", "length", 0.15, 0.0, 1.0)),
    ]
    return out


def _tab_elements(F, t):
    if t in ("table_rect", "table_ronde"):
        tables = TABLES_RECT if t == "table_rect" else TABLES_RONDES
        return ([_bloc(F, "chaise", "Chaises", CHAISES, "Aucune chaise")] + _alternance(F, "chaise", CHAISES)
                + [_bloc(F, "table", "Table", tables, "Aucune table"),
                   _bloc(F, "pmr", "Place PMR", PMR, "Place vide")])
    if t in ("chaises", "sieges"):
        return [_bloc(F, "siege", "Sièges", CHAISES, "Aucun siège", TYPES[t]["defaut"]["siege"])] + _alternance(F, "siege", CHAISES)
    if t == "canape":
        return ([_bloc(F, "fauteuil", "Fauteuils", FAUTEUILS, "Aucun fauteuil")] + _alternance(F, "fauteuil", FAUTEUILS)
                + [_bloc(F, "canape", "Canapés", CANAPES, "Aucun canapé"),
                   _bloc(F, "table_basse", "Table basse", TABLES_BASSES, "Aucune table")])
    if t == "lit":
        return [_bloc(F, "lit", "Lit", LITS, "Aucun lit"),
                _bloc(F, "chevet", "Chevets", CHEVETS, "Aucun chevet")] + _alternance(F, "chevet", CHEVETS) + [
                _bloc(F, "lampe", "Lampes", LAMPES, "Aucune lampe")]
    return ([_bloc(F, "chaise", "Chaises", CHAISES_BUREAU, "Aucune chaise")] + _alternance(F, "chaise", CHAISES_BUREAU)
            + [_bloc(F, "bureau", "Bureaux", BUREAUX, "Aucun bureau"),
               _bloc(F, "ecran", "Écrans", ECRANS, "Aucun écran"),
               _bloc(F, "cloison", "Cloisons entre les postes", CLOISONS, "Aucune cloison")])


def _source_variee(values):
    return values.get(values.get("loi_role") or "") or ""


def _tabs(t):
    import gdl_fenetre as F
    roles = TYPES[t]["roles"]
    elements = _tab_elements(F, t) + [
        core.avance(P("ajuster", "Mettre les blocs Rhino à la taille de leur place", "bool", 0))]
    return [
        ("Disposition", _tab_disposition(t)),
        ("Éléments", elements),
        ("Variation", [
            P("loi_role", "Élément qui varie", "choice", "",
              options=[("", "Aucune variation")] + [(r, LIBELLES[r]) for r in roles]),
            F.parametre_loi("loi_param", "Paramètre qui varie", _source_variee),
            P("loi_type", "Loi", "choice", "lineaire", options=list(R.LOIS)),
            P("loi_a", "Valeur au début", "real", 0.0),
            P("loi_b", "Valeur à la fin", "real", 1.0),
            F.graphe_loi("loi_apercu", "Évolution le long de la répétition", lois),
            core.avance(P("loi_axe", "Sens de la variation", "choice", "s",
                          options=[("s", "Le long d'un rang (ou autour de la table)"), ("t", "D'un rang à l'autre")])),
            core.avance(P("loi_pas", "Arrondi des valeurs (0 : aucun)", "real", 0.0)),
            core.avance(P("loi_graphe", "Courbe : points début:valeur (0 à 1)", "string", "0:0 0.5:1 1:0")),
            core.avance(P("loi_periodes", "Sinus : nombre d'ondulations", "real", 2.0)),
            core.avance(P("loi_x", "Point attracteur : x depuis l'origine", "length", 0.0, -1000.0, 1000.0)),
            core.avance(P("loi_y", "Point attracteur : y depuis l'origine", "length", 0.0, -1000.0, 1000.0)),
            core.avance(P("loi_rayon", "Point attracteur : rayon d'influence", "length", 2.0, 0.01, 1000.0)),
            core.avance(P("loi_graine", "Aléatoire : tirage n°", "int", 1, 0, 99999)),
        ]),
    ]


def lois(values):
    """La loi réglée dans l'onglet Variation, au format de gdl_repartition."""
    role = values.get("loi_role") or ""
    param = values.get("loi_param") or ""
    if param == AUTRE:
        param = (values.get("loi_param_gdl") or "").strip()
    if not role or not param:
        return []
    return [{"role": role, "param": param, "type": values.get("loi_type") or "lineaire",
             "axe": values.get("loi_axe") or "s",
             "a": values.get("loi_a", 0.0), "b": values.get("loi_b", 1.0), "pas": values.get("loi_pas", 0.0),
             "points": values.get("loi_graphe"), "periodes": values.get("loi_periodes", 1.0),
             "attracteur": [values.get("loi_x", 0.0), values.get("loi_y", 0.0), 0.0],
             "rayon": values.get("loi_rayon", 1.0), "graine": values.get("loi_graine", 0)}]


# ----------------------------------------------------------------------------
# Pose
# ----------------------------------------------------------------------------
def _f(values, nom, defaut):
    v = values.get(nom)
    try:
        return float(v) if v is not None else defaut
    except (TypeError, ValueError):
        return defaut


class _Pose(object):
    """Pose les éléments : une place = rôle, point (mètres), direction « avant » (vers où regarde
    l'avant de l'élément), taille de la place. Gère l'alternance, la loi de variation et le recul
    (le point donné est celui où arrive l'avant de l'élément : bord de table, de bureau)."""

    def __init__(self, doc, values, roles):
        self.doc, self.values = doc, values
        self.k = core.unit_factor(doc)
        self.loi = R.loi(lois(values))
        self.ajuster = bool(values.get("ajuster", 0))
        self.repete = roles
        self.out, self.plan = [], []     # plan : (rôle, x, y, largeur, profondeur, rotation) de chaque pièce

    def source(self, role, i=0, j=0):
        src = self.values.get(role) or ""
        alt = self.values.get(_alt(role)) or ""
        if R.nature(src)[0] and R.nature(alt)[0]:
            motif = self.values.get(role + "_motif") or "ab"
            return R.alterner([src, alt], j if motif == "rang" else i, _MOTIF.get(motif))
        return src

    def actif(self, role):
        return bool(R.nature(self.values.get(role))[0])

    def dimensions(self, role, defaut):
        """(largeur, profondeur, hauteur) de l'élément : celles de la place, ou celles du bloc Rhino
        quand il garde sa taille (une table venue d'un bloc impose ses dimensions aux chaises)."""
        t, nom = R.nature(self.values.get(role))
        if nom.startswith(GEN):
            return _taille_mobilier(nom, dict(zip(("A", "B", "ZZYZX"), defaut)))
        if t == "bloc" and not self.ajuster:
            d = R.definition(self.doc, self.values.get(role))
            if d is not None:
                bb = R.boite(d, self.k)
                if bb.IsValid:
                    g = bb.Diagonal
                    return (g.X, g.Y, g.Z)
        return defaut

    def definition(self, source, taille, param):
        if R.nature(source)[0] == "gdl":
            nom = R.nature(source)[1]
            if nom.startswith(GEN):   # une définition par taille réelle, quelle que soit la place demandée
                p = dict(zip(("A", "B", "ZZYZX"), _taille_mobilier(nom, taille)))
            else:
                p = dict(taille or {})
                p.update(param)
            cle = sorted((n, round(v, 5) if isinstance(v, float) else v) for n, v in p.items())
            return R.definition(self.doc, source, lambda nom: _run(nom, p), cle, _habiller(nom))
        return R.definition(self.doc, source)

    def poser(self, role, p, avant, taille=None, recul=False, i=0, j=0, s=0.0, t=0.0):
        """Pose l'élément et renvoie la hauteur de son dessus (mètres), ou None."""
        src = self.source(role, i, j)
        if not R.nature(src)[0]:
            return None
        vals = self.loi(role, i, j, s, t, {}, p)
        param = R.parametres_gdl(vals)
        gdl = R.nature(src)[0] == "gdl"
        tl = None
        if taille:  # dimensions GDL (A, B, ZZYZX) de la place
            tl = dict((n, round(v, 5)) for n, v in taille.items() if v)
        d = self.definition(src, tl if gdl else None, param)
        if d is None:
            return None
        ajuster = None
        if not gdl and self.ajuster and tl:
            ajuster = (tl.get("A"), tl.get("B"), tl.get("ZZYZX"))
        base = R.pose(d, self.k, rg.Point3d.Origin, rg.Vector3d(0, -1, 0), ajuster)  # centré, au sol
        bb = R.boite(d, self.k)
        larg = prof = haut = 0.0
        if bb.IsValid:
            g = bb.Diagonal
            larg = (ajuster[0] if ajuster and ajuster[0] else g.X)
            prof = (ajuster[1] if ajuster and ajuster[1] else g.Y)
            haut = (ajuster[2] if ajuster and ajuster[2] else g.Z)
        a = rg.Vector3d(avant.X, avant.Y, 0.0)
        if a.Length < 1e-12:
            a = rg.Vector3d(0, -1, 0)
        a.Unitize()
        q = rg.Point3d(p)
        if recul:
            q = q - a * (prof / 2.0)
        ang = math.atan2(a.Y, a.X) + math.pi / 2  # côté -Y du bloc -> avant
        xf = core.xf_mul(rg.Transform.Translation(q.X, q.Y, q.Z),
                         rg.Transform.Rotation(ang, rg.Vector3d.ZAxis, rg.Point3d.Origin),
                         R.transformation(vals), base)
        self.out.append(R.reference(d, xf, self.k))
        self.plan.append((role, q.X, q.Y, larg, prof, math.degrees(ang)))
        return q.Z + haut


def _s(i, n):
    return i / (n - 1) if n > 1 else 0.0


# ----------------------------------------------------------------------------
# Places autour d'une table : assez de bord pour que les chaises ne se touchent pas
# ----------------------------------------------------------------------------
JEU = 0.10  # écart minimal entre deux chaises voisines, en mètres (une place = chaise + 10 cm)
_LARGEURS = {}


def _largeur_source(doc, source):
    """Largeur (mètres) de l'élément posé tel quel : côté X de sa boîte. 0 si inconnue."""
    if not R.nature(source)[0]:
        return 0.0
    k = core.unit_factor(doc)
    cle = (source, k)
    if cle not in _LARGEURS:
        w = 0.0
        if R.nature(source)[1].startswith(GEN):
            return _taille_mobilier(R.nature(source)[1], {})[0]
        try:
            d = (R.definition(doc, source, lambda nom: _run(nom, {}), [])
                 if R.nature(source)[0] == "gdl" else R.definition(doc, source))
            if d is not None:
                bb = R.boite(d, k)
                if bb.IsValid:
                    w = bb.Diagonal.X
        except Exception as ex:
            print("Disposition : largeur de %s inconnue (%s)" % (source, ex))
        if R.nature(source)[0] == "bloc":
            return w  # un bloc du modèle peut être redéfini : pas de cache
        _LARGEURS[cle] = w
    return _LARGEURS[cle]


def _largeur_chaise(doc, v):
    """Largeur de place des chaises : la plus large des deux sources (alternance), plus le jeu."""
    w = max(_largeur_source(doc, v.get("chaise")), _largeur_source(doc, v.get(_alt("chaise"))))
    return (w + JEU) if w > 0 else 0.0


def _table_imposee(doc, v, L, l):
    """(longueur, largeur) de la table quand elle garde sa taille : bloc du modèle, ou pièce qui n'est pas dessinée à la
    taille demandée ; None si elle suit les réglages."""
    nat, nom = R.nature(v.get("table"))
    if nom.startswith(GEN):
        t = _taille_mobilier(nom, {"A": L, "B": l})
        return t[:2] if t[0] > 0 and (abs(t[0] - L) > 1e-6 or abs(t[1] - l) > 1e-6) else None
    if nat != "bloc" or v.get("ajuster", 0):
        return None
    d = R.definition(doc, v.get("table"))
    bb = R.boite(d, core.unit_factor(doc)) if d is not None else None
    return (bb.Diagonal.X, bb.Diagonal.Y) if bb is not None and bb.IsValid else (L, l)


def _contraindre_table(t, values, changed=""):
    """Les chaises d'une table ne doivent ni se chevaucher ni dépasser le plateau : quand on ajoute
    des chaises (ou qu'on en prend de plus larges), la table s'agrandit ; quand on réduit la table,
    le nombre de chaises baisse. Une table qui garde sa taille (bloc, pièce du catalogue) : on réduit les chaises."""
    v = dict(values)
    doc = sc.doc
    w = _largeur_chaise(doc, v)
    if w <= 0:
        return v
    if t == "table_rect":
        L, l = _f(v, "longueur", 1.8), _f(v, "largeur", 0.8)
        table_fixe = _table_imposee(doc, v, L, l)
        L, l = table_fixe or (L, l)
        nb = int(_f(v, "par_bout", 1))
        if nb > 1 and (v.get("bout_gauche") or v.get("bout_droit")) and l < nb * w - 1e-6:
            if changed == "largeur" or table_fixe:
                v["par_bout"] = max(1, int(math.floor(l / w + 1e-6)))
            else:
                v["largeur"] = round(math.ceil(nb * w * 100 - 1e-6) / 100.0, 2)
        n = int(v.get("par_cote") or 0)
        if n <= 0 or L >= n * w - 1e-6:
            return v
        if changed == "longueur" or table_fixe:
            v["par_cote"] = max(1, int(math.floor(L / w + 1e-6)))
            print("Disposition : %d chaises par côté au plus sur %.2f m (une place : %.2f m)." % (v["par_cote"], L, w))
        else:
            v["longueur"] = round(math.ceil(n * w * 100 - 1e-6) / 100.0, 2)
            print("Disposition : table allongée à %.2f m pour %d chaises par côté." % (v["longueur"], n))
    elif t == "table_ronde":
        D = _f(v, "diametre", 1.2)
        e = _f(v, "ecart", 0.03)
        table_fixe = _table_imposee(doc, v, D, D)
        D = min(table_fixe) if table_fixe else D
        n = int(v.get("nb_chaises") or 0)
        if n <= 2:
            return v
        # l'avant de chaque chaise est à D/2 + e du centre ; deux voisines ne se touchent pas tant que
        # la demi-largeur tient dans le demi-angle entre elles : (D/2 + e) tan(pi/n) >= w/2
        mini = lambda n: 2 * ((w / 2.0) / math.tan(math.pi / n) - e)
        if D >= mini(n) - 1e-6:
            return v
        if changed == "diametre" or table_fixe:
            while n > 2 and D < mini(n) - 1e-6:
                n -= 1
            v["nb_chaises"] = n
            print("Disposition : %d chaises au plus autour d'une table de %.2f m." % (n, D))
        else:
            v["diametre"] = round(math.ceil(mini(n) * 100 - 1e-6) / 100.0, 2)
            print("Disposition : table agrandie à %.2f m de diamètre pour %d chaises." % (v["diametre"], n))
    return v


def _table_rect(pz, v):
    L, l, h = pz.dimensions("table", (_f(v, "longueur", 1.8), _f(v, "largeur", 0.8), _f(v, "hauteur", 0.75)))
    if pz.actif("table"):
        pz.poser("table", rg.Point3d(0, 0, 0), rg.Vector3d(0, -1, 0), {"A": L, "B": l, "ZZYZX": h})
    e = _f(v, "ecart", 0.03)
    n = int(v.get("par_cote") or 0)
    pmr = v.get("place_pmr") or ""
    nb = int(_f(v, "par_bout", 1))

    def bout(cote, sens):          # sens : +1 au bout droit, parcouru de bas en haut ; -1 au bout gauche
        if pmr == cote:
            places.append(("pmr", rg.Point3d(sens * (L / 2 + e), 0, 0), rg.Vector3d(-sens, 0, 0)))
        elif v.get("bout_" + ("droit" if sens > 0 else "gauche"), 0 if sens > 0 else 1):
            for i in range(nb):
                places.append(("chaise", rg.Point3d(sens * (L / 2 + e), sens * l * ((i + 0.5) / nb - 0.5), 0), rg.Vector3d(-sens, 0, 0)))
    places = []  # (rôle, point, avant), dans le sens trigonométrique autour de la table
    if v.get("devant", 1):
        for i in range(n):
            places.append(("chaise", rg.Point3d(-L / 2 + L * (i + 0.5) / n, -l / 2 - e, 0), rg.Vector3d(0, 1, 0)))
    bout("droite", 1)
    if v.get("derriere", 1):
        for i in range(n):
            places.append(("chaise", rg.Point3d(L / 2 - L * (i + 0.5) / n, l / 2 + e, 0), rg.Vector3d(0, -1, 0)))
    bout("gauche", -1)
    _autour(pz, places)


def _table_ronde(pz, v):
    D, _l, h = pz.dimensions("table", (_f(v, "diametre", 1.2), _f(v, "diametre", 1.2), _f(v, "hauteur", 0.75)))
    if pz.actif("table"):
        pz.poser("table", rg.Point3d(0, 0, 0), rg.Vector3d(0, -1, 0), {"A": D, "B": D, "ZZYZX": h})
    e = _f(v, "ecart", 0.03)
    n = int(v.get("nb_chaises") or 0)
    a0 = math.radians(_f(v, "angle", 180.0))
    places = []
    for i in range(n):
        a = a0 + 2 * math.pi * i / max(1, n)
        u = rg.Vector3d(math.cos(a), math.sin(a), 0)
        places.append(("pmr" if (i == 0 and v.get("place_pmr")) else "chaise", rg.Point3d(0, 0, 0) + u * (D / 2 + e), -u))
    _autour(pz, places)


def _autour(pz, places):
    """Chaises autour d'une table : recul depuis le bord, numérotées dans l'ordre (loi, alternance)."""
    n = len(places)
    i = 0
    for role, p, a in places:
        if role == "chaise":
            pz.poser("chaise", p, a, recul=True, i=i, s=_s(i, n))
        else:
            pz.poser(role, p, a, recul=True, i=i, s=_s(i, n))
        i += 1


def _rangs(pz, v):
    """Rangs de sièges tournés vers -Y ; origine au milieu du premier rang. Rayon > 0 : rangs en arc
    autour d'un centre placé devant (côté -Y), à la distance du rayon."""
    nr = max(1, int(v.get("rangs") or 1))
    m = max(1, int(v.get("par_rang") or 1))
    w = _f(v, "largeur_place", 0.6)
    pr = _f(v, "pas_rang", 0.9)
    rayon = _f(v, "rayon", 0.0)
    dz = _f(v, "gradin", 0.0)
    quinc = bool(v.get("quinconce", 0))
    i = 0
    for r in range(nr):
        decal = 0.5 if (quinc and r % 2 == 1) else 0.0
        mm = m - 1 if decal else m  # rang décalé : une place de moins, pour rester dans la largeur
        for j in range(max(1, mm)):
            x = (j + decal - (m - 1) / 2.0) * w
            if rayon > 1e-6:
                c = rg.Point3d(0, -rayon, 0)
                rr = rayon + r * pr
                th = x / rr
                p = c + rg.Vector3d(math.sin(th), math.cos(th), 0) * rr
                a = c - p
                p = rg.Point3d(p.X, p.Y, r * dz)
            else:
                p = rg.Point3d(x, r * pr, r * dz)
                a = rg.Vector3d(0, -1, 0)
            pz.poser("siege", p, a, i=i, j=r, s=_s(j, max(1, mm)), t=_s(r, nr))
            i += 1


def _canape(pz, v):
    L, l, h = pz.dimensions("table_basse", (_f(v, "table_longueur", 1.0), _f(v, "table_largeur", 0.6),
                                            _f(v, "table_hauteur", 0.45)))
    e = _f(v, "ecart", 0.4)
    if pz.actif("table_basse"):
        pz.poser("table_basse", rg.Point3d(0, 0, 0), rg.Vector3d(0, -1, 0), {"A": L, "B": l, "ZZYZX": h})
    taille = {"A": _f(v, "canape_longueur", 2.0)}
    pz.poser("canape", rg.Point3d(0, l / 2 + e, 0), rg.Vector3d(0, -1, 0), taille, recul=True, i=0)
    if v.get("canape_face", 1):
        pz.poser("canape", rg.Point3d(0, -l / 2 - e, 0), rg.Vector3d(0, 1, 0), taille, recul=True, i=1, s=1.0)
    i = 0
    if v.get("fauteuil_gauche", 1):
        pz.poser("fauteuil", rg.Point3d(-L / 2 - e, 0, 0), rg.Vector3d(1, 0, 0), recul=True, i=i)
        i += 1
    if v.get("fauteuil_droit", 1):
        pz.poser("fauteuil", rg.Point3d(L / 2 + e, 0, 0), rg.Vector3d(-1, 0, 0), recul=True, i=i, s=1.0)


def _lit(pz, v):
    """Tête de lit sur l'axe x (y = 0), lit vers -Y ; chevets alignés sur la tête de lit."""
    W, Lg, _h = pz.dimensions("lit", (_f(v, "lit_largeur", 1.8), _f(v, "lit_longueur", 2.0), None))
    if pz.actif("lit"):
        pz.poser("lit", rg.Point3d(0, -Lg / 2, 0), rg.Vector3d(0, -1, 0), {"A": W, "B": Lg})
    cw, cd, ch = pz.dimensions("chevet", (_f(v, "chevet_largeur", 0.5), _f(v, "chevet_profondeur", 0.4),
                                          _f(v, "chevet_hauteur", 0.5)))
    e = _f(v, "ecart", 0.0)
    cotes = v.get("cotes") or ""
    xs = []
    if cotes in ("deux", "gauche"):
        xs.append(-(W / 2 + e + cw / 2))
    if cotes in ("deux", "droite"):
        xs.append(W / 2 + e + cw / 2)
    for i, x in enumerate(xs):
        p = rg.Point3d(x, -cd / 2, 0)
        dessus = pz.poser("chevet", p, rg.Vector3d(0, -1, 0), {"A": cw, "B": cd, "ZZYZX": ch}, i=i, s=_s(i, len(xs)))
        if v.get("lampes", 1) and dessus is not None:
            pz.poser("lampe", rg.Point3d(x, -cd / 2, dessus), rg.Vector3d(0, -1, 0), i=i, s=_s(i, len(xs)))


def _bureaux(pz, v, t):
    """Postes en rangées : bureau (avant côté -Y, dos sur l'axe x), chaise devant, écran au fond,
    cloison au dos. Rangées face à face : la seconde est la première tournée d'un demi-tour.
    Îlot en moulinet : quatre postes tournés d'un quart de tour autour de l'origine."""
    L, Pf, h = pz.dimensions("bureau", (_f(v, "bureau_longueur", 1.5), _f(v, "bureau_profondeur", 0.6),
                                        _f(v, "bureau_hauteur", 0.75)))
    e = _f(v, "ecart", 0.05)
    n = max(1, int(v.get("postes") or 1))
    postes = []  # (centre du bureau, direction avant), dans le plan
    if t == "ilot" and (v.get("arrangement") or "moulinet") == "moulinet":
        for k in range(4):
            a = k * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            c = (L / 2, -Pf / 2)
            postes.append((rg.Point3d(c[0] * ca - c[1] * sa, c[0] * sa + c[1] * ca, 0), rg.Vector3d(sa, -ca, 0), 0))
    else:
        rangees = 2 if v.get("double", 0) else 1
        for r in range(rangees):
            sgn = 1 if r == 0 else -1
            for i in range(n):
                x = (i + 0.5) * L - n * L / 2.0
                postes.append((rg.Point3d(sgn * x, -sgn * Pf / 2, 0), rg.Vector3d(0, -sgn, 0), r))
    N = len(postes)
    for i, (c, a, r) in enumerate(postes):
        a.Unitize()
        s = _s(i % n if t != "ilot" else i, n if t != "ilot" else N)
        tt = _s(r, 2) if v.get("double", 0) else 0.0
        dessus = h
        if pz.actif("bureau"):
            dessus = pz.poser("bureau", c, a, {"A": L, "B": Pf, "ZZYZX": h}, i=i, j=r, s=s, t=tt) or h
        pz.poser("chaise", c + a * (Pf / 2 + e), -a, recul=True, i=i, j=r, s=s, t=tt)
        dos = c - a * (Pf / 2)
        pz.poser("ecran", dos + a * _f(v, "ecran_recul", 0.15) + rg.Vector3d(0, 0, dessus), a, i=i, j=r, s=s, t=tt)
        hc = _f(v, "cloison_hauteur", 1.15)
        # Cloison bureau ne suit pas ZZYZX hors d'Archicad (recalcul sur événement GLOB_MODPAR_NAME) :
        # on lui donne directement largeur de module, hauteur d'écran et deux modules.
        pz.poser("cloison", dos, a, {"A": L, "ZZYZX": hc, "modulWidth": L, "screenHeight": hc - 0.01,
                                     "nModul": 2, "moduleHeight2": hc / 2}, i=i, j=r, s=s, t=tt)


_dernier = {"plan": None}    # ce que build vient de poser, pour le plan de la fenêtre d'options


def build(t, values):
    _dernier["plan"] = None
    doc = sc.doc
    pz = _Pose(doc, values, TYPES[t]["roles"])
    if t == "table_rect":
        _table_rect(pz, values)
    elif t == "table_ronde":
        _table_ronde(pz, values)
    elif t in ("chaises", "sieges"):
        _rangs(pz, values)
    elif t == "canape":
        _canape(pz, values)
    elif t == "lit":
        _lit(pz, values)
    else:
        _bureaux(pz, values, t)
    _dernier["plan"] = gdl_plan.plan_mobilier(t, values, pz.plan)
    return pz.out


# ----------------------------------------------------------------------------
# Spec, sélecteur, pose
# ----------------------------------------------------------------------------
# Valeurs de début et de fin proposées quand on choisit ce qui varie : avec 0 -> 1, une rotation
# d'un degré ou un décalage d'un mètre ne disent rien ; on part d'un effet visible et raisonnable.
_PLAGES = {"rotation": (0.0, 30.0), "echelle": (1.0, 1.2), "echelle_x": (1.0, 1.2), "echelle_y": (1.0, 1.2),
           "echelle_z": (1.0, 1.2), "decalage_z": (0.0, 0.1)}


def _contraindre(t, values, changed=""):
    v = dict(values)
    if changed == "loi_param" and v.get("loi_param") in _PLAGES:
        # seulement si l'utilisateur n'a pas déjà réglé ses propres valeurs
        ab = (round(_f(v, "loi_a", 0.0), 6), round(_f(v, "loi_b", 1.0), 6))
        if ab == (0.0, 1.0) or ab in _PLAGES.values():
            v["loi_a"], v["loi_b"] = _PLAGES[v["loi_param"]]
    if t in ("table_rect", "table_ronde"):
        v = _contraindre_table(t, v, changed)
    return v


def tous_les_roles(t):
    roles = list(TYPES[t]["roles"])
    return tuple(roles + [_alt(TYPES[t]["repete"])])


def spec(t):
    if t not in TYPES:
        return None
    info = TYPES[t]
    tabs = _tabs(t)
    for _ttl, ps in tabs:
        for p in ps:
            if p.name in info["defaut"]:
                p.default = info["defaut"][p.name]
    roles = tous_les_roles(t)
    return {
        "id": PREFIX_ID + t, "name": info["famille"],
        "dialog_title": "Options : " + info["famille"].lower(), "general": [], "tabs": tabs,
        "constrain": lambda values, changed="": _contraindre(t, values, changed),
        "build": lambda values: build(t, values), "creer": creer, "roles": roles,
        "apres_options": lambda values, doc: R.resoudre_selections(doc, values, roles),
        "texte_utilisateur": lambda values: {"Loi": json.dumps(lois(values))} if lois(values) else {},
        "habillage": lambda s: gdl_plan.habillage_mobilier(t, s, info["repete"], _dernier),
        "meta": {"source": "Disposition Curiosity, éléments remplaçables"},
    }


def familles():
    """Entrées du sélecteur, chacune dans la catégorie de ce qu'elle pose (gdl_catalogue.DISPOSITIONS)."""
    import gdl_catalogue
    out = {}
    for t, lab in VARIANTES:
        out.setdefault(gdl_catalogue.DISPOSITIONS[t], {}).setdefault("Disposition posée en un point", []).append(
            (lab, PREFIX + t, None, "Essentiel", "Curiosity"))
    return out


def places_assises(t, v):
    """Nombre de chaises autour d'une table, place PMR comprise ; None pour les autres dispositions."""
    if t not in ("table_rect", "table_ronde"):
        return None
    chaise, pmr = bool(v.get("chaise")), v.get("place_pmr")
    if t == "table_ronde":
        n = int(v.get("nb_chaises") or 0)
        return (n if chaise else 0) or int(bool(pmr and n))
    n = int(v.get("par_cote") or 0) * (bool(v.get("devant")) + bool(v.get("derriere")))
    for cote, nom in (("gauche", "bout_gauche"), ("droite", "bout_droit")):
        n += int(v.get("par_bout") or 0) if v.get(nom) and pmr != cote else 0
    return (n if chaise else 0) + int(pmr in ("gauche", "droite"))


def type_de(nom):
    """Identifiant d'un objet posé (DISPOSITION-<type>) -> type, ou None."""
    if nom and nom.startswith(PREFIX_ID) and nom[len(PREFIX_ID):] in TYPES:
        return nom[len(PREFIX_ID):]
    return None


def creer(spec_):
    """Pose d'une nouvelle disposition : options, puis point d'insertion et direction."""
    doc = sc.doc
    values = core.defaults_of(spec_["tabs"], spec_["general"])
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    values = spec_["apres_options"](values, doc)
    if values is None:
        return None
    idx, _name = core.ensure_definition(doc, spec_, values)
    pt = rs.GetPoint("Point d'insertion de la disposition")
    if pt is None:
        return None
    ang = 0.0
    p2 = rs.GetPoint("Direction (Entrée = sans rotation)", base_point=pt)
    if p2 is not None:
        ang = math.atan2(p2[1] - pt[1], p2[0] - pt[0])
    xf = rg.Transform.Multiply(rg.Transform.Translation(pt[0], pt[1], pt[2]),
                               rg.Transform.Rotation(ang, rg.Vector3d.ZAxis, rg.Point3d.Origin))
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    new_id = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Views.Redraw()
    return new_id
