# -*- coding: utf-8 -*-
"""Planche des dessins de tapis, sans Rhino : un PNG par modèle.

    python3 -B tools/planche_tapis.py <dossier> [modèle…] [--rond]"""
from __future__ import division, print_function
import os
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import tapis_laine as LA
import tapis_motifs as MO
import tapis_plan as PL

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    rond = "--rond" in sys.argv
    if not os.path.isdir(a[0]):
        os.makedirs(a[0])
    dens = dict((c, n) for c, _l, n in LA.NOUAGES)
    for m in a[1:] or MO.ORDRE:
        M, t = MO.MODELES[m], time.time()
        l, h = (2.4, 2.4) if rond else M["format"]
        D = MO.dessin(m, l, h, dens[M["densite"]], None, PL.contour("ovale", l, h) if rond else None)
        t1 = time.time() - t
        r = M["reglages"]
        LA.texture(D, os.path.join(a[0], m + (".rond" if rond else "") + ".png"), {"plat": "plat"}.get(r.get("poil"), "velours"), 1, 0.05, r.get("abrash", 0.05), r.get("patine", 0.0))
        print("%-20s %4d x %4d nœuds, dessin %.1f s, image %.1f s" % (m, D.nx, D.ny, t1, time.time() - t - t1))
