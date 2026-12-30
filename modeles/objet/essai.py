# -*- coding: utf-8 -*-
# D'après le modèle d'objet Curiosity de Bouchaud Architectes. Mention à garder.
# Fichier à copier et adapter pour ses propres objets, à partager sans les vendre ; le reste de Curiosity ne se copie pas (LICENCE.md).
"""Essai du calcul, sans Rhino : ce que tools/controle_objet.py ne peut pas deviner de l'objet (cotes, espacements, refus).

    python3 -B modeles/objet/essai.py"""
from __future__ import division, print_function, absolute_import
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_plan
import claire_voie_plan as cv


def pres(a, b):
    return abs(a - b) < 1e-9


def boite(pieces):
    pts = [p for _n, faces in pieces for f in faces for p in f]
    return [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]


def essai_banc():
    for l in (0.60, 1.60, 3.00):
        for p in (0.25, 0.40, 0.60):
            pieces = banc_plan.banc(l, p, 0.45)
            assert all(pres(a, b) for a, b in zip(boite(pieces), (l, p, 0.45))), "le banc n'a pas les cotes demandées"
            bandes = banc_plan.lattes(p)
            assert pres(bandes[-1][1], p) and all(pres(b[0] - a[1], banc_plan.JOUR) for a, b in zip(bandes, bandes[1:])), "lattes mal réparties"


def essai_claire_voie():
    rond = [[2 * math.cos(math.radians(a)), 2 * math.sin(math.radians(a))] for a in range(0, 360, 6)]
    for pts, ferme in (([[0, 0], [3, 0]], False), ([[0, 0], [3, 0], [3, 2]], False), ([[0, 0], [4, 0], [4, 3], [0, 3]], True), (rond, True)):
        assert not cv.refus(pts, ferme)
        for ecart in (0.0, 0.02, 0.06):
            for morceau, boucle in cv._portions(pts, ferme):
                centres = cv.lames(morceau, boucle, 0.07, ecart)
                vides = [math.hypot(b[0] - a[0], b[1] - a[1]) - 0.07 for a, b in zip(centres, centres[1:])]
                assert max(vides) <= ecart + 1e-9, "un écart dépasse celui demandé"
                assert max(vides) - min(vides) < 1e-3, "lames irrégulières"
    assert cv.refus([[0, 0], [0.1, 0]], False) and cv.refus([[0, 0], [3, 0], [0, 0.05]], False), "un tracé impossible est accepté"


if __name__ == "__main__":
    essai_banc()
    essai_claire_voie()
    print("Calcul du banc et de la claire-voie : bon")
