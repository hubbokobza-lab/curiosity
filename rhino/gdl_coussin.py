# -*- coding: utf-8 -*-
"""Générateur de coussins : une ou plusieurs formes planes (surface, courbe fermée), puis l'élément qui les reçoit.

Chaque forme est doublée, cousue au bord et gonflée, puis le coussin tombe sur l'élément désigné et s'y fige. Le calcul est dans
coussin_plan.py (Python pur, moteur : tissu.py) ; ici, la lecture du dessin, la file d'attente (un coussin après l'autre), les blocs,
la fenêtre et la reprise. Un coussin posé est un bloc : dessus, dessous, passepoil, boutons. Ses réglages, son contour, son plan et
ses supports sont dans son texte utilisateur : il ne se recalcule que sur demande, ou si sa forme de départ change (gdl_lien.py).

    creer(fiche, sources=None, values=None, supports=None)   pose ; supports : identifiants, SOL ou SANS
    modifier(oid)                                            options des coussins sélectionnés
    recalculer(doc, objets)                                  refait des coussins, du plus ancien au plus récent
Voir docs/generateur-coussins.md. Rhino 8 et 9 ; syntaxe lisible par IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import hashlib
import json
import math
import time
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_core as core
import gdl_lien
import gdl_matieres as GM
import gdl_quads
import tissu
import coussin_plan as PL

ID = "COUSSIN"
PREFIX = ID + ":"
CATEGORIE = u"Coussins"
VERSION = "coussin1"
SOL, SANS = "sol", "sans"
AVANT, APRES = 0.35, 0.8         # ce qu'on lit du support autour du coussin (m), et au-dessus
DESSOUS = 3.2                    # et au-dessous
LIBRE = "libre"

ETOFFES = [("lin", u"Lin", GM.LIN), ("toile", u"Toile écrue", GM.TOILE_ECRUE), ("sable", u"Toile sable", GM.TOILE_SABLE),
           ("laine", u"Laine claire", GM.LAINE), ("bouclette", u"Bouclette", GM.TISSU), ("gris", u"Tissu gris", GM.TISSU_GRIS),
           ("anthracite", u"Laine anthracite", GM.TISSU_ANTHRACITE), ("feutre", u"Feutre blanc", GM.FEUTRE),
           ("ocre", u"Velours ocre", GM.VELOURS), ("taupe", u"Velours taupe", GM.VELOURS_TAUPE), ("cuir", u"Cuir patiné", GM.CUIR),
           ("cuir_noir", u"Cuir noir", GM.CUIR_NOIR), ("peau", u"Peau de mouton", GM.PEAU), (LIBRE, u"Couleur unie, au choix", None)]
PAREIL = "pareil"
FINESSES = [("legere", u"Légère (1 000 faces, 2 s par coussin)"), ("moyenne", u"Moyenne (2 700 faces, 6 s par coussin)"), ("fine", u"Fine (8 300 faces, 10 s par coussin)")]
BOUTONS = [("aucun", u"Aucun"), ("centre", u"Un bouton au centre"), ("capiton", u"Capiton : boutons en quinconce")]
PRESETS = {
    u"Décor": {},
    u"À passepoil": {"passepoil": 1, "tissu_dessus": "ocre", "tissu_passepoil": "anthracite", "plis_couture": 25},
    u"À bouton": {"bouton": "centre", "tissu_dessus": "taupe", "epaisseur": 0.14},
    u"Galette capitonnée": {"bouton": "capiton", "epaisseur": 0.09, "fermete": 75, "passepoil": 1, "tissu_dessus": "gris", "plis_coin": 0, "plis_couture": 30},
}
ORDRE_PRESETS = (u"Décor", u"À passepoil", u"À bouton", u"Galette capitonnée")
MATIERES = ("tissu_dessus", "couleur_dessus", "tissu_dessous", "couleur_dessous", "tissu_passepoil", "couleur_passepoil")
CALCUL = ("gonflage", "fermete", "epaisseur", "plis_couture", "plis_coin", "bouton", "finesse", "passepoil", "graine")


class Refus(gdl_lien.Refus):
    """Message en français, avec la cause."""


class Arret(Exception):
    """L'utilisateur a appuyé sur Échap."""


# ----------------------------------------------------------------------------
# Fiche
# ----------------------------------------------------------------------------
def _tabs():
    P, av = core.P, core.avance
    matieres = [(c, l) for c, l, _r in ETOFFES]
    return [
        (u"Coussin", [
            P("gonflage", u"Gonflage (%)", "int", 80, 10, 100),
            P("epaisseur", u"Épaisseur maximale", "length", 0.15, 0.03, 0.45),
            P("fermete", u"Fermeté (%)", "int", 50, 0, 100),
            P("bouton", u"Boutons", "choice", "aucun", options=BOUTONS),
            P("passepoil", u"Passepoil sur la couture", "bool", 0),
            P("finesse", u"Finesse du calcul", "choice", "moyenne", options=FINESSES),
        ]),
        (u"Plis", [
            P("plis_couture", u"Fronces le long de la couture (%)", "int", 50, 0, 100),
            P("plis_coin", u"Plis dans les coins (%)", "int", 20, 0, 100),
            P("graine", u"Tirage n° (change le dessin des plis)", "int", 1, 1, 9999),
        ]),
        (u"Matières", [
            P("tissu_dessus", u"Dessus", "choice", "lin", options=matieres),
            P("couleur_dessus", u"Couleur du dessus (couleur unie)", "color", [150, 72, 48]),
            P("tissu_dessous", u"Dessous", "choice", PAREIL, options=[(PAREIL, u"Comme le dessus")] + matieres),
            P("couleur_dessous", u"Couleur du dessous (couleur unie)", "color", [190, 180, 165]),
            P("tissu_passepoil", u"Passepoil et boutons", "choice", PAREIL, options=[(PAREIL, u"Comme le dessus")] + matieres),
            P("couleur_passepoil", u"Couleur du passepoil (couleur unie)", "color", [60, 45, 38]),
        ]),
        (u"Pose", [
            P("cacher", u"Cacher les formes de départ", "bool", 1),
            P("recalculer", u"Refaire le calcul à la validation, même sans changement", "bool", 0),
        ]),
    ]


def _sans_effet(v):
    """Réglages que la fenêtre replie."""
    out = set("couleur_" + q for q in ("dessus", "dessous", "passepoil") if v.get("tissu_" + q) != LIBRE)
    if not v.get("passepoil") and v.get("bouton") == "aucun":
        out |= set(("tissu_passepoil", "couleur_passepoil"))
    return out


def spec(preset=None):
    tabs = _tabs()
    base = PRESETS.get(preset or u"", {})
    for _t, ps in tabs:
        for p in ps:
            p.default = base.get(p.name, p.default)
    return {"id": ID, "name": u"Coussin" + (u" : " + preset if preset else u""), "dialog_title": u"Options du coussin", "general": [], "tabs": tabs,
            "constrain": lambda v, changed="": dict(v), "build": build, "creer": creer, "version": VERSION,
            "habillage": lambda s: {"sans_effet": _sans_effet},
            "meta": {"source": u"Générateur de coussins de Curiosity"}}


def spec_lien(_values):
    return spec()


def familles():
    return {CATEGORIE: {u"Coussins": [(n, PREFIX + n, None, "Essentiel", "Curiosity") for n in ORDRE_PRESETS]}}


def _couleur(v, cle):
    """Couleur, donc matériau, d'une face."""
    code = v.get("tissu_" + cle) or PAREIL
    if code == PAREIL:
        return _couleur(v, "dessus") if cle != "dessus" else GM.LIN
    rgb = next((r for c, _l, r in ETOFFES if c == code), None)
    if rgb is not None:
        return rgb
    rgb = tuple(max(0, min(255, int(q))) for q in (v.get("couleur_" + cle) or (150, 72, 48)))
    while rgb in GM.MATERIAUX and not GM.MATERIAUX[rgb][0].startswith(u"Étoffe "):      # déjà un bois, un métal : un cran à côté
        rgb = rgb[:2] + (rgb[2] + 1 if rgb[2] < 255 else 248,)
    GM.MATERIAUX.setdefault(rgb, (u"Étoffe %02X%02X%02X" % rgb, 0.0, 0.9, 1.0, 0.0))
    return rgb


# ----------------------------------------------------------------------------
# Lecture du dessin : formes et supports
# ----------------------------------------------------------------------------
def lire_forme(doc, geo):
    """Surface plane ou courbe fermée plane -> (contour en mètres, repère en mètres, avis). Lève Refus."""
    k, tol = core.unit_factor(doc), max(doc.ModelAbsoluteTolerance, 1e-4 * core.unit_factor(doc))
    avis = None
    if isinstance(geo, rg.Extrusion):
        geo = geo.ToBrep()
    if isinstance(geo, rg.Surface):
        geo = geo.ToBrep()
    if isinstance(geo, rg.Brep):
        if geo.Faces.Count != 1:
            raise Refus(u"un volume a plusieurs faces : dessiner la forme du coussin, ou en extraire une face")
        f = geo.Faces[0]
        if not f.IsPlanar(tol):
            raise Refus(u"la surface n'est pas plane")
        if f.Loops.Count > 1:
            avis = u"les trous de la surface sont ignorés"
        c = f.OuterLoop.To3dCurve()
    elif isinstance(geo, rg.Curve):
        c = geo
    else:
        raise Refus(u"il faut une surface plane ou une courbe fermée")
    if not c.IsClosed:
        raise Refus(u"la courbe n'est pas fermée")
    ok, plan = c.TryGetPlane(tol)
    if not ok:
        raise Refus(u"la courbe n'est pas plane")
    pts = []
    for s in (c.DuplicateSegments() or [c]):
        if s.IsLinear(tol):
            pts.append(s.PointAtStart)
            continue
        ok, poly = s.TryGetPolyline()
        if ok:
            pts += list(poly)[:-1]
            continue
        n = max(12, min(160, int(math.ceil(s.GetLength() / (0.008 * k)))))
        T = s.DivideByCount(n, True)
        pts += [s.PointAt(t) for t in T][:n] if T else [s.PointAt(s.Domain.ParameterAt(i / float(n))) for i in range(n)]
    if len(pts) < 3:
        raise Refus(u"la forme n'a pas de surface")
    n = plan.ZAxis
    n.Unitize()
    if n.Z < -1e-6:
        n = -n
    u = rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, n)
    u = u if u.Length > 1e-3 else rg.Vector3d(1, 0, 0) - n * n.X
    u.Unitize()
    v = rg.Vector3d.CrossProduct(n, u)
    q = [(p.X, p.Y, p.Z) for p in pts]
    o = rg.Point3d(*[(min(p[i] for p in q) + max(p[i] for p in q)) / 2.0 for i in range(3)])
    o = plan.ClosestPoint(o)
    C = [(round((p - o) * u / k, 6), round((p - o) * v / k, 6)) for p in pts]
    contour = PL.Contour(C)          # lève PL.Refus : contour croisé…
    cote = math.sqrt(contour.aire)
    if cote < 0.08 or cote > 3.0:
        raise Refus(u"la forme mesure environ %.2f m de côté : un coussin en fait de 0,08 à 3" % cote)
    return C, ((o.X / k, o.Y / k, o.Z / k), (u.X, u.Y, u.Z), (v.X, v.Y, v.Z), (n.X, n.Y, n.Z)), avis


def _g(i):
    return gdl_lien._guid(str(i)) if i else None


def _obj(doc, i):
    g = _g(i)
    return doc.Objects.FindId(g) if g is not None else None


def refus(doc, geo):
    """Raison pour laquelle cette forme ne fait pas un coussin, ou None."""
    try:
        lire_forme(doc, geo)
    except (Refus, PL.Refus) as ex:
        return _dit(ex)
    return None


def _dit(ex):
    return ex.args[0] if ex.args else u"forme refusée"


def _empreinte(contour, repere):
    t = ";".join("%.5f,%.5f" % tuple(p) for p in contour) + "|" + ";".join("%.5f" % q for a in repere for q in a)
    return hashlib.md5(t.encode("utf-8")).hexdigest()


def _zone(taches):
    """Boîte (m) autour des coussins à calculer : le reste du dessin n'est pas lu."""
    q = []
    for v in taches:
        O, U, V, _n = v["repere"]
        q += [[O[i] + x * U[i] + y * V[i] for i in range(3)] for x, y in v["contour"]]
    return tuple(min(p[i] for p in q) - (AVANT if i < 2 else DESSOUS) for i in range(3)) + \
        tuple(max(p[i] for p in q) + (AVANT if i < 2 else APRES) for i in range(3))


def _touche(bb, zone, k):
    a, b = bb.Min, bb.Max
    return bb.IsValid and a.X <= zone[3] * k and b.X >= zone[0] * k and a.Y <= zone[4] * k and b.Y >= zone[1] * k \
        and a.Z <= zone[5] * k and b.Z >= zone[2] * k


def _triangles(m, xf, k):
    """(points en mètres, faces) d'un maillage placé."""
    c = list(m.Vertices.ToFloatArray())
    t = [[xf[i, j] for j in range(4)] for i in range(3)]
    P = []
    for i in range(0, len(c), 3):
        x, y, z = c[i], c[i + 1], c[i + 2]
        P.append(tuple((r[0] * x + r[1] * y + r[2] * z + r[3]) / k for r in t))
    q = list(m.Faces.ToIntArray(False))
    return P, [tuple(q[i:i + (3 if q[i + 2] == q[i + 3] else 4)]) for i in range(0, len(q), 4)]


def _reunis(lots):
    P, F = [], []
    for S, G in lots:
        n = len(P)
        P += S
        F += [tuple(i + n for i in f) for f in G]
    return P, F


def _maillages(o, xf, zone, k, out):
    """Ajoute à out les maillages d'un objet du dessin, blocs imbriqués compris. Une pièce hors de la zone n'est pas maillée."""
    g = o.Geometry
    if isinstance(o, rdo.InstanceObject):
        x = rg.Transform.Multiply(xf, o.InstanceXform)
        for q in o.InstanceDefinition.GetObjects() or []:
            _maillages(q, x, zone, k, out)
        return
    if not isinstance(g, (rg.Mesh, rg.Brep, rg.Extrusion, rg.Surface, rg.SubD)) or not _touche(g.GetBoundingBox(xf), zone, k):
        return
    if isinstance(g, rg.Mesh):
        out.append(_triangles(g, xf, k))
        return
    if isinstance(g, rg.SubD):
        g = g.ToBrep()
    elif not isinstance(g, rg.Brep):
        g = g.ToBrep()
    L = rg.Mesh.CreateFromBrep(g, rg.MeshingParameters.Default) if g is not None else None
    if L:
        out.append(_reunis([_triangles(m, xf, k) for m in L]))      # réunis : c'est ce qui dit si la pièce est un volume


def coussins(doc):
    """Coussins posés dans le document, cachés et verrouillés compris."""
    es = rdo.ObjectEnumeratorSettings()
    es.HiddenObjects = es.LockedObjects = True
    es.ObjectTypeFilter = rdo.ObjectType.InstanceReference
    return [o for o in doc.Objects.GetObjectList(es) if o.Attributes.GetUserString(core.USER_ID) == ID]


def _obstacle_coussin(o, zone, k):
    """Un coussin déjà posé : ses deux faces font un volume ; son passepoil et ses boutons ne comptent pas."""
    L = []
    for q in o.InstanceDefinition.GetObjects() or []:
        if q.Name in (u"Dessus", u"Dessous") and _touche(q.Geometry.GetBoundingBox(o.InstanceXform), zone, k):
            L.append(_triangles(q.Geometry, o.InstanceXform, k))
    return tissu.ContactMaillage([_reunis(L)], PL.PORTEE, zone) if L else None


class Supports(object):
    """Supports lus une fois pour toute la file, et coussins déjà là, du plus ancien au plus récent."""

    def __init__(self, doc, taches, a_refaire=()):
        self.doc, self.k, self.zone = doc, core.unit_factor(doc), _zone(taches)
        self.faits, self.lus = [], {}
        ids = set(str(i) for i in a_refaire)
        self.voisins = []
        for o in coussins(doc):
            if str(o.Id) not in ids:
                ob = _obstacle_coussin(o, self.zone, self.k)
                if ob is not None:
                    self.voisins.append((_reglages(o).get("ordre", 0), ob))

    def _lire(self, ids):
        cle = tuple(sorted(ids))
        if cle not in self.lus:
            out, bas = [], []
            for i in ids:
                o = _obj(self.doc, i)
                if o is None:
                    continue
                b = o.Geometry.GetBoundingBox(True)
                bas.append(b.Min.Z / self.k)
                if o.Attributes.GetUserString(core.USER_ID) != ID:      # un coussin désigné comme support est déjà parmi les voisins
                    _maillages(o, rg.Transform.Identity, self.zone, self.k, out)
            # le sol au pied du meuble : un coussin qui glisse ne tombe pas sans fin
            z = min(bas) if bas else 0.0
            x0, y0, x1, y1 = self.zone[0] - 2.0, self.zone[1] - 2.0, self.zone[3] + 2.0, self.zone[4] + 2.0
            self.lus[cle] = [tissu.ContactMaillage(out, PL.PORTEE, self.zone)] if out else []
            self.lus[cle].append(tissu.ContactMaillage([([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)])], PL.PORTEE))
        return self.lus[cle]

    def pour(self, v):
        """Ce que ce coussin rencontre : son support, et les coussins posés avant lui."""
        if v.get("supports") == SANS:
            return None
        ids = [] if v.get("supports") == SOL else [q[0] for q in v.get("supports") or []]
        L = self._lire(ids) + [ob for n, ob in self.voisins if n < v["ordre"]] + self.faits
        return tissu.Obstacles(L, _zone([v]))

    def ajouter(self, res):
        self.faits.append(tissu.ContactMaillage([(res["points"], res["dessus"] + res["dessous"])], PL.PORTEE))


def _boite(doc, i):
    """Empreinte rapide d'un support : sa boîte. Elle dit s'il a bougé ou changé de taille."""
    o = _obj(doc, i)
    if o is None:
        return None
    b = o.Geometry.GetBoundingBox(True)
    k = core.unit_factor(doc)
    return [round(q / k, 4) for p in (b.Min, b.Max) for q in (p.X, p.Y, p.Z)]


# ----------------------------------------------------------------------------
# Géométrie
# ----------------------------------------------------------------------------
def _maillage(P, F, k, UV=None):
    m, rang = rg.Mesh(), {}
    for f in F:
        for i in f:
            if i not in rang:
                rang[i] = len(rang)
    ordre = sorted(rang, key=rang.get)
    for i in ordre:
        m.Vertices.Add(P[i][0] * k, P[i][1] * k, P[i][2] * k)
    for f in F:
        m.Faces.AddFace(*[rang[i] for i in f])
    if UV:
        GM.coordonner(m, [UV[i] for i in ordre])
    m.Normals.ComputeNormals()
    return m


def _cote_image(rgb):
    return GM.TEXTURES.get(tuple(rgb), (None, 1.0))[1] or 1.0


def pieces(res, v, k):
    """[(nom, maillage, couleur)] d'un coussin calculé, origine au centre de sa forme de départ. Le tissu est coupé dans le droit
    fil : l'image suit le plus long côté droit, à l'échelle vraie, et passe à plat d'une couture à l'autre."""
    O = v["repere"][0]
    P = [tuple(p[i] - O[i] for i in range(3)) for p in res["points"]]
    cs, sn = math.cos(res["axe"]), math.sin(res["axe"])
    out = []
    for cle, nom in (("dessus", u"Dessus"), ("dessous", u"Dessous")):
        rgb = _couleur(v, cle)
        c = _cote_image(rgb)
        s = 1.0 if (cle == "dessus") == (res["sens"] > 0) else -1.0
        UV = [(s * (x * cs + y * sn) / c, (-x * sn + y * cs) / c) for x, y in res["plat"]]
        F = PL.quadrilateres(P, res["plat"], res[cle])
        out.append((nom, _maillage(P, F, k, UV), rgb))
    rgb = _couleur(v, "passepoil")
    if v.get("passepoil"):
        S, F = PL.passepoil(P, res["couture"], 0.004, 6)
        out.append((u"Passepoil", _maillage(S, F, k), rgb))
    B = PL.boutons_en_relief(res, PL.regler(_pour_calcul(v)))
    if B:
        out.append((u"Boutons", _maillage([tuple(p[i] - O[i] for i in range(3)) for p in B[0]], B[1], k), rgb))
    return out


def _definir(doc, L, v, cle):
    """Bloc d'un coussin : un par coussin, puisque chacun a sa forme."""
    nom = "%s_%s" % (ID, hashlib.md5((cle + json.dumps([v.get(q) for q in MATIERES]) + VERSION + gdl_quads.VERSION).encode("utf-8")).hexdigest()[:10])
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None and not d.IsDeleted:
        return d.Index
    geoms, attrs = [], []
    for piece, m, rgb in L:
        a = GM.habiller(doc, rdo.ObjectAttributes(), rgb)
        a.Name = piece
        geoms.append(m)
        attrs.append(a)
    return doc.InstanceDefinitions.Add(nom, u"Coussin", rg.Point3d.Origin, geoms, attrs)


_APERCU = {}


def build(values):
    """Aperçu de la fenêtre : le premier coussin, calculé gros et sans son support. Un seul calcul par jeu de réglages."""
    v = dict(values)
    C = v.get("contour") or [(-0.225, -0.225), (0.225, -0.225), (0.225, 0.225), (-0.225, 0.225)]
    v["repere"] = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    cle = json.dumps([[list(p) for p in C]] + [v.get(c) for c in CALCUL if c != "finesse"])
    if cle not in _APERCU:
        res = {}
        for _a in PL.calculer(C, v["repere"], PL.regler(dict(_pour_calcul(v), finesse="apercu")), None, res):
            pass
        if len(_APERCU) > 20:
            _APERCU.clear()
        _APERCU[cle] = res
    return [(m, rgb, nom) for nom, m, rgb in pieces(_APERCU[cle], v, 1.0)]


def _pour_calcul(v):
    return dict((c, v[c]) for c in PL.DEFAUTS if v.get(c) is not None)


# ----------------------------------------------------------------------------
# File d'attente
# ----------------------------------------------------------------------------
class File(object):
    """Barre d'avancement et Échap. Un seul coussin se calcule à la fois ; chacun est montré dès qu'il est prêt."""

    def __init__(self, n):
        self.n, self.i, self.vu, self.barre = n, 0, -1, False

    def coussin(self):
        self.i += 1
        self.vu = -1
        self.fermer()
        try:
            Rhino.UI.StatusBar.ShowProgressMeter(0, 100, u"Coussin %d sur %d (Échap : arrêter)" % (self.i, self.n), True, True)
            self.barre = True
        except Exception:
            pass

    def avance(self, part):
        p = int(100 * part)
        if p != self.vu and self.barre:
            self.vu = p
            Rhino.UI.StatusBar.UpdateProgressMeter(p, True)
        try:
            stop = sc.escape_test(False, True)
        except Exception:
            stop = False
        if stop:
            raise Arret()

    def fermer(self):
        if self.barre:
            Rhino.UI.StatusBar.HideProgressMeter()
            self.barre = False


def calculer(v, supports, file_=None):
    """Résultat du calcul d'un coussin. Lève PL.Refus ou Arret."""
    res = {}
    ob = supports.pour(v) if supports is not None else None
    for part, _message in PL.calculer([tuple(p) for p in v["contour"]], [tuple(q) for q in v["repere"]], PL.regler(_pour_calcul(v)), ob, res):
        if file_ is not None:
            file_.avance(part)
    return res


def _transf(v, k):
    O = v["repere"][0]
    return rg.Transform.Translation(O[0] * k, O[1] * k, O[2] * k)


def _etiqueter(doc, attr, v, source=None):
    garde = dict((c, q) for c, q in v.items() if c not in ("recalculer", "modulation", "source"))
    core._tag(attr, spec(), garde)
    if source:
        attr.SetUserString(gdl_lien.CLE_COURBE, str(source))
        attr.SetUserString(gdl_lien.CLE_EMPREINTE, v["empreinte"])
        gdl_lien._indexer(doc, source)
    if isinstance(v.get("supports"), list):        # le plugin signale aussi le meuble qui bouge (suivre_supports)
        for i, _b in v["supports"]:
            gdl_lien._indexer(doc, i)
    return attr


def executer(doc, taches, bavard=True):
    """Calcule et pose les coussins l'un après l'autre. taches : réglages complets, avec « source » et, pour un coussin à refaire,
    « objet ». Rend {"faits": [id], "sources": [leur forme de départ], "refus": [message], "arret": bool, "secondes": durée}."""
    k, t0 = core.unit_factor(doc), time.time()
    out = {"faits": [], "sources": [], "refus": [], "arret": False}
    objets = [v.pop("objet", None) for v in taches]
    supports = Supports(doc, taches, [o.Id for o in objets if o is not None])
    f = File(len(taches))
    try:
        for v, obj in zip(taches, objets):
            f.coussin()
            source = v.pop("source", None)
            t = time.time()
            try:
                res = calculer(v, supports, f)
            except PL.Refus as ex:
                out["refus"].append(_dit(ex))
                continue
            except Arret:
                out["arret"] = True
                break
            supports.ajouter(res)
            P = res["points"]
            cle = hashlib.md5(repr([tuple(round(q, 6) for q in p) for p in P[::7]]).encode("utf-8")).hexdigest() + "%s" % bool(v.get("passepoil"))
            idx = _definir(doc, pieces(res, v, k), v, cle)
            if obj is None:
                oid = gdl_lien.poser(doc, idx, _transf(v, k), _etiqueter(doc, rdo.ObjectAttributes(), v, source))
            else:
                oid = _remplacer(doc, obj, idx, _transf(v, k), _etiqueter(doc, obj.Attributes.Duplicate(), v, source))
            out["faits"].append(oid)
            out["sources"].append(source)
            if bavard:
                faces = sum(g.Geometry.Faces.Count for g in doc.InstanceDefinitions[idx].GetObjects())
                Rhino.RhinoApp.WriteLine(u"Coussin %d sur %d : %d faces, %.1f s%s" % (f.i, f.n, faces, time.time() - t, u" ; " + res["avis"] if res.get("avis") else u""))
            doc.Views.Redraw()
            Rhino.RhinoApp.Wait()
    finally:
        f.fermer()
    out["secondes"] = time.time() - t0
    return out


def _remplacer(doc, obj, idx, xf, attr):
    ancien = obj.InstanceDefinition
    oid = gdl_lien._remplacer(doc, obj, idx, xf, attr)
    if ancien is not None and ancien.Index != idx:
        core.effacer_bloc(doc, ancien, ID)
    return oid


def _annoncer(r, prevus):
    if r["arret"]:
        Rhino.RhinoApp.WriteLine(u"Curiosity : arrêté ; %d coussin(s) sur %d terminés et gardés." % (len(r["faits"]), prevus))
    for m in sorted(set(r["refus"])):
        Rhino.RhinoApp.WriteLine(u"Curiosity : coussin impossible, %s." % m)


# ----------------------------------------------------------------------------
# Pose
# ----------------------------------------------------------------------------
def _est_forme(o):
    g = o.Geometry
    if isinstance(g, rg.Curve):
        return g.IsClosed
    if isinstance(g, rg.Extrusion):
        g = g.ToBrep()
    return isinstance(g, rg.Surface) or isinstance(g, rg.Brep) and g.Faces.Count == 1


def _designer(invite, filtre, options=()):
    """([objets], None), ([], option) ou (None, None) si la commande est annulée ; Entrée rend la première option."""
    go = Rhino.Input.Custom.GetObject()
    go.SetCommandPrompt(invite)
    if filtre is not None:
        go.SetCustomGeometryFilter(lambda o, g, c: filtre(o))
    go.SubObjectSelect = False
    go.GroupSelect = True
    go.EnablePreSelect(False, True)
    go.AcceptNothing(bool(options))
    rangs = dict((go.AddOption(en, fr), code) for code, en, fr in options)
    r = go.GetMultiple(1, 0)
    if r == Rhino.Input.GetResult.Object:
        return [go.Object(i).Object() for i in range(go.ObjectCount)], None
    if r == Rhino.Input.GetResult.Option:
        return [], rangs.get(go.OptionIndex())
    if r == Rhino.Input.GetResult.Nothing and options:
        return [], options[0][0]
    return None, None


def _objets(doc, ids):
    ids = ids if isinstance(ids, (list, tuple)) else [ids]
    L = [doc.Objects.FindId(rs.coerceguid(i)) for i in ids]
    return [o for o in L if o is not None]


def taches_de(doc, formes, supports, values):
    """(réglages complets de chaque coussin, du plus bas au plus haut, [refus]) ; supports : [objets], SOL ou SANS."""
    out, ko = [], []
    if supports not in (SOL, SANS):
        supports = [[str(o.Id), _boite(doc, o.Id)] for o in supports] or SOL
    ordre = max([_reglages(o).get("ordre", 0) for o in coussins(doc)] or [0])
    L = []
    for i, o in enumerate(formes):
        try:
            C, R, avis = lire_forme(doc, o.Geometry)
        except (Refus, PL.Refus) as ex:
            ko.append(_dit(ex))
            continue
        if avis:
            Rhino.RhinoApp.WriteLine(u"Curiosity : %s." % avis)
        L.append((round(R[0][2], 4), i, C, R, o.Id))
    for rang, (_z, i, C, R, oid) in enumerate(sorted(L, key=lambda q: q[:2])):
        out.append(dict(values, contour=C, repere=R, supports=supports, places=_places(doc, supports), ordre=ordre + 1 + rang, graine=int(values.get("graine") or 1) + i,
                        empreinte=_empreinte(C, R), ecart=None, source=str(oid)))
    return out, ko


def creer(spec_, sources=None, values=None, supports=None):
    """Pose : formes planes (sélectionnées ou désignées), élément qui les reçoit, options, puis calcul un à un.
    Rend l'identifiant du coussin, ou la liste s'il y en a plusieurs."""
    doc = sc.doc
    if sources is None:
        choisis = [doc.Objects.FindId(rs.coerceguid(i)) for i in rs.SelectedObjects() or []]
        formes = [o for o in choisis if _est_forme(o)]
        autres = [o for o in choisis if not _est_forme(o)]
        if formes and autres and supports is None:       # sélectionnés avec les formes : ce sont les supports
            supports = autres
        if not formes:
            formes, _o = _designer(u"Formes des coussins : surfaces planes ou courbes fermées", _est_forme)
            if not formes:
                return None
    else:
        formes = _objets(doc, sources)
    if supports is None:
        doc.Objects.UnselectAll()
        pris = set(str(o.Id) for o in formes)
        L, option = _designer(u"Élément qui reçoit les coussins (Entrée : le sol, à z = 0)", lambda o: str(o.Id) not in pris,
                              ((SOL, "Sol", "Sol"), (SANS, "SansSupport", "SansSupport")))
        if L is None:
            return None
        supports = L or option
    elif supports not in (SOL, SANS):
        supports = _objets(doc, supports) if not isinstance(supports[0], rdo.RhinoObject) else list(supports)
    base = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    prets, ko = taches_de(doc, formes, supports, base)
    if not prets:
        rs.MessageBox(u"Aucun coussin possible : %s.\nRien n'a été posé." % u" ; ".join(sorted(set(ko))), 0, u"Coussins")
        return None
    v = core.ask_options(spec_, dict(base, contour=prets[0]["contour"]), doc)
    if v is None or v == core.SWAP:
        return None
    regles = dict((c, q) for c, q in v.items() if c not in ("contour", "graine"))
    for i, t in enumerate(prets):
        t.update(regles)
        t["graine"] = t["graine"] - int(base.get("graine") or 1) + int(v.get("graine") or 1)
    r = executer(doc, prets)
    r["refus"] += ko
    _annoncer(r, len(prets))
    if not r["faits"]:
        return None
    if v.get("cacher"):
        for i in r["sources"]:
            doc.Objects.Hide(_g(i), True)
        Rhino.RhinoApp.WriteLine(u"Les formes de départ sont cachées (Afficher les objets : _Show). Modifiées, elles refont leur coussin.")
    doc.Views.Redraw()
    return r["faits"][0] if len(r["faits"]) == 1 else r["faits"]


# ----------------------------------------------------------------------------
# Reprise d'un coussin posé
# ----------------------------------------------------------------------------
def _reglages(obj):
    try:
        return json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")
    except ValueError:
        return {}


def _deplacement(obj, v, k):
    """Matrice (3 × 4, en mètres) dont l'objet a été déplacé depuis sa pose, ou None."""
    ok, inv = _transf(v, k).TryGetInverse()
    d = rg.Transform.Multiply(obj.InstanceXform, inv)
    M = [[d[i, j] / (k if j == 3 else 1.0) for j in range(4)] for i in range(3)]
    if all(abs(M[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(3) for j in range(4)):
        return None
    return M


def _composer(A, B):
    """A après B ; None : rien."""
    if A is None or B is None:
        return A or B
    B = [list(q) for q in B] + [[0.0, 0.0, 0.0, 1.0]]
    return [[sum(A[i][n] * B[n][j] for n in range(3)) + (A[i][3] if j == 3 else 0.0) for j in range(4)] for i in range(3)]


def _deplacer(M, C, R):
    """Contour et repère après un déplacement ; une mise à l'échelle change le contour."""
    if M is None:
        return C, R
    O, U, V, _n = R
    O = [sum(M[i][j] * O[j] for j in range(3)) + M[i][3] for i in range(3)]
    U, V = [[sum(M[i][j] * q[j] for j in range(3)) for i in range(3)] for q in (U, V)]
    a, b = [math.sqrt(sum(c * c for c in q)) for q in (U, V)]
    if a < 1e-6 or b < 1e-6 or abs(sum(x * y for x, y in zip(U, V))) > 1e-3 * a * b:
        raise Refus(u"le coussin a été déformé de travers : annuler la déformation, ou reposer le coussin")
    U, V = [c / a for c in U], [c / b for c in V]
    N = [U[(i + 1) % 3] * V[(i + 2) % 3] - U[(i + 2) % 3] * V[(i + 1) % 3] for i in range(3)]
    return [(x * a, y * b) for x, y in C], (O, U, V, N)


def _inverse(M):
    """Inverse d'une matrice 3 × 4 (None : rien), ou None si elle écrase tout."""
    if M is None:
        return None
    c = [[M[(j + 1) % 3][(i + 1) % 3] * M[(j + 2) % 3][(i + 2) % 3] - M[(j + 1) % 3][(i + 2) % 3] * M[(j + 2) % 3][(i + 1) % 3] for j in range(3)] for i in range(3)]
    det = sum(M[0][i] * c[i][0] for i in range(3))
    if abs(det) < 1e-12:
        return None
    I = [[q / det for q in r] for r in c]
    return [r + [-sum(r[n] * M[n][3] for n in range(3))] for r in I]


def _place(M, p):
    return p if M is None else tuple(sum(M[i][j] * p[j] for j in range(3)) + M[i][3] for i in range(3))


def _points(C, R):
    O, U, V, _n = R
    return [tuple(O[i] + x * U[i] + y * V[i] for i in range(3)) for x, y in C]


def _ecart_max(P, Q):
    return max(math.sqrt(sum((a - b) ** 2 for a, b in zip(p, q))) for p, q in zip(P, Q))


def _sur_contour(P, Q, tol):
    """Tous les points de P sont-ils sur la ligne fermée Q ?"""
    for p in P:
        for a, b in zip(Q, Q[1:] + Q[:1]):
            u, w = [b[i] - a[i] for i in range(3)], [p[i] - a[i] for i in range(3)]
            t = max(0.0, min(1.0, sum(x * y for x, y in zip(u, w)) / (sum(x * x for x in u) or 1.0)))
            if sum((w[i] - t * u[i]) ** 2 for i in range(3)) < tol * tol:
                break
        else:
            return False
    return True


def _repere_de(P, i, j):
    """Repère droit porté par trois points : le premier, et les rangs i et j."""
    u = [b - a for a, b in zip(P[0], P[i])]
    w = [b - a for a, b in zip(P[0], P[j])]
    n = [u[(q + 1) % 3] * w[(q + 2) % 3] - u[(q + 2) % 3] * w[(q + 1) % 3] for q in range(3)]
    lu, ln = [math.sqrt(sum(c * c for c in q)) for q in (u, n)]
    if lu < 1e-9 or ln < 1e-12:
        return None
    u, n = [c / lu for c in u], [c / ln for c in n]
    v = [n[(q + 1) % 3] * u[(q + 2) % 3] - n[(q + 2) % 3] * u[(q + 1) % 3] for q in range(3)]
    return [[u[q], v[q], n[q], P[0][q]] for q in range(3)]


def _mouvement(A, B):
    """Déplacement ou rotation (3 × 4) qui amène les points A sur les points B, ou None : la forme a été retouchée."""
    if len(A) != len(B):
        return None
    loin = lambda i: sum((p - q) ** 2 for p, q in zip(A[i], A[0]))
    i = max(range(len(A)), key=loin)
    u = [b - a for a, b in zip(A[0], A[i])]

    def cote(j):
        w = [b - a for a, b in zip(A[0], A[j])]
        return sum((u[(q + 1) % 3] * w[(q + 2) % 3] - u[(q + 2) % 3] * w[(q + 1) % 3]) ** 2 for q in range(3))

    j = max(range(len(A)), key=cote)
    a, b = _repere_de(A, i, j), _repere_de(B, i, j)
    if a is None or b is None:
        return None
    M = _composer(b, _inverse(a))
    return M if _ecart_max([_place(M, p) for p in A], B) < 1e-4 else None


def _ecart(v, d, C, R):
    """Écart du coussin à sa forme (C, R), qui a changé. d : ce dont le coussin a bougé depuis son dernier calcul. Déplacés ensemble, l'écart ne
    change pas ; le compter de nouveau l'enverrait deux fois trop loin."""
    E = v.get("ecart")
    if d is None:
        return E
    P, I = _points(v["contour"], v["repere"]), _inverse(E)
    avant, neuf = [_place(I, p) for p in P], _points(C, R)
    if _sur_contour([_place(d, p) for p in avant], neuf, 0.002):
        F = d                               # le même geste, agrandissement compris
        if E is None:
            return None
    else:
        F = _mouvement(avant, neuf)
        # la forme et le coussin ont bougé chacun de leur côté : ensemble si le coussin est plus près de là où sa forme l'aurait mené que de son ancienne place
        ici = [_place(d, p) for p in P]
        if F is None or _ecart_max(ici, [_place(F, p) for p in P]) >= _ecart_max(ici, P):
            return _composer(d, E)
    return _composer(_composer(d, E), _inverse(F))


def _relire(doc, obj):
    """(réglages à jour de la place, de la forme de départ et des supports, changé ?)"""
    v, k = _reglages(obj), core.unit_factor(doc)
    d = _deplacement(obj, v, k)
    change = d is not None
    src = _obj(doc, obj.Attributes.GetUserString(gdl_lien.CLE_COURBE))
    C, R, _avis = lire_forme(doc, src.Geometry) if src is not None else (None, None, None)
    e = _empreinte(C, R) if src is not None else v.get("empreinte")
    if e != v.get("empreinte"):
        ecart, change = _ecart(v, d, C, R), True
        v["contour"], v["repere"] = _deplacer(ecart, C, R)
        v["empreinte"], v["ecart"] = e, ecart
    else:
        d = _avec_support(v, d, _port(doc, v)[0])
        if d is not None:
            change = True
            v["contour"], v["repere"] = _deplacer(d, v["contour"], v["repere"])
            v["ecart"] = _composer(d, v.get("ecart"))
    if isinstance(v.get("supports"), list):
        S = [[i, _boite(doc, i)] for i, _b in v["supports"]]
        if [q for q in S if q[1] is not None] != v["supports"]:
            change = True
        v["supports"] = [q for q in S if q[1] is not None] or SOL
        garde = v.get("places")
        v["places"] = dict((i, p) for i, p in _places(doc, v["supports"]).items() if garde is None or i in garde)
    return v, change


# ----------------------------------------------------------------------------
# Le meuble qui porte le coussin a bougé ou changé
# ----------------------------------------------------------------------------
def _place_support(doc, i):
    """De quoi reconnaître plus tard le mouvement d'un support, en mètres : place et boîte propre d'un bloc, avec les points de la courbe qu'il suit
    (une banquette tournée par sa courbe est refaite, pas tournée) ; quelques points d'un autre objet."""
    o, k = _obj(doc, i), core.unit_factor(doc)
    if o is None:
        return None
    pts = lambda L: [[round(c / k, 6) for c in p] for p in L]
    if not isinstance(o, rdo.InstanceObject):
        return {"pts": pts([(p.X, p.Y, p.Z) for p in gdl_lien._points(o.Geometry)[1]])}
    x, (ok, inv) = o.InstanceXform, o.InstanceXform.TryGetInverse()
    b = o.Geometry.GetBoundingBox(inv if ok else rg.Transform.Identity)
    out = {"xf": [[round(x[r, c] / (k if c == 3 else 1.0), 9) for c in range(4)] for r in range(3)], "boite": [round(c / k, 4) for p in (b.Min, b.Max) for c in (p.X, p.Y, p.Z)]}
    F = (gdl_lien._place(o) or {}).get("formes") or [None]
    if F[0]:
        out["courbe"] = pts(F[0][1])
    return out


def _places(doc, supports):
    return dict((i, _place_support(doc, i)) for i, _b in supports) if isinstance(supports, list) else {}


def _tourne_plan(A, B):
    """Déplacement, avec rotation autour de la verticale, qui amène les points A sur les points B, ou None."""
    if len(A) != len(B) or len(A) < 2:
        return None
    i = max(range(len(A)), key=lambda q: (A[q][0] - A[0][0]) ** 2 + (A[q][1] - A[0][1]) ** 2)
    u, w = [[P[i][c] - P[0][c] for c in (0, 1)] for P in (A, B)]
    a = math.atan2(w[1], w[0]) - math.atan2(u[1], u[0])
    c, s = math.cos(a), math.sin(a)
    M = [[c, -s, 0.0, B[0][0] - c * A[0][0] + s * A[0][1]], [s, c, 0.0, B[0][1] - s * A[0][0] - c * A[0][1]], [0.0, 0.0, 1.0, B[0][2] - A[0][2]]]
    return M if _ecart_max([_place(M, p) for p in A], B) < 1e-4 else None


IDENTITE = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]


def _immobile(M):
    return all(abs(M[i][j] - IDENTITE[i][j]) < 1e-5 for i in range(3) for j in range(4))


def _mouvement_support(avant, apres, b0, b1):
    """Mouvement (3 × 4, en mètres) d'un support entre deux relevés ; None : il a changé de forme. b0, b1 : ses boîtes, seules connues pour un
    coussin posé avant la 0.5.7 (un déplacement y est vu, pas une rotation)."""
    if not avant:
        d = [b1[i] - b0[i] for i in range(3)]
        return [IDENTITE[i][:3] + [d[i]] for i in range(3)] if all(abs(b1[i + 3] - b0[i + 3] - d[i]) < 1e-3 for i in range(3)) else None
    if "pts" in avant:
        if "pts" not in apres or len(avant["pts"]) != len(apres["pts"]):
            return None
        return IDENTITE if _ecart_max(avant["pts"], apres["pts"]) < 1e-5 else _mouvement(avant["pts"], apres["pts"])
    if "xf" not in apres:
        return None
    if max(abs(p - q) for p, q in zip(avant["boite"], apres["boite"])) < 2e-3:
        return _composer(apres["xf"], _inverse(avant["xf"]))
    return _tourne_plan(avant["courbe"], apres["courbe"]) if avant.get("courbe") and apres.get("courbe") else None


def _port(doc, v):
    """(mouvement de ce qui porte le coussin, ou None ; à recalculer ?). À recalculer : un meuble a changé de forme, ou seul l'un des supports a
    bougé. Un sol ou un mur redessiné n'y oblige pas : tous les coussins de la pièce seraient repris pour rien."""
    places, S = v.get("places"), v.get("supports")
    if not isinstance(S, list):
        return None, False
    P = _points(v["contour"], v["repere"])
    M, fixes, refaire = [], 0, False
    for i, b0 in S:
        b1 = _boite(doc, i)
        if b1 is None or (places is not None and i not in places):
            continue
        apres = _place_support(doc, i)
        m = _mouvement_support((places or {}).get(i), apres, b0, b1)
        if m is None:
            refaire = refaire or "xf" in apres
        elif _immobile(m):
            fixes += 1
        elif all(min(p[c] for p in P) < b0[c + 3] + 0.05 and max(p[c] for p in P) > b0[c] - 0.05 for c in (0, 1)):
            M.append(m)
    if not M:
        return None, refaire
    pareils = all(_ecart_max([_place(m, p) for p in P], [_place(M[0], p) for p in P]) < 0.002 for m in M)
    return M[0], refaire or bool(fixes) or not pareils


def _avec_support(v, d, M):
    """Mouvement à donner au coussin. d : ce dont on l'a déjà bougé à la main ; M : le mouvement du meuble. Bougés ensemble, il n'est pas porté deux
    fois : il est alors plus près de là où le meuble l'aurait mené que de son ancienne place (même règle que _ecart)."""
    if M is None or d is None:
        return M if d is None else d
    P = _points(v["contour"], v["repere"])
    ici = [_place(d, p) for p in P]
    return d if _ecart_max(ici, [_place(M, p) for p in P]) < _ecart_max(ici, P) else _composer(M, d)


def _d_aplomb(M):
    """Le mouvement garde-t-il la verticale et les dimensions ? La forme du coussin reste alors la même."""
    return (all(abs(M[2][c]) < 1e-6 and abs(M[c][2]) < 1e-6 for c in (0, 1)) and abs(M[2][2] - 1.0) < 1e-6
            and abs(M[0][0] * M[1][1] - M[0][1] * M[1][0] - 1.0) < 1e-6 and abs(M[0][0] ** 2 + M[1][0] ** 2 - 1.0) < 1e-6)


def _tourner(doc, obj, v, M):
    """Le bloc d'un coussin est rangé dans les axes du dessin : tourné avec son meuble, ses maillages sont tournés, sans calcul."""
    t, L = rg.Transform.Identity, []
    for i in (0, 1):
        for j in (0, 1):
            t[i, j] = M[i][j]
    for q in obj.InstanceDefinition.GetObjects():
        m = q.Geometry.Duplicate()
        m.Transform(t)
        L.append((q.Name, m, _couleur(v, {u"Dessus": "dessus", u"Dessous": "dessous"}.get(q.Name, "passepoil"))))
    return _definir(doc, L, v, obj.InstanceDefinition.Name + "%.6f %.6f" % (M[0][0], M[1][0]))


def suivre_supports(doc, bavard=True):
    """Coussins dont le meuble a bougé ou changé. Meuble déplacé ou tourné : ils partent avec lui, sans calcul. Meuble d'une autre forme : ils sont
    recalculés à leur place. Rend le bilan (même forme que prendre_lien)."""
    out, a_faire, k = {"regeneres": 0, "refus": []}, [], core.unit_factor(doc)
    L = [(v.get("ordre", 0), str(o.Id), o.Id, v) for o, v in ((o, _reglages(o)) for o in coussins(doc)) if isinstance(v.get("supports"), list)]
    for _n, _i, oid, v in sorted(L, key=lambda q: q[:2]):
        o = doc.Objects.FindId(oid)
        for i, _b in v["supports"]:
            if _obj(doc, i) is not None:
                gdl_lien._indexer(doc, i)            # coussin posé avant la 0.5.7
        M, refaire = _port(doc, v)
        if M is None and not refaire:
            continue
        d0 = _deplacement(o, v, k)
        d = _avec_support(v, d0, M)
        if refaire or (d is not None and not _d_aplomb(d)):
            a_faire.append(oid)
            continue
        src = _obj(doc, _source(o))
        if src is not None:
            try:
                C, R, _a = lire_forme(doc, src.Geometry)
                if _empreinte(C, R) != v.get("empreinte"):
                    continue                         # sa forme a changé aussi : prendre_lien s'en charge
            except (Refus, PL.Refus):
                pass
        v["contour"], v["repere"] = _deplacer(d, v["contour"], v["repere"])
        v["ecart"] = _composer(d, v.get("ecart"))
        v["supports"] = [[i, _boite(doc, i) or b] for i, b in v["supports"]]
        garde = v.get("places")
        v["places"] = dict((i, p) for i, p in _places(doc, v["supports"]).items() if p and (garde is None or i in garde))
        idx = o.InstanceDefinition.Index
        if abs(d[0][1]) > 1e-9 or d[0][0] < 0.0:
            idx = _tourner(doc, o, v, d)
        _remplacer(doc, o, idx, _transf(v, k), _etiqueter(doc, o.Attributes.Duplicate(), v, _source(o)))
        out["regeneres"] += int(d0 is None or d is not d0)
    if a_faire:
        r = recalculer(doc, [doc.Objects.FindId(i) for i in a_faire], None, bavard)
        _annoncer(r, len(a_faire))
        out["regeneres"] += len(r["faits"])
        out["refus"] += r["refus"]
    if out["regeneres"]:
        doc.Views.Redraw()
    return out


def support_remplace(doc, ancien, nouveau):
    """Le meuble a été refait sous un autre identifiant (ses options, un autre type) : ses coussins le suivent."""
    vieux, n = str(ancien).lower(), 0
    for o in list(coussins(doc)):
        v = _reglages(o)
        if not isinstance(v.get("supports"), list) or vieux not in [i.lower() for i, _b in v["supports"]]:
            continue
        v["supports"] = [[str(nouveau) if i.lower() == vieux else i, b] for i, b in v["supports"]]
        if v.get("places") is not None:
            v["places"] = dict((str(nouveau) if i.lower() == vieux else i, p) for i, p in v["places"].items())
        doc.Objects.ModifyAttributes(o.Id, _etiqueter(doc, o.Attributes.Duplicate(), v, _source(o)), True)
        n += 1
    return suivre_supports(doc) if n else None


def _supports_copies(doc, obj, v, mouvement):
    """Supports d'une copie : ceux qui ont été copiés avec elle ; à défaut le même meuble s'il est encore dessous ; sinon elle n'en suit plus."""
    if not isinstance(v.get("supports"), list):
        return
    eps, S, places = 0.001 * core.unit_factor(doc), [], {}
    b = _boite(doc, str(obj.Id))
    for i, boite in v["supports"]:
        o, j = _obj(doc, i), None
        if isinstance(o, rdo.InstanceObject):
            x = mouvement * o.InstanceXform
            j = next((q.Id for q in o.InstanceDefinition.GetReferences(0) or [] if q.Id != o.Id and not q.IsDeleted and gdl_lien._pareil(x, q.InstanceXform, eps)), None)
        elif o is not None:
            j = gdl_lien._jumelle(doc, gdl_lien._points(o.Geometry), mouvement, i)
        if j is not None:
            i, boite = str(j), _boite(doc, str(j))
        S.append([i, boite])
        if j is not None or o is not None and all(b[c] < boite[c + 3] + 0.05 and b[c + 3] > boite[c] - 0.05 for c in range(3)):
            places[i] = _place_support(doc, i)
    v["supports"], v["places"] = S, places


def separer_copie(doc, obj, mouvement, courbe):
    """Copie d'un coussin (gdl_lien.separer_copies) : posé comme s'il l'avait été d'après la forme copiée avec lui. Translation seulement."""
    v, k = _reglages(obj), core.unit_factor(doc)
    _supports_copies(doc, obj, v, mouvement)
    if courbe is None:
        doc.Objects.ModifyAttributes(obj.Id, _etiqueter(doc, obj.Attributes.Duplicate(), v), True)
        return True
    M = [[mouvement[i, j] / (k if j == 3 else 1.0) for j in range(4)] for i in range(3)]
    if any(abs(M[i][j] - (1.0 if i == j else 0.0)) > 1e-6 for i in range(3) for j in range(3)):
        return False
    try:
        C, R, _a = lire_forme(doc, _obj(doc, str(courbe)).Geometry)
    except (Refus, PL.Refus):
        return False
    v["contour"], v["repere"] = _deplacer(M, v["contour"], v["repere"])
    v["empreinte"] = _empreinte(C, R)
    doc.Objects.ModifyAttributes(obj.Id, _etiqueter(doc, obj.Attributes.Duplicate(), v, courbe), True)
    return True


def _source(obj):
    return obj.Attributes.GetUserString(gdl_lien.CLE_COURBE) or None


def recalculer(doc, objets, changes=None, bavard=True):
    """Refait ces coussins, dans l'ordre où ils ont été posés. changes : réglages nouveaux, les autres sont gardés."""
    T, ko = [], []
    for o in objets:
        try:
            v, _c = _relire(doc, o)
        except (Refus, PL.Refus) as ex:
            ko.append(_dit(ex))
            continue
        v.update(changes or {})
        T.append(dict(v, objet=o, source=_source(o)))
    if not T:
        return {"faits": [], "refus": ko, "arret": False, "secondes": 0.0}
    T.sort(key=lambda v: v.get("ordre", 0))
    r = executer(doc, T, bavard)
    r["refus"] += ko
    return r


def _rehabiller(doc, obj, v):
    """Matières seules : les maillages sont repris tels quels, sans calcul."""
    avant, L = _reglages(obj), []
    for q in obj.InstanceDefinition.GetObjects():
        m, cle = q.Geometry.Duplicate(), {u"Dessus": "dessus", u"Dessous": "dessous"}.get(q.Name, "passepoil")
        rgb = _couleur(v, cle)
        c = _cote_image(_couleur(avant, cle)) / _cote_image(rgb)
        if c != 1.0:
            for i in range(m.TextureCoordinates.Count):
                t = m.TextureCoordinates[i]
                m.TextureCoordinates.SetTextureCoordinate(i, rg.Point2f(t.X * c, t.Y * c))
        L.append((q.Name, m, rgb))
    idx = _definir(doc, L, v, obj.InstanceDefinition.Name)
    return _remplacer(doc, obj, idx, obj.InstanceXform, _etiqueter(doc, obj.Attributes.Duplicate(), v, _source(obj)))


def modifier(oid, choisir_type=None):
    """Options du coussin désigné ; ce qui est changé s'applique à tous les coussins sélectionnés."""
    doc = sc.doc
    obj = oid if isinstance(oid, rdo.RhinoObject) else doc.Objects.FindId(rs.coerceguid(oid))
    if obj is None:
        return None
    L = [obj] + [o for o in coussins(doc) if o.IsSelected(False) and o.Id != obj.Id]
    s = spec()
    base = dict(core.defaults_of(s["tabs"], s["general"]), **_reglages(obj))
    s, v, remplace = core.options_ou_type(s, dict(base, recalculer=0), doc, choisir_type)
    if v is None:
        return remplace
    noms = [p.name for _t, ps in s["tabs"] for p in ps if p.kind != "title"]
    changes = dict((n, v.get(n)) for n in noms if v.get(n) != base.get(n) and n != "recalculer")
    faits, a_calculer = [], []
    for o in L:
        try:
            _v, bouge = _relire(doc, o)
        except (Refus, PL.Refus) as ex:
            Rhino.RhinoApp.WriteLine(u"Curiosity : %s." % _dit(ex))
            continue
        if v.get("recalculer") or bouge or any(n in CALCUL for n in changes):
            a_calculer.append(o)
        elif any(n in MATIERES for n in changes):
            faits.append(_rehabiller(doc, o, dict(_reglages(o), **changes)))
        else:
            faits.append(o.Id)
    if a_calculer:
        r = recalculer(doc, a_calculer, changes)
        _annoncer(r, len(a_calculer))
        faits += r["faits"]
    if "cacher" in changes:
        for o in L:
            g = _g(_source(o))
            if g is not None:
                (doc.Objects.Hide if v["cacher"] else doc.Objects.Show)(g, True)
    for i in faits:
        rs.SelectObject(i)
    doc.Views.Redraw()
    return faits[0] if faits else None


def prendre_lien(doc, curve_ids=None):
    """Appelé par gdl_lien : refait les coussins dont la forme de départ a changé (curve_ids : seulement ceux-là)."""
    out, a_faire = {"ok": 0, "regeneres": 0, "refus": [], "orphelins": 0, "inconnus": 0}, []
    for o, lien in gdl_lien.objets_lies(doc, curve_ids):
        if o.Attributes.GetUserString(core.USER_ID) != ID:
            continue
        if not o.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE):
            out["inconnus"] += 1
            continue
        src = _obj(doc, lien)
        if src is None:
            out["orphelins"] += 1
            continue
        try:
            C, R, _a = lire_forme(doc, src.Geometry)
        except (Refus, PL.Refus) as ex:
            out["refus"].append(_dit(ex))
            continue
        if _empreinte(C, R) == _reglages(o).get("empreinte"):
            out["ok"] += 1
        else:
            a_faire.append(o)
    if a_faire:
        r = recalculer(doc, a_faire)
        _annoncer(r, len(a_faire))
        out["regeneres"] = len(r["faits"])
        out["refus"] += r["refus"]
    return out
