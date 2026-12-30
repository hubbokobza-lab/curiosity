# -*- coding: utf-8 -*-
"""Tests du générateur de cuisine hors de Rhino (Python 3).

    python3 -B tools/test_cuisine.py

1. Calcul du linéaire (rhino/gdl_cuisine_plan.py) : remplissage, angles, recalcul, plan de travail.
2. Construction (rhino/gdl_cuisine.py) avec un Rhino simulé : chaque élément est posé dans sa
   case, les meubles Archicad sont exécutés par l'interpréteur pour connaître leur boîte.
"""
from __future__ import print_function
import sys, os, types, math, glob
RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RACINE, "rhino"))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import gdl_cuisine_plan as C

ERREURS = []


def verifie(cond, msg):
    print(("ok   " if cond else "ÉCHEC ") + msg)
    if not cond:
        ERREURS.append(msg)


def types_(t):
    return [(m["type"], round(m["l"], 3)) for m in t]


# ----------------------------------------------------------------------------
# 1. Calcul
# ----------------------------------------------------------------------------
L = C.normaliser([(0, 0), (3.6, 0), (3.6, -2.4)])
verifie(C.coins_du_trace(L)[0][0] == "angle", "L à droite : coin rentrant droit -> meuble d'angle")
verifie(C.libre(L) == [(0.0, 2.6), (1.0, 2.4)], "parties libres : 2,60 m et 1,40 m")
d = C.disposition_par_defaut(L)
t0, t1 = d["troncons"]
verifie([m["type"] for m in t0][:4] == ["frigo", "bas", "evier", "lave_vaisselle"], "premier tronçon : frigo, un meuble bas, évier, lave-vaisselle")
verifie(t1[0]["type"] == "plaques", "second tronçon : plaques")
verifie(abs(sum(m["l"] for m in t0) - 2.6) < 1e-6 and abs(sum(m["l"] for m in t1) - 1.4) < 1e-6,
        "les tronçons remplissent exactement la place (fileuse comprise)")
verifie(C.intervalles_plan(L, d) == [(0.6, 6.0)] or abs(C.intervalles_plan(L, d)[0][1] - 6.0) < 1e-6,
        "plan de travail : du frigo au bout du L")
# changer la largeur d'un module : le reste glisse, la fileuse absorbe
t = [dict(m) for m in t0]
t[2]["l"], t[2]["epingle"] = 0.9, 1
r = C.recalculer(t, 2.6)
verifie(abs(sum(m["l"] for m in r) - 2.6) < 1e-6, "largeur 60 -> 90 : le tronçon tient toujours (%s)" % types_(r))
verifie([m["type"] for m in r if m["type"] not in ("bas", "fileuse")] == ["frigo", "evier", "lave_vaisselle"], "les modules fixes gardent leur ordre")
# module épinglé trop large pour la place : rien n'est rogné, le dépassement est mesuré (affiché dans le plan)
t = [dict(m) for m in t0]
t[1]["l"], t[1]["epingle"] = 0.9, 1
r = C.recalculer(t, 2.6)
verifie(abs(C.depassement(r, 2.6) - 0.1) < 1e-6, "meuble bas épinglé à 90 cm : dépasse de 10 cm (%s)" % types_(r))
# tracé allongé : on garde les modules, on ajoute des meubles bas
d2 = C.accorder(d, C.normaliser([(0, 0), (4.8, 0), (4.8, -2.4)]))
verifie(types_(d2["troncons"][0])[:3] == types_(t0)[:3] and len(d2["troncons"][0]) > len(t0),
        "tracé allongé : modules gardés, remplissage ajouté (%s)" % types_(d2["troncons"][0]))
# pièce à gauche : le tracé est retourné
G = C.normaliser([(0, 0), (3.6, 0), (3.6, 2.4)], "gauche")
verifie(C.coins_du_trace(G)[0][0] == "angle", "L à gauche : retourné, coin rentrant")
# coin saillant et coin en biais
S = C.normaliser([(0, 0), (2, 0), (2, 2)])
verifie(C.coins_du_trace(S)[0][0] == "sortant", "coin saillant : pas de meuble d'angle")
B = C.normaliser([(0, 0), (2, 0), (3, -2)])
verifie(C.coins_du_trace(B)[0][0] == "biais", "coin à 63° : les modules s'arrêtent avant le coin")
# mur plus court que le meuble d'angle : coin « serre », rien ne dépasse du tracé
L8 = C.normaliser([(0, 0), (0.8, 0), (0.8, -2.0)])
verifie(C.coins_du_trace(L8)[0][0] == "serre" and C.coins_serres(L8) == [0], "L de 0,80 m : pas de meuble d'angle")
verifie(all(b >= a and b <= 0.8 + 1e-6 for a, b in C.libre(L8)[:1]), "L de 0,80 m : modules dans le mur")
U16 = C.normaliser([(0, -2), (0, 0), (1.6, 0), (1.6, -2)])
verifie([c[0] for c in C.coins_du_trace(U16)] == ["serre", "serre"], "U de 1,60 m : les deux meubles d'angle se chevaucheraient")
# premier tronçon vide (mur de 1 m = le meuble d'angle) : le plan de travail couvre quand même le coin
L1 = C.normaliser([(0, 0), (1.0, 0), (1.0, -2.0)])
verifie(C.intervalles_plan(L1, C.disposition_par_defaut(L1))[0][0] < 1e-6, "mur de 1 m : plan de travail sur le meuble d'angle")
verifie(C.intervalles_plan(C.normaliser([(0, 0), (0.5, 0), (0.5, -0.5)]), C.disposition_par_defaut(C.normaliser([(0, 0), (0.5, 0), (0.5, -0.5)]))) == [],
        "rien de posé : pas de plan de travail dans le vide")
# composition : plaques séparées de l'évier, avec du plan de part et d'autre ; lave-vaisselle placé
I42 = C.disposition_par_defaut(C.normaliser([(0, 0), (4.2, 0)]))["troncons"][0]
ty = [m["type"] for m in I42]
verifie(ty.index("plaques") - ty.index("lave_vaisselle") > 1 and ty[-1] != "plaques", "I de 4,20 m : bas entre lave-vaisselle et plaques, plaques pas en bout")
UU = C.disposition_par_defaut(C.normaliser([(0, -2.4), (0, 0), (3.2, 0), (3.2, -2.4)]))
verifie(any(m["type"] == "lave_vaisselle" for t in UU["troncons"] for m in t), "U : lave-vaisselle posé (sur le tronçon voisin)")
# U fermé, I court
U = C.normaliser([(0, 0), (3, 0), (3, -2.4), (0, -2.4)])
dU = C.disposition_par_defaut(U)
verifie(len(dU["coins"]) == 2 and all(c["type"] == "angle" for c in dU["coins"]), "U : deux angles")
I = C.disposition_par_defaut(C.normaliser([(0, 0), (1.0, 0)]))
verifie(abs(sum(m["l"] for m in I["troncons"][0]) - 1.0) < 1e-6, "I de 1 m : ce qui tient (%s)" % types_(I["troncons"][0]))
# bande du plan de travail : onglet dans l'angle
b = C.bande(L, 0.6, 6.0, 0.62)
verifie((3.6, 0.0) in [(round(x, 6), round(y, 6)) for x, y in b] and (2.98, -0.62) in [(round(x, 6), round(y, 6)) for x, y in b],
        "plan de travail en L : onglet au coin (2,98 ; -0,62)")


# ----------------------------------------------------------------------------
# 2. Construction avec un Rhino simulé
# ----------------------------------------------------------------------------
class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return _Rien

    def __getitem__(cls, k):
        return _Rien


class _Rien(_Meta("_Base", (object,), {})):
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, n):
        return _Rien()

    def __call__(self, *a, **k):
        return _Rien()

    def __getitem__(self, k):
        return _Rien


class _Module(types.ModuleType):
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return _Rien


class V(object):
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.X, self.Y, self.Z = float(x), float(y), float(z)


class BB(object):
    def __init__(self, a, b):
        self.Min, self.Max, self.IsValid = V(*a), V(*b), True


for nom in ("Rhino", "Rhino.Geometry", "Rhino.DocObjects", "Rhino.UI", "scriptcontext", "rhinoscriptsyntax",
            "Eto", "Eto.Forms", "Eto.Drawing", "System", "System.Drawing"):
    sys.modules[nom] = _Module(nom)
rg = sys.modules["Rhino.Geometry"]
rg.Point3d = V
rg.Vector3d = V
sys.modules["Rhino"].Geometry = rg
import gdl_repartition as R
import gdl_cuisine as K
from gdl import Library, Interpreter, bbox_of

# La bibliothèque n'est pas dans git : celle du projet, sinon celle que le plugin a déjà téléchargée sur ce poste
if os.path.isdir("hsf"):
    lib = Library(["hsf"], cache_file="cache/index.json")
else:
    import gdl_sync
    _objets = gdl_sync.installe()
    if _objets is None:
        print("SAUTÉ : pas de bibliothèque d'objets sur ce poste, la construction n'est pas testée.")
        sys.exit(1 if ERREURS else 0)
    lib = Library(sorted(glob.glob(os.path.join(_objets, "hsf", "*"))))
_BOITES = {}
POSES = []


def definition(doc, source, executer=None, cle=None):
    t, nom = R.nature(source)
    if t == "bloc":
        return ("bloc", nom, ((0, 0, 0), (0.5, 0.5, 0.7)))
    par = dict(cle or [])
    k = (nom, tuple(sorted(par.items())))
    if k not in _BOITES:
        part = lib.find(nom)
        if part is None:
            _BOITES[k] = None
        else:
            sc_ = Interpreter(lib).run_part(part, overrides=par or None)
            _BOITES[k] = bbox_of([s for s in sc_.shapes if s.kind != "tube"])
    return ("gdl", nom, _BOITES[k]) if _BOITES[k] else None


R.definition = definition
R.boite = lambda defn, k: BB(*defn[2])
R.repere = lambda p, d: ("repere", (p.X, p.Y, p.Z), (d.X, d.Y))
R.pose = lambda defn, k, p, avant, ajuster=None: ("pose", (p.X, p.Y, p.Z), (avant.X, avant.Y), ajuster)
R.reference = lambda defn, xf, k: (defn, xf, "bloc")
rg.Transform.Multiply = staticmethod(lambda a, b: a if isinstance(a, tuple) and a[0] == "repere" and b[0] == "translation" and False else (a, b))
rg.Transform.Translation = staticmethod(lambda x, y, z: ("translation", (x, y, z)))
K._dalle = lambda contour, trous, z0, h: [("dalle", len(contour), len(list(trous)), round(z0, 3), round(h, 3))]


class _Trou(object):
    def __init__(self, c, d, n, w, p):
        self.pts = [V(c[0] + d[0] * x * w / 2.0 + n[0] * y * p / 2.0, c[1] + d[1] * x * w / 2.0 + n[1] * y * p / 2.0, 0.0)
                    for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]

    def TryGetPolyline(self):
        return True, self.pts


K._rect = _Trou

sp = K.spec()
v = {}
for p in sp["general"] + [q for _t, ps in sp["tabs"] for q in ps]:
    v[p.name] = p.default
v["courbe"] = [[0, 0, 0], [3.6, 0, 0], [3.6, -2.4, 0]]
v_code = K.constrain(dict(v))          # façades dessinées par Curiosity (0.5.3) : essayées plus bas
verifie(v["facades"] == "lisse" and v["prise"] == "gorge", "cuisine neuve : façades lisses à gorge")
v["angles"] = "meuble"
v["facades"] = "origine"               # cuisine d'avant la 0.5.3 : meubles de la bibliothèque, comme avant
v = K.constrain(v)
geo = K.build(v)
blocs = [g for g in geo if g[2] == "bloc"]
noms = [g[0][1] for g in blocs]
verifie(noms.count("Meuble bas bloc 27") == 4, "4 caissons bas (2 bas, évier, plaques) : %d" % noms.count("Meuble bas bloc 27"))
verifie(noms.count("Meuble bas angle en L 27") == 1 and noms.count("Armoire murale angle en L 27") == 1, "un meuble d'angle bas et haut")
verifie(noms.count("Colonne bloc 27") == 1, "frigo en colonne")
verifie(noms.count(u"Evier à double bacs 27") == 1 and noms.count("Table de cuisson encastrable 27") == 1, "évier et plaques")
verifie(noms.count("Hotte encastrable 27") == 1, "hotte au-dessus des plaques")
verifie(noms.count("Lave-vaisselle encastrable 27") == 1, "lave-vaisselle")
nh = noms.count("Armoire murale bloc 27")
verifie(nh == 4, "meubles hauts au-dessus des bas, de l'évier et du lave-vaisselle : %d" % nh)
dalles = [g[0] for g in geo if isinstance(g[0], tuple) and g[0][0] == "dalle"]
verifie(any(dl[2] == 1 and abs(dl[3] - 0.9) < 1e-6 for dl in dalles), "plan de travail à 0,90 m, percé pour l'évier")
verifie(any(abs(dl[3] - 0.94) < 1e-6 and abs(dl[4] - 0.6) < 1e-6 for dl in dalles), "crédence de 0,94 à 1,54 m")
# les meubles Archicad sont posés par leur repère, mis à la bonne hauteur
for g in blocs:
    defn, xf, _k = g
    if defn[1] == "Armoire murale bloc 27":
        rep, tr = xf
        z = tr[1][2] + defn[2][0][2]
        verifie(abs(z - 1.54) < 1e-6, "meuble haut posé à 1,54 m (dessous)")
        break
for g in blocs:
    defn, xf, _k = g
    if defn[1] == u"Evier à double bacs 27":
        verifie(abs(xf[1][2] + (defn[2][1][2] - defn[2][0][2]) - 0.94) < 1e-6, "évier affleurant le dessus du plan (0,94 m)")
# remplacer un module par un bloc
v2 = dict(v)
import copy
v2["modules"] = copy.deepcopy(v["modules"])
v2["modules"]["troncons"][0][1]["src"] = "bloc:Mon caisson"
v2 = K.constrain(v2)
noms2 = [g[0][1] for g in K.build(v2) if g[2] == "bloc"]
verifie("Mon caisson" in noms2 and noms2.count("Meuble bas bloc 27") == 3, "module 4 remplacé par un bloc du modèle")
# rôle remplacé partout
v3 = dict(v)
v3["haut"] = "bloc:Mes hauts"
noms3 = [g[0][1] for g in K.build(v3) if g[2] == "bloc"]
verifie(noms3.count("Mes hauts") == 4 and "Armoire murale bloc 27" not in noms3, "tous les hauts remplacés par un bloc")

# --- largeurs : remplacement qui change la largeur, modulation (06/12, 21 h 30) ---
t0 = [C.module("frigo", 0.6, 1), C.module("bas", 0.6), C.module("evier", 0.6, 1), C.module("lave_vaisselle", 0.6, 1),
      C.module("bas", 0.6), C.module("fileuse", 0.2)]
lg = lambda t: round(sum(float(m["l"]) for m in t), 4)
r = C.changer_largeur(t0, 2, 1.2, 3.2)
verifie(r is not None and lg(r) == 3.2 and [m["type"] for m in r if m["type"] != "fileuse"][:3] == ["frigo", "evier", "lave_vaisselle"],
        "évier de 120 : le meuble bas voisin est retiré, la longueur tient")
r = C.recalculer(C.changer_largeur(t0, 2, 0.8, 3.2), 3.2)
verifie([(m["type"], m["l"]) for m in r] == [("frigo", 0.6), ("bas", 0.6), ("evier", 0.8), ("lave_vaisselle", 0.6),
                                               ("bas", 0.6)], "évier de 80 : la fileuse cède sa place d'abord")
r = C.changer_largeur(t0, 4, 0.3, 3.2)
verifie(lg(r) == 3.2 and [(m["type"], m["l"]) for m in r][4:6] == [("bas", 0.3), ("bas", 0.3)],
        "meuble de 60 réduit à 30 : un meuble de 30 comble")
verifie(C.changer_largeur([C.module("evier", 0.6, 1), C.module("plaques", 0.6, 1)], 0, 0.9, 1.2) is None,
        "plus large sans place : refusé")
f = lambda k, s: (0.9, 0.3)[k % 2]
r, _k = C.moduler_largeurs(t0, f)
verifie(lg(r) == 3.2 and all(m["type"] != "bas" or 0.3 - 1e-6 <= m["l"] <= 0.9 + 1e-6 for m in r)
        and [m["type"] for m in r if C.remplissage(m) is False] == ["frigo", "evier", "lave_vaisselle"],
        "modulation des largeurs : modules fixes gardés, longueur tenue, largeurs bornées")
verifie(C.moduler_largeurs(r, f)[0] == r, "modulation des largeurs idempotente")
# par la cuisine : un euclidien E(1, 2) sur « Largeur » (bornes 30 à 90 cm, pas de 15)
import gdl_modulation as M
cib = dict((role, dict((c[0], c[2]) for c in cs)) for role, _lab, cs in K.cibles(v))
verifie(cib["modules"]["largeur"]["min"] == 0.3 and cib["modules"]["largeur"]["pas"] == 0.15
        and "ecart" in cib["hauts"] and "profondeur" in cib["cuisine"], "réglages modulables déclarés avec bornes et pas")
verifie(K.spec().get("modulation") is K.cibles, "spec : onglet Modulation")
mod = M.vide()
mod["actif"] = 1
eu = M.nouveau_module("euclidien")
eu.update({"pas": 2, "impulsions": 1, "rotation": 0, "cadence": "indice"})
mod["modules"] = [eu]
mod["liens"] = [M.nouveau_lien(eu["nom"], "modules", "largeur", cib["modules"]["largeur"])]
vm = dict(v)
vm["modulation"] = mod
vm = K.constrain(vm)
ls = [m["l"] for t in vm["modules"]["troncons"] for m in t if m["type"] == "bas"]
verifie(all(0.3 - 1e-6 <= x <= 0.9 + 1e-6 for x in ls) and ls != [m["l"] for t in v["modules"]["troncons"] for m in t
        if m["type"] == "bas"], "largeurs modulées dans la cuisine (le dernier de chaque course prend le reste) : %s" % ls)
verifie(K.constrain(vm)["modules"]["troncons"] == vm["modules"]["troncons"], "cuisine modulée stable d'un recalcul à l'autre")
vv = dict(v)
vv["modulation"] = M.vide()
verifie(K.constrain(vv)["modules"]["troncons"] == v["modules"]["troncons"] and "modulation" not in K.constrain(vv),
        "onglet Modulation laissé vide : même cuisine")
# remplacement qui change la largeur, par les choix du module
cle = ("m", 0, [k for k, m in enumerate(v["modules"]["troncons"][0]) if m["type"] == "evier"][0])
ch = [c for c in K.choix_pour(v, cle) if u"au lieu de" in c[0]]
verifie(any(u"80 cm au lieu de 60" in c[0] for c in ch), "choix : évier de 80 cm proposé (%d largeurs)" % len(ch))
lab, fn = [c for c in ch if u"80 cm" in c[0]][0]
v4 = K.appliquer(v, fn)
c4 = K.cle_choisie(v4, cle)
m4 = v4["modules"]["troncons"][0][c4[2]]
verifie(m4["type"] == "evier" and abs(m4["l"] - 0.8) < 1e-6 and "_choisi" not in m4,
        "évier de 80 posé et retrouvé pour la sélection")
verifie(abs(sum(m["l"] for m in v4["modules"]["troncons"][0]) - sum(m["l"] for m in v["modules"]["troncons"][0])) < 1e-6,
        "le tronçon garde sa longueur")

# --- façades dessinées par Curiosity (0.5.3) ---
import cuisine_facades as CF


class _M(object):
    def __init__(self, S, F):
        self.S, self.F, self.xf = S, F, None

    def Transform(self, xf):
        self.xf = xf


K._maillage = lambda S, F, UV=None: _M(S, F)
vieux = dict(v)
vieux.pop("facades")
vieux.pop("angles")
verifie([g[0][1] for g in K.build(vieux) if g[2] == "bloc"] == noms,
        "cuisine posée avant la 0.5.3 (sans réglage de façade) : mêmes meubles de la bibliothèque")
geo = K.build(v_code)
noms5 = [g[0][1] for g in geo if g[2] == "bloc"]
verifie(not [n for n in noms5 if K._meuble(n)] and "Lave-vaisselle encastrable 27" not in noms5,
        "façades dessinées : plus aucun meuble de la bibliothèque, lave-vaisselle derrière une façade")
verifie(noms5.count(u"Evier à double bacs 27") == 1 and noms5.count("Table de cuisson encastrable 27") == 0
        and noms5.count("Hotte encastrable 27") == 1, "évier et hotte de la bibliothèque, table de cuisson dessinée en code")
verifie([g for g in geo if g[2] == "plaques"] and any(isinstance(g[0], tuple) and g[0][0] in ("dalle", "dalle en biais") and g[0][2] == 2 for g in geo if g[2] == "plan"),
        "table de cuisson en verre, avec sa découpe dans le plan, à côté de celle de l'évier")
verifie(v_code["joues"] == "deux" and len([g for g in geo if g[2] == "joue"]) >= 2, "cuisine neuve : une joue à chaque bout")
verifie(v_code["modules"]["coins"][0]["type"] == "transition" and any(isinstance(g[0], _M) and g[0].xf is not None for g in geo),
        "cuisine neuve : angle de transition au lieu du meuble d'angle")
biais = K.constrain(dict(v_code, courbe=[[0, 0, 0], [3.0, 0, 0], [4.8, -1.8, 0]], modules=None))
verifie(biais["modules"]["coins"][0]["type"] == "transition" and K.build(biais), "angle obtus : une pièce de transition")
rouverte = K.constrain(dict(vieux, facades="origine"))
verifie(rouverte["modules"]["coins"][0]["type"] == "angle", "cuisine posée avant : son meuble d'angle reste")
mailles = [g for g in geo if isinstance(g[0], _M)]
pieces5 = set(g[2] for g in mailles)
verifie(set(["facade", "caisson", "plinthe", "gorge"]) <= pieces5, "pièces posées : façades, caissons, plinthes, gorges (%s)" % sorted(pieces5))
verifie(all(g[0].xf is not None for g in mailles), "chaque morceau est mis à la place de son meuble")
verifie(all(not any(len(f) != 4 for f in g[0].F) for g in mailles), "rien que des quadrilatères (%d faces)" % sum(len(g[0].F) for g in mailles))
teinte = CF.couleurs(v_code)
verifie(set(g[1] for g in mailles if g[2] == "facade") == set([teinte["facade"]])
        and any(g[1] == teinte["plan"] and g[2] == "plan" for g in geo), "façades et plan de travail dans leur teinte")
v6 = dict(v_code, facades="montants", prise="levre", decoupe="casseroliers", teinte_facades="noyer", teinte_plan="granit",
          hauts=0, joues="fin", epaisseur=0.02, hauteur_credence=0.38)
geo6 = K.build(K.constrain(v6))
p6 = set(g[2] for g in geo6 if isinstance(g[0], _M))
verifie(set(["montant", "prise", "joue"]) <= p6 and not [g for g in geo6 if g[2] == "bloc" and g[0][1].startswith(("Armoire", "Hotte"))],
        "panneaux entre montants, lèvre en bois, joue en bout, sans hauts (%s)" % sorted(p6))
cle = ("m", 0, [k for k, m in enumerate(v_code["modules"]["troncons"][0]) if m["type"] == "bas"][0])
ch = [c for c in K.choix_pour(v_code, cle) if c[0].startswith(u"Façade")]
verifie(len(ch) == len(CF.DECOUPES) and not [c for c in K.choix_pour(v, cle) if c[0].startswith(u"Façade")],
        "choix d'un meuble bas : ses façades (%d découpes), pas pour une cuisine de la bibliothèque" % len(ch))
v7 = K.appliquer(v_code, ch[1][1])
verifie(v7["modules"]["troncons"][0][cle[2]].get("decoupe") == CF.DECOUPES[1][0]
        and sum(len(g[0].F) for g in K.build(v7) if isinstance(g[0], _M)) > sum(len(g[0].F) for g in mailles),
        "façade d'un seul meuble changée : trois tiroirs à la place d'une porte")
four = [c for c in K.choix_pour(v_code, ("m", 0, 0)) if u"four" in c[0]]
verifie(len(four) == 1 and any(g[2] == "four" for g in K.build(K.appliquer(v_code, four[0][1]))), "colonne changée en colonne avec four")
et = [c for c in K.choix_pour(v_code, cle) if u"Étagère" in c[0]]
verifie(len(et) == 1 and any(g[2] == "etagere" for g in K.build(K.appliquer(v_code, et[0][1]))), "étagère à la place d'un meuble haut")

# îlot et retombée du plan
K._dalle_biaise = lambda haut, bas, trous, z0, h, rayons=None: [("dalle en biais", len(haut), len(list(trous)), round(z0, 3), round(h, 3))]
v8 = K.constrain(dict(v_code, courbe=[[0, 0, 0], [2.4, 0, 0]], ilot=1, assises=0.3, jambage="fin"))
types8 = [m["type"] for m in v8["modules"]["troncons"][0]]
verifie("plaques" in types8 and "frigo" not in types8, "passage en îlot : linéaire recomposé, plaques sans réfrigérateur (%s)" % types8)
geo8 = K.build(v8)
p8 = set(g[2] for g in geo8 if isinstance(g[0], _M))
verifie(set(["dos", "joue", "jambage", "facade"]) <= p8 and "haut" not in p8 and not [g for g in geo8 if g[2] == "credence"]
        and not [g for g in geo8 if g[2] == "bloc" and g[0][1].startswith(("Hotte", "Armoire"))],
        "îlot : dos, flancs, retombées ; ni hauts, ni hotte, ni crédence (%s)" % sorted(p8))
verifie([g for g in geo8 if g[2] == "plan" and g[0][0] == "dalle en biais"], "plan de travail coupé d'onglet aux retombées")
v9 = K.constrain(dict(v8, ilot=0, jambage="aucun"))
verifie("frigo" in [m["type"] for m in v9["modules"]["troncons"][0]], "retour contre un mur : linéaire recomposé")
verifie([m["type"] for m in K.constrain(dict(v_code, ilot=1))["modules"]["troncons"][0]]
        == [m["type"] for m in v_code["modules"]["troncons"][0]], "tracé en L : pas d'îlot, la cuisine reste contre ses murs")

hot = lambda v_: [g for g in K.build(K.constrain(v_)) if g[2] == "hotte"]
bib = lambda v_: [g for g in K.build(K.constrain(v_)) if g[2] == "bloc" and g[0][1].startswith("Hotte")]
for cle_h in ("voile", "coffre", "tablette", "plan"):
    vh = dict(v_code, hotte_mur=cle_h, plafond=2.6)
    verifie(hot(vh) and not bib(vh), "hotte « %s » dessinée, celle de la bibliothèque retirée" % cle_h)
verifie(hot(dict(v8, hotte_ilot="coupole", plafond=2.6)) and not hot(dict(v8, hotte_mur="voile")), "îlot : coupole posée, voile d'enduit ignoré")
verifie(not hot(dict(vieux, hotte_mur="voile")) and len(bib(vieux)) == 1, "cuisine posée avant la 0.5.3 : sa hotte reste")

# hotte encastrée : un meuble haut raccourci au-dessus d'elle, sur un mur droit comme dans un angle
for titre, courbe in (("mur droit", [[0, 0, 0], [4.2, 0, 0]]), ("cuisine en L", v_code["courbe"])):
    vq = K.constrain(dict(v_code, courbe=courbe, modules=None))
    avec = K.build(vq)
    ote = CF.sur_hotte
    CF.sur_hotte = lambda l, r: CF.Lot()
    sans = K.build(vq)
    CF.sur_hotte = ote
    n_f = [len([g for g in q if isinstance(g[0], _M) and g[2] == "facade"]) for q in (avec, sans)]
    verifie(len([g for g in avec if g[2] == "bloc" and g[0][1].startswith("Hotte")]) == 1 and n_f[0] > n_f[1], "hotte encastrée, %s : fermée au-dessus par un meuble (%s)" % (titre, n_f))
    nu = K.build(dict(vq, hotte_mur="aucune"))
    verifie(not [g for g in nu if g[2] == "hotte" or g[2] == "bloc" and g[0][1].startswith("Hotte")]
            and len([g for g in nu if g[2] == "facade"]) == n_f[0], "sans hotte, %s : ni hotte ni trou dans la rangée de meubles hauts" % titre)
ote, CF.sur_hotte = CF.sur_hotte, None
verifie(len(bib(vieux)) == 1 and not hot(vieux), "cuisine posée avant la 0.5.3 : rien n'est ajouté au-dessus de sa hotte")
verifie(K.build(dict(v_code, hauts=0)), "sans meubles hauts : ni hotte ni meuble au-dessus")
CF.sur_hotte = ote

v10 = dict(v_code, bouts_arrondis="fin", angles_arrondis=1, rayon_credence=0.1, rayon_plan=0.1)
v10 = K.constrain(v10)
geo10 = K.build(v10)
verifie([g for g in geo10 if g[2] == "credence" and isinstance(g[0], _M)] and [g for g in geo10 if g[2] == "plan" and g[0][0] == "dalle en biais"],
        "arrondis : crédence et plan de travail refaits en conséquence")

v12 = K.constrain(dict(v_code, evier_pose="sous_plan"))
verifie([g for g in K.build(v12) if g[2] == "evier" and isinstance(g[0], _M)] and not [g for g in K.build(K.constrain(dict(v_code))) if g[2] == "evier" and isinstance(g[0], _M)],
        "évier sous plan dessiné en code, seulement quand on le demande")
class _Dalle(tuple):
    def SetUserString(self, cle, valeur):
        self.branche = valeur


simples, biaises = K._dalle, K._dalle_biaise
K._dalle = lambda *a: [_Dalle(q) for q in simples(*a)]
K._dalle_biaise = lambda *a: [_Dalle(q) for q in biaises(*a)]
v13 = K.constrain(dict(v_code, teinte_plan="noyer"))
plans13 = [g[0] for g in K.build(v13) if g[2] == "plan"]
verifie(sorted(getattr(g, "branche", None) for g in plans13) == ["0", "1"] and sorted(g[2] for g in plans13) == [1, 1] and len(K._image_du_plan(v13)[0]) == 3,
        "plan en noyer, tracé en L : deux pièces en onglet, l'évier dans l'une, les plaques dans l'autre")
K._dalle, K._dalle_biaise = simples, biaises
v11 = K.constrain(dict(v_code, teinte_facades="noyer", teinte_hauts="blanc", teinte_colonnes="sauge"))
t11 = set(g[1] for g in K.build(v11) if g[2] == "facade")
verifie(set(CF.couleur(CF.TEINTES, t) for t in ("noyer", "blanc")) <= t11, "meubles bas et hauts chacun dans sa teinte (%d teintes)" % len(t11))

# --- îlot d'après une courbe (0.5.3) : même pose que la cuisine, pièce par pièce ---
import ilots_essai
import cuisine_ilot as CI
K._bord_lisse = lambda P, G: None
rg.PolylineCurve = lambda pts: list(pts)
si = K.spec(K.ILOT)
vi = dict((p.name, p.default) for _t, ps in si["tabs"] for p in ps)
for nom in ("cercle", "L", "S"):
    w = K.constrain(dict(vi, contour=ilots_essai.FORMES[nom], sur_ilot="deux"))
    out = K._construire(w)
    I = CI.de_valeurs(w)[0]
    verifie("modules" not in w and w["ilot"] == 1 and len(set(out.cles)) == 1 + len([p for p in I["pieces"] if p["genre"] != "angle"]),
            "îlot %s : une pièce par meuble ou panneau, et le plan" % nom)
    verifie(all(c in out.reperes and K._cle_de(K._cle_txt(c)) == c and K._libelle_piece(w, c) for c in set(out.cles)), "îlot %s : chaque pièce a sa place et son nom" % nom)
    verifie([g[0][2] for g in out if g[2] == "plan"] == [2] and not [g for g in out if g[2] == "credence"], "îlot %s : plan percé deux fois, pas de crédence" % nom)
    verifie(K.choix_pour(w, ("plan",)) == [] and len(K._image_du_plan(w)[0]) == 1, "îlot %s : réglages d'ensemble" % nom)
verifie(not list(K._construire(K.constrain(dict(vi, contour=ilots_essai.FORMES["droite"], largeur_ilot=0.2)))), "îlot refusé : rien n'est construit, sans erreur")
verifie("largeur_ilot" not in v_code and "contour" not in v_code, "une cuisine contre un mur ne prend rien de l'îlot")

print("\n%d échec(s)" % len(ERREURS))
sys.exit(1 if ERREURS else 0)
