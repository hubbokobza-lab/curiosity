# -*- coding: utf-8 -*-
"""Cuisine posée le long d'un tracé (le mur) : générateur de Curiosity.

Comme un planificateur de cuisiniste : on dessine le linéaire, Curiosity pose des modules de
largeur standard (meubles bas, évier, plaques, lave-vaisselle, frigo en colonne), des meubles
d'angle dans les coins, des meubles hauts et une hotte, un plan de travail continu et une crédence.
Chaque module se remplace en un clic (fenêtre d'options, plan du linéaire) par un autre type,
par un objet Curiosity, par un bloc du modèle ou par une géométrie sélectionnée. Les objets
Archicad (Eléments de cuisine 27, Équipement ménager 27, Eviers 27) sont les valeurs par défaut.

Le calcul du linéaire est dans gdl_cuisine_plan (sans Rhino) ; la pose des blocs passe par
gdl_repartition, les fenêtres par gdl_fenetre. La cuisine est un seul bloc (objet Curiosity) :
le tracé et la disposition sont dans ses paramètres (GDL_PARAMS, mètres, relatifs au point
d'insertion).
"""
from __future__ import division, print_function, absolute_import
import copy
import json
import math
import os
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import Eto.Forms as ef
import Eto.Drawing as ed
import System
import gdl_core as core
import gdl_garde
from gdl_core import P
import gdl_lib
import gdl_maillage_leger
import gdl_scene
import gdl_repartition as R
import gdl_cuisine_plan as C
import cuisine_facades as CF
import cuisine_hottes as CH
import cuisine_ilot as CI
import cuisine_suivi as CS
import gdl_lien
from gdl_cuisine_dalle import dalle_biaise as _dalle_biaise
import gdl_matieres
import gdl_teintes as T
import gdl_modulation as M
import outils_habillage

ID = "CUISINE"
PREFIX = ID + ":"
CATEGORIE = "Cuisine"
G = R.GDL

# Composants proposés par rôle : (objet de la bibliothèque, libellé)
COMPOSANTS = {
    "bas": [("Meuble bas bloc 27", u"Meuble bas"), ("Meuble bas chanfrein 27", u"Meuble bas chanfrein")],
    "haut": [("Armoire murale bloc 27", u"Armoire murale"), ("Armoire murale chanfrein 27", u"Armoire murale chanfrein")],
    "colonne": [("Colonne bloc 27", u"Colonne"), ("Colonne chanfrein 27", u"Colonne chanfrein")],
    "angle_bas": [("Meuble bas angle en L 27", u"Meuble bas d'angle en L")],
    "angle_haut": [("Armoire murale angle en L 27", u"Armoire murale d'angle en L")],
    "evier": [(u"Evier à double bacs 27", u"Évier à deux bacs"), ("Evier Belfast 27", u"Évier Belfast")],
    "plaques": [("Table de cuisson encastrable 27", u"Plaques encastrables"),
                (u"Table de cuisson électrique 27", u"Plaques électriques")],
    "hotte": [("Hotte encastrable 27", u"Hotte encastrable")],
    "lave_vaisselle": [("Lave-vaisselle encastrable 27", u"Lave-vaisselle encastrable")],
    "frigo": [("Colonne bloc 27", u"Colonne (frigo intégré)"), (u"Réfrigérateur haut 27", u"Réfrigérateur"),
              (u"Réfrigérateur 2 portes 27", u"Réfrigérateur deux portes")],
}
DEFAUT = dict((r, G + c[0][0]) for r, c in COMPOSANTS.items())
ELECTROMENAGER = set(n for r in ("evier", "plaques", "hotte", "lave_vaisselle", "frigo")
                     for n, _l in COMPOSANTS[r] if not n.startswith("Colonne"))
LIBELLE_ROLE = {"bas": u"Meubles bas", "haut": u"Meubles hauts", "colonne": u"Colonnes",
                "angle_bas": u"Angles (bas)", "angle_haut": u"Angles (hauts)", "evier": u"Évier",
                "plaques": u"Plaques de cuisson", "hotte": u"Hotte", "lave_vaisselle": u"Lave-vaisselle",
                "frigo": u"Réfrigérateur"}
ROLES = ("bas", "haut", "colonne", "angle_bas", "angle_haut", "evier", "plaques", "hotte", "lave_vaisselle", "frigo")

# Meubles de cuisine d'Archicad : repère propre (dos sur le mur en y = 0, avant vers -Y, origine au
# coin arrière gauche), largeur réglée par corpusWidth, plan de travail intégré coupé (bCounter = 0).
MEUBLES = ("Meuble bas", "Colonne", "Armoire murale")

COUL_PLAN = (214, 206, 190)
COUL_FILEUSE = (236, 234, 228)
COUL_CREDENCE = (190, 196, 200)


def _meuble(nom):
    return any(nom.startswith(m) for m in MEUBLES)


def _angle(nom):
    return _meuble(nom) and " angle " in nom


# ----------------------------------------------------------------------------
# Composants GDL
# ----------------------------------------------------------------------------
def _empreinte():
    try:
        return [gdl_lib._EMPREINTE, os.path.getmtime(os.path.abspath(__file__))]
    except OSError:
        return None


# Géométrie des meubles déjà calculés, gardée d'une commande à l'autre tant que le code et la bibliothèque ne changent pas :
# rouvrir la fenêtre d'options redessine dix meubles, régénérer une cuisine en refait neuf. Copiée par qui la modifie.
_AVANT = globals().get("_EMPREINTE")
_EMPREINTE = _empreinte()
_CALCULES = globals().get("_CALCULES", {}) if _EMPREINTE is not None and _AVANT == _EMPREINTE else {}
GARDES = 80


def _run(nom, parametres=None):
    """Exécute un objet de la bibliothèque -> [(géométrie, couleur, kind)] en mètres. Ne pas modifier ces géométries."""
    lib = gdl_lib.library()
    cle = (lib, nom, repr(sorted((parametres or {}).items())))
    if cle not in _CALCULES:
        geos = _calculer(lib, nom, parametres)
        if not geos:
            return geos
        if len(_CALCULES) >= GARDES:
            _CALCULES.clear()
        _CALCULES[cle] = geos
    return list(_CALCULES[cle])


def _calculer(lib, nom, parametres):
    part = lib.find(nom)
    if part is None:
        print(u"Cuisine : objet « %s » introuvable dans la bibliothèque." % nom)
        return []
    from gdl.interp import Interpreter
    scene = Interpreter(lib).run_part(part, overrides=parametres or None)
    scene.shapes = [s for s in scene.shapes
                    if not (s.kind == "tube" and len(set(tuple(q[:3]) for q in s.params["path"][1:-1])) < 2)]
    geos, failed = gdl_scene.scene_to_geometry(scene)
    if failed or scene.report["errors"]:
        print(u"Cuisine %s : %d formes, non converties %s, erreurs %d"
              % (nom, len(scene.shapes), failed, len(scene.report["errors"])))
    return [g for g in geos if g[2] != "guide"]


# Façade des meubles bas et colonnes Archicad devant le caisson (corpusDepth) : 4,8 cm.
FACADE = 0.048


def _parametres(nom, largeur=None, cote_angle=None, profondeur=None):
    """Réglages imposés à un meuble de cuisine Archicad pour sa place dans le linéaire. La profondeur
    passe par corpusDepth (vérifié : 0,38 donne un meuble de 0,43 m, façade comprise) ; la hauteur
    n'est pas transmise : sans le script des paramètres d'Archicad, les façades ne la suivent pas."""
    if not _meuble(nom):
        # électroménager proposé : largeur A = celle de la case (sinon la hotte de 90 cm et l'évier de
        # 81 cm débordaient de leur case de 60 sur les voisins ; vérifié : A les met à la largeur)
        p = {"a": largeur} if largeur and nom in ELECTROMENAGER else {}
        if profondeur and nom.startswith("Hotte"):
            p["b"] = round(min(0.5, max(0.3, profondeur - 0.1)), 4)  # 0,50 m au-dessus de 0,60
        return p
    p = {"bcounter": 0}
    if profondeur and not _angle(nom) and not nom.startswith("Armoire murale"):
        p["corpusdepth"] = round(max(0.2, profondeur - FACADE), 4)
    if _angle(nom):
        if profondeur and not nom.startswith("Armoire murale"):
            # ailes du meuble d'angle bas : corpusDepthLeft/Right (0,58 pour 0,60 ; vérifié : 0,38 -> 0,38)
            q = round(max(0.2, profondeur - 0.02), 4)
            p.update({"corpusdepthleft": q, "corpusdepthright": q})
        if cote_angle:
            p.update({"corpuslengthleft": cote_angle, "corpuslengthright": cote_angle,
                      "cabinetlengthleft": cote_angle, "cabinetlengthright": cote_angle})
    elif largeur:
        p.update({"a": largeur, "corpuswidth": largeur, "cabinetwidth": largeur})
    return p


def _vignette(nom):
    return _run(nom, _parametres(nom, 0.6, 1.0))


# ----------------------------------------------------------------------------
# Tracé et disposition
# ----------------------------------------------------------------------------
def _reglages(values):
    f = lambda k, d: float(values.get(k) if values.get(k) is not None else d)
    r = {"H": f("hauteur_bas", 0.9), "ep": f("epaisseur", 0.04), "deb": f("debord", 0.02),
         "prof": f("profondeur", 0.6), "ecart": f("ecart_hauts", 0.6), "angle": f("cote_angle", 1.0)}
    if _module_vise(values, MOD_CUISINE):
        # réglages de toute la cuisine : la valeur du module au début du tracé (u = 0)
        for cle, param, lim in (("prof", "profondeur", (0.55, 0.9)), ("ep", "epaisseur", (0.01, 0.2))):
            v = M.valeur(values, MOD_CUISINE, param, 0.0, base=r[cle])
            r[cle] = round(M.garde_fou(param, float(v), lim), 4)
    return CF.reglages(values, r)


# ----------------------------------------------------------------------------
# Modulation (docs/modulation-interface.md) : réglages modulables, bornes et pas
# ----------------------------------------------------------------------------
MOD_MODULES = "modules"    # meubles bas de remplissage, élément par élément le long du tracé
MOD_HAUTS = "hauts"        # meubles hauts et hotte, élément par élément
MOD_CUISINE = "cuisine"    # réglages de toute la cuisine (valeur au début du tracé)


def cibles(values):
    """Ce que l'onglet Modulation propose de faire varier, avec bornes et pas par défaut. Pas la
    hauteur sous le plan de travail : les meubles Archicad la gardent à 90 cm."""
    return [
        (MOD_MODULES, u"Meubles bas de remplissage", [
            M.cible("largeur", u"Largeur", 0.30, 0.90, 0.15, unite="m")]),
        (MOD_HAUTS, u"Meubles hauts", [
            M.cible("ecart", u"Hauteur au-dessus du plan de travail", 0.45, 0.75, 0.05, unite="m")]),
        (MOD_CUISINE, u"Cuisine", [
            M.cible("profondeur", u"Profondeur", 0.55, 0.70, 0.05, unite="m"),
            M.cible("epaisseur", u"Épaisseur du plan de travail", 0.02, 0.06, 0.01, unite="m")]),
    ]


def _module_vise(values, role):
    """Vrai si la modulation est active et qu'un branchement vise ce rôle."""
    if not isinstance(values, dict) or not values.get("modulation"):
        return False
    mod = M.lire(values.get("modulation"))
    return bool(mod["actif"]) and any(l.get("role") == role for l in mod["liens"])


def _moduler_largeurs(values, pts, d, r):
    """Courses de meubles bas de remplissage redécoupées selon la modulation « Largeur »."""
    if not _module_vise(values, MOD_MODULES):
        return d
    loi = M.loi(values)
    lib = C.libre(pts, r["prof"], r["angle"])
    segs = C.segments(pts)
    total = sum(s_[2] for s_ in segs) or 1.0
    d = copy.deepcopy(d)
    cum, k, out = 0.0, 0, []
    for t, (a, _b), seg in zip(d["troncons"], lib, segs):
        def largeur_de(kk, x, debut=cum + a):
            sa = debut + x
            p, _dir = C._point(pts, sa)
            v = loi(MOD_MODULES, kk, 0, sa / total, 0.0, {"largeur": C.STANDARD}, (p[0], p[1], 0.0))
            return M.garde_fou("largeur", float(v.get("largeur", C.STANDARD)), (C.LARGEUR_MIN, C.LARGEUR_MAX))
        nt, k = C.moduler_largeurs(t, largeur_de, 0.0, k)
        out.append(nt)
        cum += seg[2]
    d["troncons"] = out
    return d


def trace(values):
    """Tracé de travail (2D, pièce à droite) et altitude."""
    q = values.get("courbe") or []
    z = float(q[0][2]) if q and len(q[0]) > 2 else 0.0
    return C.normaliser([(p[0], p[1]) for p in q], values.get("cote") or "droite"), z


def disposition(values):
    """Disposition accordée au tracé et au côté de la pièce."""
    pts, _z = trace(values)
    if len(pts) < 2:
        return None
    r = _reglages(values)
    d = values.get("modules") or None
    if d and d.get("cote") != (values.get("cote") or "droite"):
        d = None
    sur = (values.get("sur_ilot") or "plaques") if CF.est_ilot(values, pts) else None
    if d and (d.get("ilot") or "") != (sur or ""):      # passage en îlot ou retour au mur : linéaire recomposé
        d = None
    d = C.accorder(d, pts, r["prof"], r["angle"], sur)
    d = _moduler_largeurs(values, pts, d, r)
    d["ilot"] = sur or ""
    d["cote"] = values.get("cote") or "droite"
    return d


def constrain(values, changed=""):
    v = dict(values)
    if CF.est_libre(v):                    # îlot d'après une courbe : pas de linéaire à composer
        return dict(v, ilot=1)
    mod = v.get("modulation")
    if isinstance(mod, dict) and not mod.get("actif") and not mod.get("modules") and not mod.get("liens") \
            and not mod.get("cables"):  # onglet laissé tel quel : même cuisine que sans lui
        v.pop("modulation")
    d = disposition(v)
    if d is not None:
        v["modules"] = d
    return v


# ----------------------------------------------------------------------------
# Construction
# ----------------------------------------------------------------------------
def _v(p, z=0.0):
    return rg.Point3d(p[0], p[1], z)


def _boite_xf(defn, k):
    bb = R.boite(defn, k)
    return bb if bb.IsValid else None


class _Pose(object):
    def __init__(self, doc, out, values):
        self.doc, self.out, self.k = doc, out, core.unit_factor(doc)
        self.values = values
        self.r = _reglages(values)
        self.code = self.r["facade"] != CF.ORIGINE
        self.couleurs = CF.couleurs(values)

    def source(self, role, propre=""):
        return propre or self.values.get(role) or DEFAUT.get(role, "")

    def dessine(self, source):
        """Vrai si cet élément est dessiné en code : façades choisies, et un meuble de la bibliothèque à cette place
        (un bloc du dessin ou un appareil choisi par l'utilisateur est posé tel quel)."""
        if not self.code:
            return False
        t, nom = R.nature(source)
        return t == "gdl" and _meuble(nom)

    def lot(self, lot, o, d, z):
        """Pose un lot de cuisine_facades dans le repère d'un meuble : origine o, mur le long de d, à l'altitude z."""
        xf = rg.Transform.Multiply(R.repere(_v(o), rg.Vector3d(d[0], d[1], 0)), rg.Transform.Translation(0, 0, z))
        bois = set(mat for mat, rgb in self.couleurs.items() if gdl_matieres.oriente(rgb))
        for S, F, mat, piece, UV in lot.habille(self.r, bois, o[0] * d[0] + o[1] * d[1]):
            m = _maillage(S, F, UV)
            m.Transform(xf)
            self.out.append((m, self.couleurs.get(mat, CF.CAISSON), piece))

    def definition(self, source, largeur=None, angle=None, profondeur=None, plus=None):
        t, nom = R.nature(source)
        if t == "gdl":
            par = dict(_parametres(nom, largeur, angle, profondeur), **(plus or {}))
            return R.definition(self.doc, source, lambda n: _run(n, par), sorted(par.items()))
        if t == "bloc":
            return R.definition(self.doc, source)
        return None

    def module(self, source, o, d, l, z, sommet=False, ajuster=False, plus=None):
        """Pose un élément dans la case du module : meuble Archicad par son repère (dos sur le mur),
        tout autre élément centré dans la case, face avant vers la pièce. z : bas de l'élément, ou
        dessus de l'élément si sommet (évier, plaques affleurant le plan de travail) ; plus : autres réglages de la pièce."""
        t, nom = R.nature(source)
        if t is None:
            return None
        meuble = t == "gdl" and _meuble(nom)
        defn = self.definition(source, l if meuble or nom in ELECTROMENAGER else None,
                               self.r["angle"] if meuble else None,
                               self.r["prof"] if meuble or nom in ELECTROMENAGER else None, plus)
        if defn is None:
            return None
        bb = _boite_xf(defn, self.k)
        if bb is None:
            return None
        if sommet:
            z = z - (bb.Max.Z - bb.Min.Z)
        if meuble:
            xf = rg.Transform.Multiply(R.repere(_v(o), rg.Vector3d(d[0], d[1], 0)),
                                       rg.Transform.Translation(0, 0, z - bb.Min.Z))
            w = bb.Max.X - bb.Min.X
            if w > l + 0.005:
                # meuble Archicad plus large que sa case (l'armoire murale ne descend pas sous 0,556 m) :
                # réduit en largeur plutôt que de déborder sur le voisin
                xf = rg.Transform.Multiply(xf, rg.Transform.Scale(rg.Plane.WorldXY, l / w, 1.0, 1.0))
        else:
            n = C.droite(d)
            # centré dans la case ; plus profond que la case : dos contre le mur (il dépasse devant,
            # il ne traverse pas le mur)
            prof = max(self.r["prof"], bb.Max.Y - bb.Min.Y)
            c = (o[0] + d[0] * l / 2.0 + n[0] * prof / 2.0, o[1] + d[1] * l / 2.0 + n[1] * prof / 2.0)
            aj = (l, None, None) if ajuster else None
            xf = R.pose(defn, self.k, _v(c, z), rg.Vector3d(n[0], n[1], 0), aj)
        self.out.append(R.reference(defn, xf, self.k))
        return defn

    def coin(self, source, o, d_out, z):
        t, nom = R.nature(source)
        if t is None:
            return
        defn = self.definition(source, None, self.r["angle"], self.r["prof"])
        if defn is None:
            return
        bb = _boite_xf(defn, self.k)
        if bb is None:
            return
        if t == "gdl" and _meuble(nom):
            # meuble d'angle Archicad : sommet du coin à l'origine, murs le long de +X (sortant) et -Y
            xf = rg.Transform.Multiply(R.repere(_v(o), rg.Vector3d(d_out[0], d_out[1], 0)),
                                       rg.Transform.Translation(0, 0, z - bb.Min.Z))
        else:
            # autre élément : centré sur le carré du coin
            a = self.r["angle"]
            n = C.droite(d_out)
            d_in = (-n[0], -n[1])
            c = (o[0] - d_in[0] * a / 2.0 + d_out[0] * a / 2.0, o[1] - d_in[1] * a / 2.0 + d_out[1] * a / 2.0)
            xf = R.pose(defn, self.k, _v(c, z), rg.Vector3d(d_out[0] - d_in[0], d_out[1] - d_in[1], 0))
        self.out.append(R.reference(defn, xf, self.k))


def _maillage(S, F, UV=None):
    """Maillage Rhino d'un morceau de cuisine_facades : quadrilatères, arêtes vives."""
    m = rg.Mesh()
    for p in S:
        m.Vertices.Add(p[0], p[1], p[2])
    for f in F:
        m.Faces.AddFace(*f)
    m.Normals.ComputeNormals()
    if UV is None:
        m.Unweld(0.4, True)
        m.Compact()
    else:                                  # sommets déjà doublés aux arêtes vives par gdl_fil
        gdl_matieres.coordonner(m, UV)
    return m


def _rect(c, d, n, w, p):
    """Rectangle (polyligne fermée) centré en c, côtés w selon d et p selon n."""
    pts = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)):
        pts.append(rg.Point3d(c[0] + d[0] * sx * w / 2.0 + n[0] * sy * p / 2.0,
                              c[1] + d[1] * sx * w / 2.0 + n[1] * sy * p / 2.0, 0.0))
    return rg.PolylineCurve(pts)


def _dalle(contour, trous, z0, h):
    """Solide plan (contour 2D, trous) de z0 à z0 + h."""
    tol = 1e-5
    crv = contour if isinstance(contour, rg.Curve) else rg.PolylineCurve([rg.Point3d(p[0], p[1], 0.0) for p in contour + [contour[0]]])
    crvs = [crv] + list(trous)
    breps = rg.Brep.CreatePlanarBreps(crvs, tol)
    if not breps:
        breps = rg.Brep.CreatePlanarBreps([crv], tol)
    out = []
    for b in breps or []:
        face = b.Faces[0]
        ext = face.CreateExtrusion(rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, h)), True)
        if ext is not None:
            ext.Transform(rg.Transform.Translation(0, 0, z0))
            out.append(ext)
    return out


class _Sortie(list):
    """Éléments de build(), chacun rangé sous la clé de la pièce en cours (module, coin, plan)."""

    def __init__(self):
        list.__init__(self)
        self.cle = ("plan",)
        self.cles = []

    def append(self, x):
        list.append(self, x)
        self.cles.append(self.cle)


def build(values):
    return list(_construire(values))


def _bord_lisse(P, G):
    """Contour du plan d'un îlot : droites, et courbes continues par les sommets du calcul (à moins d'un millimètre du
    tracé). None si Rhino n'en fait pas une courbe fermée."""
    n = len(P)
    U, T = CI._virages(P)
    p3 = lambda i: rg.Point3d(P[i % n][0], P[i % n][1], 0.0)
    coupe = [i for i in range(n) if abs(T[i]) > CI.COIN or G[i] != G[i - 1] or G[i] == "d"]
    if not coupe:
        return rg.Curve.CreateInterpolatedCurve([p3(i) for i in range(n + 1)], 3, rg.CurveKnotStyle.ChordPeriodic)
    bouts = []
    for a, b in zip(coupe, coupe[1:] + [coupe[0] + n]):
        if b - a == 1:
            bouts.append(rg.LineCurve(p3(a), p3(b)))
            continue
        # tangent à la droite voisine quand le tracé l'était
        t = []
        for i, voisin in ((a, (a - 1) % n), (b % n, b % n)):
            u = U[voisin]
            t.append(rg.Vector3d(u[0], u[1], 0.0) if G[voisin] == "d" and abs(T[i]) < CI.COIN else rg.Vector3d.Unset)
        bouts.append(rg.Curve.CreateInterpolatedCurve([p3(i) for i in range(a, b + 1)], 3, rg.CurveKnotStyle.Chord, t[0], t[1]))
    if None in bouts:
        return None
    j = rg.Curve.JoinCurves(bouts, 1e-5)
    return j[0] if j is not None and len(j) == 1 and j[0].IsClosed else None


def _cles_ilot(I):
    """Clé de pose de chaque pièce de l'îlot ; une pièce d'angle va avec sa voisine."""
    cles, k = [], None
    premier = next((i for i, p in enumerate(I["pieces"]) if p["genre"] != "angle"), 0)
    for i, p in enumerate(I["pieces"]):
        if p["genre"] != "angle" or k is None:
            k = max(i, premier)
        cles.append(("i", k))
    return cles


def _construire_ilot(values, out):
    """Îlot d'après une courbe quelconque (cuisine_ilot) : une pièce par meuble, puis le plan de travail avec ses appareils."""
    try:
        I, r = CI.de_valeurs(values)
    except CI.Refus as ex:                 # la raison est dans la fenêtre (outils_habillage.ilot) et à la pose (refus_ilot)
        print(u"Curiosity : îlot impossible : %s." % ex)
        return out
    pose = _Pose(sc.doc, out, dict(values, facades=values.get("facades") if (values.get("facades") or CF.ORIGINE) != CF.ORIGINE else "lisse"))
    pose.r = r
    for p, cle in zip(I["pieces"], _cles_ilot(I)):
        out.cle = cle
        if cle not in out.reperes or p["genre"] != "angle":
            out.reperes[cle] = (p["o"], p["d"], 0.0)
        pose.lot(p["lot"], p["o"], p["d"], 0.0)
    out.cle = ("plan",)
    out.reperes[out.cle] = ((0.0, 0.0), (1.0, 0.0), 0.0)
    for lot, o, d in I["appareils"]:
        pose.lot(lot, o, d, 0.0)
    trous = [rg.PolylineCurve([rg.Point3d(x, y, 0.0) for x, y in list(t) + [t[0]]]) for t in I["trous"]]
    bord = _bord_lisse(I["contour"], I["genres"])
    plan = (_dalle(bord, trous, r["H"], r["ep"]) if bord is not None else None) or _dalle(I["contour"], trous, r["H"], r["ep"])
    for g in plan:
        out.append((g, pose.couleurs["plan"], "plan"))
    return out


def _construire(values):
    """Éléments de la cuisine ; la sortie garde, pour chacun, la pièce à laquelle il appartient
    (out.cles) et le repère de chaque pièce (out.reperes : clé -> (origine, direction) en m)."""
    out = _Sortie()
    out.reperes = {}
    if CF.est_libre(values):
        return _construire_ilot(values, out)
    pts, z = trace(values)
    if len(pts) < 2:
        return out
    disp = values.get("modules")
    if not disp or disp.get("signature") != C.signature(pts):
        disp = disposition(values)
    pose = _Pose(sc.doc, out, values)
    r = pose.r
    H, ep = r["H"], r["ep"]
    haut_plan = z + H + ep
    z_hauts = haut_plan + r["ecart"]
    ilot = CF.est_ilot(values, pts)
    r["ilot"] = ilot
    hauts = bool(values.get("hauts", 1)) and not ilot
    ajuster = bool(values.get("ajuster", 0))
    mods, coins = C.placements(pts, disp, r["prof"], r["angle"])
    M.remettre_bornes()
    total = sum(s_[2] for s_ in C.segments(pts)) or 1.0
    loi_hauts = M.loi(values) if _module_vise(values, MOD_HAUTS) else None

    def z_haut(i, s):
        """Altitude des hauts à l'abscisse s (modulée élément par élément, sinon z_hauts)."""
        if loi_hauts is None:
            return z_hauts
        p, _dir = C._point(pts, s)
        v = loi_hauts(MOD_HAUTS, i, 0, s / total, 0.0, {"ecart": r["ecart"]}, (p[0], p[1], z))
        return haut_plan + M.garde_fou("ecart", float(v.get("ecart", r["ecart"])), (0.3, 1.5))
    n_haut = [0]
    trous = []
    ronds = CF.bouts_arrondis(C, pts, mods, r)
    hottes, sans_haut = CH.implanter(r, mods, hauts, C.GRAND)
    for p in mods:
        m, o, d = p["m"], p["o"], p["d"]
        t, l = m["type"], float(m["l"])
        n = C.droite(d)
        out.cle = ("m", p["i"], p["k"])
        out.reperes[out.cle] = (o, d, z)
        rond = ronds.get((p["i"], p["k"]), False)
        if rond is None or p.get("absorbe"):
            pass                                    # fileuse reprise par le meuble de bout arrondi, ou par la pièce d'angle
        elif rond and pose.dessine(pose.source("bas", m.get("src"))):
            pose.lot(CF.module_bout(rond[1], r, rond[0], m.get("decoupe")), o, d, z)
        elif t == "fileuse" and pose.code:
            pose.lot(CF.fileuse(l, r), o, d, z)
        elif t == "fileuse":
            c = (o[0] + d[0] * l / 2.0 + n[0] * (r["prof"] - 0.02) / 2.0, o[1] + d[1] * l / 2.0 + n[1] * (r["prof"] - 0.02) / 2.0)
            contour = [(c[0] + d[0] * sx * l / 2.0 + n[0] * sy * (r["prof"] - 0.02) / 2.0,
                        c[1] + d[1] * sx * l / 2.0 + n[1] * sy * (r["prof"] - 0.02) / 2.0)
                       for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for g in _dalle(contour, [], z, H):
                out.append((g, COUL_FILEUSE, "solid"))
        elif C.ROLE.get(t):
            role = C.ROLE[t]
            src = pose.source(role, m.get("src"))
            if pose.code and role == "lave_vaisselle" and src == DEFAUT[role]:
                pose.lot(CF.module_bas(l, r, "integre"), o, d, z)          # lave-vaisselle derrière une façade
            elif pose.dessine(src) and t in C.GRAND:
                pose.lot(CF.teinter(CF.module_colonne(l, CF.pour(r, "colonnes"), t == "four"), "colonnes"), o, d, z)
            elif pose.dessine(src):
                pose.lot(CF.module_bas(l, r, m.get("decoupe") or ("portes" if t == "evier" else None),
                                       evier=t == "evier" and r["sous_plan"]), o, d, z)
            else:
                pose.module(src, o, d, l, z, ajuster=ajuster and t not in C.GRAND)
        # élément dans le plan de travail
        role_plan = C.SUR_PLAN.get(t)
        if role_plan == "evier" and r["sous_plan"] and pose.dessine(pose.source("bas", m.get("src"))):
            pose.lot(CF.evier_sous_plan(l, r), o, d, z)
            x0, x1, y0, y1 = CF.cuve(l, r)
            xm, ym = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            trous.append(_rect((o[0] + d[0] * xm + n[0] * -ym, o[1] + d[1] * xm + n[1] * -ym), d, n, x1 - x0, y1 - y0))
        elif role_plan == "plaques" and pose.code and pose.source(role_plan, m.get("src_plan")) == DEFAUT[role_plan]:
            pose.lot(CF.table_cuisson(l, r), o, d, z)
            x0, x1, y0, y1 = CF.decoupe_plaque(l, r)
            xm, ym = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            trous.append(_rect((o[0] + d[0] * xm + n[0] * -ym, o[1] + d[1] * xm + n[1] * -ym), d, n, x1 - x0, y1 - y0))
        elif role_plan:
            src = pose.source(role_plan, m.get("src_plan"))
            defn = pose.module(src, o, d, l, haut_plan, sommet=True)
            if defn is not None and (role_plan == "evier" or pose.code):
                bb = _boite_xf(defn, pose.k)
                if bb is not None:
                    w = min(bb.Max.X - bb.Min.X, l) - 0.03
                    pp = min(bb.Max.Y - bb.Min.Y, r["prof"]) - 0.03
                    c = (o[0] + d[0] * l / 2.0 + n[0] * r["prof"] / 2.0, o[1] + d[1] * l / 2.0 + n[1] * r["prof"] / 2.0)
                    if w > 0.05 and pp > 0.05:
                        trous.append(_rect(c, d, n, w, pp))
        k_ici = (p["i"], p["k"])
        if k_ici in hottes and (r["hotte"] != "plan" or pose.source(role_plan, m.get("src_plan")) == DEFAUT[role_plan]):
            lot, dx = hottes[k_ici]
            pose.lot(lot, (o[0] + d[0] * dx, o[1] + d[1] * dx), d, z)
        # élément haut
        if hauts and t not in C.GRAND and k_ici not in sans_haut:
            h = m.get("haut") or C.HAUT_DEFAUT.get(t, "haut")
            if h == "hotte" and r["hotte"] in ("plan", "aucune") and not m.get("src_haut"):
                h = "haut"                 # sans hotte, ou l'aspiration dans le plan : un meuble haut comme les autres
            if h in ("haut", "hotte", "etagere"):
                zh = z_haut(n_haut[0], 0.5 * (p["s0"] + p["s1"]))
                n_haut[0] += 1
                src = pose.source(h, m.get("src_haut"))
                if h == "etagere":
                    pose.lot(CF.teinter(CF.etagere(l, r), "hauts"), o, d, zh)
                elif h == "haut" and pose.dessine(src):
                    pose.lot(CF.teinter(CF.module_haut(l, CF.pour(r, "hauts")), "hauts"), o, d, zh)
                elif h == "hotte" and src == DEFAUT["hotte"] and pose.dessine(pose.source("haut")):
                    rh = CF.pour(r, "hauts")        # la hotte encastrée : un meuble raccourci au-dessus d'elle
                    pose.module(src, o, d, l, zh, plus={"depthcabinet": CF.corps_de_hotte(rh)})
                    pose.lot(CF.teinter(CF.sur_hotte(l, rh), "hauts"), o, d, zh)
                else:
                    pose.module(src, o, d, l, zh, ajuster=ajuster)
    for c in coins:
        m = c["m"]
        if c["nature"] in C.RELIEE and m.get("type") == "transition":
            out.cle = ("c", c["c"])
            out.reperes[out.cle] = (c["o"], c["d_out"], z)
            pose.lot(CF.coin_transition(r, c, CF.decoupe_voisine(r, disp, c)), c["o"], c["d_out"], z)
            if hauts and CF.coin_a_hauts(C, disp, c):
                s_coin = sum(s_[2] for s_ in C.segments(pts)[:c["c"] + 1])
                pose.lot(CF.teinter(CF.coin_transition(CF.pour(r, "hauts"), c, None, True), "hauts"), c["o"], c["d_out"], z_haut(None, s_coin))
        if c["nature"] != "angle" or m.get("type") != "angle":
            continue
        out.cle = ("c", c["c"])
        out.reperes[out.cle] = (c["o"], c["d_out"], z)
        src = pose.source("angle_bas", m.get("src"))
        if pose.dessine(src):
            pose.lot(CF.coin_bas(r), c["o"], c["d_out"], z)
        else:
            pose.coin(src, c["o"], c["d_out"], z)
        if hauts:
            s_coin = sum(s_[2] for s_ in C.segments(pts)[:c["c"] + 1])
            src = pose.source("angle_haut", m.get("src_haut"))
            if pose.dessine(src):
                pose.lot(CF.teinter(CF.coin_haut(CF.pour(r, "hauts")), "hauts"), c["o"], c["d_out"], z_haut(None, s_coin))
            else:
                pose.coin(src, c["o"], c["d_out"], z_haut(None, s_coin))
    # plan de travail continu (interrompu par les colonnes) et crédence
    out.cle = ("plan",)
    out.reperes[out.cle] = (pts[0], C.segments(pts)[0][3], z)
    coul_plan = pose.couleurs["plan"] if pose.code else COUL_PLAN
    coul_credence = pose.couleurs["credence"] if pose.code else COUL_CREDENCE
    plans, lots, credences = CF.plan_de_travail(C, pts, disp, r)
    for lot, o, d in lots:
        pose.lot(lot, o, d, z)
    if r["plan_bois"]:                     # une pièce par mur, coupée d'onglet aux angles : le fil suit chaque mur
        contours = [[(p.X, p.Y) for p in t.TryGetPolyline()[1]][:-1] for t in trous]
        plans = [q for p in plans for q in CF.branches_plan(pts, p, contours)]
    else:
        plans = [p + (range(len(trous)), None) for p in plans]
    for haut, bas, rayons, rangs, branche in plans:
        ici = [trous[q] for q in rangs]
        for g in (_dalle_biaise(haut, bas, ici, z + H, ep, rayons) if rayons or bas != haut else _dalle(haut, ici, z + H, ep)):
            if branche is not None:
                g.SetUserString(T_BRANCHE, str(branche))
            out.append((g, coul_plan, "plan"))
    if values.get("credence", 1):
        hc = float(values.get("hauteur_credence") or 0.0) or CF.sous_les_hauts(r, len(pts) - 1)
        for contour, arrondis in credences:
            if arrondis:
                pose.lot(CF.credence_arrondie(contour, hc, r["arr_cred"], arrondis), (0.0, 0.0), (1.0, 0.0), haut_plan)
                continue
            for g in _dalle(contour, [], haut_plan, hc):
                out.append((g, coul_credence, "credence"))
    msg = M.message_bornes()
    if msg and msg != _dernier_message[0]:  # une fois par réglage, pas à chaque aperçu
        print(msg)
    _dernier_message[0] = msg
    return out


_dernier_message = [""]


# ----------------------------------------------------------------------------
# Fenêtres
# ----------------------------------------------------------------------------
import gdl_fenetre as F


class ChoixModule(F.ChoixBloc):
    """Choix de bloc d'un module : la valeur vide signifie « l'élément de la cuisine » (rôle)."""

    def _montrer(self):
        vide = not self.source
        src = self.source or (self.defaut_de() if getattr(self, "defaut_de", None) else "")
        self.nom.Text = (u"Celui de la cuisine : " if vide else u"") + F._libelle_source(src, self.composants)
        try:
            s, self.source = self.source, src
            geo = self._geometrie()
            self.source = s
            self.vue.set_geometry(geo)
        except Exception as ex:
            print(u"vignette : %s" % ex)
            self.vue.set_geometry([])


def _choix_bloc(source, role, defaut_de, signaler=None):
    c = ChoixModule()
    c.defaut_de = defaut_de
    c.configurer(source, COMPOSANTS.get(role, []), _vignette, u"Celui de la cuisine", role)
    c.signaler = signaler
    return c


class DialogueModule(ef.Dialog[bool]):
    """Fenêtre d'un module : type, largeur, élément, élément haut, épinglé."""

    def configurer(self, titre, m, defauts, coin=False, nature="angle"):
        self.m = dict(m)
        self.coin = coin
        self.defauts = defauts
        self.action = ""
        self.Title = titre
        self.Padding = ed.Padding(12)
        self.Resizable = False
        lay = ef.DynamicLayout()
        lay.Spacing = ed.Size(6, 6)

        self.type = ef.DropDown()
        types = C.choix_coins(nature) if coin else C.TYPES
        self.types = [t for t, _l in types]
        for _t, lab in types:
            self.type.Items.Add(lab)
        self.type.SelectedIndex = max(0, self.types.index(m.get("type")) if m.get("type") in self.types else 0)
        self.type.SelectedIndexChanged += F._sans_plantage(self._type_change)
        lay.AddRow(self._lab(u"Type"), self.type)

        if not coin:
            self.largeur = ef.NumericStepper()
            self.largeur.DecimalPlaces = 1
            self.largeur.MinValue, self.largeur.MaxValue = 5.0, 300.0
            self.largeur.Value = float(m.get("l", 0.6)) * 100.0
            self.largeur.Width = 80
            boutons = ef.StackLayout()
            boutons.Orientation = ef.Orientation.Horizontal
            boutons.Spacing = 2
            for w in C.LARGEURS:
                b = ef.Button()
                b.Text = "%g" % (w * 100)
                b.Width = 38
                b.Click += F._sans_plantage((lambda v: (lambda s, e: setattr(self.largeur, "Value", v * 100.0)))(w))
                boutons.Items.Add(ef.StackLayoutItem(b))
            lay.AddRow(self._lab(u"Largeur (cm)"), self.largeur)
            lay.AddRow(None, boutons)

        lay.AddRow(self._titre(u"Élément"))
        self.zone_src = ef.Panel()
        lay.AddRow(self.zone_src)
        self.zone_plan = ef.Panel()
        lay.AddRow(self.zone_plan)

        lay.AddRow(self._titre(u"Au-dessus"))
        if not coin:
            self.haut = ef.DropDown()
            for _t, lab in C.HAUTS:
                self.haut.Items.Add(lab)
            self.haut.SelectedIndex = [t for t, _l in C.HAUTS].index(m.get("haut") or "")
            self.haut.SelectedIndexChanged += F._sans_plantage(self._type_change)
            lay.AddRow(self._lab(u"Élément haut"), self.haut)
        self.zone_haut = ef.Panel()
        lay.AddRow(self.zone_haut)

        if not coin:
            self.epingle = ef.CheckBox()
            self.epingle.Text = u"Épinglé : garde sa place et sa largeur quand le linéaire change"
            self.epingle.Checked = bool(m.get("epingle"))
            lay.AddRow(self.epingle)
            # une largeur choisie à la main est gardée : sans épingle, le recalcul la remettait au standard
            self.largeur.ValueChanged += F._sans_plantage(lambda s, e: setattr(self.epingle, "Checked", True))

        partout = ef.Button()
        partout.Text = u"Remplacer partout"
        partout.ToolTip = u"Cet élément devient celui de tous les modules de ce type"
        partout.Click += F._sans_plantage(self._partout)
        sup = None
        if not coin:
            sup = ef.Button()
            sup.Text = u"Supprimer"
            sup.Click += F._sans_plantage(self._supprimer)
        ok = ef.Button()
        ok.Text = "OK"
        ok.Click += F._sans_plantage(lambda s, e: self._fermer(True))
        an = ef.Button()
        an.Text = "Annuler"
        an.Click += F._sans_plantage(lambda s, e: self.Close(False))
        self.DefaultButton, self.AbortButton = ok, an
        lay.AddSeparateRow(partout, sup, None, an, ok)
        self.Content = lay
        self._type_change(None, None)
        return self

    def _lab(self, t):
        l = ef.Label()
        l.Text = t
        l.VerticalAlignment = ef.VerticalAlignment.Center
        return l

    def _titre(self, t):
        l = ef.Label()
        l.Text = t
        l.Font = ed.Fonts.Sans(10, ed.FontStyle.Bold)
        return l

    def _type_actuel(self):
        return self.types[self.type.SelectedIndex]

    def _role(self):
        t = self._type_actuel()
        return ("angle_bas" if t == "angle" else "") if self.coin else C.ROLE.get(t, "")

    def _role_haut(self):
        if self.coin:
            return "angle_haut" if self._type_actuel() == "angle" else ""
        h = [t for t, _l in C.HAUTS][self.haut.SelectedIndex] or C.HAUT_DEFAUT.get(self._type_actuel(), "haut")
        return h if h in ("haut", "hotte") else ""

    def _type_change(self, s, e):
        role = self._role()
        self.c_src = _choix_bloc(self.m.get("src") if role == C.ROLE.get(self.m.get("type"), "") or self.coin else "",
                                 role, lambda: self.defauts.get(role, "")) if role else None
        self.zone_src.Content = self.c_src if self.c_src is not None else self._lab(
            u"Pièce pleine, façade et teinte des meubles voisins" if self._type_actuel() == "transition" else u"Aucun élément (case vide)")
        rp = "" if self.coin else C.SUR_PLAN.get(self._type_actuel(), "")
        self.c_plan = _choix_bloc(self.m.get("src_plan") or "", rp, lambda: self.defauts.get(rp, "")) if rp else None
        self.zone_plan.Content = self.c_plan
        rh = self._role_haut()
        self.c_haut = _choix_bloc(self.m.get("src_haut") or "", rh, lambda: self.defauts.get(rh, "")) if rh else None
        self.zone_haut.Content = self.c_haut if self.c_haut is not None else self._lab(
            u"La même pièce entre deux meubles hauts" if self._type_actuel() == "transition" else u"Rien au-dessus")

    def _valeurs(self):
        m = dict(self.m)
        m["type"] = self._type_actuel()
        m["src"] = self.c_src.valeur() if self.c_src is not None else ""
        m["src_plan"] = self.c_plan.valeur() if self.c_plan is not None else ""
        m["src_haut"] = self.c_haut.valeur() if self.c_haut is not None else ""
        if self.coin:
            m["choisi"] = 1
        else:
            m["l"] = round(float(self.largeur.Value) / 100.0, 4)
            m["haut"] = [t for t, _l in C.HAUTS][self.haut.SelectedIndex]
            m["epingle"] = 1 if self.epingle.Checked else 0
        return m

    def _fermer(self, ok):
        self.m = self._valeurs()
        if not self.coin and ok and (self.m.get("src") or self.m.get("src_haut")):
            self.m["epingle"] = 1  # un meuble remplacé à la main garde sa place
        self.Close(ok)

    def _partout(self, s, e):
        self.action = "partout"
        self.m = self._valeurs()
        self.Close(True)

    def _supprimer(self, s, e):
        self.action = "supprimer"
        self.Close(True)


class PlanCuisine(ef.Drawable):
    """Plan du linéaire, vu de dessus : une case par module, cliquable."""
    LARGEUR, HAUTEUR = 560, 230

    def configurer(self, dlg, valeur):
        self.dlg = dlg
        self.disp = copy.deepcopy(valeur) if valeur else None
        self.vals = dict(dlg.values)
        self.signaler = None
        self.cases = []
        self.Size = ed.Size(self.LARGEUR, self.HAUTEUR)
        self.Paint += F._sans_plantage(self._peindre, True)
        self.MouseDown += F._sans_plantage(self._clic)
        return self

    # interface du widget
    def valeur(self):
        return self.disp

    def definir(self, v):
        self.disp = copy.deepcopy(v) if v else None
        self.Invalidate()

    def actualiser(self, vals):
        self.vals = dict(vals)
        if vals.get("modules"):
            self.disp = copy.deepcopy(vals["modules"])
        self.Invalidate()

    # dessin
    def _cadre(self, pts, r):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        m = r["prof"] + 0.3
        x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
        s = min((self.LARGEUR - 20) / max(1e-6, x1 - x0), (self.HAUTEUR - 20) / max(1e-6, y1 - y0))
        return lambda p: ed.PointF(10 + (p[0] - x0) * s, self.HAUTEUR - 10 - (p[1] - y0) * s)

    def _peindre(self, s, e):
        g = e.Graphics
        g.FillRectangle(ed.Color.FromArgb(250, 250, 248), 0, 0, self.LARGEUR, self.HAUTEUR)
        pts, _z = trace(self.vals)
        if len(pts) < 2 or not self.disp:
            return
        r = _reglages(self.vals)
        T = self._cadre(pts, r)
        mods, coins = C.placements(pts, self.disp, r["prof"], r["angle"])
        self.cases = []
        police = ed.Fonts.Sans(8)
        for p in mods:
            m, o, d = p["m"], p["o"], p["d"]
            n = C.droite(d)
            l, pr = float(m["l"]), r["prof"]
            if p.get("absorbe"):
                continue
            q = [o, (o[0] + d[0] * l, o[1] + d[1] * l), (o[0] + d[0] * l + n[0] * pr, o[1] + d[1] * l + n[1] * pr),
                 (o[0] + n[0] * pr, o[1] + n[1] * pr)]
            poly = [T(x) for x in q]
            t = m["type"]
            fond = {"frigo": (205, 225, 245), "colonne": (215, 215, 230), "evier": (210, 235, 240),
                    "plaques": (245, 220, 205), "lave_vaisselle": (225, 235, 215), "fileuse": (235, 235, 235),
                    "vide": (250, 250, 248)}.get(t, (240, 236, 226))
            if m.get("src"):
                fond = (255, 240, 200)  # élément remplacé
            g.FillPolygon(ed.Color.FromArgb(*fond), System.Array[ed.PointF](poly))
            g.DrawPolygon(ed.Color.FromArgb(60, 60, 60), System.Array[ed.PointF](poly))
            if m.get("epingle"):
                g.FillEllipse(ed.Color.FromArgb(40, 110, 200), poly[0].X - 2, poly[0].Y - 2, 4, 4)
            c = T((o[0] + d[0] * l / 2 + n[0] * pr / 2, o[1] + d[1] * l / 2 + n[1] * pr / 2))
            txt = C.LETTRE.get(t, "") + ("\n" if C.LETTRE.get(t) else "") + "%g" % round(l * 100, 1)
            taille = g.MeasureString(police, txt)
            g.DrawText(police, ed.Colors.Black, c.X - taille.Width / 2, c.Y - taille.Height / 2, txt)
            self.cases.append((poly, ("module", p["i"], p["k"])))
        for c in coins:
            o, a = c["o"], r["angle"]
            if c["nature"] in C.RELIEE:
                self._angle(g, T, c, r, police)
                continue
            if c["nature"] != "angle":
                continue
            q = [o, (o[0] - c["d_in"][0] * a, o[1] - c["d_in"][1] * a), (o[0] - c["d_in"][0] * a + c["d_out"][0] * a,
                 o[1] - c["d_in"][1] * a + c["d_out"][1] * a), (o[0] + c["d_out"][0] * a, o[1] + c["d_out"][1] * a)]
            poly = [T(x) for x in q]
            fond = (240, 228, 210) if c["m"].get("type") == "angle" else (250, 250, 248)
            g.FillPolygon(ed.Color.FromArgb(*fond), System.Array[ed.PointF](poly))
            g.DrawPolygon(ed.Color.FromArgb(60, 60, 60), System.Array[ed.PointF](poly))
            self.cases.append((poly, ("coin", c["c"], 0)))
        trait = ed.Pen(ed.Color.FromArgb(30, 30, 30), 2.5)
        for a, b in zip(pts, pts[1:]):
            g.DrawLine(trait, T(a), T(b))
        aide = u"Clic sur une case : changer le module"
        g.DrawText(police, ed.Color.FromArgb(120, 120, 120), 8, 4, aide)
        # modules épinglés plus longs que la place : signalé, rien n'est rogné en silence
        y = 18
        for i, ((d0, d1), t) in enumerate(zip(C.libre(pts, r["prof"], r["angle"]), self.disp["troncons"])):
            trop = C.depassement(t, d1 - d0)
            if trop > 0.005:
                msg = u"Tronçon %d : dépasse de %g cm, réduisez un module" % (i + 1, round(trop * 100, 1))
                g.DrawText(police, ed.Color.FromArgb(190, 30, 30), 8, y, msg)
                y += 14
        for msg in C.alertes_angles(pts, r["prof"], r["angle"]):
            g.DrawText(police, ed.Color.FromArgb(190, 30, 30), 8, y, msg)
            y += 14

    def _angle(self, g, T, c, r, police):
        """Module d'angle de transition : son contour, et la largeur de ses fileurs ou de son habillage."""
        poly2, cotes = CF.plan_angle(r, c)
        if len(poly2) < 4:
            return
        poly = [T(x) for x in poly2]
        plein = c["m"].get("type") == "transition"
        g.FillPolygon(ed.Color.FromArgb(*((222, 206, 178) if plein else (250, 250, 248))), System.Array[ed.PointF](poly))
        g.DrawPolygon(ed.Color.FromArgb(60, 60, 60), System.Array[ed.PointF](poly))
        self.cases.append((poly, ("coin", c["c"], 0)))
        for (x, y), l in cotes if plein else []:
            q, txt = T((x, y)), "%g" % round(l * 100, 1)
            t = g.MeasureString(police, txt)
            g.DrawText(police, ed.Color.FromArgb(150, 80, 20), q.X - t.Width / 2, q.Y - t.Height / 2, txt)

    @staticmethod
    def _dedans(pt, poly):
        x, y, c = pt.X, pt.Y, False
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            if (a.Y > y) != (b.Y > y) and x < (b.X - a.X) * (y - a.Y) / ((b.Y - a.Y) or 1e-9) + a.X:
                c = not c
        return c

    def _clic(self, s, e):
        for poly, (quoi, i, k) in self.cases:
            if self._dedans(e.Location, poly):
                self._ouvrir(quoi, i, k)
                return

    def _defauts(self):
        try:
            v = self.dlg._collect()
        except Exception:
            v = self.vals
        return dict((r, v.get(r) or DEFAUT.get(r, "")) for r in ROLES)

    def _ouvrir(self, quoi, i, k):
        repere = gdl_garde.marque()
        if quoi == "module":
            m = self.disp["troncons"][i][k]
            titre = u"Module %d du tronçon %d : %s" % (k + 1, i + 1, C.LIBELLE.get(m["type"], m["type"]))
            dlg = DialogueModule().configurer(titre, m, self._defauts())
        else:
            m = self.disp["coins"][i]
            pts, _z = trace(self.vals)
            r = _reglages(self.vals)
            nature = C.coins_du_trace(pts, r["prof"], r["angle"])[i][0]
            dlg = DialogueModule().configurer(u"Coin %d" % (i + 1), m, self._defauts(), coin=True, nature=nature)
        try:
            valide, action, m = dlg.ShowModal(self), dlg.action, dlg.m
        finally:
            gdl_garde.liberer(repere, dlg)
        if not valide:
            return
        if action == "partout":
            self._partout(quoi, m)
        elif quoi == "module":
            t = self.disp["troncons"][i]
            if action == "supprimer":
                del t[k]
            else:
                t[k] = m
            self._recalculer(i)
        else:
            self.disp["coins"][i] = m
        self.Invalidate()
        if self.signaler is not None:
            self.signaler(None, None)

    def _recalculer(self, i):
        pts, _z = trace(self.vals)
        r = _reglages(self.vals)
        lib = C.libre(pts, r["prof"], r["angle"])
        a, b = lib[i]
        self.disp["troncons"][i] = C.recalculer(self.disp["troncons"][i], b - a)

    def _partout(self, quoi, m):
        """L'élément choisi devient celui de la cuisine pour ce rôle ; les modules du même type
        reprennent l'élément de la cuisine."""
        if quoi == "coin":
            regles = [("angle_bas", m.get("src")), ("angle_haut", m.get("src_haut"))]
            for c in self.disp["coins"]:
                c["src"], c["src_haut"] = "", ""
        else:
            t = m["type"]
            regles = [(C.ROLE.get(t), m.get("src")), (C.SUR_PLAN.get(t), m.get("src_plan"))]
            h = m.get("haut") or C.HAUT_DEFAUT.get(t)
            if h in ("haut", "hotte"):
                regles.append((h, m.get("src_haut")))
            for tr in self.disp["troncons"]:
                for x in tr:
                    if x["type"] == t:
                        x["src"], x["src_plan"], x["src_haut"] = "", "", ""
        for role, src in regles:
            if role and src:
                c = self.dlg.ctrl.get(role)
                if c is not None:
                    c.definir(src)


def plan_cuisine(nom, libelle):
    p = core.P(nom, libelle, "widget", None, options=lambda dlg, p, v: PlanCuisine().configurer(dlg, v))
    p.pleine_ligne = True
    return p


def _tabs():
    cb = lambda role: F.choix_bloc(role, LIBELLE_ROLE[role], COMPOSANTS[role], _vignette, None, DEFAUT[role])
    choix = lambda liste: [(k, lab) for k, lab, _c in liste]
    comme = lambda texte: [(CF.COMME, texte)]
    return [
        (u"Façades", [
            P("facades", u"Façades", "choice", "lisse",
              options=list(CF.FACADES) + [(CF.ORIGINE, u"De la bibliothèque (cuisines d'avant la 0.5.3)")]),
            P("prise", u"Prise de main", "choice", "gorge", options=list(CF.PRISES)),
            P("decoupe", u"Meubles bas", "choice", "portes", options=list(CF.DECOUPES)),
            T.marquer(P("teinte_facades", u"Teinte des façades", "choice", "blanc", options=choix(CF.TEINTES)), CF.TEINTES),
            P("fil_facades", u"Fil du bois des façades (colonnes : vertical)", "choice", "vertical", options=list(CF.FILS)),
            T.marquer(P("teinte_prises", u"Teinte des prises de main", "choice", CF.COMME,
              options=comme(u"Comme les façades") + choix(CF.METAUX)), CF.METAUX),
            P("facades_hauts", u"Façades des meubles hauts", "choice", CF.COMME, options=comme(u"Comme les meubles bas") + list(CF.FACADES)),
            T.marquer(P("teinte_hauts", u"Teinte des meubles hauts", "choice", CF.COMME, options=comme(u"Comme les meubles bas") + choix(CF.TEINTES)), CF.TEINTES),
            P("facades_colonnes", u"Façades des colonnes", "choice", CF.COMME, options=comme(u"Comme les meubles bas") + list(CF.FACADES)),
            T.marquer(P("teinte_colonnes", u"Teinte des colonnes", "choice", CF.COMME, options=comme(u"Comme les meubles bas") + choix(CF.TEINTES)), CF.TEINTES),
            core.avance(P("hauteur_plinthe", u"Hauteur de la plinthe (0 : meubles jusqu'au sol)", "length", 0.1, 0.0, 0.25)),
            core.avance(P("hauteur_hauts", u"Hauteur des meubles hauts", "length", 0.7, 0.3, 1.6)),
            core.avance(P("profondeur_hauts", u"Profondeur des meubles hauts", "length", 0.35, 0.2, 0.6)),
        ]),
        (u"Îlot", [
            P("ilot", u"Îlot droit : linéaire sans mur (autre forme : « Îlot de cuisine » dans le sélecteur)", "bool", 0),
            P("sur_ilot", u"Sur l'îlot", "choice", "plaques",
              options=[("plaques", u"Plaques de cuisson"), ("evier", u"Évier"), ("aucun", u"Rien")]),
            P("dos", u"Dos de l'îlot", "choice", "facade", options=list(CF.DOS)),
            P("profondeur_dos", u"Profondeur des meubles au dos", "length", 0.35, 0.2, 0.6),
            P("assises", u"Débord du plan pour des assises", "length", 0.3, 0.0, 0.6),
        ]),
        ("Meubles", [cb("bas"), cb("haut"), cb("colonne"), cb("angle_bas"), cb("angle_haut"),
                     P("ajuster", u"Ajuster les blocs à la largeur de leur case", "bool", 0)]),
        (u"Électroménager", [
            P("hotte_mur", u"Hotte", "choice", "origine", options=list(CF.HOTTES_MUR)),
            P("hotte_ilot", u"Hotte", "choice", "aucune", options=list(CF.HOTTES_ILOT)),
            T.marquer(P("matiere_hotte", u"Matière de la hotte", "choice", CF.COMME, options=comme(u"Celle du modèle") + choix(CF.MATIERES_HOTTE)), CF.MATIERES_HOTTE),
            P("hauteur_hotte", u"Hauteur au-dessus du plan (65 cm : usage des notices ; suivre celle de l'appareil)", "length", 0.65, 0.45, 1.2),
            P("largeur_hotte", u"Largeur de la hotte (0 : celle du modèle)", "length", 0.0, 0.0, 2.5),
            P("plafond", u"Hauteur sous plafond (0 : inconnue, la hotte s'arrête au niveau des meubles hauts)", "length", 0.0, 0.0, 6.0),
            cb("evier"), cb("plaques"), cb("hotte"), cb("lave_vaisselle"), cb("frigo")]),
        ("Plan de travail", [
            T.marquer(P("teinte_plan", u"Matière du plan de travail", "choice", "quartz", options=choix(CF.PLANS)), CF.PLANS),
            P("epaisseur", u"Épaisseur du plan de travail", "length", 0.04, 0.01, 0.2),
            P("debord", u"Débord avant du plan de travail", "length", 0.02, 0.0, 0.2),
            P("credence", u"Crédence", "bool", 1),
            P("hauteur_credence", u"Hauteur de la crédence (0 : jusqu'aux hauts)", "length", 0.0, 0.0, 2.0),
            T.marquer(P("teinte_credence", u"Matière de la crédence", "choice", CF.COMME,
              options=comme(u"Comme le plan de travail") + choix(CF.PLANS)), CF.PLANS),
            P("evier_pose", u"Évier", "choice", "pose", options=list(CF.EVIERS)),
            P("jambage", u"Retombée du plan jusqu'au sol", "choice", "aucun", options=list(CF.BOUTS)),
            P("joues", u"Joues en bout de linéaire", "choice", "deux",
              options=[("aucune", u"Sans joue, contre un mur"), ("debut", u"Au début du tracé"), ("fin", u"À la fin du tracé"),
                       ("deux", u"Aux deux bouts")]),
        ]),
        (u"Angles et bouts", [
            P("angles", u"Angles du tracé", "choice", "transition", options=list(CF.ANGLES)),
            P("angle_sortant", u"Angle sortant", "choice", "vif", options=list(CF.SORTANTS)),
            P("angle_fileur", u"Largeur minimale d'un fileur d'angle", "length", 0.05, 0.02, 0.3),
            P("rayon_plan", u"Bouts du plan de travail : rayon (0 : droits)", "length", 0.0, 0.0, 0.6),
            P("rayon_credence", u"Angle supérieur de la crédence : rayon (0 : droit)", "length", 0.0, 0.0, 0.5),
            P("bouts_arrondis", u"Meuble bas arrondi en bout de linéaire", "choice", "aucun", options=list(CF.BOUTS)),
            P("angles_arrondis", u"Meubles d'angle à façade cintrée", "bool", 0),
            P("rayon_meubles", u"Rayon des meubles arrondis", "length", 0.3, 0.1, 0.55),
        ]),
        ("Dimensions", [
            core.avance(P("hauteur_bas", u"Hauteur sous le plan de travail (façades de la bibliothèque : 90 cm fixes)",
                          "length", 0.9, 0.5, 1.2)),
            P("profondeur", u"Profondeur des meubles bas (55 cm au moins : électroménager standard)",
              "length", 0.6, 0.55, 1.0),
            P("ecart_hauts", u"Écart entre le plan de travail et les hauts", "length", 0.6, 0.3, 1.5),
            core.avance(P("cote_angle", u"Longueur des meubles d'angle sur chaque mur", "length", 1.0, 0.6, 1.5)),
        ]),
    ]


def _tabs_ilot():
    """Réglages d'un îlot d'après une courbe : ceux de la cuisine qui y ont un sens, et les siens."""
    garder = {u"Façades": ("facades", "prise", "decoupe", "teinte_facades", "fil_facades", "teinte_prises", "hauteur_plinthe"),
              u"Électroménager": ("hotte_ilot", "matiere_hotte", "hauteur_hotte", "largeur_hotte", "plafond"),
              "Plan de travail": ("teinte_plan", "epaisseur", "debord"), "Dimensions": ("hauteur_bas", "profondeur")}
    d = dict((t, [p for p in ps if p.name in garder[t]]) for t, ps in _tabs() if t in garder)
    for p in d[u"Façades"]:
        if p.name == "facades":
            p.options = list(CF.FACADES)
    for p in d["Dimensions"]:
        if p.name == "hauteur_bas":
            p.label = u"Hauteur sous le plan de travail"
    return [
        (u"Îlot", [
            P("largeur_ilot", u"Largeur de l'îlot (la courbe ouverte est son axe)", "length", 1.0, CI.LARGE_MINI, 2.5),
            P("cote", u"Devant de l'îlot", "choice", "droite", options=[("droite", u"D'un côté"), ("gauche", u"De l'autre")]),
            P("rangements", u"Meubles", "choice", "tous", options=list(CI.RANGEMENTS)),
            P("repas", u"Côté repas", "choice", "derriere", options=list(CI.REPAS)),
            P("assises", u"Débord du plan pour s'asseoir", "length", 0.3, 0.0, 0.6),
            P("sur_ilot", u"Sur l'îlot", "choice", "plaques", options=list(CI.SUR)),
        ]),
        (u"Façades", d[u"Façades"]), ("Plan de travail", d["Plan de travail"]), (u"Électroménager", d[u"Électroménager"]),
        ("Dimensions", d["Dimensions"])]


def _general():
    return [
        plan_cuisine("modules", u"Plan du linéaire"),
        P("cote", u"Côté de la pièce (par rapport au sens du tracé)", "choice", "droite",
          options=[("droite", u"À droite"), ("gauche", u"À gauche")]),
        P("hauts", u"Meubles hauts", "bool", 1),
    ]


def apres_options(values, doc):
    """« Géométrie sélectionnée… » -> bloc, pour les rôles et pour chaque module."""
    values = R.resoudre_selections(doc, values, ROLES)
    if values is None:
        return None
    d = values.get("modules") or {}
    for liste in (d.get("troncons") or []) + [d.get("coins") or []]:
        for m in liste:
            for cle in ("src", "src_plan", "src_haut"):
                v = m.get(cle) or ""
                if v.startswith(R.SELECTION):
                    src = R.bloc_depuis_selection(doc, invite=u"Géométrie de l'élément du module")
                    if src is None:
                        return None
                    m[cle] = src
    return values


def spec(preset=None):
    if preset == ILOT:
        return {
            "id": ID, "name": u"Îlot de cuisine", "dialog_title": u"Options de l'îlot", "general": [], "tabs": _tabs_ilot(), "preset": ILOT,
            "constrain": constrain, "build": build, "creer": creer, "roles": (), "apres_options": lambda values, doc: values,
            "habillage": lambda s: outils_habillage.ilot(s),
            "meta": {"source": u"Meubles, façades et appareils dessinés par Curiosity", "licence": u"Curiosity"}}
    tabs = _tabs()
    general = _general()
    if preset == "Sans hauts":
        for p in general:
            if p.name == "hauts":
                p.default = 0
    return {
        "id": ID, "name": u"Cuisine" + (" " + preset if preset else ""),
        "dialog_title": u"Options de la cuisine", "general": general, "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer, "roles": ROLES,
        "apres_options": apres_options,
        "modulation": cibles, "habillage": lambda s: outils_habillage.cuisine(s),
        "meta": {"source": u"Meubles et façades dessinés par Curiosity ; évier, plaques, hotte et appareils d'Archicad 27",
                 "licence": u"CC BY 4.0, (c) GRAPHISOFT, interprété et modifié"},
    }


# ----------------------------------------------------------------------------
# Sélecteur et pose
# ----------------------------------------------------------------------------
ILOT = u"Îlot"


def familles():
    d = gdl_lib.dossier_piece("Meuble bas bloc 27")
    fam = [(nom, PREFIX + nom, d, "Essentiel", "Curiosity") for nom in (u"Complète", u"Sans hauts", ILOT)]
    return {CATEGORIE: {u"Cuisine sur un tracé": fam}}


def _spec_preset(choix):
    p = choix[len(PREFIX):]
    return spec(None if p == u"Complète" else p)


# ----------------------------------------------------------------------------
# Pose en pièces : une courbe -> une cuisine composée et posée, chaque module un objet à part
# ----------------------------------------------------------------------------
PIECE_ID = "CUISINE_PIECE"           # GDL_ID d'une pièce de cuisine (module, coin, plan de travail)
T_CUISINE = "Curiosity cuisine"      # identifiant de la cuisine (commun à ses pièces)
T_COURBE = "Curiosity courbe"        # id de la courbe d'origine (régénération future)
T_CLE = "Curiosity position"         # m:<tronçon>:<rang>, c:<coin>, i:<rang> (îlot), plan
T_PLACE = "Curiosity place"          # place de la pièce à la pose (x, y, z en unités du document, cosinus et sinus)
T_ORIGINE = "Curiosity origine"      # premier sommet du tracé (unités du document)
STICKY_COURBE = "Curiosity cuisine courbe"


def _cle_txt(cle):
    return ":".join(str(x) for x in cle)


def _cle_de(txt):
    parts = (txt or "").split(":")
    if parts[0] == "m" and len(parts) == 3:
        return ("m", int(parts[1]), int(parts[2]))
    if parts[0] in ("c", "i") and len(parts) == 2:
        return (parts[0], int(parts[1]))
    return ("plan",)


def _libelle_piece(values, cle):
    if CF.est_libre(values):
        if cle[0] != "i":
            return u"Plan de travail de l'îlot"
        try:
            p = CI.de_valeurs(values)[0]["pieces"][cle[1]]
        except (CI.Refus, IndexError):
            return u"Îlot"
        return u"%s %g cm" % ({"meuble": u"Meuble bas", "panneau": u"Panneau"}.get(p["genre"], u"Pièce pleine"), round((p["s1"] - p["s0"]) * 100, 1))
    d = values.get("modules") or {}
    if cle[0] == "m":
        try:
            m = d["troncons"][cle[1]][cle[2]]
        except (KeyError, IndexError):
            return u"Module"
        return u"%s %g cm (tronçon %d, module %d)" % (C.LIBELLE.get(m["type"], m["type"]),
                                                      round(float(m["l"]) * 100, 1), cle[1] + 1, cle[2] + 1)
    if cle[0] == "c":
        return u"Coin %d" % (cle[0 + 1] + 1)
    return u"Plan de travail et crédence"


def refus_courbe(crv, doc):
    """Raison pour laquelle cette courbe ne peut pas porter une cuisine (None : elle convient)."""
    if not isinstance(crv, rg.Curve):
        return u"l'objet choisi n'est pas une courbe"
    k = core.unit_factor(doc)
    ok, pl = crv.TryGetPolyline()
    if not ok:
        if crv.IsLinear(doc.ModelAbsoluteTolerance):
            pl = rg.Polyline([crv.PointAtStart, crv.PointAtEnd])
        else:
            return (u"une cuisine suit des murs droits : la courbe doit être une ligne ou une polyligne "
                    u"(les arcs et courbes libres sont refusés ; Polyligne, ou Convertir en polyligne)")
    zs = [p.Z for p in pl]
    if max(zs) - min(zs) > 0.005 * k:
        return u"la courbe doit être à plat, à hauteur constante (c'est le pied du mur, au sol)"
    if crv.GetLength() < 0.6 * k:
        return u"la courbe mesure %.2f m : il faut au moins 0,60 m pour un module" % (crv.GetLength() / k)
    try:
        inter = rg.Intersect.Intersection.CurveSelf(crv, doc.ModelAbsoluteTolerance)
        if inter is not None and inter.Count > 0 and not crv.IsClosed:
            return u"la courbe se recoupe elle-même"
    except Exception:
        pass
    return None


def lire_trace(crv, k):
    """(sommets en m depuis le départ, départ en m) d'une ligne ou d'une polyligne."""
    ok, pl = crv.TryGetPolyline()
    pts = [(p.X / k, p.Y / k, p.Z / k) for p in (pl if ok else [crv.PointAtStart, crv.PointAtEnd])]
    o = pts[0]
    return [[round(x - o[0], 6), round(y - o[1], 6), round(z - o[2], 6)] for (x, y, z) in pts], o


def forme_de(crv, doc):
    """(forme pour cuisine_ilot, origine en unités du document) d'une courbe ; lève CI.Refus. Les droites restent des droites,
    les courbes deviennent des points serrés, coupées à leurs angles."""
    if not isinstance(crv, rg.Curve):
        raise CI.Refus(u"l'objet choisi n'est pas une courbe")
    k, tol = core.unit_factor(doc), doc.ModelAbsoluteTolerance
    bb = crv.GetBoundingBox(True)
    if bb.Max.Z - bb.Min.Z > 0.005 * k:
        raise CI.Refus(u"la courbe doit être à plat, à hauteur constante")
    o = crv.PointAtStart
    ferme = crv.IsClosed or crv.PointAtStart.DistanceTo(crv.PointAtEnd) < 0.001 * k
    ici = lambda p: (round((p.X - o.X) / k, 6), round((p.Y - o.Y) / k, 6))
    parts = list(crv.DuplicateSegments() or []) or [crv]
    morceaux = []
    for c in parts:
        t0, t1 = c.Domain.T0, c.Domain.T1
        bornes = [t0]
        while len(bornes) < 200:           # angles vifs au milieu d'une courbe d'un seul tenant
            ok, t = c.GetNextDiscontinuity(rg.Continuity.G1_locus_continuous, bornes[-1], t1)
            if not ok or not bornes[-1] < t < t1:
                break
            bornes.append(t)
        bornes.append(t1)
        for a, b in zip(bornes, bornes[1:]):
            s = c.Trim(a, b) if len(bornes) > 2 else c
            if s is None:
                continue
            brut = [s.PointAt(s.Domain.ParameterAt(i / 64.0)) for i in range(65)]
            longueur = sum(p.DistanceTo(q) for p, q in zip(brut, brut[1:])) / k
            if longueur < 1e-4:
                continue
            if s.IsLinear(max(tol, 1e-4 * k)):
                morceaux.append(["d", [ici(s.PointAtStart), ici(s.PointAtEnd)]])
                continue
            n = int(min(3000, max(240, 24 * s.SpanCount, longueur / 0.004)))
            morceaux.append(["c", CI.alleger([ici(s.PointAt(s.Domain.ParameterAt(i / float(n)))) for i in range(n + 1)])])
    if ferme and morceaux:                 # refermé exactement
        morceaux[-1][1][-1] = morceaux[0][1][0]
    return {"ferme": int(bool(ferme)), "morceaux": [[g, [list(p) for p in P]] for g, P in morceaux]}, o


def refus_ilot(crv, doc, values=None):
    """Raison pour laquelle cette courbe ne peut pas porter un îlot (None : elle convient)."""
    try:
        CI.de_valeurs(dict(values or core.defaults_of(_tabs_ilot(), []), contour=forme_de(crv, doc)[0]))
    except CI.Refus as ex:
        return u"%s" % ex
    return None


def _courbe_choisie(doc, invite=None):
    """Courbe déjà sélectionnée (ou retenue par la commande avant le sélecteur), sinon demandée."""
    import System as _S
    cid = sc.sticky.get(STICKY_COURBE)
    sc.sticky[STICKY_COURBE] = None
    if cid and doc.Objects.FindId(_S.Guid(str(cid))) is not None:
        return _S.Guid(str(cid))
    sel = [o for o in (rs.SelectedObjects() or []) if rs.IsCurve(o)]
    if sel:
        return sel[0]
    return rs.GetObject(invite or u"Tracé de la cuisine : la ligne du mur, contre laquelle se posent les meubles",
                        rs.filter.curve, preselect=True)


def _cadre(o, d, z):
    """Repère d'une pièce, en m : origine o (dos, côté gauche), axe X le long du mur."""
    import math
    xf = rg.Transform.Rotation(math.atan2(d[1], d[0]), rg.Vector3d.ZAxis, rg.Point3d.Origin)
    return rg.Transform.Multiply(rg.Transform.Translation(o[0], o[1], z), xf)


def pieces(values):
    """[(clé, repère en m, [(géométrie en m, couleur, genre)])] dans l'ordre de pose."""
    out = _construire(values)
    groupes, ordre = {}, []
    for item, cle in zip(out, out.cles):
        if cle not in groupes:
            groupes[cle] = []
            ordre.append(cle)
        groupes[cle].append(item)
    res = []
    for cle in ordre:
        o, d, z = out.reperes.get(cle, ((0.0, 0.0), (1.0, 0.0), 0.0))
        res.append((cle, _cadre(o, d, z), groupes[cle]))
    return res


def _definition_piece(doc, nom, cadre, items, k, plan=None):
    """plan : (repères de l'image du plan de travail dans la pièce, altitude du dessus) ; voir _image_du_plan."""
    inv = cadre.TryGetInverse()[1]
    ech = rg.Transform.Scale(rg.Point3d.Origin, k)
    geoms, attrs = [], []
    for g, rgb, kind in items:
        if g is None:
            continue
        h = g.Duplicate()
        h.Transform(inv)
        a = rdo.ObjectAttributes()
        a.ObjectColor = System.Drawing.Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))
        a.ColorSource = rdo.ObjectColorSource.ColorFromObject
        if isinstance(h, rg.Mesh):         # morceaux dessinés en code : matériau de rendu et image du bois
            h = gdl_matieres.plaquer_tout([(h, rgb, kind)])[0][0]      # en mètres, avant l'unité du document
        h.Transform(ech)
        try:
            gdl_matieres.habiller(doc, a, rgb)
        except Exception as ex:
            print(u"Cuisine : matériau indisponible : %s" % ex)
        geoms.append(h)
        attrs.append(a)
    if not geoms:
        return -1
    gdl_maillage_leger.finir(doc, geoms, attrs)
    for h, a in zip(geoms, attrs):             # plan de travail en bois
        if isinstance(h, rg.Brep):
            try:
                rgb = (a.ObjectColor.R, a.ObjectColor.G, a.ObjectColor.B)
                if plan is None:
                    gdl_matieres.coordonner_solide(h, rgb, k)
                else:
                    repere = plan[0][int(h.GetUserString(T_BRANCHE) or -1)]
                    h.DeleteUserString(T_BRANCHE)
                    gdl_matieres.coordonner_plan(h, rgb, k, lambda p, n, courbe: CF.fil_du_plan(p, n, repere, plan[1], courbe))
            except Exception as ex:
                print(u"Cuisine : fil du bois du plan non posé : %s" % ex)
    while doc.InstanceDefinitions.Find(nom) is not None:
        nom += "+"
    return doc.InstanceDefinitions.Add(nom, u"Cuisine Curiosity", rg.Point3d.Origin, geoms, attrs)


T_BRANCHE = "curiosity_branche"      # sur un morceau de plan en bois, le temps de la pose : le mur que suit son fil


def _image_du_plan(values):
    """Repères de l'image du plan de travail, dans celui de sa pièce (premier sommet du tracé, premier segment en X) : un
    par mur, puis celui d'un plan d'un seul morceau."""
    if CF.est_libre(values):
        I, r = CI.de_valeurs(values)
        return [CI.repere_image(I)], r["H"] + r["ep"]
    pts, _z = trace(values)
    d = C.segments(pts)[0][3]
    axes = [CF.repere_plan(pts, i)[1] for i in list(range(len(pts) - 1)) + [None]]
    r = _reglages(values)
    return [((0.0, 0.0), (x * d[0] + y * d[1], y * d[0] - x * d[1])) for x, y in axes], r["H"] + r["ep"]


def _mouvement(o, places=None):
    """Déplacement d'une pièce depuis sa pose (copie, objet déplacé ou tourné à la main) ; identité par défaut. places : voir _places."""
    t = o.Attributes.GetUserString(T_PLACE) or (places or {}).get(o.Attributes.GetUserString(T_CLE))
    if not t:
        return rg.Transform.Identity
    x, y, z, c, s = [float(q) for q in t.split(",")]
    pose = rg.Transform.Multiply(rg.Transform.Translation(x, y, z), rg.Transform.Rotation(math.atan2(s, c), rg.Vector3d.ZAxis, rg.Point3d.Origin))
    return rg.Transform.Multiply(o.InstanceXform, pose.TryGetInverse()[1])


def _place(cadre, origine, k):
    """(repère de la pièce dans le document, le même en texte)"""
    xf = rg.Transform.Multiply(rg.Transform.Scale(rg.Point3d.Origin, k), rg.Transform.Multiply(cadre, rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k)))
    xf = rg.Transform.Multiply(rg.Transform.Translation(origine[0], origine[1], origine[2]), xf)
    return xf, "%r,%r,%r,%r,%r" % (xf[0, 3], xf[1, 3], xf[2, 3], xf[0, 0], xf[1, 0])


def _places(doc, o):
    """{position: place à la pose} recalculées pour une cuisine posée avant que chaque pièce note la sienne."""
    a = o.Attributes
    origine = [float(x) for x in a.GetUserString(T_ORIGINE).split(",")]
    return dict((_cle_txt(cle), _place(cadre, origine, core.unit_factor(doc))[1]) for cle, cadre, _i in pieces(json.loads(a.GetUserString(core.USER_PARAMS))))


def _lier(doc, a, courbe_id, values, origine):
    """Le plan de travail suit la courbe. Si la cuisine posée n'est pas celle de la courbe d'aujourd'hui (courbe refusée, ou
    retouchée avant que le lien existe), elle est marquée à refaire : elle suivra au prochain mouvement."""
    g = gdl_lien._guid(str(courbe_id))
    if g is None or not gdl_lien.lier(doc, a, g) or CF.est_libre(values):
        return
    k = core.unit_factor(doc)
    try:
        q, o = lire_trace(doc.Objects.FindId(g).Geometry, k)
        pareil = len(q) == len(values["courbe"]) and all(abs(x - y) < 1e-4 for p, t in zip(q, values["courbe"]) for x, y in zip(p, t)) \
            and all(abs(x * k - y) < 1e-4 * k for x, y in zip(o, origine))
    except Exception:
        pareil = False
    if not pareil:
        a.SetUserString(gdl_lien.CLE_EMPREINTE, "a refaire")


def poser_pieces(doc, values, origine, cuisine_id, courbe_id, calque=-1, mouvement=None, anciens=None):
    """Pose la cuisine en pièces (une instance par module, coin et plan de travail). origine : premier sommet du tracé, unités du
    document. mouvement : cuisine déplacée depuis sa courbe. anciens : {position: pièce} à remplacer, qui garde son identifiant,
    son calque et ses groupes ; une pièce de plus prend ceux du plan de travail. Renvoie {clé: id}."""
    k = core.unit_factor(doc)
    anciens = dict(anciens or {})
    modele = anciens.get("plan") or (list(anciens.values()) or [None])[0]
    modele = modele.Attributes.Duplicate() if modele is not None else None
    ids = {}
    vtxt = json.dumps(values, sort_keys=True, ensure_ascii=not core.IRONPYTHON)
    for cle, cadre, items in pieces(values):
        nom = u"CUISINE %s %s" % (str(cuisine_id)[:8], _cle_txt(cle))
        idx = _definition_piece(doc, nom, cadre, items, k, _image_du_plan(values) if cle == ("plan",) else None)
        if idx < 0:
            continue
        xf, place = _place(cadre, origine, k)
        vieux = anciens.get(_cle_txt(cle))
        if vieux is not None:
            a = vieux.Attributes.Duplicate()
        elif modele is not None:
            a = modele.Duplicate()
            a.ObjectId = System.Guid.Empty
        else:
            a = rdo.ObjectAttributes()
            if calque >= 0:
                a.LayerIndex = calque
        a.Name = u"Cuisine : " + _libelle_piece(values, cle)
        a.SetUserString(core.USER_ID, PIECE_ID)
        a.SetUserString(core.USER_PARAMS, vtxt)
        a.SetUserString(T_CUISINE, str(cuisine_id))
        a.SetUserString(T_COURBE, str(courbe_id or ""))
        a.SetUserString(T_CLE, _cle_txt(cle))
        a.SetUserString(T_ORIGINE, "%r,%r,%r" % tuple(origine))
        a.SetUserString(T_PLACE, place)
        a.SetUserString(gdl_lien.CLE_EMPREINTE, None)
        if vieux is None:
            a.SetUserString(gdl_lien.CLE_PLACE, None)
        if cle == ("plan",) and courbe_id:             # le plan porte le lien : un seul rappel par cuisine
            _lier(doc, a, courbe_id, values, origine)
        if mouvement is not None:
            xf = rg.Transform.Multiply(mouvement, xf)
        ids[cle] = gdl_lien._remplacer(doc, vieux, idx, xf, a) if vieux is not None else gdl_lien.poser(doc, idx, xf, a)
    return ids


def pieces_de(doc, cuisine_id):
    return [o for o in doc.Objects if o.Attributes.GetUserString(T_CUISINE) == str(cuisine_id)
            and o.Attributes.GetUserString(core.USER_ID) == PIECE_ID]


def exemplaires(doc, cuisine_id):
    """[(mouvement, pièces)] : la cuisine et ses copies, qui gardent son identifiant, pas sa place."""
    ps, eps = pieces_de(doc, cuisine_id), 0.001 * core.unit_factor(doc)
    cles = [p.Attributes.GetUserString(T_CLE) for p in ps]
    places = None
    if len(set(cles)) < len(cles) and any(not p.Attributes.GetUserString(T_PLACE) for p in ps):
        places = _places(doc, ps[0])
    out = []
    for p in ps:
        m = _mouvement(p, places)
        for q, L in out:
            if all(abs(q[i, j] - m[i, j]) < (eps if j == 3 else 1e-5) for i in range(3) for j in range(4)):
                L.append(p)
                break
        else:
            out.append((m, [p]))
    return out


def _exemplaire(doc, obj):
    """(mouvement, pièces) de l'exemplaire de obj, et les autres."""
    E = exemplaires(doc, obj.Attributes.GetUserString(T_CUISINE))
    moi = [e for e in E if any(p.Id == obj.Id for p in e[1])] or [(rg.Transform.Identity, [obj])]
    return moi[0], [e for e in E if e is not moi[0]]


def ensemble(doc, obj):
    """Pièces du même exemplaire que obj."""
    return _exemplaire(doc, obj)[0][1]


def _jumelle(doc, crv, courbe_id):
    """Courbe du dessin, encore à personne, au même endroit que crv : copiée en même temps que la cuisine. Ou None."""
    eps, a = 0.001 * core.unit_factor(doc), crv.ToNurbsCurve()
    prises = set(l.partition("|")[0].lower() for _o, l in gdl_lien.objets_lies(doc)) | set([str(courbe_id).lower()])
    st = rdo.ObjectEnumeratorSettings()
    st.ObjectTypeFilter = rdo.ObjectType.Curve
    st.HiddenObjects = st.LockedObjects = True
    for o in doc.Objects.GetObjectList(st):
        if str(o.Id).lower() in prises:
            continue
        b = o.Geometry.ToNurbsCurve()
        if a.Points.Count == b.Points.Count and all(a.Points[i].Location.DistanceTo(b.Points[i].Location) < eps for i in range(a.Points.Count)):
            return o.Id
    return None


def _separer(doc, exemplaire, courbe=""):
    """Une copie de cuisine contre un mur devient une cuisine à part, là où elle est : son identifiant, et la courbe copiée avec
    elle s'il y en a une ; sinon elle ne suit plus rien. Sa forme ne change pas. courbe : cette courbe, ou None ; "" : à chercher."""
    import uuid
    mouvement, ps = exemplaire
    a0, neuf = ps[0].Attributes, str(uuid.uuid4())
    k = core.unit_factor(doc)
    values = json.loads(a0.GetUserString(core.USER_PARAMS))
    if courbe == "":
        o = [float(x) for x in a0.GetUserString(T_ORIGINE).split(",")]
        trace_ = rg.PolylineCurve([rg.Point3d(o[0] + p[0] * k, o[1] + p[1] * k, o[2] + p[2] * k) for p in values["courbe"]])
        trace_.Transform(mouvement)
        courbe = _jumelle(doc, trace_, a0.GetUserString(T_COURBE))
    if courbe is not None:                 # posée comme si elle l'avait été d'après cette courbe
        values["courbe"], depart = lire_trace(doc.Objects.FindId(courbe).Geometry, k)
        values.pop("depart", None)
    out = []
    for p in ps:
        a = p.Attributes.Duplicate()
        a.SetUserString(T_CUISINE, neuf)
        a.SetUserString(gdl_lien.CLE_EMPREINTE, None)
        a.SetUserString(gdl_lien.CLE_PLACE, None)
        a.SetUserString(T_COURBE, str(courbe) if courbe is not None else None)
        if courbe is not None:
            xf, org = p.InstanceXform, [x * k for x in depart]
            a.SetUserString(core.USER_PARAMS, json.dumps(values, sort_keys=True, ensure_ascii=not core.IRONPYTHON))
            a.SetUserString(T_ORIGINE, "%r,%r,%r" % tuple(org))
            a.SetUserString(T_PLACE, "%r,%r,%r,%r,%r" % (xf[0, 3], xf[1, 3], xf[2, 3], xf[0, 0], xf[1, 0]))
            if a.GetUserString(T_CLE) == "plan":
                _lier(doc, a, courbe, values, org)
        doc.Objects.ModifyAttributes(p.Id, a, True)
        gdl_lien.noter(doc, p.Id)
        out.append(doc.Objects.FindId(p.Id))
    return out


def _copie(moi, autres):
    """Vrai si cet exemplaire est une copie : il a bougé depuis sa pose, et un autre, moins."""
    d = lambda m: math.hypot(m[0, 3], m[1, 3]) + abs(m[2, 3]) + abs(m[1, 0])
    return d(moi[0]) > min(d(e[0]) for e in autres)


def _loin(e, crv, doc):
    """Écart entre une cuisine, là où elle est, et sa courbe : départ et arrivée du tracé."""
    a, k = e[1][0].Attributes, core.unit_factor(doc)
    o = [float(x) for x in a.GetUserString(T_ORIGINE).split(",")]
    q, d = json.loads(a.GetUserString(core.USER_PARAMS))["courbe"], 0.0
    for p, c in ((q[0], crv.PointAtStart), (q[-1], crv.PointAtEnd)):
        p = rg.Point3d(o[0] + p[0] * k, o[1] + p[1] * k, o[2] + p[2] * k)
        p.Transform(e[0])
        d += p.DistanceTo(c)
    return d


def suivre_courbe(values, origine, crv, doc):
    """(réglages, départ en unités du document) de la cuisine contre un mur sur sa courbe modifiée ; lève CS.Refus."""
    refus = refus_courbe(crv, doc)
    if refus:
        raise CS.Refus(refus)
    k, v = core.unit_factor(doc), dict(values)
    pts, _z = trace(values)
    v["courbe"], o = lire_trace(crv, k)
    neuf, _z = trace(v)
    if len(neuf) < 2 or not v.get("modules"):
        raise CS.Refus(u"la courbe est trop courte")
    dx, dy = o[0] - origine[0] / k, o[1] - origine[1] / k          # les deux tracés depuis le même point
    neuf = [(x + dx, y + dy) for x, y in neuf]
    r = _reglages(v)
    d = values.get("depart")
    v["modules"], v["depart"] = CS.suivre(d, v["modules"], pts, neuf, r["prof"], r["angle"])
    if not CF.est_ilot(v, neuf):
        v["modules"]["ilot"] = ""
    return constrain(v), [x * k for x in o]


def separer_copie(doc, obj, mouvement, courbe):
    """Copie d'une cuisine ou d'un îlot (gdl_lien.separer_copies) : une cuisine à part, avec son identifiant et la courbe copiée avec elle, s'il y en a une."""
    import uuid
    if courbe is not None and mouvement.Determinant < 0:
        return False                       # symétrie : la place d'une pièce ne la dit pas
    neuf, values, o = str(uuid.uuid4()), json.loads(obj.Attributes.GetUserString(core.USER_PARAMS)), None
    if not CF.est_libre(values):
        _separer(doc, _exemplaire(doc, obj)[0], courbe)
        return True
    if courbe is None:
        values = None
    else:                                  # posée comme si elle l'avait été d'après cette courbe
        try:
            values["contour"], o = forme_de(doc.Objects.FindId(courbe).Geometry, doc)
        except CI.Refus:
            return False
    for p in ensemble(doc, obj):
        a = p.Attributes.Duplicate()
        a.SetUserString(T_CUISINE, neuf)
        a.SetUserString(T_COURBE, str(courbe or ""))
        if values is not None:
            xf = rg.Transform.Multiply(mouvement, rg.Transform.Multiply(_mouvement(p).TryGetInverse()[1], p.InstanceXform))
            if a.GetUserString(T_PLACE):   # la place de la pièce d'origine, déplacée comme la courbe
                a.SetUserString(T_PLACE, "%r,%r,%r,%r,%r" % (xf[0, 3], xf[1, 3], xf[2, 3], xf[0, 0], xf[1, 0]))
            a.SetUserString(T_ORIGINE, "%r,%r,%r" % (o.X, o.Y, o.Z))
            a.SetUserString(core.USER_PARAMS, json.dumps(values, sort_keys=True, ensure_ascii=not core.IRONPYTHON))
        doc.Objects.ModifyAttributes(p.Id, a, True)
    return True


def regenerer_lien(doc, obj, crv):
    """Cuisine ou îlot refait d'après sa courbe modifiée (appelé par gdl_lien) : (True, id) ou (False, raison)."""
    obj = doc.Objects.FindId(obj.Id)
    if obj is None:                        # refait avec un autre exemplaire
        return True, None
    values = json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")
    cid = obj.Attributes.GetUserString(T_CUISINE)
    if CF.est_libre(values):
        try:
            values["contour"], o = forme_de(crv, doc)
            CI.de_valeurs(values)          # rien n'est effacé si la nouvelle forme est refusée
        except CI.Refus as ex:
            return False, u"%s" % ex
        return True, regenerer(doc, cid, values, ("plan",), ensemble(doc, obj), (o.X, o.Y, o.Z))
    moi, autres = _exemplaire(doc, obj)
    if autres and _loin(moi, crv, doc) > min(_loin(e, crv, doc) for e in autres) + 1e-6:      # une copie : la courbe n'est pas la sienne
        plan = [p for p in _separer(doc, moi) if p.Attributes.GetUserString(T_CLE) == "plan"]
        return True, plan[0].Id if plan else None
    try:
        values, o = suivre_courbe(values, [float(x) for x in obj.Attributes.GetUserString(T_ORIGINE).split(",")], crv, doc)
    except CS.Refus as ex:
        return False, u"la cuisine garde sa forme, %s" % ex
    return True, regenerer(doc, cid, values, ("plan",), moi[1], o, sur_courbe=True)


def regenerer(doc, cuisine_id, values, cle_a_selectionner=None, anciens=None, origine=None, sur_courbe=False):
    """Remplace toutes les pièces de la cuisine par celles de `values` (même origine, même courbe). Une pièce qui existait à la
    même position garde son identifiant, son calque et ses groupes. Renvoie l'id de la pièce `cle_a_selectionner` (ou None).
    anciens : les pièces à remplacer (sinon toutes) ; origine : nouveau départ de la courbe ; sur_courbe : une cuisine déplacée à
    part revient sur sa courbe."""
    anciens = anciens or pieces_de(doc, cuisine_id)
    if not anciens:
        return None
    a0 = anciens[0].Attributes
    origine = origine or [float(x) for x in a0.GetUserString(T_ORIGINE).split(",")]
    mouvement = _mouvement(anciens[0]) if a0.GetUserString(T_PLACE) and not sur_courbe else None
    courbe = a0.GetUserString(T_COURBE)
    defs = set(o.InstanceDefinition.Index for o in anciens)
    garde = {}
    for o in anciens:
        cle = o.Attributes.GetUserString(T_CLE)
        if cle in garde:                   # deux pièces à la même place, après une annulation : une seule reste
            doc.Objects.Delete(o, True)
        else:
            garde[cle] = o
    ids = poser_pieces(doc, values, origine, cuisine_id, courbe, a0.LayerIndex, mouvement, garde)
    faits = set(_cle_txt(c) for c in ids)
    for cle, o in garde.items():
        if cle not in faits:
            doc.Objects.Delete(o, True)
    for i in defs:
        core.effacer_bloc(doc, doc.InstanceDefinitions[i])
    doc.Views.Redraw()
    return ids.get(cle_a_selectionner) if cle_a_selectionner else None


# -- composition : ce que le générateur propose de lui-même ----------------------------------------
def triangle(values):
    """Distances (m) entre réfrigérateur, évier et plaques (centres des façades) et leur somme ;
    None pour un élément absent."""
    pts, _z = trace(values)
    r = _reglages(values)
    mods, _coins = C.placements(pts, values["modules"], r["prof"], r["angle"])
    c = {}
    for p in mods:
        t = p["m"]["type"]
        if t in ("frigo", "evier", "plaques") and t not in c:
            n = C.droite(p["d"])
            l = float(p["m"]["l"])
            c[t] = (p["o"][0] + p["d"][0] * l / 2 + n[0] * r["prof"], p["o"][1] + p["d"][1] * l / 2 + n[1] * r["prof"])
    dist = lambda a, b: ((c[a][0] - c[b][0]) ** 2 + (c[a][1] - c[b][1]) ** 2) ** 0.5 if a in c and b in c else None
    cotes = [dist("frigo", "evier"), dist("evier", "plaques"), dist("plaques", "frigo")]
    return cotes, (sum(cotes) if None not in cotes else None)


def creer(spec_, cid=None, values=None):
    """Cuisine posée d'après une courbe, sans question : la courbe sélectionnée (ou désignée) est le
    pied du mur ; le générateur compose la cuisine et la pose en pièces. La fenêtre de réglages
    s'ouvre ensuite en sélectionnant le plan de travail puis Curiosity."""
    import time, uuid
    doc = sc.doc
    if spec_.get("preset") == ILOT:
        return _creer_ilot(spec_, cid, values)
    cid = cid or _courbe_choisie(doc)
    if not cid:
        return None
    obj = doc.Objects.FindId(cid)
    crv = obj.Geometry if obj is not None else None
    refus = refus_courbe(crv, doc)
    if refus:
        print(u"Curiosity : cuisine impossible : %s." % refus)
        rs.MessageBox(u"Cuisine impossible : %s." % refus, 0, u"Curiosity")
        return None
    t0 = time.time()
    k = core.unit_factor(doc)
    values = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    values["courbe"], o = lire_trace(crv, k)
    values.pop("depart", None)
    values = constrain(values)
    cuisine_id = uuid.uuid4()
    ids = poser_pieces(doc, values, (o[0] * k, o[1] * k, o[2] * k), cuisine_id, cid, doc.Layers.CurrentLayerIndex)
    doc.Views.Redraw()
    _resume(values, len(ids), time.time() - t0)
    return ids.get(("plan",))


def _creer_ilot(spec_, cid=None, values=None):
    """Îlot posé d'après une courbe : fermée, c'est le bord du plan de travail ; ouverte, c'est l'axe."""
    import time, uuid
    doc = sc.doc
    cid = cid or _courbe_choisie(doc, u"Courbe de l'îlot : fermée, le bord du plan de travail ; ouverte, son axe")
    if not cid:
        return None
    obj = doc.Objects.FindId(cid)
    t0 = time.time()
    values = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    try:
        values["contour"], o = forme_de(obj.Geometry if obj is not None else None, doc)
        values = constrain(values)
        I, _r = CI.de_valeurs(values)
    except CI.Refus as ex:
        print(u"Curiosity : îlot impossible : %s." % ex)
        rs.MessageBox(u"Îlot impossible : %s." % ex, 0, u"Curiosity")
        return None
    ids = poser_pieces(doc, values, (o.X, o.Y, o.Z), uuid.uuid4(), cid, doc.Layers.CurrentLayerIndex)
    doc.Views.Redraw()
    print(u"Îlot posé : %s, en %.1f s. Il suit sa courbe ; pour le régler, sélectionnez-le puis lancez Curiosity." % (CI.resume(I), time.time() - t0))
    for a in I["avis"]:
        print(u"Curiosity : %s." % a)
    return ids.get(("plan",))


def _resume(values, n, duree):
    d = values["modules"]
    nmod = sum(len(t) for t in d["troncons"]) + sum(1 for c in d["coins"] if c.get("type") in ("angle", "transition"))
    cotes, somme = triangle(values)
    tri = u""
    if somme:
        tri = u" ; triangle froid-évier-cuisson %.1f m (%s)" % (somme, u" + ".join("%.1f" % x for x in cotes))
    pts, _z = trace(values)
    r = _reglages(values)
    alertes = [u"tronçon %d dépasse de %g cm" % (i + 1, round(C.depassement(t, b - a) * 100, 1))
               for i, (t, (a, b)) in enumerate(zip(d["troncons"], C.libre(pts, r["prof"], r["angle"])))
               if C.depassement(t, b - a) > 0.005]
    alertes += [a[0].lower() + a[1:] for a in C.alertes_angles(pts, r["prof"], r["angle"])]
    print(u"Cuisine posée : %d modules, %d pièces, en %.1f s%s." % (nmod, n, duree, tri))
    for a in alertes:
        print(u"Curiosity : " + a + u".")
    print(u"La cuisine suit sa courbe : tirez un point, elle se refait.")
    print(u"Pour changer un module : sélectionnez-le, puis lancez Curiosity. Pour les réglages de toute "
          u"la cuisine : sélectionnez le plan de travail, puis Curiosity.")


# -- remplacement d'un module sélectionné ---------------------------------------------------------
def choix_pour(values, cle):
    """Remplaçants proposés pour la pièce : [(libellé, fonction(values) -> values)]."""
    if CF.est_libre(values):
        return []
    d = values["modules"]
    out = []
    if cle[0] == "m":
        i, kk = cle[1], cle[2]
        m = d["troncons"][i][kk]
        l = float(m["l"])

        def mettre(type_, src="", src_plan="", haut=""):
            def f(v):
                t = v["modules"]["troncons"][i]
                n = dict(t[kk])
                n.update({"type": type_, "src": src, "src_plan": src_plan, "haut": haut, "src_haut": "",
                          "epingle": 1})
                t[kk] = n
                return v
            return f
        for t, lab in C.TYPES:
            role = C.ROLE.get(t)
            variantes = COMPOSANTS.get(C.SUR_PLAN.get(t) or role or "", [])
            if t in ("bas", "colonne", "frigo") and len(variantes) > 1:
                for nom, vl in variantes:
                    out.append((u"%s : %s (%g cm)" % (lab, vl, round(l * 100, 1)),
                                mettre(t, src="" if G + nom == DEFAUT.get(role) else G + nom)))
            elif t in ("evier", "plaques") and len(variantes) > 1:
                for nom, vl in variantes:
                    out.append((u"%s : %s (%g cm)" % (lab, vl, round(l * 100, 1)),
                                mettre(t, src_plan="" if G + nom == DEFAUT.get(C.SUR_PLAN[t]) else G + nom)))
            else:
                out.append((u"%s (%g cm)" % (lab, round(l * 100, 1)), mettre(t)))
        # façades de ce meuble, quand elles sont dessinées par Curiosity
        if (values.get("facades") or CF.ORIGINE) != CF.ORIGINE and m["type"] in ("bas", "plaques") and not m.get("src"):
            for dec, lab in CF.DECOUPES:
                def decoupe(v, dec=dec):
                    v["modules"]["troncons"][i][kk]["decoupe"] = dec
                    return v
                out.append((u"Façade : %s" % lab.lower(), decoupe))
        # combinaisons qui tiennent dans la même place : deux meubles bas de largeurs standard
        for a in C.LARGEURS:
            b = round(l - a, 4)
            if a <= b + 1e-6 and any(abs(b - w) < 1e-6 for w in C.LARGEURS):
                def deux(v, a=a, b=b):
                    t = v["modules"]["troncons"][i]
                    t[kk:kk + 1] = [C.module("bas", a, 1), C.module("bas", b, 1)]
                    return v
                out.append((u"Deux meubles bas de %g et %g cm" % (round(a * 100, 1), round(b * 100, 1)), deux))
        # même module, autre largeur : les voisins de remplissage s'ajustent, une fileuse comble le jeu
        pts, _z = trace(values)
        r = _reglages(values)
        lib = C.libre(pts, r["prof"], r["angle"]) if len(pts) >= 2 else []
        if i < len(lib):
            longueur = lib[i][1] - lib[i][0]
            for w in C.LARGEURS_TYPE.get(m["type"], ()):
                if abs(w - l) < 1e-6 or C.changer_largeur(d["troncons"][i], kk, w, longueur) is None:
                    continue

                def largeur(v, w=w, longueur=longueur):
                    t = C.changer_largeur(v["modules"]["troncons"][i], kk, w, longueur)
                    for x in t:
                        if x.get("epingle") and abs(float(x["l"]) - w) < 1e-6 and x.get("type") == m["type"] \
                                and x.get("src") == m.get("src"):
                            x["_choisi"] = 1   # retrouvé après le recalcul, pour le sélectionner
                            break
                    v["modules"]["troncons"][i] = t
                    return v
                out.append((u"%s %g cm au lieu de %g (les voisins s'ajustent)" % (
                    C.LIBELLE.get(m["type"], m["type"]), round(w * 100, 1), round(l * 100, 1)), largeur))
        # au-dessus
        for h, lab in C.HAUTS[1:]:
            def dessus(v, h=h):
                v["modules"]["troncons"][i][kk]["haut"] = h
                return v
            out.append((u"Au-dessus : %s" % lab, dessus))
    elif cle[0] == "c":
        n = cle[1]
        pts, _z = trace(values)
        r = _reglages(values)
        cs = C.coins_du_trace(pts, r["prof"], r["angle"])
        for t, lab in C.choix_coins(cs[n][0] if n < len(cs) else ""):
            def coin(v, t=t):
                v["modules"]["coins"][n].update({"type": t, "choisi": 1})
                return v
            out.append((lab, coin))
    return out


def appliquer(values, fonction):
    import json
    v = json.loads(json.dumps(values))
    return constrain(fonction(v))


def cle_choisie(values, defaut):
    """Position du module marqué par un remplacement qui change la largeur (marque retirée), sinon
    defaut."""
    for i, t in enumerate((values.get("modules") or {}).get("troncons") or []):
        for k, m in enumerate(t):
            if m.pop("_choisi", None):
                return ("m", i, k)
    return defaut


def changer(oid, choisir_type=None):
    """Commande Curiosity sur une pièce de cuisine sélectionnée : remplaçants du module (même place),
    ou réglages de toute la cuisine pour le plan de travail. Un seul Ctrl+Z (la commande ouvre
    l'enregistrement d'annulation)."""
    import json
    doc = sc.doc
    o = doc.Objects.FindId(oid)
    values = json.loads(o.Attributes.GetUserString(core.USER_PARAMS) or "{}")
    cle = _cle_de(o.Attributes.GetUserString(T_CLE))
    REGLAGES = u"Réglages de toute la cuisine…"
    choix = choix_pour(values, cle)
    libelles = [lab for lab, _f in choix] + [REGLAGES]
    titre = _libelle_piece(values, cle)
    rep = rs.ListBox(libelles, u"Remplacer sur place (les voisins et le plan de travail suivent)", titre) \
        if choix else REGLAGES
    if not rep:
        return None
    if rep == REGLAGES:
        libre = CF.est_libre(values)
        if not libre:
            values.setdefault("angles", "meuble")      # cuisine d'avant l'angle de transition : ses coins restent
            values.setdefault("facades", CF.ORIGINE)   # cuisine d'avant la 0.5.3 : ses façades restent tant qu'on n'en choisit pas d'autres
        spec_ = spec(ILOT if libre else None)
        spec_, v, remplacee = core.options_ou_type(spec_, values, doc, choisir_type)
        if v is None:
            return remplacee
        v = spec_["apres_options"](v, doc)
        if v is None:
            return None
        v = constrain(v)
        if libre:
            try:
                CI.de_valeurs(v)
            except CI.Refus as ex:         # l'îlot posé reste tel quel
                rs.MessageBox(u"Îlot impossible avec ces réglages : %s." % ex, 0, u"Curiosity")
                return None
    else:
        v = appliquer(values, choix[libelles.index(rep)][1])
    cle = cle_choisie(v, cle)
    v.pop("depart", None)                  # réglée par l'utilisateur : c'est d'elle qu'on partira quand la courbe changera
    moi, autres = _exemplaire(doc, o)
    if autres and not CF.est_libre(v) and _copie(moi, autres):
        separees = _separer(doc, moi)      # une copie : la modifier ne touche pas à l'original
        o = [p for p in separees if p.Id == o.Id][0]
        v["courbe"] = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))["courbe"]
    cid = o.Attributes.GetUserString(T_CUISINE)
    nid = regenerer(doc, cid, v, cle, ensemble(doc, o))
    if nid is None and cle != ("plan",):   # îlot : le découpage a changé, la pièce choisie n'existe plus
        restes = pieces_de(doc, cid)
        nid = restes[0].Id if restes else None
    if nid:
        rs.SelectObject(nid)
    print(u"Cuisine : %s -> %s." % (titre, rep))
    return nid
