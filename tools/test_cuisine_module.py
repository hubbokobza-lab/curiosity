#! python 3
# -*- coding: utf-8 -*-
# Essai de la fenêtre d'un module de cuisine (celle qu'ouvre un clic sur le plan), seule.
# Lancer : -RunPythonScript, puis le chemin. Ouvre le module 4 du premier tronçon, puis un coin ;
# le rapport (choix fait, tronçon recalculé) est dans cache/rapport_cuisine_module.txt.
from __future__ import print_function
import sys, os, traceback
try:
    import Rhino  # noqa: F401
except ImportError:
    print("Se lance dans Rhino : rien n'a été vérifié.")
    sys.exit(2)
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RAPPORT = os.path.join(RACINE, "cache", "rapport_cuisine_module.txt")
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
sys.path.insert(0, os.path.join(RACINE, "rhino"))
sys.path.insert(0, RACINE)
for m in ("gdl_cuisine", "gdl_cuisine_plan"):
    sys.modules.pop(m, None)
out = []


def log(*a):
    out.append(" ".join(str(x) for x in a))
    with open(RAPPORT, "w") as f:
        f.write("\n".join(out))


try:
    import Rhino.UI
    import gdl_core as core, gdl_cuisine as K, gdl_cuisine_plan as C
    sp = K.spec()
    v = core.defaults_of(sp["tabs"], sp["general"])
    v["courbe"] = [[0, 0, 0], [3.6, 0, 0], [3.6, -2.4, 0]]
    v = K.constrain(v)
    defauts = dict((r, v.get(r) or K.DEFAUT.get(r, "")) for r in K.ROLES)
    t = v["modules"]["troncons"][0]
    log("avant :", [(m["type"], m["l"]) for m in t])
    dlg = K.DialogueModule().configurer(u"Module 4 du tronçon 1 : meuble bas", t[3], defauts)
    ok = dlg.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
    log("module : ok=%s action=%r m=%s" % (ok, dlg.action, dlg.m))
    if ok and dlg.action == "":
        t[3] = dlg.m
        pts, _z = K.trace(v)
        a, b = C.libre(pts)[0]
        log("après :", [(m["type"], m["l"], m.get("src")) for m in C.recalculer(t, b - a)])
    dlg = K.DialogueModule().configurer(u"Coin 1", v["modules"]["coins"][0], defauts, coin=True)
    ok = dlg.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
    log("coin : ok=%s action=%r m=%s" % (ok, dlg.action, dlg.m))
    log("OK")
except Exception:
    log(traceback.format_exc())
