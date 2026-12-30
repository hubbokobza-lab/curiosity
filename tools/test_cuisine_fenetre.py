#! python 3
# -*- coding: utf-8 -*-
# Essai de la fenêtre d'options de la cuisine dans Rhino (tracé en L), puis pose du résultat.
# Lancer dans un document neuf : -RunPythonScript, puis le chemin de ce fichier. Rapport dans cache/.
from __future__ import print_function
import sys, os, traceback
try:
    import Rhino  # noqa: F401
except ImportError:
    print("Se lance dans Rhino : rien n'a été vérifié.")
    sys.exit(2)
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RAPPORT = os.path.join(RACINE, "cache", "rapport_cuisine_fenetre.txt")
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
sys.path.insert(0, os.path.join(RACINE, "rhino"))
sys.path.insert(0, RACINE)
for m in list(sys.modules):  # code à jour (interpréteur compris) ; le premier chargement est lent
    if m.startswith("gdl"):
        del sys.modules[m]
out = []


def log(*a):
    out.append(" ".join(str(x) for x in a))
    with open(RAPPORT, "w") as f:
        f.write("\n".join(out))


try:
    import scriptcontext as sc
    import Rhino.Geometry as rg, Rhino.DocObjects as rdo
    import gdl_core as core, gdl_cuisine as K
    doc = sc.doc
    log("document :", doc.Name, "objets :", doc.Objects.Count)
    sp = K.spec()
    v = core.defaults_of(sp["tabs"], sp["general"])
    v["courbe"] = [[0, 0, 0], [3.6, 0, 0], [3.6, -2.4, 0]]
    v = K.constrain(v)
    log("fenêtre ouverte")
    r = core.ask_options(sp, v, doc)
    if r is None or r == core.SWAP:
        log("annulé")
    else:
        r = sp["apres_options"](r, doc)
        r = K.constrain(r)
        for tr in r["modules"]["troncons"]:
            log("tronçon :", [(m["type"], m["l"], m.get("src"), m.get("src_haut"), m.get("epingle")) for m in tr])
        log("coins :", r["modules"]["coins"])
        log("rôles :", dict((k, r.get(k)) for k in K.ROLES))
        idx, name = core.ensure_definition(doc, sp, r)
        attr = rdo.ObjectAttributes()
        core._tag(attr, sp, r)
        oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(0, -500, 0), attr)
        doc.Views.Redraw()
        log("posée :", oid, name)
    log("OK")
except Exception:
    log(traceback.format_exc())
