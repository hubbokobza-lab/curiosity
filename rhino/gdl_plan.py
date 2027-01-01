# -*- coding: utf-8 -*-
"""Plan coté des dispositions et de la végétation, pour la fenêtre d'options. Python pur.

Un plan est un dictionnaire, en mètres : {"bords": [contour], "trous": [contour], "elements": [(points, rang)],
"cotes": [(réglage, lettre, (x1, y1), (x2, y2))]}. Il est tiré de ce que l'outil vient de poser, pas d'un second calcul.
Une cote mesure le réglage lui-même, posée là où il agit : écart entre deux voisins, marge au bord le plus proche…
Le parterre y ajoute "zones" (allées), "lignes" (scène) et, à chaque élément, la partie à colorer.
dessiner() en fait les primitives de gdl_habillage."""
from __future__ import division, print_function, absolute_import
import math
import gdl_emprise as E
import gdl_habillage as H

HAUT = 230                       # hauteur du plan dans la fenêtre
TEINTES = ("el0", "el1", "el2", "el3", "el4")
TROP = 3000                      # au-delà, on ne dessine qu'un élément sur n
MARGE = 24.0


# ----------------------------------------------------------------------------
# Dessin
# ----------------------------------------------------------------------------
def cercle(x, y, r, n=14):
    return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def dessiner(plan, W, Ht):
    """Primitives du plan, à l'échelle, le nord en haut."""
    if not plan or not (plan["elements"] or plan["bords"]):
        return []
    tout = [p for b in plan["bords"] for p in b] or [p for e in plan["elements"] for p in e[0]]
    if plan["bords"]:            # couronnes qui débordent du contour
        pas = max(1, len(plan["elements"]) // 400)
        tout = tout + [p for e in plan["elements"][::pas] for p in e[0]] + [p for q, _p in plan.get("lignes", ()) for p in q]
    x0, x1 = min(p[0] for p in tout), max(p[0] for p in tout)
    y0, y1 = min(p[1] for p in tout), max(p[1] for p in tout)
    k = min((W - 2 * MARGE) / max(x1 - x0, 1e-6), (Ht - 2 * MARGE) / max(y1 - y0, 1e-6))
    ox, oy = W / 2.0 - k * (x0 + x1) / 2.0, Ht / 2.0 + k * (y0 + y1) / 2.0
    P = lambda p: (ox + k * p[0], oy - k * p[1])
    out = [("f" if plan.get("ferme", True) else "l", [P(p) for p in b], "emprise", "emprise") for b in plan["bords"]]
    out += [("f", [P(p) for p in q], "allee", partie) for q, partie in plan.get("zones", ())]
    out += [("f", [P(p) for p in b], "trou", None) for b in plan.get("trous", ())]
    n = max(1, len(plan["elements"]) // TROP)
    for e in plan["elements"][::n]:              # (points, rang), et la partie à colorer s'il y en a une
        out.append(("f", [P(p) for p in e[0]], TEINTES[e[1] % len(TEINTES)], e[2] if len(e) > 2 else None))
    out += [("l", [P(p) for p in q], "scene", partie) for q, partie in plan.get("lignes", ())]
    lettres = []
    for nom, lettre, a, b in plan["cotes"]:
        (ax, ay), (bx, by) = P(a), P(b)
        essais = []
        for dec in (-15, 15, -26, 26, -38, 38) if math.hypot(bx - ax, by - ay) < 40 else (0, -15, 15, -26, 26):
            c = ("c", nom, lettre, ax, ay, bx, by, dec)
            cx, cy = H.centre_cote(c)
            dehors = not (10 <= cx <= W - 10 and 10 <= cy <= Ht - 10)
            essais.append((dehors, sum(1 for l in lettres if math.hypot(l[0] - cx, l[1] - cy) < 20), len(essais), c, (cx, cy)))
        c = min(essais, key=lambda e: e[:3])
        lettres.append(c[4])
        out.append(c[3])
    return out


# ----------------------------------------------------------------------------
# Où poser une cote
# ----------------------------------------------------------------------------
def _pied(poly, p):
    """(distance, point du contour le plus proche de p)."""
    best = None
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l)) if l > 1e-18 else 0.0
        q = (a[0] + t * dx, a[1] + t * dy)
        d = math.hypot(p[0] - q[0], p[1] - q[1])
        if best is None or d < best[0]:
            best = (d, q)
    return best


def vers(a, b, d):
    """Point à la distance d de a, vers b."""
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    return (a[0] + (b[0] - a[0]) * d / l, a[1] + (b[1] - a[1]) * d / l) if l > 1e-9 else None


def cote(nom, lettre, a, b):
    return [(nom, lettre, a, b)] if a and b and math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-6 else []


def cote_bord(nom, lettre, bords, points, d):
    """Marge d depuis le bord, là où un des points s'en approche le plus. Quelques points suffisent : les extrêmes."""
    if d <= 1e-6 or not points or not bords:
        return []
    vus = set(max(points, key=lambda p: p[0] * math.cos(i * math.pi / 4) + p[1] * math.sin(i * math.pi / 4)) for i in range(8))
    essais = [(_pied(b, p), p) for b in bords for p in vus]
    (_e, q), p = min(essais, key=lambda e: (e[0][0] < 1e-6, e[0][0]))
    return cote(nom, lettre, q, vers(q, p, d))


def cote_ecart(nom, lettre, places, d):
    """Écart d entre deux voisins en vis-à-vis. places : [(x, y, largeur, profondeur, rotation en degrés)]."""
    if d <= 1e-6:
        return []
    best = None
    places = places[:60]
    for i, (x, y, w, h, rot) in enumerate(places):
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        for j, o in enumerate(places):
            if i == j:
                continue
            q = [((px - x) * c + (py - y) * s, -(px - x) * s + (py - y) * c) for px, py in E.rectangle(*o)]
            u0, u1 = min(p[0] for p in q), max(p[0] for p in q)
            v0, v1 = min(p[1] for p in q), max(p[1] for p in q)
            for jeu, bas, haut, sens, cote_ in ((u0 - w / 2.0, max(v0, -h / 2.0), min(v1, h / 2.0), 0, 1),
                                                (-w / 2.0 - u1, max(v0, -h / 2.0), min(v1, h / 2.0), 0, -1),
                                                (v0 - h / 2.0, max(u0, -w / 2.0), min(u1, w / 2.0), 1, 1),
                                                (-h / 2.0 - v1, max(u0, -w / 2.0), min(u1, w / 2.0), 1, -1)):
                if jeu < d - 2e-3 or haut - bas < 1e-3:
                    continue
                if best is None or jeu < best[0] - 1e-6:
                    m, r = (bas + haut) / 2.0, (h if sens else w) / 2.0
                    ends = [(m, cote_ * t) if sens else (cote_ * t, m) for t in (r, r + d)]
                    best = (jeu, [(x + p * c - q_ * s, y + p * s + q_ * c) for p, q_ in ends])
    return cote(nom, lettre, *best[1]) if best else []


def cote_rang(nom, lettre, points, d, axe):
    """Pas d'une trame dans le sens axe (0 : u, 1 : v), entre deux voisins d'un même rang ; rien s'il n'y en a pas."""
    for a in points[:200]:
        for b in points[:200]:
            ecart = (b[0] - a[0], b[1] - a[1])
            if abs(ecart[axe] - d) < 1e-6 and abs(ecart[1 - axe]) < 1e-6:
                return cote(nom, lettre, a, b)
    return []


def cote_distance(nom, lettre, points, d):
    """Distance d d'axe en axe, entre les deux sujets les plus proches."""
    points = points[:250]
    best = None
    for i, a in enumerate(points):
        for b in points[i + 1:]:
            l = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
            if best is None or l < best[0]:
                best = (l, a, b)
    return cote(nom, lettre, best[1], vers(best[1], best[2], d)) if best and best[0] > 1e-12 and d > 1e-6 else []


# ----------------------------------------------------------------------------
# Disposition dans une emprise (gdl_disposer)
# ----------------------------------------------------------------------------
def plan_emprise(values, poly, trous, places):
    """places : [(rang de l'élément, largeur, profondeur, x, y, rotation)], tels que posés."""
    f = lambda n: float(values.get(n) or 0.0)
    mode = values.get("mode") or "serre"
    rects = [(x, y, w, h, rot) for _r, w, h, x, y, rot in places]
    quads = [E.rectangle(*r) for r in rects]
    cotes = []
    if mode == "ligne":
        c = [(p[3], p[4]) for p in places]
        if values.get("ouverte") and len(poly) > 1 and f("marge") > 1e-6:
            cotes += cote("marge", "A", poly[0], vers(poly[0], poly[1], f("marge")))
        cotes += cote("pas", "E", c[0], vers(c[0], c[1], f("pas"))) if len(c) > 1 and f("pas") > 1e-6 else []
        if int(values.get("rangs") or 1) > 1 and not values.get("quinconce"):
            d = f("entraxe")
            q = next((q for q in c[1:] if abs(math.hypot(q[0] - c[0][0], q[1] - c[0][1]) - d) < 1e-6), None)
            cotes += cote("entraxe", "I", c[0], q) if q else []
        return {"bords": [poly], "ferme": not values.get("ouverte"), "trous": [], "elements": [(q, p[0]) for q, p in zip(quads, places)],
                "cotes": cotes}
    if mode == "rangee":
        x0, y0, x1, _y1 = E.boite(poly)
        if rects:
            cotes += cote("marge", "A", (x0, y0 + f("hauteur")), (x0 + f("marge"), y0 + f("hauteur"))) if f("marge") > 1e-6 else []
            cotes += cote("hauteur", "F", (rects[-1][0], y0), (rects[-1][0], y0 + f("hauteur")))
            cotes += cote_distance("pas", "E", [r[:2] for r in rects], f("pas"))
        return {"bords": [poly], "trous": trous, "elements": [(q, p[0]) for q, p in zip(quads, places)], "cotes": cotes}
    if mode == "contour":
        a, b = poly[0], poly[1]
        cotes += cote("marge", "A", a, vers(a, b, f("marge"))) if f("marge") > 1e-6 else []
        if rects:
            x, y, w, h, rot = rects[len(rects) // 2]
            c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            L = lambda u, v: (x + u * c - v * s, y + u * s + v * c)
            cotes += cote("retrait", "C", L(0, h / 2.0), L(0, h / 2.0 + f("retrait")))
            cotes += cote("passage", "D", L(0, -h / 2.0), L(0, -h / 2.0 - f("passage")))
        cotes += cote_ecart("ecart", "B", rects, f("ecart")) if f("pas") <= 1e-6 else []
    else:
        cotes += cote_bord("marge", "A", [poly], [p for q in quads for p in q], f("marge"))
        if values.get("repartition") in ("trame", "quinconce") if mode == "semis" else values.get("strategie") == "grille":
            for nom, lettre, axe in (("pas_u", "G", 0), ("pas_v", "H", 1)):
                if f(nom) > 1e-6:
                    cotes += cote_rang(nom, lettre, [(r[0], r[1]) for r in rects], f(nom), axe)
        if mode == "serre":
            cotes += cote_ecart("ecart", "B", rects, f("ecart")) if "ecart" not in sans_effet_emprise(values) else []
            if values.get("strategie") == "salon":
                x0, y0, x1, y1 = E.boite(poly)
                cotes += cote("axe", "C", (x0, y0), (x0, y0 + (y1 - y0) * f("axe")))
        else:
            if not (f("pas_u") or f("pas_v") or f("nb_u") or f("nb_v")):
                cotes += cote_distance("distance", "B", [(r[0], r[1]) for r in rects], f("distance"))
    return {"bords": [poly], "trous": trous, "elements": [(q, p[0]) for q, p in zip(quads, places)], "cotes": cotes}


PLAN = "Disposition"
DISTANCES = {"marge": "Marge au bord", "ecart": "Écart entre éléments"}
LETTRES_EMPRISE = {"marge": "A", "ecart": "B", "distance": "B", "axe": "C", "retrait": "C", "passage": "D", "pas": "E", "hauteur": "F", "pas_u": "G", "pas_v": "H", "entraxe": "I"}
TRAME = ("nb_u", "pas_u", "nb_v", "pas_v")
SERRE, CONTOUR, LIGNE, RANGEE, SEMIS = ("strategie", "alignement", "axe") + TRAME, ("pas", "retrait", "passage"), ("pas", "cote", "retrait", "rotation", "rangs", "entraxe", "quinconce"), ("pas", "hauteur"), (
    "nb_u", "pas_u", "nb_v", "pas_v", "repartition", "densite", "distance", "sans_contact", "recouvrement", "var_taille", "var_rotation", "rotation", "desordre")


def sans_effet_emprise(v):
    mode = v.get("mode") or "serre"
    s = set()
    propres = {"serre": SERRE, "contour": CONTOUR, "semis": SEMIS, "ligne": LIGNE, "rangee": RANGEE}
    for noms in propres.values():
        s.update(n for n in noms if n not in propres[mode])
    if mode == "ligne" and v.get("cote") in (None, "axe"):
        s.add("retrait")
    if mode == "ligne" and int(v.get("rangs") or 1) < 2:
        s.update(["entraxe", "quinconce"])
    if not v.get("suspendre") or mode == "rangee":
        s.update(["longueur"])
    if "gen:Cadre : " not in "%s%s" % (v.get("coches"), [v.get("element_" + e) for e in "abcde"]):
        s.add("images")
    if v.get("images") != "dossier" or "images" in s:
        s.add("images_dossier")
    if mode != "semis" or not v.get("suspendre"):
        s.add("orientation")
    if mode in ("ligne", "rangee"):
        s.update(["ecart"] if float(v.get("pas") or 0.0) > 1e-6 else [])
        s.update(["retourner"] if mode == "ligne" else ["suspendre"])
    if not v.get("suspendre") or mode == "rangee":
        s.add("var_hauteur")
    if mode == "semis":
        s.add("ecart")
        s.update([] if v.get("repartition") in ("trame", "quinconce") else ["desordre"])
        if v.get("repartition") not in ("trame", "quinconce"):
            s.update(["nb_u", "pas_u", "nb_v", "pas_v"])
        elif (v.get("nb_u") or float(v.get("pas_u") or 0)) and (v.get("nb_v") or float(v.get("pas_v") or 0)):
            s.update(["densite", "distance"])
        s.update([] if v.get("sans_contact") and v.get("repartition") not in ("trame", "quinconce") else ["recouvrement"])
    if mode == "serre":
        s.update([] if v.get("strategie") == "rangees" else ["alignement"])
        s.update(TRAME if v.get("strategie") == "salon" else ["axe"])
        if v.get("strategie") == "grille" and all(v.get("nb_" + c) or float(v.get("pas_" + c) or 0) for c in "uv"):
            s.add("ecart")
    if mode == "contour" and float(v.get("pas") or 0.0) > 1e-6:
        s.add("ecart")
    pris = [n for n in "abcde" if v.get("element_" + n)]
    for n in "abcde":
        seul = n == "a" and not v.get("coches")
        if n not in pris and not seul:
            s.update((q + n) for q in ("proportion_", "tailles_", "epaisseur_"))
        if n not in pris and n > (pris[-1] if pris else "a") and n != chr(ord(pris[-1] if pris else "a") + 1):
            s.add("element_" + n)          # un emplacement vide à la fois
    if not [n for n in pris if str(v.get("element_" + n)).startswith("bloc:")]:
        s.add("ajuster")
    return s


def habillage_emprise(dernier):
    """dernier : ce que gdl_disposer.build a relevé de sa dernière disposition ({"plan", "n", "msg"})."""
    def controle(v):
        n, msg = dernier.get("n", 0), dernier.get("msg") or ""
        champ = "marge" if msg.startswith("rien ne tient") else None
        return {"etat": H.OK if n else H.IMPOSSIBLE, "jauges": [], "titre": ("%d éléments posés" % n if n > 1 else "1 élément posé") if n else
                "Rien n'est posé", "texte": (msg[:1].upper() + msg[1:]) if msg and not champ else "",
                "points": [{"champ": champ, "nature": H.FAUTE, "texte": (msg[:1].upper() + msg[1:]).rstrip("."), "source": ""}] if champ else []}
    slots = [n + e for e in "abcde" for n in ("element_", "proportion_", "tailles_", "epaisseur_")]
    return {"onglets": [(PLAN, "repartition", [("", ["mode"]), ("Distances", ["marge", "ecart", "retrait", "passage", "pas", "hauteur", "cote", "rangs", "entraxe", "quinconce"]),
                                               ("Trame", ["nb_u", "pas_u", "nb_v", "pas_v"]),
                                               ("Rangement", ["strategie", "alignement", "axe"]),
                                               ("Semis", list(SEMIS)), ("Tirage", ["graine", "maximum"]),
                                               ("Pose", ["suspendre", "longueur", "var_hauteur", "orientation", "retourner"])]),
                        ("Éléments", "elements", [("", ["coches", "variantes"]), ("Tableaux", ["images", "images_dossier"]), ("Hors de la liste", slots + ["ajuster"])])],
            "courts": {"images": "Images", "images_dossier": "Dossier", "nb_u": "Rangs en U (0 : pas)", "pas_u": "Pas en U", "nb_v": "Rangs en V (0 : pas)", "pas_v": "Pas en V", "rangs": "Files parallèles", "entraxe": "Entraxe des files", "quinconce": "Quinconce", "longueur": "Hauteur suspendue", "orientation": "En pente", "mode": "Mode", "hauteur": "Hauteur du centre", "cote": "Place", "var_hauteur": "Câbles variés (±)", "marge": "Marge au bord", "ecart": "Écart entre éléments", "passage": "Passage devant",
                       "retrait": "Retrait du mur", "pas": "Pas (0 : largeur + écart)", "distance": "Distance entre deux",
                       "graine": "Tirage n°", "maximum": "Nombre maximal (0 : sans)", "axe": "Hauteur de l'axe (0 à 1)",
                       "alignement": "Alignement", "recouvrement": "Recouvrement admis", "sans_contact": "Sans contact"},
            "lettres": LETTRES_EMPRISE, "parties": {"marge": "emprise"}, "haut": HAUT, "apres": True,
            "schemas": {PLAN: lambda v, W, Ht: dessiner(dernier.get("plan"), W, Ht)},
            "sans_effet": sans_effet_emprise, "controle": controle}


# ----------------------------------------------------------------------------
# Dispositions de mobilier (gdl_dispositions)
# ----------------------------------------------------------------------------
# réglages cotés, dans l'ordre des lettres
COTES = {"table_rect": ("longueur", "largeur", "ecart"), "table_ronde": ("diametre", "ecart"),
         "chaises": ("largeur_place", "pas_rang"), "sieges": ("largeur_place", "pas_rang"),
         "canape": ("table_longueur", "table_largeur", "canape_longueur", "ecart"),
         "lit": ("lit_largeur", "lit_longueur", "chevet_largeur", "chevet_profondeur", "ecart"),
         "poste": ("bureau_longueur", "bureau_profondeur", "ecart"), "ilot": ("bureau_longueur", "bureau_profondeur", "ecart"),
         "lineaire": ("bureau_longueur", "bureau_profondeur", "ecart")}
_LONG = {"longueur": ("table", 0), "largeur": ("table", 1), "diametre": ("table", 0), "table_longueur": ("table_basse", 0),
         "table_largeur": ("table_basse", 1), "canape_longueur": ("canape", 0), "lit_largeur": ("lit", 0), "lit_longueur": ("lit", 1),
         "chevet_largeur": ("chevet", 0), "chevet_profondeur": ("chevet", 1), "bureau_longueur": ("bureau", 0),
         "bureau_profondeur": ("bureau", 1)}
_VOISINS = {"table_rect": ("table", "chaise"), "table_ronde": ("table", "chaise"), "canape": ("table_basse", "fauteuil", "canape"),
            "lit": ("lit", "chevet"), "poste": ("bureau", "chaise"), "ilot": ("bureau", "chaise"), "lineaire": ("bureau", "chaise")}


def _cote_piece(nom, lettre, p, sens):
    """Longueur (0) ou profondeur (1) d'une pièce, le long d'un de ses bords."""
    _r, x, y, w, h, rot = p
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    L = lambda u, v: (x + u * c - v * s, y + u * s + v * c)
    t = 0.3
    return cote(nom, lettre, L(-w / 2.0, t * h), L(w / 2.0, t * h)) if sens == 0 else cote(nom, lettre, L(-t * w, -h / 2.0), L(-t * w, h / 2.0))


def plan_mobilier(t, values, places):
    """places : [(rôle, x, y, largeur, profondeur, rotation)], tels que posés."""
    roles, elements, cotes = [], [], []
    for r, x, y, w, h, rot in places:
        if r not in roles:
            roles.append(r)
    for r, x, y, w, h, rot in places:
        rond = r == "table" and t == "table_ronde"
        elements.append((cercle(x, y, max(w, h) / 2.0, 36) if rond else E.rectangle(x, y, w, h, rot), roles.index(r)))
    elements.sort(key=lambda e: {"lampe": 2, "ecran": 2, "chaise": 0}.get(roles[e[1]], 1))
    de = lambda r: [p for p in places if p[0] == r]
    for nom, lettre in zip(COTES[t], "ABCDE"):
        if nom in _LONG:
            r, sens = _LONG[nom]
            cotes += _cote_piece(nom, lettre, de(r)[-1 if r == "chevet" else 0], sens) if de(r) else []
        elif nom == "largeur_place" and len(places) > 1:
            cotes += cote(nom, lettre, places[0][1:3], places[1][1:3]) if int(values.get("par_rang") or 1) > 1 else []
        elif nom == "pas_rang" and int(values.get("rangs") or 1) > 1:
            x, y = places[0][1:3]
            d, R = float(values.get("pas_rang") or 0), float(values.get("rayon") or 0)
            cotes += cote(nom, lettre, (x, y), vers((x, y), (2 * x, 2 * y + R), d) if R > 1e-6 else (x, y + d))
        elif nom == "ecart":
            v = _VOISINS[t]
            for r in v[1:]:
                a, d = de(v[0]), float(values.get("ecart") or 0)
                if a and de(r) and d > 1e-6:
                    a, b = a[0], de(r)[0]
                    if t == "table_ronde":
                        q = vers(a[1:3], b[1:3], a[3] / 2.0)
                        c = cote(nom, lettre, q, vers(a[1:3], b[1:3], a[3] / 2.0 + d))
                    else:
                        c = cote_ecart(nom, lettre, [a[1:], b[1:]], d)
                    if c:
                        cotes += c
                        break
    return {"bords": [], "elements": elements, "cotes": cotes}


def habillage_mobilier(t, spec, repete, dernier):
    """Le plan de la disposition qui vient d'être posée, avec ses réglages."""
    onglets = []
    for titre, ps in spec["tabs"]:
        onglets.append((titre, H.icone_de(titre), [("", [p.name for p in ps])]))

    def sans_effet(v):
        s = H.loi(v)
        if not v.get(repete + "_b"):
            s.add(repete + "_motif")
        if not [n for n in v if str(v[n]).startswith("bloc:")]:
            s.add("ajuster")
        if t == "ilot" and (v.get("arrangement") or "moulinet") == "moulinet":
            s.update(("postes", "double"))
        if t == "lit" and not v.get("cotes"):
            s.update(("chevet_largeur", "chevet_profondeur", "chevet_hauteur", "lampes", "ecart"))
        if not v.get("cloison"):
            s.add("cloison_hauteur")
        if not v.get("ecran"):
            s.add("ecran_recul")
        return s
    return {"onglets": onglets, "lettres": dict(zip(COTES[t], "ABCDE")), "haut": HAUT, "apres": True, "sans_effet": sans_effet,
            "schemas": {"Disposition": lambda v, W, Ht: dessiner(dernier.get("plan"), W, Ht)}}


# ----------------------------------------------------------------------------
# Végétation
# ----------------------------------------------------------------------------
def plan_vegetation(values, sujets):
    """sujets : [(x, y, rayon de la couronne, rang de l'essence)]."""
    f = lambda n: float(values.get(n) or 0.0)
    bords, trous, lignes, ferme = [], [], [], True
    for s in values.get("supports") or []:
        if s["type"] == "surface":
            bs = [[(p[0], p[1]) for p in b] for b in s.get("bords") or []]
            bords += bs[:1]
            trous += bs[1:]
        elif s["type"] == "ligne":
            (bords if s.get("ferme") and (values.get("ferme") or "massif") == "massif" else lignes).append([(p[0], p[1]) for p in s["pts"]])
            if s.get("ferme") and lignes and lignes[-1][0] != lignes[-1][-1] and (values.get("ferme") or "massif") != "massif":
                lignes[-1].append(lignes[-1][0])
    pts = [(s[0], s[1]) for s in sujets]
    cotes = []
    if lignes and len(pts) > 1:
        cotes += cote("entraxe", "A", pts[0], pts[1])
    if bords:
        cotes += cote_bord("marge", "B", bords, pts, f("marge"))
        cotes += cote_distance("distance", "C", pts, f("distance"))
    if not bords:
        bords, ferme = lignes, False
    return {"bords": bords, "trous": trous, "ferme": ferme, "cotes": cotes,
            "elements": [(cercle(x, y, max(r, 0.02)), i) for x, y, r, i in sorted(sujets, key=lambda s: -s[2])]}


def habillage_vegetation(faire):
    """faire(valeurs) -> plan, ou None s'il y a trop de sujets pour le dessiner."""
    def supports(v):
        t = v.get("supports")
        if not t:
            return True, True, True
        ferme = [s for s in t if s["type"] == "ligne" and s.get("ferme")]
        massif = [s for s in t if s["type"] == "surface"] or (ferme and (v.get("ferme") or "massif") == "massif")
        ligne = [s for s in t if s["type"] == "ligne" and not s.get("ferme")] or (ferme and v.get("ferme") == "alignement")
        return ligne, massif, ferme

    def sans_effet(v):
        ligne, massif, ferme = supports(v)
        s = set()
        s.update([] if ligne else ["entraxe"])
        s.update([] if massif else ["densite", "distance", "marge"])
        s.update([] if ferme else ["ferme"])
        s.update([] if v.get("espece_b") else ["part_b"])
        s.update([] if v.get("espece_c") else ["part_c"])
        return s
    trace = lambda v, W, Ht: dessiner(faire(v), W, Ht)
    return {"onglets": [("Plante", "plante", [("", ["espece", "detail", "hauteur", "taille_v", "variantes", "saison", "courbure", "feuillage"])]),
                        ("Disposition", "repartition", [("", ["ferme", "entraxe", "densite", "distance", "marge", "rotation", "graine"])]),
                        ("Mélange", "melange", [("", ["espece_b", "part_b", "espece_c", "part_c"])])],
            "courts": {"entraxe": "Écart entre les sujets", "densite": "Sujets pour 100 m²", "distance": "Distance minimale",
                       "marge": "Retrait depuis le bord", "graine": "Tirage n°", "taille_v": "Variation de taille (± %)",
                       "variantes": "Variantes au hasard", "courbure": "Courbure (1 : type)", "feuillage": "Feuillage (1 : type)",
                       "rotation": "Tourner au hasard", "part_b": "Sa part (%)", "part_c": "Sa part (%)"},
            "lettres": {"entraxe": "A", "marge": "B", "distance": "C"}, "parties": {"marge": "emprise"}, "haut": 200,
            "schemas": {"Disposition": trace, "Mélange": trace}, "sans_effet": sans_effet}
