# -*- coding: utf-8 -*-
"""Tri du catalogue : relit le document et sort les identifiants des objets restants.

Dans Rhino : les objets (non supprimés) portant le texte utilisateur « curiosity_tri », posés par
tools/tri_poser.py. Écrit travail/tri/restants.csv (identifiant;nom;catégorie) à côté de
depart.csv si on donne son chemin, et retourne la liste.

Compatible IronPython 2.7.
"""
from __future__ import division, print_function, absolute_import
import io

TEXTE = "curiosity_tri"


def relever(doc):
    """[(identifiant, nom affiché, catégorie)] des objets du tri encore dans le document."""
    vus, out = set(), []
    for o in doc.Objects:
        ident = o.Attributes.GetUserString(TEXTE)
        if not ident or ident in vus:
            continue
        vus.add(ident)
        lay = doc.Layers[o.Attributes.LayerIndex]
        nom = ident.split(":", 1)[-1]
        out.append((ident, nom, lay.Name))
    out.sort(key=lambda t: (t[2].lower(), t[1].lower()))
    return out


def ecrire(liste, chemin):
    lignes = [u"identifiant;nom;categorie"] + [u";".join(t) for t in liste]
    with io.open(chemin, "wb") as f:
        f.write((u"\n".join(lignes) + u"\n").encode("utf-8"))


if __name__ == "__main__":
    import os
    import Rhino
    doc = Rhino.RhinoDoc.ActiveDoc
    reste = relever(doc)
    ici = os.path.dirname(os.path.abspath(__file__))
    cible = os.path.join(os.path.dirname(ici), "travail", "tri", "restants.csv")
    if os.path.isdir(os.path.dirname(cible)):
        ecrire(reste, cible)
        print("Tri Curiosity : %d objets restants, liste dans %s" % (len(reste), cible))
    else:
        print("Tri Curiosity : %d objets restants" % len(reste))
        for t in reste:
            print(u"%s ; %s" % (t[0], t[2]))
