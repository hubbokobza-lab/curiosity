#! python 3
# -*- coding: utf-8 -*-
"""Vignettes du sélecteur, à partir de la géométrie que l'outil pose vraiment (Rhino 8 ou 9).

Pour chaque entrée sans vignette : pose par curiosity.poser, mise à plat des blocs, axonométrie toujours la même
(verticales droites, mode Rendu, fond blanc, sans sol visible), puis effacement de tout ce qui a été créé, par identifiants. La courbe ou la
surface de départ est montrée en bleu : on voit ce qu'il faut tracer.
Dans un document VIDE seulement :  _-RunPythonScript ".../tools/rhino_vignettes.py"
Un passage s'arrête au bout de DUREE secondes ; relancer jusqu'à « 0 à faire ». Pour refaire une vignette, effacer son
fichier. Réglages facultatifs, dans sc.sticky["curiosity_vignettes"] : {"sortie", "seulement" (début de choix), "duree"}.
Journal : <sortie>/../vignettes.log (hors git)."""
import io
import os
import sys
import time
import traceback

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(ICI, ".."))
for _p in (os.path.join(RACINE, "rhino"), RACINE):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)
_noms = set(f[:-3] for f in os.listdir(os.path.join(RACINE, "rhino")) if f.endswith(".py")) | {"gdl"}
for _n in [n for n in sys.modules if n.split(".")[0] in _noms]:
    del sys.modules[_n]

import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import System
import System.Drawing as sd
import curiosity
import gdl_catalogue as cat

REGLAGES = dict(sc.sticky.get("curiosity_vignettes") or {})
SORTIE = REGLAGES.get("sortie") or cat.VIGNETTES
SEULEMENT = tuple(REGLAGES.get("seulement") or ())
DUREE = float(REGLAGES.get("duree") or 45)
COTE, PRISE = 512, 1024                      # image rangée, image prise (réduite de moitié : bords lisses)
PLEIN = 0.80                                 # part de l'image occupée par l'objet
BLEU = sd.Color.FromArgb(40, 110, 200)
FONDU = 0.10                                 # bord où l'image rejoint le blanc : l'ombre du sol n'est pas coupée net
REGARD = rg.Vector3d(*cat.REGARD)            # de l'avant droit, un peu au-dessus : le même que l'aperçu des options
ESCALIER = rg.Vector3d(*cat.REGARD_ESCALIER)
DESSOUS = rg.Vector3d(-0.55, 0.80, 0.22)     # corniches : vues d'en bas, comme au plafond
ILOT = [(0.0, 0.0), (0.9, -0.12), (1.9, 0.0), (2.5, 0.55), (2.25, 1.2), (1.6, 1.25), (1.05, 1.02), (0.45, 1.2), (-0.2, 1.1), (-0.45, 0.55)]
TAPIS = rg.Vector3d(-0.42, 0.62, -0.95)
MUR = rg.Vector3d(-0.42, 0.88, -0.16)        # cadres, fenêtres : presque de face

doc = Rhino.RhinoDoc.ActiveDoc
sc.doc = doc
m = curiosity.core.unit_factor(doc)


def pt(x, y, z=0.0):
    return rg.Point3d(x * m, y * m, z * m)


def ligne(*pts):
    return rg.PolylineCurve([pt(*p) for p in pts])


def rectangle(a, b, z=0.0):
    return ligne((0, 0, z), (a, 0, z), (a, b, z), (0, b, z), (0, 0, z))


# ----------------------------------------------------------------------------
# Une scène par outil : (outil, entrée, réglages, regard, montrer l'entrée)
# ----------------------------------------------------------------------------
def scene(choix):
    outil, _s, var = choix.partition(":")
    if outil in ("MOBILIER", "MOBILIER2"):
        return "mobilier:" + var, pt(0, 0), {}, REGARD, False
    if outil == "GARDE-CORPS":
        return "garde-corps:" + var, ligne((0, 0), (2.2, 0), (2.2, 1.3)), {}, REGARD, False
    if outil == "MAIN":
        forme = var.partition("|")[2]
        if forme == "courbe":
            arc = rg.Arc(pt(0, 0), pt(1.9, 0.75), pt(2.7, 2.6)).ToNurbsCurve()
            return "escalier:courbe", arc, {}, ESCALIER, False
        if forme == "tremie":
            return "escalier:tremie", rectangle(2.6, 2.4), {"retourner": 1}, ESCALIER, True
        return "escalier:" + forme, pt(0, 0), {}, ESCALIER, False
    if outil == "MUR-RIDEAU":
        l = 3.0
        s = rg.NurbsSurface.CreateFromCorners(pt(0, 0), pt(l, 0), pt(l, 0, 2.6), pt(0, 0, 2.6))
        if var == u"Façade":                  # un mur percé d'une baie : la trame s'y cale
            tour = [rg.PolylineCurve([pt(x, 0, z) for x, z in ((c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3]), (c[0], c[1]))]) for c in ((0, 0, l, 2.6), (1.1, .9, 2.0, 2.1))]
            s = max(rg.Brep.CreatePlanarBreps(tour, doc.ModelAbsoluteTolerance), key=lambda b: b.GetArea())
            if s.Faces[0].NormalAt(s.Faces[0].Domain(0).Mid, s.Faces[0].Domain(1).Mid).Y > 0:
                s.Flip()
        return "mur-rideau:" + var, s, {}, MUR, False
    if outil == "FENETRE":
        v = rg.Box(rg.BoundingBox(pt(0, 0), pt(2.0, 0.3, 2.3))).ToBrep()
        return "fenetre", (v, pt(1.0, 0, 1.4)), {"l": 1.2, "h": 1.35, "allege": 0.6}, MUR, True
    if outil == "MOULURE":
        d = 0.32 if var == "element" else 0.16   # tracé court : le bout du profil se lit
        reg = {}
        if var == "dessine":                 # un profil dessiné à la main, pour l'exemple
            pr = [(0, 0), (0, -0.11), (0.012, -0.11), (0.02, -0.085), (0.045, -0.06), (0.05, -0.03), (0.075, -0.02), (0.075, 0), (0, 0)]
            reg = {"profil": rg.PolylineCurve([pt(x, 0, z) for x, z in pr]), "accroche": pt(0, 0)}
        if var == "element":
            reg = {"element": "bloc:" + bloc_exemple(), "pas": 0.09}
        haut = var.startswith("corniche") or var == "dessine"
        return "moulure:" + var, ligne((d, d), (d, 0), (0, 0)), reg, DESSOUS if haut else REGARD, True
    if outil == "CUISINE" and var == u"Îlot":
        c = rg.Curve.CreateInterpolatedCurve([pt(x, y) for x, y in ILOT + ILOT[:1]], 3, rg.CurveKnotStyle.ChordPeriodic)
        return "cuisine:" + var, c, {"facades": "cannelee", "prise": "aucune", "teinte_facades": "noyer", "teinte_plan": "pierre_claire", "sur_ilot": "deux"}, REGARD, False
    if outil == "CUISINE":
        return "cuisine:" + var, ligne((0, 0), (3.6, 0)), {}, REGARD, False
    if outil == "BANQUETTE":
        if var.startswith(u"Fer à cheval") or var.startswith("Fosse"):
            return "banquette:" + var, ligne((0, 0), (0, 2.4), (3.0, 2.4), (3.0, 0)), {}, REGARD, False
        return "banquette:" + var, ligne((2.6, 0), (0, 0)), {}, REGARD, False
    if outil == "COUSSIN":               # se font aussi sans Rhino : tools/vignettes_coussins.py
        return "coussin:" + var, rectangle(0.45, 0.45, 0.1), {}, REGARD, False
    if outil == "PIEDS":
        return "pieds:" + var, rectangle(0.9, 0.45, 0), {}, REGARD, True
    if outil == "CADRE":
        return "cadre:" + var, pt(0, 0, 1.5), {"direction": -90}, MUR, False
    if outil == "TAPIS":                 # vu de plus haut : c'est son dessin qu'on choisit
        img = os.path.join(os.path.expanduser("~/Library/Application Support/Curiosity/images"), "peinture-02-water-lilies-agapanthus.jpg")
        return "tapis:" + var, pt(0, 0), {"fichier": img} if var == "image" else {}, TAPIS, False
    if outil == "TAPIS-ENSEMBLE":
        return "tapis-superposes:" + var, pt(0, 0), {}, TAPIS, False
    if outil == "DISPOSITION":           # se font aussi sans Rhino : tools/vignettes_mobilier.py
        return "disposition:" + var, pt(0, 0), {}, REGARD, False
    if outil == "PARTERRE":              # de même
        return "parterre", (rectangle(9.0, 9.0), ligne((2.5, 0.6), (4.5, 1.0), (6.5, 0.6))), {}, REGARD, False
    if outil == "RIDEAU":                # la vignette livrée est faite sans Rhino : tools/vignettes_mobilier.py RIDEAU:rideau
        return "rideau", rg.NurbsSurface.CreateFromCorners(pt(0, 0), pt(2.0, 0), pt(2.0, 0, 2.4), pt(0, 0, 2.4)), {"ouverture": 0.35}, REGARD, True
    if outil == "EMPRISE":
        if var == "cadres":                  # un mur, vu presque de face
            return "emprise:" + var, ligne((0, 0, 0.9), (1.9, 0, 0.9), (1.9, 0, 2.1), (0, 0, 2.1), (0, 0, 0.9)), {}, MUR, True
        if var == "luminaires_ligne":        # ces trois-là se font aussi sans Rhino : tools/vignettes_mobilier.py
            return "emprise:" + var, ligne((0, 0), (1.6, 0.5), (3.2, 0)), {"pas": 0.7, "marge": 0.1}, REGARD, True
        if var == "luminaires_grappe":
            return "emprise:" + var, rectangle(1.2, 1.2), {}, REGARD, True
        if var == "appliques":
            return "emprise:" + var, ligne((0, 0), (3.2, 0), (3.2, 0, 2.4), (0, 0, 2.4), (0, 0)), {"pas": 0.7}, MUR, True
        a, b = {"salons": (8.5, 6.0), "tables": (8.5, 5.5), "luminaires": (4.2, 3.0), "vegetation": (3.2, 2.3)}.get(var, (6.0, 4.5))
        reg = {"densite": 1.0, "distance": 1.0} if var == "luminaires" else {}
        return "emprise:" + var, rectangle(a, b), reg, rg.Vector3d(-0.55, 0.80, -0.80), True
    if outil == "VEGETATION":
        return "vegetation:" + var, pt(0, 0), {}, rg.Vector3d(-0.55, 0.80, -0.30), False
    raise ValueError(u"Aucune scène prévue pour « %s » : l'ajouter dans tools/rhino_vignettes.py." % choix)


def bloc_exemple():
    """Petit motif répété (perle entre deux filets) pour la moulure « Élément répété »."""
    nom = "Vignette Curiosity motif"
    if doc.InstanceDefinitions.Find(nom) is None:
        g = [rg.Sphere(pt(0.0, 0.0, 0.03), 0.026 * m).ToBrep(),
             rg.Box(rg.BoundingBox(pt(-0.045, -0.012), pt(0.045, 0.012, 0.012))).ToBrep()]
        attrs = []
        for c in ((196, 160, 96), (150, 112, 72)):
            a = rdo.ObjectAttributes()
            a.ColorSource, a.ObjectColor = rdo.ObjectColorSource.ColorFromObject, sd.Color.FromArgb(*c)
            attrs.append(a)
        doc.InstanceDefinitions.Add(nom, "", rg.Point3d.Origin, g, attrs)
    return nom


# ----------------------------------------------------------------------------
# Mise à plat et matières
# ----------------------------------------------------------------------------
def a_plat(o, xf, couleur, out):
    """(géométrie, couleur, indice de matériau) de l'objet, blocs ouverts."""
    if isinstance(o, rdo.InstanceObject):
        c = o.Attributes.DrawColor(doc) if o.Attributes.ColorSource == rdo.ObjectColorSource.ColorFromObject else couleur
        for q in o.InstanceDefinition.GetObjects():
            a_plat(q, rg.Transform.Multiply(xf, o.InstanceXform), c, out)
        return
    a = o.Attributes
    if a.LayerIndex >= 0 and doc.Layers[a.LayerIndex].Name == curiosity.core.GUIDE_LAYER:
        return
    if isinstance(o.Geometry, (rg.Curve, rg.Point, rg.TextDot, rg.AnnotationBase, rg.Hatch)):
        return
    g = o.Geometry.Duplicate()
    g.Transform(xf)
    if isinstance(g, rg.Mesh) and not g.IsValid:     # faces de surface nulle : Rhino refuserait la copie
        g.Faces.ConvertQuadsToTriangles()
        g.Faces.CullDegenerateFaces()
    c = a.ObjectColor if a.ColorSource == rdo.ObjectColorSource.ColorFromObject else couleur
    i = a.MaterialIndex if a.MaterialSource == rdo.ObjectMaterialSource.MaterialFromObject else -1
    out.append((g, c, i))


def matiere(c, cache):
    k = (c.R, c.G, c.B)
    if k not in cache:
        x = rdo.Material()
        x.Name = "Vignette %d %d %d" % k
        x.DiffuseColor = sd.Color.FromArgb(*k)
        cache[k] = doc.Materials.Add(x)
    return cache[k]


# ----------------------------------------------------------------------------
# Prise de vue
# ----------------------------------------------------------------------------
def points_de(geos):
    out = []
    for g in geos:
        if isinstance(g, rg.Mesh):
            n = g.Vertices.Count
            out += [rg.Point3d(g.Vertices[i]) for i in range(0, n, max(1, n // 400))]
        elif isinstance(g, rg.Curve):
            out += [g.PointAt(g.Domain.ParameterAt(i / 24.0)) for i in range(25)]
        else:
            out += list(g.GetBoundingBox(True).GetCorners())
            if isinstance(g, rg.Brep) and g.Vertices.Count:
                out[-8:] = [v.Location for v in g.Vertices] + [e.PointAtNormalizedLength(0.5) for e in g.Edges]
    return [p for p in out if p.IsValid]


def cadrer(vp, pts, regard):
    """Axonométrie : même direction pour tous, verticales verticales ; l'objet remplit PLEIN de l'image, au centre."""
    d = rg.Vector3d(regard)
    d.Unitize()
    droite = rg.Vector3d.CrossProduct(d, rg.Vector3d.ZAxis)
    droite.Unitize()
    haut = rg.Vector3d.CrossProduct(droite, d)
    o = rg.BoundingBox(pts).Center
    us, vs = [(p - o) * droite for p in pts], [(p - o) * haut for p in pts]
    cible = o + droite * ((max(us) + min(us)) / 2) + haut * ((max(vs) + min(vs)) / 2)
    demi = max(max(us) - min(us), max(vs) - min(vs)) / 2 / PLEIN
    loin = rg.BoundingBox(pts).Diagonal.Length * 3
    vp.ChangeToParallelProjection(True)
    vp.SetCameraLocations(cible, cible - d * loin)
    vp.CameraUp = rg.Vector3d.ZAxis
    vi = rdo.ViewportInfo(vp)
    a = vp.Size.Width / float(vp.Size.Height) if vp.Size.Height else 1.0            # le carré utile tient dans le petit côté de la vue
    l, h = (demi * a, demi) if a > 1 else (demi, demi / a)
    vi.SetFrustum(-l, l, -h, h, loin * 0.01, loin * 3)
    vp.SetViewProjection(vi, True)


def photographier(vue, mode, chemin):
    vue.CaptureToBitmap(sd.Size(256, 256), mode)     # premier passage : ombres et maillages se calculent
    bmp = vue.CaptureToBitmap(sd.Size(PRISE, PRISE), mode)
    petit = sd.Bitmap(COTE, COTE)
    g = sd.Graphics.FromImage(petit)
    g.Clear(sd.Color.White)
    g.InterpolationMode = sd.Drawing2D.InterpolationMode.HighQualityBicubic
    g.DrawImage(bmp, sd.Rectangle(0, 0, COTE, COTE))
    n = int(COTE * FONDU)
    for i in range(n):                       # cadres d'un pixel, du blanc plein au transparent
        a = int(255 * (1 - i / float(n)) ** 1.5)
        g.DrawRectangle(sd.Pen(sd.Color.FromArgb(a, 255, 255, 255), 1), i, i, COTE - 1 - 2 * i, COTE - 1 - 2 * i)
    g.Dispose()
    petit.Save(chemin, sd.Imaging.ImageFormat.Jpeg)


def vivants():
    s = rdo.ObjectEnumeratorSettings()
    s.HiddenObjects = s.LockedObjects = s.IncludeLights = True
    return set(o.Id for o in doc.Objects.GetObjectList(s))


def faire(choix, vue, mode, chemin):
    outil, entree, reglages, regard, montrer = scene(choix)
    avant = vivants()
    ajoutes = []
    try:
        curiosity.poser(outil, entree, **reglages)
        objets = [doc.Objects.FindId(i) for i in vivants() - avant]
        geos = []
        for o in objets:
            if o is not None:
                a_plat(o, rg.Transform.Identity, sd.Color.FromArgb(205, 200, 190), geos)
        if not geos:
            raise ValueError("aucune géométrie")
        tel_quel = outil.startswith("mur-rideau:")   # ses matières sont dans l'objet ; mis à plat, le bois perdrait le sens de son fil
        for i in [] if tel_quel else vivants() - avant:
            doc.Objects.Hide(i, True)
        cache = {}
        for g, c, i in [] if tel_quel else geos:
            a = rdo.ObjectAttributes()
            a.MaterialSource = rdo.ObjectMaterialSource.MaterialFromObject
            a.MaterialIndex = i if i >= 0 else matiere(c, cache)
            i = doc.Objects.Add(g, a)
            if i == System.Guid.Empty:
                raise ValueError("Rhino refuse une pièce de géométrie : la vignette serait incomplète")
            ajoutes.append(i)
        vues = [g for g, _c, _i in geos]
        courbes = [entree] if montrer and isinstance(entree, rg.Curve) else []
        for c in courbes:                    # la courbe à tracer, en bleu, en tube fin pour se voir à toute échelle
            r = c.GetBoundingBox(True).Diagonal.Length * 0.004
            for b in rg.Brep.CreatePipe(c, r, False, rg.PipeCapMode.Round, True, doc.ModelAbsoluteTolerance, 0.05) or []:
                a = rdo.ObjectAttributes()
                a.MaterialSource = rdo.ObjectMaterialSource.MaterialFromObject
                a.MaterialIndex = matiere(BLEU, cache)
                ajoutes.append(doc.Objects.AddBrep(b, a))
        if outil.startswith("moulure:"):     # traits aux arêtes : le relief d'un profil clair ne se voit pas sans eux
            for g in vues:
                for e in (g.Edges if isinstance(g, rg.Brep) else []):
                    a = rdo.ObjectAttributes()
                    a.ColorSource, a.ObjectColor = rdo.ObjectColorSource.ColorFromObject, sd.Color.FromArgb(120, 115, 108)
                    ajoutes.append(doc.Objects.AddCurve(e.DuplicateCurve(), a))
        cadrer(vue.ActiveViewport, points_de(vues + courbes), regard)
        vue.Redraw()
        photographier(vue, mode, chemin)
    finally:
        for i in (vivants() - avant) | set(x for x in ajoutes if x != System.Guid.Empty):
            o = doc.Objects.FindId(i)
            if o is not None:
                doc.Objects.Purge(o)


def main():
    journal = []

    def dire(t):
        journal.append(t)
        print(t)
    if vivants():
        print(u"Vignettes : ouvrir un document vide, celui-ci contient des objets.")
        return
    fams = importer_familles()
    choix = [e["choix"] for e in fams]
    if SEULEMENT:
        choix = [c for c in choix if c.startswith(SEULEMENT)]
    if not os.path.isdir(SORTIE):
        os.makedirs(SORTIE)
    chemin = lambda c: os.path.join(SORTIE, cat.fichier(c) + ".jpg")
    a_faire = [c for c in choix if not os.path.exists(chemin(c)) and c not in sc.sticky.get("curiosity_vignettes_ratees", {})]
    mode = Rhino.Display.DisplayModeDescription.GetDisplayMode(Rhino.Display.DisplayModeDescription.RenderedId)
    r = doc.RenderSettings
    avant = (r.BackgroundStyle, r.BackgroundColorTop, r.AmbientLight, doc.GroundPlane.Enabled, doc.GroundPlane.ShadowOnly,
             doc.GroundPlane.AutoAltitude, r.Skylight.Enabled)
    active = doc.Views.ActiveView
    blocs = set(d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    calques = set(l.Id for l in doc.Layers if not l.IsDeleted)
    vue = None
    t0, faits = time.time(), 0
    try:
        r.BackgroundStyle = Rhino.Display.BackgroundStyle.SolidColor
        r.BackgroundColorTop = sd.Color.White
        r.Skylight.Enabled = True
        doc.RenderSettings = r
        doc.GroundPlane.Enabled = True
        doc.GroundPlane.ShadowOnly = True
        doc.GroundPlane.AutoAltitude = True
        # la vue active, remise comme elle était à la fin (sur Mac, une vue flottante laisse une fenêtre vide derrière elle)
        vp = active.ActiveViewport
        cadre = rdo.ViewportInfo(vp)
        etat = (vp.DisplayMode, vp.ConstructionGridVisible, vp.ConstructionAxesVisible, vp.WorldAxesVisible)
        vue = active
        vp.DisplayMode = mode
        vp.ConstructionGridVisible = vp.ConstructionAxesVisible = vp.WorldAxesVisible = False
        for c in a_faire:
            if time.time() - t0 > DUREE:
                break
            t = time.time()
            try:
                faire(c, vue, mode, chemin(c))
                faits += 1
                dire(u"%s : %.1f s" % (c, time.time() - t))
            except Exception:
                sc.sticky.setdefault("curiosity_vignettes_ratees", {})[c] = 1
                dire(u"RATÉ %s : %s" % (c, u" | ".join(traceback.format_exc().strip().splitlines()[-3:])))
    finally:
        if vue is not None:
            vp.SetViewProjection(cadre, True)
            vp.DisplayMode, vp.ConstructionGridVisible, vp.ConstructionAxesVisible, vp.WorldAxesVisible = etat
        for d in [d for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Name not in blocs]:
            doc.InstanceDefinitions.Delete(d.Index, True, True)
        r = doc.RenderSettings
        r.BackgroundStyle, r.BackgroundColorTop, r.AmbientLight = avant[:3]
        r.Skylight.Enabled = avant[6]
        doc.RenderSettings = r
        doc.GroundPlane.Enabled, doc.GroundPlane.ShadowOnly, doc.GroundPlane.AutoAltitude = avant[3:6]
        for l in [l for l in doc.Layers if not l.IsDeleted and l.Id not in calques][::-1]:   # sous-calques d'abord
            doc.Layers.Delete(l.Index, True)
        doc.Views.Redraw()
        dire(u"%d faites, %d à faire" % (faits, len([c for c in a_faire if not os.path.exists(chemin(c))])))
        with io.open(os.path.join(SORTIE, "..", "vignettes.log"), "a", encoding="utf-8") as f:
            f.write(u"\n".join(journal) + u"\n")


def importer_familles():
    """Les entrées du sélecteur, sans ouvrir de fenêtre ni lancer la commande."""
    import importlib
    fams = {}
    esc = importlib.import_module("escalier").SPEC
    fams["Escaliers"] = {"Escalier": [(l, "MAIN:GDL_Escalier|%s" % v if v else "MAIN:GDL_Escalier", None) for l, v in esc["variantes"]]}
    noms = ("gdl_garde_corps", "gdl_cuisine", "gdl_disposer", "gdl_parterre", "gdl_rideau_tissu", "gdl_pieds", "gdl_moulure", "gdl_tour", "gdl_terre", "gdl_banquette", "gdl_coussin", "gdl_cadre", "gdl_tapis", "gdl_tapis_ensemble",
            "gdl_vegetation", "gdl_mur_rideau", "gdl_fenetre_courbe", "gdl_mobilier_pieces")
    for n in noms:
        for c, f in importlib.import_module(n).familles().items():
            fams.setdefault(c, {}).update(f)
    MO, MP = importlib.import_module("gdl_mobilier"), importlib.import_module("gdl_mobilier_pieces")
    return cat.entrees(fams, dict((x.PREFIX + c, p) for x in (MO, MP) for c, p in x.PIECES.items()))


main()
