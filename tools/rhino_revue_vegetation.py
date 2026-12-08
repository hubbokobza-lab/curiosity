#! python 3
# -*- coding: utf-8 -*-
"""Revue de la végétation dans Rhino, à lancer par _-RunPythonScript (aucune fenêtre, aucun clic).

Pose, loin de l'origine et sur un calque à lui, des planches (essences x trois niveaux de détail),
un sujet isolé aux trois saisons, un alignement sur une courbe avec hauteur modulée, la
semis de trois essences mêlées dans une courbe fermée, un massif sur une surface en
relief avec densité modulée. Enregistre les captures et les mesures (faces, temps) dans
travail/revue/vegetation/, puis retire tout (objets, blocs, calque) et rend la vue.
Une erreur est écrite dans travail/revue/vegetation/erreur.txt."""
from __future__ import division, print_function, absolute_import
import sys, os, time, io, math, traceback
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
for nom in list(sys.modules):
    if nom.startswith("gdl"):
        del sys.modules[nom]
SORTIE = os.path.join(RACINE, "travail", "revue", "vegetation")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
X0, Y0 = -4000.0, -4000.0   # mètres : loin de tout, du côté des x négatifs (x < -50 m)


def ecrire(nom, texte):
    with io.open(os.path.join(SORTIE, nom), "w", encoding="utf-8") as f:
        f.write(texte if isinstance(texte, type(u"")) else texte.decode("utf-8"))


def revue():
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import System
    import gdl_core as core
    import gdl_modulation as M
    import gdl_vegetation_formes as V
    import gdl_vegetation as G

    doc = sc.doc
    k = core.unit_factor(doc)
    journal = []

    def dire(t):
        print(t)
        journal.append(t)
    dire(u"Revue végétation (%s, Rhino %s) dans « %s », unité %s" % (
        MOTEUR, Rhino.RhinoApp.Version, doc.Name or "Sans titre", core.unit_label(doc)))
    avant_objets = set(o.Id for o in doc.Objects)
    avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    calque = rdo.Layer()
    calque.Name = "revue vegetation"
    ic = doc.Layers.Add(calque)
    if ic < 0:
        ic = doc.Layers.FindByFullPath("revue vegetation", -1)
    attr = rdo.ObjectAttributes()
    attr.LayerIndex = ic

    vue = None
    for v in doc.Views:
        if v.ActiveViewport.IsPerspectiveProjection:
            vue = v
            break
    vue = vue or doc.Views.ActiveView
    vp = vue.ActiveViewport
    camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
    mode = None
    for dm in Rhino.Display.DisplayModeDescription.GetDisplayModes():
        if dm.EnglishName == "Shaded":
            mode = dm

    def capture(nom, ids, direction=(-0.45, -1.0, 0.42)):
        boite = rg.BoundingBox.Empty
        for i in ids:
            o = doc.Objects.FindId(i)
            if o is not None:
                boite.Union(o.Geometry.GetBoundingBox(True))
        if not boite.IsValid:
            dire(u"   capture %s : rien à voir" % nom)
            return
        c = boite.Center
        d = rg.Vector3d(direction[0], direction[1], direction[2])
        d.Unitize()
        vp.Camera35mmLensLength = 150.0   # longue focale : peu de perspective, les rangs se lisent
        vp.SetCameraLocations(c, c + d * boite.Diagonal.Length * 6.0)
        vp.ZoomBoundingBox(boite)
        vue.Redraw()
        chemin = os.path.join(SORTIE, "%s_%s.png" % (nom, MOTEUR))
        taille = System.Drawing.Size(1500, 900)
        bmp = vue.CaptureToBitmap(taille, mode) if mode is not None else vue.CaptureToBitmap(taille)
        bmp.Save(chemin)
        dire(u"   capture : %s" % os.path.basename(chemin))

    def instance(defn, x, y, z=0.0):
        return doc.Objects.AddInstanceObject(defn.Index, rg.Transform.Translation((X0 + x) * k, (Y0 + y) * k, z * k), attr)

    erreur = None
    try:
        # ---- 0. fenêtre d'options : construite sans être affichée (onglets, aperçu, changement d'essence)
        try:
            import gdl_modulation_fenetre as MF
            sp = G.spec("chene")
            tabs = list(sp["tabs"]) + [t for t in [MF.onglet(sp)] if t]
            vals = core.defaults_of(sp["tabs"], sp["general"])
            vals["supports"] = [{"type": "points", "pts": [[0, 0, 0]]}]
            dlg = core.OptionsDialog(sp["dialog_title"], sp["general"], tabs, vals, k, core.unit_label(doc),
                                     sp["constrain"], sp["build"], None)
            dire(u"Fenêtre : onglets %s ; aperçu %d lignes ; cibles de modulation %s" % (
                [t for t, _p in tabs], len(dlg.view.lines), [c[0] for c in G.cibles(vals)[0][2]]))
            dlg.ctrl["espece"].SelectedIndex = 1
            dlg.changed = "espece"
            dlg._refresh(None, None)
            v2 = dlg.values
            dire(u"   essence changée -> %s, hauteur %.1f m, écart %.1f m, densité %.2f pour 100 m², supports gardés : %s" % (
                v2["espece"], v2["hauteur"], v2["entraxe"], v2["densite"], "supports" in v2))
            dlg.timer.Stop()
            dlg.Dispose()
        except Exception:
            dire(u"   FENÊTRE : " + traceback.format_exc())

        # ---- 1. mesures : toutes les essences, trois détails, quatre variantes
        lignes = [u"| Essence | Genre | Détail | Faces (pire des 4 variantes) | Plafond | Temps par variante |",
                  u"|---|---|---|---|---|---|"]
        t_tout = time.time()
        for cle in V.ORDRE:
            for detail, _lab in V.DETAILS:
                ds = G.variantes(doc, cle, detail, 4)
                st = [G.STATS[d.Name] for d in ds if d.Name in G.STATS]
                faces = max(s[0] for s in st)
                lignes.append(u"| %s | %s | %s | %d | %d | %.0f ms |" % (
                    V.ESPECES[cle]["nom"], V.ESPECES[cle]["genre"], detail, faces, V.plafond(cle, detail),
                    1000.0 * sum(s[1] for s in st) / len(st)))
                if faces > V.plafond(cle, detail):
                    dire(u"   HORS PLAFOND : %s %s" % (cle, detail))
        dire(u"Mesures : %d blocs générés en %.1f s" % (len(G.STATS), time.time() - t_tout))
        ecrire("mesures_%s.md" % MOTEUR, u"\n".join(lignes) + u"\n")

        # ---- 2. planches : une colonne par essence, un rang par niveau de détail (silhouette devant)
        def planche(nom, cles, y):
            ids, x = [], 0.0
            pas_y = max(max(V.ESPECES[c]["envergure"] * 1.25, V.ESPECES[c]["hauteur"] * 1.5) for c in cles)
            for cle in cles:
                env = V.ESPECES[cle]["envergure"]
                x += env * 0.65
                for r, (detail, _lab) in enumerate(V.DETAILS):
                    ds = G.variantes(doc, cle, detail, 4)
                    ids.append(instance(ds[0], x, y + r * pas_y))
                x += env * 0.65
            capture(nom, ids, (-0.25, -1.0, 0.75))
            return ids
        planche("arbres_1", ["chene", "bouleau", "pin_parasol", "palmier"], 0.0)
        planche("arbres_2", ["peuplier", "tilleul_rue", "cypres"], 150.0)
        planche("arbustes", ["erable_japon", "olivier", "amelanchier", "laurier_tin"], 300.0)
        planche("touffes_1", ["miscanthus", "lavande", "fougere", "hortensia"], 350.0)
        planche("touffes_2", ["stipa", "hosta", "buis", "gaura", "prairie", "pelouse"], 370.0)

        # ---- 3. variantes : les quatre variantes d'un chêne, détail complet
        ids = [instance(d, 15.0 * i, 400.0) for i, d in enumerate(G.variantes(doc, "chene", "complet", 4))]
        capture("variantes_chene", ids)

        def plantation(cle, objets, reglages, nom, direction=(-0.45, -1.0, 0.42)):
            spec = G.spec(cle)
            values = core.defaults_of(spec["tabs"], spec["general"])
            values.update(reglages)
            supports, refus = G.lire_supports(doc, objets)
            for r in refus:
                dire(u"   refus : %s" % r)
            o = G._origine(supports)
            values["supports"] = G._deplacer(supports, o)
            values = spec["constrain"](values)
            t0 = time.time()
            idx, defname, bilan = G.definition(doc, spec, values)
            a = attr.Duplicate()
            core._tag(a, spec, values)
            oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), a)
            bb = doc.Objects.FindId(oid).Geometry.GetBoundingBox(True)
            dire(u"%s : %d sujets, %d essences, %d blocs de variantes, %d faces au plus par bloc, %.2f s ; "
                 u"point le plus bas %.3f m ; %s" % (nom, bilan["sujets"], bilan["essences"], bilan["blocs"],
                                                     bilan["faces_bloc"], time.time() - t0, bb.Min.Z / k,
                                                     bilan["bornes"] or u"aucune valeur bornée"))
            capture(nom, [oid] + list(objets), direction)
            return oid, values

        def P3(x, y, z=0.0):
            return rg.Point3d((X0 + x) * k, (Y0 + y) * k, z * k)

        # ---- 4. sujets isolés sur trois points
        pts = [doc.Objects.AddPoint(P3(20.0 * i, 500.0), attr) for i in range(3)]
        plantation("chene", pts, {"detail": "complet", "taille_v": 0}, "points_chene")
        pt = [doc.Objects.AddPoint(P3(0.0, 540.0), attr)]
        plantation("chene", pt, {"detail": "complet", "saison": "hiver"}, "chene_hiver")
        pt = [doc.Objects.AddPoint(P3(0.0, 580.0), attr)]
        plantation("erable_japon", pt, {"detail": "complet", "saison": "automne"}, "erable_automne")

        # ---- 5. alignement sur une courbe, hauteur modulée par une rampe (du simple au double)
        crv = rg.Curve.CreateInterpolatedCurve([P3(0, 600), P3(25, 612), P3(50, 598), P3(75, 610)], 3)
        cid = doc.Objects.AddCurve(crv, attr)
        rampe = dict(M.nouveau_module("rampe"), nom="Rampe")
        lien = dict(M.nouveau_lien("Rampe", G.ROLE, "hauteur"), profondeur=6.0, decalage=-2.0)
        plantation("tilleul_rue", [cid], {"detail": "intermediaire", "entraxe": 6.0,
                                          "modulation": {"actif": 1, "modules": [rampe], "liens": [lien]}},
                   "alignement_hauteur_modulee")
        # courbure modulée : du port raide au port retombant (blocs par pas de 0,5)
        crv2 = rg.LineCurve(P3(0, 650), P3(60, 650))
        cid2 = doc.Objects.AddCurve(crv2, attr)
        lien = dict(M.nouveau_lien("Rampe", G.ROLE, "courbure"), profondeur=2.0, decalage=-1.0)
        plantation("miscanthus", [cid2], {"detail": "complet", "entraxe": 7.5, "rotation": 0, "taille_v": 0, "hauteur": 6.0,
                                       "modulation": {"actif": 1, "modules": [rampe], "liens": [lien]}},
                   "alignement_courbure_modulee")

        # ---- 6. démonstration : semis de trois essences dans une courbe fermée
        contour = rg.Curve.CreateInterpolatedCurve(
            [P3(0, 700), P3(7, 698), P3(11, 703), P3(8, 708), P3(2, 707), P3(0, 700)], 3)
        ctid = doc.Objects.AddCurve(contour, attr)
        plantation("lavande", [ctid], {"detail": "intermediaire", "densite": 220.0, "distance": 0.4, "taille_v": 25,
                                       "espece_b": "stipa", "part_b": 35, "espece_c": "miscanthus", "part_c": 20},
                   "melange_trois_essences", (-0.3, -1.0, 0.55))

        # ---- 6 bis. éléments déclarés à la disposition dans une emprise (gdl_disposer lit DISPOSABLES)
        dire(u"DISPOSABLES : %d éléments" % len(G.DISPOSABLES))
        for e in G.DISPOSABLES:
            t0 = time.time()
            A, B, Z = e["tailles"][0]
            geos = e["objet"]({"A": A, "B": B, "ZZYZX": Z}, dict(e["reglages"]))
            bb = rg.BoundingBox.Empty
            for g_, _c, _k in geos:
                bb.Union(g_.GetBoundingBox(True))
            dire(u"   %s : %d maillages, %d faces, haut de %.2f m (demandé %.2f), %.0f ms" % (
                e["libelle"], len(geos), sum(g_.Faces.Count for g_, _c, _k in geos),
                bb.Max.Z - bb.Min.Z, Z, 1000.0 * (time.time() - t0)))
        try:
            import gdl_disposer
            noms = [n for n, _l in gdl_disposer.choix()] if hasattr(gdl_disposer, "choix") else list(gdl_disposer.registre())
            dire(u"gdl_disposer voit %d éléments, dont végétation : %s" % (
                len(noms), any(u"Lavande" in n for n in noms)))
        except Exception:
            dire(u"gdl_disposer : " + traceback.format_exc())

        # ---- 7. massif sur une surface en relief, densité modulée (attracteur)
        pts_s = []
        for j in range(7):
            for i in range(9):
                pts_s.append(P3(i * 5.0, 760.0 + j * 5.0, 2.0 * math.sin(i * 0.7) * math.cos(j * 0.6)))
        srf = rg.NurbsSurface.CreateThroughPoints(pts_s, 7, 9, 3, 3, False, False)
        # CreateThroughPoints(points, uCount, vCount, ...) : u = j, v = i
        sid = doc.Objects.AddSurface(srf, attr)
        att = dict(M.nouveau_module("attracteur"), nom="Attracteur", x=20.0, y=15.0, z=0.0, rayon=22.0)
        lien = dict(M.nouveau_lien("Attracteur", G.ROLE, "densite"), profondeur=2.0, decalage=-0.9)
        plantation("bouleau", [sid], {"detail": "intermediaire", "densite": 5.0, "distance": 2.5,
                                      "espece_b": "amelanchier", "part_b": 30, "espece_c": "miscanthus", "part_c": 30,
                                      "modulation": {"actif": 1, "modules": [att], "liens": [lien]}},
                   "massif_surface", (-0.35, -1.0, 0.6))
        # refus : une surface verticale
        mur = doc.Objects.AddSurface(rg.NurbsSurface.CreateFromCorners(P3(0, 900), P3(5, 900), P3(5, 900, 3), P3(0, 900, 3)), attr)
        sup, refus = G.lire_supports(doc, [mur])
        dire(u"surface verticale : %d support, refus : %s" % (len(sup), refus))

        # ---- 8. même réglages -> même bloc ; ménage des variantes inutilisées
        n_defs = len([d for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted])
        dire(u"Blocs dans le modèle pendant la revue : %d (dont %d avant)" % (n_defs, len(avant_defs)))

    except Exception:
        erreur = traceback.format_exc()
        dire(erreur)

    # ---- nettoyage
    vp.SetCameraLocations(camera[1], camera[0])
    vp.Camera35mmLensLength = camera[2]
    for o in list(doc.Objects):
        if o.Id not in avant_objets:
            doc.Objects.Delete(o, True)
    for _passe in range(6):
        for d in list(doc.InstanceDefinitions):
            if d is not None and not d.IsDeleted and d.Id not in avant_defs and not d.InUse(0):
                doc.InstanceDefinitions.Delete(d.Index, True, True)
    restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in avant_defs]
    try:
        doc.Layers.Delete(ic, True)
    except Exception as ex:
        dire(u"calque non supprimé : %s" % ex)
    dire(u"Nettoyage : %d objets avant, %d maintenant ; blocs restants : %s" % (
        len(avant_objets), len(list(doc.Objects)), restes))
    vue.Redraw()
    ecrire("journal_%s.txt" % MOTEUR, u"\n".join(journal) + u"\n")
    if erreur:
        ecrire("erreur.txt", erreur)


try:
    if os.path.exists(os.path.join(SORTIE, "erreur.txt")):
        os.remove(os.path.join(SORTIE, "erreur.txt"))
    revue()
except Exception:
    ecrire("erreur.txt", traceback.format_exc())
    print(traceback.format_exc())
