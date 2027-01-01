# -*- coding: utf-8 -*-
"""Sélecteur de Curiosity : catégories à gauche, grille de vignettes au centre, fiche de l'entrée choisie à droite.

Avec une sélection, la fenêtre s'ouvre sur « Avec cette courbe » : huit cartes au plus, ce que l'on peut y poser
(gdl_propositions) ; un clic pose, et le catalogue reste à un clic. Dans le catalogue, un clic choisit, un double-clic ou Entrée pose. La recherche porte sur toutes les catégories. La dernière catégorie et le
dernier choix sont retenus d'une fois sur l'autre. Le contenu vient de gdl_catalogue (sans Rhino) ; les images ne sont lues
que lorsqu'elles deviennent visibles. Même code pour Rhino 7 (IronPython 2.7), 8 et 9, Mac et Windows."""
from __future__ import division, print_function, absolute_import
import io
import json
import os
import Rhino
import scriptcontext as sc
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_catalogue as cat
import gdl_garde
from gdl_garde import protege
import System

CASE, MARGE, LEGENDE = 148, 14, 40     # vignette, écart entre deux vignettes, hauteur du nom (deux lignes)
TITRE = 32                             # hauteur d'un titre de rubrique
LARGEUR_LISTE, LIGNE = 212, 25
FICHE = 256
BARRE = 18                             # barre de défilement toujours affichée sur certains Mac
RETRAIT = 4                            # blanc autour de l'image dans sa carte
PAR_PASSE = 6                          # images lues à chaque passe : la fenêtre reste fluide
ACCENT = ed.Color.FromArgb(40, 110, 200)
CARTE = ed.Color.FromArgb(255, 255, 255)
BORD = ed.Color.FromArgb(128, 128, 128, 70)
NOIR, GRIS = ed.Color.FromArgb(30, 30, 30), ed.Color.FromArgb(105, 105, 105)     # textes écrits sur une carte, blanche même en thème sombre
try:
    _date_vignettes = [cat.VIGNETTES, os.path.getmtime(cat.VIGNETTES)]
except OSError:
    _date_vignettes = [cat.VIGNETTES, 0]


# ----------------------------------------------------------------------------
# Mémoire : dernière catégorie, dernier choix
# ----------------------------------------------------------------------------
def _fichier_memoire():
    import gdl_sync
    return os.path.join(gdl_sync.dossier(), "selecteur.json")


def lire_memoire():
    try:
        with io.open(_fichier_memoire(), "rb") as f:
            m = json.loads(f.read().decode("utf-8"))
        return m if isinstance(m, dict) else {}
    except Exception:
        return {}


def ecrire_memoire(categorie, choix):
    try:
        f = _fichier_memoire()
        if not os.path.isdir(os.path.dirname(f)):
            os.makedirs(os.path.dirname(f))
        with io.open(f, "wb") as s:
            s.write(json.dumps({"categorie": categorie, "choix": choix}).encode("ascii"))
    except Exception:
        pass    # simple confort : un dossier en lecture seule ne gêne pas la pose


# ----------------------------------------------------------------------------
# Images et textes
# ----------------------------------------------------------------------------
def _images():
    """{chemin: image} gardé entre deux ouvertures de la fenêtre, oublié quand les vignettes changent (mise à jour)."""
    c = sc.sticky.get("curiosity_vignettes_lues")
    if not isinstance(c, dict) or c.get("") != _date_vignettes:
        c = {"": _date_vignettes}
        sc.sticky["curiosity_vignettes_lues"] = c
    return c


def _lire_image(chemin):
    c = _images()
    if chemin not in c:
        try:
            c[chemin] = ed.Bitmap(chemin) if chemin and os.path.exists(chemin) else None
        except Exception:
            c[chemin] = None
    return c[chemin]


def _dessiner_image(g, bmp, x, y, cote):
    """Image entière dans un carré, sans déformation."""
    f = cote / float(max(bmp.Width, bmp.Height))
    w, h = bmp.Width * f, bmp.Height * f
    g.DrawImage(bmp, float(x + (cote - w) / 2), float(y + (cote - h) / 2), float(w), float(h))


def _couper(police, texte, largeur, lignes=2):
    """Texte en lignes de cette largeur au plus ; la dernière finit par « … » s'il en manque."""
    out, reste = [], []
    for m in texte.split():
        if m in (u";", u":", u"!", u"?") and reste:      # jamais en début de ligne
            reste[-1] += u" " + m
        else:
            reste.append(m)
    while reste and len(out) < lignes:
        n = 1
        while n < len(reste) and police.MeasureString(u" ".join(reste[:n + 1])).Width <= largeur:
            n += 1
        out.append(u" ".join(reste[:n]))
        reste = reste[n:]
    if out:
        if reste:
            out[-1] += u" " + reste[0]
        while police.MeasureString(out[-1]).Width > largeur and len(out[-1]) > 2:
            out[-1] = out[-1].rstrip(u"…")[:-1].rstrip() + u"…"
    return out


def _fondu(couleur, a):
    return ed.Color(couleur.R, couleur.G, couleur.B, a)


# ----------------------------------------------------------------------------
# Liste des catégories
# ----------------------------------------------------------------------------
class Categories(ef.Drawable):
    def configurer(self, choisir):
        self.choisir, self.lignes, self.courante, self.survol = choisir, [], cat.TOUT, None
        self.police = ed.SystemFonts.Default()
        self.petite = ed.SystemFonts.Default(self.police.Size - 2)
        self.Paint += protege(self._paint, muet=True)
        self.MouseDown += protege(self._clic)
        self.MouseMove += protege(self._bouge, muet=True)
        self.MouseLeave += protege(self._sort, muet=True)
        return self

    def montrer(self, colonnes, courante):
        """colonnes : [(titre, [(catégorie, nombre)])]"""
        self.lignes, self.courante, y = [], courante, 6
        for titre, cats in colonnes:
            if titre:
                y += 10
                self.lignes.append((y, titre, None))
                y += LIGNE - 3
            for c, n in cats:
                self.lignes.append((y, c, n))
                y += LIGNE
        self.haut_contenu = y + 8
        self.ajuster()

    def ajuster(self):
        """Au moins aussi haut que la vue : sur Mac, un contenu plus court se range en bas."""
        self.Size = ed.Size(LARGEUR_LISTE, int(max(self.haut_contenu, self.Parent.ClientSize.Height if self.Parent else 0)))
        self.Invalidate()

    def _sous(self, y):
        for y0, nom, n in self.lignes:
            if n is not None and y0 <= y < y0 + LIGNE:
                return nom
        return None

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        encre = ed.SystemColors.ControlText
        for y, nom, n in self.lignes:
            if n is None:
                g.DrawText(self.petite, _fondu(encre, 0.55), 12, y + 3, nom)
                continue
            actif = nom == self.courante
            if actif or nom == self.survol:
                fond = ACCENT if actif else _fondu(encre, 0.07)
                g.FillPath(fond, ed.GraphicsPath.GetRoundRect(ed.RectangleF(4, y, LARGEUR_LISTE - 8, LIGNE - 1), 5))
            c = CARTE if actif else encre
            texte, dessous = cat.libelle(nom)
            g.DrawText(self.police, c, 26 if dessous else 12, y + 3, texte)
            t = str(n)
            g.DrawText(self.police, c if actif else _fondu(encre, 0.5),
                       LARGEUR_LISTE - 14 - self.police.MeasureString(t).Width, y + 3, t)

    def _clic(self, sender, e):
        nom = self._sous(e.Location.Y)
        if nom is not None:
            self.choisir(nom)

    def _bouge(self, sender, e):
        nom = self._sous(e.Location.Y)
        if nom != self.survol:
            self.survol = nom
            self.Invalidate()

    def _sort(self, sender, e):
        self.survol = None
        self.Invalidate()


# ----------------------------------------------------------------------------
# Grille de vignettes
# ----------------------------------------------------------------------------
class Grille(ef.Drawable):
    def configurer(self, ascenseur, choisir, valider, vignette):
        self.ascenseur, self.choisir, self.valider, self.vignette = ascenseur, choisir, valider, vignette
        self.rubriques, self.cases, self.titres, self.choix = [], [], [], None
        self.col, self.largeur, self.vide, self.survol, self.noms = 1, None, u"", None, {}
        self.police = ed.SystemFonts.Default(ed.SystemFonts.Default().Size - 1)
        self.grasse = ed.SystemFonts.Bold()
        self.CanFocus = True
        self.minuterie = ef.UITimer()
        self.minuterie.Interval = 0.02
        self.minuterie.Elapsed += protege(self._charger, muet=True)
        self.Paint += protege(self._paint, muet=True)
        self.MouseDown += protege(self._clic)
        self.MouseDoubleClick += protege(self._double)
        self.MouseMove += protege(self._bouge, muet=True)
        self.MouseLeave += protege(self._sort, muet=True)
        self.KeyDown += protege(self._touche)
        return self

    def chemin(self, e):
        if e["image"]:
            return e["image"]
        return self.vignette(e["dossier"]) if self.vignette and e["dossier"] else None

    # -- mise en place
    def montrer(self, rubriques, choix, vide=u""):
        self.rubriques, self.choix, self.vide, self.survol = rubriques, choix, vide, None
        self.placer(True)

    def placer(self, force=False):
        """Positions des cases pour la largeur visible. Les tailles ne dépendent pas des images : rien ne saute."""
        l, h = self.ascenseur.Width - 2 - BARRE, self.ascenseur.ClientSize.Height
        if l < 50 or ((l, h) == self.largeur and not force):
            return
        self.largeur = (l, h)
        self.col = max(1, int((l - MARGE) // (CASE + MARGE)))
        gouttiere = (l - self.col * CASE) / float(self.col + 1)
        self.cases, self.titres, y = [], [], MARGE
        for titre, es in self.rubriques:
            if titre:
                self.titres.append((y, titre, len(es)))
                y += TITRE
            for i, e in enumerate(es):
                self.cases.append((gouttiere + (i % self.col) * (CASE + gouttiere), y + (i // self.col) * (CASE + LEGENDE + 6), e))
            y += ((len(es) + self.col - 1) // self.col) * (CASE + LEGENDE + 6) + 4
        self.Size = ed.Size(int(l), int(max(y, h)))
        self.minuterie.Start()
        self.Invalidate()

    def rang(self):
        for i, (_x, _y, e) in enumerate(self.cases):
            if e["choix"] == self.choix:
                return i
        return -1

    def montrer_choix(self):
        """Fait défiler jusqu'à l'entrée choisie si elle n'est pas visible."""
        i = self.rang()
        if i < 0:
            self.ascenseur.ScrollPosition = ed.Point(0, 0)
            return
        y, haut, h = self.cases[i][1], self.ascenseur.ScrollPosition.Y, self.ascenseur.ClientSize.Height
        if y - TITRE < haut:
            self.ascenseur.ScrollPosition = ed.Point(0, int(max(0, y - TITRE - MARGE)))
        elif y + CASE + LEGENDE > haut + h:
            self.ascenseur.ScrollPosition = ed.Point(0, int(y + CASE + LEGENDE + MARGE - h))

    def _visibles(self):
        haut, h = self.ascenseur.ScrollPosition.Y, self.ascenseur.ClientSize.Height
        return [c for c in self.cases if c[1] + CASE + LEGENDE > haut - 80 and c[1] < haut + h + 80]

    def _charger(self, sender, e):
        """Lit quelques images visibles à chaque passe, puis s'arrête quand tout ce qui se voit est lu."""
        lues, n = _images(), 0
        for _x, _y, x in self._visibles():
            c = self.chemin(x)
            if c and c not in lues:
                _lire_image(c)
                n += 1
                if n >= PAR_PASSE:
                    break
        if n:
            self.Invalidate()
        else:
            self.minuterie.Stop()

    # -- dessin
    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        g.ImageInterpolation = ed.ImageInterpolation.High
        encre, lues, manque = ed.SystemColors.ControlText, _images(), False
        if not self.cases:
            g.DrawText(self.police, _fondu(encre, 0.6), MARGE, MARGE, self.vide)
            return
        for y, titre, n in self.titres:
            contact = titre == cat.MENTION
            g.DrawText(self.grasse, encre, MARGE, y + 5, titre)
            if contact:
                x = MARGE + self.grasse.MeasureString(titre + u"  ").Width
                g.DrawText(self.police, _fondu(encre, 0.6), x, y + 6, cat.CONTACT)
        for x, y, c in self._visibles():
            carre = ed.RectangleF(float(x), float(y), CASE, CASE)
            choisi = c["choix"] == self.choix
            g.FillPath(CARTE, ed.GraphicsPath.GetRoundRect(carre, 6))
            chemin = self.chemin(c)
            if chemin in lues:
                if lues[chemin] is not None:
                    _dessiner_image(g, lues[chemin], x + RETRAIT, y + RETRAIT, CASE - 2 * RETRAIT)
            elif chemin:
                manque = True
            trait = ed.Pen(ACCENT, 2.5) if choisi else ed.Pen(_fondu(ACCENT, 0.5), 1.5) if c is self.survol else ed.Pen(BORD, 1.0)
            g.DrawPath(trait, ed.GraphicsPath.GetRoundRect(carre, 6))
            if c["choix"] not in self.noms:
                self.noms[c["choix"]] = _couper(self.police, c["nom"], CASE - 4)
            for k, t in enumerate(self.noms[c["choix"]]):
                w = self.police.MeasureString(t).Width
                g.DrawText(self.police, ACCENT if choisi else encre, float(x + (CASE - w) / 2), float(y + CASE + 4 + 16 * k), t)
        if manque:
            self.minuterie.Start()

    # -- souris et clavier
    def _sous(self, p):
        for x, y, e in self.cases:
            if x <= p.X <= x + CASE and y <= p.Y <= y + CASE + LEGENDE:
                return e
        return None

    def _clic(self, sender, e):
        self.Focus()
        x = self._sous(e.Location)
        if x is not None:
            self.choisir(x)

    def _double(self, sender, e):
        x = self._sous(e.Location)
        if x is not None:
            e.Handled = True
            self.choisir(x)
            self.valider()

    def _bouge(self, sender, e):
        x = self._sous(e.Location)
        if x is not self.survol:
            self.survol = x
            self.Invalidate()

    def _sort(self, sender, e):
        self.survol = None
        self.Invalidate()

    def deplacer(self, dx, dy):
        """Flèches : case voisine ; vers le haut ou le bas, la plus proche de la rangée suivante, même d'une autre rubrique."""
        if not self.cases:
            return
        i = self.rang()
        if i < 0:
            j = 0
        elif dx:
            j = max(0, min(len(self.cases) - 1, i + dx))
        else:
            x0, y0 = self.cases[i][:2]
            autres = [(abs(y - y0), abs(x - x0), k) for k, (x, y, _e) in enumerate(self.cases) if (y - y0) * dy > 1]
            j = min(autres)[2] if autres else i
        self.choisir(self.cases[j][2])
        self.montrer_choix()

    def _touche(self, sender, e):
        d = {ef.Keys.Left: (-1, 0), ef.Keys.Right: (1, 0), ef.Keys.Up: (0, -1), ef.Keys.Down: (0, 1)}.get(e.Key)
        if d:
            self.deplacer(*d)
            e.Handled = True
        elif e.Key == ef.Keys.Enter:
            self.valider()
            e.Handled = True


# ----------------------------------------------------------------------------
# Ce qui se pose sur la sélection
# ----------------------------------------------------------------------------
class Propositions(ef.Drawable):
    """Une carte par outil : vignette, nom, phrase. Un clic pose. Tout tient dans la fenêtre, sans défilement."""
    ECART, TETE, TEXTE, PIED = 14, 58, 66, 24

    def configurer(self, p, valider, vignette):
        self.p, self.valider, self.vignette = p, valider, vignette
        self.courante, self.survol, self.zones = 0 if p["cartes"] else -1, -1, []
        base = ed.SystemFonts.Default().Size
        self.police, self.petite = ed.SystemFonts.Default(), ed.SystemFonts.Default(base - 1)
        self.grasse, self.titre = ed.SystemFonts.Bold(base), ed.SystemFonts.Bold(base + 6)
        self.CanFocus = True
        self.Paint += protege(self._paint, muet=True)
        self.SizeChanged += protege(lambda s, e: self.Invalidate(), muet=True)
        self.MouseDown += protege(self._appui)
        self.MouseUp += protege(self._clic)
        self.MouseMove += protege(self._bouge, muet=True)
        self.MouseLeave += protege(self._sort, muet=True)
        self.KeyDown += protege(self._touche)
        self.appuyee = -1
        return self

    def choix(self):
        return self.p["cartes"][self.courante]["choix"] if self.courante >= 0 else None

    def placer(self, l, h):
        """[(x, y, largeur, hauteur, côté de l'image)] : quatre cartes par rangée au plus, l'image aussi grande que la place le permet."""
        n = len(self.p["cartes"])
        if not n:
            return []
        col = min(n, 4) if n != 5 and n != 6 else 3
        rangs = (n + col - 1) // col
        w = min(300.0, (l - self.ECART * (col - 1) - 4) / col)
        libre = h - 3 - self.TETE - (self.PIED * len(self.p["presque"]) + 10 if self.p["presque"] else 0)
        cote = max(80.0, min(w - 16, (libre - self.ECART * (rangs - 1)) / rangs - self.TEXTE - 16))
        c = cote + self.TEXTE + 16
        return [(2 + (i % col) * (w + self.ECART), self.TETE + (i // col) * (c + self.ECART), w, c, cote) for i in range(n)]

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        g.ImageInterpolation = ed.ImageInterpolation.High
        encre = ed.SystemColors.ControlText
        l, h = self.Width, self.Height
        g.DrawText(self.titre, encre, 2.0, 0.0, self.p["titre"])
        g.DrawText(self.police, _fondu(encre, 0.6), 2.0, 28.0, self.p["detail"])
        self.zones, y = self.placer(l, h), float(self.TETE)
        for i, (x, y0, w, c, cote) in enumerate(self.zones):
            carte = self.p["cartes"][i]
            forme = ed.GraphicsPath.GetRoundRect(ed.RectangleF(float(x), float(y0), float(w), float(c)), 8)
            actif = i == (self.survol if self.survol >= 0 else self.courante)
            g.FillPath(CARTE, forme)
            entree = carte.get("entree")
            bmp = _lire_image(entree["image"] or (self.vignette(entree["dossier"]) if self.vignette and entree["dossier"] else None)) if entree else None
            if bmp is not None:
                _dessiner_image(g, bmp, x + (w - cote) / 2, y0 + 6, cote)
            g.DrawPath(ed.Pen(ACCENT, 2.5) if actif else ed.Pen(BORD, 1.0), forme)
            t = y0 + cote + 10
            g.DrawText(self.grasse, ACCENT if actif else NOIR, float(x + 12), float(t), _couper(self.grasse, carte["nom"], w - 24, 1)[0])
            for k, ligne in enumerate(_couper(self.petite, carte["phrase"], w - 24)):
                g.DrawText(self.petite, GRIS, float(x + 12), float(t + 20 + 16 * k), ligne)
            y = y0 + c + 10
        if self.p["vide"]:
            pourquoi, quoi = self.p["vide"]
            for police, texte in ((self.grasse, pourquoi), (self.police, quoi)):
                for ligne in _couper(police, texte, min(l - 4, 640), 5):
                    g.DrawText(police, encre, 2.0, y + 14, ligne)
                    y += 21
                y += 10
            y += 14
        for ligne in self.p["presque"]:
            g.DrawText(self.petite, _fondu(encre, 0.6), 2.0, float(y), _couper(self.petite, ligne, l - 4, 1)[0])
            y += self.PIED - 5

    def _sous(self, p):
        return next((i for i, (x, y, w, c, _k) in enumerate(self.zones) if x <= p.X <= x + w and y <= p.Y <= y + c), -1)

    def _appui(self, sender, e):
        self.appuyee = self._sous(e.Location)
        e.Handled = True

    def _clic(self, sender, e):
        """Au relâchement, sur la carte où l'on a appuyé : la fenêtre se ferme, le geste ne doit pas finir dans la vue."""
        i, self.appuyee = self.appuyee, -1
        if i >= 0 and i == self._sous(e.Location):
            self.courante = i
            e.Handled = True
            self.valider()

    def _bouge(self, sender, e):
        i = self._sous(e.Location)
        if i != self.survol:
            self.survol = i
            self.Cursor = ef.Cursors.Pointer if i >= 0 else ef.Cursors.Default
            self.Invalidate()

    def _sort(self, sender, e):
        self.survol = -1
        self.Invalidate()

    def _touche(self, sender, e):
        n = len(self.zones)
        col = len([z for z in self.zones if z[1] == self.zones[0][1]]) if n else 1
        d = {ef.Keys.Left: -1, ef.Keys.Right: 1, ef.Keys.Up: -col, ef.Keys.Down: col}.get(e.Key)
        if d:
            if 0 <= self.courante + d < n:
                self.courante, self.survol = self.courante + d, -1
                self.Invalidate()
            e.Handled = True
        elif e.Key == ef.Keys.Enter and n:
            e.Handled = True
            self.valider()


# ----------------------------------------------------------------------------
# Fenêtre
# ----------------------------------------------------------------------------
class Picker(ef.Dialog[bool]):
    def __init__(self, liste, vignette=None, bouton=u"Poser", categorie=None, choix=None, propositions=None):
        ef.Dialog[bool].__init__(self)
        self.Title = "Curiosity"
        self.Padding = ed.Padding(12)
        self.Resizable = True
        self.MinimumSize = ed.Size(820, 520)
        self.liste, self.result, self.entree = liste, None, None
        memoire = lire_memoire()
        noms = [c for _t, cs in cat.colonnes(liste) for c, _n in cs]
        self.categorie = next((c for c in (categorie, memoire.get("categorie")) if c in noms), cat.TOUT)
        voulu = choix or memoire.get("choix")

        self.recherche = ef.SearchBox()
        self.recherche.PlaceholderText = u"Rechercher dans toutes les catégories"
        self.recherche.TextChanged += protege(self._chercher)
        self.recherche.KeyDown += protege(self._touche_recherche)

        self.gauche = Categories().configurer(self._choisir_categorie)
        gauche = ef.Scrollable()
        gauche.Border = System.Enum.Parse(ef.BorderType, "None")   # « None » n'est pas un nom d'attribut en Python 3
        gauche.ExpandContentWidth = gauche.ExpandContentHeight = False
        gauche.Content = self.gauche
        gauche.Width = LARGEUR_LISTE + BARRE
        gauche.SizeChanged += protege(lambda s, e: self.gauche.ajuster(), muet=True)
        centre = ef.Scrollable()
        centre.Border = ef.BorderType.Line
        centre.ExpandContentWidth = centre.ExpandContentHeight = False
        self.grille = Grille().configurer(centre, self._choisir, self._valider, vignette)
        centre.Content = self.grille
        centre.SizeChanged += protege(lambda s, e: self.grille.placer(), muet=True)
        centre.Scroll += protege(lambda s, e: self.grille.Invalidate(), muet=True)

        corps = ef.TableLayout()
        corps.Spacing = ed.Size(12, 8)
        corps.Rows.Add(ef.TableRow(ef.TableCell(gauche, False), ef.TableCell(centre, True), ef.TableCell(self._fiche(), False)))

        self.ok, annuler = ef.Button(), ef.Button()
        self.ok.Text, annuler.Text = bouton, u"Annuler"
        self.ok.Click += protege(lambda s, e: self._valider())
        annuler.Click += protege(lambda s, e: self.Close(False))
        self.DefaultButton, self.AbortButton = self.ok, annuler
        self.b_aide = ef.Button()
        self.b_aide.Text = u"Aide"
        self.b_aide.ToolTip = u"Le guide, les vidéos de démonstration, poser une question"
        self.b_aide.Click += protege(self._aide)
        self.aide = ef.Label()
        self.bouton = bouton.lower()
        self.aide.TextColor = _fondu(ed.SystemColors.ControlText, 0.55)
        self.aide.VerticalAlignment = ef.VerticalAlignment.Center
        bas = ef.TableLayout()
        bas.Spacing = ed.Size(8, 0)
        cases = [ef.TableCell(self.b_aide, False), ef.TableCell(self.aide, True), ef.TableCell(annuler, False), ef.TableCell(self.ok, False)]
        self.props, self.corps, self.milieu, self.tape = None, corps, ef.Panel(), False
        if propositions:
            self.props = Propositions().configurer(propositions, self._valider, vignette)
            self.bascule = ef.Button()
            self.bascule.Click += protege(lambda s, e: self._basculer(not self.sur_selection))
            cases.insert(0, ef.TableCell(self.bascule, False))
        bas.Rows.Add(ef.TableRow(*cases))

        page = ef.TableLayout()
        page.Spacing = ed.Size(0, 10)
        page.Rows.Add(ef.TableRow(ef.TableCell(self.recherche, True)))
        r = ef.TableRow(ef.TableCell(self.milieu, True))
        r.ScaleHeight = True
        page.Rows.Add(r)
        page.Rows.Add(ef.TableRow(ef.TableCell(bas, True)))
        self.Content = page
        self.ClientSize = ed.Size(1220, 760)
        self.Shown += protege(self._montree)
        self.calage = ef.UITimer()
        self.calage.Interval = 0.05
        self.calage.Elapsed += protege(self._caler, muet=True)
        self._remplir()
        self._choisir(next((e for e in liste if e["choix"] == voulu), None))
        self._basculer(self.props is not None)

    def _aide(self, sender=None, e=None):
        import gdl_palette
        self.m_aide = ef.ContextMenu()            # gardé : sans référence, il peut disparaître avant le clic
        for libelle, _nom, adresse in gdl_palette.aide():
            i = ef.ButtonMenuItem()
            i.Text = libelle
            i.Click += protege(lambda s, e, a=adresse: ef.Application.Instance.Open(a))
            self.m_aide.Items.Add(i)
        self.m_aide.Show(self.b_aide)

    def _basculer(self, sur_selection):
        """Entre « Avec cette courbe » et le catalogue entier."""
        self.sur_selection = sur_selection
        self.milieu.Content = self.props if sur_selection else self.corps
        self.aide.Text = (u"" if sur_selection and self.props.choix() is None else
                          u"Un clic %s sur la sélection" % {u"poser": u"pose"}.get(self.bouton, self.bouton) if sur_selection else
                          u"Double-clic ou Entrée : %s" % self.bouton)
        self.ok.Enabled = self.props.choix() is not None if sur_selection else self.entree is not None
        if self.props is not None:
            self.bascule.Text = u"Tout le catalogue" if sur_selection else self.props.p["titre"]
        if not sur_selection:
            self._caler()
            self.calage.Start()

    def _caler(self, sender=None, e=None):
        """Au moins aussi hauts que la vue ; refait un instant après l'affichage, quand la vue a pris sa taille."""
        self.calage.Stop()
        self.gauche.ajuster()
        self.grille.placer(True)
        self.grille.montrer_choix()

    # -- fiche
    def _fiche(self):
        def texte(gras=False, faible=False):
            l = ef.Label()
            l.Wrap = ef.WrapMode.Word
            l.Width = FICHE
            if gras:
                l.Font = ed.SystemFonts.Bold(ed.SystemFonts.Default().Size + 2)
            if faible:
                l.TextColor = _fondu(ed.SystemColors.ControlText, 0.6)
            return l
        self.f_image = ef.Drawable()
        self.f_image.Size = ed.Size(FICHE, FICHE)
        self.f_image.Paint += protege(self._paint_fiche, muet=True)
        self.f_nom, self.f_phrase, self.f_pose, self.f_dims = texte(gras=True), texte(), texte(), texte(faible=True)
        self.f_mention = texte()
        self.f_contact = ef.LinkButton()
        self.f_contact.Text = cat.CONTACT
        self.f_contact.Click += protege(lambda s, e: ef.Application.Instance.Open("mailto:" + cat.CONTACT))
        p = ef.StackLayout()
        p.Spacing = 7
        p.Width = FICHE
        for c in (self.f_image, self.f_nom, self.f_phrase, self.f_pose, self.f_dims, self.f_mention, self.f_contact):
            p.Items.Add(ef.StackLayoutItem(c))
        return p

    def _paint_fiche(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        g.ImageInterpolation = ed.ImageInterpolation.High
        if self.entree is None:
            return
        carre = ed.GraphicsPath.GetRoundRect(ed.RectangleF(1, 1, FICHE - 2, FICHE - 2), 8)
        g.FillPath(CARTE, carre)
        bmp = _lire_image(self.grille.chemin(self.entree))
        if bmp is not None:
            _dessiner_image(g, bmp, 5, 5, FICHE - 10)
        g.DrawPath(ed.Pen(BORD, 1.0), carre)

    def _choisir(self, e):
        self.entree = e
        self.grille.choix = e["choix"] if e else None
        self.ok.Enabled = e is not None
        self.f_nom.Text = e["nom"] if e else u"Choisissez un objet"
        self.f_phrase.Text = e["phrase"] if e else u"Un clic montre sa fiche, un double-clic le pose."
        self.f_pose.Text = (u"Se pose %s." % e["pose"]) if e and e["pose"] else u""
        self.f_dims.Text = e["dims"] if e else u""
        self.f_mention.Text = cat.MENTION if e and e["selection"] else u""
        self.f_contact.Visible = bool(e and e["selection"])
        self.f_image.Visible = e is not None
        self.f_image.Invalidate()
        self.grille.Invalidate()

    # -- contenu
    def _remplir(self):
        q = (self.recherche.Text or u"").strip()
        trouvees = cat.trouvees(self.liste, q)
        colonnes = cat.colonnes(trouvees)
        noms = [c for _t, cs in colonnes for c, _n in cs]
        c = self.categorie if self.categorie in noms else cat.TOUT   # rien dans la catégorie : on montre tout ce qui répond
        self.gauche.montrer(colonnes or [(u"", [(cat.TOUT, 0)])], c)
        self.grille.montrer(cat.grille(trouvees, c), self.grille.choix,
                            u"Rien ne répond à « %s ». Essayez un mot plus court." % q)

    def _chercher(self, sender, e):
        if self.props is not None:              # taper cherche partout ; tout effacer ramène à la sélection
            q = bool((self.recherche.Text or u"").strip())
            if q and self.sur_selection:
                self.tape = True
                self._basculer(False)
            elif not q and self.tape:
                self.tape = False
                self._remplir()
                self._basculer(True)
                return
        if (self.recherche.Text or u"").strip():
            self.categorie = cat.TOUT          # la recherche porte partout ; on peut ensuite resserrer à gauche
        self._remplir()
        es = [e for _t, r in self.grille.rubriques for e in r]      # pas les cases : la grille n'est peut-être pas encore affichée
        if (self.recherche.Text or u"").strip() and es:             # Entrée pose la première réponse
            self._choisir(cat.meilleure(es, self.recherche.Text))
        self.grille.montrer_choix()

    def _choisir_categorie(self, nom):
        self.categorie = nom
        self._remplir()
        self.grille.ascenseur.ScrollPosition = ed.Point(0, 0)

    def _touche_recherche(self, sender, e):
        if e.Key == ef.Keys.Down and self.sur_selection:
            self.props.Focus()
            e.Handled = True
        elif e.Key == ef.Keys.Down:
            self.grille.Focus()
            if self.grille.rang() < 0:
                self.grille.deplacer(1, 0)
            e.Handled = True

    def _montree(self, sender, e):
        self.gauche.ajuster()
        self.grille.placer(True)
        self.grille.montrer_choix()
        self.recherche.Focus()

    def _valider(self):
        if self.sur_selection:
            self.result = self.props.choix()
            if self.result is not None:
                self.props.p["pris"] = True
                self.Close(True)
            return
        if self.entree is None:
            return
        self.result = self.entree["choix"]
        ecrire_memoire(self.categorie, self.result)
        self.Close(True)


def pick(liste, vignette=None, bouton=u"Poser", categorie=None, choix=None, titre=None, propositions=None):
    """Ouvre le sélecteur sur ces entrées (gdl_catalogue.entrees) ; rend le choix, ou None. propositions (gdl_selection.pour) : ce
    qui se pose sur la sélection, montré d'abord ; "pris" y est ajouté si le choix en vient."""
    repere = gdl_garde.marque()
    d = Picker(liste, vignette, bouton, categorie, choix, propositions)
    if titre:
        d.Title = titre
    try:
        return d.result if d.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow) else None
    finally:
        d.grille.minuterie.Stop()
        d.calage.Stop()
        if d.props is not None:            # la page cachée revient dans la fenêtre, sinon elle resterait en mémoire
            d.milieu.Content = None
            deux = ef.StackLayout()
            for c in (d.corps, d.props):
                deux.Items.Add(ef.StackLayoutItem(c))
            d.milieu.Content = deux
        gdl_garde.liberer(repere, d, d.grille.minuterie, d.calage)
