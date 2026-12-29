# -*- coding: utf-8 -*-
"""Pièces d'Archicad dont la cuisine, le garde-corps et le mur-rideau ont besoin : archive réduite (tools/pieces.py),
prise dans la dernière Release GitHub « pieces-… » la première fois qu'un de ces outils sert, jamais à l'ouverture
du sélecteur. Un poste qui a déjà la bibliothèque complète (versions 0.4 et avant) continue de s'en servir, sans
rien télécharger : les objets Archicad déjà posés y restent modifiables.

Au plus une vérification par heure (CuriosityMiseAJour pour vérifier tout de suite). Hors ligne ou en cas d'erreur, la version déjà
téléchargée reste utilisée. Les pièces sont rangées dans :
    macOS   ~/Library/Application Support/Curiosity/
    Windows %APPDATA%/Curiosity/
    (ou le dossier donné par la variable d'environnement CURIOSITY_DATA)
Un dossier laissé par une version précédente (Rhinotheque 0.2, GDL-Rhino 0.1) est repris tel quel (renommé).

Ce module n'importe rien de Rhino : il se teste en Python seul.
"""
from __future__ import division, print_function, absolute_import
import os, sys, json, time, shutil, zipfile, tempfile
try:
    from urllib.request import Request, urlopen
except ImportError:  # IronPython 2
    from urllib2 import Request, urlopen

REPO = "hubbokobza-lab/curiosity"
AGENT = "curiosity"
PREFIXE = "pieces-"      # les versions 0.4 lisent « objets- » : les deux archives ne se mélangent pas
ASSET = "pieces.zip"
COMPLETE = "objets-"     # bibliothèque complète des versions précédentes, dans versions/
INTERVALLE = 3600  # 1 h : l'API GitHub sans jeton autorise 60 requêtes par heure et par adresse IP
DELAI = 10         # secondes d'attente d'une réponse de GitHub...
DELAI_COURT = 3    # ... et quand des pièces sont déjà là : la vérification bloque Rhino, elle ne doit pas se sentir


def dossier():
    d = next((os.environ[v] for v in ("CURIOSITY_DATA", "RHINOTHEQUE_DATA", "GDL_RHINO_DATA") if os.environ.get(v)), None)
    if not d:
        if sys.platform == "darwin" or os.path.isdir("/System/Library/CoreServices"):   # IronPython sur Mac : « cli »
            base, nom, anciens = os.path.expanduser("~/Library/Application Support"), "Curiosity", ("Rhinotheque", "GDL-Rhino")
        elif os.name == "nt":
            base, nom, anciens = os.environ.get("APPDATA", os.path.expanduser("~")), "Curiosity", ("Rhinotheque", "GDL-Rhino")
        else:
            base, nom, anciens = os.path.expanduser("~"), ".curiosity", (".rhinotheque", ".gdl-rhino")
        d = os.path.join(base, nom)
        for ancien in anciens:  # objets déjà téléchargés par une version précédente : pas de nouveau téléchargement
            vieux = os.path.join(base, ancien)
            if not os.path.isdir(d) and os.path.isdir(vieux):
                try:
                    os.rename(vieux, d)
                except OSError:
                    pass
    if not os.path.isdir(d):
        os.makedirs(d)
    return d


def _etat_fn():
    return os.path.join(dossier(), "etat.json")


def etat():
    try:
        with open(_etat_fn(), "rb") as f:
            return json.loads(f.read().decode("utf-8-sig"))
    except (OSError, IOError, ValueError):
        return {}


def _sauver(e):
    with open(_etat_fn(), "w") as f:
        json.dump(e, f, indent=1)


IRONPYTHON = sys.platform == "cli"  # Rhino 7 : IronPython 2.7, on passe par .NET pour HTTPS


def _get(url, timeout=DELAI):
    req = Request(url, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"})
    return urlopen(req, timeout=timeout)


def _texte(url, delai=DELAI):
    if IRONPYTHON:
        import System
        System.Net.ServicePointManager.SecurityProtocol = System.Net.SecurityProtocolType.Tls12
        req = System.Net.WebRequest.Create(url)      # WebClient n'a pas de délai réglable (100 s)
        req.UserAgent = AGENT
        req.Timeout = int(delai * 1000)
        rep = req.GetResponse()
        try:
            return System.IO.StreamReader(rep.GetResponseStream(), System.Text.Encoding.UTF8).ReadToEnd()
        finally:
            rep.Close()
    return _get(url, delai).read().decode("utf-8")


def _fichier(url, dest):
    if IRONPYTHON:
        import System
        System.Net.ServicePointManager.SecurityProtocol = System.Net.SecurityProtocolType.Tls12
        wc = System.Net.WebClient()
        wc.Headers.Add("User-Agent", AGENT)
        wc.DownloadFile(url, dest)
        return
    with open(dest, "wb") as f:
        shutil.copyfileobj(_get(url, timeout=120), f, 1 << 20)


def derniere_release(delai=DELAI):
    """(tag, url du zip) de la Release de pièces la plus récente, ou None."""
    data = json.loads(_texte("https://api.github.com/repos/%s/releases?per_page=20" % REPO, delai))
    for r in data:
        if r.get("draft") or r.get("prerelease") or not r.get("tag_name", "").startswith(PREFIXE):
            continue
        for a in r.get("assets", []):
            if a.get("name") == ASSET:
                return r["tag_name"], a["browser_download_url"]
    return None


def _installer(tag, url, log):
    base = dossier()
    tmp = tempfile.mkdtemp(prefix="curiosity-", dir=base)
    try:
        zp = os.path.join(tmp, ASSET)
        log("Curiosity : téléchargement des pièces %s…" % tag)
        _fichier(url, zp)
        with zipfile.ZipFile(zp) as z:
            if z.testzip() is not None or "catalogue.json" not in z.namelist():
                raise ValueError("archive incomplète")
            z.extractall(os.path.join(tmp, "x"))
        dest = os.path.join(base, "pieces", tag)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        if not os.path.isdir(os.path.dirname(dest)):
            os.makedirs(os.path.dirname(dest))
        os.rename(os.path.join(tmp, "x"), dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return dest


def _nettoyer(garder):
    """Retire les pièces des versions précédentes. La bibliothèque complète (versions/) n'est jamais touchée."""
    vdir = os.path.join(dossier(), "pieces")
    for d in os.listdir(vdir) if os.path.isdir(vdir) else []:
        if d != garder:
            shutil.rmtree(os.path.join(vdir, d), ignore_errors=True)


def complete():
    """Dossier de la bibliothèque complète laissée par une version précédente, ou None."""
    vdir = os.path.join(dossier(), "versions")
    cur = etat().get("version")
    noms = sorted(os.listdir(vdir), reverse=True) if os.path.isdir(vdir) else []
    for n in ([cur] if cur in noms else []) + noms:
        if n.startswith(COMPLETE) and os.path.isdir(os.path.join(vdir, n, "hsf")):
            return os.path.join(vdir, n)
    return None


def installe():
    """Dossier utilisable tel quel, sans réseau : bibliothèque complète, sinon pièces ; None si rien n'est là."""
    d = complete()
    if d:
        return d
    cur = etat().get("pieces")
    d = os.path.join(dossier(), "pieces", cur) if cur else None
    return d if d and os.path.isdir(d) else None


def synchroniser(forcer=False, log=print):
    """Met à jour les pièces si besoin ; renvoie le dossier à lire (ou None)."""
    if complete():
        return complete()
    e = etat()
    cur_dir = installe()
    cur = e.get("pieces") if cur_dir else None
    if cur and not forcer and time.time() - e.get("pieces_verifie", 0) < INTERVALLE:
        return cur_dir
    try:
        rel = derniere_release(DELAI_COURT if cur and not forcer else DELAI)
        e["pieces_verifie"] = time.time()
        if not rel:
            log("Curiosity : aucune archive de pièces trouvée sur github.com/%s." % REPO)
        elif rel[0] != cur:
            cur_dir = _installer(rel[0], rel[1], log)
            cur = e["pieces"] = rel[0]
            _nettoyer(cur)
            log("Curiosity : pièces à jour (%s)." % cur)
        _sauver(e)
    except Exception as ex:  # hors ligne, GitHub indisponible… on garde l'existant
        log("Curiosity : mise à jour des pièces impossible (%s)%s." % (
            ex, ", version %s conservée" % cur if cur else ""))
        if cur:      # hors ligne : ne pas réessayer (et attendre) à chaque pose, mais dans une heure
            e["pieces_verifie"] = time.time()
            try:
                _sauver(e)
            except (OSError, IOError):
                pass
    return cur_dir


def racines(version_dir):
    """Dossiers HSF d'une version téléchargée, dans l'ordre de recherche des macros."""
    import glob
    return (sorted(glob.glob(os.path.join(version_dir, "hsf", "*")))
            + sorted(glob.glob(os.path.join(version_dir, "editeurs", "*", "hsf"))))


if __name__ == "__main__":
    d = synchroniser(forcer="--forcer" in sys.argv)
    print(d, etat())
