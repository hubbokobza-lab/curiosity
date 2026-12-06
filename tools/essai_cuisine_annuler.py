#! python 3
# -*- coding: utf-8 -*-
# Essai « un seul Ctrl+Z par remplacement », en étapes lancées séparément par Almond (une commande
# Rhino chacune, comme la commande Curiosity) : cache/essai_cuisine_etape.txt contient l'étape :
#   creer      cuisine en L posée sur un calque d'essai (y = -900 m)
#   remplacer  module 4 du tronçon 1 coupé en deux meubles bas de 30 (l'appelant ouvre l'annulation)
#   mesurer    pièces et boîtes des modules (largeurs des armoires hautes)
#   nettoyer   tout ce qui est sur le calque d'essai, définitions créées par l'essai
# Rapport ajouté à cache/rapport_cuisine_annuler.txt
from __future__ import print_function
import sys, os, traceback, json
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RAPPORT = os.path.join(RACINE, "cache", "rapport_cuisine_annuler.txt")
ETAT = os.path.join(RACINE, "cache", "essai_cuisine_etat.json")
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
sys.path.insert(0, os.path.join(RACINE, "rhino"))
sys.path.insert(0, RACINE)
for m in list(sys.modules):
    if m.startswith("gdl"):
        del sys.modules[m]


def log(*a):
    with open(RAPPORT, "a") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


CALQUE = "ESSAI_CUISINE_ANNULER"
try:
    import scriptcontext as sc
    import Rhino.Geometry as rg, Rhino.DocObjects as rdo, System
    import rhinoscriptsyntax as rs
    import gdl_core as core, gdl_cuisine as K
    doc = sc.doc
    k = core.unit_factor(doc)
    etape = open(os.path.join(RACINE, "cache", "essai_cuisine_etape.txt")).read().strip()
    etat = json.load(open(ETAT)) if os.path.exists(ETAT) else {}
    log("== étape", etape, "objets du document", doc.Objects.Count)
    if etape == "creer":
        etat["calque_avant"] = doc.Layers.CurrentLayerIndex
        etat["defs_avant"] = [str(d.Id) for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted]
        li = doc.Layers.Add(CALQUE, System.Drawing.Color.Black)
        doc.Layers.SetCurrentLayerIndex(li, True)
        pl = rg.Polyline([rg.Point3d(x * k, (y - 900.0) * k, 0) for x, y in ((0, 0), (3.6, 0), (3.6, -2.4))])
        a = rdo.ObjectAttributes()
        a.LayerIndex = li
        cid = doc.Objects.AddPolyline(pl, a)
        rs.UnselectAllObjects()
        rs.SelectObject(cid)
        pid = K.creer(K.spec())
        etat["cuisine"] = doc.Objects.FindId(pid).Attributes.GetUserString(K.T_CUISINE)
        log("cuisine", etat["cuisine"], "pièces", len(K.pieces_de(doc, etat["cuisine"])))
    elif etape == "remplacer":
        cle = ("m", 0, 3)
        p = [x for x in K.pieces_de(doc, etat["cuisine"]) if x.Attributes.GetUserString(K.T_CLE) == K._cle_txt(cle)][0]
        v = json.loads(p.Attributes.GetUserString(core.USER_PARAMS))
        log("module 4 avant :", v["modules"]["troncons"][0][3])
        lab, f = [c for c in K.choix_pour(v, cle) if c[0].startswith(u"Deux meubles bas de 30")][0]
        K.regenerer(doc, etat["cuisine"], K.appliquer(v, f), cle)
        log("remplacé par", lab, "; pièces", len(K.pieces_de(doc, etat["cuisine"])))
    elif etape == "mesurer":
        ps = K.pieces_de(doc, etat["cuisine"])
        v = json.loads(ps[0].Attributes.GetUserString(core.USER_PARAMS)) if ps else {}
        log("pièces", len(ps), "tronçon 1 :", [(m["type"], m["l"]) for m in v.get("modules", {}).get("troncons", [[]])[0]])
        for p in sorted(ps, key=lambda p: p.Attributes.GetUserString(K.T_CLE)):
            b = p.Geometry.GetBoundingBox(True)
            hauts = []
            # boîtes des éléments du module au-dessus de 1,4 m (armoires hautes, hotte), en m
            idef = p.InstanceDefinition
            for o in idef.GetObjects():
                bb = o.Geometry.GetBoundingBox(True)
                if isinstance(o, rdo.InstanceObject):
                    bb = rg.BoundingBox.Empty
                    for q in o.InstanceDefinition.GetObjects():
                        bb.Union(q.Geometry.GetBoundingBox(True))
                    bb.Transform(o.InstanceXform)
                if bb.IsValid and bb.Min.Z > 1.4 * k:
                    hauts.append("x %.2f..%.2f" % (bb.Min.X / k, bb.Max.X / k))
            log("  %-8s %-50s hauts (repère du module, m) %s" % (p.Attributes.GetUserString(K.T_CLE), p.Attributes.Name, hauts))
    elif etape == "nettoyer":
        lay = doc.Layers.FindName(CALQUE)
        if lay is not None:
            for o in doc.Objects.FindByLayer(lay) or []:
                doc.Objects.Delete(o, True)
            doc.Layers.SetCurrentLayerIndex(int(etat.get("calque_avant", 0)), True)
            doc.Layers.Delete(lay.Index, True)
        avant = set(etat.get("defs_avant", []))
        n = 0
        for _tour in range(3):
            for d in list(doc.InstanceDefinitions):
                if d is not None and not d.IsDeleted and str(d.Id) not in avant and len(d.GetReferences(1)) == 0:
                    if doc.InstanceDefinitions.Delete(d.Index, True, True):
                        n += 1
        log("nettoyé : définitions supprimées", n)
    json.dump(etat, open(ETAT, "w"))
except Exception:
    log(traceback.format_exc())
