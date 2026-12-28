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
import banquette_plan as B

ID = "BANQUETTE"
PREFIX = ID + ":"
CATEGORIE = "Banquettes"
FAMILLE = "Banquette sur une courbe"
LIEN = "Curiosity Courbe"      # texte utilisateur : identifiant de la courbe qui pilote l'objet
ROLE = "banquette"             # rôle des réglages dans la modulation
# Version de la géométrie : à monter à chaque correction.
VERSION = "2"

FIXES = ("hauteur_socle", "retrait_socle", "hauteur_assise", "epaisseur_coussin")
M.LIBELLES.update({"hauteur_dossier": "hauteur du dossier", "profondeur_assise": "profondeur d'assise",
                   "epaisseur_dossier": "épaisseur du dossier", "inclinaison": "inclinaison du dossier",
                   "largeur_motif": "rythme", "relief": "relief"})

MOTIFS_DOSSIER = [("lisse", "Lisse"), ("cannelures", "Cannelures verticales"),
                  ("capitonne", "Capitonnage en losanges"), ("coussins", "Coussins séparés par des coutures")]
MOTIFS_ASSISE = [("lisse", "Lisse"), ("coussins", "Coussins séparés par des coutures"),
                 ("cannelures", "Bourrelets en travers")]
ANGLES = [("onglet", "Coupe d'onglet"), ("arrondi", "Arrondi (rayon réglable)"),
          ("module", "Module d'angle plein (pièce d'angle à part)"),
          ("dossier", "Assise continue, dossier interrompu")]
BOUTS = [("droite", "Coupe droite"), ("joue", "Joue pleine"), ("accoudoir", "Accoudoir"),
         ("retour", "Retour arrondi"), ("sifflet", "Dossier qui descend en sifflet")]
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
        "boutons": 1, "passepoil": 1, "caisse_tissu": 1, "angle": "onglet", "debut": "joue", "fin": "joue",
        "couleur_tissu": [122, 28, 34], "couleur_structure": [70, 45, 30], "couleur_passepoil": [160, 50, 55]},
    "Art déco cannelée": {
        "hauteur_assise": 0.45, "profondeur_assise": 0.52, "hauteur_dossier": 0.95, "epaisseur_dossier": 0.11,
        "inclinaison": 10.0, "epaisseur_coussin": 0.13, "appui": "plinthe", "hauteur_socle": 0.08, "retrait_socle": 0.03,
        "motif_dossier": "cannelures", "motif_assise": "lisse", "largeur_motif": 0.11, "relief": 0.03,
        "boutons": 0, "passepoil": 1, "caisse_tissu": 1, "angle": "arrondi", "rayon": 0.25,
        "debut": "retour", "fin": "retour",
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
        "debut": "retour", "fin": "retour",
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
        "boutons": 0, "passepoil": 1, "caisse_tissu": 1, "angle": "module", "debut": "joue", "fin": "joue",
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
    return [
        ("Forme", [
            P("verif", "Résultat (calculé)", "string", ""),
            P("inverser", "Assise de l'autre côté de la courbe", "bool", 0),
            P("hauteur_assise", "Hauteur d'assise", "length", 0.45, 0.25, 0.70),
            P("profondeur_assise", "Profondeur d'assise", "length", 0.50, *_b("profondeur_assise")),
            P("hauteur_dossier", "Hauteur du dossier (depuis le sol)", "length", 1.00, *_b("hauteur_dossier")),
            P("epaisseur_dossier", "Épaisseur du dossier en tête", "length", 0.10, *_b("epaisseur_dossier")),
            P("inclinaison", "Inclinaison du dossier (degrés)", "real", 8.0, *_b("inclinaison")),
            P("epaisseur_coussin", "Épaisseur du coussin d'assise", "length", 0.12, 0.03, 0.30),
            P("appui", "Appui au sol", "choice", "plinthe", options=APPUIS),
            P("hauteur_socle", "Hauteur du socle ou des pieds", "length", 0.10, 0.0, 0.35),
            core.avance(P("retrait_socle", "Retrait du socle (négatif : socle débordant)", "length", 0.04, -0.15, 0.25)),
            core.avance(P("pieds_entraxe", "Écart maximal entre pieds", "length", 0.90, 0.30, 2.50)),
        ]),
        ("Garnissage", [
            P("motif_dossier", "Dossier", "choice", "lisse", options=MOTIFS_DOSSIER),
            P("motif_assise", "Assise", "choice", "lisse", options=MOTIFS_ASSISE),
            P("largeur_motif", "Rythme : largeur d'une cannelure, d'un losange ou d'un coussin", "length", 0.12,
              *_b("largeur_motif")),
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
            core.avance(P("caisse_tissu", "Caisse sous l'assise habillée de tissu", "bool", 1)),
        ]),
        ("Angles et bouts", [
            P("angle", "Aux angles de la courbe", "choice", "onglet", options=ANGLES),
            P("rayon", "Rayon de l'arrondi (ligne la plus serrée)", "length", 0.30, 0.02, 3.0),
            P("retrait_dossier", "Dossier interrompu : distance à l'angle", "length", 0.50, 0.02, 3.0),
            P("debut", "Début de la courbe", "choice", "droite", options=BOUTS),
            P("fin", "Fin de la courbe", "choice", "droite", options=BOUTS),
            core.avance(P("joue_epaisseur", "Épaisseur d'une joue", "length", 0.04, 0.01, 0.20)),
            core.avance(P("accoudoir_largeur", "Largeur d'un accoudoir", "length", 0.14, 0.04, 0.40)),
            core.avance(P("accoudoir_hauteur", "Hauteur d'un accoudoir au-dessus de l'assise", "length", 0.20, 0.05, 0.60)),
            core.avance(P("sifflet_longueur", "Longueur du sifflet", "length", 0.60, 0.05, 3.0)),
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


def _plan(values, fin):
    """Plan calculé (gardé pour le dernier réglage : la fenêtre le demande deux fois par changement)."""
    v = dict(values)
    v.pop("verif", None)
    cle = json.dumps(v, sort_keys=True, default=str, ensure_ascii=not core.IRONPYTHON) + ("|fin" if fin else "|apercu")
    if _PLAN.get("cle") != cle:
        M.remettre_bornes()
        v["_module"] = modulee(values)
        _PLAN["res"] = B.plan(v, evaluateur(values), fin)
        _PLAN["res"]["bornes"] = M.message_bornes()
        _PLAN["cle"] = cle
    return _PLAN["res"]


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
    return m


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
    return c


def _geometrie(values, fin):
    res = _plan(values, fin)
    out = []
    if res["refus"]:   # banquette impossible : on ne montre que la courbe
        pts = (values.get("trace") or {}).get("pts") or []
        for a, b in list(zip(pts, pts[1:]))[:400]:
            out.append((rg.LineCurve(rg.Point3d(a[0], a[1], 0), rg.Point3d(b[0], b[1], 0)), (200, 60, 40), "courbe"))
        return out
    coul = _couleurs(values)
    for nom, c, V, F in res["pieces"]:
        rgb = coul[c]
        if nom.startswith("caisse") and values.get("caisse_tissu"):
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
    if i.get("motifs"):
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
    for p in [q for _t, ps in tabs for q in ps]:
        if p.name in base:
            p.default = base[p.name]
    initiales = {}
    if preset in MODULATIONS:
        initiales["modulation"] = MODULATIONS[preset]()
    return {
        "id": ID, "name": "Banquette" + (" " + preset if preset else ""),
        "dialog_title": "Options de la banquette", "general": [], "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer,
        "version": "bq" + VERSION, "modulation": cibles, "valeurs_initiales": initiales,
        "texte_utilisateur": lambda values: {LIEN: values.get("courbe_id") or "",
                                             "Banquette": values.get("verif") or ""},
        "meta": {"author": "Curiosity", "comment": "Banquette générée le long d'une courbe"},
    }


def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {FAMILLE: [(nom, PREFIX + nom, None, "Essentiel", "Curiosity") for nom in MODELES]}}


# ----------------------------------------------------------------------------
# Courbe
# ----------------------------------------------------------------------------
def lire_courbe(doc, crv):
    """Courbe Rhino -> (tracé, origine, refus). tracé : {"pts": [[x, y]…], "coins": [indices],
    "ferme": 0|1} en mètres depuis l'origine (premier point de la courbe) ; refus : texte, ou ""."""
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
    o = (pts[0][0], pts[0][1], bb.Min.Z / k)
    rel = [[round(x - o[0], 5), round(y - o[1], 5)] for x, y in pts]
    t = B.Trace(rel, (), ferme, 1)
    coins = [i for i in range(len(t.pts)) if abs(t.tour[i]) >= B.SEUIL_COIN]
    return {"pts": rel, "coins": coins, "ferme": 1 if ferme else 0}, [round(c, 5) for c in o], ""


def _dire(texte, fenetre=True):
    print("Curiosity : " + texte)
    if fenetre:
        rs.MessageBox(texte, 0, "Banquette")


# ----------------------------------------------------------------------------
# Pose, modification, régénération
# ----------------------------------------------------------------------------
def creer(spec_):
    cid = rs.GetObject("Courbe déjà tracée : le fond de la banquette, côté mur", rs.filter.curve, preselect=True)
    if not cid:
        return None
    return poser(sc.doc, cid, spec_)


def poser(doc, cid, spec_, reglages=None, demander=True):
    """Banquette posée sur la courbe cid. reglages : valeurs imposées ; demander=False : sans fenêtre
    (essais, scripts). Rend l'identifiant de l'objet, ou None (refus expliqué)."""
    obj = doc.Objects.FindId(cid) if not isinstance(cid, rdo.RhinoObject) else cid
    crv = obj.Geometry if obj is not None else None
    if not isinstance(crv, rg.Curve):
        _dire("Banquette impossible : l'objet choisi n'est pas une courbe.", demander)
        return None
    trace, origine, refus = lire_courbe(doc, crv)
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
        v = constrain(v)
    res = _plan(v, False)
    if res["refus"]:
        _dire("Banquette non posée : " + res["refus"] + ".", demander)
        return None
    idx, _n = core.definition_propre(doc, dict(spec_, build=build_fin), v)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, v)
    k = core.unit_factor(doc)
    oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(origine[0] * k, origine[1] * k, origine[2] * k), attr)
    doc.Views.Redraw()
    print("Banquette : " + v["verif"])
    return oid


def _relire(doc, obj, v):
    """Tracé relu sur la courbe liée à l'objet : (v mis à jour, courbe trouvée, refus)."""
    lien = obj.Attributes.GetUserString(LIEN) or v.get("courbe_id") or ""
    try:
        c = doc.Objects.FindId(System.Guid(lien)) if lien else None
    except Exception:
        c = None
    if c is None or not isinstance(c.Geometry, rg.Curve):
        return v, False, ""
    trace, origine, refus = lire_courbe(doc, c.Geometry)
    if refus:
        return v, True, refus
    v = dict(v)
    v["trace"], v["origine"] = trace, origine
    return v, True, ""


def _regenerer(doc, obj, spec_, v):
    """Géométrie refaite dans la définition de l'objet (l'objet et son identifiant sont gardés), puis
    objet remis à l'origine de sa courbe."""
    oid = obj.Id
    sp = dict(spec_, build=build_fin)
    if not core.modifier_sur_place(doc, obj, sp, v):   # définition partagée (objet copié) : la sienne
        idx, _n = core.definition_propre(doc, sp, v)
        attr = obj.Attributes.Duplicate()
        core._tag(attr, spec_, v)
        xf = obj.InstanceXform
        doc.Objects.Delete(obj, True)
        oid = doc.Objects.AddInstanceObject(idx, xf, attr)
    obj = doc.Objects.FindId(oid)
    o = v.get("origine")
    if o and obj is not None:
        k = core.unit_factor(doc)
        cible = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
        ok, inv = obj.InstanceXform.TryGetInverse()
        if ok and obj.InstanceXform != cible:
            doc.Objects.Transform(oid, rg.Transform.Multiply(cible, inv), True)
    doc.Views.Redraw()
    return oid


def modifier(oid):
    """Options d'une banquette posée (commande Curiosity, banquette sélectionnée) : la courbe est relue."""
    doc = sc.doc
    obj = doc.Objects.FindId(oid)
    sp = spec()
    v = core.defaults_of(sp["tabs"], sp["general"])
    v.update(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))
    v, trouvee, refus = _relire(doc, obj, v)
    if not trouvee:
        print("Banquette : sa courbe n'existe plus ; elle garde le tracé relevé à la pose.")
    elif refus:
        print("Banquette : courbe actuelle inutilisable (" + refus + ") ; elle garde le tracé précédent.")
    v = core.ask_options(sp, constrain(v), doc)
    if v is None or v == core.SWAP:
        return None
    v = constrain(v)
    res = _plan(v, False)
    if res["refus"]:
        _dire("Banquette non modifiée : " + res["refus"] + ".")
        return None
    oid = _regenerer(doc, obj, sp, v)
    rs.SelectObject(oid)
    return oid


def recalculer(doc, curve_ids=None, forcer=False):
    """Banquettes dont la courbe a changé (ou liées aux courbes curve_ids) : tracé relu, géométrie
    régénérée sur place. Rend le nombre de banquettes régénérées."""
    ids = set(str(i).lower() for i in curve_ids) if curve_ids else None
    sp = spec()
    n = 0
    for o in list(doc.Objects):
        if not isinstance(o, rdo.InstanceObject) or o.Attributes.GetUserString(core.USER_ID) != ID:
            continue
        lien = (o.Attributes.GetUserString(LIEN) or "").lower()
        if ids is not None and lien not in ids:
            continue
        v = core.defaults_of(sp["tabs"], sp["general"])
        v.update(json.loads(o.Attributes.GetUserString(core.USER_PARAMS) or "{}"))
        v2, trouvee, refus = _relire(doc, o, v)
        if not trouvee:
            continue
        if refus:
            print("Curiosity : banquette non recalculée : " + refus + ". Annuler (Ctrl+Z) ou corriger la courbe.")
            continue
        if not forcer and v2.get("trace") == v.get("trace") and v2.get("origine") == v.get("origine"):
            continue
        v2 = constrain(v2)
        res = _plan(v2, False)
        if res["refus"]:   # la banquette garde sa forme précédente plutôt qu'une forme fausse
            print("Curiosity : banquette non recalculée : " + res["refus"] + ". Annuler (Ctrl+Z) ou corriger la courbe.")
            continue
        _regenerer(doc, o, sp, v2)
        n += 1
    return n
