#! python 3
# -*- coding: utf-8 -*-
"""Contrôle géométrique des objets de la bibliothèque, dans Rhino (Rhino 8 ou 9, Python 3).

Chaque objet est construit EN MÉMOIRE avec ses valeurs par défaut, comme le fait le sélecteur
(gdl_lib.spec_for(nom)["build"]) : rien n'est ajouté au document. Pour chaque objet, une ligne
de CSV relève :

    pieces      nombre de géométries produites
    ouverts     Breps à plusieurs faces qui ne sont pas des solides fermés, et maillages ouverts
    invalides   géométries que Rhino déclare invalides
    doublons    pièces en trop : même type et même boîte englobante (au millimètre) qu'une autre
    sous_sol    pièces entièrement sous z = 0 (à 1 cm près)
    isolees     pièces à plus de 5 cm de toutes les autres (boîtes englobantes)
    l, p, h     encombrement en mètres
    echecs      formes que gdl_scene n'a pas su convertir, par type
    erreurs     instructions GDL qui ont échoué dans l'interpréteur (avalées par _run)
    temps       secondes de construction

Usage, depuis l'éditeur de scripts de Rhino ou le serveur MCP :

    import controle_rhino
    controle_rhino.controler(filtre="Essentiel", sortie=".../controle.csv")

ou en lançant ce fichier : variables d'environnement GDL_FILTRE (texte ou niveau),
GDL_DEBUT, GDL_LIMITE, GDL_SORTIE (CSV, ajouté à la suite si GDL_DEBUT > 0).
"""
import os, sys, io, csv, time, traceback

try:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    ROOT = os.environ.get("GDL_ROOT", os.path.expanduser("~/Desktop/GDL-Rhino"))
# rhino/gdl.py porte le même nom que le paquet gdl : la racine passe devant, rhino/ derrière
sys.path[:] = [p for p in sys.path if p not in (ROOT, os.path.join(ROOT, "rhino"))]
sys.path.insert(0, ROOT)
sys.path.append(os.path.join(ROOT, "rhino"))

import Rhino.Geometry as rg

COLONNES = ["nom", "niveau", "categorie", "pieces", "ouverts", "invalides", "doublons", "sous_sol",
            "isolees", "l", "p", "h", "echecs", "erreurs", "temps", "remarque"]
GAP = 0.05      # m : au-delà, une pièce est « isolée »
SOL = -0.01     # m : sous ce niveau, une pièce est « sous le sol »


def _bb(g):
    b = g.GetBoundingBox(True)
    return b if b.IsValid else None


def _gap(a, b):
    """Distance entre deux boîtes englobantes (0 si elles se touchent ou se chevauchent)."""
    dx = max(0.0, max(a.Min.X, b.Min.X) - min(a.Max.X, b.Max.X))
    dy = max(0.0, max(a.Min.Y, b.Min.Y) - min(a.Max.Y, b.Max.Y))
    dz = max(0.0, max(a.Min.Z, b.Min.Z) - min(a.Max.Z, b.Max.Z))
    return (dx * dx + dy * dy + dz * dz) ** 0.5


def mesurer(geos):
    """Relevés sur une liste de géométries Rhino (en mètres)."""
    r = {"pieces": len(geos), "ouverts": 0, "invalides": 0, "doublons": 0, "sous_sol": 0, "isolees": 0}
    boites, vus = [], set()
    tout = rg.BoundingBox.Empty
    for g in geos:
        if not g.IsValid:
            r["invalides"] += 1
        if isinstance(g, rg.Brep) and g.Faces.Count > 1 and not g.IsSolid:
            r["ouverts"] += 1
        elif isinstance(g, rg.Mesh) and not g.IsClosed:
            r["ouverts"] += 1
        b = _bb(g)
        if b is None:
            continue
        cle = (type(g).__name__,) + tuple(int(round(v * 1000)) for v in
                                          (b.Min.X, b.Min.Y, b.Min.Z, b.Max.X, b.Max.Y, b.Max.Z))
        if cle in vus:
            r["doublons"] += 1
        vus.add(cle)
        if b.Max.Z < SOL:
            r["sous_sol"] += 1
        boites.append(b)
        tout.Union(b)
    if 1 < len(boites) <= 800:
        for i, a in enumerate(boites):
            if all(_gap(a, b) > GAP for j, b in enumerate(boites) if j != i):
                r["isolees"] += 1
    if tout.IsValid:
        r["l"], r["p"], r["h"] = [round(v, 3) for v in (tout.Max.X - tout.Min.X, tout.Max.Y - tout.Min.Y,
                                                         tout.Max.Z - tout.Min.Z)]
    return r


def objets(filtre=""):
    """[(nom de l'objet, niveau, catégorie)] du catalogue, filtrés par niveau ou par texte."""
    import gdl_lib
    from gdl.niveau import niveau
    out = []
    for label, name in sorted(gdl_lib.catalogue().items()):
        p = gdl_lib.library().find(name)
        niv = niveau(p.path)[0] if p is not None else ""
        if filtre and filtre not in (niv,) and filtre.lower() not in label.lower():
            continue
        out.append((name, niv, label.split(" / ")[0]))
    return out


def controler_un(name):
    """Construit un objet avec ses valeurs par défaut et rend ses relevés (dict)."""
    import gdl_lib, gdl_core, gdl_scene
    from gdl.interp import Interpreter
    t = time.time()
    spec = gdl_lib.spec_for(name)
    values = gdl_core.defaults_of(spec["tabs"], spec["general"])
    part = gdl_lib.library().find(name)
    scene = Interpreter(gdl_lib.library()).run_part(part, overrides=values)
    out, failed = gdl_scene.scene_to_geometry(scene)
    r = mesurer([g for g, _rgb, _k in out])
    r["echecs"] = " ".join("%s:%d" % kv for kv in sorted(failed.items()))
    r["erreurs"] = len(scene.report["errors"])
    r["temps"] = round(time.time() - t, 2)
    return r


def controler(filtre="Essentiel", sortie=None, debut=0, limite=10000, noms=None):
    """Contrôle une série d'objets et écrit (ou complète, si debut > 0) le CSV ; rend les lignes."""
    sortie = sortie or os.path.join(ROOT, "travail", "revue", "controle_rhino.csv")
    d = os.path.dirname(sortie)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    liste = [(n, "", "") for n in noms] if noms else objets(filtre)
    liste = liste[debut:debut + limite]
    neuf = debut == 0 or not os.path.exists(sortie)
    lignes = []
    with io.open(sortie, "w" if neuf else "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES, delimiter=";")
        if neuf:
            w.writeheader()
        for name, niv, cat in liste:
            row = {"nom": name, "niveau": niv, "categorie": cat}
            try:
                row.update(controler_un(name))
            except Exception:
                row["remarque"] = traceback.format_exc().strip().splitlines()[-1][:200]
            w.writerow({k: row.get(k, "") for k in COLONNES})
            f.flush()
            lignes.append(row)
    return lignes


if __name__ == "__main__":
    e = os.environ
    controler(e.get("GDL_FILTRE", "Essentiel"), e.get("GDL_SORTIE"),
              int(e.get("GDL_DEBUT", "0")), int(e.get("GDL_LIMITE", "10000")))
