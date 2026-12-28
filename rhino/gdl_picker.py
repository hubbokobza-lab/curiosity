# -*- coding: utf-8 -*-
"""Sélecteur d'objets : arbre catégorie > famille, variantes, vignette, recherche, provenance."""
from __future__ import division, print_function, absolute_import
import Rhino
import Eto.Forms as ef
import Eto.Drawing as ed
import unicodedata

TOUTES = "Toutes provenances"


def _plat(t):
    """Minuscules sans accents : « eclairage » trouve « Éclairage »."""
    t = unicodedata.normalize("NFD", u"%s" % (t or ""))
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


class Picker(ef.Dialog[bool]):
    def __init__(self, fams, vignette, extra=None, bouton="Créer", recherche=""):
        ef.Dialog[bool].__init__(self)
        self.Title = "Curiosity"
        self.Padding = ed.Padding(10)
        self.Resizable = True
        self.fams, self.vignette, self.extra = fams, vignette, extra or {}
        self.result = None
        self.cur = []

        self.search = ef.SearchBox()
        self.search.PlaceholderText = "Rechercher"
        self.search.TextChanged += lambda s, e: self._fill()
        # « Avancé » : affiche aussi les éléments de construction et équipements techniques
        self.advanced = ef.CheckBox()
        self.advanced.Text = "Avancé"
        self.advanced.Checked = Picker.avance
        self.advanced.CheckedChanged += self._toggle
        # Provenance : Archicad, éditeurs (Boîte à Part…), modèles figés (Poly Haven…)
        self.sources = sorted({t[4] for cat in fams.values() for fam in cat.values() for t in fam if len(t) > 4})
        self.provenance = ef.DropDown()
        self.provenance.Items.Add(TOUTES)
        for src in self.sources:
            self.provenance.Items.Add(src)
        self.provenance.SelectedIndex = 1 + self.sources.index(Picker.source) if Picker.source in self.sources else 0
        self.provenance.SelectedIndexChanged += self._source
        self.tree = ef.TreeView()
        self.tree.Size = ed.Size(300, 460)
        self.tree.SelectionChanged += self._select
        self.tree.Activated += lambda s, e: self._ok(None, None)

        self.title = ef.Label()
        self.title.Font = ed.Fonts.Sans(12, ed.FontStyle.Bold)
        self.origine = ef.Label()  # provenance de la variante choisie
        self.variants = ef.DropDown()
        self.variants.SelectedIndexChanged += self._variant
        self.image = ef.ImageView()
        self.image.Size = ed.Size(256, 256)

        right = ef.DynamicLayout()
        right.Spacing = ed.Size(6, 8)
        right.AddRow(self.title)
        right.AddRow(self.origine)
        lab = ef.Label()
        lab.Text = "Variante"
        right.AddRow(lab, self.variants)
        right.AddRow(self.image)
        right.Add(None)

        ok = ef.Button(); ok.Text = bouton; ok.Click += self._ok
        ca = ef.Button(); ca.Text = "Annuler"; ca.Click += lambda s, e: self.Close(False)
        self.DefaultButton, self.AbortButton = ok, ca

        lay = ef.DynamicLayout()
        lay.Spacing = ed.Size(8, 8)
        haut = ef.DynamicLayout()
        haut.Spacing = ed.Size(8, 8)
        # provenance et « Avancé » : seulement s'il y a de quoi choisir (bibliothèque d'Archicad remontrée)
        self.provenance.Visible = len(self.sources) > 1
        self.advanced.Visible = any(len(t) > 3 and t[3] != "Essentiel" for c in fams.values() for f in c.values() for t in f)
        haut.AddRow(self.search, self.provenance, self.advanced)
        lay.AddRow(haut)
        lay.AddRow(self.tree, right)
        lay.AddSeparateRow(None, ca, ok)
        self.Content = lay
        if recherche:
            self.search.Text = recherche  # déclenche _fill sur la famille actuelle
        self._fill()

    avance = False  # mémorisé pendant la session Rhino
    source = None   # provenance choisie, mémorisée de même (None = toutes)

    def _source(self, sender, e):
        i = self.provenance.SelectedIndex
        Picker.source = self.sources[i - 1] if 0 < i <= len(self.sources) else None
        self._fill()

    def _toggle(self, sender, e):
        Picker.avance = bool(self.advanced.Checked)
        self._fill()

    def _fill(self):
        q = _plat(self.search.Text).strip()
        avance = bool(self.advanced.Checked)
        src = Picker.source if Picker.source in self.sources else None
        root = ef.TreeItemCollection()
        groups = dict(self.fams)
        if self.extra:
            groups["Portés à la main"] = {k: [("", v, None, "Essentiel", "Archicad")] for k, v in self.extra.items()}
        for cat in sorted(groups):
            ci = ef.TreeItem()
            ci.Text = cat
            for fam in sorted(groups[cat]):
                items = [t for t in groups[cat][fam]
                         if (avance or len(t) < 4 or t[3] == "Essentiel") and (src is None or len(t) < 5 or t[4] == src)]
                # la recherche porte aussi sur les variantes et les noms d'objets
                if q and q not in _plat(fam) and q not in _plat(cat):
                    items = [t for t in items if q in _plat(t[0]) or q in _plat(t[1])]
                    if not items:
                        continue
                if not items:
                    continue
                fi = ef.TreeItem()
                n = len(items)
                fi.Text = fam + ("  (%d)" % n if n > 1 else "")
                fi.Tag = items
                ci.Children.Add(fi)
            if ci.Children.Count:
                ci.Expanded = bool(q)
                root.Add(ci)
        self.tree.DataStore = root

    def _select(self, sender, e):
        it = self.tree.SelectedItem
        if it is None or it.Tag is None:
            return
        self.cur = list(it.Tag)
        self.title.Text = it.Text.split("  (")[0]
        self.variants.Items.Clear()
        for var, name, path in (t[:3] for t in self.cur):
            self.variants.Items.Add(var or "unique")
        self.variants.Enabled = len(self.cur) > 1
        self.variants.SelectedIndex = 0

    def _variant(self, sender, e):
        i = self.variants.SelectedIndex
        if i < 0 or i >= len(self.cur):
            return
        path = self.cur[i][2]  # (variante, nom, dossier[, niveau[, provenance]])
        src = self.cur[i][4] if len(self.cur[i]) > 4 else ""
        self.origine.Text = ("Provenance : " + src) if src and len(self.sources) > 1 else ""
        f = self.vignette(path) if path else None
        self.image.Image = ed.Bitmap(f) if f else None

    def _ok(self, sender, e):
        i = self.variants.SelectedIndex
        if 0 <= i < len(self.cur):
            self.result = self.cur[i][1]
            self.Close(True)


def pick(fams, vignette, extra=None, bouton="Créer", recherche=""):
    d = Picker(fams, vignette, extra, bouton, recherche)
    return d.result if d.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow) else None
