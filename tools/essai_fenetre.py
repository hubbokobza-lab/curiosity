# -*- coding: utf-8 -*-
"""Essai hors Rhino du bouton Fenêtres : toutes les combinaisons de formes, vantaux et ouvertures.
    python3 tools/essai_fenetre.py     (depuis la racine du projet, bibliothèque FRA-SUI dans hsf/)
Contrôle : pas d'erreur, un trou aux bonnes dimensions, un vitrage par vantail, et le bon vantail qui s'ouvre
(les vitrages qui bougent entre angle 0 et 30°)."""
from __future__ import print_function
import os, sys, itertools
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "rhino")]
import gdl_menuiserie_plan as M
from gdl import Library, Interpreter, matrix
from gdl.scene import ouvertures, local_points

VITRE = 24.0


def feuilles_monde(formes):
    """Pièces ajoutées (pas les volumes soustraits), avec les transformations des groupes qui les portent."""
    def arbre(t, mats):
        if t[0] == "leaf":
            for x in feuilles(t[1], mats):
                yield x
            return
        for x in arbre(t[1], mats):
            yield x
        if t[0] == "add":
            for x in arbre(t[2], mats):
                yield x

    def feuilles(fs, mats):
        for f in fs:
            if f.kind == "csg":
                for x in arbre(f.params["tree"], mats + [f.matrix]):
                    yield x
            else:
                yield f, mats
    return feuilles(formes, [])


def vitres(formes):
    out = []
    for f, mats in feuilles_monde(formes):
        if f.material == VITRE and f.kind not in ("line", "plane"):
            pts = []
            for q in local_points(f):
                q = matrix.apply(f.matrix, q)
                for m in reversed(mats):
                    q = matrix.apply(m, q)
                pts.append(q)
            out.append(tuple(round(g(p[i] for p in pts), 3) for i in range(3) for g in (min, max)))
    return out


def attendu(r):
    """Vantaux ouvrants attendus : liste de positions, de gauche à droite vues de l'intérieur."""
    n, o = r["vantaux"], r["ouverture"]
    if o in ("fixe", "coulissant"):
        return []
    if n == 1:
        return [0]
    if o == "francaise":
        return [0, 1]
    return {"gauche": [0], "droite": [n - 1], "cotes": [0, 2], "milieu": [1]}[o]


def main():
    hsf = os.path.join(ROOT, "hsf")
    dossiers = [os.path.join(hsf, d) for d in (os.listdir(hsf) if os.path.isdir(hsf) else []) if "FRA-SUI" in d]
    if not dossiers:
        print("essai_fenetre : non passé, bibliothèque FRA-SUI introuvable dans hsf/.")
        return None
    lib = Library(dossiers)
    total = bons = 0
    for forme, _l in M.FORMES:
        for n in (1, 2, 3):
            for (o, _t), men, imp, osc, pente in itertools.product(
                    M.ouvertures(forme, n), (0, 1), (0, 1), (0, 1), ("gauche", "droite")):
                base = {"forme": forme, "vantaux": n, "ouverture": o, "meneau": men, "imposte": imp, "oscillo": osc,
                        "pente": pente, "l": 0.8 * n, "h": 1.7, "petit": 1.35, "mur": 0.30}
                r = M.normaliser(base)
                inutiles = M.sans_objet(r)
                if any(base[c] and c in inutiles for c in ("meneau", "imposte", "oscillo")) or \
                        (pente == "droite" and "pente" in inutiles):
                    continue
                total += 1
                defauts = []
                scenes = []
                for angle in (0.0, 30.0):
                    nom, d = M.vers_gdl(dict(r, angle=angle))
                    s = Interpreter(lib).run_part(lib.find(nom), overrides=d, resol=M.facettes(r))
                    if s.report["errors"] or s.report["macros"]:
                        defauts.append("erreurs %s %s" % (s.report["errors"][:1], dict(s.report["macros"])))
                    scenes.append(s)
                v0, v1 = [sorted(vitres(s.shapes)) for s in scenes]
                bas = [v for v in v0 if v[2] < 0.6]
                if len(bas) != n:
                    defauts.append("%d vitrages en bas pour %d vantaux" % (len(bas), n))
                if imp and len(v0) - len(bas) != (1 if n != 2 or not men else 1) and not (n == 2):
                    defauts.append("imposte : %d vitrages" % (len(v0) - len(bas)))
                bouge = [i for i, v in enumerate(bas) if v not in v1]
                att = attendu(r)
                if M.miroir(r):
                    att = sorted(n - 1 - i for i in att)
                if bouge != att:
                    defauts.append("ouvrants %s au lieu de %s" % (bouge, att))
                tr = ouvertures(scenes[0], r["mur"], r["retrait"])
                la = max([max(q[0] for q in c) - min(q[0] for q in c) for c, _a, _b in tr] or [0])
                ha = max([max(q[1] for q in c) for c, _a, _b in tr] or [0])
                if not (r["l"] - 1e-3 <= la <= r["l"] + 0.2 and r["h"] - M.CORDE - 1e-4 <= ha <= r["h"] + 0.1):
                    defauts.append("trou %.4f x %.4f" % (la, ha))
                bons += not defauts
                if defauts:
                    print("NON %s %d %s men%d imp%d osc%d %s : %s" % (forme, n, o, men, imp, osc, pente, " ; ".join(defauts)))
    print("%d cas sur %d" % (bons, total))
    return bons == total


if __name__ == "__main__":
    fait = main()
    sys.exit(2 if fait is None else 0 if fait else 1)      # 2 : rien n'a été vérifié
