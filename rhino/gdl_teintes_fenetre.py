# -*- coding: utf-8 -*-
"""Le champ d'une matière ou d'une couleur, le même dans toutes les fenêtres : pastille du choix en cours, liste avec une pastille par nom,
« Teinte libre… » (teinte, saturation, luminosité, code hexadécimal) et « Image… » (fichier, largeur réelle du motif). Codes : gdl_teintes.
IronPython : un contrôle Eto dérivé ne prend pas d'argument au constructeur, d'où configurer()."""
from __future__ import division, print_function, absolute_import
import os
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_teintes as T
from gdl_garde import protege

PASTILLE = (40, 22)
VIGNETTE = 16
BORD = ed.Color.FromArgb(150, 150, 150)
AMBRE = ed.Color.FromArgb(150, 95, 0)
CLAIR = ed.Color.FromArgb(250, 250, 248)
_PETITES, _IMAGES = {}, {}


def _couleur(rgb):
    return ed.Color.FromArgb(*[max(0, min(255, int(q))) for q in rgb[:3]])


def _bitmap(chemin):
    """Image du disque, réduite ; None si elle est absente ou illisible."""
    try:
        cle = (chemin, os.path.getmtime(chemin))
    except (OSError, IOError, TypeError, ValueError):
        return None
    if cle not in _IMAGES:
        try:
            b = ed.Bitmap(chemin)
            k = 96.0 / max(b.Width, b.Height, 1)
            _IMAGES[cle] = (ed.Bitmap(b, max(1, int(b.Width * k)), max(1, int(b.Height * k)), ed.ImageInterpolation.High) if k < 1 else b,
                            b.Height / float(max(1, b.Width)))
        except Exception as ex:
            print(u"Curiosity : image illisible (%s)." % ex)
            _IMAGES[cle] = None
    return _IMAGES[cle]


def analyser(chemin):
    """(couleur moyenne, hauteur / largeur) d'une image, ou None si Rhino ne sait pas la lire."""
    lue = _bitmap(chemin)
    if lue is None:
        return None
    b, rapport = lue
    try:
        P = [b.GetPixel(int((i + 0.5) * b.Width / 12.0), int((j + 0.5) * b.Height / 12.0)) for i in range(12) for j in range(12)]
        return tuple(int(round(255.0 * sum(getattr(p, q) for p in P) / len(P))) for q in ("R", "G", "B")), rapport
    except Exception:
        return T.SECOURS, rapport


def dessiner(g, x, y, l, h, rgb, chemin=None):
    """Une pastille : l'image si elle est lisible, sinon la couleur ; barrée si ce choix n'a pas de couleur à lui."""
    lue = _bitmap(chemin) if chemin else None
    if rgb is None:
        g.FillRectangle(CLAIR, float(x), float(y), float(l), float(h))
        g.DrawLine(ed.Pen(BORD, 1.0), float(x + 2), float(y + h - 2), float(x + l - 2), float(y + 2))
    else:
        g.FillRectangle(_couleur(rgb), float(x), float(y), float(l), float(h))
    if lue is not None:
        g.DrawImage(lue[0], float(x), float(y), float(l), float(h))
    g.DrawRectangle(ed.Pen(BORD, 1.0), float(x), float(y), float(l - 1), float(h - 1))


def _petite(rgb):
    """Pastille d'une ligne de la liste."""
    cle = None if rgb is None else tuple(int(q) for q in rgb[:3])
    if cle not in _PETITES:
        b = ed.Bitmap(VIGNETTE, VIGNETTE, ed.PixelFormat.Format32bppRgba)
        g = ed.Graphics(b)
        try:
            dessiner(g, 0, 0, VIGNETTE, VIGNETTE, cle)
        finally:
            g.Dispose()
        _PETITES[cle] = b
    return _PETITES[cle]


def _etiquette(t, l=None):
    e = ef.Label()
    e.Text = t
    e.Font = ed.Fonts.Sans(9)
    e.VerticalAlignment = ef.VerticalAlignment.Center
    if l:
        e.Width = l
    return e


def _rang(*cases):
    t = ef.TableLayout()
    t.Spacing = ed.Size(6, 2)
    t.Rows.Add(ef.TableRow(*([ef.TableCell(c, False) for c in cases] + [ef.TableCell(ef.Panel(), True)])))
    return t


class Pastille(ef.Drawable):
    def configurer(self):
        self.rgb, self.chemin = None, None
        self.Size = ed.Size(*PASTILLE)
        self.Paint += protege(self._paint, muet=True)
        return self

    def montrer(self, rgb, chemin=None):
        if (rgb, chemin) != (self.rgb, self.chemin):
            self.rgb, self.chemin = rgb, chemin
            self.Invalidate()

    def _paint(self, sender, e):
        dessiner(e.Graphics, 0, 0, PASTILLE[0], PASTILLE[1], self.rgb, self.chemin)


class ChampTeinte(ef.Panel):
    """valeur(), definir(v), signaler : comme les composants de gdl_fenetre."""
    def configurer(self, dlg, p, v):
        self.dlg, self.p, self.signaler, self.calme = dlg, p, None, True
        self.liste_rgb = p.kind == "color"              # sa valeur est une liste [r, v, b], sauf pour une image
        self.m = getattr(p, "matiere", None) or T.Matiere(lambda c: None)
        self.choix = self.m.choix([] if self.liste_rgb else p.options)
        self.v, self.rang, self.image = v, -1, None
        self.teinte = (0.0, 0.0, 50.0)
        self.pastille = Pastille().configurer()
        self.liste = ef.DropDown()
        for code, lab in self.choix:
            self.liste.Items.Add(self._ligne(code, lab))
        self.liste.Width = 200
        self.liste.SelectedIndexChanged += protege(self._choisi)
        t = ef.TableLayout()
        t.Spacing = ed.Size(0, 4)
        self.tete = _rang(self.pastille, self.liste)
        for c in (self.tete, self._panneau_teinte(), self._panneau_image()):
            t.Rows.Add(ef.TableRow(ef.TableCell(c, True)))
        self.Content = t
        self.calme = False
        self.definir(v)
        return self

    def _ligne(self, code, lab):
        try:
            l = ef.ImageListItem()
            l.Text = lab
            if code not in (T.TEINTE, T.IMAGE):
                l.Image = _petite(self.m.couleur(code))
            return l
        except Exception as ex:                          # sans image de liste, le nom seul ; la pastille du choix en cours reste
            print(u"Curiosity : pastille de liste indisponible (%s)." % ex)
            return lab

    def _panneau_teinte(self):
        self.curseurs, rangs = [], []
        for nom, maxi in ((u"Teinte", 360), (u"Saturation", 100), (u"Luminosité", 100)):
            c, n = ef.Slider(), _etiquette(u"", 34)
            c.MinValue, c.MaxValue, c.Width = 0, maxi, 140
            c.ValueChanged += protege(self._curseur)
            self.curseurs.append((c, n))
            rangs.append(_rang(_etiquette(nom, 66), c, n))
        self.hexa = ef.TextBox()
        self.hexa.Width = 90
        self.hexa.TextChanged += protege(self._hexa)
        rangs.append(_rang(_etiquette(u"Code #", 66), self.hexa))
        self.reglage = t = ef.TableLayout()
        t.Spacing = ed.Size(0, 2)
        for r in rangs:
            t.Rows.Add(ef.TableRow(ef.TableCell(r, True)))
        return t

    def _panneau_image(self):
        b = ef.Button()
        b.Text = u"Choisir une image…"
        b.Click += protege(self._fichier)
        self.nom = _etiquette(u"", 250)
        self.nom.Wrap = ef.WrapMode.Word
        self.largeur = ef.NumericStepper()
        self.largeur.DecimalPlaces, self.largeur.MinValue, self.largeur.MaxValue = 1, 0.1, 10000.0
        self.largeur.Increment, self.largeur.Width, self.largeur.Value = 5.0, 80, T.LARGEUR
        self.largeur.ValueChanged += protege(self._large)
        self.fichier = t = ef.TableLayout()
        t.Spacing = ed.Size(0, 3)
        for r in (_rang(b), self.nom, _rang(_etiquette(u"Largeur réelle du motif"), self.largeur, _etiquette(u"cm"))):
            t.Rows.Add(ef.TableRow(ef.TableCell(r, True)))
        return t

    # -- interface du composant
    def valeur(self):
        return self.v

    def definir(self, v):
        """Valeur imposée, sans prévenir."""
        self.v = v
        self._montrer(self.famille(v))

    def famille(self, v):
        """Ligne de la liste qui montre cette valeur."""
        if T.dynamique(v):
            return T.nature(v)
        if self.liste_rgb or (self.m.ancien and v == self.m.ancien[0]):
            return T.TEINTE
        return v

    def prendre(self, famille):
        """Un clic sur une ligne de la liste, ou sur la case en images qui la remplace."""
        if famille == T.TEINTE:
            if self.famille(self.v) != T.TEINTE:
                self._poser(self._en_teinte(self._rgb() or T.SECOURS))
        elif famille == T.IMAGE:
            if self.image:
                self._poser(self.image)
        elif famille != self.v:
            self._poser(famille)
        self._montrer(famille)

    def sans_liste(self):
        """La liste est remplacée par des cases en images (gdl_options.ChoixImages) ; les réglages restent dessous."""
        self.tete.Visible = False

    def elargir(self, l):
        self.liste.Width = int(l) - PASTILLE[0] - 6

    # -- valeur
    def _rgb(self):
        """Couleur montrée pour la valeur en cours ; None : ce choix n'en a pas."""
        v = self.v
        q = T.lire(v)
        if q:
            return q["rgb"]
        if self.liste_rgb:
            return tuple(int(x) for x in (v or self.p.default))
        if self.m.ancien and v == self.m.ancien[0]:
            return tuple(int(x) for x in (self.dlg.values.get(self.m.ancien[1]) or T.SECOURS))
        return self.m.couleur(v)

    def _en_teinte(self, rgb):
        return [int(q) for q in rgb] if self.liste_rgb else T.teinte(rgb)

    def _poser(self, v):
        self.v = v
        if T.nature(v) == T.IMAGE:
            self.image = v
        if self.signaler is not None:
            self.signaler(None, None)

    # -- affichage
    def _montrer(self, famille):
        avant, self.calme = self.calme, True
        try:
            self.montree = famille
            rang = next((i for i, c in enumerate(self.choix) if c[0] == famille or u"%s" % (c[0],) == u"%s" % (famille,)), -1)
            if self.liste.SelectedIndex != rang:
                self.liste.SelectedIndex = rang
            rgb, q = self._rgb(), T.lire(self.v)
            chemin = q["chemin"] if q and q["nature"] == T.IMAGE else None
            if chemin is None and rgb is not None and not self.liste_rgb and famille not in (T.TEINTE, T.IMAGE):
                chemin = _texture(rgb)
            self.pastille.montrer(rgb, chemin)
            self.reglage.Visible = famille == T.TEINTE
            self.fichier.Visible = famille == T.IMAGE
            if famille == T.TEINTE and rgb is not None:
                if T.de_tsl(*self.teinte) != tuple(rgb):         # un gris garde la teinte réglée avant lui
                    self.teinte = T.tsl(rgb)
                for (c, n), x in zip(self.curseurs, self.teinte):
                    if c.Value != int(round(x)):
                        c.Value = int(round(x))
                    n.Text = u"%d" % round(x)
                if T.lire_hexa(self.hexa.Text) != tuple(rgb):
                    self.hexa.Text = T.hexa(rgb)
            if famille == T.IMAGE:
                self.nom.TextColor = ed.SystemColors.ControlText
                if chemin is None:
                    self.nom.Text = u"Pas encore d'image : la matière d'avant est gardée."
                else:
                    self.image = self.v
                    dit = T.manque(self.v)
                    self.nom.Text = dit or os.path.basename(chemin)
                    if dit:
                        self.nom.TextColor = AMBRE
                    if abs(self.largeur.Value - q["largeur"]) > 0.05:
                        self.largeur.Value = q["largeur"]
        finally:
            self.calme = avant

    # -- gestes
    def _choisi(self, sender, e):
        i = self.liste.SelectedIndex
        if not self.calme and 0 <= i < len(self.choix):
            self.prendre(self.choix[i][0])

    def _curseur(self, sender, e):
        if self.calme:
            return
        self.teinte = tuple(float(c.Value) for c, _n in self.curseurs)
        self._poser(self._en_teinte(T.de_tsl(*self.teinte)))
        self._montrer(T.TEINTE)

    def _hexa(self, sender, e):
        c = None if self.calme else T.lire_hexa(self.hexa.Text)
        if c and c != self._rgb():
            self._poser(self._en_teinte(c))
            self._montrer(T.TEINTE)

    def _large(self, sender, e):
        q = None if self.calme else T.lire(self.v)
        if q and q["nature"] == T.IMAGE:
            self._poser(T.image(q["chemin"], self.largeur.Value, q["rgb"], q["rapport"]))

    def _fichier(self, sender, e):
        d = ef.OpenFileDialog()
        d.Title = u"Image de la matière (JPEG ou PNG)"
        d.Filters.Add(ef.FileFilter("Images", ".jpg", ".jpeg", ".png"))
        if d.ShowDialog(self.ParentWindow) == ef.DialogResult.Ok:
            self.choisir_image(d.FileName)

    def choisir_image(self, chemin):
        lu = analyser(chemin)
        if lu is None:
            self.nom.Text, self.nom.TextColor = u"Cette image ne s'ouvre pas : choisir un JPEG ou un PNG.", AMBRE
            return
        self._poser(T.image(chemin, self.largeur.Value, lu[0], lu[1]))
        self._montrer(T.IMAGE)


def _texture(rgb):
    """Image d'une matière de la liste, pour la pastille du choix en cours."""
    try:
        import gdl_matieres
        t = gdl_matieres.TEXTURES.get(tuple(int(q) for q in rgb))
        return os.path.join(gdl_matieres.IMAGES, t[0]) if t else None
    except Exception:
        return None
