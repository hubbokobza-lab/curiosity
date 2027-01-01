# -*- coding: utf-8 -*-
"""Générateur de cadre : cadre à baguette ou sous-verre à pinces, passe-partout, verre, image.

Entrée : un rectangle déjà tracé (il donne le format hors tout et la position) ; à défaut, un point
au mur. Le cadre est UN objet Curiosity (un bloc) : la commande Curiosity, cadre sélectionné, rouvre
ses réglages ; si son rectangle a changé entre-temps, le cadre le suit (voir resynchroniser).

Repère local, en mètres : x vers la droite, z vers le haut, mur dans le plan y = 0, face du cadre
vers les y négatifs (on le voit de face dans la vue Face de Rhino). Origine : centre du cadre, au mur.

Pièces (5 au plus pour un cadre à baguette) : la baguette (un solide fermé, quatre côtés d'onglet),
le dos, l'image (un maillage d'un seul quadrilatère, texturé), le passe-partout (un solide, biseauté),
le verre (une surface). Les matériaux sont des matériaux Rhino (bois avec veinage, laques, métaux,
verre) ; l'image est un matériau à texture, recadrée par les coordonnées de texture du quadrilatère :
elle remplit la vue sans être déformée.

Interface pour les dispositions (docs/generateur-cadres.md, § Disposition) :
    encombrement(largeur, hauteur, reglages) -> (largeur, hauteur, profondeur) hors tout, en mètres
    fabriquer(doc, largeur, hauteur, reglages=None, rang=0) -> dict (définition de bloc, encombrement…)
    poser(doc, plan, largeur, hauteur, reglages=None, rang=0, courbe=None) -> identifiant de l'objet
"""
from __future__ import division, print_function, absolute_import
import os, sys, json, math
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
from System.Drawing import Color
import gdl_core as core
import gdl_lien
import gdl_matieres
import gdl_teintes
import gdl_suivi_courbe
import gdl_cadre_images as IMG
import outils_habillage
import gdl_maillage_leger
import gdl_quads

ID = "CADRE"
PREFIX = ID + ":"
CATEGORIE = "Cadres et tableaux"
PROVENANCE = "Curiosity"
VERSION = "2"
COURBE = "Curiosity Courbe"        # texte utilisateur : identifiant du rectangle qui porte le cadre
TOL = 1e-6

# code, libellé, largeur, hauteur (portrait), en mètres
FORMATS = [("10x15", "10 × 15 cm", 0.10, 0.15), ("13x18", "13 × 18 cm", 0.13, 0.18),
           ("18x24", "18 × 24 cm", 0.18, 0.24), ("a4", "21 × 29,7 cm (A4)", 0.21, 0.297),
           ("24x30", "24 × 30 cm", 0.24, 0.30), ("30x40", "30 × 40 cm", 0.30, 0.40),
           ("a3", "29,7 × 42 cm (A3)", 0.297, 0.42), ("40x50", "40 × 50 cm", 0.40, 0.50),
           ("50x70", "50 × 70 cm", 0.50, 0.70), ("60x80", "60 × 80 cm", 0.60, 0.80),
           ("70x100", "70 × 100 cm", 0.70, 1.00), ("c30", "30 × 30 cm (carré)", 0.30, 0.30),
           ("c50", "50 × 50 cm (carré)", 0.50, 0.50)]
LIBRE = "libre"
TYPES = [("baguette", "Cadre à baguette"), ("sousverre", "Sous-verre à pinces"),
         ("toile", "Toile sans cadre (châssis épais, image retournée sur les chants)")]
FORMES = [("rectangle", "Rectangulaire"), ("ovale", "Ronde ou ovale (inscrite dans le format)")]
MIROIR = "miroir"   # « motif » : un miroir à la place de l'image
SEGMENTS = 96       # facettes d'un cadre rond ou ovale
# Profils de baguette. Références : baguette plate des cadres d'atelier (Nielsen, chêne ou alu) ;
# caisse américaine des toiles sur châssis ; doucine des encadrements classiques ; baguette dorée à
# gorge (cadre « à canaux » Louis XVI simplifié) ; jonc demi-rond des années 50 ; gradins Art déco
# (cadres à ressauts des années 30).
PROFILS = [("plat", "Plat"), ("caisse", "Caisse américaine"), ("doucine", "Doucine"),
           ("gorge", "Dorée à gorge"), ("jonc", "Jonc (demi-rond)"), ("gradins", "Art déco à gradins")]
# code, libellé, couleur, genre (bois, laque, metal), rugosité
FINITIONS = [("chene", "Chêne", (196, 160, 110), "bois", 0.6), ("noyer", "Noyer", (98, 66, 44), "bois", 0.5),
             ("noir", "Noir", (28, 28, 28), "laque", 0.45), ("blanc", "Blanc", (240, 238, 232), "laque", 0.5),
             ("laiton", "Laiton", (181, 150, 80), "metal", 0.35), ("dore", "Doré", (212, 175, 55), "metal", 0.22)]
PP_COULEURS = [("blanc", "Blanc cassé", (245, 243, 236)), ("ivoire", "Ivoire", (236, 226, 200)),
               ("gris", "Gris", (150, 150, 148)), ("noir", "Noir", (30, 30, 30))]
COTES = [("hors", "Dimensions hors tout du cadre"), ("feuille", "Dimensions de la feuille (le cadre s'ajoute autour)")]

# Bornes et pas des réglages modulables : (minimum, maximum, pas). Les deux derniers sont des rangs
# dans FORMATS et FINITIONS (valeurs discrètes : pas de 1).
BORNES = {"baguette_largeur": (0.01, 0.12, 0.005), "pp_largeur": (0.0, 0.20, 0.005),
          "format": (0, len(FORMATS) - 1, 1), "finition": (0, len(FINITIONS) - 1, 1)}
PROFONDEUR = (0.015, 0.10)
FEUILLURE = 0.006     # recouvrement de la feuille par la baguette
JEU = 0.0004

PRESETS = {
    "Baguette chêne": {},
    "Baguette noire, grand passe-partout": {"finition": "noir", "baguette_largeur": 0.02, "pp_largeur": 0.09,
                                            "pp_bas": 0.02, "format": "50x70", "largeur": 0.50, "hauteur": 0.70},
    "Sous-verre à pinces": {"type": "sousverre", "pp": 0},
    "Caisse américaine": {"profil": "caisse", "finition": "noyer", "baguette_largeur": 0.02,
                          "baguette_profondeur": 0.04, "pp": 0, "verre": 0, "motif": "peinture"},
    "Dorée à gorge": {"profil": "gorge", "finition": "dore", "baguette_largeur": 0.06,
                      "baguette_profondeur": 0.04, "pp": 0, "motif": "peinture"},
    "Doucine noyer": {"profil": "doucine", "finition": "noyer", "baguette_largeur": 0.045,
                      "baguette_profondeur": 0.03},
    "Jonc laiton": {"profil": "jonc", "finition": "laiton", "baguette_largeur": 0.015,
                    "baguette_profondeur": 0.018, "motif": "photo"},
    "Art déco à gradins": {"profil": "gradins", "finition": "noir", "baguette_largeur": 0.05,
                           "baguette_profondeur": 0.035, "pp_couleur": "ivoire", "motif": "affiche"},
    "Toile sans cadre": {"type": "toile", "baguette_profondeur": 0.04, "pp": 0, "verre": 0, "motif": "abstrait",
                         "format": "50x70", "largeur": 0.50, "hauteur": 0.70},
    "Miroir ovale doré": {"forme": "ovale", "profil": "gorge", "finition": "dore", "baguette_largeur": 0.05,
                          "baguette_profondeur": 0.035, "pp": 0, "verre": 0, "motif": MIROIR,
                          "format": "50x70", "largeur": 0.50, "hauteur": 0.70},
    "Cadre rond laiton": {"forme": "ovale", "profil": "jonc", "finition": "laiton", "baguette_largeur": 0.015,
                          "baguette_profondeur": 0.018, "pp": 0, "motif": "botanique",
                          "format": "c30", "largeur": 0.30, "hauteur": 0.30},
}
ORDRE_PRESETS = ["Baguette chêne", "Baguette noire, grand passe-partout", "Sous-verre à pinces",
                 "Caisse américaine", "Dorée à gorge", "Doucine noyer", "Jonc laiton", "Art déco à gradins",
                 "Toile sans cadre", "Miroir ovale doré", "Cadre rond laiton"]


def _f(values, nom, defaut=0.0):
    try:
        v = values.get(nom)
        return defaut if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return defaut


def _format(code):
    for f in FORMATS:
        if f[0] == code:
            return f
    return None


def _finition(code):
    if gdl_teintes.dynamique(code):            # teinte libre ou image : son matériau vient de gdl_matieres
        return code, "", gdl_teintes.rgb(code, "laque"), "teinte", 0.45
    for f in FINITIONS:
        if f[0] == code:
            return f
    return FINITIONS[0]


# ----------------------------------------------------------------------------
# Fenêtre de réglages
# ----------------------------------------------------------------------------
class ChoixFichier(object):
    """Fabrique du champ « Fichier image » (ou « Dossier d'images ») : chemin et bouton « Choisir… »."""
    dossier, reglage = False, "motif"       # un dossier plutôt qu'un fichier ; réglage qui rend le champ utile

    @staticmethod
    def pour_dossier(reglage):
        class Genre(ChoixFichier):
            pass
        Genre.dossier, Genre.reglage = True, reglage
        return lambda dlg, p, v: ChoixFichier.creer(dlg, p, v, Genre)

    @staticmethod
    def creer(dlg, p, v, genre=None):
        import Eto.Forms as ef
        import Eto.Drawing as ed
        import gdl_fenetre as F
        genre = genre or ChoixFichier

        class Champ(ef.Panel):
            def configurer(self, v):
                self.signaler = None
                self.texte = ef.TextBox()
                self.texte.Text = v or ""
                self.texte.Width = 190
                self.texte.PlaceholderText = "Aucun dossier" if genre.dossier else "Aucun fichier"
                self.texte.TextChanged += F._sans_plantage(lambda s, e: self.signaler and self.signaler(None, None))
                btn = ef.Button()
                btn.Text = "Choisir…"
                btn.Click += F._sans_plantage(self._choisir)
                lay = ef.DynamicLayout()
                lay.Spacing = ed.Size(4, 4)
                lay.AddRow(self.texte, btn)
                self.Content = lay
                return self

            def valeur(self):
                return self.texte.Text or ""

            def definir(self, v):
                if (v or "") != (self.texte.Text or ""):
                    self.texte.Text = v or ""

            def actualiser(self, vals):
                self.Enabled = vals.get(genre.reglage) == (IMG.DOSSIER if genre.dossier else IMG.FICHIER)

            def _choisir(self, sender, e):
                if genre.dossier:
                    d = ef.SelectFolderDialog()
                    d.Title = "Dossier d'images des tableaux (JPEG ou PNG)"
                    if d.ShowDialog(self.ParentWindow) == ef.DialogResult.Ok:
                        self.texte.Text = d.Directory
                    return
                d = ef.OpenFileDialog()
                d.Title = "Image du cadre (JPEG ou PNG)"
                d.Filters.Add(ef.FileFilter("Images", ".jpg", ".jpeg", ".png"))
                if d.ShowDialog(self.ParentWindow) == ef.DialogResult.Ok:
                    self.texte.Text = d.FileName
        return Champ().configurer(v)


def _tabs():
    P = core.P
    fichier = P("fichier", "Fichier image", "widget", "", options=ChoixFichier.creer)
    return [
        ("Cadre", [
            P("type", "Type", "choice", "baguette", options=TYPES),
            P("forme", "Forme (cadre à baguette)", "choice", "rectangle", options=FORMES),
            P("profil", "Profil de la baguette", "choice", "plat", options=PROFILS),
            P("baguette_largeur", "Largeur de la baguette", "length", 0.03, BORNES["baguette_largeur"][0], 0.15),
            P("baguette_profondeur", "Profondeur de la baguette", "length", 0.025, PROFONDEUR[0], PROFONDEUR[1]),
            gdl_teintes.marquer(P("finition", "Finition", "choice", "chene", options=[(c, l) for c, l, _r, _g, _q in FINITIONS]), FINITIONS),
            P("verre", "Verre", "bool", 1),
        ]),
        ("Passe-partout", [
            P("pp", "Passe-partout", "bool", 1),
            P("pp_largeur", "Largeur du passe-partout", "length", 0.05, 0.0, 0.30),
            P("pp_bas", "Supplément en bas (image décentrée vers le haut)", "length", 0.0, 0.0, 0.20),
            gdl_teintes.marquer(P("pp_couleur", "Couleur du carton", "choice", "blanc", options=[(c, l) for c, l, _r in PP_COULEURS]), PP_COULEURS),
        ]),
        ("Image", [
            P("motif", "Motif", "choice", IMG.TOUS,
              options=[(IMG.TOUS, "Au hasard, tous motifs")] + list(IMG.MOTIFS) +
                      [(IMG.DOSSIER, "Mon dossier d'images…"), (IMG.FICHIER, "Mon fichier…"), (MIROIR, "Miroir (à la place de l'image)"),
                       (IMG.AUCUNE, "Aucune image")]),
            P("graine", "Tirage n° (change l'image tirée)", "int", 1, 1, 9999),
            fichier,
            P("dossier", "Dossier d'images", "widget", "", options=ChoixFichier.pour_dossier("motif")),
            core.avance(P("retourner", "Retourner le cadre (face de l'autre côté)", "bool", 0)),
        ]),
    ]


def _general():
    P = core.P
    return [
        P("format", "Format", "choice", "30x40", options=[(c, l) for c, l, _w, _h in FORMATS] + [(LIBRE, "Sur mesure")]),
        P("orientation", "Orientation", "choice", "portrait", options=[("portrait", "Portrait"), ("paysage", "Paysage")]),
        P("largeur", "Largeur", "length", 0.30, 0.05, 3.0),
        P("hauteur", "Hauteur", "length", 0.40, 0.05, 3.0),
        P("cote", "Ces dimensions sont", "choice", "hors", options=COTES),
    ]


def contraindre(values, changed=""):
    """Cohérence des réglages : format et orientation <-> largeur et hauteur ; passe-partout qui
    laisse une vue ; image tirée (values["image"]) selon le motif, la graine et la forme de la vue."""
    v = dict(values)
    f = _format(v.get("format"))
    if changed in ("largeur", "hauteur"):
        w, h = _f(v, "largeur", 0.3), _f(v, "hauteur", 0.4)
        v["orientation"] = "paysage" if w > h + 1e-9 else "portrait"
        if f is None or abs(min(w, h) - f[2]) > 5e-4 or abs(max(w, h) - f[3]) > 5e-4:
            v["format"] = LIBRE
    elif f is not None:
        w, h = f[2], f[3]
        if v.get("orientation") == "paysage":
            w, h = h, w
        v["largeur"], v["hauteur"] = w, h
    elif changed == "orientation":   # sur mesure : portrait ou paysage échange largeur et hauteur
        w, h = _f(v, "largeur", 0.3), _f(v, "hauteur", 0.4)
        if (v.get("orientation") == "paysage") != (w > h):
            v["largeur"], v["hauteur"] = h, w
    v["baguette_largeur"] = max(BORNES["baguette_largeur"][0], min(0.15, _f(v, "baguette_largeur", 0.03)))
    v["baguette_profondeur"] = max(PROFONDEUR[0], min(PROFONDEUR[1], _f(v, "baguette_profondeur", 0.025)))
    g = geometrie(v)
    # le passe-partout laisse au moins 3 cm de vue dans chaque sens
    maxi = max(0.0, (min(g["vue"][1] - g["vue"][0], g["vue"][3] - g["vue"][2] - _f(v, "pp_bas")) - 0.03) / 2.0)
    if _f(v, "pp_largeur") > maxi:
        v["pp_largeur"] = round(maxi, 4)
    cle = _tirage(v)
    if "tirage" not in v and not changed and v.get("image"):     # posé avant la 0.5.7 : il garde son image, même si la banque a grandi
        v["tirage"] = cle
    if v.get("tirage") != cle or not IMG.par_id(v.get("image") or "", v.get("dossier")):
        v["image"] = image_de(v)
        v["tirage"] = cle
    return v


def _tirage(v):
    """Ce qui décide de l'image tirée : tant que rien n'en change, le cadre garde la sienne."""
    g = geometrie(v)
    x0, x1, z0, z1 = g["fenetre"]
    motif = v.get("motif") or IMG.TOUS
    return "%s|%d|%d|%s|%s" % (motif, int(_f(v, "graine", 1)), int(v.get("rang") or 0), "L" if x1 - x0 >= z1 - z0 else "H",
                               (v.get("dossier") or "") if motif == IMG.DOSSIER else "")


def image_de(values, rang=None):
    """Identifiant de l'image de la banque tirée pour ces réglages ("" : fichier, aucune, banque vide)."""
    motif = values.get("motif") or IMG.TOUS
    if motif in (IMG.FICHIER, IMG.AUCUNE, MIROIR):
        return ""
    g = geometrie(values)
    x0, x1, z0, z1 = g["fenetre"]
    l = IMG.tirer(motif, int(_f(values, "graine", 1)), int(values.get("rang") or 0) if rang is None else rang,
                  (x1 - x0) / max(1e-6, z1 - z0), values.get("dossier"))
    return l["id"] if l else ""


# ----------------------------------------------------------------------------
# Tracé : rectangles et cotes de profondeur
# ----------------------------------------------------------------------------
LEVRES = {"plat": 1.0, "doucine": 0.62, "gorge": 0.6, "jonc": 0.45, "gradins": 0.55}


def geometrie(values):
    """Rectangles (x0, x1, z0, z1) et cotes de profondeur t (distance au mur) du cadre, en mètres."""
    sous_verre = values.get("type") == "sousverre"
    toile = values.get("type") == "toile"
    caisse = not (sous_verre or toile) and values.get("profil") == "caisse"
    ovale = not (sous_verre or toile or caisse) and values.get("forme") == "ovale"
    w = 0.0 if (sous_verre or toile) else _f(values, "baguette_largeur", 0.03)
    p = _f(values, "baguette_profondeur", 0.025)
    L, H = _f(values, "largeur", 0.3), _f(values, "hauteur", 0.4)
    recouvrement = 0.0 if (sous_verre or caisse or toile) else min(FEUILLURE, 0.6 * w)
    if values.get("cote") == "feuille":   # dimensions de la feuille : le cadre s'ajoute autour
        L, H = L + 2 * (w - recouvrement), H + 2 * (w - recouvrement)
    L, H = max(L, 2 * w + 0.03), max(H, 2 * w + 0.03)
    hors = (-L / 2.0, L / 2.0, -H / 2.0, H / 2.0)
    vue = (hors[0] + w, hors[1] - w, hors[2] + w, hors[3] - w)                 # ouverture de la baguette
    r = recouvrement - JEU if recouvrement else 0.0
    feuille = (vue[0] - r, vue[1] + r, vue[2] - r, vue[3] + r)                 # feuille, sous la lèvre
    g = {"hors": hors, "vue": vue, "feuille": feuille, "w": w, "p": p, "sous_verre": sous_verre,
         "caisse": caisse, "recouvrement": recouvrement, "toile": toile, "ovale": ovale}
    pp = 0.0 if caisse or toile or not values.get("pp") else _f(values, "pp_largeur")
    bas = _f(values, "pp_bas") if pp > 0 else 0.0
    g["pp"], g["pp_bas"] = pp, bas
    g["fenetre"] = (vue[0] + pp, vue[1] - pp, vue[2] + pp + bas, vue[3] - pp) if pp > 0 else vue
    if sous_verre:
        # carton de fond, image, passe-partout éventuel, verre : le verre est posé sur ce qu'il couvre
        tv = 0.006 if pp > 0 else 0.004
        g.update({"t_dos": (0.0, 0.003), "t_image": 0.0035, "t_pp": (0.004, 0.0055), "t_verre": (tv, tv + 0.002),
                  "profondeur": tv + 0.0028})
    elif toile:
        g.update({"t_image": p, "profondeur": p})
    elif caisse:
        fond = 0.25 * p
        g.update({"t_fond": fond, "t_toile": (fond, p - 0.005), "t_image": p - 0.004, "profondeur": p})
    else:
        levre = LEVRES.get(values.get("profil"), 1.0) * p
        t_verre = max(0.005, levre - max(0.003, 0.25 * levre))
        g.update({"t_levre": levre, "t_sous_levre": min(t_verre + 0.0005, levre - 0.0008),
                  "t_verre": (t_verre, t_verre), "t_pp": (t_verre - 0.002, t_verre - 0.0005),
                  "t_image": t_verre - 0.0025, "t_dos": (t_verre - 0.005, t_verre - 0.003), "profondeur": p})
    return g


def encombrement(largeur, hauteur, reglages=None):
    """(largeur, hauteur, profondeur) hors tout d'un cadre demandé à largeur × hauteur hors tout."""
    v = valeurs(largeur, hauteur, reglages)
    g = geometrie(v)
    return (g["hors"][1] - g["hors"][0], g["hors"][3] - g["hors"][2], g["profondeur"])


# ----------------------------------------------------------------------------
# Profils (section normalisée : s de 0, bord extérieur, à 1, bord de la vue ; t de 0, mur, à 1, face)
# ----------------------------------------------------------------------------
def _profil(nom):
    """Face visible du profil : suite de pièces ("L", a, b) ou ("A", a, milieu, b), de (0, 0) à (1, lèvre)."""
    if nom == "doucine":
        return [("L", (0, 0), (0, 1)), ("L", (0, 1), (0.22, 1)), ("A", (0.22, 1), (0.42, 0.95), (0.56, 0.81)),
                ("A", (0.56, 0.81), (0.70, 0.67), (0.90, 0.62)), ("L", (0.90, 0.62), (1, 0.62))]
    if nom == "gorge":
        return [("L", (0, 0), (0, 0.91)), ("A", (0, 0.91), (0.09, 1.0), (0.18, 0.91)),
                ("A", (0.18, 0.91), (0.44, 0.50), (0.82, 0.60)), ("A", (0.82, 0.60), (0.91, 0.74), (1, 0.60))]
    if nom == "jonc":
        return [("L", (0, 0), (0, 0.45)), ("A", (0, 0.45), (0.5, 1.0), (1, 0.45))]
    if nom == "gradins":
        return [("L", (0, 0), (0, 1)), ("L", (0, 1), (0.28, 1)), ("L", (0.28, 1), (0.28, 0.85)),
                ("L", (0.28, 0.85), (0.54, 0.85)), ("L", (0.54, 0.85), (0.54, 0.70)),
                ("L", (0.54, 0.70), (0.80, 0.70)), ("L", (0.80, 0.70), (0.80, 0.55)), ("L", (0.80, 0.55), (1, 0.55))]
    return [("L", (0, 0), (0, 1)), ("L", (0, 1), (1, 1))]


def _section_baguette(values, g):
    p = g["p"]
    if g["caisse"]:
        f, fond = 0.45, g["t_fond"] / p
        pts = [(0, 0), (0, 1), (f, 1), (f, fond), (1, fond), (1, 0), (0, 0)]
        return [("L", a, b) for a, b in zip(pts, pts[1:])]
    pieces = _profil(values.get("profil"))
    fin = pieces[-1][-1]
    sl = g["t_sous_levre"] / p
    sr = 1.0 - g["recouvrement"] / g["w"]
    for a, b in zip([fin, (1, sl), (sr, sl), (sr, 0)], [(1, sl), (sr, sl), (sr, 0), (0, 0)]):
        pieces.append(("L", a, b))
    return pieces


def _courbe(piece):
    """Pièce de section -> courbe NURBS dans le plan (s, 0, t)."""
    P = lambda q: rg.Point3d(q[0], 0.0, q[1])
    if piece[0] == "A":
        return rg.Arc(P(piece[1]), P(piece[2]), P(piece[3])).ToNurbsCurve()
    return rg.LineCurve(P(piece[1]), P(piece[2])).ToNurbsCurve()


def anneau(rect, largeurs, pieces, epaisseur=1.0):
    """Solide en anneau rectangulaire coupé d'onglet : la section (pièces en s, t) court le long des
    quatre côtés de rect = (x0, x1, z0, z1). largeurs = (gauche, droite, bas, haut) : s = 1 est à cette
    distance du bord. epaisseur : mètres pour t = 1. Chaque face est une surface réglée entre les deux
    sections d'onglet : exact, sans booléenne."""
    x0, x1, z0, z1 = rect
    lg, ld, lb, lh = largeurs
    coins = [(x0, z0, lg, lb), (x1, z0, -ld, lb), (x1, z1, -ld, -lh), (x0, z1, lg, -lh)]
    xfs = []
    for cx, cz, dx, dz in coins:
        m = rg.Transform.Identity
        m.M00, m.M10, m.M20 = dx, 0.0, dz            # s
        m.M01, m.M11, m.M21 = -dz, 0.0, dx           # (hors du plan de section : garde la matrice inversible)
        m.M02, m.M12, m.M22 = 0.0, -epaisseur, 0.0   # t : vers la pièce
        m.M03, m.M13, m.M23 = cx, 0.0, cz
        xfs.append(m)
    faces = []
    for piece in pieces:
        c = _courbe(piece)
        sections = []
        for m in xfs:
            d = c.DuplicateCurve()
            d.Transform(m)
            sections.append(d)
        for k in range(4):
            s = rg.NurbsSurface.CreateRuledSurface(sections[k], sections[(k + 1) % 4])
            if s is not None:
                faces.append(s.ToBrep())
    joints = rg.Brep.JoinBreps(faces, TOL)
    if joints is None or len(joints) == 0:
        return None
    b = joints[0]
    if len(joints) > 1:   # ne devrait pas arriver : on rend la plus grande pièce plutôt que rien
        b = sorted(joints, key=lambda q: -q.Faces.Count)[0]
    return core._solid(b)


def _rect_brep(rect, t):
    x0, x1, z0, z1 = rect
    return rg.Brep.CreateFromCornerPoints(rg.Point3d(x0, -t, z0), rg.Point3d(x1, -t, z0),
                                          rg.Point3d(x1, -t, z1), rg.Point3d(x0, -t, z1), TOL)


def _boite(rect, t0, t1):
    return core.box(rect[0], rect[1], -t1, -t0, rect[2], rect[3])


def _image(rect, t, uv):
    """Quadrilatère texturé, face vers la pièce ; uv = (u0, v0, u1, v1) : fenêtre de l'image montrée."""
    x0, x1, z0, z1 = rect
    m = rg.Mesh()
    for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1)):
        m.Vertices.Add(x, -t, z)
    u0, v0, u1, v1 = uv
    for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
        m.TextureCoordinates.Add(u, v)
    m.Faces.AddFace(0, 1, 2, 3)
    m.Normals.ComputeNormals()
    return m


def _ellipse(rect, ang):
    return ((rect[0] + rect[1]) / 2.0 + (rect[1] - rect[0]) / 2.0 * math.cos(ang),
            (rect[2] + rect[3]) / 2.0 + (rect[3] - rect[2]) / 2.0 * math.sin(ang))


def anneau_ovale(rect, largeurs, pieces, epaisseur=1.0, n=SEGMENTS):
    """Comme anneau, pour un cadre rond ou ovale : maillage fermé. La section va de l'ellipse inscrite
    dans rect (s = 0) à celle inscrite dans rect diminué des largeurs (s = 1). Les arcs du profil sont
    lissés, ses arêtes restent vives (sommets propres à chaque pièce de la section)."""
    lg, ld, lb, lh = largeurs
    dedans = (rect[0] + lg, rect[1] - ld, rect[2] + lb, rect[3] - lh)
    m = rg.Mesh()
    for piece in pieces:
        if piece[0] == "A":
            arc = rg.Arc(rg.Point3d(piece[1][0], 0, piece[1][1]), rg.Point3d(piece[2][0], 0, piece[2][1]),
                         rg.Point3d(piece[3][0], 0, piece[3][1]))
            c = arc.ToNurbsCurve()
            pts = [c.PointAt(c.Domain.ParameterAt(j / 10.0)) for j in range(11)]
            st = [(q.X, q.Z) for q in pts]
        else:
            st = [piece[1], piece[2]]
        base = m.Vertices.Count
        for s, t in st:
            for i in range(n):
                ang = 2 * math.pi * i / n
                xo, zo = _ellipse(rect, ang)
                xi, zi = _ellipse(dedans, ang)
                m.Vertices.Add(xo + (xi - xo) * s, -t * epaisseur, zo + (zi - zo) * s)
        for j in range(len(st) - 1):
            for i in range(n):
                a, b = base + j * n + i, base + j * n + (i + 1) % n
                m.Faces.AddFace(a, b, b + n, a + n)
    # sommets confondus réunis (maillage fermé), puis arêtes vives du profil rendues
    m.Vertices.CombineIdentical(True, True)
    m.Weld(math.pi)
    m.Normals.ComputeNormals()
    m.UnifyNormals()
    m.Unweld(math.radians(28.0), True)
    try:
        if m.SolidOrientation() < 0:
            m.Flip(True, True, True)
    except Exception:
        pass
    m.Normals.ComputeNormals()
    m.Compact()
    return m


def _disque(rect, t, uv=None, n=SEGMENTS):
    """Disque ou ovale inscrit dans rect, face vers la pièce ; uv : fenêtre de l'image sur rect."""
    m = rg.Mesh()
    cx, cz = (rect[0] + rect[1]) / 2.0, (rect[2] + rect[3]) / 2.0
    m.Vertices.Add(cx, -t, cz)
    for i in range(n):
        x, z = _ellipse(rect, 2 * math.pi * i / n)
        m.Vertices.Add(x, -t, z)
    if uv is not None:
        u0, v0, u1, v1 = uv
        for i in range(m.Vertices.Count):
            q = m.Vertices[i]
            m.TextureCoordinates.Add(u0 + (u1 - u0) * (q.X - rect[0]) / (rect[1] - rect[0]),
                                     v0 + (v1 - v0) * (q.Z - rect[2]) / (rect[3] - rect[2]))
    for i in range(n):
        m.Faces.AddFace(0, 1 + i, 1 + (i + 1) % n)
    m.Normals.ComputeNormals()
    return gdl_quads.reunir(m)


def _toile(rect, p, uv):
    """Toile tendue sur un châssis de profondeur p : la face, et les quatre chants où l'image se
    retourne en miroir (ce que fait un encadreur pour ne pas perdre le bord de l'image)."""
    x0, x1, z0, z1 = rect
    u0, v0, u1, v1 = uv
    du = (u1 - u0) * p / (x1 - x0)
    dv = (v1 - v0) * p / (z1 - z0)
    m = rg.Mesh()

    def face(pts, uvs):
        b = m.Vertices.Count
        for q in pts:
            m.Vertices.Add(q[0], q[1], q[2])
        for q in uvs:
            m.TextureCoordinates.Add(q[0], q[1])
        m.Faces.AddFace(b, b + 1, b + 2, b + 3)
    face([(x0, -p, z0), (x1, -p, z0), (x1, -p, z1), (x0, -p, z1)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    face([(x0, 0, z0), (x1, 0, z0), (x1, -p, z0), (x0, -p, z0)], [(u0, v0 + dv), (u1, v0 + dv), (u1, v0), (u0, v0)])   # bas
    face([(x0, -p, z1), (x1, -p, z1), (x1, 0, z1), (x0, 0, z1)], [(u0, v1), (u1, v1), (u1, v1 - dv), (u0, v1 - dv)])   # haut
    face([(x0, 0, z0), (x0, -p, z0), (x0, -p, z1), (x0, 0, z1)], [(u0 + du, v0), (u0, v0), (u0, v1), (u0 + du, v1)])   # gauche
    face([(x1, -p, z0), (x1, 0, z0), (x1, 0, z1), (x1, -p, z1)], [(u1, v0), (u1 - du, v0), (u1 - du, v1), (u1, v1)])   # droite
    m.Normals.ComputeNormals()
    return m


def _grossir(rect, d):
    return (rect[0] - d, rect[1] + d, rect[2] - d, rect[3] + d)


def _pinces(g):
    """Pinces d'un sous-verre : deux en haut, deux en bas, une de plus par côté au-delà de 60 cm."""
    x0, x1, z0, z1 = g["hors"]
    T = g["t_verre"][1]
    lp, prise, ep = 0.012, 0.006, 0.0008
    L, H = x1 - x0, z1 - z0
    out = []

    def pince(c, cote):
        # section en L (retour sur le verre, chant), extrudée sur la largeur de la pince
        if cote in ("bas", "haut"):
            s = 1.0 if cote == "bas" else -1.0
            zb = z0 if cote == "bas" else z1
            pts = [(zb - s * ep, 0.0), (zb, 0.0), (zb, T), (zb + s * prise, T), (zb + s * prise, T + ep), (zb - s * ep, T + ep)]
            return core.prism([rg.Point3d(c - lp / 2.0, -t, z) for z, t in pts], rg.Vector3d(lp, 0, 0))
        s = 1.0 if cote == "gauche" else -1.0
        xb = x0 if cote == "gauche" else x1
        pts = [(xb - s * ep, 0.0), (xb, 0.0), (xb, T), (xb + s * prise, T), (xb + s * prise, T + ep), (xb - s * ep, T + ep)]
        return core.prism([rg.Point3d(x, -t, c - lp / 2.0) for x, t in pts], rg.Vector3d(0, 0, lp))

    d = min(0.08, L / 4.0)
    for c in (x0 + d, x1 - d):
        out.append(pince(c, "bas"))
        out.append(pince(c, "haut"))
    if H > 0.6:
        out.append(pince((z0 + z1) / 2.0, "gauche"))
        out.append(pince((z0 + z1) / 2.0, "droite"))
    if L > 0.6:
        out.append(pince((x0 + x1) / 2.0, "bas"))
        out.append(pince((x0 + x1) / 2.0, "haut"))
    return [b for b in out if b is not None]


def chemin_image(values, journal=None):
    """(chemin du fichier image, ligne de la banque ou None) ; (None, None) : pas d'image."""
    motif = values.get("motif") or IMG.TOUS
    if motif in (IMG.AUCUNE, MIROIR):
        return None, None
    if motif == IMG.FICHIER:
        f = values.get("fichier") or ""
        return (f if f and os.path.exists(f) else None), None
    l = IMG.par_id(values.get("image") or "", values.get("dossier")) or IMG.par_id(image_de(values), values.get("dossier"))
    if l is None:
        return None, None
    return IMG.fichier(l, journal), l


def pieces(values, journal=None, telecharger=True):
    """Pièces du cadre : [{"geo", "rgb", "mat", "nom"}] en mètres, repère local. mat : clé de matériau
    (voir _materiau) ; pour l'image, mat = ("image", chemin)."""
    g = geometrie(values)
    out = []
    fin = _finition(values.get("finition"))
    add = lambda geo, rgb, mat, nom: geo is not None and out.append({"geo": geo, "rgb": rgb, "mat": mat, "nom": nom})

    # image : taille connue par la liste (banque) ou lue dans le fichier ; pas de téléchargement pour l'aperçu
    fen = g["fenetre"]
    rapport = (fen[1] - fen[0]) / max(1e-6, fen[3] - fen[2])
    chemin, ligne, taille = None, None, None
    motif = values.get("motif") or IMG.TOUS
    if motif == IMG.FICHIER:
        chemin, ligne = chemin_image(values)
        taille = IMG.taille_image(chemin) if chemin else None
    elif motif not in (IMG.AUCUNE, MIROIR):
        ligne = IMG.par_id(values.get("image") or "", values.get("dossier")) or IMG.par_id(image_de(values), values.get("dossier"))
        if ligne is not None:
            try:
                taille = (int(ligne["largeur"]), int(ligne["hauteur"]))
            except (KeyError, ValueError):
                taille = None
            if telecharger:
                chemin = IMG.fichier(ligne, journal)
                if chemin and taille is None:
                    taille = IMG.taille_image(chemin)
    uv = IMG.recadrage(taille, rapport)
    mat_image = ("image", chemin) if chemin else ("miroir" if motif == MIROIR else "papier")
    gris = (190, 200, 208) if motif == MIROIR else (205, 203, 196)

    if g["toile"]:
        add(_toile(g["hors"], g["p"], uv), gris if chemin or motif == MIROIR else (232, 226, 210),
            mat_image if chemin or motif == MIROIR else "toile", "Toile")
        add(_rect_brep(_grossir(g["hors"], -0.002), 0.0), (120, 100, 80), "dos", "Dos")
        return out
    if g["ovale"]:
        add(anneau_ovale(g["hors"], (g["w"],) * 4, _section_baguette(values, g), g["p"]), fin[2],
            "finition:" + fin[0], "Baguette")
        feuille = g["feuille"]
        add(_disque(feuille, g["t_dos"][1]), (120, 100, 80), "dos", "Dos")
        if g["pp"] > 0:
            a, b = g["t_pp"]
            r = g["recouvrement"] - JEU
            sb = 1.0 - 0.0015 / max(1e-6, g["pp"])
            sec = [("L", p, q) for p, q in zip([(0, a), (0, b), (sb, b), (1, a)], [(0, b), (sb, b), (1, a), (0, a)])]
            add(anneau_ovale(feuille, (g["pp"] + r, g["pp"] + r, g["pp"] + g["pp_bas"] + r, g["pp"] + r), sec),
                _pp_rgb(values), "pp:" + (values.get("pp_couleur") or "blanc"), "Passe-partout")
            d = min(0.003, g["pp"] / 2.0)
            add(_disque(_grossir(fen, d), g["t_image"], _uv_grossi(uv, fen, d)), gris, mat_image, "Image")
        else:
            add(_disque(feuille, g["t_image"], _uv_grossi(uv, fen, g["recouvrement"] - JEU)), gris, mat_image, "Image")
        if values.get("verre") and motif != MIROIR:
            add(_disque(feuille, g["t_verre"][0]), (200, 225, 230), "verre", "Verre")
        return out

    if g["sous_verre"]:
        add(_boite(g["hors"], g["t_dos"][0], g["t_dos"][1]), (120, 100, 80), "dos", "Dos")
        if g["pp"] > 0:
            a, b = g["t_pp"]
            sb = 1.0 - 0.0015 / max(1e-6, g["pp"])
            sec = [("L", p, q) for p, q in zip([(0, a), (0, b), (sb, b), (1, a)], [(0, b), (sb, b), (1, a), (0, a)])]
            add(anneau(g["hors"], (g["pp"], g["pp"], g["pp"] + g["pp_bas"], g["pp"]), sec), _pp_rgb(values),
                "pp:" + (values.get("pp_couleur") or "blanc"), "Passe-partout")
            add(_image(_grossir(fen, min(0.003, g["pp"] / 2.0)), g["t_image"],
                       _uv_grossi(uv, fen, min(0.003, g["pp"] / 2.0))), gris, mat_image, "Image")
        else:
            add(_image(g["hors"], g["t_image"], uv), gris, mat_image, "Image")
        add(_boite(g["hors"], g["t_verre"][0], g["t_verre"][1]), (200, 225, 230), "verre", "Verre")
        for b in _pinces(g):
            add(b, (190, 190, 195), "acier", "Pince")
        return out

    add(anneau(g["hors"], (g["w"],) * 4, _section_baguette(values, g), g["p"]), fin[2], "finition:" + fin[0], "Baguette")
    if g["caisse"]:
        a, b = g["t_toile"]
        add(_boite(_grossir(g["vue"], -JEU), a, b), (232, 226, 210), "toile", "Châssis entoilé")
        add(_image(_grossir(g["vue"], -JEU), g["t_image"], uv), gris, mat_image, "Image")
        return out
    feuille = g["feuille"]
    add(_boite(feuille, g["t_dos"][0], g["t_dos"][1]), (120, 100, 80), "dos", "Dos")
    if g["pp"] > 0:
        a, b = g["t_pp"]
        r = g["recouvrement"] - JEU
        lar = (g["pp"] + r, g["pp"] + r, g["pp"] + g["pp_bas"] + r, g["pp"] + r)
        sb = 1.0 - 0.0015 / max(1e-6, g["pp"])
        sec = [("L", p, q) for p, q in zip([(0, a), (0, b), (sb, b), (1, a)], [(0, b), (sb, b), (1, a), (0, a)])]
        add(anneau(feuille, lar, sec), _pp_rgb(values), "pp:" + (values.get("pp_couleur") or "blanc"), "Passe-partout")
        d = min(0.003, g["pp"] / 2.0)
        add(_image(_grossir(fen, d), g["t_image"], _uv_grossi(uv, fen, d)), gris, mat_image, "Image")
    else:
        # sans passe-partout la feuille va sous la lèvre : le recadrage est calculé sur la vue, puis étendu
        add(_image(feuille, g["t_image"], _uv_grossi(uv, fen, g["recouvrement"] - JEU)), gris, mat_image, "Image")
    if values.get("verre") and motif != MIROIR:   # un miroir est déjà du verre
        add(_rect_brep(feuille, g["t_verre"][0]), (200, 225, 230), "verre", "Verre")
    return out


def _uv_grossi(uv, rect, d):
    """Fenêtre de texture du rectangle grossi de d : l'image garde sa place dans la vue, la marge en
    plus montre un peu plus d'image (bornée à l'image entière)."""
    u0, v0, u1, v1 = uv
    du = (u1 - u0) * d / max(1e-6, rect[1] - rect[0])
    dv = (v1 - v0) * d / max(1e-6, rect[3] - rect[2])
    return (u0 - du, v0 - dv, u1 + du, v1 + dv)


def _pp_rgb(values):
    if gdl_teintes.dynamique(values.get("pp_couleur")):
        return gdl_teintes.rgb(values["pp_couleur"], "carton")
    for c, _l, rgb in PP_COULEURS:
        if c == values.get("pp_couleur"):
            return rgb
    return PP_COULEURS[0][2]


def build(values):
    """Aperçu de la fenêtre de réglages : (géométrie, couleur, genre), sans téléchargement."""
    return [(q["geo"], q["rgb"], "") for q in pieces(values, telecharger=False)]


# ----------------------------------------------------------------------------
# Matériaux Rhino
# ----------------------------------------------------------------------------
def _png(chemin, largeur, hauteur, pixel):
    """Écrit un PNG RVB sans bibliothèque ; pixel(x, y) -> (r, v, b)."""
    import zlib, struct
    brut = bytearray()
    for y in range(hauteur):
        brut.append(0)
        for x in range(largeur):
            brut.extend(pixel(x, y))

    def bloc(nom, data):
        return struct.pack(">I", len(data)) + nom + data + struct.pack(">I", zlib.crc32(nom + data) & 0xffffffff)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0)) +
                bloc(b"IDAT", zlib.compress(bytes(brut), 6)) + bloc(b"IEND", b""))


def _texture_bois(cle, rgb):
    """Petit veinage (fil dans le sens de la longueur de la baguette), fabriqué une fois et gardé
    dans le dossier des objets. None si l'écriture échoue : le bois reste une couleur unie."""
    try:
        import random, gdl_sync
        d = os.path.join(gdl_sync.dossier(), "textures")
        if not os.path.isdir(d):
            os.makedirs(d)
        f = os.path.join(d, "bois-%s-%s.png" % (cle, VERSION + "b"))
        if os.path.exists(f):
            return f
        rnd = random.Random(sum(rgb))
        L, H = 96, 256
        veines = [(rnd.random() * L, 0.5 + 1.3 * rnd.random(), 0.03 + 0.06 * rnd.random(), rnd.random() * 6.3,
                   0.5 + 1.5 * rnd.random()) for _k in range(34)]

        def pixel(x, y):
            k = 1.0 + 0.02 * math.sin(x * 0.21 + 1.3 * math.sin(y * 0.012))
            for c, lar, force, phase, onde in veines:
                dx = abs(x - c - onde * math.sin(y * 2 * math.pi / H + phase))
                dx = min(dx, L - dx)
                if dx < lar:
                    k -= force * (1.0 - dx / lar)
            return [max(0, min(255, int(v * k))) for v in rgb]
        _png(f, L, H, pixel)
        return f
    except Exception as ex:
        print("Curiosity : veinage du bois indisponible (%s)." % ex)
        return None


def _materiau(doc, cle):
    """Index du matériau Rhino de cette clé, créé au besoin (un matériau par clé, réutilisé)."""
    if isinstance(cle, tuple):   # ("image", chemin)
        nom = "Curiosity image - " + os.path.splitext(os.path.basename(cle[1]))[0]
        idx = doc.Materials.Find(nom, True)
        t = doc.Materials[idx].GetBitmapTexture() if idx >= 0 else None
        if t is not None and os.path.dirname(t.FileName or "") != os.path.dirname(cle[1]) and os.path.exists(t.FileName or ""):
            import gdl_repartition
            nom += " (%s)" % gdl_repartition._hash(cle[1])      # deux images de même nom, dans deux dossiers
    elif gdl_teintes.dynamique(cle.split(":", 1)[-1]):
        code = cle.split(":", 1)[-1]
        return gdl_matieres.materiau(doc, _finition(code)[2] if cle.startswith("finition:") else _pp_rgb({"pp_couleur": code}))
    else:
        nom = "Curiosity cadre - " + cle
    idx = doc.Materials.Find(nom, True)
    if idx >= 0:
        return idx
    m = rdo.Material()
    m.Name = nom
    blanc = Color.FromArgb(255, 255, 255)
    if isinstance(cle, tuple):
        m.DiffuseColor = blanc
        m.SetBitmapTexture(cle[1])
        m.Reflectivity = 0.0
    elif cle.startswith("finition:"):
        _c, _l, rgb, genre, rugosite = _finition(cle[9:])
        m.DiffuseColor = Color.FromArgb(*rgb)
        if genre == "bois":
            t = _texture_bois(cle[9:], rgb)
            if t:
                m.DiffuseColor = blanc
                m.SetBitmapTexture(t)
            m.Shine = 0.25 * rdo.Material.MaxShine
        elif genre == "laque":
            m.Shine = 0.6 * rdo.Material.MaxShine
            m.Reflectivity = 0.06
        else:
            m.Shine = 0.9 * rdo.Material.MaxShine
            m.Reflectivity = 0.5
            m.ReflectionColor = Color.FromArgb(*rgb)
            try:   # Rhino 7 et suivants : métal physiquement réaliste
                m.ToPhysicallyBased()
                pb = m.PhysicallyBased
                pb.BaseColor = Rhino.Display.Color4f(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, 1.0)
                pb.Metallic = 1.0
                pb.Roughness = rugosite
            except Exception:
                pass
    elif cle.startswith("pp:"):
        m.DiffuseColor = Color.FromArgb(*_pp_rgb({"pp_couleur": cle[3:]}))
    elif cle == "verre":
        m.DiffuseColor = Color.FromArgb(235, 245, 245)
        m.Transparency = 0.92
        m.Reflectivity = 0.08
        m.IndexOfRefraction = 1.0   # vitre mince : pas de déviation de l'image derrière
        m.Shine = rdo.Material.MaxShine
    elif cle == "miroir":
        m.DiffuseColor = Color.FromArgb(215, 222, 228)
        m.Reflectivity = 0.95
        m.Shine = rdo.Material.MaxShine
        try:
            m.ToPhysicallyBased()
            pb = m.PhysicallyBased
            pb.BaseColor = Rhino.Display.Color4f(0.92, 0.94, 0.95, 1.0)
            pb.Metallic = 1.0
            pb.Roughness = 0.02
        except Exception:
            pass
    elif cle == "acier":
        m.DiffuseColor = Color.FromArgb(190, 190, 195)
        m.Reflectivity = 0.4
        m.Shine = 0.8 * rdo.Material.MaxShine
    elif cle == "dos":
        m.DiffuseColor = Color.FromArgb(120, 100, 80)
    elif cle == "toile":
        m.DiffuseColor = Color.FromArgb(232, 226, 210)
    else:   # papier : cadre sans image
        m.DiffuseColor = Color.FromArgb(238, 236, 228)
    return doc.Materials.Add(m)


# ----------------------------------------------------------------------------
# Bloc et objet posé
# ----------------------------------------------------------------------------
def _nettoyer(values):
    """Valeurs gardées sur l'objet (et qui nomment le bloc) : sans l'onglet Modulation laissé vide."""
    v = dict(values)
    v.pop("modulation", None)
    return v


def definition(doc, values, journal=None):
    """Index de la définition de bloc du cadre (une par jeu de réglages), créée au besoin."""
    values = _nettoyer(values)
    nom = core._def_name(ID, values, VERSION)
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None and not d.IsDeleted:
        return d.Index, nom
    k = core.unit_factor(doc)
    echelle = rg.Transform.Scale(rg.Point3d.Origin, k)
    geoms, attrs = [], []
    for q in pieces(values, journal):
        geo = q["geo"].Duplicate()
        geo.Transform(echelle)
        a = rdo.ObjectAttributes()
        a.Name = q["nom"]
        a.ObjectColor = Color.FromArgb(int(q["rgb"][0]), int(q["rgb"][1]), int(q["rgb"][2]))
        a.ColorSource = rdo.ObjectColorSource.ColorFromObject
        a.MaterialIndex = _materiau(doc, q["mat"])
        a.MaterialSource = rdo.ObjectMaterialSource.MaterialFromObject
        geoms.append(geo)
        attrs.append(a)
    gdl_maillage_leger.finir(doc, geoms, attrs)
    return doc.InstanceDefinitions.Add(nom, "Cadre", rg.Point3d.Origin, geoms, attrs), nom


def _etiqueter(attr, values, courbe=None):
    values = _nettoyer(values)
    attr.SetUserString(core.USER_ID, ID)
    attr.SetUserString(core.USER_PARAMS, json.dumps(values, sort_keys=True, ensure_ascii=not core.IRONPYTHON))
    attr.SetUserString(COURBE, str(courbe) if courbe else None)
    l = None if values.get("motif") in (IMG.FICHIER, IMG.AUCUNE, MIROIR) else IMG.par_id(values.get("image") or "", values.get("dossier"))
    # provenance de l'image, lisible dans Propriétés > Texte utilisateur
    for cle, val in (("Image", l and l.get("titre")), ("Image auteur", l and l.get("auteur")),
                     ("Image source", l and l.get("source")), ("Image licence", l and l.get("licence")),
                     ("Image page", l and l.get("page"))):
        attr.SetUserString(cle, val or None)
    return attr


def transformation(doc, plan):
    """Repère local du cadre -> plan du mur (origine au centre, X vers la droite, Y vers le haut,
    Z vers la pièce), à l'échelle du document déjà prise par le bloc."""
    return rg.Transform.PlaneToPlane(rg.Plane.WorldXY, rg.Plane(plan.Origin, plan.XAxis, -plan.ZAxis))


def valeurs(largeur, hauteur, reglages=None):
    """Jeu de réglages complet pour un cadre hors tout largeur × hauteur (mètres)."""
    v = core.defaults_of(_tabs(), _general())
    v.update(reglages or {})
    v.update({"format": LIBRE, "largeur": float(largeur), "hauteur": float(hauteur), "cote": "hors",
              "orientation": "paysage" if largeur > hauteur else "portrait"})
    v = contraindre(v, "largeur")
    if (reglages or {}).get("image") and "tirage" not in reglages:      # image choisie par la disposition
        v["image"] = reglages["image"]
    return v


def fabriquer(doc, largeur, hauteur, reglages=None, rang=0):
    """Cadre de largeur × hauteur hors tout (mètres) : définition de bloc prête à poser.
    reglages : dict des réglages du générateur (type, profil, baguette_largeur, finition, pp, motif,
    graine…) ; rang : numéro du cadre dans une disposition (tire une image différente par cadre).
    -> {"definition": index, "nom": nom du bloc, "encombrement": (l, h, p) en mètres,
        "origine": "centre, au mur", "valeurs": réglages complets}"""
    r = dict(reglages or {})
    r["rang"] = int(rang)
    v = valeurs(largeur, hauteur, r)
    idx, nom = definition(doc, v, lambda t: Rhino.RhinoApp.WriteLine(t))
    g = geometrie(v)
    return {"definition": idx, "nom": nom, "valeurs": v, "origine": "centre, au mur",
            "encombrement": (g["hors"][1] - g["hors"][0], g["hors"][3] - g["hors"][2], g["profondeur"])}


def poser(doc, plan, largeur, hauteur, reglages=None, rang=0, courbe=None):
    """Pose un cadre hors tout largeur × hauteur (mètres) centré sur plan (unités du document)."""
    f = fabriquer(doc, largeur, hauteur, reglages, rang)
    if f["definition"] < 0:
        return None
    return _ajouter(doc, f["definition"], plan, f["valeurs"], courbe)


def _ajouter(doc, idx, plan, values, courbe=None, attr=None):
    if values.get("retourner"):
        plan = rg.Plane(plan.Origin, -plan.XAxis, plan.YAxis)
    attr, xf = _etiqueter(attr or rdo.ObjectAttributes(), values, courbe), transformation(doc, plan)
    if courbe:
        gdl_suivi_courbe.lier(doc, attr, courbe)      # le cadre suit son rectangle
    return gdl_lien.poser(doc, idx, xf, attr)


# ----------------------------------------------------------------------------
# Rectangle d'entrée
# ----------------------------------------------------------------------------
def rectangle(crv, doc, vers=None):
    """Rectangle tracé -> (plan, largeur, hauteur) en unités du document, ou (None, raison du refus).
    Le plan a son origine au centre, X vers la droite du cadre, Y vers le haut, Z vers la pièce.
    Rectangle debout : le haut est le côté le plus vertical ; la face regarde vers « vers » (direction
    de la caméra de la vue active par défaut). Rectangle à plat : cadre posé face en l'air."""
    if crv is None or not crv.IsClosed:
        return None, "La courbe n'est pas fermée : tracez un rectangle (commande Rectangle)."
    ok, pl = crv.TryGetPolyline()
    if not ok:
        return None, "La courbe n'est pas un rectangle (elle a des parties courbes)."
    pts = [pl[i] for i in range(pl.Count - 1)]
    # points alignés retirés (rectangle redessiné par morceaux)
    net = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % len(pts)]
        u, v = p - a, b - p
        if u.Length < 1e-9 or v.Length < 1e-9 or rg.Vector3d.VectorAngle(u, v) > math.radians(1.0):
            net.append(p)
    if len(net) != 4:
        return None, "La courbe a %d sommets : il en faut 4 (un rectangle)." % len(net)
    e = [net[(i + 1) % 4] - net[i] for i in range(4)]
    for i in range(4):
        if abs(rg.Vector3d.VectorAngle(e[i], e[(i + 1) % 4]) - math.pi / 2.0) > math.radians(1.0):
            return None, "Les angles ne sont pas droits : le cadre demande un rectangle."
    if abs(e[0].Length - e[2].Length) > 1e-6 * max(1.0, e[0].Length) + doc.ModelAbsoluteTolerance:
        return None, "La courbe n'est pas plane : le cadre demande un rectangle plan."
    a, b = e[0], e[1]
    n = rg.Vector3d.CrossProduct(a, b)
    n.Unitize()
    if abs(n.Z) < 0.7:    # rectangle debout (sur un mur)
        haut, droite = (a, b) if abs(a.Z) / a.Length > abs(b.Z) / b.Length else (b, a)
        if haut.Z < 0:
            haut = -haut
        if vers is None:
            try:
                vers = doc.Views.ActiveView.ActiveViewport.CameraDirection
            except Exception:
                vers = rg.Vector3d(0, 1, 0)
        face = rg.Vector3d.CrossProduct(droite, haut)
        if face * vers > 1e-9 * face.Length * vers.Length:    # la face doit regarder la caméra
            droite = -droite
    else:                 # rectangle à plat : face en l'air, haut vers le nord du plan
        haut, droite = (a, b) if abs(a.Y) / a.Length > abs(b.Y) / b.Length else (b, a)
        if haut.Y < 0:
            haut = -haut
        if rg.Vector3d.CrossProduct(droite, haut).Z < 0:
            droite = -droite
    centre = rg.Point3d((net[0].X + net[2].X) / 2.0, (net[0].Y + net[2].Y) / 2.0, (net[0].Z + net[2].Z) / 2.0)
    return rg.Plane(centre, droite, haut), (droite.Length, haut.Length)


# ----------------------------------------------------------------------------
# Spec, pose, modification
# ----------------------------------------------------------------------------
def spec(preset=None):
    tabs, general = _tabs(), _general()
    base = PRESETS.get(preset or "", {})
    for p in general + [q for _t, ps in tabs for q in ps]:
        if p.name in base:
            p.default = base[p.name]
    return {"id": ID, "name": "Cadre" + (" : " + preset if preset else ""),
            "dialog_title": "Options du cadre", "general": general, "tabs": tabs,
            "constrain": contraindre, "build": build, "creer": creer, "version": "cadre" + VERSION,
            "habillage": lambda s: outils_habillage.cadre(s, sys.modules[__name__]),
            "meta": {"source": "Générateur de cadre de Curiosity"}}


def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {"Cadre": [(n, PREFIX + n, None, "Essentiel", PROVENANCE) for n in ORDRE_PRESETS]}}


def _journal(t):
    Rhino.RhinoApp.WriteLine(t)
    Rhino.RhinoApp.Wait()


def designer_rectangle(invite, sans_courbe=True):
    """(identifiant de la courbe désignée ou présélectionnée, True) ; (None, True) si Entrée est
    acceptée (sans_courbe) ; (None, False) si la commande est annulée."""
    cid = sc.sticky.get("Curiosity cuisine courbe")   # courbe sélectionnée avant la commande (gdl.py)
    if cid:
        sc.sticky["Curiosity cuisine courbe"] = None
        import System
        obj = sc.doc.Objects.FindId(System.Guid(str(cid)))
        if obj is not None:
            return obj.Id, True
    go = Rhino.Input.Custom.GetObject()
    go.SetCommandPrompt(invite)
    go.GeometryFilter = rdo.ObjectType.Curve
    go.AcceptNothing(bool(sans_courbe))
    go.EnablePreSelect(True, True)
    r = go.Get()
    if r == Rhino.Input.GetResult.Object:
        return go.Object(0).ObjectId, True
    return None, r == Rhino.Input.GetResult.Nothing


def creer(spec_, cid=None, values=None):
    """Pose : rectangle sélectionné (ou désigné) -> format hors tout et position ; Entrée -> point au mur."""
    doc = sc.doc
    k = core.unit_factor(doc)
    if cid is None:
        cid, ok = designer_rectangle("Rectangle du cadre (il donne le format et la position ; Entrée : poser par un point au mur)")
        if not ok:
            return None
    values = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    values.setdefault("rang", _deja(doc))       # le cadre suivant tire une autre image
    plan = None
    if cid:
        plan, dims = rectangle(rs.coercecurve(cid), doc)
        if plan is None:
            rs.MessageBox(dims + "\nRien n'a été posé.", 0, "Cadre")
            return None
        values.update({"format": LIBRE, "largeur": dims[0] / k, "hauteur": dims[1] / k, "cote": "hors"})
        values = contraindre(values, "largeur")
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    if plan is None:
        pt = rs.GetPoint("Centre du cadre, sur le mur")
        if pt is None:
            return None
        p2 = rs.GetPoint("Point côté pièce, d'où l'on regarde le cadre (Entrée : le cadre regarde vers le sud)", base_point=pt)
        face = rg.Vector3d(0, -1, 0)
        if p2 is not None:
            d = rg.Vector3d(p2[0] - pt[0], p2[1] - pt[1], 0.0)
            if d.Length > 1e-9:
                d.Unitize()
                face = d
        # X vers la droite du cadre vu de la pièce : haut (Z) × face
        plan = rg.Plane(rg.Point3d(pt[0], pt[1], pt[2]), rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, face), rg.Vector3d.ZAxis)
    idx, _nom = definition(doc, values, _journal)
    if idx < 0:
        rs.MessageBox("Le cadre n'a pas pu être construit avec ces réglages.", 0, "Cadre")
        return None
    oid = _ajouter(doc, idx, plan, values, cid)
    _annoncer(values)
    doc.Views.Redraw()
    return oid


def _deja(doc):
    """Nombre de cadres posés seuls dans le document."""
    return len([1 for o in doc.Objects.FindByObjectType(rdo.ObjectType.InstanceReference) if o.Attributes.GetUserString(core.USER_ID) == ID])


def _annoncer(values):
    motif = values.get("motif")
    if motif == IMG.FICHIER and not (values.get("fichier") and os.path.exists(values.get("fichier"))):
        print("Cadre : fichier image introuvable, le cadre est posé sans image.")
    elif motif not in (IMG.FICHIER, IMG.AUCUNE, MIROIR):
        chemin, l = chemin_image(values)
        if l is None and motif == IMG.DOSSIER:
            print("Cadre : aucune image JPEG ou PNG dans le dossier choisi, le cadre est posé sans image.")
        elif l is None:
            print("Cadre : la banque d'images est vide (data/images/sources.csv absent), cadre posé sans image.")
        elif chemin is None:
            print("Cadre : image « %s » indisponible (hors ligne ?), cadre posé sans image." % l.get("titre", ""))
        else:
            print("Cadre : %s" % (l["titre"] if motif == IMG.DOSSIER else IMG.credit(l)))
            print("Les images se voient en mode d'affichage Rendu.")


def _plan_de(obj, doc, values):
    """Plan du mur d'un cadre posé (inverse de transformation)."""
    xf = obj.InstanceXform
    o = rg.Point3d.Origin
    o.Transform(xf)
    x, y, z = rg.Vector3d.XAxis, rg.Vector3d.YAxis, rg.Vector3d.ZAxis
    x.Transform(xf)
    y.Transform(xf)
    z.Transform(xf)
    x.Unitize()
    z.Unitize()
    if values.get("retourner"):
        x = -x
    return rg.Plane(o, x, z)


def resynchroniser(doc, obj, values):
    """Le rectangle du cadre a-t-il changé ? -> (plan, valeurs) à jour, ou (None, values) s'il n'y a
    plus de rectangle ou qu'il n'est plus un rectangle."""
    cid = obj.Attributes.GetUserString(COURBE)
    if not cid:
        return None, values
    c = rs.coercecurve(cid)
    if c is None:
        return None, values
    # la face reste du côté où elle était : on donne l'ancienne direction de regard
    ancien = _plan_de(obj, doc, values)
    plan, dims = rectangle(c, doc, -ancien.ZAxis)
    if plan is None:
        return None, values
    return plan, _au_format(doc, values, dims)


def _au_format(doc, values, dims):
    """Réglages du cadre ramenés à la taille du rectangle (dims, unités du document), si elle a changé."""
    k = core.unit_factor(doc)
    v, dims = contraindre(values) if values.get("image") and "tirage" not in values else dict(values), [round(d / k, 6) * k for d in dims]
    g = geometrie(v)
    if abs((g["hors"][1] - g["hors"][0]) - dims[0] / k) > 1e-6 or abs((g["hors"][3] - g["hors"][2]) - dims[1] / k) > 1e-6:
        v.update({"format": LIBRE, "largeur": round(dims[0] / k, 6), "hauteur": round(dims[1] / k, 6), "cote": "hors"})
        w0, h0 = _f(values, "largeur"), _f(values, "hauteur")
        v = contraindre(v, "largeur")
        if (w0 > h0) == (dims[0] > dims[1]) and v.get("motif") == values.get("motif"):
            v["image"], v["tirage"] = values.get("image") or v["image"], _tirage(v)      # même orientation : la même image, recadrée
    return v


def remplacer(doc, obj, values, plan=None):
    """Reconstruit le cadre posé avec ces réglages, à sa place (ou sur plan)."""
    plan = plan or _plan_de(obj, doc, json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))
    idx, _nom = definition(doc, values, _journal)
    if idx < 0:
        return None
    ancien = obj.InstanceDefinition
    attr = obj.Attributes.Duplicate()
    oid = _ajouter(doc, idx, plan, values, obj.Attributes.GetUserString(COURBE), attr)
    doc.Objects.Delete(obj, True)
    gdl_lien.renoter(doc, obj.Id, oid)
    if ancien is not None and ancien.Index != idx:
        core.effacer_bloc(doc, ancien, ID)
    return oid


def modifier(oid, choisir_type=None):
    """Commande Curiosity, cadre sélectionné : suit son rectangle s'il a changé, puis rouvre les réglages."""
    doc = sc.doc
    obj = doc.Objects.FindId(oid) if not isinstance(oid, rdo.RhinoObject) else oid
    if obj is None:
        return None
    s = spec()
    obj = gdl_suivi_courbe.a_jour(doc, obj, sys.modules[__name__])
    values = core.defaults_of(s["tabs"], s["general"])
    values.update(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))
    plan, values = resynchroniser(doc, obj, values)
    s, values, remplace = core.options_ou_type(s, values, doc, choisir_type)
    if values is None:
        return remplace
    new_id = remplacer(doc, obj, values, plan)
    if new_id:
        rs.SelectObject(new_id)
        _annoncer(values)
    doc.Views.Redraw()
    return new_id


# -- le cadre suit son rectangle (gdl_suivi_courbe)
def relire_lien(doc, obj, crv, values):
    plan, dims = rectangle(crv, doc, -_plan_de(obj, doc, values).ZAxis)      # la face reste du côté où elle était
    if plan is None:
        raise gdl_lien.Refus(dims[0].lower() + dims[1:])
    v = _au_format(doc, values, dims)
    if values.get("retourner"):
        plan = rg.Plane(plan.Origin, -plan.XAxis, plan.YAxis)
    return v, transformation(doc, plan)


def definition_lien(doc, values):
    return definition(doc, values, _journal)[0]


def etiqueter_lien(attr, values):
    _etiqueter(attr, values)


def prendre_lien(doc, curve_ids=None):
    return gdl_suivi_courbe.prendre(doc, sys.modules[__name__], curve_ids)


def mettre_a_jour(doc=None):
    """Régénère tous les cadres dont le rectangle a changé (taille ou position). Rend leur nombre."""
    doc = doc or sc.doc
    n = prendre_lien(doc)["regeneres"]
    for obj in list(doc.Objects.FindByObjectType(rdo.ObjectType.InstanceReference)):
        if obj.Attributes.GetUserString(core.USER_ID) != ID or not obj.Attributes.GetUserString(COURBE) \
                or obj.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE):
            continue
        values = json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")
        plan, v = resynchroniser(doc, obj, values)
        if plan is None:
            continue
        ancien = _plan_de(obj, doc, values)
        if v == values and ancien.Origin.DistanceTo(plan.Origin) < doc.ModelAbsoluteTolerance \
                and ancien.XAxis.IsParallelTo(plan.XAxis, 1e-4) == 1 and ancien.YAxis.IsParallelTo(plan.YAxis, 1e-4) == 1:
            continue
        if remplacer(doc, obj, v, plan):
            n += 1
    if n:
        doc.Views.Redraw()
    return n
