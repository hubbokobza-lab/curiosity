#! python 3
# -*- coding: utf-8 -*-
"""Même revue que tools/rhino_revue_pieds_corniches.py, exécutée par Python 3 (Rhino 8 et 9)."""
import os, io
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rhino_revue_pieds_corniches.py")
with io.open(_f, encoding="utf-8") as _h:
    _src = _h.read()
exec(compile(_src, _f, "exec"), {"__file__": _f, "__name__": "__main__"})
