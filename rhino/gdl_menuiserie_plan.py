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
           "appui": 1, "angle": 0.0, "pente": "gauche", "mur": 0.20}
FORMES = [("rect", u"Rectangulaire"), ("anse", u"Anse de panier"), ("trapeze", u"Tête en pente")]
OBJETS = {"rect": u"Fenêtre personnalisable 27", "anse": u"Fenêtre anse de panier 27",
          "trapeze": u"Fenêtre trapézoïdale 27"}
MENEAU = 0.07       # largeur des montants intermédiaires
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
    r["l"] = _borne(float(r["l"]), 2 * e + n * CLAIR + (n - 1) * MENEAU, 8.0)
    r["h"] = _borne(float(r["h"]), 2 * e + 2 * CLAIR, 5.0)
    if r["forme"] != "rect":
        r["imposte"] = 0
        # l'anse de panier n'est pas plus haute qu'un demi-cercle
        bas = r["h"] - r["l"] / 2 if r["forme"] == "anse" else 0
        r["petit"] = _borne(float(r["petit"]), max(e + CLAIR, bas), r["h"] - 0.05)
    r["h_imposte"] = _borne(float(r["h_imposte"]), CLAIR, max(CLAIR, r["h"] - 3 * e - CLAIR))
    if r["h"] < 3 * e + 2 * CLAIR:
        r["imposte"] = 0
    r["mur"] = float(r["mur"])
    r["retrait"] = _borne(float(r["retrait"]), 0.0, max(0.0, r["mur"] - 0.05))
    r["angle"] = _borne(float(r["angle"]), 0.0, 170.0)
    for c in ("meneau", "oscillo", "imposte", "appui"):
        r[c] = 1 if r[c] else 0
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
        cases = [gauche if o == "milieu" else fixe, gauche if o == "cotes" else fixe, droite if o == "cotes" else fixe]
    haut = bool(r["imposte"])
    ang = 0.0 if "angle" in sans_objet(r) else r["angle"]
    d = {"a": r["l"], "b": r["h"], "gs_frame_width": e, "m": MENEAU,
         "ndivv0": str(colonnes - 1), "ndivh0": "1" if haut else "0", "hi": r["h_imposte"],
         "typdorm": {1: ("d01", "d07"), 2: ("d02", "d08"), 3: ("d03", "d09")}[colonnes][haut],
         "typopngs": cases + ["op01"] * (9 - len(cases)),
         "opangvantail": [[ang, ang, 0.0]] * len(cases) + [[0.0] * 3] * (9 - len(cases)),
         "opangvantail2": [[ang, ang, 0.0]] * 9,   # second battant de la croisée (op06)
         "typvitr0": "vit02", "typvitrs": [["0", "0", "vit02"]] * 9,   # sans petits-bois (l'anse en a par défaut)
         "wido_sill": r["retrait"], "wall_thickness": r["mur"],
         "wall_start_thickness": r["mur"], "wall_end_thickness": r["mur"]}
    if colonnes > 1:
        d.update(mg=clair, md=clair, mm=clair)
    if r["forme"] != "rect":
        d["b1"] = r["petit"]
    if r["forme"] == "trapeze":
        d["ang"] = math.degrees(math.atan2(r["h"] - r["petit"], r["l"]))
    if not r["appui"]:
        d["extencadrtyp"] = "Ecdr00"
    return OBJETS[r["forme"]], d


def contour(reg, n=24):
    """Contour vu de l'intérieur [(x, y)], pour le dessin de la fenêtre de réglages et des vignettes."""
    l, h, p = reg["l"] / 2, reg["h"], reg["petit"]
    if reg["forme"] == "trapeze":
        g, d = (p, h) if reg["pente"] == "gauche" else (h, p)
        return [(-l, 0), (l, 0), (l, d), (-l, g)]
    if reg["forme"] == "anse":
        return [(-l, 0), (l, 0)] + [(l * math.cos(math.pi * i / n), p + (h - p) * math.sin(math.pi * i / n))
                                    for i in range(n + 1)]
    return [(-l, 0), (l, 0), (l, h), (-l, h)]


def haut_a(reg, x):
    """Hauteur du dessus de la fenêtre à l'abscisse x (même contour que contour())."""
    l, h, p = reg["l"] / 2, reg["h"], reg["petit"]
    if reg["forme"] == "trapeze":
        t = (x + l) / (2 * l)
        return p + (h - p) * (t if reg["pente"] == "gauche" else 1 - t)
    if reg["forme"] == "anse":
        return p + (h - p) * math.sqrt(max(0.0, 1 - (x / l) ** 2))
    return h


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
    "ouvrant" (la pointe du triangle est du côté des charnières), "poignee", "sol"."""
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
        pas = 12 if r["forme"] == "anse" else 1
        tete = [(x1 + (x0 - x1) * j / pas, min(haut, haut_a(r, x1 + (x0 - x1) * j / pas) - e)) for j in range(pas + 1)]
        out.append(([(x0, e), (x1, e)] + tete + [(x0, e)], "vantail"))
        if o in ("gauche", "droite"):
            g, d = (x0, x1) if o == "gauche" else (x1, x0)     # g : charnières, d : poignée
            hd, hg = min(haut, haut_a(r, d) - e), min(haut, haut_a(r, g) - e)
            out.append(([(d, e), (g, (e + hg) / 2), (d, hd)], "ouvrant"))
            s = 0.03 if d > g else -0.03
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
