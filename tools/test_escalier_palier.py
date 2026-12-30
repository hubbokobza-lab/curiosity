# -*- coding: utf-8 -*-
"""Paliers, hors Rhino : aussi larges et aussi profonds que l'escalier est large, partout, et bords alignés.

    python3 -B tools/test_escalier_palier.py          (1 à 2 min)

Contrôles : le palier suit la largeur dans la fenêtre, sauf longueur fixée ; il est mesuré en plan, de nu à nu des murs puis entre rampes et
limons ; ses bords prolongent ceux des volées ; une largeur sous le minimum est signalée, pas agrandie ; un escalier déjà posé."""
from __future__ import division, print_function, absolute_import
import os, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes
test_vignettes.entrees()                                   # doublures de Rhino, pour la fenêtre (escalier.constrain)
import test_escalier_construction as T
import escalier as e
import escalier_construction as ec
import escalier_plan as ep
import escalier_tremie as et

fautes, essais = [], [0]


def dire(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)
        print("ÉCHEC ", texte)


def ecart(p, L):
    """Distance d'un point à une ligne brisée."""
    d = []
    for a, b in zip(L, L[1:]):
        n = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
        t = min(1.0, max(0.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / n)) if n > 1e-12 else 0.0
        d.append(ep._dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))))
    return min(d or [9.0])


def mesures(m):
    """(largeur, profondeur) d'un palier : la ligne où l'on arrive, et la distance de cette ligne au fond."""
    return ep._dist(m["av_g"], m["av_d"]), ep.mesure_palier(m)[0]


def controler(qui, r, prof=None):
    """Chaque palier du plan r : largeur et profondeur, et bords communs avec les marches d'avant et d'après."""
    W, M, n = r["largeur"], r["marches"], 0
    W0 = ep._dist(M[0]["av_g"], M[0]["av_d"])                # largeur dessinée d'une volée
    for i, m in enumerate(M):
        for c in ("av", "ar"):
            dire(abs(ep._dist(m[c + "_g"], m[c + "_d"]) - W0) < 1e-6, "%s : marche %d, %.3f de large pour %.3f" % (qui, i + 1, ep._dist(m[c + "_g"], m[c + "_d"]), W0))
        if i:
            for c in ("g", "d"):
                dire(ep._dist(M[i - 1]["ar_" + c], m["av_" + c]) < 1e-6, "%s : décrochement entre les marches %d et %d" % (qui, i, i + 1))
        if m["type"] != "palier":
            continue
        n += 1
        L, P = mesures(m)
        dire(abs(P - (prof or W0)) < 1e-6, "%s : palier profond de %.3f pour %.3f" % (qui, P, prof or W0))
        sens = lambda a, b: ((b[0] - a[0]) / max(ep._dist(a, b), 1e-9), (b[1] - a[1]) / max(ep._dist(a, b), 1e-9))
        for c, k, j in (("gauche", 0, i - 1), ("droite", 0, i - 1), ("gauche", -1, i + 1), ("droite", -1, i + 1)):
            if not 0 <= j < len(M) or len(m[c]) < 2:
                continue
            a = sens(*(m[c][:2] if k == 0 else m[c][-2:]))
            b = sens(*(M[j][c][-2:] if k == 0 else M[j][c][:2]))
            if c == ("gauche" if ep._longueur(m["gauche"]) > ep._longueur(m["droite"]) else "droite") or ep.mesure_palier(m)[1]:
                dire(a[0] * b[0] + a[1] * b[1] > 1 - 1e-9, "%s : le bord %s du palier ne prolonge pas la volée" % (qui, c))
    return n


def nu(qui, r, v):
    """Entre rampes ou limons : le nu de ce qui est posé reste à la même distance du bord sur la volée et sur le palier."""
    B = ec.Bande(r, None, ec.COLLET_PLEIN, True)
    B.pas = ec.PAS_FIN
    large = v["ep_rampe"]
    for i, c in enumerate(("gauche", "droite")):
        if v["rampe"] == ec.AUCUN or v["rampe"] == ec.JOUR and c != ec.cote_jour(r, v):
            continue
        tr = ec._bandeau(B, c, 0.0, large)
        L = [q for m in r["marches"] for q in m[c]]
        L = [q for k, q in enumerate(L) if k == 0 or ep._dist(q, L[k - 1]) > 1e-9]
        for j in range(B.N * 8 + 1):
            u = j / 8.0
            p = tr(*(B.rang(u, u) + (u, u)))[1 - i]
            d = ecart(p, L)
            coin = min(ep._dist(p, q) for q in L) < 1.45 * large         # au coin du jour, la rampe tourne à angle vif : sa diagonale
            dire(-6e-3 < d - large < (0.42 * large if coin else 6e-3), "%s : %s, rang %.2f, nu à %.4f du bord pour %.3f" % (qui, c, u, d, large))


def neuf(**regle):
    v = dict((p.name, p.default) for p in e.GENERAL + [p for _t, L in e.TABS for p in L] if p.kind != "title")
    v = e.constrain(v, "")
    for k, x in regle.items():
        v[k] = x
        v = e.constrain(v, k)
    return v


def fenetre():
    """Ce que fait la fenêtre quand on change la largeur, la longueur du palier, l'usage."""
    for f in (ep.PALIER, ep.DEMI, ep.QUART):
        for u in ("libre", "individuel", "collectif", "erp"):
            v = neuf(forme=f, reglement=u)
            for W in (0.80, 1.00, 1.40, 1.80, 1.20):
                v["largeur"] = W
                v = e.constrain(v, "largeur")
                qui = "%s, %s, %.2f" % (f, u, W)
                dire(v["largeur"] == W and v["palier_auto"] == 1, qui + " : la largeur ou le réglage a changé seul")
                r = ep.plan(v)
                dire(controler(qui, r) == 1, qui + " : palier absent")
                court = [x for x in ep.alertes(v, r) if x["regle"] == "palier"]
                dire(bool(court) == (f == ep.PALIER and W <= 1.0 and u != "libre"), "%s : signalement %s" % (qui, court))
                if court:
                    dire("palier trop court" in v["verif"], qui + " : pas dit dans la fenêtre")
        if f == ep.QUART:
            continue
        v = neuf(forme=f, long_palier=1.75)
        dire(v["palier_auto"] == 0 and v["long_palier"] == 1.75, f + " : longueur fixée, gardée")
        v["largeur"] = 1.5
        v = e.constrain(v, "largeur")
        controler(f + ", fixée", ep.plan(v), 1.75)
        v["palier_auto"] = 1
        v = e.constrain(v, "palier_auto")
        dire(v["long_palier"] == 1.5, f + " : retour à la largeur, %.2f" % v["long_palier"])
    # au-delà de 25 marches : le palier ajouté a la largeur de l'escalier, et se signale s'il est trop court
    for W, trop in ((1.0, True), (1.4, False)):
        v = neuf(reglement="erp_existant", largeur=W, hauteur=4.8)
        dire(v["forme"] == ep.PALIER and v["long_palier"] == v["largeur"] == W, "palier ajouté : %s %.2f pour %.2f" % (v["forme"], v["long_palier"], W))
        dire(("palier trop court" in v["verif"]) == trop, "palier ajouté, %.2f : %s" % (W, v["verif"]))
    # perron
    v = neuf(forme=ep.PERRON, largeur=2.2)
    dire(v["long_palier"] == 2.2, "perron : palier de %.2f pour 2,20" % v["long_palier"])
    controler("perron", ep.plan(v))
    # déjà posé : rien ne bouge sans la fenêtre ; à la réouverture, 1,20 m suit la largeur, une autre longueur est gardée
    vieux = dict((k, x) for k, x in neuf(forme=ep.DEMI, largeur=1.6).items() if k not in ("palier_auto", "_propose_long_palier"))
    for L, attendu in ((1.20, 1.6), (1.6, 1.6), (2.0, 2.0)):
        w = dict(vieux, long_palier=L)
        dire(abs(mesures([m for m in ep.plan(w)["marches"] if m["type"] == "palier"][0])[1] - L) < 1e-9, "déjà posé, %.2f : redessiné autrement" % L)
        dire(e.constrain(e.reprise(w), "")["long_palier"] == attendu, "déjà posé, %.2f : rouvert à %.2f" % (L, e.constrain(e.reprise(w), "")["long_palier"]))


def rampes():
    """Bords, rampes et limons : même nu sur la volée et le palier, pour chaque forme et chaque côté."""
    for f in (ep.PALIER, ep.QUART, ep.DEMI):
        for sens in (ep.GAUCHE, ep.DROITE):
            for W in (0.9, 1.3, 2.0):
                for rampe in (ec.AUCUN, ec.JOUR, ec.DEUX):
                    v = dict(T.BASE, forme=f, sens=sens, largeur=W, rampe=rampe, palier_auto=1)
                    r = ep.plan(v)
                    controler("%s %s %.1f" % (f, sens, W), r)
                    nu("%s %s %.1f, rampe %s" % (f, sens, W, rampe), r, v)


def tremies():
    """Toutes les formes à palier dans une trémie, passage proposé ou fixé."""
    vus = {}
    for a, b in ((4.0, 3.0), (3.0, 4.0), (4.5, 3.5), (5.0, 4.0), (3.6, 3.6), (5.2, 3.1), (6.0, 5.0)):
        for typ in (et.QUART_P, et.DEMI_P, et.TROIS, et.QUATRE):
            for u in ("libre", "collectif", "erp"):
                for plus in (dict(), dict(largeur=0.95, largeur_auto=0), dict(sens=ep.DROITE), dict(jeu=0.03)):
                    v = dict(T.BASE, forme=ep.TREMIE, tremie_a=a, tremie_b=b, _tremie=(a, b), type_tremie=typ, reglement=u, **plus)
                    try:
                        r = ep.plan(v)
                    except et.Impossible:
                        continue
                    qui = "trémie %s x %s, %s, %s %s" % (a, b, typ, u, plus)
                    k = controler(qui, r)
                    vus[typ] = vus.get(typ, 0) + (k > 0)
                    X, Y = [[p[i] for m in r["marches"] for p in ep.contour(m)] for i in (0, 1)]
                    dire(r["sortie"] > 1e-3 or min(X) > -1e-6 and max(X) < a + 1e-6 and min(Y) > -1e-6 and max(Y) < b + 1e-6, qui + " : sort de la trémie")
                    if "largeur" in plus:
                        dire(r["largeur"] == 0.95, qui + " : passage fixé, changé")
    dire(len(vus) == 4 and min(vus.values()) > 10, "trémies : %s" % vus)


if __name__ == "__main__":
    t = time.time()
    fenetre()
    rampes()
    tremies()
    print("Paliers : %d contrôles, %s en %.0f s" % (essais[0], "%d ÉCHEC(S)" % len(fautes) if fautes else "TOUT EST BON", time.time() - t))
    sys.exit(1 if fautes else 0)
