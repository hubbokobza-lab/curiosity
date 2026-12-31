#! python 3
# -*- coding: utf-8 -*-
"""Coussins dans Rhino : un seul, un adossé sur un canapé, une pile de trois, dix sur une banquette. À lancer par _-RunPythonScript.

Tout va dans un document NEUF, laissé ouvert pour être regardé ; les autres documents ne sont pas touchés, rien n'est enregistré.
Aucune question, aucune fenêtre. Une scène est faite par lancement (au plus une minute) : relancer jusqu'à « FIN ». Journal et images
dans travail/revue/coussins (essai.txt, <scène>.png) ; un fichier vide nommé « refaire » y fait tout recommencer dans le même document."""
from __future__ import division, print_function, absolute_import
import codecs
import math
import os
import sys
import time
import traceback
import Rhino
import Rhino.Geometry as rg
import System
import scriptcontext as sc

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
SORTIE = os.path.join(RACINE, "travail", "revue", "coussins")
ETAT = "curiosity_essai_coussins"
K = 100.0


def dire(t):
    f = codecs.open(os.path.join(SORTIE, "essai.txt"), "a", "utf-8")
    f.write((t if isinstance(t, type(u"")) else t.decode("utf-8", "replace")) + u"\n")
    f.close()


def pt(x, y, z=0.0):
    return rg.Point3d(x * K, y * K, z * K)


def rect(x, y, z, a, b, pente=0.0, dos=1):
    """Rectangle de a sur b, le bas au point (x, y, z), penché vers le dossier (dos : +1 vers les y croissants)."""
    c, s = math.cos(math.radians(pente)) * dos, math.sin(math.radians(pente))
    return rg.PolylineCurve([pt(x, y, z), pt(x + a, y, z), pt(x + a, y + b * c, z + b * s), pt(x, y + b * c, z + b * s), pt(x, y, z)])


def profil(doc, oid, x, CO):
    """[(y, hauteur)] du meuble, coupé à x : pour savoir où sont l'assise et le dossier."""
    L, bb = [], doc.Objects.FindId(oid).Geometry.GetBoundingBox(True)
    zone = tuple(q / K - 1 for q in (bb.Min.X, bb.Min.Y, bb.Min.Z)) + tuple(q / K + 1 for q in (bb.Max.X, bb.Max.Y, bb.Max.Z))
    CO._maillages(doc.Objects.FindId(oid), rg.Transform.Identity, zone, K, L)
    ms = []
    for P, F in L:
        ms.append(CO._maillage(P, F, K))
    out, y = [], bb.Min.Y
    while y <= bb.Max.Y:
        t = [rg.Intersect.Intersection.MeshRay(m, rg.Ray3d(rg.Point3d(x * K, y, bb.Max.Z + 10), rg.Vector3d(0, 0, -1))) for m in ms]
        t = [q for q in t if q >= 0]
        if t:
            out.append((y / K, (bb.Max.Z + 10 - min(t)) / K))
        y += 1.0
    return out


def assise(p):
    """(y du devant du dossier, hauteur d'assise, sens du dossier)"""
    haut = max(z for _y, z in p)
    dos = 1 if p[-1][1] + p[-3][1] > p[0][1] + p[2][1] else -1
    q = p if dos > 0 else p[::-1]
    z0 = sorted(z for _y, z in q[:max(3, len(q) // 2)])[-3]
    y = next(y for y, z in q if z > z0 + 0.4 * (haut - z0))
    return y, z0, dos


def photo(doc, nom, cible, loin, vers=(-0.35, -1.0, 0.55), focale=50.0):
    mode = Rhino.Display.DisplayModeDescription.GetDisplayMode(Rhino.Display.DisplayModeDescription.RenderedId)
    vue = next(v for v in doc.Views if v.ActiveViewport.IsPerspectiveProjection)
    vp = vue.ActiveViewport
    vp.DisplayMode = mode
    vp.ConstructionGridVisible = vp.ConstructionAxesVisible = vp.WorldAxesVisible = False
    vp.Camera35mmLensLength = focale
    d = rg.Vector3d(*vers)
    d.Unitize()
    vp.SetCameraLocations(cible, cible + d * loin * K)
    doc.Views.ActiveView = vue
    doc.Views.Redraw()
    Rhino.RhinoApp.Wait()
    b = vue.CaptureToBitmap(System.Drawing.Size(1500, 1000), mode)
    b.Save(os.path.join(SORTIE, nom + ".png"))


def mesurer(doc, ids, t, nom):
    n = [sum(g.Geometry.Faces.Count for g in doc.Objects.FindId(i).InstanceDefinition.GetObjects()) for i in ids]
    dire(u"%s : %d coussin(s), %s faces, %.1f s en tout, %.1f s par coussin" % (nom, len(ids), ", ".join(str(q) for q in n), t, t / len(ids)))


def scenes(doc, C, CO):
    def poser(quoi, formes, supports, **r):
        t = time.time()
        ids = list(C.poser(quoi, formes, supports=supports, **r))
        return ids, time.time() - t

    def seul():
        s = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(pt(0, 0), pt(0.9, 0.9, 0.3))).ToBrep())
        ids, t = poser(u"coussin:Décor", [rect(0.22, 0.22, 0.4, 0.45, 0.45)], [s])
        mesurer(doc, ids, t, u"seul")
        photo(doc, "seul", pt(0.45, 0.45, 0.36), 1.5)
        photo(doc, "seul_coin", pt(0.27, 0.27, 0.36), 0.6, (-0.8, -1.0, 0.45))

    def adosse():
        m = C.poser("mobilier:canape_cubique", (3 * K, 0, 0))[0]
        bb = doc.Objects.FindId(m).Geometry.GetBoundingBox(True)
        x = (bb.Min.X + bb.Max.X) / 2 / K
        y, z, dos = assise(profil(doc, m, x + 0.15, CO))
        dire(u"  canapé : dossier à y = %.3f, assise à %.3f, sens %d" % (y, z, dos))
        ids, t = poser(u"coussin:À passepoil", [rect(x - 0.5, y - 0.21 * dos, z + 0.03, 0.45, 0.45, 68, dos)], [m])
        mesurer(doc, ids, t, u"adossé")
        photo(doc, "adosse", pt(x, y - 0.1 * dos, z + 0.1), 3.0, (-0.45, -1.0 * dos, 0.6))
        photo(doc, "adosse_pres", pt(x - 0.28, y - 0.1 * dos, z + 0.2), 1.2, (-0.7, -1.0 * dos, 0.4))

    def pile():
        s = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(pt(6, 0), pt(6.8, 0.8, 0.3))).ToBrep())
        L, d = [], 0.0
        for i, e in enumerate(("anthracite", "ocre", "lin")):
            c = rect(6.17 + 0.02 * i, 0.17, 0.4 + 0.2 * i, 0.45, 0.45)
            c.Rotate(math.radians(9 * i), rg.Vector3d.ZAxis, pt(6.4, 0.4))
            ids, t = poser(u"coussin:Décor", [c], [s], tissu_dessus=e, graine=i + 1)
            L += ids
            d += t
        mesurer(doc, L, d, u"pile de trois")
        photo(doc, "pile", pt(6.4, 0.4, 0.45), 1.8, (-0.5, -1.0, 0.35))

    def banquette():
        m = C.poser(u"banquette:Brasserie capitonnée", rg.LineCurve(pt(6.0, 3.0), pt(0.0, 3.0)))[0]
        y, z, dos = assise(profil(doc, m, 3.03, CO))
        dire(u"  banquette : dossier à y = %.3f, assise à %.3f, sens %d" % (y, z, dos))
        L, d = [], 0.0
        for n, (e, q) in enumerate((("lin", (0, 3, 6, 9)), ("ocre", (1, 4, 7)), ("taupe", (2, 5, 8)))):
            F = [rect(0.12 + 0.58 * i, y - (0.20 + 0.02 * (i % 3)) * dos, z + 0.03, 0.45, 0.45, 66 + 3 * (i % 2), dos) for i in q]
            ids, t = poser((u"coussin:Décor", u"coussin:À bouton", u"coussin:À passepoil")[n], F, [m], tissu_dessus=e, graine=1 + 10 * n)
            L += ids
            d += t
        mesurer(doc, L, d, u"banquette")
        photo(doc, "banquette", pt(3.0, y - 0.1 * dos, z + 0.1), 7.5, (-0.4, -1.0 * dos, 0.5))
        photo(doc, "banquette_pres", pt(1.0, y - 0.1 * dos, z + 0.15), 2.4, (-0.5, -1.0 * dos, 0.45))
    return [seul, adosse, pile, banquette]


def principal():
    doc = next((d for d in Rhino.RhinoDoc.OpenDocuments() if d.Strings.GetValue(ETAT)), None)       # le nôtre porte une marque
    if doc is None:
        doc = Rhino.RhinoDoc.Create(None)
        doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
        doc.Strings.SetString(ETAT, "0")
        r = doc.RenderSettings
        r.Skylight.Enabled = True
        doc.RenderSettings = r
        doc.GroundPlane.Enabled = True
        dire(u"--- %s, Rhino %s" % (sys.version.split("\n")[0], Rhino.RhinoApp.Version))
    if os.path.exists(os.path.join(SORTIE, "refaire")):         # document à nous seuls : on repart d'une page blanche
        os.remove(os.path.join(SORTIE, "refaire"))
        tout = Rhino.DocObjects.ObjectEnumeratorSettings()
        tout.HiddenObjects = True
        for o in list(doc.Objects.GetObjectList(tout)):
            doc.Objects.Delete(o.Id, True)
        import gdl_core
        for d in list(doc.InstanceDefinitions):             # sinon un coussin de même calcul reprendrait son ancien maillage
            if d is not None and not d.IsDeleted and d.Name.startswith("COUSSIN_"):
                gdl_core.effacer_bloc(doc, d, "COUSSIN")
        doc.Strings.SetString(ETAT, "0")
        dire(u"--- refait, Python %s" % sys.version.split("\n")[0])
    sc.doc = doc
    import curiosity as C
    import gdl_coussin as CO
    L = scenes(doc, C, CO)
    i = int(doc.Strings.GetValue(ETAT))
    if i < len(L):
        L[i]()
        i += 1
        doc.Strings.SetString(ETAT, str(i))
    dire(u"FIN" if i >= len(L) else u"scène %d sur %d faite" % (i, len(L)))


if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
_chemins, _doc = list(sys.path), sc.doc
_dossiers = (os.path.join(RACINE, "rhino"), RACINE)
_noms = set(f[:-3] for f in os.listdir(_dossiers[0]) if f.endswith(".py")) | set(["gdl"])
_du_code = lambda n: n.split(".")[0] in _noms
_gardes = dict((n, m) for n, m in sys.modules.items() if _du_code(n))
try:
    for _n in _gardes:
        del sys.modules[_n]
    sys.path[:0] = list(_dossiers)
    principal()
except Exception:
    dire(u"ERREUR\n" + traceback.format_exc())
finally:                                # modules, chemins et document de travail d'origine
    for _n in [n for n in sys.modules if _du_code(n)]:
        del sys.modules[_n]
    sys.modules.update(_gardes)
    sys.path[:] = _chemins
    sc.doc = _doc
