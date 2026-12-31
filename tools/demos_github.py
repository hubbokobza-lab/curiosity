# -*- coding: utf-8 -*-
"""Démonstrations de la palette en images animées, pour la page GitHub : docs/demos/<clé>-clair.webp et <clé>-sombre.webp.

    uv run --no-project --with pillow python -B tools/demos_github.py [dossier des planches] [clé…]

Les planches et les courbes viennent de rhino/palette/demos/ (tools/demos_palette.py). Le dessin et les instants sont ceux de plugin/PaletteDemo.cs,
classe DessinDemo : les changer là-bas demande de les changer ici."""
import glob
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageDraw, ImageFont

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "docs", "demos")
LARGEUR, HAUTEUR, NET, BORD = 320, 200, 2, 12        # points ; NET : pixels par point dans les planches
E = 2 * NET                                          # dessin deux fois plus fin que l'image rendue, puis réduit
IMAGES = 20                                          # par seconde
TRACE, POSE, VA, TIRE = (.2, 1.15), (1.25, 1.6), (1.65, 2.05), (2.2, 3.1)
TYPE0, UN_TYPE, EFFACE, SECOND = 3.7, .55, .2, 1.3
BLEU = (38, 120, 240)
FLECHE = [(0, 0), (0, 14.5), (3.4, 11.4), (5.7, 16.6), (8.1, 15.5), (5.9, 10.5), (10.4, 10.2)]
THEMES = {"clair": ((246, 246, 246), (28, 28, 30)), "sombre": ((43, 43, 45), (236, 236, 238))}


def lire(fichier):
    d = {"types": [], "courbe": [], "points": [], "titre": "Changer de type", "tire": [0]}
    for l in open(fichier, encoding="utf-8"):
        t = l.split()
        if not t or l[0] == "#":
            continue
        if t[0] == "type":
            d["types"].append(l[5:].strip())
        elif t[0] == "titre":
            d["titre"] = l[6:].strip()
        else:
            v = [float(x) for x in t[1:]]
            if t[0] in ("courbe", "points"):
                d[t[0]].append(list(zip(v[::2], v[1::2])))
            else:
                d[t[0]] = v
    return d


def doux(t, a, b):
    t = max(0., min(1., (t - a) / (b - a)))
    return t * t * (3 - 2 * t)


def entre(a, b, t):
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def debut(p, part):
    """Le début de la ligne, jusqu'à cette part de sa longueur."""
    reste, r = part * sum(math.dist(a, b) for a, b in zip(p, p[1:])), [p[0]]
    for a, b in zip(p, p[1:]):
        if reste <= 0:
            break
        l = math.dist(a, b)
        r.append(b if l <= reste else entre(a, b, reste / l))
        reste -= l
    return r


class Demo:
    def __init__(self, texte, theme):
        self.d = d = lire(texte)
        self.planche = Image.open(texte[:-4] + "-%s.png" % theme).convert("RGBA")
        self.fond, self.encre = THEMES[theme]
        self.second = SECOND if "puis" in d else 0
        self.types0 = TYPE0 + self.second
        self.part0 = self.types0 + len(d["types"]) * UN_TYPE + .35
        self.duree = self.part0 + EFFACE + .15
        self.police = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", 13 * E)

    def ici(self, p):
        return (p[0] + BORD) * E, (p[1] + BORD) * E

    def calque(self, dessine):
        """Dessine en couleur transparente par-dessus l'image."""
        c = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        dessine(ImageDraw.Draw(c))
        self.im.alpha_composite(c)

    def trait(self, g, P, couleur, l):
        P = [self.ici(p) for p in P]
        g.line(P, fill=couleur, width=round(l * E), joint="curve")
        r = l * E / 2
        for x, y in (P[0], P[-1]):
            g.ellipse((x - r, y - r, x + r, y + r), fill=couleur)

    def case(self, n, de, a):
        x0, y0, l, h, col = self.d["image"]
        n, col = int(n), int(col)
        x, y = n % col * l, n // col * h
        c = self.planche.crop([round(v * NET) for v in (x + l * de, y, x + l * a, y + h)])
        if c.width:
            c = c.resize((c.width * E // NET, c.height * E // NET), Image.NEAREST)
            self.im.alpha_composite(c, tuple(round(v) for v in self.ici((x0 + round(l * de * NET) / NET, y0))))

    def ligne(self, P, trace):
        if len(P) < 2:
            return
        if self.d.get("plein", [0])[0] and trace >= 1:
            self.calque(lambda g: g.polygon([self.ici(p) for p in P], fill=BLEU + (31,)))
        self.trait(ImageDraw.Draw(self.im), P, BLEU, 1.8)

    def grille(self, Q, trace, pose):
        if trace < 1:
            return
        n = int(self.d["grille"][1])

        def dessine(g):
            if pose <= 0:
                k, v = int(self.d["isos"][0]), self.d["isos"][1:]
                P = list(zip(v[::2], v[1::2]))
                for i in range(0, len(P), k):
                    self.trait(g, P[i:i + k], BLEU + (128,), .8)
            for i, p in enumerate(Q):
                for q in ([Q[i + 1]] if (i + 1) % n else []) + ([Q[i + n]] if i + n < len(Q) else []):
                    m = max(1, int(math.dist(p, q) / 4.8))
                    for j in range(m):
                        g.line([self.ici(entre(p, q, j / m)), self.ici(entre(p, q, (j + .5) / m))], fill=BLEU + (153,), width=round(.8 * E))
        self.calque(dessine)

    def image(self, t):
        d, T = self.d, self.second
        n, tire = len(d["courbe"]), int(d["tire"][0])
        tire2, geste = [int(v) for v in d["puis"]] if T else (tire, n - 1)
        etape = round(doux(t, *TIRE) * geste + (doux(t, TIRE[0] + T, TIRE[1] + T) * (n - 1 - geste) if T else 0))
        type_ = min(len(d["types"]), math.floor((t - self.types0) / UN_TYPE) + 1)
        case = n - 1 + type_ if type_ > 0 else etape
        case = d["cases"][case] if "cases" in d else case
        courbe, points = d["courbe"][etape], d["points"][etape]
        trace, pose = doux(t, *TRACE), doux(t, *POSE)
        ligne = debut(courbe, trace) if trace < 1 else courbe
        dessus = d.get("dessus", [0])[0]
        self.im = Image.new("RGBA", ((LARGEUR + 2 * BORD) * E, (HAUTEUR + 2 * BORD) * E), self.fond)
        if d.get("decor", [-1])[0] >= 0 and pose < 1:
            self.case(d["decor"][0], pose, 1)
        if not dessus:
            self.ligne(ligne, trace)
        if pose > 0:
            self.case(case, 0, pose)
        efface = d.get("seul", [0])[0] and type_ > 0
        if dessus and not efface:
            self.ligne(ligne, trace)
        if "grille" in d:
            self.grille(points, trace, pose)
        second = T and t >= TIRE[1] + .1
        rang, decale = (tire2, T) if second else (tire, 0)
        tenu = TIRE[0] + decale - .1 <= t < TIRE[1] + decale + .1
        g = ImageDraw.Draw(self.im)
        for i, p in enumerate([] if efface else points):
            k = min(range(len(courbe)), key=lambda j: math.dist(courbe[j], p))
            if trace >= 1 or ("grille" not in d and t > TRACE[0] and (len(ligne) - 1 > k or k == 0)):
                (x, y), saisi = self.ici(p), i == rang and tenu
                for r, c in ((5.2 if saisi else 3.7, (255, 255, 255) if saisi else BLEU), (3.8 if saisi else 2.3, BLEU if saisi else (255, 255, 255))):
                    g.ellipse((x - r * E, y - r * E, x + r * E, y + r * E), fill=c)
        bout = ligne[-1]
        curseur = bout if t < VA[0] else entre(bout, points[tire], doux(t, *VA)) if t < VA[1] else points[tire]
        if second:
            curseur = entre(curseur, points[tire2], doux(t, TIRE[1] + .1, TIRE[0] + T - .1))
        F = [self.ici((curseur[0] + x, curseur[1] + y)) for x, y in FLECHE]
        g.polygon(F, fill=(25, 25, 27))
        g.line(F + F[:2], fill=(255, 255, 255), width=round(1.2 * E), joint="curve")
        if type_ > 0:
            g.text(self.ici((0, 0)), "%s : %s" % (d["titre"], d["types"][type_ - 1]), font=self.police, fill=self.encre)
        im = self.im.convert("RGB").reduce(E // NET)
        part = doux(t, self.part0, self.part0 + EFFACE)
        return Image.blend(im, Image.new("RGB", im.size, self.fond), part) if part else im


def fabriquer(texte, theme):
    demo = Demo(texte, theme)
    images, durees = [], []
    for i in range(int(demo.duree * IMAGES)):        # une image qui ne change pas dure plus longtemps
        im = demo.image(i / IMAGES)
        if images and im.tobytes() == images[-1].tobytes():
            durees[-1] += 1000 // IMAGES
        else:
            images.append(im)
            durees.append(1000 // IMAGES)
    sortie = os.path.join(SORTIE, "%s-%s.webp" % (os.path.basename(texte)[:-4], theme))
    images[0].save(sortie, save_all=True, append_images=images[1:], duration=durees, loop=0, quality=82, method=6, minimize_size=True)
    return "%-24s %3d images, %.1f s, %d Ko" % (os.path.basename(sortie), len(images), sum(durees) / 1000, os.path.getsize(sortie) // 1024)


if __name__ == "__main__":
    args = sys.argv[1:]
    source = args.pop(0) if args and os.path.isdir(args[0]) else os.path.join(RACINE, "rhino", "palette", "demos")
    textes = [f for f in sorted(glob.glob(os.path.join(source, "*.txt"))) if not args or os.path.basename(f)[:-4] in args]
    if not textes:
        sys.exit("Aucune démonstration dans " + source)
    os.makedirs(SORTIE, exist_ok=True)
    with ProcessPoolExecutor(4) as p:
        for r in p.map(fabriquer, *zip(*[(f, c) for f in textes for c in THEMES])):
            print(r)
