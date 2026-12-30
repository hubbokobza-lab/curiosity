# -*- coding: utf-8 -*-
"""Parterre de sièges face à une scène : calcul du plan. Python pur, en mètres, dans le plan de la salle.

    plan = calculer(salle, poteaux, scene, reglages)

salle : contour fermé [(x, y)], quelconque ; poteaux : contours fermés à laisser libres ; scene : ligne [(x, y)], droite ou courbe ;
reglages : voir DEFAUT. Le plan rendu porte les sièges, les places PMR, les allées et les mesures : c'est lui que l'outil pose,
que la fenêtre dessine et que le compteur compte. Aucun second calcul.

Rangs. Un rang est une courbe à distance constante de la scène, mesurée face à elle :
  droit      parallèle à la corde de la scène, depuis son point le plus avancé dans la salle ;
  arc        arc de cercle : autour du centre de la scène si elle est courbe et bombée vers la salle, sinon autour d'un centre
             placé dans l'axe, à « rayon » derrière elle ;
  parallele  parallèle à la ligne de scène elle-même, prolongée droit à ses deux bouts.
Une allée centrale est une bande droite, perpendiculaire aux rangs : elle garde sa largeur d'un bout à l'autre.
Un siège est ôté s'il sort de la salle, touche un poteau, mord sur une allée ou s'approche de la scène de moins que le recul."""
from __future__ import division, print_function, absolute_import
import math

EPS = 1e-6
FORMES = [("droit", "Droits, face à la scène"), ("arc", "En arc, centrés sur la scène"), ("parallele", "Parallèles à la ligne de scène")]
LATERALES = [("deux", "Des deux côtés"), ("gauche", "À gauche en regardant la scène"), ("droite", "À droite en regardant la scène"), ("aucune", "Aucune")]
PMR_NOMBRE = [("texte", "D'après le nombre de places"), ("choisi", "Choisi")]
PMR_PLACE = [("allees", "En bout de rang, au bord des allées"), ("devant", "Au premier rang"), ("fond", "Au dernier rang"),
             ("transversale", "Le long de l'allée transversale")]
DEFAUT = {"forme": "droit", "recul": 2.0, "rayon": 8.0, "retourner": 0, "largeur": 0.5, "profondeur": 0.55, "entraxe": 0.55, "entre_rangs": 0.95,
          "nb_rangs": 0, "par_rang": 0, "quinconce": 0, "centrales": 1, "centrale": 1.4, "laterales": "deux", "laterale": 1.4,
          "transversales": 0, "transversale": 1.4, "fond": 1.4, "pmr_nombre": "texte", "nb_pmr": 2, "pmr_place": "allees",
          "pmr_largeur": 0.8, "pmr_profondeur": 1.3}


class Refus(Exception):
    """Le parterre ne peut pas se poser ; le message dit pourquoi."""


# ----------------------------------------------------------------------------
# Géométrie
# ----------------------------------------------------------------------------
def aire(p):
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))


def dedans(poly, x, y):
    ok = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            ok = not ok
    return ok


def _dps(px, py, a, b):
    """Distance du point au segment."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / l)) if l > 1e-18 else 0.0
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)


def _coupe(a, b, c, d):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


class Rect(object):
    """Rectangle tourné : centre, largeur (le long du rang), profondeur, direction t du rang ; l'avant regarde la scène (-n)."""

    def __init__(self, x, y, w, h, t):
        self.x, self.y, self.w, self.h, self.t = x, y, w, h, t
        self.n = (-t[1], t[0])
        self.r = 0.5 * math.hypot(w, h)
        self.coins = [(x + u * t[0] + v * self.n[0], y + u * t[1] + v * self.n[1])
                      for u, v in ((-w / 2.0, -h / 2.0), (w / 2.0, -h / 2.0), (w / 2.0, h / 2.0), (-w / 2.0, h / 2.0))]

    def touche(self, o, jeu=0.0):
        """Les deux rectangles se recouvrent (axes séparateurs)."""
        dx, dy = o.x - self.x, o.y - self.y
        if dx * dx + dy * dy >= (self.r + o.r + jeu) ** 2:
            return False
        for ax in (self.t, self.n, o.t, o.n):
            e = sum(0.5 * l * abs(a[0] * ax[0] + a[1] * ax[1]) for r in (self, o) for l, a in ((r.w, r.t), (r.h, r.n)))
            if abs(dx * ax[0] + dy * ax[1]) >= e + jeu - EPS:
                return False
        return True

    def contient(self, p):
        dx, dy = p[0] - self.x, p[1] - self.y
        return abs(dx * self.t[0] + dy * self.t[1]) < self.w / 2.0 and abs(dx * self.n[0] + dy * self.n[1]) < self.h / 2.0

    def distance(self, a, b):
        """Distance au segment ab ; 0 s'il le traverse."""
        if self.contient(a) or self.contient(b):
            return 0.0
        cs = self.coins
        cotes = list(zip(cs, cs[1:] + cs[:1]))
        if any(_coupe(a, b, c, d) for c, d in cotes):
            return 0.0
        return min(min(_dps(c[0], c[1], a, b) for c in cs), min(_dps(p[0], p[1], c, d) for p in (a, b) for c, d in cotes))


def _segments(p, ferme=True):
    return list(zip(p, p[1:] + p[:1])) if ferme else list(zip(p, p[1:]))


def _sans_doublons(p, ferme=False):
    out = []
    for q in p:
        q = (float(q[0]), float(q[1]))
        if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 1e-6:
            out.append(q)
    if ferme and len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= 1e-6:
        out.pop()
    return out


def _cercle(a, b, c):
    d = 2.0 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-9:
        return None
    s = [p[0] ** 2 + p[1] ** 2 for p in (a, b, c)]
    x = (s[0] * (b[1] - c[1]) + s[1] * (c[1] - a[1]) + s[2] * (a[1] - b[1])) / d
    y = (s[0] * (c[0] - b[0]) + s[1] * (a[0] - c[0]) + s[2] * (b[0] - a[0])) / d
    return (x, y), math.hypot(a[0] - x, a[1] - y)


# ----------------------------------------------------------------------------
# La scène et les rangs. Repère de calcul : la corde de la scène est horizontale, la salle au-dessus, l'axe en x = 0.
# ----------------------------------------------------------------------------
class Rangs(object):
    """rang(d) : ligne du rang à la distance d de la scène ; profondeur(p) : cette distance pour un point."""

    def __init__(self, scene, forme, rayon, etendue):
        self.scene, self.forme, self.L = scene, forme, etendue
        self.haut = max(p[1] for p in scene)          # point le plus avancé dans la salle
        self.bas = min(p[1] for p in scene)
        if forme == "arc":
            i = min(range(len(scene)), key=lambda k: abs(k - (len(scene) - 1) / 2.0))
            c = _cercle(scene[0], scene[i], scene[-1]) if len(scene) > 2 else None
            if c and c[0][1] < scene[i][1] and c[1] < 200.0 and scene[i][1] > max(scene[0][1], scene[-1][1]) + 0.02:
                self.c = c[0]                        # scène bombée vers la salle : les rangs ont son centre
            else:
                self.c = (0.0, self.haut - max(0.5, rayon))
            self.R0 = max(math.hypot(p[0] - self.c[0], p[1] - self.c[1]) for p in scene) if c and self.c == c[0] else self.haut - self.c[1]
        elif forme == "parallele":
            a, b = scene[0], scene[1]
            y, z = scene[-1], scene[-2]
            la, lz = math.hypot(b[0] - a[0], b[1] - a[1]), math.hypot(y[0] - z[0], y[1] - z[1])
            self.base = ([(a[0] - (b[0] - a[0]) / la * etendue, a[1] - (b[1] - a[1]) / la * etendue)] + list(scene)
                         + [(y[0] + (y[0] - z[0]) / lz * etendue, y[1] + (y[1] - z[1]) / lz * etendue)])

    def ligne(self, d):
        L = self.L
        if self.forme == "droit":
            return [(-L, self.haut + d), (L, self.haut + d)]
        if self.forme == "arc":
            R = self.R0 + d
            n = max(24, int(math.pi * R / 0.15))
            return [(self.c[0] - R * math.cos(math.pi * i / n), self.c[1] + R * math.sin(math.pi * i / n)) for i in range(n + 1)]
        b, out = self.base, []
        for i, p in enumerate(b):
            ds = []
            for q, r in ((b[i - 1], p) if i else (p, b[1]), (p, b[i + 1]) if i + 1 < len(b) else (b[i - 1], p)):
                l = math.hypot(r[0] - q[0], r[1] - q[1])
                ds.append((-(r[1] - q[1]) / l, (r[0] - q[0]) / l))
            m = (ds[0][0] + ds[1][0], ds[0][1] + ds[1][1])
            c = 1.0 + ds[0][0] * ds[1][0] + ds[0][1] * ds[1][1]
            if c < 0.05:
                continue
            q = (p[0] + m[0] * d / c, p[1] + m[1] * d / c)
            if self.profondeur(q) >= d - 1e-3:      # au-delà du rayon d'une scène creuse, la parallèle se recoupe : on l'ôte
                out.append(q)
        return _sans_doublons(out)

    def profondeur(self, p):
        if self.forme == "droit":
            return p[1] - self.haut
        if self.forme == "arc":
            return math.hypot(p[0] - self.c[0], p[1] - self.c[1]) - self.R0
        return min(_dps(p[0], p[1], a, b) for a, b in _segments(self.base, False))


class Ligne(object):
    """Ligne d'un rang repérée par sa longueur, 0 sur l'axe de la salle."""

    def __init__(self, pts):
        self.p, self.s = pts, [0.0]
        for a, b in zip(pts, pts[1:]):
            self.s.append(self.s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        o = next((s + (sb - s) * (0 - a[0]) / (b[0] - a[0]) for a, b, s, sb in zip(pts, pts[1:], self.s, self.s[1:])
                  if a[0] <= 0 <= b[0] and b[0] > a[0]), self.s[-1] / 2.0)
        self.s = [s - o for s in self.s]
        self.i = 0

    def a(self, s):
        """(point, direction) à l'abscisse s, ou None hors de la ligne."""
        if s < self.s[0] or s > self.s[-1]:
            return None
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            lo, hi = (m, hi) if self.s[m] <= s else (lo, m)
        a, b, l = self.p[lo], self.p[hi], self.s[hi] - self.s[lo]
        t = (s - self.s[lo]) / l
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), ((b[0] - a[0]) / l, (b[1] - a[1]) / l)

    def coupe(self, o, d):
        """Abscisse où la demi-droite (o, d) coupe la ligne, ou None."""
        for a, b, s, sb in zip(self.p, self.p[1:], self.s, self.s[1:]):
            ux, uy = b[0] - a[0], b[1] - a[1]
            det = d[0] * -uy + ux * d[1]
            if abs(det) < 1e-12:
                continue
            wx, wy = a[0] - o[0], a[1] - o[1]
            t, v = (wx * -uy + ux * wy) / det, (d[0] * wy - d[1] * wx) / det
            if t > -1e-6 and -1e-9 <= v <= 1 + 1e-9:
                return s + (sb - s) * v
        return None


# ----------------------------------------------------------------------------
# Le parterre
# ----------------------------------------------------------------------------
def pmr_exigees(places):
    """Emplacements accessibles exigés pour ce nombre de places : arrêté du 08/12/2014, art. 16, II, 1°. Au-delà de 1 000 places
    le nombre est fixé par arrêté municipal, 20 au moins : 20 est alors rendu."""
    if places <= 0:
        return 0
    if places > 1000:
        return 20
    return 2 + (int(math.ceil((places - 50) / 50.0)) if places > 50 else 0)


class _Salle(object):
    def __init__(self, poly, poteaux, scene, v):
        self.poly, self.bords = poly, _segments(poly)
        self.scene, self.v = _segments(scene, False), v
        self.y0 = min(p[1] for p in scene)
        self.poteaux = [(q, _segments(q), sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q)) for q in poteaux]
        self.rp = [max(math.hypot(p[0] - cx, p[1] - cy) for p in q) for q, _s, cx, cy in self.poteaux]
        cotes = {"deux": (1, 1), "gauche": (1, 0), "droite": (0, 1), "aucune": (0, 0)}[v["laterales"]]
        self.lat = tuple(v["laterale"] * c for c in cotes)
        self.sens = 1.0 if aire(poly) > 0 else -1.0

    def degagement(self, a, b, t):
        """Distance à garder devant ce mur, pour un rang de direction t : allée latérale, passage du fond, ou rien devant."""
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        if l < 1e-9:
            return 0.0
        nx, ny = (b[1] - a[1]) / l * self.sens, -(b[0] - a[0]) / l * self.sens        # vers le dehors
        u, w = nx * t[0] + ny * t[1], -nx * t[1] + ny * t[0]
        if abs(u) > abs(w):
            return self.lat[0] if u < 0 else self.lat[1]       # vu de la salle, la scène devant : la gauche est du côté -t
        return self.v["fond"] if w > 0 else 0.0

    def refus(self, r, libre=False):
        """Pourquoi ce rectangle ne tient pas : "salle", "mur", "poteau", "scene" ; None s'il tient. libre : sans les dégagements."""
        if not dedans(self.poly, r.x, r.y) or r.y < self.y0 - EPS:
            return "salle"
        for a, b in self.bords:
            d = 0.0 if libre else self.degagement(a, b, r.t)
            if _dps(r.x, r.y, a, b) < r.r + d and r.distance(a, b) < max(d, 0.0) - EPS + (0.0 if d else 2 * EPS):
                if d or r.distance(a, b) <= EPS and self._traverse(r, a, b):
                    return "mur" if d else "salle"
        for (q, segs, cx, cy), rp in zip(self.poteaux, self.rp):
            if math.hypot(r.x - cx, r.y - cy) < r.r + rp and (dedans(q, r.x, r.y) or any(r.distance(a, b) <= EPS for a, b in segs)):
                return "poteau"
        for a, b in self.scene:
            if _dps(r.x, r.y, a, b) < r.r + self.v["recul"] and r.distance(a, b) < self.v["recul"] - 2e-3:      # flèche des segments d'un arc
                return "scene"
        return None

    @staticmethod
    def _traverse(r, a, b):
        """Le mur entre dans le rectangle (le toucher du bord est admis)."""
        p = Rect(r.x, r.y, max(r.w - 4 * EPS, EPS), max(r.h - 4 * EPS, EPS), r.t)
        return p.distance(a, b) <= 0.0


def _repere(salle, scene, retourner):
    """Transformation vers le repère de calcul : (origine, u, v)."""
    a, b = scene[0], scene[-1]
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    if l < 0.05:
        raise Refus("La ligne de scène est trop courte, ou fermée sur elle-même : tracez une ligne ouverte, droite ou courbe.")
    u = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
    o = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    v = (-u[1], u[0])
    # la salle est du côté où il y a le plus de sol : on compte une trame de points
    xs, ys = [p[0] for p in salle], [p[1] for p in salle]
    n, bilan = 24, 0
    for i in range(n):
        for j in range(n):
            x, y = min(xs) + (max(xs) - min(xs)) * (i + 0.5) / n, min(ys) + (max(ys) - min(ys)) * (j + 0.5) / n
            if dedans(salle, x, y):
                bilan += 1 if (x - o[0]) * v[0] + (y - o[1]) * v[1] > 0 else -1
    if (bilan < 0) != bool(retourner):
        u, v = (-u[0], -u[1]), (-v[0], -v[1])
    return o, u, v


def _blocs(centres, demi, lo, hi):
    """Intervalles d'un rang entre les allées : [(début, fin, allée à gauche, allée à droite)]."""
    bornes = sorted(c for c in centres if c is not None)
    out, g, gauche = [], lo, False
    for c in bornes:
        out.append((g, c - demi, gauche, True))
        g, gauche = c + demi, True
    out.append((g, hi, gauche, False))
    return [b for b in out if b[1] - b[0] > EPS]


def _abscisses(bloc, w, e, decale):
    """Centres des sièges d'un bloc : contre l'allée quand il n'y en a qu'une, centrés entre deux, autour de l'axe s'il n'y en a pas.
    Rend les places de part et d'autre du départ, du plus près au plus loin : [listes] à remplir l'une après l'autre."""
    a, b, ga, dr = bloc
    n = int(math.floor((b - a - w) / e + 1e-6)) + 1 if b - a >= w - EPS else 0
    if n < 1:
        return []
    d = 0.5 * e if decale else 0.0
    if ga and dr:
        if decale and (n - 1) * e + w + e > b - a + EPS:
            n -= 1
        m = (a + b) / 2.0 + (d if decale and int(math.floor((b - a - w) / e + 1e-6)) + 1 == n else 0.0)
        c = [m + (i - (n - 1) / 2.0) * e for i in range(n)]
        k = n // 2
        return [c[k:], c[:k][::-1]]
    if ga:
        return [[a + w / 2.0 + d + i * e for i in range(n)]]
    if dr:
        return [[b - w / 2.0 - d - i * e for i in range(n)]]
    c = 0.0 if decale else e / 2.0
    return [[c + i * e for i in range(int((b - c) / e) + 1)], [c - (i + 1) * e for i in range(int((c - a) / e) + 1)]]


def _remplir(rg, d, r, sal, allees, v):
    """Sièges du rang r à la distance d : [(s, Rect, bloc)]."""
    pts = rg.ligne(d)
    if len(pts) < 2:
        return None, []
    li = Ligne(pts)
    w, h, e = v["largeur"], v["profondeur"], max(v["entraxe"], v["largeur"])
    out = []
    centres = [li.coupe(o, dr) for o, dr in allees]
    for k, bloc in enumerate(_blocs(centres, v["centrale"] / 2.0, li.s[0], li.s[-1])):
        voisins = []
        bloc = _ecarter(bloc, li, w, h, allees, v["centrale"])
        for suite in _abscisses(bloc, w, e, bool(v["quinconce"]) and r % 2 == 1):
            glisse, sens = 0.0, 1.0 if len(suite) < 2 or suite[1] > suite[0] else -1.0
            if suite and voisins and suite[0] < voisins[0][0]:
                sens = -1.0
            for s in suite:
                for _essai in range(60):       # sur un arc serré, l'avant de deux voisins se touche avant leur milieu : on écarte
                    q = li.a(s + sens * glisse)
                    if q is None:
                        break
                    re_ = Rect(q[0][0], q[0][1], w, h, q[1])
                    if not [1 for _s, o in voisins[-1:] + voisins[:1] if re_.touche(o)]:
                        break
                    glisse += 0.01
                if q is None or not bloc[0] - EPS <= s + sens * glisse - w / 2.0 or not s + sens * glisse + w / 2.0 <= bloc[1] + EPS:
                    continue
                voisins.append((s + sens * glisse, re_))
        for s, re_ in voisins:
            if _dans_allee(re_, allees, v["centrale"]) or sal.refus(re_):
                continue
            out.append((s, re_, k))
    if v["par_rang"] > 0:
        out = sorted(out, key=lambda x: abs(x[0]))[:v["par_rang"]]
    return li, sorted(out, key=lambda x: x[0])


def _ecarter(bloc, li, w, h, allees, largeur):
    """Bloc dont les bouts sont reculés juste assez pour que le siège du bord, tourné vers la scène, ne morde pas sur l'allée droite."""
    a, b, ga, dr = bloc
    bouts = [a, b]
    for i, (bord, sens, allee) in enumerate(((a, 1.0, ga), (b, -1.0, dr))):
        for _essai in range(80 if allee else 0):
            q = li.a(bouts[i] + sens * w / 2.0)
            if q is None or not _dans_allee(Rect(q[0][0], q[0][1], w, h, q[1]), allees, largeur):
                break
            bouts[i] += sens * 0.005
    return (bouts[0], bouts[1], ga, dr)


def _dans_allee(r, allees, largeur):
    for o, d in allees:
        cs = [((p[0] - o[0]) * -d[1] + (p[1] - o[1]) * d[0], (p[0] - o[0]) * d[0] + (p[1] - o[1]) * d[1]) for p in r.coins]
        if max(c[1] for c in cs) > 0 and min(c[0] for c in cs) < largeur / 2.0 - 1e-4 and max(c[0] for c in cs) > -largeur / 2.0 + 1e-4:
            return True
    return False


def _distances(n, v, coupures):
    """Distance à la scène du milieu de chaque rang ; coupures : rangs après lesquels passe une allée transversale."""
    d, out, bandes = v["recul"] + v["profondeur"] / 2.0, [], []
    for r in range(n):
        out.append(d)
        if r in coupures and r < n - 1:
            bandes.append((d + v["profondeur"] / 2.0, d + v["profondeur"] / 2.0 + v["transversale"]))
            d += v["profondeur"] + v["transversale"]
        else:
            d += v["entre_rangs"]
    return out, bandes


def _coupures(n, k):
    """k allées transversales réparties entre n rangs : numéro du rang placé devant chacune."""
    k = max(0, min(int(k), n - 1))
    return set(int(round((i + 1) * n / float(k + 1))) - 1 for i in range(k))


def _regles(reglages):
    v = dict(DEFAUT)
    v.update((k, x) for k, x in (reglages or {}).items() if k in DEFAUT and x is not None)
    for k in ("recul", "laterale", "fond", "transversale", "centrale"):
        v[k] = max(0.0, float(v[k]))
    for k in ("largeur", "profondeur", "entraxe", "entre_rangs", "rayon", "pmr_largeur", "pmr_profondeur"):
        v[k] = max(0.05, float(v[k]))
    for k in ("nb_rangs", "par_rang", "centrales", "transversales", "nb_pmr"):
        v[k] = max(0, int(v[k]))
    v["entre_rangs"] = max(v["entre_rangs"], v["profondeur"] + 0.01)
    return v


def calculer(salle, poteaux, scene, reglages=None):
    v = _regles(reglages)
    salle, scene = _sans_doublons(salle, True), _sans_doublons(scene)
    if len(salle) < 3 or abs(aire(salle)) < 0.5:
        raise Refus("Le contour de la salle est illisible ou trop petit : tracez une courbe fermée.")
    if len(scene) < 2:
        raise Refus("La ligne de scène est illisible : tracez une ligne ouverte, droite ou courbe.")
    o, u, w = _repere(salle, scene, v["retourner"])
    loc = lambda p: ((p[0] - o[0]) * u[0] + (p[1] - o[1]) * u[1], (p[0] - o[0]) * w[0] + (p[1] - o[1]) * w[1])
    P, S = [loc(p) for p in salle], [loc(p) for p in scene]
    Q = [[loc(p) for p in _sans_doublons(q, True)] for q in poteaux or []]
    Q = [q for q in Q if len(q) > 2]
    if S[0][0] > S[-1][0]:
        S.reverse()
    etendue = max(math.hypot(p[0] - q[0], p[1] - q[1]) for p in P + S for q in (P[0], S[0])) * 2.0 + 5.0
    rg = Rangs(S, v["forme"], v["rayon"], etendue)
    sal = _Salle(P, Q, S, v)
    # combien de rangs : jusqu'au point de la salle le plus éloigné de la scène
    fin = max(rg.profondeur(p) for p in P)
    n = int(max(0.0, fin - v["recul"] - v["profondeur"]) / v["entre_rangs"] + 1e-6) + 1
    n = min(n, v["nb_rangs"]) if v["nb_rangs"] else min(n, 400)
    allees = _allees(rg, sal, v, n)
    # les rangs vides du bout ne comptent pas dans la répartition des allées transversales
    for _tour in range(4):
        dist, bandes = _distances(n, v, _coupures(n, v["transversales"]))
        rangs = [_remplir(rg, d, r, sal, allees, v) for r, d in enumerate(dist)]
        plein = max([r + 1 for r, (_l, q) in enumerate(rangs) if q] or [0])
        if plein == n or not v["transversales"] or plein == 0:
            break
        n = plein
    sieges = []
    grille = {}
    for r, (_l, q) in enumerate(rangs[:plein]):
        for s, re_, k in q:
            c = (int(math.floor(re_.x)), int(math.floor(re_.y)))      # angle vif d'une scène brisée : deux rangs peuvent s'y croiser
            m = int(re_.r * 2) + 1
            if [1 for i in range(-m, m + 1) for j in range(-m, m + 1) for x in grille.get((c[0] + i, c[1] + j), ()) if re_.touche(x)]:
                continue
            if v["forme"] == "parallele" and bandes:       # pli d'une scène creuse : le coin d'un siège y retombe dans l'allée
                ps = [rg.profondeur(p) for p in re_.coins]
                if [1 for m0, m1 in bandes if min(ps) < m1 - 1e-3 and max(ps) > m0 + 1e-3]:
                    continue
            grille.setdefault(c, []).append(re_)
            sieges.append({"r": re_, "rang": r, "bloc": k, "s": s})
    bandes = [b for i, b in enumerate(bandes) if sorted(_coupures(n, v["transversales"]))[i] < plein - 1]
    sieges, pmr = _placer_pmr(sieges, rg, sal, allees, bandes, [l for l, _q in rangs[:plein]], v)
    return _rendre(sieges, pmr, rg, sal, allees, bandes, v, (o, u, w), S, [r for r in sorted(_coupures(n, v["transversales"])) if r < plein - 1])


def _allees(rg, sal, v, n):
    """Allées centrales : [(origine, direction)], réparties de part et d'autre de l'axe sur la largeur du rang le plus long."""
    k = v["centrales"]
    if not k:
        return []
    lo = hi = 0.0
    milieu = None
    for r in range(max(1, n)):
        li = Ligne(rg.ligne(v["recul"] + v["profondeur"] / 2.0 + r * v["entre_rangs"]) or [(-1, 0), (1, 0)])
        s, pas, vus = -sal_largeur(sal), 0.25, []
        while s < sal_largeur(sal):
            q = li.a(s)
            if q and dedans(sal.poly, q[0][0], q[0][1]) and q[0][1] >= sal.y0:
                vus.append(s)
            s += pas
        if vus and (milieu is None or max(vus) - min(vus) > hi - lo + 1e-6):
            lo, hi, milieu = min(vus), max(vus), li
    if milieu is None:
        return []
    demi = min(-lo, hi) if min(-lo, hi) > 0.25 * (hi - lo) else (hi - lo) / 2.0      # salle à peu près symétrique autour de la scène
    c0 = 0.0 if demi == min(-lo, hi) else (lo + hi) / 2.0
    out = []
    for i in range(k):
        q = milieu.a(c0 + (i - (k - 1) / 2.0) * 2.0 * demi / (k + 1))
        if q is None:
            continue
        (x, y), t = q
        d = (-t[1], t[0])
        rec = rg.profondeur((x, y))          # l'allée part de la ligne de scène
        out.append(((x - d[0] * rec, y - d[1] * rec), d))
    return out


def sal_largeur(sal):
    return max(abs(p[0]) for p in sal.poly) * 1.6 + 1.0


def _placer_pmr(sieges, rg, sal, allees, bandes, lignes, v):
    """Remplace des sièges par les emplacements demandés. Rend (sièges restants, emplacements)."""
    if not sieges or (v["pmr_nombre"] == "choisi" and v["nb_pmr"] <= 0):
        return sieges, []
    cand = _candidats(sieges, rg, sal, allees, bandes, lignes, v)

    def poser(n):
        pris, reste = [], list(cand)
        while reste and len(pris) < n:
            # un emplacement le plus loin possible de ceux déjà posés ; à égalité, celui qui ôte le moins de sièges
            def note(c):
                loin = min([math.hypot(c.x - p.x, c.y - p.y) for p in pris] or [0.0])
                return (-round(min(loin, 6.0), 1), c.ote, round(abs(c.x), 2), c.x)
            c = min(reste, key=note)
            pris.append(c)
            reste = [q for q in reste if q is not c and not q.touche(c)]
        return [s for s in sieges if not [1 for p in pris if s["r"].touche(p)]], pris
    if v["pmr_nombre"] == "choisi":
        return poser(v["nb_pmr"])
    n = pmr_exigees(len(sieges))
    gardes, pris = poser(n)
    while n > 1:           # des sièges sont partis : peut-être moins d'emplacements suffisent-ils
        g, p = poser(n - 1)
        if len(p) < pmr_exigees(len(g) + len(p)):
            break
        n, gardes, pris = n - 1, g, p
    return gardes, pris


def _candidats(sieges, rg, sal, allees, bandes, lignes, v):
    w, h = v["pmr_largeur"], v["pmr_profondeur"]
    der = max(s["rang"] for s in sieges)
    pre = min(s["rang"] for s in sieges)
    ou = v["pmr_place"]
    if ou == "devant":
        rangs = [pre]
    elif ou == "fond":
        rangs = [der]
    elif ou == "transversale" and bandes:
        fins = sorted(_coupures(len(lignes), v["transversales"]))
        rangs = sorted(set([r for r in fins] + [r + 1 for r in fins]))
    else:
        rangs = range(pre, der + 1)
    lateral = [sal.lat[0] > 0, sal.lat[1] > 0]
    out = []
    for r in rangs:
        du = [s for s in sieges if s["rang"] == r]
        blocs = sorted(set(s["bloc"] for s in du))
        for k in blocs:
            ss = [s["s"] for s in du if s["bloc"] == k]
            a, b = min(ss) - v["largeur"] / 2.0, max(ss) + v["largeur"] / 2.0
            pos = [a + w / 2.0] if k > 0 or lateral[0] else []
            pos += [b - w / 2.0] if k < len(allees) or lateral[1] else []
            if ou != "allees" or not pos:
                pos += [s + 0.0 for s in ss]
            for s in pos:
                q = lignes[r].a(s)
                if q is None:
                    continue
                (x, y), t = q
                nn = (-t[1], t[0])
                meilleur = None
                for dec in ((h - v["profondeur"]) / 2.0, -(h - v["profondeur"]) / 2.0):       # aligné sur l'avant du rang, ou sur l'arrière
                    c = Rect(x + nn[0] * dec, y + nn[1] * dec, w, h, t)
                    if sal.refus(c) or _dans_allee(c, allees, v["centrale"]):
                        continue
                    ps = [rg.profondeur(p) for p in c.coins + [(c.x, c.y)]]
                    if [1 for m, n in bandes if min(ps) < n - 1e-3 and max(ps) > m + 1e-3]:
                        continue
                    c.ote = sum(1 for z in sieges if c.touche(z["r"]))
                    c.rang, c.bloc = r, k
                    if meilleur is None or c.ote < meilleur.ote:
                        meilleur = c
                if meilleur is not None:
                    out.append(meilleur)
    return out


def _rendre(sieges, pmr, rg, sal, allees, bandes, v, repere, scene, devant):
    o, u, w = repere
    mon = lambda p: (o[0] + p[0] * u[0] + p[1] * w[0], o[1] + p[0] * u[1] + p[1] * w[1])
    tourne = math.degrees(math.atan2(u[1], u[0]))

    def place(r, **k):
        x, y = mon((r.x, r.y))
        return dict(k, x=x, y=y, rotation=math.degrees(math.atan2(r.t[1], r.t[0])) + tourne, largeur=r.w, profondeur=r.h,
                    coins=[mon(p) for p in r.coins])
    out = {"sieges": [place(s["r"], rang=s["rang"], bloc=s["bloc"]) for s in sieges],
           "pmr": [place(p, rang=p.rang, bloc=p.bloc) for p in pmr], "reglages": v, "rangs": len(set(s["rang"] for s in sieges))}
    fin = max(rg.profondeur(p) for p in sal.poly)
    out["allees"] = [[mon((a[0] + s * d[1] * v["centrale"] / 2.0 + d[0] * l, a[1] - s * d[0] * v["centrale"] / 2.0 + d[1] * l))
                      for s, l in ((1, v["recul"]), (1, fin), (-1, fin), (-1, v["recul"]))] for a, d in allees]
    out["bandes"] = [[[mon(p) for p in rg.ligne(d)] for d in b] for b in bandes]
    out["devant_allee"] = devant
    out["scene"] = [mon(p) for p in scene]
    out["loc"] = [mon((0.0, 0.0)), mon((0.0, 1.0))]
    # suites de sièges d'un même bloc : ce qu'on franchit pour sortir
    suites = {}
    for s in sieges:
        suites[(s["rang"], s["bloc"])] = suites.get((s["rang"], s["bloc"]), 0) + 1
    deux, une, zero = 0, 0, 0
    for (_r, k), n in suites.items():
        c = (1 if k > 0 or sal.lat[0] > 0 else 0) + (1 if k < len(allees) or sal.lat[1] > 0 else 0)
        deux, une, zero = (max(deux, n), une, zero) if c == 2 else (deux, max(une, n), zero) if c == 1 else (deux, une, max(zero, n))
    out["mesures"] = {"passage": v["entre_rangs"] - v["profondeur"], "entre_deux": deux, "une_allee": une, "sans_allee": zero}
    # poteau dans une allée : l'allée n'a plus sa largeur
    out["encombrees"] = set()
    for q, _s, _x, _y in sal.poteaux:
        bouts = [p for a, b in _segments(q) for p in (a, ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))]
        prof = [rg.profondeur(p) for p in bouts]
        for a, d in allees:
            if [1 for p, f in zip(bouts, prof) if f > v["recul"] and abs((p[0] - a[0]) * -d[1] + (p[1] - a[1]) * d[0]) < v["centrale"] / 2.0 - 1e-6]:
                out["encombrees"].add("centrale")
        if [1 for m, n in bandes if min(prof) < n - 1e-6 and max(prof) > m + 1e-6]:
            out["encombrees"].add("transversale")
    # largeur de ce qui borde chaque emplacement PMR
    dess = set()
    for p in pmr:
        bords = []
        for c in allees:
            if _dans_allee(p, [c], v["centrale"] + 0.02):
                bords.append(("centrale", v["centrale"]))
        ps = [rg.profondeur(q) for q in p.coins]
        bords += [("transversale", v["transversale"]) for m, n in bandes if abs(min(ps) - n) < 0.06 or abs(max(ps) - m) < 0.06]
        if min(ps) < v["recul"] + 0.05:
            bords.append(("recul", v["recul"]))
        for a, b in sal.bords:
            d = sal.degagement(a, b, p.t)
            if d > 0 and p.distance(a, b) < d + 0.3:
                bords.append(("fond", v["fond"]) if d == v["fond"] and abs(((b[0] - a[0]) * p.t[0] + (b[1] - a[1]) * p.t[1])) > 0.7 * math.hypot(b[0] - a[0], b[1] - a[1])
                             else ("laterale", v["laterale"]))
        dess.add(max(bords, key=lambda x: x[1]) if bords else ("", 0.0))
    out["acces_pmr"] = sorted(dess)
    return out


# ----------------------------------------------------------------------------
# Règles. Une règle n'est ici que si son texte a été lu ; les autres sont dans A_VERIFIER, sans valeur, et ne signalent rien.
# Lues le 30/12/2026 dans le texte de l'arrêté reproduit par le « Guide illustré, accessibilité des ERP et IOP existants »
# (ministère de la Transition écologique, juillet 2019), Légifrance refusant la lecture automatique.
# ----------------------------------------------------------------------------
ARR = "arrêté du 08/12/2014 (ERP existants)"
REGLES = [
    {"id": "nombre", "source": ARR + ", art. 16, II, 1°", "page": 50,
     "texte": "2 emplacements accessibles jusqu'à 50 places, puis 1 par tranche ou fraction de 50 en plus ; au-delà de 1 000 places, nombre fixé par arrêté municipal, 20 au moins."},
    {"id": "largeur", "source": ARR + ", art. 16, II, 3°, art. 6, II et art. 2", "page": 13,
     "texte": "Le cheminement vers un emplacement accessible fait 1,20 m au moins, libre de tout obstacle ; entre 0,90 et 1,20 m sur une faible longueur seulement."},
]
A_VERIFIER = [
    ("Règlement de sécurité, art. L 28 et AM 18", "nombre de sièges d'un rang entre deux allées, ou entre une allée et un mur"),
    ("Règlement de sécurité, art. L 28 et AM 18", "passage libre entre deux rangs ; sièges à assise relevable"),
    ("Règlement de sécurité, art. AM 18", "sièges fixés au sol, ou rendus solidaires par rang"),
    ("Règlement de sécurité, art. L 3", "effectif du public d'après les places"),
    ("Règlement de sécurité, dispositions sur les dégagements", "nombre et largeur des allées et des sorties d'après l'effectif"),
    ("Arrêté du 20/04/2017 (ERP neufs), art. 6 et 16", "nombre d'emplacements accessibles et largeur du cheminement en construction neuve"),
    ("Annexe 2 des arrêtés de 2014 et 2017", "dimensions d'un emplacement accessible (l'outil part de 0,80 × 1,30 m, réglables)"),
]


def constat(plan):
    """[{"champ", "texte", "source"}] : ce que le plan ne respecte pas dans les règles lues. Rien n'est bloqué."""
    out = []
    n, p = len(plan["sieges"]) + len(plan["pmr"]), len(plan["pmr"])
    if not n:
        return out
    v = plan["reglages"]
    exige = pmr_exigees(n)
    if p < exige:
        out.append({"champ": "nb_pmr" if v["pmr_nombre"] == "choisi" else "pmr_place", "source": REGLES[0]["source"],
                    "texte": "%d place%s PMR pour %d places : %s%d" % (p, "s" if p > 1 else "", n, "au moins " if n > 1000 else "il en faut ", exige)})
    etroits = [(nom, l) for nom, l in plan["acces_pmr"] if nom and l < 1.2 - 1e-9]
    for nom, l in etroits:
        out.append({"champ": nom, "source": REGLES[1]["source"],
                    "texte": ("Ce passage dessert une place PMR et fait %.2f m : 1,20 m au moins" % l).replace(".", ",", 1)})
    return out


def conseils(plan):
    """[{"champ", "texte"}] : ce qui mérite un regard sans relever d'une règle lue."""
    return [{"champ": c, "texte": "Un poteau est dans une allée : elle n'a pas toute sa largeur"} for c in sorted(plan["encombrees"])]


def pluriel(n, un, plus):
    return "%d %s" % (n, plus if n > 1 else un)


def compte(plan):
    """« 214 places, dont 6 PMR »."""
    p, n = len(plan["pmr"]), len(plan["pmr"]) + len(plan["sieges"])
    return pluriel(n, "place", "places") + (", dont %d PMR" % p if p else ", aucune PMR")
