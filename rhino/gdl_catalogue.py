# -*- coding: utf-8 -*-
"""Catalogue du sélecteur : une fiche par entrée, à plat, rangée par catégorie.

Les générateurs déclarent leurs entrées par familles() ({catégorie: {famille: [(variante, choix, dossier…)]}}). Ce module
en fait la liste que montre la fenêtre : nom, catégorie, rubrique, phrase, façon de poser, dimensions, vignette. Jamais de
niveau à un seul enfant, jamais de variante cachée : une variante est une entrée.
Vignettes : rhino/vignettes/<fichier(choix)>.jpg, produites par tools/rhino_vignettes.py à partir de la géométrie réelle ;
tools/test_vignettes.py échoue s'il en manque une. Ce fichier ne dépend pas de Rhino. Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import os
import unicodedata
import gdl_luminaires

VIGNETTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vignettes")
REGARD = (-0.55, 0.80, -0.48)     # axonométrie des vignettes et de l'aperçu : de l'avant droit, un peu au-dessus
REGARD_ESCALIER = (0.80, 0.52, -0.42)   # depuis le bas de la première volée : on voit les marches
TOUT = u"Tout"
SELECTION = u"Sélection Boîte à Part"
MENTION = u"Une sélection de Boîte à Part"
CONTACT = u"manon@boiteapart.com"
MAISON = u"Dessinés par Curiosity"

# Liste de gauche : (titre, catégories)
RANGEMENT = [
    (u"Construire", [u"Garde-corps", u"Escaliers", u"Murs-rideaux, fenêtres et portes", u"Moulures et boiseries", u"Pièces tournées"]),
    (u"Aménager", [u"Cuisines", u"Banquettes", u"Coussins", u"Rideaux", u"Tapis", u"Cadres et tableaux", u"Céramiques et verres"]),
    (u"Meubler", [SELECTION, u"Chaises et tabourets", u"Fauteuils", u"Canapés", u"Tables et bureaux",
                  u"Rangements", u"Lits et chevets", u"Extérieur", u"Pieds de meuble"]),
    (u"Éclairer", [u"Luminaires"]),
    (u"Planter", [u"Végétation"]),
]
MEUBLES = [c for c in RANGEMENT[2][1] if c not in (SELECTION, u"Pieds de meuble")]     # sans les luminaires
# famille d'une pièce de mobilier -> catégorie
FAMILLES = {u"Chaises": u"Chaises et tabourets", u"Tabourets": u"Chaises et tabourets", u"Tables": u"Tables et bureaux",
            u"Tables basses": u"Tables et bureaux", u"Lits": u"Lits et chevets", u"Miroirs": u"Rangements"}
# pièce rangée ailleurs que sa famille : là où on la cherche
AILLEURS = {"MOBILIER2:chevet": u"Lits et chevets", "MOBILIER2:console": u"Tables et bureaux"}
# une disposition est rangée avec ce qu'elle pose, après les objets seuls, sous ce titre ; jamais de catégorie à part
ENSEMBLES = u"Dispositions, pour en poser plusieurs d'un coup"
DISPOSITIONS = {"cadres": u"Cadres et tableaux", "vitrines": u"Rangements", "luminaires": u"Luminaires", "luminaires_ligne": u"Luminaires",
                "luminaires_grappe": u"Luminaires", "appliques": u"Luminaires",
                "vegetation": u"Végétation", "tables": u"Tables et bureaux", "salons": u"Canapés", "contour": u"Canapés",
                # posées en un point (gdl_dispositions)
                "table_rect": u"Tables et bureaux", "table_ronde": u"Tables et bureaux", "chaises": u"Chaises et tabourets",
                "sieges": u"Chaises et tabourets", "canape": u"Canapés", "lit": u"Lits et chevets", "poste": u"Tables et bureaux",
                "ilot": u"Tables et bureaux", "lineaire": u"Tables et bureaux",
                "parterre": u"Chaises et tabourets"}

PAN = u"sur une surface verticale, puis le sol"
COURBE, FERMEE, EMPRISE, RECTANGLE, SURFACE, MUR, POINT, PLANTER, CADRE = (
    u"le long d'une courbe", u"sous une courbe fermée", u"dans une courbe fermée ou sur une surface plane",
    u"sur un rectangle", u"sur une surface", u"dans un mur en volume", u"en un point", u"dans une courbe fermée ou sur une surface, le long d'une courbe, ou en un point", u"sur un rectangle, ou en un point au mur")

TAPIS = u"dans une courbe fermée, ou en un point du sol"
SALLE = u"dans une salle, face à une ligne de scène"
PLANS = u"sur des surfaces planes ou des courbes fermées, puis l'élément qui les reçoit"
PAROI = u"sur la face d'un mur, ou un contour tracé dessus"
# disposition qui se pose autrement que dans une emprise
POSES = {u"luminaires_ligne": COURBE, u"appliques": PAROI}

# préfixe du choix -> (catégorie, façon de poser, phrase)
OUTILS = {
    "GARDE-CORPS": (u"Garde-corps", COURBE, u"Garde-corps réglable : hauteur, écartement, main courante."),
    "MAIN": (u"Escaliers", POINT, u"Escalier calculé d'après la hauteur à monter, avec contrôle du confort de marche."),
    "MUR-RIDEAU": (u"Murs-rideaux, fenêtres et portes", SURFACE, u"Trame de montants, de traverses et de panneaux."),
    "FENETRE": (u"Murs-rideaux, fenêtres et portes", MUR, u"Une courbe fermée posée sur un mur devient une fenêtre, de la forme que vous voulez ; ou une forme prête."),
    "PORTE": (u"Murs-rideaux, fenêtres et portes", MUR, u"Battante, à deux vantaux, coulissante, à galandage ou passage libre ; son sens, son débattement et son passage libre sont dessinés et calculés."),
    "MOULURE": (u"Moulures et boiseries", COURBE, u"Profil continu, coupé d'onglet aux angles."),
    "TOUR": (u"Pièces tournées", POINT, u"Éléments empilés, chacun réglable ; à enregistrer comme bloc pour un garde-corps ou un pied de table."),
    "TERRE": (u"Céramiques et verres", POINT, u"Pièce creuse tournée, en terre, en émail ou en verre ; forme et matière réglables."),
    "CUISINE": (u"Cuisines", COURBE, u"Cuisine composée le long du pied du mur, module par module."),
    "BANQUETTE": (u"Banquettes", COURBE, u"Banquette continue ; la courbe est le fond, côté mur."),
    "RIDEAU": (u"Rideaux", PAN, u"Une surface verticale, même courbe ou découpée, devient un rideau plissé pendu à sa tringle."),
    "PIEDS": (u"Pieds de meuble", FERMEE, u"Pieds répartis sous le contour d'un meuble."),
    "COUSSIN": (u"Coussins", PLANS, u"Coussin gonflé et posé par le calcul ; plusieurs formes, plusieurs coussins, l'un après l'autre."),
    "CADRE": (u"Cadres et tableaux", CADRE, u"Cadre avec passe-partout et image."),
    "TAPIS": (u"Tapis", TAPIS, u"Tapis noué ou tissé, de la forme que vous voulez."),
    "TAPIS-ENSEMBLE": (u"Tapis", TAPIS, u"Plusieurs tapis qui se chevauchent, chacun posé sur l'épaisseur des autres."),
    # catégorie d'une disposition : voir DISPOSITIONS
    "EMPRISE": (None, EMPRISE, u"Remplit l'emprise ; elle se recalcule quand on la règle."),
    "DISPOSITION": (None, POINT, u"Un ensemble dont chaque pièce se choisit et se règle."),
    "PARTERRE": (None, SALLE, u"Remplit la salle de rangs tournés vers la scène, avec allées et places PMR, et compte les places."),
    "VEGETATION": (u"Végétation", PLANTER, u"Plante générée, toutes un peu différentes."),
}
# choix -> (nom, phrase) quand la variante déclarée est trop longue ou ne dit pas assez
PRECISIONS = {
    u"TOUR:courbe": (None, u"Votre courbe est le demi-profil ; la pièce tourne autour de l'axe, et suit la courbe."),
    u"GARDE-CORPS:Panneaux": (u"À panneaux", None), u"GARDE-CORPS:Lisses": (u"À lisses", None),
    u"GARDE-CORPS:Barreaux": (u"À barreaux", None), u"GARDE-CORPS:Fonte": (u"En fonte ornée", None),
    u"GARDE-CORPS:fer_libre": (u"Mes courbes", u"Un module dessiné par vous, répété dans chaque travée ; ses vides sont mesurés."),
    u"MAIN:GDL_Escalier|droit": (u"Droit", u"Une volée droite."),
    u"MAIN:GDL_Escalier|palier": (u"Droit à palier", u"Deux volées dans l'axe et un palier intermédiaire."),
    u"MAIN:GDL_Escalier|quart": (u"Quart tournant à palier", u"Deux volées à angle droit et un palier carré."),
    u"MAIN:GDL_Escalier|quart_balance": (u"Quart tournant balancé", u"Deux volées à angle droit, marches balancées."),
    u"MAIN:GDL_Escalier|demi": (u"Demi-tournant à palier", u"Deux volées parallèles et un palier."),
    u"MAIN:GDL_Escalier|courbe": (u"Sur une courbe", u"L'escalier suit la ligne de foulée tracée du bas vers le haut."),
    u"MAIN:GDL_Escalier|tremie": (u"Dans une trémie", u"Le rectangle est la trémie, à plat ; l'outil propose l'escalier le plus simple qui y tient."),
    u"MUR-RIDEAU:Boiseries": (u"Boiseries", u"Panneaux moulurés sur une surface, en lambris."),   # rangées avec les moulures
    u"FENETRE:": (u"Fenêtre dans un mur", None),
    u"PORTE:": (u"Porte dans un mur", None),
    u"MOULURE:dessine": (u"Profil dessiné", u"Votre profil, dessiné dans Rhino, le long de la courbe."),
    u"MOULURE:element": (u"Élément répété", u"Un bloc ou un objet du dessin, répété le long de la courbe."),
    u"CUISINE:Complète": (u"Cuisine complète", None),
    u"CUISINE:Sans hauts": (u"Cuisine sans meubles hauts", None),
    u"CUISINE:Îlot": (u"Îlot de cuisine", u"D'après une courbe : fermée, c'est le bord du plan de travail ; ouverte, c'est l'axe de l'îlot."),
    u"BANQUETTE:Vague (modulée)": (u"Vague", None),
    u"CADRE:Toile sans cadre": (None, u"Toile tendue sur châssis, sans cadre."),
    u"CADRE:Miroir ovale doré": (None, u"Miroir ovale à cadre doré."),
    u"TAPIS:uni": (None, u"Une seule couleur, rase ou à poils."),
    u"TAPIS:damier": (None, u"Damier à deux ou trois couleurs, qu'on déforme : rythme, décalages, marge."),
    u"TAPIS:rayures": (None, u"Rayures en long ou en travers, régulières ou non."),
    u"TAPIS:losanges": (None, u"Losanges sur un fond, de la taille voulue."),
    u"TAPIS:chevrons": (None, u"Bandes en zigzag, plus ou moins pointues."),
    u"TAPIS:cercles": (None, u"Ronds ou ovales sur un fond, de la taille voulue."),
    u"TAPIS:filets": (None, u"Un champ uni, et un à quatre filets le long du bord."),
    u"TAPIS:image": (u"D'après une image", u"N'importe quelle image devient un tapis noué."),
    u"EMPRISE:cadres": (u"Accrochage de cadres", u"Plusieurs cadres serrés sur un mur. Le contour se dessine sur le mur."),
    u"EMPRISE:vitrines": (u"Bibliothèques en rangées", u"Bibliothèques serrées dans une pièce, avec le passage entre elles."),
    u"EMPRISE:luminaires": (u"Luminaires sur trame", u"Luminaires pendus à un plafond, sur une trame régulière."),
    u"EMPRISE:luminaires_ligne": (u"Alignement le long d'une courbe", u"Luminaires à pas régulier le long d'une courbe tracée au plafond, ouverte ou fermée."),
    u"EMPRISE:luminaires_grappe": (u"Grappe de suspensions", u"Suspensions groupées, câbles de longueurs variées. Le contour se trace au plafond."),
    u"EMPRISE:appliques": (u"Rangée d'appliques", u"Appliques à la même hauteur et à pas régulier sur un mur, hors des ouvertures."),
    u"EMPRISE:vegetation": (u"Végétation dans une emprise", u"Dessinez une courbe fermée : arbres, arbustes et plantes se répartissent dedans."),
    u"EMPRISE:tables": (u"Tables et chaises dans une salle", u"Remplit une salle de tables ; la chaise, la table et leur nombre se choisissent."),
    u"DISPOSITION:table_rect": (None, u"Chaise, table et nombre de places au choix."),
    u"DISPOSITION:table_ronde": (None, u"Chaise, table et nombre de places au choix."),
    u"DISPOSITION:chaises": (None, u"Rangs droits, en arc ou en quinconce."),
    u"DISPOSITION:sieges": (None, u"Rangs de sièges pour une salle, avec gradins si on en veut."),
    u"DISPOSITION:canape": (None, u"Canapés face à face, fauteuils et table basse, chacun au choix."),
    u"DISPOSITION:lit": (None, u"Lit, chevets et lampes, chacun au choix."),
    u"DISPOSITION:poste": (None, u"Un bureau et sa chaise."),
    u"DISPOSITION:ilot": (None, u"Quatre bureaux en moulinet, ou face à face."),
    u"DISPOSITION:lineaire": (None, u"Bureaux côte à côte, en une ou deux rangées."),
    u"EMPRISE:salons": (u"Salons dans une pièce", u"Canapés et fauteuils face à face, tables rondes, dans une pièce."),
    u"EMPRISE:contour": (u"Assises le long des murs", u"Canapés et fauteuils contre les murs d'une pièce."),
}
# rubriques dans une catégorie : (début du choix après le préfixe, rubrique)
RUBRIQUES_MOULURE = [("corniche", u"Corniches"), ("plinthe", u"Plinthes"), ("cimaise", u"Cimaises"), ("", u"À partir de votre dessin")]
BOISERIES = u"Panneaux"
TERRES = [u"Vases et jarres", u"À table", u"Lumière"]
A_COMPOSER = u"Moulures à composer"           # celles du tour : élément par élément


def sans_accents(t):
    """Minuscules sans accents : « eclairage » trouve « Éclairage »."""
    t = t if isinstance(t, type(u"")) else (t or b"").decode("utf-8")
    return u"".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def _u(t):
    return t if isinstance(t, type(u"")) else (t or b"").decode("utf-8")


def fichier(choix):
    """Nom de fichier de la vignette d'un choix : « MOBILIER2:commode » -> « mobilier2_commode »."""
    t = sans_accents(_u(choix))
    t = u"".join(c if c in u"abcdefghijklmnopqrstuvwxyz0123456789" else u"_" for c in t)
    while u"__" in t:
        t = t.replace(u"__", u"_")
    return t.strip(u"_")


def image(choix):
    """Chemin de la vignette, qu'elle existe ou non."""
    return os.path.join(VIGNETTES, fichier(choix) + ".jpg")


def dimensions(taille):
    """(0.48, 0.49, 0.76) -> « 48 × 49 × 76 cm (largeur, profondeur, hauteur) »."""
    cm = [(u"%.1f" % (x * 100)).rstrip(u"0").rstrip(u".").replace(u".", u",") for x in taille]
    return u"%s cm (largeur, profondeur, hauteur)" % u" × ".join(cm)


def _meuble(e, pieces):
    p = pieces.get(e["choix"])
    e["pose"] = POINT
    if p is None:
        return
    fam = _u(p["famille"])
    e["categorie"] = AILLEURS.get(e["choix"]) or FAMILLES.get(fam, fam)
    e["selection"] = e["choix"].startswith("MOBILIER2:")   # modelé d'après le dossier de références de Boîte à Part
    e["section"] = MENTION if e["selection"] else MAISON
    e["phrase"] = (u"Dessiné par Curiosity. Réglable après la pose." if not e["selection"] else
                   u"Modelé d'après photo. Réglable après la pose." if p.get("params") is None else
                   u"Dessiné d'après plan coté. Réglable après la pose.")
    e["phrase"], e["tete"] = _u(p.get("phrase")) or e["phrase"], bool(p.get("tete"))
    e["dims"] = dimensions(p["taille"])
    if gdl_luminaires.est_luminaire(e["choix"]):          # rangé par usage ; un autre format n'est pas une pièce de plus
        e["section"], e["format"] = gdl_luminaires.usage(e["choix"]), gdl_luminaires.autre(e["choix"]) is not None


def entrees(fams, pieces=None, extra=None):
    """[fiche] de toutes les entrées, dans l'ordre du sélecteur.
    fams : réunion des familles() ; pieces : {choix: fiche de PIECES} du mobilier ; extra : {nom: choix} portés à la main."""
    out = []
    for cat in sorted(fams):
        for fam in sorted(fams[cat]):
            for n, t in enumerate(fams[cat][fam]):
                choix, prefixe = _u(t[1]), _u(t[1]).partition(u":")[0]
                e = {"choix": t[1], "nom": _u(t[0]) or _u(fam), "categorie": _u(cat), "section": _u(fam), "phrase": u"",
                     "pose": u"", "dims": u"", "selection": False, "image": image(choix), "dossier": t[2], "rang": n,
                     "archicad": False}
                if prefixe in (u"MOBILIER", u"MOBILIER2"):
                    _meuble(e, pieces or {})
                elif prefixe in OUTILS:
                    e["categorie"], e["pose"], e["phrase"] = OUTILS[prefixe]
                    e["section"] = u""
                    if prefixe in (u"VEGETATION", u"TERRE") or choix.startswith(u"GARDE-CORPS:fer_"):
                        e["section"] = _u(fam)
                    elif prefixe in (u"DISPOSITION", u"PARTERRE"):
                        e["categorie"], e["section"] = DISPOSITIONS[choix.partition(u":")[2]], ENSEMBLES
                    elif prefixe == u"EMPRISE":
                        e["categorie"], e["section"] = DISPOSITIONS[choix.partition(u":")[2]], ENSEMBLES
                        e["pose"] = POSES.get(choix.partition(u":")[2], EMPRISE)
                    elif choix == u"MUR-RIDEAU:Boiseries":
                        e["categorie"], e["section"] = OUTILS["MOULURE"][0], BOISERIES
                    elif prefixe == u"TOUR" and choix.startswith(u"TOUR:m_"):
                        e["categorie"], e["section"] = OUTILS["MOULURE"][0], A_COMPOSER
                        e["phrase"] = u"Un profil composé élément par élément ; à enregistrer comme bloc pour l'outil Moulure."
                    elif prefixe == u"MOULURE":
                        e["section"] = next(r for d, r in RUBRIQUES_MOULURE if choix.partition(u":")[2].startswith(d))
                    if choix.endswith(u"|courbe"):
                        e["pose"] = COURBE
                    elif choix == u"TOUR:courbe":
                        e["pose"] = u"d'après une courbe ouverte, puis un point de l'axe"
                    elif choix.endswith(u"|tremie"):
                        e["pose"] = RECTANGLE
                else:                                  # bibliothèque d'Archicad (CURIOSITY_ARCHICAD=1)
                    e["archicad"], e["image"] = True, None
                    e["nom"] = _u(fam) + (u" " + _u(t[0]) if t[0] else u"")
                nom, phrase = PRECISIONS.get(choix, (None, None))
                e["nom"], e["phrase"] = nom or e["nom"], phrase or e["phrase"]
                out.append(e)
    for nom in sorted(extra or {}):
        out.append({"choix": extra[nom], "nom": _u(nom), "categorie": u"Portés à la main", "section": u"", "phrase": u"",
                    "pose": POINT, "dims": u"", "selection": False, "image": None, "dossier": None, "rang": 0, "archicad": True})
    ordre = dict((c, i) for i, c in enumerate(c for _t, cs in RANGEMENT for c in cs))
    sections = [MENTION, MAISON] + list(gdl_luminaires.USAGES) + TERRES + [u"Arbres", u"Arbustes", u"Buissons", u"Vivaces", u"Graminées", u"Herbe"] + [r for _d, r in RUBRIQUES_MOULURE] + [A_COMPOSER, BOISERIES]
    out.sort(key=lambda e: (ordre.get(e["categorie"], 99), e["categorie"] if e["categorie"] not in ordre else u"",
                            (-1 if e["choix"] == u"EMPRISE:vegetation" else 99) if e["section"] == ENSEMBLES else sections.index(e["section"]) if e["section"] in sections else 98,
                            e["section"], 0 if e.get("tete") else 1,
                            sans_accents(e["nom"]) if e["categorie"] in MEUBLES or e.get("format") is not None or e["archicad"] else e["rang"]))
    for e in out:
        e["cherche"] = sans_accents(u" ".join((e["nom"], e["categorie"], e["section"], e["pose"], e["phrase"])))
    return out


def trouvees(liste, recherche):
    """Entrées qui contiennent tous les mots cherchés, sans accents."""
    mots = sans_accents(_u(recherche)).split()
    return [e for e in liste if all(m in e["cherche"] for m in mots)]


def meilleure(liste, recherche):
    """Réponse à choisir d'avance : d'abord un nom qui commence par le texte, puis un nom qui le contient."""
    q = sans_accents(_u(recherche)).strip()

    def rang(i):
        nom = sans_accents(liste[i]["nom"])
        return (0 if nom.startswith(q) else 1 if q in nom else 2, i)
    return liste[min(range(len(liste)), key=rang)] if liste else None


def _selection(liste):
    """Les pièces de la sélection de Boîte à Part, chacune une fois (les autres formats d'un luminaire n'en sont pas)."""
    return [e for e in liste if e["selection"] and not e.get("format")]


# catégorie dont les rubriques sont aussi des lignes de la liste de gauche, sous elle : « catégorie › rubrique »
A_SOUS_CATEGORIES = (gdl_luminaires.CATEGORIE,)
SOUS = u" \u203a "


def libelle(ligne):
    """(texte à écrire, c'est une sous-catégorie) d'une ligne de la liste de gauche."""
    _c, s, rubrique = ligne.partition(SOUS)
    return (rubrique.partition(u",")[0], True) if s else (ligne, False)


def colonnes(liste):
    """Liste de gauche : [(titre, [(catégorie, nombre)])], sans catégorie vide ; Tout en premier. Les luminaires ont leurs
    types en sous-catégories."""
    n, sous = {}, {}
    for e in liste:
        n[e["categorie"]] = n.get(e["categorie"], 0) + 1
        if e["categorie"] in A_SOUS_CATEGORIES:
            r = sous.setdefault(e["categorie"], [])
            if not r or r[-1][0] != e["section"]:
                r.append([e["section"], 0])
            r[-1][1] += 1
    lignes = lambda c: [(c, n[c])] + [(c + SOUS + r, k) for r, k in sous.get(c, [])]
    n[SELECTION] = len(_selection(liste))
    out = [(u"", [(TOUT, len(liste))])]
    connues = set()
    for titre, cats in RANGEMENT:
        connues.update(cats)
        out.append((titre, [l for c in cats if n.get(c) for l in lignes(c)]))
    out.append((u"Archicad", [(c, n[c]) for c in sorted(n) if c not in connues]))
    return [(t, cs) for t, cs in out if cs]


def grille(liste, categorie):
    """[(titre de rubrique, [entrées])] à montrer pour une catégorie. Une rubrique seule n'a pas de titre,
    sauf la sélection de Boîte à Part et les dispositions, toujours nommées."""
    if categorie == TOUT:
        cle, choisies = "categorie", liste
    elif categorie == SELECTION:
        cle, choisies = "categorie", _selection(liste)
    else:
        c, _s, rubrique = categorie.partition(SOUS)
        cle, choisies = "section", [e for e in liste if e["categorie"] == c and (not rubrique or e["section"] == rubrique)]
    out = []
    for e in choisies:
        if not out or out[-1][0] != e[cle]:
            out.append((e[cle], []))
        out[-1][1].append(e)
    if len(out) == 1 and out[0][0] not in (MENTION, ENSEMBLES):
        out = [(u"", out[0][1])]
    return out
