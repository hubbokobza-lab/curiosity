# -*- coding: utf-8 -*-
u"""« Mettre à jour depuis le bloc » par le chemin de l'utilisateur (Rhino 8 ou 9) : un bloc du dessin sert à un garde-corps, une
moulure et un mur-rideau ; il est retouché ; objet sélectionné, commande Curiosity, bouton, puis Annuler ou OK. Les fenêtres sont les
vraies ; une minuterie y actionne les boutons. Efface, par identifiants, ce qu'il a créé. Travaille dans scriptcontext.doc.
Rapport : bouton_blocs.txt à côté du paquet. Lancer : _-RunPythonScript ".../tools/rhino_bouton_blocs.py" """
from __future__ import print_function
import io
import os
import sys
import traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RHINO = os.path.join(RACINE, "rhino")
for _p in (RHINO, RACINE):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

import Rhino
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import rhinoscriptsyntax as rs
import scriptcontext as sc
import System
import Eto.Forms as ef
import gdl_document

doc = sc.doc
gdl_document.actif = lambda: doc
import curiosity as C
import gdl_core as core
C._doc = lambda: doc
K = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
X, NOM = 3000.0, u"Bloc d'essai du bouton"
lignes, fautes = [], []


def vivants():
    r = rdo.ObjectEnumeratorSettings()
    r.HiddenObjects = r.LockedObjects = True
    return dict((o.Id, o) for o in doc.Objects.GetObjectList(r))


def barre(cote):
    b = rg.Box(rg.Plane.WorldXY, rg.Interval(-cote * K, cote * K), rg.Interval(-cote * K, cote * K), rg.Interval(0, K)).ToBrep()
    liste = System.Collections.Generic.List[rg.GeometryBase]()
    liste.Add(b)
    return liste


def volume(ids):
    """Somme des volumes des boîtes de ce qui est posé, blocs dépliés : change dès que le bloc employé a changé."""
    t = [0.0]

    def voir(g, xf):
        if isinstance(g, rg.InstanceReferenceGeometry):
            d = doc.InstanceDefinitions.FindId(g.ParentIdefId)
            for o in d.GetObjects():
                voir(o.Geometry, xf * g.Xform)
        else:
            t[0] += g.GetBoundingBox(xf).Volume / K ** 3
    for i in ids:
        voir(doc.Objects.FindId(i).Geometry, rg.Transform.Identity)
    return t[0]


def commande(oid, fin):
    """La commande sur l'objet : bouton des blocs, puis fin (« ok » ou « annuler »). Rend [(actif, phrase)] avant et après le clic."""
    with io.open(os.path.join(RHINO, "gdl.py"), encoding="utf-8") as f:
        source = f.read().rstrip()
    ns = {"__name__": "essai", "__file__": os.path.join(RHINO, "gdl.py")}
    exec(compile(source[:-len("main()")].replace("coding: utf-8", ""), "gdl.py", "exec"), ns)
    ouvertes, vu, vraie = [], [], core.OptionsDialog

    def fabrique(*a, **k):
        w = vraie(*a, **k)
        ouvertes.append(w)
        return w

    def tic(sender, e):
        for w in ouvertes:
            if not w.Visible:
                continue
            try:
                b = getattr(w, "bouton_blocs", None)
                if b is None:
                    fautes.append(u"« %s » : pas de bouton" % w.Title)
                    w.Close(False)
                elif not vu:
                    vu.append((b.Enabled, u"%s" % w.dit_blocs.Text, b.ParentWindow is not None and w.ligne_blocs.Visible))
                    b.PerformClick()
                    vu.append((b.Enabled, u"%s" % w.dit_blocs.Text, w.ligne_blocs.Visible))
                elif fin == "ok":
                    w.DefaultButton.PerformClick()
                else:
                    w.Close(False)
            except Exception:
                fautes.append(traceback.format_exc())
                w.Close(False)
            return
    core.OptionsDialog = ns["gdl_core"].OptionsDialog = fabrique
    m = ef.UITimer()
    m.Interval = 0.2
    m.Elapsed += tic
    rs.UnselectAllObjects()
    rs.SelectObject(oid)
    # les questions de la commande n'attendent personne : une boîte restée ouverte bloquerait Rhino
    boites = rs.MessageBox, rs.ListBox
    rs.MessageBox = lambda texte="", *a, **k: fautes.append(u"message : %s" % texte) or 1
    rs.ListBox = lambda items, *a, **k: next((i for i in items if i.startswith(u"Modifier")), None)
    try:
        m.Start()
        ns["main"]()
    finally:
        rs.MessageBox, rs.ListBox = boites
        m.Stop()
        core.OptionsDialog = ns["gdl_core"].OptionsDialog = vraie
    return vu


def essai(titre, poser, rang, fin):
    n0 = len(fautes)
    try:
        doc.InstanceDefinitions.ModifyGeometry(doc.InstanceDefinitions.Find(NOM).Index, barre(0.02))
        avant = set(vivants())
        ids = list(poser())
        v0 = volume(ids)
        doc.InstanceDefinitions.ModifyGeometry(doc.InstanceDefinitions.Find(NOM).Index, barre(0.03))
        vu = commande(ids[min(rang, len(ids) - 1)], fin)
        restent = [i for i in vivants() if i not in avant]
        v1 = volume(restent)
        lignes.append(u"%s, %s : avant %s ; après %s ; %d pièce(s) puis %d ; volume %.4f puis %.4f" % (
            titre, fin, vu[:1], vu[1:2], len(ids), len(restent), v0, v1))
        if len(vu) != 2 or not vu[0][0] or not vu[0][2] or vu[1][0]:
            fautes.append(u"%s : bouton attendu actif et visible, puis éteint après le clic : %s" % (titre, vu))
        if len(restent) != len(ids):
            fautes.append(u"%s : %d pièces au lieu de %d" % (titre, len(restent), len(ids)))
        if not v1 > v0 * 1.005:      # un mur-rideau est surtout fait de panneaux : ses montants grossis pèsent moins de 2 %
            fautes.append(u"%s : la pièce posée n'a pas suivi le bloc" % titre)
        if doc.InstanceDefinitions.Find(NOM) is None:
            fautes.append(u"%s : le bloc du dessin a disparu" % titre)
    except Exception:
        fautes.append(titre + u" : " + traceback.format_exc())
    lignes.append(u"%s, %s : %s" % (titre, fin, u"bon" if len(fautes) == n0 else u"FAUTES"))


def main():
    avant, blocs = set(vivants()), set(d.Id for d in doc.InstanceDefinitions if d and not d.IsDeleted)
    calques = set(l.Id for l in doc.Layers if not l.IsDeleted)
    n, src = [0], u"bloc:" + NOM

    def ligne(pts):
        n[0] += 8
        return doc.Objects.AddCurve(rg.PolylineCurve([rg.Point3d((X + x) * K, (n[0] + y) * K, z * K) for x, y, z in pts]))
    try:
        doc.InstanceDefinitions.Add(NOM, u"", rg.Point3d.Origin, barre(0.02))
        for fin in ("annuler", "ok"):
            c = ligne([(0, 0, 0), (4, 0, 0)])
            essai(u"garde-corps", lambda: C.poser("garde-corps:Barreaux", c, poteau=src), 0, fin)
            c2 = ligne([(0, 0, 0), (4, 0, 0)])
            essai(u"moulure", lambda: C.poser("moulure:element", c2, element=src), 0, fin)
            n[0] += 8
            s = doc.Objects.AddSurface(rg.PlaneSurface(rg.Plane(rg.Point3d(X * K, n[0] * K, 0), rg.Vector3d.XAxis, rg.Vector3d.ZAxis),
                                                       rg.Interval(0, 4 * K), rg.Interval(0, 3 * K)))
            for rang in (0, 5):          # n'importe quelle pièce du mur fait l'affaire
                essai(u"mur-rideau, pièce %d" % rang, lambda: C.poser("mur-rideau:Mur-rideau", s, montant_src=src), rang, fin)
    except Exception:
        fautes.append(traceback.format_exc())
    finally:
        rs.UnselectAllObjects()
        for i in [i for i in vivants() if i not in avant]:
            doc.Objects.Delete(i, True)
        for _t in range(4):
            for d in [d for d in doc.InstanceDefinitions if d and not d.IsDeleted and d.Id not in blocs and not d.InUse(0)]:
                doc.InstanceDefinitions.Delete(d.Index, True, True)
        for l in [l for l in doc.Layers if not l.IsDeleted and l.Id not in calques][::-1]:
            doc.Layers.Delete(l.Index, True)
        lignes.append(u"document rendu : %s" % (set(vivants()) == avant))
        with io.open(os.path.join(RACINE, "bouton_blocs.txt"), "w", encoding="utf-8") as f:
            f.write(u"\n".join(lignes + [u"", u"%d faute(s)" % len(fautes)] + fautes))
        print("bouton_blocs.txt : %d faute(s)" % len(fautes))


if __name__ == "__main__":
    main()
