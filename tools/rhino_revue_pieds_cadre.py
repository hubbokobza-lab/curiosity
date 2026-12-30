# -*- coding: utf-8 -*-
"""Revue dans Rhino du cadre sous le plateau et des pieds intermédiaires (outil Pieds), à lancer par
_-RunPythonScript (IronPython) ou par tools/rhino_revue_pieds_cadre_py3.py (Python 3).
Pose à x = -300 m, sur le calque « revue pieds cadre » : chaque pied avec sa ceinture, la ceinture sur
cinq contours (rectangle, rond, ovale, L, table de 3 m), les pieds intermédiaires et la traverse
centrale, puis les 14 entrées du sélecteur avec leurs réglages par défaut. Écrit
travail/revue/pieds-corniches/pieds_cadre_<moteur>.txt et deux captures, puis retire ce qu'il a posé
(identifiant par identifiant ; rien d'autre), sauf si garder.txt existe dans ce dossier.
Aucune question en ligne de commande, aucune fenêtre ; la caméra de la vue est remise en place."""
from __future__ import division, print_function, absolute_import
import sys, os, time, io, math, traceback
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
for nom in list(sys.modules):
    if nom.startswith("gdl") or nom in ("pieds_plan", "assises_plan", "outils_habillage"):
        del sys.modules[nom]
SORTIE = os.path.join(os.path.dirname(os.path.dirname(RACINE)), "travail", "revue", "pieds-corniches")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
JOURNAL = os.path.join(SORTIE, "pieds_cadre_%s.txt" % MOTEUR)
CALQUE = "revue pieds cadre"
_lignes = []
# ce que le script a créé, et rien d'autre : identifiants d'objets, de définitions de bloc, calque
CREES = {"objets": [], "defs": [], "calque": None, "defs_avant": None}


def dire(txt):
    _lignes.append(txt)
    with io.open(JOURNAL, "w", encoding="utf-8") as f:
        f.write(u"\n".join(_lignes) + u"\n")


def vivants(doc):
    import Rhino.DocObjects as rdo
    s = rdo.ObjectEnumeratorSettings()
    s.DeletedObjects = False
    s.HiddenObjects = True
    s.LockedObjects = True
    s.IncludeLights = True
    s.IncludeGrips = False
    return len(list(doc.Objects.GetObjectList(s)))


def principal():
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import System
    import gdl_core as core
    import gdl_pieds as G
    import pieds_plan as PL
    doc = sc.doc
    k = core.unit_factor(doc)
    dire(u"Revue pieds et cadre, %s, %s, document « %s », %s par mètre, %d objets vivants" % (
        MOTEUR, time.strftime("%d/%m %H:%M"), doc.Name or "Sans titre", k, vivants(doc)))
    CREES["avant"] = vivants(doc)
    va = doc.Views.ActiveView
    CREES["vue"] = (doc.RuntimeSerialNumber, va.ActiveViewport.Name, va.ActiveViewport.CameraLocation,
                    va.ActiveViewport.CameraTarget)
    CREES["mats_avant"] = set(m.Id for m in doc.Materials if m is not None and not m.IsDeleted)
    CREES["defs_avant"] = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    X0, Y0 = -300.0, 0.0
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
        return rg.Point3d(x * k, y * k, z * k)

    def rectangle(lx, ly):
        return rg.PolylineCurve([P(0, 0), P(lx, 0), P(lx, ly), P(0, ly), P(0, 0)])

    def en_l():
        return rg.PolylineCurve([P(0, 0), P(2.0, 0), P(2.0, 0.7), P(0.7, 0.7), P(0.7, 1.6), P(0, 1.6), P(0, 0)])

    def rond(d):
        return rg.Circle(rg.Plane(P(d / 2, d / 2), rg.Vector3d.ZAxis), d / 2 * k).ToNurbsCurve()

    def ovale(lx, ly):
        return rg.Ellipse(rg.Plane(P(lx / 2, ly / 2), rg.Vector3d.ZAxis), lx / 2 * k, ly / 2 * k).ToNurbsCurve()

    CONTOURS = [(u"rectangle 1,60 × 0,80", lambda: rectangle(1.6, 0.8)), (u"rond de 1,20", lambda: rond(1.2)),
                (u"ovale 2,00 × 1,00", lambda: ovale(2.0, 1.0)), (u"L 2,00 × 1,60", en_l),
                (u"table 3,00 × 1,00", lambda: rectangle(3.0, 1.0))]

    def noter_defs(defn):
        if defn is None or defn.Id in CREES["defs_avant"] or defn.Id in CREES["defs"]:
            return
        CREES["defs"].append(defn.Id)
        for o in defn.GetObjects():
            if isinstance(o, rdo.InstanceObject):
                noter_defs(o.InstanceDefinition)

    def poser(groupe, nom, modele, crv, x, y, valeurs=None, attendu=None):
        """Pose un piètement sous la courbe placée en (x, y) ; attendu : (pieds, pièces de cadre) ou None."""
        t0 = time.time()
        crv = crv.DuplicateCurve()
        crv.Translate(rg.Vector3d((X0 + x) * k, (Y0 + y) * k, 0))
        try:
            # 1. la géométrie seule, sans rien poser : pieds, pièces du cadre, solides fermés
            desc = G.decrire(crv, k)
            sp = G.spec(modele)
            vals = core.defaults_of(sp["tabs"], sp["general"])
            vals.update(valeurs or {})
            _m, lus = G.lire(vals)
            pt = G.pietement(desc, modele, lus)
            cadre = [g for g, _c, kind in pt.geometrie if kind == "cadre"]
            ouverts = len([g for g, _c, _k in pt.geometrie if isinstance(g, rg.Brep) and not g.IsSolid])
            invalides = len([g for g, _c, _k in pt.geometrie if not g.IsValid])
            # 2. la pose réelle, par la commande (sans fenêtre)
            cid = doc.Objects.AddCurve(crv, attr0)
            CREES["objets"].append(cid)
            oid = G.creer(sp, cid, valeurs or {}, False)
            if oid is None:
                dire(u"REFUS  %s" % nom)
                bilan["defauts"] += 1
                return None
            CREES["objets"].append(oid)
            obj = doc.Objects.FindId(oid)
            noter_defs(obj.InstanceDefinition)
            a = obj.Attributes.Duplicate()
            a.LayerIndex = calque
            doc.Objects.ModifyAttributes(obj, a, True)
            bb = obj.Geometry.GetBoundingBox(True)
            ok = pt.pieces > 0 and not ouverts and not invalides
            if attendu is not None:
                ok = ok and (pt.pieces, len(cadre)) == tuple(attendu)
            bilan["objets"] += 1
            bilan["defauts"] += 0 if ok else 1
            dire(u"%-6s %-58s %2d pieds, %2d pièces de cadre%s, ouverts %d, invalides %d | %.2f × %.2f × %.2f m | %.2f s%s" % (
                "OK" if ok else u"DÉFAUT", nom, pt.pieces, len(cadre),
                u" (attendu %d et %d)" % tuple(attendu) if attendu is not None else u"", ouverts, invalides,
                (bb.Max.X - bb.Min.X) / k, (bb.Max.Y - bb.Min.Y) / k, (bb.Max.Z - bb.Min.Z) / k, time.time() - t0,
                (u" | " + u" ; ".join(pt.messages)) if pt.messages else u""))
            b = groupes.get(groupe, rg.BoundingBox.Empty)
            b.Union(bb)
            groupes[groupe] = b
            return pt
        except Exception:
            bilan["defauts"] += 1
            dire(u"ERREUR %s\n%s" % (nom, traceback.format_exc()))
            return None

    ponctuels = [m for m in PL.MODELES if PL.CATALOGUE[m]["genre"] == "ponctuel"]
    dire(u"\n== A. Chaque pied avec sa ceinture, sous un rectangle de 1,60 × 0,80")
    for i, m in enumerate(ponctuels):
        poser("A", u"%s, ceinture" % PL.CATALOGUE[m]["nom"], m, rectangle(1.6, 0.8), (i % 5) * 2.2, (i // 5) * 1.6,
              {"pied_cadre": "ceinture"})

    dire(u"\n== B. Ceinture sur cinq contours : pied rond (onglets) et pied en gaine (arrêt sur les pieds)")
    for j, m in enumerate(("rond", "gaine")):
        x = 0.0
        for nom, f in CONTOURS:
            poser("B", u"%s, %s" % (nom, PL.CATALOGUE[m]["nom"]), m, f(), x, 4.0 + j * 2.4, {"pied_cadre": "ceinture"})
            x += 3.6 if nom.startswith("table") else 2.6

    dire(u"\n== C. Table de 3,00 × 1,00, pieds de 72 cm, ceinture de 8 × 2,5 cm : pieds intermédiaires, traverse")
    table = {"pied_cadre": "ceinture", "pied_hauteur": 0.72, "pied_cadre_hauteur": 0.08, "pied_cadre_epaisseur": 0.025,
             "pied_haut": 0.06, "pied_bas": 0.045, "pied_inclinaison": 0.0, "pied_cadre_retrait": 0.0375}
    cas = [(u"automatique (portée 1,60)", {}, (6, 5)),
           (u"aucun pied intermédiaire, traverse automatique", {"pied_intermediaires": "aucun"}, (4, 5)),
           (u"aucun pied intermédiaire, aucune traverse", {"pied_intermediaires": "aucun", "pied_traverse": "aucune"}, (4, 4)),
           (u"2 pieds imposés par grand côté", {"pied_intermediaires": "nombre", "pied_nombre": 2}, (8, 6)),
           (u"portée de 0,80", {"pied_portee": 0.80}, (12, 7)),
           (u"sans cadre", {"pied_cadre": "aucun"}, (6, 0))]
    for i, (nom, v, attendu) in enumerate(cas):
        poser("C", u"table de 3 m, pied rond, %s" % nom, "rond", rectangle(3.0, 1.0), (i % 3) * 3.8, 9.2 + (i // 3) * 1.8,
              dict(table, **v), attendu)
    poser("C", u"table de 3 m, pied en gaine, automatique", "gaine", rectangle(3.0, 1.0), 0.0, 12.8,
          dict(table, pied_cadre_retrait=0.0375, pied_haut=0.06), (6, 7))
    poser("C", u"petite table 1,60 × 0,80, traverse « toujours »", "rond", rectangle(1.6, 0.8), 3.8, 12.8,
          dict(table, pied_traverse="une"), (4, 5))

    dire(u"\n== D. Les 14 entrées du sélecteur, réglages par défaut, sous le rectangle des vignettes (0,90 × 0,45)")
    for i, m in enumerate(PL.MODELES):
        c = PL.CATALOGUE[m]["choix"]["cadre"]
        poser("D", u"%s (défaut : %s)" % (PL.CATALOGUE[m]["nom"], u"ceinture" if c == "ceinture" else u"sans cadre"),
              m, rectangle(0.9, 0.45), (i % 7) * 1.5, 16.0 + (i // 7) * 1.2)

    dire(u"\n== E. Objet posé avant le cadre (réglages sans les nouvelles options) : aucun cadre, mêmes pieds")
    try:
        for m in PL.MODELES:
            sp = G.spec(m)
            vals = core.defaults_of(sp["tabs"], sp["general"])
            anciens = dict((n, x) for n, x in vals.items()
                           if n.split("pied_")[-1] not in PL.ORDRE_CHOIX + PL.ORDRE_CADRE)
            anciens["contour"] = G.decrire(rectangle(1.6, 0.8), k)
            geos = G.pietement(anciens["contour"], *G.lire(anciens)).geometrie
            rouvert = sp["constrain"](dict(vals, contour=anciens["contour"]), "")
            ok = not [1 for _g, _c, kind in geos if kind == "cadre"] and rouvert["pied_cadre"] == "aucun"
            bilan["defauts"] += 0 if ok else 1
            dire(u"%-6s %s : %d pièces, cadre à la réouverture : %s" % ("OK" if ok else u"DÉFAUT", m, len(geos), rouvert["pied_cadre"]))
    except Exception:
        bilan["defauts"] += 1
        dire(u"ERREUR anciens objets\n%s" % traceback.format_exc())
    dire(u"\nBilan : %(objets)d objets posés, %(defauts)d défauts" % bilan)

    # ---------------------------------------------------------------- captures (caméra remise ensuite)
    vue = None
    for v in doc.Views:
        if v.ActiveViewport.IsPerspectiveProjection:
            vue = v
            break
    vue = vue or doc.Views.ActiveView
    vp = vue.ActiveViewport
    camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
    mode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
    try:
        for nom, cles, d in (("pieds_cadre_tables", ("C",), (-0.35, -1.0, -0.12)),
                             ("pieds_cadre_contours", ("A", "B"), (-0.4, -1.0, -0.22)),
                             ("pieds_cadre_defauts", ("D",), (-0.4, -1.0, 0.45))):
            bb = rg.BoundingBox.Empty
            for c in cles:
                if c in groupes:
                    bb.Union(groupes[c])
            if not bb.IsValid:
                continue
            v = rg.Vector3d(*d)
            v.Unitize()
            vp.Camera35mmLensLength = 50.0
            vp.SetCameraLocations(bb.Center, bb.Center + v * bb.Diagonal.Length * 1.05)
            vue.Redraw()
            taille = System.Drawing.Size(1700, 1000)
            bmp = vue.CaptureToBitmap(taille, mode) if mode is not None else vue.CaptureToBitmap(taille)
            bmp.Save(os.path.join(SORTIE, "%s_%s.png" % (nom, MOTEUR)))
        dire(u"Captures dans %s" % SORTIE)
    finally:
        vp.SetCameraLocations(camera[1], camera[0])
        vp.Camera35mmLensLength = camera[2]
        vue.Redraw()


def nettoyer():
    """Retire les objets, blocs et calque notés à la création, et eux seuls."""
    import scriptcontext as sc
    doc = sc.doc
    for oid in reversed(CREES["objets"]):
        o = doc.Objects.FindId(oid)
        if o is not None:
            doc.Objects.Delete(o, True)
    restes = []
    for _passe in range(6):
        for did in list(CREES["defs"]):
            d = doc.InstanceDefinitions.FindId(did)
            if d is None or d.IsDeleted:
                CREES["defs"].remove(did)
            elif not d.InUse(0) and doc.InstanceDefinitions.Delete(d.Index, True, True):
                CREES["defs"].remove(did)
    for did in CREES["defs"]:
        d = doc.InstanceDefinitions.FindId(did)
        restes.append(d.Name if d is not None else str(did))
    avant = CREES.get("mats_avant")          # matières créées par la revue
    if avant is not None and not restes:    # tous les blocs de la revue sont partis : plus rien ne les emploie
        for m in [m for m in doc.Materials if m is not None and not m.IsDeleted and m.Id not in avant and (m.Name or "").startswith("Curiosity - ")]:
            doc.Materials.DeleteAt(m.Index)
    if CREES["calque"] is not None:
        try:
            lay = doc.Layers.FindId(CREES["calque"])
            if lay is not None and not doc.Objects.FindByLayer(lay):
                doc.Layers.Delete(lay.Index, True)
        except Exception:
            dire(u"Calque « %s » non retiré : %s" % (CALQUE, traceback.format_exc().splitlines()[-1]))
    dire(u"Nettoyage : %s objets vivants avant, %d maintenant ; blocs restants : %s" % (
        CREES.get("avant"), vivants(doc), restes))
    if "vue" in CREES:
        va = doc.Views.ActiveView
        apres = (doc.RuntimeSerialNumber, va.ActiveViewport.Name, va.ActiveViewport.CameraLocation,
                 va.ActiveViewport.CameraTarget)
        meme = apres[:2] == CREES["vue"][:2] and apres[2].DistanceTo(CREES["vue"][2]) < 1e-6 \
            and apres[3].DistanceTo(CREES["vue"][3]) < 1e-6
        dire(u"Document, vue active (%s) et cadrage : %s" % (apres[1], u"inchangés" if meme else u"MODIFIÉS"))
    doc.Views.Redraw()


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
