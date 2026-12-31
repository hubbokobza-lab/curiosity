# -*- coding: utf-8 -*-
"""Corniches, moulures, plinthes, cimaises et couronnements : un profil balayé le long d'une courbe.

Brique commune des générateurs (armoire, vitrines, banquette, murs) : voir
docs/pieds-corniches-interface.md. Tout est en mètres.

    c = corniche(courbe, "gradins", hauteur=0.08, saillie=0.06, emploi="couronnement")
    out.extend(c.geometrie)

La courbe est l'arête d'appui (ligne mur/plafond, arête haute du meuble, ligne mur/sol). Le profil
est décrit dans un carré unité (x = saillie, y = hauteur) par des droites et des quarts d'ellipse ;
à chaque sommet de la courbe la section est placée dans le plan bissecteur : les onglets sont exacts.
Les parties courbes sont des surfaces lissées entre sections rapprochées. À chaque bout d'une courbe
ouverte, le profil peut se retourner vers le support (retour d'onglet).

Profils tirés de références réelles (CATALOGUE[cle]["reference"]). Chaque réglage déclare un minimum,
un maximum et un pas (REGLAGES), pour les modulateurs.
"""
from __future__ import division, print_function, absolute_import
import sys, math
import System
import Rhino
import Rhino.Geometry as rg
import outils_habillage

ID = "CORNICHE"
PREFIX = ID + ":"
CATEGORIE = "Pieds et corniches"
VERSION = "1"
TOL = 1e-5
COURBE = "Curiosity Courbe"  # texte utilisateur : identifiant de la courbe d'origine
W = math.sqrt(0.5)           # poids du point de contrôle d'un quart d'ellipse

PLATRE = (236, 234, 228)
CHENE = (196, 160, 112)
NOYER = (112, 76, 50)
LAQUE = (30, 30, 32)
LAITON = (198, 162, 84)

# nom -> (libellé, genre, minimum, maximum, pas)
REGLAGES = {
    "hauteur": ("Hauteur du profil", "length", 0.010, 0.60, 0.005),
    "saillie": ("Saillie du profil", "length", 0.005, 0.60, 0.005),
    "gradins": ("Nombre de gradins, de filets ou de joncs", "int", 1, 12, 1),
    "decalage": ("Décalage vertical", "length", -3.0, 3.0, 0.005),
}
ORDRE_REGLAGES = ["hauteur", "saillie", "gradins", "decalage"]

PROFILS = ["doucine", "talon", "quart_de_rond", "cavet", "gorge", "gradins", "paquebot", "bandeau", "biseau",
           "tore", "joncs", "haussmann"]

CATALOGUE = {
    "doucine": {"nom": "Doucine", "style": ["boheme"],
                "reference": "doucine (cyma recta) des ordres classiques, telle que la donne Vignole ; "
                             "corniches de staff des appartements parisiens du XIXe siècle",
                "defauts": {"hauteur": 0.080, "saillie": 0.060}, "couleur": PLATRE},
    "talon": {"nom": "Talon", "style": ["boheme"],
              "reference": "talon (cyma reversa) des ordres classiques ; moulures de lambris et de portes",
              "defauts": {"hauteur": 0.060, "saillie": 0.045}, "couleur": PLATRE},
    "quart_de_rond": {"nom": "Quart-de-rond", "style": ["annees50"],
                      "reference": "quart-de-rond (ove) ; chants arrondis du mobilier de série des années 50",
                      "defauts": {"hauteur": 0.050, "saillie": 0.045}, "couleur": CHENE},
    "cavet": {"nom": "Cavet", "style": ["annees30"],
              "reference": "cavet des ordres classiques ; corniches creuses simplifiées des intérieurs des années 30",
              "defauts": {"hauteur": 0.070, "saillie": 0.060}, "couleur": PLATRE},
    "gorge": {"nom": "Gorge", "style": ["annees30"],
              "reference": "gorges de plafond à éclairage indirect des intérieurs « paquebot » des années 30",
              "defauts": {"hauteur": 0.120, "saillie": 0.110}, "couleur": PLATRE},
    "gradins": {"nom": "Gradins", "style": ["artdeco"],
                "reference": "ressauts en gradins du style 1925 : meubles « Skyscraper » de Paul T. Frankl, "
                             "couronnements du Chrysler Building (William Van Alen, 1930)",
                "defauts": {"hauteur": 0.090, "saillie": 0.060, "gradins": 3}, "couleur": PLATRE},
    "paquebot": {"nom": "Paquebot (quart-de-rond et filets)", "style": ["annees30"],
                 "reference": "bandeaux filants et angles arrondis du style paquebot : immeuble de Pierre Patout, "
                              "boulevard Victor à Paris (1934)",
                 "defauts": {"hauteur": 0.100, "saillie": 0.070, "gradins": 3}, "couleur": PLATRE},
    "bandeau": {"nom": "Bandeau plat", "style": ["japandi"],
                "reference": "nageshi, le bandeau de bois qui file autour de la pièce japonaise",
                "defauts": {"hauteur": 0.090, "saillie": 0.025}, "couleur": CHENE},
    "biseau": {"nom": "Biseau (chant en sifflet)", "style": ["annees50", "japandi"],
               "reference": "chants en sifflet des enfilades scandinaves des années 50 ; corniches en biseau "
                            "du mobilier Shaker",
               "defauts": {"hauteur": 0.040, "saillie": 0.035}, "couleur": NOYER},
    "tore": {"nom": "Tore", "style": ["annees70"],
             "reference": "tore des bases classiques ; gros chants arrondis du mobilier des années 70 "
                          "(Pierre Paulin, Joe Colombo)",
             "defauts": {"hauteur": 0.050, "saillie": 0.030}, "couleur": LAQUE},
    "joncs": {"nom": "Joncs", "style": ["artdeco", "annees70"],
              "reference": "frises de joncs (« reeding ») du mobilier Regency, reprises par l'Art déco",
              "defauts": {"hauteur": 0.060, "saillie": 0.014, "gradins": 4}, "couleur": LAITON},
    "haussmann": {"nom": "Corniche composée (bandeau, doucine, cavet)", "style": ["boheme"],
                  "reference": "corniches de staff des immeubles haussmanniens (bandeau, doucine, filet, cavet)",
                  "defauts": {"hauteur": 0.140, "saillie": 0.120}, "couleur": PLATRE},
}

# emploi -> (accroche, renversé, côté par défaut d'une courbe fermée)
EMPLOIS = [("corniche", "Corniche (la courbe est la ligne mur/plafond)"),
           ("couronnement", "Couronnement de meuble (la courbe est son arête haute)"),
           ("plinthe", "Plinthe (la courbe est au sol)"),
           ("cimaise", "Cimaise (la courbe est l'axe de la moulure)")]
_EMPLOI = {"corniche": ("haut", False, "interieur"), "couronnement": ("bas", False, "exterieur"),
           "plinthe": ("bas", True, "exterieur"), "cimaise": ("axe", False, "exterieur")}

MODULABLES = [("hauteur", "Hauteur du profil (m)"), ("saillie", "Saillie du profil (m)")]
CIBLES = [("corniche", "Corniche", MODULABLES)]


def cibles(values=None):
    """Réglages modulables avec bornes et pas (docs/modulation-interface.md)."""
    try:
        import gdl_modulation as M
        c = M.cible
    except Exception:
        return CIBLES
    return [("corniche", "Corniche", [
        c("hauteur", "Hauteur du profil", 0.04, 0.16, 0.0, unite="m"),
        c("saillie", "Saillie du profil", 0.03, 0.12, 0.0, unite="m"),
    ])]


PAS_MODULATION = 0.05   # écart entre sections quand le profil varie le long de la courbe (m)


# ----------------------------------------------------------------------------
# Catalogue et réglages
# ----------------------------------------------------------------------------
def profils(style=None):
    return [(c, CATALOGUE[c]["nom"]) for c in PROFILS if not style or style in CATALOGUE[c]["style"]]


def reglages(cle):
    d = CATALOGUE[cle]["defauts"]
    out = []
    for n in ORDRE_REGLAGES:
        if n in d or n == "decalage":
            lab, genre, lo, hi, pas = REGLAGES[n]
            out.append({"nom": n, "libelle": lab, "genre": genre, "defaut": d.get(n, 0.0), "min": lo, "max": hi,
                        "pas": pas})
    return out


def borner(nom, v):
    _lab, genre, lo, hi, pas = REGLAGES[nom]
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = lo
    if v != v:
        v = lo
    v = max(lo, min(hi, v))
    if pas:
        v = round(v / pas) * pas
    v = max(lo, min(hi, v))
    return int(round(v)) if genre == "int" else round(v, 6)


# ----------------------------------------------------------------------------
# Profils : tracé « tortue » du point haut le plus saillant vers le bas et le support
# ----------------------------------------------------------------------------
class _Trace(object):
    """Segments ("l", A, B) ou ("q", A, K, B) (quart d'ellipse de point de contrôle K), en unités libres.
    x croît vers l'extérieur, y vers le haut ; on part de (0, 0) et on descend."""
    def __init__(self):
        self.x, self.y, self.segs = 0.0, 0.0, []

    def _ligne(self, dx, dy):
        a = (self.x, self.y)
        self.x, self.y = self.x + dx, self.y + dy
        self.segs.append(("l", a, (self.x, self.y)))

    def bandeau(self, dy):       # face verticale
        self._ligne(0.0, -dy)

    def ressaut(self, dx):       # retrait horizontal vers le support
        self._ligne(-dx, 0.0)

    def chanfrein(self, dx, dy):
        self._ligne(-dx, -dy)

    def _quart(self, dx, dy, coin):
        a = (self.x, self.y)
        b = (self.x + dx, self.y + dy)
        k = (b[0], a[1]) if coin == "h" else (a[0], b[1])   # départ horizontal ou vertical
        self.segs.append(("q", a, k, b))
        self.x, self.y = b

    def cavet(self, dx, dy):     # creux : part à l'horizontale, arrive à la verticale
        self._quart(-dx, -dy, "h")

    def quart(self, dx, dy):     # bombé : part à la verticale, arrive à l'horizontale
        self._quart(-dx, -dy, "v")

    def doucine(self, dx, dy):   # creux en haut, bombé en bas
        self._quart(-dx / 2.0, -dy / 2.0, "h")
        self._quart(-dx / 2.0, -dy / 2.0, "v")

    def talon(self, dx, dy):     # bombé en haut, creux en bas
        self._quart(-dx / 2.0, -dy / 2.0, "v")
        self._quart(-dx / 2.0, -dy / 2.0, "h")

    def tore(self, dy):          # demi-rond saillant
        self._quart(dy / 2.0, -dy / 2.0, "h")
        self._quart(-dy / 2.0, -dy / 2.0, "v")


def _tracer(cle, n):
    t = _Trace()
    fond = 0.0   # épaisseur gardée contre le support, au point le moins saillant
    if cle == "doucine":
        t.bandeau(10); t.ressaut(4); t.doucine(36, 44); t.ressaut(4); t.bandeau(10); fond = 6
    elif cle == "talon":
        t.bandeau(10); t.ressaut(4); t.talon(34, 40); t.ressaut(4); t.bandeau(10); fond = 6
    elif cle == "quart_de_rond":
        t.bandeau(8); t.ressaut(4); t.quart(38, 38); t.ressaut(4); t.bandeau(8); fond = 6
    elif cle == "cavet":
        t.bandeau(10); t.ressaut(3); t.cavet(42, 42); t.bandeau(10); fond = 6
    elif cle == "gorge":
        t.bandeau(12); t.cavet(72, 72); t.ressaut(6); t.bandeau(12); fond = 8
    elif cle == "gradins":
        for i in range(n):
            t.bandeau(10)
            if i < n - 1:
                t.ressaut(10)
        fond = 10
    elif cle == "paquebot":
        for _i in range(n):
            t.bandeau(6); t.ressaut(3)
        t.quart(40, 40); t.bandeau(8); fond = 6
    elif cle == "bandeau":
        t.bandeau(84); t.chanfrein(6, 6); fond = 19
    elif cle == "biseau":
        t.bandeau(6); t.chanfrein(30, 34); fond = 5
    elif cle == "tore":
        t.bandeau(5); t.tore(40); t.bandeau(5); fond = 10
    elif cle == "joncs":
        for _i in range(n):
            t.tore(10)
        fond = 4
    elif cle == "haussmann":
        t.bandeau(14); t.ressaut(5); t.doucine(34, 38); t.ressaut(4); t.bandeau(6); t.ressaut(4)
        t.cavet(30, 30); t.ressaut(3); t.bandeau(12); fond = 6
    else:
        raise ValueError("Profil inconnu : %s" % cle)
    pts = [p for s in t.segs for p in s[1:]]
    xmin = min(p[0] for p in pts) - fond
    xmax = max(p[0] for p in pts)
    ymin = min(p[1] for p in pts)
    segs = list(t.segs)
    fin = (t.x, t.y)
    if fin[0] - xmin > 1e-9:
        segs.append(("l", fin, (xmin, ymin)))       # dessous
    segs.append(("l", (xmin, ymin), (xmin, 0.0)))   # dos, contre le support
    segs.append(("l", (xmin, 0.0), (0.0, 0.0)))     # dessus
    nx = lambda p: ((p[0] - xmin) / (xmax - xmin), (p[1] - ymin) / (0.0 - ymin))
    return [(s[0],) + tuple(nx(p) for p in s[1:]) for s in segs]


class Profil(object):
    """Profil fermé dans un carré unité : unite = segments ("l"|"q", points (x, y) de 0 à 1).
    segments : courbes NURBS à la taille (plan xy, x = saillie, y = hauteur)."""
    def __init__(self, cle, hauteur, saillie, renverse=False, gradins=None):
        d = CATALOGUE[cle]["defauts"]
        self.cle = cle
        self.hauteur = borner("hauteur", d["hauteur"] if hauteur is None else hauteur)
        self.saillie = borner("saillie", d["saillie"] if saillie is None else saillie)
        self.gradins = borner("gradins", d.get("gradins", 3) if gradins is None else gradins)
        self.renverse = bool(renverse)
        unite = _tracer(cle, self.gradins)
        if self.renverse:
            unite = [(s[0],) + tuple((p[0], 1.0 - p[1]) for p in s[1:]) for s in unite]
        self.unite = unite

    @property
    def segments(self):
        o, ex, ey = rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.YAxis
        return [_courbe(s, o, ex * self.saillie, ey * self.hauteur, 0.0) for s in self.unite]


class ProfilLibre(Profil):
    """Profil dessiné par l'utilisateur : segments en mètres autour du point d'accroche (0, 0), à l'échelle
    donnée. segments : [{"d": degré, "k": noeuds, "w": poids, "p": [[x, y], …]}] (voir decrire_profil)."""
    def __init__(self, segments, echelle=1.0):
        self.cle, self.renverse, self.gradins = "libre", False, 0
        self.hauteur = self.saillie = float(echelle or 1.0)
        self.unite = []
        for g in segments:
            pts = [(float(p[0]), float(p[1])) for p in g["p"]]
            if int(g["d"]) == 1 and len(pts) == 2:
                self.unite.append(("l", pts[0], pts[1]))
            else:
                self.unite.append(("n", (int(g["d"]), list(g["k"]), list(g["w"]))) + tuple(pts))


def decrire_profil(crv, accroche, k=1.0):
    """Courbe fermée et plane dessinée par l'utilisateur -> (segments en mètres, None) ou (None, refus).
    accroche : point du dessin qui se posera sur la courbe d'appui. Dessinée à plat (vue de dessus) : x du
    dessin = saillie, y = hauteur. Dessinée debout : l'horizontale du plan = saillie, z = hauteur."""
    if crv is None or not crv.IsClosed:
        return None, "le profil doit être une courbe fermée."
    ok, plan = crv.TryGetPlane(1e-3 * k)
    if not ok:
        return None, "le profil doit être une courbe plane."
    n = plan.Normal
    if abs(n.Z) > 0.7:
        u, v = rg.Vector3d.XAxis, rg.Vector3d.YAxis
    else:
        v = rg.Vector3d.ZAxis
        u = _unit(rg.Vector3d.CrossProduct(v, n))
        if u.X < -1e-9 or (abs(u.X) <= 1e-9 and u.Y < 0):
            u = -u
    morceaux = crv.DuplicateSegments()
    if morceaux is None or len(morceaux) == 0:
        morceaux = [crv]
    segs = []
    for m in morceaux:
        nc = m.ToNurbsCurve()
        if nc is None:
            return None, "profil impossible à lire."
        pts, poids = [], []
        for i in range(nc.Points.Count):
            cp = nc.Points[i]
            d = cp.Location - accroche
            pts.append([round((d * u) / k, 6), round((d * v) / k, 6)])
            poids.append(round(cp.Weight, 9))
        segs.append({"d": nc.Degree, "k": [round(x, 9) for x in nc.Knots], "w": poids, "p": pts})
    return segs, None


def profil(cle, hauteur=None, saillie=None, renverse=False, gradins=None):
    return Profil(cle, hauteur, saillie, renverse, gradins)


def _pt(q, P, mx, my, y0):
    return rg.Point3d(P.X + mx.X * q[0] + my.X * (q[1] + y0), P.Y + mx.Y * q[0] + my.Y * (q[1] + y0),
                      P.Z + mx.Z * q[0] + my.Z * (q[1] + y0))


def _courbe(seg, P, mx, my, y0):
    """Segment de profil posé dans l'espace : point (x, y) -> P + x·mx + (y + y0)·my."""
    if seg[0] == "l":
        return rg.LineCurve(_pt(seg[1], P, mx, my, y0), _pt(seg[2], P, mx, my, y0))
    if seg[0] == "n":   # courbe quelconque (profil dessiné) : ("n", (degré, noeuds, poids), points…)
        deg, noeuds, poids = seg[1]
        pts = seg[2:]
        nc = rg.NurbsCurve(3, True, deg + 1, len(pts))
        for i, q in enumerate(pts):
            nc.Points.SetPoint(i, _pt(q, P, mx, my, y0), poids[i])
        for i, kv in enumerate(noeuds):
            nc.Knots[i] = kv
        return nc
    nc = rg.NurbsCurve(3, True, 3, 3)
    for i, w in enumerate((1.0, W, 1.0)):
        nc.Points.SetPoint(i, _pt(seg[1 + i], P, mx, my, y0), w)
    nc.Knots[0] = 0.0
    nc.Knots[1] = 0.0
    nc.Knots[2] = 1.0
    nc.Knots[3] = 1.0
    return nc


# ----------------------------------------------------------------------------
# Tracé : la courbe d'appui décrite en travées (droites, ou parties courbes échantillonnées)
# ----------------------------------------------------------------------------
def _v(t):
    return rg.Vector3d(float(t[0]), float(t[1]), float(t[2]) if len(t) > 2 else 0.0)


def _unit(v):
    v = rg.Vector3d(v)
    return v if v.Unitize() else rg.Vector3d(0, 0, 0)


def decrire(crv, k=1.0):
    """Courbe Rhino (unités du document, k = unités par mètre) -> (tracé en mètres, None) ou (None, refus).
    tracé = {"travees": [{"pts", "lisse", "t0", "t1"}], "ferme", "haut": normale du plan}."""
    tol = 1e-4 * k
    if crv is None or crv.GetLength() < 0.01 * k:
        return None, "la courbe est trop courte."
    haut = rg.Vector3d.ZAxis
    if crv.IsLinear(tol):
        t = _unit(crv.PointAtEnd - crv.PointAtStart)
        if abs(t.Z) > 0.999:
            return None, "une droite verticale ne dit pas de quel côté poser la moulure : tracer la courbe à plat."
        if abs(t.Z) > 1e-6:   # droite en pente : la moulure reste d'aplomb dans le plan vertical de la droite
            haut = _unit(rg.Vector3d.CrossProduct(rg.Vector3d.CrossProduct(t, rg.Vector3d.ZAxis), t))
    else:
        ok, plan = crv.TryGetPlane(10 * tol)
        if not ok:
            return None, "la courbe doit être plane (tracée à plat, ou sur un mur)."
        haut = plan.Normal
        if haut.Z < -1e-9 or (abs(haut.Z) <= 1e-9 and (haut.Y < -1e-9 or (abs(haut.Y) <= 1e-9 and haut.X < 0))):
            haut = -haut
    morceaux = []
    segs = crv.DuplicateSegments()
    if segs is None or len(segs) == 0:
        segs = [crv]
    for s in segs:
        ts = []
        dom = s.Domain
        t0 = dom.Min
        for _i in range(200):
            res = s.GetNextDiscontinuity(rg.Continuity.G1_continuous, t0, dom.Max)
            if not res[0]:
                break
            t0 = res[1]
            if dom.Min + 1e-9 < t0 < dom.Max - 1e-9:
                ts.append(t0)
        parts = s.Split(System.Array[System.Double](ts)) if ts else None
        morceaux.extend(list(parts) if parts is not None and len(parts) else [s])
    travees = []
    for m in morceaux:
        if m.GetLength() < 1e-6 * k:
            continue
        if m.IsLinear(tol):
            pts = [m.PointAtStart, m.PointAtEnd]
            lisse = 0
        else:
            pc = m.ToPolyline(0.0003 * k, math.radians(4.0), 0.0, 0.0)
            if pc is None:
                return None, "courbe impossible à découper."
            pts = list(pc.ToPolyline())
            lisse = 1
        t0, t1 = m.TangentAtStart, m.TangentAtEnd
        travees.append({"pts": [[round(p.X / k, 6), round(p.Y / k, 6), round(p.Z / k, 6)] for p in pts],
                        "lisse": lisse, "t0": [round(t0.X, 6), round(t0.Y, 6), round(t0.Z, 6)],
                        "t1": [round(t1.X, 6), round(t1.Y, 6), round(t1.Z, 6)]})
    if not travees:
        return None, "la courbe est vide."
    return {"travees": travees, "ferme": 1 if crv.IsClosed else 0,
            "haut": [round(haut.X, 6), round(haut.Y, 6), round(haut.Z, 6)]}, None


def tracer(pts, ferme=False):
    """Polyligne de points (x, y[, z]) en mètres -> tracé (travées droites)."""
    P = []
    for p in pts:
        q = rg.Point3d(float(p[0]), float(p[1]), float(p[2]) if len(p) > 2 else 0.0)
        if not P or P[-1].DistanceTo(q) > 1e-7:
            P.append(q)
    if len(P) > 2 and P[0].DistanceTo(P[-1]) < 1e-7:
        P.pop()
        ferme = True
    if ferme and len(P) > 2:
        P.append(P[0])
    haut = rg.Vector3d(0, 0, 0)   # normale du polygone (Newell) ; droite ou points alignés : la verticale
    for a, b in zip(P, P[1:] + P[:1]):
        haut += rg.Vector3d((a.Y - b.Y) * (a.Z + b.Z), (a.Z - b.Z) * (a.X + b.X), (a.X - b.X) * (a.Y + b.Y))
    if haut.Length < 1e-9 or not haut.Unitize():
        haut = rg.Vector3d.ZAxis
    if haut.Z < -1e-9:
        haut = -haut
    travees = []
    for a, b in zip(P, P[1:]):
        t = _unit(b - a)
        travees.append({"pts": [[a.X, a.Y, a.Z], [b.X, b.Y, b.Z]], "lisse": 0, "t0": [t.X, t.Y, t.Z],
                        "t1": [t.X, t.Y, t.Z]})
    return {"travees": travees, "ferme": 1 if ferme and len(P) > 3 else 0, "haut": [haut.X, haut.Y, haut.Z]}


def _trace(c, ferme=None):
    if isinstance(c, dict):
        return c, None
    if isinstance(c, rg.Curve):
        return decrire(c, 1.0)
    t = tracer(c, bool(ferme))
    return (t, None) if t["travees"] else (None, "il faut au moins deux points.")


def _onglet(n1, n2):
    k = 1.0 + n1 * n2
    k = max(k, 0.12)   # rebroussement très aigu : onglet limité
    return (n1 + n2) / k


class Corniche(object):
    """geometrie [(Brep, couleur, "corniche")], boite, pieces, solide, longueur, messages."""
    def __init__(self):
        self.geometrie, self.messages = [], []
        self.boite = rg.BoundingBox.Empty
        self.pieces, self.solide, self.longueur, self.faces = 0, False, 0.0, 0


def corniche(courbe, profil="doucine", hauteur=None, saillie=None, emploi="corniche", cote=None, accroche=None,
             renverse=None, retours=True, ferme=None, decalage=0.0, gradins=None, loi=None, couleur=None):
    """Profil balayé le long de la courbe d'appui (points en mètres, Curve en mètres, ou tracé de decrire)."""
    out = Corniche()
    tr, refus = _trace(courbe, ferme)
    if tr is None:
        out.messages.append("Corniche : " + refus)
        return out
    acc0, renv0, cote0 = _EMPLOI.get(emploi, _EMPLOI["corniche"])
    accroche = accroche or acc0
    renverse = renv0 if renverse is None else bool(renverse)
    pr = profil if isinstance(profil, Profil) else Profil(profil, hauteur, saillie, renverse, gradins)
    couleur = couleur or (CATALOGUE[pr.cle]["couleur"] if pr.cle in CATALOGUE else PLATRE)
    haut = _unit(_v(tr["haut"]))
    clos = bool(tr.get("ferme"))
    decalage = borner("decalage", decalage or 0.0)

    # -- travées : points, tangentes aux bouts ; profil variable -> sections rapprochées partout
    trav = []
    for t in tr["travees"]:
        pts = [rg.Point3d(*p) for p in t["pts"]]
        lisse = bool(t.get("lisse"))
        if loi is not None and not lisse and len(pts) == 2:
            n = max(1, int(math.ceil(pts[0].DistanceTo(pts[1]) / PAS_MODULATION)))
            if n > 1:
                pts = [pts[0] + (pts[1] - pts[0]) * (i / float(n)) for i in range(n + 1)]
        trav.append((pts, lisse or (loi is not None and len(pts) > 2), _unit(_v(t["t0"])), _unit(_v(t["t1"]))))
    longueur = sum(a.DistanceTo(b) for pts, _l, _a, _b in trav for a, b in zip(pts, pts[1:]))
    out.longueur = longueur
    if longueur < 1e-6:
        out.messages.append("Corniche : courbe trop courte.")
        return out

    # -- côté : gauche = haut × tangente ; courbe fermée : extérieur ou intérieur selon le sens du tracé
    cote = cote or (cote0 if clos else "gauche")
    if cote in ("exterieur", "interieur"):
        aire = rg.Vector3d(0, 0, 0)
        tous = [p for pts, _l, _a, _b in trav for p in pts[:-1]]
        for a, b in zip(tous, tous[1:] + tous[:1]):
            aire += rg.Vector3d.CrossProduct(rg.Vector3d(a), rg.Vector3d(b))
        direct = aire * haut > 0          # sens direct : l'intérieur est à gauche
        sigma = (1.0 if direct else -1.0) * (1.0 if cote == "interieur" else -1.0)
    else:
        sigma = -1.0 if cote == "droite" else 1.0
    normale = lambda t: _unit(rg.Vector3d.CrossProduct(haut, t)) * sigma

    # -- stations : point, vecteur de saillie (onglet), abscisse ; travées : indices de stations
    stations, travees = [], []
    cumul = [0.0]

    def station(p, m, s):
        stations.append({"p": p, "m": m, "u": s / longueur})
        return len(stations) - 1

    nt = len(trav)
    for a, (pts, lisse, t0, t1) in enumerate(trav):
        if a == 0:
            if clos:
                m0 = _onglet(normale(trav[-1][3]), normale(t0))
            elif retours:
                i_plat = station(pts[0], -t0, 0.0)
                m0 = normale(t0) - t0
            else:
                m0 = normale(t0)
            i0 = station(pts[0], m0, 0.0)
            if not clos and retours:
                travees.append(([i_plat, i0], False))
        else:
            i0 = travees[-1][0][-1]
        idx = [i0]
        s = cumul[0]
        for j in range(1, len(pts) - 1):
            s += pts[j - 1].DistanceTo(pts[j])
            m = _onglet(normale(_unit(pts[j] - pts[j - 1])), normale(_unit(pts[j + 1] - pts[j])))
            idx.append(station(pts[j], m, s))
        s += pts[-2].DistanceTo(pts[-1])
        cumul[0] = s
        if a == nt - 1:
            if clos:
                idx.append(travees[0][0][0] if travees else idx[0])
            elif retours:
                idx.append(station(pts[-1], normale(t1) + t1, s))
            else:
                idx.append(station(pts[-1], normale(t1), s))
        else:
            idx.append(station(pts[-1], _onglet(normale(t1), normale(trav[a + 1][2])), s))
        travees.append((idx, lisse))
    if not clos and retours:
        i_fin = travees[-1][0][-1]
        travees.append(([i_fin, station(stations[i_fin]["p"], trav[-1][3], cumul[0])], False))

    # -- sections
    def taille(st, i):
        h, s = pr.hauteur, pr.saillie
        if loi is not None:
            p = st["p"]
            # objet continu : pas d'indice d'élément (les séquenceurs avancent avec u, comme M.valeur)
            mod = loi("corniche", None, None, st["u"], 0.0, {"hauteur": h, "saillie": s}, (p.X, p.Y, p.Z))
            # ramenées dans les bornes, sans arrondi au pas (le profil varie en continu)
            h = max(REGLAGES["hauteur"][2], min(REGLAGES["hauteur"][3], float(mod.get("hauteur", h))))
            s = max(REGLAGES["saillie"][2], min(REGLAGES["saillie"][3], float(mod.get("saillie", s))))
        return h, s

    sections = []
    for i, st in enumerate(stations):
        h, s = taille(st, i)
        y0 = {"haut": -1.0, "axe": -0.5}.get(accroche, 0.0) + decalage / h
        sections.append([_courbe(g, st["p"], st["m"] * s, haut * h, y0) for g in pr.unite])

    def meme(c1, c2):
        return c1.PointAtStart.DistanceTo(c2.PointAtStart) < 1e-9 and c1.PointAtEnd.DistanceTo(c2.PointAtEnd) < 1e-9 \
            and c1.PointAt(c1.Domain.Mid).DistanceTo(c2.PointAt(c2.Domain.Mid)) < 1e-9

    def regle(i, j):
        """Faces entre les sections i et j (une par segment de profil)."""
        faces = []
        for g, (c1, c2) in zip(pr.unite, zip(sections[i], sections[j])):
            if meme(c1, c2):
                continue
            if g[0] == "l":
                q = [c1.PointAtStart, c1.PointAtEnd, c2.PointAtEnd, c2.PointAtStart]
                d = []
                for p in q:
                    if not d or (p.DistanceTo(d[-1]) > 1e-9 and p.DistanceTo(d[0]) > 1e-9):
                        d.append(p)
                if len(d) == 4:
                    faces.append(rg.Brep.CreateFromCornerPoints(d[0], d[1], d[2], d[3], TOL))
                elif len(d) == 3:
                    faces.append(rg.Brep.CreateFromCornerPoints(d[0], d[1], d[2], TOL))
            else:
                srf = rg.NurbsSurface.CreateRuledSurface(c1, c2)
                if srf is not None:
                    faces.append(srf.ToBrep())
        return faces

    def ferme_section(i):
        j = rg.Curve.JoinCurves(sections[i], TOL)
        return j[0] if j is not None and len(j) == 1 else None

    faces = []
    for idx, lisse in travees:
        fait = False
        if lisse and len(idx) > 2:
            try:
                boucle = idx[0] == idx[-1]
                crvs = [ferme_section(i) for i in (idx[:-1] if boucle else idx)]
                if all(c is not None for c in crvs) and len(crvs) >= (3 if boucle else 2):
                    res = rg.Brep.CreateFromLoft(crvs, rg.Point3d.Unset, rg.Point3d.Unset, rg.LoftType.Normal, boucle)
                    if res is not None and len(res) > 0 and all(b is not None and b.IsValid for b in res):
                        faces.extend(res)
                        fait = True
            except Exception:
                fait = False
        if not fait:
            for i, j in zip(idx, idx[1:]):
                faces.extend(regle(i, j))
    if not clos:   # bouts : sections planes
        for i in (travees[0][0][0], travees[-1][0][-1]):
            c = ferme_section(i)
            caps = rg.Brep.CreatePlanarBreps(c, TOL) if c is not None else None
            if caps is not None and len(caps):
                faces.extend(caps)
            else:
                out.messages.append("Corniche : bout non fermé.")
    faces = [f for f in faces if f is not None]
    res = rg.Brep.JoinBreps(faces, TOL)
    if res is None or len(res) == 0:
        res = rg.Brep.JoinBreps(faces, 10 * TOL)
    breps = list(res) if res is not None else []
    out.solide = bool(breps) and all(b.IsSolid for b in breps)
    for b in breps:
        try:
            if b.IsSolid and b.SolidOrientation == rg.BrepSolidOrientation.Inward:
                b.Flip()
            b.MergeCoplanarFaces(TOL)
        except Exception:
            pass
        out.geometrie.append((b, couleur, "corniche"))
        out.boite.Union(b.GetBoundingBox(True))
        out.faces += b.Faces.Count
    out.pieces = len(breps)
    if breps and not out.solide:
        out.messages.append("Corniche : volume non fermé (%d morceaux)." % len(breps))
    if not breps:
        out.messages.append("Corniche : aucune surface construite.")
    return out


# ----------------------------------------------------------------------------
# Réglages dans une fenêtre d'options
# ----------------------------------------------------------------------------
COTES = [("auto", "Automatique (extérieur d'un contour, intérieur d'une pièce)"), ("gauche", "À gauche de la courbe"),
         ("droite", "À droite de la courbe"), ("exterieur", "Extérieur du contour"), ("interieur", "Intérieur du contour")]


def parametres(prefixe="corniche_", cle="doucine", emploi="corniche"):
    from gdl_core import P, avance
    d = CATALOGUE[cle]["defauts"]
    ps = [P(prefixe + "profil", "Profil", "choice", cle, options=profils()),
          P(prefixe + "hauteur", REGLAGES["hauteur"][0], "length", d["hauteur"], REGLAGES["hauteur"][2], REGLAGES["hauteur"][3]),
          P(prefixe + "saillie", REGLAGES["saillie"][0], "length", d["saillie"], REGLAGES["saillie"][2], REGLAGES["saillie"][3]),
          avance(P(prefixe + "gradins", REGLAGES["gradins"][0], "int", d.get("gradins", 3), 1, 12)),
          P(prefixe + "emploi", "Emploi", "choice", emploi, options=EMPLOIS),
          P(prefixe + "cote", "Côté", "choice", "auto", options=COTES),
          P(prefixe + "retours", "Retours en bout (courbe ouverte)", "bool", 1),
          avance(P(prefixe + "decalage", REGLAGES["decalage"][0], "length", 0.0, -3.0, 3.0))]
    return ps


def contraindre(values, changed="", prefixe="corniche_"):
    """Au changement de profil, hauteur, saillie et nombre de gradins reprennent ses défauts."""
    if changed != prefixe + "profil":
        return values
    values = dict(values)
    c = values.get(prefixe + "profil")
    if c in CATALOGUE:
        for n, x in CATALOGUE[c]["defauts"].items():
            values[prefixe + n] = x
    return values


def lire(values, prefixe="corniche_"):
    """Arguments de corniche() depuis les valeurs d'une fenêtre d'options."""
    c = values.get(prefixe + "profil") or "doucine"
    if c not in CATALOGUE:
        c = "doucine"
    cote = values.get(prefixe + "cote") or "auto"
    return {"profil": c, "hauteur": values.get(prefixe + "hauteur"), "saillie": values.get(prefixe + "saillie"),
            "gradins": values.get(prefixe + "gradins"), "emploi": values.get(prefixe + "emploi") or "corniche",
            "cote": None if cote == "auto" else cote, "retours": bool(values.get(prefixe + "retours", 1)),
            "decalage": values.get(prefixe + "decalage") or 0.0}


# ----------------------------------------------------------------------------
# Commande « Corniche » du sélecteur
# ----------------------------------------------------------------------------
_dernier_message = [""]


def _loi(values):
    """Loi de modulation si l'onglet Modulation est actif, sinon None (profil constant : onglets exacts)."""
    brut = values.get("modulation")
    try:
        import gdl_modulation as M
        if isinstance(brut, dict) and brut.get("version") == 2:
            actif = bool(brut.get("actif"))
        else:
            actif = bool(M.lire(brut)["actif"])
        if not actif:
            return None
        M.remettre_bornes()
        return M.loi(values)
    except Exception:
        return None


def build(values):
    args = lire(values)
    tr = values.get("trace")
    if not tr:
        return []
    args["loi"] = _loi(values)
    c = corniche(tr, **args)
    msg = "\n".join(c.messages)
    if msg and msg != _dernier_message[0]:
        print(msg)
    _dernier_message[0] = msg
    return c.geometrie


def spec(cle=None):
    import gdl_lib
    cle = cle if cle in CATALOGUE else "doucine"
    ps = parametres("corniche_", cle)
    tabs = [("Profil", ps[:4]), ("Pose", ps[4:])]

    def constrain(values, changed=""):
        values = contraindre(values, changed)
        mod = values.get("modulation")
        if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("cables") \
                and not mod.get("liens"):
            values = dict(values)
            values.pop("modulation")
        return values

    return {
        "id": ID, "name": "Corniche", "dialog_title": "Options de la corniche", "general": [], "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer,
        "version": gdl_lib.version_moteur() + "+corniche" + VERSION,
        "modulation": cibles, "habillage": lambda s: outils_habillage.corniche(s, sys.modules[__name__]),
        "meta": {"source": "Générateur de corniches de Curiosity",
                 "comment": "Profil d'après : " + CATALOGUE[cle]["reference"]},
    }


def familles():
    return {CATEGORIE: {"Corniche": [(CATALOGUE[c]["nom"], PREFIX + c, None, "Essentiel", "Curiosity")
                                     for c in PROFILS]}}


def creer(spec_, cid=None, values=None, demander=True):
    """Pose une corniche le long d'une courbe sélectionnée. cid, values, demander=False : sans dialogue."""
    import scriptcontext as sc
    import rhinoscriptsyntax as rs
    import Rhino.DocObjects as rdo
    import gdl_core as core
    doc = sc.doc
    if cid is None:
        cid = rs.GetObject("Courbe d'appui de la corniche (ligne mur/plafond, arête du meuble, ligne au sol)",
                           rs.filter.curve, preselect=True)
    if not cid:
        return None
    crv = rs.coercecurve(cid)
    k = core.unit_factor(doc)
    tr, refus = decrire(crv, k)
    if tr is None:
        print("Corniche : " + refus)
        if demander:
            rs.MessageBox("Corniche : " + refus)
        return None
    o = tr["travees"][0]["pts"][0]
    for t in tr["travees"]:
        t["pts"] = [[round(p[0] - o[0], 6), round(p[1] - o[1], 6), round(p[2] - o[2], 6)] for p in t["pts"]]
    vals = core.defaults_of(spec_["tabs"], spec_["general"])
    vals.update(values or {})
    vals["trace"] = tr
    if demander:
        vals = core.ask_options(spec_, vals, doc)
        if vals is None or vals == core.SWAP:
            return None
    else:
        vals = spec_["constrain"](vals)
    idx, _name = core.ensure_definition(doc, spec_, vals)
    xf = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, vals)
    import gdl_lien
    import gdl_suivi_courbe
    gdl_suivi_courbe.lier(doc, attr, cid)      # la corniche suit sa courbe
    new_id = gdl_lien.poser(doc, idx, xf, attr)
    doc.Views.Redraw()
    return new_id


# ----------------------------------------------------------------------------
# Le tracé relu sur la courbe retouchée (gdl_suivi_courbe) ; sert aussi à la moulure
# ----------------------------------------------------------------------------
SENS = "trace_sens"      # -1 : courbe retournée (Inverser) depuis la pose, elle est lue à l'envers


def cote_reel(tr, cote):
    """1 : la moulure est à gauche du tracé (haut x tangente) ; -1 : à droite."""
    if cote not in ("exterieur", "interieur"):
        return -1.0 if cote == "droite" else 1.0
    haut, aire = _v(tr["haut"]), rg.Vector3d(0, 0, 0)
    tous = [_v(p) for t in tr["travees"] for p in t["pts"][:-1]]
    for a, b in zip(tous, tous[1:] + tous[:1]):
        aire += rg.Vector3d.CrossProduct(a, b)
    return (1.0 if aire * haut > 0 else -1.0) * (1.0 if cote == "interieur" else -1.0)


def _pli(tr):
    """De quel côté tourne le tracé, vu de « haut » (invariant quand on le tourne d'un bloc)."""
    P = [_v(p) for t in tr["travees"] for p in t["pts"]]
    s = rg.Vector3d(0, 0, 0)
    for a, b in zip(P, P[1:]):
        s += rg.Vector3d.CrossProduct(a - P[0], b - P[0])
    return s * _v(tr["haut"])


def _longueurs(tr):
    return [(_v(t["pts"][-1]) - _v(t["pts"][0])).Length for t in tr["travees"]]


def relire_trace(doc, obj, crv, values):
    """(réglages, tracé relatif, place) d'après la courbe retouchée. La moulure reste du côté où elle était : sens de la
    courbe inversé, ou plan du mur dont la normale change de signe. Lève gdl_lien.Refus."""
    import gdl_core as core
    import gdl_lien
    import gdl_suivi_courbe
    k = core.unit_factor(doc)
    values = dict(values)

    def lire_courbe(envers):
        c = crv
        if envers:
            c = crv.DuplicateCurve()
            c.Reverse()
        tr, refus = decrire(c, k)
        if tr is None:
            raise gdl_lien.Refus(refus)
        return tr

    envers = values.get(SENS) == -1
    tr, avant = lire_courbe(envers), values.get("trace")
    bouts = lambda t: (rg.Point3d(_v(t["travees"][0]["pts"][0])), rg.Point3d(_v(t["travees"][-1]["pts"][-1])))
    if avant and not tr["ferme"] and not avant.get("ferme"):
        xf = gdl_suivi_courbe.pose(obj)
        dep = rg.Vector3d(xf[0, 3] / k, xf[1, 3] / k, xf[2, 3] / k)
        (a0, a1), (b0, b1) = bouts(avant), bouts(tr)
        a0, a1 = a0 + dep, a1 + dep
        if a0.DistanceTo(a1) > 1e-3 and b0.DistanceTo(a1) < 1e-4 and b1.DistanceTo(a0) < 1e-4:
            envers = not envers
            tr = lire_courbe(envers)
    if avant:
        h0, h1 = _v(avant["haut"]), _v(tr["haut"])
        if abs(h1.Z) < 0.1 and abs(h0.Z) < 0.1 and h0 * h1 < 0.9999:      # courbe sur un mur ; même normale : retouche ou miroir
            l0, l1 = _longueurs(avant), _longueurs(tr)
            d_un_bloc = len(l0) == len(l1) and all(abs(a - b) < 1e-4 for a, b in zip(l0, l1)) and abs(_pli(avant)) > 1e-6
            if (_pli(avant) * _pli(tr) < 0) if d_un_bloc else h0 * h1 < 0:
                tr["haut"] = [-x for x in tr["haut"]]
    if envers:
        values[SENS] = -1
    else:
        values.pop(SENS, None)
    o = tr["travees"][0]["pts"][0]
    for t in tr["travees"]:
        t["pts"] = [[round(p[0] - o[0], 6), round(p[1] - o[1], 6), round(p[2] - o[2], 6)] for p in t["pts"]]
    values["trace"] = tr
    return values, avant, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)


def retourne(obj):
    """Vrai si l'objet a été mis en miroir avec sa courbe : la moulure passe de l'autre côté du tracé."""
    return obj.InstanceXform.Determinant < 0


def relire_lien(doc, obj, crv, values):
    values, avant, xf = relire_trace(doc, obj, crv, values)
    tr, c = values["trace"], values.get("corniche_cote") or "auto"
    auto = _EMPLOI.get(values.get("corniche_emploi"), _EMPLOI["corniche"])[2]
    vrai = lambda t, x: (auto if t.get("ferme") else "gauche") if x == "auto" else x
    if not tr["ferme"] and retourne(obj):
        values["corniche_cote"] = "gauche" if cote_reel(tr, vrai(tr, c)) < 0 else "droite"
    elif avant and c == "auto" and bool(avant.get("ferme")) != bool(tr["ferme"]):      # contour ouvert ou refermé
        s = cote_reel(avant, vrai(avant, c))
        if s != cote_reel(tr, vrai(tr, c)):
            values["corniche_cote"] = "gauche" if s > 0 else "droite"
    return values, xf


def prendre_lien(doc, curve_ids=None):
    import gdl_suivi_courbe
    return gdl_suivi_courbe.prendre(doc, sys.modules[__name__], curve_ids)


def modifier(oid, choisir_type=None):
    import gdl_suivi_courbe
    return gdl_suivi_courbe.modifier(oid, sys.modules[__name__], choisir_type)
