# -*- coding: utf-8 -*-
"""Dessous des rampes maçonnées et des limons, hors Rhino : il prolonge la sous-face de l'escalier, sur toutes les formes.

    python3 -B tools/test_escalier_rampe.py [construction...]     (5 min, six calculs à la fois ; une construction : moins d'une minute)

L'escalier et la rampe sont maillés, puis percés par des rayons verticaux tout le long de leur bord commun. Contrôles : même hauteur des
deux côtés du bord (3 mm), ou plus bas du débord demandé ; aucun vide entre eux ; un dessous « droit » est une seule ligne, qui touche la
sous-face sans jamais monter au-dessus ; volumes fermés, avec chaque chaperon ; schéma de la fenêtre."""
from __future__ import division, print_function, absolute_import
import multiprocessing, os, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_escalier_construction as T
import escalier_construction as ec
import escalier_habillage as eh
import escalier_plan as ep

JEU = 0.003                      # écart admis entre les deux surfaces
COTES = ("gauche", "droite")


def bord(v, r, c, large, pas=5):
    """[(u, point de la rampe à 3 cm du bord commun, point de l'escalier à 3 cm de l'autre côté, s développé)] le long du côté c."""
    B = ec.Bande(r, None, ec.COLLET_PLEIN, True)
    B.pas = ec.PAS_FIN
    if c == ec.cote_jour(r, v):
        ec.poser_tour(B, r, v, large)
    pleins = B.tours[c].bouts if c in B.tours and v["rampe"] != ec.AUCUN and (B.tours[c].forme == ec.er.NOYAU or B.tours[c].creux) else ()
    tr, i = ec._bandeau(B, c, large - 0.03, large + 0.03), 0 if c == "gauche" else 1
    out = []
    for j in range(B.N * pas):
        u = (j + 0.37) / pas
        if [1 for a, b in pleins if a - 0.02 < u < b + 0.02]:              # le noyau va au sol
            continue
        q = tr(*(B.rang(u, u) + (u, u)))
        out.append((u, q[i], q[1 - i], B.s(c, u)))
    return out


def mesure(v, r, cotes, large):
    """[(côté, u, s développé, dessous de la rampe, dessous de l'escalier, dessous du premier des deux juste à côté)]."""
    L = ec.volumes(r, v)
    ap = T.cases([t for x in L if x["role"] == "appui" and "faces" in x for t in T.maille(x, True)])
    st = T.cases([t for x in L if x["role"] in ("structure", "enduit", "remplissage", "marches") for t in T.maille(x, True)])
    bas = lambda C, p: T.rayon(C, (p[0], p[1], -1.0), (0, 0, 1))
    out = []
    for c in cotes:
        for u, a, b, s in bord(v, r, c, large):
            e0, e1 = 0.0, 0.06                             # le vrai bord de la rampe, à 0,1 mm : dans un angle, il n'est pas tout à fait au calcul
            d = ec._vers(a, b)
            if bas(ap, ec._plus(a, d, 0.027)) is not None and bas(ap, ec._plus(a, d, 0.033)) is None:
                e0, e1 = 0.027, 0.033                      # presque toujours : il est là où on le calcule
            while e1 - e0 > 1e-4:
                e = (e0 + e1) / 2.0
                e0, e1 = (e, e1) if bas(ap, ec._plus(a, d, e)) is not None else (e0, e)
            p, q = ec._plus(a, d, e0 - 0.0025), ec._plus(a, d, e0 + 0.002)
            z, y, a = bas(ap, p), bas(st, p), [x for x in (bas(ap, q), bas(st, q)) if x is not None]
            out.append((c, u, s, z and z - 1.0, y and y - 1.0, min(a) - 1.0 if a else None))
    return L, out


def suit(qui, v, r, P, debord, s):
    """Le bas de la rampe est à debord sous la sous-face, partout où elle est sortie du sol."""
    n, pire = 0, (0.0, "")
    for c, u, _s, z, y, a in P:
        T.dire(z is not None, "%s : pas de rampe, %s %.2f" % (qui, c, u))
        if z is None or y is None or a is None:
            T.dire(z is None or a is not None, "%s : vide le long de la rampe, %s %.2f" % (qui, c, u))
            continue
        e = z - max(0.0, y - debord)
        if s == ec.BERCEAU and -0.04 < e < 0:              # la voûte part d'aplomb au nu de la rampe : à 2,5 mm du bord elle est déjà 3 cm plus haut
            e = 0.0
        pire = max(pire, (abs(e), "%s %.2f : %.4f au lieu de %.4f" % (c, u, z, max(0.0, y - debord))))
        n += y > 0.01
    T.dire(n > 10, "%s : %d points mesurés" % (qui, n))
    T.dire(pire[0] <= JEU, "%s : écart de %.1f mm, %s" % (qui, 1000 * pire[0], pire[1]))
    return pire[0]


def cache(qui, P):
    """Pierre à ressauts, dalles : le bas de la rampe passe au ras des arêtes les plus basses, sans que rien ne dépasse dessous."""
    E = [y - z for _c, _u, _s, z, y, _a in P if z is not None and y is not None and y > 0.01]
    T.dire(E and min(E) > -JEU, "%s : une marche dépasse sous la rampe de %.1f mm" % (qui, -1000 * min(E or [9])))
    T.dire(E and min(E) < 0.03, "%s : la rampe pend %.1f cm sous les arêtes les plus basses" % (qui, 100 * min(E or [9])))


def tendu(qui, P, debord):
    """Une seule droite le long du côté développé, sous la sous-face d'au moins debord, et de debord exactement quelque part."""
    for c in COTES:
        Q = [p for p in P if p[0] == c and p[3] is not None and p[3] > 1e-3]
        if len(Q) < 4:
            continue
        a, b = Q[0], Q[-1]
        p = (b[3] - a[3]) / (b[2] - a[2])
        e = max(abs(q[3] - a[3] - p * (q[2] - a[2])) for q in Q)
        T.dire(e < JEU, "%s, %s : le dessous droit ne l'est pas, %.1f mm" % (qui, c, 1000 * e))
        E = [q[4] - q[3] for q in Q if q[4] is not None]
        T.dire(min(E) > debord - JEU, "%s, %s : la sous-face dépasse sous la rampe de %.1f mm" % (qui, c, 1000 * (debord - min(E))))


def une(args):
    """Tous les réglages d'une forme et d'une construction : les fautes trouvées, et le nombre d'essais."""
    nom, s = args
    k, n = dict(T.FORMES)[nom], 0
    T.fautes[:] = []
    faces = (ec.DELARDEE, ec.RESSAUTS, ec.DALLES) if s == ec.PIERRE else (ec.DELARDEE,)
    for f in faces:
        base = dict(structure=s, sous_face=f)
        cas = [("rampe", dict(rampe=ec.DEUX), 0.0), ("rampe, débord", dict(rampe=ec.DEUX, debord=0.15), 0.15),
               ("rampe, dessous droit", dict(rampe=ec.DEUX, debord=0.10, forme_debord=ec.TENDU), 0.10),
               ("rampe qui tourne", dict(rampe=ec.DEUX, ligne_gc=ec.TENDUE, retour=ec.er.AUTO, mc_jour="mur"), 0.0),
               ("rampe qui tourne, débord", dict(rampe=ec.JOUR if f == ec.DELARDEE or s != ec.PIERRE else ec.DEUX, ligne_gc=ec.TENDUE, retour=ec.er.HELICE, debord=0.15), 0.15),
               ("limon", dict(limon=ec.DEUX, retombee=0.05), 0.05)]
        if nom in ("droit", "quart palier à droite", "quart balancé", "ligne courbe"):
            cas.append(("rampe à redans", dict(rampe=ec.JOUR, chaperon=ec.REDANS), 0.0))
        if s == ec.SARRASINE:
            cas.append(("rampe, brique apparente", dict(rampe=ec.DEUX, enduit=ec.APPARENTE), 0.0))
        for titre, plus, debord in cas:
            v, r = T.cas(nom, k, **dict(base, **plus))
            if ec.retenue(v, r) != s:
                continue
            qui, n = "%s, %s %s, %s" % (nom, s, f if s == ec.PIERRE else "", titre), n + 1
            jour = ec.cote_jour(r, v)
            cotes = (jour,) if v["rampe"] == ec.JOUR else COTES
            L, P = mesure(v, r, cotes, v["l_limon"] if titre == "limon" else v["ep_rampe"])
            for x in L:
                if x["role"] in ("appui", "chaperon", "structure", "enduit"):
                    T.controle(x, qui)
            if s == ec.CREMAILLERE:                      # la nervure est au milieu : rien ne touche la rampe
                continue
            if "droit" in titre:
                tendu(qui, P, debord)
            elif f != ec.DELARDEE:
                cache(qui, [(c, u, q, z + debord if z else z, y, a) for c, u, q, z, y, a in P if z is None or z > 1e-3])
            else:
                suit(qui, v, r, P, debord, s)
    return list(T.fautes), n


def reglages():
    """Un mur d'échiffre et un massif vont au sol quoi qu'on demande ; un escalier sans rampe ne change pas avec le débord ; schéma."""
    for nom in ("droit", "quart palier", "quart balancé"):
        for plus in (dict(echiffre=1), dict(structure=ec.MASSIF)):
            v, r = T.cas(nom, dict(T.FORMES)[nom], rampe=ec.DEUX, debord=0.2, forme_debord=ec.TENDU, **plus)
            v["structure"] = v.get("structure", ec.BETON)
            for x in ec.volumes(r, v):
                if x["role"] == "appui" and "faces" in x:
                    T.dire(min(p[2] for t in T.maille(x) for p in t) < 1e-6, "%s, %s : la rampe ne va pas au sol" % (nom, plus))
        v, r = T.cas(nom, dict(T.FORMES)[nom], structure=ec.SARRASINE)
        T.dire(ec.volumes(r, v) == ec.volumes(r, dict(v, debord=0.3, forme_debord=ec.TENDU)), nom + " : un débord sans rampe change l'escalier")
        v, r = T.cas(nom, dict(T.FORMES)[nom], structure=ec.BETON, rampe=ec.JOUR)
        a, b, c = [ec.fonds(dict(v, **p), r) for p in ({}, dict(debord=0.2), dict(debord=0.2, forme_debord=ec.TENDU))]
        T.dire(all(abs(y - x - 0.2) < 1e-9 for x, y in zip(a, b)) and max(c) > max(a) + 0.1, nom + " : l'échappée ne compte pas le débord")
    for plus in (dict(), dict(debord=0.2), dict(debord=0.0, forme_debord=ec.TENDU), dict(debord=0.2, forme_debord=ec.TENDU), dict(echiffre=1),
                 dict(rampe=ec.AUCUN, limon=ec.JOUR, retombee=0.1)):
        v = dict(T.BASE, forme=ep.QUART, h_marche=0.165, structure=ec.BETON, rampe=ec.DEUX)
        v.update(plus)
        d = eh.dessous_rampe(v)
        lire = lambda L, x: [za + (zb - za) * (x - xa) / (xb - xa) for (xa, za), (xb, zb) in zip(L, L[1:]) if xa <= x <= xb][0]
        E = [z - lire(d["bas"], x) for x, z in d["sous_face"]]
        T.dire(min(E) > d["debord"] - 1e-6, "schéma %s : la sous-face passe sous la rampe" % plus)
        if v.get("forme_debord") != ec.TENDU and not v["echiffre"]:
            T.dire(max(E) < d["debord"] + 1e-6, "schéma %s : le dessous ne suit pas" % plus)
        D = eh.schema_rampe(v, 470.0, 150.0)
        T.dire(D and all(-1 <= x <= 471 and -1 <= y <= 151 for p in D if p[0] != "c" for x, y in p[1]), "schéma %s : hors du cadre" % plus)
        T.dire(("debord" in [p[1] for p in D if p[0] == "c"]) == bool(plus.get("debord")), "schéma %s : cote du débord" % plus)
    T.dire(eh.schema_rampe(dict(T.BASE, structure=ec.BETON, h_marche=0.165), 470.0, 150.0) == [], "schéma sans rampe ni limon")


if __name__ == "__main__":
    t = time.time()
    sys.stdout.flush()
    reglages()
    fautes, n = list(T.fautes), 0
    C = [s for s, _l in ec.CONSTRUCTIONS if s not in (ec.LIMONS, ec.MASSIF) and (not sys.argv[1:] or s in sys.argv[1:])]
    P = multiprocessing.Pool(min(6, multiprocessing.cpu_count()))
    for f, m in P.imap_unordered(une, [(nom, s) for s in C for nom, _k in T.FORMES], 1):
        fautes, n = fautes + f, n + m
    P.close()
    print("Dessous des rampes : %d escaliers, %s en %.0f s" % (n, "%d ÉCHEC(S)" % len(fautes) if fautes else "TOUT EST BON", time.time() - t))
    sys.exit(1 if fautes else 0)
