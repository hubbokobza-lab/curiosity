# -*- coding: utf-8 -*-
"""Garde-corps par les vraies fenêtres (Rhino 8 ou 9) : commande Curiosity, sélecteur, bouton Poser, fenêtre d'options, OK ;
puis l'objet sélectionné est rouvert et son réglage « Sur une courbe » changé. Une minuterie actionne les boutons ; la
question « Courbe du garde-corps » reçoit la courbe d'essai.

Lancer : _-RunPythonScript ".../tools/rhino_essai_garde_corps_fenetre.py"
Travaille dans un document sans fenêtre, fermé à la fin. Rapport : travail/revue/garde-corps-courbe/fenetre.txt
"""
from __future__ import print_function
import io, json, os, subprocess, sys, time, traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RHINO = os.path.join(RACINE, "rhino")
for _p in (RHINO, RACINE):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)
for m in list(sys.modules):
    if m == "gdl" or m.startswith(("gdl.", "gdl_", "garde_corps")):
        del sys.modules[m]

import Rhino
import Rhino.Geometry as rg
import rhinoscriptsyntax as rs
import scriptcontext as sc
import Eto.Forms as ef

SORTIE = os.path.join(RACINE, "travail", "revue", "garde-corps-courbe")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
journal = []
_avant = sc.doc
doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
sc.doc = doc


def w(t):
    journal.append(t)
    with io.open(os.path.join(SORTIE, "fenetre_ipy.txt" if sys.platform == "cli" else "fenetre.txt"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(journal) + u"\n")


def commande(ouvertes):
    f = os.path.join(RHINO, "gdl.py")
    with io.open(f, encoding="utf-8") as s:
        source = s.read().rstrip()
    assert source.endswith("\nmain()")
    ns = {"__name__": "__main__", "__file__": f}
    exec(compile(source[:-len("main()")].replace("coding: utf-8", ""), f, "exec"), ns)

    def noter(genre, classe):
        def creer(*a):
            fen = classe(*a)
            ouvertes.append((genre, fen))
            return fen
        return creer
    ns["gdl_picker"].Picker = noter("Picker", ns["gdl_picker"].Picker)
    ns["gdl_core"].OptionsDialog = noter("OptionsDialog", ns["gdl_core"].OptionsDialog)
    sc.doc = doc
    ns["main"]()


def derouler(changements, choix=None, courbe=None, image=None):
    """Une commande complète. changements : {réglage: valeur} mis dans les champs de la fenêtre d'options."""
    import gdl_garde
    log = gdl_garde.journal()
    taille = os.path.getsize(log) if os.path.exists(log) else 0
    ouvertes, vues, faits = [], {}, []

    def tic(sender, e):
        try:
            for genre, fen in ouvertes:
                if not fen.Visible:
                    continue
                n = vues[id(fen)] = vues.get(id(fen), 0) + 1
                if genre == "Picker":
                    if n == 1:
                        fen.recherche.Text = "Garde-corps"
                        cases = [c[2] for c in fen.grille.cases if c[2]["choix"] == choix]
                        if not cases:
                            raise ValueError("entrée absente du sélecteur : " + choix)
                        fen.grille.choisir(cases[0])
                        faits.append("sélecteur")
                        fen.ok.PerformClick()
                    return
                champs = dict((p.name, p) for _t, ps in fen.tabs for p in ps if p.kind != "title")
                if n == 1:
                    p = champs["sur_courbe"]
                    faits.append(u"options (« %s », %d × %d)" % (p.options[fen.ctrl["sur_courbe"].SelectedIndex][1], fen.Width, fen.Height))
                    for nom, v in changements.items():
                        c = fen.ctrl[nom]
                        if champs[nom].kind == "choice":
                            c.SelectedIndex = [o[0] for o in champs[nom].options].index(v)
                        else:
                            c.Value = v
                elif n == 12:          # l'aperçu a eu le temps de se refaire
                    faits.append("aperçu %s" % ("plein" if getattr(fen.view, "pieces", None) or fen.view.lines else "VIDE"))
                    if image and sys.platform != "cli":
                        b = fen.Bounds
                        subprocess.call(["screencapture", "-x", "-R%d,%d,%d,%d" % (b.X, b.Y, b.Width, b.Height), os.path.join(SORTIE, image)])
                elif n == 14:
                    fen.DefaultButton.PerformClick()
                return
        except Exception:
            faits.append("ERREUR " + traceback.format_exc())
            for _g, fen in ouvertes:
                if fen.Visible:
                    fen.Close(False)

    demande = rs.GetObject
    rs.GetObject = lambda *a, **k: courbe
    minuterie = ef.UITimer()
    minuterie.Interval = 0.1
    minuterie.Elapsed += tic
    try:
        minuterie.Start()
        commande(ouvertes)
    except Exception:
        faits.append("ERREUR " + traceback.format_exc())
    finally:
        minuterie.Stop()
        rs.GetObject = demande
    if (os.path.getsize(log) if os.path.exists(log) else 0) != taille:
        faits.append("ERREUR écrite dans %s" % log)
    return faits


def main():
    k = 100.0
    P = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
    crv = rg.Curve.CreateInterpolatedCurve([P(0, 0), P(2, 1.5), P(4, -.5), P(6, 1)], 3)
    motif = [rg.Box(rg.Plane.WorldXY, rg.Interval(a * k, b * k), rg.Interval(-1, 1), rg.Interval(c * k, d * k)).ToBrep()
             for a, b, c, d in [(0, 1, 0, .1), (0, 1, .7, .8), (.4, .6, .1, .7)]]
    doc.InstanceDefinitions.Add("Motif", "", rg.Point3d.Origin, motif)
    cid = doc.Objects.AddCurve(crv)
    essais = [("pose par le sélecteur", {}, "GARDE-CORPS:Panneaux", "suivre", "Panneau"),
              ("rouvert, facettes", {"sur_courbe": "facettes"}, None, "facettes", "Panneau"),
              ("rouvert sans rien changer", {}, None, "facettes", "Panneau"),
              ("rouvert, suivre, bloc du dessin en panneau", {"sur_courbe": "suivre", "panneau_src": "bloc:Motif"}, None, "suivre", "Motif cintr")]
    rates = 0
    for i, (titre, changements, choix, attendu, element) in enumerate(essais):
        t = time.time()
        rs.UnselectAllObjects()
        poses = [o for o in doc.Objects if not o.IsDeleted and o.Attributes.GetUserString("GDL_ID") == "GARDE-CORPS"]
        if choix is None:
            rs.SelectObject(poses[0].Id)
        faits = derouler(changements, choix, cid, "fenetre_%d.png" % i)
        poses = [o for o in doc.Objects if not o.IsDeleted and o.Attributes.GetUserString("GDL_ID") == "GARDE-CORPS"]
        v = json.loads(poses[0].Attributes.GetUserString("GDL_PARAMS")) if poses else {}
        elements = set(o.InstanceDefinition.Name for o in poses[0].InstanceDefinition.GetObjects()) if poses else set()
        ok = len(poses) == 1 and v.get("sur_courbe") == attendu and not any("ERREUR" in f or "VIDE" in f for f in faits) \
            and any(element in n for n in elements) and poses[0].Attributes.GetUserString("Curiosity courbe") == str(cid)
        rates += not ok
        w(u"%s %s : %s | réglage enregistré « %s », %d objet(s), %d éléments, %.1f s" % (
            "OK  " if ok else u"RATÉ", titre, u" > ".join(faits), v.get("sur_courbe"), len(poses),
            len(poses[0].InstanceDefinition.GetObjects()) if poses else 0, time.time() - t))
    w(u"fin : %d raté(s)" % rates)


memoire = None
try:
    import gdl_picker
    memoire = gdl_picker.lire_memoire()
    main()
except Exception:
    w(u"ERREUR\n" + traceback.format_exc())
finally:
    if memoire:
        gdl_picker.ecrire_memoire(memoire.get("categorie"), memoire.get("choix"))
    sc.doc = _avant
    doc.Dispose()
