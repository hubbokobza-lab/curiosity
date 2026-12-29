#! python 3
# -*- coding: utf-8 -*-
"""Revue de la végétation dans Rhino, troisième volet, à lancer par _-RunPythonScript (aucune
fenêtre, aucune question).

Ce que la campagne « comme un utilisateur » a vu, mesuré sur la géométrie posée (les sommets des
maillages, pas les centres des sujets) :
  1. buis en massif fermé : le bord est garni, rien ne dépasse du contour ;
  2. pelouse sur une surface : rien ne dépasse de la surface (rectangle, disque troué, relief) ;
  3. face seule d'un volume : la plantation tient sur la face désignée ; une face verticale est
     refusée avec un message ; le lien « id|face » est écrit sur l'objet et relu.
La désignation à la souris (clic sur la face d'un volume) ne peut pas être essayée par script.

Travaille loin de l'origine sur un calque à lui, écrit captures et journal dans
travail/revue/vegetation/, puis retire ce qu'il a créé, par identifiants, et rend la vue."""
from __future__ import division, print_function, absolute_import
import sys, os, time, io, math, traceback
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
for nom in list(sys.modules):
    if nom.startswith("gdl"):
        del sys.modules[nom]
SORTIE = os.path.join(RACINE, "travail", "revue", "vegetation")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
X0, Y0 = -4000.0, -7000.0   # mètres : loin de tout
CALQUE = "revue vegetation 3"


def ecrire(nom, texte):
    with io.open(os.path.join(SORTIE, nom), "w", encoding="utf-8") as f:
        f.write(texte if isinstance(texte, type(u"")) else texte.decode("utf-8"))


def revue():
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import System
    import gdl_core as core
    import gdl_vegetation as G
    import gdl_vegetation_pose as S

    doc = sc.doc
    k = core.unit_factor(doc)
    journal, crees, blocs = [], [], []
    echecs = []

    def dire(t):
        print(t)
        journal.append(t)

    def verdict(ok, texte):
        dire(u"   %s %s" % (u"OK    " if ok else u"ÉCHEC ", texte))
        if not ok:
            echecs.append(texte)

    def vivants():
        s = rdo.ObjectEnumeratorSettings()
        s.DeletedObjects, s.HiddenObjects, s.LockedObjects, s.IncludeLights = False, True, True, True
        return len(list(doc.Objects.GetObjectList(s)))

    dire(u"Revue végétation 3 (%s, Rhino %s) dans « %s »" % (MOTEUR, Rhino.RhinoApp.Version, doc.Name or "Sans titre"))
    n_avant = vivants()
    noms_avant = set(d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    ic = doc.Layers.FindByFullPath(CALQUE, -1)
    calque_a_nous = ic < 0
    if calque_a_nous:
        calque = rdo.Layer()
        calque.Name = CALQUE
        ic = doc.Layers.Add(calque)
    attr = rdo.ObjectAttributes()
    attr.LayerIndex = ic
    vue = None
    for v in doc.Views:
        if v.ActiveViewport.IsPerspectiveProjection:
            vue = v
            break
    vue = vue or doc.Views.ActiveView
    vp = vue.ActiveViewport
    camera = (vp.CameraLocation, vp.CameraTarget, vp.Camera35mmLensLength)
    mode = None
    for dm in Rhino.Display.DisplayModeDescription.GetDisplayModes():
        if dm.EnglishName == "Rendered":
            mode = dm

    def capture(nom, ids, direction=(-0.25, -1.0, 1.1)):
        boite = rg.BoundingBox.Empty
        for i in ids:
            o = doc.Objects.FindId(i)
            if o is not None:
                boite.Union(o.Geometry.GetBoundingBox(True))
        if not boite.IsValid:
            return
        c = boite.Center
        d = rg.Vector3d(direction[0], direction[1], direction[2])
        d.Unitize()
        vp.Camera35mmLensLength = 150.0
        vp.SetCameraLocations(c, c + d * boite.Diagonal.Length * 6.0)
        vp.ZoomBoundingBox(boite)
        vue.Redraw()
        chemin = os.path.join(SORTIE, "%s_%s.png" % (nom, MOTEUR))
        taille = System.Drawing.Size(1500, 900)
        bmp = vue.CaptureToBitmap(taille, mode) if mode is not None else vue.CaptureToBitmap(taille)
        bmp.Save(chemin)
        dire(u"   capture : %s" % os.path.basename(chemin))

    def P3(x, y, z=0.0):
        return rg.Point3d((X0 + x) * k, (Y0 + y) * k, z * k)

    def ajouter(geo):
        if isinstance(geo, rg.Curve):
            i = doc.Objects.AddCurve(geo, attr)
        elif isinstance(geo, rg.Brep):
            i = doc.Objects.AddBrep(geo, attr)
        else:
            i = doc.Objects.Add(geo, attr)
        crees.append(i)
        return i

    def planter(cle, liens, reglages, nom):
        """Pose sans fenêtre, par le chemin de G.creer après la fenêtre. Rend (id, valeurs, bilan, refus)."""
        spec = G.spec(cle)
        values = core.defaults_of(spec["tabs"], spec["general"])
        values.update(reglages)
        supports, refus = G.lire_supports(doc, liens)
        for r in refus:
            dire(u"   refus : %s" % r)
        if not supports:
            return None, values, None, refus
        o = G._origine(supports)
        values["supports"] = G._deplacer(supports, o)
        values = spec["constrain"](values)
        t0 = time.time()
        idx, defname, bilan = G.definition(doc, spec, values)
        if idx < 0:
            dire(u"%s : aucun sujet" % nom)
            return None, values, bilan, refus
        blocs.append(defname)
        if bilan is None:   # bloc de même nom déjà dans le document : rien n'a été replanté
            bilan = {"sujets": len(list(doc.InstanceDefinitions[idx].GetObjects())), "blocs": 0}
        a = attr.Duplicate()
        core._tag(a, spec, values)
        a.SetUserString(G.SUPPORT, ",".join(G.ecrire_lien(i) for i in liens))
        oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), a)
        crees.append(oid)
        dire(u"%s : %d sujets, %d blocs de variantes, %.2f s%s" % (
            nom, bilan["sujets"], bilan["blocs"], time.time() - t0,
            u" ; %d sujets réduits (emprise étroite)" % bilan["reduits"] if bilan.get("reduits") else u""))
        return oid, values, bilan, refus

    def sommets(oid):
        """Tous les sommets des maillages d'une plantation posée, en mètres, et le pied de chaque sujet."""
        obj = doc.Objects.FindId(oid)
        base = obj.InstanceXform
        pts, pieds = [], []
        for ob in obj.InstanceDefinition.GetObjects():
            g = ob.Geometry
            if not isinstance(g, rg.InstanceReferenceGeometry):
                continue
            xf = base * g.Xform
            pied = rg.Point3d.Origin
            pied.Transform(xf)
            pieds.append((pied.X / k - X0, pied.Y / k - Y0, pied.Z / k))
            for o2 in doc.InstanceDefinitions.FindId(g.ParentIdefId).GetObjects():
                m = o2.Geometry
                if isinstance(m, rg.Mesh):
                    for q in m.Vertices:
                        p = rg.Point3d(q.X, q.Y, q.Z)
                        p.Transform(xf)
                        pts.append((p.X / k - X0, p.Y / k - Y0, p.Z / k))
        return pts, pieds

    def debord(pts, zone):
        """Plus grand dépassement (m) des sommets hors de l'emprise, 0 si tout est dedans."""
        pire = 0.0
        for p in pts:
            d = zone.signee(p[0], p[1])
            if d < 0 and -d > pire:
                pire = -d
        return pire

    def couverture(pts, contour, retrait=0.10, pas=0.05, rayon=0.06):
        """Part du bord garnie : points à « retrait » à l'intérieur du contour, tous les « pas », qui
        ont un sommet de feuillage à moins de « rayon ». Rend (part, plus longue plage nue en m)."""
        cases = {}
        for p in pts:
            cases.setdefault((int(math.floor(p[0] / rayon)), int(math.floor(p[1] / rayon))), []).append(p)
        zone = S.Zone([contour])
        vus = nus = 0
        plage = pire = 0.0
        n = len(contour)
        for i in range(n):
            a, b = contour[i], contour[(i + 1) % n]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 1e-9:
                continue
            tx, ty = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            for j in range(int(L / pas)):
                s = (j + 0.5) * pas
                for sens in (1.0, -1.0):
                    x, y = a[0] + tx * s - sens * ty * retrait, a[1] + ty * s + sens * tx * retrait
                    if zone.dedans(x, y):
                        break
                else:
                    continue
                if zone.bord(x, y) < retrait - 1e-6:
                    continue       # dans un angle : compté par l'autre côté
                gx, gy = int(math.floor(x / rayon)), int(math.floor(y / rayon))
                ok = False
                for ix in (gx - 1, gx, gx + 1):
                    for iy in (gy - 1, gy, gy + 1):
                        for p in cases.get((ix, iy), ()):
                            if (p[0] - x) ** 2 + (p[1] - y) ** 2 <= rayon * rayon:
                                ok = True
                                break
                        if ok:
                            break
                    if ok:
                        break
                if ok:
                    vus += 1
                    plage = 0.0
                else:
                    nus += 1
                    plage += pas
                    pire = max(pire, plage)
        return (vus / float(max(1, vus + nus))), pire

    erreur = None
    try:
        # ---- 1. buis en massif fermé : rectangle de 5 x 3 m, puis contour en L
        dire(u"1. Buis en massif fermé")
        rect = [(0, 0), (5, 0), (5, 3), (0, 3)]
        c1 = ajouter(rg.PolylineCurve([P3(x, y) for x, y in rect + rect[:1]]))
        for graine in (1, 2, 3):
            oid, _v, bilan, _r = planter("buis", [c1], {"graine": graine}, u"   buis, rectangle 5 x 3 m, graine %d" % graine)
            pts, pieds = sommets(oid)
            d = debord(pts, S.Zone([rect]))
            part, nu = couverture(pts, rect)
            verdict(d <= 0.005, u"rien ne dépasse du contour (dépassement le plus grand : %.3f m)" % d)
            verdict(part >= 0.85 and nu <= 0.35, u"bord garni à 10 cm du contour : %.0f %%, plus longue plage nue %.2f m" % (100 * part, nu))
            if graine == 1:
                capture("revue3_buis", [oid, c1])
            else:
                doc.Objects.Delete(doc.Objects.FindId(oid), True)
        el = [(8, 0), (14, 0), (14, 2), (10, 2), (10, 5), (8, 5)]
        c2 = ajouter(rg.PolylineCurve([P3(x, y) for x, y in el + el[:1]]))
        oid, _v, bilan, _r = planter("buis", [c2], {}, u"   buis, contour en L")
        pts, pieds = sommets(oid)
        d = debord(pts, S.Zone([el]))
        part, nu = couverture(pts, el)
        verdict(d <= 0.005, u"contour en L : rien ne dépasse (%.3f m)" % d)
        verdict(part >= 0.80, u"contour en L : bord garni à %.0f %%, plus longue plage nue %.2f m" % (100 * part, nu))
        capture("revue3_buis_L", [oid, c2])

        # ---- 2. pelouse sur une surface
        dire(u"2. Pelouse sur une surface")
        r2 = [(0, 10), (6, 10), (6, 14), (0, 14)]
        s1 = ajouter(rg.Brep.CreateFromCornerPoints(P3(0, 10), P3(6, 10), P3(6, 14), P3(0, 14), 0.001 * k))
        oid, _v, bilan, _r = planter("pelouse", [s1], {}, u"   pelouse, surface plane 6 x 4 m")
        pts, pieds = sommets(oid)
        d = debord(pts, S.Zone([r2]))
        part, nu = couverture(pts, r2)
        verdict(d <= 0.005, u"rien ne dépasse de la surface (dépassement le plus grand : %.3f m ; la campagne avait vu 0,20 à 0,40 m)" % d)
        verdict(part >= 0.85, u"bord garni à %.0f %%, plus longue plage nue %.2f m" % (100 * part, nu))
        capture("revue3_pelouse", [oid, s1])
        # disque de 4 m de rayon avec un trou rond de 1 m : surface découpée
        cercle = rg.Circle(rg.Plane(P3(13, 12), rg.Vector3d.ZAxis), 4.0 * k).ToNurbsCurve()
        trou = rg.Circle(rg.Plane(P3(13, 12), rg.Vector3d.ZAxis), 1.0 * k).ToNurbsCurve()
        plans = rg.Brep.CreatePlanarBreps([cercle, trou], 0.001 * k)
        s2 = ajouter(plans[0])
        oid, values, bilan, _r = planter("pelouse", [s2], {}, u"   pelouse, disque de 4 m troué (1 m)")
        dire(u"   contour lu : %d boucle(s)" % len((values["supports"][0].get("bords") or [])))
        pts, pieds = sommets(oid)
        dehors = max([math.hypot(p[0] - 13, p[1] - 12) for p in pts]) - 4.0
        dedans = 1.0 - min([math.hypot(p[0] - 13, p[1] - 12) for p in pts])
        verdict(dehors <= 0.01, u"disque : rien ne dépasse du bord (%.3f m)" % max(0.0, dehors))
        verdict(dedans <= 0.01, u"disque : rien dans le trou (%.3f m)" % max(0.0, dedans))
        anneau = len([p for p in pieds if 3.2 <= math.hypot(p[0] - 13, p[1] - 12) <= 3.7])
        verdict(anneau >= 30, u"disque : %d touffes le long du bord" % anneau)
        capture("revue3_pelouse_disque", [oid, s2])
        # relief : une nappe inclinée de 6 x 4 m qui monte de 1 m
        s3 = ajouter(rg.Brep.CreateFromCornerPoints(P3(20, 10, 0), P3(26, 10, 1), P3(26, 14, 1), P3(20, 14, 0), 0.001 * k))
        r3 = [(20, 10), (26, 10), (26, 14), (20, 14)]
        oid, _v, bilan, _r = planter("pelouse", [s3], {}, u"   pelouse, nappe inclinée")
        pts, pieds = sommets(oid)
        d = debord(pts, S.Zone([r3]))
        ecart = max(abs(p[2] - (p[0] - 20) / 6.0) for p in pieds)
        verdict(d <= 0.005, u"nappe inclinée : rien ne dépasse (%.3f m)" % d)
        verdict(ecart <= 0.02, u"nappe inclinée : les pieds sont sur la surface (écart le plus grand %.3f m)" % ecart)

        # ---- 3. face seule d'un volume
        dire(u"3. Face seule d'un volume")
        boite = rg.Box(rg.Plane(P3(0, 20), rg.Vector3d.ZAxis), rg.Interval(0, 6 * k), rg.Interval(0, 4 * k), rg.Interval(0, 0.5 * k)).ToBrep()
        b1 = ajouter(boite)
        haut = cote = None
        for i in range(boite.Faces.Count):
            f = boite.Faces[i]
            n = f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid)
            if f.OrientationIsReversed:
                n = -n
            if n.Z > 0.9:
                haut = i
            elif abs(n.Z) < 0.1 and cote is None:
                cote = i
        dire(u"   boîte de 6 x 4 x 0,5 m : face du dessus n° %s, une face de côté n° %s" % (haut, cote))
        oid, values, bilan, _r = planter("pelouse", [(b1, haut)], {}, u"   pelouse sur le dessus seul")
        verdict(values["supports"][0].get("face") == haut, u"le support retient la face (%s)" % values["supports"][0].get("face"))
        pts, pieds = sommets(oid)
        r4 = [(0, 20), (6, 20), (6, 24), (0, 24)]
        d = debord(pts, S.Zone([r4]))
        verdict(d <= 0.005, u"rien ne dépasse de la face (%.3f m)" % d)
        verdict(all(abs(p[2] - 0.5) < 0.005 for p in pieds), u"tous les pieds sont sur le dessus (z = 0,50 m)")
        lu = doc.Objects.FindId(oid).Attributes.GetUserString(G.SUPPORT)
        verdict(lu == "%s|%d" % (b1, haut) and G.lien(lu) == (b1, haut), u"lien écrit sur l'objet et relu : %s" % lu)
        capture("revue3_face", [oid, b1])
        _o, _v, _b, refus = planter("pelouse", [(b1, cote)], {}, u"   pelouse sur une face de côté")
        verdict(_o is None and len(refus) == 1 and u"verticale" in refus[0], u"face verticale refusée avec un message")
        _o, _v, _b, refus = planter("pelouse", [(b1, 99)], {}, u"   face qui n'existe pas")
        verdict(_o is None and len(refus) == 1 and u"n'existe plus" in refus[0], u"face disparue refusée avec un message")
        # le volume entier, comme avant : vu de dessus, sa silhouette
        oid, values, bilan, _r = planter("pelouse", [b1], {"graine": 4}, u"   pelouse sur le volume entier (vu de dessus)")
        pts, pieds = sommets(oid)
        verdict(debord(pts, S.Zone([r4])) <= 0.005 and values["supports"][0].get("face") is None,
                u"volume entier : rien ne dépasse de sa silhouette")
        # arbres : le pied dans l'emprise, la couronne libre
        c3 = ajouter(rg.PolylineCurve([P3(x, y) for x, y in ((0, 30), (30, 30), (30, 50), (0, 50), (0, 30))]))
        oid, _v, bilan, _r = planter("bouleau", [c3], {}, u"   bouleaux dans un contour de 30 x 20 m")
        pts, pieds = sommets(oid)
        verdict(all(0 <= p[0] <= 30 and 30 <= p[1] <= 50 for p in pieds), u"arbres : %d pieds, tous dans le contour" % len(pieds))
    except Exception:
        erreur = traceback.format_exc()
        dire(erreur)

    # ---- nettoyage : seulement ce que ce script a créé, par identifiants et par noms
    vp.SetCameraLocations(camera[1], camera[0])
    vp.Camera35mmLensLength = camera[2]
    for i in crees:
        o = doc.Objects.FindId(i)
        if o is not None:
            doc.Objects.Delete(o, True)
    for _passe in range(4):
        for d in list(doc.InstanceDefinitions):
            if d is None or d.IsDeleted or d.Name in noms_avant:
                continue
            if (d.Name in blocs or d.Name.startswith(G.PREFIXE_DEF)) and not d.InUse(0):
                doc.InstanceDefinitions.Delete(d.Index, True, True)
    restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Name not in noms_avant]
    if calque_a_nous:
        try:
            doc.Layers.Delete(ic, True)
        except Exception as ex:
            dire(u"calque non supprimé : %s" % ex)
    dire(u"Nettoyage : %d objets vivants avant, %d maintenant ; blocs restants : %s" % (n_avant, vivants(), restes))
    dire(u"BILAN : %s" % (u"tout est conforme" if not echecs and not erreur else u"%d écart(s) : %s" % (
        len(echecs) + (1 if erreur else 0), u" | ".join(echecs + ([u"erreur, voir erreur3.txt"] if erreur else [])))))
    vue.Redraw()
    ecrire("journal3_%s.txt" % MOTEUR, u"\n".join(journal) + u"\n")
    if erreur:
        ecrire("erreur3.txt", erreur)


try:
    if os.path.exists(os.path.join(SORTIE, "erreur3.txt")):
        os.remove(os.path.join(SORTIE, "erreur3.txt"))
    revue()
except Exception:
    ecrire("erreur3.txt", traceback.format_exc())
    print(traceback.format_exc())
