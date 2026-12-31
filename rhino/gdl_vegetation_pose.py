# -*- coding: utf-8 -*-
"""Végétation : où planter, en Python pur.

L'alignement le long d'une courbe (le_long), le semis dans une emprise (semer, massif) et la pose
sur un relief (surface relevée en grille d'altitudes, sur_grille).

Le semis est régulier sans être tramé : chaque sujet est le meilleur de quelques candidats tirés au
hasard, celui qui est le plus loin des sujets déjà posés. Le massif est donc garni partout, bord
compris, au lieu de laisser des plages nues là où le hasard n'a rien tiré. Chaque sujet reste à son
rayon du bord au moins : rien ne dépasse de l'emprise.

Tout est en mètres. Une position : (x, y, z, u, v, type, bord), u et v entre 0 et 1 pour la
modulation (u : le long de la courbe ; u, v : place dans le rectangle englobant du massif) ; type :
indice dans le mélange, bord : distance au bord de l'emprise (None hors d'un massif).
"""
from __future__ import division, print_function, absolute_import
import math
import random
import gdl_constance as C
import gdl_emprise as E

MAXIMUM = 20000

def longueur(pts):
    return sum(math.sqrt(sum((b[k] - a[k]) ** 2 for k in range(3))) for a, b in zip(pts, pts[1:]))


def _point_a(pts, cumul, s):
    for i in range(len(pts) - 1):
        if s <= cumul[i + 1] or i == len(pts) - 2:
            l = cumul[i + 1] - cumul[i]
            t = (s - cumul[i]) / l if l > 1e-12 else 0.0
            a, b = pts[i], pts[i + 1]
            return tuple(a[k] + (b[k] - a[k]) * t for k in range(3))


def le_long(pts, entraxe, facteur=None):
    """Sujets le long d'une ligne brisée, tous les « entraxe » mètres (extrémités comprises, écart
    ajusté pour tomber juste). facteur(u, point) -> densité relative (modulation) : l'écart local vaut
    entraxe / facteur ; sans facteur, écarts égaux.
    Rend [(x, y, z, u, v, type, bord)], type et bord à None : ils ne servent qu'aux massifs."""
    cumul = [0.0]
    for a, b in zip(pts, pts[1:]):
        cumul.append(cumul[-1] + math.sqrt(sum((b[k] - a[k]) ** 2 for k in range(3))))
    L = cumul[-1]
    if L < 1e-9 or entraxe <= 0:
        return [tuple(pts[0]) + (0.0, 0.0, None, None)]
    out = []
    if facteur is None:
        n = max(1, int(round(L / entraxe)))
        for i in range(n + 1):
            p = _point_a(pts, cumul, L * i / n)
            out.append((p[0], p[1], p[2], i / float(n), 0.0, None, None))
        return out
    s = 0.0
    while s <= L + 1e-9 and len(out) < 20000:
        p = _point_a(pts, cumul, min(s, L))
        out.append((p[0], p[1], p[2], s / L, 0.0, None, None))
        s += entraxe / max(0.1, facteur(s / L, p))
    return out


class Zone(object):
    """Emprise vue de dessus : un ou plusieurs contours fermés (le bord, puis les trous ; un point est
    dedans s'il est dans un nombre impair de contours). Les contours de plusieurs centaines de
    sommets sont interrogés par cases, pour ne pas reparcourir tout le contour à chaque tirage."""

    def __init__(self, bords):
        self.bords = [[(p[0], p[1]) for p in b] for b in bords if len(b) >= 3]
        xs = [p[0] for b in self.bords for p in b] or [0.0]
        ys = [p[1] for b in self.bords for p in b] or [0.0]
        self.x0, self.y0, self.x1, self.y1 = min(xs), min(ys), max(xs), max(ys)
        self.lx, self.ly = max(1e-9, self.x1 - self.x0), max(1e-9, self.y1 - self.y0)
        self.nseg = sum(len(b) for b in self.bords)
        self.segs = []
        for b in self.bords:
            for (x1, y1), (x2, y2) in zip(b, b[1:] + b[:1]):
                self.segs.append((x1, y1, x2, y2, x2 - x1, y2 - y1, (x2 - x1) ** 2 + (y2 - y1) ** 2))
        self.pas = max(self.lx, self.ly) / 96.0
        self.demi = self.pas * 0.7072
        self.loin = 0.0          # au-delà de cette distance au bord, une valeur approchée suffit
        self.cases = {}
        self.voisins = {}        # case -> côtés parmi lesquels se trouve le plus proche, pour tout point de la case
        self.rangs = {}          # rang de cases -> côtés qui le traversent (parité)

    def _proches(self, i, j):
        cx, cy = self.x0 + (i + 0.5) * self.pas, self.y0 + (j + 0.5) * self.pas
        ds = []
        for (x1, y1, x2, y2, dx, dy, L) in self.segs:
            t = max(0.0, min(1.0, ((cx - x1) * dx + (cy - y1) * dy) / L)) if L > 1e-18 else 0.0
            ds.append(math.hypot(cx - x1 - t * dx, cy - y1 - t * dy))
        m = min(ds) + 2.001 * self.demi
        return [s for s, d in zip(self.segs, ds) if d <= m]

    def signee(self, x, y):
        """Distance au bord, positive dans l'emprise et négative dehors. Au-delà de 24 côtés, seuls ceux du voisinage sont lus :
        même résultat qu'un parcours complet."""
        c = False
        best = float("inf")
        proches = rang = self.segs
        if self.nseg > 24:
            i, j = int((x - self.x0) // self.pas), int((y - self.y0) // self.pas)
            proches = self.voisins.get((i, j))
            if proches is None:
                proches = self.voisins[(i, j)] = self._proches(i, j)
            rang = self.rangs.get(j)
            if rang is None:
                b, h = self.y0 + (j - 0.001) * self.pas, self.y0 + (j + 1.001) * self.pas
                rang = self.rangs[j] = [s for s in self.segs if min(s[1], s[3]) <= h and max(s[1], s[3]) >= b]
        for (x1, y1, x2, y2, dx, dy, L) in rang:
            if (y1 > y) != (y2 > y) and x < dx * (y - y1) / dy + x1:
                c = not c
        for (x1, y1, x2, y2, dx, dy, L) in proches:
            px, py = x - x1, y - y1
            if L > 1e-18:
                t = (px * dx + py * dy) / L
                if t > 0.0:
                    if t > 1.0:
                        t = 1.0
                    px -= t * dx
                    py -= t * dy
            d = px * px + py * py
            if d < best:
                best = d
        best = math.sqrt(best) if self.segs else 0.0
        return best if c else -best

    def dedans(self, x, y):
        return self.signee(x, y) > 0

    def bord(self, x, y):
        return abs(self.signee(x, y))

    def aire(self):
        a = 0.0
        for i, b in enumerate(self.bords):
            n = len([1 for j, o in enumerate(self.bords) if j != i and E.dedans(o, b[0][0], b[0][1])])
            a += -E.aire(b) if n % 2 else E.aire(b)
        return max(0.0, a)

    def libre(self, x, y, besoin=0.0):
        """Distance au bord si (x, y) est dans l'emprise, à « besoin » du bord au moins ; sinon None.
        Loin du bord (au-delà de self.loin), la distance rendue est un minorant."""
        if self.nseg > 24:
            c = (int((x - self.x0) // self.pas), int((y - self.y0) // self.pas))
            d = self.cases.get(c)
            if d is None:
                cx, cy = self.x0 + (c[0] + 0.5) * self.pas, self.y0 + (c[1] + 0.5) * self.pas
                d = self.signee(cx, cy)
                self.cases[c] = d
            if d <= -self.demi:
                return None                      # case entièrement dehors
            if d - self.demi >= max(besoin, self.loin):
                return d - self.demi             # case entièrement dedans, loin du bord
        d = self.signee(x, y)
        return d if d > 0 and d >= besoin else None


SERRE = (1.0, 0.6, 0.35)   # emprise trop étroite pour le rayon : on l'essaie réduit, et les sujets le seront


def nombres(cible, parts, rayons):
    """{type: sujets} : la cible partagée selon les parts ; l'arrondi va aux plus grandes, à égalité aux plus larges."""
    ordre = sorted([t for t in range(len(parts)) if parts[t] > 0], key=lambda t: (-parts[t], -rayons[t]))
    total = sum(parts[t] for t in ordre)
    out = dict((t, int(cible * parts[t] / total)) for t in ordre)
    for t in ordre[:cible - sum(out.values())]:
        out[t] += 1
    return out


def semer(bords, densite, dmin, graine=1, facteur=None, marge=0.0, z_de=None, z=0.0, rayons=None, parts=None):
    """Semis dans une emprise (contours fermés : le bord, puis les trous), « densite » sujets par m².
    dmin : distance minimale entre deux sujets. marge : retrait depuis le bord.
    rayons : rayon de chaque type du mélange (m) ; un sujet reste à son rayon du bord au moins. Si
    l'emprise est trop étroite pour un rayon, il est réduit (SERRE) : à qui pose de réduire le sujet.
    parts : proportions du mélange. facteur(u, v, point) -> densité relative (modulation).
    z_de(x, y) -> altitude, ou None pour refuser le point ; sinon z.
    Rend [(x, y, z, u, v, type, distance au bord)]."""
    zone = Zone(bords)
    rayons = [max(0.0, r or 0.0) for r in (rayons or [0.0])]
    parts = [max(0.0, p) for p in (parts or [1.0] * len(rayons))][:len(rayons)]
    parts += [0.0] * (len(rayons) - len(parts))
    total = sum(parts)
    A = zone.aire()
    if A <= 0 or total <= 0:
        return []
    zone.loin = 3.0 * max(rayons)
    rnd = random.Random(graine)
    densite = E.borner("densite", densite)
    dmin = max(0.0, dmin or 0.0)
    marge = max(0.0, marge or 0.0)
    x0, y0, lx, ly = zone.x0, zone.y0, zone.lx, zone.ly

    def alt(x, y):
        return z if z_de is None else z_de(x, y)

    def relatif(x, y):
        a = alt(x, y)
        return max(0.0, facteur((x - x0) / lx, (y - y0) / ly, (x, y, z if a is None else a)))

    # densité modulée : moyenne et maximum relevés sur une grille de l'emprise ; le semis vise la
    # moyenne et accepte un tirage en proportion de la densité locale
    fmoy = fmax = 1.0
    if facteur is not None:
        vus = []
        for gx in range(16):
            for gy in range(16):
                x, y = x0 + (gx + 0.5) * lx / 16.0, y0 + (gy + 0.5) * ly / 16.0
                if zone.dedans(x, y):
                    vus.append(relatif(x, y))
        if vus:
            fmoy, fmax = sum(vus) / len(vus), max(vus)
    if fmax <= 0:
        return []
    cible = min(MAXIMUM, int(round(densite * fmoy * A)))
    if cible <= 0:
        return []
    case = max(math.sqrt(A / cible), dmin, 1e-6)
    grille = {}

    def proche(x, y):
        """Carré de la distance au sujet le plus proche, plafonné à deux cases."""
        gx, gy = int(math.floor(x / case)), int(math.floor(y / case))
        best = 4.0 * case * case
        for n in (1, 2):
            for ix in range(gx - n, gx + n + 1):
                for iy in range(gy - n, gy + n + 1):
                    if n == 2 and abs(ix - gx) < 2 and abs(iy - gy) < 2:
                        continue
                    for (qx, qy) in grille.get((ix, iy), ()):
                        d = (qx - x) * (qx - x) + (qy - y) * (qy - y)
                        if d < best:
                            best = d
            if best < case * case:
                break
        return best

    candidats = 6 if cible <= 3000 else (3 if cible <= 10000 else 2)
    # une passe par type, du plus grand rayon au plus petit, chacun pour sa part
    ordre = sorted([t for t in range(len(rayons)) if parts[t] > 0], key=lambda t: -rayons[t])
    voulus = nombres(cible, [parts[t] if t in ordre else 0.0 for t in range(len(rayons))], rayons)
    out = []

    def ajouter(x, y, a, t, b):
        out.append((x, y, a, (x - x0) / lx, (y - y0) / ly, t, b))
        grille.setdefault((int(math.floor(x / case)), int(math.floor(y / case))), []).append((x, y))

    besoins = {}
    for t in ordre:
        for coef in SERRE:
            b = max(marge, rayons[t] * coef)
            for _e in range(1500):
                if zone.libre(rnd.uniform(zone.x0, zone.x1), rnd.uniform(zone.y0, zone.y1), b) is not None:
                    besoins[t] = b
                    break
            if t in besoins:
                break
    ordre = [t for t in ordre if t in besoins]     # sans place même réduit : type écarté
    # la bordure d'abord : un rang le long du bord (et des trous), chaque sujet à son rayon du bord,
    # serrés. Sans lui le bord reste en dents de scie, des sujets ronds tenus à leur
    # rayon du bord ne le touchant que par hasard. Les types sans rayon (arbres) n'y vont pas.
    bordure = [t for t in ordre if rayons[t] > 0]
    faits = dict((t, 0) for t in ordre)
    if bordure:
        # écart du rang : celui du semis, resserré pour que les sujets se touchent le long du bord,
        # desserré si le rang prendrait plus de 60 % des sujets
        ecart = max(dmin, min(case, 1.25 * min(besoins[t] for t in bordure)), 1e-6)
        tour = sum(E.aire(c) and sum(math.hypot(q[0] - o[0], q[1] - o[1]) for q, o in zip(c, c[1:] + c[:1]))
                   for c in zone.bords)
        budget = 0.6 * sum(voulus[t] for t in bordure)
        if budget < 1:
            tour = 0.0
        elif tour / ecart > budget:
            ecart = tour / budget
        proche2 = max(dmin, 0.6 * ecart) ** 2

        def au_bord(x, y, t):
            """Pose un sujet du rang en (x, y) s'il est dans l'emprise, à son rayon du bord."""
            if len(out) >= MAXIMUM or faits[t] >= voulus[t] or not zone.dedans(x, y):
                return False
            b = zone.bord(x, y)
            if b < besoins[t] - 1e-7 or proche(x, y) < proche2:
                return False
            if facteur is not None and rnd.random() > relatif(x, y) / fmax:
                return False
            a = alt(x, y)
            if a is None:
                return False
            ajouter(x, y, a, t, b)
            faits[t] += 1
            return True

        for contour in (zone.bords if tour > 0 else ()):
            pts = [(q[0], q[1], 0.0) for q in contour] + [(contour[0][0], contour[0][1], 0.0)]
            cumul = [0.0]
            for i in range(1, len(pts)):
                cumul.append(cumul[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
            L = cumul[-1]
            # les angles d'abord : un sujet à son rayon des deux côtés, sinon le coin reste nu
            nc = len(contour)
            for i in range(nc):
                o, q, w = contour[i - 1], contour[i], contour[(i + 1) % nc]
                l1, l2 = math.hypot(q[0] - o[0], q[1] - o[1]), math.hypot(w[0] - q[0], w[1] - q[1])
                if l1 < 1e-9 or l2 < 1e-9:
                    continue
                ux, uy, vx, vy = (q[0] - o[0]) / l1, (q[1] - o[1]) / l1, (w[0] - q[0]) / l2, (w[1] - q[1]) / l2
                if abs(ux * vy - uy * vx) < 0.34 or 1.0 + ux * vx + uy * vy < 0.05:
                    continue               # à peine un angle (contour courbe), ou un rebroussement
                t = bordure[choisir([parts[c] for c in bordure], rnd)]
                r = besoins[t] / (1.0 + ux * vx + uy * vy)
                for sens in (1.0, -1.0):
                    if au_bord(q[0] + sens * r * (-uy - vy), q[1] + sens * r * (ux + vx), t):
                        break
            n = int(L / ecart)
            if n < 1:
                continue
            pas, depart = L / n, rnd.random() * L
            js = 0
            for i in range(n):
                t = bordure[choisir([parts[c] for c in bordure], rnd)]
                si = (depart + (i + 0.2 * (rnd.random() - 0.5)) * pas) % L
                while js < len(cumul) - 2 and cumul[js + 1] < si:
                    js += 1
                while js > 0 and cumul[js] > si:
                    js -= 1
                tx, ty = pts[js + 1][0] - pts[js][0], pts[js + 1][1] - pts[js][1]
                lt = math.hypot(tx, ty)
                if lt < 1e-12:
                    continue
                k = (si - cumul[js]) / lt
                px, py = pts[js][0] + tx * k, pts[js][1] + ty * k
                # à son rayon du segment, vers l'intérieur ; près d'un angle le point serait à moins
                # que son rayon d'un autre côté : il est refusé, l'angle a déjà son sujet
                for sens in (1.0, -1.0):
                    if au_bord(px - sens * ty / lt * besoins[t], py + sens * tx / lt * besoins[t], t):
                        break
    for t in ordre:
        besoin = besoins[t]
        fait, tirages, echecs = faits[t], 0, 0
        limite = (40 + 12 * candidats) * voulus[t] + 2000
        while fait < voulus[t] and len(out) < MAXIMUM and tirages < limite and echecs < 40:
            meilleur = None
            for _c in range(candidats):
                for _e in range(12):
                    tirages += 1
                    x, y = rnd.uniform(zone.x0, zone.x1), rnd.uniform(zone.y0, zone.y1)
                    b = zone.libre(x, y, besoin)
                    if b is None:
                        continue
                    f = 1.0
                    if facteur is not None:
                        f = relatif(x, y) / fmax
                        if rnd.random() > f:
                            continue
                    d2 = proche(x, y)
                    if d2 < dmin * dmin:
                        continue
                    a = alt(x, y)
                    if a is None:
                        continue
                    # écart rapporté à la densité voulue là : la modulation n'est pas gommée
                    if meilleur is None or d2 * f > meilleur[0]:
                        meilleur = (d2 * f, x, y, a, b)
                    break
            if meilleur is None:
                echecs += 1
                continue
            echecs = 0
            _s, x, y, a, b = meilleur
            if b < zone.loin and zone.nseg > 24:
                b = zone.bord(x, y)       # près du bord : la distance exacte
            ajouter(x, y, a, t, b)
            fait += 1
    return out


def tenir(zone, rayons, marge, graine):
    """{type: distance à tenir du bord} ; un rayon trop grand pour l'emprise est réduit (SERRE), un type sans place est absent."""
    rnd, out = random.Random(graine), {}
    for t, r in enumerate(rayons):
        for coef in SERRE:
            b = max(marge, r * coef)
            if any(zone.libre(rnd.uniform(zone.x0, zone.x1), rnd.uniform(zone.y0, zone.y1), b) is not None for _e in range(1500)):
                out[t] = b
                break
    return out


_MEMOIRE = {}


def poursuivre(bords, depart, cale, densite, dmin, graine=1, facteur=None, marge=0.0, z_de=None, z=0.0, rayons=None, parts=None):
    """Le semis tiré dans le contour « depart », reporté dans « bords » (voir gdl_constance) : [(x, y, z, u, v, type, bord, numéro)].
    numéro : rang dans le semis de départ, ou couple pour un sujet ajouté. Un sujet perdu est rendu avec x à None : l'appelant
    lui garde son tirage, pour que ceux qui le suivent ne changent ni d'allure ni de taille."""
    cle = repr((depart, densite, dmin, graine, marge, rayons, parts)) if facteur is None else None
    base = _MEMOIRE.get(cle)
    if base is None:                                # tirer plusieurs fois le même contour : le semis de départ n'est calculé qu'une fois
        base = semer(depart, densite, dmin, graine, facteur, marge, None, 0.0, rayons, parts)
        if len(_MEMOIRE) > 8:
            _MEMOIRE.clear()
        if cle:
            _MEMOIRE[cle] = base
    if not base:                                    # rien au départ (contour minuscule) : semis ordinaire
        return [q + (i,) for i, q in enumerate(semer(bords, densite, dmin, graine, facteur, marge, z_de, z, rayons, parts))]
    alt = (lambda x, y: z) if z_de is None else z_de
    if C.pareil([[C.placer(cale or C.NUL, q)[:2] for q in b] for b in depart], [[(q[0], q[1]) for q in b] for b in bords], 1e-3):
        out = []                                    # contour seulement déplacé ou tourné : tout le monde part avec lui
        for i, q in enumerate(base):
            x, y, _z = C.placer(cale or C.NUL, q[:2])
            a = alt(x, y)
            out.append((None if a is None else x, y, a) + q[3:] + (i,))
        return out
    zone, zone0 = Zone(bords), Zone(depart)
    rayons = [max(0.0, r or 0.0) for r in (rayons or [0.0])]
    zone.loin = 3.0 * max(rayons)
    dmin = max(0.0, dmin or 0.0)
    besoins = tenir(zone, rayons, max(0.0, marge or 0.0), graine)
    demande = lambda z: min(MAXIMUM, int(round(E.borner("densite", densite) * z.aire())))
    p = [max(0.0, v) for v in (parts or [1.0] * len(rayons))][:len(rayons)]
    gardes, neufs = C.suite(zone, [(q[0], q[1], q[5]) for q in base], besoins, lambda a, b: dmin, graine, cale,
                            [t for t in besoins if rayons[t] > 0], None if z_de is None else lambda x, y: z_de(x, y) is not None, MAXIMUM,
                            nombres(demande(zone), p, rayons), max(math.sqrt(zone0.aire() / max(1, demande(zone0))), dmin))
    out = []
    for i, q in enumerate(base):
        g = gardes.get(i)
        out.append((None, None, None, q[3], q[4], q[5], None, i) if g is None else (g[0], g[1], alt(g[0], g[1]), q[3], q[4], q[5], g[2], i))
    for x, y, t, b, num in neufs:
        out.append((x, y, alt(x, y), (x - zone.x0) / zone.lx, (y - zone.y0) / zone.ly, t, b, num))
    return out


def massif(poly, densite, dmin, graine=1, facteur=None, marge=0.0, z_de=None, z=0.0, rayons=None, parts=None):
    """Semis dans un contour fermé (sommets) : voir semer."""
    return semer([poly], densite, dmin, graine, facteur, marge, z_de, z, rayons, parts)


def altitude_grille(g, x, y, large=False):
    """Altitude sur une surface relevée en grille {x0, y0, dx, dy, nx, ny, z: [nx * ny, None hors
    surface]}, ou None hors de la surface. large : dans une maille à cheval sur le bord, l'altitude
    vient des coins relevés (le contour de la surface dit par ailleurs où planter)."""
    fx, fy = (x - g["x0"]) / g["dx"], (y - g["y0"]) / g["dy"]
    i, j = int(math.floor(fx)), int(math.floor(fy))
    nx, ny = g["nx"], g["ny"]
    if large:
        i, j = max(0, min(nx - 2, i)), max(0, min(ny - 2, j))
    elif i < 0 or j < 0 or i >= nx - 1 or j >= ny - 1:
        return None
    a, b = max(0.0, min(1.0, fx - i)), max(0.0, min(1.0, fy - j))
    z = g["z"]
    z00, z10 = z[j * nx + i], z[j * nx + i + 1]
    z01, z11 = z[(j + 1) * nx + i], z[(j + 1) * nx + i + 1]
    if z00 is None or z10 is None or z01 is None or z11 is None:
        if not large:
            return None
        vus = [(v, w) for v, w in ((z00, (1 - a) * (1 - b)), (z10, a * (1 - b)), (z01, (1 - a) * b), (z11, a * b))
               if v is not None]
        if vus:
            poids = sum(w for _v, w in vus)
            if poids > 1e-9:
                return sum(v * w for v, w in vus) / poids
            return sum(v for v, _w in vus) / len(vus)
        # maille sans aucun coin relevé : le point relevé le plus proche, à deux mailles au plus
        best = None
        for jj in range(max(0, j - 2), min(ny, j + 4)):
            for ii in range(max(0, i - 2), min(nx, i + 4)):
                v = z[jj * nx + ii]
                if v is not None:
                    d = (ii - fx) ** 2 + (jj - fy) ** 2
                    if best is None or d < best[0]:
                        best = (d, v)
        return best[1] if best else None
    return (z00 * (1 - a) + z10 * a) * (1 - b) + (z01 * (1 - a) + z11 * a) * b


def aire_grille(g):
    n = 0
    z, nx = g["z"], g["nx"]
    for j in range(g["ny"] - 1):
        for i in range(nx - 1):
            if None not in (z[j * nx + i], z[j * nx + i + 1], z[(j + 1) * nx + i], z[(j + 1) * nx + i + 1]):
                n += 1
    return n * g["dx"] * g["dy"]


def sur_grille(g, densite, dmin, graine=1, facteur=None, marge=0.0, rayons=None, parts=None):
    """Semis sur une surface relevée en grille : les sujets suivent le relief. Le contour de la
    surface vue de dessus (g["bords"] : le bord et les trous) dit où planter ; sans lui (plantation
    d'une version antérieure), c'est le rectangle de la grille, et les points tombés hors de la
    surface sont écartés."""
    bords = [b for b in (g.get("bords") or []) if len(b) >= 3]
    if bords:
        return semer(bords, densite, dmin, graine, facteur, marge, lambda x, y: altitude_grille(g, x, y, True),
                     0.0, rayons, parts)
    x0, y0 = g["x0"], g["y0"]
    x1, y1 = x0 + g["dx"] * (g["nx"] - 1), y0 + g["dy"] * (g["ny"] - 1)
    return semer([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], densite, dmin, graine, facteur, marge,
                 lambda x, y: altitude_grille(g, x, y), 0.0, rayons, parts)


def choisir(parts, rnd):
    """Tirage d'un indice selon des proportions (mélange d'espèces)."""
    total = float(sum(parts))
    if total <= 0:
        return 0
    x = rnd.random() * total
    for i, p in enumerate(parts):
        x -= p
        if x <= 0:
            return i
    return len(parts) - 1
