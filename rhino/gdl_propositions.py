# -*- coding: utf-8 -*-
"""Partir de ce qu'on a dessiné : ce que chaque outil accepte, et dans quel ordre le proposer. Mode d'emploi : docs/propositions.md

gdl_selection.lire décrit la sélection (dictionnaire de mesures en mètres) ; propositions() en tire huit cartes au plus, une
par outil, ce qui manque de peu, et quoi dessiner si rien ne convient. TOUTES les règles sont dans REGLES, une par ligne :

    R(choix, nom, phrase, {ce que l'outil demande}, rang, au besoin [({condition}, autre rang)])

Ajouter un outil, c'est ajouter sa ligne (tapis, coussin, rideau…). Deux lignes du même outil : celle du plus petit rang est
gardée. « demande » n'emploie que les mots de CRITERES. Un rang plus petit passe devant. Une exigence manquée, et une
seule, donne la ligne discrète « Banquette : la courbe monte de 12 cm, la mettre à plat » si le critère sait le dire.
Ces règles sont vérifiées contre les outils eux-mêmes par tools/test_propositions.py.
Ce fichier ne dépend pas de Rhino. Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import

MAXI = 8              # propositions montrées
PRESQUE = 2           # lignes discrètes
PLAFOND = 1.8         # m : au-dessus, la ligne est sans doute celle d'un plafond
COURBE, SURFACE, VOLUME, MAILLAGE, POINTS, PLUSIEURS, AUTRE = "courbe", "surface", "volume", "maillage", "points", "plusieurs", "autre"
SALLE = 2.5           # m : plus petit côté d'une pièce où l'on range des tables


def metres(x):
    """0.4 -> « 40 cm » ; 4.2 -> « 4,20 m »."""
    return (u"%d cm" % round(x * 100) if x < 0.995 else u"%.2f m" % x).replace(u".", u",")


# ----------------------------------------------------------------------------
# Critères : nom -> f(sélection, valeur demandée) : None si c'est bon, sinon ce qui manque (u"" : manque, sans rien à en dire)
# ----------------------------------------------------------------------------
def _egal(cle, dire=None):
    def f(s, v):
        if bool(s.get(cle)) == bool(v):
            return None
        return (dire(s, v) if dire else u"") or u""
    return f


def _entre(cle, court=u"", part=0.7):
    """Entre deux bornes (None : sans borne). court : ce qu'on dit d'une mesure trop petite, si elle atteint cette part du minimum."""
    def f(s, v):
        x, (lo, hi) = s.get(cle), v
        if x is None or (hi is not None and x > hi):
            return u""
        if lo is not None and x < lo - 1e-9:
            return court % (metres(lo), metres(x)) if court and x > lo * part else u""
        return None
    return f


def _fermee(s, v):
    # à fermer seulement si les deux bouts se font face : personne ne ferme une ligne droite
    return u"fermer la courbe" if v and not s.get("droite") and s.get("jour", 1.0) < 0.35 else u""


CRITERES = {
    "genre": lambda s, v: None if s["genre"] in (v if isinstance(v, tuple) else (v,)) else u"",
    "fermee": _egal("fermee", _fermee),
    "a_plat": _egal("a_plat", lambda s, v: u"la courbe monte de %s, la mettre à plat" % metres(s["dz"]) if v and s["genre"] == COURBE and not s.get("debout")
                    and 0 < s.get("dz", 0) < 0.25 * max(s.get("longueur", 0), 0.1) else u""),
    "plane": _egal("plane"),
    "debout": _egal("debout", lambda s, v: u"dresser le rectangle sur un mur" if v and s.get("rectangle") and s.get("a_plat") and s["grand"] < 1.5 else u""),
    "dressee": _egal("dressee"),                    # courbe fermée tracée sur un mur
    "verticale": _egal("verticale"),
    "brisee": _egal("brisee", lambda s, v: u"il lui faut des segments droits, sans arc" if v else u""),
    "recoupe": _egal("recoupe", lambda s, v: u"la courbe se recoupe"),
    "rectangle": _egal("rectangle"),
    "longueur": _entre("longueur", u"il faut %s de long, la courbe fait %s", 0.33),
    "en_plan": _entre("en_plan", u"il faut %s de long en plan, la courbe fait %s", 0.33),
    "petit": _entre("petit", u"il faut %s de large, il y a %s"),
    "grand": _entre("grand", u"il faut %s de long, il y a %s"),
    "largeur": _entre("largeur", u"il faut %s de large, il y a %s"),       # d'une forme dressée : le petit côté peut être sa hauteur
    "haut": _entre("haut", u"il faut %s de haut, il y a %s"),
    "z": _entre("z"),
    "aire": _entre("aire"),
    "sur_mur": _egal("sur_mur", lambda s, v: s.get("refus_fenetre") if s.get("dressee") else u""),
    "au_pied": _egal("au_pied", lambda s, v: s.get("refus_porte") if s.get("sur_mur") and s.get("refus_porte") else u""),       # courbe d'une porte
    "scene": _egal("scene", lambda s, v: u"sélectionner aussi la ligne de scène" if s["genre"] != PLUSIEURS else u""),
    "solide": _egal("solide", lambda s, v: u"le volume n'est pas fermé" if s.get("mur") else u""),
    "mur": _egal("mur"),
    "dalle": _egal("dalle"),
    "plantable": _egal("plantable"),
    "fenetres": _egal("fenetres"),
    "portes": _egal("portes"),
}


def aire(q):
    """Aire du contour [(x, y)], dernier point égal au premier."""
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, q[1:]))) / 2.0


def se_croise(q, ferme):
    """La ligne brisée [(x, y)] se croise-t-elle ? Deux segments voisins ne comptent pas."""
    n = len(q) - 1
    def cote(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i in range(n):
        a, b = q[i], q[i + 1]
        for j in range(i + 2, n - (1 if ferme and i == 0 else 0)):
            c, d = q[j], q[j + 1]
            if (max(a[0], b[0]) >= min(c[0], d[0]) and max(c[0], d[0]) >= min(a[0], b[0]) and
                    cote(a, b, c) * cote(a, b, d) <= 0 and cote(c, d, a) * cote(c, d, b) <= 0):
                return True
    return False


def manques(s, demande):
    """[ce qui manque à cette sélection] ; vide si elle convient."""
    return [m for m in (CRITERES[c](s, v) for c, v in sorted(demande.items())) if m is not None]


# ----------------------------------------------------------------------------
# Règles
# ----------------------------------------------------------------------------
def R(choix, nom, phrase, demande, rang, sinon=(), dernier=False):
    """dernier : le type posé la dernière fois avec le bouton de l'outil remplace celui-ci."""
    return {"choix": choix, "outil": choix.partition(u":")[0], "nom": nom, "phrase": phrase, "demande": demande, "rang": rang,
            "sinon": sinon, "dernier": dernier}


def _avec(d, **plus):
    return dict(d, **plus)


OUVERTE = {"genre": COURBE, "fermee": False, "verticale": False}
CONTOUR = {"genre": COURBE, "fermee": True, "a_plat": True, "recoupe": False}            # fermé, à plat
SUR_MUR = {"genre": COURBE, "fermee": True, "debout": True}                              # fermé, dressé
MUR_PLAN = {"genre": SURFACE, "plane": True, "debout": True}
SOL = {"genre": SURFACE, "plane": True, "a_plat": True}
VRAI_MUR = {"genre": VOLUME, "solide": True, "mur": True}
CLIC = u" Cliquer ensuite la face."

REGLES = [
    # -- le long d'une courbe
    R(u"GARDE-CORPS:Panneaux", u"Garde-corps", u"Il suit la courbe, à la hauteur demandée par la norme.",
      {"genre": COURBE, "verticale": False, "dressee": False, "longueur": (0.3, None)}, 10,
      [({"fermee": True, "grand": (None, 3.5)}, 45), ({"fermee": True}, 22), ({"z": (PLAFOND, None)}, 16)], dernier=True),
    R(u"BANQUETTE:Art déco cannelée", u"Banquette", u"Assise et dossier d'un seul tenant ; la courbe est le fond, côté mur.",
      {"genre": COURBE, "a_plat": True, "recoupe": False, "longueur": (0.4, None)}, 20,
      [({"fermee": True, "grand": (None, 3.5)}, 60), ({"fermee": True}, 40), ({"z": (PLAFOND, None)}, 45)], dernier=True),
    R(u"CUISINE:Complète", u"Cuisine", u"Meubles bas, meubles hauts et plan de travail ; la courbe est le pied du mur.",
      _avec(OUVERTE, a_plat=True, brisee=True, recoupe=False, longueur=(0.6, None)), 30,
      [({"z": (PLAFOND, None)}, 50), ({"longueur": (15.0, None)}, 70)]),
    R(u"CUISINE:Îlot", u"Îlot de cuisine", u"La courbe est le bord du plan de travail, meubles dessous.",
      _avec(CONTOUR, petit=(0.7, 3.0), grand=(1.0, 6.0)), 30, [({"rectangle": False}, 32)]),
    R(u"MAIN:GDL_Escalier|courbe", u"Escalier", u"Il monte en suivant la courbe, du premier au dernier point.",
      _avec(OUVERTE, en_plan=(2.5, 40.0)), 40, [({"en_plan": (12.0, None)}, 65)]),
    R(u"MAIN:GDL_Escalier|tremie", u"Escalier dans une trémie", u"Le plus simple qui tient dans le rectangle.",
      _avec(CONTOUR, rectangle=True, petit=(0.9, 6.0), grand=(2.0, 10.0)), 20, [({"petit": (3.2, None)}, 48)]),
    R(u"MOULURE:corniche_doucine", u"Corniche", u"Un profil continu en haut du mur, coupé d'onglet aux angles.",
      {"genre": COURBE, "plane": True, "verticale": False, "dressee": False, "longueur": (0.1, None), "z": (PLAFOND, None)}, 12),
    R(u"MOULURE:plinthe_doucine", u"Plinthe", u"Un profil continu au pied du mur, coupé d'onglet aux angles.",
      {"genre": COURBE, "plane": True, "verticale": False, "dressee": False, "longueur": (0.1, None), "z": (None, 0.3)}, 50,
      [({"fermee": True, "grand": (None, 3.5)}, 70)]),
    R(u"MOULURE:cimaise_tore", u"Moulure", u"Un profil continu le long de la courbe, coupé d'onglet aux angles.",
      {"genre": COURBE, "plane": True, "verticale": False, "dressee": False, "longueur": (0.1, None), "z": (0.3, PLAFOND)}, 40),
    R(u"MOULURE:cimaise_tore", u"Moulure", u"Un panneau dessiné au mur par un profil continu, coupé d'onglet aux angles.",
      {"genre": COURBE, "plane": True, "dressee": True, "longueur": (0.3, None)}, 40),
    R(u"EMPRISE:luminaires_ligne", u"Luminaires alignés", u"Des suspensions à pas régulier sous la courbe, tracée au plafond.",
      _avec(OUVERTE, en_plan=(1.0, None), z=(PLAFOND, None)), 14),
    R(u"TOUR:courbe", u"Pièce tournée", u"La courbe est le demi-profil d'un balustre, d'un pied ou d'un pot ; un clic donne l'axe.",
      {"genre": COURBE, "fermee": False, "plane": True, "recoupe": False, "a_plat": False, "longueur": (0.02, 3.0)}, 58, [({"longueur": (None, 1.4)}, 12)]),
    R(u"TOUR:courbe", u"Pièce tournée", u"La courbe, dessinée à plat comme une élévation, est le demi-profil ; un clic donne l'axe.",
      {"genre": COURBE, "fermee": False, "plane": True, "recoupe": False, "a_plat": True, "petit": (0.003, 0.6), "longueur": (0.02, 3.0)}, 58),
    # -- dans une courbe fermée
    R(u"PIEDS:fuseau", u"Table ou meuble sur pieds", u"Un plateau au contour de la courbe, et ses pieds dessous.",
      _avec(CONTOUR, petit=(0.15, 3.0), grand=(0.2, 5.0)), 12, [({"grand": (3.0, None)}, 42)], dernier=True),
    R(u"EMPRISE:luminaires", u"Luminaires sur trame", u"Des suspensions en trame régulière dans le contour, tracé au plafond.",
      _avec(CONTOUR, petit=(1.5, None), z=(PLAFOND, None)), 10),
    R(u"EMPRISE:tables", u"Tables et chaises", u"Autant de tables que la pièce en contient, passages compris.",
      _avec(CONTOUR, petit=(SALLE, None)), 15, [({"petit": (None, 3.5)}, 44)]),
    R(u"PARTERRE:parterre", u"Parterre de sièges", u"Des rangs tournés vers la scène, avec allées et places accessibles.",
      _avec(CONTOUR, petit=(5.0, None), scene=True), 25),
    R(u"FENETRE:", u"Fenêtre", u"Le mur est percé à la forme de la courbe, et la fenêtre posée.",
      {"genre": COURBE, "fermee": True, "a_plat": False, "sur_mur": True, "recoupe": False, "petit": (0.30, 12.0)}, 5),
    R(u"PORTE:", u"Porte", u"Le mur est percé jusqu'au sol à la forme de la courbe, et la porte posée.",
      {"genre": COURBE, "fermee": True, "a_plat": False, "au_pied": True, "recoupe": False, "petit": (0.50, 12.0)}, 4),
    R(u"CADRE:Baguette chêne", u"Cadre", u"Un cadre et son image, au format du rectangle.",
      _avec(SUR_MUR, rectangle=True, petit=(0.08, 3.0), grand=(0.08, 3.0)), 10, dernier=True),
    R(u"EMPRISE:cadres", u"Accrochage de cadres", u"Plusieurs cadres serrés dans le contour.",
      _avec(SUR_MUR, petit=(1.0, None)), 25),
    R(u"EMPRISE:appliques", u"Rangée d'appliques", u"Des appliques à la même hauteur et à pas régulier.",
      _avec(SUR_MUR, haut=(2.0, None), largeur=(1.2, None)), 30),
    R(u"TAPIS:uni", u"Tapis", u"Un tapis à la forme du contour, à poils ou ras.", _avec(CONTOUR, petit=(0.4, 4.0), z=(None, PLAFOND)), 22, dernier=True),
    R(u"COUSSIN:Décor", u"Coussin", u"Un coussin gonflé à la forme du contour, posé par le calcul.", _avec(CONTOUR, petit=(0.2, 1.2), grand=(0.2, 1.5)), 34, dernier=True),
    # -- sur une surface
    R(u"MUR-RIDEAU:Mur-rideau", u"Mur-rideau", u"Montants, traverses et panneaux suivent la surface.",
      {"genre": SURFACE, "petit": (0.3, None)}, 10, [({"a_plat": True}, 40)]),
    R(u"MUR-RIDEAU:Boiseries", u"Boiseries", u"Des panneaux moulurés, en lambris sur la surface.",
      {"genre": SURFACE, "debout": True, "petit": (0.3, None)}, 15),
    R(u"EMPRISE:appliques", u"Rangée d'appliques", u"Des appliques à la même hauteur et à pas régulier.",
      _avec(MUR_PLAN, haut=(2.0, None), largeur=(1.2, None)), 20),
    R(u"EMPRISE:cadres", u"Accrochage de cadres", u"Plusieurs cadres serrés sur le mur.", _avec(MUR_PLAN, petit=(1.0, None)), 25),
    R(u"EMPRISE:luminaires", u"Luminaires sur trame", u"Des suspensions en trame régulière sous la surface, prise pour un plafond.",
      _avec(SOL, petit=(1.5, None), z=(PLAFOND, None)), 12),
    R(u"EMPRISE:tables", u"Tables et chaises", u"Autant de tables que le sol en contient, passages compris.", _avec(SOL, petit=(SALLE, None)), 11),
    R(u"PARTERRE:parterre", u"Parterre de sièges", u"Des rangs tournés vers la scène, avec allées et places accessibles.",
      _avec(SOL, petit=(5.0, None), scene=True), 25),
    R(u"RIDEAU:rideau", u"Rideau", u"La surface devient un rideau plissé, pendu à sa tringle.",
      {"genre": SURFACE, "debout": True, "largeur": (0.4, None), "haut": (0.5, None)}, 12),
    R(u"TAPIS:uni", u"Tapis", u"Un tapis à la forme de la surface, trous compris.", _avec(SOL, petit=(0.4, 4.0), z=(None, PLAFOND)), 13, dernier=True),
    R(u"COUSSIN:Décor", u"Coussin", u"Un coussin gonflé à la forme de la surface, posé par le calcul.", _avec(SOL, petit=(0.2, 1.2), grand=(0.2, 1.5)), 34, dernier=True),
    # -- sur un volume : la face se clique ensuite
    R(u"FENETRE:", u"Fenêtre", u"Une forme prête, à placer d'un clic sur le mur, qui est percé.", VRAI_MUR, 10),
    R(u"PORTE:", u"Porte", u"Battante, coulissante ou passage libre, à placer d'un clic au pied du mur, qui est percé.", _avec(VRAI_MUR, haut=(2.0, None)), 12),
    R(u"MUR-RIDEAU:Boiseries", u"Boiseries", u"Des panneaux moulurés, en lambris sur une face." + CLIC, _avec(VRAI_MUR, haut=(0.5, None)), 20),
    R(u"EMPRISE:cadres", u"Accrochage de cadres", u"Plusieurs cadres serrés sur le mur." + CLIC, _avec(VRAI_MUR, haut=(1.2, None)), 25),
    R(u"EMPRISE:appliques", u"Rangée d'appliques", u"Des appliques à la même hauteur, à pas régulier." + CLIC, _avec(VRAI_MUR, haut=(2.0, None)), 30),
    R(u"EMPRISE:tables", u"Tables et chaises", u"Autant de tables que la dalle en contient." + CLIC,
      {"genre": VOLUME, "dalle": True, "petit": (SALLE, None)}, 10),
    R(u"MUR-RIDEAU:Mur-rideau", u"Mur-rideau", u"Montants, traverses et panneaux sur une face du volume." + CLIC,
      {"genre": VOLUME, "dalle": False}, 35),
    # -- plusieurs objets
    R(u"PARTERRE:parterre", u"Parterre de sièges", u"Des rangs dans la salle, tournés vers la scène, avec allées et places accessibles.",
      {"genre": PLUSIEURS, "scene": True}, 5),
    R(u"FENETRE:", u"Fenêtres", u"Chaque courbe posée sur un mur devient une fenêtre, et le mur est percé.", {"genre": PLUSIEURS, "fenetres": True}, 10),
    R(u"PORTE:", u"Portes", u"Chaque courbe posée au pied d'un mur devient une porte, et le mur est percé.", {"genre": PLUSIEURS, "portes": True}, 9),
    # -- végétation : presque tout lui convient, elle vient après
    R(u"VEGETATION:tilleul_rue", u"Alignement d'arbres", u"Des arbres à pas régulier le long de la courbe.", _avec(OUVERTE, en_plan=(12.0, None)), 60),
    R(u"VEGETATION:lavande", u"Plantes alignées", u"Des plantes à pas régulier le long de la courbe.", _avec(OUVERTE, en_plan=(0.5, None)), 60),
    R(u"EMPRISE:vegetation", u"Végétation dans une emprise", u"Arbustes et vivaces répartis au hasard dans le contour.", _avec(CONTOUR, petit=(3.0, None)), 30),
    R(u"VEGETATION:lavande", u"Massif de plantes", u"Le contour est rempli de plantes.", _avec(CONTOUR, petit=(0.8, 3.0), aire=(0.6, None)), 55),
    R(u"EMPRISE:vegetation", u"Végétation dans une emprise", u"Arbustes et vivaces répartis au hasard sur la surface.", _avec(SOL, petit=(3.0, None)), 20),
    R(u"VEGETATION:lavande", u"Plantes", u"La surface est plantée, en suivant son relief.", {"genre": (SURFACE, MAILLAGE), "plantable": True, "petit": (0.8, None)}, 30),
    R(u"VEGETATION:lavande", u"Plantes", u"Le dessus du volume est planté.", {"genre": VOLUME, "dalle": True, "plantable": True}, 30),
    R(u"VEGETATION:olivier", u"Plantes", u"Une plante sur chaque point.", {"genre": POINTS}, 10),
    R(u"VEGETATION:lavande", u"Plantes", u"Points, courbes et surfaces sont plantés ensemble.", {"genre": PLUSIEURS, "plantable": True}, 40),
]
# deux lignes d'outils différents qui rempliraient la même case : l'outil d'une ligne EMPRISE est ce qu'elle pose
FAMILLE = {u"EMPRISE:vegetation": u"VEGETATION", u"EMPRISE:luminaires_ligne": u"EMPRISE:luminaires", u"MUR-RIDEAU:Boiseries": u"BOISERIES"}


def outil(regle):
    """Ce qui ne doit paraître qu'une fois : l'outil, ou, pour une disposition, ce qu'elle pose."""
    c = regle["choix"]
    return FAMILLE.get(c, c if regle["outil"] == u"EMPRISE" else regle["outil"])


# ----------------------------------------------------------------------------
# Ce que la fenêtre écrit
# ----------------------------------------------------------------------------
def titre(s):
    """« Avec cette courbe », « Avec ce rectangle », « Avec ces 4 points »…"""
    g = s["genre"]
    if g == COURBE:
        return u"Avec ce rectangle" if s.get("rectangle") else u"Avec cette courbe"
    if g == POINTS:
        return u"Avec ce point" if s["nombre"] == 1 else u"Avec ces %d points" % s["nombre"]
    if g == VOLUME:
        return u"Avec ce mur" if s.get("mur") else u"Avec cette dalle" if s.get("dalle") else u"Avec ce volume"
    return {SURFACE: u"Avec cette surface", MAILLAGE: u"Avec ce maillage", PLUSIEURS: u"Avec ces %d objets" % s.get("nombre", 0)}.get(g, u"Avec cette sélection")


def detail(s):
    """Ce que Curiosity a compris du dessin, en une ligne ; elle permet de voir une erreur d'unité ou une courbe mal fermée."""
    g, d = s["genre"], []
    if g == COURBE:
        r = bool(s.get("rectangle"))
        if r:
            d = [u"%s × %s" % (metres(s["petit"]), metres(s["grand"]))]
        else:
            d = [u"droite" if s["droite"] else u"ligne brisée" if s["brisee"] else u"courbe", u"fermée" if s["fermee"] else u"ouverte"]
            if s["droite"]:
                d = d[:1]
            d.append(metres(s["longueur"]))
        d.append(u"verticale" if s["verticale"] else u"à plat" if s["a_plat"] else (u"dressé sur un mur" if r else u"dressée sur un mur") if s.get("sur_mur") else
                 (u"dressé" if r else u"dressée") if s["debout"] and s["fermee"] else u"en pente")
        if s["a_plat"] and s["z"] >= 0.3:
            d.append(u"à %s de haut" % metres(s["z"]))
    elif g == SURFACE:
        d = [u"plane" if s["plane"] else u"courbe", u"verticale" if s["debout"] else u"horizontale" if s["a_plat"] else u"inclinée" if s["plane"] else u"en relief",
             u"%s × %s" % (metres(s["petit"]), metres(s["grand"]))]
    elif g == VOLUME:
        d = [u"volume fermé" if s["solide"] else u"volume ouvert", u"%s de haut" % metres(s["haut"])]
    elif g == PLUSIEURS:
        noms = ((COURBE, u"courbe"), (SURFACE, u"surface"), (VOLUME, u"volume"), (MAILLAGE, u"maillage"), (POINTS, u"point"))
        d = [u"%d %s%s" % (s["compte"][k], n, u"s" if s["compte"][k] > 1 else u"") for k, n in noms if s["compte"].get(k)]
    t = u", ".join(d)
    if s.get("ignores"):
        t += u" ; %d autre%s objet%s laissé%s de côté" % ((s["ignores"],) + (u"s" if s["ignores"] > 1 else u"",) * 3)
    return t[:1].upper() + t[1:]


DESSINER = (u"Une ligne au sol donne un garde-corps, une banquette, une cuisine ou un escalier. Un rectangle sur un mur donne une fenêtre ou "
            u"un cadre ; à plat, une table ou un escalier dans sa trémie. Une surface donne un mur-rideau, un point donne une plante.")


def vide(s):
    """(pourquoi rien ne convient, quoi dessiner)"""
    g = s["genre"]
    if g == COURBE and s["verticale"]:
        return u"Une ligne verticale ne dit pas de quel côté poser.", DESSINER
    if g == COURBE and s["longueur"] < 0.3:
        return (u"Cette courbe ne mesure que %s." % (u"%.1f mm" % (s["longueur"] * 1000)).replace(u".", u","),
                u"Le dessin est en %s : vérifier l'unité du document, ou tracer plus grand." % s.get("unite", u"une autre unité"))
    if g == COURBE and s.get("recoupe"):
        return u"Cette courbe se recoupe.", u"Tracer un contour qui ne se croise pas."
    if g == PLUSIEURS:
        return u"Les outils prennent un objet à la fois, et aucun ne part de cet ensemble.", u"N'en garder qu'un, ou une salle et sa ligne de scène, ou des courbes fermées sur un mur."
    if g == AUTRE:
        return u"Aucun outil ne part de %s." % s.get("quoi", u"cet objet"), s.get("conseil") or DESSINER
    return u"Cette forme ne convient à aucun outil.", DESSINER


def _rang(regle, s):
    return next((r for d, r in regle["sinon"] if not manques(s, d)), regle["rang"])


def propositions(s, derniers=None, essai=None, regles=None, connus=None):
    """{"titre", "detail", "cartes": [{"choix", "nom", "phrase"}], "presque": [texte], "vide": None ou (pourquoi, quoi)}
    derniers : {outil: dernier choix posé} ; connus : choix qui existent. essai(choix) : le refus de l'outil lui-même, ou None ;
    il n'est demandé que pour les règles qui conviennent déjà, dans l'ordre, jusqu'à huit."""
    bonnes, presque, pris = [], [], set()
    for i, r in enumerate(REGLES if regles is None else regles):
        m = manques(s, r["demande"])
        if not m:
            bonnes.append((_rang(r, s), i, r))
        elif len(m) == 1 and m[0]:
            presque.append((_rang(r, s), i, r, m[0]))
    cartes = []
    for _rg, i, r in sorted(bonnes, key=lambda t: t[:2]):
        o = outil(r)
        if o in pris or len(cartes) >= MAXI:
            continue
        choix, d = r["choix"], (derniers or {}).get(r["outil"])
        if r["dernier"] and d and d.partition(u":")[0] == r["outil"] and (connus is None or d in connus):
            choix = d
        refus = essai(choix) if essai else None
        if refus:
            presque.append((_rg, i, r, refus))
            continue
        pris.add(o)
        cartes.append({"choix": choix, "nom": r["nom"], "phrase": r["phrase"]})
    # même manque pour plusieurs outils : une seule ligne
    lignes, vus = [], set(pris)
    for _rg, _i, r, m in sorted(presque, key=lambda t: t[:2]):
        o = outil(r)
        if o in vus:
            continue
        vus.add(o)
        meme = next((l for l in lignes if l[1] == m), None)
        if meme:
            meme[0].append(r["nom"])
        else:
            lignes.append(([r["nom"]], m))
    return {"titre": titre(s), "detail": detail(s), "cartes": cartes,
            "presque": [u"%s : %s." % (u", ".join(n[:1] + [x[:1].lower() + x[1:] for x in n[1:4]]), m.rstrip(u".")) for n, m in lignes[:PRESQUE]],
            "vide": None if cartes else vide(s)}
