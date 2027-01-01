# -*- coding: utf-8 -*-
"""Panneau en bloc du mur-rideau : il remplit sa case sans en dépasser, même quand elle est courbe ou de travers, et garde ses couleurs.

    python3 -B tools/test_mur_rideau_bloc.py       (10 s, Mac avec Rhino 9, qui n'est pas ouvert ; rend 2 si rien n'a pu être essayé)"""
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
    sortie = os.path.join(d, "bloc.json")
    r = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "mur_rideau_bloc.py"), hors_rhino.RACINE, sortie, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(sortie):
        print(r.stdout.decode("utf-8", "replace")[-3000:])
        sys.exit("Le banc s'est arrêté avant la fin.")
    with io.open(sortie, encoding="utf-8") as f:
        res = json.load(f)
fautes = [res["echec"]] if "echec" in res else []
vus = 0


def controle(ok, texte):
    global vus
    vus += 1
    if not ok:
        fautes.append(texte)


def coin(p, V):
    """Point du vitrage au coin de sa case : extrême dans les deux sens."""
    return all(min(abs(p[a] - m(q[a] for q in V)) for m in (min, max)) < 0.004 for a in (0, 1))


for nom in ("onde", "maillage", "facettes", "trapeze", "plan"):
    x = res.get(nom) or {"panneaux": {}, "genres": {}, "couleurs": []}
    verre = (res.get(nom + " verre") or {"panneaux": {}})["panneaux"]
    controle(len(x["panneaux"]) >= 18 and sorted(x["panneaux"]) == sorted(verre), "%s : %d panneaux, %d vitrages" % (nom, len(x["panneaux"]), len(verre)))
    for role, L in x["panneaux"].items():
        V = verre.get(role) or L
        loin = lambda p, Q: min(sum((a - b) ** 2 for a, b in zip(p[3:], q[3:])) ** 0.5 for q in Q)
        controle(max(loin(p, L) for p in V if coin(p, V)) < 0.045, "%s, %s : un coin de la case est vide (%.0f mm)" % (nom, role, 1000 * max(loin(p, L) for p in V if coin(p, V))))
        for a, n in ((0, 6.0), (1, 3.0)):
            d = max(min(p[a] for p in V) - min(p[a] for p in L), max(p[a] for p in L) - max(p[a] for p in V)) * n
            controle(d < 0.03, "%s, %s : il dépasse de sa case de %.0f mm" % (nom, role, 1000 * d))
    controle([10, 200, 30] in x["couleurs"] or nom in ("plan", "maillage"), nom + " : la couleur de calque est perdue")
    controle([200, 10, 20] in x["couleurs"], nom + " : la couleur d'objet est perdue")
loin = max([p[2] for L in res.get("onde", {}).get("panneaux", {}).values() for p in L] or [9])
controle(loin < 0.065, "onde : un point du panneau à %.0f mm de la surface" % (1000 * loin))
# 37 mm pour le même panneau en volume : 20 mm d.épaisseur, mesurés de biais
loin = max([p[2] for L in res.get("maillage", {}).get("panneaux", {}).values() for p in L] or [9])
controle(loin < 0.042, "maillage : un bord du panneau à %.0f mm de la surface" % (1000 * loin))
controle(list(res.get("plan", {}).get("genres", {})) == ["InstanceReferenceGeometry"], "mur plan à cases droites : les panneaux restent des blocs, légers")
controle(list(res.get("proportions", {}).get("genres", {})) == ["InstanceReferenceGeometry"], "proportions gardées : le bloc n'est pas déformé")
for t in fautes[:12]:
    print("FAUTE " + t)
print("Panneaux en bloc : %d contrôles, %d faute(s)" % (vus, len(fautes)))
sys.exit(1 if fautes else 0)
