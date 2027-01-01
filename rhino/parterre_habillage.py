# -*- coding: utf-8 -*-
"""Fenêtre du parterre de sièges : plan coté, compteur, règles signalées (docs/generateur-parterre.md). Python pur : le plan
dessiné est celui que l'outil pose (parterre_plan.calculer), pas un second calcul."""
from __future__ import division, print_function, absolute_import
import math
import gdl_habillage as H
import gdl_plan as GP
import parterre_plan as PP

LETTRES = {"recul": "A", "entre_rangs": "B", "entraxe": "C", "centrale": "D", "laterale": "E", "fond": "F", "transversale": "G",
           "pmr_largeur": "H", "pmr_profondeur": "J", "largeur": "K", "profondeur": "L"}


def _rayon(o, d, contours):
    """Distance de o au premier mur dans la direction d, ou None."""
    best = None
    for c in contours:
        for a, b in zip(c, c[1:] + c[:1]):
            ux, uy = b[0] - a[0], b[1] - a[1]
            det = ux * d[1] - uy * d[0]
            if abs(det) < 1e-12:
                continue
            wx, wy = a[0] - o[0], a[1] - o[1]
            t, v = (ux * wy - uy * wx) / det, (d[0] * wy - d[1] * wx) / det
            if t > 1e-6 and -1e-9 <= v <= 1 + 1e-9 and (best is None or t < best):
                best = t
    return best


def _bande(gauche, droite, salle):
    """Morceaux d'une bande (deux bords suivis point à point) dont le milieu est dans la salle."""
    out, cours = [], []
    for a, b in zip(gauche, droite):
        if PP.dedans(salle, (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0):
            cours.append((a, b))
        elif cours:
            out.append(cours)
            cours = []
    out += [cours] if cours else []
    return [[p for p, _q in c] + [q for _p, q in reversed(c)] for c in out if len(c) > 1]


def _pas(a, b, n):
    return [(a[0] + (b[0] - a[0]) * i / float(n), a[1] + (b[1] - a[1]) * i / float(n)) for i in range(n + 1)]


def _places(ligne, n):
    """n + 1 points à écarts réguliers d'une ligne brisée."""
    s = [0.0]
    for a, b in zip(ligne, ligne[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    out, k = [], 0
    for i in range(n + 1):
        d = s[-1] * i / float(n)
        while k < len(s) - 2 and s[k + 1] < d:
            k += 1
        t = (d - s[k]) / ((s[k + 1] - s[k]) or 1.0)
        a, b = ligne[k], ligne[k + 1]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def plan(pl, salle, poteaux):
    """Le plan de gdl_plan.dessiner, tiré du calcul pl ; salle et poteaux : contours, dans le même repère que pl."""
    v, ss, pmr = pl["reglages"], pl["sieges"], pl["pmr"]
    zones = [(z, "centrale") for q in pl["allees"] for z in _bande(_pas(q[0], q[1], 80), _pas(q[3], q[2], 80), salle)]
    for a, b in pl["bandes"]:
        if len(a) > 1 and len(b) > 1:
            zones += [(z, "transversale") for z in _bande(_places(a, 300), _places(b, 300), salle)]
    cotes = []
    if ss:
        dirs = lambda s: ((math.cos(math.radians(s["rotation"])), math.sin(math.radians(s["rotation"]))),
                          (-math.sin(math.radians(s["rotation"])), math.cos(math.radians(s["rotation"]))))
        va = lambda p, d, l: (p[0] + d[0] * l, p[1] + d[1] * l)
        xy = lambda s: (s["x"], s["y"])
        o = pl["loc"][0]
        rangs = {}
        for s in ss:
            rangs.setdefault(s["rang"], []).append(s)
        ordre = sorted(rangs)
        axe = lambda l: min(l, key=lambda s: math.hypot(s["x"] - o[0], s["y"] - o[1]))
        s0 = axe(rangs[ordre[0]])                          # recul : de l'avant du siège le plus proche au point le plus proche de la scène
        q = min((_pied(a, b, va(xy(s0), dirs(s0)[1], -s0["profondeur"] / 2.0)) for a, b in zip(pl["scene"], pl["scene"][1:])), key=lambda x: x[0])
        cotes += GP.cote("recul", "A", q[1], va(xy(s0), dirs(s0)[1], -s0["profondeur"] / 2.0))
        tr = set(pl["devant_allee"])
        for r in ordre:                                    # entre-rangs : un siège et la ligne du rang suivant
            if r + 1 in rangs and r not in tr:
                s = rangs[r][-1]
                cotes += GP.cote("entre_rangs", "B", xy(s), va(xy(s), dirs(s)[1], v["entre_rangs"]))
                break
        for l in rangs.values():
            deux = [(a, b) for a, b in zip(l, l[1:]) if a["bloc"] == b["bloc"]]
            if deux:
                a, b = deux[len(deux) // 2]
                cotes += GP.cote("entraxe", "C", xy(a), xy(b))
                break
        if pl["allees"]:
            c = pl["allees"][0]
            m = rangs[ordre[len(ordre) // 2]][0]
            t = min((i / 60.0 for i in range(61)), key=lambda i: math.hypot(c[0][0] + (c[1][0] - c[0][0]) * i - m["x"], c[0][1] + (c[1][1] - c[0][1]) * i - m["y"]))
            cotes += GP.cote("centrale", "D", *[(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in ((c[3], c[2]), (c[0], c[1]))])
        for nom, lettre, cherche in (("laterale", "E", ((0, -1), (-1, 1))), ("fond", "F", ((None, 0),))):
            if v[nom] <= 0 or (nom == "laterale" and v["laterales"] == "aucune"):
                continue
            essais = []
            for bout, sens in cherche:
                if nom == "laterale" and v["laterales"] == ("droite" if sens == -1 else "gauche"):
                    continue
                for r in ordre if nom == "laterale" else ordre[-1:]:
                    for s in [rangs[r][bout]] if bout is not None else rangs[r]:
                        t, n = dirs(s)
                        d, demi = ((t[0] * sens, t[1] * sens), s["largeur"] / 2.0) if sens else (n, s["profondeur"] / 2.0)
                        l = _rayon(xy(s), d, [salle])
                        if l is not None and l - demi >= v[nom] - 0.02:
                            essais.append((l, xy(s), d))
            if essais:
                l, p, d = min(essais, key=lambda e: e[0])
                cotes += GP.cote(nom, lettre, va(p, d, l - v[nom]), va(p, d, l))
        for r in tr:
            if r in rangs:
                s = rangs[r][len(rangs[r]) // 2]
                cotes += GP.cote("transversale", "G", va(xy(s), dirs(s)[1], v["profondeur"] / 2.0), va(xy(s), dirs(s)[1], v["profondeur"] / 2.0 + v["transversale"]))
                break
        for l, noms in ((pmr[:1], ("pmr_largeur", "pmr_profondeur")), (ss[:1], ("largeur", "profondeur"))):
            for s in l:
                c = s["coins"]
                cotes += GP.cote(noms[0], LETTRES[noms[0]], c[0], c[1]) + GP.cote(noms[1], LETTRES[noms[1]], c[0], c[3])
    return {"bords": [list(salle)], "trous": [list(q) for q in poteaux], "zones": zones, "lignes": [(pl["scene"], "scene")],
            "elements": [(s["coins"], 0, "siege") for s in ss] + [(p["coins"], 3, "pmr") for p in pmr], "cotes": cotes}


def _pied(a, b, p):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l)) if l else 0.0
    q = (a[0] + t * dx, a[1] + t * dy)
    return math.hypot(p[0] - q[0], p[1] - q[1]), q


def controle(pl, msg=""):
    """Le compteur, ce que mesure le plan, et les règles lues qu'il ne respecte pas. Rien n'empêche de poser."""
    if pl is None or not pl["sieges"] and not pl["pmr"]:
        return {"etat": H.IMPOSSIBLE, "jauges": [], "titre": "Aucune place ne tient", "points": [],
                "texte": msg or "Réduisez le recul, les allées ou l'entre-rangs, ou retournez la scène."}
    points = [{"champ": c["champ"], "nature": H.FAUTE, "texte": c["texte"], "source": c["source"]} for c in PP.constat(pl)]
    faute = bool(points)
    points += [{"champ": c["champ"], "nature": H.CONSEIL, "texte": c["texte"], "source": ""} for c in PP.conseils(pl)]
    m, bouts = pl["mesures"], []
    bouts.append(PP.pluriel(pl["rangs"], "rang", "rangs"))
    for n, dit in ((m["entre_deux"], "au plus entre deux allées"), (m["une_allee"], "au plus desservis d'un seul côté"), (m["sans_allee"], "au plus sans allée")):
        if n:
            bouts.append("%s %s" % (PP.pluriel(n, "siège", "sièges"), dit if n > 1 else dit.replace("desservis", "desservi")))
    if pl["reglages"]["voir"] and pl["caches"]:
        bouts.append("%s, scène trop cachée" % PP.pluriel(pl["caches"], "siège retiré", "sièges retirés"))
    bouts.append(("%.0f cm libres entre deux rangs" % (100 * m["passage"])))
    return {"etat": H.FAUTE if faute else H.CONSEIL if points else H.OK, "jauges": [], "titre": PP.compte(pl),
            "texte": " ; ".join(bouts) + ". Sécurité incendie et ERP neufs : non contrôlés.", "points": points}


def sans_effet(v):
    s = set()
    s.update([] if v.get("forme") == "arc" else ["rayon"])
    s.update([] if int(v.get("centrales") or 0) else ["centrale"])
    s.update([] if v.get("laterales") != "aucune" else ["laterale"])
    s.update([] if int(v.get("transversales") or 0) else ["transversale"])
    s.update([] if v.get("pmr_nombre") == "choisi" else ["nb_pmr"])
    if v.get("pmr_nombre") == "choisi" and not int(v.get("nb_pmr") or 0):
        s.update(["pmr_place", "pmr_largeur", "pmr_profondeur", "pmr"])
    s.update([] if v.get("voir") else ["part_vue"])
    s.update(["largeur", "profondeur"] if v.get("siege") else [])       # prises sur le modèle
    return s


def habillage(dernier):
    """dernier : {"plan", "calcul", "msg"} de la dernière construction de l'aperçu."""
    dessin = lambda v, W, Ht: GP.dessiner(dernier.get("plan"), W, Ht)
    onglets = [("Salle", "contour", [("Face à la scène", ["recul", "retourner"]), ("Vue, derrière un poteau ou un angle de mur", ["voir", "part_vue"]), ("Forme des rangs", ["forme", "rayon"])]),
               ("Rangs", "repartition", [("", ["entre_rangs", "entraxe", "quinconce"]), ("Limites", ["nb_rangs", "par_rang", "par_morceau"])]),
               ("Allées", "trace", [("Dans l'axe", ["centrales", "centrale"]), ("Le long des murs", ["laterales", "laterale", "fond"]),
                                    ("Entre les rangs", ["transversales", "transversale"])]),
               ("Sièges", "meuble", [("", ["siege", "largeur", "profondeur"])]),
               ("Places PMR", "regle", [("", ["pmr_nombre", "nb_pmr", "pmr_place"]), ("Emplacement libre", ["pmr_largeur", "pmr_profondeur", "pmr"])])]
    return {"onglets": onglets, "lettres": LETTRES, "haut": GP.HAUT, "apres": True, "schemas": dict((t, dessin) for t, _i, _g in onglets),
            "courts": {"voir": "Retirer les places sans vue", "part_vue": "Scène visible, au moins (%)", "recul": "Recul du premier rang", "centrales": "Nombre d'allées", "centrale": "Largeur", "laterales": "Allées",
                       "laterale": "Largeur", "fond": "Passage derrière", "transversales": "Nombre d'allées", "transversale": "Largeur",
                       "nb_rangs": "Rangs (0 : tous)", "par_rang": "Places par rang (0 : toutes)", "par_morceau": "Sièges au moins par morceau", "pmr_nombre": "Nombre", "nb_pmr": "Places PMR",
                       "pmr_place": "Position", "pmr_largeur": "Largeur", "pmr_profondeur": "Profondeur"},
            "parties": {"recul": "scene", "voir": "siege", "part_vue": "siege", "retourner": "scene", "centrales": "centrale", "centrale": "centrale", "transversales": "transversale",
                        "transversale": "transversale", "laterales": "emprise", "laterale": "emprise", "fond": "emprise", "entre_rangs": "siege",
                        "entraxe": "siege", "largeur": "siege", "profondeur": "siege", "siege": "siege", "par_morceau": "siege", "nb_pmr": "pmr", "pmr_nombre": "pmr",
                        "pmr_place": "pmr", "pmr_largeur": "pmr", "pmr_profondeur": "pmr", "pmr": "pmr"},
            "volume": dict((n, ("pmr",)) for n in ("pmr_nombre", "nb_pmr", "pmr_place", "pmr_largeur", "pmr_profondeur")),
            "sans_effet": sans_effet, "controle": lambda v: controle(dernier.get("calcul"), dernier.get("msg") or "")}
