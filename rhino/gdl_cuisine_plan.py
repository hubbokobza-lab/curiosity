# -*- coding: utf-8 -*-
"""Cuisine : calcul du linéaire, sans Rhino (testable en Python 3 et IronPython 2.7).

Le tracé est la ligne du mur (le dos des meubles), en mètres, la pièce à droite du sens de tracé
(un tracé « pièce à gauche » est retourné par normaliser()). Chaque segment du tracé porte un
TRONÇON : une suite de modules posés côte à côte. Chaque sommet intérieur porte un COIN.

Module (dict, clés ASCII) :
    type     "bas" | "evier" | "plaques" | "lave_vaisselle" | "frigo" | "colonne" | "fileuse" | "vide"
    l        largeur (m)
    src      source de l'élément (gdl_repartition : "gdl:<nom>", "bloc:<nom>", "" = rôle du type)
    haut     élément au-dessus : "" (selon le type), "haut", "hotte", "aucun"
    src_haut source de l'élément haut ("" = rôle)
    epingle  1 : le module garde sa place et sa largeur quand le linéaire se recalcule
Coin (dict) : type "angle" | "transition" | "vide", src, src_haut.
Deux façons de traiter un sommet du tracé, selon ce qu'on passe en cote_angle : une longueur (meuble d'angle
de rangement, dans les angles droits rentrants) ou une Transition (à tout angle, une pièce pleine qui relie les
deux linéaires : voir coins_transition).

Disposition : {"troncons": [[module…] par segment], "coins": [coin… par sommet intérieur],
"signature": [longueurs arrondies]} — la signature dit sur quel tracé la disposition a été calculée.
"""
from __future__ import division, print_function, absolute_import
import math, copy

LARGEURS = (0.3, 0.4, 0.45, 0.6, 0.8, 0.9, 1.2)   # largeurs standard
STANDARD = 0.6
EPS = 1e-6
ARRONDI = 1e-4                  # largeurs arrondies au dixième de millimètre : un mur tourné ne perd pas un meuble pour si peu

# Types de modules : libellé, rôle de l'élément, élément haut par défaut, haut (colonne), sur le plan
TYPES = [
    ("bas", u"Meuble bas"),
    ("evier", u"Évier"),
    ("plaques", u"Plaques de cuisson"),
    ("lave_vaisselle", u"Lave-vaisselle"),
    ("frigo", u"Réfrigérateur (colonne)"),
    ("colonne", u"Colonne"),
    ("four", u"Colonne avec four"),
    ("fileuse", u"Fileuse (bouche le jeu)"),
    ("vide", u"Vide (plan de travail seul)"),
]
LIBELLE = dict(TYPES)
ROLE = {"bas": "bas", "evier": "bas", "plaques": "bas", "lave_vaisselle": "lave_vaisselle",
        "frigo": "frigo", "colonne": "colonne", "four": "colonne", "fileuse": "", "vide": ""}
SUR_PLAN = {"evier": "evier", "plaques": "plaques"}          # élément posé dans le plan de travail
HAUT_DEFAUT = {"bas": "haut", "evier": "haut", "plaques": "hotte", "lave_vaisselle": "haut",
               "frigo": "aucun", "colonne": "aucun", "four": "aucun", "fileuse": "aucun", "vide": "haut"}
GRAND = ("frigo", "colonne", "four")                                  # interrompent plan de travail et hauts
HAUTS = [("", u"Selon le type"), ("haut", u"Meuble haut"), ("hotte", u"Hotte"), ("etagere", u"Étagère"),
         ("aucun", u"Rien")]
COINS = [("angle", u"Meuble d'angle"), ("vide", u"Plan de travail seul")]
COINS_TRANSITION = [("transition", u"Angle de transition, sans rangement"), ("vide", u"Plan de travail seul")]
# Lettres du plan (fenêtre) : repère rapide de chaque type
LETTRE = {"bas": u"", "evier": u"Év", "plaques": u"Pl", "lave_vaisselle": u"LV", "frigo": u"Fr",
          "colonne": u"Col", "four": u"Four", "fileuse": u"", "vide": u"—"}


# ----------------------------------------------------------------------------
# Géométrie plane
# ----------------------------------------------------------------------------
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _norme(v):
    return math.hypot(v[0], v[1])


def _unit(v):
    n = _norme(v)
    return (v[0] / n, v[1] / n) if n > EPS else (1.0, 0.0)


def droite(d):
    """Normale à droite de la direction d (côté pièce)."""
    return (d[1], -d[0])


def ferme(pts):
    return len(pts) > 3 and _norme(_sub(pts[0], pts[-1])) < 1e-6


def nettoyer(pts):
    """Sommets confondus et sommets alignés retirés (coordonnées 2D ou 3D)."""
    out = []
    for p in pts:
        q = (float(p[0]), float(p[1]))
        if not out or _norme(_sub(q, out[-1])) > 1e-6:
            out.append(q)
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        u, v = _sub(b, a), _sub(c, b)
        if abs(u[0] * v[1] - u[1] * v[0]) < 1e-9 * max(1.0, _norme(u) * _norme(v)) and u[0] * v[0] + u[1] * v[1] > 0:
            del out[i]
        else:
            i += 1
    return out


def normaliser(pts, cote="droite"):
    """Tracé de travail : pièce à droite du sens de tracé."""
    pts = nettoyer(pts)
    return list(reversed(pts)) if cote == "gauche" else pts


def segments(pts):
    """[(a, b, longueur, direction unitaire)]"""
    return [(a, b, _norme(_sub(b, a)), _unit(_sub(b, a))) for a, b in zip(pts, pts[1:])]


def virage(d1, d2):
    """Angle signé de d1 vers d2 (radians, positif à gauche)."""
    return math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1])


# ----------------------------------------------------------------------------
# Coins
# ----------------------------------------------------------------------------
SEUIL = math.radians(10.0)      # sous cet angle, pas de module : les deux linéaires se coupent d'onglet
OUVERTURE = 0.65                # vantail le plus large, ou tiroir tiré : ce qui doit passer devant la façade voisine
JEU_ANGLE = 0.005               # entre une façade ouverte et ce qu'elle frôle
RELIEE = ("rentrant", "saillant", "onglet")      # natures d'un sommet traité en transition
TROP_COURT = 0.3                # en dessous, un segment ne reçoit aucun meuble


class Transition(float):
    """Longueur des meubles d'angle (float ordinaire) qui porte en plus les réglages de l'angle de transition :
    mini : largeur minimale d'un fileur (m) ; saillie : ce que la prise de main dépasse de la façade (m)."""

    def __new__(cls, longueur, mini=0.05, saillie=0.0):
        t = float.__new__(cls, longueur)
        t.mini, t.saillie = float(mini), float(saillie)
        return t


def largeur_fileur(a, mini=0.05, saillie=0.0):
    """Largeur d'un fileur d'angle rentrant ; a : virage (radians). Une porte ouverte à 90 degrés ou un tiroir tiré
    ne touche ni la façade fermée de l'autre côté, ni sa poignée."""
    t = math.pi - abs(a)                     # angle entre les deux façades, vu de la pièce
    portee = OUVERTURE * math.cos(t) if t < math.pi / 2.0 else 0.0
    return max(mini, saillie + (saillie + JEU_ANGLE + portee) / math.sin(t))


def coins_transition(pts, profondeur, reglage):
    """coins_du_trace en transition. nature : "rentrant" (deux fileurs), "saillant" (panneau d'habillage), "onglet" (angle
    presque plat), "serre" (les façades des deux côtés se croiseraient : rien à poser)."""
    segs = segments(pts)
    n = len(segs)
    paires = [(i, i + 1) for i in range(n - 1)] + ([(n - 1, 0)] if ferme(pts) else [])
    out, socle = [], []
    for i, j in paires:
        a = virage(segs[i][3], segs[j][3])
        s = profondeur * math.tan(min(abs(a), math.radians(175.0)) / 2.0) if a < 0 else 0.0
        f = largeur_fileur(a, reglage.mini, reglage.saillie) if a < 0 and abs(a) >= SEUIL else 0.0
        out.append(["onglet" if abs(a) < SEUIL else ("rentrant" if a < 0 else "saillant"), s + f, s + f])
        socle.append(s)
    for k, seg in enumerate(segs):           # mur trop court : ses fileurs se partagent ce qui reste
        avant = k - 1 if k > 0 else (len(out) - 1 if ferme(pts) else None)
        apres = k if k < len(out) else None
        bouts = [(c, q) for c, q in ((avant, 2), (apres, 1)) if c is not None]
        if sum(out[c][q] for c, q in bouts) <= seg[2] + EPS:
            continue
        reste = seg[2] - sum(socle[c] for c, _q in bouts)
        if reste < -EPS:
            for c, q in bouts:
                if socle[c] > 0:
                    out[c][0] = "serre"
            continue
        fileurs = sum(out[c][q] - socle[c] for c, q in bouts)
        for c, q in bouts:
            out[c][q] = socle[c] + (out[c][q] - socle[c]) * max(0.0, reste) / fileurs
    return [tuple(c) for c in out]


def segments_courts(pts, profondeur, cote_angle):
    """Segments sans place pour un meuble, en transition : [(rang, longueur libre)] ; un fileur les ferme."""
    if not hasattr(cote_angle, "mini"):
        return []
    serres = set()
    for i, c in enumerate(coins_transition(pts, profondeur, cote_angle)):
        if c[0] == "serre":
            serres.update((i, i + 1))
    return [(i, b - a) for i, (a, b) in enumerate(libre(pts, profondeur, cote_angle)) if b - a < TROP_COURT - EPS and i not in serres]


def alertes_angles(pts, profondeur, cote_angle):
    """Ce que la fenêtre et la ligne de commande disent des angles et des segments trop courts."""
    trans = hasattr(cote_angle, "mini")
    out = []
    for i in coins_serres(pts, profondeur, cote_angle):
        out.append(u"Coin %d : mur trop court, les façades se croiseraient ; angle laissé sans fileur" % (i + 1) if trans else
                   u"Coin %d : mur trop court pour le meuble d'angle (%g cm par mur), coin laissé vide" % (i + 1, round(cote_angle * 100, 1)))
    for i, l in segments_courts(pts, profondeur, cote_angle):
        out.append(u"Tronçon %d : trop court pour un meuble (%g cm libres), fermé par un fileur" % (i + 1, round(l * 100, 1)))
    return out


def choix_coins(nature):
    """Ce qu'on peut mettre à un sommet."""
    return COINS_TRANSITION if nature in RELIEE else COINS


def coin_neuf(nature):
    return "angle" if nature == "angle" else ("transition" if nature in RELIEE else "vide")


def coins_du_trace(pts, profondeur=0.6, cote_angle=1.0):
    """Pour chaque sommet intérieur : (nature, retrait sur le segment entrant, retrait sur le sortant).

    nature : "angle" (coin rentrant à angle droit : meuble d'angle), "biais" (coin rentrant d'un autre
    angle : les modules s'arrêtent avant de se toucher), "serre" (coin droit trop court pour le meuble
    d'angle : traité comme un biais), "sortant" (coin saillant : rien à retirer).
    Le meuble d'angle occupe cote_angle (m) sur chaque mur. cote_angle est une Transition : voir coins_transition."""
    if hasattr(cote_angle, "mini"):
        return coins_transition(pts, profondeur, cote_angle)
    segs = segments(pts)
    out = []
    n = len(segs)
    paires = [(i, i + 1) for i in range(n - 1)]
    if ferme(pts):
        paires.append((n - 1, 0))
    for i, j in paires:
        a = virage(segs[i][3], segs[j][3])
        if a < -math.radians(1.0):  # virage à droite : coin rentrant (la pièce est à droite)
            if abs(abs(a) - math.pi / 2) < math.radians(2.0):
                out.append(("angle", cote_angle, cote_angle))
            else:
                r = profondeur * math.tan(abs(a) / 2.0)
                out.append(("biais", r, r))
        else:
            out.append(("sortant", 0.0, 0.0))
    # meuble d'angle sans la place : un mur plus court que ce qu'il prend (deux coins d'un U étroit,
    # mur d'extrémité court). Le coin devient « serre » : pas de meuble d'angle, les modules s'arrêtent
    # à la profondeur du mur voisin, comme un coin en biais (le plan de travail le recouvre).
    for _tour in range(len(out)):
        change = False
        for k, (_a, _b, L, _d) in enumerate(segs):
            avant = out[k - 1] if k > 0 else (out[-1] if ferme(pts) and out else None)
            apres = out[k] if k < len(out) else None
            besoin = (avant[2] if avant else 0.0) + (apres[1] if apres else 0.0)
            if besoin <= L + EPS:
                continue
            for c in ((k - 1) % max(1, len(out)) if avant else None, k if apres else None):
                if c is not None and out[c][0] == "angle":
                    out[c] = ("serre", profondeur, profondeur)
                    change = True
        if not change:
            break
    return out


def coins_serres(pts, profondeur=0.6, cote_angle=1.0):
    """Numéros des coins droits où le meuble d'angle n'a pas la place (voir coins_du_trace)."""
    return [i for i, c in enumerate(coins_du_trace(pts, profondeur, cote_angle)) if c[0] == "serre"]


def libre(pts, profondeur=0.6, cote_angle=1.0):
    """Pour chaque segment : (début, fin) de la partie libre, en distance depuis le début du segment."""
    segs = segments(pts)
    cs = coins_du_trace(pts, profondeur, cote_angle)
    f = ferme(pts)
    out = []
    for i, (_a, _b, L, _d) in enumerate(segs):
        d0 = 0.0
        d1 = L
        if i > 0:
            d0 = cs[i - 1][2]
        elif f:
            d0 = cs[-1][2]
        if i < len(segs) - 1 or f:
            d1 = L - cs[i][1]
        out.append((d0, max(d0, d1)))
    return out


# ----------------------------------------------------------------------------
# Remplissage
# ----------------------------------------------------------------------------
def module(type_, l=STANDARD, epingle=0, **kw):
    m = {"type": type_, "l": round(float(l), 4), "src": "", "haut": "", "src_haut": "", "epingle": epingle}
    m.update(kw)
    return m


def _standards(F):
    """Modules de remplissage pour une longueur libre F : des 60, au besoin un module plus étroit,
    et une fileuse pour le jeu restant."""
    out = []
    n = int((F + EPS) // STANDARD)
    out += [STANDARD] * n
    r = F - n * STANDARD
    for w in sorted(LARGEURS, reverse=True):
        if w < STANDARD and r >= w - EPS:
            out.append(w)
            r -= w
            break
    return out, max(0.0, r)


def remplir(longueur, debut=(), milieu=(), fin=()):
    """Tronçon de longueur donnée : modules fixes (types) au début, au milieu et à la fin, le reste
    en meubles bas standard, une fileuse en bout pour le jeu. Les fixes qui ne tiennent pas sont omis."""
    fixes = []
    place = longueur
    for groupe in (debut, milieu, fin):
        g = []
        for t in groupe:
            if place >= STANDARD - EPS:
                g.append(module(t, STANDARD, 1))
                place -= STANDARD
        fixes.append(g)
    ws, r = _standards(place)
    bas = [module("bas", w) for w in ws]
    k = len(bas) // 2
    out = fixes[0] + bas[:k] + fixes[1] + bas[k:] + fixes[2]
    if r > 0.005:
        out.append(module("fileuse", round(r, 4)))
    return out


def recalculer(troncon, longueur):
    """Le tronçon garde ses modules dans l'ordre ; le jeu avec la longueur disponible est absorbé par
    les meubles bas non épinglés (retirés ou ajoutés en bout) et par la fileuse, qui va en bout."""
    mods = [m for m in troncon if m.get("type") != "fileuse"]
    total = sum(float(m["l"]) for m in mods)
    # trop long : on retire les meubles bas de remplissage, en partant de la fin
    i = len(mods) - 1
    while total > longueur + ARRONDI and i >= 0:
        m = mods[i]
        if m["type"] == "bas" and not m.get("epingle") and not m.get("src") and not m.get("src_haut"):
            total -= float(m["l"])
            del mods[i]
        i -= 1
    # trop court : des meubles bas standard en bout
    jeu = longueur - total
    if jeu > -ARRONDI:
        ws, r = _standards(max(0.0, jeu))
        mods += [module("bas", w) for w in ws]
        if r > 0.005:
            mods.append(module("fileuse", round(r, 4)))
    return mods


def depassement(troncon, longueur):
    """Longueur des modules au-delà de la place disponible (0 si tout tient)."""
    return max(0.0, sum(float(m["l"]) for m in troncon) - longueur)


def disposition_par_defaut(pts, profondeur=0.6, cote_angle=1.0, ilot=None):
    """Première disposition, comme un planificateur : frigo en colonne au départ libre du tracé, évier et
    lave-vaisselle au milieu du premier tronçon, plaques sur le tronçon suivant (ou en fin s'il n'y en a
    qu'un), meubles d'angle dans les coins rentrants droits."""
    lib = libre(pts, profondeur, cote_angle)
    cs = coins_du_trace(pts, profondeur, cote_angle)
    f = ferme(pts)
    n = len(lib)
    # tronçon le plus long pour l'évier, le suivant pour les plaques
    ordre = sorted(range(n), key=lambda i: -(lib[i][1] - lib[i][0]))
    i_evier = ordre[0] if n else 0
    i_plaques = ordre[1] if n > 1 else i_evier
    troncons = []
    for i, (d0, d1) in enumerate(lib):
        L = d1 - d0
        debut, milieu, fin = [], [], []
        if i == 0 and not f and ilot is None:
            debut.append("frigo")
        if ilot is not None:             # îlot : des meubles bas, et au plus les plaques ou l'évier
            milieu += [ilot] if ilot in ("plaques", "evier") else []
        elif i == i_evier:
            milieu += ["evier", "lave_vaisselle"]
        if i == i_plaques and ilot is None:
            if i_plaques == i_evier:
                fin.append("plaques")
            else:
                milieu.append("plaques")
        troncons.append(ameliorer(remplir(L, debut, milieu, fin)))
    # lave-vaisselle sans place à côté de l'évier : sur le tronçon voisin, au plus près du coin
    if ilot is None and n and not any(m["type"] == "lave_vaisselle" for t in troncons for m in t):
        for j, debut_ in ((i_evier + 1, True), (i_evier - 1, False)):
            if 0 <= j < n:
                rangs = [k for k, m in enumerate(troncons[j]) if m["type"] == "bas" and abs(m["l"] - STANDARD) < EPS]
                if rangs:
                    k = rangs[0] if debut_ else rangs[-1]
                    troncons[j][k] = module("lave_vaisselle", STANDARD, 1)
                    troncons[j] = ameliorer(troncons[j])
                    break
    coins = [{"type": coin_neuf(c[0]), "src": "", "src_haut": ""} for c in cs]
    return {"troncons": troncons, "coins": coins, "signature": signature(pts)}


def ameliorer(t):
    """Règles d'un planificateur sur un tronçon, en déplaçant des meubles bas (largeurs inchangées) :
    au moins un meuble bas entre l'évier (ou le lave-vaisselle) et les plaques, et du plan de travail
    de chaque côté des plaques (elles ne finissent pas le tronçon, ne touchent pas une colonne)."""
    t = list(t)

    def idx(types):
        return [i for i, m in enumerate(t) if m["type"] in types]

    def bas_libre(exclure):
        for i in reversed(idx(("bas",))):
            if i not in exclure and not t[i].get("epingle"):
                return i
        return None
    for _tour in range(3):
        p = idx(("plaques",))
        if not p:
            break
        p = p[0]
        voisins = [t[j]["type"] for j in (p - 1, p + 1) if 0 <= j < len(t)]
        if any(v in ("evier", "lave_vaisselle") for v in voisins):
            b = bas_libre((p - 1, p + 1))
            if b is None:
                break
            m = t.pop(b)
            p = idx(("plaques",))[0]
            g = p if p > 0 and t[p - 1]["type"] in ("evier", "lave_vaisselle") else p + 1
            t.insert(g, m)
            continue
        reste = [m["type"] for m in t[p + 1:] if m["type"] != "fileuse"]
        avant = [m["type"] for m in t[:p]]
        if (not reste or reste[0] in GRAND) and avant and avant[-1] not in ("evier", "lave_vaisselle"):
            b = bas_libre((p - 1,))
            if b is None or b > p:
                break
            m = t.pop(b)
            t.insert(idx(("plaques",))[0] + 1, m)
            continue
        if (not reste or reste[0] in GRAND):
            b = bas_libre(())
            if b is None or b > p:
                break
            m = t.pop(b)
            t.insert(idx(("plaques",))[0] + 1, m)
            continue
        break
    # froid et évier : un meuble bas entre la colonne et l'évier (plan de dépose, triangle moins serré),
    # s'il en reste un qui n'est pas entre l'évier et les plaques
    g = idx(GRAND)
    e = idx(("evier",))
    if g and e and abs(g[0] - e[0]) == 1:
        p = idx(("plaques",))
        garder = set(range(min(e[0], p[0]), max(e[0], p[0]) + 1)) if p else set()
        b = bas_libre(garder)
        if b is not None:
            m = t.pop(b)
            g, e = idx(GRAND)[0], idx(("evier",))[0]
            t.insert(max(g, e), m)
    return t


def signature(pts):
    return [round(s[2], 3) for s in segments(pts)] + ([1] if ferme(pts) else [])


def accorder(disp, pts, profondeur=0.6, cote_angle=1.0, ilot=None):
    """Disposition valable pour le tracé : recalculée si le nombre de segments a changé, sinon chaque
    tronçon est recalé sur sa longueur libre (modules gardés)."""
    if not disp or not disp.get("troncons"):
        return disposition_par_defaut(pts, profondeur, cote_angle, ilot)
    lib = libre(pts, profondeur, cote_angle)
    cs = coins_du_trace(pts, profondeur, cote_angle)
    if len(disp["troncons"]) != len(lib) or len(disp.get("coins") or []) != len(cs):
        return disposition_par_defaut(pts, profondeur, cote_angle, ilot)
    d = copy.deepcopy(disp)
    d["troncons"] = [recalculer(t, b - a) for t, (a, b) in zip(d["troncons"], lib)]
    for c, (nat, _r0, _r1) in zip(d["coins"], cs):
        if nat in RELIEE:                    # « vide » choisi dans la fenêtre : gardé
            if c.get("type") != "vide" or not c.get("choisi"):
                c["type"] = "transition"
        elif c.get("type") == "transition":
            c["type"] = coin_neuf(nat)
        elif nat != "angle" and c.get("type") == "angle":
            c["type"] = "vide"
    d["signature"] = signature(pts)
    return d


# ----------------------------------------------------------------------------
# Positions
# ----------------------------------------------------------------------------
def placements(pts, disp, profondeur=0.6, cote_angle=1.0):
    """Modules posés : [{"i": tronçon, "k": rang, "m": module, "o": (x, y) dos gauche, "d": direction,
    "s0", "s1": abscisses sur le tracé entier}] puis coins [{"c": n°, "m": coin, "o": sommet,
    "d_in", "d_out", "nature"}]."""
    segs = segments(pts)
    lib = libre(pts, profondeur, cote_angle)
    cum = [0.0]
    for s in segs:
        cum.append(cum[-1] + s[2])
    mods = []
    for i, (t, (a, b, L, d), (d0, _d1)) in enumerate(zip(disp["troncons"], segs, lib)):
        x = d0
        for k, m in enumerate(t):
            o = (a[0] + d[0] * x, a[1] + d[1] * x)
            mods.append({"i": i, "k": k, "m": m, "o": o, "d": d, "s0": cum[i] + x, "s1": cum[i] + x + float(m["l"])})
            x += float(m["l"])
    cs = coins_du_trace(pts, profondeur, cote_angle)
    coins = []
    n = len(segs)
    for c, (nat, r0, r1) in enumerate(cs):
        i, j = (c, c + 1) if c < n - 1 else (n - 1, 0)
        # le jeu laissé contre un angle de transition est repris par sa pièce : pas de fileuse à côté d'un fileur
        if nat in RELIEE and disp["coins"][c].get("type") == "transition" and not (nat == "onglet" and r0 < EPS and virage(segs[i][3], segs[j][3]) < 0):
            for t, rang, cote in ((i, -1, 0), (j, 0, 1)):
                bout = [m for m in mods if m["i"] == t]
                if bout and not cote:        # les largeurs sont arrondies : la pièce part du bord réel du dernier meuble
                    reel = segs[i][2] - (bout[-1]["s1"] - cum[i])
                    if abs(reel - r0) < 0.05 and reel >= 0:
                        r0 = reel
                if bout and bout[rang]["m"]["type"] == "fileuse" and not bout[rang].get("absorbe"):
                    bout[rang]["absorbe"] = 1
                    if cote:
                        r1 += float(bout[rang]["m"]["l"])
                    else:
                        r0 += float(bout[rang]["m"]["l"])
        coins.append({"c": c, "m": disp["coins"][c], "o": segs[i][1], "d_in": segs[i][3], "d_out": segs[j][3],
                      "nature": nat, "i": i, "j": j, "r_in": r0, "r_out": r1})
    return mods, coins


def _point(pts, s):
    """Point et direction à l'abscisse s du tracé (polyligne)."""
    segs = segments(pts)
    for a, b, L, d in segs:
        if s <= L + EPS:
            return (a[0] + d[0] * s, a[1] + d[1] * s), d
        s -= L
    a, b, L, d = segs[-1]
    return b, d


def _intersection(p, d, q, e):
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-12:
        return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * t, p[1] + d[1] * t)


def bande(pts, s0, s1, profondeur):
    """Contour (fermé, sens direct) de la bande comprise entre le tracé et sa parallèle à `profondeur`
    côté pièce, de l'abscisse s0 à s1. Les angles sont raccordés en onglet."""
    segs = segments(pts)
    cum = [0.0]
    for s in segs:
        cum.append(cum[-1] + s[2])
    dos = []
    face = []
    p0, d0 = _point(pts, s0)
    n0 = droite(d0)
    dos.append(p0)
    face.append((p0[0] + n0[0] * profondeur, p0[1] + n0[1] * profondeur))
    for i in range(1, len(segs)):
        if s0 + EPS < cum[i] < s1 - EPS:
            v = segs[i][0]
            da, db = segs[i - 1][3], segs[i][3]
            na, nb = droite(da), droite(db)
            pa = (v[0] + na[0] * profondeur, v[1] + na[1] * profondeur)
            pb = (v[0] + nb[0] * profondeur, v[1] + nb[1] * profondeur)
            x = _intersection(pa, da, pb, db)
            dos.append(v)
            face.append(x if x is not None else pa)
    p1, d1 = _point(pts, s1)
    n1 = droite(d1)
    dos.append(p1)
    face.append((p1[0] + n1[0] * profondeur, p1[1] + n1[1] * profondeur))
    return dos + list(reversed(face))


def intervalles_plan(pts, disp, profondeur=0.6, cote_angle=1.0):
    """Parties du tracé couvertes par le plan de travail : tout le linéaire des meubles bas (coins
    compris), interrompu par les colonnes. [(s0, s1)]"""
    mods, coins = placements(pts, disp, profondeur, cote_angle)
    total = sum(s[2] for s in segments(pts))
    if not mods and not coins:
        return []
    # les meubles d'angle portent aussi le plan de travail (même si le tronçon voisin est vide)
    cum = [0.0]
    for sg in segments(pts):
        cum.append(cum[-1] + sg[2])
    portees = [(m["s0"], m["s1"]) for m in mods]
    for c, (nat, r0, r1) in zip(coins, coins_du_trace(pts, profondeur, cote_angle)):
        if (nat == "angle" and c["m"].get("type") == "angle" or nat in RELIEE and c["m"].get("type") == "transition") and c["c"] + 1 < len(cum):
            portees.append((cum[c["c"] + 1] - r0, cum[c["c"] + 1] + r1))
    if not portees and not ferme(pts):
        return []  # rien de posé : pas de plan de travail dans le vide
    debut = min([a for a, _b in portees] or [0.0])
    fin = max([b for _a, b in portees] or [total])
    if ferme(pts):
        debut, fin = 0.0, total
    trous = sorted((m["s0"], m["s1"]) for m in mods if m["m"]["type"] in GRAND)
    out = []
    s = debut
    for a, b in trous:
        if a > s + EPS:
            out.append((s, a))
        s = max(s, b)
    if fin > s + EPS:
        out.append((s, fin))
    return out


# ----------------------------------------------------------------------------
# Largeurs : modulation des meubles de remplissage, remplacement qui change la largeur
# ----------------------------------------------------------------------------
# Largeurs proposées par type quand on remplace un module (pas de 15 ou 30 cm)
LARGEURS_TYPE = {
    "bas": (0.3, 0.45, 0.6, 0.75, 0.9),
    "vide": (0.3, 0.45, 0.6, 0.75, 0.9),
    "evier": (0.6, 0.8, 0.9, 1.2),
    "plaques": (0.6, 0.75, 0.9),
    "lave_vaisselle": (0.45, 0.6),
    "colonne": (0.45, 0.6),
    "four": (0.6,),
    "frigo": (0.6,),
}
LARGEUR_MIN, LARGEUR_MAX = 0.3, 0.9   # meubles bas de remplissage (modulation)


def remplissage(m):
    """Module que la cuisine peut retailler ou retirer : meuble bas non épinglé, sans élément choisi,
    ou fileuse."""
    if m.get("type") == "fileuse":
        return True
    return (m.get("type") == "bas" and not m.get("epingle") and not m.get("src") and not m.get("src_haut")
            and not m.get("haut"))


def _remplir_course(L, largeur_de, k0, s0):
    """Meubles bas pour une course de longueur L : largeurs données par largeur_de(k, s) (k : rang
    dans la cuisine, s : abscisse du milieu du meuble), bornées ; le reste (moins de 30 cm) est pris
    par le dernier meuble, coupé en deux s'il dépasserait 90 cm. Sans fileuse au milieu."""
    out = []
    x, k = 0.0, k0
    while L - x >= LARGEUR_MIN - EPS:
        reste = L - x
        w = float(largeur_de(k, s0 + x))
        w = max(LARGEUR_MIN, min(LARGEUR_MAX, w))
        if w > reste + EPS:
            w = reste if reste <= LARGEUR_MAX + EPS else w
        out.append(round(w, 4))
        x += w
        k += 1
    r = L - x
    if r > 0.005:
        if out:
            w = out[-1] + r
            if w <= LARGEUR_MAX + EPS:
                out[-1] = round(w, 4)
            else:
                out[-1:] = [round(w / 2.0, 4), round(w - round(w / 2.0, 4), 4)]
        else:
            return [], k, r   # course trop courte : une fileuse
    return [module("bas", w) for w in out], k, 0.0


def moduler_largeurs(troncon, largeur_de, s_debut=0.0, k0=0):
    """Tronçon dont chaque course de meubles de remplissage (entre deux modules fixes) est
    redécoupée selon largeur_de(k, s). Les modules fixes gardent leur place et leur largeur ; la
    longueur totale ne change pas. Rend (tronçon, rang suivant). Idempotent pour une même loi."""
    out, course = [], []
    x, k = 0.0, k0

    def vider(x_fin):
        L = sum(float(m["l"]) for m in course)
        if not course:
            return
        if L < LARGEUR_MIN - EPS:
            out.extend(course)
            return
        mods, kk, r = _remplir_course(L, largeur_de, vider.k, s_debut + x_fin - L)
        vider.k = kk
        out.extend(mods)
        if r > 0.005:
            out.append(module("fileuse", round(r, 4)))
    vider.k = k
    for m in troncon:
        if remplissage(m):
            course.append(m)
        else:
            vider(x)
            del course[:]
            out.append(m)
        x += float(m["l"])
    vider(x)
    return out, vider.k


def changer_largeur(troncon, k, largeur, longueur):
    """Le module k prend la largeur donnée (épinglé). Les meubles de remplissage les plus proches
    s'ajustent : retaillés à une largeur standard ou retirés quand il faut de la place, élargis quand
    il en reste ; le jeu final va à une fileuse. None : pas la place dans ce tronçon."""
    t = [dict(m) for m in troncon]
    t[k]["l"] = round(float(largeur), 4)
    t[k]["epingle"] = 1
    ordre = sorted([j for j in range(len(t)) if j != k and remplissage(t[j])], key=lambda j: (t[j]["type"] != "fileuse", abs(j - k), j))   # les fileuses d'abord
    trop = sum(float(m["l"]) for m in t) - longueur
    retires = set()
    for j in ordre:
        if trop <= EPS:
            break
        w = float(t[j]["l"])
        if t[j]["type"] == "fileuse":
            nw = max(0.0, w - trop)
        else:
            nw = max([0.0] + [s for s in LARGEURS_TYPE["bas"] if s <= w - trop + EPS])
        trop -= w - nw
        if nw < 0.005:
            retires.add(j)
        else:
            t[j]["l"] = round(nw, 4)
    if trop > EPS:
        return None
    t = [m for j, m in enumerate(t) if j not in retires]
    # place rendue : le meuble de remplissage voisin s'élargit à une largeur standard, sinon une fileuse
    libre_ = longueur - sum(float(m["l"]) for m in t)
    if libre_ > 0.005:
        kn = k - len([j for j in retires if j < k])   # rang du module changé après les retraits
        # 1) le meuble de remplissage contigu s'élargit à une largeur standard
        for j in sorted([j for j in (kn - 1, kn + 1) if 0 <= j < len(t) and t[j].get("type") == "bas"
                         and remplissage(t[j])], key=lambda j: -j):
            w = float(t[j]["l"])
            nw = max([w] + [s for s in LARGEURS_TYPE["bas"] if s <= w + libre_ + EPS])
            if nw > w + EPS:
                t[j]["l"] = round(nw, 4)
                libre_ -= nw - w
                break
        # 2) un meuble bas standard à côté, 3) une fileuse pour le jeu
        w = max([0.0] + [s for s in LARGEURS_TYPE["bas"] if s <= libre_ + EPS])
        if w > 0:
            t.insert(kn + 1, module("bas", w))
            libre_ -= w
        if libre_ > 0.005:
            t.insert(kn + 1, module("fileuse", round(libre_, 4)))
    return t
