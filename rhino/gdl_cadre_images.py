# -*- coding: utf-8 -*-
"""Banque d'images libres de droits des cadres (gdl_cadre) : liste, tirage, téléchargement, recadrage.

La liste est data/images/sources.csv (une ligne par image : motif, titre, auteur, source, licence,
page d'origine, adresse). Les images ne sont pas dans le dépôt : chacune est téléchargée la première
fois qu'un cadre la montre, puis gardée dans <dossier des objets>/images/ (même principe que
gdl_maillage). Ordre de recherche d'un fichier :
    1. travail/images/ du poste de développement ;
    2. le dossier des objets (déjà téléchargé) ;
    3. la Release GitHub « images-<n> » du dépôt (quand elle sera publiée) ;
    4. l'adresse d'origine (musée, Wikimedia Commons), notée dans la liste.

Ce module n'importe rien de Rhino : il se teste en Python seul (tools/test_cadres.py).
"""
from __future__ import division, print_function, absolute_import
import os, io, random, struct, time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RELEASE = "images-1"   # étiquette de la Release qui portera les images (pas encore publiée)
MOTIFS = [("photo", "Photographie"), ("peinture", "Peinture"), ("abstrait", "Abstrait"),
          ("cinema", "Cinéma"), ("architecture", "Architecture"), ("botanique", "Botanique"),
          ("affiche", "Affiche"), ("estampe", "Estampe")]
TOUS, FICHIER, DOSSIER, AUCUNE = "tous", "fichier", "dossier", "aucune"
PERSO = "dossier:"      # identifiant d'une image du dossier de l'utilisateur : « dossier:nom.jpg »
DOSSIER_MAX = 2000
_DOSSIERS, _RATES = {}, {}
_LISTE = None


def fichier_liste():
    for f in (os.path.join(RACINE, "data", "images", "sources.csv"),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.csv")):
        if os.path.exists(f):
            return f
    return None


def liste():
    """[{id, motif, fichier, titre, auteur, date, source, licence, page, url, largeur, hauteur}]
    Lue sans le module csv (texte accentué : plantage sous IronPython), séparateur « ; »."""
    global _LISTE
    if _LISTE is None:
        _LISTE = []
        f = fichier_liste()
        if f:
            with io.open(f, "rb") as h:
                rangs = [r.strip("\r") for r in h.read().decode("utf-8").split("\n") if r.strip()]
            cles = rangs[0].lstrip(u"﻿").split(";")
            for r in rangs[1:]:
                _LISTE.append(dict(zip(cles, r.split(";"))))
    return _LISTE


def du_motif(motif, dossier=None):
    if motif == DOSSIER:
        return du_dossier(dossier)
    return [l for l in liste() if motif in (TOUS, "", None) or l.get("motif") == motif]


def du_dossier(dossier):
    """Les images d'un dossier de l'utilisateur, sous la même forme que la banque. Ses sous-dossiers ne sont pas lus."""
    d = (dossier or "").strip()
    if not d:
        return []
    try:
        noms = sorted(n for n in os.listdir(d) if n.lower().endswith((".jpg", ".jpeg", ".png")) and not n.startswith("."))
    except Exception:       # dossier absent ou refusé
        return []
    cle = (d, tuple(noms))  # pas la date du dossier : os.path.getmtime échoue sous IronPython, sur Mac
    if cle in _DOSSIERS:
        return _DOSSIERS[cle]
    out = []
    for n in noms[:DOSSIER_MAX]:
        t = taille_image(os.path.join(d, n))
        if t and t[0] and t[1]:
            out.append({"id": PERSO + n, "motif": DOSSIER, "fichier": n, "chemin": os.path.join(d, n), "titre": os.path.splitext(n)[0],
                        "largeur": str(t[0]), "hauteur": str(t[1])})
    _DOSSIERS.clear()
    _DOSSIERS[cle] = out
    return out


def tirer(motif, graine=1, rang=0, rapport=None, dossier=None, pris=None, garde=None):
    """Image tirée dans le motif. La graine fixe le tirage ; rang distingue les cadres d'un même mur
    (pas deux fois la même image tant que le motif en a assez). rapport (largeur / hauteur de la vue) :
    on préfère une image de même orientation, pour recadrer le moins possible.
    pris : {identifiant: nombre d'emplois} du mur ou du document, tenu à jour ici ; la moins employée passe d'abord.
    garde : fonction qui dit si une image peut servir (celles qui n'ont pas pu être téléchargées, par exemple, sont sautées)."""
    ls = [l for l in du_motif(motif, dossier) if garde is None or garde(l)]
    if not ls:
        return None
    autres = []
    if rapport:
        def meme_sens(l):
            try:
                r = float(l["largeur"]) / float(l["hauteur"])
            except (KeyError, ValueError, ZeroDivisionError):
                return False
            return (r >= 1.0) == (rapport >= 1.0) or abs(r - rapport) < 0.15
        bons = [l for l in ls if meme_sens(l)]
        if bons:
            autres = [l for l in ls if l not in bons] if pris is not None else []
            ls = bons

    def melange(q):
        ordre = list(range(len(q)))
        random.Random(int(graine) * 7919 + 13).shuffle(ordre)
        return [q[i] for i in ordre]
    suite = melange(ls)
    if pris is None:
        return suite[int(rang) % len(suite)]
    k = int(rang) % len(suite)
    suite = suite[k:] + suite[:k]
    mini = min(pris.get(l["id"], 0) for l in suite)
    libres = [l for l in suite if pris.get(l["id"], 0) == mini]
    if mini and autres:              # toutes déjà montrées : une image de l'autre sens, recadrée, plutôt qu'une répétition
        neuves = [l for l in melange(autres) if pris.get(l["id"], 0) < mini]
        libres = neuves or libres
    l = libres[0]
    pris[l["id"]] = pris.get(l["id"], 0) + 1
    return l


def par_id(ident, dossier=None):
    for l in du_dossier(dossier) if (ident or "").startswith(PERSO) else liste():
        if l.get("id") == ident:
            return l
    return None


# ----------------------------------------------------------------------------
# Fichier local d'une image de la banque
# ----------------------------------------------------------------------------
def _cache():
    import gdl_sync
    c = os.path.join(gdl_sync.dossier(), "images")
    if not os.path.isdir(c):
        os.makedirs(c)
    return c


def url_release(l):
    import gdl_sync
    return "https://github.com/%s/releases/download/%s/%s" % (gdl_sync.REPO, RELEASE, l["fichier"])


def sur_disque(l):
    """L'image est déjà là : rien à télécharger."""
    return any(os.path.exists(f) for f in ([l["chemin"]] if l.get("chemin") else
                                           [os.path.join(RACINE, "travail", "images", l["fichier"]), os.path.join(_cache(), l["fichier"])]))


def refusee(l):
    """Téléchargement raté il y a moins de deux minutes."""
    return time.time() - _RATES.get(l["fichier"], 0) < 120 and not sur_disque(l)


def fichier(l, journal=None):
    """Chemin local de l'image l (ligne de la liste), téléchargée au besoin ; None si indisponible."""
    if l.get("chemin"):
        return l["chemin"] if os.path.exists(l["chemin"]) else None
    dev = os.path.join(RACINE, "travail", "images", l["fichier"])
    if os.path.exists(dev):
        return dev
    f = os.path.join(_cache(), l["fichier"])
    if os.path.exists(f):
        return f
    if refusee(l):       # hors ligne : on n'attend pas de nouveau à chaque aperçu
        return None
    import gdl_sync
    for url in (url_release(l), l.get("url")):
        if not url:
            continue
        part = f + ".part"
        try:
            if journal:
                journal(u"Curiosity : téléchargement de l'image « %s »…" % l.get("titre", l["fichier"]))
            gdl_sync._fichier(url, part)
            if os.path.getsize(part) < 2000 or taille_image(part) is None:
                raise ValueError("fichier reçu illisible")
            if os.path.exists(f):
                os.remove(f)
            os.rename(part, f)
            return f
        except Exception:
            if os.path.exists(part):
                try:
                    os.remove(part)
                except OSError:
                    pass
    _RATES[l["fichier"]] = time.time()
    return None


def precharger(lignes, journal=None):
    """Télécharge de front (quatre à la fois) les images qui manquent : un mur de quarante tableaux n'attend pas quarante fois."""
    vus, manquent = set(), []
    for l in lignes:
        if l and l["fichier"] not in vus and not l.get("chemin"):
            vus.add(l["fichier"])
            if not sur_disque(l):
                manquent.append(l)
    if manquent:
        import natif
        if journal:
            journal(u"Curiosity : téléchargement de %d image(s) de tableaux, une seule fois…" % len(manquent))
        try:
            natif.chacun(fichier, manquent, 4)        # Wikimedia refuse au-delà
        except Exception as ex:                      # chaque image sera demandée à son tour : la pose ne s'arrête pas pour autant
            if journal:
                journal(u"Curiosity : téléchargement groupé impossible (%s)." % ex)


# ----------------------------------------------------------------------------
# Taille d'une image (JPEG, PNG) sans bibliothèque, et recadrage
# ----------------------------------------------------------------------------
def taille_image(chemin):
    """(largeur, hauteur) en pixels d'un JPEG ou d'un PNG, None si le fichier n'est pas reconnu."""
    try:
        with io.open(chemin, "rb") as f:
            tete = f.read(26)
            if tete[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", tete[16:24])
                return int(w), int(h)
            if tete[:2] != b"\xff\xd8":
                return None
            f.seek(2)
            while True:
                b = f.read(1)
                while b and b != b"\xff":
                    b = f.read(1)
                while b == b"\xff":
                    b = f.read(1)
                if not b:
                    return None
                m = ord(b)
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):   # début d'image (SOF)
                    f.read(3)
                    h, w = struct.unpack(">HH", f.read(4))
                    return int(w), int(h)
                if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                    continue
                n = struct.unpack(">H", f.read(2))[0]
                f.seek(n - 2, 1)
    except Exception:
        return None


def recadrage(taille, rapport):
    """Fenêtre (u0, v0, u1, v1) de l'image, en coordonnées de texture (0..1, v vers le haut), qui
    remplit une vue de rapport largeur / hauteur donné sans déformer : on rogne l'excédent, centré."""
    if not taille or not taille[0] or not taille[1] or not rapport:
        return (0.0, 0.0, 1.0, 1.0)
    r = float(taille[0]) / float(taille[1])
    if r > rapport:       # image trop large : on rogne à gauche et à droite
        d = 0.5 * (1.0 - rapport / r)
        return (d, 0.0, 1.0 - d, 1.0)
    d = 0.5 * (1.0 - r / rapport)   # image trop haute : on rogne en haut et en bas
    return (0.0, d, 1.0, 1.0 - d)


def credit(l):
    """Texte court de provenance, écrit sur l'objet posé."""
    if not l:
        return ""
    return u"%s — %s (%s, %s)" % (l.get("titre", ""), l.get("auteur", ""), l.get("source", ""), l.get("licence", ""))
