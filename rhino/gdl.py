#! python 3
# -*- coding: utf-8 -*-
"""
Commande « Curiosity » (raccourci « GDL ») :
  - un objet Curiosity est sélectionné -> ouvre ses options et le régénère
    (modèle figé : propose directement un autre type) ;
  - rien n'est sélectionné        -> propose la liste des objets et en crée un.
Alias conseillé : GDL  =  ! _-RunPythonScript "~/Desktop/GDL-Rhino/rhino/gdl.py"
"""
from __future__ import division, print_function, absolute_import
import sys, os, importlib
_reload = getattr(importlib, "reload", None) or reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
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
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_core
_reload(gdl_core)
import gdl_scene
_reload(gdl_scene)
import gdl_lib
_reload(gdl_lib)
import gdl_picker
_reload(gdl_picker)
import gdl_maillage
_reload(gdl_maillage)
import gdl_repartition
_reload(gdl_repartition)
import gdl_fenetre
_reload(gdl_fenetre)
import gdl_garde_corps
_reload(gdl_garde_corps)
import gdl_mur_rideau
_reload(gdl_mur_rideau)

# Registre : identifiant GDL_ID -> module Python de l'objet
REGISTRE = {
    "GDL_Fauteuil2": "fauteuil_2",
}


def spec_of(module_name):
    m = importlib.import_module(module_name)
    _reload(m)
    return m.SPEC


def _familles():
    """Objets de la bibliothèque, modèles figés et garde-corps assemblés (catégorie Garde-corps)."""
    fams = gdl_lib.familles()
    for mod in (gdl_garde_corps, gdl_mur_rideau):
        for cat, f in mod.familles().items():
            fams.setdefault(cat, {}).update(f)
    return fams


def _spec_du_choix(choix):
    """Résultat du sélecteur -> spec d'objet paramétrique, ou {"maillage": dossier} pour un modèle figé."""
    if choix.startswith(gdl_garde_corps.PREFIX):
        return gdl_garde_corps.spec(choix[len(gdl_garde_corps.PREFIX):])
    if choix.startswith(gdl_mur_rideau.PREFIX):
        return gdl_mur_rideau.spec_selecteur(choix[len(gdl_mur_rideau.PREFIX):])
    if choix.startswith("MAIN:"):
        return spec_of(REGISTRE[choix[5:]])
    if choix.startswith(gdl_lib.MAILLAGE):
        return {"maillage": choix[len(gdl_lib.MAILLAGE):], "root_dev": gdl_lib.root_dev()}
    return gdl_lib.spec_for(choix)


def _extra():
    return {spec_of(mod).get("name", k): "MAIN:" + k for k, mod in REGISTRE.items()}


def choisir_type(spec):
    """Sélecteur ouvert depuis les options d'un objet posé : (nouveau spec, même famille) ou None."""
    fam = gdl_lib.famille_of(spec.get("name", ""))
    choix = gdl_picker.pick(_familles(), gdl_lib.vignette, _extra(), "Choisir", fam)
    if not choix:
        return None
    new = _spec_du_choix(choix)
    if new is None:
        return None
    if "creer" in new:  # garde-corps (le long d'une courbe), mur-rideau (sur une surface)
        rs.MessageBox("« %s » ne remplace pas un objet posé : lancez Curiosity sans sélection "
                      "(ou en sélectionnant la surface pour un mur-rideau)." % new.get("name", ""))
        return None
    if "maillage" in new:
        return new, False
    return new, gdl_lib.famille_of(new.get("name", "")) == fam


def changer_maillage(oid):
    """Modèle figé sélectionné : pas d'options, le sélecteur propose directement un autre type."""
    nom = rs.GetUserText(oid, "Curiosity Nom") or ""
    choix = gdl_picker.pick(_familles(), gdl_lib.vignette, _extra(), "Choisir", gdl_lib.famille_of(nom))
    if not choix:
        return
    new = _spec_du_choix(choix)
    if new is None:
        return
    if "maillage" in new:
        gdl_maillage.remplacer(oid, new["maillage"], new["root_dev"])
    else:
        gdl_core.remplacer_par(oid, new)


def main():
    sel = rs.SelectedObjects() or []
    if any(rs.GetUserText(o, gdl_mur_rideau.MR_ID) for o in sel):
        gdl_mur_rideau.commande()   # pièce d'un mur-rideau : le modifier
        return
    surfaces = [o for o in sel if rs.IsSurface(o) or rs.IsPolysurface(o)]
    if sel and surfaces and len(surfaces) == len(sel):
        # surface ou mur sélectionné : le sélecteur, puis un mur-rideau (ou des boiseries) dessus
        choix = gdl_picker.pick(_familles(), gdl_lib.vignette, _extra(), "Choisir",
                                gdl_mur_rideau.CATEGORIE)
        if not choix:
            return
        spec = _spec_du_choix(choix)
        if spec is not None and choix.startswith(gdl_mur_rideau.PREFIX):
            spec["creer"](spec, surfaces)
        elif spec is not None:
            rs.MessageBox("Sur une surface sélectionnée, Curiosity pose un mur-rideau ou des boiseries.")
        return
    if sel:
        gdl = [o for o in sel if rs.IsBlockInstance(o) and rs.GetUserText(o, gdl_core.USER_ID)]
        if not gdl:
            rs.MessageBox("La sélection ne contient aucun objet de Curiosity.")
            return
        oid = gdl[0]
        nom = rs.GetUserText(oid, gdl_core.USER_ID)
        if nom.startswith(gdl_maillage.PREFIX):
            changer_maillage(oid)
            return
        if nom == gdl_garde_corps.ID:
            gdl_core.edit_object(gdl_garde_corps.spec(), oid)
            return
        if nom.startswith(gdl_lib.PREFIX):
            spec = gdl_lib.spec_for(nom[len(gdl_lib.PREFIX):])
            if spec is None:
                rs.MessageBox("Source GDL introuvable pour « %s »." % nom)
                return
            gdl_core.edit_object(spec, oid, choisir_type)
            return
        if nom not in REGISTRE:
            rs.MessageBox("Objet « %s » inconnu : module absent du registre." % nom)
            return
        if len(gdl) > 1:
            print("Plusieurs objets de Curiosity sélectionnés : modification du premier seulement.")
        gdl_core.edit_object(spec_of(REGISTRE[nom]), oid, choisir_type)
        return
    choix = gdl_picker.pick(_familles(), gdl_lib.vignette, _extra())
    if not choix:
        return
    spec = _spec_du_choix(choix)
    if spec is None:
        return
    if "maillage" in spec:
        gdl_maillage.poser(spec["maillage"], spec["root_dev"])
    elif "creer" in spec:  # objet posé autrement qu'en un point (garde-corps, mur-rideau)
        spec["creer"](spec)
    else:
        gdl_core.create_object(spec)


main()
