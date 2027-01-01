# -*- coding: utf-8 -*-
"""Ligne tendue du garde-corps et de la main courante, hors Rhino, sur toutes les formes (escalier_ligne.py).

    python3 -B tools/test_escalier_ligne.py        (1 min)

De chaque côté : jamais sous la hauteur minimale, en tout point ; dans la fourchette, ou le dépassement est signalé avec sa marche ; ne
redescend pas ; pas de saut ; pas plus d'ondulations ni de variations de pente que la ligne qui suit chaque nez ; main courante sous le
dessus de la rampe et dans sa fourchette ; volumes fermés ; un escalier déjà posé garde son ancienne ligne ; réglage de la fenêtre."""
from __future__ import division, print_function, absolute_import
import math, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_escalier_construction as T
import test_escalier_mains as M
import test_escalier_regles as R
import escalier as e
import escalier_construction as ec
import escalier_ligne as el
import escalier_mains as em
import escalier_plan as ep
import escalier_tremie as et

dire = R.dire
RAYON = 1.25


def en_s():
    """Ligne de foulée en S : deux arcs de 81 degrés, l'un puis l'autre."""
    A = [math.pi * 0.45 * i / 24 for i in range(25)]
    P = [(RAYON * math.sin(a), RAYON * (1 - math.cos(a))) for a in A]
    x, y = P[-1]
    return P + [(2 * x - a, 2 * y - b) for a, b in P[-2::-1]]


FORMES = T.FORMES + [("en S", dict(forme=ep.COURBE, _foulee=en_s(), foulee_g=0.0, balancement=ep.CONTINU, largeur=1.0, hauteur=2.7))] + \
         [("trémie " + t, dict(forme=ep.TREMIE, tremie_a=6.4, tremie_b=5.6, type_tremie=t)) for t, _n in et.TYPES]


def variation(f, s0, s1, seuil=0.02):
    """(somme des changements de pente, nombre d'inflexions) de f entre s0 et s1, tous les 2 cm."""
    n = max(20, int((s1 - s0) / 0.02))
    X = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
    P = [(f(b) - f(a)) / (b - a) for a, b in zip(X, X[1:])]
    sens, infl, ref = 0, 0, P[0]
    for p in P:                                                      # une inflexion compte si la pente a changé de plus du seuil
        if abs(p - ref) > seuil:
            k = 1 if p > ref else -1
            infl += sens not in (0, k)
            sens, ref = k, p
        elif (p - ref) * sens > 0:
            ref = p
    return sum(abs(b - a) for a, b in zip(P, P[1:])), infl


def plancher(nez, H, palier, fin):
    """Hauteur minimale en tout point : la droite d'un nez au suivant ; de niveau sur un palier."""
    def f(s):
        for (a, za, pal), (b, zb, _q) in zip(nez, nez[1:]):
            if a - 1e-9 <= s < b - 1e-9:
                return za + palier if pal else za + H + (zb - za) * (s - a) / (b - a)
        return nez[-1][1] + H
    return f


def rampe(qui, v, r, c):
    L, B = ec.ligne_rampe(r, v, c)
    H, A, fin = v["h_rampe"], B.abscisses[c], B.abscisses[c][-1][-1][1]
    nez = [(A[k][0][1], (k + 1) * B.h, B.m[k]["type"] == "palier") for k in range(B.N)]
    f = plancher(nez + ([] if nez[-1][2] else [(fin, (B.N + 1) * B.h, False)]), H, 1.0, fin)
    X = [fin * i / 500.0 for i in range(501)]
    pire = min((L.z(s) - f(s), s) for s in X if not (nez[-1][2] and s > nez[-1][0]))
    dire(pire[0] > -2e-3, "%s : %.1f mm sous la hauteur minimale à %.2f" % (qui, -1000 * pire[0], pire[1]))
    trop = max(L.z(s) - z - max(H + 0.2, 1.0 if p else 0.0) for s, z, p in nez)
    dire(trop < 6e-3 or (L.depasse and L.depasse[0] > trop - 6e-3), "%s : %.3f au-dessus de la fourchette, sans le dire" % (qui, trop))
    dire(not L.secours, "%s : aucune ligne trouvée" % qui)
    Z = [L.z(s) for s in X]
    dire(all(b > a - 1e-6 for a, b in zip(Z, Z[1:])), "%s : redescend" % qui)
    dire(max(b - a for a, b in zip(Z, Z[1:])) < (max(L.p) + 0.02) * fin / 500.0 + 1e-6, "%s : saut" % qui)
    q = ec.Courbe(B, c, "nez", 0.10)
    n0, n1 = variation(q.z, 0.05, fin - 0.05), variation(L.z, 0.05, fin - 0.05)
    dire(n1[0] <= n0[0] + 0.05 and n1[1] <= n0[1], "%s : variations de pente %.2f contre %.2f avant, inflexions %d contre %d" % ((qui,) + (n1[0], n0[0], n1[1], n0[1])))
    return n0, n1, bool(L.depasse)


def main(qui, v, r, c, cote):
    """La main courante fixée à la rampe : sous son dessus, au-dessus de son plancher, dans la fourchette."""
    X = em.trace(v, r, cote)
    if not X:
        return
    lo, hi = X["fourchette"]
    dire(lo > 0.80 - 2e-3, "%s : main courante à %.3f" % (qui, lo))
    dire(hi < 1.0 + 6e-3 or X["depasse"], "%s : main courante à %.3f, sans le dire" % (qui, hi))
    Z = [p[2] for p in X["ligne"]]
    dire(all(b > a - 1e-6 for a, b in zip(Z, Z[1:])), "%s : la main courante redescend" % qui)
    Lr, B = ec.ligne_rampe(r, v, c)
    for k, (s, _z, _p) in enumerate(X["nez"][:-1]):
        y = Lr.z(B.s(c, float(k))) - X["z"](s)
        dire(y > 0.02 or X["depasse"], "%s : main courante %.3f sous le dessus de la rampe, marche %d" % (qui, y, k + 1))


def formes():
    total, avant, plis = [0.0, 0.0], [0, 0], []
    for nom, k in FORMES:
        for larg in (None, 1.4):
            for H in (0.90, 1.00):
                v, r = T.cas(nom, dict(k, **({"largeur": larg} if larg else {})) if k is not None else None, structure=ec.BETON, rampe=ec.DEUX, ligne_gc=ec.TENDUE, h_rampe=H,
                             mc_jour=em.MURALE, mc_mur=em.MURALE, h_mc=0.90, reglement="collectif")
                if r.get("perron"):
                    continue
                v = dict(ec.DEFAUTS, **v)
                for c in ("gauche", "droite"):
                    jour = c == ec.cote_jour(r, v)
                    if jour and r.get("fut"):
                        continue
                    qui = "%s, %s, %.2f, %s" % (nom, larg or "largeur d'office", H, c)
                    a, b, d = rampe(qui, v, r, c)
                    total[0], total[1], avant[0], avant[1] = total[0] + a[0], total[1] + b[0], avant[0] + a[1], avant[1] + b[1]
                    if d:
                        plis.append(qui)
                    if H == 0.90:
                        main(qui, v, r, c, em.JOUR if jour else em.MUR)
                if H == 0.90 and not larg:
                    for x in ec.volumes(r, v) + em.volumes(v, r):
                        if x.get("role", x.get("role")) in ("appui", "chaperon", "main", "couronnement") and ("faces" in x or "prisme" in x):
                            o, vol = M.ferme(x)
                            dire(o == 0 and vol > 1e-9, "%s : volume %s, %d arêtes ouvertes, %.2e m3" % (nom, x["role"], o, vol))
    print("variations de pente : %.1f contre %.1f avant ; inflexions : %d contre %d" % (total[1], total[0], avant[1], avant[0]))
    print("fourchette dépassée, et signalée : %d côtés%s" % (len(plis), "".join("\n   " + p for p in plis)))
    dire(total[1] < 0.8 * total[0], "la ligne tendue n'est pas plus calme")


def reglage():
    v = R.neuf(e.GENERAL, e.TABS, forme=ep.DROIT, structure=ec.BETON, rampe=ec.DEUX)
    dire(v["ligne_gc"] == ec.TENDUE and "une seule pente" in v["note_ligne"], "un nouvel escalier a la ligne tendue : %s" % v["note_ligne"])
    vieux = e.reprise(dict((k, x) for k, x in v.items() if k not in ("ligne_gc", "note_ligne")))
    dire(vieux["ligne_gc"] == ec.NEZ, "un escalier déjà posé garde sa ligne")
    r = ep.plan(v)
    a, b = [ec.volumes(r, dict(x)) for x in (vieux, dict((k, x) for k, x in v.items() if k != "ligne_gc"))]
    dire(repr(a) == repr(b), "sans le réglage, la géométrie est l'ancienne")
    v = R.change(R.neuf(e.GENERAL, e.TABS), reglement="collectif", forme=ep.QUART_BALANCE)
    t = v["note_ligne"]
    dire(" à " in t and " m" in t, "fourchette affichée : %s" % t)
    # marches trop serrées au pivot : signalé avec sa marche
    v, r = T.cas("quart rayonnant", dict(T.FORMES)["quart rayonnant"], ligne_gc=ec.TENDUE, rampe=ec.DEUX, structure=ec.BETON, mc_jour=em.GC, mc_mur=em.AUCUNE, h_mc=0.9, reglement="collectif")
    A = [x for x in em.alertes(v, r) if x["regle"] in ("main au tournant", "rampe au tournant")]
    dire(A and "marche" in repr(A) and all(x["nature"] == ep.CONSEIL for x in A), "tournant trop serré non signalé : %s" % A)


def epingle():
    """Ligne qui repasse au-dessus d'elle-même : on se cogne la tête, et la fiche du règlement le dit sans erreur."""
    vus = 0
    for reg in ("collectif", "erp", "libre"):
        for tours, H in ((1.25, 2.4), (1.5, 2.8), (1.8, 3.2)):
            P = [(1.5 * math.cos(2 * math.pi * tours * i / 60), 1.5 * math.sin(2 * math.pi * tours * i / 60)) for i in range(61)]
            v = R.neuf(e.GENERAL, e.TABS, forme=ep.COURBE, _foulee=P, reglement=reg, hauteur=H, largeur=1.0)
            vus += "cogne la tête" in v["verif"] + str(v.get("fiche"))
    dire(vus > 0, "aucune ligne où l'on se cogne la tête : l'essai ne prouve rien")


if __name__ == "__main__":
    epingle()
    formes()
    reglage()
    print("%d contrôles, %s" % (R.essais[0], "TOUT EST BON" if not R.fautes else "%d FAUTES" % len(R.fautes)))
    sys.exit(1 if R.fautes else 0)
