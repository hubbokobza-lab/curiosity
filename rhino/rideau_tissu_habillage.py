# -*- coding: utf-8 -*-
"""Fenêtre du rideau : élévation et coupe des plis, bilan sous l'aperçu (docs/generateur-rideau.md). Python pur : les dessins sont tirés
du rideau que l'aperçu vient de calculer (rideau_tissu.calculer), pas d'un second calcul."""
from __future__ import division, print_function, absolute_import
import gdl_habillage as H
import rideau_tissu as RT

LETTRES = {"allonge": "A", "depasse": "B", "profondeur": "C"}


def _cadre(pts, W, Ht, marge=30.0):
    """Fonction (x, y) -> pixels, y vers le haut, qui fait tenir ces points dans l'image."""
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    e = min((W - 2 * marge) / max(1e-6, x1 - x0), (Ht - 2 * marge) / max(1e-6, y1 - y0))
    dx, dy = (W - e * (x1 - x0)) / 2.0, (Ht - e * (y1 - y0)) / 2.0
    return lambda x, y: (dx + e * (x - x0), Ht - dy - e * (y - y0))


def elevation(res, W, Ht):
    """La surface vue de face, la tringle, le sol, et la place que prend chaque vantau."""
    if not res:
        return []
    C, v, sol = res["contour"], res["reglages"], res["sol"]
    n = 60
    s = [C.s0 + (C.s1 - C.s0) * i / float(n) for i in range(n + 1)]
    al = v["allonge"]
    haut, bas = [(x, C.haut(x)) for x in s], [(x, C.bas(x) - al) for x in s]
    d = v["depasse"] if v["tringle"] == "ronde" else 0.02
    zs = [RT._au_sol(sol, x) for x in s]
    f = _cadre(haut + bas + [(s[0] - max(d, 0.1), min(zs)), (s[-1] + max(d, 0.1), C.zmax)], W, Ht)
    out = [("f", [f(*p) for p in haut + bas[::-1]], "emprise", "surface")]
    for va in res["vantaux"]:
        a, b = va["s0"], va["s0"] + va["largeur"]
        q = [a + (b - a) * i / 24.0 for i in range(25)]
        x0, x1 = va["ferme"]
        r = lambda x: x0 + (x1 - x0) * (x - a) / ((b - a) or 1.0)      # ouvert, le rideau garde sa coupe
        out.append(("f", [f(x, C.haut(r(x))) for x in q] + [f(x, C.bas(r(x)) - al) for x in q[::-1]], "dessus", "rideau"))
    out.append(("l", [f(s[0] - 0.25, zs[0])] + [f(x, z) for x, z in zip(s, zs)] + [f(s[-1] + 0.25, zs[-1])], "sol", "sol"))
    if v["tringle"] != "aucune":
        P = C.porte
        out.append(("l", [f(P[0][0] - d, P[0][1])] + [f(*p) for p in P] + [f(P[-1][0] + d, P[-1][1])], "scene", "tringle"))
        if v["tringle"] == "ronde" and d > 0.01:
            a, b = f(P[-1][0], P[-1][1]), f(P[-1][0] + d, P[-1][1])
            out.append(("c", "depasse", "B", a[0], a[1], b[0], b[1], -13))
    for va in res["vantaux"]:
        e = va.get("embrasse")
        if e:
            r = e["rayon"]
            out.append(("l", [f(e["s"] - r, e["z"]), f(e["s"] + r, e["z"])], "scene", "corde"))
            out.append(("l", [f(e["sa"], e["z"] - 0.03), f(e["sa"], e["z"] + 0.03)], "scene", "corde"))
    if al:
        a, b = f(s[0], C.bas(s[0])), f(s[0], C.bas(s[0]) - al)
        out.append(("c", "allonge", "A", a[0], a[1], b[0], b[1], -13))
    return out


def coupe(res, W, Ht):
    """Quelques plis vus de dessus : la tête, et le milieu du rideau dessous."""
    if not res:
        return []
    K = res["coupes"][0]
    n = min(5, K.n) * K.m + 1
    j = min(range(len(K.h)), key=lambda i: abs(K.h[i] - 0.6 * K.h[-1]))
    P, Q = [(K.S[0][c], -K.D[0][c]) for c in range(n)], [(K.S[j][c], -K.D[j][c]) for c in range(n)]
    L = max(p[0] for p in Q) or 1.0
    y0, y1 = min(p[1] for p in Q), max(p[1] for p in Q)
    haut = max(p[1] for p in P)
    dy = y1 + 0.02 - min(p[1] for p in P)
    f = _cadre([(0.0, y0), (L, haut + dy)] + Q, W, Ht, 24.0)
    a, b = f(0.0, y1), f(0.0, y0)
    return [("l", [f(x, y + dy) for x, y in P], "sol", "tete"), ("l", [f(x, y) for x, y in Q], "sol", "plis"),
            ("c", "profondeur", "C", a[0], a[1], b[0], b[1], -13)]


def controle(dernier):
    """Le bilan : où arrive le bas, combien de plis, combien de tissu. Rien n'empêche de poser, sauf un rideau impossible."""
    res = dernier.get("calcul")
    if res is None:
        return {"etat": H.IMPOSSIBLE, "jauges": [], "titre": u"Rideau impossible", "points": [], "texte": dernier.get("msg") or u"Désignez une surface verticale."}
    points = []
    v = res["reglages"]
    if res["surplus"] > 0.004:
        points.append({"champ": "chute", "nature": H.CONSEIL, "source": "",
                       "texte": u"L'aperçu couche simplement le tissu ; sa vraie forme au sol est calculée à OK, en quelques secondes"
                       if dernier.get("simule") else u"Le tissu est simplement couché vers la pièce"})
    if dernier.get("attend"):
        points.append({"champ": "attache", "nature": H.CONSEIL, "source": "",
                       "texte": u"À OK, désignez un rectangle horizontal autour du vantail, puis le point fixe de la corde au mur"})
    elif any(va.get("embrasse") for va in res["vantaux"]) and dernier.get("simule"):
        points.append({"champ": "attache", "nature": H.CONSEIL, "source": "", "texte": u"L'aperçu esquisse le tissu retenu ; sa vraie forme est calculée à OK, en une vingtaine de secondes"})
    if v["ouverture"] > 0.0 and not res["contour"].rectangle:
        points.append({"champ": "ouverture", "nature": H.CONSEIL, "source": "",
                       "texte": u"Ouvert, le rideau garde la coupe faite rideau fermé : son bord ne suit plus la surface"})
    return {"etat": H.CONSEIL if points else H.OK, "jauges": [], "titre": RT.au_sol(res), "texte": RT.annonce(res) + u".", "points": points}


def habillage(dernier):
    face = lambda v, W, Ht: elevation(dernier.get("calcul"), W, Ht)
    plis = lambda v, W, Ht: coupe(dernier.get("calcul"), W, Ht)
    onglets = [(u"Tissu et plis", "variation", [(u"Tissu", ["tissu", "teinte", "doublure"]), (u"Plis", ["tete", "ampleur", "profondeur", "irregularite", "graine"])]),
               (u"Pose", "contour", [(u"Vantaux", ["vantaux", "cote", "ouverture"]), (u"Longueur", ["allonge", "chute", "retourner"]), (u"Embrasse", ["attache", "corde", "rail_g", "rail_d"]), (u"Dessin", ["finesse"])]),
               (u"Tringle", "trace", [("", ["tringle", "metal", "diametre", "depasse"])])]
    return {"onglets": onglets, "lettres": LETTRES, "apres": True, "schemas": {onglets[0][0]: plis, onglets[1][0]: face, onglets[2][0]: face},
            "parties": {"attache": "corde", "corde": "corde", "rail_g": "rideau", "rail_d": "rideau", "allonge": "rideau", "ouverture": "rideau", "vantaux": "rideau", "cote": "rideau", "tringle": "tringle", "diametre": "tringle",
                        "depasse": "tringle", "metal": "tringle", "tete": "tete", "ampleur": "plis", "profondeur": "plis", "irregularite": "plis"},
            "volume": dict([(n, ("tringle",)) for n in ("tringle", "diametre", "depasse")] + [("corde", ("corde",))]),
            "sans_effet": RT.sans_effet, "controle": lambda v: controle(dernier)}
