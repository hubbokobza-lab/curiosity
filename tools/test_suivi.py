#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Végétation, disposition dans une emprise et parterre suivent leur contour : point tiré, déplacé, tourné, mis à l'échelle, forme impossible,
copies, support effacé, objet posé avant ; pour chaque geste, un Ctrl+Z rend l'état d'avant et un Ctrl+Maj+Z le refait.

    python3 -B tools/test_suivi.py        (15 s ; Mac avec Rhino 9, sans l'ouvrir ; le calcul seul est vérifié partout)

D'abord le calcul (gdl_constance, sans Rhino), puis les vrais outils dans tools/hors_rhino/suivi.py, qui dit ce qui est imité. Rend 2 si
RhinoCommon n'est pas là."""
from __future__ import print_function
import io
import json
import math
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(ICI, "..", "rhino")]
import gdl_constance as C
import gdl_vegetation_pose as S
import hors_rhino

fautes = []
R = [(0, 0), (5, 0), (5, 3), (0, 3)]
DENSITE, RAYON = 4.4, 0.32


def dire(ok, t):
    if not ok:
        fautes.append(t)


def semis(P, cale=None, depart=R):
    return S.poursuivre([P], [depart], cale, DENSITE, 0.3, 7, rayons=[RAYON])


# -- le calcul
base = S.semer([R], DENSITE, 0.3, 7, rayons=[RAYON])
dire([q[:3] for q in semis(R)] == [q[:3] for q in base], u"contour inchangé : le semis devrait être celui de la pose")
for nom, P in ((u"sommet tiré", [(0, 0), (5, 0), (6.5, 4), (0, 3)]), (u"côté rentré", [(0, 0), (4, 0), (4, 3), (0, 3)]),
               (u"agrandi trois fois", [(0, 0), (15, 0), (15, 9), (0, 9)]), (u"bande étroite", [(0, 0), (5, 0), (5, .5), (0, .5)])):
    L = semis(P)
    v, z = [q for q in L if q[0] is not None], S.Zone([P])
    besoin = S.tenir(z, [RAYON], 0.0, 7)[0]
    gardes = len([q for q in v if isinstance(q[7], int)])
    dedans = len([q for q in base if z.signee(q[0], q[1]) >= besoin - 1e-6])
    voulu = len(base) * z.aire() / S.Zone([R]).aire()
    dire(gardes == dedans, u"%s : %d plantes gardées sur %d encore dedans" % (nom, gardes, dedans))
    dire(abs(len(v) - voulu) <= max(2, 0.1 * voulu), u"%s : %d plantes, %d attendues" % (nom, len(v), voulu))
    dire(min(z.signee(q[0], q[1]) for q in v) > besoin - 1e-5, u"%s : une plante dépasse du contour" % nom)
    dire(min(math.hypot(a[0] - b[0], a[1] - b[1]) for i, a in enumerate(v) for b in v[:i]) >= 0.3 - 1e-6, u"%s : deux plantes trop proches" % nom)
    dire(L == semis(P), u"%s : deux calculs, deux résultats" % nom)
a, b = [semis([(0, 0), (15, 0), (15 + d, 9 + d), (0, 9)]) for d in (0, 0.2)]
m = len([1 for q in a if any(math.hypot(q[0] - r[0], q[1] - r[1]) < 0.05 for r in b)])
dire(m > 0.85 * len(a), u"sommet tiré de 20 cm de plus : %d plantes sur %d seulement n'ont pas bougé" % (m, len(a)))
P3, f = [(0, 0, 0), (5, 0, 0), (5, 3, 0), (0, 3, 0)], [10, 20, 1, 0]
g = [3, 2, 0, 37.0]
dire(C.raccorder(P3, C.vers(g, P3), f)[1] and C.pareil(C.raccorder(P3, C.vers(g, P3), f)[0], g, 1e-6), u"contour déplacé et tourné : mouvement non retrouvé")
Q = C.vers(f, P3)
Q[2] = (18, 26, 1)
dire(C.raccorder(P3, Q, f) == (f, False), u"sommet tiré : le repère a bougé")
dire(C.pareil(C.dans(g, C.vers(g, P3)), P3, 1e-5), u"aller et retour entre repères")
print("Calcul : %d faute(s)." % len(fautes))

# -- les vrais outils
if hors_rhino.manque():
    for x in fautes:
        print("NON " + x)
    print("NON VÉRIFIÉ, les outils eux-mêmes : " + hors_rhino.manque())
    sys.exit(1 if fautes else 2)
hors_rhino.construire()
dossier, en_cours = tempfile.mkdtemp(), []
for partie in ("vegetation", "emprise", "parterre"):       # indépendantes : ensemble
    s, j = os.path.join(dossier, partie + ".json"), io.open(os.path.join(dossier, partie + ".txt"), "wb")
    en_cours.append((partie, s, j, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "suivi.py"),
                                                    os.path.dirname(ICI), s, partie], stdout=j, stderr=subprocess.STDOUT)))
for partie, s, j, p in en_cours:
    p.wait()
    j.close()
    if not os.path.exists(s):
        with io.open(j.name, encoding="utf-8", errors="replace") as h:
            fautes.append(partie + " : l'essai s'est arrêté\n" + h.read()[-1500:])
        continue
    with io.open(s, encoding="utf-8") as h:
        r = json.load(h)
    fautes += r["fautes"]
    pire = max(r["temps"].items(), key=lambda q: q[1])
    print("%s : %d cas, %d faute(s), le plus long %.2f s (%s)." % (partie, len(r["faits"]), len(r["fautes"]), pire[1], pire[0]))
for x in fautes:
    print("NON " + x)
sys.exit(1 if fautes else 0)
