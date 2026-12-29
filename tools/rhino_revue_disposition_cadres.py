# -*- coding: utf-8 -*-
u"""Disposition « Cadres au mur » par le chemin de l'utilisateur (Rhino 8 ou 9) : commande Curiosity, sélecteur,
fenêtre d'options, OK. Cas : rectangle présélectionné, surface plane, surface plane découpée, face d'un mur en volume,
dessus d'une dalle, surface non plane (refus), rectangle désigné après coup (réponse tapée à la ligne de commande).
Un volume présélectionné en entier fait demander la face au clic : à essayer à la main.

Les fenêtres sont les vraies ; une minuterie y actionne les boutons. Les boîtes de message sont notées, pas montrées.
Tout est posé à 120 m sous le sol sur le calque « revue cadres », effacé à la fin (CURIOSITY_GARDER=1 pour garder).
Rapport et captures : travail/revue/cadres/disposition-<moteur>.txt.
Sans première ligne « #! python 3 » : IronPython. Pour Python 3 : tools/rhino_revue_disposition_cadres_py3.py."""
from __future__ import print_function, division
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

import System
import System.Drawing
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
import scriptcontext as sc
import Eto.Forms as ef

MOTEUR = "python3" if sys.version_info[0] >= 3 else "ironpython"
SORTIE = os.path.join(RACINE, "travail", "revue", "cadres")
CHOIX, NOM = "EMPRISE:cadres", "Cadres au mur"
Z0 = -120.0
lignes = []


def note(s=""):
    lignes.append(s)
    print(s)


def ecrire():
    if not os.path.isdir(SORTIE):
        os.makedirs(SORTIE)
    with io.open(os.path.join(SORTIE, "disposition-%s.txt" % MOTEUR), "w", encoding="utf-8") as f:
        f.write(u"\n".join(u"%s" % l for l in lignes) + u"\n")


def vivants(doc):
    s = rdo.ObjectEnumeratorSettings()
    s.HiddenObjects = s.LockedObjects = True
    return set(o.Id for o in doc.Objects.GetObjectList(s))


def commande(ouvertes):
    f = os.path.join(RHINO, "gdl.py")
    with io.open(f, encoding="utf-8") as s:
        source = s.read().rstrip()
    assert source.endswith("\nmain()")
    ns = {"__name__": "__main__", "__file__": f}
    source = source[:-len("main()")].replace("coding: utf-8", "")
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


def derouler(touches=None, choix=CHOIX, nom=NOM):
    """Lance la commande ; rend (étapes, erreurs, messages)."""
    etapes, erreurs, messages = [], [], []
    vues, ouvertes = [], []

    def tic(sender, e):
        try:
            for genre, w in ouvertes:
                if not w.Visible or w in vues:
                    continue
                vues.append(w)
                if genre == "Picker":
                    w.recherche.Text = nom
                    if w.entree is None or w.entree["choix"] != choix:
                        autres = [c[2] for c in w.grille.cases if c[2]["choix"] == choix]
                        if not autres:
                            erreurs.append(u"introuvable par la recherche")
                            w.Close(False)
                            return
                        w.grille.choisir(autres[0])
                    etapes.append(u"sélecteur")
                    if touches:   # réponse à la question « Emprise » qui suivra
                        Rhino.RhinoApp.SendKeystrokes(touches, True)
                    w.ok.PerformClick()
                else:
                    etapes.append(u"options")
                    w.DefaultButton.PerformClick()
                return
        except Exception:
            erreurs.append(traceback.format_exc().strip().splitlines()[-1])
            for _g, w in ouvertes:
                if w.Visible:
                    w.Close(False)

    boite = rs.MessageBox
    rs.MessageBox = lambda m, *a, **k: messages.append(u"%s" % m) or 1
    minuterie = ef.UITimer()
    minuterie.Interval = 0.1
    minuterie.Elapsed += tic
    try:
        minuterie.Start()
        commande(ouvertes)
    except Exception:
        erreurs.append(traceback.format_exc().strip())
    finally:
        minuterie.Stop()
        rs.MessageBox = boite
    return etapes, erreurs, messages


def main():
    actif = Rhino.RhinoDoc.ActiveDoc
    note(u"Disposition « Cadres au mur » (%s, Rhino %s) dans « %s », unité %s" % (
        MOTEUR, Rhino.RhinoApp.Version, actif.Name or "Sans titre", actif.ModelUnitSystem))
    d0 = sc.doc
    note(u"sc.doc à l'entrée : %s ; même document que l'actif : %s" % (
        type(d0).__name__, isinstance(d0, Rhino.RhinoDoc) and d0.RuntimeSerialNumber == actif.RuntimeSerialNumber))
    doc = actif
    k = 1.0 / Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Meters)
    avant = vivants(doc)
    blocs = set(d.Id for d in doc.InstanceDefinitions if not d.IsDeleted)
    calque = doc.Layers.FindName("revue cadres")
    ical = calque.Index if calque is not None else doc.Layers.Add("revue cadres", System.Drawing.Color.Gray)
    attr = rdo.ObjectAttributes()
    attr.LayerIndex = ical
    import gdl_picker
    memoire = gdl_picker.lire_memoire()

    def P(x, y, z):
        return rg.Point3d(x * k, y * k, (z + Z0) * k)

    def rect(x, l=4.0, h=2.5, y=0.0):
        return rg.PolylineCurve([P(x, y, 0.3), P(x + l, y, 0.3), P(x + l, y, 0.3 + h), P(x, y, 0.3 + h), P(x, y, 0.3)])

    cas = []
    cas.append((u"rectangle debout présélectionné", doc.Objects.AddCurve(rect(0.0), attr), None, None))
    srf = rg.Brep.CreatePlanarBreps(rect(6.0), 0.001 * k)[0]
    cas.append((u"surface plane debout présélectionnée", doc.Objects.AddBrep(srf, attr), None, None))
    # surface plane découpée (un trou rond) : rien ne doit être posé dans le trou
    ext = rect(12.0)
    rond = rg.Circle(rg.Plane(P(14.0, 0.0, 1.55), rg.Vector3d.XAxis, rg.Vector3d.ZAxis), 0.6 * k).ToNurbsCurve()
    troue = rg.Brep.CreatePlanarBreps([ext, rond], 0.001 * k)[0]
    cas.append((u"surface plane découpée (un trou rond) présélectionnée", doc.Objects.AddBrep(troue, attr), None, None))
    mur2 = rg.Box(rg.BoundingBox(P(18.0, 0.0, 0.0), P(22.0, 0.2, 2.8))).ToBrep()
    idm = doc.Objects.AddBrep(mur2, attr)
    face = [i for i in range(mur2.Faces.Count) if abs(mur2.Faces[i].GetBoundingBox(True).Max.Y
                                                    - mur2.Faces[i].GetBoundingBox(True).Min.Y) < 1e-6
            and mur2.Faces[i].GetBoundingBox(True).Max.Y < 0.1 * k][0]
    cas.append((u"face d'un mur en volume présélectionnée", idm, face, None))
    idr = doc.Objects.AddCurve(rect(24.0), attr)
    cas.append((u"rien de sélectionné, rectangle désigné ensuite", idr, None, "_SelID %s _Enter _Enter" % idr))
    dalle = rg.Box(rg.BoundingBox(P(36.0, 0.0, 0.0), P(40.0, 3.0, 0.25))).ToBrep()
    idd = doc.Objects.AddBrep(dalle, attr)
    dessus = [i for i in range(dalle.Faces.Count)
              if abs(dalle.Faces[i].GetBoundingBox(True).Max.Z - dalle.Faces[i].GetBoundingBox(True).Min.Z) < 1e-6
              and dalle.Faces[i].GetBoundingBox(True).Min.Z > (Z0 + 0.1) * k][0]
    cas.append((u"dessus d'une dalle en volume (face présélectionnée)", idd, dessus, None))
    bosse = rg.NurbsSurface.CreateFromCorners(P(42, 0, 0.3), P(46, 0, 0.3), P(46, 1.5, 2.8), P(42, 0, 2.8))
    cas.append((u"surface non plane présélectionnée (refus attendu)", doc.Objects.AddSurface(bosse, attr), None, None))
    sol = rg.PolylineCurve([P(30, 0, 0), P(34, 0, 0), P(34, 3, 0), P(30, 3, 0), P(30, 0, 0)])
    cas.append((u"rectangle à plat présélectionné", doc.Objects.AddCurve(sol, attr), None, None))
    # remplissage par défaut des groupes de mobilier : pièces de 8 × 6 m, 4 × 3 m et en L, à plat
    def piece(x, pts):
        return doc.Objects.AddCurve(rg.PolylineCurve([P(x + a, b, 0) for a, b in pts + pts[:1]]), attr)
    formes = [(u"8 × 6 m", [(0, 0), (8, 0), (8, 6), (0, 6)]), (u"4 × 3 m", [(0, 0), (4, 0), (4, 3), (0, 3)]),
              (u"L de 8 × 6 m", [(0, 0), (8, 0), (8, 3), (4, 3), (4, 6), (0, 6)])]
    x = 50.0
    for ch, nm, lib in (("EMPRISE:tables", u"Tables et chaises", u"tables"), ("EMPRISE:salons", u"Salons", u"salons"),
                        ("EMPRISE:vitrines", u"Bibliothèques dans une pièce", u"bibliothèques")):
        for fl, pts in formes:
            cas.append((u"%s dans une pièce de %s" % (lib, fl), piece(x, pts), None, None, ch, nm))
            x += 10.0
    doc.Views.Redraw()

    poses = []
    for un in cas:
        titre, oid, face, touches = un[:4]
        choix, nom = (un[4], un[5]) if len(un) > 4 else (CHOIX, NOM)
        note(u"")
        note(u"Cas : " + titre)
        doc.Objects.UnselectAll()
        if touches is None:
            obj = doc.Objects.FindId(oid)
            if face is None:
                obj.Select(True)
            else:
                obj.SelectSubObject(rg.ComponentIndex(rg.ComponentIndexType.BrepFace, face), True, True)
        la = vivants(doc)
        t = time.time()
        etapes, erreurs, messages = derouler(touches, choix, nom)
        nouveaux = vivants(doc) - la
        note(u"  étapes : %s ; %d objet posé ; %.1f s" % (u" > ".join(etapes) or u"aucune", len(nouveaux), time.time() - t))
        for m in messages:
            note(u"  message : " + m)
        for e in erreurs:
            note(u"  ERREUR : " + e)
        ds = sc.doc
        note(u"  sc.doc après : %s, même que l'actif : %s" % (
            type(ds).__name__, isinstance(ds, Rhino.RhinoDoc) and ds.RuntimeSerialNumber == doc.RuntimeSerialNumber))
        for i in nouveaux:
            o = doc.Objects.FindId(i)
            bb = o.Geometry.GetBoundingBox(True)
            eb = doc.Objects.FindId(oid).Geometry.GetBoundingBox(True)
            note(u"  boîte posée : x %.3f à %.3f, y %.3f à %.3f, z %.3f à %.3f m" % (
                bb.Min.X / k, bb.Max.X / k, bb.Min.Y / k, bb.Max.Y / k, bb.Min.Z / k - Z0, bb.Max.Z / k - Z0))
            note(u"  emprise     : x %.3f à %.3f, y %.3f à %.3f, z %.3f à %.3f m" % (
                eb.Min.X / k, eb.Max.X / k, eb.Min.Y / k, eb.Max.Y / k, eb.Min.Z / k - Z0, eb.Max.Z / k - Z0))
            # occurrences : chevauchements et débords, mesurés sur les cadres eux-mêmes
            if isinstance(o, rdo.InstanceObject):
                boites = []
                for so in o.InstanceDefinition.GetObjects():
                    g = so.Geometry.Duplicate()
                    g.Transform(o.InstanceXform)
                    boites.append(g.GetBoundingBox(True))
                tol = 1e-4 * k
                choc = 0
                for a in range(len(boites)):
                    for b in range(a + 1, len(boites)):
                        A, B = boites[a], boites[b]
                        if (A.Min.X < B.Max.X - tol and B.Min.X < A.Max.X - tol and A.Min.Y < B.Max.Y - tol
                                and B.Min.Y < A.Max.Y - tol and A.Min.Z < B.Max.Z - tol and B.Min.Z < A.Max.Z - tol):
                            choc += 1
                note(u"  %d éléments ; %d chevauchement(s)" % (len(boites), choc))
            poses.append(i)
    doc.Objects.UnselectAll()

    # captures
    try:
        vue = doc.Views.ActiveView
        vp = vue.ActiveViewport
        mode = Rhino.Display.DisplayModeDescription.FindByName("Rendered") or Rhino.Display.DisplayModeDescription.FindByName("Rendu")
        ancien = vp.DisplayMode
        cam, cible = vp.CameraLocation, vp.CameraTarget
        if mode is not None:
            vp.DisplayMode = mode
        for nom, c, e in (("d1-rectangle", (2.0, 0, 1.55), (2.0, -6.5, 1.6)), ("d2-surface", (8.0, 0, 1.55), (8.0, -6.5, 1.6)),
                          ("d3-face-de-mur", (20.0, 0, 1.4), (17.0, -6.0, 2.2)), ("d4-designe", (26.0, 0, 1.55), (23.0, -5.5, 2.0)),
                          ("d5-a-plat", (32.0, 1.5, 0.0), (32.0, -3.0, 5.0)),
                          ("d6-tables", (64.0, 3.0, 0.0), (64.0, -12.0, 30.0)), ("d7-salons", (94.0, 3.0, 0.0), (94.0, -12.0, 30.0)),
                          ("d8-bibliotheques", (124.0, 3.0, 0.0), (124.0, -12.0, 30.0))):
            vp.SetCameraLocations(P(*c), P(*e))
            for _k in range(3):
                vue.Redraw()
                Rhino.RhinoApp.Wait()
            bmp = vue.CaptureToBitmap(System.Drawing.Size(1500, 950))
            bmp.Save(os.path.join(SORTIE, "%s-%s.png" % (nom, MOTEUR)))
            note(u"capture %s-%s.png" % (nom, MOTEUR))
        vp.DisplayMode = ancien
        vp.SetCameraLocations(cible, cam)
    except Exception:
        note(u"captures : " + traceback.format_exc().strip().splitlines()[-1])

    if not os.environ.get("CURIOSITY_GARDER"):
        for i in vivants(doc) - avant:
            o = doc.Objects.FindId(i)
            if o is not None:
                doc.Objects.Delete(o, True, True)
        for d in [d for d in doc.InstanceDefinitions if not d.IsDeleted and d.Id not in blocs]:
            doc.InstanceDefinitions.Delete(d.Index, True, True)
        if calque is None:
            doc.Layers.Delete(ical, True)
        note(u"")
        note(u"Ménage : %d objet de la revue restant." % len(vivants(doc) - avant))
    gdl_picker.ecrire_memoire(memoire.get("categorie"), memoire.get("choix"))
    doc.Views.Redraw()


try:
    main()
except Exception:
    note(u"ERREUR " + traceback.format_exc())
ecrire()
