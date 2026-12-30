# -*- coding: utf-8 -*-
"""Construit hors de Rhino chaque pièce de mobilier relevée sur plan coté, à chacun de ses réglages, et contrôle :
maillages fermés et orientés, emprise et hauteur égales aux cotes annoncées, posée au sol, 8 000 faces au plus.

    python3 -B tools/test_mobilier.py                   toutes les pièces à fiche (gdl_mobilier_outils)
    python3 -B tools/test_mobilier.py -v table_cage     ces pièces-là, avec le détail

Tolérance : 1,5 cm, ou l'écart admis inscrit dans la fiche (LIBRE) quand un coussin ou un câble dépasse."""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import faux_rhino
faux_rhino.installer()
import gdl_mobilier_pieces as mp

TOL = 0.015
FACES = 8000


def variantes(p):
    """Réglages par défaut, chaque option d'un choix à son tour, puis les deux bornes de chaque longueur."""
    out = [{}]
    for nom, _lib, genre, _d, mini, maxi, options in p["params"]:
        if genre == "choice":
            out += [{nom: k} for k, _l in options[1:]]
        else:
            out += [{nom: mini}, {nom: maxi}]
    return out


def controle(cle, reg, detail):
    p = mp.PIECES[cle]
    v = dict(p["reglages"], **reg)
    t = time.time()
    geo = mp.construire(cle, dict(reg, detail=detail))
    A, B, Z = mp.outils.dimensions(p, v)
    bb = faux_rhino.BoundingBox([q for m, _c, _k in geo for q in m.Vertices.l])
    faces = sum(m.Faces.Count for m, _c, _k in geo)
    pb = []
    ouverts = [i for i, (m, _c, _k) in enumerate(geo) if not m.IsClosed]
    if ouverts:
        pb.append("maillages ouverts %s" % ouverts)
    if any(m.Volume() <= 0 for m, _c, _k in geo):
        pb.append("maillages à l'envers %s" % [i for i, (m, _c, _k) in enumerate(geo) if m.Volume() <= 0])
    if faces > FACES:
        pb.append("%d faces" % faces)
    tol = TOL if detail != "silhouette" else 0.04
    for nom, a, b, c in (("X", bb.Min.X, bb.Max.X, A), ("Y", bb.Min.Y, bb.Max.Y, B), ("Z", bb.Min.Z, bb.Max.Z, Z)):
        if abs(a) > tol or abs(b - c) > tol:
            pb.append("%s de %.3f à %.3f, attendu 0 à %.3f" % (nom, a, b, c))
    return pb, faces, time.time() - t, (bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y, bb.Max.Z - bb.Min.Z)


def main():
    arg = [a for a in sys.argv[1:] if a != "-v"]
    bavard = "-v" in sys.argv
    cles = arg or sorted(c for m in mp.MODULES for c in m.PIECES)
    rates = n = 0
    for cle in cles:
        for reg in variantes(mp.PIECES[cle]):
            for detail in ("complet", "silhouette") if not reg else ("complet",):
                try:
                    pb, faces, duree, d = controle(cle, reg, detail)
                except Exception as ex:
                    if bavard:
                        import traceback
                        traceback.print_exc()
                    pb, faces, duree, d = ["ne se construit pas : %r" % ex], 0, 0, (0, 0, 0)
                n += 1
                rates += bool(pb)
                if pb or bavard:
                    print("%s %s %s %s : %s" % ("RATÉ" if pb else "ok  ", cle, reg or "", detail, " ; ".join(pb) or "%d faces, %.2f s, %.3f x %.3f x %.3f" % ((faces, duree) + d)))
    print("%d pièces, %d constructions, %d ratée(s)" % (len(cles), n, rates))
    return 1 if rates else 0


if __name__ == "__main__":
    sys.exit(main())
