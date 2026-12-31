# -*- coding: utf-8 -*-
"""Réglages et gestes de la fenêtre « Céramiques et verres », sans Rhino. Calcul des pièces : terre_plan.py."""
from __future__ import division, print_function, absolute_import
import terre_plan as C

RUBRIQUES = [(u"Vases et jarres", ("vase_epaule", "vase_boule", "vase_cylindre", "vase_poire", "vase_sol", "soliflore", "cruche", "vase_verre")),
             (u"À table", ("bol", "bol_large", "coupe", "assiette", "tasse", "pichet", "pot_couvert", "bouteille", "carafe", "verre_eau", "verre_pied")),
             (u"Lumière", ("bougeoir", "pied_lampe", "photophore"))]
PROFIL = ("hauteur", "pied", "panse", "z_panse", "col", "z_col", "levre")
MODELES = [(c, C.NOMS[c]) for _r, cs in RUBRIQUES for c in cs]


def _vers_part(v, h):
    """Hauteur mesurée depuis le pied -> part de la partie creuse (la jambe d'un verre n'en est pas)."""
    z0 = v["jambe"] * v["hauteur"]
    return (float(h) - z0) / max(1e-6, v["hauteur"] - z0)


def hauteur_de(v, part):
    z0 = v["jambe"] * v["hauteur"]
    return z0 + part * (v["hauteur"] - z0)


ARRONDI = 1e-3        # la fenêtre arrondit ce qu'elle affiche : en dessous, ce n'est pas une demande


def completer(v, change=""):
    """Un objet posé ou une fenêtre qui s'ouvre n'ont que les réglages affichés : les parts (z_panse, z_col, jambe) et le fond plein n'y sont pas.
    On les reprend du profil, dernier état d'accord, sinon du modèle. Une hauteur affichée qui ne correspond
    plus au profil a été demandée (pose par script) : elle gagne."""
    v = dict(v)
    if v.get("modele") not in C.NOMS:
        return v
    m = C.valeurs(v["modele"])
    p = dict((k, m[k]) for k in PROFIL + ("jambe",))
    p.update(v.get("profil") or {})
    for k, x in (("plein", m["plein"]), ("hauteur", p["hauteur"]), ("jambe", p["jambe"]), ("z_panse", p["z_panse"]), ("z_col", p["z_col"])):
        v.setdefault(k, x)
    if change in ("", "hauteur"):
        demande = lambda k, x: v.get(k) is not None and abs(float(v[k]) - x) > ARRONDI
        if demande("h_jambe", p["jambe"] * p["hauteur"]):
            v["jambe"] = float(v["h_jambe"]) / v["hauteur"]
        for k in ("panse", "col"):
            if demande("h_" + k, hauteur_de(p, p["z_" + k])):
                v["z_" + k] = _vers_part(v, v["h_" + k])
    return v


def accorder(v, change=""):
    """Réglages remis d'accord après un changement. h_panse, h_col et h_jambe : les parts de terre_plan, en mètres."""
    v = completer(v, change)
    if change == "modele":
        v.update((k, x) for k, x in C.valeurs(v["modele"]).items() if k != "graine")
    elif change == "profil":
        v.update((k, v["profil"][k]) for k in PROFIL if k in v["profil"])
    elif change in ("h_panse", "h_col"):
        v["z_" + change[2:]] = _vers_part(v, v[change])
    elif change == "h_jambe":
        v["jambe"] = float(v["h_jambe"]) / v["hauteur"]
    if change in ("h_panse", "z_panse"):                 # une panse montée pousse le col, elle ne s'arrête pas dessous
        v["z_panse"] = min(0.93, v["z_panse"])
        v["z_col"] = max(v["z_col"], v["z_panse"] + 0.04)
    if change in ("h_col",):
        v["z_col"] = max(v["z_col"], 0.10)
        v["z_panse"] = min(v["z_panse"], v["z_col"] - 0.04)
    v = C.accorder(v)
    v.update(h_panse=hauteur_de(v, v["z_panse"]), h_col=hauteur_de(v, v["z_col"]), h_jambe=v["jambe"] * v["hauteur"], graine=max(1, int(v.get("graine") or 1)))
    v["profil"] = dict((k, v[k]) for k in PROFIL + ("jambe",))
    if v["couvercle"] and v["bec"]:                      # un couvercle ne ferme pas une lèvre tirée en bec
        v["bec" if change != "bec" else "couvercle"] = 0
    return v


def sans_effet(v):
    non = set()
    if not v["jambe"]:
        non.add("h_jambe")
    else:
        non.add("talon")
        non.add("anse")
    if not v["couvercle"]:
        non.add("bouton")
    if v["matiere"] in C.VERRES:
        non.add("coulure")
    if not v["irregularites"] and not v["coulure"]:
        non.add("graine")
    return non


def poignees(p):
    """[(nom, rayon, hauteur)] du profil : pied, panse, col, lèvre."""
    return [("pied", p["pied"] / 2.0, 0.0), ("panse", p["panse"] / 2.0, hauteur_de(p, p["z_panse"])), ("col", p["col"] / 2.0, hauteur_de(p, p["z_col"])),
            ("levre", p["levre"] / 2.0, p["hauteur"])]


def tirer(p, nom, r, z):
    """Le point nom amené en (r, z) : le pied reste au sol, la lèvre emporte la hauteur, la panse et le col glissent l'un sous l'autre."""
    q = dict(p)
    borne = lambda k, x: min(C.REGLAGES[k][2], max(C.REGLAGES[k][1], x))
    q[nom] = borne(nom, 2.0 * abs(r))
    if nom == "levre":
        q["hauteur"] = borne("hauteur", z)
    elif nom in ("panse", "col"):
        a = _vers_part(q, z)
        q["z_" + nom] = min(q["z_col"] - 0.04, max(0.05, a)) if nom == "panse" else min(0.985, max(q["z_panse"] + 0.04, a))
    return q


def a_la_taille(cle, A, H, graine=1):
    """Le modèle à cette largeur et cette hauteur hors tout, pour une disposition."""
    v = C.valeurs(cle)
    a0, _b, h0 = C.taille(v)
    if H and abs(H - h0) > 1e-4:
        v["hauteur"] *= H / h0
        v["talon"] *= H / h0
    if A and abs(A - a0) > 1e-4:
        for k in ("pied", "panse", "col", "levre"):
            v[k] *= A / a0
    return accorder(dict(v, modele=cle, graine=graine))
