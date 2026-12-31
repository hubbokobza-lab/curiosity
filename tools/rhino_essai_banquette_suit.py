#! python 3
# -*- coding: utf-8 -*-
"""Banquette qui suit sa courbe, dans Rhino : temps de chaque modèle et images avant / après un point tiré.

Lancer : _-RunPythonScript "<branche>/tools/rhino_essai_banquette_suit.py"
Travaille dans son propre document, titré et laissé ouvert ; ne touche à aucun autre. Sorties : travail/revue/banquette/suit/.
L'essai appelle gdl_lien.mettre_a_jour lui-même : il ne dit rien de l'écoute du plugin."""
from __future__ import division, print_function
import io, json, os, sys, time, traceback
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for p in (os.path.join(RACINE, "rhino"), RACINE):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
R = {"python": sys.version.split()[0], "temps": [], "fautes": [], "oublies": {}}
_noms = set(f[:-3] for f in os.listdir(os.path.join(RACINE, "rhino")) if f.endswith(".py")) | set(["gdl"])
for n, m in list(sys.modules.items()):       # comme gdl_lien_maj.py : une autre branche a pu servir dans ce Rhino
    if n.split(".")[0] in _noms:
        R["oublies"][n] = str(getattr(m, "__file__", None))
        del sys.modules[n]
import Rhino
import Rhino.Geometry as rg
import System
import scriptcontext as sc

SORTIE = os.path.join(RACINE, "travail", "revue", "banquette", "suit")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
R["rhino"] = str(Rhino.RhinoApp.Version)
ancien = sc.doc
MARQUE = "essai_banquette_suit"
TITRE = u"Banquette qui suit sa courbe - essai du 31/12/2026"


def a_moi(d):
    """Le document d'un passage précédent, si personne n'y a rien ajouté."""
    if not d.Strings.GetValue(MARQUE) or d.Path:
        return False
    return all(o.Attributes.GetUserString("GDL_ID") == "BANQUETTE" or isinstance(o.Geometry, (rg.Curve, rg.TextEntity))
               for o in d.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()))


def courbe(P, x0, y0, k):
    return rg.PolylineCurve([rg.Point3d((x + x0) * k, (y + y0) * k, 0) for x, y in P])


def texte(doc, t, x, y, h, k):
    doc.Objects.AddText(t, rg.Plane(rg.Point3d(x * k, y * k, 0), rg.Vector3d.ZAxis), h * k, "Arial", False, False)


def image(doc, nom, cible, recul, k):
    v = doc.Views.ActiveView
    v.ActiveViewport.SetProjection(Rhino.Display.DefinedViewportProjection.Perspective, None, False)
    c = rg.Point3d(cible[0] * k, cible[1] * k, 0.3 * k)
    v.ActiveViewport.SetCameraLocations(c, c + rg.Vector3d(recul[0] * k, recul[1] * k, recul[2] * k))
    v.ActiveViewport.ConstructionGridVisible = v.ActiveViewport.ConstructionAxesVisible = False
    mode = Rhino.Display.DisplayModeDescription.GetDisplayMode(Rhino.Display.DisplayModeDescription.RenderedId)
    v.ActiveViewport.DisplayMode = mode          # après SetProjection, qui remet l'affichage par défaut
    for _i in range(2):
        v.Redraw()
        b = v.CaptureToBitmap(System.Drawing.Size(1500, 800), mode)
    b.Save(os.path.join(SORTIE, nom + ".png"), System.Drawing.Imaging.ImageFormat.Png)


U = [(0, 0), (0, -2.5), (4, -2.5), (4, 0)]
V = [(0, 0), (0, -2.5), (5.6, -2.5), (4.6, 0)]
DX, DY = 9.0, 6.0          # avant à gauche, après à droite ; une ligne par modèle
doc = None
try:
    doc = next((d for d in Rhino.RhinoDoc.OpenDocuments() if a_moi(d)), None)
    if doc is not None:
        Rhino.RhinoDoc.ActiveDoc = doc
        doc.Objects.Clear()
    else:
        doc = Rhino.RhinoDoc.Create(None)
    sc.doc = doc
    doc.Strings.SetString(MARQUE, "1")
    doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
    import gdl_core as core, gdl_lien, gdl_banquette as Q
    R["modules"] = [gdl_lien.__file__, "BANQUETTE" in gdl_lien.GENERATEURS]
    k = core.unit_factor(doc)
    texte(doc, TITRE, 0, 5.2, 0.5, k)
    texte(doc, u"À gauche : posée. À droite : la même, un côté de la courbe tiré.\nRegarder : assise dans le U, coussins recalculés, "
          u"réglages gardés.\nDernière ligne : courbe libre.", 0, 4.2, 0.25, k)

    def essai(nom, modele, depart, tire, y, retour=True):
        doc.Views.RedrawEnabled = False
        texte(doc, nom, -4.6, y - 1.2, 0.22, k)
        Q.poser(doc, doc.Objects.AddCurve(depart(0)), Q.spec(modele), None, False)
        c = doc.Objects.AddCurve(depart(DX))
        oid = Q.poser(doc, c, Q.spec(modele), None, False)
        durees = []
        for g in ((tire, depart, tire) if retour else (tire,)):
            doc.Objects.Replace(c, g(DX))
            t = time.time()
            r = gdl_lien.mettre_a_jour(doc, [c], bavard=False)
            durees.append(round(time.time() - t, 3))
            if r["regeneres"] != 1:
                R["fautes"].append("%s : %s" % (nom, r))
        o = doc.Objects.FindId(oid) if oid else None
        if o is None:
            R["fautes"].append(nom + u" : identifiant perdu")
        else:
            R["temps"].append([nom, durees, Q.resume(json.loads(o.Attributes.GetUserString(core.USER_PARAMS)))])
        doc.Views.RedrawEnabled = True

    for n, m in enumerate(Q.MODELES):
        y0 = -DY * n
        essai(m, m, lambda x, y0=y0: courbe(U, x, y0, k), lambda x, y0=y0: courbe(V, x, y0, k), y0)
    y0 = -DY * len(Q.MODELES)
    libre = lambda h: lambda x: rg.Curve.CreateInterpolatedCurve([rg.Point3d((x + a) * k, (y0 - 2 + b) * k, 0) for a, b in ((0, 0), (2, h), (4.5, 0.2), (7, h))], 3)
    essai(u"Courbe libre", u"Art déco cannelée", libre(0.4), libre(0.8), y0)
    image(doc, "1_avant_apres", (7.4, -DY - 1.2), (-1.0, 11.0, 7.5), k)
    image(doc, "2_courbe_libre", (8.0, y0 - 2), (0, 11.0, 7.5), k)
    image(doc, "3_ensemble", (5.5, -DY * 3.4), (-6.0, 34.0, 42.0), k)
    R["document"] = [doc.Name or u"sans nom", int(doc.RuntimeSerialNumber)]
except Exception:
    R["fautes"].append(traceback.format_exc())
finally:
    sc.doc = ancien
    if doc is not None:
        doc.Views.RedrawEnabled = True
R["fini"] = 1
with io.open(os.path.join(SORTIE, "resultat.json"), "w", encoding="utf-8") as f:
    f.write(json.dumps(R, ensure_ascii=False, indent=1))
print("Banquette qui suit : %d faute(s)" % len(R["fautes"]))
