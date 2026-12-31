# -*- coding: utf-8 -*-
"""Assemblage de tapis qui se chevauchent : un seul objet, ou des tapis séparés (docs/generateur-tapis.md).

La disposition est calculée par tapis_ensemble.py, l'empilement par tapis_plan.py. Chaque tapis garde le modèle, le poil et les
franges de gdl_tapis ; son tissu passe par-dessus l'épaisseur de ceux qui sont dessous. « Tapis séparés » pose autant
d'objets Tapis, réglables un par un, qui continuent de s'empiler entre eux."""
from __future__ import division, print_function, absolute_import
import json
import math
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_core as core
import gdl_tapis as T
import tapis_ensemble as EN
import tapis_motifs as MO
import tapis_plan as PL

ID = "TAPIS-ENSEMBLE"
PREFIX = ID + ":"
VERSION = "2"
MODELES_ENSEMBLE = {
    "berberes": (u"Berbères superposés", dict(disposition="pile", recouvrement=45), [("berbere_losanges", 2.0, 3.0), ("berbere_signes", 1.4, 2.2), ("damier", 1.2, 1.7)]),
    "persans": (u"Persans superposés", dict(disposition="decale", recouvrement=42), [("persan_medaillon", 2.0, 3.0), ("turkmene", 1.6, 2.3), ("caucasien", 1.4, 2.4)]),
    "kilims": (u"Patchwork de kilims", dict(disposition="patchwork", recouvrement=30, emprise_l=4.0, emprise_h=5.0), [("kilim_losanges", 1.4, 1.8), ("kilim_bandes", 1.4, 1.8), ("rayures", 1.4, 1.8), ("turkmene", 1.4, 1.8)]),
}
ORDRE = ["berberes", "persans", "kilims"]
DEFAUT = [("berbere_losanges", 2.0, 3.0), ("kilim_bandes", 1.6, 2.3), ("persan_botehs", 1.4, 2.0), ("damier", 1.2, 1.7), ("rayures", 1.2, 1.8), ("turkmene", 1.2, 1.7)]


def spec(modele=None):
    P, av = core.P, core.avance
    nom, r, L = MODELES_ENSEMBLE.get(modele) or MODELES_ENSEMBLE[ORDRE[0]]
    L = list(L)
    n = len(L)
    L += [d for d in DEFAUT if d[0] not in [q[0] for q in L]][:EN.MAXI - n]
    g = lambda c, d: r.get(c, d)
    general = [
        P("disposition", u"Disposition", "choice", g("disposition", "pile"), options=EN.DISPOSITIONS),
        P("nombre", u"Nombre de tapis", "int", n, 2, EN.MAXI),
        P("recouvrement", u"Recouvrement (%)", "int", g("recouvrement", 35), 0, 90),
        P("desordre", u"Désordre d'angle (degrés)", "int", g("desordre", 6), 0, 45),
        P("graine", u"Tirage n° (change la composition)", "int", 1, 1, 9999),
        P("emprise_l", u"Largeur de l'emprise", "length", g("emprise_l", 4.0), 0.5, 30.0),
        P("emprise_h", u"Longueur de l'emprise", "length", g("emprise_h", 5.0), 0.5, 30.0),
        P("poils", u"Poils", "choice", "modele", options=[("modele", u"Ceux de chaque modèle"), ("ras", u"Tous ras (fichier léger)")]),
        P("separes", u"Poser des tapis séparés, réglables un par un", "bool", 0),
    ]
    tabs = []
    for i, (m, a, b) in enumerate(L):
        k = "_%d" % (i + 1)
        tabs.append((u"Tapis %d" % (i + 1), [
            P("modele" + k, u"Modèle", "choice", m, options=[(c, MO.MODELES[c]["nom"]) for c in MO.ORDRE]),
            P("forme" + k, u"Forme", "choice", "rectangle", options=[("rectangle", u"Rectangle"), ("ovale", u"Ovale ou rond")]),
            P("larg" + k, u"Largeur", "length", a, 0.3, 10.0),
            P("long" + k, u"Longueur", "length", b, 0.3, 10.0),
            P("dx" + k, u"Pousser en largeur", "length", 0.0, -10.0, 10.0),
            P("dy" + k, u"Pousser en longueur", "length", 0.0, -10.0, 10.0),
            P("rot" + k, u"Tourner (degrés)", "int", 0, -180, 180),
            P("rang" + k, u"Rang dans la pile (0 : automatique)", "int", 0, 0, EN.MAXI)]))
    return {"id": ID, "name": u"Tapis superposés : " + nom, "dialog_title": u"Options des tapis superposés", "general": general, "tabs": tabs, "constrain": lambda v, c="": dict(v),
            "build": build, "creer": creer, "version": "ensemble" + VERSION, "habillage": _habillage, "meta": {"source": u"Générateur de tapis de Curiosity"}}


def _habillage(s):
    import tapis_habillage
    return tapis_habillage.habiller_ensemble(s, T, EN)


def familles():
    return {T.CATEGORIE: {u"Tapis superposés": [(MODELES_ENSEMBLE[c][0], PREFIX + c, None, "Essentiel", T.PROVENANCE) for c in ORDRE]}}


def reglages(modele=None, **autres):
    s = spec(modele)
    v = core.defaults_of(s["tabs"], s["general"])
    v.update(autres)
    return v


def _tapis(v, t):
    """Réglages d'un tapis de l'ensemble, ceux de sa fenêtre."""
    r = T.reglages(t["modele"], forme=t["forme"], largeur=round(t["largeur"], 4), longueur=round(t["longueur"], 4), graine=int(v.get("graine") or 1) + t["rug"])
    if v.get("poils") == "ras":
        r["affichage"] = "ras"
    return r


def _montes(v, part=1.0):
    def f(t):
        r = T.calcul(_tapis(v, t))
        r["poil_densite"] *= part
        return r
    return EN.monter(EN.placer(v), f)


def compte(v):
    return sum(PL.compte(p.reglages)["faces"] for p in _montes(v))


def _pieces(v, part=1.0):
    """[(pièce placée, réglages, rang)]"""
    out = []
    for i, p in enumerate(_montes(v, part)):
        xf = rg.Transform.Translation(p.x, p.y, 0.0) * rg.Transform.Rotation(math.atan2(p.s, p.c), rg.Vector3d.ZAxis, rg.Point3d.Origin)
        for q in PL.fabriquer(p.reglages, p, p.dessus):
            m = T.maillage(q)
            m.Transform(xf)
            out.append((m, q, p.reglages, i + 1))
    return out


def build(v):
    n = compte(v)
    out = []
    for m, q, r, i in _pieces(v, min(1.0, T.FACES_APERCU / float(max(1, n)))):
        m.SetUserString("Curiosity lisse", "1")
        nom = "%s %d" % (q["nom"], i)
        im = q["mat"] in ("velours", "fond")
        if im:
            m.SetUserString("Curiosity image", T.images(r, 60, True)["velours"])
        out.append((m, (235, 235, 235) if im else T.couleur(r, q["mat"]), nom))
    return out


def definition(doc, v, journal=None):
    v = dict((c, x) for c, x in v.items() if c not in ("modulation", "separes"))
    nom = core._def_name(ID, v, VERSION + T.VERSION + MO.VERSION)
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None and not d.IsDeleted:
        return d.Index
    if journal:
        journal(u"Tapis superposés : %s faces de poils…" % T.milliers(compte(v)))
    k, geoms, attrs = core.unit_factor(doc), [], []
    for m, q, r, i in _pieces(v):
        m.Scale(k)
        geoms.append(m)
        attrs.append(T.attributs(doc, r, q, u"Tapis %d - %s" % (i, q["nom"])))
    return doc.InstanceDefinitions.Add(nom, "Tapis", rg.Point3d.Origin, geoms, attrs)


def poser(doc, v, plan, obj=None, journal=None):
    """Pose ou refait l'ensemble. Rend la liste des identifiants : un seul, ou un par tapis séparé."""
    if v.get("separes"):
        return _separer(doc, v, plan, obj, journal)
    idx = definition(doc, v, journal)
    if idx < 0:
        return []
    attr = obj.Attributes.Duplicate() if obj is not None else rdo.ObjectAttributes()
    attr.SetUserString(core.USER_ID, ID)
    attr.SetUserString(core.USER_PARAMS, json.dumps(dict((c, x) for c, x in v.items() if c != "modulation"), sort_keys=True, ensure_ascii=not core.IRONPYTHON))
    xf = rg.Transform.PlaneToPlane(rg.Plane.WorldXY, plan)
    if obj is None:
        return [doc.Objects.AddInstanceObject(idx, xf, attr)]
    ancien = obj.InstanceDefinition
    oid = T.gdl_lien._remplacer(doc, obj, idx, xf, attr)
    core.effacer_bloc(doc, ancien, ID)
    return [oid]


def _separer(doc, v, plan, obj, journal):
    k, L = core.unit_factor(doc), []
    base = None
    for t in EN.placer(v):
        o = plan.PointAt(t["x"] * k, t["y"] * k)
        q = rg.Plane(o, plan.XAxis, plan.YAxis)
        q.Rotate(t["angle"], q.ZAxis)
        r = _tapis(v, t)
        base = T.au_dessus(doc, r, q) - 1 if base is None else base
        r["ordre"] = base + t["rang"]
        L.append(T.Element(None, r, q))
    faits = T.placer_tous(doc, L, journal)
    if obj is not None:
        ancien = obj.InstanceDefinition
        doc.Objects.Delete(obj, True)
        core.effacer_bloc(doc, ancien, ID)
    return faits


def _alleger(v):
    n = compte(v)
    if v.get("poils") == "ras" or n <= EN.LOURD:
        return v
    r = rs.MessageBox(u"Ces tapis auront ensemble %s faces de poils : environ %d s de calcul, et un fichier plus lourd de %d Mo environ.\n\nMontrer tous les poils ?\n"
                      u"Non : tous ras." % (T.milliers(n), max(1, round(T.secondes(n))), max(1, round(T.mega(n)))), 4 | 32, u"Tapis superposés")
    return v if r == 6 else dict(v, poils="ras")


def creer(spec_, cid=None, values=None):
    """Courbe fermée sélectionnée : l'ensemble se centre dessus et un patchwork la remplit ; sinon un point du sol."""
    doc = sc.doc
    if cid is None:
        import gdl_cadre
        cid, ok = gdl_cadre.designer_rectangle(u"Rectangle de l'emprise (Entrée : poser en un point du sol)")
        if not ok:
            return None
    v = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    plan = None
    if cid:
        plan, q = T.contour_de(rs.coercecurve(cid), doc)
        if plan is None:
            rs.MessageBox(q + u"\nRien n'a été posé.", 0, u"Tapis superposés")
            return None
        v.update({"emprise_l": q["largeur"], "emprise_h": q["longueur"]})
    v = core.ask_options(spec_, v, doc)
    if v is None or v == core.SWAP:
        return None
    if plan is None:
        b = EN._boite(EN.placer(v))
        plan = T._point_au_sol({"forme": "rectangle", "largeur": b[2] - b[0], "longueur": b[3] - b[1]})
        if plan is None:
            return None
    ids = poser(doc, _alleger(v), plan, None, T._journal)
    doc.Views.Redraw()
    print("Le dessin se voit en mode d'affichage Rendu.")
    return ids[0] if ids else None


def modifier(oid, choisir_type=None):
    doc = sc.doc
    obj = oid if isinstance(oid, rdo.RhinoObject) else doc.Objects.FindId(oid)
    if obj is None:
        return None
    s = spec()
    avant = core.defaults_of(s["tabs"], s["general"])
    avant.update(T.lire(obj))
    s, v, remplace = core.options_ou_type(s, avant, doc, choisir_type)
    if v is None:
        return remplace
    ids = poser(doc, _alleger(v) if v != avant else v, T.plan_de(obj), obj, T._journal)
    for i in ids:
        rs.SelectObject(i)
    doc.Views.Redraw()
    return ids[0] if ids else None
