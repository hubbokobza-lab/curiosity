#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cuisine contre un mur qui suit sa courbe : la règle (rhino/cuisine_suivi.py), puis la pose et l'annulation avec le vrai RhinoCommon.

    python3 -B tools/test_cuisine_suivi.py [--calcul]        (30 s ; --calcul : sans RhinoCommon)

Rend 2 si la pose n'a pas pu être essayée."""
from __future__ import print_function
import copy
import json
import math
import os
import random
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(ICI), "rhino"), ICI]
import gdl_cuisine_plan as C
import cuisine_suivi as S

fautes, essais = [], [0]


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)
        print("NON " + texte)


noms = lambda t: [m["type"] for m in t if S.choisi(m)]
long_ = lambda t: sum(float(m["l"]) for m in t)
centre = lambda t, type_: (lambda i: long_(t[:i]) + float(t[i]["l"]) / 2)([m["type"] for m in t].index(type_))


def juste(d, pts, titre, angle=1.0):
    """Chaque mur est rempli exactement, sans vide de 30 cm ni meuble hors mesure."""
    for i, (t, (a, b)) in enumerate(zip(d["troncons"], C.libre(pts, .6, angle))):
        verifie(abs(long_(t) - (b - a)) < 0.006, u"%s, mur %d : %.3f m de meubles pour %.3f" % (titre, i + 1, long_(t), b - a))
        for m in t:
            bas = m["type"] == "bas" and not S.choisi(m)
            verifie(m["l"] < .3 if m["type"] == "fileuse" else not bas or .3 - 1e-6 <= m["l"] <= .75 + 1e-6, u"%s : %s de %.3f m" % (titre, m["type"], m["l"]))
    n = len(d["troncons"])
    verifie(len(d["coins"]) == len(C.coins_du_trace(pts, .6, angle)) and n == len(pts) - 1, titre + u" : murs et coins")
    # la composition commune (constrain) n'y touche plus
    e = C.accorder(d, pts, .6, angle)
    verifie(json.dumps(e["troncons"]) == json.dumps(d["troncons"]), titre + u" : la composition retouche le résultat")


# mur droit : allongé, raccourci, rendu
droit = lambda l, x=0.0: [(x, 0.0), (x + l, 0.0)]
D = C.disposition_par_defaut(droit(4.8))
t0 = D["troncons"][0]
for l in (4.8, 4.83, 4.95, 5.4, 6.0, 7.2, 9.6, 14.0, 4.5, 4.0, 3.3, 2.4):
    d, dep = S.suivre(None, D, droit(4.8), droit(l), .6, 1.0)
    juste(d, droit(l), u"mur de %g" % l)
    verifie(noms(d["troncons"][0]) == noms(t0), u"mur de %g : %s" % (l, noms(d["troncons"][0])))
    r, _x = S.suivre(json.loads(json.dumps(dep)), d, droit(l), droit(4.8), .6, 1.0)
    verifie(r["troncons"] == D["troncons"], u"mur de %g puis de 4,80 : la cuisine d'avant n'est pas revenue" % l)
    if l > 4.8:
        for t in ("evier", "plaques"):
            a, b = centre(t0, t) / 4.8, centre(d["troncons"][0], t) / l
            verifie(abs(a - b) * l < 0.75, u"mur de %g : %s à %.2f du mur au lieu de %.2f" % (l, t, b, a))
try:
    S.suivre(None, D, droit(4.8), droit(2.1), .6, 1.0)
    verifie(False, u"mur de 2,10 m accepté pour 2,40 m d'appareils")
except S.Refus as ex:
    verifie(u"240" in u"%s" % ex and u"210" in u"%s" % ex, u"refus peu clair : %s" % ex)

# ce que l'utilisateur a choisi reste, avec tous ses réglages ; ce qui se touche reste collé
B = [C.module("bas"), C.module("bas", .6, 0, decoupe="tiroirs"), C.module("bas"), C.module("evier", .8, 1, src_plan="gdl:X"), C.module("lave_vaisselle", .6, 1),
     C.module("bas", .6, 0, haut="aucun"), C.module("bas", .6, 0, src="bloc:Meuble"), C.module("bas"), C.module("plaques", .9, 1), C.module("bas")]
L = long_(B)
D2 = dict(D, troncons=[B])
for l in (L - 1.8, L - .7, L + .5, L + 1.3, L + 4):
    d, _dep = S.suivre(None, D2, droit(L), droit(l), .6, 1.0)
    t = d["troncons"][0]
    verifie([m for m in t if S.choisi(m)] == [m for m in B if S.choisi(m)], u"choix perdus ou modifiés à %.2f m" % l)
    i = [m["type"] for m in t].index("evier")
    verifie([m["type"] for m in t[i:i + 4]] == ["evier", "lave_vaisselle", "bas", "bas"] and t[i + 2].get("haut") == "aucun", u"modules collés, séparés à %.2f m" % l)
    juste(d, droit(l), u"choix à %.2f m" % l)

# angle, U : chaque mur pour lui ; le meuble d'angle disparaît quand l'angle s'ouvre, et revient
Lpts = [(0, 0), (3.6, 0), (3.6, -2.4)]
DL = C.disposition_par_defaut(Lpts)
ouvert = [(0, 0), (3.6, 0), (5.0, -2.4)]
d, dep = S.suivre(None, DL, Lpts, ouvert, .6, 1.0)
verifie(DL["coins"][0]["type"] == "angle" and d["coins"][0]["type"] == "vide", u"angle ouvert : %s" % d["coins"])
d, dep = S.suivre(dep, d, ouvert, Lpts, .6, 1.0)
verifie(d["coins"] == DL["coins"] and d["troncons"] == DL["troncons"], u"angle refermé : la cuisine d'avant n'est pas revenue")
plat = [(0, 0), (3.6, 0), (6.0, 1.0)]
d, dep = S.suivre(None, C.disposition_par_defaut(plat), plat, Lpts, .6, 1.0)
verifie(d["coins"][0]["type"] == "angle", u"angle devenu droit : pas de meuble d'angle")

# un mur de plus, un mur de moins
for titre, avant, apres in ((u"mur ajouté au bout", droit(4.8), [(0, 0), (4.8, 0), (4.8, -2.4)]), (u"mur ajouté devant", droit(4.8), [(0, -2.4), (0, 0), (4.8, 0)]),
                            (u"mur plié", droit(6), [(0, 0), (3, 0), (5.8, -1)]), (u"mur retiré", Lpts, droit(5.4)), (u"U", Lpts, Lpts + [(1.2, -2.4)])):
    D3 = C.disposition_par_defaut(avant)
    tous = sorted(n for t in D3["troncons"] for n in noms(t))
    try:
        d, dep = S.suivre(None, D3, avant, apres, .6, 1.0)
    except S.Refus as ex:
        verifie(False, u"%s : %s" % (titre, ex))
        continue
    juste(d, apres, titre)
    verifie(sorted(n for t in d["troncons"] for n in noms(t)) == tous, titre + u" : un appareil manque")
    r, _x = S.suivre(json.loads(json.dumps(dep)), d, apres, avant, .6, 1.0)
    verifie(r["troncons"] == D3["troncons"] and r["coins"] == D3["coins"], titre + u", puis annulé : la cuisine d'avant n'est pas revenue")
d, _dep = S.suivre(None, D, droit(4.8), [(0, -2.4), (0, 0), (4.8, 0)], .6, 1.0)
verifie("evier" in noms(d["troncons"][1]), u"mur ajouté devant : l'évier a changé de mur")

# au hasard : on tire des points l'un après l'autre ; jamais d'appareil perdu, et le retour rend la cuisine de départ
random.seed(4)
refus = 0
for essai in range(400):
    a = 1.0 if essai % 2 else C.Transition(1.0, .05, .02)
    pts = [(0.0, 0.0), (random.uniform(3, 6), 0.0)]
    if random.random() < .6:
        pts.append((pts[-1][0] + random.uniform(-.5, .5), -random.uniform(2, 4)))
    if len(pts) > 2 and random.random() < .5:
        pts.append((pts[-1][0] - random.uniform(2, 4), pts[-1][1] + random.uniform(-.5, .5)))
    D4 = C.disposition_par_defaut(pts, .6, a)
    d, dep, p = D4, None, pts
    for _pas in range(5):
        q = [(x + random.uniform(-1, 1), y + random.uniform(-1, 1)) if random.random() < .5 else (x, y) for x, y in p]
        if random.random() < .15:
            q.append((q[-1][0] - 1.5, q[-1][1] - 1.5))
        elif random.random() < .1 and len(q) > 2:
            q = q[:-1]
        try:
            d2, dep2 = S.suivre(dep, d, p, q, .6, a)
        except S.Refus:
            refus += 1
            continue
        d, dep, p = json.loads(json.dumps(d2)), json.loads(json.dumps(dep2)), q
        juste(d, p, u"tirage %d" % essai, a)
        verifie(sorted(n for t in d["troncons"] for n in noms(t)) == sorted(n for t in D4["troncons"] for n in noms(t)), u"tirage %d : un appareil manque" % essai)
print(u"Règle : %d contrôles, %d faute(s), %d refus dans les tirages." % (essais[0], len(fautes), refus))
if "--calcul" in sys.argv:
    sys.exit(1 if fautes else 0)
import hors_rhino
if hors_rhino.manque():
    print("NON VÉRIFIÉ : la pose. " + hors_rhino.manque())
    sys.exit(1 if fautes else 2)
r = subprocess.call([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "cuisine_suivi.py"), os.path.dirname(ICI), "-", "-"])
sys.exit(1 if fautes or r else 0)
