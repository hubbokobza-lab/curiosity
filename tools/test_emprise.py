# -*- coding: utf-8 -*-
"""Contrôle de rhino/gdl_emprise.py hors Rhino : aucun chevauchement, aucun débord, refus expliqués.

    python3 tools/test_emprise.py
"""
from __future__ import division, print_function
import os, sys, math, random, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import gdl_emprise as E

ERREURS = []


def verifier(cond, msg):
    if not cond:
        ERREURS.append(msg)


def cercle(r, n=48, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


FORMES = {
    "mur 4 x 2,5": [(0, 0), (4, 0), (4, 2.5), (0, 2.5)],
    "pièce en L": [(0, 0), (6, 0), (6, 3), (3, 3), (3, 5), (0, 5)],
    "triangle": [(0, 0), (5, 0), (2.5, 3.5)],
    "rond 1,5": cercle(1.5),
}
CADRES = [(0.3, 0.4), (0.5, 0.7), (0.4, 0.3), (0.6, 0.45), (0.25, 0.25), (0.8, 0.6)]


def tirer(rng, i):
    k = rng.randrange(len(CADRES))
    return k, CADRES[k][0], CADRES[k][1]


def controle_serre(nom, poly, strat, graine, ecart=0.05, marge=0.05, **kw):
    t0 = time.time()
    r = E.serre(poly, tirer, strat, ecart, marge, graine, **kw)
    dt = time.time() - t0
    rects = [(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2) for (_t, cx, cy, w, h) in r]
    for k, q in enumerate(rects):
        verifier(E.rect_dedans(poly, q[0], q[1], q[2], q[3], marge - 1e-6),
                 "%s / %s / %d : élément %d déborde" % (nom, strat, graine, k))
        for m in range(k + 1, len(rects)):
            p = rects[m]
            sep = (q[2] + ecart - 1e-6 <= p[0] or p[2] + ecart - 1e-6 <= q[0] or
                   q[3] + ecart - 1e-6 <= p[1] or p[3] + ecart - 1e-6 <= q[1])
            if strat == "grille":  # cellules : l'écart est entre cellules, pas forcément entre éléments
                sep = sep or not (q[0] < p[2] and p[0] < q[2] and q[1] < p[3] and p[1] < q[3])
            verifier(sep, "%s / %s / %d : éléments %d et %d trop proches" % (nom, strat, graine, k, m))
    rempli = sum((q[2] - q[0]) * (q[3] - q[1]) for q in rects) / E.aire(poly)
    return len(r), rempli, dt


print("Mode serré (cadres de 6 tailles, écart 5 cm, marge 5 cm)")
for nom, poly in FORMES.items():
    for strat, _lab in E.STRATEGIES:
        res = [controle_serre(nom, poly, strat, g) for g in (1, 2, 3)]
        print("  %-12s %-9s éléments %-12s remplissage %-16s %.2f s"
              % (nom, strat, "/".join(str(n) for n, _r, _t in res),
                 "/".join("%.0f %%" % (100 * r) for _n, r, _t in res), max(t for _n, _r, t in res)))
        verifier(all(n > 0 for n, _r, _t in res), "%s / %s : rien de posé" % (nom, strat))
        if strat != "grille":
            verifier(len(set(n for n, _r, _t in res)) > 1 or strat == "salon" or nom == "rond 1,5",
                     "%s / %s : la graine ne change rien" % (nom, strat))

# alignement des rangées
for al in ("bas", "centre", "haut"):
    r = E.serre(FORMES["mur 4 x 2,5"], tirer, "rangees", 0.05, 0.05, 4, alignement=al)
    print("  rangées alignées %-6s : %d éléments" % (al, len(r)))

# écart modulé (plus large à droite) : toujours sans chevauchement
mod = lambda nom, x, y, i, base: (0.02 + 0.1 * x / 4.0) if nom == "ecart" else base
r = E.serre(FORMES["mur 4 x 2,5"], tirer, "rangees", 0.05, 0.05, 1, reglage=mod)
print("  écart modulé de 2 à 12 cm : %d éléments" % len(r))

print("Mode semis")
for nom, poly in FORMES.items():
    for rep, _lab in E.REPARTITIONS:
        t0 = time.time()
        pts = E.semis(poly, [3, 1], rep, densite=2.0, distance=0.4, marge=0.1, graine=7,
                      desordre=0.3, var_taille=0.2, var_rotation=180)
        dt = time.time() - t0
        for (_t, x, y, rot, s) in pts:
            verifier(E.dedans(poly, x, y), "%s / %s : point hors emprise" % (nom, rep))
            verifier(0.79 <= s <= 1.21, "%s / %s : échelle %.2f hors variation" % (nom, rep, s))
        if rep == "aleatoire":
            for a in range(len(pts)):
                for b in range(a + 1, len(pts)):
                    d = math.hypot(pts[a][1] - pts[b][1], pts[a][2] - pts[b][2])
                    verifier(d >= 0.4 - 1e-9, "%s : deux points à %.2f m" % (nom, d))
        n0 = sum(1 for p in pts if p[0] == 0)
        print("  %-12s %-10s %3d points (A %d, B %d, attendu ~%d)  %.2f s"
              % (nom, rep, len(pts), n0, len(pts) - n0, 2.0 * E.aire(poly), dt))

# densité modulée : plus dense à gauche
mod = lambda nom, x, y, i, base: (4.0 * (1 - x / 6.0)) if nom == "densite" else base
pts = E.semis(FORMES["pièce en L"], [1], "aleatoire", densite=4.0, distance=0.2, graine=3, reglage=mod)
g = sum(1 for p in pts if p[1] < 3)
print("  densité modulée (forte à gauche) : %d à gauche, %d à droite" % (g, len(pts) - g))
verifier(g > 2 * (len(pts) - g), "densité modulée sans effet")

print("Modulation à bornes (docs/modulation-interface.md)")
import gdl_modulation as M
poly = [(0, 0), (6, 0), (6, 4), (0, 4)]
b = M.cible("densite", "Densité", 0.5, 4.0, 0.05)[2]
mod = {"actif": 1, "modules": [{"nom": "R", "type": "rampe", "rampe": "1-u"}],
       "liens": [M.nouveau_lien("R", "disposition", "densite", b)]}
loi = M.loi({"modulation": mod})
vus = []
def regl(nom, x, y, i, base):
    v = loi("disposition", i, 0, x / 6.0, y / 4.0, {nom: base}, (x, y, 0.0)).get(nom, base)
    if nom == "densite":
        vus.append(v)
    return v
pts = E.semis(poly, [1.0], "aleatoire", 1.0, 0.2, 0.0, 3, reglage=regl)
g = sum(1 for p in pts if p[1] < 3)
print("  densité de 4 à 0,5 par rampe : %d à gauche, %d à droite ; valeurs de %.2f à %.2f"
      % (g, len(pts) - g, min(vus), max(vus)))
verifier(min(vus) >= 0.5 - 1e-9 and max(vus) <= 4.0 + 1e-9, "densité hors bornes")
verifier(all(abs((v - 0.5) / 0.05 - round((v - 0.5) / 0.05)) < 1e-6 for v in vus), "densité hors pas")
verifier(g > 2 * (len(pts) - g), "densité à bornes sans effet")
b = M.cible("ecart", "Écart", 0.03, 0.3, 0.01, unite="m")[2]
mod = {"actif": 1, "modules": [{"nom": "E", "type": "euclidien", "pas": 8, "impulsions": 3, "cadence": "element"}],
       "liens": [M.nouveau_lien("E", "disposition", "ecart", b)]}
loi = M.loi({"modulation": mod})
r = E.serre(poly, lambda rng, i: ("t", 0.4, 0.5), "rangees", 0.05, 0.05, 1,
            reglage=lambda nom, x, y, i, base: loi("disposition", i, 0, x / 6.0, y / 4.0, {nom: base}, (x, y, 0.0)).get(nom, base))
xs = sorted(round(cx, 3) for _t, cx, cy, w, h in r if cy < 0.6)
ecarts = sorted(set(round(b2 - a2 - 0.4, 2) for a2, b2 in zip(xs, xs[1:])))
print("  écart euclidien E(3, 8) entre 0,03 et 0,30 m : %d éléments, écarts vus %s" % (len(r), ecarts))
verifier(len(ecarts) >= 2, "écart euclidien sans effet")

print("Contour (adossé au mur, face vers l'intérieur, passage libre)")
for nom, poly in (("pièce 6 x 4 (sens direct)", [(0, 0), (6, 0), (6, 4), (0, 4)]),
                  ("pièce en L (sens horaire)", [(0, 0), (0, 5), (3, 5), (3, 3), (6, 3), (6, 0)]),
                  ("triangle", [(0, 0), (7, 0), (2, 5)])):
    for passage in (0.6, 1.2):
        tailles = [("canape", 2.0, 0.9), ("fauteuil", 0.8, 0.8), ("buffet", 1.6, 0.5)]
        r = E.contour(poly, lambda rng, i, x, y, u: tailles[rng.randrange(3)], ecart=0.3, marge=0.2,
                      passage=passage, graine=2)
        quads = [E.rectangle(cx, cy, w, d, rot) for _t, cx, cy, rot, w, d in r]
        devant = [E.rectangle(cx, cy, w, d, rot, passage) for _t, cx, cy, rot, w, d in r]
        chev = sum(1 for a in range(len(r)) for b in range(len(r)) if a != b and E.chevauchent(quads[a], devant[b]))
        deb = sum(1 for _t, cx, cy, rot, w, d in r
                  if not E.quad_dedans(poly, E.rectangle(cx, cy, w - 1e-3, d - 1e-3, rot, passage)))
        # dos au mur : le milieu du dos est sur le contour (à 1 mm près)
        dos = 0
        for _t, cx, cy, rot, w, d in r:
            c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            bx, by = cx - (d / 2.0) * s_, cy + (d / 2.0) * c
            if E._dist_bord(poly, bx, by) > 1e-3:
                dos += 1
        print("  %-28s passage %.1f : %2d éléments, chevauchements=%d débords=%d dos hors mur=%d"
              % (nom, passage, len(r), chev, deb, dos))
        verifier(len(r) >= 3, "%s : trop peu d'éléments" % nom)
        verifier(chev == 0 and deb == 0 and dos == 0, "%s : contour faux" % nom)

print("Contour : pas et choix modulés")
poly = [(0, 0), (8, 0), (8, 5), (0, 5)]
b = M.cible("choix", "Objet", 1, 2, 1, entier=True)[2]
mod = {"actif": 1, "modules": [{"nom": "S", "type": "pas", "valeurs": "0 1", "cadence": "element"}],
       "liens": [M.nouveau_lien("S", "disposition", "choix", b)]}
loi = M.loi({"modulation": mod})
choisis = []
def tirer(rng, i, x, y, u):
    c = int(loi("disposition", i, 0, u, 0, {"choix": 0}, (x, y, 0.0)).get("choix", 0))
    choisis.append(c)
    return (("A", 1.0, 0.5) if c == 1 else ("B", 0.6, 0.6))
r = E.contour(poly, tirer, ecart=0.2, marge=0.2, passage=0.8)
print("  choix A/B en alternance : %s" % "".join(t for t, _x, _y, _r, _w, _d in r[:12]))
verifier(set(choisis) == {1, 2}, "choix modulé sans effet")
bp = M.cible("pas", "Pas", 0.8, 2.0, 0.1, unite="m")[2]
mod = {"actif": 1, "modules": [{"nom": "R", "type": "rampe", "rampe": "u"}],
       "liens": [M.nouveau_lien("R", "disposition", "pas", bp)]}
loi = M.loi({"modulation": mod})
regl = lambda nom, x, y, i, base, u: loi("disposition", i, 0, u, 0, {nom: base}, (x, y, 0.0)).get(nom, base)
r = E.contour(poly, lambda rng, i, x, y, u: ("A", 0.6, 0.5), marge=0.2, passage=0.8, reglage=regl)
bas = sorted(cx for _t, cx, cy, _r, _w, _d in r if cy < 0.3)  # le côté du bas seul
pas_vus = [round(b2 - a2, 2) for a2, b2 in zip(bas, bas[1:])]
print("  pas modulé par une rampe (0,8 à 2 m) sur le premier côté : %s" % pas_vus)
verifier(pas_vus and pas_vus[0] < pas_vus[-1], "pas modulé sans effet")

print("Semis : rayon par élément (un arbre et une touffe ne demandent pas la même place)")
poly = [(0, 0), (20, 0), (20, 12), (0, 12)]
rayons = [2.5, 0.25]
for rec in (0.0, 0.3, 1.0):
    pts = E.semis(poly, [1.0, 6.0], "aleatoire", 3.0, 0.3, 0.1, 5, rayons=rayons, recouvrement=rec)
    trop_pres = 0
    for a in range(len(pts)):
        for b in range(a + 1, len(pts)):
            ta, xa, ya = pts[a][:3]
            tb, xb, yb = pts[b][:3]
            req = max(0.3, (rayons[ta] + rayons[tb]) * (1 - rec))
            if math.hypot(xa - xb, ya - yb) < req - 1e-9:
                trop_pres += 1
    bord = sum(1 for t, x, y, _r, _s in pts if E._dist_bord(poly, x, y) < max(0.1, rayons[t]) - 1e-9)
    nb = [sum(1 for p in pts if p[0] == t) for t in (0, 1)]
    print("  recouvrement %.1f : %d arbres, %d touffes ; trop près=%d, au bord=%d" % (rec, nb[0], nb[1], trop_pres, bord))
    verifier(trop_pres == 0 and bord == 0, "rayons par élément non tenus (recouvrement %.1f)" % rec)
un = E.semis(poly, [1.0, 6.0], "aleatoire", 3.0, 5.0, 2.5, 5)
print("  ancienne règle (distance = 2 × le plus grand rayon) : %d éléments en tout" % len(un))
verifier(len(pts) > 3 * len(un), "rayons par élément : pas plus d'éléments qu'avec le plus grand rayon")

print("Refus")
for nom, pts in (("non plane", [(0, 0, 0), (2, 0, 0), (2, 2, 0.3), (0, 2, 0)]),
                 ("recoupée", [(0, 0, 0), (2, 2, 0), (2, 0, 0), (0, 2, 0)]),
                 ("minuscule", [(0, 0, 0), (0.05, 0, 0), (0.05, 0.05, 0), (0, 0.05, 0)]),
                 ("alignée", [(0, 0, 0), (1, 0, 0), (2, 0, 0)])):
    try:
        E.plan_local(pts)
        ERREURS.append("emprise %s acceptée" % nom)
    except E.Refus as ex:
        print("  %-10s -> %s" % (nom, ex))

print("Plans")
o, ex, ey, n, poly, debout = E.plan_local([(0, 0, 0), (4, 0, 0), (4, 0, 2.5), (0, 0, 2.5)])
print("  mur dans le plan y = 0 : x =", ex, " y =", ey, " normale =", n, " debout =", debout)
verifier(debout and abs(ey[2] - 1) < 1e-9 and abs(ex[2]) < 1e-9, "mur : axes faux")
o, ex, ey, n, poly, debout = E.plan_local([(0, 0, 3), (0, 4, 3), (5, 4, 3), (5, 0, 3)])
print("  plafond tracé à l'envers : normale =", n, " debout =", debout)
verifier(not debout and n[2] > 0.99, "sol : normale vers le bas")

print("Remplissage par défaut des groupes de mobilier (tailles estimées : table et chaises 2,9 × 1,9 m, "
      "salon 3,5 × 3,2 m, table ronde 2,3 × 2,3 m, bibliothèques 1,5 et 0,9 × 0,37 m)")
PIECES = {"8 × 6": [(0, 0), (8, 0), (8, 6), (0, 6)], "4 × 3": [(0, 0), (4, 0), (4, 3), (0, 3)],
          "L de 8 × 6": [(0, 0), (8, 0), (8, 3), (4, 3), (4, 6), (0, 6)]}
DEFAUTS = {"tables": ("grille", 0.9, 0.5, [(2.9, 1.9)]), "salons": ("tasse", 0.9, 0.5, [(3.5, 3.2), (2.3, 2.3)]),
           "bibliothèques": ("tasse", 0.9, 0.6, [(1.5, 0.37), (0.9, 0.37)])}
ATTENDU = {("tables", "8 × 6"): (4, 4), ("tables", "4 × 3"): (1, 1), ("tables", "L de 8 × 6"): (2, 3),
           ("salons", "8 × 6"): (2, 3), ("salons", "4 × 3"): (0, 0), ("salons", "L de 8 × 6"): (1, 3),
           ("bibliothèques", "8 × 6"): (10, 14), ("bibliothèques", "4 × 3"): (2, 4),
           ("bibliothèques", "L de 8 × 6"): (6, 11)}
for usage in ("tables", "salons", "bibliothèques"):
    strat, ecart, marge, tailles = DEFAUTS[usage]
    for piece in ("8 × 6", "4 × 3", "L de 8 × 6"):
        poly = PIECES[piece]

        def tirer_g(rng, i, tailles=tailles):
            d = tailles[rng.randrange(len(tailles))]
            return d, d[0], d[1]
        r = E.serre(poly, tirer_g, strat, ecart, marge, 1)
        lo, hi = ATTENDU[(usage, piece)]
        print("  %-14s %-11s -> %d groupe(s) (attendu %d à %d)" % (usage, piece, len(r), lo, hi))
        verifier(lo <= len(r) <= hi, "%s dans %s : %d groupes, attendu %d à %d" % (usage, piece, len(r), lo, hi))
        for (_t, cx, cy, w, h) in r:
            verifier(E.rect_dedans(poly, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, marge - 1e-6),
                     "%s dans %s : un groupe déborde ou ne laisse pas la marge" % (usage, piece))
        for a_ in range(len(r)):
            for b_ in range(a_ + 1, len(r)):
                A, B = r[a_], r[b_]
                verifier(abs(A[1] - B[1]) >= (A[3] + B[3]) / 2 + ecart - 1e-6 or abs(A[2] - B[2]) >= (A[4] + B[4]) / 2 + ecart - 1e-6,
                         "%s dans %s : passage de %.2f m non tenu" % (usage, piece, ecart))
        if r and strat == "tasse" and piece != "L de 8 × 6":   # recentré : pas tout dans un coin
            gx = (min(q[1] - q[3] / 2 for q in r) + max(q[1] + q[3] / 2 for q in r)) / 2
            gy = (min(q[2] - q[4] / 2 for q in r) + max(q[2] + q[4] / 2 for q in r)) / 2
            mx = (min(p[0] for p in poly) + max(p[0] for p in poly)) / 2
            my = (min(p[1] for p in poly) + max(p[1] for p in poly)) / 2
            verifier(abs(gx - mx) < 0.01 and abs(gy - my) < 0.01, "%s dans %s : ensemble non centré" % (usage, piece))

print("Trame en u et v")
sol = [(0, 0), (8, 0), (8, 3), (0, 3)]
tr = lambda **k: E.semis(sol, [1.0], k.pop("rep", "trame"), 0.25, 1.5, 0.5, **k)
q = tr(nombre=(5, 2))
xs, ys = sorted(set(round(p[1], 6) for p in q)), sorted(set(round(p[2], 6) for p in q))
verifier(len(q) == 10 and xs == [0.5, 2.25, 4.0, 5.75, 7.5] and ys == [0.5, 2.5], "trame 5 x 2 : %s %s" % (xs, ys))
q = tr(pas=(1.0, 1.0))
verifier(len(q) == 24, "trame au pas de 1 m : %d" % len(q))
q = tr(pas=(2.0, 0.0), nombre=(3, 1))
verifier(sorted(round(p[1], 6) for p in q) == [2.0, 4.0, 6.0] and all(abs(p[2] - 1.5) < 1e-9 for p in q), "trame nombre et pas, un rang : %s" % q)
verifier(len(tr(rep="quinconce", nombre=(4, 3))) == 11, "quinconce 4 x 3 : %d" % len(tr(rep="quinconce", nombre=(4, 3))))
droite = [(0, 0, 3), (6, 0, 3)]
q = E.ligne(droite, lambda r, i: (0, 0.2, 0.2), 1.0, 0.05, 0.0, rangs=3, entraxe=0.8)
verifier(len(q) == 21 and sorted(set(round(p[2], 6) for p in q)) == [-0.8, 0.0, 0.8], "trois files : %d %s" % (len(q), set(p[2] for p in q)))
q = E.ligne(droite, lambda r, i: (0, 0.2, 0.2), 1.0, 0.05, 0.0, rangs=2, entraxe=0.8, quinconce=True)
verifier(len(q) == 13 and abs(q[7][1] - 0.5) < 1e-9, "deux files en quinconce : %d" % len(q))
print("Grille réglée en u et en v")
salle = [(0, 0), (12, 0), (12, 8), (0, 8)]
gr = lambda **k: E.serre(salle, lambda r, i: (0, 2.4, 1.8), "grille", 0.9, 0.5, **k)
verifier([(p[1], p[2]) for p in gr()] == [(p[1], p[2]) for p in gr(pas=(0, 0), nombre=(0, 0))], "grille sans réglage : elle change")
q = gr(nombre=(4, 2))
xs, ys = sorted(set(round(p[1], 6) for p in q)), sorted(set(round(p[2], 6) for p in q))
verifier(len(q) == 8 and abs(xs[0] - 1.7) < 1e-6 and abs(xs[-1] - 10.3) < 1e-6 and abs(ys[0] - 1.4) < 1e-6 and abs(ys[1] - 6.6) < 1e-6, "grille 4 x 2 d'un bord à l'autre : %s %s" % (xs, ys))
q = gr(pas=(3.0, 0), nombre=(2, 0))
verifier(sorted(set(round(p[1], 6) for p in q)) == [4.5, 7.5], "grille, deux rangs au pas de 3 m : %s" % q)
for reg in (dict(nombre=(30, 30)), dict(pas=(0.5, 0.5)), dict(pas=(9.0, 9.0), nombre=(5, 5))):
    q = gr(**reg)
    verifier(q and all(0.5 - 1e-9 <= p[1] - 1.2 and p[1] + 1.2 <= 11.5 + 1e-9 and 0.5 - 1e-9 <= p[2] - 0.9 and p[2] + 0.9 <= 7.5 + 1e-9 for p in q), "grille %s : débord" % reg)
    verifier(all(abs(a[1] - b[1]) >= 2.4 - 1e-6 or abs(a[2] - b[2]) >= 1.8 - 1e-6 for i, a in enumerate(q) for b in q[:i]), "grille %s : chevauchement" % reg)
print("Trame entre les marges")
for (a, b), n in (((5, 4), 4), ((4.2, 3.0), 2), ((8, 6), 12), ((1.0, 1.0), 0), ((5.2, 5.2), 9)):
    q = E.semis([(0, 0), (a, 0), (a, b), (0, b)], [1.0], "trame", 0.25, 1.5, 0.6)
    verifier(len(q) == n, "trame dans %s x %s : %d éléments au lieu de %d" % (a, b, len(q), n))
    verifier(not q or abs(min(p[1] for p in q) + max(p[1] for p in q) - a) < 1e-9, "trame dans %s x %s : pas centrée" % (a, b))
print("Alignement le long d'une courbe, rangée sur un mur")
droite, tirer = [(0, 0, 2.5), (6, 0, 2.5)], lambda r, i: (i, 0.3, 0.2)
q = E.ligne(droite, tirer, 1.2, 0.05, 0.3)
xs = [p[1] for p in q]
verifier(len(q) == 5 and all(abs(b - a - 1.2) < 1e-9 for a, b in zip(xs, xs[1:])), "alignement : pas non tenu")
verifier(abs(xs[0] - (6 - xs[-1])) < 1e-9 and xs[0] >= 0.3 - 1e-9, "alignement : marge ou centrage")
for cote, y, avant in (("gauche", 0.6, 1), ("droite", -0.6, -1)):
    for _t, _x, y_, z, rot in E.ligne(droite, tirer, 1.2, 0.05, 0.3, cote, 0.5):
        # l'avant de l'élément est -y dans son repère
        verifier(abs(y_ - y) < 1e-9 and z == 2.5 and abs(-math.cos(math.radians(rot)) - avant) < 1e-9, "alignement, dos à la courbe côté %s" % cote)
carre = [(0, 0, 0), (4, 0, 0), (4, 4, 1), (0, 4, 1)]
q = E.ligne(carre, tirer, 1.1, fermee=True)
verifier(len(q) == 15 and len(set((round(p[1], 6), round(p[2], 6)) for p in q)) == 15, "alignement fermé : %d éléments" % len(q))
verifier(all(abs(p[3] - p[2] / 4.0) < 1e-9 for p in q), "alignement : la hauteur ne suit pas la courbe")
verifier(len(E.ligne(droite, tirer, 1.2, maximum=2)) == 2 and len(E.ligne(droite, tirer, 0.0)) == 18, "alignement : maximum, ou pas à 0")
verifier(not E.ligne(droite, tirer, 1.2, 0.05, 3.5), "alignement : marge plus grande que la courbe")
try:
    E.ligne([(0, 0, 0), (0, 0, 3)], tirer)
    verifier(False, "courbe verticale acceptée")
except E.Refus:
    pass
mur, porte = [(0, 0), (6, 0), (6, 2.5), (0, 2.5)], [(2.4, 0), (3.6, 0), (3.6, 2.1), (2.4, 2.1)]
pose = lambda r, i: (0, 0.3, 0.3)
q, p = E.rangee(mur, pose, 1.7, 1.0, 0.05, 0.3), E.rangee(mur, pose, 1.7, 1.0, 0.05, 0.3, trous=[porte])
verifier(len(q) == 6 and all(abs(e[2] - 1.7) < 1e-9 for e in q), "rangée : %d éléments" % len(q))
verifier(0 < len(p) < len(q) and not [e for e in p if E.touche_trou(E.rectangle(*(e[1:] + (0,))), [porte])] and set(e[1] for e in p) <= set(e[1] for e in q),
         "rangée : une applique sur la porte, ou les autres décalées")
verifier(not E.rangee(mur, pose, 2.45, 1.0), "rangée : applique qui dépasse du haut du mur")
print("Trous d'une surface découpée")
trou = [(1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)]
cas = [("dans le trou", (1.5, 1.5, 0.4, 0.4, 0), True), ("à cheval sur le bord", (0.9, 1.5, 0.4, 0.4, 0), True),
       ("plus grand que le trou", (1.5, 1.5, 3.0, 3.0, 0), True), ("tourné, un coin dedans", (0.8, 1.2, 0.5, 0.5, 45), True),
       ("à côté", (0.5, 0.5, 0.4, 0.4, 0), False), ("bord à bord", (0.8, 1.5, 0.4, 0.4, 0), False)]
for nom, (x, y, w, d, rot), attendu in cas:
    r = E.touche_trou(E.rectangle(x, y, w, d, rot), [trou])
    print("  %-24s -> %s" % (nom, "retiré" if r else "gardé"))
    verifier(r == attendu, "trou : « %s » mal jugé" % nom)
verifier(not E.touche_trou(E.rectangle(1.5, 1.5, 0.4, 0.4, 0), []), "sans trou : élément retiré")

print()
if ERREURS:
    print("%d ERREURS :" % len(ERREURS))
    for e in ERREURS[:30]:
        print("  " + e)
    sys.exit(1)
print("OK")
