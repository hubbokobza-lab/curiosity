# -*- coding: utf-8 -*-
"""Bouton « Fenêtre » : une fenêtre réglable posée dans un mur, dont le trou suit.

Réglages et traduction vers la bibliothèque FRA-SUI : gdl_menuiserie_plan.py. Mur d'origine et trous :
gdl_mur_hote.py. La bibliothèque FRA-SUI n'est ni livrée ni téléchargée par Curiosity (ses macros sont en
CC BY-ND) : elle est lue là où l'utilisateur l'a rangée, voir dossiers().

La fenêtre posée est un bloc (GDL_ID = FENETRE) qui garde ses réglages (GDL_PARAMS) et la forme de son trou
(« Curiosity Trous ») : le mur peut donc être reperçé sans relire la bibliothèque."""
from __future__ import division, print_function, absolute_import
import glob, json, os, unicodedata
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
import scriptcontext as sc
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_core as core
import gdl_garde
import gdl_fenetre
import gdl_lib
import gdl_matieres
import gdl_mur
import gdl_mur_plan
import gdl_mur_hote
import gdl_scene
import gdl_sync
import gdl_menuiserie_lib
import gdl_menuiserie_plan as M
from gdl.interp import Interpreter
from gdl.scene import ouvertures

ID = "FENETRE"
PREFIX = "FENETRE:"
CATEGORIE = u"Fenêtres"
TROUS = "Curiosity Trous"
DERNIERS = "Curiosity derniers réglages de fenêtre"
VEILLE = "Curiosity veille des fenêtres"
ALLEGE = 0.9


# ----------------------------------------------------------------------------
# Bibliothèque FRA-SUI
# ----------------------------------------------------------------------------
_LIB = None


def dossiers():
    """Dossiers où chercher la bibliothèque convertie (HSF), dans l'ordre."""
    out = [os.environ.get("CURIOSITY_FRASUI") or ""]
    for base in (os.path.join(gdl_lib.racine_source(), "hsf"), gdl_sync.dossier()):
        out.extend(d for d in sorted(glob.glob(os.path.join(base, "*")))
                   if "FRA-SUI" in unicodedata.normalize("NFC", u"%s" % os.path.basename(d)).upper())
    return [d for d in out if d and os.path.isdir(d)]


def _prevenir():
    print("Curiosity : première lecture de la bibliothèque FRA-SUI (une seule fois, jusqu'à deux minutes si elle est sur un serveur)...")
    Rhino.RhinoApp.Wait()


def bibliotheque():
    """Library FRA-SUI, ou None si elle n'est pas installée."""
    global _LIB
    if _LIB is None:
        for d in dossiers():
            _LIB = gdl_menuiserie_lib.ouvrir(d, gdl_sync.dossier(), M.OBJETS.values(), _prevenir)
            if _LIB is not None:
                break
    return _LIB


def message_absente():
    return (u"La bibliothèque FRA-SUI 27 est introuvable.\n\n"
            u"L'outil Fenêtre dessine ses menuiseries avec cette bibliothèque Archicad gratuite. Sa licence "
            u"ne permet pas à Curiosity de la livrer : il faut l'installer une fois sur ce poste.\n\n"
            u"1. Convertir « Bibliotheque FRA-SUI 27.lcf » en texte (HSF) avec LP_XMLConverter, livré avec "
            u"Archicad : extractcontainer, puis l2hsf (voir docs/etude-fra-sui.md).\n"
            u"2. Ranger le dossier obtenu, sous le nom « Bibliothèque FRA-SUI 27 », dans :\n%s\n"
            u"3. Relancer l'outil." % (os.path.join(gdl_lib.ROOT, "hsf") if gdl_lib.mode_dev() else gdl_sync.dossier()))


# ----------------------------------------------------------------------------
# Géométrie
# ----------------------------------------------------------------------------
_CALCULS = {}
CALQUE_VITRAGE = u"Curiosity vitrage"


def teintes(reg):
    """{couleur que gdl_scene donne à une pièce : couleur de la matière choisie}"""
    t = dict((tuple(gdl_scene.material_rgb(n)), getattr(gdl_matieres, dict((q[0], q[2]) for q in M.MATIERES[c])[reg[c]]))
             for n, c in M.ROLES.items())
    t[tuple(gdl_scene.material_rgb(M.MAT_POIGNEE))] = gdl_matieres.METAL
    return t


def habiller(doc, attributs, rgb):
    """Matériau de rendu de chaque pièce ; le vitrage a son calque, pour le masquer ou le régler d'un coup."""
    gdl_matieres.habiller(doc, attributs, rgb)
    if gdl_matieres.gdl_teintes.est_verre(rgb) or tuple(rgb) in [getattr(gdl_matieres, q[2]) for q in M.VITRAGES]:
        i = doc.Layers.FindByFullPath(CALQUE_VITRAGE, -1)
        if i < 0:
            c = rdo.Layer()
            c.Name = CALQUE_VITRAGE
            i = doc.Layers.Add(c)
        if i >= 0:
            attributs.LayerIndex = i
    return attributs


def calcul(reg):
    """(pièces pour gdl_core, trous [(contour, z0, z1)]) pour des réglages normalisés."""
    cle = json.dumps(reg, sort_keys=True)
    if cle not in _CALCULS:
        lib = bibliotheque()
        if lib is None:
            raise IOError("bibliothèque FRA-SUI introuvable")
        nom, params = M.vers_gdl(reg)
        scene = Interpreter(lib).run_part(lib.find(nom), overrides=params, resol=M.facettes(reg))
        geos, rates = gdl_scene.scene_to_geometry(scene)
        xf = gdl_mur.vers_z_haut()
        if M.miroir(reg):
            xf = rg.Transform.Mirror(rg.Plane.WorldYZ) * xf
        t = teintes(reg)
        geos = [(g[0], t.get(tuple(g[1]), g[1])) + tuple(g[2:]) for g in geos if g[0] is not None]
        for g in geos:
            g[0].Transform(xf)
            if isinstance(g[0], rg.Brep) and g[0].SolidOrientation == rg.BrepSolidOrientation.Inward:
                g[0].Flip()
        if rates or scene.report["errors"]:
            print("Curiosity : fenêtre incomplète (%s non converties, %d erreurs)." % (rates, len(scene.report["errors"])))
        s = -1 if M.miroir(reg) else 1
        trous = [([(round(s * x, 6), round(y, 6)) for x, y in pts], round(z0, 6), round(z1, 6))
                 for pts, z0, z1 in ouvertures(scene, reg["mur"], reg["retrait"])]
        _CALCULS[cle] = (geos, trous)
    return _CALCULS[cle]


_GENRES = {"contour": (70, 70, 70), "vantail": (140, 140, 140), "ouvrant": (60, 160, 255), "poignee": (60, 160, 255), "paumelle": (60, 160, 255),
           "sol": (200, 120, 60)}


def apercu(vals):
    """Élévation vue de l'intérieur, dans le plan XZ (immédiate : la bibliothèque n'est pas interrogée). Un segment par côté :
    l'aperçu coupe une courbe en seize morceaux égaux, sans s'arrêter aux sommets, et rognait les angles d'une polyligne."""
    return [(rg.LineCurve(rg.Point3d(a[0], 0, a[1]), rg.Point3d(b[0], 0, b[1])), _GENRES[g], "courbe")
            for pts, g in M.dessin(M.normaliser(vals), vals.get("allege")) for a, b in zip(pts, pts[1:])]


# ----------------------------------------------------------------------------
# Fenêtre de réglages
# ----------------------------------------------------------------------------
class Vignettes(ef.Drawable):
    """Les formes, dessinées ; un clic choisit. Grise aussi les réglages sans effet pour la forme choisie."""
    COTE, ECART = 96, 10

    def configurer(self, dlg, v):
        self.dlg, self.forme, self.signaler = dlg, v or "rect", None
        self.Size = ed.Size(len(M.FORMES) * (self.COTE + self.ECART), self.COTE + 24)
        self.Paint += gdl_fenetre._sans_plantage(self._paint, True)
        self.MouseDown += gdl_fenetre._sans_plantage(self._clic)
        return self

    def valeur(self):
        return self.forme

    def definir(self, v):
        if v != self.forme:
            self.forme = v
            self.Invalidate()

    def actualiser(self, vals):
        inutiles = M.sans_objet(M.normaliser(vals))
        for nom in ("petit", "meneau", "oscillo", "imposte", "h_imposte", "pente", "angle"):
            c = self.dlg.ctrl.get(nom)
            if c is not None:
                c.Enabled = nom not in inutiles

    def _clic(self, sender, e):
        i = int(e.Location.X // (self.COTE + self.ECART))
        if 0 <= i < len(M.FORMES) and M.FORMES[i][0] != self.forme:
            self.forme = M.FORMES[i][0]
            self.Invalidate()
            if self.signaler is not None:
                self.signaler(None, None)

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        police = ed.Fonts.Sans(9)
        for i, (code, lab) in enumerate(M.FORMES):
            x0, c, choisi = i * (self.COTE + self.ECART), self.COTE, code == self.forme
            g.FillRectangle(gdl_fenetre.GRIS, x0, 0, c, c)
            pen = ed.Pen(gdl_fenetre.ACCENT if choisi else ed.Color.FromArgb(205, 205, 205), 2.0 if choisi else 1.0)
            g.DrawRectangle(pen, x0 + 1, 1, c - 2, c - 2)
            reg = M.normaliser({"forme": code, "l": 1.2, "h": 1.3, "petit": 0.85, "vantaux": 2})
            f = 0.72 * c / 1.3
            X = lambda x: x0 + c / 2 + f * x
            Y = lambda y: c * 0.86 - f * y
            trait = ed.Pen(gdl_fenetre.ACCENT if choisi else gdl_fenetre.TRAIT, 1.4)
            for pts, genre in M.dessin(reg):
                if genre in ("contour", "vantail"):
                    for a, b in zip(pts, pts[1:]):
                        g.DrawLine(trait, X(a[0]), Y(a[1]), X(b[0]), Y(b[1]))
            g.DrawText(police, gdl_fenetre.ACCENT if choisi else gdl_fenetre.TRAIT, x0 + 2, c + 5, lab)


class Pastilles(ef.Drawable):
    """Une matière par pastille, avec son nom ; un clic choisit. Un verre laisse voir un trait derrière lui."""
    LARGE, HAUT, ECART, NOM, PAR_LIGNE = 100, 34, 8, 20, 4

    def configurer(self, dlg, v, choix=()):
        self.choix, self.courant, self.signaler = list(choix), v, None
        lignes = (len(self.choix) + self.PAR_LIGNE - 1) // self.PAR_LIGNE
        self.Size = ed.Size(self.PAR_LIGNE * (self.LARGE + self.ECART), lignes * (self.HAUT + self.NOM))
        self.Paint += gdl_fenetre._sans_plantage(self._paint, True)
        self.MouseDown += gdl_fenetre._sans_plantage(self._clic)
        return self

    def valeur(self):
        return self.courant

    def definir(self, v):
        if v != self.courant:
            self.courant = v
            self.Invalidate()

    def _clic(self, sender, e):
        c = int(e.Location.X // (self.LARGE + self.ECART))
        i = int(e.Location.Y // (self.HAUT + self.NOM)) * self.PAR_LIGNE + c
        if 0 <= c < self.PAR_LIGNE and 0 <= i < len(self.choix) and self.choix[i][0] != self.courant:
            self.courant = self.choix[i][0]
            self.Invalidate()
            if self.signaler is not None:
                self.signaler(None, None)

    def _paint(self, sender, e):
        g = e.Graphics
        g.AntiAlias = True
        police = ed.Fonts.Sans(8)
        for i, (code, lab, nom) in enumerate(self.choix):
            x, y = i % self.PAR_LIGNE * (self.LARGE + self.ECART), i // self.PAR_LIGNE * (self.HAUT + self.NOM)
            l, h, choisi = self.LARGE, self.HAUT, code == self.courant
            rgb = getattr(gdl_matieres, nom)
            opaque = gdl_matieres.MATERIAUX[rgb][3]
            if opaque < 1.0:
                g.DrawLine(ed.Pen(gdl_fenetre.TRAIT, 3.0), x + 4, y + h - 4, x + l - 4, y + 4)
            g.FillRectangle(ed.Color.FromArgb(rgb[0], rgb[1], rgb[2], 255 if opaque == 1.0 else 150 + int(100 * opaque)), x, y, l, h)
            g.DrawRectangle(ed.Pen(gdl_fenetre.ACCENT if choisi else ed.Color.FromArgb(205, 205, 205), 2.5 if choisi else 1.0), x + 1, y + 1, l - 2, h - 2)
            g.DrawText(police, gdl_fenetre.ACCENT if choisi else gdl_fenetre.TRAIT, x + 1, y + h + 2, lab)


class Ouverture(ef.DropDown):
    """Sens d'ouverture : la liste dépend de la forme et du nombre de vantaux."""

    def configurer(self, dlg, v):
        self.opts, self.courant, self.signaler = [], v, None
        self.Width = 240
        self._remplir(M.ouvertures(dlg.values.get("forme", "rect"), int(dlg.values.get("vantaux", 1))))
        return self

    def _remplir(self, opts):
        if opts != self.opts:
            self.opts = []            # pendant le remplissage, valeur() rend le choix courant
            self.Items.Clear()
            for _c, lab in opts:
                self.Items.Add(lab)
            self.opts = opts
        codes = [c for c, _l in self.opts]
        i = codes.index(self.courant) if self.courant in codes else 0
        if self.SelectedIndex != i:
            self.SelectedIndex = i

    def valeur(self):
        i = self.SelectedIndex
        return self.opts[i][0] if 0 <= i < len(self.opts) else self.courant

    def definir(self, v):
        self.courant = v

    def actualiser(self, vals):
        self.courant = vals["ouverture"]
        self._remplir(M.ouvertures(vals["forme"], int(vals["vantaux"])))


def _widget(nom, libelle, classe, pleine_ligne=False):
    p = core.P(nom, libelle, "widget", M.DEFAUTS[nom], options=lambda dlg, p, v: classe().configurer(dlg, v))
    p.pleine_ligne = pleine_ligne
    return p


def _matiere(nom, libelle):
    p = core.P(nom, libelle, "widget", M.DEFAUTS[nom], options=lambda dlg, p, v: Pastilles().configurer(dlg, v, M.MATIERES[nom]))
    p.pleine_ligne = True
    return p


def _champs():
    D, P = M.DEFAUTS, core.P
    general = [_widget("forme", u"Forme", Vignettes, True)]
    champs = [
        P("l", u"Largeur", "length", D["l"], 0.3, 8.0),
        P("h", u"Hauteur", "length", D["h"], 0.4, 5.0),
        P("petit", u"Hauteur des côtés (arc) ou du côté bas (pente)", "length", D["petit"], 0.2, 5.0),
        P("allege", u"Allège", "length", ALLEGE, 0.0, 50.0),
        P("vantaux", u"Nombre de vantaux", "choice", D["vantaux"], options=[(1, "1"), (2, "2"), (3, "3")]),
        _widget("ouverture", u"Ouverture (vue de l'intérieur)", Ouverture),
    ]
    avance = [   # onglet à part plutôt que repliés : la fenêtre ne s'agrandit pas quand on déplie
        P("oscillo", u"Oscillo-battant", "bool", D["oscillo"]),
        P("meneau", u"Montant fixe entre les deux battants", "bool", D["meneau"]),
        P("imposte", u"Imposte vitrée fixe", "bool", D["imposte"]),
        P("h_imposte", u"Hauteur de l'imposte", "length", D["h_imposte"], 0.15, 3.0),
        P("pente", u"Côté bas de la pente", "choice", D["pente"], options=[("gauche", "Gauche"), ("droite", "Droite")]),
        P("retrait", u"Retrait depuis la façade", "length", D["retrait"], 0.0, 1.0),
        P("cadre", u"Largeur du cadre", "length", D["cadre"], 0.03, 0.15),
        P("appui", u"Appui extérieur", "bool", D["appui"]),
        P("angle", u"Vantaux dessinés ouverts (degrés)", "real", D["angle"], 0.0, 170.0),
    ]
    matieres = [_matiere("mat_vitrage", u"Vitrage"), _matiere("mat_cadre", u"Cadre (dormant et ouvrants)"), _matiere("mat_appui", u"Appui extérieur")]
    return general, [(u"Dimensions et ouverture", champs), (u"Matières", matieres), (u"Avancé", avance)]


def _contraindre(vals, changed=""):
    r = M.normaliser(vals)
    r["allege"] = max(0.0, float(vals.get("allege", ALLEGE)))
    return r


def spec(_nom=""):
    general, tabs = _champs()
    lib = bibliotheque()
    meta = gdl_lib.meta_of(lib.find(M.OBJETS["rect"])) if lib is not None else {}
    return {"id": ID, "name": u"Fenêtre", "dialog_title": u"Fenêtre", "general": general, "tabs": tabs,
            "constrain": _contraindre, "build": lambda v: calcul(v)[0], "habiller": habiller, "version": gdl_lib.version_moteur() + M.VERSION,
            "meta": meta, "creer": lambda _s: commande()}


def familles():
    """Entrée du sélecteur : une seule tuile, les formes se choisissent dans l'outil."""
    return {CATEGORIE: {u"Fenêtre dans un mur": [("", PREFIX, None, "Essentiel", "Curiosity")]}}


def dialogue(vals):
    """Dialogue de réglages prêt à montrer (élévation vue de face plutôt qu'en axonométrie)."""
    s = spec()
    doc = sc.doc
    dlg = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], vals, core.unit_factor(doc),
                             core.unit_label(doc), _contraindre, apercu)
    dlg.view.de_face()
    return dlg


def demander(vals):
    repere = gdl_garde.marque()
    dlg = dialogue(vals)
    try:
        return dlg.values if dlg.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow) else None
    finally:
        dlg.timer.Stop()
        dlg.view.fermer()
        gdl_garde.liberer(repere, dlg, dlg.timer)


# ----------------------------------------------------------------------------
# Fenêtres posées (interface attendue par gdl_mur_hote)
# ----------------------------------------------------------------------------
def est_fenetre(obj):
    return obj is not None and obj.ObjectType == rdo.ObjectType.InstanceReference and \
        obj.Attributes.GetUserString(core.USER_ID) == ID


def fenetres(doc):
    st = rdo.ObjectEnumeratorSettings()
    st.ObjectTypeFilter = rdo.ObjectType.InstanceReference
    st.HiddenObjects = st.LockedObjects = True    # masquée ou verrouillée, une fenêtre garde son trou
    return [o for o in doc.Objects.GetObjectList(st) if est_fenetre(o)]


def reglages(obj):
    return M.normaliser(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))


def hauteur(obj):
    r = reglages(obj)
    return min(r["h"], r["petit"]) if r["forme"] != "rect" else r["h"]


def volumes(obj, k, pied, debords=(0.0, 0.0)):
    txt, r = obj.Attributes.GetUserString(TROUS), reglages(obj)
    trous = json.loads(txt) if txt else calcul(r)[1]
    return gdl_mur.volumes_trous(gdl_mur_plan.prolonger(trous, r["mur"], r["retrait"], *debords), k, pied)


def demi_largeur(obj):
    return reglages(obj)["l"] / 2


def _attributs(attr, s, reg):
    core._tag(attr, s, reg)
    attr.SetUserString(TROUS, json.dumps(calcul(reg)[1]))
    return attr


def poser(doc, reg, allege, mur):
    """Pose une fenêtre sans toucher au mur. mur : (origine au pied, normale extérieure, épaisseur, id)."""
    k = core.unit_factor(doc)
    o, n, e = mur[:3]
    reg = M.normaliser(dict(reg, mur=round(e / k, 4)))
    s = spec()
    idx, _nom = core.ensure_definition(doc, s, reg)
    xf = gdl_mur.repere(rg.Point3d(o.X, o.Y, o.Z + allege * k) - n * (reg["retrait"] * k), n)
    return doc.Objects.AddInstanceObject(idx, xf, _attributs(rdo.ObjectAttributes(), s, reg))


def remplacer(doc, obj, reg):
    """Refait la fenêtre avec d'autres réglages, à la même place et en gardant son identifiant."""
    s, ancien, oid = spec(), obj.InstanceDefinition, obj.Id
    idx, nom = core.ensure_definition(doc, s, reg)
    if nom != ancien.Name:
        doc.Objects.ReplaceInstanceObject(oid, idx)
    doc.Objects.ModifyAttributes(oid, _attributs(doc.Objects.FindId(oid).Attributes.Duplicate(), s, reg), True)
    if nom != ancien.Name:
        core.effacer_bloc(doc, ancien, ID)
    return doc.Objects.FindId(oid)


def ajuster(doc, obj, epaisseur, retrait, _pied=None):
    """La fenêtre a changé de mur, ou a été enfoncée dans le sien : épaisseur et retrait relus."""
    reg = reglages(obj)
    if abs(reg["mur"] - epaisseur) < 1e-3 and abs(reg["retrait"] - retrait) < 1e-3:
        return obj
    nouveau = M.normaliser(dict(reg, mur=round(epaisseur, 4), retrait=round(retrait, 4)))
    if nouveau == reg or bibliotheque() is None:
        return obj
    return remplacer(doc, obj, nouveau)


# ----------------------------------------------------------------------------
# Mise à jour du mur, tout de suite ou quand une fenêtre bouge
# ----------------------------------------------------------------------------
_DEDANS = [False]


def actualiser(doc, titre=u"Trous des fenêtres et des portes"):
    """Remet d'accord les courbes, les fenêtres et les trous, en un seul pas d'annulation. Rend le bilan de gdl_mur_hote, plus
    « courbes » (bilan de gdl_fenetre_courbe.suivre) et « pas » (numéro du pas, 0 si un autre était ouvert)."""
    import gdl_fenetre_courbe
    if _DEDANS[0]:
        return None
    _DEDANS[0], avant = True, sc.doc
    rec = doc.BeginUndoRecord(titre)
    try:
        sc.doc = doc
        courbes = gdl_fenetre_courbe.suivre(doc)
        bilan = gdl_mur_hote.mettre_a_jour(doc, _MOI, Rhino.RhinoApp.WriteLine)
        if gdl_fenetre_courbe.a_suivre(doc):         # un mur déplacé a emmené ses fenêtres : leurs courbes aussi
            gdl_fenetre_courbe.suivre(doc)
        return dict(bilan, courbes=courbes, pas=rec)
    finally:
        _DEDANS[0] = False
        sc.doc = avant
        if rec:
            doc.EndUndoRecord(rec)
        doc.Views.Redraw()


def _moteur(obj):
    """Le module qui sait refaire cette ouverture : celui-ci (fenêtres d'avant la 0.5.3), gdl_fenetre_courbe (d'après une courbe) ou gdl_porte."""
    if est_fenetre(obj):
        return _ICI
    import gdl_fenetre_courbe
    return gdl_fenetre_courbe._outil(obj)


class _Ici(object):
    hauteur = staticmethod(hauteur)
    demi_largeur = staticmethod(demi_largeur)
    ajuster = staticmethod(ajuster)
    volumes = staticmethod(volumes)


_ICI = _Ici()


def une_fenetre(obj):
    """Vrai pour une fenêtre de l'un ou l'autre moteur, et pour une porte (gdl_porte) : un mur peut les porter ensemble."""
    if est_fenetre(obj):
        return True
    import gdl_fenetre_courbe
    return gdl_fenetre_courbe._outil(obj) is not None


class _Moi(object):
    """gdl_mur_hote appelle ces fonctions (IronPython ne garde pas le module sous la main partout)."""

    def fenetres(self, doc):
        st = rdo.ObjectEnumeratorSettings()
        st.ObjectTypeFilter = rdo.ObjectType.InstanceReference
        st.HiddenObjects = st.LockedObjects = True    # masquée ou verrouillée, une fenêtre garde son trou
        return [o for o in doc.Objects.GetObjectList(st) if une_fenetre(o)]

    def hauteur(self, obj):
        return _moteur(obj).hauteur(obj)

    def demi_largeur(self, obj):
        return _moteur(obj).demi_largeur(obj)

    def ajuster(self, doc, obj, epaisseur, retrait, pied=None):
        return _moteur(obj).ajuster(doc, obj, epaisseur, retrait, pied)

    def volumes(self, obj, k, pied, debords=(0.0, 0.0)):
        return _moteur(obj).volumes(obj, k, pied, debords)


_MOI = _Moi()


class Veille(object):
    """Note les fenêtres, les murs percés et les courbes de fenêtre qui changent ; tout est remis d'accord à la fin de la commande.

    Annulation. Ce rattrapage est un second pas, posé sur celui de l'utilisateur (sa cause). Ctrl+Z défait le second : la veille défait
    aussitôt le premier, et Ctrl+Y les refait de même. L'historique de Rhino reste complet. (Travailler sans enregistrement laisserait deux
    objets superposés après une annulation : vu le 30/12/2026.) Rhino renumérote un pas annulé ou refait : self.noms garde le premier numéro.
    Pendant une annulation rien n'est noté : Rhino remet lui-même le mur, la fenêtre et la courbe.

    Les autres objets liés à une courbe (gdl_lien) sont refaits par gdl_lien_maj.py, que le plugin lance au repos : la veille lui dit quelles
    courbes ont changé et par quel pas (liens), et apparie son pas de la même façon (suivre_courbes)."""
    TYPES = (rdo.ObjectType.InstanceReference, rdo.ObjectType.Brep, rdo.ObjectType.Extrusion, rdo.ObjectType.Curve)

    def __init__(self, avant=None):
        self.a_faire = self.cause = self.debut = self.fini = self.purge = None
        self.annulation = False    # Ctrl+Z ou Ctrl+Y en cours (RhinoDoc.UndoActive reste vrai hors annulation)
        self.paires = dict(getattr(avant, "paires", {}))     # {(document, notre pas): pas de l'utilisateur}
        self.noms = dict(getattr(avant, "noms", {}))         # {(document, numéro): premier numéro}
        self.copie = getattr(avant, "copie", None)           # (document, pas) : un objet lié à une courbe vient peut-être d'être copié
        self.liens = dict(getattr(avant, "liens", {}))       # {document: (courbes et surfaces suivies qui ont changé, pas de l'utilisateur)}
        self.relais = []
        d = Rhino.RhinoDoc
        self._brancher(d, "AddRhinoObject", lambda s, e: self.noter(e.TheObject))
        self._brancher(d, "DeleteRhinoObject", lambda s, e: self.noter(e.TheObject))
        self._brancher(d, "UndeleteRhinoObject", lambda s, e: self.noter(e.TheObject))
        self._brancher(d, "ReplaceRhinoObject", lambda s, e: self.remplacer(e.NewRhinoObject, e.Document, e.ObjectId))
        self._brancher(Rhino.RhinoApp, "Idle", lambda s, e: self.faire())
        self._brancher(Rhino.Commands.Command, "UndoRedo", lambda s, e: self.annuler(e))

    def _brancher(self, source, evenement, f):
        def g(s, e):
            try:
                f(s, e)
            except Exception as ex:   # une exception non rattrapée dans un gestionnaire ferme Rhino
                self.a_faire = None
                Rhino.RhinoApp.WriteLine("Curiosity : suivi des fenêtres, %s" % ex)
        if evenement == "AddRhinoObject":
            source.AddRhinoObject += g
        elif evenement == "DeleteRhinoObject":
            source.DeleteRhinoObject += g
        elif evenement == "UndeleteRhinoObject":
            source.UndeleteRhinoObject += g
        elif evenement == "ReplaceRhinoObject":
            source.ReplaceRhinoObject += g
        elif evenement == "UndoRedo":
            source.UndoRedo += g
        else:
            source.Idle += g
        self.relais.append((source, evenement, g))

    def arreter(self):
        for source, evenement, g in self.relais:
            if evenement == "AddRhinoObject":
                source.AddRhinoObject -= g
            elif evenement == "DeleteRhinoObject":
                source.DeleteRhinoObject -= g
            elif evenement == "UndeleteRhinoObject":
                source.UndeleteRhinoObject -= g
            elif evenement == "ReplaceRhinoObject":
                source.ReplaceRhinoObject -= g
            elif evenement == "UndoRedo":
                source.UndoRedo -= g
            else:
                source.Idle -= g
        self.relais = []

    def annuler(self, e):
        n = int(e.UndoSerialNumber)
        if e.IsBeginRecording:
            self.debut = n
        elif e.IsPurgeRecord:
            self.purge = n
        elif e.IsBeginUndo or e.IsBeginRedo:
            self.annulation = True
        elif e.IsEndUndo or e.IsEndRedo:
            self.annulation = False
            doc = self._document()
            if doc is not None:          # le pas n devient le pas self.debut, à refaire ou à annuler de nouveau
                nom = self.noms.pop((doc, n), n)
                self.noms[doc, self.debut] = nom
                self.fini = (bool(e.IsEndUndo), doc, nom)

    def _document(self):
        """Numéro du document où l'annulation a lieu (l'événement ne le dit pas), parmi ceux où un de nos pas est posé."""
        for n in set(d for d, _p in self.paires):
            doc = Rhino.RhinoDoc.FromRuntimeSerialNumber(n)
            if doc is not None and int(doc.CurrentUndoRecordSerialNumber) == self.debut:
                return n
        return None

    def _suite(self):
        """(annuler ?, document, pas) à enchaîner sur ce que l'utilisateur vient d'annuler ou de refaire, ou None."""
        annule, doc, nom = self.fini
        if annule:
            pas = self.paires.get((doc, nom))
        else:
            pas = next((p for (d, p), c in self.paires.items() if d == doc and c == nom), None)
        return None if pas is None else (annule, doc, pas)

    def _pas(self, doc, annule):
        ok = doc.Undo() if annule else doc.Redo()
        n = doc.CurrentUndoRecordSerialNumber        # hors d'une commande, Rhino laisse le pas ouvert
        if n:
            doc.EndUndoRecord(n)
        return ok

    def enchainer(self):
        doc = None
        while self.fini is not None:                     # un geste a pu entraîner deux des nôtres : une fenêtre et un autre objet lié
            suite, self.fini = self._suite(), None
            d = Rhino.RhinoDoc.FromRuntimeSerialNumber(suite[1]) if suite else None
            if d is None:
                break
            doc = d
            if self._pas(doc, suite[0]) and self.fini is not None and self.fini[2] != suite[2]:
                self._pas(doc, not suite[0])         # un autre pas s'était glissé entre les deux : on le remet
                self.fini = None
        if doc is not None:
            doc.Views.Redraw()

    def apparier(self, n, pas, cause):
        """Le pas « pas » est la suite de « cause », ou de ce que cette cause a déjà entraîné."""
        if not pas or not cause or self.purge == pas:    # un pas vide est jeté par Rhino
            return
        cause = self.noms.get((n, cause), cause)
        suite = cause
        while suite is not None:
            cause, suite = suite, next((p for (d, p), c in self.paires.items() if d == n and c == suite), None)
        self.paires[n, pas] = cause

    def remplacer(self, obj, doc, ident):
        """Un objet a pris la place d'un autre : s'il est suivi (gdl_lien), sa courbe est à traiter. ident : la forme nouvelle n'a pas toujours
        encore le sien à ce moment (Objects.Replace : identifiant vide, vu dans Rhino 9)."""
        if not (_DEDANS[0] or self.annulation or obj is None or doc is None or doc.IsOpening):
            import gdl_lien
            if str(ident).lower() in (doc.Strings.GetValue(gdl_lien.SECTION, gdl_lien.INDEX) or "").lower():
                n = doc.RuntimeSerialNumber
                self.liens[n] = (self.liens.get(n, ((), None))[0] + (str(ident),), int(doc.CurrentUndoRecordSerialNumber) or None)
        self.noter(obj, doc, ident)

    def noter(self, obj, doc=None, ident=None):
        if _DEDANS[0] or self.annulation or obj is None or obj.ObjectType not in self.TYPES:
            return
        doc = doc or obj.Document
        if doc is None or doc.IsOpening:
            return
        pas = int(doc.CurrentUndoRecordSerialNumber) or None
        if obj.ObjectType == rdo.ObjectType.InstanceReference:
            import gdl_lien
            if gdl_lien.copie_possible(obj, ident):
                self.copie = (doc.RuntimeSerialNumber, pas)
        if self.a_faire == doc.RuntimeSerialNumber and pas == self.cause:
            return
        if obj.ObjectType == rdo.ObjectType.Curve:
            suivie = str(ident or obj.Id).lower() in (doc.Strings.GetValue("Curiosity", "courbes_liees") or "").lower()
        else:
            suivie = une_fenetre(obj) or obj.Attributes.GetUserString(gdl_mur_hote.CLE)
        if suivie:
            self.signaler(doc, pas)

    def signaler(self, doc, pas=None):
        self.a_faire, self.cause = doc.RuntimeSerialNumber, pas

    def faire(self):
        if _DEDANS[0] or (self.a_faire is None and self.fini is None and self.copie is None) or Rhino.Commands.Command.InCommand():
            return
        if self.fini is not None:
            self.enchainer()
        if self.copie is not None:
            (n, cause), self.copie = self.copie, None
            doc = Rhino.RhinoDoc.FromRuntimeSerialNumber(n)
            if doc is not None:
                self.apparier(n, separer_copies(doc), cause)
        if self.a_faire is None:
            return
        n, cause = self.a_faire, self.cause
        self.a_faire = self.cause = None
        doc = Rhino.RhinoDoc.FromRuntimeSerialNumber(n)
        if doc is None:
            return
        self.apparier(n, (actualiser(doc) or {}).get("pas"), cause)


def veiller():
    """Un seul suivi par session de Rhino ; relancé à chaque commande pour suivre le code en place."""
    v = sc.sticky.get(VEILLE)
    if v is not None:
        v.arreter()
    sc.sticky[VEILLE] = Veille(v)


def signaler(doc, pas=None):
    """Demande une remise d'accord au prochain repos ; lance le suivi s'il ne l'est pas encore."""
    if not hasattr(sc.sticky.get(VEILLE), "signaler"):
        veiller()
    sc.sticky[VEILLE].signaler(doc, pas or sc.sticky[VEILLE].cause)


def separer_copies(doc):
    """Un objet lié à une courbe a été copié : la copie suit la courbe copiée avec elle, ou plus rien (gdl_lien). Rend le numéro du pas, ou None."""
    import gdl_lien
    if _DEDANS[0] or not gdl_lien.a_separer(doc):
        return None
    _DEDANS[0] = True
    rec = doc.BeginUndoRecord(u"Copie d'un objet lié")
    try:
        gdl_lien.separer_copies(doc)
    finally:
        _DEDANS[0] = False
        if rec:
            doc.EndUndoRecord(rec)
    return rec


def suivre_courbes(doc, ids):
    """Objets liés refaits d'après leurs courbes modifiées, en un pas d'annulation enchaîné sur celui de l'utilisateur. ids : ce que le plugin a vu
    changer ; il ne distingue pas une annulation, la veille si : rien n'est refait après un Ctrl+Z ou un Ctrl+Y. Rend le bilan, ou None."""
    import gdl_lien
    v = sc.sticky.get(VEILLE)
    if hasattr(v, "liens"):
        ids, cause = v.liens.pop(doc.RuntimeSerialNumber, (None, None))
        if not ids:
            return None
    else:                                    # première courbe touchée de la session : son pas est le dernier
        veiller()
        v, cause = sc.sticky[VEILLE], int(doc.NextUndoRecordSerialNumber) - 1
    if _DEDANS[0]:
        return None
    _DEDANS[0], avant = True, doc.UndoRecordingEnabled
    doc.UndoRecordingEnabled = True          # le plugin l'a coupé ; sans pas à nous, annuler laisserait deux objets superposés
    rec = doc.BeginUndoRecord(u"Suivre la courbe")
    try:
        return gdl_lien.mettre_a_jour(doc, ids)
    finally:
        _DEDANS[0] = False
        if rec:
            doc.EndUndoRecord(rec)
        doc.UndoRecordingEnabled = avant
        v.apparier(doc.RuntimeSerialNumber, rec, cause)


def reprendre(doc):
    """À chaque lancement de Curiosity : si le fichier contient des murs percés, reprend leur suivi."""
    if gdl_mur_hote.murs_suivis(doc):
        actualiser(doc)
        veiller()
    elif doc.Strings.GetValue("Curiosity", "courbes_liees") and sc.sticky.get(VEILLE) is None:
        veiller()                            # fichier rouvert : les copies des objets liés sont vues


# ----------------------------------------------------------------------------
# Commandes
# ----------------------------------------------------------------------------
def _mur_volume(oid):
    g = rs.coercegeometry(oid)
    b = gdl_mur_hote._brep(g)
    return b if b is not None and b.IsSolid else None


def position_au_point(mur, pt):
    """Point sur (ou près de) la face extérieure du mur -> (origine au pied, normale, épaisseur, id), ou None."""
    brep = _mur_volume(mur)
    r = gdl_mur.mur_solide(brep, rg.Point3d(pt)) if brep is not None else None
    if r is None:
        return None
    o, n, e = r
    return rg.Point3d(o.X, o.Y, brep.GetBoundingBox(True).Min.Z), n, e, mur


def _position(mur):
    """Point cliqué sur la face extérieure du mur -> (origine au pied, normale, épaisseur, id), ou None."""
    brep = _mur_volume(mur)
    gp = Rhino.Input.Custom.GetPoint()
    gp.SetCommandPrompt(u"Milieu de la fenêtre, sur la face extérieure du mur (Entrée pour finir)")
    gp.Constrain(brep, -1, -1, False)
    gp.AcceptNothing(True)
    if gp.Get() != Rhino.Input.GetResult.Point:
        return None
    r = position_au_point(mur, gp.Point())
    if r is None:
        Rhino.RhinoApp.WriteLine(u"Curiosity : cliquer sur une face verticale du mur.")
        return _position(mur)
    return r


def _biblio_ou_message():
    if bibliotheque() is None:
        rs.MessageBox(message_absente(), 0, u"Fenêtre")
        return False
    return True


def commande(choisis=None):
    """Réglages, puis pose dans un mur, autant de fois qu'on clique. choisis : objets déjà sélectionnés."""
    if not _biblio_ou_message():
        return
    doc = sc.doc
    vals = dict(M.DEFAUTS, allege=ALLEGE)
    vals.update(sc.sticky.get(DERNIERS) or {})
    vals = demander(vals)
    if vals is None:
        return
    sc.sticky[DERNIERS] = dict(vals)
    mur = next((o for o in choisis or [] if _mur_volume(o) is not None), None)
    while mur is None:
        mur = rs.GetObject(u"Mur (volume fermé)", rs.filter.polysurface | rs.filter.extrusion)
        if mur is None:
            return
        if _mur_volume(mur) is None:
            Rhino.RhinoApp.WriteLine(u"Curiosity : ce mur n'est pas un volume fermé, il ne peut pas être percé.")
            mur = None
    rs.UnselectAllObjects()
    veiller()
    while True:
        p = _position(mur)
        if p is None:
            return
        poser_et_percer(doc, vals, p)


def poser_et_percer(doc, vals, position):
    rec = doc.BeginUndoRecord(u"Fenêtre")
    _DEDANS[0] = True
    try:
        oid = poser(doc, vals, vals["allege"], position)
    finally:
        _DEDANS[0] = False
    try:
        actualiser(doc)
    finally:
        if rec:
            doc.EndUndoRecord(rec)
    return oid


def reglages_poses(doc, obj):
    """Réglages d'une fenêtre posée, allège comprise (mesurée depuis le pied de son mur)."""
    bas = gdl_mur_hote.bas_du_mur(doc, obj, hauteur(obj))
    return dict(reglages(obj), allege=round((obj.InstanceXform.M23 - (bas or 0.0)) / core.unit_factor(doc), 4))


def modifier(oid):
    """Rouvre les réglages d'une fenêtre posée et la refait ; le mur est repercé."""
    if not _biblio_ou_message():
        return
    doc = sc.doc
    obj = doc.Objects.FindId(rs.coerceguid(oid))
    actualiser(doc)                  # retrait, épaisseur et mur à jour avant de montrer les réglages
    obj = doc.Objects.FindId(obj.Id)
    avant = reglages_poses(doc, obj)
    vals = demander(dict(avant))
    veiller()
    if vals is None:
        return
    appliquer(doc, obj, avant, vals)


def appliquer(doc, obj, avant, vals):
    """Réglages modifiés -> fenêtre refaite, déplacée si l'allège ou le retrait changent, mur repercé."""
    k, oid = core.unit_factor(doc), obj.Id
    rec = doc.BeginUndoRecord(u"Modifier la fenêtre")
    _DEDANS[0] = True
    try:
        reg = M.normaliser(dict(vals, mur=avant["mur"]))
        n = rg.Vector3d(0, 1, 0)
        n.Transform(obj.InstanceXform)
        d = n * ((avant["retrait"] - reg["retrait"]) * k) + rg.Vector3d(0, 0, (vals["allege"] - avant["allege"]) * k)
        if not d.IsTiny(1e-6 * k):
            doc.Objects.Transform(oid, rg.Transform.Translation(d), True)
        remplacer(doc, doc.Objects.FindId(oid), reg)
    finally:
        _DEDANS[0] = False
    try:
        actualiser(doc)
    finally:
        if rec:
            doc.EndUndoRecord(rec)
    rs.SelectObject(oid)
