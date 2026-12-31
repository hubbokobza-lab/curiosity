# -*- coding: utf-8 -*-
"""Moteur de tissu (rhino/tissu.py), sans Rhino : longueurs gardées, volume, contact, frottement, rail, répétition, mesure du temps.

    python3 -B tools/test_tissu.py             Python 3 puis, si Rhino 9 est là, IronPython (scripts sans « #! python 3 ») : mêmes nombres
    python3 -B tools/test_tissu.py --temps     le temps d'un pas pour 500, 1500 et 4000 points
"""
from __future__ import division, print_function
import math
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
import tissu as T  # noqa: E402


def sac(n, c=0.45, z=0.3):
    """Deux carrés de n mailles cousus au bord."""
    rang, P, F = {}, [], []
    for f in (1, -1):
        for j in range(n + 1):
            for i in range(n + 1):
                b = i in (0, n) or j in (0, n)
                if b and f < 0:
                    rang[(f, i, j)] = rang[(1, i, j)]
                    continue
                rang[(f, i, j)] = len(P)
                P.append((c * i / n, c * j / n, z + f * (0.0 if b else 0.004)))
        for j in range(n):
            for i in range(n):
                a, b, d, e = [rang[(f, i + u, j + v)] for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                t = [(a, b, d), (a, d, e)] if (i + j) % 2 else [(a, b, e), (b, d, e)]
                F += t if f > 0 else [(q[0], q[2], q[1]) for q in t]
    return P, F


def nappe(nx, ny, l, h, verticale=False):
    P = [(l * i / nx, 0.0, h - h * j / ny) if verticale else (l * i / nx, h * j / ny, 0.3) for j in range(ny + 1) for i in range(nx + 1)]
    F = []
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            F += [(a, a + 1, a + nx + 2), (a, a + nx + 2, a + nx + 1)]
    return P, F


def boite(x0, y0, z0, x1, y1, z1):
    P = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return P, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def etirement(t, g=0):
    r = [t.distance(a, b) / q for (a, b), q in zip(t._liens[g][0], t._liens[g][1])]
    return sum(r) / len(r), max(r)


def essais(dire=print):
    ko = []

    def verifier(nom, juste, detail=""):
        dire("  %s %s %s" % ("ok  " if juste else "FAUX", nom, detail))
        if not juste:
            ko.append(nom)

    # rideau : une nappe pendue garde sa longueur grâce aux attaches
    P, F = nappe(10, 24, 1.0, 2.4, True)
    t = T.Tissu(P, F)
    t.tisser()
    for i in range(11):
        t.glisser(i, (-1.0, 0.0, 2.4), (2.0, 0.0, 2.4))
    t.suspendre(range(11), P)
    t.finir(500)
    verifier("nappe pendue", 2.37 < 2.4 - min(t.Z) < 2.44, "longueur %.3f m, vitesse %.4f" % (2.4 - min(t.Z), t.vitesse))
    verifier("points sur leur rail", all(abs(t.Z[i] - 2.4) < 1e-9 and abs(t.Y[i]) < 1e-9 for i in range(11)))

    # nappe sur une table ronde ou carrée : drapée, rien dedans, au repos
    P, F = nappe(20, 20, 1.0, 1.0)
    c = T.ContactMaillage([boite(0.25, 0.25, 0.0, 0.75, 0.75, 0.25)])
    t = T.Tissu(P, F)
    t.tisser()
    t.contact = T.contacts(c, T.contact_plan((0, 0, 0), (0, 0, 1)))
    t.finir(500)
    e = max(c.enfoncement(*p) for p in t.points())
    verifier("nappe sur un bloc", e < 1e-4 and min(t.Z) > 0.0035 and min(t.Z) < 0.15, "enfoncement %.5f, bas %.3f" % (e, min(t.Z)))

    # sac gonflé : fermé, volume visé atteint, longueurs tenues
    P, F = sac(14)
    verifier("couture fermée", not T.bords(F) and T.volume(P, F) > 0)
    t = T.Tissu(P, F, masse=1.5, gravite=(0, 0, 0))
    t.tisser()
    t.pression, t.volume_vise = 60.0, 0.013
    t.finir(500)
    m, x = etirement(t)
    verifier("gonflé", abs(t.volume / 0.013 - 1.0) < 0.1 and m < 1.03 and x < 1.12 and t.au_repos,
             "volume %.4f, étirement moyen %.3f maxi %.3f, %d pas" % (t.volume, m, x, t.fait))

    # il tombe sur le sol, s'arrête, ne traverse pas
    t.gravite = (0.0, 0.0, -9.81)
    t.contact = T.contact_plan((0, 0, 0), (0, 0, 1))
    t.arreter()
    t.finir(900)
    verifier("tombé au sol", t.au_repos and min(t.Z) >= 0.0039 and min(t.Z) < 0.006, "bas %.4f, %d pas" % (min(t.Z), t.fait))
    t2 = T.volume(t.points(), F)
    verifier("volume gardé sous son poids", abs(t2 / 0.013 - 1) < 0.15, "%.4f" % t2)

    # pente : il glisse sans frottement, il tient avec
    bouge = []
    for mu in (0.0, 0.9):
        P, F = nappe(6, 6, 0.3, 0.3)
        t = T.Tissu([(x, y, 0.005 + 0.364 * x) for x, y, _z in P], F, frottement=mu)
        t.tisser()
        t.contact = T.contact_plan((0, 0, 0), (-0.342, 0, 0.94))
        t.avancer(150)
        bouge.append(0.15 - sum(t.X) / t.n)
    verifier("frottement", bouge[0] > 0.1 and abs(bouge[1]) < 0.01, "sans %.3f m, avec %.4f m" % tuple(bouge))

    # deux nappes d'un même tissu : la seconde se pose sur la première
    P, F = nappe(8, 8, 0.2, 0.2)
    n = len(P)
    t = T.Tissu([(x, y, 0.0) for x, y, _z in P] + [(x + 0.003, y, 0.05) for x, y, _z in P], F + [(a + n, b + n, c + n) for a, b, c in F])
    t.tisser()
    t.contact, t.contact_soi = T.contact_plan((0, 0, -0.004), (0, 0, 1)), 0.02
    t.finir(400)
    verifier("contact avec soi", min(t.Z[n:]) > 0.009, "écart %.4f" % min(t.Z[n:]))

    # une feuille ouverte repousse du côté où l'on est venu
    c = T.ContactMaillage([([(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)], [(0, 1, 2, 3)])])
    a, b = c(0, 0.5, 0.5, 0.01)[0], c(0, 0.5, 0.5, -0.004)[0]
    verifier("feuille ouverte", a[5] > 0.99 and b[5] > 0.99)

    # même entrée, même sortie, quelle que soit la tranche
    sorties = []
    for tranche in (1e9, 0.0):
        P, F = sac(8)
        t = T.Tissu(P, F, masse=1.5)
        t.tisser()
        t.pression, t.contact = 80.0, T.ContactMaillage([boite(-1, -1, -0.1, 1, 1, 0.2)])
        for _e in t.calculer(200, tranche):
            pass
        sorties.append(t.points())
    verifier("répétable", sorties[0] == sorties[1])
    dire("SIGNATURE %.9f %.9f %.9f" % tuple(sum(p[k] for p in sorties[0]) for k in range(3)))
    # une pression absurde est bridée
    t.pression = 1e6
    t.avancer(50)
    verifier("pression bridée", max(t.X) < 5 and t.volume == t.volume)
    return ko


def temps(dire=print):
    sol = T.ContactMaillage([([(-1, -1, 0), (2, -1, 0), (2, 2, 0), (-1, 2, 0)], [(0, 1, 2, 3)])])
    for n in (16, 27, 45):
        P, F = sac(n, z=0.02)
        t = T.Tissu(P, F, masse=1.5)
        t.tisser()
        t.pression, t.contact = 60.0, sol
        t.avancer(4)
        t0 = time.time()
        t.avancer(40)
        dire("  %4d points, %4d triangles : %.1f ms par pas, %.1f s pour 400 pas" % (len(P), len(F), (time.time() - t0) * 25, (time.time() - t0) * 10))


if __name__ in ("__main__", "<module>"):          # <module> : le nom donné par tools/hors_rhino.py
    print(sys.version.split("\n")[0])
    if "--temps" in sys.argv:
        temps()
    lignes = []
    ko = essais(lambda s: (print(s), lignes.append(s))) if "--temps" not in sys.argv else []
    sys.stdout.flush()
    if ko:
        sys.exit("FAUX : " + ", ".join(ko))
    if sys.version_info[0] == 3 and not set(("--seul", "--temps")) & set(sys.argv):
        import subprocess
        import hors_rhino
        if hors_rhino.manque():
            print("IronPython non essayé : il manque " + hors_rhino.manque())
            sys.exit(2)
        r = hors_rhino.lancer(os.path.abspath(__file__), "--seul", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        s = r.stdout.decode("utf-8", "replace")
        print(s)
        if r.returncode or "FAUX" in s or [q for q in lignes if "SIGNATURE" in q][0] not in s:
            sys.exit("FAUX en IronPython, ou résultat différent")
        print("Tissu : tout est bon, mêmes nombres dans les deux Python")
