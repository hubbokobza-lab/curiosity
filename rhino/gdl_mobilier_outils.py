# -*- coding: utf-8 -*-
"""Établi commun des pièces de mobilier relevées sur plans cotés (gdl_mobilier_tables, _assises, _luminaires…).

Une pièce est une fonction piece(e) qui reçoit un Etabli : ses dimensions (e.A largeur, e.B profondeur,
e.Z hauteur, en mètres), ses réglages (e.v), sa finesse, et des outils qui ajoutent chacun un morceau fermé.
Sa fiche, dans PIECES du module, porte ses réglages : aucune autre ligne à écrire ailleurs.

    fiche(nom, famille, fonction, taille, params, dims=None)
        params : [longueur("A", …) | choix("forme", …)], la première option d'un choix est celle par défaut
        dims   : f(v) -> (A, B, Z) quand un réglage change l'encombrement

Mêmes conventions que gdl_mobilier_pieces, dont ce module reprend les outils : X largeur, Y profondeur
avec l'avant en y = 0, Z hauteur, maillages fermés, trois niveaux de détail, 8 000 faces au plus.
Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
import gdl_teintes
import gdl_mobilier_pieces as mp
from gdl_mobilier import tube, _fini
from gdl_mobilier_pieces import (bloc, bande, couronne, coussin, galet, grille_fermee, ligne_cintree, tour, bloc_mou,
                                 _cubique, _lisse, _rect)

PI = math.pi


# ----------------------------------------------------------------------------
# Fiches
# ----------------------------------------------------------------------------
def longueur(nom, libelle, defaut, mini, maxi):
    return (nom, libelle, "length", defaut, mini, maxi, None)


def choix(nom, libelle, *options):
    return (nom, libelle, "choice", options[0][0], None, None, list(options))


def fiche(nom, famille, fonction, taille, params=(), dims=None, cale=False):
    """cale : la pièce est dessinée autour de son axe, puis mise exactement aux cotes relevées (Etabli.cale)."""
    reg = dict((p[0], p[3]) for p in params if p[0] not in ("A", "B", "ZZYZX"))

    def objet(d, reglages):
        e = Etabli(d, dict(reg, **(reglages or {})))
        fonction(e)
        if cale:
            e.cale()
        return e.out
    return {"nom": nom, "famille": famille, "objet": objet, "taille": taille, "reglages": reg, "params": list(params), "dims": dims}


def dimensions(p, v):
    """(A, B, Z) d'une pièce à fiche, pour les réglages v."""
    if p["dims"]:
        w = dict((q[0], q[3]) for q in p["params"])
        w.update((k, x) for k, x in (v or {}).items() if x is not None)
        return p["dims"](w)
    A, B, Z = p["taille"]
    return float(v.get("A") or A), float(v.get("B") or B), float(v.get("ZZYZX") or Z)


# ----------------------------------------------------------------------------
# Matières : la même table sert à la pièce (Etabli.mat) et aux pastilles de sa fenêtre
# ----------------------------------------------------------------------------
# réglage -> genre d'une teinte libre ou d'une image (gdl_teintes.GENRES) ; sans sens donné, l'acier teinté est un acier laqué
GENRE = {"bois": "bois", "acier": "laque", "metal": "metal", "matiere": "pierre", "pierre": "pierre", "gres": "pierre", "plateau": "laque", "plateaux": "laque",
         "verre": "verre", "etoffe": "etoffe", "assise": "etoffe", "coque": "laque", "tresse": "etoffe", "corde": "etoffe", "pieds": "bois", "corps": "laque",
         "socle": "laque", "tablettes": "laque"}
_LUES = {}


class _Lue(Exception):
    """La matière cherchée vient d'être lue : inutile de finir la pièce."""


def _couleur(p, nom, code):
    """Couleur que la pièce p donne au code de ce réglage : on commence à la fabriquer, jusqu'à la lecture de cette matière par Etabli.mat."""
    cle = (id(p), nom, code)
    if cle not in _LUES:
        _LUES[cle] = None
        essais = [{}] + [{q[0]: o[0]} for q in p["params"] if q[2] == "choice" and q[0] != nom for o in q[6]]
        for essai in essais:                     # un réglage de matière peut ne servir qu'à un format
            v = dict(p["reglages"], detail="silhouette")
            v.update(essai)
            v[nom] = code
            Etabli.cherche = nom
            try:
                A, B, Z = dimensions(p, v)
                p["objet"]({"A": A, "B": B, "ZZYZX": Z}, v)
            except _Lue as ex:
                _LUES[cle] = ex.args[0]
                break
            except Exception:                    # format qui ne se fait pas à ces réglages : le suivant
                pass
            finally:
                Etabli.cherche = None
    return _LUES[cle]


def matiere(p, r):
    """Marque le réglage r de la pièce p si c'est une matière ; rend r."""
    if r.kind == "choice" and r.name in GENRE and not all(o[0].isdigit() or o[0] in ("non", "oui") for o in r.options):
        gdl_teintes.marquer(r, lambda code, nom=r.name: _couleur(p, nom, code))      # le nom d'ici : une disposition renomme ses réglages
    return r


# ----------------------------------------------------------------------------
# Contours en plan : listes [(x, y)] dans le sens direct
# ----------------------------------------------------------------------------
def ellipse(cx, cy, a, b, n, expo=2.0, a0=0.0):
    out = []
    for i in range(n):
        w = a0 + 2 * PI * i / n
        c, s = math.cos(w), math.sin(w)
        out.append((cx + a * (1 if c >= 0 else -1) * abs(c) ** (2.0 / expo), cy + b * (1 if s >= 0 else -1) * abs(s) ** (2.0 / expo)))
    return out


def rect(x0, x1, y0, y1, rc, n):
    return [(q[0], q[1]) for q in _rect(x0, x1, y0, y1, max(rc, 0.0005), max(1, n))]


def stade(x0, x1, y0, y1, n):
    """Rectangle à bouts ronds : n points par quart de tour."""
    return rect(x0, x1, y0, y1, min(x1 - x0, y1 - y0) / 2.0 - 0.0003, n)


def ruban(axe, demi):
    """Contour d'une bande qui suit axe [(x, y)] ; demi : demi-largeur, nombre ou f(t de 0 à 1). Le point i fait face au point -1-i."""
    n = len(axe)
    g, d = [], []
    for i, (x, y) in enumerate(axe):
        a, b = axe[max(0, i - 1)], axe[min(n - 1, i + 1)]
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        h = demi(i / float(n - 1)) if callable(demi) else demi
        nx, ny = -(b[1] - a[1]) / l * h, (b[0] - a[0]) / l * h
        d.append((x - nx, y - ny))
        g.append((x + nx, y + ny))
    return d + g[::-1]


def lisse_ferme(pts, n):
    """Courbe fermée lisse par les points donnés, n points par intervalle."""
    k, out = len(pts), []
    for i in range(k):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % k], pts[(i + 2) % k]
        for j in range(n):
            u = j / float(n)
            out.append(tuple(0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def courbe(pts, n):
    """Courbe ouverte lisse par les points donnés (2D ou 3D), n + 1 points."""
    return [_lisse(pts, i / float(n)) for i in range(n + 1)]


# ----------------------------------------------------------------------------
# Maillages
# ----------------------------------------------------------------------------
def galette(contour, z0, z1, r=0.003, n=2, bas=None, pose=None, paires=False, arete=35):
    """Plaque de contour quelconque, arête du dessus arrondie de r, celle du dessous de bas (r si rien).
    paires : dessus et dessous cousus de bord à bord (contours en ruban ou creux), sinon en éventail."""
    if bas is None:
        bas = r
    k = len(contour)
    nor = []
    for i in range(k):
        a, b = contour[i - 1], contour[(i + 1) % k]
        l = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        nor.append((-(b[1] - a[1]) / l, (b[0] - a[0]) / l))              # vers l'intérieur
    niv = []
    for i in range(n + 1 if bas > 0 and n else 1):
        t = PI / 2 * i / n if bas > 0 and n else PI / 2
        niv.append((bas * (1 - math.sin(t)), z0 + bas * (1 - math.cos(t))))
    for i in range(n + 1 if r > 0 and n else 1):
        t = PI / 2 * i / n if r > 0 and n else 0.0
        niv.append((r * (1 - math.cos(t)), z1 - r * (1 - math.sin(t))) if r > 0 and n else (0.0, z1))
    niv = [q for i, q in enumerate(niv) if not i or abs(q[0] - niv[i - 1][0]) + abs(q[1] - niv[i - 1][1]) > 1e-6]     # arrondis qui se touchent
    p3 = pose or (lambda x, y, z: rg.Point3d(x, y, z))
    an = [[p3(x + u * d, y + v * d, z) for (x, y), (u, v) in zip(contour, nor)] for d, z in niv]
    if not paires:
        cx, cy = sum(q[0] for q in contour) / k, sum(q[1] for q in contour) / k
        m = grille_fermee(an, p3(cx, cy, z0), p3(cx, cy, z1))
    else:
        m = rg.Mesh()
        for a in an:
            for q in a:
                m.Vertices.Add(q)
        h = len(an)
        for i in range(h - 1):
            for j in range(k):
                j2 = (j + 1) % k
                m.Faces.AddFace(i * k + j, i * k + j2, i * k + k + j2, i * k + k + j)
        s = (h - 1) * k
        for i in range(k // 2 - 1):
            a, b, c, d = i, i + 1, k - 2 - i, k - 1 - i
            m.Faces.AddFace(s + a, s + b, s + c, s + d)
            m.Faces.AddFace(d, c, b, a)
        m = _fini(m, souder=False)
    if arete:
        m.Unweld(math.radians(arete), True)
    return m


def boule(cx, cy, cz, r, aplati=1.0, n=24):
    """Boule en quadrilatères, sans pôle : un cube gonflé, n divisions par demi-tour (arrondi au multiple de 4)."""
    k = max(2, 2 * int(round(n / 4.0)))
    m, ind = rg.Mesh(), {}

    def sommet(c):
        if c not in ind:
            q = [math.tan(PI / 4 * (2.0 * t / k - 1)) for t in c]
            l = math.sqrt(sum(t * t for t in q))
            ind[c] = m.Vertices.Add(rg.Point3d(cx + r * q[0] / l, cy + r * q[1] / l, cz + aplati * r * q[2] / l))
        return ind[c]
    for a in range(3):
        for bout in (0, k):
            for i in range(k):
                for j in range(k):
                    f = []
                    for u, v in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        c = [0, 0, 0]
                        c[a], c[(a + 1) % 3], c[(a + 2) % 3] = bout, u, v
                        f.append(sommet(tuple(c)))
                    m.Faces.AddFace(*(f if bout else f[::-1]))
    return _fini(m, souder=False)


def cadre(dehors, dedans, z0, z1, pose=None, arete=35):
    """Plaque percée : deux contours de même nombre de points, le trou compris dans le premier."""
    p3 = pose or (lambda x, y, z: rg.Point3d(x, y, z))
    m = grille_fermee([[p3(x, y, z) for x, y in c] for c, z in ((dehors, z0), (dehors, z1), (dedans, z1), (dedans, z0))])
    if arete:
        m.Unweld(math.radians(arete), True)
    return m


def _pas(n, long_, r):
    """n + 1 valeurs de 0 à 1, resserrées sur une longueur r à chaque bout."""
    k = max(2, n // 6)
    e = min(0.3, r / max(long_, 1e-6))
    bout = [e * (1 - math.cos(PI / 2 * i / k)) for i in range(k)]
    mil = max(1, n - 2 * k)
    return bout + [e + (1 - 2 * e) * i / float(mil) for i in range(mil + 1)] + [1 - q for q in bout[::-1]]


def nappe(pose, nu, nv, ep, mou=True, arete=None):
    """Feuille épaisse : pose(u, v), de 0 à 1, donne sa surface moyenne ; ep : épaisseur, nombre ou f(u, v).
    mou : bords roulés en demi-rond (garniture) ; sinon chant droit (contreplaqué, tôle)."""
    e_ = ep if callable(ep) else (lambda u, v: ep)
    em = e_(0.5, 0.5) / 2.0

    def P(u, v):
        q = pose(u, v)
        return q if isinstance(q, rg.Point3d) else rg.Point3d(*q)
    lu = P(0.0, 0.5).DistanceTo(P(0.5, 0.5)) + P(0.5, 0.5).DistanceTo(P(1.0, 0.5))
    lv = P(0.5, 0.0).DistanceTo(P(0.5, 0.5)) + P(0.5, 0.5).DistanceTo(P(0.5, 1.0))
    us = _pas(nu, lu, em) if mou else [i / float(nu) for i in range(nu + 1)]
    vs = _pas(nv, lv, em) if mou else [i / float(nv) for i in range(nv + 1)]
    nu, nv = len(us) - 1, len(vs) - 1
    m = rg.Mesh()
    ind = {}
    h = 0.004

    def arr(t, long_):                       # quart de rond au bord
        x = min(1.0, min(t, 1 - t) * long_ / em)
        return math.sqrt(max(0.0, 1 - (1 - x) ** 2))
    for s in (1, -1):
        for j, v in enumerate(vs):
            for i, u in enumerate(us):
                bord = i in (0, nu) or j in (0, nv)
                if mou and bord and s < 0:
                    ind[s, i, j] = ind[1, i, j]
                    continue
                u0, u1, v0, v1 = max(0.0, u - h), min(1.0, u + h), max(0.0, v - h), min(1.0, v + h)
                a, b = P(u1, v) - P(u0, v), P(u, v1) - P(u, v0)
                q = rg.Vector3d.CrossProduct(a, b)
                if q.Length < 1e-12:
                    q = rg.Vector3d(0, 0, 1)
                q.Unitize()
                k = min(arr(u, lu), arr(v, lv)) if mou else 1.0
                ind[s, i, j] = m.Vertices.Add(P(u, v) + q * (s * k * e_(u, v) / 2.0))
    for j in range(nv):
        for i in range(nu):
            for s in (1, -1):
                q = [ind[s, i, j], ind[s, i + 1, j], ind[s, i + 1, j + 1], ind[s, i, j + 1]]
                m.Faces.AddFace(*(q if s > 0 else q[::-1]))
    if not mou:
        t = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(i, nv) for i in range(nu, 0, -1)] + [(0, j) for j in range(nv, 0, -1)]
        for k in range(len(t)):
            a, b = t[k], t[(k + 1) % len(t)]
            m.Faces.AddFace(ind[(-1,) + a], ind[(-1,) + b], ind[(1,) + b], ind[(1,) + a])
    m = _fini(m, souder=False)
    if arete or not mou:
        m.Unweld(math.radians(arete or 50), True)
    return m


def saucisse(chemin, large, haut, n=12, expo=2.6, vers=(0, 0, 1), bout=None):
    """Garniture ou pièce de bois qui suit un chemin 3D : section superellipse (large en travers, haut dans le
    sens vers), nombres ou f(t) ; bouts arrondis sur la longueur bout (moitié de la plus petite cote si rien)."""
    fl = large if callable(large) else (lambda t: large)
    fh = haut if callable(haut) else (lambda t: haut)
    P = [q if isinstance(q, rg.Point3d) else rg.Point3d(*q) for q in chemin]
    k = len(P)
    s = [0.0]
    for a, b in zip(P, P[1:]):
        s.append(s[-1] + a.DistanceTo(b))
    tot = s[-1]
    if bout is None:
        bout = 0.5 * min(fl(0.5), fh(0.5))
    bout = min(bout, 0.3 * tot)
    up = rg.Vector3d(*vers)
    tg = []
    for i in range(k):
        t = P[min(k - 1, i + 1)] - P[max(0, i - 1)]
        t.Unitize()
        tg.append(t)

    def section(p, t, l, h, r):
        g = rg.Vector3d.CrossProduct(up, t)
        g.Unitize()
        w = rg.Vector3d.CrossProduct(t, g)
        out = []
        for j in range(n):
            a = 2 * PI * (j + 0.5) / n
            c, z = math.cos(a), math.sin(a)
            out.append(p + g * (r * l / 2.0 * (1 if c > 0 else -1) * abs(c) ** (2.0 / expo)) + w * (r * h / 2.0 * (1 if z > 0 else -1) * abs(z) ** (2.0 / expo)))
        return out
    nb = max(2, n // 4)
    an = []
    if bout > 1e-6:
        for i in range(1, nb):
            t = PI / 2 * i / nb
            an.append(section(P[0] + tg[0] * (bout * (1 - math.cos(t))), tg[0], fl(0.0), fh(0.0), math.sin(t)))
    for i in range(k):
        if bout > 1e-6 and (s[i] < bout or s[i] > tot - bout):
            continue
        an.append(section(P[i], tg[i], fl(s[i] / tot), fh(s[i] / tot), 1.0))
    if bout > 1e-6:
        for i in range(nb - 1, 0, -1):
            t = PI / 2 * i / nb
            an.append(section(P[-1] - tg[-1] * (bout * (1 - math.cos(t))), tg[-1], fl(1.0), fh(1.0), math.sin(t)))
    m = grille_fermee(an, P[0], P[-1])
    if bout <= 1e-6:
        m.Unweld(math.radians(35), True)
    return m


def coque(profil, ep, k, nu, nv, mou=True, arete=None):
    """Feuille épaisse qui suit un profil de côté [(y, z, demi-largeur, creux)], centrée en x = 0, coins arrondis
    (k de 0, carré, à 0.5, ovale) ; creux : de combien les rives remontent vers celui qui est assis."""
    def pose(u, v):
        a, b = 2 * u - 1, 2 * v - 1
        t = 0.5 + 0.5 * b * math.sqrt(1 - k * a * a)
        y, z, demi, cr = _lisse(profil, t)
        p, q = _lisse(profil, max(0.0, t - 0.01)), _lisse(profil, min(1.0, t + 0.01))
        l = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
        return rg.Point3d(a * math.sqrt(1 - k * b * b) * demi, y - (q[1] - p[1]) / l * cr * a * a, z + (q[0] - p[0]) / l * cr * a * a)
    return nappe(pose, nu, nv, ep, mou, arete)


def vasque(demi_bord, centre, fond, ep, nw, nr, galbe=0.75, creux=0.0):
    """Coque d'un seul tenant : fond ovale (a, b) centré en (y, z) = centre, parois jusqu'au bord. demi_bord : points
    (x, y, z) du bord, du milieu avant au milieu arrière, côté x > 0 ; l'autre côté est symétrique."""
    tour_ = [tuple(q) for q in demi_bord] + [(-q[0], q[1], q[2]) for q in demi_bord[-2:0:-1]]
    bord = lisse_ferme(tour_, max(1, int(round(nw / float(len(tour_))))))
    n = len(bord)
    cy, cz = centre
    a, b = fond
    pied = []
    for x, y, z in bord:
        w = math.atan2((y - cy) / b, x / a)
        pied.append((a * math.cos(w), cy + b * math.sin(w)))
    n0 = max(1, nr // 4)
    niv = [i / float(n0) for i in range(1, n0 + 1)] + [1 + i / float(nr) for i in range(1, nr + 1)]

    def P(i, s):
        i %= n
        x, y = pied[i]
        if s <= 1:
            return rg.Point3d(x * s, cy + (y - cy) * s, cz - creux * (1 - s * s))
        t = s - 1
        X, Y, Z = bord[i]
        c = (x + (X - x) * galbe, y + (Y - y) * galbe, cz + (Z - cz) * 0.12)
        return rg.Point3d(*[(1 - t) ** 2 * p + 2 * t * (1 - t) * m + t * t * q for p, m, q in zip((x, y, cz), c, (X, Y, Z))])

    def N(i, s):
        v = rg.Vector3d.CrossProduct(P(i + 1, s) - P(i - 1, s), P(i, min(2.0, s + 0.02)) - P(i, max(0.02, s - 0.02)))
        v.Unitize()
        return v
    h = ep / 2.0
    dehors = [[P(i, s) + N(i, s) * h for i in range(n)] for s in niv]
    dedans = [[P(i, s) - N(i, s) * h for i in range(n)] for s in niv[::-1]]
    levre = []
    for i in range(n):
        t = P(i, 2.0) - P(i, 1.96)
        t.Unitize()
        levre.append(P(i, 2.0) + t * h)
    return grille_fermee(dehors + [levre] + dedans, rg.Point3d(0, cy, cz - creux - h), rg.Point3d(0, cy, cz - creux + h))


# ----------------------------------------------------------------------------
# Établi
# ----------------------------------------------------------------------------
class Etabli(object):
    """Pièce en cours : dimensions, réglages, finesse, morceaux déjà posés (out)."""

    def __init__(self, dims, v):
        self.A, self.B, self.Z = dims["A"], dims["B"], dims["ZZYZX"]
        self.v = v
        self.det, self.f = mp._finesse(v)
        self.n = mp.NIVEAU[self.det]                       # pas par arrondi d'arête, 0 : arêtes vives
        self.k = {"silhouette": 0.35, "intermediaire": 0.7, "complet": 1.0}[self.det]
        self.fin = self.det != "silhouette"                # petits morceaux dessinés ou non
        self.out = []

    cherche = None                                         # matière cherchée pour une pastille (_couleur)

    def mat(self, nom, table, defaut=None):
        """Matière du réglage nom : sa couleur dans la table, ou une teinte libre, ou une image."""
        code = self.v.get(nom)
        if gdl_teintes.dynamique(code):
            c = gdl_teintes.rgb(code, GENRE[nom])
        elif defaut is None:
            c = table[code]
        else:
            c = table.get(code, defaut)
        if Etabli.cherche == nom:
            raise _Lue(c)
        return c

    def nb(self, n, mini=3):
        """Nombre de divisions pour la finesse demandée ; n : au niveau complet."""
        return max(mini, int(round(n * self.k)))

    def pair(self, n, mini=4):
        return max(mini, int(round(n * self.k / 4.0)) * 4)

    def pose(self, m, mat):
        self.out.append((m, mat, "solid"))
        return m

    def cale(self, ecart=0.10):
        """Ramène la pièce dans sa boîte, 0 à A, B et Z. Une cote fausse de plus de 10 % n'est pas rattrapée : le dessin est à revoir."""
        p = [q for m, _c, _k in self.out for q in m.Vertices]
        k, d = [], []
        for lu, cote in ((lambda q: q.X, self.A), (lambda q: q.Y, self.B), (lambda q: q.Z, self.Z)):
            a, b = min(lu(q) for q in p), max(lu(q) for q in p)
            f = cote / (b - a)
            k.append(f if abs(f - 1) < ecart else 1.0)
            d.append(-a)
        for m, _c, _k in self.out:
            m.Translate(*d)
            m.Transform(rg.Transform.Scale(rg.Plane.WorldXY, *k))

    def bloc(self, x0, x1, y0, y1, z0, z1, mat, r=0.002, rc=None, pose=None, nz=1):
        n = self.n if r else 0
        if rc and not n:
            n = 1
        return self.pose(bloc(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1), r if n else 0.0, n, rc, pose, nz), mat)

    def tour(self, cx, cy, profil, mat, pas=60, arete=40):
        return self.pose(tour(cx, cy, profil, self.pair(pas, 12), arete), mat)

    def anneau(self, cx, cy, profil, mat, pas=60, arete=35):
        return self.pose(couronne(cx, cy, profil, self.pair(pas, 12), arete), mat)

    def tube(self, pts, r, mat, cotes=12, ferme=False):
        P = [q if isinstance(q, rg.Point3d) else rg.Point3d(*q) for q in pts]
        if not isinstance(r, (list, tuple)):     # deux cintres qui se touchent donnent deux fois le même point
            P = [q for i, q in enumerate(P) if not i or q.DistanceTo(P[i - 1]) > 1e-6]
        return self.pose(tube(P, r, max(5, int(cotes * (0.5 + 0.5 * self.k))), ferme), mat)

    def fer(self, sommets, r, mat, cotes=10, pas=70):
        """Tube cintré par des sommets [(point, recul, tension)] ou des points seuls."""
        s = [q if len(q) == 3 and hasattr(q[0], "__len__") else (q, 0, 0) for q in sommets]
        return self.tube(ligne_cintree(s, max(12, pas * self.k)), r, mat, cotes)

    def fuseau(self, p, q, r0, r1, mat, cotes=14):
        """Pied rond : de p (rayon r0) à q (rayon r1)."""
        return self.tube([p, q], [r0, r1], mat, cotes)

    def latte(self, p, q, large, ep, mat, vers=(0, 1, 0), r=None, expo=5.0):
        """Pièce de bois droite de p à q : ep dans le sens vers, large en travers."""
        return self.pose(saucisse([p, tuple((a + b) / 2.0 for a, b in zip(p, q)), q], large, ep, self.pair(16, 8), expo, vers, 0.0 if r is None else r), mat)

    def galette(self, contour, z0, z1, mat, r=0.003, bas=None, pose=None, paires=False, arete=35):
        return self.pose(galette(contour, z0, z1, r if self.n else 0.0, self.n, bas if self.n else 0.0, pose, paires, arete), mat)

    def cadre(self, dehors, dedans, z0, z1, mat, pose=None):
        return self.pose(cadre(dehors, dedans, z0, z1, pose), mat)

    def nappe(self, pose, nu, nv, ep, mat, mou=True, arete=None):
        return self.pose(nappe(pose, self.nb(nu, 4), self.nb(nv, 4), ep, mou, arete), mat)

    def coque(self, profil, ep, mat, k=0.3, nu=16, nv=22, mou=True, arete=None):
        return self.pose(coque(profil, ep, k, self.nb(nu, 4), self.nb(nv, 5), mou, arete), mat)

    def vasque(self, demi_bord, centre, fond, ep, mat, nw=56, nr=10, galbe=0.75, creux=0.0):
        return self.pose(vasque(demi_bord, centre, fond, ep, self.nb(nw, 12), self.nb(nr, 3), galbe, creux), mat)

    def saucisse(self, chemin, large, haut, mat, n=16, expo=2.6, vers=(0, 0, 1), bout=None):
        return self.pose(saucisse(chemin, large, haut, self.pair(n, 8), expo, vers, bout), mat)

    def coussin(self, L, P, H, pose, mat, n=16, coin=0.02):
        return self.pose(coussin(L, P, H, self.nb(n, 3), pose, coin), mat)

    def galet(self, a, b, c, pose, mat, plan=2.0, coupe=2.0, n=9):
        return self.pose(galet(a, b, c, plan, coupe, self.nb(n, 3), pose), mat)

    def garni(self, x0, x1, y0, y1, z0, z1, mat, gonfle=0.012, creux=0.006, n=14, pose=None):
        """Bloc de mousse gainé, faces un peu bombées."""
        n = self.nb(n, 3)
        return self.pose(bloc_mou(x0, x1, y0, y1, z0, z1, n, gonfle, creux, pose or (lambda x, y, z: rg.Point3d(x, y, z)))[0], mat)

    def globe(self, cx, cy, cz, r, mat, n=24, aplati=1.0):
        return self.pose(boule(cx, cy, cz, r, aplati, self.nb(n, 6)), mat)
