# -*- coding: utf-8 -*-
"""Habillage d'une fenêtre d'options : ce qu'on y voit, sans rien changer aux réglages (Python pur, testable sans Rhino).

Une fiche (spec) dit quels réglages existent ; l'habillage dit comment les montrer. pour(spec) rend toujours un dictionnaire :
    onglets      [(titre, icône, [(groupe, [noms de réglages])])]   None : les onglets de la fiche, tels quels
    courts       {nom: libellé court}
    lettres      {nom: lettre}            même lettre devant le champ et sur le schéma
    schemas      {titre d'onglet: f(valeurs, largeur, hauteur) -> dessin}
    parties      {nom: partie}            partie du schéma mise en couleur quand on règle ce champ
    images       {"nom": réglage ou None, "choix": [(valeur, libellé, fichier, dessin)], "courant": f(valeurs)}   en tête de fenêtre
    images_dans  {nom: [(valeur, libellé, fichier, dessin)]}        choix en images à la place d'une liste, dans son onglet
    sans_effet   f(valeurs) -> noms des réglages sans effet : leurs lignes sont repliées
    controle     f(valeurs) -> {etat, titre, texte, points, jauges} sous l'aperçu
    regle        réglage montré dans le cadre du contrôle (le règlement choisi)
    caches       réglages jamais montrés (remplacés par autre chose)
    vides        {titre d'onglet: phrase quand rien n'y est réglable}
Un outil sans habillage à lui garde ses onglets et ses libellés, avec des icônes et, s'il a un réglage de type dont toutes les
vignettes existent, le choix en images (images_de_type). Un réglage oublié par un habillage est montré en fin de dernier onglet.

Dessin : liste de primitives en pixels, y vers le bas, peintes par gdl_options.peindre :
    ("f", points, style, partie)    surface à contour          ("l", points, style, partie)    ligne
    ("c", nom, lettre, x1, y1, x2, y2, décalage)               cote et sa lettre
"""
from __future__ import division, print_function, absolute_import
import math
import os
import re
import gdl_catalogue as cat

OK, FAUTE, CONSEIL, NEUTRE, IMPOSSIBLE = "ok", "faute", "conseil", "neutre", "impossible"


# ----------------------------------------------------------------------------
# Tracés : la syntaxe des chemins SVG, réduite à M L H V Z C Q A (cercle)
# ----------------------------------------------------------------------------
def _arc(x0, y0, r, grand, sens, x1, y1, n=10):
    dx, dy = (x1 - x0) / 2.0, (y1 - y0) / 2.0
    d = math.hypot(dx, dy)
    r = max(r, d)
    h = math.sqrt(max(0.0, r * r - d * d)) * (-1.0 if grand == sens else 1.0)
    cx, cy = x0 + dx - (h * dy / d if d else 0.0), y0 + dy + (h * dx / d if d else 0.0)
    a, b = math.atan2(y0 - cy, x0 - cx), math.atan2(y1 - cy, x1 - cx)
    if sens and b < a:
        b += 2 * math.pi
    if not sens and b > a:
        b -= 2 * math.pi
    return [(cx + r * math.cos(a + (b - a) * i / n), cy + r * math.sin(a + (b - a) * i / n)) for i in range(1, n + 1)]


def trace(chemin, k=1.0, ox=0.0, oy=0.0):
    """[(points, fermé)] d'un chemin. k, ox, oy : échelle puis décalage."""
    jetons = re.findall(r"[MLHVZCQAmlhvzcqa]|-?\d*\.?\d+", chemin)
    out, cur, x, y, i, op = [], [], 0.0, 0.0, 0, "M"

    def lus(n):
        return [float(t) for t in jetons[i:i + n]]
    while i < len(jetons):
        if jetons[i].isalpha():
            op = jetons[i]
            i += 1
            if op in "Zz":
                out.append((cur, True))
                x, y = cur[0]
                cur = []
                continue
        rel, o = op.islower(), op.upper()
        bx, by = (x, y) if rel else (0.0, 0.0)
        if o == "M":
            if len(cur) > 1:
                out.append((cur, False))
            a = lus(2)
            i += 2
            x, y = bx + a[0], by + a[1]
            cur, op = [(x, y)], "l" if rel else "L"
            continue
        if not cur:
            cur = [(x, y)]
        if o in "HV":
            a = lus(1)[0]
            i += 1
            x, y = (bx + a, y) if o == "H" else (x, by + a)
            cur.append((x, y))
        elif o == "L":
            a = lus(2)
            i += 2
            x, y = bx + a[0], by + a[1]
            cur.append((x, y))
        elif o in "CQ":
            m = 6 if o == "C" else 4
            a = lus(m)
            i += m
            P = [(x, y)] + [(bx + a[j], by + a[j + 1]) for j in range(0, m, 2)]
            for s in range(1, 9):
                t, q = s / 8.0, P
                while len(q) > 1:
                    q = [(u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t) for u, v in zip(q, q[1:])]
                cur.append(q[0])
            x, y = P[-1]
        else:
            a = lus(7)
            i += 7
            fin = bx + a[5], by + a[6]
            cur += _arc(x, y, a[0], int(a[3]), int(a[4]), fin[0], fin[1])
            x, y = fin
    if len(cur) > 1:
        out.append((cur, False))
    return [([(ox + k * px, oy + k * py) for px, py in pts], f) for pts, f in out]


# icônes, 20 x 20, au trait
ICONES = {
    "cotes": "M3 4V16M17 4V16M3 10H17M6 7.5L3 10L6 12.5M14 7.5L17 10L14 12.5",
    "elements": "M3 3H9V9H3ZM11 3H17V9H11ZM3 11H9V17H3ZM14 11V17M11 14H17",
    "marches": "M2 17H6V13H10V9H14V5H18",
    "tournant": "M4 17V9A5 5 0 0 1 9 4H16M12.5 1L16 4L12.5 7M2 12H6M2 15H6",
    "construction": "M2 6H6V9H10V12H14V15H18M2 10L15 19M5 9.5L4 11.5M9 12.5L8 14.5M13 15.5L12 17.5",
    "rampe": "M3 17V9M9 14V6M15 11V3M2 9.5L17 2.5",
    "aspect": "M10 3C14 8 15.5 10 15.5 12.5A5.5 5.5 0 0 1 4.5 12.5C4.5 10 6 8 10 3ZM7 13A3 3 0 0 0 10 16",
    "note": "M4 3H13L16 6V17H4ZM7 9H13M7 12H13",
    "regle": "M10 2V17M4 5H16M4 5L1.5 11A2.5 2.5 0 0 0 6.5 11ZM16 5L13.5 11A2.5 2.5 0 0 0 18.5 11ZM6 17H14",
    "trace": "M3 15L8 6L13 12L17 4",
    "repartition": "M3 5V15M7.7 5V15M12.3 5V15M17 5V15M3 18H17",
    "forme": "M4 16C4 8 8 4 16 4V16Z",
    "image": "M3 4H17V16H3ZM3 13L7 9L11 13L13 11L17 15M12 7.5A1 1 0 0 0 14 7.5A1 1 0 0 0 12 7.5",
    "plante": "M10 18V8M10 12C6 12 4 10 4 6C8 6 10 8 10 12M10 9C13 9 15 7 15 3C12 3 10 5 10 9",
    "melange": "M8 7A4.5 4.5 0 1 0 8 13A4.5 4.5 0 1 0 8 7M12 7A4.5 4.5 0 1 1 12 13A4.5 4.5 0 1 1 12 7",
    "variation": "M2 14C5 14 5 6 8 6C11 6 11 14 14 14C16 14 17 12 18 10",
    "meuble": "M3 9H17V15H3ZM5 9V4H15V9M5 15V18M15 15V18",
    "appareil": "M4 2H16V18H4ZM4 6H16M6 4H9M10 9A3.5 3.5 0 0 0 10 16A3.5 3.5 0 0 0 10 9",
    "contour": "M4 4H16V16H4ZM7 7H13V13H7Z",
    "fenetre": "M3 3H17V17H3ZM10 3V17M3 10H17",
    "carreaux": "M3 2H17V18H3ZM10 2V18M3 7.3H17M3 12.7H17",
    "damier": "M3 3H17V17H3ZM7.7 3V17M12.3 3V17M3 7.7H17M3 12.3H17M3 3L7.7 7.7M7.7 7.7L12.3 12.3M12.3 12.3L17 17M12.3 3L17 7.7M3 12.3L7.7 17",
    "reglages": "M3 6H17M3 14H17M7 4V8M13 12V16",
    "ok": "M4 10.5L8 14.5L16 5.5",
    "alerte": "M10 3L18 17H2ZM10 8V12M10 14V14.8",
    "conseil": "M10 2A8 8 0 0 0 10 18A8 8 0 0 0 10 2M10 9V14M10 6V6.7",
    "gauche": "M15 17V11A5 5 0 0 0 10 6H4M7.5 2.5L4 6L7.5 9.5",
    "droite": "M5 17V11A5 5 0 0 1 10 6H16M12.5 2.5L16 6L12.5 9.5",
}
# icône d'un onglet sans habillage, d'après son titre ; la première qui convient
_PAR_TITRE = [
    ("dimension", "cotes"), ("general", "cotes"), ("trame", "fenetre"), ("element", "elements"), ("bloc", "elements"),
    ("variation", "variation"), ("finition", "aspect"), ("garnissage", "aspect"), ("representation", "aspect"),
    ("description", "note"), ("repartition", "repartition"), ("pied", "meuble"), ("banquette", "meuble"), ("meuble", "meuble"),
    ("electro", "appareil"), ("plan de travail", "cotes"), ("passe", "contour"), ("cadre", "contour"), ("image", "image"),
    ("plante", "plante"), ("melange", "melange"), ("disposition", "repartition"), ("contour", "contour"), ("emprise", "contour"),
    ("serre", "repartition"), ("semis", "repartition"), ("moulure", "forme"), ("profil", "forme"), ("forme", "forme"),
    ("pose", "trace"), ("trace", "trace"), ("reglement", "regle"), ("avance", "reglages")]


def centre_cote(p):
    """Centre de la lettre d'une cote ("c", nom, lettre, x1, y1, x2, y2, décalage)."""
    x1, y1, x2, y2, dec = p[3:]
    vert = abs(x1 - x2) < 0.5
    return (x1 + x2) / 2.0 + (dec if vert or abs(y1 - y2) > 0.5 else 0.0), (y1 + y2) / 2.0 + (0.0 if vert else dec)


def loi(v):
    """Réglages d'une variation qui ne servent pas à la loi choisie."""
    s = set("loi_" + n for n in ("param", "type", "axe", "a", "b", "apercu", "pas", "graphe", "periodes", "x", "y", "rayon", "graine"))
    if v.get("loi_role"):
        t = v.get("loi_type") or "lineaire"
        s = s & set({"graphe": (), "sinus": (), "attracteur": ("loi_axe",), "aleatoire": ("loi_axe",)}.get(t, ()))
        for n, types in (("graphe", "graphe"), ("periodes", "sinus"), ("x", "attracteur"), ("y", "attracteur"), ("rayon", "attracteur"),
                         ("graine", "aleatoire")):
            if t != types:
                s.add("loi_" + n)
    return s


def icone_de(titre):
    t = cat.sans_accents(titre)
    for mot, ic in _PAR_TITRE:
        if mot in t:
            return ic
    return "reglages"


# ----------------------------------------------------------------------------
# Choix du type en images, pour tout outil dont les vignettes existent
# ----------------------------------------------------------------------------
def _params(spec):
    return list(spec.get("general") or []) + [p for _t, ps in spec.get("tabs") or [] for p in ps]


def images_de_type(spec):
    """Le réglage de type de l'outil, si chacun de ses choix a sa vignette."""
    import gdl_type
    ident = gdl_type.OUTILS.get(spec.get("id"))
    nom = gdl_type.TYPE.get(ident)
    p = dict((q.name, q) for q in _params(spec)).get(nom)
    if p is None or p.kind != "choice" or len(p.options) < 2:
        return None
    choix = [(v, lab, cat.image("%s:%s" % (ident, v)), None) for v, lab in p.options]
    if not all(os.path.exists(c[2]) for c in choix):
        return None
    return {"nom": nom, "choix": choix, "courant": lambda vals: vals.get(nom)}


def pour(spec):
    """Habillage d'une fiche. Ne lève jamais : une fenêtre sans habillage vaut mieux que pas de fenêtre."""
    h = {"onglets": None, "courts": {}, "lettres": {}, "schemas": {}, "parties": {}, "volume": {}, "images": None, "images_dans": {},
         "sans_effet": None, "controle": None, "regle": None, "caches": (), "vides": {}, "haut": None, "apres": False, "dessus": (), "hauteur": None}
    try:
        f = spec.get("habillage")
        if f is not None:
            h.update(f(spec))
        if h["images"] is None:
            h["images"] = images_de_type(spec)
    except Exception as ex:
        print("habillage de la fenêtre : %s" % ex)
    if h["onglets"]:
        h["onglets"] = _complets(spec, h)
    return h


def _complets(spec, h):
    """Les onglets de l'habillage, sans les réglages absents de la fiche ; ceux qu'il oublie vont dans le dernier onglet."""
    noms = [p.name for p in _params(spec)]
    pris = set(h["caches"]) | set(h["dessus"]) | set([h["regle"]])
    if h["images"] and h["images"]["nom"]:
        pris.add(h["images"]["nom"])
    out = []
    for titre, ic, groupes in h["onglets"]:
        gs = []
        for g, ns in groupes:
            ns = [n for n in ns if n in noms and n not in pris]
            pris.update(ns)
            if ns:
                gs.append((g, ns))
        if gs:
            out.append((titre, ic, gs))
    reste = [n for n in noms if n not in pris]
    if reste:
        if not out:
            out.append(("Réglages", "reglages", []))
        out[-1][2].append(("Autres réglages", reste))
    return out
