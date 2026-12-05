# -*- coding: utf-8 -*-
"""Extension Archicad PolyOperations (INITADDONSCOPE « PolyOperations »), refaite en Python.

Sous-ensemble utilisé par la bibliothèque 27 (Table ronde, Tôle profilée, panneaux de mur-rideau,
escaliers, macros de cuisine) : conteneurs, Store / StorePolyline, lectures (GetVertices,
GetContourEnds, GetInhEdgeInfos…), décalages (ResizeContour, OffsetEdge, OffsetMultipleEdges,
OffsetPolyline), Regularize, CopyPolygon, PolyCut par un demi-plan.

Conventions déduites des scripts qui lisent les résultats :
- sommets (x, y, angle) ; l'angle d'un sommet est celui de l'arc qui part de ce sommet.
  Les arcs sont découpés en segments à l'enregistrement : les résultats n'ont que des droites ;
- en sortie, chaque contour est sans sommet de fermeture répété, et GetContourEnds rend
  l'indice (base 1) du premier sommet de chaque contour ;
- décalage positif = le polygone grossit (Table ronde : -profondeur pour le contour extérieur
  donne le contour intérieur du cadre) ; pour une polyligne, positif = côté droit.
"""
from __future__ import division
import math

EPS = 1e-9


def _num(v, d=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def _tableau(a):
    """GArray 1D ou 2D -> liste de lignes (listes) ; valeurs absentes = 0."""
    if a is None or not hasattr(a, "data"):
        return []
    lignes = {}
    for k, v in a.data.items():
        lignes.setdefault(k[0], {})[k[1] if len(k) > 1 else 1] = v
    out = []
    for i in range(1, max(lignes) + 1 if lignes else 1):
        r = lignes.get(i, {})
        out.append([r.get(j, 0.0) for j in range(1, max(r) + 1 if r else 1)])
    return out


def _sommets(a, n):
    """vertArr : tableau [][3], ou tableau plat [x, y, angle, …] (relu de GetVertices)."""
    t = _tableau(a)
    if t and all(len(r) == 1 for r in t):
        plat = [r[0] for r in t]
        t = [plat[i:i + 3] for i in range(0, len(plat) - 2, 3)]
    return [(_num(r[0]), _num(r[1] if len(r) > 1 else 0), _num(r[2] if len(r) > 2 else 0)) for r in t][:n]


def _arc_points(p, q, ang, pas=math.radians(10)):
    """Points intermédiaires de l'arc p->q d'angle ang (radians, signé)."""
    n = max(1, int(math.ceil(abs(ang) / pas)))
    mx, my = (p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0
    t = math.tan(ang / 2.0)
    if abs(t) < EPS:
        return []
    r = 0.5 / t
    cx, cy = mx - r * (q[1] - p[1]), my + r * (q[0] - p[0])
    a0 = math.atan2(p[1] - cy, p[0] - cx)
    R = math.hypot(p[0] - cx, p[1] - cy)
    return [(cx + R * math.cos(a0 + ang * k / n), cy + R * math.sin(a0 + ang * k / n)) for k in range(1, n)]


def _sans_arcs(pts, infos, ferme=True):
    """pts [(x, y, angle_deg)] -> [(x, y)] et infos d'arête, arcs découpés."""
    out, inf = [], []
    n = len(pts)
    for i in range(n):
        p = pts[i]
        out.append((p[0], p[1]))
        inf.append(infos[i] if i < len(infos) else 0)
        if not ferme and i == n - 1:
            break
        q = pts[(i + 1) % n]
        if abs(p[2]) > EPS:
            for m in _arc_points(p, q, math.radians(p[2])):
                out.append(m)
                inf.append(infos[i] if i < len(infos) else 0)
    return out, inf


def _aire(c):
    return 0.5 * sum(c[i][0] * c[(i + 1) % len(c)][1] - c[(i + 1) % len(c)][0] * c[i][1] for i in range(len(c)))


def _inter(p1, d1, p2, d2):
    """Intersection des droites p1 + t d1 et p2 + u d2 ; None si parallèles."""
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < EPS:
        return None
    t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
    return (p1[0] + t * d1[0], p1[1] + t * d1[1])


def _decaler(c, dist, ferme=True):
    """Décale chaque arête i de dist[i] vers sa droite ; sommets aux intersections des droites voisines."""
    n = len(c)
    if n < 2:
        return list(c)
    ne = n if ferme else n - 1
    lignes = []
    for i in range(ne):
        p, q = c[i], c[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = dy / L, -dx / L
        d = dist[i]
        lignes.append(((p[0] + nx * d, p[1] + ny * d), (dx, dy), (q[0] + nx * d, q[1] + ny * d)))
    out = []
    for i in range(n):
        if ferme:
            a, b = lignes[i - 1], lignes[i]
        elif i == 0:
            out.append(lignes[0][0])
            continue
        elif i == n - 1:
            out.append(lignes[-1][2])
            continue
        else:
            a, b = lignes[i - 1], lignes[i]
        x = _inter(a[0], a[1], b[0], b[1])
        out.append(x if x is not None else b[0])
    return out


def _couper(c, a, b, k):
    """Partie du contour où a x + b y + k > 0 (Sutherland-Hodgman)."""
    f = lambda p: a * p[0] + b * p[1] + k
    out = []
    n = len(c)
    for i in range(n):
        p, q = c[i], c[(i + 1) % n]
        fp, fq = f(p), f(q)
        if fp >= 0:
            out.append(p)
        if (fp >= 0) != (fq >= 0):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


class Forme(object):
    """Polygone (contours fermés, le premier extérieur) ou polyligne (un contour ouvert)."""

    def __init__(self, contours, infos, ferme=True):
        self.ferme = ferme
        if ferme:
            # extérieur dans le sens trigonométrique, trous dans l'autre : « droite » = hors matière
            cs, ins = [], []
            for k, (c, inf) in enumerate(zip(contours, infos)):
                if len(c) < 3:
                    continue
                if (_aire(c) > 0) != (k == 0):
                    n = len(c)
                    # l'arête j du contour inversé est l'arête n-2-j d'origine, parcourue à l'envers
                    c, inf = list(reversed(c)), [inf[(n - 2 - j) % n] if inf else 0 for j in range(n)]
                cs.append(c)
                ins.append(inf)
            contours, infos = cs, ins
        self.contours, self.infos = contours, infos

    def copie(self, contours=None):
        return Forme(contours or [list(c) for c in self.contours], [list(i) for i in self.infos], self.ferme)

    def aretes(self):
        """(contour, rang dans le contour) de chaque arête, numérotées à partir de 1 sur tout le polygone."""
        out = []
        for k, c in enumerate(self.contours):
            for i in range(len(c) if self.ferme else len(c) - 1):
                out.append((k, i))
        return out

    def plat(self):
        v = []
        for c in self.contours:
            for p in c:
                v.extend([p[0], p[1], 0.0])
        return v

    def debuts(self):
        out, n = [], 1
        for c in self.contours:
            out.append(float(n))
            n += len(c)
        return out

    def infos_plat(self):
        out = []
        for inf in self.infos:
            out.extend(inf)
        return out


class PolyOps(object):
    def __init__(self):
        self.conteneurs = {}
        self.source = self.dest = None
        self.offset = (1, 0.0)        # OffsetParams : (contour ou arête, distance)
        self.multi = {}               # MultipleEdgeOffsetParams : arête -> distance
        self.demi_plan = (0.0, 0.0, 0.0)
        self.n = 0

    # -- conteneurs et formes ---------------------------------------------------
    def _cont(self, nom):
        return self.conteneurs.setdefault(nom, {})

    def _trouver(self, pid):
        pid = str(pid)
        for nom in (self.dest, self.source):
            if nom is not None and pid in self.conteneurs.get(nom, {}):
                return self.conteneurs[nom][pid]
        for c in self.conteneurs.values():
            if pid in c:
                return c[pid]
        return None

    def _ajouter(self, forme, nom=None):
        if nom is None:
            self.n += 1
            nom = "res%d" % self.n
        self._cont(self.dest if self.dest is not None else "_")[str(nom)] = forme
        return nom

    # -- PREPAREFUNCTION ----------------------------------------------------------
    def preparer(self, fn, param, vals):
        fn = fn.lower()
        if fn == "createcontainer":
            self._cont(str(param))
        elif fn == "setsourcecontainer":
            self.source = str(param)
            self._cont(self.source)
        elif fn == "setdestinationcontainer":
            self.dest = str(param)
            self._cont(self.dest)
        elif fn in ("deletecontainer", "emptycontainer"):
            if fn == "deletecontainer":
                self.conteneurs.pop(str(param), None)
            else:
                self.conteneurs[str(param)] = {}
        elif fn == "dispose":
            for c in self.conteneurs.values():
                c.pop(str(param), None)
        elif fn == "store":
            self._store(str(param), vals)
        elif fn == "storepolyline":
            self._store_polyline(str(param), vals)
        elif fn == "offsetparams":
            self.offset = (int(_num(vals[0], 1)) if vals else 1, _num(vals[1]) if len(vals) > 1 else 0.0)
        elif fn == "multipleedgeoffsetparams":
            n = int(_num(vals[0])) if vals else 0
            self.multi = {}
            for k in range(n):
                if 2 + 2 * k < len(vals):
                    self.multi[int(_num(vals[1 + 2 * k]))] = _num(vals[2 + 2 * k])
        elif fn == "halfplaneparams":
            self.demi_plan = tuple((_num(vals[k]) if k < len(vals) else 0.0) for k in range(3))
        # PolylineOffsetVectors, StoreDict… : sans effet (le décalage reste perpendiculaire)

    def _store(self, nom, vals):
        # Store nom, nVertices, nContours, vertArr[][3], contArr[], defaultInhEdgeInfo, inhEdgeInfos[]
        if len(vals) < 4:
            return
        nv, nc = int(_num(vals[0])), int(_num(vals[1]))
        verts = _sommets(vals[2], nv)
        fins = [int(_num(r[0])) for r in _tableau(vals[3])][:max(nc, 1)] or [len(verts)]
        infos_e = [r[0] for r in _tableau(vals[5])] if len(vals) > 5 else []
        defaut = vals[4] if len(vals) > 4 else 0
        contours, infos, debut = [], [], 0
        for fin in fins:
            pts = verts[debut:fin]
            inf = [(infos_e[j] if j < len(infos_e) else defaut) for j in range(debut, fin)]
            debut = fin
            if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < 1e-7 and abs(pts[0][1] - pts[-1][1]) < 1e-7:
                pts, inf = pts[:-1], inf[:-1]   # sommet de fermeture répété
            c, i = _sans_arcs(pts, inf, True)
            contours.append(c)
            infos.append(i)
        self._cont(self.source if self.source is not None else "_")[nom] = Forme(contours, infos, True)

    def _store_polyline(self, nom, vals):
        # StorePolyline nom, nVertices, vertArr[][3], defaultInhEdgeInfo, inhEdgeInfos[]
        if len(vals) < 2:
            return
        nv = int(_num(vals[0]))
        verts = _sommets(vals[1], nv)
        infos_e = [r[0] for r in _tableau(vals[3])] if len(vals) > 3 else []
        defaut = vals[2] if len(vals) > 2 else 0
        inf = [(infos_e[j] if j < len(infos_e) else defaut) for j in range(len(verts))]
        c, i = _sans_arcs(verts, inf, False)
        self._cont(self.source if self.source is not None else "_")[nom] = Forme([c], [i], False)

    # -- CALLFUNCTION -------------------------------------------------------------
    def appeler(self, fn, param):
        """Rend (valeur, [valeurs des variables de retour])."""
        fn = fn.lower()
        if fn in ("getsourcepolygons", "getdestinationpolygons"):
            nom = self.source if fn == "getsourcepolygons" else self.dest
            ids = sorted(self.conteneurs.get(nom, {}))
            return float(len(ids)), [ids]
        f = self._trouver(param) if fn not in ("clippolyline",) else None
        if fn in ("getvertices", "getpolylinevertices"):
            v = f.plat() if f else []
            return float(len(v)), [v]
        if fn == "getcontourends":
            d = f.debuts() if f else []
            return float(len(d)), [d]
        if fn in ("getinhedgeinfos", "getpolylineinhedgeinfos"):
            d = f.infos_plat() if f else []
            return float(len(d)), [d]
        if fn == "clippolyline":
            noms = str(param).split()
            f = self._trouver(noms[0]) if noms else None
            return self._rendre([f.copie()] if f else [])
        if f is None:
            return 0.0, [[]]
        if fn in ("copypolygon", "regularize"):
            return self._rendre([f.copie()])
        if fn == "resizecontour":
            k, d = self.offset
            dist = []
            for ci, c in enumerate(f.contours):
                dist.append([d if ci == k - 1 else 0.0] * len(c))
            return self._rendre([self._decale(f, dist)])
        if fn in ("offsetedge", "offsetmultipleedges"):
            par = {self.offset[0]: self.offset[1]} if fn == "offsetedge" else self.multi
            dist = [[0.0] * len(c) for c in f.contours]
            for num, (ci, i) in enumerate(f.aretes(), 1):
                dist[ci][i] = par.get(num, 0.0)
            return self._rendre([self._decale(f, dist)])
        if fn in ("offsetpolyline", "offsetpolylinewithvectors"):
            d = self.offset[1]
            return self._rendre([self._decale(f, [[d] * len(c) for c in f.contours])])
        if fn == "polycut":
            a, b, k = self.demi_plan
            cs = [_couper(c, a, b, k) for c in f.contours]
            if not cs or len(cs[0]) < 3:
                return 0.0, [[]]
            g = f.copie([c for c in cs if len(c) >= 3])
            g.infos = [[0] * len(c) for c in g.contours]
            return self._rendre([g])
        return 0.0, [[]]

    def _decale(self, f, dist):
        g = f.copie([_decaler(c, d, f.ferme) for c, d in zip(f.contours, dist)])
        return g

    def _rendre(self, formes):
        ids = [self._ajouter(g) for g in formes if g is not None]
        return float(len(ids)), [ids]
