# -*- coding: utf-8 -*-
"""Revue des pieds et des corniches dans Rhino, à lancer par _-RunPythonScript (IronPython), ou par
tools/rhino_revue_pieds_corniches_py3.py (Python 3).

Pose, loin du modèle ouvert et sur un calque à part : les 14 modèles de pieds sous un contour type,
des variantes (cercle, contour en L, grande portée, courbe libre, modulation), les 12 profils de
corniche sur une ligne brisée ouverte (onglet rentrant, retours) et en couronnement fermé (onglets
sortants), des variantes (cercle, coins arrondis, courbe libre, mur vertical, pente, modulation).
Contrôle chaque objet (pièces, solides fermés et valides, boîte, temps), écrit
travail/revue/pieds-corniches/rapport_<moteur>.txt, enregistre les captures, puis retire tout."""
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
SORTIE = os.path.join(os.path.dirname(os.path.dirname(RACINE)), "travail", "revue", "pieds-corniches")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
JOURNAL = os.path.join(SORTIE, "rapport_%s.txt" % MOTEUR)
_lignes = []
ETAT = {}


def dire(txt):
    _lignes.append(txt)
    with io.open(JOURNAL, "w", encoding="utf-8") as f:
        f.write(u"\n".join(_lignes) + u"\n")


def principal():
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import System
    import gdl_core as core
    import gdl_pieds as PI
    import gdl_corniches as CO
    import gdl_modulation as M
    doc = sc.doc
    k = core.unit_factor(doc)
    dire(u"Revue pieds-corniches, %s, %s, document « %s », %s par mètre" % (
        MOTEUR, time.strftime("%d/%m %H:%M"), doc.Name or "Sans titre", k))
    ETAT["objets"] = set(o.Id for o in doc.Objects)
    ETAT["defs"] = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    boite_doc = rg.BoundingBox.Empty
    for o in doc.Objects:
        boite_doc.Union(o.Geometry.GetBoundingBox(False))
    X0 = (boite_doc.Max.X / k if boite_doc.IsValid else 0.0) + 30.0
    Y0 = boite_doc.Min.Y / k if boite_doc.IsValid else 0.0
    calque = doc.Layers.FindByFullPath("revue pieds-corniches", -1)
    if calque < 0:
        lay = rdo.Layer()
        lay.Name = "revue pieds-corniches"
        calque = doc.Layers.Add(lay)
    attr0 = rdo.ObjectAttributes()
    attr0.LayerIndex = calque
    groupes = []     # (nom, boîte, genre)
    bilan = {"objets": 0, "ouverts": 0, "invalides": 0, "vides": 0}

    def P(x, y, z=0.0):
        return rg.Point3d((X0 + x) * k, (Y0 + y) * k, z * k)

    def controler(oid, nom, dt):
        obj = doc.Objects.FindId(oid)
        n = [0, 0, 0, 0]   # pièces, ouvertes, invalides, faces

        def voir(defn):
            for o in defn.GetObjects():
                if isinstance(o, rdo.InstanceObject):
                    voir(o.InstanceDefinition)
                    continue
                g = o.Geometry
                n[0] += 1
                if isinstance(g, rg.Brep):
                    n[3] += g.Faces.Count
                    if not g.IsSolid:
                        n[1] += 1
                    if not g.IsValid:
                        n[2] += 1
        voir(obj.InstanceDefinition)
        bb = obj.Geometry.GetBoundingBox(True)
        bilan["objets"] += 1
        bilan["ouverts"] += 1 if n[1] else 0
        bilan["invalides"] += 1 if n[2] else 0
        bilan["vides"] += 1 if n[0] == 0 else 0
        etat = "OK" if n[0] and not n[1] and not n[2] else "DÉFAUT"
        dire(u"%-6s %-46s %3d pièces, %4d faces, ouvertes %d, invalides %d | %.3f × %.3f × %.3f m, z %.3f..%.3f | %.2f s" % (
            etat, nom, n[0], n[3], n[1], n[2], (bb.Max.X - bb.Min.X) / k, (bb.Max.Y - bb.Min.Y) / k,
            (bb.Max.Z - bb.Min.Z) / k, bb.Min.Z / k, bb.Max.Z / k, dt))
        return bb

    def courbe(crv):
        return doc.Objects.AddCurve(crv, attr0)

    def poly(pts, ferme=True):
        q = [P(*p) for p in pts]
        if ferme:
            q.append(q[0])
        return rg.PolylineCurve(q)

    def pieds(nom, modele, crv, z, valeurs=None, dalle=True):
        t0 = time.time()
        cid = courbe(crv)
        try:
            oid = PI.creer(PI.spec(modele), cid, valeurs, False)
            if oid is None:
                dire(u"REFUS  %s" % nom)
                return None
            bb = controler(oid, nom, time.time() - t0)
        except Exception:
            dire(u"ERREUR %s\n%s" % (nom, traceback.format_exc()))
            return None
        if dalle:   # le dessous du meuble, pour l'échelle
            try:
                srf = rg.Surface.CreateExtrusion(crv, rg.Vector3d(0, 0, 0.03 * k))
                b = srf.ToBrep().CapPlanarHoles(doc.ModelAbsoluteTolerance)
                a = attr0.Duplicate()
                a.ObjectColor = System.Drawing.Color.FromArgb(214, 208, 198)
                a.ColorSource = rdo.ObjectColorSource.ColorFromObject
                doc.Objects.AddBrep(b, a)
                bb.Union(b.GetBoundingBox(True))
            except Exception:
                pass
        return bb

    def corniche(nom, cle, crv, valeurs=None):
        t0 = time.time()
        cid = courbe(crv)
        try:
            oid = CO.creer(CO.spec(cle), cid, valeurs, False)
            if oid is None:
                dire(u"REFUS  %s" % nom)
                return None
            return controler(oid, nom, time.time() - t0)
        except Exception:
            dire(u"ERREUR %s\n%s" % (nom, traceback.format_exc()))
            return None

    def groupe(nom, boites, genre):
        bb = rg.BoundingBox.Empty
        for b in boites:
            if b is not None:
                bb.Union(b)
        if bb.IsValid:
            groupes.append((nom, bb, genre))

    # ------------------------------------------------------------------ pieds : les 14 modèles
    dire(u"\n== Pieds, modèles par défaut (contour 0,90 × 0,45 m)")
    boites = []
    for i, m in enumerate(PI.MODELES):
        h = PI.CATALOGUE[m]["defauts"]["hauteur"]
        x, y = (i % 5) * 1.6, (i // 5) * 1.5
        c = poly([(x, y, h), (x + 0.9, y, h), (x + 0.9, y + 0.45, h), (x, y + 0.45, h)])
        boites.append(pieds(u"pieds %s" % m, m, c, h))
        if i % 5 == 4 or i == len(PI.MODELES) - 1:
            groupe("pieds_%d" % (i // 5 + 1), boites, "pieds")
            boites = []
    dire(u"\n== Pieds, variantes")
    y = 5.0
    boites = []
    boites.append(pieds(u"fuseau sous un cercle Ø 0,90", "fuseau",
                        rg.ArcCurve(rg.Circle(rg.Plane(P(0.45, y + 0.45, 0.18), rg.Vector3d.ZAxis), 0.45 * k)), 0.18))
    boites.append(pieds(u"tulipe sous un cercle Ø 1,10", "tulipe",
                        rg.ArcCurve(rg.Circle(rg.Plane(P(2.2, y + 0.55, 0.70), rg.Vector3d.ZAxis), 0.55 * k)), 0.70))
    boites.append(pieds(u"gaine sous un contour en L", "gaine",
                        poly([(3.6, y, 0.22), (4.8, y, 0.22), (4.8, y + 0.45, 0.22), (4.05, y + 0.45, 0.22),
                              (4.05, y + 1.0, 0.22), (3.6, y + 1.0, 0.22)]), 0.22))
    boites.append(pieds(u"plinthe sous un cercle Ø 0,80", "plinthe",
                        rg.ArcCurve(rg.Circle(rg.Plane(P(6.0, y + 0.4, 0.08), rg.Vector3d.ZAxis), 0.4 * k)), 0.08))
    groupe("pieds_variantes_1", boites, "pieds")
    y = 7.2
    boites = []
    boites.append(pieds(u"rond, 2,60 m (pieds intermédiaires)", "rond",
                        poly([(0, y, 0.25), (2.6, y, 0.25), (2.6, y + 0.5, 0.25), (0, y + 0.5, 0.25)]), 0.25))
    boites.append(pieds(u"patin, 2,40 m (cadre intermédiaire)", "patin",
                        poly([(3.2, y, 0.25), (5.6, y, 0.25), (5.6, y + 0.5, 0.25), (3.2, y + 0.5, 0.25)]), 0.25))
    groupe("pieds_variantes_2", boites, "pieds")
    y = 9.0
    boites = []
    arr = rg.Curve.CreateFilletCornersCurve(
        poly([(0, y, 0.30), (1.2, y, 0.30), (1.2, y + 0.6, 0.30), (0, y + 0.6, 0.30)]), 0.15 * k,
        doc.ModelAbsoluteTolerance, doc.ModelAngleToleranceRadians)
    if arr is not None:
        boites.append(pieds(u"sabre sous un rectangle à coins arrondis", "sabre", arr, 0.30))
    lfo = dict(M.nouveau_module("rampe"), nom="Rampe")
    mod = {"actif": 1, "modules": [lfo],
           "liens": [M.nouveau_lien("Rampe", "pied", "haut", bornes=M.cible("haut", "", 0.03, 0.08, 0.005)[2]),
                     M.nouveau_lien("Rampe", "pied", "inclinaison", bornes=M.cible("inclinaison", "", 0.0, 15.0, 1.0)[2])]}
    boites.append(pieds(u"tourné modulé (section et inclinaison en rampe)", "tourne",
                        poly([(2.0, y, 0.20), (4.4, y, 0.20), (4.4, y + 0.6, 0.20), (2.0, y + 0.6, 0.20)]), 0.20,
                        {"pied_portee": 0.5, "modulation": mod}))
    boites.append(pieds(u"compas haut de table (0,72 m)", "compas",
                        poly([(5.2, y, 0.72), (6.8, y, 0.72), (6.8, y + 0.8, 0.72), (5.2, y + 0.8, 0.72)]), 0.72,
                        {"pied_hauteur": 0.72}))
    groupe("pieds_variantes_3", boites, "pieds")
    # refus attendus
    c = courbe(rg.LineCurve(P(0, 11, 0), P(1, 11, 0)))
    r = PI.creer(PI.spec("fuseau"), c, None, False)
    dire(u"%-6s courbe ouverte refusée pour des pieds" % ("OK" if r is None else u"DÉFAUT"))

    # ------------------------------------------------------------------ corniches : les 12 profils
    YC = 14.0
    dire(u"\n== Corniches, profils par défaut sur une ligne brisée ouverte (onglet rentrant, retours)")
    boites = []
    for i, cle in enumerate(CO.PROFILS):
        x, y = (i % 4) * 1.5, YC + (i // 4) * 1.3
        c = poly([(x, y, 0.4), (x + 0.9, y, 0.4), (x + 0.9, y + 0.6, 0.4)], False)
        boites.append(corniche(u"corniche %s" % cle, cle, c))
        if i % 4 == 3:
            groupe("corniches_%d" % (i // 4 + 1), boites, "corniche")
            boites = []
    YK = YC + 5.0
    dire(u"\n== Couronnements fermés 0,80 × 0,40 m (onglets sortants)")
    boites = []
    for i, cle in enumerate(CO.PROFILS):
        x, y = (i % 4) * 1.5, YK + (i // 4) * 1.0
        c = poly([(x, y, 0.4), (x + 0.8, y, 0.4), (x + 0.8, y + 0.4, 0.4), (x, y + 0.4, 0.4)])
        boites.append(corniche(u"couronnement %s" % cle, cle, c, {"corniche_emploi": "couronnement"}))
        if i % 4 == 3:
            groupe("couronnements_%d" % (i // 4 + 1), boites, "couronnement")
            boites = []
    YV = YK + 4.0
    dire(u"\n== Corniches, variantes")
    boites = []
    boites.append(corniche(u"plinthe doucine autour d'un cercle Ø 0,80", "doucine",
                           rg.ArcCurve(rg.Circle(rg.Plane(P(0.4, YV + 0.4, 0), rg.Vector3d.ZAxis), 0.4 * k)),
                           {"corniche_emploi": "plinthe"}))
    arr = rg.Curve.CreateFilletCornersCurve(
        poly([(1.6, YV, 0.4), (3.0, YV, 0.4), (3.0, YV + 0.8, 0.4), (1.6, YV + 0.8, 0.4)]), 0.2 * k,
        doc.ModelAbsoluteTolerance, doc.ModelAngleToleranceRadians)
    if arr is not None:
        boites.append(corniche(u"corniche composée dans une pièce à coins arrondis", "haussmann", arr))
    libre = rg.Curve.CreateInterpolatedCurve([P(3.8, YV, 0.4), P(4.4, YV + 0.5, 0.4), P(5.2, YV + 0.1, 0.4),
                                              P(5.8, YV + 0.7, 0.4)], 3)
    boites.append(corniche(u"cavet sur une courbe libre ouverte", "cavet", libre))
    groupe("corniches_variantes_1", boites, "corniche")
    YW = YV + 1.8
    boites = []
    pc = rg.PolyCurve()
    pc.Append(rg.LineCurve(P(0, YW, 0.4), P(0.8, YW, 0.4)))
    pc.Append(rg.ArcCurve(rg.Arc(P(0.8, YW, 0.4), P(1.2, YW + 0.3, 0.4), P(0.8, YW + 0.6, 0.4))))
    pc.Append(rg.LineCurve(P(0.8, YW + 0.6, 0.4), P(0, YW + 0.6, 0.4)))
    boites.append(corniche(u"gradins : droite, arc non tangent, droite", "gradins", pc,
                           {"corniche_emploi": "couronnement", "corniche_cote": "droite"}))
    cadre = rg.PolylineCurve([P(2.0, YW, 0.2), P(2.9, YW, 0.2), P(2.9, YW, 0.9), P(2.0, YW, 0.9), P(2.0, YW, 0.2)])
    boites.append(corniche(u"cimaise tore en cadre sur un mur vertical", "tore", cadre, {"corniche_emploi": "cimaise"}))
    boites.append(corniche(u"bandeau sur une droite en pente", "bandeau",
                           rg.LineCurve(P(3.6, YW, 0.2), P(4.8, YW, 0.7)), {"corniche_emploi": "cimaise"}))
    lfo = dict(M.nouveau_module("lfo"), nom="LFO", periodes=3.0)
    mod = {"actif": 1, "modules": [lfo], "liens": [M.nouveau_lien("LFO", "corniche", "saillie", bornes=M.cible("saillie", "", 0.05, 0.16)[2])]}
    boites.append(corniche(u"gorge modulée (saillie en sinus)", "gorge",
                           poly([(5.4, YW, 0.4), (7.4, YW, 0.4), (7.4, YW + 0.8, 0.4)], False), {"modulation": mod}))
    groupe("corniches_variantes_2", boites, "corniche")
    c = courbe(rg.LineCurve(P(0, YW + 2, 0), P(0, YW + 2, 1)))
    r = CO.creer(CO.spec("doucine"), c, None, False)
    dire(u"%-6s droite verticale refusée pour une corniche" % ("OK" if r is None else u"DÉFAUT"))

    # ------------------------------------------------------------------ interface (sans fenêtre modale)
    dire(u"\n== Interface")
    try:
        import gdl_modulation_fenetre as MF
        for sp in (PI.spec("gaine"), CO.spec("gradins")):
            tabs = list(sp["tabs"]) + [t for t in [MF.onglet(sp)] if t]
            vals = core.defaults_of(sp["tabs"], sp["general"])
            dlg = core.OptionsDialog(sp["dialog_title"], sp["general"], tabs, vals, k, core.unit_label(doc),
                                     sp["constrain"], None, None)
            dire(u"OK     fenêtre « %s » construite, onglets : %s" % (sp["dialog_title"], ", ".join(t for t, _p in tabs)))
            try:
                dlg.Dispose()
            except Exception:
                pass
        v = PI.spec("fuseau")["constrain"]({"pied_modele": "tulipe", "pied_hauteur": 0.18}, "pied_modele")
        dire(u"%-6s changement de modèle -> hauteur %.2f m (défaut de la tulipe : 0,70)" % (
            "OK" if abs(v["pied_hauteur"] - 0.70) < 1e-9 else u"DÉFAUT", v["pied_hauteur"]))
        dire(u"OK     sélecteur : %d pieds, %d profils" % (
            len(PI.familles()[PI.CATEGORIE]["Pieds"]), len(CO.familles()[CO.CATEGORIE]["Corniche"])))
        p = PI.pied("fuseau")
        dire(u"OK     PI.pied(fuseau) : %d pièces, boîte %.3f × %.3f × %.3f, tête %s, débord %.3f" % (
            p.pieces, p.boite.Max.X - p.boite.Min.X, p.boite.Max.Y - p.boite.Min.Y, p.boite.Max.Z - p.boite.Min.Z,
            p.tete, p.debord))
        for m in PI.MODELES:   # chaque pied seul : solide fermé, posé au sol, tête à la hauteur
            if PI.CATALOGUE[m]["genre"] == "contour":
                continue
            p = PI.pied(m)
            ok = p.solide and abs(p.boite.Min.Z) < 1e-4 and abs(p.boite.Max.Z - p.hauteur) < 2e-3
            dire(u"%-6s pied %-8s seul : z %.4f..%.4f pour %.3f, %d pièces, fermé %s" % (
                "OK" if ok else u"DÉFAUT", m, p.boite.Min.Z, p.boite.Max.Z, p.hauteur, p.pieces, p.solide))
        c = CO.corniche([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], "doucine", ferme=True, emploi="couronnement")
        dire(u"%-6s CO.corniche(points fermés) : %d pièce(s), fermé %s, %d faces, messages %s" % (
            "OK" if c.solide and c.pieces == 1 else u"DÉFAUT", c.pieces, c.solide, c.faces, c.messages))
    except Exception:
        dire(u"ERREUR interface\n%s" % traceback.format_exc())

    dire(u"\nBilan : %(objets)d objets posés, %(ouverts)d avec un volume ouvert, %(invalides)d invalides, %(vides)d vides" % bilan)

    # ------------------------------------------------------------------ captures
    vue = None
    for v in doc.Views:
        if v.ActiveViewport.IsPerspectiveProjection:
            vue = v
            break
    vue = vue or doc.Views.ActiveView
    vp = vue.ActiveViewport
    camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
    mode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
    angles = {"pieds": [("a", (-0.55, -1.0, 0.42)), ("b", (0.9, -0.6, -0.12))],
              "corniche": [("a", (-0.2, 1.0, -0.45)), ("b", (-1.0, 0.35, 0.5))],
              "couronnement": [("a", (-0.55, -1.0, 0.5)), ("b", (0.8, -0.7, -0.25))]}
    try:
        for nom, bb, genre in groupes:
            for suf, d in angles[genre]:
                try:
                    v = rg.Vector3d(*d)
                    v.Unitize()
                    c = bb.Center
                    vp.SetCameraLocations(c, c + v * bb.Diagonal.Length * 2.0)
                    vp.ZoomBoundingBox(bb)
                    vue.Redraw()
                    chemin = os.path.join(SORTIE, "%s_%s_%s.png" % (nom, suf, MOTEUR))
                    taille = System.Drawing.Size(1700, 950)
                    bmp = vue.CaptureToBitmap(taille, mode) if mode is not None else vue.CaptureToBitmap(taille)
                    bmp.Save(chemin)
                except Exception:
                    dire(u"ERREUR capture %s\n%s" % (nom, traceback.format_exc()))
        dire(u"Captures : %d groupes dans %s" % (len(groupes), SORTIE))
    finally:
        vp.SetCameraLocations(camera[1], camera[0])
        vp.Camera35mmLensLength = camera[2]



def nettoyer():
    import scriptcontext as sc
    doc = sc.doc
    if "objets" not in ETAT:
        return
    for o in list(doc.Objects):
        if o.Id not in ETAT["objets"]:
            doc.Objects.Delete(o, True)
    for _passe in range(6):
        for d in list(doc.InstanceDefinitions):
            if d is not None and not d.IsDeleted and d.Id not in ETAT["defs"] and not d.InUse(0):
                doc.InstanceDefinitions.Delete(d.Index, True, True)
    try:
        i = doc.Layers.FindByFullPath("revue pieds-corniches", -1)
        if i >= 0:
            doc.Layers.Delete(i, True)
    except Exception:
        pass
    restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in ETAT["defs"]]
    dire(u"Nettoyage : %d objets avant, %d maintenant ; définitions restantes : %s" % (
        len(ETAT["objets"]), len(list(doc.Objects)), restes))
    doc.Views.Redraw()


try:
    principal()
except Exception:
    dire(u"ERREUR générale\n%s" % traceback.format_exc())
try:
    if not os.path.exists(os.path.join(SORTIE, "garder.txt")):   # garder.txt : laisse les objets pour les regarder
        nettoyer()
except Exception:
    dire(u"ERREUR nettoyage\n%s" % traceback.format_exc())
dire(u"FIN")
