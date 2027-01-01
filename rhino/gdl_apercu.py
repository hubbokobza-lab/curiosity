# -*- coding: utf-8 -*-
"""Aperçu plein des fenêtres d'options : l'objet en volume, dessiné par Rhino dans une vraie vue, en axonométrie.

La vue (Rhino.UI.Controls.ViewportControl) montre le document ; ici elle ne montre que l'objet réglé : ses gestionnaires
d'affichage écartent les objets du dessin et dessinent les maillages de l'aperçu, dans cette vue seulement. Rien n'est ajouté
au document. On tourne autour avec la souris, comme dans Rhino. Axonométrie : les verticales restent verticales, comme sur les
vignettes (même regard, gdl_catalogue.REGARD).
creer(cote) rend None si le contrôle manque : l'appelant garde alors l'aperçu filaire (gdl_core.PreviewView), de même
interface (set_geometry, souligner, lines, de_face, fermer). CURIOSITY_APERCU=filaire force le filaire.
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
import gdl_teintes
from gdl_garde import protege

FOND = sd.Color.FromArgb(250, 250, 249)
TRAIT = sd.Color.FromArgb(120, 45, 40, 35)
REGLEE, TRAIT_REGLE = sd.Color.FromArgb(120, 170, 235), sd.Color.FromArgb(40, 110, 200)      # pièce dont on règle une cote
_BLOCS = {}          # définition de bloc -> pièces, le temps de la session de script


# ----------------------------------------------------------------------------
# Géométrie : maillages et arêtes vives
# ----------------------------------------------------------------------------
ANGLE_VIF = 0.6     # radians (35 degrés) : au-delà, une arête n'est pas ombrée comme un arrondi
TRAIT_MINI = 1.0 / 700      # trait plus court que cette part de la diagonale de l'objet : moins d'un demi-pixel, pas tracé


def _maillage(b):
    """Maillage d'aperçu d'un brep ; une face plane n'y est pas recoupée."""
    p = rg.MeshingParameters.FastRenderMesh
    p.SimplePlanes = True
    m = rg.Mesh()
    for x in rg.Mesh.CreateFromBrep(b, p) or []:
        m.Append(x)
    m.Unweld(ANGLE_VIF, True)
    return m if m.Faces.Count else None


def _aretes_brep(b):
    """Arêtes d'un brep, sans celles qui séparent deux faces presque dans le prolongement l'une de l'autre (facettes d'un
    rond, couture d'un cylindre) : elles sont ombrées comme un arrondi."""
    return [l for e in b.Edges if not e.IsSmoothManifoldEdge(ANGLE_VIF) for l in _morceaux(e, 12)]


def _ranger(lignes):
    """Traits du plus long au plus court : ceux qui ne se verraient pas sont écartés d'un coup (_visibles)."""
    return sorted(((l.Length, l) for l in lignes), key=lambda x: -x[0])


def _agrandissement(xf):
    return max(rg.Vector3d(xf[0, i], xf[1, i], xf[2, i]).Length for i in range(3))


def _visibles(rangees, xf, mini):
    """Traits placés par xf (None : déjà en place), sauf ceux de moins de mini une fois placés."""
    out, k = [], 1.0 if xf is None else _agrandissement(xf)
    for L, l in rangees:
        if L * k < mini:
            break
        if xf is not None:
            l = rg.Line(l.From, l.To)
            l.Transform(xf)
        out.append(l)
    return out


def aretes_vives(m, seuil):
    """[(indice, vive)] des arêtes d'un maillage ; vive : libre, ou entre deux faces dont les normales font un cosinus sous
    seuil. Chaque normale est lue une fois : les demander à Rhino arête par arête faisait l'essentiel de l'aperçu."""
    m.FaceNormals.ComputeFaceNormals()
    te, n, out = m.TopologyEdges, [(v.X, v.Y, v.Z) for v in m.FaceNormals], []
    faces = te.GetConnectedFaces
    for i in range(te.Count):
        f = faces(i)
        if len(f) != 2:
            out.append((i, True))
            continue
        a, b = n[f[0]], n[f[1]]
        out.append((i, a[0] * b[0] + a[1] * b[1] + a[2] * b[2] < seuil))
    return out


def aretes(m):
    """Arêtes vives ou libres d'un maillage."""
    te = m.TopologyEdges
    return [te.EdgeLine(i) for i, vive in aretes_vives(m, 0.80) if vive]


def _sommets(c, n):
    """Points d'une courbe pour l'aperçu : les sommets d'une polyligne (découpée en parts égales, elle perdait ses angles),
    les deux bouts d'une droite, sinon n parts égales."""
    ok, ligne = c.TryGetPolyline()
    if ok:
        return list(ligne)
    if c.IsLinear():
        n = 1
    return [c.PointAt(c.Domain.ParameterAt(i / float(n))) for i in range(n + 1)]


def _morceaux(c, n):
    pts = _sommets(c, n)
    return [rg.Line(a, b) for a, b in zip(pts, pts[1:])]


def _pieces(geo, couleur):
    """[(maillage ou None, [lignes], couleur)] ; couleur None : celle de l'appelant."""
    return [(m, _visibles(r, xf, 0.0), c) for m, r, xf, c in _posees(geo, couleur)]


def _posees(geo, couleur):
    """[(maillage en place ou None, traits rangés, placement des traits ou None, couleur)]"""
    if isinstance(geo, rg.InstanceReferenceGeometry):
        return _bloc(geo.ParentIdefId, geo.Xform, couleur)
    return [(_imagee(m, c), _ranger(ls), None, c) for m, ls, c in _seule(geo, couleur)]


def _imagee(m, couleur, k=1.0):
    """L'image choisie par l'utilisateur, posée comme elle le sera sur l'objet. k : unités de la pièce par mètre."""
    if m is None or couleur is None or gdl_teintes.image_de(couleur) is None:
        return m
    import gdl_matieres
    return m if m.TextureCoordinates.Count == m.Vertices.Count else gdl_matieres.projeter(m, couleur, k)


def _image(couleur):
    q = gdl_teintes.image_de(couleur)
    return q["chemin"] if q else None


def _seule(geo, couleur):
    if isinstance(geo, rg.Extrusion):
        geo = geo.ToBrep()
    if isinstance(geo, rg.Brep):
        return [(_maillage(geo), _aretes_brep(geo), couleur)]
    if isinstance(geo, rg.Mesh):
        m = geo.DuplicateMesh()
        if geo.GetUserString("Curiosity lisse"):      # brins, franges : ni arêtes ni facettes
            return [(m, [], couleur)]
        vives = aretes(m)
        m.Unweld(ANGLE_VIF, True)
        return [(m, vives, couleur)]
    if isinstance(geo, rg.Curve):
        return [(None, _morceaux(geo, 16), couleur)]
    return []


def _bloc(def_id, xf, couleur):
    """Un bloc est maillé une fois ; ses pièces d'une même couleur sont réunies, et chaque occurrence les recopie."""
    cle = str(def_id)
    if cle not in _BLOCS:
        import gdl_core as core
        d, out = sc.doc.InstanceDefinitions.FindId(def_id), []
        for o in (d.GetObjects() if d is not None else []):
            a = o.Attributes
            propre = a.ColorSource == rdo.ObjectColorSource.ColorFromObject
            c = (a.ObjectColor.R, a.ObjectColor.G, a.ObjectColor.B) if propre else None
            if isinstance(o, rdo.InstanceObject):
                out.extend(_bloc(o.InstanceDefinition.Id, o.InstanceXform, c))
            else:
                k = core.unit_factor(sc.doc)
                out.extend((_imagee(m, c, k), _ranger(ls), None, c) for m, ls, c in _seule(o.Geometry, c))
        _BLOCS[cle] = _reunir(out)
    out = []
    for m, rangees, c in _BLOCS[cle]:
        if m is not None:
            m = m.DuplicateMesh()
            m.Transform(xf)
        out.append((m, rangees, xf, c or couleur))
    return out


def _reunir(posees):
    par_couleur = {}
    for m, rangees, xf, c in posees:
        ms, ls = par_couleur.setdefault(c, ([], []))
        if m is not None:
            ms.append(m)
        ls.extend(_visibles(rangees, xf, 0.0))
    return [(_mis_bout_a_bout(ms), _ranger(ls), c) for c, (ms, ls) in par_couleur.items()]


def _mis_bout_a_bout(maillages):
    if not maillages:
        return None
    liste, m = List[rg.Mesh](), rg.Mesh()
    for x in maillages:
        liste.Add(x)
    m.Append(liste)       # en une fois : bien plus rapide que l'un après l'autre
    return m


def _matiere(rgb, image=None):
    m = rd.DisplayMaterial(sd.Color.FromArgb(*rgb))
    if image and os.path.exists(image):
        m.SetBitmapTexture(image, True)
    return m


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
        self.traits_de, self.reglees, self.bleu = {}, frozenset(), None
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
        pieces, posees, traits, lignes, boite = {}, [], List[rg.Line](), [], rg.BoundingBox.Empty
        traits_de = {}                # le troisième terme d'un élément est le nom de sa pièce : « poteau », « marches »…
        images = {}                   # nom de pièce -> image plaquée dessus (tapis)
        for geo, rgb, genre in items:
            lu = getattr(geo, "GetUserString", None)
            if lu and lu("Curiosity image"):
                images[genre] = lu("Curiosity image")
            if geo is not None and genre != "guide":
                posees.extend(p + (genre,) for p in _posees(geo, tuple(int(x) for x in rgb[:3])))
        for m, _r, _xf, c, genre in posees:
            if m is not None:
                pieces.setdefault((genre, c), []).append(m)
                boite.Union(m.GetBoundingBox(True))
        mini = boite.Diagonal.Length * TRAIT_MINI if boite.IsValid else 0.0
        for m, rangees, xf, _c, genre in posees:
            siens = traits_de.setdefault(genre, List[rg.Line]())
            for l in _visibles(rangees, xf, mini):
                traits.Add(l)
                siens.Add(l)
                lignes.append(l)
                if m is None:
                    boite.Union(l.From)
                    boite.Union(l.To)
        pieces = dict((c, _mis_bout_a_bout(ms)) for c, ms in pieces.items())
        premiere = not self.boite.IsValid
        self.pieces = [(m, _matiere(cle[1], images.get(cle[0]) or _image(cle[1])), cle[0]) for cle, m in pieces.items() if m is not None]
        self.traits, self.traits_de, self.lines, self.boite = traits, traits_de, lignes, boite
        if self.prete and boite.IsValid:
            if premiere:
                self._orienter()
            else:
                self._cadrer()          # le regard choisi à la souris est gardé
        elif self.prete:
            self.vue.Refresh()

    def souligner(self, noms):
        """Pièces dont on règle une cote, en bleu ; rien si c'est tout l'objet, ou aucune pièce."""
        noms = frozenset(noms)
        if noms != self.reglees:
            self.reglees = noms
            if self.prete:
                self.vue.Refresh()

    def _bleues(self):
        vues = self.reglees.intersection(self.traits_de)
        return vues if len(vues) < len(self.traits_de) else frozenset()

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
            bleues = self._bleues()
            if bleues and self.bleu is None:
                self.bleu = rd.DisplayMaterial(REGLEE)
            for m, mat, genre in self.pieces:
                e.Display.DrawMeshShaded(m, self.bleu if genre in bleues else mat)
            if self.traits.Count:
                e.Display.DrawLines(self.traits, TRAIT, 1)
            for genre in bleues:
                if self.traits_de[genre].Count:
                    e.Display.DrawLines(self.traits_de[genre], TRAIT_REGLE, 2)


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
