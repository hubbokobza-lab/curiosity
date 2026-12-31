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
    pieces.update(import_module("gdl_luminaires").fiches())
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


RIVAGE = ("MOBILIER2:rivage_20x50", "MOBILIER2:rivage_22", "MOBILIER2:rivage_29")


def rivage(cat, liste):
    """Défauts des trois lampes Rivage : l'éditeur les veut toujours au catalogue, elles en étaient sorties sans bruit en 0.5.0."""
    import gdl_matieres as mt
    import gdl_mobilier_luminaires as lu
    out, par = [], dict((e["choix"], e) for e in liste)
    for c in RIVAGE:
        e, p = par.get(c), lu.PIECES.get(c.partition(":")[2])
        if e is None or p is None:
            out.append("%s : absente du catalogue" % c)
            continue
        if not os.path.exists(e["image"]):
            out.append("%s : sans vignette" % c)
        if not (e["nom"].startswith("Rivage") and e["dims"] and "Boîte à Part" in e["phrase"]):
            out.append("%s : fiche incomplète" % c)
        if not e["selection"] or e["section"] != u"Appliques" or cat.CONTACT not in p["meta"]["comment"] or "Boîte à Part" not in p["meta"]["author"]:
            out.append("%s : sans la mention ou l'adresse de Boîte à Part" % c)
        if not os.path.exists(os.path.join(mt.IMAGES, mt.TEXTURES[lu.RIVAGE[c.rpartition("_")[2]][2]][0])):
            out.append("%s : sans l'image de son terrazzo" % c)
    if sorted(e["choix"] for e in cat.trouvees(liste, "Rivage")) != sorted(RIVAGE):
        out.append("la recherche « Rivage » ne donne pas les trois lampes, et elles seules")
    if sorted([e["choix"] for e in liste if e["categorie"] == u"Luminaires"][:3]) != sorted(RIVAGE):
        out.append("les lampes Rivage ne sont pas en tête des luminaires")
    return out


def luminaires(cat, liste):
    """Chaque luminaire a son usage, chaque usage au moins une pièce ; un autre format ne compte pas pour une pièce de plus."""
    import gdl_luminaires as gl
    import gdl_mobilier_pieces as mp
    out = ["%s : luminaire sans usage dans gdl_luminaires" % c for c, p in sorted(mp.PIECES.items()) if p["famille"] == "Luminaires" and c not in gl.USAGE]
    out += ["%s : usage donné à une pièce qui n'existe plus" % c for c in sorted(gl.USAGE) if c not in mp.PIECES]
    for c, f, _u, _n in gl.AUTRES:
        q = [p for p in mp.PIECES[c]["params"] if p[0] == "format"]
        if not q or f not in [o[0] for o in q[0][6]] or f == q[0][3]:
            out.append("%s|%s : format inconnu, ou celui de départ" % (c, f))
        s = gl.spec(gl.PREFIX + c + "|" + f)
        if s is None or s["id"] != gl.PREFIX + c:
            out.append("%s|%s : ne donne pas la fiche de la pièce" % (c, f))
        if gl.choix_pose(gl.PREFIX + c, {"format": f}) != gl.PREFIX + c + "|" + f:
            out.append("%s|%s : non reconnu une fois posé" % (c, f))
    rub = [t for t, _e in cat.grille(liste, gl.CATEGORIE)]
    if rub != list(gl.USAGES) + [cat.ENSEMBLES]:
        out.append("rubriques des luminaires : %s" % rub)
    if [e for e in liste if e["categorie"] in cat.MEUBLES and gl.est_luminaire(e["choix"])]:
        out.append("un luminaire est encore rangé avec les meubles")
    gauche = [c for _t, cs in cat.colonnes(liste) for c, _n in cs]
    attendu = [gl.CATEGORIE] + [gl.CATEGORIE + cat.SOUS + r for r in list(gl.USAGES) + [cat.ENSEMBLES]]
    i = gauche.index(gl.CATEGORIE)
    if gauche[i:i + len(attendu)] != attendu:
        out.append("types de luminaires à gauche : %s" % gauche[i:i + len(attendu)])
    for ligne_, k in [x for _t, cs in cat.colonnes(liste) for x in cs if cat.SOUS in x[0]]:
        if sum(len(es) for _t, es in cat.grille(liste, ligne_)) != k or cat.libelle(ligne_)[0] not in list(gl.USAGES) + [u"Dispositions"]:
            out.append("sous-catégorie %s : compte ou libellé" % ligne_)
    n = len([e for e in liste if e["selection"] and not e.get("format")])
    if n != len(mp.PIECES) or dict(c for _t, cs in cat.colonnes(liste) for c in cs)[cat.SELECTION] != n:
        out.append("sélection de Boîte à Part : %d pièces comptées, %d au catalogue" % (n, len(mp.PIECES)))
    for v in ("luminaires", "luminaires_ligne", "luminaires_grappe", "appliques"):
        if not [e for e in liste if e["choix"] == "EMPRISE:" + v and e["categorie"] == gl.CATEGORIE]:
            out.append("disposition %s : pas avec les luminaires" % v)
    return out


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
    for c in connues:                     # une disposition vient après les objets seuls (avant, pour la végétation), jamais dans une catégorie à elle
        titres = [t for t, _e in cat.grille(liste, c)]
        if cat.ENSEMBLES in titres and (len(titres) < 2 or titres[0 if c == u"Végétation" else -1] != cat.ENSEMBLES):
            fautes.append("%s : les dispositions ne sont pas à la fin" % c)
    voulues = set(os.path.basename(e["image"]) for e in liste)
    fautes += ["%s : vignette sans entrée" % f for f in sorted(os.listdir(cat.VIGNETTES)) if f not in voulues]
    for c in connues:                     # une catégorie ne cache jamais un sous-menu à un seul enfant
        if c not in (cat.SELECTION,) and any(t and len(cat.grille(liste, c)) == 1 and t != cat.MENTION for t, _e in cat.grille(liste, c)):
            fautes.append("%s : rubrique unique titrée" % c)
    fautes += rivage(cat, liste) + luminaires(cat, liste)
    for f in fautes:
        print(f)
    if fautes:
        sys.exit("%d défaut(s) dans le sélecteur." % len(fautes))
    print("Sélecteur : %d entrées, %d catégories, toutes avec leur vignette." % (len(liste), len(cat.colonnes(liste)) and
                                                                                 sum(len(cs) for _t, cs in cat.colonnes(liste)) - 1))
