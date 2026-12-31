# -*- coding: utf-8 -*-
"""Mise à jour depuis les blocs du dessin (gdl_bloc_source) branchée sur le garde-corps, la moulure et le mur-rideau, sans Rhino.
Une doublure de document garde définitions, objets et textes ; l'empreinte d'un bloc y est son « contenu », la géométrie n'est
pas construite. Contrôle : bloc retouché, rien changé, bloc disparu, objet déjà posé, mur compté une fois, blocs effacés ou gardés.
Lancer : python3 -B tools/test_blocs_generateurs.py"""
from __future__ import print_function
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_mur_rideau_pieces as TM      # noqa : pose la doublure de Rhino

import gdl_core as core
import gdl_bloc_source as BS
import gdl_garde_corps as GDC
import gdl_moulure as MO
import gdl_garde_corps_courbe as GCC
MR = TM.MR
essais, fautes = [0], []


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)


class Xf(object):
    IsIdentity = True

    def TryGetInverse(self):
        return True, self

    def __mul__(self, _o):
        return self


class Attributs(dict):
    GetUserString = dict.get

    def SetUserString(self, cle, val):
        if val is None:
            self.pop(cle, None)
        else:
            self[cle] = val

    def Duplicate(self):
        return Attributs(self)


class Def(object):
    def __init__(self, doc, i, nom, contenu="", enfants=()):
        self.doc, self.Index, self.Id, self.Name, self.contenu, self.enfants = doc, i, i, nom, contenu, list(enfants)
        self.IsDeleted = self.IsReference = False

    def GetObjects(self):
        return [Instance(e, {}) for e in self.enfants]

    def InUse(self, ou):
        if ou == 2:
            return any(self in d.enfants for d in self.doc.InstanceDefinitions if not d.IsDeleted)
        return any(getattr(o, "InstanceDefinition", None) is self for o in self.doc.objets)


class Defs(list):
    def Find(self, nom):
        return next((d for d in self if d.Name == nom and not d.IsDeleted), None)

    def Delete(self, i, _references, _silence):
        self[i].IsDeleted = True
        return True


class Piece(object):
    """Un objet du dessin qui n'est pas un bloc (panneau cintré du mur)."""
    n = 0

    def __init__(self, textes):
        Piece.n += 1
        self.Id, self.Attributes, self.IsDeleted = "id%d" % Piece.n, Attributs(textes), False


class Instance(Piece):
    InstanceXform = Xf()

    def __init__(self, d, textes):
        Piece.__init__(self, textes)
        self.InstanceDefinition = d


class Doc(object):
    class Views(object):
        Redraw = staticmethod(lambda: None)

    def __init__(self):
        self.InstanceDefinitions, self.objets, self.Objects, self.faits = Defs(), [], self, []

    def bloc(self, nom, contenu="", enfants=()):
        self.InstanceDefinitions.append(Def(self, len(self.InstanceDefinitions), nom, contenu, enfants))
        return self.InstanceDefinitions[-1]

    def __iter__(self):
        return iter(list(self.objets))

    def GetObjectList(self, _reglages):
        return list(self.objets)

    def FindId(self, i):
        return next((o for o in self.objets if o.Id == i), None)

    def ReplaceInstanceObject(self, i, idx):
        self.FindId(i).InstanceDefinition = self.InstanceDefinitions[idx]
        return True

    def ModifyAttributes(self, i, attr, _silence):
        self.FindId(i).Attributes = attr
        return True

    def Delete(self, o, _silence, masques=False):
        if getattr(o, "masque", False) and not masques:
            return False
        self.objets.remove(o)
        return True

    def noms(self):
        return [d.Name for d in self.InstanceDefinitions if not d.IsDeleted]


MR.rdo.InstanceObject = core.rdo.InstanceObject = Instance
BS._elements = lambda doc, d, xf=None, pile=(): [("Brep", [0, 0, 0, 1, 1, 1], (0, 0, 0), d.contenu)]


def ensure(doc, spec, values):
    """ensure_definition de gdl_core, le vrai pour le nom ; à la place de la géométrie, une copie cintrée par bloc source."""
    avant = core.geometries
    core.geometries = lambda *_a: doc.faits.append(1) or ([], [])
    doc.InstanceDefinitions.Add = lambda nom, *_a: doc.bloc(nom, enfants=[
        doc.bloc(u"%s%s cintré %010x" % (GCC.R.PREFIXE_DEF, BS.nom_de(s), abs(hash(BS.empreinte(doc, s))) % 16 ** 10))
        for s in spec["blocs_sources"](values).values()]).Index
    try:
        return vrai(doc, spec, values)
    finally:
        core.geometries = avant


vrai, core.ensure_definition = core.ensure_definition, ensure


def posee(doc, mod, values):
    sp = mod.spec()
    idx, _n = core.ensure_definition(doc, sp, values)
    a = Attributs()
    core._tag(a, sp, values)
    doc.objets.append(Instance(doc.InstanceDefinitions[idx], a))
    return doc.objets[-1]


for mod, cle, vals, genre in ((GDC, "panneau_src", {"nb_lisses": 0, "courbe": [[0, 0, 0], [3, 0, 0]]}, u"refait depuis"),
                              (GDC, "poteau", {"nb_lisses": 0}, u"refait depuis"),
                              (MO, "motif_angle", {"forme": "corniche_doucine"}, u"refaite depuis"),
                              (MO, "element", {"forme": MO.ELEMENT}, u"refaite depuis")):
    core.sc.doc = doc = Doc()
    quoi = "%s, %s" % (mod.ID, cle)
    source = doc.bloc(u"Élément d'Hubert", "a")
    v = dict(vals, **{cle: u"bloc:Élément d'Hubert"})
    o = posee(doc, mod, v)
    ancien, i = o.InstanceDefinition, o.Id
    verifie(BS.lu(o.Attributes.get(BS.CLE)) != {}, quoi + " : relevé écrit à la pose")
    r = BS.mettre_a_jour(doc, bavard=False)
    verifie(r["a_jour"] == 1 and not r["refaits"] and u"rien n'a changé" in r["phrase"], quoi + " : rien n'a changé, " + r["phrase"])
    source.contenu = "b"
    n = len(doc.faits)
    r = BS.mettre_a_jour(doc, [i], bavard=False)
    verifie(r["refaits"] == [i] and len(doc.faits) == n + 1 and genre in r["phrase"], quoi + " : refait, même identifiant : %s" % r)
    verifie(o.InstanceDefinition is not ancien and ancien.IsDeleted, quoi + " : nouvelle définition, ancienne retirée")
    verifie(len([x for x in doc.noms() if u" cintré " in x]) == 1, quoi + " : ancienne copie cintrée retirée, %s" % doc.noms())
    verifie(not source.IsDeleted and json.loads(o.Attributes[core.USER_PARAMS]) == v, quoi + " : bloc et réglages gardés")
    verifie(BS.mettre_a_jour(doc, bavard=False)["a_jour"] == 1, quoi + " : à jour après la mise à jour")
    del o.Attributes[BS.CLE]
    r = BS.mettre_a_jour(doc, bavard=False)
    verifie(r["refaits"] == [i] and u"par précaution" in r["phrase"] and BS.CLE in o.Attributes, quoi + " : posé avant le suivi")
    copie = Instance(o.InstanceDefinition, o.Attributes)       # deux objets sur la même définition
    doc.objets.append(copie)
    partagee, source.contenu = o.InstanceDefinition, "c"
    r = BS.mettre_a_jour(doc, [i], bavard=False)
    verifie(r["refaits"] == [i] and not partagee.IsDeleted and copie.InstanceDefinition is partagee, quoi + " : copie laissée intacte")
    r = BS.mettre_a_jour(doc, bavard=False)
    verifie(r["refaits"] == [copie.Id] and r["a_jour"] == 1 and partagee.IsDeleted, quoi + " : puis la copie, %s" % r)
    source.IsDeleted, avant = True, o.InstanceDefinition
    r = BS.mettre_a_jour(doc, bavard=False)
    verifie(r["disparus"] == 2 and not r["refaits"] and o.InstanceDefinition is avant, quoi + " : bloc disparu, rien touché")

# sans bloc du dessin : ni relevé, ni changement du nom de la définition (les objets posés gardent la leur)
core.sc.doc = doc = Doc()
v = {"nb_lisses": 0}
o = posee(doc, GDC, v)
sp = GDC.spec()
verifie(BS.CLE not in o.Attributes and o.InstanceDefinition.Name == core._def_name(sp["id"], v, sp["version"]), "garde-corps sans bloc")
verifie(BS.mettre_a_jour(doc, bavard=False)["phrases"] == [], "garde-corps sans bloc : passé sous silence")
verifie(GDC.blocs_sources({"lisse_src": "bloc:X", "nb_lisses": 0, "panneau_src": GDC.SANS, "panneau": "bloc:Y"}) == {}, "blocs non employés")
verifie(MO.blocs_sources({"element": "bloc:X", "forme": "corniche_doucine"}) == {}, "moulure : élément répété d'une autre forme")

# mur-rideau : plusieurs pièces, dont une cintrée et une masquée, un seul mur
core.sc.doc = doc = Doc()
source, seul = doc.bloc("Cassette", "a"), doc.bloc("Porte d'Hubert", "a")
opt = {"panneau_src": "bloc:Cassette", "panneau": "bloc:Cassette", "surcharges": {"panneau|0|0": "bloc:Porte d'Hubert"},
       "largeurs": "123"}
recu, arret = [], [False]


def construire(doc, srf, opt, source, mur_id=None, face=None, loi=None):
    recu.append(opt)
    if arret[0]:
        return mur_id, {}, []
    releve = BS.texte(BS.releve_sources(doc, MR.blocs_sources(opt)))
    if mur_id:
        MR.supprimer(doc, mur_id)      # comme le vrai : l'ancien mur laisse la place au nouveau
    pieces = [Instance(doc.InstanceDefinitions[0], {}), Piece({}), Piece({}), Instance(doc.InstanceDefinitions[1], {})]
    pieces[2].masque = True
    for p in pieces:
        MR._marquer(p.Attributes, mur_id, opt, source, releve)
    doc.objets += pieces
    return mur_id, {}, [p.Id for p in pieces]


MR.construire, MR.orienter = construire, lambda f, *_a: f
MR.face_source = lambda doc, s: (None, "face" if s == "s|0" else None)
construire(doc, None, opt, "s|0", "mur A")
construire(doc, None, opt, "s|0", "mur B")
r = BS.mettre_a_jour(doc, bavard=False)
verifie(r["a_jour"] == 2 and len(r["phrases"]) == 2, "mur-rideau : deux murs, deux phrases, %s" % r)
seul.contenu = "b"
B = [p.Id for p in doc.objets[4:]]
r = BS.mettre_a_jour(doc, [doc.objets[1].Id], bavard=False)        # désigné par sa pièce cintrée
verifie(len(r["refaits"]) == 1 and u"Mur-rideau : refait depuis le bloc « Porte d'Hubert » (pièces remplacées)." == r["phrase"],
        "mur-rideau : pièce remplacée, %s" % r["phrase"])
verifie(len(doc.objets) == 8 and [p.Id for p in doc.objets[:4]] == B, "mur-rideau : l'autre mur intact, ancien retiré, masqués compris")
verifie(recu[-1]["largeurs"] == "123" and recu[-1]["surcharges"] == opt["surcharges"], "mur-rideau : réglages gardés")
verifie(doc.noms() == ["Cassette", "Porte d'Hubert"], "mur-rideau : blocs de l'utilisateur gardés")
# le bouton de la fenêtre d'options (gdl_blocs_fenetre), par la vraie commande : une pièce sélectionnée, le mur entier refait
import gdl_blocs_fenetre as BF
b = BF.pour(doc, doc.objets[-1].Id)
verifie(set(MR.SOURCES) <= set(b.roles) and "panneau_src" in b.roles and b.etat()[:2] == (True, False), "bouton, mur à jour : %s" % (b.etat(),))
seul.contenu = "c"
verifie(b.etat()[1] and u"« Porte d'Hubert » (pièces remplacées) a changé" in b.etat()[2], "bouton, bloc retouché : %s" % b.etat()[2])
piece, suivis, dits = doc.objets[-3].Id, [], []


class Choisir(object):
    suivre = staticmethod(suivis.append)


def demander(spec, base, doc_, type_label=None, blocs=None):
    dits.append(blocs.refaire())
    return None      # puis « Annuler »


gardes = MR._apercu, core.ask_options, MR.rs.SelectedObjects, MR.rs.GetUserText, MR.rs.ListBox
MR._apercu, core.ask_options, MR.rs.SelectedObjects = lambda *_a: None, demander, lambda *_a: [piece]
MR.rs.GetUserText = lambda i, cle: doc.FindId(i).Attributes.get(cle)
MR.rs.ListBox = lambda *_a: "Modifier"
MR.commande(choisir_type=Choisir())
MR._apercu, core.ask_options, MR.rs.SelectedObjects, MR.rs.GetUserText, MR.rs.ListBox = gardes
verifie(dits == [u"Mur-rideau : refait depuis le bloc « Porte d'Hubert » (pièces remplacées)."], "bouton du mur-rideau : %s" % dits)
verifie(len(doc.objets) == 8 and len(suivis) == 1 and doc.FindId(piece) is None and doc.FindId(suivis[0]) is not None,
        "mur refait : « Changer de type… » suit une pièce du nouveau mur, %s" % suivis)
source.contenu, arret[0], avant = "b", True, list(doc.objets)
r = BS.mettre_a_jour(doc, bavard=False)
verifie(r["refus"] == 2 and doc.objets == avant, "mur-rideau : arrêt par Échap, rien perdu")
arret[0] = False
for p in doc.objets:
    p.Attributes[MR.MR_SOURCE] = "perdue|0"
r = BS.mettre_a_jour(doc, bavard=False)
verifie(r["refus"] == 2 and doc.objets == avant and u"non refait (sa surface" in r["phrase"], "mur-rideau : surface perdue, %s" % r["phrase"])
source.IsDeleted = True
r = BS.mettre_a_jour(doc, bavard=False)
verifie(r["disparus"] == 2 and u"il est laissé tel quel." in r["phrase"], "mur-rideau : bloc disparu, %s" % r["phrase"])
verifie(u"elle est laissée telle quelle." in BS.phrase(u"Banquette", {"x": BS.DISPARU}, {}), "banquette : phrase inchangée")


# copie cintrée : son nom suit le contenu du bloc
class Geo(object):
    def __init__(self, crc):
        self.DataCRC = lambda _n: crc


class Forme(object):
    def __init__(self, crc):
        self.Geometry, self.Attributes = Geo(crc), type("A", (), {"LayerIndex": 0, "ObjectColor": type("C", (), {"ToArgb": lambda s: 0})()})()


class Bloc(object):
    def __init__(self, crc):
        self.GetObjects = lambda: [Forme(crc)]


GCC.System.UInt32 = int
verifie(GCC._empreinte(Bloc(1)) != GCC._empreinte(Bloc(2)), "copie cintrée : autre nom quand le bloc change")

# poser par script (curiosity.py) remplace la fenêtre d'options : il doit accepter tout ce que les outils lui passent
import ast
import io


def arguments(fichier, nom):
    with io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino", fichier), encoding="utf-8") as f:
        a = [n for n in ast.walk(ast.parse(f.read())) if isinstance(n, ast.FunctionDef) and n.name == nom]
    return [x.arg for x in a[0].args.args if x.arg != "self"]


verifie(arguments("curiosity.py", "options") == arguments("gdl_core.py", "ask_options"), "curiosity.py : la fenêtre d'options n'a plus les mêmes arguments")

print("Blocs des générateurs : %d essais, %d faute(s)" % (essais[0], len(fautes)))
for f in fautes:
    print("  " + f)
sys.exit(1 if fautes else 0)
