# -*- coding: utf-8 -*-
"""Essai hors Rhino du garde-corps : répartition le long d'une courbe (rhino/garde_corps_plan.py) et allègement des pièces
(rhino/garde_corps_pieces.py). python3 -B tools/test_garde_corps.py [dossier hsf]
Avec la bibliothèque d'Archicad (dossier hsf du dépôt, ou celui donné), les vrais composants sont exécutés et les faces de
rendu des quatre modèles comptées ; sans elle, cette partie est sautée et le dit."""
from __future__ import division, print_function
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, RACINE)
import garde_corps_plan as GP
import garde_corps_pieces as GF
from gdl import scene as S, matrix as M, hote

proche = lambda a, b, e=1e-9: len(a) == len(b) and all(abs(x - y) <= e for x, y in zip(a, b))

# droite de 5 m, entraxe 1,5 : 4 travées de 1,25
p = GP.poteaux([0, 5.0], 1.5)
assert proche(p, [0, 1.25, 2.5, 3.75, 5.0]), p
# L de 4 + 3 m : un poteau à l'angle, chaque côté réparti séparément
p = GP.poteaux([0, 4.0, 7.0], 1.5)
assert 4.0 in p and max(b - a for a, b in zip(p, p[1:])) <= 1.5 and len(p) == 6, p
# sans poteau à l'angle : la travée qui le contient y est recoupée
p = GP.poteaux([0, 4.0, 7.0], 1.5, sommets=False)
assert 4.0 not in p
t = GP.troncons(p, [0, 4.0, 7.0])
assert any(abs(b - 4.0) < 1e-9 for _a, b in t) and abs(sum(b - a for a, b in t) - 7.0) < 1e-9 and len(t) == 6, t
# longueur juste divisible, au bruit près : pas de travée de trop
assert len(GP.poteaux([0, 4.5 + 1e-12], 1.5)) == 4
# courbe fermée : pas de poteau en double au raccord, mais la dernière travée existe
p = GP.poteaux([0, 6.0], 1.5, ferme=True)
assert proche(p, [0, 1.5, 3.0, 4.5]) and len(GP.troncons(p, [0, 6.0])) == 4
# courbe plus courte que l'entraxe
assert proche(GP.poteaux([0, 0.4], 1.5), [0, 0.4])
# barreaux : jamais sur un poteau, jamais plus écartés que demandé
for L in (0.05, 0.11, 0.3, 1.0, 1.43):
    b = [0.0] + GP.barreaux(0.0, L, 0.11) + [L]
    assert max(y - x for x, y in zip(b, b[1:])) <= 0.11 + 1e-9 and min(y - x for x, y in zip(b, b[1:])) > 0.01, (L, b)
# travées d'un même arc : même forme locale, donc un seul bloc ; courbure inverse : une autre
def arc(a0, a1, r=6.0, n=12):
    q = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    return GP.forme_locale([(3 + r * math.cos(a), r * math.sin(a), 0.2) for a in q], (-math.sin(a0), math.cos(a0)))
assert arc(0.0, 0.2) == arc(1.0, 1.2) == arc(2.9, 3.1)
assert arc(0.0, 0.2) != arc(0.0, 0.21)
assert arc(0.0, 0.2)[0] == [0.0, 0.0, 0.0] and "-0.0" not in repr(arc(0.0, 0.2))
# droites reconnues dans un découpage sans courbe d'origine : droite, arc, droite
assert GP.longs_segments([3.0] + [0.2] * 9 + [2.0]) == [True] + [False] * 9 + [True]
assert GP.longs_segments([4.0]) == [True] and GP.longs_segments([0.2] * 5) == [False] * 5
assert GP.divisions(1.4) == 14 and GP.divisions(0.2) == 8 and GP.divisions(1000) == 400
print("garde_corps_plan : tout passe")


# ----------------------------------------------------------------------------
# Pièces allégées
# ----------------------------------------------------------------------------
def cercle(r, cx=0.0, cy=0.0, n=36, tour=2 * math.pi, fin=0):
    return [(cx + r * math.cos(tour * i / n), cy + r * math.sin(tour * i / n)) for i in range(n + fin)]


assert proche(GF.rond(cercle(0.02, 0.1, -0.02)), (0.1, -0.02, 0.02), 1e-9)
assert GF.rond(cercle(0.02, n=8)) is None                       # un poteau à huit pans reste à huit pans
assert GF.rond([(x, 0.5 * y) for x, y in cercle(0.02)]) is None          # ovale
assert GF.rond(cercle(0.02)[:20]) is None                            # part de cercle
boule = cercle(0.01, 0.3, 0.0, 18, math.pi, 1)
boule = [boule[0]] + boule[1:-1] + [(boule[-1][0], 0.0)]
assert proche(GF.demi_rond(boule), (0.3, 0.01), 1e-9) and GF.demi_rond(cercle(0.01)) is None

# tube rond -> cylindre : chaque sommet du profil d'origine, placé comme le fait gdl_scene, est sur le cylindre
for p, q in [((0, 0, 0), (0, 0, 1)), ((0, 0, 0), (-0.02, 0, 0)), ((1, 2, 3), (2, 1, 3.5)), ((0, 0, 1), (0, 0, 0))]:
    m = M.mul(M.translate(0.4, 0, 0.1), M.rotz(30))
    t = S.Shape("tube", m, 0, params={"path": [(9, 9, 9, 0), p + (0.0,), q + (0.0,), (9, 9, 9, 0)]}, contours=[cercle(0.02, 0.05, -0.03)])
    c = GF.alleger(t)
    assert c.kind == "cylind" and t.kind == "tube", c
    x, y, axe, L = GF._repere_tube(p, q)
    inv = M.inverse(c.matrix)
    for u, v in t.contours[0]:
        for d in (0.0, L):
            monde = M.apply(m, [p[i] + u * x[i] + v * y[i] + d * axe[i] for i in range(3)])
            a, b, z = M.apply(inv, monde)
            assert abs(math.hypot(a, b) - 0.02) < 1e-9 and abs(z - d) < 1e-9, (p, q, a, b, z)
# étiré par une matrice ou par le groupe qui le contient : pas un cylindre
assert GF.alleger(S.Shape("tube", M.scale(1, 2, 1), 0, params=t.params, contours=t.contours)).kind == "tube"
g = S.Shape("csg", M.scale(1, 2, 1), 0, params={"tree": ("add", ("leaf", [t]), ("leaf", [t]))})
assert GF.alleger(g).params["tree"][1][1][0].kind == "tube"
g = S.Shape("csg", M.rotx(90), 0, params={"tree": ("add", ("leaf", [t]), ("leaf", [t]))})
assert GF.alleger(g).params["tree"][2][1][0].kind == "cylind"
# lisse à plusieurs segments : sections dans les plans d'onglet, chaque tronçon exactement rond autour de sa ligne décalée
def coude_exact(chemin, c, r=0.02):
    sec = GF.coudes(chemin, (c[0], c[1], r))
    assert sec and len(sec) == len(chemin), (chemin, sec)
    for i, (p, q) in enumerate(zip(chemin, chemin[1:])):
        x, y, axe, L = GF._repere_tube(p, q)
        o = [p[k] + c[0] * x[k] + c[1] * y[k] for k in range(3)]
        for j in (i, i + 1):
            C, U, V = sec[j]
            autre = GF._repere_tube(*chemin[j - 1:j + 1])[2] if 0 < j < len(chemin) - 1 else axe
            autre = GF._repere_tube(*chemin[j:j + 2])[2] if 0 < j < len(chemin) - 1 and j == i + 1 else autre
            n = [a + b for a, b in zip(axe, autre)]
            for a in range(24):
                s = [C[k] + math.cos(a * math.pi / 12) * U[k] + math.sin(a * math.pi / 12) * V[k] for k in range(3)]
                w = [s[k] - o[k] for k in range(3)]
                h = sum(w[k] * axe[k] for k in range(3))
                assert abs(math.sqrt(sum((w[k] - h * axe[k]) ** 2 for k in range(3))) - r) < 1e-9, (i, j, a)
                assert abs(sum((s[k] - chemin[j][k]) * n[k] for k in range(3))) < 1e-9, "hors du plan d'onglet"
coude_exact([(0, 0, 0), (1, 0, 0), (1, 1, 0)], (0.0, -0.02))
coude_exact([(math.cos(a / 12.0), math.sin(a / 12.0), 0.0) for a in range(26)], (0.01, -0.02))
coude_exact([(0, 0, 0), (1, 0, 0), (2, 0, 0.5), (3, 0, 0.5)], (0.0, -0.02))            # ressaut dans un plan vertical
assert GF.coudes([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 0, 0)], (0, 0, 0.02)) is None   # ligne fermée
assert GF.coudes([(0, 0, 0), (1, 0, 0), (0, 0.1, 0)], (0, 0, 0.02)) is None            # presque un demi-tour
assert GF.coudes([(0, 0, 0), (1, 0, 0), (1, 0.01, 0), (0, 0.01, 0)], (0, 0, 0.02)) is None     # creux en U plus étroit que le tube
assert GF.coudes([(0, 0, 0), (1, 0, 0.5), (1, 1, 1.0)], (0, -0.05, 0.02)) is None      # monte et tourne : balayage d'origine
coude = dict(t.params, path=[(0, 0, 0, 0), (0, 0, 0, 0), (1, 0, 0, 0), (1, 1, 0, 0), (0, 0, 0, 0)])
assert GF.alleger(S.Shape("tube", M.IDENTITY, 0, params=coude, contours=t.contours)).params.get("sections")
assert not GF.alleger(S.Shape("tube", M.IDENTITY, 0, params=coude, contours=[boule])).params.get("sections")
b = GF.alleger(S.Shape("revolve", M.translate(0, 0, 1), 0, params={"alpha": 360.0, "start": 0.0}, contours=[boule]))
assert b.kind == "sphere" and proche(GF.position(b), (0.3, 0.0, 1.0)) and abs(b.params["r"] - 0.01) < 1e-12


def distance(p, poly):
    d = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        ux, uy = b[0] - a[0], b[1] - a[1]
        k = max(0.0, min(1.0, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / ((ux * ux + uy * uy) or 1.0)))
        d.append(math.hypot(p[0] - a[0] - k * ux, p[1] - a[1] - k * uy))
    return min(d)


# contour simplifié : aucun sommet d'origine à plus de la tolérance ; à la taille d'une main courante, rien n'est retiré
gros = [(0.5 * math.cos(a) * (1 + 0.2 * math.cos(3 * a)), 0.5 * math.sin(a)) for a in [2 * math.pi * i / 61 for i in range(61)]]
petit = GF.simplifier(gros, 0.005)
assert 8 < len(petit) < 40 and max(distance(p, petit) for p in gros) <= 0.005 + 1e-9, len(petit)
assert len(GF.simplifier([(0.02 * x, 0.02 * y) for x, y in cercle(1.0)], GF.TOLERANCE)) == 36
assert GF.simplifier([(0, 0), (1, 0), (1, 1), (0, 1)], 0.1) == [(0, 0), (1, 0), (1, 1), (0, 1)]

# clé : même ornement à deux hauteurs, même clé ; autre coupe ou autre taille, autre clé
def pose_a(z, r=0.02, coupe=0.05):
    return S.Shape("revolve", M.translate(0, 0, z), 0, params={"alpha": 360.0}, contours=[cercle(r)],
                   cuts=[{"kind": "cutplane", "args": [], "matrix": M.translate(0, 0, z + coupe)}])
assert GF.cle(pose_a(0.1)) == GF.cle(pose_a(0.7)) and hash(GF.cle(pose_a(0.1)))
assert len(set([GF.cle(pose_a(0.1)), GF.cle(pose_a(0.1, r=0.03)), GF.cle(pose_a(0.1, coupe=0.06))])) == 3
print("garde_corps_pieces : tout passe")


# ----------------------------------------------------------------------------
# Vrais composants : faces de rendu, une fois les pièces allégées et maillées par gdl_garde_corps.maillage_leger
# ----------------------------------------------------------------------------
def faces(s):
    """Faces du maillage : une par bande plane, un tour en 24 pour un rond (15 degrés), n - 2 triangles par bout plan."""
    if s.kind == "csg":
        def arbre(t):
            return sum(faces(x) for x in t[1]) if t[0] == "leaf" else sum(arbre(x) for x in t[1:])
        return arbre(s.params["tree"])
    if s.kind == "cylind":
        return 24 + 2 * 22
    if s.kind == "sphere":
        return 24 * 12
    if s.params.get("sections"):
        return 24 * (len(s.params["sections"]) - 1) + 2 * 22
    n = [len(c) for c in s.contours]
    if s.kind == "revolve":
        return 24 * sum(n)
    if s.kind == "block":
        return 6
    bandes = max(1, len(GF._chemin(s)) - 1) if s.kind == "tube" else 1
    return sum(n) * bandes + 2 * (sum(n) + 2 * (len(n) - 1) - 2)


def composants(dossier):
    from gdl import Library, Interpreter
    import tempfile, time
    lib = Library([dossier], cache_file=os.path.join(tempfile.gettempdir(), "test_garde_corps_index.json"))
    LONGUEUR, H = 4.0, 1.0
    P, F, L, LP = "Poteau de garde-corps 27", "Poteau fer coulé 27", "Lisse 27", "Lisse profilée 27"
    droite = lambda k: hote.lisse([(0.0, 0.0, 0.0), (LONGUEUR, 0.0, 0.0)], k)
    mesure = {"Barreaux": 56141, "Fonte": 1278096}      # campagne du 29/12/2026, Rhino 9.2, ligne de 42 et 330 pièces
    for nom, entraxe, poteau, mc, lisses, barreau, panneau in [
            ("Panneaux", 1.5, P, L, 0, None, "Panneau de garde-corps 27"), ("Lisses", 1.5, P, L, 3, None, None),
            ("Barreaux", 1.5, P, L, 1, P, None), ("Fonte", 1.2, F, LP, 1, F, None)]:
        s = GP.poteaux([0, LONGUEUR], entraxe)
        travee = s[1] - s[0]
        a_poser = [(poteau, hote.poteau(H), len(s)), (mc, droite(hote.RAILING_TOPRAIL), 1)]
        if lisses:
            a_poser.append((L, droite(hote.RAILING_RAIL), lisses))
        if barreau:
            a_poser.append((barreau, hote.poteau(0.82, hote.POST_BALUSTER), (len(s) - 1) * len(GP.barreaux(s[0], s[1], 0.11))))
        if panneau:
            a_poser.append((panneau, hote.panneau(travee, 0.1, 0.9), len(s) - 1))
        total = pieces = 0
        distinctes, t = set(), time.time()
        for comp, ctx, n in a_poser:
            formes = [x for x in Interpreter(lib).run_part(lib.find(comp), hote=ctx).shapes
                      if not (x.kind == "tube" and len(GF._chemin(x)) < 2)]
            distinctes |= set(GF.cle(x) for x in formes)
            legeres = [GF.alleger(x) for x in formes]
            total, pieces = total + n * sum(faces(x) for x in legeres), pieces + n * len(formes)
        print("%-9s %3d pièces, %3d converties, %6d faces de rendu prévues%s (%.3f s de calcul GDL)" % (
            nom, pieces, len(distinctes), total,
            ", %d mesurées avant : divisées par %d" % (mesure[nom], mesure[nom] // total) if nom in mesure else "", time.time() - t))
        if nom in mesure:
            assert total * 10 <= mesure[nom], (nom, total)


    # main courante en facettes sur l'arc de la passe 2 (4 m de corde, 1,20 m de flèche) : la monter ne change que sa cote,
    # donc une seule pièce sert à toutes les hauteurs
    ray = (4 + 1.44) / 2.4
    a0 = math.asin(2 / ray)
    ligne = lambda z: [(ray * math.sin(a), ray * math.cos(a), z) for a in [a0 * (i / 12.5 - 1) for i in range(26)]]
    for nom in (L, LP):
        f = {}
        for z in (0.0, 1.0, 1.1):
            f[z] = [x for x in Interpreter(lib).run_part(lib.find(nom), hote=hote.lisse(ligne(z), hote.RAILING_TOPRAIL)).shapes
                    if len(GF._chemin(x)) > 1]
        for z in (1.0, 1.1):
            assert len(f[z]) == len(f[0.0]) == 1
            for a, b in zip(f[0.0], f[z]):
                assert a.contours == b.contours and a.matrix == b.matrix == M.IDENTITY and not a.cuts and not b.cuts
                assert all(proche((p[0], p[1], p[2] + z), q) for p, q in zip(GF._chemin(a), GF._chemin(b))), nom
        avant = sum(len(x.contours[0]) * 25 for x in f[0.0])
        print("%-18s sur l'arc, facettes : %d pans -> %d ; %d faces de rendu prévues" % (
            nom, avant, 25 if GF.alleger(f[0.0][0]).params.get("sections") else 25 * len(GF.alleger(f[0.0][0]).contours[0]),
            sum(faces(GF.alleger(x)) for x in f[0.0])))


HSF = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, "hsf")
if os.path.isdir(HSF):
    composants(HSF)
else:
    print("composants d'Archicad : partie sautée, pas de dossier hsf")
