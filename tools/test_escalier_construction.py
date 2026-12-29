# -*- coding: utf-8 -*-
"""Essais des constructions d'escalier, hors Rhino : volumes fermés, à l'endroit, bien placés, pour chaque construction et chaque forme.

    python3 -B tools/test_escalier_construction.py

Chaque volume est maillé ici, sans les fonctions du générateur autres que ses points de contrôle, puis contrôlé : chaque arête
parcourue une fois dans chaque sens, volume positif, rien sous le sol.
"""
from __future__ import division, print_function, absolute_import
import math, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rhino"))
import escalier_plan as ep
import escalier_construction as ec
import escalier_tremie as et

fautes = []


def dire(ok, quoi):
    if not ok:
        fautes.append(quoi)
        print("ÉCHEC  " + quoi)


# -- Maillage --------------------------------------------------------------------------------------
def boor(C, d, x):
    """Point d'une courbe à nœuds uniformes tenus, par l'algorithme de De Boor (x de 0 à 1)."""
    n = len(C)
    U = [0.0] * (d + 1) + [float(i) for i in range(1, n - d)] + [float(n - d)] * (d + 1)
    x *= n - d
    k = d
    while k < n - 1 and x >= U[k + 1]:
        k += 1
    D = [C[j + k - d] for j in range(d + 1)]
    for r in range(1, d + 1):
        for j in range(d, r - 1, -1):
            a = (x - U[j + k - d]) / (U[j + 1 + k - r] - U[j + k - d])
            D[j] = tuple((1 - a) * p + a * q for p, q in zip(D[j - 1], D[j]))
    return D[d]


FIN = 6


def triangle_plan(P):
    """Découpe en triangles d'un contour plan quelconque, sens direct (oreilles)."""
    A = sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P)))
    P = list(P) if A > 0 else list(P)[::-1]
    out = []
    aire = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(P) > 3:
        for i in range(len(P)):
            a, b, c = P[i - 1], P[i], P[(i + 1) % len(P)]
            if aire(a, b, c) <= 1e-12:
                if abs(aire(a, b, c)) <= 1e-12:
                    P.pop(i)
                    break
                continue
            if not any(q not in (a, b, c) and aire(a, b, q) >= -1e-12 and aire(b, c, q) >= -1e-12 and aire(c, a, q) >= -1e-12 for q in P):
                out.append((a, b, c))
                P.pop(i)
                break
        else:
            break
    if len(P) == 3:
        out.append(tuple(P))
    return out


def maille(V):
    """Triangles [(p, q, r)] d'un volume, normales vers l'extérieur."""
    T = []
    if "prisme" in V:
        z0, z1 = V["z0"], V["z1"]
        P = []
        for p in V["prisme"]:
            if not P or ep._dist(P[-1], p) > 1e-6:
                P.append(p)
        if ep._dist(P[0], P[-1]) < 1e-6:
            P.pop()
        for a, b, c in triangle_plan(P):
            T += [(a + (z1,), b + (z1,), c + (z1,)), (a + (z0,), c + (z0,), b + (z0,))]
        A = sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P)))
        for a, b in zip(P, P[1:] + P[:1]):
            if A < 0:
                a, b = b, a
            T += [(a + (z0,), b + (z0,), b + (z1,)), (a + (z0,), b + (z1,), a + (z1,))]
        return T
    for P, du, dv in V["faces"]:
        nu = nv = FIN
        Q = [[boor(L, dv, j / float(nv)) for j in range(nv + 1)] for L in P]
        G = [[boor([L[j] for L in Q], du, i / float(nu)) for i in range(nu + 1)] for j in range(nv + 1)]
        for i in range(nu):
            for j in range(nv):
                a, b, c, d = G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]
                T += [(a, b, c), (a, c, d)]
    return T


def controle(V, qui, sol=True):
    """Volume fermé et à l'endroit ; rend son volume."""
    cle = lambda p: tuple(int(round(x * 2e5)) for x in p)
    A, vol, zmin = {}, 0.0, 9.0
    for t in maille(V):
        k = [cle(p) for p in t]
        zmin = min([zmin] + [p[2] for p in t])
        a, b, c = t
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
        for x, y in zip(k, k[1:] + k[:1]):
            if x != y:
                A[(x, y)] = A.get((x, y), 0) + 1
    if "faces" in V:
        ouvertes = [e for e, n in A.items() if A.get((e[1], e[0]), 0) != n]
        dire(not ouvertes, "%s : %s ouvert (%d arêtes sur %d), ex. %s" % (qui, V["role"], len(ouvertes), len(A), [[c / 2e5 for c in p] for p in ouvertes[0]] if ouvertes else ""))
    dire(vol > 1e-6, "%s : %s, volume %.5f" % (qui, V["role"], vol))
    if sol:
        dire(zmin > -2e-3, "%s : %s descend sous le sol de %.4f" % (qui, V["role"], zmin))
    return vol


# -- Cas -------------------------------------------------------------------------------------------
BASE = dict(sens=ep.GAUCHE, hauteur=2.80, largeur=1.10, nb_hauteurs=17, giron=0.27, reglement="libre", long_palier=1.10, jour=0.20, nb_avant=0,
            ep_paillasse=0.15, ep_marche=0.04, nez=0.01, ep_contremarche=0.02, contremarches=1, h_limon=0.30, ep_limon=0.05, d_limon=0.05,
            nb_cremailleres=1, l_cremaillere=0.25, sous_face=ec.DELARDEE, recouvrement=0.04, ep_talon=0.10, ep_dalle=0.10, encastrement=0.0, deux_murs=0,
            ep_voute=0.10, fleche_mur=0.10, fleche_angle=0.25, fleche_berceau=0.6, retrait_voute=0.02, cote_jour="auto", limon=ec.AUCUN, l_limon=0.12, retombee=0.0,
            rampe=ec.AUCUN, ep_rampe=0.15, h_rampe=0.90, chaperon=ec.RAMPANT, pilier=1, echiffre=0, montees=ec.UNE)


def helice(v, r0=0.15, tour=270.0):
    """Hélice à noyau, sans passer par la trémie."""
    N, W = int(v["nb_hauteurs"]) - 1, v["largeur"]
    al = math.radians(tour) / N
    m = []
    for i in range(N):
        T = [(i + k / 3.0) * al for k in range(4)]
        ga, dr = [[(R * math.cos(t), R * math.sin(t)) for t in T] for R in (r0, r0 + W)]
        m.append(ep._marche(i + 1, "balancee", ga[0], dr[0], ga[-1], dr[-1], ga, dr))
    return dict(n=N + 1, h=v["hauteur"] / (N + 1), giron=(r0 + W / 2) * al, largeur=W, hauteur=v["hauteur"], marches=m, arrivee=(m[-1]["ar_g"], m[-1]["ar_d"]), foulee=[])


FORMES = [
    ("droit", dict(forme=ep.DROIT)), ("palier", dict(forme=ep.PALIER)), ("quart palier", dict(forme=ep.QUART)),
    ("quart palier à droite", dict(forme=ep.QUART, sens=ep.DROITE)), ("demi", dict(forme=ep.DEMI)),
    ("quart balancé", dict(forme=ep.QUART_BALANCE, trace_quart=ep.BALANCE)), ("quart rayonnant", dict(forme=ep.QUART_BALANCE)),
    ("quart balancé à droite", dict(forme=ep.QUART_BALANCE, trace_quart=ep.BALANCE, sens=ep.DROITE)),
    ("ligne en L", dict(forme=ep.COURBE, _foulee=[(0, 0), (2.4, 0), (2.4, 2.4)], foulee_g=0.0, giron_min=0.10, nb_balancement=4)),
    ("ligne courbe", dict(forme=ep.COURBE, _foulee=[(2.0 * math.sin(a / 20.0), 2.0 - 2.0 * math.cos(a / 20.0)) for a in range(0, 45)], foulee_g=0.0, giron_min=0.10, nb_balancement=4)),
    ("ligne en L balancée", dict(forme=ep.COURBE, _foulee=[(0, 0), (2.4, 0), (2.4, 2.4)], foulee_g=0.0, balancement=ep.CONTINU)),
    ("ligne en Z balancée", dict(forme=ep.COURBE, _foulee=[(0, 0), (2, 0), (2, 1.5), (4, 1.5)], foulee_g=0.0, balancement=ep.CONTINU)),
    ("hélice", None),
    ("trémie, demi balancé", dict(forme=ep.TREMIE, tremie_a=3.2, tremie_b=2.3, type_tremie=et.DEMI_JOUR)),
]


def cas(nom, k, **plus):
    v = dict(BASE)
    v.update(k or {})
    v.update(plus)
    return v, (helice(v) if k is None else ep.plan(v))


def toutes():
    vol = {}
    for nom, k in FORMES:
        for s, _lab in ec.CONSTRUCTIONS:
            plus = [dict(structure=s)]
            if s == ec.PIERRE:
                plus += [dict(structure=s, sous_face=ec.RESSAUTS), dict(structure=s, sous_face=ec.DALLES), dict(structure=s, encastrement=0.15, nez=0.0)]
            if s in (ec.BETON, ec.SARRASINE):
                plus += [dict(structure=s, limon=ec.DEUX, retombee=0.05), dict(structure=s, rampe=ec.JOUR), dict(structure=s, rampe=ec.JOUR, chaperon=ec.ARRONDI, echiffre=1, pilier=0),
                         dict(structure=s, rampe=ec.JOUR, chaperon=ec.REDANS)]
            if s == ec.CREMAILLERE:
                plus += [dict(structure=s, nb_cremailleres=2, contremarches=0)]
            for p in plus:
                qui = "%s, %s" % (nom, " ".join(str(x) for x in p.values()))
                try:
                    v, r = cas(nom, k, **p)
                    L = ec.volumes(r, v)
                except Exception as ex:
                    import traceback
                    dire(False, "%s : %r %s" % (qui, ex, traceback.format_exc().splitlines()[-3:-1]))
                    continue
                if s not in (ec.BETON, ec.LIMONS):
                    dire(L, qui + " : rien")
                vol[qui] = sum(controle(x, qui) for x in L)
    return vol


def perrons():
    for m, _lab in ec.MONTEES:
        for n in (2, 4, 7):
            v = dict(BASE, forme=ep.PERRON, montees=m, nb_hauteurs=n, hauteur=0.15 * n, giron=0.33, largeur=1.8, long_palier=1.4)
            r = ep.plan(v)
            L = ec.volumes(r, v)
            for x in L:
                controle(x, "perron %s %d" % (m, n))
            haut = max(p[2] for x in L for t in maille(x) for p in t)
            dire(abs(haut - 0.15 * n) < 1e-6, "perron %s %d : haut à %.3f" % (m, n, haut))
            dire(not [a for a in ep.alertes(v, r) if a["nature"] in ep.BLOQUANTES], "perron %s %d : refusé" % (m, n))


def profondeurs():
    """ep.dessous(), qui sert à l'échappée, ne sous-estime jamais ce qui pend sous une marche ; et rien ne dépasse des marches."""
    for nom, k in FORMES:
        if nom in ("quart rayonnant", "ligne en L"):
            continue
        for s, _lab in ec.CONSTRUCTIONS:
            if s in (ec.LIMONS, ec.MASSIF):
                continue
            for f in (ec.DELARDEE, ec.RESSAUTS, ec.DALLES) if s == ec.PIERRE else (ec.DELARDEE,):
                v, r = cas(nom, k, structure=s, sous_face=f)
                h, F = r["h"], ec.fonds(v, r)
                P = [(m, ep.contour(m)) for m in r["marches"]]
                pire = 0.0
                for x in ec.volumes(r, v):
                    for t in maille(x):
                        c = [sum(p[i] for p in t) / 3.0 for i in range(3)]
                        if c[2] < 0.05:
                            continue
                        for i, (m, q) in enumerate(P):
                            # à plus de 5 cm des arêtes : les pièces se recouvrent sous le nez de la marche
                            if all(ep._dans(q, c[0] + a, c[1] + b) for a, b in ((0.05, 0), (-0.05, 0), (0, 0.05), (0, -0.05))):
                                z = m["niveau"] * h
                                dire(c[2] < z + 1e-3, "%s, %s : dépasse la marche %d de %.3f" % (nom, s, m["niveau"], c[2] - z))
                                if not (s == ec.BETON and m["type"] == "palier"):
                                    pire = max(pire, z - c[2] - F[i])
                                break
                dire(pire < 0.05, "%s, %s %s : descend %.3f plus bas que prévu pour l'échappée" % (nom, s, f, pire))


def replis():
    v, r = cas("quart balancé", dict(FORMES)["quart balancé"], structure=ec.CATALANE)
    dire(ec.retenue(v, r) == ec.SARRASINE and "271" in ec.raison(ec.CATALANE, r), "catalane sur marches tournantes : pas refusée")
    v, r = cas("quart palier", dict(FORMES)["quart palier"], structure=ec.CATALANE)
    dire(ec.retenue(v, r) == ec.CATALANE, "catalane sur quart avec palier : refusée")
    v = dict(BASE, structure=ec.MASSIF, nb_hauteurs=25, hauteur=4.2)
    dire(ec.retenue(v, helice(v, tour=500.0)) == ec.PIERRE, "massif sous une hélice de plus d'un tour : pas refusé")
    # collet du quart balancé
    v, r = cas("quart balancé", dict(FORMES)["quart balancé"])
    c = min(ep._long(m["gauche"]) if hasattr(ep, "_long") else ep._cumul(m["gauche"])[-1] for m in r["marches"])
    dire(c >= 0.06, "quart balancé : collet de %.3f" % c)
    dire(len(r["marches"]) == int(v["nb_hauteurs"]) - 1, "quart balancé : nombre de marches")


if __name__ == "__main__":
    t = time.time()
    toutes()
    perrons()
    profondeurs()
    replis()
    print("%s en %.0f s" % ("%d ÉCHEC(S)" % len(fautes) if fautes else "TOUT EST BON", time.time() - t))
    sys.exit(1 if fautes else 0)
