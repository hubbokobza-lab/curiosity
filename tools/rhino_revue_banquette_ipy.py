# -*- coding: utf-8 -*-
"""Même revue que rhino_revue_banquette.py, sans captures, dans IronPython 2.7 (le moteur de Rhino 7,
que Rhino 8 et 9 gardent pour les scripts sans « #! python 3 ») : journal dans journal_ipy.txt."""
import os, io
BANQUETTE_LEGER = True
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rhino_revue_banquette.py")
__file__ = _f
exec(compile(io.open(_f, encoding="utf-8").read().replace(u"#! python 3", u"", 1).replace(u"# -*- coding: utf-8 -*-", u"", 1), _f, "exec"))
