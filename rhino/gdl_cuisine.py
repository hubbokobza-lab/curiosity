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
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import Eto.Forms as ef
import Eto.Drawing as ed
import System
import gdl_core as core
from gdl_core import P
import gdl_lib
import gdl_scene
import gdl_repartition as R
import gdl_cuisine_plan as C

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
def _run(nom, parametres=None):
    """Exécute un objet de la bibliothèque -> [(géométrie, couleur, kind)] en mètres."""
    lib = gdl_lib.library()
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
    return {"H": f("hauteur_bas", 0.9), "ep": f("epaisseur", 0.04), "deb": f("debord", 0.02),
            "prof": f("profondeur", 0.6), "ecart": f("ecart_hauts", 0.6), "angle": f("cote_angle", 1.0)}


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
    d = C.accorder(d, pts, r["prof"], r["angle"])
    d["cote"] = values.get("cote") or "droite"
    return d


def constrain(values, changed=""):
    v = dict(values)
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

    def source(self, role, propre=""):
        return propre or self.values.get(role) or DEFAUT.get(role, "")

    def definition(self, source, largeur=None, angle=None, profondeur=None):
        t, nom = R.nature(source)
        if t == "gdl":
            par = _parametres(nom, largeur, angle, profondeur)
            return R.definition(self.doc, source, lambda n: _run(n, par), sorted(par.items()))
        if t == "bloc":
            return R.definition(self.doc, source)
        return None

    def module(self, source, o, d, l, z, sommet=False, ajuster=False):
        """Pose un élément dans la case du module : meuble Archicad par son repère (dos sur le mur),
        tout autre élément centré dans la case, face avant vers la pièce. z : bas de l'élément, ou
        dessus de l'élément si sommet (évier, plaques affleurant le plan de travail)."""
        t, nom = R.nature(source)
        if t is None:
            return None
        meuble = t == "gdl" and _meuble(nom)
        defn = self.definition(source, l if meuble or nom in ELECTROMENAGER else None,
                               self.r["angle"] if meuble else None,
                               self.r["prof"] if meuble or nom in ELECTROMENAGER else None)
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
    crv = rg.PolylineCurve([rg.Point3d(p[0], p[1], 0.0) for p in contour + [contour[0]]])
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


def build(values):
    pts, z = trace(values)
    if len(pts) < 2:
        return []
    disp = values.get("modules")
    if not disp or disp.get("signature") != C.signature(pts):
        disp = disposition(values)
    out = []
    pose = _Pose(sc.doc, out, values)
    r = pose.r
    H, ep = r["H"], r["ep"]
    haut_plan = z + H + ep
    z_hauts = haut_plan + r["ecart"]
    hauts = bool(values.get("hauts", 1))
    ajuster = bool(values.get("ajuster", 0))
    mods, coins = C.placements(pts, disp, r["prof"], r["angle"])
    trous = []
    for p in mods:
        m, o, d = p["m"], p["o"], p["d"]
        t, l = m["type"], float(m["l"])
        n = C.droite(d)
        if t == "fileuse":
            c = (o[0] + d[0] * l / 2.0 + n[0] * (r["prof"] - 0.02) / 2.0, o[1] + d[1] * l / 2.0 + n[1] * (r["prof"] - 0.02) / 2.0)
            contour = [(c[0] + d[0] * sx * l / 2.0 + n[0] * sy * (r["prof"] - 0.02) / 2.0,
                        c[1] + d[1] * sx * l / 2.0 + n[1] * sy * (r["prof"] - 0.02) / 2.0)
                       for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for g in _dalle(contour, [], z, H):
                out.append((g, COUL_FILEUSE, "solid"))
        elif C.ROLE.get(t):
            role = C.ROLE[t]
            pose.module(pose.source(role, m.get("src")), o, d, l, z, ajuster=ajuster and t not in C.GRAND)
        # élément dans le plan de travail
        role_plan = C.SUR_PLAN.get(t)
        if role_plan:
            src = pose.source(role_plan, m.get("src_plan"))
            defn = pose.module(src, o, d, l, haut_plan, sommet=True)
            if defn is not None and role_plan == "evier":
                bb = _boite_xf(defn, pose.k)
                if bb is not None:
                    w = min(bb.Max.X - bb.Min.X, l) - 0.03
                    pp = min(bb.Max.Y - bb.Min.Y, r["prof"]) - 0.03
                    c = (o[0] + d[0] * l / 2.0 + n[0] * r["prof"] / 2.0, o[1] + d[1] * l / 2.0 + n[1] * r["prof"] / 2.0)
                    if w > 0.05 and pp > 0.05:
                        trous.append(_rect(c, d, n, w, pp))
        # élément haut
        if hauts and t not in C.GRAND:
            h = m.get("haut") or C.HAUT_DEFAUT.get(t, "haut")
            if h in ("haut", "hotte"):
                pose.module(pose.source(h, m.get("src_haut")), o, d, l, z_hauts, ajuster=ajuster)
    for c in coins:
        m = c["m"]
        if c["nature"] != "angle" or m.get("type") != "angle":
            continue
        pose.coin(pose.source("angle_bas", m.get("src")), c["o"], c["d_out"], z)
        if hauts:
            pose.coin(pose.source("angle_haut", m.get("src_haut")), c["o"], c["d_out"], z_hauts)
    # plan de travail continu (interrompu par les colonnes) et crédence
    for s0, s1 in C.intervalles_plan(pts, disp, r["prof"], r["angle"]):
        contour = C.bande(pts, s0, s1, r["prof"] + r["deb"])
        for g in _dalle(contour, trous, z + H, ep):
            out.append((g, COUL_PLAN, "solid"))
        if values.get("credence", 1):
            hc = float(values.get("hauteur_credence") or 0.0) or r["ecart"]
            for g in _dalle(C.bande(pts, s0, s1, 0.01), [], haut_plan, hc):
                out.append((g, COUL_CREDENCE, "solid"))
    return out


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

    def configurer(self, titre, m, defauts, coin=False):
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
        types = C.COINS if coin else C.TYPES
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
        an.Click += lambda s, e: self.Close(False)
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
        self.zone_src.Content = self.c_src if self.c_src is not None else self._lab(u"Aucun élément (case vide)")
        rp = "" if self.coin else C.SUR_PLAN.get(self._type_actuel(), "")
        self.c_plan = _choix_bloc(self.m.get("src_plan") or "", rp, lambda: self.defauts.get(rp, "")) if rp else None
        self.zone_plan.Content = self.c_plan
        rh = self._role_haut()
        self.c_haut = _choix_bloc(self.m.get("src_haut") or "", rh, lambda: self.defauts.get(rh, "")) if rh else None
        self.zone_haut.Content = self.c_haut if self.c_haut is not None else self._lab(u"Rien au-dessus")

    def _valeurs(self):
        m = dict(self.m)
        m["type"] = self._type_actuel()
        m["src"] = self.c_src.valeur() if self.c_src is not None else ""
        m["src_plan"] = self.c_plan.valeur() if self.c_plan is not None else ""
        m["src_haut"] = self.c_haut.valeur() if self.c_haut is not None else ""
        if not self.coin:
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
        self.Paint += F._sans_plantage(self._peindre)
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
        for i in C.coins_serres(pts, r["prof"], r["angle"]):
            msg = u"Coin %d : mur trop court pour le meuble d'angle (%g cm par mur), coin laissé vide" % (
                i + 1, round(r["angle"] * 100, 1))
            g.DrawText(police, ed.Color.FromArgb(190, 30, 30), 8, y, msg)
            y += 14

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
        if quoi == "module":
            m = self.disp["troncons"][i][k]
            titre = u"Module %d du tronçon %d : %s" % (k + 1, i + 1, C.LIBELLE.get(m["type"], m["type"]))
            dlg = DialogueModule().configurer(titre, m, self._defauts())
        else:
            m = self.disp["coins"][i]
            dlg = DialogueModule().configurer(u"Coin %d" % (i + 1), m, self._defauts(), coin=True)
        if not dlg.ShowModal(self):
            return
        if dlg.action == "partout":
            self._partout(quoi, dlg.m)
        elif quoi == "module":
            t = self.disp["troncons"][i]
            if dlg.action == "supprimer":
                del t[k]
            else:
                t[k] = dlg.m
            self._recalculer(i)
        else:
            self.disp["coins"][i] = dlg.m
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
    return [
        ("Meubles", [cb("bas"), cb("haut"), cb("colonne"), cb("angle_bas"), cb("angle_haut"),
                     P("ajuster", u"Ajuster les blocs à la largeur de leur case", "bool", 0)]),
        (u"Électroménager", [cb("evier"), cb("plaques"), cb("hotte"), cb("lave_vaisselle"), cb("frigo")]),
        ("Plan de travail", [
            P("epaisseur", u"Épaisseur du plan de travail", "length", 0.04, 0.01, 0.2),
            P("debord", u"Débord avant du plan de travail", "length", 0.02, 0.0, 0.2),
            P("credence", u"Crédence", "bool", 1),
            P("hauteur_credence", u"Hauteur de la crédence (0 : jusqu'aux hauts)", "length", 0.0, 0.0, 2.0),
        ]),
        ("Dimensions", [
            core.avance(P("hauteur_bas", u"Hauteur sous le plan de travail (meubles Archicad : 90 cm fixes)",
                          "length", 0.9, 0.5, 1.2)),
            P("profondeur", u"Profondeur des meubles bas (55 cm au moins : électroménager standard)",
              "length", 0.6, 0.55, 1.0),
            P("ecart_hauts", u"Écart entre le plan de travail et les hauts", "length", 0.6, 0.3, 1.5),
            core.avance(P("cote_angle", u"Longueur des meubles d'angle sur chaque mur", "length", 1.0, 0.6, 1.5)),
        ]),
    ]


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
        "meta": {"source": u"Éléments de cuisine et équipement ménager d'Archicad 27, assemblés par Curiosity",
                 "licence": u"CC BY 4.0, (c) GRAPHISOFT, interprété et modifié"},
    }


# ----------------------------------------------------------------------------
# Sélecteur et pose
# ----------------------------------------------------------------------------
def familles():
    lib = gdl_lib.library()
    part = lib.find("Meuble bas bloc 27")
    if part is None:
        return {}
    fam = [(nom, PREFIX + nom, part.path, "Essentiel", gdl_lib.ARCHICAD) for nom in (u"Complète", u"Sans hauts")]
    return {CATEGORIE: {u"Cuisine sur un tracé": fam}}


def _spec_preset(choix):
    p = choix[len(PREFIX):]
    return spec(None if p == u"Complète" else p)


def creer(spec_):
    import gdl_garde_corps
    doc = sc.doc
    cid = rs.GetObject(u"Tracé de la cuisine : la ligne du mur, contre laquelle se posent les meubles",
                       rs.filter.curve, preselect=True)
    if not cid:
        return None
    pts = gdl_garde_corps.polyligne(rs.coercecurve(cid), doc)
    if not pts or len(pts) < 2:
        rs.MessageBox(u"Courbe inutilisable pour une cuisine.")
        return None
    o = pts[0]
    values = core.defaults_of(spec_["tabs"], spec_["general"])
    values["courbe"] = [[round(x - o[0], 6), round(y - o[1], 6), round(z - o[2], 6)] for (x, y, z) in pts]
    values = constrain(values)
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    values = spec_["apres_options"](values, doc)
    if values is None:
        return None
    values = constrain(values)
    idx, _name = core.ensure_definition(doc, spec_, values)
    k = core.unit_factor(doc)
    xf = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    new_id = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Views.Redraw()
    return new_id
