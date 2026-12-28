# -*- coding: utf-8 -*-
"""Bibliothèque FRA-SUI : copie de travail sur le poste (sans Rhino).

Lue directement sur le serveur, la bibliothèque bloque Rhino près d'une minute (un temps d'accès par petit
fichier). Au premier usage, les fichiers utiles des menuiseries sont donc copiés dans le dossier de données de
Curiosity, sur ce poste seulement ; la copie est refaite si la bibliothèque d'origine change de place ou de date."""
from __future__ import division, print_function, absolute_import
import io, json, os, shutil, threading
from gdl.library import IRONPYTHON, Library, lire_texte, norm

COPIE = "menuiseries_copie"          # sans « FRA-SUI » : dossiers() ne doit pas la prendre pour l'originale
UTILES = ("paramlist.xml", "libpartdocs.xml")
INUTILES = ("ui.gdl",)               # interface d'Archicad, jamais lue ici
FILS = 12


def _dossier_menuiseries(source):
    for d in sorted(os.listdir(source)):
        if norm(d) == "menuiseries 27":
            return os.path.join(source, d)
    return source


def _signature(source):
    """Dates du dossier et de ses sous-dossiers directs : quelques accès, même sur le serveur."""
    base = _dossier_menuiseries(source)
    dates = [int(os.path.getmtime(base))]
    dates += [int(os.path.getmtime(os.path.join(base, d))) for d in sorted(os.listdir(base))]
    return {"source": u"%s" % source, "dates": dates}


def _copier(src, dst):
    with io.open(src, "rb") as f:
        contenu = f.read()
    with io.open(dst, "wb") as f:
        f.write(contenu)


def _copier_tout(source, dest):
    """Copie scripts et paramètres, sur plusieurs fils : l'attente vient du serveur, pas du calcul."""
    base = _dossier_menuiseries(source)
    taches, erreurs = [], []

    def objet(dp):
        noms = os.listdir(dp) if os.path.isdir(dp) else []
        cible = os.path.join(dest, "Menuiseries 27", os.path.relpath(dp, base))
        if "scripts" not in noms:
            if noms:
                os.makedirs(cible)       # avant ses sous-dossiers : deux fils ne le créent pas à la fois
            for n in noms:
                if "." not in n:
                    taches.append((objet, os.path.join(dp, n)))
            return
        os.makedirs(os.path.join(cible, "scripts"))
        for f in os.listdir(os.path.join(dp, "scripts")):
            if f not in INUTILES:
                _copier(os.path.join(dp, "scripts", f), os.path.join(cible, "scripts", f))
        for f in UTILES:
            if f in noms:
                _copier(os.path.join(dp, f), os.path.join(cible, f))

    def fil():
        while True:
            try:
                f, arg = taches.pop()
            except IndexError:
                return
            try:
                f(arg)
            except Exception as ex:
                erreurs.append(ex)

    os.makedirs(os.path.join(dest, "Menuiseries 27"))
    taches.extend((objet, os.path.join(base, d)) for d in os.listdir(base))
    while taches:                        # un second tour si des sous-dossiers arrivent après la fin des fils
        fils = [threading.Thread(target=fil) for _ in range(FILS)]
        for t in fils:
            t.start()
        for t in fils:
            t.join()
    if erreurs:
        raise IOError("copie incomplète : %s" % erreurs[0])


def _complete(lib, objets):
    return all(lib.find(n) is not None and os.path.isdir(lib.find(n).path) for n in objets)


def ouvrir(source, donnees, objets, dire=None):
    """Library lue dans la copie locale (faite ou refaite au besoin), sinon dans `source`.
    None si les objets demandés n'y sont pas."""
    copie = os.path.join(donnees, COPIE)
    fiche = os.path.join(copie, "source.json")
    try:
        sig = _signature(source)
        try:
            a_jour = json.loads(lire_texte(fiche)) == sig
        except Exception:
            a_jour = False
        if not a_jour:
            if dire:
                dire()
            tmp = copie + ".tmp"
            for d in (tmp, copie):       # nos deux dossiers seulement
                if os.path.isdir(d):
                    shutil.rmtree(d)
            _copier_tout(source, tmp)
            with io.open(os.path.join(tmp, "source.json"), "wb") as f:
                f.write((u"" + json.dumps(sig, ensure_ascii=not IRONPYTHON)).encode("utf-8"))
            os.rename(tmp, copie)
        lib = Library([copie])
        if _complete(lib, objets):
            return lib
    except (IOError, OSError):           # disque plein, droits : on lit l'original, plus lentement
        pass
    lib = Library([source])
    return lib if _complete(lib, objets) else None
