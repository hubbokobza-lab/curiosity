# -*- coding: utf-8 -*-
"""Contours GDL à codes d'état (segments, arcs) -> polylignes échantillonnées.

Codes gérés (série « status » de PRISM_, EXTRUDE, POLY2_ ...) :
  s < 100 et 600+ : point (600+ ouvre un trou) ; -1 : fin du contour ; 100+ : segment
  relatif (dx,dy) ; 200+ : segment (longueur, angle) ; 800 : tangente ; 900 : centre ;
  1000+ : arc tangent jusqu'au point ; 2000+ : arc tangent (rayon, angle) ;
  3000+ : arc centre / départ / point sur le rayon final ; 4000+ : arc centre + angle.
Les autres codes sont ignorés, comme dans Archicad.
"""
from __future__ import division, print_function, absolute_import
import math


def _arc_points(cx, cy, r, a0, sweep, resol):
    n = max(1, int(math.ceil(abs(sweep) / (2.0 * math.pi) * max(3, resol) - 1e-9)))
    return [(cx + r * math.cos(a0 + sweep * (k + 1) / n),
             cy + r * math.sin(a0 + sweep * (k + 1) / n)) for k in range(n)]


def _unit(vx, vy):
    d = math.hypot(vx, vy)
    return (vx / d, vy / d) if d > 1e-12 else None


def contours_from_status(triples, resol=36, warn=None):
    contours, cur = [], []
    P = T = C = None

    def close():
        pts = []
        for p in cur:
            if not pts or abs(p[0] - pts[-1][0]) > 1e-9 or abs(p[1] - pts[-1][1]) > 1e-9:
                pts.append(p)
        if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < 1e-9 and abs(pts[0][1] - pts[-1][1]) < 1e-9:
            pts.pop()
        if len(pts) >= 2:
            contours.append(pts)

    def tangent_after_arc(cx, cy, p, sweep):
        rx, ry = p[0] - cx, p[1] - cy
        t = (-ry, rx) if sweep > 0 else (ry, -rx)
        return _unit(*t)

    for x, y, s in triples:
        s = int(round(s))
        if s == -1:
            kind = 0
        elif 0 <= s < 100:
            kind = 0
        elif s >= 1000:
            kind = (s // 1000) * 1000
        else:
            kind = (s // 100) * 100
        if s == -1:
            if P is None and not cur:
                cur.append((x, y))
            else:
                cur.append((x, y))
            close()
            cur, P, T, C = [], None, None, None
            continue
        if kind == 0:
            if 600 <= s < 700:
                pass
            if P is not None:
                T = _unit(x - P[0], y - P[1]) or T
            cur.append((x, y))
            P = (x, y)
        elif kind == 600:
            if cur:
                close()
            cur, T, C = [(x, y)], None, None
            P = (x, y)
        elif kind == 100:
            P = (P[0] + x, P[1] + y) if P else (x, y)
            T = _unit(x, y) or T
            cur.append(P)
        elif kind == 200:
            a = math.radians(y)
            P = ((P[0] if P else 0.0) + x * math.cos(a), (P[1] if P else 0.0) + x * math.sin(a))
            T = _unit(math.cos(a), math.sin(a)) or T
            cur.append(P)
        elif kind == 800:
            T = _unit(x, y) or T
        elif kind == 900:
            C = (x, y)
        elif kind == 1000 and P is not None:
            Tn = T or (1.0, 0.0)
            dx, dy = x - P[0], y - P[1]
            nx, ny = -Tn[1], Tn[0]
            dn = dx * nx + dy * ny
            if abs(dn) < 1e-10:
                cur.append((x, y))
                T = _unit(dx, dy) or T
            else:
                sgn = (dx * dx + dy * dy) / (2.0 * dn)
                cx, cy = P[0] + sgn * nx, P[1] + sgn * ny
                r = abs(sgn)
                a0 = math.atan2(P[1] - cy, P[0] - cx)
                a1 = math.atan2(y - cy, x - cx)
                if sgn > 0:
                    sweep = (a1 - a0) % (2 * math.pi)
                else:
                    sweep = -((a0 - a1) % (2 * math.pi))
                pts = _arc_points(cx, cy, r, a0, sweep, resol)
                pts[-1] = (x, y)
                cur.extend(pts)
                T = tangent_after_arc(cx, cy, (x, y), sweep)
            P = (x, y)
        elif kind == 2000 and P is not None:
            Tn = T or (1.0, 0.0)
            r, ang = abs(x), math.radians(y)
            sg = 1.0 if ang >= 0 else -1.0
            nx, ny = -Tn[1] * sg, Tn[0] * sg
            cx, cy = P[0] + r * nx, P[1] + r * ny
            a0 = math.atan2(P[1] - cy, P[0] - cx)
            pts = _arc_points(cx, cy, r, a0, ang, resol)
            cur.extend(pts)
            P = pts[-1]
            T = tangent_after_arc(cx, cy, P, ang)
        elif kind == 3000 and P is not None and C is not None:
            r = math.hypot(P[0] - C[0], P[1] - C[1])
            a0 = math.atan2(P[1] - C[1], P[0] - C[0])
            a1 = math.atan2(y - C[1], x - C[0])
            # arc le plus court (Vitrine, Lave-linge, Hotte, ovales, arches des portes cintrées
            # tracées en sens horaire) ; point final confondu avec le départ : cercle complet
            sweep = (a1 - a0) % (2 * math.pi)
            if sweep > math.pi + 1e-9:
                sweep -= 2 * math.pi
            if abs(sweep) < 1e-9:
                sweep = 2 * math.pi
            pts = _arc_points(C[0], C[1], r, a0, sweep, resol)
            cur.extend(pts)
            P = pts[-1]
            T = tangent_after_arc(C[0], C[1], P, sweep)
        elif kind == 4000 and C is not None:
            if P is None:
                P = (C[0] + abs(x), C[1])
                cur.append(P)
            r = math.hypot(P[0] - C[0], P[1] - C[1])
            a0 = math.atan2(P[1] - C[1], P[0] - C[0])
            sweep = math.radians(y)
            pts = _arc_points(C[0], C[1], r, a0, sweep, resol)
            cur.extend(pts)
            P = pts[-1]
            T = tangent_after_arc(C[0], C[1], P, sweep)
        else:
            # code inconnu (400+ au lieu de 4000+ dans la Table de cuisson à gaz, 777 ou -6 servant de
            # marqueur de fin de PUT) : Archicad n'en tient pas compte, on ignore le point.
            pass
    if cur:
        close()
    return contours
