# -*- coding: utf-8 -*-
"""Mesure du garde-corps sur des courbes dans Rhino : temps de pose, nombre d'objets dans le bloc,
écart à la courbe dessinée. Sert à comparer deux versions du générateur (sans fenêtre, sans annulation).

Lancer : _-RunPythonScript ".../tools/rhino_mesure_garde_corps.py"
Rapport : travail/revue/garde-corps-courbe/<sc.sticky["gc_mesure"] ou « mesure »>.txt
Chaque cas est posé deux fois : « à froid » (aucune définition d'élément dans le document) puis « à chaud ».
Travaille dans un document sans fenêtre, fermé à la fin.
"""
from __future__ import print_function, division
import io, os, sys, time, traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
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
import scriptcontext as sc

doc = Rhino.RhinoDoc.CreateHeadless(None)   # document sans fenêtre : rien d'ouvert n'est touché
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
_avant = sc.doc
sc.doc = doc

SORTIE = os.path.join(RACINE, "travail", "revue", "garde-corps-courbe")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
journal = []


def w(t):
    journal.append(t)
    with io.open(os.path.join(SORTIE, "%s.txt" % (sc.sticky.get("gc_mesure") or "mesure")), "w", encoding="utf-8") as f:
        f.write(u"\n".join(journal) + u"\n")


def blocs():
    return set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)


def compter(d):
    """(objets directs, solides et surfaces une fois tout décomposé, faces, définitions d'éléments employées)."""
    direct = pieces = faces = 0
    defs = set()
    for o in d.GetObjects():
        direct += 1
        if isinstance(o, rdo.InstanceObject):
            defs.add(o.InstanceDefinition.Id)
            _d, p, f, s = compter(o.InstanceDefinition)
            pieces, faces, defs = pieces + p, faces + f, defs | s
        else:
            pieces += 1
            g = o.Geometry
            faces += g.Faces.Count if isinstance(g, (rg.Brep, rg.Mesh)) else 1
    return direct, pieces, faces, defs


def main():
    import gdl_core as core, gdl_garde_corps as gc
    k = core.unit_factor(doc)
    P = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
    r = 20.0 / 3.141592653589793       # demi-cercle de 20 m
    motif = [rg.Box(rg.Plane.WorldXY, rg.Interval(a * k, b * k), rg.Interval(-0.01 * k, 0.01 * k),
                    rg.Interval(c * k, d * k)).ToBrep()
             for a, b, c, d in [(0, 1, 0, .05), (0, 1, .75, .8), (0, .05, .05, .75), (.95, 1, .05, .75)]
             + [(0.1 + 0.2 * i, 0.12 + 0.2 * i, .05, .75) for i in range(5)]]
    avant = blocs()
    w(u"Rhino %s, Python %s, générateur version %s" % (Rhino.RhinoApp.Version, sys.version.split()[0], gc.VERSION))
    traces = [("arc 20 m", rg.ArcCurve(rg.Arc(P(-r, 0), P(0, r), P(r, 0)))),
              ("libre", rg.Curve.CreateInterpolatedCurve([P(0, 0), P(5, 3), P(10, -2), P(15, 2), P(18, 0)], 3)),
              ("droite 20 m", rg.LineCurve(P(0, 0), P(20, 0)))]
    cas = [("Panneaux", {}), ("Lisses", {}), ("Barreaux", {}), ("Panneaux", {"panneau_src": "bloc:Mesure motif"})]
    modes = [m for m in ("facettes", "suivre") if hasattr(gc, "SUIVRE")] or ["(version sans le réglage)"]
    for preset, reglages, nom, crv, mode in [(p, r_, n, c, m) for p, r_ in cas for n, c in traces for m in modes]:
        temps = []
        for passe in (0, 1):
            if passe == 0:             # à froid : aucune définition d'élément
                for _t in range(4):
                    for d in [x for x in doc.InstanceDefinitions if x is not None and not x.IsDeleted and x.Id not in avant]:
                        doc.InstanceDefinitions.Delete(d.Index, True, True)
                doc.InstanceDefinitions.Add("Mesure motif", "", rg.Point3d.Origin, motif)
            spec = gc.spec(preset)
            v = core.defaults_of(spec["tabs"], spec["general"])
            v.update(reglages)
            v["sur_courbe"] = mode
            v["mesure"] = passe        # réglage sans effet : change seulement le nom du bloc
            t = time.time()
            v, _o = gc.relire_courbe(doc, crv, v)
            idx, _n = core.ensure_definition(doc, spec, v)
            temps.append(time.time() - t)
        direct, pieces, faces, defs = compter(doc.InstanceDefinitions[idx])
        w(u"%s%s | %s (%.1f m) | %s | à froid %.2f s, à chaud %.2f s | %d objets dans le bloc, %d pièces, %d faces, %d définitions"
          % (preset, u" motif" if reglages else u"", nom, crv.GetLength() / k, mode, temps[0], temps[1], direct, pieces, faces, len(defs)))
    for _t in range(4):
        for d in [x for x in doc.InstanceDefinitions if x is not None and not x.IsDeleted and x.Id not in avant]:
            doc.InstanceDefinitions.Delete(d.Index, True, True)
    w(u"fin, définitions restantes : %d" % len(blocs() - avant))


try:
    main()
except Exception:
    w(u"ERREUR\n" + traceback.format_exc())
finally:
    sc.doc = _avant
    doc.Dispose()
