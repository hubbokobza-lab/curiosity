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


def maille(V, fin=False):
    """Triangles [(p, q, r)] d'un volume, normales vers l'extérieur. fin : pas adapté à la longueur des faces (arêtes non jointives)."""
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
        nu, nv = [1 if d == 1 else max(FIN, q * (n - d)) for d, n, q in ((du, len(P), 5), (dv, len(P[0]), 3))] if fin else (FIN, FIN)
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
            if s in ec.VOUTES:
                plus += [dict(structure=s, enduit=ec.APPARENTE), dict(structure=s, ep_enduit=0.04, retrait_voute=0.0, contremarches=0)]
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
                for x in L:
                    if "faces" in x:
                        facettes(x, qui)
    return vol


def usages():
    """Quart balancé et ligne en L en ERP, où les nez se règlent sur le mur (42 cm) : volumes fermés, pour chaque construction."""
    for nom, k in (("quart ERP", dict(forme=ep.QUART_BALANCE, trace_quart=ep.BALANCE)),
                   ("L ERP", dict(forme=ep.COURBE, _foulee=[(0.0, 0.0), (2.6, 0.0), (2.6, 2.9)], balancement=ep.CONTINU))):
        for s, _lab in ec.CONSTRUCTIONS:
            v, r = cas(nom, k, structure=s, reglement="erp", largeur=1.40, nb_hauteurs=18, giron=0.289)
            for x in ec.volumes(r, v):
                controle(x, "%s, %s" % (nom, s))


def facettes(V, qui):
    """Le maillage de l'aperçu est fermé, à l'endroit, et suit le volume."""
    pts, Q = ec.maillage(V["faces"])
    A, vol = {}, 0.0
    for q in Q:
        q = [x for i, x in enumerate(q) if x != q[i - 1]]
        for x, y in zip(q, q[1:] + q[:1]):
            A[(x, y)] = A.get((x, y), 0) + 1
        for i in range(1, len(q) - 1):
            a, b, c = pts[q[0]], pts[q[i]], pts[q[i + 1]]
            vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    dire(not [e for e, n in A.items() if A.get((e[1], e[0]), 0) != n], "%s : %s, aperçu ouvert" % (qui, V["role"]))
    dire(vol > 1e-7, "%s : %s, aperçu à l'envers (%.6f)" % (qui, V["role"], vol))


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


def perce(T, o, d):
    """Distance de o au premier triangle de T dans la direction d, ou None."""
    croix = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    sc = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    mieux = None
    for a, b, c in T:
        u, w = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        p = croix(d, w)
        det = sc(u, p)
        if abs(det) < 1e-14:
            continue
        s = [o[i] - a[i] for i in range(3)]
        x, q = sc(s, p) / det, croix(s, u)
        y, t = sc(d, q) / det, sc(w, q) / det
        if x >= -1e-9 and y >= -1e-9 and x + y <= 1 + 1e-9 and t > 1e-6 and (mieux is None or t < mieux):
            mieux = t
    return mieux


PAS = 0.15             # taille des cases


def cases(T):
    """Triangles rangés par case du plan, pour ne tester que ceux que le rayon peut toucher."""
    C = {}
    for t in T:
        x0, x1, y0, y1 = [int(math.floor(f(p[i] for p in t) / PAS + e)) for i in (0, 1) for f, e in ((min, -1e-6), (max, 1e-6))]
        for i in range(x0, x1 + 1):
            for j in range(y0, y1 + 1):
                C.setdefault((i, j), []).append(t)
    return C


def rayon(C, o, d, l=0.35):
    """perce() dans les cases que traverse le rayon : une seule s'il est vertical, celles des l premiers mètres sinon."""
    n = 1 if d[2] else 12
    K = set((int(math.floor((o[0] + d[0] * l * i / 11.0) / PAS)), int(math.floor((o[1] + d[1] * l * i / 11.0) / PAS))) for i in range(n))
    return perce([t for k in K for t in C.get(k, ())], o, d)


def enduits():
    """Voûtes en brique : enduites d'office. Vu du dessous et du jour, on ne touche jamais la brique en premier ; l'enduit a son
    épaisseur, d'équerre ; la brique garde la sienne ; l'échappée en tient compte."""
    for nom, k in FORMES:
        for s in ec.VOUTES:
            v, r = cas(nom, k, structure=s)
            if ec.retenue(v, r) != s:
                continue
            qui = "%s, %s" % (nom, s)
            L = ec.volumes(r, v)
            E = [x for x in L if x["role"] == "enduit"]
            dire(len(E) == 3, "%s : %d pièces d'enduit au lieu de la sous-face et des deux rives" % (qui, len(E)))
            T = dict((role, cases([t for x in L if x["role"] == role for t in maille(x, True)])) for role in ("enduit", "structure", "remplissage", "marches"))
            jour, mini, maxi, nu, total = ec.cote_jour(r, v), 9.0, 0.0, 0, 0
            for m in r["marches"]:
                for a in (0.15, 0.5, 0.85):
                    g, d = ep._a_mi(m["gauche"], a), ep._a_mi(m["droite"], a)
                    if ep._dist(g, d) < 0.3:
                        continue
                    for w in (0.12, 0.35, 0.6, 0.88):
                        o = ec._entre(g, d, w) + (-1.0,)
                        z = dict((role, rayon(T[role], o, (0, 0, 1))) for role in T)
                        brique = min([q for q in (z["structure"], z["remplissage"]) if q is not None] or [99.0])
                        if brique < 1.001:                   # le socle, plein jusqu'au sol
                            continue
                        total += 1
                        nu += z["enduit"] is None or z["enduit"] > brique - 1e-3
                        if z["enduit"] is not None and brique < 99 and z["enduit"] > 1.001:      # sauf l'enduit debout, au bout du socle
                            mini, maxi = min(mini, brique - z["enduit"]), max(maxi, brique - z["enduit"])
                    # du jour : à mi-hauteur de l'enduit de rive
                    if a == 0.5:
                        A, B = (g, d) if jour == "gauche" else (d, g)
                        n = ec._vers(A, B)
                        if ep._cumul(m[jour])[-1] < 0.05:
                            continue
                        for z0 in (m["niveau"] * r["h"] - 0.06, m["niveau"] * r["h"] - 0.12, m["niveau"] * r["h"] - 0.20):
                            o = ec._plus(A, n, -0.05) + (z0,)
                            if z0 < 0.01:
                                continue
                            z = dict((role, rayon(T[role], o, (n[0], n[1], 0))) for role in T)
                            brique = min([q for q in (z["structure"], z["remplissage"]) if q is not None] or [99.0])
                            dire(brique > 0.3 or (z["enduit"] or 99) < brique + 1e-6, "%s : brique visible du jour, marche %d" % (qui, m["niveau"]))
            dire(total > 20 and not nu, "%s : brique visible du dessous, %d points sur %d" % (qui, nu, total))
            dire(mini > 0.014 and maxi < 0.05, "%s : enduit de %.4f à %.4f à la verticale" % (qui, mini, maxi))
            # brique apparente : pas d'enduit, même voûte, moins d'épaisseur sous les marches
            v2 = dict(v, enduit=ec.APPARENTE)
            dire(not [x for x in ec.volumes(r, v2) if x["role"] == "enduit"], qui + " : enduit sur brique apparente")
            ecart = [a - b for a, b in zip(ec.fonds(v, r), ec.fonds(v2, r))]
            dire(min(ecart) >= 0.015 - 1e-9 and max(ecart) < 0.06, "%s : l'échappée ne compte pas l'enduit (%s)" % (qui, ecart[:3]))
    for s, _lab in ec.CONSTRUCTIONS:
        if s not in ec.VOUTES:
            v, r = cas("droit", dict(FORMES)["droit"], structure=s)
            dire(not [x for x in ec.volumes(r, v) if x["role"] == "enduit"] and not ec.ep_enduit(v), s + " : enduit sans brique")


DIRECTIONS = [(x, y, z) for x in (-1, 0.13, 1) for y in (-1, 0.17, 1) for z in (-1, 0.11, 1)]


def brique_nue(L):
    """Brique visible, d'où qu'on regarde : pour chaque morceau de face d'un volume en brique, le point situé 0,3 mm devant doit être dans
    un autre volume (enduit, marche, rampe, brique voisine), ou dans un vide fermé (1 à 2 cm entre la voûte et son remplissage) d'où
    aucun rayon ne sort. Rend (aire nue en m2, un point nu)."""
    M, P, tout = [maille(x, True) for x in L], {}, {}
    for j, m in enumerate(M):
        for k, T in cases(m).items():
            P.setdefault(k, []).append((j, T))
            for t in T:                                   # rangés aussi en hauteur, pour les rayons
                z = [p[2] for p in t]
                for q in range(int(math.floor(min(z) / PAS - 1e-6)), int(math.floor(max(z) / PAS + 1e-6)) + 1):
                    tout.setdefault(k + (q,), []).append(t)
    nu, ou, vus = 0.0, None, {}
    for i, x in enumerate(L):
        if x["role"] not in ("structure", "remplissage"):
            continue
        for a, b, c in M[i]:
            u, w = [b[q] - a[q] for q in range(3)], [c[q] - a[q] for q in range(3)]
            n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
            l = math.sqrt(sum(q * q for q in n))
            if l < 2e-5:                                  # moins de 10 mm2
                continue
            # un point quelconque du triangle, hors des lignes du maillage
            o = [0.413 * a[q] + 0.291 * b[q] + 0.296 * c[q] + 0.0003 * n[q] / l for q in range(3)]
            if o[2] < 0.004:                              # posé au sol
                continue
            case = (int(math.floor(o[0] / PAS)), int(math.floor(o[1] / PAS)))
            if any(j != i and traversees(T, o) % 2 for j, T in P.get(case, ())):
                continue
            cle = tuple(int(q / 0.03) for q in o) + tuple(int(round(q / l)) for q in n)         # un point tous les 3 cm
            if cle not in vus:
                vus[cle] = any(d[0] * n[0] + d[1] * n[1] + d[2] * n[2] > 0 and sort(tout, o, d)
                               and not any(touche(m, o, d) for m in M) for d in DIRECTIONS)    # une case a pu être sautée dans un coin
            if vus[cle]:
                nu += l / 2.0
                ou = ou or tuple(round(q, 3) for q in o)
    return nu, ou


def sort(C, o, d):
    """Vrai si le rayon parti de o ne rencontre rien sur 2 m, ou touche d'abord le sol."""
    l, fait = math.sqrt(sum(q * q for q in d)), set()
    sol = -o[2] / d[2] if d[2] < 0 else 9e9
    for i in range(int(2.0 / PAS * 8)):
        t = i * PAS / 8.0 / l
        k = tuple(int(math.floor((o[q] + d[q] * t) / PAS)) for q in range(3))
        if t > sol:
            return True
        if k not in fait:
            fait.add(k)
            if touche(C.get(k, ()), o, d):
                return False
    return True


def touche(T, o, d):
    """Vrai si le rayon parti de o rencontre un triangle de T : perce(), sans la distance, écrit pour aller vite."""
    (ox, oy, oz), (dx, dy, dz) = o, d
    for (ax, ay, az), (bx, by, bz), (cx, cy, cz) in T:
        wx, wy, wz = cx - ax, cy - ay, cz - az
        px, py, pz = dy * wz - dz * wy, dz * wx - dx * wz, dx * wy - dy * wx
        ux, uy, uz = bx - ax, by - ay, bz - az
        det = ux * px + uy * py + uz * pz
        if -1e-14 < det < 1e-14:
            continue
        sx, sy, sz = ox - ax, oy - ay, oz - az
        x = (sx * px + sy * py + sz * pz) / det
        if x < -1e-9 or x > 1 + 1e-9:
            continue
        qx, qy, qz = sy * uz - sz * uy, sz * ux - sx * uz, sx * uy - sy * ux
        y = (dx * qx + dy * qy + dz * qz) / det
        if y >= -1e-9 and x + y <= 1 + 1e-9 and (wx * qx + wy * qy + wz * qz) / det > 1e-6:
            return True
    return False


def traversees(T, o):
    """Nombre de triangles de T au-dessus du point o."""
    n = 0
    for a, b, c in T:
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-14:
            continue
        x = ((o[0] - a[0]) * (c[1] - a[1]) - (o[1] - a[1]) * (c[0] - a[0])) / d
        y = ((b[0] - a[0]) * (o[1] - a[1]) - (b[1] - a[1]) * (o[0] - a[0])) / d
        n += x >= 0 and y >= 0 and x + y < 1 and a[2] + x * (b[2] - a[2]) + y * (c[2] - a[2]) > o[2]
    return n


ARC = [(2.5 - 2.502 * math.cos(math.radians(a)), 2.502 * math.sin(math.radians(a))) for a in range(0, 181, 3)]


def couvertes(formes=None):
    """Enduites, les voûtes ne montrent leur brique de nulle part : dessous, deux côtés, bout de l'arrivée, face des marches."""
    F = FORMES + [("arc, 22 hauteurs", dict(forme=ep.COURBE, _foulee=ARC, foulee_g=0.0, balancement=ep.CONTINU, largeur=1.20, nb_hauteurs=22, giron=0.365)),
                  ("droit, 3 hauteurs", dict(forme=ep.DROIT, nb_hauteurs=3, hauteur=0.5))]
    for nom, k in F:
        if formes and nom not in formes:
            continue
        for s in ec.VOUTES:
            for plus in ({}, dict(contremarches=0), dict(rampe=ec.JOUR), dict(limon=ec.DEUX)) if nom in ("palier", "quart balancé") else ({},):
                v, r = cas(nom, k, structure=s, **plus)
                if ec.retenue(v, r) != s:
                    continue
                L = ec.volumes(r, v)
                aire, ou = brique_nue(L)
                dire(aire < 1e-3, "%s, %s %s : %.4f m2 de brique visible, ex. %s" % (nom, s, plus, aire, ou))
                vu, cache = ec.volumes(r, v, ec.VU), ec.volumes(r, v, ec.CACHE)
                dire(len(vu) + len(cache) == len(L) and all(x in L for x in vu + cache), "%s, %s : l'aperçu et le reste ne font pas l'escalier" % (nom, s))
                dire(not [x for x in vu if x["role"] in ("structure", "remplissage")] and cache, "%s, %s : brique calculée pour l'aperçu" % (nom, s))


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


def part(quoi):
    """Une partie, dans son processus : rend ses fautes."""
    del fautes[:]
    nom, formes = quoi
    globals()[nom](*([formes] if formes else []))
    return list(fautes)


if __name__ == "__main__":
    import multiprocessing
    t = time.time()
    # couvertes() est de loin la plus longue : une forme par processus
    parts = [("couvertes", [nom]) for nom in [f[0] for f in FORMES] + ["arc, 22 hauteurs", "droit, 3 hauteurs"]]
    parts += [(nom, None) for nom in ("enduits", "toutes", "usages", "perrons", "profondeurs", "replis")]
    pool = multiprocessing.get_context("fork").Pool(min(6, os.cpu_count() or 1))
    total = [f for lot in pool.imap_unordered(part, parts) for f in lot]
    pool.close()
    print("%s en %.0f s" % ("%d ÉCHEC(S)" % len(total) if total else "TOUT EST BON", time.time() - t))
    sys.exit(1 if total else 0)
