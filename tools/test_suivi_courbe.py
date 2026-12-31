# -*- coding: utf-8 -*-
"""Moulure, corniche, table et cadre suivent leur courbe ; un geste, un Ctrl+Z (tools/hors_rhino/suivi_courbe.py). Demande Rhino 9 (Mac).

    python3 -B tools/test_suivi_courbe.py"""
from __future__ import print_function
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino  # noqa: E402

if hors_rhino.manque():
    print("Essai sauté : il manque %s." % hors_rhino.manque())
    sys.exit(0)
r = subprocess.run([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "suivi_courbe.py"),
                    os.path.dirname(ICI)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
t = r.stdout.decode("utf-8", "replace")
print(t if "-v" in sys.argv or "Bilan : 0 " not in t else "\n".join(l for l in t.splitlines() if not l.startswith("  ok")))
sys.exit(0 if "Bilan : 0 " in t else 1)
