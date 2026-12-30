# -*- coding: utf-8 -*-
"""Revue dans Rhino du plateau, des assises (outil Pieds) et des quatre motifs de la moulure, à lancer par
_-RunPythonScript (IronPython) ou par tools/rhino_revue_tables_py3.py (Python 3).
Pose à x = -300 m, sur le calque « revue tables ». Écrit travail/revue/pieds-corniches/tables_<moteur>.txt et des
captures, puis retire ce qu'il a posé, identifiant par identifiant (même nettoyage que rhino_revue_pieds_cadre.py).
Aucune question en ligne de commande, aucune fenêtre ; la caméra de la vue est remise en place."""
from __future__ import division, print_function, absolute_import
import io, os, time, traceback
_ICI = os.path.dirname(os.path.abspath(__file__))
with io.open(os.path.join(_ICI, "rhino_revue_pieds_cadre.py"), encoding="utf-8") as _h:      # dire, vivants, nettoyer, CREES
    _t = _h.read()
_t = _t[:_t.rindex(u"\ntry:\n    principal()")]
exec(compile(_t[_t.index(u"from __future__"):].replace(u"from __future__ import division, print_function, absolute_import\n", u""),
             "revue_commune", "exec"))
JOURNAL = os.path.join(SORTIE, "tables_%s.txt" % MOTEUR)
CALQUE = "revue tables"
X0, Y0 = -300.0, 0.0
LIBELLES = []           # (texte, boîte de l'objet), pour rhino_montrer_tables.py


def principal():
    import math
    import json
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import System
    import gdl_core as core
    import gdl_pieds as G
    import gdl_moulure as M
    import pieds_plan as PL
    doc = sc.doc
    k = core.unit_factor(doc)
    dire(u"Revue plateau, assises, moulure, %s, %s, %s par mètre, %d objets vivants" % (MOTEUR, time.strftime("%d/%m %H:%M"), k, vivants(doc)))
    CREES["avant"] = vivants(doc)
    va = doc.Views.ActiveView
    CREES["vue"] = (doc.RuntimeSerialNumber, va.ActiveViewport.Name, va.ActiveViewport.CameraLocation, va.ActiveViewport.CameraTarget)
    CREES["mats_avant"] = set(m.Id for m in doc.Materials if m is not None and not m.IsDeleted)
    CREES["defs_avant"] = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    calque = doc.Layers.FindByFullPath(CALQUE, -1)
    if calque < 0:
        lay = rdo.Layer()
        lay.Name = CALQUE
        calque = doc.Layers.Add(lay)
        CREES["calque"] = doc.Layers[calque].Id
    attr0 = rdo.ObjectAttributes()
    attr0.LayerIndex = calque
    bilan = {"objets": 0, "defauts": 0}
    groupes = {}

    def P(x, y, z=0.0):
        return rg.Point3d((X0 + x) * k, (Y0 + y) * k, z * k)

    def ligne(*pts):
        return rg.PolylineCurve([P(*p) for p in pts])

    def rectangle(x, y, lx, ly, z=0.0):
        return ligne((x, y, z), (x + lx, y, z), (x + lx, y + ly, z), (x, y + ly, z), (x, y, z))

    def rond(x, y, d, z=0.0):
        return rg.Circle(rg.Plane(P(x + d / 2, y + d / 2, z), rg.Vector3d.ZAxis), d / 2 * k).ToNurbsCurve()

    def noter_defs(defn):
        if defn is None or defn.Id in CREES["defs_avant"] or defn.Id in CREES["defs"]:
            return
        CREES["defs"].append(defn.Id)
        for o in defn.GetObjects():
            if isinstance(o, rdo.InstanceObject):
                noter_defs(o.InstanceDefinition)

    def controle(ok, nom, detail=u""):
        bilan["defauts"] += 0 if ok else 1
        dire(u"%-6s %s%s" % ("OK" if ok else u"DÉFAUT", nom, (u" : " + detail) if detail else u""))
        return ok

    def poser(groupe, crv, faire):
        """faire(cid) -> identifiant ; note tout ce qui est créé."""
        cid = doc.Objects.AddCurve(crv, attr0)
        CREES["objets"].append(cid)
        oid = faire(cid)
        if oid is None or oid == System.Guid.Empty:
            return None
        CREES["objets"].append(oid)
        o = doc.Objects.FindId(oid)
        noter_defs(o.InstanceDefinition)
        a = o.Attributes.Duplicate()
        a.LayerIndex = calque
        doc.Objects.ModifyAttributes(o, a, True)
        o = doc.Objects.FindId(oid)
        b = groupes.get(groupe, rg.BoundingBox.Empty)
        b.Union(o.Geometry.GetBoundingBox(True))
        groupes[groupe] = b
        bilan["objets"] += 1
        return o

    def table(groupe, crv, modele="fuseau", **v):
        sp = G.spec(modele)
        v.setdefault("pied_hauteur", 0.74)
        return poser(groupe, crv, lambda cid: G.creer(sp, cid, v, False))

    def pieces(o):
        return list(o.InstanceDefinition.GetObjects())

    def blocs(o, debut):
        return [q for q in pieces(o) if isinstance(q, rdo.InstanceObject) and debut in q.InstanceDefinition.Name]

    # le dessus du contour est à z = 0,74 : le sol des tables est à z = 0
    H = 0.74
    dire(u"\n== A. Plateau : les cinq chants")
    for i, (chant, lib) in enumerate(PL.CHANTS):
        t0 = time.time()
        try:
            o = table("A", rectangle(i * 2.0, 0.0, 1.4, 0.7, H), pied_plateau_chant=chant, pied_plateau_debord=0.03, pied_plateau_epaisseur=0.04)
            LIBELLES.append((u"Chant : " + lib, o.Geometry.GetBoundingBox(True)))
            m = [q.Geometry for q in pieces(o) if isinstance(q.Geometry, rg.Mesh)]
            bb = o.Geometry.GetBoundingBox(True)
            controle(len(m) == 1 and m[0].IsValid and m[0].IsClosed and abs(bb.Max.Z / k - H) < 1e-4 and abs(bb.Min.Z / k) < 1e-4, lib,
                     u"%d maillage(s), fermé %s, %d faces, dessus à %.3f m, dessous à %.3f m, %.2f × %.2f m, %.2f s" % (
                         len(m), [x.IsClosed for x in m], sum(x.Faces.Count for x in m), bb.Max.Z / k, bb.Min.Z / k,
                         (bb.Max.X - bb.Min.X) / k, (bb.Max.Y - bb.Min.Y) / k, time.time() - t0))
        except Exception:
            controle(False, lib, traceback.format_exc())

    dire(u"\n== B. Assises")
    boite = rg.Mesh.CreateFromBox(rg.BoundingBox(rg.Point3d(-0.2 * k, -0.2 * k, 0), rg.Point3d(0.2 * k, 0.2 * k, 0.45 * k)), 1, 1, 1)
    nom_bloc = "revue tables tabouret"
    if doc.InstanceDefinitions.Find(nom_bloc) is None:
        idx = doc.InstanceDefinitions.Add(nom_bloc, "", rg.Point3d.Origin, [boite], [rdo.ObjectAttributes()])
        CREES["defs"].append(doc.InstanceDefinitions[idx].Id)
    S = "gdl:gen:Chaise bistrot"
    cas = [(u"160 × 80, automatique", rectangle(0.0, 3.0, 1.6, 0.8, H), dict(pied_assise=S), 6, "Chaise bistrot"),
           (u"ronde de 120, 5 sièges", rond(3.4, 2.8, 1.2, H), dict(pied_assise="gdl:gen:Chaise coque", pied_assise_mode="main", pied_assise_nombre=5), 5, "Chaise coque"),
           (u"contre un mur, côté 3 vide", rectangle(6.4, 3.0, 1.6, 0.8, H), dict(pied_assise=S, pied_assise_mode="main", pied_assise_cote3=0), 4, "Chaise bistrot"),
           (u"240 × 100, un sur deux tiré", rectangle(0.0, 6.0, 2.4, 1.0, H), dict(pied_assise="gdl:gen:Chaise tapissée", pied_assise_alterne=1), None, "Chaise tapiss"),
           (u"160 × 80, bloc du dessin", rectangle(4.4, 6.0, 1.6, 0.8, H), dict(pied_assise="bloc:" + nom_bloc), 6, nom_bloc),
           (u"tulipe ronde de 120, fauteuil", rond(7.6, 5.8, 1.2, H), dict(pied_assise="gdl:gen:Petit fauteuil bridge", modele="tulipe"), None, "bridge")]
    for nom, crv, v, attendu, debut in cas:
        t0 = time.time()
        try:
            v = dict(v)
            o = table("B", crv, v.pop("modele", "fuseau"), **v)
            LIBELLES.append((nom, o.Geometry.GetBoundingBox(True)))
            sieges = blocs(o, debut)
            bas = [q.Geometry.GetBoundingBox(True).Min.Z / k for q in sieges]
            plan = G.plan_assises(json.loads(o.Attributes.GetUserString(core.USER_PARAMS)), doc)
            bb = o.Geometry.GetBoundingBox(True)
            import assises_plan as AP
            q = [AP.emprise(pl, plan["largeur"], plan["profondeur"]) for pl in plan["places"]]
            controle(not [1 for i in range(len(q)) for j in range(i + 1, len(q)) if AP.recouvre(q[i], q[j])], nom + u", sièges séparés")
            mats = [p.Attributes.MaterialSource == rdo.ObjectMaterialSource.MaterialFromObject for p in pieces(o) if not isinstance(p, rdo.InstanceObject)]
            controle(mats and all(mats), nom + u", plateau avec sa matière de rendu")
            au_sol = all(abs(z + H) < 2e-3 for z in bas)
            controle(len(sieges) == len(plan["places"]) and len(sieges) > 0 and (attendu is None or len(sieges) == attendu) and au_sol, nom,
                     u"%d sièges (attendu %s), par côté %s, au sol %s, bas de l'objet %.3f m, %.2f s%s" % (
                         len(sieges), attendu if attendu is not None else "-", plan["par_cote"], au_sol, bb.Min.Z / k, time.time() - t0,
                         (u" | " + u" ; ".join(plan["messages"])) if plan["messages"] else u""))
            if debut == nom_bloc:
                import gdl_bloc_source as BS
                large = rg.Mesh.CreateFromBox(rg.BoundingBox(rg.Point3d(-0.25 * k, -0.2 * k, 0), rg.Point3d(0.25 * k, 0.2 * k, 0.45 * k)), 1, 1, 1)
                doc.InstanceDefinitions.ModifyGeometry(doc.InstanceDefinitions.Find(nom_bloc).Index, [large], [rdo.ObjectAttributes()])
                place = rg.Transform(doc.Objects.FindId(o.Id).InstanceXform)      # relevée avant : l'objet va être remplacé
                rid, raison = G.refaire_blocs(doc, doc.Objects.FindId(o.Id))
                if controle(rid is not None, u"mise à jour depuis le bloc", raison):
                    if rid not in CREES["objets"]:
                        CREES["objets"].append(rid)
                    n = doc.Objects.FindId(rid)
                    noter_defs(n.InstanceDefinition)
                    controle(len(blocs(n, nom_bloc)) == 6 and max(abs(getattr(n.InstanceXform, "M%d%d" % (a, b)) - getattr(place, "M%d%d" % (a, b))) for a in range(4) for b in range(4)) < 1e-6,
                             u"bloc redessiné : 6 sièges, même place")
        except Exception:
            controle(False, nom, traceback.format_exc())

    dire(u"\n== C. Table posée sans siège, puis rouverte : rien de plus")
    try:
        o = table("A", rectangle(10.4, 0.0, 1.4, 0.7, H))
        LIBELLES.append((u"Réglages par défaut", o.Geometry.GetBoundingBox(True)))
        controle(not [q for q in pieces(o) if isinstance(q, rdo.InstanceObject) and "Pied" not in q.InstanceDefinition.Name], u"aucun siège par défaut")
    except Exception:
        controle(False, u"sans siège", traceback.format_exc())

    dire(u"\n== D. Moulure : motif principal, angle, début, fin")
    motifs = {}
    for cle, l, h in (("motif", 0.20, 0.10), ("angle", 0.14, 0.16), ("bout", 0.10, 0.20)):
        n = "revue tables " + cle
        g = rg.Mesh.CreateFromBox(rg.BoundingBox(rg.Point3d(-l / 2 * k, -0.04 * k, 0), rg.Point3d(l / 2 * k, 0.04 * k, h * k)), 1, 1, 1)
        if doc.InstanceDefinitions.Find(n) is None:
            CREES["defs"].append(doc.InstanceDefinitions[doc.InstanceDefinitions.Add(n, "", rg.Point3d.Origin, [g], [rdo.ObjectAttributes()])].Id)
        motifs[cle] = "bloc:" + n
    cas = [(u"profil seul", {}, ()),
           (u"motif principal, bloc", {"motif": motifs["motif"], "forme": M.ELEMENT, "element": motifs["motif"]}, ("motif",)),
           (u"quatre motifs", {"motif": motifs["motif"], "forme": M.ELEMENT, "element": motifs["motif"], "motif_angle": motifs["angle"],
                               "motif_debut": motifs["bout"], "motif_fin": motifs["bout"]}, ("motif", "angle", "bout")),
           (u"principal « Aucun », angle et bouts", {"motif": "", "motif_angle": motifs["angle"], "motif_debut": motifs["bout"],
                                                      "motif_fin": motifs["bout"]}, ("angle", "bout"))]
    for i, (nom, v, attendus) in enumerate(cas):
        t0 = time.time()
        try:
            x = i * 3.0
            crv = ligne((x, 9.0, 0), (x + 2.0, 9.0, 0), (x + 2.0, 10.5, 0))
            sp = M.spec(v.get("forme"))
            o = poser("D", crv, lambda cid: M.creer(sp, cid, dict(v), False))
            if o is None:
                controle(False, nom, u"rien posé")
                continue
            LIBELLES.append((u"Moulure : " + nom, o.Geometry.GetBoundingBox(True)))
            L = pieces(o)
            comptes = dict((c, len(blocs(o, "revue tables " + c))) for c in motifs)
            invalides = len([q for q in L if not q.Geometry.IsValid])
            bb = o.Geometry.GetBoundingBox(True)
            controle(L and not invalides, nom, u"%d pièces (%s), blocs %s, invalides %d, %.2f × %.2f × %.2f m, %.2f s" % (
                len(L), u", ".join(sorted(set(q.Geometry.GetType().Name for q in L))), comptes, invalides,
                (bb.Max.X - bb.Min.X) / k, (bb.Max.Y - bb.Min.Y) / k, (bb.Max.Z - bb.Min.Z) / k, time.time() - t0))
        except Exception:
            controle(False, nom, traceback.format_exc())
    dire(u"\nBilan : %(objets)d objets posés, %(defauts)d défauts" % bilan)

    # captures ; la caméra est remise ensuite
    vue = ([v for v in doc.Views if v.ActiveViewport.IsPerspectiveProjection] or [doc.Views.ActiveView])[0]
    vp = vue.ActiveViewport
    camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
    try:
        for nom, cle, d, mode in (("tables_plateau", "A", (-0.25, -1.0, 0.30), "Shaded"), ("tables_assises", "B", (-0.35, -1.0, 0.75), "Shaded"),
                                  ("tables_assises_rendu", "B", (-0.35, -1.0, 0.75), "Rendered"), ("tables_moulure", "D", (-0.3, -1.0, 0.7), "Shaded")):
            bb = groupes.get(cle, rg.BoundingBox.Empty)
            if not bb.IsValid:
                continue
            v = rg.Vector3d(*d)
            v.Unitize()
            vp.Camera35mmLensLength = 50.0
            vp.SetCameraLocations(bb.Center, bb.Center + v * bb.Diagonal.Length * 1.25)
            vue.Redraw()
            m = Rhino.Display.DisplayModeDescription.FindByName(mode)
            taille = System.Drawing.Size(1700, 1000)
            bmp = vue.CaptureToBitmap(taille, m) if m is not None else vue.CaptureToBitmap(taille)
            bmp.Save(os.path.join(SORTIE, "%s_%s.png" % (nom, MOTEUR)))
        dire(u"Captures dans %s" % SORTIE)
    finally:
        vp.SetCameraLocations(camera[1], camera[0])
        vp.Camera35mmLensLength = camera[2]
        vue.Redraw()


try:
    principal()
except Exception:
    dire(u"ERREUR générale\n%s" % traceback.format_exc())
try:
    if not os.path.exists(os.path.join(SORTIE, "garder.txt")):
        nettoyer()
except Exception:
    dire(u"ERREUR nettoyage\n%s" % traceback.format_exc())
dire(u"FIN")
