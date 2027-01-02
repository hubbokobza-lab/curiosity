# -*- coding: utf-8 -*-
"""Les vraies fenêtres d'options, construites et manipulées sans Rhino (contrôles factices de faux_eto) : aucun réglage perdu ni montré
deux fois, valeurs rendues telles quelles, onglets, images, lignes repliées, contrôle et phrases sous les champs, unités.
Lancer : python3 -B tools/test_fenetres.py [--page dossier : les fenêtres en pages HTML, à regarder dans un navigateur]"""
import contextlib
import io
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV
import faux_eto as FE

sys.meta_path.insert(0, TV.Remplacant())
FE.installer()
source = io.open(os.path.join(TV.RACINE, "tools", "test_reglages.py"), encoding="utf-8").read()
R = {"__file__": os.path.join(TV.RACINE, "tools", "test_reglages.py"), "__name__": "fiches"}
exec(compile(source[:source.index("class Expander")], "test_reglages", "exec"), R)
fiches = R["fiches"]()          # avant ces imports : elle recharge les modules
import gdl_apercu
import gdl_core as core
import gdl_habillage as H
import gdl_picker

gdl_picker._images = lambda c={}: c
fautes, n_fen, n_clics = [], 0, 0


def controle(ok, quoi):
    if not ok:
        fautes.append(quoi)


class Vue(FE.Panel):
    bleu = ()

    def souligner(self, noms):
        self.bleu = tuple(noms)

    def set_geometry(self, g):
        pass

    def page(self):
        return '<div class="vue" style="%s">aperçu 3D</div>' % self.boite()


def vue(cote=340):
    v = Vue()
    v.Size = FE.Size(cote, cote)
    return v


gdl_apercu.creer = vue


def ouvrir(s, vals=None, k=100.0, unite="cm", type_=None, apercu=None):
    """Fenêtre d'une fiche, comme gdl_core.ask_options. Les erreurs avalées y sont imprimées : relevées plus bas."""
    vals = dict(core.defaults_of(s["tabs"], s["general"]), **(vals or {}))
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        d = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], vals, k, unite, s["constrain"], apercu or (lambda v: []), type_, H.pour(s))
    d.messages = sortie
    return d


# ce que la commande ajoute avant d'ouvrir la fenêtre : la ligne de foulée, le rectangle
TRACE = {"MAIN:GDL_Escalier|courbe": {"forme": "courbe", "_foulee": [(0.0, 0.0), (3.0, 0.0), (3.0, 2.4)]},
         "MAIN:GDL_Escalier|tremie": {"forme": "tremie", "_tremie": (4.6, 2.4)}}


def dans(d, f, *a):
    with contextlib.redirect_stdout(d.messages):
        return f(*a)


def visible(d, c, parents):
    while c is not None:
        if not c.Visible:
            return False
        c = parents.get(id(c))
    return True


def montres(d):
    """Noms des réglages dont le champ se voit, onglet ouvert compris."""
    parents = {}

    def descendre(c):
        for e in c.enfants():
            parents[id(e)] = c
            descendre(e)
    descendre(d)
    return [n for n, c in d.ctrl.items() if id(c) in parents and visible(d, c, parents)], parents


def montres_dans(c):
    """Identités des contrôles contenus dans c."""
    out = [id(c)]
    for e in c.enfants():
        out += montres_dans(e)
    return out


def noms(s):
    return [p.name for p in list(s["general"]) + [q for _t, ps in s["tabs"] for q in ps] if p.kind != "title"]


def egales(a, b):
    try:
        return abs(float(a) - float(b)) < 6e-4
    except (TypeError, ValueError):
        return a == b


vues = set()
for outil, objet, s in fiches:
    clef = (outil, objet) if not outil.startswith("MOBILIER") else (outil, tuple(p.name for p in s["general"]))
    if clef in vues:
        continue
    vues.add(clef)
    n_fen += 1
    try:
        d = ouvrir(s, TRACE.get(objet))
    except Exception as ex:
        import traceback
        fautes.append("%s : la fenêtre ne s'ouvre pas : %s" % (objet, traceback.format_exc().splitlines()[-3:]))
        continue
    dehors, parents = montres(d)
    manque = [n for n in noms(s) if n not in d.ctrl]
    controle(not manque, "%s : réglages sans champ : %s" % (objet, manque))
    controle(all(id(c) in parents for c in d.ctrl.values()), "%s : champs hors de la fenêtre (jamais rendus à la fermeture)" % objet)
    places = [n for p in d.pages for n in p[3]]
    controle(len(places) == len(set(places)), "%s : réglage dans deux onglets" % objet)
    # tout onglet s'ouvre, et y montre ses réglages qui ont un effet
    for i, p in enumerate(d.pages):
        dans(d, d._ouvrir, i)
        vus = set(montres(d)[0])
        images = set(d.habits["images_dans"])
        attendus = set(n for n in p[3] if n in d.ctrl) - d.sans - images
        controle(attendus <= vus, "%s, %s : réglages invisibles : %s" % (objet, p[0], sorted(attendus - vus)))
    # la fenêtre rend ce qu'on lui a donné, et recalculer ne change plus rien
    avant = dict(d.values)
    apres = dans(d, d._apply_constrain)
    for n in noms(s):
        controle(egales(avant.get(n), apres.get(n)), "%s : %s change sans qu'on y touche (%r, %r)" % (objet, n, avant.get(n), apres.get(n)))
    # chaque image se choisit
    im = d.habits["images"]
    if im:
        for v, lab, fichier, dessin in im["choix"]:
            controle(dessin or os.path.exists(fichier), "%s : %s sans image" % (objet, lab))
            n_clics += 1
            dans(d, [c for c in d.repetes if c.choix is im["choix"]][0].choisir, v)
            dans(d, d._refresh, None, None)
            controle(im["courant"](d.values) == v, "%s : image « %s » cliquée, montrée : %s" % (objet, lab, im["courant"](d.values)))
            for i in range(len(d.pages)):
                dans(d, d._ouvrir, i)
    # le reste vient de la géométrie de Rhino, absente ici (vignettes filaires des blocs)
    m = [l for l in d.messages.getvalue().splitlines() if l.startswith(("habillage", "fenêtre", "taille"))]
    controle(not m, "%s : %s" % (objet, m[:2]))

# ---- escalier et garde-corps, réglage par réglage
E = dict((c, s) for _o, c, s in fiches)
QB, GC = E["MAIN:GDL_Escalier|quart_balance"], E["GARDE-CORPS:Barreaux"]


def regler(d, nom, v):
    c = d.ctrl[nom]
    if isinstance(c, FE.NumericStepper):
        c.Value = v
    elif isinstance(c, FE.CheckBox):
        c.Checked = v
    elif isinstance(c, FE.TextBox):
        c.Text = v
    elif hasattr(c, "prendre"):
        c.prendre(c.famille(v))
    else:
        p = [q for q in d._params() if q.name == nom][0]
        c.SelectedIndex = [x for x, _l in p.options].index(v)
    dans(d, d._refresh, None, None)


def phrase(d, nom):
    lab, _n, ligne = d.dits[nom]
    return lab.Text if ligne.Visible else ""


d = ouvrir(QB)
regler(d, "largeur", 110.0)
controle("100 cm au moins" in phrase(d, "largeur"), "escalier de 110 : phrase sous la largeur : %r" % phrase(d, "largeur"))
controle(0 in d.barre.marques, "escalier de 110 : onglet Marches sans repère rouge")
controle(d.bandeau.verdict.c["etat"] == H.FAUTE, "escalier de 110 : verdict %s" % d.bandeau.verdict.c["titre"])
regler(d, "largeur", 120.0)
controle(not phrase(d, "largeur"), "escalier de 120 : la phrase reste")
controle("long_palier" in d.sans and not d.rangs["long_palier"].Visible, "quart balancé : la longueur du palier se voit")
regler(d, "structure", "algerienne")
controle(d.rangs["fleche_mur"].Visible and not d.rangs["ep_paillasse"].Visible, "voûte algérienne : ses réglages ne suivent pas")
regler(d, "reglement", "libre")
controle(d.bandeau.verdict.c["etat"] in (H.NEUTRE,), "sans règlement : verdict %s" % d.bandeau.verdict.c["titre"])
dans(d, d._viser, "giron")
controle(d.actif == "giron" and d.lettres["giron"].vive and not d.lettres["hauteur"].vive, "lettre du giron")

d = ouvrir(GC)
controle(d.bandeau.verdict.c["etat"] == H.OK, "garde-corps à barreaux : %s" % d.bandeau.verdict.c["titre"])
regler(d, "espacement", 16.0)
controle("entre barreaux" in phrase(d, "espacement"), "barreaux à 16 cm : %r" % phrase(d, "espacement"))
controle(d.values["repartition"] == "main", "écart tapé : la répartition ne passe pas à la main")
regler(d, "barreau_src", "aucun" if ("aucun" in [v for v, _l in [p for p in d._params() if p.name == "barreau_src"][0].options]) else
       [v for v, l in [p for p in d._params() if p.name == "barreau_src"][0].options if l == "Aucun"][0])
controle(not d.rangs["espacement"].Visible, "barreaux retirés : leur écart se voit encore")

# ---- unités : une longueur tapée revient intacte au millimètre
for k, u in ((1.0, "m"), (100.0, "cm"), (1000.0, "mm"), (39.3700787, "in"), (3.2808399, "ft")):
    d = ouvrir(QB, {"nb_hauteurs": 17, "ep_paillasse": 0.183, "nez": 0.012}, k, u)
    v = d._collect()
    for n, x in (("ep_paillasse", 0.183), ("giron", 0.28), ("nez", 0.012), ("h_marche", 2.8 / 17)):
        controle(abs(v[n] - x) <= 6e-4 if u in ("m", "cm", "mm") else abs(v[n] - x) < 1.3e-3, "dessin en %s : %s = %s, lu %s" % (u, n, x, v[n]))

# ---- plans des dispositions : les vraies fonctions de pose, avec des blocs réduits à leur boîte
import math
import gdl_plan as GP
import gdl_disposer as GD
import gdl_dispositions as GM
import gdl_vegetation as GV


class Pt(object):
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.X, self.Y, self.Z = (x.X, x.Y, x.Z) if isinstance(x, Pt) else (float(x), float(y), float(z))

    def __add__(self, o):
        return Pt(self.X + o.X, self.Y + o.Y, self.Z + o.Z)

    def __sub__(self, o):
        return self + o * -1.0

    def __mul__(self, k):
        return Pt(self.X * k, self.Y * k, self.Z * k)

    def __neg__(self):
        return self * -1.0

    @property
    def Length(self):
        return math.sqrt(self.X ** 2 + self.Y ** 2 + self.Z ** 2)

    def Unitize(self):
        l = self.Length
        self.X, self.Y, self.Z = self.X / l, self.Y / l, self.Z / l


class Boite(object):
    IsValid = True

    def __init__(self, a, b, z):
        self.Diagonal, self.Center, self.Min, self.Max = Pt(a, b, z), Pt(), Pt(), Pt(a, b, z)


class Geo(object):
    Point3d = Vector3d = Pt
    Pt.Origin, Pt.ZAxis = Pt(), Pt(0, 0, 1)

    def __getattr__(self, n):
        return getattr(vrai_rg, n)


vrai_rg = GM.rg
GM.rg = Geo()
GM._Pose.definition = lambda self, src, taille, param: Boite(*(GM._taille_mobilier(GM.R.nature(src)[1], taille) if "gen:" in src else (0.5, 0.5, 0.5)))
GD._definition = lambda doc, src, dims, var=0: Boite(dims.get("A") or 2.4, dims.get("B") or 1.9, dims.get("ZZYZX") or 0.8)
_ensemble_vrai, faits = GD._ensemble, []


def ensemble(doc, t, values):
    """L'emprise d'un ensemble, tirée de la vraie pose de ses pièces."""
    r = GD.reglages_ensemble(t, values)
    faits.append((t, r))
    GM.build(t, r)
    ps = [p for q, _i in GM._dernier["plan"]["elements"] for p in q]
    return Boite(max(p[0] for p in ps) - min(p[0] for p in ps), max(p[1] for p in ps) - min(p[1] for p in ps), 0.8)


GD._ensemble = ensemble
for m in (GM, GD):
    m.R.boite = lambda d, k: d
    m.R.reference = m.R.pose = lambda *a: None
    m.R.definition = lambda *a: Boite(0.6, 0.6, 0.8)
    m.core.xf_mul = lambda *a: None

SALLE = [[0, 0, 0], [9, 0, 0], [9, 4, 0], [6, 4, 0], [6, 7, 0], [0, 7, 0]]
MUR = [[0, 0, 0], [5, 0, 0], [5, 0, 2.6], [0, 0, 2.6]]
n_plans, plans = 0, {}


def cotes_justes(d, nom, plan, vals):
    """Chaque cote mesure bien son réglage, et porte la lettre de son champ."""
    for c, lettre, a, b in plan["cotes"]:
        l = math.hypot(a[0] - b[0], a[1] - b[1])
        v = 1.0 if c == "axe" else float(vals[c])
        controle(d.habits["lettres"].get(c) == lettre, "%s : %s, lettres différentes" % (nom, c))
        controle(c in ("axe", "entraxe", "largeur_place") or c in GP._LONG or abs(l - v) < (5e-3 if c == "recul" else 2e-3), "%s : cote %s = %.3f, réglage %.3f" % (nom, c, l, v))


for t, _lab in GD.VARIANTES:
    if t == "luminaires_ligne":      # sur une courbe, pas dans une emprise : plus bas
        continue
    for contour, trous in ((MUR, []), (MUR, [[[1, 0, 1], [2, 0, 1], [2, 0, 2.2], [1, 0, 2.2]]])) if t == "appliques" else ((MUR if t == "cadres" else SALLE, []), (SALLE, [[[1, 1, 0], [3, 1, 0], [3, 3, 0], [1, 3, 0]]])):
        s = GD.spec(t)
        d = ouvrir(s, {"emprise": contour, "trous": trous}, apercu=s["build"])
        plan = GD._dernier["plan"]
        if t not in plans:
            plans[t] = ouvrir(s, {"emprise": contour, "trous": trous}, apercu=s["build"])
        n_plans += 1
        nom = "disposition %s" % t
        controle(plan and plan["elements"], "%s : plan vide (%s)" % (nom, GD._dernier["msg"]))
        controle(d.schema.Visible and len([x for x in d.schema.dessin if x[0] == "f"]) >= len(plan["elements"]), "%s : schéma absent" % nom)
        controle(len(plan["elements"]) == GD._dernier["n"], "%s : %d au plan, %d posés" % (nom, len(plan["elements"]), GD._dernier["n"]))
        controle(set(c[0] for c in plan["cotes"]) >= set(["marge"]), "%s : marge sans cote" % nom)
        cotes_justes(d, nom, plan, d.values)
        for c in plan["cotes"]:
            controle(c[0] not in d.sans, "%s : cote de %s, dont le champ est replié" % (nom, c[0]))
        avant = [q for q, _i in plan["elements"]]
        regler(d, "graine", 7)
        if s["tabs"][0][1] and d.values["mode"] == "semis" and d.values["repartition"] == "aleatoire":
            controle([q for q, _i in GD._dernier["plan"]["elements"]] != avant, "%s : le plan ne suit pas le tirage" % nom)
        regler(d, "marge", 4000.0)
        controle(not GD._dernier["n"] and phrase(d, "marge"), "%s : rien ne tient, et la marge ne le dit pas" % nom)
        controle("habillage" not in d.messages.getvalue(), "%s : %s" % (nom, d.messages.getvalue()[:200]))
COURBE_ = [[0, 0, 2.5], [4, 0, 2.5], [4, 3, 2.8]]
for ouverte in (1, 0):
    s = GD.spec("luminaires_ligne")
    d = ouvrir(s, {"emprise": COURBE_, "trous": [], "ouverte": ouverte}, apercu=s["build"])
    plans["luminaires_ligne"] = plans.get("luminaires_ligne") or d
    n_plans += 1
    plan, n = GD._dernier["plan"], GD._dernier["n"]
    controle(plan and len(plan["elements"]) == n == (6 if ouverte else 10), "alignement : %s posés" % n)
    controle(plan["ferme"] == (not ouverte) and set(c[0] for c in plan["cotes"]) == set(["pas"] + ["marge"] * ouverte), "alignement : cotes %s" % (plan["cotes"],))
    cotes_justes(d, "alignement", plan, d.values)
    controle(d.rangs["cote"].Visible and not d.rangs["retrait"].Visible and d.rangs["var_hauteur"].Visible and not d.rangs["passage"].Visible, "alignement : réglages montrés")
    regler(d, "cote", "gauche")
    controle(d.rangs["retrait"].Visible, "alignement : retrait caché quand les éléments sont adossés")
    regler(d, "mode", "semis")
    controle(bool(GD._dernier["n"]) == (not ouverte), "courbe ouverte : un semis s'y pose")

# aperçu d'une courbe : une polyligne garde ses sommets (découpée en 16 parts égales, un rectangle perdait ses angles)
class CourbeDouble(object):
    def __init__(self, sommets=None, droite=False):
        self.sommets, self.droite = sommets, droite
        self.Domain = type("I", (), {"ParameterAt": staticmethod(lambda t: t)})()

    def TryGetPolyline(self):
        return (self.sommets is not None), self.sommets

    def IsLinear(self):
        return self.droite

    def PointAt(self, t):
        return (t, t * t)


RECT = [(0, 0), (7, 0), (7, 1), (0, 1), (0, 0)]
controle(gdl_apercu._sommets(CourbeDouble(RECT), 16) == RECT, "aperçu : le rectangle perd ses angles")
controle(len(gdl_apercu._sommets(CourbeDouble(droite=True), 16)) == 2 and len(gdl_apercu._sommets(CourbeDouble(), 16)) == 17, "aperçu : découpe d'une droite ou d'un arc")
# et l'aperçu filaire de secours, qui les trace lui aussi : il plantait à la première courbe (gdl_apercu non importé)
import types

rg_core = core.rg
core.rg = types.SimpleNamespace(Curve=CourbeDouble, MeshingParameters=types.SimpleNamespace(FastRenderMesh=None),
                                **dict((n, type(n, (), {})) for n in ("Brep", "Mesh", "InstanceReferenceGeometry")))
try:
    secours = core.PreviewView()
    secours.set_geometry([(CourbeDouble(RECT), (0, 0, 0), "solid"), (CourbeDouble(), (0, 0, 0), "solid"), (CourbeDouble(RECT), (0, 0, 0), "guide")])
    controle([len(pts) for pts, _c in secours.lines] == [5, 17], "aperçu de secours : courbes mal tracées")
except Exception as ex:
    controle(False, "aperçu de secours : %s: %s" % (type(ex).__name__, ex))
finally:
    core.rg = rg_core

# trame réglée en u et en v, et files parallèles : le plan les montre et les cote
s = GD.spec("luminaires")
d = ouvrir(s, {"emprise": [[0, 0, 2.7], [8, 0, 2.7], [8, 5, 2.7], [0, 5, 2.7]], "trous": []}, apercu=s["build"])
regler(d, "nb_u", 4)
regler(d, "nb_v", 3)
regler(d, "pas_u", 0.0)
regler(d, "pas_v", 0.0)
controle(GD._dernier["n"] == 12 and not d.rangs["densite"].Visible, "trame 4 x 3 : %s posés" % GD._dernier["n"])
regler(d, "nb_u", 0)
regler(d, "nb_v", 0)
regler(d, "pas_u", 150)        # la fenêtre est en centimètres
regler(d, "pas_v", 200)
controle(GD._dernier["n"] == 10, "trame au pas de 1,5 x 2 m : %s posés" % GD._dernier["n"])
plan = GD._dernier["plan"]
controle(set(["pas_u", "pas_v"]) <= set(c[0] for c in plan["cotes"]), "trame : pas non cotés %s" % [c[0] for c in plan["cotes"]])
cotes_justes(d, "trame", plan, d.values)
n_plans += 1
s = GD.spec("luminaires_ligne")
d = ouvrir(s, {"emprise": [[0, 0, 2.5], [6, 0, 2.5]], "trous": [], "ouverte": 1}, apercu=s["build"])
une = GD._dernier["n"]
regler(d, "rangs", 3)
regler(d, "entraxe", 90)
controle(abs(d.values["entraxe"] - 0.9) < 1e-9, "entraxe : %s" % d.values["entraxe"])
plan = GD._dernier["plan"]
controle(GD._dernier["n"] == 3 * une and "entraxe" in [c[0] for c in plan["cotes"]], "files parallèles : %s pour %s" % (GD._dernier["n"], une))
cotes_justes(d, "files", plan, d.values)
n_plans += 1

s = GD.spec("tables")
d = ouvrir(s, {"emprise": SALLE, "trous": []}, apercu=s["build"])
for mode, noms in (("contour", ("retrait", "passage")), ("semis", ("distance", )), ("serre", ("strategie", ))):
    regler(d, "mode", mode)
    controle(all(d.rangs[n].Visible for n in noms), "mode %s : réglages repliés" % mode)
    controle([n for n in ("retrait", "distance", "strategie") if d.rangs[n].Visible] == [noms[0]], "mode %s : réglages d'un autre mode" % mode)

# l'ensemble répété se règle dès le premier onglet : pièces, nombre, dimensions, forme ; compte des places
def choisir(d, nom, source):
    d.ctrl[nom].definir(source)
    dans(d, d._refresh, None, None)


GRANDE = [[0, 0, 0], [12, 0, 0], [12, 8, 0], [0, 8, 0]]
s = GD.spec("tables")
d = ouvrir(s, {"emprise": GRANDE, "trous": []}, apercu=s["build"])
plans["tables réglées"] = d
n_plans += 1
T = "table_rect__"
controle(d.pages[0][0] == "Table et chaises" and d.pages[0][3][:7] == ["forme_table"] + [T + n for n in ("chaise", "par_cote", "par_bout", "table", "longueur", "largeur")],
         "ensemble : premier onglet %s" % (d.pages[0][3][:7],))
n0, sans0 = GD._dernier["n"], dict(faits[-1][1])
dep = GM.spec("table_rect")
controle(sans0 == core.defaults_of(dep["tabs"], dep["general"]), "ensemble : ses réglages de départ ne sont pas ceux de la table")
controle("%d places" % (6 * n0) in d.bandeau.verdict.c["texte"], "ensemble : places annoncées : %s" % d.bandeau.verdict.c)
controle(d.schema.Visible and set(x[1] for x in d.schema.dessin if x[0] == "c") >= set([T + "longueur", T + "largeur"]), "ensemble : table sans cotes")
regler(d, T + "par_cote", 5)
controle(d.values[T + "longueur"] > 2.5 and "%d places" % (12 * GD._dernier["n"]) in d.bandeau.verdict.c["texte"], "ensemble : 5 chaises par côté : %s" % d.bandeau.verdict.c)
regler(d, T + "par_bout", 2)
controle(d.values[T + "largeur"] > 1.0 and "%d places" % (14 * GD._dernier["n"]) in d.bandeau.verdict.c["texte"], "ensemble : 2 chaises par bout : %s, %s" % (d.values[T + "largeur"], d.bandeau.verdict.c))
choisir(d, T + "chaise", "gdl:gen:Chaise coque")
controle(faits[-1][1]["chaise"] == "gdl:gen:Chaise coque", "ensemble : la chaise choisie n'est pas posée")
choisir(d, T + "chaise", "bloc:Ma chaise")
controle(faits[-1][1]["chaise"] == "bloc:Ma chaise", "ensemble : bloc du dessin")
choisir(d, T + "chaise", "")
controle("place" not in d.bandeau.verdict.c["texte"].replace("0 place à table", "") and GD._dernier["n"], "ensemble sans chaise : %s" % d.bandeau.verdict.c)
regler(d, "forme_table", "table_ronde")
controle(d.values["element_a"] == "groupe:table_ronde" and d.rangs["table_ronde__nb_chaises"].Visible and not d.rangs[T + "par_cote"].Visible, "ensemble : table ronde")
controle("habillage" not in d.messages.getvalue() and "aperçu" not in d.messages.getvalue(), "ensemble : %s" % d.messages.getvalue()[:300])
# objet posé avant ces réglages : mêmes ensembles, et la fenêtre les porte
vieux = {"mode": "serre", "strategie": "grille", "ecart": 0.9, "marge": 0.5, "element_a": "groupe:table_rect", "emprise": GRANDE, "trous": []}
del faits[:]
s = GD.spec(None, vieux)
s["build"](vieux)
controle(GD._dernier["n"] == n0 and faits[-1][1] == sans0, "disposition déjà posée : elle change")
d = ouvrir(s, vieux, apercu=s["build"])
controle(T + "chaise" in d.ctrl and GD._dernier["n"] == n0 and faits[-1][1] == sans0, "disposition déjà posée : rouverte, elle change")
controle(not [p for _t, ps in GD.spec("cadres")["tabs"] for p in ps if GD.SEP in p.name], "cadres : des réglages de table")
s = GD.spec("salons")
d = ouvrir(s, {"emprise": GRANDE, "trous": []}, apercu=s["build"])
controle(sorted(p[0] for p in d.pages[:2]) == ["Salon", "Table et chaises"] and d.rangs["canape__canape"].Visible, "salons : onglets %s" % [p[0] for p in d.pages])
# grille réglée en u et en v
for t, contour in (("tables", GRANDE), ("salons", GRANDE), ("vitrines", GRANDE)):
    s = GD.spec(t)
    d = ouvrir(s, {"emprise": contour, "trous": []}, apercu=s["build"])
    controle(d.rangs["nb_u"].Visible and d.rangs["pas_v"].Visible, "%s : rangs en u et v repliés" % t)
    regler(d, "nb_u", 2)
    regler(d, "nb_v", 2)
    controle(d.values["strategie"] == "grille" and GD._dernier["n"] == 4 and not d.rangs["ecart"].Visible, "%s : grille 2 x 2 : %s, %s" % (t, d.values["strategie"], GD._dernier["n"]))
    regler(d, "pas_u", 400)
    plan = GD._dernier["plan"]
    controle("pas_u" in [c[0] for c in plan["cotes"]], "%s : pas en u sans cote" % t)
    cotes_justes(d, "grille " + t, plan, d.values)
    regler(d, "strategie", "tasse")
    controle(not d.values["nb_u"] and not d.values["pas_u"], "%s : rangs gardés hors de la grille" % t)

for t in GM.ORDRE:
    s = GM.spec(t)
    d = ouvrir(s, apercu=s["build"])
    plans[t] = d
    n_plans += 1
    plan = GM._dernier["plan"]
    controle(plan and plan["elements"] and d.schema.Visible, "%s : pas de plan" % t)
    if plan:
        cotes_justes(d, t, plan, d.values)
        manque = set(c for c in GP.COTES[t] if float(d.values.get(c) or 0) > 1e-6) - set(c[0] for c in plan["cotes"])
        controle(not manque, "%s : réglages sans cote : %s" % (t, sorted(manque)))
    controle("habillage" not in d.messages.getvalue() and "aperçu" not in d.messages.getvalue(), "%s : %s" % (t, d.messages.getvalue()[:300]))

LIGNE = {"type": "ligne", "ferme": False, "pts": [[0, 0, 0], [20, 3, 0], [40, 0, 0]]}
JARDIN = {"type": "ligne", "ferme": True, "pts": [[0, 0, 0], [40, 0, 0], [40, 25, 0], [12, 30, 0], [0, 20, 0]]}
import time
for nom, cle, sup, reg in (("alignement", "chene", LIGNE, {}), ("massif", "bouleau", JARDIN, {"marge": 2.0, "espece_b": "pin_parasol"}),
                           ("tour du jardin", "chene", JARDIN, {"ferme": "alignement"})):
    s = GV.spec(cle) or GV.spec("chene")
    v = dict(reg, supports=[sup])
    if v.get("espece_b") not in GV.V.ESPECES:
        v["espece_b"] = [c for c in GV.V.ESPECES if c != s["tabs"][0][1][0].default][0] if "espece_b" in v else ""
    d = ouvrir(s, v)
    dans(d, d._ouvrir, 1)
    n_plans += 1
    plans[nom] = d
    plan = GV.plan(d.values)
    controle(plan and len(plan["elements"]) > 1 and d.schema.Visible, "végétation, %s : pas de plan" % nom)
    controle(len(plan["elements"]) == len(GV.positions(d.values, [0.0] * 3, [p for _c, p in GV._melange_de(d.values)])), "végétation, %s : nombre de sujets" % nom)
    cotes_justes(d, nom, plan, d.values)
    controle(d.rangs["entraxe"].Visible == (nom != "massif") and d.rangs["densite"].Visible == (nom == "massif"), "végétation, %s : réglages montrés" % nom)
    controle("habillage" not in d.messages.getvalue(), "végétation, %s : %s" % (nom, d.messages.getvalue()[:300]))
gros = dict(plans["massif"].values, densite=200.0, distance=0.1)
t0 = time.time()
GV.plan(gros)
controle(time.time() - t0 < 1.5, "végétation : %.1f s pour un plan de 2000 sujets" % (time.time() - t0))
controle(GV.plan(dict(gros, densite=2000.0)) is None, "végétation : 20 000 sujets dessinés")


# ---- pièce réglée, en bleu dans l'aperçu : champs et pièces qui existent ; rien à l'ouverture, ni une fois l'onglet quitté
import banquette_plan as BP
PIECES = {"GARDE-CORPS": set(("poteau", "main_courante", "lisse", "panneau", "barreau")), "BANQUETTE": set(BP.COULEUR_PIECE),
          "PIEDS": set(("bloc", "pied", "cadre", "plateau", "assise")), "MAIN": set(("marches", "structure", "remplissage", "enduit", "appui", "chaperon", "limon", "echiffre", "main"))}
for objet, champ, autre in (("GARDE-CORPS:Barreaux", "hauteur", "entraxe"), ("BANQUETTE:Brasserie capitonnée", "hauteur_dossier", "hauteur_assise"),
                            ("MAIN:GDL_Escalier|quart_balance", "h_marche", "ep_enduit"), ("PIEDS:fuseau", "pied_haut", "pied_cadre")):
    s = E[objet]
    d = ouvrir(s, apercu=lambda v: [])
    vol = d.habits["volume"]
    controle(all(set(p) <= PIECES[objet.split(":")[0]] for p in vol.values()), "%s : pièce inconnue de l'aperçu" % objet)
    controle(champ in vol and autre in vol, "%s : %s ou %s sans pièce" % (objet, champ, autre))
    dans(d, d._ouvrir, [i for i, p in enumerate(d.pages) if champ in p[3]][0])
    dans(d, d.ctrl[champ].GotFocus, None, None)
    controle(d.view.bleu == (), "%s : pièce en bleu dès l'ouverture" % objet)
    dans(d, d.ctrl[autre].GotFocus, None, None)
    dans(d, d.ctrl[champ].GotFocus, None, None)
    controle(d.view.bleu == vol[champ], "%s : %s réglé, en bleu : %s" % (objet, champ, d.view.bleu))
    dans(d, d._ouvrir, [i for i, p in enumerate(d.pages) if champ not in p[3]][0])
    controle(d.view.bleu == (), "%s : encore en bleu dans un autre onglet" % objet)
d = ouvrir(E["GARDE-CORPS:Barreaux"])
dans(d, d._ouvrir, [i for i, p in enumerate(d.pages) if "nb_lisses" in p[3]][0])
regler(d, "nb_lisses", 2)
controle(d.view.bleu == ("lisse",), "garde-corps : lisses réglées, en bleu : %s" % (d.view.bleu,))

# la vue elle-même (gdl_apercu), sans le dessin : pièces rangées par nom, bleu seulement s'il distingue une partie de l'objet
class Boite3(object):
    IsValid = True
    Diagonal = types.SimpleNamespace(Length=1.0)

    def Union(self, _b):
        pass


class Traits(list):
    Count = property(len)
    Add = list.append


class ListeDe(object):
    def __getitem__(self, _t):
        return Traits


vraies = dict((n, getattr(gdl_apercu, n)) for n in ("_posees", "_visibles", "_mis_bout_a_bout", "List", "rg", "rd", "sd"))
gdl_apercu._posees = lambda geo, c: [(types.SimpleNamespace(GetBoundingBox=lambda _e: None, nom=geo), [geo], None, c)]
gdl_apercu._visibles, gdl_apercu._mis_bout_a_bout, gdl_apercu.List = lambda r, xf, mini: r, lambda ms: [m.nom for m in ms], ListeDe()
gdl_apercu.rg = types.SimpleNamespace(BoundingBox=types.SimpleNamespace(Empty=Boite3()), Line=None)
gdl_apercu.rd = types.SimpleNamespace(DisplayMaterial=lambda c: c)
gdl_apercu.sd = types.SimpleNamespace(Color=types.SimpleNamespace(FromArgb=lambda *c: c))
v3 = gdl_apercu.ApercuPlein.__new__(gdl_apercu.ApercuPlein)
v3.boite, v3.prete, v3.reglees, rafraichies = Boite3(), True, frozenset(), []
v3.vue, v3._cadrer = types.SimpleNamespace(Refresh=lambda: rafraichies.append(1)), lambda: None
v3.set_geometry([("p1", (1, 1, 1), "poteau"), ("p2", (1, 1, 1), "poteau"), ("m", (1, 1, 1), "main_courante"), ("g", None, "guide")])
controle(sorted(map(repr, v3.pieces)) == sorted(map(repr, [(["p1", "p2"], (1, 1, 1), "poteau"), (["m"], (1, 1, 1), "main_courante")])), "aperçu : pièces %s" % v3.pieces)
controle(v3.traits.Count == 3 and v3.traits_de["poteau"] == ["p1", "p2"], "aperçu : traits par pièce")
for noms_, attendu in ((("poteau",), ["poteau"]), (("lisse",), []), (("poteau", "main_courante"), []), ((), [])):
    v3.souligner(noms_)
    controle(sorted(v3._bleues()) == attendu, "aperçu : %s réglé, en bleu %s" % (noms_, sorted(v3._bleues())))
v3.souligner(())
controle(len(rafraichies) == 4, "aperçu : redessiné %d fois" % len(rafraichies))
for n, x in vraies.items():
    setattr(gdl_apercu, n, x)

# ---- moulure : réglages sans effet repliés
MOUL = next(x for _o, c, x in fiches if c.startswith("MOULURE"))
d = ouvrir(MOUL)
controle(not d.rangs["pas"].Visible and d.rangs["retours"].Visible, "moulure à profil : pas de l'élément répété montré, ou retours cachés")
d = ouvrir(MOUL, {"forme": "element", "element": "bloc:X"})
controle(d.rangs["pas"].Visible and not d.rangs["retours"].Visible, "moulure, élément répété : pas caché, ou retours montrés")
d = ouvrir(MOUL, {"trace": {"ferme": True}})
controle(not d.rangs["motif_debut"].Visible and not d.rangs["motif_fin"].Visible and not d.rangs["retours"].Visible, "moulure sur un contour fermé : bouts montrés")

# ---- moulure : le motif principal se choisit avec les motifs d'angle, de début et de fin (0.5.3)
import gdl_moulure as GMO
ordre = [p.name for p in MOUL["tabs"][0][1]]
roles = [n for n in ordre if n in ("motif", "motif_angle", "motif_debut", "motif_fin")]
controle(roles == ["motif", "motif_angle", "motif_debut", "motif_fin"], "moulure : rôles dans l'ordre principal, angle, début, fin (%s)" % roles)
d = ouvrir(MOUL)
controle(all(d.rangs[n].Visible for n in roles), "moulure : un des quatre motifs n'est pas montré")
controle(d.values["motif"] == "gdl:" + d.values["forme"], "moulure : motif principal %r pour la forme %r" % (d.values["motif"], d.values["forme"]))
c = d.ctrl["motif"]
controle(type(c).__name__ == type(d.ctrl["motif_angle"]).__name__, "moulure : le motif principal n'a pas le même champ que le motif d'angle")
libelles = [lab for _g, lab, _a in dans(d, c._entrees)]
controle(sum(1 for lab in libelles if u"Corniche" in lab or u"Plinthe" in lab or u"Cimaise" in lab) == 12 and any(u"Profil dessiné" in lab for lab in libelles)
         and any(u"désigner" in lab for lab in libelles) and any(lab.endswith(u"Aucun (angles et bouts seuls)") for lab in libelles),
         "moulure : choix du motif principal %s" % libelles)
dans(d, c._choisir, "bloc:Perle")
dans(d, d._refresh, None, None)
controle(d.values["forme"] == GMO.ELEMENT and d.values["element"] == "bloc:Perle" and d.rangs["pas"].Visible and not d.rangs["retours"].Visible,
         "moulure : bloc choisi comme motif principal (%s, %s)" % (d.values.get("forme"), d.values.get("element")))
dans(d, c._choisir, "gdl:plinthe_droite")
dans(d, d._refresh, None, None)
controle(d.values["forme"] == "plinthe_droite" and not d.rangs["pas"].Visible, "moulure : retour à un profil prédéfini")
dans(d, c._choisir, "")
dans(d, d._refresh, None, None)
controle(d.values["motif"] == "" and d.values["forme"] == "plinthe_droite" and not d.rangs["retours"].Visible, "moulure : aucun motif principal")
dans(d, d._appliquer, {"echelle": 2.0}, "echelle")
dans(d, d._refresh, None, None)
controle(d.values["motif"] == "", "moulure : « Aucun » perdu au réglage suivant")
dans(d, d._appliquer, {"forme": "cimaise_tore"}, "forme")
dans(d, d._refresh, None, None)
controle(d.values["motif"] == "gdl:cimaise_tore", "moulure : forme choisie en images, motif principal resté à %r" % d.values["motif"])
dans(d, c._choisir, "selection:motif")
dans(d, d._refresh, None, None)
controle(d.values["forme"] == GMO.ELEMENT and d.values["element"] == "", "moulure : motif principal à désigner après OK")
# objets posés avant la 0.5.3 : pas de réglage « motif », un seul motif de bout
d = ouvrir(MOUL, {"forme": "plinthe_quart", "motif_bout": "bloc:Bout"})
controle(d.values["motif"] == "gdl:plinthe_quart" and d.values["forme"] == "plinthe_quart", "moulure ancienne : motif principal %r" % d.values["motif"])
controle(d.values["motif_debut"] == d.values["motif_fin"] == "bloc:Bout" and not d.values["motif_bout"], "moulure ancienne : motif de bout non repris au début et à la fin")
d = ouvrir(MOUL, {"forme": GMO.ELEMENT, "element": "bloc:Module"})
controle(d.values["motif"] == "bloc:Module", "moulure ancienne à élément répété : motif principal %r" % d.values["motif"])
vieux = {"forme": "plinthe_quart", "motif_bout": "bloc:Bout", "motif_angle": "bloc:Coin"}
controle(GMO.blocs_sources(vieux) == {"motif_angle": "bloc:Coin", "motif_debut": "bloc:Bout", "motif_fin": "bloc:Bout"}, "moulure ancienne : blocs suivis %s" % GMO.blocs_sources(vieux))
controle(GMO.blocs_sources({"forme": GMO.ELEMENT, "element": "bloc:M", "motif": ""}) == {}, "moulure sans motif principal : bloc répété encore suivi")
controle(GMO.accorder({"forme": "corniche_gorge", "motif": "gdl:corniche_doucine"})["motif"] == "gdl:corniche_gorge", "moulure : forme donnée par script")

# ---- « Mettre à jour depuis le bloc » : un document factice, la vraie mécanique (gdl_bloc_source), les vraies fenêtres
import json
import gdl_banquette as GQ
import gdl_bloc_source as BS
import gdl_garde_corps as GG
import gdl_moulure as GM_
import gdl_blocs_fenetre as BF

DESSIN = {"bloc:Module": "1|a|b", "bloc:Coin": "1|c|d"}        # empreinte des blocs du fichier


class Attributs(dict):
    def GetUserString(self, c):
        return self.get(c)


class Pose(object):
    def __init__(self, ident, ident_outil, valeurs, sources):
        self.Id = ident
        self.Attributes = Attributs({core.USER_ID: ident_outil, core.USER_PARAMS: json.dumps(valeurs), BS.CLE: BS.texte(BS.releve_sources(None, sources(valeurs)))})


class Objets(dict):
    def FindId(self, i):
        return self.get(i)

    def __iter__(self):
        return iter(list(self.values()))


def sources_banquette(v):
    return dict((r, v[r]) for r in GQ.roles_blocs_utiles(v))


def outil_factice(vrai, sources, change_id):
    """Le module branché sur gdl_bloc_source, sans sa géométrie : refait l'objet sous un autre identifiant, ou le même."""
    def refaire_blocs(doc, obj):
        v = json.loads(obj.Attributes.GetUserString(core.USER_PARAMS))
        n = Pose("neuf" if change_id else obj.Id, obj.Attributes.GetUserString(core.USER_ID), v, sources)
        del doc.Objects[obj.Id]
        doc.Objects[n.Id] = n
        return n.Id, ""
    m = types.ModuleType("factice")
    for n in ("ROLES", "ROLES_BLOCS", "NOM_OBJET", "MASCULIN", "LIBELLES_ROLES", "blocs_sources", "roles_blocs_utiles"):
        if hasattr(vrai, n):
            setattr(m, n, getattr(vrai, n))
    m.refaire_blocs = refaire_blocs
    return m


BS.empreinte = lambda doc, source: DESSIN.get(source, "")
import Rhino.DocObjects as _rdo
_rdo.InstanceObject = Pose
n_blocs = 0
for nom, s, v, vrai, sources, onglet in (
        ("banquette", E["BANQUETTE:Brasserie capitonnée"], {"motif": "bloc", "bloc_courant": "bloc:Module", "angle": "bloc", "bloc_angle": "bloc:Coin"}, GQ, sources_banquette, "Blocs du dessin"),
        ("garde-corps", GC, {"poteau_src": "bloc:Module"}, GG, GG.blocs_sources, "Éléments"),
        ("moulure", next(x for _o, c, x in fiches if c.startswith("MOULURE")), {"forme": GM_.ELEMENT, "element": "bloc:Module"}, GM_, GM_.blocs_sources, None)):
    DESSIN.update({"bloc:Module": "1|a|b", "bloc:Coin": "1|c|d"})
    module = outil_factice(vrai, sources, nom != "garde-corps")
    BS._generateur = lambda obj, m=module: m
    vals = dict(core.defaults_of(s["tabs"], s["general"]), **v)
    doc = types.SimpleNamespace(Objects=Objets(), Views=types.SimpleNamespace(Redraw=lambda: None))
    doc.Objects["pose"] = Pose("pose", s["id"], v, sources)

    def fenetre(oid="pose"):
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            b = BF.pour(doc, oid)
            f = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], vals, 100.0, "cm", s["constrain"], lambda v: [], None, H.pour(s), b)
        f.messages = sortie
        return f

    d = fenetre()
    n_blocs += 1
    parents = montres(d)[1]
    controle(id(d.bouton_blocs) in parents and id(d.dit_blocs) in parents, "%s : bouton des blocs hors de la fenêtre" % nom)
    rang = next(i for i, p in enumerate(d.pages) if id(d.bouton_blocs) in set(montres_dans(p[2])))
    controle(onglet is None or d.pages[rang][0] == onglet, "%s : bouton dans l'onglet %s" % (nom, d.pages[rang][0]))
    dans(d, d._ouvrir, rang)
    controle(visible(d, d.bouton_blocs, parents) and not d.bouton_blocs.Enabled and "Rien n'a changé" in d.dit_blocs.Text, "%s : bloc inchangé : %s" % (nom, d.dit_blocs.Text))
    # bloc retouché : bouton actif ; un clic refait l'objet posé, garde les réglages en cours, et le dit
    DESSIN["bloc:Module"] = "1|a|e"
    d = fenetre()
    controle(d.bouton_blocs.Enabled and "« Module »" in d.dit_blocs.Text and "« Coin »" not in d.dit_blocs.Text, "%s : bloc retouché : %s" % (nom, d.dit_blocs.Text))
    if nom == "banquette":
        dans(d, d._ouvrir, rang)
        etat_blocs = d
        regler(d, "hauteur_assise", 51.0)
    dans(d, d.bouton_blocs.Click, d.bouton_blocs, None)
    controle("refait" in d.dit_blocs.Text and not d.bouton_blocs.Enabled and d.blocs.refait, "%s : après le clic : %s" % (nom, d.dit_blocs.Text))
    controle(d.blocs.oid == ("pose" if nom == "garde-corps" else "neuf") and d.blocs.oid in doc.Objects, "%s : identifiant après la mise à jour" % nom)
    controle(nom != "banquette" or abs(d._collect()["hauteur_assise"] - 0.51) < 1e-6, "%s : réglage en cours perdu" % nom)
    # bloc supprimé du fichier : bouton gris, phrase, rien n'est touché
    DESSIN["bloc:Module"] = ""
    d = fenetre(d.blocs.oid)
    controle(d.ligne_blocs.Visible and not d.bouton_blocs.Enabled and "n'existe plus" in d.dit_blocs.Text, "%s : bloc disparu : %s" % (nom, d.dit_blocs.Text))
    if nom == "banquette":      # la fenêtre renonce aux blocs : la ligne s'en va avec eux
        regler(d, "motif", "uni" if "uni" in [x for x, _l in [q for q in d._params() if q.name == "motif"][0].options] else [x for x, _l in [q for q in d._params() if q.name == "motif"][0].options if x != "bloc"][0])
        regler(d, "angle", [x for x, _l in [q for q in d._params() if q.name == "angle"][0].options if x != "bloc"][0])
        controle(not d.ligne_blocs.Visible, "banquette : plus de bloc, bouton encore là")
    controle("Traceback" not in d.messages.getvalue(), "%s : %s" % (nom, d.messages.getvalue()[:300]))
    # objet sans bloc : pas de ligne ; objet pas encore posé, ou générateur non branché : pas de bouton du tout
    doc.Objects["sans"] = Pose("sans", s["id"], {}, lambda v: {})
    controle(not fenetre("sans").ligne_blocs.Visible, "%s : bouton sans bloc" % nom)
    controle(fenetre(None).ligne_blocs is None, "%s : bouton avant la pose" % nom)
    BS._generateur = lambda obj: None
    controle(fenetre("sans").ligne_blocs is None, "%s : bouton sans générateur branché" % nom)
    # la commande relit l'objet refait, « Changer de type… » aussi
    BS._generateur = lambda obj, m=module: m
    DESSIN["bloc:Module"] = "1|a|f"
    doc.Objects.clear()
    doc.Objects["pose"] = Pose("pose", s["id"], v, sources)
    DESSIN["bloc:Module"] = "1|a|g"
    vus, suivis = [], []
    garde = core.ask_options, core.remplacer_instance, core.sc.doc

    def demander(spec, base, doc_, type_label=None, blocs=None):
        blocs.refaire()
        return dict(base)

    choisir_type = types.SimpleNamespace(suivre=suivis.append)
    core.ask_options, core.remplacer_instance, core.sc.doc = demander, lambda obj, *a: vus.append(obj.Id), doc
    try:
        core.edit_object(dict(s, apres_options=None), "pose", choisir_type)
    finally:
        core.ask_options, core.remplacer_instance, core.sc.doc = garde
    attendu = "pose" if nom == "garde-corps" else "neuf"
    controle(vus == [attendu] and suivis == [attendu], "%s : objet relu après la mise à jour : %s, %s" % (nom, vus, suivis))

# ---- schémas des autres outils : chaque cote renvoie à un champ montré, à la même lettre, et suit sa valeur
import outils_habillage as OH
import gdl_mur_rideau as MR


def trame(v):
    """Une trame de mur-rideau droite, comme gdl_mur_rideau.grille : mur de 6 x 3 m."""
    m = float(v.get("marge") or 0) * 100
    pu, pv = [MR._modules(l, [100 * x for x in MR.suite(v.get(n))], m)[0] for l, n in ((600.0, "largeurs"), (300.0, "hauteurs"))]
    pu, pv = [p * 600 for p in pu], [p * 300 for p in pv]
    return {"ni": len(pu) - 1, "nj": len(pv) - 1, "marge": m, "cadre": [(m, m), (600 - m, m), (600 - m, 300 - m), (m, 300 - m)], "traverses": [((pu[0], y), (pu[-1], y)) for y in pv[1:-1]],
            "montants": [((x, pv[0]), (x, pv[-1])) for x in pu[1:-1]],
            "cellules": [(i, j, OH.rect(pu[i], pv[j], pu[i + 1], pv[j + 1])) for i in range(len(pu) - 1) for j in range(len(pv) - 1)]}


def apercu_mur(v):
    return []


apercu_mur.trame, apercu_mur.plane = trame, True
apercu_mur.constat = apercu_mur.allege = lambda v: "Surface plane."
MEUBLE = {"contour": {"pts": [[0, 0], [1.6, 0], [1.6, 0.7], [0, 0.7]], "forme": "polygone"}}
CP = MR.composants()
CP = CP if CP["Cadre"] and CP["Panneau"] else dict((n, ["x"]) for n in ("Cadre", "Panneau", "Porte", "Fenêtre"))
essais, n_cotes, outils = {}, 0, {}
for o, c, s in fiches:
    if o in ("BANQUETTE", "PIEDS", "CADRE", "CORNICHES", "CUISINE"):
        essais["%s %s" % (o, c)] = (s, MEUBLE if o == "PIEDS" else {})
# pieds de meuble avec des sièges autour du plateau : automatique, côté par côté, table ronde
SIEGE = "gdl:gen:Chaise bistrot"
ROND = {"contour": {"pts": [[0.6 * math.cos(math.pi * i / 30), 0.6 * math.sin(math.pi * i / 30)] for i in range(60)], "forme": "ronde"}}
s_pieds = [s for o, c, s in fiches if o == "PIEDS"][0]
essais["PIEDS sièges"] = (s_pieds, dict(MEUBLE, pied_assise=SIEGE))
essais["PIEDS sièges à la main"] = (s_pieds, dict(MEUBLE, pied_assise=SIEGE, pied_assise_mode="main", pied_assise_cote3=0))
essais["PIEDS sièges, table ronde"] = (s_pieds, dict(ROND, pied_assise=SIEGE, pied_assise_mode="main", pied_assise_nombre=5))
for n in ("Mur-rideau", "Boiseries"):
    essais[n] = (MR.options_spec(CP, apercu_mur, None, None if n == "Mur-rideau" else n if n in MR.PRESETS else list(MR.PRESETS)[0]), {})
for nom, (s, v) in sorted(essais.items()):
    d = ouvrir(s, dict(s.get("valeurs_initiales") or {}, **v))
    outils.setdefault(nom.split()[0], []).append(d)
    controle(d.schema is not None, "%s : pas de schéma" % nom)
    for i in range(len(d.pages)):
        dans(d, d._ouvrir, i)
        if d.pages[i][0] not in d.habits["schemas"]:
            controle(not d.schema.Visible, "%s, %s : schéma d'un autre onglet" % (nom, d.pages[i][0]))
            continue
        controle(d.schema.Visible and d.schema.dessin, "%s, %s : schéma vide" % (nom, d.pages[i][0]))
        cotes = [p for p in d.schema.dessin if p[0] == "c"]
        for p in d.schema.dessin:
            for x, y in (p[1] if p[0] != "c" else [H.centre_cote(p)]):
                b = 9 if p[0] == "c" else 0       # la pastille entière
                controle(b - 1 <= x <= d.O.LARGEUR + 1 - b and b - 1 <= y <= d.schema.haut + 1 - b, "%s, %s : %s hors du cadre" % (nom, d.pages[i][0], p[:3]))
        for c in cotes:
            n_cotes += 1
            controle(d.habits["lettres"].get(c[1]) == c[2], "%s : %s, lettres différentes" % (nom, c[1]))
            controle(c[1] in d.pages[i][3] and c[1] not in d.sans or c[1] in d.lettres and c[1] not in d.sans, "%s, %s : cote de %s, champ absent ou replié" % (nom, d.pages[i][0], c[1]))
            if isinstance(d.values.get(c[1]), float):
                avant = list(d.schema.dessin)
                v0 = d.values[c[1]]
                regler(d, c[1], round(v0 * 100 * 0.8, 1))
                controle(d.schema.dessin != avant, "%s : le schéma ne suit pas %s" % (nom, c[1]))
                regler(d, c[1], v0 * 100)
    dans(d, d._ouvrir, 0)
    controle("habillage" not in d.messages.getvalue(), "%s : %s" % (nom, d.messages.getvalue()[:200]))
d = ouvrir(MR.options_spec(CP, apercu_mur, None), {"rythme_u": "aleatoire", "tirage_u": 4})
dans(d, d.ctrl["autre_tirage_u"].bouton.Click, d.ctrl["autre_tirage_u"].bouton, None)
controle(d.values["tirage_u"] == 5 and d.ctrl["tirage_u"].Value == 5, "mur-rideau : « Un autre tirage » ne change pas le tirage")
controle("autre_tirage_u" not in d.sans, "mur-rideau : bouton du tirage caché avec un rythme aléatoire")
regler(d, "largeur", 7.0)
controle(d.values["tirage_u"] == 5, "mur-rideau : le tirage change avec un autre réglage")
controle(n_cotes > 100, "schémas des outils : %d cotes seulement" % n_cotes)
# onglet « Assises » : autant de sièges dessinés que demandé, réglages sans effet repliés
for nom, combien, replies, montres in (("PIEDS sièges", 6, ("pied_assise_cote1", "pied_assise_nombre", "pied_assise_tirage"), ("pied_assise_place", "pied_assise_bouts")),
                                       ("PIEDS sièges à la main", 4, ("pied_assise_bouts", "pied_assise_cote5", "pied_assise_nombre"), ("pied_assise_cote1", "pied_assise_cote4")),
                                       ("PIEDS sièges, table ronde", 5, ("pied_assise_cote1", "pied_assise_bouts", "pied_assise_place"), ("pied_assise_nombre", "pied_assise_depart"))):
    d = [x for x in outils["PIEDS"] if x.values.get("pied_assise") and (x.values.get("pied_assise_mode"), len(x.values["contour"]["pts"])) ==
         {"PIEDS sièges": ("auto", 4), "PIEDS sièges à la main": ("main", 4), "PIEDS sièges, table ronde": ("main", 60)}[nom]][0]
    i = [p[0] for p in d.pages].index("Assises")
    dans(d, d._ouvrir, i)
    sieges = [p for p in d.schema.dessin if p[0] == "f" and p[2] in ("el1", "el2")]
    controle(len(sieges) == combien, "%s : %d sièges dessinés, attendu %d" % (nom, len(sieges), combien))
    controle(all(n in d.sans for n in replies), "%s : réglages sans effet montrés %s" % (nom, [n for n in replies if n not in d.sans]))
    controle(not any(n in d.sans for n in montres), "%s : réglages utiles repliés %s" % (nom, [n for n in montres if n in d.sans]))
    dans(d, d._ouvrir, 0)
d = [x for x in outils["PIEDS"] if not x.values.get("pied_assise")][0]
import gdl_pieds as GP_
controle(all(p.name in d.sans for p in GP_.parametres_assises() if p.name != "pied_assise"), "PIEDS sans siège : réglages des assises montrés")

# ---- parterre : le plan dessiné est celui qui est posé, chaque cote mesure son réglage, le compteur suit
import gdl_parterre as GR
import parterre_plan as PP
GR._definition = lambda doc, src: Boite(*(GR.taille(None, src) or (0.5, 0.5, 0.9)))
GR.rg = Geo()
Geo.PolylineCurve = staticmethod(lambda pts: "contour")
GR.R.reference = lambda *a: ("bloc", (0, 0, 0), "bloc")
GR._simplifies = lambda ss, h: ("simple", len(ss))
SALLE_P = {"salle": [[0, 0, 0], [14, 0, 0], [14, 16, 0], [0, 16, 0]], "trous": [], "poteaux": [[[4, 8, 0], [4.4, 8, 0], [4.4, 8.4, 0], [4, 8.4, 0]]]}
DROITE = [[4, 1.5, 0], [10, 1.5, 0]]
BOMBEE = [[7 + 4 * math.sin(math.radians(a)), -2.4 + 4 * math.cos(math.radians(a)), 0] for a in range(-50, 51, 5)]
fiche_p = GR.spec()
for scene_, reg in ((DROITE, {}), (BOMBEE, {"forme": "arc", "quinconce": 1, "transversales": 1}), (BOMBEE, {"forme": "parallele", "centrales": 2}),
                    (DROITE, {"siege": "", "transversales": 2, "pmr_place": "transversale", "laterales": "gauche"})):
    d = ouvrir(fiche_p, dict(SALLE_P, scene=scene_, **reg), apercu=fiche_p["apercu"])
    n_plans += 1
    nom, pl, plan = "parterre %s" % sorted(reg), GR._dernier["calcul"], GR._dernier["plan"]
    controle(pl and len(plan["elements"]) == len(pl["sieges"]) + len(pl["pmr"]) > 60, "%s : plan de %d places" % (nom, len(plan["elements"]) if plan else 0))
    cotes_justes(d, nom, plan, d.values)
    attendues = set(["recul", "entre_rangs", "entraxe", "centrale", "laterale", "fond", "pmr_largeur", "pmr_profondeur", "largeur", "profondeur"]) | (set(["transversale"]) if reg.get("transversales") else set())
    controle(set(c[0] for c in plan["cotes"]) == attendues, "%s : cotes %s" % (nom, sorted(attendues ^ set(c[0] for c in plan["cotes"]))))
    controle(d.bandeau.verdict.c["titre"] == PP.compte(pl), "%s : compteur « %s »" % (nom, d.bandeau.verdict.c["titre"]))
    controle([x for x in d.schema.dessin if x[3] == "scene"] and [x for x in d.schema.dessin if x[3] == "centrale"], "%s : scène ou allée absente du plan" % nom)
    m = [l for l in d.messages.getvalue().splitlines() if l.startswith(("habillage", "fenêtre"))]
    controle(not m, "%s : %s" % (nom, m[:2]))
    plans["parterre%d" % len([k_ for k_ in plans if k_.startswith("parterre")])] = d
d = ouvrir(fiche_p, dict(SALLE_P, scene=DROITE), apercu=fiche_p["apercu"])
n0 = len(GR._dernier["calcul"]["sieges"])
controle(d.bandeau.verdict.c["etat"] == H.OK, "parterre de départ : %s" % d.bandeau.verdict.c)
controle("largeur" in d.sans and "rayon" in d.sans and "nb_pmr" in d.sans, "parterre : réglages sans effet montrés")
regler(d, "recul", 500.0)
controle(len(GR._dernier["calcul"]["sieges"]) < n0, "parterre : le recul n'enlève rien")
regler(d, "recul", 200.0)
regler(d, "centrale", 100.0)
controle("1,20 m" in phrase(d, "centrale") and d.bandeau.verdict.c["etat"] == H.FAUTE, "allée de 1 m vers une place PMR : « %s »" % phrase(d, "centrale"))
regler(d, "centrale", 140.0)
regler(d, "pmr_nombre", "choisi")
regler(d, "nb_pmr", 1)
controle("il en faut" in phrase(d, "nb_pmr") and len(GR._dernier["calcul"]["pmr"]) == 1, "une seule place PMR : « %s »" % phrase(d, "nb_pmr"))
plans["parterre_faute"] = d
v0 = GR.contraindre(dict(core.defaults_of(fiche_p["tabs"], [])))
v1 = GR.contraindre(dict(v0, siege="gdl:parterre:fixe"), "siege")
controle(abs((v1["entre_rangs"] - v1["profondeur"]) - (v0["entre_rangs"] - v0["profondeur"])) < 1e-6 and v1["entraxe"] > v1["largeur"], "autre siège : le passage entre rangs change")
controle(GR.contraindre(dict(v1)) == v1, "parterre : contraindre n'est pas stable")
controle(GR._textes(dict(v0, scene=DROITE, **SALLE_P))["Places"] == str(n0 + int(GR._textes(dict(v0, scene=DROITE, **SALLE_P))["Places PMR"])), "parterre : places rangées sur l'objet")
controle(len(GR.build(dict(v0, scene=DROITE, **SALLE_P))) == len(GR._dernier["plan"]["elements"]), "parterre : pose et plan ne comptent pas pareil")

# ---- rideau de tissu : bilan sous l'aperçu, coupe des plis et élévation, tissu qui apporte ses plis, refus dit
import gdl_rideau_tissu as GT
GT._maillage = lambda q: q.partie
GT.mt.plaquer_tout = lambda l: l
fiche_r = GT.spec()
PAN = {"ligne": [[0, 0], [1.8, 0]], "contours": [[[0, 0], [1.8, 0.4], [1.8, 2.5], [0, 2.5]]], "sol": [[0, 0]]}
d = ouvrir(fiche_r, dict(PAN), apercu=fiche_r["apercu"])
controle(d.bandeau.verdict.c["etat"] == H.OK and "affleure" in d.bandeau.verdict.c["titre"], "rideau de départ : %s" % d.bandeau.verdict.c)
plans["rideau0"] = d
regler(d, "tissu", "velours")
controle(abs(d.values["profondeur"] - 0.13) < 1e-6 if d.values.get("tissu") == "velours" else True, "rideau : le velours n'apporte pas ses plis")
regler(d, "tete", "oeillets")
regler(d, "tringle", "rail")
controle(d._collect()["tete"] == "vague", "rideau : un rail ne traverse pas des œillets (%s)" % d._collect()["tete"])
dans(d, d._ouvrir, 1)
regler(d, "allonge", 20.0)
controle("traîne" in d.bandeau.verdict.c["titre"] and [x for x in d.schema.dessin if x[0] == "c" and x[1] == "allonge"], "rideau allongé : %s" % d.bandeau.verdict.c["titre"])
controle("cote" in d.sans and "diametre" in d.sans, "rideau : réglages sans effet montrés")
m = [l for l in d.messages.getvalue().splitlines() if l.startswith(("habillage", "fenêtre"))]
controle(not m, "rideau : %s" % m[:2])
plans["rideau1"] = d
d = ouvrir(fiche_r, dict(PAN, sol=[[0, 2.6]]), apercu=fiche_r["apercu"])
controle(d.bandeau.verdict.c["etat"] == H.IMPOSSIBLE and "sol" in d.bandeau.verdict.c["texte"], "sol trop haut : %s" % d.bandeau.verdict.c)

# outil Fenêtre : le bouton « Retourner » du plan, cliqué
import gdl_fenetre_courbe as FC
import fenetre_plan as FP


class Clic(object):
    def __init__(self, x, y):
        self.Location = type("P", (), {"X": x, "Y": y})()


def fenetre(vals, retourner=False):
    d = ouvrir(FC.spec(), dict({"mur": 0.3, "guide": "", "contour": ""}, **vals))
    c = d.ctrl["retourne"]
    if retourner:
        x, y, l, h = c.BOUTON
        dans(d, c._clic, c, Clic(x + l / 2, y + h / 2))
        dans(d, d._apply_constrain)
    return d


for guide in ("", "arc 6"):
    d = fenetre({"forme": "rectangle", "l": 1.8, "decoupage": "grille", "vantaux": 3, "montants_fixes": True, "guide": guide, "choix": {"0.0": FP.OSCILLO_G}})
    c, avant = d.ctrl["retourne"], dict(d.values)
    dans(d, c._clic, c, Clic(20, 60))
    controle(not c.retourne, "Retourner : un clic à côté du bouton agit")
    d = fenetre(avant, True)
    c = d.ctrl["retourne"]
    controle(d.values["retourne"] is True and d.values["choix"] == {"2.0": FP.OSCILLO_D}, "Retourner : %s %s" % (d.values["retourne"], d.values["choix"]))
    controle(d.ctrl["choix"].choix == d.values["choix"] and [q["retenu"] for q in d.ctrl["choix"].w["compartiments"]][2] == FP.OSCILLO_D, "Retourner : l'élévation n'a pas suivi")
    controle(d.values["retrait"] == avant["retrait"] and min(q[1] for r, L in c.plan["pieces"] if r == "poignee" for q in L) > -avant["retrait"], "Retourner : poignée ou retrait")
    d = fenetre(dict(d.values, retourne=True), True)
    controle(d.values["retourne"] is False and d.values["choix"] == avant["choix"], "Retourner deux fois : %s" % d.values["choix"])

# matières, embrasure, encadrement, imposte et allège vitrées
def cotes_de(d):
    return dict((p[1], p) for p in d.schema.dessin if p[0] == "c") if d.schema.Visible else {}


def rang_onglet(d, titre):
    return [i for i, p in enumerate(d.pages) if p[0] == titre][0]


TOUT = {"angle_int": 30.0, "angle_ext": 15.0, "encadrement": "deux", "enc_place": "dans", "imposte": 0.4, "allege_vitree": 0.3, "mat_paroi_int": "enduit", "mat_paroi_ext": "pierre", "mat_cadre": "chene",
        "mat_dehors": "libre", "mat_encadrement": "noyer"}
d = fenetre({})
i = rang_onglet(d, u"Matières")
dans(d, d._ouvrir, i)
vus = set(n for n in d.pages[i][3] if d.rangs[n].Visible)
controle(set(("mat_cadre", "mat_dehors", "mat_paroi_int", "mat_paroi_ext")) <= vus and not vus & set(("mat_encadrement", "coul_cadre", "coul_parois")), "Fenêtre, matières montrées : %s" % sorted(vus))
for n in sorted(FC.TEINTES):
    d = fenetre({"encadrement": "deux", "enc_place": "autour"})
    c = d.ctrl[n]
    for j, (code, lab, _rgb) in enumerate(FC.MATIERES[n]):
        famille = "teinte" if code == "libre" else code          # « libre » n'est plus proposé : « Teinte libre… » le remplace
        dans(d, setattr, c.liste, "SelectedIndex", [q[0] for q in c.choix].index(famille))
        vals = dans(d, d._apply_constrain)
        controle(c.famille(vals[n]) == famille, "Fenêtre, %s : « %s » choisi, %r" % (n, lab, vals[n]))
        dans(d, d._refresh, None, None)
        controle(c.reglage.Visible == (code == "libre"), "Fenêtre, %s : teinte libre montrée à tort, ou cachée" % n)
        controle(FC.TEINTES[n] in d.sans, "Fenêtre, %s : l'ancien réglage de couleur se montre" % n)
for forme, _lab in FC.F.FORMES:
    for guide in ("", "arc 6"):
        for tourne in (False, True):
            nom = "Fenêtre %s %s %s" % (forme, guide, tourne)
            d = fenetre(dict(TOUT, forme=forme, guide=guide), tourne)
            controle(d.values["allege_vitree"] == 0.3 and d.values["imposte"] == 0.4, nom + " : imposte ou allège perdue")
            dans(d, d._ouvrir, rang_onglet(d, u"Dimensions"))
            dans(d, d._refresh, None, None)
            q = cotes_de(d)
            controle(set(("imposte", "allege_vitree", "allege", "h" if forme not in FC.F.RONDES else "l")) <= set(q), nom + " : cotes %s" % sorted(q))
            if set(("imposte", "allege")) <= set(q):
                l = dict((n, math.hypot(p[3] - p[5], p[4] - p[6])) for n, p in q.items())
                controle(abs(l["imposte"] / l["allege"] - 0.4 / 0.9) < 1e-3 and abs(l["allege_vitree"] / l["allege"] - 0.3 / 0.9) < 1e-3, nom + " : cotes fausses")
            dans(d, d._ouvrir, rang_onglet(d, u"Autour"))
            dans(d, d._refresh, None, None)
            q = cotes_de(d)
            controle(set(("angle_int", "angle_ext", "enc_largeur", "enc_saillie")) <= set(q), nom + " : cotes autour %s" % sorted(q))
            if set(("angle_int", "angle_ext")) <= set(q):               # l'intérieur est du côté de la courbe (en haut) quand la fenêtre est retournée
                controle((q["angle_int"][4] < q["angle_ext"][4]) == tourne, nom + " : embrasures du mauvais côté")
            controle("habillage" not in d.messages.getvalue(), nom + " : " + d.messages.getvalue()[:200])
for place in ("dans", "autour"):                    # l'encadrement dans la baie habille le trou de son côté : la matière des parois n'y sert plus
    for cote in ("int", "ext", "deux"):
        d = fenetre({"encadrement": cote, "enc_place": place})
        caches = set(n for n in ("mat_paroi_int", "mat_paroi_ext") if n in d.sans)
        controle(caches == (set("mat_paroi_" + c for c in ("int", "ext") if cote in (c, "deux")) if place == "dans" else set()), "Fenêtre, encadrement %s %s : parois cachées %s" % (place, cote, sorted(caches)))
        controle("enc_place" not in d.sans, "Fenêtre : place de l'encadrement cachée")
        dans(d, d._ouvrir, rang_onglet(d, u"Autour"))
        dans(d, d._refresh, None, None)
        q = cotes_de(d)
        controle(set(("enc_largeur", "enc_saillie")) <= set(q), "Fenêtre, encadrement %s %s : cotes %s" % (place, cote, sorted(q)))
        if place == "dans" and set(("enc_largeur", "enc_saillie")) <= set(q):
            l = dict((n, math.hypot(p[3] - p[5], p[4] - p[6])) for n, p in q.items())
            controle(abs(l["enc_largeur"] / l["enc_saillie"] - 4.0) < 0.02, "Fenêtre, encadrement dans la baie %s : cotes fausses %s" % (cote, l))
controle("enc_place" in fenetre({}).sans, "Fenêtre sans encadrement : sa place est demandée")
d = fenetre({"allege": 0.5})
regler(d, "allege_vitree", 80.0)
dans(d, d._refresh, None, None)
controle(abs(d.values["allege_vitree"] - 0.5) < 1e-6 and d.values["au_sol"] and "bavette" in d.sans, "Fenêtre : l'allège vitrée passe sous le pied du mur, ou la bavette reste")
regler(d, "imposte", 10.0)
dans(d, d._refresh, None, None)
controle(phrase(d, "imposte"), "Fenêtre : imposte trop basse, rien sous son champ")
CREUX = FC.C.coder(FC.C.orienter(dict(__import__("test_fenetre_courbe").COURBES)[u"contour à creux"]))
d = fenetre({"forme": "courbe", "contour": CREUX})
dans(d, d._ouvrir, rang_onglet(d, u"Dimensions"))
dans(d, d._refresh, None, None)
controle(d.ctrl["imposte"].Enabled is not False and d.ctrl["allege_vitree"].Enabled is False and phrase(d, "allege_vitree"), "Fenêtre : allège impossible, ni grisée ni expliquée")

# petits bois : un onglet, son schéma, ce qui est caché quand cela ne sert pas, la pièce réglée en bleu
d = fenetre({})
dans(d, d._ouvrir, rang_onglet(d, u"Petits bois"))
controle(set(("petit_bois", "rangs_suite", "imposte_rangs", "allege_colonnes")) <= set(d.sans) and not set(("colonnes", "rangs", "placement")) & set(d.sans), "Petits bois, aucun : %s" % sorted(d.sans))
regler(d, "rangs", 3)
dans(d, d._refresh, None, None)
controle("petit_bois" not in d.sans and set(("rangs", "colonnes", "petit_bois")) <= set(cotes_de(d)), "Petits bois, 1 x 3 : cotes %s" % sorted(cotes_de(d)))
controle(sum(1 for p in d.ctrl["choix"].w["pieces"] if p["role"] == "petit_bois") == 8, "Petits bois : l'élévation n'a pas suivi")
regler(d, "placement", "suite")
dans(d, d._apply_constrain)
dans(d, d._refresh, None, None)
controle(d.values["rangs_suite"] == u"1 ; 1 ; 1" and "rangs" in d.sans and "rangs_suite" not in d.sans and "rangs_suite" in cotes_de(d), "Petits bois, à la suite : %r, cachés %s" % (d.values["rangs_suite"], sorted(d.sans)))
dans(d, d._viser, "petit_bois")
controle(d.view.bleu == ("petit_bois",), "Petits bois : pièce en bleu %s" % (d.view.bleu,))
for forme, _lab in FC.F.FORMES:
    for vals in ({}, {"guide": "arc 6"}, {"imposte": 0.4, "allege_vitree": 0.3, "imposte_colonnes": 3, "allege_rangs": 2}, {"decoupage": "fixe", "retourne": True}):
        d = fenetre(dict({"forme": forme, "colonnes": 2, "rangs": 3}, **vals))
        dans(d, d._ouvrir, rang_onglet(d, u"Petits bois"))
        dans(d, d._refresh, None, None)
        nom = "Petits bois, %s %s" % (forme, sorted(vals))
        controle("habillage" not in d.messages.getvalue(), nom + " : " + d.messages.getvalue()[:200])
        controle(set(("colonnes", "rangs", "petit_bois")) <= set(cotes_de(d)), nom + " : cotes %s" % sorted(cotes_de(d)))
        controle(("imposte_rangs" in d.sans) == ("imposte" not in vals), nom + " : réglages de l'imposte")

# chaque repère des schémas de la fenêtre tient en entier dans le cadre, sans toucher son voisin : formes, proportions, imposte, allège, guillotine
SCH = {t: f for t, f in d.habits["schemas"].items() if t != u"Autour"}
REGLAGES = ({"colonnes": 2, "rangs": 3}, {"rangs": 4}, {"colonnes": 4, "placement": "suite", "rangs_suite": "2 ; 1"}, {"colonnes": 2, "petit_bois": 0.06, "encadrement": "deux"},
            {"decoupage": "aucun", "choix": {"0.0": FP.GUILLOTINE}, "ouverture": 100.0})
n_reperes = 0
CAS = [(forme, taille, panneaux) for forme, _lab in FC.F.FORMES for taille in (None, (0.7, 2.4), (2.4, 0.9)) for panneaux in ((0.0, 0.0), (0.4, 0.0), (0.0, 0.4), (0.9, 0.7))]
for rang, (forme, taille, (imp, al)) in enumerate(CAS):           # les réglages alternent : tous les croiser prendrait cinq minutes
    vals = REGLAGES[rang % 5]
    v = dict(FC.M.DEFAUTS, forme=forme, allege=0.9, imposte=imp, allege_vitree=al, **vals)
    v.update(dict(zip("lh", taille or FC.M.TAILLES[forme])))
    for t, f in SCH.items():
        try:
            dessin = f(v, d.O.LARGEUR, d.schema.haut)
        except FP.Refus:
            continue
        P = [(p[2], H.centre_cote(p)) for p in dessin if p[0] == "c"]
        n_reperes += len(P)
        nom = "%s, %s %s, imposte %s, allège %s, %s" % (t, forme, taille, imp, al, sorted(vals))
        for a, (x, y) in P:
            controle(d.O.RAYON <= x <= d.O.LARGEUR - d.O.RAYON and d.O.RAYON <= y <= d.schema.haut - d.O.RAYON, "%s : repère %s coupé" % (nom, a))
        for i, (a, p) in enumerate(P):
            for b, q in P[i + 1:]:
                controle(math.hypot(p[0] - q[0], p[1] - q[1]) >= 2 * d.O.RAYON - 1, "%s : repères %s et %s l'un sur l'autre" % (nom, a, b))
controle(n_reperes > 350, "schémas de la fenêtre : %d repères seulement" % n_reperes)

# guillotine : ses réglages n'apparaissent qu'avec elle, choisie dans l'élévation
d = fenetre({"decoupage": "aucun", "l": 1.0, "h": 1.8})
controle(set(("ouverture", "rencontre", "deux_chassis")) <= set(d.sans) and not d.schema.Visible, "Guillotine : réglages montrés sans elle")
c = d.ctrl["choix"]
q = c.sous(c.LARGE / 2, c.HAUT / 2)
controle([e[2] for e in c.entrees(q) if e[0] == FP.GUILLOTINE] == [True], "Guillotine : absente ou grisée dans le menu d'un rectangle")
dans(d, c.choisir, q["cle"], FP.GUILLOTINE)
dans(d, d._apply_constrain)
dans(d, d._ouvrir, rang_onglet(d, u"Ouvrants"))
dans(d, d._refresh, None, None)
controle(d.values["choix"] == {"0.0": FP.GUILLOTINE} and not set(("ouverture", "rencontre", "deux_chassis")) & set(d.sans), "Guillotine : réglages cachés %s" % sorted(d.sans))
controle(set(("ouverture", "rencontre")) <= set(cotes_de(d)), "Guillotine : cotes %s" % sorted(cotes_de(d)))
regler(d, "ouverture", 50.0)
dans(d, d._refresh, None, None)
controle(d.ctrl["choix"].w["compartiments"][0]["guillotine"]["monte"] > 0.3, "Guillotine : l'élévation n'a pas suivi l'ouverture")
dans(d, d._viser, "ouverture")
controle(d.view.bleu == ("ouvrant",), "Guillotine : pièce en bleu %s" % (d.view.bleu,))
controle(u"uillotine" in d.bandeau.verdict.c["texte"], "Guillotine : verdict %s" % d.bandeau.verdict.c["texte"])
for forme, _lab in FC.F.FORMES:
    for vals in ({}, {"guide": "arc 6"}, {"imposte": 0.4, "allege_vitree": 0.3, "encadrement": "deux"}, {"retourne": True, "ouverture": 100.0}):
        d = fenetre(dict({"forme": forme, "h": 1.0 if forme == "rond" else 1.8, "l": 1.0, "decoupage": "aucun", "choix": {"0.0": FP.GUILLOTINE}, "colonnes": 2}, **vals))
        dans(d, d._refresh, None, None)
        nom = "Guillotine, %s %s" % (forme, sorted(vals))
        controle("habillage" not in d.messages.getvalue(), nom + " : " + d.messages.getvalue()[:200])
        possible = forme in ("rectangle", "cintre", "anse")
        q = d.ctrl["choix"].w["compartiments"][0]
        controle((q["retenu"] == FP.GUILLOTINE) == possible, nom + " : " + q["retenu"])
        controle(possible == ("ouverture" not in d.sans), nom + " : réglages")
        controle(("deux_chassis" in d.sans) == (forme != "rectangle"), nom + " : deux châssis proposés sous un cintre, ou cachés")
        controle(possible or [e for e in d.ctrl["choix"].entrees(q) if e[0] == FP.GUILLOTINE and not e[2] and "il faut" in e[1]], nom + " : ni grisée ni expliquée")

# Tapis : l'onglet « Motif » de chaque motif réglable, son schéma, ce qui est masqué
for m in ("damier", "rayures", "losanges", "chevrons", "cercles", "filets"):
    d = ouvrir(E["TAPIS:" + m], None)
    dans(d, d._ouvrir, rang_onglet(d, u"Motif"))
    dans(d, d._refresh, None, None)
    q = cotes_de(d)
    controle("habillage" not in d.messages.getvalue(), "Tapis, %s : %s" % (m, d.messages.getvalue()[:300]))
    controle(("marge" if m == "filets" else "largeurs") in q, "Tapis, %s : schéma sans sa cote, %s" % (m, sorted(q)))
    controle("KeyError" not in d.messages.getvalue(), "Tapis : onglet sans icône")
    import gdl_tapis
    import tapis_habillage
    controle(all(ic in H.ICONES for _t, ic, _g in tapis_habillage.habiller(E["TAPIS:" + m], gdl_tapis)["onglets"]), "Tapis : icône d'onglet inconnue")
    controle(("filets" in d.sans) == (m != "filets") and ("pente" in d.sans) == (m != "chevrons") and "proportions_u" in d.sans, "Tapis, %s : réglages sans effet encore montrés" % m)
d = ouvrir(E["TAPIS:damier"], None)
regler(d, "rythme_u", "proportions")
dans(d, d._refresh, None, None)
controle("proportions_u" not in d.sans and "coul_3" in d.sans, "Tapis : proportions masquées, ou laine C montrée sans servir")
regler(d, "alternance_suite", "A, B, C")
dans(d, d._refresh, None, None)
controle("coul_3" not in d.sans, "Tapis : la troisième laine reste masquée")

controle("aide_courbe" in ouvrir(E["GARDE-CORPS:fer_coeurs"], None).sans and "aide_courbe" not in ouvrir(E["GARDE-CORPS:Panneaux"], None).sans, "Garde-corps : la phrase sur le verre cintré ne parle pas de ferronnerie")

if "--page" in sys.argv:
    dossier = sys.argv[sys.argv.index("--page") + 1]

    def etat(s, onglet=0, vals=None, viser=None, regles=(), type_=None):
        d = ouvrir(s, vals, type_=type_)
        for n, v in regles:
            regler(d, n, v)
        dans(d, d._ouvrir, onglet)
        if viser:
            dans(d, d._viser, viser)
        return d
    P = {
        "garde-corps": [(etat(GC, 0, viser="espacement", regles=[("espacement", 16.0)]), "Barreaux trop écartés"), (etat(GC, 1), "Éléments"),
                        (etat(E["GARDE-CORPS:Panneaux"], 0, viser="panneau_bas"), "Panneaux"), (etat(E["GARDE-CORPS:Lisses"], 0), "Lisses")],
        "escalier": [(etat(QB, 0, viser="giron", regles=[("structure", "algerienne"), ("giron", 25.0)]), "Giron trop court"), (etat(QB, 0, viser="largeur", regles=[("largeur", 110.0)]), "Trop étroit"), (etat(QB, 1), "Tournant"), (etat(QB, 2), "Construction"),
                     (etat(QB, 3, regles=[("limon", "jour"), ("rampe", "jour")]), "Rampe"), (etat(QB, 4), "Règlement"),
                     (etat(E["MAIN:GDL_Escalier|demi"], 1), "Demi-tour, tournant"), (etat(E["MAIN:GDL_Escalier|courbe"], 0, TRACE["MAIN:GDL_Escalier|courbe"]), "Sur courbe"),
                     (etat(E["MAIN:GDL_Escalier|tremie"], 1, TRACE["MAIN:GDL_Escalier|tremie"]), "Trémie")],
        "autres": [(etat(E["PIEDS:fuseau"]), "Pieds"), (etat(E["MOULURE:corniche_doucine"], type_="Moulure"), "Moulure, objet posé"), (etat(E["VEGETATION:chene"]), "Végétation"),
                   (etat(E["MUR-RIDEAU:Mur-rideau"]), "Mur-rideau"), (etat(E["CADRE:Baguette chêne"]), "Cadre"), (etat(E["CUISINE:Complète"]), "Cuisine"),
                   (etat(E["MOBILIER2:chaise_coque"]), "Meuble"), (etat(E["BANQUETTE:Brasserie capitonnée"]), "Banquette")]}
    P["tapis"] = [(etat(E["TAPIS:" + m], rang_onglet(ouvrir(E["TAPIS:" + m], None), u"Motif"), regles=r), m) for m, r in (
        ("damier", [("rythme_u", "progressif"), ("decalage_v", 0.5)]), ("rayures", []), ("losanges", []), ("chevrons", []), ("cercles", []), ("filets", []))] + [(etat(E["TAPIS:damier"], 0), "Tapis, dimensions")]
    HO = dict(facades="lisse", hauts=0, plafond=2.6)
    rang = [i for i, p in enumerate(etat(E["CUISINE:Complète"]).pages) if p[0] == "Électroménager"][0]
    P["hottes"] = [(etat(E["CUISINE:Complète"], rang, dict(HO, hotte_mur=m)), m) for m in ("voile", "coffre", "tablette", "plan", "origine")]
    P["hottes"].append((etat(E["CUISINE:Complète"], rang, dict(HO, ilot=1, hotte_ilot="coupole")), "coupole"))
    import ilots_essai
    fo = lambda n, **v: dict(v, contour=ilots_essai.FORMES[n])
    P["ilot"] = [(etat(E["CUISINE:Îlot"], o, v), n) for o, v, n in (
        (0, fo("haricot", sur_ilot="deux"), "Haricot"), (0, fo("S", sur_ilot="deux"), "S, courbe ouverte"), (0, fo("pointe", sur_ilot="deux"), "Pointe : un avis"),
        (0, fo("L", repas="bouts"), "L, repas aux bouts"), (0, fo("droite", largeur_ilot=0.4, assises=0.0, repas="aucun"), "Trop étroit"),
        (1, fo("cercle"), "Façades"), (2, fo("cercle"), "Plan"), (3, fo("cercle", hotte_ilot="coupole"), "Hotte"), (4, fo("cercle"), "Dimensions"))]
    P["mur-rideau"] = [(etat(MR.options_spec(CP, apercu_mur, None), o, v), n) for o, v, n in (
        (0, {"hauteurs": "100"}, "Trame"), (0, {"hauteurs": "100", "rythme_u": "aleatoire", "alternance": "u", "panneau_b_src": "plein", "decalage_u": -1.0}, "Tout déplié"),
        (2, {}, "Finitions"), (2, {"matiere_cadres": "libre", "alternance": "u", "panneau_b_src": "plein"}, "Finitions, couleur libre et panneau B plein"))]
    P["dispositions"] = [(plans[n], n) for n in ("tables", "cadres", "contour", "luminaires", "vegetation", "salons", "massif", "alignement")]
    P["mobilier"] = [(plans[n], n) for n in ("table_rect", "table_ronde", "sieges", "canape", "lit", "ilot", "lineaire", "chaises")]
    P["rideau"] = [(plans["rideau0"], "rideau0"), (plans["rideau1"], "rideau1")]
    P["parterre"] = [(dans(plans[n], plans[n]._ouvrir, r) or plans[n], n) for n, r in (("parterre0", 0), ("parterre1", 1), ("parterre2", 2), ("parterre3", 3), ("parterre_faute", 4))]
    P["blocs"] = [(etat_blocs, "Banquette, bloc retouché, mis à jour")]
    P["outils"] = [(dans(d, d._ouvrir, r) or d, n) for n, q, r in (("PIEDS", 0, 0), ("PIEDS", 5, 0), ("Mur-rideau", 0, 0), ("Boiseries", 0, 0), ("BANQUETTE", 0, 0), ("CUISINE", 0, 3), ("PIEDS", 3, 0), ("PIEDS", 8, 0)) for d in outils[n][q:q + 1]]
    P["outils2"] = [(dans(d, d._ouvrir, r) or d, "%s %d" % (n, r)) for n, r in (("PIEDS", 1), ("Mur-rideau", 2), ("BANQUETTE", 2), ("CADRE", 1), ("CUISINE", -1)) for d in outils[n][-1:]]
    P["fenetre"] = [(fenetre({"forme": "goutte", "l": 1.0, "h": 1.4}), "Goutte"), (fenetre({"forme": "goutte", "l": 1.0, "h": 1.4}, True), "Goutte retournée"),
                    (fenetre({"forme": "cintre", "l": 1.6, "h": 1.7, "guide": "arc 6"}, True), "Mur courbe, châssis plan, retournée"),
                    (fenetre({"forme": "rond", "guide": "arc 4", "chassis": "suit"}), "Mur courbe, châssis cintré")]
    P["fenetre2"] = []
    for titre, vals, tourne in ((u"Dimensions", dict(TOUT, forme="goutte"), 0), (u"Autour", TOUT, 0), (u"Autour", dict(TOUT, guide="arc 6"), 1), (u"Matières", TOUT, 0), (u"Autour", {}, 0),
                                (u"Dimensions", {"forme": "courbe", "contour": CREUX}, 0)):
        d = fenetre(vals, tourne)
        dans(d, d._ouvrir, rang_onglet(d, titre))
        dans(d, d._refresh, None, None)
        P["fenetre2"].append((d, titre))
    P["petits_bois"] = []
    for vals in ({"rangs": 3, "h": 2.1}, {"forme": "cintre", "h": 2.2, "colonnes": 2, "rangs": 4, "imposte": 0.4, "imposte_colonnes": 4}, {"forme": "rond", "colonnes": 2, "rangs": 2, "placement": "suite", "rangs_suite": "2 ; 1"}):
        d = fenetre(vals)
        P["petits_bois"].append((d, "Ouvrants"))
        d = fenetre(vals)
        dans(d, d._ouvrir, rang_onglet(d, u"Petits bois"))
        dans(d, d._refresh, None, None)
        dans(d, d._viser, "petit_bois")
        P["petits_bois"].append((d, "Petits bois"))
    P["guillotine"] = []
    for vals in ({"ouverture": 0.0}, {"ouverture": 60.0, "colonnes": 3, "rangs": 2}, {"forme": "cintre", "ouverture": 60.0, "colonnes": 2, "rangs": 2}):
        d = fenetre(dict({"decoupage": "aucun", "l": 1.0, "h": 1.8, "choix": {"0.0": FP.GUILLOTINE}}, **vals))
        dans(d, d._ouvrir, 0)
        dans(d, d._refresh, None, None)
        dans(d, d._viser, "ouverture")
        P["guillotine"].append((d, "Ouvrants"))
    P["ferronnerie"] = [(etat(E["GARDE-CORPS:fer_" + m], o), n) for m, o, n in (("volutes_c", 0, u"Volutes en C"), ("coeurs", 0, u"Cœurs"), ("ogives", 1, u"Éléments"))]
    for n, f in P.items():
        with io.open(os.path.join(dossier, n + ".html"), "w", encoding="utf-8") as h:
            h.write(FE.page(f))
print("Fenêtres : %d ouvertes, %d images cliquées, %d plans, %d fenêtres avec bloc, %d faute(s)." % (n_fen, n_clics, n_plans, n_blocs, len(fautes)))
for f in fautes[:30]:
    print("  " + f)
sys.exit(1 if fautes else 0)
