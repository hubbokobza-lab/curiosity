# -*- coding: utf-8 -*-
"""
« Changer de type… » : ce qui peut prendre la place d'un objet posé, et le remplacement.

Règle : un objet se change en tout ce qui se pose sur la même géométrie d'entrée.
  - même outil (cadre -> autre cadre, garde-corps -> autre garde-corps) : toujours, même si la courbe d'origine
    a été effacée ; l'objet garde son entrée, sa place et les réglages que l'utilisateur a changés ;
  - autre outil : le nouvel outil est essayé sur la courbe, la surface ou le point d'origine. S'il la refuse, il
    n'est pas montré dans le sélecteur.
Un remplacement d'outil à outil pose d'abord le nouvel objet sur la même entrée, puis efface l'ancien : annuler
la fenêtre ne change rien. L'annulation (Ctrl+Z) est celle de la commande, en un seul pas.

Un générateur nouveau ajoute son préfixe à OUTILS (identifiant posé -> préfixe de ses choix) et, dans essai(),
la question « cette courbe te convient-elle ? ». Son creer(spec, cid=None, values=None) accepte l'entrée toute prête.

Python 2.7 (Rhino 7) et 3 (Rhino 8 et 9).
"""
from __future__ import division, print_function, absolute_import
import importlib
import json
import math
import gdl_teintes

# identifiant d'un objet posé (GDL_ID) -> préfixe de ses choix dans le sélecteur
OUTILS = {
    "GARDE-CORPS": "GARDE-CORPS", "MOULURE": "MOULURE", "CORNICHE": "CORNICHE", "BANQUETTE": "BANQUETTE",
    "TOUR": "TOUR", "TERRE": "TERRE", "PIEDS": "PIEDS", "CURIOSITY-Emprise": "EMPRISE", "CURIOSITY-Parterre": "PARTERRE", "CADRE": "CADRE", "VEGETATION": "VEGETATION",
    "TAPIS": "TAPIS", "TAPIS-ENSEMBLE": "TAPIS-ENSEMBLE",
    "CUISINE": "CUISINE", "CUISINE_PIECE": "CUISINE", "GDL_Escalier": "MAIN", "FENETRE": "FENETRE",
    "FENETRE-COURBE": "FENETRE", "PORTE": "PORTE", "COUSSIN": "COUSSIN", "CURIOSITY-Rideau": "RIDEAU",
}
MUR = "MUR-RIDEAU"          # ses pièces n'ont pas de GDL_ID commun : reconnues à gdl_mur_rideau.MR_ID
# réglage qui dit le type, quand l'outil en a un ; sinon le type est le préréglage le plus proche
TYPE = {"MOULURE": "forme", "PIEDS": "pied_modele", "VEGETATION": "espece", "MAIN": "forme", MUR: "preset", "TAPIS": "modele", "TOUR": "modele", "TERRE": "modele"}
TAPIS = ("TAPIS", "TAPIS-ENSEMBLE")
FORMAT_CADRE = ("format", "orientation", "largeur", "hauteur", "cote")
# réglages de même sens d'un outil à l'autre
COMMUNS = {("EMPRISE", "VEGETATION"): ("marge", "distance"), ("VEGETATION", "EMPRISE"): ("marge", "distance"),
          ("CUISINE", "CUISINE"): ("prise", "decoupe", "teinte_facades", "fil_facades", "teinte_prises", "hauteur_plinthe", "teinte_plan", "epaisseur",
                                   "debord", "hauteur_bas", "profondeur")}
COURBE, SURFACE, POINT, PERDUE = "courbe", "surface", "point", "perdue"
TITRES = {COURBE: u"ce qui se pose sur la même courbe", SURFACE: u"ce qui se pose sur la même surface",
          POINT: u"ce qui se pose en un point", PERDUE: u"les types du même outil (sa géométrie d'origine n'existe plus)"}


def prefixe(choix):
    return choix.partition(":")[0]


# ----------------------------------------------------------------------------
# Réglages repris d'un type à l'autre (sans Rhino : tools/test_type.py)
# ----------------------------------------------------------------------------
def _pareil(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except Exception:    # Rhino 7 (IronPython) : float([]) lève AttributeError et float(None) SystemError, pas TypeError
        return a == b


def parametres(spec):
    """{nom: réglage} de la fiche d'un objet."""
    out = {}
    for p in list(spec.get("general") or []) + [q for _t, ps in spec.get("tabs") or [] for q in ps]:
        if p.kind != "title":
            out[p.name] = p
    return out


def _convient(p, v):
    """La valeur v est-elle possible pour le réglage p ? Une valeur hors bornes n'est pas ramenée : elle n'a plus le même sens."""
    if gdl_teintes.dynamique(v):
        return p.kind == "color" or getattr(p, "matiere", None) is not None
    if p.kind == "choice":
        return v in [o[0] for o in p.options]
    if p.kind in ("length", "real", "int"):
        try:
            return (p.lo is None or float(v) >= p.lo - 1e-9) and (p.hi is None or float(v) <= p.hi + 1e-9)
        except Exception:
            return False
    return True


def reprendre(ancien, valeurs, nouveau, meme_outil):
    """Réglages du nouveau type : ses défauts, l'entrée de l'objet (même outil), et les réglages changés par
    l'utilisateur qui ont le même sens (même nom, même libellé, valeur possible). Une dimension changée est toujours
    reprise ; un autre réglage ne l'est que si les deux types ont le même défaut, sinon il fait partie du type."""
    pa, pn = parametres(ancien), parametres(nouveau)
    out = dict((n, p.default) for n, p in pn.items())
    if meme_outil:
        cachees = set(ancien.get("valeurs_initiales") or {})
        out.update((n, v) for n, v in valeurs.items() if n not in pa and n not in pn and n not in cachees)
        out.update(nouveau.get("valeurs_initiales") or {})
    for n, p in pn.items():
        a = pa.get(n)
        if a is None or n not in valeurs or a.kind != p.kind or a.label != p.label or _pareil(valeurs[n], a.default):
            continue
        if (p.kind == "length" or _pareil(a.default, p.default)) and _convient(p, valeurs[n]):
            out[n] = valeurs[n]
    if meme_outil and nouveau.get("changer_type"):     # réglages qui dépendent d'autres réglages : l'outil les remet d'accord
        out = nouveau["changer_type"](valeurs, out)
    return out


def type_actuel(outil, valeurs, fiches):
    """Choix du sélecteur qui correspond à ces réglages. fiches : [(choix, fiche)] des types de l'outil."""
    cle = TYPE.get(outil)
    if outil == "CUISINE":                           # un îlot d'après une courbe se reconnaît à sa largeur
        fiches = [f for f in fiches if ("largeur_ilot" in parametres(f[1])) == ("largeur_ilot" in valeurs)]
    if outil == "MAIN" and valeurs.get("forme"):     # la forme est dans le choix ; sur une courbe, ce n'est pas un réglage
        return next((c for c, _s in fiches if c.endswith("|" + valeurs["forme"])), None)
    if cle:
        for choix, s in fiches:
            p = parametres(s).get(cle)
            if p is not None and cle in valeurs and _pareil(p.default, valeurs[cle]):
                return choix

    mod = valeurs.get("modulation")
    module = isinstance(mod, dict) and bool(mod.get("actif"))

    def ecarts(f):
        n = len([1 for n, p in parametres(f[1]).items() if n in valeurs and not _pareil(valeurs[n], p.default)])
        return n + (1 if module != bool(f[1].get("valeurs_initiales")) else 0)
    return min(fiches, key=ecarts)[0] if fiches else None


# ----------------------------------------------------------------------------
# L'objet posé et sa géométrie d'entrée
# ----------------------------------------------------------------------------
def _mod(nom):
    return importlib.import_module(nom)


def essai(doc, entree, face, nature, o, variante):
    """L'outil o (préfixe de ses choix) accepte-t-il cet objet du dessin ? Rend son refus, ou None. nature : COURBE ou SURFACE ;
    face : numéro de la face d'un volume. Sert à « Changer de type… » et aux propositions (gdl_selection)."""
    g, oid = entree.Geometry, entree.Id
    if o == "VEGETATION":
        if face is not None:
            return u"se pose sur l'objet entier, pas sur une de ses faces"
        s, refus = _mod("gdl_vegetation").lire_supports(doc, [entree])
        return None if s else u" ; ".join(refus) or u"rien à planter"
    if o == "COUSSIN":
        return _mod("gdl_coussin").refus(doc, g) if face is None else u"se pose sur une surface seule"
    if o == "RIDEAU":
        return _mod("gdl_rideau_tissu").refus(doc, oid, face) if nature == SURFACE else u"se pose sur une surface verticale"
    if o in TAPIS:
        return _mod("gdl_tapis").refus(g, doc, face)
    if o == "PARTERRE":
        return u"demande aussi une ligne de scène"
    if o == "EMPRISE":
        D = _mod("gdl_disposer")
        return D.refus(doc, oid, face, D.PRESETS[variante]["mode"])
    if o == MUR:
        if nature != SURFACE:
            return u"se pose sur une surface"
        return None if _mod("gdl_mur_rideau")._face_preselection(doc, [oid])[1] is not None else u"plusieurs faces"
    if nature != COURBE:
        return u"se pose sur une courbe"
    if o == "GARDE-CORPS":
        _mod("gdl_garde_corps").relire_courbe(doc, g, {})
        return None
    if o == "MOULURE":
        return _mod("gdl_corniches").decrire(g, _mod("gdl_core").unit_factor(doc))[1]
    if o == "TOUR":
        return _mod("gdl_tour").refus(g, doc) if variante == "courbe" else u"se pose en un point"
    if o == "BANQUETTE":
        return _mod("gdl_banquette").lire_courbe(doc, g)[2] or None
    if o == "CUISINE":
        C = _mod("gdl_cuisine")
        return C.refus_ilot(g, doc) if variante == C.ILOT else C.refus_courbe(g, doc)
    if o == "PIEDS":
        return _mod("gdl_pieds").refus_contour(g, doc)
    if o == "CADRE":
        plan, raison = _mod("gdl_cadre").rectangle(g, doc)
        return raison if plan is None else None
    E = _mod("escalier")
    if variante == "tremie":
        E.lire_tremie(doc, g)
        return None
    return E.refus_courbe(g)


class Changeur(object):
    """« Changer de type… » d'un objet posé. S'appelle avec (fiche actuelle, réglages) et rend None (annulé),
    {"spec", "valeurs"} (même place, options à montrer) ou {"fait": identifiant} (déjà remplacé)."""

    def __init__(self, doc, oid, entrees, spec_du_choix):
        """entrees : fonction qui rend les fiches du sélecteur ; spec_du_choix : choix -> fiche de l'objet."""
        import gdl_core as core
        self.doc, self.entrees, self.spec_du_choix = doc, entrees, spec_du_choix
        self.obj = doc.Objects.FindId(oid)
        self.k = core.unit_factor(doc)
        a = self.obj.Attributes
        ident = a.GetUserString(core.USER_ID) or ""
        MR = _mod("gdl_mur_rideau")
        self.mur = a.GetUserString(MR.MR_ID)
        if self.mur and MR.separer(doc, self.mur):      # copie faite dans Rhino : un mur à part
            self.obj = doc.Objects.FindId(oid)
            a = self.obj.Attributes
            self.mur = a.GetUserString(MR.MR_ID)
        self.outil = MUR if self.mur else OUTILS.get(ident, POINT)
        self.choix = ident.replace("DISPOSITION-", "DISPOSITION:", 1) if self.outil == POINT else None
        try:
            self.valeurs = json.loads(a.GetUserString(MR.MR_PARAMS if self.mur else core.USER_PARAMS) or "{}")
        except ValueError:
            self.valeurs = {}
        self.face = None            # numéro de la face d'un volume (disposition, mur-rideau) ; None : l'objet entier
        self.nature, self.entree = self._entree(a, core, MR)
        self.ecart = self._ecart()
        self._vus = {}

    def suivre(self, oid):
        """L'objet a été refait pendant que ses options étaient ouvertes : c'est le nouveau qu'il faudra remplacer."""
        self.obj = self.doc.Objects.FindId(oid)

    def _entree(self, a, core, MR):
        """(nature, objet d'entrée ou None) d'après les liens écrits sur l'objet."""
        import Rhino.Geometry as rg
        import gdl_lien
        if self.outil == POINT:
            return POINT, None
        if self.mur:
            liens = [a.GetUserString(MR.MR_SOURCE) or ""]
        else:
            liens = next((t.split(",") for t in (a.GetUserString(c) for c in (
                "Curiosity Support", "Curiosity Courbe", gdl_lien.CLE_COURBE, "Curiosity Emprise", core.LIEN)) if t), [])
        if not liens:
            if self.outil in ("MAIN", "CADRE", "TOUR", "TERRE") + TAPIS:
                return POINT, None
            s = self.valeurs.get("supports") or []
            seul = len(s) == 1 and s[0].get("type") == "points" and len(s[0].get("pts") or []) == 1
            return (POINT if seul else PERDUE), None
        ident, _s, face = liens[0].partition("|")     # « id » ou « id|face »
        g = gdl_lien._guid(ident)
        o = self.doc.Objects.FindId(g) if g is not None and len(liens) == 1 else None   # plusieurs supports : végétation
        if o is None:
            return PERDUE, None
        if isinstance(o.Geometry, rg.Curve):
            return COURBE, o
        if isinstance(o.Geometry, rg.Point):
            return POINT, o
        b = o.Geometry if isinstance(o.Geometry, rg.Brep) else o.Geometry.ToBrep() if isinstance(o.Geometry, rg.Extrusion) else None
        if face.isdigit() and b is not None and b.Faces.Count > 1:
            self.face = int(face)
        return SURFACE, o

    def _origine(self):
        """Point où l'outil actuel pose son objet sur l'entrée (unités du document), ou None."""
        import Rhino.Geometry as rg
        k, doc, v = self.k, self.doc, self.valeurs
        g = self.entree.Geometry
        o = None
        if self.outil == "GARDE-CORPS":
            return _mod("gdl_garde_corps").relire_courbe(doc, g, v)[1]
        if self.outil == "MAIN":
            E = _mod("escalier")
            return E.lire_tremie(doc, g)[0] if v.get("forme") == "tremie" else E.lire_foulee(doc, g)[0]
        if self.outil == "PIEDS":
            return g.GetBoundingBox(True).Min
        if self.outil == "CADRE":
            return _mod("gdl_cadre").rectangle(g, doc)[0].Origin
        if self.outil in ("MOULURE", "CORNICHE"):
            o = _mod("gdl_corniches").decrire(g, k)[0]["travees"][0]["pts"][0]
        elif self.outil in ("BANQUETTE", "EMPRISE", "PARTERRE", "RIDEAU"):
            o = v.get("origine")
        elif self.outil == "COUSSIN":
            o = v["repere"][0]
        elif self.outil == "VEGETATION":
            V = _mod("gdl_vegetation")
            o = V._origine(V.lire_supports(doc, [self.entree])[0])
        return rg.Point3d(o[0] * k, o[1] * k, o[2] * k) if o else None

    def _ecart(self):
        """Déplacement de l'objet depuis son entrée (copie, objet déplacé à la main) ; None s'il a été tourné."""
        import Rhino.Geometry as rg
        zero = rg.Vector3d(0, 0, 0)
        if self.entree is None or self.outil in (MUR, "CUISINE"):
            return zero
        xf = self.obj.InstanceXform
        if self.valeurs.get("tourne"):     # disposition, parterre : tourné avec son contour, pas à part de lui
            xf = rg.Transform.Multiply(xf, rg.Transform.Rotation(-math.radians(self.valeurs["tourne"]), rg.Vector3d.ZAxis, rg.Point3d.Origin))
        if self.outil in TAPIS:            # il se tourne comme on veut : seule sa place compte
            return zero
        if self.outil != "CADRE":
            for i in range(3):
                for j in range(3):
                    if abs(xf[i, j] - (1.0 if i == j else 0.0)) > 1e-6:
                        return None
        try:
            o = self._origine()
        except Exception:      # la courbe ne convient plus à l'outil actuel : rien à comparer
            o = None
        if o is None:
            return zero
        d = rg.Vector3d(xf[0, 3] - o.X, xf[1, 3] - o.Y, xf[2, 3] - o.Z)
        return d if d.Length > max(self.doc.ModelAbsoluteTolerance, 0.001 * self.k) else zero

    # -- ce qui est possible
    def refus(self, choix):
        """Raison pour laquelle ce type ne peut pas prendre la place de l'objet, ou None."""
        o = prefixe(choix)
        variante = choix.partition("|")[2] if o == "MAIN" else choix.partition(":")[2]
        meme = o == self.outil
        if o in ("FENETRE", "PORTE"):
            return None if meme else u"se pose dans un mur"
        if o == "MOULURE" and meme and variante in ("dessine", "element") and self.entree is None:
            if not self.valeurs.get("profil_libre" if variante == "dessine" else "element"):
                return u"la courbe d'origine n'existe plus"
        if o == "TOUR" and meme and variante == "courbe" and not self.valeurs.get("profil"):
            return u"demande une courbe : la sélectionner, puis lancer l'outil"
        if meme and not self._autre_entree(o, variante) and (o != "MAIN" and (o != "EMPRISE" or (self.nature == PERDUE or self.ecart is None) and self._meme_courbe(variante))):
            return None
        sur_courbe = o in ("GARDE-CORPS", "MOULURE", "BANQUETTE", "CUISINE", "PIEDS", "EMPRISE", "PARTERRE", "COUSSIN", "RIDEAU", MUR) \
            or variante in ("courbe", "tremie")
        if self.nature == POINT:
            if o == "CADRE" or self.outil == "CADRE":
                return u"un cadre est accroché à un mur"
            if o in TAPIS or self.outil in TAPIS:
                return u"un tapis est à plat, et suit ceux qu'il touche"
            return u"se pose sur une courbe ou une surface" if sur_courbe else None
        if meme and variante == self.valeurs.get("forme"):
            return None
        if self.nature == PERDUE:
            return u"la géométrie d'origine n'existe plus"
        if self.ecart is None:
            return u"l'objet a été tourné à part de sa géométrie d'origine"
        if not sur_courbe and o not in ("VEGETATION", "CADRE") + TAPIS:
            return u"se pose en un point"
        cle = choix if o in ("MAIN", "EMPRISE", "CUISINE") else o
        if cle not in self._vus:
            try:
                self._vus[cle] = self._essai(o, variante)
            except Exception as ex:      # Refus d'un outil, ou géométrie qu'il ne sait pas lire
                self._vus[cle] = u"%s" % ex or u"géométrie refusée"
        return self._vus[cle]

    def _meme_courbe(self, variante):
        """Disposition dont la courbe a été effacée : une courbe ouverte ne redevient que le même genre de disposition."""
        ligne = _mod("gdl_disposer").PRESETS[variante]["mode"] == "ligne"
        return ligne if self.valeurs.get("ouverte") else not ligne

    def _autre_entree(self, o, variante):
        """Cuisine contre un mur et îlot : même outil, mais la courbe n'y est pas lue de la même façon."""
        return o == "CUISINE" and (variante == _mod("gdl_cuisine").ILOT) != ("largeur_ilot" in self.valeurs)

    def _essai(self, o, variante):
        """L'outil o accepte-t-il l'entrée ? Rend son refus, ou None."""
        return essai(self.doc, self.entree, self.face, self.nature, o, variante)

    def possibles(self):
        """Entrées du sélecteur qui peuvent prendre la place de l'objet, type actuel compris."""
        return [e for e in self.entrees() if self.refus(e["choix"]) is None]

    def actuel(self, liste):
        """Choix du sélecteur qui correspond à l'objet posé."""
        if self.choix:
            return _mod("gdl_luminaires").choix_pose(self.choix, self.valeurs)
        choix = [e["choix"] for e in liste if prefixe(e["choix"]) == self.outil]
        if self.outil == MUR:
            return MUR + ":" + (self.valeurs.get("preset") or "Mur-rideau")
        return type_actuel(self.outil, self.valeurs, [(c, self.spec_du_choix(c)) for c in choix])

    # -- le remplacement
    def __call__(self, spec, valeurs):
        import gdl_lib
        import gdl_picker
        liste = self.possibles()
        actuel = spec.get("choix") or self.actuel(liste)
        cat = next((e["categorie"] for e in liste if e["choix"] == actuel), None)
        choix = gdl_picker.pick(liste, gdl_lib.vignette, u"Remplacer", cat, actuel,
                                u"Changer de type : %s" % TITRES[self.nature])
        if not choix or choix == actuel:
            return None
        o = prefixe(choix)
        if o in ("GARDE-CORPS", "CUISINE", MUR) and o != self.outil:   # outils qui assemblent des pièces d'Archicad
            absentes = gdl_lib.pieces_absentes()
            if absentes:
                import rhinoscriptsyntax as rs
                rs.MessageBox(absentes, 0, "Curiosity")
                return None
        nouveau = self.spec_du_choix(choix)
        if nouveau is None:
            return None
        if "maillage" in nouveau:
            return self._fait(_mod("gdl_maillage").remplacer(self.obj.Id, nouveau["maillage"], nouveau.get("root_dev")))
        a_designer = o == "MOULURE" and any(choix.endswith(":" + f) and not valeurs.get(c)
                                            for f, c in (("dessine", "profil_libre"), ("element", "element")))
        if o == self.outil and not a_designer and not self._autre_entree(o, choix.partition(":")[2]):
            nouveau = dict(nouveau, choix=choix)
            if o == MUR:
                return {"spec": nouveau, "valeurs": dict(valeurs, preset=choix.partition(":")[2])}
            meme = not actuel or prefixe(actuel) == o     # non après un détour par un meuble ; sans choix : perron
            ancien = self.spec_du_choix(actuel) if meme and actuel else spec
            v = reprendre(ancien, valeurs, nouveau, meme)
            if o == "CADRE":
                v.pop("image", None)      # l'image est tirée d'après le motif du nouveau cadre
                pa = parametres(ancien)
                if self.entree is not None or any(n in valeurs and not _pareil(valeurs[n], pa[n].default) for n in FORMAT_CADRE):
                    v.update((n, valeurs[n]) for n in FORMAT_CADRE if n in valeurs)
            return {"spec": nouveau, "valeurs": v}
        if self.nature == POINT and self.outil in (POINT, "MAIN") and o != "VEGETATION":
            return {"spec": dict(nouveau, choix=choix), "valeurs": reprendre(
                self.spec_du_choix(actuel) if "|" in actuel and self.outil == POINT else spec, valeurs, nouveau, False)}
        return self._fait(self.reposer(choix, nouveau, valeurs))

    def _fait(self, oid):
        return {"fait": oid} if oid else None

    def reposer(self, choix, spec, valeurs):
        """Pose le nouveau type sur l'entrée de l'objet, puis efface l'objet. Rend l'identifiant, None si annulé."""
        import gdl_core as core
        import rhinoscriptsyntax as rs
        o, doc = prefixe(choix), self.doc
        variante = choix.partition("|")[2] if o == "MAIN" else choix.partition(":")[2]
        cid = self.entree.Id if self.entree is not None else None
        if self.nature == POINT and o == "VEGETATION":
            t = self.obj.InstanceXform
            v = core.defaults_of(spec["tabs"], spec["general"])
            v["supports"] = [{"type": "points", "pts": [[0.0, 0.0, 0.0]]}]
            v = core.ask_options(spec, v, doc)
            r = None if v is None else _mod("gdl_vegetation").poser(
                doc, spec, v, (t[0, 3] / self.k, t[1, 3] / self.k, t[2, 3] / self.k))
        elif self.nature == POINT:
            return core.remplacer_par(self.obj.Id, spec)
        elif variante == "courbe" and o == "MAIN":
            r = _mod("escalier").poser_sur_courbe(doc, cid)
        elif variante == "tremie" and o == "MAIN":
            r = _mod("escalier").poser_dans_tremie(doc, cid)
        elif o == MUR:
            r = _mod("gdl_mur_rideau").commande(preset=variante, objets=[cid])
        else:
            communs = dict((n, valeurs[n]) for n in COMMUNS.get((self.outil, o), ()) if n in valeurs)
            r = spec["creer"](spec, (cid, self.face) if o in ("EMPRISE", "RIDEAU", "TAPIS") else cid, communs)
        if not r:
            return None
        neufs = self._neufs(o, r)
        if not any(n.Geometry.GetBoundingBox(True).IsValid for n in neufs):   # ex. emprise trop petite pour ses éléments
            for n in neufs:
                doc.Objects.Delete(n, True)
            rs.MessageBox(u"Rien ne tient sur cette géométrie avec ces réglages : l'objet d'origine est gardé.", 0, "Curiosity")
            return None
        self._habiller(o, neufs)
        self._effacer()
        rs.UnselectAllObjects()
        rs.SelectObject(neufs[0].Id)
        doc.Views.Redraw()
        return neufs[0].Id

    def _neufs(self, o, r):
        """Objets posés par le nouvel outil : un bloc, ou les pièces d'une cuisine ou d'un mur-rideau."""
        find = self.doc.Objects.FindId
        if o == MUR:
            return [x for x in (find(i) for i in r) if x is not None]
        if o == "CUISINE":
            C = _mod("gdl_cuisine")
            plan = find(r)
            ps = C.pieces_de(self.doc, plan.Attributes.GetUserString(C.T_CUISINE))
            return [plan] + [p for p in ps if p.Id != plan.Id]
        return [find(r)]

    def _habiller(self, o, neufs):
        """Le nouvel objet prend le calque, les groupes et la couleur d'affichage de l'ancien, et sa place s'il avait été
        déplacé à part de sa courbe. Un mur-rideau garde ses propres calques, dans un sens comme dans l'autre."""
        import Rhino.Geometry as rg
        import System
        d = self.ecart
        xf = rg.Transform.Translation(d) if d is not None and d.Length > 0 else None
        avant = self.obj.Attributes
        for i, n in enumerate(neufs):
            oid = n.Id
            if xf is not None:
                self.doc.Objects.Transform(oid, xf, True)
                n = self.doc.Objects.FindId(oid)
                neufs[i] = n
            if MUR in (o, self.outil):
                continue
            a = n.Attributes.Duplicate()
            a.LayerIndex = avant.LayerIndex
            a.ColorSource, a.ObjectColor = avant.ColorSource, avant.ObjectColor
            for g in avant.GetGroupList() or []:
                a.AddToGroup(g)
            self.doc.Objects.ModifyAttributes(oid, a, True)
            neufs[i] = self.doc.Objects.FindId(oid)

    def _effacer(self):
        """Retire l'ancien objet (toutes les pièces d'une cuisine ou d'un mur-rideau) et ses blocs devenus inutiles."""
        doc = self.doc
        if self.mur:
            _mod("gdl_mur_rideau").supprimer(doc, self.mur)
            return
        objets = [self.obj]
        if self.outil == "CUISINE":
            C = _mod("gdl_cuisine")
            objets = C.ensemble(doc, self.obj) or objets
        defs = set()
        for x in objets:
            defs.add((x.InstanceDefinition.Index, x.Attributes.GetUserString(_mod("gdl_core").USER_ID)))
            doc.Objects.Delete(x, True)
        for i, ident in defs:
            _mod("gdl_core").effacer_bloc(doc, doc.InstanceDefinitions[i], ident)
        if self.outil == "VEGETATION":
            _mod("gdl_vegetation").purger(doc)
