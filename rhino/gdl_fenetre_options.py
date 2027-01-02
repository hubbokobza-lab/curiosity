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
import gdl_finitions as FI
import gdl_matieres
import gdl_teintes
import gdl_menuiserie as ancien
import outils_habillage
import fenetre_contour as C
import fenetre_formes as F
import fenetre_plan as W
import fenetre_mur as M
import fenetre_baie as B
import fenetre_petits_bois as PB

VERRE = ed.Color.FromArgb(214, 230, 238)
BOIS = ed.Color.FromArgb(244, 244, 242)
MUR = ed.Color.FromArgb(214, 208, 198)
TOLE = ed.Color.FromArgb(176, 180, 184)
OUVRANT = ed.Color.FromArgb(60, 130, 220)
PAROI = ed.Color.FromArgb(190, 160, 120)
ENCADRE = ed.Color.FromArgb(232, 214, 170)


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
        non = _impossibles(vals)
        for n in ("imposte", "allege_vitree"):                   # grisé quand la forme ne le porte pas ; la raison est sous le champ
            c = getattr(self.dlg, "ctrl", {}).get(n)
            if c is not None:
                c.Enabled = n not in non or float(vals.get(n) or 0) > 0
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
            if q["retenu"] == W.GUILLOTINE:                      # ce que le châssis monté laisse ouvert
                _remplir(g, gdl_fenetre.GRIS, pts, X, Y)
            _tracer(g, fin, pts, X, Y)
        for p in self.w["pieces"]:
            if p["role"] == "ouvrant" and p.get("chassis"):
                _remplir(g, BOIS, _clairseme(C.points(p["contour"]), 150), X, Y)
            if p["role"] == "vitrage":
                _remplir(g, VERRE, _clairseme(C.points(p["contour"]), 150), X, Y)
            if p["role"] in ("vitrage", "ouvrant", "battement") or p["role"] == "dormant" and p["compartiment"] in ("imposte", "allege"):
                _tracer(g, fin, _clairseme(C.points(p["contour"]), 150), X, Y)
        for p in self.w["pieces"]:
            if p["role"] == "petit_bois" and not p["rue"]:
                pts = _clairseme(C.points(p["contour"]), 60)
                _remplir(g, BOIS, pts, X, Y)
                _tracer(g, fin, pts, X, Y)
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
            reg = G.normaliser(vals)
            self.plan = M.coupe(reg, G.calcul(reg))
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
                _remplir(g, {"vitrage": VERRE, "bavette": TOLE, "paroi": PAROI, "encadrement": ENCADRE, "poignee": gdl_fenetre.TRAIT, "paumelle": gdl_fenetre.TRAIT}.get(role, BOIS), c, X, Y)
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
    p = core.P(nom, libelle, "choice", M.DEFAUTS[nom], options=[(c, lab) for c, lab, _rgb in G.MATIERES[nom]])
    return gdl_teintes.marquer(p, lambda c: G.couleur(nom, {nom: c}) if c in [q[0] for q in G.MATIERES[nom]] else None,
                               (FI.LIBRE, G.TEINTES[nom]) if nom in G.TEINTES else None)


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
        P("ouverture", u"Ouverture dessinée (%)", "real", D["ouverture"], 0.0, 100.0),
        P("rencontre", u"Hauteur de la traverse de rencontre (0 : au mieux)", "length", D["rencontre"], 0.0, 2.6),
        P("deux_chassis", u"Les deux châssis coulissent", "bool", D["deux_chassis"]),
    ]
    carreaux = [
        P("colonnes", u"Carreaux en largeur, par vantail", "int", D["colonnes"], 1, M.COMPTES["colonnes"]),
        P("rangs", u"Carreaux en hauteur, par vantail", "int", D["rangs"], 1, M.COMPTES["rangs"]),
        P("placement", u"Hauteur des rangs", "choice", D["placement"], options=PB.PLACEMENTS),
        P("rangs_suite", u"Hauteurs des rangs, du bas vers le haut (proportions, ex. 2 ; 1 ; 1)", "string", D["rangs_suite"]),
        P("petit_bois", u"Largeur des petits bois", "length", D["petit_bois"], 0.015, 0.10),
    ] + [P("%s_%s" % (q, n), lab, "int", 1, 1, M.COMPTES["%s_%s" % (q, n)]) for q in ("imposte", "allege") for n, lab in (("colonnes", u"Carreaux en largeur"), ("rangs", u"Carreaux en hauteur"))]
    dimensions = [
        P("l", u"Largeur", "length", D["l"], 0.25, 12.0),
        P("h", u"Hauteur", "length", D["h"], 0.25, 8.0),
        P("allege", u"Allège", "length", 0.9, 0.0, 50.0),
        P("imposte", u"Imposte vitrée, au-dessus", "length", D["imposte"], 0.0, 4.0),
        P("allege_vitree", u"Allège vitrée, au-dessous", "length", D["allege_vitree"], 0.0, 4.0),
        P("cadre", u"Largeur du cadre", "length", D["cadre"], 0.03, 0.20),
        P("retrait", u"Retrait depuis la face dessinée", "length", D["retrait"], 0.0, 1.5),
    ]
    autour = [
        P("angle_int", u"Embrasure intérieure (angle, °)", "real", D["angle_int"], 0.0, B.ANGLE_MAXI),
        P("angle_ext", u"Embrasure extérieure (angle, °)", "real", D["angle_ext"], 0.0, B.ANGLE_MAXI),
        P("appui_plat", u"Appui horizontal (le bas ne s'évase pas)", "bool", D["appui_plat"]),
        P("encadrement", u"Encadrement", "choice", D["encadrement"], options=M.ENCADREMENTS),
        P("enc_place", u"Place de l'encadrement", "choice", D["enc_place"], options=M.PLACES),
        P("enc_largeur", u"Largeur de l'encadrement", "length", D["enc_largeur"], 0.02, 0.60),
        P("enc_saillie", u"Débord de l'encadrement sur le mur", "length", D["enc_saillie"], 0.003, 0.20),
        P("bavette", u"Bavette (appui extérieur en tôle)", "bool", D["bavette"]),
        P("debord", u"Débord de la bavette", "length", D["debord"], 0.015, 0.15),
    ]
    courbe = [
        P("chassis", u"Châssis", "choice", D["chassis"], options=M.CHASSIS),
        P("percement", u"Parois de la baie", "choice", D["percement"], options=M.PERCEMENTS),
    ]
    teinte = lambda nom, lab: P(nom, lab, "color", D[nom])
    matieres = [_matiere("mat_cadre", u"Cadre (dormant et ouvrants)"), teinte("coul_cadre", u"Teinte du cadre"),
                _matiere("mat_dehors", u"Cadre, côté rue"), teinte("coul_dehors", u"Teinte côté rue"), _matiere("mat_vitrage", u"Vitrage"),
                _matiere("mat_paroi_int", u"Parois du trou, côté pièce"), _matiere("mat_paroi_ext", u"Parois du trou, côté rue"), teinte("coul_parois", u"Teinte des parois"),
                _matiere("mat_encadrement", u"Encadrement"), teinte("coul_encadrement", u"Teinte de l'encadrement"), _matiere("mat_appui", u"Bavette")]
    return general, [(u"Ouvrants", ouvrants), (u"Petits bois", carreaux), (u"Dimensions", dimensions), (u"Autour", autour), (u"Mur courbe", courbe), (u"Matières", matieres)]


# d'autres compartiments : les choix faits ne les désignent plus. Par script, ces réglages passent avant les autres (curiosity._Reponses.options)
REINITIALISENT = ("forme", "decoupage", "vantaux", "traverses")


def contraindre(vals, changed=""):
    import gdl_fenetre_courbe as G
    if changed == "forme" and vals.get("forme") in M.TAILLES:
        l, h = M.TAILLES[vals["forme"]]
        vals = dict(vals, l=l, h=h)
    if changed == "h" and vals.get("forme") in F.RONDES:
        vals = dict(vals, l=vals["h"])
    if changed in REINITIALISENT:
        vals = dict(vals, choix={})
    if changed == "placement" and vals.get("placement") == "suite" and not PB.suite(vals.get("rangs_suite") or ""):      # partir de ce qu'on voit
        vals = dict(vals, rangs_suite=u" ; ".join([u"1"] * max(2, int(vals.get("rangs") or 1))))
    r = G.normaliser(vals)
    if changed == "retourne":
        r["choix"] = M.retourner_choix(dict(r, retourne=not r["retourne"]), r)
    if r["forme"] != M.COURBE and vals.get("contour"):
        r["contour"] = vals["contour"]          # pour pouvoir revenir à sa courbe avant de valider
    r["allege"] = max(0.0, float(vals.get("allege", 0.9)))
    if r["forme"] != M.COURBE:
        r["allege_vitree"] = min(r["allege_vitree"], round(r["allege"], 6))      # elle s'arrête au pied du mur
    if r["forme"] != M.COURBE or vals.get("allege") is not None:
        r["au_sol"] = r["allege"] - r["allege_vitree"] < M.SOUS_LE_PIED
    return r


_POSSIBLES = {}


def _impossibles(v):
    """{réglage: raison} : ce que la forme ne peut pas porter, quelle que soit la hauteur demandée."""
    import gdl_fenetre_courbe as G
    r = G.normaliser(v)
    cle = tuple(r[c] for c in ("forme", "l", "h", "contour", "cadre")) + ((r["enc_largeur"],) if B.loge(r) else ())
    if cle not in _POSSIBLES:
        if len(_POSSIBLES) > 40:
            _POSSIBLES.clear()
        out = _POSSIBLES[cle] = {}
        for n, h in (("imposte", (1.0, 0.0)), ("allege_vitree", (0.0, 1.0))):
            try:
                B.panneaux(M.loger(dict(r, imposte=0.0, allege_vitree=0.0))[0], r["cadre"], *h)
            except W.Refus as ex:
                out[n] = u"%s" % ex
    return _POSSIBLES[cle]


def _guillotines(v):
    """Compartiments à guillotine de la fenêtre."""
    import gdl_fenetre_courbe as G
    if W.GUILLOTINE not in (v.get("choix") or {}).values():
        return []
    try:
        return [q for q in G.calcul(G.normaliser(v))["fenetre"]["compartiments"] if q["retenu"] == W.GUILLOTINE]
    except W.Refus:
        return []


def _sans_effet(v):
    out = set()
    if v["decoupage"] != "grille":
        out |= set(("vantaux", "montants_fixes", "traverses"))
    elif int(v["vantaux"]) < 2:
        out.add("montants_fixes")
    g = _guillotines(v)
    if not g:
        out |= set(GUILLOTINE)
    elif not any(C.boite(q["boucle"])[3] - W.GU.mesurer(q["boucle"])[0]["y1"] < 1e-4 for q in g):
        out.add("deux_chassis")                        # un haut cintré ne descend pas
    suite = v["placement"] == "suite"
    out.add("rangs_suite" if not suite else "rangs" if PB.suite(v["rangs_suite"]) else "")
    autour = [c for c, n in (("imposte", "imposte"), ("allege", "allege_vitree")) if v[n]]
    out |= set("%s_%s" % (c, n) for c in ("imposte", "allege") if c not in autour for n in ("colonnes", "rangs"))
    if int(v["colonnes"]) * len(PB.rangs(v["rangs"], v["placement"], v["rangs_suite"])) < 2 and not [c for c in autour if int(v[c + "_colonnes"]) * int(v[c + "_rangs"]) > 1]:
        out.add("petit_bois")
    if not M.a_bavette(M.normaliser(v)):
        out |= set(("bavette", "debord", "mat_appui"))
    elif not v["bavette"]:
        out |= set(("debord", "mat_appui"))
    if v["encadrement"] == "aucun":
        out |= set(("enc_place", "enc_largeur", "enc_saillie", "mat_encadrement", "coul_encadrement"))
    if not v["angle_int"] and not v["angle_ext"]:
        out.add("appui_plat")
    if v["retrait"] < B.FAIBLE:                        # le châssis au nu de cette face : pas de paroi de ce côté
        out.add("mat_paroi_int" if v["retourne"] else "mat_paroi_ext")
    if v["mur"] - v["retrait"] - W.EP < B.FAIBLE:
        out.add("mat_paroi_ext" if v["retourne"] else "mat_paroi_int")
    if B.loge(M.normaliser(v)):                        # il habille lui-même le trou, du châssis au nu du mur
        out |= set(n for n, c in (("mat_paroi_int", "int"), ("mat_paroi_ext", "ext")) if v["encadrement"] in (c, "deux"))
    for teinte, L in (("coul_cadre", ("mat_cadre",)), ("coul_dehors", ("mat_dehors",)), ("coul_parois", ("mat_paroi_int", "mat_paroi_ext")), ("coul_encadrement", ("mat_encadrement",))):
        if not [n for n in L if v[n] == FI.LIBRE and n not in out]:
            out.add(teinte)
    if v["forme"] == M.COURBE:
        out |= set(("l", "h", "allege"))
    elif v["forme"] in F.RONDES:
        out.add("h")
    if not v.get("guide"):
        out |= set(("chassis", "percement"))
    elif v["chassis"] == "suit" or B.evasee(M.normaliser(v)):
        out |= set(("percement",))
    return out


def _controle(v):
    import gdl_fenetre_courbe as G
    reg, non = G.normaliser(v), _impossibles(v)
    vide = {"points": [{"champ": n, "nature": "faute" if reg[n] else "conseil", "texte": _phrase(t)[:-1], "source": u""} for n, t in sorted(non.items())], "jauges": []}
    try:
        r = G.calcul(reg)
    except W.Refus as ex:
        for n in _coupables(reg):
            if n not in non:
                vide["points"].append({"champ": n, "nature": "faute", "texte": _phrase(u"%s" % ex)[:-1], "source": u""})
        return dict(vide, etat=H.IMPOSSIBLE, titre=u"Fenêtre impossible", texte=_phrase(u"%s" % ex))
    if not reg["au_sol"] and not M.a_bavette(reg):
        dehors = reg["encadrement"] in ("ext", "deux")
        vide["points"].append({"champ": "encadrement", "nature": "conseil", "source": u"", "texte": u"Pas de bavette sous ce bas : l'encadrement extérieur en tient lieu, avec son débord" if dehors
                               else u"Pas de bavette sous un bas courbe ou en pointe : un encadrement extérieur peut en tenir lieu, avec son débord"})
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


_NEUTRES = [("imposte", 0.0), ("allege_vitree", 0.0), ("angle_int", 0.0), ("angle_ext", 0.0), ("encadrement", "aucun")]


def _coupables(reg):
    """Réglages autour de la fenêtre dont l'abandon suffirait à la rendre possible."""
    import gdl_fenetre_courbe as G
    out = []
    for n, neutre in _NEUTRES:
        if reg[n] != neutre:
            try:
                G.calcul(dict(reg, **{n: neutre}))
                out.append(n)
            except W.Refus:
                pass
    return out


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


# ----------------------------------------------------------------------------
# Schémas cotés
# ----------------------------------------------------------------------------
CARREAUX = ("colonnes", "rangs", "placement", "rangs_suite", "petit_bois", "imposte_colonnes", "imposte_rangs", "allege_colonnes", "allege_rangs")
GUILLOTINE = ("ouverture", "rencontre", "deux_chassis")
LETTRES = {"l": "A", "h": "B", "allege": "C", "imposte": "D", "allege_vitree": "E",
           "ouverture": "A", "rencontre": "B", "petit_bois": "A", "colonnes": "B", "rangs": "C", "rangs_suite": "C",
           "angle_int": "A", "angle_ext": "B", "enc_largeur": "C", "enc_saillie": "D", "debord": "E"}


PASTILLE = 11.0          # demi-largeur d'un repère (gdl_options.RAYON), et un peu d'air


def _cadrer(formes, cotes, L, H_):
    """Le dessin, aussi grand que possible, avec la place de tous ses repères : la marge grandit jusqu'à ce que chaque pastille tienne."""
    for marge in range(20, 72, 2):
        dessin = outils_habillage.cadrer(formes, cotes, L, H_, float(marge))
        P = [H.centre_cote(p) for p in dessin if p[0] == "c"]
        if all(PASTILLE <= x <= L - PASTILLE and PASTILLE <= y <= H_ - PASTILLE for x, y in P):
            break
    return dessin


def _schema_dimensions(v, L, H_):
    """Élévation : la fenêtre, son imposte, son allège vitrée, le sol."""
    import gdl_fenetre_courbe as G
    reg = G.normaliser(v)
    b = M.contour(reg)
    x0, y0, x1, y1 = C.boite(b)
    baie_ = M.hors_tout(reg)
    try:                                                  # la fenêtre dans ce que l'encadrement laisse de la baie
        b, r_, _n, _l = M.loger(reg)
        _T, _V, P = B.panneaux(b, reg["cadre"], r_["imposte"], r_["allege_vitree"])
    except W.Refus:
        b, P = M.contour(reg), {}
    formes = [("f", _clairseme(C.points(baie_)), "pierre", "encadrement")] if B.loge(reg) else []
    formes += [("f", _clairseme(C.points(q)), "verre", {"imposte": "imposte", "allege": "allege_vitree"}[n]) for n, q in sorted(P.items())]
    formes.append(("f", _clairseme(C.points(b)), "verre", "fenetre"))
    if reg["forme"] != M.COURBE or v.get("allege") is not None:
        sol = y0 - float(v.get("allege", 0.9))
        formes.append(("l", [(x0 - 0.5, sol), (x1 + 0.5, sol)], "sol", None))
    else:
        sol = None
    X0, _Y0, X1, _Y1 = C.boite(baie_)
    cotes = [("l", LETTRES["l"], (x0, y1 + reg["imposte"]), (x1, y1 + reg["imposte"]), 0, -12), ("h", LETTRES["h"], (X0, y0), (X0, y1), -16, 0)]
    if sol is not None:
        cotes.append(("allege", LETTRES["allege"], (X0, sol), (X0, y0), -16, 0))
    if reg["imposte"]:
        cotes.append(("imposte", LETTRES["imposte"], (X1, y1), (X1, y1 + reg["imposte"]), 16, 0))
    if reg["allege_vitree"]:
        cotes.append(("allege_vitree", LETTRES["allege_vitree"], (X1, y0 - reg["allege_vitree"]), (X1, y0), 16, 0))
    return _cadrer(formes, cotes, L, H_)


def _elevation(w):
    """Formes de la menuiserie vue de l'intérieur : cadres, vitrages, petits bois."""
    formes = [("f", _clairseme(C.points(w["contour"]), 200), "dessus", "dormant")]
    formes += [("f", _clairseme(C.points(q["boucle"]), 120), "trou", None) for q in w["compartiments"] if q["retenu"] == W.GUILLOTINE]
    for role, style in (("ouvrant", "dessus"), ("vitrage", "verre"), ("petit_bois", "bois")):
        formes += [("f", _clairseme(C.points(p["contour"]), 120), style, role) for p in w["pieces"] if p["role"] == role and p.get("rue") is not True]
    return formes


def _schema_guillotine(v, L, H_):
    """Élévation d'une guillotine : la traverse de rencontre, et de combien le châssis du bas monte (fermé : de combien il peut monter)."""
    import gdl_fenetre_courbe as G
    q = (_guillotines(v) or [None])[0]
    if q is None:
        return []
    w = G.calcul(G.normaliser(v))["fenetre"]
    X0, _Y0, X1, _Y1 = C.boite(w["contour"])
    _x0, y0, _x1, _y1 = C.boite(q["boucle"])
    g = q["guillotine"]
    formes = _elevation(w)
    c = (g["monte"] or g["course"]) if not g["deux"] else (g["monte"] or g["course"] / 2)
    return _cadrer(formes, [("rencontre", LETTRES["rencontre"], (X0, y0), (X0, g["rencontre"]), -14, 0),
                            ("ouverture", LETTRES["ouverture"], (X1, y0 + W.JEU), (X1, y0 + W.JEU + c), 14, 0)], L, H_)


def _schema_carreaux(v, L, H_):
    """Élévation : les carreaux. Cotes : ce que le nombre de carreaux partage, et la largeur d'une barre."""
    import gdl_fenetre_courbe as G
    try:
        w = G.calcul(G.normaliser(v))["fenetre"]
    except W.Refus:
        return []
    X0, Y0, X1, Y1 = C.boite(w["contour"])
    ouvre = [q["cle"] for q in w["compartiments"] if q["retenu"] != W.FIXE]
    J = [C.boite(p["contour"]) for p in w["pieces"] if p["role"] == "vitrage" and p["compartiment"] in (ouvre or [q["cle"] for q in w["compartiments"]])]
    if not J:
        return []
    a = min(J, key=lambda b: (round(b[0], 3), b[1]))             # le vitrage le plus à gauche
    y = min(b[1] for b in J if abs(b[0] - a[0]) < 0.01)
    cotes = [("colonnes", LETTRES["colonnes"], (a[0], Y0), (a[2], Y0), 0, 14), ("rangs_suite" if v["placement"] == "suite" else "rangs", LETTRES["rangs"], (X0, y), (X0, a[3]), -14, 0)]
    barres = [(C.boite(p["contour"]), p["fil"]) for p in w["pieces"] if p["role"] == "petit_bois" and not p["rue"]]
    droites = [b for b, f in barres if abs(f[0][0] - f[1][0]) < 1e-6]
    if droites:
        b = max(droites, key=lambda b: (round(b[3], 3), b[0]))
        cotes.append(("petit_bois", LETTRES["petit_bois"], (b[0], Y1), (b[2], Y1), 0, -10))
    elif barres:
        b = max([b for b, _f in barres], key=lambda b: (round(b[2], 3), b[1]))
        cotes.append(("petit_bois", LETTRES["petit_bois"], (X1, b[1]), (X1, b[3]), 10, 0))
    return _cadrer(_elevation(w), cotes, L, H_)


def _schema_autour(v, L, H_):
    """Coupe en plan du côté gauche de la baie, la face dessinée en haut : châssis, embrasure, parois, encadrement, bavette."""
    import gdl_fenetre_courbe as G
    reg = G.normaliser(v)
    try:
        r = G.calcul(reg)
        p = M.coupe(reg, r)
    except W.Refus:
        return []
    dorm = [q for role, c in p["pieces"] if role == "dormant" for q in c]
    if not dorm:
        return []
    bord = min(q[0] for q in dorm)                        # le bord du châssis, d'où partent les parois
    trou = bord - reg["enc_largeur"] if B.loge(reg) else bord      # celui de la baie, si l'encadrement est entre les deux
    part = lambda n: bord if not B.loge(reg) or reg["encadrement"] in ("deux", n[-3:]) else trou
    pres = lambda c: min(q[0] for q in c) < bord + 0.05
    a, z = -reg["retrait"], -reg["retrait"] - W.EP
    droite_ = bord + 0.6 * max(reg["mur"], 0.25)

    def rogner(c, x0=droite_, s=1):                       # ce qui est à gauche de x0 (s = 1), ou à droite (s = -1)
        out = []
        for m, n in zip(c, c[1:] + c[:1]):
            if s * (x0 - m[0]) >= 0:
                out.append(m)
            if (m[0] - x0) * (n[0] - x0) < 0:
                out.append((x0, m[1] + (n[1] - m[1]) * (x0 - m[0]) / (n[0] - m[0])))
        return out
    jambe = min(p["mur"], key=lambda c: min(q[0] for q in c))
    gauche = min(min(q[0] for role, c in p["pieces"] if role in ("paroi", "encadrement") and pres(c) for q in c) if [1 for role, c in p["pieces"] if role in ("paroi", "encadrement") and pres(c)] else bord,
                 max(q[0] for q in jambe) - 0.02, min([trou] + [trou - abs(y) * math.tan(math.radians(reg[n])) for n, y in (("angle_int", reg["mur"] + z), ("angle_ext", a))])) - 0.12
    formes = [("f", rogner(jambe, gauche, -1), "beton", None)]
    styles = {"vitrage": "verre", "bavette": "metal", "paroi": "bois", "encadrement": "pierre"}
    for role, c in p["pieces"]:
        if role not in ("poignee", "paumelle") and min(q[0] for q in c) < droite_ and (role != "encadrement" or pres(c)):
            formes.append(("f", rogner(c), styles.get(role, "dessus"), role))
    cotes = []
    cadres = [q[1] for q in p["pieces"] if q[0] == "encadrement" and pres(q[1])]
    dehors, dedans = (0.0, a), (-reg["mur"], z)            # (face du mur, face du châssis) du côté de la courbe, puis de l'autre
    if reg["retourne"]:
        dehors, dedans = dedans, dehors
    for n, (y, y0) in (("angle_ext", dehors), ("angle_int", dedans)):
        if reg[n]:
            d, pied = abs(y - y0) * math.tan(math.radians(reg[n])), part(n)
            formes.append(("l", [(pied, y0), (pied, y)], "fil", None))
            haut = y > y0
            cotes.append((n, LETTRES[n], (pied - d, y), (pied, y), 0, (-1 if haut else 1) * (28 if [1 for c in cadres if (sum(q[1] for q in c) / len(c) > -reg["mur"] / 2) == haut] else 12)))
    if cadres and B.loge(reg):                            # sa largeur au bout ; son débord depuis le nu du mur
        c = max(cadres, key=lambda c: abs(sum(q[1] for q in c) / len(c) + reg["mur"] / 2))
        haut = sum(q[1] for q in c) / len(c) > -reg["mur"] / 2
        y, s = c[2][1], 1 if haut else -1
        cotes += [("enc_largeur", LETTRES["enc_largeur"], (c[2][0], y), (c[3][0], y), 0, -12 * s),
                  ("enc_saillie", LETTRES["enc_saillie"], (c[2][0], min(y, y - s * reg["enc_saillie"])), (c[2][0], max(y, y - s * reg["enc_saillie"])), -14, 0)]
        cadres = []
    for c in cadres[:1]:
        x0, x1, y0, y1 = min(q[0] for q in c), max(q[0] for q in c), min(q[1] for q in c), max(q[1] for q in c)
        haut = y0 + y1 > -reg["mur"]
        cotes += [("enc_largeur", LETTRES["enc_largeur"], (x0, y1 if haut else y0), (x1, y1 if haut else y0), 0, -12 if haut else 12), ("enc_saillie", LETTRES["enc_saillie"], (x0, y0), (x0, y1), -14, 0)]
    tole = [q for role, c in p["pieces"] if role == "bavette" for q in rogner(c) if q[0] > droite_ - 1e-6]
    if tole:
        y = (max if not reg["retourne"] else min)(q[1] for q in tole)
        (_x, y0), (_nx, ny) = r["guide"].en(droite_)
        face = y0 - (reg["mur"] * ny if reg["retourne"] else 0.0)
        cotes.append(("debord", LETTRES["debord"], (droite_, face), (droite_, y), 14, 0))
    return outils_habillage.cadrer(formes, cotes, L, H_, 52.0)


def habillage(_fiche):
    return {"schemas": {u"Ouvrants": _schema_guillotine, u"Petits bois": _schema_carreaux, u"Dimensions": _schema_dimensions, u"Autour": _schema_autour}, "lettres": LETTRES, "haut": 230,
            "parties": dict([(n, "petit_bois") for n in CARREAUX] + [(n, "ouvrant") for n in GUILLOTINE], **{"l": "fenetre", "h": "fenetre", "enc_place": "encadrement", "imposte": "imposte", "allege_vitree": "allege_vitree", "cadre": "dormant", "angle_int": "paroi", "angle_ext": "paroi",
                        "encadrement": "encadrement", "enc_largeur": "encadrement", "enc_saillie": "encadrement", "bavette": "bavette", "debord": "bavette"}),
            "volume": dict([(n, ("petit_bois",)) for n in CARREAUX] + [(n, ("ouvrant",)) for n in GUILLOTINE], **{"angle_int": ("paroi",), "angle_ext": ("paroi",), "enc_place": ("encadrement",), "encadrement": ("encadrement",), "enc_largeur": ("encadrement",), "enc_saillie": ("encadrement",), "bavette": ("bavette",), "debord": ("bavette",), "cadre": tuple(c for c in M.CADRES if c != "petit_bois")}),
            "images_dans": {"decoupage": [(d, COURTS[d], None, _croquis(d)) for d, _l in W.DECOUPAGES]}, "dessus": ("forme",), "sans_effet": _sans_effet, "controle": _controle,
            "onglets": [(u"Ouvrants", "fenetre", [("", ["choix"]), (u"Guillotine", list(GUILLOTINE)), ("", ["retourne", "decoupage", "vantaux", "montants_fixes", "traverses"])]),
                        (u"Petits bois", "carreaux", [(u"Carreaux de chaque vantail ou châssis (1 x 1 : aucun petit bois)", ["colonnes", "rangs", "placement", "rangs_suite", "petit_bois"]),
                                                   (u"Imposte vitrée", ["imposte_colonnes", "imposte_rangs"]), (u"Allège vitrée", ["allege_colonnes", "allege_rangs"])]),
                        (u"Dimensions", "cotes", [("", ["l", "h", "allege"]), (u"En plus de la fenêtre (0 : aucune)", ["imposte", "allege_vitree"]), (u"Cadre", ["cadre", "retrait"])]),
                        (u"Autour", "contour", [(u"Embrasure", ["angle_int", "angle_ext", "appui_plat"]), (u"Encadrement", ["encadrement", "enc_place", "enc_largeur", "enc_saillie"]),
                                                (u"Bavette", ["bavette", "debord"])]),
                        (u"Mur courbe", "forme", [("", ["chassis", "percement"])]),
                        (u"Matières", "aspect", [(u"Fenêtre", ["mat_cadre", "coul_cadre", "mat_dehors", "coul_dehors", "mat_vitrage"]),
                                                    (u"Autour", ["mat_paroi_int", "mat_paroi_ext", "coul_parois", "mat_encadrement", "coul_encadrement", "mat_appui"])])],
            "vides": {u"Mur courbe": u"Le mur est droit : rien à régler ici. Sur un mur courbe, on choisit un châssis plan ou cintré."}}
