# -*- coding: utf-8 -*-
"""Garde-corps posé le long d'une courbe Rhino.

Dans Archicad, le garde-corps est un outil : il place ses composants (poteaux, main courante,
lisses, panneaux) et leur passe sa géométrie par des globales RAILING* (gdl/hote.py). Ici,
on fait de même : la courbe est découpée en polyligne et chaque rôle (poteau, main courante, lisse,
panneau, barreau) est un bloc réparti par gdl_repartition. Par défaut, ce bloc est le composant GDL
de la bibliothèque (Bibliothèque Objets 27 / 1.9 Garde-corps 27) exécuté avec son contexte d'hôte ;
on peut le remplacer par n'importe quel bloc du modèle ou par une géométrie sélectionnée.
L'ensemble forme un seul bloc, éditable comme les autres objets de Curiosity (commande Curiosity,
objet sélectionné).

La polyligne est stockée dans les paramètres de l'objet (clé « courbe », en mètres, relative au
point d'insertion) : déplacer ou tourner le bloc déplace le garde-corps, modifier ses options
le reconstruit sur le même tracé.
"""
from __future__ import division, print_function, absolute_import
import math, os, json, unicodedata
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_core as core
from gdl_core import P
import gdl_lib
import gdl_scene
import gdl_repartition as R
from gdl import hote

ID = "GARDE-CORPS"
PREFIX = ID + ":"
CATEGORIE = "Garde-corps"
# Version du générateur : à monter à chaque correction de la géométrie (le nom des blocs change, un
# garde-corps posé avant est reconstruit à sa prochaine modification).
# 2 : poteaux répartis le long d'une courbe libre (plus un poteau par sommet du découpage) ;
#     panneaux qui suivent la pente du tracé.
# 3 : barreaux arrêtés sous la main courante (bosses du type Fonte).
VERSION = "3"

# Composants Archicad (nom de l'objet -> libellé). Poteau profilé et garde-corps profilé demandent
# un profil complexe Archicad (REQUEST « Profile_default_boundingbox ») : non proposés.
POTEAUX = [("Poteau de garde-corps 27", "Poteau de garde-corps"), ("Poteau fer coulé 27", "Poteau fer coulé"),
           ("Poteau par révolution 27", "Poteau par révolution"), ("Pilastre 27", "Pilastre")]
LISSES = [("Lisse 27", "Lisse"), ("Lisse profilée 27", "Lisse profilée")]
PANNEAUX = [("Panneau de garde-corps 27", "Panneau de garde-corps"), ("Panneau de mur 27", "Panneau de mur")]
AUCUN = ""
COMPOSANTS = set(n for n, _l in POTEAUX + LISSES + PANNEAUX)
ROLES = ("poteau", "main_courante", "lisse", "panneau", "barreau")
AUTRE = "gdl"  # onglet Variation : paramètre du composant GDL
G = R.GDL

# Types proposés dans le sélecteur : réglages de départ (tout reste modifiable dans les options)
PRESETS = {
    "Panneaux": {"panneau": G + "Panneau de garde-corps 27"},
    "Lisses": {"panneau": AUCUN, "nb_lisses": 3},
    "Barreaux": {"panneau": AUCUN, "barreau": G + "Poteau de garde-corps 27", "nb_lisses": 1},
    "Fonte": {"poteau": G + "Poteau fer coulé 27", "main_courante": G + "Lisse profilée 27", "panneau": AUCUN,
              "barreau": G + "Poteau fer coulé 27", "nb_lisses": 1, "entraxe": 1.2},
}
VIGNETTE = {"Panneaux": "Panneau de garde-corps 27", "Lisses": "Lisse 27", "Barreaux": "Poteau de garde-corps 27",
            "Fonte": "Poteau fer coulé 27"}


GENERAL = []  # tout est dans les onglets : Tracé / Éléments / Variation / Finitions


def _vignette(role):
    """Aperçu d'un composant dans le choix de bloc : exécuté avec un contexte d'hôte type."""
    def f(nom):
        ctx = {"poteau": hote.poteau(1.0), "barreau": hote.poteau(1.0, hote.POST_BALUSTER),
               "panneau": hote.panneau(1.0, 0.1, 0.9),
               "lisse": hote.lisse([(0, 0, 0), (1, 0, 0)], hote.RAILING_RAIL),
               "main_courante": hote.lisse([(0, 0, 0), (1, 0, 0)], hote.RAILING_TOPRAIL)}.get(role)
        if nom not in COMPOSANTS:
            ctx = None  # autre objet Curiosity : contexte par défaut
        return _run(nom, ctx)
    return f


def _source_variee(values):
    return values.get(values.get("loi_role") or "") or ""


def _tabs():
    import gdl_fenetre as F
    return [
        ("Tracé", [
            P("hauteur", "Hauteur du garde-corps", "length", 1.0, 0.3, 3.0),
            P("entraxe", "Écart maximal entre poteaux", "length", 1.5, 0.2, 10.0),
            P("poteaux_sommets", "Un poteau à chaque angle", "bool", 1),
        ]),
        ("Éléments", [
            F.choix_bloc("poteau", "Poteaux", POTEAUX, _vignette("poteau"), "Aucun poteau",
                         G + "Poteau de garde-corps 27"),
            F.choix_bloc("main_courante", "Main courante", LISSES, _vignette("main_courante"), "Aucune",
                         G + "Lisse 27"),
            F.choix_bloc("lisse", "Lisses intermédiaires", LISSES, _vignette("lisse"), None, G + "Lisse 27"),
            P("nb_lisses", "Nombre de lisses intermédiaires", "int", 0, 0, 12),
            F.choix_bloc("panneau", "Panneaux", PANNEAUX, _vignette("panneau"), "Aucun panneau", AUCUN),
            F.choix_bloc("barreau", "Barreaux", POTEAUX, _vignette("barreau"), "Aucun barreau", AUCUN),
            P("espacement", "Écart entre barreaux", "length", 0.11, 0.05, 1.0),
        ]),
        ("Variation", [
            P("loi_role", "Élément qui varie", "choice", "",
              options=[("", "Aucune variation"), ("poteau", "Poteaux"), ("barreau", "Barreaux"), ("panneau", "Panneaux")]),
            F.parametre_loi("loi_param", "Paramètre qui varie", _source_variee),
            P("loi_type", "Loi", "choice", "lineaire", options=list(R.LOIS)),
            P("loi_a", "Valeur au début", "real", 0.0),
            P("loi_b", "Valeur à la fin", "real", 1.0),
            F.graphe_loi("loi_apercu", "Évolution le long du garde-corps", lois),
            core.avance(P("loi_pas", "Arrondi des valeurs (0 : aucun)", "real", 0.0)),
            core.avance(P("loi_graphe", "Courbe : points début:valeur (0 à 1)", "string", "0:0 0.5:1 1:0")),
            core.avance(P("loi_periodes", "Sinus : nombre d'ondulations", "real", 2.0)),
            core.avance(P("loi_x", "Point attracteur : x depuis le départ", "length", 0.0, -1000.0, 1000.0)),
            core.avance(P("loi_y", "Point attracteur : y depuis le départ", "length", 0.0, -1000.0, 1000.0)),
            core.avance(P("loi_rayon", "Point attracteur : rayon d'influence", "length", 2.0, 0.01, 1000.0)),
            core.avance(P("loi_graine", "Aléatoire : tirage n°", "int", 1, 0, 99999)),
        ]),
        ("Finitions", [
            P("panneau_bas", "Garde au sol des panneaux", "length", 0.1, 0.0, 3.0),
            P("panneau_retrait", "Jour sous la main courante", "length", 0.1, 0.0, 3.0),
            P("z_lisses", "Hauteur de la lisse basse", "length", 0.12, 0.0, 3.0),
        ]),
    ]


def lois(values):
    """La loi réglée dans l'onglet Variation, au format de gdl_repartition (liste, extensible)."""
    role = values.get("loi_role") or ""
    param = values.get("loi_param") or ""
    if param == AUTRE:
        param = (values.get("loi_param_gdl") or "").strip()
    if not role or not param:
        return []
    return [{"role": role, "param": param, "type": values.get("loi_type") or "lineaire",
             "a": values.get("loi_a", 0.0), "b": values.get("loi_b", 1.0), "pas": values.get("loi_pas", 0.0),
             "points": values.get("loi_graphe"), "periodes": values.get("loi_periodes", 1.0),
             "attracteur": [values.get("loi_x", 0.0), values.get("loi_y", 0.0), 0.0],
             "rayon": values.get("loi_rayon", 1.0), "graine": values.get("loi_graine", 0)}]


# ----------------------------------------------------------------------------
# Composants GDL
# ----------------------------------------------------------------------------
def _run(nom, ctx, parametres=None):
    """Exécute un composant avec son contexte d'hôte -> [(géométrie, couleur, kind)] en mètres.
    parametres : valeurs imposées à des paramètres du composant (loi de variation)."""
    lib = gdl_lib.library()
    part = lib.find(nom)
    if part is None:
        print("Garde-corps : composant « %s » introuvable dans la bibliothèque." % nom)
        return []
    from gdl.interp import Interpreter
    scene = Interpreter(lib).run_part(part, overrides=parametres or None, hote=ctx)
    # Les composants tracent parfois un tube vide (un seul point utile : extrémité non dessinée) :
    # rien à convertir, ce n'est pas un échec.
    scene.shapes = [s for s in scene.shapes
                    if not (s.kind == "tube" and len(set(tuple(q[:3]) for q in s.params["path"][1:-1])) < 2)]
    geos, failed = gdl_scene.scene_to_geometry(scene)
    if failed or scene.report["errors"]:
        print("Garde-corps %s : %d formes, non converties %s, erreurs %d"
              % (nom, len(scene.shapes), failed, len(scene.report["errors"])))
    return [g for g in geos if g[2] != "guide"]


_EPAISSEUR = {}


def _epaisseur(source):
    """Hauteur (m) d'une main courante GDL sous sa ligne d'appui : la lisse est tracée sous les
    points qu'on lui donne. Mesurée une fois par composant sur une lisse droite de 1 m."""
    nom = R.nature(source)[1]
    if nom not in _EPAISSEUR:
        bb = rg.BoundingBox.Empty
        for g in _run(nom, hote.lisse([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], hote.RAILING_TOPRAIL)):
            bb.Union(g[0].GetBoundingBox(True))
        _EPAISSEUR[nom] = max(0.0, -bb.Min.Z) if bb.IsValid else 0.0
    return _EPAISSEUR[nom]


def _points(values):
    pts = [rg.Point3d(*q) for q in values.get("courbe") or []]
    out = []
    for p in pts:  # sommets confondus retirés
        if not out or out[-1].DistanceTo(p) > 1e-6:
            out.append(p)
    return out


def _ferme(pts):
    return len(pts) > 3 and pts[0].DistanceTo(pts[-1]) < 1e-6


def _travees(pts, posts):
    """Couples de poteaux consécutifs sur un même segment droit (les panneaux ne tournent pas)."""
    out = []
    seq = list(posts)
    if _ferme(pts) and seq:
        seq.append(seq[0])
    for (a, _da), (b, _db) in zip(seq, seq[1:]):
        out.append((a, b))
    return out


class _Pose(object):
    """Pose des éléments d'un rôle : composant GDL (une définition par taille et par jeu de
    paramètres) ou bloc du modèle (ajusté à la cellule). La loi de variation donne, pour chaque
    occurrence, des transformations et des paramètres GDL."""
    def __init__(self, doc, out, pts, loi):
        self.doc, self.out, self.k = doc, out, core.unit_factor(doc)
        self.loi = loi
        self.compte = {}
        self.courbe = rg.PolylineCurve(pts)
        self.L = max(1e-9, self.courbe.GetLength())

    def gdl(self, source):
        return R.nature(source)[0] == "gdl"

    def abscisse(self, p):
        """Position normalisée (0..1) du point p le long du tracé."""
        ok, t = self.courbe.ClosestPoint(p)
        dom = self.courbe.Domain
        return self.courbe.GetLength(rg.Interval(dom.Min, t)) / self.L if ok and t > dom.Min else 0.0

    def poser(self, role, source, xf, ctx=None, cle=None, cellule=None, p=None, taille=None):
        """xf : repère de l'élément (mètres). Composant GDL : exécuté avec ctx. Bloc : ajusté à
        cellule = (X, Z, mode) exprimée dans ce repère. p : position pour la loi de variation.
        taille : dimensions GDL (A, B, ZZYZX) imposées à un objet Curiosity qui n'est pas un composant
        de garde-corps."""
        i = self.compte.get(role, 0)
        self.compte[role] = i + 1
        vals = {}
        if p is not None:
            vals = self.loi(role, i, 0, self.abscisse(p), 0.0, {}, p)
        param = R.parametres_gdl(vals)
        xf = rg.Transform.Multiply(xf, R.transformation(vals))
        if self.gdl(source) and taille and R.nature(source)[1] not in COMPOSANTS:
            for n, v in taille.items():  # autre objet Curiosity : mis à la taille de sa place
                param.setdefault(n, v)
        if self.gdl(source):
            d = R.definition(self.doc, source, lambda nom: _run(nom, ctx, param),
                             [cle, sorted(param.items())] if param else cle)
            if d is not None:
                self.out.append(R.reference(d, xf, self.k))
            return
        d = R.definition(self.doc, source)
        if d is None:
            return
        if cellule is not None:
            X, Z, mode = cellule
            xf = rg.Transform.Multiply(xf, R.ajuste(d, self.k, rg.Point3d.Origin, X, rg.Vector3d(0, 1, 0), Z, mode))
        self.out.append(R.reference(d, xf, self.k))


def build(values):
    pts = _points(values)
    if len(pts) < 2:
        return []
    doc = sc.doc
    h = float(values.get("hauteur") or 1.0)
    entraxe = max(0.2, float(values.get("entraxe") or 1.5))
    out = []
    pose = _Pose(doc, out, pts, R.loi(lois(values)))
    posts = R.le_long(pts, entraxe, sommets=bool(values.get("poteaux_sommets", 1)))
    X1, Y1 = rg.Vector3d(1, 0, 0), rg.Vector3d(0, 1, 0)

    # Poteaux : un bloc posé à chaque position (un bloc du modèle est mis à la hauteur)
    src = values.get("poteau")
    if R.nature(src)[0]:
        for p, d in posts:
            pose.poser("poteau", src, R.repere(p, d), hote.poteau(h), ("poteau", round(h, 4)),
                       (X1, rg.Vector3d(0, 0, h), "z"), p, {"ZZYZX": h})

    # Main courante et lisses. Composant GDL : une lisse continue sur toute la polyligne (angles
    # raccordés). Bloc : un bloc par segment, étiré sur sa longueur.
    def lisse(source, z, kind, nom):
        if pose.gdl(source):
            q = [(p.X, p.Y, p.Z + z) for p in pts]
            pose.poser(nom, source, rg.Transform.Identity, hote.lisse(q, kind),
                       (nom, [[round(c, 4) for c in t] for t in q]))
            return
        for a, b in zip(pts, pts[1:]):
            v = b - a
            pose.poser(nom, source, R.repere(a + rg.Vector3d(0, 0, z), v), cellule=(X1 * v.Length, None, "x"))

    if R.nature(values.get("main_courante"))[0]:
        lisse(values["main_courante"], h, hote.RAILING_TOPRAIL, "main courante")
    n = int(values.get("nb_lisses") or 0)
    if n > 0 and R.nature(values.get("lisse"))[0]:
        z0 = float(values.get("z_lisses") or 0.0)
        z1 = h - (h - z0) / (n + 1) if values.get("main_courante") else h
        for j in range(n):
            z = z0 + (z1 - z0) * (j / max(1, n - 1)) if n > 1 else z0
            lisse(values["lisse"], z, hote.RAILING_RAIL, "lisse")

    # Panneaux et barreaux, travée par travée
    zb = float(values.get("panneau_bas") or 0.0)
    zh = h - float(values.get("panneau_retrait") or 0.0)
    src = values.get("panneau")
    if R.nature(src)[0] and zh > zb:
        for a, b in _travees(pts, posts):
            v = b - a
            L = round(math.hypot(v.X, v.Y), 3)
            if L < 0.05:
                continue
            milieu = a + v * 0.5
            # tracé en pente : le panneau suit la pente de sa travée (cisaillement vertical), au lieu de
            # rester horizontal et de s'enfoncer dans le sol du côté bas
            pente = rg.Transform.Shear(rg.Plane.WorldXY, rg.Vector3d(1, 0, (b.Z - a.Z) / L),
                                       rg.Vector3d(0, 1, 0), rg.Vector3d(0, 0, 1))
            if pose.gdl(src):
                xf = R.repere(a + rg.Vector3d(0, 0, 0 if R.nature(src)[1] in COMPOSANTS else zb), v)
                pose.poser("panneau", src, rg.Transform.Multiply(xf, pente),
                           hote.panneau(L, zb, zh), ("panneau", L, zb, zh), p=milieu, taille={"A": L, "ZZYZX": zh - zb})
            else:
                xf = R.repere(a + rg.Vector3d(0, 0, zb), v)
                pose.poser("panneau", src, rg.Transform.Multiply(xf, pente),
                           cellule=(X1 * L, rg.Vector3d(0, 0, zh - zb), "xz"), p=milieu)
    src = values.get("barreau")
    if R.nature(src)[0]:
        esp = max(0.05, float(values.get("espacement") or 0.11))
        zbas = float(values.get("z_lisses") or 0.0) if n > 0 else zb
        # du bas jusque sous la main courante. Le haut d'un barreau orné (poteau fer coulé : bouton,
        # chapiteau) dépassait d'une main courante profilée et faisait une bosse à chaque barreau.
        hb = h - zbas - (_epaisseur(values["main_courante"]) if pose.gdl(values.get("main_courante")) else 0.0)
        if hb > 0.05:
            for a, b in _travees(pts, posts):
                v = b - a
                m = int(v.Length / esp)
                for j in range(1, m + 1):
                    p = a + v * (j / (m + 1))
                    pose.poser("barreau", src, R.repere(p + rg.Vector3d(0, 0, zbas), v),
                               hote.poteau(hb, hote.POST_BALUSTER), ("barreau", round(hb, 4)),
                               (X1, rg.Vector3d(0, 0, hb), "z"), p, {"ZZYZX": hb})
    return out


_PLAGES = {"rotation": (0.0, 30.0), "echelle": (1.0, 1.2), "echelle_x": (1.0, 1.2), "echelle_y": (1.0, 1.2),
           "echelle_z": (1.0, 1.2), "decalage_z": (0.0, 0.1)}


def spec(preset=None):
    tabs = _tabs()
    base = PRESETS.get(preset or "", {})
    for p in GENERAL + [q for _t, ps in tabs for q in ps]:
        if p.name in base:
            p.default = base[p.name]

    def constrain(values, changed=""):
        v = dict(values)
        # valeurs de début et de fin proposées quand on choisit ce qui varie (comme dispositions) :
        # avec 0 -> 1, une rotation d'un degré ou un décalage d'un mètre ne disent rien
        if changed == "loi_param" and v.get("loi_param") in _PLAGES:
            ab = (round(float(v.get("loi_a") or 0.0), 6), round(float(v.get("loi_b") if v.get("loi_b") is not None else 1.0), 6))
            if ab == (0.0, 1.0) or ab in _PLAGES.values():
                v["loi_a"], v["loi_b"] = _PLAGES[v["loi_param"]]
        return v

    return {
        "id": ID, "name": "Garde-corps" + (" " + preset if preset else ""),
        "dialog_title": "Options du garde-corps", "general": list(GENERAL), "tabs": tabs,
        "constrain": constrain, "build": build, "creer": creer, "roles": ROLES,
        "version": gdl_lib.version_moteur() + "+gc" + VERSION,
        "apres_options": lambda values, doc: R.resoudre_selections(doc, values, ROLES),
        # « Loi » vidée quand on retire la loi (sinon l'ancienne reste sur l'objet modifié)
        "texte_utilisateur": lambda values: {"Loi": json.dumps(lois(values)) if lois(values) else ""},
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
    values = spec_["apres_options"](values, doc)
    if values is None:
        return None
    idx, _name = core.ensure_definition(doc, spec_, values)
    k = core.unit_factor(doc)
    xf = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, values)
    new_id = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Views.Redraw()
    return new_id
