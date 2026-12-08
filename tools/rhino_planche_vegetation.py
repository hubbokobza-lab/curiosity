#! python 3
# -*- coding: utf-8 -*-
"""Planche de toute la végétation, posée dans le document ouvert et LAISSÉE là (pas de nettoyage).

À lancer par _-RunPythonScript (aucune fenêtre). Une bande par famille (herbe devant, arbres au fond),
les essences côte à côte au niveau complet, avec derrière chacune ses niveaux intermédiaire et
silhouette ; un nom au sol par essence, un titre par famille ; à droite quatre variantes d'une essence
par famille, puis deux plantations (massif mêlé, bosquet). Calques « Végétation Curiosity :: <famille> ».
Document vide : à partir de l'origine ; sinon à droite de ce qui existe, sans y toucher.
Journal et capture dans travail/revue/vegetation/."""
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
RACINE_CALQUE = u"Végétation Curiosity"
EXEMPLE = {"arbre": "chene", "arbuste": "erable_japon", "buisson": "hortensia", "vivace": "lavande",
           "graminee": "miscanthus", "herbe": "prairie"}
COULEURS = {"arbre": (60, 110, 50), "arbuste": (90, 130, 60), "buisson": (50, 120, 90), "vivace": (130, 90, 170),
            "graminee": (170, 160, 80), "herbe": (110, 170, 70), "plantation": (120, 120, 120)}


def ecrire(nom, texte):
    with io.open(os.path.join(SORTIE, nom), "w", encoding="utf-8") as f:
        f.write(texte if isinstance(texte, type(u"")) else texte.decode("utf-8"))


def planche():
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import System
    import gdl_core as core
    import gdl_vegetation_formes as V
    import gdl_vegetation as G
    import gdl_disposer as D

    doc = sc.doc
    k = core.unit_factor(doc)
    journal = []
    t_debut = time.time()

    def dire(t):
        print(t)
        journal.append(t)

    # ---- une planche déjà posée par ce script (calques « Végétation Curiosity ») est remplacée
    anciens = [o for o in doc.Objects
               if doc.Layers[o.Attributes.LayerIndex].FullPath.startswith(RACINE_CALQUE)]
    for o in anciens:
        doc.Objects.Delete(o, True)
    if anciens:
        for _passe in range(6):
            for d in list(doc.InstanceDefinitions):
                if d is not None and not d.IsDeleted and not d.InUse(0) and (
                        d.Name.startswith(G.PREFIXE_DEF) or d.Name.startswith(u"Curiosity")):
                    doc.InstanceDefinitions.Delete(d.Index, True, True)
        dire(u"Planche précédente retirée : %d objets" % len(anciens))

    # ---- où poser : origine si le document est vide, sinon à droite de l'existant
    boite = rg.BoundingBox.Empty
    n_avant = 0
    for o in doc.Objects:
        n_avant += 1
        boite.Union(o.Geometry.GetBoundingBox(True))
    X0, Y0 = 0.0, 0.0
    if n_avant and boite.IsValid:
        X0, Y0 = boite.Max.X / k + 30.0, boite.Min.Y / k
    dire(u"Planche végétation dans « %s » (%s) : %d objets déjà là, pose à partir de x = %.1f m, y = %.1f m" % (
        doc.Name or "Sans titre", core.unit_label(doc), n_avant, X0, Y0))

    # ---- calques
    def calque(nom, couleur):
        chemin = RACINE_CALQUE + u"::" + nom
        i = doc.Layers.FindByFullPath(chemin, -1)
        if i >= 0:
            return i
        ip = doc.Layers.FindByFullPath(RACINE_CALQUE, -1)
        if ip < 0:
            p = rdo.Layer()
            p.Name = RACINE_CALQUE
            ip = doc.Layers.Add(p)
        c = rdo.Layer()
        c.Name = nom
        c.ParentLayerId = doc.Layers[ip].Id
        c.Color = System.Drawing.Color.FromArgb(couleur[0], couleur[1], couleur[2])
        return doc.Layers.Add(c)

    def attr_de(ic):
        a = rdo.ObjectAttributes()
        a.LayerIndex = ic
        return a

    poses = []
    petites = []
    faces = [0]

    def instance(defn, x, y, a):
        oid = doc.Objects.AddInstanceObject(defn.Index, rg.Transform.Translation((X0 + x) * k, (Y0 + y) * k, 0.0), a)
        poses.append(oid)
        faces[0] += G.STATS.get(defn.Name, (0, 0))[0]
        return oid

    # l'échelle d'annotation du document grossit les textes : on la compense
    try:
        ech = float(doc.DimStyles.Current.DimensionScale) or 1.0
    except Exception:
        ech = 1.0
    mesure = []

    def texte(t, x, y, h, a, droite=False):
        h = h / ech
        plan = rg.Plane(rg.Point3d((X0 + x) * k, (Y0 + y) * k, 0.0), rg.Vector3d.ZAxis)
        just = Rhino.Geometry.TextJustification.BottomRight if droite else Rhino.Geometry.TextJustification.BottomCenter
        try:
            oid = doc.Objects.AddText(t, plan, h * k, "Arial", False, False, just, a)
        except Exception:
            oid = doc.Objects.AddText(t, plan, h * k, "Arial", False, False, a)
        poses.append(oid)
        if not mesure:
            o_ = doc.Objects.FindId(oid)
            if o_ is not None:
                b_ = o_.Geometry.GetBoundingBox(True)
                mesure.append(u"texte « %s » demandé à %.2f m : boîte de %.2f m x %.2f m (échelle d'annotation %.2f)" % (
                    t, h * ech, (b_.Max.X - b_.Min.X) / k, (b_.Max.Y - b_.Min.Y) / k, ech))
        return oid

    def P3(x, y):
        return rg.Point3d((X0 + x) * k, (Y0 + y) * k, 0.0)

    erreur = None
    try:
        # ---- 1. bandes par famille, de l'herbe (devant) aux arbres (au fond)
        bandes = []
        y = 0.0
        largeur = 0.0
        for fam, titre in reversed(list(V.FAMILLES)):
            cles = [c for c, _n in V.de_famille(fam)]
            if not cles:
                continue
            emax = max(V.ESPECES[c]["envergure"] for c in cles)
            ht = max(0.05, 0.07 * emax)          # hauteur des noms, selon la taille de la famille
            pas_y = emax * 1.35
            a = attr_de(calque(titre, COULEURS[fam]))
            t0 = time.time()
            x = 0.0
            n_faces0 = faces[0]
            n_poses0 = len(poses)
            for cle in cles:
                e = V.ESPECES[cle]
                demi = 0.5 * max(e["envergure"] * 1.3, len(e["nom"]) * 0.62 * ht + 2.0 * ht)
                x += demi
                for r, (detail, _lab) in enumerate(reversed(list(V.DETAILS))):   # complet devant
                    ds = G.variantes(doc, cle, detail, 4 if (detail == "complet" and EXEMPLE.get(fam) == cle) else 1)
                    instance(ds[0], x, y + r * pas_y, a)
                texte(e["nom"], x, y - 0.5 * e["envergure"] - 2.2 * ht, ht, a)
                x += demi
            texte(titre, -2.0 * ht, y - ht, 2.2 * ht, a, True)
            texte(u"complet", -2.0 * ht, y + 2.4 * ht, ht, a, True)
            texte(u"intermédiaire", -2.0 * ht, y + pas_y, ht, a, True)
            texte(u"silhouette", -2.0 * ht, y + 2 * pas_y, ht, a, True)
            bandes.append((fam, titre, y, emax, ht, a))
            if fam not in ("arbre", "arbuste"):
                petites.extend(poses[n_poses0:])
            largeur = max(largeur, x)
            dire(u"%s : %d essences, %d faces posées, %.1f s" % (titre, len(cles), faces[0] - n_faces0, time.time() - t0))
            y += 2 * pas_y + emax * 1.2 + 6.0 * ht

        # ---- 2. quatre variantes d'une essence par famille, à droite des bandes
        xv = largeur + 12.0
        for fam, titre, yb, emax, ht, a in bandes:
            cle = EXEMPLE.get(fam)
            if cle not in V.ESPECES:
                continue
            e = V.ESPECES[cle]
            ds = G.variantes(doc, cle, "complet", 4)
            for i, dn in enumerate(ds):
                instance(dn, xv + (i + 0.5) * e["envergure"] * 1.3, yb, a)
            texte(u"%s : quatre variantes" % e["nom"], xv + 2 * e["envergure"] * 1.3,
                  yb - 0.5 * e["envergure"] - 2.2 * ht, ht, a)
        xp = xv + 4 * 1.3 * max(V.ESPECES[c]["envergure"] for c in EXEMPLE.values()) + 15.0

        # ---- 3. deux plantations par l'outil commun (éléments « sans contact » décoché)
        ap = attr_de(calque(u"Plantations", COULEURS["plantation"]))
        noms = dict((e["nom"], e) for e in G.DISPOSABLES)
        reg = D.registre()

        def nom_de(mot):
            for n in sorted(noms):
                if mot in noms[n]["libelle"] and n in reg:
                    return n
            raise ValueError(u"élément introuvable dans le registre : %s" % mot)

        def disposer(titre, rect, reglages, ht):
            x, y_, lx, ly = rect
            poly = rg.Polyline([P3(x, y_), P3(x + lx, y_), P3(x + lx, y_ + ly), P3(x, y_ + ly), P3(x, y_)])
            cid = doc.Objects.AddCurve(poly.ToPolylineCurve(), ap)
            poses.append(cid)
            spec = D.spec("vegetation")
            values = core.defaults_of(spec["tabs"], spec["general"])
            values.update(reglages)
            values["sans_contact"] = 0
            pts = D.emprise_de(doc, cid)
            o = tuple(sum(p[c] for p in pts) / len(pts) for c in range(3))
            values["emprise"] = D._relatif(pts, o)
            values["origine"] = [round(c, 6) for c in o]
            values["courbe_id"] = str(cid)
            values = spec["constrain"](values)
            t0 = time.time()
            idx, _name = core.ensure_definition(doc, spec, values)
            a = ap.Duplicate()
            core._tag(a, spec, values)
            a.SetUserString(D.LIEN_COURBE, str(cid))
            oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), a)
            poses.append(oid)
            texte(titre, x + 0.5 * lx, y_ - 3.0 * ht, ht, ap)
            dire(u"%s : %d sujets, %d blocs différents, %.2f s ; %s" % (
                titre, D._dernier.get("n", 0), D._dernier.get("defs", 0), time.time() - t0,
                D._dernier.get("msg") or u"sans message"))

        disposer(u"Massif mêlé : lavande, stipa, miscanthus", (xp, 0.0, 12.0, 8.0), {
            "densite": 1.2, "distance": 0.5, "marge": 0.2, "var_taille": 0.25, "var_rotation": 180.0,
            "element_a": D.GEN + nom_de(u"Lavande"), "proportion_a": 2.0, "tailles_a": "",
            "element_b": D.GEN + nom_de(u"Stipa"), "proportion_b": 1.0, "tailles_b": "",
            "element_c": D.GEN + nom_de(u"Miscanthus"), "proportion_c": 0.5, "tailles_c": ""}, 0.25)
        disposer(u"Bosquet : bouleau, chêne, amélanchier", (xp, 25.0, 70.0, 45.0), {
            "densite": 0.02, "distance": 5.0, "marge": 2.0, "var_taille": 0.2, "var_rotation": 180.0,
            "element_a": D.GEN + nom_de(u"Bouleau"), "proportion_a": 2.0, "tailles_a": "",
            "element_b": D.GEN + nom_de(u"Chêne"), "proportion_b": 1.0, "tailles_b": "",
            "element_c": D.GEN + nom_de(u"Amélanchier"), "proportion_c": 1.0, "tailles_c": ""}, 0.8)
    except Exception:
        erreur = traceback.format_exc()
        dire(erreur)

    # ---- vue : perspective, zoom étendu sur la planche ; captures (rendu, ombré, détail des petites)
    try:
        vue = None
        for v in doc.Views:
            if v.ActiveViewport.IsPerspectiveProjection:
                vue = v
                break
        vue = vue or doc.Views.ActiveView
        vp = vue.ActiveViewport
        modes = dict((dm.EnglishName, dm) for dm in Rhino.Display.DisplayModeDescription.GetDisplayModes())

        def boite_de(ids):
            bb = rg.BoundingBox.Empty
            for i in ids:
                o = doc.Objects.FindId(i)
                if o is not None:
                    bb.Union(o.Geometry.GetBoundingBox(True))
            return bb

        def cadrer(bb, nom, mode):
            d = rg.Vector3d(-0.35, -1.0, 0.75)
            d.Unitize()
            vp.Camera35mmLensLength = 50.0
            vp.SetCameraLocations(bb.Center, bb.Center + d * bb.Diagonal.Length * 2.0)
            vp.ZoomBoundingBox(bb)
            if mode in modes:
                vp.DisplayMode = modes[mode]
            vue.Redraw()
            vue.CaptureToBitmap(System.Drawing.Size(1600, 950)).Save(os.path.join(SORTIE, nom))

        doc.Views.ActiveView = vue
        if petites:
            cadrer(boite_de(petites), "planche_0812_petites.png", "Rendered")
            cadrer(boite_de(petites), "planche_0812_petites_ombre.png", "Shaded")
        bb = boite_de(poses)
        if bb.IsValid:
            cadrer(bb, "planche_0812_ombre.png", "Shaded")
            cadrer(bb, "planche_0812.png", "Rendered")
            dire(u"Emprise de la planche : %.0f m x %.0f m, de (%.0f ; %.0f) à (%.0f ; %.0f) m" % (
                (bb.Max.X - bb.Min.X) / k, (bb.Max.Y - bb.Min.Y) / k, bb.Min.X / k, bb.Min.Y / k, bb.Max.X / k, bb.Max.Y / k))
    except Exception:
        dire(u"VUE : " + traceback.format_exc())

    for m_ in mesure:
        dire(m_)
    n_defs = len([d for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted])
    dire(u"Posé : %d objets (instances, textes, contours), %d faces dans les instances de la planche "
         u"(plantations non comptées), %d blocs dans le document, %.1f s en tout" % (
             len(poses), faces[0], n_defs, time.time() - t_debut))
    doc.Views.Redraw()
    ecrire("journal_planche.txt", u"\n".join(journal) + u"\n")
    if erreur:
        ecrire("erreur_planche.txt", erreur)


try:
    if os.path.exists(os.path.join(SORTIE, "erreur_planche.txt")):
        os.remove(os.path.join(SORTIE, "erreur_planche.txt"))
    planche()
except Exception:
    ecrire("erreur_planche.txt", traceback.format_exc())
    print(traceback.format_exc())
