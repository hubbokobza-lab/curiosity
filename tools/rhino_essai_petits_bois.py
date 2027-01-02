#! python 3
# -*- coding: utf-8 -*-
"""Petits bois et guillotine posés pour de bon dans Rhino, dans un mur percé. Un passage par lancement, dans cet ordre ;
le passage est lu dans sc.sticky["curiosity_essai_petits_bois_passage"] :

    "poser"      (d'origine) dans un document VIDE à soi : deux murs, neuf fenêtres
    "vue:<nom>"  enregistre le document en .3dm, puis fait UNE capture ; noms dans VUES. Un lancement par capture
    "modifier"   en dernier : réglages changés, fenêtre déplacée, courbe changée. Plus aucune capture ensuite
    "partir"     oublie les modules de cette branche et les réglages de l'essai ; le document reste ouvert, tel quel

Lancement :  _-RunPythonScript ".../tools/rhino_essai_petits_bois.py"
Pourquoi cet ordre : Rhino peut se bloquer sur une capture faite après des suppressions. Modifier une fenêtre efface son ancien bloc, donc les modifications
viennent après toutes les captures. Le script lui-même ne supprime rien et ne vide jamais l'historique d'annulation.

Autres réglages, dans sc.sticky : « curiosity_essai_petits_bois_sortie », dossier des .3dm et des images (obligatoire pour une vue) ;
« curiosity_essai_petits_bois_doc », numéro du document (RuntimeSerialNumber) quand ce n'est pas l'actif.
Rapport du dernier passage : sc.sticky["curiosity_essai_petits_bois"]."""
import os
import sys
import time
import traceback

import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(ICI, ".."))
_noms = set(f[:-3] for f in os.listdir(os.path.join(RACINE, "rhino")) if f.endswith(".py")) | {"gdl"}


def partir():
    """Oublie les modules du code et le chemin de cette branche : la commande suivante relit les siens."""
    for n in [n for n in sys.modules if n.split(".")[0] in _noms]:
        del sys.modules[n]
    for p in (os.path.join(RACINE, "rhino"), RACINE):
        while p in sys.path:
            sys.path.remove(p)


NOM = "curiosity_essai_petits_bois"
PASSAGE = sc.sticky.get(NOM + "_passage") or "poser"
if PASSAGE == "poser":                    # les passages suivants gardent ces modules : la veille posée ici en dépend
    partir()
    sys.path[:0] = [os.path.join(RACINE, "rhino"), RACINE]

_numero = sc.sticky.get(NOM + "_doc")
doc = Rhino.RhinoDoc.FromRuntimeSerialNumber(_numero) if _numero else Rhino.RhinoDoc.ActiveDoc
sc.doc = doc
import curiosity
import fenetre_petits_bois
import gdl_fenetre_courbe as G
import gdl_menuiserie as veille

K = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
fautes, rapport = [], []
GUILLOTINE = {"0.0": "guillotine"}
UN = {"decoupage": "aucun", "choix": GUILLOTINE, "l": 1.0, "h": 1.8, "allege": 0.6}


def controle(ok, quoi):
    if not ok:
        fautes.append(quoi)


def volume(i):
    g = doc.Objects.FindId(i).Geometry
    b = g if isinstance(g, rg.Brep) else g.ToBrep()
    controle(b.IsSolid and b.IsValid, "mur ouvert ou invalide")
    return rg.VolumeMassProperties.Compute(b).Volume / K ** 3


def bloc(nom, i, barres):
    """Contrôle les pièces du bloc posé : solides, à l'endroit, autant que le calcul en demande."""
    o = doc.Objects.FindId(i)
    r = G.calcul(G.reglages(o))
    L = [q.Geometry for q in o.InstanceDefinition.GetObjects() if isinstance(q.Geometry, rg.Brep)]
    controle(all(b.IsValid and b.IsSolid and b.SolidOrientation != rg.BrepSolidOrientation.Inward for b in L), nom + " : pièce ouverte ou à l'envers")
    n = sum(1 for p in r["fenetre"]["pieces"] if p["role"] == "petit_bois")
    controle(n == barres, "%s : %d barres au lieu de %d" % (nom, n, barres))
    controle(len(L) == len(r["pieces"]) + len(r["bavette"]) + len(r["barres"]), "%s : %d solides dans le bloc, %d calculés" % (nom, len(L), len(r["pieces"]) + len(r["bavette"]) + len(r["barres"])))
    return r


def fenetre(nom, mur, x, barres, y=0.0, **v):
    avant, t = volume(mur), time.time()
    # pas par curiosity.poser : donnés ensemble, « forme » et « decoupage » y effacent « choix », « l » et « h »
    allege = v.pop("allege")
    i = G.poser_au_point(doc, dict(G.M.DEFAUTS, **v), mur, rg.Point3d(x * K, y * K, 1.0 * K), allege)
    t = time.time() - t
    bloc(nom, i, barres)
    controle(avant - volume(mur) > 0.05, nom + " : le mur n'est pas percé")
    rapport.append("%s : %d barres, %.1f s" % (nom, barres, t))
    return i


def droit(y, l):
    return doc.Objects.AddBrep(rg.Box(rg.BoundingBox(rg.Point3d(0, y * K, 0), rg.Point3d(l * K, (y + 0.35) * K, 3.2 * K))).ToBrep())


def suivre():
    """Ce que fait la veille à la fin d'un geste ; ici, le script n'en attend pas le tour."""
    for _ in range(3):
        sc.sticky[veille.VEILLE].faire()


# nom : (x visé, hauteur visée, côté : 1 pièce, -1 rue)
VUES = {"rectangle_1x3": (1.5, 1.55, 1), "cintre_2x4": (4.0, 1.55, 1), "guillotine_fermee": (6.5, 1.5, 1), "guillotine_ouverte": (8.5, 1.5, 1), "guillotine_rue": (8.5, 1.5, -1),
        "rond_croisillon": (11.0, 1.5, 1), "guillotine_deux": (13.0, 1.5, 1), "guillotine_cintree": (15.5, 1.65, 1), "imposte_suite": (18.5, 1.6, 1)}


def vue(nom):
    """Le document est enregistré d'abord ; sans enregistrement réussi, pas de capture."""
    import System
    etat = sc.sticky[NOM + "_etat"]
    if etat["modifie"]:
        raise RuntimeError("des fenêtres ont été modifiées : plus de capture dans cette session")
    sortie = sc.sticky.get(NOM + "_sortie")
    if not sortie or not os.path.isdir(sortie):
        raise RuntimeError("dossier de sortie absent : " + str(sortie))
    x, h, cote = VUES[nom]
    fichier = os.path.join(sortie, "essai_petits_bois_avant_%s.3dm" % nom)
    if not doc.Write3dmFile(fichier, Rhino.FileIO.FileWriteOptions()) or not System.IO.FileInfo(fichier).Length:
        raise RuntimeError("document non enregistré : pas de capture")
    v = doc.Views.ActiveView
    p = v.ActiveViewport
    p.ChangeToPerspectiveProjection(True, 50.0)
    p.SetCameraLocations(rg.Point3d(x * K, 0.1 * K, h * K), rg.Point3d((x - 1.3 * cote) * K, (0.1 + 4.2 * cote) * K, (h + 0.3) * K))
    mode = Rhino.Display.DisplayModeDescription.FindByName("Rendered") or p.DisplayMode
    image = v.CaptureToBitmap(System.Drawing.Size(1000, 1000), mode)
    if image is None:
        raise RuntimeError("capture vide")
    image.Save(os.path.join(sortie, "rhino_%s.png" % nom))
    image.Dispose()
    rapport.append("%s : enregistré, puis capturé" % nom)


def poser():
    if any(True for _ in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectType.AnyObject)):
        raise RuntimeError("le document n'est pas vide : rien fait")
    controle(os.path.normpath(os.path.dirname(fenetre_petits_bois.__file__)) == os.path.join(RACINE, "rhino"), "modules d'une autre branche")
    veille.veiller()
    a = droit(0, 21)
    i1 = fenetre("deux vantaux, 1 x 3", a, 1.5, 8, forme="rectangle", l=1.2, h=2.1, allege=0.5, decoupage="grille", vantaux=2, rangs=3)
    fenetre("cintre, 2 x 4", a, 4.0, 2 * 2 * (1 + 3 * 2), forme="cintre", l=1.3, h=2.3, allege=0.4, decoupage="grille", vantaux=2, colonnes=2, rangs=4)
    fenetre("guillotine fermée, petits carreaux", a, 6.5, 2 * 2 * (2 + 3), colonnes=3, rangs=2, **UN)
    i2 = fenetre("guillotine ouverte, petits carreaux", a, 8.5, 2 * 2 * (2 + 3), colonnes=3, rangs=2, ouverture=70, **UN)
    fenetre("rond à croisillon", a, 11.0, 6, forme="rond", l=1.0, h=1.0, allege=1.0, decoupage="fixe", colonnes=2, rangs=2)
    fenetre("guillotine, les deux coulissent", a, 13.0, 0, ouverture=100, deux_chassis=True, **UN)
    fenetre("guillotine cintrée, chêne, encadrement", a, 15.5, 2 * (1 + 2 + 1 + 2), colonnes=2, rangs=2, ouverture=60, mat_cadre="chene", mat_dehors="blanc", encadrement="deux", forme="cintre",
            **dict(UN, h=2.1))
    fenetre("imposte, hauteurs à la suite", a, 18.5, 8 + 6, forme="rectangle", l=1.2, h=1.7, allege=0.5, decoupage="grille", vantaux=2, rangs=3, placement="suite", rangs_suite="2 ; 1 ; 1", imposte=0.5,
            imposte_colonnes=4)
    e = droit(5, 5)
    q = doc.Objects.AddCurve(trace(1.0, 1.6))
    i3 = G.poser_sur_courbe(doc, q, {"decoupage": "aucun", "choix": GUILLOTINE, "colonnes": 2, "ouverture": 50})
    bloc("guillotine d'après une courbe", i3, 4)
    sc.sticky[NOM + "_etat"] = {"modifie": False, "mur": a, "deux": i1, "guillotine": i2, "courbe": q, "suit": i3}
    doc.Views.Redraw()


def trace(l, h):
    return rg.PolylineCurve([rg.Point3d(x * K, 5 * K, z * K) for x, z in ((1, 0.8), (1 + l, 0.8), (1 + l, 0.8 + h), (1, 0.8 + h), (1, 0.8))])


def modifier():
    etat = sc.sticky[NOM + "_etat"]
    etat["modifie"] = True
    a, i1, i2, q, i3 = [etat[n] for n in ("mur", "deux", "guillotine", "courbe", "suit")]
    curiosity.modifier(i1, colonnes=2)
    bloc("modifiée en 2 x 3", i1, 2 * 2 * (1 + 2 * 2))
    v = volume(a)
    curiosity.modifier(i2, ouverture=30)
    r = bloc("guillotine refermée en partie", i2, 20)["fenetre"]["compartiments"][0]["guillotine"]
    controle(abs(r["monte"] - 0.3 * r["course"]) < 1e-6 and abs(volume(a) - v) < 1e-6, "ouverture changée : course ou trou")
    doc.Objects.Transform(i2, rg.Transform.Translation(0.3 * K, 0, 0), True)
    suivre()
    controle(abs(volume(a) - v) < 1e-5, "guillotine déplacée : le trou change de taille")
    doc.Objects.Replace(q, trace(1.2, 1.9))
    suivre()
    controle(abs(G.reglages(doc.Objects.FindId(i3))["l"] - 1.2) < 1e-4, "courbe changée : la fenêtre n'a pas suivi")
    bloc("guillotine, courbe changée", i3, 4)
    doc.Views.Redraw()


try:
    if PASSAGE == "poser":
        poser()
    elif PASSAGE.startswith("vue:"):
        vue(PASSAGE[4:])
    elif PASSAGE == "modifier":
        modifier()
    elif PASSAGE != "partir":
        raise RuntimeError("passage inconnu : " + PASSAGE)
except Exception:
    fautes.append(traceback.format_exc())
rapport.append("%s : %d faute(s)" % (PASSAGE, len(fautes)))
if PASSAGE == "partir":
    for _n in [n for n in sc.sticky.keys() if str(n).startswith(NOM)]:
        sc.sticky.Remove(_n) if hasattr(sc.sticky, "Remove") else sc.sticky.pop(_n)
    partir()
sc.sticky[NOM] = "\n".join(rapport + fautes)
print(sc.sticky[NOM])
