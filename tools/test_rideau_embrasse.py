# -*- coding: utf-8 -*-
"""Embrasse et rail d'un rideau (rhino/rideau_embrasse.py), sans Rhino : la corde serre au tour voulu et part bien du rectangle, le tissu reste
dedans, garde sa longueur, ne traverse ni sol ni mur ; anneaux dans l'ordre et écartés ; rail fixe immobile ; refus expliqués ; répétabilité.
python3 -B tools/test_rideau_embrasse.py (1 min, trois à la fois)"""
from __future__ import division, print_function
import math
import os
import sys
import time
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(ICI, "..", "rhino"), ICI]
import rideau_embrasse as EM
import rideau_tissu as R
import rideaux_essai as E
from test_rideau_chute import perces

G = E.arc(2.2, 80.0)
L = R.Ligne(G).longueur
GRAND = [L_.placer(s, d) for L_ in [R.Ligne(G)] for s, d in ((-0.05, 0.2), (L / 4.0, 0.2), (L / 2.0 - 0.02, 0.2), (L / 2.0 - 0.02, -0.2), (L / 4.0, -0.2), (-0.05, -0.2))]
CAS = [("embrasse", {}), ("embrasse", {"rail_g": "fixe"}), ("embrasse", {"corde": 0.75, "doublure": 1, "finesse": "leger"}), ("embrasses", {}), ("embrasse_seule", {}),
       ("embrasse_seule", {"rail_g": "coulisse", "tissu": "voilage", "tete": "vague", "tringle": "rail"}), ("embrasses", {"finesse": "leger", "ouverture": 0.5}),
       ("biais", {"attache": "oui", "embrasses": [E.autour(0.0, 2.0, 1.3)], "rail_g": "fixe", "finesse": "leger"}),
       ("courbe", {"attache": "oui", "embrasses": [{"poly": GRAND, "z": 1.0, "point": None}], "finesse": "leger"}),
       ("embrasse", {"embrasses": [E.autour(0.0, 1.0, 1.05, (-0.20, 0.12, 1.05))], "finesse": "leger"})]


def un(cas):
    nom, reg = cas
    maux, dits, t = [], [], time.process_time()
    r = E.calculer(nom, R, **dict(reg, chute="simulee"))
    t = time.process_time() - t
    m, v, G = r["mailles"][0], r["reglages"], r["ligne"]
    if min(p[2] for q in r["mailles"][:-1] for p in q.V) < 0.0005:
        maux.append("sous le sol")
    retenus = [(va, K) for va, K in zip(r["vantaux"], r["coupes"]) if va["embrasse"]]
    if len(retenus) != len(v["embrasses"]):
        maux.append("%d vantaux retenus" % len(retenus))
    for va, K in retenus:
        e = va["embrasse"]
        voulu = 2.0 * math.pi * e["rayon"]
        dits.append("tour %.0f cm pour %.0f" % (100 * e["tour"], 100 * voulu))
        if not 0.6 < e["tour"] / voulu < (1.45 if v["finesse"] == "leger" else 1.25):
            maux.append("corde mal serrée")
        # le tissu à la hauteur de la corde est à l'intérieur de la corde
        A = [K.S[0][c] for c in K.pinces()]
        d = [b - a for a, b in zip(A, A[1:])]
        dits.append("anneaux de %.1f à %.1f cm" % (100 * min(d), 100 * max(d)))
        if min(d) < 0.008:
            maux.append("anneaux qui se croisent ou se touchent")
        x0, x1 = va["ferme"]
        cote = "rail_g" if va["cote"] == "gauche" else "rail_d"
        if v[cote] == "fixe" and abs(va["largeur"] - (x1 - x0)) > 1e-6 and not v["ouverture"]:
            maux.append("rail fixe, tête déplacée")
        if v[cote] == "coulisse" and va["largeur"] > 0.8 * (x1 - x0):
            maux.append("rail coulissant, tête restée en place")
        if va["s0"] < x0 - 1e-6 or va["s0"] + va["largeur"] > x1 + 1e-6:
            maux.append("tête sortie de sa place")
        fond = min(min(min(q) for q in K.D) - 0.022, e["mur"] - 0.002)
        if min(G.reperer(p[0], p[1])[1] for p in m.V[::7]) < fond:
            maux.append("traverse le mur")
    # longueur de chaque fil, sur les faces de tissu ; et la plus tendue des mailles dans le sens du poids
    fils, tend = {}, []
    dans = lambda p: any(va["s0"] - 0.6 < G.reperer(p[0], p[1])[0] < va["s0"] + va["largeur"] + 0.6 for va, _K in retenus)
    for f in m.F:
        if len(f) == 4 and m.UV[f[1]][1] - m.UV[f[0]][1] > 0.004 and dans(m.V[f[0]]):
            a, b = math.sqrt(sum((m.V[f[0]][k] - m.V[f[1]][k]) ** 2 for k in range(3))), m.UV[f[1]][1] - m.UV[f[0]][1]
            q = fils.setdefault((round(m.UV[f[0]][0], 5)), [0.0, 0.0])
            q[0], q[1] = q[0] + a, q[1] + b
            tend.append(a / b)
    e = sorted(a / b for a, b in fils.values() if b > 1.0)
    tend.sort()
    dits.append("fils %.3f %.3f %.3f, maille la plus tirée (99 %%) %.2f" % (e[0], e[len(e) // 2], e[-1], tend[int(0.99 * len(tend))]))
    if e[0] < 0.93 or e[len(e) // 2] > 1.035 or e[-1] > 1.07:
        maux.append("tissu tendu ou tassé")
    p = perces(m.V, m.F, lambda q: q[2] < R.Contour(E.CAS[nom][1]).zmax - 0.30)
    dits.append("se traverse %.1f %%" % (100 * p))
    if p > 0.08:                                                          # dans le faisceau serré, à demi caché par la corde
        maux.append("le tissu se traverse")
    tri = sum(len(f) == 3 for q in r["mailles"] for f in q.F) / float(sum(len(q.F) for q in r["mailles"]))
    if tri > 0.08:
        maux.append("%.0f %% de triangles" % (100 * tri))
    return nom, reg, maux, "%.1f s de calcul, %d faces, %s" % (t, sum(len(q.F) for q in r["mailles"]), " ; ".join(dits))


def corde():
    """Le contour part du rectangle, reste convexe et raccourcit sans à-coup jusqu'à la boucle."""
    maux, c = [], EM.Corde([(0, 0), (1, 0), (1, 0.3), (0, 0.3)], 1.0, (-0.05, 0.1), (0.05, 0.12), 0.07)
    avant = None
    for i in range(21):
        c.fixer(i / 20.0)
        l = 2 * math.pi / EM.COTES * sum(c.h)                             # longueur d'un convexe : intégrale de ses distances
        if avant is not None and l > avant:
            maux.append("la corde s'allonge")
        avant = l
        if i == 0 and abs(l - 2.6) > 0.05:
            maux.append("départ de %.2f m au lieu de 2,60" % l)
    if c.plans(0.5, 0.15, 1.2) or not c.plans(0.5, 0.15, 1.0):
        maux.append("la corde n'agit pas à sa hauteur seulement")
    return maux


def refus():
    maux = []
    A = E.autour
    for nom, reg, mot in [("embrasse", {"embrasses": [A(3.0, 4.0)]}, u"entoure aucun"), ("embrasse", {"embrasses": [A(0.0, 2.0)]}, u"deux vantaux"),
                          ("embrasse", {"embrasses": [A(0.0, 1.0, 2.4)]}, u"trop haute"), ("embrasse", {"embrasses": [A(0.0, 1.0, 0.05)]}, u"trop basse"),
                          ("embrasse", {"embrasses": [A(0.0, 1.0), A(0.05, 0.95)]}, u"même vantail"),
                          ("trou", {"attache": "oui", "embrasses": [A(0.0, 1.8)]}, u"trouée")]:
        try:
            E.calculer(nom, R, **reg)
            maux.append("pas de refus : %s" % mot)
        except R.Refus as ex:
            if mot not in u"%s" % ex:
                maux.append(u"refus inattendu : %s" % ex)
    return maux


def main():
    from multiprocessing import Pool
    rates = 0
    for nom, f in (("corde", corde), ("refus", refus)):
        maux = f()
        rates += bool(maux)
        print("%s  %s %s" % ("RATE " if maux else "bon  ", nom, " ; ".join(maux)))
    P = Pool(3)
    for nom, reg, maux, dit in P.imap(un, CAS):
        rates += bool(maux)
        print("%s  %-14s %s : %s   %s" % ("RATE " if maux else "bon  ", nom, " ".join("%s=%s" % q for q in sorted(reg.items()) if q[0] != "embrasses"), dit, " ; ".join(maux)))
        sys.stdout.flush()
    P.close()
    v = dict(chute="simulee", finesse="leger")
    a, b = E.calculer("embrasse_seule", R, **v), E.calculer("embrasse_seule", R, **v)
    if a["mailles"][0].V != b["mailles"][0].V:
        rates += 1
        print("RATE   deux calculs, deux résultats")
    print("%d rideaux retenus, %d raté(s)" % (len(CAS), rates))
    sys.exit(1 if rates else 0)


if __name__ == "__main__":
    main()
