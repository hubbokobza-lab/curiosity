"""Publie les objets de la bibliothèque en Release GitHub, que le plugin Rhino télécharge seul.

    python3 tools/release.py              construit dist/objets.zip et dist/catalogue.json
    python3 tools/release.py --publier    construit, puis crée la Release « objets-AAAA.MM.JJ[-n] »
    python3 tools/release.py --maillages N   publie les .3dm de travail/polyhaven/3dm dans la Release « maillages-N »

Contenu du zip (chemins relatifs conservés, gdl/niveau.py s'en sert pour classer) :
    hsf/<bibliothèque>/...           objets Archicad convertis (convert.sh)
    editeurs/<éditeur>/hsf/...       objets d'éditeurs (lampes Rivage…)
    maillages/<source>/<catégorie>/<nom>/  fiches des modèles figés (meta.json, vignette.png) ;
                                     les .3dm sont dans la Release « maillages-N » (--maillages)
    tri_manuel.csv, NOTICE, catalogue.json

Les .gsm d'éditeurs sont joints à la Release pour les utilisateurs d'Archicad.
"""
import os, sys, json, glob, zipfile, datetime, subprocess, unicodedata

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.chdir(ROOT)
sys.path.insert(0, ROOT)
from gdl.library import Library
from gdl.niveau import niveau

REPO = "hubbokobza-lab/curiosity"
DIST = "dist"
PREFIXE = "objets-"


def nfc(t):
    return unicodedata.normalize("NFC", t)


# Hors périmètre du sélecteur Rhino ; aucun objet du zip n'appelle leurs macros (vérifié le 04/12/2026).
# hsf/Stair and Railing est le doublon anglais des composants d'escalier et de garde-corps : les
# garde-corps utilisent ceux de Bibliothèque Objets 27 (1.9 Garde-corps 27), déjà publiés.
# Bibliothèque FRA-SUI : macros en CC BY-ND, jamais redistribuées ; chacun l'installe chez soi (gdl_menuiserie).
EXCLUS = ("hsf/Doors and Windows", "hsf/Stair and Railing")


def exclu(source):
    return nfc(source) in EXCLUS or "FRA-SUI" in nfc(source).upper()


def sources():
    return [s for s in sorted(glob.glob("hsf/*")) if not exclu(s)] + sorted(glob.glob("editeurs/*/hsf"))


def fiches_maillages():
    """Fiches des modèles figés (tools/polyhaven.py catalogue) : meta.json et vignette, sans les .3dm."""
    return sorted(glob.glob("maillages/*/*/*/*"))


def tag_du_jour():
    base = PREFIXE + datetime.date.today().strftime("%Y.%m.%d")
    r = subprocess.run(["gh", "release", "list", "-R", REPO, "--limit", "100", "--json", "tagName"],
                       capture_output=True, text=True)
    pris = {t["tagName"] for t in json.loads(r.stdout or "[]")}
    tag, n = base, 1
    while tag in pris:
        n += 1
        tag = "%s-%d" % (base, n)
    return tag


def construire(tag):
    os.makedirs(DIST, exist_ok=True)
    lib = Library(sources())
    objets, supprimes = [], set()
    for p in sorted(lib.objects(), key=lambda q: nfc(q.path)):
        niv, motif = niveau(p.path)
        if niv == "Supprimé":
            supprimes.add(nfc(p.path).replace(os.sep, "/"))
            continue
        objets.append({"nom": nfc(p.name), "chemin": nfc(p.path), "niveau": niv})
    cat = {"version": tag, "date": datetime.datetime.now().isoformat(timespec="seconds"),
           "depot": REPO, "objets": objets,
           "comptes": {n: sum(o["niveau"] == n for o in objets) for n in ("Essentiel", "Avancé", "Écarté")}}
    with open(os.path.join(DIST, "catalogue.json"), "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)

    zp = os.path.join(DIST, "objets.zip")
    nb = 0
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src in sources():
            for dp, _dn, fns in os.walk(src):
                d = nfc(dp).replace(os.sep, "/")
                if any(d == s or d.startswith(s + "/") for s in supprimes):
                    continue
                for fn in fns:
                    if fn.startswith("."):
                        continue
                    # Rhino ne lit que la vignette ; icônes d'interface et textures Archicad écartées
                    if os.path.basename(dp) == "images" and fn != "Picture_0.png":
                        continue
                    if fn.lower().endswith((".tif", ".tiff")):
                        continue
                    full = os.path.join(dp, fn)
                    z.write(full, nfc(full).replace(os.sep, "/"))
                    nb += 1
        for f in fiches_maillages():
            z.write(f, nfc(f).replace(os.sep, "/"))
            nb += 1
        for extra in ("tri_manuel.csv", "NOTICE"):
            z.write(extra, extra)
        z.write(os.path.join(DIST, "catalogue.json"), "catalogue.json")
    print("%s : %d fichiers, %.0f Mo, %d objets (%s)" % (
        zp, nb, os.path.getsize(zp) / 1e6, len(objets), cat["comptes"]))
    return zp


def publier(tag, zp):
    gsm = sorted(glob.glob("editeurs/*/Bibliothèque*/*.gsm"))
    notes = ("Objets de Curiosity, téléchargés automatiquement par le plugin Rhino.\n\n"
             "- objets.zip : objets GDL (HSF) lus par le plugin. Objets d'origine (c) GRAPHISOFT, CC BY 4.0.\n"
             "- *.gsm : lampes Rivage pour Archicad 28, édition Boîte à Part, design Bouchaud Architectes. "
             "Prescription, devis : manon@boiteapart.com\n")
    subprocess.run(["gh", "release", "create", tag, "-R", REPO, "--title", "Objets " + tag[len(PREFIXE):],
                    "--notes", notes, "--latest", zp, os.path.join(DIST, "catalogue.json")] + gsm, check=True)
    print("Release publiée :", tag)


def publier_maillages(n):
    tag = "maillages-%s" % n
    fichiers = sorted(glob.glob("travail/polyhaven/3dm/*.3dm"))
    notes = ("Modèles 3D figés de Curiosity, au format Rhino 7 avec leurs textures. Le plugin télécharge "
             "chacun la première fois qu'on le pose.\n\n- Poly Haven (https://polyhaven.com), licence CC0.\n")
    subprocess.run(["gh", "release", "create", tag, "-R", REPO, "--title", "Modèles 3D (lot %s)" % n,
                    "--notes", notes, "--latest=false"] + fichiers[:100], check=True)
    for i in range(100, len(fichiers), 100):  # par paquets, pour ne pas dépasser la ligne de commande
        subprocess.run(["gh", "release", "upload", tag, "-R", REPO] + fichiers[i:i + 100], check=True)
    print("Release publiée :", tag, len(fichiers), "modèles")


if __name__ == "__main__":
    if "--maillages" in sys.argv:
        publier_maillages(sys.argv[sys.argv.index("--maillages") + 1])
        sys.exit()
    tag = tag_du_jour()
    zp = construire(tag)
    if "--publier" in sys.argv:
        publier(tag, zp)
