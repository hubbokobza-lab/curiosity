#! python 3
"""Planche de test dans Rhino : insère les objets du catalogue avec leurs valeurs par défaut,
en grille, et écrit un rapport dans cache/planche.log. Argument optionnel : filtre de texte."""
import sys, os, time, traceback
ROOT = os.path.expanduser("~/Desktop/GDL-Rhino")
for d in (ROOT, os.path.join(ROOT, "rhino")):
    if d not in sys.path:
        sys.path.insert(0, d)
import importlib
import Rhino, Rhino.Geometry as rg, scriptcontext as sc
import gdl_core, gdl_scene, gdl_lib
for m in (gdl_core, gdl_scene, gdl_lib):
    importlib.reload(m)

FILTRE = os.environ.get("GDL_FILTRE", "")
LIMITE = int(os.environ.get("GDL_LIMITE", "40"))
log = open(os.path.join(ROOT, "cache", "planche.log"), "w", encoding="utf-8")
cat = sorted(gdl_lib.catalogue().items())
cat = [c for c in cat if FILTRE.lower() in c[0].lower()][:LIMITE]
doc = sc.doc
k = gdl_core.unit_factor(doc)
col, x, y, rowh = 0, 0.0, 0.0, 0.0
for label, name in cat:
    t = time.time()
    try:
        spec = gdl_lib.spec_for(name)
        values = gdl_core.defaults_of(spec["tabs"], spec["general"])
        idx, _ = gdl_core.ensure_definition(doc, spec, values)
        idef = doc.InstanceDefinitions[idx]
        n = len(idef.GetObjects())
        bb = rg.BoundingBox.Empty
        for o in idef.GetObjects():
            bb.Union(o.Geometry.GetBoundingBox(True))
        w = (bb.Max.X - bb.Min.X) if bb.IsValid else 1.0 * k
        h = (bb.Max.Y - bb.Min.Y) if bb.IsValid else 1.0 * k
        xf = rg.Transform.Translation(x - (bb.Min.X if bb.IsValid else 0), y - (bb.Min.Y if bb.IsValid else 0), 0)
        a = Rhino.DocObjects.ObjectAttributes()
        gdl_core._tag(a, spec, values)
        doc.Objects.AddInstanceObject(idx, xf, a)
        dot = rg.TextDot(label.split(" / ")[-1], rg.Point3d(x, y - 0.15 * k, 0))
        doc.Objects.AddTextDot(dot)
        log.write("OK\t%s\t%d objets\t%.1fs\n" % (label, n, time.time() - t))
        x += max(w, 0.3 * k) + 0.5 * k
        rowh = max(rowh, h)
        col += 1
        if col % 8 == 0:
            x, y, rowh = 0.0, y + rowh + 1.0 * k, 0.0
    except Exception:
        log.write("ERREUR\t%s\n%s\n" % (label, traceback.format_exc()))
    log.flush()
log.close()
doc.Views.Redraw()
