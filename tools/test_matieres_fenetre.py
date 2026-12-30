# -*- coding: utf-8 -*-
"""Matières de l'outil Fenêtre : chaque pièce prend la matière de son réglage, le vitrage est un volume fermé, transparent, sur son calque.

    python3 -B tools/test_matieres_fenetre.py      (bibliothèque FRA-SUI dans hsf/ ; Rhino 9 pour la construction)

Ne dit rien du rendu : il se regarde dans Rhino."""
from __future__ import division, print_function
import io
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)
sys.path[:0] = [ROOT, os.path.join(ROOT, "rhino"), ICI]
import gdl_menuiserie_plan as M
import hors_rhino

FORMES = [dict(forme="rect", l=1.2, vantaux=1), dict(forme="rect", l=1.6, h=1.8, vantaux=2, imposte=1, meneau=1),
          dict(forme="anse", l=1.6, h=1.6, petit=1.0, vantaux=2), dict(forme="trapeze", l=1.6, h=1.6, petit=1.2, vantaux=2), dict(forme="rect", appui=0)]


def main():
    fautes = []
    manque = hors_rhino.manque() or (None if any("FRA-SUI" in d for d in (os.listdir(os.path.join(ROOT, "hsf")) if os.path.isdir(os.path.join(ROOT, "hsf")) else []))
                                     else u"bibliothèque FRA-SUI")
    ancien = M.normaliser({"forme": "rect", "l": 1.2})
    if (ancien["mat_cadre"], ancien["mat_vitrage"], ancien["mat_appui"]) != tuple(M.MATIERES[c][0][0] for c in ("mat_cadre", "mat_vitrage", "mat_appui")):
        fautes.append(u"une fenêtre sans matière enregistrée ne prend pas la première de chaque liste")
    if M.normaliser({"mat_cadre": "inconnu"})["mat_cadre"] != M.DEFAUTS["mat_cadre"]:
        fautes.append(u"matière inconnue acceptée")
    if manque:
        print("Matières de la fenêtre : construction non vérifiée, introuvable sur ce poste : " + manque)
        return False if fautes else None
    # chaque matière au moins une fois, sur des formes différentes
    entrees = [dict(FORMES[i % len(FORMES)], mat_cadre=M.CADRES[i % len(M.CADRES)][0], mat_vitrage=M.VITRAGES[(i + i // 5) % len(M.VITRAGES)][0],
                    mat_appui=M.APPUIS[(i + 3) % len(M.APPUIS)][0]) for i in range(10)]
    d = tempfile.mkdtemp()
    e, s = os.path.join(d, "e.json"), os.path.join(d, "s.json")
    with io.open(e, "w", encoding="utf-8") as f:
        f.write(u"" + json.dumps(entrees))
    p = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "matieres_fenetre.py"), ROOT, e, s, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(s) or not os.path.getsize(s):
        raise RuntimeError(p.stdout.decode("utf-8", "replace")[-1500:])
    with io.open(s, encoding="utf-8") as f:
        vu = json.loads(f.read())
    with io.open(os.path.join(ROOT, "rhino", "gdl_matieres.py"), encoding="utf-8") as f:      # couleurs, sans importer Rhino
        source = f.read()
    couleur = lambda nom: [int(c) for c in source.split("\n%s = (" % nom)[1].split(")")[0].split(",")]
    for reg, pieces in zip(entrees, vu):
        r, dit = M.normaliser(reg), []
        rgb = dict((c, couleur(dict((q[0], q[2]) for q in M.MATIERES[c])[r[c]])) for c in M.MATIERES)
        verre = [q for q in pieces if q[0] == rgb["mat_vitrage"]]
        if len(verre) != r["vantaux"] + r["imposte"]:
            dit.append(u"%d vitrages" % len(verre))
        if any(q[3] != "Curiosity vitrage" or not q[4] or (q[2] > 0.5 and r["mat_vitrage"] != "miroir") for q in verre):
            dit.append(u"vitrage ouvert, opaque ou hors de son calque")
        if not any(q[0] == rgb["mat_cadre"] for q in pieces):
            dit.append(u"cadre sans sa matière")
        if r["mat_appui"] != r["mat_cadre"] and r["mat_appui"] != "metal" and any(q[0] == rgb["mat_appui"] for q in pieces) != bool(r["appui"]):
            dit.append(u"appui sans sa matière")
        if any(not q[1] for q in pieces):
            dit.append(u"pièce sans matériau : %s" % sorted(set(str(q[0]) for q in pieces if not q[1])))
        if any(q[3] == "Curiosity vitrage" for q in pieces if q not in verre):
            dit.append(u"une autre pièce est sur le calque du vitrage")
        fautes += [u"%s %s : %s" % (r["forme"], reg, x) for x in dit]
    for x in fautes:
        print(u"NON " + x)
    print("Matières de la fenêtre : %d fenêtres, %d faute(s)." % (len(entrees), len(fautes)))
    return not fautes


if __name__ == "__main__":
    fait = main()
    sys.exit(2 if fait is None else 0 if fait else 1)      # 2 : rien n'a été vérifié
