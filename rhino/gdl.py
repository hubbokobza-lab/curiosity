#! python 3
# -*- coding: utf-8 -*-
"""
Commande unique « GDL » :
  - un objet GDL est sélectionné  -> ouvre ses options et le régénère ;
  - rien n'est sélectionné        -> propose la liste des objets et en crée un.
Alias conseillé : GDL  =  ! _-RunPythonScript "~/Desktop/GDL-Rhino/rhino/gdl.py"
"""
from __future__ import division, print_function, absolute_import
import sys, os, importlib
_reload = getattr(importlib, "reload", None) or reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
d = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.expanduser("~/Desktop/GDL-Rhino/rhino")
if d not in sys.path:
    sys.path.insert(0, d)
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

# Registre : identifiant GDL_ID -> module Python de l'objet
REGISTRE = {
    "GDL_Fauteuil2": "fauteuil_2",
}


def spec_of(module_name):
    m = importlib.import_module(module_name)
    _reload(m)
    return m.SPEC


def choisir_type(spec):
    """Sélecteur ouvert depuis les options d'un objet posé : (nouveau spec, même famille) ou None."""
    nom_actuel = spec.get("name", "")
    fam = gdl_lib.famille_of(nom_actuel)
    extra = {spec_of(mod).get("name", k): "MAIN:" + k for k, mod in REGISTRE.items()}
    choix = gdl_picker.pick(gdl_lib.familles(), gdl_lib.vignette, extra, "Choisir", fam)
    if not choix:
        return None
    if choix.startswith("MAIN:"):
        new = spec_of(REGISTRE[choix[5:]])
    else:
        new = gdl_lib.spec_for(choix)
    if new is None:
        return None
    return new, gdl_lib.famille_of(new.get("name", "")) == fam


def main():
    sel = rs.SelectedObjects() or []
    if sel:
        gdl = [o for o in sel if rs.IsBlockInstance(o) and rs.GetUserText(o, gdl_core.USER_ID)]
        if not gdl:
            rs.MessageBox("La sélection ne contient aucun objet de la Rhinothèque.")
            return
        oid = gdl[0]
        nom = rs.GetUserText(oid, gdl_core.USER_ID)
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
            print("Plusieurs objets de la Rhinothèque sélectionnés : modification du premier seulement.")
        gdl_core.edit_object(spec_of(REGISTRE[nom]), oid, choisir_type)
        return
    extra = {spec_of(mod).get("name", k): "MAIN:" + k for k, mod in REGISTRE.items()}
    choix = gdl_picker.pick(gdl_lib.familles(), gdl_lib.vignette, extra)
    if not choix:
        return
    if choix.startswith("MAIN:"):
        spec = spec_of(REGISTRE[choix[5:]])
    else:
        spec = gdl_lib.spec_for(choix)
    gdl_core.create_object(spec)


main()
