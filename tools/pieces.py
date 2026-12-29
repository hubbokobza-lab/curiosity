# -*- coding: utf-8 -*-
"""Archive réduite : les seules pièces d'Archicad dont les générateurs ont encore besoin.

    python3 -B tools/pieces.py [--source DOSSIER]              inventaire, générateur par générateur
    python3 -B tools/pieces.py [--source DOSSIER] --verifier   et contrôle : même géométrie qu'avec tout
    python3 -B tools/pieces.py [--source DOSSIER] --archive    construit dist/pieces.zip (ne publie rien)

--source : dossier qui contient hsf/ (défaut : la racine du projet). La version d'objets déjà téléchargée par
le plugin (…/Curiosity/versions/objets-…) convient, et se lit bien plus vite que le partage réseau.

La publication, sous une étiquette « pieces-AAAA.MM.JJ », revient à l'éditeur (PUBLIER.md). Les versions 0.4 du
plugin ne lisent que les étiquettes « objets- » : elles ne prendront pas cette archive pour une mise à jour.

Pièces d'un générateur : les noms d'objets écrits dans son code (« Lisse 27 »…) et, pour le mur-rideau, les
cadres et panneaux qu'il propose. Macros : celles que nomment leurs scripts, de proche en proche.
"""
from __future__ import print_function
import ast, glob, io, json, os, re, sys, unicodedata, zipfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RACINE not in sys.path:
    sys.path.insert(0, RACINE)
from gdl.library import Library, lire_texte, norm

GENERATEURS = (("Cuisine", "gdl_cuisine.py"), ("Garde-corps", "gdl_garde_corps.py"),
               ("Mur-rideau et boiseries", "gdl_mur_rideau.py"))
PREFIXE = "pieces-"
ASSET = "pieces.zip"
SCRIPTS = ("1d.gdl", "3d.gdl", "vl.gdl")       # les seuls que lit l'interpréteur (ni symbole 2D, ni interface)
FICHIERS = ("paramlist.xml", "libpartdocs.xml")
_TEXTE = re.compile(u"\"([^\"\n]*)\"|'([^'\n]*)'|`([^`\n]*)`|“([^”\n]*)”|‘([^’\n]*)’")
_APPEL = re.compile(u"\\bcall\\s*[\"'`“‘]([^\"'`”’\n]+)", re.I)


def nfc(t):
    return unicodedata.normalize("NFC", t)


def option(nom, defaut=None):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv else defaut


def bibliotheque(source):
    racines = [d for d in sorted(glob.glob(os.path.join(source, "hsf", "*")))
               if "FRA-SUI" not in nfc(d).upper() and os.path.basename(d) not in ("Doors and Windows", "Stair and Railing")]
    if not racines:
        sys.exit("Aucune bibliothèque dans %s : donner --source." % os.path.join(source, "hsf"))
    return Library(racines)


def composants_mur_rideau(lib):
    """Même règle que gdl_mur_rideau.composants()."""
    for p in lib.paths:
        parts = nfc(p).split(os.sep)
        nom = parts[-1]
        if "Murs rideaux 27" not in parts:
            continue
        if parts[-2] == "Cadre 27":
            yield p
        elif parts[-2] == "Panneau 27" and "polygonale" not in nom and not any(
                x in nom for x in ("persienne", "pers ", "angle MR")):
            yield p


def directes(lib, module):
    """Dossiers des objets que le générateur nomme lui-même."""
    with io.open(os.path.join(RACINE, "rhino", module), encoding="utf-8") as f:
        arbre = ast.parse(f.read())
    noms = set(n.value for n in ast.walk(arbre)
               if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.endswith(" 27"))
    out = set(lib.find(n).path for n in noms if lib.find(n) is not None)
    if module == "gdl_mur_rideau.py":
        out |= set(composants_mur_rideau(lib))
    return out


_APPELS = {}


def appels(lib, path):
    """Macros nommées par les scripts lus : après CALL, ou dans un texte (nom de macro mis dans une variable)."""
    if path not in _APPELS:
        out = set()
        for s in SCRIPTS:
            fn = os.path.join(path, "scripts", s)
            if not os.path.exists(fn):
                continue
            txt = lire_texte(fn, "replace")
            for m in _APPEL.finditer(txt):
                p = lib.find(m.group(1))
                if p is not None:
                    out.add(p.path)
            for m in _TEXTE.finditer(txt):
                t = next(g for g in m.groups() if g is not None)
                p = lib.index.get(norm(t)) if t else None
                if p is not None and lib.is_macro(p):
                    out.add(p.path)
        _APPELS[path] = out
    return _APPELS[path]


def cloture(lib, dossiers):
    vus, pile = set(), list(dossiers)
    while pile:
        p = pile.pop()
        if p not in vus:
            vus.add(p)
            pile.extend(appels(lib, p))
    return vus


def fichiers(path, vignette):
    out = [os.path.join(path, "scripts", s) for s in SCRIPTS] + [os.path.join(path, f) for f in FICHIERS]
    if vignette:
        out.append(os.path.join(path, "images", "Picture_0.png"))
    return [f for f in out if os.path.exists(f)]


def poids(chemins):
    return sum(os.path.getsize(f) for f in chemins) / 1e6


def inventaire(lib):
    """[(générateur, objets nommés, macros, fichiers)] et l'ensemble (objets, macros)."""
    out, objets, tout = [], set(), set()
    for nom, module in GENERATEURS:
        d = directes(lib, module)
        c = cloture(lib, d)
        out.append((nom, d, c - d, [f for p in sorted(c) for f in fichiers(p, p in d)]))
        objets |= d
        tout |= c
    return out, objets, tout - objets


def construire(lib, source, objets, macros):
    dist = os.path.join(RACINE, "dist")
    if not os.path.isdir(dist):
        os.makedirs(dist)
    zp = os.path.join(dist, ASSET)
    liste = [f for p in sorted(objets | macros) for f in fichiers(p, p in objets)]
    cat = {"objets": sorted(nfc(os.path.basename(p)) for p in objets),
           "macros": sorted(nfc(os.path.basename(p)) for p in macros),
           "licence": u"CC BY 4.0, (c) GRAPHISOFT, interprété et modifié"}
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in liste:
            z.write(f, nfc(os.path.relpath(f, source)).replace(os.sep, "/"))
        z.write(os.path.join(RACINE, "NOTICE"), "NOTICE")
        z.writestr("catalogue.json", json.dumps(cat, ensure_ascii=False, indent=1))
    return zp, len(liste) + 2


class Reduite(object):
    """La bibliothèque complète, privée de ce qui n'est pas dans l'archive."""
    def __init__(self, lib, gardes):
        self.lib, self.gardes, self.perdus = lib, gardes, set()

    def __getattr__(self, n):
        return getattr(self.lib, n)

    def find(self, name):
        p = self.lib.find(name)
        if p is not None and p.path not in self.gardes:
            self.perdus.add(p.name)
            return None
        return p


def _controler(tache):
    """(passages, écarts) d'un objet, à ses valeurs par défaut puis à chaque valeur de ses listes de choix."""
    path, gardes = tache
    from gdl.interp import Interpreter
    lib = _controler.lib
    part = lib.index[norm(os.path.basename(path))]
    cas, ecarts = [None], []
    try:
        listes = Interpreter(lib).run_ui(part)[1]
    except Exception as ex:
        listes = {}
        ecarts.append(u"%s : script des valeurs (%s)" % (part.name, ex))
    for nom, e in sorted(listes.items()):
        cas.extend({nom: v} for v in (e.get("choices") or [])[:12] if v != part.params.defaults.get(nom))
    for v in cas:
        red, res = Reduite(lib, gardes), []
        for l in (lib, red):
            try:
                s = Interpreter(l).run_part(part, overrides=v)
                res.append((sorted((sh.kind, repr(sh.matrix)) for sh in s.shapes), len(s.report["errors"])))
            except Exception as ex:
                res.append(u"%s" % ex)
        if red.perdus or res[0] != res[1]:
            ecarts.append(u"%s %s : absent %s" % (part.name, v or "", sorted(red.perdus)))
    return len(cas), ecarts


def verifier(lib, objets, macros):
    """La bibliothèque réduite donne la même scène que la complète, sans macro manquante (quatre processus)."""
    import multiprocessing
    _controler.lib, gardes = lib, objets | macros
    pool = multiprocessing.get_context("fork").Pool(4)
    try:
        res = pool.map(_controler, [(p, gardes) for p in sorted(objets)], 1)
    finally:
        pool.close()
        pool.join()
    return sum(n for n, _e in res), [e for _n, es in res for e in es]


if __name__ == "__main__":
    source = os.path.abspath(os.path.expanduser(option("--source", RACINE)))
    lib = bibliotheque(source)
    details, objets, macros = inventaire(lib)
    for nom, d, m, fs in details:
        print("\n%s : %d objets, %d macros, %d fichiers, %.1f Mo" % (nom, len(d), len(m), len(fs), poids(fs)))
        print("  objets : " + ", ".join(sorted(nfc(os.path.basename(p)) for p in d)))
        print("  macros : " + ", ".join(sorted(nfc(os.path.basename(p)) for p in m)))
    tous = [f for p in objets | macros for f in fichiers(p, p in objets)]
    print("\nEnsemble : %d objets, %d macros, %d fichiers, %.1f Mo" % (len(objets), len(macros), len(tous), poids(tous)))
    if "--verifier" in sys.argv:
        n, ecarts = verifier(lib, objets, macros)
        print("Contrôle : %d passages, %d écarts" % (n, len(ecarts)))
        for e in ecarts:
            print("  " + e)
        if ecarts:
            sys.exit(1)
    if "--archive" in sys.argv:
        zp, n = construire(lib, source, objets, macros)
        print("%s : %d fichiers, %.2f Mo (non publiée)" % (zp, n, os.path.getsize(zp) / 1e6))
