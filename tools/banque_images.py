#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Constitue la banque d'images libres de droits des cadres (rhino/gdl_cadre_images.py).

    python3 tools/banque_images.py            télécharge dans travail/images/ et écrit data/images/sources.csv
    python3 tools/banque_images.py --ajouter  complète la liste avec AJOUTS, sans toucher aux lignes existantes
    python3 tools/banque_images.py --planche  refait seulement travail/images/planche.html

Sources retenues (aucune clé d'accès, licences lues dans la réponse de chaque service) :
  - Cleveland Museum of Art, Open Access : œuvres marquées CC0 (share_license_status == "CC0") ;
  - Wikimedia Commons : fichiers dont la licence affichée est « Public domain » ou « CC0 », et
    seulement pour des auteurs morts depuis plus de 70 ans (domaine public en France aussi).
Écartées : Unsplash (licence propre, qui interdit de constituer une banque d'images concurrente :
ce n'est pas du CC0), Art Institute of Chicago (API derrière un contrôle anti-robot).

Les images ne sont pas versionnées : travail/ est ignoré par git. Seule la liste l'est
(data/images/sources.csv : source, auteur, licence, page d'origine, adresse de téléchargement).
"""
import io, json, os, re, subprocess, sys, time, unicodedata
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(RACINE, "travail", "images")
LISTE = os.path.join(RACINE, "data", "images", "sources.csv")
ECARTEES = os.path.join(RACINE, "data", "images", "ecartees.txt")   # pages regardées et refusées : doublon, marge, sujet peu fait pour un mur
AGENT = "CuriosityBanqueImages/1.0 (constitution d'une banque d'images CC0 pour un plugin Rhino)"
COTE_MAX = 1400   # plus grand côté gardé, en pixels
COTE_MIN = 700    # image refusée en dessous
COLONNES = ["id", "motif", "fichier", "titre", "auteur", "date", "source", "licence", "page", "url",
            "largeur", "hauteur"]

# motif -> recherches ; ("cma", {paramètres de l'API de Cleveland}, nombre) ou ("commons", texte, nombre)
RECETTES = [
    ("photo", [
        ("cma", {"type": "Photograph", "artists": "Atget"}, 2),
        ("cma", {"type": "Photograph", "artists": "Watkins"}, 1),
        ("cma", {"type": "Photograph", "artists": "Stieglitz"}, 2),
        ("cma", {"type": "Photograph", "artists": "Cameron"}, 1),
        ("cma", {"type": "Photograph", "artists": "Le Gray"}, 1),
        ("cma", {"type": "Photograph", "artists": "Nadar"}, 1),
        ("cma", {"type": "Photograph", "artists": "Emerson"}, 1),
    ]),
    ("peinture", [
        ("cma", {"type": "Painting", "artists": "Monet"}, 2),
        ("cma", {"type": "Painting", "artists": "Turner"}, 1),
        ("cma", {"type": "Painting", "artists": "Cézanne"}, 1),
        ("cma", {"type": "Painting", "artists": "Gogh"}, 1),
        ("cma", {"type": "Painting", "artists": "Morisot"}, 1),
        ("cma", {"type": "Painting", "artists": "Redon"}, 1),
        ("cma", {"type": "Painting", "artists": "Corot"}, 1),
        ("cma", {"type": "Painting", "artists": "Gauguin"}, 1),
    ]),
    ("abstrait", [
        ("commons", "Hilma af Klint painting", 3),
        ("commons", "Kandinsky Composition painting", 2),
        ("commons", "Malevich Suprematism painting", 2),
        ("commons", "Paul Klee painting 1920s", 2),
        ("commons", "Mondrian Composition painting", 2),
        ("commons", "Robert Delaunay Rythme", 1),
        ("commons", "Sophie Taeuber-Arp composition", 1),
    ]),
    ("cinema", [
        ("commons", "Méliès Trip to the Moon still", 3),
        ("commons", "Muybridge horse in motion", 1),
        ("commons", "Muybridge animal locomotion plate", 1),
        ("commons", "Marey chronophotographie", 1),
        ("commons", "Cinématographe Lumière affiche", 2),
        ("commons", "Cabinet des Dr. Caligari 1920 film still", 1),
        ("commons", "Nosferatu 1922 film still shadow", 1),
    ]),
    ("architecture", [
        ("cma", {"type": "Print", "artists": "Piranesi"}, 3),
        ("cma", {"type": "Photograph", "artists": "Baldus"}, 2),
        ("cma", {"type": "Photograph", "artists": "Marville"}, 2),
        ("cma", {"type": "Photograph", "artists": "Frith"}, 1),
        ("cma", {"type": "Drawing", "q": "architecture"}, 2),
    ]),
    ("botanique", [
        ("cma", {"artists": "Redouté"}, 2),
        ("cma", {"type": "Photograph", "artists": "Atkins"}, 1),
        ("commons", "Blossfeldt Urformen der Kunst", 2),
        ("commons", "Haeckel Kunstformen der Natur plate", 3),
        ("commons", "Redouté Les Liliacées", 2),
    ]),
    ("affiche", [
        ("cma", {"type": "Print", "artists": "Toulouse-Lautrec", "q": "poster"}, 3),
        ("cma", {"type": "Print", "artists": "Chéret"}, 2),
        ("cma", {"type": "Print", "artists": "Mucha"}, 2),
        ("cma", {"type": "Print", "artists": "Steinlen"}, 1),
        ("cma", {"type": "Print", "artists": "Bonnard", "q": "poster"}, 1),
    ]),
]

# Seconde collecte (01/01/2027) : les tableaux d'un même mur se répétaient. Ajoutée au bout de la liste.
_A = lambda genre, noms, n: [("cma", {"type": genre, "artists": a}, n) for a in noms]
AJOUTS = [
    ("photo", _A("Photograph", ["Atget", "Watkins", "Stieglitz", "Le Gray", "Emerson", "Evans, Frederick", "O'Sullivan", "Muybridge", "Annan", "Coburn",
                                "Hine", "Nègre", "Jackson", "Steichen", "Talbot", "Le Secq", "Bourne", "Beato", "Fenton", "Käsebier", "White, Clarence"], 3)),
    ("peinture", _A("Painting", ["Monet", "Turner", "Cézanne", "Gogh", "Morisot", "Redon", "Corot", "Gauguin", "Pissarro", "Renoir", "Sisley", "Degas", "Manet",
                                 "Courbet", "Boudin", "Homer", "Inness", "Church", "Cole, Thomas", "Ryder", "Constable", "Ruisdael", "Heem", "Chardin",
                                 "Canaletto", "Guardi", "Fantin-Latour", "Rousseau", "Daubigny", "Seurat", "Signac", "Whistler", "Hassam", "Twachtman", "Bellows", "Friedrich"], 2)),
    ("abstrait", [("commons", t, 6) for t in ("Hilma af Klint The Ten Largest", "Hilma af Klint Swan", "Kandinsky Improvisation", "Kandinsky 1923", "Kandinsky Composition",
                                              "Malevich Suprematism", "Malevich Suprematist Composition 1916", "Paul Klee 1922", "Paul Klee Bauhaus", "Mondrian Composition with",
                                              "Mondrian Tableau", "Robert Delaunay Simultaneous", "Sophie Taeuber-Arp", "El Lissitzky Proun", "Popova Painterly Architectonic",
                                              "Theo van Doesburg Composition", "Franz Marc Kämpfende Formen", "Juan Gris still life")]),
    ("cinema", [("commons", t, 3) for t in ("Méliès Voyage dans la lune", "Muybridge animal locomotion", "Muybridge galloping", "Marey chronophotographie", "Marey vol oiseau",
                                            "Cinématographe Lumière", "Caligari 1920", "Nosferatu 1922", "Murnau Faust 1926")]),
    ("architecture", _A("Print", ["Piranesi", "Canaletto", "Meryon", "Whistler", "Pennell"], 5) + _A("Photograph", ["Baldus", "Marville", "Frith", "Evans, Frederick", "Bisson", "Le Secq", "Atget", "Salzmann", "Du Camp", "Teynard"], 3)
     + _A("Drawing", ["Robert, Hubert", "Guardi", "Panini", "Bibiena"], 3)),
    ("botanique", _A("Print", ["Redouté", "Merian", "Besler", "Hokusai", "Hiroshige"], 4) + _A("Photograph", ["Atkins", "Braun", "Cuvelier"], 3)
     + [("commons", t, 6) for t in ("Blossfeldt Urformen der Kunst", "Haeckel Kunstformen der Natur", "Redouté rose", "Redouté liliacées")]),
    ("affiche", _A("Print", ["Toulouse-Lautrec", "Chéret", "Mucha", "Steinlen", "Bonnard", "Grasset", "Penfield", "Bradley, Will", "Vallotton"], 4)
     + [("commons", t, 4) for t in ("Jules Chéret affiche", "Mucha poster", "Toulouse-Lautrec affiche", "Privat-Livemont affiche", "Steinlen affiche")]),
    ("estampe", _A("Print", ["Hokusai", "Hiroshige", "Utamaro", "Hasui", "Kunisada", "Dürer", "Rembrandt", "Cassatt", "Vuillard", "Rivière"], 4)),
]
MORT_AVANT = 1957     # domaine public en France en 2027


def mort_trop_tard(auteur):
    """Cleveland écrit « (French, 1840–1926) » : refusé si la date de mort manque ou dépasse MORT_AVANT."""
    d = re.findall(r"(\d{4})\s*[–-]\s*(?:c\. ?|after |before )?(\d{4})", auteur)
    return not d or max(int(b) for _a, b in d) >= MORT_AVANT


# Commons : la licence « Public domain » peut ne valoir qu'aux États-Unis. On ne garde que des auteurs
# morts avant 1956 (domaine public en France en 2026), reconnus dans le titre ou le champ auteur.
AUTEURS_COMMONS = ["klint", "kandinsky", "malevich", "malewitsch", "klee", "mondrian", "delaunay",
                   "taeuber", "méliès", "melies", "muybridge", "marey", "lumière", "lumiere", "auzolle",
                   "brispot", "caligari", "nosferatu", "murnau", "blossfeldt", "haeckel", "redouté", "redoute",
                   "lissitzky", "popova", "doesburg", "franz marc", "juan gris", "chéret", "cheret", "mucha", "lautrec", "livemont", "steinlen"]


def lire(url):
    for essai in range(3):
        try:
            return urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=60).read()
        except Exception as ex:  # serveur occupé : on réessaie
            if essai == 2:
                raise
            time.sleep(2 + 3 * essai)


def sans_balises(t):
    t = re.sub(r"<[^>]+>", "", t or "")
    t = t.replace("&amp;", "&").replace("&quot;", '"').replace("&#039;", "'")
    return re.sub(r"\s+", " ", t).strip()


def propre(t):
    """Texte d'une cellule : sur une ligne, sans point-virgule (séparateur de la liste)."""
    return re.sub(r"\s+", " ", (t or "").replace(";", ",")).strip()


def titre_net(t):
    """Titre de Commons débarrassé des codes Wikidata (« label QS:… ») et du préfixe de langue."""
    t = re.split(r"\s*(?:label|title) QS:", t)[0]
    t = re.sub(r"^(German|Italian|Dutch|French|English|Polish): ", "", t)
    a = t.split(" ")
    if len(a) % 2 == 0 and a[:len(a) // 2] == a[len(a) // 2:]:      # « Improvisation 19 Improvisation 19 »
        t = " ".join(a[:len(a) // 2])
    return t.strip(" .")


def slug(t, n=40):
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:n].strip("-")


def cleveland(params, nombre):
    q = {"cc0": "1", "has_image": "1", "limit": str(nombre * 6),
         "fields": "id,title,creators,creation_date,share_license_status,url,images,accession_number"}
    q.update(params)
    data = json.loads(lire("https://openaccess-api.clevelandart.org/api/artworks/?" + urlencode(q)))
    out = []
    for a in data.get("data", []):
        web = (a.get("images") or {}).get("web") or {}
        if a.get("share_license_status") != "CC0" or not web.get("url"):
            continue
        if max(int(web.get("width") or 0), int(web.get("height") or 0)) < COTE_MIN:
            continue
        auteur = ", ".join(c.get("description", "") for c in a.get("creators") or []) or "Anonyme"
        out.append({"titre": a.get("title") or "", "auteur": auteur, "date": a.get("creation_date") or "",
                    "source": "Cleveland Museum of Art (Open Access)", "licence": "CC0 1.0",
                    "page": a.get("url") or "", "url": web["url"], "cle": "cma-%s" % a.get("id")})
        if len(out) >= nombre:
            break
    return out


def commons(texte, nombre):
    q = {"action": "query", "format": "json", "generator": "search",
         "gsrsearch": texte + " filetype:bitmap", "gsrnamespace": "6", "gsrlimit": str(nombre * 8),
         "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": str(COTE_MAX),
         "iiextmetadatafilter": "LicenseShortName|Artist|ObjectName|DateTimeOriginal"}
    data = json.loads(lire("https://commons.wikimedia.org/w/api.php?" + urlencode(q)))
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        i = (p.get("imageinfo") or [{}])[0]
        meta = dict((k, sans_balises(v.get("value", ""))) for k, v in (i.get("extmetadata") or {}).items())
        licence = meta.get("LicenseShortName", "")
        if licence not in ("Public domain", "CC0"):
            continue
        if max(i.get("width", 0), i.get("height", 0)) < COTE_MIN or not i.get("thumburl"):
            continue
        titre = re.sub(r"\.(jpe?g|png|tiff?)$", "", p["title"][5:], flags=re.I)
        auteur = meta.get("Artist", "")
        if not any(n in (titre + " " + auteur).lower() for n in AUTEURS_COMMONS):
            continue
        if not p["title"].lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        out.append({"titre": meta.get("ObjectName") or titre, "auteur": auteur or "Voir la page", "date":
                    re.split(r"\s*date QS", meta.get("DateTimeOriginal", ""))[0], "source": "Wikimedia Commons",
                    "licence": "Domaine public" if licence == "Public domain" else "CC0 1.0",
                    "page": "https://commons.wikimedia.org/wiki/" + quote(p["title"].replace(" ", "_")),
                    "url": i["thumburl"].split("?")[0], "cle": "commons-%s" % p.get("pageid")})
        if len(out) >= nombre:
            break
    return out


def taille(f):
    r = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", f], capture_output=True, text=True).stdout
    w = re.search(r"pixelWidth: (\d+)", r)
    h = re.search(r"pixelHeight: (\d+)", r)
    return (int(w.group(1)), int(h.group(1))) if w and h else (0, 0)


def planche(lignes):
    """Planche de contrôle (HTML) pour regarder toute la banque d'un coup d'œil."""
    h = ["<!doctype html><meta charset='utf-8'><title>Banque d'images des cadres</title>",
         "<style>body{font:13px sans-serif;margin:20px}h2{margin-top:28px}figure{display:inline-block;"
         "width:220px;margin:6px;vertical-align:top}img{max-width:220px;max-height:220px}"
         "figcaption{font-size:11px;color:#444}</style><h1>Banque d'images des cadres</h1>"]
    motif = None
    for l in lignes:
        if l["motif"] != motif:
            motif = l["motif"]
            h.append("<h2>%s</h2>" % motif)
        h.append("<figure><img src='%s'><figcaption>%s<br>%s<br>%s, %s</figcaption></figure>" % (
            l["fichier"], l["titre"], l["auteur"], l["source"], l["licence"]))
    with io.open(os.path.join(DEST, "planche.html"), "w", encoding="utf-8") as f:
        f.write("\n".join(h))


def lire_liste():
    with io.open(LISTE, encoding="utf-8") as f:
        rangs = [r.rstrip("\n").split(";") for r in f if r.strip()]
    return [dict(zip(rangs[0], r)) for r in rangs[1:]]


def ajouter():
    """Complète la banque : recherches de front (six à la fois ; Commons une par une, il refuse sinon), une ligne par œuvre nouvelle, au bout de la liste."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock
    os.makedirs(DEST, exist_ok=True)
    lignes = lire_liste()
    pages, titres = set(l["page"] for l in lignes), set(l["titre"].lower() for l in lignes)
    if os.path.exists(ECARTEES):
        with io.open(ECARTEES, encoding="utf-8") as f:
            pages.update(r.strip() for r in f)
    un = Lock()

    def doucement(f, *a):
        with un:
            time.sleep(1.5)
            return f(*a)
    rangs = {}
    for l in lignes:
        rangs[l["motif"]] = rangs.get(l["motif"], 0) + 1
    taches = [(m, g, a, n) for m, r in AJOUTS for g, a, n in r]

    def chercher(t):
        try:
            return t[0], [x for x in (cleveland(t[2], t[3] + 3) if t[1] == "cma" else doucement(commons, t[2], t[3] + 3)) if t[1] != "cma" or not mort_trop_tard(x["auteur"])][:t[3]]
        except Exception as ex:
            print("  ! %s : %s" % (t[2], ex))
            return t[0], []
    with ThreadPoolExecutor(6) as ex:
        trouves = list(ex.map(chercher, taches))
    neuves = []
    for motif, l in trouves:
        for t in l:
            d = dict((k, propre(str(v))) for k, v in t.items())
            d["titre"] = titre_net(d["titre"])
            if d["page"] in pages or d["titre"].lower() in titres:
                continue
            pages.add(d["page"])
            titres.add(d["titre"].lower())
            rangs[motif] = rangs.get(motif, 0) + 1
            nom = "%s-%02d-%s" % (motif, rangs[motif], slug(d["titre"]) or "image")
            neuves.append(dict(d, id=nom, motif=motif, fichier=nom + ".jpg"))

    def prendre(d):
        f = os.path.join(DEST, d["fichier"])
        try:
            if not os.path.exists(f):
                with open(f, "wb") as h:
                    h.write(doucement(lire, d["url"]) if "wikimedia" in d["url"] else lire(d["url"]))
                subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82", "-Z", str(COTE_MAX), f, "--out", f], capture_output=True)
            w, h = taille(f)
            return dict(d, largeur=str(w), hauteur=str(h)) if w else None
        except Exception as ex:
            print("  ! %s : %s" % (d["fichier"], ex))
            return None
    with ThreadPoolExecutor(6) as ex:
        neuves = [d for d in ex.map(prendre, neuves) if d]
    ecrire(lignes + neuves)
    planche(neuves)
    print("%d images ajoutées, %d en tout" % (len(neuves), len(lignes) + len(neuves)))


def ecrire(lignes):
    with io.open(LISTE, "w", encoding="utf-8", newline="\n") as f:
        f.write(";".join(COLONNES) + "\n")
        for l in lignes:
            f.write(";".join(l.get(c, "") for c in COLONNES) + "\n")


def main():
    if "--ajouter" in sys.argv:
        ajouter()
        return
    if "--planche" in sys.argv:
        planche(lire_liste())
        return
    os.makedirs(DEST, exist_ok=True)
    os.makedirs(os.path.dirname(LISTE), exist_ok=True)
    lignes, vus, titres = [], set(), set()
    for motif, recherches in RECETTES:
        n = 0
        for genre, arg, nombre in recherches:
            try:
                trouves = cleveland(arg, nombre) if genre == "cma" else commons(arg, nombre)
            except Exception as ex:
                print("  ! %s %s : %s" % (genre, arg, ex))
                continue
            if not trouves:
                print("  - rien pour %s %s" % (genre, arg))
            for t in trouves:
                if t["cle"] in vus:
                    continue
                vus.add(t["cle"])
                n += 1
                nom = "%s-%02d-%s.jpg" % (motif, n, slug(t["titre"]) or "image")
                dest = os.path.join(DEST, nom)
                try:
                    if not os.path.exists(dest):
                        with open(dest, "wb") as f:
                            f.write(lire(t["url"]))
                        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82",
                                        "-Z", str(COTE_MAX), dest, "--out", dest], capture_output=True)
                        time.sleep(0.5)
                    w, h = taille(dest)
                    if not w:
                        raise ValueError("image illisible")
                except Exception as ex:
                    print("  ! %s : %s" % (nom, ex))
                    if os.path.exists(dest):
                        os.remove(dest)
                    n -= 1
                    continue
                l = dict((k, propre(str(v))) for k, v in t.items())
                l["titre"] = titre_net(l["titre"])
                if (motif, l["titre"].lower()) in titres:   # même œuvre, autre fichier : une seule suffit
                    os.remove(dest)
                    continue
                titres.add((motif, l["titre"].lower()))
                l.update({"id": nom[:-4], "motif": motif, "fichier": nom, "largeur": str(w), "hauteur": str(h)})
                lignes.append(l)
                print("%s  %s — %s (%s)" % (nom, l["titre"][:50], l["auteur"][:40], l["licence"]))
    ecrire(lignes)
    planche(lignes)
    octets = sum(os.path.getsize(os.path.join(DEST, l["fichier"])) for l in lignes)
    print("%d images, %.1f Mo, liste : %s" % (len(lignes), octets / 1e6, LISTE))


if __name__ == "__main__":
    main()
