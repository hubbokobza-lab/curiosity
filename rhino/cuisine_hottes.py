# -*- coding: utf-8 -*-
"""Hottes de cuisine dessinées par Curiosity (Python pur, sans Rhino).

Repère : x le long du meuble, 0 dans l'axe de la table de cuisson ; y = 0 au mur (ou au dos de l'îlot), la pièce vers
les y négatifs ; z = 0 au sol. Mètres. Chaque modèle est une fonction f(q) -> Lot ; q porte
    L     largeur                     z0   dessous de la hotte
    zp    dessous du plafond          y    axe de la table de cuisson (y négatif), pour une hotte suspendue
    lg    longueur de la fente d'aspiration dans le plan
    a, b  bouts du linéaire (x), pour les modèles qui filent d'un bout à l'autre
    plan  dessus du plan de travail
Matières : « hotte » (celle qu'on règle), « filtre » (dessous sombre), « lumiere » (bande éclairée), « cable ».

Rien ici ne calcule un débit : la forme, ses cotes, et où elle se pose."""
from __future__ import division, print_function, absolute_import, unicode_literals
import math
from cuisine_facades import Lot, tour, plaque, FENTE, VERRE_POSE

# Distance entre la table de cuisson et le dessous de la hotte. Ce n'est pas une règle : c'est la valeur la plus courante
# des notices de fabricants (65 cm au-dessus du gaz, 55 à 70 cm au-dessus de l'induction). La notice de l'appareil fait foi.
DISTANCE = 0.65


# ----------------------------------------------------------------------------
# Volumes : contours empilés, en quadrilatères
# ----------------------------------------------------------------------------
def pile(anneaux):
    """Volume fermé fait de contours empilés, de même nombre pair de points : flancs, puis deux fonds en échelle."""
    n = len(anneaux[0])
    S = [p for a in anneaux for p in a]
    F = []
    for k in range(len(anneaux) - 1):
        for j in range(n):
            a, b = k * n + j, k * n + (j + 1) % n
            F.append((a, b, b + n, a + n))
    m = (len(anneaux) - 1) * n
    for i in range(n // 2 - 1):
        F.append((n - 1 - i, n - 2 - i, i + 1, i))
        F.append((m + i, m + i + 1, m + n - 2 - i, m + n - 1 - i))
    return S, F


def contour(x0, x1, y0, y1, rayons, n=8):
    """Rectangle à coins arrondis, à partir du coin (x0, y1) : rayons (mur gauche, pièce gauche, pièce droite, mur droit)."""
    out = []
    for (x, y, sx, sy, a), R in zip(((x0, y1, 1, -1, 90), (x0, y0, 1, 1, 180), (x1, y0, -1, 1, 270), (x1, y1, -1, -1, 0)), rayons):
        for i in range(n + 1 if R > 0 else 1):      # coin vif : un seul sommet, sinon Rhino refuse le maillage
            t = math.radians(a + 90.0 * i / n)
            out.append((x + sx * R + R * math.cos(t), y + sy * R + R * math.sin(t)))
    return out


def _a(ligne, z):
    return [(x, y, z) for x, y in ligne]


def creux(lot, dehors, dedans, z0, fond, hauts, matiere="hotte"):
    """Hotte évidée par-dessous. dehors, dedans : contours au nu du dessous ; hauts : [(contour, z)] au-dessus."""
    lot.ajoute(pile([_a(dedans, z0 + fond), _a(dedans, z0), _a(dehors, z0)] + [_a(c, z) for c, z in hauts]), matiere, "hotte")


def _filtre(lot, x0, x1, y0, y1, z, fentes=4):
    """Panneau d'aspiration en retrait, à fentes, en quadrilatères."""
    lot.boite(x0, x1, y0, y1, z, z + 0.006, "filtre", "hotte")
    p = (y1 - y0) / fentes
    for i in range(fentes):
        lot.boite(x0 + 0.02, x1 - 0.02, y0 + p * i + 0.012, y0 + p * (i + 1) - 0.012, z - 0.006, z, "grille", "hotte")


# ----------------------------------------------------------------------------
# Contre un mur
# ----------------------------------------------------------------------------
def voile(q):
    """Hotte maçonnée : le plafond descend en une seule courbe jusqu'à une lèvre mince."""
    lot = Lot()
    L, z0, zp = q["L"], q["z0"], q["zp"]
    P, haut, large = 0.52, 0.27, 0.52 * L
    levre = 0.07
    n = 22
    sec = []
    for i in range(n + 1):
        t = i / float(n)
        k = (1.0 - t) ** 2.6
        w, d = large + (L - large) * k, haut + (P - haut) * k
        R = 0.05
        sec.append((contour(-w / 2, w / 2, -d, 0.0, (0.0, R, R, 0.0)), z0 + levre + (zp - z0 - levre) * t))
    dehors = sec[0][0]
    creux(lot, dehors, contour(-L / 2 + 0.03, L / 2 - 0.03, -P + 0.03, -0.03, (0.0, 0.03, 0.03, 0.0)), z0, 0.05, sec)
    _filtre(lot, -L / 2 + 0.10, L / 2 - 0.10, -P + 0.10, -0.08, z0 + 0.04)
    lot.boite(-L / 2 + 0.10, L / 2 - 0.10, -P + 0.055, -P + 0.075, z0 + 0.038, z0 + 0.05, "lumiere", "hotte")
    return lot


def demi_colonne(q, creuse=0.011, cote=0.042):
    """Demi-colonne cannelée, adossée au mur, du dessous de la hotte jusqu'au plafond."""
    lot = Lot()
    L, z0, zp = q["L"], q["z0"], q["zp"]
    P = 0.50
    R = min(P, L / 2.0)
    droit = P - R
    axe = [(-L / 2, -droit * i / 2.0) for i in range(2)] if droit > 0.01 else []
    arc = [(-R * math.cos(math.pi * i / 180.0) * (L / 2 / R), -droit - R * math.sin(math.pi * i / 180.0)) for i in range(181)]
    ligne = axe + arc + [(-x, y) for x, y in reversed(axe)]
    cum = [0.0]
    for a, b in zip(ligne, ligne[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    nb = int(round(cum[-1] / cote))
    pas = 6
    dehors, k = [], 0
    for i in range(nb * pas + 1):
        s = cum[-1] * i / (nb * pas)
        while k < len(cum) - 2 and cum[k + 1] < s:
            k += 1
        a, b = ligne[k], ligne[k + 1]
        l = cum[k + 1] - cum[k]
        t = (s - cum[k]) / l
        ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
        w = creuse * math.sin(math.pi * (i % pas) / pas)
        dehors.append((a[0] + ux * l * t - uy * w, a[1] + uy * l * t + ux * w))
    if len(dehors) % 2:
        dehors.append((L / 4, 0.0))
    dehors = [(x, min(0.0, y)) for x, y in dehors]
    c = lambda e: [(x * (1.0 - e / (L / 2)), -0.02 + (y + 0.02) * (1.0 - e / P) if y < -0.02 else -0.02) for x, y in dehors]
    creux(lot, dehors, c(0.035), z0, 0.05, [(dehors, zp)])
    w = L * 0.27
    _filtre(lot, -w, w, -P * 0.66, -0.08, z0 + 0.04, 3)
    lot.boite(-w, w, -P * 0.66 - 0.035, -P * 0.66 - 0.015, z0 + 0.038, z0 + 0.05, "lumiere", "hotte")
    return lot


def coffre(q):
    """Coffre plein du mur au plafond, dans la façade des meubles, d'un bout à l'autre du linéaire ; la hotte est une fente."""
    lot = Lot()
    a, b, z0, zp = q["a"], q["b"], q["z0"], q["zp"]
    P, J, E = 0.40, 0.003, 0.019
    n = max(1, int(round((b - a) / 0.9)))
    l = (b - a) / n
    lot.boite(a + E, b - E, -P + E + 0.002, 0.0, z0 + 0.03, zp - 0.018, "filtre", "hotte")
    lot.boite(a + E, b - E, -P + E + 0.002, 0.0, zp - 0.018, zp, "caisson", "hotte")      # dessus clair, comme les autres meubles
    for i in range(n):
        lot.boite(a + l * i + J / 2, a + l * (i + 1) - J / 2, -P, -P + E, z0, zp, "facade", "hotte")
    for x in (a, b - E):
        lot.boite(x, x + E, -P + E + 0.002, 0.0, z0, zp, "facade", "hotte")
    w = q["L"] / 2.0
    for x0, x1 in ((a + E, -w), (w, b - E)):
        lot.boite(x0, x1, -P + E + 0.002, 0.0, z0 + 0.012, z0 + 0.03, "facade", "hotte")
    _filtre(lot, -w + 0.01, w - 0.01, -P + 0.05, -0.03, z0 + 0.022, 3)
    lot.boite(a + 0.05, b - 0.05, -0.055, -0.035, z0 + 0.004, z0 + 0.012, "lumiere", "hotte")
    return lot


def feuille(q):
    """Une feuille de métal descend du plafond, décollée du mur, et se courbe au-dessus de la plaque comme une page."""
    lot = Lot()
    L, z0, zp = q["L"], q["z0"], q["zp"]
    P, e, d = 0.54, 0.008, 0.11
    R = P - d - 0.06
    prof = [(-d, zp), (-d, z0 + R + 0.09)]
    n = 24
    for i in range(1, n + 1):           # le pli : un quart d'ellipse, un peu plus long que haut
        t = math.pi / 2.0 * i / n
        prof.append((-d - R * (1.0 - math.cos(t)), z0 + 0.03 + (R + 0.06) * (1.0 - math.sin(t))))
    prof.append((-P, z0 + 0.024))
    autre = []
    for i, p in enumerate(prof):
        u, v = prof[max(0, i - 1)], prof[min(len(prof) - 1, i + 1)]
        l = math.hypot(v[0] - u[0], v[1] - u[1])
        autre.append((p[0] - (v[1] - u[1]) / l * -e, p[1] + (v[0] - u[0]) / l * -e))
    ligne = prof + autre[::-1]
    lot.ajoute(pile([[(x, y, z) for y, z in ligne] for x in (-L / 2, L / 2)]), "hotte", "hotte")
    w = L / 2.0 - 0.10
    lot.boite(-w, w, -d + 0.012, 0.0, z0 + 0.16, zp, "filtre", "hotte")
    lot.boite(-w, w, -d - 0.004, -0.004, z0 + 0.14, z0 + 0.155, "lumiere", "hotte")
    return lot


def tablette(q):
    """Étagère aspirante : une tablette épaisse, dans la matière du plan, sur toute la longueur du linéaire."""
    lot = Lot()
    a, b, z0 = q["a"], q["b"], q["z0"]
    P, h = 0.40, 0.11
    w = q["L"] / 2.0
    lot.boite(a, b, -P, 0.0, z0 + 0.02, z0 + h, "plan", "hotte")
    lot.boite(a, b, -P, -P + 0.02, z0, z0 + 0.02, "plan", "hotte")
    for x in (a, b - 0.02):
        lot.boite(x, x + 0.02, -P + 0.02, 0.0, z0, z0 + 0.02, "plan", "hotte")
    _filtre(lot, -w, w, -P + 0.06, -0.03, z0 + 0.013, 3)
    for x0, x1 in ((a + 0.04, -w - 0.04), (w + 0.04, b - 0.04)):
        lot.boite(x0, x1, -0.05, -0.03, z0 + 0.008, z0 + 0.02, "lumiere", "hotte")
    return lot


# ----------------------------------------------------------------------------
# Au-dessus d'un îlot
# ----------------------------------------------------------------------------
def _anneau(lot, r0, r1, z0, z1, y, matiere, n=64):
    S, F = [], []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        S += [(r * math.cos(t), y + r * math.sin(t), z) for r, z in ((r0, z0), (r1, z0), (r1, z1), (r0, z1))]
        j = (i + 1) % n
        F += [(4 * i + k, 4 * j + k, 4 * j + (k + 1) % 4, 4 * i + (k + 1) % 4) for k in range(4)]
    lot.ajoute((S, F), matiere, "hotte")


def coupole(q):
    """Coupole : une calotte de métal brossé, portée par un conduit fin jusqu'au plafond."""
    lot = Lot()
    R, z0, zp, y = q["L"] / 2.0, q["z0"], q["zp"], q["y"]
    r, h = 0.06, min(R * 0.86, (zp - z0) * 0.7)
    prof = [(R - 0.006, z0 + 0.03), (R - 0.006, z0), (R, z0), (R, z0 + 0.03)]
    n = 28
    fin = math.acos(r / R)
    for i in range(1, n + 1):
        t = fin * i / n
        prof.append((R * math.cos(t), z0 + 0.03 + (h - 0.03) * math.sin(t) / math.sin(fin)))
    prof += [(r, zp - 0.012), (0.09, zp - 0.012), (0.09, zp)]
    lot.ajoute(tour(prof, 2, 72, 0.0, (0.0, y)), "hotte", "hotte")
    lot.ajoute(tour([(R - 0.09, z0 + 0.018), (R - 0.09, z0 + 0.029)], 2, 64, 0.0, (0.0, y)), "filtre", "hotte")
    _anneau(lot, R - 0.075, R - 0.05, z0 + 0.018, z0 + 0.029, y, "lumiere", 72)
    return lot


def disque(q):
    """Galet : un disque mince suspendu par trois câbles, une couronne de lumière sous le bord."""
    lot = Lot()
    R, z0, zp, y = q["L"] / 2.0, q["z0"], q["zp"], q["y"]
    h = 0.12
    prof = [(R * 0.80, z0 + 0.012), (R * 0.80, z0)]
    for i in range(0, 13):                   # bord en galet : le dessous plat, le dessus qui fuit
        t = math.pi * i / 12.0 - math.pi / 2.0
        prof.append((R - 0.03 + 0.03 * math.cos(t), z0 + 0.03 + 0.03 * math.sin(t)))
    prof = prof[:-3] + [((R - 0.03) * math.cos(a), z0 + 0.055 + (h - 0.055) * math.sin(a)) for a in [math.pi / 2.0 * i / 12.0 for i in range(1, 12)]]
    lot.ajoute(tour(prof, 2, 72, 0.0, (0.0, y)), "hotte", "hotte")
    lot.ajoute(tour([(R * 0.62, z0 + 0.002), (R * 0.62, z0 + 0.011)], 2, 64, 0.0, (0.0, y)), "filtre", "hotte")
    _anneau(lot, R * 0.70, R * 0.79, z0 - 0.001, z0 + 0.011, y, "lumiere")
    for i in range(3):
        t = math.radians(90 + 120 * i)
        c = (R * 0.55 * math.cos(t), y + R * 0.55 * math.sin(t))
        lot.ajoute(tour([(0.0015, z0 + h - 0.01), (0.0015, zp)], 2, 8, 0.0, c), "cable", "hotte")
        lot.ajoute(tour([(0.02, zp - 0.012), (0.02, zp)], 2, 16, 0.0, c), "cable", "hotte")
    return lot


def barre(q):
    """Barre : une longue suspension linéaire, aspirante au-dessus de la plaque, éclairante sur toute sa longueur."""
    lot = Lot()
    L, z0, zp, y = q["L"], q["z0"], q["zp"], q["y"]
    P, h = 0.24, 0.14
    R = P / 2.0 - 0.001
    dehors = contour(-L / 2, L / 2, y - P / 2, y + P / 2, (R,) * 4, 12)
    dedans = contour(-L / 2 + 0.012, L / 2 - 0.012, y - P / 2 + 0.012, y + P / 2 - 0.012, (R - 0.012,) * 4, 12)
    creux(lot, dehors, dedans, z0, 0.03, [(dehors, z0 + h)])
    w = 0.42
    _filtre(lot, -w, w, y - P / 2 + 0.03, y + P / 2 - 0.03, z0 + 0.018, 2)
    for x0, x1 in ((-L / 2 + 0.10, -w - 0.04), (w + 0.04, L / 2 - 0.10)):
        lot.boite(x0, x1, y - 0.02, y + 0.02, z0 + 0.012, z0 + 0.03, "lumiere", "hotte")
    for x in (-L * 0.36, L * 0.36):
        lot.ajoute(tour([(0.006, z0 + h - 0.01), (0.006, zp)], 2, 12, 0.0, (x, y)), "hotte", "hotte")
        lot.ajoute(tour([(0.03, zp - 0.01), (0.03, zp)], 2, 24, 0.0, (x, y)), "hotte", "hotte")
    return lot


def plafond(q):
    """Ciel : un caisson d'enduit aux angles ronds, suspendu au plafond, un panneau aspirant affleurant et un liseré de lumière."""
    lot = Lot()
    L, zp, y = q["L"], q["zp"], q["y"]
    P, h, R = 1.05, 0.20, 0.30
    z = zp - h
    dehors = contour(-L / 2, L / 2, y - P / 2, y + P / 2, (R,) * 4, 14)
    dedans = contour(-L / 2 + 0.16, L / 2 - 0.16, y - P / 2 + 0.16, y + P / 2 - 0.16, (R - 0.16,) * 4, 14)
    creux(lot, dehors, dedans, z, 0.05, [(dehors, zp)])
    m = contour(-L / 2 + 0.20, L / 2 - 0.20, y - P / 2 + 0.20, y + P / 2 - 0.20, (R - 0.20,) * 4, 14)
    lot.ajoute(pile([_a(m, z + 0.004), _a(m, z + 0.03)]), "hotte", "hotte")
    g = contour(-L / 2 + 0.17, L / 2 - 0.17, y - P / 2 + 0.17, y + P / 2 - 0.17, (R - 0.17,) * 4, 14)
    lot.ajoute(pile([_a(g, z + 0.040), _a(g, z + 0.049)]), "lumiere", "hotte")
    return lot


def dans_le_plan(q):
    """Aspiration dans le plan : une fente au milieu de la table de cuisson, rien au-dessus."""
    lot = Lot()
    y, z, m = q["y"], q["plan"] + VERRE_POSE, q.get("lg", 0.45) / 2.0
    lot.boite(-FENTE / 2.0, FENTE / 2.0, y - m, y + m, z, z + 0.0015, "bague", "hotte")
    pas = (2.0 * m - 0.024 + 0.0075) / 9.0
    for i in range(9):
        y0 = y - m + 0.012 + pas * i
        lot.boite(-FENTE / 2.0 + 0.01, FENTE / 2.0 - 0.01, y0, y0 + pas - 0.0075, z + 0.0015, z + 0.003, "filtre", "hotte")
    return lot


# clé, nom d'usage, où elle va, fonction, largeur de départ
MODELES = [
    ("voile", "Voile d'enduit", "mur", voile, 1.30),
    ("demi_colonne", "Demi-colonne cannelée", "mur", demi_colonne, 0.96),
    ("coffre", "Coffre plein", "mur", coffre, 0.90),
    ("feuille", "Feuille pliée", "mur", feuille, 0.90),
    ("tablette", "Tablette aspirante", "mur", tablette, 0.90),
    ("coupole", "Coupole", "ilot", coupole, 0.96),
    ("disque", "Galet", "ilot", disque, 1.10),
    ("barre", "Barre", "ilot", barre, 2.00),
    ("plafond", "Ciel", "ilot", plafond, 2.20),
    ("plan", "Dans le plan", "les deux", dans_le_plan, 0.11),
]


def hotte(cle, q):
    return dict((m[0], m[3]) for m in MODELES)[cle](q)


# ----------------------------------------------------------------------------
# Dans une cuisine
# ----------------------------------------------------------------------------
HAUT_MINI = 0.40        # hauteur d'une hotte au-dessus de son dessous, quand le plafond est trop bas ou inconnu


def implanter(r, mods, hauts, grands):
    """Les hottes dessinées d'une cuisine : ({(tronçon, rang): (lot, retrait le long du mur)}, meubles hauts qu'elles remplacent).
    r : réglages (cuisine_facades.reglages) ; mods : modules placés ; hauts : la cuisine a des meubles hauts ; grands : types
    des colonnes. Une hotte prend la place des meubles hauts qu'elle recouvre ; elle ne sort pas du linéaire entre deux
    colonnes ou deux angles. Le coffre et la tablette, d'un bout à l'autre, ne sont posés qu'une fois par linéaire."""
    cle, lots, sans = r["hotte"], {}, set()
    if cle in ("origine", "aucune"):
        return lots, sans
    plan = r["H"] + r["ep"]
    fait = set()
    for n, p in enumerate(mods):
        m, l = p["m"], float(p["m"]["l"])
        if m["type"] != "plaques":
            continue
        k = (p["i"], p["k"])
        if cle == "plan":
            if not m.get("src_plan"):
                x0, x1, y0, y1 = plaque(l, r)
                lots[k] = (dans_le_plan({"y": (y0 + y1) / 2.0, "plan": plan, "lg": min(0.45, y1 - y0 - 0.06)}), l / 2.0)
            continue
        if (m.get("haut") or "hotte") != "hotte" or m.get("src_haut"):
            continue                       # un autre élément est choisi au-dessus de cette plaque
        g = d = n                          # le linéaire, d'une colonne ou d'un angle à l'autre
        while g > 0 and mods[g - 1]["i"] == p["i"] and mods[g - 1]["m"]["type"] not in grands:
            g -= 1
        while d + 1 < len(mods) and mods[d + 1]["i"] == p["i"] and mods[d + 1]["m"]["type"] not in grands:
            d += 1
        x = (p["s0"] + p["s1"]) / 2.0
        a, b = mods[g]["s0"] - x, mods[d]["s1"] - x
        z0 = plan + (r["ecart"] if cle == "coffre" and hauts else r["hotte_z"])      # à côté de meubles hauts, le coffre s'aligne
        zp = max(r["plafond"] or r["Hc"], z0 + HAUT_MINI)
        L = r["hotte_l"] or dict((q[0], q[4]) for q in MODELES)[cle]
        file_ = cle in ("coffre", "tablette")
        if file_ and (p["i"], g) in fait:
            continue
        fait.add((p["i"], g))
        if cle == "voile":
            L = min(L, 2.0 * min(-a, b))
        if file_:
            L = min(max(l - 0.04, 0.5), 2.0 * min(-a, b) - 0.08)
        x0, x1, y0, y1 = plaque(l, r)
        lot = hotte(cle, {"L": L, "z0": z0, "zp": zp, "a": a, "b": b, "y": (y0 + y1) / 2.0, "plan": plan})
        propre = {"coffre": "facade", "tablette": "plan"}.get(cle)
        if propre:
            mat = "hotte" if r["hotte_teinte"] else ("facade_hauts" if propre == "facade" else propre)
            lot.morceaux = [(S, F, mat if q == propre else q, piece) for S, F, q, piece in lot.morceaux]
        lots[k] = (lot, l / 2.0)
        if cle != "coupole":
            u, v = (a, b) if file_ else (-L / 2.0, L / 2.0)
            for q in mods[g:d + 1]:
                if q["s1"] - x > u + 0.001 and q["s0"] - x < v - 0.001:
                    sans.add((q["i"], q["k"]))
    return lots, sans
