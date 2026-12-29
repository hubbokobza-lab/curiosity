#! python 3
# -*- coding: utf-8 -*-
"""Revue de la végétation dans Rhino, second volet, à lancer par _-RunPythonScript (aucune fenêtre).

Essence et niveau de détail modulés le long d'une courbe ouverte, puis semis des éléments déclarés
(DISPOSABLES) par l'outil commun gdl_disposer dans une emprise : massif de touffes et bosquet.
Travaille loin de l'origine sur un calque à lui, écrit captures et journal dans
travail/revue/vegetation/, puis retire tout (objets, blocs, calque) et rend la vue."""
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
SORTIE = os.path.join(RACINE, "travail", "revue", "vegetation")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
X0, Y0 = -4000.0, -6000.0   # mètres : loin de tout, du côté des x négatifs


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
    import gdl_vegetation as G
    import gdl_disposer as D

    doc = sc.doc
    k = core.unit_factor(doc)
    journal = []

    def dire(t):
        print(t)
        journal.append(t)
    dire(u"Revue végétation 2 (%s, Rhino %s) dans « %s »" % (MOTEUR, Rhino.RhinoApp.Version, doc.Name or "Sans titre"))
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
        vp.Camera35mmLensLength = 150.0
        vp.SetCameraLocations(c, c + d * boite.Diagonal.Length * 6.0)
        vp.ZoomBoundingBox(boite)
        vue.Redraw()
        chemin = os.path.join(SORTIE, "%s_%s.png" % (nom, MOTEUR))
        taille = System.Drawing.Size(1500, 900)
        bmp = vue.CaptureToBitmap(taille, mode) if mode is not None else vue.CaptureToBitmap(taille)
        bmp.Save(chemin)
        dire(u"   capture : %s" % os.path.basename(chemin))

    def P3(x, y, z=0.0):
        return rg.Point3d((X0 + x) * k, (Y0 + y) * k, z * k)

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
        dire(u"%s : %d sujets, %d essences, %d blocs de variantes, %d faces au plus par bloc, %.2f s ; %s" % (
            nom, bilan["sujets"], bilan["essences"], bilan["blocs"], bilan["faces_bloc"], time.time() - t0,
            bilan["bornes"] or u"aucune valeur bornée"))
        # ce que contient le bloc posé : nombre d'occurrences par bloc de variante, dans l'ordre de la courbe
        d = doc.InstanceDefinitions[idx]
        suite = []
        for ob in d.GetObjects():
            g = ob.Geometry
            if isinstance(g, rg.InstanceReferenceGeometry):
                n = doc.InstanceDefinitions.FindId(g.ParentIdefId).Name
                x = (g.Xform.M03) / k
                suite.append((x, n.replace(u"Curiosity végétation ", u"")))
        suite.sort()
        dire(u"   le long de la courbe : " + u" | ".join(u" ".join(n.split(u" ")[:2]) for _x, n in suite))
        capture(nom, [oid] + list(objets), direction)
        return oid

    def lien_bornes(module, param, values):
        b = [c for c in G.cibles(values)[0][2] if c[0] == param][0][2]
        return M.nouveau_lien(module, G.ROLE, param, b)

    erreur = None
    try:
        rampe = dict(M.nouveau_module("rampe"), nom="Rampe")
        # ---- 1. essence modulée : lavande, stipa, miscanthus, de gauche à droite
        c1 = doc.Objects.AddCurve(rg.LineCurve(P3(0, 0), P3(30, 0)), attr)
        regl = {"detail": "intermediaire", "entraxe": 1.5, "espece_b": "stipa", "part_b": 30,
                "espece_c": "miscanthus", "part_c": 30}
        sp = G.spec("lavande")
        v0 = core.defaults_of(sp["tabs"], sp["general"])
        v0.update(regl)
        regl["modulation"] = {"actif": 1, "modules": [rampe], "liens": [lien_bornes("Rampe", "essence", v0)]}
        plantation("lavande", [c1], regl, "essence_modulee", (-0.2, -1.0, 0.35))

        # ---- 2. niveau de détail modulé : silhouette, intermédiaire, complet
        c2 = doc.Objects.AddCurve(rg.LineCurve(P3(0, 60), P3(120, 60)), attr)
        regl = {"entraxe": 13.0, "taille_v": 0}
        sp = G.spec("chene")
        v0 = core.defaults_of(sp["tabs"], sp["general"])
        regl["modulation"] = {"actif": 1, "modules": [rampe], "liens": [lien_bornes("Rampe", "detail", v0)]}
        plantation("chene", [c2], regl, "detail_module", (-0.2, -1.0, 0.35))

        # ---- 3. semis par l'outil commun : gdl_disposer lit DISPOSABLES
        noms = dict((e["nom"], e) for e in G.DISPOSABLES)
        reg = D.registre()

        def nom_de(mot):
            for n in sorted(noms):
                if mot in noms[n]["libelle"] and n in reg:
                    return n
            raise ValueError(u"élément introuvable dans le registre : %s" % mot)

        def disposer(nom, rect, reglages, sans_contact=0, direction=(-0.35, -1.0, 0.6)):
            x, y, lx, ly = rect
            poly = rg.Polyline([P3(x, y), P3(x + lx, y), P3(x + lx, y + ly), P3(x, y + ly), P3(x, y)])
            cid = doc.Objects.AddCurve(poly.ToPolylineCurve(), attr)
            spec = D.spec("vegetation")
            values = core.defaults_of(spec["tabs"], spec["general"])
            values.update(reglages)
            values["sans_contact"] = sans_contact
            pts = D.emprise_de(doc, cid)
            o = tuple(sum(p[c] for p in pts) / len(pts) for c in range(3))
            values["emprise"] = D._relatif(pts, o)
            values["origine"] = [round(c, 6) for c in o]
            values = spec["constrain"](values)
            t0 = time.time()
            idx, _name = core.ensure_definition(doc, spec, values)
            a = attr.Duplicate()
            core._tag(a, spec, values)
            oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), a)
            dire(u"%s : %d éléments, %d blocs différents, %.2f s en tout (%.2f s comptées par l'outil) ; %s" % (
                nom, D._dernier.get("n", 0), D._dernier.get("defs", 0), time.time() - t0, D._dernier.get("t", 0.0),
                D._dernier.get("msg") or u"sans message"))
            capture(nom, [oid, cid], direction)

        disposer("disposer_massif", (0, 120, 9, 6), {
            "densite": 1.2, "distance": 0.5, "marge": 0.2, "var_taille": 0.25, "var_rotation": 180.0,
            "element_a": D.GEN + nom_de(u"Lavande"), "proportion_a": 2.0, "tailles_a": "",
            "element_b": D.GEN + nom_de(u"Stipa"), "proportion_b": 1.0, "tailles_b": "",
            "element_c": D.GEN + nom_de(u"Miscanthus"), "proportion_c": 0.5, "tailles_c": ""})
        # réglage par défaut de l'outil (éléments sans contact) : le plus grand élément du mélange
        # fixe la distance de tous, il reste très peu de sujets
        disposer("disposer_massif_sans_contact", (0, 140, 9, 6), {
            "densite": 1.2, "distance": 0.5, "marge": 0.2,
            "element_a": D.GEN + nom_de(u"Lavande"), "proportion_a": 2.0, "tailles_a": "",
            "element_b": D.GEN + nom_de(u"Stipa"), "proportion_b": 1.0, "tailles_b": "",
            "element_c": D.GEN + nom_de(u"Miscanthus"), "proportion_c": 0.5, "tailles_c": ""}, 1)
        disposer("disposer_bosquet", (0, 160, 70, 45), {
            "densite": 0.02, "distance": 5.0, "marge": 2.0, "var_taille": 0.2, "var_rotation": 180.0,
            "element_a": D.GEN + nom_de(u"Bouleau"), "proportion_a": 2.0, "tailles_a": "",
            "element_b": D.GEN + nom_de(u"Chêne"), "proportion_b": 1.0, "tailles_b": "",
            "element_c": D.GEN + nom_de(u"Amélanchier"), "proportion_c": 1.0, "tailles_c": ""})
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
    ecrire("journal2_%s.txt" % MOTEUR, u"\n".join(journal) + u"\n")
    if erreur:
        ecrire("erreur2.txt", erreur)


try:
    if os.path.exists(os.path.join(SORTIE, "erreur2.txt")):
        os.remove(os.path.join(SORTIE, "erreur2.txt"))
    revue()
except Exception:
    ecrire("erreur2.txt", traceback.format_exc())
    print(traceback.format_exc())
