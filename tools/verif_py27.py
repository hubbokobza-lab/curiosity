"""Contrôle avant paquet : un script sans « #! python 3 » passe par IronPython 2.7, même dans Rhino 8 et 9.
Tout fichier .py contenant un caractère non ASCII doit déclarer son encodage sur ses deux premières lignes."""
import sys, re, glob, os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
mauvais = []
for fn in sorted(glob.glob("gdl/*.py") + glob.glob("rhino/*.py")):
    s = open(fn, encoding="utf-8").read()
    if not s.isascii() and not any(re.search(r"coding[:=]", l) for l in s.split("\n")[:2]):
        mauvais.append(fn)
if mauvais:
    sys.exit("Encodage non déclaré (refusé par IronPython) : " + ", ".join(mauvais))
print("Python 2.7 : déclarations d'encodage OK")
