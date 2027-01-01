# -*- coding: utf-8 -*-
"""
gdl_core : moteur commun des objets paramétriques GDL portés sur Rhino.

Principe : une définition de bloc par jeu de paramètres. Les paramètres sont
stockés en JSON dans l'instance (user text). Modifier = régénérer la définition
et remplacer l'instance en gardant sa position.
Conventions GDL conservées : noms de paramètres, longueurs en mètres en interne.
"""
from __future__ import division, print_function, absolute_import
import os, sys, re, json, hashlib, math
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_garde
import gdl_quads
from gdl_garde import protege
IRONPYTHON = sys.platform == "cli"  # Rhino 7 : json et accents, voir gdl/library.py
import System
import Eto.Forms as ef
import Eto.Drawing as ed
from System.Drawing import Color

USER_ID = "GDL_ID"
USER_PARAMS = "GDL_PARAMS"
GUIDE_LAYER = "GDL Encombrement"


# ----------------------------------------------------------------------------
# Description des paramètres (calquée sur paramlist.xml)
# ----------------------------------------------------------------------------
class P(object):
    """kind : length | int | real | bool | color | string | title"""
    def __init__(self, name, label, kind, default=None, lo=None, hi=None, options=None):
        self.name, self.label, self.kind = name, label, kind
        self.default, self.lo, self.hi = default, lo, hi
        self.options = options or []   # kind "choice" : [(valeur, libellé)] ; kind "widget" : fabrique
        self.avance = False            # True : rangé dans « Réglages avancés » (dépliés par défaut)
        self.pleine_ligne = False      # widget sur toute la largeur, libellé au-dessus


def avance(p):
    """Marque un paramètre comme réglage avancé (groupe « Réglages avancés » de son onglet, déplié par défaut ; pas de
    groupe si l'onglet n'a aucun réglage de base : voir groupes)."""
    p.avance = True
    return p


def groupes(params):
    """(réglages montrés, réglages du groupe repliable) d'un onglet. Un groupe « Réglages avancés » n'a de sens que sous des
    réglages de base : s'il n'y en a pas (des titres au plus), tout est montré directement, dans l'ordre déclaré."""
    base = [p for p in params if not getattr(p, "avance", False)]
    if all(p.kind == "title" for p in base):
        return list(params), []
    return base, [p for p in params if getattr(p, "avance", False)]


def defaults_of(tabs, general):
    vals = {}
    for p in general:
        vals[p.name] = p.default
    for _t, sections in tabs:
        for p in sections:
            if p.kind != "title":
                vals[p.name] = p.default
    return vals


# ----------------------------------------------------------------------------
# Unités : GDL en mètres, document Rhino dans son unité
# ----------------------------------------------------------------------------
def unit_factor(doc):
    return Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)


def unit_label(doc):
    return {Rhino.UnitSystem.Millimeters: "mm", Rhino.UnitSystem.Centimeters: "cm",
            Rhino.UnitSystem.Meters: "m"}.get(doc.ModelUnitSystem, str(doc.ModelUnitSystem))


# ----------------------------------------------------------------------------
# Boîte de dialogue : même organisation que dans Archicad (onglets)
# ----------------------------------------------------------------------------
SWAP = "__changer_de_type__"  # renvoyé par ask_options quand on demande un autre type d'objet


def decimales(k):
    """Décimales d'un champ de longueur dans une unité (k par mètre) : au moins le millimètre. Eto arrondit la valeur à ce qu'il
    affiche ; avec une décimale partout, une marche de 0,165 m devenait 0,2 m dans un dessin en mètres."""
    return max(0, 3 - int(math.floor(math.log10(k) + 1e-9)))


class OptionsDialog(ef.Dialog[bool]):
    """Aperçu et contrôle à gauche, réglages à droite, un onglet à la fois. Ce qu'on montre et comment vient de gdl_habillage ;
    les réglages (ctrl, _collect, _push) n'en dépendent pas : un champ jamais montré garde et rend sa valeur."""
    HAUT, HAUT_MAXI = 330, 560          # colonne de droite

    def __init__(self, title, general, tabs, values, k, ulabel, constrain, preview=None, type_label=None, habillage=None, blocs=None):
        ef.Dialog[bool].__init__(self)
        import gdl_apercu, gdl_habillage, gdl_options
        self.O = gdl_options
        self.swap = False
        self.preview_fn = preview
        self.blocs, self.ligne_blocs = blocs, None      # gdl_blocs_fenetre : objet posé, fait de blocs du dessin
        self.Title = title
        self.Padding = ed.Padding(12)
        self.Resizable = False
        self.k, self.ulabel, self.constrain = k, ulabel, constrain
        self.values = dict(values)
        self.changed, self._quiet = "", False
        self.general, self.tabs = general, tabs
        self.habits = h = habillage or gdl_habillage.pour({"general": general, "tabs": tabs})
        self.ctrl, self.rangs, self.lettres, self.dits, self.titres = {}, {}, {}, {}, []
        self.repetes, self.actif, self.onglet, self.sans = [], None, 0, frozenset()
        # couleur réglée à part avant la 0.5.7 (« libre ») : gardée et rendue, mais réglée maintenant dans sa matière
        self.anciennes = frozenset(p.matiere.ancien[1] for p in self._params() if getattr(p, "matiere", None) is not None and p.matiere.ancien)
        self.depart = None      # champ qui a le curseur à l'ouverture : pas encore un choix, rien en bleu dans l'aperçu
        # onglet Variation : tant que « ce qui varie » est sur « Aucune variation », les autres
        # champs de l'onglet sont grisés (ils seraient sans effet)
        self.interrupteurs = []
        for _t, ps in tabs:
            if ps and ps[0].kind == "choice" and any(
                    v == "" and str(l).startswith("Aucune variation") for v, l in (ps[0].options or [])):
                self.interrupteurs.append((ps[0].name, [q.name for q in ps[1:]]))

        layout = ef.DynamicLayout()
        layout.Spacing = ed.Size(6, 8)

        # objet déjà posé : on peut changer de type sans le supprimer
        if type_label:
            lab = ef.Label()
            lab.Text = "Type : " + type_label
            lab.Font = ed.Fonts.Sans(11, ed.FontStyle.Bold)
            lab.VerticalAlignment = ef.VerticalAlignment.Center
            btn = ef.Button()
            btn.Text = "Changer de type…"
            btn.Click += protege(self._on_swap)
            layout.AddSeparateRow(lab, None, btn)
        if h["images"]:
            layout.AddSeparateRow(self._images(h["images"]), None)

        # aperçu en volume ; filaire si ce Rhino n'a pas le contrôle de vue
        self.view = None
        if preview is not None:
            self.view = gdl_apercu.creer(gdl_options.GAUCHE)
            if self.view is None:
                self.view = PreviewView()
                self.view.Size = ed.Size(gdl_options.GAUCHE, gdl_options.GAUCHE)

        droite = self._colonne(layout)
        # le contrôle prend le règlement choisi : construit après les champs
        self.bandeau = None
        if h["controle"]:
            self.bandeau = gdl_options.Bandeau().configurer(self._regle(h["regle"]), {"reglement": 4, "usage": 1}.get(h["regle"], 0))
        self.timer = ef.UITimer()
        self.timer.Interval = 0.35
        self.timer.Elapsed += protege(self._refresh, muet=True)
        gauche = ef.TableLayout()
        gauche.Spacing = ed.Size(0, 8)
        if self.view is not None:
            if self.bandeau is not None:
                self.view.Size = ed.Size(gdl_options.GAUCHE, 300)
            gauche.Rows.Add(ef.TableRow(ef.TableCell(self.view, True)))
        if self.bandeau is not None:
            gauche.Rows.Add(ef.TableRow(ef.TableCell(self.bandeau, True)))
        fin = ef.TableRow()
        fin.ScaleHeight = True          # la place en trop va dessous
        gauche.Rows.Add(fin)
        if self.view is not None or self.bandeau is not None:
            duo = ef.TableLayout()
            duo.Spacing = ed.Size(12, 0)
            duo.Rows.Add(ef.TableRow(ef.TableCell(gauche, False), ef.TableCell(droite, True)))
            layout.AddRow(duo)
        else:
            layout.AddRow(droite)
        self._hook()
        self._refresh(None, None)

        ok = ef.Button()
        ok.Text = "OK"
        ok.Click += protege(self._on_ok)
        cancel = ef.Button()
        cancel.Text = "Annuler"
        cancel.Click += protege(self._on_cancel)
        self.DefaultButton = ok
        self.AbortButton = cancel
        layout.AddSeparateRow(None, cancel, ok)
        self.Content = layout

    # -- mise en page
    def _images(self, im):
        nom, valeurs = im["nom"], im.get("valeurs")
        nombre = len(im["choix"])
        c = self.O.ChoixImages().configurer(
            im["choix"], im["courant"],
            (lambda v: self._appliquer({nom: v}, nom)) if nom else (lambda v: self._appliquer(valeurs(v, self._collect()), "")),
            self.O.GAUCHE + 12 + self.O.LARGEUR, 84 if nombre <= 8 else 74)
        self.repetes.append(c)
        return c

    def _colonne(self, layout):
        """Réglages généraux, onglets, schéma et champs. Ce qui est plus large que la colonne va au-dessus, dans layout."""
        h, O = self.habits, self.O
        image = h["images"]["nom"] if h["images"] else None
        caches = [p for p in self._params() if p.name == image or p.name in h["caches"]]
        col = ef.DynamicLayout()
        col.Spacing = ed.Size(0, 8)
        pages = []                       # [(titre, icône, contrôle, noms, hauteur estimée)]
        if h["onglets"]:
            par_nom = dict((p.name, p) for p in self._params())
            if h["dessus"]:
                layout.AddRow(self._section([par_nom[n] for n in h["dessus"]]))
            rang = self._rang_blocs([[n for _g, ns in o[2] for n in ns] for o in h["onglets"]])
            for i, (titre, ic, groupes_) in enumerate(h["onglets"]):
                t = self._pile()
                noms = [n for _g, ns in groupes_ for n in ns]
                if i == rang:
                    self._blocs(t)
                for g, ns in groupes_:
                    if g:
                        self.titres.append((self._titre(t, g), ns))
                    self._champs(t, [par_nom[n] for n in ns], titre in h["schemas"])
                vide = ef.Label()
                vide.Text = h["vides"].get(titre, "Rien à régler ici avec les choix faits.")
                vide.Visible = False
                t.AddRow(vide)
                t.Add(None)
                pages.append((titre, ic, t, noms, vide))
        else:
            larges = [p for p in self.general if p.pleine_ligne]
            if larges:
                layout.AddRow(self._section(larges))
            reste = [p for p in self.general if not p.pleine_ligne and p.name != image]
            onglets = [(t, [p for p in ps if p.name != image]) for t, ps in self.tabs]
            if len(reste) > 3 and onglets:      # trop pour rester au-dessus des onglets
                onglets.insert(0, ("Général", reste))
                reste = []
            if reste and onglets:
                col.AddRow(self._section(reste))
            elif reste:
                onglets = [("", reste)]
            import gdl_habillage
            rang = self._rang_blocs([[p.name for p in ps] for _t, ps in onglets])
            for i, (t, ps) in enumerate(onglets):
                pages.append((t, gdl_habillage.icone_de(t), self._section(ps, i == rang), [p.name for p in ps], None))
        self.pages = pages
        self.barre = None
        if len(pages) > 1:
            self.barre = O.Onglets().configurer([(p[0], p[1]) for p in pages], self._ouvrir)
            col.AddRow(self.barre)
        self.schema = None
        if h["schemas"]:
            self.schema = O.Schema().configurer(self._viser, h["haut"])
            col.AddRow(self.schema)
        pile = ef.DynamicLayout()
        for i, p in enumerate(pages):
            p[2].Visible = i == 0
            pile.AddRow(p[2])
        if caches:                       # montrés autrement (images, contrôle) : le champ existe, sa ligne est repliée
            t = self._pile()
            self._champs(t, caches, False)
            t.Visible = False
            pile.AddRow(t)
        pile.Add(None)                   # pousse tout en haut : sur Mac, un contenu plus court que la vue se range en bas
        zone = ef.Scrollable()
        zone.Border = System.Enum.Parse(ef.BorderType, "None")
        zone.ExpandContentHeight = True
        # largeur fixe, barre verticale comptée : élargie à la vue, la page dépasse d'un pixel et une barre horizontale paraît (Mac)
        zone.ExpandContentWidth = False
        pile.Width = O.LARGEUR - 18
        zone.Content = pile
        nombre = max([len(p[3]) for p in pages] or [0])
        tout = self.HAUT_MAXI + (h["haut"] or 150) - 150 if h["onglets"] else min(self.HAUT_MAXI, max(self.HAUT, 60 + 30 * nombre))
        pris = (O.Onglets.HAUT + 8 if self.barre is not None else 0) + (self.schema.haut + 8 if self.schema is not None else 0)
        tout = h["hauteur"] or tout
        self.zone, self.pris, self.tout = zone, pris, tout
        zone.Size = ed.Size(O.LARGEUR, tout - pris)
        col.AddRow(zone)
        return col

    # -- blocs du dessin
    def _rang_blocs(self, pages):
        if self.blocs is None:
            return -1
        import gdl_blocs_fenetre
        return gdl_blocs_fenetre.onglet(pages, self.blocs.roles)

    def _blocs(self, t):
        """En tête d'un onglet : « Mettre à jour depuis le bloc » et, dessous, ce qui a changé ou ce qui vient d'être fait."""
        import gdl_blocs_fenetre
        b = self.bouton_blocs = ef.Button()
        b.Text = gdl_blocs_fenetre.TITRE
        b.Click += protege(self._on_blocs)
        d = self.dit_blocs = ef.Label()
        d.Font = ed.Fonts.Sans(9)
        d.Wrap = ef.WrapMode.Word
        d.Width = self.O.LARGEUR - 40
        r = self.ligne_blocs = ef.TableLayout()
        r.Padding = ed.Padding(0, 6, 0, 8)
        r.Spacing = ed.Size(0, 5)
        cote = ef.TableLayout()          # le bouton garde sa largeur
        cote.Rows.Add(ef.TableRow(ef.TableCell(b, False), ef.TableCell(ef.Panel(), True)))
        r.Rows.Add(ef.TableRow(ef.TableCell(cote, True)))
        r.Rows.Add(ef.TableRow(ef.TableCell(d, True)))
        t.AddRow(r)
        self._etat_blocs()

    def _etat_blocs(self, fait=None):
        """fait : phrase de la mise à jour qui vient d'avoir lieu, à la place de l'état."""
        self.blocs_servent, utile, phrase = self.blocs.etat()
        self.bouton_blocs.Enabled = utile
        self.dit_blocs.Text = fait or phrase
        self._montrer_blocs()

    def _montrer_blocs(self):
        """Visible si l'objet posé emploie un bloc, et si la fenêtre n'y a pas renoncé depuis."""
        if self.ligne_blocs is None:
            return
        champs = [n for n in self.blocs.roles if n in self.rangs]
        vu = self.blocs_servent and not (champs and all(n in self.sans for n in champs))
        if self.ligne_blocs.Visible != vu:
            self.ligne_blocs.Visible = vu

    def _on_blocs(self, sender, e):
        """Refait l'objet posé avec ses réglages enregistrés ; ceux de la fenêtre, pas encore validés, ne bougent pas."""
        self.bouton_blocs.Enabled = False
        try:
            fait = self.blocs.refaire()
        except Exception as ex:
            print("mise à jour depuis le bloc : %s" % ex)
            fait = "Mise à jour impossible : %s" % ex
        _LIGNES_BLOC.clear()             # arêtes des blocs gardées en mémoire : celles d'avant
        self._etat_blocs(fait)
        self._refresh(None, None)

    def _params(self):
        return list(self.general) + [q for _t, ps in self.tabs for q in ps]

    def _ouvrir(self, rang):
        """Montre un onglet. Les autres restent dans la fenêtre, repliés : ils gardent leurs valeurs."""
        self.onglet = rang
        for i, p in enumerate(self.pages):
            p[2].Visible = i == rang
        self._dessiner(self.values)

    def _viser(self, nom):
        """Réglage en cours : sa lettre et sa partie du schéma s'allument, son champ prend le curseur."""
        self.depart, self.actif = "", nom      # redessiné même si le curseur y est déjà
        self._dessiner(self.values)
        c = self.ctrl.get(nom)
        if c is not None:
            c.Focus()
            self._montrer_ligne(nom)

    def _montrer_ligne(self, nom):
        """Fait défiler la page jusqu'au champ s'il est hors de vue. Confort seulement : jamais une faute."""
        try:
            haut = self.rangs[nom].PointToScreen(ed.PointF(0, 0)).Y - self.zone.PointToScreen(ed.PointF(0, 0)).Y
            if haut < 0 or haut > self.zone.Height - 34:
                p = self.zone.ScrollPosition
                self.zone.ScrollPosition = ed.Point(0, int(max(0, p.Y + haut - 40)))
        except Exception:
            pass

    def _suivi(self, nom):
        return bool(self.habits["volume"]) or nom in self.lettres or nom in self.habits["parties"]

    def _curseur(self, nom):
        if self.depart is None:
            self.depart = nom
        elif nom != self.depart:
            self.depart = ""
        self._suivre(nom)

    def _suivre(self, nom):
        if nom != self.actif:
            self.actif = nom
            self._dessiner(self.values)

    def _dessiner(self, vals):
        """Onglets, lettres et schéma, d'après les valeurs."""
        h = self.habits
        if self.barre is not None:
            fautes = set(n for n, (_l, nature, _r) in self.dits.items() if nature == "faute")
            self.barre.montrer(self.onglet, set(i for i, p in enumerate(self.pages) if fautes.intersection(p[3]) - self.sans))
        if self.schema is not None:
            f = h["schemas"].get(self.pages[self.onglet][0])
            try:
                dessin = f(vals, self.O.LARGEUR, self.schema.haut) if f else []
            except Exception as ex:      # un schéma manqué ne doit pas empêcher de changer d'onglet
                print("habillage, schéma : %s" % ex)
                dessin = []
            # une cote dont le champ est dans un autre onglet, ou replié, ne mènerait nulle part
            loin = set(n for i, p in enumerate(self.pages) if i != self.onglet for n in p[3]) | self.sans
            dessin = [p for p in dessin if p[0] != "c" or p[1] not in loin]
            cotes = set(p[1] for p in dessin if p[0] == "c")
            vu = bool(dessin)
            if vu != self.schema.Visible:
                self.schema.Visible = vu
                self.zone.Size = ed.Size(self.O.LARGEUR, self.tout - self.pris + (0 if vu else self.schema.haut + 8))
            for n in self.pages[self.onglet][3]:
                if n in self.lettres:
                    self.lettres[n].montrer(n == self.actif, n in cotes)
            self.schema.montrer(dessin, self.actif, h["parties"].get(self.actif))
        if h["volume"] and self.view is not None:      # la pièce réglée, en bleu dans l'aperçu ; plus rien dans un autre onglet
            ici = self.actif in self.pages[self.onglet][3] if self.pages else False
            self.view.souligner(h["volume"].get(self.actif, ()) if ici and self.actif != self.depart else ())

    def _habiller(self, vals):
        """Après un recalcul : réglages sans effet repliés, contrôle, phrases sous les champs, images, schéma."""
        h = self.habits
        if h["sans_effet"] or self.anciennes:
            sans = frozenset(h["sans_effet"](vals) if h["sans_effet"] else ()) | self.anciennes
            for n, r in self.rangs.items():
                if r.Visible != (n not in sans):
                    r.Visible = n not in sans
            for titre, ns in self.titres:
                titre.Visible = bool([n for n in ns if n not in sans])
            for p in self.pages:
                if p[4] is not None:
                    p[4].Visible = not [n for n in p[3] if n not in sans]
            self.sans = sans
            self._montrer_blocs()
        if h["controle"]:
            c = h["controle"](vals)
            self.bandeau.montrer(c)
            dits = {}
            for x in c["points"]:        # une phrase par champ : la première faute, sinon le premier conseil
                if x["champ"] in self.rangs and (x["champ"] not in dits or (x["nature"] == "faute" and dits[x["champ"]]["nature"] != "faute")):
                    dits[x["champ"]] = x
            self._dire(dits)
        for c in self.repetes:
            c.actualiser(vals)
        self._dessiner(vals)

    def _dire(self, dits):
        for n, (lab, nature, ligne) in list(self.dits.items()):
            x = dits.get(n)
            t = "" if x is None else x["texte"] + (" (%s)." % x["source"] if x["source"] else ".")
            if lab.Text != t:
                lab.Text = t
                lab.TextColor = self.O.AMBRE if x is not None and x["nature"] != "faute" else self.O.ROUGE
            if ligne.Visible != (x is not None):
                ligne.Visible = x is not None
            self.dits[n] = (lab, None if x is None else x["nature"], ligne)

    def _appliquer(self, nouvelles, nom):
        """Valeurs imposées par un clic sur une image."""
        vals = dict(self._collect(), **nouvelles)
        self.values = vals
        self._push(vals)
        self._changed(nom)

    def _regle(self, nom):
        p = dict((q.name, q) for q in self._params()).get(nom)
        if p is None:
            return None
        c = self.ctrl[nom] = self._make(p)
        return c

    # -- aperçu
    def _hook(self):
        for name, c in self.ctrl.items():
            h = (lambda n: (lambda s, e: self._changed(n)))(name)
            if self._suivi(name):
                c.GotFocus += protege((lambda n: (lambda s, e: self._curseur(n)))(name), muet=True)
            if isinstance(c, ef.DropDown):
                c.SelectedIndexChanged += protege(h)
            elif isinstance(c, ef.CheckBox):
                c.CheckedChanged += protege(h)
            elif isinstance(c, ef.NumericStepper):
                c.ValueChanged += protege(h)
            elif isinstance(c, ef.TextBox):
                c.TextChanged += protege(h)
            elif hasattr(c, "signaler"):  # widget (gdl_fenetre) : appelle signaler(None, None)
                c.signaler = h

    def _changed(self, name):
        if self._quiet:
            return
        self.changed = name
        if self._suivi(name):      # une liste ou un choix de bloc ne dit pas toujours qu'il prend le curseur
            self.depart, self.actif = "", name
            self._dessiner(self.values)
        if getattr(self, "timer", None) is not None:
            self.timer.Stop()
            self.timer.Start()

    def _apply_constrain(self):
        vals = _call_constrain(self.constrain, self._collect(), self.changed)
        self.changed = ""
        self.values = dict(vals)   # garde les paramètres cachés recalculés (ex. iStyle)
        self._push(vals)
        for nom, autres in self.interrupteurs:
            actif = bool(vals.get(nom))
            for n in autres:
                c = self.ctrl.get(n)
                if c is not None:
                    try:
                        c.Enabled = actif
                    except Exception:
                        pass
        for c in self.ctrl.values():  # widgets qui dépendent d'autres valeurs (graphe d'une loi…)
            if hasattr(c, "actualiser"):
                try:
                    c.actualiser(vals)
                except Exception as ex:
                    print("fenêtre : %s" % ex)
        if not self.habits["apres"]:
            self._habiller_sans_faute(vals)
        return vals

    def _habiller_sans_faute(self, vals):
        """L'habillage ne doit jamais empêcher de régler ni de valider."""
        try:
            self._habiller(vals)
        except Exception as ex:
            print("habillage de la fenêtre : %s" % ex)

    def _push(self, vals):
        """Reporte dans les champs les valeurs corrigées par le script des valeurs."""
        self._quiet = True
        try:
            for p in list(self.general) + [q for _t, ps in self.tabs for q in ps]:
                c = self.ctrl.get(p.name)
                if c is None or p.name not in vals:
                    continue
                v = vals[p.name]
                try:
                    if hasattr(c, "prendre"):
                        c.definir(v)
                    elif p.kind == "choice":
                        for i, (val, _l) in enumerate(p.options):
                            if _same(val, v) and c.SelectedIndex != i:
                                c.SelectedIndex = i
                    elif p.kind == "length" and abs(float(c.Value) - float(v) * self.k) > 1e-6:
                        c.Value = float(v) * self.k
                    elif p.kind in ("int", "real") and abs(float(c.Value) - float(v)) > 1e-9:
                        c.Value = float(v)
                    elif p.kind == "bool":
                        c.Checked = bool(v)
                    elif p.kind == "widget":
                        c.definir(v)
                    elif p.kind == "string" and c.Text != str(v):
                        c.Text = str(v)
                except Exception:
                    pass
        finally:
            self._quiet = False

    def _refresh(self, sender, e):
        if sender is not None:
            self.timer.Stop()
        vals = None
        try:
            vals = self._apply_constrain()
            if self.preview_fn is not None:
                self.view.set_geometry(self.preview_fn(vals))
        except Exception as ex:
            print("aperçu : %s" % ex)
        if self.habits["apres"] and vals is not None:    # plan et contrôle tirés de ce que l'aperçu vient de poser
            self._habiller_sans_faute(vals)
        self._ajuster_taille()

    def _ajuster_taille(self):
        """La fenêtre n'est pas redimensionnable : quand un onglet s'élargit (nom d'élément long,
        liste de paramètres d'un composant), on l'agrandit au lieu de serrer l'aperçu."""
        try:
            cs = self.ClientSize
            if cs.Width <= 0 or self.Content is None:  # pas encore affichée
                return
            voulu = self.Content.GetPreferredSize(ed.SizeF(10000, 10000))
            pad = self.Padding
            w = int(math.ceil(voulu.Width)) + pad.Left + pad.Right
            h = int(math.ceil(voulu.Height)) + pad.Top + pad.Bottom
            if w > cs.Width or h > cs.Height:
                self.ClientSize = ed.Size(max(w, cs.Width), max(h, cs.Height))
        except Exception as ex:
            print("taille de la fenêtre : %s" % ex)

    # -- construction des champs
    def _section(self, params, blocs=False):
        """Onglet d'un outil sans habillage : ses réglages de base, puis les avancés, dépliés et repliables."""
        base, plus = groupes(params)
        t = self._rangs(base, True) if blocs else self._rangs(base)
        if plus:
            ex = ef.Expander()
            entete = ef.Label()  # Header est un Control, pas un texte
            entete.Text = "Réglages avancés"
            ex.Header = entete
            ex.Expanded = True   # dépliés par défaut : on voit tout, on replie si on veut
            ex.Content = self._rangs(plus)
            t.AddRow(ex)
        t.Add(None)
        return t

    def _rangs(self, params, blocs=False):
        t = self._pile()
        if blocs:
            self._blocs(t)
        self._champs(t, params, False)
        return t

    def _pile(self):
        """Lignes l'une sous l'autre, sans espace entre elles : une ligne repliée ne laisse pas de trou."""
        t = ef.DynamicLayout()
        t.Padding = ed.Padding(4, 0, 4, 4)
        t.Spacing = ed.Size(0, 0)
        return t

    def _titre(self, t, texte):
        lbl = ef.Label()
        lbl.Text = texte
        lbl.Font = ed.Fonts.Sans(10, ed.FontStyle.Bold)
        p = ef.Panel()
        p.Padding = ed.Padding(0, 8, 0, 3)
        p.Content = lbl
        t.AddRow(p)
        return p

    def _champs(self, t, params, lettres):
        """Une ligne par réglage : lettre, libellé, champ, unité ; dessous, la phrase du contrôle quand il y en a une."""
        h, O = self.habits, self.O
        marge = 28 if lettres else 0
        for p in params:
            if p.kind == "title":
                if len(p.label) <= 60:
                    r = self._titre(t, p.label)
                else:                      # une phrase, pas un titre : sur plusieurs lignes, sinon elle élargit la fenêtre
                    r = ef.Panel()
                    r.Padding = ed.Padding(marge, 3)
                    lbl = ef.Label()
                    lbl.Text = p.label
                    lbl.Font = ed.Fonts.Sans(9)
                    lbl.Wrap = ef.WrapMode.Word
                    lbl.Width = O.LARGEUR - 40 - marge
                    r.Content = lbl
                    t.AddRow(r)
                self.rangs[p.name] = r
                continue
            c = self._make(p)
            self.ctrl[p.name] = c
            lab = ef.Label()
            lab.Text = h["courts"].get(p.name, p.label)
            lab.Wrap = ef.WrapMode.Word
            lab.VerticalAlignment = ef.VerticalAlignment.Center
            r = ef.TableLayout()
            r.Padding = ed.Padding(0, 2)
            r.Spacing = ed.Size(6, 3)
            images = h["images_dans"].get(p.name)
            if images:                     # la liste reste le vrai réglage ; on clique les images à sa place
                if hasattr(c, "prendre"):
                    c.sans_liste()
                    lire, choisir = (lambda n, c: lambda v: c.famille(v.get(n)))(p.name, c), c.prendre
                else:
                    c.Visible = False
                    lire, choisir = (lambda n: lambda v: v.get(n))(p.name), (lambda n: lambda v: self._appliquer({n: v}, n))(p.name)
                im = O.ChoixImages().configurer(images, lire, choisir,
                                                O.LARGEUR - 24 - (marge + 226 if len(images) < 3 else 0), 80, 58)
                self.repetes.append(im)
            if p.pleine_ligne or (images and len(images) > 2):
                r.Rows.Add(ef.TableRow(ef.TableCell(lab, True)))
                if images:
                    r.Rows.Add(ef.TableRow(ef.TableCell(im, True)))
                r.Rows.Add(ef.TableRow(ef.TableCell(c, True)))
            else:
                lab.Width = 150 if p.kind == "widget" else 200      # un bloc et son bouton prennent plus de place qu'un nombre
                cases = []
                if lettres:
                    l = O.Lettre().configurer(h["lettres"].get(p.name, ""))
                    if p.name in h["lettres"]:
                        self.lettres[p.name] = l
                    cases.append(ef.TableCell(l, False))
                if hasattr(c, "pastille"):           # champ sur plusieurs lignes : le libellé reste en face de la première
                    lab.VerticalAlignment = ef.VerticalAlignment.Top
                    haut = ef.Panel()
                    haut.Padding = ed.Padding(0, 4, 0, 0)
                    haut.Content = lab
                    cases.append(ef.TableCell(haut, False))
                else:
                    cases.append(ef.TableCell(lab, False))
                if images:
                    cases.append(ef.TableCell(im, False))
                if hasattr(c, "prendre"):
                    c.elargir(O.LARGEUR - 24 - 200 - marge - 16)
                elif p.kind == "choice":
                    c.Width = O.LARGEUR - 24 - 200 - marge - 16
                cases.append(ef.TableCell(c, False))
                if p.kind == "length":
                    u = ef.Label()
                    u.Text = self.ulabel
                    u.VerticalAlignment = ef.VerticalAlignment.Center
                    cases.append(ef.TableCell(u, False))
                cases.append(ef.TableCell(ef.Panel(), True))
                r.Rows.Add(ef.TableRow(*cases))
            self.rangs[p.name] = r
            t.AddRow(r)
            if h["controle"]:
                dit = ef.Label()
                dit.Font = ed.Fonts.Sans(9)
                dit.Wrap = ef.WrapMode.Word
                dit.Width = O.LARGEUR - 40 - marge
                ligne = ef.Panel()
                ligne.Padding = ed.Padding(marge, 0, 0, 5)
                ligne.Content = dit
                ligne.Visible = False
                self.dits[p.name] = (dit, None, ligne)
                t.AddRow(ligne)

    def _make(self, p):
        v = self.values.get(p.name, p.default)
        if p.kind in ("length", "int", "real"):
            c = ef.NumericStepper()
            if p.kind == "length":
                c.DecimalPlaces = decimales(self.k)
                c.Increment = 10.0 * self.k / 1000.0 if self.k < 10 else 1.0
                c.Value = float(v) * self.k
                if p.lo is not None: c.MinValue = float(p.lo) * self.k
                if p.hi is not None: c.MaxValue = float(p.hi) * self.k
            elif p.kind == "int":
                c.DecimalPlaces = 0
                c.Increment = 1.0
                c.Value = float(v)
                if p.lo is not None: c.MinValue = float(p.lo)
                if p.hi is not None: c.MaxValue = float(p.hi)
            else:
                c.DecimalPlaces = 2
                c.Value = float(v)
            c.Width = 90
            return c
        if p.kind == "color" or getattr(p, "matiere", None) is not None:      # pastilles, teinte libre, image
            import gdl_teintes_fenetre
            return gdl_teintes_fenetre.ChampTeinte().configurer(self, p, v)
        if p.kind == "choice":
            c = ef.DropDown()
            idx = 0
            for i, (val, lab) in enumerate(p.options):
                c.Items.Add(lab)
                if _same(val, v):
                    idx = i
            c.SelectedIndex = idx
            return c
        if p.kind == "widget":  # composant de gdl_fenetre : fabrique(dialogue, p, valeur)
            return p.options(self, p, v)
        if p.kind == "bool":
            c = ef.CheckBox()
            c.Checked = bool(v)
            return c
        c = ef.TextBox()
        c.Text = "" if v is None else str(v)
        c.Width = 204
        return c

    # -- lecture
    def _collect(self):
        out = dict(self.values)
        for p in list(self.general) + [q for _t, ps in self.tabs for q in ps]:
            if p.kind == "title":
                continue
            c = self.ctrl[p.name]
            if hasattr(c, "prendre"):          # matière ou couleur : rendue telle quelle si on n'y a pas touché
                out[p.name] = c.valeur()
            elif p.kind == "choice":
                i = c.SelectedIndex
                if 0 <= i < len(p.options):
                    out[p.name] = p.options[i][0]
            elif p.kind == "length":
                out[p.name] = float(c.Value) / self.k
            elif p.kind == "int":
                out[p.name] = int(c.Value)
            elif p.kind == "real":
                out[p.name] = float(c.Value)
            elif p.kind == "bool":
                out[p.name] = 1 if c.Checked else 0
            elif p.kind == "widget":
                v = c.valeur()
                if v is not None:  # widget d'affichage seul (graphe) : pas de valeur
                    out[p.name] = v
            else:
                out[p.name] = c.Text
        return out

    def _on_ok(self, sender, e):
        self.values = self._apply_constrain()   # script des valeurs (vl.gdl)
        self.Close(True)

    def _on_swap(self, sender, e):
        self.swap = True
        self.Close(False)

    def _on_cancel(self, sender, e):
        self.Close(False)


def _same(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return str(a) == str(b)


def _call_constrain(fn, vals, changed):
    if fn is None:      # objet sans contrainte entre ses réglages (mobilier modélisé)
        return vals
    try:
        return fn(vals, changed)
    except TypeError:
        return fn(vals)


_LIGNES_BLOC = {}
ARETES_VIGNETTE = 300     # par maillage : ces lignes ne servent qu'aux vignettes filaires de 84 points


def _lignes_bloc(def_id, xf, col):
    """Arêtes d'une définition de bloc (mise en cache), transformées par xf."""
    cle = str(def_id)
    if cle not in _LIGNES_BLOC:
        d = sc.doc.InstanceDefinitions.FindId(def_id)
        segs = []
        if d is not None:
            for o in d.GetObjects():
                g = o.Geometry
                if isinstance(o, rdo.InstanceObject):
                    segs.extend((pts, c0) for pts, c0 in _lignes_bloc(o.InstanceDefinition.Id, o.InstanceXform, None))
                    continue
                if isinstance(g, rg.Extrusion):
                    g = g.ToBrep()
                if isinstance(g, rg.Brep):
                    for e in g.Edges:
                        n = 1 if e.IsLinear() else 8
                        segs.append(([e.PointAt(e.Domain.ParameterAt(i / float(n))) for i in range(n + 1)], None))
                elif isinstance(g, rg.Mesh):
                    te = g.TopologyEdges      # prises à intervalles réguliers : toute la pièce, sans ses milliers d'arêtes
                    for i in range(0, te.Count, te.Count // ARETES_VIGNETTE + 1):
                        ln = te.EdgeLine(i)
                        segs.append(([ln.From, ln.To], None))
        _LIGNES_BLOC[cle] = segs
    out = []
    for pts, _c in _LIGNES_BLOC[cle]:
        q = []
        for p in pts:
            p = rg.Point3d(p)
            p.Transform(xf)
            q.append(p)
        out.append((q, col))
    return out


def _aretes_maillage(m):
    """[(ligne, vive)] : les arêtes d'un maillage lisse sont tracées en clair, sinon l'aperçu n'est qu'un nuage de triangles."""
    import gdl_apercu
    te = m.TopologyEdges
    return [(te.EdgeLine(i), vive) for i, vive in gdl_apercu.aretes_vives(m, 0.87)]


class PreviewView(ef.Drawable):
    """Vue axonométrique filaire, tournable à la souris (glisser)."""

    def __init__(self):
        ef.Drawable.__init__(self)
        self.lines, self.yaw, self.pitch, self.drag = [], -35.0, 30.0, None
        self.Paint += protege(self._paint, muet=True)
        self.MouseDown += protege(self._down, muet=True)
        self.MouseMove += protege(self._move, muet=True)
        self.MouseUp += protege(self._up, muet=True)

    def set_geometry(self, items):
        lines = []
        mp = rg.MeshingParameters.FastRenderMesh
        for geo, rgb, kind in items:
            if geo is None or kind == "guide":
                continue
            col = ed.Color.FromArgb(int(rgb[0] * 0.6), int(rgb[1] * 0.6), int(rgb[2] * 0.6))
            if isinstance(geo, rg.Brep):
                for e in geo.Edges:
                    n = 1 if e.IsLinear() else 12
                    pts = [e.PointAt(e.Domain.ParameterAt(i / float(n))) for i in range(n + 1)]
                    lines.append((pts, col))
            elif isinstance(geo, rg.Mesh):
                clair = ed.Color(col.R, col.G, col.B, 0.16)
                for ln, vive in _aretes_maillage(geo):
                    lines.append(([ln.From, ln.To], col if vive else clair))
            elif isinstance(geo, rg.InstanceReferenceGeometry):  # générateurs : blocs imbriqués
                lines.extend(_lignes_bloc(geo.ParentIdefId, geo.Xform, col))
            elif isinstance(geo, rg.Curve):
                import gdl_apercu
                lines.append((gdl_apercu._sommets(geo, 16), col))
        self.lines = lines
        self.Invalidate()

    def _proj(self, p):
        cy, sy = math.cos(math.radians(self.yaw)), math.sin(math.radians(self.yaw))
        cp, sp = math.cos(math.radians(self.pitch)), math.sin(math.radians(self.pitch))
        x = p.X * cy - p.Y * sy
        y = p.X * sy + p.Y * cy
        return x, p.Z * cp - y * sp

    def _paint(self, sender, e):
        g = e.Graphics
        w, h = self.Width, self.Height
        g.FillRectangle(ed.Color.FromArgb(246, 246, 244), 0, 0, w, h)
        if not self.lines:
            return
        pr = [([self._proj(p) for p in pts], c) for pts, c in self.lines]
        xs = [q[0] for pts, _c in pr for q in pts]
        ys = [q[1] for pts, _c in pr for q in pts]
        sx, sy = (max(xs) - min(xs)) or 1.0, (max(ys) - min(ys)) or 1.0
        f = 0.85 * min(w / sx, h / sy)
        ox, oy = (w - f * (max(xs) + min(xs))) / 2.0, (h + f * (max(ys) + min(ys))) / 2.0
        g.AntiAlias = True
        for pts, c in pr:
            pen = ed.Pen(c, 1.0)
            for a, b in zip(pts, pts[1:]):
                g.DrawLine(pen, ox + f * a[0], oy - f * a[1], ox + f * b[0], oy - f * b[1])

    def de_face(self):
        self.yaw = self.pitch = 0.0
        self.Invalidate()

    def souligner(self, noms):      # filaire : pas de pièce en couleur
        pass

    def fermer(self):
        pass

    def _down(self, sender, e):
        self.drag = (e.Location.X, e.Location.Y, self.yaw, self.pitch)

    def _move(self, sender, e):
        if self.drag:
            x0, y0, yw, pt = self.drag
            self.yaw = yw + (e.Location.X - x0) * 0.6
            self.pitch = max(-89, min(89, pt + (e.Location.Y - y0) * 0.6))
            self.Invalidate()

    def _up(self, sender, e):
        self.drag = None


def ask_options(spec, values, doc, type_label=None, blocs=None):
    """Valeurs choisies, None si annulé, ou SWAP si l'utilisateur veut changer de type. blocs (gdl_blocs_fenetre) : l'objet posé,
    pour « Mettre à jour depuis le bloc » ; relire ensuite l'objet par blocs.oid."""
    tabs = list(spec["tabs"])
    try:  # onglet Modulation, dans toutes les fenêtres (voir docs/modulation.md)
        import gdl_modulation_fenetre
        t = gdl_modulation_fenetre.onglet(spec)
        if t is not None:  # générateurs seulement
            tabs.append(t)
    except Exception as ex:
        print("modulation : onglet indisponible (%s)" % ex)
    import gdl_habillage
    repere = gdl_garde.marque()
    dlg = OptionsDialog(spec["dialog_title"], spec["general"], tabs, values,
                        unit_factor(doc), unit_label(doc), spec["constrain"], spec.get("apercu") or spec.get("build"),
                        type_label, gdl_habillage.pour(spec), blocs)
    if spec.get("regard") and dlg.preview_fn is not None:
        dlg.view.regard = spec["regard"]
    try:
        ok = dlg.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
    finally:
        dlg.timer.Stop()
        if dlg.preview_fn is not None:
            dlg.view.fermer()
        swap, valeurs = dlg.swap, dlg.values
        gdl_garde.liberer(repere, dlg, dlg.timer)
    if swap:
        return SWAP
    return valeurs if ok else None


# ----------------------------------------------------------------------------
# Géométrie utilitaire (en mètres, repère local GDL)
# ----------------------------------------------------------------------------
TOL = 1e-4


def _solid(brep):
    if brep is None:
        return None
    try:
        if brep.SolidOrientation == rg.BrepSolidOrientation.Inward:
            brep.Flip()
    except Exception:
        pass
    return brep


def box(x0, x1, y0, y1, z0, z1, fillet=0.0):
    bb = rg.BoundingBox(rg.Point3d(min(x0, x1), min(y0, y1), min(z0, z1)),
                        rg.Point3d(max(x0, x1), max(y0, y1), max(z0, z1)))
    b = rg.Box(bb).ToBrep()
    if fillet > 0:
        try:
            idx = list(range(b.Edges.Count))
            res = rg.Brep.CreateFilletEdges(b, idx, [fillet] * len(idx), [fillet] * len(idx),
                                            rg.BlendType.Fillet, rg.RailType.DistanceFromEdge, TOL)
            if res and len(res) > 0:
                return res[0]
        except Exception:
            pass
    return b


def prism(points, vec):
    """Extrusion d'un contour polygonal fermé (liste de Point3d) selon vec."""
    pl = rg.Polyline(list(points) + [points[0]])
    crv = pl.ToNurbsCurve()
    srf = rg.Surface.CreateExtrusion(crv, vec)
    if srf is None:
        return None
    b = srf.ToBrep()
    capped = b.CapPlanarHoles(TOL)
    return _solid(capped if capped is not None else b)


def pipe_line(p0, p1, r):
    res = rg.Brep.CreatePipe(rg.LineCurve(p0, p1), r, False, rg.PipeCapMode.Flat, True, TOL, 0.01)
    return _solid(res[0]) if res and len(res) else None


def pipe_curve(crv, r):
    res = rg.Brep.CreatePipe(crv, r, False, rg.PipeCapMode.Flat, True, TOL, 0.01)
    return _solid(res[0]) if res and len(res) else None


def pipe_path(points, r):
    crv = rg.Curve.CreateInterpolatedCurve(points, 3)
    res = rg.Brep.CreatePipe(crv, r, False, rg.PipeCapMode.Flat, True, TOL, 0.01)
    return _solid(res[0]) if res and len(res) else None


def xf_mul(*xs):
    out = rg.Transform.Identity
    for x in xs:
        out = rg.Transform.Multiply(out, x)
    return out


# ----------------------------------------------------------------------------
# Blocs
# ----------------------------------------------------------------------------
def _def_name(obj_id, values, version=""):
    """Nom de définition : id + hash des paramètres et de la version du moteur qui construit le bloc
    (spec["version"]). Après une correction de l'interpréteur le nom change : un objet posé avant
    est reconstruit à sa prochaine modification, une nouvelle pose ne réutilise pas l'ancien bloc."""
    txt = json.dumps(values, sort_keys=True, ensure_ascii=not IRONPYTHON)
    if version:
        txt += "|" + version
    txt += "|" + gdl_quads.VERSION
    h = hashlib.md5(txt.encode("utf-8")).hexdigest()[:10]
    return "%s_%s" % (obj_id, h)


# Noms des blocs fabriqués par Curiosity, quel que soit l'objet : élément de générateur, variante de plante, pied, modèle figé,
# pièce de cuisine. Les autres portent l'identifiant de leur objet (_def_name, definition_propre).
_BLOCS_CURIOSITY = re.compile(u"^(Curiosity (élément|végétation|Pied) .*[0-9a-f]{8,}|Curiosity - .+|CUISINE [0-9a-f]{8} .+)$")


def bloc_de_curiosity(nom, ident=None):
    """Vrai si le bloc de ce nom a été fabriqué par Curiosity. ident : identifiant (USER_ID) de l'objet qui le porte."""
    nom = nom or ""
    if ident and nom.startswith(ident) and re.match("^(_[0-9a-f]{10}| [0-9a-f]{8})$", nom[len(ident):]):
        return True
    return bool(_BLOCS_CURIOSITY.match(nom))


def effacer_bloc(doc, idef, ident=None):
    """Efface une définition de bloc devenue inutile. Seul endroit de Curiosity qui en efface : jamais un bloc dessiné par
    l'utilisateur, même s'il ne sert plus nulle part, ni un bloc encore posé ou contenu dans un autre. Vrai si effacée."""
    try:
        if idef is None or idef.IsDeleted or not bloc_de_curiosity(idef.Name, ident):
            return False
        if any(idef.InUse(q) for q in (0, 1, 2)):      # posé, posé dans un autre bloc, contenu dans une définition
            return False
        return bool(doc.InstanceDefinitions.Delete(idef.Index, True, True))
    except Exception:
        return False


def _guide_layer_index(doc):
    idx = doc.Layers.FindByFullPath(GUIDE_LAYER, -1)
    if idx < 0:
        lay = rdo.Layer()
        lay.Name = GUIDE_LAYER
        lay.Color = Color.FromArgb(150, 150, 150)
        idx = doc.Layers.Add(lay)
    return idx


def ensure_definition(doc, spec, values):
    version = spec.get("version", "")
    if spec.get("blocs_sources"):    # blocs du dessin employés : retouchés, ils changent le nom, donc la définition
        import gdl_bloc_source
        version += gdl_bloc_source.cle_empreintes(doc, spec["blocs_sources"](values))
    name = _def_name(spec["id"], values, version)
    existing = doc.InstanceDefinitions.Find(name)
    if existing is not None:
        return existing.Index, name
    geoms, attrs = geometries(doc, spec, values)
    idx = doc.InstanceDefinitions.Add(name, spec["dialog_title"], rg.Point3d.Origin, geoms, attrs)
    return idx, name


LIEN = "Curiosity Ligne de foulée"  # objet piloté par une courbe (escalier) : id de la courbe


def definition_propre(doc, spec, values, oid=None):
    """Définition de bloc propre à un objet (pas partagée par valeurs) : elle est modifiée sur place
    quand l'objet change, ce qui garde l'objet et son historique Rhino."""
    import uuid
    name = "%s %s" % (spec["id"], str(oid or uuid.uuid4())[:8])
    while doc.InstanceDefinitions.Find(name) is not None:
        name = "%s %s" % (spec["id"], str(uuid.uuid4())[:8])
    geoms, attrs = geometries(doc, spec, values)
    return doc.InstanceDefinitions.Add(name, spec["dialog_title"], rg.Point3d.Origin, geoms, attrs), name


def modifier_sur_place(doc, obj, spec, values):
    """Régénère la géométrie de l'objet posé dans sa propre définition et met à jour ses paramètres."""
    idef = obj.InstanceDefinition
    refs = idef.GetReferences(0)
    if refs is not None and len(refs) > 1:
        return False   # définition partagée (objet copié) : remplacement ordinaire
    geoms, attrs = geometries(doc, spec, values)
    doc.InstanceDefinitions.ModifyGeometry(idef.Index, geoms, attrs)
    attr = obj.Attributes.Duplicate()
    _tag(attr, spec, values)
    doc.Objects.ModifyAttributes(obj.Id, attr, True)
    doc.Views.Redraw()
    return True


def geometries(doc, spec, values):
    """Géométries et attributs de la définition, à l'échelle du document."""
    k = unit_factor(doc)
    scale = rg.Transform.Scale(rg.Point3d.Origin, k)
    geoms, attrs = [], []
    for geo, rgb, kind in spec["build"](values):
        if geo is None:
            continue
        g = geo.Duplicate()
        g.Transform(scale)
        a = rdo.ObjectAttributes()
        if kind == "guide":
            a.LayerIndex = _guide_layer_index(doc)
        else:
            a.ObjectColor = Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))
            a.ColorSource = rdo.ObjectColorSource.ColorFromObject
            if spec.get("habiller"):  # matériau de rendu posé par le module de l'objet (mobilier)
                spec["habiller"](doc, a, rgb)
            if not values.get("gs_shadow", 1):
                try:
                    a.CastsShadows = False
                except Exception:
                    pass
        geoms.append(g)
        attrs.append(a)
    import gdl_maillage_leger
    gdl_maillage_leger.finir(doc, geoms, attrs)
    if spec.get("fil"):               # fil du bois, sur le maillage fait et dans le repère de la pièce (gdl_finitions)
        for g, a in zip(geoms, attrs):
            spec["fil"](g, a, k)
    return geoms, attrs


def _tag(attr, spec, values):
    attr.SetUserString(USER_ID, spec["id"])
    attr.SetUserString(USER_PARAMS, json.dumps(values, sort_keys=True, ensure_ascii=not IRONPYTHON))
    for role in spec.get("roles", ()):  # générateurs (gdl_repartition) : quel bloc joue quel rôle
        attr.SetUserString(u"Rôle " + role, values.get(role) or "")
    mod = values.get("modulation")
    if isinstance(mod, dict) and mod.get("actif"):  # onglet Modulation, lisible dans les propriétés
        import gdl_modulation
        attr.SetUserString("Modulation", gdl_modulation.resume(values["modulation"]))
    if spec.get("blocs_sources"):      # empreinte de chaque bloc du dessin employé (gdl_bloc_source)
        import gdl_bloc_source as BS
        r = BS.releve_sources(sc.doc, spec["blocs_sources"](values))
        attr.SetUserString(BS.CLE, BS.texte(r) if r else None)
    if spec.get("texte_utilisateur"):  # ex. loi de variation d'un générateur, en JSON
        for cle, val in spec["texte_utilisateur"](values).items():
            attr.SetUserString(cle, val)
    # champs de l'onglet Description : visibles dans Propriétés > Texte utilisateur
    for ttl, params in spec["tabs"]:
        if ttl != "Description":
            continue
        for p in params:
            if p.kind == "title":
                continue
            val = values.get(p.name)
            if val not in (None, "", 0, 0.0):
                attr.SetUserString(p.label, str(val))
    for key, label in (("author", "Auteur"), ("licence", "Licence"), ("keywords", "Mots-clés"),
                       ("comment", "Commentaire"), ("source", "Objet d'origine")):
        v = spec.get("meta", {}).get(key)
        if v:
            attr.SetUserString("GDL " + label, v)


def create_object(spec):
    doc = sc.doc
    values = defaults_of(spec["tabs"], spec["general"])
    values = ask_options(spec, values, doc)
    if values is None:
        return
    idx, _name = ensure_definition(doc, spec, values)
    pt = rs.GetPoint(spec.get("invite_point", "Point d'insertion (origine = coin avant gauche)"))
    if pt is None:
        return
    ang = 0.0
    p2 = rs.GetPoint(spec.get("invite_direction", "Direction (Entrée = sans rotation)"), base_point=pt)
    if p2 is not None:
        ang = math.atan2(p2[1] - pt[1], p2[0] - pt[0])
    xf = rg.Transform.Multiply(rg.Transform.Translation(pt[0], pt[1], pt[2]),
                               rg.Transform.Rotation(ang, rg.Vector3d.ZAxis, rg.Point3d.Origin))
    attr = rdo.ObjectAttributes()
    _tag(attr, spec, values)
    oid = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Views.Redraw()
    return oid


def remplacer_par(oid, spec):
    """Remplace l'objet posé oid par un objet paramétrique (options demandées), à la même position."""
    doc = sc.doc
    obj = doc.Objects.FindId(oid)
    if obj is None:
        return None
    values = ask_options(spec, defaults_of(spec["tabs"], spec["general"]), doc)
    if values is not None and spec.get("apres_options"):
        values = spec["apres_options"](values, doc)
    if values is None:
        return None
    idx, _name = ensure_definition(doc, spec, values)
    attr = obj.Attributes.Duplicate()
    ident = attr.GetUserString(USER_ID)
    attr.DeleteAllUserStrings()
    _tag(attr, spec, values)
    old_def = obj.InstanceDefinition
    new_id = doc.Objects.AddInstanceObject(idx, obj.InstanceXform, attr)
    doc.Objects.Delete(obj, True)
    effacer_bloc(doc, old_def, ident)
    rs.SelectObject(new_id)
    doc.Views.Redraw()
    return new_id


def options_ou_type(spec, base, doc, choisir_type=None, blocs=None):
    """Fenêtre d'options d'un objet posé, avec « Changer de type… » si choisir_type est donné (gdl_type.Changeur).
    -> (fiche, réglages, None) à refaire à la même place ; (fiche, None, identifiant) si l'objet a déjà été remplacé
    par un autre outil ; (fiche, None, None) si l'utilisateur annule."""
    while True:
        values = ask_options(spec, base, doc, spec.get("name", spec["dialog_title"]) if choisir_type else None, blocs)
        if blocs is not None and blocs.refait and choisir_type:
            choisir_type.suivre(blocs.oid)
        if values != SWAP:
            return spec, values, None
        r = choisir_type(spec, base)
        if not r:
            continue  # sélecteur ou nouvel outil annulé : on revient aux options du type actuel
        if "fait" in r:
            return spec, None, r["fait"]
        spec, base = r["spec"], r["valeurs"]
        blocs = None      # autre type : plus les blocs de l'objet posé


def edit_object(spec, oid=None, choisir_type=None):
    """Modifie un objet posé. choisir_type : voir options_ou_type. Rend l'identifiant de l'objet (nouveau s'il a
    été refait), None si l'utilisateur annule."""
    doc = sc.doc
    if oid is None:
        oid = rs.GetObject("Objet à modifier", rs.filter.instance, preselect=True)
    if not oid:
        return
    obj = doc.Objects.FindId(oid)
    if obj.Attributes.GetUserString(USER_ID) != spec["id"]:
        rs.MessageBox("Cet objet n'est pas un « %s » paramétrique." % spec["dialog_title"])
        return
    id_initial = spec["id"]
    cur = json.loads(obj.Attributes.GetUserString(USER_PARAMS))
    base = defaults_of(spec["tabs"], spec["general"])
    base.update(spec["reprise"](cur) if spec.get("reprise") else cur)   # reprise : réglages d'un objet posé par une version antérieure
    import gdl_blocs_fenetre
    blocs = gdl_blocs_fenetre.pour(doc, oid)
    spec, values, remplace = options_ou_type(spec, base, doc, choisir_type, blocs)
    if values is None:
        return remplace
    if blocs is not None and blocs.refait:
        obj = doc.Objects.FindId(blocs.oid)
    if spec.get("apres_options"):  # ex. répartition : « Géométrie sélectionnée… » -> bloc
        values = spec["apres_options"](values, doc)
        if values is None:
            return
    if spec["id"] == id_initial and obj.Attributes.GetUserString(LIEN) \
            and modifier_sur_place(doc, obj, spec, values):   # escalier sur courbe : garde l'historique
        return obj.Id
    new_id = remplacer_instance(obj, spec, values, spec["id"] != id_initial)
    if new_id is None:
        return obj.Id   # réglages inchangés
    rs.SelectObject(new_id)
    doc.Views.Redraw()
    return new_id


def remplacer_instance(obj, spec, values, autre_type=False):
    """Reconstruit l'objet posé obj avec ces valeurs, à la même place. Rend le nouvel id (None si inchangé)."""
    doc = sc.doc
    ancien, ident = obj.InstanceDefinition, obj.Attributes.GetUserString(USER_ID)
    idx, name = ensure_definition(doc, spec, values)
    if name == ancien.Name:
        return None
    xf = obj.InstanceXform
    attr = obj.Attributes.Duplicate()
    if autre_type:  # autre type : on repart des attributs du nouvel objet
        attr.DeleteAllUserStrings()
    _tag(attr, spec, values)
    attr.SetUserString("GDL_POIGNEES", None)  # positions périmées : recalculées par gdl_poignees
    new_id = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Objects.Delete(obj, True)
    import gdl_lien
    gdl_lien.renoter(doc, obj.Id, new_id)
    effacer_bloc(doc, ancien, ident)
    return new_id
