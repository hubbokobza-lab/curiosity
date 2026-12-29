#! python 3
# -*- coding: utf-8 -*-
u"""Où part le temps de Curiosity dans Rhino : commande jusqu'au sélecteur, puis génération, étape par étape.

    _-RunPythonScript "<dossier Curiosity>/tools/rhino_chrono.py"       Python 3 (Rhino 8 et 9)
    _-RunPythonScript "<dossier Curiosity>/tools/rhino_chrono_ipy.py"   IronPython (moteur de Rhino 7)

La génération se fait dans un document sans fenêtre : le dessin ouvert n'est ni lu ni changé. Lancer Rhino au repos : une
mesure prise pendant qu'un autre script calcule ne vaut rien.
Réglages facultatifs, dans <dossier temporaire>/curiosity_chrono.json :
    dossier   racine du code à mesurer (défaut : celle de cet outil) ; permet de comparer deux versions
    etapes    parmi « commande », « selecteur » (ouvre la fenêtre une seconde) et les noms de CAS
              (défaut : commande, cuisine 4 m, cuisine en L)
    fois      passages par cas, chacun dans un document neuf (défaut 2 : à froid, à chaud)
    rapport   fichier du rapport (défaut : dossier temporaire, chrono-curiosity-<moteur>.txt)
Les temps d'une ligne sont propres à l'étape : ce qu'elle appelle et qui a sa ligne n'y est pas compté.
La signature décrit la géométrie posée (nombre et genre des pièces, boîtes au dixième de millimètre) : deux versions du code
qui donnent la même signature posent la même chose."""
from __future__ import division, print_function
import hashlib, importlib, io, json, os, sys, tempfile, time, traceback
montre = getattr(time, "perf_counter", None) or time.time
ICI = os.path.dirname(os.path.abspath(__file__))
try:
    with io.open(os.path.join(tempfile.gettempdir(), "curiosity_chrono.json"), "rb") as _f:
        REGLAGES = json.loads(_f.read().decode("utf-8"))
except (IOError, OSError, ValueError):
    REGLAGES = {}
RACINE = REGLAGES.get("dossier") or os.path.dirname(ICI)
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
MOTEUR = "ironpython" if sys.platform == "cli" else "python3"
RAPPORT = REGLAGES.get("rapport") or os.path.join(tempfile.gettempdir(), "chrono-curiosity-%s.txt" % MOTEUR)
LIGNES = []


def dire(t=u""):
    LIGNES.append(u"%s" % t)
    with io.open(RAPPORT, "wb") as f:       # écrit au fur et à mesure : lisible même si la suite échoue
        f.write(u"\n".join(LIGNES).encode("utf-8"))


# ----------------------------------------------------------------------------
# Temps propre de chaque étape
# ----------------------------------------------------------------------------
class Compteur(object):
    def __init__(self):
        self.zero()

    def zero(self):
        self.temps, self.appels, self.pile = {}, {}, []

    def suivre(self, objet, nom, etape):
        """Remplace objet.nom par une version chronométrée."""
        f = getattr(objet, nom, None)
        if f is None or getattr(f, "suivi", False):
            return

        def g(*a, **k):
            self.pile.append(0.0)
            t = montre()
            try:
                return f(*a, **k)
            finally:
                d = montre() - t
                enfants = self.pile.pop()
                self.temps[etape] = self.temps.get(etape, 0.0) + d - enfants
                self.appels[etape] = self.appels.get(etape, 0) + 1
                if self.pile:
                    self.pile[-1] += d
        g.suivi = True
        setattr(objet, nom, g)

    def tableau(self, total):
        for e, t in sorted(self.temps.items(), key=lambda x: -x[1]):
            if t >= 0.005:
                dire(u"    %7.3f s  %5d x  %s" % (t, self.appels[e], e))
        dire(u"    %7.3f s           reste (non détaillé)" % (total - sum(self.temps.values())))


C = Compteur()
_recharger = getattr(importlib, "reload", None) or reload  # noqa: F821 (IronPython 2.7)


# ----------------------------------------------------------------------------
# Commande Curiosity
# ----------------------------------------------------------------------------
def commande():
    """Déroule gdl.py sans son main() : imports et rechargements, puis fiches du sélecteur."""
    f = os.path.join(RACINE, "rhino", "gdl.py")
    t = montre()
    with io.open(f, encoding="utf-8") as s:
        source = s.read().rstrip()
    assert source.endswith("\nmain()")
    source = source[:-len("main()")].replace("coding: utf-8", "")
    lire = montre() - t
    rechargements, vrai = [], getattr(importlib, "reload", None)
    ns = {"__name__": "__main__", "__file__": f}
    t = montre()
    if vrai is not None:
        def recharger(m):
            t0 = montre()
            r = vrai(m)
            rechargements.append((montre() - t0, m.__name__))
            return r
        importlib.reload = recharger
    try:
        exec(compile(source, f, "exec"), ns)
    finally:
        if vrai is not None:
            importlib.reload = vrai
    modules = montre() - t
    t = montre()
    liste = ns["_entrees"]()
    fiches = montre() - t
    dire(u"  lecture de gdl.py                %7.3f s" % lire)
    dire(u"  imports et rechargements         %7.3f s%s" % (modules, u"  (dont rechargements %.3f s, %d modules)" % (
        sum(r[0] for r in rechargements), len(rechargements)) if rechargements else u""))
    if rechargements:
        dire(u"    les plus longs : " + u", ".join(u"%s %.3f" % (n, d) for d, n in sorted(rechargements, reverse=True)[:6]))
    dire(u"  fiches du sélecteur (_entrees)   %7.3f s  (%d fiches)" % (fiches, len(liste)))
    return ns, liste


def selecteur(ns, liste):
    """Construit la fenêtre, l'ouvre, attend que les images visibles soient lues, la referme."""
    import Eto.Forms as ef
    P = ns["gdl_picker"]
    t0 = montre()
    d = P.Picker(liste, ns["gdl_lib"].vignette)
    dire(u"  fenêtre construite en            %7.3f s" % (montre() - t0))
    etat = {"montree": None}

    def montree(s, e):
        etat["montree"] = montre() - t1

    def tic(s, e):
        try:
            fini = etat["montree"] is not None and not d.grille.minuterie.Started
            if fini or montre() - t1 > 15.0:
                minuterie.Stop()
                dire(u"  fenêtre affichée après           %7.3f s" % (etat["montree"] or -1))
                dire(u"  images visibles lues après       %7.3f s  (%d)" % (montre() - t1, len(P._images()) - 1))
                d.Close(False)
        except Exception:
            minuterie.Stop()
            d.Close(False)
    d.Shown += montree
    minuterie = ef.UITimer()
    minuterie.Interval = 0.05
    minuterie.Elapsed += tic
    minuterie.Start()
    t1 = montre()
    try:
        d.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
    finally:
        minuterie.Stop()
        d.grille.minuterie.Stop()


# ----------------------------------------------------------------------------
# Génération
# ----------------------------------------------------------------------------
def _poly(*pts):
    return rg.PolylineCurve([rg.Point3d(x * 1000.0, y * 1000.0, 0) for x, y in pts])


def _mur():
    p = rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis)
    return rg.PlaneSurface(p, rg.Interval(0, 6000), rg.Interval(0, 3000)).ToBrep()


CAS = {
    "cuisine": ("cuisine", lambda: _poly((0, 0), (4, 0)), u"cuisine complète, 4 m"),
    "cuisine_L": ("cuisine", lambda: _poly((0, 0), (3.6, 0), (3.6, -2.4)), u"cuisine complète, L 3,60 x 2,40"),
    "garde_corps": ("garde-corps:Barreaux", lambda: _poly((0, 0), (4, 0)), u"garde-corps à barreaux, 4 m"),
    "mur_rideau": ("mur-rideau", _mur, u"mur-rideau, 6 x 3 m"),
    "banquette": ("banquette", lambda: _poly((0, 0), (4, 0)), u"banquette, 4 m"),
    "meuble": ("mobilier", lambda: (0, 0, 0), u"un meuble"),
    "vegetation": ("vegetation", lambda: (0, 0, 0), u"un arbre"),
}


def suivre_generation():
    """Branche le compteur sur les étapes communes et sur celles de la cuisine."""
    import gdl_lib, gdl_scene, gdl_repartition, gdl_core, gdl_cuisine, gdl.interp, gdl.library, gdl.params
    for o, n, e in (
            (gdl_lib, "library", u"ouverture de la bibliothèque"),
            (gdl.library.Part, "script", u"lecture des scripts GDL (fichiers)"),
            (gdl.interp.Script, "__init__", u"découpage des scripts GDL"),
            (gdl.interp.Interpreter, "run_part", u"exécution des scripts GDL (et lecture des paramètres XML)"),
            (gdl_scene, "scene_to_geometry", u"conversion en géométrie Rhino"),
            (gdl_scene, "_csg", u"booléens (groupes solides)"),
            (gdl_scene, "apply_cuts", u"coupes"),
            (gdl_repartition, "definition", u"création des blocs d'éléments"),
            (gdl_repartition, "boite", u"boîtes des blocs"),
            (gdl_core, "ensure_definition", u"création du bloc de l'objet"),
            (gdl_core, "geometries", u"copie et mise à l'échelle"),
            (gdl_cuisine, "constrain", u"cuisine : calcul du linéaire"),
            (gdl_cuisine, "_construire", u"cuisine : assemblage"),
            (gdl_cuisine, "_dalle", u"cuisine : plan de travail, crédence, fileuses"),
            (gdl_cuisine, "_definition_piece", u"cuisine : blocs des pièces"),
            (gdl_cuisine, "poser_pieces", u"cuisine : pose des pièces")):
        C.suivre(o, n, e)


def _pieces(idef, xf, out):
    for o in idef.GetObjects():
        if isinstance(o, rdo.InstanceObject):
            _pieces(o.InstanceDefinition, rg.Transform.Multiply(xf, o.InstanceXform), out)
            continue
        g = o.Geometry.Duplicate()
        g.Transform(xf)
        b = g.GetBoundingBox(True)
        d = u"%s" % g.ObjectType
        if isinstance(g, rg.Brep):
            d += u" %d faces %s" % (g.Faces.Count, u"fermé" if g.IsSolid else u"ouvert")
        elif isinstance(g, rg.Mesh):
            d += u" %d sommets %d faces" % (g.Vertices.Count, g.Faces.Count)
        c = o.Attributes.ObjectColor
        out.append(u"%s %s %d,%d,%d" % (d, u" ".join(u"%.1f" % (v + 0.0) for v in (
            b.Min.X, b.Min.Y, b.Min.Z, b.Max.X, b.Max.Y, b.Max.Z)), c.R, c.G, c.B))


def signature(doc):
    out = []
    for o in doc.Objects:
        if isinstance(o, rdo.InstanceObject):
            _pieces(o.InstanceDefinition, o.InstanceXform, out)
        elif not isinstance(o.Geometry, rg.Curve):
            out.append(u"%s" % o.Geometry.ObjectType)
    out = sorted(x.replace(u"-0.0 ", u"0.0 ") for x in out)
    return len(out), hashlib.md5(u"\n".join(out).encode("utf-8")).hexdigest()[:10]


def apercu(doc, valeurs):
    """Ce que recalcule la fenêtre d'options à son ouverture, puis à chaque valeur changée (sans l'ouvrir)."""
    import gdl_apercu, gdl_cuisine
    def refaire(v):
        C.zero()
        t = montre()
        elements = gdl_cuisine.build(gdl_cuisine.constrain(dict(v)))
        t1 = montre()
        lignes = sum(len(p[1]) for g, c, _k in elements for p in gdl_apercu._pieces(g, c))
        return t1 - t, montre() - t1, lignes
    v2, v3 = dict(valeurs, epaisseur=0.05), dict(valeurs, profondeur=0.65)
    n = len([d for d in doc.InstanceDefinitions if not d.IsDeleted])
    for titre, v in ((u"ouverture", valeurs), (u"épaisseur du plan", v2), (u"profondeur", v3)):
        a, b, lignes = refaire(v)
        dire(u"    aperçu, %s : construction %.3f s, maillage et traits %.3f s (%d traits)" % (titre, a, b, lignes))
    m = len([d for d in doc.InstanceDefinitions if not d.IsDeleted])
    if m > n:
        dire(u"    aperçu : %d blocs laissés dans le document" % (m - n))


def generer(cur, nom, fois):
    outil, entree, titre = CAS[nom]
    for i in range(fois):
        _recharger(sys.modules["gdl_lib"])      # ce que fait chaque lancement de la commande
        suivre_generation()
        avant, doc = sc.doc, Rhino.RhinoDoc.CreateHeadless(None)
        try:
            doc.ModelUnitSystem = Rhino.UnitSystem.Millimeters
            sc.doc = doc
            C.zero()
            t = montre()
            ids = cur.poser(outil, entree())
            total = montre() - t
            n, s = signature(doc)
            dire(u"%s, passage %d : %.3f s  (%d objets posés, %d pièces, signature %s)" % (titre, i + 1, total, len(ids), n, s))
            C.tableau(total)
            if outil == "cuisine":
                apercu(doc, json.loads(doc.Objects.FindId(ids[0]).Attributes.GetUserString("GDL_PARAMS")))
        except Exception:
            dire(u"%s : ÉCHEC\n%s" % (titre, traceback.format_exc()))
            return
        finally:
            # Python 3 : None rend sc.doc au document actif ; y remettre un document l'y laisserait pour toute la session
            sc.doc = None if MOTEUR == "python3" else avant
            doc.Dispose()


def main():
    dire(u"Curiosity, mesure du %s : Rhino %s, %s, code lu dans %s" % (
        time.strftime("%d/%m/%Y %H:%M"), Rhino.RhinoApp.Version, sys.version.split("\n")[0], RACINE))
    etapes, fois = REGLAGES.get("etapes") or ["commande", "cuisine", "cuisine_L"], int(REGLAGES.get("fois") or 2)
    if "commande" in etapes or "selecteur" in etapes:
        for i in range(fois):
            dire(u"commande Curiosity, passage %d" % (i + 1))
            ns, liste = commande()
            if "selecteur" in etapes:
                selecteur(ns, liste)
    cas = [e for e in etapes if e in CAS]
    if cas:
        r = os.path.join(RACINE, "rhino")
        sys.path[:] = [r] + [p for p in sys.path if p != r]
        t = montre()
        if "curiosity" in sys.modules:
            del sys.modules["curiosity"]
        import curiosity
        import gdl_lib
        dire(u"modules de génération chargés en %.3f s" % (montre() - t))
        for e in cas:
            generer(curiosity, e, fois)
    for m in [n for n in sys.modules if n.split(".")[0] in ("gdl", "curiosity") or n.startswith("gdl_")]:
        del sys.modules[m]      # les versions chronométrées ne restent pas dans Rhino
    dire(u"fin")
    print(u"Rapport : " + RAPPORT)


try:
    main()
except Exception:
    dire(traceback.format_exc())
