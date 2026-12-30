# -*- coding: utf-8 -*-
"""Fenêtre d'options de l'outil Fenêtre (gdl_fenetre_courbe) : formes prêtes en images, élévation dont chaque compartiment se règle d'un clic,
découpage, mur courbe, matières. Ce qui ne peut pas s'ouvrir est grisé dans le menu, avec sa raison."""
from __future__ import division, print_function, absolute_import
import math
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_core as core
import gdl_fenetre
import gdl_habillage as H
import gdl_menuiserie as ancien
import fenetre_contour as C
import fenetre_formes as F
import fenetre_plan as W
import fenetre_mur as M

VERRE = ed.Color.FromArgb(214, 230, 238)
BOIS = ed.Color.FromArgb(244, 244, 242)
MUR = ed.Color.FromArgb(214, 208, 198)
TOLE = ed.Color.FromArgb(176, 180, 184)
OUVRANT = ed.Color.FromArgb(60, 130, 220)


def _tracer(g, plume, pts, X, Y, ferme=True):
    q = pts + pts[:1] if ferme else pts
    for a, b in zip(q, q[1:]):
        g.DrawLine(plume, float(X(a[0])), float(Y(a[1])), float(X(b[0])), float(Y(b[1])))


def _remplir(g, couleur, pts, X, Y):
    c = ed.GraphicsPath()
    q = pts + pts[:1]
    for i, (a, b) in enumerate(zip(q, q[1:])):
        c.AddLine(float(X(a[0])), float(Y(a[1])), float(X(b[0])), float(Y(b[1])))
    c.CloseFigure()
    g.FillPath(couleur, c)


def _clairseme(pts, n=90):
    return pts[::max(1, len(pts) // n)]


class Formes(ef.Drawable):
    """Les formes prêtes, et la courbe de l'utilisateur quand la fenêtre en vient ; un clic choisit."""
    COTE, ECART, PAR_LIGNE = 88, 10, 8

    def configurer(self, dlg, v):
        self.dlg, self.forme, self.signaler = dlg, v, None
        self.propre = dlg.values.get("contour") or ""
        self.choix = ([(M.COURBE, u"Votre courbe")] if self.propre else []) + F.FORMES
        self.dessins = {}
        self.Size = ed.Size(len(self.choix) * (self.COTE + self.ECART), self.COTE + 22)
        self.Paint += gdl_fenetre._sans_plantage(self._paint, True)
        self.MouseDown += gdl_fenetre._sans_plantage(self._clic)
        return self

    def valeur(self):
        return self.forme

    def definir(self, v):
        if v != self.forme:
            self.forme = v
            self.Invalidate()

    def _clic(self, sender, e):
        i = int(e.Location.X // (self.COTE + self.ECART))
        if 0 <= i < len(self.choix) and self.choix[i][0] != self.forme:
            self.forme = self.choix[i][0]
            self.Invalidate()
            if self.signaler is not None:
                self.signaler(None, None)

    def _dessin(self, code):
        if code not in self.dessins:
            b = C.orienter(C.decoder(self.propre)) if code == M.COURBE else F.prete(code, *M.TAILLES[code])
            self.dessins[code] = [_clairseme(C.points(q)) for q in [b] + C.decaler(b, 0.07)]
        return self.dessins[code]

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        police = ed.Fonts.Sans(9)
        for i, (code, lab) in enumerate(self.choix):
            x0, c, choisi = float(i * (self.COTE + self.ECART)), float(self.COTE), code == self.forme
            g.FillRectangle(gdl_fenetre.GRIS, x0, 0.0, c, c)
            g.DrawRectangle(ed.Pen(gdl_fenetre.ACCENT if choisi else ed.Color.FromArgb(205, 205, 205), 2.0 if choisi else 1.0), x0 + 1, 1.0, c - 2, c - 2)
            L = self._dessin(code)
            a, b = max(p[0] for p in L[0]) - min(p[0] for p in L[0]), max(p[1] for p in L[0])
            f = 0.72 * c / max(a, b)
            X, Y = (lambda x: x0 + c / 2 + f * x), (lambda y: c / 2 + f * (b / 2 - y))
            for pts in L:
                _tracer(g, ed.Pen(gdl_fenetre.ACCENT if choisi else gdl_fenetre.TRAIT, 1.4), pts, X, Y)
            g.DrawText(police, gdl_fenetre.ACCENT if choisi else gdl_fenetre.TRAIT, x0 + 2, c + 4, lab)


class Compartiments(ef.Drawable):
    """Élévation vue de l'intérieur. Un clic sur un compartiment ouvre la liste de ses ouvertures."""
    LARGE, HAUT = 440, 250

    def configurer(self, dlg, v):
        self.dlg, self.choix, self.signaler = dlg, dict(v or {}), None
        self.w, self.refus = None, u""
        self.Size = ed.Size(self.LARGE, self.HAUT)
        self.Paint += gdl_fenetre._sans_plantage(self._paint, True)
        self.MouseDown += gdl_fenetre._sans_plantage(self._clic)
        self.actualiser(dlg.values)
        return self

    def valeur(self):
        return dict(self.choix)

    def definir(self, v):
        self.choix = dict(v or {})

    def actualiser(self, vals):
        import gdl_fenetre_courbe as G
        try:
            self.w, self.refus = G.calcul(G.normaliser(vals))["fenetre"], u""
        except W.Refus as ex:
            self.w, self.refus = None, u"%s" % ex
        self.Invalidate()

    def _echelle(self):
        x0, y0, x1, y1 = C.boite(self.w["contour"])
        f = min((self.LARGE - 24) / (x1 - x0), (self.HAUT - 34) / (y1 - y0))
        return f, self.LARGE / 2 - f * (x0 + x1) / 2, (self.HAUT - 18) / 2 + f * (y0 + y1) / 2

    def sous(self, x, y):
        """Compartiment sous un point de l'image, ou None."""
        if self.w is None:
            return None
        f, a, b = self._echelle()
        p = ((x - a) / f, (b - y) / f)
        return next((q for q in self.w["compartiments"] if C.dedans(p, C.points(q["boucle"]))), None)

    def entrees(self, q):
        """[(code, libellé, permis)] du menu d'un compartiment."""
        actuel = self.choix.get(q["cle"], W.AUTO)
        out = [(W.AUTO, u"Au mieux (%s)" % W.NOMS[q["retenu"]].lower() if actuel == W.AUTO else u"Au mieux", True)]
        for t, nom in W.TYPES:
            r = q["possibles"][t]
            out.append((t, nom if r is None else u"%s : %s" % (nom, r), r is None))
        return [(t, (u"✓ " if t == actuel else u"    ") + n, ok) for t, n, ok in out]

    def choisir(self, cle, t):
        if t == W.AUTO:
            self.choix.pop(cle, None)
        else:
            self.choix[cle] = t
        if self.signaler is not None:
            self.signaler(None, None)

    def _clic(self, sender, e):
        q = self.sous(e.Location.X, e.Location.Y)
        if q is None:
            return
        gdl_fenetre._lacher_saisie(self)
        self.menu = ef.ContextMenu()          # gardé : le menu ne doit pas être libéré avant le clic
        for t, nom, ok in self.entrees(q):
            it = ef.ButtonMenuItem()
            it.Text, it.Enabled = nom, ok
            it.Click += gdl_fenetre._sans_plantage((lambda c, u: lambda s, ev: self.choisir(c, u))(q["cle"], t))
            self.menu.Items.Add(it)
        try:
            self.menu.Show(self)
        except Exception:                     # Mac : pas de menu si le clic ne vient pas de la souris (voir gdl_fenetre)
            import rhinoscriptsyntax as rs
            L = [(t, n.strip()) for t, n, ok in self.entrees(q) if ok]
            n = rs.ListBox([m for _t, m in L], u"Ouverture de ce compartiment", u"Fenêtre")
            for t, m in L:
                if m == n:
                    self.choisir(q["cle"], t)

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        police = ed.Fonts.Sans(9)
        if self.w is None:
            g.DrawText(police, gdl_fenetre.TRAIT, 4.0, 4.0, u"Pas de fenêtre avec ces réglages.")
            return
        f, a, b = self._echelle()
        X, Y = (lambda x: a + f * x), (lambda y: b - f * y)
        fin, trait = ed.Pen(gdl_fenetre.TRAIT, 0.7), ed.Pen(gdl_fenetre.TRAIT, 1.4)
        c = _clairseme(C.points(self.w["contour"]), 200)
        _remplir(g, BOIS, c, X, Y)
        for q in self.w["compartiments"]:
            pts = _clairseme(C.points(q["boucle"]), 150)
            _tracer(g, fin, pts, X, Y)
        for p in self.w["pieces"]:
            if p["role"] == "vitrage":
                _remplir(g, VERRE, _clairseme(C.points(p["contour"]), 150), X, Y)
            if p["role"] in ("vitrage", "ouvrant", "battement"):
                _tracer(g, fin, _clairseme(C.points(p["contour"]), 150), X, Y)
        for p in self.w["pieces"]:
            if p["role"] in ("poignee", "paumelle"):
                _remplir(g, gdl_fenetre.TRAIT, C.points(p["contour"]), X, Y)
        _tracer(g, trait, c, X, Y)
        for pts, genre in self.w["traits"]:
            _tracer(g, ed.Pen(OUVRANT, 1.2 if genre == "ouverture" else 0.8), pts, X, Y, False)
        g.DrawText(police, gdl_fenetre.TRAIT, 4.0, float(self.HAUT - 17), u"Vue de l'intérieur. Cliquer un compartiment pour le changer.")


class Sens(ef.Drawable):
    """Coupe en plan à mi-hauteur : le mur, la menuiserie, la face qui porte la courbe, le côté pièce et le côté rue. Un bouton retourne la menuiserie."""
    LARGE, HAUT, BOUTON = 440, 132, (330, 48, 106, 32)

    def configurer(self, dlg, v):
        self.dlg, self.retourne, self.signaler, self.plan = dlg, bool(v), None, None
        self.Size = ed.Size(self.LARGE, self.HAUT)
        self.Paint += gdl_fenetre._sans_plantage(self._paint, True)
        self.MouseDown += gdl_fenetre._sans_plantage(self._clic)
        self.actualiser(dlg.values)
        return self

    def valeur(self):
        return self.retourne

    def definir(self, v):
        self.retourne = bool(v)

    def actualiser(self, vals):
        import gdl_fenetre_courbe as G
        try:
            self.plan = M.coupe(G.normaliser(vals))
        except W.Refus:
            self.plan = None
        self.Invalidate()

    def _clic(self, sender, e):
        x, y, l, h = self.BOUTON
        if x <= e.Location.X <= x + l and y <= e.Location.Y <= y + h:
            self.retourne = not self.retourne
            self.Invalidate()
            if self.signaler is not None:
                self.signaler(None, None)

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        police, large = ed.Fonts.Sans(9), self.BOUTON[0] - 16
        poignee = self.plan is not None and any(r == "poignee" for r, _c in self.plan["pieces"])
        for y, dedans in ((1.0, self.retourne), (float(self.HAUT - 16), not self.retourne)):
            g.DrawText(police, OUVRANT if dedans else gdl_fenetre.TRAIT, 4.0, y, (u"INTÉRIEUR, côté poignée" if poignee else u"INTÉRIEUR") if dedans else u"EXTÉRIEUR")
        if self.plan is not None:
            p = self.plan
            tous = [q for c in p["mur"] for q in c]
            x0, x1 = min(q[0] for q in tous), max(q[0] for q in tous)
            y0, y1 = [f([q[1] for q in tous] + [q[1] for _r, c in p["pieces"] for q in c]) for f in (min, max)]
            f = min(large / (x1 - x0), (self.HAUT - 44) / (y1 - y0))
            a, b = 4 + large / 2 - f * (x0 + x1) / 2, self.HAUT / 2 + f * (y0 + y1) / 2
            X, Y = (lambda x: a + f * x), (lambda y: b - f * y)
            for c in p["mur"]:
                _remplir(g, MUR, c, X, Y)
                _tracer(g, ed.Pen(gdl_fenetre.TRAIT, 0.7), c, X, Y)
            for role, c in p["pieces"]:
                _remplir(g, {"vitrage": VERRE, "bavette": TOLE, "poignee": gdl_fenetre.TRAIT, "paumelle": gdl_fenetre.TRAIT}.get(role, BOIS), c, X, Y)
                _tracer(g, ed.Pen(gdl_fenetre.TRAIT, 0.7), c, X, Y)
            _tracer(g, ed.Pen(gdl_fenetre.ACCENT, 2.0), p["courbe"], X, Y, False)
        x, y, l, h = [float(q) for q in self.BOUTON]
        g.FillRectangle(gdl_fenetre.GRIS, x, y, l, h)
        g.DrawRectangle(ed.Pen(gdl_fenetre.ACCENT, 1.4), x, y, l, h)
        for u, s in ((x + 13, 1), (x + 20, -1)):                  # deux flèches, l'une vers le haut, l'autre vers le bas
            haut, bas = y + h / 2 - 8 * s, y + h / 2 + 8 * s
            for q in ((u, bas), (u - 3, haut + 4 * s), (u + 3, haut + 4 * s)):
                g.DrawLine(ed.Pen(gdl_fenetre.ACCENT, 1.4), u, haut, q[0], q[1])
        g.DrawText(police, gdl_fenetre.ACCENT, x + 30, y + 9, u"Retourner")


def _widget(nom, libelle, classe):
    p = core.P(nom, libelle, "widget", M.DEFAUTS[nom], options=lambda dlg, p, v: classe().configurer(dlg, v))
    p.pleine_ligne = True
    return p


def _matiere(nom, libelle):
    import gdl_fenetre_courbe as G
    p = core.P(nom, libelle, "widget", M.DEFAUTS[nom], options=lambda dlg, p, v: ancien.Pastilles().configurer(dlg, v, G.MATIERES[nom]))
    p.pleine_ligne = True
    return p


def champs():
    D, P = M.DEFAUTS, core.P
    general = [_widget("forme", u"Forme", Formes)]
    general[0].choix_script = list(F.FORMES)
    ouvrants = [
        _widget("choix", u"Ouvertures", Compartiments),
        _widget("retourne", u"Sens de la fenêtre, en plan (en bleu : la face où elle est dessinée)", Sens),
        P("decoupage", u"Découpage", "choice", D["decoupage"], options=W.DECOUPAGES),
        P("vantaux", u"Nombre de vantaux", "choice", D["vantaux"], options=[(i, "%d" % i) for i in range(1, 7)]),
        P("montants_fixes", u"Montant fixe entre deux battants", "bool", D["montants_fixes"]),
        P("traverses", u"Hauteurs des traverses (m, ex. 0,90 ; 2,10)", "string", D["traverses"]),
    ]
    dimensions = [
        P("l", u"Largeur", "length", D["l"], 0.25, 12.0),
        P("h", u"Hauteur", "length", D["h"], 0.25, 8.0),
        P("allege", u"Allège", "length", 0.9, 0.0, 50.0),
        P("cadre", u"Largeur du cadre", "length", D["cadre"], 0.03, 0.20),
        P("bavette", u"Bavette (appui extérieur en tôle)", "bool", D["bavette"]),
        P("debord", u"Débord de la bavette", "length", D["debord"], 0.015, 0.15),
        P("retrait", u"Retrait depuis la face dessinée", "length", D["retrait"], 0.0, 1.5),
    ]
    courbe = [
        P("chassis", u"Châssis", "choice", D["chassis"], options=M.CHASSIS),
        P("percement", u"Parois de la baie", "choice", D["percement"], options=M.PERCEMENTS),
    ]
    matieres = [_matiere("mat_vitrage", u"Vitrage"), _matiere("mat_cadre", u"Cadre (dormant et ouvrants)"), _matiere("mat_appui", u"Bavette")]
    return general, [(u"Ouvrants", ouvrants), (u"Dimensions", dimensions), (u"Mur courbe", courbe), (u"Matières", matieres)]


def contraindre(vals, changed=""):
    import gdl_fenetre_courbe as G
    if changed == "forme" and vals.get("forme") in M.TAILLES:
        l, h = M.TAILLES[vals["forme"]]
        vals = dict(vals, l=l, h=h)
    if changed == "h" and vals.get("forme") in F.RONDES:
        vals = dict(vals, l=vals["h"])
    if changed in ("forme", "decoupage", "vantaux", "traverses"):      # d'autres compartiments : les choix faits ne les désignent plus
        vals = dict(vals, choix={})
    r = G.normaliser(vals)
    if changed == "retourne":
        r["choix"] = M.retourner_choix(dict(r, retourne=not r["retourne"]), r)
    if r["forme"] != M.COURBE and vals.get("contour"):
        r["contour"] = vals["contour"]          # pour pouvoir revenir à sa courbe avant de valider
    r["allege"] = max(0.0, float(vals.get("allege", 0.9)))
    if r["forme"] != M.COURBE:
        r["au_sol"] = r["allege"] < M.SOUS_LE_PIED
    return r


def _sans_effet(v):
    out = set()
    if v["decoupage"] != "grille":
        out |= set(("vantaux", "montants_fixes", "traverses"))
    elif int(v["vantaux"]) < 2:
        out.add("montants_fixes")
    if not M.a_bavette(M.normaliser(v)):
        out |= set(("bavette", "debord", "mat_appui"))
    elif not v["bavette"]:
        out |= set(("debord", "mat_appui"))
    if v["forme"] == M.COURBE:
        out |= set(("l", "h", "allege"))
    elif v["forme"] in F.RONDES:
        out.add("h")
    if not v.get("guide"):
        out |= set(("chassis", "percement"))
    elif v["chassis"] == "suit":
        out |= set(("percement",))
    return out


def _controle(v):
    import gdl_fenetre_courbe as G
    vide = {"points": [], "jauges": []}
    try:
        r = G.calcul(G.normaliser(v))
    except W.Refus as ex:
        return dict(vide, etat=H.IMPOSSIBLE, titre=u"Fenêtre impossible", texte=_phrase(u"%s" % ex))
    w = r["fenetre"]
    ouvre = [q for q in w["compartiments"] if q["retenu"] != W.FIXE]
    texte = [_phrase(w["solution"])] + [_phrase(t) for t in w["notes"] + r["constats"]]
    vus = set()
    for q in w["compartiments"]:
        if ouvre and q["raison"] and q["raison"] not in vus:
            vus.add(q["raison"])
            texte.append(u"Fixe : %s." % q["raison"])
    return dict(vide, etat=H.CONSEIL if w["notes"] or r["constats"] else H.OK if ouvre else H.NEUTRE,
                titre=u"%d ouvrant%s" % (len(ouvre), u"s" if len(ouvre) > 1 else u"") if ouvre else u"Fenêtre fixe", texte=u"\n".join(texte))


def _phrase(t):
    t = t[:1].upper() + t[1:]
    return t if t.endswith(u".") else t + u"."


def _croquis(d):
    """Petit dessin d'un découpage, dans la case de 66 x 52 des choix en images."""
    ovale = [(33 + 22 * math.cos(math.radians(a)), 26 - 23 * math.sin(math.radians(a))) for a in range(0, 360, 10)]
    out = [("f", ovale, "verre", None)]
    droites = {"grille": [((33, 3), (33, 49)), ((12, 18), (54, 18))],
               "inscrit_court": [((15, 11), (46, 11)), ((20, 41), (51, 41)), ((20, 11), (20, 45)), ((46, 7), (46, 41))],
               "inscrit": [((20, 7), (20, 45)), ((46, 7), (46, 45)), ((20, 12), (46, 12)), ((20, 40), (46, 40))]}
    out += [("l", list(q), "fil", None) for q in droites.get(d, [])]
    ouvre = {"auto": [], "aucun": [(33, 3), (55, 26), (33, 49)], "inscrit_court": [(46, 11), (20, 26), (46, 41)], "inscrit": [(46, 12), (20, 26), (46, 40)]}.get(d)
    if d == "auto":                        # une étoile : l'outil choisit
        out.append(("f", [(33 + r * math.sin(math.radians(45 * i)), 26 - r * math.cos(math.radians(45 * i))) for i, r in enumerate((13, 4) * 4)], "emprise", None))
    if ouvre:
        out.append(("l", ouvre, "verre", None))
    return out


COURTS = {"auto": u"Au mieux", "fixe": u"Fixe", "aucun": u"Un seul ouvrant", "grille": u"Grille", "inscrit_court": u"Rectangle", "inscrit": u"Montants entiers"}


def habillage(_fiche):
    return {"images_dans": {"decoupage": [(d, COURTS[d], None, _croquis(d)) for d, _l in W.DECOUPAGES]}, "dessus": ("forme",), "sans_effet": _sans_effet, "controle": _controle,
            "onglets": [(u"Ouvrants", "fenetre", [("", ["choix", "retourne", "decoupage", "vantaux", "montants_fixes", "traverses"])]),
                        (u"Dimensions", "cotes", [("", ["l", "h", "allege"]), (u"Cadre", ["cadre", "retrait"]), (u"Bavette", ["bavette", "debord"])]),
                        (u"Mur courbe", "forme", [("", ["chassis", "percement"])]),
                        (u"Matières", "aspect", [("", ["mat_vitrage", "mat_cadre", "mat_appui"])])],
            "vides": {u"Mur courbe": u"Le mur est droit : rien à régler ici. Sur un mur courbe, on choisit un châssis plan ou cintré."}}
