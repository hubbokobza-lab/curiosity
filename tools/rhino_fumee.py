# -*- coding: utf-8 -*-
"""Essai de tous les outils de Curiosity dans le Rhino ouvert (8 ou 9), par rhino/curiosity.py :
    _-RunPythonScript "<dossier Curiosity>/tools/rhino_fumee.py"
Pour chaque outil : crée l'entrée à 1 km de l'origine, pose avec les réglages par défaut, change un réglage, relit,
contrôle la géométrie, puis efface ce qu'il a créé (par identifiant). Aucune fenêtre, aucune question ; une erreur
n'arrête pas les autres essais. Partir d'un document vide.

Rapport en texte : dossier temporaire, fumee-curiosity-rhino<version>-<moteur>.txt (chemin écrit à la fin).
Moteur : sans en-tête « python 3 », Rhino lance ce fichier avec IronPython. Pour Python 3 (Rhino 8 et 9) :
tools/rhino_fumee_py3.py.
Variables d'environnement facultatives : CURIOSITY_FUMEE (noms d'essais séparés par des virgules),
CURIOSITY_FUMEE_RAPPORT (fichier du rapport), CURIOSITY_FRASUI (bibliothèque de fenêtres convertie),
CURIOSITY_IFC (dossier d'IfcOpenShell).
"""
from __future__ import division, print_function
import io, os, sys, tempfile, time, traceback
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "rhino"))
if os.environ.get("CURIOSITY_IFC"):
    sys.path.append(os.environ["CURIOSITY_IFC"])
import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
MOTEUR = "ironpython" if sys.platform == "cli" else "python3"
VERSION = u"%s" % Rhino.RhinoApp.Version
RAPPORT = os.environ.get("CURIOSITY_FUMEE_RAPPORT") or os.path.join(
    tempfile.gettempdir(), "fumee-curiosity-rhino%s-%s.txt" % (VERSION.split(".")[0], MOTEUR))
LOIN = 1000.0   # m


class Saute(Exception):
    pass


# --- suivi de ce que l'essai crée ---------------------------------------------------------------
TABLES = ("Layers", "Materials", "Groups", "InstanceDefinitions")


def _ids(doc, table):
    t = getattr(doc, table)
    efface = t.IsDeleted if table == "Groups" else None   # RhinoCommon 7 : un groupe n'a pas d'IsDeleted
    return dict((str(x.Id), x.Index) for x in t if x is not None and not (efface(x.Index) if efface else x.IsDeleted))


class Suivi(object):
    """Note l'identifiant de chaque objet ajouté pendant un essai, et les calques, matériaux, groupes et blocs
    apparus pendant cet essai (Rhino est occupé par le script : personne d'autre ne crée rien)."""
    def __init__(self, doc):
        self.doc, self.objets = doc, []
        self.avant = dict((t, set(_ids(doc, t))) for t in TABLES)
        self.f = self._ajout
        Rhino.RhinoDoc.AddRhinoObject += self.f

    def _ajout(self, sender, e):
        self.objets.append(e.ObjectId)

    def nettoyer(self):
        Rhino.RhinoDoc.AddRhinoObject -= self.f
        doc, restes = self.doc, []
        for g in reversed(self.objets):
            o = doc.Objects.FindId(g)
            if o is not None and not o.IsDeleted and not o.Attributes.IsInstanceDefinitionObject:   # le contenu suit son bloc
                doc.Objects.Delete(g, True)
        nouveaux = dict((t, dict((i, n) for i, n in _ids(doc, t).items() if i not in self.avant[t])) for t in TABLES)
        for n in sorted(nouveaux["InstanceDefinitions"].values(), reverse=True):   # le bloc le plus récent contient les autres
            doc.InstanceDefinitions.Delete(n, True, True)
        for n in nouveaux["Groups"].values():
            doc.Groups.Delete(n)
        for n in sorted(nouveaux["Materials"].values(), reverse=True):
            doc.Materials.DeleteAt(n)
        for n in sorted(nouveaux["Layers"].values(), reverse=True):   # sous-calques d'abord
            doc.Layers.Delete(n, True)
        for t in TABLES:
            r = [i for i in _ids(doc, t) if i in nouveaux[t]]
            if r:
                restes.append(u"%d %s" % (len(r), t))
        encore = vivants(doc)
        r = [g for g in self.objets if str(g) in encore]
        if r:
            restes.append(u"%d objets" % len(r))
        return restes


def vivants(doc):
    r = rdo.ObjectEnumeratorSettings()
    r.HiddenObjects = r.LockedObjects = True
    return set(str(o.Id) for o in doc.Objects.GetObjectList(r))


# --- contrôle de la géométrie --------------------------------------------------------------------
def compter(geo, n, defs):
    if isinstance(geo, rg.InstanceReferenceGeometry):
        d = sc.doc.InstanceDefinitions.FindId(geo.ParentIdefId)
        if d is None or d.IsDeleted:
            n["invalides"] += 1
            return
        if str(d.Id) not in defs:   # contenu compté une fois par bloc
            defs.add(str(d.Id))
            for o in d.GetObjects():
                compter(o.Geometry, n, defs)
        return
    n["pieces"] += 1
    if not geo.IsValid:
        n["invalides"] += 1
    if isinstance(geo, rg.Extrusion):
        geo = geo.ToBrep()
    if isinstance(geo, rg.Brep):
        n["solides" if geo.IsSolid else "ouverts"] += 1
    elif isinstance(geo, rg.Mesh):
        n["maillages"] += 1


def controler(doc, ids, solides):
    n, defs = dict((k, 0) for k in ("pieces", "invalides", "solides", "ouverts", "maillages")), set()
    boite = rg.BoundingBox.Empty
    for i in ids:
        o = doc.Objects.FindId(i)
        if o is None or o.IsDeleted:
            raise Exception(u"identifiant rendu mais objet absent : %s" % i)
        compter(o.Geometry, n, defs)
        boite.Union(o.Geometry.GetBoundingBox(True))
    if not n["pieces"]:
        raise Exception(u"rien dans l'objet posé")
    if n["invalides"]:
        raise Exception(u"%d pièces invalides sur %d" % (n["invalides"], n["pieces"]))
    if solides and (n["ouverts"] or not n["solides"]):
        raise Exception(u"%d solides ouverts, %d fermés (tous fermés attendus)" % (n["ouverts"], n["solides"]))
    k = metre(doc)
    d = boite.Diagonal
    return u"%d objets, %d pièces (%d solides fermés, %d ouverts, %d maillages), %.2f x %.2f x %.2f m" % (
        len(ids), n["pieces"], n["solides"], n["ouverts"], n["maillages"], d.X / k, d.Y / k, d.Z / k)


# --- entrées ---------------------------------------------------------------------------------------
def metre(doc):
    return Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)


class Lieu(object):
    """Fabrique les entrées d'un essai autour d'un point éloigné ; coordonnées en mètres."""
    def __init__(self, doc, rang):
        self.doc, self.k = doc, metre(doc)
        self.x, self.y = LOIN + 40.0 * rang, LOIN

    def p(self, x=0.0, y=0.0, z=0.0):
        return rg.Point3d((self.x + x) * self.k, (self.y + y) * self.k, z * self.k)

    def ligne(self, *pts):
        return self.doc.Objects.AddCurve(rg.PolylineCurve([self.p(*q) for q in pts]))

    def rect(self, a, b):
        return self.ligne((0, 0), (a, 0), (a, b), (0, b), (0, 0))

    def debout(self, a, h):
        """Rectangle vertical, face au sud."""
        return self.ligne((0, 0, 1), (a, 0, 1), (a, 0, 1 + h), (0, 0, 1 + h), (0, 0, 1))

    def surface(self, a, h):
        return self.doc.Objects.AddSurface(rg.NurbsSurface.CreateFromCorners(self.p(0, 0), self.p(a, 0), self.p(a, 0, h), self.p(0, 0, h)))

    def mur(self, a, e, h):
        return self.doc.Objects.AddBrep(rg.Box(rg.BoundingBox(self.p(0, 0), self.p(a, e, h))).ToBrep())


def ifc(l):
    if sys.version_info[0] < 3:
        raise Saute(u"demande Python 3 (Rhino 8 ou 9)")
    import ifc_lecture
    try:
        ifc_lecture.charger()
    except ImportError as ex:
        raise Saute(u"IfcOpenShell n'est pas installé dans ce Rhino (%s)" % ex)
    sys.path.append(os.path.join(RACINE, "tools"))
    import test_ifc
    f = os.path.join(tempfile.mkdtemp(), "essai.ifc")
    test_ifc.petit(int(l.x * 1000)).write(f)
    return f


# (outil, entrée, {extras de pose}, {réglage changé}, solides fermés attendus)
L4 = lambda l: l.ligne((0, 0), (4, 0), (4, 3))
POINT = lambda l: l.p()
ESSAIS = [
    ("garde-corps:Panneaux", L4, {}, {"hauteur": 1.1}, False),
    ("garde-corps:Barreaux", L4, {}, {"espacement": 0.15}, False),
    ("mur-rideau", lambda l: l.surface(5, 3), {}, {"decalage_u": 0.5}, False),
    ("mur-rideau:Boiseries", lambda l: l.surface(4, 2.5), {}, {"marge": 0.1}, False),
    ("moulure", L4, {}, {"echelle": 1.5}, True),
    ("banquette", L4, {}, {"largeur_motif": 0.2}, False),
    ("escalier:droit", POINT, {"direction": 90}, {"largeur": 1.0}, False),
    ("escalier:courbe", lambda l: l.ligne((0, 0), (3, 0), (3, 3)), {}, {"largeur": 1.0}, False),
    ("escalier:tremie", lambda l: l.rect(2.6, 2.0), {}, {"type_tremie": "demi_palier"}, True),
    ("fenetre", lambda l: (l.mur(4, 0.3, 2.8), l.p(2, 0, 1.5)), {}, {"l": 1.0}, False),
    ("porte:battante", lambda l: (l.mur(4, 0.2, 2.8), l.p(2, 0, 0)), {}, {"vantail": 0.93}, False),
    ("porte:galandage", lambda l: (l.mur(4, 0.12, 2.8), l.p(2, 0, 0)), {}, {"course": 50.0}, False),
    ("vegetation:chene", POINT, {}, {"hauteur": 8.0}, False),
    ("vegetation:chene", lambda l: l.ligne((0, 0), (20, 0)), {}, {"entraxe": 7.0}, False),
    ("cadre", lambda l: l.debout(0.6, 0.8), {}, {"pp_largeur": 0.08}, False),
    ("cadre", lambda l: l.p(0, 0, 1.5), {"direction": 180}, {"baguette_largeur": 0.05}, False),
    ("disposition:table_rect", POINT, {}, {"longueur": 2.4}, False),
    ("disposition:canape", POINT, {}, {}, False),
    ("emprise:tables", lambda l: l.rect(8, 6), {}, {"graine": 2}, False),
    ("parterre", lambda l: (l.rect(12, 12), l.ligne((4, 1), (8, 1))), {}, {"centrales": 2}, False),
    ("rideau", lambda l: rg.Brep.CreateFromSurface(rg.Surface.CreateExtrusion(rg.LineCurve(l.p(), l.p(2)), rg.Vector3d(0, 0, 2.5 * l.k))), {}, {"ouverture": 0.5}, False),
    ("tapis", lambda l: l.rect(2, 3), {}, None, False),
    ("coussin", lambda l: l.rect(0.45, 0.45), {}, {}, False),
    ("garde-corps:fer_volutes_c", L4, {}, {"hauteur": 1.1}, False),
    ("profil:poire", POINT, {}, {"hauteur": 1.0}, False),
    ("ceramique:pichet", POINT, {}, {"hauteur": 0.3}, False),
    ("ceramique:verre_pied", POINT, {}, {"hauteur": 0.18}, False),
    ("emprise:vegetation", lambda l: l.rect(20, 15), {}, {"graine": 2}, False),
    ("cuisine", lambda l: l.ligne((0, 0), (4, 0)), {}, {"debord": 0.03}, False),
    ("pieds", lambda l: l.rect(1.6, 0.6), {}, None, False),
    ("corniche", L4, {}, None, False),
    ("disposition:lit", POINT, {}, {}, False),
    ("disposition:ilot", POINT, {}, {}, False),
    ("emprise:contour", lambda l: l.rect(8, 6), {}, {"graine": 2}, False),
    ("emprise:luminaires", lambda l: l.rect(8, 6), {}, {"graine": 2}, False),
    ("mobilier:chaise_bistrot", POINT, {}, {"hauteur_assise": 0.5}, False),
    ("mobilier:canape_droit", POINT, {}, {}, False),
    ("mobilier:lit", POINT, {}, {}, False),
    ("mobilier:gueridon", POINT, {}, {"A": 0.6}, False),
    ("mobilier:commode", POINT, {}, {"A": 0.8}, False),
    ("ifc", ifc, {}, {}, False),
    (u"unités", None, {}, {}, False),
]


def egal(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError):
        return a == b


def un_reglage(C, outil):
    """Premier réglage de longueur, augmenté de 10 % (pour les outils dont les réglages dépendent du modèle)."""
    for r in C.reglages(outil):
        if r["type"].startswith(u"longueur") and r["defaut"] and not r.get("a_la_pose"):
            v = r["defaut"] * 1.1
            if v <= r.get("max", v):
                return {r["nom"]: v}
    return {}


def essayer(doc, C, rang, essai):
    outil, entree, extras, change, solides = essai
    l = Lieu(doc, rang)
    try:
        e = entree(l)
    except Saute as ex:
        return u"SAUTÉ", u"%s" % ex
    t = time.time()
    try:
        ids = C.poser(outil, e, **extras)
    except C.Erreur as ex:
        # une bibliothèque absente n'est pas un défaut de l'outil ; tout autre refus en est un
        if outil == "fenetre-frasui" and C._mod("gdl_menuiserie").bibliotheque() is None:
            return u"SAUTÉ", u"%s" % ex
        raise
    dit = [u"posé en %.1f s : %s" % (time.time() - t, controler(doc, ids, solides))]
    if outil == "ifc":
        return u"RÉUSSI", u" ; ".join(dit)
    lu = C.lire(ids[0])
    if lu["outil"] != outil.split(":")[0]:
        raise Exception(u"relu comme « %s »" % lu["outil"])
    change = un_reglage(C, outil) if change is None else change
    if change:
        t = time.time()
        ids = C.modifier(ids[0], **change)
        dit.append(u"modifié (%s) en %.1f s : %s" % (u", ".join(u"%s=%s" % c for c in change.items()), time.time() - t,
                                                    controler(doc, ids, solides)))
        relu = C.lire(ids[0])["reglages"]
        for n, v in change.items():
            if not egal(relu.get(n), v):
                raise Exception(u"%s relu à %s après modification, %s demandé" % (n, relu.get(n), v))
    return u"RÉUSSI", u" ; ".join(dit)


def dire(t, mode="a"):
    with io.open(RAPPORT, mode, encoding="utf-8") as f:   # refermé à chaque ligne : lisible même si Rhino s'arrête en route
        f.write(u"%s\n" % t)


def essayer_unites(doc, C):
    """Une longueur donnée en centimètres et une courbe minuscule sont refusées, sans rien laisser dans le dessin."""
    l = Lieu(doc, len(ESSAIS))
    if [r.get("unite") for r in C.reglages("garde-corps") if r["nom"] == "hauteur"] != [u"mètres"]:
        raise Exception(u"unité absente de reglages()")
    avant = vivants(doc)
    for entree, reg in ((rg.LineCurve(l.p(), l.p(4)), {"hauteur": 110}), (rg.LineCurve(l.p(), l.p(0.04)), {})):
        try:
            C.poser("garde-corps", entree, **reg)
        except C.Erreur as ex:
            if u"hors d'échelle" not in u"%s" % ex:
                raise
        else:
            raise Exception(u"valeur hors d'échelle acceptée : %s" % (reg or u"courbe de 4 cm"))
    if vivants(doc) != avant:
        raise Exception(u"un refus a laissé des objets dans le dessin")
    return u"RÉUSSI", u"110 m et courbe de 4 cm refusés"


def main():
    sc.doc = doc = Rhino.RhinoDoc.ActiveDoc
    dire(u"Curiosity, essai de tous les outils", "w")
    dire(u"Rhino %s, %s %s, unité %s, tolérance %s" % (VERSION, MOTEUR, sys.version.split()[0], doc.ModelUnitSystem, doc.ModelAbsoluteTolerance))
    modifie, avant = doc.Modified, vivants(doc)
    tables = dict((t, set(_ids(doc, t))) for t in TABLES)
    dire(u"Document avant : %d objets\n" % len(avant))
    bilan = {}
    veille = sc.sticky.get("Curiosity veille des fenêtres")
    try:
        import curiosity as C
        t = time.time()
        os_ = C.outils()
        dire(u"outils() : %d entrées en %.1f s\n" % (len(os_), time.time() - t))
        choisis = [n for n in (os.environ.get("CURIOSITY_FUMEE") or "").split(",") if n]
        doc.Views.RedrawEnabled = False
        for rang, essai in enumerate(ESSAIS):
            if choisis and essai[0] not in choisis and essai[0].split(":")[0] not in choisis:
                continue
            t, suivi = time.time(), Suivi(doc)
            try:
                etat, detail = essayer(doc, C, rang, essai) if essai[1] else essayer_unites(doc, C)
            except Exception as ex:
                etat, detail = u"ÉCHOUÉ", u"%s : %s\n%s" % (type(ex).__name__, ex, u"" if isinstance(ex, C.Erreur) else traceback.format_exc())
            restes = suivi.nettoyer()
            bilan[etat] = bilan.get(etat, 0) + 1
            dire(u"%-7s %-24s %5.1f s  %s" % (etat, essai[0], time.time() - t, detail))
            if restes:
                dire(u"        reste après nettoyage : %s" % u", ".join(restes))
    except Exception:
        dire(u"ARRÊT : %s" % traceback.format_exc())
    finally:
        doc.Views.RedrawEnabled = True
        v = sc.sticky.get("Curiosity veille des fenêtres")
        if v is not None and v is not veille:   # le suivi des murs lancé par l'essai de la fenêtre
            v.arreter()
            if veille is None:
                del sc.sticky["Curiosity veille des fenêtres"]
        apres = vivants(doc)
        dire(u"\nBilan : %s" % u", ".join(u"%d %s" % (n, e.lower()) for e, n in sorted(bilan.items())))
        dire(u"Document après : %d objets (%d de plus, %d de moins) ; tables : %s" % (len(apres), len(apres - avant), len(avant - apres),
             u", ".join(u"%s %+d" % (t, len(set(_ids(doc, t))) - len(tables[t])) for t in TABLES)))
        if not modifie and apres == avant:
            doc.Modified = False


try:
    main()
except Exception:   # une exception non rattrapée ouvrirait une alerte
    dire(u"ARRÊT : %s" % traceback.format_exc())
dire(u"FIN")
print("Rapport : " + RAPPORT)
