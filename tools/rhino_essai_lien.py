#! python 3
# -*- coding: utf-8 -*-
"""Essai du lien courbe -> objet (rhino/gdl_lien.py) dans le document ouvert, sans fenêtre ni _Undo.

Lancer : _-RunPythonScript "<branche>/tools/rhino_essai_lien.py"
Tout est posé sur le calque « Essai lien escaliers », à x < -50 m, puis supprimé à la fin (objets,
définitions de bloc créées, textes Curiosity/courbes_liees ajoutés). Journal :
<branche>/travail/revue/escaliers/essai_lien.log (ou le dossier temporaire si travail/ manque).
Ce script appelle gdl_lien.mettre_a_jour lui-même : il vérifie la partie Python, pas l'écoute du plugin.
"""
from __future__ import division, print_function, absolute_import
import os, sys, io, json, time, traceback
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for p in (os.path.join(RACINE, "rhino"), RACINE):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
for n, m in list(sys.modules.items()):
    f = getattr(m, "__file__", None) or ""
    if n.split(".")[0] in ("gdl_core", "gdl_lien", "escalier", "escalier_plan", "escalier_tremie", "gdl_garde_corps") \
            and not os.path.abspath(f).startswith(RACINE):
        del sys.modules[n]

import scriptcontext as sc
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import System

dossier = os.path.join(RACINE, "travail", "revue", "escaliers")
if not os.path.isdir(dossier):
    import tempfile
    dossier = tempfile.gettempdir()
journal = []


def w(t):
    journal.append(t)
    print("essai lien : " + t)


doc = sc.doc
CALQUE = "Essai lien escaliers"
TAG = "essai_lien_escaliers"
index_avant = doc.Strings.GetValue("Curiosity", "courbes_liees")
defs_avant = set(d.Index for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
try:
    import gdl_core as core, gdl_lien, escalier as es, escalier_plan as ep, gdl_garde_corps as gc
    k = core.unit_factor(doc)
    li = doc.Layers.FindByFullPath(CALQUE, -1)
    if li < 0:
        li = doc.Layers.Add(CALQUE, System.Drawing.Color.Gray)
    X0 = -80.0

    def P(x, y):
        return rg.Point3d((X0 + x) * k, y * k, 0)

    def attrs():
        a = rdo.ObjectAttributes()
        a.LayerIndex = li
        a.SetUserString(TAG, "1")
        return a

    def etat(oid):
        o = doc.Objects.FindId(oid)
        v = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
        return o, v

    # 1. escalier lié sur un L
    c1 = rg.Polyline([P(0, 0), P(2.24, 0), P(2.24, 2.24)]).ToNurbsCurve()
    cid1 = doc.Objects.AddCurve(c1, attrs())
    spec = es.spec_courbe()
    s, pts = es.lire_foulee(doc, c1)
    v = core.defaults_of(spec["tabs"], spec["general"])
    v["forme"], v["_foulee"] = ep.COURBE, pts
    v = es.constrain(v, "")
    idx, _n = core.definition_propre(doc, spec, v)
    a = attrs()
    core._tag(a, spec, v)
    a.SetUserString(core.LIEN, str(cid1))
    gdl_lien.lier(doc, a, cid1)
    oid1 = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(rg.Vector3d(s)), a)
    w("1. escalier posé : %d hauteurs, foulée %.2f m" % (v["nb_hauteurs"], v["longueur_foulee"]))

    # 2. garde-corps lié sur un arc
    t = time.time()
    c2 = rg.ArcCurve(rg.Arc(P(8, 0), P(10, 1), P(12, 0)))
    cid2 = doc.Objects.AddCurve(c2, attrs())
    sp = gc.spec()
    vals = core.defaults_of(sp["tabs"], sp["general"])
    pts2 = gc.polyligne(c2, doc)
    o = pts2[0]
    vals["courbe"] = [[x - o[0], y - o[1], z - o[2]] for (x, y, z) in pts2]
    vals = sp["constrain"](vals, "")
    idx2, _n = core.ensure_definition(doc, sp, vals)
    a2 = attrs()
    core._tag(a2, sp, vals)
    gdl_lien.lier(doc, a2, cid2)
    oid2 = doc.Objects.AddInstanceObject(idx2, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), a2)
    w("2. garde-corps posé en %.2f s" % (time.time() - t))

    # 3. courbes modifiées (remplacées) puis régénération
    c1b = rg.Polyline([P(0, 0), P(2.8, 0), P(2.8, 2.8)]).ToNurbsCurve()
    doc.Objects.Replace(cid1, c1b)
    c2b = c2.DuplicateCurve()
    c2b.Transform(rg.Transform.Translation(2 * k, 0, 0))
    doc.Objects.Replace(cid2, c2b)
    r = gdl_lien.mettre_a_jour(doc, [cid1, cid2], bavard=False)
    _o, v1 = etat(oid1)
    o2 = [x for x, _l in gdl_lien.objets_lies(doc, [cid2])][0]
    ok3 = r["regeneres"] == 2 and v1["nb_hauteurs"] != v["nb_hauteurs"] and abs(o2.InstanceXform.M03 - (o[0] + 2) * k) < 1e-6
    w("3. %s : %s ; escalier %d hauteurs, foulée %.2f m ; garde-corps à x=%.2f m"
      % ("OK" if ok3 else "ÉCHEC", r, v1["nb_hauteurs"], v1["longueur_foulee"], o2.InstanceXform.M03 / k))

    # 4. courbe rendue trop courte : refus, escalier inchangé
    doc.Objects.Replace(cid1, rg.Polyline([P(0, 0), P(1.3, 0)]).ToNurbsCurve())
    r = gdl_lien.mettre_a_jour(doc, [cid1], bavard=False)
    _o, v4 = etat(oid1)
    w("4. %s : %s" % ("OK" if r["refus"] and v4["nb_hauteurs"] == v1["nb_hauteurs"] else "ÉCHEC", r["refus"]))

    # 5. objet déplacé à la main puis courbe déplacée : il revient sur la courbe
    doc.Objects.Transform(o2.Id, rg.Transform.Translation(0, 5 * k, 0), True)
    c2c = c2b.DuplicateCurve()
    c2c.Transform(rg.Transform.Translation(1 * k, 0, 0))
    doc.Objects.Replace(cid2, c2c)
    gdl_lien.mettre_a_jour(doc, [cid2], bavard=False)
    o2 = [x for x, _l in gdl_lien.objets_lies(doc, [cid2])][0]
    w("5. %s : garde-corps à x=%.2f y=%.2f m" % ("OK" if abs(o2.InstanceXform.M13 - o[1] * k) < 1e-6 else "ÉCHEC",
                                                o2.InstanceXform.M03 / k, o2.InstanceXform.M13 / k))

    # 6. courbe supprimée : orpheline, objet gardé
    doc.Objects.Delete(cid1, True)
    r = gdl_lien.mettre_a_jour(doc, None, bavard=False)
    w("6. %s : %s" % ("OK" if r["orphelins"] >= 1 and doc.Objects.FindId(oid1) is not None else "ÉCHEC", r))

    # 7. coût : vérification complète du document
    t = time.time()
    n = len(gdl_lien.objets_lies(doc))
    w("7. balayage de %d objets liés : %.3f s" % (n, time.time() - t))
except Exception:
    w("ERREUR " + traceback.format_exc())
finally:
    # nettoyage : objets marqués, définitions créées, index rendu, calque supprimé
    es_ = rdo.ObjectEnumeratorSettings()
    es_.HiddenObjects = True
    es_.LockedObjects = True
    n = 0
    for o in list(doc.Objects.GetObjectList(es_)):
        if o.Attributes.GetUserString(TAG):
            n += 1 if doc.Objects.Delete(o, True) else 0
    for d in list(doc.InstanceDefinitions):
        if d is not None and not d.IsDeleted and d.Index not in defs_avant and not d.GetReferences(0):
            doc.InstanceDefinitions.Delete(d.Index, True, True)
    if index_avant:
        doc.Strings.SetString("Curiosity", "courbes_liees", index_avant)
    else:
        doc.Strings.Delete("Curiosity", "courbes_liees")
    li = doc.Layers.FindByFullPath(CALQUE, -1)
    if li >= 0 and doc.Layers.CurrentLayerIndex != li:
        doc.Layers.Delete(li, True)
    doc.Views.Redraw()
    w("nettoyage : %d objets supprimés" % n)
    with io.open(os.path.join(dossier, "essai_lien.log"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(t if isinstance(t, type(u"")) else t.decode("utf-8") for t in journal) + u"\n")
