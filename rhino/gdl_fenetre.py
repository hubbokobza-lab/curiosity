# -*- coding: utf-8 -*-
"""Composants Eto communs des fenêtres d'options des générateurs (garde-corps, mur-rideau,
dispositions, cuisine) : mêmes contrôles partout, pour qu'on s'y retrouve.

Chaque composant s'utilise comme un paramètre de la fenêtre d'options de gdl_core (P de genre
« widget ») : la fabrique est appelée avec (dialogue, p, valeur) et rend un contrôle qui expose
    valeur()            -> valeur du paramètre (None : composant d'affichage seul)
    definir(v)          impose une valeur
    actualiser(vals)    appelé à chaque changement dans la fenêtre (valeurs courantes)
    signaler            rappel posé par la fenêtre : à appeler quand l'utilisateur change la valeur

Fabriques :
    choix_bloc(nom, libelle, composants, vignette=None, aucun=None, defaut="")
        bloc d'un rôle : vignette, nom de la source, bouton « Choisir un bloc… » (objet Curiosity,
        composant proposé, bloc du modèle, géométrie sélectionnée, aucun)
    graphe_loi(nom, libelle, lois_de)
        petit graphe de la loi de variation (lois_de(vals) -> liste de lois de gdl_repartition)
    parametre_loi(nom, libelle, role_de, defaut="rotation")
        liste des paramètres qui peuvent varier : transformations, puis paramètres numériques du
        composant GDL du rôle (noms français d'Archicad)
"""
from __future__ import division, print_function, absolute_import
import gdl_garde
import math
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_core as core
import gdl_repartition as R

GRIS = ed.Color.FromArgb(246, 246, 244)
TRAIT = ed.Color.FromArgb(90, 90, 90)
ACCENT = ed.Color.FromArgb(40, 110, 200)


def _p(nom, libelle, fabrique, defaut, pleine_ligne=False):
    p = core.P(nom, libelle, "widget", defaut, options=fabrique)
    p.pleine_ligne = pleine_ligne
    return p


_sans_plantage = gdl_garde.protege   # nom historique


def _lacher_saisie(controle):
    """Mac : un menu ouvert pendant qu'un champ texte de la fenêtre a le curseur reçoit de macOS
    les entrées de ce champ (« Remplissage automatique », Services). On retire le curseur avant."""
    try:
        fen = controle.ParentWindow
        if fen is not None and hasattr(fen.ControlObject, "MakeFirstResponder"):
            fen.ControlObject.MakeFirstResponder(None)
    except Exception:
        pass


def _libelle_source(source, composants):
    t, nom = R.nature(source)
    if (source or "").startswith(R.SELECTION):
        return "Géométrie à désigner dans le modèle (après OK)"
    if t is None:
        return "Aucun"
    if t == "bloc":
        return "Bloc : " + nom
    for n, lab in composants:
        if n == nom:
            return lab
    if nom.startswith("gen:"):
        return nom[4:]
    return "Objet : " + (nom[:-3] if nom.endswith(" 27") else nom)


# ----------------------------------------------------------------------------
# Bloc d'un rôle
# ----------------------------------------------------------------------------
_VIGNETTES = {}


class ChoixBloc(ef.Panel):
    # IronPython : un contrôle Eto dérivé ne prend pas d'argument au constructeur -> configurer()
    def configurer(self, source, composants, vignette, aucun, role, catalogue=()):
        self.catalogue = catalogue
        self.source, self.composants, self.vignette = source or "", composants, vignette
        self.aucun, self.role = aucun, role
        self.signaler = None
        # Filaire, et non gdl_apercu : dans un onglet jamais ouvert, la vue Rhino d'un aperçu en volume n'est pas
        # rendue à la fermeture, et la fermer par script (ParentView.Close) fait planter Rhino.
        self.vue = core.PreviewView()
        self.vue.Size = ed.Size(84, 84)
        self.nom = ef.Label()
        self.nom.VerticalAlignment = ef.VerticalAlignment.Center
        self.nom.Width = 190
        self.nom.Wrap = ef.WrapMode.Word
        btn = ef.Button()
        btn.Text = "Choisir un bloc…"
        btn.Click += _sans_plantage(self._menu)
        col = ef.DynamicLayout()
        col.Spacing = ed.Size(4, 4)
        col.AddRow(self.nom)
        col.AddRow(btn)
        col.Add(None)
        lay = ef.DynamicLayout()
        lay.Spacing = ed.Size(8, 4)
        lay.AddRow(self.vue, col)
        self.Content = lay
        self._montrer()
        return self

    # -- interface du widget
    def valeur(self):
        return self.source

    def definir(self, v):
        if (v or "") != self.source:
            self.source = v or ""
            self._montrer()

    def actualiser(self, vals):
        pass

    # -- affichage
    def _montrer(self):
        self.nom.Text = _libelle_source(self.source, self.composants)
        try:
            self.vue.set_geometry(self._geometrie())
        except Exception as ex:
            print("vignette : %s" % ex)
            self.vue.set_geometry([])

    def _geometrie(self):
        t, nom = R.nature(self.source)
        if t == "bloc":
            d = sc.doc.InstanceDefinitions.Find(nom)
            if d is None:
                return []
            return [(rg.InstanceReferenceGeometry(d.Id, rg.Transform.Identity), (150, 150, 150), "bloc")]
        if t == "gdl" and self.vignette is not None:
            if self.source not in _VIGNETTES:
                _VIGNETTES[self.source] = self.vignette(nom) or []
            return _VIGNETTES[self.source]
        return []

    # -- choix
    def _choisir(self, source):
        self.source = source
        self._montrer()
        if self.signaler is not None:
            self.signaler(None, None)

    def _entrees(self):
        """[(groupe, libellé, action)] du menu « Choisir un bloc… » ; groupe None : entrée de premier niveau."""
        # les éléments proposés au premier niveau (le choix le plus courant : un clic), l'élément en
        # place coché ; puis les autres sources, dans l'ordre où on les cherche
        coche = lambda s, lab: ("✓ " + lab) if s == self.source else lab
        e = []
        for n, lab in self.composants or []:
            e.append((None, coche(R.GDL + n, lab), (lambda s: lambda: self._choisir(s))(R.GDL + n)))
        if self.catalogue:
            e.append((None, "Tout le mobilier de ce genre, en vignettes…", self._meuble))
        import gdl_lib
        if gdl_lib.ARCHICAD_VISIBLE:
            e.append((None, "Autre objet de la bibliothèque…", self._objet))
        for n in R._blocs_du_modele(sc.doc):
            e.append(("Bloc de ce fichier Rhino", coche(R.BLOC + n, n), (lambda s: lambda: self._choisir(s))(R.BLOC + n)))
        e.append((None, coche(R.SELECTION + self.role, "Géométrie à désigner dans le modèle (après OK)…"),
                  lambda: self._choisir(R.SELECTION + self.role)))
        if self.aucun:
            e.append((None, coche("", self.aucun), lambda: self._choisir("")))
        return e

    def _menu(self, sender, e):
        entrees = self._entrees()
        m = ef.ContextMenu()
        sous = {}
        for i, (groupe, lab, action) in enumerate(entrees):
            it = ef.ButtonMenuItem()
            it.Text = lab
            it.Click += _sans_plantage((lambda a: lambda s, ev: a())(action))
            if groupe is None:
                if self.aucun and i == len(entrees) - 1:  # « Aucun » à part, en dernier
                    m.Items.Add(ef.SeparatorMenuItem())
                m.Items.Add(it)
                continue
            if groupe not in sous:
                sous[groupe] = ef.ButtonMenuItem()
                sous[groupe].Text = groupe
                m.Items.Add(sous[groupe])
            sous[groupe].Items.Add(it)
        _lacher_saisie(self)
        try:
            m.Show(sender)
        except Exception as ex:
            # Mac : Eto échoue (NullReferenceException) quand le clic n'est pas un vrai clic de souris
            # (bouton actionné au clavier ou par l'accessibilité) -> même choix dans une liste.
            print("Choisir un bloc : menu indisponible (%s), liste à la place." % (str(ex).splitlines() or [""])[0])
            self._liste(entrees)

    def _liste(self, entrees):
        import rhinoscriptsyntax as rs
        libelles = [(g + " : " + lab) if g else lab for g, lab, a in entrees]
        choix = rs.ListBox(libelles, "Élément à poser", "Choisir un bloc")
        if choix in libelles:
            entrees[libelles.index(choix)][2]()

    def _meuble(self):
        """Le sélecteur, réduit aux catégories de ce rôle : l'élément est la pièce choisie, à sa taille."""
        import gdl_catalogue, gdl_lib, gdl_picker
        entrees = pieces_du_catalogue(self.catalogue)
        nom = self.source[len(MEUBLE):] if self.source.startswith(MEUBLE) else None
        choix = gdl_picker.pick(entrees, gdl_lib.vignette, u"Prendre", None, next((e["choix"] for e in entrees if e["piece"] == nom), None), u"Choisir une pièce")
        if choix:
            self._choisir(MEUBLE + next(e["piece"] for e in entrees if e["choix"] == choix))

    def _objet(self):
        import gdl_catalogue, gdl_lib, gdl_picker
        choix = gdl_picker.pick(gdl_catalogue.entrees(gdl_lib.familles()), gdl_lib.vignette, "Choisir")
        if choix and not choix.startswith(gdl_lib.MAILLAGE):
            self._choisir(R.GDL + choix)


MEUBLE = R.GDL + "gen:"          # source d'une pièce de mobilier


def pieces_du_catalogue(categories):
    """Entrées du sélecteur pour les pièces de mobilier de ces catégories ; "piece" : leur nom dans une source."""
    import gdl_catalogue as cat
    import gdl_mobilier as M
    import gdl_mobilier_pieces as MP
    pieces = dict((m.PREFIX + c, p) for m in (M, MP) for c, p in m.PIECES.items())
    out = [dict(e, piece=pieces[e["choix"]]["nom"]) for e in cat.entrees(MP.familles(), pieces) if e["categorie"] in categories]
    return out


def choix_bloc(nom, libelle, composants, vignette=None, aucun=None, defaut="", catalogue=()):
    """Paramètre « bloc d'un rôle ». composants : [(nom GDL, libellé)] proposés en premier ;
    vignette(nom GDL) -> [(géométrie en mètres, couleur, kind)] pour l'aperçu ; catalogue : catégories du sélecteur où
    prendre n'importe quelle pièce de mobilier, en vignettes."""
    p = _p(nom, libelle, lambda dlg, p, v: ChoixBloc().configurer(v, composants, vignette, aucun, nom, catalogue), defaut)
    p.valeurs = ([("", aucun)] if aucun else []) + [(R.GDL + n, lab) for n, lab in composants]   # lu par curiosity.py
    return p


# ----------------------------------------------------------------------------
# Graphe d'une loi
# ----------------------------------------------------------------------------
class GrapheLoi(ef.Drawable):
    def configurer(self, lois_de):
        self.lois_de = lois_de
        self.loi = None
        self.signaler = None
        self.Size = ed.Size(300, 120)
        self.Paint += gdl_garde.protege(self._paint, muet=True)
        return self

    def valeur(self):
        return None

    def definir(self, v):
        pass

    def actualiser(self, vals):
        lois = self.lois_de(vals) or []
        self.loi = lois[0] if lois else None
        self.Invalidate()

    def _paint(self, sender, e):
        g = e.Graphics
        w, h = self.Width, self.Height
        g.FillRectangle(GRIS, 0, 0, w, h)
        police = ed.Fonts.Sans(8)
        if self.loi is None:
            g.DrawText(police, TRAIT, 8, h / 2 - 6, "Aucune variation")
            return
        l = self.loi
        mg, bas = 34, 18
        x0, x1, y0, y1 = mg, w - 8, h - bas, 8
        n = 60
        if l.get("type") == "aleatoire":
            n = 24
        vals = [R.evaluer(l, k / float(n), 0.0, k, 0) for k in range(n + 1)]
        a, b = float(l.get("a") or 0.0), float(l.get("b") if l.get("b") is not None else 1.0)
        lo, hi = min(vals + [a, b]), max(vals + [a, b])
        if hi - lo < 1e-12:
            hi = lo + 1.0
        X = lambda u: x0 + (x1 - x0) * u
        Y = lambda v: y0 + (y1 - y0) * (v - lo) / (hi - lo)
        g.AntiAlias = True
        axe = ed.Pen(ed.Color.FromArgb(180, 180, 180), 1.0)
        g.DrawLine(axe, x0, y0, x1, y0)
        g.DrawLine(axe, x0, y0, x0, y1)
        pen = ed.Pen(ACCENT, 1.6)
        pts = [(X(k / float(n)), Y(v)) for k, v in enumerate(vals)]
        if l.get("type") == "aleatoire":
            for (px, py) in pts:
                g.FillEllipse(ACCENT, px - 2, py - 2, 4, 4)
        else:
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                g.DrawLine(pen, ax, ay, bx, by)
        fmt = lambda v: ("%.3f" % v).rstrip("0").rstrip(".")
        g.DrawText(police, TRAIT, 2, y1 - 2, fmt(hi))
        g.DrawText(police, TRAIT, 2, y0 - 10, fmt(lo))
        g.DrawText(police, TRAIT, x0, y0 + 3, "début")
        g.DrawText(police, TRAIT, x1 - 22, y0 + 3, "fin")
        # ce qui varie, en clair (sans quoi le graphe ne dit pas de quoi il parle)
        nom = l.get("param") or ""
        nom = dict(R.TRANSFORMATIONS).get(nom, nom)
        g.DrawText(police, TRAIT, x0 + 6, 0, nom)


def graphe_loi(nom, libelle, lois_de):
    return _p(nom, libelle, lambda dlg, p, v: GrapheLoi().configurer(lois_de), None, pleine_ligne=True)


class Constat(ef.Label):
    """Texte recalculé à chaque réglage (mesure, conseil). N'est pas un réglage."""
    def configurer(self, texte_de, largeur=300):
        self.texte_de = texte_de
        self.Font = ed.Fonts.Sans(10)
        self.Wrap = ef.WrapMode.Word
        self.Width = largeur
        return self

    def valeur(self):
        return None

    def definir(self, v):
        pass

    def actualiser(self, vals):
        self.Text = self.texte_de(vals)


def constat(nom, libelle, texte_de, largeur=300):
    return _p(nom, libelle, lambda dlg, p, v: Constat().configurer(texte_de, largeur), None, pleine_ligne=True)


class Bouton(ef.Panel):
    """Un bouton qui change d'autres réglages. N'est pas un réglage : action(réglages) rend ceux qu'il change."""
    def configurer(self, dlg, texte, action):
        self.dlg, self.action = dlg, action
        self.bouton = ef.Button()
        self.bouton.Text = texte
        self.bouton.Click += _sans_plantage(self._clic)
        self.Content = self.bouton
        return self

    def _clic(self, sender, e):
        v = self.action(self.dlg._collect())
        self.dlg._appliquer(v, sorted(v)[0])

    def valeur(self):
        return None

    def definir(self, v):
        pass

    def actualiser(self, vals):
        pass


def bouton(nom, libelle, texte, action):
    return _p(nom, libelle, lambda dlg, p, v: Bouton().configurer(dlg, texte, action), None)


class SchemaBloc(ef.Drawable):
    """Comment dessiner un bloc : un élément debout et un élément long, avec leurs axes. N'est pas un réglage."""
    def configurer(self, debout, couche):
        self.debout, self.couche = debout, couche
        self.Size = ed.Size(300, 118)
        self.Paint += gdl_garde.protege(self._paint, muet=True)
        return self

    def valeur(self):
        return None

    def definir(self, v):
        pass

    def actualiser(self, vals):
        pass

    def _paint(self, sender, e):
        g, police = e.Graphics, ed.Fonts.Sans(8)
        g.AntiAlias = True
        g.FillRectangle(GRIS, 0, 0, self.Width, self.Height)
        trait, axe = ed.Pen(TRAIT, 1.0), ed.Pen(ACCENT, 1.6)

        def boite(x, y, l, h, p):
            """Boîte vue de face, coin bas gauche en (x, y), fuyantes vers le haut à droite."""
            for a, b, c, d in ((0, 0, l, 0), (l, 0, l, h), (l, h, 0, h), (0, h, 0, 0), (0, h, p, h + p), (l, h, l + p, h + p),
                               (l, 0, l + p, p), (p, h + p, l + p, h + p), (l + p, h + p, l + p, p)):
                g.DrawLine(trait, x + a, y - b, x + c, y - d)

        def fleche(x, y, dx, dy, lettre):
            n = math.hypot(dx, dy)
            ux, uy = dx / n, dy / n
            bx, by = x + dx, y + dy
            g.DrawLine(axe, x, y, bx, by)
            for s in (1, -1):
                g.DrawLine(axe, bx, by, bx - 6 * ux + 3 * s * uy, by - 6 * uy - 3 * s * ux)
            g.DrawText(police, ACCENT, bx + (4 if dx else -4), by - (14 if not dx else 7), lettre)
        for x, l, h, texte in ((16, 34, 48, self.debout), (150, 92, 10, self.couche)):
            boite(x, 84, l, h, 8)
            fleche(x, 84, l + 26, 0, "X")
            fleche(x, 84, 0, -h - 16, "Z")
            fleche(x + l, 84, 20, -20, "Y")
            g.DrawText(police, TRAIT, x - 8, 98, texte)


def schema_bloc(nom, libelle, debout, couche):
    return _p(nom, libelle, lambda dlg, p, v: SchemaBloc().configurer(debout, couche), None, pleine_ligne=True)


# ----------------------------------------------------------------------------
# Paramètre qui varie
# ----------------------------------------------------------------------------
_PARAMS = {}
_NUMERIQUES = ("Length", "RealNum", "Integer", "Angle")


def parametres_numeriques(nom):
    """[(nom, libellé français)] des paramètres numériques visibles d'un composant GDL."""
    if nom not in _PARAMS:
        out = []
        try:
            import gdl_lib
            part = None if nom.startswith("gen:") else gdl_lib.library().find(nom)   # « gen: » : élément de Curiosity
            if part is not None:
                for typ, n, lab, flags in part.params.order:
                    if typ in _NUMERIQUES and "Hidden" not in flags and lab and not n.startswith("gs_ui"):
                        out.append((n, "%s (%s)" % (lab, n)))
        except Exception as ex:
            print("paramètres de %s : %s" % (nom, ex))
        _PARAMS[nom] = out
    return _PARAMS[nom]


class ParametreLoi(ef.DropDown):
    def configurer(self, v, role_de):
        self.role_de = role_de
        self.opts = []
        self.courant = v or "rotation"
        self._remplir(list(R.TRANSFORMATIONS))
        return self

    def _remplir(self, opts):
        if [o for o, _l in opts] == [o for o, _l in self.opts]:
            return
        self.opts = opts
        self.Items.Clear()
        idx = 0
        for i, (n, lab) in enumerate(opts):
            self.Items.Add(lab)
            if n == self.courant:
                idx = i
        if opts:
            self.SelectedIndex = idx

    def valeur(self):
        i = self.SelectedIndex
        if 0 <= i < len(self.opts):
            self.courant = self.opts[i][0]
        return self.courant

    def definir(self, v):
        self.courant = v or "rotation"
        for i, (n, _l) in enumerate(self.opts):
            if n == self.courant and self.SelectedIndex != i:
                self.SelectedIndex = i

    def actualiser(self, vals):
        self.valeur()
        opts = list(R.TRANSFORMATIONS)
        t, nom = R.nature(self.role_de(vals))
        if t == "gdl":
            opts += parametres_numeriques(nom)
        self._remplir(opts)


def parametre_loi(nom, libelle, role_de, defaut="rotation"):
    """role_de(vals) -> source de l'élément qui varie (pour lister ses paramètres GDL)."""
    return _p(nom, libelle, lambda dlg, p, v: ParametreLoi().configurer(v, role_de), defaut)
