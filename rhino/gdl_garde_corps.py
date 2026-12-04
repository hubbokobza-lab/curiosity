# -*- coding: utf-8 -*-
"""Garde-corps posé le long d'une courbe Rhino.

Dans Archicad, le garde-corps est un outil : il place ses composants (poteaux, main courante,
lisses, panneaux) et leur passe sa géométrie par des globales RAILING* (gdl/hote.py). Ici,
on fait de même : la courbe est découpée en polyligne, chaque composant GDL de la bibliothèque
(Bibliothèque Objets 27 / 1.9 Garde-corps 27) est exécuté avec son contexte d'hôte, puis l'ensemble forme
un seul bloc, éditable comme les autres objets de Curiosity (commande Curiosity, objet sélectionné).

La polyligne est stockée dans les paramètres de l'objet (clé « courbe », en mètres, relative au
point d'insertion) : déplacer ou tourner le bloc déplace le garde-corps, modifier ses options
le reconstruit sur le même tracé.
"""
from __future__ import division, print_function, absolute_import
import math, os, unicodedata
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_core as core
from gdl_core import P
import gdl_lib
import gdl_scene
from gdl import hote

ID = "GARDE-CORPS"
PREFIX = ID + ":"
CATEGORIE = "Garde-corps"

# Composants Archicad (nom de l'objet -> libellé). Poteau profilé et garde-corps profilé demandent
# un profil complexe Archicad (REQUEST « Profile_default_boundingbox ») : non proposés.
POTEAUX = [("Poteau de garde-corps 27", "Poteau de garde-corps"), ("Poteau fer coulé 27", "Poteau fer coulé"),
           ("Poteau par révolution 27", "Poteau par révolution"), ("Pilastre 27", "Pilastre")]
LISSES = [("Lisse 27", "Lisse"), ("Lisse profilée 27", "Lisse profilée")]
PANNEAUX = [("Panneau de garde-corps 27", "Panneau de garde-corps"), ("Panneau de mur 27", "Panneau de mur")]
AUCUN = ""

# Types proposés dans le sélecteur : réglages de départ (tout reste modifiable dans les options)
PRESETS = {
    "Panneaux": {"panneau": "Panneau de garde-corps 27"},
    "Lisses": {"panneau": AUCUN, "nb_lisses": 3},
    "Barreaux": {"panneau": AUCUN, "barreau": "Poteau de garde-corps 27", "nb_lisses": 1},
    "Fonte": {"poteau": "Poteau fer coulé 27", "main_courante": "Lisse profilée 27", "panneau": AUCUN,
              "barreau": "Poteau fer coulé 27", "nb_lisses": 1, "entraxe": 1.2},
}
VIGNETTE = {"Panneaux": "Panneau de garde-corps 27", "Lisses": "Lisse 27", "Barreaux": "Poteau de garde-corps 27",
            "Fonte": "Poteau fer coulé 27"}


def _choix(liste, aucun=None):
    opts = ([(AUCUN, aucun)] if aucun else []) + list(liste)
    return opts


GENERAL = [
    P("hauteur", "Hauteur", "length", 1.0, 0.3, 3.0),
    P("entraxe", "Entraxe maximal des poteaux", "length", 1.5, 0.2, 10.0),
]


def _tabs():
    return [
        ("Poteaux", [
            P("poteau", "Poteau", "choice", "Poteau de garde-corps 27", options=_choix(POTEAUX, "Aucun")),
            P("poteaux_sommets", "Poteau à chaque angle", "bool", 1),
        ]),
        ("Main courante et lisses", [
            P("main_courante", "Main courante", "choice", "Lisse 27", options=_choix(LISSES, "Aucune")),
            P("lisse", "Lisses intermédiaires", "choice", "Lisse 27", options=_choix(LISSES)),
            P("nb_lisses", "Nombre de lisses", "int", 0, 0, 12),
            P("z_lisses", "Hauteur de la lisse basse", "length", 0.12, 0.0, 3.0),
        ]),
        ("Remplissage", [
            P("panneau", "Panneau", "choice", AUCUN, options=_choix(PANNEAUX, "Aucun")),
            P("panneau_bas", "Bas du panneau", "length", 0.1, 0.0, 3.0),
            P("panneau_retrait", "Retrait sous la main courante", "length", 0.1, 0.0, 3.0),
            P("barreau", "Barreaux", "choice", AUCUN, options=_choix(POTEAUX, "Aucun")),
            P("espacement", "Espacement des barreaux", "length", 0.11, 0.05, 1.0),
        ]),
    ]


# ----------------------------------------------------------------------------
# Composants GDL
# ----------------------------------------------------------------------------
def _run(nom, ctx):
    """Exécute un composant avec son contexte d'hôte -> [(géométrie, couleur, kind)] en mètres."""
    lib = gdl_lib.library()
    part = lib.find(nom)
    if part is None:
        print("Garde-corps : composant « %s » introuvable dans la bibliothèque." % nom)
        return []
    from gdl.interp import Interpreter
    scene = Interpreter(lib).run_part(part, hote=ctx)
    # Les composants tracent parfois un tube vide (un seul point utile : extrémité non dessinée) :
    # rien à convertir, ce n'est pas un échec.
    scene.shapes = [s for s in scene.shapes
                    if not (s.kind == "tube" and len(set(tuple(q[:3]) for q in s.params["path"][1:-1])) < 2)]
    geos, failed = gdl_scene.scene_to_geometry(scene)
    if failed or scene.report["errors"]:
        print("Garde-corps %s : %d formes, non converties %s, erreurs %d"
              % (nom, len(scene.shapes), failed, len(scene.report["errors"])))
    return [g for g in geos if g[2] != "guide"]


def _place(items, xf):
    out = []
    for geo, rgb, kind in items:
        g = geo.Duplicate()
        g.Transform(xf)
        out.append((g, rgb, kind))
    return out


def _repere(p, d):
    """Transformation : origine en p, axe x selon la direction horizontale d."""
    ang = math.atan2(d.Y, d.X)
    return rg.Transform.Multiply(rg.Transform.Translation(p.X, p.Y, p.Z),
                                 rg.Transform.Rotation(ang, rg.Vector3d.ZAxis, rg.Point3d.Origin))


def _points(values):
    pts = [rg.Point3d(*q) for q in values.get("courbe") or []]
    out = []
    for p in pts:  # sommets confondus retirés
        if not out or out[-1].DistanceTo(p) > 1e-6:
            out.append(p)
    return out


def _ferme(pts):
    return len(pts) > 3 and pts[0].DistanceTo(pts[-1]) < 1e-6


def _poteaux(pts, entraxe, sommets=True):
    """Positions et directions des poteaux le long de la polyligne : [(point, direction)].

    sommets : un poteau à chaque angle ; sinon les poteaux sont répartis sur la longueur totale."""
    ferme = _ferme(pts)
    out = []
    if sommets:
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            v = b - a
            n = max(1, int(math.ceil(v.Length / entraxe - 1e-9)))
            for k in range(n):
                out.append((a + v * (k / n), v))
        if not ferme:
            out.append((pts[-1], pts[-1] - pts[-2]))
        return out
    pl = rg.PolylineCurve(pts)
    L = pl.GetLength()
    n = max(1, int(math.ceil(L / entraxe - 1e-9)))
    for k in range(n + (0 if ferme else 1)):
        ok, t = pl.LengthParameter(L * k / n)
        out.append((pl.PointAt(t), pl.TangentAt(t)))
    return out


def _travees(pts, posts):
    """Couples de poteaux consécutifs sur un même segment droit (les panneaux ne tournent pas)."""
    out = []
    seq = list(posts)
    if _ferme(pts) and seq:
        seq.append(seq[0])
    for (a, _da), (b, _db) in zip(seq, seq[1:]):
        out.append((a, b))
    return out


def build(values):
    pts = _points(values)
    if len(pts) < 2:
        return []
    h = float(values.get("hauteur") or 1.0)
    entraxe = max(0.2, float(values.get("entraxe") or 1.5))
    out = []
    posts = _poteaux(pts, entraxe, bool(values.get("poteaux_sommets", 1)))

    # Poteaux : exécutés une fois, puis copiés
    if values.get("poteau"):
        geo = _run(values["poteau"], hote.poteau(h))
        for p, d in posts:
            out.extend(_place(geo, _repere(p, d)))

    # Main courante et lisses : une lisse continue sur toute la polyligne
    if values.get("main_courante"):
        ctx = hote.lisse([(p.X, p.Y, p.Z + h) for p in pts], hote.RAILING_TOPRAIL)
        out.extend(_run(values["main_courante"], ctx))
    n = int(values.get("nb_lisses") or 0)
    if n > 0 and values.get("lisse"):
        z0 = float(values.get("z_lisses") or 0.0)
        z1 = h - (h - z0) / (n + 1) if values.get("main_courante") else h
        for k in range(n):
            z = z0 + (z1 - z0) * (k / max(1, n - 1)) if n > 1 else z0
            ctx = hote.lisse([(p.X, p.Y, p.Z + z) for p in pts], hote.RAILING_RAIL)
            out.extend(_run(values["lisse"], ctx))

    # Panneaux et barreaux, travée par travée
    zb = float(values.get("panneau_bas") or 0.0)
    zh = h - float(values.get("panneau_retrait") or 0.0)
    cache = {}
    if values.get("panneau") and zh > zb:
        for a, b in _travees(pts, posts):
            v = b - a
            L = round(math.hypot(v.X, v.Y), 3)
            if L < 0.05:
                continue
            if L not in cache:
                cache[L] = _run(values["panneau"], hote.panneau(L, zb, zh))
            out.extend(_place(cache[L], _repere(a, v)))
    if values.get("barreau"):
        esp = max(0.05, float(values.get("espacement") or 0.11))
        zbas = float(values.get("z_lisses") or 0.0) if n > 0 else zb
        hb = h - zbas  # du bas jusque sous la main courante (le haut du barreau s'y engage)
        if hb > 0.05:
            geo = _run(values["barreau"], hote.poteau(hb, hote.POST_BALUSTER))
            for a, b in _travees(pts, posts):
                v = b - a
                L = v.Length
                m = int(L / esp)
                for k in range(1, m + 1):
                    t = k / (m + 1)
                    p = a + v * t
                    out.extend(_place(geo, _repere(p + rg.Vector3d(0, 0, zbas), v)))
    return out


def spec(preset=None):
    tabs = _tabs()
    base = PRESETS.get(preset or "", {})
    for p in GENERAL + [q for _t, ps in tabs for q in ps]:
        if p.name in base:
            p.default = base[p.name]

    def constrain(values, changed=""):
        return values

    return {
        "id": ID, "name": "Garde-corps" + (" " + preset if preset else ""),
        "dialog_title": "Options du garde-corps", "general": list(GENERAL), "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer,
        "meta": {"source": "Composants 1.9 Garde-corps d'Archicad 28, assemblés par Curiosity",
                 "licence": "CC BY 4.0, (c) GRAPHISOFT, interprété et modifié"},
    }


# ----------------------------------------------------------------------------
# Sélecteur
# ----------------------------------------------------------------------------
def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    lib = gdl_lib.library()
    fam = []
    for nom in ("Panneaux", "Lisses", "Barreaux", "Fonte"):
        part = lib.find(VIGNETTE[nom])
        if part is None:
            continue  # composants absents (bibliothèque sans garde-corps)
        fam.append((nom, PREFIX + nom, part.path, "Essentiel", gdl_lib.ARCHICAD))
    return {CATEGORIE: {"Garde-corps": fam}} if fam else {}


# ----------------------------------------------------------------------------
# Pose le long d'une courbe
# ----------------------------------------------------------------------------
def polyligne(crv, doc):
    """Courbe Rhino -> sommets en mètres (arcs et courbes libres découpés)."""
    k = core.unit_factor(doc)
    ok, pl = crv.TryGetPolyline()
    if not ok:
        tol = 0.01 * k  # écart maximal de 1 cm à la courbe
        pc = crv.ToPolyline(tol, math.radians(5.0), 0.0, 0.0)
        if pc is None:
            return None
        pl = pc.ToPolyline()
    return [(p.X / k, p.Y / k, p.Z / k) for p in pl]


def creer(spec_):
    doc = sc.doc
    cid = rs.GetObject("Courbe du garde-corps (le garde-corps est posé sur la courbe)", rs.filter.curve,
                       preselect=True)
    if not cid:
        return None
    crv = rs.coercecurve(cid)
    pts = polyligne(crv, doc)
    if not pts or len(pts) < 2:
        rs.MessageBox("Courbe inutilisable pour un garde-corps.")
        return None
    o = pts[0]
    values = core.defaults_of(spec_["tabs"], spec_["general"])
    values["courbe"] = [[round(x - o[0], 6), round(y - o[1], 6), round(z - o[2], 6)] for (x, y, z) in pts]
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    idx, _name = core.ensure_definition(doc, spec_, values)
    k = core.unit_factor(doc)
    xf = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    new_id = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Views.Redraw()
    return new_id
