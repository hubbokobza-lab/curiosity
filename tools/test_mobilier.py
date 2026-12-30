# -*- coding: utf-8 -*-
"""Construit hors de Rhino chaque pièce de mobilier relevée sur plan coté, à chacun de ses réglages, et contrôle :
maillages fermés et orientés, emprise et hauteur égales aux cotes annoncées, posée au sol, 8 000 faces au plus. Puis, si Rhino 9
est installé (il n'est pas ouvert, voir tools/hors_rhino.py), les mêmes constructions passent par le vrai RhinoCommon : maillages
acceptés par Rhino, fermés, et 8 % de triangles au plus.

    python3 -B tools/test_mobilier.py                   toutes les pièces à fiche (gdl_mobilier_outils)
    python3 -B tools/test_mobilier.py -v table_cage     ces pièces-là, avec le détail

Tolérance : 1,5 cm, ou l'écart admis inscrit dans la fiche (LIBRE) quand un coussin ou un câble dépasse."""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import faux_rhino
import hors_rhino
from test_quads import SEUIL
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


def piece(cle):
    """[(réglages, détail, problèmes, mesure)] d'une pièce."""
    out = []
    for reg in variantes(mp.PIECES[cle]):
        for detail in ("complet", "silhouette") if not reg else ("complet",):
            try:
                pb, faces, duree, d = controle(cle, reg, detail)
            except Exception as ex:
                import traceback
                t = traceback.extract_tb(ex.__traceback__)[-1]
                pb, faces, duree, d = ["ne se construit pas : %r, %s ligne %d" % (ex, os.path.basename(t[0]), t[1])], 0, 0, (0, 0, 0)
            out.append((reg, detail, pb, (faces, duree) + d))
    return cle, out


def vrai_rhino(cles):
    """[(clé, réglages, problème)] vus par le vrai RhinoCommon, ou None s'il manque sur ce poste."""
    import concurrent.futures
    import json
    import subprocess
    import tempfile
    if hors_rhino.manque():
        return None
    hors_rhino.construire()
    essais, out = [(c, reg) for c in cles for reg in variantes(mp.PIECES[c])], []
    with tempfile.TemporaryDirectory() as d:
        def part(i):
            e, s = os.path.join(d, "e%d.json" % i), os.path.join(d, "s%d.json" % i)
            with open(e, "w", encoding="utf-8") as f:
                json.dump(essais[i::4], f)
            r = hors_rhino.lancer(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hors_rhino", "mobilier.py"), hors_rhino.RACINE, e, s,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if r.returncode or not os.path.exists(s):
                raise RuntimeError(r.stdout.decode("utf-8", "replace")[-2000:])
            with open(s, encoding="utf-8") as f:
                return json.load(f)
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            faits = [x for l in ex.map(part, range(min(4, len(essais)))) for x in l]
    if len(faits) != len(essais):
        raise RuntimeError("%d constructions relevées sur %d" % (len(faits), len(essais)))
    for cle, reg, pb, t, q in faits:
        if t > SEUIL / 100.0 * (t + q):
            pb = pb + ["%.1f %% de triangles" % (100.0 * t / (t + q))]
        out += [(cle, reg, x) for x in pb]
    return out


def main():
    import multiprocessing
    bavard = "-v" in sys.argv
    cles = [a for a in sys.argv[1:] if a != "-v"] or sorted(c for m in mp.MODULES for c in m.PIECES)
    rates = n = 0
    with multiprocessing.get_context("fork").Pool(min(4, os.cpu_count() or 1)) as pool:
        for cle, essais in pool.imap(piece, cles):
            for reg, detail, pb, mesure in essais:
                n += 1
                rates += bool(pb)
                if pb or bavard:
                    print("%s %s %s %s : %s" % ("RATÉ" if pb else "ok  ", cle, reg or "", detail, " ; ".join(pb) or "%d faces, %.2f s, %.3f x %.3f x %.3f" % mesure))
    print("%d pièces, %d constructions, %d ratée(s)" % (len(cles), n, rates))
    vus = vrai_rhino(cles)
    if vus is None:
        print("RhinoCommon : non passé, introuvable sur ce poste : " + hors_rhino.manque())
    else:
        for cle, reg, pb in vus:
            print("RATÉ %s %s RhinoCommon : %s" % (cle, reg or "", pb))
        print("RhinoCommon : %d problème(s)" % len(vus))
        rates += len(vus)
    return 1 if rates else 0


if __name__ == "__main__":
    sys.exit(main())
