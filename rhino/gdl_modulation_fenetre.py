# -*- coding: utf-8 -*-
"""Onglet « Modulation » des fenêtres d'options (voir docs/modulation.md et gdl_modulation).

Ajouté par gdl_core.ask_options à toutes les fenêtres. Un générateur déclare ce qui peut varier par
spec["modulation"] = cibles(vals) -> [(rôle, libellé du rôle, [(paramètre, libellé)])] ; sans cette
clé (objet seul), l'onglet explique que la modulation agit sur les éléments d'un générateur.

L'onglet est un seul paramètre « widget » (nom « modulation ») : sa valeur est le dict de
gdl_modulation (actif, modules, liens). Fichier à part de gdl_fenetre pour limiter les conflits
de fusion avec les branches qui en ont une copie.
"""
from __future__ import division, print_function, absolute_import
import math, json
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_core as core
import gdl_modulation as M

GRIS = ed.Color.FromArgb(246, 246, 244)
TRAIT = ed.Color.FromArgb(90, 90, 90)
ACCENT = ed.Color.FromArgb(40, 110, 200)
CLAIR = ed.Color.FromArgb(150, 150, 150)
PARAMS_TOUT_BLOC = [(M.COULEUR, "Couleur de l'élément")]
PAS = {"periodes": 0.5, "phase": 0.05, "largeur": 0.05, "echelle": 0.05, "x": 0.5, "y": 0.5, "z": 0.5,
       "rayon": 0.5, "profondeur": 0.05, "decalage": 0.05}  # incréments des champs numériques
HAUTEUR = 560  # hauteur de l'onglet Modulation (défile au-delà)


def _haut(c):
    """Bouton calé en haut de sa ligne (sinon il prend la hauteur du graphe voisin)."""
    s = ef.StackLayout()
    s.Items.Add(ef.StackLayoutItem(c))
    return s


def _sans_plantage(f):
    """Sous Python 3 (Rhino 8 et 9), une exception dans un gestionnaire Eto ferme Rhino."""
    def g(*a):
        try:
            return f(*a)
        except Exception:
            import traceback
            print(traceback.format_exc())
    return g


def _label(texte, gras=False, petit=False, gris=False):
    l = ef.Label()
    l.Text = texte
    if gras:
        l.Font = ed.Fonts.Sans(10, ed.FontStyle.Bold)
    elif petit:
        l.Font = ed.Fonts.Sans(8)
    if gris:
        l.TextColor = CLAIR
    l.VerticalAlignment = ef.VerticalAlignment.Center
    return l


def _fmt(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


# Réglages de chaque type de module : (clé, libellé, genre, options, avancé)
CHAMPS = {
    "lfo": [("forme", "Forme", "choice", M.FORMES, False), ("periodes", "Périodes", "real", None, False),
            ("axe", "", "choice", M.AXES, False),
            ("bipolaire", "Autour de zéro (−1 à 1)", "bool", None, True), ("phase", "Déphasage (période)", "real", None, True),
            ("largeur", "Carré : part haute (0 à 1)", "real", None, True), ("graine", "Aléatoire : tirage n°", "int", None, True)],
    "courbe": [("points", "Points u:valeur", "string", None, False), ("axe", "", "choice", M.AXES, False),
               ("bipolaire", "Autour de zéro (−1 à 1)", "bool", None, True)],
    "bruit": [("echelle", "Taille des taches (0 à 1)", "real", None, False), ("graine", "Tirage n°", "int", None, False),
              ("bipolaire", "Autour de zéro (−1 à 1)", "bool", None, True), ("octaves", "Détails (octaves)", "int", None, True)],
    "attracteur": [("x", "x (m)", "real", None, False), ("y", "y (m)", "real", None, False),
                   ("rayon", "Rayon (m)", "real", None, False),
                   ("z", "z (m)", "real", None, True), ("douce", "Décroissance douce", "bool", None, True),
                   ("inverser", "Inverser (loin du point : 1)", "bool", None, True),
                   ("bipolaire", "Autour de zéro (−1 à 1)", "bool", None, True)],
    "rampe": [("rampe", "Rampe", "choice", M.RAMPES, False), ("bipolaire", "Autour de zéro (−1 à 1)", "bool", None, True)],
    "pas": [("valeurs", "Valeurs (répétées)", "string", None, False), ("axe", "", "choice", [("u", "élément par élément"), ("v", "rangée par rangée")], False)],
    "formule": [("expression", "f(u, v) =", "string", None, False)],
}
AIDE_FORMULE = "u, v (0 à 1), i, j (numéros), x, y, z (m) ; cos, sin, sqrt, pi, abs, min, max…"


def _deux_d(m):
    """Le module dépend-il de v (dessin en carte plutôt qu'en courbe) ?"""
    t = m.get("type")
    if t == "bruit" or t == "attracteur":
        return True
    if t == "rampe":
        return m.get("rampe") != "u" and m.get("rampe") != "1-u"
    if t == "formule":
        return "v" in (m.get("expression") or "")
    return m.get("axe") == "v"


# ----------------------------------------------------------------------------
# Petits graphes
# ----------------------------------------------------------------------------
class Graphe(ef.Drawable):
    """Graphe d'une fonction de (u, v) : courbe selon u, ou carte en niveaux de gris selon u et v,
    ou dégradé de couleurs. calcul() -> ("courbe", [y…]) | ("carte", [[y…]…]) | ("couleurs", [[r,g,b]…])."""
    def configurer(self, calcul, largeur=150, hauteur=46):
        self.calcul = calcul
        self.Size = ed.Size(largeur, hauteur)
        self.Paint += _sans_plantage(self._paint)
        return self

    def _paint(self, sender, e):
        g = e.Graphics
        w, h = self.Width, self.Height
        g.FillRectangle(GRIS, 0, 0, w, h)
        police = ed.Fonts.Sans(7)
        try:
            genre, data = self.calcul()
        except Exception as ex:
            g.DrawText(police, TRAIT, 4, h / 2 - 5, "erreur : %s" % ex)
            return
        if not data:
            return
        if genre == "couleurs":
            n = len(data)
            for k, c in enumerate(data):
                g.FillRectangle(ed.Color.FromArgb(int(c[0]), int(c[1]), int(c[2])),
                                w * k / float(n), 0, w / float(n) + 1, h)
            return
        if genre == "carte":
            vs = [y for ligne in data for y in ligne]
            lo, hi = min(vs), max(vs)
            ny, nx = len(data), len(data[0])
            for b, ligne in enumerate(data):
                for a, y in enumerate(ligne):
                    t = 0.5 if hi - lo < 1e-12 else (y - lo) / (hi - lo)
                    c = int(235 - 190 * t)
                    g.FillRectangle(ed.Color.FromArgb(c, c, min(255, c + 15)),
                                    w * a / float(nx), h - h * (b + 1) / float(ny), w / float(nx) + 1, h / float(ny) + 1)
            g.DrawText(police, TRAIT, 2, h - 11, "u →")
            g.DrawText(police, TRAIT, 2, 1, "v ↑")
            return
        lo, hi = min(data + [0.0]), max(data + [0.0])
        if hi - lo < 1e-12:
            hi = lo + 1.0
        mg = 26
        X = lambda k: mg + (w - mg - 4) * k / float(len(data) - 1)
        Y = lambda y: h - 6 - (h - 12) * (y - lo) / (hi - lo)
        g.AntiAlias = True
        g.DrawLine(ed.Pen(ed.Color.FromArgb(200, 200, 200), 1.0), mg, Y(0.0), w - 4, Y(0.0))
        pen = ed.Pen(ACCENT, 1.5)
        for k in range(len(data) - 1):
            g.DrawLine(pen, X(k), Y(data[k]), X(k + 1), Y(data[k + 1]))
        g.DrawText(police, TRAIT, 1, 1, _fmt(hi))
        g.DrawText(police, TRAIT, 1, h - 11, _fmt(lo))


def _courbe_module(m, n=60):
    if _deux_d(m):
        return "carte", [[M.source(m, a / 23.0, b / 7.0, a, b, None) for a in range(24)] for b in range(8)]
    return "courbe", [M.source(m, k / float(n), 0.0, k, 0, None) for k in range(n + 1)]


# ----------------------------------------------------------------------------
# Éditeur
# ----------------------------------------------------------------------------
class EditeurModulation(ef.Panel):
    # IronPython : pas d'argument au constructeur d'un contrôle Eto dérivé -> configurer()
    def configurer(self, v, cibles):
        self.mod = _lire(v)
        self.cibles_de = cibles
        self.cibles = []
        self.signaler = None
        self.graphes = []
        self._construire()
        return self

    # -- interface du widget (voir gdl_fenetre)
    def valeur(self):
        return json.loads(json.dumps(self.mod))

    def definir(self, v):
        nv = _lire(v)
        if json.dumps(nv, sort_keys=True) != json.dumps(self.mod, sort_keys=True):
            self.mod = nv
            self._construire()

    def actualiser(self, vals):
        try:
            c = self.cibles_de(vals) or []
        except Exception as ex:
            print("modulation, cibles : %s" % ex)
            c = []
        if c != self.cibles:
            self.cibles = c
            self._construire()

    # -- changements
    def _change(self, reconstruire=False):
        if reconstruire:
            self._construire()
        else:
            for gr in self.graphes:
                gr.Invalidate()
        if self.signaler is not None:
            self.signaler(None, None)

    def _vers_patch(self):
        """Liste -> patch (gdl_patch) ; la liste est gardée pour « Revenir à la liste »."""
        import gdl_patch
        liste = json.loads(json.dumps(self.mod))
        self.mod = gdl_patch.depuis_v1(liste)
        self.mod["actif"] = 1
        self.mod["liste"] = liste
        self._change(True)

    def _vers_liste(self):
        """Patch -> la liste d'avant le passage en patch (les changements du patch sont perdus)."""
        liste = self.mod.get("liste") if isinstance(self.mod, dict) else None
        self.mod = M.lire(liste)
        self.mod["actif"] = 1
        self._change(True)

    def _modules_nommes(self):
        return [m.get("nom") for m in self.mod["modules"]]

    # -- construction
    def _construire(self):
        self.graphes = []
        lay = ef.DynamicLayout()
        lay.Spacing = ed.Size(6, 6)
        lay.Padding = ed.Padding(2)

        actif = ef.CheckBox()
        actif.Text = "Activer la modulation"
        actif.Checked = bool(self.mod["actif"])

        def bascule(s, e):
            self.mod["actif"] = 1 if actif.Checked else 0
            self._change(True)
        actif.CheckedChanged += _sans_plantage(bascule)
        lay.AddRow(actif)
        lay.AddRow(_label("Des modules font varier les paramètres des éléments répétés selon leur place :\n"
                          "u le long du tracé ou de la trame, v sur la hauteur de la trame (0 à 1).",
                          petit=True, gris=True))
        if self.mod["actif"] and _est_patch(self.mod):
            import gdl_patch_fenetre as PF
            lay.AddRow(PF.EditeurPatch().configurer(self.mod, self.cibles, self._change, self._vers_liste))
        elif self.mod["actif"]:
            essai = ef.Button()
            essai.Text = "Essayer la vue patch (à la VCV Rack)"
            essai.Click += _sans_plantage(lambda s, e: self._vers_patch())
            lay.AddRow(essai)
            lay.AddRow(self._section_modules())
            lay.AddRow(self._section_liens())
        lay.Add(None)
        # la fenêtre d'options n'est pas redimensionnable et s'agrandit à la taille de l'onglet le plus
        # grand : avec plusieurs modules, elle dépassait l'écran -> zone défilante de hauteur fixe
        zone = ef.Scrollable()
        zone.Content = lay
        zone.ExpandContentWidth = True
        for nom in ("None", "None_"):  # « None » : nom réservé en Python 3 (pythonnet)
            if hasattr(ef.BorderType, nom):
                zone.Border = getattr(ef.BorderType, nom)
                break
        zone.Size = ed.Size(900, HAUTEUR)
        self.Content = zone

    def _section_modules(self):
        t = ef.DynamicLayout()
        t.Spacing = ed.Size(6, 4)
        ajout = ef.DropDown()
        ajout.Items.Add("Ajouter un module…")
        for _typ, lab in M.TYPES:
            ajout.Items.Add(lab)
        ajout.SelectedIndex = 0

        def ajouter(s, e):
            i = ajout.SelectedIndex
            if i <= 0:
                return
            m = M.nouveau_module(M.TYPES[i - 1][0], self.mod["modules"])
            self.mod["modules"].append(m)
            if not self.mod["liens"] and self.cibles:  # premier module : un branchement prêt à régler
                role, _lr, params = self.cibles[0]
                self.mod["liens"].append(M.nouveau_lien(m["nom"], role, params[0][0] if params else "echelle_z"))
            self._change(True)
        ajout.SelectedIndexChanged += _sans_plantage(ajouter)
        t.AddSeparateRow(_label("Modules", gras=True), None, ajout)
        if not self.mod["modules"]:
            t.AddRow(_label("Aucun module : ajoutez un LFO, une courbe, un bruit…", petit=True, gris=True))
        for m in self.mod["modules"]:
            t.AddRow(self._carte_module(m))
        return t

    def _champ(self, d, cle, genre, options, defaut=None):
        """Contrôle lié à d[cle], qui appelle _change à chaque modification."""
        v = d.get(cle, defaut)
        if genre == "choice":
            c = ef.DropDown()
            idx = 0
            for k, (val, lab) in enumerate(options):
                c.Items.Add(lab)
                if val == v:
                    idx = k
            c.SelectedIndex = idx

            def h(s, e, c=c):
                d[cle] = options[c.SelectedIndex][0]
                self._change(cle in ("rampe", "axe", "type", "module", "role", "param"))
            c.SelectedIndexChanged += _sans_plantage(h)
            return c
        if genre == "bool":
            c = ef.CheckBox()
            c.Checked = bool(v)

            def h(s, e, c=c):
                d[cle] = 1 if c.Checked else 0
                self._change()
            c.CheckedChanged += _sans_plantage(h)
            return c
        if genre in ("real", "int"):
            c = ef.NumericStepper()
            c.DecimalPlaces = 0 if genre == "int" else 2
            c.Increment = 1.0 if genre == "int" else PAS.get(cle, 0.1)
            c.Value = float(v or 0.0)
            c.Width = 70

            def h(s, e, c=c):
                d[cle] = int(c.Value) if genre == "int" else float(c.Value)
                self._change()
            c.ValueChanged += _sans_plantage(h)
            return c
        if genre == "borne":  # nombre ou vide (pas de borne)
            c = ef.TextBox()
            c.Text = "" if v in (None, "") else _fmt(float(v))
            c.Width = 60
            c.PlaceholderText = "aucune"

            def h(s, e, c=c):
                try:
                    d[cle] = float(c.Text.replace(",", ".")) if c.Text.strip() else None
                except ValueError:
                    return
                self._change()
            c.TextChanged += _sans_plantage(h)
            return c
        if genre == "color":
            c = ef.ColorPicker()
            rgb = v or [128, 128, 128]
            c.Value = ed.Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))

            def h(s, e, c=c):
                col = c.Value
                d[cle] = [int(col.R * 255), int(col.G * 255), int(col.B * 255)]
                self._change()
            c.ValueChanged += _sans_plantage(h)
            return c
        c = ef.TextBox()
        c.Text = "" if v is None else str(v)
        c.Width = 240 if cle == "expression" else 150

        def h(s, e, c=c):
            d[cle] = c.Text
            self._change()
        c.TextChanged += _sans_plantage(h)
        return c

    def _rangee(self, d, champs):
        """Champs (libellé, contrôle) sur une ligne."""
        r = ef.StackLayout()
        r.Orientation = ef.Orientation.Horizontal
        r.Spacing = 6
        r.VerticalContentAlignment = ef.VerticalAlignment.Center
        for cle, lab, genre, options, _av in champs:
            if lab and genre != "bool":
                r.Items.Add(ef.StackLayoutItem(_label(lab)))
            c = self._champ(d, cle, genre, options)
            if genre == "bool":
                c.Text = lab
            r.Items.Add(ef.StackLayoutItem(c))
        return r

    def _carte_module(self, m):
        boite = ef.GroupBox()
        t = ef.DynamicLayout()
        t.Spacing = ed.Size(6, 4)
        t.Padding = ed.Padding(4)
        typ = ef.DropDown()
        idx = 0
        for k, (val, lab) in enumerate(M.TYPES):
            typ.Items.Add(lab)
            if val == m.get("type"):
                idx = k
        typ.SelectedIndex = idx

        def changer(s, e):
            nv = M.changer_type(m, M.TYPES[typ.SelectedIndex][0])
            m.clear()
            m.update(nv)
            self._change(True)
        typ.SelectedIndexChanged += _sans_plantage(changer)
        suppr = ef.Button()
        suppr.Text = "Retirer"

        def retirer(s, e):
            self.mod["modules"] = [x for x in self.mod["modules"] if x is not m]
            self.mod["liens"] = [l for l in self.mod["liens"] if l.get("module") != m.get("nom")]
            self._change(True)
        suppr.Click += _sans_plantage(retirer)
        gr = Graphe().configurer(lambda m=m: _courbe_module(m))
        self.graphes.append(gr)
        t.AddSeparateRow(_label(m.get("nom") or "", gras=True), typ, None, gr, _haut(suppr))
        champs = CHAMPS.get(m.get("type"), [])
        base = [c for c in champs if not c[4]]
        plus = [c for c in champs if c[4]]
        if base:
            t.AddRow(self._rangee(m, base))
        if m.get("type") == "formule":
            t.AddRow(_label(AIDE_FORMULE, petit=True, gris=True))
        if plus:
            ex = ef.Expander()
            ex.Header = _label("Réglages avancés", petit=True)
            ex.Expanded = False
            ex.Content = self._rangee(m, plus)
            t.AddRow(ex)
        boite.Content = t
        return boite

    def _section_liens(self):
        t = ef.DynamicLayout()
        t.Spacing = ed.Size(6, 4)
        btn = ef.Button()
        btn.Text = "Brancher un module"
        btn.Enabled = bool(self.mod["modules"])

        def brancher(s, e):
            role, params = "", [("echelle_z", "")]
            if self.cibles:
                role, _lr, params = self.cibles[0]
            self.mod["liens"].append(M.nouveau_lien(self.mod["modules"][0]["nom"], role,
                                                    params[0][0] if params else "echelle_z"))
            self._change(True)
        btn.Click += _sans_plantage(brancher)
        t.AddSeparateRow(_label("Branchements", gras=True), None, btn)
        if not self.cibles:
            t.AddRow(_label("Cet objet n'a pas d'élément répété à faire varier.", petit=True, gris=True))
        for l in self.mod["liens"]:
            t.AddRow(self._carte_lien(l))
        return t

    def _params_du_role(self, role):
        for r, _lab, params in self.cibles:
            if r == role:
                return list(params) + PARAMS_TOUT_BLOC
        return list(core_transformations()) + PARAMS_TOUT_BLOC

    def _carte_lien(self, l):
        boite = ef.GroupBox()
        t = ef.DynamicLayout()
        t.Spacing = ed.Size(6, 4)
        t.Padding = ed.Padding(4)
        mods = [(n, n) for n in self._modules_nommes()]
        roles = [(r, lab) for r, lab, _p in self.cibles] + [("", "Tous les éléments")]
        params = self._params_du_role(l.get("role"))
        if l.get("param") not in [p for p, _lab in params]:
            params = params + [(l.get("param"), "%s (autre)" % l.get("param"))]
        suppr = ef.Button()
        suppr.Text = "Retirer"

        def retirer(s, e):
            self.mod["liens"] = [x for x in self.mod["liens"] if x is not l]
            self._change(True)
        suppr.Click += _sans_plantage(retirer)
        haut = ef.StackLayout()
        haut.Orientation = ef.Orientation.Horizontal
        haut.Spacing = 6
        haut.VerticalContentAlignment = ef.VerticalAlignment.Center
        cm, cr, cp = (self._champ(l, "module", "choice", mods), self._champ(l, "role", "choice", roles),
                      self._champ(l, "param", "choice", params))
        cm.Width, cr.Width, cp.Width = 110, 130, 250  # sinon la liste prend la largeur du plus long nom GDL
        for c in (cm, _label("→"), cr, cp):
            haut.Items.Add(ef.StackLayoutItem(c))
        gr = Graphe().configurer(lambda l=l: self._courbe_lien(l), 150, 40)
        self.graphes.append(gr)
        t.AddSeparateRow(haut, None, gr, _haut(suppr))
        if l.get("param") == M.COULEUR:
            t.AddRow(self._rangee(l, [("couleur_a", "De", "color", None, False), ("couleur_b", "à", "color", None, False),
                                      ("profondeur", "Profondeur", "real", None, False),
                                      ("decalage", "Décalage", "real", None, False)]))
        else:
            t.AddRow(self._rangee(l, [("profondeur", "Profondeur", "real", None, False),
                                      ("decalage", "Décalage", "real", None, False)]))
            ex = ef.Expander()
            ex.Header = _label("Réglages avancés", petit=True)
            ex.Expanded = False
            ex.Content = self._rangee(l, [("min", "Min.", "borne", None, True), ("max", "Max.", "borne", None, True),
                                          ("pas", "Arrondi", "real", None, True),
                                          ("remplacer", "Remplacer la valeur (au lieu d'ajouter)", "bool", None, True)])
            t.AddRow(ex)
        boite.Content = t
        return boite

    def _courbe_lien(self, l):
        """Apport du branchement le long de u (v au milieu), ou dégradé de couleur."""
        m = dict((x.get("nom"), x) for x in self.mod["modules"]).get(l.get("module"))
        if m is None:
            return "courbe", []
        mod = {"actif": 1, "modules": [m], "liens": [dict(l, remplacer=1, min=None, max=None) if l.get("param") != M.COULEUR else l]}
        n = 40
        if l.get("param") == M.COULEUR:
            return "couleurs", [M.appliquer(mod, l.get("role"), {}, k / float(n), 0.5, k, 0)[M.COULEUR] for k in range(n + 1)]
        out = []
        for k in range(n + 1):
            x = M.appliquer(mod, l.get("role"), {}, k / float(n), 0.5, k, 0)[l["param"]]
            out.append(M._borne(x, l) if not l.get("remplacer") else x)
        return "courbe", out


def _est_patch(v):
    return isinstance(v, dict) and v.get("version") == 2


def _lire(v):
    """Réglage de l'onglet : patch (version 2) ou liste (première version)."""
    if isinstance(v, (str, type(u""))):
        try:
            v = json.loads(v) if v.strip() else None
        except ValueError:
            v = None
    if _est_patch(v):
        import gdl_patch
        return gdl_patch.lire(v)
    return M.lire(v)


def core_transformations():
    import gdl_repartition as R
    return R.TRANSFORMATIONS


def onglet(spec):
    """(titre, [P]) de l'onglet Modulation pour la fenêtre de spec."""
    cibles = spec.get("modulation")
    if cibles is None:
        p = core.P("__modulation_info", "", "widget", None, options=lambda dlg, p, v: _Info().configurer())
    else:
        p = core.P("modulation", "", "widget", M.vide(),
                   options=lambda dlg, p, v: EditeurModulation().configurer(v, cibles))
    p.pleine_ligne = True
    return ("Modulation", [p])


class _Info(ef.Panel):
    """Objet seul : la modulation agit sur les éléments répétés d'un générateur."""
    def configurer(self):
        self.signaler = None
        lay = ef.DynamicLayout()
        lay.Spacing = ed.Size(6, 6)
        lay.AddRow(_label("Modulation", gras=True))
        lay.AddRow(_label("La modulation fait varier les éléments répétés d'un générateur (garde-corps,\n"
                          "mur-rideau, dispositions, cuisine) selon leur place u et v.\n"
                          "Pour un objet seul, il n'y a rien à faire varier : posez-le comme élément\n"
                          "d'un générateur (« Choisir un bloc… », Objet Curiosity) et modulez-le là.",
                          gris=True))
        lay.Add(None)
        self.Content = lay
        return self

    def valeur(self):
        return None

    def definir(self, v):
        pass

    def actualiser(self, vals):
        pass
