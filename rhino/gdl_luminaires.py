# -*- coding: utf-8 -*-
"""Luminaires : à quoi sert chacun, et ses autres usages. Les pièces elles-mêmes sont dans gdl_mobilier_luminaires.py
et gdl_mobilier_pieces.py.

Un luminaire dont le réglage « Format » change l'usage (la lanterne de papier est un lampadaire, une suspension ou un
plafonnier) a une entrée du sélecteur par usage : « MOBILIER2:lanterne_papier|plafonnier ». C'est la même pièce, ouverte
sur ce format : l'objet posé garde l'identifiant de la pièce, sa fenêtre et tous ses formats.
Rien de Rhino n'est importé au chargement (gdl_catalogue s'en sert). Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import

PREFIX = "MOBILIER2:"
CATEGORIE = u"Luminaires"
APPLIQUES, SUSPENSIONS, A_POSER, LAMPADAIRES, PLAFONNIERS = u"Appliques", u"Suspensions", u"Lampes à poser", u"Lampadaires", u"Plafonniers"
USAGES = (APPLIQUES, SUSPENSIONS, A_POSER, LAMPADAIRES, PLAFONNIERS)     # ordre des rubriques

# pièce, à son format de départ -> usage ; tools/test_vignettes.py échoue s'il en manque une
USAGE = {}
for _u, _cles in (
        (APPLIQUES, "rivage_29 rivage_22 rivage_20x50 applique applique_cone lampe_ampoule"),
        (SUSPENSIONS, "suspension_feutre suspension_disque suspension_coupe suspension_fonte suspension_dome suspension_tente suspension_tournee "
                      "suspension_echancree suspension_jupe suspension_tube suspension_borne suspension_ligne suspension_opale suspension_tressee "
                      "lustre_etoile lustre_arbre lustre_diabolos"),
        (A_POSER, "lampe_plissee lampe_boule lampe_lignes lampe_bureau lampe_carree lampe_vase lampe_champignon lampe_disque lampe_poignee "
                  "lampe_cone lampe_socle lampe_galet lampe_phare lampe_visiere lampe_aile lanterne_tressee"),
        (LAMPADAIRES, "lampadaire_globe lanterne_papier liseuse_arc lampadaire_tresse")):
    USAGE.update((_c, _u) for _c in _cles.split())

# autres usages d'une pièce : (pièce, format, usage, nom)
AUTRES = [
    ("lampe_ampoule", "potence", A_POSER, u"Lampe à ampoule nue"),
    ("lampe_ampoule", "tige", PLAFONNIERS, u"Plafonnier à ampoule nue"),
    ("lampe_ampoule", "demi_lune", SUSPENSIONS, u"Suspension à demi-lune"),
    ("lampe_boule", "applique", APPLIQUES, u"Applique à boule de verre"),
    ("lampe_boule", "suspension", SUSPENSIONS, u"Suspension à boule de verre"),
    ("lampe_lignes", "suspension", SUSPENSIONS, u"Suspension globe à filets"),
    ("lampe_lignes", "sol", LAMPADAIRES, u"Lampadaire globe à filets"),
    ("lanterne_papier", "applique", APPLIQUES, u"Applique en papier"),
    ("lanterne_papier", "suspension", SUSPENSIONS, u"Suspension en papier"),
    ("lanterne_papier", "table", A_POSER, u"Lampe en papier"),
    ("lanterne_papier", "plafonnier", PLAFONNIERS, u"Plafonnier en papier"),
    ("lustre_diabolos", "applique", APPLIQUES, u"Applique à diabolos"),
    ("lampe_visiere", "sol", LAMPADAIRES, u"Lampadaire à visière"),
    ("lampe_aile", "mur", APPLIQUES, u"Applique à deux ailes"),
    ("lampe_aile", "sol", LAMPADAIRES, u"Lampadaire à deux ailes"),
]
_AUTRES = dict((PREFIX + c + "|" + f, (c, f, u, n)) for c, f, u, n in AUTRES)


def _nu(choix):
    return choix[len(PREFIX):].partition("|")[0] if choix.startswith(PREFIX) else None


def usage(choix):
    """Usage d'une entrée du sélecteur, ou None si ce n'est pas un luminaire."""
    return _AUTRES[choix][2] if choix in _AUTRES else USAGE.get(_nu(choix))


def est_luminaire(choix):
    return usage(choix) is not None or _nu(choix) in USAGE


def autre(choix):
    """(pièce, format, usage, nom) d'une entrée d'un autre usage, sinon None."""
    return _AUTRES.get(choix)


def choix_pose(ident, valeurs):
    """Entrée du sélecteur d'un luminaire posé, d'après son format ; l'identifiant lui-même s'il n'y en a pas d'autre."""
    c = "%s|%s" % (ident, (valeurs or {}).get("format"))
    return c if c in _AUTRES else ident


def familles():
    return {"Mobilier": dict((n, [("", PREFIX + c + "|" + f, None, "Essentiel", "Curiosity")]) for c, f, _u, n in AUTRES)}


# ----------------------------------------------------------------------------
# Lecture des fiches (importe les pièces, donc Rhino)
# ----------------------------------------------------------------------------
def _pieces():
    import gdl_mobilier_pieces
    return gdl_mobilier_pieces.PIECES


def _hauteur(p):
    """Réglage de hauteur (câble compris) d'une fiche : (nom, libellé, genre, défaut, mini, maxi, choix), ou None."""
    return next((q for q in p.get("params") or () if q[0] == "ZZYZX"), None)


def dimensions(p, format_=None, hauteur=None):
    """(largeur, profondeur, hauteur) d'une pièce à ce format."""
    if not p.get("dims"):
        A, B, Z = p["taille"]
        return A, B, hauteur if hauteur and _hauteur(p) else Z
    v, h = dict(p["reglages"]), _hauteur(p)
    v["ZZYZX"] = hauteur or (h[3] if h else p["taille"][2])
    if format_:
        v["format"] = format_
    return tuple(p["dims"](v))


def fiches():
    """{choix: fiche} des autres usages, pour gdl_catalogue : la fiche de la pièce, à ses cotes dans ce format."""
    out = {}
    for choix, (c, f, _u, n) in _AUTRES.items():
        p = _pieces().get(c)
        if p is not None:
            out[choix] = dict(p, nom=n, taille=dimensions(p, f),
                              phrase=u"Dessiné d'après plan coté. C'est un autre format de la pièce « %s »." % _texte(p["nom"]))
    return out


def _texte(t):
    return t if isinstance(t, type(u"")) else t.decode("utf-8")


def spec(choix):
    """Fiche d'objet d'une entrée d'un autre usage : celle de la pièce, ouverte sur ce format. None sinon."""
    if choix not in _AUTRES:
        return None
    import gdl_mobilier_pieces
    c, f, _u, _n = _AUTRES[choix]
    s = gdl_mobilier_pieces.spec(c)
    for p in s["general"] if s else ():
        if p.name == "format":
            p.default = f
    return s


# ----------------------------------------------------------------------------
# Dans une disposition (gdl_disposer)
# ----------------------------------------------------------------------------
def disposables():
    """Les autres usages, proposés aux dispositions avec les pièces du mobilier."""
    def un(c, f, n):
        p = _pieces()[c]

        def objet(d, r):
            from gdl_matieres import plaquer_tout
            return plaquer_tout(p["objet"](d, r))
        return {"nom": str(n) if str is not bytes else n.encode("utf-8"), "objet": objet, "tailles": [dimensions(p, f)],
                "reglages": dict(p["reglages"], format=f, detail="intermediaire"), "famille": "Luminaires",
                "encombrement": lambda d, r: dimensions(p, f, d["ZZYZX"])}
    return [un(c, f, n) for c, f, _u, n in AUTRES if c in _pieces()]


_NOMS = {}


def hauteurs(nom):
    """(hauteur minimale, maximale) d'un luminaire pendu dont la longueur de câble se règle, d'après son nom dans une
    disposition ; None pour les autres. L'abat-jour garde sa taille : seul le câble change."""
    if not _NOMS:
        for c, f, n in [(c, None, _texte(_pieces()[c]["nom"])) for c in USAGE if c in _pieces()] + [(c, f, n) for c, f, _u, n in AUTRES]:
            p = _pieces().get(c)
            h = _hauteur(p) if p else None
            suit = h is not None and dimensions(p, f, 1.5)[2] != dimensions(p, f, 1.6)[2]
            _NOMS[n] = (h[4], h[5]) if suit else None
    return _NOMS.get(_texte(nom))


def noms():
    """Noms, dans une disposition, de tous les luminaires."""
    hauteurs(u"")
    return set(_NOMS)
