# -*- coding: utf-8 -*-
"""Pose, rouvre et modifie les objets d'un dossier avec le vrai RhinoCommon, sans ouvrir Rhino. Lancé par tools/controle_objet.py.

    python3 -B tools/hors_rhino.py tools/hors_rhino/objet.py <racine du moteur> <dossier de l'objet> <sortie.json>

Document sans fenêtre, en centimètres : un objet qui oublie que les réglages sont en mètres se voit tout de suite."""
from __future__ import division, print_function, unicode_literals
import io
import json
import os
import sys
import traceback
import types


class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Doublure

    def __getitem__(cls, k):
        return Doublure

    def __iter__(cls):
        return iter(())

    def __or__(cls, o):
        return Doublure
    __ror__ = __and__ = __add__ = __mul__ = __or__


Doublure = _Meta(str("Doublure"), (object,), {"__init__": lambda s, *a, **k: None, "__getattr__": lambda s, n: Doublure,
                                         "__call__": lambda s, *a, **k: Doublure()})


class _Module(types.ModuleType):
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Doublure


for _n in ("Eto", "Eto.Forms", "Eto.Drawing", "System.Windows", "System.Windows.Forms"):
    _m = _Module(str(_n))
    _m.__path__ = []
    sys.modules[_n] = _m
    if _n.startswith("Eto."):
        setattr(sys.modules["Eto"], _n.split(".")[1], _m)

import System
import Rhino
import Rhino.Geometry as rg
_F, _D = System.IO.File, System.IO.Directory          # os.stat manque à IronPython hors de Rhino (voir banc.py)
os.path.isfile = lambda p: _F.Exists(p)
os.path.isdir = lambda p: _D.Exists(p)
os.path.exists = lambda p: _F.Exists(p) or _D.Exists(p)
os.path.getmtime = lambda p: (_F.GetLastWriteTimeUtc(p) - System.DateTime(1970, 1, 1)).TotalSeconds

MOTEUR, DOSSIER, SORTIE = sys.argv[1:4]
import scriptcontext as sc
doc = sc.doc = Rhino.RhinoDoc.CreateHeadless(None)
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
sys.path.insert(0, DOSSIER)
import essayer
essayer.moteur = lambda: os.path.join(MOTEUR, "rhino")
modules = essayer.charger()
import curiosity
import gdl_core as core
fautes, faits, K = [], [], 100.0


def dims(b):
    return [b.Max.X - b.Min.X, b.Max.Y - b.Min.Y, b.Max.Z - b.Min.Z]


def lire(oid):
    o = doc.Objects.FindId(oid)
    return o, json.loads(o.Attributes.GetUserString(core.USER_PARAMS)), o.Geometry.GetBoundingBox(True)


def pieces(s, v, ou):
    """Rhino accepte-t-il chaque pièce ? Rend la boîte de l'objet, en mètres."""
    b = rg.BoundingBox.Empty
    for g, _c, nom in s["build"](v):
        if g is None or nom == "guide":
            continue
        ok, dit = g.IsValidWithLog()
        if not ok:
            fautes.append("%s : pièce « %s » refusée par Rhino : %s" % (ou, nom, dit.strip()[:160]))
        elif not (g.IsClosed if isinstance(g, rg.Mesh) else g.IsSolid if isinstance(g, rg.Brep) else True):
            fautes.append("%s : pièce « %s » ouverte" % (ou, nom))
        b.Union(g.GetBoundingBox(True))
    return b


def courbe(trace):
    pts = [rg.Point3d(x * K + 500, y * K + 300, 0) for x, y in trace["pts"]]
    return rg.PolylineCurve(pts + (pts[:1] if trace.get("ferme") else []))


def vraies(s, choix):
    """Pose sur de vraies courbes de Rhino : l'objet les suit, ou les refuse en disant pourquoi."""
    p = [rg.Point3d(x * K, y * K, 0) for x, y in ((0, 0), (1.5, 0.8), (3, 0), (4, 1.5))]
    dits = []
    for nom, c in (("arc", rg.ArcCurve(rg.Arc(p[0], p[1], p[2]))), ("cercle", rg.ArcCurve(rg.Circle(p[0], 1.5 * K))),
                   ("courbe libre", rg.Curve.CreateInterpolatedCurve(p, 3))):
        cid = doc.Objects.AddCurve(c)
        try:
            with curiosity._Reponses(objets=[cid]):
                oid = s["creer"](s)
            if not oid:
                dits.append(nom + " refusé")
                continue
            o, v, b = lire(oid)
            pieces(s, v, "%s, sur %s" % (choix, nom))
            large, voulu = dims(b), dims(c.GetBoundingBox(True))
            if max(large[0] - voulu[0], large[1] - voulu[1]) > 0.5 * K or min(large[0] - voulu[0], large[1] - voulu[1]) < -0.1 * K:
                fautes.append("%s, sur %s : emprise de %.0f × %.0f cm pour une courbe de %.0f × %.0f" % (choix, nom, large[0], large[1], voulu[0], voulu[1]))
            dits.append(nom + " suivi")
        except curiosity.Erreur as ex:
            dits.append("%s refusé (%s)" % (nom, ex))
    faits.append("%s : %s" % (choix, ", ".join(dits)))


def essai(m, choix):
    s, exemple = m.spec(choix[len(m.PREFIX):]), getattr(m, "EXEMPLE", {})
    for p in [None] + [p for p in list(s["general"]) + [q for _t, ps in s["tabs"] for q in ps] if p.kind in ("length", "int", "real", "choice", "bool")]:
        possibles = [None] if p is None else [o[0] for o in p.options] if p.kind == "choice" else [0, 1] if p.kind == "bool" else [x for x in (p.lo, p.hi) if x is not None]
        for x in possibles:
            v = dict(core.defaults_of(s["tabs"], s["general"]), **exemple)
            if p is not None:
                v[p.name] = x
            pieces(s, dict(core._call_constrain(s["constrain"], v, p.name if p else "")), "%s%s" % (choix, ", %s = %s" % (p.name, x) if p else ""))
    if "creer" in s and "trace" not in exemple:
        faits.append("%s : construit à tous ses réglages ; pose non essayée (pas de « trace » dans EXEMPLE)" % choix)
        return
    # pose
    sur_courbe = "creer" in s
    cid = doc.Objects.AddCurve(courbe(exemple["trace"])) if sur_courbe else None
    with curiosity._Reponses(objets=[cid] if sur_courbe else (), points=() if sur_courbe else [rg.Point3d(500, 300, 0), None]):
        oid = s["creer"](s) if sur_courbe else core.create_object(s)
    if not oid or str(oid) == curiosity.VIDE:
        fautes.append("%s : la pose ne rend pas d'identifiant" % choix)
        return
    o, v, b = lire(oid)
    ident = o.Attributes.GetUserString(core.USER_ID)
    if ident != s["id"]:
        fautes.append("%s : l'objet posé porte l'identifiant « %s » au lieu de « %s »" % (choix, ident, s["id"]))
    d, attendu = dims(b), [x * K for x in dims(pieces(s, v, choix))]
    if max(abs(x - y) for x, y in zip(d, attendu)) > 0.1:
        fautes.append("%s : posé à %s cm, attendu %s" % (choix, d, attendu))
    if not o.InstanceDefinition.Name.startswith(s["id"] + "_"):
        fautes.append("%s : bloc « %s » non nommé par le moteur (gdl_core.ensure_definition)" % (choix, o.InstanceDefinition.Name))
    # réouverture : rien ne change, puis un réglage
    longueurs = [p for p in list(s["general"]) + [q for _t, ps in s["tabs"] for q in ps] if p.kind in ("length", "int", "real") and p.hi != p.default]
    with curiosity._Reponses():
        meme = essayer.rouvrir(m, oid, ident)
    if meme != oid:
        fautes.append("%s : rouvert puis validé sans rien changer, l'objet est refait (les réglages relus ne sont pas ceux rangés)" % choix)
    oid = meme or oid
    change = {}
    if longueurs:
        p, ancien, place = longueurs[0], doc.Objects.FindId(oid).InstanceDefinition, doc.Objects.FindId(oid).InstanceXform
        change = {p.name: p.hi}
        with curiosity._Reponses(change):
            neuf = essayer.rouvrir(m, oid, ident)
        o, w, b2 = lire(neuf)
        if abs(w[p.name] - p.hi) > 1e-6:
            fautes.append("%s : %s changé en %s à la réouverture, l'objet garde %s" % (choix, p.name, p.hi, w[p.name]))
        if not o.InstanceXform.Equals(place):
            fautes.append("%s : l'objet a bougé en changeant de réglage" % choix)
        if not ancien.IsDeleted:
            fautes.append("%s : l'ancien bloc reste dans le fichier (passer par gdl_core.remplacer_instance)" % choix)
        faits.append("%s : posé (%.0f × %.0f × %.0f cm), rouvert, réglage %s porté à %s m (%.0f × %.0f × %.0f cm)" % ((choix,) + tuple(d) + (p.name, p.hi) + tuple(dims(b2)))
                     if p.kind == "length" else "%s : posé (%.0f × %.0f × %.0f cm), rouvert, réglage %s porté à %s" % ((choix,) + tuple(d) + (p.name, p.hi)))
        oid = neuf
    if sur_courbe:                      # courbe déplacée puis objet rouvert ; puis courbe effacée
        avant = lire(oid)[2].Min
        cid = doc.Objects.Transform(cid, rg.Transform.Translation(100, 50, 0), True)
        with curiosity._Reponses():
            oid = essayer.rouvrir(m, oid, ident)
        apres = lire(oid)[2].Min
        if abs(apres.X - avant.X - 100) > 0.1 or abs(apres.Y - avant.Y - 50) > 0.1:
            fautes.append("%s : la courbe a été déplacée, l'objet rouvert ne la rejoint pas" % choix)
        copie = doc.Objects.Transform(oid, rg.Transform.Translation(700, 0, 0), False)
        avant = lire(copie)[2].Min
        with curiosity._Reponses(change):
            copie = essayer.rouvrir(m, copie, ident)
        if lire(copie)[2].Min.DistanceTo(avant) > 0.1:
            fautes.append("%s : une copie posée ailleurs change de place quand on la rouvre" % choix)
        vraies(s, choix)
        doc.Objects.Delete(cid, True)
        with curiosity._Reponses():
            reste = essayer.rouvrir(m, oid, ident)
        if not reste or doc.Objects.FindId(reste) is None:
            fautes.append("%s : la courbe effacée, l'objet ne se rouvre plus" % choix)
        faits.append("%s : suit sa courbe déplacée, se rouvre quand elle est effacée ; une copie reste à sa place" % choix)


for m in modules:
    for c in [e[1] for fams in m.familles().values() for es in fams.values() for e in es]:
        try:
            essai(m, c)
        except Exception:
            fautes.append("%s : %s" % (c, traceback.format_exc()[-700:]))
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write("%s" % json.dumps({"fautes": fautes, "faits": faits}, ensure_ascii=False))
