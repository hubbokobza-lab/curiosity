#! python 3
# -*- coding: utf-8 -*-
"""Lance tools/rhino_essai_deux_documents.py sous le Python 3 de Rhino 8 et 9 (moteur de la
commande Curiosity dans ces versions)."""
import os, io
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rhino_essai_deux_documents.py")
with io.open(f, encoding="utf-8") as h:
    code = h.read()
exec(compile(code, f, "exec"), {"__file__": f, "__name__": "__main__"})
