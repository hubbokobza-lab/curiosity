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
import gdl_document
gdl_document.actif()   # le document où travaille l'utilisateur (Mac : plusieurs documents ouverts)
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_garde
_reload(gdl_garde)
import gdl_catalogue
_reload(gdl_catalogue)
import gdl_apercu
_reload(gdl_apercu)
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
import gdl_modulation
_reload(gdl_modulation)
import gdl_modulation_fenetre
_reload(gdl_modulation_fenetre)
import gdl_garde_corps
_reload(gdl_garde_corps)
import gdl_matieres
_reload(gdl_matieres)
import gdl_mobilier
_reload(gdl_mobilier)
import gdl_mobilier_pieces
_reload(gdl_mobilier_pieces)
import gdl_dispositions
_reload(gdl_dispositions)
import gdl_emprise
_reload(gdl_emprise)
import gdl_disposer
_reload(gdl_disposer)
import gdl_pieds
_reload(gdl_pieds)
import gdl_corniches
_reload(gdl_corniches)
import gdl_moulure
_reload(gdl_moulure)
import gdl_cuisine_plan
_reload(gdl_cuisine_plan)
import gdl_cuisine
_reload(gdl_cuisine)
import banquette_plan
_reload(banquette_plan)
import gdl_banquette
_reload(gdl_banquette)
import gdl_mur
_reload(gdl_mur)
import gdl_cadre_images
_reload(gdl_cadre_images)
import gdl_cadre
_reload(gdl_cadre)
import gdl_cadres
_reload(gdl_cadres)
import gdl_plafond
_reload(gdl_plafond)
import gdl_vegetation_formes
_reload(gdl_vegetation_formes)
import gdl_vegetation_pose
_reload(gdl_vegetation_pose)
import gdl_vegetation
_reload(gdl_vegetation)
import gdl_mur_rideau
_reload(gdl_mur_rideau)
import gdl_menuiserie_plan
_reload(gdl_menuiserie_plan)
import gdl_menuiserie_lib
_reload(gdl_menuiserie_lib)
import gdl_mur_hote
_reload(gdl_mur_hote)
import gdl_menuiserie
_reload(gdl_menuiserie)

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
    if choix.startswith(gdl_garde_corps.PREFIX):
        return gdl_garde_corps.spec(choix[len(gdl_garde_corps.PREFIX):])
    if choix.startswith(gdl_dispositions.PREFIX):
        return gdl_dispositions.spec(choix[len(gdl_dispositions.PREFIX):])
    if choix.startswith(gdl_disposer.PREFIX):  # disposition dans une emprise (serré, semis)
        return gdl_disposer.spec(choix[len(gdl_disposer.PREFIX):])
    if choix.startswith(gdl_cuisine.PREFIX):
        return gdl_cuisine._spec_preset(choix)
    if choix.startswith(gdl_vegetation.PREFIX):
        return gdl_vegetation.spec(choix[len(gdl_vegetation.PREFIX):])
    if choix.startswith(gdl_pieds.PREFIX):
        return gdl_pieds.spec(choix[len(gdl_pieds.PREFIX):])
    if choix.startswith(gdl_moulure.PREFIX):
        return gdl_moulure.spec(choix[len(gdl_moulure.PREFIX):])
    if choix.startswith(gdl_corniches.PREFIX):
        return gdl_corniches.spec(choix[len(gdl_corniches.PREFIX):])
    if choix.startswith(gdl_banquette.PREFIX):
        return gdl_banquette.spec(choix[len(gdl_banquette.PREFIX):])
    if choix.startswith(gdl_cadre.PREFIX):
        return gdl_cadre.spec(choix[len(gdl_cadre.PREFIX):])
    if choix.startswith(gdl_mur_rideau.PREFIX):
        return gdl_mur_rideau.spec_selecteur(choix[len(gdl_mur_rideau.PREFIX):])
    if choix.startswith(gdl_menuiserie.PREFIX):
        return gdl_menuiserie.spec()
    if gdl_mobilier_pieces.spec_du_choix(choix):  # mobilier modélisé (38 pièces)
        return gdl_mobilier_pieces.spec_du_choix(choix)
    if choix.startswith("MAIN:"):
        cle, _s, var = choix[5:].partition("|")
        return spec_main(cle, var)
    if choix.startswith(gdl_lib.MAILLAGE):
        return {"maillage": choix[len(gdl_lib.MAILLAGE):], "root_dev": gdl_lib.root_dev()}
    return gdl_lib.spec_for(choix)


def _extra():
    """Objets portés à la main sans catégorie propre (« Portés à la main » dans le sélecteur) : le Fauteuil 2 d'Archicad,
    qui n'est plus proposé. Un fauteuil déjà posé reste modifiable (REGISTRE)."""
    out = {}
    if not gdl_lib.ARCHICAD_VISIBLE:
        return out
    for k, mod in REGISTRE.items():
        s = spec_of(mod)
        if not s.get("categorie"):
            out[s.get("name", k)] = "MAIN:" + k
    return out


def _familles():
    """Générateurs, rangés dans leur catégorie (Escaliers, Garde-corps, Cuisine…), et mobilier de Curiosity. Rien n'est lu
    dans la bibliothèque d'Archicad ni sur le réseau (sauf gdl_lib.ARCHICAD_VISIBLE)."""
    fams = gdl_lib.familles() if gdl_lib.ARCHICAD_VISIBLE else {}
    for k, mod in REGISTRE.items():
        s = spec_of(mod)
        cat = s.get("categorie")
        if not cat:
            continue
        vs = s.get("variantes") or [("", "")]
        fams.setdefault(cat, {})[s.get("name", k)] = [
            (lab, "MAIN:%s|%s" % (k, val) if val else "MAIN:" + k, None, "Essentiel", GENERATEURS)
            for lab, val in vs]
    for gen in (gdl_garde_corps, gdl_cuisine, gdl_disposer, gdl_pieds, gdl_moulure, gdl_banquette, gdl_cadre,
                gdl_vegetation, gdl_mur_rideau, gdl_menuiserie, gdl_mobilier_pieces):  # générateurs, puis mobilier modélisé
        for cat, f in gen.familles().items():
            fams.setdefault(cat, {}).update(f)
    return fams


def _entrees():
    """Fiches du sélecteur, à plat (gdl_catalogue)."""
    pieces = dict((m.PREFIX + c, p) for m in (gdl_mobilier, gdl_mobilier_pieces) for c, p in m.PIECES.items())
    return gdl_catalogue.entrees(_familles(), pieces, _extra())


def _choisir_remplacant(choix=None):
    """Sélecteur réduit à ce qui peut prendre la place d'un objet posé : ce qui se pose en un point."""
    liste = [e for e in _entrees() if e["pose"] == gdl_catalogue.POINT or e["archicad"]]
    cat = next((e["categorie"] for e in liste if e["choix"] == choix), None)
    return gdl_picker.pick(liste, gdl_lib.vignette, "Remplacer", cat, choix)


def choisir_type(spec):
    """Sélecteur ouvert depuis les options d'un objet posé : (nouveau spec, même famille) ou None."""
    fam = gdl_lib.famille_of(spec.get("name", ""))
    choix = _choisir_remplacant(spec.get("id"))
    if not choix:
        return None
    new = _spec_du_choix(choix)
    if new is None:
        return None
    if new.get("id") == gdl_cadre.ID:
        rs.MessageBox("Un cadre se pose sur un rectangle ou en un point : lancez Curiosity sans objet Curiosity sélectionné.")
        return None
    if new.get("id") in (gdl_garde_corps.ID, gdl_cuisine.ID, gdl_disposer.ID, gdl_pieds.ID, gdl_corniches.ID,
                         gdl_moulure.ID, gdl_banquette.ID):
        # se pose le long d'une courbe, pas à la place d'un objet
        rs.MessageBox("Un garde-corps, une cuisine, une banquette, une disposition dans une emprise, des pieds ou une "
                      "moulure se posent sur une courbe : sélectionnez la courbe puis lancez Curiosity.")
        return None
    if choix.endswith(("|courbe", "|tremie")) and choix.startswith("MAIN:"):
        rs.MessageBox("Un escalier sur une ligne de foulée ou dans une trémie se pose sur une courbe : sélectionnez-la, puis "
                      "lancez Curiosity.")
        return None
    if new.get("id") == gdl_vegetation.ID:
        rs.MessageBox("La végétation se plante sur des points, des courbes ou des surfaces : "
                      "sélectionnez-les, puis lancez Curiosity.")
        return None
    if new.get("id") == gdl_mur_rideau.ID_SELECTEUR:
        rs.MessageBox("« %s » ne remplace pas un objet posé : sélectionnez la surface puis lancez Curiosity."
                      % new.get("name", ""))
        return None
    if new.get("id") == gdl_menuiserie.ID:
        rs.MessageBox("Une fenêtre se pose dans un mur : lancez Curiosity sans objet Curiosity sélectionné.")
        return None
    if "maillage" in new:
        return new, False
    return new, gdl_lib.famille_of(new.get("name", "")) == fam


def changer_maillage(oid):
    """Modèle figé sélectionné : pas d'options, le sélecteur propose directement un autre type."""
    choix = _choisir_remplacant()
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
    sc.sticky[gdl_cuisine.STICKY_COURBE] = None
    gdl_menuiserie.reprendre(sc.doc)   # murs percés par des fenêtres : trous remis en face, puis suivis
    sel = rs.SelectedObjects() or []
    gdl = []
    if any(rs.GetUserText(o, gdl_mur_rideau.MR_ID) for o in sel):
        gdl_mur_rideau.commande()   # pièce d'un mur-rideau : le modifier
        return
    surfaces = [o for o in sel if rs.IsSurface(o) or rs.IsPolysurface(o)]
    if sel:
        gdl = [o for o in sel if rs.IsBlockInstance(o) and rs.GetUserText(o, gdl_core.USER_ID)]
        pieces = [o for o in gdl if rs.GetUserText(o, gdl_core.USER_ID) == gdl_cuisine.PIECE_ID]
        if pieces:  # module, coin ou plan de travail d'une cuisine : remplacement sur place
            if len(pieces) > 1:
                print("Plusieurs pièces de cuisine sélectionnées : remplacement de la première seulement.")
            gdl_cuisine.changer(pieces[0])
            return
        courbes = [o for o in sel if rs.IsCurve(o)]
        if not gdl and courbes:
            # courbe sélectionnée : le générateur choisi ensuite (cuisine…) la prend sans la redemander
            sc.sticky[gdl_cuisine.STICKY_COURBE] = str(courbes[0])
            sel = []
    # Sélection sans objet Curiosity : c'est la géométrie d'un générateur (courbe d'un garde-corps,
    # points, courbes ou surfaces d'une plantation). On ouvre le sélecteur ; le générateur choisi
    # reprend la sélection.
    if gdl:
        oid = gdl[0]
        nom = rs.GetUserText(oid, gdl_core.USER_ID)
        if nom.startswith(gdl_maillage.PREFIX):
            changer_maillage(oid)
            return
        if nom == gdl_garde_corps.ID:
            gdl_core.edit_object(gdl_garde_corps.spec(), oid)
            return
        if gdl_dispositions.type_de(nom):  # disposition : arrangement et éléments remplaçables
            gdl_core.edit_object(gdl_dispositions.spec(gdl_dispositions.type_de(nom)), oid, choisir_type)
            return
        if nom == gdl_disposer.ID:  # emprise : options (la courbe modifiée est relue à l'OK)
            gdl_core.edit_object(gdl_disposer.spec(), oid)
            return
        if nom == gdl_cuisine.ID:
            gdl_core.edit_object(gdl_cuisine.spec(), oid)
            return
        if nom == gdl_vegetation.ID:  # plantation : réglages, et relecture de sa géométrie d'origine
            gdl_vegetation.modifier(oid)
            return
        if nom == gdl_pieds.ID:
            gdl_core.edit_object(gdl_pieds.spec(), oid)
            return
        if nom == gdl_moulure.ID:
            gdl_core.edit_object(gdl_moulure.spec(), oid)
            return
        if nom == gdl_corniches.ID:
            gdl_core.edit_object(gdl_corniches.spec(), oid)
            return
        if nom == gdl_banquette.ID:  # banquette : sa courbe est relue, la géométrie refaite sur place
            gdl_banquette.modifier(oid)
            return
        if nom == gdl_cadre.ID:  # cadre : suit son rectangle, puis ses réglages
            gdl_cadre.modifier(oid)
            return
        if nom == gdl_menuiserie.ID:  # fenêtre dans un mur : le trou suit
            gdl_menuiserie.modifier(oid)
            return
        if gdl_mobilier_pieces.spec_du_choix(nom):
            gdl_core.edit_object(gdl_mobilier_pieces.spec_du_choix(nom), oid, choisir_type)
            return
        if nom.startswith(gdl_lib.PREFIX):
            spec = gdl_lib.spec_for(nom[len(gdl_lib.PREFIX):])
            if spec is None:
                rs.MessageBox("Source GDL introuvable pour « %s »." % nom)
                return
            gdl_core.edit_object(spec, oid, choisir_type)
            if spec.get("mur"):
                print("Curiosity : le trou du mur n'a pas été recalculé. Si la largeur ou la hauteur a changé, "
                      "annuler (Ctrl+Z) puis reposer la porte ou fenêtre.")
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
    choix = gdl_picker.pick(_entrees(), gdl_lib.vignette)
    if not choix:
        return
    if choix.endswith("|courbe"):
        # escalier sur une ligne de foulée : commande du plugin (lien d'Historique avec la courbe)
        if not rs.Command("_CuriosityEscalier", False):
            print("Curiosity : commande CuriosityEscalier indisponible (plugin Curiosity à mettre à jour).")
        return
    if choix.startswith((gdl_garde_corps.PREFIX, gdl_cuisine.PREFIX, gdl_mur_rideau.PREFIX)):
        absentes = gdl_lib.pieces_absentes()   # seuls outils qui assemblent encore des pièces d'Archicad
        if absentes:
            rs.MessageBox(absentes, 0, "Curiosity")
            return
    spec = _spec_du_choix(choix)
    if spec is None:
        return
    if "maillage" in spec:
        gdl_maillage.poser(spec["maillage"], spec["root_dev"])
    elif "creer" in spec and choix.startswith(gdl_mur_rideau.PREFIX):
        spec["creer"](spec, surfaces or None)  # mur-rideau, boiseries : sur la surface sélectionnée
    elif choix.startswith(gdl_menuiserie.PREFIX):
        gdl_menuiserie.commande(surfaces)      # fenêtre : dans le mur sélectionné, ou à choisir
    elif "creer" in spec:  # objet posé par son générateur (garde-corps : le long d'une courbe ; dispositions)
        spec["creer"](spec)
    elif spec.get("mur"):
        gdl_mur.poser(spec)  # porte ou fenêtre : posée dans un mur
    elif gdl_plafond.candidat(spec):
        gdl_plafond.create(spec)   # luminaires suspendus : pose au plafond
    else:
        gdl_core.create_object(spec)


main()
