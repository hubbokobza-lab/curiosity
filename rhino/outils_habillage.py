# -*- coding: utf-8 -*-
"""Schémas cotés et réglages sans effet du mur-rideau, de la banquette, des pieds, des cadres, des corniches et de la cuisine,
pour la fenêtre d'options (docs/fenetre-options.md). Python pur : chaque dessin emploie le calcul de l'outil, pas une copie."""
from __future__ import division, print_function, absolute_import
import math
import gdl_habillage as H
import gdl_plan as GP
import mur_rideau_trame as MT
import gdl_finitions as FI

HAUT = 170


def _f(v, n, defaut=0.0):
    try:
        return float(v.get(n) if v.get(n) is not None else defaut)
    except (TypeError, ValueError):
        return defaut


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def cadrer(formes, cotes, W, Ht, marge=36.0):
    """Primitives en pixels. formes : [(genre, points en mètres, style, partie)] ; cotes : [(réglage, lettre, a, b, dx, dy)], la
    ligne de cote déportée de (dx, dy) pixels hors du dessin."""
    pts = [p for f in formes for p in f[1]]
    if not pts:
        return []
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    k = min((W - 2 * marge) / max(x1 - x0, 1e-6), (Ht - 2 * marge) / max(y1 - y0, 1e-6))
    P = lambda p: (W / 2.0 + k * (p[0] - (x0 + x1) / 2.0), Ht / 2.0 - k * (p[1] - (y0 + y1) / 2.0))
    out = [(g, [P(p) for p in q], style, partie) for g, q, style, partie in formes]
    for nom, lettre, a, b, dx, dy in cotes:
        (ax, ay), (bx, by) = P(a), P(b)
        l = math.hypot(ax - bx, ay - by)
        if l < 0.5:
            continue
        # une cote courte cacherait sa ligne sous la lettre : la lettre passe à côté
        dec = 0 if l > 34 else (-15 if (dx or dy) < 0 else 15)
        out.append(("c", nom, lettre, ax + dx, ay + dy, bx + dx, by + dy, dec))
    return out


def onglets(spec, groupes=None):
    """Les onglets de la fiche, tels quels ; groupes : {titre: [(sous-titre, noms)]}."""
    out = []
    for titre, ps in ([("Dimensions", spec["general"])] if spec.get("general") else []) + list(spec["tabs"]):
        out.append((titre, H.icone_de(titre), (groupes or {}).get(titre) or [("", [p.name for p in ps])]))
    return out


def _bloc(v, noms):
    return [n for n in noms if str(v.get(n) or "").startswith(("bloc:", "sel:", "selection:"))]


# ----------------------------------------------------------------------------
# Mur-rideau : la trame du mur, en élévation dépliée ; finitions : coupe d'un montant
# ----------------------------------------------------------------------------
def mur_rideau(spec, apercu):
    trame, plane = getattr(apercu, "trame", None), getattr(apercu, "plane", False)

    def elevation(v, W, Ht):
        if trame is None:
            return []
        G = trame(v)
        V = G.get("vue") or (lambda g, p: p)
        P = lambda p: V(G, p)
        cadre = [P(p) for p in G["cadre"]]
        formes = [("f", cadre, "emprise", None)]
        cellules = [(i, j, [P(p) for p in c]) for i, j, c in G["cellules"]]
        dense = max(G["ni"], G["nj"]) > 120     # plus serré, tout serait noir : la première maille cotée suffit
        for i, j, c in [] if dense else cellules:
            t = MT.type_de(v, i, j)
            formes.append(("f", c, ("verre", "dessus", "bois")[t], (None, "panneau_b_src", "panneau_c_src")[t]))
        for e in [] if dense else G["montants"] + G["traverses"]:
            formes.append(("l", [P(e[0]), P(e[1])], "fil", None))
        cotes = []
        if cellules:
            bas, gauche = min(p[1] for p in cadre), min(p[0] for p in cadre)
            haut = max(p[1] for p in cadre)
            boite = lambda c: (min(p[0] for p in c), max(p[0] for p in c), min(p[1] for p in c), max(p[1] for p in c))
            # au bas et à gauche du mur ; avec un rythme ou un décalage, la maille la plus proche de la moyenne, qui est la taille demandée
            rang, file_ = [boite(c) for _i, _j, c in cellules], []
            rang, file_ = [b for b in rang if b[2] < bas + G["marge"] + 1e-6 * (haut - bas) + 1e-9], [b for b in rang if b[0] < gauche + G["marge"] + 1e-6 * (haut - bas) + 1e-9]
            choisir = lambda l, a, b, r: min(l, key=lambda q: (abs(q[b] - q[a] - sum(z[b] - z[a] for z in l) / len(l)) if v.get(r) or v.get("decalage_u") or v.get("decalage_v") else 0.0, q[a]))
            couche = bool(v.get("permuter"))
            h, w = ("largeurs", "hauteurs") if couche else ("hauteurs", "largeurs")
            lettre = {"largeurs": "A", "hauteurs": "B"}
            if rang:
                b = choisir(rang, 0, 1, "rythme_v" if couche else "rythme_u")
                cotes.append((w, lettre[w], (b[0], bas), (b[1], bas), 0, 11))
            if file_:
                b = choisir(file_, 2, 3, "rythme_u" if couche else "rythme_v")
                cotes.append((h, lettre[h], (gauche, b[2]), (gauche, b[3]), -14, 0))
            if G["marge"] > 0:
                cotes.append(("marge", "C", (gauche, haut), (gauche + G["marge"], haut), 0, -10))
            for n, l in (("decalage_u", "G"), ("decalage_v", "H")):
                if n in (G.get("cotes") or {}):
                    cotes.append((n, l, P(G["cotes"][n][0]), P(G["cotes"][n][1]), 0, 0))
        return cadrer(formes, cotes, W, Ht)

    def coupe(v, W, Ht):
        l, p, e = _f(v, "largeur", 0.06), _f(v, "profondeur", 0.15), _f(v, "epaisseur", 0.028)
        c = max(l, p)
        formes = [("f", rect(-l / 2 - c, -e / 2, -l / 2, e / 2), "verre", "epaisseur"),
                  ("f", rect(l / 2, -e / 2, l / 2 + c, e / 2), "verre", "epaisseur"),
                  ("f", rect(-l / 2, -p / 2, l / 2, p / 2), "metal", "largeur")]
        return cadrer(formes, [("largeur", "D", (-l / 2, -p / 2), (l / 2, -p / 2), 0, 12),
                               ("profondeur", "E", (l / 2, -p / 2), (l / 2, p / 2), 14, 0),
                               ("epaisseur", "F", (-l / 2 - c, -e / 2), (-l / 2 - c, e / 2), -10, 0)], W, Ht)

    def sans_effet(v):
        s = set([] if v.get("porte") else ["porteTravee"])
        s.update([] if v.get("fenetre") else ["fenetreRang"])
        for c in "uv":
            rythme = v.get("rythme_" + c) or MT.REGULIER
            s.update([] if rythme == MT.PROPORTIONS else ["proportions_" + c])
            s.update([] if rythme in (MT.ALTERNE, MT.PROGRESSIF, MT.ALEATOIRE) else ["mini_" + c, "maxi_" + c])
            s.update([] if rythme in (MT.ALTERNE, MT.PROGRESSIF, MT.ALEATOIRE) else ["plancher_" + c])
            s.update([] if rythme == MT.ALEATOIRE else ["tirage_" + c, "autre_tirage_" + c])
        G = trame(v) if trame is not None else None
        for c, seul in (("u", G and G["nj"] < 2), ("v", G and G["ni"] < 2)):      # un seul rang : rien à décaler d'un rang à l'autre
            s.update(["decalage_" + c, "decalage_%s_libre" % c] if seul else [])
            s.update([] if _f(v, "decalage_" + c) == MT.LIBRE else ["decalage_%s_libre" % c])
        s.update([] if G and (G["nj"] < 2 or G["ni"] < 2) else ["aide_decalage"])
        types = MT.types(v)
        src = [v.get(n) or "" for n in ("panneau_src", "panneau_b_src", "panneau_c_src")]
        src = set(src[i] or src[0] for i in types)              # B et C vides : comme A
        s.update([] if "plein" in src else ["epaisseur_plein", "retrait_plein"])
        s.update(["epaisseur"] if src <= set(["plein", "aucun"]) and not v.get("porte") and not v.get("fenetre") else [])
        s.update(["joint"] if v.get("montant_src") != "aucun" and v.get("traverse_src") != "aucun" else [])
        s.update([] if v.get("alternance") else ["alternance_suite"])
        s.update(n for i, n in ((1, "panneau_b_src"), (2, "panneau_c_src")) if i not in types)
        s.update(["mode", "forme", "ecart", "analyse", "trame"] if plane else [])
        s.update(n for i, n in ((1, "matiere_panneau_b"), (2, "matiere_panneau_c")) if i not in types)
        for q in ("cadres", "panneau", "panneau_b", "panneau_c"):
            s.update([] if v.get("matiere_" + q) == FI.LIBRE and "matiere_" + q not in s else ["couleur_" + q])
        s.update(["ecart", "analyse"] if v.get("forme") == 2 else [])
        roles = [n for n in _bloc(v, ("panneau_src", "montant_src", "traverse_src", "panneau_b_src", "panneau_c_src")) if n not in s]
        s.update([] if roles else ["aide_bloc", "schema_bloc"])
        s.update([] if [r for r in roles if r.startswith("panneau")] else ["ajustement"])
        s.update([] if [r for r in roles if not r.startswith("panneau")] else ["aide_bloc_long"])
        for r in ("panneau", "montant", "traverse"):
            if v.get(r + "_src"):
                s.add(r + "_gdl")
        return s
    return {"onglets": onglets(spec, {"Trame": [("", ["permuter", "largeurs", "hauteurs", "marge"]),
                                                ("Rythme", [n + c for c in "uv" for n in ("rythme_", "proportions_", "mini_", "maxi_", "plancher_", "tirage_", "autre_tirage_")]),
                                                ("Décalage", ["decalage_u", "decalage_u_libre", "decalage_v", "decalage_v_libre", "aide_decalage"]),
                                                ("Alternance des panneaux", ["alternance", "alternance_suite", "panneau_b_src", "panneau_c_src"]),
                                                ("Surface courbe", ["mode", "forme", "trame"]),
                                                ("", ["constat", "constat_allege", "inverser"])],
                                      "Finitions": [("Montants, traverses et bords", ["matiere_cadres", "couleur_cadres", "largeur", "profondeur"]),
                                                    ("Vitrages et panneaux", ["matiere_panneau", "couleur_panneau", "matiere_panneau_b", "couleur_panneau_b",
                                                                              "matiere_panneau_c", "couleur_panneau_c", "epaisseur", "epaisseur_plein", "retrait_plein", "joint"])]}),
            "images_dans": dict([("matiere_cadres", FI.pastilles(FI.CADRES))] + [("matiere_panneau" + s, FI.pastilles(FI.PANNEAUX)) for s in ("", "_b", "_c")]),
            "courts": dict([("mode", "Cadres"), ("forme", "Panneaux"), ("rythme_u", "Largeurs"), ("rythme_v", "Hauteurs"),
                            ("decalage_u", "Un rang sur deux, en u"), ("decalage_v", "Une travée sur deux, en v"), ("decalage_u_libre", "Fraction de travée"),
                            ("decalage_v_libre", "Fraction de rang"), ("alternance", "Types"), ("matiere_cadres", "Matière"), ("couleur_cadres", "Couleur de la laque"),
                            ("matiere_panneau", "Matière (panneau A)"), ("matiere_panneau_b", "Matière (panneau B)"), ("matiere_panneau_c", "Matière (panneau C)"),
                            ("couleur_panneau", "Couleur de la laque"), ("couleur_panneau_b", "Couleur de la laque"), ("couleur_panneau_c", "Couleur de la laque"), ("alternance_suite", "Suite (A, B ; A, A, B ; A, B, C)"),
                            ("epaisseur_plein", "Épaisseur, panneau plein"), ("retrait_plein", "Retrait, panneau plein"), ("joint", "Joint creux")]
                           + [(n + c, l) for c in "uv" for n, l in (("proportions_", "Proportions, ex. 1, 2, 1"), ("mini_", "La plus petite (% de la moyenne)"),
                                                                    ("maxi_", "La plus grande (% de la moyenne)"), ("plancher_", "Jamais moins de"), ("tirage_", "Tirage n°"), ("autre_tirage_", ""))]),
            "lettres": {"largeurs": "A", "hauteurs": "B", "marge": "C", "largeur": "D", "profondeur": "E", "epaisseur": "F", "decalage_u": "G", "decalage_v": "H"},
            "schemas": {"Trame": elevation, "Finitions": coupe}, "haut": HAUT, "sans_effet": sans_effet,
            "volume": dict([("largeurs", ("montant",)), ("hauteurs", ("traverse",)), ("bord", ("bord",)), ("marge", ("bord",))]
                           + [(r + s, (r,)) for r in ("montant", "traverse") for s in ("_src", "_gdl")])}


# ----------------------------------------------------------------------------
# Banquette : la coupe
# ----------------------------------------------------------------------------
def moulure(spec, M):
    """Pas de schéma : une échelle et des choix, le profil se voit en volume. Seulement ce qui n'a pas d'effet."""
    def sans_effet(v):
        aucun = v.get("motif") == ""
        repete, clos = v.get("forme") == M.ELEMENT and not aucun, bool((v.get("trace") or {}).get("ferme"))
        s = set() if repete else set(["pas", "ajustement"])
        s.update(["motif_debut", "motif_fin"] if clos else [])
        s.update(["retours"] if clos or repete or aucun or v.get("motif_debut") or v.get("motif_fin") else [])
        return s
    return {"sans_effet": sans_effet}


# réglage -> pièces de l'aperçu (noms de banquette_plan) ; les couleurs n'y sont pas : le bleu cacherait la teinte qu'on choisit
_SIEGE, _DOS = ("coussin", "passepoil_assise"), ("dossier", "passepoil_dossier")
VOLUME_BANQUETTE = {
    "hauteur_assise": _SIEGE, "profondeur_assise": _SIEGE, "epaisseur_coussin": _SIEGE, "motif_assise": _SIEGE,
    "hauteur_dossier": _DOS, "epaisseur_dossier": _DOS, "inclinaison": _DOS, "motif_dossier": _DOS, "relief": _DOS,
    "appui": ("socle", "pieds"), "hauteur_socle": ("socle", "pieds"), "retrait_socle": ("socle", "pieds"), "pieds_entraxe": ("pieds",),
    "boutons": ("boutons",), "passepoil": ("passepoil_assise", "passepoil_dossier"), "coussins_poses": ("coussins_poses",),
    "coussins_entraxe": ("coussins_poses",), "coussins_taille": ("coussins_poses",), "joue_epaisseur": ("joue",),
    "accoudoir_largeur": ("accoudoir",), "accoudoir_hauteur": ("accoudoir",)}


def banquette(spec, B):
    def coupe(v, W, Ht):
        par = dict((p.name, _f(v, p.name)) for _t, ps in spec["tabs"] for p in ps if p.kind in ("length", "real"))
        if v.get("appui") == "socle":
            par["retrait_socle"] = 0.0
        o = {"motif_dossier": "lisse", "motif_assise": "lisse", "nd": 1, "rangs": [1.0], "appui": v.get("appui"), "passepoil": False}
        q, c = B.profil(par, 0.0, 1.0, o)
        formes = [("l", [(-0.03, 0.0), (c["D"] + 0.12, 0.0)], "sol", None), ("l", [(0.0, 0.0), (0.0, c["hd"] + 0.08)], "sol", None)]
        for n, style, partie in (("socle", "bois", "hauteur_socle"), ("caisse", "bois", None), ("coussin", "el2", "epaisseur_coussin"),
                                 ("dossier", "el2", "epaisseur_dossier")):
            if n in q:
                formes.append(("f", q[n], style, partie))
        if v.get("appui") == "pieds" and c["hs"] > 0.005:
            for x in (0.06, c["D"] - c["rs"] - 0.05):
                formes.append(("f", rect(x - 0.02, 0.0, x + 0.02, c["hs"]), "bois", "hauteur_socle"))
        D = c["D"]
        cotes = [("hauteur_assise", "A", (D, 0.0), (D, c["ha"]), 54, 0),
                 ("profondeur_assise", "B", (c["xb"], c["ha"]), (D, c["ha"]), 0, -14),
                 ("hauteur_dossier", "C", (0.0, 0.0), (0.0, c["hd"]), -22, 0),
                 ("epaisseur_dossier", "D", (0.0, c["hd"]), (c["ed"], c["hd"]), 0, -10),
                 ("epaisseur_coussin", "E", (D, c["zb"]), (D, c["ha"]), 14, 0),
                 ("hauteur_socle", "F", (D, 0.0), (D, c["hs"]), 14, 0)]
        if v.get("appui") != "socle" and abs(c["rs"]) > 1e-6:
            cotes.append(("retrait_socle", "G", (D - c["rs"], 0.0), (D, 0.0), 0, 10))
        return cadrer(formes, cotes, W, Ht)

    def sans_effet(v):
        s, bouts = set(), (v.get("debut"), v.get("fin"))
        bloc = v.get("motif") == "bloc"
        s.update([] if bloc else ["pas_bloc", "ajustement", "bloc_courant"])
        s.update(["largeur_motif", "motif_dossier", "motif_assise"] if bloc else [])
        s.update([] if v.get("angle") == "bloc" else ["bloc_angle"])
        s.update(["bloc_" + n for n in ("debut", "fin") if v.get(n) != "bloc"])
        if not (bloc or v.get("angle") == "bloc" or "bloc" in bouts):
            s.update(("pose_bloc", "convention"))
        for n, mode in (("rayon", "arrondi"), ("biseau_largeur", "biseau"), ("retrait_dossier", "dossier")):
            if v.get("angle") != mode:
                s.add(n)
        for n, bout in (("joue_epaisseur", "joue"), ("accoudoir_largeur", "accoudoir"), ("accoudoir_hauteur", "accoudoir"),
                        ("sifflet_longueur", "sifflet")):
            if bout not in bouts:
                s.add(n)
        s.update([] if v.get("appui") == "pieds" else ["pieds_entraxe"])
        s.update(["retrait_socle"] if v.get("appui") == "socle" else [])
        s.update([] if v.get("coussins_decoupe") == "reguliers" else ["coussin_longueur", "coussin_joint"])
        s.update([] if v.get("motif_dossier") == "capitonne" else ["boutons"])
        s.update([] if v.get("coussins_poses") else ["coussins_entraxe", "coussins_taille", "couleur_coussins"])
        return s

    def controle(v):
        t = v.get("verif") or ""
        mauvais = t.startswith("IMPOSSIBLE")
        reserve = " ; " in t
        return {"etat": H.IMPOSSIBLE if mauvais else H.NEUTRE if not t or reserve else H.OK, "jauges": [], "points": [], "texte": t.replace("IMPOSSIBLE : ", ""),
                "titre": "Banquette impossible" if mauvais else "À vérifier" if reserve else "Banquette"}
    groupes = {"Banquette": [("Motif", ["motif", "largeur_motif", "pas_bloc", "ajustement", "pose_bloc"]),
                             ("Angles", ["angle", "rayon", "biseau_largeur", "retrait_dossier"]),
                             ("Bouts", ["debut", "fin", "joue_epaisseur", "accoudoir_largeur", "accoudoir_hauteur", "sifflet_longueur"]),
                             ("", ["inverser"])],
               "Garnissage": [("", ["motif_dossier", "motif_assise", "relief", "boutons", "passepoil", "caisse_tissu"]),
                              ("Coussins", ["coussins_decoupe", "coussin_longueur", "coussin_joint", "coussins_poses",
                                            "coussins_entraxe", "coussins_taille"]),
                              ("Couleurs", ["couleur_tissu", "couleur_structure", "couleur_passepoil", "couleur_coussins"])]}
    o = onglets(spec, groupes)
    o.sort(key=lambda t: ["Forme", "Garnissage", "Banquette", "Blocs du dessin"].index(t[0]))      # la coupe d'abord
    o = [("Plan" if t == "Banquette" else t, "trace" if t == "Banquette" else ic, g) for t, ic, g in o]
    return {"onglets": o, "caches": ("verif",), "haut": 200, "sans_effet": sans_effet, "controle": controle,
            "vides": {"Blocs du dessin": "Aucun bloc demandé. Dans l'onglet Plan, choisir « Bloc du dessin… » pour le motif, un angle ou un bout."},
            "courts": {"motif": "Motif courant", "angle": "Forme", "debut": "Début", "fin": "Fin", "largeur_motif": "Longueur du motif",
                       "pas_bloc": "Longueur du bloc (0 : la sienne)", "rayon": "Rayon", "biseau_largeur": "Largeur du pan coupé",
                       "retrait_dossier": "Distance à l'angle", "hauteur_dossier": "Hauteur du dossier", "inclinaison": "Inclinaison (degrés)",
                       "epaisseur_dossier": "Épaisseur du dossier", "epaisseur_coussin": "Épaisseur du coussin",
                       "retrait_socle": "Retrait du socle", "relief": "Relief", "passepoil": "Passepoil"},
            "lettres": {"hauteur_assise": "A", "profondeur_assise": "B", "hauteur_dossier": "C", "epaisseur_dossier": "D",
                        "epaisseur_coussin": "E", "hauteur_socle": "F", "retrait_socle": "G"},
            "schemas": {"Forme": coupe}, "volume": VOLUME_BANQUETTE}


# ----------------------------------------------------------------------------
# Pieds : un pied de face, puis le plan
# ----------------------------------------------------------------------------
def pieds(spec, G):
    PL = G.PL

    def lus(v):
        m, vals = G.lire(v)
        return m, PL.CATALOGUE[m], PL.valeurs(m, **vals)

    def face(v, W, Ht):
        m, info, d = lus(v)
        H, a, b = d["hauteur"], d.get("haut", 0.04), d.get("bas", 0.03)     # H : du sol au dessus ; h : les pieds seuls
        pv = G.lire_plateau(v)
        ep = PL.epaisseur_utile(H, pv["plateau_epaisseur"]) if pv else 0.0
        h = H - ep
        t = max(0.02, 0.06 * H)
        genre = info["genre"]
        L = 1.6 * H + 2 * max(a, b)
        x = -L / 2 + 0.25 * h + a if genre == "ponctuel" else 0.0
        formes, cotes = [("l", [(-0.62 * L, 0.0), (0.62 * L, 0.0)], "sol", None)], []
        if genre == "contour":
            r = d.get("retrait", 0.0)
            formes += [("f", rect(-L / 2 + r, 0, L / 2 - r, h), "bois", "pied_hauteur")]
        elif genre == "lineaire":
            e = b
            if m == "croix":
                formes += [("l", [(-L / 3, 0), (L / 3, h)], "metal", "pied_bas"), ("l", [(L / 3, 0), (-L / 3, h)], "metal", "pied_bas")]
            else:
                formes += [("f", rect(-L / 3, 0, L / 3, h), "metal", "pied_bas"), ("f", rect(-L / 3 + e, e, L / 3 - e, h - e), "emprise", None)]
                cotes.append(("pied_bas", "C", (L / 3 - e, h / 2), (L / 3, h / 2), 0, 0))
        else:
            dx = -h * math.tan(math.radians(d.get("inclinaison", 0.0)))
            for x_, s in ([(x, 1), (-x, -1)] if genre == "ponctuel" else [(0.0, 1)]):
                tete, sol = (x_, h), (x_ + s * dx, 0.0)
                formes.append(("f", [(sol[0] - b / 2, 0), (sol[0] + b / 2, 0), (tete[0] + a / 2, h), (tete[0] - a / 2, h)], "bois", "pied_hauteur"))
                sab = min(d.get("sabot", 0.0), h)
                if sab > 0:
                    u = sab / h
                    m0, l0 = sol[0] + (tete[0] - sol[0]) * u, b + (a - b) * u
                    formes.append(("f", [(sol[0] - b / 2, 0), (sol[0] + b / 2, 0), (m0 + l0 / 2, sab), (m0 - l0 / 2, sab)], "metal", "pied_sabot"))
            cotes += [("pied_bas", "C", (x + dx - b / 2, 0.0), (x + dx + b / 2, 0.0), 0, 12)]
            if d.get("sabot", 0.0) > 0:
                cotes.append(("pied_sabot", "D", (-L / 2, 0.0), (-L / 2, d["sabot"]), -4, 0))
            ch = _f(v, "pied_cadre_hauteur")
            if genre == "ponctuel" and v.get("pied_cadre") == "ceinture" and ch > 0:
                formes.append(("f", rect(x, h - ch, -x, h), "bois", "pied_cadre_hauteur"))
                cotes.append(("pied_cadre_hauteur", "E", (0.0, h - ch), (0.0, h), 0, 0))
            cotes += [("pied_haut", "B", (x - a / 2, H if ep else h + t), (x + a / 2, H if ep else h + t), 0, -10)]
        if ep:
            db = pv["plateau_debord"]
            formes.append(("f", rect(-L / 2 - db, h, L / 2 + db, H), "dessus", "pied_plateau_epaisseur"))
            cotes.append(("pied_plateau_epaisseur", "F", (-L / 2 - db, h), (-L / 2 - db, H), -14, 0))
        else:
            formes.append(("f", rect(-L / 2, h, L / 2, h + t), "dessus", None))
        cotes.insert(0, ("pied_hauteur", "A", (L / 2, 0.0), (L / 2, H), 20, 0))
        return cadrer(formes, cotes, W, Ht)

    def section(pv, e, large):
        """Coupe du bord du plateau : polygone (x vers l'extérieur, le chant en x = 0 ; dessus en y = 0)."""
        prof, mes = PL.profil_chant(e, pv["plateau_chant"], pv["plateau_rayon"], pv["plateau_biseau_cote"], pv["plateau_biseau"],
                                    pv["plateau_biseau_angle"], large * 0.8)
        return [(-large, 0.0)] + [(-d_, z_) for d_, z_ in prof] + [(-large, -e)], mes

    def coupe(v, W, Ht):
        m, info, d = lus(v)
        pv = G.lire_plateau(v)
        e = PL.epaisseur_utile(d["hauteur"], pv["plateau_epaisseur"]) if pv else 0.0
        r, a = d.get("retrait", 0.0), d.get("haut", 0.04)
        if e <= 0:           # pas de plateau : le bord du contour et le haut d'un pied, seuls
            return cadrer([("l", [(-0.12, 0.0), (0.0, 0.0)], "sol", None), ("f", rect(-r - a, -0.07, -r, 0.0), "bois", None)], [], W, Ht)
        db = pv["plateau_debord"]
        large = max(4.0 * e, db + 2.5 * e)
        poly, _mes = section(pv, e, large)
        xp = max(-large, -db - r - (0.0 if info.get("aligne") else a / 2.0) - a)       # face du pied côté intérieur
        formes = [("f", poly, "dessus", "pied_plateau_epaisseur"),
                  ("f", rect(xp, -e - 2.2 * e, min(xp + a, -db), -e), "bois", None),
                  ("l", [(-db, 0.35 * e), (-db, -e - 0.9 * e)], "sol", None)]
        cotes = [("pied_plateau_epaisseur", "F", (-large, -e), (-large, 0.0), -14, 0)]
        if db > 1e-6:
            cotes.append(("pied_plateau_debord", "H", (-db, -e), (0.0, -e), 0, 26))
        return cadrer(formes, cotes, W, Ht)

    def dessin_chant(chant):
        """Vignette d'un profil de chant : sa coupe, dans une case de 66 sur 46."""
        e = 0.03
        poly, _mes = section(PL.valeurs_plateau({"plateau_chant": chant, "plateau_rayon": 0.015 if chant == "arrondi" else 0.022,
                                                 "plateau_biseau": 0.008 if chant == "aminci" else 0.010,
                                                 "plateau_biseau_cote": "dessus"}), e, 0.062)
        q = 22.0 / e
        return [("f", [(58.0 + x_ * q, 12.0 - y_ * q) for x_, y_ in poly], "dessus", None)]

    def plan(v, W, Ht):
        m, info, d = lus(v)
        if not v.get("contour"):
            return []
        c = PL.contour(v["contour"])
        bord = [tuple(p[:2]) for p in c.pts]
        pose = PL.repartir(c, m, d.get("retrait"), d.get("portee"), v.get("pied_intermediaires") or "auto", v.get("pied_nombre"))
        a = max(d.get("haut", 0.04), 0.02)
        elements = []
        for p in pose:
            x, y = p["p"]
            if info["genre"] == "contour":
                continue
            lg = p.get("longueur") or a
            elements.append((GP.E.rectangle(x, y, a, lg, math.degrees(p["angle"])), 0) if p.get("longueur") or info.get("aligne") else
                            (GP.cercle(x, y, a / 2.0), 0))
        cotes = GP.cote_bord("pied_retrait", "G", [bord], [q for e, _i in elements for q in e] if info.get("aligne") else
                             [p["p"] for p in pose], d.get("retrait", 0.0)) if info["genre"] != "lineaire" else []
        return GP.dessiner({"bords": [bord], "elements": elements, "cotes": cotes}, W, Ht)

    def assises(v, W, Ht):
        """Plan de la table et de ses sièges : le bord du plateau, les pieds, chaque siège à sa place."""
        import assises_plan as AP
        if not v.get("contour"):
            return []
        try:
            pa = G.plan_assises(v)
        except Exception:
            pa = None
        if pa is None:           # pas de siège : le plateau seul
            c = PL.contour(v["contour"])
            return GP.dessiner({"bords": [[tuple(p[:2]) for p in c.pts]], "elements": [], "cotes": []}, W, Ht)
        bord = [tuple(p[:2]) for p in pa["bord"]]
        elements = [(GP.cercle(x, y, r_, 10), 0) for x, y, r_ in pa["pieds"]]
        elements += [(AP.emprise(pl, pa["largeur"], pa["profondeur"]), 2 if pl["tire"] else 1) for pl in pa["places"]]
        cotes = []
        if pa["places"]:
            pl = pa["places"][0]
            cotes += GP.cote("pied_assise_recul", "J", pl["bord"], pl["p"])
        if pa["mode"] == "cotes" and (v.get("pied_assise_mode") or "auto") == "main":
            n = len(bord)
            for i in range(min(n, G.NB_COTES)):          # le numéro de chaque côté, sur le côté
                a_, b_ = bord[i], bord[(i + 1) % n]
                cotes += GP.cote("pied_assise_cote%d" % (i + 1), str(i + 1), (a_[0] * 0.7 + b_[0] * 0.3, a_[1] * 0.7 + b_[1] * 0.3),
                                 (a_[0] * 0.3 + b_[0] * 0.7, a_[1] * 0.3 + b_[1] * 0.7))
        elif pa["places"] and (v.get("pied_assise_mode") or "auto") != "main":
            # la place réservée à un siège : sa largeur, centrée sur lui, le long du bord
            pl = pa["places"][-1]
            d_ = float(v.get("pied_assise_place") or 0.60) / 2.0
            tx, ty = -pl["avant"][1], pl["avant"][0]
            cotes += GP.cote("pied_assise_place", "I", (pl["bord"][0] - tx * d_, pl["bord"][1] - ty * d_),
                             (pl["bord"][0] + tx * d_, pl["bord"][1] + ty * d_))
        return GP.dessiner({"bords": [bord], "elements": elements, "cotes": cotes}, W, Ht)

    def sans_effet_assises(v):
        import assises_plan as AP
        tous = [p_.name for p_ in G.parametres_assises() if p_.name != "pied_assise"]
        if not (v.get("pied_assise") or ""):
            return set(tous)
        s_ = set()
        cotes_ = ["pied_assise_cote%d" % (i + 1) for i in range(G.NB_COTES)]
        main = (v.get("pied_assise_mode") or "auto") == "main"
        c = PL.contour(v["contour"]) if v.get("contour") else None
        if c is not None and AP.a_angles(c):
            s_.update(("pied_assise_nombre", "pied_assise_depart"))
            s_.update(cotes_ if not main else cotes_[c.n:])
            if main or not AP.bouts(c):
                s_.add("pied_assise_bouts")
        else:
            s_.update(cotes_ + ["pied_assise_bouts", "pied_assise_place" if main else "pied_assise_nombre"])
        if not v.get("pied_assise_alterne"):
            s_.add("pied_assise_tirage")
        return s_

    def sans_effet(v):
        return sans_effet_pieds(v) | sans_effet_assises(v)

    def sans_effet_pieds(v):
        m, info, d = lus(v)
        genre = info["genre"]
        s = set("pied_" + n for n in PL.GEOMETRIQUES + ("retrait", "portee") if n not in PL.CATALOGUE[m]["defauts"])
        if genre in ("central", "contour"):
            s.add("pied_intermediaires")
        mode = v.get("pied_intermediaires") or "auto"
        if mode != "auto" or genre in ("central", "contour"):
            s.add("pied_portee")
        if mode != "nombre" or genre in ("central", "contour"):
            s.add("pied_nombre")
        if genre != "ponctuel":
            s.add("pied_cadre")
        if genre != "ponctuel" or v.get("pied_cadre") != "ceinture":
            s.update("pied_" + n for n in ("cadre_hauteur", "cadre_epaisseur", "cadre_retrait", "traverse"))
        pv = G.lire_plateau(v)
        if not pv:
            s.update("pied_" + n for n in PL.ORDRE_PLATEAU if n != "plateau")
            return s
        chant = pv["plateau_chant"]
        if chant not in ("arrondi", "quart"):
            s.add("pied_plateau_rayon")
        if chant != "biseau":
            s.add("pied_plateau_biseau_cote")
        if chant not in ("biseau", "aminci"):
            s.update(("pied_plateau_biseau", "pied_plateau_biseau_angle"))
        if not (v.get("contour") and PL.est_rectangle(v["contour"])):
            s.add("pied_plateau_angles")
        if pv["plateau_matiere"] != "libre":
            s.add("pied_plateau_teinte")
        return s
    cotes_assises = ["pied_assise_cote%d" % (i + 1) for i in range(G.NB_COTES)]
    courts_cotes = dict((n_, u"Côté %d (-1 : automatique, 0 : aucun)" % (i + 1)) for i, n_ in enumerate(cotes_assises))
    lettres_cotes = dict((n_, str(i + 1)) for i, n_ in enumerate(cotes_assises))
    return {"onglets": onglets(spec, {"Pieds": [("", ["pied_modele", "pied_hauteur", "pied_haut", "pied_bas", "pied_inclinaison", "pied_sabot",
                                                     "pied_bagues"]),
                                                ("Ceinture", ["pied_cadre", "pied_cadre_hauteur", "pied_cadre_epaisseur",
                                                              "pied_cadre_retrait", "pied_traverse"])],
                                      "Plateau": [("", ["pied_plateau", "pied_plateau_epaisseur", "pied_plateau_debord", "pied_plateau_angles"]),
                                                  ("Chant", ["pied_plateau_chant", "pied_plateau_rayon", "pied_plateau_biseau_cote",
                                                             "pied_plateau_biseau", "pied_plateau_biseau_angle"]),
                                                  ("Matière", ["pied_plateau_matiere", "pied_plateau_teinte"])],
                                      "Assises": [("", ["pied_assise"]),
                                                  ("Répartition", ["pied_assise_mode", "pied_assise_place", "pied_assise_bouts", "pied_assise_nombre"] +
                                                   ["pied_assise_cote%d" % (i + 1) for i in range(G.NB_COTES)] + ["pied_assise_depart"]),
                                                  ("Recul", ["pied_assise_recul", "pied_assise_alterne", "pied_assise_tirage"])]}),
            "images_dans": {"pied_plateau_chant": [(c_, lab, None, dessin_chant(c_)) for c_, lab in PL.CHANTS]},
            "courts": dict(courts_cotes, **{"pied_portee": "Portée maximale", "pied_nombre": "Nombre par grand côté", "pied_cadre_hauteur": "Hauteur",
                       "pied_cadre_epaisseur": "Épaisseur", "pied_cadre_retrait": "Retrait depuis le bord", "pied_hauteur": "Hauteur totale",
                       "pied_plateau_epaisseur": "Épaisseur", "pied_plateau_debord": "Débord", "pied_plateau_angles": "Rayon des angles, en plan",
                       "pied_plateau_chant": "Profil", "pied_plateau_rayon": "Rayon de l'arrondi", "pied_plateau_biseau": "Taille du biseau",
                       "pied_plateau_biseau_angle": "Angle du biseau (°)", "pied_plateau_matiere": "Matière", "pied_plateau_teinte": "Teinte",
                       "pied_assise_mode": "Nombre", "pied_assise_place": "Largeur d'une place", "pied_assise_bouts": "Sièges en bout de table",
                       "pied_assise_nombre": "Nombre de sièges (0 : automatique)", "pied_assise_recul": "Recul depuis le bord (négatif : sous le plateau)",
                       "pied_assise_alterne": "Un siège sur deux tiré", "pied_assise_tirage": "Recul d'un siège tiré",
                       "pied_assise_depart": "Position du premier siège (°)"}),
            "lettres": dict(lettres_cotes, **{"pied_hauteur": "A", "pied_haut": "B", "pied_bas": "C", "pied_sabot": "D", "pied_cadre_hauteur": "E",
                                              "pied_retrait": "G", "pied_plateau_epaisseur": "F", "pied_plateau_debord": "H",
                                              "pied_assise_place": "I", "pied_assise_recul": "J"}),
            "vides": {"Répartition": "Un seul pied, au centre : rien à répartir."},
            "parties": {"pied_retrait": "emprise"}, "schemas": {"Pieds": face, "Répartition": plan, "Plateau": coupe, "Assises": assises}, "haut": HAUT, "sans_effet": sans_effet,
            "volume": dict([("pied_" + n, ("bloc", "pied")) for n in PL.GEOMETRIQUES] + [("pied_" + n, ("cadre",)) for n in
                           ("cadre", "cadre_hauteur", "cadre_epaisseur", "cadre_retrait", "traverse")] +
                          [("pied_" + n, ("plateau",)) for n in PL.ORDRE_PLATEAU if n not in ("plateau_matiere", "plateau_teinte")] +
                          [(p_.name, ("assise",)) for p_ in G.parametres_assises()])}


# ----------------------------------------------------------------------------
# Cadre : de face, et son épaisseur de profil
# ----------------------------------------------------------------------------
def cadre(spec, C):
    def face(v, W, Ht):
        g = C.geometrie(v)
        R = lambda r: GP.cercle((r[0] + r[1]) / 2, (r[2] + r[3]) / 2, 0.5, 48) if g["ovale"] else rect(r[0], r[2], r[1], r[3])

        def forme(r):
            if not g["ovale"]:
                return R(r)
            cx, cy = (r[0] + r[1]) / 2, (r[2] + r[3]) / 2
            return [(cx + (x - cx) * (r[1] - r[0]), cy + (y - cy) * (r[3] - r[2])) for x, y in R(r)]
        h, f, fen = g["hors"], g["feuille"], g["fenetre"]
        formes = [("f", forme(h), "bois" if g["w"] else "dessus", "baguette_largeur")]
        if g["w"]:
            formes.append(("f", forme(g["vue"]), "emprise", "pp_largeur"))
        formes.append(("f", forme(fen), "verre", None))
        pr = g["profondeur"]
        x = h[1] + 0.12 * max(h[1] - h[0], h[3] - h[2])
        formes.append(("f", rect(x, h[2], x + pr, h[3]), "bois" if g["w"] else "dessus", "baguette_profondeur"))
        m = f if v.get("cote") == "feuille" else h
        cotes = [("largeur", "A", (m[0], h[2]), (m[1], h[2]), 0, 14), ("hauteur", "B", (h[0], m[2]), (h[0], m[3]), -14, 0)]
        if g["w"]:
            cotes.append(("baguette_largeur", "C", (h[0], h[3]), (h[0] + g["w"], h[3]), 0, -8))
        if not g["sous_verre"]:
            cotes.append(("baguette_profondeur", "D", (x, h[2]), (x + pr, h[2]), 0, 8))
        if g["pp"] > 0:
            z = (h[2] + h[3]) / 2
            cotes.append(("pp_largeur", "E", (fen[1], z), (g["vue"][1], z), 0, 0))
            if g["pp_bas"] > 0:
                cotes.append(("pp_bas", "F", (0.0, g["vue"][2] + g["pp"]), (0.0, fen[2]), 0, 0))
        return cadrer(formes, cotes, W, Ht)

    def sans_effet(v):
        t, s = v.get("type"), set()
        if t in ("toile", "sousverre"):
            s.update(("forme", "profil", "baguette_largeur", "finition", "verre", "cote"))
        if t == "sousverre":
            s.add("baguette_profondeur")
        caisse = t not in ("toile", "sousverre") and v.get("profil") == "caisse"
        if caisse:
            s.update(("forme", "verre", "pp"))
        if t == "toile":
            s.add("pp")
        if "pp" in s or not v.get("pp"):
            s.update(("pp_largeur", "pp_bas", "pp_couleur"))
        if v.get("motif") == C.MIROIR:
            s.add("verre")
        if v.get("motif") in (C.MIROIR, C.IMG.AUCUNE, C.IMG.FICHIER):
            s.add("graine")
        if v.get("motif") != C.IMG.FICHIER:
            s.add("fichier")
        return s
    return {"onglets": onglets(spec), "haut": 200, "sans_effet": sans_effet,
            "schemas": {"Dimensions": face, "Cadre": face, "Passe-partout": face},
            "vides": {"Passe-partout": "Pas de passe-partout avec ce type de cadre."},
            "courts": {"pp_largeur": "Largeur", "pp_bas": "Supplément en bas", "baguette_largeur": "Largeur de la baguette",
                       "baguette_profondeur": "Profondeur"},
            "lettres": {"largeur": "A", "hauteur": "B", "baguette_largeur": "C", "baguette_profondeur": "D", "pp_largeur": "E", "pp_bas": "F"}}


# ----------------------------------------------------------------------------
# Corniche : le profil
# ----------------------------------------------------------------------------
def corniche(spec, CO):
    def profil(v, W, Ht):
        m, x = v.get("corniche_profil"), CO._tracer
        n = int(CO.borner("gradins", v.get("corniche_gradins") or CO.CATALOGUE[m]["defauts"].get("gradins", 3)))
        s, h = _f(v, "corniche_saillie", 0.05), _f(v, "corniche_hauteur", 0.05)
        pts = []
        for seg in x(m, n):
            q = seg[1:]
            if seg[0] == "q" and len(q) == 3:
                q = [tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for a, b, c in zip(*q)) for t in [i / 8.0 for i in range(9)]]
            pts += list(q)
        pts = [(p[0] * s, p[1] * h) for p in pts]
        return cadrer([("f", pts, "pierre", "corniche_hauteur"), ("l", [(0.0, -0.25 * h), (0.0, 1.25 * h)], "sol", None)],
                      [("corniche_hauteur", "A", (s, 0.0), (s, h), 16, 0), ("corniche_saillie", "B", (0.0, 0.0), (s, 0.0), 0, 12)], W, Ht)

    def sans_effet(v):
        return set() if "gradins" in CO.CATALOGUE.get(v.get("corniche_profil"), {"defauts": ()})["defauts"] else set(["corniche_gradins"])
    return {"onglets": onglets(spec), "lettres": {"corniche_hauteur": "A", "corniche_saillie": "B"}, "schemas": {"Profil": profil},
            "sans_effet": sans_effet}


# ----------------------------------------------------------------------------
# Cuisine : la coupe (le plan du linéaire est déjà un réglage de la fenêtre)
# ----------------------------------------------------------------------------
def cuisine(spec):
    def coupe(v, W, Ht):
        h, ep, deb, pr = _f(v, "hauteur_bas", 0.9), _f(v, "epaisseur", 0.04), _f(v, "debord", 0.02), _f(v, "profondeur", 0.6)
        ec, hc = _f(v, "ecart_hauts", 0.6), _f(v, "hauteur_credence") or _f(v, "ecart_hauts", 0.6)
        top = h + ep
        formes = [("l", [(-0.05, 0.0), (pr + 0.5, 0.0)], "sol", None), ("l", [(0.0, 0.0), (0.0, top + (ec + 0.34 if v.get("hauts", 1) else max(hc, 0.3) + 0.1))], "sol", None),
                  ("f", rect(0.0, 0.1, pr, h), "bois", "hauteur_bas"), ("f", rect(0.0, 0.0, pr - 0.06, 0.1), "bois", None),
                  ("f", rect(0.0, h, pr + deb, top), "pierre", "epaisseur")]
        cotes = [("hauteur_bas", "A", (pr, 0.0), (pr, h), 22, 0), ("profondeur", "B", (0.0, 0.0), (pr, 0.0), 0, 12),
                 ("epaisseur", "C", (pr + deb, h), (pr + deb, top), 10, 0), ("debord", "D", (pr, top), (pr + deb, top), 0, -8)]
        if v.get("hauts", 1):
            formes.append(("f", rect(0.0, top + ec, 0.35, top + ec + 0.3), "bois", None))
            cotes.append(("ecart_hauts", "E", (0.3, top), (0.3, top + ec), 0, 0))
        if v.get("credence", 1):
            formes.append(("f", rect(0.0, top, 0.02, top + hc), "dessus", "hauteur_credence"))
            if _f(v, "hauteur_credence") > 0:
                cotes.append(("hauteur_credence", "F", (0.0, top), (0.0, top + hc), -14, 0))
        return cadrer(formes, cotes, W, Ht)

    def sans_effet(v):
        s = set() if v.get("credence", 1) else set(["hauteur_credence"])
        s.update([] if v.get("hauts", 1) else ["ecart_hauts", "haut", "angle_haut", "hotte"])
        return s
    o = onglets(dict(spec, general=[]))
    o[0] = (o[0][0], o[0][1], [("", ["cote", "hauts"])] + o[0][2])
    return {"onglets": o, "dessus": ("modules",), "hauteur": 450,
            "courts": {"cote": "Côté de la pièce", "hauteur_bas": "Hauteur sous le plan de travail", "profondeur": "Profondeur des meubles bas",
                       "epaisseur": "Épaisseur", "debord": "Débord avant", "ecart_hauts": "Écart sous les meubles hauts"},
            "lettres": {"hauteur_bas": "A", "profondeur": "B", "epaisseur": "C", "debord": "D", "ecart_hauts": "E", "hauteur_credence": "F"},
            "schemas": {"Dimensions": coupe, "Plan de travail": coupe}, "haut": HAUT, "sans_effet": sans_effet}
