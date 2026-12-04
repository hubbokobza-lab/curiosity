# -*- coding: utf-8 -*-
"""Contexte d'hôte Archicad pour les composants de garde-corps.

Dans Archicad, poteaux, panneaux, lisses et extrémités ne sont pas posés seuls : l'outil
Garde-corps les place et leur passe sa géométrie par des globales (RAILINGPOST_TOP_COORD,
RAILINGPANEL_GEOMETRY, RAIL_POLYLINE_GEOMETRY…). Ce module fabrique ces globales :
  - pour un composant posé seul (catalogue, diagnostic) : contexte_defaut(part) ;
  - pour un garde-corps assemblé le long d'une courbe : rhino/gdl_garde_corps.py.

Coordonnées en mètres, dans le repère local du composant (z vers le haut).
"""
from __future__ import division, print_function, absolute_import
import os, unicodedata
from .params import GArray

RAILING_TOPRAIL, RAILING_HANDRAIL, RAILING_RAIL = 1, 2, 3
POST_POST, POST_INNERPOST, POST_BALUSTER = 1, 2, 3
PANEL_FLAT = 1
SIDE_BOTTOM, SIDE_END, SIDE_TOP, SIDE_START = 1, 2, 3, 4


def tableau(rows):
    """Liste de listes -> GArray 2D (ou liste -> 1D), indices à partir de 1."""
    a = GArray()
    for i, r in enumerate(rows):
        if isinstance(r, (list, tuple)):
            for j, v in enumerate(r):
                a.set([i + 1, j + 1], float(v))
        else:
            a.set([i + 1], float(r))
    return a


def commun(ref=0.0):
    """Globales partagées : distance de la ligne de référence (côté du garde-corps)."""
    return {"RAILING_REFLINE_DISTANCE": tableau([ref, 0.0])}


def poteau(h, kind=POST_POST):
    """Poteau vertical de hauteur h, pied à l'origine."""
    d = commun()
    d.update({
        "RAILINGPOST_TYPE": float(kind),
        "RAILINGPOST_TOP_COORD": tableau([0.0, 0.0, h]),
        "RAILINGPOST_CUTS": tableau([[0.0, 0.0, -1.0], [0.0, 0.0, 1.0]]),
        "RAILINGPOST_SEGMENT_CUTS": tableau([[0.0] * 4, [0.0] * 4]),
    })
    return d


def panneau(longueur, z0, z1, ecarts=(0.0, 0.0, 0.0, 0.0)):
    """Panneau plan de l'origine à (longueur, 0), entre les hauteurs z0 et z1.

    Contour (x, y, z, angle projeté) : bas de début à fin, puis haut de fin à début.
    ecarts : retraits bas, fin, haut, début (RAILINGPANEL_SIDE_OFFSETS).
    """
    geo = [[0.0, 0.0, z0, 0.0], [longueur, 0.0, z0, 0.0],
           [longueur, 0.0, z1, 0.0], [0.0, 0.0, z1, 0.0]]
    flags = [[1, SIDE_BOTTOM, 0], [1, SIDE_END, 0], [1, SIDE_TOP, 0], [1, SIDE_START, 0]]
    d = commun()
    d.update({
        "RAILINGPANEL_TYPE": float(PANEL_FLAT),
        "RAILINGPANEL_GEOMETRY": tableau(geo),
        "RAILINGPANEL_UNCUT_GEOMETRY": tableau(geo),
        "RAILINGPANEL_FLAGS": tableau(flags),
        "RAILINGPANEL_SLANT_ANGLE": 0.0,
        "RAILINGPANEL_SKEW_ANGLE": 0.0,
        "RAILINGPANEL_SIDE_OFFSETS": tableau(list(ecarts)),
    })
    return d


def lisse(points, kind=RAILING_TOPRAIL):
    """Lisse continue le long d'une polyligne 3D [(x, y, z), ...] (segments droits)."""
    pts = [[p[0], p[1], p[2], 0.0, 0.0] for p in points]
    d = commun()
    d.update({
        "RAIL_TYPE": float(kind),
        "RAIL_POLYLINE_GEOMETRY": tableau(pts),
        "RAIL_SEGMENT_FLAGS": tableau([1.0] * len(pts)),
        "RAIL_CUTS": tableau([[0.0] * 4, [0.0] * 4]),
        "RAIL_DISCONNECTED_CUTS": tableau([[0.0] * 3, [0.0] * 3]),
        "RAIL_COMPONENTS": tableau([0.0, 1.0, 1.0]),   # fixations, bouchon début, bouchon fin
        "RAIL_SLANT_ANGLE": 0.0,
    })
    return d


def extremite(direction=(1.0, 0.0, 0.0), kind=RAILING_TOPRAIL):
    """Extrémité de lisse : direction de la lisse au point d'attache."""
    d = commun()
    d.update({
        "RAIL_TYPE": float(kind),
        "RAILINGEND_DIRECTION_AND_ANGLE": tableau(list(direction) + [0.0]),
    })
    return d


# Dossier du composant -> contexte type d'un composant posé seul
def _famille(path):
    parts = [unicodedata.normalize("NFC", p).lower() for p in path.replace(os.sep, "/").split("/")]
    if not any("garde-corps" in p or p == "railing" for p in parts):
        return None
    cat = parts[-2] if len(parts) > 1 else ""
    for cle, fam in (("extrémité", "extremite"), ("rail end", "extremite"), ("lisse", "lisse"),
                     ("rail", "lisse"), ("poteau", "poteau"), ("post", "poteau"),
                     ("panneau", "panneau"), ("panel", "panneau")):
        if cat.startswith(cle):
            return fam
    return None


def contexte_defaut(part):
    fam = _famille(part.path)
    if fam == "poteau":
        return poteau(1.0)
    if fam == "panneau":
        return panneau(1.0, 0.1, 0.9)
    if fam == "lisse":
        return lisse([(0.0, 0.0, 0.0), (1.5, 0.0, 0.0)])
    if fam == "extremite":
        return extremite()
    return {}
