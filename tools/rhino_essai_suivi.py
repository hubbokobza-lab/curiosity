#! python 3
# -*- coding: utf-8 -*-
"""Moulures, tables et cadres suivent leur courbe : essai dans Rhino 9, dans un document NEUF laissé ouvert, étiqueté.

À lancer par _-ScriptEditor _Run. Les autres documents ne sont pas touchés. Le script pose les objets et rend la main ; la suite se joue au repos
de Rhino, un geste à la fois, avec les vrais événements : point tiré, courbe déplacée, Ctrl+Z et Ctrl+Maj+Z (doc.Undo et doc.Redo de CE document,
jamais la commande _Undo). Temps, états et images dans travail/revue/pieds-corniches/suivi*. Aucune question, aucune fenêtre."""
from __future__ import division, print_function, absolute_import
import os, sys, time, traceback
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc

_ICI = os.path.dirname(os.path.abspath(__file__))
_chemins, _doc = list(sys.path), sc.doc
if _ICI not in sys.path:
    sys.path.insert(0, _ICI)
sys.modules.pop("revue_commun", None)
import revue_commun as R
from revue_commun import SORTIE, dire

COULEUR = System.Drawing.Color.FromArgb(200, 40, 40)
AUTRES = ("cadre_plan", "mur_rideau", "fenetre", "tissu", "escalier", "curiosity")


def du_code(n):
    return R.module_du_code(n) or n.startswith(AUTRES)


_modules = dict((n, m) for n, m in sys.modules.items() if du_code(n))
for n in list(_modules):
    del sys.modules[n]
R.ouvrir("suivi.txt", None)


class Essai(object):
    def __init__(self):
        import gdl_menuiserie as V, gdl_suivi_courbe as S, gdl_moulure as M, gdl_pieds as P, gdl_cadre as K, gdl_lien, gdl_core as core
        self.V, self.S, self.M, self.P, self.K, self.L, self.core = V, S, M, P, K, gdl_lien, core
        self.avant_veille = sc.sticky.get(V.VEILLE)
        self.fautes, self.temps, self.etapes, self.attente = [], [], [], 0
        self.doc = d = Rhino.RhinoDoc.Create(None)
        d.ModelUnitSystem = Rhino.UnitSystem.Centimeters
        sc.doc = d
        self.objets, self.courbes = {}, {}
        vrai = V.suivre_courbes

        def mesure(doc, *a):
            t = time.time()
            r = vrai(doc, *a)
            if r is not None and r["regeneres"] + len(r["refus"]):
                self.temps.append(time.time() - t)
            return r
        V.suivre_courbes = mesure
        self.ecouteur = self.repos                       # inscrit avant la veille : il remet d'abord les modules de cette branche
        Rhino.RhinoApp.Idle += self.ecouteur
        V.veiller()
        self.titre()
        self.dy = -650.0                     # les témoins, que rien ne touche : l'état de départ
        self.poser()
        self.dy, self.objets, self.courbes = 0.0, {}, {}
        self.poser()
        self.moi = dict((n, m) for n, m in sys.modules.items() if du_code(n))

    # -- la scène
    def ecrire(self, texte, x, y, h):
        self.doc.Objects.AddText(texte, rg.Plane(rg.Point3d(x, y, 0), rg.Vector3d.ZAxis), h, "Arial", True, False)

    def titre(self):
        self.ecrire(u"Moulures, tables et cadres suivent leur courbe - %s" % time.strftime("%d/%m/%Y"), 0, 1250, 40)
        self.ecrire(u"A regarder : tirer un point d'une courbe rouge, puis un seul Ctrl+Z. Table du fond : copiee avec sa courbe.", 0, 1180, 24)
        self.ecrire(u"APRES : courbes tirees", 0, 480, 30)
        self.ecrire(u"AVANT : tel que pose", 0, -240, 30)

    def courbe(self, nom, c, texte):
        c.Translate(0, self.dy, 0)
        a = rdo.ObjectAttributes()
        a.ObjectColor, a.ColorSource = COULEUR, rdo.ObjectColorSource.ColorFromObject
        self.courbes[nom] = self.doc.Objects.AddCurve(c, a)
        b = c.GetBoundingBox(True)
        self.doc.Objects.AddText(texte, rg.Plane(rg.Point3d(b.Min.X, b.Min.Y - 55, 0), rg.Vector3d.ZAxis), 14, "Arial", False, False)
        return self.courbes[nom]

    def poser(self):
        M, P, K = self.M, self.P, self.K
        poly = lambda *p: rg.PolylineCurve([rg.Point3d(*q) for q in p])
        c = self.courbe("piece", poly((0, 0, 0), (420, 0, 0), (420, 320, 0), (0, 320, 0), (0, 0, 0)), "Plinthe et cimaise, meme courbe")
        t = time.time()
        self.objets["plinthe"] = ("piece", M.creer(M.spec(self.forme("plinthe")), c, {}, False))
        self.objets["cimaise"] = ("piece", M.creer(M.spec(self.forme("cimaise")), c, {"echelle": 1.5}, False))
        arc = rg.PolyCurve()
        arc.Append(rg.LineCurve(rg.Point3d(560, 0, 100), rg.Point3d(760, 0, 100)))
        arc.Append(rg.ArcCurve(rg.Arc(rg.Point3d(760, 0, 100), rg.Vector3d(1, 0, 0), rg.Point3d(900, 140, 100))))
        arc.Append(rg.LineCurve(rg.Point3d(900, 140, 100), rg.Point3d(900, 320, 100)))
        c = self.courbe("arc", arc, "Corniche sur droite et arc")
        self.objets["corniche"] = ("arc", M.creer(M.spec("corniche_doucine"), c, {"echelle": 2.0}, False))
        c = self.courbe("table", poly((1050, 60, 74), (1250, 60, 74), (1250, 160, 74), (1050, 160, 74), (1050, 60, 74)), "Table et chaises")
        self.objets["table"] = ("table", P.creer(P.spec("fuseau"), c, {"pied_hauteur": 0.74, "pied_plateau": "plateau", "pied_assise": "gdl:gen:Chaise bistrot"}, False))
        c = self.courbe("cadre", poly((1480, 0, 100), (1580, 0, 100), (1580, 0, 170), (1480, 0, 170), (1480, 0, 100)), "Cadre sur son rectangle")
        g = self.doc.Objects.FindId(c).Geometry
        plan, dims = K.rectangle(g, self.doc, rg.Vector3d.YAxis)
        self.objets["cadre"] = ("cadre", K.poser(self.doc, plan, dims[0] / 100, dims[1] / 100, {"baguette_largeur": 0.05, "motif": K.IMG.AUCUNE}, 0, c))
        dire(u"Pose des 5 objets : %.2f s (premiers chargements compris)" % (time.time() - t))
        for v in self.doc.Views:
            if v.ActiveViewport.IsPerspectiveProjection:
                self.vue = v
        self.cadrer()

    def forme(self, debut):
        return next(c for c, _l in self.M.formes() if c.startswith(debut))

    def cadrer(self):
        vp = self.vue.ActiveViewport
        vp.DisplayMode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
        cible = rg.Point3d(800, 60, 60)
        vp.SetCameraLocations(cible, cible + rg.Vector3d(-250, -1700, 1750))

    def image(self, nom):
        self.vue.Redraw()
        bmp = self.vue.CaptureToBitmap(System.Drawing.Size(1800, 900))
        bmp.Save(os.path.join(SORTIE, "suivi-%s.png" % nom))

    # -- contrôles
    def dit(self, ok, quoi):
        dire((u"  ok     " if ok else u"  FAUTE  ") + quoi)
        if not ok:
            self.fautes.append(quoi)

    def etat(self):
        out, st = [], rdo.ObjectEnumeratorSettings()
        for o in self.doc.Objects.GetObjectList(st):
            if o.ObjectType == rdo.ObjectType.InstanceReference:
                b = o.Geometry.GetBoundingBox(True)
                out.append(("objet", str(o.Id), o.InstanceDefinition.Name, tuple(round(o.InstanceXform[i, j], 4) for i in range(3) for j in range(4)),
                            o.Attributes.GetUserString(self.core.USER_PARAMS), o.Attributes.GetUserString(self.L.CLE_EMPREINTE), round(b.Diagonal.Length, 1)))
            elif o.ObjectType == rdo.ObjectType.Curve:
                out.append(("courbe", str(o.Id), self.L.empreinte(o.Geometry)))
        return sorted(out)

    def solides(self, quand):
        for nom, (_c, oid) in self.objets.items():
            o = self.doc.Objects.FindId(oid)
            if o is None:
                self.dit(False, u"%s : %s a perdu son identifiant" % (quand, nom))
                continue
            B = [q.Geometry for q in o.InstanceDefinition.GetObjects() if isinstance(q.Geometry, rg.Brep)]
            if nom == "table":
                m = [q.Geometry for q in o.InstanceDefinition.GetObjects() if isinstance(q.Geometry, rg.Mesh)]
                b = [q.GetBoundingBox(True) for q in m]
                self.dit(any(abs(q.Max.Z) < 1e-6 and q.Max.X - q.Min.X > 190 for q in b), u"%s : plateau dans le bloc, %s faces" % (quand, [q.Faces.Count for q in m]))
            if nom in ("plinthe", "cimaise", "corniche"):
                self.dit(B and all(b.IsSolid for b in B), u"%s : %s, %d volume(s) fermé(s)" % (quand, nom, len(B)))

    # -- les gestes
    def geste(self, titre, f, image=None, refus=False):
        s = {}

        def faire():
            del self.temps[:]
            s["avant"], s["fil"] = self.etat(), self.doc.BeginUndoRecord(titre)
            f()
            self.doc.EndUndoRecord(s["fil"])

        def lire():
            s["apres"] = self.etat()
            noms = [n for n, (c, _o) in self.objets.items() if self.L.etat(self.doc, self.doc.Objects.FindId(_o), str(self.courbes[c]))[0] != "ok"]
            self.dit(bool(noms) == refus, u"%s : refait en %s s%s" % (titre, " + ".join("%.2f" % t for t in self.temps) or "?", (u" ; pas à jour : " + ", ".join(noms)) if noms else ""))
            if refus:
                self.dit([q for q in s["avant"] if q[0] == "objet"] == [q for q in s["apres"] if q[0] == "objet"], titre + u" : l'objet reste tel quel")
            self.solides(titre)
            if image:
                self.image(image)

        def annuler(fois):
            def g():
                self.dit(self.touche(self.doc.Undo), titre + u" : Undo accepté")
            def h():
                self.dit(self.etat() == s["avant"], u"%s : un seul Ctrl+Z ramène tout (tour %d)" % (titre, fois))
                if image and fois == 1:
                    self.image(image + "-annule")
            def g2():
                self.touche(self.doc.Redo)
            def h2():
                self.dit(self.etat() == s["apres"], u"%s : un seul Ctrl+Maj+Z refait tout (tour %d)" % (titre, fois))
            return [g, h, g2, h2]
        self.etapes += [faire, lire] + annuler(1) + annuler(2)

    def touche(self, f):
        ok = f()
        n = self.doc.CurrentUndoRecordSerialNumber
        if n:
            self.doc.EndUndoRecord(n)
        return ok

    def tirer(self, nom, i, dx, dy, dz=0):
        def f():
            _ok, pl = self.doc.Objects.FindId(self.courbes[nom]).Geometry.TryGetPolyline()
            P = [rg.Point3d(p) for p in pl]
            P[i] = P[i] + rg.Vector3d(dx, dy, dz)
            self.doc.Objects.Replace(self.courbes[nom], rg.PolylineCurve(P))
        return f

    def bouger(self, ids, xf):
        def f():
            for i in ids():
                self.doc.Objects.Transform(i, xf, True)
        return f

    def programme(self):
        C, T = self.courbes, rg.Transform
        tous = lambda: list(C.values()) + [o for _c, o in self.objets.values()]
        self.etapes += [lambda: self.image("avant"), lambda: self.solides(u"pose")]
        self.geste(u"point de la pièce tiré", self.tirer("piece", 2, 90, 60))
        self.geste(u"point de la table tiré", self.tirer("table", 2, 70, 40))
        self.geste(u"corniche en arc étirée", self.bouger(lambda: [C["arc"]], T.Scale(rg.Plane(rg.Point3d(560, 0, 100), rg.Vector3d.ZAxis), 1.2, 1.15, 1)))
        self.geste(u"rectangle du cadre agrandi", self.bouger(lambda: [C["cadre"]], T.Scale(rg.Plane(rg.Point3d(1480, 0, 100), rg.Vector3d.XAxis, rg.Vector3d.ZAxis), 1.5, 1.3, 1)), "apres")
        self.geste(u"rectangle déformé (impossible)", self.tirer("cadre", 1, 40, 0, 30), None, True)
        self.etapes += [lambda: self.touche(self.doc.Undo)]
        self.geste(u"courbes et objets déplacés ensemble", self.bouger(tous, T.Translation(0, 40, 0)))
        self.geste(u"courbes et objets tournés ensemble", self.bouger(tous, T.Rotation(0.05, rg.Vector3d.ZAxis, rg.Point3d(800, 100, 0))))
        self.etapes += [self.copie, self.copie_lue, self.copie_tiree, self.copie_controle, self.finir]

    def copie(self):
        self.doc.BeginUndoRecord("copie")
        xf, self.cop = rg.Transform.Translation(0, 700, 0), []
        for i in (self.courbes["table"], self.objets["table"][1]):
            self.cop.append(self.doc.Objects.Transform(i, xf, False))
        self.doc.EndUndoRecord(self.doc.CurrentUndoRecordSerialNumber)

    def lien(self, oid):
        return (self.doc.Objects.FindId(oid).Attributes.GetUserString(self.L.CLE_COURBE) or "").lower()

    def copie_lue(self):
        self.dit(self.lien(self.cop[1]) == str(self.cop[0]).lower(), u"table copiée avec sa courbe : la copie suit la sienne, sans rien demander")

    def copie_tiree(self):
        self.temoin = [q for q in self.etat() if q[1] in (str(self.objets["table"][1]), str(self.courbes["table"]))]
        n = self.doc.BeginUndoRecord("copie tirée")
        _ok, pl = self.doc.Objects.FindId(self.cop[0]).Geometry.TryGetPolyline()
        P = [rg.Point3d(p) for p in pl]
        P[1], P[2] = P[1] + rg.Vector3d(120, 0, 0), P[2] + rg.Vector3d(120, 0, 0)
        self.doc.Objects.Replace(self.cop[0], rg.PolylineCurve(P))
        self.doc.EndUndoRecord(n)

    def copie_controle(self):
        o = self.doc.Objects.FindId(self.cop[1])
        self.dit(self.L.etat(self.doc, o, self.lien(o.Id))[0] == "ok", u"courbe de la copie tirée : la copie la suit")
        self.dit(self.temoin == [q for q in self.etat() if q[1] in (str(self.objets["table"][1]), str(self.courbes["table"]))], u"l'original n'a pas bougé")
        self.image("fin")

    # -- le déroulement
    def repos(self, _s, _e):
        try:
            sys.modules.update(getattr(self, "moi", {}))         # le plugin installé charge ses propres modules à la retouche d'une courbe
            if Rhino.Commands.Command.InCommand() or not self.etapes:
                return
            v = sc.sticky.get(self.V.VEILLE)
            if self.doc.RuntimeSerialNumber in getattr(v, "liens", {}):      # ce que gdl_lien_maj.py fait, lancé par le plugin
                avant, sc.doc, enr = sc.doc, self.doc, self.doc.UndoRecordingEnabled
                self.doc.UndoRecordingEnabled = False
                try:
                    self.V.suivre_courbes(self.doc, list(v.liens[self.doc.RuntimeSerialNumber][0]))
                finally:
                    self.doc.UndoRecordingEnabled, sc.doc = enr, avant
            self.attente += 1
            if self.attente < 4:            # quatre repos entre deux étapes : la veille et le plugin ont fini
                return
            self.attente = 0
            avant, sc.doc = sc.doc, self.doc
            try:
                self.etapes.pop(0)()
            finally:
                sc.doc = avant
        except Exception:
            dire(u"ERREUR\n%s" % traceback.format_exc())
            self.etapes = []
            self.finir()

    def finir(self):
        Rhino.RhinoApp.Idle -= self.ecouteur
        self.etapes = []
        sc.sticky[self.V.VEILLE].arreter()
        del sc.sticky[self.V.VEILLE]
        f = os.path.join(SORTIE, "Curiosity - essais courbes suivies, socle commun.3dm")
        dire(u"Enregistré : %s" % self.doc.SaveAs(f))
        for n in [n for n in sys.modules if du_code(n)]:
            del sys.modules[n]
        sys.modules.update(_modules)
        sys.path[:] = _chemins
        if self.avant_veille is not None and "gdl_menuiserie" in _modules:       # la veille qui tournait avant l'essai
            _modules["gdl_menuiserie"].veiller()
        dire(u"Bilan : %d faute(s)\nFIN" % len(self.fautes))


try:
    essai = Essai()
    sc.sticky["Curiosity essai suivi"] = essai           # gardé en vie jusqu'à la fin
    essai.programme()
except Exception:
    dire(u"ERREUR générale\n%s\nFIN" % traceback.format_exc())
finally:
    sc.doc = _doc
