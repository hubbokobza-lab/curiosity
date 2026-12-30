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
        controle(c in ("axe", "entraxe", "largeur_place") or c in GP._LONG or abs(l - v) < 2e-3, "%s : cote %s = %.3f, réglage %.3f" % (nom, c, l, v))


for t, _lab in GD.VARIANTES:
    for contour, trous in ((MUR if t == "cadres" else SALLE, []), (SALLE, [[[1, 1, 0], [3, 1, 0], [3, 3, 0], [1, 3, 0]]])):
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
s = GD.spec("tables")
d = ouvrir(s, {"emprise": SALLE, "trous": []}, apercu=s["build"])
for mode, noms in (("contour", ("retrait", "passage")), ("semis", ("distance", )), ("serre", ("strategie", ))):
    regler(d, "mode", mode)
    controle(all(d.rangs[n].Visible for n in noms), "mode %s : réglages repliés" % mode)
    controle([n for n in ("retrait", "distance", "strategie") if d.rangs[n].Visible] == [noms[0]], "mode %s : réglages d'un autre mode" % mode)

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

import types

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
import types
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
    P["dispositions"] = [(plans[n], n) for n in ("tables", "cadres", "contour", "luminaires", "vegetation", "salons", "massif", "alignement")]
    P["mobilier"] = [(plans[n], n) for n in ("table_rect", "table_ronde", "sieges", "canape", "lit", "ilot", "lineaire", "chaises")]
    P["blocs"] = [(etat_blocs, "Banquette, bloc retouché, mis à jour")]
    P["outils"] = [(dans(d, d._ouvrir, r) or d, n) for n, q, r in (("PIEDS", 0, 0), ("PIEDS", 5, 0), ("Mur-rideau", 0, 0), ("Boiseries", 0, 0), ("BANQUETTE", 0, 0), ("CUISINE", 0, 3), ("PIEDS", 3, 0), ("PIEDS", 8, 0)) for d in outils[n][q:q + 1]]
    P["outils2"] = [(dans(d, d._ouvrir, r) or d, "%s %d" % (n, r)) for n, r in (("PIEDS", 1), ("Mur-rideau", 3), ("BANQUETTE", 2), ("CADRE", 1), ("CUISINE", -1)) for d in outils[n][-1:]]
    for n, f in P.items():
        with io.open(os.path.join(dossier, n + ".html"), "w", encoding="utf-8") as h:
            h.write(FE.page(f))
print("Fenêtres : %d ouvertes, %d images cliquées, %d plans, %d fenêtres avec bloc, %d faute(s)." % (n_fen, n_clics, n_plans, n_blocs, len(fautes)))
for f in fautes[:30]:
    print("  " + f)
sys.exit(1 if fautes else 0)
