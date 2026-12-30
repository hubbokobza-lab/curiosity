# -*- coding: utf-8 -*-
"""Escaliers : calcul du plan (Python pur, sans Rhino, testable en Python 3 comme en IronPython 2.7).

Repère local, en mètres : départ au point (0, 0, 0), première volée vers +x, largeur vers -y
(l'origine est le coin gauche de la première marche, vu en montant). Les escaliers qui tournent
sont calculés en tournant à gauche, puis retournés (y -> -largeur - y) s'ils tournent à droite.

Chaque marche (les paliers aussi) est un dict :
  niveau   : rang de la hauteur de marche (1 = première marche), dessus à z = niveau * h
  type     : « marche », « balancee » ou « palier »
  av_g, av_d : avant gauche et avant droit (le nez de marche, au-dessus de la contremarche)
  ar_g, ar_d : arrière gauche et arrière droit
  gauche, droite : côtés, de l'avant vers l'arrière (extrémités comprises)
"""
from __future__ import division, print_function, absolute_import
import math

DROIT, PALIER, QUART, QUART_BALANCE, DEMI = "droit", "palier", "quart", "quart_balance", "demi"
FORMES = [
    (DROIT, "Droit, une volée"),
    (PALIER, "Droit avec palier intermédiaire"),
    (QUART, "Quart tournant avec palier"),
    (QUART_BALANCE, "Quart tournant balancé"),
    (DEMI, "Demi-tournant avec palier"),
    ("courbe", "Sur une ligne de foulée (courbe Rhino)"),
    ("tremie", "Dans une trémie (rectangle Rhino)"),
]
PERRON = "perron"                   # réglage de la fenêtre, pas une entrée du sélecteur
GAUCHE, DROITE = "gauche", "droite"
BALANCE, RAYONNANT = "balance", "rayonnant"
TRACES = [(BALANCE, "Balancé : les marches se resserrent peu à peu (collet de 10 cm si possible)"),
          (RAYONNANT, "Rayonnant : toutes partent du même angle (collet nul)")]


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def _mul(a, k):
    return (a[0] * k, a[1] * k)


def _marche(niveau, typ, av_g, av_d, ar_g, ar_d, gauche=None, droite=None):
    return {"niveau": niveau, "type": typ, "av_g": av_g, "av_d": av_d, "ar_g": ar_g, "ar_d": ar_d,
            "gauche": gauche or [av_g, ar_g], "droite": droite or [av_d, ar_d]}


def volee(p0, d, nb, niveau0, larg, giron):
    """nb marches droites depuis p0 (avant gauche), direction d (vecteur unitaire)."""
    droite = (d[1], -d[0])
    out = []
    for k in range(nb):
        ag = _add(p0, _mul(d, k * giron))
        ad = _add(ag, _mul(droite, larg))
        out.append(_marche(niveau0 + k, "marche", ag, ad, _add(ag, _mul(d, giron)), _add(ad, _mul(d, giron))))
    return out


def balancees(pivot, larg, nb, niveau0):
    """nb marches rayonnantes dans le carré d'angle [pivot.x, pivot.x+larg] x [pivot.y-larg, pivot.y],
    du bord bas (on arrive vers +x) au bord droit (on repart vers +y), autour du pivot (angle intérieur)."""
    x0, y0 = pivot
    coin = (x0 + larg, y0 - larg)

    def touche(theta):
        c, s = math.cos(theta), math.sin(theta)
        t = min(larg / -s if s < -1e-12 else 1e9, larg / c if c > 1e-12 else 1e9)
        return (x0 + c * t, y0 + s * t)

    angles = [math.radians(-90.0 + 90.0 * m / nb) for m in range(nb + 1)]
    out = []
    for m in range(nb):
        a, b = touche(angles[m]), touche(angles[m + 1])
        dr = [a]
        if angles[m] < math.radians(-45) - 1e-9 and angles[m + 1] > math.radians(-45) + 1e-9:
            dr.append(coin)
        dr.append(b)
        out.append(_marche(niveau0 + m, "balancee", pivot, a, pivot, b, [pivot], dr))
    return out


def long_palier(v):
    """Profondeur d'un palier droit, d'un demi-tour ou d'un perron : la largeur de l'escalier, rampes et limons compris des deux
    côtés, sauf si une autre est demandée. Le palier d'un quart tournant est toujours carré."""
    W = float(v["largeur"])
    return W if v.get("palier_auto") else max(float(v.get("long_palier") or W), 0.1)


def nombre_hauteurs(H, h_cible):
    return max(2, int(round(H / max(h_cible, 0.05))))


def calcul(v):
    """Valeurs de l'objet -> dict : n, h, giron, marches, arrivee (ar_g, ar_d), foulee [(x, y, z)]."""
    H, W, g = v["hauteur"], v["largeur"], v["giron"]
    n = max(2, int(v["nb_hauteurs"]))
    h = H / n
    forme = v.get("forme", DROIT)
    if forme == PERRON:                 # la volée de face, puis le palier, qui est la dernière hauteur
        m = volee((0.0, 0.0), (1.0, 0.0), n - 1, 1, W, g)
        x, P = (n - 1) * g, long_palier(v)
        m.append(_marche(n, "palier", (x, 0.0), (x, -W), (x + P, 0.0), (x + P, -W)))
        arrivee = ((x + P, 0.0), (x + P, -W))
        return {"n": n, "h": h, "giron": g, "largeur": W, "hauteur": H, "marches": m, "perron": True,
                "arrivee": arrivee, "foulee": foulee(m, arrivee, h, n)}
    nb_bal = max(2, int(v.get("nb_balancees", 3)))
    remplace = None
    if forme == QUART_BALANCE and n - 1 < nb_bal:       # plus de marches rayonnantes que de marches : la forme la plus proche
        if n - 1 >= 2:
            remplace = ("%d marches rayonnantes impossibles avec %d hauteurs. Dessiné : quart tournant balancé à %d marches rayonnantes."
                        % (nb_bal, n, n - 1))
            nb_bal = n - 1
        else:
            remplace = ("Quart tournant balancé impossible avec %d hauteurs : il lui faut 2 marches rayonnantes. Dessiné : quart tournant "
                        "avec palier." % n)
            forme = QUART
    tournant = forme in (PALIER, QUART, DEMI, QUART_BALANCE)
    # marches avant le palier ou le tournant
    reste = n - 1 - (nb_bal if forme == QUART_BALANCE else 1)
    avant = int(v.get("nb_avant", 0))
    if tournant:
        if avant <= 0:
            avant = (reste + 1) // 2
        avant = max(0, min(avant, reste))
    else:
        avant = n - 1
    apres = reste - avant if tournant else 0

    m = volee((0.0, 0.0), (1.0, 0.0), avant, 1, W, g)
    x1 = avant * g
    decale = 0.0
    if forme in (QUART, DEMI) and v.get("retour"):
        import escalier_retour as er
        decale = er.decalage(v, h, g, max(v.get("jour", 0.1), 0.0) if forme == DEMI else None)
    i = avant + 1   # niveau du palier ou de la première balancée
    if forme == PALIER:
        P = long_palier(v)
        m.append(_marche(i, "palier", (x1, 0.0), (x1, -W), (x1 + P, 0.0), (x1 + P, -W)))
        m += volee((x1 + P, 0.0), (1.0, 0.0), apres, i + 1, W, g)
    elif forme == QUART:
        m.append(_marche(i, "palier", (x1, 0.0), (x1, -W), (x1, decale), (x1 + W, decale),
                         [(x1, 0.0)] + ([(x1, decale)] if decale else []), [(x1, -W), (x1 + W, -W), (x1 + W, decale)]))
        m += volee((x1, decale), (0.0, 1.0), apres, i + 1, W, g)
    elif forme == QUART_BALANCE:
        m = (_quart_balance(avant, n - 1, W, g, limite_au_mur(v, W)) if v.get("trace_quart") == BALANCE else None) or \
            m + balancees((x1, 0.0), W, nb_bal, i) + volee((x1, 0.0), (0.0, 1.0), apres, i + nb_bal, W, g)
    elif forme == DEMI:
        P = long_palier(v)
        j = max(v.get("jour", 0.1), 0.0)
        x2 = x1 - decale                # la seconde volée part plus loin : les deux lignes de rampe se rejoignent à la même hauteur
        m.append(_marche(i, "palier", (x1, 0.0), (x1, -W), (x2, j), (x2, j + W),
                         [(x1, 0.0), (x1, j)] + ([(x2, j)] if decale else []),
                         [(x1, -W), (x1 + P, -W), (x1 + P, j + W), (x2, j + W)]))
        m += volee((x2, j), (-1.0, 0.0), apres, i + 1, W, g)
    if m:
        arrivee = (m[-1]["ar_g"], m[-1]["ar_d"])
    else:
        arrivee = ((0.0, 0.0), (0.0, -W))

    if tournant and v.get("sens", GAUCHE) == DROITE:
        m = [_miroir(x, W) for x in m]
        arrivee = (_sym(arrivee[1], W), _sym(arrivee[0], W))

    out = {"n": n, "h": h, "giron": g, "largeur": W, "hauteur": H, "marches": m,
           "arrivee": arrivee, "foulee": foulee(m, arrivee, h, n)}
    if remplace:
        out["forme_dessinee"] = remplace
    return out


def limite_au_mur(v, W):
    """(distance au jour, giron à ne pas dépasser contre le mur) pour l'usage choisi, ou None."""
    import escalier_construction as ec
    r = regle(v.get("reglement", "libre"))
    return (W - ec.emprise(v), r["gext"] - 1e-3) if r and r["gext"] else None


def _quart_balance(avant, N, W, g, mur=None):
    """Quart tournant balancé : girons égaux sur la foulée, au milieu ou à 50 cm du jour au-delà de 1 m de large, collets
    qui se resserrent peu à peu vers l'angle (Compagnons du Devoir, t. 8, p. 253-260). None si la place manque."""
    import escalier_tremie as et
    f = min(W / 2.0, 0.50)
    x = avant * g
    y = N * g - x - math.pi * f / 2.0
    if x < 0.30 or y < 0.30:
        return None
    try:
        return et.balancer([(0.0, 0.0), (x, 0.0), (x, y)], [(0.0, -W), (x + W, -W), (x + W, y)], f, N, mur=mur)[0]
    except et.Impossible:
        return None


def plan(v):
    """Plan de l'escalier : le long de la ligne de foulée si l'objet en a une, sinon selon sa forme."""
    if v.get("forme") == TREMIE:
        import escalier_tremie
        return escalier_tremie.plan(v)
    if v.get("_foulee"):
        return calcul_courbe(v)
    return calcul(v)


def _sym(p, W):
    return (p[0], -W - p[1])


def _miroir(mc, W):
    """Retourne une marche (y -> -W - y) : la gauche devient la droite."""
    s = lambda pts: [_sym(p, W) for p in pts]
    return {"niveau": mc["niveau"], "type": mc["type"],
            "av_g": _sym(mc["av_d"], W), "av_d": _sym(mc["av_g"], W),
            "ar_g": _sym(mc["ar_d"], W), "ar_d": _sym(mc["ar_g"], W),
            "gauche": s(mc["droite"]), "droite": s(mc["gauche"])}


def contour(mc):
    """Contour fermé de la marche (sans répéter le premier point), à partir de l'avant gauche."""
    ring = [mc["av_g"], mc["av_d"]] + mc["droite"][1:] + [mc["ar_g"]] + list(reversed(mc["gauche"][1:-1]))
    out = []
    for p in ring:
        if not out or _dist(out[-1], p) > 1e-9:
            out.append(p)
    if len(out) > 1 and _dist(out[0], out[-1]) < 1e-9:
        out.pop()
    return out


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _mil(a, b):
    return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)


def centre(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def foulee(marches, arrivee, h, n):
    """Ligne de foulée : milieu de chaque nez de marche (et centre des paliers), puis l'arrivée."""
    pts = []
    for mc in marches:
        z = mc["niveau"] * h
        a = _mil(mc["av_g"], mc["av_d"])
        pts.append((a[0], a[1], z))
        if mc["type"] == "palier":
            c = centre(contour(mc))
            pts.append((c[0], c[1], z))
    a = _mil(arrivee[0], arrivee[1])
    pts.append((a[0], a[1], n * h))
    return pts


def resume(r):
    """Texte court pour la console : nombre de marches, hauteur, giron, Blondel, reculement."""
    h, g = r["h"], r["giron"]
    return ("%d hauteurs de %.1f cm, giron %.1f cm, 2h + g = %.1f cm"
            % (r["n"], h * 100, g * 100, (2 * h + g) * 100))


# -- Règles ----------------------------------------------------------------------------------------
# Trois natures d'écart, plus la place (voir docs/generateur-escalier.md) :
#   TEXTE   : écrit dans un arrêté, le code du travail ou le règlement de sécurité ;
#   METIER  : règle de l'art chiffrée par la profession, référence retenue par l'éditeur (plaquette de la Fédération de l'industrie du béton,
#             « Escalier en béton, savoir appliquer la réglementation », 2018) ; un texte y renvoie parfois sans chiffre ;
#   CONSEIL : usage ou confort, n'empêche rien ;
#   PLACE   : l'escalier sort de la trémie.
TEXTE, METIER, CONSEIL, PLACE = "texte", "metier", "conseil", "place"
BLOQUANTES = (PLACE, TEXTE, METIER)

FIB = "règle de l'art, plaquette FIB"
ART = "règle de l'art"
LOGEMENT = "arrêté du 24/12/2015, art. 12"
COMMUNES = "arrêté du 24/12/2015, art. 6.1"
EXISTANT = "arrêté du 26/02/2007, art. 4, qui renvoie à l'arrêté du 24/12/2015, art. 6.1"
ERP_ACCES = "arrêté du 20/04/2017, art. 7-1"
ERP_EXISTANT = "arrêté du 08/12/2014, art. 7, 7.1"
GARDE_CORPS = "NF P01-012 de novembre 2024, 5.2"
CIRCULAIRE = "circulaire du 30/11/2007, annexe 8"
# Le chapitre R. 4216 est abrogé le 01/01/2027 : il reste applicable aux projets dont l'autorisation est demandée avant. Ensuite,
# code de la construction, R. 144-1 et suivants, et un arrêté auquel il renvoie pour les chiffres : pas encore lu.
AVANT_2027 = " (projets déposés avant 2027)"
TRAVAIL = "code du travail, R. 4216-12" + AVANT_2027
TRAVAIL_LARGEUR = "code du travail, R. 4216-5" + AVANT_2027

# hmin/hmax : hauteur de marche ; gmin/gmax : giron ; lmin : passage entre murs, ou du mur au noyau ; l_texte : minimum du texte, sous lmin ;
# nez : débord maximal du nez ; vmin/vmax : marches par volée (le palier et le plancher d'arrivée ne comptent pas) ;
# foulee : où se mesure le giron d'un tournant ("mur" : logement, distance au mur selon la largeur ; nombre : distance au
# noyau ou au jour) ; gext : giron au mur, strictement inférieur ; blondel : nature de l'écart sur 2h + g ;
# vmin vaut 3 partout : exigé par un texte en ERP et au travail, règle de l'agence ailleurs, paliers compris ;
# palier : nature de l'écart sur les paliers ; src : (nature, source) de chaque valeur ;
# l_norme : (passage normal entre mains courantes, condition pour descendre sous lui) ; bouts : hauteur minimale de la première et de la dernière
# contremarche, qui sont obligatoires ; recouvre : recouvrement des marches quand il n'y a pas de contremarche ;
# continu : un escalier tournant est balancé en continu, sans palier intermédiaire.
REGLES = [
    ("individuel", "Habitation individuelle",
     dict(hmin=0.0, hmax=0.18, gmin=0.24, gmax=None, lmin=0.80, nez=0.01, vmin=3, vmax=None, foulee="mur", gext=None,
          blondel=CONSEIL, palier=CONSEIL, src=dict(
              hmax=(TEXTE, LOGEMENT), gmin=(TEXTE, LOGEMENT), lmin=(TEXTE, LOGEMENT), 
              nez=(METIER, "« débord excessif » interdit sans chiffre par l'art. 12 ; 1 cm : plaquette FIB"), palier=ART))),
    # 1,00 m entre mains courantes (art. 6.1) + 2 mains courantes de 10 cm = 1,20 m entre murs. Autour d'un fût rond de 40 cm au
    # plus, une seule main courante est exigée (art. 6.1, 3°) : 1,10 m.
    ("collectif", "Habitation collective (parties communes)",
     dict(hmin=0.0, hmax=0.17, gmin=0.28, gmax=None, lmin=1.20, l_fut=1.10, fut_max=0.40, nez=0.01, vmin=3, vmax=None,
          foulee=0.60, gext=None, blondel=CONSEIL, palier=CONSEIL, bouts=0.10, src=dict(
              hmax=(TEXTE, COMMUNES), gmin=(TEXTE, COMMUNES), lmin=(TEXTE, COMMUNES), bouts=(TEXTE, COMMUNES),
              nez=(METIER, "« débord excessif » interdit sans chiffre par l'art. 6.1 ; 1 cm : plaquette FIB"), palier=ART))),
    # Mêmes chiffres que le neuf pour ce qu'on modifie ; l'art. 4 admet 0,80 m entre mains courantes, soit 1,00 m entre murs, quand un
    # élément porteur l'impose.
    ("collectif_existant", "Parties communes existantes (travaux)",
     dict(hmin=0.0, hmax=0.17, gmin=0.28, gmax=None, lmin=1.00, l_norme=(1.00, "admis seulement si un mur, un poteau ou une poutre porteuse l'impose"),
          nez=0.01, vmin=3, vmax=None, foulee=0.60, gext=None, blondel=CONSEIL, palier=CONSEIL, bouts=0.10, src=dict(
              hmax=(TEXTE, EXISTANT), gmin=(TEXTE, EXISTANT), lmin=(TEXTE, EXISTANT), bouts=(TEXTE, EXISTANT),
              nez=(METIER, "« débord excessif » interdit sans chiffre par l'art. 6.1 ; 1 cm : plaquette FIB"), palier=ART))),
    # R. 4216-12, 4° et 8° : marches « conformes aux règles de l'art », sans chiffre ; les chiffres sont ceux de la plaquette FIB.
    # R. 4216-5 : une unité de passage = 0,90 m, deux = 1,40 m. La plaquette demande deux unités : 1,40 m ; sous 0,90 m, c'est le
    # texte qui n'est plus respecté. Sans contremarche, les marches se recouvrent de 5 cm (R. 4216-12, 2°).
    ("travail", "Lieux de travail (code du travail)",
     dict(hmin=0.13, hmax=0.17, hbon=0.16, gmin=0.28, gmax=0.36, lmin=1.40, l_texte=0.90, nez=None, recouvre=0.05, vmin=3, vmax=25, foulee=0.60, gext=0.42,
          continu=1, blondel=METIER, palier=TEXTE, src=dict(recouvre=(TEXTE, TRAVAIL), continu=(TEXTE, TRAVAIL),
              hmin=(METIER, FIB), hmax=(METIER, FIB), gmin=(METIER, FIB), gmax=(METIER, FIB), lmin=(METIER, FIB),
              vmin=(TEXTE, TRAVAIL), vmax=(TEXTE, TRAVAIL), gext=(TEXTE, TRAVAIL), palier=TRAVAIL))),
    # 1,20 m entre mains courantes (art. 7-1) + 2 x 10 cm = 1,40 m entre murs. 13 cm au moins n'est pas dans l'arrêté.
    # 3 marches au moins : CO 35 ; 25 au plus : CO 55 ; tournants : CO 56 ; recouvrement sans contremarche : CO 51.
    ("erp", "ERP, IOP",
     dict(hmin=0.13, hmax=0.16, gmin=0.28, gmax=None, lmin=1.40, nez=0.01, recouvre=0.05, vmin=3, vmax=25, foulee=0.60, gext=0.42,
          continu=1, blondel=CONSEIL, palier=TEXTE, bouts=0.10, src=dict(
              bouts=(TEXTE, ERP_ACCES), recouvre=(TEXTE, "règlement ERP, CO 51"), continu=(TEXTE, "règlement ERP, CO 56"),
              hmin=(METIER, FIB), hmax=(TEXTE, ERP_ACCES), gmin=(TEXTE, ERP_ACCES), lmin=(TEXTE, ERP_ACCES), nez=(TEXTE, ERP_ACCES),
              vmin=(TEXTE, "règlement ERP, CO 35"), vmax=(TEXTE, "règlement ERP, CO 55"), gext=(TEXTE, "règlement ERP, CO 56"),
              palier="règlement ERP, CO 55"))),
    # 1,00 m entre mains courantes, soit 1,20 m entre murs ; une seule main courante si la seconde fait passer sous 1,00 m : 1,10 m.
    # L'arrêté de 2014 ne limite pas le débord du nez.
    ("erp_existant", "ERP existant (travaux)",
     dict(hmin=0.13, hmax=0.17, gmin=0.28, gmax=None, lmin=1.10, 
          nez=None, recouvre=0.05, vmin=3, vmax=25, foulee=0.60, gext=0.42, continu=1, blondel=CONSEIL, palier=TEXTE, bouts=0.10, src=dict(
              hmin=(METIER, FIB), hmax=(TEXTE, ERP_EXISTANT), gmin=(TEXTE, ERP_EXISTANT), lmin=(TEXTE, ERP_EXISTANT),
              bouts=(TEXTE, ERP_EXISTANT), recouvre=(TEXTE, "règlement ERP, CO 51"), continu=(TEXTE, "règlement ERP, CO 56"),
              vmin=(TEXTE, "règlement ERP, CO 35"), vmax=(TEXTE, "règlement ERP, CO 55"), gext=(TEXTE, "règlement ERP, CO 56"),
              palier="règlement ERP, CO 55"))),
    ("libre", "Aucun contrôle (escalier ancien, relevé)", None),
]

# Où se mesure le giron d'un tournant dans les parties communes : l'arrêté ne le dit pas. La circulaire de 2007 et la plaquette
# disent à 50 cm du mur : c'est la valeur par défaut. Sa cage type (2,80 m, noyau de 30 cm, 18 degrés par marche) y donne 28 cm.
JOUR60, MUR50, JOUR50 = "jour60", "mur50", "jour50"
MESURES = [
    (MUR50, "À 50 cm du mur (circulaire de 2007, plaquette FIB)"),
    (JOUR60, "À 60 cm du jour ou du noyau"),
    (JOUR50, "À 50 cm du jour"),
]
MESURE_DEFAUT = MUR50

BLONDEL = (0.60, 0.64)
ECHAPPEE, ECHAPPEE_BONNE = 2.00, 2.20       # plaquette FIB ; aucun texte trouvé qui la fixe pour un escalier
COLLET_MIN, COLLET_BON = 0.06, 0.10         # largeur côté jour d'une marche balancée
VOLEE_MINI = 3                              # jamais moins de 3 marches de suite
H_GARDE_CORPS = 0.90                        # garde-corps du rampant, à l'aplomb des nez de marche ; 1,00 m sur palier
VOLEE_BOIS = 25                             # NF DTU 36.3 P3 : conseil quand l'usage ne limite pas la volée
PALIER_MEME_SENS = 1.00                     # CO 55, R. 4216-12 : longueur supérieure à 1 m


def regle(cle):
    for k, _lab, r in REGLES:
        if k == cle:
            return r
    return None


def ligne_giron(r, W, mesure=MESURE_DEFAUT):
    """(distance au côté intérieur, libellé) de la ligne où se contrôle le giron d'un tournant."""
    f = r["foulee"] if r else 0.60
    if f == "mur":   # logement : 35 cm du mur pour 80 cm d'emmarchement, 50 cm pour 120 cm (interpolé entre les deux)
        ext = 0.35 + (min(max(W, 0.8), 1.2) - 0.8) * (0.15 / 0.4)
        return max(W - ext, W / 2.0), "à %d cm du mur" % round(ext * 100)
    if r and r["gext"] is None and mesure == MUR50:      # parties communes seulement : ailleurs le texte impose 60 cm du noyau
        return max(W - 0.50, W / 2.0), "à %d cm du mur" % round(min(0.50, W / 2.0) * 100)
    if r and r["gext"] is None and mesure == JOUR50:
        f = 0.50
    f = min(f, W / 2.0)
    return f, "à %d cm du jour ou du noyau" % round(f * 100)


def distance_foulee(r, W, mesure=MESURE_DEFAUT):
    return ligne_giron(r, W, mesure)[0]


def volees_de(marches):
    """Nombre de marches de chaque volée : les paliers coupent les volées, pas les balancées. Le palier et le plancher
    d'arrivée ne comptent pas."""
    out, cur = [], 0
    for mc in marches:
        if mc["type"] == "palier":
            out.append(cur)
            cur = 0
        else:
            cur += 1
    out.append(cur)
    return out


TOL = 5e-4   # 0,5 mm : un giron de 27,99 cm affiché 28,0 cm n'est pas signalé


def _longueur(pts):
    return sum(_dist(a, b) for a, b in zip(pts, pts[1:]))


def _a_mi(pts, u):
    """Point à la fraction u de la longueur de pts."""
    if len(pts) == 1:
        return pts[0]
    return point_a(pts, _cumul(pts), u * _longueur(pts))[0]


def _dist_ligne(p, pts):
    if len(pts) == 1:
        return _dist(p, pts[0])
    m = None
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2)) if l2 > 1e-18 else 0.0
        d = math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
        m = d if m is None else min(m, d)
    return m


def cote_interieur(marches, k):
    """Côté du jour à la marche k : « gauche » ou « droite », celui des deux qui est le plus court autour d'elle."""
    v = marches[max(0, k - 2):k + 3]
    g, d = sum(_longueur(m["gauche"]) for m in v), sum(_longueur(m["droite"]) for m in v)
    return "gauche" if g <= d else "droite"


def _au_jour(a, b, bord, dist):
    """Point du segment a -> b (du jour vers le mur) situé à dist du bord intérieur."""
    f1 = _dist_ligne(b, bord) - dist
    if f1 <= 0:
        return b
    t0, t1, f0 = 0.0, 1.0, _dist_ligne(a, bord) - dist
    if f0 >= 0:
        return a
    for _i in range(40):       # fausse position, corrigée (Illinois) : trois ou quatre tours au lieu de vingt
        t = t1 - f1 * (t1 - t0) / (f1 - f0)
        f = _dist_ligne((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), bord) - dist
        if abs(f) < 1e-6:
            break
        if f * f1 < 0:
            t0, f0 = t1, f1
        else:
            f0 /= 2.0
        t1, f1 = t, f
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def giron_a(marches, k, dist):
    """Giron de la marche k mesuré le long de la ligne située à dist du bord intérieur (jour ou noyau)."""
    ci = cote_interieur(marches, k)
    ce = "droite" if ci == "gauche" else "gauche"
    bord = []
    for m in marches[max(0, k - 3):k + 4]:
        for p in m[ci]:
            if not bord or _dist(bord[-1], p) > 1e-9:
                bord.append(p)
    pts = []
    for i in range(5):
        u = i / 4.0
        pts.append(_au_jour(_a_mi(marches[k][ci], u), _a_mi(marches[k][ce], u), bord, dist))
    return _longueur(pts)


def _cm(x):
    return ("%.1f" % (x * 100)).rstrip("0").rstrip(".").replace(".", ",") + " cm"


def _m(x):
    return ("%.2f m" % x).replace(".", ",")


def adapter(v, courbe=False):
    """Réglages d'un escalier mis en accord avec le programme qu'on vient de choisir. Seul ce qui ne le respecte pas change ;
    sur une ligne de foulée, le nombre de marches et le giron viennent de sa longueur."""
    r = regle(v.get("reglement", "libre"))
    if not r:
        return v
    import escalier_construction as ec
    import escalier_mains as em
    em.proposer(v)
    v["largeur"] = max(float(v["largeur"]), round(em.largeur_proposee(v) + 4e-5, 4))
    if v.get("forme") in (PALIER, DEMI) and long_palier(v) < v["largeur"]:
        v["long_palier"] = v["largeur"]
    if r["nez"] is not None and "nez" in v:
        v["nez"] = min(v["nez"], r["nez"])
    if r.get("bouts") and not v.get("contremarches", 1):       # l'outil ne sait pas dessiner la première et la dernière seules
        v["contremarches"] = 1
    if r.get("recouvre") and "nez" in v and ec.sans_contremarche(v, v.get("structure")):
        v["nez"] = max(v["nez"], r["recouvre"])
    if v.get("rampe", ec.AUCUN) != ec.AUCUN:
        v["h_rampe"] = max(v.get("h_rampe", H_GARDE_CORPS), H_GARDE_CORPS)
    if courbe:
        return v
    H = float(v["hauteur"])
    n = max(int(v["nb_hauteurs"]), int(math.ceil(H / r["hmax"] - 1e-9)))
    if r["hmin"] and H / n < r["hmin"]:
        n = max(int(H / r["hmin"] + 1e-9), int(math.ceil(H / r["hmax"] - 1e-9)), 2)
    h = H / n
    g = min(max(float(v["giron"]), BLONDEL[0] - 2 * h), BLONDEL[1] - 2 * h)
    g = max(g, r["gmin"])
    v["nb_hauteurs"], v["h_marche"], v["giron"] = n, h, round(min(g, r["gmax"]) if r["gmax"] else g, 4)
    return v


def palier_propose(v, n):
    """Quand l'usage limite la volée (25 marches en ERP et au travail) et que n hauteurs la dépassent : un escalier droit reçoit un
    palier intermédiaire, un escalier à palier voit ses marches réparties de part et d'autre. Renvoie la phrase à montrer, ou None
    si rien ne change. Un seul palier : au-delà de deux volées pleines, l'écart reste signalé. La forme choisie ensuite à la main
    est gardée (constrain n'appelle ceci que si la hauteur, le nombre de marches ou l'usage vient de changer)."""
    r = regle(v.get("reglement", "libre"))
    if not r or not r["vmax"] or v.get("forme") not in (DROIT, PALIER, QUART, DEMI):
        return None
    vmax, src = r["vmax"], r["src"]["vmax"][1]
    if v["forme"] == DROIT:
        if n - 1 <= vmax:
            return None
        v["forme"], v["nb_avant"] = PALIER, 0              # aussi long que l'escalier est large ; 1 m ou moins est signalé, pas agrandi
        return "Palier intermédiaire ajouté : %d marches de suite, %d au plus par volée (%s)." % (n - 1, vmax, src)
    reste, k = n - 2, int(v.get("nb_avant") or 0)          # marches hors palier ; 0 : par moitié
    avant = max(0, min(k, reste)) if k > 0 else (reste + 1) // 2
    if max(avant, reste - avant) <= vmax or (reste + 1) // 2 > vmax:
        return None
    v["nb_avant"] = 0
    return "Marches réparties de part et d'autre du palier : %d au plus par volée (%s)." % (vmax, src)


def _courte(k, mini):
    return ("volée trop courte : %d marche(s), %d au moins" % (k, mini)) if k else "une seule hauteur isolée après un palier"


def alertes(v, res=None):
    """Écarts à la règle choisie : [{nature, regle, mesure, limite, texte, source}]. Vide : rien à signaler.
    regle : clé courte (« passage », « giron »...) ; texte : phrase à montrer."""
    r = regle(v.get("reglement", "libre"))
    res = res or plan(v)
    import escalier_construction as ec
    h, g, W, marches = res["h"], res["giron"], res["largeur"] - ec.emprise(v), res["marches"]
    s = ec.retenue(v, res)
    out = []

    def dire(cle, nature, source, mesure, limite, texte):
        out.append({"nature": nature, "regle": cle, "mesure": mesure, "limite": limite, "texte": texte, "source": source})

    b = 2 * h + g
    if not (BLONDEL[0] - TOL <= b <= BLONDEL[1] + TOL):
        dire("2h+g", r["blondel"] if r else CONSEIL, FIB if r else ART, b, BLONDEL[0] if b < BLONDEL[0] else BLONDEL[1],
             "le pas (2 hauteurs + 1 giron) fait %s, il doit rester entre 60 et 64" % _cm(b))
    if res.get("perron"):
        P = res["marches"][-1]
        if not (0.13 - TOL <= h <= 0.15 + TOL):
            dire("perron", CONSEIL, ec.LIVRE + ", p. 244", h, 0.13 if h < 0.13 else 0.15, "marches de perron de %s : 13 à 15 usuels" % _cm(h))
        if not 3 <= res["n"] <= 15:
            dire("perron", CONSEIL, ec.LIVRE + ", p. 244 et 353", res["n"], 15, "perron de %d marches : 3 à 15 usuelles" % res["n"])
        if mesure_palier(P)[0] < 1.0 - TOL:
            dire("palier", CONSEIL, ART, mesure_palier(P)[0], 1.0, "palier de %s : il faut pouvoir s'y tenir en ouvrant la porte" % _m(mesure_palier(P)[0]))
        marches = marches[:-1]                           # le palier est l'arrivée, il ne commence pas une volée
    if res.get("palier_arrivee"):                        # au niveau de l'étage : il ne commence pas une volée non plus
        marches = marches[:-1]
    if s in (ec.BETON, ec.CREMAILLERE) and v.get("ep_paillasse", 0.18) < 0.10 - TOL:
        dire("paillasse", CONSEIL, ec.LIVRE + ", p. 262", v["ep_paillasse"], 0.10, "paillasse de %s : 10 cm au moins, 12 usuels" % _cm(v["ep_paillasse"]))
    if ec.a_rampe(v, s) and v.get("h_rampe", H_GARDE_CORPS) < H_GARDE_CORPS - TOL:
        dire("garde-corps", METIER if r else CONSEIL, GARDE_CORPS, v["h_rampe"], H_GARDE_CORPS,
             "rampe trop basse : %s au-dessus des nez de marche, 90 cm au moins" % _cm(v["h_rampe"]))
    if not r:
        k = min(volees_de(marches))
        if k < VOLEE_MINI:
            dire("volée courte", CONSEIL, ART, k, VOLEE_MINI, _courte(k, VOLEE_MINI))
        return out
    src = r["src"]
    if h > r["hmax"] + TOL:
        dire("hauteur", src["hmax"][0], src["hmax"][1], h, r["hmax"],
             "marches trop hautes : %s, %s au plus" % (_cm(h), _cm(r["hmax"])))
    elif r.get("hbon") and h > r["hbon"] + TOL:
        dire("sans ascenseur", CONSEIL, FIB, h, r["hbon"], "marches de %s : %s au plus s'il n'y a pas d'ascenseur"
             % (_cm(h), _cm(r["hbon"])))
    if h < r["hmin"] - TOL:
        dire("hauteur mini", src["hmin"][0], src["hmin"][1], h, r["hmin"],
             "marches trop basses : %s, %s au moins" % (_cm(h), _cm(r["hmin"])))
    # giron : marches droites, puis marches tournantes sur la ligne de mesure
    lim = "%s au moins" % _cm(r["gmin"])
    if g < r["gmin"] - TOL:
        dire("giron", src["gmin"][0], src["gmin"][1], g, r["gmin"], "marches trop peu profondes : giron de %s, %s" % (_cm(g), lim))
    bal = [k for k, m in enumerate(marches) if m["type"] == "balancee"]
    if r["gmax"] and g > r["gmax"] + TOL:
        dire("giron maxi", src["gmax"][0], src["gmax"][1], g, r["gmax"],
             "marches trop profondes : giron de %s, %s au plus" % (_cm(g), _cm(r["gmax"])))
    if bal:
        mesure = v.get("mesure_giron") or MESURE_DEFAUT
        d, ou = ligne_giron(r, W, mesure)
        if res.get("alpha"):   # hélice : toutes les marches sont égales
            G, X = [(res["fut_rayon"] + d) * res["alpha"]], [(res["fut_rayon"] + W) * res["alpha"]]
        else:
            G = [giron_a(marches, k, d) for k in bal]
            X = [giron_a(marches, k, W) for k in bal] if r["gext"] else []
        n_, s_ = src["gmin"]
        if r["gext"]:
            s_ = "ligne à 60 cm : " + src["gext"][1] + " ; %s : %s" % (_cm(r["gmin"]), s_)
        elif r["foulee"] == "mur":
            s_ += " ; lieu de mesure : plaquette FIB"
        elif mesure == MUR50:
            s_ += " ; lieu de mesure : " + CIRCULAIRE
        if min(G) < r["gmin"] - TOL and not (g < r["gmin"] - TOL and min(G) >= g - TOL):
            dire("giron tournant", n_, s_, min(G), r["gmin"],
                 "marches tournantes trop étroites : giron de %s mesuré %s, %s" % (_cm(min(G)), ou, lim))
        if r["gmax"] and max(G) > r["gmax"] + TOL and g <= r["gmax"] + TOL:
            dire("giron maxi", src["gmax"][0], src["gmax"][1], max(G), r["gmax"],
                 "marches tournantes trop profondes : giron de %s mesuré %s, %s au plus" % (_cm(max(G)), ou, _cm(r["gmax"])))
        if r["gext"]:
            if max(X) >= r["gext"] - 5e-5:
                dire("giron au mur", src["gext"][0], src["gext"][1], max(X), r["gext"],
                     "marches tournantes trop larges au mur : %s, moins de 42 cm" % _cm(max(X)))
            else:
                mur = max(max(_longueur(marches[k]["gauche"]), _longueur(marches[k]["droite"])) for k in bal)
                if mur >= r["gext"] - 5e-5:
                    dire("giron dans l'angle", CONSEIL, "mesure à faire confirmer", mur, r["gext"],
                         "dans l'angle de la cage, une marche longe le mur sur %s : la règle des 42 cm est vérifiée sur l'arc" % _cm(mur))
        c = min(min(_longueur(marches[k]["gauche"]), _longueur(marches[k]["droite"])) for k in bal)
        if c < COLLET_BON - TOL:
            dire("collet", CONSEIL, ART, c, COLLET_BON, "collet (largeur de marche côté jour) de %s, %s"
                 % (_cm(c), "6 cm au moins" if c < COLLET_MIN - TOL else "viser 10 cm"))
        pivot = [k for k in bal if min(_longueur(marches[k]["gauche"]), _longueur(marches[k]["droite"])) < 1e-3]
        if r.get("continu") and (len(pivot) > 1 or any(m["type"] == "palier" for m in marches)):
            dire("balancement", src["continu"][0], src["continu"][1], len(pivot), 0,
                 "un escalier tournant se balance en continu, sans marches rayonnantes ni palier intermédiaire")
    import escalier_mains as em
    X, pm, ou = em.libre(v, res), em.exige(v, res), "entre mains courantes" if v.get("reglement") in em.ENTRE else "entre murs"
    if X < pm - TOL:
        n_, s_ = src["lmin"]
        if X < r.get("l_texte", 0) - TOL:      # sous le minimum du texte lui-même
            n_, s_ = TEXTE, "%s : %s au moins ; %s : %s" % (TRAVAIL_LARGEUR, _cm(r["l_texte"]), _cm(pm), s_)
        dire("passage", n_, s_, X, pm, "passage trop étroit : %s %s, %s au moins" % (_cm(X), ou, _cm(pm)))
    elif r.get("l_norme") and X < r["l_norme"][0] - TOL:
        dire("passage réduit", CONSEIL, src["lmin"][1], X, r["l_norme"][0],
             "passage de %s %s au lieu de %s : %s" % (_cm(X), ou, _cm(r["l_norme"][0]), r["l_norme"][1]))
    elif v.get("reglement") == "erp_existant" and em.exigees(v, res) == [em.MUR] and not res.get("fut"):
        dire("passage réduit", CONSEIL, src["lmin"][1], X, pm, "une seule main courante, sur le mur : la seconde ferait passer sous 1 m")
    ouvert = ec.sans_contremarche(v, s) and not res.get("perron")
    if ouvert and r.get("bouts"):
        dire("contremarches", src["bouts"][0], src["bouts"][1], 0.0, r["bouts"],
             "la première et la dernière marche doivent avoir une contremarche de 10 cm au moins")
    elif r.get("bouts") and h < r["bouts"] - TOL:
        dire("contremarches", src["bouts"][0], src["bouts"][1], h, r["bouts"], "contremarche de %s : 10 cm au moins en bas et en haut" % _cm(h))
    if ouvert and r.get("recouvre") and v.get("nez", 0) < r["recouvre"] - TOL:
        dire("recouvrement", src["recouvre"][0], src["recouvre"][1], v.get("nez", 0), r["recouvre"],
             "sans contremarche, les marches doivent se recouvrir de %s : débord de %s" % (_cm(r["recouvre"]), _cm(v.get("nez", 0))))
    # le débord se mesure par rapport à la contremarche : sans elle, c'est le recouvrement qui compte
    if r["nez"] is not None and s in ec.AVEC_NEZ and not ouvert and not res.get("perron") and v.get("nez", 0) > r["nez"] + TOL:
        dire("nez", src["nez"][0], src["nez"][1], v["nez"], r["nez"],
             "nez de marche trop débordant : %s, %s au plus" % (_cm(v["nez"]), _cm(r["nez"])))
    vol = volees_de(marches)
    if r["vmax"] and max(vol) > r["vmax"]:
        dire("volée", src["vmax"][0], src["vmax"][1], max(vol), r["vmax"],
             "volée trop longue : %d marches, %d au plus avant un palier" % (max(vol), r["vmax"]))
    elif not r["vmax"] and max(vol) > VOLEE_BOIS:
        dire("volée longue", CONSEIL, "NF DTU 36.3 P3, escaliers en bois", max(vol), VOLEE_BOIS,
             "volée de %d marches : un palier toutes les %d au plus est d'usage" % (max(vol), VOLEE_BOIS))
    if min(vol) < r["vmin"]:
        n_, s_ = src.get("vmin", (METIER, ART))
        dire("volée courte", n_, s_, min(vol), r["vmin"], _courte(min(vol), r["vmin"]))
    for mc in marches:
        if mc["type"] != "palier":
            continue
        L, droit = mesure_palier(mc)
        if droit and L <= PALIER_MEME_SENS + 1e-9:
            dire("palier", r["palier"], src["palier"], L, PALIER_MEME_SENS,
                 "palier trop court entre deux volées de même sens : %s, plus de 1 m%s"
                 % (_cm(L), " ; élargir l'escalier ou fixer la longueur du palier" if v.get("palier_auto") else ""))
        elif not droit and L < W - TOL:
            dire("palier", r["palier"], src["palier"], L, W,
                 "palier moins large que l'escalier : %s pour %s" % (_cm(L), _cm(W)))
    return out


def mesure_palier(mc):
    """(profondeur du palier dans le sens de la montée, vrai si les deux volées vont dans le même sens)."""
    a, b = mc["av_g"], mc["av_d"]
    l = _dist(a, b) or 1.0
    n = ((a[1] - b[1]) / l, (b[0] - a[0]) / l)      # sens de la montée : la droite est à droite
    prof = max((p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in contour(mc))
    c, d = mc["ar_g"], mc["ar_d"]
    m = _dist(c, d) or 1.0
    n2 = ((c[1] - d[1]) / m, (d[0] - c[0]) / m)
    return prof, n[0] * n2[0] + n[1] * n2[1] > 0.999


def controle(v, res=None):
    """Phrases des écarts qui comptent (texte, règle de métier, place), avec leur source. Vide : conforme."""
    return ["%s (%s)" % (x["texte"], x["source"]) for x in alertes(v, res) if x["nature"] in BLOQUANTES]


# -- Échappée ----------------------------------------------------------------------------------------
def dessous(v, h, g):
    """Du dessus d'une marche au point le plus bas de ce qui la porte ; et la même chose pour un palier."""
    pente = math.sqrt(1.0 + (h / max(g, 0.05)) ** 2)
    if v.get("structure") == "limons":
        return max(h, v.get("h_limon", 0.30) * pente - v.get("d_limon", 0.05)), max(v.get("ep_marche", 0.04), v.get("h_limon", 0.30))
    import escalier_construction as ec
    return ec.dessous(v, h, g)


def _dans(P, x, y):
    k = False
    for i in range(len(P)):
        (x0, y0), (x1, y1) = P[i - 1], P[i]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            k = not k
    return k


def echappee_propre(v, res, superpose=False):
    """(hauteur libre la plus faible, où) sous l'escalier lui-même, et sous le même escalier à l'étage du dessus s'il est
    superposé. (None, "") si rien ne passe au-dessus."""
    h, marches = res["h"], res["marches"]
    import escalier_construction as ec
    F = ec.fonds(v, res)
    P = [contour(m) for m in marches]
    B = [(min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q)) for q in P]
    mieux = (None, "")
    for i, mc in enumerate(marches):
        z = mc["niveau"] * h
        pts = []
        for u in (0.1, 0.5, 0.9):
            a, b = _a_mi(mc["gauche"], u), _a_mi(mc["droite"], u)
            pts += [(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])) for t in (0.1, 0.5, 0.9)]
        for k, haut in enumerate(marches):
            bas = haut["niveau"] * h - F[k]
            for et, nom in ((0.0, "sous l'escalier lui-même"), (res["hauteur"], "sous l'escalier de l'étage du dessus")):
                if (et and not superpose) or (not et and k <= i + 1) or bas + et <= z:
                    continue
                if mieux[0] is not None and bas + et - z >= mieux[0]:
                    continue
                if any(B[k][0] < p[0] < B[k][2] and B[k][1] < p[1] < B[k][3] and _dans(P[k], p[0], p[1]) for p in pts):
                    mieux = (bas + et - z, nom)
    return mieux


def tremie_a_prevoir(res, dalle, echappee=ECHAPPEE):
    """Marches qui passent sous le plancher d'arrivée avec l'échappée demandée, et trémie qu'il faut pour les autres :
    (nombre de marches sous le plancher, longueur, largeur)."""
    k = max(0, int(math.floor((res["hauteur"] - dalle - echappee) / res["h"] + 1e-6)))
    reste = [m for m in res["marches"] if m["niveau"] > k]
    k = min(k, len(res["marches"]))
    if not reste:
        return k, 0.0, 0.0
    # dans l'axe de la première volée : la trémie d'un escalier courbe est celle de son rectangle
    P = [p for m in reste for p in contour(m)]
    return k, max(p[0] for p in P) - min(p[0] for p in P), max(p[1] for p in P) - min(p[1] for p in P)


# -- Escalier le long d'une ligne de foulée (courbe dessinée dans Rhino) -------------------------
# La courbe est la ligne de foulée, en plan, du départ (pied de la 1re contremarche) à l'arrivée
# (nez du palier d'arrivée). Les marches sont réparties à giron constant sur elle ; dans les
# tournants, les contremarches sont balancées : du côté où elles se resserreraient, leur pied est
# reporté sur les marches voisines pour garder un giron minimal (giron_min) côté jour.
COURBE = "courbe"
CONTINU, VOISINES = "continu", "voisines"
BALANCEMENTS = [(CONTINU, "Balancement continu : girons égaux, la foulée s'arrondit à l'angle"),
                (VOISINES, "Report sur les marches voisines (réglages ci-dessous)")]
TREMIE = "tremie"


def _cumul(pts):
    c = [0.0]
    for a, b in zip(pts, pts[1:]):
        c.append(c[-1] + _dist(a, b))
    return c


def _nettoie(pts):
    out = []
    for p in pts:
        if not out or _dist(out[-1], p) > 1e-6:
            out.append((float(p[0]), float(p[1])))
    # supprime les sommets alignés
    res = [out[0]] if out else []
    for i in range(1, len(out) - 1):
        a, b, c = res[-1], out[i], out[i + 1]
        cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cr) > 1e-9 * max(1.0, _dist(a, b) * _dist(b, c)):
            res.append(b)
    if len(out) > 1:
        res.append(out[-1])
    return res


def _normales(pts):
    """Normale gauche de chaque segment."""
    ns = []
    for a, b in zip(pts, pts[1:]):
        d = _dist(a, b) or 1.0
        ns.append((-(b[1] - a[1]) / d, (b[0] - a[0]) / d))
    return ns


def decale(pts, dist):
    """Polyligne décalée à gauche de dist (négatif : à droite), sommets en onglet."""
    ns = _normales(pts)
    out = []
    for i, p in enumerate(pts):
        if i == 0:
            n = ns[0]
        elif i == len(pts) - 1:
            n = ns[-1]
        else:
            a, b = ns[i - 1], ns[i]
            m = (a[0] + b[0], a[1] + b[1])
            dot = a[0] * b[0] + a[1] * b[1]
            k = 1.0 / max(0.15, (1.0 + dot) / 2.0) ** 0.5   # 1 / cos(demi-angle), borné
            lm = math.hypot(m[0], m[1]) or 1.0
            n = (m[0] / lm * k, m[1] / lm * k)
        out.append((p[0] + n[0] * dist, p[1] + n[1] * dist))
    return out


def point_a(pts, cum, s):
    """Point et indice de segment à l'abscisse curviligne s."""
    s = max(0.0, min(s, cum[-1]))
    for i in range(len(pts) - 1):
        if s <= cum[i + 1] + 1e-12 or i == len(pts) - 2:
            l = cum[i + 1] - cum[i] or 1.0
            f = (s - cum[i]) / l
            a, b = pts[i], pts[i + 1]
            return (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])), i
    return pts[-1], len(pts) - 2


def _projette(pts, cum, p, i_pref):
    """Abscisse curviligne du point de pts le plus proche de p (segments voisins de i_pref d'abord)."""
    best = None
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy or 1e-12
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
        q = (a[0] + t * dx, a[1] + t * dy)
        d = _dist(p, q) + 1e-6 * abs(i - i_pref)
        if best is None or d < best[0]:
            best = (d, cum[i] + t * (cum[i + 1] - cum[i]))
    return best[1]


def balance(sig, total, dmin, fenetre):
    """Écarts entre stations ramenés à dmin au moins, en reprenant l'excédent sur les voisines
    (pondération décroissante sur fenetre marches de part et d'autre). Extrémités fixes."""
    sig = [max(0.0, min(total, s)) for s in sig]
    sig[0], sig[-1] = 0.0, total
    d = [b - a for a, b in zip(sig, sig[1:])]
    m = len(d)
    if m == 0:
        return sig
    dmin = min(dmin, total / m * 0.999)
    for _it in range(20 * m):
        k = min(range(m), key=lambda i: d[i])
        manque = dmin - d[k]
        if manque <= 1e-7:
            break
        w = fenetre
        while True:
            don = [(j, (w + 1 - abs(j - k)) * (d[j] - dmin)) for j in range(max(0, k - w), min(m, k + w + 1))
                   if j != k and d[j] > dmin + 1e-9]
            cap = sum(d[j] - dmin for j, _p in don)
            if cap >= manque - 1e-9 or w >= m:
                break
            w += 1
        poids = sum(p for _j, p in don) or 1.0
        pris = 0.0
        for j, p in don:
            q = min(d[j] - dmin, manque * p / poids)
            d[j] -= q
            pris += q
        d[k] += pris
        if pris <= 1e-9:
            break
    out = [0.0]
    for x in d:
        out.append(out[-1] + x)
    out[-1] = total
    return out


def _coupe(a, p, pts, cum, s_pref):
    """Intersection de la droite (a, p), au-delà de p, avec la polyligne pts : abscisse la plus
    proche de s_pref, ou None."""
    dx, dy = p[0] - a[0], p[1] - a[1]
    res = []
    for i in range(len(pts) - 1):
        q0, q1 = pts[i], pts[i + 1]
        ex, ey = q1[0] - q0[0], q1[1] - q0[1]
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        t = ((q0[0] - a[0]) * ey - (q0[1] - a[1]) * ex) / den
        u = ((q0[0] - a[0]) * dy - (q0[1] - a[1]) * dx) / den
        if t >= 1.0 - 1e-9 and -1e-9 <= u <= 1.0 + 1e-9:
            res.append(cum[i] + u * (cum[i + 1] - cum[i]))
    if not res:
        return None
    return min(res, key=lambda s: abs(s - s_pref))


def nombre_blondel(H, L, hmax, cible=0.63, gmin=0.0, gmax=1.0):
    """Nombre de hauteurs n (h = H/n, giron g = L/(n-1)) le plus proche de 2h + g = cible, avec h <= hmax
    et, si possible, gmin <= g <= gmax."""
    best = None
    for n in range(max(2, int(math.ceil(H / hmax - 1e-9))), 120):
        h, g = H / n, L / (n - 1)
        hors = 0 if gmin - 1e-6 <= g <= gmax + 1e-6 else 1
        e = (hors, abs(2 * h + g - cible))
        if best is None or e < best[0]:
            best = (e, n)
    return best[1] if best else 2


def _ligne(v):
    """La foulée de l'escalier : v["_foulee"], ou la partie où il s'arrête (escalier_arret)."""
    if v.get("_arret"):
        import escalier_arret
        return escalier_arret.ligne(v)
    return _nettoie(v["_foulee"])


def _bord_foulee(v):
    W = float(v["largeur"])
    return max(0.05, min(W - 0.05, v.get("foulee_g", 0.0) or W / 2.0))


def _ligne_brisee(v, N):
    """Marches balancées et foulée arrondie d'une ligne à angles vifs ; None : courbe lisse, place insuffisante, ou ancien tracé."""
    if v.get("balancement", VOISINES) != CONTINU:
        return None
    import escalier_tremie as et
    try:
        return et.sur_ligne(_ligne(v), float(v["largeur"]), _bord_foulee(v), N, limite_au_mur(v, float(v["largeur"])))
    except et.Impossible:
        return None


def longueur_utile(v):
    """Longueur de la foulée réellement parcourue : la ligne dessinée, moins ce que coupent les arrondis aux angles."""
    P = _ligne(v)
    L = _cumul(P)[-1]
    if len(P) > 2 and v.get("balancement", VOISINES) == CONTINU:
        x = _ligne_brisee(v, max(2, int(round(L / 0.29))))
        if x:
            return _cumul(x[1])[-1]
    return L


def remede_ligne(v):
    """Ce qu'il faut changer à la ligne pour que l'escalier devienne conforme."""
    r = regle(v.get("reglement", "libre"))
    P, W = _ligne(v), v["largeur"]
    if r is None:
        return ""
    import escalier_mains as em
    larg = max(W, em.largeur_mini(v))
    phrase = "passer à %s de large" % _cm(larg) if larg > W else ""
    for i in range(0, 31):
        x = 0.1 * i
        Q = list(P)
        for k, j, part in ((0, 1, x / 2), (-1, -2, x / 2)):       # moitié à chaque bout
            d = _dist(Q[j], Q[k])
            Q[k] = (Q[k][0] + (Q[k][0] - Q[j][0]) * part / d, Q[k][1] + (Q[k][1] - Q[j][1]) * part / d)
        w = dict(v, _foulee=Q, _arret=None, largeur=larg)
        if v.get("nb_auto", 1):
            w["nb_hauteurs"] = nombre_blondel(v["hauteur"], longueur_utile(w), r["hmax"], gmin=r["gmin"], gmax=r["gmax"] or 1.0)
        if bloquants(w) or controle(w):
            continue
        if x:
            phrase += (" et " if phrase else "") + "allonger %s de %s environ" % ("l'escalier" if v.get("_arret") else "la ligne", _m(x))
        return "Pour être conforme : %s." % phrase if phrase else ""
    if any(m["type"] == "balancee" for m in plan(v)["marches"]):
        return "Pour être conforme : élargir ou supprimer les tournants, ou choisir un escalier avec palier (en un point ou dans une trémie)."
    return ""


def calcul_courbe(v):
    """Comme calcul(), mais le long de la ligne de foulée v["_foulee"] [(x, y)] (repère du bloc)."""
    if v.get("_arret") and v["_arret"][2] != "libre":                    # le reste de la courbe est un palier
        import escalier_arret
        return escalier_arret.avec_palier(v)
    H, W = v["hauteur"], v["largeur"]
    pts = _ligne(v)
    if len(pts) < 2:
        pts = [(0.0, 0.0), (1.0, 0.0)]
    cum = _cumul(pts)
    L = cum[-1]
    n = max(2, int(v["nb_hauteurs"]))
    h, g = H / n, L / (n - 1)
    fg = _bord_foulee(v)                            # distance de la foulée au bord gauche
    brisee = _ligne_brisee(v, n - 1) if len(pts) > 2 else None
    if brisee:
        marches, ligne = brisee
        c = _cumul(ligne)
        g = c[-1] / (n - 1)
        M = marches[-1]
        return {"n": n, "h": h, "giron": g, "largeur": W, "hauteur": H, "marches": marches, "arrivee": (M["ar_g"], M["ar_d"]),
                "foulee": [(p[0], p[1], h * (1.0 + s / g)) for p, s in zip(ligne, c)], "longueur": c[-1]}
    gpts, dpts = decale(pts, fg), decale(pts, -(W - fg))
    gcum, dcum = _cumul(gpts), _cumul(dpts)
    ns = _normales(pts)
    P, perp_g, perp_d = [], [], []
    for k in range(n):
        p, i = point_a(pts, cum, k * g)
        P.append(p)
        nrm = ns[i]
        perp_g.append(_projette(gpts, gcum, (p[0] + nrm[0] * fg, p[1] + nrm[1] * fg), i))
        perp_d.append(_projette(dpts, dcum, (p[0] - nrm[0] * (W - fg), p[1] - nrm[1] * (W - fg)), i))
    dmin = max(0.02, v.get("giron_min", 0.10))
    fen = max(1, int(v.get("nb_balancement", 4)))
    bal_g = balance(perp_g, gcum[-1], dmin, fen)
    bal_d = balance(perp_d, dcum[-1], dmin, fen)
    sg, sd = [], []
    for k in range(n):
        mg, md = abs(bal_g[k] - perp_g[k]), abs(bal_d[k] - perp_d[k])
        a, b = bal_g[k], bal_d[k]
        if mg > 1e-6 and mg >= md:     # côté gauche balancé : la contremarche passe par son pied et par la foulée
            x = _coupe(point_a(gpts, gcum, a)[0], P[k], dpts, dcum, perp_d[k])
            if x is not None:
                b = x
        elif md > 1e-6:
            x = _coupe(point_a(dpts, dcum, b)[0], P[k], gpts, gcum, perp_g[k])
            if x is not None:
                a = x
        sg.append(a)
        sd.append(b)
    sg[0], sd[0], sg[-1], sd[-1] = 0.0, 0.0, gcum[-1], dcum[-1]
    for k in range(1, n):   # garde-fou : pas de contremarches croisées
        if sg[k] < sg[k - 1] + 1e-4:
            sg[k] = bal_g[k]
        if sd[k] < sd[k - 1] + 1e-4:
            sd[k] = bal_d[k]

    def entre(spts, scum, s0, s1):
        return [q for q, c in zip(spts, scum) if s0 + 1e-6 < c < s1 - 1e-6]

    marches = []
    for k in range(n - 1):
        ag, ad = point_a(gpts, gcum, sg[k])[0], point_a(dpts, dcum, sd[k])[0]
        rg_, rd = point_a(gpts, gcum, sg[k + 1])[0], point_a(dpts, dcum, sd[k + 1])[0]
        mg, md = entre(gpts, gcum, sg[k], sg[k + 1]), entre(dpts, dcum, sd[k], sd[k + 1])
        droite = not mg and not md and abs((sg[k + 1] - sg[k]) - g) < 1e-4 and abs((sd[k + 1] - sd[k]) - g) < 1e-4
        marches.append(_marche(k + 1, "marche" if droite else "balancee", ag, ad, rg_, rd,
                               [ag] + mg + [rg_], [ad] + md + [rd]))
    arrivee = (point_a(gpts, gcum, sg[-1])[0], point_a(dpts, dcum, sd[-1])[0])
    fl = [(p[0], p[1], h * (1.0 + c / g)) for p, c in zip(pts, cum)]
    return {"n": n, "h": h, "giron": g, "largeur": W, "hauteur": H, "marches": marches,
            "arrivee": arrivee, "foulee": fl, "longueur": L}


# -- Blocages : cas où l'escalier ne peut pas être construit (message, et pas d'escalier faux) -----
GIRON_IMPOSSIBLE = 0.15   # en dessous, on ne pose pas le pied : pas d'escalier


def _seg_coupe(a, b, c, d):
    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cr(c, d, a), cr(c, d, b), cr(a, b, c), cr(a, b, d)
    return ((d1 > 1e-12 and d2 < -1e-12) or (d1 < -1e-12 and d2 > 1e-12)) and \
           ((d3 > 1e-12 and d4 < -1e-12) or (d3 < -1e-12 and d4 > 1e-12))


def se_recoupe(pts):
    """Vrai si deux segments non voisins de la polyligne se coupent."""
    n = len(pts) - 1
    for i in range(n):
        for j in range(i + 2, n):
            if _seg_coupe(pts[i], pts[i + 1], pts[j], pts[j + 1]):
                return True
    return False


def _tourne(a, b, c):
    """Angle (radians) dont tourne la polyligne au sommet b."""
    u, w = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
    return abs(math.atan2(u[0] * w[1] - u[1] * w[0], u[0] * w[0] + u[1] * w[1]))


def rayon_min(pts):
    """Rayon de courbure approché (cercle par trois sommets voisins), sur les parties lisses seulement
    (sommet qui tourne de moins de 20°). None si la ligne n'a que des angles vifs."""
    best = None
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        if _tourne(a, b, c) > math.radians(20):
            continue
        ab, bc, ca = _dist(a, b), _dist(b, c), _dist(c, a)
        aire2 = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        if aire2 < 1e-12:
            continue
        r = ab * bc * ca / (2.0 * aire2)
        best = r if best is None else min(best, r)
    return best


def segment_min_entre_angles(pts):
    """Plus court segment dont les deux bouts sont des angles vifs (>= 20°)."""
    best = None
    for i in range(1, len(pts) - 2):
        if _tourne(pts[i - 1], pts[i], pts[i + 1]) >= math.radians(20) and \
                _tourne(pts[i], pts[i + 1], pts[i + 2]) >= math.radians(20):
            d = _dist(pts[i], pts[i + 1])
            best = d if best is None else min(best, d)
    return best


def _retourne(pts, off):
    """Vrai si un segment du décalage est retourné ou si le décalage se recoupe : les marches se croisent."""
    for (a, b), (c, d) in zip(zip(pts, pts[1:]), zip(off, off[1:])):
        # segment réduit à un point (U sans jour, foulée au milieu) : admis ; retourné : les marches se croisent
        if _dist(c, d) > 1e-3 and (b[0] - a[0]) * (d[0] - c[0]) + (b[1] - a[1]) * (d[1] - c[1]) < 0:
            return True
    return se_recoupe(off)


def bloquants(v):
    """Causes qui empêchent de construire l'escalier sur la ligne de foulée v["_foulee"] (liste vide : possible)."""
    cm = lambda x: ("%.0f cm" % (x * 100))
    m = lambda x: ("%.2f m" % x).replace(".", ",")
    pts = _ligne(v) if v.get("_foulee") else []
    L = _cumul(pts)[-1] if len(pts) > 1 else 0.0
    if L < 0.5:
        return ["ligne de foulée trop courte (%s en plan, 50 cm au moins)" % cm(L)]
    out = []
    if se_recoupe(pts):
        out.append("la ligne de foulée se recoupe en plan")
    H, W = float(v["hauteur"]), float(v["largeur"])
    n = max(2, int(v["nb_hauteurs"]))
    g = L / (n - 1)
    if g < GIRON_IMPOSSIBLE - TOL:
        r = regle(v.get("reglement", "libre"))
        gref = max(GIRON_IMPOSSIBLE, r["gmin"] if r else 0.0)
        out.append("ligne de foulée trop courte pour monter %s en %d hauteurs : longueur disponible %s, "
                   "il en faut %s au moins (%d girons de %s)" % (m(H), n, m(L), m((n - 1) * gref), n - 1, cm(gref)))
    if H / n > 0.25 + TOL:
        out.append("hauteur de marche %s : infranchissable (25 cm au plus) ; augmentez le nombre de hauteurs" % cm(H / n))
    fg = v.get("foulee_g", 0.0) or W / 2.0
    fg = max(0.05, min(W - 0.05, fg))
    if out and "recoupe" in out[0]:
        return out
    rmin, smin = rayon_min(pts), segment_min_entre_angles(pts)
    for cote, dist in (("gauche", fg), ("droit", -(W - fg))):
        if _retourne(pts, decale(pts, dist)):
            if rmin is not None and rmin < abs(dist) + 0.05:
                cause = "rayon de courbure mini %s" % cm(rmin)
            elif smin is not None:
                cause = "segment de %s entre deux angles" % cm(smin)
            else:
                cause = "rayon de courbure mini %s" % (cm(rmin) if rmin else "?")
            out.append("courbe trop serrée pour la largeur : %s, alors que la foulée est à %s du bord %s "
                       "(largeur %s) ; les marches se recoupent de ce côté" % (cause, cm(abs(dist)), cote, cm(W)))
    return out
