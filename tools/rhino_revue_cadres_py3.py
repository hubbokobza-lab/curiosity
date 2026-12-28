#! python 3
# -*- coding: utf-8 -*-
"""Lance tools/rhino_revue_cadres.py sous le Python 3 de Rhino 8 et 9 (le script seul, sans cet
en-tête, tourne sous IronPython 2.7, comme dans Rhino 7)."""
import os, io
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rhino_revue_cadres.py")
with io.open(f, encoding="utf-8") as h:
    code = h.read()
exec(compile(code, f, "exec"), {"__file__": f, "__name__": "__main__"})
