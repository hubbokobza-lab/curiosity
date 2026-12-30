#! python 3
# -*- coding: utf-8 -*-
"""Constructions de l'escalier, dans le document ouvert : chaque construction en droit, en quart balancé et en hélice, les limons,
les rampes, les perrons. Solides fermés, volume comparé au calcul fait hors Rhino, captures de dessus et de dessous.

    _-RunPythonScript "<branche>/tools/rhino_revue_construction.py"

Sans fenêtre ni question. Tout est posé à partir de x = 500 m et supprimé à la fin, par identifiant (Suivi de rhino_fumee).
Rapport et images : CURIOSITY_REVUE, ou <dossier temporaire>/revue-construction.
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

DOSSIER = os.environ.get("CURIOSITY_REVUE") or os.path.join(tempfile.gettempdir(), "revue-construction")
if not os.path.isdir(DOSSIER):
    os.makedirs(DOSSIER)
RAPPORT = os.path.join(DOSSIER, "rapport.txt")

FORMES = [("droit", "escalier:droit", dict(hauteur=2.8)), ("quart", "escalier:quart_balance", dict(hauteur=2.8)),
          ("helice", "escalier:tremie", dict(hauteur=2.8, type_tremie="helice_noyau"))]
CONSTRUCTIONS = ["beton", "cremaillere", "limons", "pierre", "massif", "sarrasine", "algerienne", "catalane", "berceau"]
CAS = [("%s-%s" % (s, f), outil, dict(reg, structure=s)) for s in CONSTRUCTIONS for f, outil, reg in FORMES]
CAS += [
    ("beton-palier", "escalier:palier", dict(structure="beton")), ("beton-demi", "escalier:demi", dict(structure="beton")),
    ("catalane-quart-palier", "escalier:quart", dict(structure="catalane")), ("catalane-demi", "escalier:demi", dict(structure="catalane")),
    ("pierre-ressauts", "escalier:quart_balance", dict(structure="pierre", sous_face="ressauts")),
    ("pierre-dalles", "escalier:droit", dict(structure="pierre", sous_face="dalles", encastrement=0.20)),
    ("pierre-limons", "escalier:quart_balance", dict(structure="pierre", limon="deux", retombee=0.05)),
    ("sarrasine-rampe", "escalier:quart_balance", dict(structure="sarrasine", rampe="jour")),
    ("sarrasine-echiffre", "escalier:droit", dict(structure="sarrasine", rampe="jour", echiffre=1, chaperon="arrondi")),
    ("massif-redans", "escalier:quart", dict(structure="massif", rampe="jour", chaperon="redans")),
]
CAS += [
    ("tremie-4x2", "tremie 4 2", dict(hauteur=3.0, reglement="collectif")), ("tremie-3x3", "tremie 3 3", dict(hauteur=3.0, reglement="collectif")),
    ("tremie-4x2-mur", "tremie 4 2", dict(hauteur=3.0, reglement="collectif", type_tremie="demi_fut")),
    ("tremie-angles-mur", "tremie 4 4", dict(hauteur=3.0, reglement="individuel", type_tremie="quatre_volees", mur_jour=1)),
    ("ligne-L", "ligne 0,0 3,0 3,3", dict(hauteur=2.8, reglement="collectif")), ("ligne-Z", "ligne 0,0 2.5,0 2.5,2.5 5,2.5", dict(hauteur=2.8, reglement="collectif")),
]
CAS += [                                               # voûtes en brique : enduites au plâtre d'office (les cas du haut), ou apparentes
    ("sarrasine-apparente", "escalier:quart_balance", dict(structure="sarrasine", enduit="apparente")),
    ("catalane-apparente", "escalier:demi", dict(structure="catalane", enduit="apparente")),
    ("algerienne-demi", "escalier:demi", dict(structure="algerienne")),
    ("berceau-arrivee", "escalier:quart_balance", dict(structure="berceau", nb_hauteurs=22)),      # bout de la voûte et deux rives enduits
    ("sarrasine-sans-contremarche", "escalier:quart_balance", dict(structure="sarrasine", contremarches=0)),
    ("sarrasine-enduit-4cm", "escalier:quart_balance", dict(structure="sarrasine", ep_enduit=0.04)),
    ("sarrasine-tremie", "tremie 4 2", dict(structure="sarrasine", hauteur=2.8)),
    ("algerienne-ligne-L", "ligne 0,0 3,0 3,3", dict(structure="algerienne", hauteur=2.8)),
]
PERRONS = [("perron-" + m, "escalier:droit", dict(forme="perron", montees=m, hauteur=0.75, nb_hauteurs=5, h_marche=0.15, largeur=2.4, long_palier=1.4))
           for m in ("une", "deux", "retour", "trois", "pans", "courbe")]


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


def image(doc, bb, nom, dessous=False):
    """Capture par la vue active, remise comme elle était. Pas de vue flottante : sur Mac, elle laisse une fenêtre vide."""
    v = doc.Views.ActiveView
    vp = v.ActiveViewport
    cadre, cible, titre = rdo.ViewportInfo(vp), vp.CameraTarget, vp.Name      # SetProjection renomme la vue
    try:
        c, d = bb.Center, bb.Diagonal.Length
        vp.SetProjection(rd.DefinedViewportProjection.Perspective, None, False)
        vp.SetCameraLocations(c, c + (rg.Vector3d(0.9 * d, -1.3 * d, -0.9 * d) if dessous else rg.Vector3d(-0.9 * d, -1.3 * d, 1.1 * d)))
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
    bilan = []
    try:
        import curiosity as C, gdl_core as core, escalier_plan as ep, escalier_construction as ec
        import test_escalier_construction as T
        m = core.unit_factor(doc)
        for i, (nom, outil, reg) in enumerate(CAS + PERRONS):
            t = time.time()
            x, y = 500 + 9 * (i % 9), 9 * (i // 9)
            try:
                q = outil.split()
                if q[0] == "tremie":
                    outil, ou = "escalier:tremie", rectangle(m, x, y, float(q[1]), float(q[2]), 0)
                elif q[0] == "ligne":
                    outil, ou = "escalier:courbe", rg.PolylineCurve([rg.Point3d((x + float(a)) * m, (y + float(b)) * m, 0) for a, b in (s.split(",") for s in q[1:])])
                else:
                    ou = rectangle(m, x, y, 2.8, 2.8, 0) if outil == "escalier:tremie" else rg.Point3d(x * m, y * m, 0)
                ids = C.poser(outil, ou, **dict(dict(reglement="libre"), **reg))
                n, ouvertes, bb, vol = bilan_solides(doc, ids[0])
                v = json.loads(doc.Objects.FindId(ids[0]).Attributes.GetUserString(core.USER_PARAMS))
                r = ep.plan(v)
                calcul = ec.volumes(r, v)
                # même nombre et même volume que le calcul, quand tout en vient (ni béton droit, ni limons, ni noyau)
                mur = r.get("noyau") and (v.get("mur_jour") or r.get("type_tremie") == "demi_fut")
                seul = calcul and v["structure"] != "limons" and not mur and not r.get("fut")
                prevu = sum(T.controle(q, nom) for q in calcul) if seul else None
                ecart = "" if prevu is None else ", écart avec le calcul %.1f %%, pièces %d/%d" % (100 * (vol / m ** 3 / prevu - 1), n, len(calcul))
                ok = n > 0 and not ouvertes and (prevu is None or (abs(vol / m ** 3 / prevu - 1) < 0.03 and n == len(calcul)))
                couches = len([q for q in calcul if q.get("role") == "enduit"])
                platre = ec.ep_enduit(dict(v, structure=ec.retenue(v, r))) > 0
                ok = ok and (couches >= 3 if platre else not couches)       # sous-face et bout de l'arrivée, puis une rive de chaque côté
                if reg.get("reglement"):               # cas relevés : conforme d'office, et mur seulement si on l'a demandé
                    ok = ok and u"À revoir" not in v["verif"] and bool(mur) == nom.endswith("-mur")
                bilan.append((nom, ok))
                dire(u"%s %s : %.1f s, %d pièces, %d ouvertes, %.2f m3%s ; %s" % (u"OK   " if ok else u"ÉCHEC", nom, time.time() - t, n, ouvertes, vol / m ** 3, ecart,
                     ", ".join((image(doc, bb, nom), image(doc, bb, nom + "-dessous", True)))))
            except Exception:
                bilan.append((nom, False))
                dire(u"ÉCHEC %s\n%s" % (nom, traceback.format_exc()))
        dire(u"\n%d cas, %d en échec : %s" % (len(bilan), len([1 for _n, k in bilan if not k]), ", ".join(n for n, k in bilan if not k) or u"aucun"))
        if T.fautes:
            dire(u"calcul : %s" % T.fautes[:5])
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
