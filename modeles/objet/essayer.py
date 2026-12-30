#! python 3
# -*- coding: utf-8 -*-
# D'après le modèle d'objet Curiosity de Bouchaud Architectes. Mention à garder.
# Fichier à copier et adapter pour ses propres objets, à partager sans les vendre ; le reste de Curiosity ne se copie pas (LICENCE.md).
"""Essaie dans Rhino les objets de ce dossier, sans toucher au plugin ni au dépôt :

    _-RunPythonScript "<ce dossier>/essayer.py"

Un objet de ce dossier est sélectionné : ses options se rouvrent. Sinon l'objet choisi est posé, sur la courbe sélectionnée s'il
part d'une courbe. Le moteur vient du dépôt qui contient ce dossier, à défaut du plugin Curiosity installé (0.5.2 au moins).
Rien n'est à changer ici : tous les gdl_*.py du dossier sont pris."""
from __future__ import division, print_function, absolute_import
import glob
import importlib
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))


def moteur():
    """Dossier « rhino » de Curiosity : celui du dépôt, sinon celui du dernier paquet installé."""
    d = ICI
    for _i in range(4):
        d = os.path.dirname(d)
        if os.path.exists(os.path.join(d, "rhino", "gdl_core.py")):
            return os.path.join(d, "rhino")
    trouves = []
    for base in ("~/Library/Application Support/McNeel/Rhinoceros", "~/AppData/Roaming/McNeel/Rhinoceros"):
        trouves += glob.glob(os.path.join(os.path.expanduser(base), "packages", "*", "curiosity", "*", "python", "rhino", "gdl_core.py"))
    if not trouves:
        raise RuntimeError("Curiosity introuvable : installer le paquet, ou garder ce dossier dans le dépôt.")
    return os.path.dirname(max(trouves, key=os.path.getmtime))


def charger():
    """Met le moteur et ce dossier en tête des chemins, et relit tout : une modification est prise en compte sans relancer Rhino."""
    code = moteur()
    for p in (code, os.path.dirname(code), ICI):
        while p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)
    noms = set(f[:-3] for d in (code, ICI) for f in os.listdir(d) if f.endswith(".py")) | set(["gdl"])
    for n in [n for n in sys.modules if n.split(".")[0] in noms]:
        del sys.modules[n]
    import gdl_document
    gdl_document.actif()                # Mac : le document de la fenêtre active, avant tout autre module
    return [importlib.import_module(f[:-3]) for f in sorted(os.listdir(ICI)) if f.startswith("gdl_") and f.endswith(".py")]


def rouvrir(m, oid, ident):
    """Options de l'objet posé."""
    import gdl_core as core
    if hasattr(m, "modifier"):
        return m.modifier(oid)
    return core.edit_object(m.spec(ident[len(m.PREFIX):]), oid)


def poser(modules):
    """Demande quel objet poser s'il y en a plusieurs, puis le pose."""
    import rhinoscriptsyntax as rs
    import gdl_core as core
    choix = [(e[0], e[1], m) for m in modules for fams in m.familles().values() for es in fams.values() for e in es]
    nom = choix[0][0] if len(choix) == 1 else rs.ListBox([c[0] for c in choix], u"Objet à poser", "Curiosity")
    trouve = [c for c in choix if c[0] == nom]
    if not trouve:
        return None
    _nom, c, m = trouve[0]
    s = m.spec(c[len(m.PREFIX):])
    return s["creer"](s) if "creer" in s else core.create_object(s)


def main():
    modules = charger()
    import rhinoscriptsyntax as rs
    import scriptcontext as sc
    import gdl_core as core
    pas = sc.doc.BeginUndoRecord("Curiosity")       # un seul Ctrl+Z pour toute la pose
    try:
        for oid in rs.SelectedObjects() or []:
            ident = rs.GetUserText(oid, core.USER_ID) or ""
            for m in modules:
                if ident == m.ID or ident.startswith(m.PREFIX):
                    return rouvrir(m, oid, ident)
        return poser(modules)
    finally:
        if pas:
            sc.doc.EndUndoRecord(pas)


if __name__ == "__main__":
    main()
