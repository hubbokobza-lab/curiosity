# -*- coding: utf-8 -*-
"""Sièges autour d'une table (rhino/assises_plan.py) : nombre par côté, côtés vides, bouts, contours sans angle,
recul, sièges tirés, pieds de table évités. Aucun siège ne doit toucher son voisin, ni entrer dans un pied.

    python3 -B tools/test_assises.py            # essais
    python3 -B tools/test_assises.py --pose     # et la pose par le vrai RhinoCommon, hors de Rhino (Mac, Rhino 9 installé)
    python3 -B tools/test_assises.py --rendus   # et les planches de contrôle (travail/revue/pieds-corniches/assises.svg)

Sans Rhino. Les rectangles des sièges sont comparés deux à deux (axes séparateurs).
"""
from __future__ import division, print_function
import sys, os, math, io, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import assises_plan as AP
import pieds_plan as PL

fautes = []


def verifier(ok, quoi):
    if not ok:
        fautes.append(quoi)
        print("  FAUTE : " + quoi)


def rect(L, l):
    return [(0.0, 0.0), (L, 0.0), (L, l), (0.0, l)]


def rond(rx, ry, n=90):
    return {"pts": [(rx * math.cos(2 * math.pi * i / n), ry * math.sin(2 * math.pi * i / n)) for i in range(n)], "forme": "ronde"}


def pieds_coins(L, l, retrait=0.05, rayon=0.025):
    return [(x, y, rayon) for x in (retrait, L - retrait) for y in (retrait, l - retrait)]


def _axes(q):
    for (ax, ay), (bx, by) in zip(q, q[1:] + q[:1]):
        d = math.hypot(bx - ax, by - ay) or 1.0
        yield (-(by - ay) / d, (bx - ax) / d)


def se_touchent(a, b, jeu=1e-4):
    """Deux polygones convexes se recouvrent-ils de plus de « jeu » ?"""
    for nx, ny in list(_axes(a)) + list(_axes(b)):
        pa, pb = [x * nx + y * ny for x, y in a], [x * nx + y * ny for x, y in b]
        if max(pa) - jeu <= min(pb) or max(pb) - jeu <= min(pa):
            return False
    return True


def sieges(o, r):
    r = AP.reglages(r)
    return [AP.emprise(pl, r["largeur"], r["profondeur"]) for pl in o["places"]]


def controle(nom, c, r, pieds=None, attendu=None, total=None):
    o = AP.places(c, r, pieds)
    S = sieges(o, r)
    if attendu is not None:
        verifier(o["par_cote"] == attendu, "%s : %s par côté, attendu %s" % (nom, o["par_cote"], attendu))
    if total is not None:
        verifier(len(o["places"]) == total, "%s : %d sièges, attendu %d" % (nom, len(o["places"]), total))
    for i in range(len(S)):
        for j in range(i + 1, len(S)):
            verifier(not se_touchent(S[i], S[j]), "%s : les sièges %d et %d se touchent" % (nom, i + 1, j + 1))
    for q in pieds or []:
        carre = [(q[0] + sx * q[2] * 0.7, q[1] + sy * q[2] * 0.7) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i, s in enumerate(S):
            verifier(not se_touchent(s, carre), "%s : le siège %d tombe sur un pied de la table" % (nom, i + 1))
    ctr = PL.contour(c).centre()
    for i, pl in enumerate(o["places"]):
        vx, vy = ctr[0] - pl["bord"][0], ctr[1] - pl["bord"][1]
        verifier(vx * pl["avant"][0] + vy * pl["avant"][1] > 0, "%s : le siège %d tourne le dos à la table" % (nom, i + 1))
        verifier(abs(math.hypot(*pl["avant"]) - 1.0) < 1e-6, "%s : direction du siège %d non unitaire" % (nom, i + 1))
    return o


def essais():
    print("Table rectangulaire")
    T = rect(1.60, 0.80)
    P4 = pieds_coins(1.60, 0.80)
    o = controle("160 x 80", T, {}, P4, [2, 1, 2, 1], 6)
    for i in (0, 2):                       # centrés sur leur côté
        xs = [pl["bord"][0] for pl in o["places"] if pl["cote"] == i]
        verifier(abs(sum(xs) / len(xs) - 0.80) < 1e-6, "160 x 80 : sièges du côté %d non centrés" % (i + 1))
    controle("160 x 80 sans bouts", T, {"bouts": False}, P4, [2, 0, 2, 0], 4)
    controle("160 x 80 contre un mur", T, {"mode": "main", "cotes": [-1, -1, 0, -1]}, P4, [2, 1, 0, 1], 4)
    controle("160 x 80, 3 par côté demandés", T, {"mode": "main", "cotes": [3, 0, 3, 0]}, P4, [2, 0, 2, 0], 4)
    o = AP.places(T, {"mode": "main", "cotes": [3, 0, 3, 0]}, P4)
    verifier(len(o["messages"]) == 2, "160 x 80 : la réduction de 3 à 2 sièges n'est pas dite (%d message)" % len(o["messages"]))
    controle("240 x 100", rect(2.40, 1.00), {}, pieds_coins(2.40, 1.00), [3, 1, 3, 1], 8)
    controle("240 x 100, places de 80", rect(2.40, 1.00), {"place": 0.80}, pieds_coins(2.40, 1.00), [2, 1, 2, 1], 6)
    controle("160 x 70, étroite", rect(1.60, 0.70), {}, pieds_coins(1.60, 0.70), [2, 1, 2, 1], 6)
    controle("120 x 60, sièges enfoncés", rect(1.20, 0.60), {"recul": -0.30}, [], total=None)
    controle("carrée 90", rect(0.90, 0.90), {}, pieds_coins(0.90, 0.90), [1, 1, 1, 1], 4)
    controle("160 x 80 tirés", T, {"recul": 0.10}, P4, [2, 1, 2, 1], 6)
    o = controle("160 x 80 un sur deux", T, {"alterne": True}, P4, total=6)
    verifier([pl["tire"] for pl in o["places"]] == [False, True] * 3, "un sur deux : alternance fausse")
    verifier(all(abs(pl["recul"] - (0.20 if pl["tire"] else -0.10)) < 1e-9 for pl in o["places"]), "un sur deux : recul faux")

    print("Pieds de table")
    # un pied au milieu du grand côté, là où tomberait le siège du milieu : il glisse ou recule, et c'est dit
    P = pieds_coins(1.90, 0.90) + [(0.95, 0.05, 0.03), (0.95, 0.85, 0.03)]
    o = controle("190 x 90, pied au milieu", rect(1.90, 0.90), {"place": 0.50}, P, [3, 1, 3, 1], 8)
    verifier(any(pl["gene"] for pl in o["places"]), "pied au milieu : aucun siège signalé comme gêné")
    verifier(any(u"pied de la table" in m for m in o["messages"]), "pied au milieu : pas de message")
    # deux sièges sur 2,40 m et un pied sous le premier : il a la place de glisser, il ne recule pas
    o = controle("240 x 90, pied sous un siège", rect(2.40, 0.90), {"mode": "main", "cotes": [2, 0, 0, 0]}, [(0.70, 0.05, 0.03)], [2, 0, 0, 0], 2)
    verifier(o["places"][0]["gene"] and abs(o["places"][0]["recul"] + 0.10) < 1e-9 and abs(o["places"][0]["bord"][0] - 0.70) > 0.27,
             "pied sous un siège : le siège n'a pas glissé (%s)" % (o["places"][0],))
    random.seed(4)
    for k in range(300):
        L, l = random.uniform(0.6, 3.2), random.uniform(0.6, 1.4)
        r = {"place": random.uniform(0.45, 0.9), "recul": random.uniform(-0.3, 0.3), "alterne": random.random() < 0.3,
             "largeur": random.uniform(0.40, 0.70), "profondeur": random.uniform(0.40, 0.60)}
        n = random.randint(0, 2)
        P = pieds_coins(L, l, random.uniform(0.03, 0.2)) + [((j + 1) * L / (n + 1), y, 0.03) for j in range(n) for y in (0.05, l - 0.05)]
        controle("hasard %d (%.2f x %.2f)" % (k, L, l), rect(L, l), r, P)

    print("Polygones")
    hexa = [(0.9 * math.cos(math.pi * i / 3), 0.9 * math.sin(math.pi * i / 3)) for i in range(6)]
    controle("hexagone de 90", hexa, {}, [], [1] * 6, 6)
    en_l = [(0, 0), (2.0, 0), (2.0, 0.8), (0.8, 0.8), (0.8, 2.0), (0, 2.0)]
    o = controle("table en L", en_l, {"recul": 0.05}, [])
    verifier(len(o["places"]) >= 6, "table en L : %d sièges seulement" % len(o["places"]))
    tri = [(0, 0), (1.6, 0), (0.8, 1.4)]
    controle("triangle", tri, {}, [], total=None)
    verifier(AP.bouts(rect(1.6, 0.8)) == [1, 3] and AP.bouts(rect(0.9, 0.9)) == [] and AP.bouts(hexa) == [], "bouts mal reconnus")

    print("Contours sans angle")
    o = controle("ronde de 120, 5 sièges", rond(0.60, 0.60), {"mode": "main", "nombre": 5}, [], [5], 5)
    A = [math.atan2(pl["bord"][1], pl["bord"][0]) for pl in o["places"]]
    ecarts = [(A[(i + 1) % 5] - A[i]) % (2 * math.pi) for i in range(5)]
    verifier(max(ecarts) - min(ecarts) < 0.02, "ronde : sièges inégalement répartis (%s)" % ["%.3f" % e for e in ecarts])
    verifier(all(abs(pl["avant"][0] + pl["bord"][0] / 0.6) < 0.02 and abs(pl["avant"][1] + pl["bord"][1] / 0.6) < 0.02 for pl in o["places"]),
             "ronde : sièges non tournés vers le centre")
    controle("ronde de 120, automatique", rond(0.60, 0.60), {}, [], [6], 6)
    controle("ronde de 120, pied central", rond(0.60, 0.60), {}, [(0.0, 0.0, 0.20)], [6], 6)
    controle("ovale 220 x 110", rond(1.10, 0.55), {}, [], total=None)
    # fauteuils larges : ils se rejoignent sous le plateau avant que le bord soit plein
    controle("ronde de 120, fauteuils de 70", rond(0.60, 0.60), {"largeur": 0.70, "profondeur": 0.60}, [], total=None)
    o = controle("ronde de 120, 6 fauteuils de 70 demandés", rond(0.60, 0.60), {"largeur": 0.70, "profondeur": 0.60, "mode": "main", "nombre": 6}, [])
    verifier(0 < len(o["places"]) < 6 and o["messages"], "6 fauteuils de 70 autour d'une ronde de 120 : acceptés sans rien dire")
    for k in range(150):
        rx = random.uniform(0.35, 1.4)
        ry = rx * random.uniform(0.5, 1.0)
        controle("ovale au hasard %d (%.2f x %.2f)" % (k, rx, ry), rond(rx, ry),
                 {"largeur": random.uniform(0.35, 0.9), "profondeur": random.uniform(0.35, 0.9), "recul": random.uniform(-0.3, 0.3),
                  "alterne": random.random() < 0.3}, [(rx * 0.8 * math.cos(t), ry * 0.8 * math.sin(t), 0.02) for t in (0.8, 2.3, 3.9, 5.5)][:random.choice((0, 4))])
    o = AP.places(rond(0.45, 0.45), {"mode": "main", "nombre": 12})
    verifier(len(o["places"]) < 12 and o["messages"], "ronde de 90 : 12 sièges acceptés sans rien dire")
    o = AP.places(rond(0.60, 0.60), {"mode": "main", "nombre": 4, "depart": 90.0})
    verifier(abs(o["places"][0]["bord"][0]) < 0.03 and o["places"][0]["bord"][1] > 0.59, "ronde : départ à 90° mal placé")

    print("Cas limites")
    verifier(AP.places([], {})["places"] == [], "contour vide")
    verifier(AP.places(rect(0.3, 0.3), {})["places"] == [], "table de 30 cm : des sièges")
    verifier(AP.places(T, {"mode": "main", "cotes": [0, 0, 0, 0]})["places"] == [], "tous les côtés vides : des sièges")


# ----------------------------------------------------------------------------
# Planches de contrôle
# ----------------------------------------------------------------------------
def _svg_cas(titre, c, r, pieds, mur, x0, y0, k):
    o = AP.places(c, r, pieds)
    rr = AP.reglages(r)
    c = PL.contour(c)
    xs, ys = [p[0] for p in c.pts], [p[1] for p in c.pts]
    cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
    P = lambda p: "%.1f,%.1f" % (x0 + (p[0] - cx) * k, y0 - (p[1] - cy) * k)
    out = []
    if mur is not None:
        (ax, ay), (bx, by) = mur
        out.append('<polygon points="%s" fill="#c9c4bb"/>' % " ".join(P(q) for q in ((ax, ay), (bx, by), (bx, by + 0.12), (ax, ay + 0.12))))
    for pl, s in zip(o["places"], sieges(o, r)):
        out.append('<polygon points="%s" fill="%s" stroke="#5b4a3a" stroke-width="1.2"/>'
                   % (" ".join(P(q) for q in s), "#e9c9a6" if pl["tire"] else "#f3e2cc"))
        ax, ay = pl["avant"]
        d = (pl["p"][0] - ax * (rr["profondeur"] - 0.04), pl["p"][1] - ay * (rr["profondeur"] - 0.04))    # le dossier
        t = (-ay * rr["largeur"] / 2.0, ax * rr["largeur"] / 2.0)
        out.append('<polyline points="%s %s" stroke="#5b4a3a" stroke-width="3.5" fill="none"/>'
                   % (P((d[0] - t[0], d[1] - t[1])), P((d[0] + t[0], d[1] + t[1]))))
    out.append('<polygon points="%s" fill="#d9b382" fill-opacity="0.82" stroke="#5b4a3a" stroke-width="1.6"/>' % " ".join(P(q) for q in c.pts))
    for q in pieds or []:
        x, y = P(q).split(",")
        out.append('<circle cx="%s" cy="%s" r="%.1f" fill="#5b4a3a"/>' % (x, y, q[2] * k))
    out.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-family="Helvetica" font-size="15" fill="#222">%s</text>' % (x0, y0 + 205, titre))
    out.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-family="Helvetica" font-size="12" fill="#666">%d sièges ; par côté : %s</text>'
               % (x0, y0 + 224, len(o["places"]), ", ".join(str(n) for n in o["par_cote"])))
    return out


def rendus():
    k = 135.0
    T = rect(1.60, 0.80)
    cas = [(u"Table de 160 × 80 : 6 sièges (automatique)", T, {}, pieds_coins(1.60, 0.80), None),
           (u"Table ronde de 120 : 5 sièges", rond(0.60, 0.60), {"mode": "main", "nombre": 5, "depart": 90.0}, [(0.0, 0.0, 0.14)], None),
           (u"Contre un mur : côté 3 laissé vide", T, {"mode": "main", "cotes": [-1, -1, 0, -1]}, pieds_coins(1.60, 0.80),
            ((-0.9, 0.80), (2.5, 0.80))),
           (u"Table de 240 × 100, un siège sur deux tiré", rect(2.40, 1.00), {"alterne": True}, pieds_coins(2.40, 1.00), None),
           (u"Hexagone de 90 de côté", [(0.9 * math.cos(math.pi * i / 3), 0.9 * math.sin(math.pi * i / 3)) for i in range(6)], {}, [], None),
           (u"Ovale de 220 × 110, sièges tirés de 10 cm", rond(1.10, 0.55), {"recul": 0.10}, [], None)]
    W, H = 1500, 1500          # carrée : l'aperçu de macOS rogne ce qui ne l'est pas
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
           '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H)]
    for i, (titre, c, r, pieds, mur) in enumerate(cas):
        out += _svg_cas(titre, c, r, pieds, mur, 375 + 750 * (i % 2), 230 + 500 * (i // 2), k)
    out.append("</svg>")
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "travail", "revue", "pieds-corniches")
    if not os.path.isdir(d):
        os.makedirs(d)
    f = os.path.join(d, "assises.svg")
    with io.open(f, "w", encoding="utf-8") as h:
        h.write(u"\n".join(out))
    print("Planche : " + os.path.normpath(f))


def pose():
    """Tables posées par le vrai RhinoCommon, hors de Rhino (tools/hors_rhino/assises.py) ; sautée sans Rhino 9."""
    import subprocess
    ici = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, ici)
    import hors_rhino
    if hors_rhino.manque():
        print("Pose hors Rhino sautée : il manque %s." % hors_rhino.manque())
        return
    r = subprocess.run([sys.executable, "-B", os.path.join(ici, "hors_rhino.py"), os.path.join(ici, "hors_rhino", "assises.py"),
                        os.path.dirname(ici)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    t = r.stdout.decode("utf-8", "replace")
    print(t[-2500:])
    verifier("Bilan : 0 " in t, "pose hors Rhino en défaut")


if __name__ == "__main__":
    essais()
    if "--pose" in sys.argv:
        pose()
    if "--rendus" in sys.argv:
        rendus()
    print("Bilan : %d défaut(s)" % len(fautes))
    sys.exit(1 if fautes else 0)
