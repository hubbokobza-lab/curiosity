# -*- coding: utf-8 -*-
"""Fenêtres de l'escalier (formes, ligne de foulée, trémie) : onglets, lettres, schémas, contrôle (Python pur ; voir gdl_habillage)."""
from __future__ import division, print_function, absolute_import
import math
import gdl_catalogue as cat
import gdl_habillage as H
import escalier_construction as ec
import escalier_mains as em
import escalier_plan as ep
import escalier_retour as er
import escalier_arret as ea

MARCHES, TOURNANT, CONSTRUCTION = "Marches", "Tournant", "Construction"
ONGLETS = [
    (MARCHES, "marches", [
        ("Hauteur et passage", ["type_tremie", "hauteur", "largeur_auto", "largeur"]),
        ("Marches", ["nb_auto", "nb_hauteurs", "h_marche", "giron", "blondel"]),
        ("Ligne de foulée", ["foulee_g"]),
        ("Longueur, le long de la courbe", ["longueur", "note_longueur", "arret", "excedent", "pas_vise", "giron_vise"])]),
    ("Trémie", "contour", [
        ("", ["niveau_rect", "depart", "retourner", "superpose", "cage_fermee", "jeu"]),
        ("", ["bilan"])]),
    (TOURNANT, "tournant", [
        ("Tournant et palier", ["sens", "trace_quart", "balancement", "nb_avant", "nb_balancees", "giron_min", "nb_balancement",
                                "palier_auto", "long_palier", "jour", "montees"]),
        ("Mur d'échiffre", ["mur_jour", "ep_mur_jour"]),
        ("Contrôle", ["mesure_giron", "t_limites"])]),
    (CONSTRUCTION, "construction", [
        ("", ["structure", "note_construction", "enduit"]),
        ("Dimensions", ["sous_face", "ep_paillasse", "ep_voute", "ep_enduit", "ep_marche", "nez", "contremarches", "ep_contremarche",
                        "recouvrement", "ep_talon", "ep_dalle", "encastrement", "deux_murs", "fleche_mur", "fleche_angle",
                        "fleche_berceau", "retrait_voute", "nb_cremailleres", "l_cremaillere", "h_limon", "ep_limon"]),
        ("Autour", ["dalle", "cote_jour"])]),
    ("Rampe", "rampe", [
        ("Limon", ["limon", "l_limon", "d_limon", "retombee"]),
        ("Rampe", ["rampe", "h_rampe", "ep_rampe", "chaperon", "pilier", "echiffre", "debord", "forme_debord"])]),
    ("Mains courantes", "rampe", [
        ("", ["ligne_gc", "note_ligne", "retour", "decalage"]),
        ("De chaque côté", ["mc_jour", "mc_mur", "h_mc", "prolonge"]),
        ("Détails", ["d_mc", "deg_mc", "ec_mc", "vide_gc"])]),
    ("Règlement", "regle", [("", ["verif", "fiche"])]),
    ("Aspect", "aspect", [
        ("Teintes", ["matiere", "c_marches", "c_structure", "c_garde"]),
        ("Dessin et nomenclature", ["foulee", "gs_list_note", "gs_list_location"])]),
]
COURTS = {
    "hauteur": "Hauteur à franchir", "largeur": "Largeur entre murs", "nb_hauteurs": "Nombre de hauteurs", "h_marche": "Hauteur de marche",
    "blondel": "Giron selon Blondel (63 cm)", "sens": "Sens, en montant", "trace_quart": "Marches du tournant",
    "nb_avant": "Marches avant (0 = moitié)", "nb_balancees": "Marches rayonnantes", "jour": "Jour", "montees": "Montées", "palier_auto": "Palier : comme la largeur de l'escalier",
    "mesure_giron": "Giron mesuré", "structure": "Construction", "note_construction": "La construction choisie",
    "enduit": "Sous-face de la voûte", "dalle": "Plancher d'arrivée : épaisseur", "ep_paillasse": "Épaisseur de la paillasse",
    "ep_voute": "Épaisseur de la voûte", "ep_enduit": "Épaisseur de l'enduit", "nez": "Débord du nez",
    "ep_contremarche": "Épaisseur des contremarches", "ep_marche": "Épaisseur des marches", "verif": "Résultat", "fiche": "Point par point",
    "encastrement": "Prise dans le mur (0 = au nu)", "deux_murs": "Prise dans les deux murs", "recouvrement": "Recouvrement des marches",
    "nb_auto": "Nombre de marches proposé", "foulee_g": "Distance au bord gauche (0 = milieu)", "giron_min": "Giron minimal côté jour",
    "nb_balancement": "Marches balancées de part et d'autre", "limon": "Limon", "rampe": "Rampe maçonnée", "chaperon": "Chaperon",
    "h_rampe": "Hauteur minimale au-dessus des nez", "ep_rampe": "Épaisseur de la rampe", "l_limon": "Épaisseur du limon",
    "d_limon": "Hauteur au-dessus des nez", "retombee": "Retombée sous la sous-face",
    "debord": "Débord sous l'escalier", "forme_debord": "Forme du dessous", "matiere": "Teintes de la construction",
    "longueur": "Longueur", "note_longueur": "Ce que donne la courbe", "arret": "S'arrête en gardant", "excedent": "Reste de la courbe",
    "pas_vise": "Pas visé (2 hauteurs + 1 giron)", "giron_vise": "Giron visé (0 = selon le pas)",
    "foulee": "Ligne de foulée", "mc_jour": "Côté jour", "mc_mur": "Côté mur", "h_mc": "Hauteur au-dessus des nez", "prolonge": "Prolongées en bas et en haut",
    "ligne_gc": "Ligne du garde-corps", "note_ligne": "Au-dessus des nez", "retour": "Retournement côté jour", "decalage": "Décalage de la seconde volée (0 = au plus juste)",
    "d_mc": "Diamètre", "deg_mc": "Vide derrière, au mur", "ec_mc": "Entraxe des supports", "vide_gc": "Vide entre barreaux",
}
COURT_FORME = {ep.DROIT: "Droit", ep.PALIER: "Avec palier", ep.QUART: "Quart, palier", ep.QUART_BALANCE: "Quart balancé", ep.DEMI: "Demi-tour",
               ep.PERRON: "Perron"}
COURT_CONSTRUCTION = {ec.BETON: "Paillasse", ec.CREMAILLERE: "Crémaillère", ec.LIMONS: "Limons", ec.PIERRE: "Pierre", ec.MASSIF: "Massif",
                      ec.SARRASINE: "Sarrasine", ec.ALGERIENNE: "Algérienne", ec.CATALANE: "Catalane", ec.BERCEAU: "Berceau"}
COURT_RETOUR = {er.AUTO: "Automatique", er.PLAT: "À plat", er.HELICE: "En hélice", er.NOYAU: "Noyau"}
LETTRES = {"hauteur": "A", "largeur": "B", "h_marche": "C", "giron": "D", "long_palier": "E", "jour": "F", "ep_paillasse": "G", "dalle": "H",
           "h_rampe": "I", "debord": "J", "retombee": "K"}
PARTIES = {"h_marche": "marche", "giron": "marche", "nb_hauteurs": "marche", "long_palier": "palier", "palier_auto": "palier", "nb_balancees": "balancee",
           "trace_quart": "balancee", "balancement": "balancee", "nb_avant": "marche", "ep_paillasse": "paillasse", "dalle": "dalle",
           "h_rampe": "rampe", "debord": "rampe", "forme_debord": "rampe", "rampe": "rampe", "echiffre": "rampe", "chaperon": "chaperon",
           "limon": "rampe", "retombee": "rampe", "d_limon": "rampe"}
# pièces de l'aperçu en volume (rôles d'escalier_construction). Une paillasse en béton est d'un seul tenant : rien n'y est coloré
VOLUME = dict([(n, ("marches",)) for n in ("h_marche", "giron", "nb_hauteurs", "nez", "ep_marche", "contremarches", "ep_contremarche", "recouvrement",
                                           "ep_talon")]
              + [(n, ("structure", "limon")) for n in ("ep_paillasse", "ep_voute", "nb_cremailleres", "l_cremaillere", "h_limon", "ep_limon")]
              + [(n, ("enduit",)) for n in ("enduit", "ep_enduit")] + [(n, ("appui", "chaperon")) for n in ("rampe", "h_rampe", "ep_rampe", "pilier", "debord", "forme_debord")]
              + [("chaperon", ("chaperon",)), ("mur_jour", ("echiffre",)), ("ep_mur_jour", ("echiffre",))]
              + [(n, ("appui", "chaperon", "main")) for n in ("ligne_gc", "retour", "decalage")] + [(n, ("main",)) for n in ("mc_jour", "mc_mur", "h_mc", "prolonge", "d_mc", "deg_mc", "ec_mc", "vide_gc")])
# écart d'escalier_plan.alertes -> champ qui le corrige
CHAMPS = {"hauteur": "h_marche", "hauteur mini": "h_marche", "sans ascenseur": "h_marche", "perron": "h_marche", "giron": "giron",
          "giron maxi": "giron", "2h+g": "giron", "giron tournant": "trace_quart", "giron au mur": "trace_quart", "giron dans l'angle": "trace_quart",
          "collet": "trace_quart", "balancement": "trace_quart", "passage": "largeur", "passage réduit": "largeur", "volée": "nb_hauteurs",
          "volée courte": "nb_hauteurs", "volée longue": "nb_hauteurs", "palier": "long_palier", "nez": "nez", "contremarches": "contremarches",
          "recouvrement": "recouvrement", "paillasse": "ep_paillasse", "garde-corps": "h_rampe",
          "main courante": "h_mc", "garde-corps barreaux": "h_mc", "main au tournant": "ligne_gc", "rampe au tournant": "ligne_gc", "vide": "vide_gc", "jeu": "jeu", "prolongement": "prolonge",
          "prolongement hors cage": "prolonge", "dégagement": "deg_mc", "section": "d_mc", "saillie": "largeur"}


def _majuscule(t):
    return t[:1].upper() + t[1:]


def controle(v):
    """L'escalier réglé, contrôlé : mêmes écarts que l'onglet Règlement, rapportés aux champs."""
    if v.get("_bloque"):
        return {"etat": H.IMPOSSIBLE, "titre": "Escalier impossible", "texte": _majuscule(v["_bloque"]) + ".", "points": [], "jauges": []}
    res = ep.plan(v)
    r = ep.regle(v.get("reglement", "libre"))
    points = []
    for x in (res.get("alertes") or ep.alertes(v, res)) + em.alertes(v, res):
        points.append({"champ": CHAMPS.get(x["regle"]), "nature": H.FAUTE if x["nature"] in ep.BLOQUANTES else H.CONSEIL,
                       "texte": _majuscule(x["texte"]), "source": x["source"]})
    n = len([p for p in points if p["nature"] == H.FAUTE])
    if n:
        etat, titre = H.FAUTE, "%d points à revoir" % n if n > 1 else "1 point à revoir"
    elif not r:
        etat, titre = H.NEUTRE, "Aucun règlement contrôlé"
    elif points:
        etat, titre = H.CONSEIL, "Conforme, avec un conseil" if len(points) == 1 else "Conforme, avec %d conseils" % len(points)
    else:
        etat, titre = H.OK, "Conforme aux règles contrôlées"
    h, g = res["h"], res["giron"]
    J = [("2h + g", 2 * h + g, ep.BLONDEL[0], ep.BLONDEL[1], 0.54, 0.70, ep._cm(2 * h + g))]
    if r:
        J = [("Hauteur", h, r["hmin"], r["hmax"], 0.10, 0.22, ep._cm(h)),
             ("Giron", g, r["gmin"], r["gmax"] or 0.40, 0.18, 0.40, ep._cm(g))] + J + \
            [("Passage", em.libre(v, res), em.exige(v, res), 2.20, 0.50, 2.20, ep._cm(em.libre(v, res)))]
    texte = [res["forme_dessinee"]] if res.get("forme_dessinee") else []
    s = v.get("structure")
    if v.get("retenue") and s and v["retenue"] != s and not res.get("perron"):
        texte.append("%s impossible ici, dessiné : %s." % (ec.NOM[s], ec.NOM[v["retenue"]].lower()))
    texte += ["%s." % p["texte"] for p in points if p["champ"] is None or p["nature"] == H.CONSEIL][:2]
    return {"etat": etat, "titre": titre, "texte": "\n".join(texte), "points": points, "jauges": J}


# ----------------------------------------------------------------------------
# Schémas
# ----------------------------------------------------------------------------
def _marches(v):
    """Marches à dessiner, [] si l'escalier est impossible."""
    if v.get("_bloque") or v.get("forme") == ep.COURBE and not v.get("_foulee"):
        return []
    return ep.plan(v)["marches"]


def _plan(v, x, y, w, h, coter):
    """Vue de dessus, la montée vers le haut, dans le cadre donné."""
    M = _marches(v)
    P = [[(-q[1], q[0]) for q in ep.contour(m)] for m in M]
    if not P:
        return []
    libre = [[(-q[1], q[0]) for q in p] for p in ea.restes(v)] if v.get("_arret") else []
    X, Y = [q[0] for p in P + libre for q in p], [q[1] for p in P + libre for q in p]
    a, b, c, d = min(X), max(X), min(Y), max(Y)
    k = min((w - 26) / max(b - a, 1e-6), h / max(d - c, 1e-6))
    ox = x + (w - k * (b - a)) / 2.0
    T = lambda q: (ox + k * (q[0] - a), y + h - k * (q[1] - c))
    out = [("f", [T(q) for q in p], "beton", m["type"]) for p, m in zip(P, M)]
    for p in libre:                                                      # la courbe que l'escalier laisse libre
        out += [("l", [T(q) for q in t], "fil", None) for t in ea.pointille(p, 5.0 / k, 4.0 / k)]
    if "largeur" in coter:
        A, B = T((-M[0]["av_g"][1], M[0]["av_g"][0])), T((-M[0]["av_d"][1], M[0]["av_d"][0]))
        out.append(("c", "largeur", LETTRES["largeur"], A[0], A[1], B[0], B[1], 0))
    paliers = [p for p, m in zip(P, M) if m["type"] == "palier"]
    if "long_palier" in coter and paliers:
        q = [T(z) for z in paliers[0]]
        xx = max(z[0] for z in q) + 14
        out.append(("c", "long_palier", LETTRES["long_palier"], xx, min(z[1] for z in q), xx, max(z[1] for z in q), 0))
    if "jour" in coter and float(v.get("jour") or 0) > 0.02:
        W, y0 = ep.plan(v)["largeur"], y + h - 14
        s = 1 if v.get("sens") == ep.DROITE else -1
        A, B = T((s * W, c)), T((s * (W + v["jour"]), c))
        out.append(("c", "jour", LETTRES["jour"], A[0], y0, B[0], y0, -14))
    return out


def _nez(v):
    """Nez de marche développés le long de la ligne de foulée : ([(abscisse, niveau)], abscisse de l'arrivée), en mètres.
    Ceux du moteur ; sans escalier possible, ceux d'une volée droite aux mêmes hauteur et giron."""
    M = _marches(v)
    if not M:
        n, h, g = max(2, int(v.get("nb_hauteurs") or 2)), float(v.get("h_marche") or 0.165), float(v.get("giron") or 0.28)
        return [(k * g, (k + 1) * h) for k in range(n)], (n - 1) * g
    res = ep.plan(v)
    if "nez" in res:                          # un palier jusqu'au bout de la courbe
        return res["nez"], res["longueur"]
    if "longueur" in res:                     # sur une courbe : girons égaux le long de la ligne, qui n'a pas un sommet par nez
        return [(k * res["giron"], (k + 1) * res["h"]) for k in range(res["n"])], res["longueur"]
    F = res["foulee"]
    s, N = 0.0, []
    for i, q in enumerate(F):
        if i:
            s += math.hypot(q[0] - F[i - 1][0], q[1] - F[i - 1][1])
        if not N or q[2] > N[-1][1] + 1e-9:       # le centre d'un palier et l'arrivée d'un perron ne montent pas
            N.append((s, q[2]))
    return N, s


def profil(v):
    """Élévation développée, en mètres, z vers le haut : {"contour" : polygone fermé (premier point non répété), qui part du pied
    de la première contremarche, monte par les nez et revient par le dessous ; "nez" ; "plein" : massif posé sur le sol}.
    Un perron et un massif descendent d'aplomb jusqu'au sol. Les autres ont une sous-face parallèle aux marches, menée sous
    chaque pied de contremarche : elle ne peut pas les recouper, quel que soit leur nombre."""
    N, fin = _nez(v)
    plein = v.get("forme") == ep.PERRON or (v.get("retenue") or v.get("structure")) == ec.MASSIF
    P, z0 = [(N[0][0], 0.0)], 0.0
    pieds = []                                # pied de chaque contremarche
    for s, z in N:
        pieds.append((s, z0))
        P += [(s, z0), (s, z)] if s > P[-1][0] + 1e-9 else [(s, z)]
        z0 = z
    g = float(v.get("giron") or 0.28)
    fin = fin if fin > N[-1][0] + 1e-6 else N[-1][0] + 0.8 * g      # palier du perron, sinon l'amorce du plancher d'arrivée
    P.append((fin, z0))
    h = N[0][1]
    t = float(v.get("ep_paillasse") or 0.18) * math.hypot(g, h) / max(g, 1e-6)    # épaisseur mesurée d'aplomb
    if plein or z0 - t <= 1e-6:
        return {"contour": P + [(fin, 0.0)], "nez": N, "plein": True}
    D = [(fin, z0 - t)] + [(s, z - t) for s, z in reversed(pieds)]
    for a, b in zip(D, D[1:]):
        if b[1] <= 0.0:                       # la sous-face rejoint le sol
            k = a[1] / (a[1] - b[1])
            P += [a, (a[0] + k * (b[0] - a[0]), 0.0)]
            break
        P.append(a)
    return {"contour": P, "nez": N, "plein": False}


def schema_marches(v, W, Ht):
    """Coupe d'ensemble (les marches du moteur, à l'échelle), détail d'une marche, plan."""
    h, g = float(v.get("h_marche") or 0.165), float(v.get("giron") or 0.28)
    out, a, b, w = [], 30.0, Ht - 14.0, W * 0.40 - 34
    pr = profil(v)
    C = pr["contour"]
    x0, haut = C[0][0], max(q[1] for q in C)
    k = min(w / max(max(q[0] for q in C) - x0, 1e-6), (Ht - 34.0) / max(haut, 1e-6))
    out += [("f", [(a + k * (q[0] - x0), b - k * q[1]) for q in C], "beton", "marche"), ("l", [(6, b), (a + w + 12, b)], "sol", None),
            ("c", "hauteur", "A", 15.0, b - k * haut, 15.0, b, 0)]
    X, Y, k = W * 0.47, Ht - 20.0, min(190.0, (Ht - 58.0) / (2.0 * h), W * 0.27 / (2.0 * g))
    G, K = g * k, h * k
    p = [(X, Y), (X, Y - K), (X + G, Y - K), (X + G, Y - 2 * K), (X + 2 * G, Y - 2 * K), (X + 2 * G, Y - 2.55 * K), (X + 2 * G + 14, Y - 2.55 * K)]
    p += [(X + 2 * G + 14, Y)] if pr["plein"] else [(X + 2 * G + 14, Y - 1.65 * K), (X + 26, Y)]
    out += [("f", p, "beton", "marche"), ("c", "h_marche", "C", X - 13, Y - K, X - 13, Y, 0),
            ("c", "giron", "D", X, Y - K - 14, X + G, Y - K - 14, 0)]
    return out + _plan(v, W * 0.775, 14.0, W * 0.215, Ht - 28.0, ("largeur",))


def schema_tournant(v, W, Ht, sans):
    if v.get("forme") == ep.DROIT:
        return []
    coter = [n for n in ("long_palier", "jour") if n not in sans(v)]
    return _plan(v, W * 0.24, 12.0, W * 0.5, Ht - 24.0, ["largeur"] + coter)


COUPE = (66.0, 48.0)


def coupe(s, k=1.0, ox=0.0, oy=0.0):
    """Coupe de principe d'une construction, 66 x 48."""
    X, Y = lambda i: 6 + i * 13.0, lambda i: 40 - i * 8.5
    haut = [(X(0), Y(0))]
    for i in range(4):
        haut += [(X(i), Y(i + 1)), (X(i + 1), Y(i + 1))]
    dalles = [("f", [(X(i) - 1.5, Y(i + 1)), (X(i + 1), Y(i + 1)), (X(i + 1), Y(i + 1) + 2.5), (X(i) - 1.5, Y(i + 1) + 2.5)], "pierre", None)
              for i in range(4)]

    def courbe(cx, cy, e):
        q = lambda x0, y0, x1, y1: [((1 - t) ** 2 * x0 + 2 * t * (1 - t) * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * (cy + e2) + t * t * y1)
                                    for t in [j / 10.0 for j in range(11)]]
        e2 = 0.0
        dessus = q(X(0), Y(0), X(4), Y(4) + 8)
        e2 = e
        return ("f", dessus + list(reversed(q(X(0) + 4, Y(0) + e, X(4), Y(4) + 8 + e))), "brique", None)
    plein = ("f", haut + [(X(4), Y(4) + 6), (X(0) + 4, Y(0) + 1)], "pierre", None)
    if s == ec.BETON:
        out = [("f", haut + [(X(4), Y(4) + 9), (X(0) + 9, Y(0) + 3), (X(0), Y(0) + 3)], "beton", None)]
    elif s == ec.CREMAILLERE:
        out = [("f", haut + [(X(4), Y(4) + 7), (X(0) + 7, Y(0) + 3), (X(0), Y(0) + 3)], "beton", None)] + dalles
    elif s == ec.LIMONS:
        out = dalles + [("f", [(X(0) - 2, Y(0) - 3), (X(4), Y(4) - 6), (X(4), Y(4) + 4), (X(0) - 2, Y(0) + 7)], "bois", None)]
    elif s == ec.PIERRE:
        out = [("f", [(X(i), Y(i + 1)), (X(i + 1), Y(i + 1)), (X(i + 1), Y(i + 1) + 8.5), (X(i) + 3, Y(i) + 4), (X(i), Y(i) + 4)], "pierre", None)
               for i in range(4)]
    elif s == ec.MASSIF:
        out = [("f", haut + [(X(4), Y(0) + 3), (X(0), Y(0) + 3)], "beton", None)] + dalles
    elif s == ec.CATALANE:
        out = [plein, courbe(23.0, 19.0, 3.0)]
    elif s == ec.BERCEAU:                  # rampant, droit dans la longueur
        out = [plein, courbe((X(0) + X(4)) / 2.0, (Y(0) + Y(4) + 8) / 2.0, 5.0)]
    else:
        out = [plein, courbe(36.0, 32.0, 3.0)]
        if s == ec.ALGERIENNE:
            out += [("l", pts, "fil", None) for pts, _f in H.trace("M%g %gQ34 40 %g %g" % (X(0) + 5, Y(0) + 5, X(4), Y(4) + 16))]
    return [(o[0], [(ox + k * x, oy + k * y) for x, y in o[1]], o[2], o[3]) for o in out]


def retour(k):
    """Dessin d'un retournement, 80 x 58 : le dessus de la rampe déroulé d'une volée à l'autre ; en plan pour le choix automatique."""
    if k == er.AUTO:
        A = [math.pi * (i / 12.0 - 0.5) for i in range(13)]
        U = lambda r: [(12.0, 29 - r)] + [(44 + r * math.cos(a), 29 + r * math.sin(a)) for a in A] + [(12.0, 29 + r)]
        return [("f", U(17.0) + U(6.0)[::-1], "beton", None)]
    if k == er.NOYAU:
        bande = lambda x0, y0, x1, y1: ("f", [(x0, y0), (x1, y1), (x1, 52.0), (x0, 52.0)], "beton", None)
        return [bande(6.0, 42.0, 33.0, 28.0), bande(45.0, 20.0, 72.0, 6.0), ("f", [(33.0, 12.0), (45.0, 12.0), (45.0, 54.0), (33.0, 54.0)], "pierre", None)]
    if k == er.PLAT:
        L = [(6.0, 42.0), (26.0, 26.0), (52.0, 26.0), (72.0, 10.0)]
    else:
        L = [(6.0, 46.0), (24.0, 32.0)] + [(24.0 + 30.0 * i / 8.0, 32.0 - 11.0 * i / 8.0) for i in range(1, 9)] + [(72.0, 7.0)]
    return [("f", L + [(72.0, 52.0), (6.0, 52.0)], "beton", None)]


def schema_construction(v, W, Ht):
    s = v.get("retenue") or v.get("structure")
    if s != ec.BETON:
        k = (Ht - 8.0) / COUPE[1]
        return coupe(s, k, (W - k * COUPE[0]) / 2.0, 0.0)
    h, g, X, Y = float(v.get("h_marche") or 0.165), float(v.get("giron") or 0.28), 80.0, Ht - 16.0
    k = min(74.0 / g, (Ht - 40.0) / (3.0 * h))
    G, K, e = g * k, h * k, min(46.0, v.get("ep_paillasse", 0.18) * k)
    a = math.atan2(K, G)
    p = [(X, Y)]
    for _i in range(3):
        p += [(p[-1][0], p[-1][1] - K), (p[-1][0] + G, p[-1][1] - K)]
    xe, ye = p[-1]
    bas = ye + e / math.cos(a)
    out = [("f", p + [(xe, bas), (X + e / math.sin(a), Y)], "beton", "paillasse")]
    m = (X + G, Y - K)
    out.append(("c", "ep_paillasse", LETTRES["ep_paillasse"], m[0], m[1], m[0] + math.sin(a) * e, m[1] + math.cos(a) * e, 12))
    if "dalle" in v:
        z = max(4.0, v["dalle"] * k)
        out += [("f", [(xe, ye), (xe + 90, ye), (xe + 90, ye + z), (xe, ye + z)], "beton", "dalle"),
                ("c", "dalle", LETTRES["dalle"], xe + 66, ye, xe + 66, ye + z, 17)]
    return out


def dessous_rampe(v, n=4):
    """Élévation de principe d'une rampe (ou d'un limon) sur une fin de volée et un palier, en mètres : {"marches", "sous_face", "bas", "haut"},
    des listes de points de gauche à droite ; None s'il n'y a ni rampe ni limon. Mêmes règles que le volume : le bas suit la sous-face,
    ou une ligne droite qui la touche, plus bas du débord ; sous un mur d'échiffre et un massif, il est au sol."""
    rampe = v.get("rampe", ec.AUCUN) != ec.AUCUN
    if v.get("forme") == ep.PERRON or v.get("structure") == ec.LIMONS or not (rampe or v.get("limon", ec.AUCUN) != ec.AUCUN):
        return None
    h, g = float(v.get("h_marche") or 0.165), float(v.get("giron") or 0.28)
    s = v.get("retenue") or v.get("structure")
    e = ec._epaisseur(dict(v, structure=s))
    fin, l = (n + 3.2) * g, 0.25
    X = [(-9.0 * g, -9.0 * h), ((n + 1) * g, (n + 1) * h), (99.0, (n + 1) * h)]           # angles rentrants, puis dessous du palier
    brise = lambda x: X[0][1] + (x - X[0][0]) * h / g if x < X[1][0] else X[1][1]
    P = []
    for j in range(41):
        x = fin * j / 40.0
        z = sum(brise(x + l * (i - 5) / 5.0) for i in range(11)) / 11.0
        pente = (brise(x + l) - brise(x - l)) / (2 * l)
        P.append((x, z - e * math.hypot(1.0, pente)))
    marches = [(0.0, 0.0)]
    for k in range(n + 1):
        marches += [(k * g, (k + 1) * h), ((k + 1) * g if k < n else fin, (k + 1) * h)]
    d = float(v.get("debord") or 0.0) if rampe else float(v.get("retombee") or 0.0)
    if rampe and ec.au_sol(dict(v, structure=s)):
        bas = [(0.0, P[0][1] - 0.25), (fin, P[0][1] - 0.25)]
    elif rampe and v.get("forme_debord") == ec.TENDU:
        # la corde des deux bouts : la sous-face, qui s'infléchit vers le bas en arrivant au palier, reste au-dessus
        a, b = P[0], P[-1]
        p = (b[1] - a[1]) / (b[0] - a[0])
        creux = min(z - a[1] - p * (x - a[0]) for x, z in P)
        bas = [(x, z + min(0.0, creux) - d) for x, z in (a, b)]
    else:
        bas = [(x, z - d) for x, z in P]
    H0 = float(v.get("h_rampe") or 0.9) if rampe else float(v.get("d_limon") or 0.0)
    plus = 0.10 if rampe else 0.0
    if rampe and ec.tendue(v) and v.get("chaperon") != ec.REDANS:        # ligne tendue : le minimum du palier règle aussi la volée, sans ressaut
        H0, plus = ec.sur_palier(H0), 0.0
    haut = [(0.0, h + H0), (n * g, (n + 1) * h + H0), (n * g + plus * g / h, (n + 1) * h + H0 + plus), (fin, (n + 1) * h + H0 + plus)]
    return {"marches": marches, "sous_face": P, "bas": bas, "haut": haut, "debord": d, "rampe": rampe, "sol": rampe and ec.au_sol(dict(v, structure=s))}


def schema_rampe(v, W, Ht):
    """La rampe en élévation, devant l'escalier dont on voit la sous-face : ce qu'elle prolonge, et de combien elle descend plus bas."""
    r = dessous_rampe(v)
    if r is None:
        return []
    tout = r["haut"] + r["bas"] + r["sous_face"]
    x1, z0, z1 = max(q[0] for q in tout), min(q[1] for q in tout), max(q[1] for q in tout)
    k = min((W - 120.0) / x1, (Ht - 24.0) / (z1 - z0))
    ox = (W - k * x1) / 2.0
    T = lambda L: [(ox + k * x, Ht - 12.0 - k * (z - z0)) for x, z in L]
    out = [("f", T(r["haut"] + r["bas"][::-1]), "beton", "rampe")]
    if r["rampe"]:
        out.append(("f", T(r["haut"] + [(x, z - 0.06) for x, z in r["haut"][::-1]]), "pierre", "chaperon"))
    out += [("l", T(r["marches"]), "fil", None), ("l", T(r["sous_face"]), "fil", None)]
    if r["rampe"]:
        a, b = T([(r["marches"][5][0], r["marches"][5][1])])[0], None
        b = T([(r["marches"][5][0], r["marches"][5][1] + float(v.get("h_rampe") or 0.9))])[0]
        out.append(("c", "h_rampe", LETTRES["h_rampe"], b[0], b[1], a[0], a[1], 0))
    if not r["sol"]:
        x = x1 * 0.97
        lire = lambda L: [za + (zb - za) * (x - xa) / (xb - xa) for (xa, za), (xb, zb) in zip(L, L[1:]) if xa <= x <= xb][0]
        a, b = T([(x, lire(r["sous_face"])), (x, lire(r["bas"]))])
        if r["debord"] > 0:
            nom = "debord" if r["rampe"] else "retombee"
            out.append(("c", nom, LETTRES[nom], a[0], a[1], b[0], b[1], 26))
    return out


def perron(c):
    """Le perron, en axonométrie, dans un carré de côté c : pas de vignette du sélecteur pour lui."""
    n, large, palier = 4, 5.0, 3.0
    # x monte vers la droite et le fond, y (la largeur) vers la gauche et le fond, z vers le haut
    P = lambda x, y, z: (c * (0.46 + 0.075 * x - 0.075 * y), c * (0.86 - 0.036 * x - 0.036 * y - 0.075 * z))
    out = []
    for i in range(n - 1, -1, -1):       # du fond vers l'avant : joue, contremarche, dessus
        x0, x1, z = float(i), (i + 1.0 if i < n - 1 else i + palier), i + 1.0
        out.append(("f", [P(x0, 0, 0), P(x1, 0, 0), P(x1, 0, z), P(x0, 0, z)], "pierre", None))
        out.append(("f", [P(x0, 0, z - 1), P(x0, large, z - 1), P(x0, large, z), P(x0, 0, z)], "beton", None))
        out.append(("f", [P(x0, 0, z), P(x1, 0, z), P(x1, large, z), P(x0, large, z)], "dessus", None))
    return out


def habillage(spec, sans):
    """sans : escalier.sans_effet."""
    noms = [p.name for p in list(spec["general"]) + [q for _t, ps in spec["tabs"] for q in ps]]
    options = dict((p.name, p.options) for p in spec["general"])
    h = {"onglets": ONGLETS, "courts": dict(COURTS), "lettres": LETTRES, "parties": PARTIES, "volume": VOLUME, "regle": "reglement",
         "schemas": {MARCHES: schema_marches, TOURNANT: lambda v, w, t: schema_tournant(v, w, t, sans), CONSTRUCTION: schema_construction,
                     "Rampe": schema_rampe},
         "sans_effet": sans, "controle": controle,
         "vides": {TOURNANT: "Un escalier droit n'a ni tournant ni palier : rien à régler ici."},
         "images_dans": {"structure": [(k, COURT_CONSTRUCTION[k], None, coupe(k)) for k, _l in ec.CONSTRUCTIONS],
                         "retour": [(k, COURT_RETOUR[k], None, retour(k)) for k, _l in er.CHOIX if k in COURT_RETOUR],
                         "sens": [(ep.GAUCHE, "À gauche", None, "gauche"), (ep.DROITE, "À droite", None, "droite")]}}
    if "forme" in noms:
        h["images"] = {"nom": "forme", "courant": lambda v: v.get("forme"),
                       "choix": [(f, COURT_FORME.get(f, lab), cat.image("MAIN:GDL_Escalier|%s" % f), perron(84.0) if f == ep.PERRON else None)
                                 for f, lab in options["forme"]]}
    if "largeur_auto" in noms:
        h["courts"]["largeur"] = "Passage"
    return h

