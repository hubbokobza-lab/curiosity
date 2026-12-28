#! python 3
# -*- coding: utf-8 -*-
"""Revue des banquettes dans Rhino, à lancer par _-RunPythonScript (aucune fenêtre).

Trace des courbes d'essai à 1 km de l'origine sur un calque « banquette-revue », pose les modèles
(droite, L, courbe libre, fer à cheval, U, courbe fermée), les options d'angles et de bouts, essaie
les refus et la régénération après modification de la courbe, enregistre une capture par cas dans
travail/revue/banquette/ (dossier commun) et un journal, puis retire tout et rend la vue.
Variable BANQUETTE_LEGER=1 (ou tools/rhino_revue_banquette_ipy.py, IronPython) : sans captures."""
from __future__ import division, print_function, absolute_import
import sys, os, time, io, math, traceback
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(os.path.dirname(os.path.dirname(RACINE)), "travail", "revue", "banquette")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
LEGER = bool(os.environ.get("BANQUETTE_LEGER")) or bool(globals().get("BANQUETTE_LEGER"))
JOURNAL = []


def dire(t):
    JOURNAL.append(t)
    print(t)


def ecrire_journal():
    with io.open(os.path.join(SORTIE, "journal_%s.txt" % MOTEUR), "w", encoding="utf-8") as f:
        f.write(u"\n".join(JOURNAL) + u"\n")


try:
    for d in (os.path.join(RACINE, "rhino"), RACINE):
        if d in sys.path:
            sys.path.remove(d)
        sys.path.insert(0, d)
    for nom in list(sys.modules):
        if nom.startswith("gdl") or nom.startswith("banquette"):
            del sys.modules[nom]
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import System
    import gdl_core as core
    import gdl_banquette as GB
    import banquette_plan as B

    doc = sc.doc
    k = core.unit_factor(doc)
    dire("Revue banquette (%s, Rhino %s) dans « %s », %s" % (MOTEUR, Rhino.RhinoApp.Version, doc.Name or "Sans titre",
                                                         time.strftime("%d/%m %H:%M")))
    avant_objets = set(o.Id for o in doc.Objects)
    avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    calque = doc.Layers.FindByFullPath("banquette-revue", -1)
    if calque < 0:
        lay = rdo.Layer()
        lay.Name = "banquette-revue"
        calque = doc.Layers.Add(lay)
    CREES, DEFS = [], set()   # identifiants de ce que ce script crée : le nettoyage ne touche à rien d'autre
    OX, OY = -1000.0, 1000.0   # mètres : loin du tri d'Hubert (consigne : x < -50 m)
    place = [0]

    def P3(x, y, z=0.0):
        return rg.Point3d(x * k, y * k, z * k)

    def courbe(geo):
        a = rdo.ObjectAttributes()
        a.LayerIndex = calque
        cid = doc.Objects.AddCurve(geo, a)
        CREES.append(cid)
        return cid

    def origine():
        """Emplacement suivant sur une grille de 9 m."""
        i = place[0]
        place[0] += 1
        return OX + 9.0 * (i % 8), OY + 9.0 * (i // 8)

    def droite(L=4.0):
        x, y = origine()
        return courbe(rg.LineCurve(P3(x, y), P3(x + L, y)))

    def el(a=3.2, b=2.4):
        x, y = origine()
        return courbe(rg.PolylineCurve([P3(x, y), P3(x + a, y), P3(x + a, y + b)]))

    def u(a=3.4, b=2.2):
        x, y = origine()
        return courbe(rg.PolylineCurve([P3(x, y + b), P3(x, y), P3(x + a, y), P3(x + a, y + b)]))

    def carre(a=4.4):
        """Carré fermé tracé dans le sens des aiguilles d'une montre : l'assise doit rester dedans."""
        x, y = origine()
        return courbe(rg.PolylineCurve([P3(x, y), P3(x, y + a), P3(x + a, y + a), P3(x + a, y), P3(x, y)]))

    def libre():
        x, y = origine()
        pts = [P3(x, y), P3(x + 2.0, y + 0.45), P3(x + 4.0, y - 0.1), P3(x + 6.0, y + 0.4), P3(x + 7.5, y + 0.1)]
        return courbe(rg.Curve.CreateInterpolatedCurve(pts, 3))

    def fer_a_cheval(R=1.7):
        x, y = origine()
        c = rg.Circle(rg.Plane(P3(x + 2.5, y + 1.0), rg.Vector3d.XAxis, rg.Vector3d.YAxis), R * k)
        return courbe(rg.ArcCurve(rg.Arc(c, rg.Interval(math.radians(200), math.radians(520)))))

    def cercle(R=1.2):
        x, y = origine()
        return courbe(rg.ArcCurve(rg.Circle(rg.Plane(P3(x + 2.5, y + 1.5), rg.Vector3d.XAxis, rg.Vector3d.YAxis), R * k)))

    def etat(oid):
        """Pièces de la définition : nombre, sommets, faces, maillages ouverts ou invalides."""
        obj = doc.Objects.FindId(oid)
        n = s = f = 0
        mauvais = []
        for o in obj.InstanceDefinition.GetObjects():
            g = o.Geometry
            n += 1
            if isinstance(g, rg.Brep) and not g.IsValid:
                mauvais.append("Brep invalide")
            if isinstance(g, rg.Mesh):
                s += g.Vertices.Count
                f += g.Faces.Count
                if not g.IsValid:
                    mauvais.append("invalide")
                elif not g.IsClosed and not (g.Faces.QuadCount == 0 and g.Faces.Count % 6 == 0):
                    nus = g.GetNakedEdges()   # (les boutons du capitonnage sont de petits dômes ouverts)
                    mauvais.append("ouvert (%d bords)" % (len(nus) if nus is not None else 0))
        bb = obj.Geometry.GetBoundingBox(True)
        return n, s, f, mauvais, bb

    vue = doc.Views.ActiveView
    vp = vue.ActiveViewport
    camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength, vp.IsParallelProjection, vp.DisplayMode)

    def capture(nom, bb, direction=(-0.55, 1.0, 0.6)):
        if LEGER:
            return
        c = bb.Center
        d = bb.Diagonal.Length
        v = rg.Vector3d(direction[0], direction[1], direction[2])
        v.Unitize()
        vp.SetCameraLocations(c, c + v * d * 2.0)
        vp.ZoomBoundingBox(bb)
        vue.Redraw()
        vue.CaptureToBitmap(System.Drawing.Size(1300, 800))   # premier passage : les ombrages se calculent
        Rhino.RhinoApp.Wait()
        vue.Redraw()
        bmp = vue.CaptureToBitmap(System.Drawing.Size(1300, 800))
        bmp.Save(os.path.join(SORTIE, nom + ".png"))

    def poser(nom, cid, modele, reglages=None, vues=((-0.55, 1.0, 0.6),)):
        t0 = time.time()
        oid = GB.poser(doc, cid, GB.spec(modele), reglages, demander=False)
        dt = time.time() - t0
        if oid is None:
            dire("%-34s | REFUSÉE : %s" % (nom, DIT[-1] if DIT else ""))
            return None
        CREES.append(oid)
        DEFS.add(doc.Objects.FindId(oid).InstanceDefinition.Id)
        n, s, f, mauvais, bb = etat(oid)
        dire("%-34s | %d pièces, %6d sommets, %6d faces | %.2f s | %s%s" % (
            nom, n, s, f, dt, doc.Objects.FindId(oid).Attributes.GetUserString("Banquette"),
            (" | DÉFAUT : " + ", ".join(mauvais)) if mauvais else ""))
        for i, dvue in enumerate(vues):
            capture(nom + ("" if i == 0 else "_%d" % (i + 1)), bb, dvue)
        return oid

    if not LEGER:
        if vp.IsParallelProjection:
            vp.ChangeToPerspectiveProjection(True, 50.0)
        mode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
        if mode is not None:
            vp.DisplayMode = mode

    DIT = []
    GB._dire = lambda texte, fenetre=True: DIT.append(texte)
    AV, DOS = (-0.55, 1.0, 0.6), (0.6, -1.0, 0.7)
    HAUT = (0.0, 0.05, 1.0)
    # 1. Les modèles sur une droite, un L et une courbe libre
    for modele, court in (("Brasserie capitonnée", "brasserie"), ("Art déco cannelée", "artdeco"),
                          ("Japandi sur socle bois", "japandi"), ("Dossier haut de restaurant", "hautdossier"),
                          ("Vague (modulée)", "vague")):
        poser("modele_%s_droite" % court, droite(), modele)
        poser("modele_%s_L" % court, el(), modele, vues=(AV, HAUT))
        poser("modele_%s_libre" % court, libre(), modele, vues=(AV, HAUT))
    poser("modele_annees70_fer_a_cheval", fer_a_cheval(), "Fer à cheval années 70", vues=(AV, HAUT))
    poser("modele_annees70_L", el(4.0, 3.2), "Fer à cheval années 70", vues=(AV, HAUT))
    poser("modele_annees70_libre", libre(), "Fer à cheval années 70", {"inverser": 1}, vues=(DOS, HAUT))
    poser("modele_hautdossier_U", u(), "Dossier haut de restaurant", vues=(AV, HAUT))
    poser("modele_artdeco_cercle_dehors", cercle(), "Art déco cannelée", {"inverser": 1}, vues=(AV, HAUT))
    poser("modele_fosse_carre", carre(), "Fosse de conversation années 70", vues=(AV, HAUT))
    poser("modele_fosse_U", u(4.6, 3.4), "Fosse de conversation années 70", vues=(AV, HAUT))
    poser("modele_japandi_pieds", droite(), "Japandi sur socle bois", {"appui": "pieds", "hauteur_socle": 0.18})

    # 2. Angles : les quatre options, angle rentrant puis sortant
    for ang, _lab in GB.ANGLES:
        for inv in (0, 1):
            poser("angle_%s_%s" % (ang, "sortant" if inv else "rentrant"), el(), "Brasserie capitonnée",
                  {"angle": ang, "inverser": inv, "debut": "droite", "fin": "droite"},
                  vues=((DOS if inv else AV), HAUT))

    # 3. Bouts : les cinq options (même bout au début et à la fin)
    for bout, _lab in GB.BOUTS:
        poser("bout_%s" % bout, droite(3.0), "Art déco cannelée", {"debut": bout, "fin": bout}, vues=(AV, (0.9, 0.6, 0.5)))

    # 4. Refus expliqués
    x, y = origine()
    refus = [
        ("courbe en pente", rg.LineCurve(P3(x, y, 0), P3(x + 3, y, 0.4))),
        ("courbe gauche", rg.Curve.CreateInterpolatedCurve([P3(x, y, 0), P3(x + 1, y + 1, 0.3), P3(x + 2, y, 0), P3(x + 3, y + 1, 0.5)], 3)),
        ("courbe trop courte", rg.LineCurve(P3(x, y), P3(x + 0.3, y))),
        ("courbe en huit", rg.PolylineCurve([P3(x, y), P3(x + 3, y + 2), P3(x + 3, y), P3(x, y + 2)])),
        ("arc de 40 cm, assise dedans", rg.ArcCurve(rg.Arc(rg.Circle(P3(x, y), 0.4 * k), math.pi))),
        ("baïonnette de 50 cm", rg.PolylineCurve([P3(x, y), P3(x + 2, y), P3(x + 2, y + 0.5), P3(x + 4, y + 0.5)])),
    ]
    for nom, geo in refus:
        cid = courbe(geo)
        trace, _o, r = GB.lire_courbe(doc, doc.Objects.FindId(cid).Geometry)
        if not r:
            v = core.defaults_of(GB.spec()["tabs"], [])
            v["trace"] = trace
            r = GB._plan(v, False)["refus"]
        dire("refus %-28s | %s" % (nom, r or "ACCEPTÉE (anormal)"))

    # 5. Régénération : la courbe change, la banquette suit (même objet)
    x, y = origine()
    cid = courbe(rg.PolylineCurve([P3(x, y), P3(x + 3, y), P3(x + 3, y + 2)]))
    oid = poser("regen_avant", cid, "Art déco cannelée")
    if oid is not None:
        bb0 = doc.Objects.FindId(oid).Geometry.GetBoundingBox(True)
        n0 = GB.recalculer(doc)
        doc.Objects.Replace(cid, rg.PolylineCurve([P3(x + 0.5, y + 0.3), P3(x + 4.5, y + 0.3), P3(x + 4.5, y + 3.3)]))
        t0 = time.time()
        n1 = GB.recalculer(doc, [cid])
        o2 = doc.Objects.FindId(oid)
        if o2 is not None:
            DEFS.add(o2.InstanceDefinition.Id)
        bb1 = o2.Geometry.GetBoundingBox(True) if o2 is not None else bb0
        dire("régénération : %d refaite(s) sans changement (attendu 0), %d après changement (attendu 1), même objet : %s, "
             "boîte x %.2f..%.2f -> %.2f..%.2f m, %.2f s"
             % (n0, n1, o2 is not None, bb0.Min.X / k - x, bb0.Max.X / k - x, bb1.Min.X / k - x, bb1.Max.X / k - x,
                time.time() - t0))
        capture("regen_apres", bb1)
        obj = doc.Objects.FindId(oid)
        dire("textes utilisateur : %s = %s ; GDL_ID = %s ; GDL_PARAMS : %d caractères" % (
            GB.LIEN, obj.Attributes.GetUserString(GB.LIEN), obj.Attributes.GetUserString(core.USER_ID),
            len(obj.Attributes.GetUserString(core.USER_PARAMS) or "")))

    # 7. Pinceau de motif : blocs du dessin (motif courant, angle, bouts), ajustements, angles et bouts prédéfinis
    def bloc(nom, boites, cylindre=None):
        """Définition de bloc d'essai faite de boîtes [(x0, y0, z0, x1, y1, z1)] en mètres, origine au fond côté mur."""
        geos, attrs = [], []
        for x0, y0, z0, x1, y1, z1 in boites:
            geos.append(rg.Box(rg.Plane.WorldXY, rg.Interval(x0 * k, x1 * k), rg.Interval(y0 * k, y1 * k),
                               rg.Interval(z0 * k, z1 * k)).ToBrep())
        if cylindre:
            x0, x1, y, z, r = cylindre
            c = rg.Cylinder(rg.Circle(rg.Plane(P3(x0, y, z), rg.Vector3d.XAxis), r * k), (x1 - x0) * k)
            geos.append(c.ToBrep(True, True))
        for _g in geos:
            a = rdo.ObjectAttributes()
            a.LayerIndex = calque
            attrs.append(a)
        i = doc.InstanceDefinitions.Add(nom, "essai banquette", rg.Point3d.Origin, geos, attrs)
        DEFS.add(doc.InstanceDefinitions[i].Id)
        return "bloc:" + nom

    b_mod = bloc("banquette-revue module", [(0.02, 0.0, 0.0, 0.78, 0.55, 0.42), (0.02, 0.0, 0.42, 0.78, 0.12, 0.90)],
                 (0.02, 0.78, 0.06, 0.96, 0.07))
    b_ang = bloc("banquette-revue angle", [(-0.55, 0.0, 0.0, 0.0, 0.55, 0.42), (-0.55, 0.0, 0.42, 0.0, 0.12, 0.90),
                                           (-0.12, 0.12, 0.42, 0.0, 0.55, 0.90)])
    b_bout = bloc("banquette-revue bout", [(0.0, 0.0, 0.0, 0.08, 0.62, 1.0)])
    BL = {"motif": "bloc", "bloc_courant": b_mod}
    poser("pinceau_bloc_angle_bouts_L", el(3.6, 2.8), "Brasserie capitonnée",
          dict(BL, angle="bloc", bloc_angle=b_ang, debut="bloc", bloc_debut=b_bout, fin="bloc", bloc_fin=b_bout),
          vues=(AV, HAUT))
    poser("pinceau_bloc_arrondi_L", el(3.6, 2.8), "Brasserie capitonnée", dict(BL, angle="arrondi", rayon=0.4), vues=(AV, HAUT))
    poser("pinceau_bloc_biseau_L", el(3.6, 2.8), "Brasserie capitonnée", dict(BL, angle="biseau"), vues=(HAUT,))
    poser("pinceau_bloc_vif_L", el(3.6, 2.8), "Brasserie capitonnée", dict(BL, angle="onglet", debut="quart"), vues=(HAUT,))
    poser("pinceau_bloc_libre_deforme", libre(), "Brasserie capitonnée", BL, vues=(AV, HAUT))
    poser("pinceau_bloc_libre_oriente", libre(), "Brasserie capitonnée", dict(BL, pose_bloc="orienter"), vues=(HAUT,))
    poser("pinceau_bloc_cercle", cercle(1.6), "Brasserie capitonnée", BL, vues=(HAUT,))
    for aj in ("etirer", "espacer", "couper"):
        poser("pinceau_bloc_%s" % aj, droite(3.3), "Brasserie capitonnée", dict(BL, ajustement=aj), vues=(DOS,))
    poser("pinceau_bloc_pas_1m", droite(4.0), "Brasserie capitonnée", dict(BL, pas_bloc=1.0, ajustement="espacer"), vues=(DOS,))
    poser("pinceau_predefini_bloc_angle_bouts", el(3.6, 2.8), "Art déco cannelée",
          dict(angle="bloc", bloc_angle=b_ang, debut="bloc", bloc_debut=b_bout, fin="bloc", bloc_fin=b_bout), vues=(AV, HAUT))
    poser("pinceau_sans_bloc_designe", el(), "Art déco cannelée", {"motif": "bloc", "angle": "bloc", "debut": "bloc"})
    # les quatre cas prédéfinis demandés : angle arrondi, angle biseauté, bout net, bout en quart de tour
    x, y = origine()
    place[0] += 1
    c1 = courbe(rg.PolylineCurve([P3(x, y), P3(x + 3.2, y), P3(x + 3.2, y + 2.6)]))
    c2 = courbe(rg.PolylineCurve([P3(x + 5.0, y), P3(x + 8.2, y), P3(x + 8.2, y + 2.6)]))
    o1 = poser("quatre_cas_arrondi_net_quart", c1, "Art déco cannelée", {"angle": "arrondi", "debut": "droite", "fin": "quart"}, vues=())
    o2 = poser("quatre_cas_biseau_quart_net", c2, "Brasserie capitonnée", {"angle": "biseau", "debut": "quart", "fin": "droite"}, vues=())
    if o1 is not None and o2 is not None:
        bb = doc.Objects.FindId(o1).Geometry.GetBoundingBox(True)
        bb.Union(doc.Objects.FindId(o2).Geometry.GetBoundingBox(True))
        capture("quatre_cas", bb, (-0.35, 1.0, 0.75))
        capture("quatre_cas_dessus", bb, HAUT)

    # 6. Fenêtre : onglets et cibles de modulation (sans l'ouvrir)
    sp = GB.spec("Vague (modulée)")
    dire("onglets : %s ; réglages visibles : %s" % (
        [t for t, _p in sp["tabs"]], [p.label for _t, ps in sp["tabs"] for p in ps if not getattr(p, "avance", False)]))
    dire("sélecteur : %s" % sorted(GB.familles()[GB.CATEGORIE][GB.FAMILLE], key=lambda e: e[0])[0:1])

    if not LEGER:   # vue d'ensemble
        boite = rg.BoundingBox.Empty
        for o in doc.Objects:
            if o.Id not in avant_objets:
                if o.Id in CREES:
                    boite.Union(o.Geometry.GetBoundingBox(True))
        capture("ensemble", boite, (-0.3, -0.6, 1.0))
except Exception:
    dire("ERREUR\n" + traceback.format_exc())
finally:
    try:
        if not LEGER:
            vp.SetCameraLocations(camera[1], camera[0])
            if camera[3]:
                vp.ChangeToParallelProjection(True)
            vp.Camera35mmLensLength = camera[2]
            vp.DisplayMode = camera[4]
        for oid in CREES:                      # seulement ce que ce script a créé, par identifiant
            if oid not in avant_objets and doc.Objects.FindId(oid) is not None:
                doc.Objects.Delete(oid, True)
        for _passe in range(5):
            for d in list(doc.InstanceDefinitions):
                if d is not None and not d.IsDeleted and d.Id in DEFS and d.Id not in avant_defs and not d.InUse(0):
                    doc.InstanceDefinitions.Delete(d.Index, True, True)
        doc.Layers.Delete(calque, False)       # le calque n'est retiré que s'il est vide
        restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in avant_defs]
        dire("Nettoyage : %d objets avant, %d maintenant ; définitions restantes : %s" % (
            len(avant_objets), len(list(doc.Objects)), restes))
        doc.Views.Redraw()
    except Exception:
        dire("ERREUR au nettoyage\n" + traceback.format_exc())
    ecrire_journal()
