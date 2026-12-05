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
import sys, os, json, importlib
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

# Registre : identifiant GDL_ID -> module Python de l'objet
REGISTRE = {
    "GDL_Fauteuil2": "fauteuil_2",
    "GDL_Escalier": "escalier",
}
GENERATEURS = "Curiosity"  # provenance des objets calculés (escaliers…) dans le sélecteur


def spec_of(module_name):
    m = importlib.import_module(module_name)
    _reload(m)
    return m.SPEC


def spec_main(cle, variante=""):
    """Spec d'un objet porté en Python ; variante : valeur par défaut de son paramètre « forme »."""
    m = importlib.import_module(REGISTRE[cle])
    _reload(m)
    if variante and hasattr(m, "spec_variante"):
        return m.spec_variante(variante)
    return m.SPEC


def _spec_du_choix(choix):
    """Résultat du sélecteur -> spec d'objet paramétrique, ou {"maillage": dossier} pour un modèle figé."""
    if choix.startswith("MAIN:"):
        cle, _s, var = choix[5:].partition("|")
        return spec_main(cle, var)
    if choix.startswith(gdl_lib.MAILLAGE):
        return {"maillage": choix[len(gdl_lib.MAILLAGE):], "root_dev": gdl_lib.root_dev()}
    return gdl_lib.spec_for(choix)


def _extra():
    """Objets portés à la main sans catégorie propre (« Portés à la main » dans le sélecteur)."""
    out = {}
    for k, mod in REGISTRE.items():
        s = spec_of(mod)
        if not s.get("categorie"):
            out[s.get("name", k)] = "MAIN:" + k
    return out


def _familles():
    """Catalogue de la bibliothèque, plus les générateurs rangés dans leur catégorie (Escaliers…)."""
    fams = gdl_lib.familles()
    for k, mod in REGISTRE.items():
        s = spec_of(mod)
        cat = s.get("categorie")
        if not cat:
            continue
        vs = s.get("variantes") or [("", "")]
        fams.setdefault(cat, {})[s.get("name", k)] = [
            (lab, "MAIN:%s|%s" % (k, val) if val else "MAIN:" + k, None, "Essentiel", GENERATEURS)
            for lab, val in vs]
    return fams


def choisir_type(spec):
    """Sélecteur ouvert depuis les options d'un objet posé : (nouveau spec, même famille) ou None."""
    fam = gdl_lib.famille_of(spec.get("name", ""))
    choix = gdl_picker.pick(_familles(), gdl_lib.vignette, _extra(), "Choisir", fam)
    if not choix:
        return None
    new = _spec_du_choix(choix)
    if new is None:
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
        try:  # variante actuelle (forme) : « Changer de type » ne la confond pas avec un réglage
            forme = json.loads(rs.GetUserText(oid, gdl_core.USER_PARAMS) or "{}").get("forme", "")
        except ValueError:
            forme = ""
        gdl_core.edit_object(spec_main(nom, forme), oid, choisir_type)
        return
    choix = gdl_picker.pick(_familles(), gdl_lib.vignette, _extra())
    if not choix:
        return
    if choix.endswith("|courbe"):
        # escalier sur une ligne de foulée : commande du plugin (lien d'Historique avec la courbe)
        if not rs.Command("_CuriosityEscalier", False):
            print("Curiosity : commande CuriosityEscalier indisponible (plugin Curiosity à mettre à jour).")
        return
    spec = _spec_du_choix(choix)
    if spec is None:
        return
    if "maillage" in spec:
        gdl_maillage.poser(spec["maillage"], spec["root_dev"])
    else:
        gdl_core.create_object(spec)


main()
