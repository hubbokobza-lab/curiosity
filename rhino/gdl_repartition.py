# -*- coding: utf-8 -*-
"""Répartition de blocs : le cœur commun des générateurs (garde-corps, mur-rideau, dispositions).

Un générateur répartit des ÉLÉMENTS (poteau, barreau, panneau, lisse, meuble…) le long d'une
courbe ou sur une trame de surface. Chaque élément joue un RÔLE et vient d'une SOURCE :

    "gdl:<nom>"   composant GDL de Curiosity (ex. « gdl:Poteau de garde-corps 27 ») : exécuté à la
                  taille demandée (contexte d'hôte), une définition de bloc par taille ;
    "bloc:<nom>"  bloc Rhino du modèle : posé tel quel ou ajusté à la cellule ;
    ""            aucun élément.
    Un nom sans préfixe est lu comme un composant GDL (anciens réglages).

Le générateur reste UN objet Curiosity (un bloc dont la définition contient des références
aux blocs des éléments) : on le déplace, on le copie, on le modifie par la commande Curiosity.
Les sources sont dans ses paramètres (GDL_PARAMS) et recopiées en texte utilisateur
« Rôle <rôle> » : changer la source d'un rôle remplace l'élément sans redessiner le tracé, et
modifier un bloc Rhino (BlockEdit) modifie tous les générateurs qui l'utilisent.

Conventions : les générateurs calculent en mètres (comme build()) ; les définitions de blocs
sont dans l'unité du document. reference() fait la conversion.

Interface :
    sources_proposees(doc, composants, aucun)   options d'un paramètre « choice »
    bloc_depuis_selection(doc, nom)             géométrie sélectionnée -> "bloc:<nom>"
    resoudre_selections(doc, values, roles)     remplace les choix « Sélection… » par un bloc
    definition(doc, source, executer, cle)      -> InstanceDefinition (créée au besoin)
    boite(defn, k)                              boîte de la définition, en mètres
    le_long(pts, entraxe=None, nombre=None, ...) positions (point, tangente) sur une polyligne
    trame(srf, nu, nv)                          cellules (origine, X, Y) d'une surface (unité du document)
    repere(p, d) / ajuste(defn, k, origine, X, Y, Z, mode)   transformations (mètres)
    reference(defn, xf, k)                      élément de build() : (référence, couleur, "bloc")
    marquer(attr, values, roles) / roles(obj)   rôles en texte utilisateur
    remplacer(doc, oid, spec, role, source)     change le bloc d'un rôle sur un objet posé
    pose(defn, k, p, avant, ajuster=None)       bloc centré en plan, au sol, avant (-Y) vers « avant »
    alterner(sources, i, motif=None)            source de l'occurrence i (chaise A / chaise B…)

Variation le long de la répétition (comme les modificateurs des profils complexes d'Archicad) :
    une loi est un dict {"role", "param", "type", "a", "b", "pas", ...} (voir evaluer()) ;
    loi(lois) -> f(role, i, j, s, t, vals, p=None) -> vals   (signature commune avec mur-rideau)
    s, t : coordonnées normalisées 0..1 de l'occurrence (le long de la courbe / sur la trame),
    i, j : indices, p : position (Point3d, mètres) pour l'attracteur.
    Les paramètres TRANSFORMATIONS (rotation, échelles, décalage) valent pour n'importe quel bloc ;
    les autres sont des paramètres du composant GDL, qui est alors généré pour chaque valeur
    (quantifiée par « pas » pour ne pas créer un bloc par occurrence).
    transformation(vals) -> Transform ; parametres_gdl(vals) -> {nom: valeur}
"""
from __future__ import division, print_function, absolute_import
import math, json, hashlib, re, random
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
from System.Drawing import Color
import gdl_core as core
import gdl_maillage_leger
import gdl_quads

GDL, BLOC = "gdl:", "bloc:"
SELECTION = "selection:"            # valeur d'option : « Géométrie sélectionnée… »
PREFIXE_DEF = "Curiosity élément "  # définitions des éléments GDL
ROLE = "Rôle "                      # texte utilisateur : « Rôle poteau » = source


# ----------------------------------------------------------------------------
# Sources
# ----------------------------------------------------------------------------
SANS = "aucun"      # élément retiré par l'utilisateur (réglages « <rôle>_src » du garde-corps et du mur-rideau)


def nature(source):
    """("gdl", nom) | ("bloc", nom) | (None, "")"""
    s = source or ""
    if s == SANS:
        return None, ""
    if s[:len(BLOC)].lower() == BLOC:  # « bloc: » ou « BLOC: » (mur-rideau)
        return "bloc", s[len(BLOC):]
    if s.startswith(GDL):
        return "gdl", s[len(GDL):]
    if s.startswith(SELECTION) or not s:
        return None, ""
    return "gdl", s


_OBJET_CURIOSITY = re.compile(r".+_[0-9a-f]{10}$")  # définitions des objets Curiosity : id + hash


def _blocs_du_modele(doc):
    out = []
    for d in doc.InstanceDefinitions:
        if d is None or d.IsDeleted or d.IsReference:
            continue
        n = d.Name or ""
        if not n or n.startswith(PREFIXE_DEF) or n.startswith("*") or _OBJET_CURIOSITY.match(n):
            continue
        out.append(n)
    return sorted(out, key=lambda s: s.lower())


def sources_proposees(doc, composants, aucun=None, role=""):
    """Options d'un paramètre « choice » : [aucun] + composants GDL + blocs du modèle + sélection.

    composants : [(nom GDL, libellé)]. Les valeurs sont des sources (préfixées)."""
    opts = [("", aucun)] if aucun else []
    opts += [(GDL + n, lab) for n, lab in composants]
    if doc is not None:
        opts += [(BLOC + n, "Bloc : " + n) for n in _blocs_du_modele(doc)]
    opts.append((SELECTION + role, "Géométrie sélectionnée…"))
    return opts


def bloc_depuis_selection(doc, nom=None, invite="Géométrie de l'élément"):
    """Crée un bloc à partir d'objets choisis (les objets restent en place) -> "bloc:<nom>" ou None."""
    ids = rs.GetObjects(invite, preselect=True)
    if not ids:
        return None
    base = rs.GetPoint("Point de base de l'élément (pied, côté gauche)")
    if base is None:
        return None
    if not nom:
        nom = rs.StringBox("Nom du bloc", "Élément", "Nouveau bloc")
        if not nom:
            return None
    base_nom, i = nom, 2
    while doc.InstanceDefinitions.Find(nom) is not None:
        nom = "%s %d" % (base_nom, i)
        i += 1
    geoms, attrs = [], []
    for oid in ids:
        o = doc.Objects.FindId(oid)
        if o is None:
            continue
        geoms.append(o.Geometry.Duplicate())
        attrs.append(o.Attributes.Duplicate())
    if not geoms:
        return None
    idx = doc.InstanceDefinitions.Add(nom, "Élément Curiosity", rg.Point3d(base[0], base[1], base[2]), geoms, attrs)
    return BLOC + nom if idx >= 0 else None


def resoudre_selections(doc, values, roles):
    """Après la fenêtre d'options : chaque rôle réglé sur « Géométrie sélectionnée… » devient un bloc.
    Renvoie values (modifié) ou None si l'utilisateur annule."""
    for role in roles:
        v = values.get(role) or ""
        if v.startswith(SELECTION):
            src = bloc_depuis_selection(doc, invite="Géométrie de l'élément « %s »" % role.rpartition("__")[2])
            if src is None:
                return None
            values[role] = src
    return values


# ----------------------------------------------------------------------------
# Définitions
# ----------------------------------------------------------------------------
def _hash(obj):
    # IronPython (Rhino 7, RunPythonScript de Rhino 9) : json.dumps échoue sur un nom accentué
    # (« Canapé 27 ») avec ensure_ascii=True ; même parade que gdl_core._def_name.
    return hashlib.md5(json.dumps(obj, sort_keys=True, ensure_ascii=not core.IRONPYTHON).encode("utf-8")).hexdigest()[:10]


def definition(doc, source, executer=None, cle=None, habiller=None):
    """Définition de bloc de l'élément, ou None.

    bloc : la définition du modèle. gdl : executer(nom) -> [(géométrie en mètres, couleur, kind)],
    une définition par (nom, cle) — cle décrit la taille demandée (contexte d'hôte).
    habiller(doc, attributs, couleur) : matériau de rendu des pièces (mobilier de Curiosity)."""
    t, nom = nature(source)
    if t == "bloc":
        return doc.InstanceDefinitions.Find(nom)
    if t != "gdl" or executer is None:
        return None
    name = "%s%s %s" % (PREFIXE_DEF, nom, _hash([nom, cle, gdl_quads.VERSION]))
    d = doc.InstanceDefinitions.Find(name)
    if d is not None:
        return d
    k = core.unit_factor(doc)
    s = rg.Transform.Scale(rg.Point3d.Origin, k)
    geoms, attrs = [], []
    for geo, rgb, kind in executer(nom):
        if geo is None or kind == "guide":
            continue
        g = geo.Duplicate()
        g.Transform(s)
        a = rdo.ObjectAttributes()
        a.ObjectColor = Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))
        a.ColorSource = rdo.ObjectColorSource.ColorFromObject
        if habiller is not None:
            habiller(doc, a, rgb)
        geoms.append(g)
        attrs.append(a)
    if not geoms:
        return None
    gdl_maillage_leger.finir(doc, geoms, attrs)
    idx = doc.InstanceDefinitions.Add(name, "Composant %s" % nom, rg.Point3d.Origin, geoms, attrs)
    return doc.InstanceDefinitions[idx] if idx >= 0 else None


def boite(defn, k):
    """Boîte de la définition, en mètres (vide si la définition est vide)."""
    bb = rg.BoundingBox.Empty
    for o in defn.GetObjects():
        if isinstance(o, rdo.InstanceObject):  # bloc imbriqué
            b = boite(o.InstanceDefinition, 1.0)
            if b.IsValid:
                b.Transform(o.InstanceXform)
                bb.Union(b)
            continue
        bb.Union(o.Geometry.GetBoundingBox(True))
    if bb.IsValid and k != 1.0:
        bb.Transform(rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k))
    return bb


# ----------------------------------------------------------------------------
# Positions
# ----------------------------------------------------------------------------
def angles_vifs(pts, seuil=math.radians(10.0)):
    """Indices des sommets intérieurs où la direction tourne de plus de seuil (vrais angles du
    tracé). Les sommets d'une courbe libre découpée en polyligne tournent peu : ils n'en sont pas."""
    out = []
    for i in range(1, len(pts) - 1):
        u, v = pts[i] - pts[i - 1], pts[i + 1] - pts[i]
        if u.Length < 1e-9 or v.Length < 1e-9:
            continue
        if rg.Vector3d.VectorAngle(u, v) > seuil:
            out.append(i)
    return out


def le_long(pts, entraxe=None, nombre=None, debut=True, fin=True, sommets=False):
    """Positions [(Point3d, Vector3d tangente)] le long d'une polyligne (liste de Point3d).

    entraxe : écart maximal (arrondi pour tomber juste) ; nombre : nombre d'intervalles.
    sommets : un élément à chaque angle vif du tracé (plus de 10°), et chaque tronçon entre deux
    angles est réparti séparément. Les sommets d'une courbe libre découpée ne comptent pas."""
    if len(pts) < 2:
        return []
    ferme = len(pts) > 3 and pts[0].DistanceTo(pts[-1]) < 1e-6

    def nb(L):
        if nombre:
            return max(1, int(nombre))
        return max(1, int(math.ceil(L / max(1e-6, entraxe or L) - 1e-9)))

    def troncon(q, premier, dernier):
        pl = rg.PolylineCurve(q)
        L = pl.GetLength()
        n = nb(L)
        res = []
        for j in range(n + 1):
            if (j == 0 and not premier) or (j == n and not dernier):
                continue
            # Les bouts sont pris sur le domaine, pas par la longueur : L * n / n dépasse parfois L d'un bit,
            # LengthParameter échoue alors et rend 0, et le dernier élément se posait au départ du tracé
            # (un garde-corps ouvert se refermait par un panneau).
            dom = pl.Domain
            if j == 0 or j == n:
                t = dom.Min if j == 0 else dom.Max
            else:
                ok, t = pl.LengthParameter(L * j / n)
                if not ok:
                    t = dom.ParameterAt(j / n)
            res.append((pl.PointAt(t), pl.TangentAt(t)))
        return res

    if sommets:
        coupes = [0] + angles_vifs(pts) + [len(pts) - 1]
        out = []
        for c, (i0, i1) in enumerate(zip(coupes, coupes[1:])):
            premier = debut if c == 0 else True
            dernier = (fin and not ferme) if i1 == len(pts) - 1 else False
            out.extend(troncon(pts[i0:i1 + 1], premier, dernier))
        return out
    return troncon(pts, debut, fin and not ferme)


def trame(srf, nu, nv):
    """Cellules d'une surface (Surface ou BrepFace) : [(i, j, origine, X, Y)] avec X, Y les côtés
    de la cellule (approximation plane par ses coins), dans l'unité de la surface."""
    du, dv = srf.Domain(0), srf.Domain(1)
    out = []
    for i in range(int(nu)):
        for j in range(int(nv)):
            u0, u1 = du.ParameterAt(i / nu), du.ParameterAt((i + 1) / nu)
            v0, v1 = dv.ParameterAt(j / nv), dv.ParameterAt((j + 1) / nv)
            p00 = srf.PointAt(u0, v0)
            out.append((i, j, p00, srf.PointAt(u1, v0) - p00, srf.PointAt(u0, v1) - p00))
    return out


def repere(p, d):
    """Origine en p, axe x selon la direction horizontale d (axe z vertical)."""
    ang = math.atan2(d.Y, d.X)
    return rg.Transform.Multiply(rg.Transform.Translation(p.X, p.Y, p.Z),
                                 rg.Transform.Rotation(ang, rg.Vector3d.ZAxis, rg.Point3d.Origin))


def ajuste(defn, k, origine, X, Y=None, Z=None, mode="xz"):
    """Transformation qui pose la définition dans une cellule.

    k : unité de la cellule — core.unit_factor(doc) si elle est en mètres (build()), 1.0 si elle est
    dans l'unité du document (trame d'une surface Rhino, instances posées directement).

    origine, X, Y, Z : coin et côtés de la cellule (Y, Z facultatifs : profondeur, hauteur).
    mode : axes ajustés à la taille de la cellule parmi « x », « y », « z » (les autres gardent
    la taille du bloc). Le bloc est calé par le coin bas-gauche de sa boîte."""
    bb = boite(defn, k)
    if not bb.IsValid:
        return rg.Transform.Identity
    ex = rg.Vector3d(X)
    ey = rg.Vector3d(Y) if Y is not None else rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, ex)
    ez = rg.Vector3d(Z) if Z is not None else rg.Vector3d.CrossProduct(ex, ey)
    tailles = []
    for axe, v, lo, hi in (("x", ex, bb.Min.X, bb.Max.X), ("y", ey, bb.Min.Y, bb.Max.Y), ("z", ez, bb.Min.Z, bb.Max.Z)):
        L = v.Length
        tailles.append(L / (hi - lo) if (axe in mode and hi - lo > 1e-9 and L > 1e-9) else 1.0)
    for v in (ex, ey, ez):
        v.Unitize()
    # bloc : coin bas-gauche à l'origine, puis mise à l'échelle, puis repère de la cellule
    cal = rg.Transform.Translation(-bb.Min.X if "x" in mode else 0.0,
                                   -bb.Min.Y if "y" in mode else 0.0,
                                   -bb.Min.Z if "z" in mode else 0.0)
    ech = rg.Transform.Scale(rg.Plane.WorldXY, tailles[0], tailles[1], tailles[2])
    rep = rg.Transform.PlaneToPlane(rg.Plane.WorldXY, rg.Plane(rg.Point3d(origine), ex, ey))
    if ez * rg.Vector3d.CrossProduct(ex, ey) < 0:  # repère indirect : on retourne z
        rep = rg.Transform.Multiply(rep, rg.Transform.Scale(rg.Plane.WorldXY, 1, 1, -1))
    return rg.Transform.Multiply(rep, rg.Transform.Multiply(ech, cal))


def reference(defn, xf, k):
    """Élément de build() : la définition posée par xf (en mètres). ensure_definition met ensuite
    tout à l'échelle du document (k) : on compense pour que le bloc garde sa taille."""
    x = rg.Transform.Multiply(xf, rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k))
    return (rg.InstanceReferenceGeometry(defn.Id, x), (200, 200, 200), "bloc")


# ----------------------------------------------------------------------------
# Rôles
# ----------------------------------------------------------------------------
def marquer(attr, values, roles):
    for role in roles:
        attr.SetUserString(ROLE + role, values.get(role) or "")


def roles(obj):
    """{rôle: source} lus sur un objet posé."""
    out = {}
    for key in obj.Attributes.GetUserStrings().AllKeys:
        if key.startswith(ROLE):
            out[key[len(ROLE):]] = obj.Attributes.GetUserString(key)
    return out


def remplacer(doc, oid, spec, role, source):
    """Remplace le bloc d'un rôle sur un générateur posé (même tracé, mêmes réglages).
    source : "gdl:<nom>", "bloc:<nom>" ou "" (aucun). Renvoie l'id du nouvel objet."""
    obj = doc.Objects.FindId(oid)
    if obj is None or obj.Attributes.GetUserString(core.USER_ID) != spec["id"]:
        return None
    values = json.loads(obj.Attributes.GetUserString(core.USER_PARAMS))
    values[role] = source
    old = obj.InstanceDefinition
    idx, _name = core.ensure_definition(doc, spec, values)
    attr = obj.Attributes.Duplicate()
    core._tag(attr, spec, values)
    new_id = doc.Objects.AddInstanceObject(idx, obj.InstanceXform, attr)
    doc.Objects.Delete(obj, True)
    core.effacer_bloc(doc, old, spec["id"])
    return new_id


# ----------------------------------------------------------------------------
# Lois de variation
# ----------------------------------------------------------------------------
LOIS = [("lineaire", "Linéaire (du début à la fin)"), ("graphe", "Courbe (graphe)"), ("sinus", "Sinus"),
        ("attracteur", "Distance à un point"), ("aleatoire", "Aléatoire")]
# Paramètres valables pour tout bloc (appliqués à la pose) ; les autres vont au composant GDL.
TRANSFORMATIONS = [("rotation", "Rotation (°)"), ("echelle", "Échelle"), ("echelle_x", "Échelle en x"),
                   ("echelle_y", "Échelle en y"), ("echelle_z", "Échelle en z"), ("decalage_z", "Décalage vertical (m)")]
_TRANSFO = set(n for n, _l in TRANSFORMATIONS)


def graphe(points):
    """Points d'un graphe : liste [[x, y], …] ou texte « 0:0 0.5:1 1:0 » (x et y entre 0 et 1)."""
    if isinstance(points, (list, tuple)):
        pts = [(float(x), float(y)) for x, y in points]
    else:
        pts = []
        for tok in (points or "").replace(",", " ").replace(";", " ").split():
            if ":" in tok:
                x, y = tok.split(":", 1)
                pts.append((float(x), float(y)))
    pts.sort()
    return pts or [(0.0, 0.0), (1.0, 1.0)]


def _interpole(pts, u):
    if u <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if u <= x1:
            return y0 if x1 - x0 < 1e-12 else y0 + (y1 - y0) * (u - x0) / (x1 - x0)
    return pts[-1][1]


def evaluer(loi, s, t=0.0, i=0, j=0, p=None):
    """Valeur d'une loi pour une occurrence. Champs de la loi :
    type      lineaire | graphe | sinus | attracteur | aleatoire
    a, b      valeurs extrêmes (la loi donne f entre 0 et 1, la valeur est a + (b - a) f)
    axe       « s » (le long, défaut) ou « t » (sur la hauteur de la trame)
    points    graphe : [[x, y], …] ou « 0:0 0.5:1 1:0 »
    periodes, phase   sinus : nombre de périodes sur la longueur, déphasage (en périodes)
    attracteur, rayon distance : point [x, y, z] en mètres (ou [s, t] sans position), f = d / rayon
    graine    aléatoire : même graine -> mêmes valeurs
    pas       quantification (0 : aucune)"""
    typ = loi.get("type") or "lineaire"
    u = t if loi.get("axe") == "t" else s
    if typ == "graphe":
        f = _interpole(graphe(loi.get("points")), u)
    elif typ == "sinus":
        f = 0.5 + 0.5 * math.sin(2 * math.pi * (u * float(loi.get("periodes") or 1.0) + float(loi.get("phase") or 0.0)))
    elif typ == "attracteur":
        c = list(loi.get("attracteur") or [0.0, 0.0, 0.0])
        if p is not None:
            q = (p.X, p.Y, p.Z)
        else:
            q = (s, t, 0.0)
        c = (c + [0.0, 0.0, 0.0])[:3]
        d = math.sqrt(sum((q[n] - c[n]) ** 2 for n in range(3)))
        f = min(1.0, d / max(1e-9, float(loi.get("rayon") or 1.0)))
    elif typ == "aleatoire":
        f = random.Random(int(loi.get("graine") or 0) * 1000003 + int(i) * 1009 + int(j)).random()
    else:
        f = u
    a, b = float(loi.get("a") or 0.0), float(loi.get("b") if loi.get("b") is not None else 1.0)
    v = a + (b - a) * f
    pas = float(loi.get("pas") or 0.0)
    if pas > 0:
        v = round(v / pas) * pas
    return round(v, 6)


def loi(lois):
    """Fonction f(role, i, j, s, t, vals, p=None) -> vals : applique les lois du rôle.
    Sans loi, c'est l'identité."""
    lois = [l for l in (lois or []) if l and l.get("param")]

    def f(role, i, j, s, t, vals, p=None):
        out = dict(vals or {})
        for l in lois:
            if l.get("role") in (None, "", role):
                out[l["param"]] = evaluer(l, s, t, i, j, p)
        return out
    return f


def transformation(vals):
    """Transformation dans le repère de l'élément (à composer à droite de sa pose) :
    décalage vertical, rotation autour de z, échelles (pied de l'élément fixe)."""
    g = lambda n, d: float(vals.get(n)) if vals.get(n) is not None else d
    e = g("echelle", 1.0)
    ech = rg.Transform.Scale(rg.Plane.WorldXY, e * g("echelle_x", 1.0), e * g("echelle_y", 1.0), e * g("echelle_z", 1.0))
    rot = rg.Transform.Rotation(math.radians(g("rotation", 0.0)), rg.Vector3d.ZAxis, rg.Point3d.Origin)
    dz = rg.Transform.Translation(0, 0, g("decalage_z", 0.0))
    return rg.Transform.Multiply(dz, rg.Transform.Multiply(rot, ech))


def parametres_gdl(vals):
    """Paramètres destinés au composant GDL (tout sauf les transformations)."""
    return dict((n, v) for n, v in (vals or {}).items() if n not in _TRANSFO)


# ----------------------------------------------------------------------------
# Pose sur un repère quelconque (dispositions de mobilier)
# ----------------------------------------------------------------------------
def pose(defn, k, p, avant, ajuster=None):
    """Transformation qui pose un bloc en p, sa face avant tournée vers la direction avant.

    Convention Archicad : la boîte du bloc est centrée en plan sur p, posée au sol (z min en p.Z),
    et l'avant du bloc est son côté -Y. ajuster : (largeur, profondeur, hauteur) imposées, None pour
    garder une dimension (même unité que p, k comme pour ajuste())."""
    bb = boite(defn, k)
    if not bb.IsValid:
        return rg.Transform.Translation(p.X, p.Y, p.Z)
    c = bb.Center
    cal = rg.Transform.Translation(-c.X, -c.Y, -bb.Min.Z)
    tx, ty, tz = (ajuster or (None, None, None))
    d = bb.Diagonal
    ech = rg.Transform.Scale(rg.Plane.WorldXY,
                             tx / d.X if tx and d.X > 1e-9 else 1.0,
                             ty / d.Y if ty and d.Y > 1e-9 else 1.0,
                             tz / d.Z if tz and d.Z > 1e-9 else 1.0)
    a = rg.Vector3d(avant.X, avant.Y, 0.0)
    ang = math.atan2(a.Y, a.X) + math.pi / 2 if a.Length > 1e-12 else 0.0  # -Y du bloc -> avant
    rep = rg.Transform.Multiply(rg.Transform.Translation(p.X, p.Y, p.Z),
                                rg.Transform.Rotation(ang, rg.Vector3d.ZAxis, rg.Point3d.Origin))
    return rg.Transform.Multiply(rep, rg.Transform.Multiply(ech, cal))


def alterner(sources, i, motif=None):
    """Source de l'occurrence i quand un rôle alterne entre plusieurs sources.
    motif : indices dans sources, répétés (ex. [0, 0, 1] : A A B A A B…) ; défaut : une sur deux…"""
    sources = [s for s in (sources or [])]
    if not sources:
        return ""
    m = motif or list(range(len(sources)))
    return sources[m[int(i) % len(m)] % len(sources)]
