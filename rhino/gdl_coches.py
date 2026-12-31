# -*- coding: utf-8 -*-
"""Liste à cocher des éléments d'une disposition, rangée par famille (fenêtre d'options).

Le geste par défaut de la disposition dans une emprise : on coche autant d'éléments qu'on veut
(arbres, arbustes, vivaces… ; chaises, tables, groupes…), chacun avec sa part dans le mélange.

    liste_coches(nom, libelle, familles_de, defaut=None)
        familles_de() -> [(famille, [(source, libellé)])]
        valeur du paramètre : [[source, part], …] des éléments cochés, dans l'ordre de la liste

Chaque famille se replie : un clic sur son nom l'ouvre ou la ferme. Au départ, seules celles qui ont un élément coché sont
ouvertes ; le filtre cherche partout, repliées comprises.

Composant de fenêtre au sens de gdl_fenetre (valeur, definir, actualiser, signaler).
"""
from __future__ import division, print_function, absolute_import
import gdl_garde
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_core as core


_sans_plantage = gdl_garde.protege   # nom historique


def normaliser(v):
    """Valeur enregistrée -> [(source, part)] (tolère None, tuples, parts manquantes ou illisibles)."""
    out = []
    for e in v or []:
        try:
            if isinstance(e, (list, tuple)):
                src = e[0]
                part = float(e[1]) if len(e) > 1 and e[1] is not None else 1.0
            else:
                src, part = e, 1.0
        except (TypeError, ValueError, IndexError):
            continue
        if src:
            out.append((src, max(0.0, part)))
    return out


class ListeCoches(ef.Panel):
    # IronPython : un contrôle Eto dérivé ne prend pas d'argument au constructeur -> configurer()
    def configurer(self, valeur, familles):
        self.signaler = None
        self.lignes = []        # (famille, libellé, case, part, ligne)
        self.entetes = []       # (famille, ligne, titre)
        self.ouvertes = set()   # familles dépliées
        self._muet = False
        self.filtre = ef.TextBox()
        self.filtre.PlaceholderText = "Filtrer (chêne, chaise…)"
        self.filtre.TextChanged += _sans_plantage(self._filtrer)
        self.compte = ef.Label()
        pile = ef.StackLayout()
        pile.Orientation = ef.Orientation.Vertical
        pile.Spacing = 0          # l'écart est dans la marge des lignes : celui de la pile resterait sous une ligne cachée (Mac)
        pile.HorizontalContentAlignment = ef.HorizontalAlignment.Stretch
        gras = ed.Fonts.Sans(10, ed.FontStyle.Bold)
        for famille, items in familles:
            if not items:
                continue
            tete = ef.Label()
            tete.Font = gras
            tete.Cursor = ef.Cursors.Pointer
            tete.ToolTip = "Cliquer pour replier ou déplier"
            tete.MouseDown += _sans_plantage((lambda f: lambda s, e: self._plier(f))(famille))
            tout = ef.LinkButton()
            tout.Text = "tout / rien"
            tout.Click += _sans_plantage((lambda f: lambda s, e: self._basculer(f))(famille))
            lt = ef.TableLayout()
            lt.Padding = ed.Padding(0, 3, 0, 1)
            lt.Spacing = ed.Size(8, 0)
            lt.Rows.Add(ef.TableRow(ef.TableCell(tete, True), ef.TableCell(tout, False)))
            pile.Items.Add(ef.StackLayoutItem(lt))
            self.entetes.append((famille, lt, tete))
            for src, lab in items:
                case = ef.CheckBox()
                case.Text = lab
                case.CheckedChanged += _sans_plantage(self._change)
                part = ef.Panel()             # le champ lui-même est créé quand on coche (_part)
                part.Width = 70
                ligne = ef.TableLayout()
                ligne.Padding = ed.Padding(14, 1, 0, 1)
                ligne.Spacing = ed.Size(8, 0)
                ligne.Rows.Add(ef.TableRow(ef.TableCell(case, True), ef.TableCell(part, False)))
                pile.Items.Add(ef.StackLayoutItem(ligne))
                self.lignes.append((famille, lab, case, part, ligne, src))
        defil = ef.Scrollable()
        defil.Content = pile
        defil.Height = 300
        defil.ExpandContentWidth = True
        lay = ef.DynamicLayout()
        lay.Spacing = ed.Size(6, 6)
        self.tous = ef.LinkButton()
        self.tous.Click += _sans_plantage(self._plier_tout)
        haut = ef.TableLayout()
        haut.Spacing = ed.Size(8, 0)
        haut.Rows.Add(ef.TableRow(ef.TableCell(self.filtre, True), ef.TableCell(self.compte, False), ef.TableCell(self.tous, False)))
        lay.AddRow(haut)
        lay.AddRow(defil)
        self.Content = lay
        self.definir(valeur)
        return self

    def _part(self, place):
        """Champ « part » d'une ligne, créé à la première coche : un par élément, coché ou non, faisait le plus gros de
        l'ouverture de la fenêtre."""
        if place.Content is None:
            part = ef.NumericStepper()
            part.MinValue = 0.0
            part.MaxValue = 100.0
            part.DecimalPlaces = 1
            part.Increment = 0.5
            part.Value = 1.0
            part.Width = 70
            part.ToolTip = "Part dans le mélange (les parts sont relatives : 2 = deux fois plus)"
            part.ValueChanged += _sans_plantage(self._change)
            place.Content = part
        return place.Content

    # -- interface du widget
    def valeur(self):
        return [[src, float(self._part(place).Value)] for _f, _l, case, place, _li, src in self.lignes if case.Checked]

    def definir(self, v):
        coches = dict(normaliser(v))
        self._muet = True
        try:
            for _f, _l, case, place, _li, src in self.lignes:
                case.Checked = src in coches
                if src in coches:
                    self._part(place).Value = coches[src]
            self._activer()
        finally:
            self._muet = False
        self.ouvertes = set(x[0] for x in self.lignes if x[2].Checked)
        self._compter()
        self._montrer()

    def actualiser(self, vals):
        pass

    def _activer(self):
        for _f, _l, case, place, _li, _s in self.lignes:
            if case.Checked:
                self._part(place).Enabled = True
            elif place.Content is not None:
                place.Content.Enabled = False

    # -- événements
    def _compter(self):
        n = sum(1 for x in self.lignes if x[2].Checked)
        self.compte.Text = "%d coché%s" % (n, "s" if n > 1 else "")
        self._titrer()

    def _change(self, sender, e):
        muet, self._muet = self._muet, True       # créer un champ ne doit pas relancer le calcul
        try:
            self._activer()
        finally:
            self._muet = muet
        self._compter()
        if not self._muet and self.signaler is not None:
            self.signaler(None, None)

    # -- replier
    def _cherche(self):
        return (self.filtre.Text or "").strip().lower()

    def _titrer(self):
        """« ▸ Arbres (6), 2 cochés » : une famille repliée dit ce qu'elle contient."""
        for fam, _lt, tete in self.entetes:
            cases = [x[2] for x in self.lignes if x[0] == fam]
            n = sum(1 for c in cases if c.Checked)
            tete.Text = "%s %s (%d)%s" % ("▾" if fam in self.ouvertes or self._cherche() else "▸", fam, len(cases),
                                          ", %d coché%s" % (n, "s" if n > 1 else "") if n else "")
        self.tous.Text = "Tout replier" if self.ouvertes else "Tout déplier"

    def _plier(self, famille):
        if self._cherche():
            return                                # pendant une recherche, tout ce qui est trouvé reste visible
        self.ouvertes ^= set([famille])
        self._titrer()
        self._montrer()

    def _plier_tout(self, sender, e):
        self.ouvertes = set() if self.ouvertes else set(x[0] for x in self.entetes)
        self._titrer()
        self._montrer()

    def _trouvee(self, ligne):
        t = self._cherche()
        return not t or t in ligne[1].lower() or t in ligne[0].lower() or bool(ligne[2].Checked)

    def _basculer(self, famille):
        """« tout / rien » : les éléments de la famille que montre le filtre ; elle s'ouvre, pour voir ce qui est coché."""
        cases = [x[2] for x in self.lignes if x[0] == famille and self._trouvee(x)]
        etat = not all(c.Checked for c in cases)
        self._muet = True
        try:
            for c in cases:
                c.Checked = etat
        finally:
            self._muet = False
        self.ouvertes.add(famille)
        self._montrer()
        self._change(None, None)

    def _filtrer(self, sender, e):
        self._titrer()
        self._montrer()

    def _montrer(self):
        t, vues = self._cherche(), set()
        for x in self.lignes:
            trouvee = self._trouvee(x)
            if trouvee:
                vues.add(x[0])
            vu = trouvee and (bool(t) or x[0] in self.ouvertes)
            if x[4].Visible != vu:                # sur Mac, chaque changement refait la mise en page
                x[4].Visible = vu
        for fam, lt, _tete in self.entetes:
            lt.Visible = fam in vues


def liste_coches(nom, libelle, familles_de, defaut=None):
    p = core.P(nom, libelle, "widget", defaut, options=lambda dlg, p, v: ListeCoches().configurer(v, familles_de()))
    p.pleine_ligne = True
    return p
