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

print()
if ERREURS:
    print("%d ERREURS :" % len(ERREURS))
    for e in ERREURS[:30]:
        print("  " + e)
    sys.exit(1)
print("OK")
