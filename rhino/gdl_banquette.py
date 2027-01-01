# -*- coding: utf-8 -*-
"""Banquette générée le long d'une courbe déjà tracée (le fond de la banquette, côté mur).

À la différence du garde-corps, la banquette n'est pas une suite d'éléments répétés : c'est un objet
continu (socle, caisse, coussin d'assise, dossier, passepoils) balayé le long de la courbe. Les
modulateurs n'agissent donc pas sur des éléments mais sur la section, à chaque abscisse : hauteur du
dossier, profondeur d'assise, épaisseur, inclinaison, rythme et relief des cannelures ou du
capitonnage (banquette_plan.MODULABLES, avec bornes et pas).

Le calcul est dans banquette_plan.py (Python pur, essayé par tools/test_banquette.py). Ici : la
lecture de la courbe Rhino et ses refus, la fenêtre de réglages, les maillages, la pose et la
régénération quand la courbe change.

L'objet posé garde l'identifiant de sa courbe (texte utilisateur « Curiosity Courbe ») et ses
réglages (GDL_PARAMS, dont le tracé relevé) : recalculer(doc) relit la courbe et régénère sur place.
"""
from __future__ import division, print_function, absolute_import
import math, json
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_core as core
from gdl_core import P
import gdl_modulation as M
import gdl_moulure as MO      # le pinceau de motif commun : blocs répétés, déformés le long de la courbe
import gdl_quads
import gdl_repartition as R
import gdl_teintes
import gdl_bloc_source as BS
import gdl_lien
import banquette_plan as B
import outils_habillage

ID = "BANQUETTE"
PREFIX = ID + ":"
CATEGORIE = "Banquettes"
FAMILLE = "Banquette sur une courbe"
LIEN = "Curiosity Courbe"      # texte utilisateur : identifiant de la courbe qui pilote l'objet
ROLE = "banquette"             # rôle des réglages dans la modulation
# Version de la géométrie : à monter à chaque correction.
VERSION = "4"

FIXES = ("hauteur_socle", "retrait_socle", "hauteur_assise", "epaisseur_coussin")
M.LIBELLES.update({"hauteur_dossier": "hauteur du dossier", "profondeur_assise": "profondeur d'assise",
                   "epaisseur_dossier": "épaisseur du dossier", "inclinaison": "inclinaison du dossier",
                   "largeur_motif": "rythme", "relief": "relief"})

MOTIFS_DOSSIER = [("lisse", "Lisse"), ("cannelures", "Cannelures verticales"),
                  ("capitonne", "Capitonnage en losanges"), ("coussins", "Coussins séparés par des coutures")]
MOTIFS_ASSISE = [("lisse", "Lisse"), ("coussins", "Coussins séparés par des coutures"),
                 ("cannelures", "Bourrelets en travers")]
# La banquette est un pinceau de motif (comme celui d'Illustrator) : un motif courant, un motif d'angle,
# un motif de début et un motif de fin. Chacun est prédéfini ou un bloc du dessin ; aucun bloc n'est
# obligatoire.
MOTIFS = [("predefini", "Prédéfini (le modèle choisi)"), ("bloc", "Bloc du dessin…")]
ANGLES = [("arrondi", "Arrondi"), ("biseau", "Biseauté (pan coupé)"), ("onglet", "Vif (coupe d'onglet)"),
          ("bloc", "Bloc du dessin…"),
          ("module", "Module d'angle plein (motif prédéfini)"),
          ("dossier", "Assise continue, dossier interrompu (motif prédéfini)")]
BOUTS = [("droite", "Net"), ("quart", "Quart de tour (revient mourir contre le mur)"), ("bloc", "Bloc du dessin…"),
         ("joue", "Joue pleine (motif prédéfini)"), ("accoudoir", "Accoudoir (motif prédéfini)"),
         ("retour", "Retour arrondi : le dossier ferme le bout (motif prédéfini)"),
         ("sifflet", "Dossier qui descend en sifflet (motif prédéfini)")]
DECOUPES = [("reguliers", "Coussins rectangulaires réguliers, séparés par un joint"),
            ("continu", "Garnissage continu le long de la courbe")]
LONGUEUR_COUSSIN = {"Brasserie capitonnée": 0.64, "Art déco cannelée": 0.66, "Fer à cheval années 70": 0.72,
                    "Dossier haut de restaurant": 0.60, "Vague (modulée)": 0.60}   # les autres modèles : la longueur de leur motif
POSES = [("deformer", "Déformé le long de la courbe (comme Flow)"), ("orienter", "Seulement orienté, sans déformation")]
ROLES_BLOCS = ("bloc_courant", "bloc_angle", "bloc_debut", "bloc_fin")
CONVENTION = ("Origine du bloc au fond, côté mur ; X le long de la courbe, Y vers la salle, Z vers le haut. "
              "Angle : origine à l'angle du mur, la banquette arrive le long de X et repart vers Y. "
              "Bout : dessiné pour la fin (il dépasse vers X), retourné au début.")
APPUIS = [("socle", "Socle plein"), ("plinthe", "Socle en retrait (ou débordant)"), ("pieds", "Pieds")]


# Ce que la modulation propose de faire varier, avec les bornes et l'unité proposées au branchement
# (les limites physiques restent celles de banquette_plan.BORNES). Pas de 0 : l'objet est continu.
CIBLES = [
    ("hauteur_dossier", "Hauteur du dossier", 0.85, 1.30, "m"),
    ("profondeur_assise", "Profondeur d'assise", 0.42, 0.62, "m"),
    ("epaisseur_dossier", "Épaisseur du dossier", 0.08, 0.18, "m"),
    ("inclinaison", "Inclinaison du dossier", 4.0, 14.0, "°"),
    ("largeur_motif", "Rythme (largeur d'une cannelure, d'un losange ou d'un coussin)", 0.08, 0.30, "m"),
    ("relief", "Relief", 0.01, 0.04, "m"),
]


def _modulation(*liens):
    """Réglage de modulation d'un modèle : (type de module, réglages du module, paramètre, mini, maxi)."""
    mod = {"actif": 1, "modules": [], "liens": []}
    for typ, regl, param, mini, maxi in liens:
        m = M.nouveau_module(typ, mod["modules"])
        m.update(regl)
        mod["modules"].append(m)
        unite = [c[4] for c in CIBLES if c[0] == param][0]
        mod["liens"].append(M.nouveau_lien(m["nom"], ROLE, param, M.cible(param, "", mini, maxi, 0.0, unite=unite)[2]))
    return mod


# Modèles : réglages de départ, d'après des références réelles (voir docs/generateur-banquette.md)
PRESETS = {
    "Brasserie capitonnée": {
        "hauteur_assise": 0.46, "profondeur_assise": 0.48, "hauteur_dossier": 1.10, "epaisseur_dossier": 0.09,
        "inclinaison": 6.0, "epaisseur_coussin": 0.12, "appui": "plinthe", "hauteur_socle": 0.10, "retrait_socle": 0.04,
        "motif_dossier": "capitonne", "motif_assise": "lisse", "largeur_motif": 0.16, "relief": 0.025,
        "boutons": 1, "passepoil": 1, "caisse_tissu": 1, "angle": "onglet", "debut": "droite", "fin": "droite",
        "couleur_tissu": [122, 28, 34], "couleur_structure": [70, 45, 30], "couleur_passepoil": [160, 50, 55]},
    "Art déco cannelée": {
        "hauteur_assise": 0.45, "profondeur_assise": 0.52, "hauteur_dossier": 0.95, "epaisseur_dossier": 0.11,
        "inclinaison": 10.0, "epaisseur_coussin": 0.13, "appui": "plinthe", "hauteur_socle": 0.08, "retrait_socle": 0.03,
        "motif_dossier": "cannelures", "motif_assise": "lisse", "largeur_motif": 0.11, "relief": 0.03,
        "boutons": 0, "passepoil": 1, "caisse_tissu": 1, "angle": "arrondi", "rayon": 0.25,
        "debut": "droite", "fin": "droite",
        "couleur_tissu": [31, 78, 66], "couleur_structure": [28, 28, 28], "couleur_passepoil": [190, 150, 70]},
    "Japandi sur socle bois": {
        "hauteur_assise": 0.40, "profondeur_assise": 0.60, "hauteur_dossier": 0.72, "epaisseur_dossier": 0.14,
        "inclinaison": 12.0, "epaisseur_coussin": 0.14, "appui": "plinthe", "hauteur_socle": 0.16, "retrait_socle": -0.06,
        "motif_dossier": "coussins", "motif_assise": "coussins", "largeur_motif": 0.75, "relief": 0.02,
        "boutons": 0, "passepoil": 0, "caisse_tissu": 0, "angle": "onglet", "debut": "droite", "fin": "droite",
        "coussins_poses": 1, "coussins_entraxe": 0.75, "coussins_taille": 0.42, "couleur_coussins": [140, 150, 128],
        "couleur_tissu": [214, 205, 188], "couleur_structure": [176, 140, 98], "couleur_passepoil": [176, 140, 98]},
    "Fer à cheval années 70": {
        "hauteur_assise": 0.38, "profondeur_assise": 0.62, "hauteur_dossier": 0.74, "epaisseur_dossier": 0.20,
        "inclinaison": 14.0, "epaisseur_coussin": 0.18, "appui": "socle", "hauteur_socle": 0.06, "retrait_socle": 0.0,
        "motif_dossier": "cannelures", "motif_assise": "cannelures", "largeur_motif": 0.24, "relief": 0.04,
        "boutons": 0, "passepoil": 0, "caisse_tissu": 1, "angle": "arrondi", "rayon": 0.5,
        "debut": "droite", "fin": "droite",
        "couleur_tissu": [140, 74, 38], "couleur_structure": [60, 40, 28], "couleur_passepoil": [100, 52, 28]},
    "Fosse de conversation années 70": {   # basse et profonde, sur une courbe fermée ou en U, coussins posés
        "hauteur_assise": 0.34, "profondeur_assise": 0.78, "hauteur_dossier": 0.66, "epaisseur_dossier": 0.22,
        "inclinaison": 16.0, "epaisseur_coussin": 0.20, "appui": "socle", "hauteur_socle": 0.05, "retrait_socle": 0.0,
        "motif_dossier": "coussins", "motif_assise": "coussins", "largeur_motif": 0.85, "relief": 0.03,
        "boutons": 0, "passepoil": 0, "caisse_tissu": 1, "angle": "onglet", "debut": "droite", "fin": "droite",
        "coussins_poses": 1, "coussins_entraxe": 0.62, "coussins_taille": 0.48,
        "couleur_tissu": [176, 84, 34], "couleur_structure": [70, 46, 30], "couleur_passepoil": [120, 60, 28],
        "couleur_coussins": [214, 160, 60]},
    "Dossier haut de restaurant": {
        "hauteur_assise": 0.46, "profondeur_assise": 0.47, "hauteur_dossier": 1.40, "epaisseur_dossier": 0.08,
        "inclinaison": 4.0, "epaisseur_coussin": 0.11, "appui": "plinthe", "hauteur_socle": 0.10, "retrait_socle": 0.05,
        "motif_dossier": "coussins", "motif_assise": "coussins", "largeur_motif": 0.60, "relief": 0.02,
        "boutons": 0, "passepoil": 1, "caisse_tissu": 1, "angle": "module", "debut": "droite", "fin": "droite",
        "couleur_tissu": [36, 52, 84], "couleur_structure": [40, 36, 34], "couleur_passepoil": [200, 190, 170]},
    "Vague (modulée)": {
        "hauteur_assise": 0.44, "profondeur_assise": 0.52, "hauteur_dossier": 1.05, "epaisseur_dossier": 0.11,
        "inclinaison": 9.0, "epaisseur_coussin": 0.13, "appui": "plinthe", "hauteur_socle": 0.08, "retrait_socle": 0.03,
        "motif_dossier": "cannelures", "motif_assise": "lisse", "largeur_motif": 0.10, "relief": 0.03,
        "boutons": 0, "passepoil": 1, "caisse_tissu": 1, "angle": "arrondi", "rayon": 0.3,
        "debut": "sifflet", "fin": "sifflet",
        "couleur_tissu": [196, 120, 96], "couleur_structure": [45, 38, 34], "couleur_passepoil": [230, 200, 180]},
}
MODULATIONS = {  # modèles livrés avec des modulateurs branchés (modifiables dans l'onglet Modulation)
    "Vague (modulée)": lambda: _modulation(
        ("lfo", {"forme": "sinus", "periodes": 2.0, "bipolaire": 1}, "hauteur_dossier", 0.85, 1.28),
        ("rampe", {"rampe": "u", "bipolaire": 0}, "largeur_motif", 0.08, 0.22)),
}
MODELES = ["Brasserie capitonnée", "Art déco cannelée", "Japandi sur socle bois", "Fer à cheval années 70",
           "Fosse de conversation années 70", "Dossier haut de restaurant", "Vague (modulée)"]


def _b(nom):
    return B.BORNES[nom][0], B.BORNES[nom][1]


def _tabs():
    import gdl_fenetre as F
    av = core.avance
    return [
        ("Banquette", [
            P("verif", "Résultat (calculé)", "string", ""),
            P("motif", "Motif courant", "choice", "predefini", options=MOTIFS),
            P("angle", "Aux angles de la courbe", "choice", "arrondi", options=ANGLES),
            P("debut", "Début de la courbe", "choice", "droite", options=BOUTS),
            P("fin", "Fin de la courbe", "choice", "droite", options=BOUTS),
            P("largeur_motif", "Longueur du motif prédéfini (cannelure, losange, coussin)", "length", 0.12,
              *_b("largeur_motif")),
            P("pas_bloc", "Longueur du motif pour un bloc du dessin (0 : sa longueur)", "length", 0.0, 0.0, 10.0),
            P("ajustement", "Ajustement du bloc", "choice", "etirer", options=MO.AJUSTEMENTS),
            av(P("pose_bloc", "Sur une courbe cintrée, le bloc est", "choice", "deformer", options=POSES)),
            av(P("inverser", "Assise de l'autre côté de la courbe", "bool", 0)),
            av(P("rayon", "Angle arrondi : rayon (ligne la plus serrée)", "length", 0.30, 0.02, 3.0)),
            av(P("biseau_largeur", "Angle biseauté : largeur du pan coupé", "length", 0.25, 0.02, 3.0)),
            av(P("retrait_dossier", "Dossier interrompu : distance à l'angle", "length", 0.50, 0.02, 3.0)),
            av(P("joue_epaisseur", "Épaisseur d'une joue", "length", 0.04, 0.01, 0.20)),
            av(P("accoudoir_largeur", "Largeur d'un accoudoir", "length", 0.14, 0.04, 0.40)),
            av(P("accoudoir_hauteur", "Hauteur d'un accoudoir au-dessus de l'assise", "length", 0.20, 0.05, 0.60)),
            av(P("sifflet_longueur", "Longueur du sifflet", "length", 0.60, 0.05, 3.0)),
        ]),
        ("Blocs du dessin", [
            P("convention", "Comment dessiner un bloc", "string", CONVENTION),
            F.choix_bloc("bloc_courant", "Motif courant", [], None, "Aucun (motif prédéfini)", ""),
            F.choix_bloc("bloc_angle", "Motif d'angle", [], None, "Aucun", ""),
            F.choix_bloc("bloc_debut", "Motif de début", [], None, "Aucun", ""),
            F.choix_bloc("bloc_fin", "Motif de fin", [], None, "Aucun", ""),
        ]),
        ("Forme", [
            P("hauteur_assise", "Hauteur d'assise", "length", 0.45, 0.25, 0.70),
            P("profondeur_assise", "Profondeur d'assise", "length", 0.50, *_b("profondeur_assise")),
            P("hauteur_dossier", "Hauteur du dossier (depuis le sol)", "length", 1.00, *_b("hauteur_dossier")),
            P("epaisseur_dossier", "Épaisseur du dossier en tête", "length", 0.10, *_b("epaisseur_dossier")),
            P("inclinaison", "Inclinaison du dossier (degrés)", "real", 8.0, *_b("inclinaison")),
            P("epaisseur_coussin", "Épaisseur du coussin d'assise", "length", 0.12, 0.03, 0.30),
            P("appui", "Appui au sol", "choice", "plinthe", options=APPUIS),
            P("hauteur_socle", "Hauteur du socle ou des pieds", "length", 0.10, 0.0, 0.35),
            P("retrait_socle", "Retrait du socle (négatif : socle débordant)", "length", 0.04, -0.15, 0.25),
            P("pieds_entraxe", "Écart maximal entre pieds", "length", 0.90, 0.30, 2.50),
        ]),
        ("Garnissage", [
            P("motif_dossier", "Dossier", "choice", "lisse", options=MOTIFS_DOSSIER),
            P("motif_assise", "Assise", "choice", "lisse", options=MOTIFS_ASSISE),
            P("coussins_decoupe", "Coussins d'assise et de dossier", "choice", "continu", options=DECOUPES),
            P("coussin_longueur", "Longueur visée d'un coussin (ajustée pour tomber juste)", "length", 0.65, 0.25, 2.0),
            P("coussin_joint", "Joint entre deux coussins", "length", 0.01, 0.0, 0.05),
            P("relief", "Relief des cannelures, du capitonnage ou des coutures", "length", 0.025, *_b("relief")),
            P("boutons", "Boutons du capitonnage", "bool", 1),
            P("passepoil", "Passepoil (nez de l'assise, tête du dossier)", "bool", 1),
            P("coussins_poses", "Coussins posés contre le dossier, répartis le long de la courbe", "bool", 0),
            P("coussins_entraxe", "Écart entre deux coussins posés", "length", 0.70, 0.25, 3.0),
            P("coussins_taille", "Côté d'un coussin posé", "length", 0.45, 0.20, 0.90),
            P("couleur_tissu", "Couleur du garnissage", "color", [122, 28, 34]),
            P("couleur_structure", "Couleur du socle et des joues", "color", [70, 45, 30]),
            P("couleur_passepoil", "Couleur du passepoil et des boutons", "color", [160, 50, 55]),
            P("couleur_coussins", "Couleur des coussins posés", "color", [214, 160, 60]),
            P("caisse_tissu", "Caisse sous l'assise habillée de tissu", "bool", 1),
        ]),
    ]


def cibles(values):
    """Ce que la modulation fait varier : les réglages de la section, le long de la courbe."""
    return [(ROLE, "Banquette (le long de la courbe)",
             [M.cible(n, lab, lo, hi, 0.0, unite=un) for n, lab, lo, hi, un in CIBLES])]


# ----------------------------------------------------------------------------
# Valeur d'un réglage à l'abscisse t
# ----------------------------------------------------------------------------
def modulee(values):
    mod = values.get("modulation")
    return bool(isinstance(mod, dict) and mod.get("actif"))


def evaluateur(values):
    """f(t, i, p) -> réglages de la section à l'abscisse t (0 au début de la courbe, 1 à la fin).
    i : numéro du motif (non transmis à la modulation : l'objet est continu) ; p : position (x, y) en
    mètres depuis le début.

    Seul endroit où la banquette appelle la modulation (docs/modulation-interface.md, « Objet
    continu ») : c'est M.valeur(values, "banquette", réglage, t, base=…) pour les six réglages d'un
    coup, avec une seule loi construite ; le tracé est passé au module « Courbure »."""
    fixe = {}
    for n in FIXES:
        fixe[n] = float(values.get(n) or 0.0)
    if values.get("appui") == "socle":
        fixe["retrait_socle"] = 0.0
    base = dict((n, float(values.get(n) if values.get(n) is not None else lo)) for n, _l, lo, _hi, _p in B.MODULABLES)
    for n, (lo, hi, _pas) in B.BORNES.items():
        base[n] = max(lo, min(hi, base[n]))
    if not modulee(values):
        d = dict(fixe)
        d.update(base)
        return lambda t, i, p: d
    courbe = [[x, y, 0.0] for x, y in ((values.get("trace") or {}).get("pts") or [])]
    loi = M.loi(values, courbe=courbe)
    cache = {}

    def f(t, i, p):
        cle = (round(t, 5), None if p is None else (round(p[0], 3), round(p[1], 3)))
        d = cache.get(cle)
        if d is None:
            q = (p[0], p[1], 0.0) if p is not None else None
            out = loi(ROLE, None, None, float(t), 0.0, dict(base), q)
            d = dict(fixe)
            for n, (lo, hi, _pas) in B.BORNES.items():
                d[n] = M.garde_fou(n, float(out.get(n, base[n])), (lo, hi))
            cache[cle] = d
        return d
    return f


# ----------------------------------------------------------------------------
# Géométrie
# ----------------------------------------------------------------------------
_PLAN = {}


def _source(values, role):
    """Source « bloc:Nom » d'un rôle si le bloc existe dans le document, sinon ""."""
    src = values.get(role) or ""
    if R.nature(src)[0] != "bloc":
        return ""
    return src if MO._definition(sc.doc, src) is not None else ""


def _boite(src):
    """Boîte (mètres) des objets d'un bloc du dessin, dans son repère."""
    k = core.unit_factor(sc.doc)
    _p, bb = MO._pieces(sc.doc, MO._definition(sc.doc, src), k)
    return bb


def _replis(values):
    """Réglages effectifs : un choix « Bloc du dessin… » sans bloc désigné (ou un bloc disparu) se replie
    sur le prédéfini le plus proche. Rend (values corrigé, notes)."""
    v = dict(values)
    notes = []
    if v.get("motif") == "bloc" and not _source(v, "bloc_courant"):
        v["motif"] = "predefini"
        notes.append("aucun bloc désigné pour le motif courant : motif prédéfini")
    if v.get("angle") == "bloc":
        src = _source(v, "bloc_angle")
        if not src:
            v["angle"] = "onglet"
            notes.append("aucun bloc désigné pour l'angle : angle vif")
        else:
            bb = _boite(src)
            v["angle_bloc_avant"] = max(0.0, -bb.Min.X) if bb.IsValid else 0.0
            v["angle_bloc_apres"] = max(0.0, bb.Max.Y) if bb.IsValid else 0.0
    for bout, role, nom in (("debut", "bloc_debut", "le début"), ("fin", "bloc_fin", "la fin")):
        if v.get(bout) == "bloc" and not _source(v, role):
            v[bout] = "droite"
            notes.append("aucun bloc désigné pour %s : bout net" % nom)
    return v, notes


def _plan(values, fin):
    """Plan calculé (gardé pour le dernier réglage : la fenêtre le demande deux fois par changement).
    Motif courant « bloc du dessin » : voir _plan_bloc."""
    v, notes = _replis(values)
    for n in ("verif", "convention"):
        v.pop(n, None)
    cle = json.dumps(v, sort_keys=True, default=str, ensure_ascii=not core.IRONPYTHON) + ("|fin" if fin else "|apercu")
    if _PLAN.get("cle") != cle:
        if v.get("motif") == "bloc":
            _PLAN["res"] = _plan_bloc(v)
        else:
            M.remettre_bornes()
            v["_module"] = modulee(values)
            _PLAN["res"] = B.plan(v, evaluateur(values), fin)
            _PLAN["res"]["bornes"] = M.message_bornes()
        _PLAN["res"]["notes"] = notes + list(_PLAN["res"]["notes"])
        _PLAN["res"]["v"] = v
        _PLAN["cle"] = cle
    return _PLAN["res"]


# ----------------------------------------------------------------------------
# Motif courant fait d'un bloc du dessin : le pinceau de gdl_moulure, parcours par parcours
# ----------------------------------------------------------------------------
def _parcours(tr, sa, sb):
    """Tracé de gdl_moulure (une travée lisse) pour la portion [sa, sb] : points resserrés à 25 cm sur
    les parties droites, pour que la courbe lissée ne flotte pas."""
    brut = tr.extrait(sa, sb)
    pts = [brut[0]]
    for q in brut[1:]:
        a = pts[-1]
        d = math.hypot(q[0] - a[0], q[1] - a[1])
        if d < 1e-6:
            continue
        nb = int(d / 0.25) if len(brut) > 2 else 0
        for i in range(1, nb + 1):
            pts.append((a[0] + (q[0] - a[0]) * i / (nb + 1.0), a[1] + (q[1] - a[1]) * i / (nb + 1.0)))
        pts.append(q)
    d0, d1 = tr.en(sa + 1e-4)[2], tr.en(sb - 1e-4)[2]
    return {"travees": [{"pts": [[x, y, 0.0] for x, y in pts], "t0": [d0[0], d0[1], 0.0], "t1": [d1[0], d1[1], 0.0],
                         "lisse": 1}], "ferme": 0, "haut": [0.0, 0.0, 1.0]}


def _plan_bloc(v):
    """Banquette dont le motif courant est un bloc du dessin, répété le long de la courbe : même forme
    de résultat que banquette_plan.plan, la géométrie dans "geo"."""
    res = {"refus": "", "notes": [], "pieces": [], "pieds": [], "infos": {}, "blocs": [], "geo": []}
    notes = res["notes"]
    doc = sc.doc
    k = core.unit_factor(doc)
    src = v.get("bloc_courant")
    bb = _boite(src)
    if not bb.IsValid or bb.Max.X - bb.Min.X < 1e-4:
        res["refus"] = "le bloc du motif courant est vide ou n'a pas de longueur selon X"
        return res
    lm = bb.Max.X - bb.Min.X
    prof = max(0.0, bb.Max.Y)
    t0 = v.get("trace") or {}
    if len(t0.get("pts") or []) < 2:
        res["refus"] = "aucune courbe"
        return res
    brut = B.Trace(t0["pts"], t0.get("coins") or (), t0.get("ferme"), -1 if v.get("inverser") else 1)
    D = lambda s: prof
    angle = v.get("angle")
    tr = brut
    if angle == "arrondi" and brut.coins:
        tr, n_ = B.arrondir(brut, v.get("rayon", 0.3), D)
        notes += n_
    elif angle == "biseau" and brut.coins:
        tr, n_ = B.biseauter(brut, v.get("biseau_largeur", 0.25), D)
        notes += n_
    elif angle in ("module", "dossier") and brut.coins:
        notes.append("cet angle n'existe qu'avec le motif prédéfini : angle vif à la place")
    res["refus"] = tr.refus(D)
    if res["refus"]:
        return res
    L = tr.L
    if any(tr.segments_de(i)[0] is not None and tr.segments_de(i)[1] is not None for i in tr.coins) \
            and angle != "bloc":
        notes.append("avec un bloc en motif courant, un angle vif n'est pas coupé d'onglet : les modules "
                     "s'arrêtent de part et d'autre (préférer Arrondi, ou un bloc d'angle)")
    for bout, nom in ((v.get("debut"), "début"), (v.get("fin"), "fin")):
        if tr.ferme or bout in ("droite", "bloc"):
            continue
        notes.append("%s : ce bout demande le profil prédéfini (il n'y a pas de profil à faire tourner dans un "
                     "bloc quelconque) : bout net à la place" % nom)
    # parcours entre deux angles vifs ; place laissée à l'angle
    coupes = []
    for i in sorted(tr.coins):
        a, b = tr.segments_de(i)
        if a is None or b is None:
            continue
        e1 = e2 = prof * tr.tq[i] if tr.tour[i] > 0 else 0.0
        if angle == "bloc":
            e1, e2 = max(e1, v.get("angle_bloc_avant", 0.0)), max(e2, v.get("angle_bloc_apres", 0.0))
            res["blocs"].append(("angle", tr.pts[i], tr.seg_d[a]))
        coupes.append((tr.s[i] - e1, tr.s[i] + e2))
    if not coupes:
        portions = [(0.0, L)]
    elif tr.ferme:
        portions = [(coupes[j][1], coupes[(j + 1) % len(coupes)][0] + (L if j == len(coupes) - 1 else 0.0))
                    for j in range(len(coupes))]
    else:
        portions, cur = [], 0.0
        for ca, cb in coupes:
            portions.append((cur, ca))
            cur = cb
        portions.append((cur, L))
    if not tr.ferme:
        for bout, s, nom in ((v.get("debut"), 0.0, "debut"), (v.get("fin"), L, "fin")):
            if bout == "bloc":
                p, _m, d = tr.en(s)
                res["blocs"].append((nom, p, d))
    defn = MO._definition(doc, src)
    sigma = float(tr.cote)
    haut = rg.Vector3d.ZAxis
    pas = float(v.get("pas_bloc") or 0.0)
    pas = pas if pas > 1e-4 else lm
    aj = v.get("ajustement") or "etirer"
    out = MO.Moulure()
    nb = 0
    for sa, sb in portions:
        if sb - sa < 0.05:
            continue
        if v.get("pose_bloc") == "orienter":   # instances du bloc, tournées selon la corde de chaque motif
            for x, f, coupe in MO._positions(sb - sa, lm, pas, aj):
                if coupe:
                    notes.append("bloc seulement orienté : le dernier motif n'est pas coupé, il est omis")
                    continue
                p0, p1 = tr.en(sa + x)[0], tr.en(min(sb, sa + x + lm * f))[0]
                corde = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                if corde < 1e-6:
                    continue
                xf = MO._repere(rg.Point3d(p0[0], p0[1], 0.0), rg.Vector3d(p1[0] - p0[0], p1[1] - p0[1], 0.0), haut, sigma)
                xf = rg.Transform.Multiply(xf, rg.Transform.Scale(rg.Plane.WorldXY, corde / lm, 1.0, 1.0))
                xf = rg.Transform.Multiply(xf, rg.Transform.Translation(-bb.Min.X, 0.0, 0.0))
                out.geometrie.append(R.reference(defn, xf, k))
                out.pieces += 1
        else:
            MO._repeter(out, doc, src, _parcours(tr, sa, sb), 1.0, pas, aj, sigma, k)
    for m in out.messages:
        if m not in notes:
            notes.append(m.replace("Moulure : ", ""))
    res["geo"] = out.geometrie
    res["infos"] = {"longueur": L, "motifs": out.pieces, "coussins": 0, "sommets": 0, "profondeur": prof,
                    "bloc": R.nature(src)[1]}
    return res


def _blocs_poses(res):
    """Blocs d'angle et de bout posés d'après res["blocs"] : références de bloc pour build()."""
    v = res.get("v") or {}
    doc = sc.doc
    k = core.unit_factor(doc)
    sigma = -1.0 if v.get("inverser") else 1.0
    out = []
    for genre, p, d in res.get("blocs") or []:
        src = _source(v, {"angle": "bloc_angle", "debut": "bloc_debut", "fin": "bloc_fin"}[genre])
        if not src:
            continue
        xf = MO._repere(rg.Point3d(p[0], p[1], 0.0), rg.Vector3d(d[0], d[1], 0.0), rg.Vector3d.ZAxis, sigma,
                        genre == "debut")
        out.append(R.reference(MO._definition(doc, src), xf, k))
    return out


def _maillage(V, F, ferme=True):
    m = rg.Mesh()
    for x, y, z in V:
        m.Vertices.Add(x, y, z)
    for f in F:
        if len(f) == 4:
            m.Faces.AddFace(f[0], f[1], f[2], f[3])
        else:
            m.Faces.AddFace(f[0], f[1], f[2])
    m.Vertices.CombineIdentical(True, True)
    m.Faces.CullDegenerateFaces()
    m.Compact()
    m.UnifyNormals()
    if ferme:
        try:
            if m.SolidOrientation() < 0:
                m.Flip(True, True, True)
        except Exception:
            pass
    m.Unweld(math.radians(32.0), True)   # arêtes vives : coutures, angles, bouts
    m.Normals.ComputeNormals()
    return gdl_quads.reunir(m)


def _pieds(pieds):
    """Pieds par défaut (fuseau à huit pans), en attendant ceux de la branche pieds-corniches
    (docs/pieds-corniches-interface.md) : pieds = [(x, y, hauteur)]. À remplacer ici, et seulement ici."""
    V, F = [], []
    for x, y, h in pieds:
        b = len(V)
        for z, r in ((h, 0.024), (0.0, 0.014)):
            for k in range(8):
                a = math.radians(45.0 * k)
                V.append((x + r * math.cos(a), y + r * math.sin(a), z))
        for k in range(8):
            k2 = (k + 1) % 8
            F.append((b + k, b + k2, b + 8 + k2, b + 8 + k))
        for dz in (0, 8):
            for k in range(1, 7):
                F.append((b + dz, b + dz + k, b + dz + k + 1))
    return V, F


def _couleurs(values):
    c = {B.TISSU: values.get("couleur_tissu") or [122, 28, 34],
         B.STRUCTURE: values.get("couleur_structure") or [70, 45, 30],
         B.PASSEPOIL: values.get("couleur_passepoil") or [160, 50, 55],
         B.COUSSINS: values.get("couleur_coussins") or [214, 160, 60]}
    return dict((k, gdl_teintes.rgb(x, "bois" if k == B.STRUCTURE else "etoffe") if gdl_teintes.dynamique(x) else x) for k, x in c.items())


def _geometrie(values, fin):
    res = _plan(values, fin)
    out = []
    if res["refus"]:   # banquette impossible : on ne montre que la courbe
        pts = (values.get("trace") or {}).get("pts") or []
        for a, b in list(zip(pts, pts[1:]))[:400]:
            out.append((rg.LineCurve(rg.Point3d(a[0], a[1], 0), rg.Point3d(b[0], b[1], 0)), (200, 60, 40), "courbe"))
        return out
    out.extend(res.get("geo") or [])      # motif courant fait d'un bloc du dessin
    out.extend(_blocs_poses(res))         # blocs d'angle et de bout
    coul = _couleurs(values)
    for nom, c, V, F in res["pieces"]:
        rgb = coul[c]
        if nom.startswith("caisse") and values.get("caisse_tissu") and gdl_teintes.dynamique(values.get("couleur_tissu")):
            rgb = coul[B.TISSU]
        elif nom.startswith("caisse") and values.get("caisse_tissu"):
            rgb = [int(x * 0.82) for x in coul[B.TISSU]]
        out.append((_maillage(V, F, nom != "boutons"), rgb, nom))
    if res["pieds"]:
        V, F = _pieds(res["pieds"])
        out.append((_maillage(V, F), coul[B.STRUCTURE], "pieds"))
    return out


def build(values):
    """Aperçu de la fenêtre : même banquette, maillages allégés."""
    return _geometrie(values, False)


def build_fin(values):
    return _geometrie(values, True)


def _nombre(x):
    return ("%.2f" % x).replace(".", ",")


def resume(values, res=None):
    res = res or _plan(values, False)
    if res["refus"]:
        return "IMPOSSIBLE : " + res["refus"] + "."
    i = res["infos"]
    t = "Longueur %s m, profondeur %s m" % (_nombre(i["longueur"]), _nombre(i["profondeur"]))
    if i.get("bloc"):
        t += ", %d fois le bloc « %s »" % (i.get("motifs") or 0, i["bloc"])
    elif i.get("coussins_assise"):
        t += ", %d coussins d'assise" % i["coussins_assise"]
    elif i.get("motifs"):
        t += ", %d motifs" % i["motifs"]
    if i.get("coussins"):
        t += ", %d coussins posés" % i["coussins"]
    for n in res["notes"]:
        t += " ; " + n
    if res.get("bornes"):
        t += " ; " + res["bornes"]
    return t + "."


_dernier = [""]


def constrain(values, changed=""):
    v = dict(values)
    for n, (lo, hi, _pas) in B.BORNES.items():
        try:
            v[n] = max(lo, min(hi, float(v.get(n))))
        except (TypeError, ValueError):
            v[n] = lo
    v["convention"] = CONVENTION
    # un bloc désigné dans l'onglet « Blocs du dessin » passe le choix correspondant sur « Bloc du dessin… »
    for role, choix in (("bloc_courant", "motif"), ("bloc_angle", "angle"), ("bloc_debut", "debut"), ("bloc_fin", "fin")):
        if changed == role:
            if v.get(role):
                v[choix] = "bloc"
            elif v.get(choix) == "bloc":
                v[choix] = {"motif": "predefini", "angle": "arrondi"}.get(choix, "droite")
    mod = v.get("modulation")
    if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("cables") \
            and not mod.get("liens"):
        v.pop("modulation")
    v["verif"] = resume(v)
    if v["verif"] != _dernier[0] and (v["verif"].startswith("IMPOSSIBLE") or " ; " in v["verif"]):
        print("Banquette : " + v["verif"])   # une fois par réglage : le champ de la fenêtre est court
    _dernier[0] = v["verif"]
    return v


def spec(preset=None):
    tabs = _tabs()
    base = PRESETS.get(preset or "", {})
    if preset in PRESETS:     # une banquette neuve : coussins réguliers. Sans modèle (banquette déjà posée
        base = dict(base)     # dont on relit les réglages), le défaut reste le garnissage continu d'avant.
        base.setdefault("coussins_decoupe", "reguliers")
        base.setdefault("coussin_longueur", LONGUEUR_COUSSIN.get(preset, base.get("largeur_motif", 0.65)))
    for p in [q for _t, ps in tabs for q in ps]:
        if p.name in base:
            p.default = base[p.name]
    initiales = {}
    if preset in MODULATIONS:
        initiales["modulation"] = MODULATIONS[preset]()
    return {
        "id": ID, "name": "Banquette" + (" " + preset if preset else ""),
        "dialog_title": "Options de la banquette", "general": [], "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer, "habillage": lambda s: outils_habillage.banquette(s, B),
        "version": "bq" + VERSION, "valeurs_initiales": initiales, "roles": ROLES_BLOCS,
        "texte_utilisateur": lambda values: {LIEN: values.get("courbe_id") or "",
                                             "Banquette": values.get("verif") or "",
                                             BS.CLE: BS.texte(BS.releve(sc.doc, values, roles_blocs_utiles(values)))},
        "meta": {"author": "Curiosity", "comment": "Banquette générée le long d'une courbe"},
    }


def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {FAMILLE: [(nom, PREFIX + nom, None, "Essentiel", "Curiosity") for nom in MODELES]}}


# ----------------------------------------------------------------------------
# Courbe
# ----------------------------------------------------------------------------
def lire_courbe(doc, crv, sens=0):
    """Courbe Rhino -> (tracé, origine, refus). tracé : {"pts": [[x, y]…], "coins": [indices],
    "ferme": 0|1} en mètres depuis l'origine (premier point de la courbe) ; refus : texte, ou "".
    sens = 1 : courbe lue depuis sa fin (elle a été retournée par Flip depuis la pose)."""
    k = core.unit_factor(doc)
    if crv is None or not crv.IsValid:
        return None, None, "la courbe n'est pas valide"
    bb = crv.GetBoundingBox(True)
    dz = (bb.Max.Z - bb.Min.Z) / k
    if dz > 0.002:
        if not crv.IsPlanar(doc.ModelAbsoluteTolerance):
            return None, None, ("la courbe n'est pas plane (elle monte de %s m) : une banquette se pose sur une courbe "
                                "à plat ; l'aplatir avec la commande ProjectToCPlane puis recommencer" % _nombre(dz))
        return None, None, ("la courbe est plane mais pas horizontale (elle monte de %s m) : une banquette se pose "
                            "sur une courbe à plat ; l'aplatir avec la commande ProjectToCPlane puis recommencer"
                            % _nombre(dz))
    L = crv.GetLength() / k
    if L < 0.4:
        return None, None, "la courbe est trop courte (%s m) : il faut au moins 0,40 m" % _nombre(L)
    try:
        ev = rg.Intersect.Intersection.CurveSelf(crv, doc.ModelAbsoluteTolerance)
        if ev is not None and ev.Count > 0:
            return None, None, "la courbe se recoupe (%d croisement(s)) : la banquette se traverserait elle-même" % ev.Count
    except Exception:
        pass
    ok, pl = crv.TryGetPolyline()
    if not ok:
        pc = crv.ToPolyline(0.0005 * k, math.radians(3.0), 0.0, 0.0)
        if pc is None:
            return None, None, "la courbe ne peut pas être découpée en segments"
        pl = pc.ToPolyline()
    pts = []
    for p in pl:
        q = (p.X / k, p.Y / k)
        if not pts or math.hypot(q[0] - pts[-1][0], q[1] - pts[-1][1]) > 1e-5:
            pts.append(q)
    if sens:
        pts.reverse()
    retourne = False
    ferme = bool(crv.IsClosed)
    if ferme and len(pts) > 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-5:
        pts.pop()
    if len(pts) < 2 or (ferme and len(pts) < 3):
        return None, None, "la courbe est réduite à un point"
    if ferme:   # courbe fermée : assise à l'intérieur par défaut, quel que soit le sens du tracé
        aire = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts)))
        if aire < 0:
            pts = [pts[0]] + pts[:0:-1]
            retourne = True
    o = (pts[0][0], pts[0][1], bb.Min.Z / k)
    rel = [[round(x - o[0], 5), round(y - o[1], 5)] for x, y in pts]
    t = B.Trace(rel, (), ferme, 1)
    coins = [i for i in range(len(t.pts)) if abs(t.tour[i]) >= B.SEUIL_COIN]
    trace = {"pts": rel, "coins": coins, "ferme": 1 if ferme else 0}
    if retourne:
        trace["retourne"] = 1
    return trace, [round(c, 5) for c in o], ""


def _dire(texte, fenetre=True):
    print("Curiosity : " + texte)
    if fenetre:
        rs.MessageBox(texte, 0, "Banquette")


# ----------------------------------------------------------------------------
# Pose, modification, régénération
# ----------------------------------------------------------------------------
def refus_pose(doc, crv, nom):
    """Comme lire_courbe, et l'assise est calculée avec les réglages de départ : ce qui empêcherait de la poser, ou None."""
    trace, origine, refus = lire_courbe(doc, crv)
    if refus:
        return refus
    s = spec(nom)
    v = core.defaults_of(s["tabs"], s["general"])
    v.update(s.get("valeurs_initiales") or {})
    v["trace"], v["origine"], v["courbe_id"] = trace, origine, ""
    return u"un angle ou un arc est trop serré pour sa profondeur" if _plan(constrain(v), False)["refus"] else None


def creer(spec_, cid=None, values=None):
    cid = cid or rs.GetObject("Courbe déjà tracée : le fond de la banquette, côté mur", rs.filter.curve, preselect=True)
    if not cid:
        return None
    return poser(sc.doc, cid, spec_, values)


def poser(doc, cid, spec_, reglages=None, demander=True):
    """Banquette posée sur la courbe cid. reglages : valeurs imposées ; demander=False : sans fenêtre
    (essais, scripts). Rend l'identifiant de l'objet, ou None (refus expliqué)."""
    _PLAN.clear()
    obj = doc.Objects.FindId(cid) if not isinstance(cid, rdo.RhinoObject) else cid
    crv = obj.Geometry if obj is not None else None
    if not isinstance(crv, rg.Curve):
        _dire("Banquette impossible : l'objet choisi n'est pas une courbe.", demander)
        return None
    trace, origine, refus = lire_courbe(doc, crv, (reglages or {}).get("sens"))
    if refus:
        _dire("Banquette impossible : " + refus + ".", demander)
        return None
    v = core.defaults_of(spec_["tabs"], spec_["general"])
    v.update(spec_.get("valeurs_initiales") or {})
    v.update(reglages or {})
    v["trace"], v["origine"], v["courbe_id"] = trace, origine, str(obj.Id)
    v = constrain(v)
    if demander:
        v = core.ask_options(spec_, v, doc)
        if v is None or v == core.SWAP:
            return None
        v = R.resoudre_selections(doc, v, ROLES_BLOCS)
        if v is None:
            return None
        v = constrain(v)
    res = _plan(v, False)
    if res["refus"]:
        _dire("Banquette non posée : " + res["refus"] + ".", demander)
        return None
    idx, _n = core.definition_propre(doc, dict(spec_, build=build_fin), v)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, v)
    gdl_lien.lier(doc, attr, obj.Id)      # la banquette suit sa courbe
    k = core.unit_factor(doc)
    oid = gdl_lien.poser(doc, idx, rg.Transform.Translation(origine[0] * k, origine[1] * k, origine[2] * k), attr)
    doc.Views.Redraw()
    print("Banquette : " + v["verif"])
    return oid


def _courbe(doc, obj, v):
    """La courbe liée à l'objet (RhinoObject), ou None."""
    lien = obj.Attributes.GetUserString(LIEN) or obj.Attributes.GetUserString(gdl_lien.CLE_COURBE) or v.get("courbe_id") or ""
    g = gdl_lien._guid(lien)
    c = doc.Objects.FindId(g) if g is not None else None
    return c if c is not None and not c.IsDeleted and isinstance(c.Geometry, rg.Curve) else None


def _suivre(doc, crv, v, xf=None):
    """Réglages remis d'accord avec la courbe actuelle : (v mis à jour, refus). Tous les réglages sont gardés ; seuls
    changent le tracé, l'origine et, s'il le faut pour que l'assise reste où elle était, le sens de lecture
    (« sens ») et « Inverser le côté ». xf : place actuelle de l'objet (déplacé avec sa courbe, ou resté)."""
    sens = 1 if v.get("sens") else 0
    avant, o_avant = v.get("trace") or {}, v.get("origine")
    trace, origine, refus = lire_courbe(doc, crv, sens)
    if refus:
        return v, refus
    v = dict(v)
    if len(avant.get("pts") or []) > 1 and o_avant and (trace != avant or origine != o_avant):
        k = core.unit_factor(doc)
        ensemble = (xf is not None and math.hypot(xf.M03 / k - origine[0], xf.M13 / k - origine[1]) < 0.001
                    and math.hypot(origine[0] - o_avant[0], origine[1] - o_avant[1]) > 0.001)
        if not ensemble and B.retournee(avant, o_avant, trace, origine):
            sens = 1 - sens
            trace, origine, refus = lire_courbe(doc, crv, sens)
            v["sens"] = sens
        else:
            reflet = B.miroir(avant, trace)
            retourne = xf is not None and xf.M00 * xf.M11 - xf.M01 * xf.M10 < 0     # l'objet est passé au miroir aussi
            if reflet is None:      # ligne droite : seul l'objet le dit
                reflet = retourne
            elif reflet and not retourne:   # un point tiré peut donner la même forme qu'un miroir : des sommets sont restés
                reflet = not B.reste_en_place(avant, o_avant, trace, origine)
            v["inverser"] = B.cote_garde(v.get("inverser"), avant, trace, reflet)
    v["trace"], v["origine"] = trace, origine
    return v, ""


def _relire(doc, obj, v):
    """Tracé relu sur la courbe liée à l'objet : (v mis à jour, courbe trouvée, refus)."""
    c = _courbe(doc, obj, v)
    if c is None:
        return v, False, ""
    v, refus = _suivre(doc, c.Geometry, v, obj.InstanceXform)
    return v, True, refus


def _regenerer(doc, obj, spec_, v, relier=True):
    """Géométrie refaite dans la définition de l'objet, puis objet remis à l'origine de sa courbe, en gardant son
    identifiant. relier : la courbe a été relue sans refus, l'objet la suit désormais (son empreinte est notée)."""
    sp = dict(spec_, build=build_fin)
    idef = obj.InstanceDefinition
    refs = idef.GetReferences(0)
    if idef.Name.startswith(ID + " ") and (refs is None or len(refs) <= 1):
        idx = idef.Index
        geoms, attrs = core.geometries(doc, sp, v)
        doc.InstanceDefinitions.ModifyGeometry(idx, geoms, attrs)
    else:                                       # définition partagée (objet copié) : l'objet reçoit la sienne
        idx, _n = core.definition_propre(doc, sp, v)
    attr = obj.Attributes.Duplicate()
    core._tag(attr, spec_, v)
    c = _courbe(doc, obj, v) if relier else None
    if c is not None:
        gdl_lien.lier(doc, attr, c.Id)
    xf, o = obj.InstanceXform, v.get("origine")
    if o and c is not None:                     # sans courbe (effacée, ou copie faite sans elle), elle reste où elle est
        k = core.unit_factor(doc)
        xf = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
    oid = gdl_lien._remplacer(doc, obj, idx, xf, attr)
    doc.Views.Redraw()
    return oid


# ----------------------------------------------------------------------------
# Lien courbe -> banquette (rhino/gdl_lien.py)
# ----------------------------------------------------------------------------
def spec_lien(_values):
    return spec()


def _reglages(obj):
    sp = spec()
    v = core.defaults_of(sp["tabs"], sp["general"])
    v.update(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))
    return sp, v


def separer_copie(doc, obj, mouvement, courbe):
    """Copie d'une banquette (gdl_lien.separer_copies) : son tracé est désormais celui de la courbe copiée avec elle."""
    if courbe is None:
        return True
    _sp, v = _reglages(obj)
    v, refus = _suivre(doc, doc.Objects.FindId(courbe).Geometry, v, obj.InstanceXform)
    if refus:
        return False
    a = obj.Attributes.Duplicate()
    a.SetUserString(core.USER_PARAMS, json.dumps(v, sort_keys=True, ensure_ascii=not core.IRONPYTHON))
    doc.Objects.ModifyAttributes(obj.Id, a, True)
    return True


def regenerer_lien(doc, obj, crv):
    """La courbe de la banquette a changé : (True, identifiant) ou (False, raison) ; refusée, elle reste telle quelle."""
    _PLAN.clear()
    sp, v = _reglages(obj)
    v, refus = _suivre(doc, crv, v, obj.InstanceXform)
    if not refus:
        v = constrain(v)
        refus = _plan(v, False)["refus"]
    if refus:
        return False, u"banquette, " + refus
    return True, _regenerer(doc, obj, sp, v)


# ----------------------------------------------------------------------------
# Blocs sources : la banquette retient l'empreinte de ses blocs (gdl_bloc_source) et se refait
# quand l'un d'eux a été retouché (BlockEdit)
NOM_OBJET = u"Banquette"
LIBELLES_ROLES = {"bloc_courant": u"motif courant", "bloc_angle": u"angle", "bloc_debut": u"début",
                  "bloc_fin": u"fin"}


def roles_blocs_utiles(values):
    """Les rôles dont le bloc sert vraiment : un bloc désigné mais remplacé par un choix prédéfini ne compte pas."""
    return [role for role, choix in (("bloc_courant", "motif"), ("bloc_angle", "angle"), ("bloc_debut", "debut"),
                                     ("bloc_fin", "fin")) if values.get(choix) == "bloc"]


def refaire_blocs(doc, obj):
    """Banquette refaite depuis ses blocs actuels, tous ses réglages gardés, sa courbe relue.
    Rend (identifiant, "") ou (None, raison) ; dans ce cas rien n'est touché."""
    _PLAN.clear()
    sp = spec()
    v = core.defaults_of(sp["tabs"], sp["general"])
    v.update(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))
    manque = [BS.nom_de(v.get(r)) for r in roles_blocs_utiles(v) if not _source(v, r)]
    if manque:
        return None, u"le bloc « %s » n'existe plus dans le fichier" % manque[0]
    v2, trouvee, refus = _relire(doc, obj, v)
    if trouvee and not refus:
        v = v2
    v = constrain(v)
    res = _plan(v, False)
    if res["refus"]:
        return None, res["refus"]
    return _regenerer(doc, obj, sp, v, trouvee and not refus), ""


def mettre_a_jour_blocs(objet=None, doc=None):
    """« Mettre à jour depuis le bloc ». objet : identifiant d'une banquette posée (None : toutes celles
    du document). Rend le résultat de gdl_bloc_source.mettre_a_jour ; sa clé "phrase" dit ce qui a été
    fait, « rien n'a changé » compris."""
    doc = doc or sc.doc
    return BS.mettre_a_jour(doc, None if objet is None else [objet])


def etat_blocs(objet, doc=None):
    """{rôle: "inchangé" | "modifié" | "disparu" | "inconnu"} d'une banquette posée (pour griser le bouton)."""
    doc = doc or sc.doc
    obj = doc.Objects.FindId(objet if isinstance(objet, System.Guid) else System.Guid(str(objet)))
    return BS.etat(doc, obj)[0] if obj is not None else {}


def modifier(oid, choisir_type=None):
    """Options d'une banquette posée (commande Curiosity, banquette sélectionnée) : la courbe est relue."""
    doc = sc.doc
    _PLAN.clear()     # un bloc source a pu être retouché depuis le dernier calcul
    obj = doc.Objects.FindId(oid)
    sp = spec()
    v = core.defaults_of(sp["tabs"], sp["general"])
    v.update(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))
    v, trouvee, refus = _relire(doc, obj, v)
    if not trouvee:
        print("Banquette : sa courbe n'existe plus ; elle garde le tracé relevé à la pose.")
    elif refus:
        print("Banquette : courbe actuelle inutilisable (" + refus + ") ; elle garde le tracé précédent.")
    import gdl_blocs_fenetre
    blocs = gdl_blocs_fenetre.pour(doc, oid)
    sp, v, remplacee = core.options_ou_type(sp, constrain(v), doc, choisir_type, blocs)
    if v is None:
        return remplacee
    if blocs is not None and blocs.refait:
        obj = doc.Objects.FindId(blocs.oid)
    v = R.resoudre_selections(doc, v, ROLES_BLOCS)
    if v is None:
        return None
    v = constrain(v)
    res = _plan(v, False)
    if res["refus"]:
        _dire("Banquette non modifiée : " + res["refus"] + ".")
        return None
    oid = _regenerer(doc, obj, sp, v, trouvee and not refus)
    import gdl_coussin
    gdl_coussin.suivre_supports(doc)          # ceux qui sont posés dessus
    rs.SelectObject(oid)
    return oid


def recalculer(doc, curve_ids=None, forcer=False):
    """Banquettes dont la courbe a changé (ou liées aux courbes curve_ids), même posées avant le lien commun
    (rhino/banquette_maj.py). Rend le nombre de banquettes refaites."""
    ids = set(str(i).lower() for i in curve_ids) if curve_ids else None
    n = 0
    for o in list(doc.Objects):
        if not isinstance(o, rdo.InstanceObject) or o.Attributes.GetUserString(core.USER_ID) != ID:
            continue
        _sp, v = _reglages(o)
        c = _courbe(doc, o, v)
        if c is None or (ids is not None and str(c.Id).lower() not in ids):
            continue
        v2, refus = _suivre(doc, c.Geometry, v, o.InstanceXform)
        if not refus and not forcer and v2.get("trace") == v.get("trace") and v2.get("origine") == v.get("origine"):
            continue
        ok, info = regenerer_lien(doc, o, c.Geometry)
        if ok:
            n += 1
        else:
            print("Curiosity : objet non régénéré, impossible : %s. Annulez (Ctrl+Z) ou corrigez la courbe." % info)
    return n
