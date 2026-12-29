# -*- coding: utf-8 -*-
"""Même mesure que tools/rhino_chrono.py, exécutée par IronPython (moteur de Rhino 7 ; Rhino 8 et 9 l'ont aussi)."""
import io, os
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rhino_chrono.py")
with io.open(_f, encoding="utf-8") as _h:
    _src = _h.read().replace("coding: utf-8", "")   # Python 2 refuse cette ligne dans un texte déjà décodé
exec(compile(_src, _f, "exec"), {"__file__": _f, "__name__": "__main__"})
