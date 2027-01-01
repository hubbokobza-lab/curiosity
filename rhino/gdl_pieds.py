# -*- coding: utf-8 -*-
"""Pieds de meuble paramétriques et répartition sous un contour.

Brique commune des générateurs de meubles (tables, armoire, banquette, vitrines) : voir
docs/pieds-corniches-interface.md. Tout est en mètres ; le sol est z = 0, l'axe de fixation en tête
du pied passe par (0, 0) et la tête est à z = hauteur.

    p = pied("fuseau", hauteur=0.18, inclinaison=8)        -> Pied (geometrie, boite, tete, debord…)
    poses = repartir(contour, "fuseau", retrait=0.04)      -> [{"p", "direction", "angle", "role"…}]
    pt = pietement(contour, "fuseau", {...}, doc=sc.doc)   -> Pietement (geometrie en blocs, hauteur…)

Modèles tirés de références réelles (CATALOGUE[cle]["reference"]). Chaque réglage déclare un minimum,
un maximum et un pas (REGLAGES), pour les modulateurs.
"""
from __future__ import division, print_function, absolute_import
import sys, math, json, hashlib
import Rhino
import Rhino.Geometry as rg

ID = "PIEDS"
PREFIX = ID + ":"
CATEGORIE = "Pieds et corniches"
# À monter à chaque correction de la géométrie (le nom des blocs change).
VERSION = "5"          # 5 : pieds en bloc réunis quand ils se chevauchent ; 4 : plateau maillé en bandes, dessus et dessous d'un seul tenant
TOL = 1e-4
COURBE = "Curiosity Courbe"  # texte utilisateur : identifiant de la courbe d'origine

import gdl_maillage_leger
import gdl_matieres
import gdl_quads
import gdl_teintes
import pieds_plan as PL
import outils_habillage
try:
    from importlib import reload as _recharger
except ImportError:
    _recharger = reload  # noqa: F821 (Rhino 7 : IronPython 2.7)
_recharger(PL)            # le sélecteur ne recharge que ce module-ci
from pieds_plan import (CHENE, NOYER, MACASSAR, ORME, LAQUE, ACIER, CHROME, LAITON, BLANC, OCRE, STYLES, REGLAGES,
                        ORDRE_REGLAGES, GEOMETRIQUES, MODELES, CATALOGUE, CADRES, CHOIX, ORDRE_CHOIX, ORDRE_CADRE, SEUIL_ANGLE,
                        modeles, reglages, borner, valeurs, choix, cadre_dans_l_axe, ceinture, _Contour)

# Ce que la modulation peut faire varier pied par pied (la hauteur non : le meuble reste d'aplomb)
MODULABLES = [("inclinaison", "Inclinaison (°)"), ("haut", "Section en tête (m)"), ("bas", "Section au sol (m)"),
              ("rotation", "Rotation (°)")]
CIBLES = [("pied", "Pieds", MODULABLES)]


def cibles(values=None):
    """Réglages modulables avec bornes et pas (docs/modulation-interface.md), à mettre dans
    spec["modulation"] ou à ajouter aux cibles de son générateur."""
    try:
        import gdl_modulation as M
        c = M.cible
    except Exception:
        return CIBLES
    r = REGLAGES
    return [("pied", "Pieds", [
        c("inclinaison", "Inclinaison", 0.0, 15.0, r["inclinaison"][4], unite="°"),
        c("haut", "Section en tête", 0.03, 0.08, 0.005, unite="m"),
        c("bas", "Section au sol", 0.015, 0.06, 0.005, unite="m"),
        c("rotation", "Rotation", -30.0, 30.0, 5.0, unite="°"),
    ])]





# ----------------------------------------------------------------------------
# Géométrie élémentaire
# ----------------------------------------------------------------------------
def _solide(b):
    if b is None:
        return None
    try:
        if b.SolidOrientation == rg.BrepSolidOrientation.Inward:
            b.Flip()
    except Exception:
        pass
    return b


def _joindre(faces):
    faces = [f for f in faces if f is not None]
    if not faces:
        return None
    res = rg.Brep.JoinBreps(faces, TOL)
    if res is None or len(res) == 0:
        return None
    return _solide(res[0])


def _revolution(courbe):
    """Courbe de profil dans le plan xz (x = rayon) -> solide de révolution autour de z, bouts fermés."""
    rev = rg.RevSurface.Create(courbe, rg.Line(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1)))
    if rev is None:
        return None
    b = rg.Brep.CreateFromRevSurface(rev, True, True)
    if b is not None and not b.IsSolid:
        c = b.CapPlanarHoles(TOL)
        b = c if c is not None else b
    return _solide(b)


def _profil(points):
    """[(r, z)] -> polyligne de profil (plan xz)."""
    return rg.PolylineCurve([rg.Point3d(max(r, 0.0), 0.0, z) for r, z in points])


def _carre(z, cx, cy, dx, dy):
    """Sommets d'un rectangle horizontal de demi-côtés dx, dy centré en (cx, cy), à la cote z."""
    return [rg.Point3d(cx - dx, cy - dy, z), rg.Point3d(cx + dx, cy - dy, z),
            rg.Point3d(cx + dx, cy + dy, z), rg.Point3d(cx - dx, cy + dy, z)]


def _fut(niveaux):
    """Fût à section rectangulaire : niveaux = [(z, cx, cy, dx, dy)] du bas vers le haut -> un solide
    à faces planes (les niveaux de même cote donnent un ressaut)."""
    carres = [_carre(*n) for n in niveaux]
    faces = []
    for a, b in zip(carres, carres[1:]):
        for i in range(4):
            j = (i + 1) % 4
            if a[i].DistanceTo(b[i]) < 1e-9 and a[j].DistanceTo(b[j]) < 1e-9:
                continue
            faces.append(rg.Brep.CreateFromCornerPoints(a[i], a[j], b[j], b[i], TOL))
    for c in (carres[0], carres[-1]):
        faces.append(rg.Brep.CreateFromCornerPoints(c[0], c[1], c[2], c[3], TOL))
    return _joindre(faces)


def _fut_lisse(niveaux):
    """Même fût, mais lissé d'un niveau à l'autre (pied sabre) ; à défaut, faces planes."""
    try:
        crvs = []
        for n in niveaux:
            c = _carre(*n)
            crvs.append(rg.PolylineCurve(c + [c[0]]))
        res = rg.Brep.CreateFromLoft(crvs, rg.Point3d.Unset, rg.Point3d.Unset, rg.LoftType.Normal, False)
        if res is not None and len(res) > 0:
            b = res[0].CapPlanarHoles(TOL)
            if b is not None and b.IsSolid:
                return _solide(b)
    except Exception:
        pass
    return _fut(niveaux)


def _boite(x0, x1, y0, y1, z0, z1):
    bb = rg.BoundingBox(rg.Point3d(min(x0, x1), min(y0, y1), min(z0, z1)),
                        rg.Point3d(max(x0, x1), max(y0, y1), max(z0, z1)))
    return rg.Box(bb).ToBrep()


def _prisme(points, vec):
    """Extrusion fermée d'un contour polygonal (Point3d) selon vec."""
    crv = rg.PolylineCurve(list(points) + [points[0]])
    srf = rg.Surface.CreateExtrusion(crv, vec)
    if srf is None:
        return None
    b = srf.ToBrep()
    c = b.CapPlanarHoles(TOL)
    return _solide(c if c is not None else b)


def _tube(courbe, r):
    res = rg.Brep.CreatePipe(courbe, r, False, rg.PipeCapMode.Flat, True, TOL, 0.01)
    return _solide(res[0]) if res is not None and len(res) else None


def _incliner(geos, h, angle, direction):
    """Écarte le bas du pied : cisaillement qui garde la tête (z = h) en place et les coupes horizontales."""
    t = math.tan(math.radians(angle))
    if abs(t) < 1e-9:
        return
    plan = rg.Plane(rg.Point3d(0, 0, h), rg.Vector3d.XAxis, rg.Vector3d.YAxis)
    xf = rg.Transform.Shear(plan, rg.Vector3d.XAxis, rg.Vector3d.YAxis,
                            rg.Vector3d(-t * math.cos(direction), -t * math.sin(direction), 1.0))
    for g in geos:
        try:
            g.MakeDeformable()
        except Exception:
            pass
        g.Transform(xf)


# ----------------------------------------------------------------------------
# Modèles : f(v, direction, longueur) -> ([(géométrie, couleur)], (tête lx, ly))
# ----------------------------------------------------------------------------
def _m_fuseau(v, c, d, L):
    h, ra, rb = v["hauteur"], v["haut"] / 2.0, min(v["bas"], v["haut"]) / 2.0
    s = min(v.get("sabot", 0.0), h * 0.6)
    r = lambda z: rb + (ra - rb) * z / h
    out = []
    if s > 0.004:
        out.append((_revolution(_profil([(rb, 0.0), (r(s), s)])), c[1]))
        out.append((_revolution(_profil([(r(s), s), (ra, h)])), c[0]))
    else:
        out.append((_revolution(_profil([(rb, 0.0), (ra, h)])), c[0]))
    _incliner([g for g, _c in out], h, v["inclinaison"], d)
    return out, (2 * ra, 2 * ra)


def _m_rond(v, c, d, L):
    h, ra, rb = v["hauteur"], v["haut"] / 2.0, v["bas"] / 2.0
    ch = min(0.003, rb * 0.3, h * 0.1)
    g = _revolution(_profil([(rb - ch, 0.0), (rb, ch), (ra, h)]))
    _incliner([g], h, v["inclinaison"], d)
    return [(g, c[0])], (2 * ra, 2 * ra)


def _m_compas(v, c, d, L):
    """Jambe en tôle : large dans le sens de l'écartement, mince dans l'autre."""
    h, a, b = v["hauteur"], v["haut"], min(v["bas"], v["haut"])
    ep = max(0.012, a * 0.28)
    eb = max(0.010, min(ep, b))
    # bord intérieur d'aplomb sous la tête, bord extérieur fuyant : la jambe s'affine vers le sol
    g = _fut([(0.0, -a / 2.0 + b / 2.0, 0.0, b / 2.0, eb / 2.0), (h, 0.0, 0.0, a / 2.0, ep / 2.0)])
    _incliner([g], h, v["inclinaison"], 0.0)
    if abs(d) > 1e-9:
        g.Transform(rg.Transform.Rotation(d, rg.Vector3d.ZAxis, rg.Point3d.Origin))
    return [(g, c[0])], (a, ep)


def _m_sabre(v, c, d, L):
    h, a, b = v["hauteur"], v["haut"] / 2.0, min(v["bas"], v["haut"]) / 2.0
    D = h * math.tan(math.radians(v["inclinaison"]))
    n = 8
    niv = []
    for i in range(n + 1):
        t = i / float(n)            # 0 au sol, 1 en tête
        e = D * (1.0 - t) ** 2      # la jambe part d'aplomb en tête et se cambre vers le sol
        dm = b + (a - b) * t
        niv.append((h * t, e * math.cos(d), e * math.sin(d), dm, dm))
    return [(_fut_lisse(niv), c[0])], (2 * a, 2 * a)


def _m_gaine(v, c, d, L):
    h, a, b = v["hauteur"], v["haut"] / 2.0, min(v["bas"], v["haut"]) / 2.0
    s = min(v.get("sabot", 0.0), h * 0.6)
    dm = lambda z: b + (a - b) * z / h
    out = []
    if s > 0.004:
        out.append((_fut([(0.0, 0, 0, b, b), (s, 0, 0, dm(s), dm(s))]), c[1]))
        out.append((_fut([(s, 0, 0, dm(s), dm(s)), (h, 0, 0, a, a)]), c[0]))
    else:
        out.append((_fut([(0.0, 0, 0, b, b), (h, 0, 0, a, a)]), c[0]))
    _incliner([g for g, _c in out], h, v["inclinaison"], d)
    return out, (2 * a, 2 * a)


def _m_bloc(v, c, d, L):
    h, a, b = v["hauteur"], v["haut"] / 2.0, v["bas"] / 2.0
    ch = min(0.004, a * 0.2, b * 0.2, h * 0.1)
    g = _fut([(0.0, 0, 0, b - ch, b - ch), (ch, 0, 0, b, b), (h, 0, 0, a, a)])
    _incliner([g], h, v["inclinaison"], d)
    return [(g, c[0])], (2 * a, 2 * a)


def _m_gradins(v, c, d, L):
    h, a, b = v["hauteur"], v["haut"] / 2.0, min(v["bas"], v["haut"]) / 2.0
    n = max(1, int(v.get("bagues", 3)))
    niv = []
    for i in range(n):  # du sol vers la tête : gradins de plus en plus larges
        dm = b + (a - b) * (i / float(n - 1) if n > 1 else 1.0)
        niv.append((h * i / n, 0, 0, dm, dm))
        niv.append((h * (i + 1) / n, 0, 0, dm, dm))
    g = _fut(niv)
    _incliner([g], h, v["inclinaison"], d)
    return [(g, c[0])], (2 * a, 2 * a)


def _m_tourne(v, c, d, L):
    h, a, b = v["hauteur"], v["haut"], min(v["bas"], v["haut"])
    n = max(1, int(v.get("bagues", 4)))
    de = min(a, h * 0.22)                  # dé de raccordement, carré, en tête
    ht = h - de
    hb = ht / n
    segs = []
    p0 = None
    for i in range(n):
        R = (b + (a - b) * (i + 0.5) / n) / 2.0
        R = min(R, hb * 0.75)              # bague jamais plus saillante que haute
        col = R * 0.5
        z0, z1 = hb * i, hb * (i + 1)
        q0, q1 = rg.Point3d(col, 0, z0), rg.Point3d(col, 0, z1)
        if p0 is not None and p0.DistanceTo(q0) > 1e-9:
            segs.append(rg.LineCurve(p0, q0))
        segs.append(rg.ArcCurve(rg.Arc(q0, rg.Point3d(R, 0, (z0 + z1) / 2.0), q1)))
        p0 = q1
    joint = rg.Curve.JoinCurves(segs, TOL)
    out = []
    if joint is not None and len(joint) == 1:
        out.append((_revolution(joint[0]), c[0]))
    else:
        for s in segs:
            out.append((_revolution(s), c[0]))
    out.append((_boite(-a / 2.0, a / 2.0, -a / 2.0, a / 2.0, ht, h), c[0]))
    _incliner([g for g, _c in out], h, v["inclinaison"], d)
    return out, (a, a)


def _m_boule(v, c, d, L):
    h, R = v["hauteur"], v["haut"] / 2.0
    rb = min(v["bas"] / 2.0, R * 0.95)
    arc = rg.ArcCurve(rg.Arc(rg.Point3d(rb, 0, 0), rg.Point3d(R, 0, h / 2.0), rg.Point3d(rb, 0, h)))
    return [(_revolution(arc), c[0])], (2 * rb, 2 * rb)


def _m_epingle(v, c, d, L):
    h, e, dia = v["hauteur"], v["haut"], v["bas"]
    r = dia / 2.0
    pl = 0.003                                     # platine de fixation
    a = math.radians(v["inclinaison"])
    h1 = h - pl
    Lg = (h1 - r) / math.cos(a)                    # longueur de l'axe du fil, de la tête au point bas
    rb = max(2.5 * dia, 0.012)
    rb = min(rb, e * 0.45)
    Lv = Lg
    for _k in range(12):                           # sommet du V tel que le coude touche le sol
        sin_p = (e / 2.0) / math.hypot(e / 2.0, Lv)
        Lv = Lg + rb * (1.0 / sin_p - 1.0)
    sin_p = (e / 2.0) / math.hypot(e / 2.0, Lv)
    tan_p = (e / 2.0) / Lv
    t = rb / tan_p                                 # du sommet aux points de tangence

    def P(vv, w):                                  # plan du pied : vv en travers, w le long de l'axe
        x = w * math.sin(a)
        return rg.Point3d(x * math.cos(d) - vv * math.sin(d), x * math.sin(d) + vv * math.cos(d), h1 - w * math.cos(a))
    lv = math.hypot(e / 2.0, Lv)
    T1 = (-(e / 2.0) * t / lv, Lv - Lv * t / lv)
    T2 = (-T1[0], T1[1])
    segs = [rg.LineCurve(P(-e / 2.0, 0.0), P(*T1)),
            rg.ArcCurve(rg.Arc(P(*T1), P(0.0, Lg), P(*T2))),
            rg.LineCurve(P(*T2), P(e / 2.0, 0.0))]
    joint = rg.Curve.JoinCurves(segs, TOL)
    out = []
    if joint is not None and len(joint) == 1:
        out.append((_tube(joint[0], r), c[0]))
    else:
        for s in segs:
            out.append((_tube(s, r), c[0]))
    lx, ly = 0.04, e + 0.03
    plat = _boite(-lx / 2.0, lx / 2.0, -ly / 2.0, ly / 2.0, h1, h)
    if abs(d) > 1e-9:
        plat.Transform(rg.Transform.Rotation(d, rg.Vector3d.ZAxis, rg.Point3d.Origin))
    out.append((plat, c[0]))
    return out, (lx, ly)


def _m_tulipe(v, c, d, L):
    h, ra, R = v["hauteur"], v["haut"] / 2.0, v["bas"] / 2.0
    rn = max(0.022, min(R * 0.16, ra * 0.55))      # col
    eb = min(0.012, h * 0.05)
    pts = [(R, eb), (R * 0.97, eb * 1.5), (R * 0.62, eb + (h - eb) * 0.045), (R * 0.30, h * 0.13),
           (rn * 1.25, h * 0.30), (rn, h * 0.52), (rn * 1.12, h * 0.76), (max(ra * 0.7, rn * 1.2), h * 0.93),
           (ra, h - eb)]
    galbe = rg.Curve.CreateInterpolatedCurve([rg.Point3d(r, 0, z) for r, z in pts], 3)
    segs = [rg.LineCurve(rg.Point3d(R, 0, 0), rg.Point3d(R, 0, eb)), galbe,
            rg.LineCurve(rg.Point3d(ra, 0, h - eb), rg.Point3d(ra, 0, h))]
    joint = rg.Curve.JoinCurves(segs, TOL)
    if joint is not None and len(joint) == 1:
        return [(_revolution(joint[0]), c[0])], (2 * ra, 2 * ra)
    return [(_revolution(s), c[0]) for s in segs], (2 * ra, 2 * ra)


def _m_croix(v, c, d, L):
    """Deux fers plats croisés dans le plan xz, accolés (l'un devant l'autre) ; L le long de x."""
    h, a, ep = v["hauteur"], v["haut"], v["bas"]
    L = max(L or 0.45, a * 3)
    w = a * math.hypot(L, h) / h                   # largeur de la coupe horizontale du fer
    w = min(w, L * 0.45)
    out = []
    for sens, y0 in ((1.0, -ep), (-1.0, 0.0)):
        x = lambda u: sens * u
        pts = [rg.Point3d(x(-L / 2.0), y0, 0), rg.Point3d(x(-L / 2.0 + w), y0, 0),
               rg.Point3d(x(L / 2.0), y0, h), rg.Point3d(x(L / 2.0 - w), y0, h)]
        out.append((_prisme(pts, rg.Vector3d(0, ep, 0)), c[0]))
    return out, (L, 2 * ep)


def _m_patin(v, c, d, L):
    """Cadre fermé en fer plat dans le plan xz : patin au sol, deux montants, traverse haute."""
    h, a, ep = v["hauteur"], v["haut"], v["bas"]
    L = max(L or 0.45, ep * 4)
    ep = min(ep, h / 3.0)
    g = None
    try:
        ext = rg.PolylineCurve([rg.Point3d(-L / 2, 0, 0), rg.Point3d(L / 2, 0, 0), rg.Point3d(L / 2, 0, h),
                                rg.Point3d(-L / 2, 0, h), rg.Point3d(-L / 2, 0, 0)])
        inte = rg.PolylineCurve([rg.Point3d(-L / 2 + ep, 0, ep), rg.Point3d(L / 2 - ep, 0, ep),
                                 rg.Point3d(L / 2 - ep, 0, h - ep), rg.Point3d(-L / 2 + ep, 0, h - ep),
                                 rg.Point3d(-L / 2 + ep, 0, ep)])
        plans = rg.Brep.CreatePlanarBreps([ext, inte], TOL)
        if plans is not None and len(plans) == 1:
            axe = rg.LineCurve(rg.Point3d(0, -a / 2.0, 0), rg.Point3d(0, a / 2.0, 0))
            plans[0].Translate(0, -a / 2.0, 0)
            b = plans[0].Faces[0].CreateExtrusion(axe, True)
            if b is not None and b.IsSolid:
                g = _solide(b)
    except Exception:
        g = None
    if g is not None:
        return [(g, c[0])], (L, a)
    y0, y1 = -a / 2.0, a / 2.0
    return [(_boite(-L / 2, L / 2, y0, y1, 0, ep), c[0]), (_boite(-L / 2, L / 2, y0, y1, h - ep, h), c[0]),
            (_boite(-L / 2, -L / 2 + ep, y0, y1, ep, h - ep), c[0]),
            (_boite(L / 2 - ep, L / 2, y0, y1, ep, h - ep), c[0])], (L, a)


_FABRIQUES = {"fuseau": _m_fuseau, "rond": _m_rond, "compas": _m_compas, "sabre": _m_sabre, "gaine": _m_gaine,
              "bloc": _m_bloc, "gradins": _m_gradins, "tourne": _m_tourne, "boule": _m_boule,
              "epingle": _m_epingle, "tulipe": _m_tulipe, "croix": _m_croix, "patin": _m_patin}


class Pied(object):
    """Un pied : geometrie [(Brep, couleur, "pied")], boite, hauteur, tete (lx, ly), debord, pieces, valeurs."""
    def __init__(self, modele, vals, geos, tete, direction):
        self.modele, self.valeurs = modele, vals
        self.geometrie = [(g, col, "pied") for g, col in geos if g is not None]
        self.pieces = len(self.geometrie)
        self.hauteur = vals["hauteur"]
        self.tete = tete
        bb = rg.BoundingBox.Empty
        for g, _c, _k in self.geometrie:
            bb.Union(g.GetBoundingBox(True))
        self.boite = bb
        self.debord = 0.0
        if bb.IsValid:
            ux, uy = math.cos(direction), math.sin(direction)
            self.debord = max(0.0, max(c.X * ux + c.Y * uy for c in bb.GetCorners()))
        self.solide = all(getattr(g, "IsSolid", True) for g, _c, _k in self.geometrie)


def pied(modele, hauteur=None, haut=None, bas=None, inclinaison=None, direction=0.0, longueur=None, **autres):
    """Géométrie d'un pied du modèle, en mètres : sol à z = 0, axe de tête en (0, 0), tête à z = hauteur.
    direction (radians) : sens dans lequel l'inclinaison écarte le bas du pied. longueur : genre lineaire."""
    if CATALOGUE[modele]["genre"] == "contour":
        raise ValueError("La plinthe suit un contour : passer par pietement().")
    v = valeurs(modele, hauteur=hauteur, haut=haut, bas=bas, inclinaison=inclinaison, **autres)
    v.setdefault("inclinaison", 0.0)
    geos, tete = _FABRIQUES[modele](v, CATALOGUE[modele]["couleurs"], float(direction or 0.0), longueur)
    return Pied(modele, v, geos, tete, float(direction or 0.0))


# ----------------------------------------------------------------------------
# Contour
# ----------------------------------------------------------------------------
def contour(c):
    """Contour accepté par repartir et pietement -> _Contour. c : liste de points (x, y[, z]) en mètres,
    Rhino.Geometry.Curve fermée et plane en mètres, ou dictionnaire {"pts", "forme", "z"}."""
    if isinstance(c, rg.Curve):
        return _Contour(**decrire(c, 1.0))
    return PL.contour(c)


def decrire(crv, k=1.0):
    """Courbe Rhino fermée (unités du document, k = unités par mètre) -> {"pts", "forme", "z"} en mètres."""
    forme = "polygone"
    ok, pl = crv.TryGetPolyline()
    if ok:
        pts = [(p.X / k, p.Y / k) for p in pl]
        z = pl[0].Z / k
    else:
        forme = "libre"
        try:
            if crv.TryGetCircle(TOL * k)[0] or crv.TryGetEllipse(TOL * k)[0]:
                forme = "ronde"
        except Exception:
            pass
        pc = crv.ToPolyline(0.0005 * k, math.radians(4.0), 0.0, 0.0)
        pl = pc.ToPolyline()
        pts = [(p.X / k, p.Y / k) for p in pl]
        z = pl[0].Z / k
    return {"pts": [[round(x, 6), round(y, 6)] for x, y in pts], "forme": forme, "z": round(z, 6)}


# ----------------------------------------------------------------------------
# Répartition (calcul dans pieds_plan.py)
# ----------------------------------------------------------------------------
def repartir(c, modele="fuseau", retrait=None, portee=None, intermediaires="auto", nombre=None):
    """Positions des pieds sous le contour : liste de poses
    {"p": (x, y), "direction": rad (vers l'extérieur), "angle": rad (rotation du pied), "role", "longueur"}.
    intermediaires : "auto" (selon la portée), "aucun" ou "nombre" (nombre par grand côté)."""
    return PL.repartir(contour(c), modele, retrait, portee, intermediaires, nombre)


# ----------------------------------------------------------------------------
# Piètement
# ----------------------------------------------------------------------------
def _cle(modele, vals, local, longueur):
    geo = sorted((n, vals[n]) for n in GEOMETRIQUES if n in vals)
    txt = json.dumps([modele, geo, round(local, 4), round(longueur, 4) if longueur else 0, VERSION, gdl_quads.VERSION])
    return hashlib.md5(txt.encode("utf-8")).hexdigest()[:10]


METAUX = {PL.CHROME: (0.95, 0.15), PL.LAITON: (0.95, 0.28), PL.ACIER: (0.60, 0.45)}      # métal, rugosité
RUGOSITES = {PL.LAQUE: 0.22, PL.BLANC: 0.25, PL.MARBRE: 0.20, PL.PIERRE: 0.45}           # le reste : bois, 0.50
INSTANCE = (200, 200, 200)                 # couleur donnée aux blocs imbriqués : ils ont leurs propres matières


def habiller(doc, attributs, rgb):
    """Matière de rendu d'une pièce, de la couleur de l'objet : sans elle, Rhino rend tout en blanc. Un matériau par
    couleur dans le document, repris s'il y est déjà."""
    import Rhino
    import Rhino.DocObjects as rdo
    c = tuple(int(q) for q in rgb)
    if c == INSTANCE:
        return attributs
    if gdl_teintes.inscrite(c):
        return gdl_matieres.habiller(doc, attributs, c)
    nom = u"Curiosity - Meuble %d %d %d" % c
    i = next((m.Index for m in doc.Materials if not m.IsDeleted and m.Name == nom), -1)
    if i < 0:
        from System.Drawing import Color
        metal, rugosite = METAUX.get(c, (0.0, RUGOSITES.get(c, 0.50)))
        m = rdo.Material()
        m.Name = nom
        m.DiffuseColor = Color.FromArgb(*c)
        m.ToPhysicallyBased()
        m.PhysicallyBased.BaseColor = Rhino.Display.Color4f(c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, 1.0)
        m.PhysicallyBased.Metallic = metal
        m.PhysicallyBased.Roughness = rugosite
        i = doc.Materials.Add(m)
    if i >= 0:
        attributs.MaterialIndex = i
        attributs.MaterialSource = rdo.ObjectMaterialSource.MaterialFromObject
    return attributs


def definition(doc, modele, vals, local=0.0, longueur=None):
    """Bloc d'un pied (une définition par modèle et jeu de réglages), ou None."""
    from System.Drawing import Color
    import Rhino.DocObjects as rdo
    nom = "Curiosity Pied %s %s" % (modele, _cle(modele, vals, local, longueur))
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None:
        return d
    k = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
    p = pied(modele, direction=local, longueur=longueur, **dict((n, vals[n]) for n in GEOMETRIQUES if n in vals))
    ech = rg.Transform.Scale(rg.Point3d.Origin, k)
    geoms, attrs = [], []
    for g, rgb, _kind in p.geometrie:
        g = g.Duplicate()
        g.Transform(ech)
        a = rdo.ObjectAttributes()
        a.ObjectColor = Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))
        a.ColorSource = rdo.ObjectColorSource.ColorFromObject
        habiller(doc, a, rgb)
        geoms.append(g)
        attrs.append(a)
    if not geoms:
        return None
    gdl_maillage_leger.finir(doc, geoms, attrs)
    idx = doc.InstanceDefinitions.Add(nom, "Pied %s" % CATALOGUE[modele]["nom"], rg.Point3d.Origin, geoms, attrs)
    return doc.InstanceDefinitions[idx] if idx >= 0 else None


BLOC = "bloc"                              # modèle « Bloc massif » : celui dont un bloc du dessin peut prendre la place


class _PiedBloc(object):
    """Un bloc du dessin mis à la hauteur d'un pied, son axe au milieu de sa section : boite, debord et transformation xf (mètres)."""
    def __init__(self, d, xf, boite):
        self.definition, self.xf, self.boite = d, xf, boite
        self.debord = max(-boite.Min.X, boite.Max.X, -boite.Min.Y, boite.Max.Y)


def pied_bloc(doc, source, hauteur):
    """Le bloc « bloc:Nom » à la hauteur voulue, ou None s'il manque. Une pièce du tour est refaite à cette hauteur (dés et bagues gardent
    leur forme) ; un bloc dessiné est étiré en hauteur, sa section gardée."""
    import gdl_bloc_source
    import gdl_repartition as R
    import gdl_tour_bloc
    d = gdl_bloc_source.definition(doc, source)
    if d is None:
        return None
    k = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
    d = gdl_tour_bloc.a_hauteur(doc, d, hauteur) or d
    bb = R.boite(d, k)
    if not bb.IsValid or bb.Diagonal.Z < 1e-6:
        return None
    xf = rg.Transform.Multiply(rg.Transform.Scale(rg.Plane.WorldXY, 1.0, 1.0, hauteur / bb.Diagonal.Z),
                               rg.Transform.Translation(-bb.Center.X, -bb.Center.Y, -bb.Min.Z))
    bb.Transform(xf)
    return _PiedBloc(d, xf, bb)


def _boite_tournee(d, xf):
    """Boîte d'une définition vue à travers xf, blocs imbriqués compris."""
    bb = rg.BoundingBox.Empty
    for o in d.GetObjects() or []:
        if hasattr(o, "InstanceDefinition"):
            bb.Union(_boite_tournee(o.InstanceDefinition, rg.Transform.Multiply(xf, o.InstanceXform)))
        else:
            bb.Union(o.Geometry.GetBoundingBox(xf))
    return bb


def section_bloc(source, doc=None):
    """(largeur, profondeur, ronde) en mètres de la section d'un bloc pris comme pied, ou None. Ronde : aussi large que profonde, et pas plus vue de biais."""
    try:
        import gdl_bloc_source
        import scriptcontext as sc
        doc = doc or sc.doc
        d = gdl_bloc_source.definition(doc, source)
        if d is None:
            return None
        k = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
        a = _boite_tournee(d, rg.Transform.Identity).Diagonal
        b = _boite_tournee(d, rg.Transform.Rotation(math.pi / 4.0, rg.Vector3d.ZAxis, rg.Point3d.Origin)).Diagonal
    except Exception:
        return None
    if a.X < 1e-6 or a.Y < 1e-6:
        return None
    return a.X / k, a.Y / k, max(a.X, a.Y) < 1.1 * min(a.X, a.Y) and max(b.X, b.Y) < 1.12 * max(a.X, a.Y)


def emplacements(c, modele, v, vals, doc=None):
    """(poses, section) des pieds : ceux d'un bloc du dessin à leur vraie section, et jamais l'un dans l'autre. v : réglages complets,
    vals : ceux de la fenêtre. section : (largeur, profondeur, ronde), None si le modèle a la sienne."""
    c, info = contour(c), CATALOGUE[modele]
    sec = section_bloc(vals[SOURCE], doc) if modele == BLOC and vals.get(SOURCE) else None
    haut = max(sec[:2]) if sec else v.get("haut", 0.0)
    # section carrée : le retrait est compté jusqu'à la face du pied (retrait nul = à fleur du contour)
    r_axe = v.get("retrait", 0.0) + (haut / 2.0 if info.get("aligne") else 0.0)
    poses = repartir(c, modele, min(r_axe, REGLAGES["retrait"][3]), v.get("portee"), choix(modele, vals, ancien=True)["intermediaires"],
                     v.get("nombre"))
    return (PL.reunir(c, poses, haut) if modele == BLOC and len(poses) > 1 else poses), sec


class Pietement(object):
    """geometrie, poses, boite, hauteur, pieces (nombre de pieds), cadre (nombre de traverses), messages."""
    def __init__(self):
        self.geometrie, self.poses, self.messages = [], [], []
        self.boite = rg.BoundingBox.Empty
        self.hauteur, self.pieces, self.cadre = 0.0, 0, 0


def _anneau(dehors, dedans, z, h):
    """Solide entre deux contours fermés (Point3d à la cote z), de hauteur h : ceinture d'un contour rond."""
    try:
        a = rg.PolylineCurve(list(dehors) + [dehors[0]])
        b = rg.PolylineCurve(list(dedans) + [dedans[0]])
        bas = rg.Brep.CreatePlanarBreps([a, b], TOL)
        if bas is None or len(bas) != 1:
            return None
        haut = bas[0].DuplicateBrep()
        haut.Translate(0, 0, h)
        vec = rg.Vector3d(0, 0, h)
        return _joindre([bas[0], haut, rg.Surface.CreateExtrusion(a, vec).ToBrep(),
                         rg.Surface.CreateExtrusion(b, vec).ToBrep()])
    except Exception:
        return None


def _cadre(c, modele, v, poses, traverse, couleur, z_haut, out):
    """Ajoute la ceinture (et les traverses centrales) au piètement out ; dessus à la cote z_haut."""
    cad = ceinture(c, modele, v, poses, traverse)
    out.messages.extend(cad["messages"])
    h = cad["hauteur"]
    for piece in cad["pieces"]:
        pts = [rg.Point3d(x, y, z_haut - h) for x, y in piece["pts"]]
        if piece.get("trou"):
            g = _anneau(pts, [rg.Point3d(x, y, z_haut - h) for x, y in piece["trou"]], z_haut - h, h)
        else:
            g = _prisme(pts, rg.Vector3d(0, 0, h))
        if g is None:
            continue
        out.geometrie.append((g, couleur, "cadre"))
        out.boite.Union(g.GetBoundingBox(True))
        out.cadre += 1


def _plinthe(c, vals, couleur, z):
    pts = c.decale(vals.get("retrait", 0.0))
    if _Contour._aire(pts) <= 1e-6:
        return None
    g = _prisme([rg.Point3d(x, y, z) for x, y in pts], rg.Vector3d(0, 0, vals["hauteur"]))
    return g


def pietement(c, modele="fuseau", vals=None, doc=None, z=None, loi=None):
    """Jeu de pieds sous le contour. vals : réglages (les absents prennent le défaut du modèle), et les
    options cadre ("aucun" | "ceinture"), intermediaires ("auto" | "aucun" | "nombre") et traverse
    ("auto" | "aucune" | "une") ; sans elles : pas de cadre, pieds intermédiaires selon la portée.
    doc : document Rhino, pour poser des instances de bloc (sinon solides copiés). z : cote du sol
    (défaut : celle du contour). loi : modulation f(role, i, j, u, v, vals, p), rôle « pied »."""
    c = contour(c)
    info = CATALOGUE[modele]
    surch = dict((n, x) for n, x in (vals or {}).items() if n in REGLAGES)
    if modele == "tulipe" and "bas" not in surch and c.n >= 3:   # socle proportionné au plateau
        _ctr, _ex, _ey, Lx, Ly = c.boite_orientee()
        surch["bas"] = max(0.25, 0.55 * min(Lx, Ly))
    v = valeurs(modele, **surch)
    source = (vals or {}).get("source") if modele == BLOC and doc is not None else None      # un bloc du dessin sert de pied
    exacte = (vals or {}).get("hauteur_exacte")      # pieds raccourcis de l'épaisseur d'un plateau : pas d'arrondi au pas
    if exacte:
        v["hauteur"] = max(0.01, min(REGLAGES["hauteur"][3], float(exacte)))
    z = c.z if z is None else float(z)
    out = Pietement()
    out.hauteur = v["hauteur"]
    if c.n < 3 or c.aire() < 1e-6:
        out.messages.append("Contour vide ou ouvert : aucun pied posé.")
        return out
    _ctr, _ex, _ey, Lx, Ly = c.boite_orientee()
    du_dessin = None
    if source:
        du_dessin = pied_bloc(doc, source, v["hauteur"])
        if du_dessin is None:
            out.messages.append(u"Le bloc « %s » est vide ou n'existe plus : pieds « %s » à la place." % (source.partition(":")[2], info["nom"]))
        else:
            d_ = du_dessin.boite.Diagonal
            v["haut"] = v["bas"] = max(d_.X, d_.Y)
    if info["genre"] != "central" and 2 * v.get("retrait", 0.0) >= min(Lx, Ly):
        out.messages.append("Retrait trop grand pour ce contour (%.0f mm de large) : ramené à zéro."
                            % (min(Lx, Ly) * 1000))
        v["retrait"] = 0.0
    # section carrée : le retrait est compté jusqu'à la face du pied (retrait nul = à fleur du contour)
    r_axe = v.get("retrait", 0.0) + (v.get("haut", 0.0) / 2.0 if info.get("aligne") else 0.0)
    ch = choix(modele, vals, ancien=True)
    tous = repartir(c, modele, min(r_axe, REGLAGES["retrait"][3]), v.get("portee"), ch["intermediaires"], v.get("nombre"))
    out.poses = PL.reunir(c, tous, v["haut"]) if modele == BLOC and len(tous) > 1 else tous
    if info["genre"] == "contour":
        g = _plinthe(c, v, info["couleurs"][0], z)
        if g is None:
            out.messages.append("Plinthe : contour trop petit pour ce retrait.")
            return out
        out.geometrie.append((g, info["couleurs"][0], "pied"))
        out.boite = g.GetBoundingBox(True)
        out.pieces = 1
        return out
    k = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem) if doc is not None else 1.0
    cache = {}
    deborde = 0.0
    for i, pose in enumerate(out.poses):
        vp = dict(v)
        rot = 0.0
        if loi is not None:
            base = {"inclinaison": v.get("inclinaison", 0.0), "haut": v.get("haut", 0.0), "bas": v.get("bas", 0.0),
                    "rotation": 0.0}
            mod = loi("pied", i, 0, pose.get("u", 0.0), 0.0, base, (pose["p"][0], pose["p"][1], z))
            for n in ("inclinaison", "haut", "bas"):
                if n in v and n in mod:
                    vp[n] = borner(n, mod[n])
            try:
                rot = math.radians(float(mod.get("rotation", 0.0)))
            except (TypeError, ValueError):
                rot = 0.0
        cle = _cle(modele, vp, pose["local"], pose.get("longueur"))
        if du_dessin is not None:
            cache[cle] = (du_dessin, du_dessin.definition)
        if cle not in cache:
            p = pied(modele, direction=pose["local"], longueur=pose.get("longueur"),
                     **dict((n, vp[n]) for n in GEOMETRIQUES if n in vp))
            d = definition(doc, modele, vp, pose["local"], pose.get("longueur")) if doc is not None else None
            cache[cle] = (p, d)
        p, d = cache[cle]
        xf = rg.Transform.Multiply(rg.Transform.Translation(pose["p"][0], pose["p"][1], z),
                                   rg.Transform.Rotation(pose["angle"] + rot, rg.Vector3d.ZAxis, rg.Point3d.Origin))
        if d is not None:
            x = rg.Transform.Multiply(xf, rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k))
            if du_dessin is not None:
                x = rg.Transform.Multiply(rg.Transform.Multiply(xf, p.xf), rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k))
            out.geometrie.append((rg.InstanceReferenceGeometry(d.Id, x), (200, 200, 200), "bloc"))
        else:
            for g, col, kind in p.geometrie:
                g = g.Duplicate()
                g.Transform(xf)
                out.geometrie.append((g, col, kind))
        bb = rg.BoundingBox(p.boite.Min, p.boite.Max)
        bb.Transform(xf)
        out.boite.Union(bb)
        out.pieces += 1
        if info["genre"] == "ponctuel":
            deborde = max(deborde, p.debord - r_axe)
    if deborde > 0.002:
        out.messages.append("Le bas des pieds dépasse le contour de %.0f mm : augmenter le retrait ou réduire "
                            "l'inclinaison." % (deborde * 1000))
    if ch["cadre"] == "ceinture":
        _cadre(c, modele, v, tous, ch["traverse"], info["couleurs"][0], z + v["hauteur"], out)
    return out


# ----------------------------------------------------------------------------
# Réglages dans une fenêtre d'options (onglet « Pieds » d'un autre générateur, ou la commande Pieds)
# ----------------------------------------------------------------------------
SOURCE = "source"       # réglage « pied_source » : "bloc:Nom", à la place du modèle


def parametres(prefixe="pied_", modele="fuseau"):
    """Liste de gdl_core.P : modèle, cadre, pieds intermédiaires, puis réglages, aux défauts du modèle donné."""
    from gdl_core import P, avance
    d = CATALOGUE[modele]["defauts"]
    ch = CATALOGUE[modele]["choix"]
    ps = [P(prefixe + "modele", "Modèle", "choice", modele, options=modeles())]
    for n in ("cadre", "intermediaires"):
        ps.append(P(prefixe + n, CHOIX[n][0], "choice", ch[n], options=CHOIX[n][1]))
    import gdl_fenetre as F
    ps.append(F.choix_bloc(prefixe + SOURCE, u"Pied d'après un bloc du dessin", [], None, u"Aucun (le modèle choisi)", ""))
    for n in ORDRE_REGLAGES:
        lab, genre, lo, hi, _pas = REGLAGES[n]
        defaut = d.get(n, {"inclinaison": 0.0, "sabot": 0.0, "bagues": 3, "retrait": 0.04, "portee": 1.2,
                           "haut": 0.04, "bas": 0.03, "hauteur": 0.15, "cadre_hauteur": 0.06,
                           "cadre_epaisseur": 0.025, "cadre_retrait": 0.04, "nombre": 1}[n])
        p = P(prefixe + n, lab, {"angle": "real"}.get(genre, genre), defaut, lo, hi)
        if n in ("sabot", "bagues", "portee") or n.startswith("cadre_") or n == "nombre":
            avance(p)
        if n == "plateau_matiere":
            gdl_teintes.marquer(p, PL.MATIERES, ("libre", prefixe + "plateau_teinte"))
        ps.append(p)
    ps.append(avance(P(prefixe + "traverse", CHOIX["traverse"][0], "choice", ch["traverse"],
                       options=CHOIX["traverse"][1])))
    return ps


def contraindre(values, changed="", prefixe="pied_"):
    """À appeler dans constrain : au changement de modèle, les réglages reprennent ses défauts (cadre
    compris) ; quand le retrait, la section des pieds ou l'épaisseur de la ceinture change, la ceinture
    revient dans l'axe des pieds."""
    m = values.get(prefixe + "modele")
    if m not in CATALOGUE:
        return values
    if changed == prefixe + SOURCE and values.get(changed) and m != BLOC:       # un bloc prend la place du modèle « Bloc massif »
        garde = dict((prefixe + n, values.get(prefixe + n)) for n in (SOURCE, "hauteur"))
        values = contraindre(dict(values, **{prefixe + "modele": BLOC}), prefixe + "modele", prefixe)
        return dict(values, **garde)
    if changed == prefixe + "modele":
        values = dict(values)
        for n, x in CATALOGUE[m]["defauts"].items():
            values[prefixe + n] = x
        for n, x in CATALOGUE[m]["choix"].items():
            values[prefixe + n] = x
        if values.get(prefixe + SOURCE):
            values[prefixe + SOURCE] = ""          # un modèle choisi remplace le bloc
    elif changed in (prefixe + "retrait", prefixe + "haut", prefixe + "cadre_epaisseur") and m in CADRES:
        values = dict(values)
        values[prefixe + "cadre_retrait"] = cadre_dans_l_axe(m, lire(values, prefixe)[1])
    return values


def lire(values, prefixe="pied_"):
    """(modèle, réglages) depuis les valeurs d'une fenêtre d'options ; les réglages portent aussi les
    options cadre, intermediaires et traverse quand elles y sont."""
    m = values.get(prefixe + "modele") or "fuseau"
    if m not in CATALOGUE:
        m = "fuseau"
    v = dict((n, values[prefixe + n]) for n in REGLAGES
             if n in CATALOGUE[m]["defauts"] and values.get(prefixe + n) is not None)
    for n in ORDRE_CHOIX:
        if values.get(prefixe + n) is not None:
            v[n] = values[prefixe + n]
    if m == BLOC and (values.get(prefixe + SOURCE) or "")[:5].lower() == "bloc:":
        v[SOURCE] = values[prefixe + SOURCE]
    return m, v


# ----------------------------------------------------------------------------
# Commande « Pieds » du sélecteur
# ----------------------------------------------------------------------------
_dernier_message = [""]
ETAT = "pied_etat"   # valeur cachée : 4 = posé avec les réglages du plateau, 3 = avec ceux du cadre seulement (absente : plus ancien)
ETAT_ACTUEL = 4


def parametres_plateau(prefixe="pied_"):
    """Liste de gdl_core.P des réglages du plateau (pieds_plan.PLATEAU)."""
    from gdl_core import P, avance
    ps = []
    for n in PL.ORDRE_PLATEAU:
        d = PL.PLATEAU[n]
        p = P(prefixe + n, d[0], d[1], d[2], d[3], d[4], d[5] if len(d) > 5 else None)
        if n in ("plateau_biseau_angle", "plateau_angles"):
            avance(p)
        if n == "plateau_matiere":
            gdl_teintes.marquer(p, PL.MATIERES, ("libre", prefixe + "plateau_teinte"))
        ps.append(p)
    return ps


def lire_plateau(values, prefixe="pied_"):
    """Réglages du plateau (sans préfixe) d'une fenêtre d'options, ou None : pas de plateau (réglé sur « Aucun », ou
    objet posé avant la 0.5.3, qui n'a pas ce réglage)."""
    if values.get(prefixe + "plateau") != "plateau":
        return None
    return PL.valeurs_plateau(dict((n, values.get(prefixe + n)) for n in PL.ORDRE_PLATEAU))


def maillage_plateau(pl):
    """Le plateau de pieds_plan.plateau en maillage Rhino : quadrilatères, arêtes vives marquées."""
    S, F = pl["sommets"], pl["faces"]
    ng = pl.get("ngones") or []
    nf = ng[0][0] if ng else len(F)                       # faces du chant ; celles du dessus et du dessous suivent
    ns = min([min(f) for f in F[nf:]] or [len(S)])        # leurs sommets sont à elles, après ceux du chant

    def maille(sommets, faces, d):
        r = rg.Mesh()
        for x, y, z in sommets:
            r.Vertices.Add(x, y, z)
        for f in faces:
            r.Faces.AddFace(*[q - d for q in f])
        return r
    m = maille(S[:ns], F[:nf], 0)
    m.Normals.ComputeNormals()
    m.Unweld(math.radians(25.0), True)      # un quart de rond est en pans de 15 degrés : il reste lisse
    if ng:
        m.Append(maille(S[ns:], F[nf:], ns))      # à part : Unweld sépare aussi les faces du dessus quand le chant est arrondi
    m.Normals.ComputeNormals()
    m.Compact()
    for f0, n in ng:      # dessus et dessous d'un seul tenant : Rhino n'y dessine pas de ligne
        if n > 1:
            _ngone(m, list(range(f0, f0 + n)))
    return m


def _ngone(m, faces):
    """Réunit ces faces, planes et d'un seul tenant, en un polygone. Son contour : les arêtes qui ne servent qu'une fois
    (Mesh.Ngons.GetNgonBoundary y renonce quand le chant est arrondi). Sans effet si Rhino le refuse."""
    try:
        import System
        aretes = set()
        for f in faces:
            q = m.Faces[f]
            s = [q.A, q.B, q.C, q.D] if q.IsQuad else [q.A, q.B, q.C]
            for a, b in zip(s, s[1:] + s[:1]):
                if (b, a) in aretes:
                    aretes.remove((b, a))
                else:
                    aretes.add((a, b))
        suite = dict(aretes)
        bord = [min(suite)]
        while suite[bord[-1]] != bord[0] and len(bord) <= len(suite):
            bord.append(suite[bord[-1]])
        if len(bord) == len(suite) == len(aretes):
            m.Ngons.AddNgon(rg.MeshNgon.Create(System.Array[System.Int32](bord), System.Array[System.Int32](faces)))
    except Exception as ex:
        print("Plateau : faces non réunies (%s)" % ex)


# ----------------------------------------------------------------------------
# Assises autour du plateau (calcul : assises_plan.py ; pose : celle des dispositions de mobilier)
# ----------------------------------------------------------------------------
ASSISE = "pied_assise"
GEN_ = "gdl:gen:"                 # un meuble de Curiosity, comme dans gdl_dispositions (gdl_repartition.GDL + GEN)
FAMILLES_SIEGES = ("Chaises", "Fauteuils", "Tabourets")
BANCS = ("Banc de lit",)
HAUTEUR_TABLE, TABLE_BASSE = 0.74, 0.30   # hauteur donnée à la table quand on choisit un siège et qu'elle est plus basse
NB_COTES = 8                      # réglages « côté n » proposés (assises_plan.MAX_COTES)
NOM_OBJET = u"Table"              # phrases de gdl_bloc_source
MASCULIN = False
PIED = "pied_" + SOURCE
LIBELLES_ROLES = {ASSISE: u"siège", PIED: u"pied"}


def sieges():
    """[(source sans « gdl: », nom)] des sièges du mobilier de Curiosity : chaises, fauteuils, tabourets, bancs."""
    out = []
    try:
        import gdl_mobilier
        import gdl_mobilier_pieces
        for famille in FAMILLES_SIEGES:
            for module in (gdl_mobilier, gdl_mobilier_pieces):
                for cle in sorted(module.PIECES):
                    if module.PIECES[cle].get("famille") == famille:
                        out.append(("gen:" + module.PIECES[cle]["nom"], module.PIECES[cle]["nom"]))
        noms = set(p["nom"] for module in (gdl_mobilier, gdl_mobilier_pieces) for p in module.PIECES.values())
        out += [("gen:" + n, n) for n in BANCS if n in noms]
    except Exception as ex:
        print("Pieds : mobilier de Curiosity indisponible (%s)" % ex)
    return out


def _vignette_siege(nom):
    import gdl_dispositions
    return gdl_dispositions._vignette(nom)


_TAILLES = {}


def _taille_reelle(nom):
    """(largeur, profondeur) de la géométrie d'un meuble de Curiosity, en mètres ; None si on ne sait pas la dessiner ici."""
    if nom not in _TAILLES:
        try:
            boites = [g.GetBoundingBox(True) for g, _c, _k in _vignette_siege(nom)]
            _TAILLES[nom] = (max(b.Max.X for b in boites) - min(b.Min.X for b in boites),
                             max(b.Max.Y for b in boites) - min(b.Min.Y for b in boites)) if boites else None
        except Exception:
            return None
    return _TAILLES[nom]


def taille_siege(source, doc=None):
    """(largeur, profondeur) en mètres du siège tel qu'il sera posé ; celles d'une chaise courante à défaut."""
    import assises_plan as AP
    defaut = (AP.DEFAUTS["largeur"], AP.DEFAUTS["profondeur"])
    s = source or ""
    try:
        if s.startswith(GEN_):
            reelle = _taille_reelle(s[len("gdl:"):])     # la taille annoncée d'un meuble est nominale
            if reelle and min(reelle) > 0.05:
                return reelle
            import gdl_mobilier_pieces
            t = gdl_mobilier_pieces.a_la_place(s[len(GEN_):], {})
            return (t[2][0], t[2][1]) if t else defaut
        if s[:5].lower() == "bloc:":
            import scriptcontext as sc
            import gdl_core as core
            import gdl_repartition as R
            doc = doc or sc.doc
            d = R.definition(doc, s)
            bb = R.boite(d, core.unit_factor(doc)) if d is not None else None
            if bb is not None and bb.IsValid and bb.Diagonal.X > 1e-6 and bb.Diagonal.Y > 1e-6:
                return (bb.Diagonal.X, bb.Diagonal.Y)
    except Exception:
        pass
    return defaut


def place_confortable(source, doc=None):
    """Largeur d'une place pour ce siège : la sienne et 14 cm de coude à coude, par pas de 5 cm, 60 cm au moins."""
    return min(1.50, max(0.60, math.ceil((taille_siege(source, doc)[0] + 0.14) / 0.05 - 1e-6) * 0.05))


def parametres_assises(prefixe="pied_"):
    from gdl_core import P, avance
    import gdl_fenetre as F
    ps = [F.choix_bloc(prefixe + "assise", u"Siège", sieges(), _vignette_siege, u"Aucun", ""),
          P(prefixe + "assise_mode", u"Nombre de sièges", "choice", "auto",
            options=[("auto", u"Automatique (d'après la largeur d'une place)"), ("main", u"Réglé à la main")]),
          P(prefixe + "assise_place", u"Largeur d'une place", "length", 0.60, 0.35, 1.50),
          P(prefixe + "assise_bouts", u"Des sièges en bout de table", "bool", 1),
          P(prefixe + "assise_nombre", u"Nombre de sièges autour du plateau (0 : automatique)", "int", 0, 0, 60)]
    for i in range(NB_COTES):
        ps.append(P(prefixe + "assise_cote%d" % (i + 1), u"Sièges du côté %d (-1 : automatique, 0 : aucun)" % (i + 1), "int", -1, -1, 30))
    ps += [P(prefixe + "assise_recul", u"Recul du siège depuis le bord du plateau (négatif : glissé dessous)", "length", -0.10, -0.60, 1.00),
           P(prefixe + "assise_alterne", u"Un siège sur deux tiré", "bool", 0),
           avance(P(prefixe + "assise_tirage", u"Recul d'un siège tiré", "length", 0.30, 0.05, 1.00)),
           avance(P(prefixe + "assise_depart", u"Position du premier siège autour du plateau (degrés)", "real", 0.0, -360.0, 360.0))]
    return ps


def plan_assises(values, doc=None, prefixe="pied_"):
    """Les sièges autour de la table, tels qu'ils seront posés : None sans siège choisi, sinon
    {"places", "par_cote", "mode", "messages", "bord", "pieds", "largeur", "profondeur", "source"} (assises_plan.places)."""
    import assises_plan as AP
    src = values.get(prefixe + "assise") or ""
    if not src or src.startswith("selection:") or not values.get("contour"):
        return None
    modele, vals = lire(values, prefixe)
    v = valeurs(modele, **dict((n, x) for n, x in vals.items() if n in REGLAGES))
    c = contour(values["contour"])
    pv = lire_plateau(values, prefixe)
    bord = {"pts": PL.contour_plateau(c, pv["plateau_debord"], 0.0)[0] if pv else list(c.pts), "forme": c.forme}
    info = CATALOGUE[modele]
    pieds, poses, sec = [], [], None
    if info["genre"] in ("ponctuel", "central"):
        poses, sec = emplacements(c, modele, v, vals, doc)
        rayon = (max(sec[:2]) if sec else max(v.get("haut", 0.04), v.get("bas", 0.03))) / 2.0
        pieds = [(q["p"][0], q["p"][1], rayon) for q in poses]
    w, d = taille_siege(src, doc)
    lu = lambda n, defaut: values.get(prefixe + "assise_" + n) if values.get(prefixe + "assise_" + n) is not None else defaut
    r = {"mode": lu("mode", "auto"), "place": lu("place", 0.60), "bouts": bool(lu("bouts", 1)), "nombre": lu("nombre", 0),
         "cotes": [lu("cote%d" % (i + 1), -1) for i in range(NB_COTES)], "recul": lu("recul", -0.10),
         "alterne": bool(lu("alterne", 0)), "tirage": lu("tirage", 0.30), "depart": lu("depart", 0.0),
         "largeur": w, "profondeur": d}
    out = AP.places(bord, r, pieds)
    out.update({"bord": bord["pts"], "pieds": pieds, "poses": poses, "section": sec, "largeur": w, "profondeur": d, "source": src})
    return out


def blocs_sources(values):
    """{rôle: "bloc:Nom"} du siège et du pied quand ce sont des blocs du dessin (gdl_bloc_source)."""
    out = dict((r, values.get(r)) for r in (ASSISE, PIED) if (values.get(r) or "")[:5].lower() == "bloc:")
    if values.get("pied_modele") != BLOC:
        out.pop(PIED, None)
    return out


def refaire_blocs(doc, obj):
    """Table refaite depuis le bloc actuel de ses sièges, à sa place, réglages gardés. Rend (identifiant, "") ou (None, raison)."""
    import gdl_core as core
    import gdl_bloc_source
    return gdl_bloc_source.reposer(doc, obj, spec(), json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))


def _poser_assises(values, doc, z, messages):
    """[(géométrie, couleur, "assise")] des sièges, posés au sol (cote z) par la mécanique des dispositions de mobilier."""
    plan = plan_assises(values, doc)
    if plan is None:
        return []
    messages.extend(plan["messages"])
    import gdl_dispositions as D
    pz = D._Pose(doc, {"chaise": plan["source"]}, ("chaise",))
    for i, pl in enumerate(plan["places"]):
        pz.poser("chaise", rg.Point3d(pl["p"][0], pl["p"][1], z), rg.Vector3d(pl["avant"][0], pl["avant"][1], 0.0), recul=True, i=i)
    if plan["places"] and not pz.out:
        messages.append(u"Siège introuvable : aucun n'est posé.")
    return [(g, col, "assise") for g, col, _kind in pz.out]


def build(values):
    import scriptcontext as sc
    modele, vals = lire(values)
    loi = None
    try:
        import gdl_modulation as M
        M.remettre_bornes()
        loi = M.loi(values)
    except Exception:
        loi = None
    # la courbe est le dessous du meuble (z = 0 de l'objet) : les pieds descendent sous elle
    # avec un plateau, la courbe est son dessus et la hauteur réglée va du sol à ce dessus : les pieds sont plus courts
    h = valeurs(modele, **vals)["hauteur"]
    pv = lire_plateau(values)
    e = PL.epaisseur_utile(h, pv["plateau_epaisseur"]) if pv else 0.0
    messages, plateau = [], None
    if pv and e >= PL.PLATEAU["plateau_epaisseur"][3] - 1e-9:
        if e < pv["plateau_epaisseur"] - 1e-9:
            messages.append("Plateau ramené à %.0f mm d'épaisseur : il reste %.0f mm de pied." % (e * 1000, PL.PIED_MINI * 1000))
        pl = PL.plateau(values.get("contour") or {}, dict(pv, plateau_epaisseur=e), 0.0, gdl_quads.reunir_faces)
        messages.extend(pl["messages"])
        if pl["faces"]:
            plateau = (maillage_plateau(pl), PL.couleur_plateau(pv), "plateau")
            vals = dict(vals, hauteur_exacte=h - e)
    elif pv:
        messages.append("Pieds trop courts pour un plateau : il n'est pas posé.")
    pt = pietement(values.get("contour") or {}, modele, vals, doc=sc.doc, z=-h, loi=loi)
    try:
        assises = _poser_assises(values, sc.doc, -h, messages)
    except Exception as ex:
        assises = []
        messages.append(u"Sièges non posés (%s)." % ex)
    msg = "\n".join(list(pt.messages) + messages)
    if msg and msg != _dernier_message[0]:
        print("Pieds : " + msg)
    _dernier_message[0] = msg
    return pt.geometrie + ([plateau] if plateau else []) + assises


def changer_type(avant, apres):
    """« Changer de type… » : réglages du nouveau modèle, remis d'accord. La ceinture reste dans l'axe des pieds si
    elle y était ; un objet posé avant le cadre prend celui du nouveau modèle, comme au changement de modèle."""
    apres = dict(apres)
    m, v = lire(apres)
    if avant.get(ETAT) is None:
        d = CATALOGUE[m]
        for n in ORDRE_CADRE:
            if n in d["defauts"]:
                apres["pied_" + n] = d["defauts"][n]
        for n in ORDRE_CHOIX:
            apres["pied_" + n] = d["choix"][n]
        dans_l_axe = True
    else:
        m0, v0 = lire(avant)
        dans_l_axe = m0 not in CADRES or abs(v0.get("cadre_retrait", 0.0) - cadre_dans_l_axe(m0, v0)) < 6e-4
    if dans_l_axe and m in CADRES:
        apres["pied_cadre_retrait"] = cadre_dans_l_axe(m, lire(apres)[1])
    if avant.get(ETAT) != ETAT_ACTUEL:       # posé avant le plateau : il reste sans plateau
        apres["pied_plateau"] = "aucun"
    apres[ETAT] = ETAT_ACTUEL
    return apres


def spec(modele=None):
    import gdl_lib
    modele = modele if modele in CATALOGUE else "fuseau"
    ps = parametres("pied_", modele)
    repartition = ("pied_intermediaires", "pied_retrait", "pied_portee", "pied_nombre")
    for p in ps:
        if p.name == "pied_hauteur":
            p.label = u"Hauteur totale (jusqu'au dessus du plateau, s'il y en a un)"
    tabs = [("Pieds", [p for p in ps if p.name not in repartition]),
            ("Répartition", [p for p in ps if p.name in repartition]),
            ("Plateau", parametres_plateau()),
            ("Assises", parametres_assises())]

    def constrain(values, changed=""):
        if values.get(ETAT) is None:      # objet posé avant le cadre : il garde son aspect à la réouverture
            values = dict(values)
            for n in ORDRE_CHOIX:
                values["pied_" + n] = CHOIX[n][2]
            values["pied_traverse"] = "auto"
            values[ETAT] = 3
        if values.get(ETAT) != ETAT_ACTUEL:   # objet posé avant le plateau : il reste sans plateau tant qu'on ne le demande pas
            values = dict(values)
            values["pied_plateau"] = "aucun"
            values[ETAT] = ETAT_ACTUEL
        values = contraindre(values, changed)
        # on choisit un siège alors que la « table » a la hauteur d'un pied de meuble : elle monte à hauteur de table
        if changed == ASSISE and values.get(ASSISE) and float(values.get("pied_hauteur") or 0) < TABLE_BASSE:
            values = contraindre(dict(values, pied_hauteur=HAUTEUR_TABLE), "pied_hauteur")
            print(u"Pieds : table portée à %d cm de haut pour les sièges." % round(HAUTEUR_TABLE * 100))
        if changed == ASSISE and values.get(ASSISE) and not values[ASSISE].startswith("selection:"):
            values = dict(values, **{ASSISE + "_place": place_confortable(values[ASSISE])})
        mod = values.get("modulation")
        if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("cables") \
                and not mod.get("liens"):
            values = dict(values)
            values.pop("modulation")
        return values

    return {
        "id": ID, "name": "Pieds", "dialog_title": "Options des pieds", "general": [], "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer, "habiller": habiller,
        "version": gdl_lib.version_moteur() + "+pieds" + VERSION,
        "modulation": cibles, "changer_type": changer_type,
        "roles": (ASSISE, PIED), "blocs_sources": blocs_sources, "apres_options": apres_options,
        "habillage": lambda s: outils_habillage.pieds(s, sys.modules[__name__]),
        "meta": {"source": "Générateur de pieds de Curiosity",
                 "comment": "Modèle d'après : " + CATALOGUE[modele]["reference"]},
    }


def apres_options(values, doc):
    """Après OK : un siège ou un pied « à désigner dans le modèle » devient un bloc."""
    import gdl_repartition as R
    return R.resoudre_selections(doc, values, (ASSISE, PIED))


def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {"Pieds": [(CATALOGUE[m]["nom"], PREFIX + m, None, "Essentiel", "Curiosity") for m in MODELES]}}


def refus_contour(crv, doc):
    """Raison pour laquelle des pieds ne peuvent pas se poser sous cette courbe, ou None."""
    if crv is None:
        return ("la courbe désignée est introuvable dans le document (effacée, ou désignée dans un autre "
                "document ouvert). Cliquez dans la fenêtre du bon document, puis relancez Curiosity.")
    if not crv.IsClosed:
        return "la courbe doit être fermée (c'est l'emprise du meuble)."
    ok, plan = crv.TryGetPlane(doc.ModelAbsoluteTolerance)
    if not ok:
        return "la courbe doit être plane."
    if abs(plan.Normal.Z) < 0.999:
        return "la courbe doit être horizontale (les pieds sont posés d'aplomb, vers le bas)."
    return None


def lire_contour(crv, k):
    """(contour relatif à son coin, place de l'objet) d'une courbe acceptée par refus_contour."""
    desc = decrire(crv, k)
    bb = crv.GetBoundingBox(True)
    o = (bb.Min.X / k, bb.Min.Y / k, bb.Min.Z / k)
    desc["pts"] = [[round(x - o[0], 6), round(y - o[1], 6)] for x, y in desc["pts"]]
    desc["z"] = 0.0
    return desc, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)


def creer(spec_, cid=None, values=None, demander=True):
    """Pose un jeu de pieds sous une courbe fermée sélectionnée. cid, values, demander=False : pose
    sans dialogue (essais)."""
    import scriptcontext as sc
    import rhinoscriptsyntax as rs
    import Rhino.DocObjects as rdo
    import gdl_core as core
    doc = sc.doc
    if cid is None:
        cid = rs.GetObject("Contour fermé du meuble : le plateau le suit, les pieds se posent dessous",
                           rs.filter.curve, preselect=True)
    if not cid:
        return None
    crv = rs.coercecurve(cid)
    refus = refus_contour(crv, doc)
    if refus:
        print("Pieds : " + refus)
        if demander:
            rs.MessageBox("Pieds : " + refus)
        return None
    k = core.unit_factor(doc)
    desc, xf = lire_contour(crv, k)
    vals = core.defaults_of(spec_["tabs"], spec_["general"])
    vals.update(values or {})
    vals["contour"] = desc
    vals[ETAT] = ETAT_ACTUEL
    if demander:
        vals = core.ask_options(spec_, vals, doc)
        if vals is None or vals == core.SWAP:
            return None
        vals = apres_options(vals, doc)
        if vals is None:
            return None
    else:
        vals = spec_["constrain"](vals)
    idx, _name = core.ensure_definition(doc, spec_, vals)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, vals)
    import gdl_lien
    import gdl_suivi_courbe
    gdl_suivi_courbe.lier(doc, attr, cid)      # la table suit son contour
    new_id = gdl_lien.poser(doc, idx, xf, attr)
    doc.Views.Redraw()
    return new_id


# ----------------------------------------------------------------------------
# La table suit son contour (gdl_suivi_courbe)
# ----------------------------------------------------------------------------
def relire_lien(doc, obj, crv, values):
    import gdl_core as core
    import gdl_lien
    refus = refus_contour(crv, doc)
    if refus:
        raise gdl_lien.Refus(refus)
    desc, xf = lire_contour(crv, core.unit_factor(doc))
    avant = (values.get("contour") or {}).get("pts") or []
    envers = desc["pts"][::-1]
    if len(avant) == len(envers) and desc["pts"] != avant and all(
            abs(a[0] - b[0]) < 1e-5 and abs(a[1] - b[1]) < 1e-5 for a, b in zip(avant, envers)):
        desc["pts"] = envers          # sens de la courbe inversé : les côtés gardent leur numéro (assises par côté)
    return dict(values, contour=desc), xf


def prendre_lien(doc, curve_ids=None):
    import gdl_suivi_courbe
    return gdl_suivi_courbe.prendre(doc, sys.modules[__name__], curve_ids)


def modifier(oid, choisir_type=None):
    import gdl_suivi_courbe
    return gdl_suivi_courbe.modifier(oid, sys.modules[__name__], choisir_type)
