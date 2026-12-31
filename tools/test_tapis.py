# -*- coding: utf-8 -*-
"""Tapis, sans Rhino : formes, poils, franges, plafond de faces, même entrée même résultat, modèles sur toutes les formes, image
nouée, et surtout superposition : aucun tapis n'en traverse un autre (hauteurs comparées sur une grille).

    python3 -B tools/test_tapis.py            (tâches simultanées, moins d'une minute)
    python3 -B tools/test_tapis.py --vite     (sans les superpositions au hasard)"""
from __future__ import division, print_function
import math
import os
import random
import sys
import tempfile
import time
from collections import Counter
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import tapis_ensemble as EN
import tapis_laine as LA
import tapis_motifs as MO
import tapis_plan as PL
import tapis_trame as TR

FAUTES = []
ETOILE = [((0.7 + 0.5 * (i % 2)) * math.cos(math.pi * i / 6), (0.7 + 0.5 * (i % 2)) * math.sin(math.pi * i / 6)) for i in range(12)]
EN_L = [(-1.5, -1.0), (1.5, -1.0), (1.5, 0.2), (0.0, 0.2), (0.0, 1.4), (-1.5, 1.4)]


def verifier(ok, quoi):
    if not ok:
        FAUTES.append(quoi)
        print("  FAUTE : " + quoi)
    return ok


def saine(p, quoi):
    n = len(p["S"]) // 3
    verifier(len(p["S"]) == 3 * n and len(p["UV"]) == 2 * n and (p["N"] is None or len(p["N"]) == 3 * n), quoi + " : tableaux de tailles différentes")
    verifier(all(0 <= i < n for f in p["F"] for i in f), quoi + " : face sans sommet")
    verifier(all(v == v and abs(v) < 100 for v in p["S"]), quoi + " : coordonnée impossible")
    verifier(all(-1e-6 <= u <= 1 + 1e-6 for u in p["UV"]) or p["mat"] not in ("velours", "fond"), quoi + " : image hors du tapis")


def hauteurs(pieces, pose, haut, pas, G):
    """Relève sur une grille le point le plus haut (ou le plus bas) des pièces."""
    for p in pieces:
        S = p["S"]
        M = [pose.monde(S[3 * i], S[3 * i + 1]) + (S[3 * i + 2],) for i in range(len(S) // 3)]
        for f in p["F"]:
            for t in ((f[0], f[1], f[2]),) + (((f[0], f[2], f[3]),) if len(f) == 4 else ()):
                a, b, c = M[t[0]], M[t[1]], M[t[2]]
                d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
                if abs(d) < 1e-10:
                    continue
                for i in range(int(math.ceil(min(a[0], b[0], c[0]) / pas)), int(math.floor(max(a[0], b[0], c[0]) / pas)) + 1):
                    for j in range(int(math.ceil(min(a[1], b[1], c[1]) / pas)), int(math.floor(max(a[1], b[1], c[1]) / pas)) + 1):
                        x, y = i * pas, j * pas
                        u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
                        v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
                        if u < -1e-9 or v < -1e-9 or u + v > 1 + 1e-9:
                            continue
                        z = u * a[2] + v * b[2] + (1 - u - v) * c[2]
                        q = G.get((i, j))
                        if q is None or (z > q if haut else z < q):
                            G[(i, j)] = z
    return G


def traverse(poses, pas=0.013):
    """[(rang dessous, rang dessus, enfoncement maximal, points communs)]"""
    H, B, out = [], [], []
    for p in poses:
        q = PL.fabriquer(p.reglages, p, p.dessus)
        H.append(hauteurs(q, p, True, pas, {}))
        B.append(hauteurs(q, p, False, pas, {}))
    for i in range(len(poses)):
        for j in range(i + 1, len(poses)):
            C = [H[i][c] - B[j][c] for c in B[j] if c in H[i]]
            if C:
                out.append((i, j, max(C), len(C)))
    return out


def essai_formes():
    print("Formes, poils, bords, franges")
    for forme, pts in (("rectangle", None), ("ovale", None), ("courbe", ETOILE), ("courbe", EN_L), ("courbe", EN_L[::-1])):
        for poil in ("ras", "plat", "boucle", "brins"):
            for bord, franges, typ in (("ourlet", "deux", "nouees"), ("galon", "tous", "libres"), ("coupe", "aucune", "")):
                r = dict(forme=forme, largeur=1.2, longueur=1.7, points=pts, poil=poil, poil_hauteur=0.02, poil_densite=4000, bord=bord, franges=franges, frange_type=typ, irregularite=0.01, ondulation=0.004)
                Q = PL.fabriquer(r)
                quoi = "%s %s %s %s" % (forme, poil, bord, franges)
                for p in Q:
                    saine(p, quoi + ", " + p["nom"])
                noms = [p["nom"] for p in Q]
                verifier(("Franges" in noms) == (franges != "aucune"), quoi + " : franges")
                verifier(("Poils" in noms or "Boucles" in noms) == (poil in ("boucle", "brins")), quoi + " : poils")
                verifier(min(min(p["S"][2::3]) for p in Q) > -0.0025, quoi + " : sous le sol")
                verifier(all(PL.fabriquer(r)[k]["S"] == Q[k]["S"] for k in range(len(Q))), quoi + " : deux calculs différents")


def essai_plafond():
    print("Plafond de faces")
    for l, h, d in ((2, 3, 12000), (4, 6, 12000), (8, 10, 60000)):
        for poil in ("brins", "boucle"):
            r = dict(largeur=l, longueur=h, poil=poil, poil_densite=d, poil_hauteur=0.02)
            c, t = PL.compte(r), time.time()
            n = PL.faces(PL.brins(PL.Tapis(r)))
            verifier(n <= PL.PLAFOND * 1.03 and abs(n - c["faces"]) < 0.05 * c["faces"], "%s %dx%d : %d faces, %d annoncées" % (poil, l, h, n, c["faces"]))
            print("  %-6s %d x %d m : %6d faces (%d demandées), %.2f s" % (poil, l, h, n, c["voulus"], time.time() - t))
    verifier(not PL.brins(PL.Tapis(dict(poil="brins", affichage="ras"))), "« seulement le ras » pose des brins")


def essai_modeles(m0):
    verifier(set(MO.ORDRE) == set(MO.MODELES), "un modèle n'est pas dans l'ordre du sélecteur")
    dens = dict((c, n) for c, _l, n in LA.NOUAGES)
    for m in (m0,):
        M = MO.MODELES[m]
        for forme, l, h, pts in (("rectangle",) + M["format"] + (None,), ("rectangle", 0.8, 2.5, None), ("rectangle", 3.0, 4.0, None), ("ovale", 2.0, 2.0, None), ("courbe", 3.0, 2.4, EN_L)):
            C = PL.contour(forme, l, h, pts) if forme != "rectangle" else None
            t = time.process_time()          # temps de calcul : une machine occupée ne fait pas une faute
            D = MO.dessin(m, l, h, dens[M["densite"]], None, C)
            verifier(len(D.cases) == D.nx * D.ny and max(D.cases) < len(M["laines"]), "%s %s %gx%g : laine inconnue" % (m, forme, l, h))
            if M["peindre"] and forme == "rectangle":
                emploi = [D.cases.count(bytearray([k])) / float(len(D.cases)) for k in range(len(M["laines"]))]
                verifier(max(emploi) < 0.99, "%s %gx%g : dessin vide" % (m, l, h))
            verifier(time.process_time() - t < 6, "%s %s : %.1f s de calcul" % (m, forme, time.process_time() - t))
        verifier(bytes(MO.dessin(m, 1.6, 2.3, 60, graine=3).cases) == bytes(MO.dessin(m, 1.6, 2.3, 60, graine=3).cases), m + " : deux tirages différents")


def essai_image():
    print("Image nouée")
    n = 64
    src = bytearray()
    for j in range(n):
        for i in range(n):
            src += bytearray((255 if j < n // 2 else 0, 4 * i, 255 if i < n // 2 else 0, 255))         # B, V, R, A
    for r in (dict(), dict(rotation="90"), dict(cadrage="repeter", repetition=0.4, miroir=1), dict(cadrage="etirer"), dict(zoom=3, decal_x=1.0, decal_y=-1.0)):
        nx, ny = LA.grille(1.0, 1.5, 60)
        px = LA.lire(src, (n, n), 4 * n, (2, 1, 0, 4), LA.reperes(nx, ny, 1.0, 1.5, (n, n), r))
        for k, mel in ((2, 0.0), (8, 0.8), (40, 0.0)):
            D = LA.nouer(px, nx, ny, k, mel)
            verifier(len(D.cases) == nx * ny and len(D.laines) <= k and max(D.cases) < len(D.laines), "nouage %s, %d laines : %d" % (r, k, len(D.laines)))
    d = tempfile.mkdtemp()
    f = os.path.join(d, "t.png")
    LA.texture(D, f)
    b = open(f, "rb").read()
    verifier(b[:8] == b"\x89PNG\r\n\x1a\n" and b[-8:-4] == b"IEND", "image PNG mal écrite")
    LA.relief(D, f)
    # l'image est à l'endroit : le haut de la source est en haut du tapis, et le rouge à gauche
    D = LA.nouer(LA.lire(src, (n, n), 4 * n, (2, 1, 0, 4), LA.reperes(40, 40, 1.0, 1.0, (n, n), {})), 40, 40, 16, 0.0)
    hg, bd = D.laines[D.cases[2 * 40 + 2]], D.laines[D.cases[37 * 40 + 37]]
    verifier(hg[0] > 200 and hg[2] > 200 and bd[0] < 60 and bd[2] < 60, "image retournée")


def cas_piles(vite=False):
    ras = lambda **k: dict(dict(poil="ras", epaisseur=0.012, bord="ourlet", franges="deux", frange_longueur=0.07), **k)
    poil = lambda **k: dict(dict(poil="brins", poil_hauteur=0.022, poil_densite=5000, bord="ourlet", franges="deux", frange_type="libres", irregularite=0.012), **k)
    cas = {"trois ras": [(ras(largeur=2, longueur=3), 0, 0, 0), (ras(largeur=1.6, longueur=2.3), 0.9, 0.3, 0.12), (ras(largeur=1.2, longueur=1.7), 1.2, -0.6, -0.3)],
           "poils, ras, poils": [(poil(largeur=2, longueur=3), 0, 0, 0), (ras(largeur=1.6, longueur=2.3), 0.8, -0.3, 0.2), (poil(largeur=1.2, longueur=1.7), 0.5, 0.7, -0.15)],
           "rond sur rectangle": [(ras(largeur=2, longueur=3), 0, 0, 0), (ras(forme="ovale", largeur=1.6, longueur=1.6, franges="tous"), 0.9, 1.2, 0), (ras(forme="courbe", points=ETOILE), 0.2, 0.6, 0.4)],
           "épais": [(ras(largeur=1.5, longueur=2, epaisseur=0.04, ondulation=0.01), 0, 0, 0), (ras(largeur=1.5, longueur=2, epaisseur=0.004), 0.7, 0.5, 0.5)]}
    if not vite:
        r = random.Random(4)
        for k in range(6):
            f = lambda: (poil if r.random() < 0.4 else ras)(largeur=r.uniform(0.8, 1.6), longueur=r.uniform(1, 2.2), graine=r.randrange(99), epaisseur=r.uniform(0.005, 0.025))
            cas["hasard %d" % (k + 1)] = [(f(), r.uniform(-0.7, 0.7), r.uniform(-0.9, 0.9), r.uniform(0, 3.1)) for _i in range(4)]
    return cas


def essai_pile(nom):
    P = PL.empiler([PL.poser(*q) for q in cas_piles()[nom]])
    res = traverse(P)
    pire = max([q[2] for q in res] or [-1])
    verifier(pire <= 0.0002, "%s : un tapis en traverse un autre de %.1f mm %s" % (nom, 1000 * pire, [(q[0], q[1], round(1000 * q[2], 1)) for q in res]))
    print("  superposition %-20s %d recouvrements, jeu minimal %.1f mm" % (nom, len(res), -1000 * pire))


def essai_epaisseurs():
    ras = lambda **k: dict(dict(poil="ras", epaisseur=0.012, bord="ourlet", franges="deux", frange_longueur=0.07), **k)
    # les épaisseurs s'additionnent
    P = PL.empiler([PL.poser(ras(largeur=2 - 0.4 * i, longueur=2 - 0.4 * i, franges="aucune")) for i in range(3)])
    z = [max(PL.fabriquer(p.reglages, p, p.dessus)[0]["S"][2::3]) for p in P]
    verifier(0.012 < z[1] - z[0] < 0.018 and 0.012 < z[2] - z[1] < 0.018, "épaisseurs non additionnées : %s" % z)
    # côte à côte : rien ne monte
    P = PL.empiler([PL.poser(ras(largeur=1, longueur=1, franges="aucune"), x) for x in (0.0, 1.0, 2.05)])
    verifier(all(p.appui is None for p in P), "deux tapis bord à bord se soulèvent")
    # le pli retombe en pente douce : 25 degrés au plus sous un tapis ordinaire
    P = PL.empiler([PL.poser(ras(largeur=1, longueur=3)), PL.poser(ras(largeur=3, longueur=1))])
    A = [P[1].appui(x * 0.01, 0.0) for x in range(-150, 151)]
    verifier(max(abs(a - b) for a, b in zip(A, A[1:])) / 0.01 < math.tan(math.radians(25)), "pli trop raide")
    verifier(A[0] == 0.0 and A[-1] == 0.0, "le tapis du dessus ne revient pas au sol")


def essai_ensembles():
    print("Assemblages")
    for dis, _l in EN.DISPOSITIONS:
        for n in (2, 3, 6):
            for g in (1, 2):
                v = dict(disposition=dis, nombre=n, recouvrement=40, desordre=8, graine=g, emprise_l=4.0, emprise_h=5.0)
                for i in range(1, 7):
                    v.update({"modele_%d" % i: MO.ORDRE[i], "larg_%d" % i: 2.2 - 0.2 * i, "long_%d" % i: 3.0 - 0.25 * i})
                T = EN.placer(v)
                verifier(T == EN.placer(v), "%s : deux calculs différents" % dis)
                verifier(sorted(t["rang"] for t in T) == list(range(1, len(T) + 1)), "%s : rangs %s" % (dis, [t["rang"] for t in T]))
                P = EN.monter(T, lambda t: dict(largeur=t["largeur"], longueur=t["longueur"], forme=t["forme"], poil="ras"))
                verifier(len(T) == n or dis == "patchwork" and 1 < len(T) <= EN.MAXI_PATCH, "%s : %d tapis pour %d" % (dis, len(T), n))
                verifier(sum(len(p.dessous) for p in P) >= len(T) - 1, "%s, %d tapis, tirage %d : des tapis isolés" % (dis, n, g))
                if dis == "patchwork":
                    b = EN._boite(T)
                    verifier(b[2] - b[0] < 4.5 and b[3] - b[1] < 5.5, "patchwork hors de son emprise")
    v.update(disposition="decale", nombre=3, rang_1=3)
    verifier(EN.placer(v)[-1]["rug"] == 1, "le rang choisi n'est pas suivi")
    r = lambda t: dict(largeur=t["largeur"], longueur=t["longueur"], poil="brins", poil_densite=30000)
    verifier(sum(PL.compte(p.reglages)["faces"] for p in EN.monter(EN.placer(v), r)) <= EN.FACES_MAXI * 1.01, "ensemble au-delà du plafond de faces")


def aretes_libres(pieces):
    """Arêtes sans leur vis-à-vis : 0 pour un tissu fermé, de sens cohérent."""
    E = Counter()
    for p in pieces:
        cle = lambda i, S=p["S"]: tuple(round(x, 5) for x in S[3 * i:3 * i + 3])
        for f in p["F"]:
            q = [cle(i) for i in f]
            q = [a for i, a in enumerate(q) if a != q[i - 1]]
            for i in range(len(q)):
                E[(q[i - 1], q[i])] += 1
    return sum(1 for (a, b), n in E.items() if E.get((b, a), 0) != n)


def vague(a, k):
    """Grille de points d'une surface qui ondule, 6 x 6 m."""
    return [(x * 0.2 - 3, y * 0.2 - 3, a * math.sin(k * x * 0.2) * math.cos(0.8 * k * y * 0.2)) for y in range(31) for x in range(31)]


def essai_surfaces():
    print("Surfaces : trous et ondulations")
    P = [(-1.5, -1.0), (1.5, -1.0), (1.5, 0.2), (0.4, 1.0), (-1.5, 1.0)]
    r, tours = random.Random(3), 0
    relief, raison = PL.relever(vague(0.06, 2.0), 31, P)
    verifier(relief is not None, "ondulation douce refusée : %s" % raison)
    R = PL.Relief(relief)
    verifier(max(abs(R(x, y) - z) for x, y, z in vague(0.06, 2.0) if PL.dedans(P, x, y)) < 0.003, "relief mal relevé")
    for a, k, mot in ((0.3, 2.0, "pente"), (0.03, 8.0, "plie")):
        raison = PL.relever(vague(a, k), 31, P)[1]
        verifier(raison is not None and mot in raison, "surface %s, %s : %s" % (a, k, raison))
    for essai in range(40):
        T = []
        for _q in range(r.randint(1, 5)):
            x, y, d = r.uniform(-1.3, 1.1), r.uniform(-0.8, 0.6), r.uniform(0.03, 0.35)
            if PL.dedans(P, x, y) and PL.proche(P, x, y)[0] > d + 0.1 and all(math.hypot(x - a, y - b) > d + c + 0.1 for a, b, c in T):
                T.append((x, y, d))
        n = r.choice((4, 7, 24))
        q = dict(forme="courbe", largeur=3, longueur=2, points=P, epaisseur=0.012, bord=("coupe", "ourlet", "galon")[essai % 3], galon=0.03,
                 trous=[[(x + d * math.cos(2 * math.pi * i / n), y + d * math.sin(2 * math.pi * i / n)) for i in range(n)] for x, y, d in T], relief=relief if essai % 2 else None)
        t = PL.Tapis(q)
        Q = PL.piece_corps(t)
        verifier(aretes_libres(Q) == 0, "trous %d : tissu ouvert" % essai)
        court = min(math.sqrt(sum((p["S"][3 * f[i] + k] - p["S"][3 * f[i - 1] + k]) ** 2 for k in range(3))) for p in Q for f in p["F"] for i in range(len(f)))
        verifier(court > 1e-5, "trous %d : une arête de %.4f mm, Rhino refuserait le maillage" % (essai, 1000 * court))
        if q["bord"] == "coupe":
            s = sum(PL.aire([Q[0]["S"][3 * i:3 * i + 2] for i in f]) for f in Q[0]["F"])
            verifier(abs(s - t.aire()) < 1e-3, "trous %d : %.4f m2 de tissu pour %.4f" % (essai, s, t.aire()))
        if essai < 8:
            q.update(poil="brins", poil_densite=6000, poil_hauteur=0.015, poil_inclinaison=0, poil_desordre=0.0)
            for p in PL.fabriquer(q):
                if p["nom"] == "Poils":
                    saine(p, "surface %d" % essai)
                    verifier(not any(PL.dedans(H, p["S"][i], p["S"][i + 1]) for H in q["trous"] for i in range(18, len(p["S"]), 21)), "surface %d : des poils dans un trou" % essai)
        tours += len(T)
    print("  40 surfaces, %d trous" % tours)


def essai_laines():
    print("Poils par laine")
    D = MO.dessin("damier", 1.0, 1.0, 60, reglages=dict(largeurs="0.5", hauteurs="0.5"))
    q = dict(largeur=1.0, longueur=1.0, poil="brins", poil_densite=20000, poil_hauteur=0.015, bord="coupe", _noeuds=(D.nx, D.ny))
    seul, lots = PL.brins(PL.Tapis(q)), PL.brins(PL.Tapis(dict(q, _cases=(D.nx, D.ny, D.cases))))
    verifier(len(seul) == 1 and PL.faces(seul) == PL.faces(lots) and len(lots) == 2, "poils par laine : %d pièces" % len(lots))
    for p in lots:                         # les pieds d'une laine sont dans ses carreaux (en haut à gauche et en bas à droite pour l'une)
        cote = Counter((p["UV"][i] < 0.5) == (p["UV"][i + 1] < 0.5) for i in range(12, len(p["UV"]), 14))
        verifier(min(cote.values()) == 0 if len(cote) > 1 else True, "laine %s mal rangée : %s" % (p["laine"], cote))
    N = seul[0]["N"]
    haut = sum(N[2::3]) / (len(N) // 3)
    verifier(haut > 0.9, "les poils ne prennent pas la lumière du tapis (normale verticale à %.2f)" % haut)


def essai_trame():
    """Le damier d'un tapis a exactement la trame d'un mur-rideau : mêmes divisions, mêmes décalages, mêmes types."""
    print("Motifs réglables")
    MT, n = TR.MT, 0
    for motif in ("damier", "losanges", "cercles", "rayures"):
        for ry in ("", "alterne", "progressif", "aleatoire", "proportions"):
            for du, dv in ((0.0, 0.0), (0.5, 0.0), (0.0, 1.0 / 3.0), (0.4, 0.4)):
                for tourne in (0, 1):
                    r = dict(largeurs="25, 15", hauteurs="20", _metre=0.01, marge=0.1, permuter=tourne, rythme_u=ry, rythme_v=ry, mini_u=40, maxi_u=160, mini_v=40, maxi_v=160, plancher_u=0.05,
                             plancher_v=0.05, tirage_u=3, decalage_u=du, decalage_v=dv, alternance="damier", alternance_suite="A, B, C", figure=100)
                    M = TR.mailles(r, motif, 2.0, 3.0)
                    s = sum((c[4] - c[2]) * (c[5] - c[3]) for c in M)
                    verifier(abs(s - 1.8 * 2.8) < 1e-6, "%s %s %s %s : les mailles couvrent %.3f m2" % (motif, ry, du, dv, s))
                    verifier(min(min(c[4] - c[2], c[5] - c[3]) for c in M) > 0.009, "%s %s : maille trop étroite" % (motif, ry))
                    verifier(set(t for _P, t in TR.figures(r, motif, 2.0, 3.0)) <= set(MT.types(r)), motif + " : laine inconnue")
                    n += 1
    a = [c[2:] for c in TR.mailles(dict(largeurs="25", hauteurs="25", _metre=0.01), "damier", 2.0, 3.0)]
    b = [c[2:] for c in TR.mailles(dict(largeurs="0.25", hauteurs="0.25"), "damier", 2.0, 3.0)]
    verifier(len(a) == 96 and max(abs(x - y) for p, q in zip(a, b) for x, y in zip(p, q)) < 1e-9, "damier de 25 cm dans deux unités : %d et %d mailles" % (len(a), len(b)))
    for p in (0, 60, 250):                 # chevrons : tout est couvert, une fois
        for tourne in (0, 1):
            F = TR.figures(dict(largeurs="0.3", hauteurs="0.1", pente=p, alternance="v", alternance_suite="A, B, C", permuter=tourne), "chevrons", 2.0, 3.0)
            verifier(abs(sum(abs(PL.aire(P)) for P, _t in F) - 6.0) < 1e-6, "chevrons, pente %d : %.3f m2" % (p, sum(abs(PL.aire(P)) for P, _t in F)))
    for l, h in ((1.0, 1.0), (4.0, 6.0), (8.0, 10.0)):      # net à toute taille : un nœud de 8 mm au plus sur 8 x 10 m, de 4 mm sur 4 x 6
        D = MO.dessin("damier", l, h, 280)
        verifier(l / D.nx <= 0.001 * max(4.0, l), "damier %g x %g : nœuds de %.1f mm" % (l, h, 1000 * l / D.nx))
    print("  %d trames" % n)


def tache(q):
    del FAUTES[:]
    q[0](*q[1:])
    sys.stdout.flush()
    return list(FAUTES)


if __name__ == "__main__":
    t = time.time()
    T = [(essai_pile, n) for n in sorted(cas_piles("--vite" in sys.argv))] + [(essai_modeles, m) for m in MO.ORDRE]
    T += [(essai_formes,), (essai_plafond,), (essai_image,), (essai_epaisseurs,), (essai_ensembles,), (essai_surfaces,), (essai_laines,), (essai_trame,)]
    bassin = Pool(6)
    FAUTES = [f for L in bassin.map(tache, T, 1) for f in L]
    bassin.close()
    print("%s (%.0f s)" % ("%d faute(s)" % len(FAUTES) if FAUTES else "Tapis : tout est bon", time.time() - t))
    sys.exit(1 if FAUTES else 0)
