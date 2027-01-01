# -*- coding: utf-8 -*-
"""Piloter Curiosity par script, sans fenêtre ni clic (agents, essais). Mode d'emploi : docs/piloter-curiosity.md

    import curiosity
    curiosity.outils()                                          outils et mobilier
    curiosity.reglages("garde-corps:Barreaux")                  réglages, valeurs par défaut et possibles
    ids = curiosity.poser("garde-corps", courbe, hauteur=1.1)   identifiants posés
    curiosity.lire(ids[0])                                      {"outil", "reglages", ...}
    ids = curiosity.modifier(ids[0], hauteur=0.9)               refait à la même place

UNITÉS : réglages en MÈTRES, toujours ; géométrie et points dans l'unité du document (reglages() donne l'unité). Une erreur est une Erreur
dont le texte, en français, dit quoi corriger.

Le module ne contient pas la logique des outils : il appelle le code des commandes (creer, modifier,
gdl_core.edit_object) en répondant à la place de l'utilisateur (_Reponses). Une question ou une boîte de
message sans réponse prévue devient une Erreur : aucune fenêtre ne peut s'ouvrir.
"""
from __future__ import division, print_function, absolute_import
import difflib, importlib, json, math, os, re, sys, unicodedata
_ici = os.path.dirname(os.path.abspath(__file__))
_racine = os.path.dirname(_ici)
# Même règle que gdl.py : ce dossier d'abord, et on oublie les modules Curiosity chargés d'un autre dossier.
for _p in (_ici, _racine):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)   # la racine en dernier, donc en tête : le paquet gdl/ passe avant rhino/gdl.py
_noms = set(f[:-3] for f in os.listdir(_ici) if f.endswith(".py")) | set(["gdl"])
for _n, _m in list(sys.modules.items()):
    _f = getattr(_m, "__file__", None)
    if _f and _n != __name__ and _n.split(".")[0] in _noms and not os.path.abspath(_f).startswith(_racine + os.sep):
        del sys.modules[_n]
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_core as core
import gdl_teintes as T

CALCULES = ("verif", "convention", "bilan", "constat", "constat_allege", "schema_bloc", "autre_tirage_u", "autre_tirage_v")   # champs d'affichage, sans effet
VIDE = "00000000-0000-0000-0000-000000000000"


class Erreur(Exception):
    """Demande impossible ; le texte dit quoi corriger."""


class Identifiants(list):
    """Liste d'identifiants (System.Guid). entree : objets d'entrée ajoutés au dessin quand on a donné une
    géométrie ; messages : ce que l'outil a écrit (remarques, réglages corrigés)."""
    entree = ()
    messages = ()


def _mod(nom):
    """Module chargé à la demande : un outil cassé n'empêche pas les autres de marcher."""
    return importlib.import_module(nom)


def _norm(t):
    t = unicodedata.normalize("NFD", u"%s" % t)
    return u"".join(c for c in t if unicodedata.category(c) != "Mn").lower().strip()


def _proches(nom, possibles, n=5):
    """Les noms les plus ressemblants : ceux qui contiennent le texte, puis les voisins à l'orthographe."""
    q, par = _norm(nom), {}
    for p in possibles:
        par.setdefault(_norm(p), p)
    out = [par[c] for c in sorted(par) if q and q in c][:n]
    for c in difflib.get_close_matches(q, list(par), n, 0.5):
        if par[c] not in out:
            out.append(par[c])
    return out[:n]


def _suggestion(nom, possibles):
    p = _proches(nom, possibles)
    return u" Proches : %s." % u", ".join(u"« %s »" % x for x in p) if p else u""


def _doc():
    if sc.doc is None or not isinstance(sc.doc, Rhino.RhinoDoc):
        sc.doc = Rhino.RhinoDoc.ActiveDoc
    if sc.doc is None:
        raise Erreur(u"Aucun document Rhino ouvert.")
    return sc.doc


# ----------------------------------------------------------------------------
# Répondre à la place de l'utilisateur
# ----------------------------------------------------------------------------
class _Journal(object):
    """Garde ce que les outils impriment, tout en le laissant passer."""
    encoding = "utf-8"

    def __init__(self, sortie):
        self.sortie, self.textes = sortie, []

    def write(self, t):
        self.textes.append(u"%s" % t)
        if self.sortie is not None:
            self.sortie.write(t)

    def flush(self):
        try:
            self.sortie.flush()
        except Exception:
            pass

    def lignes(self):
        return [l.strip() for l in u"".join(self.textes).splitlines() if l.strip()]


class _Reponses(object):
    """Le temps d'un appel, remplace les questions de l'interface par des réponses.
    objets, points : réponses aux désignations, dans l'ordre (None : Entrée) ; reglages : appliqués à la
    fenêtre d'options ; autres : [(module, nom, fonction)] pour les questions propres à un outil."""

    def __init__(self, reglages=None, bruts=None, objets=(), points=(), reel=None, selection=(), liste=None, autres=()):
        self.reglages, self.bruts = reglages or {}, bruts or {}
        self.objets, self.points, self.reel = list(objets), list(points), reel
        self.selection, self.liste, self.autres = list(selection), liste, list(autres)
        self.remarques = []

    def __enter__(self):
        def suivant(file_, genre):
            def f(invite="", *a, **k):
                if not file_:
                    raise Erreur(u"L'outil demande encore %s (« %s ») : cas non prévu sans fenêtre." % (genre, invite))
                return file_.pop(0)
            return f

        def plusieurs(invite="", *a, **k):
            out, self.objets[:] = list(self.objets), []
            if not out:
                raise Erreur(u"L'outil demande encore des objets (« %s ») : cas non prévu sans fenêtre." % invite)
            return out

        def reel(invite="", *a, **k):
            if self.reel is None:
                raise Erreur(u"L'outil demande un nombre (« %s ») : cas non prévu sans fenêtre." % invite)
            return self.reel

        def liste(items, *a, **k):
            if self.liste is None:
                raise Erreur(u"L'outil demande un choix dans une liste : cas non prévu sans fenêtre.")
            return self.liste(items)

        def message(texte="", *a, **k):
            raise Erreur(u"%s" % texte)

        def question(invite="", *a, **k):
            raise Erreur(u"L'outil pose une question (« %s ») : cas non prévu sans fenêtre." % invite)

        rien = lambda *a, **k: 0
        poses = [(core, "ask_options", self.options),
                 (rs, "GetObject", suivant(self.objets, u"un objet")), (rs, "GetObjects", plusieurs),
                 (rs, "GetPoint", suivant(self.points, u"un point")), (rs, "GetReal", reel),
                 (rs, "GetString", question), (rs, "GetInteger", question), (rs, "GetPointOnCurve", question),
                 (rs, "StringBox", question), (rs, "OpenFileName", question), (rs, "ListBox", liste),
                 (rs, "MessageBox", message), (rs, "SelectedObjects", lambda *a, **k: list(self.selection)),
                 # la sélection de l'utilisateur n'est ni lue ni changée
                 (rs, "SelectObject", rien), (rs, "UnselectAllObjects", rien)] + self.autres
        self.avant = [(m, n, getattr(m, n)) for m, n, _f in poses]
        for m, n, f in poses:
            setattr(m, n, f)
        self.sortie, sys.stdout = sys.stdout, _Journal(sys.stdout)
        self.journal = sys.stdout
        return self

    def __exit__(self, *a):
        sys.stdout = self.sortie
        for m, n, f in self.avant:
            setattr(m, n, f)
        return False

    def options(self, spec, values, doc, type_label=None, blocs=None):
        """Ce que fait la fenêtre d'options : contraintes à l'ouverture, puis à chaque réglage changé."""
        f = spec["constrain"] or (lambda vals, changed="": vals)   # le mobilier modélisé n'a pas de contrainte
        v = dict(core._call_constrain(f, dict(values, **self.bruts), ""))
        v.update(self.reglages)
        for p in _champs(spec):
            if p.name in self.reglages:
                v = dict(core._call_constrain(f, v, p.name))
        for n, x in self.reglages.items():
            if n in v and not _egal(v[n], x):
                self.remarques.append(u"Réglage « %s » : %s demandé, %s retenu (contrainte de l'outil)." % (n, x, v[n]))
        if v.get("_bloque"):
            raise Erreur(u"Escalier impossible : %s." % v["_bloque"])
        return v

    def messages(self):
        return self.journal.lignes() + self.remarques


def _egal(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError, AttributeError):       # AttributeError : float(liste) sous IronPython (une couleur)
        return a == b


# ----------------------------------------------------------------------------
# Réglages : lecture des paramètres d'une fiche (spec)
# ----------------------------------------------------------------------------
_TYPES = {"length": u"longueur", "int": u"entier", "real": u"nombre", "bool": u"oui/non", "color": u"couleur [r, v, b]",
          "string": u"texte", "choice": u"choix"}


def _champs(spec):
    return [p for p in list(spec["general"]) + [q for _t, ps in spec["tabs"] for q in ps]
            if p.kind != "title" and p.name not in CALCULES]


def _choix(p):
    """[(valeur, libellé)] d'un réglage à choix, ou None. « Bloc du dessin… » (à désigner) n'en est pas un."""
    opts = p.options if p.kind == "choice" else getattr(p, "valeurs", None)
    if p.kind == "widget" and p.name in ("forme", "ouverture") and opts is None and not hasattr(p, "choix_script"):   # fenêtre dans un mur
        M = _mod("gdl_menuiserie_plan")
        opts = M.FORMES if p.name == "forme" else [o for n in (1, 2, 3) for o in M.ouvertures("rect", n)]
        opts = [o for i, o in enumerate(opts) if o[0] not in [x[0] for x in opts[:i]]]
    opts = getattr(p, "choix_script", opts)
    if opts is None:
        return None
    return [(v, l) for v, l in opts if not (u"%s" % v).startswith("selection:")]


def _accepte_bloc(p):
    return hasattr(p, "valeurs") or (p.kind == "choice" and p.name.endswith("_src"))


NOMS_UNITES = {"mm": u"millimètres", "cm": u"centimètres", "m": u"mètres"}
SUITES = ("largeurs", "hauteurs")   # mur-rideau : suites en texte, dans l'unité du document


def _unite_doc():
    u = core.unit_label(_doc())
    return NOMS_UNITES.get(u, u)


def _unite(p):
    """Unité d'un réglage, en clair ; None si la question ne se pose pas (choix, texte, oui/non...)."""
    if p.kind == "length":
        return u"mètres"
    if p.kind == "string" and p.name in SUITES:
        return u"%s (unité du document)" % _unite_doc()
    if p.kind != "real":
        return None
    t = _norm(p.label)
    if u"°" in t or "degre" in t or "angle" in t or "inclinaison" in t:
        return u"degrés"
    if p.name in ("loi_a", "loi_b", "loi_pas"):
        return u"celle du réglage qui varie (mètres pour une longueur)"
    return u"sans unité (degrés si c'est un angle)"


def _nombre(x):
    return (u"%.4f" % x).rstrip("0").rstrip(".")


def _longueur(nom, label, v, lo, hi, defaut):
    """Longueur en mètres, ou Erreur si elle n'est pas possible ou manifestement pas en mètres : hors des bornes de
    l'outil, ou plus de 50 fois la valeur par défaut (110 pour un garde-corps de 1,10 m)."""
    ou = u"Réglage « %s » (%s) : " % (nom, label)
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise Erreur(ou + u"un nombre est attendu, en mètres, reçu « %s »." % v)
    def possible(y):
        return (lo is None or y >= lo - 1e-9) and (hi is None or y <= hi + 1e-9)
    try:
        d = abs(float(defaut or 0))
    except (TypeError, ValueError):
        d = 0.0
    def demesure(y):
        return abs(y) >= 1.0 and (abs(y) > 50.0 * d if d else hi is None and abs(y) > 100.0)
    if possible(x) and not demesure(x):
        return x
    t = ou + u"%s m est hors d'échelle" % _nombre(x)
    if lo is not None or hi is not None:
        t += u" (possible : de %s à %s m)" % (u"…" if lo is None else _nombre(lo), u"…" if hi is None else _nombre(hi))
    if d:
        t += u", la valeur par défaut est %s m" % _nombre(d)
    t += u". Les réglages sont en mètres, même si le document est en %s." % _unite_doc()
    # l'unité la plus vraisemblable : celle qui ramène la valeur au plus près du défaut
    essais = [(abs(math.log(x / f / d)) if d and x > 0 else 0.0, x / f, u) for f, u in
              ((core.unit_factor(_doc()), _unite_doc()), (100.0, u"centimètres"), (1000.0, u"millimètres"))
              if f > 1.0 and possible(x / f) and not demesure(x / f)]
    if essais:
        _e, y, u = min(essais, key=lambda e: e[0])
        t += u" Pour %s %s, écrire %s." % (_nombre(x), u, _nombre(y))
    raise Erreur(t)


def _suite(p, v):
    """Suite de longueurs du mur-rideau, dans l'unité du document : chaque terme de 5 cm à 50 m."""
    t = u"%s" % (v if not isinstance(v, (list, tuple)) else u", ".join(u"%s" % x for x in v))
    k = core.unit_factor(_doc())
    for mot in re.findall(r"\d+(?:\.\d+)?", t):
        if not 0.05 <= float(mot) / k <= 50.0:
            raise Erreur(u"Réglage « %s » (%s) : %s fait %g m, hors d'échelle. Exception à la règle des mètres : cette suite est "
                         u"dans l'unité du document (%s)." % (p.name, p.label, mot, float(mot) / k, _unite_doc()))
    return t


def _fiche(p):
    d = {"nom": p.name, "libelle": p.label, "type": _TYPES.get(p.kind, u"composant" if hasattr(p, "valeurs") else u"spécial"),
         "defaut": p.default, "avance": bool(getattr(p, "avance", False))}
    ch = _choix(p)
    if ch is not None:
        d["choix"] = ch
        if p.kind == "widget" and not hasattr(p, "valeurs"):
            d["type"] = u"choix"
    u = _unite(p)
    if u:
        d["unite"] = u
    if p.lo is not None:
        d["min"] = p.lo
    if p.hi is not None:
        d["max"] = p.hi
    if _accepte_bloc(p):
        d["bloc"] = u"« bloc:<nom> » : un bloc du dessin"
    return d


def _valeur(p, v, doc):
    """Valeur donnée par l'appelant -> valeur du réglage, ou Erreur."""
    ou = u"Réglage « %s » (%s) : " % (p.name, p.label)
    if p.kind == "length":
        return _longueur(p.name, p.label, v, p.lo, p.hi, p.default)
    if p.kind == "string" and p.name in SUITES:
        return _suite(p, v)
    if p.kind in ("int", "real"):
        try:
            x = float(v)
        except (TypeError, ValueError):
            raise Erreur(ou + u"un nombre est attendu, reçu « %s »." % v)
        if (p.lo is not None and x < p.lo - 1e-9) or (p.hi is not None and x > p.hi + 1e-9):
            raise Erreur(ou + u"%s est hors limites (de %s à %s)." % (v, p.lo, p.hi))
        return int(round(x)) if p.kind == "int" else x
    if p.kind == "bool":
        if _norm(v) in ("non", "faux", "false", "0", "0.0"):
            return 0
        if _norm(v) in ("oui", "vrai", "true", "1", "1.0"):
            return 1
        raise Erreur(ou + u"répondre par oui ou non (True ou False), reçu « %s »." % v)
    if p.kind == "color" or getattr(p, "matiere", None) is not None:      # teinte libre ou image : docs/teintes.md
        if T.dynamique(v):
            q = T.lire(v)
            if q is None:
                raise Erreur(ou + u"« %s » n'est ni une teinte (teinte:RRGGBB) ni une image (gdl_teintes.image(chemin, largeur en cm))." % v)
            return list(q["rgb"]) if p.kind == "color" and q["nature"] == T.TEINTE else v
        if p.kind != "color" and isinstance(v, (list, tuple)) and len(v) == 3:
            return T.teinte(v)
    if p.kind == "color":
        try:
            r, g, b = [max(0, min(255, int(c))) for c in v]
        except (TypeError, ValueError):
            raise Erreur(ou + u"une couleur s'écrit [rouge, vert, bleu], de 0 à 255.")
        return [r, g, b]
    ch = _choix(p)
    if ch is None:
        return (u"%s" % v) if p.kind == "string" else v
    for val, lab in ch:
        if core._same(val, v) or _egal(val, v) or _norm(lab) == _norm(v):
            return val
    t = u"%s" % v
    if _accepte_bloc(p) and t.startswith("bloc:"):
        if doc.InstanceDefinitions.Find(t[5:]) is None:
            noms = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Name]
            raise Erreur(ou + u"le bloc « %s » n'existe pas dans le dessin.%s" % (t[5:], _suggestion(t[5:], noms)))
        return t
    if hasattr(p, "valeurs") and t.startswith("gdl:") and not t.startswith("gdl:gen:") and _mod("gdl_lib").library().find(t[4:]) is not None:
        return t
    raise Erreur(ou + u"« %s » n'est pas possible. Valeurs : %s%s."
                 % (v, u", ".join(u"%r (%s)" % (a, b) if not isinstance(a, str) else u"« %s » (%s)" % (a, b) for a, b in ch[:40]),
                    u", ou « bloc:<nom> »" if _accepte_bloc(p) else u""))


def _verifier(spec, reglages, doc, outil):
    """Réglages demandés -> valeurs sûres. Tout est contrôlé avant de toucher au dessin."""
    if spec.get("anciens"):          # réglages retirés de la fenêtre, encore employés par des scripts et des macros
        reglages = spec["anciens"](reglages)
    par = dict((p.name, p) for p in _champs(spec))
    bas = dict((_norm(n), n) for n in par)
    out = {}
    for n, v in reglages.items():
        nom = bas.get(_norm(n))
        if nom is None:
            raise Erreur(u"Réglage inconnu « %s » pour « %s ».%s Voir reglages(\"%s\")."
                         % (n, outil, _suggestion(n, list(par)) or u" Réglages : %s." % u", ".join(sorted(par)[:30]), outil))
        out[nom] = _valeur(par[nom], v, doc)
    return out


# ----------------------------------------------------------------------------
# Entrées : identifiants, géométries, points
# ----------------------------------------------------------------------------
def _guid(x):
    if isinstance(x, System.Guid):
        return x
    if isinstance(x, rdo.RhinoObject):
        return x.Id
    if isinstance(x, rdo.ObjRef):
        return x.ObjectId
    try:
        return System.Guid(u"%s" % x)
    except Exception:
        return None


def _objet(x, quoi=u"objet"):
    g = _guid(x)
    o = _doc().Objects.FindId(g) if g is not None else None
    if o is None or o.IsDeleted:
        raise Erreur(u"Aucun %s « %s » dans le dessin (identifiant faux, ou objet refait depuis : modifier() rend le "
                     u"nouvel identifiant)." % (quoi, x))
    return o


def _nature(g):
    if isinstance(g, rg.Point):
        return "point"
    if isinstance(g, rg.Curve):
        return "courbe"
    if isinstance(g, rg.Extrusion) or isinstance(g, rg.Brep) or isinstance(g, rg.Surface):
        return "surface"
    if isinstance(g, rg.Mesh):
        return "maillage"
    return u"%s" % type(g).__name__


def _nombres(x):
    if isinstance(x, (rg.Point3d, rg.Point3f)):
        return rg.Point3d(x.X, x.Y, x.Z)
    if isinstance(x, rg.Point):
        return x.Location
    if isinstance(x, (tuple, list)) and len(x) in (2, 3):
        try:
            c = [float(v) for v in x]
        except (TypeError, ValueError):
            return None
        return rg.Point3d(c[0], c[1], c[2] if len(c) == 3 else 0.0)
    return None


def _point(x, outil):
    p = _nombres(x)
    if p is None and _guid(x) is not None:
        g = _objet(x).Geometry
        p = g.Location if isinstance(g, rg.Point) else None
    if p is None:
        raise Erreur(u"« %s » se pose en un point : donner (x, y, z) dans l'unité du document, ou un objet point." % outil)
    return p


class _Entree(object):
    """Objets d'entrée d'une pose. Une géométrie donnée est ajoutée au dessin (l'outil y reste lié) et
    retirée si la pose échoue."""

    def __init__(self, doc):
        self.doc, self.ajoutes = doc, []

    def objet(self, x, admis, outil, attendu):
        geo = None
        if isinstance(x, rg.GeometryBase):
            geo = x
        elif isinstance(x, (rg.Polyline, rg.Line, rg.Arc, rg.Circle, rg.Rectangle3d, rg.Ellipse)):
            geo = x.ToNurbsCurve()
        elif isinstance(x, rg.Box):
            geo = x.ToBrep()
        elif "point" in admis and _nombres(x) is not None:
            geo = rg.Point(_nombres(x))
        if geo is None:
            if x is None or _guid(x) is None:
                raise Erreur(u"« %s » attend %s : donner l'identifiant d'un objet du dessin ou une géométrie Rhino." % (outil, attendu))
            o = _objet(x, u"objet d'entrée")
            self._controler(o.Geometry, admis, outil, attendu)
            return o.Id
        self._controler(geo, admis, outil, attendu)
        g = self.doc.Objects.AddPoint(geo.Location) if isinstance(geo, rg.Point) else self.doc.Objects.Add(geo)
        if str(g) == VIDE:
            raise Erreur(u"Rhino refuse la géométrie d'entrée de « %s » (invalide ?)." % outil)
        self.ajoutes.append(g)
        return g

    def _controler(self, g, admis, outil, attendu):
        if _nature(g) not in admis:
            raise Erreur(u"« %s » attend %s ; reçu : %s." % (outil, attendu, _nature(g)))

    def retirer(self):
        for g in self.ajoutes:
            self.doc.Objects.Delete(g, True)
        self.ajoutes = []


# ----------------------------------------------------------------------------
# Les outils
# ----------------------------------------------------------------------------
class _Demande(object):
    """Une pose en cours : ce que reçoivent les fonctions _poser_*."""
    def __init__(self, outil, variante, spec, entree, reglages, extras, doc):
        self.outil, self.variante, self.spec, self.brut = outil, variante, spec, entree
        self.reglages, self.extras, self.doc = reglages, extras, doc
        self.entree = _Entree(doc)
        self.reponses = None

    def objet(self, admis, attendu, x=None):
        g = self.entree.objet(self.brut if x is None else x, admis, self.outil, attendu)
        return g if x is self.extras.get("profil") and x is not None else self._echelle(g)

    def _echelle(self, oid):
        """Une entrée de moins de 10 cm a presque toujours été tracée en mètres dans un document en cm ou en mm."""
        geo = self.doc.Objects.FindId(oid).Geometry
        d = geo.GetBoundingBox(True).Diagonal.Length / core.unit_factor(self.doc)
        if d < 0.1 and _nature(geo) != "point":
            raise Erreur(u"L'entrée de « %s » ne mesure que %s m : elle est hors d'échelle. La géométrie se donne dans l'unité du "
                         u"document (%s) : multiplier les mètres par %s." % (self.outil, _nombre(d), _unite_doc(), _nombre(core.unit_factor(self.doc))))
        return oid

    def avec(self, **k):
        self.reponses = _Reponses(self.reglages, **k)
        return self.reponses

    def direction(self, p):
        """Second point demandé par les outils posés en un point : la direction, ou Entrée."""
        a = self.extras.get("direction")
        if a is None:
            return None
        a = math.radians(float(a))
        d = core.unit_factor(self.doc)
        return rg.Point3d(p.X + d * math.cos(a), p.Y + d * math.sin(a), p.Z)


def _poser_courbe(d):
    """Garde-corps, pieds, corniche, disposition dans une emprise : une courbe (ou une surface), puis les options."""
    admis = ("courbe", "surface") if d.outil == "emprise" else ("courbe",)
    cid = d.objet(admis, OUTILS[d.outil]["entree"])
    motif = None
    if d.outil == "garde-corps" and d.extras.get("motif"):
        FE = _mod("gdl_ferronnerie")
        try:
            motif = FE.lire_courbes(d.doc, [rs.coercecurve(d.entree.objet(c, ("courbe",), d.outil, u"une courbe du motif")) for c in d.extras["motif"]])
        except FE.Refus as ex:
            raise Erreur(u"Motif : %s." % ex)
    with d.avec(objets=[cid]):
        if motif:
            return d.spec["creer"](d.spec, None, _mod("gdl_garde_corps").avec_courbes(
                dict(_mod("gdl_core").defaults_of(d.spec["tabs"], d.spec["general"])), motif))
        if d.outil == "emprise":   # désignée ici : la disposition ne repose pas la question (face d'un volume : face=n)
            return d.spec["creer"](d.spec, (rs.coerceguid(cid), d.extras.get("face")))
        return d.spec["creer"](d.spec)


def _poser_parterre(d):
    """Une salle et une ligne de scène, puis les options."""
    x = d.brut
    if not isinstance(x, (list, tuple)) or len(x) != 2:
        raise Erreur(u"« parterre » attend (salle, scène) : un contour fermé ou un sol de niveau, et une courbe ouverte.")
    salle, scene = d.objet(("courbe", "surface"), u"la salle", x[0]), d.objet(("courbe",), u"la ligne de scène", x[1])
    poteaux = [d.objet(("courbe", "surface"), u"un poteau", p) for p in d.extras.get("poteaux") or ()]
    with d.avec():
        return d.spec["creer"](d.spec, (rs.coerceguid(salle), d.extras.get("face"), rs.coerceguid(scene), [rs.coerceguid(p) for p in poteaux]))


def _poser_rideau(d):
    """Une surface verticale, puis les options. sol : objet, niveau (unités du dessin), ou rien : le bas de la surface."""
    cid, sol = d.objet(("surface",), OUTILS["rideau"]["entree"]), d.extras.get("sol")
    if isinstance(sol, (int, float)):
        sol = float(sol) / core.unit_factor(d.doc)
    elif sol is not None:
        sol = str(rs.coerceguid(sol))
    emb = d.extras.get("embrasses") or ()
    plus = None
    if emb:                                            # rectangles, ou (rectangle, point fixe)
        GR = _mod("gdl_rideau_tissu")
        plus = GR.embrasses_script(d.doc, rs.coerceguid(cid), d.extras.get("face"),
                                              [(str(rs.coerceguid(e[0])), rs.coerce3dpoint(e[1])) if isinstance(e, (list, tuple)) else (str(rs.coerceguid(e)), None) for e in emb])
    with d.avec():
        return d.spec["creer"](d.spec, (rs.coerceguid(cid), d.extras.get("face"), sol), plus)


def _poser_tour(d):
    """Un point ; ou le demi-profil et un point de son axe."""
    TO = _mod("gdl_tour")
    if d.variante != "courbe":
        p = _point(d.brut, d.outil)
        with d.avec(points=[p, d.direction(p)]):
            return TO.creer(d.spec, False)
    if d.extras.get("axe") is None:
        raise Erreur(u"« profil:courbe » demande axe=(x, y, z) : un point de l'axe de la pièce, ou du mur pour une moulure.")
    cid = d.objet(("courbe",), OUTILS[d.outil]["entree"])
    with d.avec(points=[_point(d.extras["axe"], "axe")]):
        return TO.creer(d.spec, cid)


def _poser_moulure(d):
    cid = d.objet(("courbe",), OUTILS[d.outil]["entree"])
    M = _mod("gdl_moulure")
    forme = d.reglages.get("forme") or d.variante
    bruts, objets, points = {}, [], []
    if forme == M.ELEMENT:
        bruts["element"] = _bloc(d, "element", u"la forme « Élément 3D répété »")
    elif forme == M.DESSINE:
        if d.extras.get("profil") is None:
            raise Erreur(u"La forme « Profil dessiné » demande profil=<courbe fermée, à plat : x saillie, y hauteur>.")
        objets.append(d.objet(("courbe",), u"une courbe fermée comme profil", d.extras["profil"]))
        points.append(_point(d.extras["accroche"], "accroche") if d.extras.get("accroche") is not None else None)
    with d.avec(objets=objets, points=points, bruts=bruts):
        return M.creer(d.spec, cid, dict(bruts, forme=forme))


def _bloc(d, cle, pour):
    b = u"%s" % (d.extras.get(cle) or "")
    if not b.startswith("bloc:") or d.doc.InstanceDefinitions.Find(b[5:]) is None:
        raise Erreur(u"%s demande %s=\"bloc:<nom>\", avec le nom d'un bloc du dessin%s." % (pour[0].upper() + pour[1:], cle, u" (reçu : « %s »)" % b if b else u""))
    return b


def _poser_banquette(d):
    cid = d.objet(("courbe",), OUTILS[d.outil]["entree"])
    with d.avec():
        return _mod("gdl_banquette").poser(d.doc, cid, d.spec)


def _poser_coussin(d):
    """Une ou plusieurs formes planes, et ce qui les reçoit."""
    CO = _mod("gdl_coussin")
    L = d.brut if isinstance(d.brut, (list, tuple)) else [d.brut]
    formes = [d.objet(("courbe", "surface"), OUTILS[d.outil]["entree"], x) for x in L]
    s = d.extras.get("supports")
    if s is None or s in (CO.SOL, CO.SANS):
        s = s or CO.SOL
    else:
        s = [_objet(x, u"un support").Id for x in (s if isinstance(s, (list, tuple)) else [s])]
    with d.avec():
        return CO.creer(d.spec, formes, None, s)


def _poser_point(d):
    """Objets posés en un point : bibliothèque, escalier par sa forme, dispositions de mobilier."""
    p = _point(d.brut, d.outil)
    with d.avec(points=[p, d.direction(p)], reel=d.extras.get("hauteur_plafond", 2.5)):
        if "maillage" in d.spec:
            return _mod("gdl_maillage").poser(d.spec["maillage"], d.spec["root_dev"])
        if "creer" in d.spec:
            return d.spec["creer"](d.spec)
        if d.spec["id"].startswith("LIB:") and _mod("gdl_plafond").candidat(d.spec):
            return _mod("gdl_plafond").create(d.spec)
        return core.create_object(d.spec)


def _poser_escalier(d):
    if d.variante == "tremie":
        cid = d.objet(("courbe",), u"un rectangle (la trémie), courbe fermée")
        with d.avec():
            return _mod("escalier").poser_dans_tremie(d.doc, cid)
    if d.variante != "courbe":
        return _poser_point(d)
    cid = d.objet(("courbe",), u"une courbe ouverte (ligne de foulée, du bas vers le haut)")
    with d.avec():
        return _mod("escalier").poser_sur_courbe(d.doc, cid)


def _face(d):
    x, i = d.brut, None
    if isinstance(x, (tuple, list)) and len(x) == 2:
        x, i = x[0], int(x[1])
    oid = d.objet(("surface",), OUTILS[d.outil]["entree"], x)
    o = d.doc.Objects.FindId(oid)
    b = _mod("gdl_mur_rideau")._brep_of(o.Geometry)
    n = b.Faces.Count
    if i is None and n == 1:
        i = 0
    if i is None or not 0 <= i < n:
        raise Erreur(u"Cet objet a %d faces : donner (identifiant, numéro de face), de 0 à %d." % (n, n - 1))
    return o, b.Faces[i]


def _poser_mur_rideau(d):
    MR = _mod("gdl_mur_rideau")
    face = _face(d)
    with d.avec(autres=[(MR, "choisir_face", lambda doc: face)]):
        return MR.commande(preset=d.variante if d.variante in MR.PRESETS else None)


def _mur_donne(d):
    """(mur, point, à moins de 10 cm du mur) quand l'entrée est (mur en volume fermé, point). Le point peut être sur une arête : le pied du mur."""
    x = d.brut
    if not isinstance(x, (tuple, list)) or len(x) != 2:
        raise Erreur(u"« %s » attend (mur, point) : un mur en volume fermé et un point sur sa face extérieure, au milieu "
                     u"de l'ouverture." % d.outil)
    mur = d.objet(("surface",), u"un mur en volume fermé", x[0])
    if _mod("gdl_menuiserie")._mur_volume(mur) is None:
        raise Erreur(u"Ce mur n'est pas un volume fermé : il ne peut pas être percé.")
    p = _point(x[1], d.outil)
    g = d.doc.Objects.FindId(mur).Geometry
    b = g if isinstance(g, rg.Brep) else g.ToBrep()
    return mur, p, b.ClosestPoint(p).DistanceTo(p) < 0.1 * core.unit_factor(d.doc)


def _mur_et_point(d):
    mur, p, pres = _mur_donne(d)
    pos = _mod("gdl_menuiserie").position_au_point(mur, p) if pres else None
    if pos is None:
        raise Erreur(u"Le point donné n'est pas sur une face verticale du mur (à 10 cm près) : le prendre au milieu de l'ouverture, "
                     u"sur la face extérieure.")
    return pos


def _poser_fenetre(d):
    """Une courbe fermée posée sur un mur, ou (mur, point) pour une forme prête."""
    G = _mod("gdl_fenetre_courbe")
    with d.avec():
        v = d.reponses.options(d.spec, dict(G.M.DEFAUTS, allege=G.ALLEGE), d.doc)
        G.ancien.veiller()
        try:
            if isinstance(d.brut, (tuple, list)) and len(d.brut) == 2:
                return G.poser_au_point(d.doc, v, _mur_et_point(d)[3], _point(d.brut[1], d.outil), v.get("allege", G.ALLEGE))
            return G.poser_sur_courbe(d.doc, d.objet(("courbe",), OUTILS[d.outil]["entree"]), v)
        except G.Refus as ex:
            raise Erreur(u"Fenêtre impossible : %s" % ex)


def _poser_porte(d):
    """Une courbe fermée dont le bas est au pied d'un mur, ou (mur, point) : la porte descend au pied du mur, sous ce point."""
    G = _mod("gdl_porte")
    with d.avec():
        v = d.reponses.options(d.spec, dict((p.name, p.default) for p in _champs(d.spec)), d.doc)
        G.veille.veiller()
        try:
            if isinstance(d.brut, (tuple, list)) and len(d.brut) == 2:
                mur, p, pres = _mur_donne(d)
                if not pres:
                    raise Erreur(u"Le point donné est à plus de 10 cm du mur : le prendre au pied de la face d'où l'on regarde la porte.")
                return G.poser_au_point(d.doc, v, mur, p)
            return G.poser_sur_courbe(d.doc, d.objet(("courbe",), OUTILS[d.outil]["entree"]), v)
        except G.Refus as ex:
            raise Erreur(u"Porte impossible : %s" % ex)


def _poser_fenetre_frasui(d):
    ME = _mod("gdl_menuiserie")
    pos = _mur_et_point(d)
    with d.avec():
        v = d.reponses.options(d.spec, dict(ME.M.DEFAUTS, allege=ME.ALLEGE), d.doc)
        ME.veiller()
        oid = ME.poser_et_percer(d.doc, v, pos)
        if ME.gdl_mur_hote.lire(d.doc.Objects.FindId(pos[3])) is None:
            print(u"Curiosity : la fenêtre est posée mais le mur n'a pas pu être percé (elle dépasse du mur ?).")
        return oid


def _poser_ouverture(d):
    """Porte ou fenêtre de la bibliothèque."""
    pos = _mur_et_point(d)
    allege = d.extras.get("allege")
    if allege is None:
        allege = 0.9 if _mod("gdl_mur").est_fenetre(d.spec["path"]) else 0.0
    with d.avec():
        v = d.reponses.options(d.spec, core.defaults_of(d.spec["tabs"], d.spec["general"]), d.doc)
        return _mod("gdl_mur").poser(d.spec, v, pos, float(allege), bool(d.extras.get("inverse")), d.extras.get("retrait"))


def _poser_vegetation(d):
    x = d.brut
    seul = _nombres(x) is not None or not isinstance(x, (tuple, list))
    ids = [d.objet(("point", "courbe", "surface", "maillage"), OUTILS[d.outil]["entree"], e) for e in ([x] if seul else x)]
    # désignés ici : la végétation ne repose pas la question (face d'un volume : face=n, pour un seul objet)
    face = d.extras.get("face") if len(ids) == 1 else None
    with d.avec(objets=ids):
        return d.spec["creer"](d.spec, [(rs.coerceguid(i), None if face is None else int(face)) for i in ids])


def _poser_cadre(d):
    CA = _mod("gdl_cadre")
    p = _nombres(d.brut)
    if p is None and _guid(d.brut) is not None and isinstance(_objet(d.brut).Geometry, rg.Point):
        p = _point(d.brut, d.outil)
    cid = d.objet(("courbe",), OUTILS[d.outil]["entree"]) if p is None else None
    with d.avec(points=[p, d.direction(p)] if p is not None else [],
                autres=[(CA, "designer_rectangle", lambda *a, **k: (cid, True))]):
        return CA.creer(d.spec)


def _poser_tapis(d):
    """Tapis (courbe fermée, surface ou face d'un volume : face=n) ou tapis superposés (courbe fermée), ou un point du sol. « direction » : sens de la longueur."""
    T, G = _mod("gdl_tapis"), _mod(OUTILS[d.outil]["module"])
    p = _nombres(d.brut)
    if p is None and _guid(d.brut) is not None and isinstance(_objet(d.brut).Geometry, rg.Point):
        p = _point(d.brut, d.outil)
    cid = d.objet(("courbe", "surface") if G is T else ("courbe",), OUTILS[d.outil]["entree"]) if p is None else None
    a = math.radians(float(90.0 if d.extras.get("direction") is None else d.extras["direction"]))
    plan = None if p is None else rg.Plane(p, rg.Vector3d(math.sin(a), -math.cos(a), 0), rg.Vector3d(math.cos(a), math.sin(a), 0))
    with d.avec(autres=[(_mod("gdl_cadre"), "designer_rectangle", lambda *x, **k: (cid, True)),
                        (T, "designer", lambda *x: ((cid, d.extras.get("face")) if cid else None, True)), (T, "_point_au_sol", lambda *x: plan)]):
        return G.creer(d.spec)


def _poser_cuisine(d):
    CU = _mod("gdl_cuisine")
    cid = d.objet(("courbe",), OUTILS[d.outil]["entree"])
    for p in _champs(d.spec):   # cette commande pose sans ouvrir la fenêtre : réglages passés par les défauts
        if p.name in d.reglages:
            p.default = d.reglages[p.name]
    with d.avec(autres=[(CU, "_courbe_choisie", lambda doc, invite=None: cid)]):
        oid = CU.creer(d.spec)
        if oid is None:
            return None
        return _cuisine_de(d.doc.Objects.FindId(oid))


def _cuisine_de(obj):
    """Toutes les pièces de la cuisine, plan de travail en tête."""
    CU = _mod("gdl_cuisine")
    ps = CU.ensemble(_doc(), obj)
    ps.sort(key=lambda o: (o.Attributes.GetUserString(CU.T_CLE) or "") != "plan")
    return [o.Id for o in ps]


def _poser_ifc(d):
    if sys.version_info[0] < 3:
        raise Erreur(u"L'import IFC demande Python 3 (Rhino 8 ou 9) : la bibliothèque qui lit l'IFC n'existe pas pour "
                     u"IronPython : commencer le script par « #! python 3 ».")
    f = u"%s" % d.brut
    if not os.path.isfile(f):
        raise Erreur(u"Fichier IFC introuvable : %s" % f)
    I = _mod("gdl_ifc")
    try:
        I.lecture.charger()
    except ImportError as ex:
        raise Erreur(u"IfcOpenShell n'est pas installé (%s). Lancer une fois la commande CuriosityIFC, qui propose de le "
                     u"télécharger (60 Mo) ; ce module ne télécharge rien sans accord." % ex)
    ign = d.extras.get("ignorer", I.lecture.IGNORER)
    with d.avec():
        b = I.importer(f, I.lecture.lire_classes(ign) if not isinstance(ign, (tuple, list)) else tuple(ign),
                       bool(d.extras.get("par_etage")), False)
        I.rapport(b)
        return b["objets"]


def _spec_mur_rideau(v):
    MR = _mod("gdl_mur_rideau")
    comp = MR.composants()
    if not comp["Cadre"] or not comp["Panneau"]:
        raise Erreur(_mod("gdl_lib").pieces_absentes() or u"Composants de mur-rideau absents de la bibliothèque.")
    return MR.options_spec(comp, None, _doc(), v if v in MR.PRESETS else None)


def _spec_escalier(v):
    return _mod("escalier").spec_variante(v)


def _spec_fenetre(v):
    return _mod("gdl_fenetre_courbe").spec()


def _spec_porte(v):
    return _mod("gdl_porte").spec(v)


def _spec_fenetre_frasui(v):
    ME = _mod("gdl_menuiserie")
    if ME.bibliotheque() is None:
        raise Erreur(ME.message_absente())
    return ME.spec()


def _spec_ifc(v):
    return {"id": "IFC", "general": [], "tabs": []}


DIRECTION = ("direction", u"nombre", u"Direction de l'objet, en degrés (0 : vers x)", None)
# nom -> module ; entree attendue ; variantes() -> [(clé, libellé)], la première par défaut ; spec(clé) ; poser ;
# extras : réglages de pose propres à l'entrée commune (nom, type, libellé, défaut)
OUTILS = {
    "garde-corps": dict(module="gdl_garde_corps", entree=u"une courbe", poser=_poser_courbe,
                        variantes=lambda: [(n, n) for n in ("Panneaux", "Lisses", "Barreaux", "Fonte")] + [("fer_" + m, u"Ferronnerie, " + n[:1].lower() + n[1:])
                                                                                                           for m, n in _mod("gdl_ferronnerie").E.NOMS],
                        extras=[("motif", u"liste", u"Ferronnerie « fer_libre » : courbes d'un module, à plat ou debout", None)]),
    "mur-rideau": dict(module="gdl_mur_rideau", entree=u"une surface (ou (polysurface, numéro de face))",
                       poser=_poser_mur_rideau, spec=_spec_mur_rideau,
                       variantes=lambda: [(n, n) for n in ("Mur-rideau", "Boiseries")]),
    "moulure": dict(module="gdl_moulure", entree=u"une courbe", poser=_poser_moulure,
                    variantes=lambda: _mod("gdl_moulure").formes(),
                    extras=[("element", u"texte", u"Forme « element » : bloc répété, « bloc:<nom> »", None),
                            ("profil", u"courbe", u"Forme « dessine » : courbe fermée du profil", None),
                            ("accroche", u"point", u"Forme « dessine » : point du profil posé sur la courbe", None)]),
    "banquette": dict(module="gdl_banquette", entree=u"une courbe horizontale (le fond, côté mur)", poser=_poser_banquette,
                      variantes=lambda: [(n, n) for n in _mod("gdl_banquette").MODELES]),
    "coussin": dict(module="gdl_coussin", entree=u"une courbe fermée plane ou une surface plane, ou une liste", poser=_poser_coussin,
                    variantes=lambda: [(n, n) for n in _mod("gdl_coussin").ORDRE_PRESETS],
                    extras=[("supports", u"liste", u"Objets du dessin qui reçoivent les coussins ; « sol » : z = 0 ; « sans » : ils restent "
                             u"où ils sont dessinés", "sol")]),
    "escalier": dict(module="escalier", entree=u"un point ; variante « courbe » : une courbe ouverte, du bas vers le haut ; "
                                                u"variante « tremie » : un rectangle",
                     poser=_poser_escalier, spec=_spec_escalier, variantes=lambda: _mod("escalier_plan").FORMES,
                     extras=[DIRECTION]),
    "fenetre": dict(module="gdl_fenetre_courbe", entree=u"une courbe fermée posée sur un mur, ou (mur en volume fermé, point sur sa face "
                                                        u"extérieure) pour une forme prête",
                    poser=_poser_fenetre, spec=_spec_fenetre, variantes=lambda: [("", "")]),
    "porte": dict(module="gdl_porte", entree=u"une courbe fermée posée sur un mur, son bas au pied du mur, ou (mur en volume fermé, point sur la face d'où "
                                             u"l'on regarde la porte)", poser=_poser_porte, spec=_spec_porte, variantes=lambda: _mod("porte_plan").TYPES),
    # moteur des fenêtres posées avant la 0.5.3 : elles restent lisibles et modifiables
    "fenetre-frasui": dict(module="gdl_menuiserie", entree=u"(mur en volume fermé, point sur sa face extérieure)",
                           poser=_poser_fenetre_frasui, spec=_spec_fenetre_frasui, variantes=lambda: [("", "")]),
    "vegetation": dict(module="gdl_vegetation", entree=u"un point, une courbe, une surface, un volume (avec face=n), ou une liste",
                       poser=_poser_vegetation,
                       extras=[("face", u"nombre", u"Sur un volume ou une polysurface : numéro de la seule face à planter "
                                u"(0 = la première) ; sans lui, tout l'objet vu de dessus", None)],
                       variantes=lambda: [("chene", _mod("gdl_vegetation").V.ESPECES["chene"]["nom"])] +
                       [e for e in _mod("gdl_vegetation").especes() if e[0] != "chene"]),
    "cadre": dict(module="gdl_cadre", entree=u"un rectangle (courbe) ou un point au mur", poser=_poser_cadre,
                  variantes=lambda: [(n, n) for n in _mod("gdl_cadre").ORDRE_PRESETS],
                  extras=[("direction", u"nombre", u"Posé en un point : direction du regard du cadre vers la pièce, en "
                           u"degrés (défaut : -90, vers le sud)", None)]),
    "tapis": dict(module="gdl_tapis", entree=u"une courbe fermée à plat, une surface, ou un point du sol (le centre)", poser=_poser_tapis,
                  variantes=lambda: [(c, _mod("gdl_tapis").nom(c)) for c in _mod("gdl_tapis").CHOIX],
                  extras=[("direction", u"nombre", u"Posé en un point : sens de la longueur, en degrés", 90),
                          ("face", u"nombre", u"Posé sur un volume ou une polysurface : numéro de la face à couvrir (0 = la première)", None)]),
    "tapis-superposes": dict(module="gdl_tapis_ensemble", entree=u"une courbe fermée à plat (l'emprise), ou un point du sol (le centre)", poser=_poser_tapis,
                             variantes=lambda: [(c, _mod("gdl_tapis_ensemble").MODELES_ENSEMBLE[c][0]) for c in _mod("gdl_tapis_ensemble").ORDRE],
                             extras=[("direction", u"nombre", u"Posés en un point : sens de la longueur, en degrés", 90)]),
    "disposition": dict(module="gdl_dispositions", entree=u"un point", poser=_poser_point, extras=[DIRECTION],
                        variantes=lambda: [(t, _mod("gdl_dispositions").TYPES[t]["famille"]) for t in _mod("gdl_dispositions").ORDRE]),
    "emprise": dict(module="gdl_disposer", entree=u"une courbe fermée, une surface plane ou un volume (avec face=n) ; "
                                                 u"variante « luminaires_ligne » : une courbe, ouverte ou fermée ; « appliques » : un mur",
                    poser=_poser_courbe,
                    extras=[("face", u"nombre", u"Emprise sur un volume ou une polysurface : numéro de la face à remplir "
                             u"(0 = la première)", None)],
                    variantes=lambda: _mod("gdl_disposer").VARIANTES),
    "parterre": dict(module="gdl_parterre", entree=u"(salle, ligne de scène) : un contour fermé ou un sol de niveau, et une courbe ouverte",
                     poser=_poser_parterre, variantes=lambda: [("", "")],
                     extras=[("poteaux", u"liste", u"Contours fermés ou volumes à éviter", None),
                             ("face", u"nombre", u"Salle prise sur un volume ou une polysurface : numéro de la face", None)]),
    "rideau": dict(module="gdl_rideau_tissu", entree=u"une surface verticale, plane ou courbe, découpée ou non", poser=_poser_rideau,
                   variantes=lambda: [("", "")],
                   extras=[("sol", u"objet ou longueur", u"Objet du dessin, ou hauteur du sol ; sans lui, le bas de la surface", None),
                           ("face", u"nombre", u"Surface prise sur un volume ou une polysurface : numéro de la face", None),
                           ("embrasses", u"liste", u"Rectangles horizontaux autour des vantaux, ou couples (rectangle, point fixe au mur)", None)]),
    "cuisine": dict(module="gdl_cuisine", entree=u"une ligne ou polyligne horizontale (le pied du mur) ; Îlot : toute courbe horizontale, "
                    u"fermée (bord du plan de travail) ou ouverte (axe)", poser=_poser_cuisine,
                    spec=lambda v: _mod("gdl_cuisine").spec(None if v == u"Complète" else v),
                    variantes=lambda: [(u"Complète", u"Complète"), (u"Sans hauts", u"Sans hauts"), (u"Îlot", u"Îlot")]),
    "ceramique": dict(module="gdl_terre", entree=u"un point (le centre du pied)", poser=_poser_point, extras=[DIRECTION],
                      variantes=lambda: list(_mod("gdl_terre").E.MODELES)),
    "profil": dict(module="gdl_tour", entree=u"un point (le pied de l'axe) ; variante « courbe » : une courbe ouverte, le demi-profil", poser=_poser_tour,
                 variantes=lambda: _mod("gdl_tour").variantes(),
                 extras=[DIRECTION, ("axe", u"point", u"Variante « courbe » : un point de l'axe, ou du mur pour une moulure", None)]),
    "pieds": dict(module="gdl_pieds", entree=u"une courbe fermée horizontale (dessous du meuble)", poser=_poser_courbe,
                  variantes=lambda: [(m, _mod("gdl_pieds").CATALOGUE[m]["nom"]) for m in _mod("gdl_pieds").MODELES]),
    "corniche": dict(module="gdl_corniches", entree=u"une courbe", poser=_poser_courbe,
                     variantes=lambda: [(m, _mod("gdl_corniches").CATALOGUE[m]["nom"]) for m in _mod("gdl_corniches").PROFILS]),
    "mobilier": dict(module="gdl_mobilier_pieces", entree=u"un point", poser=_poser_point, extras=[DIRECTION],
                     spec=lambda v: _spec_mobilier(v), variantes=lambda: _pieces_mobilier()),
    "ifc": dict(module="gdl_ifc", entree=u"le chemin d'un fichier .ifc (Rhino 8 et 9)", poser=_poser_ifc, spec=_spec_ifc,
                variantes=lambda: [("", "")],
                extras=[("ignorer", u"liste", u"Classes IFC laissées de côté", ["IfcSpace", "IfcOpeningElement"]),
                        ("par_etage", u"oui/non", u"Un calque par étage", False)]),
}
ORDRE = ("garde-corps", "mur-rideau", "moulure", "banquette", "coussin", "escalier", "fenetre", "porte", "vegetation", "cadre", "tapis", "tapis-superposes", "disposition",
         "emprise", "parterre", "rideau", "cuisine", "pieds", "profil", "ceramique", "corniche", "mobilier", "ifc")
MUR = u"(mur en volume fermé, point sur la face côté ouverture)"
EXTRAS_OUVERTURE = [("allege", u"longueur", u"Hauteur d'allège depuis le pied du mur (fenêtre : 0,90 ; porte : 0)", None),
                    ("inverse", u"oui/non", u"Symétrie gauche / droite", False),
                    ("retrait", u"longueur", u"Retrait du cadre depuis la face", None)]
EXTRAS_BORNES = {"allege": (0.0, 50.0, 0.9), "retrait": (0.0, 1.0, None), "hauteur_plafond": (1.0, 50.0, 2.5)}   # comme l'outil fenetre
EXTRAS_POINT = [DIRECTION, ("hauteur_plafond", u"longueur", u"Luminaire suspendu : hauteur sous plafond", 2.5)]


AVEC_PIECES = ("cuisine", "garde-corps", "mur-rideau")   # assemblent des pièces d'Archicad (gdl_lib.pieces_absentes)


def _pieces_mobilier():
    """[(clé, nom)] du mobilier de Curiosity, par ordre alphabétique des noms."""
    MP = _mod("gdl_mobilier_pieces")
    autres = [(c + "|" + f, n) for c, f, _u, n in _mod("gdl_luminaires").AUTRES]       # un luminaire à un autre usage
    return sorted([(c, p["nom"]) for d in (_mod("gdl_mobilier").PIECES, MP.PIECES) for c, p in d.items()] + autres, key=lambda x: _norm(x[1]))


def _spec_mobilier(cle):
    L = _mod("gdl_luminaires")
    return L.spec(L.PREFIX + cle) or _mod("gdl_mobilier").spec(cle) or _mod("gdl_mobilier_pieces").spec(cle)


def _biblio():
    """[(nom, catégorie, spec léger)] des objets d'Archicad ; aucun dans la version légère (gdl_lib.ARCHICAD_VISIBLE)."""
    L = _mod("gdl_lib")
    out = []
    if not L.ARCHICAD_VISIBLE:
        return out
    for cat, fams in L.familles().items():
        for _fam, vs in fams.items():
            for _var, choix, dossier, niveau, _prov in vs:
                fige = choix.startswith(L.MAILLAGE)
                nom = os.path.basename(dossier) if fige else choix
                out.append({"nom": unicodedata.normalize("NFC", u"%s" % nom), "categorie": cat, "niveau": niveau, "choix": choix,
                            "entree": MUR if not fige and L.is_porte_fenetre(dossier) else u"un point", "fige": fige})
    out.sort(key=lambda o: (o["categorie"], o["nom"]))
    return out


def _variante(nom, texte):
    vs = OUTILS[nom]["variantes"]()
    if not texte:
        return vs[0][0]
    for c, lab in vs:
        if _norm(texte) in (_norm(c), _norm(lab)):
            return c
    raise Erreur(u"Variante inconnue « %s » pour « %s ».%s Variantes : %s."
                 % (texte, nom, _suggestion(texte, [c for c, _l in vs]), u", ".join(u"%s" % c for c, _l in vs)))


def _trouver(outil):
    """« outil », « outil:variante » ou nom d'un objet de bibliothèque -> (nom, variante, spec, poser, extras)."""
    t = u"%s" % outil
    nom, _s, var = t.partition(":")
    for n in ORDRE:
        if _norm(nom) == _norm(n):
            o = OUTILS[n]
            v = _variante(n, var)
            s = o["spec"](v) if "spec" in o else _mod(o["module"]).spec(v)
            return n, v, s, o["poser"], o.get("extras") or []
    L = _mod("gdl_lib")
    biblio = _biblio()
    q = _norm(t)
    for o in biblio:
        if q in (_norm(o["nom"]), _norm(L._clean(o["nom"]))):
            if o["fige"]:
                return o["nom"], "", {"id": o["choix"], "maillage": o["choix"][len(L.MAILLAGE):], "root_dev": L.root_dev(),
                                      "general": [], "tabs": []}, _poser_point, [DIRECTION]
            s = L.spec_for(o["choix"])
            return (o["nom"], "", s, _poser_ouverture, EXTRAS_OUVERTURE) if s.get("mur") else (o["nom"], "", s, _poser_point, EXTRAS_POINT)
    raise Erreur(u"Outil inconnu « %s ».%s Voir outils()." % (t, _suggestion(t, list(ORDRE) + [o["nom"] for o in biblio])))


# ----------------------------------------------------------------------------
# Les cinq fonctions
# ----------------------------------------------------------------------------
def outils(recherche="", bibliotheque=True):
    """[{"nom", "entree", "categorie", "variantes"}] : les outils, puis les objets de la bibliothèque.
    recherche : ne garde que les noms, catégories et variantes qui contiennent ce texte."""
    out = []
    for n in ORDRE:
        try:
            vs = [{"nom": "%s:%s" % (n, c), "libelle": lab} for c, lab in OUTILS[n]["variantes"]() if c]
        except Exception as ex:   # module absent ou cassé : l'outil est signalé, les autres restent
            vs = [{"nom": n, "libelle": u"indisponible : %s" % ex}]
        out.append({"nom": n, "categorie": u"Outils", "entree": OUTILS[n]["entree"], "variantes": vs})
    if bibliotheque:
        out += [{"nom": o["nom"], "categorie": o["categorie"], "entree": o["entree"], "variantes": []} for o in _biblio()]
    q = _norm(recherche)
    if q:
        out = [o for o in out if q in _norm(o["nom"]) or q in _norm(o["categorie"])
               or any(q in _norm(v["nom"]) or q in _norm(v["libelle"]) for v in o["variantes"])]
    return out


def reglages(outil):
    """[{"nom", "libelle", "type", "unite", "defaut", "min", "max", "choix", "avance"}] d'un outil ou d'un objet.
    unite : « mètres » pour toute longueur, quelle que soit l'unité du document."""
    _doc()
    _n, _v, s, _p, extras = _trouver(outil)
    return [_fiche(p) for p in _champs(s)] + [
        dict({"nom": n, "libelle": lab, "type": t, "defaut": d, "avance": False, "a_la_pose": True},
             **({"unite": u"mètres"} if t == u"longueur" else {"unite": u"degrés"} if n == "direction" else {}))
        for n, t, lab, d in extras]


def poser(outil, entree, **reglages_):
    """Pose l'outil sur son entrée, sans fenêtre. Rend les Identifiants des objets posés."""
    doc = _doc()
    nom, var, s, f, extras = _trouver(outil)
    absentes = _mod("gdl_lib").pieces_absentes() if nom in AVEC_PIECES and not (var or u"").startswith("fer_") else None
    if absentes:
        raise Erreur(absentes)
    noms = [e[0] for e in extras]
    propres = set(p.name for p in _champs(s))
    ex = dict((n, v) for n, v in reglages_.items() if n in noms and n not in propres)
    vals = _verifier(s, dict((n, v) for n, v in reglages_.items() if n not in ex), doc, outil)
    for n, t, lab, _d in extras:
        if t == u"longueur" and ex.get(n) is not None:
            ex[n] = _longueur(n, lab, ex[n], *EXTRAS_BORNES[n])
    d = _Demande(nom, var, s, entree, vals, ex, doc)
    try:
        r = f(d)
        ids = _liste(r)
        if not ids:
            dit = d.reponses.messages() if d.reponses is not None else []
            raise Erreur(u"« %s » n'a rien posé. %s" % (outil, u" ".join(dit[-4:]) or u"L'outil n'a donné aucune raison."))
    except Exception:
        d.entree.retirer()
        raise
    return _rendre(ids, d.reponses, d.entree.ajoutes)


def _liste(r):
    if r is None:
        return []
    r = list(r) if isinstance(r, (list, tuple)) else [r]
    return [i for i in r if i is not None and str(i) != VIDE]


def _rendre(ids, reponses, entree=()):
    out = Identifiants(ids)
    out.entree, out.messages = list(entree), reponses.messages() if reponses is not None else []
    for m in reponses.remarques if reponses is not None else ():
        print(u"Curiosity : " + m)
    return out


def _outil_de(obj):
    """(nom de l'outil, variante, spec, réglages rangés) d'un objet posé."""
    a = obj.Attributes
    MR = _mod("gdl_mur_rideau")
    if a.GetUserString(MR.MR_ID):
        opt = json.loads(a.GetUserString(MR.MR_PARAMS) or "{}")
        v = opt.get("preset") or "Mur-rideau"
        return "mur-rideau", v, _spec_mur_rideau(v), opt
    ident = a.GetUserString(core.USER_ID)
    if not ident:
        raise Erreur(u"L'objet %s n'est pas un objet Curiosity." % obj.Id)
    vals = json.loads(a.GetUserString(core.USER_PARAMS) or "{}")
    if ident == _mod("gdl_cuisine").PIECE_ID:
        CU = _mod("gdl_cuisine")
        ilot = CU.ILOT if vals.get("contour") else None
        return "cuisine", ilot or "", CU.spec(ilot), vals
    if ident.startswith("MAILLAGE:"):
        return a.GetUserString("Curiosity Nom") or ident, "", {"id": ident, "maillage": "", "general": [], "tabs": []}, {}
    if ident.startswith("LIB:"):
        s = _mod("gdl_lib").spec_for(ident[4:])
        if s is None:
            raise Erreur(u"L'objet « %s » n'est plus dans la bibliothèque." % ident[4:])
        return ident[4:], "", s, vals
    if ident.startswith(("MOBILIER:", "MOBILIER2:")):
        v = ident.partition(":")[2]
        return "mobilier", v, _spec_mobilier(v), vals
    if ident == "GDL_Escalier":
        v = vals.get("forme") or "droit"
        return "escalier", v, _spec_escalier(v), vals
    if ident == "GDL_Fauteuil2":
        return "fauteuil", "", _mod("fauteuil_2").SPEC, vals
    if ident == _mod("gdl_menuiserie").ID:
        return "fenetre-frasui", "", _mod("gdl_menuiserie").spec(), _mod("gdl_menuiserie").reglages_poses(_doc(), obj)
    if ident == _mod("gdl_fenetre_courbe").ID:
        return "fenetre", "", _mod("gdl_fenetre_courbe").spec(), _mod("gdl_fenetre_courbe").reglages_poses(_doc(), obj)
    if ident == _mod("gdl_porte").ID:
        v = _mod("gdl_porte").reglages_poses(_doc(), obj)
        return "porte", v["type"], _mod("gdl_porte").spec(v["type"]), v
    if ident.startswith("DISPOSITION-"):
        v = ident[len("DISPOSITION-"):]
        return "disposition", v, _mod("gdl_dispositions").spec(v), vals
    for n in ("garde-corps", "moulure", "banquette", "coussin", "vegetation", "cadre", "tapis", "tapis-superposes", "emprise", "parterre", "rideau", "pieds", "profil", "ceramique", "corniche"):
        if ident == _mod(OUTILS[n]["module"]).ID:
            v = {"vegetation": vals.get("espece") or "chene", "moulure": vals.get("forme"), "tapis": vals.get("modele"), "profil": vals.get("modele"), "ceramique": vals.get("modele")}.get(n)
            m = _mod(OUTILS[n]["module"])
            return n, v or "", m.spec(None, vals) if n == "emprise" else m.spec(v), vals
    raise Erreur(u"Objet Curiosity d'un type inconnu de cette version : « %s »." % ident)


SUPPORTS = ("Curiosity Courbe", "Curiosity courbe", "Curiosity Support", "Curiosity Emprise", u"Curiosity Scène", u"Curiosity Ligne de foulée",
            "Curiosity Mur-rideau Surface")


def lire(objet):
    """{"outil", "variante", "id", "reglages", "support"} d'un objet posé. Les réglages se redonnent tels quels à
    poser() ou modifier(). support : objets d'entrée auxquels il est lié (identifiants, en texte)."""
    doc = _doc()
    obj = _objet(objet)
    nom, var, s, vals = _outil_de(obj)
    noms = [p.name for p in _champs(s)]
    base = core.defaults_of(s["tabs"], s["general"])
    base.update(s["reprise"](vals) if s.get("reprise") else vals)
    sup = []
    for c in SUPPORTS:
        t = obj.Attributes.GetUserString(c)
        if t:
            sup += [i for i in (x.split("|")[0] for x in t.split(",") if x) if i not in sup]
    return {"outil": nom, "variante": var, "id": str(obj.Id), "support": sup,
            "reglages": dict((n, base.get(n)) for n in noms)}


def modifier(objet, **reglages_):
    """Refait l'objet à la même place avec ces réglages ; les autres sont gardés. Rend les Identifiants à jour :
    selon l'outil, l'objet garde son identifiant ou en change. Sans réglage : relit la courbe ou la surface
    d'origine (escalier sur courbe, banquette, végétation, cadre, emprise, mur-rideau)."""
    doc = _doc()
    obj = _objet(objet)
    nom, _var, s, avant = _outil_de(obj)
    if "maillage" in s:
        raise Erreur(u"« %s » est un modèle figé : il n'a pas de réglages." % nom)
    a_la_pose = [e[0] for e in (OUTILS[nom].get("extras") or [] if nom in OUTILS else EXTRAS_POINT + EXTRAS_OUVERTURE)]
    propres = set(p.name for p in _champs(s))
    for n in reglages_:
        if n in a_la_pose and n not in propres:
            raise Erreur(u"« %s » se donne à la pose : déplacer ou tourner l'objet dans Rhino, ou le reposer." % n)
    rep = _Reponses(_verifier(s, reglages_, doc, nom))
    oid = obj.Id
    if nom == "mur-rideau":
        MR = _mod("gdl_mur_rideau")
        if MR.separer(doc, obj.Attributes.GetUserString(MR.MR_ID)):      # copie faite dans Rhino : un mur à part
            obj = doc.Objects.FindId(oid)
        src = MR.face_source(doc, obj.Attributes.GetUserString(MR.MR_SOURCE) or "")
        if src[1] is None:
            raise Erreur(u"La surface d'origine de ce mur-rideau n'existe plus : le reposer sur une surface.")
        rep.selection, rep.liste = [oid], lambda items: items[0]
        # toutes les pièces du mur sont refaites : commande() lit ses réglages sur la pièce « sélectionnée »
        with rep:
            r = MR.commande()
    elif nom == "cuisine":
        CU = _mod("gdl_cuisine")
        pieces = _cuisine_de(obj)
        rep.liste = lambda items: items[-1]   # « Réglages de toute la cuisine… »
        with rep:
            nid = CU.changer(pieces[0])
            r = _cuisine_de(doc.Objects.FindId(nid)) if nid else []
    elif nom == "fenetre":
        G = _mod("gdl_fenetre_courbe")
        with rep:
            try:
                avant = G.reglages_poses(doc, obj)
                G.appliquer(doc, oid, avant, rep.options(s, avant, doc), avant["allege"])
            except G.Refus as ex:
                raise Erreur(u"Fenêtre impossible : %s" % ex)
        r = oid
    elif nom == "porte":
        G = _mod("gdl_porte")
        with rep:
            try:
                avant = G.reglages_poses(doc, obj)
                G.appliquer(doc, oid, avant, rep.options(s, avant, doc))
            except G.Refus as ex:
                raise Erreur(u"Porte impossible : %s" % ex)
        r = oid
    elif nom == "fenetre-frasui":
        ME = _mod("gdl_menuiserie")
        rep.autres = [(ME, "demander", lambda v: rep.options(s, v, doc))]
        with rep:
            ME.modifier(oid)
        r = oid
    elif nom in ("tapis", "tapis-superposes"):
        G = _mod(OUTILS[nom]["module"])
        with rep:
            r = G.modifier(oid)
    elif nom in ("vegetation", "banquette", "cadre", "coussin", "moulure", "corniche", "pieds", "profil"):
        with rep:
            r = _mod(OUTILS[nom]["module"]).modifier(oid)
    else:
        with rep:
            if nom == "escalier" and obj.Attributes.GetUserString(core.LIEN):
                _mod("escalier").recalculer(doc, [obj.Attributes.GetUserString(core.LIEN)])
            r = core.edit_object(s, oid)
        if s.get("mur"):
            rep.remarques.append(u"Le trou du mur n'est pas recalculé pour une porte ou fenêtre de la bibliothèque : si sa "
                                 u"taille a changé, reposer l'objet, ou utiliser l'outil « fenetre ».")
    ids = _liste(r)
    if not ids:
        raise Erreur(u"« %s » n'a pas été modifié. %s" % (nom, u" ".join(rep.messages()[-4:])))
    return _rendre(ids, rep)


def mettre_a_jour(objet=None):
    """Refait, avec leurs réglages, les objets faits de blocs du dessin dont un bloc a été retouché depuis
    leur pose (banquette, garde-corps, moulure, mur-rideau). objet : un objet posé, ou rien pour tout le document. Rend un dictionnaire :
    "refaits" (identifiants), "a_jour", "disparus", "refus" (nombres), "phrase" (ce qui a été fait, en clair).
    Rien n'est touché si un bloc source n'existe plus dans le fichier."""
    return _mod("gdl_bloc_source").mettre_a_jour(_doc(), None if objet is None else [_objet(objet).Id], bavard=False)


def aide(outil=None):
    """Écrit la liste des outils, ou les réglages d'un outil, en clair."""
    if outil is None:
        for o in outils(bibliotheque=False):
            print(u"%-12s entrée : %s" % (o["nom"], o["entree"]))
            if o["variantes"]:
                print(u"             variantes : %s" % u", ".join(v["nom"].split(":", 1)[-1] for v in o["variantes"]))
        print(u"Mobilier : outils(\"chaise\"), puis poser(\"mobilier:<clé>\", point).")
        return
    for r in reglages(outil):
        t = u"%s%s : %s, %s%s, défaut %s" % (r["nom"], u" (avancé)" if r["avance"] else u"", r["libelle"], r["type"],
                                             u" en " + r["unite"] if r.get("unite") in (u"mètres", u"degrés") else
                                             u", " + r["unite"] if r.get("unite") else u"", r["defaut"])
        if "min" in r or "max" in r:
            t += u", de %s à %s" % (r.get("min"), r.get("max"))
        if r.get("choix"):
            t += u" ; valeurs : %s" % u", ".join(u"%s (%s)" % c for c in r["choix"][:15])
        print(t)
