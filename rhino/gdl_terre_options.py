# -*- coding: utf-8 -*-
"""Fenêtre des céramiques et verres : la pièce vue de face, sa moitié gauche coupée, et quatre points bleus à tirer (pied, panse, col, lèvre).
Les gestes sont dans terre_edit.py, sans Rhino."""
from __future__ import division, print_function, absolute_import
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_fenetre
import terre_edit as E
import terre_plan as C

BLANC = ed.Color.FromArgb(255, 255, 255)
PATE = ed.Color.FromArgb(207, 224, 245)
SOL = ed.Color.FromArgb(221, 221, 221)
NOMS = {"pied": u"Pied", "panse": u"Panse", "col": u"Col", "levre": u"Lèvre"}


class Profil(ef.Drawable):
    LARGE, HAUT, PRISE = 440, 250, 10

    def configurer(self, dlg, v):
        self.pile, self.signaler, self.tire, self.glisse, self.v = dict(v), None, None, None, dict(dlg.values)
        self.Size = ed.Size(self.LARGE, self.HAUT)
        self.Paint += gdl_fenetre._sans_plantage(self._paint, True)
        self.MouseDown += gdl_fenetre._sans_plantage(self._bas)
        self.MouseMove += gdl_fenetre._sans_plantage(self._bouge, True)
        self.MouseUp += gdl_fenetre._sans_plantage(self._lache)
        return self

    def valeur(self):
        return self.pile

    def definir(self, v):
        if self.tire is None:
            self.pile = dict(v)

    def actualiser(self, vals):
        self.v = dict(vals)
        self.Invalidate()

    def _echelle(self):
        """(pixels par mètre, x de l'axe, y du sol). Fixe tant qu'on tire un point."""
        if self.glisse is not None:
            return self.glisse
        p = self.pile
        f = min((self.HAUT - 46) / p["hauteur"], (self.LARGE - 170) / max(p["pied"], p["panse"], p["col"], p["levre"]))
        return f, self.LARGE / 2.0 - 30.0, self.HAUT - 22.0

    def points(self):
        f, a, b = self._echelle()
        return [(n, a + f * r, b - f * z) for n, r, z in E.poignees(self.pile)]

    def _bas(self, sender, e):
        x, y = e.Location.X, e.Location.Y
        pres = [(abs(px - x) + abs(py - y), n) for n, px, py in self.points() if abs(px - x) <= self.PRISE and abs(py - y) <= self.PRISE]
        if pres:
            self.glisse, self.tire = self._echelle(), min(pres)[1]

    def _bouge(self, sender, e):
        if self.tire is None:
            return
        f, a, b = self.glisse
        self.pile = E.tirer(self.pile, self.tire, max(0.0, e.Location.X - a) / f, (b - e.Location.Y) / f)
        self.Invalidate()

    def _lache(self, sender, e):
        if self.tire is not None:
            self.tire = self.glisse = None
            self.Invalidate()
            if self.signaler is not None:
                self.signaler(None, None)

    def _paint(self, sender, ev):
        g = ev.Graphics
        g.AntiAlias = True
        f, a, b = self._echelle()
        trait, accent, police = gdl_fenetre.TRAIT, gdl_fenetre.ACCENT, ed.Fonts.Sans(9)
        g.FillRectangle(BLANC, 0.0, 0.0, float(self.LARGE), float(self.HAUT))
        v = C.accorder(dict(self.v, **self.pile))
        ext, inte = C.dehors(v), C.dedans(v)

        def forme(pts, fond, ferme=True):
            c = ed.GraphicsPath()
            q = [(a + f * r, b - f * z) for r, z in pts]
            for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
                c.AddLine(float(x0), float(y0), float(x1), float(y1))
            c.CloseFigure()
            g.FillPath(fond, c)
            g.DrawPath(ed.Pen(trait, 1.0), c)
        forme([(0.0, ext[0][1])] + ext + [(0.0, ext[-1][1])], BLANC)
        forme([(0.0, 0.0)] + [(-r, z) for r, z in ext] + [(-r, z) for r, z in reversed(inte)] + [(0.0, inte[0][1])], PATE)      # la coupe
        g.DrawLine(ed.Pen(SOL, 1.0), 20.0, float(b), float(self.LARGE - 20), float(b))
        for n, x, y in self.points():
            g.FillEllipse(accent, float(x - 4.5), float(y - 4.5), 9.0, 9.0)
            g.DrawText(police, accent if n == self.tire else trait, float(x + 10), float(y - 7), u"%s %s" % (NOMS[n], ("%.1f" % (100 * self.pile[n])).replace(".", ",")))
        g.DrawRectangle(ed.Pen(SOL, 1.0), 0.0, 0.0, float(self.LARGE - 1), float(self.HAUT - 1))
