# -*- coding: utf-8 -*-
"""Calepinage d'une façade de petits éléments, sans Rhino : caler la trame sur les baies, incliner des rangs qui se recouvrent, couper une
case au contour. gdl_mur_rideau s'en sert ; tout est dans une seule unité, celle qu'on lui donne.

Ce que fait le métier, et que ce module reprend :
  caler        le poseur répartit les rangs entre l'appui et le linteau, quelques dixièmes de millimètre chacun, pour ne pas couper une
               file de tuiles ou de briques au ras d'une baie ;
  recouvrir    une tuile ou un bardeau couvre le rang du dessous. Elle s'appuie dessus : c'est son épaisseur, rapportée à la partie vue,
               qui donne l'inclinaison. Le pureau est la partie vue ; la pièce est plus longue du recouvrement."""
from __future__ import division, print_function, absolute_import
import math

ANGLE_MAXI = math.radians(40.0)     # au-delà, la pièce est trop épaisse pour sa partie vue


# ----------------------------------------------------------------------------
# Calage : des divisions qui passent par des niveaux donnés
# ----------------------------------------------------------------------------
def serrer(valeurs, tol):
    """Valeurs triées, celles qui ne diffèrent que de tol réunies."""
    out = []
    for v in sorted(valeurs):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def _combien(d, tailles, phase):
    """[(nombre de modules, mise à l'échelle)] pour remplir d en partant de la taille n° phase : les deux comptes les plus proches."""
    s, n, avant = 0.0, 0, None
    while s < d and n < 5000:
        avant, s, n = (n, s), s + tailles[(phase + n) % len(tailles)], n + 1
    out = [(n, d / s)] if n else []
    if avant and avant[0]:
        out.append((avant[0], d / avant[1]))
    return out


def caler(lo, hi, tailles, niveaux, maxi, tol):
    """Divisions de lo à hi passant par le plus de niveaux possible sans changer aucune taille de plus de maxi (fraction) ; à égalité, les tailles
    les plus proches de celles demandées. La suite de tailles continue d'un niveau à l'autre. Rend {"pos", "echelles": [(de, à, nombre,
    échelle)], "cales", "manques": [(niveau, distance à la division la plus proche)]}. Si même sans niveau la limite ne tient pas (mur plus petit
    que quelques modules), la trame ordinaire."""
    N = [lo] + [v for v in serrer(niveaux, tol) if lo + tol < v < hi - tol] + [hi]
    m = len(tailles)
    mieux = {(0, 0): ((0, 0.0), None)}                    # (niveau, phase) -> (coût, (d'où, nombre, échelle))
    for b in range(1, len(N)):
        for a in range(b):
            for ph in range(m):
                if (a, ph) not in mieux:
                    continue
                (rates, ecart), _q = mieux[a, ph]
                for n, f in _combien(N[b] - N[a], tailles, ph):
                    libre = a == 0 and b == len(N) - 1    # d'un bord à l'autre : toujours permis
                    if abs(f - 1.0) > maxi + 1e-9 and not libre:
                        continue
                    hors = 1000 if abs(f - 1.0) > maxi + 1e-9 else 0
                    cout = (rates + (b - a - 1) + hors, ecart + (f - 1.0) ** 2 * (N[b] - N[a]))
                    cle = (b, (ph + n) % m)
                    if cle not in mieux or cout < mieux[cle][0]:
                        mieux[cle] = (cout, ((a, ph), n, f))
    fin = min((c for c in mieux if c[0] == len(N) - 1), key=lambda c: (mieux[c][0], c))
    suite = []
    while mieux[fin][1] is not None:
        avant, n, f = mieux[fin][1]
        suite.insert(0, (avant, fin, n, f))
        fin = avant
    pos, echelles = [lo], []
    for (a, ph), (b, _p), n, f in suite:
        x = N[a]
        for q in range(n - 1):
            x += tailles[(ph + q) % m] * f
            pos.append(x)
        pos.append(N[b])
        echelles.append((N[a], N[b], n, f))
    vus = set(N[b] for (_a, _p), (b, _q), _n, _f in suite)
    return {"pos": pos, "echelles": echelles, "cales": [v for v in N[1:-1] if v in vus],
            "manques": [(v, min(abs(v - p) for p in pos)) for v in N[1:-1] if v not in vus]}


def niveaux(boucles, axe, tol, mini):
    """Hauteurs (axe 1) ou abscisses (axe 0) à viser : les côtés droits des boucles parallèles à la trame, d'au moins mini, et les extrémités
    de chaque trou (linteau cintré, oculus)."""
    out = []
    for n, B in enumerate(boucles):
        vals = [p[axe] for p in B]
        out += [min(vals), max(vals)] if n else []
        courant = None
        for q in range(len(B) + 1):
            a, b = B[q - 1], B[q % len(B)]
            if abs(a[axe] - b[axe]) <= tol:
                courant = (courant or 0.0) + abs(a[1 - axe] - b[1 - axe])
                if courant >= mini:
                    out.append(b[axe])
            else:
                courant = None
    return serrer(out, tol)


def nombre(v, n=2):
    t = ("%.*f" % (n, v)).rstrip("0").rstrip(".") if n else "%d" % round(v)
    return (t or "0").replace(".", ",")


def phrase(C, tailles, cm, quoi, maxi):
    """Ce que le calage a fait d'un côté. cm : unités de la trame par centimètre ; quoi : « rangs » ou « travées »."""
    n, f = sum(e[2] for e in C["echelles"]), [e[3] for e in C["echelles"]]
    if len(tailles) == 1:
        a, b = min(f) * tailles[0] / cm, max(f) * tailles[0] / cm
        t = "%d %s de %s cm" % (n, quoi, nombre(a) if nombre(a) == nombre(b) else "%s à %s" % (nombre(a), nombre(b)))
        t += " au lieu de %s" % nombre(tailles[0] / cm) if nombre(a) != nombre(tailles[0] / cm) or nombre(b) != nombre(tailles[0] / cm) else ""
    else:
        t = "%d %s" % (n, quoi)
    pire = max(abs(x - 1.0) for x in f)
    t += " (%s %% au plus)" % nombre(pire * 100.0, 1) if pire >= 5e-4 else ""
    if pire > maxi + 1e-9:
        t += ", au-delà de la limite de %s %% : aucun compte ne tombe plus près" % nombre(maxi * 100.0, 1)
    total = len(C["cales"]) + len(C["manques"])
    if total:
        t += " ; %d bord%s de baie sur %d tombe%s juste" % (len(C["cales"]), "s" if len(C["cales"]) > 1 else "", total, "nt" if len(C["cales"]) > 1 else "")
    if C["manques"]:
        t += ", les autres coupent un élément, à %s cm d'un joint au plus" % nombre(max(d for _v, d in C["manques"]) / cm, 1)
    return t


# ----------------------------------------------------------------------------
# Recouvrement
#   Coupe d'un rang : y vers le haut, z vers l'extérieur. Le haut du dos de chaque pièce est sur le support (z = 0), en haut de sa partie vue.
# ----------------------------------------------------------------------------
def _dos(h, angle, y, z):
    """Distance du point (y, z) au plan du dos d'une pièce dont le haut est en (h, 0) ; positive dans la pièce."""
    return (y - h) * math.sin(angle) + z * math.cos(angle)


def jour(h, angle, dessous, r, e, plus_bas=0.0):
    """Plus petite distance entre le dos d'une pièce (partie vue h, sur y de 0 à h, prolongée de r) et la face d'une pièce d'un rang inférieur,
    inclinée de dessous, dont le haut est en y = -plus_bas."""
    s, c = math.sin(dessous), math.cos(dessous)
    y, z = e * s - plus_bas, e * c
    bas = max(0.0, (y + r) / c)
    return min(-_dos(h, angle, y, z), -_dos(h, angle, y - bas * c, z + bas * s))


def incliner(hauteurs, r, e, jeu=0.0):
    """Inclinaison (radians) de chaque rang, du bas vers le haut, pour que chacun repose sur ceux qu'il couvre sans les traverser ; None si une
    pièce est trop épaisse pour sa partie vue. Un recouvrement plus grand que la partie vue couvre deux rangs ou plus (tuile plate). Le
    premier rang s'incline comme s'il y en avait un dessous (liteau de départ)."""
    out = []
    for n, h in enumerate(hauteurs):
        if e + jeu >= h * math.sin(ANGLE_MAXI):
            return None
        sous, d = [], 0.0
        for q in range(n - 1, -1, -1):
            if q < n - 1 and d >= r + e:
                break
            sous.append((out[q], d))
            d += hauteurs[q]
        tient = lambda a: all(jour(h, a, b, r, e, d) >= jeu - 1e-12 for b, d in sous)
        a = math.asin((e + jeu) / h)
        if not tient(a):
            lo, hi = a, ANGLE_MAXI
            if not tient(hi):
                return None
            for _q in range(60):
                m = (lo + hi) / 2.0
                lo, hi = (lo, m) if tient(m) else (m, hi)
            a = hi
        out.append(a)
    return out


# ----------------------------------------------------------------------------
# Coupe d'une case
# ----------------------------------------------------------------------------
def _dedans(boucles, x, y):
    d = False
    for B in boucles:
        for q in range(len(B)):
            (x0, y0), (x1, y1) = B[q - 1], B[q]
            if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
                d = not d
    return d


def hors(a, b, trous):
    """Morceaux du trait a-b qui ne passent pas dans une baie."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    T = [0.0, 1.0]
    for P in trous:
        for q in range(len(P)):
            c, d = P[q - 1], P[q]
            ex, ey = d[0] - c[0], d[1] - c[1]
            det = dx * ey - dy * ex
            if abs(det) < 1e-12 * (abs(dx) + abs(dy)) * (abs(ex) + abs(ey)):
                continue
            t, s = ((c[0] - a[0]) * ey - (c[1] - a[1]) * ex) / det, ((c[0] - a[0]) * dy - (c[1] - a[1]) * dx) / det
            if 0 < t < 1 and -1e-9 <= s <= 1 + 1e-9:
                T.append(t)
    T.sort()
    out = []
    for t0, t1 in zip(T, T[1:]):
        m = .5 * (t0 + t1)
        if t1 - t0 > 1e-9 and not _dedans(trous, a[0] + m * dx, a[1] + m * dy):
            out.append(((a[0] + t0 * dx, a[1] + t0 * dy), (a[0] + t1 * dx, a[1] + t1 * dy)))
    return out


def droites(boucles, tol):
    """Les boucles n'ont-elles que des côtés verticaux et horizontaux ?"""
    return all(min(abs(B[q - 1][0] - B[q][0]), abs(B[q - 1][1] - B[q][1])) <= tol for B in boucles for q in range(len(B)))


def couper(x0, y0, x1, y1, boucles, tol):
    """Rectangle moins ce qui sort des boucles (droites) : contours dans le sens trigonométrique, sans les trous. Exact même quand un côté du
    rectangle est sur celui d'une baie, ce que les booléens de courbes supportent mal."""
    cases = []
    for axe, (a, b) in ((0, (x0, x1)), (1, (y0, y1))):
        v = serrer([p[axe] for B in boucles for p in B if a + tol < p[axe] < b - tol], tol)
        cases.append([a] + v + [b])
    X, Y = cases
    plein = set((i, j) for i in range(len(X) - 1) for j in range(len(Y) - 1) if _dedans(boucles, (X[i] + X[i + 1]) / 2.0, (Y[j] + Y[j + 1]) / 2.0))
    suite = {}
    for i, j in plein:                                   # côtés du bord, la matière à gauche
        for a, b, v in (((i, j), (i + 1, j), (i, j - 1)), ((i + 1, j), (i + 1, j + 1), (i + 1, j)), ((i + 1, j + 1), (i, j + 1), (i, j + 1)), ((i, j + 1), (i, j), (i - 1, j))):
            if v not in plein:
                suite.setdefault(a, []).append(b)
    out = []
    while suite:
        a = depart = min(suite)
        L, sens = [], None
        while True:
            # en un point où deux pièces se touchent par l'angle, tourner à gauche : chacune garde son contour
            choix = sorted(suite[a], key=lambda b: -(0 if sens is None else sens[0] * (b[1] - a[1]) - sens[1] * (b[0] - a[0])))
            b = choix[0]
            suite[a].remove(b)
            if not suite[a]:
                del suite[a]
            n = (b[0] - a[0], b[1] - a[1])
            if n != sens:
                L.append((X[a[0]], Y[a[1]]))
            sens, a = n, b
            if a == depart:
                break
        if aire(L) > 0:
            out.append(L)
    return out


def aire(P):
    return sum(P[q - 1][0] * P[q][1] - P[q][0] * P[q - 1][1] for q in range(len(P))) / 2.0


DEDANS, DEHORS, A_CHEVAL = "dedans", "dehors", "a cheval"


def place(boite, P):
    """Où est une boîte (x0, y0, x1, y1) par rapport à un contour : entière dedans, dehors, ou à cheval."""
    x0, y0, x1, y1 = boite
    for q in range(len(P)):
        (ax, ay), (bx, by) = P[q - 1], P[q]
        # un côté du contour qui entre dans la boîte (Liang-Barsky)
        t0, t1 = 0.0, 1.0
        for d, a, lo, hi in ((bx - ax, ax, x0, x1), (by - ay, ay, y0, y1)):
            if abs(d) < 1e-12:
                if a <= lo or a >= hi:
                    t0, t1 = 1.0, 0.0
                continue
            u, v = (lo - a) / d, (hi - a) / d
            t0, t1 = max(t0, min(u, v)), min(t1, max(u, v))
        if t1 - t0 > 1e-9:
            return A_CHEVAL
    return DEDANS if _dedans([P], (x0 + x1) / 2.0, (y0 + y1) / 2.0) else DEHORS
