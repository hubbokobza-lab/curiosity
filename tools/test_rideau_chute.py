# -*- coding: utf-8 -*-
"""Rideau qui traîne, simulé (rhino/rideau_chute.py), sans Rhino : rien sous le sol ni derrière le mur, tissu ni étiré ni traversé, haut et
bas d'un seul tenant, même entrée même résultat, arrêt par l'utilisateur. python3 -B tools/test_rideau_chute.py (30 s, trois à la fois)"""
from __future__ import division, print_function
import math
import os
import sys
import time
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(ICI, "..", "rhino"), ICI]
import rideau_chute
import rideau_tissu as R
import rideaux_essai as E

CAS = [("traine", {}), ("traine", {"allonge": 0.3}), ("traine", {"allonge": 0.6, "finesse": "leger"}), ("traine", {"tissu": "velours", "doublure": 1}),
       ("traine", {"tissu": "voilage", "tete": "vague", "tringle": "rail"}), ("traine", {"ouverture": 0.6}), ("traine", {"ouverture": 1.0, "finesse": "leger"}),
       ("traine", {"allonge": -0.12}), ("courbe", {"allonge": 0.2}), ("biais", {"allonge": 0.5, "finesse": "leger"}), ("droit", {"allonge": 0.12, "vantaux": 1, "tete": "plat"})]


def perces(V, F, zone):
    """Part des arêtes qui traversent une face qu'elles ne touchent pas."""
    T = [(f[0], f[i], f[i + 1]) for f in F for i in range(1, len(f) - 1)]
    T = [t for t in T if all(zone(V[i]) for i in t)]
    pas, cases = 0.03, {}
    for n, t in enumerate(T):
        b = [[int(math.floor(g(V[i][k] for i in t) / pas)) for k in range(3)] for g in (min, max)]
        for x in range(b[0][0], b[1][0] + 1):
            for y in range(b[0][1], b[1][1] + 1):
                for z in range(b[0][2], b[1][2] + 1):
                    cases.setdefault((x, y, z), []).append(n)
    A = set((min(a, b), max(a, b)) for t in T for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))
    mauvais = 0
    for a, b in A:
        p, q = V[a], V[b]
        vus = set()
        for i in range(4):
            c = tuple(int(math.floor((p[k] + (q[k] - p[k]) * i / 3.0) / pas)) for k in range(3))
            vus.update(cases.get(c, ()))
        d = [q[k] - p[k] for k in range(3)]
        for n in vus:
            t = T[n]
            if a in t or b in t:
                continue
            o, u, v = V[t[0]], V[t[1]], V[t[2]]
            e, f = [u[k] - o[k] for k in range(3)], [v[k] - o[k] for k in range(3)]
            h = (d[1] * f[2] - d[2] * f[1], d[2] * f[0] - d[0] * f[2], d[0] * f[1] - d[1] * f[0])
            det = sum(e[k] * h[k] for k in range(3))
            if abs(det) < 1e-14:
                continue
            s = [p[k] - o[k] for k in range(3)]
            x = sum(s[k] * h[k] for k in range(3)) / det
            g = (s[1] * e[2] - s[2] * e[1], s[2] * e[0] - s[0] * e[2], s[0] * e[1] - s[1] * e[0])
            y, w = sum(d[k] * g[k] for k in range(3)) / det, sum(f[k] * g[k] for k in range(3)) / det
            if x > 0 and y > 0 and x + y < 1 and 0 < w < 1:
                mauvais += 1
                break
    return mauvais / float(max(1, len(A)))


def un(cas):
    nom, reg = cas
    maux, t = [], time.time()
    r = E.calculer(nom, R, **dict(reg, chute="simulee"))
    t = time.time() - t
    m = r["mailles"][0]
    if min(p[2] for q in r["mailles"] for p in q.V) < 0.0005:
        maux.append("sous le sol : %.1f mm" % (1000 * min(p[2] for q in r["mailles"] for p in q.V)))
    fond = min(min(min(d) for d in K.D) for K in r["coupes"]) - 0.022
    G = r["ligne"]
    for p in m.V:
        s = G.projeter(p[0], p[1])[0]
        a, b = G.placer(s), G.placer(s, 1.0)
        if (p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1]) < fond:
            maux.append("traverse le mur")
            break
    # longueur de chaque fil sur la bande simulée, contre sa longueur à plat (maille par maille, un pli raccourcit la corde)
    fils = {}
    for f in m.F:
        if len(f) == 4 and m.V[f[0]][2] < 0.45:
            q = fils.setdefault(round(m.UV[f[0]][0], 5), [0.0, 0.0])
            q[0] += math.sqrt(sum((m.V[f[0]][k] - m.V[f[1]][k]) ** 2 for k in range(3)))
            q[1] += m.UV[f[1]][1] - m.UV[f[0]][1]
    e = sorted(x / y for x, y in fils.values())
    lo, me, hi = e[len(e) // 50], e[len(e) // 2], e[-1 - len(e) // 50]
    jeu = 0.06 if r["reglages"]["finesse"] == "leger" else 0.04          # mailles de 4,5 cm en « Léger » : elles coupent les plis
    if not (0.90 < lo and 1.0 - me < jeu + 0.005 and hi < 1.0 + jeu):
        maux.append("tissu tendu ou tassé")
    perce = perces(m.V, m.F, lambda p: p[2] < 0.5)
    if perce > (0.02 if r["reglages"]["ouverture"] < 0.9 else 0.06):       # rideau tiré à fond : les plis se touchent déjà
        maux.append("le tissu se traverse : %.1f %% des mailles" % (100 * perce))
    # un seul morceau par vantail : pas de fente entre le haut et la bande simulée
    pere = list(range(len(m.V)))

    def tete(i):
        while pere[i] != i:
            pere[i] = pere[pere[i]]
            i = pere[i]
        return i
    for f in m.F:
        for i in f[1:]:
            pere[tete(i)] = tete(f[0])
    n = len(set(tete(i) for f in m.F for i in f))
    if n != len(r["vantaux"]):
        maux.append("%d morceaux de tissu" % n)
    tri = sum(len(f) == 3 for q in r["mailles"] for f in q.F) / float(sum(len(q.F) for q in r["mailles"]))
    if tri > 0.08:
        maux.append("%.0f %% de triangles" % (100 * tri))
    return nom, reg, maux, "%.1f s, %d faces dont %.0f %% de triangles, longueurs %.2f %.2f %.2f, se traverse %.2f %%, avance de %.0f cm" % (
        t, sum(len(q.F) for q in r["mailles"]), 100 * tri, lo, me, hi, 100 * perce, -100 * min(p[1] for p in m.V))


def main():
    from multiprocessing import Pool
    P = Pool(3)
    rates = 0
    for nom, reg, maux, dit in P.imap(un, CAS):
        rates += bool(maux)
        print("%s  %-7s %s : %s %s" % ("RATE " if maux else "bon  ", nom, " ".join("%s=%s" % q for q in sorted(reg.items())), dit, " ; ".join(maux)))
    P.close()
    v = dict(chute="simulee", finesse="leger", tissu="velours")
    a, b = E.calculer("traine", R, **v), E.calculer("traine", R, **v)
    if a["mailles"][0].V != b["mailles"][0].V:
        rates += 1
        print("RATE   deux calculs, deux résultats")
    l, c, s, _r = E.CAS["traine"]
    parts = []
    try:
        R.calculer(l, c, s, E.reglages("traine", R, **v), lambda p: parts.append(p) or len(parts) > 5)
        rates += 1
        print("RATE   l'arrêt n'arrête pas")
    except rideau_chute.Arret:
        pass
    if parts != sorted(parts):
        rates += 1
        print("RATE   avancement qui recule")
    print("%d rideaux qui traînent, %d raté(s)" % (len(CAS), rates))
    sys.exit(1 if rates else 0)


if __name__ == "__main__":
    main()
