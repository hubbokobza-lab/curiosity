# -*- coding: utf-8 -*-
# D'après le modèle d'objet Curiosity de Bouchaud Architectes. Mention à garder.
# Fichier à copier et adapter pour ses propres objets, à partager sans les vendre ; le reste de Curiosity ne se copie pas (LICENCE.md).
"""Claire-voie : le calcul, sans Rhino. Longueurs en mètres.

Le tracé est la courbe dessinée, ramenée à une suite de points [x, y] comptés depuis son premier point. La claire-voie est
centrée dessus : une lisse basse, une lisse haute, et des lames verticales entre les deux.
Une pièce est (nom, faces) ; une face est une liste de 4 points (x, y, z), dans le sens inverse des aiguilles d'une montre vue
de l'extérieur. Rien que des quadrilatères."""
from __future__ import division, print_function, absolute_import
import math

LISSE_L, LISSE_H = 0.045, 0.045     # section des lisses
SOL = 0.05                          # vide sous la lisse basse
LAME_E = 0.022                      # épaisseur d'une lame
COIN = math.radians(20.0)           # au-delà, un point du tracé est un angle : les lames repartent de part et d'autre
REPLI = math.radians(150.0)         # au-delà, les lisses ne se raccordent plus
COURT = 0.20                        # longueur minimale du tracé
MAXI = 600                          # lames : au-delà, l'aperçu ne suivrait plus


def _directions(pts, ferme):
    """Direction unitaire de chaque segment."""
    n = len(pts)
    out = []
    for i in range(n if ferme else n - 1):
        (xa, ya), (xb, yb) = pts[i], pts[(i + 1) % n]
        l = math.hypot(xb - xa, yb - ya)
        out.append(((xb - xa) / l, (yb - ya) / l))
    return out


def _tournant(d, e):
    """Angle entre deux directions, de 0 à pi."""
    return abs(math.atan2(d[0] * e[1] - d[1] * e[0], d[0] * e[0] + d[1] * e[1]))


def longueur(pts, ferme):
    s = list(pts) + (list(pts[:1]) if ferme else [])
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(s, s[1:]))


def refus(pts, ferme):
    """Raison pour laquelle rien ne peut être construit sur ce tracé, ou une chaîne vide."""
    if len(pts) < (3 if ferme else 2) or longueur(pts, ferme) < COURT:
        return u"la courbe est trop courte : il faut au moins %d cm" % round(COURT * 100)
    d = _directions(pts, ferme)
    if any(_tournant(d[i - 1], d[i]) > REPLI for i in range(0 if ferme else 1, len(d))):
        return u"la courbe revient sur elle-même : un de ses angles est trop aigu"
    return u""


def balayer(pts, ferme, demi, z0, z1):
    """Faces d'une barre rectangulaire (largeur 2 x demi, de z0 à z1) le long du tracé, coupée d'onglet aux angles."""
    n, d, sections = len(pts), _directions(pts, ferme), []
    for i, (x, y) in enumerate(pts):
        a = d[i - 1] if (ferme or i > 0) else d[0]
        b = d[i] if (ferme or i < n - 1) else d[-1]
        k = demi / (1.0 + a[0] * b[0] + a[1] * b[1])
        u, v = -(a[1] + b[1]) * k, (a[0] + b[0]) * k            # vers la gauche du tracé, allongé dans l'angle
        sections.append([(x - u, y - v, z0), (x + u, y + v, z0), (x + u, y + v, z1), (x - u, y - v, z1)])
    faces = []
    for i in range(n if ferme else n - 1):
        s, t = sections[i], sections[(i + 1) % n]
        faces += [[s[j], s[(j + 1) % 4], t[(j + 1) % 4], t[j]] for j in range(4)]
    if not ferme:
        faces += [sections[0][::-1], sections[-1]]
    return faces


def _portions(pts, ferme):
    """[(points, fermée)] : le tracé coupé à ses angles. Une boucle sans angle reste une portion fermée."""
    n, d = len(pts), _directions(pts, ferme)
    coins = [i for i in range(0 if ferme else 1, len(d)) if _tournant(d[i - 1], d[i]) > COIN]
    if ferme and not coins:
        return [(list(pts), True)]
    if ferme:                                                   # la boucle commence à son premier angle
        pts = list(pts[coins[0]:]) + list(pts[:coins[0]]) + [pts[coins[0]]]
        coins = [i - coins[0] for i in coins[1:]]
    bornes = [0] + coins + [len(pts) - 1]
    return [(list(pts[a:b + 1]), False) for a, b in zip(bornes, bornes[1:])]


def lames(pts, ferme, largeur, ecart):
    """[(x, y, dx, dy)] : centre et direction de chaque lame. L'écart est un maximum : il est réduit pour tomber juste."""
    out = []
    for morceau, boucle in _portions(pts, ferme):
        l = longueur(morceau, boucle)
        marge = 0.0 if boucle else LISSE_L / 2.0                # une lame ne dépasse pas de la lisse dans un angle
        utile = l - 2.0 * marge
        if utile < largeur:
            continue
        if boucle:
            n = int(math.ceil(l / (largeur + ecart) - 1e-9))
            abscisses = [i * l / n for i in range(n)]
        else:
            n = int(math.ceil((utile + ecart) / (largeur + ecart) - 1e-9))
            pas = (utile - largeur) / (n - 1) if n > 1 else 0.0
            debut = marge + largeur / 2.0 if n > 1 else l / 2.0
            abscisses = [debut + i * pas for i in range(n)]
        d, s = _directions(morceau, boucle), morceau + (morceau[:1] if boucle else [])
        i, avant = 0, 0.0
        for a in abscisses:
            while True:
                li = math.hypot(s[i + 1][0] - s[i][0], s[i + 1][1] - s[i][1])
                if a <= avant + li or i == len(d) - 1:
                    break
                avant, i = avant + li, i + 1
            out.append((s[i][0] + d[i][0] * (a - avant), s[i][1] + d[i][1] * (a - avant), d[i][0], d[i][1]))
    return out


def ecart_mini(pts, ferme, largeur, ecart):
    """L'écart demandé, augmenté s'il ferait plus de MAXI lames."""
    return max(ecart, longueur(pts, ferme) / MAXI - largeur)


def claire_voie(pts, ferme, hauteur, largeur, ecart):
    """[(nom, faces)] des pièces : deux lisses, puis les lames."""
    bas, haut = SOL + LISSE_H, hauteur - LISSE_H
    out = [("lisse", balayer(pts, ferme, LISSE_L / 2.0, SOL, bas)), ("lisse", balayer(pts, ferme, LISSE_L / 2.0, haut, hauteur))]
    for x, y, dx, dy in lames(pts, ferme, largeur, ecart):
        a, b = (x - dx * largeur / 2.0, y - dy * largeur / 2.0), (x + dx * largeur / 2.0, y + dy * largeur / 2.0)
        out.append(("lame", balayer([a, b], False, LAME_E / 2.0, bas, haut)))
    return out
