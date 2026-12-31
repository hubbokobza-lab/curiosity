# -*- coding: utf-8 -*-
"""Rideaux d'essai, sans Rhino : surfaces en plan et contours dépliés. Lus par test_rideau_tissu.py, test_rideau_chute.py, rendu_rideau.py et hors_rhino/rideau.py."""
from __future__ import division, print_function, absolute_import
import math


def rect(l, h, z0=0.0):
    return [(0.0, z0), (l, z0), (l, z0 + h), (0.0, z0 + h)]


def arc(rayon, ouverture, n=48):
    """Ligne en plan : bow-window vu de la pièce, creux vers elle."""
    a = math.radians(ouverture)
    return [(rayon * math.sin(a * (i / float(n) - 0.5)), rayon * math.cos(a * (i / float(n) - 0.5)) - rayon) for i in range(n + 1)]


def arrondi(l, h, r, n=24):
    """Bas arrondi aux deux coins."""
    b = [(l - r + r * math.sin(math.pi / 2 * i / n), r - r * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
    return [(0.0, h)] + [(l - x, z) for x, z in reversed(b)] + b + [(l, h)]


def plein_cintre(l, h, n=40):
    r = l / 2.0
    return [(0.0, 0.0), (l, 0.0)] + [(r + r * math.cos(math.pi * i / n), h - r + r * math.sin(math.pi * i / n)) for i in range(n + 1)]


def autour(a, b, z=1.05, point=None):
    """Rectangle d'embrasse autour d'un vantail de a à b, sur une ligne droite."""
    return {"poly": [(a - 0.05, 0.15), (b + 0.05, 0.15), (b + 0.05, -0.15), (a - 0.05, -0.15)], "z": z, "point": point}


DROITE = lambda l: [(0.0, 0.0), (l, 0.0)]
SOL0 = [(0.0, 0.0)]
# nom : (ligne en plan, contours, sol, réglages)
CAS = {
    "droit": (DROITE(1.8), [rect(1.8, 2.5, 0.02)], SOL0, {}),
    "biais": (DROITE(2.0), [[(0.0, 0.05), (2.0, 0.95), (2.0, 2.5), (0.0, 2.5)]], SOL0, {"vantaux": 1, "tissu": "coton"}),
    "courbe": (arc(2.2, 80.0), [rect(2.2 * math.radians(80.0), 2.6, 0.01)], SOL0, {"tissu": "velours", "tete": "tuyau", "teinte": ""}),
    "ouverts": (DROITE(2.4), [rect(2.4, 2.6, 0.02)], SOL0, {"tissu": "lin", "ouverture": 0.55}),
    "voilage": (DROITE(2.0), [rect(2.0, 2.5, 0.01)], SOL0, {"tissu": "voilage", "tete": "vague", "tringle": "rail"}),
    "arrondi": (DROITE(1.6), [arrondi(1.6, 2.3, 0.6)], SOL0, {"vantaux": 1, "tissu": "lin", "tete": "oeillets"}),
    "echancrure": (DROITE(2.0), [[(0.0, 0.0), (0.7, 0.0), (0.7, 0.8), (1.3, 0.8), (1.3, 0.0), (2.0, 0.0), (2.0, 2.4), (0.0, 2.4)]], SOL0,
                   {"vantaux": 1, "tissu": "coton", "tete": "passe"}),
    "traine": (DROITE(1.8), [rect(1.8, 2.75, -0.15)], SOL0, {"tissu": "lin"}),
    "tire": (DROITE(2.2), [rect(2.2, 2.6, 0.02)], SOL0, {"tissu": "occultant", "tete": "plat", "ouverture": 1.0}),
    "trou": (DROITE(1.8), [rect(1.8, 2.4), [(0.9 + 0.3 * math.cos(2 * math.pi * i / 32), 1.3 + 0.3 * math.sin(2 * math.pi * i / 32)) for i in range(32)]],
             SOL0, {"vantaux": 1, "tete": "vague", "tringle": "rail"}),
    "cintre": (DROITE(1.6), [plein_cintre(1.6, 2.6)], SOL0, {"vantaux": 2, "tete": "vague", "tringle": "rail", "tissu": "voilage"}),
    "embrasse": (DROITE(2.0), [rect(2.0, 2.5, 0.02)], SOL0, {"attache": "oui", "embrasses": [autour(0.0, 1.0)]}),
    "embrasses": (DROITE(2.4), [rect(2.4, 2.72, -0.12)], SOL0, {"tissu": "velours", "attache": "oui", "embrasses": [autour(0.0, 1.2), autour(1.2, 2.4)]}),
    "embrasse_seule": (DROITE(1.4), [rect(1.4, 2.4, 0.02)], SOL0, {"vantaux": 1, "attache": "oui", "rail_g": "fixe", "embrasses": [autour(0.0, 1.4, 0.9)]}),
    "rampant": (DROITE(2.0), [[(0.0, 0.0), (2.0, 0.0), (2.0, 1.6), (0.0, 2.6)]], SOL0, {"vantaux": 1, "tete": "vague", "tringle": "encastre"}),
}


def reglages(nom, R, **autres):
    v = dict(R.DEFAUT, chute="calculee")
    v.update(CAS[nom][3])
    v.update(autres)
    if "tissu" in v and not set(("profondeur", "irregularite")) & set(autres) and not set(("profondeur", "irregularite")) & set(CAS[nom][3]):
        v["profondeur"], v["irregularite"] = R.REGLES_TISSU[v["tissu"]][:2]
    return R.contraindre(v)


def calculer(nom, R, **autres):
    l, b, s, _r = CAS[nom]
    return R.calculer(l, b, s, reglages(nom, R, **autres))
