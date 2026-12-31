# -*- coding: utf-8 -*-
"""Ferronnerie du garde-corps : fers fermés, volutes tenues, vides mesurés, règles ; puis pose avec le vrai RhinoCommon.

    python3 -B tools/test_ferronnerie.py [--calcul]        (1 min ; rend 2 si Rhino 9 manque : la pose n'est pas essayée)

Chaque contrôle est d'abord essayé sur un cas faux, qu'il doit voir. Les vides sont recomptés par une autre méthode : une grille de points."""
from __future__ import print_function, division
import math
import os
import random
import subprocess
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(ICI, "..", "rhino"), ICI]
import ferronnerie_edit as E
import ferronnerie_plan as F
import garde_corps_normes as N
import tour_plan as T

fautes, faits = [], [0]


def dit(ok, quoi):
    faits[0] += 1
    if not ok:
        fautes.append(quoi)
        print("  FAUTE   " + quoi)


def grille(t, pas=0.006):
    """Le plus grand vide, compté bêtement : le meilleur point d'une grille. Toujours un peu en dessous du vrai."""
    S, m = F._segments(t), 0.0
    for i in range(1, int(t.longueur / pas)):
        for j in range(1, int(t.hauteur / pas)):
            m = max(m, min(d for d, _s in F._distances(S, i * pas, j * pas)))
    return 2 * m


# ---- la mesure des vides
vide = F.Travee(1.0, 0.8)
dit(abs(F.plus_grand_vide(vide)[0] - 1.0) < 0.01, "contrôle : entre deux poteaux à 1 m, rien dedans, la sphère fait 1 m")
barreaux = F.travee(F.reglages("simple", hauteur=.86, pas=.15), 1.5)
dit(abs(F.plus_grand_vide(barreaux)[0] - .15 + .007) < .002 or abs(F.plus_grand_vide(barreaux)[0] - .136) < .009, "barreaux de 14 tous les 15 cm : %.4f" % F.plus_grand_vide(barreaux)[0])
for m in ("volutes_c", "coeurs", "losanges"):
    t = F.travee(F.reglages(m, hauteur=.86), .5)
    a, b = F.plus_grand_vide(t)[0], grille(t)
    dit(b - 1e-3 <= a <= b + .010, "%s : deux façons de mesurer, %.4f et %.4f" % (m, a, b))
v = dict(E.depart("simple"), fer_pas=.20)
q = E.mesure(v, .9, .08, [1.47], (0, 0))
b = N.bilan(N.Mesures(1.0, main_courante=(.012, .04), panneau=(.08, .98), motif=q))
dit(any("dans le motif" in f for f in b["fautes"]), "un pas de 20 cm est signalé : %s" % b["fautes"])
b = N.bilan(N.Mesures(1.0, main_courante=(.012, .04), panneau=(.08, .98)))
dit(not b["fautes"], "sans motif, rien ne change dans la règle")
haut = {"vides": [(.10, .3, .11), (.15, .9, .18)], "traverses": [], "grimpe": False}
dit(not N.bilan(N.Mesures(1.0, main_courante=(.012, .04), panneau=(.08, .98), motif=haut))["fautes"], "15 cm au-dessus de 0,80 m : admis")
appui = {"vides": [(.105, .5, .11)], "traverses": [.30], "grimpe": False}
dit(abs(N.exigence(N.Mesures(1.0, main_courante=(.012, .04), panneau=(.08, .98), motif=appui))[0] - 1.30) < 1e-9, "une traverse à 30 cm où le pied passe demande 1,30 m")

# ---- les modèles
g = random.Random(3)
for c, nom in E.NOMS[:-1]:
    for L in (1.47, .83, g.uniform(.3, 2.4)):
        v = E.depart(c)
        r = E.reglages(v, .9)
        t = F.travee(r, L)
        M = F.mailler(t, "intermediaire")
        dit(all(T.aretes_libres(f) == 0 and T.volume(s, f) > 0 for s, f in M), "%s, %.2f m : fers fermés" % (nom, L))
        X = [p[0] for s, _f in M for p in s]
        dit(min(X) > -.02 and max(X) < L + .02, "%s, %.2f m : rien ne dépasse des poteaux (%.3f, %.3f)" % (nom, L, min(X), max(X) - L))
        Z = [p[2] for s, _f in M for p in s]
        dit(min(Z) > -1e-6 and max(Z) < .9 + 1e-6, "%s, %.2f m : rien au-dessus ni au-dessous (%.4f, %.4f)" % (nom, L, min(Z), max(Z)))
        dit(sum(len(f) for _s, f in M) < 9000 * L, "%s : %d faces" % (nom, sum(len(f) for _s, f in M)))
    p = E.pas_admis(v, .9, .08, [1.47, 1.17], (0, 0))
    dit(all(d < lim for d, _z, lim in E.vides(E.reglages(dict(v, fer_pas=p), .9), [1.47, 1.17], .08)), "%s : conforme à %.3f" % (nom, p))
# volutes : la forme ne s'écrase pas quand la travée change
for m, q in (("volutes_c", F.VC), ("volutes_s", F.VS)):
    r0 = F.volute(*q)
    a0 = max(x for x, _z in r0) - min(x for x, _z in r0)
    for L in [.10 + .02 * i for i in range(12)]:
        f = [x for x in F.MOTIFS[m][1](L, .2, F.reglages("volutes_c"))[0] if len(x["p"]) > 40][0]["p"]
        a = (max(x for x, _z in f) - min(x for x, _z in f)) / (max(z for _x, z in f) - min(z for _x, z in f))
        dit(1 / (1 + F.DEFORME) - .01 < a / a0 < 1 + F.DEFORME + .01, "%s de %.2f m : proportions changées de %.0f %%" % (m, L, 100 * (a / a0 - 1)))

# ---- rythmes, rives, courbes de l'utilisateur
for ry, _l in F.RYTHMES:
    t = F.travee(E.reglages(dict(E.depart("lyres"), fer_rythme=ry), .9), 1.47)
    dit(all(T.aretes_libres(f) == 0 for _s, f in F.mailler(t, "silhouette")), "rythme %s : fers fermés" % ry)
    dit((t.modules["milieu"][0] == 1) == (ry == "centre"), "rythme %s : %s module(s)" % (ry, t.modules["milieu"]))
droits = lambda t: len([f for f in t.fers if len(f["p"]) == 2 and abs(f["p"][0][0] - f["p"][1][0]) < 1e-9 and f["w"] > .012])
c = {"l": .2, "h": .8, "p": [[[.02, 0], [.18, .8]]]}
v = dict(E.depart("libre"), fer_courbes=c, fer_pas=.2)
n = [droits(F.travee(E.reglages(dict(v, fer_rythme=ry), .9), 1.47)) for ry in ("repete", "intercale")]
dit(n[0] == 0 and n[1] == F.travee(E.reglages(v, .9), 1.47).modules["milieu"][0] - 1, "un barreau entre deux modules : %s" % n)
dit(abs(E.pas_libre(c, v, .9) - .2 * .88 / .8) < .002, "mes courbes gardent leurs proportions : %.3f" % E.pas_libre(c, v, .9))
t = F.travee(E.reglages(E.depart("simple"), .9, 1), 1.0)
dit(droits(t) == droits(F.travee(E.reglages(E.depart("simple"), .9, 0), 1.0)) + 2, "sans poteau, un fer à chaque bout")
t = F.subdiviser(F.travee(E.reglages(E.depart("coeurs"), .9), 1.47))
dit(max(abs(a[0] - b[0]) for f in t.fers for a, b in zip(f["p"], f["p"][1:])) < .031, "à cintrer : aucun morceau de plus de 3 cm")

code = 0
if "--calcul" not in sys.argv:
    import hors_rhino
    if hors_rhino.manque():
        print("Pose non essayée : il manque %s." % hors_rhino.manque())
        code = 2
    else:
        hors_rhino.construire()
        essais = [(u, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "ferronnerie.py"), os.path.dirname(ICI), u],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)) for u in ("cm", "m")]
        for u, p in essais:
            s = p.communicate()[0].decode("utf-8", "replace")
            if "-v" in sys.argv:
                print(s)
            dit(s.strip().endswith("\n0 faute(s)"), "pose en %s :\n%s" % (u, "\n".join(l for l in s.splitlines() if not l.startswith("  ok"))))
print("%d contrôles, %d faute(s)." % (faits[0], len(fautes)))
sys.exit(1 if fautes else code)
