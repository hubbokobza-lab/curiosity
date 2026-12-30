# -*- coding: utf-8 -*-
"""Fabrique plugin/palette.ico, l'icône de l'onglet de la palette, d'après rhino/palette/icones/catalogue.svg : le tracé en
blanc sur un carré bleu, lisible sur fond clair comme sur fond sombre. Python seul, sans bibliothèque ni Rhino.
Lancer après une retouche du dessin : python3 -B tools/palette_icone.py"""
import os
import re
import struct

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FOND = (40, 110, 200)      # accent de Curiosity (gdl_picker.ACCENT)
TAILLES = (16, 20, 24, 32, 48, 64)


def segments():
    """Côtés des carrés du catalogue (tracés en M H V Z)."""
    out = []
    with open(os.path.join(RACINE, "rhino", "palette", "icones", "catalogue.svg"), encoding="utf-8") as f:
        for d in re.findall(r' d="([^"]*)"', f.read()):
            x = y = dx = dy = 0.0
            for op, v in re.findall(r"([MHVZ])([^MHVZ]*)", d):
                n = [float(t) for t in v.split()]
                a, b = (n if op == "M" else (n[0], y) if op == "H" else (x, n[0]) if op == "V" else (dx, dy))
                if op == "M":
                    dx, dy = a, b
                else:
                    out.append((x, y, a, b))
                x, y = a, b
    return out


def image(n, segs):
    """Pixels BVRA, de bas en haut, d'une image n x n ; 4 x 4 échantillons par pixel."""
    lignes, s = [], 4
    for j in range(n):
        for i in range(n):
            fond = trait = 0
            for q in range(s * s):
                px, py = (i + (q % s + 0.5) / s) * 20.0 / n, (j + (q // s + 0.5) / s) * 20.0 / n
                cx, cy = max(abs(px - 10) - 6.5, 0), max(abs(py - 10) - 6.5, 0)
                if cx * cx + cy * cy > 3.5 ** 2:          # carré à coins arrondis
                    continue
                fond += 1
                x, y = 10 + (px - 10) / 0.8, 10 + (py - 10) / 0.8        # dessin réduit à 80 %
                for x1, y1, x2, y2 in segs:
                    t = ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / ((x2 - x1) ** 2 + (y2 - y1) ** 2)
                    t = min(1.0, max(0.0, t))
                    if (x - x1 - t * (x2 - x1)) ** 2 + (y - y1 - t * (y2 - y1)) ** 2 <= 0.85 ** 2:
                        trait += 1
                        break
            c = [round(f + (255 - f) * trait / fond) if fond else 0 for f in FOND]
            lignes.append(bytes((c[2], c[1], c[0], round(255 * fond / (s * s)))))
    return b"".join(b"".join(lignes[j * n:(j + 1) * n]) for j in reversed(range(n)))


def ico(chemin):
    segs, images = segments(), []
    for n in TAILLES:
        masque = b"\0" * (((n + 31) // 32) * 4 * n)
        images.append(struct.pack("<IiiHHIIiiII", 40, n, 2 * n, 1, 32, 0, 0, 0, 0, 0, 0) + image(n, segs) + masque)
    pos, tete = 6 + 16 * len(images), struct.pack("<HHH", 0, 1, len(images))
    for n, d in zip(TAILLES, images):
        tete += struct.pack("<BBBBHHII", n, n, 0, 0, 1, 32, len(d), pos)
        pos += len(d)
    with open(chemin, "wb") as f:
        f.write(tete + b"".join(images))


if __name__ == "__main__":
    ico(os.path.join(RACINE, "plugin", "palette.ico"))
    print("plugin/palette.ico : %s" % ", ".join("%d" % n for n in TAILLES))
