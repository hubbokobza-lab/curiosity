# -*- coding: utf-8 -*-
"""Rendus de contrôle d'une cuisine à façades dessinées, sans Rhino : le linéaire est calculé par gdl_cuisine_plan,
les meubles par cuisine_facades, l'image par Blender en arrière-plan.

    python3 -B tools/rendu_cuisine.py                    toutes les cuisines d'essai, dans travail/rendus/
    python3 -B tools/rendu_cuisine.py noyer planche      celles-là
    … --sortie DOSSIER   ailleurs ;  … --apercu   petit et rapide

Ce que l'image ne montre pas comme Rhino : l'évier et la hotte encastrée sont ici des volumes simples (dans Rhino,
ce sont les objets de la bibliothèque), et rien ne dit que la fenêtre d'options marche. Les murs et le sol sont là
pour l'échelle. Blender est cherché dans /Applications ou par la variable BLENDER."""
import json
import math
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get("BLENDER") or "/Applications/Blender.app/Contents/MacOS/Blender"
APERCU = "--apercu" in sys.argv


def _m(t, l, **kw):
    return dict({"type": t, "l": l, "src": "", "haut": "", "src_haut": "", "epingle": 1}, **kw)


def _disp(*troncons):
    return {"troncons": [list(t) for t in troncons], "coins": [{"type": "angle", "src": "", "src_haut": ""}] * (len(troncons) - 1)}


# Cuisines d'essai : tracé (m, la pièce à droite), réglages, modules imposés (sinon la composition par défaut)
CUISINES = {
    # linéaire bas en noyer : panneaux entre montants, lèvre filante, deux grands tiroirs par meuble, pierre fine, crédence basse
    "noyer": {"courbe": [(0, 0), (3.3, 0)], "hauts": 0, "facades": "montants", "prise": "levre", "decoupe": "casseroliers",
              "teinte_facades": "noyer", "fil_facades": "horizontal", "evier_pose": "sous_plan", "teinte_plan": "pierre_claire", "epaisseur": 0.02, "debord": 0.025, "hauteur_credence": 0.38, "rayon_credence": 0.05,
              "joues": "fin", "hauteur_plinthe": 0.09,
              "modules": _disp([_m("evier", 0.6, decoupe="casseroliers"), _m("plaques", 0.9), _m("bas", 0.6), _m("bas", 0.6), _m("bas", 0.6)])},
    "gorge": {"courbe": [(0, 0), (3.6, 0), (3.6, -2.4)], "facades": "lisse", "prise": "gorge", "teinte_facades": "chene_clair",
              "teinte_plan": "marbre", "epaisseur": 0.02},
    "cuvette": {"courbe": [(0, 0), (4.2, 0)], "facades": "lisse", "prise": "cuvette", "teinte_facades": "sauge", "teinte_prises": "laiton",
                "teinte_plan": "quartz", "epaisseur": 0.02, "decoupe": "tiroir_porte"},
    "cuvette_longue": {"courbe": [(0, 0), (4.2, 0)], "facades": "lisse", "prise": "cuvette_longue", "teinte_facades": "creme",
                       "teinte_plan": "travertin", "epaisseur": 0.03, "decoupe": "tiroirs"},
    "chant": {"courbe": [(0, 0), (4.2, 0)], "facades": "lisse", "prise": "chant", "teinte_facades": "noyer", "teinte_plan": "quartz",
              "epaisseur": 0.02, "decoupe": "casseroliers"},
    "barres": {"courbe": [(0, 0), (4.8, 0)], "facades": "lisse", "prise": "barre", "teinte_facades": "creme", "teinte_prises": "noir",
               "teinte_plan": "marbre", "epaisseur": 0.02, "teinte_credence": "beton",
               "modules": _disp([_m("frigo", 0.6), _m("bas", 0.6, decoupe="tiroirs"), _m("bas", 0.6), _m("plaques", 0.6, haut="haut"),
                                 _m("bas", 0.6), _m("evier", 0.6), _m("lave_vaisselle", 0.6), _m("colonne", 0.6)])},
    "cadre": {"courbe": [(0, 0), (4.2, 0)], "facades": "cadre", "prise": "barre", "teinte_facades": "chene_clair", "teinte_prises": "inox",
              "teinte_plan": "travertin", "epaisseur": 0.03, "hauts": 0, "hauteur_credence": 0.45,
              "modules": _disp([_m("four", 0.6), _m("colonne", 0.6), _m("bas", 0.9, decoupe="tiroirs"), _m("evier", 0.9),
                                _m("bas", 0.6, decoupe="tiroirs"), _m("lave_vaisselle", 0.6)])},
    "tasseaux": {"courbe": [(0, 0), (3.0, 0)], "facades": "tasseaux", "prise": "aucune", "teinte_facades": "chene", "teinte_plan": "quartz",
                 "epaisseur": 0.02, "hauts": 0, "hauteur_credence": 0.2, "joues": "deux",
                 "modules": _disp([_m("bas", 0.6), _m("evier", 0.6), _m("bas", 0.6), _m("bas", 0.6), _m("bas", 0.6)])},
    # bas en noyer, hauts laqués, colonnes en laque foncée
    "groupes": {"courbe": [(0, 0), (4.2, 0)], "facades": "lisse", "prise": "gorge", "teinte_facades": "noyer", "teinte_hauts": "blanc",
                "facades_colonnes": "cadre", "teinte_colonnes": "vert", "teinte_plan": "quartz", "epaisseur": 0.02, "decoupe": "casseroliers",
                "modules": _disp([_m("four", 0.6), _m("colonne", 0.6), _m("bas", 0.6), _m("evier", 0.6), _m("bas", 0.6), _m("plaques", 0.6), _m("bas", 0.6)])},
    # bout et angle arrondis, façades cintrées
    "arrondis": {"courbe": [(0, 0), (3.0, 0), (3.0, -2.5)], "facades": "lisse", "prise": "gorge", "teinte_facades": "sauge", "teinte_plan": "quartz",
                 "epaisseur": 0.02, "hauts": 0, "hauteur_credence": 0.38, "rayon_credence": 0.12, "bouts_arrondis": "deux", "angles_arrondis": 1,
                 "rayon_meubles": 0.35,
                 "modules": {"troncons": [[_m("bas", 0.6), _m("evier", 0.8), _m("bas", 0.6)], [_m("plaques", 0.9), _m("bas", 0.6)]],
                             "coins": [{"type": "angle", "src": "", "src_haut": ""}]}},
    # angles de transition : L rentrant, L sortant, angle obtus, U
    "angle_l": {"courbe": [(0, 0), (3.6, 0), (3.6, -2.6)], "angles": "transition", "facades": "lisse", "prise": "gorge", "decoupe": "casseroliers",
                "teinte_facades": "chene", "teinte_hauts": "blanc", "teinte_plan": "quartz", "epaisseur": 0.02},
    "angle_bois": {"courbe": [(0, 0), (3.6, 0), (3.6, -2.6)], "angles": "transition", "facades": "lisse", "prise": "gorge", "decoupe": "casseroliers",
                   "teinte_facades": "blanc", "teinte_plan": "noyer", "hauts": 0, "evier_pose": "sous_plan", "jambage": "fin", "hauteur_credence": 0.1},
    "angle_bois_sortant": {"courbe": [(0, 0), (2.4, 0), (2.4, 2.4)], "angles": "transition", "angle_sortant": "arrondi", "rayon_meubles": 0.35, "facades": "lisse",
                           "prise": "aucune", "teinte_facades": "blanc", "teinte_plan": "chene", "hauts": 0, "evier_pose": "sous_plan", "hauteur_credence": 0.1},
    "angle_sortant": {"courbe": [(0, 0), (2.4, 0), (2.4, 2.4)], "angles": "transition", "angle_sortant": "arrondi", "rayon_meubles": 0.35, "facades": "lisse",
                      "prise": "gorge", "teinte_facades": "sauge", "teinte_plan": "marbre", "epaisseur": 0.02, "hauts": 0, "hauteur_credence": 0.3},
    "angle_obtus": {"courbe": [(0, 0), (2.8, 0), (2.8 + 2.4 * 0.7071, -2.4 * 0.7071)], "angles": "transition", "facades": "montants", "prise": "levre",
                    "teinte_facades": "noyer", "fil_facades": "horizontal", "teinte_plan": "pierre_claire", "epaisseur": 0.02, "hauts": 0,
                    "hauteur_credence": 0.38},
    "angle_u": {"courbe": [(0, -2.4), (0, 0), (3.2, 0), (3.2, -2.4)], "angles": "transition", "facades": "lisse", "prise": "barre", "teinte_prises": "noir",
                "teinte_facades": "creme", "teinte_plan": "travertin", "epaisseur": 0.03, "hauts": 0, "hauteur_credence": 0.4},
    # îlot à assises, retombée du plan aux deux bouts, dos en façades
    "ilot": {"courbe": [(0, 0), (2.4, 0)], "ilot": 1, "facades": "lisse", "prise": "gorge", "teinte_facades": "chene", "teinte_plan": "travertin",
             "epaisseur": 0.04, "debord": 0.02, "assises": 0.35, "jambage": "deux", "decoupe": "casseroliers"},
    "ilot_double": {"courbe": [(0, 0), (2.4, 0)], "ilot": 1, "dos": "meubles", "sur_ilot": "evier", "assises": 0.0, "facades": "montants",
                    "prise": "levre", "teinte_facades": "noyer", "teinte_plan": "pierre_claire", "epaisseur": 0.02},
    # îlots d'après une courbe (formes : ilots_essai.py) ; « ilots » : toutes les formes sur une planche
    "haricot": {"contour": "haricot", "ilot": 1, "facades": "cannelee", "prise": "aucune", "teinte_facades": "noyer", "teinte_plan": "pierre_claire",
                "epaisseur": 0.03, "sur_ilot": "deux"},
    "rond": {"contour": "cercle", "ilot": 1, "facades": "lisse", "prise": "gorge", "teinte_facades": "chene", "teinte_plan": "quartz", "epaisseur": 0.03},
    "ilot_L": {"contour": "L", "ilot": 1, "facades": "lisse", "prise": "gorge", "teinte_facades": "vert", "teinte_plan": "chene", "epaisseur": 0.04, "sur_ilot": "deux"},
    "ilot_S": {"contour": "S", "ilot": 1, "facades": "lisse", "prise": "levre", "decoupe": "casseroliers", "teinte_facades": "chene_clair", "teinte_plan": "quartz", "epaisseur": 0.03},
    "sans_hotte": {"courbe": [(0, 0), (4.2, 0)], "facades": "lisse", "prise": "gorge", "teinte_facades": "chene", "teinte_hauts": "blanc", "teinte_plan": "quartz",
                   "epaisseur": 0.02, "hotte_mur": "aucune"},
    # les cinq hottes dessinées, plafond à 2,60 m
    "hotte_voile": {"courbe": [(0, 0), (4.2, 0)], "facades": "lisse", "prise": "gorge", "teinte_facades": "chene_clair", "teinte_plan": "marbre",
                    "epaisseur": 0.02, "hotte_mur": "voile", "plafond": 2.6},
    "hotte_coffre": {"courbe": [(0, 0), (4.2, 0)], "facades": "lisse", "prise": "gorge", "teinte_facades": "noyer", "teinte_plan": "quartz",
                     "epaisseur": 0.02, "hotte_mur": "coffre", "plafond": 2.6},
    "hotte_tablette": {"courbe": [(0, 0), (4.2, 0)], "facades": "lisse", "prise": "gorge", "teinte_facades": "sauge", "teinte_plan": "travertin",
                       "epaisseur": 0.03, "hauts": 0, "hotte_mur": "tablette"},
    "hotte_coupole": {"courbe": [(0, 0), (2.4, 0)], "ilot": 1, "facades": "lisse", "prise": "gorge", "teinte_facades": "chene", "teinte_plan": "travertin",
                      "assises": 0.35, "jambage": "deux", "decoupe": "casseroliers", "hotte_ilot": "coupole", "plafond": 2.6},
    "hotte_plan": {"courbe": [(0, 0), (2.4, 0)], "ilot": 1, "facades": "lisse", "prise": "gorge", "teinte_facades": "noyer", "teinte_plan": "quartz",
                   "epaisseur": 0.02, "assises": 0.35, "decoupe": "casseroliers", "hotte_ilot": "plan"},
}


def planche():
    """Un meuble bas par modèle de façade et par prise de main, côte à côte : [(titre, réglages)]."""
    sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
    import cuisine_facades as CF
    out = []
    for fa, _l in CF.FACADES:
        for pr in CF.COMPATIBLE[fa]:
            out.append({"facades": fa, "prise": pr})
    return out


# ----------------------------------------------------------------------------
# Composition, sans Rhino
# ----------------------------------------------------------------------------
def composer(v):
    """Réglages -> [{"v": sommets, "f": faces, "rgb": couleur, "fil": axe du fil du bois}] et l'emprise."""
    sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
    import cuisine_facades as CF
    import cuisine_hottes as CH
    import gdl_cuisine_plan as C
    v = dict({"joues": "deux"}, **v)           # comme une cuisine neuve
    f = lambda k, d: float(v.get(k) if v.get(k) is not None else d)
    r = CF.reglages(v, {"H": f("hauteur_bas", 0.9), "ep": f("epaisseur", 0.04), "deb": f("debord", 0.02), "prof": f("profondeur", 0.6),
                        "ecart": f("ecart_hauts", 0.6), "angle": f("cote_angle", 1.0)})
    coul = CF.couleurs(v)
    bois = set(mat for mat, rgb in coul.items() if rgb in CF.TEXTURES)
    libre = v.get("contour")
    if libre and not isinstance(libre, dict):
        import ilots_essai
        libre = ilots_essai.FORMES[libre]
    if libre:                              # îlot d'après une courbe : cuisine_ilot, et une ligne le long du devant pour l'image
        import cuisine_ilot as CI
        I = CI.composer(libre, r, CI.options(v))
        P, (dx, dy) = I["contour"], I["axe"]
        cx, cy = [(min(p[q] for p in P) + max(p[q] for p in P)) / 2.0 for q in (0, 1)]
        h = max(abs((p[0] - cx) * dx + (p[1] - cy) * dy) for p in P)
        v = dict(v, courbe=[(cx - dx * h, cy - dy * h), (cx + dx * h, cy + dy * h)], ilot=1, contour=None)
    pts = C.normaliser(v["courbe"])
    r["ilot"] = CF.est_ilot(v, pts)
    disp = C.accorder(v.get("modules"), pts, r["prof"], r["angle"], (v.get("sur_ilot") or "plaques") if r["ilot"] else None)
    mods, coins = C.placements(pts, disp, r["prof"], r["angle"])
    out = []

    def pose(lot, o, d, z):
        for S, F, mat, _piece, UV in lot.habille(r, bois, o[0] * d[0] + o[1] * d[1]):
            P = [(o[0] + d[0] * x - d[1] * y, o[1] + d[1] * x + d[0] * y, z + zz) for x, y, zz in S]
            out.append({"v": P, "f": [list(q) for q in F], "rgb": coul.get(mat, CF.CAISSON), "uv": UV})

    def boite(o, d, x0, x1, y0, y1, z0, z1, rgb):
        lot = CF.Lot()
        lot.boite(x0, x1, y0, y1, z0, z1, "x", "x")
        S, F, _m, _p = lot.morceaux[0]
        out.append({"v": [(o[0] + d[0] * x - d[1] * y, o[1] + d[1] * x + d[0] * y, z) for x, y, z in S], "f": [list(q) for q in F], "rgb": rgb})

    trous = []

    def percer(contour, trou, z0, z1, rgb):
        """Dalle droite percée d'un trou : la découpe est rejointe au contour par un trait de scie sans épaisseur."""
        i, j = min(((i, j) for i in range(len(contour)) for j in range(len(trou))),
                   key=lambda q: math.hypot(contour[q[0]][0] - trou[q[1]][0], contour[q[0]][1] - trou[q[1]][1]))
        aire = lambda P: sum(P[k - 1][0] * P[k][1] - P[k][0] * P[k - 1][1] for k in range(len(P)))
        if aire(contour) * aire(trou) > 0:
            trou = trou[::-1]
            j = len(trou) - 1 - j
        return contour[:i + 1] + trou[j:] + trou[:j + 1] + contour[i:]

    def dalle(contour, z0, z1, rgb, bas=None, branche=None):
        n = len(contour)
        P = [(x, y, z0) for x, y in (bas or contour)] + [(x, y, z1) for x, y in contour]
        F = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        P, F, uv = CF.plaquer_plan(P, F, CF.repere_plan(pts, branche), z1, rgb in CF.TEXTURES)
        F = [list(q) for q in F]
        out.append({"v": P, "f": F, "rgb": rgb, "uv": uv})
    H, ep = r["H"], r["ep"]
    haut_plan = H + ep
    if libre:
        for lot, o, d in [(p["lot"], p["o"], p["d"]) for p in I["pieces"]] + I["appareils"]:
            pose(lot, o, d, 0.0)
        P = I["contour"]
        for t in I["trous"][-1:] if any(piece == "evier" for lot, _o, _d in I["appareils"] for _s, _f, _m, piece in lot.morceaux) else []:
            P = percer(P, t, H, haut_plan, None)
        dalle(P, H, haut_plan, coul["plan"])
        for a in I["avis"]:
            print("  " + a)
        return out, pts, r
    hauts = bool(v.get("hauts", 1)) and not r["ilot"]
    ronds = CF.bouts_arrondis(C, pts, mods, r)
    hottes, sans_haut = CH.implanter(r, mods, hauts, C.GRAND)
    for p in mods:
        m, o, d, l, t = p["m"], p["o"], p["d"], float(p["m"]["l"]), p["m"]["type"]
        rond = ronds.get((p["i"], p["k"]), False)
        if rond is None or p.get("absorbe"):
            continue
        if rond:
            pose(CF.module_bout(rond[1], r, rond[0], m.get("decoupe")), o, d, 0.0)
        elif t == "fileuse":
            pose(CF.fileuse(l, r), o, d, 0.0)
        elif t in C.GRAND:
            pose(CF.teinter(CF.module_colonne(l, CF.pour(r, "colonnes"), t == "four"), "colonnes"), o, d, 0.0)
        elif t == "lave_vaisselle":
            pose(CF.module_bas(l, r, "integre"), o, d, 0.0)
        elif C.ROLE.get(t):
            pose(CF.module_bas(l, r, m.get("decoupe") or ("portes" if t == "evier" else None), evier=t == "evier" and r["sous_plan"]), o, d, 0.0)
        if t == "plaques":
            pose(CF.table_cuisson(l, r), o, d, 0.0)          # le verre cache sa découpe : pas percée ici
        if t == "evier" and r["sous_plan"]:
            pose(CF.evier_sous_plan(l, r), o, d, 0.0)
            x0, x1, y0, y1 = CF.cuve(l, r)
            trous.append([(o[0] + d[0] * x - d[1] * y, o[1] + d[1] * x + d[0] * y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
        elif t == "evier":         # volumes simples : dans Rhino, l'évier de la bibliothèque
            boite(o, d, 0.08, l - 0.08, -r["prof"] + 0.1, -0.14, haut_plan, haut_plan + 0.002, coul["inox"])
            S, F = CF.tour([(0.012, haut_plan), (0.012, haut_plan + 0.28)], 2, 8, 0.0, (l / 2.0, -0.07))
            out.append({"v": [(o[0] + d[0] * x - d[1] * y, o[1] + d[1] * x + d[0] * y, z) for x, y, z in S], "f": [list(q) for q in F], "rgb": coul["inox"]})
            boite(o, d, l / 2.0 - 0.009, l / 2.0 + 0.009, -0.24, -0.07, haut_plan + 0.26, haut_plan + 0.278, coul["inox"])
        if (p["i"], p["k"]) in hottes:
            lot, dx = hottes[(p["i"], p["k"])]
            pose(lot, (o[0] + d[0] * dx, o[1] + d[1] * dx), d, 0.0)
        if hauts and t not in C.GRAND and (p["i"], p["k"]) not in sans_haut:
            h = m.get("haut") or C.HAUT_DEFAUT.get(t, "haut")
            if h == "hotte" and r["hotte"] in ("plan", "aucune"):
                h = "haut"
            if h == "haut":
                pose(CF.teinter(CF.module_haut(l, CF.pour(r, "hauts")), "hauts"), o, d, r["zmid"])
            elif h == "etagere":
                pose(CF.teinter(CF.etagere(l, r), "hauts"), o, d, r["zmid"])
            elif h == "hotte":
                rh = CF.pour(r, "hauts")
                boite(o, d, 0.0, l, -0.5, 0.0, r["zmid"], r["zmid"] + CF.BANDEAU - 0.003, coul["inox"])
                boite(o, d, 0.0, l, -CF.corps_de_hotte(rh), 0.0, r["zmid"] + CF.BANDEAU - 0.003, r["zmid"] + CF.CORPS_HOTTE, coul["inox"])
                pose(CF.teinter(CF.sur_hotte(l, rh), "hauts"), o, d, r["zmid"])
    for c in coins:
        if c["nature"] in C.RELIEE and c["m"].get("type") == "transition":
            pose(CF.coin_transition(r, c, CF.decoupe_voisine(r, disp, c)), c["o"], c["d_out"], 0.0)
            if hauts and CF.coin_a_hauts(C, disp, c):
                pose(CF.teinter(CF.coin_transition(CF.pour(r, "hauts"), c, None, True), "hauts"), c["o"], c["d_out"], r["zmid"])
        if c["nature"] == "angle" and c["m"].get("type") == "angle":
            pose(CF.coin_bas(r), c["o"], c["d_out"], 0.0)
            if hauts:
                pose(CF.teinter(CF.coin_haut(CF.pour(r, "hauts")), "hauts"), c["o"], c["d_out"], r["zmid"])
    plans, lots, credences = CF.plan_de_travail(C, pts, disp, r)
    for lot, o, d in lots:
        pose(lot, o, d, 0.0)
    plans = [q for p in plans for q in CF.branches_plan(pts, p, trous)] if r["plan_bois"] else [p + (range(len(trous)), None) for p in plans]
    for haut, bas, rayons, rangs, branche in plans:
        haut, bas = CF.arrondir(haut, rayons), CF.arrondir(bas, rayons)
        for t in [trous[q] for q in rangs] if haut == bas else []:
            haut = bas = percer(haut, t, H, haut_plan, None)
        dalle(haut, H, haut_plan, coul["plan"], bas, branche)
    if v.get("credence", 1):
        hc = f("hauteur_credence", 0.0) or CF.sous_les_hauts(r, len(pts) - 1)
        for contour, arrondis in credences:
            if arrondis:
                pose(CF.credence_arrondie(contour, hc, r["arr_cred"], arrondis), (0.0, 0.0), (1.0, 0.0), haut_plan)
                continue
            dalle(contour, haut_plan, haut_plan + hc, coul["credence"])
    for m in out:
        xs = [[p[i] for p in m["v"]] for i in range(3)]
        d = [max(x) - min(x) for x in xs]
        m["fil"] = d.index(max(d))
    return out, pts, r


def planche_composee(cas):
    """Les meubles de la planche, alignés, un tous les 75 cm."""
    out = []
    for i, regl in enumerate(cas):
        v = dict({"courbe": [(i * 0.75, 0), (i * 0.75 + 0.6, 0)], "hauts": 0, "credence": 0, "teinte_facades": "chene_clair", "epaisseur": 0.02,
                  "decoupe": "tiroir_porte", "joues": "aucune", "modules": _disp([_m("bas", 0.6)])}, **regl)
        out += composer(v)[0]
    return out, [(0, 0), (len(cas) * 0.75 - 0.15, 0)], None


def planche_ilots():
    """Toutes les formes d'îlot d'essai, en damier ; les réglages changent d'une forme à l'autre."""
    import ilots_essai
    styles = [{"facades": "lisse", "prise": "gorge", "teinte_facades": "chene_clair", "teinte_plan": "quartz"},
              {"facades": "cannelee", "prise": "aucune", "teinte_facades": "noyer", "teinte_plan": "pierre_claire", "sur_ilot": "deux"},
              {"facades": "montants", "prise": "levre", "teinte_facades": "vert", "teinte_plan": "quartz", "decoupe": "casseroliers"},
              {"facades": "tasseaux", "prise": "aucune", "teinte_facades": "chene", "teinte_plan": "beton", "sur_ilot": "evier"},
              {"facades": "cadre_large", "prise": "bouton", "teinte_facades": "creme", "teinte_prises": "laiton", "teinte_plan": "chene", "sur_ilot": "deux"}]
    out = []
    for i, nom in enumerate(sorted(ilots_essai.FORMES)):
        m, _p, _r = composer(dict({"contour": ilots_essai.FORMES[nom], "ilot": 1, "epaisseur": 0.03}, **styles[i % len(styles)]))
        P = [p for q in m for p in q["v"]]
        cx, cy = [(min(p[q] for p in P) + max(p[q] for p in P)) / 2.0 for q in (0, 1)]
        dx, dy = (i % 5) * 4.4 - cx, -(i // 5) * 3.9 - cy
        for q in m:
            q["v"] = [(x + dx, y + dy, z) for x, y, z in q["v"]]
        out += m
        print("  rang %d, place %d : %s" % (i // 5 + 1, i % 5 + 1, nom))
    return out


# ----------------------------------------------------------------------------
# Dans Blender
# ----------------------------------------------------------------------------
def dans_blender(fichier):
    import bpy
    from mathutils import Vector
    with open(fichier) as f:
        lot = json.load(f)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = lot["passes"]
    sc.cycles.use_denoising = True
    sc.render.threads_mode, sc.render.threads = "FIXED", 5
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    monde = bpy.data.worlds.new("m")
    sc.world = monde
    monde.use_nodes = True
    fond = next(n for n in monde.node_tree.nodes if n.type == "BACKGROUND")
    fond.inputs["Color"].default_value, fond.inputs["Strength"].default_value = (1, 1, 1, 1), 0.42
    mats = {}

    def lin(c):
        return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

    def matiere(rgb, fil, uv=False):
        fiche = lot["matieres"].get(",".join(str(int(q)) for q in rgb))
        k = (tuple(rgb), fil if fiche and fiche["image"] else 0, uv)
        if k in mats:
            return mats[k]
        m = bpy.data.materials.new("m")
        m.use_nodes = True
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = lin([x / 255.0 for x in rgb]) + [1]
        if fiche:
            b.inputs["Metallic"].default_value = fiche["metal"]
            b.inputs["Roughness"].default_value = max(0.12, fiche["rugosite"])
            if fiche["image"]:
                co = nt.nodes.new("ShaderNodeTexCoord")
                mp = nt.nodes.new("ShaderNodeMapping")
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = bpy.data.images.load(fiche["image"], check_existing=True)
                t.projection = "FLAT" if uv else "BOX"
                s = 1.0 / fiche["cote"]
                mp.inputs["Scale"].default_value = (s, s, s)
                if fiche["bois"] and not uv:          # le fil de l'image est vertical : on le couche le long du morceau
                    mp.inputs["Rotation"].default_value = {0: (0, 1.5708, 0), 1: (1.5708, 0, 0), 2: (0, 0, 0)}[fil]
                nt.links.new(co.outputs["UV" if uv else "Object"], mp.inputs["Vector"])
                nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
                nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        else:
            b.inputs["Roughness"].default_value = 0.6
        mats[k] = m
        return m
    for image in lot["images"]:
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        sol = bpy.data.lights.new("s", "SUN")
        sol.energy, sol.angle = 1.7, 0.6
        o = bpy.data.objects.new("s", sol)
        o.rotation_euler = image["soleil"]
        sc.collection.objects.link(o)
        for m in image["maillages"]:
            me = bpy.data.meshes.new("x")
            me.from_pydata(m["v"], [], m["f"])
            if m.get("uv"):
                couche = me.uv_layers.new(name="fil")
                for b in me.loops:
                    couche.data[b.index].uv = m["uv"][b.vertex_index]
            me.shade_smooth()          # comme Rhino : lisse, sauf aux arêtes vives
            me.set_sharp_from_angle(angle=0.4)
            me.materials.append(matiere(m["rgb"], m.get("fil", 2), bool(m.get("uv"))))
            sc.collection.objects.link(bpy.data.objects.new("x", me))
        cam = bpy.data.cameras.new("c")
        cam.lens = image["focale"]
        co = bpy.data.objects.new("c", cam)
        co.location = image["oeil"]
        d = Vector(image["cible"]) - Vector(image["oeil"])
        co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        sc.render.resolution_x, sc.render.resolution_y = image["taille"]
        sc.render.filepath = image["sortie"]
        bpy.ops.render.render(write_still=True)


# ----------------------------------------------------------------------------
# Préparation
# ----------------------------------------------------------------------------
def _decor(pts, mailles, mur=True):
    """Murs derrière le tracé et sol : pour l'échelle."""
    xs = [p[0] for m in mailles for p in m["v"]]
    ys = [p[1] for m in mailles for p in m["v"]]
    out = [{"v": [(min(xs) - 4, min(ys) - 5, 0), (max(xs) + 4, min(ys) - 5, 0), (max(xs) + 4, max(ys) + 1, 0), (min(xs) - 4, max(ys) + 1, 0)],
            "f": [[0, 1, 2, 3]], "rgb": (196, 184, 164)}]
    for i, (a, b) in enumerate(zip(pts, pts[1:]) if mur else []):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
        a2 = (a[0] - u[0] * (1.2 if i == 0 else 0.0), a[1] - u[1] * (1.2 if i == 0 else 0.0))
        b2 = (b[0] + u[0] * (1.2 if i == len(pts) - 2 else 0.0), b[1] + u[1] * (1.2 if i == len(pts) - 2 else 0.0))
        out.append({"v": [(a2[0], a2[1], 0), (b2[0], b2[1], 0), (b2[0], b2[1], 2.7), (a2[0], a2[1], 2.7)], "f": [[0, 1, 2, 3]], "rgb": (238, 236, 230)})
    return out


def _vue(pts, mailles, large, detail=None):
    """Œil et cible : de face, un peu de côté, à hauteur d'homme ; detail : (x, y, z, recul) pour une vue rapprochée."""
    P = [p for m in mailles for p in m["v"]]
    c = [(min(p[i] for p in P) + max(p[i] for p in P)) / 2.0 for i in range(3)]
    n = [0.0, 0.0]
    for a, b in zip(pts, pts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n[0] += (b[1] - a[1]); n[1] += -(b[0] - a[0])
    k = math.hypot(n[0], n[1]) or 1.0
    n = (n[0] / k, n[1] / k)
    t = (-n[1], n[0])
    if detail:
        x, y, z, recul = detail
        return (x + n[0] * recul + t[0] * recul * 0.45, y + n[1] * recul + t[1] * recul * 0.45, z + recul * 0.35), (x, y, z), 50
    env = max(max(p[0] for p in P) - min(p[0] for p in P), max(p[1] for p in P) - min(p[1] for p in P))
    recul = env * (1.05 if large else 0.95) + 1.2
    return (c[0] + n[0] * recul + t[0] * recul * 0.28, c[1] + n[1] * recul + t[1] * recul * 0.28, 1.55), (c[0], c[1], 0.95), 32


def preparer(noms, sortie):
    sys.path.insert(0, ICI)
    sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
    import faux_rhino
    faux_rhino.installer()
    import gdl_matieres as GM
    import cuisine_facades as CF
    matieres = {}
    for rgb, fiche in GM.MATERIAUX.items():
        image = GM.TEXTURES.get(rgb)
        matieres[",".join(str(q) for q in rgb)] = {
            "metal": fiche[1], "rugosite": fiche[2],
            "image": os.path.join(GM.IMAGES, image[0]) if image else None, "cote": image[1] if image else 1.0,
            "bois": bool(image and image[2] == GM.BOIS)}
    images = []
    taille = (800, 500) if APERCU else (1500, 920)
    soleil = (math.radians(52), math.radians(8), math.radians(-35))
    for nom in noms:
        if nom == "planche":
            cas = planche()
            for k in range(0, len(cas), 6):
                mailles, pts, _r = planche_composee(cas[k:k + 6])
                cx = (pts[0][0] + pts[1][0]) / 2.0
                images.append({"maillages": mailles + _decor(pts, mailles), "oeil": (cx + 0.9, -4.6, 1.5), "cible": (cx, -0.3, 0.5),
                               "focale": 35, "taille": (taille[0], int(taille[0] * 0.36)), "soleil": soleil, "titres": cas[k:k + 6],
                               "sortie": os.path.join(sortie, "planche_%d.png" % (k // 6 + 1))})
            continue
        if nom == "ilots":
            mailles = planche_ilots()
            for q, oeil in (("devant", (8.8, -19.0, 11.5)), ("dos", (8.8, 11.5, 11.0))):
                images.append({"maillages": mailles + _decor([], mailles, False), "oeil": oeil, "cible": (8.8, -4.1 + (0.5 if q == "dos" else -0.4), 0.3), "focale": 31,
                               "taille": (taille[0] * 6 // 5, taille[1]), "soleil": soleil if q == "devant" else (math.radians(50), 0.0, math.radians(150)),
                               "sortie": os.path.join(sortie, "ilots_%s.png" % q)})
            continue
        mailles, pts, r = composer(CUISINES[nom])
        decor = _decor(pts, mailles, not r["ilot"])
        if r["ilot"]:            # le dos, vu de l'autre côté
            a, b = pts[0], pts[1]
            cx, cy = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            rec = L * 0.95 + 1.2
            images.append({"maillages": mailles + decor, "oeil": (cx - u[1] * rec + u[0] * rec * 0.45, cy + u[0] * rec + u[1] * rec * 0.45, 1.55),
                           "cible": (cx, cy, 0.6), "focale": 32, "taille": taille, "soleil": (math.radians(50), 0.0, math.radians(150)),
                           "sortie": os.path.join(sortie, "cuisine_%s_dos.png" % nom)})
        oeil, cible, focale = _vue(pts, mailles, len(pts) > 2)
        images.append({"maillages": mailles + decor, "oeil": oeil, "cible": cible, "focale": focale, "taille": taille, "soleil": soleil,
                       "sortie": os.path.join(sortie, "cuisine_%s.png" % nom)})
        # détail : le deuxième meuble, de près
        a, b = pts[0], pts[1]
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
        x = min(d - 0.4, 1.5 if "modules" not in CUISINES[nom] else 0.9)
        oeil, cible, focale = _vue(pts, mailles, False, (a[0] + u[0] * x + u[1] * r["prof"], a[1] + u[1] * x - u[0] * r["prof"], 0.72, 1.15))
        images.append({"maillages": mailles + decor, "oeil": oeil, "cible": cible, "focale": focale, "taille": taille, "soleil": soleil,
                       "sortie": os.path.join(sortie, "cuisine_%s_detail.png" % nom)})
    return {"passes": 24 if APERCU else 64, "matieres": matieres, "images": images}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sortie = os.path.join(ICI, "..", "travail", "rendus")
    if "--sortie" in sys.argv:
        sortie = sys.argv[sys.argv.index("--sortie") + 1]
        args.remove(sortie)
    sortie = os.path.abspath(sortie)
    if not os.path.isdir(sortie):
        os.makedirs(sortie)
    noms = args or sorted(CUISINES) + ["planche", "ilots"]
    lot = preparer(noms, sortie)
    if not os.path.exists(BLENDER):
        print("Blender introuvable (%s) : géométrie composée, aucune image." % BLENDER)
        return 1
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(lot, f)
    try:
        r = subprocess.run([BLENDER, "--background", "--factory-startup", "--python", os.path.abspath(__file__), "--", "--blender", f.name],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode:
            print(r.stdout.decode("utf-8", "replace")[-3000:])
            return 1
    finally:
        os.remove(f.name)
    for im in lot["images"]:
        if im.get("titres"):
            print("  de gauche à droite : " + " | ".join("%s, %s" % (t["facades"], t["prise"]) for t in im["titres"]))
        print(im["sortie"] + ("" if os.path.exists(im["sortie"]) else "   MANQUE"))
    return 0


if __name__ == "__main__":
    if "--blender" in sys.argv:
        dans_blender(sys.argv[sys.argv.index("--blender") + 1])
    else:
        sys.exit(main())
