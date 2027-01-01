# -*- coding: utf-8 -*-
"""Fenêtre du garde-corps : onglets, lettres, élévation cotée, contrôle (Python pur ; voir gdl_habillage)."""
from __future__ import division, print_function, absolute_import
import re
import ferronnerie_edit as FE
import gdl_catalogue as cat
import gdl_finitions as FI
import gdl_habillage as H

COTES, ELEMENTS, MOTIF = "Cotes", "Éléments", "Motif"
ROLES = ("poteau", "barreau", "panneau", "main_courante", "lisse")
ONGLETS = [
    (COTES, "cotes", [
        ("Garde-corps", ["hauteur_mode", "hauteur", "entraxe", "poteaux_sommets", "sur_courbe", "aide_courbe"]),
        ("Remplissage", ["repartition", "espacement", "nb_lisses", "z_lisses", "panneau_bas", "panneau_retrait"]),
        ("Autour", ["support", "marche_h", "marche_d"])]),
    (MOTIF, "trace", [
        ("", ["fer_modele", "fer_autres", "fer_aide"]), ("Module", ["fer_rythme", "fer_pas", "fer_miroir", "fer_milieu"]),
        ("Frises", ["fer_haut", "fer_h_haut", "fer_bas", "fer_h_bas"]), ("Fer", ["fer_f", "fer_w", "fer_teinte"])]),
    (ELEMENTS, "elements", [
        ("Ce qui est posé", [r + "_src" for r in ("main_courante", "poteau", "barreau", "panneau", "lisse")] + ["vitrage"]),
        ("Composants par défaut", ["main_courante", "poteau", "barreau", "panneau", "lisse"]),
        ("Blocs du dessin", ["bloc_hauteur", "ajustement", "schema_bloc", "aide_bloc", "aide_bloc_long"])]),
]
COURTS = {
    "hauteur_mode": "Choix de la hauteur", "repartition": "Choix des écarts", "hauteur": "Hauteur", "entraxe": "Écart entre poteaux, au plus", "poteaux_sommets": "Un poteau à chaque angle",
    "sur_courbe": "Sur une courbe", "espacement": "Écart entre barreaux", "nb_lisses": "Lisses intermédiaires",
    "z_lisses": "Hauteur de la lisse basse", "panneau_bas": "Jour au sol", "panneau_retrait": "Jour sous la main courante",
    "support": "Muret ou seuil dessous", "marche_h": "Marche proche : hauteur (0 : aucune)", "marche_d": "Marche proche : distance",
    "main_courante": "Main courante", "poteau": "Poteaux", "barreau": "Barreaux", "panneau": "Panneaux", "lisse": "Lisses",
    "lisse_src": "Lisses", "vitrage": "Verre des panneaux", "bloc_hauteur": "Poteau ou barreau", "ajustement": "Panneau",
}
LETTRES = {"hauteur": "A", "entraxe": "B", "espacement": "C", "z_lisses": "D", "panneau_retrait": "E", "panneau_bas": "F", "fer_pas": "G", "fer_h_haut": "H", "fer_h_bas": "I"}
PARTIES = {"hauteur": "main_courante", "entraxe": "poteau", "poteaux_sommets": "poteau", "espacement": "barreau",
           "repartition": "barreau", "nb_lisses": "lisse", "z_lisses": "lisse", "panneau_bas": "panneau", "panneau_retrait": "panneau"}
# les mêmes pièces dans l'aperçu en volume, et l'élément choisi dans l'onglet Éléments
VOLUME = dict((n, (p,)) for n, p in PARTIES.items())
VOLUME.update((n, ("panneau",)) for n in FE.CHAMPS)
VOLUME.update((r + s, (r,)) for r in ("poteau", "main_courante", "lisse", "panneau", "barreau") for s in ("", "_src"))
TYPES = [("Barreaux", "Barreaux"), ("Lisses", "Lisses"), ("Panneaux", "Panneaux"), ("Fonte", "Fonte"), ("fer_volutes_c", "Ferronnerie")]
# faute de garde_corps_normes.bilan -> champ où la dire, d'après le début de la phrase ; le premier champ visible est pris
_CHAMPS = [(r"hauteur ", ("hauteur",)), (r"vide de .* entre barreaux", ("espacement",)), (r"vide de .* dans le motif", ("fer_pas",)),
           (r"vide de .* entre ", ("nb_lisses", "z_lisses", "panneau_bas", "panneau_retrait")), (r"escalier", ("main_courante_src",))]


def _majuscule(t):
    return t[:1].upper() + t[1:]


def _separer(t):
    """« phrase (référence) » -> (phrase, référence)."""
    m = re.match(r"(.*?\S)\s*\(((?:[^()]|\([^()]*\))*)\)$", t)
    return (m.group(1), m.group(2)) if m else (t, "")


def est_pose(values, role, G):
    """L'élément de ce rôle est-il posé ? (le nombre de lisses est vu à part)"""
    return bool(G.source(values, role)) and (role != "lisse" or int(values.get("nb_lisses") or 0) > 0)


def sans_effet(v, G):
    p = dict((r, bool(G.source(v, r)) or str(v.get(r + "_src") or "").startswith(G.R.SELECTION)) for r in ROLES)
    lisses = p["lisse"] and int(v.get("nb_lisses") or 0) > 0
    blocs = dict((r, bool(v.get(r + "_src")) and v.get(r + "_src") != G.SANS) for r in ROLES)
    out = set(r for r in ROLES if v.get(r + "_src"))        # bloc choisi ou élément retiré : le composant par défaut n'agit plus
    if not p["barreau"]:
        out.add("espacement")
    if not p["lisse"]:
        out.add("nb_lisses")
    if not lisses:
        out.add("z_lisses")
    if not p["panneau"]:
        out.add("panneau_retrait")
    if G.VITRE not in str(G.source(v, "panneau")):
        out.add("vitrage")
    if not p["panneau"] and (lisses or not p["barreau"]):
        out.add("panneau_bas")
    if not (p["panneau"] and v.get("sur_courbe") == G.SUIVRE):
        out.add("aide_courbe")
    fer = G.ferronne(v)
    if fer:
        out.add("aide_courbe")          # elle parle de verre
    out |= FE.sans_effet(v, fer)
    if not p["barreau"] and not p["lisse"] and not fer:
        out.add("repartition")
    if not float(v.get("marche_h") or 0.0):
        out.add("marche_d")
    if not p["poteau"]:
        out.add("poteaux_sommets")
    if not (blocs["poteau"] or blocs["barreau"]):
        out.add("bloc_hauteur")
    if not blocs["panneau"]:
        out.add("ajustement")
    if not any(blocs.values()):
        out.update(("schema_bloc", "aide_bloc", "aide_bloc_long"))
    elif not (blocs["main_courante"] or blocs["lisse"]):
        out.add("aide_bloc_long")
    return out


def controle(v, G):
    """Le bilan de la norme, chaque faute rapportée au champ qui la corrige."""
    if G._rien(v):
        return {"etat": H.IMPOSSIBLE, "titre": "Rien à poser", "texte": G.TOUT_RETIRE, "points": [], "jauges": []}
    if not v.get("usage", G.GN.HABITATION):
        return {"etat": H.NEUTRE, "titre": "Aucun contrôle", "texte": "", "points": [], "jauges": []}
    b = G.GN.bilan(G.mesurer(v))
    vus, points, texte = sans_effet(v, G), [], []
    for t in b["fautes"]:
        phrase, source = _separer(t)
        champ = None
        for motif, noms in _CHAMPS:
            if re.match(motif, phrase):
                champ = ([n for n in noms if n not in vus] or [None])[0]
                break
        points.append({"champ": champ, "nature": H.FAUTE, "texte": _majuscule(phrase), "source": source})
        if champ is None:
            texte.append(_majuscule(t) + ".")
    n = len(points)
    if b["reserves"]:
        texte.append("À vérifier : " + " ; ".join(b["reserves"]) + ".")
    if not n:
        texte.insert(0, "Hauteur, vides et appuis. Résistance et fixations non vérifiées.")
    h = float(v.get("hauteur") or 1.0) + float(v.get("support") or 0.0)
    jauges = [("Hauteur", h, b["exigee"], 1.4, 0.6, 1.4, G.GN.cm(h))]
    return {"etat": H.FAUTE if n else H.OK, "points": points, "jauges": jauges,
            "titre": ("%d points à revoir" % n if n > 1 else "1 point à revoir") if n else "Conforme à la norme " + G.GN.NF,
            "texte": "\n".join(texte)}


# ----------------------------------------------------------------------------
# Élévation cotée
# ----------------------------------------------------------------------------
def schema(v, W, Ht, G):
    h = max(0.3, float(v.get("hauteur") or 1.0))
    e0, pas = max(0.2, float(v.get("entraxe") or 1.5)), max(0.05, float(v.get("espacement") or 0.11))
    vus = sans_effet(v, G)
    zl = list(G.hauteurs_lisses(v, h, G._sections(v, G.sc.doc)[0])) if "z_lisses" not in vus else []
    bas, retrait = float(v.get("panneau_bas") or 0.0), float(v.get("panneau_retrait") or 0.0)
    p = dict((r, bool(G.source(v, r))) for r in ROLES)
    x0, xf, sol, haut = 52.0, W - 14.0, Ht - 14.0, 30.0
    k = (sol - haut) / max(h, 0.6)
    e = min(e0, (xf - x0) / k * 0.62)              # travée réduite pour qu'on en voie deux
    y = lambda z: sol - z * k
    x = lambda t: x0 + t * k
    out = [("l", [(8, sol), (W - 6, sol)], "sol", None)]
    rect = lambda a, b, c, d, st, part: out.append(("f", [(a, b), (max(a + 1, c), b), (max(a + 1, c), max(b + 1, d)), (a, max(b + 1, d))], st, part))
    mc = 0.05 if p["main_courante"] else 0.0
    travees = []
    i = 0
    while x(i * e) < xf - 6:
        travees.append(i)
        i += 1
    pied = (zl[0] if zl else bas)
    if p["panneau"]:
        for i in travees:
            if x(i * e) < xf - 20:
                rect(x(i * e) + 7, y(h - retrait), min(xf, x((i + 1) * e) - 7), y(bas), "verre", "panneau")
    n = int(e / pas)
    if p["barreau"]:
        for i in travees:
            for j in range(1, n + 1):
                q = x((i + j / (n + 1.0)) * e)
                if q < xf - 2:
                    rect(q - 1, y(h - mc), q + 1, y(pied), "metal", "barreau")
    for z in zl:
        rect(x0, y(z + 0.012), xf, y(z - 0.012), "metal", "lisse")
    if p["poteau"]:
        for i in travees:
            rect(x(i * e) - 3, y(h - mc), x(i * e) + 3, sol, "metal", "poteau")
    if p["main_courante"]:
        rect(x0 - 6, y(h), xf, y(h - mc), "metal", "main_courante")
    cote = lambda nom, *r: out.append(("c", nom, LETTRES[nom]) + tuple(float(q) for q in r)) if nom not in vus else None
    cote("hauteur", 24, y(h), 24, sol, 0)
    cote("entraxe", x(0), 13, x(e), 13, 0)
    if n > 0:
        d, j = e / (n + 1.0), int(round(n * 0.55))
        cote("espacement", x(j * d), y(h * 0.55), x((j + 1) * d), y(h * 0.55), -15)
    q = x(e) + 3 + min(60.0, (xf - x(e)) * 0.5)
    if zl:
        cote("z_lisses", q, y(zl[0]), q, sol, 16)
    cote("panneau_bas", q + 44, y(bas), q + 44, sol, 16)
    cote("panneau_retrait", q, y(h - mc), q, y(h - retrait), 16)
    return out


def motif(v, W, Ht, G):
    """Une travée de ferronnerie, de face."""
    if not G.ferronne(v):
        return []
    s = G._sections(v, G.sc.doc)[0]
    h = max(0.2, float(v.get("hauteur") or 1.0) - G._retrait_haut(v) - float(v.get("panneau_bas") or 0.0))
    L = (G._longueurs(v, G._points(v))[0] or [float(v.get("entraxe") or 1.5)])[0] - 2 * G._jeu(v, s)
    return FE.schema(v, W, Ht, h, max(0.2, L), LETTRES)


def habillage(G, defauts):
    """G : module gdl_garde_corps ; defauts : valeurs d'un garde-corps sans type, pour repartir d'un type à l'autre."""
    clefs = set(c for p in G.PRESETS.values() for c in p)

    def valeurs(t, vals):
        v = dict((c, defauts[c]) for c in clefs if c in defauts)
        v.update(G.PRESETS[t])
        for r in ROLES:                 # « Aucun » n'a plus de sens dans le nouveau type ; un bloc choisi est gardé
            if vals.get(r + "_src") == G.SANS:
                v[r + "_src"] = ""
        return v

    def courant(vals):
        """Le type dont le remplissage est celui des réglages, ou None."""
        p = dict((r, bool(G.source(vals, r))) for r in ROLES)
        if p["panneau"]:
            return "fer_volutes_c" if G.ferronne(vals) else "Panneaux"
        if p["barreau"]:
            return "Fonte" if "fer coul" in str(G.source(vals, "barreau")) else "Barreaux"
        return "Lisses" if est_pose(vals, "lisse", G) else None

    return {"onglets": ONGLETS, "courts": COURTS, "lettres": LETTRES, "parties": PARTIES, "volume": VOLUME, "caches": ("constat",), "regle": "usage",
            "schemas": {COTES: lambda v, w, h: schema(v, w, h, G), MOTIF: lambda v, w, h: motif(v, w, h, G)},
            "vides": {MOTIF: "Pas de ferronnerie dans ce garde-corps. Elle se choisit parmi les types, en haut, ou dans l'onglet Éléments, à la ligne Panneaux."},
            "images": {"nom": None, "courant": courant, "valeurs": valeurs,
                       "choix": [(t, lab, cat.image(G.PREFIX + t), None) for t, lab in TYPES]},
            "images_dans": {"vitrage": FI.pastilles(FI.GARDE_CORPS), "fer_modele": [(m, lab, cat.image(G.PREFIX + "fer_" + m), None) for m, lab in FE.NOMS]},
            "sans_effet": lambda v: sans_effet(v, G), "controle": lambda v: controle(v, G)}
