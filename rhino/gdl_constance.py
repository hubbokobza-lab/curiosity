# -*- coding: utf-8 -*-
"""Garder les plantes en place quand leur contour change. Python pur, sans Rhino.

Le semis de départ est tiré une fois, dans le contour de la pose. Quand le contour change, on garde les sujets encore dedans, à leur
rayon du bord, et on complète les vides. Le résultat ne dépend que du contour de départ et du contour actuel, jamais des étapes entre
les deux : annuler rend exactement la plantation d'avant.

  raccorder : le contour a-t-il été déplacé ou tourné en bloc ? La plantation part avec lui, sans nouveau tirage.
  suite     : sujets gardés, sujets perdus, sujets ajoutés.
  completer : les ajouts. Leurs places viennent d'un réseau fixe de points désordonnés, attaché au contour de départ : tirer un peu
              plus loin le même sommet ne redistribue pas non plus les ajouts.

Un repère est [x, y, z, angle en degrés] : rotation autour de la verticale, puis déplacement. Tout est en mètres."""
from __future__ import division, print_function, absolute_import
import math

NUL = [0.0, 0.0, 0.0, 0.0]


# ----------------------------------------------------------------------------
# Repères
# ----------------------------------------------------------------------------
def placer(f, p):
    """Point du repère f -> monde."""
    c, s = _cs(f[3])
    return (f[0] + c * p[0] - s * p[1], f[1] + s * p[0] + c * p[1], f[2] + (p[2] if len(p) > 2 else 0.0))


def ramener(f, p):
    """Point du monde -> repère f."""
    c, s = _cs(f[3])
    x, y = p[0] - f[0], p[1] - f[1]
    return (c * x + s * y, -s * x + c * y, (p[2] if len(p) > 2 else 0.0) - f[2])


def vers(f, pts):
    """Points du repère f -> monde."""
    return [placer(f, p) for p in pts]


def dans(f, pts):
    """Points du monde -> repère f, arrondis au millième de millimètre."""
    return [[round(c, 6) for c in ramener(f, p)] for p in pts]


def _cs(deg):
    if not deg:
        return 1.0, 0.0
    a = math.radians(deg)
    return math.cos(a), math.sin(a)


def pareil(a, b, tol=2e-4):
    """Deux listes de nombres imbriquées sont-elles égales à tol près ?"""
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(pareil(a[c], b[c], tol) for c in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(pareil(p, q, tol) for p, q in zip(a, b))
    try:
        return abs(a - b) <= tol
    except TypeError:
        return a == b


def composer(m, f):
    """Repère f déplacé par m."""
    p = placer(m, f)
    return [p[0], p[1], p[2], (f[3] + m[3] + 180.0) % 360.0 - 180.0]


def raccorder(ref, cur, f0, tol=1e-3):
    """Repère du contour actuel. ref : points du contour de départ, dans son repère ; cur : ceux du contour actuel, dans le monde ;
    f0 : repère d'avant. Rend (repère, tout) ; tout : chaque point est retrouvé, le contour a seulement bougé en bloc.
    Un nouveau repère n'est pris que si plus de la moitié des points le suivent, et plus qu'avec f0 : un sommet ou un côté tiré,
    une mise à l'échelle ne déplacent pas le repère."""
    n, m = len(ref), len(cur)
    if not n or not m:
        return list(f0), False

    def score(f):
        def suivis(decal):
            k = 0
            for i in range(max(0, -decal), min(n, m - decal)):
                q, p = placer(f, ref[i]), cur[i + decal]
                if abs(q[0] - p[0]) < tol and abs(q[1] - p[1]) < tol and abs(q[2] - p[2]) < tol:
                    k += 1
            return k
        return suivis(0) if n == m else min(min(n, m), suivis(0) + suivis(m - n))   # un sommet ajouté ou retiré : par les deux bouts

    s0 = score(f0)
    if s0 >= max(n, m):
        return list(f0), n == m
    votes = {}

    def voter(a, p, q):
        c, s = _cs(a)
        t = (q[0] - c * p[0] + s * p[1], q[1] - s * p[0] - c * p[1], q[2] - p[2], a)
        cle = (round(t[0], 2), round(t[1], 2), round(t[2], 2), round(a, 1))
        v = votes.setdefault(cle, [0, t])
        v[0] += 1
    for decal in ((0,) if n == m else (0, m - n)):
        for i in range(n):
            if not 0 <= i + decal < m:
                continue
            voter(f0[3], ref[i], cur[i + decal])
            # rotation : le point le plus loin de celui-ci sert de second appui
            j = max(range(n), key=lambda j_: (ref[j_][0] - ref[i][0]) ** 2 + (ref[j_][1] - ref[i][1]) ** 2) if n <= 200 else (i + n // 2) % n
            if not 0 <= j + decal < m:
                continue
            ux, uy = ref[j][0] - ref[i][0], ref[j][1] - ref[i][1]
            vx, vy = cur[j + decal][0] - cur[i + decal][0], cur[j + decal][1] - cur[i + decal][1]
            lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
            if lu > 1e-6 and abs(lu - lv) < tol:
                voter(math.degrees(math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)), ref[i], cur[i + decal])
    best = (s0, list(f0))
    for _v, t in sorted(votes.values(), key=lambda v: -v[0])[:8]:
        s = score(t)
        if s > best[0] and 2 * s > max(n, m):
            best = (s, list(t))
    return best[1], n == m and best[0] >= n


# ----------------------------------------------------------------------------
# Compléter les vides
# ----------------------------------------------------------------------------
def hasard(*entiers):
    """Nombre entre 0 et 1, toujours le même pour les mêmes entiers."""
    x = 2166136261
    for i in entiers:
        i = int(i) & 0xffffffff
        for _k in range(2):
            x = ((x ^ (i & 0xffff)) * 16777619) & 0xffffffff
            i >>= 16
    x ^= x >> 15
    x = (x * 2246822519) & 0xffffffff
    x ^= x >> 13
    x = (x * 3266489917) & 0xffffffff
    return (x ^ (x >> 16)) / 4294967296.0


def _pied(zone, x, y):
    """Vecteur unitaire du bord le plus proche vers (x, y), et ce point du bord."""
    best = None
    segs = zone.segs if zone.nseg <= 24 else zone._proches(int((x - zone.x0) // zone.pas), int((y - zone.y0) // zone.pas))
    for (x1, y1, _x2, _y2, dx, dy, L) in segs:
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L)) if L > 1e-18 else 0.0
        px, py = x1 + t * dx, y1 + t * dy
        d = (x - px) ** 2 + (y - py) ** 2
        if best is None or d < best[0]:
            best = (d, px, py)
    d = math.sqrt(best[0]) if best else 0.0
    return (best[1], best[2], (x - best[1]) / d, (y - best[2]) / d) if d > 1e-9 else None


def _angles(zone, besoin):
    """Dans chaque angle du contour, le point à « besoin » des deux côtés."""
    for contour in zone.bords:
        nc = len(contour)
        for i in range(nc):
            o, q, w = contour[i - 1], contour[i], contour[(i + 1) % nc]
            l1, l2 = math.hypot(q[0] - o[0], q[1] - o[1]), math.hypot(w[0] - q[0], w[1] - q[1])
            if l1 < 1e-9 or l2 < 1e-9:
                continue
            ux, uy, vx, vy = (q[0] - o[0]) / l1, (q[1] - o[1]) / l1, (w[0] - q[0]) / l2, (w[1] - q[1]) / l2
            if abs(ux * vy - uy * vx) < 0.34 or 1.0 + ux * vx + uy * vy < 0.05:
                continue
            r = besoin / (1.0 + ux * vx + uy * vy)
            for sens in (1.0, -1.0):
                yield q[0] + sens * r * (-uy - vy), q[1] + sens * r * (ux + vx)


def completer(zone, presents, quotas, besoins, case, durs, graine, cale=None, bordure=(), accepter=None, maximum=20000):
    """Sujets à ajouter dans les vides de l'emprise : [(x, y, type, distance au bord, numéro)].
    zone : gdl_vegetation_pose.Zone ; presents : [(x, y, type)] déjà en place ; quotas {type: nombre à ajouter} ; besoins {type:
    distance à tenir du bord} ; case : écart moyen du semis ; durs(t1, t2) : écart minimal entre deux types ; bordure : types qui
    garnissent le bord d'abord ; accepter(x, y) : refus d'une place (relief, densité)."""
    cale = cale or NUL
    pas = 0.42 * case
    types = [t for t in sorted(quotas, key=lambda t: -besoins.get(t, 0.0)) if quotas[t] > 0 and t in besoins]
    if not types or case <= 0:
        return []
    g = max([case] + [durs(a, b) for a in besoins for b in besoins])
    grille, out = {}, []

    def ranger(x, y, t):
        grille.setdefault((int(math.floor(x / g)), int(math.floor(y / g))), []).append((x, y, t))

    for p in presents:
        ranger(*p)

    def libre(x, y, t, souple):
        gx, gy = int(math.floor(x / g)), int(math.floor(y / g))
        for ix in (gx - 1, gx, gx + 1):
            for iy in (gy - 1, gy, gy + 1):
                for (qx, qy, tq) in grille.get((ix, iy), ()):
                    e = max(souple, durs(t, tq))
                    if (qx - x) ** 2 + (qy - y) ** 2 < e * e * (1 - 1e-9):
                        return False
        return True

    # le réseau : une place par maille, désordonnée, dans le repère du contour de départ
    coins = [ramener(cale, (x, y)) for x in (zone.x0, zone.x1) for y in (zone.y0, zone.y1)]
    i0, i1 = int(math.floor(min(c[0] for c in coins) / pas)), int(math.floor(max(c[0] for c in coins) / pas))
    j0, j1 = int(math.floor(min(c[1] for c in coins) / pas)), int(math.floor(max(c[1] for c in coins) / pas))
    if (i1 - i0 + 1) * (j1 - j0 + 1) > 2000000:      # contour immense et très étiré : réseau plus lâche
        pas *= math.sqrt((i1 - i0 + 1) * (j1 - j0 + 1) / 2000000.0)
        i0, i1 = int(math.floor(min(c[0] for c in coins) / pas)), int(math.floor(max(c[0] for c in coins) / pas))
        j0, j1 = int(math.floor(min(c[1] for c in coins) / pas)), int(math.floor(max(c[1] for c in coins) / pas))
    serre = min(0.45 * case, 0.95 * g)
    reseau = []
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            x, y, _z = placer(cale, ((i + hasard(graine, i, j, 1)) * pas, (j + hasard(graine, i, j, 2)) * pas))
            if zone.x0 <= x <= zone.x1 and zone.y0 <= y <= zone.y1 and libre(x, y, types[-1], serre):
                reseau.append((hasard(graine, i, j, 3), x, y, i, j))
    reseau.sort()

    def ajouter(x, y, t, num):
        b = zone.libre(x, y, max(0.0, besoins[t] - 1e-7))
        if b is None or (accepter is not None and not accepter(x, y)):
            return False
        out.append((x, y, t, b, num))
        ranger(x, y, t)
        return True

    for t in types:
        reste = min(quotas[t], maximum - len(presents) - len(out))
        if t in bordure and besoins[t] > 0:
            # le rang du bord : les angles, puis les places voisines du bord ramenées à leur rayon de lui
            ecart = max(durs(t, t), min(case, 1.25 * besoins[t]))
            rang = [(x, y, (7, int(round(x * 1000)), int(round(y * 1000)))) for x, y in _angles(zone, besoins[t])]
            for _p, x, y, i, j in reseau:
                if zone.libre(x, y, besoins[t] + 1.5 * pas) is None and zone.signee(x, y) > -pas:
                    q = _pied(zone, x, y)
                    if q is not None:
                        s = 1.0 if zone.dedans(x, y) else -1.0
                        rang.append((q[0] + s * q[2] * besoins[t], q[1] + s * q[3] * besoins[t], (i, j)))
            permis = reste + int(math.ceil(0.2 * reste)) if reste else 0
            for f in (1.0, 0.8, 0.64, 0.5):
                for x, y, num in rang:
                    if permis <= 0:
                        break
                    if libre(x, y, t, f * ecart) and ajouter(x, y, t, num):
                        reste -= 1
                        permis -= 1
        for f in (0.92, 0.8, 0.7, 0.6, 0.5):
            for _p, x, y, i, j in reseau:
                if reste <= 0:
                    break
                if libre(x, y, t, f * case) and ajouter(x, y, t, (i, j)):
                    reste -= 1
    return out


def suite(zone, zone_depart, depart, besoins, durs, graine, cale=None, bordure=(), accepter=None, maximum=20000, densite=0.0):
    """Le semis de départ reporté dans le contour actuel. depart : [(x, y, type)] dans le contour de départ.
    densite, maximum : ceux du semis de départ ; un semis arrêté par son maximum (une grappe de 7 suspensions) le garde.
    Rend (gardés {indice: (x, y, distance au bord)}, ajoutés (voir completer))."""
    gardes, presents, compte = {}, [], {}
    for i, (x, y, t) in enumerate(depart):
        compte[t] = compte.get(t, 0) + 1
        X, Y, _z = placer(cale, (x, y)) if cale else (x, y, 0.0)
        b = zone.libre(X, Y, max(0.0, besoins[t] - 1e-6)) if t in besoins else None
        if b is not None and (accepter is None or accepter(X, Y)):
            gardes[i] = (X, Y, b)
            presents.append((X, Y, t))
    A, A0 = zone.aire(), zone_depart.aire()
    if A <= 0 or A0 <= 0 or not depart:
        return gardes, []
    # même densité que le semis de départ, telle qu'elle a été obtenue
    la = {}
    for _x, _y, t in presents:
        la[t] = la.get(t, 0) + 1
    rapport = min(maximum, densite * A) / min(maximum, densite * A0) if densite > 0 else A / A0
    quotas = dict((t, int(round(compte[t] * rapport)) - la.get(t, 0)) for t in compte)
    return gardes, completer(zone, presents, quotas, besoins, math.sqrt(A0 / len(depart)), durs, graine, cale, bordure, accepter, maximum)
