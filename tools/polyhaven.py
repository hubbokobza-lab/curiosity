# -*- coding: utf-8 -*-
"""Modèles Poly Haven (CC0) pour la Rhinothèque.

    python3 tools/polyhaven.py telecharger   glTF 1k et vignettes des modèles de sources/Poly Haven/selection.json
    python3 tools/polyhaven.py catalogue     fiches maillages/Poly Haven/<catégorie>/<nom>/ (meta.json + vignette)

Entre les deux, tools/rhino_maillages.py (lancé dans Rhino 8 ou 9) convertit chaque glTF en .3dm
lisible par Rhino 7, textures comprises. Les .3dm sont publiés à part (tools/release.py --maillages) :
le plugin ne télécharge un modèle qu'au moment de le poser.

Fichiers bruts dans travail/polyhaven/ (non versionné) :
    src/<id>/...      glTF et textures téléchargés
    3dm/<id>.3dm      modèle converti
    vignettes/<id>.png
"""
import os, sys, json, shutil, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(ROOT, "sources", "Poly Haven")
TRAVAIL = os.path.join(ROOT, "travail", "polyhaven")
API = "https://api.polyhaven.com"
AGENT = {"User-Agent": "rhinotheque (Bouchaud Architectes)"}
RESOLUTION = "1k"
SORTIE = os.path.join(ROOT, "maillages", "Poly Haven")


def get(url, binaire=False):
    data = urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120).read()
    return data if binaire else json.loads(data.decode("utf-8"))


def selection():
    sel = json.load(open(os.path.join(SRC, "selection.json"), encoding="utf-8"))
    return {k: v for k, v in sel.items() if not k.startswith("_")}


def _ecrire(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def telecharger_un(pid):
    dest = os.path.join(TRAVAIL, "src", pid)
    fait = os.path.join(dest, ".complet")
    if not os.path.exists(fait):
        fichiers_api = get("%s/files/%s" % (API, pid))
        if "gltf" not in fichiers_api:
            return pid + " : pas de glTF (formats : %s)" % ", ".join(sorted(fichiers_api))
        g = fichiers_api["gltf"][RESOLUTION]["gltf"]
        fichiers = [(g["url"], os.path.basename(g["url"]))] + [(v["url"], k) for k, v in g.get("include", {}).items()]
        for url, rel in fichiers:
            rel = os.path.normpath(rel)
            if rel.startswith("..") or os.path.isabs(rel):
                raise ValueError("chemin suspect : %s" % rel)
            _ecrire(os.path.join(dest, rel), get(url, True))
        open(fait, "w").close()
    vig = os.path.join(TRAVAIL, "vignettes", pid + ".png")
    if not os.path.exists(vig):
        _ecrire(vig, get("https://cdn.polyhaven.com/asset_img/thumbs/%s.png?width=256&height=256" % pid, True))
    return pid


def telecharger():
    sel = selection()
    def sur(pid):
        try:
            return telecharger_un(pid)
        except Exception as ex:
            return "%s : erreur %s" % (pid, ex)
    with ThreadPoolExecutor(6) as ex:
        for i, r in enumerate(ex.map(sur, sorted(sel)), 1):
            print("%3d/%d %s" % (i, len(sel), r), flush=True)


def catalogue(url_base):
    """Fiches du catalogue : une par modèle converti. url_base : adresse de la Release des .3dm."""
    infos = get("%s/assets?t=models" % API)
    if os.path.isdir(SORTIE):
        shutil.rmtree(SORTIE)
    n = 0
    for pid, (cat, nom) in sorted(selection().items()):
        f3dm = os.path.join(TRAVAIL, "3dm", pid + ".3dm")
        if not os.path.exists(f3dm):
            print("non converti :", pid)
            continue
        a = infos[pid]
        d = os.path.join(SORTIE, cat, nom)
        os.makedirs(d)
        meta = {"id": pid, "nom": nom, "categorie": cat, "source": "Poly Haven",
                "page": "https://polyhaven.com/a/" + pid, "licence": "CC0",
                "auteurs": sorted(a.get("authors", {})), "dimensions_m": [round(x / 1000.0, 3) for x in a.get("dimensions", [])],
                "fichier": pid + ".3dm", "url": url_base.rstrip("/") + "/" + pid + ".3dm",
                "taille": os.path.getsize(f3dm)}
        with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
        shutil.copy(os.path.join(TRAVAIL, "vignettes", pid + ".png"), os.path.join(d, "vignette.png"))
        n += 1
    print("%d fiches dans %s" % (n, SORTIE))


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action == "telecharger":
        telecharger()
    elif action == "catalogue":
        catalogue(sys.argv[2] if len(sys.argv) > 2 else "https://github.com/hubbokobza-lab/curiosity/releases/download/maillages-1")
    else:
        print(__doc__)
