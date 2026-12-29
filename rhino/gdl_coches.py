# -*- coding: utf-8 -*-
"""Liste à cocher des éléments d'une disposition, rangée par famille (fenêtre d'options).

Le geste par défaut de la disposition dans une emprise : on coche autant d'éléments qu'on veut
(arbres, arbustes, vivaces… ; chaises, tables, groupes…), chacun avec sa part dans le mélange.

    liste_coches(nom, libelle, familles_de, defaut=None)
        familles_de() -> [(famille, [(source, libellé)])]
        valeur du paramètre : [[source, part], …] des éléments cochés, dans l'ordre de la liste

Composant de fenêtre au sens de gdl_fenetre (valeur, definir, actualiser, signaler).
"""
from __future__ import division, print_function, absolute_import
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_core as core


def _sans_plantage(f):
    def g(*a):
        try:
            return f(*a)
        except Exception:
            import traceback
            print(traceback.format_exc())
    return g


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
        self.entetes = []       # (famille, label, bouton)
        self._muet = False
        self.filtre = ef.TextBox()
        self.filtre.PlaceholderText = "Filtrer (chêne, chaise…)"
        self.filtre.TextChanged += _sans_plantage(self._filtrer)
        self.compte = ef.Label()
        pile = ef.StackLayout()
        pile.Orientation = ef.Orientation.Vertical
        pile.Spacing = 2
        pile.HorizontalContentAlignment = ef.HorizontalAlignment.Stretch
        gras = ed.Fonts.Sans(9, ed.FontStyle.Bold)
        for famille, items in familles:
            if not items:
                continue
            tete = ef.Label()
            tete.Text = famille
            tete.Font = gras
            tout = ef.LinkButton()
            tout.Text = "tout / rien"
            tout.Click += _sans_plantage((lambda f: lambda s, e: self._basculer(f))(famille))
            lt = ef.TableLayout()
            lt.Spacing = ed.Size(8, 0)
            lt.Rows.Add(ef.TableRow(ef.TableCell(tete, True), ef.TableCell(tout, False)))
            pile.Items.Add(ef.StackLayoutItem(lt))
            self.entetes.append((famille, lt))
            for src, lab in items:
                case = ef.CheckBox()
                case.Text = lab
                case.CheckedChanged += _sans_plantage(self._change)
                part = ef.NumericStepper()
                part.MinValue = 0.0
                part.MaxValue = 100.0
                part.DecimalPlaces = 1
                part.Increment = 0.5
                part.Value = 1.0
                part.Width = 70
                part.Enabled = False
                part.ToolTip = "Part dans le mélange (les parts sont relatives : 2 = deux fois plus)"
                part.ValueChanged += _sans_plantage(self._change)
                ligne = ef.TableLayout()
                ligne.Padding = ed.Padding(14, 0, 0, 0)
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
        lay.AddRow(self.filtre, self.compte)
        lay.AddRow(defil)
        self.Content = lay
        self.definir(valeur)
        return self

    # -- interface du widget
    def valeur(self):
        return [[src, float(part.Value)] for _f, _l, case, part, _li, src in self.lignes if case.Checked]

    def definir(self, v):
        coches = dict(normaliser(v))
        self._muet = True
        try:
            for _f, _l, case, part, _li, src in self.lignes:
                case.Checked = src in coches
                part.Enabled = src in coches
                if src in coches:
                    part.Value = coches[src]
        finally:
            self._muet = False
        self._compter()

    def actualiser(self, vals):
        pass

    # -- événements
    def _compter(self):
        n = sum(1 for x in self.lignes if x[2].Checked)
        self.compte.Text = "%d coché%s" % (n, "s" if n > 1 else "")

    def _change(self, sender, e):
        for _f, _l, case, part, _li, _s in self.lignes:
            part.Enabled = bool(case.Checked)
        self._compter()
        if not self._muet and self.signaler is not None:
            self.signaler(None, None)

    def _basculer(self, famille):
        cases = [x[2] for x in self.lignes if x[0] == famille and x[4].Visible]
        etat = not all(c.Checked for c in cases)
        self._muet = True
        try:
            for c in cases:
                c.Checked = etat
        finally:
            self._muet = False
        self._change(None, None)

    def _filtrer(self, sender, e):
        t = (self.filtre.Text or "").strip().lower()
        vues = set()
        for fam, lab, case, part, ligne, _s in self.lignes:
            vu = (not t) or t in lab.lower() or t in fam.lower() or case.Checked
            ligne.Visible = vu
            if vu:
                vues.add(fam)
        for fam, lt in self.entetes:
            lt.Visible = fam in vues


def liste_coches(nom, libelle, familles_de, defaut=None):
    p = core.P(nom, libelle, "widget", defaut, options=lambda dlg, p, v: ListeCoches().configurer(v, familles_de()))
    p.pleine_ligne = True
    return p
