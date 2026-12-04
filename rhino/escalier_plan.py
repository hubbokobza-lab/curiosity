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
]
GAUCHE, DROITE = "gauche", "droite"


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


def nombre_hauteurs(H, h_cible):
    return max(2, int(round(H / max(h_cible, 0.05))))


def calcul(v):
    """Valeurs de l'objet -> dict : n, h, giron, marches, arrivee (ar_g, ar_d), foulee [(x, y, z)]."""
    H, W, g = v["hauteur"], v["largeur"], v["giron"]
    n = max(2, int(v["nb_hauteurs"]))
    h = H / n
    forme = v.get("forme", DROIT)
    nb_bal = max(2, int(v.get("nb_balancees", 3)))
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
    i = avant + 1   # niveau du palier ou de la première balancée
    if forme == PALIER:
        P = max(v.get("long_palier", W), 0.1)
        m.append(_marche(i, "palier", (x1, 0.0), (x1, -W), (x1 + P, 0.0), (x1 + P, -W)))
        m += volee((x1 + P, 0.0), (1.0, 0.0), apres, i + 1, W, g)
    elif forme == QUART:
        m.append(_marche(i, "palier", (x1, 0.0), (x1, -W), (x1, 0.0), (x1 + W, 0.0),
                         [(x1, 0.0)], [(x1, -W), (x1 + W, -W), (x1 + W, 0.0)]))
        m += volee((x1, 0.0), (0.0, 1.0), apres, i + 1, W, g)
    elif forme == QUART_BALANCE:
        m += balancees((x1, 0.0), W, nb_bal, i)
        m += volee((x1, 0.0), (0.0, 1.0), apres, i + nb_bal, W, g)
    elif forme == DEMI:
        P = max(v.get("long_palier", W), 0.1)
        j = max(v.get("jour", 0.1), 0.0)
        m.append(_marche(i, "palier", (x1, 0.0), (x1, -W), (x1, j), (x1, j + W),
                         [(x1, 0.0), (x1, j)],
                         [(x1, -W), (x1 + P, -W), (x1 + P, j + W), (x1, j + W)]))
        m += volee((x1, j), (-1.0, 0.0), apres, i + 1, W, g)
    if m:
        arrivee = (m[-1]["ar_g"], m[-1]["ar_d"])
    else:
        arrivee = ((0.0, 0.0), (0.0, -W))

    if tournant and v.get("sens", GAUCHE) == DROITE:
        m = [_miroir(x, W) for x in m]
        arrivee = (_sym(arrivee[1], W), _sym(arrivee[0], W))

    return {"n": n, "h": h, "giron": g, "largeur": W, "hauteur": H, "marches": m,
            "arrivee": arrivee, "foulee": foulee(m, arrivee, h, n)}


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


# -- Réglementation (plaquette FIB « Escalier en béton, savoir appliquer la réglementation ») --------
# hmin/hmax : hauteur de marche ; gmin/gmax : giron sur la ligne de foulée ; lmin : largeur entre murs ;
# nez : débord maximal du nez sur la contremarche ; vmin/vmax : marches par volée ;
# foulee : distance de la ligne de foulée au côté intérieur (None : 50 cm du mur extérieur, habitat individuel)
REGLES = [
    ("individuel", "Habitation individuelle",
     dict(hmin=0.0, hmax=0.18, gmin=0.24, gmax=None, lmin=0.80, nez=None, vmin=1, vmax=None, foulee=None)),
    ("collectif", "Habitation collective (parties communes)",
     dict(hmin=0.0, hmax=0.17, gmin=0.28, gmax=None, lmin=1.20, nez=0.01, vmin=1, vmax=None, foulee=0.60)),
    ("travail", "Lieux de travail (code du travail)",
     dict(hmin=0.13, hmax=0.17, gmin=0.28, gmax=0.36, lmin=0.80, nez=None, vmin=3, vmax=25, foulee=0.60)),
    ("erp", "ERP, IOP",
     dict(hmin=0.13, hmax=0.16, gmin=0.28, gmax=None, lmin=1.40, nez=0.01, vmin=3, vmax=25, foulee=0.60)),
    ("libre", "Aucun contrôle", None),
]


def regle(cle):
    for k, _lab, r in REGLES:
        if k == cle:
            return r
    return None


def distance_foulee(r, W):
    """Distance de la ligne de foulée au côté intérieur du tournant."""
    if r and r["foulee"] is not None:
        return min(r["foulee"], W / 2.0)
    # habitat individuel : 35 cm du mur extérieur pour 80 cm, 50 cm pour 120 cm (interpolé)
    ext = 0.35 + (min(max(W, 0.8), 1.2) - 0.8) * (0.15 / 0.4)
    return max(W - ext, W / 2.0) if W > 0.8 else W / 2.0


def volees_de(marches):
    """Nombre de marches de chaque volée (les paliers coupent les volées, pas les balancées)."""
    out, cur = [], 0
    for mc in marches:
        if mc["type"] == "palier":
            out.append(cur)
            cur = 0
        else:
            cur += 1
    out.append(cur + 1)   # + la dernière hauteur (arrivée)
    return out


def controle(v, res=None):
    """Liste des écarts à la règle choisie (vide : conforme)."""
    r = regle(v.get("reglement", "libre"))
    if not r:
        return []
    res = res or calcul(v)
    h, g, W = res["h"], res["giron"], res["largeur"]
    cm = lambda x: "%.1f cm" % (x * 100)
    e = []
    if h > r["hmax"] + 1e-6:
        e.append("hauteur %s > %s" % (cm(h), cm(r["hmax"])))
    if h < r["hmin"] - 1e-6:
        e.append("hauteur %s < %s" % (cm(h), cm(r["hmin"])))
    gs = [("giron", g)]
    bal = [m for m in res["marches"] if m["type"] == "balancee"]
    if bal:
        # giron des balancées sur la ligne de foulée (arc autour du pivot) et giron extérieur
        df = distance_foulee(r, W)
        ang = math.pi / 2.0 / len(bal)
        gs.append(("giron balancé sur la foulée", df * ang))
        ext = max(sum(_dist(a, b) for a, b in zip(m["droite"], m["droite"][1:])) for m in bal)
        if ext > 0.42 + 1e-6 and r["foulee"] is not None:
            e.append("giron extérieur des balancées %s > 42 cm" % cm(ext))
    for nom, gg in gs:
        if gg < r["gmin"] - 1e-6:
            e.append("%s %s < %s" % (nom, cm(gg), cm(r["gmin"])))
        if r["gmax"] and gg > r["gmax"] + 1e-6:
            e.append("%s %s > %s" % (nom, cm(gg), cm(r["gmax"])))
        b = 2 * h + gg
        if not (0.60 - 1e-6 <= b <= 0.64 + 1e-6):
            e.append("2h + g = %s hors 60-64 cm (%s)" % (cm(b), nom))
    if W < r["lmin"] - 1e-6:
        e.append("largeur %s < %s entre murs" % (cm(W), cm(r["lmin"])))
    if r["nez"] is not None and v.get("structure") == "limons" and v.get("nez", 0) > r["nez"] + 1e-6:
        e.append("débord de nez %s > %s" % (cm(v["nez"]), cm(r["nez"])))
    for nb in volees_de(res["marches"]):
        if r["vmax"] and nb > r["vmax"]:
            e.append("volée de %d marches > %d" % (nb, r["vmax"]))
        if nb < r["vmin"]:
            e.append("volée de %d marches < %d" % (nb, r["vmin"]))
    return e
