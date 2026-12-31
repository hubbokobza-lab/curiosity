# -*- coding: utf-8 -*-
"""Fenêtre du tapis : plan coté, coupe du poil, compte des faces annoncé avant de poser (docs/generateur-tapis.md). Python pur."""
from __future__ import division, print_function, absolute_import
import math
import gdl_habillage as H
import tapis_motifs as MO
import tapis_plan as PL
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
                "texte": (u"Environ %d s de calcul. " % max(1, round(T.secondes(c["faces"])))) + (u"Lourd : Curiosity proposera de n'afficher que le ras." if lourd else u"L'aperçu n'en montre qu'une partie."),
                "points": points, "jauges": []}

    noms = {}
    for m in (MO.MODELES.get([p for p in spec["general"] if p.name == "modele"][0].default),):
        if m:
            noms = dict((COULEURS[i], l) for i, (l, _c) in enumerate(m["laines"]))
    noms.update({"repetition": u"Largeur d'une image", "melange": u"Teintes intermédiaires", "miroir": u"Une sur deux en miroir", "decal_x": u"Décalage en largeur", "decal_y": u"Décalage en longueur",
                 "ordre": u"Rang dans la pile", "abrash": u"Bains de teinture (%)"})
    pr = lambda titre: [p.name for t, ps in spec["tabs"] if t == titre for p in ps]
    des = pr("Dessin")
    return {"onglets": [(u"Dimensions", "cotes", [("", [p.name for p in spec["general"]])]),
                        (u"Dessin", "image", [("", [n for n in des if n in DE_IMAGE]), (u"Laines", ["harmonie"] + list(COULEURS)), (u"Nouage", ["nouage", "abrash", "patine", "graine"])]),
                        (u"Poil", "plante", [("", pr("Poil"))]),
                        (u"Bord", "contour", [(u"Bord", ["bord", "galon", "coul_bord", "irregularite", "ondulation"]),
                                              (u"Franges", ["franges", "frange_type", "frange_longueur", "coul_frange", "frange_desordre"])]),
                        (u"Superposition", "melange", [("", ["ordre"])])],
            "courts": noms, "lettres": {"largeur": "A", "longueur": "B", "frange_longueur": "C", "epaisseur": "D", "poil_hauteur": "E"},
            "schemas": {u"Dimensions": _plan, u"Bord": _plan, u"Poil": _coupe}, "sans_effet": sans_effet, "controle": controle,
            "vides": {}}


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
                "texte": (u"Environ %d s de calcul. " % max(1, round(T.secondes(n)))) + (u"Lourd : Curiosity proposera de tout poser ras." if n > EN.LOURD else "")}
    tapis = [(t, [p.name for p in ps]) for t, ps in spec["tabs"]]
    parties = dict(("%s_%d" % (c, i), "tapis%d" % i) for i in range(1, EN.MAXI + 1) for c in ("modele", "forme", "larg", "long", "dx", "dy", "rot", "rang"))
    return {"onglets": [(u"Disposition", "melange", [("", [p.name for p in spec["general"]])])] + [(t, "contour", [("", ns)]) for t, ns in tapis],
            "courts": {"separes": u"Tapis séparés"}, "lettres": {"emprise_l": "A", "emprise_h": "B"}, "parties": parties,
            "schemas": dict([(u"Disposition", plan)] + [(t, plan) for t, _n in tapis]), "sans_effet": rien, "controle": controle,
            "vides": dict((t, u"Ce tapis n'est pas employé : augmentez le nombre.") for t, _n in tapis)}
