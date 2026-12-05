# -*- coding: utf-8 -*-
"""Lecture de binaries/binary3d.bin, la géométrie que la commande GDL BINARY dessine.

Format relevé sur la bibliothèque Archicad 27 (Chaise design 1 et 5), petit-boutiste :
    en-tête (0x44 octets)   mots 32 bits : [2] nombre de corps, [3..7] totaux
                            polygones, arêtes de polygone, arêtes, sommets, normales
    un bloc par corps (0x88 octets) : à +0x30, cinq paires (début, fin) numérotées à partir de 1,
                            dans le même ordre (polygones, arêtes de polygone, arêtes, sommets, normales)
    polygones   32 octets : état, drapeaux, 0, normale, première et dernière arête de polygone (base 0)
    arêtes de polygone  entier signé : numéro d'arête (base 1), négatif = parcourue à l'envers
    arêtes      24 octets : état, drapeaux, sommet 1, sommet 2 (base 0), polygones voisins
    sommets     3 doubles (x, y, z) en mètres
    normales    3 doubles
Les numéros sont relatifs au corps : chaque corps recommence à 0 (ou 1).
"""
from __future__ import division
import io
import os
import struct

_CACHE = {}


def corps(dossier):
    """Liste des corps [(sommets, polygones)] du fichier, polygones indexés à partir de 1 ; [] si absent."""
    f = os.path.join(dossier, "binaries", "binary3d.bin")
    if f in _CACHE:
        return _CACHE[f]
    res = []
    try:
        with io.open(f, "rb") as h:
            b = h.read()
        res = _lire(b)
    except (IOError, OSError, struct.error, IndexError, ValueError):
        res = []
    _CACHE[f] = res
    return res


def _lire(b):
    mot = lambda o: struct.unpack_from("<i", b, o)[0]
    nb = mot(8)
    npg, npe, nar, nso, nno = [mot(12 + 4 * k) for k in range(5)]
    if not (0 < nb < 1000) or min(npg, npe, nar, nso) <= 0:
        return []
    o_pg = 0x44 + 0x88 * nb
    o_pe = o_pg + 32 * npg
    o_ar = o_pe + 4 * npe
    o_so = o_ar + 24 * nar
    if o_so + 24 * nso > len(b):
        return []
    res = []
    for c in range(nb):
        h = 0x44 + 0x88 * c + 0x30
        (p0, p1), (e0, _e1), (a0, _a1), (s0, s1) = [(mot(h + 8 * k), mot(h + 8 * k + 4)) for k in range(4)]
        sommets = [struct.unpack_from("<3d", b, o_so + 24 * (s0 - 1 + i)) for i in range(s1 - s0 + 1)]
        polys = []
        for i in range(p0 - 1, p1):
            q = o_pg + 32 * i
            first, last = mot(q + 16), mot(q + 20)
            boucle = []
            for j in range(first, last + 1):
                e = mot(o_pe + 4 * (e0 - 1 + j))
                if e == 0:
                    break  # début d'un trou : seul le contour extérieur est gardé
                r = o_ar + 24 * (a0 - 1 + abs(e) - 1)
                v1, v2 = mot(r + 8), mot(r + 12)
                boucle.append(v1 + 1 if e > 0 else v2 + 1)
            if len(boucle) >= 3:
                polys.append(boucle)
        res.append((sommets, polys))
    return res
