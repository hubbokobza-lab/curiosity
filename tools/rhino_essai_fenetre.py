# -*- coding: utf-8 -*-
"""Essai Rhino du bouton Fenêtre, en plusieurs passages (le numéro est lu dans FRASUI_SORTIE/passage.txt) :
    1  mur déjà percé d'une porte ; pose de 3 fenêtres ; réglages modifiés ; mur copié, retouché ; captures
    2  déplace une fenêtre sans rien demander à l'outil : le suivi doit reperçer après la commande
    3  constate, puis supprime une fenêtre ; 4 constate, puis montre la fenêtre de réglages (non modale)
    9  ferme tout et n'efface que les identifiants notés
Mêmes règles que rhino_essai_frasui.py : verrou, x = -300 m, calque « fenetres-portes »."""
from __future__ import division, print_function, absolute_import
import io, os, sys, time, traceback
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.environ.get("FRASUI_SORTIE") or os.path.join(os.path.dirname(ROOT), "essai_frasui")
for d in (os.path.join(ROOT, "rhino"), ROOT):
    while d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc

CALQUE, X0, EP = "fenetres-portes", -300.0, 0.30
ETAT = "Curiosity essai fenetre"


def lire(nom):
    with io.open(os.path.join(SORTIE, nom), encoding="utf-8") as f:
        return f.read().strip()


def dire(*a):
    with io.open(os.path.join(SORTIE, "journal_fenetre.txt"), "a", encoding="utf-8") as f:
        f.write(u" ".join(u"%s" % x for x in a) + u"\n")


PASSAGE = lire("passage.txt")
if PASSAGE == "1":
    for _n in list(sys.modules):
        if _n == "gdl" or _n.startswith("gdl.") or _n.startswith("gdl_"):
            del sys.modules[_n]


def main():
    if "fenetres-portes" not in lire(lire("verrou.txt")):
        dire("verrou pris par une autre session : rien fait")
        return
    import gdl_core as core, gdl_menuiserie as F, gdl_mur, gdl_mur_hote as H
    doc = sc.doc
    k = core.unit_factor(doc)
    if PASSAGE == "1":
        sc.sticky[ETAT] = {"objets": [], "definitions": [], "calques": [], "fen": [], "form": None}
    S = sc.sticky[ETAT]

    if PASSAGE == "1":   # note les définitions créées (le suivi, dans la même session, passe aussi par là)
        definir = core.ensure_definition

        def noter(d, spec, values):
            nom = core._def_name(spec["id"], values, spec.get("version", ""))
            la = d.InstanceDefinitions.Find(nom) is not None
            idx, nom = definir(d, spec, values)
            if not la and idx >= 0:
                S["definitions"].append(d.InstanceDefinitions[idx].Id)
            return idx, nom
        core.ensure_definition = noter

    def brep(oid):
        return H._brep(doc.Objects.FindId(oid).Geometry)

    def constat(titre, mur):
        b = brep(mur)
        libres, pleins = [], []
        for f in S["fen"]:
            o = doc.Objects.FindId(f)
            if o is None or o.IsDeleted:
                continue
            r = F.reglages(o)
            p = rg.Point3d(0, -(EP / 2 - r["retrait"]) * k, F.hauteur(o) * k / 2)
            p.Transform(o.InstanceXform)
            (pleins if b.IsPointInside(p, doc.ModelAbsoluteTolerance, False) else libres).append(str(f)[:4])
        dire(u"%s : mur %.3f m3, valide %s, plein %s, %d faces ; en face d'un trou %s, bouchees %s ; suivi %s"
             % (titre, b.GetVolume() / k ** 3, b.IsValid, b.IsSolid, b.Faces.Count, libres, pleins,
                len((H.lire(doc.Objects.FindId(mur)) or {"trous": []})["trous"])))

    if PASSAGE == "1":
        dire("==== Rhino", Rhino.RhinoApp.Version, sys.version.split()[0], "facteur", k)
        i = doc.Layers.FindByFullPath(CALQUE, -1)
        if i < 0:
            lay = rdo.Layer()
            lay.Name = CALQUE
            i = doc.Layers.Add(lay)
            S["calques"].append(doc.Layers[i].Id)
        a = rdo.ObjectAttributes()
        a.LayerIndex = i
        a.ColorSource = rdo.ObjectColorSource.ColorFromObject
        a.ObjectColor = System.Drawing.Color.FromArgb(225, 222, 214)

        def boite(x0, x1, y0, y1, z0, z1):
            return rg.Box(rg.Plane.WorldXY, rg.Interval((X0 + x0) * k, (X0 + x1) * k), rg.Interval(y0 * k, y1 * k),
                          rg.Interval(z0 * k, z1 * k)).ToBrep()
        mur = doc.Objects.AddBrep(boite(0, 12, 0, EP, 0, 2.9), a)
        S["objets"].append(mur)
        S["mur"] = mur
        gdl_mur.percer(doc, mur, [boite(0.6, 1.5, -0.1, EP + 0.1, -0.02, 2.1)])   # porte d'un autre outil
        constat("mur avec une porte existante", mur)
        F.veiller()
        cas = [(3.0, 0.9, dict(l=1.4, h=1.25, vantaux=2, ouverture="francaise", angle=35.0)),
               (6.0, 0.6, dict(forme="anse", l=1.6, h=1.8, petit=1.3, vantaux=2, ouverture="francaise")),
               (9.3, 0.3, dict(forme="trapeze", l=1.5, h=2.2, petit=1.4, vantaux=1, ouverture="droite", pente="droite"))]
        for x, allege, reg in cas:
            t = time.time()
            r = gdl_mur.mur_solide(brep(mur), rg.Point3d((X0 + x) * k, 0, 2.85 * k))
            o, n, e = r
            oid = F.poser_et_percer(doc, dict(F.M.DEFAUTS, allege=allege, **reg), (rg.Point3d(o.X, o.Y, 0), n, e, mur))
            S["objets"].append(oid)
            S["fen"].append(oid)
            constat("pose %s en %.1f s" % (reg.get("forme", "rect"), time.time() - t), mur)
        f0 = doc.Objects.FindId(S["fen"][0])
        avant = F.reglages(f0)
        avant["allege"] = 0.9
        t = time.time()
        F.appliquer(doc, f0, avant, dict(avant, l=2.1, h=1.5, vantaux=3, ouverture="cotes", allege=0.7, retrait=0.15))
        f0 = doc.Objects.FindId(S["fen"][0])
        r = F.reglages(f0)
        dire("modifiee en %.1f s : l %s retrait %s allege %.3f" % (time.time() - t, r["l"], r["retrait"], f0.InstanceXform.M23 / k))
        constat("apres modification", mur)
        # mur copié seul : ses trous disparaissent, les fenêtres d'origine ne bougent pas
        c = doc.Objects.Transform(mur, rg.Transform.Translation(0, 6 * k, 0), False)
        S["objets"].append(c)
        F.actualiser(doc)
        constat("mur d'origine apres copie", mur)
        dire("copie sans fenetre : %.3f m3, suivie %s" % (brep(c).GetVolume() / k ** 3, H.lire(doc.Objects.FindId(c)) is not None))
        # mur retouché à la main : réservation de 0,3 m dans le haut
        gdl_mur.percer(doc, mur, [boite(11, 11.3, -0.1, EP + 0.1, 2.4, 2.7)])
        F.actualiser(doc)
        constat("apres reservation a la main (-0,027)", mur)
        # mur déplacé et tourné : les fenêtres suivent
        x0 = doc.Objects.FindId(S["fen"][1]).InstanceXform.M03
        doc.Objects.Transform(mur, rg.Transform.Translation(0, -3 * k, 0) * rg.Transform.Rotation(
            0.1, rg.Vector3d.ZAxis, rg.Point3d(X0 * k, 0, 0)), True)
        F.actualiser(doc)
        constat("apres deplacement du mur (fenetre 2 : %.2f m)" % ((doc.Objects.FindId(S["fen"][1]).InstanceXform.M03 - x0) / k), mur)
        dire("en attente de suivi :", sc.sticky[F.VEILLE].a_faire)
    elif PASSAGE == "2":
        constat("avant deplacement", S["mur"])
        o = doc.Objects.FindId(S["fen"][1])
        u = rg.Vector3d(1, 0, 0)
        u.Transform(o.InstanceXform)
        # la commande Déplacer de Rhino est lancée après ce script, sur la fenêtre 2 seule sélectionnée
        def fin(s, e):
            try:
                v = sc.sticky[F.VEILLE]
                dire("fin de commande %s : a_faire %s, enregistrement ouvert %s n %s" % (
                    e.CommandEnglishName, v.a_faire, doc.UndoRecordingIsActive, doc.CurrentUndoRecordSerialNumber))
            except Exception:
                pass
        S["fin"] = fin
        Rhino.Commands.Command.EndCommand += fin
        doc.Objects.UnselectAll()
        doc.Objects.Select(o.Id)
        u = u * (-0.6 * k)
        with io.open(os.path.join(SORTIE, "deplacer.txt"), "w", encoding="utf-8") as f:
            f.write(u"_Move w0,0,0 w%.4f,%.4f,%.4f" % (u.X, u.Y, 0.15 * k))
    elif PASSAGE == "3":
        Rhino.Commands.Command.EndCommand -= S["fin"]
        doc.Objects.UnselectAll()
        constat("apres suivi", S["mur"])
        capture(doc, S, k, "deplacee")
        doc.Objects.Delete(S["fen"][2], True)
        f0 = doc.Objects.FindId(S["fen"][0])      # et copie la fenêtre 1 à cet endroit
        u = rg.Vector3d(1, 0, 0)
        u.Transform(f0.InstanceXform)
        c = doc.Objects.Transform(f0.Id, rg.Transform.Translation(u * (-6.3 * k)), False)
        S["objets"].append(c)
        S["fen"].append(c)
    elif PASSAGE == "4":
        constat("fenetre 3 supprimee, fenetre 1 copiee, apres suivi", S["mur"])
        capture(doc, S, k, "supprimee")
        import gdl_lib, gdl_sync
        vrai, dos, F._LIB = gdl_lib.ROOT, gdl_sync.dossier, None
        gdl_lib.ROOT, gdl_sync.dossier = "/nulle/part", lambda: "/nulle/part"
        dire("sans bibliotheque :", F.bibliotheque(), "|", F.message_absente().replace("\n", " / "))
        gdl_lib.ROOT, gdl_sync.dossier = vrai, dos
        dire("bibliotheque :", F.dossiers(), F.bibliotheque() is not None)
        import Eto.Forms as ef, Eto.Drawing as ed
        t = time.time()
        dlg = F.dialogue(dict(F.reglages(doc.Objects.FindId(S["fen"][0])), allege=0.7))
        form = ef.Form()
        form.Title = u"Essai : réglages de la fenêtre"
        form.Padding = ed.Padding(12)
        contenu = dlg.Content
        dlg.Content = None
        form.Content = contenu
        form.Show()
        if os.path.isfile(os.path.join(SORTIE, "avance.txt")):   # montre le second onglet
            for c in contenu.Children:
                if isinstance(c, ef.TabControl):
                    c.SelectedIndex = 1
        S["form"], S["dlg"] = form, dlg
        dire("reglages montres en %.1f s" % (time.time() - t))
    elif PASSAGE == "9":
        if S.get("form") is not None:
            S["form"].Close()
        v = sc.sticky.get(F.VEILLE)
        if v is not None:
            v.arreter()
            sc.sticky[F.VEILLE] = None
        for oid in S["objets"]:
            o = doc.Objects.FindId(oid)
            if o is not None and not o.IsDeleted and not doc.Objects.Delete(oid, True):
                dire("LAISSE objet", oid)
        for did in S["definitions"]:
            d = doc.InstanceDefinitions.FindId(did)
            if d is None or d.IsDeleted:
                continue
            if d.GetReferences(1) or not doc.InstanceDefinitions.Delete(d.Index, False, True):
                dire("LAISSE definition", d.Name)
        for lid in S["calques"]:
            l = doc.Layers.FindId(lid)
            if l is not None and not l.IsDeleted and (doc.Objects.FindByLayer(l) or not doc.Layers.Delete(l.Index, True)):
                dire("LAISSE calque", l.Name)
        doc.Views.Redraw()
        sc.sticky[ETAT] = None
        dire("nettoye")


def capture(doc, S, k, nom):
    active, vue = doc.Views.ActiveView, None
    try:
        vue = doc.Views.Add("essai fenetre", Rhino.Display.DefinedViewportProjection.Perspective,
                            System.Drawing.Rectangle(0, 0, 1000, 500), True)
        vp = vue.ActiveViewport
        mode = Rhino.Display.DisplayModeDescription.GetDisplayMode(Rhino.Display.DisplayModeDescription.ShadedId)
        vp.DisplayMode = mode
        vp.ConstructionGridVisible = vp.ConstructionAxesVisible = vp.WorldAxesVisible = False
        bb = doc.Objects.FindId(S["mur"]).Geometry.GetBoundingBox(True)
        c = bb.Center
        for suffixe, dy in (("exterieur", -1), ("interieur", 1)):
            vp.SetCameraLocations(c, rg.Point3d(c.X - 3.5 * k * dy, c.Y + dy * 12 * k, 2.8 * k))
            vp.ZoomBoundingBox(bb)
            vue.Redraw()
            vue.CaptureToBitmap(System.Drawing.Size(2400, 1200), mode).Save(
                os.path.join(SORTIE, "fenetre_%s_%s.png" % (nom, suffixe)))
    finally:
        if vue is not None:
            vue.Close()
        if active is not None:
            doc.Views.ActiveView = active


try:
    main()
except Exception:
    dire(traceback.format_exc())
dire("FIN", PASSAGE)
