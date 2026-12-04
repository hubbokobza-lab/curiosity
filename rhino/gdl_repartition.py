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
"""
from __future__ import division, print_function, absolute_import
import math, json, hashlib, re
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
from System.Drawing import Color
import gdl_core as core

GDL, BLOC = "gdl:", "bloc:"
SELECTION = "selection:"            # valeur d'option : « Géométrie sélectionnée… »
PREFIXE_DEF = "Curiosity élément "  # définitions des éléments GDL
ROLE = "Rôle "                      # texte utilisateur : « Rôle poteau » = source


# ----------------------------------------------------------------------------
# Sources
# ----------------------------------------------------------------------------
def nature(source):
    """("gdl", nom) | ("bloc", nom) | (None, "")"""
    s = source or ""
    if s.startswith(BLOC):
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
            src = bloc_depuis_selection(doc, invite="Géométrie de l'élément « %s »" % role)
            if src is None:
                return None
            values[role] = src
    return values


# ----------------------------------------------------------------------------
# Définitions
# ----------------------------------------------------------------------------
def _hash(obj):
    return hashlib.md5(json.dumps(obj, sort_keys=True).encode("utf-8")).hexdigest()[:10]


def definition(doc, source, executer=None, cle=None):
    """Définition de bloc de l'élément, ou None.

    bloc : la définition du modèle. gdl : executer(nom) -> [(géométrie en mètres, couleur, kind)],
    une définition par (nom, cle) — cle décrit la taille demandée (contexte d'hôte)."""
    t, nom = nature(source)
    if t == "bloc":
        return doc.InstanceDefinitions.Find(nom)
    if t != "gdl" or executer is None:
        return None
    name = "%s%s %s" % (PREFIXE_DEF, nom, _hash([nom, cle]))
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
        geoms.append(g)
        attrs.append(a)
    if not geoms:
        return None
    idx = doc.InstanceDefinitions.Add(name, "Composant GDL %s" % nom, rg.Point3d.Origin, geoms, attrs)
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
def le_long(pts, entraxe=None, nombre=None, debut=True, fin=True, sommets=False):
    """Positions [(Point3d, Vector3d tangente)] le long d'une polyligne (liste de Point3d).

    entraxe : écart maximal (arrondi pour tomber juste) ; nombre : nombre d'intervalles.
    sommets : chaque segment est réparti séparément (un élément à chaque angle)."""
    if len(pts) < 2:
        return []
    ferme = len(pts) > 3 and pts[0].DistanceTo(pts[-1]) < 1e-6

    def nb(L):
        if nombre:
            return max(1, int(nombre))
        return max(1, int(math.ceil(L / max(1e-6, entraxe or L) - 1e-9)))

    out = []
    if sommets:
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            v = b - a
            n = nb(v.Length)
            for j in range(n):
                if i == 0 and j == 0 and not debut:
                    continue
                out.append((a + v * (j / n), v))
        if fin and not ferme:
            out.append((pts[-1], pts[-1] - pts[-2]))
        return out
    pl = rg.PolylineCurve(pts)
    L = pl.GetLength()
    n = nb(L)
    for j in range(n + 1):
        if (j == 0 and not debut) or (j == n and (not fin or ferme)):
            continue
        ok, t = pl.LengthParameter(L * j / n)
        out.append((pl.PointAt(t), pl.TangentAt(t)))
    return out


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
    try:
        if old is not None and not old.InUse(0):
            doc.InstanceDefinitions.Delete(old.Index, True, True)
    except Exception:
        pass
    return new_id
