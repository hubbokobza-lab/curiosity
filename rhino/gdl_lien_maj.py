#! python 3
# -*- coding: utf-8 -*-
"""Régénère les objets générés dont la courbe a changé (rhino/gdl_lien.py).
Appelé par le plugin : après une modification de courbe (doc.Strings Curiosity/courbes_modifiees),
ou par la commande CuriosityRegenerer (tous les objets dont la courbe n'a plus la même empreinte)."""
from __future__ import print_function
import os, sys
d = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.expanduser("~/Desktop/GDL-Rhino/rhino")
# Le plugin peut lire le code d'un autre dossier (CuriosityDev : main, recette, une branche) : on met ce
# dossier en tête et on oublie les modules Curiosity déjà chargés depuis un autre dossier.
_racine = os.path.dirname(d)
for _p in (d, _racine):
    while _p in sys.path:
        sys.path.remove(_p)
sys.path.insert(0, d)
sys.path.insert(0, _racine)  # la racine d'abord : le paquet gdl/ passe avant rhino/gdl.py
_noms = set(f[:-3] for f in os.listdir(d) if f.endswith(".py")) | set(["gdl"])
for _n, _m in list(sys.modules.items()):
    _f = getattr(_m, "__file__", None)
    if _f and _n.split(".")[0] in _noms and not os.path.abspath(_f).startswith(_racine + os.sep):
        del sys.modules[_n]
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import scriptcontext as sc
import gdl_lien

doc = sc.doc
ids = [i for i in (doc.Strings.GetValue(gdl_lien.SECTION, gdl_lien.MODIFIEES) or "").split(";") if i]
doc.Strings.SetString(gdl_lien.SECTION, gdl_lien.MODIFIEES, "")
if ids:                 # une courbe vient de changer : un pas d'annulation à nous, enchaîné sur celui de l'utilisateur
    import gdl_menuiserie
    gdl_menuiserie.suivre_courbes(doc, ids)
else:
    res = gdl_lien.mettre_a_jour(doc)
if not ids and not (res["regeneres"] or res["refus"] or res["orphelins"]):
    print("Curiosity : %d objet(s) lié(s) à une courbe, tous à jour." % res["ok"])
if not ids:   # commande CuriosityRegenerer : aussi les objets dont un bloc source a été retouché
    try:
        import gdl_bloc_source
        gdl_bloc_source.mettre_a_jour(doc)
    except Exception as e:
        print("Curiosity : blocs sources non vérifiés (%s)." % e)
    try:      # tapis déplacés, ajoutés ou effacés : ceux qui se touchent se réempilent
        import gdl_tapis
        n = gdl_tapis.remettre(doc)
        if n:
            print("Curiosity : %d tapis réempilé(s)." % n)
    except Exception as e:
        print("Curiosity : tapis non vérifiés (%s)." % e)
