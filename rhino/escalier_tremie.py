# -*- coding: utf-8 -*-
"""Escaliers dans une trémie rectangulaire : quels types tiennent, et pour les autres la règle en cause et la cage
qu'il faudrait (Python pur, sans Rhino, testable en Python 3 comme en IronPython 2.7). Longueurs en mètres.

Repère : un coin de la trémie en (0, 0), a suivant x, b suivant y. Chaque type est tracé en montant vers +x le long de
y = 0 et en tournant à gauche (le jour est à gauche), puis tourné ou retourné dans la trémie.
« Passage » : du mur au noyau ou au jour, jeu compris. n hauteurs : le plancher d'arrivée fait la dernière, il y a n - 1 marches.

  proposer(v)  -> (tracés triés, {type: raison} pour ceux qui ne se dessinent pas)
  plan(v)      -> le tracé retenu, au format de escalier_plan.calcul()
  cage_mini(type, v) -> (longueur, largeur) de la plus petite cage pour cette hauteur et cet usage
"""
from __future__ import division, print_function, absolute_import
import math
import escalier_plan as ep
import escalier_construction as ec
import escalier_mains as em

EPS = 1e-6
AUTO = "auto"
LONG, COURT = "long", "court"        # côté de la trémie que longe la première volée
DROIT, QUART_P, DEMI_P, TROIS, QUATRE = "droit", "quart_palier", "demi_palier", "trois_volees", "quatre_volees"
QUART_B, DEMI_FUT, DEMI_JOUR, HELICE, HELICE_J = "quart_balance", "demi_fut", "demi_jour", "helice_noyau", "helice_jour"
TYPES = [
    (DROIT, "Droit, une volée"),
    (QUART_P, "Quart tournant avec palier"),
    (DEMI_P, "Demi-tour avec palier"),
    (TROIS, "Deux quarts tournants avec paliers"),
    (QUATRE, "Paliers d'angle autour d'un jour"),
    (QUART_B, "Quart tournant balancé"),
    (DEMI_JOUR, "Demi-tour balancé autour d'un jour"),
    (DEMI_FUT, "Demi-tour balancé autour d'un mur d'échiffre"),     # même tracé que le précédent, avec le mur
    (HELICE, "Hélicoïdal à noyau"),
    (HELICE_J, "Hélicoïdal à jour central"),
]
ORDRE = [t for t, _l in TYPES]
NOM = dict(TYPES)
PASSAGE_CONFORT = 1.40      # au-delà, la place va au jour plutôt qu'aux marches (réglage « largeur » pour l'imposer)
PASSAGE_CONFORT_LOGEMENT = 1.00
JOUR_MINI = 0.10            # entre deux volées
FUT_MINI = 0.10
NOYAUX = (0.10, 0.15, 0.20)  # rayons essayés pour un noyau plein : 40 cm de diamètre au plus (arrêté du 24/12/2015, art. 6.1)
PAS_BON = 0.63


class Impossible(Exception):
    """Tracé irréalisable, avec la raison."""


# -- Réglages ----------------------------------------------------------------------------------------
def _regle(v):
    """Règle de l'usage ; le passage minimal compte en plus la rampe, les limons maçonnés et les mains courantes, pris sur la largeur."""
    r, x = _regle_nue(v), ec.emprise(v)
    r = dict(r, lmin=em.largeur_mini(v) or r["lmin"] + x)
    if r.get("l_fut"):
        r["l_fut"] = em.largeur_mini(v, True)
    return r


def _regle_nue(v):
    return ep.regle(v.get("reglement", "libre")) or dict(
        hmin=0.0, hmax=0.21, gmin=0.21, gmax=None, lmin=0.60, nez=None, vmin=ep.VOLEE_MINI, vmax=None, foulee="mur", gext=None,
        blondel=ep.CONSEIL, palier=ep.CONSEIL, src={})


def _lignes(r, W, v):
    return ep.ligne_giron(r, W, v.get("mesure_giron") or ep.MESURE_DEFAUT)[0]


def _hauteurs(v):
    """Nombres de hauteurs à essayer, du plus petit que permet le règlement."""
    H, r = float(v["hauteur"]), _regle(v)
    if not v.get("nb_auto", 1):
        return [max(2, int(v["nb_hauteurs"]))]
    k = max(2, int(math.ceil(H / r["hmax"] - 1e-9)))
    return [n for n in range(k, k + 4) if H / n >= r["hmin"] - EPS] or [k]


def _giron_bon(r, h):
    g = max(r["gmin"], PAS_BON - 2 * h)
    return min(g, r["gmax"]) if r["gmax"] else g


def _largeurs(v, r, haut, confort=None):
    """Passages à essayer, du plus large au minimum de l'usage."""
    if not v.get("largeur_auto", 1):
        W = float(v["largeur"])
        if W > haut + EPS:
            raise Impossible("il reste %s de passage au plus, %s demandés" % (ep._cm(max(haut, 0.0)), ep._cm(W)))
        return [W]
    if haut < 0.60 - EPS:
        raise Impossible("il reste %s de passage au plus" % ep._cm(max(haut, 0.0)))
    if confort is None:
        confort = PASSAGE_CONFORT_LOGEMENT if v.get("reglement") in ("individuel", "libre") else PASSAGE_CONFORT
    haut = min(haut, max(confort, r["lmin"]))
    bas = min(r["lmin"], haut)
    out = [haut - 0.02 * i for i in range(int((haut - bas) / 0.02 + EPS) + 1)]
    if out[-1] - bas > 1e-4:
        out.append(bas)
    return out


# -- Lignes brisées ----------------------------------------------------------------------------------
class _Chemin(object):
    def __init__(self, P):
        self.P, self.S = P, ep._cumul(P)

    def en(self, s):
        return ep.point_a(self.P, self.S, s)[0]

    def entre(self, s0, s1):
        return [self.en(s0)] + [p for p, s in zip(self.P, self.S) if s0 + 1e-4 < s < s1 - 1e-4] + [self.en(s1)]

    def coupe(self, a, p):
        """Abscisse du premier point rencontré en partant de a vers p."""
        d, mieux = (p[0] - a[0], p[1] - a[1]), None
        for i in range(len(self.P) - 1):
            q0, q1 = self.P[i], self.P[i + 1]
            e = (q1[0] - q0[0], q1[1] - q0[1])
            D = d[0] * e[1] - d[1] * e[0]
            if abs(D) < 1e-12:
                continue
            w = (q0[0] - a[0], q0[1] - a[1])
            t, k = (w[0] * e[1] - w[1] * e[0]) / D, (w[0] * d[1] - w[1] * d[0]) / D
            if t > EPS and -1e-6 <= k <= 1 + 1e-6 and (mieux is None or t < mieux[0]):
                mieux = (t, self.S[i] + k * (self.S[i + 1] - self.S[i]))
        if mieux is None:
            raise Impossible("un nez de marche ne rencontre pas le mur")
        return mieux[1]


def _arrondi(C, f):
    """Ligne de foulée à la distance f du jour C : droites, et arcs aux angles. C tourne à gauche."""
    P, n = [], len(C)
    for i in range(n):
        ds = []
        for k in (i - 1, i):
            if 0 <= k < n - 1:
                l = ep._dist(C[k], C[k + 1])
                ds.append(((C[k + 1][0] - C[k][0]) / l, (C[k + 1][1] - C[k][1]) / l))
        if len(ds) == 1:
            P.append((C[i][0] + f * ds[0][1], C[i][1] - f * ds[0][0]))
        else:
            t0 = math.atan2(-ds[0][0], ds[0][1])
            t = math.atan2(ds[0][0] * ds[1][1] - ds[0][1] * ds[1][0], ds[0][0] * ds[1][0] + ds[0][1] * ds[1][1]) / 30.0
            P += [(C[i][0] + f * math.cos(t0 + k * t), C[i][1] + f * math.sin(t0 + k * t)) for k in range(31)]
    return P


# -- Marches droites et paliers ----------------------------------------------------------------------
def _droites(p0, d, nb, niveau0, L, g):
    """nb marches droites de largeur L depuis p0 (nez, côté jour)."""
    return ep.volee(p0, d, nb, niveau0, L, g)


def _palier_angle(niveau, p, d, W, c):
    """Palier dans un angle, carré, aussi large que les volées : l'une arrive en p (côté jour) dans la direction d, l'autre repart à gauche."""
    r = (d[1], -d[0])
    L = W - c
    pl = lambda x, y: (p[0] + d[0] * x + r[0] * y, p[1] + d[1] * x + r[1] * y)
    ga, dr = [pl(0, 0)], [pl(0, L), pl(L, L), pl(L, 0)]
    return ep._marche(niveau, "palier", ga[0], dr[0], ga[-1], dr[-1], ga, dr)


def _tr_droit(v, r, a, b, n, g, W, c):
    N = n - 1
    x0 = a - N * g
    return dict(marches=_droites((x0, W - c), (1.0, 0.0), N, 1, W - 2 * c, g), sortie=max(0.0, -x0))


def _tr_quart_palier(v, r, a, b, n, g, W, c, k1, k2):
    X = a - W
    m = _droites((X - k1 * g, W), (1.0, 0.0), k1, 1, W - c, g)
    m.append(_palier_angle(k1 + 1, (X, W), (1.0, 0.0), W, c))
    return dict(marches=m + _droites((X, W), (0.0, 1.0), k2, k1 + 2, W - c, g))


def _tr_retour(v, r, a, b, n, g, W, c, ks):
    """Demi-tour (deux volées, un palier) ou deux quarts tournants (trois volées, deux paliers)."""
    X, k1, k3 = a - W, ks[0], ks[-1]
    m = _droites((X - k1 * g, W), (1.0, 0.0), k1, 1, W - c, g)
    if len(ks) == 2:
        m.append(ep._marche(k1 + 1, "palier", (X, W), (X, c), (X, b - W), (X, b - c),
                            [(X, W), (X, b - W)], [(X, c), (a - c, c), (a - c, b - c), (X, b - c)]))
        i = k1 + 2
    else:
        m.append(_palier_angle(k1 + 1, (X, W), (1.0, 0.0), W, c))
        m += _droites((X, W), (0.0, 1.0), ks[1], k1 + 2, W - c, g)
        i = k1 + 2 + ks[1]
        m.append(_palier_angle(i, (X, b - W), (0.0, 1.0), W, c))
        i += 1
    return dict(marches=m + _droites((X, b - W), (-1.0, 0.0), k3, i, W - c, g))


def _tr_quatre(v, r, a, b, n, g, W, c, ka, kb):
    """Volées droites sur les quatre côtés d'un jour rectangulaire, palier à chaque angle."""
    N, m, i, cote = n - 1, [], 1, 0
    coins = [((W, W), (1.0, 0.0), a, ka), ((a - W, W), (0.0, 1.0), b, kb), ((a - W, b - W), (-1.0, 0.0), a, ka), ((W, b - W), (0.0, -1.0), b, kb)]
    while i <= N:
        p, d, L, k = coins[cote % 4]
        q = min(k, N - i + 1)
        m += _droites(p, d, q, i, W - c, g)
        i += q
        if i <= N:
            bout = (p[0] + d[0] * (L - 2 * W), p[1] + d[1] * (L - 2 * W))
            m.append(_palier_angle(i, bout, d, W, c))
            i += 1
        cote += 1
    return dict(marches=m, noyau=[(W, W), (a - W, W), (a - W, b - W), (W, b - W)], tour=360.0 * N / (2 * ka + 2 * kb + 4))


# -- Marches balancées -------------------------------------------------------------------------------
def _aire(u, p):
    """Intégrale de 1 - |x|^p entre -1 et u."""
    return (u + 1) - (1 + math.copysign(abs(u) ** (p + 1), u)) / (p + 1)


def _au_collet(s, bosses):
    """Place, côté jour, de l'abscisse s de la foulée. bosses : (centre, demi-longueur, longueur à perdre, exposant)."""
    t = s
    for c, L, d, p in bosses:
        t -= d * (p + 1) / (2.0 * p) * _aire(max(-1.0, min(1.0, (s - c) / L)), p)
    return t


def balancer(C, X, f, N, niveau0=1, mur=None):
    """Marches balancées entre le jour C et le mur X : girons égaux sur la foulée (à f du jour), collets qui rétrécissent
    d'un seul mouvement vers l'axe du tournant (balancement continu) et dont la somme retombe sur la longueur du jour.
    mur : (distance au jour, giron à ne pas atteindre contre le mur) ; le balancement s'étale alors sur plus de marches, puis les
    nez se règlent sur le mur au lieu du jour, s'il le faut.
    Rend (marches, collet le plus étroit)."""
    cn, cf, xo = _Chemin(C), _Chemin(_arrondi(C, f)), _Chemin(X)
    S, k = cf.S[-1], len(C) - 2
    g, perte = S / N, S - cn.S[-1]
    axes = [cn.S[i + 1] + (i + 0.5) * perte / k for i in range(k)]
    essais = []
    for groupes in [[[i] for i in range(k)]] + ([[list(range(k))]] if k > 1 else []):   # angles séparés, puis d'un seul tenant
        cs = [sum(axes[i] for i in m) / len(m) for m in groupes]
        for p in (1, 2, 3, 4, 6, 9, 14, 25):       # du plus étalé au plus serré autour de l'angle
            B = [(c, min(c, S - c), perte / k * len(m), p) for m, c in zip(groupes, cs)]
            t = [_au_collet(i * g, B) for i in range(N + 1)]
            essais.append((min(y - x for x, y in zip(t, t[1:])), -p, len(groupes), t))
    bons = [e for e in essais if e[0] >= ep.COLLET_BON - EPS]
    mieux = max(bons, key=lambda e: (e[1], e[2])) if bons else max(essais, key=lambda e: e[0])
    if mieux[0] < 0.01:
        raise Impossible("les marches se resserrent trop côté jour (collet de %s)" % ep._cm(max(0.0, mieux[0])))

    def tracer(t, nx=None):
        nx = nx or [0.0] + [xo.coupe(cn.en(t[i]), cf.en(i * g)) for i in range(1, N)] + [xo.S[-1]]
        if any(y - x < 0.02 for x, y in zip(nx, nx[1:])):
            raise Impossible("des nez de marche se croisent côté mur")
        m = []
        for i in range(N):
            ga, dr = cn.entre(t[i], t[i + 1]), xo.entre(nx[i], nx[i + 1])
            m.append(ep._marche(niveau0 + i, "balancee", ga[0], dr[0], ga[-1], dr[-1], ga, dr))
        return m

    m = tracer(mieux[3])
    if mur and _au_mur(m, mur[0]) >= mur[1]:
        for e in sorted(bons, key=lambda e: (e[1], e[2]), reverse=True):
            try:
                autre = tracer(e[3])
            except Impossible:
                continue
            if _au_mur(autre, mur[0]) < mur[1]:
                return autre, e[0]
        # les places s'élargissent d'un seul mouvement contre le mur, et c'est le jour qui suit
        cm = _Chemin(_arrondi(C, mur[0]))
        gain = cm.S[-1] - S
        for p in (1, 2, 3, 4, 6, 9, 14, 25):
            B = [(c, min(c, S - c), -gain / k, p) for c in axes]
            try:
                P = [(cm.en(_au_collet(i * g, B)), cf.en(i * g)) for i in range(1, N)]
                t = [0.0] + [cn.coupe(a, b) for a, b in P] + [cn.S[-1]]
                serre = min(y - x for x, y in zip(t, t[1:]))
                if serre < ep.COLLET_BON - EPS:
                    continue
                autre = tracer(t, [0.0] + [xo.coupe(b, a) for a, b in P] + [xo.S[-1]])
            except Impossible:
                continue
            if _au_mur(autre, mur[0]) < mur[1]:
                return autre, serre
    return m, mieux[0]


def _au_mur(marches, W):
    """Le plus grand giron contre le mur, à la distance W du jour."""
    return max(ep.giron_a(marches, k, W) for k in range(len(marches)))


def _morceau(C, X, f, s0, g, N):
    """Nez de marche autour d'un seul angle : [(k, place sur C, place sur X)] pour les abscisses k g comprises entre s0 et la fin."""
    cn, cf, xo = _Chemin(C), _Chemin(_arrondi(C, f)), _Chemin(X)
    S = cf.S[-1]
    perte = S - cn.S[-1]
    c = cn.S[1] + perte / 2.0
    rangs = [k for k in range(N + 1) if s0 - 1e-9 <= k * g <= s0 + S + 1e-9]
    essais = []
    for p in (1, 2, 3, 4, 6, 9, 14, 25):
        t = [_au_collet(min(S, max(0.0, k * g - s0)), [(c, min(c, S - c), perte, p)]) for k in rangs]
        essais.append((min([y - x for x, y in zip(t, t[1:])] or [g]), -p, t))
    bons = [e for e in essais if e[0] >= ep.COLLET_BON - EPS]
    mieux = max(bons, key=lambda e: e[1]) if bons else max(essais, key=lambda e: e[0])
    out = []
    for k, t in zip(rangs, mieux[2]):
        s = min(S, max(0.0, k * g - s0))
        x = 0.0 if s < 1e-6 else xo.S[-1] if s > S - 1e-6 else xo.coupe(cn.en(t), cf.en(s))
        out.append((k, t, x))
    return out, S, cn.S[-1], xo.S[-1]


def sur_ligne(P, W, fg, N, mur=None):
    """Marches balancées le long d'une ligne de foulée brisée P (la foulée à fg du bord gauche), girons égaux sur la foulée, qui
    s'arrondit aux angles. Rend (marches, foulée arrondie), ou None si un sommet n'est pas un angle franc."""
    T = []
    for a, b, c in zip(P, P[1:], P[2:]):
        u, w = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        T.append(math.atan2(u[0] * w[1] - u[1] * w[0], u[0] * w[0] + u[1] * w[1]))
    if not T or min(abs(x) for x in T) < math.radians(20) or max(abs(x) for x in T) > math.radians(150):
        return None
    G, D = ep.decale(P, fg), ep.decale(P, fg - W)
    mir = lambda L: [(x, -y) for x, y in L]
    if max(T) - min(T) < 1e-3:                          # angles égaux, du même côté : un seul jour
        droite = T[0] < 0
        C, X, f = (mir(D), mir(G), W - fg) if droite else (G, D, fg)
        E = {"marches": balancer(C, X, f, N, mur=mur)[0]}
        ligne = _arrondi(C, f)
        if droite:
            _bouger(E, lambda p: (p[0], -p[1]), True)
            ligne = mir(ligne)
        return E["marches"], ligne
    # angles de sens ou d'ouverture différents : un morceau par angle, de milieu à milieu des volées
    pg, pd, H = [G[0]], [D[0]], ep._normales(P)
    for i in range(1, len(P) - 2):
        c, n = ep._mil(P[i], P[i + 1]), H[i]
        pg.append((c[0] + n[0] * fg, c[1] + n[1] * fg))
        pd.append((c[0] - n[0] * (W - fg), c[1] - n[1] * (W - fg)))
        for q, L in ((pg[-1], G), (pd[-1], D)):        # le milieu de la volée doit être entre les deux angles, des deux côtés
            d = ep._dist(L[i], L[i + 1])
            if abs(ep._dist(L[i], q) + ep._dist(q, L[i + 1]) - d) > 1e-6:
                raise Impossible("la volée entre deux tournants est trop courte")
    pg, pd = pg + [G[-1]], pd + [D[-1]]
    R = []
    for i, t in enumerate(T):
        g_, d_ = [pg[i], G[i + 1], pg[i + 1]], [pd[i], D[i + 1], pd[i + 1]]
        R.append((mir(d_), mir(g_), W - fg, True) if t < 0 else (g_, d_, fg, False))
    S = sum(ep._cumul(_arrondi(C, f))[-1] for C, _x, f, _d in R)
    g, s0, a0, b0, ligne = S / N, 0.0, 0.0, 0.0, []
    nez = {}
    for C, X, f, droite in R:
        L, dS, dc, dx = _morceau(C, X, f, s0, g, N)
        for k, t, x in L:
            nez[k] = (a0 + x, b0 + t) if droite else (a0 + t, b0 + x)
        a0, b0 = (a0 + dx, b0 + dc) if droite else (a0 + dc, b0 + dx)
        ligne += mir(_arrondi(C, f)) if droite else _arrondi(C, f)
        s0 += dS
    cg, cd = _Chemin(G), _Chemin(D)
    n = [nez[k] for k in range(N + 1)]
    n[0], n[-1] = (0.0, 0.0), (cg.S[-1], cd.S[-1])
    if any(y[i] - x[i] < 0.02 for x, y in zip(n, n[1:]) for i in (0, 1)):
        raise Impossible("les marches se resserrent trop dans un tournant")
    m = []
    for i in range(N):
        ga, dr = cg.entre(n[i][0], n[i + 1][0]), cd.entre(n[i][1], n[i + 1][1])
        m.append(ep._marche(1 + i, "balancee", ga[0], dr[0], ga[-1], dr[-1], ga, dr))
    return m, ep._nettoie(ligne)


def murs_du_jour(C, e):
    """Mur d'échiffre d'épaisseur e autour du jour rectangulaire C, à l'intérieur : quatre murs, ou un seul quand le jour est étroit."""
    a, b = ep._dist(C[0], C[1]), ep._dist(C[1], C[2])
    if min(a, b) <= 2 * e + 0.05:
        return [list(C)]
    O, u, w = C[0], ((C[1][0] - C[0][0]) / a, (C[1][1] - C[0][1]) / a), ((C[2][0] - C[1][0]) / b, (C[2][1] - C[1][1]) / b)
    p = lambda x, y: (O[0] + u[0] * x + w[0] * y, O[1] + u[1] * x + w[1] * y)
    return [[p(*q) for q in L] for L in (((0, 0), (a, 0), (a, e), (0, e)), ((0, b - e), (a, b - e), (a, b), (0, b)),
                                         ((0, e), (e, e), (e, b - e), (0, b - e)), ((a - e, e), (a, e), (a, b - e), (a - e, b - e)))]


def _tr_balance(typ, v, r, a, b, n, W, c, gvise):
    """Quart tournant ou demi-tour balancé. La place en trop recule le départ (et l'arrivée)."""
    N, f = n - 1, _lignes(r, W, v)
    La = a - W
    Lb = b - W if typ == QUART_B else La
    j = 0.0 if typ == QUART_B else b - 2 * W
    S = La + Lb + math.pi * f / 2 if typ == QUART_B else 2 * La + j + math.pi * f
    trop = max(0.0, S - N * gvise)
    if typ == QUART_B:
        ra = min(trop / 2, max(0.0, La - 0.30))
        rb = min(trop - ra, max(0.0, Lb - 0.30))
        ra = min(trop - rb, max(0.0, La - 0.30))
        C, X = [(ra, W), (a - W, W), (a - W, b - rb)], [(ra, c), (a - c, c), (a - c, b - rb)]
    else:
        ra = min(trop / 2, max(0.0, La - 0.10))
        C = [(ra, W), (a - W, W), (a - W, b - W), (ra, b - W)]
        X = [(ra, c), (a - c, c), (a - c, b - c), (ra, b - c)]
    m, collet = balancer(C, X, f, N, mur=ep.limite_au_mur(v, W - c))
    g = (_Chemin(_arrondi(C, f)).S[-1]) / N
    return dict(marches=m, giron=g, collet=collet, noyau=None if typ == QUART_B else C)


def _tr_helice(v, r, a, b, n, g, W, c, r0, plein):
    """Marches rayonnantes entre deux cercles, au centre de la trémie."""
    N, f = n - 1, _lignes(r, W, v)
    al, cx, cy, R = g / (r0 + f), a / 2.0, b / 2.0, r0 + W - c
    q = max(2, int(math.ceil(al / math.radians(6))))
    m = []
    for i in range(N):
        T = [-math.pi / 2 + (i + k / float(q)) * al for k in range(q + 1)]
        ga = [(cx + r0 * math.cos(t), cy + r0 * math.sin(t)) for t in T]
        dr = [(cx + R * math.cos(t), cy + R * math.sin(t)) for t in T]
        m.append(ep._marche(i + 1, "balancee", ga[0], dr[0], ga[-1], dr[-1], ga, dr))
    return dict(marches=m, alpha=al, fut_rayon=r0, fut=(cx, cy, r0) if plein else None, tour=math.degrees(N * al))


def _ajuster(v, r, h, g, W, cotes):
    """Giron et passage retouchés pour que des paliers aussi longs que l'escalier est large tombent aux angles : le giron d'abord, dans
    les limites de l'usage et de Blondel, puis le passage s'il n'est pas fixé, de 15 cm au plus. cotes : [(longueur entre murs, passages
    dans cette longueur, marches, vrai si la volée doit la remplir)]."""
    pleins, avant = [c for c in cotes if c[3]], (g, W)
    haut = min([ep.BLONDEL[1] - 2 * h, r["gmax"] or 9.0] + [(L - p * W) / k for L, p, k, _x in cotes])
    g = max(g, haut)
    if v.get("largeur_auto", 1):
        plus = min([0.15] + [(L - p * W - k * g) / p for L, p, k, _x in cotes])
        W += max(0.0, plus)
    if min(L - p * W - k * g for L, p, k, _x in pleins) > 0.01:      # du vide reste de toute façon : rien à retoucher
        g, W = avant
    return g, W, [p * W + k * g for _L, p, k, _x in pleins]


# -- Mise en trémie ----------------------------------------------------------------------------------
def _repartir(A, B, n, k):
    """Quart avec palier : (k1, k2, giron possible) de n marches entre deux longueurs, k marches au moins par volée."""
    mieux = None
    for k1 in range(k, n - k + 1):
        g = min(A / k1, B / (n - k1))
        if mieux is None or g > mieux[2] + EPS:
            mieux = (k1, n - k1, g)
    return mieux


def _candidats(typ, v, a, b, n):
    """Tracés possibles d'un type, pour un sens de la trémie et un nombre de hauteurs."""
    r, H, N = _regle(v), float(v["hauteur"]), n - 1
    h = H / n
    gid, gmin, c = _giron_bon(r, h), r["gmin"], float(v.get("jeu", 0.0))
    out = []

    def rendre(g, W, tr):
        g = tr.pop("giron", g)
        E = {"n": n, "h": h, "giron": g, "largeur": W, "hauteur": H, "type_tremie": typ, "boite": (a, b), "sortie": 0.0}
        E.update(tr)
        out.append(E)

    if typ == DROIT:
        W = _largeurs(v, r, b, 1.80)[0]
        g = gid if N * gid <= a + EPS else max(gmin, a / N)
        rendre(g, W, _tr_droit(v, r, a, b, n, g, W, c))
    elif typ in (QUART_P, DEMI_P, TROIS):
        reste = None
        haut = min(a, b) - gmin if typ == QUART_P else (b - (JOUR_MINI if typ == DEMI_P else gmin)) / 2.0
        for W in _largeurs(v, r, haut):
            A = a - W
            if A <= 0.05:
                continue
            if typ == QUART_P:
                if N - 1 < 2 * r["vmin"]:
                    break
                k1, k2, g = _repartir(A, b - W, N - 1, r["vmin"])
                ks = (k1, k2)
            elif typ == DEMI_P:
                ks = (N // 2, N - 1 - N // 2)
                g = A / max(ks) if max(ks) else 0.0      # une seule marche : rien à répartir, refusé plus bas
            else:
                g, ks = 0.0, None
                for k2 in range(r["vmin"], N - 1 - 2 * r["vmin"]):
                    k1 = (N - 2 - k2 + 1) // 2
                    x = min(A / k1, (b - 2 * W) / k2)
                    if x > g + EPS:
                        g, ks = x, (k1, k2, N - 2 - k2 - k1)
            if not ks or min(ks) < 1:
                break
            reste = (min(g, gid), W, ks)
            if g >= gmin - EPS:
                break
        if reste is None or reste[0] < ep.GIRON_IMPOSSIBLE:
            raise Impossible("%d marches et %s ne tiennent pas" % (N, "deux paliers" if typ == TROIS else "un palier"))
        g, W, ks = reste
        if typ == TROIS and g >= gmin - EPS:
            g, W, (b1,) = _ajuster(v, r, h, g, W, [(b, 2, ks[1], True), (a, 1, ks[0], False), (a, 1, ks[2], False)])
            rendre(g, W, dict(_tr_retour(v, r, a, b1, n, g, W, c, ks), reste=(0.0, b - b1)))
            return out
        if typ == TROIS:
            b = 2 * W + ks[1] * g
        rendre(g, W, _tr_quart_palier(v, r, a, b, n, g, W, c, ks[0], ks[1]) if typ == QUART_P else _tr_retour(v, r, a, b, n, g, W, c, ks))
    elif typ == QUATRE:
        for W in _largeurs(v, r, min(a, b) / 2.0 - gmin / 2.0):
            vus = set()
            for g in (gid, gmin):
                ka, kb = int((a - 2 * W) / g + 1e-4), int((b - 2 * W) / g + 1e-4)
                if min(ka, kb) < 1 or (ka, kb) in vus:
                    continue
                vus.add((ka, kb))
                g1, W1, (a1, b1) = _ajuster(v, r, h, g, W, [(a, 2, ka, True), (b, 2, kb, True)])
                rendre(g1, W1, dict(_tr_quatre(v, r, a1, b1, n, g1, W1, c, ka, kb), reste=(a - a1, b - b1)))
            if vus and 2 * ka + 2 * kb + 4 >= N:      # au plus large qui monte l'étage en un tour
                break
        if not out:
            raise Impossible("pas la place d'une marche entre les paliers d'angle")
    elif typ in (QUART_B, DEMI_FUT, DEMI_JOUR):
        garde = raison = None
        serre = []                                     # giron au mur limité : d'autres passages, plus étroits, sont à contrôler
        haut = min(a, b) - 0.30 if typ == QUART_B else min((b - (FUT_MINI if typ == DEMI_FUT else JOUR_MINI)) / 2.0, a - 0.10)
        Ws = _largeurs(v, r, haut)
        for W in (Ws if not r["gext"] or len(Ws) < 4 else [Ws[0], Ws[len(Ws) // 2], Ws[-1]]):
            f = _lignes(r, W, v)
            S = a + b - 2 * W + math.pi * f / 2 if typ == QUART_B else 2 * (a - W) + b - 2 * W + math.pi * f
            if S / N < gmin - EPS and W > r["lmin"] + EPS and v.get("largeur_auto", 1):
                continue                               # un passage plus étroit allonge la foulée
            try:
                tr = _tr_balance(typ, v, r, a, b, n, W, c, gid)
            except Impossible as ex:
                raison = ex
                continue
            if garde is None or tr["collet"] > garde[1]["collet"] + EPS:
                garde = (W, tr)
            if r["gext"]:
                serre.append((W, tr))
            elif tr["collet"] >= ep.COLLET_BON - EPS:
                break
        if garde is None:
            raise raison or Impossible("il ne reste pas la place d'un jour et de deux passages")
        for W, tr in serre or [garde]:
            rendre(0.0, W, tr)
    else:
        R = min(a, b) / 2.0
        if typ == HELICE:
            essais = [(r0, R - r0) for r0 in NOYAUX]
        else:
            mini = 0.25
            Ws = _largeurs(v, r, R - mini)
            essais = [(R - W, W) for W in (Ws if len(Ws) < 6 else Ws[::len(Ws) // 5] + Ws[-1:])]
        for r0, W in essais:
            if not v.get("largeur_auto", 1):
                if float(v["largeur"]) > W + EPS:
                    continue
                W = float(v["largeur"])
            W = min(W, max(PASSAGE_CONFORT, r["lmin"]))
            if W < 0.60 - EPS:
                continue
            for g in sorted(set([gid, gmin])):
                rendre(g, W, _tr_helice(v, r, a, b, n, g, W, c, r0, typ == HELICE))
        if not out:
            raise Impossible("il reste %s de passage au plus" % ep._cm(max(0.0, R - (NOYAUX[0] if typ == HELICE else 0.25))))
    return out


def _bouger(E, f, miroir=False):
    """Applique la transformation f aux points du tracé ; miroir : la gauche devient la droite."""
    m = []
    for mc in E["marches"]:
        x = dict((k, f(mc[k])) for k in ("av_g", "av_d", "ar_g", "ar_d"))
        ga, dr = [f(p) for p in mc["gauche"]], [f(p) for p in mc["droite"]]
        if miroir:
            x = dict(av_g=x["av_d"], av_d=x["av_g"], ar_g=x["ar_d"], ar_d=x["ar_g"])
            ga, dr = dr, ga
        x.update(niveau=mc["niveau"], type=mc["type"], gauche=ga, droite=dr)
        m.append(x)
    E["marches"] = m
    if E.get("noyau"):
        E["noyau"] = [f(p) for p in E["noyau"]]
    if E.get("fut"):
        q = f(E["fut"][:2])
        E["fut"] = (q[0], q[1], E["fut"][2])


def _finir(E, v, a, b, tourne):
    """Place le tracé dans la trémie, le contrôle, et range ses écarts."""
    if tourne:
        _bouger(E, lambda p: (a - p[1], p[0]))
    if v.get("sens", ep.GAUCHE) == ep.DROITE:
        _bouger(E, lambda p: (a - p[0], p[1]), True)
    if v.get("retourner"):
        _bouger(E, lambda p: (a - p[0], b - p[1]))
    m = E["marches"]
    E["arrivee"] = (m[-1]["ar_g"], m[-1]["ar_d"])
    E["foulee"] = _foulee(E, v)
    al = ep.alertes(v, E)

    def dire(cle, nature, source, mesure, limite, texte):
        al.append({"nature": nature, "regle": cle, "mesure": mesure, "limite": limite, "texte": texte, "source": source})

    for x in al:         # même sans règlement choisi, on ne propose pas moins de 3 marches de suite
        if x["regle"] == "volée courte" and x["nature"] == ep.CONSEIL:
            x["nature"] = ep.METIER
    dalle, fermee = float(v.get("dalle", 0.20)), v.get("cage_fermee", 1)
    if E["sortie"] > 1e-3:
        L = E["sortie"]
        dire("place", ep.PLACE if fermee else ep.CONSEIL, "géométrie", L, 0.0,
             "la volée sort de la %s de %s : elle demande %s de long" % ("cage" if fermee else "trémie", ep._cm(L), ep._m((E["n"] - 1) * E["giron"])))
    vide = [x for x in E.get("reste", ()) if x > 0.02]
    if vide:
        dire("reste", ep.CONSEIL, "géométrie", max(vide), 0.0,
             "les paliers ont la largeur de l'escalier : il reste %s de vide jusqu'au bord de la trémie, prévoir une cloison ou un garde-corps"
             % " et ".join(ep._cm(x) for x in vide))
    e, ou = ep.echappee_propre(v, E, bool(v.get("superpose", 1)))
    if E["sortie"] > 1e-3 and not fermee:
        for mc in m:
            if any(p[0] < -EPS or p[0] > a + EPS or p[1] < -EPS or p[1] > b + EPS for p in ep.contour(mc)):
                x = E["hauteur"] - dalle - mc["niveau"] * E["h"]
                if e is None or x < e:
                    e, ou = x, "sous le plancher, hors de la trémie"
    E["echappee"], E["echappee_ou"] = e, ou
    if e is not None and e < ep.ECHAPPEE - ep.TOL:
        dire("échappée", ep.METIER, ep.FIB, e, ep.ECHAPPEE, "on se cogne la tête %s : %s libres, 2,00 m au moins" % (ou, ep._m(e)))
    elif e is not None and e < ep.ECHAPPEE_BONNE - ep.TOL:
        dire("échappée souhaitée", ep.CONSEIL, ep.FIB, e, ep.ECHAPPEE_BONNE, "hauteur libre de %s %s, 2,20 m souhaités" % (ep._m(e), ou))
    if E.get("tour", 0) > 360 + 1e-3:
        dire("tour", ep.CONSEIL, "géométrie", E["tour"], 360.0,
             "l'escalier fait plus d'un tour par étage (%d degrés) : les portes ne se superposent pas" % round(E["tour"]))
    E["alertes"] = al
    E["passe"] = not any(x["nature"] in ep.BLOQUANTES for x in al)
    return E


def _foulee(E, v):
    """Ligne de foulée [(x, y, z)] : sur chaque nez, à la distance du jour où se mesure le giron."""
    m, h = E["marches"], E["h"]
    if not any(mc["type"] == "balancee" for mc in m):
        return ep.foulee(m, E["arrivee"], h, E["n"])
    d = _lignes(_regle(v), E["largeur"], v)
    ci = ep.cote_interieur(m, 0)
    out = []
    for i in range(len(m) + 1):
        mc = m[min(i, len(m) - 1)]
        k = "av" if i < len(m) else "ar"
        a, b = mc[k + "_g"], mc[k + "_d"]
        if ci == "droite":
            a, b = b, a
        bord = [p for q in m[max(0, i - 3):i + 3] for p in q[ci]]
        p = ep._au_jour(a, b, bord, d)
        out.append((p[0], p[1], (i + 1) * h))
    return out


def note(E):
    """Tri : ce qui passe d'abord, puis le moins de conseils, de hauteurs, le type le plus simple, le collet le
    moins étroit, le passage le plus large ; sinon le moins en défaut."""
    dur = [x for x in E["alertes"] if x["nature"] in ep.BLOQUANTES]
    ampleur = sum(abs(x["mesure"] - x["limite"]) / (x["limite"] or 1.0) for x in dur)
    collet = sum(x["limite"] - x["mesure"] for x in E["alertes"] if x["regle"] == "collet")
    return (not E["passe"], round(ampleur, 4), len(dur), len(E["alertes"]) - len(dur), E["n"], ORDRE.index(E["type_tremie"]),
            round(collet, 4), -E["largeur"])


def dessiner(typ, v, a=None, b=None):
    """Meilleur tracé d'un type : essaie les deux sens de la trémie et plusieurs nombres de marches. Lève Impossible."""
    a, b = float(a or v["tremie_a"]), float(b or v["tremie_b"])
    L, raisons = [], []
    for n in _hauteurs(v):
        for tourne in ((False, True) if abs(a - b) > 1e-3 else (False,)):
            if v.get("depart") in (LONG, COURT) and abs(a - b) > 1e-3 and (v["depart"] == LONG) != ((b if tourne else a) > min(a, b)):
                continue                      # première volée demandée le long de l'autre côté
            x, y = (b, a) if tourne else (a, b)
            try:
                L += [_finir(E, v, a, b, tourne) for E in _candidats(typ, v, x, y, n)]
            except Impossible as ex:
                if str(ex) not in raisons:
                    raisons.append(str(ex))
    if not L:
        raise Impossible(raisons[-1])
    return min(L, key=note)


CLES = ("hauteur", "tremie_a", "tremie_b", "reglement", "mesure_giron", "dalle", "cage_fermee", "superpose", "jeu", "sens",
        "retourner", "depart", "structure", "ep_paillasse", "h_limon", "d_limon", "ep_marche", "nez", "contremarches",
        "sous_face", "ep_talon", "ep_dalle", "ep_voute", "enduit", "ep_enduit", "fleche_angle", "fleche_berceau", "limon", "l_limon", "rampe", "ep_rampe", "mur_jour") + em.TRACE
_CACHE = {}


def _cle(v, *plus):
    k = [str(v.get(c)) for c in CLES]
    k.append(str(v.get("nb_hauteurs")) if not v.get("nb_auto", 1) else "auto")
    k.append(str(v.get("largeur")) if not v.get("largeur_auto", 1) else "auto")
    return "|".join(k + [str(p) for p in plus])


def _garder(cle, calcul):
    """La fenêtre redemande les mêmes tracés plusieurs fois (contraintes, aperçu, pose)."""
    if cle not in _CACHE:
        if len(_CACHE) > 200:
            _CACHE.clear()
        _CACHE[cle] = calcul()
    return _CACHE[cle]


def _un(typ, v):
    def f():
        E = raison = None
        try:
            E = dessiner(typ, v)
        except Impossible as ex:
            raison = str(ex)
        if E is None or not E["passe"]:
            E = _en_coin(typ, v) or E
        return (E, None) if E is not None else (None, raison)
    return _garder(_cle(v, typ), f)


def _en_coin(typ, v):
    """Le type ne tient pas en occupant toute la trémie, mais dans une cage plus petite qu'elle : tracé calé dans un coin."""
    a, b, cage = float(v["tremie_a"]), float(v["tremie_b"]), cage_mini(typ, v)
    if cage is None or cage[0] > max(a, b) + EPS or cage[1] > min(a, b) + EPS or cage == (max(a, b), min(a, b)):
        return None
    x, y = cage if a >= b else cage[::-1]
    try:
        E = dessiner(typ, dict(v, tremie_a=x, tremie_b=y))
    except Impossible:
        return None
    if not E["passe"]:
        return None
    dx = a - x if (v.get("sens", ep.GAUCHE) == ep.DROITE) != bool(v.get("retourner")) else 0.0
    dy = b - y if v.get("retourner") else 0.0
    _bouger(E, lambda p: (p[0] + dx, p[1] + dy))
    E["foulee"] = [(p[0] + dx, p[1] + dy, p[2]) for p in E["foulee"]]
    E["arrivee"] = (E["marches"][-1]["ar_g"], E["marches"][-1]["ar_d"])
    E["alertes"].append({"nature": ep.CONSEIL, "regle": "en coin", "mesure": x * y, "limite": a * b, "source": "géométrie",
                         "texte": "l'escalier n'occupe que %s x %s de la trémie : prévoir une cloison ou un garde-corps côté vide"
                                  % (ep._m(x), ep._m(y))})
    return E


def proposer(v):
    """Tous les types dans la trémie : (tracés du meilleur au moins bon, {type: raison de ceux qui ne se dessinent pas})."""
    L, non = [], {}
    for t in ORDRE:
        E, raison = _un(t, v)
        if E is None:
            non[t] = raison
        else:
            L.append(E)
    return sorted(L, key=note), non


def plan(v):
    """Tracé retenu : le type demandé, ou le meilleur. Lève Impossible."""
    t = v.get("type_tremie") or AUTO
    if t == AUTO:
        L, non = proposer(v)
        if not L:
            raise Impossible("aucun type ne se dessine dans une trémie de %s x %s" % (ep._m(v["tremie_a"]), ep._m(v["tremie_b"])))
        return L[0]
    E, raison = _un(t, v)
    if E is None:
        raise Impossible("%s : %s" % (NOM[t].lower(), raison))
    return E


# -- Cage minimale -----------------------------------------------------------------------------------
def _formule(typ, v, r, n, b0):
    """(a, b) par le calcul direct. b0 : largeur donnée, gardée quand le type permet d'échanger longueur contre largeur."""
    h, N = float(v["hauteur"]) / n, n - 1
    g = r["gmin"]
    if r["blondel"] in ep.BLOQUANTES:
        g = max(g, ep.BLONDEL[0] - 2 * h)
    if v.get("largeur_auto", 1):
        p = r["l_fut"] if typ == HELICE and r.get("l_fut") else r["lmin"]
    else:
        p = float(v["largeur"])
    f = _lignes(r, p, v)
    if typ == DROIT:
        return N * g, p
    if typ == QUART_P:
        k2 = max(r["vmin"], min(N - 1 - r["vmin"], int((b0 - p) / g + 1e-6)))
        return p + (N - 1 - k2) * g, p + k2 * g
    if typ == DEMI_P:
        return p + (N // 2) * g, 2 * p + JOUR_MINI
    if typ == TROIS:
        k2 = max(r["vmin"], min(N - 2 - 2 * r["vmin"], int((b0 - 2 * p) / g + 1e-6)))
        return p + ((N - 2 - k2 + 1) // 2) * g, 2 * p + k2 * g
    if typ == QUATRE:                                            # l'étage en un tour, au plus : N = 2 ka + 2 kb + 4
        s = max(2 * r["vmin"], int(math.ceil((N - 4) / 2.0)))
        kb = max(r["vmin"], min(s - r["vmin"], int((b0 - 2 * p) / g + 1e-6)))
        return 2 * p + (s - kb) * g, 2 * p + kb * g
    if typ == QUART_B:                                           # foulée : La + Lb + un quart de rond
        S = N * g - math.pi * f / 2
        Lb = max(0.30, min(S - 0.30, b0 - p))
        return p + max(0.30, S - Lb), p + Lb
    if typ in (DEMI_FUT, DEMI_JOUR):                             # largeur : 2 passages + fût ; longueur : fût + 1 passage
        j = FUT_MINI if typ == DEMI_FUT else JOUR_MINI
        return p + max(0.10, (N * g - j - math.pi * f) / 2), 2 * p + j
    r0 = NOYAUX[0] if typ == HELICE else 0.25                    # 2 x (rayon du noyau + passage)
    if r["gext"]:                                                # moins de 42 cm au mur et gmin à la foulée : rayon imposé
        r0 = max(r0, (g * p - r["gext"] * f) / (r["gext"] - g) + 0.001)
    return 2 * (r0 + p), 2 * (r0 + p)


def cage_mini(typ, v):
    """Plus petite cage (longueur, largeur) où ce type tient pour cette hauteur et cet usage, ou None ; quand on peut échanger
    longueur contre largeur, celle qui agrandit le moins la trémie donnée. La formule donne le départ ; le tracé contrôlé
    confirme, et agrandit au besoin (échappée, marches qui se croisent)."""
    def f():
        r = _regle(v)
        a0, b0 = max(v["tremie_a"], v["tremie_b"]), min(v["tremie_a"], v["tremie_b"])

        def cout(a, b):
            return round(max(0.0, max(a, b) - a0) + max(0.0, min(a, b) - b0), 4), round(a * b, 6)

        if typ == HELICE and r["gext"] and (r["gmin"] * r["lmin"] - r["gext"] * 0.60) / (r["gext"] - r["gmin"]) > NOYAUX[-1]:
            return None                                          # il faudrait un noyau de plus de 40 cm : voir l'hélice à jour
        departs = []
        for n in _hauteurs(v):
            for larg in [0.0] + [b0 + 0.25 * i for i in range(9)] if typ in (QUART_P, TROIS, QUATRE, QUART_B) else [0.0]:
                a, b = _formule(typ, v, r, n, larg)
                if (n, a, b) not in departs:
                    departs.append((n, a, b))
        mieux = None
        for n, a, b in sorted(departs, key=lambda d: (cout(d[1], d[2]), d[0])):
            w = dict(v, nb_auto=0, nb_hauteurs=n, cage_fermee=1)

            def cage(k):                                         # k pas de 2 cm au-dessus de la formule
                return (math.ceil((a + 0.02 * k) * 100 - 1e-6) / 100.0,
                        math.ceil((b + (0.02 * k if typ in (HELICE, HELICE_J) else 0.0)) * 100 - 1e-6) / 100.0)
            non, oui = -1, None
            # de plus en plus grand, puis au plus juste ; pas à pas avec des paliers d'angle : une marche de plus sur un côté
            # peut rendre la dernière volée trop courte
            for k in list(range(20)) + [24, 32] if typ == QUATRE else (0, 1, 2, 4, 8, 16, 32):
                if mieux and cout(*cage(k)) >= mieux[0]:
                    break
                ecarts = _ecarts(typ, w, cage(k)[0], cage(k)[1], n)
                if ecarts is not None and not ecarts:
                    oui = k
                    break
                if ecarts is not None and "giron au mur" in ecarts:
                    break                                        # allonger la cage ne resserre pas les marches au mur
                non = k
            while oui is not None and oui - non > 1:
                k = (oui + non) // 2
                ecarts = _ecarts(typ, w, cage(k)[0], cage(k)[1], n)
                if ecarts is not None and not ecarts:
                    oui = k
                else:
                    non = k
            if oui is not None:
                a1, b1 = cage(oui)
                mieux = (cout(a1, b1), max(a1, b1), min(a1, b1))
        return mieux[1:] if mieux else None
    return _garder(_cle(v, "cage", typ), f)


def _ecarts(typ, v, a, b, n):
    """Règles que ne respecte pas le meilleur tracé de ce type dans la cage a x b (vide : il tient), None sans tracé."""
    w = dict(v, tremie_a=a, tremie_b=b)
    try:
        L = [_finir(E, w, a, b, False) for E in _candidats(typ, w, a, b, n)]
    except Impossible:
        return None
    return [x["regle"] for x in min(L, key=note)["alertes"] if x["nature"] in ep.BLOQUANTES]


# -- Phrases -----------------------------------------------------------------------------------------
def bilan(v):
    """Texte à montrer : les types qui tiennent, puis les autres avec la règle en cause et la cage qu'il faudrait."""
    L, non = proposer(v)
    oui, pas = [E for E in L if E["passe"]], [E for E in L if not E["passe"]]
    out = []
    if oui:
        out.append("Tiennent dans cette trémie :")
        for E in oui:
            out.append("- %s : %d hauteurs de %s, giron %s, passage %s"
                       % (NOM[E["type_tremie"]], E["n"], ep._cm(E["h"]), ep._cm(E["giron"]), ep._cm(E["largeur"])))
    else:
        out.append("Aucun type ne tient dans cette trémie avec ces règles.")
    if pas or non:
        out.append("Ne tiennent pas :")
        for t, raison in [(E["type_tremie"], [x["texte"] for x in E["alertes"] if x["nature"] in ep.BLOQUANTES][0]) for E in pas] + sorted(non.items()):
            out.append("- %s : %s. %s" % (NOM[t], raison, phrase_cage(t, v)))
    return "\n".join(out)


def phrase_cage(typ, v):
    c = cage_mini(typ, v)
    if c is None:
        return "Pas de cage trouvée pour cet usage"
    return "Il faudrait une cage d'au moins %s x %s" % (ep._m(c[0]), ep._m(c[1]))
