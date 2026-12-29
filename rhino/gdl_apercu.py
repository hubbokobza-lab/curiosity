# -*- coding: utf-8 -*-
"""Aperçu plein des fenêtres d'options : l'objet en volume, dessiné par Rhino dans une vraie vue, en axonométrie.

La vue (Rhino.UI.Controls.ViewportControl) montre le document ; ici elle ne montre que l'objet réglé : ses gestionnaires
d'affichage écartent les objets du dessin et dessinent les maillages de l'aperçu, dans cette vue seulement. Rien n'est ajouté
au document. On tourne autour avec la souris, comme dans Rhino. Axonométrie : les verticales restent verticales, comme sur les
vignettes (même regard, gdl_catalogue.REGARD).
creer(cote) rend None si le contrôle manque : l'appelant garde alors l'aperçu filaire (gdl_core.PreviewView), de même
interface (set_geometry, lines, de_face, fermer). CURIOSITY_APERCU=filaire force le filaire.
Compatible Rhino 7 (IronPython 2.7), 8 et 9."""
from __future__ import division, print_function, absolute_import
import os
import scriptcontext as sc
import Rhino.Geometry as rg
import Rhino.Display as rd
import Rhino.DocObjects as rdo
import Eto.Drawing as ed
import Eto.Forms as ef
import System
from System.Collections.Generic import List
import System.Drawing as sd
import gdl_catalogue
from gdl_garde import protege

FOND = sd.Color.FromArgb(250, 250, 249)
TRAIT = sd.Color.FromArgb(120, 45, 40, 35)
_BLOCS = {}          # définition de bloc -> pièces, le temps de la session de script


# ----------------------------------------------------------------------------
# Géométrie : maillages et arêtes vives
# ----------------------------------------------------------------------------
ANGLE_VIF = 0.6     # radians (35 degrés) : au-delà, une arête n'est pas ombrée comme un arrondi


def aretes(m):
    """Arêtes vives ou libres d'un maillage."""
    m.FaceNormals.ComputeFaceNormals()
    te, fn, out = m.TopologyEdges, m.FaceNormals, []
    for i in range(te.Count):
        f = te.GetConnectedFaces(i)
        if len(f) != 2 or rg.Vector3d.Multiply(rg.Vector3d(fn[f[0]]), rg.Vector3d(fn[f[1]])) < 0.80:
            out.append(te.EdgeLine(i))
    return out


def _morceaux(c, n):
    if c.IsLinear():
        n = 1
    pts = [c.PointAt(c.Domain.ParameterAt(i / float(n))) for i in range(n + 1)]
    return [rg.Line(a, b) for a, b in zip(pts, pts[1:])]


def _pieces(geo, couleur):
    """[(maillage ou None, [lignes], couleur)] ; couleur None : celle de l'appelant."""
    if isinstance(geo, rg.InstanceReferenceGeometry):
        return _bloc(geo.ParentIdefId, geo.Xform, couleur)
    if isinstance(geo, rg.Extrusion):
        geo = geo.ToBrep()
    if isinstance(geo, rg.Brep):
        m = rg.Mesh()
        for x in rg.Mesh.CreateFromBrep(geo, rg.MeshingParameters.FastRenderMesh) or []:
            m.Append(x)
        m.Unweld(ANGLE_VIF, True)
        return [(m if m.Faces.Count else None, [l for e in geo.Edges for l in _morceaux(e, 12)], couleur)]
    if isinstance(geo, rg.Mesh):
        m = geo.DuplicateMesh()
        vives = aretes(m)
        m.Unweld(ANGLE_VIF, True)
        return [(m, vives, couleur)]
    if isinstance(geo, rg.Curve):
        return [(None, _morceaux(geo, 16), couleur)]
    return []


def _bloc(def_id, xf, couleur):
    cle = str(def_id)
    if cle not in _BLOCS:
        d, out = sc.doc.InstanceDefinitions.FindId(def_id), []
        for o in (d.GetObjects() if d is not None else []):
            a = o.Attributes
            propre = a.ColorSource == rdo.ObjectColorSource.ColorFromObject
            c = (a.ObjectColor.R, a.ObjectColor.G, a.ObjectColor.B) if propre else None
            if isinstance(o, rdo.InstanceObject):
                out.extend(_bloc(o.InstanceDefinition.Id, o.InstanceXform, c))
            else:
                out.extend(_pieces(o.Geometry, c))
        _BLOCS[cle] = out
    out = []
    for m, lignes, c in _BLOCS[cle]:
        if m is not None:
            m = m.DuplicateMesh()
            m.Transform(xf)
        q = []
        for l in lignes:
            l = rg.Line(l.From, l.To)
            l.Transform(xf)
            q.append(l)
        out.append((m, q, c or couleur))
    return out


# ----------------------------------------------------------------------------
# Vue
# ----------------------------------------------------------------------------
class ApercuPlein(ef.Panel):
    # IronPython : un contrôle Eto dérivé ne prend pas d'argument au constructeur -> configurer()
    def configurer(self, cote):
        from Rhino.UI.Controls import ViewportControl
        self.lines, self.pieces, self.traits = [], [], List[rg.Line]()
        self.boite, self.regard, self.prete, self.branchee = rg.BoundingBox.Empty, gdl_catalogue.REGARD, False, False
        self.taille, self.attente = None, False
        self.vue = ViewportControl()
        self.vue.Size = ed.Size(cote, cote)
        self.Size = ed.Size(cote, cote)
        self.Content = self.vue
        # mêmes objets pour brancher et débrancher
        self.evenements = [(n, protege(f, muet=True)) for n, f in (
            ("PreDrawObjects", self._fond), ("ObjectCulling", self._ecarter),
            ("CalculateBoundingBox", self._etendue), ("PostDrawObjects", self._dessiner))]
        self.LoadComplete += protege(self._montree, muet=True)
        self.UnLoad += protege(lambda s, e: self.fermer(), muet=True)
        return self

    def _brancher(self):
        if not self.branchee:
            self.branchee = True
            for n, f in self.evenements:
                _ajouter(n, f)

    def fermer(self):
        """Débranche l'affichage : à faire quand la fenêtre se ferme (l'UnLoad du contrôle le fait aussi)."""
        if self.branchee:
            self.branchee = False
            for n, f in self.evenements:
                _retirer(n, f)

    def _montree(self, sender, e):
        vp = self.vue.Viewport
        vp.DisplayMode = rd.DisplayModeDescription.GetDisplayMode(rd.DisplayModeDescription.ShadedId)
        vp.ConstructionGridVisible = vp.ConstructionAxesVisible = vp.WorldAxesVisible = False
        vp.ChangeToParallelProjection(True)
        self.prete = True
        self._brancher()
        self._orienter()

    def _orienter(self):
        """Regard de départ ; ensuite l'utilisateur tourne comme il veut."""
        if not self.prete or not self.boite.IsValid:
            return
        vp = self.vue.Viewport
        r = rg.Vector3d(*self.regard)
        r.Unitize()
        c = self.boite.Center
        vp.SetCameraLocations(c, c - r * (self.boite.Diagonal.Length * 3.0 + 1.0))
        vp.CameraUp = rg.Vector3d.ZAxis
        self._cadrer()

    def _cadrer(self):
        b = rg.BoundingBox(self.boite.Min, self.boite.Max)
        d = b.Diagonal.Length * 0.04
        b.Inflate(d, d, d)
        self.taille = self._taille()
        self.vue.Viewport.ZoomBoundingBox(b)
        self.vue.Refresh()

    def _taille(self):
        s = self.vue.Viewport.Size
        return (s.Width, s.Height)

    def _recadrer(self):
        self.attente = False
        if self.branchee and self.boite.IsValid:
            self._cadrer()

    # -- interface commune avec PreviewView
    def set_geometry(self, items):
        pieces, traits, lignes, boite = {}, List[rg.Line](), [], rg.BoundingBox.Empty
        for geo, rgb, genre in items:
            if geo is None or genre == "guide":
                continue
            for m, ls, c in _pieces(geo, tuple(int(x) for x in rgb[:3])):
                if m is not None:
                    pieces.setdefault(c, rg.Mesh()).Append(m)
                    boite.Union(m.GetBoundingBox(True))
                for l in ls:
                    traits.Add(l)
                    lignes.append(l)
                    boite.Union(l.From)
                    boite.Union(l.To)
        premiere = not self.boite.IsValid
        self.pieces = [(m, rd.DisplayMaterial(sd.Color.FromArgb(*c))) for c, m in pieces.items()]
        self.traits, self.lines, self.boite = traits, lignes, boite
        if self.prete and boite.IsValid:
            if premiere:
                self._orienter()
            else:
                self._cadrer()          # le regard choisi à la souris est gardé
        elif self.prete:
            self.vue.Refresh()

    def de_face(self):
        self.regard = (0.0, 1.0, 0.0)
        self._orienter()

    # -- dessin, dans cette vue seulement
    def _mien(self, e):
        return e.Viewport.Id == self.vue.Viewport.Id

    def _fond(self, sender, e):
        if self._mien(e):
            e.Display.ClearFrameBuffer(FOND)     # le mode Ombré peint le fond des réglages de Rhino
            if self._taille() != self.taille and not self.attente:
                # vue cadrée dans un onglet encore caché, sans sa vraie taille ; la caméra ne se change pas pendant le dessin
                self.attente = True
                ef.Application.Instance.AsyncInvoke(protege(self._recadrer, muet=True))

    def _ecarter(self, sender, e):
        if self._mien(e):
            e.CullObject = True

    def _etendue(self, sender, e):
        if self._mien(e) and self.boite.IsValid:
            e.IncludeBoundingBox(self.boite)

    def _dessiner(self, sender, e):
        if self._mien(e):
            for m, mat in self.pieces:
                e.Display.DrawMeshShaded(m, mat)
            if self.traits.Count:
                e.Display.DrawLines(self.traits, TRAIT, 1)


def _ajouter(n, f):
    P = rd.DisplayPipeline
    if n == "PreDrawObjects":
        P.PreDrawObjects += f
    elif n == "ObjectCulling":
        P.ObjectCulling += f
    elif n == "CalculateBoundingBox":
        P.CalculateBoundingBox += f
    else:
        P.PostDrawObjects += f


def _retirer(n, f):
    P = rd.DisplayPipeline
    if n == "PreDrawObjects":
        P.PreDrawObjects -= f
    elif n == "ObjectCulling":
        P.ObjectCulling -= f
    elif n == "CalculateBoundingBox":
        P.CalculateBoundingBox -= f
    else:
        P.PostDrawObjects -= f


def creer(cote=340):
    """Aperçu plein, ou None si cette version de Rhino n'a pas le contrôle de vue."""
    if os.environ.get("CURIOSITY_APERCU") == "filaire":
        return None
    try:
        return ApercuPlein().configurer(cote)
    except Exception as ex:
        print("aperçu plein indisponible, aperçu filaire à la place : %s" % ex)
        return None
