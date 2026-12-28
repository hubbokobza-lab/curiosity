#! python 3
# -*- coding: utf-8 -*-
# Essai du générateur de cuisine dans Rhino, sans fenêtre modale (lancé par Almond) :
# courbe en L sélectionnée -> cuisine posée en pièces ; remplacement d'un module ; un module coupé en
# deux ; un seul Ctrl+Z par remplacement ; refus expliqués ; captures ; tout est effacé à la fin.
# Rapport : cache/rapport_generateur_cuisine.txt ; captures : travail/revue/cuisine/generateur_*.png
from __future__ import print_function
import sys, os, traceback, time, json
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RAPPORT = os.path.join(RACINE, "cache", "rapport_generateur_cuisine.txt")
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


CALQUE = "ESSAI_CUISINE_GENERATEUR"
try:
    import scriptcontext as sc
    import Rhino, Rhino.Geometry as rg, Rhino.DocObjects as rdo, System
    import rhinoscriptsyntax as rs
    import gdl_core as core, gdl_cuisine as K
    doc = sc.doc
    k = core.unit_factor(doc)
    log("document :", doc.Name, "objets :", doc.Objects.Count, "unité :", doc.ModelUnitSystem)
    calque_avant = doc.Layers.CurrentLayerIndex
    defs_avant = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    li = doc.Layers.Add(CALQUE, System.Drawing.Color.Black)
    if li < 0:
        li = doc.Layers.FindName(CALQUE).Index
    doc.Layers.SetCurrentLayerIndex(li, True)
    X0, Y0 = 0.0, -900.0

    def courbe(pts):
        pl = rg.Polyline([rg.Point3d((X0 + x) * k, (Y0 + y) * k, z * k) for x, y, z in pts])
        a = rdo.ObjectAttributes()
        a.LayerIndex = li
        return doc.Objects.AddPolyline(pl, a)

    # refus
    for nom, g in (("arc", rg.ArcCurve(rg.Arc(rg.Point3d(0, 0, 0), rg.Point3d(k, k, 0), rg.Point3d(2 * k, 0, 0)))),
                   ("pente", rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(3 * k, 0, 0.5 * k))),
                   ("courte", rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(0.4 * k, 0, 0))),
                   ("ligne", rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(3 * k, 0, 0)))):
        log("refus", nom, ":", K.refus_courbe(g, doc))

    # 1) création : courbe en L sélectionnée, sans fenêtre
    cid = courbe([(0, 0, 0), (3.6, 0, 0), (3.6, -2.4, 0)])
    rs.UnselectAllObjects()
    rs.SelectObject(cid)
    t0 = time.time()
    plan_id = K.creer(K.spec())
    log("création : %.1f s, plan de travail %s" % (time.time() - t0, plan_id))
    o = doc.Objects.FindId(plan_id)
    cuisine = o.Attributes.GetUserString(K.T_CUISINE)
    ps = K.pieces_de(doc, cuisine)
    log("pièces :", len(ps))
    for p in sorted(ps, key=lambda p: p.Attributes.GetUserString(K.T_CLE)):
        a = p.Attributes
        log("  %-8s %-55s courbe=%s" % (a.GetUserString(K.T_CLE), a.Name, a.GetUserString(K.T_COURBE) == str(cid)))
    values = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
    log("triangle :", K.triangle(values))

    def capture(nom, bb, dessus=False):
        view = doc.Views.Find("Perspective", False) or doc.Views.ActiveView
        vp = view.ActiveViewport
        mode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
        if mode is not None:
            vp.DisplayMode = mode
        c = bb.Center
        r_ = max(bb.Diagonal.Length, 1.0)
        cam = rg.Point3d(c.X + 0.01, c.Y - 0.01, c.Z + 2.0 * r_) if dessus else rg.Point3d(c.X - 0.4 * r_, c.Y - 1.2 * r_, c.Z + 0.6 * r_)
        vp.SetCameraLocations(c, cam)
        vp.ZoomBoundingBox(bb)
        view.Redraw()
        cap = Rhino.Display.ViewCapture()
        cap.Width, cap.Height = 1400, 900
        bmp = cap.CaptureToBitmap(view)
        f = os.path.join(CAPTURES, "generateur_%s.png" % nom)
        if bmp is not None:
            bmp.Save(f)
            log("capture", f)

    def boite():
        b = rg.BoundingBox.Empty
        for p in K.pieces_de(doc, cuisine):
            b.Union(p.Geometry.GetBoundingBox(True))
        return b
    doc.Views.Redraw()
    capture("cree", boite())
    capture("cree_dessus", boite(), True)

    # 2) remplacement : module 2 du tronçon 1 (évier) -> plaques électriques, un seul enregistrement d'annulation
    def remplacer(cle, libelle_debut):
        p = [x for x in K.pieces_de(doc, cuisine) if x.Attributes.GetUserString(K.T_CLE) == K._cle_txt(cle)][0]
        v = json.loads(p.Attributes.GetUserString(core.USER_PARAMS))
        choix = K.choix_pour(v, cle)
        lab, f = [c for c in choix if c[0].startswith(libelle_debut)][0]
        rec = doc.BeginUndoRecord("Curiosity essai")
        nv = K.appliquer(v, f)
        nid = K.regenerer(doc, cuisine, nv, cle)
        doc.EndUndoRecord(rec)
        log("remplacé %s par « %s » : nouvelle pièce %s, %d pièces" % (K._cle_txt(cle), lab, nid, len(K.pieces_de(doc, cuisine))))
        return nv
    log("choix pour l'évier :", [c[0] for c in K.choix_pour(values, ("m", 0, 1))])
    nv = remplacer(("m", 0, 1), u"Plaques de cuisson : Plaques électriques")
    log("tronçon 1 :", [(m["type"], m["l"], m.get("src_plan")) for m in nv["modules"]["troncons"][0]])
    capture("remplace", boite())
    n_avant = len(K.pieces_de(doc, cuisine))
    ok = doc.Undo()
    ps = K.pieces_de(doc, cuisine)
    v_apres = json.loads(ps[0].Attributes.GetUserString(core.USER_PARAMS)) if ps else {}
    log("Ctrl+Z : %s ; %d pièces ; module 2 du tronçon 1 = %s" % (ok, len(ps), v_apres.get("modules", {}).get("troncons", [[{}] * 2])[0][1].get("type")))
    # 3) un meuble bas de 60 coupé en deux (tronçon 1, module 4)
    nv = remplacer(("m", 0, 3), u"Deux meubles bas de 30")
    log("tronçon 1 :", [(m["type"], m["l"]) for m in nv["modules"]["troncons"][0]])
    capture("deux_bas", boite())
    # 4) réglages de toute la cuisine (sans fenêtre) : sans hauts
    p = [x for x in K.pieces_de(doc, cuisine) if x.Attributes.GetUserString(K.T_CLE) == "plan"][0]
    v = json.loads(p.Attributes.GetUserString(core.USER_PARAMS))
    v["hauts"] = 0
    K.regenerer(doc, cuisine, K.constrain(v))
    log("sans hauts : %d pièces" % len(K.pieces_de(doc, cuisine)))
    # 5) cuisines en I et en U posées par la même voie
    for nom, pts, dx in (("I", [(0, 0, 0), (4.2, 0, 0)], 8.0), ("U", [(0, -2.4, 0), (0, 0, 0), (3.2, 0, 0), (3.2, -2.4, 0)], 16.0)):
        X0 = dx
        c2 = courbe(pts)
        rs.UnselectAllObjects()
        rs.SelectObject(c2)
        t0 = time.time()
        pid = K.creer(K.spec())
        cu = doc.Objects.FindId(pid).Attributes.GetUserString(K.T_CUISINE)
        vv = json.loads(doc.Objects.FindId(pid).Attributes.GetUserString(core.USER_PARAMS))
        log("%s : %.1f s, %d pièces, %s, triangle %s" % (nom, time.time() - t0, len(K.pieces_de(doc, cu)),
                                                         [[m["type"] for m in t] for t in vv["modules"]["troncons"]], K.triangle(vv)))
        b = rg.BoundingBox.Empty
        for q in K.pieces_de(doc, cu):
            b.Union(q.Geometry.GetBoundingBox(True))
        capture(nom, b)
    log("")
    log("OK")
except Exception:
    log(traceback.format_exc())
finally:
    # nettoyage : tout ce qui est sur le calque d'essai, les définitions CUISINE sans référence, le calque
    try:
        lay = doc.Layers.FindName(CALQUE)
        if lay is not None:
            defs = set()
            for o in doc.Objects.FindByLayer(lay) or []:
                if isinstance(o, rdo.InstanceObject):
                    defs.add(o.InstanceDefinition.Index)
                doc.Objects.Delete(o, True)
            for i in defs:
                d = doc.InstanceDefinitions[i]
                if d is not None and not d.IsDeleted and len(d.GetReferences(1)) == 0:
                    doc.InstanceDefinitions.Delete(i, True, True)
            doc.Layers.SetCurrentLayerIndex(calque_avant, True)
            doc.Layers.Delete(lay.Index, True)
        for _tour in range(3):  # éléments créés par l'essai, devenus sans référence
            for d in list(doc.InstanceDefinitions):
                if d is not None and not d.IsDeleted and d.Id not in defs_avant and len(d.GetReferences(1)) == 0:
                    doc.InstanceDefinitions.Delete(d.Index, True, True)
        log("nettoyé")
    except Exception:
        log("nettoyage : " + traceback.format_exc())
