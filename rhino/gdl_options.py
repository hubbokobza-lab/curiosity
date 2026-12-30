# -*- coding: utf-8 -*-
"""Pièces dessinées de la fenêtre d'options : onglets à icônes, choix en images, schéma coté, contrôle, lettre d'un champ.
Le contenu vient de gdl_habillage ; la fenêtre elle-même est gdl_core.OptionsDialog.
IronPython : un contrôle Eto dérivé ne prend pas d'argument au constructeur, d'où configurer()."""
from __future__ import division, print_function, absolute_import
import math
import os
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_habillage as H
from gdl_garde import protege

ACCENT = ed.Color.FromArgb(40, 110, 200)
FOND = ed.Color.FromArgb(246, 246, 244)
ENCRE = ed.Color.FromArgb(45, 50, 58)
GRIS = ed.Color.FromArgb(92, 98, 108)
BLANC = ed.Color.FromArgb(255, 255, 255)
BORD = ed.Color.FromArgb(205, 205, 205)
ROUGE = ed.Color.FromArgb(176, 32, 32)
AMBRE = ed.Color.FromArgb(150, 95, 0)
VERT = ed.Color.FromArgb(30, 115, 65)
PLAGE = ed.Color.FromArgb(140, 200, 160)
RAIL = ed.Color.FromArgb(222, 220, 218)
# état du contrôle : icône, encre, fond
ETATS = {H.OK: ("ok", VERT, ed.Color.FromArgb(232, 244, 236)), H.FAUTE: ("alerte", ROUGE, ed.Color.FromArgb(252, 235, 233)),
         H.IMPOSSIBLE: ("alerte", ROUGE, ed.Color.FromArgb(252, 235, 233)), H.CONSEIL: ("conseil", AMBRE, ed.Color.FromArgb(252, 243, 224)),
         H.NEUTRE: ("conseil", GRIS, ed.Color.FromArgb(240, 240, 238))}
# style d'une surface ou d'une ligne : fond, contour, épaisseur
STYLES = {"beton": (ed.Color.FromArgb(208, 206, 201), ENCRE, 1.0), "metal": (ed.Color.FromArgb(150, 156, 164), GRIS, 0.6),
          "verre": (ed.Color.FromArgb(205, 224, 233), GRIS, 0.8), "pierre": (ed.Color.FromArgb(222, 212, 188), ENCRE, 1.0),
          "dessus": (ed.Color.FromArgb(236, 229, 211), ENCRE, 1.0), "brique": (ed.Color.FromArgb(196, 122, 95), ENCRE, 1.0),
          "bois": (ed.Color.FromArgb(205, 172, 126), ENCRE, 1.0), "sol": (None, ENCRE, 1.6), "fil": (None, ENCRE, 1.0),
          "emprise": (ed.Color.FromArgb(255, 255, 255), ENCRE, 1.6), "trou": (ed.Color.FromArgb(228, 226, 222), GRIS, 1.0),
          "allee": (ed.Color.FromArgb(238, 243, 247), ed.Color.FromArgb(205, 214, 222), 0.6), "scene": (None, ENCRE, 3.0),
          "el0": (ed.Color.FromArgb(222, 205, 172), GRIS, 0.8), "el1": (ed.Color.FromArgb(176, 202, 178), GRIS, 0.8),
          "el2": (ed.Color.FromArgb(214, 178, 158), GRIS, 0.8), "el3": (ed.Color.FromArgb(178, 192, 208), GRIS, 0.8),
          "el4": (ed.Color.FromArgb(206, 188, 208), GRIS, 0.8)}
VIF = (ed.Color.FromArgb(150, 190, 236), ACCENT, 1.2)
LARGEUR, GAUCHE = 470, 340            # colonne des réglages, colonne de l'aperçu
RAYON = 9


def texte_systeme():
    return ed.SystemColors.ControlText


# ----------------------------------------------------------------------------
# Dessin
# ----------------------------------------------------------------------------
def _chemin(pts, ferme):
    g = ed.GraphicsPath()
    P = [(float(x), float(y)) for x, y in pts]
    for a, b in zip(P, P[1:]):
        g.AddLine(a[0], a[1], b[0], b[1])
    if ferme:
        g.CloseFigure()
    return g


def _tracer(g, plume, pts, ferme=False):
    P = [(float(x), float(y)) for x, y in pts]
    for a, b in zip(P, P[1:] + (P[:1] if ferme else [])):
        g.DrawLine(plume, a[0], a[1], b[0], b[1])


def icone(g, nom, couleur, x, y, cote=20.0, epaisseur=1.4):
    plume = ed.Pen(couleur, epaisseur)
    for pts, ferme in H.trace(H.ICONES[nom], cote / 20.0, x, y):
        _tracer(g, plume, pts, ferme)


def centrer(g, police, couleur, x, y, texte):
    """Texte centré sur le point (x, y)."""
    t = police.MeasureString(texte)
    g.DrawText(police, couleur, float(x - t.Width / 2.0), float(y - t.Height / 2.0), texte)


def lettre(g, x, y, t, vive):
    g.FillEllipse(ACCENT if vive else GRIS, float(x - RAYON), float(y - RAYON), 2.0 * RAYON, 2.0 * RAYON)
    centrer(g, ed.Fonts.Sans(8, ed.FontStyle.Bold), BLANC, x, y, t)


def _style(nom):
    """STYLES, ou « rgb:r,v,b » : la couleur d'une matière (gdl_finitions.pastilles)."""
    if nom[:4] != "rgb:":
        return STYLES[nom]
    c = ed.Color.FromArgb(*[int(q) for q in nom[4:].split(",")])
    return c, c, 1.0


def peindre(g, dessin, actif=None, partie=None):
    """Primitives de gdl_habillage ; les cotes par-dessus. actif : réglage en cours ; partie : à mettre en couleur."""
    for p in dessin:
        if p[0] == "c":
            continue
        fond, trait, e = VIF if partie and p[3] == partie else _style(p[2])
        if p[0] == "f" and fond is not None:
            g.FillPath(fond, _chemin(p[1], True))
        _tracer(g, ed.Pen(trait, e), p[1], p[0] == "f")
    for p in dessin:
        if p[0] != "c":
            continue
        vive = p[1] == actif
        x1, y1, x2, y2 = p[3:7]
        plume = ed.Pen(ACCENT if vive else GRIS, 1.8 if vive else 1.0)
        n = math.hypot(x2 - x1, y2 - y1) or 1.0
        nx, ny = -(y2 - y1) / n * 4.0, (x2 - x1) / n * 4.0
        _tracer(g, plume, [(x1, y1), (x2, y2)])
        for x, y in ((x1, y1), (x2, y2)):
            _tracer(g, plume, [(x - nx, y - ny), (x + nx, y + ny)])
        cx, cy = H.centre_cote(p)
        lettre(g, cx, cy, p[2], vive)


# ----------------------------------------------------------------------------
# Onglets
# ----------------------------------------------------------------------------
class Onglets(ef.Drawable):
    HAUT = 46

    def configurer(self, onglets, choisir):
        """onglets : [(titre, icône)] ; choisir(rang)."""
        self.onglets, self.choisir, self.rang, self.marques = onglets, choisir, 0, set()
        self.police = ed.Fonts.Sans(9)
        larges = [max(44.0, self.police.MeasureString(t).Width + 12) for t, _i in onglets]
        reste = LARGEUR - sum(larges)
        x, self.cases = 0.0, []
        for l in larges:           # un peu d'air s'il y en a ; serrés s'ils ne tiennent pas
            l = l + min(14.0, reste / len(larges)) if reste > 0 else l * LARGEUR / sum(larges)
            self.cases.append((x, l))
            x += l
        self.Size = ed.Size(LARGEUR, self.HAUT)
        self.Paint += protege(self._paint, muet=True)
        self.MouseDown += protege(self._clic)
        return self

    def montrer(self, rang, marques):
        if (rang, marques) != (self.rang, self.marques):
            self.rang, self.marques = rang, marques
            self.Invalidate()

    def _clic(self, sender, e):
        for i, (x, l) in enumerate(self.cases):
            if x <= e.Location.X < x + l:
                self.choisir(i)

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        encre = texte_systeme()
        g.DrawLine(ed.Pen(BORD, 1.0), 0.0, self.HAUT - 1.0, float(LARGEUR), self.HAUT - 1.0)
        for i, ((titre, ic), (x, l)) in enumerate(zip(self.onglets, self.cases)):
            c = ACCENT if i == self.rang else encre
            icone(g, ic, c, x + l / 2.0 - 9, 4.0, 18.0)
            centrer(g, self.police, c, x + l / 2.0, 32.0, titre)
            if i in self.marques:
                g.FillEllipse(ROUGE, float(x + l / 2.0 + 10), 3.0, 7.0, 7.0)
            if i == self.rang:
                g.FillRectangle(ACCENT, float(x + 2), self.HAUT - 3.0, float(l - 4), 3.0)


# ----------------------------------------------------------------------------
# Choix en images
# ----------------------------------------------------------------------------
class ChoixImages(ef.Drawable):
    """Cases cliquables : une vignette du sélecteur, un dessin, ou une icône et son nom."""
    ECART = 8

    def configurer(self, choix, courant, choisir, largeur, cote=84, haut=None):
        """choix : [(valeur, libellé, fichier, dessin ou nom d'icône)] ; courant(valeurs) ; choisir(valeur)."""
        self.choix, self.courant, self.choisir, self.valeur_vue = choix, courant, choisir, None
        self.boutons = isinstance(choix[0][3], type("")) or isinstance(choix[0][3], type(u""))
        self.l, self.h = (104, 28) if self.boutons else (cote, haut or cote)
        self.police = ed.Fonts.Sans(9)
        import gdl_picker
        self.noms = [gdl_picker._couper(self.police, c[1], self.l + self.ECART - 3) for c in choix]
        self.sous = 0 if self.boutons else 4 + 13 * max(len(t) for t in self.noms)
        self.par_rang = max(1, int((largeur + self.ECART) // (self.l + self.ECART)))
        rangs = (len(choix) - 1) // self.par_rang + 1
        n = min(self.par_rang, len(choix))
        self.Size = ed.Size(n * (self.l + self.ECART), rangs * (self.h + self.sous + (4 if rangs > 1 else 0)) + 3)
        self.Paint += protege(self._paint, muet=True)
        self.MouseDown += protege(self._clic)
        return self

    def actualiser(self, vals):
        v = self.courant(vals)
        if v != self.valeur_vue:
            self.valeur_vue = v
            self.Invalidate()

    def _case(self, i):
        return (i % self.par_rang) * (self.l + self.ECART) + 1.0, (i // self.par_rang) * (self.h + self.sous + 4) + 1.0

    def _clic(self, sender, e):
        for i, c in enumerate(self.choix):
            x, y = self._case(i)
            if x <= e.Location.X < x + self.l and y <= e.Location.Y < y + self.h + self.sous:
                self.choisir(c[0])

    def _paint(self, sender, e):
        import gdl_picker
        g = e.Graphics
        g.AntiAlias = True
        encre = texte_systeme()
        for i, (v, lab, fichier, dessin) in enumerate(self.choix):
            x, y = self._case(i)
            ici = v == self.valeur_vue
            cadre = ed.GraphicsPath.GetRoundRect(ed.RectangleF(float(x), float(y), self.l - 2.0, self.h - 2.0), 5.0)
            g.FillPath(BLANC, cadre)
            if self.boutons:
                icone(g, dessin, ACCENT if ici else GRIS, x + 8, y + 5, 16.0)
                g.DrawText(self.police, ACCENT if ici else ENCRE, float(x + 30), float(y + 6), lab)
            else:
                bmp = gdl_picker._lire_image(fichier) if fichier and os.path.exists(fichier) else None
                if bmp is not None:
                    gdl_picker._dessiner_image(g, bmp, x + 3, y + 3, min(self.l, self.h) - 8)
                elif dessin:
                    q = self.l / 84.0 if self.h == self.l else (self.l - 6) / 66.0
                    peindre(g, [(p[0], [(x + q * a, y + 2 + q * b) for a, b in p[1]], p[2], p[3]) for p in dessin])
                for j, t in enumerate(self.noms[i]):
                    centrer(g, self.police, ACCENT if ici else encre, x + self.l / 2.0 - 1, y + self.h + 7 + 13 * j, t)
            g.DrawPath(ed.Pen(ACCENT if ici else BORD, 2.4 if ici else 1.0), cadre)


# ----------------------------------------------------------------------------
# Schéma coté
# ----------------------------------------------------------------------------
class Schema(ef.Drawable):
    """Le schéma de l'onglet ouvert. Un clic sur une lettre mène à son champ."""
    HAUT = 150

    def configurer(self, viser, haut=None):
        self.haut = haut or self.HAUT
        self.viser, self.dessin, self.actif, self.partie = viser, [], None, None
        self.Size = ed.Size(LARGEUR, self.haut)
        self.Paint += protege(self._paint, muet=True)
        self.MouseDown += protege(self._clic)
        return self

    def montrer(self, dessin, actif, partie):
        self.dessin, self.actif, self.partie = dessin, actif, partie
        self.Invalidate()

    def _clic(self, sender, e):
        for p in self.dessin:
            if p[0] == "c":
                x, y = H.centre_cote(p)
                if math.hypot(e.Location.X - x, e.Location.Y - y) <= RAYON + 3:
                    return self.viser(p[1])

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        g.FillRectangle(FOND, 0.0, 0.0, float(self.Width), float(self.Height))
        peindre(g, self.dessin, self.actif, self.partie)


class Lettre(ef.Drawable):
    """Lettre d'un champ, la même que sur le schéma."""
    def configurer(self, t):
        self.t, self.vive, self.vue = t, False, True
        self.Size = ed.Size(22, 22)
        self.Paint += protege(self._paint, muet=True)
        return self

    def montrer(self, vive, vue=True):
        """vue : la cote est sur le schéma ; sans elle, la lettre ne renvoie à rien."""
        if (vive, vue) != (self.vive, self.vue):
            self.vive, self.vue = vive, vue
            self.Invalidate()

    def _paint(self, sender, e):
        if self.t and self.vue:
            e.Graphics.AntiAlias = True
            lettre(e.Graphics, 11, 11, self.t, self.vive)


# ----------------------------------------------------------------------------
# Contrôle, sous l'aperçu
# ----------------------------------------------------------------------------
class _Verdict(ef.Drawable):
    def configurer(self):
        self.c = {"etat": H.NEUTRE, "titre": "", "jauges": []}
        self.Size = ed.Size(GAUCHE - 20, 24)
        self.Paint += protege(self._paint, muet=True)
        return self

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        ic, encre, _fond = ETATS[self.c["etat"]]
        icone(g, ic, encre, 0.0, 3.0, 16.0, 1.7)
        g.DrawText(ed.Fonts.Sans(10, ed.FontStyle.Bold), encre, 22.0, 3.0, self.c["titre"])


class _Jauges(ef.Drawable):
    """Où tombe chaque valeur dans la plage admise."""
    RANG = 19

    def configurer(self, n):
        self.jauges = []
        self.Size = ed.Size(GAUCHE - 20, n * self.RANG)
        self.Paint += protege(self._paint, muet=True)
        return self

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        police, x0, x1 = ed.Fonts.Sans(9), 62.0, GAUCHE - 84.0
        for i, (nom, x, lo, hi, mini, maxi, texte) in enumerate(self.jauges):
            y = i * self.RANG + self.RANG / 2.0
            q = lambda t: x0 + (x1 - x0) * max(0.0, min(1.0, (t - mini) / (maxi - mini)))
            ok = lo - 5e-4 <= x <= hi + 5e-4
            t = police.MeasureString(texte)
            g.DrawText(police, ENCRE, 0.0, float(y - t.Height / 2.0), nom)
            g.FillRectangle(RAIL, x0, y - 3.0, x1 - x0, 6.0)
            g.FillRectangle(PLAGE, q(lo), y - 3.0, max(1.0, q(hi) - q(lo)), 6.0)
            g.FillRectangle(ENCRE if ok else ROUGE, q(x) - 1.5, y - 6.0, 3.0, 12.0)
            g.DrawText(police, ENCRE if ok else ROUGE, float(GAUCHE - 20 - t.Width), float(y - t.Height / 2.0), texte)


class Bandeau(ef.Panel):
    """Conforme ou non, le règlement choisi, les plages, puis ce qui ne tient à aucun champ."""
    def configurer(self, regle, jauges):
        self.verdict = _Verdict().configurer()
        self.jauges = _Jauges().configurer(jauges) if jauges else None
        self.texte = ef.Label()
        self.texte.Font = ed.Fonts.Sans(9)
        self.texte.TextColor = ENCRE
        self.texte.Wrap = ef.WrapMode.Word
        self.texte.Width = GAUCHE - 20
        t = ef.TableLayout()
        t.Spacing = ed.Size(0, 6)
        for c in (self.verdict, regle, self.jauges, self.texte):
            if c is not None:
                t.Rows.Add(ef.TableRow(ef.TableCell(c, True)))
        fin = ef.TableRow()
        fin.ScaleHeight = True
        t.Rows.Add(fin)
        self.Padding = ed.Padding(10, 8)
        self.Width = GAUCHE
        self.Content = t
        return self

    def montrer(self, c):
        self.BackgroundColor = ETATS[c["etat"]][2]
        self.verdict.c = c
        self.verdict.Invalidate()
        if self.jauges is not None:
            self.jauges.jauges = c["jauges"]
            self.jauges.Invalidate()
        if self.texte.Text != c["texte"]:
            self.texte.Text = c["texte"]
