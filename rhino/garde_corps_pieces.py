# -*- coding: utf-8 -*-
"""Pièces d'un garde-corps allégées avant d'être converties en géométrie Rhino. Python pur, sans Rhino.

GDL décrit un rond par un polygone de 36 côtés. Converti tel quel, un poteau rond devient 36 bandes planes très étroites,
que le maillage de rendu recoupe en travers tous les deux à trois centimètres : plus de mille faces par barreau.
    alleger(forme)   la même forme : tube rond droit -> cylindre, tube rond coudé -> ses sections (voir coudes),
                     demi-cercle tourné -> sphère, contour d'un tube simplifié à TOLERANCE près
    cle(forme)       ce qui distingue une forme, sa position mise à part ; deux ornements identiques, même clé
Les formes sont celles de gdl/scene.py ; aucune n'est modifiée, alleger() en rend une nouvelle ou la forme reçue."""
from __future__ import division, print_function, absolute_import
import math

TOLERANCE = 1e-4      # écart (m) admis en simplifiant un contour : un dixième de millimètre
COTES_ROND = 12       # à partir de ce nombre de côtés, un polygone régulier est un rond


# ----------------------------------------------------------------------------
# Reconnaître les ronds
# ----------------------------------------------------------------------------
def rond(contour):
    """(cx, cy, r) si le contour est un polygone régulier d'au moins COTES_ROND côtés, sinon None."""
    pts = _ouvert(contour)
    n = len(pts)
    if n < COTES_ROND:
        return None
    cx, cy = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    r = math.hypot(pts[0][0] - cx, pts[0][1] - cy)
    if r < 1e-9 or any(abs(math.hypot(p[0] - cx, p[1] - cy) - r) > 1e-3 * r for p in pts):
        return None
    cote = 2.0 * r * math.sin(math.pi / n)
    if any(abs(math.hypot(a[0] - b[0], a[1] - b[1]) - cote) > 0.02 * cote for a, b in zip(pts, pts[1:] + pts[:1])):
        return None
    return cx, cy, r


def demi_rond(contour):
    """(cx, r) si le contour est un demi-cercle dont le diamètre est sur l'axe x (profil d'une boule tournée)."""
    pts = _ouvert(contour)
    if len(pts) < COTES_ROND // 2 + 1 or abs(pts[0][1]) > 1e-9 or abs(pts[-1][1]) > 1e-9:
        return None
    cx, r = (pts[0][0] + pts[-1][0]) / 2.0, abs(pts[0][0] - pts[-1][0]) / 2.0
    if r < 1e-9 or any(abs(math.hypot(p[0] - cx, p[1]) - r) > 1e-3 * r for p in pts):
        return None
    cote = 2.0 * r * math.sin(math.pi / 2.0 / (len(pts) - 1))
    if any(abs(math.hypot(a[0] - b[0], a[1] - b[1]) - cote) > 0.02 * cote for a, b in zip(pts, pts[1:])):
        return None
    return cx, r


def _ouvert(contour):
    pts = [(float(p[0]), float(p[1])) for p in contour]
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-9:
        pts.pop()
    return pts


# ----------------------------------------------------------------------------
# Matrices (tuples de 16 nombres, ligne par ligne, comme gdl/matrix.py)
# ----------------------------------------------------------------------------
def _mul(a, b):
    return tuple(sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4))


def _echelles(m):
    return [math.sqrt(m[c] ** 2 + m[4 + c] ** 2 + m[8 + c] ** 2) for c in range(3)]


def _semblable(m):
    """La matrice ne déforme pas : un rond reste un rond."""
    e = _echelles(m)
    if min(e) < 1e-9 or max(e) - min(e) > 1e-6 * max(e):
        return False
    return all(abs(m[a] * m[b] + m[4 + a] * m[4 + b] + m[8 + a] * m[8 + b]) < 1e-6 * e[0] ** 2
               for a, b in ((0, 1), (0, 2), (1, 2)))


def _repere_tube(p, q):
    """Repère du profil d'un tube droit de p à q, comme gdl_scene._frame_at : (X, Y, axe, longueur)."""
    v = [q[i] - p[i] for i in range(3)]
    L = math.sqrt(sum(c * c for c in v))
    t = [c / L for c in v]
    croix = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    if abs(t[2]) > 0.999:
        x = [1.0, 0.0, 0.0]
    else:
        y = [-t[0] * t[2], -t[1] * t[2], 1.0 - t[2] * t[2]]
        n = math.sqrt(sum(c * c for c in y))
        x = croix([c / n for c in y], t)
    d = sum(x[i] * t[i] for i in range(3))
    x = [x[i] - d * t[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in x))
    x = [c / n for c in x]
    return x, croix(t, x), t, L


# ----------------------------------------------------------------------------
# Allègement
# ----------------------------------------------------------------------------
def simplifier(contour, tol):
    """Contour fermé dont les sommets écartés de moins de tol de la ligne sont retirés (Douglas-Peucker)."""
    pts = _ouvert(contour)
    if len(pts) < 5 or tol <= 0:
        return list(contour)
    # deux points toujours gardés : le premier et le plus éloigné de lui
    loin = max(range(len(pts)), key=lambda i: (pts[i][0] - pts[0][0]) ** 2 + (pts[i][1] - pts[0][1]) ** 2)
    out = _dp(pts[:loin + 1], tol)[:-1] + _dp(pts[loin:] + pts[:1], tol)[:-1]
    return out if len(out) >= 3 else list(contour)


def _dp(pts, tol):
    garder, pile = set([0, len(pts) - 1]), [(0, len(pts) - 1)]
    while pile:
        i, j = pile.pop()
        a, b = pts[i], pts[j]
        ux, uy = b[0] - a[0], b[1] - a[1]
        L2 = ux * ux + uy * uy
        pire, k = tol, None
        for n in range(i + 1, j):
            wx, wy = pts[n][0] - a[0], pts[n][1] - a[1]
            t = max(0.0, min(1.0, (wx * ux + wy * uy) / L2)) if L2 > 0 else 0.0
            d = math.hypot(wx - t * ux, wy - t * uy)
            if d > pire:
                pire, k = d, n
        if k is not None:
            garder.add(k)
            pile += [(i, k), (k, j)]
    return [pts[n] for n in sorted(garder)]


def _copie(s, **neuf):
    d = dict((n, getattr(s, n)) for n in ("kind", "matrix", "material", "pen", "params", "contours", "cuts", "source"))
    d.update(neuf)
    return type(s)(**d)


def _chemin(s):
    """Points utiles du tracé d'un TUBE (le premier et le dernier ne donnent que la direction des bouts)."""
    out = []
    for q in s.params["path"][1:-1]:
        q = tuple(float(c) for c in q[:3])
        if not out or max(abs(a - b) for a, b in zip(q, out[-1])) > 1e-4:
            out.append(q)
    return out


def alleger(s, echelle=1.0, rigide=True):
    """echelle, rigide : agrandissement appliqué par le groupe qui contient la forme ; rigide s'il ne la déforme pas."""
    rigide = rigide and _semblable(s.matrix)
    if s.kind == "csg":
        return _copie(s, params=dict(s.params, tree=_arbre(s.params["tree"], echelle * max(_echelles(s.matrix)), rigide)))
    if s.kind == "revolve" and len(s.contours) == 1 and abs(abs(s.params.get("alpha") or 360.0) - 360.0) < 1e-6 and rigide:
        d = demi_rond(s.contours[0])
        if d:
            m = _mul(s.matrix, (1.0, 0.0, 0.0, d[0], 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0))
            return _copie(s, kind="sphere", matrix=m, params={"r": d[1]}, contours=[])
    if s.kind == "tube" and len(s.contours) == 1:
        ch = _chemin(s)
        c = rond(s.contours[0])
        if c and len(ch) == 2 and rigide:
            x, y, t, L = _repere_tube(*ch)
            o = [ch[0][i] + c[0] * x[i] + c[1] * y[i] for i in range(3)]
            m = _mul(s.matrix, (x[0], y[0], t[0], o[0], x[1], y[1], t[1], o[1], x[2], y[2], t[2], o[2], 0.0, 0.0, 0.0, 1.0))
            return _copie(s, kind="cylind", matrix=m, params={"r": c[2], "h": L}, contours=[])
        if c and len(ch) > 2 and rigide:
            sections = coudes(ch, c)
            if sections:
                return _copie(s, params=dict(s.params, sections=sections))
        k = echelle * max(_echelles(s.matrix))
        if k > 0:
            return _copie(s, contours=[simplifier(s.contours[0], TOLERANCE / k)])
    return s


def coudes(chemin, cercle):
    """Sections d'un tube rond le long d'une ligne brisée : [(centre, u, v)], un point de la section étant
    centre + cos(a) u + sin(a) v. À chaque sommet la section est dans le plan d'onglet ; entre deux, le tube est un
    cylindre exact. None si ce n'est pas possible : ligne fermée, coude trop serré, tube qui changerait de place autour
    de la ligne (elle monte et tourne à la fois)."""
    if max(abs(a - b) for a, b in zip(chemin[0], chemin[-1])) < 1e-4:
        return None
    scal = lambda a, b: sum(x * y for x, y in zip(a, b))
    cx, cy, r = cercle
    reperes = [_repere_tube(p, q) for p, q in zip(chemin, chemin[1:])]
    x, y, axe, _L = reperes[0]
    centre = [chemin[0][i] + cx * x[i] + cy * y[i] for i in range(3)]
    u, v = [r * c for c in x], [r * c for c in y]
    out = [(tuple(centre), tuple(u), tuple(v))]
    for k, (x, y, axe, _L) in enumerate(reperes):
        p = chemin[k + 1]
        suivant = reperes[k + 1][2] if k + 1 < len(reperes) else axe
        n = [a + b for a, b in zip(axe, suivant)]                  # normale du plan d'onglet
        d = scal(axe, n)
        if d < 0.6:                                                 # angle de plus de 135 degrés
            return None
        # l'axe du tube doit rester à la même place par rapport à la ligne, tronçon après tronçon
        w = [centre[i] - chemin[k][i] - cx * x[i] - cy * y[i] for i in range(3)]
        a = scal(w, axe)
        if math.sqrt(sum((w[i] - a * axe[i]) ** 2 for i in range(3))) > TOLERANCE:
            return None
        glisse = lambda q, o: [q[i] + axe[i] * scal([o[j] - q[j] for j in range(3)], n) / d for i in range(3)]
        c2, u2, v2 = glisse(centre, p), glisse(u, (0, 0, 0)), glisse(v, (0, 0, 0))
        # le tronçon doit avancer partout, même au creux du coude
        if scal([c2[i] - centre[i] for i in range(3)], axe) <= math.hypot(
                scal([u2[i] - u[i] for i in range(3)], axe), scal([v2[i] - v[i] for i in range(3)], axe)) + 1e-4:
            return None
        centre, u, v = c2, u2, v2
        out.append((tuple(centre), tuple(u), tuple(v)))
    return out


def _arbre(t, echelle, rigide):
    if t[0] == "leaf":
        return ("leaf", [alleger(x, echelle, rigide) for x in t[1]])
    return (t[0],) + tuple(_arbre(x, echelle, rigide) for x in t[1:])


# ----------------------------------------------------------------------------
# Formes identiques
# ----------------------------------------------------------------------------
def position(s):
    return s.matrix[3], s.matrix[7], s.matrix[11]


def _fige(v):
    if isinstance(v, float):
        return round(v, 7) + 0.0       # + 0.0 : pas de -0.0
    if isinstance(v, dict):
        return tuple(sorted((str(k), _fige(x)) for k, x in v.items()))
    if isinstance(v, (list, tuple)):
        return tuple(_fige(x) for x in v)
    if hasattr(v, "contours") and hasattr(v, "matrix"):
        return cle(v, True)
    return v if isinstance(v, (int, bool, type(None))) else u"%s" % (v,)


def cle(s, absolue=False):
    """absolue : garder la position (pièce d'un groupe, placée par rapport aux autres). Les coupes sont dans le
    même repère que la forme : elles sont comptées par rapport à elle."""
    o = (0.0, 0.0, 0.0) if absolue else position(s)

    def m(x):
        return tuple(_fige(float(v - (o[i // 4] if i in (3, 7, 11) else 0.0))) for i, v in enumerate(x))
    coupes = tuple(_fige(dict((k, m(v) if k == "matrix" else v) for k, v in c.items())) for c in s.cuts)
    return (s.kind, m(s.matrix), _fige(s.material), u"%s" % (s.source,), _fige(s.params), _fige(s.contours), coupes)
