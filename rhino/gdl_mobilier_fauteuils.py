# -*- coding: utf-8 -*-
"""Derniers sièges relevés sur plans cotés : fauteuils de corde et de sangles, fauteuils à cadre de bois, canapé en arc.

Dessin autour de l'axe x = 0, devant à y = 0, puis calage aux cotes. Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg
from gdl_mobilier_outils import PI, ellipse, grille_fermee, fiche, choix
from gdl_mobilier_assises import BOIS, ETOFFES, METAUX, TRESSES, ESSENCE, METAL, TRESSE, etoffe, pieds
from gdl_mobilier_canapes import CORDE, DEHORS, TABLE, coussin
from gdl_matieres import PIED_FONCE


def fauteuil_corde(e):
    """Fauteuil de terrasse profond : corbeille de cordes horizontales, coussins, pieds d'acier écartés."""
    A, B, Z = e.A, e.B, e.Z
    m, co, et, h, a = e.mat("acier", METAUX), e.mat("corde", TRESSES), e.mat("etoffe", ETOFFES), 0.33, A / 2.0
    y0 = 0.300

    def P(u, v):
        w = math.radians(-24 + 228 * u)
        c, s = -math.cos(w), math.sin(w)
        g = 0.80 + 0.20 * math.sin(PI * min(1.0, 0.12 + 0.80 * v)) ** 0.7
        av = max(0.0, 1 - max(0.0, s) * 1.15)
        return ((a - 0.012) * g * c, y0 + ((B - y0 - 0.012) * g * s if s > 0 else 0.62 * s), h + (Z - h - 0.012 - 0.20 * av ** 1.4) * v)
    n = e.nb(40, 12)
    k = 26 if e.fin else 8
    for j in range(k + 1):
        v = j / float(k)
        bord = j in (0, k)
        e.tube([P(i / float(n), v) for i in range(n + 1)], 0.0105 if bord else 0.0095, m if bord else co, 8 if bord else 5)
    for u in (0.0, 0.18, 0.39, 0.61, 0.82, 1.0):
        e.tube([P(u, v) for v in (0.0, 0.15, 0.3, 0.5, 0.7, 0.85, 1.0)], 0.008, m, 8)
    e.galette([(x, y0 + 0.02 + y) for x, y in ellipse(0, 0, a * 0.80, B - y0 - 0.075, e.pair(56, 16), 2.8)], h - 0.005, h + 0.135, et, 0.045, 0.02)
    coussin(e, 0, B - 0.215, h + 0.125, a * 1.25, 0.42, 0.13, 76, et, 0.15, 14)
    e.tube([(-0.30, y0 - 0.13, h - 0.004), (0.30, y0 - 0.13, h - 0.004)], 0.011, m)
    e.tube([(-0.28, B - 0.19, h - 0.004), (0.28, B - 0.19, h - 0.004)], 0.011, m)
    pieds(e, (0.30, y0 - 0.13, 0.28, B - 0.19), (0.395, 0.10, 0.385, B - 0.07), h, 0.011, 0.013, m)


def chaise_sangles(e):
    """Chaise de terrasse à accoudoirs : larges sangles croisées sur un cadre d'acier, quatre pieds."""
    A, B, Z = e.A, e.B, e.Z
    m, co, et, h, a = e.mat("acier", METAUX), e.mat("corde", TRESSES), e.mat("etoffe", ETOFFES), 0.44, A / 2.0
    y0 = 0.245
    w0 = 14.0

    def P(t, v, d=0.0):
        w = math.radians(-w0 + (180 + 2 * w0) * t)
        c, s = -math.cos(w), math.sin(w)
        g = 0.86 + 0.14 * math.sin(PI / 2 * min(1.0, v * 1.25))
        av = max(0.0, 1 - max(0.0, s))
        q = (a - 0.016) * g + d
        return (q * c, y0 + ((B - y0 - 0.016) * g * s + d * s if s > 0 else 0.60 * s), h - 0.03 + (Z - h + 0.018 - 0.15 * av ** 1.5) * v)
    n = e.nb(44, 14)
    for v in (0.0, 1.0):
        e.tube([P(i / float(n), v) for i in range(n + 1)], 0.0125, m, 10)
    for u in (0.0, 1.0):
        e.tube([P(u, v) for v in (0.0, 0.25, 0.5, 0.75, 1.0)], 0.011, m, 10)
    nb = 22 if e.fin else 9                  # deux nappes de sangles obliques qui se croisent
    pas = 1.0 / nb
    for s in (-1, 1):
        for i in range(-2, nb + 3):
            q0 = (i + 0.5) * pas - s * pas
            L = []
            for j in range(7):
                v = j / 6.0
                t = q0 + s * 2 * pas * v
                if -0.001 <= t <= 1.001:
                    d = 0.0035 * s * (1 if j % 2 else -1)
                    L.append(P(t, v, d))
            if len(L) > 2:
                e.saucisse(L, 0.021, 0.0045, co, 8, 4.0, (L[len(L) // 2][0], L[len(L) // 2][1] - y0 + 1e-4, 0.0), 0.0)
    e.coque([(0.020, h - 0.020, 0.235, 0), (0.12, h - 0.004, 0.270, 0), (0.32, h - 0.008, 0.270, 0), (B - 0.075, h - 0.010, 0.190, 0)], 0.055, et, 0.28, 16, 16)
    pieds(e, (0.245, 0.095, 0.215, B - 0.15), (0.300, 0.040, 0.270, B - 0.035), h - 0.03, 0.0115, 0.0135, m)
    for y, x in ((0.095, 0.245), (B - 0.15, 0.215)):
        e.tube([(-x, y, h - 0.040), (x, y, h - 0.040)], 0.011, m)


def fauteuil_pliant(e):
    """Fauteuil bas : deux cadres de bois croisés en X, une toile ou un cuir tendu de haut en bas."""
    A, B, Z = e.A, e.B, e.Z
    mat, et, a = e.mat("bois", BOIS), e.mat("etoffe", ETOFFES), A / 2.0
    yx, zx = 0.355, 0.250
    for s in (-1, 1):
        x1, x2 = s * (a - 0.020), s * (a - 0.058)
        e.latte((x1, 0.035, 0.008), (x1, yx + 0.02, zx + 0.02), 0.032, 0.052, mat, (0, -0.55, 0.83))     # pied avant, il porte le dossier
        e.latte((x1, yx - 0.012, zx - 0.02), (x1, B - 0.018, Z - 0.018), 0.030, 0.046, mat, (0, 0.92, -0.40))
        e.latte((x2, B - 0.045, 0.010), (x2, yx - 0.055, zx + 0.040), 0.032, 0.052, mat, (0, 0.6, 0.80))    # pied arrière, il porte l'assise
        e.latte((x2, yx + 0.03, zx + 0.020), (x2, 0.015, 0.352), 0.030, 0.044, mat, (0, 0.3, 0.95))
        e.tube([(s * (a - 0.002), yx, zx), (s * (a - 0.078), yx, zx)], 0.009, PIED_FONCE, 14)
    e.tube([(-a + 0.03, 0.020, 0.352), (a - 0.03, 0.020, 0.352)], 0.013, mat)
    e.tube([(-a + 0.03, B - 0.026, Z - 0.040), (a - 0.03, B - 0.026, Z - 0.040)], 0.013, mat)
    e.latte((-a + 0.03, yx + 0.06, zx + 0.028), (a - 0.03, yx + 0.06, zx + 0.028), 0.020, 0.040, mat, (0, 0.92, -0.4))
    w = a - 0.079
    e.coque([(0.010, 0.376, w, 0), (0.10, 0.352, w, 0.012), (0.23, 0.318, w, 0.022), (0.345, 0.306, w, 0.020), (0.415, 0.345, w, 0.014), (0.455, 0.44, w, 0.008), (0.515, 0.58, w, 0.004), (B - 0.040, Z - 0.028, w, 0)], 0.010, et, 0.02, 10, 34)
    e.saucisse([(-a + 0.005, B - 0.042, Z - 0.10), (a - 0.005, B - 0.042, Z - 0.10)], 0.13, 0.052, et, 14, 4.0, (0, 0.92, -0.40), 0.004)


def fauteuil_cerceau(e):
    """Fauteuil bas : un cerceau de bois incliné fait les accoudoirs et le haut du dossier, assise tressée tendue dessous."""
    A, B, Z = e.A, e.B, e.Z
    mat, t, a = e.mat("bois", BOIS), e.mat("tresse", TRESSES), A / 2.0
    zc = lambda y: 0.385 + (Z - 0.018 - 0.385) * (y - 0.02) / (B - 0.04)
    n = e.pair(64, 20)
    C = ellipse(0, B / 2.0, a - 0.016, B / 2.0 - 0.016, n)
    e.tube([(x, y, zc(y)) for x, y in C], 0.0155, mat, 12, True)
    D_ = ellipse(0, B / 2.0, a - 0.075, B / 2.0 - 0.022, n)
    e.tube([(x, y, zc(y) - 0.012) for x, y in D_], 0.0095, mat, 8, True)
    w = 0.295
    for s in (-1, 1):
        y1 = B / 2.0 - (B / 2.0 - 0.016) * math.sqrt(1 - (w / (a - 0.016)) ** 2)
        y2 = B - y1
        e.fuseau((s * w, 0.050, 0), (s * w, y1 + 0.01, zc(y1)), 0.0125, 0.017, mat, 18)
        e.fuseau((s * w, B - 0.045, 0), (s * w, y2 - 0.055, zc(y2) - 0.028), 0.0125, 0.017, mat, 18)
        e.latte((s * w, 0.075, 0.275), (s * w, B - 0.075, 0.275), 0.022, 0.040, mat, (0, 0, 1))
        e.latte((s * (w - 0.022), 0.055, 0.392), (s * (w - 0.022), 0.50, 0.300), 0.020, 0.032, mat, (0, 0, 1))
        e.latte((s * (w - 0.022), 0.485, 0.296), (s * (w - 0.022), y2 - 0.03, zc(y2) - 0.02), 0.020, 0.030, mat, (0, 1, 0))
    for y in (0.080, B - 0.085):
        e.latte((-w, y, 0.275), (w, y, 0.275), 0.022, 0.038, mat, (0, 0, 1))
    w -= 0.012
    e.coque([(0.030, 0.408, w, 0), (0.14, 0.390, w, 0.004), (0.34, 0.346, w, 0.006), (0.470, 0.322, w, 0.004), (0.525, 0.372, w, 0.002), (0.60, 0.50, w, 0), (B - 0.065, zc(B - 0.065) + 0.008, w, 0)], 0.016, t, 0.02, 10, 34)


def fauteuil_haut(e):
    """Fauteuil au haut dossier : coque rembourrée d'un trait dans un cadre de bois, accoudoirs en palette."""
    A, B, Z = e.A, e.B, e.Z
    mat, et, a = e.mat("bois", BOIS), e.mat("etoffe", ETOFFES), A / 2.0
    x = 0.315
    for s in (-1, 1):
        e.fuseau((s * x, 0.040, 0), (s * x, 0.085, 0.630), 0.0150, 0.0195, mat, 18)
        e.fuseau((s * x, B - 0.060, 0), (s * x, B - 0.225, 0.345), 0.0150, 0.0205, mat, 18)
        e.latte((s * x, 0.062, 0.300), (s * x, B - 0.200, 0.325), 0.026, 0.044, mat, (0, 0, 1))
        e.latte((s * x, B - 0.235, 0.320), (s * x, B - 0.150, 0.560), 0.026, 0.038, mat, (0, 1, 0))
        n = e.nb(14, 6)                      # palette : mince au milieu, large et tombante à mi-longueur
        G = []
        for i in range(n + 1):
            u = i / float(n)
            q = 0.022 + 0.066 * math.sin(PI * min(1.0, u * 1.02) ** 0.9) ** 1.4
            G.append((0.060 + (B - 0.145 - 0.060) * u, q))
        L = [(x - 0.020, y) for y, _q in G] + [(x - 0.020 + 0.018 + q, y) for y, q in G[::-1]]
        zt = lambda y: 0.638 - 0.135 * (y - 0.06) / (B - 0.205)
        e.galette([(s * u, v) for u, v in (L[::-1] if s > 0 else L)], 0, 0.022, mat, 0.006, None, lambda u, v, z: rg.Point3d(u, v, zt(v) + z - 0.42 * max(0.0, abs(u) - x - 0.012)), True)
    e.latte((-x, 0.070, 0.300), (x, 0.070, 0.300), 0.026, 0.044, mat, (0, 0, 1))
    e.latte((-x, B - 0.215, 0.318), (x, B - 0.215, 0.318), 0.026, 0.044, mat, (0, 0, 1))
    w = x - 0.022
    e.coque([(0.055, 0.352, w, 0), (0.18, 0.352, w, 0.008), (0.36, 0.322, w - 0.004, 0.020), (0.480, 0.312, w - 0.010, 0.028), (0.560, 0.375, w - 0.014, 0.032), (0.610, 0.50, w - 0.020, 0.030), (0.675, 0.68, w - 0.032, 0.024), (B - 0.062, Z - 0.012, w - 0.055, 0.012)],
            lambda u, v: 0.105 - 0.030 * v, et, 0.12, 16, 34)


ARC = {"creux": (1.52, 0.97, 0.71), "bombe": (1.40, 0.87, 0.64), "coin": (0.79, 0.79, 0.62), "quart": (0.78, 0.77, 0.60)}


def canape_arc(e):
    """Module de canapé cintré à dossier en rouleau : le dossier est dehors (creux, coin) ou dedans (bombé, quart)."""
    f, et = e.v["format"], e.mat("etoffe", ETOFFES)
    A, B, Z = ARC[f]
    dehors = f in ("creux", "coin")
    if f in ("creux", "bombe"):
        d = math.radians(22.5)
        R = A / 2.0 / math.sin(d)
        r = (R - B) / math.cos(d)
        w0, w1 = PI / 2 - d, PI / 2 + d
    else:
        R, r = min(A, B), 0.012
        w0, w1 = 0.0, PI / 2
    n = e.nb(26, 8)
    sens = 1 if dehors else -1               # le dossier est toujours en haut du plan

    def bande(ra, rb, z0, z1, rd, ga=0.0):
        W = [w0 + ga + (w1 - w0 - 2 * ga) * i / n for i in range(n + 1)]
        if ra < 0.1:                         # quart de disque : la pointe est l'angle du canapé
            K = [0.045, 0.25 * rb, 0.5 * rb, 0.75 * rb, rb - 0.045]        # points de bord : arrondis réguliers aux angles
            L = [(0.0, 0.0)] + [(q, 0.0) for q in K] + [(rb * math.cos(w), sens * rb * math.sin(w)) for w in W] + [(0.0, sens * q) for q in K[::-1]]
            return e.galette(L if dehors else L[::-1], z0, z1, et, rd, 0.012)
        L = [(rb * math.cos(w), sens * rb * math.sin(w)) for w in W] + [(ra * math.cos(w), sens * ra * math.sin(w)) for w in W[::-1]]
        return e.galette(L if dehors else L[::-1], z0, z1, et, rd, 0.012, None, True)
    hs = 0.385
    ep = 0.27
    bande(r, R, 0.030, hs - 0.055, 0.010)
    if dehors:
        bande(r + 0.002, R - (ep - 0.06 if f == "creux" else 0.002), hs - 0.058, hs, 0.035, 0.002)
        rm = R - ep / 2.0
    else:
        bande(r + (ep - 0.06 if f == "bombe" else 0.0), R - 0.002, hs - 0.058, hs, 0.035, 0.002)
        rm = r + ep / 2.0
    if f == "quart":                         # un simple rouleau debout dans l'angle
        q = e.nb(10, 4)
        P = [(0, hs - 0.02), (0.20, hs - 0.02), (0.225, hs + 0.03)] + [(0.225 * math.cos(PI / 2 * i / q), Z - 0.10 + 0.10 * math.sin(PI / 2 * i / q)) for i in range(q + 1)]
        N = e.nb(12, 5)
        W = [PI / 2 * i / N for i in range(N + 1)]
        an = [[rg.Point3d(max(0.012, p[0]) * math.cos(w), -max(0.012, p[0]) * math.sin(w), p[1]) for w in W] + [rg.Point3d(t, -t, p[1])] for p, t in zip(P, [0.007] + [0.006] * (len(P) - 2) + [0.007])]
        m = grille_fermee([[L[i] for i in range(len(L) - 1, -1, -1)] for L in an])
        m.Unweld(math.radians(50), True)
        e.pose(m, et)
    else:
        W = [w0 + 0.006 + (w1 - w0 - 0.012) * i / n for i in range(n + 1)]
        e.saucisse([(rm * math.cos(w), sens * rm * math.sin(w), (hs - 0.05 + Z) / 2.0) for w in W], ep, Z - hs + 0.05, et, 22, 2.7, (0, 0, 1), 0.02)
    for w in (w0 + 0.12 * (w1 - w0), w1 - 0.12 * (w1 - w0)):
        for q in (r + 0.10 if r > 0.1 else 0.22, R - 0.08):
            e.tour(q * math.cos(w), sens * q * math.sin(w), [(0, 0), (0.025, 0), (0.025, 0.034), (0, 0.034)], PIED_FONCE, 20)


PIECES = {
    "fauteuil_corde": fiche("Fauteuil de terrasse en corde", "Extérieur", fauteuil_corde, (0.993, 0.729, 0.968), [CORDE, DEHORS, METAL], None, True),
    "chaise_sangles": fiche("Chaise de terrasse à sangles", "Extérieur", chaise_sangles, (0.712, 0.614, 0.843), [CORDE, DEHORS, METAL], None, True),
    "fauteuil_pliant": fiche("Fauteuil bas à toile tendue", "Fauteuils", fauteuil_pliant, (0.62, 0.68, 0.83), [etoffe("cuir", "noir", "lin", "gris"), ESSENCE], None, True),
    "fauteuil_cerceau": fiche("Fauteuil à cerceau de bois", "Fauteuils", fauteuil_cerceau, (0.91, 0.813, 0.80), [TRESSE, ESSENCE], None, True),
    "fauteuil_haut": fiche("Fauteuil à haut dossier et cadre de bois", "Fauteuils", fauteuil_haut, (0.82, 0.81, 0.88), [etoffe("cuir", "noir", "gris", "boucle", "peau"), ESSENCE], None, True),
    "canape_arc": fiche("Canapé modulaire en arc", "Canapés", canape_arc, (1.52, 0.97, 0.71), [
        choix("format", "Module", ("creux", "Arc, dossier dehors"), ("bombe", "Arc, dossier dedans"), ("coin", "Angle, dossier dehors"), ("quart", "Angle, dossier dedans")), etoffe("gris", "boucle", "taupe", "lin", "anthracite")], TABLE(ARC), True),
}
