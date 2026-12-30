# -*- coding: utf-8 -*-
"""Mains courantes et garde-corps de l'escalier, remesurés sur la géométrie, par usage (Rhino remplacé par des doublures) :
hauteur au droit des nez, prolongements, continuité, vides entre barreaux et en pied, place laissée à la main, passage ; main
courante murale présente ou non selon le réglage ; escalier déjà posé inchangé ; volumes fermés.
Lancer : python3 -B tools/test_escalier_mains.py"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_escalier_regles as R
from test_escalier_regles import change, dire, e, ec, em, ep, et, neuf

FORMES = [ep.DROIT, ep.PALIER, ep.QUART, ep.QUART_BALANCE, ep.DEMI]
LONGUEUR = {"collectif": 1.00, "collectif_existant": 0.80, "erp": 1.20, "erp_existant": 1.00}     # entre mains courantes


def ferme(V):
    """(arêtes sans vis-à-vis, volume) d'un volume, facettes réunies aux points communs."""
    if "prisme" in V:
        A = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(V["prisme"], V["prisme"][1:] + V["prisme"][:1])) / 2.0
        return 0, abs(A) * (V["z1"] - V["z0"])
    P, Q = ec.maillage(V["faces"])
    A, vol = {}, 0.0
    for q in Q:
        q = q[:3] if q[2] == q[3] else q
        for a, b in zip(q, q[1:] + q[:1]):
            A[(a, b)] = A.get((a, b), 0) + 1
        for i in range(1, len(q) - 1):
            a, b, c = P[q[0]], P[q[i]], P[q[i + 1]]
            vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    return len([1 for (a, b), n in A.items() if A.get((b, a), 0) != n]), vol


def sur(L, p):
    """(distance en plan, hauteur) de la ligne L au plus près de p."""
    m = None
    for a, b in zip(L, L[1:]):
        d = (b[0] - a[0], b[1] - a[1])
        l = d[0] ** 2 + d[1] ** 2
        t = min(1.0, max(0.0, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / l)) if l > 1e-12 else 0.0
        x = (math.hypot(a[0] + t * d[0] - p[0], a[1] + t * d[1] - p[1]), a[2] + t * (b[2] - a[2]))
        m = x if m is None or x[0] < m[0] else m
    return m


def mesure(qui, v, r, u):
    """Remesure les deux côtés d'un escalier r réglé pour l'usage u."""
    for T in em._traces(v, r):
        q = "%s, %s (%s) : " % (qui, T["cote"], T["mode"])
        L, H = T["ligne"], v["h_mc"]
        dire(all(b[2] > a[2] - 1e-6 for a, b in zip(L, L[1:])), q + "la main courante redescend")
        for s, z, pal in T["nez"]:                                   # hauteur à l'aplomb de chaque nez, sur la ligne dessinée
            x = sur(L, ep.point_a(T["P"], T["S"], s)[0])[1] - z
            if ec.tendue(v):                                         # ligne tendue : dans la fourchette, ou le dépassement est signalé
                bas = (1.0 if pal else H) if T["mode"] == em.GC else min(0.80, H)
                trop = T["depasse"][0] if T["depasse"] else 0.0
                dire(bas - 2e-3 < x < max(1.0, H) + trop + 0.006, q + "%.3f au-dessus d'un %s" % (x, "palier" if pal else "nez"))
            elif pal or v.get("trace_quart") == ep.RAYONNANT:
                dire(x > H - 0.011, q + "%.3f au-dessus d'un palier" % x)
            else:
                dire(abs(x - H) < 0.012 and 0.80 - 1e-3 <= x <= 1.0 + 0.012, q + "%.3f au-dessus d'un nez" % x)
        for a, b, w in ((L[0], L[1], T["nez"][0][0]), (L[-1], L[-2], T["S"][-1] - T["nez"][-1][0])):
            if u in LONGUEUR or (u == "individuel" and T["mode"] == em.MURALE):
                dire(w > r["giron"] - 1e-3, q + "prolongée de %.3f, giron %.3f" % (w, r["giron"]))
                dire(abs(a[2] - b[2]) < 5e-5, q + "prolongement pas de niveau")      # un arrondi finit à un point du plan, à quelques centièmes de mm
        if T["mode"] == em.GC:
            dire(T["vide"] < 0.11 - 1e-4, q + "%.3f entre barreaux" % T["vide"])
            for p, d, z0, z1, c, s in T["pieds"]:
                dire(z1 > z0 + 0.5, q + "barreau trop court")
            P = T["pieds"]
            dire(max(math.hypot(b[0][0] - a[0][0], b[0][1] - a[0][1]) - a[4] - b[4] for a, b in zip(P, P[1:])) < 0.11, q + "vide mesuré en plan")
        else:
            x = T["axe"] - v["d_mc"] / 2.0 - T["mur"]
            dire(x > v["deg_mc"] - 1e-6, q + "%.3f derrière la main courante" % x)
            I = em.supports(v, T)
            n = [s for s in I if T["nez"][0][0] <= s <= T["nez"][-1][0]]
            dire(max([b - a for a, b in zip(n, n[1:])] or [0]) < v["ec_mc"] + 1e-6, q + "supports trop écartés")
    # passage : largeur entre murs moins ce que prennent les mains courantes dessinées
    if u in LONGUEUR and not r.get("fut"):
        x = r["largeur"] - sum(T["axe"] + v["d_mc"] / 2.0 for T in em._traces(v, r))
        dire(x > LONGUEUR[u] - 1e-3, qui + " : %.3f entre mains courantes" % x)
        dire(abs(x - em.libre(v, r)) < 1e-6 or v.get("rampe") != ec.AUCUN, qui + " : passage annoncé %.3f, mesuré %.3f" % (em.libre(v, r), x))
    for V in em.volumes(v, r):
        o, vol = ferme(V)
        dire(o == 0 and vol > 1e-9, "%s : volume %s, %d arêtes ouvertes, %.2e m3" % (qui, V["role"], o, vol))


def usages():
    for u in R.USAGES:
        for f in FORMES:
            for s in (ec.CONSTRUCTIONS[0][0], ec.LIMONS):
                v = neuf(e.GENERAL, e.TABS, forme=f, structure=s)
                v = change(change(v, forme=f), reglement=u)
                r = ep.plan(v)
                if v["contremarches"] == 0 and u in LONGUEUR:
                    v = change(v, contremarches=1)
                dire(v["mc_jour"] == em.GC and v["mc_mur"] == (em.AUCUNE if u == "individuel" else em.MURALE), "%s : proposé %s, %s" % (u, v["mc_jour"], v["mc_mur"]))
                dire(not [x for x in em.alertes(v, r) if x["nature"] in ep.BLOQUANTES], "%s, %s : %s" % (u, f, em.alertes(v, r)))
                mesure("%s, %s, %s" % (u, f, s), v, r, u)
        for rampe in (ec.JOUR, ec.DEUX):                             # rampe maçonnée : la main courante s'y fixe
            v = change(neuf(e.GENERAL, e.TABS, rampe=rampe), reglement=u)
            mesure("%s, rampe %s" % (u, rampe), v, ep.plan(v), u)
        v = change(neuf(e.GENERAL_COURBE, e.TABS_COURBE, forme=ep.COURBE, _foulee=[(0, 0), (2.8, 0), (2.8, 3.0)]), reglement=u)
        mesure("%s, ligne en L" % u, v, ep.plan(v), u)
        for typ, _n in et.TYPES:
            v = change(neuf(e.GENERAL_TREMIE, e.TABS_TREMIE, forme=ep.TREMIE, _tremie=[6.4, 5.6]), reglement=u, type_tremie=typ)
            if v["_bloque"]:
                continue
            r = ep.plan(v)
            dire(em.trace(v, r, em.JOUR) is None or not r.get("fut"), "%s, %s : main courante sur le noyau" % (u, typ))
            mesure("%s, trémie %s" % (u, typ), v, r, u)


def reglages():
    base = R.change(neuf(e.GENERAL, e.TABS), reglement="collectif")
    r = ep.plan(base)
    change = lambda v, **k: R.change(dict(v), **k)                   # le point de départ reste intact
    n = lambda v: [T["cote"] for T in em._traces(v, r)]
    dire(n(base) == ["jour", "mur"], "les deux côtés")
    for jour, mur, attendu in ((em.AUCUNE, em.MURALE, ["mur"]), (em.GC, em.AUCUNE, ["jour"]), (em.AUCUNE, em.AUCUNE, []), (em.MURALE, em.GC, ["jour", "mur"])):
        v = change(base, mc_jour=jour, mc_mur=mur)
        dire(n(v) == attendu and bool(em.volumes(v, r)) == bool(attendu), "%s, %s : %s" % (jour, mur, n(v)))
        dire((v["mc_jour"], v["mc_mur"]) == (jour, mur), "choix gardé : %s, %s" % (v["mc_jour"], v["mc_mur"]))
        if len(attendu) < 2:
            dire("à ajouter" in v["fiche"] and "art. 6.1" in v["fiche"], "retirée, elle reste à prévoir : %s" % v["fiche"])
    # posé par une version d'avant : aucune main courante, ni volume
    vieux = dict((k, x) for k, x in base.items() if k not in em.DEFAUTS)
    v = e.reprise(vieux)
    dire(v["mc_jour"] == v["mc_mur"] == em.AUCUNE and not em.volumes(v, r), "un escalier déjà posé change d'aspect")
    dire(not em.volumes(vieux, r), "un escalier déjà posé change d'aspect sans passer par la fenêtre")
    # écarts signalés, dessin gardé
    for k, cle in ((dict(h_mc=1.05), "main courante"), (dict(h_mc=0.75), "main courante"), (dict(prolonge=em.NON), "prolongement"),
                   (dict(vide_gc=0.13), "vide"), (dict(deg_mc=0.03), "dégagement"), (dict(d_mc=0.08), "section"), (dict(largeur=1.10), "passage")):
        v = change(base, **k)
        a = dict((x["regle"], x) for x in ep.alertes(v, ep.plan(v)) + em.alertes(v, ep.plan(v)))
        dire(cle in a and a[cle]["source"], "%s : écart « %s » attendu, trouvé %s" % (k, cle, sorted(a)))
        dire(all(abs(v[x] - k[x]) < 1e-9 if not isinstance(k[x], str) else v[x] == k[x] for x in k), "%s : valeur changée" % k)
        dire(em.volumes(v, ep.plan(v)), "%s : rien de dessiné" % k)
    v = change(base, h_mc=0.85)
    dire("garde-corps barreaux" in [x["regle"] for x in em.alertes(v, r)], "garde-corps à 85 cm accepté")
    dire("garde-corps barreaux" not in [x["regle"] for x in em.alertes(change(v, mc_jour=em.MURALE), r)], "85 cm refusé pour une main courante seule")
    v = change(base, forme=ep.PERRON)
    dire(not em.volumes(v, ep.plan(v)), "perron avec main courante")


if __name__ == "__main__":
    usages()
    reglages()
    print("%d contrôles, %s" % (R.essais[0], "TOUT EST BON" if not R.fautes else "%d FAUTES" % len(R.fautes)))
    sys.exit(1 if R.fautes else 0)
