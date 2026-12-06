# -*- coding: utf-8 -*-
"""Synchronisation des objets avec la dernière Release GitHub (tools/release.py).

Au plus une vérification par heure (CuriosityMiseAJour pour vérifier tout de suite). Hors ligne ou en cas d'erreur, la version déjà
téléchargée reste utilisée. Les objets sont rangés dans :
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
PREFIXE = "objets-"
ASSET = "objets.zip"
INTERVALLE = 3600  # 1 h : l'API GitHub sans jeton autorise 60 requêtes par heure et par adresse IP


def dossier():
    d = next((os.environ[v] for v in ("CURIOSITY_DATA", "RHINOTHEQUE_DATA", "GDL_RHINO_DATA") if os.environ.get(v)), None)
    if not d:
        if sys.platform == "darwin":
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


def _get(url, timeout=10):
    req = Request(url, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"})
    return urlopen(req, timeout=timeout)


def _texte(url):
    if IRONPYTHON:
        import System
        System.Net.ServicePointManager.SecurityProtocol = System.Net.SecurityProtocolType.Tls12
        wc = System.Net.WebClient()
        wc.Headers.Add("User-Agent", AGENT)
        wc.Encoding = System.Text.Encoding.UTF8
        return wc.DownloadString(url)
    return _get(url).read().decode("utf-8")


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


def derniere_release():
    """(tag, url du zip) de la Release d'objets la plus récente, ou None."""
    data = json.loads(_texte("https://api.github.com/repos/%s/releases?per_page=20" % REPO))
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
        log("Curiosity : téléchargement des objets %s…" % tag)
        _fichier(url, zp)
        with zipfile.ZipFile(zp) as z:
            if z.testzip() is not None or "catalogue.json" not in z.namelist():
                raise ValueError("archive incomplète")
            z.extractall(os.path.join(tmp, "x"))
        dest = os.path.join(base, "versions", tag)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        if not os.path.isdir(os.path.dirname(dest)):
            os.makedirs(os.path.dirname(dest))
        os.rename(os.path.join(tmp, "x"), dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return dest


def _nettoyer(garder):
    vdir = os.path.join(dossier(), "versions")
    for d in os.listdir(vdir) if os.path.isdir(vdir) else []:
        if d != garder:
            shutil.rmtree(os.path.join(vdir, d), ignore_errors=True)


def synchroniser(forcer=False, log=print):
    """Met à jour si besoin ; renvoie le dossier de la version installée (ou None)."""
    e = etat()
    cur = e.get("version")
    cur_dir = os.path.join(dossier(), "versions", cur) if cur else None
    if cur_dir and not os.path.isdir(cur_dir):
        cur, cur_dir = None, None
    if cur and not forcer and time.time() - e.get("verifie", 0) < INTERVALLE:
        return cur_dir
    try:
        rel = derniere_release()
        e["verifie"] = time.time()
        if not rel:
            log("Curiosity : aucune Release d'objets trouvée sur github.com/%s." % REPO)
        elif rel[0] != cur:
            cur_dir = _installer(rel[0], rel[1], log)
            cur = e["version"] = rel[0]
            _nettoyer(cur)
            log("Curiosity : objets à jour (%s)." % cur)
        _sauver(e)
    except Exception as ex:  # hors ligne, GitHub indisponible… on garde l'existant
        log("Curiosity : mise à jour des objets impossible (%s)%s." % (
            ex, ", version %s conservée" % cur if cur else ""))
    return cur_dir


def racines(version_dir):
    """Dossiers HSF d'une version téléchargée, dans l'ordre de recherche des macros."""
    import glob
    return (sorted(glob.glob(os.path.join(version_dir, "hsf", "*")))
            + sorted(glob.glob(os.path.join(version_dir, "editeurs", "*", "hsf"))))


if __name__ == "__main__":
    d = synchroniser(forcer="--forcer" in sys.argv)
    print(d, etat())
