#! python 3
# -*- coding: utf-8 -*-
# Essai dans Rhino (Almond, sans fenêtre) : cuisine en I de 6 m posée d'après une courbe, puis
#   1) modulée : largeurs des meubles bas de remplissage (euclidien E(1, 2), 30 à 90 cm par 15 cm) et
#      hauteur des hauts (séquenceur 3 pas en curseurs, 45 à 75 cm par 5 cm) ;
#   2) évier remplacé par un évier de 80 cm (« les voisins s'ajustent ») ;
# mesures (largeurs, altitude des hauts), temps, capture ; tout est effacé à la fin.
# Rapport : cache/rapport_cuisine_modulation.txt ; capture : travail/revue/cuisine/modulation_*.png
from __future__ import print_function
import sys, os, traceback, time, json
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RAPPORT = os.path.join(RACINE, "cache", "rapport_cuisine_modulation.txt")
CAPTURES = os.path.join(RACINE, "travail", "revue", "cuisine")
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
sys.path.insert(0, os.path.join(RACINE, "rhino"))
sys.path.insert(0, RACINE)
for m in list(sys.modules):
    if m.startswith("gdl"):
        del sys.modules[m]
out = []


def log(*a):
    out.append(" ".join(str(x) for x in a))
    with open(RAPPORT, "w") as f:
        f.write("\n".join(out))


CALQUE = "ESSAI_CUISINE_MODULATION"
try:
    import scriptcontext as sc
    import Rhino, Rhino.Geometry as rg, Rhino.DocObjects as rdo, System
    import rhinoscriptsyntax as rs
    import gdl_core as core, gdl_cuisine as K, gdl_modulation as M
    doc = sc.doc
    k = core.unit_factor(doc)
    calque_avant = doc.Layers.CurrentLayerIndex
    defs_avant = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    li = doc.Layers.Add(CALQUE, System.Drawing.Color.Black)
    if li < 0:
        li = doc.Layers.FindName(CALQUE).Index
    doc.Layers.SetCurrentLayerIndex(li, True)
    a = rdo.ObjectAttributes()
    a.LayerIndex = li
    cid = doc.Objects.AddPolyline(rg.Polyline([rg.Point3d(0, -1000 * k, 0), rg.Point3d(6.0 * k, -1000 * k, 0)]), a)
    rs.UnselectAllObjects()
    rs.SelectObject(cid)
    t0 = time.time()
    pid = K.creer(K.spec())
    log("création : %.1f s" % (time.time() - t0))
    cu = doc.Objects.FindId(pid).Attributes.GetUserString(K.T_CUISINE)

    def etat(titre):
        ps = K.pieces_de(doc, cu)
        v = json.loads(ps[0].Attributes.GetUserString(core.USER_PARAMS))
        log(titre, ":", len(ps), "pièces ;", [(m["type"], m["l"]) for m in v["modules"]["troncons"][0]])
        zs = []
        for p in sorted(ps, key=lambda p: p.Attributes.GetUserString(K.T_CLE)):
            for o in p.InstanceDefinition.GetObjects():
                if isinstance(o, rdo.InstanceObject) and "Armoire murale" in (o.InstanceDefinition.Name or ""):
                    bb = rg.BoundingBox.Empty
                    for q in o.InstanceDefinition.GetObjects():
                        bb.Union(q.Geometry.GetBoundingBox(True))
                    bb.Transform(o.InstanceXform)
                    bb.Transform(p.InstanceXform)
                    zs.append(round(bb.Min.Z / k, 3))
        log("  dessous des meubles hauts (m) :", zs)
        return v
    v = etat("cuisine")
    cib = dict((role, dict((c[0], c[2]) for c in cs)) for role, _lab, cs in K.cibles(v))
    mod = M.vide()
    mod["actif"] = 1
    eu = M.nouveau_module("euclidien")
    eu.update({"pas": 2, "impulsions": 1, "cadence": "indice"})
    sq = M.nouveau_module("sequenceur")
    sq.update({"nombre": 3, "mode": "curseurs", "cadence": "indice", "valeur1": 0.0, "valeur2": 0.5, "valeur3": 1.0})
    mod["modules"] = [eu, sq]
    mod["liens"] = [M.nouveau_lien(eu["nom"], "modules", "largeur", cib["modules"]["largeur"]),
                    M.nouveau_lien(sq["nom"], "hauts", "ecart", cib["hauts"]["ecart"])]
    v["modulation"] = mod
    t0 = time.time()
    K.regenerer(doc, cu, K.constrain(v))
    log("modulation : %.1f s" % (time.time() - t0))
    v = etat("modulée")
    # évier de 80
    cle = ("m", 0, [i for i, m in enumerate(v["modules"]["troncons"][0]) if m["type"] == "evier"][0])
    ch = [c for c in K.choix_pour(v, cle) if u"au lieu de" in c[0]]
    log("largeurs proposées pour l'évier :", [c[0] for c in ch])
    lab, f = [c for c in ch if u"80 cm" in c[0]][0]
    nv = K.appliquer(v, f)
    cle2 = K.cle_choisie(nv, cle)
    t0 = time.time()
    nid = K.regenerer(doc, cu, nv, cle2)
    log("évier de 80 : %.1f s, pièce choisie %s = %s" % (time.time() - t0, K._cle_txt(cle2),
                                                          doc.Objects.FindId(nid).Attributes.Name if nid else None))
    etat("après l'évier de 80")
    b = rg.BoundingBox.Empty
    for q in K.pieces_de(doc, cu):
        b.Union(q.Geometry.GetBoundingBox(True))
    view = doc.Views.Find("Perspective", False) or doc.Views.ActiveView
    vp = view.ActiveViewport
    c = b.Center
    r_ = max(b.Diagonal.Length, 1.0)
    vp.SetCameraLocations(c, rg.Point3d(c.X - 0.2 * r_, c.Y - 1.2 * r_, c.Z + 0.4 * r_))
    vp.ZoomBoundingBox(b)
    view.Redraw()
    cap = Rhino.Display.ViewCapture()
    cap.Width, cap.Height = 1400, 800
    bmp = cap.CaptureToBitmap(view)
    if bmp is not None:
        fn = os.path.join(CAPTURES, "modulation_largeurs_hauts.png")
        bmp.Save(fn)
        log("capture", fn)
    log("OK")
except Exception:
    log(traceback.format_exc())
finally:
    try:
        lay = doc.Layers.FindName(CALQUE)
        if lay is not None:
            for o in doc.Objects.FindByLayer(lay) or []:
                doc.Objects.Delete(o, True)
            doc.Layers.SetCurrentLayerIndex(calque_avant, True)
            doc.Layers.Delete(lay.Index, True)
        n = 0
        for _tour in range(3):
            for d in list(doc.InstanceDefinitions):
                if d is not None and not d.IsDeleted and d.Id not in defs_avant and len(d.GetReferences(1)) == 0:
                    if doc.InstanceDefinitions.Delete(d.Index, True, True):
                        n += 1
        log("nettoyé : %d définitions" % n)
    except Exception:
        log("nettoyage : " + traceback.format_exc())
