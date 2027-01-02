# -*- coding: utf-8 -*-
"""Empreinte de chaque fenêtre possible sans les réglages venus après la 0.5.8 : toutes les formes, tous les découpages, toutes les ouvertures, murs droits et courbes.
Une fenêtre déjà posée doit ressortir identique, au dixième de millimètre : tools/test_fenetre_carreaux.py compare à tools/references/fenetre_058.json.

    python3 -B tools/fenetre_reference.py <racine du code> <sortie.json>      n'est à relancer que si la géométrie d'origine change exprès"""
from __future__ import division, print_function
import hashlib
import io
import json
import os
import sys

TYPES = ("fixe", "battant_g", "battant_d", "oscillo_g", "oscillo_d", "soufflet", "pivot", "bascule")
AUTOUR = [{}, {"retourne": True}, {"imposte": 0.5, "allege_vitree": 0.4}, {"encadrement": "deux", "enc_place": "dans", "mat_cadre": "chene", "mat_dehors": "blanc"},
          {"angle_int": 25.0, "encadrement": "ext", "enc_place": "autour", "enc_largeur": 0.03}]
MURS = [{"guide": "arc 6"}, {"guide": "arc -6", "percement": "normal"}, {"guide": "arc 6", "chassis": "suit", "percement": "normal"}]


def _rond(x):
    if isinstance(x, float):
        return round(x, 4) + 0.0
    if isinstance(x, dict):
        return sorted((k, _rond(v)) for k, v in x.items())
    if isinstance(x, (list, tuple)):
        return [_rond(v) for v in x]
    return x


def cas():
    import fenetre_contour as C
    import fenetre_mur as M
    import fenetre_plan as W
    from test_fenetre_courbe import COURBES
    formes = [(f, {"forme": f, "l": l, "h": h}) for f, (l, h) in sorted(M.TAILLES.items())] + [(n, {"forme": "courbe", "contour": C.coder(C.orienter(b))}) for n, b in COURBES]
    for nom, base in formes:
        for d in [q[0] for q in W.DECOUPAGES]:
            v = dict(base, decoupage=d, mur=0.35)
            if d == "grille":
                v.update(vantaux=2, traverses="0,9")
            yield u"%s %s" % (nom, d), v, False
        for t in TYPES:
            yield u"%s aucun %s" % (nom, t), dict(base, decoupage="aucun", mur=0.35), t
            yield u"%s grille %s" % (nom, t), dict(base, decoupage="grille", vantaux=2, montants_fixes=True, mur=0.35), t
        for i, a in enumerate(AUTOUR + MURS):
            yield u"%s autour %d" % (nom, i), dict(base, mur=0.35, **a), False


def empreinte(v, t):
    import fenetre_contour as C
    import fenetre_mur as M
    import fenetre_plan as W
    try:
        reg = M.normaliser(v)
        r = M.calculer(reg)
        if t:
            reg = dict(reg, choix=dict((q["cle"], t) for q in r["fenetre"]["compartiments"] if q["possibles"][t] is None))
            r = M.calculer(reg)
    except W.Refus as ex:
        return u"refus : %s" % ex
    w = r["fenetre"]
    L = [(p["role"], C.points(p["contour"]), [C.points(q) for q in p["trous"]], p["z0"], p["z1"], p.get("matiere"), p.get("axe"), p["compartiment"]) for p in r["pieces"]]
    L += [(p["role"], p["rives"], p["exterieur"]) for p in r["barres"]] + [(C.points(c), a, b) for c, a, b in r["bavette"]] + [C.points(r["baie"])]
    L += [w["solution"], w["notes"], r["constats"], w["traits"], [(q["cle"], q["retenu"], q["raison"]) for q in w["compartiments"]]]
    return hashlib.md5(json.dumps(_rond(L)).encode("ascii")).hexdigest()[:12]


def un(c):
    return c[0], empreinte(*c[1:])


def toutes():
    import multiprocessing
    p = multiprocessing.Pool(max(2, min(8, multiprocessing.cpu_count() - 2)))
    try:
        return dict(p.map(un, list(cas()), 8))
    finally:
        p.close()


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    racine = os.path.abspath(sys.argv[1])
    sys.path[:0] = [os.path.join(racine, "rhino"), os.path.join(racine, "tools")]
    R = toutes()
    with io.open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(u"" + json.dumps(R, indent=0, sort_keys=True, ensure_ascii=False) + u"\n")
    print("%d fenêtres, dont %d refusées" % (len(R), sum(1 for v in R.values() if v.startswith(u"refus"))))
