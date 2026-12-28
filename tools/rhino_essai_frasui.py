# -*- coding: utf-8 -*-
"""Essai Rhino des menuiseries FRA-SUI 27 : pose dans un mur, percement, validité, deux captures.

    _-RunPythonScript "<projet>/tools/rhino_essai_frasui.py"
Tout est posé à x = -300 m sur le calque « fenetres-portes », vu dans une vue provisoire (celles du
document ne bougent pas). Le nettoyage n'efface que les identifiants notés à la création par ce script ;
dans le doute, il laisse et le signale dans le journal. Ne fait rien si rhino.lock n'est pas au nom de fenetres-portes.
Journal et captures : dossier de la variable FRASUI_SORTIE, sinon essai_frasui/ à côté du projet."""
from __future__ import division, print_function, absolute_import
import io, os, sys, time, traceback
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.environ.get("FRASUI_SORTIE") or os.path.join(os.path.dirname(ROOT), "essai_frasui")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
for d in (os.path.join(ROOT, "rhino"), ROOT, os.path.join(ROOT, "tools")):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
sys.path.remove(ROOT)
sys.path.insert(0, ROOT)
for _n in list(sys.modules):
    if _n == "gdl" or _n.startswith("gdl.") or _n.startswith("gdl_") or _n == "essai_frasui":
        del sys.modules[_n]
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc

VERROU = os.path.join(SORTIE, "verrou.txt")   # chemin du rhino.lock à respecter
CALQUE, X0 = "fenetres-portes", -300.0
LIGNES = []


def dire(*a):
    LIGNES.append(u" ".join(u"%s" % x for x in a))
    with io.open(os.path.join(SORTIE, "journal.txt"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(LIGNES))


CREES = {"objets": [], "definitions": [], "calques": []}   # Guid notés à la création, rien d'autre n'est effacé


def suivre(doc, gdl_core, gdl_mur):
    """Note ce que la pose crée : définitions et calque des guides ; un mur non percé est signalé sans
    ajouter de volume d'ouverture (l'essai n'a donc aucun objet créé hors du registre)."""
    definir, guides, percer = gdl_core.ensure_definition, gdl_core._guide_layer_index, gdl_mur.percer

    def ensure_definition(d, spec, values):
        nom = gdl_core._def_name(spec["id"], values, spec.get("version", ""))
        existait = d.InstanceDefinitions.Find(nom) is not None
        idx, nom = definir(d, spec, values)
        if not existait and idx >= 0:
            CREES["definitions"].append(d.InstanceDefinitions[idx].Id)
        return idx, nom

    def guide(d):
        existait = d.Layers.FindByFullPath(gdl_core.GUIDE_LAYER, -1) >= 0
        idx = guides(d)
        if not existait and idx >= 0:
            CREES["calques"].append(d.Layers[idx].Id)
        return idx

    def percer_note(d, mur_id, trous):
        if not percer(d, mur_id, trous):
            dire("PERCEMENT IMPOSSIBLE")
        return True

    gdl_core.ensure_definition, gdl_core._guide_layer_index, gdl_mur.percer = ensure_definition, guide, percer_note


def nettoyer(doc):
    for oid in CREES["objets"]:
        o = doc.Objects.FindId(oid)
        if o is not None and not o.IsDeleted and not doc.Objects.Delete(oid, True):
            dire("LAISSE objet", oid)
    for did in CREES["definitions"]:
        d = doc.InstanceDefinitions.FindId(did)
        if d is None or d.IsDeleted:
            continue
        if d.GetReferences(1) or d.GetContainers() or not doc.InstanceDefinitions.Delete(d.Index, False, True):
            dire("LAISSE definition", d.Name)
    for lid in CREES["calques"]:
        l = doc.Layers.FindId(lid)
        if l is None or l.IsDeleted:
            continue
        if doc.Objects.FindByLayer(l) or l.GetChildren() or not doc.Layers.Delete(l.Index, True):
            dire("LAISSE calque", l.Name)


def calque(doc):
    i = doc.Layers.FindByFullPath(CALQUE, -1)
    if i < 0:
        lay = rdo.Layer()
        lay.Name = CALQUE
        i = doc.Layers.Add(lay)
        CREES["calques"].append(doc.Layers[i].Id)
    return i


def main():
    with io.open(VERROU, encoding="utf-8") as f:
        chemin = f.read().strip()
    with io.open(chemin, encoding="utf-8") as f:
        if "fenetres-portes" not in f.read():
            dire("verrou pris par une autre session : rien fait")
            return
    import gdl_lib, gdl_mur, gdl_core
    import essai_frasui as E
    doc = sc.doc
    suivre(doc, gdl_core, gdl_mur)
    k = gdl_core.unit_factor(doc)
    dire("Rhino", Rhino.RhinoApp.Version, "Python", sys.version.split()[0], "facteur", k)
    lay = calque(doc)
    active, vue = doc.Views.ActiveView, None
    try:
        # témoins : temoins.txt dans SORTIE (un nom par ligne) remplace les menuiseries FRA-SUI
        temoins, liste = [], os.path.join(SORTIE, "temoins.txt")
        if os.path.isfile(liste):
            with io.open(liste, encoding="utf-8") as f:
                temoins = [n.strip() for n in f if n.strip()]
        cas = [(n, None, 0.0) for n in temoins] or [
            (E.FEN, E.fenetre(2, 1.4, codes=("op03", "op02")), 0.9),
            (E.EXT, {}, 0.0),
            (E.INT, {"a": 0.9, "b": 2.1}, 0.0),
            (E.ANSE, {}, 0.6),
            (E.TRAP, {}, 0.3),
        ]
        ep, lg = 0.30, 14.0
        a = rdo.ObjectAttributes()
        a.LayerIndex = lay
        a.ColorSource = rdo.ObjectColorSource.ColorFromObject
        a.ObjectColor = System.Drawing.Color.FromArgb(225, 222, 214)
        mur = doc.Objects.AddBrep(rg.Box(rg.Plane.WorldXY, rg.Interval(X0 * k, (X0 + lg) * k), rg.Interval(0, ep * k),
                                         rg.Interval(0, 2.9 * k)).ToBrep(), a)
        CREES["objets"].append(mur)
        for i, (nom, reg, allege) in enumerate(cas):
            t = time.time()
            spec = gdl_lib.spec_for(nom)
            if spec is None:
                dire("INTROUVABLE", nom)
                continue
            v = gdl_core.defaults_of(spec["tabs"], spec["general"]) if reg is None else dict(reg)
            brep = gdl_mur._brep_of(mur)
            v0 = brep.GetVolume()
            r = gdl_mur.mur_solide(brep, rg.Point3d((X0 + 1.4 + 2.8 * i) * k, 0, 2.8 * k))
            o, n, e = r
            oid = gdl_mur.poser(spec, v, (rg.Point3d(o.X, o.Y, 0), n, e, mur), allege=allege)
            CREES["objets"].append(oid)
            b2 = gdl_mur._brep_of(mur)
            ob = doc.Objects.FindId(oid)
            geos = [x.Geometry for x in ob.InstanceDefinition.GetObjects()]
            br = [g for g in geos if isinstance(g, rg.Brep)]
            inv = [g for g in br if not g.IsValid]
            ouv = [g for g in br if not g.IsSolid]
            bb = ob.Geometry.GetBoundingBox(True)
            dire(u"%s : %.1f s, mur %.2f m ; %d pieces (%d solides ouverts, %d invalides, %d courbes) ; perce %.3f m3, mur valide %s, y de %.3f a %.3f"
                 % (nom, time.time() - t, e / k, len(br), len(ouv), len(inv), len(geos) - len(br),
                    (v0 - b2.GetVolume()) / k ** 3, b2.IsValid and b2.IsSolid, bb.Min.Y / k, bb.Max.Y / k))
        bb = rg.BoundingBox(rg.Point3d(X0 * k, -0.3 * k, 0), rg.Point3d((X0 + lg) * k, 0.6 * k, 2.9 * k))
        vue = doc.Views.Add("essai FRA-SUI", Rhino.Display.DefinedViewportProjection.Perspective,
                            System.Drawing.Rectangle(0, 0, 1000, 500), True)
        vp = vue.ActiveViewport
        mode = Rhino.Display.DisplayModeDescription.GetDisplayMode(Rhino.Display.DisplayModeDescription.ShadedId)
        vp.DisplayMode = mode
        vp.ConstructionGridVisible = vp.ConstructionAxesVisible = vp.WorldAxesVisible = False
        c = bb.Center
        for suffixe, dy in (("exterieur", -1), ("interieur", 1)):
            vp.SetCameraLocations(c, rg.Point3d(c.X - 3.5 * k * dy, c.Y + dy * 12 * k, 2.8 * k))
            vp.ZoomBoundingBox(bb)
            vue.Redraw()
            bmp = vue.CaptureToBitmap(System.Drawing.Size(2400, 1200), mode)
            bmp.Save(os.path.join(SORTIE, ("temoins_%s.png" if temoins else "frasui_%s.png") % suffixe))
            dire("capture", suffixe)
    finally:
        if vue is not None:
            vue.Close()
        if active is not None:
            doc.Views.ActiveView = active
        nettoyer(doc)
        doc.Views.Redraw()
        dire("nettoye")


try:
    main()
except Exception:
    dire(traceback.format_exc())
dire("FIN")
