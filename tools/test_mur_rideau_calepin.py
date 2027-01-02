# -*- coding: utf-8 -*-
"""Calepinage du mur-rideau : calage sur les baies, recouvrement, coupe des cases et poids des grands murs ; calcul sans Rhino, puis pose avec le vrai
RhinoCommon.

    python3 -B tools/test_mur_rideau_calepin.py [--calcul] [-v]      (1 min, Mac avec Rhino 9, qui n'est pas ouvert ; rend 2 si la pose n'est pas essayée)
Le détail de la pose : tools/hors_rhino/mur_rideau_calepin.py. Le banc n'a pas de booléens de volumes : les blocs coupés s'y replient, leur coupe
se contrôle dans Rhino par tools/rhino_essai_blocs_coupes.py."""
from __future__ import print_function
import io
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from multiprocessing.pool import ThreadPool

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(os.path.dirname(ICI), "rhino")]
import mur_rideau_calepin as MC      # noqa: E402

vus, fautes = 0, []


def vrai(ok, quoi):
    global vus
    vus += 1
    if not ok:
        fautes.append(quoi)


def calage():
    C = MC.caler(0, 2000.0, [105.0], [], .05, 1)
    vrai(len(C["pos"]) == 20 and abs(C["pos"][1] - 2000 / 19.) < 1e-9, "2 m en rangs de 10,5 cm : 19 rangs de 10,53 cm")
    vrai("19 rangs de 10,53 cm au lieu de 10,5 (0,3 % au plus)" == MC.phrase(C, [105.0], 10.0, "rangs", .05), "phrase : " + MC.phrase(C, [105.0], 10.0, "rangs", .05))
    alea = random.Random(4)
    for n in range(400):
        hi = alea.uniform(2000, 12000)
        tailles = [alea.uniform(80, 400) for _q in range(alea.choice((1, 1, 2, 3)))]
        niv = [alea.uniform(0, hi) for _q in range(alea.randint(0, 9))]
        maxi = alea.choice((.01, .03, .08))
        C = MC.caler(0, hi, tailles, niv, maxi, 1)
        P = C["pos"]
        vrai(P[0] == 0 and P[-1] == hi and all(b > a for a, b in zip(P, P[1:])), "divisions croissantes, d'un bord à l'autre")
        vrai(all(min(abs(v - p) for p in P) < 1e-6 for v in C["cales"]), "un niveau calé est sur une division")
        libre = len(C["echelles"]) == 1
        vrai(libre or all(abs(f - 1) <= maxi + 1e-9 for _a, _b, _n, f in C["echelles"]), "limite de déformation tenue")
        for q, (a, b) in enumerate(zip(P, P[1:])):
            f = next(e[3] for e in C["echelles"] if e[0] - 1e-6 <= a and b <= e[1] + 1e-6)
            vrai(abs(b - a - tailles[q % len(tailles)] * f) < 1e-5, "la suite de tailles continue d'un niveau à l'autre")
    # rien de mieux n'existe : comparaison avec tous les choix de niveaux, sur de petits cas
    for n in range(150):
        hi, t = alea.uniform(1500, 4000), [alea.uniform(90, 300)]
        niv = MC.serrer([alea.uniform(50, hi - 50) for _q in range(5)], 1)
        C = MC.caler(0, hi, t, niv, .03, 1)
        mieux = 0
        for masque in range(1, 32):
            L = [0] + [v for q, v in enumerate(niv) if masque >> q & 1] + [hi]
            if all(min(abs((b - a) / (max(1, round((b - a) / t[0]) + d) * t[0]) - 1) for d in (-1, 0, 1) if round((b - a) / t[0]) + d >= 1) <= .03 for a, b in zip(L, L[1:])):
                mieux = max(mieux, len(L) - 2)
        vrai(len(C["cales"]) == mieux, "le plus de niveaux possible : %d au lieu de %d" % (len(C["cales"]), mieux))
    trou = [(3, 1), (3, 2), (4, 2), (4, 1)]
    vrai(MC.niveaux([[(0, 0), (9, 0), (9, 5), (0, 5)], trou], 1, .001, .1) == [0, 1, 2, 5], "niveaux d'une baie")


def recouvrement():
    alea = random.Random(7)
    for n in range(600):
        e, r, jeu = alea.uniform(3, 40), alea.uniform(5, 200), alea.choice((0, 1, 2))
        H = [alea.uniform(2.5, 9) * e for _q in range(8)] if n % 2 else [alea.uniform(2.5, 30) * e] * 8
        A = MC.incliner(H, r, e, jeu)
        if A is None:
            vrai(min(H) < 4 * (e + jeu), "refus sans raison : %r" % ((H, r, e, jeu),))
            continue
        y = 0.0
        pieces = []
        for h, a in zip(H, A):
            # quatre coins de la coupe : haut du dos en (y + h, 0), la pièce descend de h + r
            s, c, l = math.sin(a), math.cos(a), (h + (r if pieces else 0)) / math.cos(a)
            dos = (y + h, 0.0), (y + h - l * c, l * s)
            pieces.append((a, [dos[0], dos[1], (dos[1][0] + e * s, dos[1][1] + e * c), (dos[0][0] + e * s, dos[0][1] + e * c)]))
            y += h
        for (_a, P), (b, Q), voisins in [(pieces[q], pieces[s], s == q + 1) for s in range(8) for q in range(s)]:
            n_ = (math.sin(b), math.cos(b))             # normale du dos du dessus : tout le dessous doit rester derrière, là où les deux se font face
            bas = min(p[0] for p in Q)
            X, L = [], P
            for q in range(4):                          # coupe du dessous, limitée à la hauteur où le dessus existe
                u, v = L[q - 1], L[q]
                if (u[0] >= bas) != (v[0] >= bas):
                    f = (bas - u[0]) / (v[0] - u[0])
                    X.append((bas, u[1] + (v[1] - u[1]) * f))
                if v[0] >= bas:
                    X.append(v)
            if not X:
                continue
            d = max((p[0] - Q[0][0]) * n_[0] + (p[1] - Q[0][1]) * n_[1] for p in X)
            vrai(d <= -jeu + 1e-6, "deux rangs se traversent de %.3f : %r" % (d + jeu, (H, r, e, jeu)))
            if n % 2 == 0 and voisins:
                vrai(d > -jeu - 1e-6, "rangs égaux : chacun touche celui du dessous")
    vrai(MC.incliner([20.0], 10, 15.0) is None, "pièce trop épaisse : refus")


def coupe():
    alea = random.Random(2)
    for _n in range(80):
        B = [[(0, 0), (100, 0), (100, 60), (0, 60)]]
        for q in range(3):
            x, y = q * 33 + alea.randint(2, 12), alea.randint(2, 30)
            l, h = alea.randint(3, 15), alea.randint(3, 25)
            B.append([(x, y), (x, y + h), (x + l, y + h), (x + l, y)])
        # une fois sur deux, la case a un côté sur celui d'une baie
        t = B[alea.randint(1, 3)]
        x0, y0 = (t[2][0], t[0][1] - 4) if alea.random() < .5 else (alea.randint(0, 80), alea.randint(0, 45))
        L = MC.couper(x0, y0, x0 + 14, y0 + 9, B, 1e-6)
        voulu = sum(1 for i in range(140) for j in range(90) if MC._dedans(B, x0 + i / 10. + .05, y0 + j / 10. + .05)) / 100.
        trous = sum(MC.aire(b[::-1]) for b in B[1:] if x0 < b[0][0] and b[2][0] < x0 + 14 and y0 < b[0][1] and b[2][1] < y0 + 9)      # trou dans la pièce : ignoré
        vrai(abs(sum(MC.aire(p) for p in L) - voulu - trous) < 1e-6, "aire d'une case coupée : %r" % ((x0, y0, B),))
    vrai(MC.couper(0, 0, 4, 4, [[(0, 0), (9, 0), (9, 9), (0, 9)]], 1e-6) == [[(0, 0), (4, 0), (4, 4), (0, 4)]], "case entière")


calage()
recouvrement()
coupe()
code = 0
if "--calcul" not in sys.argv:
    import hors_rhino      # noqa: E402
    banc = os.path.join(ICI, "hors_rhino", "mur_rideau_calepin.py")
    if hors_rhino.manque():
        print("POSE NON ESSAYÉE, il manque : %s" % hors_rhino.manque())
        code = 2
    else:
        d = tempfile.mkdtemp()
        lots = ("recouvrement", "calage0", "calage1", "calage2", "calage", "apercu", "blocs", "leger", "facade")
        def un(q):
            s = os.path.join(d, q + ".json")
            with io.open(s + ".txt", "wb") as f:
                subprocess.call([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), banc, hors_rhino.RACINE, s, q], stdout=f, stderr=subprocess.STDOUT)
            return q, s
        # chaque lot dans son propre document, quatre à la fois
        for q, s in ThreadPool(4).map(un, lots):
            if not os.path.exists(s):
                with io.open(s + ".txt", encoding="utf-8", errors="replace") as f:
                    fautes.append("pose, %s : le banc s'est arrêté\n%s" % (q, f.read()[-1500:]))
                continue
            with io.open(s, encoding="utf-8") as f:
                r = json.load(f)
            vus += len(r["faits"])
            fautes += ["pose, %s : %s" % (q, t) for t in r["fautes"]]
            if "-v" in sys.argv:
                print("\n".join(r["faits"] + r.get("dits", [])))
for t in fautes[:25]:
    print("FAUTE : " + t)
print("%d contrôles, %d faute(s)" % (vus, len(fautes)))
sys.exit(1 if fautes else code)
