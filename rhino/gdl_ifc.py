#! python 3
# -*- coding: utf-8 -*-
"""
Import IFC (Rhino 8 et 9) : chaque élément du fichier devient un maillage, rangé par classe, avec ses propriétés.
Script lançable seul, sans passer par gdl.py :  ! _-RunPythonScript "<dossier Curiosity>/rhino/gdl_ifc.py"
Lecture du fichier : ifc_lecture.py (sans Rhino). Voir docs/ifc.md.
"""
from __future__ import division, print_function, absolute_import
import sys, os, time, math, importlib
d = os.path.dirname(os.path.abspath(__file__))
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
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import Rhino.Input.Custom as ric
import scriptcontext as sc
import rhinoscriptsyntax as rs
from System.Drawing import Color
import gdl_core
import ifc_lecture as lecture

TITRE = "Curiosity : import IFC"


def _pret():
    """IfcOpenShell est là, ou l'utilisateur accepte de l'installer."""
    if sys.version_info[0] < 3:
        rs.MessageBox("L'import IFC demande Rhino 8 ou Rhino 9 : la bibliothèque qui lit l'IFC n'existe pas "
                      "pour Rhino 7.", 48, TITRE)
        return False
    try:
        lecture.charger()
        return True
    except ImportError as e:
        print("Import IFC : %s" % e)
    if rs.MessageBox("La lecture des fichiers IFC demande IfcOpenShell, une bibliothèque libre (licence LGPL).\n\n"
                     "La télécharger maintenant depuis pypi.org ? Environ 60 Mo, 210 Mo une fois installée, dans :\n%s\n\n"
                     "Rhino ne répond pas pendant le téléchargement." % lecture.dossier_paquet(), 4 | 32, TITRE) != 6:
        return False
    print("Import IFC : téléchargement d'IfcOpenShell...")
    Rhino.RhinoApp.Wait()
    ok, message = lecture.installer()
    if ok:
        importlib.invalidate_caches()
        try:
            lecture.charger()
            return True
        except ImportError as e:
            message = str(e)
    print(message)
    rs.MessageBox("IfcOpenShell n'a pas pu être installé. Le détail est dans l'historique de commande.", 48, TITRE)
    return False


def _reglages():
    """Les deux réglages, dans la ligne de commande. Rend (classes ignorées, par étage) ou None."""
    ignorer, par_etage = lecture.IGNORER, False
    while True:
        go = ric.GetOption()
        go.SetCommandPrompt("Import IFC, classes ignorées : %s. Entrée pour lancer" % (", ".join(ignorer) or "aucune"))
        go.AcceptNothing(True)
        i_etage = go.AddOption("ParEtage", "Oui" if par_etage else "Non")
        i_ignorer = go.AddOption("Ignorer")
        r = go.Get()
        if r == Rhino.Input.GetResult.Nothing:
            return ignorer, par_etage
        if r != Rhino.Input.GetResult.Option:
            return None
        if go.OptionIndex() == i_etage:
            par_etage = not par_etage
        elif go.OptionIndex() == i_ignorer:
            gs = ric.GetString()
            gs.SetCommandPrompt("Classes à ignorer, séparées par des virgules")
            gs.SetDefaultString(",".join(ignorer))
            if gs.GetLiteralString() == Rhino.Input.GetResult.String:
                ignorer = lecture.lire_classes(gs.StringResult())


class _Calques(object):
    """Calques emboîtés, créés à la demande. Un second import du même fichier prend un nouveau nom."""
    def __init__(self, doc, fichier):
        self.doc, self.index, self.crees = doc, {}, []
        base = "IFC - " + fichier.replace("::", " - ")
        self.racine, n = base, 2
        while doc.Layers.FindByFullPath(self.racine, -1) >= 0:
            self.racine, n = "%s (%d)" % (base, n), n + 1

    def trouver(self, chemin):
        if chemin not in self.index:
            calque = rdo.Layer()
            calque.Name = chemin[-1]
            if len(chemin) > 1:
                calque.ParentLayerId = self.doc.Layers[self.trouver(chemin[:-1])].Id
            i = self.doc.Layers.Add(calque)
            if i < 0:
                raise RuntimeError("Calque refusé par Rhino : " + "::".join(chemin))
            self.index[chemin] = i
            self.crees.append(self.doc.Layers[i].Id)
        return self.index[chemin]


def _maillage(e, k):
    m = rg.Mesh()
    m.Vertices.UseDoublePrecisionVertices = True
    for x, y, z in e["sommets"].tolist():
        m.Vertices.Add(rg.Point3d(x * k, y * k, z * k))
    for a, b, c in e["faces"].tolist():
        m.Faces.AddFace(a, b, c)
    m.Unweld(math.radians(20), True)  # arêtes vives à l'affichage
    m.Normals.ComputeNormals()
    m.Compact()
    return m


def importer(chemin, ignorer=lecture.IGNORER, par_etage=False, avancement=True):
    """Importe sans rien demander. Rend un bilan : objets, calques (identifiants), classes, ecartes..."""
    doc, debut = sc.doc, time.time()
    fichier = lecture.ouvrir(chemin)
    produits, ecartes = lecture.trier(fichier, ignorer)
    k = gdl_core.unit_factor(doc)
    calques = _Calques(doc, os.path.splitext(os.path.basename(chemin))[0])
    bilan = {"objets": [], "calques": calques.crees, "classes": {}, "ecartes": ecartes, "demandes": len(produits),
             "racine": calques.racine, "refuses": 0, "interrompu": False, "distance": 0.0}
    dessin = doc.Views.RedrawEnabled
    doc.Views.RedrawEnabled = False
    if avancement:
        Rhino.UI.StatusBar.ShowProgressMeter(0, 100, "Import IFC", True, True)
    try:
        for n, e in enumerate(lecture.elements(fichier, produits)):
            if avancement and n % 25 == 0:
                Rhino.UI.StatusBar.UpdateProgressMeter(int(e["avancement"]), True)
                if sc.escape_test(False):
                    bilan["interrompu"] = True
                    break
            a = rdo.ObjectAttributes()
            a.LayerIndex = calques.trouver(lecture.chemin_calque(e, calques.racine, par_etage))
            a.Name = e["nom"]
            if e["couleur"]:
                a.ColorSource = rdo.ObjectColorSource.ColorFromObject
                a.ObjectColor = Color.FromArgb(*e["couleur"])
            for cle, valeur in lecture.textes(e):
                a.SetUserString(cle, valeur)
            oid = doc.Objects.AddMesh(_maillage(e, k), a)
            if str(oid) == "00000000-0000-0000-0000-000000000000":
                bilan["refuses"] += 1
                continue
            bilan["objets"].append(oid)
            bilan["classes"][e["classe"]] = bilan["classes"].get(e["classe"], 0) + 1
            bilan["distance"] = max(bilan["distance"], float(abs(e["sommets"][0][:2]).max()))
    finally:
        if avancement:
            Rhino.UI.StatusBar.HideProgressMeter()
        doc.Views.RedrawEnabled = dessin
        doc.Views.Redraw()
    bilan["duree"] = time.time() - debut
    return bilan


def _compte(d):
    return ", ".join("%s %d" % (c, d[c]) for c in sorted(d)) or "rien"


def rapport(b):
    print("Import IFC : %d objets en %.1f s sur le calque « %s »." % (len(b["objets"]), b["duree"], b["racine"]))
    print("  " + _compte(b["classes"]))
    if b["ecartes"]:
        print("  Classes ignorées : " + _compte(b["ecartes"]))
    if b["interrompu"]:
        print("  Import interrompu : le modèle est incomplet.")
    else:
        manque = b["demandes"] - len(b["objets"])
        if manque:
            print("  %d éléments sans volume ou non convertis (axes, annotations, géométrie non lue)." % manque)
    if b["distance"] > lecture.LOIN:
        print("  Attention : modèle à %.0f km de l'origine (fichier géoréférencé). Rhino affiche mal si loin ; "
              "déplacer le modèle vers l'origine." % (b["distance"] / 1000))


def main():
    if not _pret():
        return
    chemin = rs.OpenFileName(TITRE, "Fichiers IFC (*.ifc)|*.ifc||")
    if not chemin:
        return
    choix = _reglages()
    if choix is None:
        return
    print("Import IFC : lecture de %s..." % os.path.basename(chemin))
    Rhino.RhinoApp.Wait()
    try:
        b = importer(chemin, *choix)
    except Exception as e:  # fichier abîmé, schéma inconnu : un message, pas une trace
        print("Import IFC : %s: %s" % (type(e).__name__, e))
        rs.MessageBox("L'import s'est arrêté sur une erreur ; le modèle est absent ou incomplet. Le détail est dans l'historique de commande.", 48, TITRE)
        return
    rapport(b)


if __name__ == "__main__":
    main()
