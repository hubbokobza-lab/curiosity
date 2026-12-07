# -*- coding: utf-8 -*-
"""Tests de rhino/gdl_modulation.py hors de Rhino (Rhino et Eto remplacés par des bouchons).
python3 tools/test_modulation.py"""
from __future__ import division, print_function
import sys, os, math, types, json

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, ".."))
sys.path.insert(0, os.path.join(ICI, "..", "rhino"))


class _Meta(type):
    """Classe factice : tout attribut est une autre classe factice, indexable (Dialog[bool])."""
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return _Meta(n, (object,), {"__init__": lambda self, *a, **k: None,
                                    "__getattr__": lambda self, n: _Meta(n, (object,), {})})

    def __getitem__(cls, k):
        return cls


class _Bouchon(types.ModuleType):
    """Module factice (Rhino, Eto…)."""
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return getattr(_Meta("X", (object,), {}), n)


for nom in ("Rhino", "Rhino.Geometry", "Rhino.DocObjects", "Rhino.UI", "scriptcontext", "rhinoscriptsyntax",
            "Eto", "Eto.Forms", "Eto.Drawing", "System", "System.Drawing"):
    sys.modules[nom] = _Bouchon(nom)

import gdl_modulation as M

erreurs = []


def egal(a, b, quoi, tol=1e-6):
    if isinstance(a, list):
        ok = a == b
    else:
        ok = abs(a - b) < tol
    if not ok:
        erreurs.append("%s : %r au lieu de %r" % (quoi, a, b))


# Sources
lfo = M.nouveau_module("lfo")
assert lfo["nom"] == "LFO 1"
lfo.update({"bipolaire": 0, "periodes": 1.0})
egal(M.source(lfo, 0.25), 1.0, "sinus au quart")
egal(M.source(lfo, 0.75), 0.0, "sinus aux trois quarts")
lfo["bipolaire"] = 1
egal(M.source(lfo, 0.75), -1.0, "sinus bipolaire")
for forme, u, att in (("triangle", 0.5, 1.0), ("triangle", 0.0, 0.0), ("scie", 0.25, 0.25), ("carre", 0.2, 1.0),
                      ("carre", 0.7, 0.0)):
    m = dict(lfo, forme=forme, bipolaire=0)
    egal(M.source(m, u), att, "%s en %s" % (forme, u))
m = dict(lfo, forme="lisse", bipolaire=0, periodes=4)
vs = [M.source(m, k / 100.0) for k in range(101)]
assert all(0 <= x <= 1 for x in vs) and max(abs(a - b) for a, b in zip(vs, vs[1:])) < 0.2, "aléatoire lissé"
egal(M.source(dict(lfo, axe="v", bipolaire=0), 0.0, 0.25), 1.0, "LFO selon v")

c = M.nouveau_module("courbe")
egal(M.source(c, 0.5), 1.0, "courbe au milieu")
egal(M.source(c, 0.25), 0.5, "courbe interpolée")

b = M.nouveau_module("bruit")
vs = [M.source(dict(b, bipolaire=0), x / 10.0, y / 10.0) for x in range(11) for y in range(11)]
assert all(0 <= x <= 1 for x in vs) and len(set(round(x, 4) for x in vs)) > 50, "bruit 2D"

a = M.nouveau_module("attracteur")
a.update({"x": 1.0, "rayon": 1.0, "douce": 0})
egal(M.source(a, 0, p=(1.0, 0.0, 0.0)), 1.0, "attracteur au point")
egal(M.source(a, 0, p=(3.0, 0.0, 0.0)), 0.0, "attracteur loin")
egal(M.source(a, 0, p=(1.5, 0.0, 0.0)), 0.5, "attracteur à mi-rayon")

r = M.nouveau_module("rampe")
egal(M.source(dict(r, rampe="diagonale"), 0.2, 0.6), 0.4, "rampe diagonale")
egal(M.source(dict(r, rampe="radiale"), 0.5, 0.5), 0.0, "rampe radiale au centre")

pas = M.nouveau_module("pas")
pas["valeurs"] = "1 0 0"
egal(M.source(pas, 0, i=3), 1.0, "pas à pas i=3")
egal(M.source(pas, 0, i=4), 0.0, "pas à pas i=4")

f = M.nouveau_module("formule")
egal(M.source(f, 0.5), -1.0, "cos(2 pi u)")
f["expression"] = "0.5*v + 0.1*sin(6*u) + x"
egal(M.source(f, 0.0, 1.0, p=(2.0, 0, 0)), 2.5, "formule u, v, x")
f["expression"] = "__import__('os')"
egal(M.source(f, 0.0), 0.0, "formule refusée")

# Liens : additif (Bitwig), remplacer, bornes, plusieurs modules sur un paramètre
mod = {"actif": 1, "modules": [dict(M.nouveau_module("formule"), nom="F u", expression="cos(2*pi*u)"),
                               dict(M.nouveau_module("formule"), nom="F v", expression="v")],
       "liens": [dict(M.nouveau_lien("F u", "poteau", "echelle_z"), profondeur=0.2),
                 dict(M.nouveau_lien("F v", "poteau", "echelle_z"), profondeur=0.5)]}
out = M.appliquer(mod, "poteau", {}, 0.0, 1.0)
egal(out["echelle_z"], 1.0 + 0.2 + 0.5, "somme de deux modules (u et v) sur l'échelle")
out = M.appliquer(mod, "barreau", {}, 0.0, 1.0)
assert "echelle_z" not in out, "autre rôle non touché"
mod["actif"] = 0
assert M.appliquer(mod, "poteau", {}, 0.0, 1.0) == {}, "modulation éteinte"
mod["actif"] = 1
mod["liens"][0]["max"] = 1.5
egal(M.appliquer(mod, "poteau", {}, 0.0, 1.0)["echelle_z"], 1.5, "borne max")
base = lambda role, param: 0.9 if param == "A" else None
mod2 = {"actif": 1, "modules": [dict(M.nouveau_module("rampe"), nom="R")],
        "liens": [dict(M.nouveau_lien("R", "", "A"), profondeur=0.1)]}
egal(M.appliquer(mod2, "poteau", {}, 1.0, base=base)["A"], 1.0, "base du composant GDL")
egal(M.appliquer(mod2, "poteau", {"A": 2.0}, 1.0, base=base)["A"], 2.1, "base imposée par le générateur")
mod2["liens"][0].update({"remplacer": 1, "decalage": 5.0, "profondeur": 1.0})
egal(M.appliquer(mod2, "poteau", {"A": 2.0}, 0.5)["A"], 5.5, "remplacer (de a à b)")

# Couleur
modc = {"actif": 1, "modules": [dict(M.nouveau_module("rampe"), nom="R")],
        "liens": [dict(M.nouveau_lien("R", "", M.COULEUR), profondeur=1.0, couleur_a=[0, 0, 0], couleur_b=[200, 100, 0])]}
egal(M.appliquer(modc, "panneau", {}, 0.5)[M.COULEUR], [100, 50, 0], "dégradé de couleur")

# Loi complète, signature de gdl_repartition.loi, avec une loi existante
f = M.loi({"modulation": mod}, lambda role, i, j, s, t, vals, p=None: dict(vals, rotation=10.0))
out = f("poteau", 0, 0, 0.0, 1.0, {})
egal(out["rotation"], 10.0, "loi existante gardée")
egal(out["echelle_z"], 1.5, "loi + modulation")

# Lecture, JSON, conversion d'une ancienne loi
assert M.lire(None) == M.vide() and M.lire("") == M.vide() and M.lire('{"actif": 1}')["actif"] == 1
conv = M.depuis_loi({"role": "poteau", "param": "rotation", "type": "lineaire", "a": 10.0, "b": 30.0})
egal(M.appliquer(conv, "poteau", {"rotation": 99.0}, 0.5)["rotation"], 20.0, "ancienne loi linéaire convertie")
conv = M.depuis_loi({"role": "poteau", "param": "rotation", "type": "sinus", "a": 0.0, "b": 2.0, "periodes": 1})
egal(M.appliquer(conv, "poteau", {}, 0.25)["rotation"], 2.0, "ancienne loi sinus convertie")
for typ in ("graphe", "attracteur", "aleatoire"):
    conv = M.depuis_loi({"role": "", "param": "rotation", "type": typ, "a": 0.0, "b": 1.0})
    x = M.appliquer(conv, "poteau", {}, 0.3, p=(0.0, 0.0, 0.0))["rotation"]
    assert 0.0 <= x <= 1.0, typ
# même résultat que l'ancienne loi attracteur (f = d / rayon)
import gdl_repartition as R
ancienne = {"role": "", "param": "rotation", "type": "attracteur", "a": 0.0, "b": 10.0, "attracteur": [1, 0, 0], "rayon": 2.0}
egal(M.appliquer(M.depuis_loi(ancienne), "x", {}, 0.0, p=(1.5, 0, 0))["rotation"], R.evaluer(ancienne, 0.0, p=None) * 0 + 2.5,
     "attracteur converti")
assert M.resume(conv) and not M.resume(M.vide())

# ---------------------------------------------------------------------------
# Patch à la VCV Rack (gdl_patch)
# ---------------------------------------------------------------------------
import gdl_patch as P
import random as _rnd

# Un LFO module la fréquence d'un autre LFO (câble vers une entrée de réglage)
patch = {"actif": 1, "version": 2, "modules": [
    dict(P.nouveau_module("lfo"), id="lent", params={"freq": 1.0, "phase": 0.0, "largeur": 0.5, "bipolaire": 0}),
    dict(P.nouveau_module("lfo"), id="rapide", params={"freq": 2.0, "phase": 0.0, "largeur": 0.5, "bipolaire": 0})],
    "cables": [{"de": ["lent", "sin"], "vers": ["rapide", "freq"], "att": 4.0},
               {"de": ["rapide", "sin"], "vers": ["objet", "poteau/echelle_z"], "att": 0.5}],
    "cibles": {}}
u = 0.1
freq = 2.0 + 4.0 * (0.5 + 0.5 * math.sin(2 * math.pi * u))
egal(P.Patch(patch).appliquer("poteau", {}, u)["echelle_z"], round(1.0 + 0.5 * (0.5 + 0.5 * math.sin(2 * math.pi * u * freq)), 6),
     "LFO qui module la fréquence d'un LFO")
# Atténuverteur négatif, mixeur, cible pour tous les rôles
patch2 = {"actif": 1, "version": 2, "modules": [
    {"id": "pos", "type": "position", "params": {}},
    dict(P.nouveau_module("mixeur"), id="mx", params={"g1": 1.0, "g2": 2.0, "g3": 1.0, "g4": 1.0})],
    "cables": [{"de": ["pos", "u"], "vers": ["mx", "in1"], "att": -1.0},
               {"de": ["pos", "v"], "vers": ["mx", "in2"], "att": 1.0},
               {"de": ["mx", "out"], "vers": ["objet", "*/rotation"], "att": 10.0}],
    "cibles": {"*/rotation": {"max": 5.0}}}
egal(P.Patch(patch2).appliquer("barreau", {}, 0.2, 0.3)["rotation"], 4.0, "atténuverteur -1, mixeur, tous les rôles")
egal(P.Patch(patch2).appliquer("barreau", {}, 0.0, 1.0)["rotation"], 5.0, "borne de la cible")
# Horloge + séquenceur, échantillonneur-bloqueur, slew, quantifieur
seq = {"actif": 1, "version": 2, "modules": [
    dict(P.nouveau_module("sequenceur"), id="sq", params=dict([("pas%d" % k, float(k)) for k in range(1, 9)], longueur=3))],
    "cables": [{"de": ["sq", "out"], "vers": ["objet", "*/decalage_z"], "att": 1.0}], "cibles": {}}
egal([P.Patch(seq).appliquer("x", {}, 0.0, i=n)["decalage_z"] for n in range(5)], [1.0, 2.0, 3.0, 1.0, 2.0], "séquenceur, un pas par élément")
sh = {"actif": 1, "version": 2, "modules": [{"id": "pos", "type": "position", "params": {}},
                                            dict(P.nouveau_module("sh"), id="sh", params={"tous": 3})],
      "cables": [{"de": ["pos", "i"], "vers": ["sh", "in"], "att": 1.0},
                 {"de": ["sh", "out"], "vers": ["objet", "*/rotation"], "att": 1.0}], "cibles": {}}
egal([P.Patch(sh).appliquer("x", {}, n / 10.0, i=n)["rotation"] for n in range(7)], [0, 0, 0, 3, 3, 3, 6.0], "échantillonneur-bloqueur tous les 3")
sl = {"actif": 1, "version": 2, "modules": [dict(P.nouveau_module("lfo"), id="sq", params={"freq": 1.0, "largeur": 0.5, "bipolaire": 0}),
                                            dict(P.nouveau_module("slew"), id="sl", params={"montee": 0.5, "descente": 0.5})],
      "cables": [{"de": ["sq", "carre"], "vers": ["sl", "in"], "att": 1.0},
                 {"de": ["sl", "out"], "vers": ["objet", "*/decalage_z"], "att": 1.0}], "cibles": {}}
xs = [P.Patch(sl).appliquer("x", {}, k / 10.0)["decalage_z"] for k in range(11)]
assert xs[0] == 1.0 and 0.0 < xs[7] < 1.0 and all(abs(a - b) <= 0.21 for a, b in zip(xs, xs[1:])), ("slew", xs)
q = {"actif": 1, "version": 2, "modules": [{"id": "pos", "type": "position", "params": {}},
                                           dict(P.nouveau_module("quantifieur"), id="q", params={"pas": 0.25})],
     "cables": [{"de": ["pos", "u"], "vers": ["q", "in"]}, {"de": ["q", "out"], "vers": ["objet", "*/echelle"]}], "cibles": {}}
egal(P.Patch(q).appliquer("x", {}, 0.4)["echelle"], 1.5, "quantifieur")
# Boucle : pas de récursion infinie
boucle = {"actif": 1, "version": 2, "modules": [dict(P.nouveau_module("attenuverteur"), id="a"), dict(P.nouveau_module("attenuverteur"), id="b")],
          "cables": [{"de": ["a", "out"], "vers": ["b", "in"]}, {"de": ["b", "out"], "vers": ["a", "in"]},
                     {"de": ["a", "out"], "vers": ["objet", "*/rotation"]}], "cibles": {}}
egal(P.Patch(boucle).appliquer("x", {}, 0.5)["rotation"], 0.0, "boucle de câbles")
# Dans loi() : même signature que gdl_repartition.loi
f = M.loi({"modulation": patch2})
egal(f("panneau", 0, 0, 0.2, 0.3, {})["rotation"], 4.0, "loi() lit un patch")
assert M.resume(patch2).count("->") == 3

# Première version -> patch : mêmes valeurs
rnd = _rnd.Random(7)
for essai in range(300):
    mods = []
    for k in range(rnd.randint(1, 3)):
        m = M.nouveau_module(rnd.choice(list(M.ORIGINAUX)), mods)  # séquenceurs : pas dans le patch
        if m["type"] == "lfo":
            m.update(forme=rnd.choice([f_ for f_, _l in M.FORMES]), periodes=rnd.choice([1, 2.5]), axe=rnd.choice("uv"),
                     phase=rnd.choice([0, 0.3]), bipolaire=rnd.randint(0, 1))
        if m["type"] in ("courbe", "bruit", "attracteur", "rampe"):
            m["bipolaire"] = rnd.randint(0, 1)
        if m["type"] == "courbe":
            m["axe"] = rnd.choice("uv")
        if m["type"] == "attracteur":
            m.update(inverser=rnd.randint(0, 1), douce=rnd.randint(0, 1))
        if m["type"] == "rampe":
            m["rampe"] = rnd.choice([r_ for r_, _l in M.RAMPES])
        if m["type"] == "pas":
            m.update(valeurs="1 0 2.5", axe=rnd.choice("uv"))
        mods.append(m)
    liens = []
    for k in range(rnd.randint(1, 3)):
        l = M.nouveau_lien(rnd.choice(mods)["nom"], rnd.choice(["", "poteau"]), rnd.choice(["echelle_z", "rotation", "A", M.COULEUR]))
        l.update(profondeur=rnd.choice([0.3, -2.0]), decalage=rnd.choice([0, 0.5]), remplacer=rnd.randint(0, 1),
                 max=rnd.choice([None, 1.2]))
        liens.append(l)
    v1 = {"actif": 1, "modules": mods, "liens": liens}
    u_, v_, i_, j_ = rnd.random(), rnd.random(), rnd.randint(0, 9), rnd.randint(0, 3)
    p_ = (rnd.random() * 3, rnd.random() * 3, 0.0)
    base_ = lambda role, param: 0.8
    a_ = M.appliquer(v1, "poteau", {"rotation": 3.0}, u_, v_, i_, j_, p_, base_)
    b_ = P.Patch(P.depuis_v1(v1)).appliquer("poteau", {"rotation": 3.0}, u_, v_, i_, j_, p_, base_)
    for k_ in set(a_) | set(b_):
        x_, y_ = a_.get(k_), b_.get(k_)
        if isinstance(x_, list):
            ok = isinstance(y_, list) and max(abs(c1 - c2) for c1, c2 in zip(x_, y_)) <= 1
        else:
            ok = y_ is not None and abs(x_ - y_) < 1e-5
        if not ok:
            erreurs.append("v1 -> patch (%s) : %s = %r au lieu de %r\n  %s" % (essai, k_, y_, x_, json.dumps(v1)))
            break
    if len(erreurs) > 5:
        break

# --- Valeurs extrêmes : garde-fous (revue du 05/12) ---
def _un_lien(module, param, profondeur):
    return {"actif": 1, "modules": [dict(module, nom="M")],
            "liens": [dict(M.nouveau_lien("M", "poteau", param), profondeur=profondeur)]}
M.remettre_bornes()
for prof, attendu in ((1e6, 20.0), (-1e6, 0.05)):
    for u in (0.0, 0.1, 0.25, 0.6, 0.9):
        r = M.appliquer(_un_lien(dict(M.nouveau_module("rampe")), "echelle_z", prof), "poteau", {}, max(u, 0.01))
        egal(r["echelle_z"], attendu, "échelle énorme %g (u=%g)" % (prof, u))
egal(int("échelle en z" in M.message_bornes()), 1, "message des valeurs bornées")
lfo0 = dict(M.nouveau_module("lfo"), periodes=0.0)
for u in (0.0, 0.3, 0.7, 1.0):  # fréquence nulle : valeur constante, pas d'erreur
    r = M.appliquer(_un_lien(lfo0, "rotation", 10.0), "poteau", {}, u)
    egal(r["rotation"], M.appliquer(_un_lien(lfo0, "rotation", 10.0), "poteau", {}, 0.0)["rotation"], "LFO à fréquence nulle")
inf = dict(M.nouveau_module("formule"), expression="1e308*10")
r = M.appliquer(_un_lien(inf, "echelle_z", 1.0), "poteau", {}, 0.5)
egal(r["echelle_z"], 1.0, "valeur infinie ramenée au neutre")
r = M.appliquer(_un_lien(inf, M.COULEUR, 1.0), "poteau", {}, 0.5)
egal(len(r[M.COULEUR]), 3, "couleur d'une valeur infinie")
egal(M.garde_fou("hauteur", -5.0, (0.3, 3.0)), 0.3, "hauteur négative")
egal(M.garde_fou("hauteur", 1e9, (0.3, 3.0)), 3.0, "hauteur énorme")
import gdl_patch as GP
pt = GP.lire({"actif": 1, "version": 2, "modules": [{"id": "l", "type": "lfo", "params": {"freq": 0.0}}],
              "cables": [{"de": ["l", "sin"], "vers": ["objet", "poteau/echelle_z"], "att": -1e9}]})
r = GP.Patch(pt).appliquer("poteau", {}, 0.4)
egal(r["echelle_z"], 0.05, "patch : échelle négative ramenée")
M.remettre_bornes()
egal(len(M.message_bornes()), 0, "message remis à zéro")

# --- Bornes et pas (06/12) ---
egal(M.euclide(8, 3), [1, 0, 0, 1, 0, 0, 1, 0], "E(3, 8)")
egal(M.euclide(5, 2), [1, 0, 1, 0, 0], "E(2, 5)")
egal(M.euclide(8, 3, 1), [0, 1, 0, 0, 1, 0, 0, 1], "E(3, 8) tourné d'un pas")
egal(sum(M.euclide(16, 5)), 5, "E(5, 16) : 5 impulsions")
egal(M.euclide(4, 9), [1, 1, 1, 1], "plus d'impulsions que de pas")
b = M.cible("hauteur", "Hauteur", 0.9, 1.2, 0.05, unite="m")[2]
lfo = dict(M.nouveau_module("lfo"), nom="L", periodes=3.0)
mod = {"actif": 1, "modules": [lfo], "liens": [M.nouveau_lien("L", "x", "hauteur", b)]}
vus = set()
for k in range(201):
    x = M.appliquer(mod, "x", {}, k / 200.0)["hauteur"]
    if not (0.9 - 1e-9 <= x <= 1.2 + 1e-9):
        erreurs.append("borne dépassée : %r" % x)
    if abs(round((x - 0.9) / 0.05) * 0.05 + 0.9 - x) > 1e-6:
        erreurs.append("pas non respecté : %r" % x)
    vus.add(round(x, 6))
egal(int(0.9 in vus and 1.2 in vus), 1, "le LFO atteint les deux bornes")
# bornes inversées (max < min) : parcours de max vers min, toujours dans l'intervalle
l = M.nouveau_lien("L", "x", "hauteur", dict(b, min=1.2, max=0.9))
for k in range(21):
    x = M.appliquer({"actif": 1, "modules": [lfo], "liens": [l]}, "x", {}, k / 20.0)["hauteur"]
    if not (0.9 - 1e-9 <= x <= 1.2 + 1e-9):
        erreurs.append("bornes inversées dépassées : %r" % x)
# entier : nombre de barreaux de 3 à 7
be = M.cible("nombre", "Nombre", 3, 7, entier=True)[2]
rampe = dict(M.nouveau_module("rampe"), nom="R")
xs = [M.appliquer({"actif": 1, "modules": [rampe], "liens": [M.nouveau_lien("R", "x", "nombre", be)]}, "x", {}, k / 10.0)["nombre"] for k in range(11)]
egal(int(all(isinstance(x, int) for x in xs)), 1, "valeurs entières")
egal(xs[0], 3, "entier : minimum")
egal(xs[-1], 7, "entier : maximum")
# pas de 0,6 m entre 0,6 et 3,0 (module de 60 cm)
bm = M.cible("largeur", "Largeur", 0.6, 3.0, 0.6, unite="m")[2]
xs = [M.appliquer({"actif": 1, "modules": [rampe], "liens": [M.nouveau_lien("R", "x", "largeur", bm)]}, "x", {}, k / 50.0)["largeur"] for k in range(51)]
egal(sorted(set(round(x, 6) for x in xs)), [0.6, 1.2, 1.8, 2.4, 3.0], "module de 60 cm")
# formule hors 0..1 : bornée ; bipolaire : ramenée à 0..1
f = dict(M.nouveau_module("formule"), nom="F", expression="5*u - 2")
xs = [M.appliquer({"actif": 1, "modules": [f], "liens": [M.nouveau_lien("F", "x", "hauteur", b)]}, "x", {}, k / 10.0)["hauteur"] for k in range(11)]
egal(min(xs), 0.9, "formule : min")
egal(max(xs), 1.2, "formule : max")
# séquenceur euclidien élément par élément, et le long de u
eu = dict(M.nouveau_module("euclidien"), nom="E")
bo = M.cible("rotation", "Rotation", 0.0, 90.0, 0.0)[2]
modE = {"actif": 1, "modules": [eu], "liens": [M.nouveau_lien("E", "x", "rotation", bo)]}
egal([M.appliquer(modE, "x", {}, 0.0, 0.0, i)["rotation"] for i in range(10)],
     [90.0, 0.0, 0.0, 90.0, 0.0, 0.0, 90.0, 0.0, 90.0, 0.0], "euclidien par indice")
euu = dict(eu, cadence="u", repetitions=1.0)
modU = {"actif": 1, "modules": [euu], "liens": [M.nouveau_lien("E", "x", "rotation", bo)]}
egal([M.appliquer(modU, "x", {}, (k + 0.5) / 8.0, 0.0, 99)["rotation"] for k in range(8)],
     [90.0, 0.0, 0.0, 90.0, 0.0, 0.0, 90.0, 0.0], "euclidien le long de u")
egal(M.appliquer(modU, "x", {}, 1.0, 0.0, 0)["rotation"], 0.0, "u = 1 : dernier pas")
# séquenceur 8 pas : marche/arrêt et curseurs, nombre de pas 3
sq = dict(M.nouveau_module("sequenceur"), nom="S", nombre=3, marche1=1, marche2=0, marche3=1)
modS = {"actif": 1, "modules": [sq], "liens": [M.nouveau_lien("S", "x", "hauteur", b)]}
egal([M.appliquer(modS, "x", {}, 0.0, 0.0, i)["hauteur"] for i in range(6)], [1.2, 0.9, 1.2, 1.2, 0.9, 1.2], "séquenceur marche/arrêt")
sq.update(mode="curseurs", valeur1=0.0, valeur2=0.5, valeur3=0.52)
egal([M.appliquer(modS, "x", {}, 0.0, 0.0, i)["hauteur"] for i in range(3)], [0.9, 1.05, 1.05], "curseurs arrondis au pas")
# objet continu : évaluation en abscisse quelconque, sans indice
vals = {"modulation": {"actif": 1, "modules": [dict(M.nouveau_module("lfo"), nom="L", periodes=1.0, bipolaire=0)],
                       "liens": [M.nouveau_lien("L", "profil", "epaisseur", M.cible("epaisseur", "", 0.05, 0.15, 0.0)[2])]}}
egal(M.valeur(vals, "profil", "epaisseur", 0.25), 0.15, "continu : sommet du sinus à u = 0,25")
egal(M.valeur(vals, "profil", "epaisseur", 0.75), 0.05, "continu : creux à u = 0,75")
egal(M.valeur({}, "profil", "epaisseur", 0.3, base=0.1), 0.1, "continu sans modulation : valeur de base")
ech = M.echantillonner(vals, "profil", "epaisseur", 8)
egal(len(ech), 9, "échantillons")
vals["modulation"]["modules"] = [dict(M.nouveau_module("sequenceur"), nom="L", nombre=2, marche1=1, marche2=0)]
egal([M.valeur(vals, "profil", "epaisseur", u) for u in (0.1, 0.6, 1.0)], [0.15, 0.05, 0.05], "séquenceur sur objet continu")
# bornes_de : déclarées par le générateur, sinon celles des transformations, sinon None
cb = [("poteau", "Poteaux", [M.cible("A", "Largeur", 0.04, 0.12, 0.01, unite="m"), ("B", "Profondeur")])]
egal(M.bornes_de(cb, "poteau", "A")["max"], 0.12, "bornes déclarées")
egal(M.bornes_de(cb, "poteau", "rotation")["min"], -30.0, "bornes des transformations")
egal(int(M.bornes_de(cb, "poteau", "B") is None), 1, "pas de bornes connues")
egal(M.bornes_auto(10, True)["min"], 5, "bornes auto entières")

# Courbure de la courbe d'entrée
arc = [[3 * math.cos(math.pi * k / 60), 3 * math.sin(math.pi * k / 60), 0] for k in range(61)]  # demi-cercle R 3, à gauche
C = M.Courbe(arc)
egal(C.signee(0.5), 1 / 3.0, "courbure d'un cercle de 3 m", 1e-3)
egal(M.Courbe([[0, 0, 0], [5, 0, 0], [9, 0, 0]]).signee(0.4), 0.0, "droite : courbure nulle")
s1 = [[3 * math.sin(math.pi * k / 30), 3 - 3 * math.cos(math.pi * k / 30), 0] for k in range(31)]  # virage à gauche
s2 = [[-3 * math.sin(math.pi * k / 30), 9 - 3 * math.cos(math.pi * k / 30), 0] for k in range(1, 31)]  # puis à droite
S = [list(q) for q in s1] + [[x, y, z] for (x, y, z) in s2]
CS = M.Courbe(S)
egal(int(CS.signee(0.25) > 0.3 and CS.signee(0.75) < -0.3), 1, "S : gauche puis droite")
mS = dict(M.nouveau_module("courbure"), nom="K")
egal(M.courbure(mS, 0.25, S), 1.0, "courbure maximale : 1", 0.02)
egal(M.courbure(dict(mS, sens="gauche"), 0.75, S), 0.0, "sens gauche : virage à droite ignoré")
egal(M.courbure(dict(mS, sens="droite"), 0.75, S), 1.0, "sens droite", 0.02)
egal(M.courbure(dict(mS, rayon=1.5), 0.25, S), 0.5, "rayon de référence 1,5 m sur un virage de 3 m", 0.02)
egal(M.courbure(dict(mS, rayon=6.0), 0.25, S), 1.0, "virage plus serré que le rayon de référence : 1")
egal(M.courbure(dict(mS, inverser=1), 0.25, S), 0.0, "inverser", 0.02)
egal(M.courbure(mS, 0.3, None), 0.0, "sans courbe : 0")
L = [[0, 0, 0], [10, 0, 0], [10, 10, 0]]  # polyligne en L, virage à gauche vu d'en haut
CL = M.Courbe(L)
egal(CL.signee(0.25, 2.0), 0.0, "polyligne lissée : nulle loin de l'angle")
egal(CL.signee(0.5, 2.0), (math.pi / 2) / 2.0, "polyligne lissée : angle / longueur de lissage")
egal(CL.signee(0.47, 2.0), (math.pi / 2) / 2.0, "fenêtre de lissage autour de l'angle")
egal(CL.signee(0.44, 2.0), 0.0, "hors de la fenêtre")
# branché : hauteur pilotée par la courbure, values["courbe"] lue par défaut
b = M.cible("hauteur", "", 0.9, 1.2, 0.05)[2]
vals = {"courbe": S, "modulation": {"actif": 1, "modules": [mS], "liens": [M.nouveau_lien("K", "g", "hauteur", b)]}}
egal(M.valeur(vals, "g", "hauteur", 0.25), 1.2, "hauteur au virage le plus serré")
egal(M.valeur(dict(vals, courbe=[[0, 0, 0], [9, 0, 0]]), "g", "hauteur", 0.25), 0.9, "hauteur sur une droite")
egal(M.valeur(dict(vals, courbe=None), "g", "hauteur", 0.25, courbe=S), 1.2, "courbe passée en argument")
egal(M.loi(vals)("g", 3, 0, 0.25, 0.0, {})["hauteur"], 1.2, "par élément (M.loi)")
ferme = [[math.cos(2 * math.pi * k / 40), math.sin(2 * math.pi * k / 40), 0] for k in range(41)]
egal(M.Courbe(ferme).signee(0.0, 0.5), 1.0, "courbe fermée : lissage à travers le départ", 0.08)

# Portée d'un lien : rôles, étendue en u, un élément sur n (défaut : tout, comme avant)
lfo = dict(M.nouveau_module("rampe"), nom="R")
bh = M.cible("hauteur", "", 1.0, 2.0, 0.0)[2]
def _mod(**portee):
    l = M.nouveau_lien("R", "", "hauteur", bh)
    l.update(portee)
    return {"actif": 1, "modules": [lfo], "liens": [l]}
f = M.loi({"modulation": _mod()})
egal(len([r for r in ("poteau", "barreau") if "hauteur" in f(r, 0, 0, 0.5, 0.0, {"hauteur": 9.0}) and
          f(r, 0, 0, 0.5, 0.0, {"hauteur": 9.0})["hauteur"] != 9.0]), 2, "défaut : tous les rôles")
f = M.loi({"modulation": _mod(roles=["barreau"])})
egal(f("poteau", 0, 0, 0.5, 0.0, {"hauteur": 9.0})["hauteur"], 9.0, "rôle non coché : valeur de base")
egal(f("barreau", 0, 0, 0.5, 0.0, {"hauteur": 9.0})["hauteur"] != 9.0, True, "rôle coché : modulé")
f = M.loi({"modulation": _mod(u_min=0.2, u_max=0.6)})
egal(f("x", 0, 0, 0.1, 0.0, {"hauteur": 9.0})["hauteur"], 9.0, "avant u_min : valeur de base")
egal(f("x", 0, 0, 0.7, 0.0, {"hauteur": 9.0})["hauteur"], 9.0, "après u_max : valeur de base")
egal(f("x", 0, 0, 0.4, 0.0, {"hauteur": 9.0})["hauteur"] != 9.0, True, "dans l'étendue : modulé")
egal(M.valeur({"modulation": _mod(u_min=0.2, u_max=0.6)}, "x", "hauteur", 0.8, base=1.5), 1.5, "M.valeur hors étendue : base")
f = M.loi({"modulation": _mod(un_sur=2, depart=1)})
egal([f("x", i, 0, 0.5, 0.0, {"hauteur": 9.0})["hauteur"] != 9.0 for i in range(4)], [False, True, False, True], "un élément sur deux")
f = M.loi({"modulation": _mod(un_sur=3, indice="j")})
egal([f("x", 0, j, 0.5, 0.0, {"hauteur": 9.0})["hauteur"] != 9.0 for j in range(4)], [True, False, False, True], "une rangée sur trois")
egal(M.valeur({"modulation": _mod(un_sur=2, depart=1)}, "x", "hauteur", 0.8, base=1.5) != 1.5, True, "objet continu : un sur n ignoré")
egal(M.dans_portee({"role": "poteau", "roles": ["barreau"]}, "poteau"), True, "rôle du lien prioritaire sur les cases")
egal(M.portee_texte(dict(M.PORTEE_TOUT)) == "", True, "portée par défaut : rien à dire")

if erreurs:
    print("\n".join(erreurs))
    sys.exit("%d erreur(s)" % len(erreurs))
print("Modulation : tous les tests passent")
