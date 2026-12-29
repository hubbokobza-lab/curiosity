# -*- coding: utf-8 -*-
u"""Pose chaque meuble par le chemin de l'utilisateur (Rhino 8 ou 9, document VIDE) : commande Curiosity, sélecteur,
recherche du nom, bouton Poser, fenêtre d'options, bouton OK, pose.

Les fenêtres et leurs gestionnaires sont les vrais ; une minuterie y actionne les boutons. Seules les deux questions de la
ligne de commande (point, direction) sont remplacées par des réponses fixes : une question restée ouverte bloquerait Rhino.
C'est ce chemin, et non spec() ni curiosity.poser, qui fermait Rhino en 0.5.0.
Rapport : sc.sticky["curiosity_pose_rapport"] ou à côté du paquet, pose_selecteur.txt. Efface ce qu'il a posé, par identifiants.
Sans première ligne « #! python 3 » : Rhino 8 et 9 le lancent avec IronPython, le moteur de Rhino 7. Pour Python 3, le lancer
depuis un fichier qui commence par « #! python 3 » et l'exécute.
Lancer :  _-RunPythonScript ".../tools/rhino_pose_selecteur.py" """
from __future__ import print_function
import io
import os
import sys
import time
import traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RHINO = os.path.join(RACINE, "rhino")
for _p in (RHINO, RACINE):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

import Rhino
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
import scriptcontext as sc
import Eto.Forms as ef

doc = Rhino.RhinoDoc.ActiveDoc
sc.doc = doc


def vivants():
    s = rdo.ObjectEnumeratorSettings()
    s.HiddenObjects = s.LockedObjects = True
    return set(o.Id for o in doc.Objects.GetObjectList(s))


def commande(ouvertes):
    """Le même fichier que la commande Curiosity ; les deux fenêtres sont notées à leur création, sans rien y changer."""
    f = os.path.join(RHINO, "gdl.py")
    with io.open(f, encoding="utf-8") as s:
        source = s.read().rstrip()
    assert source.endswith("\nmain()")
    ns = {"__name__": "__main__", "__file__": f}
    source = source[:-len("main()")].replace("coding: utf-8", "")   # Python 2 refuse cette ligne dans un texte déjà décodé
    exec(compile(source, f, "exec"), ns)

    def noter(genre, classe):
        def creer(*a):
            w = classe(*a)
            ouvertes.append((genre, w))
            return w
        return creer
    ns["gdl_picker"].Picker = noter("Picker", ns["gdl_picker"].Picker)
    ns["gdl_core"].OptionsDialog = noter("OptionsDialog", ns["gdl_core"].OptionsDialog)
    ns["main"]()


def poser(choix, nom):
    """Déroule le chemin complet ; rend (identifiants posés, étapes vues, erreurs signalées)."""
    etapes, erreurs = [], []

    def tic(sender, e):
        try:
            for genre, w in ouvertes:
                if not w.Visible or w in vues:
                    continue
                vues.append(w)
                if genre == "Picker":
                    w.recherche.Text = nom
                    if w.entree is None or w.entree["choix"] != choix:   # nom porté par plusieurs entrées
                        autres = [c[2] for c in w.grille.cases if c[2]["choix"] == choix]
                        if not autres:
                            erreurs.append("introuvable par la recherche « %s »" % nom)
                            w.Close(False)
                            return
                        w.grille.choisir(autres[0])
                    etapes.append("sélecteur")
                    w.ok.PerformClick()
                else:
                    etapes.append("options" if getattr(w.view, "pieces", None) or w.view.lines else "options sans aperçu")
                    w.DefaultButton.PerformClick()
                return
        except Exception:
            erreurs.append(traceback.format_exc().strip().splitlines()[-1])
            for _g, w in ouvertes:          # ne jamais laisser une fenêtre modale ouverte
                if w.Visible:
                    w.Close(False)

    vues, ouvertes = [], []
    import gdl_garde
    journal = gdl_garde.journal()
    taille = os.path.getsize(journal) if os.path.exists(journal) else 0
    avant, point = vivants(), rs.GetPoint
    reponses = [Rhino.Geometry.Point3d(0, 0, 0), None]
    minuterie = ef.UITimer()
    minuterie.Interval = 0.1
    minuterie.Elapsed += tic
    rs.GetPoint = lambda *a, **k: reponses.pop(0) if reponses else None
    try:
        minuterie.Start()
        commande(ouvertes)
    except Exception:
        erreurs.append(traceback.format_exc().strip().splitlines()[-1])
    finally:
        minuterie.Stop()
        rs.GetPoint = point
    if (os.path.getsize(journal) if os.path.exists(journal) else 0) != taille:
        erreurs.append("une erreur a été écrite dans %s" % journal)
    return vivants() - avant, etapes, erreurs


def main():
    if vivants():
        print("Ouvrir un document vide : celui-ci contient des objets.")
        return
    import gdl_catalogue as cat
    import gdl_mobilier as mo
    import gdl_mobilier_pieces as mp
    import gdl_picker
    memoire, blocs = gdl_picker.lire_memoire(), set(d.Id for d in doc.InstanceDefinitions if not d.IsDeleted)
    pieces = dict((x.PREFIX + c, p) for x in (mo, mp) for c, p in x.PIECES.items())
    liste = [e for e in cat.entrees(mp.familles(), pieces) if e["pose"] == cat.POINT]
    liste = liste[:int(sc.sticky.get("curiosity_pose_combien") or len(liste))]
    rapport, bons = [], 0
    for e in liste:
        t = time.time()
        ids, etapes, erreurs = poser(e["choix"], e["nom"])
        ok = len(ids) == 1 and etapes == ["sélecteur", "options"] and not erreurs
        bons += ok
        rapport.append("%s %s | %s | %d posé | %.1f s %s" % ("OK  " if ok else "RATÉ", e["choix"], " > ".join(etapes), len(ids),
                                                             time.time() - t, " ; ".join(erreurs)))
        for i in ids:
            doc.Objects.Purge(doc.Objects.FindId(i))
    for d in [d for d in doc.InstanceDefinitions if not d.IsDeleted and d.Id not in blocs]:
        doc.InstanceDefinitions.Delete(d.Index, True, True)
    gdl_picker.ecrire_memoire(memoire.get("categorie"), memoire.get("choix"))
    rapport.append("%d sur %d posés par le sélecteur (Rhino %s)" % (bons, len(liste), Rhino.RhinoApp.Version))
    sortie = sc.sticky.get("curiosity_pose_rapport") or os.path.join(RACINE, "pose_selecteur.txt")
    with io.open(sortie, "w", encoding="utf-8") as f:
        f.write("\n".join(rapport) + "\n")
    print(rapport[-1])


main()
