# -*- coding: utf-8 -*-
"""
Escalier : objet paramétrique de Curiosity (catégorie Escaliers du sélecteur).

La bibliothèque Archicad n'a pas d'escalier complet : l'outil Escalier assemble des composants
(marche, contremarche, limon...) en leur passant sa géométrie. Ici, le plan des marches est calculé
par escalier_plan.py (hauteur à monter, largeur, giron, Blondel, forme) ou escalier_tremie.py (dans un
rectangle), ce qui le porte par escalier_construction.py (paillasse, pierre, massif, voûtes, limon, rampe, perron), et la
géométrie est construite ici avec RhinoCommon. Règles, sources et limites : docs/generateur-escalier.md.
Mains courantes et garde-corps à barreaux : escalier_mains.py.
"""
from __future__ import division, print_function, absolute_import
import math, importlib
import Rhino.Geometry as rg
import gdl_catalogue
import gdl_core as core
import gdl_teintes
from gdl_core import P
import escalier_plan as ep
import escalier_retour as er
import escalier_arret as ea
import escalier_construction as ec
import escalier_tremie as et
import escalier_mains as em
import escalier_fiche as fiche
import escalier_habillage as habits
for _m in (ep, ec, em, et, fiche):
    (getattr(importlib, "reload", None) or reload)(_m)  # noqa: F821 (IronPython 2.7) : suit les modifications

pt = rg.Point3d
BETON, LIMONS = ec.BETON, ec.LIMONS

FORMES_TYPES = [f for f in ep.FORMES if f[0] not in (ep.COURBE, ep.TREMIE)] + [(ep.PERRON, "Perron")]   # la courbe et la trémie ont leur fenêtre
LIMITES = ("Non traités : palier au milieu d'une ligne de foulée (les tournants sont balancés), forme du plancher "
           "d'arrivée, calcul de structure")


def _texte(nom, libelle, lignes):
    """Texte calculé, sur toute la largeur et sur plusieurs lignes ; ne se saisit pas."""
    def fabrique(dlg, _p, v):
        import Eto.Forms as ef
        import Eto.Drawing as ed

        class Texte(ef.Panel):
            def definir(self, v):
                if self.zone.Text != (v or ""):
                    self.zone.Text = v or ""

            def valeur(self):
                return None        # affichage seul

            def actualiser(self, vals):
                pass

        c = Texte()
        c.zone = ef.TextArea()
        c.zone.ReadOnly = True
        c.zone.Wrap = True
        c.zone.Size = ed.Size(424, 17 * lignes + 8)
        c.Content = c.zone
        c.definir(v)
        return c
    p = P(nom, libelle, "widget", "", options=fabrique)
    p.pleine_ligne = True
    return p


VERIF = _texte("verif", "Résultat (calculé)", 6)
DALLE = P("dalle", "Épaisseur du plancher d'arrivée", "length", 0.20, 0.0, 1.0)
# Détail du contrôle : ce qui n'est pas respecté, ce qui l'est, et ce que l'outil ne dessine pas.
FICHE = _texte("fiche", "Règlement choisi, point par point (calculé)", 22)
MESURE = core.avance(P("mesure_giron", "Parties communes : où mesurer le giron d'un tournant", "choice", ep.MESURE_DEFAUT, options=ep.MESURES))

# Réglages qui n'ont d'effet que pour certaines constructions : repliés pour les autres.
_BRUT = (ec.BETON, ec.CREMAILLERE)
_PIERRE = (ec.PIERRE, ec.MASSIF)
SERT_A = {
    "ep_paillasse": _BRUT, "ep_marche": ec.RAPPORTEES, "nez": ec.AVEC_NEZ, "contremarches": ec.RAPPORTEES, "ep_contremarche": ec.RAPPORTEES,
    "h_limon": (LIMONS,), "ep_limon": (LIMONS,), "nb_cremailleres": (ec.CREMAILLERE,), "l_cremaillere": (ec.CREMAILLERE,),
    "sous_face": (ec.PIERRE,), "recouvrement": _PIERRE, "ep_talon": (ec.PIERRE,), "ep_dalle": (ec.PIERRE,), "encastrement": _PIERRE, "deux_murs": _PIERRE,
    "ep_voute": ec.VOUTES, "enduit": ec.VOUTES, "ep_enduit": ec.VOUTES, "retrait_voute": ec.VOUTES, "fleche_mur": (ec.ALGERIENNE,), "fleche_angle": (ec.ALGERIENNE,), "fleche_berceau": (ec.BERCEAU,),
}
DECRIT = {
    ec.BETON: "Dalle pliée. L'épaisseur se mesure d'équerre à la pente, sous l'angle rentrant des marches : 10 cm au moins, 12 à 15 courants. Sous les marches tournantes, la sous-face est lissée entre le côté jour et le mur.",
    ec.CREMAILLERE: "Une ou deux nervures en béton découpées au profil des marches ; les marches débordent de part et d'autre.",
    ec.LIMONS: "Deux limons droits, marches et contremarches minces.",
    ec.PIERRE: "Un bloc par marche, posé sur le précédent. Dessous délardé (suit la pente), à ressauts, ou dalles en porte-à-faux.",
    ec.MASSIF: "Marches en pierre sur une maçonnerie pleine jusqu'au sol. Surtout dehors.",
    ec.SARRASINE: "Voûte mince en brique, continue, qui tourne avec l'escalier. Sous-face droite en travers.",
    ec.ALGERIENNE: "Voûte mince en brique, continue. Haute côté jour, elle retombe vers le mur, davantage dans les angles.",
    ec.CATALANE: "Un demi-berceau en brique par volée : cintré dans la longueur, droit en travers ; le palier est pris dans la voûte.",
    ec.BERCEAU: "Berceau rampant entre le noyau et le mur, comme une vis de Saint-Gilles. Demande un appui des deux côtés.",
}


def sans_effet(v):
    """Réglages sans effet pour la forme et la construction choisies : la fenêtre replie leurs lignes."""
    s, perron, sans = v.get("retenue") or v.get("structure"), v.get("forme") == ep.PERRON, []
    for nom, pour in SERT_A.items():
        if s not in pour or (perron and nom != "recouvrement"):
            sans.append(nom)
    f = v.get("sous_face")
    if s == ec.PIERRE:
        sans += {ec.DALLES: ["recouvrement", "ep_talon", "deux_murs"], ec.RESSAUTS: ["ep_talon", "ep_dalle"]}.get(f, ["ep_dalle"])
    if not v.get("contremarches"):
        sans.append("ep_contremarche")
    if v.get("enduit") == ec.APPARENTE:
        sans.append("ep_enduit")
    if s == LIMONS or perron:
        sans += ["limon", "rampe"]
    if s == LIMONS or perron or v.get("limon") == ec.AUCUN:
        sans += ["l_limon", "retombee"]
    if s != LIMONS and (perron or v.get("limon") == ec.AUCUN):
        sans.append("d_limon")
    if s == LIMONS or perron or v.get("rampe") == ec.AUCUN:
        sans += ["ep_rampe", "h_rampe", "chaperon", "pilier", "echiffre", "debord", "forme_debord"]
    elif v.get("echiffre") or s == ec.MASSIF:                # la rampe descend au sol
        sans += ["debord", "forme_debord"]
    if not perron:
        sans.append("montees")
    else:
        sans += ["structure", "nb_avant", "jour", "cote_jour"] + (["long_palier", "palier_auto"] if v.get("montees") in (ec.PANS, ec.COURBE) else [])
    if v.get("forme") in (ep.DROIT, ep.PERRON):
        sans += ["nb_avant", "sens"]
    if v.get("forme") not in (ep.PALIER, ep.DEMI, ep.PERRON):
        sans += ["long_palier", "palier_auto"]
    if v.get("forme") != ep.DEMI:
        sans.append("jour")
    if v.get("forme") != ep.QUART_BALANCE:
        sans += ["trace_quart", "nb_balancees"]
    elif v.get("trace_quart") == ep.BALANCE:
        sans.append("nb_balancees")
    if v.get("_foulee"):
        if v.get("longueur") != ea.ARRIVE:
            sans += ["note_longueur", "arret", "excedent", "pas_vise", "giron_vise"]
        elif not v.get("_arret"):                                        # la courbe est occupée entière
            sans += ["arret"] + ([] if v.get("excedent", ea.LIBRE) != ea.LIBRE else ["excedent"])
        elif v["_arret"][2] != ea.LIBRE:
            sans.append("arret")
        if v.get("giron_vise"):
            sans.append("pas_vise")
    if v.get("balancement") == ep.CONTINU:
        sans += ["giron_min", "nb_balancement"]
    if not v.get("mur_jour") and v.get("type_retenu") != et.DEMI_FUT:
        sans.append("ep_mur_jour")
    mains = [v.get("mc_jour"), v.get("mc_mur")]
    if perron:
        sans += ["mc_jour", "mc_mur"]
    if perron or mains == [em.AUCUNE] * 2:
        sans += ["h_mc", "d_mc", "prolonge", "deg_mc", "ec_mc", "vide_gc", "c_garde"]
        if "h_rampe" in sans:
            sans += ["ligne_gc", "note_ligne"]
    if not em.tourne(v):
        sans += ["retour", "decalage"]
    elif v.get("forme") not in (ep.QUART, ep.DEMI) or v.get("retour") == er.ANCIEN:
        sans.append("decalage")
    else:
        maconnee = s != LIMONS and v.get("rampe") != ec.AUCUN
        if em.MURALE not in mains and not maconnee and not v.get("mur_jour") and v.get("type_retenu") != et.DEMI_FUT:
            sans += ["deg_mc", "ec_mc"]
        if em.GC not in mains:
            sans.append("vide_gc")
    if v.get("forme") == ep.TREMIE and "sens" in sans:
        sans.remove("sens")
    return set(sans)


def _noter_construction(v, res):
    """Note de l'onglet Construction, et phrase à ajouter au résultat quand la construction choisie est impossible ici."""
    v["retenue"] = ec.MASSIF if res.get("perron") else ec.retenue(v, res)
    if res.get("perron"):
        v["note_construction"] = "Un perron est fait de marches en pierre qui se recouvrent, sur un massif plein."
        return []
    s = v.get("structure", BETON)
    note, r = DECRIT[v["retenue"]], ec.raison(s, res)
    for k, _lab in ec.CONSTRUCTIONS:
        if k != s and ec.raison(k, res):
            note += "\nIndisponible ici : %s (%s)." % (ec.NOM[k][0].lower() + ec.NOM[k][1:], ec.raison(k, res))
    v["note_construction"] = note
    out = ["%s impossible ici : %s. Dessiné : %s." % (ec.NOM[s], r, ec.NOM[v["retenue"]].lower())] if r else []
    if v["retenue"] in ec.VOUTES:
        e, t = v.get("ep_voute", D["ep_voute"]), ec.ep_enduit(dict(v, structure=v["retenue"]))
        out.append("Voûte : %s de brique et %s d'enduit au plâtre, soit %s." % (ep._cm(e), ep._cm(t), ep._cm(e + t)) if t else "Voûte : %s de brique apparente." % ep._cm(e))
    return out


NOTE = _texte("note_construction", "La construction choisie", 5)
D = ec.DEFAUTS

GENERAL = [
    P("forme", "Forme", "choice", ep.DROIT, options=FORMES_TYPES),
    P("sens", "Sens du tournant", "choice", ep.GAUCHE, options=[(ep.GAUCHE, "À gauche"), (ep.DROITE, "À droite")]),
    P("hauteur", "Hauteur à franchir (sol fini à sol fini)", "length", 2.80, 0.3, 12.0),
    P("largeur", "Largeur entre murs (emmarchement)", "length", 1.20, 0.5, 4.0),
    P("structure", "Construction", "choice", BETON, options=ec.CONSTRUCTIONS),
    P("enduit", "Sous-face des voûtes en brique", "choice", ec.PLATRE, options=[(ec.PLATRE, "Enduite au plâtre"), (ec.APPARENTE, "Brique apparente")]),
    P("nb_hauteurs", "Nombre de hauteurs de marche", "int", 17, 2, 80),
    P("h_marche", "Hauteur de marche", "length", 0.165, 0.10, 0.25),
    P("giron", "Giron", "length", 0.28, 0.15, 0.45),
    P("reglement", "Règlement", "choice", "collectif", options=[(k, lab) for k, lab, _r in ep.REGLES]),
    P("blondel", "Giron selon Blondel (2h + g = 63 cm)", "bool", 0),
    VERIF,
]

TABS = [
    ("Forme", [
        P("nb_avant", "Marches avant le palier ou le tournant (0 = moitié)", "int", 0, 0, 60),
        P("trace_quart", "Quart tournant", "choice", ep.BALANCE, options=ep.TRACES),
        P("palier_auto", "Palier : comme la largeur de l'escalier", "bool", 1),
        P("long_palier", "Longueur du palier", "length", 1.20, 0.3, 6.0),
        P("jour", "Jour (demi-tournant)", "length", 0.10, 0.0, 2.0),
        P("nb_balancees", "Marches rayonnantes (quart tournant)", "int", 3, 2, 8),
        P("montees", "Perron", "choice", ec.UNE, options=ec.MONTEES),
        DALLE,
        MESURE,
    ]),
    ("Construction", [
        NOTE,
        P("sous_face", "Marches en pierre", "choice", ec.DELARDEE,
          options=[(ec.DELARDEE, "Dessous délardé, suivant la pente"), (ec.RESSAUTS, "Section rectangulaire, dessous à ressauts"),
                   (ec.DALLES, "Dalles en porte-à-faux")]),
        P("ep_paillasse", "Paillasse et palier : épaisseur (d'équerre à la pente)", "length", D["ep_paillasse"], 0.08, 0.5),
        P("ep_voute", "Voûte en brique : épaisseur (sans l'enduit)", "length", D["ep_voute"], 0.04, 0.30),
        P("ep_enduit", "Enduit au plâtre : épaisseur", "length", D["ep_enduit"], 0.005, 0.05),
        core.avance(P("ep_marche", "Marche rapportée : épaisseur", "length", D["ep_marche"], 0.01, 0.12)),
        core.avance(P("nez", "Débord du nez de marche", "length", D["nez"], 0.0, 0.08)),
        core.avance(P("contremarches", "Contremarches", "bool", 1)),
        core.avance(P("ep_contremarche", "Contremarche : épaisseur", "length", D["ep_contremarche"], 0.005, 0.06)),
        core.avance(P("recouvrement", "Pierre : recouvrement d'une marche sur l'autre", "length", D["recouvrement"], 0.01, 0.10)),
        core.avance(P("ep_talon", "Pierre délardée : épaisseur sous l'angle rentrant", "length", D["ep_talon"], 0.04, 0.30)),
        core.avance(P("ep_dalle", "Dalle en porte-à-faux : épaisseur", "length", D["ep_dalle"], 0.05, 0.20)),
        core.avance(P("encastrement", "Pierre : prise dans le mur (0 = au nu ; 15 à 20 cm en général)", "length", D["encastrement"], 0.0, 0.30)),
        core.avance(P("deux_murs", "Pierre : prise dans les deux murs", "bool", 0)),
        core.avance(P("fleche_mur", "Voûte algérienne : retombée vers le mur", "length", D["fleche_mur"], 0.0, 0.40)),
        core.avance(P("fleche_angle", "Voûte algérienne : retombée dans les angles", "length", D["fleche_angle"], 0.0, 0.60)),
        core.avance(P("fleche_berceau", "Vis sur voûte : cintre (1 = plein cintre)", "real", D["fleche_berceau"], 0.1, 1.0)),
        core.avance(P("retrait_voute", "Voûte : débord des marches côté jour", "length", D["retrait_voute"], 0.0, 0.10)),
        core.avance(P("nb_cremailleres", "Crémaillères", "int", 1, 1, 2)),
        core.avance(P("l_cremaillere", "Crémaillère : largeur", "length", D["l_cremaillere"], 0.10, 0.60)),
        core.avance(P("h_limon", "Limons : hauteur (perpendiculaire)", "length", 0.30, 0.1, 0.6)),
        core.avance(P("ep_limon", "Limons : épaisseur", "length", 0.05, 0.01, 0.2)),
        core.avance(P("cote_jour", "Côté jour", "choice", "auto", options=[("auto", "Le plus court (à gauche d'une volée droite)"), ("gauche", "À gauche en montant"), ("droite", "À droite en montant")])),
    ]),
    ("Limon et rampe", [
        P("limon", "Limon en pierre ou en béton", "choice", ec.AUCUN, options=[(ec.AUCUN, "Sans"), (ec.JOUR, "Côté jour"), (ec.DEUX, "Des deux côtés")]),
        P("rampe", "Rampe d'appui maçonnée", "choice", ec.AUCUN, options=[(ec.AUCUN, "Sans"), (ec.JOUR, "Côté jour"), (ec.DEUX, "Des deux côtés")]),
        P("chaperon", "Chaperon de la rampe", "choice", ec.RAMPANT, options=[(ec.RAMPANT, "Rampant, plat"), (ec.ARRONDI, "Rampant, arrondi"), (ec.REDANS, "À redans")]),
        P("echiffre", "Mur d'échiffre jusqu'au sol, sous la rampe", "bool", 0),
        P("debord", "Rampe : débord sous l'escalier", "length", D["debord"], 0.0, 0.6),
        P("forme_debord", "Rampe : forme du dessous", "choice", D["forme_debord"],
          options=[(ec.SUIVI, "En prolongement : parallèle à la sous-face"), (ec.TENDU, "Droit : une seule ligne, sans suivre la sous-face")]),
        core.avance(P("l_limon", "Limon : épaisseur", "length", D["l_limon"], 0.08, 0.40)),
        core.avance(P("d_limon", "Limon au-dessus des nez de marche", "length", D["d_limon"], 0.0, 0.3)),
        core.avance(P("retombee", "Limon : retombée sous la sous-face", "length", D["retombee"], 0.0, 0.4)),
        core.avance(P("ep_rampe", "Rampe : épaisseur", "length", D["ep_rampe"], 0.08, 0.40)),
        core.avance(P("h_rampe", "Rampe : hauteur minimale au-dessus des nez (1 m au moins sur palier)", "length", D["h_rampe"], 0.30, 1.30)),
        core.avance(P("pilier", "Pilier de départ", "bool", 1)),
    ]),
    ("Mains courantes", [
        P("ligne_gc", "Ligne du garde-corps", "choice", ec.TENDUE, options=ec.LIGNES),
        _texte("note_ligne", "Hauteurs au-dessus des nez de marche (calculé)", 4),
        P("retour", "Retournement côté jour", "choice", er.AUTO, options=er.CHOIX),
        P("decalage", "Décalage de la seconde volée (0 = au plus juste)", "length", 0.0, 0.0, 0.45),
        P("mc_jour", "Main courante côté jour", "choice", em.GC, options=em.MODES),
        P("mc_mur", "Main courante côté mur", "choice", em.MURALE, options=em.MODES),
        P("h_mc", "Hauteur au-dessus des nez de marche", "length", 0.90, 0.60, 1.30),
        P("prolonge", "Prolongée en bas et en haut", "choice", em.AUTO, options=em.PROLONGES),
        core.avance(P("d_mc", "Main courante : diamètre", "length", em.DEFAUTS["d_mc"], 0.02, 0.10)),
        core.avance(P("deg_mc", "Main courante au mur : vide entre elle et le mur", "length", em.DEFAUTS["deg_mc"], 0.02, 0.15)),
        core.avance(P("ec_mc", "Main courante au mur : entraxe des supports, au plus", "length", em.DEFAUTS["ec_mc"], 0.30, 2.00)),
        core.avance(P("vide_gc", "Garde-corps : vide entre barreaux, au plus", "length", em.DEFAUTS["vide_gc"], 0.03, 0.30)),
    ]),
    ("Règlement", [FICHE]),
    ("Représentation", [
        P("foulee", "Ligne de foulée (calque GDL Encombrement)", "bool", 1),
        P("matiere", "Pierre, brique, plâtre : teintes de la construction", "bool", 1),
        P("c_marches", "Marches et paliers", "color", [196, 160, 112]),
        P("c_structure", "Structure (béton, limons)", "color", [182, 180, 175]),
        P("c_garde", "Mains courantes et garde-corps", "color", [58, 60, 64]),
    ]),
    ("Description", [
        P("gs_list_note", "Note/Remarques", "string", ""),
        P("gs_list_location", "Emplacement", "string", ""),
    ]),
]


def constrain(v, changed=""):
    """Hauteur de marche et nombre de hauteurs se répondent ; giron de Blondel ; valeurs calculées."""
    if v.get("forme") == ep.TREMIE:
        return _constrain_tremie(v, changed)
    garde = ("hauteur", "h_marche", "giron", "largeur", "long_palier")
    if changed == "forme" and v.get("forme") != ep.PERRON and v.get("_etage"):      # retour du perron à l'escalier
        v.update(v.pop("_etage"))
    if v.get("forme") == ep.PERRON and changed == "forme" and v["hauteur"] > 1.5:   # d'un étage à un perron
        v["_etage"] = dict((k, v[k]) for k in garde)
        v.update(hauteur=0.75, h_marche=0.15, giron=0.33, largeur=max(1.60, v["largeur"]), long_palier=max(1.40, v["long_palier"]))
    H = max(float(v["hauteur"]), 0.3)
    v["hauteur"] = H
    r = ep.regle(v.get("reglement", "libre"))
    courbe = bool(v.get("_foulee"))
    if courbe:
        L = ep._cumul(ep._nettoie(v["_foulee"]))[-1]
        v["longueur_foulee"] = round(L, 4)
        if v.get("longueur") != ea.ARRIVE:                               # l'arrêt du calcul précédent ne compte plus
            v["_arret"] = None
    _suivre_palier(v, changed)
    if changed == "reglement":
        ep.adapter(v, courbe)
        _suivre_palier(v, "")
    arret = None
    if courbe and v.get("longueur") == ea.ARRIVE:                        # les marches d'abord, la longueur en découle
        if changed in ("nb_hauteurs", "h_marche"):                       # un nombre voulu n'est plus proposé
            v["nb_auto"] = 0
        voulu = None if v.get("nb_auto", 1) else max(2, int(v["nb_hauteurs"]) if changed != "h_marche" else ep.nombre_hauteurs(H, float(v["h_marche"])))
        arret = ea.choisir(v, voulu)
        n = arret["n"]
    elif changed == "nb_hauteurs":
        n = max(2, int(v["nb_hauteurs"]))
    elif courbe and v.get("nb_auto", 1) and changed != "h_marche":
        n = ep.nombre_blondel(H, ep.longueur_utile(v), r["hmax"] if r else 0.25, gmin=r["gmin"] if r else 0.0,
                              gmax=r["gmax"] if r and r["gmax"] else 1.0)
    else:
        n = ep.nombre_hauteurs(H, float(v["h_marche"]))
        if r and float(v["h_marche"]) <= r["hmax"] + ep.TOL:   # une hauteur conforme le reste ; une hauteur hors règle, voulue, est gardée
            n = max(n, int(math.ceil(H / r["hmax"] - 1e-9)))
    h = H / n
    v["nb_hauteurs"], v["h_marche"] = n, round(h, 5)
    # volée plus longue que l'usage ne l'admet : un palier est proposé au moment où elle le devient, pas imposé ensuite
    palier = ep.palier_propose(v, n) if changed in ("reglement", "hauteur", "nb_hauteurs", "h_marche") and not courbe else None
    if courbe:
        v["_arret"], v["note_longueur"] = (arret["arret"], arret["phrase"] or "Toute la courbe est occupée.") if arret else (None, "")
    if arret:
        v["giron"] = round(arret["giron"], 4)
    elif courbe:   # le giron découle de la longueur de la ligne de foulée
        v["giron"] = round(ep.longueur_utile(v) / max(1, n - 1), 4)
    elif v.get("blondel"):
        g = max(0.15, 0.63 - 2 * h)
        if r:
            g = max(g, r["gmin"])
            if r["gmax"]:
                g = min(g, r["gmax"])
        v["giron"] = round(g, 4)
    v["info_blondel"] = round(2 * h + v["giron"], 4)
    if courbe and v.get("foulee_g", 0.0) > float(v["largeur"]) - 0.05:   # foulée hors de l'escalier : ramenée dedans
        v["foulee_g"] = round(float(v["largeur"]) - 0.05, 4)
    bloque = ep.bloquants(v) if courbe else []
    v["_bloque"] = " ; ".join(bloque)
    v["fiche"] = ""
    if bloque:   # pas d'escalier faux : la fenêtre dit pourquoi, la géométrie se réduit à la ligne de foulée
        v["verif"] = "IMPOSSIBLE : " + v["_bloque"] + "."
        return v
    if v.get("forme") not in (ep.DROIT, ep.PERRON) and not courbe:
        reste = n - 1 - (int(v["nb_balancees"]) if v.get("forme") == ep.QUART_BALANCE else 1)
        k = int(v["nb_avant"])
        if k and v.get("forme") != ep.QUART_BALANCE and reste >= 2 * ep.VOLEE_MINI:   # 3 marches de suite de chaque côté du palier
            k = max(ep.VOLEE_MINI, min(k, reste - ep.VOLEE_MINI))
        v["nb_avant"] = max(0, min(k, reste))
    res = ep.plan(v)
    xs = [p[0] for m in res["marches"] for p in ep.contour(m)] + [0.0]
    v["info_reculement"] = round(max(xs) - min(xs), 4)
    plus = [t for t in (res.get("forme_dessinee"), palier) if t] + _noter_construction(v, res) + (["Foulée de %s." % ep._m(res["longueur"])] + ([arret["phrase"]] if arret and arret["phrase"] else []) if courbe else [])
    dalle = float(v.get("dalle", 0.20))
    k, a, b = ep.tremie_a_prevoir(res, dalle)
    if a > 0 and not res.get("perron"):
        plus.append("Trémie à prévoir : %s x %s pour garder 2,00 m sous le plancher (marches qui passent dessous : %d)." % (ep._m(a), ep._m(b), k))
    ecarts = ep.alertes(v, res) + em.alertes(v, res)
    if courbe:
        e, ou = ep.echappee_propre(v, res)
        if e is not None and e < ep.ECHAPPEE - ep.TOL:
            ecarts.append({"nature": ep.METIER if r else ep.CONSEIL, "regle": "échappée", "mesure": e, "limite": ep.ECHAPPEE, "source": ep.FIB,
                           "texte": "on se cogne la tête %s : %s libres, 2,00 m au moins" % (ou, ep._m(e))})
        if any(x["nature"] in ep.BLOQUANTES for x in ecarts):
            plus = [ep.remede_ligne(v)] + plus
    v["verif"] = _resultat(v, res, ecarts, plus)
    _noter_ligne(v, res)
    v["fiche"] = fiche.fiche(v, res, ecarts)
    return v


def _suivre_palier(v, changed):
    """Le palier a la largeur de l'escalier et la suit, sauf si l'utilisateur a fixé sa longueur."""
    propose = v.get("_propose_long_palier")               # posée au dernier calcul : autre chose vient de l'utilisateur
    if changed == "long_palier" or (changed not in ("palier_auto", "forme") and v.get("palier_auto") and propose is not None
                                    and abs(v["long_palier"] - propose) > 6e-4):
        v["palier_auto"] = 0
    if v.get("palier_auto"):
        v["long_palier"] = round(ep.long_palier(v), 4)
    v["_propose_long_palier"] = v["long_palier"] if v.get("palier_auto") else None


def _noter_ligne(v, res):
    """Ce que la ligne du garde-corps donne vraiment, sous son réglage."""
    v["note_ligne"] = "\n".join(em.fourchettes(v, res) + em.retournement(v, res)) or "Ni rampe ni main courante."


def _resultat(v, res, ecarts, plus=()):
    """Texte de la fenêtre : les chiffres, puis conforme ou la règle en cause et sa source, puis les conseils."""
    mains = [c for c in (em.JOUR, em.MUR) if em.mode(v, res, c) != em.AUCUNE]
    out = ["%d hauteurs de %s, giron %s, 2h + g = %s, passage %s%s."
           % (res["n"], ep._cm(res["h"]), ep._cm(res["giron"]), ep._cm(2 * res["h"] + res["giron"]), ep._cm(res["largeur"] - ec.emprise(v)),
              ", dont %s entre mains courantes" % ep._cm(em.libre_net(v, res)) if mains else "")]
    dur = [x for x in ecarts if x["nature"] in ep.BLOQUANTES]
    doux = [x for x in ecarts if x["nature"] not in ep.BLOQUANTES]
    lab = [l for k, l, x in ep.REGLES if k == v.get("reglement") and x]
    if dur:
        out += ["À revoir : %s (%s)." % (x["texte"], x["source"]) for x in dur]
    else:
        out.append("Conforme aux règles contrôlées : %s." % lab[0] if lab else "Aucun contrôle du règlement.")
    out += ["Conseil : %s." % x["texte"] for x in doux]
    return "\n".join(out + list(plus))


def _constrain_tremie(v, changed=""):
    """Escalier dans une trémie : type, marches et passage proposés, sauf ceux que l'utilisateur a fixés."""
    for nom, auto in (("nb_hauteurs", "nb_auto"), ("largeur", "largeur_auto")):
        propose = v.get("_propose_" + nom)            # valeur proposée au dernier calcul : autre chose vient de l'utilisateur
        if changed == nom or (changed != auto and v.get(auto, 1) and propose is not None and abs(v[nom] - propose) > 6e-4):
            v[auto] = 0
    v["_bloque"] = v["verif"] = v["bilan"] = v["fiche"] = ""
    if not v.get("_tremie"):
        v["_bloque"] = "désignez d'abord le rectangle de la trémie"
    elif v["hauteur"] <= v.get("dalle", 0.20):
        v["_bloque"] = "la hauteur à franchir doit dépasser l'épaisseur du plancher"
    if v["_bloque"]:
        v["verif"] = "IMPOSSIBLE : %s." % v["_bloque"]
        return v
    v["tremie_a"], v["tremie_b"] = v["_tremie"]
    taille = "Trémie de %s x %s." % (ep._m(v["tremie_a"]), ep._m(v["tremie_b"]))
    v["bilan"] = et.bilan(v)
    try:
        res = ep.plan(v)
    except et.Impossible as ex:
        v["_bloque"] = str(ex)
        cage = " " + et.phrase_cage(v["type_tremie"], v) + "." if v.get("type_tremie", et.AUTO) != et.AUTO else ""
        v["verif"] = "%s\nIMPOSSIBLE : %s.%s" % (taille, v["_bloque"], cage)
        return v
    v["nb_hauteurs"], v["h_marche"], v["giron"] = res["n"], round(res["h"], 5), round(res["giron"], 4)
    v["largeur"] = round(res["largeur"], 4)
    v["type_retenu"] = res["type_tremie"]
    v["_propose_nb_hauteurs"] = res["n"] if v.get("nb_auto", 1) else None
    v["_propose_largeur"] = v["largeur"] if v.get("largeur_auto", 1) else None
    dehors = [x["texte"] for x in res["alertes"] if x["nature"] == ep.PLACE]
    if dehors:                                        # un escalier qui traverse le mur de la cage n'est pas posé
        v["_bloque"] = "%s : %s" % (et.NOM[res["type_tremie"]].lower(), dehors[0])
        v["verif"] = "%s\nIMPOSSIBLE : %s. %s." % (taille, v["_bloque"], et.phrase_cage(res["type_tremie"], v))
        return v
    ecarts = res["alertes"] + em.alertes(v, res)
    plus = _noter_construction(v, res) + ([] if res["passe"] else [et.phrase_cage(res["type_tremie"], v) + "."])
    v["verif"] = "%s : %s\n%s" % (et.NOM[res["type_tremie"]], taille[0].lower() + taille[1:], _resultat(v, res, ecarts, plus))
    _noter_ligne(v, res)
    v["fiche"] = fiche.fiche(v, res, ecarts)
    return v


# -- Géométrie ---------------------------------------------------------------------
def _sans_alignes(poly):
    """Retire les sommets alignés avec leurs voisins, y compris les allers-retours (pointe d'aire nulle
    au pivot d'un U sans jour) : sinon l'extrusion donne un solide ouvert."""
    pts = list(poly)
    change = True
    while change and len(pts) > 3:
        change = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if abs(cr) < 1e-9 or ep._dist(a, b) < 1e-5:
                pts.pop(i)
                change = True
                break
    return pts


def _prisme(poly2, z0, z1):
    """Prisme vertical d'un contour plan [(x, y)] entre z0 et z1."""
    propre = []
    for p in poly2:   # sommets confondus (marche balancée qui finit en pointe au pivot) : solide ouvert sinon
        if not propre or ep._dist(propre[-1], p) > 1e-5:
            propre.append(p)
    if len(propre) > 1 and ep._dist(propre[0], propre[-1]) <= 1e-5:
        propre.pop()
    poly2 = _sans_alignes(propre)
    if z1 - z0 < 1e-6 or len(poly2) < 3:
        return None
    return core.prism([pt(p[0], p[1], z0) for p in poly2], rg.Vector3d(0, 0, z1 - z0))


def _profil(o, u, w, pts_uz, larg):
    """Profil [(u, z)] dans le plan vertical passant par o (axe u), extrudé de larg selon w."""
    poly = [pt(o[0] + u[0] * a, o[1] + u[1] * a, z) for a, z in pts_uz]
    return core.prism(poly, rg.Vector3d(w[0] * larg, w[1] * larg, 0))


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dy) or 1.0
    return (dx / l, dy / l), l


def _volees(marches):
    """Groupes de marches droites consécutives de même direction."""
    out, cur = [], []
    for mc in marches:
        if mc["type"] == "marche" and cur and ep._dist(_unit(cur[-1]["av_g"], cur[-1]["ar_g"])[0],
                                                    _unit(mc["av_g"], mc["ar_g"])[0]) < 1e-6 \
                and ep._dist(cur[-1]["ar_g"], mc["av_g"]) < 1e-6:
            cur.append(mc)
            continue
        if cur:
            out.append(cur)
        cur = [mc] if mc["type"] == "marche" else []
    if cur:
        out.append(cur)
    return out


def _corps(faces):
    """Solide fait des faces d'escalier_construction : surfaces à points de contrôle, qui ont les mêmes points sur leurs bords
    communs, assemblées ; les faces planes voisines d'un même plan sont réunies."""
    import System
    L = []
    for G, du, dv in faces:
        P = System.Array[rg.Point3d]([pt(*p) for ligne in G for p in ligne])
        n = rg.NurbsSurface.CreateFromPoints(P, len(G), len(G[0]), du, dv)
        b = n.ToBrep() if n is not None else None
        if b is not None:
            L.append(b)
    J = rg.Brep.JoinBreps(System.Array[rg.Brep](L), core.TOL)
    if J is None or len(J) == 0:
        return None
    b = max(J, key=lambda x: x.Faces.Count)
    try:
        c = b.DuplicateBrep()
        if c.MergeCoplanarFaces(core.TOL) and c.IsSolid:
            b = c
    except Exception:
        pass
    return core._solid(b)


PIERRE_, PLATRE, BRIQUE, MOELLONS = [214, 203, 178], [236, 232, 224], [170, 104, 80], [176, 164, 142]


def _couleur(v, nom):
    """Couleur d'un réglage de teinte : la liste [r, v, b], ou celle d'une image."""
    genre, sens, defaut = {"c_marches": ("bois", None, [196, 160, 112]), "c_structure": ("pierre", None, [182, 180, 175]), "c_garde": ("metal", None, [58, 60, 64])}[nom]
    return list(gdl_teintes.rgb(v.get(nom) or defaut, genre, sens))


def _teintes(v, s):
    """Teinte de chaque rôle : celles des réglages, ou pierre, brique et enduit pour les constructions maçonnées."""
    cm, cs = _couleur(v, "c_marches"), _couleur(v, "c_structure")
    t = {"main": _couleur(v, "c_garde"), "marches": cm, "structure": cs, "remplissage": cs, "appui": cs, "chaperon": cs, "enduit": cs}
    if v.get("matiere", 1):
        t.update(chaperon=PIERRE_)
        if s in ec.VOUTES:
            t.update(marches=PIERRE_, structure=BRIQUE, remplissage=BRIQUE, enduit=PLATRE, appui=PLATRE)
        elif s in _PIERRE:
            t.update(marches=PIERRE_, structure=PIERRE_, remplissage=MOELLONS, appui=PIERRE_)
    return t


def _facettes(faces):
    """Le même volume en maillage, pour l'aperçu."""
    pts, Q = ec.maillage(faces)
    m = rg.Mesh()
    for p in pts:
        m.Vertices.Add(p[0], p[1], p[2])
    for a, b, c, d in Q:
        m.Faces.AddFace(a, b, c, d)
    m.Normals.ComputeNormals()
    return m


def _solides(volumes, teintes, apercu=False):
    out = []
    for x in volumes:
        g = _prisme(x["prisme"], x["z0"], x["z1"]) if "prisme" in x else (_facettes if apercu else _corps)(x["faces"])
        out.append((g, teintes[x["role"]], x["role"]))
    return out


def _beton(r, v, col):
    """Paillasse des volées droites : une dalle pliée par volée (profil extrudé), les paliers en dalle. La sous-face d'une volée
    file sous le palier où elle arrive jusqu'à rejoindre la sienne, et part du palier précédent à la même épaisseur."""
    h, g = r["h"], r["giron"]
    e = v["ep_paillasse"]
    a = math.atan2(h, g)
    E = e / math.cos(a)
    out = []
    M = r["marches"]
    for vol in _volees(M):
        m = len(vol)
        i = M.index(vol[0])
        avant = M[i - 1] if i > 0 else None
        apres = M[i + m] if i + m < len(M) else None
        d, _l = _unit(vol[0]["av_g"], vol[0]["ar_g"])
        w, W = _unit(vol[0]["av_g"], vol[0]["av_d"])
        zb = (vol[0]["niveau"] - 1) * h
        top = vol[-1]["niveau"] * h
        prof = [(0.0, zb)]
        for k in range(m):
            prof += [(k * g, zb + (k + 1) * h), ((k + 1) * g, zb + (k + 1) * h)]
        bout = m * g
        if apres is not None and apres["type"] == "palier" and top + h - e > 0:
            z = top + h - e                                # sous-face du palier
            bout = min((z - zb + E) * g / h, m * g + ep.mesure_palier(apres)[0])
            prof += [(m * g, z), (bout, z)]
        fin = zb - E + bout * h / g
        prof.append((bout, max(0.0, fin)))
        if avant is not None and avant["type"] == "palier" and zb - e >= 0:
            prof += [((E - e) * g / h, zb - e), (0.0, zb - e)]
        elif zb - E >= 0:
            prof.append((0.0, zb - E))
        else:
            u0 = (E - zb) * g / h
            if u0 < m * g:
                prof.append((u0, 0.0))
            prof.append((0.0, 0.0))
        clean = []
        for p in prof:
            if not clean or abs(clean[-1][0] - p[0]) > 1e-9 or abs(clean[-1][1] - p[1]) > 1e-9:
                clean.append(p)
        if abs(clean[0][0] - clean[-1][0]) < 1e-9 and abs(clean[0][1] - clean[-1][1]) < 1e-9:
            clean.pop()
        out.append((_profil(vol[0]["av_g"], d, w, clean, W), col, "structure"))
    for mc in M:
        if mc["type"] == "palier":
            z = mc["niveau"] * h
            out.append((_prisme(ep.contour(mc), max(0.0, z - e), z), col, "structure"))
    return out


def _clip_bas(poly):
    """Coupe un polygone [(s, z)] sous z = 0 (sol)."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if a[1] >= 0:
            out.append(a)
        if (a[1] >= 0) != (b[1] >= 0):
            t = a[1] / (a[1] - b[1])
            out.append((a[0] + t * (b[0] - a[0]), 0.0))
    return out


def _cote(r, cote, avance=0.05):
    """Points (x, y, z du nez) le long d'un côté de l'escalier, du départ à l'arrivée."""
    h = r["h"]
    pts = []
    marches = r["marches"]
    for idx, mc in enumerate(marches):
        z = mc["niveau"] * h
        side = mc[cote]
        der = idx == len(marches) - 1
        if mc["type"] == "palier":
            for p in side:
                pts.append((p[0], p[1], z))
            continue
        # marche : le nez à z, l'arrière au nez suivant (interpolé le long du côté)
        L = sum(ep._dist(side[i], side[i + 1]) for i in range(len(side) - 1)) or 1.0
        s = 0.0
        for i, p in enumerate(side):
            if i > 0:
                s += ep._dist(side[i - 1], p)
            if i == len(side) - 1 and not der:
                continue
            pts.append((p[0], p[1], z + h * s / L))
    if marches:
        mc = marches[0]
        a, b = mc[cote][0], mc[cote][1] if len(mc[cote]) > 1 else mc[cote][0]
        d, l = _unit(a, b)
        if l > 1e-9 and mc["type"] == "marche":   # pied du limon : juste devant le nez de la 1re marche
            pts.insert(0, (a[0] - d[0] * avance, a[1] - d[1] * avance, h - h * avance / l))
    return pts


def _limon(pts, cote, v, col):
    """Limon le long d'un côté (vers l'intérieur) : un prisme par tronçon droit de pente constante."""
    c, D, el = v["d_limon"], v["h_limon"], v["ep_limon"]
    # tronçons : regroupe les segments alignés et de même pente
    seg = []
    for a, b in zip(pts, pts[1:]):
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        if l < 1e-6:
            continue
        pente = (b[2] - a[2]) / l
        d = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
        if seg and seg[-1][1] == a and abs(seg[-1][2] - pente) < 1e-3 \
                and seg[-1][3][0] * d[0] + seg[-1][3][1] * d[1] > math.cos(math.radians(6)):
            # même pente, direction à moins de 6° du début du tronçon : un seul prisme sur la corde
            # (sur une courbe, sinon un prisme par sommet de la polyligne : des centaines de pièces)
            a0 = seg[-1][0]
            lc = math.hypot(b[0] - a0[0], b[1] - a0[1])
            seg[-1] = (a0, b, (b[2] - a0[2]) / lc, seg[-1][3])
        else:
            seg.append((a, b, pente, d))
    out = []
    for a, b, pente, _d in seg:
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        d = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
        Dv = D * math.sqrt(1 + pente * pente)   # hauteur verticale du limon
        prof = [(0.0, a[2] + c), (l, b[2] + c), (l, b[2] + c - Dv), (0.0, a[2] + c - Dv)]
        prof = _clip_bas(prof)
        if len(prof) < 3:
            continue
        w = (d[1], -d[0]) if cote == "gauche" else (-d[1], d[0])
        out.append((_profil(a, d, w, prof, el), col, "limon"))
    return out


def _limons(r, v, cm, cs):
    out = _solides(ec.marches_rapportees(r, v, v["contremarches"]), {"marches": cm})
    # limons : à l'intérieur de l'emmarchement, les marches viennent s'y encastrer
    for cote in ("gauche", "droite"):
        pts = _cote(r, cote, v["nez"] + 0.02)
        if len(pts) < 2:
            continue
        out += _limon(pts, cote, v, cs)
        # pivot (côté réduit à un point sur plusieurs marches) : poteau, ou noyau
        vus = {}
        for p in pts:
            k = (round(p[0], 6), round(p[1], 6))
            vus.setdefault(k, []).append(p[2])
        for k, zs in vus.items():
            if len(zs) > 2 and max(zs) - min(zs) > v["h_limon"]:
                s = v["ep_limon"] * 2
                sq = [(k[0] - s / 2, k[1] - s / 2), (k[0] + s / 2, k[1] - s / 2),
                      (k[0] + s / 2, k[1] + s / 2), (k[0] - s / 2, k[1] + s / 2)]
                out.append((_prisme(sq, 0.0, max(zs) + v["d_limon"]), cs, "limon"))
    return out


def _fleche(r):
    """Ligne de foulée, cercle au départ et flèche à l'arrivée."""
    pts = [pt(*p) for p in r["foulee"]]
    out = [(rg.Polyline(pts).ToNurbsCurve(), None, "guide")]
    out.append((rg.Circle(pts[0], 0.04).ToNurbsCurve(), None, "guide"))
    a, b = pts[-2], pts[-1]
    d = rg.Vector3d(b.X - a.X, b.Y - a.Y, 0)
    if d.Unitize():
        w = rg.Vector3d(-d.Y, d.X, 0)
        p1 = b - d * 0.12 + w * 0.06
        p2 = b - d * 0.12 - w * 0.06
        out.append((rg.Polyline([p1, b, p2]).ToNurbsCurve(), None, "guide"))
    return out


_VOLUMES = []        # dernier calcul : [clé, {partie: volumes}] ; le clic sur OK reprend ce que l'aperçu vient de calculer
TEXTES = ("verif", "note_ligne", "note_longueur", "fiche", "bilan", "note_construction", "gs_list_note", "gs_list_location", "c_marches", "c_structure", "c_garde", "matiere", "foulee",
          "prolonge", "ec_mc", "vide_gc")          # h_mc change la hauteur visée par une rampe tendue


def _volumes(v, r, apercu):
    """ec.volumes(), refait seulement si un réglage qui change la géométrie a changé."""
    cle = repr(sorted((k, v[k]) for k in v if k not in TEXTES))
    if not _VOLUMES or _VOLUMES[0] != cle:
        _VOLUMES[:] = [cle, {}]
    faits, out = _VOLUMES[1], []
    for part in (ec.VU,) if apercu else (ec.VU, ec.CACHE):
        if part not in faits:
            faits[part] = ec.volumes(r, v, part)
        out += faits[part]
    return out


def apercu(v):
    """Ce que montre la fenêtre : l'escalier en facettes, sans la brique que l'enduit couvre toute."""
    return build(v, True)


def build(v, apercu=False):
    if v.get("forme") == ep.TREMIE:
        return _build_tremie(v, apercu)
    if v.get("_bloque") and v.get("_foulee"):   # escalier impossible : seulement la ligne de foulée
        return [(rg.Polyline([pt(p[0], p[1], 0) for p in ep._nettoie(v["_foulee"])]).ToNurbsCurve(), None, "guide")]
    out = _pieces(v, ep.plan(v), apercu)
    if apercu and v.get("_arret"):                                       # la courbe laissée libre : dans la fenêtre seulement
        out += [(rg.Polyline([pt(p[0], p[1], 0) for p in t]).ToNurbsCurve(), None, "guide") for q in ea.restes(v) for t in ea.pointille(q)]
    return out


def _pieces(v, r, apercu=False):
    s = ec.MASSIF if r.get("perron") else ec.retenue(v, r)
    teintes = _teintes(v, s)
    out = _solides(_volumes(v, r, apercu), teintes, apercu)
    if s == LIMONS:
        out += _limons(r, v, _couleur(v, "c_marches"), _couleur(v, "c_structure"))
    elif s == BETON and not ec.lissee(v, r):
        out += _beton(dict(r, marches=ec.marches_reduites(r, v)), v, _couleur(v, "c_structure"))
    out += _solides(em.volumes(v, r), teintes, apercu)
    if v.get("foulee", 1):
        out += _fleche(r)
    return out


def _cadre_tremie(v):
    a, b = v.get("_tremie") or (1.0, 1.0)
    return (rg.Polyline([pt(0, 0, 0), pt(a, 0, 0), pt(a, b, 0), pt(0, b, 0), pt(0, 0, 0)]).ToNurbsCurve(), None, "guide")


def _build_tremie(v, apercu=False):
    """Escalier, le fût d'une hélice à noyau et le mur d'échiffre demandé autour du jour, tournés comme le rectangle désigné."""
    if v.get("_bloque") or not v.get("_tremie"):
        out = [_cadre_tremie(v)]                  # impossible : seulement la trémie
    else:
        r = ep.plan(v)
        out = _pieces(v, r, apercu)
        if r.get("noyau") and (v.get("mur_jour") or r["type_tremie"] == et.DEMI_FUT):   # sinon le jour est vide
            teinte = _teintes(v, ec.retenue(v, r))["appui"]
            out += [(_prisme(q, 0.0, r["hauteur"]), teinte, "echiffre") for q in et.murs_du_jour(r["noyau"], v.get("ep_mur_jour", 0.15))]
        if r.get("fut"):
            x, y, rayon = r["fut"]
            out.append((rg.Cylinder(rg.Circle(pt(x, y, 0), rayon), r["hauteur"]).ToBrep(True, True), _couleur(v, "c_structure"), "structure"))
        if apercu:
            out.append(_cadre_tremie(v))
    t = rg.Transform.Rotation(v.get("_angle", 0.0), rg.Vector3d.ZAxis, rg.Point3d.Origin)
    if v.get("niveau_rect") == HAUT and not apercu:
        t = rg.Transform.Translation(0, 0, -v["hauteur"]) * t
    for g, _c, _k in out:
        if g is not None:
            g.Transform(t)
    return out


META = {
    "author": "Curiosity (Bouchaud Architectes)",
    "licence": "Voir LICENCE.md",
    "keywords": "escalier, pierre, voûte sarrasine, voûte catalane, massif, perron, volée, palier, Blondel, trémie, hélicoïdal",
    "comment": "Escalier calculé : hauteur à monter, giron, Blondel. Mains courantes et garde-corps à barreaux.",
    "source": "Générateur Curiosity (composants de l'outil Escalier d'Archicad non utilisés)",
}

def reprise(v):
    """Un escalier déjà posé garde son tracé (quart rayonnant, angles vifs avant la 0.5.2) et reste sans main courante ; avant la 0.5.3, son garde-corps
    suivait chaque nez et se tordait au retournement."""
    v = dict(dict(trace_quart=ep.RAYONNANT, balancement=ep.VOISINES, mc_jour=em.AUCUNE, mc_mur=em.AUCUNE, ligne_gc=ec.NEZ, retour=er.ANCIEN, longueur=ea.TOUT), **v)
    if "palier_auto" not in v:           # avant la 0.5.3 : 1,20 m tant qu'on n'y touchait pas ; une autre longueur a été voulue
        v["palier_auto"] = int(min(abs(v.get("long_palier", 1.20) - x) for x in (1.20, v.get("largeur", 1.20))) < 6e-4)
    return v


def changer_type(avant, apres):
    """« Changer de type… » depuis un perron : l'escalier reprend les dimensions d'étage que le perron avait remplacées
    (constrain le fait quand on change la forme dans la fenêtre). Sans elles, les défauts de l'escalier."""
    if avant.get("forme") != ep.PERRON or apres.get("forme") == ep.PERRON:
        return apres
    apres = dict(apres)
    etage = apres.pop("_etage", None) or dict((p.name, p.default) for p in GENERAL + TABS[0][1]
                                              if p.name in ("hauteur", "h_marche", "giron", "largeur", "long_palier"))
    apres.update(etage)
    return apres


SPEC = {
    "meta": META,
    "reprise": reprise,
    "changer_type": changer_type,
    "id": "GDL_Escalier",
    "name": "Escalier",
    "regard": gdl_catalogue.REGARD_ESCALIER,
    "dialog_title": "Options escalier",
    "general": GENERAL,
    "tabs": TABS,
    "constrain": constrain,
    "build": build,
    "apercu": apercu,
    "habillage": lambda spec: habits.habillage(spec, sans_effet),
    "invite_point": "Départ de l'escalier (coin gauche de la première marche)",
    "invite_direction": "Direction de la montée (Entrée = vers x)",
    # sélecteur : catégorie, famille et variantes (valeur du paramètre « forme »)
    "categorie": "Escaliers",
    "variantes": [(lab, f) for f, lab in ep.FORMES],
}


def spec_variante(forme):
    """SPEC dont la forme par défaut est forme (variantes du sélecteur, « Changer de type »)."""
    if forme == ep.COURBE:
        return spec_courbe()
    if forme == ep.TREMIE:
        return spec_tremie()
    s = dict(SPEC)
    s["general"] = [P(p.name, p.label, p.kind, forme, p.lo, p.hi, p.options) if p.name == "forme" else p
                    for p in GENERAL]
    return s


# -- Escalier piloté par une ligne de foulée (commande CuriosityEscalier, Historique de Rhino) -----
SECTION = "Curiosity"   # échanges avec le plugin C# : table de textes du document


# Fenêtre de l'escalier sur courbe : seulement ce qui agit (la forme et le giron viennent de la courbe).
GENERAL_COURBE = [p for p in GENERAL if p.name in ("hauteur", "largeur", "structure", "enduit", "nb_hauteurs", "h_marche", "reglement", "verif")]
TAB_FOULEE = ("Ligne de foulée", [
        P("longueur", "Longueur de l'escalier", "choice", ea.ARRIVE, options=ea.LONGUEURS),
        _texte("note_longueur", "Ce que donne la courbe (calculé)", 2),
        P("arret", "Quand il s'arrête avant la fin", "choice", ea.DEPART, options=ea.COTES),
        P("excedent", "Reste de la courbe", "choice", ea.LIBRE, options=ea.EXCEDENTS),
        P("pas_vise", "Pas visé : 2 hauteurs + 1 giron", "length", ea.PAS, ep.BLONDEL[0], ep.BLONDEL[1]),
        P("giron_vise", "Giron visé (0 = selon le pas)", "length", 0.0, 0.0, 0.45),
        P("nb_auto", "Nombre de marches selon Blondel (giron = longueur / marches)", "bool", 1),
        P("foulee_g", "Foulée : distance au bord gauche (0 = milieu)", "length", 0.0, 0.0, 4.0),
        P("balancement", "Tournants à angle vif", "choice", ep.CONTINU, options=ep.BALANCEMENTS),
        P("giron_min", "Giron minimal côté jour (balancement)", "length", 0.10, 0.03, 0.30),
        P("nb_balancement", "Marches balancées de part et d'autre d'un tournant", "int", 4, 1, 20),
        DALLE,
        MESURE,
        P("t_limites", LIMITES, "title"),
    ])
TABS_COURBE = [TAB_FOULEE] + [t for t in TABS if t[0] != "Forme"]


def spec_courbe():
    s = dict(SPEC)
    s["general"], s["tabs"] = GENERAL_COURBE, TABS_COURBE
    return s


def lire_foulee(doc, crv, notes=None):
    """Courbe Rhino -> (point de départ, [(x, y)] en mètres relatifs au départ, en plan).
    Toute courbe ouverte : droite, polyligne, arc, NURBS de degré 2 ou 3, polycourbe. Une courbe qui
    n'est pas à plat est projetée sur le plan horizontal de son départ (notes reçoit la remarque)."""
    k = core.unit_factor(doc)
    s = crv.PointAtStart
    tol = doc.ModelAbsoluteTolerance
    bb = crv.GetBoundingBox(False)
    if bb.Max.Z - bb.Min.Z > tol:
        crv = crv.DuplicateCurve()
        crv.Transform(rg.Transform.PlanarProjection(rg.Plane(s, rg.Vector3d.ZAxis)))
        if notes is not None:
            notes.append("courbe mise à plat sur le plan horizontal de son départ (écart de hauteur %.0f cm)"
                         % ((bb.Max.Z - bb.Min.Z) / k * 100))
    ok, poly = crv.TryGetPolyline()
    if ok:
        pl = list(poly)
    else:
        # 0,2 mm suffisent : à la tolérance d'un dessin en millimètres, un arc donnait mille points et chaque réglage prenait des secondes
        pc = crv.ToPolyline(max(tol * 2, 0.0002 * k), math.radians(3), 0, 0)
        ok, poly = pc.TryGetPolyline() if pc is not None else (False, None)
        pl = list(poly) if ok else [crv.PointAtStart, crv.PointAtEnd]
    return s, [((p.X - s.X) / k, (p.Y - s.Y) / k) for p in pl]


def refus_courbe(crv):
    """Cause qui interdit d'utiliser cette courbe comme ligne de foulée, ou None."""
    if crv.IsClosed:
        return "la courbe est fermée ; une ligne de foulée va du départ (bas) à l'arrivée (haut)"
    return None


def refus_pose(doc, crv):
    """Comme refus_courbe, et l'escalier est calculé avec ses réglages de départ : ce qui empêcherait de le poser, ou None."""
    refus = refus_courbe(crv)
    if refus:
        return refus
    v = core.defaults_of(TABS_COURBE, GENERAL_COURBE)
    v.update(forme=ep.COURBE, _foulee=lire_foulee(doc, crv)[1])
    return constrain(v, "").get("_bloque") or None


def poser_sur_courbe(doc, curve_id):
    """Fenêtre d'options puis bloc posé au départ de la courbe. Renvoie l'id de l'objet, ou None."""
    import Rhino.DocObjects as rdo
    obj = doc.Objects.FindId(curve_id)
    crv = obj.Geometry if obj is not None else None
    if not isinstance(crv, rg.Curve):
        print("Curiosity : la ligne de foulée doit être une courbe.")
        return None
    spec = spec_courbe()
    refus = refus_courbe(crv)
    if refus:
        print("Curiosity : escalier impossible : " + refus + ".")
        return None
    notes = []
    s, pts = lire_foulee(doc, crv, notes)
    for n_ in notes:
        print("Curiosity : " + n_ + ".")
    v = core.defaults_of(spec["tabs"], spec["general"])
    v["forme"] = ep.COURBE
    v["_foulee"] = pts
    v = constrain(v, "")
    v = core.ask_options(spec, v, doc)
    if v is None or v == core.SWAP:
        return None
    if v.get("_bloque"):
        print("Curiosity : escalier non posé, impossible : " + v["_bloque"] + ".")
        return None
    idx, _n = core.definition_propre(doc, spec, v)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec, v)
    attr.SetUserString(core.LIEN, str(curve_id))
    import gdl_lien
    gdl_lien.lier(doc, attr, curve_id)   # régénéré quand la courbe change (socle commun des générateurs)
    oid = gdl_lien.poser(doc, idx, rg.Transform.Translation(rg.Vector3d(s)), attr)
    doc.Views.Redraw()
    print("Escalier : " + v["verif"])
    return oid


# -- Escalier dans une trémie (rectangle dessiné dans Rhino) ---------------------------------------
BAS, HAUT = "bas", "haut"
GENERAL_TREMIE = [p for p in GENERAL if p.name in ("hauteur", "reglement", "structure", "enduit")] + [
    P("type_tremie", "Type d'escalier", "choice", et.AUTO, options=[(et.AUTO, "Le plus simple qui tient")] + et.TYPES),
    VERIF,
]
TABS_TREMIE = [
    ("Types possibles", [_texte("bilan", "Ce qui tient dans cette trémie, et sinon la règle en cause et la cage qu'il faudrait", 17)]),
    ("Trémie", [
        P("sens", "Sens du tournant, en montant", "choice", ep.GAUCHE, options=[(ep.GAUCHE, "À gauche"), (ep.DROITE, "À droite")]),
        P("retourner", "Départ à l'opposé (demi-tour en plan)", "bool", 0),
        P("depart", "Première volée", "choice", et.AUTO,
          options=[(et.AUTO, "Au mieux"), (et.LONG, "Le long du grand côté"), (et.COURT, "Le long du petit côté")]),
        P("nb_auto", "Nombre de marches proposé", "bool", 1),
        P("nb_hauteurs", "Nombre de hauteurs de marche", "int", 17, 2, 80),
        P("largeur_auto", "Passage proposé", "bool", 1),
        P("largeur", "Passage (du mur au jour ou au noyau)", "length", 1.0, 0.6, 4.0),
        P("mur_jour", "Mur d'échiffre autour du jour (demi-tour balancé, paliers d'angle)", "bool", 0),
        core.avance(P("ep_mur_jour", "Mur d'échiffre : épaisseur", "length", 0.15, 0.08, 0.40)),
        P("niveau_rect", "Le rectangle est dessiné", "choice", BAS,
          options=[(BAS, "Au niveau du départ (en bas)"), (HAUT, "Au niveau du plancher d'arrivée (en haut)")]),
        DALLE,
        core.avance(P("superpose", "Même escalier à l'étage du dessus (échappée contrôlée)", "bool", 1)),
        core.avance(P("cage_fermee", "La trémie est une cage fermée : le départ ne peut pas en sortir", "bool", 1)),
        core.avance(P("jeu", "Jeu entre l'escalier et le mur", "length", 0.0, 0.0, 0.10)),
        MESURE,
    ]),
] + [t for t in TABS if t[0] != "Forme"]


def spec_tremie():
    s = dict(SPEC)
    s["general"], s["tabs"], s["creer"] = GENERAL_TREMIE, TABS_TREMIE, creer_dans_tremie
    return s


def lire_tremie(doc, crv):
    """Rectangle Rhino -> (coin, (a, b) en mètres, angle du premier côté). Lève ValueError, avec la cause, sinon."""
    ok, poly = crv.TryGetPolyline()
    if not ok or not crv.IsClosed:
        raise ValueError("la trémie doit être un rectangle : une courbe fermée à quatre côtés droits")
    k = core.unit_factor(doc)
    P3 = list(poly)[:-1]
    if max(p.Z for p in P3) - min(p.Z for p in P3) > max(doc.ModelAbsoluteTolerance, 0.001 * k):
        raise ValueError("le rectangle de la trémie n'est pas horizontal")
    pts = [(p.X / k, p.Y / k) for p in P3]
    coins = []
    for i, p in enumerate(pts):                       # sommets posés au milieu d'un côté : ignorés
        q, s = pts[i - 1], pts[(i + 1) % len(pts)]
        l, m = ep._dist(q, p), ep._dist(p, s)
        if l > 1e-4 and abs((p[0] - q[0]) * (s[1] - p[1]) - (p[1] - q[1]) * (s[0] - p[0])) > 1e-3 * l * max(m, 1e-9):
            coins.append(p)
    if len(coins) != 4:
        raise ValueError("la trémie doit être un rectangle (%d coins trouvés)" % len(coins))
    if sum(coins[i - 1][0] * coins[i][1] - coins[i][0] * coins[i - 1][1] for i in range(4)) < 0:
        coins = [coins[0]] + coins[:0:-1]             # tracé dans le sens horaire
    A, B, C, D = coins
    a, b = ep._dist(A, B), ep._dist(A, D)
    if abs(ep._dist(A, C) - ep._dist(B, D)) > 0.005 or abs(ep._dist(C, D) - a) > 0.005 or abs(ep._dist(B, C) - b) > 0.005:
        raise ValueError("les angles de la trémie ne sont pas droits : seul un rectangle est traité")
    return rg.Point3d(A[0] * k, A[1] * k, P3[0].Z), (round(a, 5), round(b, 5)), math.atan2(B[1] - A[1], B[0] - A[0])


def creer_dans_tremie(spec=None):
    """Depuis le sélecteur : le rectangle déjà sélectionné, ou à désigner."""
    import rhinoscriptsyntax as rs
    import scriptcontext as sc
    cid = rs.GetObject("Rectangle de la trémie", 4, preselect=True)
    return poser_dans_tremie(sc.doc, cid) if cid else None


def poser_dans_tremie(doc, curve_id):
    """Fenêtre d'options puis bloc posé dans la trémie, lié à son rectangle. Renvoie l'id de l'objet, ou None."""
    import Rhino.DocObjects as rdo
    import gdl_lien
    obj = doc.Objects.FindId(curve_id)
    crv = obj.Geometry if obj is not None else None
    if not isinstance(crv, rg.Curve):
        print("Curiosity : la trémie doit être un rectangle (courbe fermée).")
        return None
    spec = spec_tremie()
    try:
        s, cotes, angle = lire_tremie(doc, crv)
    except ValueError as ex:
        print("Curiosity : escalier impossible : %s." % ex)
        return None
    v = core.defaults_of(spec["tabs"], spec["general"])
    v.update(forme=ep.TREMIE, _tremie=list(cotes), _angle=angle)
    v = core.ask_options(spec, constrain(v, ""), doc)
    if v is None or v == core.SWAP:
        return None
    if v.get("_bloque"):
        print("Curiosity : escalier non posé, impossible : " + v["_bloque"] + ".\n" + v["bilan"])
        return None
    idx, _n = core.definition_propre(doc, spec, v)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec, v)
    attr.SetUserString(core.LIEN, str(curve_id))
    gdl_lien.lier(doc, attr, curve_id)
    oid = gdl_lien.poser(doc, idx, rg.Transform.Translation(rg.Vector3d(s)), attr)
    doc.Views.Redraw()
    print("Escalier : " + v["verif"])
    return oid


# -- Lien courbe -> escalier (rhino/gdl_lien.py) ------------------------------------------------
def spec_lien(values):
    return spec_tremie() if values.get("forme") == ep.TREMIE else spec_courbe()


def relire_courbe(doc, crv, values):
    """Réglages recalculés d'après la ligne de foulée crv ; (values, origine). Refus si impossible."""
    import gdl_lien
    if values.get("forme") == ep.TREMIE:
        v = core.defaults_of(TABS_TREMIE, GENERAL_TREMIE)
        v.update(reprise(values))
        try:
            s, cotes, v["_angle"] = lire_tremie(doc, crv)
        except ValueError as ex:
            raise gdl_lien.Refus(str(ex))
        v["_tremie"] = list(cotes)
        v = constrain(v, "")
        if v.get("_bloque"):
            raise gdl_lien.Refus(v["_bloque"])
        return v, s
    refus = refus_courbe(crv)
    if refus:
        raise gdl_lien.Refus(refus)
    v = core.defaults_of(TABS_COURBE, GENERAL_COURBE)
    v.update(reprise(values))
    v["forme"] = ep.COURBE
    s, v["_foulee"] = lire_foulee(doc, crv)
    v = constrain(v, "")
    if v.get("_bloque"):
        raise gdl_lien.Refus(v["_bloque"])
    return v, s


def recalculer(doc, curve_ids):
    """Escaliers liés à ces courbes : régénérés (voir gdl_lien.mettre_a_jour)."""
    import gdl_lien
    return gdl_lien.mettre_a_jour(doc, curve_ids)["regeneres"]
