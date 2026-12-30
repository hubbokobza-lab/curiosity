# -*- coding: utf-8 -*-
"""Escalier qui s'arrête avant la fin de sa courbe, hors Rhino (escalier_arret.py).

    python3 -B tools/test_escalier_arret.py        (1 à 2 min)

Coupe à toutes les longueurs une droite, un arc, un S, un L et un Z : jamais refusé, à la bonne longueur, contremarches des deux bouts
perpendiculaires à la vraie courbe, rien ne dépasse de l'arrivée, volumes fermés. Puis les réglages : nombre de marches et giron dans Blondel
et dans le règlement, côté gardé, paliers, courbe trop courte, escalier déjà posé inchangé, pointillé dans la fenêtre."""
from __future__ import division, print_function, absolute_import
import math, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_escalier_construction as T
import test_escalier_mains as M
import test_escalier_regles as R
import escalier as e
import escalier_arret as ea
import escalier_construction as ec
import escalier_habillage as habits
import escalier_mains as em
import escalier_plan as ep

dire = R.dire
RA, RS, KS = 4.0, 3.0, math.pi * 0.45
arc = lambda s: ((RA * math.sin(s / RA), RA * (1 - math.cos(s / RA))), s / RA)


def es(s):
    if s <= RS * KS:
        return (RS * math.sin(s / RS), RS * (1 - math.cos(s / RS))), s / RS
    a = 2 * KS - s / RS
    x, y = RS * math.sin(KS), RS * (1 - math.cos(KS))
    return (2 * x - RS * math.sin(a), 2 * y - RS * (1 - math.cos(a))), a


LISSES = {"arc": (arc, RA * math.pi * 0.6), "en S": (es, 2 * RS * KS), "droite": (lambda s: ((s, 0.0), 0.0), 7.0)}
COURBES = dict((n, [f(L * i / 60.0)[0] for i in range(61)]) for n, (f, L) in LISSES.items())
COURBES.update({"en L": [(0, 0), (4.6, 0), (4.6, 4)], "en L court": [(0, 0), (2.4, 0), (2.4, 5)], "en Z": [(0, 0), (2, 0), (2, 2.5), (6, 2.5)],
                "en L à droite": [(0, 0), (3, 0), (3, -4)]})


def angle(a, b, t):
    """Écart, en degrés, entre la contremarche ab et la perpendiculaire à la direction t."""
    x = math.atan2(b[1] - a[1], b[0] - a[0]) - t + math.pi / 2
    return abs(math.degrees((x + math.pi / 2) % math.pi - math.pi / 2))


def coupes():
    for nom, P in sorted(COURBES.items()):
        for bal in (ep.CONTINU, ep.VOISINES):
            base = dict(_foulee=P, largeur=1.2, foulee_g=0.0, balancement=bal, giron_min=0.10, nb_balancement=4)
            L = ea.Trace(dict(base, nb_hauteurs=17)).long
            for cote, _l in ea.COTES:
                for i in range(40):
                    b = 2.6 + (L - 2.7) * i / 39.0
                    n = int(round(b / 0.30)) + 1
                    v = dict(base, nb_hauteurs=n, hauteur=n * 0.165, _arret=[b, cote, ea.LIBRE])
                    qui = "%s, %s, %s, %.2f m" % (nom, bal, cote, b)
                    B = ep.bloquants(v)
                    dire(not B, "%s : %s" % (qui, B))
                    if B:
                        continue
                    r = ep.plan(v)
                    m, F = r["marches"], ep._ligne(v)
                    dire(len(m) == n - 1 and abs(r["longueur"] - b) < 5e-3, "%s : %d marches, %.3f m" % (qui, len(m), r["longueur"]))
                    if nom in LISSES:                                    # la vraie courbe, calculée à part
                        f, total = LISSES[nom]
                        a = {ea.DEPART: 0.0, ea.ARRIVEE: total - b, ea.CENTRE: (total - b) / 2.0}[cote]
                        for s, x, y in ((a, "av_g", "av_d"), (a + b, "ar_g", "ar_d")):
                            q, t = f(s)
                            g, d = m[0 if x == "av_g" else -1][x], m[0 if x == "av_g" else -1][y]
                            # au point d'inflexion d'un S, la courbe n'est connue qu'à une demi-corde près
                            demi = math.degrees(total / 60.0 / RS) / 2 if nom == "en S" and abs(s - RS * KS) < 0.2 else 0.0
                            dire(angle(g, d, t) < 0.5 + demi, "%s : contremarche de biais de %.2f degrés" % (qui, angle(g, d, t)))
                            dire(ep._dist(q, ep._mil(g, d)) < 6e-3, "%s : à %.1f mm de la courbe" % (qui, 1000 * ep._dist(q, ep._mil(g, d))))
                    for x, y, p, q in (("av_g", "av_d", F[0], F[1]), ("ar_g", "ar_d", F[-2], F[-1])):
                        k = m[0 if x == "av_g" else -1]
                        dire(angle(k[x], k[y], math.atan2(q[1] - p[1], q[0] - p[0])) < 0.05, qui + " : bout de biais sur sa foulée")
                    reste = sum(ep._cumul(p)[-1] for p in ea.restes(v))
                    dire(abs(reste - (L - b)) < 0.75, "%s : reste %.2f pour %.2f" % (qui, reste, L - b))


def volumes():
    F = dict(rampe=ec.DEUX, mc_jour=em.MURALE, mc_mur=em.MURALE, pilier=0)
    for nom, P in sorted(COURBES.items()):
        for k in (dict(), dict(arret=ea.ARRIVEE), dict(arret=ea.CENTRE), dict(excedent=ea.HAUT), dict(excedent=ea.BAS)):
            for plus in (dict(), F, dict(structure=ec.LIMONS), dict(limon=ec.DEUX), dict(structure=ec.SARRASINE)):
                v = R.neuf(e.GENERAL_COURBE, e.TABS_COURBE, forme=ep.COURBE, _foulee=P, largeur=1.5, **dict(k, **plus))
                qui = "%s, %s, %s" % (nom, sorted(k.values()), sorted(plus))
                dire(not v["_bloque"], "%s : %s" % (qui, v["_bloque"]))
                if v["_bloque"]:
                    continue
                r = ep.plan(v)
                A, B = r["arrivee"]
                n = (B[1] - A[1], A[0] - B[0])
                l = math.hypot(*n)
                n = (n[0] / l, n[1] / l)
                m = r["marches"][-1]
                s = 1.0 if (A[0] - m["av_g"][0]) * n[0] + (A[1] - m["av_g"][1]) * n[1] >= 0 else -1.0
                for x in ec.volumes(r, v) + em.volumes(v, r):
                    if "faces" not in x:
                        continue
                    o, vol = M.ferme(x)
                    dire(o == 0 and vol > 0, "%s : %s ouvert" % (qui, x["role"]))
                    if nom in ("droite", "arc"):                         # rien au-delà de la dernière contremarche, sauf le prolongement
                        d = max(((p[0] - A[0]) * n[0] + (p[1] - A[1]) * n[1]) * s for q in x["faces"] for l_ in q[0] for p in l_)
                        dire(d < (0.06 if x["role"] in ("marches", "structure", "appui", "chaperon", "enduit") else r["giron"] + 0.25),
                             "%s : %s dépasse l'arrivée de %.3f" % (qui, x["role"], d))
                if k.get("excedent"):
                    p = r["marches"][-1 if k["excedent"] == ea.HAUT else 0]
                    dire(p["type"] == "palier" and ep.mesure_palier(p)[0] >= 1.5 - 1e-3, "%s : palier %s" % (qui, p["type"]))
                    dire(p["niveau"] == (r["n"] if k["excedent"] == ea.HAUT else 1), "%s : palier au niveau %d" % (qui, p["niveau"]))
                    dire(not ea.restes(v), qui + " : rien ne reste")


def reglages():
    neuf = lambda P, **k: R.neuf(e.GENERAL_COURBE, e.TABS_COURBE, forme=ep.COURBE, _foulee=P, **k)
    for nom, P in sorted(COURBES.items()):
        for u, _l, x in ep.REGLES:
            v = R.change(neuf(P, largeur=1.6), reglement=u)
            if v["_bloque"]:
                dire(False, "%s, %s : %s" % (nom, u, v["_bloque"]))
                continue
            h, g = v["hauteur"] / v["nb_hauteurs"], v["giron"]
            dire(v["_arret"] is not None, "%s, %s : l'escalier s'arrête" % (nom, u))
            dire(ep.BLONDEL[0] - 1e-3 <= 2 * h + g <= ep.BLONDEL[1] + 1e-3, "%s, %s : pas de %.3f" % (nom, u, 2 * h + g))
            if x:
                dire(h <= x["hmax"] + 1e-6 and g >= x["gmin"] - 1e-4, "%s, %s : %.3f x %.3f" % (nom, u, h, g))
            dire("non utilisés" in v["note_longueur"] and v["note_longueur"] in v["verif"], "%s : %s" % (nom, v["note_longueur"]))
    P = COURBES["arc"]
    v = neuf(P)
    d = [ep.plan(R.change(v, arret=c))["marches"] for c in (ea.DEPART, ea.ARRIVEE)]
    dire(ep._dist(ep._mil(d[0][0]["av_g"], d[0][0]["av_d"]), P[0]) < 1e-6 and ep._dist(ep._mil(d[1][-1]["ar_g"], d[1][-1]["ar_d"]), P[-1]) < 1e-6,
         "le bout gardé est celui de la courbe")
    # rien à couper : la courbe convient, ou elle est trop courte
    v = neuf([(0, 0), (4.9, 0)])
    dire(v["_arret"] is None and abs(ep.plan(v)["longueur"] - 4.9) < 1e-9, "une courbe à la bonne longueur est occupée entière")
    v = neuf([(0, 0), (3.6, 0)])
    dire(v["_arret"] is None and "trop courte de" in v["note_longueur"] and "Au plus court" in v["note_longueur"] and "allonger" in v["verif"], "trop courte : %s / %s" % (v["note_longueur"], v["verif"]))
    # nombre, giron et pas voulus : gardés quand un autre réglage change
    v = R.change(neuf(P), nb_hauteurs=18)
    v = R.change(v, largeur=1.3)
    dire(v["nb_hauteurs"] == 18 and not v["nb_auto"], "le nombre voulu est gardé : %d" % v["nb_hauteurs"])
    v = R.change(neuf(P), giron_vise=0.32)
    dire(abs(v["giron"] - 0.32) < 1e-6 and abs(ep.plan(v)["longueur"] - 0.32 * (v["nb_hauteurs"] - 1)) < 2e-3, "giron visé")
    v = R.change(neuf(P), pas_vise=0.61)
    dire(abs(2 * v["hauteur"] / v["nb_hauteurs"] + v["giron"] - 0.61) < 1e-3, "pas visé")
    v = R.change(neuf([(0, 0), (5.6, 0)]), excedent=ea.HAUT)
    dire(v["_arret"][2] == ea.LIBRE and "Pas de palier" in v["note_longueur"], "palier trop court : %s" % v["note_longueur"])
    # toute la courbe, et un escalier déjà posé : comme avant
    for nom, P in sorted(COURBES.items()):
        v = neuf(P, longueur=ea.TOUT)
        vieux = e.reprise(dict((k, x) for k, x in v.items() if k not in ("longueur", "arret", "excedent", "pas_vise", "giron_vise", "_arret", "note_longueur")))
        vieux = e.constrain(vieux, "")
        dire(vieux["longueur"] == ea.TOUT and vieux["_arret"] is None, nom + " : un escalier posé occupe toujours toute sa courbe")
        dire(repr(ep.plan(v)) == repr(ep.plan(vieux)), nom + " : même tracé")
        dire("excedent" in e.sans_effet(v) and "arret" in e.sans_effet(v), nom + " : réglages repliés")
        b = R.change(neuf(P), longueur=ea.TOUT)
        dire(b["nb_hauteurs"] == v["nb_hauteurs"] and repr(ep.plan(b)) == repr(ep.plan(v)), nom + " : passer à toute la courbe donne le même escalier")
        b = R.change(b, longueur=ea.ARRIVE)
        dire(repr(ep.plan(b)) == repr(ep.plan(neuf(P))), nom + " : revenir à l'arrêt aussi")
        for k in (dict(), dict(ligne_gc=ec.NEZ), dict(rampe=ec.JOUR, mc_jour=em.MURALE)):      # au palier d'arrivée, rien ne monte ni ne descend
            for ou in (ea.HAUT, ea.BAS):
                b = neuf(P, excedent=ou, **k)
                r = ep.plan(b)
                for T in [t for t in (em.trace(b, r, c) for c in (em.JOUR, em.MUR)) if t]:
                    mini = 0.90 if T["mode"] == em.GC else 0.80
                    dire(T["fourchette"][0] > mini - 1e-3, "%s, %s, %s : %.2f au plus bas" % (nom, ou, sorted(k), T["fourchette"][0]))
                    if ou == ea.HAUT and r.get("palier_arrivee"):
                        s0, s1 = T["nez"][-2][0], T["nez"][-1][0]
                        Z = [T["z"](s0 + (s1 - s0) * i / 10.0) - r["n"] * r["h"] for i in range(4, 11)] + [T["z"](T["S"][-1]) - r["n"] * r["h"]]
                        dire(max(Z) - min(Z) < 1e-3 and min(Z) > (1.0 if T["mode"] == em.GC else 0.80) - 1e-3, "%s, %s : palier %s" % (nom, sorted(k), Z))
    v = neuf(COURBES["arc"])
    dire("arret" not in e.sans_effet(v), "le côté d'arrêt est montré")
    n = len([p for p in habits._plan(v, 0, 0, 200, 200, ()) if p[0] == "l"])
    dire(n > 5, "le reste de la courbe est en pointillé : %d traits" % n)


if __name__ == "__main__":
    coupes()
    volumes()
    reglages()
    print("%d contrôles, %s" % (R.essais[0], "TOUT EST BON" if not R.fautes else "%d FAUTES" % len(R.fautes)))
    sys.exit(1 if R.fautes else 0)
