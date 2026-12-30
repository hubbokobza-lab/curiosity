# -*- coding: utf-8 -*-
"""La baie que l'outil Fenêtre perce dans un mur est-elle nette ? Toutes les formes, avec et sans appui, mur droit et mur courbe.

    python3 -B tools/test_baie.py      (bibliothèque FRA-SUI dans hsf/)

1. Contour : segments, et trois arcs vrais pour l'anse ; un seul volume sur toute l'épaisseur, plus l'évidement de l'appui.
2. Dans l'épaisseur du mur, la fenêtre et son appui tiennent dans les volumes retirés : rien n'est noyé dans le mur.
3. Mur courbe : le volume retiré traverse le mur jusqu'au droit des tableaux.
4. Vrai RhinoCommon : volumes fermés, faces planes ou cylindriques, ombrage sans dégradé aux angles. Sauté, et dit, sans Rhino 9.
La soustraction elle-même, et la lecture de l'épaisseur dans le vrai mur, ne se font que dans Rhino."""
from __future__ import division, print_function
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)
sys.path[:0] = [ROOT, os.path.join(ROOT, "rhino"), ICI]
import gdl_menuiserie_plan as M
import gdl_mur_plan as P
import hors_rhino
import test_apercu_fenetre as A
from gdl import Interpreter, Library, matrix
from gdl.scene import local_points, ouvertures

COURBES = [(R, 0.3, 0.1, l / 2) for R in (3.0, 6.0, -3.0, -6.0) for l in (0.8, 1.2, 1.6)]


def cas():
    out = []
    for f, l, h, p, n in (("rect", 1.2, 1.25, 0, 1), ("rect", 2.4, 2.1, 0, 3), ("anse", 1.2, 1.25, 0.8, 1), ("anse", 1.2, 1.25, 0.0, 1),
                          ("anse", 1.2, 1.4, 1.35, 1), ("anse", 2.4, 2.0, 1.6, 2), ("anse", 6.0, 3.0, 2.4, 3), ("trapeze", 1.2, 1.5, 1.0, 1),
                          ("trapeze", 2.4, 2.0, 1.9, 2)):
        for appui in (0, 1):
            for mur in (0.2, 0.4):
                for retrait in (0.0, 0.1):
                    out.append(M.normaliser({"forme": f, "l": l, "h": h, "petit": p, "vantaux": n, "appui": appui, "mur": mur, "retrait": retrait}))
    return out


def pieces(lib, r):
    """Points de chaque pièce posée. Un montant coupé par la forme de la baie (intersection) est compté par ce qui le coupe."""
    nom, d = M.vers_gdl(r)
    out = []

    def forme(f, mats):
        if f.kind == "csg":
            arbre(f.params["tree"], mats + [f.matrix])
        elif f.kind not in ("line", "plane"):
            pts = []
            for q in local_points(f):
                q = matrix.apply(f.matrix, q)
                for m in reversed(mats):
                    q = matrix.apply(m, q)
                pts.append(q)
            out.append(pts)

    def arbre(t, mats):
        if t[0] == "leaf":
            for f in t[1]:
                forme(f, mats)
        elif t[0] == "isect":
            arbre(t[2], mats)
        else:
            arbre(t[1], mats)
            if t[0] == "add":
                arbre(t[2], mats)

    for f in Interpreter(lib).run_part(lib.find(nom), overrides=d, resol=M.facettes(r)).shapes:
        forme(f, [])
    return out


def fautes(lib, r, trous):
    out, vols = [], P.regrouper(trous)
    attendu = 1 + r["appui"]
    if len(vols) != attendu:
        out.append("%d volumes au lieu de %d" % (len(vols), attendu))
    baie = max(vols, key=lambda v: max(q[1] for q in v[0]))
    if baie[1] > -r["retrait"] or baie[2] < r["mur"] - r["retrait"]:
        out.append("la baie ne traverse pas le mur")
    c = P.cotes(baie[0])
    arcs = [x for x in c if len(x) == 3]
    # plein cintre : les trois arcs ont le même rayon et peuvent n'en faire qu'un
    if not (len(arcs) in ((1, 2, 3) if r["h"] - r["petit"] > r["l"] / 2 - 1e-3 else (3,)) if r["forme"] == "anse" else not arcs):
        out.append("%d arcs" % len(arcs))
    if len(c) - len(arcs) != (3 if r["forme"] == "anse" else 4):
        out.append("%d segments" % (len(c) - len(arcs)))
    if r["forme"] == "anse":
        e = max(A.distance(x[1], M.contour(r) + M.contour(r)[:1]) for x in arcs)
        if e > 0.002:
            out.append("arc à %.1f mm de la forme voulue" % (1000 * e))
    dehors = 0.0
    for pts in pieces(lib, r):
        for x, y, z in pts:
            if -r["retrait"] + 1e-3 < z < r["mur"] - r["retrait"] - 1e-3:
                dehors = max(dehors, min(0.0 if z0 - 1e-3 <= z <= z1 + 1e-3 and A.dedans((x, y), v + v[:1]) else
                                         A.distance((x, y), v + v[:1]) + (0 if z0 - 1e-3 <= z <= z1 + 1e-3 else 1) for v, z0, z1 in vols))
    if dehors > 0.0015:
        out.append("une pièce entre de %.1f mm dans le mur" % (1000 * dehors))
    return out


def fautes_courbe(c):
    """Le volume prolongé couvre-t-il l'épaisseur du mur au droit des tableaux ? Distances du mur cylindrique données par sa formule."""
    R, ep, retrait, demi = c

    def distances(x):
        if R > 0:              # bombé vers l'extérieur
            dehors, dedans = math.sqrt(R * R - x * x) - R, math.sqrt((R - ep) ** 2 - x * x) - R
        else:
            dehors, dedans = -R - math.sqrt(R * R - x * x), -R - math.sqrt((R - ep) ** 2 - x * x)
        return dehors + retrait, -dedans - retrait
    d = [distances(x) for x in (0.0, -demi, demi)]
    plus = P.debords(d[0], d[1:])
    _p, z0, z1 = P.prolonger([([], -retrait - 0.01, ep - retrait + 0.01)], ep, retrait, *plus)[0]
    return ["reste %.0f mm de mur au tableau" % (1000 * max(b[0] + z0, b[1] - z1)) for b in d[1:] if b[0] + z0 > 0 or b[1] - z1 > 0]


def rhino(entrees):
    if hors_rhino.manque():
        return None
    d = tempfile.mkdtemp()
    e, s = os.path.join(d, "e.json"), os.path.join(d, "s.json")
    with io.open(e, "w", encoding="utf-8") as f:
        f.write(json.dumps(entrees))
    p = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "baie.py"), ROOT, e, s, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(s):
        raise RuntimeError(p.stdout.decode("utf-8", "replace")[-1500:])
    with io.open(s, encoding="utf-8") as f:
        return json.loads(f.read())


def interface():
    """Ce que gdl_mur_hote demande à l'outil, et que gdl_menuiserie._Moi ou l'un des deux moteurs ne lui donne pas : le percement échouerait
    dans Rhino."""
    def lire(nom):
        with io.open(os.path.join(ROOT, "rhino", nom), encoding="utf-8") as f:
            return f.read()
    moi = lire("gdl_menuiserie.py").split("class _Moi(object):")[1].split("_MOI = ")[0]
    demande = set(re.findall(r"\boutil\.(\w+)\(", lire("gdl_mur_hote.py")))
    manque = demande - set(re.findall(r"def (\w+)\(self", moi))
    for nom, source in (("ancien", lire("gdl_menuiserie.py").split("class _Ici(object):")[1].split("_ICI = ")[0].replace(" = staticmethod", "(")),
                        ("nouveau", lire("gdl_fenetre_courbe.py").replace("\ndef ", "\n    "))):
        manque |= set("%s (moteur %s)" % (d, nom) for d in demande - set(["fenetres"]) if not re.search(r"\n    %s\(" % d, source))
    return sorted(manque)


def main():
    hsf = os.path.join(ROOT, "hsf")
    dossiers = [os.path.join(hsf, d) for d in (os.listdir(hsf) if os.path.isdir(hsf) else []) if "FRA-SUI" in d]
    if not dossiers:
        print("test_baie : non passé, bibliothèque FRA-SUI introuvable dans hsf/.")
        return None
    lib, liste, trous = Library(dossiers), cas(), []
    for r in liste:
        nom, d = M.vers_gdl(r)
        trous.append(ouvertures(Interpreter(lib).run_part(lib.find(nom), overrides=d, resol=M.facettes(r)), r["mur"], r["retrait"]))
    # une fois sur deux, la baie descend au pied du mur
    vu = rhino({"volumes": [[t, 0.0 if i % 2 else None] for i, t in enumerate(trous)]})
    if vu is None:
        print("Volumes non vérifiés, introuvable sur ce poste : " + hors_rhino.manque())
    mauvais = 0
    for i, (r, t) in enumerate(zip(liste, trous)):
        f = fautes(lib, r, t)
        if vu:
            f += [] if len(vu["volumes"][i]) == 1 + r["appui"] else ["%d volumes construits" % len(vu["volumes"][i])]
            for v, (pts, z0, z1) in zip(vu["volumes"][i], P.regrouper(t, 0.0 if i % 2 else None)):
                xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                e = max(abs(a - b) for a, b in zip(v["boite"], (min(xs), -z1, min(ys), max(xs), -z0, max(ys))))
                f += ["volume à %.0f mm de sa place" % (1000 * e)] if e > 0.0015 else []
                f += [] if v["solide"] else ["volume ouvert"]
                f += ["face ni plane ni cylindrique"] if any(g == "autre" for g, _a in v["faces"]) else []
                f += ["ombrage dévié de %.0f° sur une face plane" % a for g, a in v["faces"] if g != "cylindre" and a > 1]
        mauvais += bool(f)
        if f:
            print("NON %s l %s h %s côtés %s, appui %d, mur %s, retrait %s : %s" % (
                r["forme"], r["l"], r["h"], r["petit"], r["appui"], r["mur"], r["retrait"], " ; ".join(f)))
    for c in COURBES:
        f = fautes_courbe(c)
        mauvais += bool(f)
        if f:
            print("NON mur courbe de rayon %s, baie de %s : %s" % (c[0], 2 * c[3], " ; ".join(f)))
    for nom in interface():
        mauvais += 1
        print("NON gdl_menuiserie._Moi n'a pas « %s », que gdl_mur_hote appelle" % nom)
    # un retour de mur derrière un tableau n'est pas coupé
    if P.debords((0.1, 0.2), [(0.1, 3.0), (0.1, 0.2)]) != (0.0, 0.0):
        mauvais += 1
        print("NON un retour de mur serait coupé")
    print("Baie : %s." % ("%d faute(s)" % mauvais if mauvais else "%d baies nettes, %d murs courbes traversés" % (len(liste), len(COURBES))))
    return False if mauvais else None if vu is None else True


if __name__ == "__main__":
    fait = main()
    sys.exit(2 if fait is None else 0 if fait else 1)      # 2 : rien n'a été vérifié
