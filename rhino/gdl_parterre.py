# -*- coding: utf-8 -*-
"""Parterre de sièges face à une scène : la salle est un contour fermé (ou une surface de niveau), la scène une ligne droite ou
courbe. L'outil remplit la salle de rangs tournés vers la scène, laisse les allées et les places PMR, et compte les places.
Calcul : parterre_plan.py ; fenêtre : parterre_habillage.py ; mode d'emploi : docs/generateur-parterre.md.

Un siège est une chaise du mobilier, un fauteuil fixe dessiné ici, un bloc du dessin, ou rien (emplacements au sol).
Python 2.7 (Rhino 7) et 3 (Rhino 8 et 9)."""
from __future__ import division, print_function, absolute_import
import json
import math
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_constance as C
import gdl_core as core
import gdl_disposer
import gdl_dispositions as GM
import gdl_emprise as E
import gdl_lien
import gdl_matieres as mt
import gdl_mobilier_pieces as mp
import gdl_repartition as R
import gdl_suivi
import parterre_habillage as PH
import parterre_plan as PP
from gdl_core import P

ID = "CURIOSITY-Parterre"
PREFIX = "PARTERRE:"
NOM = "Parterre de sièges face à une scène"
VERSION = "1"
LIEN_SALLE = gdl_disposer.LIEN_COURBE       # même clé que la disposition dans une emprise : « Changer de type… » la lit
LIEN_SCENE = "Curiosity Scène"              # scène, puis poteaux, séparés par des virgules
ROLES = ("siege", "pmr")
FIXES = {"parterre:fixe": ("Fauteuil fixe, assise baissée", (0.56, 0.66, 0.92)),
         "parterre:fixe_releve": ("Fauteuil fixe, assise relevée", (0.56, 0.42, 0.92))}
MODELES = [("gen:Chaise empilable", "Chaise empilable")] + [(n, FIXES[n][0]) for n in sorted(FIXES)] + [c for c in GM.CHAISES if c[0] != "gen:Chaise empilable"]
ASSISES = GM.CATALOGUE["chaise"]
AU_SOL = (90, 90, 90)
SOBRE = 250             # au-delà, l'aperçu montre des sièges simplifiés : la fenêtre reste vive
_dernier = {"plan": None, "calcul": None, "msg": ""}
_memoire = [None, None]


# ----------------------------------------------------------------------------
# Les sièges
# ----------------------------------------------------------------------------
def fauteuil(releve):
    """Fauteuil de salle fixé au sol : piètement, assise, dossier et deux accoudoirs. Avant en y = 0."""
    A, B, Z = FIXES["parterre:fixe_releve" if releve else "parterre:fixe"][1]
    tissu, coque, y1 = mt.VELOURS_TAUPE, mt.NOYER_FONCE, B
    d0 = y1 - 0.108 - (Z - 0.40) * 0.30  # pied du dossier : son dos arrive juste à la profondeur annoncée
    penche = lambda x, y, z: rg.Point3d(x, y + (z - 0.36) * 0.30, z)         # dossier incliné
    out = [(mp.bloc(0.07, A - 0.07, d0, d0 + 0.09, 0.38, Z, 0.03, 2, pose=penche), tissu, "siege"),
           (mp.bloc(0.075, A - 0.075, d0 + 0.09, d0 + 0.108, 0.34, Z - 0.04, 0.004, 1, pose=penche), coque, "siege")]
    if releve:
        out.append((mp.bloc(0.07, A - 0.07, 0.02, 0.11, 0.36, 0.80, 0.03, 2), tissu, "siege"))
    else:
        out.append((mp.bloc(0.07, A - 0.07, 0.0, d0 + 0.02, 0.36, 0.46, 0.035, 2), tissu, "siege"))
    p0 = 0.0 if releve else 0.10
    for x in (0.0, A - 0.055):           # accoudoirs, portés chacun par un montant et une platine
        out.append((mp.bloc(x, x + 0.055, p0, y1 - 0.06, 0.60, 0.635, 0.010, 1), coque, "siege"))
        out.append((mp.bloc(x + 0.014, x + 0.041, p0 + 0.10, y1 - 0.12, 0.012, 0.60, 0.004, 1), mt.ACIER_NOIR, "siege"))
        out.append((mp.bloc(x + 0.002, x + 0.053, p0 + 0.06, y1 - 0.08, 0.0, 0.012, 0.003, 1), mt.ACIER_NOIR, "siege"))
    return mt.plaquer_tout(out)


def _dessiner(nom, dims=None):
    return fauteuil(nom.endswith("releve")) if nom in FIXES else GM._run(nom, dims)


def _definition(doc, source):
    nat, nom = R.nature(source)
    if nat != "gdl":
        return R.definition(doc, source)
    return R.definition(doc, source, _dessiner, [], mt.habiller)


_TAILLES = {}


def taille(doc, source):
    """(largeur, profondeur, hauteur) du siège en mètres, ou None s'il n'y en a pas."""
    nat, nom = R.nature(source)
    if nat is None:
        return None
    if nom in FIXES:
        return FIXES[nom][1]
    if nom.startswith(GM.GEN):
        if nom not in _TAILLES:
            _TAILLES[nom] = GM._taille_mobilier(nom, {})
        t = _TAILLES[nom]
        return t if t[0] > 0 else None
    d = _definition(doc, source)
    bb = R.boite(d, core.unit_factor(doc)) if d is not None else None
    return (bb.Diagonal.X, bb.Diagonal.Y, bb.Diagonal.Z) if bb is not None and bb.IsValid else None


# ----------------------------------------------------------------------------
# Construction
# ----------------------------------------------------------------------------
def _deux(pts):
    return [(p[0], p[1]) for p in pts or []]


def _obstacles(v):
    return [_deux(q) for q in list(v.get("trous") or []) + list(v.get("poteaux") or [])]


def calcul(values):
    """Le plan de ces réglages ; gardé tant qu'ils ne changent pas (aperçu, pose, compteur : un seul calcul)."""
    v = dict((n, values.get(n)) for n in list(PP.DEFAUT) + ["salle", "scene", "trous", "poteaux"])
    t = taille(sc.doc, values.get("siege"))
    if t:
        v["largeur"], v["profondeur"] = t[0], t[1]
    cle = json.dumps(v, sort_keys=True, default=str)
    if _memoire[0] != cle:
        pl = PP.calculer(_deux(v["salle"]), _obstacles(v), _deux(v["scene"]), v, [_deux(q) for q in v.get("poteaux") or []])
        _memoire[:] = [cle, pl]
    return _memoire[1]


def _cadre(coins):
    return rg.PolylineCurve([rg.Point3d(x, y, 0.0) for x, y in coins + coins[:1]])


def _simplifies(sieges, h):
    """Tous les sièges en un maillage : une assise et un dossier chacun."""
    m = rg.Mesh()
    for s in sieges:
        (ax, ay), (bx, by), (cx, cy), (dx, dy) = s["coins"]
        q = lambda u, v: (ax + (bx - ax) * u + (dx - ax) * v, ay + (by - ay) * u + (dy - ay) * v)
        for v0, v1, z0, z1 in ((0.0, 0.9, 0.42 * h / 0.76, 0.46 * h / 0.76), (0.88, 1.0, 0.46 * h / 0.76, h)):
            n = m.Vertices.Count
            for z in (z0, z1):
                for u, w in ((0.04, v0), (0.96, v0), (0.96, v1), (0.04, v1)):
                    x, y = q(u, w)
                    m.Vertices.Add(x, y, z)
            for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                m.Faces.AddFace(n + f[0], n + f[1], n + f[2], n + f[3])
    m.Normals.ComputeNormals()
    m.Compact()
    return m


def _construire(values, apercu=False):
    _dernier.update({"plan": None, "calcul": None, "msg": ""})
    doc = sc.doc
    if not values.get("salle") or not values.get("scene"):
        return []
    try:
        pl = calcul(values)
    except PP.Refus as ex:
        _dernier["msg"] = u"%s" % ex
        return []
    _dernier["calcul"] = pl
    _dernier["plan"] = PH.plan(pl, _deux(values["salle"]), _obstacles(values))
    k, out = core.unit_factor(doc), []

    def poser(source, s, kind):
        d = _definition(doc, source)
        if d is None:
            return False
        base = R.pose(d, k, rg.Point3d.Origin, rg.Vector3d(0, -1, 0))
        xf = core.xf_mul(rg.Transform.Translation(s["x"], s["y"], 0.0),
                         rg.Transform.Rotation(math.radians(s["rotation"]), rg.Vector3d.ZAxis, rg.Point3d.Origin), base)
        g, rgb, _k = R.reference(d, xf, k)
        out.append((g, rgb, kind))
        return True
    src, t = values.get("siege"), taille(doc, values.get("siege"))
    if t and apercu and len(pl["sieges"]) > SOBRE:
        out.append((_simplifies(pl["sieges"], t[2]), (170, 150, 120), "siege"))
    else:
        for s in pl["sieges"]:
            if not t or not poser(src, s, "siege"):
                out.append((_cadre(s["coins"]), AU_SOL, "siege"))
    for s in pl["pmr"]:
        out.append((_cadre(s["coins"]), (31, 97, 196), "pmr"))           # l'emplacement est toujours tracé au sol
        if R.nature(values.get("pmr"))[0]:
            poser(values["pmr"], s, "pmr")
    return out


def build(values):
    return _construire(values)


def annonce(values):
    """Ce qui est dit à la pose et rangé dans le texte utilisateur."""
    pl = calcul(values)
    return u"%s, en %s" % (PP.compte(pl), PP.pluriel(pl["rangs"], "rang", "rangs"))


def _textes(values):
    """Le compte des places, et le lien vers la salle, la scène et les poteaux."""
    out, liens = {}, [str(l) for l in values.get("liens") or []]
    if len(liens) > 1:
        f = gdl_suivi.repere_de(values)
        out = gdl_suivi.textes(sc.doc, liens, gdl_suivi.repere(sc.doc, f, f[3]))
        out[LIEN_SALLE], out[LIEN_SCENE] = liens[0], ",".join(liens[1:])
    try:
        pl = calcul(values)
    except PP.Refus:
        return out
    return dict(out, **{"Places": "%d" % (len(pl["sieges"]) + len(pl["pmr"])), "Places PMR": "%d" % len(pl["pmr"])})


# ----------------------------------------------------------------------------
# Salle, scène, poteaux
# ----------------------------------------------------------------------------
def lire(doc, salle, face, scene, poteaux=()):
    """(salle, trous, scène, poteaux, niveau) en mètres, dans le repère du document. Lève Refus avec ce qu'il faut faire."""
    try:
        pts, trous, _f = gdl_disposer.lire_emprise(doc, salle, face)
    except E.Refus as ex:
        raise PP.Refus(u"%s" % ex)
    zs = [p[2] for p in pts]
    if max(zs) - min(zs) > 0.01:
        raise PP.Refus("La salle doit être de niveau : désignez son contour au sol, ou un sol horizontal.")
    k = core.unit_factor(doc)
    o = doc.Objects.FindId(scene) if scene else None
    if o is None or not isinstance(o.Geometry, rg.Curve):
        raise PP.Refus("La ligne de scène est introuvable : tracez une ligne ouverte, droite ou courbe, au bord de la scène.")
    if o.Geometry.IsClosed:
        raise PP.Refus("La ligne de scène est fermée : tracez seulement le bord de la scène tourné vers le public, en ligne ouverte.")
    ligne, pots = gdl_disposer._points(o.Geometry, k), []
    for i in poteaux:
        q = doc.Objects.FindId(i) if i else None
        if q is None:
            continue
        if isinstance(q.Geometry, rg.Curve):
            if not q.Geometry.IsClosed:
                raise PP.Refus("Un poteau est une courbe ouverte : fermez-la.")
            pots.append(gdl_disposer._points(q.Geometry, k))
        else:                                   # volume : son encombrement en plan
            b = q.Geometry.GetBoundingBox(True)
            pots.append([(x / k, y / k, 0.0) for x, y in ((b.Min.X, b.Min.Y), (b.Max.X, b.Min.Y), (b.Max.X, b.Max.Y), (b.Min.X, b.Max.Y))])
    return pts, trous, ligne, pots, min(zs)


def _ranger(values, lu, o):
    """o : origine du parterre, et l'angle dont sa salle a tourné depuis la pose, s'il y en a un."""
    pts, trous, ligne, pots, _z = lu
    f = list(o) + [0.0] * (4 - len(o))
    plat = lambda q: [[p[0], p[1], 0.0] for p in C.dans(f, q)]
    values["salle"], values["scene"] = plat(pts), plat(ligne)
    values["trous"], values["poteaux"] = [plat(q) for q in trous], [plat(q) for q in pots]
    gdl_suivi.ranger_repere(values, f)
    return values


def _guid(t):
    import System
    try:
        return t if isinstance(t, System.Guid) else System.Guid(str(t))
    except Exception:
        return None


def _trier(doc, objets):
    """Ce qui est déjà sélectionné : (salle, scène, poteaux). La salle est le plus grand contour fermé, la scène la seule courbe ouverte."""
    fermees, ouvertes = [], []
    for i in objets:
        o = doc.Objects.FindId(_guid(i))
        g = o.Geometry if o is not None else None
        if isinstance(g, rg.Curve):
            (fermees if g.IsClosed else ouvertes).append(o)
        elif isinstance(g, (rg.Brep, rg.Extrusion)):
            fermees.append(o)

    def etendue(o):
        d = o.Geometry.GetBoundingBox(True).Diagonal
        return d.X * d.Y
    fermees.sort(key=etendue)
    salle = fermees.pop() if fermees else None
    if salle is None or len(ouvertes) != 1:
        return None
    if isinstance(salle.Geometry, (rg.Brep, rg.Extrusion)):
        b = salle.Geometry if isinstance(salle.Geometry, rg.Brep) else salle.Geometry.ToBrep()
        if b is None or b.Faces.Count != 1:
            return None                       # quelle face ? on la fait cliquer
    return (salle.Id, None), ouvertes[0].Id, [o.Id for o in fermees]


def designer(doc):
    """((salle, face), scène, [poteaux]), ou None. Salle et ligne de scène sélectionnées d'avance : aucune question."""
    pris = _trier(doc, rs.SelectedObjects() or [])
    if pris is not None:
        return pris
    choix = gdl_disposer.designer(doc, "Salle : contour fermé, ou sol à remplir de sièges")
    if not choix:
        return None
    rs.UnselectAllObjects()
    scene = rs.GetObject("Ligne de scène : le bord de la scène, droit ou courbe", rs.filter.curve)
    if scene is None:
        return None
    poteaux = rs.GetObjects("Poteaux à éviter : contours fermés ou volumes (Entrée : aucun)", rs.filter.curve | rs.filter.surface | rs.filter.polysurface)
    return choix, scene, [p for p in poteaux or [] if p not in (scene, choix[0])]


def creer(spec_, cid=None, values=None):
    """cid : (salle, face, scène, [poteaux]) déjà désignés (pilotage par script) ; sinon on les demande."""
    doc = sc.doc
    values = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    if cid is None:
        r = designer(doc)
        if r is None:
            return None
        (salle, face), scene, poteaux = r
    else:
        salle, face, scene, poteaux = cid
    try:
        lu = lire(doc, _guid(salle), face, _guid(scene), [_guid(p) for p in poteaux or ()])
        n = float(len(lu[0]))
        o = (sum(p[0] for p in lu[0]) / n, sum(p[1] for p in lu[0]) / n, lu[4])
        values = _ranger(values, lu, o)
        calcul(values)
    except PP.Refus as ex:
        rs.MessageBox(u"Parterre impossible : %s" % ex, 0, "Curiosity")
        return None
    values["liens"] = [gdl_disposer.ecrire_lien(salle, face), str(scene)] + [str(p) for p in poteaux or ()]
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    values = spec_["apres_options"](values, doc)
    if values is None:
        return None
    pl = calcul(values)
    if not pl["sieges"] and not pl["pmr"]:
        rs.MessageBox("Aucune place ne tient dans cette salle avec ces réglages : rien n'a été posé.", 0, "Curiosity")
        return None
    idx, _name = core.ensure_definition(doc, spec_, values)
    k = core.unit_factor(doc)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    oid = gdl_suivi.signer(doc, doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), attr))
    print(u"Parterre : %s." % annonce(values))
    for c in PP.constat(pl):
        print(u"Parterre, à revoir : %s (%s)." % (c["texte"], c["source"]))
    for c in PP.conseils(pl):
        print(u"Parterre : %s." % c["texte"])
    doc.Views.Redraw()
    return oid


def apres_options(values, doc):
    """Blocs désignés à la souris, puis salle, scène et poteaux relus : ils ont pu être retouchés depuis la pose."""
    values = R.resoudre_selections(doc, values, ROLES)
    if values is None:
        return None
    liens = values.get("liens") or []
    if len(liens) > 1:
        salle, face = gdl_disposer.lire_lien(liens[0])
        try:
            lu = lire(doc, _guid(salle), face, _guid(liens[1]), [_guid(p) for p in liens[2:]])
            v = _ranger(dict(values), lu, gdl_suivi.repere_de(values))
            calcul(v)
            values = v
        except PP.Refus as ex:           # courbe effacée ou devenue impossible : on garde celles mémorisées
            print(u"Parterre : géométrie d'origine non relue, l'ancienne est gardée (%s)" % ex)
        values["suit"] = 1               # posé avant de suivre sa salle : ses réglages changent, donc il est refait et reçoit le lien
    return contraindre(values)


# ----------------------------------------------------------------------------
# Le parterre suit sa salle, sa scène et ses poteaux (gdl_suivi)
# ----------------------------------------------------------------------------
def _liens(obj):
    a = obj.Attributes
    return [t.strip() for t in (a.GetUserString(LIEN_SALLE) or "").split(",") + (a.GetUserString(LIEN_SCENE) or "").split(",") if t.strip()]


def _refaire(doc, obj, liens, pose):
    values = json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")
    if len(liens) < 2:
        raise gdl_lien.Refus(u"la ligne de scène est introuvable")
    f0 = gdl_suivi.lire_repere(doc, pose) or gdl_suivi.repere_de(values)
    try:
        lu = lire(doc, _guid(gdl_disposer.lire_lien(liens[0])[0]), gdl_disposer.lire_lien(liens[0])[1], _guid(liens[1]), [_guid(p) for p in liens[2:]])
        avant = [values.get("salle") or [], values.get("scene") or []] + list(values.get("trous") or []) + list(values.get("poteaux") or [])
        apres = [lu[0], lu[2]] + lu[1] + lu[3]
        f, bloc = C.raccorder([p for q in avant for p in q], [(p[0], p[1], lu[4]) for q in apres for p in q], f0)
        bloc = bloc and [len(q) for q in avant] == [len(q) for q in apres]
        if bloc:                         # tout a été déplacé ou tourné ensemble : le parterre part avec, tel quel
            gdl_suivi.ranger_repere(values, f)
        else:
            f = [f0[0], f0[1], lu[4], f0[3]]
            values = _ranger(values, lu, f)
            pl = calcul(values)
            if not pl["sieges"] and not pl["pmr"]:
                raise PP.Refus("aucune place ne tient dans cette salle avec ces réglages")
    except PP.Refus as ex:
        raise gdl_lien.Refus(u"%s" % ex)
    values["liens"], values["suit"] = liens, 1
    spec_ = spec()
    attr = obj.Attributes.Duplicate()
    core._tag(attr, spec_, values)
    xf = gdl_suivi.repere(doc, f, f[3])
    if bloc:
        return gdl_lien._remplacer(doc, obj, obj.InstanceDefinition.Index, xf, attr)
    return gdl_suivi.refaire_bloc(doc, obj, gdl_suivi.nom_definition(doc, spec_, values), spec_["dialog_title"],
                                  lambda: core.geometries(doc, spec_, values), xf, attr)


def prendre_lien(doc, curve_ids=None):
    """Appelé par gdl_lien : les parterres dont la salle, la scène ou un poteau a changé sont refaits."""
    return gdl_suivi.prendre(doc, curve_ids, ID, _liens, _refaire, u"le parterre")


def contraindre(values, changed=""):
    v = dict(values)
    t = taille(sc.doc, v.get("siege"))
    if t:
        l, p = round(t[0], 4), round(t[1], 4)
        if changed == "siege":           # un autre siège : même jeu entre voisins, même passage entre rangs
            v["entraxe"] = round(l + max(0.0, float(v["entraxe"]) - float(v["largeur"])), 4)
            v["entre_rangs"] = round(p + max(0.01, float(v["entre_rangs"]) - float(v["profondeur"])), 4)
        v["largeur"], v["profondeur"] = l, p
    v["entraxe"] = max(float(v["entraxe"]), float(v["largeur"]))
    v["entre_rangs"] = max(float(v["entre_rangs"]), float(v["profondeur"]) + 0.01)
    return v


# ----------------------------------------------------------------------------
# Fiche
# ----------------------------------------------------------------------------
def _tabs():
    import gdl_fenetre as F
    d, L = PP.DEFAUT, "length"
    l, p, _h = GM._taille_mobilier(MODELES[0][0], {})
    return [
        ("Salle", [P("recul", "Recul entre la scène et le premier rang", L, d["recul"], 0.0, 30.0),
                   P("retourner", "Public de l'autre côté de la scène", "bool", 0),
                   P("voir", "Retirer les places qui voient mal la scène", "bool", 1),
                   P("part_vue", "Part de la scène à voir, au moins (%)", "int", d["part_vue"], 1, 100),
                   P("forme", "Rangs", "choice", d["forme"], options=list(PP.FORMES)),
                   P("rayon", "Centre des arcs, derrière une scène droite", L, d["rayon"], 0.5, 200.0)]),
        ("Rangs", [P("entre_rangs", "Entre-rangs, d'axe en axe", L, 0.95, 0.3, 5.0), P("entraxe", "Entraxe des sièges", L, round(l + 0.05, 3), 0.3, 5.0),
                   P("quinconce", "Quinconce : un rang sur deux décalé", "bool", 0),
                   P("nb_rangs", "Nombre de rangs (0 : autant que possible)", "int", 0, 0, 400),
                   P("par_morceau", "Sièges au moins par morceau de rang", "int", PP.DEFAUT["par_morceau"], 1, 50),
                   P("par_rang", "Places par rang (0 : autant que possible)", "int", 0, 0, 1000)]),
        ("Allées", [P("centrales", "Allées perpendiculaires aux rangs", "int", d["centrales"], 0, 12), P("centrale", "Largeur de ces allées", L, d["centrale"], 0.0, 10.0),
                    P("laterales", "Allées latérales", "choice", d["laterales"], options=list(PP.LATERALES)), P("laterale", "Largeur des allées latérales", L, d["laterale"], 0.0, 10.0),
                    P("fond", "Passage derrière le dernier rang", L, d["fond"], 0.0, 10.0),
                    P("transversales", "Allées transversales, entre les rangs", "int", 0, 0, 10), P("transversale", "Largeur des allées transversales", L, d["transversale"], 0.0, 10.0)]),
        ("Sièges", [F.choix_bloc("siege", "Siège", MODELES, _dessiner, "Aucun (emplacements au sol)", R.GDL + MODELES[0][0], ASSISES),
                    P("largeur", "Largeur d'un emplacement", L, round(l, 4), 0.2, 3.0), P("profondeur", "Profondeur d'un emplacement", L, round(p, 4), 0.2, 3.0)]),
        ("Places PMR", [P("pmr_nombre", "Nombre de places PMR", "choice", d["pmr_nombre"], options=list(PP.PMR_NOMBRE)), P("nb_pmr", "Places PMR voulues", "int", d["nb_pmr"], 0, 200),
                        P("pmr_place", "Où les mettre", "choice", d["pmr_place"], options=list(PP.PMR_PLACE)),
                        P("pmr_largeur", "Largeur de l'emplacement", L, d["pmr_largeur"], 0.5, 3.0), P("pmr_profondeur", "Profondeur de l'emplacement", L, d["pmr_profondeur"], 0.5, 3.0),
                        F.choix_bloc("pmr", "Bloc posé dessus", [], _dessiner, "Aucun (emplacement libre)", "")]),
    ]


def spec(nom=None):
    return {"id": ID, "name": NOM, "dialog_title": "Options : parterre de sièges", "general": [], "tabs": _tabs(), "constrain": contraindre,
            "build": build, "apercu": lambda values: _construire(values, True), "creer": creer, "roles": ROLES, "version": VERSION,
            "reprise": lambda cur: dict({"voir": 0}, **cur),           # posé avant la 0.5.7 : il garde toutes ses places
            "apres_options": apres_options, "texte_utilisateur": _textes, "habillage": lambda s: PH.habillage(_dernier),
            "blocs_sources": lambda values: dict((r, values.get(r)) for r in ROLES),
            "meta": {"source": "Curiosity : parterre de sièges face à une scène", "licence": "CC BY 4.0"}}


def familles():
    import gdl_catalogue
    return {gdl_catalogue.DISPOSITIONS["parterre"]: {NOM: [(NOM, PREFIX + "parterre", None, "Essentiel", "Curiosity")]}}
