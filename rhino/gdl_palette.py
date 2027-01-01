# -*- coding: utf-8 -*-
"""Palette de Curiosity, côté Python : ce que demande un bouton, et les macros. Mode d'emploi : docs/palette.md

La palette est dessinée par le plugin (plugin/Palette.cs). Un bouton dépose sa demande dans le domaine d'application .NET
(rien n'est écrit dans le document), puis lance rhino/gdl.py, qui la lit ici par demande() :
    "outil:garde-corps"         pose l'outil sans passer par le sélecteur, sur la sélection
    "catalogue:Garde-corps"     ouvre le sélecteur sur cette catégorie
    "macro:<nom>", "retenir:"   lus par rhino/palette_macro.py
Rien de Rhino n'est importé au chargement. Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import io
import json
import os
import unicodedata
import gdl_luminaires
from gdl_catalogue import MEUBLES, DISPOSITIONS, OUTILS as OUTILS_CAT

EMPRISE = u"CURIOSITY-Emprise"  # identifiant des dispositions posées (gdl_disposer.ID)
PARTERRE = u"CURIOSITY-Parterre"  # gdl_parterre.ID
DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "palette")
CLE = "Curiosity.palette"        # la même dans plugin/Palette.cs
VALIDE = 20.0                    # secondes : une demande plus ancienne vient d'une commande qui n'a pas abouti

# bouton -> (choix du sélecteur par défaut, début des identifiants des objets posés par l'outil). Le dernier choix fait
# dans le sélecteur pour cet outil remplace le défaut. Choix None : le bouton est celui d'une famille (FAMILLES).
OUTILS = {
    "garde-corps": (u"GARDE-CORPS:Panneaux", (u"GARDE-CORPS",)),
    "escalier": (u"MAIN:GDL_Escalier|droit", (u"GDL_Escalier",)),
    "moulure": (u"MOULURE:corniche_doucine", (u"MOULURE", u"CORNICHE")),
    "tour": (u"TOUR:poire", (u"TOUR",)),
    "banquette": (u"BANQUETTE:Art déco cannelée", (u"BANQUETTE",)),
    "coussins": (u"COUSSIN:Décor", (u"COUSSIN",)),
    "cuisine": (u"CUISINE:Complète", (u"CUISINE",)),
    "rideau": (u"RIDEAU:rideau", (u"CURIOSITY-Rideau",)),
    "pieds": (u"PIEDS:fuseau", (u"PIEDS",)),
    "ceramiques": (None, (u"TERRE",)),
    "cadres": (None, (u"CADRE",)),
    "tapis": (None, (u"TAPIS",)),
    "mobilier": (None, (u"MOBILIER", u"DISPOSITION-", PARTERRE)),
    "luminaires": (None, ()),
    "vegetation": (None, (u"VEGETATION",)),
    "dispositions": (None, (EMPRISE, u"DISPOSITION-", PARTERRE)),    # sans bouton depuis la 0.5.3 : la commande reste, en alias
}
# Bouton d'une famille -> catégories du catalogue qu'il montre : ses objets un à un, puis ses dispositions. Il n'y a pas de
# bouton « Dispositions » : on cherche une disposition avec ce qu'elle pose (même règle que gdl_catalogue.DISPOSITIONS).
FAMILLES = {"ceramiques": (OUTILS_CAT["TERRE"][0],), "cadres": (OUTILS_CAT["CADRE"][0],), "tapis": (OUTILS_CAT["TAPIS"][0],), "mobilier": tuple(MEUBLES), "luminaires": (gdl_luminaires.CATEGORIE,),
            "vegetation": (OUTILS_CAT["VEGETATION"][0],)}
ESCALIER_COURBE, ESCALIER_TREMIE = u"MAIN:GDL_Escalier|courbe", u"MAIN:GDL_Escalier|tremie"
# outil de rhino/curiosity.py -> bouton où ranger une macro ; un outil absent ne s'enregistre pas (il lui faut un clic)
BOUTON = {"garde-corps": "garde-corps", "mur-rideau": "mur-rideau", "escalier": "escalier", "moulure": "moulure", "profil": "tour", "ceramique": "ceramiques",
          "corniche": "moulure", "banquette": "banquette", "coussin": "coussins", "cuisine": "cuisine", "pieds": "pieds", "cadre": "cadres", "tapis": "tapis", "tapis-superposes": "tapis",
          "vegetation": "vegetation", "rideau": "rideau", "emprise": "mobilier", "disposition": "mobilier", "parterre": "mobilier",
          "mobilier": "mobilier"}


def bouton_macro(outil, reglages=None):
    """Bouton où ranger la macro « outil:variante » ; None si l'outil ne s'enregistre pas. Une disposition va avec ce qu'elle
    pose : la famille de ses éléments quand ils y sont écrits, sinon celle de sa variante."""
    nom, _s, variante = _u(outil).partition(u":")
    if nom == u"mobilier" and gdl_luminaires.est_luminaire(gdl_luminaires.PREFIX + variante):
        return "luminaires"
    if nom == u"emprise":
        source = _u((reglages or {}).get("element_a") or u"")
        if source.startswith(u"gen:"):
            import gdl_disposer
            return gdl_disposer.famille(reglages) or "mobilier"
        return famille_du_choix(u"EMPRISE:" + variante) or "mobilier"
    return BOUTON.get(str(nom))


def _u(t):
    return t if isinstance(t, type(u"")) else (t or b"").decode("utf-8")


def _lignes(chemin):
    """[[champ…]] d'un fichier de la palette ; None pour un trait « --- »."""
    out = []
    with io.open(chemin, encoding="utf-8-sig") as f:
        for l in f:
            l = l.strip()
            if l.startswith(u"---"):
                out.append(None)
            elif l and not l.startswith(u"#"):
                out.append([c.strip() for c in l.split(u"|", 4 if chemin.endswith("boutons.txt") else 3)])
    return out


def boutons():
    """[(clé, commande, nom, pose, catégorie)] ; None pour un trait de séparation."""
    return [l and tuple(l) for l in _lignes(os.path.join(DOSSIER, "boutons.txt"))]


def aide():
    """[(libellé, nom en ligne de commande, adresse)] des liens du bouton « Aide »."""
    return [tuple(l) for l in _lignes(os.path.join(DOSSIER, "aide.txt")) if len(l) == 3 and l[2].startswith(u"https://")]


# ----------------------------------------------------------------------------
# Demande d'un bouton
# ----------------------------------------------------------------------------
def demande():
    """{"outil"|"catalogue"|"macro"|"retenir": valeur} déposé par la palette, ou {}. Une demande ne sert qu'une fois."""
    try:
        import System
        d = System.AppDomain.CurrentDomain
        t = d.GetData(CLE)
        if not t:
            return {}
        d.SetData(CLE, None)
        date, _s, reste = _u(t).partition(u"|")
        if abs(System.DateTime.UtcNow.Ticks - int(date)) > VALIDE * 1e7:
            return {}
        genre, _s, valeur = reste.partition(u":")
        return {str(genre): valeur}
    except Exception as ex:
        print("Curiosity : demande de la palette illisible (%s)." % ex)
        return {}


def concerne(dem, identifiant, famille=None):
    """L'objet sélectionné est-il à modifier ? Oui sans demande de la palette ; avec un bouton, seulement un objet de cet
    outil ; jamais quand on demande le catalogue. famille : fonction qui rend la famille d'une disposition posée."""
    if "catalogue" in dem:
        return False
    if "outil" not in dem:
        return True
    cle, ident = dem["outil"], _u(identifiant or u"")
    if ident == EMPRISE and cle in FAMILLES:          # contenu inconnu (gabarits, blocs du dessin) : tous ces boutons l'ouvrent
        return (famille() if famille else None) in (cle, None)
    if gdl_luminaires.est_luminaire(ident):
        return cle == "luminaires"
    return ident.startswith(OUTILS[cle][1])


def choix_direct(dem, courbe=None, derniers=None, entrees=None):
    """Choix du sélecteur que pose ce bouton, ou None s'il faut ouvrir le sélecteur. courbe : None, "ouverte" ou "fermee",
    la courbe sélectionnée (un escalier se pose sur une ligne de foulée ou dans une trémie). entrees : fonction qui rend
    les entrées du sélecteur, pour écarter un type retenu qu'une mise à jour a retiré."""
    cle = dem.get("outil")
    if cle is None or OUTILS[cle][0] is None:
        return None
    if cle == "escalier" and courbe:
        return ESCALIER_TREMIE if courbe == "fermee" else ESCALIER_COURBE
    dernier = (lire_derniers() if derniers is None else derniers).get(cle)
    if not dernier or dernier in (ESCALIER_COURBE, ESCALIER_TREMIE):     # ceux-là demandent une courbe
        return OUTILS[cle][0]
    if entrees and dernier not in [_u(e["choix"]) for e in entrees()]:
        return OUTILS[cle][0]
    return dernier


def reduites(dem, entrees):
    """Entrées du sélecteur à montrer pour cette demande."""
    cle = dem.get("outil")
    if cle == "dispositions":                         # ancienne commande : toutes les dispositions, d'où qu'elles soient
        return [e for e in entrees if _u(e["choix"]).startswith((u"EMPRISE:", u"DISPOSITION:", u"PARTERRE:"))]
    cats = FAMILLES.get(cle)
    return [e for e in entrees if _u(e["categorie"]) in cats] if cats else entrees


def famille_du_choix(choix):
    """Bouton de famille d'un choix du sélecteur, ou None."""
    p, _s, v = _u(choix).partition(u":")
    if p in (u"EMPRISE", u"DISPOSITION", u"PARTERRE"):
        c = DISPOSITIONS.get(str(v))
    elif gdl_luminaires.est_luminaire(_u(choix)):
        c = gdl_luminaires.CATEGORIE
    elif p in (u"MOBILIER", u"MOBILIER2"):
        return "mobilier"
    else:
        c = OUTILS_CAT[p][0] if p in (u"TERRE", u"CADRE", u"TAPIS", u"TAPIS-ENSEMBLE", u"VEGETATION") else None
    return next((k for k, cats in FAMILLES.items() if c in cats), None)


def outil_du_choix(choix):
    p = _u(choix).partition(u":")[0]
    return next((cle for cle, (defaut, _ids) in OUTILS.items() if defaut and defaut.partition(u":")[0] == p), None) or famille_du_choix(choix)


def dernier(dem):
    """Choix à montrer d'avance dans le sélecteur d'un bouton de famille : le dernier fait par ce bouton, sinon None."""
    return lire_derniers().get(dem.get("outil")) if dem.get("outil") in FAMILLES else None


def _fichier(nom):
    import gdl_sync
    return os.path.join(gdl_sync.dossier(), nom)


def lire_derniers():
    """{bouton: dernier choix fait dans le sélecteur}"""
    try:
        with io.open(_fichier("palette.json"), encoding="utf-8") as f:
            d = json.loads(f.read())
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def retenir(choix):
    """Le type choisi dans le sélecteur devient celui que pose le bouton de l'outil, ou qu'il montre d'avance."""
    cle = outil_du_choix(choix)
    if cle is None:
        return
    d = lire_derniers()
    if d.get(cle) == _u(choix):
        return
    d[cle] = _u(choix)
    try:
        with io.open(_fichier("palette.json"), "wb") as f:
            f.write(json.dumps(d).encode("ascii"))
    except Exception:
        pass    # simple confort


# ----------------------------------------------------------------------------
# Macros
# ----------------------------------------------------------------------------
def normal(t):
    """« Garde-corps à barreaux » et « garde_corps_a_barreaux » désignent la même macro."""
    t = u"".join(c for c in unicodedata.normalize("NFD", _u(t)) if unicodedata.category(c) != "Mn").lower()
    return u" ".join(u"".join(c if c.isalnum() else u" " for c in t).split())


def fichier_macros():
    """Fichier des macros de l'utilisateur, hors du paquet : une mise à jour n'y touche pas."""
    return _fichier("macros.txt")


ANCIEN = u"dispositions"     # bouton retiré : ses macros vont avec ce qu'elles posent (de même dans plugin/PaletteDonnees.cs)


def _lire_macros(chemin):
    out = []
    for l in _lignes(chemin):
        try:
            r = json.loads(l[3]) if len(l) > 3 and l[3] else {}
            if not isinstance(r, dict) or not l[2]:
                raise ValueError(u"réglages attendus entre accolades")
            bouton = l[0] if l[0] != ANCIEN else bouton_macro(l[2], r) or "mobilier"
            out.append({"bouton": bouton, "nom": l[1], "outil": l[2], "reglages": r})
        except Exception as ex:
            print(u"Curiosity : macro illisible dans %s : « %s » (%s)." % (_u(os.path.basename(chemin)), u" | ".join(l or []), ex))
    return out


def macros():
    """[{"bouton", "nom", "outil", "reglages"}] : celles du paquet, puis celles de l'utilisateur, qui l'emportent à nom égal."""
    livrees = _lire_macros(os.path.join(DOSSIER, "macros.txt"))
    f = fichier_macros()
    miennes = _lire_macros(f) if os.path.exists(f) else []
    noms = set(normal(m["nom"]) for m in miennes)
    return [m for m in livrees if normal(m["nom"]) not in noms] + miennes


def macro(nom):
    q = normal(nom)
    return next((m for m in macros() if normal(m["nom"]) == q), None)


ENTETE = (u"# Mes macros Curiosity, une par ligne. Elles apparaissent au clic droit sur le bouton de l'outil.\n"
          u"# clé du bouton | nom | outil:variante | {\"réglage\": valeur}      longueurs en mètres\n")


def ligne(m):
    nom = u" ".join(_u(m["nom"]).replace(u"|", u" ").split())
    return u"%s | %s | %s | %s\n" % (_u(m["bouton"]), nom, _u(m["outil"]), _u(json.dumps(m["reglages"], sort_keys=True)))


def ajouter(m):
    """Ajoute une macro de l'utilisateur ; elle remplace celle du même nom. Les commentaires du fichier sont gardés."""
    f, garde = fichier_macros(), [ENTETE]
    if os.path.exists(f):
        with io.open(f, encoding="utf-8-sig") as s:
            garde = [l if l.endswith(u"\n") else l + u"\n" for l in s]
        q = normal(m["nom"])
        garde = [l for l in garde if l.strip().startswith(u"#") or l.count(u"|") < 2 or normal(l.split(u"|")[1]) != q]
    with io.open(f, "w", encoding="utf-8") as s:
        s.write(u"".join(garde) + ligne(m))
    return f


def reglages_utiles(valeurs, defauts):
    """Réglages d'un objet posé à garder dans une macro : valeurs simples, différentes du défaut."""
    out = {}
    for n, v in valeurs.items():
        if n.startswith("_") or v is None or not isinstance(v, (int, float, str, type(u""))):
            continue
        if n in defauts and v == defauts[n]:
            continue
        out[n] = v
    return out
