# -*- coding: utf-8 -*-
# ruff: noqa: F821  (noms définis par le fichier exécuté au-dessus : banc.py ou lien_annuler.py)
"""Coussin et forme déplacés, ensemble ou l'un sans l'autre, seuls, empilés ou sur un meuble. Suite de lien_annuler.py (outil « coussin-deplace »), qui
fournit le document, le geste, Ctrl+Z et Ctrl+Maj+Z : essai() les vérifie deux fois à chaque geste. La place attendue est écrite ici, et le coussin
refait est comparé à un coussin calculé à neuf au même endroit."""
import math
import gdl_coussin as CO

REGLAGES = CO.spec()
REGLAGES = dict(core.defaults_of(REGLAGES["tabs"], REGLAGES["general"]), finesse="legere")
trouve = lambda i: doc.Objects.FindId(i)
tourne = lambda a, x, y: rg.Transform.Rotation(math.radians(a), rg.Vector3d.ZAxis, pt(x, y))
echelle = lambda s, x, y: rg.Transform.Scale(pt(x, y), s)
forme = lambda x, y, z, a=.5, b=.4: doc.Objects.AddCurve(ligne((x, y, z), (x + a, y, z), (x + a, y + b, z), (x, y + b, z), (x, y, z)))


def poses(formes, support):
    T, ko = CO.taches_de(doc, [trouve(i) for i in formes], support if support in (CO.SOL, CO.SANS) else [trouve(i) for i in support], REGLAGES)
    r = CO.executer(doc, T, False)
    verifie(not ko and len(r["faits"]) == len(formes), u"pose refusée")
    return dict((str(s), i) for s, i in zip(r["sources"], r["faits"]))


def centre(i):
    """Milieu de la boîte du coussin en plan, et son point bas (m)."""
    b = boite(trouve(i).Geometry)
    return (b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2]


def bouge(ids, xf):
    def f():
        for i in ids:
            doc.Objects.Transform(i, xf, True)
    return f


def est_a(nom, i, x, y, z=None):
    c = centre(i)
    verifie(abs(c[0] - x) < .012 and abs(c[1] - y) < .012 and (z is None or abs(c[2] - z) < .012),
            u"%s : le coussin est à (%.3f, %.3f, %.3f) au lieu de (%.3f, %.3f%s)" % (nom, c[0], c[1], c[2], x, y, "" if z is None else ", %.3f" % z))


def comme_neuf(nom, L):
    """L : [(forme, coussin)] du plus bas au plus haut, sans écart ; les mêmes réglages posés à neuf donnent la même boîte."""
    T = []
    for f, i in L:
        C, R, _a = CO.lire_forme(doc, trouve(f).Geometry)
        T.append(dict(CO._reglages(trouve(i)), contour=C, repere=R))
    S_ = CO.Supports(doc, T, [i for _f, i in L])
    for (f, i), v in zip(L, T):
        res = CO.calculer(v, S_)
        S_.ajouter(res)
        a = [g(p[j] for p in res["points"]) for g in (min, max) for j in range(3)]
        d = max(abs(p - q) for p, q in zip(a, boite(trouve(i).Geometry)))
        verifie(d < .006, u"%s : à %.0f mm d'un coussin posé à neuf" % (nom, 1000 * d))


def tournee(c, a, x, y):
    a = math.radians(a)
    return x + (c[0] - x) * math.cos(a) - (c[1] - y) * math.sin(a), y + (c[0] - x) * math.sin(a) + (c[1] - y) * math.cos(a)


sol = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(pt(-9, -9, -.2), pt(9, 9, 0))).ToBrep())

# --- un coussin et sa forme
F = {}
geste(lambda: F.update(f=forme(0, 0, .3)))
geste(lambda: F.update(c=poses([F["f"]], [sol])[str(F["f"])]))
f, c = F["f"], F["c"]
z0 = centre(c)[2]
est_a(u"posé", c, .25, .2)

essai(u"forme et coussin déplacés ensemble", bouge([c, f], va(2, 1)))
est_a(u"déplacés ensemble", c, 2.25, 1.2, z0)
comme_neuf(u"déplacés ensemble", [(f, c)])
essai(u"forme puis coussin, encore ensemble", bouge([f, c], va(-1, 0)))
est_a(u"encore ensemble", c, 1.25, 1.2, z0)

essai(u"tournés ensemble", bouge([c, f], tourne(35, 0, 0)))
x, y = tournee((1.25, 1.2), 35, 0, 0)
est_a(u"tournés ensemble", c, x, y, z0)
comme_neuf(u"tournés ensemble", [(f, c)])
essai(u"agrandis ensemble", bouge([c, f], echelle(1.3, x, y)))
est_a(u"agrandis ensemble", c, x, y, z0)
comme_neuf(u"agrandis ensemble", [(f, c)])

essai(u"forme seule déplacée", bouge([f], va(1, 0)))
est_a(u"forme seule déplacée", c, x + 1, y, z0)
comme_neuf(u"forme seule déplacée", [(f, c)])
essai(u"forme seule tournée", bouge([f], tourne(20, x + 1, y)))
est_a(u"forme seule tournée", c, x + 1, y, z0)

# le coussin seul : il reste où on l'a mis, puis garde cet écart avec sa forme
geste(lambda: doc.Objects.Replace(f, ligne((0, 0, .3), (.5, 0, .3), (.5, .4, .3), (0, .4, .3), (0, 0, .3))))
est_a(u"forme redessinée", c, .25, .2, z0)
essai(u"coussin seul déplacé", bouge([c], va(.6, .1)), 0)
est_a(u"coussin seul déplacé", c, .85, .3)
essai(u"puis forme retouchée", lambda: doc.Objects.Replace(f, ligne((0, 0, .3), (.7, 0, .3), (.7, .4, .3), (0, .4, .3), (0, 0, .3))))
est_a(u"seul, puis forme retouchée", c, .95, .3, z0)
essai(u"puis forme déplacée", bouge([f], va(0, 1)))
est_a(u"seul, puis forme déplacée", c, .95, 1.3, z0)
essai(u"écart gardé, puis ensemble", bouge([c, f], va(2, 0)))
est_a(u"écart gardé, puis ensemble", c, 2.95, 1.3, z0)
essai(u"écart gardé, puis tournés ensemble", bouge([c, f], tourne(90, 2.35, 1.2)))
x, y = tournee((2.95, 1.3), 90, 2.35, 1.2)
est_a(u"écart gardé, puis tournés ensemble", c, x, y, z0)
essai(u"seul de nouveau", bouge([c], va(0, .2)), 0)
essai(u"puis les deux, sans calcul entre", bouge([c, f], va(-2, -1)))
est_a(u"seul puis ensemble", c, x - 2, y - .8, z0)
essai(u"tourné seul", bouge([c], tourne(30, x - 2, y - .8)), 0)
essai(u"puis les deux ensemble", bouge([c, f], va(1, 1)))
est_a(u"tourné seul puis ensemble", c, x - 1, y + .2, z0)
geste(lambda: [doc.Objects.Delete(i, True) for i in (c, f)])

# --- une forme ronde
geste(lambda: F.update(f=doc.Objects.AddCircle(rg.Circle(pt(0, 0, .3), .22 * k))))
geste(lambda: F.update(c=poses([F["f"]], [sol])[str(F["f"])]))
f, c = F["f"], F["c"]
essai(u"rond, tournés ensemble", bouge([c, f], tourne(50, 1, 0)))
x, y = tournee((0, 0), 50, 1, 0)
est_a(u"rond, tournés ensemble", c, x, y)
essai(u"rond, agrandis ensemble", bouge([c, f], echelle(1.4, 0, 0)))
est_a(u"rond, agrandis ensemble", c, 1.4 * x, 1.4 * y)
geste(lambda: [doc.Objects.Delete(i, True) for i in (c, f)])

# --- trois coussins empilés sur une banquette (un bloc), leurs formes au-dessus
idx = doc.InstanceDefinitions.Add("Banquette", "", rg.Point3d.Origin, [rg.Box(rg.BoundingBox(pt(-.6, -.4, 0), pt(.6, .4, .45))).ToBrep()], [rdo.ObjectAttributes()])
geste(lambda: F.update(b=doc.Objects.AddInstanceObject(idx, rg.Transform.Identity), f=[forme(-.25 + .02 * i, -.2, .6 + .25 * i) for i in range(3)]))
geste(lambda: F.update(p=poses(F["f"], [F["b"]])))
b, L = F["b"], [(i, F["p"][str(i)]) for i in F["f"]]
Z = [centre(i)[2] for _f, i in L]
verifie(Z[0] > .43 and Z[0] + .03 < Z[1] and Z[1] + .03 < Z[2], u"pile mal posée : %s" % Z)


def pile(nom, ou, z=0.0):
    for n, (_f, i) in enumerate(L):
        x, y = ou(.02 * n, 0.0)
        est_a(u"%s, coussin %d" % (nom, n + 1), i, x, y, Z[n] + z)


tout = [i for q in L for i in q]
essai(u"pile et banquette déplacées ensemble", bouge(tout + [b], va(2, 1)), 3)
pile(u"tout ensemble", lambda x, y: (x + 2, y + 1))
comme_neuf(u"pile et banquette", L)
essai(u"pile et banquette tournées ensemble", bouge([b] + tout, tourne(90, 2, 1)), 3)
pile(u"tout tourné", lambda x, y: (2 - y, 1 + x))
essai(u"pile déplacée sur la banquette, sans elle", bouge(tout, va(.1, 0)), 3)
pile(u"pile seule", lambda x, y: (2.1 - y, 1 + x))
geste(bouge(tout, va(-.1, 0)))

# la banquette seule : ses coussins partent avec elle ; avec les coussins mais sans leurs formes (cachées) : ils ne sont pas portés deux fois
essai(u"banquette seule", bouge([b], va(0, .1)), 3)
pile(u"banquette seule", lambda x, y: (2 - y, 1.1 + x))
geste(bouge([b], va(0, -.1)))
pile(u"banquette revenue", lambda x, y: (2 - y, 1 + x))
essai(u"banquette seule, tournée", bouge([b], tourne(90, 2, 1)), 3)
pile(u"banquette seule, tournée", lambda x, y: (2 - x, 1 - y))
verifie(len(set(round(boite(trouve(i).Geometry)[3] - boite(trouve(i).Geometry)[0], 1) for _f, i in L)) == 1 and boite(trouve(L[0][1]).Geometry)[3] - boite(trouve(L[0][1]).Geometry)[0] > .44, u"les coussins ne sont pas tournés avec la banquette")
geste(bouge([b], tourne(-90, 2, 1)))
essai(u"un coussin poussé à la main", bouge([L[2][1]], va(.05, 0)), 0)
essai(u"puis la banquette", bouge([b], va(1, 0)), 3)
est_a(u"coussin poussé puis banquette", L[2][1], 3.05, 1.04)
geste(bouge([b], va(-1, 0)))
geste(bouge([L[2][1]], va(-.05, 0)))
essai(u"banquette et coussins, sans les formes", bouge([b] + [i for _f, i in L], va(-3, 0)), 0)
pile(u"sans les formes", lambda x, y: (-1 - y, 1 + x))
geste(lambda: CO.recalculer(doc, [trouve(i) for _f, i in L], None, False))
pile(u"sans les formes, recalculés", lambda x, y: (-1 - y, 1 + x))
geste(lambda: CO.recalculer(doc, [trouve(i) for _f, i in L], None, False))
pile(u"recalculés deux fois", lambda x, y: (-1 - y, 1 + x))
essai(u"puis banquette, coussins et formes", bouge([b] + tout, va(0, -2)), 3)
pile(u"puis tout ensemble", lambda x, y: (-1 - y, -1 + x))
for _f, i in L:
    v = CO._reglages(trouve(i))
    verifie(v["supports"] == [[str(b), CO._boite(doc, b)]], u"la place de la banquette n'est pas à jour dans les réglages : le coussin se croirait à refaire")

# --- une vraie banquette : par sa courbe (elle est refaite), allongée, puis copiée avec ses coussins
import gdl_banquette as Q
geste(lambda: [doc.Objects.Delete(i, True) for i in tout + [b]])
geste(lambda: F.update(w=doc.Objects.AddCurve(ligne((0, 0), (2.4, 0)))))
geste(lambda: F.update(b=Q.poser(doc, F["w"], Q.spec(), None, False)))
w, b = F["w"], F["b"]
q = boite(trouve(b).Geometry)
cy = (q[1] + q[4]) / 2
geste(lambda: F.update(f=[forme(.6, cy - .2, 1.2)]))
geste(lambda: F.update(c=poses(F["f"], [b])[str(F["f"][0])]))
f, c = F["f"][0], F["c"]
x0, y0, z0 = centre(c)
verifie(z0 > .2, u"coussin tombé à côté de la vraie banquette (%.3f)" % z0)
essai(u"courbe de la banquette déplacée", bouge([w], va(1, .5)), 2)
est_a(u"courbe déplacée", c, x0 + 1, y0 + .5, z0)
essai(u"courbe tournée", bouge([w], tourne(90, 1, .5)), 2)
est_a(u"courbe tournée", c, 1 - y0, .5 + x0, z0)
essai(u"courbe, banquette et coussin", bouge([w, b, c], va(0, 1)), 1)
est_a(u"courbe, banquette et coussin", c, 1 - y0, 1.5 + x0, z0)
essai(u"banquette allongée", lambda: doc.Objects.Replace(w, ligne((1, 1.5), (1, 4.5))), 2)
est_a(u"banquette allongée", c, 1 - y0, 1.5 + x0, z0)
geste(lambda: F.update(w2=doc.Objects.Transform(w, va(4, 0), False), b2=doc.Objects.Transform(b, va(4, 0), False), c2=doc.Objects.Transform(c, va(4, 0), False), f2=doc.Objects.Transform(f, va(4, 0), False)))
essai(u"courbe d'origine, après une copie", bouge([w], va(0, -1)), 2)
est_a(u"l'original suit", c, 1 - y0, .5 + x0, z0)
est_a(u"la copie ne bouge pas", F["c2"], 5 - y0, 1.5 + x0, z0)
essai(u"courbe de la copie", bouge([F["w2"]], va(0, 2)), 2)
est_a(u"la copie suit la sienne", F["c2"], 5 - y0, 3.5 + x0, z0)
est_a(u"l'original ne bouge pas", c, 1 - y0, .5 + x0, z0)
print("%-12s %d essais, %d echec(s)" % (OUTIL, essais[0], len(fautes)))
System.Environment.Exit(1 if fautes else 0)
