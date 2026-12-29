#! python 3
# -*- coding: utf-8 -*-
"""Escaliers posés dans des trémies, dans le document ouvert : pose, solides, emprise, lien avec le rectangle, captures.

    _-RunPythonScript "<branche>/tools/rhino_revue_tremie.py"

Sans fenêtre ni question. Tout est posé à partir de x = 500 m et supprimé à la fin, par identifiant (Suivi de rhino_fumee).
Rapport et images : CURIOSITY_REVUE, ou <dossier temporaire>/revue-tremie.
"""
from __future__ import division, print_function, absolute_import
import io, json, math, os, re, sys, tempfile, time, traceback
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for p in (ICI, RACINE, os.path.join(RACINE, "rhino")):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
for n, mod in list(sys.modules.items()):       # modules d'une autre branche ou d'un passage précédent
    f = getattr(mod, "__file__", None) or ""
    if n.split(".")[0].split("_")[0] in ("gdl", "escalier", "curiosity"):
        del sys.modules[n]
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.Display as rd
import Rhino.DocObjects as rdo
import scriptcontext as sc

DOSSIER = os.environ.get("CURIOSITY_REVUE") or os.path.join(tempfile.gettempdir(), "revue-tremie")
if not os.path.isdir(DOSSIER):
    os.makedirs(DOSSIER)
RAPPORT = os.path.join(DOSSIER, "rapport.txt")

# (nom, a, b, angle, réglages)
CAS = [
    ("1 demi-tour a fut, logement", 2.6, 2.0, 0, dict(hauteur=2.80, reglement="individuel")),
    ("2 trois volees, collectif, droite", 4.2, 3.2, 30, dict(hauteur=3.01, reglement="collectif", type_tremie="trois_volees", sens="droite")),
    ("3 quart balance, limons", 3.4, 2.4, 0, dict(hauteur=2.70, reglement="individuel", type_tremie="quart_balance", structure="limons")),
    ("4 helice a noyau, collectif", 2.8, 2.8, 15, dict(hauteur=2.90, reglement="collectif", type_tremie="helice_noyau")),
    ("5 demi-tour palier, ERP, oppose", 6.0, 3.0, 0, dict(hauteur=3.0, reglement="erp", type_tremie="demi_palier", retourner=1)),
    ("6 paliers d'angle, limons", 3.6, 3.2, 0, dict(hauteur=3.0, reglement="individuel", type_tremie="quatre_volees", structure="limons")),
]


def dire(t, mode="a"):
    with io.open(RAPPORT, mode, encoding="utf-8") as f:
        f.write(u"%s\n" % t)


def rectangle(m, x, y, a, b, angle):
    t = math.radians(angle)
    P = [(0, 0), (a, 0), (a, b), (0, b), (0, 0)]
    return rg.PolylineCurve([rg.Point3d((x + p[0] * math.cos(t) - p[1] * math.sin(t)) * m, (y + p[0] * math.sin(t) + p[1] * math.cos(t)) * m, 0) for p in P])


def bilan_solides(doc, oid):
    """(pièces, ouvertes, boîte du bloc dans le repère du dessin, volume)."""
    o = doc.Objects.FindId(oid)
    n, ouvertes, bb, vol = 0, 0, rg.BoundingBox.Empty, 0.0
    for p in o.InstanceDefinition.GetObjects():
        g = p.Geometry.Duplicate()
        if isinstance(g, rg.Curve):
            continue
        if isinstance(g, rg.Extrusion):
            g = g.ToBrep()
        n += 1
        ouvertes += 0 if g.IsSolid and g.IsValid else 1
        vol += abs(g.GetVolume()) if g.IsSolid else 0
        g.Transform(o.InstanceXform)
        bb.Union(g.GetBoundingBox(True))
    return n, ouvertes, bb, vol


def image(doc, bb, nom, plan=False):
    """Capture par la vue active, remise comme elle était. Pas de vue flottante : sur Mac, elle laisse une fenêtre vide."""
    v = doc.Views.ActiveView
    vp = v.ActiveViewport
    cadre, cible, titre = rdo.ViewportInfo(vp), vp.CameraTarget, vp.Name      # SetProjection renomme la vue
    try:
        c, d = bb.Center, bb.Diagonal.Length
        if plan:
            vp.SetProjection(rd.DefinedViewportProjection.Top, None, False)
        else:
            vp.SetProjection(rd.DefinedViewportProjection.Perspective, None, False)
            vp.SetCameraLocations(c, c + rg.Vector3d(-0.9 * d, -1.3 * d, 1.1 * d))
        vp.ZoomBoundingBox(bb)
        m = rd.DisplayModeDescription.GetDisplayMode(rd.DisplayModeDescription.ShadedId)   # quel que soit le nom, traduit ou non
        b = v.CaptureToBitmap(System.Drawing.Size(900, 700), m)
        if b is None:
            return "pas d'image"
        b.Save(os.path.join(DOSSIER, nom + ".png"), System.Drawing.Imaging.ImageFormat.Png)
        return nom + ".png"
    finally:
        vp.SetViewProjection(cadre, True)
        vp.SetCameraTarget(cible, False)
        vp.Name = titre


def suivi_de_fumee():
    """Suivi et vivants de tools/rhino_fumee.py, sans lancer ses essais (ce fichier s'exécute à l'import)."""
    with io.open(os.path.join(ICI, "rhino_fumee.py"), encoding="utf-8") as f:
        t = f.read().split("# --- contrôle de la géométrie")[0]
    RS = type(sys)("suivi_fumee")
    RS.__file__ = os.path.join(ICI, "rhino_fumee.py")
    exec(compile("\n".join(t.split("\n")[1:]), "rhino_fumee.py", "exec"), RS.__dict__)
    return RS


def main():
    sc.doc = doc = Rhino.RhinoDoc.ActiveDoc
    dire(u"Rhino %s, Python %s, unité %s" % (Rhino.RhinoApp.Version, sys.version.split()[0], doc.ModelUnitSystem), "w")
    RS = suivi_de_fumee()
    avant, modifie, active = RS.vivants(doc), doc.Modified, doc.Views.ActiveView
    liens = doc.Strings.GetValue("Curiosity", "courbes_liees")
    suivi = RS.Suivi(doc)
    try:
        import curiosity as C, gdl_lien, gdl_core as core
        m = core.unit_factor(doc)
        poses = []
        for i, (nom, a, b, angle, reg) in enumerate(CAS):
            t = time.time()
            try:
                ids = C.poser("escalier:tremie", rectangle(m, 500 + 9 * i, 0, a, b, angle), **reg)
                n, ouvertes, bb, vol = bilan_solides(doc, ids[0])
                v = json.loads(doc.Objects.FindId(ids[0]).Attributes.GetUserString(core.USER_PARAMS))
                # emprise : les pièces dans le rectangle, à 1 mm près, dans son repère
                ok = True
                th = math.radians(angle)
                o = doc.Objects.FindId(ids[0])
                for p in o.InstanceDefinition.GetObjects():
                    g = p.Geometry.Duplicate()
                    if isinstance(g, rg.Curve):
                        continue
                    g.Transform(rg.Transform.Rotation(-th, rg.Vector3d.ZAxis, rg.Point3d.Origin))
                    q = g.GetBoundingBox(True)
                    ok = ok and q.Min.X > -0.03 * m and q.Min.Y > -0.03 * m and q.Max.X < (a + 0.03) * m and q.Max.Y < (b + 0.03) * m
                dire(u"\n%s : posé en %.1f s, %d pièces, %d ouvertes, haut à %.3f m, %.2f m3, dans la trémie : %s\n%s"
                     % (nom, time.time() - t, n, ouvertes, bb.Max.Z / m, vol / m ** 3, "oui" if ok else "NON", v["verif"]))
                poses.append((nom, ids, bb))
            except Exception:
                dire(u"\n%s : ÉCHEC\n%s" % (nom, traceback.format_exc()))
        for nom, ids, bb in poses:
            s = re.sub("[^a-z0-9]+", "-", nom.lower())
            dire(u"image : %s, %s" % (image(doc, bb, s), image(doc, bb, s + "-plan", True)))
        # lien : la trémie s'agrandit, puis se déplace, puis devient trop petite
        nom, ids, _bb = poses[0]
        o = doc.Objects.FindId(ids[0])
        cid = System.Guid(o.Attributes.GetUserString(gdl_lien.CLE_COURBE))
        lire = lambda: json.loads(gdl_lien.objets_lies(doc, [cid])[0][0].Attributes.GetUserString(core.USER_PARAMS))
        g0 = lire()
        doc.Objects.Replace(cid, rectangle(m, 502, 3, 3.2, 2.2, 0))
        gdl_lien.mettre_a_jour(doc, [cid], bavard=False)
        g1, o = lire(), gdl_lien.objets_lies(doc, [cid])[0][0]
        dire(u"\nlien : %s -> %s, origine à x = %.2f m : %s" % (g0["_tremie"], g1["_tremie"], o.InstanceXform.M03 / m,
             u"OK" if g1["_tremie"] == [3.2, 2.2] and abs(o.InstanceXform.M03 / m - 502) < 1e-6 else u"ÉCHEC"))
        doc.Objects.Replace(cid, rg.PolylineCurve([rg.Point3d(x * m, y * m, 0) for x, y in ((502, 3), (505, 3), (505.5, 5), (502, 5), (502, 3))]))
        r = gdl_lien.mettre_a_jour(doc, [cid], bavard=False)
        dire(u"lien, plus un rectangle : %s" % r["refus"])
        doc.Objects.Replace(cid, rectangle(m, 502, 3, 2.6, 2.0, 0))
        gdl_lien.mettre_a_jour(doc, [cid], bavard=False)
        ids2 = C.modifier(gdl_lien.objets_lies(doc, [cid])[0][0].Id, type_tremie="helice_noyau", largeur=0.85)
        n, ouvertes, _b, _v = bilan_solides(doc, ids2[0])
        w = lire()
        dire(u"modifié en hélice de 85 cm : %s, passage %.2f, %d pièces, %d ouvertes : %s"
             % (w["type_retenu"], w["largeur"], n, ouvertes, u"OK" if abs(w["largeur"] - 0.85) < 1e-6 and not ouvertes else u"ÉCHEC"))
        # impossible : trémie minuscule
        try:
            C.poser("escalier:tremie", rectangle(m, 560, 0, 0.9, 0.7, 0), hauteur=2.8, reglement="individuel")
            dire(u"trémie minuscule : ACCEPTÉE")
        except C.Erreur as ex:
            dire(u"trémie minuscule refusée : %s" % ex)
    except Exception:
        dire(u"ARRÊT : %s" % traceback.format_exc())
    finally:
        restes = suivi.nettoyer()
        if liens:
            doc.Strings.SetString("Curiosity", "courbes_liees", liens)
        else:
            doc.Strings.Delete("Curiosity", "courbes_liees")
        if active is not None:
            doc.Views.ActiveView = active
        apres = RS.vivants(doc)
        dire(u"\nnettoyage : %d objets avant, %d après ; restes : %s" % (len(avant), len(apres), restes or u"aucun"))
        if not modifie and apres == avant:
            doc.Modified = False


try:
    main()
except Exception:
    dire(u"ARRÊT : %s" % traceback.format_exc())
dire(u"FIN")
