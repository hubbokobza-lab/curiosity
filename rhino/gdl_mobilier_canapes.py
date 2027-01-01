# -*- coding: utf-8 -*-
"""Canapés, lits de repos, poufs, repose-pieds, tabourets de bois et salons d'extérieur relevés sur plans cotés.

Dessin autour de l'axe x = 0, l'avant vers y = 0, puis calage aux cotes relevées (fiche cale=True).
Voir gdl_mobilier_outils pour les outils. Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
from gdl_mobilier_outils import PI, ellipse, courbe, rect, grille_fermee, fiche, choix, longueur, _lisse
from gdl_mobilier_assises import BOIS, ETOFFES, METAUX, TRESSES, ESSENCE, METAL, TRESSE, etoffe, pieds, pastille
from gdl_matieres import PIED_FONCE, ACIER_NOIR, LIN, TECK, CORDE_GRISE, LAITON

TABLE = lambda T: (lambda v: T[v["format"]][:3])
COTE = choix("cote", "Côté fermé", ("gauche", "Gauche"), ("droite", "Droite"))


def miroir(e):
    """Retourne la pièce de gauche à droite, faces comprises."""
    out = []
    for m, c, k in e.out:
        m.Transform(rg.Transform.Scale(rg.Plane.WorldXY, -1.0, 1.0, 1.0))
        if m.Volume() < 0:
            m.Flip(True, True, True)
        out.append((m, c, k))
    e.out[:] = out


def coussin(e, x, y, z, L, P, H, incl, mat, k=0.06, n=12):
    """Coussin posé : milieu du bord bas en (x, y, z), L large, P haut ou profond, H épais ; incl : 0 couché, 90 debout."""
    c, s = math.cos(math.radians(incl)), math.sin(math.radians(incl))
    Q = [(y + P * t * c - H / 2.0 * s, z + P * t * s + H / 2.0 * c, L / 2.0, 0.0) for t in (0.0, 0.33, 0.67, 1.0)]
    m = e.coque(Q, H, mat, k, n, n)
    m.Translate(x, 0, 0)
    return m


# ----------------------------------------------------------------------------
# Canapés
# ----------------------------------------------------------------------------
CUBE = {"1": (0.86, 0.835, 0.70), "2": (1.62, 0.835, 0.70), "3": (2.22, 0.835, 0.70)}


def canape_cubique(e):
    """Boîte rembourrée aux faces intérieures inclinées, sur quatre pieds de tube : fauteuil, 2 ou 3 places."""
    A, B, Z = CUBE[e.v["format"]]
    et, a, h, zb = e.mat("etoffe", ETOFFES), A / 2.0, 0.40, 0.17
    # caisse : dehors droit, dedans en biais jusqu'à l'assise, l'avant ouvert à hauteur d'assise
    e.garni(-a + 0.10, a - 0.10, 0, B - 0.002, zb, h - 0.035, et, 0.004, 0.0, 10)
    ep_h, ep_b = 0.075, 0.20

    e.bloc(-a + 0.003, a - 0.003, 0.002, ep_b, h - 0.118, Z, et, 0.014, 0.014, lambda x, y, z: rg.Point3d(-x, B - y * (1 - 0.62 * (z - h + 0.12) / (Z - h + 0.12)), z), 4)
    for s in (-1, 1):
        def bras(x, y, z, s=s):
            t = max(0.0, (z - h + 0.12) / (Z - h + 0.12))
            u = y * (1 - 0.62 * t)
            return rg.Point3d(s * (a - u), -s * x + B / 2.0 - 0.0, z)
        e.bloc(-B / 2.0, B / 2.0, 0, ep_b, zb, Z - 0.001, et, 0.014, 0.014, bras, 9)
    e.garni(-a + ep_b - 0.03, a - ep_b + 0.03, 0.012, B - ep_b + 0.03, h - 0.08, h, et, 0.020, 0.0, 14)
    for s in (-1, 1):
        for y in (0.10, B - 0.10):
            e.tube([(s * (a - 0.10), y, 0), (s * (a - 0.10), y, zb + 0.02)], 0.011, e.mat("acier", METAUX), 14)


CAPI = {"1": (0.935, 0.81, 0.83), "3": (1.985, 0.81, 0.83)}


def canape_coque(e):
    """Coque basse aux joues en biais, dossiers ronds plus hauts qu'elle, pieds de bois tourné."""
    A, B, Z = CAPI[e.v["format"]]
    et, mat, a = e.mat("etoffe", ETOFFES), e.mat("bois", BOIS), A / 2.0
    zb, h, zc = 0.20, 0.37, 0.64
    e.garni(-a + 0.02, a - 0.02, 0.012, B - 0.02, zb, h - 0.09, et, 0.004, 0.0, 10)
    ep = 0.045
    for s in (-1, 1):                        # joues : hautes derrière, basses devant
        def joue(x, y, z, s=s):
            t = y / B
            z1 = 0.50 + (zc - 0.50) * t
            return rg.Point3d(s * (a - x), s * (y - B / 2.0) + B / 2.0 if s > 0 else y, zb + (z - zb) * (z1 - zb) / (zc - zb)) if s > 0 else rg.Point3d(-(a - x), B - y, zb + (z - zb) * ((0.50 + (zc - 0.50) * (1 - t)) - zb) / (zc - zb))
        e.bloc(0, ep, 0, B, zb, zc, et, 0.012, 0.012, joue, 4)
    e.bloc(-a + 0.003, a - 0.003, B - ep, B - 0.002, zb + 0.001, zc - 0.001, et, 0.012, 0.012)
    nb = 1 if A < 1.2 else 2
    w = a - ep - 0.006
    for i in range(nb):
        l = 2 * w / nb
        c = -w + l * (i + 0.5)
        e.garni(c - l / 2.0 + 0.003, c + l / 2.0 - 0.003, 0.0, B - 0.12, h - 0.095, h + 0.02, et, 0.014, 0.0, 14)
        m = e.coque([(B - 0.24, h - 0.01, l / 2.0 - 0.004, 0.0), (B - 0.21, h + 0.17, l / 2.0 - 0.004, 0.0), (B - 0.165, h + 0.33, l / 2.0 - 0.006, 0.0), (B - 0.135, Z - 0.004, l / 2.0 - 0.02, 0.0)], 0.170, et, 0.20, 18, 18)
        m.Translate(c, 0, 0)
    if nb > 1:
        for s in (-1, 1):
            e.galet(0.055, 0.20, 0.16, lambda x, y, z, s=s: rg.Point3d(s * (w - 0.075 + x - 0.25 * (z)), B - 0.42 + y, h + 0.165 + z), et, 2.3, 2.3)
    else:
        coussin(e, 0, B - 0.345, h + 0.02, 0.46, 0.30, 0.12, 78, et, 0.2)
    for x in ((a - 0.10,) if nb == 1 else (a - 0.12, 0.0)):
        for s in ((-1, 1) if x else (1,)):
            for y in (0.08, B - 0.10):
                e.fuseau((s * (x + (0.012 if x else 0)), y - (0.01 if y < 0.3 else -0.01), 0), (s * x, y, zb + 0.01), 0.014, 0.022, mat, 18)


MODULE = {"canape": (2.47, 0.86, 0.705), "droit": (0.75, 0.86, 0.705), "angle": (0.86, 0.86, 0.705), "meridienne": (1.29, 0.86, 0.70), "bout": (1.29, 0.86, 0.70)}


def _rouleau(e, axe, et, z0, z1, ep):
    """Dossier en rouleau qui suit l'axe [(x, y)] : nu droit derrière, rond devant, un peu étranglé au pied."""
    e.saucisse([(x, y, (z0 + z1) / 2.0) for x, y in axe], ep, z1 - z0, et, 20, 3.4, bout=0.012)


def _module(e, sorte, x0, L, B, h, zb, Z, et):
    """Un module de canapé dont le coin gauche avant est en (x0, 0)."""
    ep = 0.245
    r = 0.012
    e.bloc(x0 + 0.001, x0 + L - 0.001, 0, B, zb, h - 0.03, et, r, 0.035)
    y = B - ep / 2.0
    if sorte == "droit":
        e.garni(x0 + 0.001, x0 + L - 0.001, 0.004, B - 0.10, h - 0.10, h, et, 0.012, 0.0, 12)
        _rouleau(e, [(x0 + 0.001 + (L - 0.002) * i / 4.0, y) for i in range(5)], et, h - 0.05, Z, ep)
        return
    if sorte == "bout":                      # dossier arrêté avant le bout ouvert
        e.garni(x0 + 0.001, x0 + L - 0.001, 0.004, B - 0.004, h - 0.10, h, et, 0.012, 0.0, 14)
        _rouleau(e, [(x0 + 0.001 + (0.86 - 0.002) * i / 4.0, y) for i in range(5)], et, h - 0.05, Z, ep)
        return
    f = 0.86 if sorte == "meridienne" else L
    e.garni(x0 + 0.02, x0 + L - 0.001, 0.004, B - (0.10 if sorte == "angle" else 0.004), h - 0.10, h, et, 0.012, 0.0, 14)
    x = x0 + ep / 2.0
    k = 0.16
    n = e.nb(10, 3)
    axe = [(x, 0.002 + (y - k) * i / 4.0) for i in range(5)]
    axe += [(x + k - k * math.cos(PI / 2 * i / n), y - k + k * math.sin(PI / 2 * i / n)) for i in range(1, n + 1)]
    axe += [(x + k + (x0 + f - x - k - 0.001) * i / 4.0, y) for i in range(1, 5)]
    _rouleau(e, axe, et, h - 0.05, Z, ep)


def canape_modules(e):
    """Module de canapé à dossier en rouleau : droit, angle, méridienne, bout ouvert, ou canapé de trois modules."""
    f = e.v["format"]
    A, B, Z = MODULE[f][0], float(e.v["profondeur"]), MODULE[f][2]
    et, h, zb = e.mat("etoffe", ETOFFES), 0.405, 0.045
    L = {"angle": B}.get(f, A)
    if f == "canape":
        L = 0.75 + 2 * B
        _module(e, "droit", -0.375, 0.75, B, h, zb, Z, et)
        _module(e, "angle", 0.375, B, B, h, zb, Z, et)
        miroir(e)
        d = list(e.out)
        e.out[:] = []
        _module(e, "angle", 0.375, B, B, h, zb, Z, et)
        # l'angle de droite est le miroir de celui de gauche
        g = list(e.out)
        e.out[:] = d[:len(d) - len(g)]
        a = []
        for m, c, k in g:
            m.Translate(-0.375 - B - 0.375, 0, 0)
            a.append((m, c, k))
        e.out.extend(a)
        b = [(m.DuplicateMesh(), c, k) for m, c, k in a]
        garde = list(e.out)
        e.out[:] = b
        miroir(e)
        e.out[:] = garde + e.out
    else:
        _module(e, f, -L / 2.0, L, B, h, zb, Z, et)
        if e.v["cote"] == "droite":
            miroir(e)
    for s in (-1, 1):
        for y in (0.10, B - 0.10):
            e.bloc(s * (L / 2.0 - 0.10) - 0.03, s * (L / 2.0 - 0.10) + 0.03, y - 0.03, y + 0.03, 0, zb + 0.005, PIED_FONCE, 0.002)


def _mod(v):
    A, _b, Z = MODULE[v["format"]]
    B = float(v["profondeur"])
    return {"canape": 0.75 + 2 * B, "angle": B}.get(v["format"], A), B, Z


def banquette_repas(e):
    """Banquette de table à dossier en rouleau, haute, sur pieds de tube ; élément droit ou d'angle."""
    f = e.v["format"]
    angle = f == "angle"
    L, B, Z = (0.75 if angle else e.A), 0.75, 0.79
    et, h, zb = e.mat("etoffe", ETOFFES), 0.48, 0.245
    _module(e, "angle" if angle else "droit", -L / 2.0, L, B, h, zb, Z, et)
    if angle and e.v["cote"] == "droite":
        miroir(e)
    n = 1 if L < 2.4 else 2
    for i in range(n + 1):
        x = -L / 2.0 + 0.08 + (L - 0.16) * i / float(n)
        for y in (0.08, B - 0.08):
            e.tube([(x, y, 0), (x, y, zb + 0.01)], 0.011, e.mat("acier", METAUX), 14)


MOLLE = {"1": (0.94, 0.88, 0.75), "2": (1.78, 0.88, 0.74), "3": (2.28, 0.88, 0.72)}


def canape_coussins(e):
    """Caisse droite tapissée et coussins libres : assise, dossiers et joues."""
    A, B, Z = MOLLE[e.v["format"]]
    et, a, h, ep, zc = e.mat("etoffe", ETOFFES), A / 2.0, 0.40, 0.045, 0.61
    zb = 0.05
    e.bloc(-a + 0.004, a - 0.004, 0.034, B - 0.004, zb + 0.002, h - 0.14, et, 0.010, 0.015)
    for s in (-1, 1):
        e.bloc(min(s * (a - ep), s * a), max(s * (a - ep), s * a), 0.03, B, zb, zc, et, 0.012, 0.015)
    e.bloc(-a + 0.003, a - 0.003, B - ep, B - 0.002, zb + 0.001, zc - 0.001, et, 0.012, 0.015)
    w = a - ep - 0.004
    e.garni(-w, w, 0.0, B - ep - 0.004, h - 0.145, h, et, 0.018, 0.0, 14)
    nb = int(e.v["format"])
    nb = max(1, nb - 1) if nb == 3 else nb
    for i in range(nb):
        l = 2 * w / nb
        coussin(e, -w + l * (i + 0.5), B - ep - 0.125, h - 0.02, l - 0.01, Z - h + 0.015, 0.17, 81, et, 0.12, 14)
    for s in (-1, 1):
        e.galet(0.062, 0.265, 0.135, lambda x, y, z, s=s: rg.Point3d(s * (w - 0.070 + x - 0.20 * z), 0.40 + y, h + 0.125 + z), et, 2.8, 2.5)
    for s in (-1, 1):
        for y in (0.12, B - 0.10):
            e.bloc(s * (a - 0.10) - 0.025, s * (a - 0.10) + 0.025, y - 0.025, y + 0.025, 0, zb + 0.005, PIED_FONCE, 0.002)


def canape_voile(e):
    """Grande assise aux bouts relevés, dossier en trapèze, châssis de barres d'acier."""
    A, B, Z = e.A, e.B, e.Z
    et, a, m = e.mat("etoffe", ETOFFES), A / 2.0, e.mat("acier", METAUX)

    def assise(u, v):
        x = 2 * u - 1
        z = 0.31 + 0.125 * abs(x) ** 5
        return rg.Point3d(a * x, 0.02 + 0.70 * v - 0.012 * math.sin(PI * u) * (1 - v), z + 0.035 * (1 - v) - 0.02 * v)
    e.nappe(assise, 40, 12, lambda u, v: 0.115 - 0.055 * abs(2 * u - 1) ** 3, et)

    def dos(u, v):
        x = 2 * u - 1
        w = a * (0.96 - 0.30 * min(1.0, 1.9 * v) ** 0.8)
        z = 0.345 + 0.09 * abs(x) ** 5 * (1 - v) + (Z - 0.02 - 0.345) * v
        y = 0.62 + (B - 0.62 - 0.045) * v + 0.06 * (1 - v) * 0
        return rg.Point3d(w * x, y, z)
    e.nappe(dos, 40, 16, lambda u, v: 0.120 - 0.045 * v, et)
    for s in (-1, 1):
        x = s * 0.31 * A
        e.latte((x, 0.10, 0), (x, 0.10, 0.27), 0.030, 0.012, m, (1, 0, 0))
        e.latte((x, B - 0.16, 0), (x, 0.64, 0.30), 0.030, 0.012, m, (1, 0, 0))
        e.latte((x, 0.09, 0.262), (x, 0.70, 0.262), 0.030, 0.012, m, (0, 0, 1))
        e.latte((x, 0.10, 0.015), (s * 0.455 * A, 0.12, 0.315), 0.030, 0.012, m, (0, 1, 0))
        e.latte((x, B - 0.16, 0.015), (s * 0.455 * A, 0.60, 0.315), 0.030, 0.012, m, (0, 1, 0))
    for y in (0.14, 0.60):
        e.latte((-0.31 * A, y, 0.262), (0.31 * A, y, 0.262), 0.030, 0.012, m, (0, 0, 1))


AILES = {"3": (2.55, 0.77, 0.84), "2": (2.13, 0.77, 0.84)}


def canape_ailes(e):
    """Dossier enveloppant piqué de boutons, détaché de l'assise, sur châssis de bois à trois paires de pieds."""
    A, B, Z = AILES[e.v["format"]]
    et, mat, a = e.mat("etoffe", ETOFFES), e.mat("bois", BOIS), A / 2.0
    w, h = a - 0.10, 0.44
    e.garni(-w, w, 0.0, 0.62, h - 0.135, h, et, 0.012, 0.0, 14)
    ep, r = 0.085, 0.27

    def dos(u, v):
        n = 0.20                             # part du contour prise par chaque aile
        q = min(u, 1 - u) / n
        if q >= 1:
            t = (u - n) / (1 - 2 * n)
            x, y = -(a - r) + 2 * (a - r) * t, B - ep / 2.0 - 0.02
            s = 1.0
        else:
            g = PI / 2 * min(1.0, q)
            x, y = -(a - r) - (r - ep / 2.0) * math.cos(g), B - ep / 2.0 - 0.02 - 0.285 * (1 - math.sin(g))
            x = x if u < 0.5 else -x
            s = math.sin(g)
        z0 = h - 0.045 + 0.05 * (1 - s)
        z1 = Z - 0.004 - 0.0 * s - 0.035 * (1 - s) - 0.022 * s * (1 if q >= 1 else q)
        return rg.Point3d(x * (0.975 + 0.025 * v), y - 0.075 * (1 - v), z0 + (z1 - z0) * v)
    e.nappe(dos, 52, 12, ep, et)
    if e.fin:
        nb = 13 if A > 2.3 else 11
        for j in range(3):
            for i in range(nb - (j % 2)):
                u = 0.22 + 0.56 * (i + 0.5 * (j % 2)) / (nb - 1.0)
                q = dos(u, 0.32 + 0.24 * j)
                e.globe(q.X, q.Y - ep / 2.0 - 0.001, q.Z, 0.010, et, 6)
    for x in (-w + 0.20, 0.0, w - 0.20):
        e.latte((x, 0.055, 0), (x, 0.07, h - 0.13), 0.042, 0.042, mat, (0, 1, 0))
        e.latte((x, B - 0.02, 0), (x, B - 0.115, h - 0.02), 0.042, 0.042, mat, (0, 1, 0))
        e.latte((x, 0.05, h - 0.165), (x, B - 0.10, h - 0.225), 0.042, 0.050, mat, (0, 0, 1))
    for y, z in ((0.10, h - 0.165), (B - 0.20, h - 0.205)):
        e.latte((-w + 0.16, y, z), (w - 0.16, y, z), 0.028, 0.045, mat, (0, 0, 1))


def lit_repos(e):
    """Matelas mince sur deux longerons de bois, consoles et pieds de métal."""
    A, B, Z = e.A, e.B, e.Z
    mat, m, et = e.mat("bois", BOIS), e.mat("acier", METAUX), e.mat("etoffe", ETOFFES)
    a = A / 2.0
    e.garni(-a + 0.006, a - 0.006, 0.028, B - 0.028, Z - 0.075, Z, et, 0.010, 0.0, 14)
    for y in (0.012, B - 0.012):
        e.bloc(-a, a, y - 0.012, y + 0.012, Z - 0.075, Z - 0.030, mat, 0.004)
    for s in (-1, 1):
        x = s * (a - 0.33)
        for y in (0.045, B - 0.045):
            e.tube([(x, y, 0), (x, y, Z - 0.075)], 0.014, m, 16)
            for g in (-1, 1):
                e.fer([((x, y, Z - 0.115), 0, 0), ((x + g * 0.05, y, Z - 0.082), 0.03, 0.5), ((x + g * 0.16, y, Z - 0.080), 0, 0)], 0.007, m)
        e.tube([(x, 0.045, Z - 0.085), (x, B - 0.045, Z - 0.085)], 0.011, m)
        e.tube([(x, 0.045, Z - 0.21), (x, B - 0.045, Z - 0.21)], 0.009, m)


GALBE = {"4": (2.573, 0.80, 0.77), "lounge": (2.069, 1.0715, 0.773), "module": (1.353, 1.042, 0.773)}


def canape_galbe(e):
    """Canapé rond : un seul bourrelet fait le dossier et les accoudoirs ; ou module d'angle."""
    f = e.v["format"]
    A, B, Z = GALBE[f]
    et, a = e.mat("etoffe", ETOFFES), A / 2.0
    h, z0, ep = 0.424, 0.045, 0.185
    r = 0.42 if f != "module" else 0.46
    yb = B - ep / 2.0
    n = e.nb(20, 6)

    def bout(s):
        P = []
        for i in range(n + 1):
            w = math.radians(-26 + 116.0 * i / n)
            P.append((s * (a - r) + s * (r - ep / 2.0) * math.cos(w), yb - (r - 0.02) + (r - 0.02) * math.sin(w)))
        return P
    G = bout(-1)
    if f != "module":
        axe = G + bout(1)[::-1]
    else:
        axe = G + [(a - 0.002, yb)]
    # points réguliers sur le long pan
    ax2 = []
    for p, q in zip(axe, axe[1:]):
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        k = max(1, int(d / 0.16))
        ax2 += [(p[0] + (q[0] - p[0]) * i / float(k), p[1] + (q[1] - p[1]) * i / float(k)) for i in range(k)]
    ax2.append(axe[-1])
    lng = [0.0]
    for p, q in zip(ax2, ax2[1:]):
        lng.append(lng[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))

    def haut(t):
        d = min(t, 1 - t if f != "module" else 1.0) * lng[-1]
        return Z - z0 - 0.10 * max(0.0, 1 - d / 0.65) ** 1.6
    e.saucisse([(x, y, z0 + haut(l / lng[-1]) / 2.0) for (x, y), l in zip(ax2, lng)], ep, haut, et, 22, 3.0, bout=0.085)
    yf = 0.0
    x0, x1 = -a + ep * 0.55, (a - ep * 0.55) if f != "module" else a - 0.002
    rr = 0.30
    C = rect(x0, x1, yf, B - ep * 0.6, rr, e.nb(12, 3))
    if f == "module":
        C = [(x if y > 0.0 and x < x1 - rr or x < 0 else x1 - (x1 - x) * 0.02, y) for x, y in C]
        C = [(x, y) for x, y in rect(x0, x1 + rr, yf, B - ep * 0.6, rr, e.nb(12, 3))]
        C = [(min(x, x1), y) for x, y in C]
        C = [p for i, p in enumerate(C) if abs(p[0] - C[i - 1][0]) + abs(p[1] - C[i - 1][1]) > 1e-4 and not (p[0] >= x1 and 0.0005 < p[1] < B - ep * 0.6 - 0.0005)]
    e.galette(C, z0, h, et, 0.060, 0.02)
    e.galette([(x * 0.93, 0.03 + y * 0.90) for x, y in C], 0, z0 + 0.01, PIED_FONCE, 0)
    if f == "module" and e.v["cote"] == "droite":
        miroir(e)


def canape_corbeille(e):
    """Canapé bas : coque tressée d'un seul tenant, coussins, quatre pieds de bois."""
    A, B, Z = e.A, e.B, e.Z
    t, mat, a = e.mat("tresse", TRESSES), e.mat("bois", BOIS), A / 2.0
    h0 = 0.265

    n = e.pair(72, 20)
    C = ellipse(0, B / 2.0, a - 0.014, B / 2.0 - 0.014, n, 3.0)

    def z1(x, y):                            # bord : bas devant, haut derrière
        q = max(0.0, min(1.0, (y - 0.10) / (0.60 * B)))
        return h0 + 0.030 + (Z - 0.012 - h0 - 0.030) * q * q * (3 - 2 * q)
    an = []
    for k, u in ((0.84, 0.0), (0.93, 0.05), (0.975, 0.25), (0.99, 0.6), (1.0, 1.0)):
        an.append([rg.Point3d(x * k, B / 2.0 + (y - B / 2.0) * k, h0 + (z1(x, y) - h0) * u) for x, y in C])
    for k, u in ((0.985, 1.0), (0.972, 0.6), (0.955, 0.25), (0.92, 0.07), (0.83, 0.03)):
        an.append([rg.Point3d(x * k, B / 2.0 + (y - B / 2.0) * k, h0 + (z1(x, y) - h0) * u + 0.006) for x, y in C])
    m = grille_fermee(an, rg.Point3d(0, B / 2.0, h0), rg.Point3d(0, B / 2.0, h0 + 0.014))
    e.pose(m, t)
    e.tube([(x * 0.993, B / 2.0 + (y - B / 2.0) * 0.993, z1(x, y)) for x, y in C], 0.012, t, 10, True)
    w = a - 0.10
    e.galette([(x * 0.945, B / 2.0 - 0.012 + (y - B / 2.0) * 0.90) for x, y in C], h0 + 0.012, h0 + 0.155, LIN, 0.035, 0.012)
    for s in (-1, 1):
        coussin(e, s * w / 2.0, B - 0.235, h0 + 0.15, w - 0.05, 0.36, 0.14, 76, LIN, 0.14, 12)
    pieds(e, (a - 0.24, 0.16, a - 0.24, B - 0.17), (a - 0.15, 0.10, a - 0.15, B - 0.09), h0 + 0.01, 0.013, 0.020, mat)


def banc_pastilles(e):
    """Banc double à assises et dossiers en galets, sur châssis de tube."""
    A, B, Z = e.A, e.B, e.Z
    et, m, h = e.mat("etoffe", ETOFFES), e.mat("acier", METAUX), 0.44
    a = A / 2.0
    nb = max(1, int(round(A / 1.35)))
    l = A / nb
    r = 0.011
    for y in (0.09, 0.36):
        e.tube([(-a + 0.06, y, h - 0.085), (a - 0.06, y, h - 0.085)], r, m)
    for i in range(nb + 1):
        x = -a + 0.05 + (A - 0.10) * i / float(nb)
        e.fer([((x, 0.02, 0), 0, 0), ((x, 0.07, h - 0.085), 0.04, 0.55), ((x, 0.39, h - 0.085), 0.04, 0.55), ((x, B - 0.09, 0), 0, 0)], r, m, 12)
    for i in range(nb):
        c = -a + l * (i + 0.5)
        q = l / 2.0 - 0.012
        e.coque([(0.004, h - 0.040, q, 0), (0.16, h - 0.030, q, 0), (0.30, h - 0.034, q, 0), (0.45, h - 0.044, q, 0)], 0.080, et, 0.10, 18, 12).Translate(c, 0, 0)
        e.coque([(B - 0.115, Z - 0.325, q, 0), (B - 0.085, Z - 0.21, q, 0), (B - 0.065, Z - 0.11, q, 0), (B - 0.040, Z - 0.004, q, 0)], 0.080, et, 0.10, 18, 12).Translate(c, 0, 0)
        for g in (-0.22, 0.22):
            e.fer([((c + g, 0.34, h - 0.085), 0, 0), ((c + g, B - 0.055, h - 0.080), 0.05, 0.55), ((c + g, B - 0.018, h + 0.20), 0, 0)], 0.009, m)


# ----------------------------------------------------------------------------
# Poufs, repose-pieds et tabourets
# ----------------------------------------------------------------------------
POUF = {"75": (0.75, 0.75, 0.405), "86": (0.86, 0.86, 0.405), "96": (0.96, 0.96, 0.405)}


def pouf_carre(e):
    A, B, Z = POUF[e.v["format"]]
    et, a = e.mat("etoffe", ETOFFES), A / 2.0
    e.bloc(-a, a, 0, B, 0.045, Z - 0.05, et, 0.012, 0.035)
    e.garni(-a + 0.003, a - 0.003, 0.003, B - 0.003, Z - 0.13, Z - 0.006, et, 0.012, 0.0, 14)
    for s in (-1, 1):
        for y in (0.13, B - 0.13):
            e.bloc(s * (a - 0.13) - 0.03, s * (a - 0.13) + 0.03, y - 0.03, y + 0.03, 0, 0.05, PIED_FONCE, 0.002)


TRONC = {"rond": (0.60, 0.60, 0.42), "ovale": (0.89, 0.70, 0.42)}


GALET = {"long": (1.467, 0.753, 0.37), "rond": (0.60, 0.60, 0.37)}


def pouf_galbe(e):
    """Pouf très arrondi, long ou rond, socle en retrait et petits patins ; assorti au canapé et au fauteuil galbés."""
    A, B, Z = GALET[e.v["format"]]
    a, b, c, z0 = A / 2.0, B / 2.0, B / 2.0, 0.0665
    et = e.mat("etoffe", ETOFFES)
    n = e.pair(72, 20)
    C = ellipse(0, c, a, b, n) if A == B else rect(-a, a, 0, B, b - 0.0005, e.nb(16, 5))
    d = 0.150 if A > B else 0.140            # largeur de l'arrondi, en plan
    k = e.nb(10, 4)
    an = []
    for i in range(2 * k + 1):
        w = -PI / 2 + PI * i / (2.0 * k)
        t = d * (1 - math.cos(w) ** 0.75) if i not in (0, 2 * k) else d
        z = z0 + (Z - 0.008 - z0) * (0.5 + 0.5 * math.sin(w))
        L = []
        for x, y in C:                       # recul vers l'axe du pouf, constant tout autour
            ax = max(-a + b, min(a - b, x))
            g = 1 - t / b
            L.append(rg.Point3d(ax + (x - ax) * g, c + (y - c) * g, z))
        an.append(L)
    e.pose(grille_fermee(an, rg.Point3d(0, c, z0), rg.Point3d(0, c, Z)), et)
    e.galette([(x * (1 - 0.17 * b / a), c + (y - c) * 0.83) for x, y in C], 0.010, z0 + 0.004, PIED_FONCE, 0)
    for s in (-1, 1):
        for y in (0.30 * B, 0.70 * B):
            e.tour(s * (a - 0.62 * b), y, [(0, 0), (0.020, 0), (0.020, 0.012), (0, 0.012)], PIED_FONCE, 20)


def pouf_tronc(e):
    """Pouf rond ou ovale plus étroit en bas, dessus bombé."""
    A, B, Z = TRONC[e.v["format"]]
    et = e.mat("etoffe", ETOFFES)
    C = ellipse(0, B / 2.0, A / 2.0, B / 2.0, e.pair(64, 16))
    P = [(0.80, 0.035), (0.815, 0.050), (0.90, 0.17), (0.975, 0.29), (1.0, 0.345), (0.985, 0.372), (0.93, 0.388), (0.70, 0.407), (0.40, 0.416)]
    e.pose(grille_fermee([[rg.Point3d(x * k, B / 2.0 + (y - B / 2.0) * k, z) for x, y in C] for k, z in P], rg.Point3d(0, B / 2.0, 0.035), rg.Point3d(0, B / 2.0, Z)), et)
    for i in range(4):
        w = PI / 4 + PI / 2 * i
        x, y = 0.60 * A / 2.0 * math.cos(w), B / 2.0 + 0.60 * B / 2.0 * math.sin(w)
        e.tour(x, y, [(0, 0), (0.022, 0), (0.022, 0.04), (0, 0.04)], PIED_FONCE, 20)


REPOSE = {"rouleaux": (0.74, 0.555, 0.40), "coquille": (0.56, 0.44, 0.38), "corolle": (0.46, 0.41, 0.36), "selle": (0.75, 0.45, 0.40), "bloc": (0.51, 0.42, 0.39)}


def repose_pieds(e):
    """Repose-pieds : coussin de cuir ou de laine sur pieds de bois, cinq formes assorties aux fauteuils."""
    f = e.v["format"]
    A, B, Z = REPOSE[f]
    et, mat, a = e.mat("etoffe", ETOFFES), e.mat("bois", BOIS), A / 2.0
    if f == "rouleaux":
        e.coque([(0.02, Z - 0.075, a, 0), (B / 2.0, Z - 0.055, a, 0), (B - 0.02, Z - 0.075, a, 0)], 0.105, et, 0.05, 18, 14)
        for s in (-1, 1):
            for y in (0.13, B - 0.13):
                e.tour(s * (a - 0.13), y, [(0, 0), (0.033, 0), (0.035, 0.003), (0.035, Z - 0.10), (0, Z - 0.10)], mat, 28)
        for y in (0.13, B - 0.13):
            e.latte((-a + 0.13, y, Z - 0.16), (a - 0.13, y, Z - 0.16), 0.028, 0.070, mat, (0, 0, 1))
    elif f in ("coquille", "selle"):
        g = 0.022 if f == "coquille" else 0.03
        e.coque([(0.004, Z - 0.060, a - 0.018, g), (B / 2.0, Z - 0.048, a - 0.012, g), (B - 0.004, Z - 0.060, a - 0.018, g)], 0.065, et, 0.40 if f == "coquille" else 0.18, 18, 14)
        x = a - (0.075 if f == "coquille" else 0.035)
        for s in (-1, 1):
            for y in (0.055, B - 0.055):
                e.fuseau((s * (x + 0.012), y + (-0.012 if y < 0.2 else 0.012), 0), (s * x, y, Z - 0.075 + (0.03 if f == "selle" else 0)), 0.012, 0.018, mat, 16)
            e.latte((s * x, 0.055, Z - 0.10), (s * x, B - 0.055, Z - 0.10), 0.022, 0.040, mat, (0, 0, 1))
        for y in (0.055, B - 0.055):
            n = e.nb(10, 3)
            e.saucisse([(x * u, y, Z - 0.115 - 0.018 * (1 - u * u)) for u in [2.0 * i / n - 1 for i in range(n + 1)]], 0.022, 0.034, mat, 12, 4.0, bout=0.0)
    elif f == "corolle":
        def dessus(k):
            return [(0.012, Z - 0.095, a * 0.78, 0.0), (B * 0.45, Z - 0.060, a, 0.004), (B - 0.012, Z - 0.030, a * 0.92, 0.004)]
        e.coque(dessus(0), 0.075, et, 0.24, 18, 14)
        for x, y, xb, yb in ((-0.12, 0.11, -0.175, 0.05), (0.12, 0.11, 0.175, 0.05), (0.0, B - 0.10, 0.0, B - 0.03)):
            e.fuseau((xb, yb, 0), (x, y, Z - 0.075), 0.012, 0.022, mat, 16)
    else:
        e.garni(-a, a, 0, B, Z - 0.185, Z, et, 0.016, 0.004, 14)
        for s in (-1, 1):
            for y in (0.075, B - 0.075):
                e.fuseau((s * (a - 0.065), y + (-0.012 if y < 0.2 else 0.012), 0), (s * (a - 0.085), y, Z - 0.17), 0.014, 0.024, mat, 16)


TAILLE = {"56": (0.32, 0.33, 0.56), "72": (0.40, 0.48, 0.72)}


def tabouret_taille(e):
    """Tabouret de charpentier : planche étroite sur quatre lattes croisées en A."""
    A, B, Z = TAILLE[e.v["format"]]
    mat, a = e.mat("bois", BOIS), A / 2.0
    t = 0.030
    e.bloc(-a, a, B / 2.0 - 0.0435, B / 2.0 + 0.0435, Z - t, Z, mat, 0.003)
    for s in (-1, 1):
        x = s * (a - 0.028)
        for g, d in ((-1, 0.0), (1, 0.0)):   # deux lattes par bout, l'une plus longue
            yb = B / 2.0 + g * (B / 2.0 - 0.030)
            e.bloc(x - 0.016 + g * s * 0.0, x + 0.016, -0.030, 0.030, 0, Z - t, mat, 0.002, None,
                   lambda X, Y, z, yb=yb, g=g: rg.Point3d(X, yb + (B / 2.0 + g * 0.016 - yb) * z / (Z - t) + Y * (1.0 if z < 0.7 * Z else 0.62), z), 4)
    e.latte((-a + 0.04, B / 2.0 - B * 0.34, 0.17), (a - 0.04, B / 2.0 - B * 0.34, 0.17), 0.022, 0.045, mat, (0, 0, 1))
    e.latte((-a + 0.04, B / 2.0, Z - t - 0.035), (a - 0.04, B / 2.0, Z - t - 0.035), 0.022, 0.070, mat, (0, 0, 1))


SELLE = {"bas": (0.55, 0.36, 0.52), "comptoir": (0.55, 0.36, 0.71), "bar": (0.55, 0.36, 0.79)}


def tabouret_selle(e):
    """Assise de bois massif sculptée en selle, trois pieds ronds qui la traversent."""
    A, B, Z = SELLE[e.v["format"]]
    m2 = e.mat("bois", BOIS)
    pied = e.mat("pieds", dict(BOIS, assorti=m2))
    a = 0.235
    n = e.nb(26, 9)

    def dessus(x, y):
        return Z - 0.004 - 0.050 * (1 - (x / a) ** 2) * (0.55 + 0.45 * math.cos(PI * min(1.0, abs(y - 0.14) / 0.20))) - 0.0

    def contour(w):                          # dossier du croissant derrière, deux lobes devant
        c, s = math.cos(w), math.sin(w)
        x = a * c
        y = 0.155 + (0.150 * s if s > 0 else 0.095 * s + 0.045 * (1 - abs(c)) ** 1.5 * 1.0)
        return x, y
    N = e.pair(64, 16)
    C = [contour(2 * PI * i / N) for i in range(N)]
    an = []
    for k, dz, bas in ((0.25, 0.0, True), (0.62, 0.012, True), (0.88, 0.040, True), (0.985, 0.075, True)):
        an.append([rg.Point3d(x * k, 0.16 + (y - 0.16) * k, min(Z - 0.150 + dz * 1.3, dessus(x * k, y) - 0.018)) for x, y in C])
    for k in (1.0, 0.97, 0.80, 0.55, 0.28):
        an.append([rg.Point3d(x * k, 0.16 + (y - 0.16) * k, dessus(x * k, 0.16 + (y - 0.16) * k) - (0.008 if k == 1.0 else 0)) for x, y in C])
    e.pose(grille_fermee(an, rg.Point3d(0, 0.16, Z - 0.150), rg.Point3d(0, 0.16, dessus(0, 0.16))), m2)
    h = Z - 0.055
    P = [((-0.262, 0.030), (-0.165, 0.110)), ((0.262, 0.030), (0.165, 0.110)), ((0.0, B - 0.015), (0.0, 0.265))]
    for b, t in P:
        e.fuseau((b[0], b[1], 0), (t[0], t[1], h), 0.013, 0.019, pied, 18)
    if Z > 0.6:
        z = 0.23 if Z < 0.75 else 0.30
        Q = [tuple(b_ + (t_ - b_) * z / h for b_, t_ in zip(b, t)) for b, t in P]
        q = [(Q[0][0], Q[0][1], z), (Q[2][0], Q[2][1], z), (Q[1][0], Q[1][1], z)]
        e.fer([(q[0], 0, 0), (q[1], 0.08, 0.55), (q[2], 0, 0)], 0.007, LAITON)
        e.tube([q[0], q[2]], 0.007, LAITON)


EMPILE = {"bas": (0.427, 0.465), "comptoir": (0.46, 0.65), "bar": (0.47, 0.75)}


def tabouret_plateau(e):
    """Tabouret rond : quatre montants plats inclinés, un cercle de bois, un plateau posé entre eux."""
    A, Z = EMPILE[e.v["format"]]
    mat, r = e.mat("bois", BOIS), 0.165
    c = A / 2.0
    et = e.mat("assise", dict(ETOFFES, bois=mat))
    hm = Z - 0.012
    for i in range(4):
        w = PI / 2 * i
        co, si = math.cos(w), math.sin(w)
        e.latte((c * co - 0.013 * co, c + (c - 0.013) * si, 0), ((r + 0.010) * co, c + (r + 0.010) * si, hm), 0.040, 0.022, mat, (co, si, 0.001))
    e.anneau(0, c, [(r - 0.018, hm - 0.075), (r, hm - 0.075), (r - 0.002, hm - 0.020), (r - 0.018, hm - 0.020)], mat, 56)
    if e.v["assise"] == "bois":
        e.tour(0, c, [(0, Z - 0.022), (r - 0.008, Z - 0.022), (r - 0.004, Z - 0.016), (r - 0.004, Z - 0.003), (r - 0.007, Z), (0, Z)], mat, 56)
    else:
        e.tour(0, c, [(0, Z - 0.034), (r - 0.008, Z - 0.034), (r - 0.003, Z - 0.022), (r - 0.008, Z - 0.010), (r - 0.03, Z - 0.002), (0, Z)], et, 56)
    if Z > 0.6:
        z = 0.24 if Z < 0.7 else 0.30
        q = c - 0.013 - (c - 0.013 - r - 0.010) * z / hm - 0.012
        n = e.pair(48, 12)
        e.tube([(q * math.cos(2 * PI * i / n), c + q * math.sin(2 * PI * i / n), z) for i in range(n)], 0.006, LAITON, 8, True)


# ----------------------------------------------------------------------------
# Extérieur
# ----------------------------------------------------------------------------
def chaise_corde(e):
    """Chaise de terrasse : bandeau de cordes horizontales qui enveloppe le dossier, assise garnie, pieds d'acier."""
    A, B, Z = e.A, e.B, e.Z
    m, co, h, a = e.mat("acier", METAUX), e.mat("corde", TRESSES), 0.45, A / 2.0

    def P(u, v):
        w = math.radians(-12 + 204 * u)
        c, s = -math.cos(w), math.sin(w)
        g = 1 + 0.055 * math.sin(PI * v) - 0.02 * v
        return ((a - 0.030) * g * c, 0.235 + (B - 0.235 - 0.030) * g * s if s > 0 else 0.235 + 0.18 * s, h + 0.012 + 0.03 * max(0.0, 1 - s) + (Z - h - 0.022 - 0.09 * max(0.0, 1 - s) ** 1.2) * v)
    n = e.nb(34, 10)
    k = 15 if e.fin else 6
    for j in range(k + 1):
        v = j / float(k)
        bord = j in (0, k)
        e.tube([P(i / float(n), v) for i in range(n + 1)], 0.0095 if bord else 0.0085, m if bord else co, 8 if e.fin else 5)
    for u in (0.0, 0.25, 0.75, 1.0):
        e.tube([P(u, v) for v in (0.0, 0.25, 0.5, 0.75, 1.0)], 0.008, m, 8)
    e.coque([(0.0, h - 0.020, 0.205, 0), (0.10, h - 0.004, 0.235, 0), (0.28, h - 0.008, 0.240, 0), (B - 0.085, h - 0.010, 0.180, 0)], 0.045, e.mat("etoffe", ETOFFES), 0.28, 16, 16)
    pieds(e, (0.190, 0.075, 0.165, B - 0.13), (0.225, 0.045, 0.215, B - 0.035), h - 0.028, 0.0095, 0.011, m)
    for y, x in ((0.075, 0.190), (B - 0.13, 0.165)):
        e.tube([(-x, y, h - 0.032), (x, y, h - 0.032)], 0.010, m)


MODC = {"une": (1.00, 0.88, 0.80), "deux": (1.70, 0.88, 0.80), "centre": (0.76, 0.90, 0.80), "longue": (1.00, 1.68, 0.80), "pouf": (0.76, 0.76, 0.40)}


def salon_modules(e):
    """Salon de jardin à composer : plateforme garnie, dossier et accoudoir de cordes ; cinq modules."""
    f = e.v["format"]
    A, B, Z = MODC[f]
    m, co, et = e.mat("acier", METAUX), e.mat("corde", TRESSES), e.mat("etoffe", ETOFFES)
    h, a = 0.40, A / 2.0
    dos = f != "pouf"
    ferme = f in ("une", "deux", "longue")
    yb = B - 0.11 if dos else B
    xg = -a + (0.10 if ferme else 0.0)
    e.garni(xg, a, 0, yb, h - 0.155, h, et, 0.014, 0.0, 14)
    e.bloc(xg + 0.02, a - 0.02, 0.02, yb - 0.02, h - 0.190, h - 0.150, m, 0.003, 0.03)
    for x in (xg + 0.05, a - 0.05):
        for y in [0.05, yb - 0.05] + ([yb / 2.0] if B > 1.2 else []):
            e.tube([(x, y, 0), (x, y, h - 0.17)], 0.0125, m, 14)
    if dos:
        k = 13 if e.fin else 5
        n = e.nb(14, 4)
        r = 0.20
        for j in range(k + 1):
            v = j / float(k)
            z = h - 0.05 + (Z - h + 0.05 - 0.012) * v
            bord = j in (0, k)
            y = B - 0.055 + 0.043 * v
            if ferme:
                x0 = -a + 0.045 - 0.032 * math.sin(PI * min(1.0, 0.15 + v * 0.85))
                L = 0.44 - 0.12 * v
                P = [(x0 + 0.02, y - L, z)] + [(x0 + r - r * math.cos(PI / 2 * i / n), y - r + r * math.sin(PI / 2 * i / n), z) for i in range(n + 1)] + [(a - 0.012, y, z)]
            else:
                P = [(-a + 0.012, y, z), (0, y, z), (a - 0.012, y, z)]
            e.tube(P, 0.0115 if bord else 0.009, m if bord else co, 8 if e.fin else 5)
        for x in ([-a + 0.012] if not ferme else [-a + 0.30]) + [a - 0.012]:
            e.tube([(x, B - 0.055, h - 0.16), (x, B - 0.055, h - 0.05), (x, B - 0.012, Z - 0.012)], 0.0115, m, 10)
        nb = 2 if A > 1.3 else 1
        x0, x1 = xg + (0.09 if ferme else 0.02), a - 0.02
        for i in range(nb):
            l = (x1 - x0) / nb
            coussin(e, x0 + l * (i + 0.5), B - 0.20, h - 0.005, l - 0.012, 0.36, 0.15, 80, et, 0.08, 12)
    if ferme and e.v["cote"] == "droite":
        miroir(e)


SANGLE = {"deux": (1.50, 0.76, 0.72), "centre": (0.76, 0.80, 0.70)}


def salon_sangles(e):
    """Salon de jardin à sangles croisées : élément d'angle long ou élément central."""
    f = e.v["format"]
    A, B, Z = SANGLE[f]
    m, co, et = e.mat("acier", METAUX), e.mat("corde", TRESSES), e.mat("etoffe", ETOFFES)
    h, a = 0.38, A / 2.0
    ang = f == "deux"
    xg = -a + (0.05 if ang else 0.0)
    e.garni(xg, a, 0.0, B - 0.075, h - 0.12, h, et, 0.014, 0.0, 14)
    e.bloc(xg, a, 0.01, B - 0.05, h - 0.165, h - 0.118, m, 0.003, 0.02)
    for x in (xg + 0.03, a - 0.03):
        for y in (0.04, B - 0.06):
            sx = -1 if x < 0 else 1
            e.fuseau((x + sx * 0.012, y + (-0.018 if y < 0.3 else 0.018), 0), (x, y, h - 0.14), 0.011, 0.018, m, 14)
    r = 0.12
    n = e.nb(8, 3)

    def ligne(d):                            # contour du dossier, en plan
        P = [(-a + 0.02 - d, 0.05)] + [(-a + 0.02 - d + r - r * math.cos(PI / 2 * i / n), B - 0.045 + d - r + r * math.sin(PI / 2 * i / n)) for i in range(n + 1)] if ang else [(-a + 0.012, B - 0.045 + d)]
        return P + [(a - 0.012, B - 0.045 + d)]

    def sur(P, t):
        L = [0.0]
        for p, q in zip(P, P[1:]):
            L.append(L[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
        s = t * L[-1]
        for i in range(len(P) - 1):
            if s <= L[i + 1] + 1e-9:
                k = (s - L[i]) / (L[i + 1] - L[i])
                return P[i][0] + (P[i + 1][0] - P[i][0]) * k, P[i][1] + (P[i + 1][1] - P[i][1]) * k
        return P[-1]
    G, H = ligne(0.0), ligne(0.018)
    e.tube([(x, y, h - 0.12) for x, y in G], 0.011, m, 10)
    e.tube([(x, y, Z - 0.013) for x, y in H], 0.012, m, 10)
    lg = (A + B if ang else A)
    nb = int(lg / 0.075)
    for i in range(nb):
        for g in (0, 1):
            t0, t1 = (i + 0.5) / nb, (i + 0.5 + (1.6 if g else -1.6)) / nb
            t1 = max(0.004, min(0.996, t1))
            P = []
            for v in (0.0, 0.5, 1.0):
                p, q = sur(G, t0 + (t1 - t0) * v), sur(H, t0 + (t1 - t0) * v)
                P.append((p[0] + (q[0] - p[0]) * v, p[1] + (q[1] - p[1]) * v + (0.004 if g else -0.004), h - 0.12 + (Z - 0.013 - h + 0.12) * v))
            e.saucisse(P, 0.026, 0.005, co, 8, 4.0, (0, 1, 0) if not ang or P[1][1] > B - 0.16 else (1, 0, 0), 0.0)
    nbc = 2 if A > 1.2 else 1
    x0, x1 = xg + (0.05 if ang else 0.02), a - 0.01
    for i in range(nbc):
        l = (x1 - x0) / nbc
        coussin(e, x0 + l * (i + 0.5), B - 0.175, h - 0.005, l - 0.012, 0.34, 0.13, 80, et, 0.10, 12)
    if ang and e.v["cote"] == "droite":
        miroir(e)


def canape_teck(e):
    """Canapé de terrasse : cadre et accoudoirs de teck, dossier et assise garnis."""
    A, B, Z = e.A, e.B, e.Z
    et, a, h = e.mat("etoffe", ETOFFES), A / 2.0, 0.40
    for s in (-1, 1):
        x = s * (a - 0.035)
        e.fuseau((x, 0.045, 0), (x, 0.085, 0.565), 0.018, 0.024, TECK, 18)
        e.fuseau((x, B - 0.10, 0), (x, B - 0.215, 0.545), 0.018, 0.024, TECK, 18)
        e.saucisse([(x, 0.03, 0.580), (x, 0.30, 0.592), (x, B - 0.15, 0.560)], 0.065, 0.028, TECK, 14, 3.0, bout=0.02)
        e.latte((x, 0.075, h - 0.125), (x, B - 0.18, h - 0.185), 0.028, 0.055, TECK, (0, 0, 1))
        e.latte((s * (a - 0.10), B - 0.25, h - 0.17), (s * (a - 0.10), B - 0.035, Z - 0.05), 0.030, 0.038, TECK, (0, 1, 0))
    for y, z in ((0.085, h - 0.13), (B - 0.24, h - 0.18)):
        e.latte((-a + 0.035, y, z), (a - 0.035, y, z), 0.028, 0.055, TECK, (0, 0, 1))
    e.latte((-a + 0.10, B - 0.040, Z - 0.055), (a - 0.10, B - 0.040, Z - 0.055), 0.028, 0.050, TECK, (0, 0, 1))
    e.latte((-a + 0.10, B - 0.150, h + 0.10), (a - 0.10, B - 0.150, h + 0.10), 0.024, 0.045, TECK, (0, 0, 1))
    n = int(e.v["format"])
    w = (2 * a - 0.150) / n
    for s in (-1, 1) if n == 2 else (0,):
        coussin(e, s * w / 2.0, 0.0, h - 0.10, w - 0.006, B - 0.22, 0.13, -4, et, 0.05, 14)
        coussin(e, s * w / 2.0, B - 0.265, h + 0.005, w - 0.006, 0.46, 0.13, 70, et, 0.06, 14)


def bain_tresse(e):
    """Bain de soleil : deux arceaux de tube et une nappe tressée, tête relevable."""
    A, B, a = e.A, e.B, e.A / 2.0
    haut = e.v["tete"] == "relevee"
    m, t = e.mat("acier", METAUX), e.mat("tresse", TRESSES)
    r, h = 0.016, 0.39
    for s in (-1, 1):
        x = s * (a - r)
        e.fer([((x, r, 0), 0, 0), ((x, r, h - r), 0.09, 0.55), ((x, B - r, h - r), 0.09, 0.55), ((x, B - r, 0), 0, 0)], r, m, 14)
        e.tube([(x, B - 0.87, 0), (x, B - 0.87, h - r)], r, m, 14)
    for y in (0.12, B - 0.87, B - 0.12):
        e.tube([(-a + r, y, h - r), (a - r, y, h - r)], 0.012, m)
    w = a - 0.040
    yp = B - 0.78
    e.bloc(-w, w, 0.10, yp - 0.004, h - 0.008, h + 0.010, t, 0.004)
    L = 0.70
    g = math.radians(31.5 if haut else 0)
    c, s_ = math.cos(g), math.sin(g)
    n = e.nb(10, 3)
    P = [(yp + L * u * c, h + 0.001 + L * u * s_ - (0.025 * max(0.0, u - 0.75) ** 2 * 16 if haut else 0), w, 0.0) for u in [i / float(n) for i in range(n + 1)]]
    e.coque(P, 0.018, t, 0.03, 8, 24, False)
    if haut:
        for s in (-1, 1):
            e.tube([(s * (w - 0.04), yp + 0.45 * c, h + 0.45 * s_ - 0.012), (s * (w - 0.04), yp + 0.62, h - 0.01)], 0.007, m)
        e.tube([(-w + 0.04, yp + 0.62, h - 0.01), (w - 0.04, yp + 0.62, h - 0.01)], 0.007, m)


CARRE = {"1": (0.874, 0.755, 0.70), "2": (1.64, 0.794, 0.70), "3": (2.04, 0.794, 0.70)}


def fauteuil_carre(e):
    """Fauteuil et canapés tressés carrés, coque ouverte devant, coussin d'assise épais, luge d'acier."""
    A, B, Z = CARRE[e.v["format"]]
    t, m, et, a = e.mat("tresse", TRESSES), e.mat("acier", METAUX), e.mat("etoffe", ETOFFES), A / 2.0
    z0, r = 0.24, 0.17
    n = e.nb(10, 3)

    def ligne(d):
        x, y = a - d, B - d
        G = [(-x, 0.02 + d), (-x, 0.3), (-x, y - r)] + [(-x + r - r * math.cos(PI / 2 * i / n), y - r + r * math.sin(PI / 2 * i / n)) for i in range(1, n + 1)]
        return G + [(0.0, y)] + [(-p, q) for p, q in G[::-1]]
    H, F = ligne(0.022), ligne(0.085)
    k = len(H) - 1

    def mur(u, v):
        i = min(k - 1, int(u * k))
        q = u * k - i
        hx, hy = [H[i][j] + (H[i + 1][j] - H[i][j]) * q for j in (0, 1)]
        fx, fy = [F[i][j] + (F[i + 1][j] - F[i][j]) * q for j in (0, 1)]
        s = min(1.0, max(0.0, (hy - 0.02) / (B - 0.10)))
        z1 = 0.565 + (Z - 0.016 - 0.565) * s
        w = 1 - (1 - v) ** 2.2
        return rg.Point3d(fx + (hx - fx) * w, fy + (hy - fy) * w, z0 + (z1 - z0) * v)
    e.nappe(mur, 44, 10, 0.014, t, False)
    e.tube([mur(i / float(2 * k), 1.0) for i in range(2 * k + 1)], 0.015, t, 10)
    e.bloc(-a + 0.080, a - 0.080, 0.055, B - 0.080, z0 - 0.012, z0 + 0.012, t, 0.006, 0.08)
    w = a - 0.115
    nb = {"1": 1, "2": 2, "3": 3}[e.v["format"]]
    for i in range(nb):
        l = 2 * w / nb
        c = -w + l * (i + 0.5)
        e.garni(c - l / 2.0 + 0.003, c + l / 2.0 - 0.003, 0.0, B - 0.15, z0 + 0.012, z0 + 0.175, et, 0.018, 0.0, 12)
        coussin(e, c, B - 0.215, z0 + 0.17, l - 0.012, 0.32, 0.12, 78, et, 0.10, 12)
    for s in (-1, 1):
        x = s * (a - 0.16)
        e.fer([((x, 0.13, z0), 0, 0), ((x, 0.10, 0.010), 0.03, 0.55), ((x, B - 0.12, 0.010), 0.03, 0.55), ((x, B - 0.15, z0), 0, 0)], 0.010, m, 12)
    for y in (0.13, B - 0.15):
        e.tube([(-a + 0.16, y, z0 - 0.012), (a - 0.16, y, z0 - 0.012)], 0.010, m)


CORDE = choix("corde", "Cordes", ("corde", "Grises"), ("resine", "Brunes"), ("rotin", "Paille"))
DEHORS = etoffe("lin", "gris", "anthracite")
PIECES = {
    "canape_cubique": fiche("Canapé cubique", "Canapés", canape_cubique, (2.22, 0.835, 0.70), [choix("format", "Format", ("3", "Trois places"), ("2", "Deux places"), ("1", "Fauteuil")), etoffe("gris", "anthracite", "cuir", "noir", "taupe", "boucle"), METAL], TABLE(CUBE), True),
    "canape_joues": fiche("Canapé à joues en biais", "Canapés", canape_coque, (1.985, 0.81, 0.83), [choix("format", "Format", ("3", "Canapé"), ("1", "Fauteuil")), etoffe("gris", "boucle", "anthracite", "taupe"), ESSENCE], TABLE(CAPI), True),
    "canape_modules": fiche("Canapé modulaire à rouleau", "Canapés", canape_modules, (2.47, 0.86, 0.705), [
        choix("format", "Module", ("canape", "Canapé, trois modules"), ("droit", "Module droit"), ("angle", "Module d'angle"), ("meridienne", "Méridienne"), ("bout", "Bout ouvert")), choix("profondeur", "Profondeur", ("0.86", "86 cm"), ("0.96", "96 cm")), COTE, etoffe("gris", "boucle", "anthracite", "taupe")], _mod, True),
    "banquette_repas": fiche("Banquette de table à rouleau", "Canapés", banquette_repas, (1.65, 0.75, 0.79), [
        choix("format", "Élément", ("droit", "Droit"), ("angle", "Angle")), longueur("A", "Longueur", 1.65, 0.80, 2.80), COTE, etoffe("gris", "boucle", "anthracite", "cuir", "noir"), METAL], lambda v: (0.75 if v["format"] == "angle" else float(v["A"]), 0.75, 0.79), True),
    "canape_coussins": fiche("Canapé à coussins libres", "Canapés", canape_coussins, (2.28, 0.88, 0.72), [choix("format", "Format", ("3", "Trois places"), ("2", "Deux places"), ("1", "Fauteuil")), etoffe("gris", "lin", "boucle", "anthracite", "taupe")], TABLE(MOLLE), True),
    "canape_voile": fiche("Canapé à assise relevée", "Canapés", canape_voile, (2.16, 1.06, 0.92), [etoffe("gris", "anthracite", "cuir", "taupe"), METAL], None, True),
    "canape_ailes": fiche("Canapé à dossier enveloppant", "Canapés", canape_ailes, (2.55, 0.77, 0.84), [choix("format", "Format", ("3", "Trois places"), ("2", "Deux places")), etoffe("gris", "boucle", "anthracite", "cuir"), ESSENCE], TABLE(AILES), True),
    "canape_galbe": fiche("Canapé galbé à bourrelet", "Canapés", canape_galbe, (2.573, 0.80, 0.77), [choix("format", "Format", ("4", "Quatre places"), ("lounge", "Profond, 207 × 107"), ("module", "Module d'angle")), COTE, etoffe("boucle", "gris", "taupe", "lin")], TABLE(GALBE), True),
    "canape_corbeille": fiche("Canapé bas en corbeille tressée", "Canapés", canape_corbeille, (1.636, 0.758, 0.77), [TRESSE, ESSENCE], None, True),
    "lit_repos": fiche("Lit de repos", "Canapés", lit_repos, (1.80, 0.80, 0.41), [etoffe("cuir", "noir", "gris", "anthracite"), ESSENCE, METAL], None, True),
    "banc_galets": fiche("Banc à dossiers galets", "Canapés", banc_pastilles, (2.698, 0.563, 0.827), [longueur("A", "Longueur", 2.698, 1.35, 4.05), etoffe("gris", "boucle", "anthracite", "taupe"), METAL], None, True),
    "pouf_carre": fiche("Pouf carré", "Tabourets", pouf_carre, (0.86, 0.86, 0.405), [choix("format", "Format", ("86", "86 cm"), ("75", "75 cm"), ("96", "96 cm")), etoffe("gris", "boucle", "anthracite", "taupe")], TABLE(POUF), True),
    "pouf_galbe": fiche("Pouf galbé", "Tabourets", pouf_galbe, (1.467, 0.753, 0.37), [choix("format", "Format", ("long", "Long, 147 × 75"), ("rond", "Rond, Ø 60")), etoffe("boucle", "gris", "taupe", "lin")], TABLE(GALET), True),
    "pouf_tronc": fiche("Pouf évasé", "Tabourets", pouf_tronc, (0.60, 0.60, 0.42), [choix("format", "Format", ("rond", "Rond, Ø 60"), ("ovale", "Ovale, 89 × 70")), etoffe("gris", "boucle", "taupe", "cuir")], TABLE(TRONC), True),
    "repose_pieds": fiche("Repose-pieds", "Tabourets", repose_pieds, (0.74, 0.555, 0.40), [
        choix("format", "Forme", ("rouleaux", "Gros coussin, 74 × 55"), ("coquille", "Ovale, 56 × 44"), ("corolle", "Trois pieds, 46 × 41"), ("selle", "Selle, 75 × 45"), ("bloc", "Bloc, 51 × 42")), etoffe("boucle", "peau", "cuir", "noir", "gris"), ESSENCE], TABLE(REPOSE), True),
    "tabouret_taille": fiche("Tabouret d'atelier en A", "Tabourets", tabouret_taille, (0.32, 0.33, 0.56), [choix("format", "Hauteur", ("56", "56 cm"), ("72", "72 cm")), ESSENCE], TABLE(TAILLE), True),
    "tabouret_selle": fiche("Tabouret selle à trois pieds", "Tabourets", tabouret_selle, (0.55, 0.36, 0.52), [
        choix("format", "Hauteur", ("bas", "Bas, 52 cm"), ("comptoir", "Comptoir, 71 cm"), ("bar", "Bar, 79 cm")), choix("pieds", "Pieds", ("assorti", "Assortis"), ("chene", "Chêne"), ("noyer", "Noyer")), ESSENCE], TABLE(SELLE), True),
    "tabouret_plateau": fiche("Tabouret rond à montants", "Tabourets", tabouret_plateau, (0.427, 0.427, 0.465), [
        choix("format", "Hauteur", ("bas", "Bas, 47 cm"), ("comptoir", "Comptoir, 65 cm"), ("bar", "Bar, 75 cm")), choix("assise", "Assise", ("bois", "Bois"), ("cuir", "Cuir brun"), ("noir", "Cuir noir"), ("gris", "Tissu gris")), ESSENCE], lambda v: (EMPILE[v["format"]][0], EMPILE[v["format"]][0], EMPILE[v["format"]][1]), True),
    "chaise_corde": fiche("Chaise de terrasse en corde", "Extérieur", chaise_corde, (0.558, 0.541, 0.792), [CORDE, DEHORS, METAL], None, True),
    "salon_modules": fiche("Salon de jardin en corde", "Extérieur", salon_modules, (1.70, 0.88, 0.80), [
        choix("format", "Module", ("deux", "Deux places, un accoudoir"), ("une", "Une place, un accoudoir"), ("centre", "Élément central"), ("longue", "Méridienne"), ("pouf", "Pouf")), COTE, CORDE, DEHORS, METAL], TABLE(MODC), True),
    "salon_sangles": fiche("Salon de jardin à sangles", "Extérieur", salon_sangles, (1.50, 0.76, 0.72), [choix("format", "Module", ("deux", "Angle, deux places"), ("centre", "Élément central")), COTE, CORDE, DEHORS, METAL], TABLE(SANGLE), True),
    "canape_teck": fiche("Canapé de terrasse en teck", "Extérieur", canape_teck, (1.56, 0.883, 0.845), [choix("format", "Format", ("2", "Canapé"), ("1", "Fauteuil")), DEHORS], TABLE({"2": (1.56, 0.883, 0.845), "1": (0.802, 0.883, 0.845)}), True),
    "bain_tresse": fiche("Bain de soleil tressé", "Extérieur", bain_tresse, (0.649, 1.875, 0.767), [choix("tete", "Tête", ("relevee", "Relevée"), ("plate", "À plat")), TRESSE, METAL], lambda v: (0.649, 1.875, 0.767 if v["tete"] == "relevee" else 0.40), True),
    "fauteuil_carre": fiche("Fauteuil tressé carré", "Extérieur", fauteuil_carre, (0.874, 0.755, 0.70), [choix("format", "Format", ("1", "Fauteuil"), ("2", "Canapé, 164 cm"), ("3", "Canapé, 204 cm")), TRESSE, DEHORS, METAL], TABLE(CARRE), True),
}
