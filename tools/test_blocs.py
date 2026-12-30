# -*- coding: utf-8 -*-
"""Blocs effacés par Curiosity, sans Rhino : jamais celui de l'utilisateur, même s'il ne sert plus nulle part ; ceux de Curiosity
seulement quand plus rien ne les emploie. Une petite doublure de document compte les définitions.
Lancer : python3 -B tools/test_blocs.py"""
from __future__ import print_function
import glob
import io
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_mur_rideau_pieces as TM      # noqa : pose la doublure de Rhino

import gdl_core as core
MR = TM.MR
essais, fautes = [0], []


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)


class Def(object):
    def __init__(self, i, nom):
        self.Index, self.Name, self.IsDeleted, self.poses, self.contenu = i, nom, False, 0, False

    def InUse(self, ou):
        return self.poses > 0 if ou in (0, 1) else self.contenu


class Defs(list):
    def Delete(self, i, _references, _silence):
        self[i].IsDeleted = True
        return True


class Attributs(dict):
    GetUserString = dict.get


class Instance(object):
    def __init__(self, d, **textes):
        self.InstanceDefinition, self.Attributes = d, Attributs((k.replace("_", " "), v) for k, v in textes.items())
        d.poses += 1


class Doc(object):
    def __init__(self, noms):
        self.InstanceDefinitions, self.objets, self.Objects = Defs(Def(i, n) for i, n in enumerate(noms)), [], self

    def Delete(self, o, _silence, _masques=False):
        self.objets.remove(o)
        o.InstanceDefinition.poses -= 1

    def GetObjectList(self, _reglages):
        return list(self.objets)

    def restants(self):
        return [d.Name for d in self.InstanceDefinitions if not d.IsDeleted]


MR.rdo.InstanceObject = Instance
VITRE = u"LIB:Panneau MR 27"
NOMS = [u"Cassette d'Hubert", u"Mur-rideau panneau", VITRE + "_0123456789", VITRE + "_abcdef0123", u"Plan_2026123012", VITRE + "_00000000ff"]
doc = Doc(NOMS)
D = doc.InstanceDefinitions
for i in range(6):
    o = Instance(D[i])
    if i in (2, 3, 5):
        o.Attributes[core.USER_ID] = VITRE
    o.Attributes[MR.MR_ID] = "mur"
    doc.objets.append(o)
D[3].poses += 1            # le même composant sert dans un autre mur
D[5].contenu = True        # ou dans un bloc de l'utilisateur
MR.supprimer(doc, "mur")
verifie(not doc.objets, "les pièces du mur sont retirées")
verifie(doc.restants() == [n for i, n in enumerate(NOMS) if i != 2], "mur-rideau : blocs restants %s" % doc.restants())

for nom, ident, attendu in (
        ("GARDE-CORPS_0123456789", "GARDE-CORPS", True), ("BANQUETTE 0a1b2c3d", "BANQUETTE", True), ("GDL_Escalier 0a1b2c3d", "GDL_Escalier", True),
        (u"Curiosity élément Lisse 27 0123456789", None, True), (u"Curiosity végétation buis fin 1 0123456789", None, True),
        ("Curiosity Pied fuseau 0123456789", None, True), (u"Curiosity - Fauteuil", "MESH:x", True), ("CUISINE 0a1b2c3d m|0", "CUISINE_PIECE", True),
        ("Chaise", "MOBILIER:chaise", False), ("Chaise 20261230", None, False), ("Plan_2026123012", None, False), ("CUISINE", "CUISINE_PIECE", False),
        ("Mon garde-corps", "GARDE-CORPS", False), ("GARDE-CORPS", "GARDE-CORPS", False), ("GARDE-CORPS_0123456789 copie", "GARDE-CORPS", False),
        ("Garde-corps poteau", "GARDE-CORPS", False), ("Curiosity", None, False), ("", None, False), (None, None, False)):
    verifie(core.bloc_de_curiosity(nom, ident) == attendu, "« %s » : de Curiosity ? attendu %s" % (nom, attendu))
verifie(core.bloc_de_curiosity(core._def_name("PIEDS", {"a": 1}, "3"), "PIEDS"), "nom fabriqué par _def_name")
verifie(not core.effacer_bloc(doc, None), "bloc absent")

# un seul endroit efface des définitions
for f in sorted(glob.glob(os.path.join(TM.TV.RACINE, "rhino", "*.py"))):
    n = len(re.findall(r"InstanceDefinitions\.(?:Delete|Purge|Compact)|rs\.(?:DeleteBlock|PurgeBlock)", io.open(f, encoding="utf-8").read()))
    verifie(n == (1 if f.endswith("gdl_core.py") else 0), "%s efface des blocs sans passer par gdl_core.effacer_bloc" % os.path.basename(f))
print("Blocs : %d essais, %d faute(s)" % (essais[0], len(fautes)))
for f in fautes:
    print("  " + f)
sys.exit(1 if fautes else 0)
