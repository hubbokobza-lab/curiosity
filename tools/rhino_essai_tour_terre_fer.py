# -*- coding: utf-8 -*-
"""Profil, céramiques et ferronnerie dans Rhino 9 : balustrade et table à pieds tournés, corniche tirée du profil, étagère de céramiques et de verres,
garde-corps en fer droit, courbe, en pente et d'après des courbes. Document NEUF, laissé ouvert, étiqueté ; les autres documents ne sont pas touchés.

À lancer par _-RunPythonScript. sc.sticky["curiosity_ttf"] = {"sortie": dossier}. Aucune question, aucune fenêtre : chaque erreur va au journal."""
from __future__ import division, print_function
import io
import math
import os
import sys
import time
import traceback
import scriptcontext as sc
import Rhino
import Rhino.Geometry as rg
import System

ICI = os.path.dirname(os.path.abspath(__file__))
RH = os.path.normpath(os.path.join(ICI, "..", "rhino"))
journal = []


def note(t):
    journal.append(t if isinstance(t, type(u"")) else t.decode("utf-8", "replace"))


def ecrire(dossier):
    with io.open(os.path.join(dossier, "journal.txt"), "w", encoding="utf-8") as h:
        h.write(u"\n".join(journal) + u"\n")


def scene(doc, curiosity):
    """Pose tout. Rend [(nom de la vue, cible, œil)] en mètres."""
    import garde_corps_normes as GN
    import gdl_core as core
    import gdl_garde_corps as GC
    import gdl_lien
    import gdl_tour_bloc as B
    import json
    import terre_plan as C
    import tour_plan as T
    k = core.unit_factor(doc)
    pt = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
    ligne = lambda *P: rg.PolylineCurve([pt(*p) for p in P])

    def materiau(nom, rgb):
        m = Rhino.DocObjects.Material()
        m.Name, m.DiffuseColor = nom, System.Drawing.Color.FromArgb(*rgb)
        a = Rhino.DocObjects.ObjectAttributes()
        a.MaterialIndex, a.MaterialSource = doc.Materials.Add(m), Rhino.DocObjects.ObjectMaterialSource.MaterialFromObject
        a.ObjectColor, a.ColorSource = m.DiffuseColor, Rhino.DocObjects.ObjectColorSource.ColorFromObject
        return a
    mur, bois = materiau(u"Essai mur", (232, 229, 223)), materiau(u"Essai bois", (150, 112, 74))
    boite = lambda x0, y0, z0, x1, y1, z1, a: doc.Objects.AddBrep(rg.Box(rg.BoundingBox(pt(x0, y0, z0), pt(x1, y1, z1))).ToBrep(), a)

    def texte(t, x, y, h=0.12):
        doc.Objects.AddText(t, rg.Plane(pt(x, y, 0), rg.Vector3d.ZAxis), h * k, "Arial", False, False)

    def poser(quoi, outil, entree, **r):
        t = time.time()
        try:
            ids = curiosity.poser(outil, entree, **r)
        except Exception:
            note(u"FAUTE  %s\n%s" % (quoi, traceback.format_exc()))
            return None
        o = doc.Objects.FindId(System.Guid(str(ids[0])))
        etat = {"faces": 0, "tri": 0, "ouverts": 0, "faux": 0}

        def voir(d):
            for q in d.GetObjects():
                if isinstance(q, Rhino.DocObjects.InstanceObject):
                    voir(q.InstanceDefinition)
                    continue
                g = q.Geometry
                etat["faux"] += 0 if g.IsValid else 1
                if isinstance(g, rg.Mesh):
                    etat["faces"] += g.Faces.Count
                    etat["tri"] += g.Faces.TriangleCount
                elif isinstance(g, rg.Brep) and not g.IsSolid:
                    etat["ouverts"] += 1
        voir(o.InstanceDefinition)
        note(u"%s  %s : %.2f s, %d faces dont %d triangles, %d pièces non valides, %d solides ouverts" % (
            u"ok   " if not etat["faux"] else u"FAUTE", quoi, time.time() - t, etat["faces"], etat["tri"], etat["faux"], etat["ouverts"]))
        return o.Id

    def norme(quoi, oid):
        if oid is None:
            return
        v = json.loads(doc.Objects.FindId(oid).Attributes.GetUserString(core.USER_PARAMS))
        b = GN.bilan(GC.mesurer(v))
        note(u"       %s : hauteur %.3f, module %.3f, %s" % (quoi, v["hauteur"], v["fer_pas"], GN.phrase(b).replace(u"\n", u" ")))
    vues = []
    vue = lambda nom, c, o: vues.append((nom, pt(*c), pt(*o)))
    texte(u"Profil, céramiques et ferronnerie - %s" % time.strftime("%d/%m/%Y"), 0, -5.2, 0.35)
    texte(u"A regarder : balustres et des, table, corniche, étagère ; fer droit, courbe, en pente, mes courbes. Tirer un point des courbes rouges : l'objet suit.", 0, -5.7, 0.16)
    boite(-1, -5, -0.05, 27, 5, -0.001, mur)
    for cle, nom, usage in (("poire", u"Essai balustre", B.REVOLUTION), ("poteau", u"Essai poteau", B.REVOLUTION), ("table", u"Essai pied de table", B.REVOLUTION),
                            ("corniche", u"Essai corniche", B.EXTRUSION)):
        s, m = B.enregistrer(doc, nom, B.recette(T.modele(cle), usage=usage))
        note(u"%s  bloc %s %s" % (u"ok   " if s else u"FAUTE", nom, m or u""))
    # 1. balustrade
    poser(u"garde-corps à balustres tournés", "garde-corps:Barreaux", ligne((0, 0), (3.6, 0)), barreau_src=u"bloc:Essai balustre", poteau_src=u"bloc:Essai poteau")
    texte(u"Balustres tournés", 0, -0.6)
    vue("tour_balustrade", (1.8, 0, 0.5), (0.9, -1.9, 1.35))
    # 2. table
    poser(u"table à pieds tournés", "pieds", ligne((5, -0.5, 0.72), (6.8, -0.5, 0.72), (6.8, 0.4, 0.72), (5, 0.4, 0.72), (5, -0.5, 0.72)),
          pied_source=u"bloc:Essai pied de table", pied_plateau="plateau", pied_hauteur=0.72)
    texte(u"Table à pieds tournés", 5, -1.1)
    vue("tour_table", (5.9, 0, 0.4), (4.4, -3.0, 1.35))
    # 3. corniche dans un angle
    boite(8, 1.2, 0, 11, 1.3, 2.7, mur)
    boite(11, -1.2, 0, 11.1, 1.3, 2.7, mur)
    poser(u"corniche tirée du profil", "moulure:element", ligne((11, -1.2, 2.5), (11, 1.2, 2.5), (8, 1.2, 2.5)), element=u"bloc:Essai corniche")
    texte(u"Corniche d'après un bloc de l'outil Profil", 8, -1.7)
    vue("tour_corniche", (10.5, 0.8, 2.5), (8.7, -1.0, 1.7))
    # 4. étagère
    for z in (0.40, 0.95, 1.50):
        boite(12.5, 0.0, z - 0.03, 15.1, 0.42, z, bois)
    boite(12.47, 0.42, 0, 15.13, 0.46, 2.1, mur)
    x, rang, zs = 12.62, 0, (1.50, 0.95, 0.40)
    for cle in C.MODELES if not isinstance(C.MODELES, (list, tuple)) else [m[0] for m in C.MODELES]:
        if cle == "vase_sol":
            poser(cle, "ceramique:" + cle, pt(15.6, 0.0, 0))
            continue
        larg = 0.36 if cle in ("assiette", "bol_large", "pied_lampe") else 0.30
        if x + larg > 15.05:
            x, rang = 12.62, rang + 1
        poser(cle, "ceramique:" + cle, pt(x + larg / 2, 0.2, zs[min(rang, 2)]))
        x += larg
    texte(u"22 céramiques et verres", 12.5, -0.6)
    vue("terre_etagere", (13.95, 0.1, 1.1), (13.2, -2.9, 1.5))
    vue("terre_detail", (13.6, 0.1, 1.1), (13.3, -1.3, 1.35))
    # 5. ferronnerie
    norme(u"droit", poser(u"fer droit", "garde-corps:fer_volutes_c", ligne((0, 3), (3, 3))))
    texte(u"Volutes en C", 0, 2.4)
    vue("fer_droit", (1.5, 3, 0.5), (0.6, 0.6, 1.25))
    P = [pt(5, 2.6), pt(6.2, 2.2), pt(7.4, 3.6), pt(8.8, 3.2)]
    courbe = rg.NurbsCurve.Create(False, 3, P)
    a = Rhino.DocObjects.ObjectAttributes()
    a.ObjectColor, a.ColorSource = System.Drawing.Color.FromArgb(200, 40, 40), Rhino.DocObjects.ObjectColorSource.ColorFromObject
    cid = doc.Objects.AddCurve(courbe, a)
    oid = poser(u"fer sur courbe libre", "garde-corps:fer_coeurs", cid)
    norme(u"courbe", oid)
    texte(u"Coeurs, sur une courbe libre", 5, 1.7)
    vue("fer_courbe", (6.9, 2.9, 0.5), (5.6, 0.2, 1.8))
    norme(u"pente", poser(u"fer en pente", "garde-corps:fer_losanges", ligne((10.5, 3), (13.3, 3, 1.75))))
    texte(u"Losanges, en pente d'escalier", 10.5, 2.4)
    vue("fer_pente", (11.9, 3, 1.4), (10.9, 6.6, 2.1))
    n = 24
    helice = rg.Curve.CreateInterpolatedCurve([pt(16.6 + 1.4 * math.cos(2.4 * i / n), 2.6 + 1.4 * math.sin(2.4 * i / n), 1.5 * i / n) for i in range(n + 1)], 3) or \
        ligne(*[(16.6 + 1.4 * math.cos(2.4 * i / n), 2.6 + 1.4 * math.sin(2.4 * i / n), 1.5 * i / n) for i in range(n + 1)])
    norme(u"hélice", poser(u"fer en hélice", "garde-corps:fer_ogives", helice))
    texte(u"Ogives, en hélice", 15.4, 2.0)
    vue("fer_helice", (16.7, 3.4, 1.2), (15.6, -0.8, 2.9))
    motif = [ligne(*[(0.06 + 0.045 * math.sin(i * math.pi / 20), -3.6 + 0.8 * i / 80.0) for i in range(81)]), ligne((0, -3.6), (0, -2.8))]
    norme(u"mes courbes", poser(u"mes courbes", "garde-corps:fer_libre", ligne((0, -2.2), (3, -2.2)), motif=motif))
    texte(u"D'après deux courbes dessinées", 0, -2.6)
    vue("fer_libre", (1.5, -2.2, 0.5), (0.6, -4.9, 1.25))
    # 6. tirer un point : le garde-corps suit
    if oid is not None:
        t = time.time()
        P[3] = pt(9.2, 2.4)
        doc.Objects.Replace(cid, rg.NurbsCurve.Create(False, 3, P))
        r = gdl_lien.mettre_a_jour(doc, [str(cid)], False)
        note(u"       point tiré : %s, %.2f s" % (r, time.time() - t))
        vue("fer_courbe_tiree", (7.1, 2.8, 0.5), (5.6, 0.0, 1.9))
    vue("ensemble", (9, 0.5, 0.5), (4.0, -13.0, 9.0))
    return vues


def essai(sortie):
    avant = dict(sys.modules)
    for n in list(sys.modules):              # le Curiosity déjà chargé vient d'un autre dossier : écarté, puis remis
        if os.path.exists(os.path.join(RH, n.split(".")[0] + ".py")) or n.split(".")[0] == "gdl":
            del sys.modules[n]
    chemin, ancien, voulu, avant_doc = list(sys.path), sc.doc, [None], Rhino.RhinoDoc.ActiveDoc
    sys.path[:0] = [RH, os.path.join(RH, "..")]
    try:
        doc = voulu[0] = Rhino.RhinoDoc.Create(None)
        doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
        sc.doc = doc
        import gdl_document
        gdl_document.actif = lambda: doc
        import curiosity
        t = time.time()
        vues = scene(doc, curiosity)
        note(u"Pose de l'ensemble : %.1f s" % (time.time() - t))
        ecrire(sortie)                       # avant les images : sans fenêtre de document, la capture peut bloquer Rhino
        doc.Objects.UnselectAll()
        if avant_doc is None:
            raise Exception(u"Aucun document ouvert : pas d'images. Ouvrir un document, puis relancer.")
        vue = next((v for v in doc.Views if v.ActiveViewport.IsPerspectiveProjection), None) or doc.Views.ActiveView
        vp = vue.ActiveViewport
        mode = next((m for m in Rhino.Display.DisplayModeDescription.GetDisplayModes() if m.EnglishName == "Rendered"), vp.DisplayMode)
        vp.DisplayMode = mode
        for nom, cible, oeil in vues:
            vp.SetCameraLocations(cible, oeil)
            vue.Redraw()
            vue.CaptureToBitmap(System.Drawing.Size(1400, 900), mode).Save(os.path.join(sortie, nom + ".png"))
        doc.Views.Redraw()
        note(u"FINI")
    finally:
        sc.doc = ancien
        sys.path[:] = chemin
        for n in list(sys.modules):          # rien de ce dossier ne reste chargé pour les commandes de l'utilisateur
            if n not in avant or (getattr(sys.modules[n], "__file__", None) or "").startswith(RH):
                del sys.modules[n]
        for n, m in avant.items():
            sys.modules.setdefault(n, m)


ordre = sc.sticky.get("curiosity_ttf")
if ordre:
    try:
        essai(ordre["sortie"])
    except Exception:
        note(u"FAUTE  %s" % traceback.format_exc())
    ecrire(ordre["sortie"])
    sc.sticky.pop("curiosity_ttf", None)
