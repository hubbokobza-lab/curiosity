# -*- coding: utf-8 -*-
"""Îlot de cuisine d'après une courbe (rhino/cuisine_ilot.py), sans Rhino :

    python3 -B tools/test_cuisine_ilot.py

Pour chaque forme d'essai (ilots_essai.py) et plusieurs réglages : volumes fermés et bien orientés, meubles sous le plan de
travail et jamais au-delà, pièces qui ne se croisent pas, façades qui font le tour, plaque et évier dans les meubles.
Puis les refus, les avis, et des contours tirés au hasard."""
from __future__ import division, print_function
import math
import os
import random
import sys

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(ICI, "..", "rhino")]
import cuisine_facades as CF
import cuisine_ilot as CI
import ilots_essai as T

fautes, essais = [], [0]


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)
        print("ÉCHEC : " + texte)


def regl(**kw):
    v = dict({"facades": "lisse", "prise": "gorge", "ilot": 1, "epaisseur": 0.03, "contour": {}}, **kw)
    return CF.reglages(v, {"ep": v["epaisseur"], "deb": v.get("debord", 0.02)}), CI.options(v)


def monde(S, o, d):
    return [(o[0] + d[0] * x - d[1] * y, o[1] + d[1] * x + d[0] * y, z) for x, y, z in S]


def dans_le_volume(p, S, F):
    """Rayon vertical (vers le haut) : nombre impair de faces traversées. Les faces sont coupées en triangles."""
    n = 0
    for f in F:
        for i in range(1, len(f) - 1):
            a, b, c = S[f[0]], S[f[i]], S[f[i + 1]]
            q = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(q) < 1e-14:
                continue
            u = ((p[0] - a[0]) * (c[1] - a[1]) - (p[1] - a[1]) * (c[0] - a[0])) / q
            w = ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / q
            if u >= 0 and w >= 0 and u + w <= 1 and a[2] + u * (b[2] - a[2]) + w * (c[2] - a[2]) > p[2]:
                n += 1
    return n % 2 == 1


def controler(nom, forme, **kw):
    r, opt = regl(**kw)
    I = CI.composer(forme, r, opt)
    P, c = I["contour"], I["corps"]
    H, haut = r["H"], r["H"] + r["ep"]
    pieces = []
    for p in I["pieces"]:
        for S, F, mat, quoi in p["lot"].morceaux:
            pieces.append((monde(S, p["o"], p["d"]), F, mat, quoi))
    n_meubles = len(pieces)
    for lot, o, d in I["appareils"]:
        pieces += [(monde(S, o, d), F, mat, quoi) for S, F, mat, quoi in lot.morceaux]
    ouverts = [q[3] for q in pieces if CF.ouvertures(q[0], q[1]) or CF.volume(q[0], q[1]) <= 0]
    verifie(not ouverts, "%s : volumes ouverts ou retournés : %s" % (nom, sorted(set(ouverts))))
    plats = [q[3] for q in pieces for f in q[1] if any(math.sqrt(sum((q[0][f[k - 1]][m] - q[0][f[k]][m]) ** 2 for m in range(3))) < 1e-7 for k in range(len(f)))]
    verifie(not plats, "%s : faces écrasées : %s" % (nom, sorted(set(plats))))
    dehors = [q[3] for q in pieces if q[3] not in ("hotte", "prise") for x in q[0] if not CI.dedans(x, P)]
    verifie(not dehors, "%s : dépasse du plan de travail : %s" % (nom, sorted(set(dehors))))
    verifie(all(-1e-9 <= x[2] <= H + 1e-6 for q in pieces[:n_meubles] for x in q[0]), "%s : meubles entre le sol et le plan" % nom)
    # croisements : un point pris juste sous chaque face d'une pièce n'est dans aucune autre (une barre entre dans ses entretoises)
    B = [[(min(x[m] for x in q[0]), max(x[m] for x in q[0])) for m in range(3)] for q in pieces]
    croisees = set()
    alea = random.Random(3)
    for i, (S, F, _m, quoi) in enumerate(pieces):
        for f in F if len(F) < 40 else alea.sample(F, 40):
            Q = [S[k] for k in f]
            n = [0.0, 0.0, 0.0]
            for a, b in zip(Q, Q[1:] + Q[:1]):
                n[0] += (a[1] - b[1]) * (a[2] + b[2]); n[1] += (a[2] - b[2]) * (a[0] + b[0]); n[2] += (a[0] - b[0]) * (a[1] + b[1])
            l = math.sqrt(sum(x * x for x in n))
            t = alea.uniform(0.2, 0.8)
            g = [(Q[0][m] * t + Q[1][m] * (1 - t)) * 0.31 + sum(x[m] for x in Q) / len(Q) * 0.69 - n[m] / l * 0.0008 for m in range(3)]
            for j, b in enumerate(B):
                if j != i and (quoi, pieces[j][3]) != ("prise", "prise") and all(b[m][0] < g[m] < b[m][1] for m in range(3)) and dans_le_volume(g, pieces[j][0], pieces[j][1]) \
                        and dans_le_volume(g, S, F):
                    croisees.add("%s dans %s" % (quoi, pieces[j][3]))
    verifie(not croisees, "%s : pièces croisées : %s" % (nom, sorted(croisees)))
    verifie(abs(sum(p["s1"] - p["s0"] for p in I["pieces"]) - c.L) < 1e-6 and
            all(abs(a["s1"] - b["s0"]) < 1e-9 for a, b in zip(I["pieces"], I["pieces"][1:])), "%s : les pièces font le tour, bout à bout" % nom)
    for p in I["pieces"]:
        if p["genre"] == "meuble":
            verifie(0.28 <= p["s1"] - p["s0"] <= 0.96 and p["prof"] >= 0.30, "%s : meuble de %.2f x %.2f" % (nom, p["s1"] - p["s0"], p["prof"]))
    E = [p["emprise"] for p in I["pieces"] if p.get("emprise")]
    verifie(not any(CI._se_touchent(a, b) for i, a in enumerate(E) for b in E[:i]), "%s : l'intérieur de deux meubles se chevauche" % nom)
    for R in I["rects"]:
        verifie(all(CI.dedans(x, c.P) and CI.au_bord(x, c.P) > 0.05 for x in R), "%s : appareil dans les meubles" % nom)
    tri = sum(1 for q in pieces for f in q[1] if len(f) == 3)
    tout = sum(len(q[1]) for q in pieces)
    return I, tri, tout


STYLES = [
    {"sur_ilot": "deux"},
    {"facades": "cannelee", "prise": "aucune", "repas": "aucun"},
    {"facades": "montants", "prise": "levre", "decoupe": "casseroliers", "sur_ilot": "evier"},
    {"facades": "cadre_large", "prise": "barre", "decoupe": "tiroir_porte", "rangements": "devant", "cote": "gauche"},
    {"facades": "tasseaux", "prise": "aucune", "hauteur_plinthe": 0.0, "rangements": "aucun", "debord": 0.05},
    {"facades": "lisse", "prise": "bouton", "repas": "bouts", "assises": 0.35, "hotte_ilot": "coupole"},
]
triangles = faces = 0
for nom in sorted(T.FORMES):
    for k, style in enumerate(STYLES):
        try:
            I, t, n = controler("%s, réglages %d" % (nom, k + 1), T.FORMES[nom], **style)
            triangles, faces = triangles + t, faces + n
            if k == 0:
                print("%-10s %s ; %s" % (nom, CI.resume(I), " ; ".join(I["avis"]) or "sans remarque"))
        except CI.Refus as e:
            verifie(False, "%s, réglages %d : refusé : %s" % (nom, k + 1, e))
verifie(triangles < 0.01 * faces, "triangles : %d sur %d" % (triangles, faces))
print("%d triangles sur %d faces" % (triangles, faces))

# plaque et évier là où ils doivent tenir
for nom in ("rectangle", "L", "cercle", "ovale", "haricot", "arrondi", "stade", "libre", "droite", "arc", "S", "equerre"):
    r, opt = regl(sur_ilot="deux")
    I = CI.composer(T.FORMES[nom], r, opt)
    verifie(len(I["trous"]) == 2 and I["assises"] > 0.15, "%s : plaque, évier et côté repas" % nom)
r, opt = regl()
I = CI.composer(T.polyligne([(0, 0), (1.6, 0), (1.6, 0.5), (0, 0.5)]), r, opt)
verifie(not I["trous"] and any(u"plaque" in a for a in I["avis"]) and I["assises"] == 0.0 and any(u"repas" in a for a in I["avis"]),
        "îlot étroit : ni plaque ni côté repas, et c'est dit")
verifie(any(p["genre"] == "meuble" for p in I["pieces"]), "îlot étroit : des meubles devant quand même")

# l'orientation du tracé ne change rien, un tour de plus non plus
I1 = CI.composer(T.polyligne([(0, 0), (2.7, 0), (2.7, 1.1), (0, 1.1)]), r, opt)
I2 = CI.composer(T.polyligne([(0, 0), (0, 1.1), (2.7, 1.1), (2.7, 0)]), r, opt)
verifie(CI.resume(I1) == CI.resume(I2) and abs(CI.aire(I1["contour"]) - CI.aire(I2["contour"])) < 1e-9, "sens du tracé sans effet sur un contour")
r, opt = regl(cote="gauche")
I3 = CI.composer(T.FORMES["cercle"], r, opt)
verifie(I3["corps"].avant[1] > 0.99 and abs(min(p[1] for p in I3["corps"].P) + 0.63) < 0.05, "côté gauche : le devant passe derrière, le côté repas devant")
r, opt = regl(largeur_ilot=0.8)
I4 = CI.composer(T.FORMES["droite"], r, opt)
ys = [p[1] for p in I4["contour"]]
verifie(abs(min(ys) + 0.4) < 1e-6 and abs(max(ys) - 0.4) < 1e-6, "ligne droite : la ligne est l'axe, 80 cm de large")

# refus, avec leur raison
r, opt = regl()
for nom, forme, mot, large in (
        ("contour croisé", T.polyligne([(0, 0), (2, 0), (0, 1.2), (2, 1.3)]), u"recoupe", 1.0),
        ("trop petit", T.polyligne([(0, 0), (0.3, 0), (0.3, 0.3), (0, 0.3)]), u"au moins", 1.0),
        ("trop étroit", T.polyligne([(0, 0), (3, 0), (3, 0.3), (0, 0.3)]), u"étroit", 1.0),
        ("ligne trop courte", T.polyligne([(0, 0), (0.4, 0)], False), u"courte", 1.0),
        ("épingle", T.polyligne([(0, 0), (3, 0), (3, 0.6), (0, 0.6)], False), u"d'elle-même", 1.0),
        ("courbe en boucle", T.polyligne([(0, 0), (3, 0), (3, 2), (1, -2)], False), u"recoupe", 1.0),
        ("largeur nulle", T.FORMES["droite"], u"étroit", 0.1)):
    try:
        CI.composer(forme, r, dict(opt, largeur=large))
        verifie(False, "%s : aurait dû être refusé" % nom)
    except CI.Refus as e:
        verifie(mot in u"%s" % e, u"%s : le refus dit pourquoi (%s)" % (nom, e))

# formes au hasard : jamais d'erreur autre qu'un refus expliqué, et tout ce qui est posé est sain
alea = random.Random(11)
faits = refus = 0
for k in range(next((int(a) for a in sys.argv[1:] if a.isdigit()), 40)):
    m = alea.randint(4, 9)
    R = [(alea.uniform(0.7, 1.7), 2 * math.pi * (i + alea.uniform(-0.25, 0.25)) / m) for i in range(m)]
    P = [(q * math.cos(a) * 1.2, q * math.sin(a) * 0.9) for q, a in R]
    forme = [T.lisse(P), T.polyligne(P), T.lisse([(i * 0.8, alea.uniform(-0.5, 0.5)) for i in range(5)], False)][k % 3]
    try:
        controler("hasard %d" % k, forme, **dict(STYLES[k % len(STYLES)], largeur_ilot=alea.uniform(0.7, 1.2)))
        faits += 1
    except CI.Refus as e:
        refus += 1
        print(u"  hasard %d refusé : %s" % (k, e))
verifie(faits >= 4 * refus, "formes au hasard : %d faites, %d refusées" % (faits, refus))
# les mêmes îlots posés d'après de vraies courbes, avec le vrai RhinoCommon
import hors_rhino
import subprocess
if "--sans-rhinocommon" in sys.argv or hors_rhino.manque():
    print("SAUTÉ : pose avec RhinoCommon (%s)" % (hors_rhino.manque() or "demandé"))
else:
    verifie(subprocess.call([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "ilot.py"), os.path.normpath(os.path.join(ICI, "..")), "-", "-"]) == 0,
            "pose avec RhinoCommon")
print("%d essais, %d échec(s)" % (essais[0], len(fautes)))
sys.exit(1 if fautes else 0)
