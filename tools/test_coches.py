# -*- coding: utf-8 -*-
"""Liste à cocher des éléments d'une disposition (rhino/gdl_coches.py) : replier, filtrer, cocher, hors de Rhino (doublure d'Eto).

    python3 -B tools/test_coches.py"""
from __future__ import print_function
import os
import sys
import types
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(ICI, "..", "rhino")]
import faux_eto
sys.modules["Eto"] = types.ModuleType("Eto")
faux_eto.installer()
faux = types.ModuleType("gdl_core")
faux.P = lambda *a, **k: types.SimpleNamespace()
sys.modules["gdl_core"] = faux
garde = types.ModuleType("gdl_garde")
garde.protege = lambda f: f
sys.modules["gdl_garde"] = garde
import gdl_coches as C

fautes = []


def verifie(ok, quoi):
    if not ok:
        fautes.append(quoi)
        print("FAUTE  " + quoi)


FAMILLES = [("Arbres", [("chene", "Chêne"), ("olivier", "Olivier")]), ("Vivaces", [("lavande", "Lavande"), ("sauge", "Sauge")]), ("Vide", []),
            ("Chaises", [("c1", "Chaise en hêtre")])]
W = C.ListeCoches().configurer([["olivier", 2.0]], FAMILLES)
vus = lambda: [x[5] for x in W.lignes if x[4].Visible]
titre = lambda f: next(t.Text for n, _l, t in W.entetes if n == f)
clic = lambda f: next(t for n, _l, t in W.entetes if n == f).MouseDown(None, None)
appels = []
W.signaler = lambda a, b: appels.append(1)

verifie(vus() == ["chene", "olivier"], "au départ, seule la famille qui a un élément coché est ouverte : %s" % vus())
verifie(titre("Arbres") == "▾ Arbres (2), 1 coché" and titre("Vivaces") == "▸ Vivaces (2)", "titres : %s, %s" % (titre("Arbres"), titre("Vivaces")))
verifie(len(W.entetes) == 3, "une famille vide n'a pas de titre")
clic("Arbres")
verifie(vus() == [] and titre("Arbres") == "▸ Arbres (2), 1 coché", "repliée, la famille dit qu'un élément est coché")
verifie(W.valeur() == [["olivier", 2.0]] and not appels, "replier ne change pas les réglages et ne relance pas le calcul")
clic("Vivaces")
verifie(vus() == ["lavande", "sauge"], "un clic déplie")
W.filtre.Text = "chai"
W.filtre.TextChanged(None, None)
verifie("c1" in vus() and "lavande" not in vus(), "le filtre trouve dans une famille repliée : %s" % vus())
W.filtre.Text = ""
W.filtre.TextChanged(None, None)
verifie(vus() == ["lavande", "sauge"], "filtre vidé : les familles reviennent comme avant")
W._basculer("Chaises")
verifie("c1" in vus() and ["c1", 1.0] in W.valeur() and len(appels) == 1, "« tout » sur une famille repliée la coche, l'ouvre, et recalcule une fois")
W._basculer("Chaises")
verifie(W.valeur() == [["olivier", 2.0]], "« rien » la décoche")
W._plier_tout(None, None)
verifie(vus() == [] and W.tous.Text == "Tout déplier", "tout replier")
W._plier_tout(None, None)
verifie(len(vus()) == 5 and W.tous.Text == "Tout replier", "tout déplier")
W.definir([["sauge", 1.0]])
verifie(vus() == ["lavande", "sauge"], "réglages relus : la famille cochée s'ouvre, les autres se replient")
print("Éléments à cocher : %d faute(s)" % len(fautes))
sys.exit(1 if fautes else 0)
