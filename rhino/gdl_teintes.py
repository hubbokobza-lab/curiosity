# -*- coding: utf-8 -*-
"""Teintes libres et images personnelles, pour tout réglage de couleur, de finition ou de tissu. Python pur : ni Rhino, ni Eto.

Un réglage de matière garde les codes de sa liste (« chene », « laiton »…) et accepte partout deux codes de plus :
    teinte:RRGGBB                              une couleur unie
    image:RRGGBB|largeur|rapport|chemin        une image du disque ; largeur réelle du motif en cm, rapport hauteur / largeur de l'image,
                                               RRGGBB : couleur de secours (moyenne de l'image), pour l'écran et si le fichier manque
Un réglage de genre « color » garde sa liste [r, v, b] et accepte le code d'une image.

    rgb(code, genre, sens)    LE passage d'un code à sa couleur d'objet, donc à son matériau : il l'inscrit dans gdl_matieres.MATERIAUX et TEXTURES
    marquer(p, …)             dit qu'un réglage est une matière : la fenêtre lui donne pastilles, « Teinte libre… » et « Image… »
                              (gdl_teintes_fenetre). tools/test_teintes.py échoue pour un réglage de matière oublié.
Voir docs/teintes.md."""
from __future__ import division, print_function, absolute_import
import hashlib
import os

TEINTE, IMAGE = "teinte", "image"
CHOIX = [(TEINTE, u"Teinte libre…"), (IMAGE, u"Image…")]
LARGEUR = 50.0                  # cm : largeur d'un motif, tant qu'on ne l'a pas dite
SECOURS = (150, 146, 140)
LONG, DROIT = "long", "droit"   # sens d'une image, comme gdl_matieres.TEXTURES : le haut de l'image suit la longueur, ou la verticale
# genre : début du nom du matériau, métal, rugosité, opacité
GENRES = {"laque": (u"Laque", 0.0, 0.45, 1.0), "etoffe": (u"Étoffe", 0.0, 0.9, 1.0), "metal": (u"Métal", 1.0, 0.35, 1.0), "bois": (u"Bois", 0.0, 0.55, 1.0),
          "pierre": (u"Pierre", 0.0, 0.35, 1.0), "verre": (u"Verre", 0.0, 0.03, 0.30), "email": (u"Émail", 0.0, 0.2, 1.0), "carton": (u"Carton", 0.0, 0.9, 1.0),
          "voilage": (u"Voile", 0.0, 1.0, 0.62)}
SENS = {"bois": LONG, "metal": LONG, "laque": LONG}        # une image posée là est presque toujours un bois ou un métal : le fil dans la longueur
RESERVEES = set([(138, 142, 146), (184, 203, 208), (205, 208, 209)])      # cadres, vitrages et panneaux d'Archicad (gdl_finitions.METAL_GDL…)

MATERIAUX, TEXTURES, VERRES = {}, {}, {}      # remplacés par ceux de gdl_matieres (brancher)
_PRISES, _IMAGES, _VERRES, _CODES = {}, {}, set(), {}


# ----------------------------------------------------------------------------
# Codes
# ----------------------------------------------------------------------------
def _texte(v):
    return isinstance(v, (type(""), type(u"")))


def nature(v):
    """TEINTE, IMAGE, ou None : un code de la liste du réglage."""
    if _texte(v):
        for n in (TEINTE, IMAGE):
            if v.startswith(n + ":"):
                return n
    return None


def dynamique(v):
    return nature(v) is not None


def hexa(rgb):
    return u"%02X%02X%02X" % tuple(max(0, min(255, int(q))) for q in rgb[:3])


def lire_hexa(t):
    """« #A0522D », « a0522d » ou « #a52 » -> (r, v, b), ou None."""
    t = (u"%s" % (t or u"")).strip().lstrip(u"#")
    if len(t) == 3:
        t = u"".join(c + c for c in t)
    if len(t) != 6:
        return None
    try:
        return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def teinte(rgb):
    return TEINTE + u":" + hexa(rgb)


def image(chemin, largeur=LARGEUR, rgb=SECOURS, rapport=None):
    """Code d'une image ; rapport : lu dans le fichier s'il n'est pas donné."""
    if rapport is None:
        import gdl_cadre_images
        t = gdl_cadre_images.taille_image(chemin)
        rapport = t[1] / float(t[0]) if t and t[0] and t[1] else 1.0
    return IMAGE + u":%s|%g|%.5g|%s" % (hexa(rgb), max(0.1, float(largeur)), max(1e-3, float(rapport)), chemin)


def lire(v):
    """{"nature", "rgb"} et, pour une image, {"largeur", "rapport", "chemin"} ; None si ce n'est ni une teinte ni une image, ou si le code est
    abîmé."""
    n = nature(v)
    if n is None:
        return None
    suite = v[len(n) + 1:]
    if n == TEINTE:
        c = lire_hexa(suite)
        return {"nature": n, "rgb": c} if c else None
    q = suite.split(u"|", 3)
    try:
        return {"nature": n, "rgb": lire_hexa(q[0]) or SECOURS, "largeur": max(0.1, float(q[1])), "rapport": max(1e-3, float(q[2])), "chemin": q[3]}
    except (IndexError, ValueError):
        return None


# ----------------------------------------------------------------------------
# Teinte, saturation, luminosité
# ----------------------------------------------------------------------------
def tsl(rgb):
    """(teinte de 0 à 360, saturation et luminosité de 0 à 100)."""
    import colorsys
    t, l, s = colorsys.rgb_to_hls(*[q / 255.0 for q in rgb[:3]])
    return t * 360.0, s * 100.0, l * 100.0


def de_tsl(t, s, l):
    import colorsys
    c = colorsys.hls_to_rgb((t % 360.0) / 360.0, max(0.0, min(1.0, l / 100.0)), max(0.0, min(1.0, s / 100.0)))
    return tuple(int(round(q * 255)) for q in c)


# ----------------------------------------------------------------------------
# Couleur d'objet et matériau
# ----------------------------------------------------------------------------
def brancher(materiaux, textures, verres):
    """Appelé par gdl_matieres : ses tables deviennent celles de ce module."""
    global MATERIAUX, TEXTURES, VERRES
    for ici, la in ((MATERIAUX, materiaux), (TEXTURES, textures), (VERRES, verres)):
        for c, f in ici.items():
            la.setdefault(c, f)
    MATERIAUX, TEXTURES, VERRES = materiaux, textures, verres


def _libre(c, garde):
    """La couleur c, ou la plus proche qui n'est pas déjà celle d'un autre matériau (un cran de bleu, invisible)."""
    n = 0
    while c in RESERVEES or c in MATERIAUX and not garde(MATERIAUX[c][0]):
        n += 1
        c = (c[0], c[1] if n % 8 else (c[1] + 1 if c[1] < 255 else 248), c[2] + 1 if c[2] < 255 else 248)
    return c


def _partage(_nom):
    return False


def unie(rgb, genre="laque"):
    """Couleur d'objet d'une teinte libre d'avant la 0.5.7 (code « libre » et son réglage de couleur) : même couleur, même matériau."""
    nom, metal, rugosite, opacite = GENRES[genre]
    c = tuple(max(0, min(255, int(q))) for q in rgb)
    while c in MATERIAUX and not MATERIAUX[c][0].startswith(nom + u" "):
        c = c[:2] + (c[2] + 1 if c[2] < 255 else 248,)
    MATERIAUX.setdefault(c, (nom + u" " + hexa(c), metal, rugosite, opacite, 0.0))
    return c


def rgb(v, genre="laque", sens=None, defaut=SECOURS):
    """Couleur d'objet d'une valeur de réglage : liste [r, v, b] rendue telle quelle ; teinte ou image, inscrite avec son matériau."""
    if not _texte(v):
        return tuple(int(q) for q in (v or defaut)[:3])
    q = lire(v)
    if q is None:
        return tuple(defaut)
    cle = (v, genre, sens)
    if cle in _PRISES:
        return _PRISES[cle]
    debut, metal, rugosite, opacite = GENRES[genre]
    if q["nature"] == TEINTE:
        c = _libre(q["rgb"], lambda nom: nom == debut + u" " + hexa(q["rgb"]))
        MATERIAUX.setdefault(c, (debut + u" " + hexa(q["rgb"]), metal, rugosite, opacite, 0.0))
    else:
        c = _libre(q["rgb"], _partage)
        fichier = os.path.splitext(os.path.basename(q["chemin"].replace(u"\\", u"/")))[0]
        nom = u"Image %s %s" % (fichier, hashlib.md5((u"%s|%s" % (genre, q["chemin"])).encode("utf-8")).hexdigest()[:6])
        MATERIAUX[c] = (nom, metal, rugosite, opacite, 0.0)
        TEXTURES[c] = (q["chemin"], q["largeur"] / 100.0, sens or SENS.get(genre, DROIT), q["rapport"])
        _IMAGES[c] = q
    if genre == "verre":
        _VERRES.add(c)
        VERRES[c] = (1.52, 0.0)
    _PRISES[cle], _CODES[c] = c, v
    return c


def _t(c):
    return tuple(int(q) for q in c[:3])


def image_de(c):
    """L'image inscrite sous cette couleur d'objet (lire), ou None."""
    return _IMAGES.get(_t(c))


def inscrite(c):
    """Vrai si cette couleur d'objet vient d'une teinte libre ou d'une image."""
    return _t(c) in _CODES


def est_verre(c):
    return _t(c) in _VERRES


def signature(couleurs):
    """Codes des teintes et images parmi ces couleurs, pour le nom d'un bloc ; "" s'il n'y en a pas (nom inchangé)."""
    return u";".join(sorted(set(_CODES[_t(c)] for c in couleurs if _t(c) in _IMAGES)))


def manque(v):
    """Phrase si le fichier d'une image n'est plus là ; u"" sinon."""
    q = lire(v) if nature(v) == IMAGE else None
    if q is None or os.path.isfile(q["chemin"]):
        return u""
    return u"Image introuvable : %s. La couleur de secours la remplace ; remettez le fichier, ou choisissez-en un autre." % q["chemin"]


class Table(dict):
    """Table {code: couleur} d'un outil, qui comprend aussi les teintes libres et les images."""
    def __init__(self, d, genre="laque", sens=None):
        dict.__init__(self, d)
        self.genre, self.sens = genre, sens

    def __missing__(self, code):
        if not dynamique(code):
            raise KeyError(code)
        return rgb(code, self.genre, self.sens)

    def get(self, code, defaut=None):
        return self[code] if dynamique(code) else dict.get(self, code, defaut)


# ----------------------------------------------------------------------------
# Réglages
# ----------------------------------------------------------------------------
class Matiere(object):
    """Ce que la fenêtre doit savoir d'un réglage de matière. couleur(code) -> (r, v, b), ou None (« comme… », « sans »).
    ancien : (code « libre », réglage de sa couleur) d'avant la 0.5.7, compris mais plus proposé. libre, image : proposés ou non."""
    def __init__(self, couleur, ancien=None, libre=True, image=True):
        self.couleur, self.ancien, self.libre, self.image = couleur, ancien, libre, image

    def choix(self, options):
        L = [(o[0], o[1]) for o in options if self.ancien is None or o[0] != self.ancien[0]]
        return L + (CHOIX[:1] if self.libre else []) + (CHOIX[1:] if self.image else [])


def marquer(p, couleurs=None, ancien=None, libre=True, image=True):
    """Fait du réglage p un réglage de matière ; rend p. couleurs : {code: couleur}, [(code, libellé, couleur)] ou f(code)."""
    if isinstance(couleurs, (list, tuple)):
        couleurs = dict((c[0], c[2]) for c in couleurs)
    p.matiere = Matiere(couleurs if callable(couleurs) else (couleurs or {}).get, ancien, libre, image)
    return p
