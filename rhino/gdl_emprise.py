# -*- coding: utf-8 -*-
"""Disposition dans une emprise : remplir un contour fermé d'éléments, sans Rhino (Python pur).

Cinq modes, pour ne plus placer les objets un par un :

    serre(...)  « nesting » : des rectangles de tailles variées, écart réglable, sans chevauchement ni
                débord (cadres sur un mur, vitrines dans une pièce). Stratégies : grille, rangées
                alignées (bas, haut, centre), accrochage « salon » autour d'un axe, aléatoire tassé.
    contour(...) le long du contour : chaque élément adossé au bord, face vers l'intérieur, au pas et au
                retrait réglés, avec un passage libre devant lui (canapés, buffets, bibliothèques, bancs).
    semis(...)  des points répartis dans l'emprise : densité, distance minimale, mélange d'éléments
                avec proportions, variation de taille et de rotation (luminaires, végétation).
                Répartition aléatoire (Poisson) ou en trame (droite ou en quinconce, avec désordre).
    ligne(...)  à pas régulier le long d'une courbe, ouverte ou fermée (suspensions, bornes).
    rangee(...) à la même hauteur et à pas régulier sur un mur, hors de ses ouvertures (appliques).

Tout se passe dans le plan de l'emprise, en mètres : plan_local() donne ce plan (x horizontal, y vers
le haut pour un mur) et les coordonnées 2D du contour. gdl_disposer.py fait le lien avec Rhino (courbe,
blocs, fenêtre d'options) ; tools/test_emprise.py contrôle ce fichier hors Rhino.

Les réglages modulables (écart, taille, densité, distance, rotation) sont lus en chaque point par une
fonction reglage(nom, x, y, i, base) fournie par l'appelant (modulation) : elle rend la valeur modulée à
partir de la valeur réglée base (ou None : base). Le résultat est ensuite borné par BORNES.
"""
from __future__ import division, print_function, absolute_import
import math, random

# Réglages modulables : (minimum, maximum, pas). Le pas arrondit la valeur modulée (0 : aucun).
BORNES = {
    "ecart": (0.0, 5.0, 0.005),       # m, entre deux éléments (mode serré)
    "taille": (0.2, 3.0, 0.0),        # échelle de l'élément
    "densite": (0.0, 50.0, 0.0),      # éléments par m² (semis)
    "distance": (0.02, 20.0, 0.005),  # m, distance minimale entre deux points (semis)
    "rotation": (-360.0, 360.0, 0.0),  # degrés
    "pas": (0.0, 50.0, 0.005),        # m, d'un élément au suivant le long du contour (0 : largeur + écart)
    "retrait": (0.0, 5.0, 0.005),     # m, du mur au dos de l'élément (contour)
    "passage": (0.0, 5.0, 0.005),     # m, libre devant chaque élément (contour)
}


def borner(nom, x):
    lo, hi, pas = BORNES.get(nom, (None, None, 0.0))
    if not (x == x) or x in (float("inf"), float("-inf")):
        x = lo if lo is not None else 0.0
    if lo is not None:
        x = max(lo, x)
    if hi is not None:
        x = min(hi, x)
    if pas:
        x = round(x / pas) * pas
    return x


# ----------------------------------------------------------------------------
# Vecteurs (tuples de 3 flottants)
# ----------------------------------------------------------------------------
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else None


class Refus(Exception):
    """Emprise inutilisable : le message dit pourquoi, et quoi faire."""


# ----------------------------------------------------------------------------
# Plan de l'emprise
# ----------------------------------------------------------------------------
def plan_local(points, retourner=False, tol=0.005):
    """Contour 3D fermé (mètres, sans répéter le premier point) -> (origine, ex, ey, n, contour 2D, debout).

    n : normale (vers le haut pour un sol, vers la pièce pour un mur : sens du tracé ; retourner l'inverse).
    ex horizontal, ey = n × ex (vers le haut pour un mur). debout : le plan est vertical (mur)."""
    pts = [tuple(float(c) for c in p) for p in points]
    if len(pts) > 2 and math.sqrt(_dot(_sub(pts[0], pts[-1]), _sub(pts[0], pts[-1]))) < 1e-9:
        pts = pts[:-1]
    if len(pts) < 3:
        raise Refus("L'emprise n'a pas assez de points pour entourer une surface : il faut une courbe fermée ou une surface plane.")
    # normale de Newell (robuste pour un polygone non convexe)
    nx = ny = nz = 0.0
    for a, b in zip(pts, pts[1:] + pts[:1]):
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    n = _unit((nx, ny, nz))
    if n is None:
        raise Refus("L'emprise n'entoure aucune surface (points alignés ou aller-retour) : il faut une courbe fermée ou une surface plane.")
    o = tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
    taille = max(math.sqrt(_dot(_sub(p, o), _sub(p, o))) for p in pts)
    ecart = max(abs(_dot(_sub(p, o), n)) for p in pts)
    if ecart > max(tol, 0.002 * taille):
        raise Refus("L'emprise (courbe fermée ou surface) n'est pas plane (écart au plan : %.0f mm). Tracez-la dans un plan : "
                    "le sol, un mur, un plafond." % (ecart * 1000))
    debout = abs(n[2]) < 0.7
    if not debout and n[2] < 0:
        n = (-n[0], -n[1], -n[2])  # sol, plafond : normale vers le haut
    if retourner:
        n = (-n[0], -n[1], -n[2])
    if debout:
        ex = _unit(_cross((0.0, 0.0, 1.0), n))  # horizontal, le long du mur
        ex = (-ex[0], -ex[1], -ex[2])
    else:
        ex = _unit(_sub((1.0, 0.0, 0.0), tuple(n[k] * n[0] for k in range(3)))) or (0.0, 1.0, 0.0)
    ey = _cross(n, ex)
    if debout and ey[2] < 0:  # mur : y vers le haut
        ex = (-ex[0], -ex[1], -ex[2])
        ey = _cross(n, ex)
    poly = [(_dot(_sub(p, o), ex), _dot(_sub(p, o), ey)) for p in pts]
    controler(poly)
    return o, ex, ey, n, poly, debout


def vers_3d(o, ex, ey, x, y):
    return (o[0] + ex[0] * x + ey[0] * y, o[1] + ex[1] * x + ey[1] * y, o[2] + ex[2] * x + ey[2] * y)


def aire(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2.0


def boite(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def _croise(a, b, c, d):
    """Les segments [ab] et [cd] se coupent en un point intérieur aux deux."""
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = o(c, d, a), o(c, d, b), o(a, b, c), o(a, b, d)
    return ((d1 > 1e-12 and d2 < -1e-12) or (d1 < -1e-12 and d2 > 1e-12)) and \
           ((d3 > 1e-12 and d4 < -1e-12) or (d3 < -1e-12 and d4 > 1e-12))


def controler(poly):
    if aire(poly) < 0.01:
        raise Refus("L'emprise est trop petite (%.3f m², 0,01 m² au moins)." % aire(poly))
    n = len(poly)
    if n <= 400:
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            for j in range(i + 2, n):
                if i == 0 and j == n - 1:
                    continue
                if _croise(a, b, poly[j], poly[(j + 1) % n]):
                    raise Refus("Le contour de l'emprise se recoupe (en %.2f, %.2f dans son plan) : une emprise doit être "
                                "un contour simple." % (a[0], a[1]))


# ----------------------------------------------------------------------------
# Tests géométriques
# ----------------------------------------------------------------------------
def dedans(poly, x, y):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def _dist_bord(poly, x, y):
    best = float("inf")
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        dx, dy = x2 - x1, y2 - y1
        L = dx * dx + dy * dy
        t = 0.0 if L < 1e-18 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L))
        best = min(best, math.hypot(x - x1 - t * dx, y - y1 - t * dy))
    return best


def rect_dedans(poly, x0, y0, x1, y1, marge=0.0):
    """Le rectangle [x0,x1]×[y0,y1], agrandi de marge, est entièrement dans le contour."""
    x0, y0, x1, y1 = x0 - marge, y0 - marge, x1 + marge, y1 + marge
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        if not dedans(poly, x, y):
            return False
    for px, py in poly:  # un sommet du contour dans le rectangle : encoche
        if x0 < px < x1 and y0 < py < y1:
            return False
    r = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for a, b in zip(poly, poly[1:] + poly[:1]):
        for c, d in zip(r, r[1:] + r[:1]):
            if _croise(a, b, c, d):
                return False
    return True


def _libre(r, places, ecart):
    x0, y0, x1, y1 = r
    for q in places:
        if x0 < q[2] + ecart - 1e-9 and q[0] < x1 + ecart - 1e-9 and y0 < q[3] + ecart - 1e-9 and q[1] < y1 + ecart - 1e-9:
            return False
    return True


# ----------------------------------------------------------------------------
# Mode serré (nesting)
# ----------------------------------------------------------------------------
STRATEGIES = [("rangees", "Rangées alignées"), ("grille", "Grille"), ("salon", "Accrochage « salon » autour d'un axe"),
              ("tasse", "Aléatoire tassé")]
ALIGNEMENTS = [("bas", "En bas"), ("centre", "Au centre"), ("haut", "En haut")]


def _neutre(nom, x, y, i, base):
    return base


def _lire(reglage, nom, x, y, i, base):
    v = reglage(nom, x, y, i, base)
    return base if v is None else v


def serre(poly, tirer, strategie="rangees", ecart=0.05, marge=0.05, graine=1, maximum=0,
          alignement="bas", axe=0.5, reglage=None, pas=(0.0, 0.0), nombre=(0, 0)):
    """Remplit le contour 2D de rectangles. tirer(rng, i) -> (type, largeur, hauteur) : l'élément suivant.
    pas, nombre : en grille, entraxe et nombre de rangs dans le sens u (x) puis v (y) ; 0 : autant qu'il en tient, à l'écart.
    reglage(nom, x, y, i, base) -> valeur modulée de « ecart » ou « taille » (voir en tête du fichier).
    Rend [(type, cx, cy, largeur, hauteur)] (centres, dans le plan)."""
    rng = random.Random(graine)
    reglage = reglage or _neutre
    bx0, by0, bx1, by1 = boite(poly)
    maximum = int(maximum or 0) or 100000
    W, H = bx1 - bx0, by1 - by0

    def ec(x, y, i):
        return borner("ecart", _lire(reglage, "ecart", x, y, i, ecart))

    def element(i, x=None, y=None):
        t, w, h = tirer(rng, i)
        s = borner("taille", _lire(reglage, "taille", bx0 + W / 2 if x is None else x,
                                   by0 + H / 2 if y is None else y, i, 1.0))
        w, h = w * s, h * s
        return t, w, h

    places = []  # (x0, y0, x1, y1, type)

    def poser(t, x0, y0, w, h):
        places.append((x0, y0, x0 + w, y0 + h, t))

    def essai(x0, y0, w, h, g):
        r = (x0, y0, x0 + w, y0 + h)
        return rect_dedans(poly, r[0], r[1], r[2], r[3], marge) and _libre(r, places, g)

    finesse = max(0.01, min(W, H) / 400.0)
    if strategie == "grille":
        # cellules à la taille du plus grand élément proposé, centrées dans l'emprise
        echant = [tirer(random.Random(k), k) for k in range(40)]
        cw = max(e[1] for e in echant)
        ch = max(e[2] for e in echant)
        g = ec(bx0 + W / 2, by0 + H / 2, 0)
        reglee = any(pas) or any(nombre)
        if reglee:      # même calcul que la trame d'un semis ; deux cases ne se chevauchent jamais, et tout tient entre les marges
            (nc, px), (nl, py) = [(min(n, int(max(0.0, l) / p + 1e-6) + 1), p) for n, p, l in (
                (n, max(p, c), l) for (n, p), c, l in ((_rangs(max(0.0, W - 2 * marge - cw), cw + g, pas[0], nombre[0]), cw, W - 2 * marge - cw),
                                                       (_rangs(max(0.0, H - 2 * marge - ch), ch + g, pas[1], nombre[1]), ch, H - 2 * marge - ch)))]
        else:
            px, py = cw + g, ch + g
            nc = max(1, int((W - 2 * marge + g) // px))
            nl = max(1, int((H - 2 * marge + g) // py))
        ox = bx0 + (W - (nc - 1) * px - cw) / 2.0
        oy = by0 + (H - (nl - 1) * py - ch) / 2.0
        i = 0
        for l in range(nl):
            for c in range(nc):
                if len(places) >= maximum:
                    break
                cx, cy = ox + c * px + cw / 2.0, oy + l * py + ch / 2.0
                t, w, h = element(i, cx, cy)
                w, h = min(w, cw), min(h, ch)
                r = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                if rect_dedans(poly, r[0], r[1], r[2], r[3], marge - (1e-6 if reglee else 0.0)) and _libre(r, places, 0.0):   # réglée : pile sur la marge
                    poser(t, cx - w / 2, cy - h / 2, w, h)
                i += 1
        if len(places) < min(nc * nl, maximum) and not reglee:
            # emprise qui n'est pas un rectangle (L, biais…) : des cases de la grille tombent sur le bord.
            # Des rangées calées sur le contour en posent souvent plus : on garde le mieux rempli.
            autre = serre(poly, tirer, "rangees", ecart, marge, graine, maximum, "bas", axe, reglage)
            if len(autre) > len(places):
                return autre
    elif strategie == "salon":
        # colonnes centrées sur un axe horizontal, posées du milieu vers les bords (gauche, droite…)
        ya = by0 + H * max(0.0, min(1.0, axe))
        cols_g, cols_d = [], []
        bords = {1: bx0 + W / 2.0, -1: bx0 + W / 2.0}
        cote, bloque, i, premier = 1, set(), 0, True
        while len(places) < maximum and len(bloque) < 2:
            t, w, h = element(i, bords[cote], ya)
            g = ec(bords[cote], ya, i)
            col = [(t, w, h)]
            # un petit élément appelle un second au-dessus ou au-dessous (colonne de deux)
            hmax = max(tirer(random.Random(k), k)[2] for k in range(20))
            if h + g < hmax * 0.75:
                t2, w2, h2 = element(i + 1, bords[cote], ya)
                if h + g + h2 <= hmax * 1.05:
                    col.append((t2, w2, h2))
            cw = max(e[1] for e in col)
            ht = sum(e[2] for e in col) + g * (len(col) - 1)
            if premier:
                x0 = bx0 + W / 2.0 - cw / 2.0
            elif cote == 1:
                x0 = bords[1] + g
            else:
                x0 = bords[-1] - g - cw
            y = ya - ht / 2.0
            rects = []
            for (tt, ww, hh) in col:
                rects.append((tt, x0 + (cw - ww) / 2.0, y, ww, hh))
                y += hh + g
            if all(essai(rx, ry, ww, hh, g) for (_t, rx, ry, ww, hh) in rects):
                for (tt, rx, ry, ww, hh) in rects:
                    poser(tt, rx, ry, ww, hh)
                if premier:
                    bords[1], bords[-1] = x0 + cw, x0
                    premier = False
                elif cote == 1:
                    bords[1] = x0 + cw
                else:
                    bords[-1] = x0
                i += len(col)
            else:
                if premier:  # l'emprise ne reçoit même pas le premier élément au centre
                    break
                bloque.add(cote)
            if (-cote) not in bloque:
                cote = -cote
    elif strategie == "tasse":
        # aléatoire tassé : chaque élément, pris au hasard, va au point libre le plus bas puis le plus à
        # gauche parmi les coins des éléments déjà posés et quelques points tirés au hasard
        echecs, i = 0, 0
        while len(places) < maximum and echecs < 25:
            t, w, h = element(i)
            cands = [(bx0 + marge, by0 + marge)]
            for q in places:
                g = ec(q[2], q[1], i)
                cands += [(q[2] + g, q[1]), (q[0], q[3] + g), (q[2] + g, by0 + marge), (bx0 + marge, q[3] + g)]
            for _k in range(40):
                cands.append((rng.uniform(bx0, bx1 - w), rng.uniform(by0, by1 - h)))
            best = None
            for (x0, y0) in cands:
                if (best is None or (y0, x0) < (best[1], best[0])) and essai(x0, y0, w, h, ec(x0, y0, i)):
                    best = (x0, y0)
            if best is None:
                echecs += 1
                continue
            # tassement : descendre puis glisser à gauche tant que c'est libre (pas qui se resserre)
            x0, y0 = best
            g = ec(x0, y0, i)
            for (dx, dy) in ((0.0, -1.0), (-1.0, 0.0), (0.0, -1.0)):
                sp = max(W, H) / 8.0
                while sp >= max(finesse, 0.005):
                    if essai(x0 + dx * sp, y0 + dy * sp, w, h, g):
                        x0, y0 = x0 + dx * sp, y0 + dy * sp
                    else:
                        sp /= 2.0
            best = (x0, y0)
            echecs = 0
            poser(t, best[0], best[1], w, h)
            i += 1
        # le tassement range tout en bas à gauche : on recentre l'ensemble dans l'emprise quand il y tient
        # encore (sinon dans un seul sens), pour ne pas laisser un groupe seul dans un coin
        if places:
            dx = ((bx0 + bx1) - (min(q[0] for q in places) + max(q[2] for q in places))) / 2.0
            dy = ((by0 + by1) - (min(q[1] for q in places) + max(q[3] for q in places))) / 2.0
            for (ddx, ddy) in ((dx, dy), (dx, 0.0), (0.0, dy)):
                if abs(ddx) + abs(ddy) < 1e-9:
                    continue
                if all(rect_dedans(poly, q[0] + ddx, q[1] + ddy, q[2] + ddx, q[3] + ddy, marge) for q in places):
                    places = [(q[0] + ddx, q[1] + ddy, q[2] + ddx, q[3] + ddy, q[4]) for q in places]
                    break
    else:  # rangées : bandes horizontales de la hauteur du plus grand élément, remplies de gauche à droite
        echant = [tirer(random.Random(k), k) for k in range(40)]
        hb = max(e[2] for e in echant) * max(1.0, borner("taille", _lire(reglage, "taille", bx0, by0, 0, 1.0)))
        y = by0 + marge
        i = 0
        while y + min(e[2] for e in echant) <= by1 - marge + 1e-9 and len(places) < maximum:
            g = ec(bx0 + W / 2, y, i)
            x = bx0 + marge
            rate = 0
            while x < bx1 - marge and len(places) < maximum and rate < 3:
                t, w, h = element(i, x, y)
                if h > hb + 1e-9:  # plus haut que la bande (taille modulée) : un autre élément
                    rate += 1
                    continue
                hh = h
                if alignement == "haut":
                    y0 = y + hb - hh
                elif alignement == "centre":
                    y0 = y + (hb - hh) / 2.0
                else:
                    y0 = y
                # première position libre vers la droite
                xx, ok = x, False
                while xx + w <= bx1 - marge + 1e-9:
                    if essai(xx, y0, w, hh, ec(xx, y0, i)):
                        ok = True
                        break
                    xx += finesse
                if ok:
                    poser(t, xx, y0, w, hh)
                    x = xx + w + ec(xx + w, y0, i)
                    i += 1
                    rate = 0
                else:
                    rate += 1  # trop large pour la fin de bande : un autre élément, puis bande suivante
            y += hb + g
    return [(q[4], (q[0] + q[2]) / 2.0, (q[1] + q[3]) / 2.0, q[2] - q[0], q[3] - q[1]) for q in places]


# ----------------------------------------------------------------------------
# Mode semis
# ----------------------------------------------------------------------------
REPARTITIONS = [("aleatoire", "Aléatoire (distance minimale)"), ("trame", "Trame droite"),
                ("quinconce", "Trame en quinconce")]


def choisir(rng, proportions):
    tot = sum(max(0.0, p) for p in proportions)
    if tot <= 0:
        return 0
    r = rng.uniform(0, tot)
    for k, p in enumerate(proportions):
        r -= max(0.0, p)
        if r <= 0:
            return k
    return len(proportions) - 1


def _rangs(libre, defaut, pas, nombre):
    """(nombre de rangs, pas) sur la longueur libre entre les marges. Nombre donné sans pas : répartis d'un bord à l'autre ;
    pas donné sans nombre : autant qu'il en tient ; ni l'un ni l'autre : le pas tiré de la densité."""
    nombre, pas = int(nombre or 0), float(pas or 0.0)
    if nombre:
        return nombre, pas or (max(0.0, libre) / (nombre - 1) if nombre > 1 else 0.0)
    p = max(0.02, pas or defaut)
    return (int(libre / p + 1e-6) + 1 if libre >= -1e-9 else 0), p


def semis(poly, proportions, repartition="aleatoire", densite=1.0, distance=0.5, marge=0.0, graine=1,
          maximum=0, desordre=0.0, var_taille=0.0, rotation=0.0, var_rotation=0.0, reglage=None,
          rayons=None, recouvrement=0.0, pas=(0.0, 0.0), nombre=(0, 0)):
    """Points dans le contour 2D. proportions : poids des éléments du mélange.
    reglage(nom, x, y, i, base) -> densité, distance, taille, rotation modulées.
    rayons : demi-encombrement de chaque type (m) ou None. Donnés, chaque type reste à son rayon du
    bord (au moins marge), et deux éléments sont tenus à la somme de leurs rayons × (1 - recouvrement)
    au moins (en plus de la distance minimale) : un arbre et une touffe d'herbe ne demandent pas la
    même place. Répartition aléatoire seulement ; en trame, le plus grand rayon tient le bord.
    pas, nombre : en trame, le pas et le nombre de rangs dans le sens u (x) puis v (y) ; 0 : d'après la densité.
    Rend [(type, x, y, rotation en degrés, échelle)]."""
    rng = random.Random(graine)
    reglage = reglage or _neutre
    bx0, by0, bx1, by1 = boite(poly)
    A = aire(poly)
    maximum = int(maximum or 0) or 20000

    def val(nom, x, y, i, defaut):
        return borner(nom, _lire(reglage, nom, x, y, i, defaut))

    rec = max(0.0, min(1.0, recouvrement or 0.0))   # 1 : seuls la distance et le bord comptent

    def ok_bord(x, y, t=None):
        m = marge
        if rayons:
            m = max(m, rayons[t] if t is not None else max(rayons))
        return dedans(poly, x, y) and (m <= 0 or _dist_bord(poly, x, y) >= m - 1e-9)

    # densité modulée : moyenne et maximum relevés sur une grille de l'emprise ; le semis vise la
    # moyenne et éclaircit (tirage) en proportion de d / maximum, que la modulation monte ou descende
    dbase = borner("densite", densite)
    dmoy, dmax = dbase, dbase
    if reglage is not _neutre:
        vus = []
        for gx in range(16):
            for gy in range(16):
                x = bx0 + (gx + 0.5) * (bx1 - bx0) / 16.0
                y = by0 + (gy + 0.5) * (by1 - by0) / 16.0
                if dedans(poly, x, y):
                    vus.append(borner("densite", _lire(reglage, "densite", x, y, 0, densite)))
        if vus:
            dmoy, dmax = sum(vus) / len(vus), max(vus)
    dmax = max(1e-9, dmax)

    pts = []
    if repartition in ("trame", "quinconce"):
        # trame : un point par 1/densité m² (ou à la distance minimale si elle est plus grande)
        p = max(borner("distance", distance), 1.0 / math.sqrt(max(1e-6, dmax)))
        dy = p * (math.sqrt(3) / 2.0 if repartition == "quinconce" else 1.0)
        # compte de rangs qui tient entre les marges : compter sur toute la boîte, puis retirer les rangs trop près du bord,
        # laissait une suspension au milieu d'une pièce de 5 × 4 m
        m = 2 * max([marge] + list(rayons or []))
        nx, p = _rangs(bx1 - bx0 - m, p, pas[0], nombre[0])
        ny, dy = _rangs(by1 - by0 - m, dy, pas[1], nombre[1])
        ox = bx0 + ((bx1 - bx0) - (nx - 1) * p) / 2.0
        oy = by0 + ((by1 - by0) - (ny - 1) * dy) / 2.0
        for l in range(ny):
            for c in range(nx):
                x = ox + c * p + (p / 2.0 if repartition == "quinconce" and l % 2 else 0.0)
                y = oy + l * dy
                if desordre > 0:
                    x += rng.uniform(-0.5, 0.5) * desordre * p
                    y += rng.uniform(-0.5, 0.5) * desordre * dy
                if ok_bord(x, y):
                    # densité modulée sur une trame : on éclaircit (tirage) là où elle baisse
                    d = _lire(reglage, "densite", x, y, len(pts), densite)
                    if rng.random() > borner("densite", d) / dmax:
                        continue
                    pts.append((x, y))
                if len(pts) >= maximum:
                    break
    else:
        # aléatoire à distance minimale (Poisson par fléchettes), densité locale par tirage
        cible = min(maximum, int(round(dmoy * A)))
        dmin = max(0.01, min(borner("distance", distance), min(BORNES["distance"][1], distance)))
        rmax = max(rayons) if rayons else 0.0
        besoin_max = max(dmin, 2 * rmax * (1 - rec))
        cell = max(dmin / math.sqrt(2), besoin_max / 6.0)
        grille = {}
        types = []
        # avec des rayons par type : une passe par type, du plus grand au plus petit (sinon les
        # petits, plus nombreux, prennent toute la place avant les grands), chacun pour sa part
        if rayons:
            tot = sum(max(0.0, p) for p in proportions) or 1.0
            passes = [(t, int(round(cible * max(0.0, proportions[t]) / tot)))
                      for t in sorted(range(len(rayons)), key=lambda t: -rayons[t]) if proportions[t] > 0]
        else:
            passes = [(None, cible)]
        for tp, cible_t in passes:
            fait = 0
            essais = 0
            while fait < cible_t and len(pts) < maximum and essais < 30 * max(1, cible_t) + 200:
                essais += 1
                x, y = rng.uniform(bx0, bx1), rng.uniform(by0, by1)
                t = tp
                if not ok_bord(x, y, t):
                    continue
                d = _lire(reglage, "densite", x, y, len(pts), densite)
                if rng.random() > borner("densite", d) / dmax:
                    continue
                r = val("distance", x, y, len(pts), distance)
                gx, gy = int(math.floor(x / cell)), int(math.floor(y / cell))
                n = int(math.ceil(max(r, (rayons[t] + rmax) * (1 - rec) if rayons else 0.0) / cell))
                libre = True
                for ix in range(gx - n, gx + n + 1):
                    for iy in range(gy - n, gy + n + 1):
                        for (qx, qy, tq) in grille.get((ix, iy), ()):
                            rq = max(r, (rayons[t] + rayons[tq]) * (1 - rec)) if rayons else r
                            if (qx - x) ** 2 + (qy - y) ** 2 < rq * rq:
                                libre = False
                                break
                        if not libre:
                            break
                    if not libre:
                        break
                if libre:
                    pts.append((x, y))
                    types.append(t)
                    fait += 1
                    grille.setdefault((gx, gy), []).append((x, y, t))
    out = []
    if repartition in ("trame", "quinconce"):
        types = []
    for i, (x, y) in enumerate(pts):
        t = types[i] if i < len(types) and types[i] is not None else choisir(rng, proportions)
        s = val("taille", x, y, i, 1.0 + (rng.uniform(-1, 1) * var_taille if var_taille else 0.0))
        rot = val("rotation", x, y, i, rotation + (rng.uniform(-1, 1) * var_rotation if var_rotation else 0.0))
        out.append((t, x, y, rot, s))
    return out


# ----------------------------------------------------------------------------
# Mode contour : adossé au bord, face vers l'intérieur
# ----------------------------------------------------------------------------
def touche_trou(quad, trous):
    """Le quadrilatère (convexe) recouvre ou touche l'intérieur d'un des trous (contours 2D)."""
    cx = sum(q[0] for q in quad) / len(quad)
    cy = sum(q[1] for q in quad) / len(quad)
    quad = [(cx + (x - cx) * (1.0 - 1e-6), cy + (y - cy) * (1.0 - 1e-6)) for x, y in quad]  # bord à bord : pas un contact
    for t in trous:
        if len(t) < 3:
            continue
        if dedans(t, cx, cy) or any(dedans(t, x, y) for x, y in quad):
            return True
        if any(dedans(quad, x, y) for x, y in t):
            return True
        for a, b in zip(quad, quad[1:] + quad[:1]):
            for c, d in zip(t, t[1:] + t[:1]):
                if _croise(a, b, c, d):
                    return True
    return False


def aire_signee(poly):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) / 2.0


def rectangle(cx, cy, w, d, rot, devant=0.0):
    """Coins du rectangle w × d centré en (cx, cy), tourné de rot degrés ; devant > 0 le prolonge
    d'autant du côté de son avant (-y local, comme un objet d'Archicad)."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    y0, y1 = -d / 2.0 - devant, d / 2.0
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in ((-w / 2.0, y0), (w / 2.0, y0), (w / 2.0, y1), (-w / 2.0, y1))]


def chevauchent(p, q, tol=1e-6):
    """Deux polygones convexes se recouvrent (axes séparateurs ; un contact ne compte pas)."""
    for poly in (p, q):
        for a, b in zip(poly, poly[1:] + poly[:1]):
            ax, ay = -(b[1] - a[1]), b[0] - a[0]
            pp = [ax * x + ay * y for x, y in p]
            qq = [ax * x + ay * y for x, y in q]
            n = math.hypot(ax, ay) or 1.0
            if max(pp) <= min(qq) + tol * n or max(qq) <= min(pp) + tol * n:
                return False
    return True


def quad_dedans(poly, quad):
    """Le quadrilatère est entièrement dans le contour (coins dedans, aucun bord ne le traverse)."""
    if not all(dedans(poly, x, y) for x, y in quad):
        return False
    for a, b in zip(quad, quad[1:] + quad[:1]):
        for c, d in zip(poly, poly[1:] + poly[:1]):
            if _croise(a, b, c, d):
                return False
    return True


def contour(poly, tirer, pas=0.0, retrait=0.0, ecart=0.05, marge=0.05, passage=0.6, graine=1, maximum=0,
            reglage=None, essai=0.05):
    """Le long de chaque côté du contour, des éléments adossés au bord, leur avant (-y local) vers
    l'intérieur. tirer(rng, i, x, y, u) -> (type, largeur le long du bord, profondeur).
    pas : d'un début d'élément au suivant (0 : largeur + écart) ; retrait : du bord au dos ; marge : aux
    extrémités de chaque côté ; passage : bande libre devant chaque élément, qui doit rester dans
    l'emprise et ne toucher aucun autre élément.
    reglage(nom, x, y, i, base, u) : pas, ecart, retrait, rotation modulés (u : abscisse sur le contour,
    de 0 à 1). Un élément qui ne tient pas (angle, côté trop court) est essayé plus loin, tous les
    essai m. Rend [(type, cx, cy, rotation en degrés, largeur, profondeur)]."""
    rng = random.Random(graine)
    regl = reglage or (lambda nom, x, y, i, base, u: base)
    maximum = int(maximum or 0) or 20000
    sens = 1.0 if aire_signee(poly) > 0 else -1.0   # contour direct : intérieur à gauche
    cotes = list(zip(poly, poly[1:] + poly[:1]))
    perim = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in cotes) or 1.0
    poses = []   # (type, cx, cy, rot, w, d, rectangle, rectangle avec passage)
    s0 = 0.0
    i = 0
    for a, b in cotes:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-9:
            continue
        dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = -dy * sens, dx * sens              # normale vers l'intérieur
        base_rot = math.degrees(math.atan2(nx, -ny))  # +y local (le dos) vers l'extérieur
        t = marge
        while t < L - marge and len(poses) < maximum:
            px, py = a[0] + dx * t, a[1] + dy * t
            u = (s0 + t) / perim
            typ, w, d = tirer(rng, i, px, py, u)
            if t + w > L - marge + 1e-9:
                break
            r = borner("retrait", _lire_u(regl, "retrait", px, py, i, retrait, u))
            cx = px + dx * w / 2.0 + nx * (r + d / 2.0)
            cy = py + dy * w / 2.0 + ny * (r + d / 2.0)
            rot = base_rot + borner("rotation", _lire_u(regl, "rotation", cx, cy, i, 0.0, u))
            pv = borner("passage", passage)
            q = rectangle(cx, cy, w, d, rot)
            qp = rectangle(cx, cy, w, d, rot, pv)
            ok = quad_dedans(poly, rectangle(cx, cy, w - 2e-4, d - 2e-4, rot, pv))  # contact au mur toléré
            if ok:
                for e in poses:
                    if chevauchent(q, e[7]) or chevauchent(qp, e[6]):
                        ok = False
                        break
            if not ok:
                t += essai
                continue
            poses.append((typ, cx, cy, rot, w, d, q, qp))
            i += 1
            p_ = borner("pas", _lire_u(regl, "pas", px, py, i, pas, u))
            e_ = borner("ecart", _lire_u(regl, "ecart", px, py, i, ecart, u))
            t += p_ if p_ > 1e-9 else w + e_
        s0 += L
    return [e[:6] for e in poses]


# ----------------------------------------------------------------------------
# Modes ligne et rangée : à pas régulier
# ----------------------------------------------------------------------------
COTES = [("axe", "Centrés sur la courbe"), ("gauche", "Dos à la courbe, côté gauche"), ("droite", "Dos à la courbe, côté droit")]


def nombre_au_pas(long_, pas, maximum=0):
    """Combien d'éléments au pas sur une longueur, un à chaque bout du reste centré."""
    if long_ < -1e-9:
        return 0
    n = int(math.floor(max(0.0, long_) / max(0.02, pas) + 1e-6)) + 1
    return min(n, int(maximum or 0) or 20000)


def ligne(pts, tirer, pas=1.0, ecart=0.05, marge=0.0, cote="axe", retrait=0.0, fermee=False, graine=1, maximum=0,
          rangs=1, entraxe=1.0, quinconce=False):
    """Le long de la courbe pts (points 3D en mètres), à pas régulier mesuré sur la courbe vue de dessus.
    tirer(rng, i) -> (type, largeur, profondeur). pas 0 : largeur du plus large de cinq tirages + écart. Courbe ouverte :
    marge à chaque bout, reste réparti ; fermée : le pas est ajusté pour tomber juste. cote : centré, ou dos à la courbe
    d'un côté, décalé de retrait. rangs : files parallèles à la courbe, à entraxe l'une de l'autre, de part et d'autre ;
    quinconce : une file sur deux décalée d'un demi-pas. Rend [(type, x, y, z, rotation en degrés)], file après file."""
    rng = random.Random(graine)
    pts = [tuple(float(c) for c in p) for p in pts]
    if fermee:
        pts = pts + pts[:1]
    segs, L = [], 0.0
    for a, b in zip(pts, pts[1:]):
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        if l > 1e-9:
            segs.append((L, l, a, b))
            L += l
    if not segs:
        raise Refus("La courbe est verticale ou réduite à un point : tracez-la au plafond ou au sol.")
    if pas <= 1e-9:
        essai = random.Random(graine)
        pas = max(tirer(essai, i)[1] for i in range(5)) + ecart
    if fermee:
        n = max(1, int(round(L / max(0.02, pas))))
        n = min(n, int(maximum or 0) or 20000)
        debut, pas = 0.0, L / n
    else:
        n = nombre_au_pas(L - 2 * marge, pas, maximum)
        debut = (L - (n - 1) * pas) / 2.0
    rangs = max(1, int(rangs or 1))
    places = []                       # (abscisse sur la courbe, écart de la file à la courbe)
    for k in range(rangs):
        lat = (k - (rangs - 1) / 2.0) * entraxe
        demi = pas / 2.0 if quinconce and k % 2 else 0.0
        places += [((debut + i * pas + demi) % L if fermee else debut + i * pas + demi, lat) for i in range(n)
                   if fermee or debut + i * pas + demi <= L - marge + 1e-9]
    out = []
    for i, (s, lat) in enumerate(places[:int(maximum or 0) * rangs or 20000]):
        s0, l, a, b = next((q for q in segs if s <= q[0] + q[1] + 1e-9), segs[-1])
        t = min(1.0, max(0.0, (s - s0) / l))
        dx, dy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
        x, y, z = [a[c] + (b[c] - a[c]) * t for c in range(3)]
        typ, _w, d = tirer(rng, i)
        x, y = x - dy * lat, y + dx * lat
        if cote == "axe":
            rot = math.degrees(math.atan2(dy, dx))
            dec = 0.0
        else:                            # le dos (+y de l'élément) contre la courbe, l'avant du côté choisi
            sens = 1.0 if cote == "gauche" else -1.0
            rot = math.degrees(math.atan2(-dy * sens, -dx * sens))
            dec = sens * (retrait + d / 2.0)
        out.append((typ, x - dy * dec, y + dx * dec, z, rot))
    return out


def rangee(poly, tirer, hauteur=1.7, pas=1.2, ecart=0.05, marge=0.3, graine=1, maximum=0, trous=()):
    """Sur un mur (contour 2D, y vers le haut) : des éléments au même niveau, leur centre à hauteur du bas du contour, à
    pas régulier et centrés sur sa largeur. Une place qui déborde du mur ou touche une ouverture reste vide, sans
    décaler les autres. tirer(rng, i) -> (type, largeur, hauteur). Rend [(type, x, y, largeur, hauteur)]."""
    rng = random.Random(graine)
    x0, y0, x1, _y1 = boite(poly)
    if pas <= 1e-9:
        essai = random.Random(graine)
        pas = max(tirer(essai, i)[1] for i in range(5)) + ecart
    large = tirer(random.Random(graine), 0)[1]
    n = nombre_au_pas(x1 - x0 - 2 * marge - large, pas)
    debut, y, out = (x0 + x1 - (n - 1) * pas) / 2.0, y0 + hauteur, []
    for i in range(n):
        typ, w, h = tirer(rng, i)
        x = debut + i * pas
        q = rectangle(x, y, w, h, 0.0)
        if len(out) < (int(maximum or 0) or 20000) and quad_dedans(poly, rectangle(x, y, w + 2 * marge, h, 0.0)) \
                and not (trous and touche_trou(q, trous)):
            out.append((typ, x, y, w, h))
    return out


def _lire_u(reglage, nom, x, y, i, base, u):
    v = reglage(nom, x, y, i, base, u)
    return base if v is None else v
