# -*- coding: utf-8 -*-
"""Rideau de tissu, calcul sans Rhino (rhino/rideau_tissu.py) : la découpe se retrouve vue de face, le tissu garde sa longueur à toutes les
hauteurs, il ne se traverse pas (doublure comprise), même graine même rideau, refus expliqués.

    python3 -B tools/test_rideau_tissu.py          (1 min, quatre calculs à la fois) ; puis lecture, pose et
    mise à jour sur de vraies surfaces, avec RhinoCommon (hors_rhino/rideau.py) ; rend 2 si cette partie n'a pas pu être essayée
Le tissu couché au sol est hors du contrôle de traversée : sa forme n'est qu'une mise en place, la simulation viendra ensuite."""
from __future__ import division, print_function
import math
import multiprocessing
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(ICI, "..", "rhino")]
import rideau_tissu as R          # noqa: E402
import rideaux_essai as E         # noqa: E402


def croisements(P, Q=None, pas=0.02):
    """Croisements francs d'une ligne (s, d) avec elle-même, ou avec une autre."""
    def segs(L):
        return [(L[i], L[i + 1], i) for i in range(len(L) - 1)]
    A, B, cases, n = segs(P), segs(Q or P), {}, 0
    for q in B:
        for k in range(int(math.floor(min(q[0][0], q[1][0]) / pas)), int(math.floor(max(q[0][0], q[1][0]) / pas)) + 1):
            cases.setdefault(k, []).append(q)
    vus = set()

    def cote(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for a, b, i in A:
        for k in range(int(math.floor(min(a[0], b[0]) / pas)), int(math.floor(max(a[0], b[0]) / pas)) + 1):
            for c, d, j in cases.get(k, ()):
                if (Q is None and j <= i + 1) or (i, j) in vus:
                    continue
                vus.add((i, j))
                if cote(a, b, c) * cote(a, b, d) < -1e-16 and cote(c, d, a) * cote(c, d, b) < -1e-16:
                    n += 1
    return n


def longueur(P):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(P, P[1:]))


def normale(P, e):
    out = []
    for i in range(len(P)):
        a, b = P[max(0, i - 1)], P[min(len(P) - 1, i + 1)]
        q = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        out.append((P[i][0] + e * (b[1] - a[1]) / q, P[i][1] - e * (b[0] - a[0]) / q))
    return out


def plis(res, dire, doublure=False):
    """Ampleur respectée et tissu jamais traversé, à chaque coupe et entre deux coupes."""
    pire = 0.0
    for K in res["coupes"]:
        H, n = K.h, 0
        for h in H + [(a + b) / 2.0 for a, b in zip(H, H[1:])]:
            P = [K.lire(c, h) for c in range(len(K.U))]
            l = longueur(P) / K.tissu
            if h in H:
                pire = max(pire, abs(l - 1.0))
            n += croisements(P)
            if doublure and h > R.REGLES_TETE[res["reglages"]["tete"]][0] + 0.02:
                e = R.recul_doublure(K, h)
                touche = croisements(P, normale(P, e))
                if e > 0.001 or h > R.REGLES_TETE[res["reglages"]["tete"]][0] + 0.25:      # dans une pince serree, elle peut toucher
                    n += touche
        if n:
            dire("le tissu se traverse : %d croisements" % n)
    if pire > 0.03:
        dire("le tissu change de longueur de %.1f %%" % (100 * pire))
    return pire


def faces(res, dire):
    for m in res["mailles"]:
        n = len(m.V)
        if len(m.UV) != n:
            dire("%s : %d points, %d coordonnees" % (m.partie, n, len(m.UV)))
        plates = 0
        for f in m.F:
            if min(f) < 0 or max(f) >= n:
                dire("%s : face hors des points" % m.partie)
                return
            p, q = m.V[f[0]], m.V[f[2]]
            r, s = m.V[f[1]], m.V[f[-1]]
            u, w = [q[i] - p[i] for i in range(3)], [s[i] - r[i] for i in range(3)]
            a = math.sqrt(sum((u[i - 2] * w[i - 1] - u[i - 1] * w[i - 2]) ** 2 for i in range(3))) / 2.0
            plates += a < 1e-9
        if plates:
            dire("%s : %d faces sans surface sur %d" % (m.partie, plates, len(m.F)))


def decoupe(nom, res, dire):
    """Rideau ferme : bord bas du tissu, vu de face, contre le contour de la surface."""
    G, C = res["ligne"], res["contour"]
    pire = 0.0
    for K, fils, va in zip(res["coupes"], res["fils"], res["vantaux"]):
        for c in range(len(K.U)):
            h, L = fils[c]
            z0 = C.rail(va["s0"] + K.lire(c, 0.0)[0])
            s = va["s0"] + K.lire(c, h + L)[0]
            z = z0 - h - L + res["reglages"]["allonge"]
            # distance au bord dans le plan de face (un bord vertical compte aussi)
            d = min(abs(C.bas(s + e) - z) for e in (0.0, 0.004, -0.004))
            lo, hi = min(C.bas(s + 0.004), C.bas(s - 0.004)), max(C.bas(s + 0.004), C.bas(s - 0.004))
            pire = max(pire, 0.0 if lo <= z <= hi else d)
    if pire > 0.006:
        dire("le bas du rideau s'ecarte de la decoupe de %.0f mm" % (1000 * pire))
    return pire


def trou(res, dire):
    """Bord libre du tissu, vu de face, contre le cercle decoupe dans la surface : 1 cm au plus (2 mm en finesse normale)."""
    C, G, V, compte = res["contour"], res["ligne"], res["mailles"][0].V, {}
    for f in res["mailles"][0].F:
        for a, b in zip(f, f[1:] + f[:1]):
            k = (min(a, b), max(a, b))
            compte[k] = compte.get(k, 0) + 1
    ss = [s for s in [C.s0 + (C.s1 - C.s0) * i / 2000.0 for i in range(2001)] if C.trous(s)]
    zs = [z for s in ss for t in C.trous(s) for z in t]
    cs, cz, r = (ss[0] + ss[-1]) / 2.0, (min(zs) + max(zs)) / 2.0, (max(zs) - min(zs)) / 2.0
    q = [math.hypot(G.projeter(V[i][0], V[i][1])[0] - cs, V[i][2] - cz) - r for k, x in compte.items() if x == 1 for i in k]
    q = [abs(x) for x in q if x < 0.4 * r]
    if not q or max(q) > (0.010 if res["reglages"]["finesse"] == "leger" else 0.005):
        dire("le bord du trou s'ecarte de la decoupe de %.0f mm" % (1000 * max(q or [9])))
    return max(q or [9])


def un(cas):
    nom, reg = cas
    maux = []
    dire = maux.append
    try:
        res = E.calculer(nom, R, **reg)
    except R.Refus as e:
        return nom, reg, ["refus : %s" % e], ""
    pire = plis(res, dire, bool(res["reglages"]["doublure"]))
    faces(res, dire)
    bord = 0.0
    if res["reglages"]["ouverture"] == 0.0 and nom != "trou":
        bord = decoupe(nom, res, dire)
    elif res["reglages"]["ouverture"] == 0.0:
        bord = trou(res, dire)
    return nom, reg, maux, "longueur a %.1f %% ; bord a %.1f mm ; %d faces" % (100 * pire, 1000 * bord, sum(len(m.F) for m in res["mailles"]))


def cas():
    out = [(n, {}) for n in sorted(E.CAS)]
    for t, _n in R.TETES:
        for a in (1.0, 1.3, 2.0, 3.0):
            out.append(("droit", {"tete": t, "ampleur": a, "finesse": "leger" if a != 2.0 else "normal"}))
        for o in (0.4, 1.0):
            out.append(("droit", {"tete": t, "ouverture": o, "graine": 3}))
    for t, _n in R.TISSUS:
        for a in (1.5, 2.5):
            for tete in ("pince", "vague"):
                out.append(("droit", {"tissu": t, "ampleur": a, "graine": 5, "tete": tete, "doublure": 1}))
        out.append(("ouverts", {"tissu": t, "graine": 8}))
    for g in range(10, 18):
        out.append(("biais", {"graine": g, "irregularite": 1.0, "tissu": "lin"}))
    out += [("traine", {"tissu": "velours", "tete": "vague"}), ("droit", {"allonge": 0.2}), ("droit", {"finesse": "fin", "doublure": 1}), ("droit", {"retourner": 1})]
    return out


def main():
    lot = cas()
    p = multiprocessing.Pool(4)
    rates = 0
    for nom, reg, maux, dit in p.imap(un, lot):
        q = "%s %s" % (nom, " ".join("%s=%s" % x for x in sorted(reg.items())))
        if maux:
            rates += 1
            print("RATE  %s : %s [%s]" % (q, " ; ".join(maux), dit))
        elif "-v" in sys.argv or not reg:
            print("bon   %s : %s" % (q, dit))
    p.close()
    a, b, c = [E.calculer("droit", R, graine=g)["mailles"][0].V for g in (4, 4, 5)]
    if a != b or a == c:
        rates += 1
        print("RATE  la graine ne commande pas le rideau")
    L, B, S, _r = E.CAS["droit"]
    for quoi, l, b, s, v in (("etroit", [(0, 0), (0.1, 0)], [E.rect(0.1, 2)], S, {}), ("sol trop haut", L, B, [(0.0, 2.6)], {}),
                             ("tourne trop court", E.arc(0.06, 200.0), [E.rect(0.06 * math.radians(200), 2)], S, {}), ("bas", L, [E.rect(1.8, 0.1)], S, {})):
        try:
            R.calculer(l, b, s, dict(R.DEFAUT, **v))
            rates += 1
            print("RATE  accepte : " + quoi)
        except R.Refus as e:
            if len(u"%s" % e) < 25:
                rates += 1
                print("RATE  refus sans explication : " + quoi)
    print("%d rideaux, %d rates" % (len(lot), rates))
    import subprocess
    import hors_rhino
    if hors_rhino.manque():
        print("SAUTE : pose avec RhinoCommon (%s)" % hors_rhino.manque())
        sys.exit(1 if rates else 2)
    r = subprocess.call([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "rideau.py"), os.path.normpath(os.path.join(ICI, "..")), "-", "-"])
    sys.exit(1 if rates or r else 0)


if __name__ == "__main__":
    main()
