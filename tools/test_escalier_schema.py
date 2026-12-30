# -*- coding: utf-8 -*-
"""Schéma coté de l'onglet « Marches » de l'escalier, sans Rhino : pour chaque forme, chaque construction et de 2 à 30 hauteurs,
le contour de l'élévation est fermé, ne se recoupe pas, passe par les nez de marche calculés par le moteur, et un perron
ou un massif descend d'aplomb jusqu'au sol. La cote A va du sol au dessus de la dernière marche.
Lancer : python3 -B tools/test_escalier_schema.py     (10 s)"""
import math
import os
import sys

sys.dont_write_bytecode = True
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(RACINE, "tools"), os.path.join(RACINE, "rhino"), RACINE]
import test_vignettes as TV
import faux_eto as FE

sys.meta_path.insert(0, TV.Remplacant())
FE.installer()
import gdl_core as core
import escalier as E
import escalier_construction as ec
import escalier_habillage as eh
import escalier_plan as ep

W, HT, TOL = 470.0, 150.0, 1e-6
fautes, n_cas = [], 0


def controle(ok, quoi):
    if not ok:
        fautes.append(quoi)


def valeurs(forme, plus=None):
    """Réglages par défaut de la forme, puis ceux qu'on change, mis d'accord comme dans la fenêtre."""
    s = E.spec_variante(forme)
    v = dict(core.defaults_of(s["tabs"], s["general"]), forme=forme)
    v.update(plus or {})
    for n in ["forme"] + [k for k in ("structure", "nb_hauteurs") if k in (plus or {})] + [""]:
        s["constrain"](v, n)
    return v


def aire(P):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1])) / 2.0


def _cote(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _sur(a, b, p, tol):
    """p sur le segment ab."""
    n = math.hypot(b[0] - a[0], b[1] - a[1])
    if abs(_cote(a, b, p)) > tol * max(n, 1.0):
        return False
    return -tol <= (p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1]) <= n * n + tol


def recoupes(P, tol=1e-7):
    """Paires de côtés non voisins du polygone fermé P qui se touchent ou se croisent."""
    n, out = len(P), []
    S = [(P[i], P[(i + 1) % n]) for i in range(n)]
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            (a, b), (c, d) = S[i], S[j]
            croise = _cote(a, b, c) * _cote(a, b, d) < -tol * tol and _cote(c, d, a) * _cote(c, d, b) < -tol * tol
            if croise or _sur(a, b, c, tol) or _sur(a, b, d, tol) or _sur(c, d, a, tol) or _sur(c, d, b, tol):
                out.append((i, j))
    return out


def nez_du_moteur(v, res):
    """[(abscisse le long de la foulée, niveau)] de chaque nez, refaits ici à partir des marches du moteur, et abscisse de l'arrivée."""
    h, n = res["h"], res["n"]
    if v.get("_foulee"):                     # girons égaux le long de la ligne
        L = ep._cumul(ep._nettoie(v["_foulee"]))[-1] if "longueur" not in res else res["longueur"]
        return [(k * L / (n - 1.0), (k + 1) * h) for k in range(n)], L
    # ailleurs : la foulée du moteur, dont chaque point qui monte doit être sur le nez (av_g, av_d) de la marche de ce niveau,
    # ou sur l'arrivée ; l'abscisse est la longueur parcourue le long de cette ligne
    nez = dict((mc["niveau"], (mc["av_g"], mc["av_d"])) for mc in res["marches"])
    if not res.get("perron"):                # le plancher d'arrivée est la dernière hauteur ; le palier d'un perron l'est déjà
        nez[n] = res["arrivee"]
    F, s, N = res["foulee"], 0.0, []
    for i, q in enumerate(F):
        s += math.hypot(q[0] - F[i - 1][0], q[1] - F[i - 1][1]) if i else 0.0
        if N and q[2] <= N[-1][1] + 1e-9:
            continue
        k = int(round(q[2] / h))
        if k not in nez or abs(q[2] - k * h) > 1e-9 or not _sur(nez[k][0], nez[k][1], q[:2], 1e-6):
            fautes.append("%s : point de foulée %s hors du nez de la marche %d" % (v.get("forme"), q, k))
        N.append((s, k * h))
    controle(sorted(nez) == list(range(1, n + 1)), "%s : niveaux des marches %s" % (v.get("forme"), sorted(nez)))
    return N, s


def essai(nom, v):
    global n_cas
    if v.get("_bloque"):
        return
    n_cas += 1
    res = ep.plan(v)
    pr = eh.profil(v)
    C = pr["contour"]
    # fermé : un vrai polygone, sans point doublé, d'aire non nulle, parcouru dans le sens des aiguilles d'une montre (z vers le haut)
    controle(len(C) >= 4, "%s : contour de %d points" % (nom, len(C)))
    controle(all(ep._dist(a, b) > TOL for a, b in zip(C, C[1:] + C[:1])), "%s : points doublés dans le contour" % nom)
    controle(aire(C) < -1e-4, "%s : contour d'aire %.4f (attendu : négative, un seul tenant)" % (nom, aire(C)))
    x = recoupes(C)
    controle(not x, "%s : le contour se recoupe, côtés %s" % (nom, x[:3]))
    controle(min(q[1] for q in C) > -TOL, "%s : le contour passe sous le sol" % nom)
    controle(abs(C[0][1]) < TOL and abs(C[-1][1]) < TOL, "%s : le contour ne part pas du sol ou n'y revient pas" % nom)
    # les nez du moteur
    N, fin = nez_du_moteur(v, res)
    controle(len(N) == res["n"], "%s : %d nez pour %d hauteurs" % (nom, len(N), res["n"]))
    x0 = C[0][0]
    manque = [q for q in N if not any(abs(p[0] - x0 - (q[0] - N[0][0])) < 1e-5 and abs(p[1] - q[1]) < 1e-5 for p in C)]
    controle(not manque, "%s : %d nez du moteur hors du contour, le premier %s" % (nom, len(manque), manque[:1]))
    haut = max(q[1] for q in C)
    controle(abs(haut - v["hauteur"]) < 1e-4, "%s : le contour monte à %.3f, hauteur à franchir %.3f" % (nom, haut, v["hauteur"]))
    # perron, massif : d'aplomb jusqu'au sol, et rien qu'eux
    plein = v.get("forme") == ep.PERRON or v.get("retenue") == ec.MASSIF
    if plein:
        controle(pr["plein"] and abs(C[-1][1]) < TOL and abs(C[-1][0] - C[-2][0]) < TOL and abs(C[-2][1] - haut) < TOL,
                 "%s : le massif ne descend pas d'aplomb du dessus au sol" % nom)
        sous = sum((b[0] - a[0]) * a[1] for a, b in zip(C, C[1:]) if abs(a[1] - b[1]) < TOL)     # aire sous les dessus de marche
        controle(abs(-aire(C) - sous) < 1e-6, "%s : le massif n'est pas plein sous les marches" % nom)
    else:
        controle(pr["plein"] or C[-1][0] > x0 + TOL, "%s : la sous-face revient au pied de la première marche" % nom)
    if v.get("forme") == ep.PERRON:
        controle(abs((C[-1][0] - x0) - fin) < 1e-5, "%s : le palier du perron ne va pas jusqu'à l'arrivée" % nom)
    # le dessin : le même contour, à une seule échelle, dans le cadre ; la cote A du sol au dessus
    D = eh.schema_marches(v, W, HT)
    F = [p for p in D if p[0] == "f"]
    P = F[0][1]
    controle(len(P) == len(C), "%s : le dessin n'a pas les points du contour" % nom)
    k = (max(q[0] for q in P) - min(q[0] for q in P)) / (max(q[0] for q in C) - min(q[0] for q in C))
    sol = max(q[1] for q in P)
    controle(all(abs(p[0] - P[0][0] - k * (q[0] - x0)) < 1e-3 and abs(sol - p[1] - k * q[1]) < 1e-3 for p, q in zip(P, C)),
             "%s : le dessin n'est pas le contour à l'échelle" % nom)
    controle(all(-1 <= q[0] <= W * 0.47 - 13 and -1 <= q[1] <= HT + 1 for q in P), "%s : élévation hors de sa case" % nom)
    A = [p for p in D if p[0] == "c" and p[1] == "hauteur"]
    controle(len(A) == 1 and abs(A[0][6] - sol) < 1e-3 and abs(A[0][4] - min(q[1] for q in P)) < 1e-3,
             "%s : la cote A ne va pas du sol au dessus de la dernière marche" % nom)
    for i, f in enumerate(F):
        controle(not recoupes(list(f[1]), 1e-6), "%s : le polygone %d du schéma se recoupe" % (nom, i))


ARC = [(2.0 * math.sin(a), 2.0 * (1 - math.cos(a))) for a in [math.pi * i / 24.0 for i in range(25)]]
CAS = [(f, {}, lab) for f, lab in E.FORMES_TYPES] + [
    (ep.COURBE, {"_foulee": [(0.0, 0.0), (3.0, 0.0), (3.0, 2.4)]}, "Sur une ligne brisée"),
    (ep.COURBE, {"_foulee": ARC}, "Sur un arc"),
    (ep.COURBE, {"_foulee": [(0.0, 0.0), (4.5, 0.0)]}, "Sur une droite")]
T = E.spec_variante(ep.TREMIE)
for t, lab in [p for p in T["general"] + [q for _n, ps in T["tabs"] for q in ps] if p.name == "type_tremie"][0].options:
    CAS.append((ep.TREMIE, {"_tremie": (4.6, 2.4), "type_tremie": t}, "Trémie, " + lab))
formes, sautes = set(), []
for f, plus, lab in CAS:
    for k, nom in ec.CONSTRUCTIONS:
        v = valeurs(f, dict(plus, structure=k))
        essai("%s, %s" % (lab, nom), v)
        if not v.get("_bloque"):
            formes.add(lab)
controle(len(formes) == len(CAS), "formes sans aucun escalier possible : %s" % sorted(set(c[2] for c in CAS) - formes))
# de 2 à 30 hauteurs : le défaut de la 0.5.2 (sous-face qui recoupait les marches) venait des escaliers courts
for n in range(2, 31):
    for f, h in ((ep.DROIT, 0.17), (ep.PERRON, 0.15), (ep.QUART, 0.17), (ep.DEMI, 0.17), (ep.PALIER, 0.17)):
        for k in (ec.BETON, ec.MASSIF):
            try:
                v = valeurs(f, {"hauteur": round(n * h, 4), "h_marche": h, "structure": k, "nb_hauteurs": n})
            except IndexError:               # défaut connu, hors du schéma : le contrôle des mains courantes d'un quart tournant de 2 hauteurs
                sautes.append("%s de %d hauteurs" % (f, n))
                continue
            essai("%s de %d hauteurs, %s" % (f, n, k), v)
# un escalier impossible garde un schéma : celui d'une volée droite
v = valeurs(ep.COURBE, {"_foulee": [(0.0, 0.0), (0.2, 0.0)]})
controle(v.get("_bloque"), "ligne de 20 cm : escalier accepté")
controle(not recoupes(eh.profil(v)["contour"]), "escalier impossible : contour de repli qui se recoupe")

controle(len(sautes) <= 2, "escaliers que le moteur ne sait pas régler : %s" % sautes)
print("Schéma de l'escalier : %d escaliers, %d faute(s)%s." % (n_cas, len(fautes), ", sautés : %s" % ", ".join(sorted(set(sautes))) if sautes else ""))
for x in fautes[:30]:
    print("  " + x)
sys.exit(1 if fautes else 0)
