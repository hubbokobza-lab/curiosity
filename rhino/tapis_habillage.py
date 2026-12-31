# -*- coding: utf-8 -*-
"""Fenêtre du tapis : plan coté, coupe du poil, compte des faces annoncé avant de poser (docs/generateur-tapis.md). Python pur."""
from __future__ import division, print_function, absolute_import
import math
import gdl_habillage as H
import tapis_motifs as MO
import tapis_plan as PL
import tapis_trame as TR
from outils_habillage import cadrer

COULEURS = tuple("coul_%d" % (i + 1) for i in range(8))
DE_IMAGE = ("fichier", "cadrage", "rotation", "zoom", "decal_x", "decal_y", "repetition", "miroir", "laines", "melange")


def _plan(v, W, Ht):
    P = PL.contour(v.get("forme"), v["largeur"], v["longueur"], v.get("points"))
    b = PL.boite(P)
    formes = [("f", P, "dessus", "largeur")]
    cotes = [("largeur", "A", (b[0], b[1]), (b[2], b[1]), 0, 16), ("longueur", "B", (b[0], b[1]), (b[0], b[3]), -16, 0)]
    L = v.get("frange_longueur") or 0.08
    if v.get("franges") in ("deux", "tous") and v.get("forme") != "courbe":
        n = 24
        a, h = v["largeur"] / 2.0, v["longueur"] / 2.0
        for i in range(n + 1):
            x = -a + 2 * a * i / n
            y = h if v.get("forme") != "ovale" else h * math.sqrt(max(0.0, 1 - (x / a) ** 2))
            for s in (-1, 1):
                formes.append(("l", [(x, s * y), (x, s * (y + L))], "fil", "frange_longueur"))
        cotes.append(("frange_longueur", "C", (b[2], b[3]), (b[2], b[3] + L), 12, 0))
    return cadrer(formes, cotes, W, Ht)


def _motif(v, W, Ht):
    """Le tapis à plat et son motif, avec une maille cotée."""
    m = v.get("modele")
    P = PL.contour(v.get("forme"), v["largeur"], v["longueur"], v.get("points"))
    b = PL.boite(P)
    l, h = b[2] - b[0], b[3] - b[1]
    formes, cotes = [("f", P, "emprise", None)], []
    if m == "filets":
        for d, e, _c in TR.bandes_filets(v):
            x, y = l / 2.0 - d - e / 2.0, h / 2.0 - d - e / 2.0
            if min(x, y) > 0:
                formes.append(("l", [(-x, -y), (x, -y), (x, y), (-x, y), (-x, -y)], "fil", "filet_largeur"))
        g = float(v.get("marge") or 0.0)
        cotes.append(("marge", "I", (-l / 2, -h / 2), (-l / 2 + g, -h / 2), 0, 14))
    elif m in TR.MOTIFS:
        r = dict(v, _metre=v.get("metre") or 1.0)
        F = TR.figures(r, m, l, h)
        for Q, t in F if len(F) < 1500 else []:
            formes.append(("f", Q, ("verre", "dessus", "bois", "emprise")[t], None))
        M = TR.mailles(r, m, l, h)
        if M:
            c = [q for q in M if q[1] == 0][0]
            A, B, C = (c[2], c[3]), (c[4], c[3]), (c[2], c[5])
            if v.get("permuter"):
                A, B, C = [(y, x) for x, y in (A, B, C)]
            u, w = ((-14, 0), (0, 14)) if v.get("permuter") else ((0, 14), (-14, 0))
            cotes.append(("largeurs", "F", A, B) + u)
            if m != "rayures":
                cotes.append(("hauteurs", "G", A, C) + w)
    return cadrer(formes, cotes, W, Ht)


def _coupe(v, W, Ht):
    """Coupe d'un bord, très agrandie."""
    poils = v.get("poil") in ("brins", "boucle")
    e, h = PL.DOSSIER if poils else v["epaisseur"], v["poil_hauteur"] if poils else 0.0
    L = max(0.05, 2.4 * (e + h))
    formes = [("f", [(0, 0), (L, 0), (L, e), (0, e)], "dessus", "epaisseur"), ("l", [(-0.15 * L, 0), (1.05 * L, 0)], "fil", None)]
    cotes = []
    if poils:
        t = math.tan(math.radians(v.get("poil_inclinaison") or 0))
        n = 26
        for i in range(n):
            x = L * (i + 0.5) / n
            if v["poil"] == "boucle":
                r = 0.4 * L / n
                formes.append(("l", [(x - r, e), (x - r, e + 0.7 * h), (x, e + h), (x + r, e + 0.7 * h), (x + r, e)], "fil", "poil_hauteur"))
            else:
                k = 0.86 + 0.14 * math.sin(7.0 * i)
                formes.append(("l", [(x, e), (x + 0.4 * t * h * k, e + 0.55 * h * k), (x + t * h * k, e + h * k)], "fil", "poil_hauteur"))
        cotes.append(("poil_hauteur", "E", (0, e), (0, e + h), -14, 0))
    else:
        cotes.append(("epaisseur", "D", (0, 0), (0, e), -14, 0))
    return cadrer(formes, cotes, W, Ht)


def sans_effet(v):
    s = set()
    im = v.get("modele") == "image"
    n = 0 if im else len(MO.MODELES.get(v.get("modele"), MO.MODELES["uni"])["laines"])
    s.update(COULEURS[n:])
    s.update(TR.sans_effet(v, v.get("modele")))
    if v.get("modele") in TR.MOTIFS:
        s.update(COULEURS[i] for i in range(n) if i not in TR.laines_vues(v, v["modele"]))
        s.update(["nouage"])
    if not im:
        s.update(DE_IMAGE)
    else:
        s.update(("decal_x", "decal_y", "zoom") if v.get("cadrage") == "repeter" else ("repetition", "miroir"))
        if v.get("cadrage") == "etirer":
            s.update(("decal_x", "decal_y", "zoom"))
    if v.get("poil") in ("brins", "boucle"):
        s.add("epaisseur")
        if v.get("poil") == "boucle":
            s.add("poil_largeur")
    else:
        s.update(("poil_hauteur", "poil_densite", "poil_inclinaison", "poil_direction", "poil_desordre", "poil_largeur", "affichage"))
    if v.get("bord") != "galon":
        s.add("galon")
    if v.get("bord") == "coupe":
        s.add("coul_bord")
    if v.get("franges") not in ("deux", "tous"):
        s.update(("frange_type", "frange_longueur", "coul_frange", "frange_desordre"))
    return s


def habiller(spec, T):
    """T : gdl_tapis (calcul, durée, image)."""
    def controle(v):
        r = T.calcul(v)
        c = PL.compte(r)
        points = []
        if v.get("modele") == "image" and T.lire_image(v.get("fichier")) is None:
            points.append({"champ": "fichier", "nature": H.CONSEIL, "texte": u"Choisissez une image : sans elle le tapis est uni.", "source": ""})
        if not c["brins"]:
            return {"etat": H.CONSEIL if points else H.NEUTRE, "titre": u"Tapis léger", "texte": u"Aucun brin : le poil est dans la matière.", "points": points, "jauges": []}
        if c["reduit"]:
            points.append({"champ": "poil_densite", "nature": H.CONSEIL, "source": "",
                           "texte": u"Trop de brins pour cette surface : densité ramenée à %d au dm²." % round(c["densite"] / 100.0)})
        lourd = c["faces"] > PL.LOURD
        return {"etat": H.CONSEIL if lourd or points else H.OK, "titre": u"%s poils, %s faces" % (T.milliers(c["brins"]), T.milliers(c["faces"])),
                "texte": (u"Environ %d s de calcul. " % max(1, round(T.secondes(c["faces"])))) + (u"Environ %d Mo dans le fichier : « Seulement le ras » l'allège, réglages gardés." % round(T.mega(c["faces"])) if lourd else u"L'aperçu n'en montre qu'une partie."),
                "points": points, "jauges": []}

    noms = {}
    for m in (MO.MODELES.get([p for p in spec["general"] if p.name == "modele"][0].default),):
        if m:
            noms = dict((COULEURS[i], l) for i, (l, _c) in enumerate(m["laines"]))
    noms.update({"repetition": u"Largeur d'une image", "melange": u"Teintes intermédiaires", "miroir": u"Une sur deux en miroir", "decal_x": u"Décalage en largeur", "decal_y": u"Décalage en longueur",
                 "ordre": u"Rang dans la pile", "rythme_u": u"Largeurs", "rythme_v": u"Hauteurs", "decalage_u": u"Un rang sur deux, en largeur", "decalage_v": u"Une file sur deux, en longueur",
                 "decalage_u_libre": u"Fraction de maille", "decalage_v_libre": u"Fraction de maille", "alternance": u"Alternance", "alternance_suite": u"Suite (A, B ; A, A, B ; A, B, C)", "figure": u"Taille de la figure (%)",
                 "abrash": u"Bains de teinture (%)"})
    for c in "uv":
        noms.update([(n + c, l) for n, l in (("proportions_", u"Proportions, ex. 1, 2, 1"), ("mini_", u"La plus petite (% de la moyenne)"), ("maxi_", u"La plus grande (% de la moyenne)"),
                                             ("plancher_", u"Jamais moins de"), ("tirage_", u"Tirage n°"), ("autre_tirage_", ""))])
    pr = lambda titre: [p.name for t, ps in spec["tabs"] if t == titre for p in ps]
    des = pr("Dessin")
    return {"onglets": [(u"Dimensions", "cotes", [("", [p.name for p in spec["general"]])]),
                        (u"Motif", "damier", [("", ["permuter", "largeurs", "hauteurs", "marge", "figure", "pente", "filets", "filet_largeur", "filet_ecart"]),
                                              (u"Couleurs", ["alternance", "alternance_suite"]),
                                              ("Rythme", [n + c for c in "uv" for n in ("rythme_", "proportions_", "mini_", "maxi_", "plancher_", "tirage_", "autre_tirage_")]),
                                              (u"Décalage", ["decalage_u", "decalage_u_libre", "decalage_v", "decalage_v_libre", "aide_decalage"])]),
                        (u"Dessin", "image", [("", [n for n in des if n in DE_IMAGE]), (u"Laines", ["harmonie"] + list(COULEURS)), (u"Nouage", ["nouage", "abrash", "patine", "graine"])]),
                        (u"Poil", "plante", [("", pr("Poil"))]),
                        (u"Bord", "contour", [(u"Bord", ["bord", "galon", "coul_bord", "irregularite", "ondulation"]),
                                              (u"Franges", ["franges", "frange_type", "frange_longueur", "coul_frange", "frange_desordre"])]),
                        (u"Superposition", "melange", [("", ["ordre"])])],
            "courts": noms, "lettres": {"largeur": "A", "longueur": "B", "frange_longueur": "C", "epaisseur": "D", "poil_hauteur": "E", "largeurs": "F", "hauteurs": "G", "marge": "I"},
            "schemas": {u"Dimensions": _plan, u"Motif": _motif, u"Bord": _plan, u"Poil": _coupe}, "sans_effet": sans_effet, "controle": controle,
            "vides": {u"Motif": u"Ce modèle a son propre dessin. Un motif réglable se choisit sous « Modèle » : damier, rayures, losanges, chevrons, cercles ou filets."}}


def habiller_ensemble(spec, T, EN):
    """Tapis superposés. T : gdl_tapis ; EN : tapis_ensemble."""
    import gdl_tapis_ensemble as GE
    # le plan : les tapis à leur place, du dessous au dessus, et celui de l'onglet ouvert en couleur

    def plan(v, W, Ht):
        P = EN.placer(v)
        formes, cotes = [], []
        for t in P:
            c, s = math.cos(t["angle"]), math.sin(t["angle"])
            Q = [(t["x"] + c * x - s * y, t["y"] + s * x + c * y) for x, y in PL.contour(t["forme"], t["largeur"], t["longueur"])]
            formes.append(("f", Q, "el%d" % ((t["rang"] - 1) % 5), "tapis%d" % t["rug"]))
        if v.get("disposition") == "patchwork":
            a, b = v["emprise_l"] / 2.0, v["emprise_h"] / 2.0
            formes.append(("l", [(-a, -b), (a, -b), (a, b), (-a, b), (-a, -b)], "fil", None))
            cotes = [("emprise_l", "A", (-a, -b), (a, -b), 0, 16), ("emprise_h", "B", (-a, -b), (-a, b), -16, 0)]
        return cadrer(formes, cotes, W, Ht)

    def rien(v):
        s, n = set(), int(v.get("nombre") or 3)
        pat = v.get("disposition") == "patchwork"
        if not pat:
            s.update(("emprise_l", "emprise_h"))
        for i in range(1, EN.MAXI + 1):
            if i > n:
                s.update("%s_%d" % (c, i) for c in ("modele", "forme", "larg", "long", "dx", "dy", "rot", "rang"))
            elif pat:
                s.update("%s_%d" % (c, i) for c in ("dx", "dy", "rot", "rang"))
        return s

    def controle(v):
        n, P = GE.compte(v), EN.placer(v)
        return {"etat": H.CONSEIL if n > EN.LOURD else H.OK, "titre": u"%d tapis, %s faces de poils au plus" % (len(P), T.milliers(n)), "points": [], "jauges": [],
                "texte": (u"Environ %d s de calcul. " % max(1, round(T.secondes(n)))) + (u"Environ %d Mo dans le fichier : « Tous ras » l'allège." % round(T.mega(n)) if n > EN.LOURD else "")}
    tapis = [(t, [p.name for p in ps]) for t, ps in spec["tabs"]]
    parties = dict(("%s_%d" % (c, i), "tapis%d" % i) for i in range(1, EN.MAXI + 1) for c in ("modele", "forme", "larg", "long", "dx", "dy", "rot", "rang"))
    return {"onglets": [(u"Disposition", "melange", [("", [p.name for p in spec["general"]])])] + [(t, "contour", [("", ns)]) for t, ns in tapis],
            "courts": {"separes": u"Tapis séparés"}, "lettres": {"emprise_l": "A", "emprise_h": "B"}, "parties": parties,
            "schemas": dict([(u"Disposition", plan)] + [(t, plan) for t, _n in tapis]), "sans_effet": rien, "controle": controle,
            "vides": dict((t, u"Ce tapis n'est pas employé : augmentez le nombre.") for t, _n in tapis)}
