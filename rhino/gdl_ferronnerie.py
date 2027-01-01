# -*- coding: utf-8 -*-
"""Ferronnerie du garde-corps, côté Rhino : le motif d'une travée, son poteau, sa main courante, et « Mes courbes ».

Le motif est un panneau du garde-corps (source « gdl:fer ») ; poteau et main courante en fer sont dessinés ici, sans pièce d'Archicad.
Calcul : ferronnerie_plan.py ; réglages, vides et dessin de la fenêtre : ferronnerie_edit.py. Note : docs/generateur-ferronnerie.md."""
from __future__ import division, print_function, absolute_import
import math
import natif
import rhinoscriptsyntax as rs
import scriptcontext as sc
import Rhino.Geometry as rg
import gdl_core as core
import gdl_matieres as MA
import gdl_teintes
import gdl_tour_bloc
import ferronnerie_edit as E
import ferronnerie_plan as F
import tour_plan as T

MOTIF, POTEAU, MAIN = "fer", "fer_poteau", "fer_main"
NOMS = (MOTIF, POTEAU, MAIN)
TEINTE = MA.ACIER_NOIR
TEINTES = [("noir", u"Noir", TEINTE), ("blanc", u"Blanc", MA.ACIER_BLANC), ("sable", u"Sable", MA.ACIER_SABLE), ("laiton", u"Laiton", MA.LAITON_SATINE)]
COTE = 0.03                                   # poteau carré
PROFIL = [(-0.020, -0.012), (0.020, -0.012), (0.020, -0.005), (0.012, 0.0), (-0.012, 0.0), (-0.020, -0.005)]     # main courante, le dessus à 0
PREFIXE = "fer_"
VERSION = 1


def presets(gdl):
    """Types du garde-corps : {« fer_<modèle> »: réglages de départ}."""
    base = {"poteau": gdl + POTEAU, "main_courante": gdl + MAIN, "panneau": gdl + MOTIF, "panneau_retrait": 0.012, "panneau_bas": 0.08, "nb_lisses": 0}
    return dict((PREFIXE + m, dict(base, **E.depart(m))) for m, _n in E.NOMS)


def champs():
    """L'onglet « Motif » de la fenêtre."""
    P, d = core.P, E.depart("simple")
    c = lambda n, lab, o: P(n, lab, "choice", d[n], options=o)
    return [c("fer_modele", u"Modèle", E.NOMS), P("fer_autres", u"Désigner d'autres courbes (après OK)", "bool", 0),
            P("fer_aide", u"Dessinez un module, debout ou à plat : sa largeur se répète, sa hauteur remplit la travée.", "title"),
            c("fer_rythme", u"Rythme", E.RYTHMES), P("fer_pas", u"Largeur d'un module, au plus près", "length", d["fer_pas"], 0.03, 1.5),
            P("fer_miroir", u"Un module sur deux en miroir", "bool", 1), c("fer_milieu", u"Au milieu", E.MILIEUX),
            c("fer_haut", u"Frise haute", E.FRISES), P("fer_h_haut", u"Hauteur de la frise haute", "length", d["fer_h_haut"], 0.04, 0.6),
            c("fer_bas", u"Frise basse", E.FRISES), P("fer_h_bas", u"Hauteur de la frise basse", "length", d["fer_h_bas"], 0.04, 0.6),
            c("fer_f", u"Fer", E.SECTIONS), P("fer_w", u"Grosseur du fer", "length", d["fer_w"], 0.006, 0.04),
            gdl_teintes.marquer(c("fer_teinte", u"Teinte du fer", [t[:2] for t in TEINTES]), TEINTES)]


def teinte(v):
    """Couleur du fer ; un garde-corps posé avant la 0.5.7 n'a pas ce réglage : noir."""
    return gdl_teintes.Table(dict((c, rgb) for c, _n, rgb in TEINTES), "laque").get(v.get("fer_teinte"), TEINTE)


def repeindre(geos, rgb):
    return [(g, rgb, kind) for g, _c, kind in geos]


# ----------------------------------------------------------------------------
# Pièces, en mètres : [(maillage, couleur, kind)]
# ----------------------------------------------------------------------------
def _reunir(morceaux):
    S, F_ = [], []
    for s, f in morceaux:
        n = len(S)
        F_ += [tuple(a + n for a in q) for q in f]
        S.extend(s)
    return [(gdl_tour_bloc._maillage(S, F_, TEINTE), TEINTE, "solid")]


def executer(nom, ctx, dims):
    """Pièce demandée par le garde-corps. ctx : {"r": réglages, "jeu": demi-poteau, "cintre": bool} pour un motif, {"ligne": [(x, y, z)]} pour
    une main courante ; dims : {"A": longueur, "ZZYZX": hauteur}."""
    ctx, dims = ctx if isinstance(ctx, dict) else {}, dims or {}
    if nom == POTEAU:
        h, c = float(dims.get("ZZYZX") or 1.0) - 0.012, COTE / 2.0
        S = [(x, y, z) for z in (0.0, h) for x, y in ((-c, -c), (c, -c), (c, c), (-c, c))]
        return _reunir([(S, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])])
    if nom == MAIN:
        return _reunir([main_courante(ctx.get("ligne") or [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])])
    r, jeu = ctx.get("r") or F.reglages("volutes_c", hauteur=float(dims.get("ZZYZX") or 0.9)), ctx.get("jeu", 0.0)
    L = float(dims.get("A") or 1.2) - 2 * jeu
    if L < 0.03:
        return []
    t = F.travee(r, L)
    if ctx.get("cintre"):
        F.subdiviser(t)
    return _reunir([([(x + jeu, y, z) for x, y, z in S], f) for S, f in F.mailler(t, "intermediaire")])


def main_courante(q):
    """Profil balayé le long d'une ligne, d'onglet aux angles : (sommets, faces) fermés, en quadrilatères."""
    ferme = len(q) > 3 and math.sqrt(sum((a - b) ** 2 for a, b in zip(q[0], q[-1]))) < 1e-6
    q = q[:-1] if ferme else q
    n, m, S, Fa = len(q), len(PROFIL), [], []

    def sens(a, b):
        x, y = b[0] - a[0], b[1] - a[1]
        l = math.hypot(x, y) or 1.0
        return x / l, y / l
    for i in range(n):
        u = sens(q[i - 1], q[i]) if i or ferme else sens(q[0], q[1])
        v = sens(q[i], q[(i + 1) % n]) if i < n - 1 or ferme else u
        nx, ny = -(u[1] + v[1]), u[0] + v[0]
        l = math.hypot(nx, ny)
        if l < 0.35:                         # demi-tour serré : pas d'onglet infini
            nx, ny, l = -v[1], v[0], 1.0
            g = 1.0
        else:
            g = 2.0 / l
        S += [(q[i][0] + nx / l * g * a, q[i][1] + ny / l * g * a, q[i][2] + b) for a, b in PROFIL]
    for i in range(n if ferme else n - 1):
        k = (i + 1) % n
        Fa += [(i * m + j, i * m + (j + 1) % m, k * m + (j + 1) % m, k * m + j) for j in range(m)]
    if not ferme:
        for b in (0, (n - 1) * m):
            g = [(b, b + 1, b + 2, b + 5), (b + 5, b + 2, b + 3, b + 4)]
            Fa += g if b else [tuple(reversed(x)) for x in g]
    if T.volume(S, Fa) < 0:
        Fa = [tuple(reversed(x)) for x in Fa]
    return S, Fa


def cintrer(geos, cintrage):
    """Pièces droites portées sur la courbe, sommet par sommet : les volutes gardent leur dessin, vues de face. La courbe n'est lue qu'une
    fois par abscisse : la surface où l'on cintre est verticale, seul z y change."""
    calcul, out, lus = natif.moteur("Calcul", 1), [], {}
    if not isinstance(cintrage.cible, rg.Surface):
        calcul = None
    for m, rgb, kind in geos:
        if calcul is not None:
            out.append((calcul.Cintrer(m, cintrage.cible, cintrage.longueur), rgb, kind))
            continue
        m = m.DuplicateMesh()
        for i, p in enumerate(m.Vertices.ToPoint3dArray()):
            x = min(cintrage.longueur, max(0.0, p.X))
            q = lus.get(x)
            if q is None:
                ok, q, d = cintrage.cible.Evaluate(x, 0.0, 1)
                l = math.hypot(d[0].X, d[0].Y) or 1.0
                q = lus[x] = q.X, q.Y, q.Z, d[0].X / l, d[0].Y / l
            y = p.Y
            m.Vertices.SetVertex(i, rg.Point3d(q[0] - y * q[4], q[1] + y * q[3], q[2] + p.Z))
        m.Normals.ComputeNormals()
        m.Compact()
        out.append((m, rgb, kind))
    return out


# ----------------------------------------------------------------------------
# « Mes courbes »
# ----------------------------------------------------------------------------
class Refus(Exception):
    pass


def lire_courbes(doc, courbes):
    """Courbes d'un module, à plat ou debout -> {"l", "h", "p"} en mètres. Lève Refus avec la raison."""
    k = core.unit_factor(doc)
    lignes = []
    for c in courbes:
        ok, pl = c.TryGetPolyline()
        if not ok:
            pc = c.ToPolyline(0.0008 * k, math.radians(8.0), 0.0, 0.0)
            pl = pc.ToPolyline() if pc is not None else []
        lignes.append([rg.Point3d(p.X / k, p.Y / k, p.Z / k) for p in pl])
    tous = [p for l in lignes for p in l]
    if len(tous) < 2:
        raise Refus(u"aucune courbe utilisable")
    dz = max(p.Z for p in tous) - min(p.Z for p in tous)
    if dz < 1e-3:                                                   # à plat : y est la hauteur
        q = [[(p.X, p.Y) for p in l] for l in lignes]
    else:
        a = tous[0]
        b = max(tous, key=lambda p: math.hypot(p.X - a.X, p.Y - a.Y))
        l = math.hypot(b.X - a.X, b.Y - a.Y)
        if l < 1e-3:
            raise Refus(u"les courbes tiennent sur une verticale : le module n'a pas de largeur")
        u = ((b.X - a.X) / l, (b.Y - a.Y) / l)
        if u[0] < -1e-9 or (abs(u[0]) < 1e-9 and u[1] < 0):
            u = (-u[0], -u[1])
        if max(abs(-(p.X - a.X) * u[1] + (p.Y - a.Y) * u[0]) for p in tous) > 2e-3:
            raise Refus(u"les courbes ne sont pas dans un même plan, à plat ou debout")
        q = [[((p.X - a.X) * u[0] + (p.Y - a.Y) * u[1], p.Z) for p in l] for l in lignes]
    x0, x1 = min(p[0] for l in q for p in l), max(p[0] for l in q for p in l)
    z0, z1 = min(p[1] for l in q for p in l), max(p[1] for l in q for p in l)
    if x1 - x0 < 0.01 or z1 - z0 < 0.01:
        raise Refus(u"le module fait moins d'un centimètre de large ou de haut")
    if sum(len(l) for l in q) > 3000:
        raise Refus(u"trop de points : simplifiez les courbes")
    return {"l": round(x1 - x0, 5), "h": round(z1 - z0, 5), "p": [[[round(x - x0, 5), round(z - z0, 5)] for x, z in l] for l in q if len(l) > 1]}


def designer(doc):
    """Demande les courbes du module ; None si l'utilisateur renonce ou si elles ne conviennent pas (la raison est dite)."""
    ids = rs.GetObjects(u"Courbes d'un module du motif, dessinées debout ou à plat", rs.filter.curve, preselect=False)
    if not ids:
        return None
    try:
        return lire_courbes(doc, [rs.coercecurve(i) for i in ids])
    except Refus as ex:
        rs.MessageBox(u"Motif : %s." % ex, 0, "Curiosity")
        return None
