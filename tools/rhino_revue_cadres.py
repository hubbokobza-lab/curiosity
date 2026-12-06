#! python 2
# -*- coding: utf-8 -*-
"""Revue des cadres dans Rhino, à lancer par _-RunPythonScript (IronPython), ou par
tools/rhino_revue_cadres_py3.py (Python 3 de Rhino 8 et 9).

Pose 120 m sous l'origine, sur un calque « revue cadres » : les 8 modèles, un cadre sur rectangle
(puis rectangle agrandi et mise à jour), un sous-verre et un cadre à plat, un mur d'accrochage modulé.
Contrôle chaque pièce (solide fermé et valide), compte les pièces, chronomètre, construit les fenêtres
de réglages sans les montrer, enregistre les captures dans travail/revue/cadres/, puis retire tout
(objets, définitions de blocs, matériaux, calque) et rend la vue. Aucune fenêtre modale.
"""
from __future__ import division, print_function, absolute_import
import sys, os, time, io, traceback
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
for nom in list(sys.modules):
    if nom.startswith("gdl"):
        del sys.modules[nom]
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import System

MOTEUR = "ironpython" if sys.platform == "cli" else "python3"
SORTIE = os.path.join(RACINE, "travail", "revue", "cadres")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
lignes = []


def note(t):
    lignes.append(t)
    print(t)


def ecrire():
    with io.open(os.path.join(SORTIE, "revue-%s.txt" % MOTEUR), "wb") as f:
        f.write(u"\n".join(u"%s" % l for l in lignes).encode("utf-8"))


def revue():
    import gdl_core as core
    import gdl_cadre as C
    import gdl_cadre_mur as MUR
    import gdl_cadre_images as IMG
    doc = sc.doc
    k = core.unit_factor(doc)
    note("Revue cadres (%s, Rhino %s) dans « %s », unité %s" % (MOTEUR, Rhino.RhinoApp.Version, doc.Name or "Sans titre",
                                                              core.unit_label(doc)))
    avant_objets = set(o.Id for o in doc.Objects)
    avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    avant_mats = set(m.Id for m in doc.Materials if m is not None and not m.IsDeleted)
    calque = rdo.Layer()
    calque.Name = "revue cadres"
    ic = doc.Layers.Add(calque)
    if ic < 0:
        ic = doc.Layers.FindByFullPath("revue cadres", -1)
    ancien_calque = doc.Layers.CurrentLayerIndex
    doc.Layers.SetCurrentLayerIndex(ic, True)
    vue = doc.Views.ActiveView
    vp = vue.ActiveViewport
    mode_avant = vp.DisplayMode
    vp.PushViewProjection()
    Z0 = -120.0 * k
    P = lambda x, y, z: rg.Point3d(x * k, y * k, Z0 + z * k)
    mur_plan = lambda x, z: rg.Plane(P(x, 0, z), rg.Vector3d.XAxis, rg.Vector3d.ZAxis)   # face vers -y
    try:
        attr = rdo.ObjectAttributes()
        attr.LayerIndex = ic
        attr.ObjectColor = System.Drawing.Color.FromArgb(232, 228, 220)
        attr.ColorSource = rdo.ObjectColorSource.ColorFromObject
        fond = rg.Brep.CreateFromCornerPoints(P(-1, 0.002, -0.3), P(17.5, 0.002, -0.3), P(17.5, 0.002, 6.6), P(-1, 0.002, 6.6), 1e-6)
        doc.Objects.AddBrep(fond, attr)
        sol = rg.Brep.CreateFromCornerPoints(P(-1, 0.002, -0.3), P(17.5, 0.002, -0.3), P(17.5, -5, -0.3), P(-1, -5, -0.3), 1e-6)
        doc.Objects.AddBrep(sol, attr)

        # 1. les modèles du sélecteur, en 50 × 70 hors tout
        note("")
        note("1. Modèles (50 × 70 cm hors tout)")
        x = 0.0
        for nom in C.ORDRE_PRESETS:
            r = dict(C.PRESETS[nom])
            for cle in ("format", "largeur", "hauteur"):
                r.pop(cle, None)
            r["graine"] = 3
            t0 = time.time()
            oid = C.poser(doc, mur_plan(x + 0.25, 1.5), 0.50, 0.70, r, len(lignes))
            dt = time.time() - t0
            obj = doc.Objects.FindId(oid)
            pcs = obj.InstanceDefinition.GetObjects()
            defauts = []
            for o in pcs:
                g = o.Geometry
                if not g.IsValid:
                    defauts.append("%s invalide" % o.Attributes.Name)
                if isinstance(g, rg.Brep) and o.Attributes.Name not in ("Verre", "Dos") and not g.IsSolid:
                    defauts.append("%s ouvert" % o.Attributes.Name)
                if isinstance(g, rg.Mesh) and o.Attributes.Name in ("Baguette", "Passe-partout") and not g.IsClosed:
                    defauts.append("%s (maillage) ouvert" % o.Attributes.Name)
            bb = obj.Geometry.GetBoundingBox(True)
            v = dict((cle, obj.Attributes.GetUserString(cle)) for cle in ("Image", "Image licence"))
            note("  %-38s %d pièces, %.2f s, boîte %.3f × %.3f × %.3f m, %s ; image : %s (%s)" % (
                nom, len(pcs), dt, (bb.Max.X - bb.Min.X) / k, (bb.Max.Z - bb.Min.Z) / k, (bb.Max.Y - bb.Min.Y) / k,
                "défauts : " + ", ".join(defauts) if defauts else "solides fermés", v["Image"], v["Image licence"]))
            note("      derrière le mur : %.4f m ; devant : %.4f m" % (bb.Max.Y / k, -bb.Min.Y / k))
            x += 0.75

        # 2. tous les profils en coupe proche : cadres 24 × 30, baguette de 6 cm
        note("")
        note("2. Profils (24 × 30 cm, baguette de 6 cm, profondeur 4 cm)")
        x = 0.0
        for code, lab in C.PROFILS:
            for j, fin in enumerate(("chene", "dore")):
                oid = C.poser(doc, mur_plan(x + 0.2, 3.3 + 0.6 * j), 0.36, 0.42,
                              {"profil": code, "finition": fin, "baguette_largeur": 0.06, "baguette_profondeur": 0.04,
                               "pp": 0, "motif": "botanique", "graine": 2 + j}, 0)
                obj = doc.Objects.FindId(oid)
                b = [o.Geometry for o in obj.InstanceDefinition.GetObjects() if o.Attributes.Name == "Baguette"][0]
                if j == 0:
                    note("  %-22s baguette : %d faces, solide %s, valide %s" % (lab, b.Faces.Count, b.IsSolid, b.IsValid))
            x += 0.55

        # 3. rectangle tracé -> cadre ; rectangle agrandi -> mise à jour
        note("")
        note("3. Rectangle tracé")
        rect = rg.Polyline([P(10.6, 0, 1.0), P(11.4, 0, 1.0), P(11.4, 0, 1.6), P(10.6, 0, 1.6), P(10.6, 0, 1.0)]).ToNurbsCurve()
        rid = doc.Objects.AddCurve(rect, attr)
        plan, dims = C.rectangle(rect, doc, rg.Vector3d(0, 1, 0))
        note("  rectangle 0,80 × 0,60 debout -> %.3f × %.3f, face %s" % (dims[0] / k, dims[1] / k, plan.ZAxis))
        oid = C.poser(doc, plan, dims[0] / k, dims[1] / k, {"motif": "cinema", "pp_largeur": 0.07, "pp_bas": 0.02,
                                                           "finition": "noir", "baguette_largeur": 0.02}, 0, rid)
        xf = rg.Transform.Scale(rg.Plane(P(11.0, 0, 1.3), rg.Vector3d.XAxis, rg.Vector3d.ZAxis), 1.25, 1.5, 1.0)
        doc.Objects.Transform(rid, xf, True)
        n = C.mettre_a_jour(doc)
        suivis = [o for o in doc.Objects.FindByObjectType(rdo.ObjectType.InstanceReference)
                  if o.Attributes.GetUserString(C.COURBE) == str(rid)]
        bb = suivis[0].Geometry.GetBoundingBox(True)
        note("  rectangle agrandi à 1,00 × 0,90 : %d cadre mis à jour, boîte %.3f × %.3f m" % (
            n, (bb.Max.X - bb.Min.X) / k, (bb.Max.Z - bb.Min.Z) / k))
        note("  deuxième passage sans changement : %d cadre refait (attendu 0)" % C.mettre_a_jour(doc))
        for msg, pts in (("ouvert", [P(0, 0, 0), P(1, 0, 0), P(1, 0, 1)]),
                         ("losange", [P(0, 0, 0), P(1, 0, 0.3), P(1.2, 0, 1.3), P(0.2, 0, 1), P(0, 0, 0)]),
                         ("triangle", [P(0, 0, 0), P(1, 0, 0), P(1, 0, 1), P(0, 0, 0)])):
            note("  refus (%s) : %s" % (msg, C.rectangle(rg.Polyline(pts).ToNurbsCurve(), doc)[1]))
        cercle = rg.Circle(rg.Plane(P(0, 0, 0), rg.Vector3d.XAxis, rg.Vector3d.ZAxis), 1.0).ToNurbsCurve()
        note("  refus (cercle) : %s" % C.rectangle(cercle, doc)[1])
        # cadre à plat (rectangle tracé en plan) et fichier de l'utilisateur
        plat = rg.Polyline([P(10.5, -1.6, -0.298), P(11.2, -1.6, -0.298), P(11.2, -1.1, -0.298), P(10.5, -1.1, -0.298),
                            P(10.5, -1.6, -0.298)]).ToNurbsCurve()
        plan, dims = C.rectangle(plat, doc)
        perso = os.path.join(RACINE, "travail", "images", "photo-03-bridal-veil-yosemite.jpg")
        C.poser(doc, plan, dims[0] / k, dims[1] / k, {"motif": IMG.FICHIER, "fichier": perso, "finition": "blanc"}, 0)
        note("  rectangle à plat 0,70 × 0,50 -> %.3f × %.3f, face %s ; image de l'utilisateur : %s" % (
            dims[0] / k, dims[1] / k, plan.ZAxis, os.path.basename(perso)))

        # 4. mur d'accrochage modulé
        note("")
        note("4. Mur d'accrochage (démonstration), 4,5 × 2,4 m, 16 cadres demandés")
        zone = rg.Polyline([P(12.3, 0, 0.2), P(16.8, 0, 0.2), P(16.8, 0, 2.6), P(12.3, 0, 2.6), P(12.3, 0, 0.2)]).ToNurbsCurve()
        zid = doc.Objects.AddCurve(zone, attr)
        s = MUR.spec()
        v = core.defaults_of(s["tabs"], s["general"])
        v.update({"nombre": 16, "ecart": 0.07, "motif": "tous", "graine": 5, "tirage": 4, "fmt_min": "24x30", "fmt_max": "50x70"})
        v["modulation"] = {"actif": 1,
                           "modules": [{"nom": "Rampe 1", "type": "rampe", "rampe": "u", "bipolaire": 0},
                                       {"nom": "LFO 1", "type": "lfo", "forme": "sinus", "periodes": 2.0, "axe": "u",
                                        "phase": 0.0, "bipolaire": 0}],
                           "liens": [{"module": "Rampe 1", "role": "cadre", "param": "finition", "mode": "bornes",
                                      "min": 0, "max": 5, "pas": 1.0, "entier": True},
                                     {"module": "LFO 1", "role": "cadre", "param": "baguette_largeur", "mode": "bornes",
                                      "min": 0.015, "max": 0.07, "pas": 0.005},
                                     {"module": "LFO 1", "role": "cadre", "param": "pp_largeur", "mode": "bornes",
                                      "min": 0.08, "max": 0.02, "pas": 0.005}]}
        ids, demandes, duree = MUR.generer(doc, zid, v)
        pieces = sum(len(doc.Objects.FindId(i).InstanceDefinition.GetObjects()) for i in ids)
        note("  %d cadres posés sur %d, %d pièces en tout, %.1f s" % (len(ids), demandes, pieces, duree))
        import json
        for i in ids:
            w = json.loads(doc.Objects.FindId(i).Attributes.GetUserString(core.USER_PARAMS))
            note("    %.2f × %.2f  %-7s baguette %.3f  passe-partout %.3f  %s" % (
                w["largeur"], w["hauteur"], w["finition"], w["baguette_largeur"], w["pp_largeur"], w.get("image", "")))
        # chevauchements : boîtes des cadres dans le plan du mur
        bbs = [doc.Objects.FindId(i).Geometry.GetBoundingBox(True) for i in ids]
        chev = 0
        for a in range(len(bbs)):
            for b in range(a + 1, len(bbs)):
                if bbs[a].Min.X < bbs[b].Max.X - 1e-6 and bbs[b].Min.X < bbs[a].Max.X - 1e-6 and \
                        bbs[a].Min.Z < bbs[b].Max.Z - 1e-6 and bbs[b].Min.Z < bbs[a].Max.Z - 1e-6:
                    chev += 1
        zb = zone.GetBoundingBox(True)
        dehors = sum(1 for q in bbs if q.Min.X < zb.Min.X - 1e-6 or q.Max.X > zb.Max.X + 1e-6 or
                     q.Min.Z < zb.Min.Z - 1e-6 or q.Max.Z > zb.Max.Z + 1e-6)
        note("  chevauchements : %d ; cadres hors du rectangle : %d" % (chev, dehors))
        ids2, _d, duree2 = MUR.generer(doc, zid, v)
        note("  régénération sur le même rectangle : %d cadres, %.1f s (blocs réutilisés), anciens retirés : %s" % (
            len(ids2), duree2, all(doc.Objects.FindId(i) is None for i in ids)))

        # 4 bis. disposition serrée commune (gdl_disposer) avec des cadres pour éléments
        note("")
        note("4 bis. Disposition dans une emprise (branche dispositions), éléments « Cadre »")
        try:
            import gdl_disposer as D
            import gdl_modulation as M
            noms = sorted(n for n in D.registre() if n.startswith("Cadre"))
            note("  éléments branchés : %s" % ", ".join(noms))
            pts = [(12.3, 0.0, 3.2), (16.8, 0.0, 3.2), (16.8, 0.0, 5.9), (12.3, 0.0, 5.9)]
            o = tuple(sum(q[c] for q in pts) / 4.0 for c in range(3))
            sd = D.spec()
            vd = core.defaults_of(sd["tabs"], sd["general"])
            vd.update({"emprise": D._relatif(pts, o), "origine": [0, 0, 0], "mode": "serre", "ecart": 0.07,
                       "element_a": D.GEN + "Cadre : Baguette chêne", "proportion_a": 2.0,
                       "tailles_a": "0.3x0.4 0.5x0.7 0.4x0.3 0.24x0.3", "epaisseur_a": 0.025,
                       "element_b": D.GEN + "Cadre : Dorée à gorge", "proportion_b": 1.0,
                       "tailles_b": "0.5x0.6 0.7x0.5", "epaisseur_b": 0.04,
                       "element_c": D.GEN + "Cadre : Sous-verre à pinces", "proportion_c": 1.0,
                       "tailles_c": "0.3x0.3 0.4x0.5", "epaisseur_c": 0.01})
            vd = sd["constrain"](vd)
            M.remettre_bornes()
            t0 = time.time()
            idx, _n = core.ensure_definition(doc, sd, vd)
            a2 = rdo.ObjectAttributes()
            core._tag(a2, sd, vd)
            did = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o[0] * k, o[1] * k, Z0 + o[2] * k), a2)
            bb = doc.Objects.FindId(did).Geometry.GetBoundingBox(True)
            note("  %s éléments, %s blocs, %.1f s ; boîte %.2f × %.2f m, profondeur de %.3f à %.3f m (mur à 0)" % (
                D._dernier.get("n"), D._dernier.get("defs"), time.time() - t0, (bb.Max.X - bb.Min.X) / k,
                (bb.Max.Z - bb.Min.Z) / k, bb.Min.Y / k, bb.Max.Y / k))
            if D._dernier.get("msg"):
                note("  message : %s" % D._dernier["msg"])
        except Exception:
            note("  ERREUR\n%s" % traceback.format_exc())

        # 5. fenêtres de réglages : construites sans être montrées
        note("")
        note("5. Fenêtres de réglages (construites, non montrées)")
        for titre, sp in (("cadre", C.spec("Dorée à gorge")), ("mur", MUR.spec())):
            try:
                tabs = list(sp["tabs"])
                import gdl_modulation_fenetre
                t = gdl_modulation_fenetre.onglet(sp)
                if t is not None:
                    tabs.append(t)
                vals = core.defaults_of(sp["tabs"], sp["general"])
                if titre == "mur":
                    vals["zone"] = [4.5, 2.4]
                dlg = core.OptionsDialog(sp["dialog_title"], sp["general"], tabs, vals, k, core.unit_label(doc),
                                         sp["constrain"], sp.get("build"), None)
                note("  %s : %d onglets (%s), aperçu de %d traits, image tirée : %s" % (
                    titre, len(tabs), ", ".join(t[0] for t in tabs), len(dlg.view.lines), dlg.values.get("image", "-")))
                # changement de format puis de largeur : le script des valeurs suit
                if titre == "cadre":
                    w = sp["constrain"](dict(dlg.values, format="50x70", orientation="paysage"), "format")
                    note("    format 50 × 70 paysage -> %.2f × %.2f" % (w["largeur"], w["hauteur"]))
                    w = sp["constrain"](dict(w, largeur=0.33), "largeur")
                    note("    largeur 0,33 -> format « %s », orientation %s" % (w["format"], w["orientation"]))
                    w = sp["constrain"](dict(w, pp_largeur=0.3), "pp_largeur")
                    note("    passe-partout demandé 0,30 -> %.3f (une vue de 3 cm reste)" % w["pp_largeur"])
                dlg.timer.Stop()
                dlg.Dispose()
            except Exception:
                note("  %s : ERREUR\n%s" % (titre, traceback.format_exc()))

        # 6. captures (mode Rendu : les images sont des textures)
        rendu = Rhino.Display.DisplayModeDescription.FindByName("Rendered") or Rhino.Display.DisplayModeDescription.FindByName("Rendu")
        if rendu is not None:
            vp.DisplayMode = rendu
        if vp.IsParallelProjection:
            vp.ChangeToPerspectiveProjection(True, 50.0)

        def capture(nom, cible, camera, lentille=50.0):
            vp.SetCameraLocations(P(*cible), P(*camera))
            vp.CameraUp = rg.Vector3d.ZAxis
            vp.Camera35mmLensLength = lentille
            vue.Redraw()
            Rhino.RhinoApp.Wait()
            bmp = vue.CaptureToBitmap(System.Drawing.Size(1800, 1100))
            f = os.path.join(SORTIE, "%s-%s.png" % (nom, MOTEUR))
            bmp.Save(f)
            note("  capture %s" % os.path.basename(f))

        note("")
        note("6. Captures")
        capture("1-modeles", (4.0, 0, 1.5), (4.0, -9.5, 1.6))
        capture("2-modeles-biais", (1.4, 0, 1.5), (-1.6, -2.6, 1.9))
        capture("3-profils", (1.6, 0, 3.6), (1.6, -4.2, 3.6))
        capture("4-profils-pres", (0.5, 0, 3.3), (-0.3, -0.9, 3.85))
        capture("10-toile-ovale-rond", (7.1, 0, 1.5), (5.6, -2.4, 1.8))
        capture("5-rectangle-et-plat", (11.0, -0.6, 0.9), (11.0, -4.2, 1.9))
        capture("6-mur", (14.55, 0, 1.4), (14.55, -6.2, 1.5))
        capture("7-mur-biais", (14.0, 0, 1.4), (10.9, -3.2, 1.8))
        capture("9-disposition-emprise", (14.55, 0, 4.55), (14.55, -6.8, 4.4))
        capture("8-sous-verre-pres", (1.75, 0, 1.75), (1.3, -0.55, 1.95))
    finally:
        # ménage : tout ce que la revue a ajouté
        try:
            vp.PopViewProjection()
            vp.DisplayMode = mode_avant
        except Exception:
            note("vue non rendue : %s" % traceback.format_exc())
        garder = os.environ.get("CURIOSITY_GARDER")
        if not garder:
            for o in list(doc.Objects):
                if o.Id not in avant_objets:
                    doc.Objects.Delete(o, True)
            for d in list(doc.InstanceDefinitions):
                if d is not None and not d.IsDeleted and d.Id not in avant_defs:
                    doc.InstanceDefinitions.Delete(d.Index, True, True)
            for m in list(doc.Materials):
                if m is not None and not m.IsDeleted and m.Id not in avant_mats:
                    doc.Materials.Delete(m)
            doc.Layers.SetCurrentLayerIndex(ancien_calque, True)
            doc.Layers.Delete(ic, True)
            reste = len([o for o in doc.Objects if o.Id not in avant_objets])
            note("")
            note("Ménage : %d objet de la revue restant, calque retiré." % reste)
        doc.Views.Redraw()


try:
    revue()
except Exception:
    note("ERREUR\n" + traceback.format_exc())
ecrire()
