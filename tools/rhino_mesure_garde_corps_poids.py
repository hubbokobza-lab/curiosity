# -*- coding: utf-8 -*-
"""Poids et vitesse du garde-corps dans Rhino : faces de rendu, fenêtre d'options, aperçu après un réglage.

Lancer : _-RunPythonScript ".../tools/rhino_mesure_garde_corps_poids.py"      (IronPython ; pour Python 3, la même chose
lancée par un fichier commençant par « #! python 3 »). Environ une demi-minute ; aucune question, aucune fenêtre montrée.
Autre version du code à mesurer, pour comparer : sc.sticky["gc_code"] = "<dossier du dépôt>" avant de lancer.
Rapport : travail/revue/garde-corps-courbe/poids-<dossier mesuré>-<moteur>.txt
Travaille dans un document sans fenêtre, fermé à la fin.

Faces : maillages de rendu que Rhino fait lui-même des pièces du bloc (RhinoObject.CreateMeshes), avec les réglages que
Rhino déclare pour chacune ; et, pour comparaison, avec ceux du document.
Fenêtre : temps pour la construire, premier aperçu compris ; puis pour refaire l'aperçu quand la hauteur passe de 1 à 1,10 m."""
from __future__ import print_function, division
import io, math, os, sys, time, traceback
import scriptcontext as sc

ICI = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RACINE = sc.sticky["gc_code"] if "gc_code" in sc.sticky and sc.sticky["gc_code"] else ICI
MOTEUR = "ironpython" if sys.platform == "cli" else "python3"
for p in (os.path.join(RACINE, "rhino"), RACINE):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
for m in list(sys.modules):
    if m == "gdl" or m.startswith(("gdl.", "gdl_", "garde_corps")):
        del sys.modules[m]

import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo

SORTIE = os.path.join(ICI, "travail", "revue", "garde-corps-courbe")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
journal = []
_avant = sc.doc
doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
sc.doc = doc


def w(t):
    journal.append(t)
    with io.open(os.path.join(SORTIE, "poids-%s-%s.txt" % (os.path.basename(RACINE), MOTEUR)), "w", encoding="utf-8") as f:
        f.write(u"\n".join(journal) + u"\n")


def faces(d, cache):
    """(pièces, faces de rendu, faces avec les réglages du document, pièces à réglages propres), blocs imbriqués compris."""
    if d.Id in cache:
        return cache[d.Id]
    n = f = f0 = propres = 0
    for o in d.GetObjects():
        if isinstance(o, rdo.InstanceObject):
            a, b, c, e = faces(o.InstanceDefinition, cache)
            n, f, f0, propres = n + a, f + b, f0 + c, propres + e
            continue
        n += 1
        if getattr(o.Attributes, "CustomMeshingParameters", None) is not None:
            propres += 1
        if isinstance(o.Geometry, rg.Brep):
            o.CreateMeshes(rg.MeshType.Render, o.GetRenderMeshParameters(), False)
            f += sum(m.Faces.Count for m in o.GetMeshes(rg.MeshType.Render) or [])
            f0 += sum(m.Faces.Count for m in rg.Mesh.CreateFromBrep(o.Geometry, doc.GetCurrentMeshingParameters()) or [])
        elif isinstance(o.Geometry, rg.Mesh):
            f, f0 = f + o.Geometry.Faces.Count, f0 + o.Geometry.Faces.Count
    cache[d.Id] = n, f, f0, propres
    return cache[d.Id]


def fidelite(gc):
    """Pièces allégées comparées à la conversion d'origine : fermées, même boîte, même volume."""
    import garde_corps_pieces as GF, gdl_scene, gdl_lib
    from gdl import hote
    from gdl.interp import Interpreter
    lib = gdl_lib.library()
    for nom, ctx in [("Poteau de garde-corps 27", hote.poteau(1.0)), (u"Poteau fer coulé 27", hote.poteau(1.0)),
                     (u"Poteau par révolution 27", hote.poteau(1.0)), ("Pilastre 27", hote.poteau(1.0)),
                     ("Lisse 27", hote.lisse([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])),
                     (u"Lisse profilée 27", hote.lisse([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])),
                     ("Lisse 27", hote.lisse([(2.2667 * math.sin(a / 12.0), 2.2667 * math.cos(a / 12.0), 0.0) for a in range(-12, 13)])),
                     ("Lisse 27", hote.lisse([(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (2.0, 1.5, 0.0)])),
                     ("Panneau de garde-corps 27", hote.panneau(1.4, 0.1, 0.9))]:
        ecart = vol = 0.0
        ouvertes = n = refaites = 0
        for s in Interpreter(lib).run_part(lib.find(nom), hote=ctx).shapes:
            if s.kind == "tube" and len(GF._chemin(s)) < 2:
                continue
            a = [g[0] for g in gdl_scene.scene_to_geometry(gc._Scene(s))[0]]
            b = [g[0] for g in gdl_scene.scene_to_geometry(gc._Scene(GF.alleger(s)))[0]]
            c = [g[0] for g in gc._convertir([s])[0]]
            n += len(c)
            ouvertes += sum(1 for g in c if not g.IsValid or not g.IsSolid)
            refaites += any(not g.IsValid or not g.IsSolid for g in b) or not b
            ba, bc = rg.BoundingBox.Empty, rg.BoundingBox.Empty
            for g in a:
                ba.Union(g.GetBoundingBox(True))
            for g in c:
                bc.Union(g.GetBoundingBox(True))
            ecart = max(ecart, ba.Min.DistanceTo(bc.Min), ba.Max.DistanceTo(bc.Max))
            va, vc = [sum(abs(g.GetVolume()) for g in x if g.IsSolid) for x in (a, c)]
            if va > 0:
                vol = max(vol, abs(vc - va) / va)
        w(u"%s  %-26s %d pièces, %d ouvertes, %d forme(s) reprise(s) d'origine, boîte à %.2f mm près, volume à %.1f %% près" % (
            u"ok   " if not ouvertes and ecart < 1e-3 and vol < 0.03 else u"RATÉ ", nom, n, ouvertes, refaites, ecart * 1000, vol * 100))


def main():
    import gdl_core as core, gdl_garde_corps as gc
    k = core.unit_factor(doc)
    P = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
    w(u"Rhino %s, %s, générateur version %s, %s" % (Rhino.RhinoApp.Version, MOTEUR, gc.VERSION, RACINE))
    if hasattr(gc, "_convertir"):
        fidelite(gc)
    traces = [("ligne 4 m", rg.LineCurve(P(0, 0), P(4, 0))),
              ("arc 9,4 m", rg.ArcCurve(rg.Arc(P(-3, 0), P(0, 3), P(3, 0)))),
              # cas 169 de la passe 2 : 1,69 et 1,80 s de gel relevés le 29/12/2026 dans Rhino 9.2
              ("arc de 4 x 1,2 m, facettes", rg.ArcCurve(rg.Arc(P(0, 0), P(2, 1.2), P(4, 0))))]
    for preset in ("Panneaux", "Lisses", "Barreaux", "Fonte"):
        for nom, crv in traces:
            for d in [x for _i in range(4) for x in doc.InstanceDefinitions if x is not None and not x.IsDeleted]:
                doc.InstanceDefinitions.Delete(d.Index, True, True)      # à froid : aucune pièce déjà faite
            if hasattr(gc, "_FORMES"):
                gc._FORMES.clear()
            spec = gc.spec(preset)
            v, _o = gc.relire_courbe(doc, crv, core.defaults_of(spec["tabs"], spec["general"]))
            if "facettes" in nom:
                v["sur_courbe"] = "facettes"
            t = [time.time()]
            dlg = core.OptionsDialog(spec["dialog_title"], spec["general"], list(spec["tabs"]), v, k, "cm", spec["constrain"],
                                     spec["build"], None, None)
            t.append(time.time())
            try:
                fait = []
                for h in (1.1, 1.2):
                    v2 = dict(v, hauteur=h)
                    t0 = time.time()
                    elements = spec["build"](v2)
                    t1 = time.time()
                    dlg.view.set_geometry(elements)
                    fait.append((t1 - t0, time.time() - t1))
                traits = len(dlg.view.lines)
                maillage = sum(p[0].Faces.Count for p in getattr(dlg.view, "pieces", []))
            finally:
                dlg.view.fermer()
                dlg.Dispose()
            t0 = time.time()
            idx, _n = core.ensure_definition(doc, spec, v)
            pose = time.time() - t0
            n, f, f0, propres = faces(doc.InstanceDefinitions[idx], {})
            gel = max(a + b for a, b in fait)
            w(u"%s  %-8s %s | fenêtre %.2f s | réglage : %s | pose %.2f s | %d pièces, %d faces de rendu (%d aux réglages du "
              u"document), %d à maillage propre | aperçu : %d faces, %d traits" % (
                  u"ok   " if t[1] - t[0] < 1.0 and gel < 0.2 else u"LENT ", preset, nom, t[1] - t[0],
                  u", ".join(u"%.2f + %.2f s" % x for x in fait), pose, n, f, f0, propres, maillage, traits))
    w(u"fin")


try:
    main()
except Exception:
    w(u"ERREUR\n" + traceback.format_exc())
finally:
    sc.doc = _avant
    doc.Dispose()
