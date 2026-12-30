# -*- coding: utf-8 -*-
"""Essai hors Rhino de l'empreinte des blocs sources (rhino/gdl_bloc_source.py) : même géométrie, même
empreinte ; une retouche, même sans changer la boîte, change l'empreinte ; « rien n'a changé », « refaite »,
« le bloc n'existe plus » sont dits correctement.   python3 tools/test_bloc_source.py"""
from __future__ import division, print_function
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import gdl_bloc_source as BS

ko = []


def verifie(nom, ok):
    print("%s %s" % ("ok    " if ok else "DÉFAUT", nom))
    if not ok:
        ko.append(nom)

boite = lambda x0, y0, z0, x1, y1, z1: [c for x in (x0, x1) for y in (y0, y1) for z in (z0, z1) for c in (x, y, z)]
assise = ("Brep", boite(0, 0, 0, 0.8, 0.55, 0.42), (200, 60, 60), "6 faces")
dossier = ("Brep", boite(0, 0, 0.42, 0.8, 0.1, 0.9), (200, 60, 60), "6 faces")
e0 = BS.somme([assise, dossier])
verifie("empreinte stable", e0 == BS.somme([assise, dossier]))
verifie("l'ordre des objets ne compte pas", e0 == BS.somme([dossier, assise]))
verifie("bruit de calcul ignoré", e0 == BS.somme([("Brep", [x + 1e-9 for x in assise[1]], assise[2], assise[3]), dossier]))
verifie("nombre d'objets et boîte lisibles", e0.startswith("2|0.0000,0.0000,0.0000,0.8000,0.5500,0.9000|"))
plus_long = ("Brep", boite(0, 0, 0, 1.0, 0.55, 0.42), (200, 60, 60), "6 faces")
verifie("bloc allongé : empreinte changée", BS.somme([plus_long, dossier]) != e0)
creuse = ("Brep", boite(0, 0, 0, 0.8, 0.55, 0.42) + [0.4, 0.3, 0.30], (200, 60, 60), "7 faces")
verifie("retouche sans changer la boîte : empreinte changée", BS.somme([creuse, dossier]) != e0
        and BS.somme([creuse, dossier]).split("|")[1] == e0.split("|")[1])
verifie("couleur changée : empreinte changée", BS.somme([(assise[0], assise[1], (10, 10, 10), assise[3]), dossier]) != e0)
verifie("objet ajouté : empreinte changée", BS.somme([assise, dossier, ("Mesh", [0, 0, 0, 1, 1, 1], (0, 0, 0), "")]) != e0)

pose = {"bloc_courant": {"source": "bloc:Module", "empreinte": e0},
        "bloc_angle": {"source": "bloc:Angle", "empreinte": "1|a|b"}}
lib = {"bloc_courant": u"motif courant", "bloc_angle": u"angle"}
et = BS.comparer(pose, pose)
verifie("rien n'a changé", set(et.values()) == {BS.INCHANGE} and BS.a_refaire(et) is False
        and u"rien n'a changé" in BS.phrase(u"Banquette", et, pose, lib))
auj = dict(pose, bloc_courant={"source": "bloc:Module", "empreinte": BS.somme([plus_long, dossier])})
et = BS.comparer(pose, auj)
verifie("un bloc retouché : à refaire, et lequel", et == {"bloc_courant": BS.MODIFIE, "bloc_angle": BS.INCHANGE}
        and BS.a_refaire(et) is True and u"« Module » (motif courant)" in BS.phrase(u"Banquette", et, auj, lib)
        and u"Angle" not in BS.phrase(u"Banquette", et, auj, lib))
auj = dict(pose, bloc_angle={"source": "bloc:Angle", "empreinte": ""})
et = BS.comparer(pose, auj)
verifie("bloc disparu : on ne touche à rien, phrase claire", et["bloc_angle"] == BS.DISPARU and BS.a_refaire(et) is None
        and u"n'existe plus dans le fichier" in BS.phrase(u"Banquette", et, auj, lib)
        and u"« Angle » (angle)" in BS.phrase(u"Banquette", et, auj, lib))
et = BS.comparer({}, pose)
verifie("objet posé avant le suivi : refait par précaution", set(et.values()) == {BS.INCONNU} and BS.a_refaire(et) is True)
auj = {"bloc_courant": {"source": "bloc:Autre", "empreinte": e0}}
verifie("autre bloc désigné sous le même rôle : inconnu, à refaire", BS.comparer(pose, auj) == {"bloc_courant": BS.INCONNU})
verifie("objet sans bloc : rien à mettre à jour", BS.a_refaire(BS.comparer(pose, {})) is False
        and u"aucun bloc" in BS.phrase(u"Banquette", {}, {}, lib))
verifie("relevé relu tel qu'écrit", BS.lu(BS.texte(pose)) == pose and BS.lu("pas du json") == {})
print("%d défaut(s)" % len(ko))
sys.exit(1 if ko else 0)
