# -*- coding: utf-8 -*-
"""Le tour : calcul des pièces tournées, sans Rhino. Tout est en mètres, l'axe est z, le pied est à z = 0.

Une pièce est une pile d'éléments, du bas vers le haut, comme un tourneur lit sa pièce. Un élément est un dictionnaire :

    t       son type (TYPES)                    h     sa hauteur
    d       son grand diamètre, ou son côté      d2    son second diamètre (gorge, col, haut d'un fût…)
    n       répétitions (perles, bagues)         ret   1 : retourné haut en bas
    decor   "", cannelures, godrons, torsade, ajouree, pans ; dn : leur nombre ; dp : profondeur (part du rayon) ; pas : pas de la torsade

    p = piece([de(0.18), {"t": "tore", "h": 0.02, "d": 0.045}, …], hauteur=0.92)
    p.contour     [(r, z)] le demi-profil, du bas vers le haut         p.elements  les éléments aux cotes finales
    p.message     ce qui s'est allongé ou resserré                     mailler(p)  [(sommets, faces)] fermés, en quadrilatères

Quand la hauteur change, seuls les éléments souples (SOUPLES : fûts, balustres, fuseaux, torsades) s'allongent. Bagues, perles et dés
gardent leur forme. Sources des termes : docs/generateur-profil.md.   Essai : python3 -B tools/test_tour.py
"""
from __future__ import division, print_function, absolute_import
import math

PI = math.pi
EPS = 1e-9
MINI = 0.0005               # rayon le plus fin : une pointe se ferme sur l'axe

# type -> (nom, champs réglables, ce que c'est)
TYPES = {
    "de": (u"Dé", "h d", u"partie laissée carrée, pour l'assemblage"),
    "socle": (u"Socle rond", "h d", u"cylindre court, base ou tête ronde"),
    "bague": (u"Bague", "h d n", u"anneau plat à bords adoucis"),
    "filet": (u"Filet", "h d", u"petite bande droite entre deux moulures"),
    "tore": (u"Tore", "h d n", u"anneau en demi-rond"),
    "quart": (u"Quart-de-rond", "h d d2", u"quart de rond bombé"),
    "conge": (u"Congé", "h d d2", u"quart de rond creux"),
    "gorge": (u"Gorge", "h d d2", u"creux en demi-rond"),
    "scotie": (u"Scotie", "h d d2", u"creux à deux rayons, le grand en bas"),
    "doucine": (u"Doucine", "h d d2", u"bombée en bas, creuse en haut"),
    "talon": (u"Talon", "h d d2", u"creux en bas, bombé en haut"),
    "perle": (u"Perle", "h d d2 n", u"boule ; répétée, elle fait un chapelet"),
    "olive": (u"Olive", "h d d2 n", u"perle allongée"),
    "poire": (u"Poire", "h d d2", u"panse du balustre, qui se resserre en col"),
    "fuseau": (u"Fuseau", "h d d2", u"renflé au milieu, fin aux deux bouts"),
    "fut": (u"Fût", "h d d2", u"droit, ou effilé si les deux diamètres diffèrent"),
    "renfle": (u"Fût renflé", "h d d2", u"fût légèrement bombé au tiers"),
    "bouton": (u"Bouton", "h d d2", u"boule qui termine la pièce"),
    "pointe": (u"Pointe", "h d", u"cône qui termine la pièce"),
}
ORDRE = ["de", "socle", "bague", "filet", "tore", "quart", "conge", "gorge", "scotie", "doucine", "talon", "perle", "olive", "poire", "fuseau",
         "fut", "renfle", "bouton", "pointe"]
SOUPLES = ("poire", "fuseau", "fut", "renfle")
FERMANTS = ("bouton", "pointe")
DECORS = [("", u"Lisse"), ("cannelures", u"Cannelures"), ("godrons", u"Godrons"), ("torsade", u"Torsade"), ("ajouree", u"Torsade ajourée"),
          ("pans", u"Pans")]
DECOR_DEFAUT = {"cannelures": (10, 0.24), "godrons": (10, 0.24), "torsade": (3, 0.34), "ajouree": (3, 0.36), "pans": (8, 0.0)}
FINESSES = {"silhouette": (16, 3), "intermediaire": (24, 5), "complet": (40, 8)}      # points du tour, points d'un quart de rond
H_MINI, SERRE_MINI = 0.001, 0.35     # un élément ne descend pas sous 1 mm, un fût pas sous 35 % de sa longueur


def element(t, h, d, d2=None, **k):
    e = {"t": t, "h": float(h), "d": float(d), "d2": float(d if d2 is None else d2), "n": 1, "ret": 0, "decor": "", "dn": 0, "dp": 0.0,
         "pas": 0.0}
    e.update(k)
    if e["decor"]:
        n, p = DECOR_DEFAUT[e["decor"]]
        e["dn"], e["dp"] = int(e["dn"] or n), float(e["dp"] or p)
        if e["decor"] in ("torsade", "ajouree") and not e["pas"]:
            e["pas"] = 5.0 * e["d"]
    return e


def normaliser(e):
    """Un élément lu d'un fichier ou d'une fenêtre, complété et ramené dans ses bornes. ValueError si le type est inconnu."""
    if e.get("t") not in TYPES:
        raise ValueError(u"élément inconnu : %s" % e.get("t"))
    k = dict((c, e[c]) for c in ("n", "ret", "decor", "dn", "dp", "pas") if e.get(c) is not None)
    if k.get("decor") not in DECOR_DEFAUT:
        k["decor"] = ""
    x = element(e["t"], max(H_MINI, float(e.get("h") or 0.02)), max(2 * MINI, float(e.get("d") or 0.04)), e.get("d2"), **k)
    x["d2"] = max(2 * MINI, x["d2"])
    x["n"] = min(40, max(1, int(x["n"])))
    if x["decor"]:
        x["dn"] = min(48, max(3 if x["decor"] == "pans" else 2, int(x["dn"])))
        x["dp"] = min(0.6, max(0.02, x["dp"])) if x["decor"] != "pans" else 0.0
        if x["pas"]:
            x["pas"] = max(0.4 * x["d"], x["pas"])
    return x


# ----------------------------------------------------------------------------
# Profil d'un élément : [(r, z)] de z = 0 à h
# ----------------------------------------------------------------------------
def _quart(r0, z0, r1, z1, n, creux):
    """Quart d'ellipse de (r0, z0) à (r1, z1). creux : la tangente est verticale au petit rayon et horizontale au grand, vue du dehors."""
    out = []
    for i in range(n + 1):
        a = PI / 2.0 * i / n
        vertical_au_depart = creux == (r0 < r1)
        if vertical_au_depart:
            u, v = 1.0 - math.cos(a), math.sin(a)
        else:
            u, v = math.sin(a), 1.0 - math.cos(a)
        out.append((r0 + (r1 - r0) * u, z0 + (z1 - z0) * v))
    return out


def lisser(pts, n):
    """Courbe douce par les points [(r, z)], z croissant, sans dépasser leurs valeurs (cubique monotone)."""
    m = len(pts)
    dz = [pts[i + 1][1] - pts[i][1] for i in range(m - 1)]
    p = [(pts[i + 1][0] - pts[i][0]) / dz[i] for i in range(m - 1)]
    t = [0.0] * m
    for i in range(1, m - 1):
        if p[i - 1] * p[i] > 0:
            a, b = 2 * dz[i] + dz[i - 1], dz[i] + 2 * dz[i - 1]
            t[i] = (a + b) / (a / p[i - 1] + b / p[i])
    t[0], t[-1] = pts[0][2] if len(pts[0]) > 2 else p[0], pts[-1][2] if len(pts[-1]) > 2 else p[-1]
    out = []
    for i in range(m - 1):
        k = max(2, int(round(n * dz[i] / (pts[-1][1] - pts[0][1]))))
        for j in range(k):
            s = j / float(k)
            a, b = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s
            c, d = -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
            out.append((a * pts[i][0] + b * dz[i] * t[i] + c * pts[i + 1][0] + d * dz[i] * t[i + 1], pts[i][1] + s * dz[i]))
    out.append((pts[-1][0], pts[-1][1]))
    return out


def _un(e, h, q):
    """Profil d'un seul motif de hauteur h ; q : points par quart de rond."""
    t, R, r = e["t"], e["d"] / 2.0, e["d2"] / 2.0
    if t in ("de", "socle", "filet"):
        return [(R, 0.0), (R, h)]
    if t == "fut":
        return [(R, 0.0), (r, h)]
    if t == "bague":
        a = min(0.22 * h, 0.3 * R)
        k = max(2, q // 2)
        return _quart(R - a, 0.0, R, a, k, False) + _quart(R, h - a, R - a, h, k, False)
    if t == "tore":
        b = min(h / 2.0, 0.85 * R)
        return _quart(R - b, 0.0, R, h / 2.0, q, False) + _quart(R, h / 2.0, R - b, h, q, False)[1:]
    if t == "quart":
        return _quart(R, 0.0, r, h, q, False)
    if t == "conge":
        return _quart(R, 0.0, r, h, q, True)
    if t == "gorge":
        r = min(r, R)
        return _quart(R, 0.0, r, h / 2.0, q, True) + _quart(r, h / 2.0, R, h, q, True)[1:]
    if t == "scotie":          # le fond du creux est aux deux tiers ; le grand rayon est en bas
        f = 0.82 * min(R, r)
        return _quart(R, 0.0, f, 0.66 * h, q, True) + _quart(f, 0.66 * h, r, h, max(2, q // 2 + 1), True)[1:]
    if t in ("doucine", "talon"):
        m = (R + r) / 2.0
        bas_bombe = t == "doucine"
        return _quart(R, 0.0, m, h / 2.0, q, not bas_bombe) + _quart(m, h / 2.0, r, h, q, bas_bombe)[1:]
    if t in ("perle", "olive"):
        r = min(r, 0.95 * R)
        a0 = math.asin(min(0.999, r / R))
        c0 = math.cos(a0)
        return [(R * math.sin(a0 + (PI - 2 * a0) * i / (2.0 * q)), h / 2.0 - h / 2.0 * math.cos(a0 + (PI - 2 * a0) * i / (2.0 * q)) / c0)
                for i in range(2 * q + 1)]
    if t == "poire":           # panse au quart, col aux quatre cinquièmes, évasé vers le haut
        r = min(r, 0.95 * R)
        return lisser([(max(0.62 * R, r), 0.0, 2.2 * R / h), (R, 0.24 * h), (r, 0.86 * h), (min(R, 1.22 * r), h, 1.6 * r / h)], 5 * q)
    if t == "fuseau":
        r = min(r, R)
        return lisser([(r, 0.0, 0.0), (R, 0.5 * h), (r, h, 0.0)], 5 * q)
    if t == "renfle":
        return [(R + (r - R) * s ** 1.8 + 0.045 * R * math.sin(PI * min(1.0, 1.35 * s)) * (1 - s), h * s)
                for s in [i / (3.0 * q) for i in range(3 * q + 1)]]
    if t == "bouton":
        r = min(r, 0.95 * R)
        a0 = math.asin(min(0.999, r / R))
        c0 = math.cos(a0)
        k = 2 * q
        a = [a0 + (PI - a0) * i / float(k) for i in range(k + 1)]
        return [(max(MINI, R * math.sin(x)), h * (c0 - math.cos(x)) / (c0 + 1.0)) for x in a]
    if t == "pointe":
        return [(R, 0.0), (MINI, h)]
    raise ValueError(t)


def profil_element(e, h, q):
    """[(r, z)] d'un élément, répété n fois, retourné au besoin."""
    n = e["n"] if "n" in TYPES[e["t"]][1].split() else 1
    un = _un(e, h / n, q)
    if e["decor"]:             # un décor demande des points sur toute la hauteur
        un = _densifier(un, _finesse_z(e, h, q))
    if e["ret"] and e["t"] not in FERMANTS:
        un = [(r, h / n - z) for r, z in reversed(un)]
    out = []
    for i in range(n):
        for r, z in un:
            p = (r, z + i * h / n)
            if not out or abs(out[-1][0] - p[0]) > 1e-7 or abs(out[-1][1] - p[1]) > 1e-7:
                out.append(p)
    return out


def _finesse_z(e, h, q):
    if e["decor"] in ("torsade", "ajouree"):
        return min(h / 4.0, e["pas"] / (5.0 * q))
    return h / (3.0 * q) if e["decor"] != "pans" else h


def _densifier(pts, dz):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        k = max(1, int(math.ceil((b[1] - a[1]) / dz - 1e-9))) if dz > EPS else 1
        k = min(k, 400)
        out += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
    return out


# ----------------------------------------------------------------------------
# La pièce
# ----------------------------------------------------------------------------
class Piece(object):
    """elements : aux cotes finales, avec "z" ; contour : [(r, z)] ; message : ce que la hauteur demandée a changé."""
    def __init__(self, elements, message, q):
        self.elements, self.message, self.q = elements, message, q
        self.contour = []
        for e in elements:
            for r, z in profil_element(e, e["h"], q):
                p = (r, z + e["z"])
                if not self.contour or abs(self.contour[-1][0] - p[0]) > 1e-7 or abs(self.contour[-1][1] - p[1]) > 1e-7:
                    self.contour.append(p)

    hauteur = property(lambda s: s.elements[-1]["z"] + s.elements[-1]["h"])
    large = property(lambda s: max(max(e["d"], e["d2"]) for e in s.elements))


def etager(elements, hauteur=None):
    """Éléments portés à la hauteur voulue. Rend (éléments avec "z", message)."""
    out = [dict(normaliser(e)) for e in elements]
    if not out:
        raise ValueError(u"la pièce est vide : ajouter au moins un élément.")
    total = sum(e["h"] for e in out)
    message = u""
    if hauteur and abs(hauteur - total) > 1e-6:
        souples = [e for e in out if e["t"] in SOUPLES]
        s = sum(e["h"] for e in souples)
        reste = hauteur - (total - s)
        if souples and reste >= SERRE_MINI * s:
            k = reste / s
            for e in souples:
                e["h"] *= k
            noms = u", ".join(sorted(set(TYPES[e["t"]][0].lower() for e in souples)))
            message = u"%s : %s de %s. Dés, bagues et perles gardent leur forme." % (
                noms[:1].upper() + noms[1:], u"allongé" if k > 1 else u"raccourci", _cm(abs(hauteur - total)))
        else:                  # rien à allonger, ou fût trop court : tout change ensemble, en hauteur
            k = hauteur / total
            for e in out:
                e["h"] *= k
            message = (u"Hauteur trop faible pour ce modèle" if souples else u"Aucun fût dans cette pièce") + \
                u" : tous les éléments sont %s ensemble (%d %%)." % (u"allongés" if k > 1 else u"tassés", int(round(100 * k)))
    z = 0.0
    for e in out:
        e["z"] = z
        z += e["h"]
    return out, message


def _cm(x):
    return (u"%.1f" % (100.0 * x)).replace(u".0", u"").replace(u".", u",") + u" cm"


def symetrique(elements):
    """Le bas recopié en haut, retourné ; le dernier élément du bas est au milieu et n'est pas doublé."""
    haut = []
    for e in reversed(elements[:-1]):
        if e["t"] in FERMANTS:
            continue
        haut.append(dict(e, ret=0 if e.get("ret") else 1))
    return list(elements) + haut


BOUTS = [("modele", u"Du modèle"), ("carree", u"Carrée"), ("ronde", u"Ronde"), ("aucune", u"Aucune")]


def bouts(elements, base="modele", tete="modele", cote=None, h_base=None, h_tete=None):
    """Base et tête de la pièce, réglées à part : dé carré, socle rond, ou rien. cote : côté du dé (défaut : le plus large)."""
    out = [dict(e) for e in elements]
    large = cote or max(max(e["d"], e.get("d2") or 0) for e in out)
    for ou, quoi, h in (("bas", base, h_base), ("haut", tete, h_tete)):
        i = 0 if ou == "bas" else -1
        if quoi == "modele":
            if h and out[i]["t"] in ("de", "socle"):
                out[i]["h"] = h
            continue
        present = out[i]["t"] in ("de", "socle")
        ancien = out.pop(i) if present and len(out) > 1 else None
        if quoi == "aucune" or out[i]["t"] in FERMANTS:
            continue
        neuf = element("de" if quoi == "carree" else "socle", h or (ancien["h"] if ancien else 0.10), ancien["d"] if ancien else large)
        out.insert(0 if ou == "bas" else len(out), neuf)
    return out


def grossir(elements, k):
    """Diamètres multipliés par k : c'est la section brute qui change, pas les hauteurs."""
    return [dict(e, d=e["d"] * k, d2=(e.get("d2") or e["d"]) * k, pas=(e.get("pas") or 0.0) * k) for e in elements]


def piece(elements, hauteur=None, finesse="complet"):
    es, m = etager(elements, hauteur)
    return Piece(es, m, FINESSES[finesse][1])


def depuis_profil(points, hauteur=None, finesse="complet"):
    """Pièce ronde d'après un demi-profil dessiné : [(r, z)] du bas vers le haut (voir lire_profil)."""
    p = Piece.__new__(Piece)
    z0 = points[0][1]
    H = points[-1][1] - z0
    k = hauteur / H if hauteur else 1.0
    p.contour = [(max(MINI, r), (z - z0) * k) for r, z in points]
    d = 2 * max(r for r, _z in p.contour)
    p.elements = [dict(element("fut", H * k, d), z=0.0, libre=1)]
    p.message = u"Hauteur du dessin changée : tout le profil est étiré (%d %%)." % int(round(100 * k)) if abs(k - 1) > 1e-4 else u""
    p.q = FINESSES[finesse][1]
    return p


def lire_profil(points):
    """Points d'une courbe dessinée, [(écart à l'axe, hauteur)] dans l'ordre du tracé -> ([(r, z)] du bas vers le haut, None) ou
    (None, refus). Une contre-dépouille (le profil redescend) est admise en creux seulement si elle ne revient pas sur elle-même."""
    pts = [(float(a), float(b)) for a, b in points]
    if len(pts) < 2:
        return None, u"la courbe est trop courte."
    if pts[0][1] > pts[-1][1]:
        pts.reverse()
    if min(r for r, _z in pts) < -1e-6:
        return None, u"la courbe traverse l'axe : la dessiner d'un seul côté."
    if pts[-1][1] - pts[0][1] < 0.005:
        return None, u"le profil doit monter d'au moins 5 mm entre ses deux bouts."
    bas, haut = min(z for _r, z in pts), max(z for _r, z in pts)
    if bas < pts[0][1] - 1e-6 or haut > pts[-1][1] + 1e-6:
        return None, u"le profil doit commencer à son point le plus bas et finir au plus haut."
    if se_croise(pts):
        return None, u"la courbe se croise."
    if max(r for r, _z in pts) < 0.001:
        return None, u"le profil est collé à l'axe."
    return pts, None


def se_croise(pts):
    """Vrai si la polyligne plane se coupe (segments non voisins)."""
    n = len(pts) - 1
    for i in range(n):
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        for j in range(i + 2, n):
            (cx, cy), (dx, dy) = pts[j], pts[j + 1]
            if max(ax, bx) < min(cx, dx) or max(cx, dx) < min(ax, bx) or max(ay, by) < min(cy, dy) or max(cy, dy) < min(ay, by):
                continue
            o = lambda px, py, qx, qy, rx, ry: (qx - px) * (ry - py) - (qy - py) * (rx - px)
            if o(ax, ay, bx, by, cx, cy) * o(ax, ay, bx, by, dx, dy) < -1e-18 and o(cx, cy, dx, dy, ax, ay) * o(cx, cy, dx, dy, bx, by) < -1e-18:
                return True
    return False


# ----------------------------------------------------------------------------
# Maillage : une grille de rangs autour de l'axe
# ----------------------------------------------------------------------------
def _ppcm(a, b):
    x, y = a, b
    while y:
        x, y = y, x % y
    return a * b // x


def tours(elements, finesse="complet"):
    """Nombre de points du tour : passe par les angles d'un dé et par les arêtes de chaque décor."""
    base = FINESSES[finesse][0]
    n = 8
    veut = base
    for e in elements:
        if e["decor"]:
            pas = {"cannelures": 6, "godrons": 4, "torsade": 6, "ajouree": 2, "pans": 1}[e["decor"]]
            m = _ppcm(n, e["dn"] * (pas if finesse == "complet" else max(1, pas - 2)))
            if m <= 192:
                n = m
            else:
                n = _ppcm(8, n)
    return n * int(math.ceil(veut / float(n)))


def carre(a, t):
    """Rayon d'un carré de demi-côté a dans la direction t."""
    return a / max(abs(math.cos(t)), abs(math.sin(t)))


def polygone(R, n, t):
    """Rayon d'un polygone régulier inscrit dans le cercle R, un sommet en t = 0."""
    s = 2 * PI / n
    u = (t % s) - s / 2.0
    return R * math.cos(s / 2.0) / math.cos(u)


def relief(e, r, z, t):
    """Rayon décoré au point (angle t, hauteur z dans l'élément)."""
    d, n, p = e["decor"], e["dn"], e["dp"]
    if d == "pans":
        return polygone(r, n, t + (PI / 4.0 if n == 4 else 0.0))
    if d in ("cannelures", "godrons"):
        bord = min(0.12 * e["h"], 1.2 * r)          # le décor s'arrête avant les bouts, en arrondi
        s = min(1.0, max(0.0, min(z, e["h"] - z) / bord)) if bord > EPS else 1.0
        f = math.sqrt(max(0.0, 1.0 - (1.0 - s) ** 2))
        u = (t * n / (2 * PI)) % 1.0
        if d == "cannelures":
            c = 1.0 / 6.0                            # listel entre deux cannelures
            x = (u - c / 2.0) / (1.0 - c)
            return r * (1.0 - p * f * math.sqrt(max(0.0, 1.0 - (2 * x - 1) ** 2))) if 0.0 < x < 1.0 else r
        return r * (1.0 - p * f * (1.0 - math.sqrt(max(0.0, 1.0 - 0.96 * (2 * u - 1) ** 2))))
    if d == "torsade":
        bord = min(0.10 * e["h"], 1.0 * r)
        s = min(1.0, max(0.0, min(z, e["h"] - z) / bord)) if bord > EPS else 1.0
        f = s * s * (3 - 2 * s)
        u = ((t - _sens(e) * 2 * PI * z / e["pas"]) * n / (2 * PI)) % 1.0
        return r * (1.0 - p * f * (1.0 - math.sqrt(max(0.0, 1.0 - 0.92 * (2 * u - 1) ** 2))))
    return r


def _sens(e):
    return -1.0 if e["ret"] else 1.0


def epaulement(e, voisin):
    """Hauteur que prend, au bout d'un dé, le passage du carré au rond : le tour n'enlève que les angles."""
    a = e["d"] / 2.0
    return min(0.42 * (math.sqrt(2.0) - 1.0) * 2 * a, 0.35 * e["h"]) if voisin is not None and voisin["t"] != "de" else 0.0


def _rangs_de(e, bas, haut, th, q):
    """Rangs d'un dé : ses angles sont abattus en arrondi là où il touche une partie ronde."""
    a, h = e["d"] / 2.0, e["h"]
    eb, eh = epaulement(e, bas), epaulement(e, haut)
    w = a * (math.sqrt(2.0) - 1.0)
    R = [carre(a, t) for t in th]
    chute = lambda r, H: H * (1.0 - math.sqrt(max(0.0, 1.0 - min(1.0, (r - a) / w) ** 2)))      # nul au rond inscrit, H à l'angle
    out = []
    k = max(2, q // 2)
    if eb:
        for i in range(k):
            f = i / float(k)
            out.append([(a + (r - a) * f, chute(a + (r - a) * f, eb)) for r in R])
    out.append([(r, chute(r, eb) if eb else 0.0) for r in R])
    out.append([(r, h - (chute(r, eh) if eh else 0.0)) for r in R])
    if eh:
        for i in range(k - 1, -1, -1):
            f = i / float(k)
            out.append([(a + (r - a) * f, h - chute(a + (r - a) * f, eh)) for r in R])
    return out


def _fermer(rangs, angles):
    """(sommets, faces) d'une pile de rangs [[(r, z)]], fermée aux deux bouts par des quadrilatères sur l'axe."""
    n = len(rangs[0])
    S, F = [], []
    for g, T in zip(rangs, angles):
        S += [(r * math.cos(t), r * math.sin(t), z) for (r, z), t in zip(g, T)]
    for i in range(len(rangs) - 1):
        for j in range(n):
            k = (j + 1) % n
            F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    for i, sens in ((0, 1), (len(rangs) - 1, 0)):
        c = len(S)
        S.append((0.0, 0.0, sum(z for _r, z in rangs[i]) / n))
        for j in range(0, n, 2):
            f = (c, i * n + j, i * n + (j + 1) % n, i * n + (j + 2) % n)
            F.append(tuple(reversed(f)) if sens else f)
    return S, F


def souder(S, F):
    """Sommets confondus réunis : un quadrilatère écrasé devient un triangle, un triangle écrasé disparaît. Le morceau reste fermé."""
    vus, S2, ou = {}, [], []
    for q in S:
        k = tuple(int(round(v * 1e7)) for v in q)
        if k not in vus:
            vus[k] = len(S2)
            S2.append(q)
        ou.append(vus[k])
    F2 = []
    for f in F:
        g = []
        for i in f:
            if ou[i] not in g:
                g.append(ou[i])
        if len(g) > 2:
            F2.append(tuple(g))
    return S2, F2


def mailler(p, finesse="complet"):
    return [souder(S, F) for S, F in _mailler(p, finesse)]


def _mailler(p, finesse):
    """[(sommets, faces)] de la pièce, chaque morceau fermé, faces tournées vers le dehors. Une torsade ajourée coupe la pièce en
    morceaux : ses brins sont à part."""
    es = p.elements
    if es[0].get("libre"):
        n = FINESSES[finesse][0]
        th = [2 * PI * j / n for j in range(n)]
        return [_fermer([[(r, z)] * n for r, z in p.contour], [th] * len(p.contour))]
    n = tours(es, finesse)
    base = [2 * PI * j / n for j in range(n)]
    out, rangs, angles = [], [], []
    tourne = 0.0

    def clore():
        if len(rangs) > 1:
            out.append(_fermer(list(rangs), list(angles)))
        del rangs[:], angles[:]

    def ajouter(g, T):
        if rangs and all(abs(a[0] - b[0]) < 1e-7 and abs(a[1] - b[1]) < 1e-7 for a, b in zip(rangs[-1], g)):
            return
        rangs.append(g)
        angles.append(T)

    for i, e in enumerate(es):
        z0 = e["z"]
        if e["decor"] == "ajouree":
            clore()
            out += brins(e, finesse, p.q)
            continue
        if e["t"] == "de":
            T = [t + tourne for t in base]
            voisin = lambda j: es[j] if 0 <= j < len(es) else None
            for g in _rangs_de(e, voisin(i - 1), voisin(i + 1), T, p.q):
                ajouter([(r, z + z0) for r, z in g], T)
            continue
        vis = 0.0
        if e["decor"] == "torsade":     # la grille tourne avec les brins ; à la fin, elle est décalée d'un nombre entier de points
            s = 2 * PI / n
            vis = max(1, int(round(2 * PI * e["h"] / e["pas"] / s))) * s
            e = dict(e, pas=2 * PI * e["h"] / vis)
        for r, z in profil_element(e, e["h"], p.q):
            T = [t + tourne + _sens(e) * vis * z / e["h"] for t in base] if vis else [t + tourne for t in base]
            g = [(relief(e, r, z, t - tourne), z + z0) for t in T] if e["decor"] else [(r, z + z0)] * n
            ajouter(g, T)
        tourne += _sens(e) * vis
    clore()
    return out


def brins(e, finesse, q):
    """Brins d'une torsade ajourée : des fils ronds en hélice, chacun fermé, qui se rejoignent aux deux bouts."""
    n, h = e["dn"], e["h"]
    cotes = {"silhouette": 6, "intermediaire": 8, "complet": 10}[finesse]
    prof = profil_element(dict(e, decor=""), h, q)
    pas = min(h / 6.0, e["pas"] / (3.0 * q))
    pts = _densifier(prof, pas)
    out = []
    for b in range(n):
        axe, ray = [], []
        for r, z in pts:
            s = min(1.0, min(z, h - z) / min(0.12 * h, 1.4 * r))
            f = s * s * (3 - 2 * s)
            rb = r * min(e["dp"], 0.92 / n + 0.06)               # rayon d'un brin
            ra = (r - rb) * (0.42 + 0.58 * f)                     # il part près de l'axe
            t = 2 * PI * b / n + _sens(e) * 2 * PI * z / e["pas"]
            axe.append((ra * math.cos(t), ra * math.sin(t), z + e["z"]))
            ray.append(rb)
        out.append(balayer_rond(axe, ray, cotes))
    return out


def balayer_rond(axe, rayons, cotes=8, plats=True):
    """Tube fermé le long de points. plats : ses deux bouts sont coupés à l'horizontale (posés sur la pièce voisine)."""
    m = len(axe)
    sub = lambda a, b: tuple(x - y for x, y in zip(a, b))
    norme = lambda v: math.sqrt(sum(x * x for x in v)) or 1.0
    unit = lambda v: tuple(x / norme(v) for x in v)
    vec = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    S, F = [], []
    u = None
    for i in range(m):
        t = unit(sub(axe[min(m - 1, i + 1)], axe[max(0, i - 1)]))
        if plats and i in (0, m - 1):
            t = (0.0, 0.0, 1.0 if t[2] >= 0 else -1.0)
        if u is None:
            u = unit(vec(t, (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0)))
        d = sum(a * b for a, b in zip(u, t))
        u = unit(tuple(a - d * b for a, b in zip(u, t)))
        v = vec(t, u)
        r = rayons[i] if hasattr(rayons, "__len__") else rayons
        for j in range(cotes):
            a = 2 * PI * j / cotes
            S.append(tuple(p + r * (math.cos(a) * x + math.sin(a) * y) for p, x, y in zip(axe[i], u, v)))
    for i in range(m - 1):
        for j in range(cotes):
            k = (j + 1) % cotes
            F.append((i * cotes + j, i * cotes + k, (i + 1) * cotes + k, (i + 1) * cotes + j))
    for i, sens in ((0, 1), (m - 1, 0)):
        c = len(S)
        S.append(tuple(axe[i]))
        for j in range(0, cotes, 2):
            f = (c, i * cotes + j, i * cotes + (j + 1) % cotes, i * cotes + (j + 2) % cotes)
            F.append(tuple(reversed(f)) if sens else f)
    return S, F


# ----------------------------------------------------------------------------
# Contrôles, communs aux essais
# ----------------------------------------------------------------------------
def volume(S, F):
    v = 0.0
    for f in F:
        a = S[f[0]]
        for i in range(1, len(f) - 1):
            b, c = S[f[i]], S[f[i + 1]]
            v += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    return v


def aretes_libres(F):
    """Arêtes qui ne servent pas exactement une fois dans chaque sens : 0 pour un morceau fermé et bien orienté."""
    d = {}
    for f in F:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            d[(a, b)] = d.get((a, b), 0) + 1
    return sum(1 for (a, b), n in d.items() if n != 1 or d.get((b, a)) != 1)


# ----------------------------------------------------------------------------
# Profil d'extrusion : corniche, moulure, plinthe
# ----------------------------------------------------------------------------
def profil_extrude(p, dos=0.006):
    """Contour fermé [(saillie, hauteur)] tiré du demi-profil : dos plat en x = 0, contre le support. dos : épaisseur laissée derrière
    le point le plus creux. Une partie carrée compte pour sa face."""
    creux = min(r for r, _z in p.contour if r > 2 * MINI)
    pts = [(max(0.0, r - creux) + dos, z) for r, z in p.contour]
    out = [(0.0, pts[0][1])]
    for q in pts + [(0.0, pts[-1][1])]:
        if abs(q[0] - out[-1][0]) > 1e-7 or abs(q[1] - out[-1][1]) > 1e-7:
            out.append(q)
    return out


def profil_mur(p):
    """Contour fermé [(saillie, hauteur)] d'une moulure : le demi-diamètre de chaque élément est sa saillie, le mur est en x = 0."""
    out = [(0.0, p.contour[0][1])]
    for q in p.contour + [(0.0, p.contour[-1][1])]:
        if abs(q[0] - out[-1][0]) > 1e-7 or abs(q[1] - out[-1][1]) > 1e-7:
            out.append(q)
    return out


def prisme(profil, L):
    """(sommets, faces) d'une moulure de longueur L (x le long du mur, y la saillie, z la hauteur), tout en quadrilatères : chaque segment du profil
    est relié au mur à la même hauteur. Le profil de profil_mur ne doit pas redescendre."""
    q = profil[1:-1]
    n = len(q)
    S = [(x, y, z) for x in (0.0, L) for y, z in q] + [(x, 0.0, z) for x in (0.0, L) for _y, z in q]      # nez en x = 0 et L, puis mur
    F = []
    for i in range(n - 1):
        a, b, m, o = i, i + 1, 2 * n + i, 2 * n + i + 1
        F += [(a, b, b + n, a + n), (m, m + n, o + n, o), (a, m, o, b), (a + n, b + n, o + n, m + n)]
    F += [(0, n, 3 * n, 2 * n), (n - 1, 3 * n - 1, 4 * n - 1, 2 * n - 1)]                                   # dessous et dessus
    S, F = souder(S, F)
    return (S, F) if volume(S, F) > 0 else (S, [tuple(reversed(f)) for f in F])


# ----------------------------------------------------------------------------
# Modèles déjà faits, dessinés pour Curiosity. Section brute 45 à 60 mm pour un balustre, 90 cm de haut.
# ----------------------------------------------------------------------------
_e = element
D = 0.050


def _modeles():
    c = D
    return [
        ("poire", u"Balustre à poire", [
            _e("de", .16, c), _e("filet", .006, .040), _e("tore", .018, .048), _e("filet", .005, .030), _e("scotie", .022, .036, .028),
            _e("poire", .43, .048, .021), _e("filet", .005, .030), _e("tore", .014, .036), _e("conge", .018, .026, .040),
            _e("de", .22, c)]),
        ("double", u"Double poire", symetrique([
            _e("de", .15, c), _e("filet", .005, .034), _e("tore", .015, .046), _e("filet", .005, .030), _e("poire", .24, .047, .020),
            _e("bague", .020, .038)])),
        ("effile", u"Fût effilé à bagues", [
            _e("de", .20, c), _e("filet", .006, .036), _e("bague", .010, .046), _e("gorge", .012, .036, .028), _e("tore", .016, .044),
            _e("filet", .005, .034), _e("fut", .44, .038, .023), _e("tore", .010, .032, n=2), _e("filet", .006, .026), _e("de", .16, c)]),
        ("chapelet", u"Chapelet de perles", [
            _e("socle", .012, .044), _e("perle", .760, .044, .018, n=19), _e("socle", .012, .044)]),
        ("colonnette", u"Colonnette cannelée", [
            _e("de", .14, c), _e("tore", .016, .050), _e("scotie", .014, .044, .038), _e("tore", .010, .044),
            _e("fut", .50, .038, .032, decor="cannelures", dn=10), _e("tore", .008, .038), _e("filet", .010, .032),
            _e("quart", .014, .034, .048), _e("de", .16, c)]),
        ("torsade", u"Torsade", [
            _e("de", .16, c), _e("filet", .006, .034), _e("tore", .016, .046), _e("filet", .005, .034),
            _e("fut", .50, .044, .044, decor="torsade", dn=2, dp=.42, pas=.16), _e("filet", .005, .034), _e("tore", .016, .046),
            _e("filet", .006, .034), _e("de", .16, c)]),
        ("ajouree", u"Torsade ajourée", [
            _e("de", .16, .056), _e("tore", .016, .050), _e("socle", .010, .042),
            _e("fut", .50, .052, .052, decor="ajouree", dn=3, pas=.24), _e("socle", .010, .042), _e("tore", .016, .050), _e("de", .16, .056)]),
        ("fuseaux", u"Fuseaux et bagues", symetrique([
            _e("de", .13, c), _e("filet", .005, .030), _e("tore", .012, .042), _e("fuseau", .20, .042, .018), _e("tore", .010, .034),
            _e("bague", .012, .046), _e("tore", .010, .034), _e("olive", .070, .044, .018)])),
        ("rond", u"Bouts ronds, sans dé", [
            _e("socle", .020, .046), _e("conge", .020, .046, .024), _e("tore", .010, .030), _e("renfle", .60, .036, .024),
            _e("tore", .010, .030), _e("bague", .008, .038), _e("tore", .010, .030), _e("fut", .14, .022, .026)]),
        ("pans", u"Fût à huit pans", [
            _e("de", .17, c), _e("talon", .022, .049, .034), _e("fut", .46, .046, .030, decor="pans", dn=8), _e("tore", .012, .038),
            _e("gorge", .010, .036, .028), _e("bague", .010, .044), _e("de", .18, c)]),
        ("godrons", u"Panse à godrons", [
            _e("de", .15, c), _e("filet", .006, .034), _e("tore", .014, .044), _e("filet", .005, .026),
            _e("olive", .15, .050, .022, decor="godrons", dn=10, dp=.22), _e("tore", .012, .032), _e("fut", .34, .027, .021),
            _e("tore", .010, .030), _e("bague", .010, .040), _e("de", .20, c)]),
        ("poteau", u"Poteau à bouton", [
            _e("de", .30, .090), _e("tore", .022, .086), _e("scotie", .024, .076, .062), _e("poire", .40, .084, .044),
            _e("tore", .016, .060), _e("de", .16, .090), _e("doucine", .022, .088, .044), _e("filet", .010, .040), _e("bouton", .078, .082, .040)]),
        ("table", u"Pied de table à poire", [
            _e("socle", .012, .036), _e("olive", .045, .052, .030), _e("tore", .012, .044),
            _e("scotie", .024, .044, .038), _e("tore", .014, .054), _e("poire", .34, .074, .036), _e("filet", .006, .044),
            _e("tore", .018, .058), _e("conge", .016, .044, .066), _e("de", .13, .075)]),
        ("table_fuselee", u"Pied de table fuselé cannelé", [
            _e("socle", .010, .026), _e("tore", .014, .036), _e("filet", .005, .026), _e("fut", .50, .030, .054, decor="cannelures", dn=10),
            _e("filet", .006, .048), _e("bague", .012, .064), _e("gorge", .014, .058, .046), _e("tore", .012, .060), _e("de", .11, .066)]),
        ("corniche", u"Profil de corniche", [
            _e("filet", .012, .020), _e("quart", .024, .026, .070), _e("filet", .008, .076), _e("conge", .038, .080, .160),
            _e("filet", .006, .164), _e("talon", .040, .168, .236), _e("filet", .014, .244)]),
    ]


MODELES = _modeles()
NOMS = dict((c, n) for c, n, _x in MODELES)


def _moulures():
    """Moulures : ici d et d2 valent deux fois la saillie, comptée depuis le mur."""
    m = lambda t, h, a, b=None: _e(t, h, 2 * a, 2 * (a if b is None else b))
    corniche = [e for c, _n, es in MODELES if c == "corniche" for e in es]
    recul = min(min(e["d"], e["d2"]) for e in corniche) - 0.012
    return [
        ("m_corniche", u"Corniche", [dict(e, d=e["d"] - recul, d2=e["d2"] - recul) for e in corniche]),
        ("m_corniche_simple", u"Petite corniche", [m("filet", .008, .008), m("conge", .045, .012, .055), m("filet", .006, .060), m("quart", .014, .074, .062),
                                                   m("filet", .008, .078)]),
        ("m_cimaise", u"Cimaise", [m("filet", .006, .008), m("talon", .018, .010, .022), m("tore", .016, .030), m("talon", .018, .022, .010), m("filet", .006, .008)]),
        ("m_plinthe", u"Plinthe", [m("filet", .095, .016), m("filet", .004, .012), m("doucine", .024, .015, .005), m("filet", .004, .005)]),
        ("m_encadrement", u"Architrave", [m("filet", .035, .014), m("filet", .030, .020), m("talon", .018, .022, .036), m("filet", .010, .038)]),
    ]


MOULURES = _moulures()
NOMS.update((c, n) for c, n, _x in MOULURES)


def modele(cle):
    for c, _n, es in MODELES + MOULURES:
        if c == cle:
            return [dict(e) for e in es]
    raise ValueError(u"modèle inconnu : %s" % cle)
