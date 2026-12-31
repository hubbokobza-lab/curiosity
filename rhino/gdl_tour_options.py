# -*- coding: utf-8 -*-
"""Fenêtre du tour : à gauche l'élévation, dont les points bleus se tirent à la souris ; à droite la liste des éléments, du haut vers le bas ;
dessous, les boutons. Les gestes sont dans tour_edit.py, sans Rhino."""
from __future__ import division, print_function, absolute_import
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_fenetre
import tour_edit as E
import tour_plan as T

BLANC = ed.Color.FromArgb(255, 255, 255)
CLAIR = ed.Color.FromArgb(207, 224, 245)
MUR = ed.Color.FromArgb(221, 221, 221)
# bouton : (clé, nom montré au survol, traits de l'icône dans une case de 16)
BOUTONS = [
    ("ajouter", u"Ajouter un élément au-dessus", [[(8, 3), (8, 13)], [(3, 8), (13, 8)]]),
    ("retirer", u"Retirer l'élément", [[(3, 8), (13, 8)]]),
    ("monter", u"Monter l'élément", [[(8, 13), (8, 3)], [(4, 7), (8, 3), (12, 7)]]),
    ("descendre", u"Descendre l'élément", [[(8, 3), (8, 13)], [(4, 9), (8, 13), (12, 9)]]),
    ("repeter", u"Répéter l'élément", [[(3, 3), (10, 3), (10, 10), (3, 10), (3, 3)], [(12.5, 6), (13, 6), (13, 13), (6, 13), (6, 12.5)]]),
    ("retourner", u"Retourner l'élément, haut en bas", [[(5, 13), (5, 3)], [(2, 6), (5, 3), (8, 6)], [(11, 3), (11, 13)], [(8, 10), (11, 13), (14, 10)]]),
]


def _cm(x):
    return ("%.1f" % (100.0 * x)).replace(".", ",")


class Atelier(ef.Drawable):
    """La pile d'éléments : valeur {"es": […], "i": rang choisi} (tour_edit)."""
    LARGE, HAUT, DESSIN, RANG, TETE = 440, 306, 170, 19, 18
    PRISE = 9                           # distance de prise d'un point, en pixels

    def configurer(self, dlg, v):
        self.dlg, self.pile, self.signaler = dlg, E.lire(v), None
        self.usage, self.tire, self.glisse, self.debut, self.survol = E.TOURNEE, None, None, 0, None
        self.Size = ed.Size(self.LARGE, self.HAUT)
        self.Paint += gdl_fenetre._sans_plantage(self._paint, True)
        self.MouseDown += gdl_fenetre._sans_plantage(self._bas)
        self.MouseLeave += gdl_fenetre._sans_plantage(self._sort, True)
        self.MouseMove += gdl_fenetre._sans_plantage(self._bouge, True)
        self.MouseUp += gdl_fenetre._sans_plantage(self._lache)
        self.MouseWheel += gdl_fenetre._sans_plantage(self._roule, True)
        self.actualiser(dlg.values)
        return self

    # -- valeur
    def valeur(self):
        return self.pile

    def definir(self, v):
        if self.tire is None:           # pendant qu'on tire un point, le dessin fait foi
            self.pile = E.lire(v)

    def actualiser(self, vals):
        self.usage = vals.get("usage") or E.TOURNEE
        self._montrer_choisi()
        self.Invalidate()

    def _changer(self, p):
        self.pile = p
        self._montrer_choisi()
        self.Invalidate()
        if self.signaler is not None:
            self.signaler(None, None)

    # -- mise en page
    lignes = property(lambda s: (s.HAUT - 34 - s.TETE) // s.RANG)

    def _montrer_choisi(self):
        n, r = len(self.pile["es"]), len(self.pile["es"]) - 1 - self.pile["i"]        # le haut de la pièce en haut de la liste
        self.debut = max(0, min(self.debut, n - self.lignes))
        self.debut = min(max(self.debut, r - self.lignes + 1), r)

    def _echelle(self):
        """(pixels par mètre, x de l'axe ou du mur, y du pied). Fixe tant qu'on tire un point."""
        if self.glisse is not None:
            return self.glisse
        es, moulure = self.pile["es"], self.usage == E.MOULURE
        h, d = E.hauteur(es), E.section(es)
        f = min((self.HAUT - 50) / h, (self.DESSIN - (40 if moulure else 24)) / (d / 2.0 if moulure else d))
        return f, 24.0 if moulure else self.DESSIN / 2.0, (self.HAUT - 34) / 2.0 + f * h / 2.0 + 4

    def points(self):
        """[(nom, x, y)] des poignées, en pixels."""
        f, a, b = self._echelle()
        return [(n, a + f * r + (f * E.section(self.pile["es"]) / 4.0 if n == "h" and self.usage == E.MOULURE else 0.0), b - f * z)
                for n, r, z in E.poignees(self.pile)]

    def _case(self, i):
        """Bouton i : (x, y, largeur, hauteur)."""
        return self.DESSIN + 8.0 + i * 30.0, self.HAUT - 28.0, 26.0, 24.0

    def _bouton(self, x, y):
        """Rang du bouton sous ce point, ou None."""
        for i in range(len(BOUTONS)):
            u, v, l, h = self._case(i)
            if u <= x <= u + l and v <= y <= v + h:
                return i
        return None

    def _rang(self, x, y):
        """Élément de la liste ou de l'élévation sous ce point, ou None."""
        n = len(self.pile["es"])
        if x > self.DESSIN + 6:
            r = int((y - self.TETE) // self.RANG)
            return n - 1 - self.debut - r if 0 <= r < self.lignes and 0 <= n - 1 - self.debut - r < n else None
        f, _a, b = self._echelle()
        z, bas = (b - y) / f, 0.0
        for i, e in enumerate(self.pile["es"]):
            if bas <= z < bas + e["h"]:
                return i
            bas += e["h"]
        return None

    # -- souris
    def _bas(self, sender, e):
        x, y = e.Location.X, e.Location.Y
        n = self._bouton(x, y)
        if n is not None:
            return self._faire(BOUTONS[n][0])
        if y > self.HAUT - 30:
            return
        if x < self.DESSIN:
            pres = [(abs(px - x) + abs(py - y), n) for n, px, py in self.points() if abs(px - x) <= self.PRISE and abs(py - y) <= self.PRISE]
            if pres:
                self.glisse, self.tire = self._echelle(), min(pres)[1]
                return
        i = self._rang(x, y)
        if i is not None and i != self.pile["i"]:
            self._changer(dict(self.pile, i=i))

    def _bouge(self, sender, e):
        if self.tire is None:
            n = self._bouton(e.Location.X, e.Location.Y)
            if n != self.survol:
                self.survol = n
                self.ToolTip = BOUTONS[n][1] if n is not None else u""
                self.Invalidate()
            return
        f, a, b = self.glisse
        self.pile = E.tirer(self.pile, self.tire, abs(e.Location.X - a) / f, (b - e.Location.Y) / f)
        self.Invalidate()

    def _sort(self, sender, e):
        if self.survol is not None:
            self.survol = None
            self.Invalidate()

    def _lache(self, sender, e):
        if self.tire is not None:
            self.tire = self.glisse = None
            self._changer(self.pile)

    def _roule(self, sender, e):
        if e.Location.X > self.DESSIN:
            self.debut = max(0, min(len(self.pile["es"]) - self.lignes, self.debut - (1 if e.Delta.Height > 0 else -1)))
            self.Invalidate()
            e.Handled = True

    def _faire(self, cle):
        if cle == "ajouter":
            return self._menu()
        self._changer({"retirer": E.retirer, "monter": lambda p: E.deplacer(p, 1), "descendre": lambda p: E.deplacer(p, -1), "repeter": E.repeter,
                       "retourner": E.retourner}[cle](self.pile))

    def types(self):
        return [(t, u"%s : %s" % (T.TYPES[t][0], T.TYPES[t][2])) for t in T.ORDRE if self.usage == E.TOURNEE or t not in ("de", "socle") + T.FERMANTS]

    def _menu(self):
        gdl_fenetre._lacher_saisie(self)
        self.menu = ef.ContextMenu()          # gardé : le menu ne doit pas être libéré avant le clic
        for t, nom in self.types():
            it = ef.ButtonMenuItem()
            it.Text = nom
            it.Click += gdl_fenetre._sans_plantage((lambda u: lambda s, ev: self._changer(E.ajouter(self.pile, u)))(t))
            self.menu.Items.Add(it)
        try:
            self.menu.Show(self)
        except Exception:                     # Mac : pas de menu si le clic ne vient pas de la souris (voir gdl_fenetre)
            import rhinoscriptsyntax as rs
            n = rs.ListBox([m for _t, m in self.types()], u"Élément à ajouter au-dessus de celui qui est choisi", u"Profil")
            for t, m in self.types():
                if m == n:
                    self._changer(E.ajouter(self.pile, t))

    # -- dessin
    def _contour(self, i):
        """Points en pixels de l'élément i : fermé, des deux côtés de l'axe, ou depuis le mur."""
        f, a, b = self._echelle()
        es, z0 = self.pile["es"], E.hauteur(self.pile["es"][:i])
        pr = T.profil_element(dict(es[i], decor=""), es[i]["h"], 6)
        droite = [(a + f * r, b - f * (z0 + z)) for r, z in pr]
        gauche = [(a if self.usage == E.MOULURE else a - f * r, b - f * (z0 + z)) for r, z in reversed(pr)]
        return droite + gauche

    def _paint(self, sender, ev):
        g = ev.Graphics
        g.AntiAlias = True
        police, trait, accent = ed.Fonts.Sans(9), gdl_fenetre.TRAIT, gdl_fenetre.ACCENT
        es, i, moulure = self.pile["es"], self.pile["i"], self.usage == E.MOULURE
        bas = float(self.HAUT - 32)
        g.FillRectangle(BLANC, 0.0, 0.0, float(self.DESSIN), bas)
        if moulure:
            g.FillRectangle(MUR, 8.0, 4.0, 16.0, bas - 8)
        for j in list(range(len(es))) + [i]:                      # l'élément choisi en dernier, par-dessus
            c = ed.GraphicsPath()
            pts = self._contour(j)
            for p, q in zip(pts, pts[1:] + pts[:1]):
                c.AddLine(float(p[0]), float(p[1]), float(q[0]), float(q[1]))
            c.CloseFigure()
            g.FillPath(CLAIR if j == i else BLANC, c)
            g.DrawPath(ed.Pen(accent if j == i else trait, 1.2 if j == i else 0.9), c)
        for _n, x, y in self.points():
            g.FillEllipse(accent, float(x - 4.5), float(y - 4.5), 9.0, 9.0)
        g.DrawRectangle(ed.Pen(MUR, 1.0), 0.0, 0.0, float(self.DESSIN), bas)
        # liste
        x0, l = float(self.DESSIN + 8), float(self.LARGE - self.DESSIN - 10)
        for t, x in ((u"Élément", 6), (u"hauteur", l - 112), (u"saillie" if moulure else u"diamètre", l - 54)):
            g.DrawText(police, trait, x0 + x, 1.0, t)
        g.FillRectangle(BLANC, x0, float(self.TETE), l, bas - self.TETE)
        for r in range(self.lignes):
            j = len(es) - 1 - self.debut - r
            if j < 0:
                break
            y, e = float(self.TETE + r * self.RANG), es[j]
            if j == i:
                g.FillRectangle(accent, x0, y, l, float(self.RANG))
            encre = BLANC if j == i else trait
            nom = T.TYPES[e["t"]][0] + (u" × %d" % e["n"] if e["n"] > 1 and "n" in T.TYPES[e["t"]][1].split() else u"") + (
                u", " + dict(T.DECORS)[e["decor"]].lower() if e["decor"] else u"")
            g.DrawText(police, encre, x0 + 6, y + 2, nom[:24])
            g.DrawText(police, encre, x0 + l - 104, y + 2, _cm(e["h"]))
            g.DrawText(police, encre, x0 + l - 46, y + 2, _cm(max(e["d"], e["d2"]) / (2.0 if moulure else 1.0)))
        g.DrawRectangle(ed.Pen(MUR, 1.0), x0, float(self.TETE), l, bas - self.TETE)
        for n, (_c, _nom, traits) in enumerate(BOUTONS):
            u, v, lb, h = self._case(n)
            g.FillRectangle(CLAIR if n == self.survol else gdl_fenetre.GRIS, u, v, lb, h)
            g.DrawRectangle(ed.Pen(MUR, 1.0), u, v, lb, h)
            for ligne in traits:
                for p, q in zip(ligne, ligne[1:]):
                    g.DrawLine(ed.Pen(accent, 1.5), float(u + 5 + p[0]), float(v + 4 + p[1]), float(u + 5 + q[0]), float(v + 4 + q[1]))
        if len(es) > self.lignes:
            g.DrawText(police, trait, x0 + l - 128, bas - 15, u"molette : la suite")
