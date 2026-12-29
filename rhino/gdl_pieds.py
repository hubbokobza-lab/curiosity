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
import math, json, hashlib
import Rhino
import Rhino.Geometry as rg

ID = "PIEDS"
PREFIX = ID + ":"
CATEGORIE = "Pieds et corniches"
# À monter à chaque correction de la géométrie (le nom des blocs change).
VERSION = "2"
TOL = 1e-4
COURBE = "Curiosity Courbe"  # texte utilisateur : identifiant de la courbe d'origine

CHENE = (196, 160, 112)
NOYER = (112, 76, 50)
MACASSAR = (68, 44, 34)
ORME = (150, 104, 68)
LAQUE = (30, 30, 32)
ACIER = (42, 42, 44)
CHROME = (190, 192, 196)
LAITON = (198, 162, 84)
BLANC = (238, 238, 232)
OCRE = (176, 108, 60)

STYLES = [("annees30", "Années 30"), ("artdeco", "Art déco"), ("japandi", "Japandi"), ("boheme", "Bohème"),
          ("annees50", "Années 50"), ("annees70", "Années 70")]

# nom -> (libellé, genre, minimum, maximum, pas)
REGLAGES = {
    "hauteur": ("Hauteur du pied", "length", 0.03, 1.20, 0.005),
    "haut": ("Section en tête", "length", 0.010, 0.40, 0.001),
    "bas": ("Section au sol", "length", 0.005, 0.80, 0.001),
    "inclinaison": ("Inclinaison (degrés)", "angle", 0.0, 25.0, 1.0),
    "retrait": ("Retrait depuis le bord", "length", 0.0, 0.50, 0.005),
    "portee": ("Portée maximale entre pieds", "length", 0.30, 3.00, 0.05),
    "sabot": ("Hauteur du sabot", "length", 0.0, 0.20, 0.005),
    "bagues": ("Nombre de bagues ou de gradins", "int", 1, 12, 1),
}
ORDRE_REGLAGES = ["hauteur", "haut", "bas", "inclinaison", "sabot", "bagues", "retrait", "portee"]
GEOMETRIQUES = ("hauteur", "haut", "bas", "inclinaison", "sabot", "bagues")

MODELES = ["fuseau", "compas", "sabre", "tourne", "gaine", "gradins", "epingle", "rond", "boule", "bloc",
           "tulipe", "croix", "patin", "plinthe"]

# aligne : la section (carrée) reste parallèle aux bords du meuble ; sinon le pied tourne vers sa
# direction d'écartement. Réglages absents de « defauts » : sans effet sur le modèle.
CATALOGUE = {
    "fuseau": {"nom": "Fuseau conique à sabot", "style": ["annees50"], "genre": "ponctuel",
               "reference": "pieds fuselés à sabot de laiton des meubles italiens des années 50 "
                            "(Gio Ponti, Ico Parisi)",
               "defauts": {"hauteur": 0.18, "haut": 0.040, "bas": 0.020, "inclinaison": 8.0, "sabot": 0.035,
                           "retrait": 0.05, "portee": 1.20},
               "couleurs": (NOYER, LAITON)},
    "compas": {"nom": "Compas", "style": ["annees50"], "genre": "ponctuel",
               "reference": "table Compas de Jean Prouvé (1953) : jambe en tôle d'acier pliée, large en tête",
               "defauts": {"hauteur": 0.40, "haut": 0.090, "bas": 0.025, "inclinaison": 14.0,
                           "retrait": 0.08, "portee": 1.60},
               "couleurs": (ACIER, ACIER)},
    "sabre": {"nom": "Sabre", "style": ["annees30"], "genre": "ponctuel", "aligne": True,
              "reference": "pieds sabre d'André Arbus (années 30-40), d'après le klismos grec",
              "defauts": {"hauteur": 0.30, "haut": 0.045, "bas": 0.022, "inclinaison": 12.0,
                          "retrait": 0.045, "portee": 1.20},
              "couleurs": (NOYER, NOYER)},
    "tourne": {"nom": "Tourné à bagues", "style": ["boheme"], "genre": "ponctuel",
               "reference": "tournage en chapelet (« bobbin ») du mobilier anglais du XVIIe siècle",
               "defauts": {"hauteur": 0.20, "haut": 0.050, "bas": 0.036, "inclinaison": 0.0, "bagues": 4,
                           "retrait": 0.04, "portee": 1.00},
               "couleurs": (OCRE, OCRE)},
    "gaine": {"nom": "Gaine à sabot", "style": ["artdeco"], "genre": "ponctuel", "aligne": True,
              "reference": "pieds en gaine à sabot de bronze de Jules Leleu et d'É.-J. Ruhlmann (années 20-30)",
              "defauts": {"hauteur": 0.22, "haut": 0.050, "bas": 0.028, "inclinaison": 0.0, "sabot": 0.040,
                          "retrait": 0.02, "portee": 1.20},
              "couleurs": (MACASSAR, LAITON)},
    "gradins": {"nom": "Gradins", "style": ["artdeco"], "genre": "ponctuel", "aligne": True,
                "reference": "meubles « Skyscraper » de Paul T. Frankl (1926) : socles à ressauts",
                "defauts": {"hauteur": 0.12, "haut": 0.090, "bas": 0.050, "inclinaison": 0.0, "bagues": 3,
                            "retrait": 0.02, "portee": 1.20},
                "couleurs": (LAQUE, LAQUE)},
    "epingle": {"nom": "Épingle en fil d'acier", "style": ["annees50"], "genre": "ponctuel",
                "reference": "pied épingle (« hairpin leg ») de Henry P. Glass, 1941",
                "defauts": {"hauteur": 0.35, "haut": 0.110, "bas": 0.010, "inclinaison": 6.0,
                            "retrait": 0.07, "portee": 1.40},
                "couleurs": (ACIER, ACIER)},
    "rond": {"nom": "Rond droit", "style": ["japandi"], "genre": "ponctuel",
             "reference": "pieds ronds en chêne des buffets de Børge Mogensen (années 50) et de la série "
                          "Hiroshima de Naoto Fukasawa pour Maruni (2008)",
             "defauts": {"hauteur": 0.25, "haut": 0.045, "bas": 0.036, "inclinaison": 4.0,
                         "retrait": 0.05, "portee": 1.20},
             "couleurs": (CHENE, CHENE)},
    "boule": {"nom": "Boule", "style": ["annees30", "boheme"], "genre": "ponctuel",
              "reference": "pieds boule de Jean Royère (canapé Ours polaire, 1947)",
              "defauts": {"hauteur": 0.09, "haut": 0.100, "bas": 0.050, "inclinaison": 0.0,
                          "retrait": 0.06, "portee": 1.00},
              "couleurs": (CHENE, CHENE)},
    "bloc": {"nom": "Bloc massif", "style": ["annees70"], "genre": "ponctuel", "aligne": True,
             "reference": "piètements en orme massif de Pierre Chapo (années 60-70)",
             "defauts": {"hauteur": 0.30, "haut": 0.100, "bas": 0.100, "inclinaison": 0.0,
                         "retrait": 0.0, "portee": 1.80},
             "couleurs": (ORME, ORME)},
    "tulipe": {"nom": "Tulipe (pied central)", "style": ["annees50", "annees70"], "genre": "central",
               "reference": "piètement Pedestal (« Tulip ») d'Eero Saarinen pour Knoll, 1957",
               "defauts": {"hauteur": 0.70, "haut": 0.200, "bas": 0.500},
               "couleurs": (BLANC, BLANC)},
    "croix": {"nom": "Piètement en X", "style": ["annees30", "annees70"], "genre": "lineaire",
              "reference": "piètement en X en fer plat du tabouret Barcelona de Mies van der Rohe (1929), "
                           "repris par la Maison Jansen dans les années 70",
              "defauts": {"hauteur": 0.40, "haut": 0.040, "bas": 0.012, "retrait": 0.05, "portee": 1.80},
              "couleurs": (CHROME, CHROME)},
    "patin": {"nom": "Patin (cadre en fer plat)", "style": ["annees70"], "genre": "lineaire",
              "reference": "piètements en cadre de fer plat chromé de Milo Baughman pour Thayer Coggin (années 70)",
              "defauts": {"hauteur": 0.25, "haut": 0.040, "bas": 0.010, "retrait": 0.04, "portee": 1.80},
              "couleurs": (CHROME, CHROME)},
    "plinthe": {"nom": "Plinthe en retrait", "style": ["artdeco", "annees70"], "genre": "contour",
                "reference": "socles en retrait des meubles de Ruhlmann et des tables de Willy Rizzo (années 70)",
                "defauts": {"hauteur": 0.08, "retrait": 0.04},
                "couleurs": (LAQUE, LAQUE)},
}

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
# Catalogue et réglages
# ----------------------------------------------------------------------------
def modeles(style=None):
    """[(cle, nom)] des modèles, filtrés par style (annees30, artdeco, japandi, boheme, annees50, annees70)."""
    return [(c, CATALOGUE[c]["nom"]) for c in MODELES if not style or style in CATALOGUE[c]["style"]]


def reglages(modele):
    """Réglages du modèle : [{"nom", "libelle", "genre", "defaut", "min", "max", "pas"}]."""
    d = CATALOGUE[modele]["defauts"]
    out = []
    for n in ORDRE_REGLAGES:
        if n in d:
            lab, genre, lo, hi, pas = REGLAGES[n]
            out.append({"nom": n, "libelle": lab, "genre": genre, "defaut": d[n], "min": lo, "max": hi, "pas": pas})
    return out


def borner(nom, v):
    """Valeur ramenée dans les bornes du réglage et arrondie à son pas."""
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


def valeurs(modele, **surcharges):
    """Réglages complets du modèle : ses défauts, puis les surcharges ramenées dans les bornes."""
    if modele not in CATALOGUE:
        raise ValueError("Pied inconnu : %s" % modele)
    v = dict(CATALOGUE[modele]["defauts"])
    for n, x in surcharges.items():
        if n in REGLAGES and x is not None and n in v:
            v[n] = borner(n, x)
    return v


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
class _Contour(object):
    """Polygone (x, y) orienté dans le sens direct, sans point double. forme : polygone | ronde | libre."""
    def __init__(self, pts, forme="polygone", z=0.0):
        out = []
        for p in pts:
            q = (float(p[0]), float(p[1]))
            if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 1e-7:
                out.append(q)
        if len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 1e-7:
            out.pop()
        if self._aire(out) < 0:
            out.reverse()
        self.pts, self.forme, self.z = out, forme, z
        self.n = len(out)

    @staticmethod
    def _aire(p):
        return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))

    def aire(self):
        return self._aire(self.pts)

    def centre(self):
        A = self.aire()
        if abs(A) < 1e-12:
            return (sum(p[0] for p in self.pts) / self.n, sum(p[1] for p in self.pts) / self.n)
        cx = cy = 0.0
        for i in range(self.n):
            (x0, y0), (x1, y1) = self.pts[i], self.pts[(i + 1) % self.n]
            k = x0 * y1 - x1 * y0
            cx += (x0 + x1) * k
            cy += (y0 + y1) * k
        return (cx / (6 * A), cy / (6 * A))

    def arete(self, i):
        """Direction unitaire et longueur du côté qui part du sommet i."""
        (x0, y0), (x1, y1) = self.pts[i % self.n], self.pts[(i + 1) % self.n]
        L = math.hypot(x1 - x0, y1 - y0)
        return ((x1 - x0) / L, (y1 - y0) / L), L

    def virage(self, i):
        """Angle (radians, signé) dont le contour tourne au sommet i."""
        (ax, ay), _l = self.arete(i - 1)
        (bx, by), _l = self.arete(i)
        return math.atan2(ax * by - ay * bx, ax * bx + ay * by)

    def rentre(self, i, d):
        """Sommet i rentré de d par rapport à ses deux côtés, et direction vers l'extérieur (bissectrice)."""
        (ax, ay), _l = self.arete(i - 1)
        (bx, by), _l = self.arete(i)
        n1, n2 = (-ay, ax), (-by, bx)                     # normales vers l'intérieur (sens direct)
        k = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        k = max(k, 0.15)                                  # pointe très aiguë : onglet limité
        mx, my = (n1[0] + n2[0]) / k, (n1[1] + n2[1]) / k
        x, y = self.pts[i % self.n]
        ext = math.atan2(-(n1[1] + n2[1]), -(n1[0] + n2[0])) if math.hypot(mx, my) > 1e-9 else math.atan2(-n1[1], -n1[0])
        return (x + mx * d, y + my * d), ext

    def decale(self, d):
        """Polygone rentré de d (onglets)."""
        return [self.rentre(i, d)[0] for i in range(self.n)]

    def boite_orientee(self):
        """(centre, ex, ey, Lx, Ly) du rectangle englobant aligné sur le plus long côté ; Lx >= Ly."""
        i = max(range(self.n), key=lambda j: self.arete(j)[1])
        if self.forme != "polygone":
            ex = (1.0, 0.0)
        else:
            ex = self.arete(i)[0]
        ey = (-ex[1], ex[0])
        us = [p[0] * ex[0] + p[1] * ex[1] for p in self.pts]
        vs = [p[0] * ey[0] + p[1] * ey[1] for p in self.pts]
        Lx, Ly = max(us) - min(us), max(vs) - min(vs)
        cu, cv = (max(us) + min(us)) / 2.0, (max(vs) + min(vs)) / 2.0
        if Ly > Lx:
            ex, ey, Lx, Ly, cu, cv = ey, (-ex[0], -ex[1]), Ly, Lx, cv, -cu
        c = (cu * ex[0] + cv * ey[0], cu * ex[1] + cv * ey[1])
        return c, ex, ey, Lx, Ly


def contour(c):
    """Contour accepté par repartir et pietement -> _Contour. c : liste de points (x, y[, z]) en mètres,
    Rhino.Geometry.Curve fermée et plane en mètres, ou dictionnaire {"pts", "forme", "z"}."""
    if isinstance(c, _Contour):
        return c
    if isinstance(c, dict):
        return _Contour(c.get("pts") or [], c.get("forme") or "polygone", float(c.get("z") or 0.0))
    if isinstance(c, rg.Curve):
        return _Contour(**decrire(c, 1.0))
    pts = list(c)
    z = float(pts[0][2]) if pts and len(pts[0]) > 2 else 0.0
    return _Contour(pts, "polygone", z)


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
# Répartition
# ----------------------------------------------------------------------------
SEUIL_ANGLE = math.radians(12.0)


def _pose(p, direction, role, aligne, longueur=None, u=0.0):
    if role == "angle" and aligne:
        angle, local = direction - math.pi / 4.0, math.pi / 4.0   # section parallèle aux deux bords
    elif role == "intermediaire" and aligne:
        angle, local = direction - math.pi / 2.0, math.pi / 2.0
    elif role in ("cote", "contour", "centre"):
        angle, local = direction, 0.0
    else:
        angle, local = direction, 0.0
    return {"p": (round(p[0], 6), round(p[1], 6)), "direction": direction, "angle": angle, "local": local,
            "role": role, "longueur": longueur, "u": u}


def repartir(c, modele="fuseau", retrait=None, portee=None):
    """Positions des pieds sous le contour : liste de poses
    {"p": (x, y), "direction": rad (vers l'extérieur), "angle": rad (rotation du pied), "role", "longueur"}."""
    c = contour(c)
    info = CATALOGUE[modele]
    d = info["defauts"]
    retrait = borner("retrait", d.get("retrait", 0.0) if retrait is None else retrait)
    portee = borner("portee", d.get("portee", 1.2) if portee is None else portee)
    genre = info["genre"]
    aligne = bool(info.get("aligne"))
    if c.n < 3:
        return []
    if genre == "central":
        return [_pose(c.centre(), 0.0, "centre", False)]
    if genre == "contour":
        return [_pose(c.centre(), 0.0, "contour", False)]
    if genre == "lineaire":
        ctr, ex, ey, Lx, Ly = c.boite_orientee()
        ep = d.get("haut", 0.04) if modele == "patin" else 2 * d.get("bas", 0.012)
        a = Lx / 2.0 - retrait - ep / 2.0
        if a <= 0:
            a = 0.0
        n = 2 if a > 0 else 1
        if a > 0 and 2 * a > portee:
            n = int(math.ceil(2 * a / portee)) + 1
        out = []
        ang = math.atan2(ey[1], ey[0])
        for i in range(n):
            s = -a + 2 * a * i / (n - 1) if n > 1 else 0.0
            out.append(_pose((ctr[0] + ex[0] * s, ctr[1] + ex[1] * s), ang, "cote", False,
                             max(0.05, Ly - 2 * retrait), i / float(max(1, n - 1))))
        return out
    # ponctuel : angles, puis intermédiaires au-delà de la portée
    if c.forme == "polygone":
        coins = [i for i in range(c.n) if abs(c.virage(i)) > SEUIL_ANGLE]
    elif c.forme == "ronde":
        coins = []
    else:  # courbe libre : les quatre points les plus proches des angles du rectangle englobant
        ctr, ex, ey, Lx, Ly = c.boite_orientee()
        coins = []
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            q = (ctr[0] + ex[0] * sx * Lx / 2 + ey[0] * sy * Ly / 2, ctr[1] + ex[1] * sx * Lx / 2 + ey[1] * sy * Ly / 2)
            i = min(range(c.n), key=lambda j: math.hypot(c.pts[j][0] - q[0], c.pts[j][1] - q[1]))
            if i not in coins:
                coins.append(i)
        coins.sort()
    longs = [c.arete(i)[1] for i in range(c.n)]
    perim = sum(longs)
    cumul = [0.0]
    for l in longs:
        cumul.append(cumul[-1] + l)

    def sur_le_bord(s):
        """Point à l'abscisse s du contour, rentré de retrait, et direction vers l'extérieur."""
        s = s % perim
        i = 0
        while i < c.n - 1 and cumul[i + 1] <= s:
            i += 1
        (ex_, ey_), _l = c.arete(i)
        x, y = c.pts[i]
        t = s - cumul[i]
        return (x + ex_ * t - ey_ * retrait, y + ey_ * t + ex_ * retrait), math.atan2(-ex_, ey_)

    out = []
    if not coins:
        n = 3 if perim < 2.0 else 4
        n = max(n, int(math.ceil(perim / portee)))
        for k in range(n):
            p, ext = sur_le_bord(perim * k / n)
            out.append(_pose(p, ext, "angle", False, None, k / float(n)))
        return out
    for a, i in enumerate(coins):
        p, ext = c.rentre(i, retrait)
        out.append(_pose(p, ext, "angle", aligne, None, cumul[i] / perim))
        j = coins[(a + 1) % len(coins)]
        s0, s1 = cumul[i], cumul[j] if j > i else cumul[j] + perim
        if len(coins) == 1:
            s1 = s0 + perim
        utile = (s1 - s0) - 2 * retrait
        if utile > portee:
            m = int(math.ceil(utile / portee)) - 1
            for q in range(1, m + 1):
                s = s0 + retrait + utile * q / (m + 1)
                p, ext = sur_le_bord(s)
                out.append(_pose(p, ext, "intermediaire", aligne, None, (s % perim) / perim))
    return out


# ----------------------------------------------------------------------------
# Piètement
# ----------------------------------------------------------------------------
def _cle(modele, vals, local, longueur):
    geo = sorted((n, vals[n]) for n in GEOMETRIQUES if n in vals)
    txt = json.dumps([modele, geo, round(local, 4), round(longueur, 4) if longueur else 0, VERSION])
    return hashlib.md5(txt.encode("utf-8")).hexdigest()[:10]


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
        geoms.append(g)
        attrs.append(a)
    if not geoms:
        return None
    idx = doc.InstanceDefinitions.Add(nom, "Pied %s" % CATALOGUE[modele]["nom"], rg.Point3d.Origin, geoms, attrs)
    return doc.InstanceDefinitions[idx] if idx >= 0 else None


class Pietement(object):
    """geometrie, poses, boite, hauteur, pieces (nombre de pieds), messages."""
    def __init__(self):
        self.geometrie, self.poses, self.messages = [], [], []
        self.boite = rg.BoundingBox.Empty
        self.hauteur, self.pieces = 0.0, 0


def _plinthe(c, vals, couleur, z):
    pts = c.decale(vals.get("retrait", 0.0))
    if _Contour._aire(pts) <= 1e-6:
        return None
    g = _prisme([rg.Point3d(x, y, z) for x, y in pts], rg.Vector3d(0, 0, vals["hauteur"]))
    return g


def pietement(c, modele="fuseau", vals=None, doc=None, z=None, loi=None):
    """Jeu de pieds sous le contour. vals : réglages (les absents prennent le défaut du modèle).
    doc : document Rhino, pour poser des instances de bloc (sinon solides copiés). z : cote du sol
    (défaut : celle du contour). loi : modulation f(role, i, j, u, v, vals, p), rôle « pied »."""
    c = contour(c)
    info = CATALOGUE[modele]
    surch = dict((n, x) for n, x in (vals or {}).items() if n in REGLAGES)
    if modele == "tulipe" and "bas" not in surch and c.n >= 3:   # socle proportionné au plateau
        _ctr, _ex, _ey, Lx, Ly = c.boite_orientee()
        surch["bas"] = max(0.25, 0.55 * min(Lx, Ly))
    v = valeurs(modele, **surch)
    z = c.z if z is None else float(z)
    out = Pietement()
    out.hauteur = v["hauteur"]
    if c.n < 3 or c.aire() < 1e-6:
        out.messages.append("Contour vide ou ouvert : aucun pied posé.")
        return out
    _ctr, _ex, _ey, Lx, Ly = c.boite_orientee()
    if info["genre"] != "central" and 2 * v.get("retrait", 0.0) >= min(Lx, Ly):
        out.messages.append("Retrait trop grand pour ce contour (%.0f mm de large) : ramené à zéro."
                            % (min(Lx, Ly) * 1000))
        v["retrait"] = 0.0
    # section carrée : le retrait est compté jusqu'à la face du pied (retrait nul = à fleur du contour)
    r_axe = v.get("retrait", 0.0) + (v.get("haut", 0.0) / 2.0 if info.get("aligne") else 0.0)
    out.poses = repartir(c, modele, min(r_axe, REGLAGES["retrait"][3]), v.get("portee"))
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
    return out


# ----------------------------------------------------------------------------
# Réglages dans une fenêtre d'options (onglet « Pieds » d'un autre générateur, ou la commande Pieds)
# ----------------------------------------------------------------------------
def parametres(prefixe="pied_", modele="fuseau"):
    """Liste de gdl_core.P : modèle puis réglages, aux défauts du modèle donné."""
    from gdl_core import P, avance
    d = CATALOGUE[modele]["defauts"]
    ps = [P(prefixe + "modele", "Modèle", "choice", modele, options=modeles())]
    for n in ORDRE_REGLAGES:
        lab, genre, lo, hi, _pas = REGLAGES[n]
        defaut = d.get(n, {"inclinaison": 0.0, "sabot": 0.0, "bagues": 3, "retrait": 0.04, "portee": 1.2,
                           "haut": 0.04, "bas": 0.03, "hauteur": 0.15}[n])
        p = P(prefixe + n, lab, {"angle": "real"}.get(genre, genre), defaut, lo, hi)
        if n in ("sabot", "bagues", "portee"):
            avance(p)
        ps.append(p)
    return ps


def contraindre(values, changed="", prefixe="pied_"):
    """À appeler dans constrain : au changement de modèle, les réglages reprennent ses défauts."""
    if changed != prefixe + "modele":
        return values
    values = dict(values)
    m = values.get(prefixe + "modele")
    if m in CATALOGUE:
        for n, x in CATALOGUE[m]["defauts"].items():
            values[prefixe + n] = x
    return values


def lire(values, prefixe="pied_"):
    """(modèle, réglages) depuis les valeurs d'une fenêtre d'options."""
    m = values.get(prefixe + "modele") or "fuseau"
    if m not in CATALOGUE:
        m = "fuseau"
    return m, dict((n, values[prefixe + n]) for n in REGLAGES
                   if n in CATALOGUE[m]["defauts"] and values.get(prefixe + n) is not None)


# ----------------------------------------------------------------------------
# Commande « Pieds » du sélecteur
# ----------------------------------------------------------------------------
_dernier_message = [""]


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
    h = valeurs(modele, **vals)["hauteur"]
    pt = pietement(values.get("contour") or {}, modele, vals, doc=sc.doc, z=-h, loi=loi)
    msg = "\n".join(pt.messages)
    if msg and msg != _dernier_message[0]:
        print("Pieds : " + msg)
    _dernier_message[0] = msg
    return pt.geometrie


def spec(modele=None):
    import gdl_lib
    modele = modele if modele in CATALOGUE else "fuseau"
    ps = parametres("pied_", modele)
    tabs = [("Pieds", [p for p in ps if p.name not in ("pied_retrait", "pied_portee")]),
            ("Répartition", [p for p in ps if p.name in ("pied_retrait", "pied_portee")])]

    def constrain(values, changed=""):
        values = contraindre(values, changed)
        mod = values.get("modulation")
        if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("cables") \
                and not mod.get("liens"):
            values = dict(values)
            values.pop("modulation")
        return values

    return {
        "id": ID, "name": "Pieds", "dialog_title": "Options des pieds", "general": [], "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer,
        "version": gdl_lib.version_moteur() + "+pieds" + VERSION,
        "modulation": cibles,
        "meta": {"source": "Générateur de pieds de Curiosity",
                 "comment": "Modèle d'après : " + CATALOGUE[modele]["reference"]},
    }


def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {"Pieds": [(CATALOGUE[m]["nom"], PREFIX + m, None, "Essentiel", "Curiosity") for m in MODELES]}}


def refus_contour(crv, doc):
    """Raison pour laquelle des pieds ne peuvent pas se poser sous cette courbe, ou None."""
    if crv is None:
        return ("la courbe désignée est introuvable dans le document (effacée, ou désignée dans un autre "
                "document ouvert). Cliquez dans la fenêtre du bon document, puis relancez Curiosity.")
    if not crv.IsClosed:
        return "la courbe doit être fermée (c'est l'emprise du dessous du meuble)."
    ok, plan = crv.TryGetPlane(doc.ModelAbsoluteTolerance)
    if not ok:
        return "la courbe doit être plane."
    if abs(plan.Normal.Z) < 0.999:
        return "la courbe doit être horizontale (les pieds sont posés d'aplomb, vers le bas)."
    return None


def creer(spec_, cid=None, values=None, demander=True):
    """Pose un jeu de pieds sous une courbe fermée sélectionnée. cid, values, demander=False : pose
    sans dialogue (essais)."""
    import scriptcontext as sc
    import rhinoscriptsyntax as rs
    import Rhino.DocObjects as rdo
    import gdl_core as core
    doc = sc.doc
    if cid is None:
        cid = rs.GetObject("Contour fermé sous lequel poser les pieds (emprise du dessous du meuble)",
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
    desc = decrire(crv, k)
    bb = crv.GetBoundingBox(True)
    o = (bb.Min.X / k, bb.Min.Y / k, bb.Min.Z / k)
    desc["pts"] = [[round(x - o[0], 6), round(y - o[1], 6)] for x, y in desc["pts"]]
    desc["z"] = 0.0
    vals = core.defaults_of(spec_["tabs"], spec_["general"])
    vals.update(values or {})
    vals["contour"] = desc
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
    attr.SetUserString(COURBE, str(cid))
    new_id = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Views.Redraw()
    return new_id
