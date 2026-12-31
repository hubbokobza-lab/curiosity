# -*- coding: utf-8 -*-
"""Moulure : un pinceau de motif le long d'une courbe du dessin (corniche, plinthe, cimaise : même outil).

Comme le pinceau de motif d'Illustrator : un motif courant, un motif d'angle facultatif, des motifs de
début et de fin facultatifs. Le motif courant est de deux natures :
  - un profil balayé en continu (gdl_corniches : onglets exacts aux angles) ; le profil est une forme
    prédéfinie (FORMES) ou une courbe fermée dessinée par l'utilisateur, avec son point d'accroche ;
  - un élément 3D du dessin, répété et déformé le long du tracé (équivalent de Flow, par
    Rhino.Geometry.Morphs.FlowSpaceMorph), avec un pas et un ajustement (étirer, espacer, couper).

    m = moulure(trace, "corniche_doucine", echelle=1.0)                        # profil prédéfini
    m = moulure(trace, DESSINE, profil_libre=segments)                         # profil dessiné
    m = moulure(trace, ELEMENT, element="bloc:Motif", pas=0.3, ajustement="etirer", doc=sc.doc)
    out.extend(m.geometrie)

Tout est en mètres. trace : tracé de gdl_corniches.decrire (ou points, ou Curve en mètres).
Repère d'un élément 3D et des motifs d'angle et de bout : x le long de la courbe, y vers le côté de la
moulure, z vers le haut, origine = point de base du bloc, posé sur la courbe.
"""
from __future__ import division, print_function, absolute_import
import json
import math
import sys
import Rhino
import Rhino.Geometry as rg
import gdl_core as core
import gdl_corniches as CO
import natif
import outils_habillage

ID = "MOULURE"
PREFIX = ID + ":"
CATEGORIE = "Pieds et corniches"
VERSION = "1"
TOL = 1e-5
DESSINE = "dessine"
ELEMENT = "element"
SEUIL_ANGLE = math.radians(10.0)

# clé -> (libellé, profil de gdl_corniches, emploi, hauteur, saillie)
FORMES = [
    ("corniche_doucine", ("Corniche à doucine", "doucine", "corniche", 0.080, 0.060)),
    ("corniche_quart", ("Corniche en quart-de-rond", "quart_de_rond", "corniche", 0.050, 0.045)),
    ("corniche_gorge", ("Corniche à gorge", "gorge", "corniche", 0.120, 0.110)),
    ("corniche_gradins", ("Corniche à gradins", "gradins", "corniche", 0.090, 0.060)),
    ("corniche_droite", ("Corniche droite", "bandeau", "corniche", 0.080, 0.030)),
    ("corniche_haussmann", ("Corniche haussmannienne", "haussmann", "corniche", 0.140, 0.120)),
    ("plinthe_droite", ("Plinthe droite", "bandeau", "plinthe", 0.100, 0.015)),
    ("plinthe_doucine", ("Plinthe à doucine", "doucine", "plinthe", 0.120, 0.022)),
    ("plinthe_quart", ("Plinthe à quart-de-rond", "quart_de_rond", "plinthe", 0.080, 0.018)),
    ("cimaise_tore", ("Cimaise à tore", "tore", "cimaise", 0.045, 0.025)),
    ("cimaise_talon", ("Cimaise à talon", "talon", "cimaise", 0.050, 0.030)),
    ("cimaise_joncs", ("Cimaise à joncs", "joncs", "cimaise", 0.050, 0.012)),
]
_FORMES = dict(FORMES)
AJUSTEMENTS = [("etirer", "Étirer pour tomber juste"), ("espacer", "Espacer"), ("couper", "Couper le dernier")]
ROLES = ("element", "motif_angle", "motif_debut", "motif_fin")   # principal, angle, début, fin
MOTIF = "motif"                     # réglage de la fenêtre : le motif principal, choisi comme les trois autres
GDL_, BLOC_, SELECTION_ = "gdl:", "bloc:", "selection:"      # préfixes de gdl_repartition


def formes():
    """[(clé, libellé)] des formes proposées, les deux formes libres en dernier."""
    return [(c, f[0]) for c, f in FORMES] + [(DESSINE, "Profil dessiné"), (ELEMENT, "Élément 3D répété")]


class Moulure(object):
    """geometrie [(géométrie, couleur, kind)], pieces, solide, longueur, messages."""
    def __init__(self):
        self.geometrie, self.messages = [], []
        self.pieces, self.solide, self.longueur = 0, True, 0.0


# ----------------------------------------------------------------------------
# Tracé : découpe aux angles, courbes des parcours
# ----------------------------------------------------------------------------
def _vec(t):
    return CO._unit(CO._v(t))


def _angles(tr):
    """Indices des travées qui commencent par un angle vif (la tangente tourne de plus de 10°)."""
    tv = tr["travees"]
    out = []
    for i in range(len(tv)):
        if i == 0 and not tr.get("ferme"):
            continue
        a, b = _vec(tv[i - 1]["t1"]), _vec(tv[i]["t0"])
        if rg.Vector3d.VectorAngle(a, b) > SEUIL_ANGLE:
            out.append(i)
    return out


def _parcours(tr, d=0.0):
    """Tracé découpé à ses angles vifs -> (liste de tracés ouverts, liste d'angles (point, t entrant, t sortant)).
    d : longueur retirée aux travées droites de part et d'autre de chaque angle (place du motif d'angle)."""
    tv = tr["travees"]
    coins = _angles(tr)
    if not coins:
        return [tr], []
    n = len(tv)
    ordre = list(range(coins[0], n)) + list(range(0, coins[0])) if tr.get("ferme") else list(range(n))
    angles = []
    for i in coins:
        p = tv[i]["pts"][0]
        angles.append((rg.Point3d(*p), _vec(tv[i - 1]["t1"]), _vec(tv[i]["t0"])))
    runs, cur = [], []
    for i in ordre:
        if i in coins and cur:
            runs.append(cur)
            cur = []
        cur.append(i)
    if cur:
        runs.append(cur)
    out = []
    for r, idx in enumerate(runs):
        travees = []
        for j, i in enumerate(idx):
            t = dict(tv[i])
            pts = [list(p) for p in t["pts"]]
            debut = j == 0 and (tr.get("ferme") or r > 0)            # ce parcours part d'un angle
            fin = j == len(idx) - 1 and (tr.get("ferme") or r < len(runs) - 1)
            if d > 0 and not t.get("lisse") and len(pts) == 2:
                a, b = rg.Point3d(*pts[0]), rg.Point3d(*pts[1])
                L = a.DistanceTo(b)
                r0, r1 = (d if debut else 0.0), (d if fin else 0.0)
                if L - r0 - r1 < 1e-4:
                    continue
                u = CO._unit(b - a)
                a, b = a + u * r0, b - u * r1
                pts = [[a.X, a.Y, a.Z], [b.X, b.Y, b.Z]]
            t["pts"] = pts
            travees.append(t)
        if travees:
            out.append({"travees": travees, "ferme": 0, "haut": tr["haut"]})
    return out, angles


def courbe_de(tr):
    """Courbe Rhino (mètres) d'un tracé : droites, et courbes lissées par les points des parties courbes."""
    pc = rg.PolyCurve()
    for t in tr["travees"]:
        pts = [rg.Point3d(*p) for p in t["pts"]]
        if len(pts) == 2:
            pc.Append(rg.LineCurve(pts[0], pts[1]))
            continue
        c = None
        try:
            c = rg.Curve.CreateInterpolatedCurve(pts, 3, rg.CurveKnotStyle.Chord, _vec(t["t0"]), _vec(t["t1"]))
        except Exception:
            c = None
        pc.Append(c if c is not None else rg.PolylineCurve(pts))
    return pc


def _bouts(tr):
    """(point, tangente) au début et à la fin d'un tracé ouvert."""
    a, b = tr["travees"][0], tr["travees"][-1]
    return (rg.Point3d(*a["pts"][0]), _vec(a["t0"])), (rg.Point3d(*b["pts"][-1]), _vec(b["t1"]))


def _repere(p, x, haut, sigma, miroir_x=False):
    """Transformation du repère d'un motif (x le long, y côté moulure, z haut) vers le tracé."""
    x = CO._unit(x)
    y = CO._unit(rg.Vector3d.CrossProduct(haut, x))
    xf = rg.Transform.PlaneToPlane(rg.Plane.WorldXY, rg.Plane(p, x, y))
    if sigma < 0:
        xf = rg.Transform.Multiply(xf, rg.Transform.Mirror(rg.Plane(rg.Point3d.Origin, rg.Vector3d.YAxis)))
    if miroir_x:
        xf = rg.Transform.Multiply(xf, rg.Transform.Mirror(rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis)))
    return xf


# ----------------------------------------------------------------------------
# Blocs du dessin (élément répété, motifs d'angle et de bout)
# ----------------------------------------------------------------------------
def _definition(doc, source):
    if doc is None or not source:
        return None
    import gdl_repartition as R
    try:
        return R.definition(doc, source)
    except Exception:
        return None


def _profil_du_tour(doc, source):
    """Segments du profil d'un bloc enregistré « extrusion » par le tour, ou None (gdl_tour_bloc)."""
    import gdl_tour_bloc
    r = gdl_tour_bloc.lire(_definition(doc, source))
    return gdl_tour_bloc.segments(r) if r is not None and r.get("usage") == gdl_tour_bloc.EXTRUSION else None


def _pieces(doc, defn, k):
    """[(géométrie en mètres, couleur)] d'une définition de bloc (blocs imbriqués laissés de côté), et sa boîte."""
    import Rhino.DocObjects as rdo
    ech = rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k)
    out = []
    bb = rg.BoundingBox.Empty
    for o in defn.GetObjects():
        if isinstance(o, rdo.InstanceObject):
            continue
        g = o.Geometry.Duplicate()
        if isinstance(g, rg.Extrusion):
            g = g.ToBrep()
        if not isinstance(g, (rg.Brep, rg.Mesh, rg.Curve, rg.Surface)):
            continue
        g.Transform(ech)
        c = o.Attributes.DrawColor(doc)
        out.append((g, (c.R, c.G, c.B)))
        bb.Union(g.GetBoundingBox(True))
    return out, bb


def _largeur(doc, source, k):
    """Longueur (m, selon x) d'un bloc : la place qu'un motif d'angle prend de part et d'autre de l'angle."""
    d = _definition(doc, source)
    if d is None:
        return 0.0
    _p, bb = _pieces(doc, d, k)
    return max(0.0, bb.Max.X) if bb.IsValid else 0.0


def _poser_bloc(out, doc, source, xf, k):
    d = _definition(doc, source)
    if d is None:
        return False
    import gdl_repartition as R
    out.geometrie.append(R.reference(d, xf, k))
    out.pieces += 1
    return True


# ----------------------------------------------------------------------------
# Élément répété et déformé le long d'un parcours
# ----------------------------------------------------------------------------
def _positions(L, lm, pas, ajustement):
    """[(abscisse du début, facteur d'étirement en x, couper)] des motifs sur une longueur L.
    lm : longueur du motif ; pas : entraxe (>= lm laisse un jour entre deux motifs)."""
    pas = max(pas, 1e-4)
    if ajustement == "espacer":
        n = max(1, int(math.floor((L - lm) / pas + 1e-6)) + 1)
        if n == 1:
            return [((L - lm) / 2.0 if L > lm else 0.0, 1.0, L < lm - 1e-6)]
        e = (L - lm) / (n - 1)
        return [(i * e, 1.0, False) for i in range(n)]
    if ajustement == "couper":
        out = []
        x = 0.0
        while x < L - 1e-6 and len(out) < 5000:
            out.append((x, 1.0, x + lm > L + 1e-6))
            x += pas
        return out
    n = max(1, int(round(L / pas)))        # étirer : un nombre entier de pas tombe juste
    f = (L / n) / pas
    return [(i * L / n, f, False) for i in range(n)]


def _couper(g, x):
    """Garde la partie de g en deçà du plan vertical x (motif coupé en fin de parcours), ou None."""
    try:
        if isinstance(g, rg.Brep):
            plan = rg.Plane(rg.Point3d(x, 0, 0), rg.Vector3d.XAxis)
            res = g.Trim(plan, TOL)
            if res is None or len(res) == 0:
                return g if g.GetBoundingBox(True).Max.X <= x + 1e-6 else None
            b = res[0]
            c = b.CapPlanarHoles(TOL)
            return c if c is not None else b
    except Exception:
        pass
    return g if g.GetBoundingBox(True).Max.X <= x + 1e-6 else None


GARDE = "Curiosity motifs déformés"      # scriptcontext.sticky : [(clé, résultat)], les derniers calculs, d'une commande à l'autre


def _repeter(out, doc, source, run, echelle, pas, ajustement, sigma, k):
    """Le calcul de _repeter_, gardé : l'aperçu, la pose et la réouverture de la fenêtre demandent le même. Le bloc retouché change la clé."""
    import scriptcontext as sc
    import gdl_bloc_source as BS
    cle = json.dumps([doc.RuntimeSerialNumber if doc is not None else 0, source, BS.empreinte(doc, source) if doc is not None else "",
                      run, echelle, pas, ajustement, sigma, k], sort_keys=True, default=str, ensure_ascii=not core.IRONPYTHON)
    gardes = [q for q in sc.sticky.get(GARDE) or []]
    r = next((q for c, q in gardes if c == cle), None)
    if r is None:
        r = Moulure()
        _repeter_(r, doc, source, run, echelle, pas, ajustement, sigma, k)
    sc.sticky[GARDE] = ([(cle, r)] + [q for q in gardes if q[0] != cle])[:4]
    out.geometrie.extend(r.geometrie)      # à ne pas modifier sur place : gdl_core.geometries en fait des copies
    out.pieces += r.pieces
    out.solide = out.solide and r.solide
    out.messages.extend(r.messages)


def _repeter_(out, doc, source, run, echelle, pas, ajustement, sigma, k):
    d = _definition(doc, source)
    if d is None:
        if not (source or "").startswith(SELECTION_):     # à désigner après OK : rien à montrer pour l'instant
            out.messages.append("Moulure : élément 3D introuvable (bloc « %s »)." % (source or ""))
        return
    pieces, bb = _pieces(doc, d, k)
    if not pieces or not bb.IsValid:
        out.messages.append("Moulure : l'élément 3D est vide.")
        return
    haut = _vec(run["haut"])
    if abs(haut.Z) < 0.999:
        out.messages.append("Moulure : un élément répété demande une courbe tracée à plat.")
        return
    x0 = bb.Min.X
    lm = (bb.Max.X - x0) * echelle
    if lm < 1e-4:
        out.messages.append("Moulure : l'élément 3D n'a pas de longueur selon x.")
        return
    pas = pas if pas and pas > 1e-4 else lm
    cible = courbe_de(run)
    L = cible.GetLength()
    if L < 1e-4:
        return
    droite = len(run["travees"]) == 1 and len(run["travees"][0]["pts"]) == 2
    base = rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(L, 0, 0))
    droits = [] if droite else _cotes_droits(cible, haut)
    travaux = []

    def deformer(g):
        """Un motif porté sur la courbe, ou None. Chaque appel a son outil : plusieurs motifs se déforment à la fois."""
        from Rhino.Geometry.Morphs import FlowSpaceMorph
        morph = FlowSpaceMorph(base, cible, False)
        morph.PreserveStructure = False
        morph.Tolerance = 1e-4
        morph.QuickPreview = False
        try:
            if isinstance(g, rg.Brep):
                g.MakeDeformable()
            return g if morph.Morph(g) else None
        except Exception:
            return None
    (p0, t0), _fin = _bouts(run)
    pose = _repere(p0, t0, haut, 1.0)      # la ligne de base posée sur un parcours droit
    import gdl_repartition as R
    for x, f, coupe in _positions(L, lm, pas, ajustement):
        # motif dans le repère de la ligne de base : mis à l'échelle, étiré en x, côté, puis avancé de x
        loc = rg.Transform.Scale(rg.Plane.WorldXY, echelle * f, echelle * sigma, echelle)
        loc = rg.Transform.Multiply(loc, rg.Transform.Translation(-x0, 0, 0))
        loc = rg.Transform.Multiply(rg.Transform.Translation(x, 0, 0), loc)
        if droite and not coupe:           # parcours droit : une instance du bloc, sans déformation
            out.geometrie.append(R.reference(d, rg.Transform.Multiply(pose, loc), k))
            out.pieces += 1
            continue
        place = next((q for a, b, q in droits if x >= a - 1e-7 and x + lm * f <= b + 1e-7), None)      # tient sur un côté droit : posé, pas déformé
        for g, col in pieces:
            g = g.Duplicate()
            g.Transform(loc)
            if coupe:
                g = _couper(g, L)
                if g is None:
                    continue
            if droite or place is not None:
                g.Transform(pose if droite else place)
                travaux.append((g, col, False))
            else:
                travaux.append((g, col, True))
        out.pieces += 1
    faits = natif.chacun(lambda t: deformer(t[0]) if t[2] else t[0], travaux)
    for g, (_g, col, _d) in zip(faits, travaux):
        if g is None:
            out.messages.append("Moulure : un motif n'a pas pu être déformé.")
            continue
        if isinstance(g, rg.Brep) and not g.IsValid:
            out.solide = False
        out.geometrie.append((g, col, "moulure"))


def _cotes_droits(cible, haut):
    """[(abscisse de début, de fin, repère)] des côtés droits d'un parcours : le repère mène la ligne de base sur le côté."""
    out, s = [], 0.0
    for i in range(cible.SegmentCount if haut.Z > 0 else 0):
        c = cible.SegmentCurve(i)
        l = c.GetLength()
        if isinstance(c, rg.LineCurve) and l > 1e-6:
            q = _repere(c.PointAtStart, c.TangentAtStart, haut, 1.0)
            out.append((s, s + l, rg.Transform.Multiply(q, rg.Transform.Translation(-s, 0, 0))))
        s += l
    return out


# ----------------------------------------------------------------------------
# La moulure
# ----------------------------------------------------------------------------
def moulure(trace, forme="corniche_doucine", echelle=1.0, pas=0.0, ajustement="etirer", motif_angle="",
            motif_bout="", retours=True, inverser=False, profil_libre=None, element="", doc=None, loi=None,
            ferme=None, motif_debut="", motif_fin="", courant=True):
    """Motif le long du tracé. forme : clé de FORMES, DESSINE (profil_libre = segments de
    gdl_corniches.decrire_profil) ou ELEMENT (element = "bloc:Nom"). motif_angle, motif_debut, motif_fin :
    "bloc:Nom" ou "" (onglet aux angles ; retours d'onglet ou coupe droite aux bouts selon retours).
    motif_bout : le même bloc au début et à la fin (objets d'avant la 0.5.3). Le motif de fin est posé tel que
    dessiné, celui de début en miroir. courant=False : pas de motif principal, les motifs d'angle et de bout seuls."""
    motif_debut, motif_fin = motif_debut or motif_bout, motif_fin or motif_bout
    out = Moulure()
    tr, refus = CO._trace(trace, ferme)
    if tr is None:
        out.messages.append("Moulure : " + refus)
        return out
    echelle = max(0.05, min(20.0, float(echelle or 1.0)))
    k = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem) if doc is not None else 1.0
    clos = bool(tr.get("ferme"))
    haut = _vec(tr["haut"])
    # côté : celui de l'emploi (extérieur d'un contour fermé, gauche d'une courbe ouverte), inversable
    if forme in _FORMES:
        _lab, cle, emploi, h, s = _FORMES[forme]
        cote = CO._EMPLOI[emploi][2] if clos else "gauche"
    else:
        cle, emploi, cote = None, "couronnement", ("exterieur" if clos else "gauche")
    if inverser:
        cote = {"gauche": "droite", "droite": "gauche", "exterieur": "interieur", "interieur": "exterieur"}[cote]
    if cote in ("exterieur", "interieur"):
        aire = rg.Vector3d(0, 0, 0)
        tous = [rg.Point3d(*p) for t in tr["travees"] for p in t["pts"][:-1]]
        for a, b in zip(tous, tous[1:] + tous[:1]):
            aire += rg.Vector3d.CrossProduct(rg.Vector3d(a), rg.Vector3d(b))
        sigma = (1.0 if aire * haut > 0 else -1.0) * (1.0 if cote == "interieur" else -1.0)
    else:
        sigma = -1.0 if cote == "droite" else 1.0
    cote_run = "droite" if sigma < 0 else "gauche"     # les parcours découpés sont ouverts

    if forme == ELEMENT:                   # moulure du tour : son profil est balayé, avec de vrais onglets, au lieu d'être répété
        profil_tour = _profil_du_tour(doc, element)
        if profil_tour is not None:
            forme, profil_libre = DESSINE, profil_tour

    # découpe aux angles quand un motif d'angle les occupe
    d_angle = _largeur(doc, motif_angle, k) * echelle if motif_angle else 0.0
    avec_angle = bool(motif_angle) and _definition(doc, motif_angle) is not None
    if avec_angle:
        runs, angles = _parcours(tr, d_angle)
    else:
        runs, angles = [tr], []
    entier = len(runs) == 1 and runs[0] is tr
    avec_debut = bool(motif_debut) and _definition(doc, motif_debut) is not None and not clos
    avec_fin = bool(motif_fin) and _definition(doc, motif_fin) is not None and not clos
    avec_bout = avec_debut or avec_fin

    for run in runs if courant else []:
        if forme == ELEMENT:
            _repeter(out, doc, element, run, echelle, float(pas or 0.0), ajustement, sigma, k)
            continue
        args = {"retours": bool(retours) and entier and not avec_bout, "loi": loi,
                "cote": cote if entier else cote_run}
        if forme == DESSINE:
            if not profil_libre:
                out.messages.append("Moulure : aucun profil dessiné.")
                return out
            c = CO.corniche(run, CO.ProfilLibre(profil_libre, echelle), accroche="bas", **args)
        else:
            c = CO.corniche(run, cle, hauteur=h * echelle, saillie=s * echelle, emploi=emploi, **args)
        out.geometrie.extend(c.geometrie)
        out.pieces += c.pieces
        out.solide = out.solide and c.solide
        out.messages.extend(c.messages)
    ech = rg.Transform.Scale(rg.Point3d.Origin, echelle)
    for p, t_in, t_out in angles:          # motif d'angle : tourné vers la bissectrice
        _poser_bloc(out, doc, motif_angle, rg.Transform.Multiply(_repere(p, t_in + t_out, haut, sigma), ech), k)
    if avec_bout:                          # motifs de bout : tel que dessiné à la fin, en miroir au début
        (p0, t0), (p1, t1) = _bouts(tr)
        if avec_fin:
            _poser_bloc(out, doc, motif_fin, rg.Transform.Multiply(_repere(p1, t1, haut, sigma), ech), k)
        if avec_debut:
            _poser_bloc(out, doc, motif_debut, rg.Transform.Multiply(_repere(p0, t0, haut, sigma, True), ech), k)
    for t in tr["travees"]:
        pts = t["pts"]
        out.longueur += sum(rg.Point3d(*a).DistanceTo(rg.Point3d(*b)) for a, b in zip(pts, pts[1:]))
    return out


# ----------------------------------------------------------------------------
# Commande « Moulure » du sélecteur
# ----------------------------------------------------------------------------
_dernier_message = [""]


def source_de(values):
    """Le motif principal tel que la fenêtre le montre, d'après forme et element."""
    f = values.get("forme") or FORMES[0][0]
    if f == ELEMENT:
        return values.get("element") or (SELECTION_ + MOTIF)
    return GDL_ + f


def accorder(values, changed=""):
    """Tient ensemble le motif principal de la fenêtre (motif) et ce que la moulure enregistre (forme, element).
    motif : "gdl:<forme>", "bloc:<nom>", "selection:motif" (à désigner après OK) ou "" (aucun motif principal).
    Un objet d'avant la 0.5.3 n'a pas de motif (il est tiré de sa forme) et un seul motif_bout (il devient début et fin)."""
    v = dict(values)
    if v.get("motif_bout"):
        if not v.get("motif_debut") and not v.get("motif_fin"):
            v["motif_debut"] = v["motif_fin"] = v["motif_bout"]
        v["motif_bout"] = ""
    m = v.get(MOTIF)
    if changed != MOTIF:
        choisie = changed == "forme" and not (m == "" and v.get("sans_courant") == v.get("forme"))
        if choisie or m is None or (m != "" and m != source_de(v)):
            v[MOTIF] = source_de(v)       # forme choisie en images, par script, ou objet ancien
        return v
    v["sans_courant"] = v.get("forme") if m == "" else ""      # « Aucun » : la forme reste en mémoire, sans effet
    if m.startswith(SELECTION_):
        v["forme"], v["element"] = ELEMENT, ""
    elif m[:len(BLOC_)].lower() == BLOC_:
        v["forme"], v["element"] = ELEMENT, m
    elif m.startswith(GDL_):
        v["forme"] = m[len(GDL_):]
    return v


def _vignette(nom):
    """Bout de moulure droit, pour l'image du motif principal choisi parmi les formes prédéfinies."""
    if nom not in _FORMES:
        return []
    return moulure([[0.0, 0.0, 0.0], [0.25, 0.0, 0.0]], nom, retours=False).geometrie


def _tabs(forme):
    from gdl_core import P, avance
    import gdl_fenetre as F
    return [("Moulure", [
        P("forme", "Forme", "choice", forme, options=formes()),
        F.choix_bloc(MOTIF, "Motif principal", [(c, lab) for c, lab in formes() if c != ELEMENT], _vignette,
                     "Aucun (angles et bouts seuls)", source_de({"forme": forme})),
        F.choix_bloc("motif_angle", "Motif d'angle", [], None, "Aucun (coupe d'onglet)", ""),
        F.choix_bloc("motif_debut", "Motif de début", [], None, "Aucun", ""),
        F.choix_bloc("motif_fin", "Motif de fin", [], None, "Aucun", ""),
        P("echelle", "Échelle", "real", 1.0, 0.1, 10.0),
        P("pas", "Pas du bloc répété (0 : sa longueur)", "length", 0.0, 0.0, 10.0),
        P("ajustement", "Ajustement du bloc répété", "choice", "etirer", options=AJUSTEMENTS),
        avance(P("retours", "Retours d'onglet aux bouts (sans motif de bout)", "bool", 1)),
        avance(P("inverser", "Poser de l'autre côté de la courbe", "bool", 0)),
    ])]


def build(values):
    import scriptcontext as sc
    tr = values.get("trace")
    if not tr:
        return []
    forme = values.get("forme") or FORMES[0][0]
    m = moulure(tr, forme, values.get("echelle") or 1.0, values.get("pas") or 0.0,
                values.get("ajustement") or "etirer", values.get("motif_angle") or "",
                values.get("motif_bout") or "", bool(values.get("retours", 1)), bool(values.get("inverser")),
                values.get("profil_libre"), values.get("element") or "", sc.doc,
                CO._loi(values) if forme != ELEMENT else None, None,
                values.get("motif_debut") or "", values.get("motif_fin") or "", values.get(MOTIF) != "")
    msg = "\n".join(m.messages)
    if msg and msg != _dernier_message[0]:
        print(msg)
    _dernier_message[0] = msg
    return m.geometrie


def _designer_profil(k):
    """Demande la courbe du profil dessiné et son point d'accroche. Rend les segments, ou None."""
    import rhinoscriptsyntax as rs
    rs.UnselectAllObjects()
    pid = rs.GetObject("Profil dessiné : courbe fermée (à plat : x = saillie, y = hauteur)", rs.filter.curve)
    if not pid:
        return None
    pc = rs.coercecurve(pid)
    bb = pc.GetBoundingBox(True)
    pt = rs.GetPoint("Point d'accroche du profil, posé sur la courbe (Entrée : coin bas côté support)")
    acc = rg.Point3d(pt[0], pt[1], pt[2]) if pt is not None else bb.Min
    segs, refus = CO.decrire_profil(pc, acc, k)
    if segs is None:
        rs.MessageBox("Moulure : " + refus)
        return None
    return segs


def apres_options(values, doc):
    """Après OK : les motifs « à désigner dans le modèle » deviennent des blocs, le profil dessiné est demandé
    s'il manque. Rend les réglages, ou None si l'utilisateur renonce."""
    import gdl_core as core
    import gdl_repartition as R
    values = R.resoudre_selections(doc, values, (MOTIF, "motif_angle", "motif_debut", "motif_fin"))
    if values is None:
        return None
    values = accorder(values, MOTIF if values.get(MOTIF) else "")
    if values.get(MOTIF) and values.get("forme") == DESSINE and not values.get("profil_libre"):
        segs = _designer_profil(core.unit_factor(doc))
        if segs is None:
            return None
        values["profil_libre"] = segs
    return values


NOM_OBJET = u"Moulure"      # phrases de gdl_bloc_source
LIBELLES_ROLES = {"element": u"motif principal", "motif_angle": u"motif d'angle", "motif_debut": u"motif de début",
                  "motif_fin": u"motif de fin"}


def blocs_sources(values):
    """{rôle: "bloc:Nom"} des blocs du dessin que la moulure emploie vraiment (gdl_bloc_source)."""
    v = dict(values, motif_debut=values.get("motif_debut") or values.get("motif_bout"),
             motif_fin=values.get("motif_fin") or values.get("motif_bout"))
    return dict((r, v.get(r)) for r in ROLES if (v.get(r) or "")[:5].lower() == "bloc:"
                and (r != "element" or (v.get("forme") == ELEMENT and v.get(MOTIF) != "")))


def refaire_blocs(doc, obj):
    """Moulure refaite depuis ses blocs actuels, à sa place, réglages gardés. Rend (identifiant, "") ou (None, raison)."""
    import json
    import gdl_core as core
    import gdl_bloc_source
    return gdl_bloc_source.reposer(doc, obj, spec(), json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))


def spec(forme=None):
    import gdl_lib
    import gdl_repartition as R
    forme = forme if forme in dict(formes()) else FORMES[0][0]

    def constrain(values, changed=""):
        mod = values.get("modulation")
        if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("cables") \
                and not mod.get("liens"):
            values = dict(values)
            values.pop("modulation")
        return accorder(values, changed)

    return {
        "id": ID, "name": "Moulure", "dialog_title": "Options de la moulure", "general": [], "tabs": _tabs(forme),
        "constrain": constrain, "build": build, "creer": creer, "roles": ROLES,
        "blocs_sources": blocs_sources,
        "habillage": lambda s: outils_habillage.moulure(s, sys.modules[__name__]),
        "version": gdl_lib.version_moteur() + "+moulure" + VERSION + "+" + CO.VERSION,
        "apres_options": apres_options,
        "modulation": CO.cibles,
        "meta": {"source": "Générateur de moulures de Curiosity"},
    }


def familles():
    return {CATEGORIE: {"Moulure": [(lab, PREFIX + c, None, "Essentiel", "Curiosity") for c, lab in formes()]}}


def creer(spec_, cid=None, values=None, demander=True):
    """Pose une moulure le long d'une courbe sélectionnée. Forme « Profil dessiné » : on désigne ensuite
    la courbe fermée du profil et son point d'accroche ; « Élément 3D répété » : les objets et leur point de
    base. cid, values, demander=False : pose sans dialogue (essais)."""
    import scriptcontext as sc
    import rhinoscriptsyntax as rs
    import Rhino.DocObjects as rdo
    import gdl_core as core
    import gdl_repartition as R
    doc = sc.doc
    if cid is None:
        cid = rs.GetObject("Courbe que suit la moulure (ligne mur/plafond, ligne au sol, arête d'un meuble)",
                           rs.filter.curve, preselect=True)
    if not cid:
        return None
    k = core.unit_factor(doc)
    tr, refus = CO.decrire(rs.coercecurve(cid), k)
    if tr is None:
        print("Moulure : " + refus)
        if demander:
            rs.MessageBox("Moulure : " + refus)
        return None
    vals = core.defaults_of(spec_["tabs"], spec_["general"])
    vals.update(values or {})
    if vals.get("forme") == DESSINE and not vals.get("profil_libre"):
        segs = _designer_profil(k)
        if segs is None:
            return None
        vals["profil_libre"] = segs
    if vals.get("forme") == ELEMENT and not vals.get("element"):
        rs.UnselectAllObjects()
        src = R.bloc_depuis_selection(doc, "Motif de moulure",
                                      "Élément 3D à répéter (dessiné le long de x, le côté support en y = 0)")
        if not src:
            return None
        vals["element"] = src
    o = tr["travees"][0]["pts"][0]
    for t in tr["travees"]:
        t["pts"] = [[round(p[0] - o[0], 6), round(p[1] - o[1], 6), round(p[2] - o[2], 6)] for p in t["pts"]]
    vals["trace"] = tr
    vals = accorder(vals)
    if demander:
        vals = core.ask_options(spec_, vals, doc)
        if vals is None or vals == core.SWAP:
            return None
        vals = spec_["apres_options"](vals, doc)
        if vals is None:
            return None
    else:
        vals = spec_["constrain"](vals)
    idx, _name = core.ensure_definition(doc, spec_, vals)
    xf = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, vals)
    import gdl_lien
    import gdl_suivi_courbe
    gdl_suivi_courbe.lier(doc, attr, cid)      # la moulure suit sa courbe
    new_id = gdl_lien.poser(doc, idx, xf, attr)
    doc.Views.Redraw()
    return new_id


# ----------------------------------------------------------------------------
# La moulure suit sa courbe (gdl_suivi_courbe)
# ----------------------------------------------------------------------------
def _cote(values, tr):
    """Côté du tracé où se pose la moulure (même règle que moulure())."""
    forme = values.get("forme") or FORMES[0][0]
    cote = "gauche" if not tr.get("ferme") else CO._EMPLOI[_FORMES[forme][2]][2] if forme in _FORMES else "exterieur"
    s = CO.cote_reel(tr, cote)
    return -s if values.get("inverser") else s


def relire_lien(doc, obj, crv, values):
    values, avant, xf = CO.relire_trace(doc, obj, crv, values)
    tr = values["trace"]
    if (not tr["ferme"] and CO.retourne(obj)) or (
            avant and bool(avant.get("ferme")) != bool(tr["ferme"]) and _cote(values, avant) != _cote(values, tr)):
        values["inverser"] = 0 if values.get("inverser") else 1
    return values, xf


def prendre_lien(doc, curve_ids=None):
    import gdl_suivi_courbe
    return gdl_suivi_courbe.prendre(doc, sys.modules[__name__], curve_ids)


def modifier(oid, choisir_type=None):
    import gdl_suivi_courbe
    return gdl_suivi_courbe.modifier(oid, sys.modules[__name__], choisir_type)
