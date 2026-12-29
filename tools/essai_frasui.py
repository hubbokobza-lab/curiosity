# -*- coding: utf-8 -*-
"""Essai hors Rhino des menuiseries FRA-SUI 27 : réglages par défaut et variantes courantes.
    python3 tools/essai_frasui.py            (depuis la racine du projet, hsf/ présent)
Pour chaque cas : temps, pièces par nature, encombrement, trou(s) du mur, commandes ignorées, erreurs."""
from __future__ import print_function
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from gdl import Library, Interpreter, bbox_of
from gdl.scene import ouvertures

FEN, INT, EXT = u"Fen\u00eatre personnalisable 27", u"Porte int\u00e9rieure 27", u"Porte ext\u00e9rieure 27"
ANSE, TRAP, VIT = u"Fen\u00eatre anse de panier 27", u"Fen\u00eatre trap\u00e9zo\u00efdale 27", "Vitrage 27"
MUR, RETRAIT = 0.30, 0.10    # épaisseur du mur, retrait du cadre depuis la face extérieure
FERME = [[0.0] * 3] * 9


def ouvrants(*codes):
    codes = list(codes)
    return codes + ["op01"] * (9 - len(codes))


def largeurs(a, n, e, m):
    """Largeur de clair d'un vantail pour n vantaux égaux (dormant e, meneau m)."""
    return (a - 2 * e - (n - 1) * m) / n


def fenetre(n=1, a=1.2, b=1.25, codes=("op02",), e=0.06, m=0.07, **plus):
    g = largeurs(a, n, e, m)
    d = {"a": a, "b": b, "opangvantail": FERME, "typdorm": "d0%d" % n, "ndivv0": str(n - 1), "typopngs": ouvrants(*codes)}
    if n > 1:
        d.update(mg=g, md=g, mm=g)
    d.update(plus)
    return d


CAS = [
    (FEN, u"par défaut", {}),
    (FEN, "1 vantail, ouvre \u00e0 gauche", fenetre(1, codes=("op03",))),
    (FEN, "2 vantaux, meneau", fenetre(2, 1.4, codes=("op03", "op02"))),
    (FEN, u"croisée (2 vantaux sans meneau)", fenetre(1, 1.4, codes=("op06",))),
    (FEN, "3 vantaux", fenetre(3, 2.1, codes=("op01", "op02", "op03"))),
    (FEN, "double coulissant", fenetre(1, 2.0, codes=("op14",))),
    (FEN, "oscillo-battant", fenetre(1, codes=("op10",))),
    (FEN, "2 vantaux + imposte", fenetre(2, 1.4, 1.8, ("op03", "op02", "op01"), typdorm="d08", ndivh0="1", hi=0.4)),
    (FEN, "ouverte de 40 degr\u00e9s", fenetre(1, codes=("op02",), opangvantail=[[40.0] * 3] * 9)),
    (FEN, "grande : 3 x 2,2 m", fenetre(3, 3.0, 2.2, codes=("op01", "op02", "op03"))),
    (EXT, u"par défaut", {}),
    (EXT, "2 vantaux", fenetre(1, 1.6, 2.1, codes=("op06",), e=0.1, m=0.1)),
    (EXT, "avec imposte", {"typdorm": "d07", "ndivh0": "1", "b": 2.5, "hi": 0.3, "opangvantail": FERME}),
    (INT, u"par défaut", {}),
    (INT, "0,90 x 2,10", {"a": 0.9, "b": 2.1}),
    (INT, "double", {"typporte": "Double", "a": 1.4}),
    (INT, u"double inégale", {"typporte": "Double inegaux", "a": 1.2}),
    (INT, "coulissante en applique", {"typporte": "Coulissant"}),
    (INT, u"coulissante à galandage", {"typporte": "Coulissant_dm", "typpo": "Sans"}),
    (INT, u"accordéon", {"typporte": u"Accordéon"}),
    (INT, u"passage libre", {"typporte": "Aucun"}),
    (INT, "ouverte de 60 degr\u00e9s", {"gs_open_3d": 60.0}),
    (VIT, u"par défaut", {}),
    (ANSE, u"par défaut", {}),
    (TRAP, u"par défaut", {}),
]


def feuilles(formes, signe="+"):
    for f in formes:
        if f.kind == "csg":
            for x in _arbre(f.params["tree"], signe):
                yield x
        else:
            yield signe, f


def _arbre(t, signe):
    if t[0] == "leaf":
        for x in feuilles(t[1], signe):
            yield x
        return
    for x in _arbre(t[1], signe):
        yield x
    for x in _arbre(t[2], signe if t[0] == "add" else t[0]):
        yield x


def essai(lib, nom, reglages):
    part = lib.find(nom)
    if part is None:
        return None
    v = {"wall_thickness": MUR, "wall_start_thickness": MUR, "wall_end_thickness": MUR}
    if nom != INT:
        v["wido_sill"] = RETRAIT
    v.update(reglages)
    it, t = Interpreter(lib), time.time()
    s = it.run_part(part, v)
    n = {}
    for sg, f in feuilles(s.shapes):
        if sg == "+" and f.kind not in ("line", "pline", "plane"):
            nat = f.source.replace("frasui_", "").replace("_2019", "").replace("_v2019", "").replace("_v2023", "")
            n[nat] = n.get(nat, 0) + 1
    return s, n, time.time() - t


def main():
    lib = Library([os.path.join(ROOT, "hsf", d) for d in sorted(os.listdir(os.path.join(ROOT, "hsf")))])
    bons = 0
    for nom, cas, reg in CAS:
        r = essai(lib, nom, reg)
        if r is None:
            print("INTROUVABLE", nom)
            continue
        s, n, dt = r
        solides = [f for f in s.shapes if f.kind not in ("line", "pline")]
        bb = bbox_of(solides)
        tr = ouvertures(s, MUR, 0.0 if nom == INT else RETRAIT)
        # le plus grand trou doit suivre la largeur et la hauteur demandées (cadre en plus : 20 cm au plus)
        d = lib.find(nom).params.defaults
        a, b = reg.get("a", d["a"]), reg.get("b", d["b"])
        la = max([max(q[0] for q in c) - min(q[0] for q in c) for c, _z0, _z1 in tr] or [0])
        ha = max([max(q[1] for q in c) - min(q[1] for q in c) for c, _z0, _z1 in tr] or [0])
        galandage = "galandage" in cas
        ok = (bool(solides) and not s.report["errors"] and not s.report["macros"]
              and a - 1e-3 <= la <= (a + 0.2 if not galandage else 9) and b - 1e-3 <= ha <= b + 0.2)
        bons += ok
        print("%s %s / %s  %.1f s" % ("ok " if ok else "KO ", nom, cas, dt))
        print("     ", ", ".join("%s %d" % kv for kv in sorted(n.items())))
        if bb:
            print("      objet %.2f x %.2f x %.2f m ; trous %s" % (
                bb[1][0] - bb[0][0], bb[1][1] - bb[0][1], bb[1][2] - bb[0][2],
                ["%.2f x %.2f (z %.2f a %.2f)" % (max(q[0] for q in c) - min(q[0] for q in c),
                                                  max(q[1] for q in c) - min(q[1] for q in c), z0, z1) for c, z0, z1 in tr]))
        for k in ("commands", "functions", "macros", "errors"):
            if s.report[k]:
                print("      %s : %s" % (k, s.report[k] if k == "errors" else dict(s.report[k])))
    print("%d cas sur %d sans erreur, avec solides et trou aux dimensions demandées" % (bons, len(CAS)))


if __name__ == "__main__":
    main()
