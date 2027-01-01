# -*- coding: utf-8 -*-
"""Autour de la fenêtre d'après une courbe : imposte et allège vitrées, embrasure évasée, habillage des parois, encadrement, débit des bois.
Python pur, sans Rhino.

La baie est tendue entre trois contours aux côtés appariés : celui du dormant, et un de chaque côté, élargi, sur la face du mur. Tout se
construit sur ces contours, côté par côté, si bien que le trou, l'habillage et l'encadrement se touchent exactement.
  avant    du côté de la face qui porte la courbe        arriere  du côté de l'autre face
Les volumes sont décrits par des « rives » : pour chaque côté, des lignes de points 3D qui se correspondent (repère du bloc, en mètres)."""
from __future__ import division, print_function, absolute_import
import math
import fenetre_contour as C
import fenetre_plan as W

TRAVERSE = 0.015        # ce que la traverse d'une imposte ajoute au cadre de la fenêtre, du côté de l'imposte
MINI_PANNEAU = 0.08     # hauteur vitrée minimale d'une imposte ou d'une allège
COTE_PANNEAU = 0.25     # côté droit plus court : le panneau prend toute la largeur de la fenêtre
ANGLE_MAXI = 70.0
POINTE_MAXI = 3.0       # à une pointe aiguë, l'embrasure s'arrête à tant de fois sa largeur


# ----------------------------------------------------------------------------
# Imposte et allège vitrées
# ----------------------------------------------------------------------------
def _renverser(b):
    """Haut et bas échangés, dans le sens direct."""
    return C.orienter([C.Cote([(x, -y) for x, y in c.pts], [(u, -v) for u, v in c.tan], c.droit, c.src) for c in b])


def _lisse(c, u):
    """Point exact et tangente d'un côté au paramètre u (rang + fraction)."""
    if c.droit:
        return C._en(c, u)
    i = min(max(int(u), 0), len(c.pts) - 2)
    t, p, q = u - i, c.pts[i], c.pts[i + 1]
    h = math.hypot(q[0] - p[0], q[1] - p[1])
    A = ((1 + 2 * t) * (1 - t) ** 2, t * (1 - t) ** 2 * h, t * t * (3 - 2 * t), t * t * (t - 1) * h)
    return tuple(A[0] * p[k] + A[1] * c.tan[i][k] + A[2] * q[k] + A[3] * c.tan[i + 1][k] for k in (0, 1)), C._en(c, u)[1]


def _couper_cote(c, u):
    """Le côté en deux, au paramètre u ; un seul si u est à un bout."""
    n = len(c.pts) - 1
    if u < 1e-6 or u > n - 1e-6:
        return [c]
    p, t = _lisse(c, u)
    i, j = int(math.floor(u + 1e-9)), int(math.ceil(u - 1e-9))
    A, B = (c.pts[:i + 1], c.tan[:i + 1]), (c.pts[j:], c.tan[j:])
    if i != j:
        A, B = (A[0] + [p], A[1] + [t]), ([p] + B[0], [t] + B[1])
    return [C.Cote(list(A[0]), list(A[1]), c.droit, c.src), C.Cote(list(B[0]), list(B[1]), c.droit, c.src)]


def _extreme(b, s):
    """Le contour coupé à son point le plus à droite (s = 1) ou à gauche (-1), le plus haut s'il y en a plusieurs : (contour, rang du côté qui
    commence là)."""
    mieux = None
    for i, c in enumerate(b):
        for k in range(len(c.pts)):
            q = (round(s * c.pts[k][0], 6), round(c.pts[k][1], 6))
            if mieux is None or q > mieux[0]:
                mieux = (q, i, float(k))
        if not c.droit:
            for k in range(len(c.pts) - 1):            # tangente verticale entre deux points
                u, v = c.tan[k][0], c.tan[k + 1][0]
                if u * v < 0:
                    p = k + u / (u - v)
                    x, y = _lisse(c, p)[0]
                    q = (round(s * x, 6), round(y, 6))
                    if q > mieux[0]:
                        mieux = (q, i, p)
    _q, i, u = mieux
    L = _couper_cote(b[i], u)
    if len(L) == 2:
        return b[:i] + L + b[i + 1:], i + 1
    return b, i if u < 0.5 else (i + 1) % len(b)


def _droits(b):
    """Réunit les segments qui se prolongent."""
    out = []
    for c in b:
        if out and c.droit and out[-1].droit and abs(C._tourne(out[-1].tan[0], c.tan[0])) < 1e-3:
            c = C.segment(out.pop().pts[0], c.pts[-1])
        out.append(c)
    if len(out) > 1 and out[0].droit and out[-1].droit and abs(C._tourne(out[-1].tan[0], out[0].tan[0])) < 1e-3:
        out[0] = C.segment(out.pop().pts[0], out[0].pts[-1])
    return out


def _net(b):
    """Le contour b sans les côtés de moins d'un millimètre laissés entre deux droites qui se prolongent."""
    L = list(b)
    for c in b:
        i = [k for k, x in enumerate(L) if x is c]
        if not i:
            continue
        i = i[0]
        p, s = L[i - 1], L[(i + 1) % len(L)]
        if len(L) > 3 and p.droit and s.droit and abs(C._tourne(p.tan[0], s.tan[0])) < 0.5 and math.hypot(c.pts[-1][0] - c.pts[0][0], c.pts[-1][1] - c.pts[0][1]) < 1e-3:
            q = C.segment(p.pts[0], s.pts[-1])
            L = [q if x is p else x for x in L if x is not c and x is not s]
    return L


def dessus(b, h):
    """(contour rehaussé de h, panneau ajouté, rang du côté droit qui le porte ou None s'il prend toute la largeur)."""
    x0, _y0, x1, y1 = C.boite(b)
    haut = y1 + h
    n = len(b)
    L = [i for i, c in enumerate(b) if c.droit and min(c.pts[0][1], c.pts[1][1]) > y1 - 1e-4]
    if len(L) == 1:
        i = L[0]
        c = b[i]
        (xa, ya), (xb, yb) = c.pts
        coins = [C._tourne(b[i - 1].tan[-1], c.tan[0]), C._tourne(c.tan[0], b[(i + 1) % n].tan[0])]
        if abs(xa - xb) >= COTE_PANNEAU and min(coins) > 3.0:
            t = [C.segment((xa, ya), (xa, haut)), C.segment((xa, haut), (xb, haut)), C.segment((xb, haut), (xb, yb))]
            return _droits(b[:i] + t + b[i + 1:]), [C.segment((xb, yb), (xa, ya))] + t, i
    b, i = _extreme(b, 1)
    b = b[i:] + b[:i]                                # commence au point le plus à droite
    b, j = _extreme(b, -1)
    if b[0].pts[0][0] < x1 - 1e-5:                   # la coupe à gauche a pu décaler les rangs : retrouver la droite
        k = max(range(len(b)), key=lambda k: (round(b[k].pts[0][0], 6), b[k].pts[0][1]))
        b, j = b[k:] + b[:k], (j - k) % len(b)
    j = j or len(b)
    dessus_, dessous_ = b[:j], b[j:]
    R, G = b[0].pts[0], b[j % len(b)].pts[0]
    t = [C.segment(R, (R[0], haut)), C.segment((R[0], haut), (G[0], haut)), C.segment((G[0], haut), G)]
    return _droits(t + dessous_), t + [c.inverse() for c in reversed(dessus_)], None


def etendre(b, imposte, allege):
    """Contour hors tout d'une fenêtre avec son imposte et son allège : (contour, {"imposte": panneau, "allege": panneau})."""
    P = {}
    if imposte:
        b, P["imposte"], _i = dessus(b, imposte)
    if allege:
        r, p, _i = dessus(_renverser(b), allege)
        b, P["allege"] = _renverser(r), _renverser(p)
    return C.orienter(b), P


def _entre_joues(p, xa, xb, haut):
    """Le panneau p (trois segments, puis le dessus de la fenêtre de gauche à droite) resserré entre deux verticales et sous une horizontale."""
    D = p[3:]
    def premier(L, x, s):                             # rang du côté et paramètre où L passe x, dans le sens s
        for i, c in enumerate(L):
            for k in range(len(c.pts) - 1):
                u, v = s * (c.pts[k][0] - x), s * (c.pts[k + 1][0] - x)
                if u < 0 <= v:
                    a, b = 0.0, 1.0
                    for _n in range(40):
                        m = (a + b) / 2
                        a, b = (m, b) if s * (_lisse(c, k + m)[0][0] - x) < 0 else (a, m)
                    return i, k + b
        return None
    g = premier(D, xa, 1)
    if g is None:
        return None
    D = _couper_cote(D[g[0]], g[1])[-1:] + D[g[0] + 1:]
    R = [c.inverse() for c in reversed(D)]
    d = premier(R, xb, -1)
    if d is None:
        return None
    R = _couper_cote(R[d[0]], d[1])[-1:] + R[d[0] + 1:]
    D = [c.inverse() for c in reversed(R)]
    G, E = D[0].pts[0], D[-1].pts[-1]
    return [C.segment(E, (xb, haut)), C.segment((xb, haut), (xa, haut)), C.segment((xa, haut), G)] + D


def panneaux(base, e, imposte, allege):
    """(contour hors tout, {nom: [vides du vitrage]}, {nom: panneau}) ; lève Refus. base : contour de la fenêtre seule."""
    T, P = etendre(base, imposte, allege)
    out = {}
    for nom, h, quoi in (("imposte", imposte, u"l'imposte vitrée"), ("allege", allege, u"l'allège vitrée")):
        if not h:
            continue
        if h < e + TRAVERSE + MINI_PANNEAU:
            raise W.Refus(u"%s est trop basse : il lui faut au moins %.0f cm, cadre et traverse compris." % (quoi, math.ceil(100 * (e + TRAVERSE + MINI_PANNEAU))))
        f = _renverser if nom == "allege" else lambda b: b
        dedans = C.decaler(f(base), e - TRAVERSE)
        if len(dedans) != 1:
            raise W.Refus(u"la courbe se resserre trop pour porter %s." % quoi)
        b = dedans[0]
        x0, _y0, x1, y1 = C.boite(f(base))
        haut = y1 + h
        _t, p, cote = dessus(f(base), h)
        if cote is not None:
            xa, xb = p[1].pts[0][0], p[3].pts[0][0]
            q = [C.segment(a, b_) for a, b_ in (lambda r: zip(r, r[1:] + r[:1]))([(xb, y1 - e + TRAVERSE), (xa, y1 - e + TRAVERSE), (xa, haut), (xb, haut)])]
        elif any(C._tourne(u.tan[-1], v.tan[0]) < -20.0 for u, v in zip(p[3:], p[4:])):
            # une pointe : on part du contour lui-même, sinon le décalage l'arrondirait en deçà et elle percerait la traverse
            q = _entre_joues(p, x0 + e - TRAVERSE, x1 - e + TRAVERSE, haut - e + TRAVERSE)
            vides = [f(v) for v in C.decaler(q, TRAVERSE, W.MINI_VERRE) if C.decaler(v, W.PARCLOSE, W.MINI_VERRE)] if q else []
            if not vides:
                raise W.Refus(u"%s ne laisse pas de place au vitrage : l'agrandir, ou réduire la largeur du cadre." % quoi)
            out[nom] = vides
            continue
        else:
            _t, q, _i = dessus(b, haut - C.boite(b)[3])
            d = q[3:]                                 # le dessus de la fenêtre, rentré ; ses deux bouts rejoignent le bord à l'horizontale
            G, D = d[0].pts[0], d[-1].pts[-1]
            q = [C.segment(D, (x1, D[1])), C.segment((x1, D[1]), (x1, haut)), C.segment((x1, haut), (x0, haut)), C.segment((x0, haut), (x0, G[1])), C.segment((x0, G[1]), G)] + d
        vides = [f(v) for v in C.decaler(q, e, W.MINI_VERRE) if C.decaler(v, W.PARCLOSE, W.MINI_VERRE)]
        if not vides:
            raise W.Refus(u"%s ne laisse pas de place au vitrage : l'agrandir, ou réduire la largeur du cadre." % quoi)
        out[nom] = vides
    return T, out, P


# ----------------------------------------------------------------------------
# Encadrement logé dans la baie : le châssis tient dans ce qu'il laisse
# ----------------------------------------------------------------------------
PIED_FRANC = 20.0       # degrés : un bas droit relié plus doucement à ses côtés n'arrête pas l'encadrement, qui fait alors le tour


def _pied(b, h):
    """Le contour b, ses côtés prolongés de h sous son bas droit ; None s'il n'a pas de bas droit, ou s'il s'y raccorde en douceur."""
    n, out, vu = len(b), [], False
    for i, c in enumerate(b):
        if not (c.droit and base(b, c)):
            out.append(c)
            continue
        a, d = b[i - 1].tan[-1], b[(i + 1) % n].tan[0]
        if min(C._tourne(a, c.tan[0]), C._tourne(c.tan[0], d)) < PIED_FRANC or a[1] > -0.2 or d[1] < 0.2:
            return None
        (xa, ya), (xb, yb) = c.pts
        p, q = (xa - a[0] * h / a[1], ya - h), (xb - d[0] * h / d[1], yb - h)
        if q[0] - p[0] < 1e-3:
            return None
        out += [C.segment((xa, ya), p), C.segment(p, q), C.segment(q, (xb, yb))]
        vu = True
    return out if vu else None


def pied_franc(b):
    """Vrai si l'encadrement peut s'arrêter sur le bas du contour b : droit, avec un angle net à chaque bout."""
    return _pied(b, 0.01) is not None


def _resserrer(b, d, pose):
    """Le contour b rentré de d ; pose : son bas droit ne bouge pas. None s'il n'en reste pas un seul morceau."""
    if pose:
        L = C.couper(C.decaler(_pied(b, 2 * d), d), 1, min(p[1] for c in b for p in c.pts), 1)
    else:
        L = C.decaler(b, d)
    return C.orienter(L[0]) if len(L) == 1 else None


def loger(b, d, imposte, allege, pose):
    """Place laissée par un encadrement de largeur d dans la baie tendue autour du contour b : (contour de la fenêtre, contour hors tout, imposte,
    allège vitrée, vrai si l'encadrement est plus large que d par endroits). pose : il s'arrête sur le bas de la baie. Lève Refus."""
    etroit = W.Refus(u"un encadrement de %.0f cm ne laisse pas la place d'une fenêtre dans cette baie." % (100 * d))
    T = etendre(b, imposte, allege)[0]
    f = _resserrer(b, d, pose and not allege)
    if f is None:
        raise etroit
    (_x0, y0, _x1, y1), (_x2, y2, _x3, y3) = C.boite(b), C.boite(f)
    if imposte:                                      # sous une pointe, la fenêtre perd plus que d : son imposte rattrape la différence
        imposte += y1 - d - y3
    if allege:
        allege += y2 - y0 - (0.0 if pose else d)
    N = etendre(f, imposte, allege)[0]
    P, bas, bords = C.points(T), C.boite(T)[1], [C.points(q) for q in (T, N)]
    L = [C.distance(p, P) for p in C.points(N) if not pose or p[1] > bas + 1.01 * d]
    if not all(C.dedans(p, P) or C.distance(p, P) < 1e-6 for p in bords[1]) or not L or min(L) < d - 1e-3:
        raise W.Refus(u"cet encadrement ne tient pas dans la baie avec son imposte ou son allège : le mettre autour de la baie, ou le faire moins large.")
    coins = [p for p, _a in C.pointes(N)]
    large = [p for p in C.points(N) if (not pose or p[1] > bas + 1.01 * d) and C.distance(p, P) > d + 2e-3 and not any(math.hypot(p[0] - q[0], p[1] - q[1]) < 3 * d for q in coins)]
    milieux = [C._en(c, (len(c.pts) - 1) / 2.0)[0] for c in N if not (pose and base(N, c))]
    return f, N, imposte, allege, bool(large) or any(C.distance(p, P) > d + 2e-3 for p in milieux)


# ----------------------------------------------------------------------------
# Contours élargis, aux côtés appariés
# ----------------------------------------------------------------------------
def decouper(b, pas=95.0):
    """Le même contour, sans côté qui tourne de plus de pas degrés : aucun ne revient sur lui-même."""
    out = []
    for c in b:
        if c.droit:
            out.append(c)
            continue
        A = [0.0]
        for u, v in zip(c.tan, c.tan[1:]):
            A.append(A[-1] + abs(C._tourne(u, v)))
        n = max(1, int(math.ceil(A[-1] / pas - 1e-6)))
        K = [0] + [min(range(len(A)), key=lambda i, k=k: abs(A[i] - A[-1] * k / n)) for k in range(1, n)] + [len(A) - 1]
        K = sorted(set(K))
        out += [C.Cote(c.pts[i:j + 1], c.tan[i:j + 1], False, c.src) for i, j in zip(K, K[1:])]
    return out


def base(b, c):
    """Vrai si le côté c est au bas du contour b, droit et horizontal."""
    y0 = min(p[1] for q in b for p in q.pts)
    return max(p[1] for p in c.pts) < y0 + 1e-4


def ecarter(b, d, plat=False, moins=0.0, pose=False):
    """Contour élargi de d - moins vers l'extérieur : pour chaque côté, les images de ses points. Les pointes restent des pointes.
    plat : rien ne descend, le bas horizontal ne recule que de moins. pose : il ne bouge pas du tout."""
    n, plat = len(b), plat or pose
    bas = [plat and base(b, c) for c in b]
    droits = [c.droit or C.droite(c.pts, 1e-6) for c in b]
    N = lambda t: (t[1], -t[0])                      # vers l'extérieur

    def image(p, t, i):
        u = N(t)
        k = 0.0 if bas[i] else d
        v = max(u[1], 0.0) if plat and not droits[i] and any(bas) else u[1]
        m = 0.0 if pose and bas[i] else moins
        return p[0] + k * u[0] - m * u[0], p[1] + k * v - m * u[1]
    coins = []                                       # point commun aux côtés i et i + 1
    for i in range(n):
        a, c = b[i], b[(i + 1) % n]
        p, u, v = a.pts[-1], N(a.tan[-1]), N(c.tan[0])
        f, g = [(0.0 if bas[j] else d) - (0.0 if pose and bas[j] else moins) for j in (i, (i + 1) % n)]
        det = u[0] * v[1] - u[1] * v[0]
        if abs(det) < math.sin(math.radians(3.0)):   # raccord sans pointe
            q, r = image(p, a.tan[-1], i), image(p, c.tan[0], (i + 1) % n)
            coins.append(((q[0] + r[0]) / 2, (q[1] + r[1]) / 2))
            continue
        x, y = (f * v[1] - g * u[1]) / det, (u[0] * g - v[0] * f) / det
        l, m = math.hypot(x, y), POINTE_MAXI * max(abs(f), abs(g))
        if l > m > 0:
            x, y = x * m / l, y * m / l
        coins.append((p[0] + x, p[1] + y))
    out = []
    for i, c in enumerate(b):
        A, B = coins[i - 1], coins[i]
        if c.droit:
            out.append([A, B])
            continue
        Q = [image(p, t, i) for p, t in zip(c.pts, c.tan)]
        S = [0.0]
        for p, q in zip(Q, Q[1:]):
            S.append(S[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
        l = S[-1] or 1.0
        for bout, but in ((0, A), (-1, B)):
            dx, dy = but[0] - Q[bout][0], but[1] - Q[bout][1]
            r = math.hypot(dx, dy)
            if r < 1e-9:
                continue
            z = min(l / 2, max(6 * r, 0.05 * l))     # sur cette longueur, le côté rejoint sa pointe en douceur
            for k, s in enumerate(S):
                w = 1 - (s if bout == 0 else S[-1] - s) / z
                if w > 0:
                    Q[k] = (Q[k][0] + dx * w * w, Q[k][1] + dy * w * w)
        Q[0], Q[-1] = A, B
        out.append(Q)
    return out


def contour(L):
    """Côtés donnés par leurs points -> contour, tangentes recalculées."""
    out = []
    for P in L:
        if len(P) == 2:
            out.append(C.segment(*P))
            continue
        out.append(C.Cote(list(P), tangentes(P)))
    return out


def tangentes(P):
    """Directions unitaires d'une ligne de points (dimension quelconque), par paraboles."""
    n, dim, T = len(P) - 1, len(P[0]), []
    H = [math.sqrt(sum((b[k] - a[k]) ** 2 for k in range(dim))) or 1e-12 for a, b in zip(P, P[1:])]
    for i in range(n + 1):
        j = min(max(i, 1), n - 1)
        if n < 2:
            v = [b - a for a, b in zip(P[0], P[1])]
        else:
            g, h = H[j - 1], H[j]
            a = [(P[j][k] - P[j - 1][k]) / g for k in range(dim)]
            b = [(P[j + 1][k] - P[j][k]) / h for k in range(dim)]
            c = [(y - x) / (g + h) for x, y in zip(a, b)]
            m = [x + z * g for x, z in zip(a, c)]
            v = m if i == j else [x - 2 * z * g for x, z in zip(m, c)] if i < j else [x + 2 * z * h for x, z in zip(m, c)]
        l = math.sqrt(sum(x * x for x in v)) or 1.0
        T.append(tuple(x / l for x in v))
    return T


def se_recoupe(b, L):
    """Vrai si le contour élargi L (côtés de b) se croise ou retourne un côté."""
    for c, P in zip(b, L):
        if math.hypot(P[-1][0] - P[0][0], P[-1][1] - P[0][1]) < 1e-6 and not base(b, c):
            return True
        q = zip(c.pts, c.pts[1:], P, P[1:])
        if any((v[0] - u[0]) * (y[0] - x[0]) + (v[1] - u[1]) * (y[1] - x[1]) < -1e-12 for u, v, x, y in q):
            return True
    q = contour(L)
    if C.aire(q) <= 0:
        return True
    try:
        C.verifier([c for c in q if len(c.pts) > 2 or math.hypot(c.pts[0][0] - c.pts[1][0], c.pts[0][1] - c.pts[1][1]) > 1e-7], W.Refus)
    except W.Refus:
        return True
    return False


# ----------------------------------------------------------------------------
# Ce qui entoure la fenêtre dans l'épaisseur du mur
# ----------------------------------------------------------------------------
PAROI = 0.008           # épaisseur de l'habillage des parois
FAIBLE = 0.005          # moins de profondeur entre le châssis et la face du mur : ni parois, ni embrasure


def _dit_exterieur(reg, avant):
    return avant != reg["retourne"]


def angle(reg, avant):
    """Angle de l'embrasure (degrés) du côté de la face de la courbe (avant) ou de l'autre."""
    return reg["angle_ext" if _dit_exterieur(reg, avant) else "angle_int"]


def loge(reg):
    """Vrai si l'encadrement est dans la baie."""
    return reg["encadrement"] != "aucun" and reg["enc_place"] == "dans"


def encadre(reg, avant):
    """Vrai s'il y a un encadrement du côté de la face de la courbe (avant) ou de l'autre."""
    return reg["encadrement"] in ("deux", "ext" if _dit_exterieur(reg, avant) else "int")


def evasee(reg):
    return bool(reg["angle_ext"] or reg["angle_int"])


def a_plat(reg):
    return reg["appui_plat"] or reg["au_sol"]


def anneaux(reg, r, y0, y1, bas=None):
    """Volume à retirer d'une baie évasée : [(y, [côtés])] de la face de la courbe vers l'autre, y depuis cette face ; y1 et y0 : ses deux
    bouts. bas : ordonnée où descend une baie qui touche le sol."""
    S, t = decouper(r["baie"]), reg["retrait"]
    tan = [math.tan(math.radians(angle(reg, q))) for q in (True, False)]
    Y = [(y1, (y1 + t) * tan[0])] + ([(-t, 0.0)] if tan[0] else []) + ([(-t - W.EP, 0.0)] if tan[1] else []) + [(y0, (-t - W.EP - y0) * tan[1])]
    out = []
    for y, d in Y:
        L = ecarter(S, max(d, 0.0), a_plat(reg))
        if d > 1e-9 and se_recoupe(S, L):
            raise W.Refus(_trop_ouverte(S, reg, d, tan[0 if y == y1 else 1]))
        if bas is not None:
            M = []
            for c, P in zip(S, L):
                if base(S, c):
                    p, q = P[0], P[-1]
                    M += [[p, (p[0], bas)], [(p[0], bas), (q[0], bas)], [(q[0], bas), q]]
                else:
                    M.append(P)
            L = M
        out.append((y, L))
    return out


def _trop_ouverte(S, reg, d, tan):
    prof = d / tan
    for a in range(int(math.degrees(math.atan(tan))) - 1, 0, -1):
        if not se_recoupe(S, ecarter(S, prof * math.tan(math.radians(a)), a_plat(reg))):
            return u"à cet angle l'embrasure se recoupe dans les creux de la courbe : %d° au plus." % a
    return u"la courbe a des creux trop serrés pour une embrasure évasée."


def _table(g, z, s0, s1, n=800):
    """[(x, y, s)] de la face du mur à la profondeur z."""
    out = []
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        (x, y), (nx, ny) = g.en(s)
        out.append((x - z * nx, y - z * ny, s))
    return out


def _lire(T, x):
    i, j = 0, len(T) - 1
    while j - i > 1:
        m = (i + j) // 2
        i, j = (m, j) if T[m][0] <= x else (i, m)
    u = (x - T[i][0]) / (T[j][0] - T[i][0])
    return tuple(p + u * (q - p) for p, q in zip(T[i], T[j]))


def _toucher(T, p, q):
    """Où la droite p -> q (x, y) rencontre la face de table T : (x, y, s, fraction)."""
    u = 1.0
    for _i in range(60):
        v = (_lire(T, p[0] + u * (q[0] - p[0]))[1] - p[1]) / (q[1] - p[1])
        if abs(v - u) < 1e-10:
            break
        u = v
    else:
        raise W.Refus(u"cet angle d'embrasure est trop grand pour un mur aussi courbe.")
    return _lire(T, p[0] + v * (q[0] - p[0])) + (v,)


def tour(reg, r):
    """Pièces posées dans et autour de la baie : {"barres": [{role, exterieur, rives, base}], "faces": {avant: côtés (s, y) du bord de la baie sur la
    face du mur}, "notes": [phrases]}. rives : quatre lignes de points (x, y, z du bloc) qui se correspondent, le tour de la section."""
    g, e, t = r["guide"], reg["mur"], reg["retrait"]
    out = {"barres": [], "faces": {}, "notes": []}
    suit = r["suit"] or r["baie_suit"] or g.droit
    dans = loge(reg)
    S = decouper(_net(r["baie"]) if dans else r["baie"])
    if not g.droit:                                  # un côté droit suit le mur : il lui faut des points
        S = [c if not c.droit or abs(c.pts[0][0] - c.pts[1][0]) < 1e-9 else
             C.Cote([tuple(p + (q - p) * i / 24 for p, q in zip(*c.pts)) for i in range(25)], [c.tan[0]] * 25, False, c.src) for c in S]
    x0, _y0, x1, _y1 = C.boite(r["baie"])
    marge = 1.0 + 3 * e
    paires = _paires(S, _net(r["vide"]), r["pose"]) if dans else []

    def bloc(s, y, z):
        (x, v), (nx, ny) = g.en(s)
        return x - z * nx, v - z * ny + t, y
    for avant in (True, False):
        ext = _dit_exterieur(reg, avant)
        a, mat = angle(reg, avant), reg["mat_paroi_ext" if ext else "mat_paroi_int"]
        enc = encadre(reg, avant)
        if enc and dans:                             # il tient lieu d'habillage
            mat = ""
        zd, zf = (t, 0.0) if avant else (t + r.get("ep", W.EP), e)          # ep : profondeur du bâti d'une porte (porte_plan)
        prof, cote = abs(zf - zd) if (zf < zd) == avant else 0.0, u"à l'extérieur" if ext else u"à l'intérieur"
        if suit and prof < FAIBLE:
            if a or mat:
                out["notes"].append(u"Le châssis est au nu du mur %s : pas d'embrasure de ce côté ; régler le retrait." % cote)
            a, mat = 0.0, ""
        if not (a or mat or enc):
            continue
        tan, pose = math.tan(math.radians(a)), reg["au_sol"] or bool(ext and r["bavette"])
        if suit:
            def bord(moins):
                P, Q = [ecarter(S, d, a_plat(reg), moins, pose) for d in (0.0, prof * tan)]
                return Q, [[bloc(s, y, zd) for s, y in L] for L in P], [[bloc(s, y, zf) for s, y in L] for L in Q]
        else:
            T = _table(g, zf, x0 - marge, x1 + marge)
            loin = max(p[1] for p in T if x0 - 0.05 < p[0] < x1 + 0.05) + 0.02 if avant else min(p[1] for p in T if x0 - 0.05 < p[0] < x1 + 0.05) - 0.02
            long_ = max(abs(loin + zd), 0.05)
            loin = -zd + (long_ if avant else -long_)

            def bord(moins):
                P, Q = [ecarter(S, d, a_plat(reg), moins, pose) for d in (0.0, long_ * tan)]
                D, A, B = [], [], []
                for L, N in zip(P, Q):
                    H = []
                    for p, q in zip(L, N):
                        x, y, s, u = _toucher(T, (p[0], -zd), (q[0], loin))
                        H.append((x, y + t, p[1] + u * (q[1] - p[1]), s, u))
                    D.append([(h[3], h[2]) for h in H])
                    A.append([(p[0], t - zd, p[1]) for p in L])
                    B.append([h[:3] for h in H])
                    if mat and min(h[4] for h in H) * long_ < FAIBLE:
                        raise ValueError
                return D, A, B
        try:
            D, A, B = bord(0.0)
            if mat:
                _d, A2, B2 = bord(PAROI)
        except ValueError:
            out["notes"].append(u"Le châssis plan sort du mur %s : ses parois ne peuvent pas être habillées de ce côté." % cote)
            mat = ""
            D, A, B = bord(0.0)
        if tan and se_recoupe(S, D):
            raise W.Refus(_trop_ouverte(S, reg, prof * tan, tan) if prof > FAIBLE else u"l'embrasure se recoupe : réduire l'angle.")
        out["faces"][avant] = D
        garde = [i for i, c in enumerate(S) if not (pose and base(S, c))]
        if mat:
            out["barres"] += [{"role": "paroi", "exterieur": ext, "rives": [A[i], B[i], B2[i], A2[i]]} for i in garde]
        if enc and dans:
            out["barres"] += _loger_barres(reg, r, S, paires, D, B, avant, zd, zf if prof else zd, prof, tan, suit, bloc, None if suit else (x0 - marge, x1 + marge))
        elif enc:
            K = contour(D)
            O = ecarter(K, reg["enc_largeur"], False, 0.0, pose)
            if se_recoupe(K, O):
                raise W.Refus(u"l'encadrement se recoupe dans les creux de la courbe : le faire moins large.")
            z = zf - reg["enc_saillie"] if avant else zf + reg["enc_saillie"]
            for i in garde:
                out["barres"].append({"role": "encadrement", "exterieur": ext,
                                      "rives": [[bloc(s, y, h) for s, y in L] for L, h in ((D[i], zf), (O[i], zf), (O[i], z), (D[i], z))]})
            out.setdefault("dehors", {})[avant] = O
    return out


def _au_long(L, F):
    """Points de la suite de côtés L aux fractions F de sa longueur."""
    P = [(0.0, 0, 0.0)]
    for i, c in enumerate(L):
        for k, (p, q) in enumerate(zip(c.pts, c.pts[1:])):
            P.append((P[-1][0] + math.hypot(q[0] - p[0], q[1] - p[1]), i, k + 1.0))
    out, j = [], 0
    for f in F:
        s = f * P[-1][0]
        while j < len(P) - 2 and P[j + 1][0] < s:
            j += 1
        (a, _i, _u), (b, i, u) = P[j], P[j + 1]
        out.append(_lisse(L[i], u - 1.0 + (s - a) / ((b - a) or 1.0))[0])
    out[0], out[-1] = L[0].pts[0], L[-1].pts[-1]
    return out


def _paires(S, vide, pose):
    """L'encadrement logé, morceau par morceau : [(rangs des côtés de la baie S, points du bord de la fenêtre en face, points à ajouter)] ; lève Refus."""
    M = apparier(S, vide, pose)
    if M is None:
        raise W.Refus(u"cette baie a des creux ou des arrondis trop serrés pour un encadrement aussi large.")
    out = []
    for rangs, dedans in M:
        P = [p for j, i in enumerate(rangs) for p in S[i].pts[1 if j else 0:]]
        n = 24 if len(P) == 2 and not all(c.droit for c in dedans) or len(P) == 2 and len(dedans) > 1 else 1
        F = [0.0]
        for p, q in zip(P, P[1:]):
            F.append(F[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
        F = [f / F[-1] for f in F] if n == 1 else [i / n for i in range(n + 1)]
        out.append((rangs, _au_long(dedans, F), n))
    return out


def _loger_barres(reg, r, S, paires, D, B, avant, zd, zf, prof, tan, suit, bloc, T):
    """Encadrement logé dans la baie, d'un côté du mur : du châssis, qu'il entoure, jusqu'à son débord. D : bord de la baie au nu du mur (s, y),
    B : le même dans le bloc."""
    g, t, sens = r["guide"], reg["retrait"], -1 if avant else 1
    ext, plan = _dit_exterieur(reg, avant), not r["suit"] and not g.droit
    fond = zd if not avant and encadre(reg, True) else t + W.EP if avant else t        # l'un des deux encadrements entoure le châssis
    z = zf + sens * reg["enc_saillie"]
    pose = r["pose"]
    dedans = [p for _r, p, _n in paires]
    large = ecarter(contour(dedans), prof * tan, a_plat(reg), 0.0, pose) if suit and tan else dedans
    if not suit:
        table = _table(g, zf, *T)
        nez = _table(g, z, *T)
        loin = max(prof, 0.05)
        evase = ecarter(contour(dedans), loin * tan, a_plat(reg), 0.0, pose) if tan else dedans

    def chassis(p, h):                               # point du contour p à la profondeur h du châssis
        if not plan:
            return bloc(p[0], p[1], h)
        return (g.au_plan(p[0], -h) if suit else p[0]), t - h, p[1]

    def face(p, q):                                  # arrivée au nu du mur de la paroi intérieure qui part de p vers q
        x, y, _s, u = _toucher(table, (p[0], -zd), (q[0], -zd - sens * loin))
        return x, y + t, p[1] + u * (q[1] - p[1])

    def devant(m):                                   # le même point, avancé du débord dans l'axe de la fenêtre
        return m[0], _lire(nez, m[0])[1] + t, m[2]

    def suite(L, rangs, n):
        P = [p for j, i in enumerate(rangs) for p in L[i][1 if j else 0:]]
        return P if n == 1 else [tuple(a + (b - a) * i / n for a, b in zip(*P)) for i in range(n + 1)]
    out = []
    for k, (rangs, I, n) in enumerate(paires):
        if pose and all(base(S, S[i]) for i in rangs):
            continue
        O = suite([c.pts for c in S], rangs, n)
        lignes = [[chassis(p, fond) for p in I], [chassis(p, fond) for p in O]]
        if suit:
            bouts = [[bloc(p[0], p[1], z) for p in suite(D, rangs, n)], [bloc(p[0], p[1], z) for p in large[k]]]
            mi = [[bloc(p[0], p[1], zf) for p in L] for L in (suite(D, rangs, n), large[k])]
        else:
            mi = [suite(B, rangs, n), [face(p, q) for p, q in zip(I, evase[k])]]
            bouts = [[devant(m) for m in L] for L in mi]
        if plan and min(-sens * (p[1] - t + zd) for L in (mi if tan else bouts) for p in L) < 0.002:
            raise W.Refus(u"le mur courbe s'écarte trop du châssis plan pour un encadrement dans la baie %s : %s le retrait, ou choisir « Suit le mur »." % (
                u"à l'extérieur" if ext else u"à l'intérieur", u"augmenter" if avant else u"réduire"))
        coupes = [lignes[::-1]] + ([[[chassis(p, zd) for p in L] for L in (O, I)], mi] if tan and prof else []) + [bouts]
        for u, v in zip(coupes, coupes[1:]):         # (dehors, dedans) d'une profondeur à la suivante
            if max(math.sqrt(sum((x - y) ** 2 for x, y in zip(p, q))) for a, b in zip(u, v) for p, q in zip(a, b)) > 1e-6:
                out.append({"role": "encadrement", "exterieur": ext, "rives": [u[1], u[0], v[0], v[1]]})
    return out


def spline(rives):
    """Rives d'un même côté -> (noeuds, [points de contrôle de chaque rive]) : une seule suite de noeuds pour toutes, donc des faces réglées
    justes entre elles. noeuds None : des segments."""
    n = len(rives[0])
    if n == 2:
        return None, rives
    P = [tuple(x for L in rives for x in L[i]) for i in range(n)]
    if all(_regulier(L) for L in rives):
        return None, [[L[0], L[-1]] for L in rives]
    T = tangentes(P)
    Q, N, _e = C.courbe(P, T[0], T[-1])
    d = len(rives[0][0])
    return N, [[q[d * i:d * i + d] for q in Q] for i in range(len(rives))]


def _regulier(L):
    n = len(L) - 1
    return all(abs(p - a - (b - a) * i / n) < 1e-6 for i, q in enumerate(L) for p, a, b in zip(q, L[0], L[-1]))


# ----------------------------------------------------------------------------
# Débit des bois : un cadre en morceaux, coupés d'onglet
# ----------------------------------------------------------------------------
def _placer(b, p):
    """(écart, rang du côté, paramètre) du point du contour b le plus proche de p."""
    mieux = None
    for i, c in enumerate(b):
        for k in range(len(c.pts) - 1):
            (ax, ay), (bx, by) = c.pts[k], c.pts[k + 1]
            ux, uy = bx - ax, by - ay
            l = ux * ux + uy * uy
            t = min(max(((p[0] - ax) * ux + (p[1] - ay) * uy) / l, 0.0), 1.0) if l > 0 else 0.0
            e = math.hypot(p[0] - ax - t * ux, p[1] - ay - t * uy)
            if mieux is None or e < mieux[0] - 1e-9:
                mieux = (e, i, k + t)
    return mieux


def _suite(b, a, z):
    """Morceaux de b entre deux places (rang, paramètre), dans son sens."""
    (i, u), (j, v) = a, z
    fin = lambda c: float(len(c.pts) - 1)
    if i == j and v > u + 1e-9:
        L = [(b[i], u, v)]
    else:
        L, k = [(b[i], u, fin(b[i]))], (i + 1) % len(b)
        while k != j:
            L.append((b[k], 0.0, fin(b[k])))
            k = (k + 1) % len(b)
        L.append((b[j], 0.0, v))
    return [C._morceau(c, p, q) for c, p, q in L if q - p > 1e-6 and math.hypot(*[x - y for x, y in zip(C._en(c, p)[0], C._en(c, q)[0])]) > 1e-6]


def debiter(dehors, dedans):
    """Un cadre (contour, vide) en morceaux : [(contour du morceau, ligne de sa longueur)], ou None s'il ne se débite pas proprement."""
    b = decouper(dehors)
    M = apparier(b, dedans)
    return M and [(_morceau_de_cadre([b[i] for i in rangs], S), [p for j, i in enumerate(rangs) for p in b[i].pts[1 if j else 0:]]) for rangs, S in M]


def _morceau_de_cadre(cotes, S):
    loin = lambda p, q: math.hypot(p[0] - q[0], p[1] - q[1])
    q, r = S[0].pts[0], S[-1].pts[-1]
    return cotes + ([C.segment(cotes[-1].pts[-1], r)] if loin(cotes[-1].pts[-1], r) > 1e-6 else []) + [c.inverse() for c in reversed(S)] + \
        ([C.segment(q, cotes[0].pts[0])] if loin(cotes[0].pts[0], q) > 1e-6 else [])


def apparier(b, dedans, pose=False):
    """Les côtés du contour b et ce qui leur fait face sur le vide qu'il entoure : [(rangs des côtés, morceaux du vide)], ou None.
    pose : le vide touche le bas de b, sans rien entre eux."""
    n = len(b)
    pointe = [abs(C._tourne(b[i - 1].tan[-1], b[i].tan[0])) > 3.0 for i in range(n)]       # au début du côté i
    coins = [(k, C.pointes([a, c])[0][0]) for k, (a, c) in enumerate(zip(dedans[-1:] + dedans[:-1], dedans)) if abs(C._tourne(a.tan[-1], c.tan[0])) > 3.0]
    P, place = [i for i in range(n) if pointe[i]], {}
    d = lambda i, c: math.hypot(b[i].pts[0][0] - c[1][0], b[i].pts[0][1] - c[1][1])
    if P and len(P) == len(coins):
        r = min(range(len(P)), key=lambda r: sum(d(i, coins[(k + r) % len(P)]) for k, i in enumerate(P)))
        for k, i in enumerate(P):
            place[i] = (coins[(k + r) % len(P)][0], 0.0)
    else:                                            # une pointe arrondie ou perdue : au plus près, chacune son coin
        for e, i, k in sorted((d(i, c), i, k) for i in P for k, c in coins and [(c[0], c) for c in coins]):
            if i not in place and (k, 0.0) not in place.values() and e < 2.5 * _placer(dedans, b[i].pts[0])[0]:
                place[i] = (k, 0.0)
    for i in range(n):
        if i not in place:
            _e, j, u = _placer(dedans, b[i].pts[0])
            if u > len(dedans[j].pts) - 1 - 1e-6:
                j, u = (j + 1) % len(dedans), 0.0
            place[i] = (j, u)
    ou = lambda i: C._en(dedans[place[i][0]], place[i][1])[0]
    loin = lambda p, q: math.hypot(p[0] - q[0], p[1] - q[1])
    debuts = [i for i in range(n) if pointe[i] or n < 3]           # les coins d'abord ; une autre coupe seulement si elle laisse deux vrais morceaux
    for i in range(n):
        if i not in debuts and all(loin(ou(i), ou(j)) > 0.02 and loin(b[i].pts[0], b[j].pts[0]) > 0.02 for j in debuts):
            debuts.append(i)
    debuts.sort()
    out, total = [], 0.0
    for k, i in enumerate(debuts):
        fin = debuts[(k + 1) % len(debuts)]
        rangs = [(i + q) % n for q in range((fin - i) % n or n)]
        S = _suite(dedans, place[i], place[fin])
        if len(debuts) == 1 or not S or sum(len(c.pts) for c in S) > sum(len(c.pts) for c in dedans):
            return None
        a = C.aire(_morceau_de_cadre([b[j] for j in rangs], S))
        if a <= 1e-7 and not (pose and all(base(b, b[j]) for j in rangs)):
            return None
        total += a
        out.append((rangs, S))
    return out if abs(total - (C.aire(b) - C.aire(dedans))) < 1e-4 else None
