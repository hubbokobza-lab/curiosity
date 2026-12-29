# -*- coding: utf-8 -*-
"""Objets de la bibliothèque Archicad, interprétés directement depuis leur source GDL (hsf/)."""
from __future__ import division, print_function, absolute_import
import io
import os, sys, re, glob, unicodedata, hashlib
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    ROOT = os.path.expanduser("~/Desktop/GDL-Rhino")
# Le paquet gdl/ (à la racine) doit passer avant rhino/gdl.py (la commande), qui porte le même nom.
if ROOT in sys.path:
    sys.path.remove(ROOT)
sys.path.insert(0, ROOT)
if "gdl" in sys.modules and not hasattr(sys.modules["gdl"], "__path__"):
    del sys.modules["gdl"]
import importlib
_reload = getattr(importlib, "reload", None) or reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
import gdl.lexer, gdl.polyline, gdl.params, gdl.scene, gdl.matrix, gdl.hote, gdl.interp, gdl.library, gdl.niveau


def _empreinte():
    """Dates des fichiers dont dépend la bibliothèque ouverte, et module de l'interpréteur en mémoire."""
    ici = os.path.join(ROOT, "rhino")
    fichiers = sorted(glob.glob(os.path.join(ROOT, "gdl", "*.py"))) + [
        os.path.join(ici, n) for n in ("gdl_lib.py", "gdl_scene.py", "gdl_sync.py")]
    try:
        return [(f, os.path.getmtime(f)) for f in fichiers] + [id(gdl.interp)]
    except OSError:
        return None


# La commande recharge ce module à chaque lancement. Tant que le code n'a pas changé sur le disque, l'interpréteur n'est pas
# rechargé et la bibliothèque ouverte (index, paramètres, scripts découpés) est gardée d'une commande à l'autre.
_AVANT = globals().get("_EMPREINTE")
_EMPREINTE = _empreinte()
_GARDER = _EMPREINTE is not None and _AVANT == _EMPREINTE
if not _GARDER:
    for _m in (gdl.matrix, gdl.lexer, gdl.polyline, gdl.params, gdl.scene, gdl.hote, gdl.interp, gdl.library, gdl.niveau):
        _reload(_m)
from gdl.library import Library
from gdl.interp import Interpreter
from gdl.params import ui_layout
from gdl.scene import ouvertures
from gdl.niveau import niveau, ECARTE, SUPPRIME
import gdl_core as core
import gdl_scene
import gdl_sync
_reload(gdl_sync)
import gdl_mur
_reload(gdl_mur)
from gdl.library import is_porte_fenetre

# « doors and windows » : doublon anglais (Archicad 28) des portes et fenêtres de la bibliothèque 27.
# Châssis de toit et lucarnes : hébergés par un toit, pas par un mur.
HORS_PERIMETRE = ("escalier", "stair", "doors and windows", "châssis de toit",
                  "garde-corps", "railing", "mur-rideau", "curtain",
                  "fra-sui")   # menuiseries paramétrables : pas dans le sélecteur, en attente de leur outil
PREFIX = "LIB:"
# Version légère (28/12/2026) : le sélecteur ne propose plus les objets d'Archicad, seulement les générateurs et le
# mobilier de Curiosity. CURIOSITY_ARCHICAD=1 les remontre sur un poste qui a encore la bibliothèque complète.
ARCHICAD_VISIBLE = os.environ.get("CURIOSITY_ARCHICAD") == "1"
MAILLAGE = "MAILLAGE:"  # modèles figés (gdl_maillage.py)
_LIB = globals().get("_LIB") if _GARDER else None
_LOCALE = globals().get("_LOCALE") if _GARDER and _LIB is not None else None
_VDIR = globals().get("_VDIR") if _GARDER else None
_MOTEUR = globals().get("_MOTEUR") if _GARDER else None
_DEV = None                # mode_dev(), demandé une fois par commande


def version_moteur():
    """Empreinte du code qui construit la géométrie (gdl/*.py et rhino/gdl_scene.py).
    Elle entre dans le nom des blocs : toute correction de l'interpréteur périme les blocs déjà construits."""
    global _MOTEUR
    if _MOTEUR is None:
        here = os.path.dirname(os.path.abspath(gdl_scene.__file__))
        fichiers = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(gdl.interp.__file__)), "*.py")))
        h = hashlib.md5()
        for fn in fichiers + [os.path.join(here, "gdl_scene.py")]:
            with open(fn, "rb") as f:
                h.update(os.path.basename(fn).encode("ascii") + b"\0" + f.read().replace(b"\r\n", b"\n"))
        _MOTEUR = h.hexdigest()[:8]
    return _MOTEUR


def racine_source():
    """Dossier du projet qui contient hsf/ et editeurs/. Le plugin de développement lance une copie locale du code
    (plugin/Miroir.cs) : source.txt y donne le dossier d'origine."""
    if not os.path.isdir(os.path.join(ROOT, "hsf")):
        try:
            d = gdl.library.lire_texte(os.path.join(ROOT, "source.txt")).strip()
            if os.path.isdir(os.path.join(d, "hsf")):
                return d
        except (OSError, IOError):
            pass
    return ROOT


def _reseau(chemin):
    """Ce dossier est-il sur un partage réseau ? (Mac : tout volume monté ; Windows : \\\\serveur ou lecteur réseau)"""
    p = os.path.realpath(chemin)
    if p.startswith(("/Volumes/", "\\\\", "//")):
        return True
    if os.name == "nt" or sys.platform == "cli" and p[1:2] == ":":
        try:
            import System
            return System.IO.DriveInfo(p[:1]).DriveType == System.IO.DriveType.Network
        except Exception:
            return False
    return False


def mode_dev():
    """Poste de développement : on lit hsf/ et editeurs/ du projet. CURIOSITY_MODE=sync : pièces installées, comme chez
    un utilisateur ; CURIOSITY_MODE=dev : toujours hsf/.
    hsf/ sur un partage réseau (CuriosityDev, Recette) : les pièces installées sur le poste passent avant hsf/. Chaque
    script y coûte 80 ms, et une cuisine en lit 180 : c'étaient les 15 à 20 s de gel à la pose et à la réouverture."""
    global _DEV
    if _DEV is None:
        modes = [os.environ.get(v) for v in ("CURIOSITY_MODE", "RHINOTHEQUE_MODE", "GDL_RHINO_MODE")]
        hsf = os.path.join(racine_source(), "hsf")
        _DEV = "sync" not in modes and os.path.isdir(hsf) and (
            "dev" in modes or not _reseau(hsf) or not gdl_sync.installe())
    return _DEV


def library():
    global _LIB, _VDIR
    if _LIB is not None and _VDIR and not os.path.isdir(_VDIR):
        _LIB = None    # pièces remplacées entre-temps (autre fenêtre de Rhino)
    if _LIB is None:
        if mode_dev():
            d = racine_source()
            _LIB = Library([os.path.join(d, "hsf")] + sorted(glob.glob(os.path.join(d, "editeurs", "*", "hsf"))),
                           cache_file=os.path.join(ROOT, "cache", "index_rhino.json"))
        else:
            vdir = _VDIR = gdl_sync.synchroniser()
            if vdir:
                gdl.niveau.MANUEL_FILE = os.path.join(vdir, "tri_manuel.csv")
                gdl.niveau._MANUEL = None
                _LIB = _ouvrir(vdir)
            else:
                _LIB = Library([])
    return _LIB


def _ouvrir(vdir):
    return Library(gdl_sync.racines(vdir), cache_file=os.path.join(vdir, "index.json"))


def pieces_absentes():
    """Message à montrer quand les pièces d'Archicad manquent (et ne se téléchargent pas), sinon None."""
    global _LIB
    if _LIB is not None and not _LIB.paths:
        _LIB = None   # un premier téléchargement manqué ne condamne pas le reste de la session
    if library().paths:
        return None
    return (u"Cet outil assemble quelques pièces d'Archicad (3 Mo) que Curiosity télécharge à la première utilisation. "
            u"Elles ne sont pas sur ce poste et le téléchargement n'a pas abouti.\n\n"
            u"Vérifier la connexion internet, puis relancer l'outil. Les autres outils et le mobilier n'en ont pas besoin.")


def dossier_piece(nom):
    """Dossier d'une pièce déjà sur le poste, pour sa vignette dans le sélecteur ; None sinon. Jamais de réseau."""
    global _LOCALE
    if _LOCALE is None:
        vdir = None if mode_dev() or _LIB is not None else gdl_sync.installe()
        _LOCALE = _ouvrir(vdir) if vdir else library() if mode_dev() or _LIB is not None else Library([])
    p = _LOCALE.find(nom)
    return p.path if p is not None else None


def mettre_a_jour():
    """Force la vérification de la dernière archive de pièces et recharge la bibliothèque."""
    global _LIB, _LOCALE
    if mode_dev():
        print("Curiosity : poste de développement, objets lus dans %s." % ROOT)
        return
    if gdl_sync.complete():
        print("Curiosity : la bibliothèque complète déjà installée est utilisée, rien à télécharger.")
    gdl_sync.synchroniser(forcer=True)
    _LIB = _LOCALE = None
    library()


def catalogue():
    """{« Catégorie / Nom » : nom de l'objet} pour les objets du périmètre."""
    out = {}
    for p in library().objects():
        low = unicodedata.normalize("NFC", p.path).lower()
        if any(h in low for h in HORS_PERIMETRE):
            continue
        parts = p.path.split(os.sep)
        cat = parts[-2] if len(parts) > 1 else ""
        cat = cat[:-3] if cat.endswith(" 27") else cat
        nom = p.name[:-3] if p.name.endswith(" 27") else p.name
        out["%s / %s" % (cat, nom)] = p.name
    return out


# Réglages sans effet sur le volume 3D : on ne les montre pas dans la fenêtre d'options
_SANS_3D_TAGS = ("PenColor", "FillPattern", "LineType")
_SANS_3D_NOMS = ("gs_ui_current_page", "idetlevel2d", "isymbolstyle")
_SANS_3D_PREFIXES = ("gs_list_", "fm_")
_SANS_3D_ONGLETS = ("2d", "encombrement", "description", "listing", "minimum space")
_LIBELLES = {"a": "Largeur", "b": "Profondeur", "zzyzx": "Hauteur"}


def _sans_3d(part):
    """Noms (minuscules) des paramètres qui ne changent rien au volume : stylos, hachures,
    types de ligne, symbole 2D, listes et métrés."""
    out = set()
    for tag, name, _l, _f in part.params.order:
        low = name.lower()
        if tag in _SANS_3D_TAGS or low in _SANS_3D_NOMS or low.startswith(_SANS_3D_PREFIXES):
            out.add(low)
    return out


def _texte(x):
    """Libellé d'une liste de choix : « 2 » plutôt que « 2.0 »."""
    try:
        v = float(x)
        return str(int(v)) if v == int(v) else x
    except (TypeError, ValueError, OverflowError):
        return x


def _P(field, lists):
    kind, name, label, default, _child = field
    label = label or _LIBELLES.get(name.lower(), name)
    if kind == "title":
        return core.P(name, label, "title")
    if kind == "bool":
        default = 1 if default else 0
    e = lists.get(name.lower())
    if e and e["choices"] and kind != "bool":
        return core.P(name, label, "choice", default, options=[(c, _texte(t)) for c, t in zip(e["choices"], e["labels"])])
    lo, hi = e["range"] if e and e["range"] else (None, None)
    return core.P(name, label, kind, default, lo, hi)


def spec_for(part_name):
    lib = library()
    part = lib.find(part_name)
    if part is None:
        return None
    general, tabs = ui_layout(part.params)
    try:
        _env, lists, hidden = Interpreter(lib).run_ui(part)
    except Exception as ex:
        print("GDL : script des valeurs ignoré (%s)" % ex)
        lists, hidden = {}, set()
    G = [_P(f, lists) for f in general]
    T = []
    hidden = set(hidden) | _sans_3d(part)
    for ttl, fields in tabs:
        if any(m in (ttl or "").lower() for m in _SANS_3D_ONGLETS):
            continue
        ps = [_P(f, lists) for f in fields if f[1].lower() not in hidden]
        if any(p.kind != "title" for p in ps):
            T.append((ttl, ps))

    def constrain(values, changed=""):
        try:
            env, _l, _h = Interpreter(lib).run_ui(part, values, changed)
        except Exception as ex:
            print("GDL : contraintes ignorées (%s)" % ex)
            return values
        out = dict(values)
        # tous les paramètres de l'objet, y compris cachés (ex. iStyle piloté par stStyle)
        noms = {n.lower(): n for (_t, n, _l, _f) in part.params.order if _t != "Title"}
        for k in values:
            noms[k.lower()] = k
        for low, k in noms.items():
            if low not in env:
                continue
            v = env[low]
            if k not in values and isinstance(v, (int, float, str)) and v == part.params.defaults.get(low):
                continue
            if isinstance(v, (int, float, str)):
                e = lists.get(low)
                if e and e["range"] and isinstance(v, (int, float)):
                    lo, hi = e["range"]
                    if lo is not None: v = max(v, lo)
                    if hi is not None: v = min(v, hi)
                out[k] = v
        return out
    nom = part.name[:-3] if part.name.endswith(" 27") else part.name

    mur = is_porte_fenetre(part.path)

    def build(values):
        scene = Interpreter(lib).run_part(part, overrides=values)
        geos, failed = gdl_scene.scene_to_geometry(scene)
        if mur:  # repère GDL des portes et fenêtres (y vertical) -> bloc en z vertical
            xf = gdl_mur.vers_z_haut()
            for g in geos:
                if g[0] is not None:
                    g[0].Transform(xf)
        r = scene.report
        if failed or r["commands"] or r["errors"]:
            print("GDL %s : %d formes, non converties %s, commandes ignorées %s, erreurs %d"
                  % (nom, len(scene.shapes), failed, dict(r["commands"]), len(r["errors"])))
        return geos

    def trous(values, epaisseur, retrait):
        """Trou(s) du mur décrits par l'objet : [(contour [(x, y)], z0, z1)] en mètres, repère GDL."""
        return ouvertures(Interpreter(lib).run_part(part, overrides=values), epaisseur, retrait)

    return {
        "id": PREFIX + part.name, "name": nom, "dialog_title": "Options " + nom,
        "general": G, "tabs": T, "constrain": constrain, "build": build,
        "meta": meta_of(part), "version": version_moteur(),
        "mur": mur, "path": part.path, "trous": trous if mur else None,
    }


def meta_of(part):
    """Auteur, licence, mots-clés, commentaire : lus dans libpartdocs.xml de l'objet."""
    fn = os.path.join(part.path, "libpartdocs.xml")
    txt = ""
    if os.path.exists(fn):
        txt = gdl.library.lire_texte(fn).replace(u"\r", u"\n")

    def tag(t):
        m = re.search(r"<%s[^>]*>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</%s>" % (t, t), txt, re.S)
        return m.group(1).strip() if m else ""
    auteur = tag("Author")
    lic = (tag("Type") + " " + tag("Version")).strip()
    if not auteur or "GRAPHISOFT" in auteur.upper():
        return {"source": part.name + " (Archicad 28)",
                "licence": "CC BY 4.0, (c) GRAPHISOFT, interprété et modifié"}
    return {"source": part.name, "author": auteur, "licence": lic,
            "keywords": tag("Keywords").rstrip(", "), "comment": tag("CommentSection")}


def categorie_of(nom):
    """Catégorie d'un objet de la bibliothèque (dossier parent, sans « 27 »), comme dans catalogue()."""
    p = library().find(nom)
    if p is None:
        return ""
    parts = p.path.split(os.sep)
    cat = parts[-2] if len(parts) > 1 else ""
    cat = cat[:-3] if cat.endswith(" 27") else cat
    return unicodedata.normalize("NFC", u"%s" % cat)   # dossiers macOS : accents décomposés


def _clean(n):
    return n[:-3] if n.endswith(" 27") else n


def famille_of(nom):
    """Famille d'un objet (« Rivage 29 » -> « Rivage »), comme dans familles()."""
    nom = _clean(nom)
    m = re.match(r"^(.*?)\s+(\d+(?:x\d+)?[A-Za-z]?)$", nom)
    return m.group(1) if m else nom


ARCHICAD = "Archicad"


def provenance(path):
    """Source d'un objet : « Archicad », le nom de l'éditeur (editeurs/<éditeur>/) ou celui de la source
    d'un modèle figé (maillages/<source>/)."""
    parts = unicodedata.normalize("NFC", path).replace("\\", "/").split("/")
    for cle in ("editeurs", "maillages"):
        i = len(parts) - 1 - parts[::-1].index(cle) if cle in parts else -1
        if 0 <= i < len(parts) - 1:
            return parts[i + 1]
    return ARCHICAD


def familles():
    """{catégorie: {famille: [(variante, nom de l'objet, dossier, niveau, provenance)]}}

    niveau : « Essentiel » ou « Avancé » (gdl/niveau.py) ; les objets « Écarté » sont omis.
    provenance : voir provenance().
    """
    out = {}
    for p in library().objects():
        low = unicodedata.normalize("NFC", p.path).lower()
        if any(h in low for h in HORS_PERIMETRE):
            continue
        niv = niveau(p.path)[0]
        if niv in (ECARTE, SUPPRIME):
            continue
        cat = unicodedata.normalize("NFC", _clean(os.path.basename(os.path.dirname(p.path))))
        nom = _clean(p.name)
        m = re.match(r"^(.*?)\s+(\d+(?:x\d+)?[A-Za-z]?)$", nom)
        fam, var = (m.group(1), m.group(2)) if m else (nom, "")
        out.setdefault(cat, {}).setdefault(fam, []).append((var, p.name, p.path, niv, provenance(p.path)))
    for cat, nom, d in maillages():
        m = re.match(r"^(.*?)\s+(\d+(?:x\d+)?[A-Za-z]?)$", nom)
        fam, var = (m.group(1), m.group(2)) if m else (nom, "")
        out.setdefault(cat, {}).setdefault(fam, []).append((var, MAILLAGE + d, d, "Essentiel", provenance(d)))
    for cat in out.values():
        for fam in cat.values():
            fam.sort(key=lambda t: (len(t[0]), t[0]))
    return out


def vignette(path):
    for f in (os.path.join(path, "images", "Picture_0.png"), os.path.join(path, "vignette.png")):
        if os.path.exists(f):
            return f
    return None


def racine_maillages():
    """Dossier des fiches de modèles figés : maillages/<source>/<catégorie>/<nom>/meta.json."""
    if mode_dev():
        return os.path.join(racine_source(), "maillages")
    library()
    return os.path.join(_VDIR, "maillages") if _VDIR else None


def maillages():
    """[(catégorie, nom, dossier de la fiche)]"""
    r = racine_maillages()
    out = []
    if r and os.path.isdir(r):
        for meta in glob.glob(os.path.join(r, "*", "*", "*", "meta.json")):
            d = os.path.dirname(meta)
            parts = d.split(os.sep)
            out.append((unicodedata.normalize("NFC", parts[-2]), unicodedata.normalize("NFC", parts[-1]), d))
    return out


def root_dev():
    """Racine du projet sur le poste de développement (pour les .3dm déjà convertis), sinon None."""
    return racine_source() if mode_dev() else None
