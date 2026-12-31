# -*- coding: utf-8 -*-
"""Le tour : calcul des pièces, puis blocs et outils qui les emploient avec le vrai RhinoCommon.

    python3 -B tools/test_tour.py             tout (30 s ; rend 2 si Rhino 9 manque : la pose n'est pas essayée)
    python3 -B tools/test_tour.py --calcul    le calcul seul (5 s)

Chaque contrôle est d'abord essayé sur une pièce faussée exprès, qu'il doit refuser : sinon il ne contrôlerait rien."""
from __future__ import print_function, division
import os
import random
import subprocess
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(ICI, "..", "rhino"), ICI]
import tour_plan as T

fautes, faits = [], [0]


def dit(ok, quoi):
    faits[0] += 1
    if not ok:
        fautes.append(quoi)
        print("  FAUTE   " + quoi)


def mailles(elements, hauteur=None, finesse="intermediaire"):
    p = T.piece(elements, hauteur, finesse)
    return p, T.mailler(p, finesse)


def defaut(M):
    """Ce qui cloche dans des morceaux [(sommets, faces)], ou "" : ouvert, retourné, face écrasée."""
    for S, F in M:
        if T.aretes_libres(F):
            return "ouvert"
        if T.volume(S, F) <= 0:
            return "retourné"
        if any(len(set(f)) != len(f) for f in F):
            return "face écrasée"
    return "" if M else "vide"


def deforme(avant, apres):
    """Éléments qui ne devraient pas changer de hauteur (tout sauf fûts, poires, fuseaux) et qui en ont changé."""
    return [e["t"] for e, f in zip(avant, apres) if e["t"] not in T.SOUPLES and abs(e["h"] - f["h"]) > 1e-9]


print("== Les contrôles savent refuser")
p, M = mailles(T.modele("poire"))
S, F = M[0]
dit(defaut([(S, F[1:])]) == "ouvert", "une face retirée n'est pas vue")
dit(defaut([(S, [tuple(reversed(f)) for f in F])]) == "retourné", "une pièce retournée n'est pas vue")
es = T.etager(T.modele("poire"))[0]
dit(len(deforme(es, [dict(e, h=e["h"] * 1.2) for e in es])) > 5, "des dés étirés ne sont pas vus")
dit(T.se_croise([(0, 0), (1, 1), (1, 0), (0, 1)]), "un profil croisé n'est pas vu")

print("== Modèles")
for cle, nom, _e in T.MODELES:
    es = T.etager(T.modele(cle))[0]
    for finesse in ("silhouette", "intermediaire", "complet"):
        p, M = mailles(T.modele(cle), None, finesse)
        dit(not defaut(M), "%s, %s : %s" % (nom, finesse, defaut(M)))
    dit(not T.se_croise(p.contour), nom + " : le profil se croise")
    if cle in ("chapelet", "corniche"):
        continue
    H = p.hauteur
    for k in (0.92, 1.15, 1.6):
        q, M = mailles(T.modele(cle), H * k)
        dit(abs(q.hauteur - H * k) < 1e-9 and not deforme(es, q.elements) and not defaut(M) and q.message,
            "%s à %.2f m : %s" % (nom, H * k, deforme(es, q.elements) or defaut(M)))

print("== Pièces au hasard")
hasard = random.Random(54)
for n in range(120):
    es = []
    for _i in range(hasard.randint(1, 9)):
        t = hasard.choice([t for t in T.ORDRE if t not in T.FERMANTS])
        d = hasard.uniform(.02, .09)
        e = T.element(t, hasard.uniform(.005, .2), d, d * hasard.uniform(.35, 1.0), ret=hasard.randint(0, 1), n=hasard.randint(1, 3))
        if t in ("fut", "olive", "renfle", "poire") and hasard.random() < .5:
            e["decor"] = hasard.choice(["cannelures", "godrons", "torsade", "pans"])
        es.append(e)
    if hasard.random() < .3:
        es = T.symetrique(es)
    if hasard.random() < .4:
        es = T.bouts(es, hasard.choice(["carree", "ronde", "aucune"]), hasard.choice(["carree", "ronde", "aucune"]))
    try:
        q, M = mailles(es, hasard.choice([None, .3, .9, 1.2]))
        dit(not defaut(M), "pièce %d (%s) : %s" % (n, " ".join(e["t"] for e in es), defaut(M)))
    except Exception as ex:
        dit(False, "pièce %d (%s) : %r" % (n, " ".join(e["t"] for e in es), ex))

print("== Base, tête, symétrie, section")
r = T.bouts(T.modele("poire"), "ronde", "aucune")
dit(r[0]["t"] == "socle" and r[-1]["t"] != "de" and abs(r[0]["h"] - .16) < 1e-9, "base ronde, sans tête")
r = T.symetrique(T.modele("poire")[:6])
dit(len(r) == 11 and r[0]["t"] == r[-1]["t"] == "de", "symétrie autour de la poire")
g = T.grossir(T.modele("poire"), 2.0)
dit(abs(T.piece(g).large - .10) < 1e-9 and abs(T.piece(g).hauteur - T.piece(T.modele("poire")).hauteur) < 1e-9, "section doublée, hauteur gardée")

print("== Profil dessiné")
for pts, attendu in (([(.02, 0), (.03, .1), (.015, .5), (.02, .8)], None), ([(.02, .8), (.03, .4), (.02, 0)], None), ([(-.01, 0), (.03, .5)], "axe"),
                     ([(.02, 0), (.03, .5), (.01, .2)], "plus haut"), ([(.02, 0), (.03, .002)], "monter"),
                     ([(.01, 0), (.05, .3), (.05, .2), (.01, .35), (.02, .6)], "croise")):
    lu, refus = T.lire_profil(pts)
    dit((refus is None) if attendu is None else bool(refus and attendu in refus), "profil %s : %s" % (pts, refus))
    if lu:
        M = T.mailler(T.depuis_profil(lu, 0.9))
        dit(not defaut(M) and abs(max(s[2] for s in M[0][0]) - .9) < 1e-9, "pièce d'après un profil dessiné")

print("%d contrôles, %d faute(s)" % (faits[0], len(fautes)))
if fautes:
    sys.exit(1)
if "--calcul" in sys.argv:
    sys.exit(0)
import hors_rhino  # noqa: E402
if hors_rhino.manque():
    print("Pose non essayée : il manque %s." % hors_rhino.manque())
    sys.exit(2)
hors_rhino.construire()
essais = [subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "tour.py"), os.path.dirname(ICI), u],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for u in ("cm", "m")]
mal = 0
for e in essais:
    t = e.communicate()[0].decode("utf-8", "replace")
    print(t if "-v" in sys.argv or "Bilan : 0 " not in t else "\n".join(l for l in t.splitlines() if not l.startswith("  ok")))
    mal += "Bilan : 0 " not in t
sys.exit(1 if mal else 0)
