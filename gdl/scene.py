# -*- coding: utf-8 -*-
"""Scène neutre : formes avec leur matrice, indépendantes de Rhino."""
from __future__ import division, print_function, absolute_import
from . import matrix as M


class Shape(object):
    __slots__ = ("kind", "matrix", "material", "pen", "params", "contours", "cuts", "source")

    def __init__(self, kind, matrix, material=None, pen=None, params=None,
                 contours=None, cuts=(), source=""):
        self.kind, self.matrix, self.material, self.pen = kind, matrix, material, pen
        self.params = params or {}
        self.contours = contours or []
        self.cuts, self.source = tuple(cuts), source

    def __repr__(self):
        return "Shape(%s, mat=%r, src=%s)" % (self.kind, self.material, self.source)


class Scene(object):
    def __init__(self):
        self.shapes = []
        self.hotspots = []  # HOTSPOT / HOTSPOT2 : voir gdl/poignees.py
        self.report = {"commands": {}, "functions": {}, "variables": {}, "macros": {}, "errors": []}

    def add(self, shape):
        self.shapes.append(shape)

    def count_by_kind(self):
        out = {}
        for s in self.shapes:
            out[s.kind] = out.get(s.kind, 0) + 1
        return out


def local_points(s):
    """Points caractéristiques d'une forme, dans son repère local."""
    p, k = s.params, s.kind
    if k in ("block", "brick"):
        a, b, c = p["a"], p["b"], p["c"]
        return [(x, y, z) for x in (0, a) for y in (0, b) for z in (0, c)]
    if k == "cylind":
        r, h = p["r"], p["h"]
        return [(x, y, z) for x in (-r, r) for y in (-r, r) for z in (0, h)]
    if k == "cone":
        r = max(abs(p["r1"]), abs(p["r2"]))
        return [(x, y, z) for x in (-r, r) for y in (-r, r) for z in (0, p["h"])]
    if k == "sphere":
        r = p["r"]
        return [(x, y, z) for x in (-r, r) for y in (-r, r) for z in (-r, r)]
    if k == "ellips":
        r, h = p["r"], p["h"]
        return [(x, y, z) for x in (-r, r) for y in (-r, r) for z in (-h, h)]
    if k in ("prism", "cprism"):
        return [(x, y, z) for c in s.contours for (x, y) in c for z in (0, p["h"])]
    if k == "extrude":
        dx, dy, dz = p["vec"]
        return [(x + t * dx, y + t * dy, t * dz) for c in s.contours for (x, y) in c for t in (0, 1)]
    if k == "revolve":
        pts = [pt for c in s.contours for pt in c]
        if not pts:
            return []
        # profil dans le plan xy, tourné autour de l'axe x
        r = max(abs(y) for _x, y in pts)
        xs = [x for x, _y in pts]
        return [(x, y, z) for x in (min(xs), max(xs)) for y in (-r, r) for z in (-r, r)]
    if k == "tube":
        r = max([abs(v) for c in s.contours for pt in c for v in pt] or [0.0])
        return [(x + dx, y + dy, z + dz) for (x, y, z, _a) in p["path"]
                for dx in (-r, r) for dy in (-r, r) for dz in (-r, r)]
    if k == "poly":
        return [(x, y, 0.0) for c in s.contours for (x, y) in c]
    if k in ("plane", "line", "pline"):
        return list(p["points"])
    if k == "ruled":
        return list(p["top"]) + list(p["bottom"])
    if k == "sweep":
        r = max([abs(t) for c in s.contours for pt in c for t in pt] or [0.0]) * max(1.0, abs(p["scale"]))
        return [(x + dx, y + dy, z + dz) for (x, y, z) in p["path"]
                for dx in (-r, r) for dy in (-r, r) for dz in (-r, r)]
    if k == "elbow":
        R, r = p["r1"], p["r2"]
        return [(x, y, z) for x in (-R - r, R + r) for y in (-r, R + r) for z in (-r, r)]
    if k == "body":
        return list(p["vertices"])
    if k == "text":
        x0, y0 = _ancrage(p)
        return [(x, y, z) for x in (x0, x0 + p["width"]) for y in (y0, y0 + p["height"]) for z in (0.0, p["thick"])]
    if k == "csg":
        return _tree_points(p["tree"])
    return []


def _ancrage(p):
    """Coin bas-gauche du texte selon l'ancrage GDL (1 haut-gauche … 9 bas-droite)."""
    a = int(p.get("anchor") or 1)
    col, lig = (a - 1) % 3, (a - 1) // 3
    return -p["width"] * col / 2.0, -p["height"] * (2 - lig) / 2.0


def _tree_points(t):
    """Points d'un arbre de groupe : union des feuilles pour add, opérande gauche pour sub / isect."""
    if t[0] == "leaf":
        return [M.apply(sh.matrix, q) for sh in t[1] for q in local_points(sh)]
    if t[0] == "add":
        return _tree_points(t[1]) + _tree_points(t[2])
    return _tree_points(t[1])


def bbox_of(shapes):
    pts = []
    for s in shapes:
        for q in local_points(s):
            pts.append(M.apply(s.matrix, q))
    if not pts:
        return None
    xs, ys, zs = zip(*pts)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
