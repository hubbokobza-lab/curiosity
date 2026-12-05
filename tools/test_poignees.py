# -*- coding: utf-8 -*-
"""Test des poignées (HOTSPOT éditables), en Python seul : python3 tools/test_poignees.py"""
from __future__ import division, print_function, absolute_import
import os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from gdl import Library, Interpreter
from gdl import poignees as P


def proche(a, b, tol=1e-6):
    return abs(a - b) < tol


def prise_en(prises, pos):
    for i, (p, l) in enumerate(prises):
        if all(proche(p[k], pos[k], 1e-4) for k in range(3)):
            return i, sorted(g["param"] for g in l)
    raise AssertionError("pas de prise en %r : %r" % (pos, [p for p, _l in prises]))


def test_table(lib, nom, a, b, h):
    part = lib.find(nom)
    vals = {}
    prises = P.prises(P.hotspots_objet(Interpreter, lib, part, vals))
    for p, l in prises:
        print("  %-28s %s" % ("(%.3f, %.3f, %.3f)" % p, ", ".join(g["param"] for g in l)))
    i_a, pa = prise_en(prises, (a, 0, 0))
    i_c, pc = prise_en(prises, (a, b, 0))
    i_h, ph = prise_en(prises, (a / 2, b / 2, h))
    assert pa == ["a"] and pc == ["a", "b"] and ph == ["zzyzx"], (pa, pc, ph)
    # coin tiré en diagonale : A et B changent
    nv = P.nouvelles_valeurs(prises, {i_c: (a + 0.4, b + 0.2, 0.0)}, {"A": a, "B": b, "ZZYZX": h})
    assert proche(nv["A"], a + 0.4) and proche(nv["B"], b + 0.2) and len(nv) == 2, nv
    # poignée de longueur tirée de travers : seule la projection sur l'axe compte
    nv = P.nouvelles_valeurs(prises, {i_a: (a - 0.3, 0.5, 0.2)}, {"A": a})
    assert nv == {"A": a - 0.3} or proche(nv["A"], a - 0.3), nv
    # hauteur, déplacement horizontal ignoré ; jamais négative
    nv = P.nouvelles_valeurs(prises, {i_h: (0.0, 0.0, h + 0.1)}, {"ZZYZX": h})
    assert proche(nv["ZZYZX"], h + 0.1), nv
    nv = P.nouvelles_valeurs(prises, {i_h: (0.0, 0.0, -1.0)}, {"ZZYZX": h})
    assert nv["ZZYZX"] == P.MINI, nv
    # le script reconstruit avec les nouvelles valeurs place la poignée là où on l'a lâchée
    nv = {"A": a + 0.4, "B": b + 0.2}
    prises2 = P.prises(P.hotspots_objet(Interpreter, lib, part, nv))
    prise_en(prises2, (a + 0.4, b + 0.2, 0))
    print("  OK", nom)


def test_verifier(lib):
    """Canapé 01 : certaines poignées ne disent pas la valeur de leur paramètre ; on les écarte,
    et chacune de celles qu'on garde, tirée de 10 cm, se retrouve là où on l'a lâchée."""
    part = lib.find("Canapé 01 27")
    env = dict((k.lower(), v) for k, v in part.params.defaults.items())
    brutes = P.prises(P.hotspots_objet(Interpreter, lib, part, {}))
    prises, ecartees = P.verifier(brutes, env)
    assert ecartees and len(prises) < len(brutes), (len(prises), ecartees)
    for i, (pos, l) in enumerate(prises):
        for pg in l:
            if pg["kind"] != P.LONGUEUR:
                continue
            cible = tuple(pos[k] + 0.1 * pg["dir"][k] for k in range(3))
            vals = dict(env)
            vals.update(P.nouvelles_valeurs(prises, {i: cible}, env))
            apres = P.prises(P.hotspots_objet(Interpreter, lib, part, vals))
            assert any(all(proche(p2[k], cible[k], 1e-3) for k in range(3)) for p2, _l in apres), (pg["param"], pos)
    print("  OK Canapé 01 27 : %d prises gardées, %d poignées écartées" % (len(prises), len(ecartees)))


def hs(pos, param, flags, plan=True):
    return {"pos": pos, "id": None, "param": param, "flags": flags, "display": None,
            "plan": plan, "axez": (0.0, 0.0, 1.0)}


def test_angle():
    """Poignée d'angle (4 base, 5 mobile, 6 centre) : ouverture d'un battant de 30°."""
    import math
    c = math.cos(math.radians(30)), math.sin(math.radians(30))
    liste = [hs((0, 0, 0), "angle", 6), hs((1, 0, 0), "angle", 4), hs((c[0], c[1], 0), "angle", 5)]
    prises = P.prises(liste)
    assert len(prises) == 1 and proche(P.valeur(prises[0][1][0], prises[0][0]), 30.0)
    nv = P.nouvelles_valeurs(prises, {0: (0.0, 2.0, 0.0)}, {"angle": 30.0})
    assert proche(nv["angle"], 90.0), nv
    liste[2]["flags"] = 5 + 512  # sens inverse
    prises = P.prises(liste)
    nv = P.nouvelles_valeurs(prises, {0: (0.0, 2.0, 0.0)}, {"angle": 30.0})
    assert proche(nv["angle"], 270.0), nv
    # 3D : axe donné par un hotspot 7, rotation autour de X
    liste = [hs((0, 0, 0), "rx", 6, False), hs((1, 0, 0), "rx", 7, False),
             hs((0, 1, 0), "rx", 4, False), hs((0, 0, 1), "rx", 5, False)]
    prises = P.prises(liste)
    assert proche(P.valeur(prises[0][1][0], (0, 0, 1)), 90.0)
    print("  OK angles")


if __name__ == "__main__":
    os.chdir(ROOT)
    lib = Library(["hsf"], cache_file="cache/index.json")
    test_angle()
    test_table(lib, "Table rectangulaire 01 27", 1.0, 1.0, 0.75)
    test_table(lib, "Table 01 27", 0.8, 0.6, 0.52)
    test_verifier(lib)
    print("Poignées : tout est bon.")
