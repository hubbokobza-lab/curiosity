# -*- coding: utf-8 -*-
"""Céramiques et verres : pièces creuses tournées, posées en un point ou par une disposition (DISPOSABLES).

Calcul : terre_plan.py, réglages : terre_edit.py, dessin de la fenêtre : gdl_terre_options.py. Matières : gdl_matieres (d'après terre_plan.MATIERES).
Note : docs/generateur-ceramiques.md. Essai : tools/test_terre.py."""
from __future__ import division, print_function, absolute_import
import gdl_core as core
import gdl_matieres as MA
import gdl_teintes
import gdl_terre_options as O
import gdl_tour_bloc
import terre_edit as E
import terre_plan as C

ID, PREFIX, VERSION, CATEGORIE = "TERRE", "TERRE:", "1", u"Céramiques et verres"
TEINTE = gdl_teintes.Table(dict((m[0], m[2] or (MA.VERRE_FUME if m[0] == "verre_fume" else MA.VERRE)) for m in C.MATIERES), "email")
COULURE = gdl_teintes.Table(dict((c[0], c[2]) for c in C.COULURES), "email")


def build(v, finesse="complet"):
    v = E.accorder(v)
    if v["matiere"] in C.VERRES:
        v["coulure"] = ""
    if v["jambe"]:
        v["anse"] = ""
    out = []
    for nom, S, F in C.morceaux(v, finesse):
        rgb = COULURE[v["coulure"]] if nom == "coulure" else TEINTE.get(v["matiere"], TEINTE["terre"])
        out.append((gdl_tour_bloc._maillage(S, F, rgb), rgb, nom))
    return out


def _tabs(v):
    P, lim = core.P, C.REGLAGES
    d = lambda k: P(k, lim[k][0], "length", v[k], lim[k][1], lim[k][2])
    profil = P("profil", u"Les points bleus se tirent à la souris (diamètres en cm)", "widget", v["profil"], options=lambda dlg, p, x: O.Profil().configurer(dlg, x))
    profil.pleine_ligne = True
    H = lim["hauteur"][2]
    return [
        (u"Forme", [profil, d("hauteur"), d("pied"), d("talon"), P("h_jambe", u"Hauteur de la jambe", "length", v["h_jambe"], 0.0, H), d("panse"),
                    P("h_panse", u"Hauteur de la panse", "length", v["h_panse"], 0.0, H), d("col"), P("h_col", u"Hauteur du col", "length", v["h_col"], 0.0, H), d("levre"),
                    d("epaisseur")]),
        (u"Ajouts", [P("anse", u"Anse", "choice", v["anse"], options=C.ANSES), P("bec", u"Bec verseur", "bool", v["bec"]),
                     P("couvercle", u"Couvercle", "bool", v["couvercle"]), P("bouton", u"Bouton du couvercle", "bool", v["bouton"])]),
        (u"Matière", [gdl_teintes.marquer(P("matiere", u"Matière", "choice", v["matiere"], options=[(m[0], m[1]) for m in C.MATIERES]), TEINTE),
                      gdl_teintes.marquer(P("coulure", u"Coulure", "choice", v["coulure"], options=[(c[0], c[1]) for c in C.COULURES]), COULURE),
                      P("irregularites", u"Irrégularités de tournage (0 : aucune, 1 : fortes)", "real", v["irregularites"], 0.0, 1.0),
                      P("graine", u"Variante", "int", v["graine"], 1, 999)]),
    ]


def habillage(s):
    noms = dict((t, [p.name for p in ps]) for t, ps in s["tabs"])
    return {"dessus": ("modele",), "sans_effet": E.sans_effet, "hauteur": 540,
            "onglets": [(u"Forme", "forme", [("", noms[u"Forme"])]), (u"Ajouts", "elements", [("", noms[u"Ajouts"])]), (u"Matière", "aspect", [("", noms[u"Matière"])])]}


def changer_type(avant, v):
    """« Changer de type… » : le nouveau modèle en entier ; la variante reste."""
    return E.accorder(dict(v, graine=avant.get("graine")), "modele")


def spec(modele=None):
    v = E.accorder({"modele": modele or "vase_epaule", "graine": 1}, "modele")
    return {"id": ID, "name": u"Céramique ou verre", "dialog_title": CATEGORIE, "general": [core.P("modele", u"Partir de", "choice", v["modele"], options=E.MODELES)],
            "tabs": _tabs(v), "constrain": E.accorder, "build": build, "habiller": MA.habiller, "habillage": habillage, "changer_type": changer_type,
            "invite_point": u"Où poser la pièce (centre du pied)", "version": VERSION, "meta": {"source": u"Générateur Céramiques et verres de Curiosity"}}


def familles():
    return {CATEGORIE: dict((r, [(C.NOMS[c], PREFIX + c, None, "Essentiel", u"Générateurs") for c in cs]) for r, cs in E.RUBRIQUES)}


# ----------------------------------------------------------------------------
# Dispositions (gdl_disposer)
# ----------------------------------------------------------------------------
def dessiner(dims, reglages):
    return build(E.a_la_taille(reglages["modele"], dims.get("A"), dims.get("ZZYZX"), 1 + int(reglages.get("variante") or 0)), "intermediaire")


DISPOSABLES = [{"nom": C.NOMS[c], "objet": dessiner, "tailles": [tuple(round(x, 4) for x in C.taille(C.valeurs(c)))], "reglages": {"modele": c},
                "libelle": C.NOMS[c], "famille": CATEGORIE} for c, _n in E.MODELES]
