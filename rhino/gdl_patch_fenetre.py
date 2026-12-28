# -*- coding: utf-8 -*-
"""Vue « patch » de l'onglet Modulation, à la VCV Rack (voir gdl_patch et docs/modulation.md §12).

Une zone de dessin montre les modules (panneaux avec petit oscilloscope, prises d'entrée ○ à gauche,
de sortie ● à droite) et les câbles. On glisse d'une sortie vers une entrée pour poser un câble ;
on glisse le titre d'un module pour le déplacer ; on clique un module ou un câble pour le régler
dans le volet du dessous (réglages, atténuverteur, retirer). Le module Objet, à droite, porte une
prise par paramètre d'élément ou de générateur : on en ajoute depuis son volet.

EditeurPatch.configurer(patch, cibles, change) : patch = dict de gdl_patch (modifié sur place),
cibles = liste [(rôle, libellé, [(param, libellé)])], change(reconstruire) appelé à chaque modification.
"""
from __future__ import division, print_function, absolute_import
import math
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_patch as P

FOND = ed.Color.FromArgb(58, 60, 64)
PANNEAU = ed.Color.FromArgb(232, 230, 224)
PANNEAU_OBJET = ed.Color.FromArgb(214, 226, 238)
TITRE = ed.Color.FromArgb(40, 40, 40)
GRIS = ed.Color.FromArgb(120, 120, 120)
SELECTION = ed.Color.FromArgb(255, 170, 0)
COULEURS = [ed.Color.FromArgb(*c) for c in ((230, 80, 70), (70, 160, 230), (250, 200, 60), (110, 200, 110),
                                            (200, 110, 220), (240, 140, 60), (90, 210, 200))]
L_MOD, H_TITRE, H_SCOPE, H_RANG = 132, 18, 34, 15
L_OBJET = 190


def _sans_plantage(f):
    def g(*a):
        try:
            return f(*a)
        except Exception:
            import traceback
            print(traceback.format_exc())
    return g


def _fmt(v):
    try:
        return ("%.2f" % float(v)).rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return str(v)


def _label(t, gras=False, petit=False):
    l = ef.Label()
    l.Text = t
    if gras:
        l.Font = ed.Fonts.Sans(10, ed.FontStyle.Bold)
    elif petit:
        l.Font = ed.Fonts.Sans(8)
    l.VerticalAlignment = ef.VerticalAlignment.Center
    return l


def libelle_cible(port, cibles):
    role, _s, param = port.partition("/")
    lr, lp = ("Tous" if role in ("*", "") else role), param
    for r, lab, params in cibles:
        if r == role:
            lr = lab
            for c in params:  # (nom, libellé) ou (nom, libellé, bornes)
                if c[0] == param:
                    lp = c[1]
    if param == P.COULEUR:
        lp = "Couleur"
    return "%s · %s" % (lr, lp)


# ----------------------------------------------------------------------------
# Géométrie du patch (partagée par le dessin et la souris)
# ----------------------------------------------------------------------------
def _ports_objet(patch):
    ports = list(patch["cibles"].keys())
    for c in patch["cables"]:
        try:
            if c["vers"][0] == P.OBJET and c["vers"][1] not in ports:
                ports.append(c["vers"][1])
        except (KeyError, IndexError, TypeError):
            pass
    return sorted(ports)


def disposition(patch):
    """{id: (x, y, largeur, hauteur, entrées, sorties)} ; les modules sans position sont rangés en ligne."""
    out = {}
    x = 12
    for m in patch["modules"]:
        e, s = P.entrees(m.get("type")), P.sorties(m.get("type"))
        h = H_TITRE + H_SCOPE + max(len(e), len(s), 1) * H_RANG + 8
        pos = m.get("pos")
        if not pos:
            pos = [x, 12]
            m["pos"] = pos
        x = max(x, pos[0] + L_MOD + 14)
        out[m["id"]] = (pos[0], pos[1], L_MOD, h, e, s)
    ports = _ports_objet(patch)
    xo = max([v[0] + v[2] for v in out.values()] + [12 + L_MOD]) + 40
    po = patch.setdefault("pos_objet", None) or [xo, 12]
    out[P.OBJET] = (po[0], po[1], L_OBJET, H_TITRE + max(1, len(ports)) * H_RANG + 26, ports, [])
    return out


def prise(dispo, mid, port, sortie):
    x, y, w, h, e, s = dispo[mid]
    liste = s if sortie else e
    if port not in liste:
        return None
    k = liste.index(port)
    oy = H_TITRE + (H_SCOPE if mid != P.OBJET else 4)
    return (x + w - 7 if sortie else x + 7, y + oy + k * H_RANG + H_RANG / 2.0)


def _bezier(a, b, n=18):
    (x0, y0), (x1, y1) = a, b
    d = max(30.0, abs(x1 - x0) * 0.5)
    pts = []
    for k in range(n + 1):
        t = k / float(n)
        mt = 1 - t
        c0, c1 = (x0 + d, y0 + 25), (x1 - d, y1 + 25)
        pts.append((mt ** 3 * x0 + 3 * mt * mt * t * c0[0] + 3 * mt * t * t * c1[0] + t ** 3 * x1,
                    mt ** 3 * y0 + 3 * mt * mt * t * c0[1] + 3 * mt * t * t * c1[1] + t ** 3 * y1))
    return pts


# ----------------------------------------------------------------------------
# Zone de dessin
# ----------------------------------------------------------------------------
class VuePatch(ef.Drawable):
    def configurer(self, editeur):
        self.ed = editeur
        self.glisse = None     # ("cable", mid, port, (x, y)) | ("module", mid, dx, dy)
        self.souris = (0, 0)
        self.Size = ed.Size(1100, 380)
        self.Paint += _sans_plantage(self._paint)
        self.MouseDown += _sans_plantage(self._down)
        self.MouseMove += _sans_plantage(self._move)
        self.MouseUp += _sans_plantage(self._up)
        return self

    @property
    def patch(self):
        return self.ed.patch

    def _scope(self, m, ev):
        sorties = P.sorties(m.get("type"))
        if not sorties:
            return []
        vals = []
        for k in range(33):
            try:
                vals.append(ev.sortie(m["id"], sorties[0], P._Ctx(k / 32.0, 0.5, k, 0, None)))
            except Exception:
                vals.append(0.0)
        return vals

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        dispo = disposition(self.patch)
        w = max([v[0] + v[2] for v in dispo.values()] + [600]) + 20
        h = max([v[1] + v[3] for v in dispo.values()] + [300]) + 20
        if self.Width < w or self.Height < h:
            self.Size = ed.Size(max(self.Width, int(w)), max(self.Height, int(h)))
        g.FillRectangle(FOND, 0, 0, self.Width, self.Height)
        police, petite = ed.Fonts.Sans(8, ed.FontStyle.Bold), ed.Fonts.Sans(7)
        ev = P.Patch(dict(self.patch, actif=1))
        sel = self.ed.selection
        for m in self.patch["modules"] + [{"id": P.OBJET, "type": P.OBJET, "nom": "Objet"}]:
            mid = m["id"]
            x, y, lw, lh, ent, sor = dispo[mid]
            g.FillRectangle(PANNEAU_OBJET if mid == P.OBJET else PANNEAU, x, y, lw, lh)
            g.DrawRectangle(SELECTION if sel == ("module", mid) else GRIS, x, y, lw, lh)
            g.DrawText(police, TITRE, x + 5, y + 3, (m.get("nom") or mid)[:22])
            if mid != P.OBJET:
                vals = self._scope(m, ev)
                if vals:
                    lo, hi = min(vals + [0.0]), max(vals + [0.0])
                    hi = hi if hi - lo > 1e-9 else lo + 1.0
                    sx, sy, sw, sh = x + 6, y + H_TITRE + 2, lw - 12, H_SCOPE - 6
                    g.FillRectangle(ed.Color.FromArgb(30, 34, 30), sx, sy, sw, sh)
                    pen = ed.Pen(ed.Color.FromArgb(120, 230, 120), 1.2)
                    pts = [(sx + sw * k / 32.0, sy + sh - sh * (v - lo) / (hi - lo)) for k, v in enumerate(vals)]
                    for a, b in zip(pts, pts[1:]):
                        g.DrawLine(pen, a[0], a[1], b[0], b[1])
            for port in ent:
                px, py = prise(dispo, mid, port, False)
                branche = ev.branche(mid, port)
                g.FillEllipse(ed.Colors.White, px - 4, py - 4, 8, 8)
                g.DrawEllipse(TITRE if branche else GRIS, px - 4, py - 4, 8, 8)
                txt = libelle_cible(port, self.ed.cibles) if mid == P.OBJET else port
                if mid != P.OBJET and port in m.get("params", {}):
                    txt += " " + _fmt(m["params"][port])
                g.DrawText(petite, TITRE, px + 7, py - 6, txt[:30])
            for port in sor:
                px, py = prise(dispo, mid, port, True)
                g.FillEllipse(TITRE, px - 4, py - 4, 8, 8)
                tw = g.MeasureString(petite, port).Width
                g.DrawText(petite, TITRE, px - 8 - tw, py - 6, port)
        for n, c in enumerate(self.patch["cables"]):
            try:
                a = prise(dispo, c["de"][0], c["de"][1], True)
                b = prise(dispo, c["vers"][0], c["vers"][1], False)
            except (KeyError, IndexError, TypeError):
                continue
            if a is None or b is None:
                continue
            col = SELECTION if sel == ("cable", n) else COULEURS[n % len(COULEURS)]
            pen = ed.Pen(col, 3.0 if sel == ("cable", n) else 2.2)
            pts = _bezier(a, b)
            for p0, p1 in zip(pts, pts[1:]):
                g.DrawLine(pen, p0[0], p0[1], p1[0], p1[1])
            att = c.get("att", 1.0)
            if att is not None and abs(float(att) - 1.0) > 1e-9:
                mx, my = pts[len(pts) // 2]
                g.DrawText(petite, ed.Colors.White, mx + 3, my - 12, "×" + _fmt(att))
        if self.glisse and self.glisse[0] == "cable":
            a = self.glisse[3]
            pen = ed.Pen(ed.Colors.White, 2.0)
            pts = _bezier(a, self.souris)
            for p0, p1 in zip(pts, pts[1:]):
                g.DrawLine(pen, p0[0], p0[1], p1[0], p1[1])

    # -- souris
    def _trouve(self, x, y):
        dispo = disposition(self.patch)
        for mid, (mx, my, w, h, ent, sor) in dispo.items():
            for port in sor:
                px, py = prise(dispo, mid, port, True)
                if (px - x) ** 2 + (py - y) ** 2 <= 49:
                    return ("sortie", mid, port, (px, py))
            for port in ent:
                px, py = prise(dispo, mid, port, False)
                if (px - x) ** 2 + (py - y) ** 2 <= 49:
                    return ("entree", mid, port, (px, py))
        for n, c in enumerate(self.patch["cables"]):
            try:
                a = prise(dispo, c["de"][0], c["de"][1], True)
                b = prise(dispo, c["vers"][0], c["vers"][1], False)
            except (KeyError, IndexError, TypeError):
                continue
            if a and b and any((px - x) ** 2 + (py - y) ** 2 <= 25 for px, py in _bezier(a, b, 40)):
                return ("cable", n)
        for mid, (mx, my, w, h, _e, _s) in dispo.items():
            if mx <= x <= mx + w and my <= y <= my + h:
                return ("module", mid, x - mx, y - my)
        return None

    def _down(self, sender, e):
        x, y = e.Location.X, e.Location.Y
        t = self._trouve(x, y)
        self.souris = (x, y)
        if t is None:
            self.ed.choisir(None)
        elif t[0] == "sortie":
            self.glisse = ("cable", t[1], t[2], t[3])
        elif t[0] == "cable":
            self.ed.choisir(("cable", t[1]))
        elif t[0] == "module":
            self.glisse = ("module", t[1], t[2], t[3])
            self.ed.choisir(("module", t[1]))
        elif t[0] == "entree":
            self.ed.choisir(("module", t[1]))
        self.Invalidate()

    def _move(self, sender, e):
        if not self.glisse:
            return
        x, y = e.Location.X, e.Location.Y
        self.souris = (x, y)
        if self.glisse[0] == "module":
            _k, mid, dx, dy = self.glisse
            pos = [max(0, int(x - dx)), max(0, int(y - dy))]
            if mid == P.OBJET:
                self.patch["pos_objet"] = pos
            else:
                for m in self.patch["modules"]:
                    if m["id"] == mid:
                        m["pos"] = pos
        self.Invalidate()

    def _up(self, sender, e):
        g, self.glisse = self.glisse, None
        if g and g[0] == "cable":
            t = self._trouve(e.Location.X, e.Location.Y)
            if t is not None and t[0] == "entree" and t[1] != g[1]:
                self.patch["cables"].append({"de": [g[1], g[2]], "vers": [t[1], t[2]], "att": 1.0})
                self.ed.choisir(("cable", len(self.patch["cables"]) - 1))
                self.ed.change(False)
        elif g and g[0] == "module":
            self.ed.change(False, dessin_seul=True)
        self.Invalidate()


# ----------------------------------------------------------------------------
# Éditeur : barre, zone de dessin, volet de réglages
# ----------------------------------------------------------------------------
class EditeurPatch(ef.Panel):
    def configurer(self, patch, cibles, change, retour_liste=None):
        self.patch, self.cibles, self._change = patch, cibles, change
        self.retour_liste = retour_liste
        self.selection = None
        self.vue = VuePatch().configurer(self)
        self.volet = ef.Panel()
        barre = ef.StackLayout()
        barre.Orientation = ef.Orientation.Horizontal
        barre.Spacing = 8
        barre.VerticalContentAlignment = ef.VerticalAlignment.Center
        ajout = ef.DropDown()
        ajout.Items.Add("Ajouter un module…")
        types = list(P.ORDRE)
        for t in types:
            ajout.Items.Add(P.TYPES[t][0])
        ajout.SelectedIndex = 0

        def ajouter(s, e):
            i = ajout.SelectedIndex
            if i <= 0:
                return
            m = P.nouveau_module(types[i - 1], self.patch["modules"])
            self.patch["modules"].append(m)
            ajout.SelectedIndex = 0
            self.choisir(("module", m["id"]))
            self.change(False)
        ajout.SelectedIndexChanged += _sans_plantage(ajouter)
        barre.Items.Add(ef.StackLayoutItem(ajout))
        barre.Items.Add(ef.StackLayoutItem(_label("Glisser d'une sortie ● vers une entrée ○ pour câbler ; "
                                                  "cliquer un module ou un câble pour le régler.", petit=True)))
        if retour_liste is not None:
            b = ef.Button()
            b.Text = "Revenir à la liste"
            b.Click += _sans_plantage(lambda s, e: retour_liste())
            barre.Items.Add(ef.StackLayoutItem(b))
        zone = ef.Scrollable()
        zone.Content = self.vue
        zone.Size = ed.Size(880, 330)
        lay = ef.DynamicLayout()
        lay.Spacing = ed.Size(4, 6)
        lay.AddRow(barre)
        lay.AddRow(zone)
        lay.AddRow(self.volet)
        self.Content = lay
        self._volet()
        return self

    def change(self, reconstruire=False, dessin_seul=False):
        self.vue.Invalidate()
        if not dessin_seul:
            self._change(reconstruire)

    def choisir(self, sel):
        if sel != self.selection:
            self.selection = sel
            self._volet()
        self.vue.Invalidate()

    # -- volet de réglages
    def _num(self, d, cle, pas=0.1, largeur=70, entier=False):
        c = ef.NumericStepper()
        c.DecimalPlaces = 0 if entier else 2
        c.Increment = 1.0 if entier else pas
        try:
            c.Value = float(d.get(cle) or 0.0)
        except (TypeError, ValueError):
            c.Value = 0.0
        c.Width = largeur

        def h(s, e):
            d[cle] = int(c.Value) if entier else float(c.Value)
            self.change(False)
        c.ValueChanged += _sans_plantage(h)
        return c

    def _texte(self, d, cle, largeur=220):
        c = ef.TextBox()
        c.Text = "" if d.get(cle) is None else str(d.get(cle))
        c.Width = largeur

        def h(s, e):
            d[cle] = c.Text
            self.change(False)
        c.TextChanged += _sans_plantage(h)
        return c

    def _case(self, d, cle, texte):
        c = ef.CheckBox()
        c.Text = texte
        c.Checked = bool(d.get(cle))

        def h(s, e):
            d[cle] = 1 if c.Checked else 0
            self.change(False)
        c.CheckedChanged += _sans_plantage(h)
        return c

    def _ligne(self, *ctrls):
        r = ef.StackLayout()
        r.Orientation = ef.Orientation.Horizontal
        r.Spacing = 6
        r.VerticalContentAlignment = ef.VerticalAlignment.Center
        for c in ctrls:
            r.Items.Add(ef.StackLayoutItem(_label(c) if isinstance(c, str) else c))
        return r

    def _volet(self):
        lay = ef.DynamicLayout()
        lay.Spacing = ed.Size(4, 4)
        sel = self.selection
        if sel and sel[0] == "cable" and sel[1] < len(self.patch["cables"]):
            c = self.patch["cables"][sel[1]]
            noms = dict((m["id"], m.get("nom") or m["id"]) for m in self.patch["modules"])
            noms[P.OBJET] = "Objet"
            vers = libelle_cible(c["vers"][1], self.cibles) if c["vers"][0] == P.OBJET else c["vers"][1]
            retirer = ef.Button()
            retirer.Text = "Retirer le câble"

            def ret(s, e):
                del self.patch["cables"][sel[1]]
                self.choisir(None)
                self.change(False)
            retirer.Click += _sans_plantage(ret)
            lay.AddRow(self._ligne("Câble : %s.%s → %s.%s" % (noms.get(c["de"][0], c["de"][0]), c["de"][1],
                                                               noms.get(c["vers"][0], c["vers"][0]), vers),
                                   "Atténuverteur", self._num(c, "att", 0.05), retirer))
        elif sel and sel[0] == "module" and sel[1] == P.OBJET:
            self._volet_objet(lay)
        elif sel and sel[0] == "module":
            m = next((x for x in self.patch["modules"] if x["id"] == sel[1]), None)
            if m is not None:
                retirer = ef.Button()
                retirer.Text = "Retirer le module"

                def ret(s, e):
                    self.patch["modules"] = [x for x in self.patch["modules"] if x is not m]
                    self.patch["cables"] = [c for c in self.patch["cables"]
                                            if c["de"][0] != m["id"] and c["vers"][0] != m["id"]]
                    self.choisir(None)
                    self.change(False)
                retirer.Click += _sans_plantage(ret)
                lay.AddRow(self._ligne(P.TYPES[m["type"]][0], self._texte(m, "nom", 140), retirer))
                params = m.setdefault("params", {})
                ctrls = []
                for n in sorted(P.TYPES[m["type"]][1]):
                    d = P.TYPES[m["type"]][1][n]
                    if n in P.TEXTES:
                        lay.AddRow(self._ligne(n, self._texte(params, n, 320)))
                    elif n in ("bipolaire", "douce"):
                        ctrls.append(self._case(params, n, n))
                    else:
                        ctrls.extend([n, self._num(params, n, 0.1 if isinstance(d, float) else 1.0, 64,
                                                   isinstance(d, int) and not isinstance(d, bool))])
                for k in range(0, len(ctrls), 8):
                    lay.AddRow(self._ligne(*ctrls[k:k + 8]))
        else:
            lay.AddRow(_label("Rien de sélectionné. Le module Objet (à droite) reçoit les câbles vers l'objet : "
                              "cliquez-le pour y ajouter une prise.", petit=True))
        lay.Add(None)
        self.volet.Content = lay

    def _volet_objet(self, lay):
        options = []
        for r, lab, params in self.cibles:
            for c in list(params) + [(P.COULEUR, "Couleur")]:
                n, l = c[0], c[1]
                options.append(("%s/%s" % (r, n), "%s · %s" % (lab, l)))
        dd = ef.DropDown()
        for _p, l in options:
            dd.Items.Add(l)
        if options:
            dd.SelectedIndex = 0
        b = ef.Button()
        b.Text = "Ajouter la prise"

        def ajouter(s, e):
            if 0 <= dd.SelectedIndex < len(options):
                self.patch["cibles"].setdefault(options[dd.SelectedIndex][0], {})
                self._volet()
                self.change(False)
        b.Click += _sans_plantage(ajouter)
        lay.AddRow(self._ligne("Objet : prise", dd, b))
        for port in _ports_objet(self.patch):
            reg = self.patch["cibles"].setdefault(port, {})
            ctrls = [libelle_cible(port, self.cibles)]
            if port.endswith("/" + P.COULEUR):
                for cle, lab in (("couleur_a", "de"), ("couleur_b", "à")):
                    cp = ef.ColorPicker()
                    rgb = reg.get(cle) or ([40, 110, 200] if cle == "couleur_a" else [230, 150, 40])
                    reg[cle] = rgb
                    cp.Value = ed.Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))

                    def h(s, e, cp=cp, cle=cle, reg=reg):
                        col = cp.Value
                        reg[cle] = [int(col.R * 255), int(col.G * 255), int(col.B * 255)]
                        self.change(False)
                    cp.ValueChanged += _sans_plantage(h)
                    ctrls += [lab, cp]
            else:
                ctrls += ["min", self._texte(reg, "min", 50), "max", self._texte(reg, "max", 50),
                          "arrondi", self._num(reg, "pas", 0.05, 60), self._case(reg, "remplacer", "remplacer")]
            lay.AddRow(self._ligne(*ctrls))
