# -*- coding: utf-8 -*-
"""Bouton Fenêtres : réglages de l'outil -> objet et paramètres de la bibliothèque FRA-SUI. Sans Rhino.

Réglages (longueurs en mètres), les seuls gardés sur l'objet posé :
    forme      "rect", "anse" (tête cintrée) ou "trapeze" (tête en pente)
    l, h       largeur et hauteur ; petit : hauteur au départ de l'arc, ou du petit côté de la pente
    vantaux    1 à 3 ; ouverture : voir ouvertures()
    avancé     meneau, oscillo, imposte, h_imposte, retrait, cadre, appui, angle, pente
    mur        épaisseur du mur (mesurée à la pose, pas un réglage)
Gauche et droite s'entendent vues de l'intérieur : c'est de là qu'on tire le vantail.

Dans FRA-SUI, +x est à droite vu de l'intérieur, et la case 1 de typopngs n'est pas le vantail de gauche :
    1 vantail : [1] ; 2 vantaux : [droite, gauche] ; 3 vantaux : [milieu, gauche, droite]
    puis l'imposte (relevé en ouvrant les vantaux un par un, tools/essai_fenetre.py)."""
from __future__ import division, print_function, absolute_import
import math

DEFAUTS = {"forme": "rect", "l": 1.2, "h": 1.25, "petit": 0.8, "vantaux": 1, "ouverture": "gauche",
           "meneau": 0, "oscillo": 0, "imposte": 0, "h_imposte": 0.4, "retrait": 0.10, "cadre": 0.06,
           "appui": 1, "angle": 0.0, "pente": "gauche", "mur": 0.20,
           "mat_cadre": "clair", "mat_vitrage": "clair", "mat_appui": "metal"}
# Matières : code, libellé, nom de la couleur dans gdl_matieres. La première est celle d'une fenêtre posée avant qu'on les choisisse.
CADRES = [("clair", u"Laqué clair", "LAQUE_CLAIRE"), ("blanc", u"Laqué blanc", "LAQUE_BLANCHE"), ("anthracite", u"Laqué anthracite", "LAQUE_ANTHRACITE"),
          ("noir", u"Acier noir", "ACIER_NOIR"), ("alu", u"Alu anodisé", "ALU"), ("bronze", u"Alu bronze", "ALU_BRONZE"), ("pvc", u"PVC blanc", "PVC_BLANC")]
VITRAGES = [("clair", u"Clair", "VITRAGE"), ("extra", u"Extra-clair", "VITRAGE_EXTRA"), ("fume", u"Fumé", "VITRAGE_FUME"),
            ("depoli", u"Dépoli", "VITRAGE_DEPOLI"), ("reflechissant", u"Réfléchissant", "VITRAGE_REFLECHISSANT"), ("miroir", u"Miroir", "MIROIR")]
APPUIS = [("metal", u"Métal mat", "METAL")] + CADRES
MATIERES = {"mat_cadre": CADRES, "mat_vitrage": VITRAGES, "mat_appui": APPUIS}
# Numéros de matériau de l'objet -> réglage. 18 et 24 : ceux de FRA-SUI pour le cadre et le vitrage. L'appui en reçoit un à lui :
# il partageait celui de la poignée. Dormant et ouvrants ont le même paramètre dans l'objet.
MAT_APPUI, MAT_POIGNEE = 201, 11
ROLES = {18: "mat_cadre", 24: "mat_vitrage", MAT_APPUI: "mat_appui"}
FORMES = [("rect", u"Rectangulaire"), ("anse", u"Anse de panier"), ("trapeze", u"Tête en pente")]
OBJETS = {"rect": u"Fenêtre personnalisable 27", "anse": u"Fenêtre anse de panier 27",
          "trapeze": u"Fenêtre trapézoïdale 27"}
# l'anse a par défaut un cadre en applique, plus grand que la baie : on lui donne celui des deux autres formes
CADRE_ANSE = {"typFrame0": "C", "typFrame2": "C", "typFrame20": "C", "typJamb": "0", "larg_cochonet": 0.06,
              "lm": 0.005, "lt": 0.005, "gs_sash_width": 0.07,
              "ispoig": 1, "poigtypin": "Rd01"}      # et pas de poignée
MENEAU = 0.07       # largeur des montants intermédiaires
VERSION = "4"         # entre dans le nom des blocs : la changer quand vers_gdl() change, sinon un objet rouvert garde l'ancien
CORDE = 0.001         # écart admis entre les arcs et les facettes de l'objet posé
# en anse, l'objet FRA-SUI pose fixe et sans poignée un vantail trop petit : largeur minimale, puis largeur + hauteur du côté
CLAIR_ANSE, SOMME_ANSE = 0.22, 0.64
CLAIR = 0.15        # largeur et hauteur de clair minimales d'un vantail
# réglages qui changent la géométrie du bloc (l'allège, elle, est la hauteur de pose)
CLES = tuple(sorted(DEFAUTS))


def ouvertures(forme, vantaux):
    """[(code, libellé)] proposés pour cette forme et ce nombre de vantaux."""
    if vantaux == 1:
        return [("gauche", u"Charnières à gauche"), ("droite", u"Charnières à droite"), ("fixe", u"Fixe")]
    if vantaux == 2:
        out = [("francaise", u"À la française (deux battants)")]
        if forme == "rect":
            out.append(("coulissant", u"Coulissante"))
        return out + [("gauche", u"Gauche ouvrant, droite fixe"), ("droite", u"Droite ouvrant, gauche fixe"),
                      ("fixe", u"Fixe")]
    return [("cotes", u"Côtés ouvrants, milieu fixe"), ("milieu", u"Milieu ouvrant, côtés fixes"), ("fixe", u"Fixe")]


def sans_objet(reg):
    """Réglages avancés sans effet pour ce choix (grisés dans la fenêtre)."""
    out = set()
    r = reg
    if r["forme"] != "rect":
        out.update(("imposte", "h_imposte"))
    if r["forme"] != "trapeze":
        out.add("pente")
    if r["forme"] == "rect":
        out.add("petit")
    if not r["imposte"]:
        out.add("h_imposte")
    if not (r["forme"] == "rect" and r["vantaux"] == 2 and r["ouverture"] == "francaise"):
        out.add("meneau")
    if r["ouverture"] in ("fixe", "coulissant") or r["forme"] == "anse" or \
            (r["ouverture"] == "francaise" and r["forme"] == "rect" and not r["meneau"]):
        out.add("oscillo")
    if r["ouverture"] in ("fixe", "coulissant"):
        out.add("angle")
    return out


def _borne(v, lo, hi):
    return max(lo, min(hi, v))


def normaliser(reg):
    """Réglages complets et cohérents (bornes, ouverture possible pour ce nombre de vantaux)."""
    r = dict(DEFAUTS)
    r.update((c, v) for c, v in reg.items() if c in DEFAUTS)
    if r["forme"] not in OBJETS:
        r["forme"] = "rect"
    r["vantaux"] = int(_borne(int(r["vantaux"]), 1, 3))
    codes = [c for c, _l in ouvertures(r["forme"], r["vantaux"])]
    if r["ouverture"] not in codes:
        r["ouverture"] = codes[0]
    r["cadre"] = _borne(float(r["cadre"]), 0.03, 0.15)
    n, e = r["vantaux"], r["cadre"]
    clair = CLAIR_ANSE if r["forme"] == "anse" else CLAIR
    r["l"] = _borne(float(r["l"]), 2 * e + n * clair + (n - 1) * MENEAU, 8.0)
    r["h"] = _borne(float(r["h"]), 2 * e + 2 * clair, 5.0)
    if r["forme"] != "rect":
        r["imposte"] = 0
        mini, bas = 0.05, 0.0
        if r["forme"] == "anse":      # ni plus haute qu'un demi-cercle, ni trop plate pour que le battant suive
            mini, bas = fleche_mini(r["l"] / 2, e), r["h"] - r["l"] / 2
            clair = max(CLAIR, SOMME_ANSE - (r["l"] - 2 * e - (n - 1) * MENEAU) / n)
            r["h"] = max(r["h"], e + clair + mini)
        r["petit"] = _borne(float(r["petit"]), max(e + clair, bas), r["h"] - mini)
    r["h_imposte"] = _borne(float(r["h_imposte"]), CLAIR, max(CLAIR, r["h"] - 3 * e - CLAIR))
    if r["h"] < 3 * e + 2 * CLAIR:
        r["imposte"] = 0
    r["mur"] = float(r["mur"])
    r["retrait"] = _borne(float(r["retrait"]), 0.0, max(0.0, r["mur"] - 0.05))
    r["angle"] = _borne(float(r["angle"]), 0.0, 170.0)
    for c in ("meneau", "oscillo", "imposte", "appui"):
        r[c] = 1 if r[c] else 0
    for c, choix in MATIERES.items():
        if r[c] not in [q[0] for q in choix]:
            r[c] = DEFAUTS[c]
    if r["pente"] not in ("gauche", "droite"):
        r["pente"] = "gauche"
    return dict((c, round(v, 6) if isinstance(v, float) else v) for c, v in r.items())


def miroir(reg):
    """La fenêtre en pente de FRA-SUI a son petit côté à gauche (vu de l'intérieur) : l'autre sens est
    obtenu par symétrie, avec les ouvertures échangées dans vers_gdl()."""
    return reg["forme"] == "trapeze" and reg["pente"] == "droite"


def vers_gdl(reg):
    """(nom de l'objet FRA-SUI, paramètres) pour des réglages normalisés."""
    r = reg
    n, e, o = r["vantaux"], r["cadre"], r["ouverture"]
    if miroir(r):
        o = {"gauche": "droite", "droite": "gauche"}.get(o, o)
    clair = (r["l"] - 2 * e - (n - 1) * MENEAU) / n
    osc = r["oscillo"] and "oscillo" not in sans_objet(r)
    gauche, droite, fixe = ("op10", "op11", "op01") if osc else ("op02", "op03", "op01")
    colonnes = n
    if n == 1:
        cases = [{"gauche": gauche, "droite": droite}.get(o, fixe)]
    elif n == 2 and r["forme"] == "rect" and (o == "coulissant" or (o == "francaise" and not r["meneau"])):
        cases, colonnes = ["op14" if o == "coulissant" else "op06"], 1
    elif n == 2:
        cases = [droite if o in ("francaise", "droite") else fixe, gauche if o in ("francaise", "gauche") else fixe]
    else:
        central = droite if miroir(r) else gauche      # la symétrie retourne aussi ses paumelles
        cases = [central if o == "milieu" else fixe, gauche if o == "cotes" else fixe, droite if o == "cotes" else fixe]
    haut = bool(r["imposte"])
    ang = 0.0 if "angle" in sans_objet(r) else r["angle"]
    d = {"a": r["l"], "b": r["h"], "gs_frame_width": e, "s": e, "h": e, "e": e, "m": MENEAU,   # s, h : cadre en bas et en haut ; e : place les montants
         "ndivv0": str(colonnes - 1), "ndivh0": "1" if haut else "0", "hi": r["h_imposte"],
         "typdorm": {1: ("d01", "d07"), 2: ("d02", "d08"), 3: ("d03", "d09")}[colonnes][haut],
         "typopngs": cases + ["op01"] * (9 - len(cases)),
         "opangvantail": [[ang, ang, 0.0]] * len(cases) + [[0.0] * 3] * (9 - len(cases)),
         "opangvantail2": [[ang, ang, 0.0]] * 9,   # second battant de la croisée (op06)
         "typvitr0": "vit02", "typvitrs": [["0", "0", "vit02"]] * 9,   # sans petits-bois (l'anse en a par défaut)
         "wido_sill": r["retrait"], "wall_thickness": r["mur"],
         "wall_start_thickness": r["mur"], "wall_end_thickness": r["mur"],
         "ecadrMat": MAT_APPUI, "ecadrMatMetal": MAT_APPUI}
    if colonnes > 1:
        d.update(mg=clair, md=clair, mm=clair)
    if r["forme"] == "anse":
        d["Z"] = r["h"] - r["petit"]      # l'anse est réglée par sa flèche ; elle ignore b1
        d.update(CADRE_ANSE)
    if r["forme"] == "trapeze":
        d["b1"] = r["petit"]
        d["ang"] = math.degrees(math.atan2(r["h"] - r["petit"], r["l"]))
    if not r["appui"]:
        d["extencadrtyp"] = "Ecdr00"
    return OBJETS[r["forme"]], d


def _anse(l, f):
    """Anse de panier de FRA-SUI : trois arcs tangents. l : demi-largeur, f : flèche (au plus l, où l'arc est un demi-cercle).
    Rend (r, cx, R, cy) : petits arcs de rayon r centrés en (±cx, départ), grand arc de rayon R centré en (0, départ - cy)."""
    c = math.sqrt(l * l + f * f)
    r = c / (2 * l) * (c - l + f)
    cy = l * (l - r) / f
    return r, l - r, f + cy, cy


def facettes(reg):
    """Côtés par tour des arcs de l'objet posé : 18 (défaut de l'interpréteur) se voyait sur la tête cintrée."""
    if reg["forme"] != "anse":
        return 18
    R = _anse(reg["l"] / 2, reg["h"] - reg["petit"])[2]
    return max(48, int(math.ceil(math.pi / math.sqrt(2 * CORDE / R))))


def fleche_mini(l, e):
    """Plus petite flèche que l'objet FRA-SUI sait construire : au-dessous, le petit arc est plus serré que le cadre et le
    battant se déforme (relevé : tools/test_apercu_fenetre.py). l : demi-largeur ; e : largeur du cadre."""
    a, b = 0.0, l
    for _i in range(40):
        f = (a + b) / 2
        a, b = (a, f) if _anse(l, f)[0] >= e + 0.03 else (f, b)
    return math.ceil(b * 1000) / 1000 if math.ceil(b * 1000) / 1000 < l else l


def haut_a(reg, x, e=0.0):
    """Hauteur du dessus de la fenêtre à l'abscisse x ; e : retrait vers l'intérieur, mesuré perpendiculairement au bord
    (c'est ainsi que le cadre suit la tête)."""
    l, h, p = reg["l"] / 2, reg["h"], reg["petit"]
    if reg["forme"] == "trapeze":
        t = (x + l) / (2 * l)
        return p + (h - p) * (t if reg["pente"] == "gauche" else 1 - t) - e * math.hypot(2 * l, h - p) / (2 * l)
    if reg["forme"] == "anse":
        r, cx, R, cy = _anse(l, h - p)
        x = abs(x)
        if r > e and x > cx * (R - e) / (R - r):          # au-delà du raccord, sur le petit arc
            return p + math.sqrt(max(0.0, (r - e) ** 2 - (x - cx) ** 2))
        return p - cy + math.sqrt(max(0.0, (R - e) ** 2 - x * x))
    return h - e


def tete(reg, x0, x1, e=0.0):
    """Dessus de la fenêtre de x1 à x0 (x0 < x1), en retrait de e : [(x, y)], serré là où l'arc tourne."""
    xs = []
    if reg["forme"] == "anse":
        r, cx, R, cy = _anse(reg["l"] / 2, reg["h"] - reg["petit"])
        a = math.atan2(cy, cx) if cy > 1e-9 else math.pi / 4      # direction du raccord
        xs = [(R - e) * math.cos(a + (math.pi / 2 - a) * i / 8.0) for i in range(9)]
        if r > e:
            xs += [cx + (r - e) * math.cos(a * i / 8.0) for i in range(8)]
        xs += [-x for x in xs]
    xs = sorted([x for x in xs if x0 + 1e-6 < x < x1 - 1e-6] + [x0, x1], reverse=True)
    return [(x, haut_a(reg, x, e)) for i, x in enumerate(xs) if not i or xs[i - 1] - x > 1e-9]


def contour(reg):
    """Contour vu de l'intérieur [(x, y)], pour le dessin de la fenêtre de réglages et des vignettes."""
    l = reg["l"] / 2
    return [(-l, 0), (l, 0)] + tete(reg, -l, l)


def ouvrants(reg):
    """Par vantail, de gauche à droite vu de l'intérieur : "gauche" ou "droite" (côté des charnières),
    "glisse" (coulissant) ou None (fixe)."""
    n, o = reg["vantaux"], reg["ouverture"]
    if o == "fixe":
        return [None] * n
    if n == 1:
        return [o]
    if n == 2:
        return {"francaise": ["gauche", "droite"], "coulissant": ["glisse", "glisse"],
                "gauche": ["gauche", None], "droite": [None, "droite"]}[o]
    return ["gauche", None, "droite"] if o == "cotes" else [None, "gauche", None]


def dessin(reg, allege=None):
    """Élévation simplifiée vue de l'intérieur : [(points, genre)], genre dans "contour", "vantail",
    "ouvrant" (la pointe du triangle est du côté des charnières), "paumelle", "poignee", "sol"."""
    r, out = reg, []
    c = contour(r)
    out.append((c + [c[0]], "contour"))
    n, e, m = r["vantaux"], r["cadre"], MENEAU
    sans_meneau = n == 2 and r["forme"] == "rect" and r["ouverture"] in ("francaise", "coulissant") and not r["meneau"]
    if sans_meneau:
        m = 0.0
    lg = (r["l"] - 2 * e - (n - 1) * m) / n
    haut = r["h"] - e
    if r["imposte"]:
        bas = haut - r["h_imposte"]
        x = r["l"] / 2 - e
        out.append(([(-x, bas), (x, bas), (x, haut), (-x, haut), (-x, bas)], "vantail"))
        haut = bas - m if m else bas - MENEAU
    for i, o in enumerate(ouvrants(r)):
        x0 = -r["l"] / 2 + e + i * (lg + m)
        x1 = x0 + lg
        dessus = [(x, min(haut, y)) for x, y in tete(r, x0, x1, e)]
        out.append(([(x0, e), (x1, e)] + dessus + [(x0, e)], "vantail"))
        if o in ("gauche", "droite"):
            g, d = (x0, x1) if o == "gauche" else (x1, x0)     # g : charnières, d : poignée
            hd, hg = min(haut, haut_a(r, d, e)), min(haut, haut_a(r, g, e))
            out.append(([(d, e), (g, (e + hg) / 2), (d, hd)], "ouvrant"))
            s = 0.03 if d > g else -0.03
            for f in (0.15, 0.85):                         # paumelles, à cheval sur le montant du dormant
                y = e + f * (hg - e)
                out.append(([(g, y - 0.05), (g - s, y - 0.05), (g - s, y + 0.05), (g, y + 0.05), (g, y - 0.05)], "paumelle"))
            if r["oscillo"] and "oscillo" not in sans_objet(r):      # à bascule : pointe en bas, côté des paumelles basses
                out.append(([(x0, min(haut, haut_a(r, x0, e))), ((x0 + x1) / 2, e), (x1, min(haut, haut_a(r, x1, e)))], "ouvrant"))
            if not (sans_meneau and i):                    # la croisée n'a qu'une poignée, sur le battant de gauche
                y = (e + hd) / 2
                out.append(([(d - s, y - 0.06), (d - s, y + 0.06)], "poignee"))
        elif o == "glisse":
            y, s = (e + haut) / 2, (1 if i == 0 else -1) * lg * 0.25
            x = (x0 + x1) / 2
            out.append(([(x - s, y), (x + s, y), (x + s * 0.6, y + abs(s) * 0.25)], "ouvrant"))
            out.append(([(x + s, y), (x + s * 0.6, y - abs(s) * 0.25)], "ouvrant"))
    if allege:
        x = r["l"] / 2 + 0.25
        out.append(([(-x, -allege), (x, -allege)], "sol"))
    return out
