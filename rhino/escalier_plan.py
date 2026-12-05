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


def plan(v):
    """Plan de l'escalier : le long de la ligne de foulée si l'objet en a une, sinon selon sa forme."""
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


TOL = 5e-4   # 0,5 mm : un giron de 27,99 cm affiché 28,0 cm n'est pas signalé


def controle(v, res=None):
    """Liste des écarts à la règle choisie (vide : conforme)."""
    r = regle(v.get("reglement", "libre"))
    if not r:
        return []
    res = res or plan(v)
    h, g, W = res["h"], res["giron"], res["largeur"]
    cm = lambda x: ("%.1f cm" % (x * 100)).replace(".", ",")
    e = []
    if h > r["hmax"] + TOL:
        e.append("hauteur %s > %s" % (cm(h), cm(r["hmax"])))
    if h < r["hmin"] - TOL:
        e.append("hauteur %s < %s" % (cm(h), cm(r["hmin"])))
    gs = [("giron", g)]
    bal = [m for m in res["marches"] if m["type"] == "balancee"]
    longueur = lambda pts: sum(_dist(a, b) for a, b in zip(pts, pts[1:]))
    if bal and "longueur" in res:
        # ligne de foulée : giron constant ; côté extérieur : giron maximal des balancées
        ext = max(max(longueur(m["gauche"]), longueur(m["droite"])) for m in bal)
        if ext > 0.42 + TOL and r["foulee"] is not None:
            e.append("giron extérieur des balancées %s > 42 cm" % cm(ext))
    elif bal:
        # giron des balancées sur la ligne de foulée (arc autour du pivot) et giron extérieur
        df = distance_foulee(r, W)
        ang = math.pi / 2.0 / len(bal)
        gs.append(("giron balancé sur la foulée", df * ang))
        ext = max(sum(_dist(a, b) for a, b in zip(m["droite"], m["droite"][1:])) for m in bal)
        if ext > 0.42 + TOL and r["foulee"] is not None:
            e.append("giron extérieur des balancées %s > 42 cm" % cm(ext))
    for nom, gg in gs:
        if gg < r["gmin"] - TOL:
            e.append("%s %s < %s" % (nom, cm(gg), cm(r["gmin"])))
        if r["gmax"] and gg > r["gmax"] + TOL:
            e.append("%s %s > %s" % (nom, cm(gg), cm(r["gmax"])))
        b = 2 * h + gg
        if not (0.60 - TOL <= b <= 0.64 + TOL):
            e.append("2h + g = %s hors 60-64 cm (%s)" % (cm(b), nom))
    if W < r["lmin"] - TOL:
        e.append("largeur %s < %s entre murs" % (cm(W), cm(r["lmin"])))
    if r["nez"] is not None and v.get("structure") == "limons" and v.get("nez", 0) > r["nez"] + TOL:
        e.append("débord de nez %s > %s" % (cm(v["nez"]), cm(r["nez"])))
    for nb in volees_de(res["marches"]):
        if r["vmax"] and nb > r["vmax"]:
            e.append("volée de %d marches > %d" % (nb, r["vmax"]))
        if nb < r["vmin"]:
            e.append("volée de %d marches < %d" % (nb, r["vmin"]))
    return e


# -- Escalier le long d'une ligne de foulée (courbe dessinée dans Rhino) -------------------------
# La courbe est la ligne de foulée, en plan, du départ (pied de la 1re contremarche) à l'arrivée
# (nez du palier d'arrivée). Les marches sont réparties à giron constant sur elle ; dans les
# tournants, les contremarches sont balancées : du côté où elles se resserreraient, leur pied est
# reporté sur les marches voisines pour garder un giron minimal (giron_min) côté jour.
COURBE = "courbe"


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


def calcul_courbe(v):
    """Comme calcul(), mais le long de la ligne de foulée v["_foulee"] [(x, y)] (repère du bloc)."""
    H, W = v["hauteur"], v["largeur"]
    pts = _nettoie(v["_foulee"])
    if len(pts) < 2:
        pts = [(0.0, 0.0), (1.0, 0.0)]
    cum = _cumul(pts)
    L = cum[-1]
    n = max(2, int(v["nb_hauteurs"]))
    h, g = H / n, L / (n - 1)
    fg = v.get("foulee_g", 0.0) or W / 2.0          # distance de la foulée au bord gauche
    fg = max(0.05, min(W - 0.05, fg))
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
    pts = _nettoie(v.get("_foulee") or [])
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
