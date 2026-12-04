# -*- coding: utf-8 -*-
"""
gdl_mur_rideau : générateur de mur-rideau sur une surface Rhino, avec les composants
de la bibliothèque Archicad (Murs rideaux 27 : Cadre, Panneau, Porte MR, Fenêtre MR).

Dans Archicad, le mur-rideau est un élément système : c'est lui qui donne à chaque
composant son contexte (longueur et coupes des cadres, contour de la cellule des panneaux).
Ici ce contexte est calculé à partir d'une trame posée sur la surface.

Deux modes :
  - Facetté : un bloc Curiosity par composant, posé entre les nœuds de la trame (comme
    Archicad sur une surface courbe : montants et panneaux plans, par facettes).
    Chaque pièce reste modifiable avec la commande Curiosity.
  - Épousé : le mur est construit à plat puis déformé sur la surface (principe de
    FlowAlongSrf). Les pièces suivent la courbure mais ne sont plus des blocs.

Repères locaux des composants (GDL, mètres) :
  - Cadre : axe selon z (longueur ZZYZX), largeur selon x, y positif vers l'extérieur
    (capot), le plan des panneaux est y = 0.
  - Panneau : contour dans le plan xy (x horizontal, y vers le haut), z vers l'extérieur,
    origine au coin bas gauche du vitrage.
"""
from __future__ import division, print_function, absolute_import
import sys, os, json, math, uuid, unicodedata
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
from System.Drawing import Color
import gdl_core as core
import gdl_lib
import gdl_repartition as R

IRONPYTHON = sys.platform == "cli"
MR_ID = "Curiosity Mur-rideau"           # identifiant du mur (commun à toutes ses pièces)
MR_PARAMS = "Curiosity Mur-rideau Options"
MR_SOURCE = "Curiosity Mur-rideau Surface"  # "<id de l'objet>|<indice de face>"
MR_ROLE = "Curiosity Mur-rideau Rôle"       # "role|i|j" : pour remplacer une pièce après coup
BLOC = "BLOC:"                               # source = bloc Rhino du document plutôt qu'un objet GDL
CALQUE = "Mur-rideau"
DOSSIER = "Murs rideaux 27"
MODE_FACETTE, MODE_EPOUSE = 0, 1


# ----------------------------------------------------------------------------
# Composants disponibles
# ----------------------------------------------------------------------------
def _nfc(s):
    return unicodedata.normalize("NFC", s)


def composants():
    """{"Cadre": [noms], "Panneau": [...], "Porte": [...], "Fenêtre": [...]}"""
    out = {"Cadre": [], "Panneau": [], "Porte": [], "Fenêtre": []}
    for p in gdl_lib.library().objects():
        parts = _nfc(p.path).replace("\\", "/").split("/")
        if DOSSIER not in parts or len(parts) < 2:
            continue
        cat, nom = parts[-2], _nfc(p.name)
        if cat == "Cadre 27":
            out["Cadre"].append(p.name)
        elif cat == "Panneau 27":
            if nom.startswith("Porte"):
                out["Porte"].append(p.name)
            elif nom.startswith("Fenêtre") and "polygonale" not in nom:
                out["Fenêtre"].append(p.name)
            elif not any(x in nom for x in ("persienne", "pers ", "angle MR")):
                out["Panneau"].append(p.name)
    for v in out.values():
        v.sort(key=lambda n: (_nfc(n) not in (u"Cadre 27", u"Panneau MR 27", u"Porte MR 27", u"Fenêtre MR 27"), _nfc(n)))
    return out


def _court(n):
    return n[:-3] if n.endswith(" 27") else n


# ----------------------------------------------------------------------------
# Options
# ----------------------------------------------------------------------------
ROLES = ("montant", "traverse", "bord", "panneau", "porte", "fenetre")
AUTRE = "gdl"


def _vignette(role):
    """Aperçu d'un composant dans le choix de bloc : cadre de 1 m, ou panneau d'une cellule de 1 x 1 m."""
    def f(nom):
        from gdl.interp import Interpreter
        import gdl_scene
        lib = gdl_lib.library()
        part = lib.find(nom)
        if part is None:
            return []
        if _nfc(part.path).replace("\\", "/").find(DOSSIER) < 0:
            vals = None   # autre objet Curiosity : ses valeurs par défaut
        elif role in ("montant", "traverse", "bord"):
            vals = _cadre(nom, rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1), rg.Vector3d(0, -1, 0),
                          {"largeur": 0.06, "profondeur": 0.15}, 1.0, "")[2]
        else:
            coins = [rg.Point3d(0, 0, 0), rg.Point3d(1, 0, 0), rg.Point3d(1, 0, 1), rg.Point3d(0, 0, 1)]
            n = rg.Vector3d(0, -1, 0)
            vals = _panneau(nom, coins, [n, n, n, n], {"largeur": 0.06, "epaisseur": 0.028}, 1.0, "",
                            4 if role == "panneau" else 1)[2]
        geos, _f = gdl_scene.scene_to_geometry(Interpreter(lib).run_part(part, overrides=vals))
        return geos
    return f


def _source_variee(vals):
    return vals.get(vals.get("loi_role") or "") or ""


def options_spec(comp, apercu=None, doc=None):
    """Fenêtre d'options, comme les autres générateurs (gdl_fenetre) : Trame / Éléments /
    Variation / Finitions, valeurs en unités du modèle, réglages avancés repliés."""
    import gdl_fenetre as F
    P, G = core.P, R.GDL
    lst = lambda noms: [(n, _court(n)) for n in noms]
    defaut = lambda noms: G + noms[0] if noms else ""
    trame = [
        P("trameH", "Largeur des travées", "length", 1.5, 0.2, 20.0),
        P("trameV", "Hauteur des rangs", "length", 3.0, 0.2, 20.0),
        P("mode", "Pose sur la surface", "choice", MODE_FACETTE,
          options=[(MODE_FACETTE, "Facettes (blocs Curiosity modifiables)"),
                   (MODE_EPOUSE, "Épouser la courbure (FlowAlongSrf)")]),
        core.avance(P("inverser", "Inverser la face extérieure", "bool", 0)),
        core.avance(P("permuter", "Montants horizontaux (permuter la trame)", "bool", 0)),
    ]
    elements = [
        F.choix_bloc("montant", "Montants", lst(comp["Cadre"]), _vignette("montant"), None, defaut(comp["Cadre"])),
        F.choix_bloc("traverse", "Traverses", lst(comp["Cadre"]), _vignette("traverse"), None, defaut(comp["Cadre"])),
        F.choix_bloc("bord", "Cadres de bord", lst(comp["Cadre"]), _vignette("bord"), None, defaut(comp["Cadre"])),
        F.choix_bloc("panneau", "Panneaux", lst(comp["Panneau"]), _vignette("panneau"), "Aucun panneau",
                     defaut(comp["Panneau"])),
        F.choix_bloc("porte", "Porte (rang du bas)", lst(comp["Porte"]), _vignette("porte"), "Aucune porte", ""),
        P("porteTravee", "Travée de la porte (0 = centre)", "int", 0, 0, 200),
        F.choix_bloc("fenetre", "Fenêtres (un rang)", lst(comp["Fenêtre"]), _vignette("fenetre"), "Aucune fenêtre", ""),
        P("fenetreRang", "Rang des fenêtres (1 = en bas)", "int", 2, 1, 200),
    ]
    variation = [
        P("loi_role", "Élément qui varie", "choice", "",
          options=[("", "Aucune variation"), ("panneau", "Panneaux"), ("montant", "Montants"),
                   ("traverse", "Traverses"), ("bord", "Cadres de bord")]),
        F.parametre_loi("loi_param", "Paramètre qui varie", _source_variee, "echelle_z"),
        P("loi_type", "Loi", "choice", "lineaire", options=list(R.LOIS)),
        P("loi_axe", "Sens", "choice", "s", options=[("s", "Le long du mur"), ("t", "Sur la hauteur")]),
        P("loi_a", "Valeur au début", "real", 0.0),
        P("loi_b", "Valeur à la fin", "real", 1.0),
        F.graphe_loi("loi_apercu", "Évolution sur le mur", lois),
        core.avance(P("loi_pas", "Arrondi des valeurs (0 : aucun)", "real", 0.0)),
        core.avance(P("loi_graphe", "Courbe : points début:valeur (0 à 1)", "string", "0:0 0.5:1 1:0")),
        core.avance(P("loi_periodes", "Sinus : nombre d'ondulations", "real", 2.0)),
        core.avance(P("loi_x", "Point attracteur : distance depuis le bord gauche", "length", 0.0, -1000.0, 1000.0)),
        core.avance(P("loi_y", "Point attracteur : hauteur", "length", 0.0, -1000.0, 1000.0)),
        core.avance(P("loi_rayon", "Point attracteur : rayon d'influence", "length", 2.0, 0.01, 1000.0)),
        core.avance(P("loi_graine", "Aléatoire : tirage n°", "int", 1, 0, 99999)),
    ]
    finitions = [
        P("largeur", "Largeur vue des cadres", "length", 0.06, 0.02, 0.5),
        P("profondeur", "Profondeur des cadres", "length", 0.15, 0.03, 1.0),
        P("epaisseur", "Épaisseur du vitrage", "length", 0.028, 0.004, 0.3),
    ]
    return {"id": "MR:Mur-rideau", "name": "Mur-rideau", "dialog_title": "Options du mur-rideau",
            "general": [], "tabs": [("Trame", trame), ("Éléments", elements), ("Variation", variation),
                                    ("Finitions", finitions)],
            "constrain": lambda v, c="": v, "build": apercu}


def lois(vals):
    """La loi de l'onglet Variation, au format de gdl_repartition (liste)."""
    role = vals.get("loi_role") or ""
    param = vals.get("loi_param") or ""
    if param == AUTRE:
        param = (vals.get("loi_param_gdl") or "").strip()
    if not role or not param:
        return []
    return [{"role": role, "param": param, "type": vals.get("loi_type") or "lineaire",
             "axe": vals.get("loi_axe") or "s",
             "a": vals.get("loi_a", 0.0), "b": vals.get("loi_b", 1.0), "pas": vals.get("loi_pas", 0.0),
             "points": vals.get("loi_graphe"), "periodes": vals.get("loi_periodes", 1.0),
             "attracteur": [vals.get("loi_x", 0.0), vals.get("loi_y", 0.0), 0.0],
             "rayon": vals.get("loi_rayon", 1.0), "graine": vals.get("loi_graine", 0)}]


# ----------------------------------------------------------------------------
# Surface : u horizontal, v vers le haut, du x dv = extérieur
# ----------------------------------------------------------------------------
def _pt(srf, u, v):
    return srf.PointAt(u, v)


def _derivees(srf, u, v):
    du0, dv0 = srf.Domain(0), srf.Domain(1)
    eu, ev = du0.Length * 1e-3, dv0.Length * 1e-3
    u1, u2 = max(du0.Min, u - eu), min(du0.Max, u + eu)
    v1, v2 = max(dv0.Min, v - ev), min(dv0.Max, v + ev)
    du = srf.PointAt(u2, v) - srf.PointAt(u1, v)
    dv = srf.PointAt(u, v2) - srf.PointAt(u, v1)
    return du, dv


def _mid(srf):
    return srf.Domain(0).Mid, srf.Domain(1).Mid


def orienter(face, inverser=False, permuter=False):
    """Surface non découpée de la face, réorientée pour la trame."""
    srf = face.UnderlyingSurface().Duplicate()
    um, vm = _mid(srf)
    pm = srf.PointAt(um, vm)
    nf = srf.NormalAt(um, vm)
    if face.OrientationIsReversed:
        nf.Reverse()
    du, dv = _derivees(srf, um, vm)
    vert = lambda d: abs(d.Z) / d.Length if d.Length > 0 else 0.0
    if vert(du) > vert(dv) + 1e-6:
        srf = srf.Transpose()
    if permuter:
        srf = srf.Transpose()
    um, vm = _mid(srf)
    d = srf.Domain(1)
    if srf.PointAt(um, d.Max).Z < srf.PointAt(um, d.Min).Z - 1e-9:
        srf = srf.Reverse(1)
    ok, s, t = srf.ClosestPoint(pm)
    du, dv = _derivees(srf, s, t)
    n = rg.Vector3d.CrossProduct(du, dv)
    if (n * nf < 0) != bool(inverser):
        srf = srf.Reverse(0)
    return srf


def _divisions(srf, direction, pas):
    """Paramètres (direction 0 = u) qui divisent l'isocourbe médiane en parts égales de ~pas."""
    um, vm = _mid(srf)
    # IsoCurve(0, v) : courbe où u varie (v constant) ; IsoCurve(1, u) : v varie
    crv = srf.IsoCurve(direction, vm if direction == 0 else um)
    L = crv.GetLength()
    n = max(1, int(round(L / pas))) if pas > 0 else 1
    ts = crv.DivideByCount(n, True)
    ts = list(ts) if ts else [crv.Domain.Min, crv.Domain.Max]
    dom = srf.Domain(direction)
    ts[0], ts[-1] = dom.Min, dom.Max
    return ts, L


# ----------------------------------------------------------------------------
# Géométrie plane
# ----------------------------------------------------------------------------
def _unit(v):
    v = rg.Vector3d(v)
    v.Unitize()
    return v


def _inset(poly, d):
    """Contour convexe (sens trigonométrique) décalé vers l'intérieur de d."""
    n = len(poly)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L   # normale à gauche = intérieur
        lines.append(((x0 + nx * d, y0 + ny * d), (dx, dy)))
    out = []
    for i in range(n):
        (p, r), (q, s) = lines[i - 1], lines[i]
        den = r[0] * s[1] - r[1] * s[0]
        if abs(den) < 1e-12:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * s[1] - (q[1] - p[1]) * s[0]) / den
        out.append((p[0] + t * r[0], p[1] + t * r[1]))
    return out


def _r(x, nd=4):
    return round(float(x), nd)


def _plane_xf(origin, xaxis, yaxis):
    return rg.Transform.PlaneToPlane(rg.Plane.WorldXY, rg.Plane(origin, xaxis, yaxis))


# ----------------------------------------------------------------------------
# Pièces : (catégorie, nom de l'objet GDL, paramètres, transformation)
# ----------------------------------------------------------------------------
def loi_identite(role, i, j, s, t, vals, p=None):
    """Loi de variation par défaut. Une loi reçoit le rôle de la pièce, ses indices dans la trame,
    ses coordonnées normalisées (s horizontal, t vertical, 0..1) et ses paramètres ; elle rend les
    paramètres à utiliser (ex. profondeur d'un montant, opacité d'un panneau selon un attracteur)."""
    return vals


def _cadre(nom, p0, p1, normale, opt, k, cat):
    a = p1 - p0
    L = a.Length
    if L < 1e-6:
        return None
    a.Unitize()
    n = normale - a * (normale * a)
    if n.Length < 1e-9:
        return None
    n.Unitize()
    x = rg.Vector3d.CrossProduct(n, a)
    Lm = L / k
    prof, larg = opt["profondeur"], opt["largeur"]
    capot = min(0.05, prof / 3.0)
    vals = {
        "iDetlevel3D": 4, "ZZYZX": _r(Lm),
        "ac_frameWidth": _r(larg), "ac_frameDepth": _r(prof), "ac_frameBackDepth": _r(prof - capot),
        # coupes d'extrémité droites (plan de coupe : normale côté conservé, distance)
        "CWFRAME_TOP_CUTTYPE": 0, "CWFRAME_TOP_CUTPLANE": [0, 0, -1, _r(Lm)],
        "CWFRAME_BOTTOM_CUTTYPE": 0, "CWFRAME_BOTTOM_CUTPLANE": [0, 0, 1, 0],
    }
    return (cat, nom, vals, _plane_xf(p0, x, n))


def _panneau(nom, coins, normales, opt, k, cat, detail=4):
    """coins : 4 points (bas gauche, bas droit, haut droit, haut gauche)."""
    q0, q1, q2, q3 = coins
    X = _unit(q1 - q0)
    nrm = normales[0] + normales[1] + normales[2] + normales[3]
    nrm = nrm - X * (nrm * X)
    nrm.Unitize()
    Y = rg.Vector3d.CrossProduct(nrm, X)
    proj = [((q - q0) * X / k, (q - q0) * Y / k) for q in coins]
    hw = opt["largeur"] / 2.0
    feuillure = min(0.015, hw * 0.6)
    libre = _inset(proj, hw)
    pan = _inset(proj, hw - feuillure)
    ox, oy = pan[0]
    sh = lambda poly: [[_r(x - ox), _r(y - oy)] for (x, y) in poly]
    pan_s = sh(pan)
    A = max(p[0] for p in pan_s)
    B = max(p[1] for p in pan_s)
    if A <= 0.01 or B <= 0.01:
        return None
    vals = {
        "iDetlevel3D": detail, "A": _r(A), "B": _r(B), "panelThk": _r(opt["epaisseur"]),
        "AC_FrameAxisCoords": sh(proj), "AC_PanelCoords": pan_s, "AC_clampFreeRegionCoords": sh(libre),
    }
    origine = q0 + X * (ox * k) + Y * (oy * k)
    return (cat, nom, vals, _plane_xf(origine, X, Y))


def _sur_face(face, srf_pt):
    if face is None:
        return True
    ok, u, v = face.ClosestPoint(srf_pt)
    return ok and face.IsPointOnFace(u, v) != rg.PointFaceRelation.Exterior


def grille(srf, opt):
    us, Lh = _divisions(srf, 0, opt["trameH"] * core.unit_factor(sc.doc))
    vs, Lv = _divisions(srf, 1, opt["trameV"] * core.unit_factor(sc.doc))
    return us, vs, Lh, Lv


def pieces(srf, opt, k, face=None, plat=False, loi=None):
    """Liste des pièces (catégorie, source, paramètres, transformation, "role|i|j").
    plat=True : mur construit dans le plan XY (mode Épousé), sur un rectangle Lh x Lv dont la
    trame correspond aux paramètres de srf. loi(role, i, j, s, t, vals) -> vals : voir loi_identite.
    opt["surcharges"] = {"role|i|j": source} remplace la source de pièces données."""
    us, vs, Lh, Lv = grille(srf, opt)
    du, dv = srf.Domain(0), srf.Domain(1)
    if plat:
        P = [[rg.Point3d(Lh * du.NormalizedParameterAt(u), Lv * dv.NormalizedParameterAt(v), 0) for v in vs] for u in us]
        N = [[rg.Vector3d(0, 0, 1) for v in vs] for u in us]
    else:
        P = [[srf.PointAt(u, v) for v in vs] for u in us]
        N = []
        for u in us:
            col = []
            for v in vs:
                a, b = _derivees(srf, u, v)
                col.append(_unit(rg.Vector3d.CrossProduct(a, b)))
            N.append(col)
    ni, nj = len(us) - 1, len(vs) - 1
    hw = opt["largeur"] / 2.0 * k
    dedans = lambda pts: plat or _sur_face(face, srf.PointAt(*pts))
    out = []
    loi = loi or loi_identite
    surch = opt.get("surcharges") or {}
    S = [du.NormalizedParameterAt(u) for u in us]
    T = [dv.NormalizedParameterAt(v) for v in vs]

    Lhm, Lvm = Lh / k, Lv / k

    def ajoute(piece, role, i, j, s, t):
        if piece is None:
            return
        cat, nom, vals, xf = piece
        cle = "%s|%d|%d" % (role, i, j)
        nom = surch.get(cle, nom)
        if not nom:
            return   # « Aucun » : cellule ou cadre laissé vide
        p = rg.Point3d(s * Lhm, t * Lvm, 0.0)   # position sur le mur déroulé, en mètres
        try:
            vals = loi(role, i, j, s, t, dict(vals), p)
        except TypeError:
            vals = loi(role, i, j, s, t, dict(vals))
        # rotation, échelles, décalage : transformation de pose ; le reste va au composant GDL
        xv = R.transformation(vals)
        if not xv.IsIdentity:
            sc_ = rg.Transform.Scale(rg.Point3d.Origin, k)
            inv = rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k)
            xf = rg.Transform.Multiply(xf, rg.Transform.Multiply(sc_, rg.Transform.Multiply(xv, inv)))
        vals = R.parametres_gdl(vals)
        out.append((cat, nom, vals, xf, cle))
    # montants : continus sur la hauteur en mode Épousé, par travée sinon
    for i in range(ni + 1):
        nom = opt["bord"] if i in (0, ni) else opt["montant"]
        if plat:
            ajoute(_cadre(nom, P[i][0], P[i][nj], N[i][0], opt, k, "Montants"),
                   "bord" if i in (0, ni) else "montant", i, 0, S[i], 0.5)
            continue
        for j in range(nj):
            if dedans(((us[i]), (vs[j] + vs[j + 1]) / 2.0)):
                ajoute(_cadre(nom, P[i][j], P[i][j + 1], N[i][j] + N[i][j + 1], opt, k, "Montants"),
                       "bord" if i in (0, ni) else "montant", i, j, S[i], (T[j] + T[j + 1]) / 2.0)
    # traverses : entre les montants
    for j in range(nj + 1):
        nom = opt["bord"] if j in (0, nj) else opt["traverse"]
        for i in range(ni):
            if not dedans(((us[i] + us[i + 1]) / 2.0, vs[j])):
                continue
            a = P[i + 1][j] - P[i][j]
            if a.Length <= 2 * hw:
                continue
            a.Unitize()
            ajoute(_cadre(nom, P[i][j] + a * hw, P[i + 1][j] - a * hw, N[i][j] + N[i + 1][j], opt, k, "Traverses"),
                   "bord" if j in (0, nj) else "traverse", i, j, (S[i] + S[i + 1]) / 2.0, T[j])
    # panneaux, porte, fenêtres
    porte_i = (opt.get("porteTravee") or 0) - 1
    if porte_i < 0 or porte_i >= ni:
        porte_i = ni // 2
    for i in range(ni):
        for j in range(nj):
            if not dedans(((us[i] + us[i + 1]) / 2.0, (vs[j] + vs[j + 1]) / 2.0)):
                continue
            coins = [P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]]
            nrms = [N[i][j], N[i + 1][j], N[i + 1][j + 1], N[i][j + 1]]
            nom, cat, det, role = opt["panneau"], "Panneaux", 4, "panneau"
            if opt.get("porte") and j == 0 and i == porte_i:
                nom, cat, det, role = opt["porte"], "Portes", 1, "porte"
            elif opt.get("fenetre") and j == (opt.get("fenetreRang") or 1) - 1:
                nom, cat, det, role = opt["fenetre"], "Fenêtres", 1, "fenetre"
            ajoute(_panneau(nom, coins, nrms, opt, k, cat, det), role, i, j,
                   (S[i] + S[i + 1]) / 2.0, (T[j] + T[j + 1]) / 2.0)
    return out, (len(us), len(vs))


# ----------------------------------------------------------------------------
# Construction dans le document
# ----------------------------------------------------------------------------
_SPECS = {}


def _spec(nom):
    if nom not in _SPECS:
        _SPECS[nom] = gdl_lib.spec_for(nom)
    return _SPECS[nom]


def _valeurs(spec, vals):
    v = core.defaults_of(spec["tabs"], spec["general"])
    v.update(vals)
    return v


def _calque(doc, cat):
    parent = doc.Layers.FindByFullPath(CALQUE, -1)
    if parent < 0:
        lay = rdo.Layer()
        lay.Name = CALQUE
        parent = doc.Layers.Add(lay)
    full = CALQUE + "::" + cat
    idx = doc.Layers.FindByFullPath(full, -1)
    if idx < 0:
        couleurs = {"Montants": (90, 90, 95), "Traverses": (120, 120, 125), "Panneaux": (120, 170, 200),
                    "Portes": (150, 110, 80), "Fenêtres": (110, 150, 120)}
        lay = rdo.Layer()
        lay.Name = cat
        lay.ParentLayerId = doc.Layers[parent].Id
        c = couleurs.get(cat, (100, 100, 100))
        lay.Color = Color.FromArgb(c[0], c[1], c[2])
        idx = doc.Layers.Add(lay)
    return idx


def _marquer(attr, mur_id, opt, source):
    attr.SetUserString(MR_ID, mur_id)
    attr.SetUserString(MR_PARAMS, json.dumps(opt, sort_keys=True, ensure_ascii=not IRONPYTHON))
    attr.SetUserString(MR_SOURCE, source)


def _morphable(g):
    if isinstance(g, rg.Extrusion):
        g = g.ToBrep()
    else:
        g = g.Duplicate()
    try:
        if not g.IsDeformable:
            g.MakeDeformable()
    except Exception:
        pass
    return g


def _bbox_def(idef):
    bb = rg.BoundingBox.Empty
    for o in idef.GetObjects():
        bb.Union(o.Geometry.GetBoundingBox(True))
    return bb


def _xf_bloc(doc, idef, cat, vals, k):
    """Mise à l'échelle d'un bloc Rhino quelconque sur la pièce : panneau -> A x B dans le plan xy
    (épaisseur conservée) ; cadre -> longueur ZZYZX selon z, section conservée et centrée."""
    bb = _bbox_def(idef)
    if not bb.IsValid:
        return None
    d = bb.Diagonal
    if cat in ("Montants", "Traverses"):
        L = vals["ZZYZX"] * k
        sz = L / d.Z if d.Z > 1e-9 else 1.0
        c = bb.Center
        t = rg.Transform.Translation(-c.X, -c.Y, -bb.Min.Z)
        return rg.Transform.Multiply(rg.Transform.Scale(rg.Plane.WorldXY, 1.0, 1.0, sz), t)
    A, B = vals["A"] * k, vals["B"] * k
    sx = A / d.X if d.X > 1e-9 else 1.0
    sy = B / d.Y if d.Y > 1e-9 else 1.0
    t = rg.Transform.Translation(-bb.Min.X, -bb.Min.Y, -bb.Center.Z)
    return rg.Transform.Multiply(rg.Transform.Scale(rg.Plane.WorldXY, sx, sy, 1.0), t)


def construire(doc, srf, opt, source, mur_id=None, face=None, loi=None):
    """Pose le mur-rideau ; rend (identifiant du mur, nombre de pièces par catégorie, ids)."""
    k = core.unit_factor(doc)
    mur_id = mur_id or str(uuid.uuid4())
    plat = opt.get("mode", MODE_FACETTE) == MODE_EPOUSE
    liste, _dims = pieces(srf, opt, k, None if plat else face, plat, loi)
    compte, ids = {}, []
    morph = None
    if plat:
        us, vs, Lh, Lv = grille(srf, opt)
        ref = rg.PlaneSurface(rg.Plane.WorldXY, rg.Interval(0, Lh), rg.Interval(0, Lv))
        ref.SetDomain(0, srf.Domain(0))
        ref.SetDomain(1, srf.Domain(1))
        morph = rg.Morphs.SporphSpaceMorph(ref, srf)
        morph.PreserveStructure = False
        morph.QuickPreview = False
        morph.Tolerance = doc.ModelAbsoluteTolerance
    cache = {}
    for cat, nom, vals, xf, role in liste:
        if nom.lower().startswith("gdl:"):   # préfixes de rhino/gdl_repartition.py
            nom = nom[4:]
        if nom.lower().startswith("bloc:"):
            nom = BLOC + nom[5:]
        if nom.startswith(BLOC):
            idef = doc.InstanceDefinitions.Find(nom[len(BLOC):])
            xb = _xf_bloc(doc, idef, cat, vals, k) if idef is not None else None
            if xb is None:
                print("Mur-rideau : bloc introuvable ou vide « %s »" % nom[len(BLOC):])
                continue
            compte[cat] = compte.get(cat, 0) + 1
            attr = rdo.ObjectAttributes()
            attr.LayerIndex = _calque(doc, cat)
            _marquer(attr, mur_id, opt, source)
            attr.SetUserString(MR_ROLE, role)
            xg = rg.Transform.Multiply(xf, xb)
            if not plat:
                ids.append(doc.Objects.AddInstanceObject(idef.Index, xg, attr))
                continue
            for o in idef.GetObjects():
                g = _morphable(o.Geometry)
                g.Transform(xg)
                if morph.Morph(g):
                    ids.append(doc.Objects.Add(g, attr))
            continue
        spec = _spec(nom)
        if spec is None:
            print("Mur-rideau : composant introuvable « %s »" % nom)
            continue
        values = _valeurs(spec, vals)
        lay = _calque(doc, cat)
        compte[cat] = compte.get(cat, 0) + 1
        if not plat:
            idx, _n = core.ensure_definition(doc, spec, values)
            attr = rdo.ObjectAttributes()
            attr.LayerIndex = lay
            core._tag(attr, spec, values)
            _marquer(attr, mur_id, opt, source)
            attr.SetUserString(MR_ROLE, role)
            ids.append(doc.Objects.AddInstanceObject(idx, xf, attr))
            continue
        key = json.dumps([nom, values], sort_keys=True, ensure_ascii=not IRONPYTHON)
        if key not in cache:
            cache[key] = spec["build"](values)
        for geo, rgb, kind in cache[key]:
            if geo is None or kind == "guide":
                continue
            g = _morphable(geo)
            g.Transform(rg.Transform.Scale(rg.Point3d.Origin, k))
            g.Transform(xf)
            if not morph.Morph(g):
                m = None
                if isinstance(g, rg.Brep):
                    ms = rg.Mesh.CreateFromBrep(g, rg.MeshingParameters.Default)
                    if ms:
                        m = rg.Mesh()
                        for x in ms:
                            m.Append(x)
                if m is None or not morph.Morph(m):
                    continue
                g = m
            attr = rdo.ObjectAttributes()
            attr.LayerIndex = lay
            attr.ObjectColor = Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))
            attr.ColorSource = rdo.ObjectColorSource.ColorFromObject
            attr.SetUserString("Curiosity Nom", _court(nom))
            _marquer(attr, mur_id, opt, source)
            attr.SetUserString(MR_ROLE, role)
            ids.append(doc.Objects.Add(g, attr))
    ids = [i for i in ids if i is not None and str(i) != "00000000-0000-0000-0000-000000000000"]
    if ids:
        g = doc.Groups.Add("Mur-rideau " + mur_id[:8])
        doc.Groups.AddToGroup(g, ids)
    doc.Views.Redraw()
    return mur_id, compte, ids


def pieces_du_mur(doc, mur_id):
    return list(doc.Objects.FindByUserString(MR_ID, mur_id, True) or [])


def supprimer(doc, mur_id):
    defs = set()
    for o in pieces_du_mur(doc, mur_id):
        if isinstance(o, rdo.InstanceObject):
            defs.add(o.InstanceDefinition.Index)
        doc.Objects.Delete(o, True)
    for i in defs:
        try:
            d = doc.InstanceDefinitions[i]
            if d is not None and not d.InUse(0):
                doc.InstanceDefinitions.Delete(i, True, True)
        except Exception:
            pass


def face_source(doc, source):
    """(objet, face) depuis "<id>|<indice>", ou (None, None)."""
    try:
        oid, fi = source.split("|")
        obj = doc.Objects.FindId(System_Guid(oid))
    except Exception:
        return None, None
    if obj is None or obj.IsDeleted:
        return None, None
    brep = _brep_of(obj.Geometry)
    if brep is None or int(fi) >= brep.Faces.Count:
        return None, None
    return obj, brep.Faces[int(fi)]


def System_Guid(s):
    import System
    return System.Guid(s)


def _brep_of(geo):
    if isinstance(geo, rg.Brep):
        return geo
    if isinstance(geo, rg.Extrusion):
        return geo.ToBrep()
    if isinstance(geo, rg.Surface):
        return geo.ToBrep()
    return None


# ----------------------------------------------------------------------------
# Commande
# ----------------------------------------------------------------------------
def choisir_face(doc):
    go = Rhino.Input.Custom.GetObject()
    go.SetCommandPrompt("Surface du mur-rideau (une face de polysurface est acceptée)")
    go.GeometryFilter = Rhino.DocObjects.ObjectType.Surface
    go.SubObjectSelect = True
    go.Get()
    if go.CommandResult() != Rhino.Commands.Result.Success:
        return None, None
    ref = go.Object(0)
    face = ref.Face()
    obj = ref.Object()
    if face is None:
        return None, None
    return obj, face


def _apercu(srf, k):
    def build(opt):
        try:
            us, vs, _lh, _lv = grille(srf, opt)
        except Exception:
            return []
        P = [[srf.PointAt(u, v) / k for v in vs] for u in us]
        out = []
        for i in range(len(us)):
            out.append((rg.Polyline([rg.Point3d(p) for p in P[i]]).ToNurbsCurve(), (60, 60, 60), "apercu"))
        for j in range(len(vs)):
            out.append((rg.Polyline([rg.Point3d(P[i][j]) for i in range(len(us))]).ToNurbsCurve(), (60, 60, 60), "apercu"))
        return out
    return build


def choisir_source(doc, comp, roles):
    """Nouvelle source pour des pièces : composant GDL, bloc Rhino existant, ou géométrie
    sélectionnée transformée en bloc. Rend la chaîne de source, ou None."""
    panneau = any(r.split("|")[0] in ("panneau", "porte", "fenetre") for r in roles)
    gdl = comp["Panneau"] + comp["Porte"] + comp["Fenêtre"] if panneau else comp["Cadre"]
    blocs = sorted(d.Name for d in doc.InstanceDefinitions
                   if d is not None and not d.IsDeleted and ":" not in d.Name)
    items = ["Géométrie à sélectionner → nouveau bloc"] + ["Bloc : " + b for b in blocs] + [_court(n) for n in gdl]
    choix = rs.ListBox(items, "Remplacer %d pièce(s) par :" % len(roles), "Mur-rideau")
    if not choix:
        return None
    if choix == items[0]:
        ids = rs.GetObjects("Géométrie du nouveau bloc (elle sera mise à l'échelle de chaque pièce)")
        if not ids:
            return None
        nom = rs.StringBox("Nom du bloc", "Mur-rideau élément", "Mur-rideau")
        if not nom:
            return None
        bb = rs.BoundingBox(ids)
        base = bb[0] if bb else [0, 0, 0]
        nom = rs.AddBlock(ids, base, nom, False)
        return BLOC + nom if nom else None
    if choix.startswith("Bloc : "):
        return BLOC + choix[len("Bloc : "):]
    for n in gdl:
        if _court(n) == choix:
            return n
    return None


def commande(loi=None):
    doc = sc.doc
    comp = composants()
    if not comp["Cadre"] or not comp["Panneau"]:
        rs.MessageBox("Composants de mur-rideau introuvables dans la bibliothèque.")
        return
    k = core.unit_factor(doc)
    mur_id, opt, obj, face, roles = None, None, None, None, []
    for oid in rs.SelectedObjects() or []:
        mid = rs.GetUserText(oid, MR_ID)
        if not mid or (mur_id and mid != mur_id):
            continue
        if mur_id is None:
            mur_id = mid
            opt = json.loads(rs.GetUserText(oid, MR_PARAMS) or "{}")
            obj, face = face_source(doc, rs.GetUserText(oid, MR_SOURCE) or "")
        r = rs.GetUserText(oid, MR_ROLE)
        if r:
            roles.append(r)
    rs.UnselectAllObjects()
    remplacer = False
    if mur_id and roles:
        rep = rs.ListBox(["Modifier le mur-rideau (trame, composants)",
                          "Remplacer les %d pièce(s) sélectionnée(s)" % len(roles)],
                         "Mur-rideau sélectionné", "Mur-rideau")
        if not rep:
            return
        remplacer = rep.startswith("Remplacer")
    if face is None:
        if mur_id:
            print("Mur-rideau : surface d'origine introuvable, choisir une nouvelle surface.")
        obj, face = choisir_face(doc)
        if face is None:
            return
    sp0 = options_spec(comp, None, doc)
    base = core.defaults_of(sp0["tabs"], sp0["general"])
    base.update(opt or {})
    if remplacer:
        src = choisir_source(doc, comp, roles)
        if not src:
            return
        vals = dict(base)
        surch = dict(vals.get("surcharges") or {})
        for r in roles:
            surch[r] = src
        vals["surcharges"] = surch
        srf = orienter(face, vals.get("inverser"), vals.get("permuter"))
    else:
        srf0 = orienter(face, base.get("inverser"), base.get("permuter"))
        spec = options_spec(comp, _apercu(srf0, k), doc)
        while True:
            vals = core.ask_options(spec, base, doc)
            if vals is None or vals == core.SWAP:
                return
            if R.resoudre_selections(doc, vals, ROLES) is None:
                return
            srf = orienter(face, vals.get("inverser"), vals.get("permuter"))
            us, vs = grille(srf, vals)[:2]
            n = len(us) * len(vs)
            if n <= 4000 or rs.MessageBox("La trame donne %d nœuds : continuer ?" % n, 4 | 32) == 6:
                break
            base = vals
        vals.setdefault("surcharges", base.get("surcharges") or {})
    source = "%s|%d" % (obj.Id, face.FaceIndex)
    if mur_id:
        supprimer(doc, mur_id)
    rs.EnableRedraw(False)
    try:
        mur_id, compte, ids = construire(doc, srf, vals, source, mur_id, face, loi or R.loi(lois(vals)))
    finally:
        rs.EnableRedraw(True)
    print("Mur-rideau : " + ", ".join("%d %s" % (v, c.lower()) for c, v in sorted(compte.items())))
