# -*- coding: utf-8 -*-
# D'après le modèle d'objet Curiosity de Bouchaud Architectes. Mention à garder.
# Fichier à copier et adapter pour ses propres objets, à partager sans les vendre ; le reste de Curiosity ne se copie pas (LICENCE.md).
"""Banc à lattes : le calcul, sans Rhino. Longueurs en mètres.

Repère d'un objet posé en un point : X largeur, Y profondeur (l'avant en y = 0), Z hauteur (le sol en z = 0) ; le point
d'insertion est le coin avant gauche, à l'origine.
Une pièce est (nom, faces) ; une face est une liste de 4 points (x, y, z), dans le sens inverse des aiguilles d'une montre vue
de l'extérieur. Rien que des quadrilatères."""
from __future__ import division, print_function, absolute_import

LATTE = 0.07        # largeur visée d'une latte ; la vraie est recalculée pour tomber juste
JOUR = 0.012        # vide entre deux lattes
EPAISSEUR = 0.03    # d'une latte
PIED = 0.06         # côté d'un pied
RETRAIT = 0.12      # des pieds depuis les bouts


def pave(x0, x1, y0, y1, z0, z1):
    """Les 6 faces d'un parallélépipède."""
    a, b, c, d = (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)
    e, f, g, h = (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)
    return [[a, d, c, b], [e, f, g, h], [a, b, f, e], [b, c, g, f], [c, d, h, g], [d, a, e, h]]


def lattes(profondeur):
    """[(y0, y1)] : des lattes égales, séparées par JOUR, qui couvrent exactement la profondeur."""
    n = max(2, int(round((profondeur + JOUR) / (LATTE + JOUR))))
    l = (profondeur - (n - 1) * JOUR) / n
    return [(i * (l + JOUR), i * (l + JOUR) + l) for i in range(n)]


def banc(longueur, profondeur, hauteur):
    """[(nom, faces)] des pièces du banc : lattes, deux traverses, quatre pieds."""
    dessous = hauteur - EPAISSEUR
    out = [("latte", pave(0.0, longueur, y0, y1, dessous, hauteur)) for y0, y1 in lattes(profondeur)]
    for x in (RETRAIT, longueur - RETRAIT - PIED):
        out.append(("traverse", pave(x, x + PIED, PIED, profondeur - PIED, dessous - PIED, dessous)))
        for y in (0.0, profondeur - PIED):
            out.append(("pied", pave(x, x + PIED, y, y + PIED, 0.0, dessous)))
    return out
