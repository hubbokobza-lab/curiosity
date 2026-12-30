# -*- coding: utf-8 -*-
"""Rendus de contrôle du plateau des pieds de meuble, hors de Rhino : le maillage de rhino/pieds_plan.plateau vu en
axonométrie (faces triées de l'arrière vers l'avant, ombrées selon leur pente), et la coupe du chant.
    python3 -B tools/rendu_plateau.py [dossier]      # un SVG par chant, et la planche des cinq (travail/revue/pieds-corniches)"""
from __future__ import division, print_function
import io
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
import pieds_plan as PL
import gdl_quads

LUMIERE = (-0.45, -0.55, 0.70)
CAS = [("droit", {}, u"Droit"),
       ("arrondi", {"plateau_rayon": 0.008}, u"Arrondi, rayon 8 mm"),
       ("arrondi", {"plateau_rayon": 0.015}, u"Arrondi en demi-rond (rayon 15 mm)"),
       ("biseau", {"plateau_biseau_cote": "dessus", "plateau_biseau": 0.008}, u"Biseauté dessus, 8 mm à 45°"),
       ("biseau", {"plateau_biseau_cote": "dessous", "plateau_biseau": 0.012, "plateau_biseau_angle": 30.0}, u"Biseauté dessous, 12 mm à 30°"),
       ("biseau", {"plateau_biseau_cote": "deux", "plateau_biseau": 0.006}, u"Biseauté dessus et dessous, 6 mm"),
       ("quart", {"plateau_rayon": 0.020}, u"Quart-de-rond, rayon 20 mm"),
       ("aminci", {"plateau_biseau": 0.006, "plateau_biseau_angle": 30.0}, u"Aminci par dessous, chant visible 6 mm")]


def vue(p, az=-38.0, haut=24.0):
    a, h = math.radians(az), math.radians(haut)
    x = p[0] * math.cos(a) - p[1] * math.sin(a)
    y = p[0] * math.sin(a) + p[1] * math.cos(a)
    return x, y * math.sin(h) + p[2] * math.cos(h), y * math.cos(h) - p[2] * math.sin(h)      # écran x, écran y, profondeur


def normale(P):
    n = [0.0, 0.0, 0.0]
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    l = math.sqrt(sum(c * c for c in n)) or 1.0
    return [c / l for c in n]


def dessin(chant, reglages, titre, x0=0.0, y0=0.0, L=430.0, H=300.0, teinte=(196, 160, 112)):
    """Morceau de SVG : un coin de plateau de 3 cm d'épaisseur, angle arrondi de 4 cm en plan, et la coupe de son chant."""
    v = dict({"plateau_chant": chant, "plateau_epaisseur": 0.030, "plateau_angles": 0.04}, **reglages)
    pl = PL.plateau([(0, 0), (0.34, 0), (0.34, 0.22), (0, 0.22)], v, 0.0, gdl_quads.reunir_faces)
    S = pl["sommets"]
    ech = (L - 40.0) / 0.52
    faces = []
    for f in pl["faces"]:
        P = [S[i] for i in f]
        n = normale(P)
        ecran = [vue(p) for p in P]
        if sum((ecran[i][0] * ecran[(i + 1) % len(f)][1] - ecran[(i + 1) % len(f)][0] * ecran[i][1]) for i in range(len(f))) <= 0:
            continue                                 # face tournée vers l'arrière
        l = max(0.0, sum(a * b for a, b in zip(n, LUMIERE)) / math.sqrt(sum(c * c for c in LUMIERE)))
        k = 0.50 + 0.55 * l
        faces.append((sum(e[2] for e in ecran) / len(ecran), ecran, tuple(min(255, int(c * k)) for c in teinte)))
    faces.sort(key=lambda t: -t[0])
    out = [u'<rect x="%.0f" y="%.0f" width="%.0f" height="%.0f" fill="#f4f2ee"/>' % (x0, y0, L, H)]
    cx, cy = x0 + L * 0.50, y0 + H * 0.42
    for _d, ecran, rgb in faces:
        pts = u" ".join(u"%.1f,%.1f" % (cx + (e[0] - 0.19) * ech, cy - (e[1] + 0.02) * ech) for e in ecran)
        out.append(u'<polygon points="%s" fill="rgb(%d,%d,%d)" stroke="rgb(%d,%d,%d)" stroke-width="0.5"/>' % ((pts,) + rgb + rgb))
    # coupe du chant, à l'échelle 2
    q = 2000.0
    px, py = x0 + L - 28.0, y0 + H - 92.0
    prof = [(-0.055, 0.0)] + [(-d, z) for d, z in pl["profil"]] + [(-0.055, -0.030)]
    out.append(u'<polygon points="%s" fill="#d9c7a6" stroke="#333" stroke-width="1.2"/>'
               % u" ".join(u"%.1f,%.1f" % (px + a * q, py - b * q) for a, b in prof))
    out.append(u'<text x="%.0f" y="%.0f" font-family="Helvetica" font-size="15" fill="#222">%s</text>' % (x0 + 14, y0 + 24, titre))
    out.append(u'<text x="%.0f" y="%.0f" font-family="Helvetica" font-size="11" fill="#666">coupe du chant (épaisseur 30 mm) · %d faces, %d triangles</text>'
               % (x0 + 14, y0 + H - 10, len(pl["faces"]), sum(1 for f in pl["faces"] if len(f) == 3)))
    return out


def svg(morceaux, L, H):
    return u'<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">\n%s\n</svg>\n' % (L, H, L, H, u"\n".join(morceaux))


def main(dossier):
    if not os.path.isdir(dossier):
        os.makedirs(dossier)
    tout, ecrits = [], []
    for i, (chant, r, titre) in enumerate(CAS):
        nom = os.path.join(dossier, "plateau_chant_%d_%s.svg" % (i + 1, chant))
        with io.open(nom, "w", encoding="utf-8") as f:
            f.write(svg(dessin(chant, r, titre), 430, 300))
        ecrits.append(nom)
        tout += dessin(chant, r, titre, 10 + 440 * (i % 3), 10 + 310 * (i // 3))
    nom = os.path.join(dossier, "plateau_chants.svg")
    with io.open(nom, "w", encoding="utf-8") as f:
        haut = max(1330, 20 + 310 * ((len(CAS) + 2) // 3))      # carrée : l'aperçu de macOS (qlmanage) rogne sinon
        f.write(svg([u'<rect width="1330" height="%d" fill="#ffffff"/>' % haut] + tout, 1330, haut))
    for n in ecrits + [nom]:
        print(n)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, "..", "travail", "revue", "pieds-corniches"))
