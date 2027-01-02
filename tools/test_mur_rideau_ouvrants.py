# -*- coding: utf-8 -*-
"""Étoiles des suites de tailles et ouvrants du mur-rideau : lecture, répétition, rythmes, décalages, calcul de l'ouvrant (sans Rhino), puis pose
avec le vrai RhinoCommon.

    python3 -B tools/test_mur_rideau_ouvrants.py [--calcul] [-v]      (30 s, Mac avec Rhino 9, qui n'est pas ouvert ; rend 2 si la pose n'est pas essayée)
Le détail de la pose : tools/hors_rhino/mur_rideau_ouvrants.py."""
from __future__ import print_function
import io
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(os.path.dirname(ICI), "rhino")]
import mur_rideau_ouvrant as MO      # noqa: E402
import mur_rideau_trame as MT        # noqa: E402

vus, fautes = 0, []


def vrai(ok, quoi):
    global vus
    vus += 1
    if not ok:
        fautes.append(quoi)


def lecture():
    for texte, attendu in (("10, 50*, 10", [(10, 0), (50, 1), (10, 0)]), ("10, 50 *, 10", [(10, 0), (50, 1), (10, 0)]), ("10 50* 10", [(10, 0), (50, 1), (10, 0)]),
                           ("10;50*;10", [(10, 0), (50, 1), (10, 0)]), ("1,2*; 0,6", [(1.2, 1), (.6, 0)]), ("1,5*", [(1.5, 1)]), ("1.5 *", [(1.5, 1)]), ("50**", [(50, 1)]),
                           ("10*,50", [(10, 1), (50, 0)]), ("*", []), ("", []), (None, []), (120, [(120, 0)]), ("* 50", [(50, 0)])):
        vrai(MT.lire(texte) == [(float(v), bool(e)) for v, e in attendu], "lecture de %r : %r" % (texte, MT.lire(texte)))
    for texte in ("10, 50, 10", "1,5", "1,2; 0,6", "120 60", "1.5, 2"):
        vrai(MT.etoiles(texte) == [] and MT.tailles(texte) == [v for v, _e in MT.lire(texte)], "sans étoile : %r" % texte)
        vrai(MT.tailles(texte + "*") == MT.tailles(texte), "l'étoile ne change pas les nombres de %r : %r" % (texte, MT.tailles(texte + "*")))
    vrai(MT.convertir("10, 50*, 10", 10) == "100, 500*, 100" and MT.convertir("1,5*", 100) == "150*" and MT.convertir("x", 2) == "x", "changement d'unité")


def suites():
    e = MT.etoiles_de({"largeurs": "10, 50*, 10"}, "largeurs", "u")
    vrai([q for q in range(9) if MT.etoilee(e, q)] == [1, 4, 7], "la suite se répète avec ses étoiles")
    vrai(not MT.etoilee([], 0), "sans étoile, rien ne s'ouvre")
    o = {"largeurs": "10, 50*", "rythme_u": MT.PROPORTIONS}
    for p, attendu in (("1, 2, 1", [False, True]), ("1, 2*, 1", [False, True, False]), ("1,5*; 2", [True, False]), ("1 2 *", [False, True])):
        vrai(MT.etoiles_de(dict(o, proportions_u=p), "largeurs", "u") == attendu, "proportions %r" % p)
    # rangée décalée d'une demi-travée : le premier morceau est la fin de la travée d'avant
    L = [.5, 1.5, 2.5]
    vrai([MT.travee_de(L, a, b) for a, b in ((0, .5), (.5, 1.5), (1.5, 2.5), (2.5, 3))] == [-1, 0, 1, 2], "travées d'une rangée décalée")
    vrai(MT.etoilee([False, True], -1), "le morceau d'avant prend la taille précédente de la suite")


def ouvrant():
    P = [(0, 0), (1, 0), (1, 2), (0, 2)]
    for genre, _t in MO.TYPES:
        t = MO.tracer(P, .03, genre, MO.CHASSIS, (-.03, .02))
        vrai(abs(t["ext"][0][0] - .03 - t["jeu"]) < 1e-9 and MO.JEU <= t["jeu"] <= MO.JEU_MAXI, genre + " : jeu")
        vrai((t["axe"] is None) == (genre == MO.FIXE) == (t["poignee"] is None), genre + " : axe et poignée")
        if t["axe"]:
            # à tout angle jusqu'à 90 degrés, aucun coin ne sort de l'ouverture dans l'épaisseur des cadres
            for a in range(0, 91, 3):
                for x, y in t["ext"]:
                    for z in (-.03, .02):
                        q = MO.tourner((x, y, z), t["axe"], a)
                        dedans = .03 - 1e-9 <= q[0] <= .97 + 1e-9 and .03 - 1e-9 <= q[1] <= 1.97 + 1e-9
                        vrai(dedans or not -.03 - 1e-9 <= q[2] <= .02 + 1e-9, "%s à %d : il touche un cadre" % (genre, a))
            q = MO.tourner(tuple(t["ext"][0]) + (0,), t["axe"], 45), MO.tourner(tuple(t["ext"][2]) + (0,), t["axe"], 45)
            z = min(p[2] for p in q) if genre != MO.ITALIENNE else max(p[2] for p in q)
            vrai(z < -.2 if genre != MO.ITALIENNE else z > .2, genre + " : vers l'intérieur, ou l'extérieur pour l'italienne")
    vrai(MO.tracer([(0, 0), (.2, 0), (.2, 2), (0, 2)], .03, MO.GAUCHE, MO.CHASSIS, (-.03, .02)) == MO.PETITE, "trop petite")
    vrai("Aucun ouvrant" in MO.phrase(True, False, [], MO.GAUCHE, 0) and MO.phrase(False, False, [], MO.GAUCHE, 0) == "", "étoiles d'un seul côté : dit")
    vrai(MO.phrase(True, True, [None, MO.PETITE], MO.GAUCHE, 0).startswith("1 ouvrant, fermé ; 1 case étoilée sans ouvrant, trop petite"), "constat")


lecture()
suites()
ouvrant()
n, code = vus, 0
if "--calcul" not in sys.argv:
    import hors_rhino      # noqa: E402
    if hors_rhino.manque():
        print("POSE NON ESSAYÉE, il manque : %s" % hors_rhino.manque())
        code = 2
    else:
        with tempfile.TemporaryDirectory() as d:
            sortie = os.path.join(d, "ouvrants.json")
            r = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "mur_rideau_ouvrants.py"), hors_rhino.RACINE, sortie, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if not os.path.exists(sortie):
                print(r.stdout.decode("utf-8", "replace")[-3000:])
                sys.exit("Le banc s'est arrêté avant la fin.")
            with io.open(sortie, encoding="utf-8") as f:
                res = json.load(f)
        fautes += res["fautes"]
        n += len(res["faits"])
        vrai(len(res["faits"]) > 60, "pose : %d contrôles seulement" % len(res["faits"]))
        if "-v" in sys.argv:
            print("\n".join(res["faits"]))
for t in fautes:
    print("FAUTE " + t)
print("Ouvrants du mur-rideau : %d contrôles, %d faute(s)" % (n, len(fautes)))
sys.exit(1 if fautes else code)
