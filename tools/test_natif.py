# -*- coding: utf-8 -*-
"""Les calculs du plugin (plugin/Calcul.cs, Tissu.cs, Formes.cs) rendent exactement les nombres de leur version Python.
    python3 -B tools/test_natif.py            compile le plugin, puis compare, cinq familles à la fois
Demande Rhino 9 (Mac) installé, pas ouvert, et ~/.dotnet ; sinon l'essai est sauté."""
from __future__ import print_function
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino as H


def main():
    if H.manque():
        print("sauté : il manque " + H.manque())
        return 0
    sortie = os.path.join(H.SORTIE, "plugin")
    r = subprocess.run([H.DOTNET, "build", os.path.join(H.RACINE, "plugin"), "-c", "Release", "-v", "q", "-o", sortie],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode:
        print(r.stdout.decode("utf-8", "replace"))
        return 1
    H.construire()
    with ThreadPoolExecutor(5) as pool:
        R = list(pool.map(lambda f: H.lancer(os.path.join(ICI, "hors_rhino", "calculs.py"), H.RACINE, os.path.join(sortie, "Curiosity.rhp"), f,
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT), sys.argv[1:] or ["tissu", "calcul", "coussins", "rideaux", "formes"]))
    for q in R:
        print(q.stdout.decode("utf-8", "replace"))
    return 1 if any(q.returncode for q in R) else 0


if __name__ == "__main__":
    sys.exit(main())
