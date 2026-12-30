# -*- coding: utf-8 -*-
u"""« Changer de type… » par le chemin de l'utilisateur (Rhino 8 ou 9) : objet sélectionné, commande Curiosity, bouton
« Changer de type… », sélecteur, bouton Remplacer, fenêtre d'options, OK. Les fenêtres et leurs gestionnaires sont les
vrais ; une minuterie y actionne les boutons. Travaille loin de l'origine et efface, par identifiants, ce qu'il a créé.
Rapport : type.txt à côté du paquet. Lancer : _-RunPythonScript ".../tools/rhino_type.py" """
from __future__ import print_function
import io
import json
import math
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

doc = Rhino.RhinoDoc.ActiveDoc
sc.doc = doc
X = 500.0    # loin de l'origine (m)
lignes, fautes = [], []


def vivants():
    s = rdo.ObjectEnumeratorSettings()
    s.HiddenObjects = s.LockedObjects = True
    return dict((o.Id, o) for o in doc.Objects.GetObjectList(s))


def commande(actions):
    """Lance rhino/gdl.py ; actions : ce qu'on fait dans chaque fenêtre, dans l'ordre. Rend [(titre, types proposés)]."""
    f = os.path.join(RHINO, "gdl.py")
    with io.open(f, encoding="utf-8") as s:
        source = s.read().rstrip()
    ns = {"__name__": "__main__", "__file__": f}
    exec(compile(source[:-len("main()")].replace("coding: utf-8", ""), f, "exec"), ns)
    ouvertes, vues, vu, reste = [], [], [], list(actions)

    def noter(genre, classe):
        def creer(*a):
            w = classe(*a)
            ouvertes.append((genre, w))
            return w
        return creer

    def boutons(c):
        for x in c.Children:
            if isinstance(x, ef.Button):
                yield x

    def tic(sender, e):
        try:
            for genre, w in list(ouvertes):
                if not w.Visible or w in vues:
                    continue
                vues.append(w)
                a = reste.pop(0) if reste else "annuler"
                if genre == "Picker":
                    vu.append((u"%s" % w.Title, [x["choix"] for x in w.liste], w.entree and w.entree["choix"]))
                    e_ = next((x for x in w.liste if x["choix"] == a), None)
                    if e_ is None:
                        if a != "annuler":
                            fautes.append(u"%s n'est pas proposé" % a)
                        w.Close(False)
                    else:
                        w.grille.choisir(e_)
                        w.ok.PerformClick()
                elif a == "type":
                    b = next((x for x in boutons(w) if x.Text.startswith("Changer de type")), None)
                    if b is None:
                        fautes.append(u"pas de bouton « Changer de type… » dans « %s »" % w.Title)
                        w.Close(False)
                    else:
                        b.PerformClick()
                elif a == "ok":
                    vu.append((u"options", u"%s" % w.Title, dict(w.values)))
                    w.DefaultButton.PerformClick()
                else:
                    w.Close(False)
                return
        except Exception:
            fautes.append(traceback.format_exc())
            for _g, w in ouvertes:
                if w.Visible:
                    w.Close(False)

    def message(texte="", *a, **k):
        fautes.append(u"message : %s" % texte)
        return 1
    ns["gdl_picker"].Picker = noter("Picker", ns["gdl_picker"].Picker)
    ns["gdl_core"].OptionsDialog = noter("OptionsDialog", ns["gdl_core"].OptionsDialog)
    anciens = rs.MessageBox, rs.ListBox
    rs.MessageBox, rs.ListBox = message, lambda items, *a, **k: next((i for i in items if i.startswith(("Modifier", u"Réglages"))), items[0])
    m = ef.UITimer()
    m.Interval = 0.05
    m.Elapsed += tic
    try:
        m.Start()
        ns["main"]()
    finally:
        m.Stop()
        rs.MessageBox, rs.ListBox = anciens
    if reste:
        fautes.append(u"étapes non atteintes : %s" % reste)
    return vu


def boite(ids):
    bb = rg.BoundingBox.Empty
    for i in ids:
        bb.Union(doc.Objects.FindId(i).Geometry.GetBoundingBox(True))
    return bb


def essai(titre, entree, poser, suites, lien=None):
    """entree : identifiant (ou None) ; poser() -> objets ; suites : [(actions, GDL_ID attendu, réglages attendus)]."""
    n0 = len(fautes)
    try:
        oid = list(poser())[0]
        a = doc.Objects.FindId(oid).Attributes.Duplicate()
        a.LayerIndex = CALQUE
        doc.Objects.ModifyAttributes(oid, a, True)
        d_ou = None      # un mur-rideau range ses pièces dans ses calques : ce qui vient après lui n'a pas de calque à reprendre
        for actions, ident, attendus in suites:
            rs.UnselectAllObjects()
            rs.SelectObject(oid)
            avant, b0 = set(vivants()), boite([oid])
            mr = "MUR-RIDEAU" if doc.Objects.FindId(oid).Attributes.GetUserString("Curiosity Mur-rideau") else ""
            vu = commande(actions)
            neufs = [i for i in vivants() if i not in avant]
            partis = [i for i in avant if i not in vivants()]
            ids = neufs or [oid]
            o = doc.Objects.FindId(ids[0])
            at = o.Attributes
            pic = next((v for v in vu if v[0].startswith("Changer")), None)
            cal = set(doc.Objects.FindId(i).Attributes.LayerIndex for i in ids)
            t = "MUR-RIDEAU" if at.GetUserString("Curiosity Mur-rideau") else at.GetUserString("GDL_ID")
            vals = json.loads(at.GetUserString("GDL_PARAMS") or "{}")
            b1 = boite(ids)
            lignes.append(u"%s > %s : %s ; %d posé(s), %d retiré(s) ; %s types proposés, actuel %s ; calque gardé %s" % (
                titre, actions[1], t, len(neufs), len(partis), len(pic[1]) if pic else "?", pic and pic[2], cal == set([CALQUE])))
            if t != ident:
                fautes.append(u"%s : attendu %s, obtenu %s" % (titre, ident, t))
            if "MUR-RIDEAU" not in (ident, d_ou) and cal != set([CALQUE]):
                fautes.append(u"%s : calque perdu" % titre)
            d_ou = ident
            for n, v in attendus.items():
                w = vals.get(n)
                if w != v and not (isinstance(v, float) and isinstance(w, (int, float)) and abs(w - v) < 1e-6):
                    fautes.append(u"%s : %s = %s au lieu de %s" % (titre, n, w, v))
            if entree is not None:
                liens = u" ".join(at.GetUserString(c) or "" for c in ("Curiosity Courbe", "Curiosity courbe", "Curiosity Support",
                                  "Curiosity Emprise", "Curiosity Mur-rideau Surface")).lower()
                if str(entree).lower() not in liens:
                    fautes.append(u"%s : lien à l'entrée perdu" % titre)
            d = math.hypot(b0.Center.X - b1.Center.X, b0.Center.Y - b1.Center.Y) / K   # en plan : les hauteurs diffèrent
            if d > 2.0:    # un escalier ou une table occupe un coin de son rectangle
                fautes.append(u"%s : déplacé de %.2f m" % (titre, d))
            oid = next((i for i in ids if doc.Objects.FindId(i).Attributes.GetUserString("Curiosity position") == "plan"), ids[0])
    except Exception:
        fautes.append(titre + u" : " + traceback.format_exc())
    lignes.append(u"%s : %s" % (titre, "bon" if len(fautes) == n0 else "FAUTES"))


def main():
    global CALQUE, K
    avant, blocs = set(vivants()), set(d.Id for d in doc.InstanceDefinitions if d and not d.IsDeleted)
    calques = set(l.Id for l in doc.Layers if not l.IsDeleted)
    n = [0]
    try:
        import gdl_core as core
        import curiosity as C
        K = core.unit_factor(doc)
        CALQUE = doc.Layers.Add("Curiosity essai type", System.Drawing.Color.Orange)
        # objet étranger : le document n'est pas vide
        doc.Objects.AddSphere(rg.Sphere(rg.Point3d((X - 5) * K, 0, 0), K))

        def ligne(pts):
            n[0] += 8
            return doc.Objects.AddCurve(rg.PolylineCurve([rg.Point3d((X + x) * K, (n[0] + y) * K, z * K) for x, y, z in pts]))

        def point():
            n[0] += 8
            return (X * K, n[0] * K, 0)
        coude = [(0, 0, 0), (4, 0, 0), (4, 3, 0)]
        rect = lambda a, b: [(0, 0, 0), (a, 0, 0), (a, b, 0), (0, b, 0), (0, 0, 0)]
        debout = [(0, 0, 1), (1, 0, 1), (1, 0, 1.6), (0, 0, 1.6), (0, 0, 1)]

        c = ligne(debout)
        essai(u"cadre > cadre", c, lambda: C.poser("cadre:Baguette chêne", c),
              [(["type", u"CADRE:Doucine noyer", "ok"], "CADRE", {"profil": "doucine", "largeur": 1.0, "hauteur": 0.6})])
        c1 = ligne(coude)
        essai(u"garde-corps > garde-corps > moulure > banquette > cuisine > garde-corps", c1,
              lambda: C.poser("garde-corps:Panneaux", c1, hauteur=0.9),
              [(["type", "GARDE-CORPS:Barreaux", "ok"], "GARDE-CORPS", {"hauteur": 0.9}),
               (["type", "MOULURE:" + MOULURE, "ok"], "MOULURE", {"forme": MOULURE}),
               (["type", u"BANQUETTE:Art déco cannelée", "ok"], "BANQUETTE", {}),
               (["type", u"CUISINE:Complète"], "CUISINE_PIECE", {}),
               (["type", "GARDE-CORPS:Lisses", "ok"], "GARDE-CORPS", {})])
        p = point()
        essai(u"meuble > meuble > plante > meuble", None, lambda: C.poser("mobilier:" + MEUBLES[0].partition(":")[2], p),
              [(["type", MEUBLES[1], "ok"], MEUBLES[1], {}), (["type", "VEGETATION:olivier", "ok"], "VEGETATION", {"espece": "olivier"}),
               (["type", MEUBLES[0], "ok"], MEUBLES[0], {})])
        p2 = point()
        essai(u"escalier droit > quart tournant", None, lambda: C.poser("escalier:droit", p2, hauteur=2.9),
              [(["type", "MAIN:GDL_Escalier|quart", "ok"], "GDL_Escalier", {"forme": "quart", "hauteur": 2.9})])
        r = ligne(rect(6.0, 5.0))
        essai(u"rectangle : trémie > pieds > emprise > trémie", r, lambda: C.poser("escalier:tremie", r),
              [(["type", "PIEDS:fuseau", "ok"], "PIEDS", {}), (["type", "EMPRISE:tables", "ok"], "CURIOSITY-Emprise", {}),
               (["type", "MAIN:GDL_Escalier|tremie", "ok"], "GDL_Escalier", {"forme": "tremie"})])
        r = ligne(rect(1.8, 0.9))
        essai(u"pieds : ceinture dans l'axe des nouveaux pieds, puis sans cadre", r, lambda: C.poser("pieds:fuseau", r, pied_retrait=0.10),
              [(["type", "PIEDS:gaine", "ok"], "PIEDS", {"pied_modele": "gaine", "pied_cadre": "ceinture", "pied_retrait": 0.10}),
               (["type", "PIEDS:epingle", "ok"], "PIEDS", {"pied_modele": "epingle", "pied_cadre": "aucun"})])
        p3 = point()
        essai(u"escalier en pierre > quart tournant", None, lambda: C.poser("escalier:droit", p3, structure="pierre"),
              [(["type", "MAIN:GDL_Escalier|quart", "ok"], "GDL_Escalier", {"forme": "quart", "structure": "pierre"})])
        n[0] += 8
        dalle = rg.Box(rg.Plane(rg.Point3d(X * K, n[0] * K, 0), rg.Vector3d.ZAxis), rg.Interval(0, 6 * K), rg.Interval(0, 5 * K),
                       rg.Interval(0, 0.2 * K)).ToBrep()
        dessus = max(range(dalle.Faces.Count), key=lambda i: dalle.Faces[i].GetBoundingBox(True).Center.Z)
        s = doc.Objects.AddBrep(dalle)
        essai(u"dessus d'une dalle : tables > salons", s, lambda: C.poser("emprise:tables", s, face=dessus),
              [(["type", "EMPRISE:salons", "ok"], "CURIOSITY-Emprise", {"courbe_id": "%s|%d" % (s, dessus)})])
        r = ligne(rect(1.0, 0.9))
        o = list(C.poser("pieds:fuseau", r))[0]
        rs.UnselectAllObjects()
        rs.SelectObject(o)
        a0, f0 = set(vivants()), len(fautes)
        commande(["type", "EMPRISE:tables", "ok", "annuler"])
        dit = fautes[f0:]
        del fautes[f0:]
        lignes.append(u"emprise trop petite : pieds gardés %s ; %s" % (set(vivants()) == a0, dit))
        if set(vivants()) != a0 or len(dit) != 1:
            fautes.append(u"emprise trop petite : l'objet d'origine devait rester, avec un message")
        n[0] += 8
        s = doc.Objects.AddSurface(rg.PlaneSurface(rg.Plane(rg.Point3d(X * K, n[0] * K, 0), rg.Vector3d.XAxis, rg.Vector3d.ZAxis),
                                                   rg.Interval(0, 4 * K), rg.Interval(0, 3 * K)))
        essai(u"mur-rideau > boiseries", s, lambda: C.poser("mur-rideau:Mur-rideau", s),
              [(["type", "MUR-RIDEAU:Boiseries", "ok"], "MUR-RIDEAU", {}), (["type", "EMPRISE:cadres", "ok"], "CURIOSITY-Emprise", {})])
        # copie déplacée : le nouvel objet reste à la place de la copie
        g = [i for i, o in vivants().items() if o.Attributes.GetUserString("GDL_ID") == "GARDE-CORPS"]
        if g:
            essai(u"garde-corps copié 2 m plus loin > moulure", c1,
                  lambda: [doc.Objects.Transform(g[0], rg.Transform.Translation(2 * K, 1 * K, 0), False)],
                  [(["type", "MOULURE:" + MOULURE, "ok"], "MOULURE", {})])
        # suivre la courbe après le changement
        import gdl_lien
        c3 = ligne(coude)
        o3 = list(C.poser("moulure:" + MOULURE, c3))[0]
        rs.UnselectAllObjects()
        rs.SelectObject(o3)
        commande(["type", "GARDE-CORPS:Lisses", "ok"])
        doc.Objects.Transform(c3, rg.Transform.Scale(rg.Plane(rg.Point3d(X * K, n[0] * K, 0), rg.Vector3d.ZAxis), 1.5, 1.5, 1), True)
        res = gdl_lien.mettre_a_jour(doc, [c3])
        lignes.append(u"courbe agrandie après moulure > garde-corps : %s" % res)
        if res["regeneres"] != 1:
            fautes.append(u"l'objet ne suit plus sa courbe")
        # annuler ne change rien
        rs.UnselectAllObjects()
        g = [o for o, _l in gdl_lien.objets_lies(doc, [c3])][0].Id
        rs.SelectObject(g)
        a0 = set(vivants())
        commande(["type", u"BANQUETTE:Art déco cannelée", "annuler", "annuler"])
        lignes.append(u"nouvel outil annulé : rien changé %s" % (set(vivants()) == a0))
        if set(vivants()) != a0:
            fautes.append(u"annuler a changé le document")
    except Exception:
        fautes.append(traceback.format_exc())
    finally:
        rs.UnselectAllObjects()
        for i in [i for i in vivants() if i not in avant]:
            doc.Objects.Delete(i, True)
        for _t in range(4):    # blocs de blocs : du plus extérieur au plus intérieur
            for d in [d for d in doc.InstanceDefinitions if d and not d.IsDeleted and d.Id not in blocs and not d.InUse(0)]:
                doc.InstanceDefinitions.Delete(d.Index, True, True)
        for l in [l for l in doc.Layers if not l.IsDeleted and l.Id not in calques]:
            doc.Layers.Delete(l.Index, True)
        lignes.append(u"document rendu : %s, vues %d" % (set(vivants()) == avant, len(list(doc.Views))))
        doc.Views.Redraw()
        texte = u"\n".join(lignes + [u"", u"%d faute(s)" % len(fautes)] + fautes)
        with io.open(os.path.join(RACINE, "type.txt"), "w", encoding="utf-8") as f:
            f.write(texte)
        print(texte)


MOULURE = "corniche_doucine"
MEUBLES = ("MOBILIER:fauteuil_club", "MOBILIER2:chaise_coque")
if __name__ == "__main__":
    main()
