# -*- coding: utf-8 -*-
"""Retournement côté jour, hors Rhino : à plat, en hélice ou sur un noyau, avec et sans rampe maçonnée (escalier_retour.py).

    python3 -B tools/test_escalier_retour.py        (1 à 2 min)

Sur le dessus de la rampe : horizontal en travers, largeur constante, aucun point confondu ni facette nulle côté jour. Main courante à la même
distance du mur en plan et à la même hauteur sous son dessus. La ligne ne redescend pas et ne fait aucune ondulation. Hauteurs dans la
fourchette ; volumes fermés ; un escalier déjà posé ne change pas ; ce que la fenêtre dit du choix fait."""
from __future__ import division, print_function, absolute_import
import math, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_escalier_construction as T
import test_escalier_ligne as L
import test_escalier_mains as M
import test_escalier_regles as R
import escalier as e
import escalier_construction as ec
import escalier_mains as em
import escalier_plan as ep
import escalier_retour as er

dire = R.dire
TOURNE = ("quart palier", "quart palier à droite", "quart balancé", "quart rayonnant", "quart balancé à droite", "ligne en L", "ligne en L balancée",
          "ligne en Z balancée", "trémie quart_palier", "trémie demi_palier", "trémie trois_volees", "trémie quatre_volees", "trémie, demi balancé")


def cas():
    F = dict(L.FORMES)
    for j in (0.0, 0.04, 0.10, 0.15, 0.20, 0.40, 0.41, 0.80):
        for sens in (ep.GAUCHE, ep.DROITE):
            yield "demi-tour, jour %.2f, %s" % (j, sens), "demi", dict(F["demi"], jour=j, sens=sens)
    for n in TOURNE:
        if n in F:
            yield n, n, F[n]


def dessus(x):
    """Rangs du dessus d'un chaperon balayé : la première face de chaque tronçon, un rang par coupe en travers."""
    for P, du, dv in x["faces"]:
        if dv != 1 and dv != 3 or len(P[0]) < 2 or ep._dist(P[0][0], P[0][-1]) < 0.1:
            continue
        n = [sum((P[1][0][a] - P[0][0][a]) * (P[0][-1][b] - P[0][0][b]) - (P[1][0][b] - P[0][0][b]) * (P[0][-1][a] - P[0][0][a]) for _k in (0,)) for a, b in ((0, 1),)][0]
        yield P, n


def rampe(qui, v, r, c, demande):
    Z, B = ec.ligne_rampe(r, v, c)
    C = B.tours.get(c)
    if not C:
        return None
    V = ec.volumes(r, v)
    for x in V:
        if x["role"] in ("appui", "chaperon", "structure"):
            o, vol = M.ferme(x)
            dire(o == 0 and vol > 1e-9, "%s : %s, %d arêtes ouvertes" % (qui, x["role"], o))
    # les coupes en travers du dessus : horizontales, de largeur constante, jamais deux au même endroit
    e0, e1, n = C.creux, v["ep_rampe"], 60
    tr, U = ec._bandeau(B, c, e0 if [t for t in C.tours if er.etroit(t)] else -0.03, e1 + 0.03), [q for x in C.bouts for q in x]
    pleins = [x for x, t in zip(C.bouts, C.tours) if Z.forme == er.NOYAU or er.etroit(t)]
    avant = None
    for i in range(B.N * n + 1):
        u = i / float(n)
        if [1 for a, b in pleins if a < u < b]:
            avant = None
            continue
        p, q = tr(None, None, u, u)
        dire(C.pieces[C._piece(C.rang(B, c, u)[1], C.large)[0]][0] == "onglet" or abs(ep._dist(p, q) - ep._dist(*tr(None, None, 0.0, 0.0))) < 1e-6, "%s : largeur du dessus au rang %.2f" % (qui, u))
        if avant:
            a, b = ep._dist(p, avant[0]), ep._dist(q, avant[1])
            dire(max(a, b) < 1e-7 or min(a, b) > 0.02 * max(a, b), "%s : dessus en éventail au rang %.2f, %.1f mm contre %.1f" % (qui, u, 1000 * min(a, b), 1000 * max(a, b)))
        avant = (p, q)
    for x in V:
        if x["role"] == "chaperon" and "faces" in x and v["chaperon"] == ec.RAMPANT:
            for P, _n in dessus(x):
                for l in P:
                    dire(max(p[2] for p in l) - min(p[2] for p in l) < 0.07 + 1e-6 and (abs(l[0][2] - l[-1][2]) < 1e-6 or ep._dist(l[0], l[-1]) < 1e-6),
                         "%s : dessus penché en travers de %.1f mm" % (qui, 1000 * abs(l[0][2] - l[-1][2])))
    # hauteurs, pente
    H, X = v["h_rampe"], Z.nez
    if Z.forme != er.NOYAU:
        trop = [(s, Z.z(s) - z) for s, z, _p in X]
        dire(min(h for _s, h in trop) > H - 2e-3, "%s : rampe à %.3f" % (qui, min(h for _s, h in trop)))
        dire(max(h for _s, h in trop) < H + 0.2 + 6e-3 or Z.depasse, "%s : rampe à %.3f, sans le dire" % (qui, max(h for _s, h in trop)))
        S = [X[0][0] + (X[-1][0] - X[0][0]) * i / 400.0 for i in range(401)]
        dire(all(Z.z(b) > Z.z(a) - 1e-7 for a, b in zip(S, S[1:])), qui + " : redescend")
        if v.get("forme") in (ep.DEMI, ep.QUART):
            infl = L.variation(Z.z, S[0], S[-1])[1]
            dire(infl <= 1, "%s : %d ondulations" % (qui, infl - 1))
        if Z.forme == er.PLAT and demande == er.AUTO:
            for t in C.tours:
                a, b = C.arcs(t, Z.e)
                dire(abs(Z.z(a) - Z.z(b)) < 1e-6, "%s : le tournant n'est pas de niveau" % qui)
    return Z, C


def main(qui, v, r, c, Z, C):
    X = em.trace(v, r, em.JOUR)
    lo, hi = X["fourchette"]
    dire(lo > 0.80 - 2e-3 and (hi < 1.0 + 6e-3 or X["depasse"]), "%s : main courante de %.3f à %.3f" % (qui, lo, hi))
    K = [p for p, _s in C.polyligne(v["ep_rampe"], 1.0, 1.0, 64)]
    d = X["axe"] - v["ep_rampe"]
    creux = [t[1] for t in C.pieces if t[0] == "onglet" and t[6] < 0]          # un angle rentrant : l'onglet est plus loin du mur que ses deux côtés
    for x, y, _z in X["ligne"]:
        q = min(ecart((x, y), a, b) for a, b in zip(K, K[1:]))
        dire(abs(q - d) < 4e-3 or [1 for o in creux if ep._dist(o, (x, y)) < 0.6 and abs(q - d) < 0.42 * d], "%s : main courante à %.1f mm du mur au lieu de %.1f" % (qui, 1000 * q, 1000 * d))
    if Z.forme != er.NOYAU:
        P, S = [p for p, _s in C.polyligne(X["axe"], 1.0, 1.0, 64)], None
        S = [s for _p, s in C.polyligne(X["axe"], 1.0, 1.0, 64)]
        for x, y, z in X["ligne"]:
            i = min(range(len(P) - 1), key=lambda i: ecart((x, y), P[i], P[i + 1]))
            l = ep._dist(P[i], P[i + 1])
            s = S[i] + (S[i + 1] - S[i]) * ((x - P[i][0]) * (P[i + 1][0] - P[i][0]) + (y - P[i][1]) * (P[i + 1][1] - P[i][1])) / (l * l)
            if Z.nez[0][0] + 1e-3 < s < Z.nez[-1][0] - 1e-3:
                h = Z.z(s) - z
                dire(abs(h - max(ec.sous_rampe(v), em.SOUS)) < 4e-3, "%s : main courante %.1f mm sous le dessus" % (qui, 1000 * h))


def ecart(p, a, b):
    l = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
    t = min(1.0, max(0.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (l or 1.0)))
    return math.hypot(a[0] + t * (b[0] - a[0]) - p[0], a[1] + t * (b[1] - a[1]) - p[1])


def formes():
    vus = {}
    for titre, nom, k in cas():
        for demande in (er.AUTO, er.PLAT, er.HELICE, er.NOYAU):
            for ou, chaperon in ((ec.JOUR, ec.RAMPANT), (ec.DEUX, ec.ARRONDI)):
                v, r = T.cas(nom, k, structure=ec.BETON, rampe=ou, chaperon=chaperon, ligne_gc=ec.TENDUE, retour=demande, mc_jour=em.MURALE,
                             mc_mur=em.AUCUNE, h_mc=0.90, reglement="collectif", pilier=0)
                v = dict(ec.DEFAUTS, **v)
                qui = "%s, %s, %s" % (titre, demande, ou)
                c = ec.cote_jour(r, v)
                x = rampe(qui, v, r, c, demande)
                if nom in ("demi", "quart palier", "quart balancé", "trémie, demi balancé"):
                    dire(x is not None, qui + " : le retournement n'est pas vu")
                if not x:
                    continue
                main(qui, v, r, c, *x)
                for y in em.volumes(v, r):
                    if "faces" in y:
                        dire(M.ferme(y)[0] == 0, qui + " : main courante ouverte")
                vus.setdefault((titre, demande), x[0].forme)
                if nom == "demi":
                    j = k["jour"]
                    if demande == er.PLAT or demande == er.AUTO and j <= 0.20:
                        dire(x[0].forme == er.PLAT, "%s : %s" % (qui, x[0].forme))
                    elif demande == er.NOYAU or demande == er.HELICE and j < 0.20:
                        dire(x[0].forme == er.NOYAU, "%s : %s" % (qui, x[0].forme))
                    else:
                        dire(x[0].forme == er.HELICE, "%s : %s" % (qui, x[0].forme))
            # garde-corps à barreaux posé sur les marches
            v, r = T.cas(nom, k, structure=ec.BETON, ligne_gc=ec.TENDUE, retour=demande, mc_jour=em.GC, mc_mur=em.AUCUNE, h_mc=0.90, reglement="collectif")
            X = em.trace(v, r, em.JOUR)
            if X and X["retour"]:
                dire(X["fourchette"][0] > 0.90 - 2e-3, "%s, %s : garde-corps à %.3f" % (titre, demande, X["fourchette"][0]))
                Q = [ep.contour(m) for m in r["marches"]]
                nus = [p for p, _d, z0, _z1, _c, s in X["pieds"] if X["nez"][0][0] < s < X["nez"][-1][0] and not [1 for q in Q if dedans(p, q)]]
                dire(not nus, "%s, %s : %d barreaux dans le vide" % (titre, demande, len(nus)))
    for (t, d), f in sorted(vus.items()):
        if d == er.AUTO:
            print("   %s : %s" % (t, er.NOM[f]))


def dedans(p, Q):
    n = 0
    for a, b in zip(Q, Q[1:] + Q[:1]):
        if ecart(p, a, b) < 2e-3:
            return True
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]):
            n += 1
    return n % 2 == 1


def reglage():
    v = R.neuf(e.GENERAL, e.TABS, forme=ep.DEMI, structure=ec.BETON, rampe=ec.JOUR)
    dire(v["retour"] == er.AUTO and "Retournement à plat" in v["note_ligne"], "un nouvel escalier tourne à plat : %s" % v["note_ligne"])
    vieux = e.reprise(dict((k, x) for k, x in v.items() if k not in ("retour", "decalage", "ligne_gc")))
    dire(vieux["retour"] == er.ANCIEN, "un escalier déjà posé garde son tournant")
    a, b = [(ep.plan(x), ec.volumes(ep.plan(x), dict(x))) for x in (vieux, dict((k, x) for k, x in v.items() if k not in ("retour", "decalage", "ligne_gc")))]
    dire(repr(a) == repr(b), "sans les réglages, la géométrie est l'ancienne")
    v = R.change(v, retour=er.HELICE)
    dire("noyau" in v["note_ligne"] and "20 cm" in v["note_ligne"], "une hélice impossible est expliquée : %s" % v["note_ligne"])
    for i in range(31):                                                  # une hélice choisie seule ne décale pas la seconde volée
        w = R.change(v, retour=er.AUTO, jour=0.10 + 0.01 * i)
        dire("en hélice" not in w["note_ligne"] or "décalée" not in w["note_ligne"], "jour %.2f : %s" % (0.10 + 0.01 * i, w["note_ligne"]))
    v = R.change(v, retour=er.AUTO, decalage=0.28)
    r = ep.plan(v)
    k = [i for i, m in enumerate(r["marches"]) if m["type"] == "palier"][0]
    dire(abs(r["marches"][k]["av_g"][0] - r["marches"][k + 1]["av_g"][0] - 0.28) < 1e-9, "décalage demandé")
    for f, vu in ((ep.DEMI, True), (ep.QUART_BALANCE, True), (ep.DROIT, False), (ep.PALIER, False)):
        w = R.change(R.neuf(e.GENERAL, e.TABS, rampe=ec.JOUR), forme=f)
        dire(("retour" not in e.sans_effet(w)) == vu, "%s : réglage %s" % (f, "replié" if vu else "montré"))


if __name__ == "__main__":
    formes()
    reglage()
    print("%d contrôles, %s" % (R.essais[0], "TOUT EST BON" if not R.fautes else "%d FAUTES" % len(R.fautes)))
    sys.exit(1 if R.fautes else 0)
