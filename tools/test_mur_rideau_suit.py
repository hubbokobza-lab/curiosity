# -*- coding: utf-8 -*-
"""Le mur-rideau suit sa surface (gdl_mur_rideau.prendre_lien) : déplacer, étirer, onduler, tourner, face d'un volume ; un seul Ctrl+Z ramène
mur et surface, un seul Ctrl+Maj+Z les refait ; cases réglées à la main ; formes refusées ; copies ; murs d'avant.

    python3 -B tools/test_mur_rideau_suit.py       (20 s, Mac avec Rhino 9, qui n'est pas ouvert ; rend 2 si rien n'a pu être essayé)
Le détail et ce qui n'est pas essayé : tools/hors_rhino/mur_rideau_suit.py."""
from __future__ import print_function
import io
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino      # noqa: E402

if hors_rhino.manque():
    print("NON ESSAYÉ, il manque : %s" % hors_rhino.manque())
    sys.exit(2)
with tempfile.TemporaryDirectory() as d:
    sortie = os.path.join(d, "suit.json")
    r = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "mur_rideau_suit.py"), hors_rhino.RACINE, "-", sortie, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(sortie):
        print(r.stdout.decode("utf-8", "replace")[-3000:])
        sys.exit("Le banc s'est arrêté avant la fin.")
    with io.open(sortie, encoding="utf-8") as f:
        res = json.load(f)
for t in res["fautes"]:
    print("FAUTE " + t)
print("Le mur-rideau suit sa surface : %d contrôles, %d faute(s)" % (len(res["faits"]), len(res["fautes"])))
sys.exit(1 if res["fautes"] or len(res["faits"]) < 80 else 0)
