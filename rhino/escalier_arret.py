# -*- coding: utf-8 -*-
"""Escalier qui s'arrête avant la fin de sa courbe : nombre de marches et giron confortables, partie de la courbe employée, reste
(Python pur, testable sans Rhino).

La courbe dessinée ne donne plus la longueur de l'escalier, seulement son tracé. On choisit les marches d'après la hauteur à monter, on
mesure ce qu'il leur faut, et on coupe la courbe à cette longueur : tout le reste (marches, limons, rampe, mains courantes, contrôle) est
calculé sur la partie gardée. v["_arret"] = [longueur de l'escalier sur la foulée, côté, excédent], ou absent : toute la courbe.
"""
from __future__ import division, print_function, absolute_import
import math
import escalier_plan as ep

ARRIVE, TOUT = "arrive", "tout"
LONGUEURS = [(ARRIVE, "S'arrête quand il est arrivé"), (TOUT, "Occupe toute la courbe")]
DEPART, ARRIVEE, CENTRE = "depart", "arrivee", "centre"
COTES = [(DEPART, "Garder le départ"), (ARRIVEE, "Garder l'arrivée"), (CENTRE, "Centrer")]
LIBRE, HAUT, BAS = "libre", "palier_haut", "palier_bas"
EXCEDENTS = [(LIBRE, "Laisser la courbe libre"), (HAUT, "Palier d'arrivée, jusqu'au bout"), (BAS, "Palier de départ, une marche plus haut que le sol")]
H_CONFORT = 0.165                   # hauteur de marche visée : celle que propose déjà la fenêtre d'un escalier neuf
PAS = 0.63                          # 2h + g visé, comme ep.nombre_blondel ; bornes : ep.BLONDEL
PIVOT = 0.15                        # rayon laissé côté jour quand l'escalier s'arrête dans un angle, qui s'arrondit alors
VIF = math.radians(20)              # un sommet qui tourne plus est un angle, pas un point d'une courbe (escalier_tremie.sur_ligne)
MARGE = 1e-4


# ----------------------------------------------------------------------------
# La courbe : angles, arrondis de la foulée, coupe
# ----------------------------------------------------------------------------
def _angles(P, W, fg):
    """[(rang du sommet, ce que l'arrondi prend de chaque côté, rayon, angle signé)] des angles vifs."""
    out = []
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        u, w = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        t = math.atan2(u[0] * w[1] - u[1] * w[0], u[0] * w[0] + u[1] * w[1])
        if abs(t) >= VIF:
            f = fg if t > 0 else W - fg
            out.append((i, f * math.tan(min(abs(t), 3.0) / 2.0), f, t))
    return out


def _arrondie(P, A):
    """La foulée arrondie aux angles A, par pas de 2 degrés ; None si deux arrondis se chevauchent."""
    l = [ep._dist(a, b) for a, b in zip(P, P[1:])]
    pris = [0.0] * len(l)
    for i, d, _f, _t in A:
        pris[i - 1] += d
        pris[i] += d
    if any(p > x + 1e-6 for p, x in zip(pris, l)):
        return None
    A, out = dict((a[0], a) for a in A), []
    for i, p in enumerate(P):
        if i not in A:
            out.append(p)
            continue
        _i, d, f, t = A[i]
        u = ((p[0] - P[i - 1][0]) / l[i - 1], (p[1] - P[i - 1][1]) / l[i - 1])
        s = 1.0 if t > 0 else -1.0
        q = (p[0] - u[0] * d, p[1] - u[1] * d)
        c = (q[0] - s * u[1] * f, q[1] + s * u[0] * f)
        n = max(2, int(math.ceil(abs(t) / math.radians(2))))
        for k in range(n + 1):
            x = t * k / n
            r = (q[0] - c[0], q[1] - c[1])
            out.append((c[0] + r[0] * math.cos(x) - r[1] * math.sin(x), c[1] + r[0] * math.sin(x) + r[1] * math.cos(x)))
    return ep._nettoie(out)


def _directions(P):
    """[(angle à l'arrivée, angle au départ)] de la courbe à chaque sommet de P : le même sur une partie lisse, deux à un angle vif."""
    A = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(P, P[1:])]
    out = [[A[0], A[0]]] + [None] * (len(P) - 2) + [[A[-1], A[-1]]]
    for i in range(1, len(P) - 1):
        t = _ecart(A[i - 1], A[i])
        out[i] = [A[i - 1] + t / 2.0] * 2 if abs(t) < VIF else [A[i - 1], A[i]]
    for i, k in ((0, 1), (-1, -2)):                                      # les bouts d'un arc continuent de tourner
        a = A[0] if i == 0 else A[-1]
        out[i] = [a - _ecart(a, out[k][0] if i == 0 else out[k][1])] * 2
    return out


def _ecart(a, b):
    return (b - a + math.pi) % (2 * math.pi) - math.pi


def _part(P, a, b, D=None):
    """La partie de P entre les abscisses a et b, dessinée par les tangentes de la courbe et non par ses cordes : les bords décalés lui
    restent parallèles, et la contremarche des bouts est perpendiculaire à la courbe, même en plein tournant. D : ses directions."""
    C, D = ep._cumul(P), D or _directions(P)

    def en(s, k):
        """Point et direction à l'abscisse s, dans le segment k."""
        l = C[k + 1] - C[k]
        f = (s - C[k]) / (l or 1.0)
        x = f * _ecart(D[k][1], D[k + 1][0])
        m = D[k][1] + x / 2.0 if abs(_ecart(D[k][1], D[k + 1][0])) > 1e-9 else math.atan2(P[k + 1][1] - P[k][1], P[k + 1][0] - P[k][0])
        return (P[k][0] + f * l * math.cos(m), P[k][1] + f * l * math.sin(m)), D[k][1] + x
    Q = []                                                               # (point, direction d'arrivée, direction de départ)
    for k in range(len(P) - 1):
        if C[k + 1] <= a + 1e-6 or C[k] >= b - 1e-6:
            continue
        for s, vrai in ((max(a, C[k]), P[k]), (min(b, C[k + 1]), P[k + 1])):
            p, t = en(s, k)
            Q.append((vrai if min(abs(s - C[k]), abs(s - C[k + 1])) < 1e-9 else p, t))
    out = [Q[0][0]]
    for (p, u), (q, t) in zip(Q, Q[1:]):
        x = math.sin(_ecart(u, t))
        if abs(x) > 1e-5 and ep._dist(p, q) > 1e-6:                      # là où les deux tangentes se croisent
            m = ((q[0] - p[0]) * math.sin(t) - (q[1] - p[1]) * math.cos(t)) / x
            r = (p[0] + m * math.cos(u), p[1] + m * math.sin(u))
            if 0 < m and ep._dist(p, r) + ep._dist(r, q) < 1.05 * ep._dist(p, q):
                out.append(r)
        out.append(q)
    return _droites(out)


def _droites(P):
    """P sans ses sommets alignés, à un dixième de millimètre près."""
    out = [P[0]]
    for q, r in zip(P[1:], P[2:]):
        a, l = out[-1], ep._dist(out[-1], r)
        if ep._dist(a, q) > 1e-6 and l > 1e-9 and abs((q[0] - a[0]) * (r[1] - a[1]) - (q[1] - a[1]) * (r[0] - a[0])) / l > 2e-6:
            out.append(q)
    return ep._nettoie(out + [P[-1]])


class Trace(object):
    """La courbe v["_foulee"] et la foulée où l'on compte les girons : la même, ou arrondie aux angles (balancement continu)."""

    def __init__(self, v):
        self.v, self.P, W, fg = v, ep._nettoie(v["_foulee"]), float(v["largeur"]), ep._bord_foulee(v)
        self.A = _angles(self.P, W, fg)
        self.R = _arrondie(self.P, self.A) if self.A else None
        seule = dict(v, _arret=None)
        self.ronde = bool(self.R) and v.get("balancement", ep.VOISINES) == ep.CONTINU \
            and ep._ligne_brisee(seule, max(2, int(round(ep._cumul(self.P)[-1] / 0.29)))) is not None
        self.long = ep._cumul(self.R if self.ronde else self.P)[-1]

    def _bornes(self, besoin, cote, L):
        libre = max(0.0, L - besoin)
        a = {DEPART: 0.0, ARRIVEE: libre, CENTRE: libre / 2.0}[cote]
        return a, min(L, a + besoin)

    def _brute(self, s):
        """Abscisse sur la courbe dessinée ; None quand s tombe dans l'arrondi d'un angle."""
        C, garde = ep._cumul(self.P), 0.0
        for i, d, f, t in self.A:
            arc = f * abs(t) if self.ronde else 2 * d
            a = C[i] - d - garde
            if s <= a + MARGE:
                break
            if s < a + arc - MARGE:
                return None
            garde += 2 * d - arc
        return s + garde if self.ronde else s

    def _decoupe(self, P, B, D=None):
        fin = ep._cumul(P)[-1]
        X = [0.0] + [min(max(0.0, b), fin) for b in B] + [fin]
        return [_part(P, a, b, D) if b - a > 1e-3 else None for a, b in zip(X, X[1:])]

    def couper(self, besoin, cote):
        """(avant, escalier, après) : la courbe coupée, l'un des bouts pouvant être None. Quand une coupe tombe dans un angle, ou trop près
        pour y balancer les marches, tous les angles s'arrondissent : la contremarche y est perpendiculaire à la foulée."""
        B = [self._brute(s) for s in self._bornes(besoin, cote, self.long)]
        if None not in B:
            M = self._decoupe(self.P, B)
            v = dict(self.v, _foulee=M[1], _arret=None)
            if not _angles(M[1], float(v["largeur"]), ep._bord_foulee(v)) or not self.ronde or ep._ligne_brisee(v, max(
                    2, int(v["nb_hauteurs"]) - 1)) is not None:
                return M
        R = _arrondie(self.P, [(i, d * (f + PIVOT) / f, f + PIVOT, t) for i, d, f, t in self.A]) or self.R or self.P
        A = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(R, R[1:])]
        D = [[A[0]] * 2] + [None] * (len(R) - 2) + [[A[-1]] * 2]
        for i in range(1, len(R) - 1):                                   # une droite reste droite : son bout a sa direction, pas la moyenne
            a, b = ep._dist(R[i - 1], R[i]), ep._dist(R[i], R[i + 1])
            x = _ecart(A[i - 1], A[i])
            D[i] = [A[i - 1] + (0.0 if a > 1.5 * b else x if b > 1.5 * a else x / 2.0)] * 2
        return self._decoupe(R, self._bornes(besoin, cote, ep._cumul(R)[-1]), D)


def ligne(v):
    """La foulée de l'escalier : la courbe dessinée, ou la partie où il s'arrête."""
    if not v.get("_arret") or v["_arret"][2] != LIBRE:
        return ep._nettoie(v["_foulee"])
    return Trace(v).couper(*v["_arret"][:2])[1]


def restes(v):
    """[polyligne] de ce que l'escalier laisse de la courbe."""
    if not v.get("_arret") or v["_arret"][2] != LIBRE:
        return []
    M = Trace(v).couper(*v["_arret"][:2])
    return [m for m in (M[0], M[2]) if m]


def pointille(P, plein=0.12, vide=0.08):
    C, s, out = ep._cumul(P), 0.0, []
    while s < C[-1] - 1e-6:
        out.append(_part(P, s, min(C[-1], s + plein)))
        s += plein + vide
    return [p for p in out if len(p) > 1]


# ----------------------------------------------------------------------------
# Les marches
# ----------------------------------------------------------------------------
def _tiendrait(r, H, L, k):
    """Ce qui tiendrait sur une courbe trop courte, d'après la règle r : des marches plus hautes, ou au moins telle longueur, ou une autre forme."""
    if not r:
        return ""
    m = int(math.ceil(H / r["hmax"] - 1e-9))
    g = max(r["gmin"], ep.BLONDEL[0] - 2 * H / m)
    if (m - 1) * g <= L + MARGE:
        return " Des marches plus hautes y tiennent : %d hauteurs de %s, giron de %s." % (k, ep._cm(H / k), ep._cm(L / (k - 1)))
    return " Au plus court, il faut %s (%d hauteurs de %s, giron de %s) ; sinon une autre forme : tournant ou à palier, dans une trémie." % (
        ep._m((m - 1) * g), m, ep._cm(H / m), ep._cm(g))


def choisir(v, n=None):
    """Ce que l'escalier devient sur sa courbe : {"n", "giron", "arret" (v["_arret"] ou None), "phrase"}. n : nombre de hauteurs voulu."""
    H, r, W = float(v["hauteur"]), ep.regle(v.get("reglement", "libre")), float(v["largeur"])
    hmax, gmin, gmax = r["hmax"] if r else 0.25, r["gmin"] if r else 0.0, r["gmax"] if r and r["gmax"] else 1.0
    seule = dict(v, _arret=None)
    L = Trace(seule).long
    m = n or max(ep.nombre_hauteurs(H, H_CONFORT), int(math.ceil(H / hmax - 1e-9)))
    vise, pas = float(v.get("giron_vise") or 0.0), float(v.get("pas_vise") or PAS)
    g = vise if vise else min(max(pas - 2 * H / m, gmin, ep.GIRON_IMPOSSIBLE), gmax)
    besoin, toute = (m - 1) * g, L / (m - 1)
    if besoin > L + MARGE:                                               # trop court : l'escalier ne dépasse pas la courbe
        k = n or ep.nombre_blondel(H, L, hmax, gmin=gmin, gmax=gmax)
        h, x = H / k, L / (k - 1)
        phrase = ""
        if not ep.BLONDEL[0] - ep.TOL <= 2 * h + x <= ep.BLONDEL[1] + ep.TOL or x < gmin - ep.TOL:
            phrase = "Courbe trop courte de %s pour %d hauteurs de %s et un giron de %s ; elle est occupée entière." % (
                ep._m(besoin - L), m, ep._cm(H / m), ep._cm(g)) + _tiendrait(r, H, L, k)
        return {"n": k, "giron": x, "arret": None, "phrase": phrase}
    if not vise and abs(pas - PAS) < 1e-6 and 2 * H / m + toute <= ep.BLONDEL[1] + ep.TOL and toute <= gmax + ep.TOL:
        return {"n": m, "giron": toute, "arret": None, "phrase": ""}     # le reste tient dans les marches sans quitter Blondel
    ou, phrase = v.get("excedent", LIBRE), ""
    if ou != LIBRE:
        k = m - 1 if ou == HAUT else m - 2                               # le palier d'arrivée est au niveau de l'étage, celui de départ est une marche
        p = L - k * g
        if k < ep.VOLEE_MINI:
            phrase = "Pas de palier : il faut %d marches de suite au moins. " % ep.VOLEE_MINI
        elif p < W - ep.TOL:
            phrase = "Pas de palier : il ferait %s, moins que la largeur de l'escalier. " % ep._m(p)
        else:
            return {"n": m, "giron": g, "arret": [L - p, DEPART, ou], "phrase": "Palier %s de %s, jusqu'au bout de la courbe." % (
                "d'arrivée" if ou == HAUT else "de départ", ep._m(p))}
    return {"n": m, "giron": g, "arret": [besoin, v.get("arret", DEPART), LIBRE],
            "phrase": phrase + "%s de courbe non utilisés, sur %s." % (ep._m(L - besoin), ep._m(L))}


def avec_palier(v):
    """Comme ep.calcul_courbe : une volée, et un palier qui suit le reste de la courbe, en haut (au niveau de l'étage) ou en bas (la première marche)."""
    volee, _cote, ou = v["_arret"]
    T, n, W, fg = Trace(v), max(2, int(v["nb_hauteurs"])), float(v["largeur"]), ep._bord_foulee(v)
    h = v["hauteur"] / n
    M = T.couper(volee, DEPART if ou == HAUT else ARRIVEE)
    droite, reste = M[1], M[2 if ou == HAUT else 0]
    k = n if ou == HAUT else n - 1
    r = ep.calcul_courbe(dict(v, _foulee=droite, _arret=None, nb_hauteurs=k, hauteur=h * k))
    G, D = ep.decale(reste, fg), ep.decale(reste, fg - W)
    if ou == HAUT:
        G[0], D[0] = r["arrivee"]
        p = ep._marche(n, "palier", G[0], D[0], G[-1], D[-1], G, D)
        marches, arrivee = r["marches"] + [p], (G[-1], D[-1])
        foulee = r["foulee"] + [tuple(q) + (n * h,) for q in reste[1:]]
        nez = [(k * r["giron"], (k + 1) * h) for k in range(n)]
    else:
        G[-1], D[-1] = r["marches"][0]["av_g"], r["marches"][0]["av_d"]
        p = ep._marche(1, "palier", G[0], D[0], G[-1], D[-1], G, D)
        marches, arrivee = [p] + [dict(m, niveau=m["niveau"] + 1) for m in r["marches"]], r["arrivee"]
        foulee = [tuple(q) + (h,) for q in reste[:-1]] + [(q[0], q[1], q[2] + h) for q in r["foulee"]]
        d = T.long - volee
        nez = [(0.0, h)] + [(d + k * r["giron"], (k + 2) * h) for k in range(n - 1)]
    return {"n": n, "h": h, "giron": r["giron"], "largeur": W, "hauteur": v["hauteur"], "marches": marches, "arrivee": arrivee,
            "foulee": foulee, "longueur": T.long, "nez": nez, "palier_arrivee": ou == HAUT}
