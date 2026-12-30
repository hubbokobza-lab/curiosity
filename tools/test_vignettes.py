# -*- coding: utf-8 -*-
"""Chaque entrée du sélecteur a sa vignette, sa phrase, sa façon de poser et sa catégorie ; aucune vignette ne traîne.
Sans Rhino : ses modules sont remplacés par des doublures, seules les listes familles() sont lues. La liste des générateurs
est celle de rhino/gdl.py : un générateur ajouté là est contrôlé ici.
Refaire une vignette : tools/rhino_vignettes.py.  Lancer : python3 -B tools/test_vignettes.py"""
import importlib.abc
import importlib.machinery
import os
import re
import struct
import sys

sys.dont_write_bytecode = True
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RHINO = os.path.join(RACINE, "rhino")
COTE = 512


class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Doublure

    def __getitem__(cls, k):
        return Doublure

    def __iter__(cls):
        return iter(())

    def __or__(cls, o):
        return Doublure
    __ror__ = __and__ = __add__ = __mul__ = __or__


class Doublure(metaclass=_Meta):
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Doublure

    def __call__(self, *a, **k):
        return Doublure()


class Remplacant(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    NOMS = ("Rhino", "Eto", "System", "clr", "scriptcontext", "rhinoscriptsyntax", "Grasshopper")

    def find_spec(self, nom, chemin=None, cible=None):
        if nom.split(".")[0] in self.NOMS:
            return importlib.machinery.ModuleSpec(nom, self, is_package=True)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        module.__getattr__ = lambda n: {} if n == "sticky" else _attribut(n)


def _attribut(n):
    if n.startswith("__"):
        raise AttributeError(n)
    return Doublure


def entrees():
    """Les fiches du sélecteur, assemblées comme dans rhino/gdl.py."""
    sys.meta_path.insert(0, Remplacant())
    sys.path[:0] = [RHINO, RACINE]
    from importlib import import_module
    import gdl_catalogue as cat
    with open(os.path.join(RHINO, "gdl.py"), encoding="utf-8") as f:
        source = f.read()
    corps = source[source.index("def _familles("):]
    noms = re.findall(r"gdl_\w+", re.search(r"for \w+ in \(([^)]*)\)", corps[:corps.index("\ndef ")]).group(1))
    assert len(noms) > 5, "liste des générateurs introuvable dans rhino/gdl.py"
    fams = {"Escaliers": {"Escalier": [(l, "MAIN:GDL_Escalier|%s" % v if v else "MAIN:GDL_Escalier", None)
                                       for l, v in import_module("escalier").SPEC["variantes"]]}}
    for n in noms:
        for c, f in import_module(n).familles().items():
            fams.setdefault(c, {}).update(f)
    pieces = dict((m.PREFIX + c, p) for m in (import_module("gdl_mobilier"), import_module("gdl_mobilier_pieces"))
                  for c, p in m.PIECES.items())
    return cat, cat.entrees(fams, pieces)


def taille(chemin):
    """(largeur, hauteur) d'un JPEG, lue dans son en-tête."""
    with open(chemin, "rb") as f:
        d = f.read()
    i = 2
    while d[:2] == b"\xff\xd8" and i < len(d) - 9:
        marque, n = d[i + 1], struct.unpack(">H", d[i + 2:i + 4])[0]
        if marque in (0xC0, 0xC1, 0xC2):
            h, l = struct.unpack(">HH", d[i + 5:i + 9])
            return l, h
        i += 2 + n
    return None


if __name__ == "__main__":
    cat, liste = entrees()
    fautes, connues = [], set(c for _t, cs in cat.RANGEMENT for c in cs)
    noms = {}
    for e in liste:
        if not os.path.exists(e["image"]):
            fautes.append("%s : pas de vignette (%s)" % (e["choix"], os.path.basename(e["image"])))
        elif taille(e["image"]) != (COTE, COTE):
            fautes.append("%s : vignette de %s, attendu %d x %d" % (e["choix"], taille(e["image"]), COTE, COTE))
        for champ in ("nom", "phrase", "pose"):
            if not e[champ]:
                fautes.append("%s : fiche sans %s" % (e["choix"], champ))
        if e["categorie"] not in connues:
            fautes.append("%s : catégorie « %s » absente de gdl_catalogue.RANGEMENT" % (e["choix"], e["categorie"]))
        double = noms.setdefault((e["categorie"], e["nom"]), e["choix"])
        if double != e["choix"]:
            fautes.append("%s et %s : même nom « %s »" % (double, e["choix"], e["nom"]))
    for c in connues:                     # une disposition vient après les objets seuls, jamais dans une catégorie à elle
        titres = [t for t, _e in cat.grille(liste, c)]
        if cat.ENSEMBLES in titres and (len(titres) < 2 or titres[-1] != cat.ENSEMBLES):
            fautes.append("%s : les dispositions ne sont pas à la fin" % c)
    voulues = set(os.path.basename(e["image"]) for e in liste)
    fautes += ["%s : vignette sans entrée" % f for f in sorted(os.listdir(cat.VIGNETTES)) if f not in voulues]
    for c in connues:                     # une catégorie ne cache jamais un sous-menu à un seul enfant
        if c not in (cat.SELECTION,) and any(t and len(cat.grille(liste, c)) == 1 and t != cat.MENTION for t, _e in cat.grille(liste, c)):
            fautes.append("%s : rubrique unique titrée" % c)
    lum = [e["choix"] for e in liste if e["categorie"] == u"Luminaires"][:3]
    if sorted(lum) != ["MOBILIER2:rivage_20x50", "MOBILIER2:rivage_22", "MOBILIER2:rivage_29"]:
        fautes.append("Luminaires : les trois lampes Rivage ne sont pas en tête (%s)" % ", ".join(lum))
    for f in fautes:
        print(f)
    if fautes:
        sys.exit("%d défaut(s) dans le sélecteur." % len(fautes))
    print("Sélecteur : %d entrées, %d catégories, toutes avec leur vignette." % (len(liste), len(cat.colonnes(liste)) and
                                                                                 sum(len(cs) for _t, cs in cat.colonnes(liste)) - 1))
