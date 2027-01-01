# -*- coding: utf-8 -*-
"""Pose chaque entrée du sélecteur dans un document sans fenêtre, hors de Rhino, et relève ses maillages (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/banc.py <dossier du code> <entrées.json> <sortie.json>

Lancé par tools/test_quads.py. Les scènes sont celles des vignettes (tools/rhino_vignettes.py)."""
from __future__ import division, print_function
import io
import json
import os
import re
import sys
import time
import traceback
import types


class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Doublure

    def __getitem__(cls, k):
        return Doublure

    def __iter__(cls):
        return iter(())

    def __or__(cls, o):
        return Doublure
    __ror__ = __and__ = __add__ = __mul__ = __or__


Doublure = _Meta("Doublure", (object,), {"__init__": lambda s, *a, **k: None, "__getattr__": lambda s, n: Doublure,
                                         "__call__": lambda s, *a, **k: Doublure()})


class _Module(types.ModuleType):
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Doublure


for _n in ("Eto", "Eto.Forms", "Eto.Drawing", "System.Windows", "System.Windows.Forms"):
    _m = _Module(_n)
    _m.__path__ = []
    sys.modules[_n] = _m
    if _n.startswith("Eto."):
        setattr(sys.modules["Eto"], _n.split(".")[1], _m)

import System
import System.Drawing as sd
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo

# Hors de Rhino, os.stat manque à IronPython : os.path croit que rien n'existe. On passe par .NET.
_F, _D = System.IO.File, System.IO.Directory
os.path.isdir = lambda p: _D.Exists(p)
os.path.isfile = lambda p: _F.Exists(p)
os.path.exists = lambda p: _F.Exists(p) or _D.Exists(p)
os.path.getmtime = lambda p: (_F.GetLastWriteTimeUtc(p) - System.DateTime(1970, 1, 1)).TotalSeconds
os.path.getsize = lambda p: System.IO.FileInfo(p).Length

CODE, ENTREES, SORTIE = sys.argv[1:4]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = Rhino.RhinoDoc.CreateHeadless(None)

import curiosity
import gdl_apercu
import gdl_catalogue as cat


def longueur(c, n=64):
    """GetLength rend 0 pour une NURBS hors de Rhino."""
    P = [c.PointAtNormalizedLength(i / n) if c.GetLength() > 0 else c.PointAt(c.Domain.ParameterAt(i / n)) for i in range(n + 1)]
    return sum(a.DistanceTo(b) for a, b in zip(P, P[1:]))


SOUDER = True      # ouvertes.py s'en passe : souder les faces d'une main courante de 65 facettes prend 30 s


def balayer(profil, chemin):
    """Remplace gdl_scene._sweep, dont le balayage arrête net Rhino hors de Rhino : le profil, coupé à l'onglet, d'un point à l'autre."""
    import gdl_scene
    P = [q for i, q in enumerate(chemin) if i == 0 or q.DistanceTo(chemin[i - 1]) > gdl_scene.TOL]
    if len(P) < 2 or len(profil) < 2:
        return []
    T = [b - a for a, b in zip(P, P[1:])]
    for t in T:
        t.Unitize()
    pl = gdl_scene._frame_at(P[0], T[0])
    tour = [pl.PointAt(u, w) for u, w in profil]
    tours = [tour]
    for i in range(1, len(P)):
        n = T[i - 1] + T[i] if i < len(T) else T[i - 1]
        tour = [q + T[i - 1] * (((P[i] - q) * n) / (T[i - 1] * n)) for q in tour]
        tours.append(tour)
    b = rg.Brep()
    for A, B in zip(tours, tours[1:]):
        for k in range(len(A)):
            b.Append(rg.NurbsSurface.CreateFromCorners(A[k - 1], A[k], B[k], B[k - 1]).ToBrep())
    if not SOUDER:
        return [b]
    # JoinNakedEdges laisse ici des bords ouverts, en nombre variable d'un lancement à l'autre ; le bouchage les doublait de pans
    return [gdl_scene._cap(j) for j in rg.Brep.JoinBreps([b.Faces[i].DuplicateFace(False) for i in range(b.Faces.Count)], gdl_scene.TOL)]


def index_pret():
    """Racines de la bibliothèque : celles de l'index préparé par l'appelant (hors_rhino.indexer). Hors de Rhino, glob oublie les dossiers
    accentués ; l'index paraissait périmé et chaque lancement reparcourait 4000 dossiers (plus d'une minute)."""
    import gdl_sync
    vrai = gdl_sync.racines

    def racines(vdir):
        f = os.path.join(vdir, "index.json")
        if not os.path.isfile(f):
            return vrai(vdir)
        try:
            with io.open(f, "rb") as g:
                return json.loads(g.read().decode("utf-8"))["roots"]
        except (ValueError, KeyError):         # un autre banc, lancé en même temps, est en train de le réécrire
            return vrai(vdir)
    gdl_sync.racines = racines


def preparer():
    """Remplace ce qui ne marche pas hors de Rhino, et marque chaque solide qui passe par gdl_maillage_leger.finir."""
    import gdl_maillage_leger
    import gdl_mur_rideau
    import gdl_scene
    gdl_scene._sweep = balayer
    index_pret()
    gdl_mur_rideau._long = lambda s, d, c: longueur(s.IsoCurve(d, c))
    vrai = getattr(gdl_maillage_leger, "finir", None)
    if vrai is None:          # commit d'avant
        return

    def finir(doc, geoms, attrs):
        for g in geoms:
            if isinstance(g, rg.Brep):
                g.SetUserString("quads", "1")
        return vrai(doc, geoms, attrs)
    gdl_maillage_leger.finir = finir
    gdl_mur_rideau.finir = finir


def scenes():
    with io.open(os.path.join(CODE, "tools", "rhino_vignettes.py"), encoding="utf-8") as f:
        t = f.read()
    ns = {"rg": rg, "Rhino": Rhino, "cat": cat, "curiosity": curiosity, "System": System, "sc": sc, "rdo": rdo, "doc": sc.doc, "sd": sd, "os": os,
          "m": curiosity.core.unit_factor(sc.doc)}
    for l in t.split("\n"):
        if re.match(r"(REGARD|ESCALIER|DESSOUS|MUR|TAPIS) = ", l):
            exec(l, ns)
    corps = t[t.index("def pt("):]
    exec(corps[:corps.index("# Mise à plat et matières")].rpartition("# ----")[0], ns)
    return ns["scene"]


def vives(m):
    """Arêtes que l'aperçu dessine (la vraie fonction de gdl_apercu), rangées : deux maillages de même forme donnent la même liste."""
    return sorted(tuple(sorted(tuple(round(v, 2) for v in p) for p in ((l.FromX, l.FromY, l.FromZ), (l.ToX, l.ToY, l.ToZ))))
                  for l in gdl_apercu.aretes(m.DuplicateMesh()))


def releve(geo):
    bb = geo.GetBoundingBox(True)
    r = {"boite": [round(x, 4) for x in (bb.Min.X, bb.Min.Y, bb.Min.Z, bb.Max.X, bb.Max.Y, bb.Max.Z)]}
    if isinstance(geo, rg.Mesh):
        am = rg.AreaMassProperties.Compute(geo)
        r.update(tri=geo.Faces.TriangleCount, quad=geo.Faces.QuadCount, sommets=geo.Vertices.Count, ferme=bool(geo.IsClosed),
                 valide=bool(geo.IsValid), aire=am.Area if am else 0.0, volume=geo.Volume() if geo.IsClosed else 0.0,
                 texture=geo.TextureCoordinates.Count, normales=geo.Normals.Count, vives=hash(tuple(vives(geo))))
    else:
        r["passe"] = geo.GetUserString("quads") == "1"
    return r


def pieces(geo, vus):
    """Ajoute à vus le relevé de chaque pièce, blocs ouverts."""
    if isinstance(geo, rg.InstanceReferenceGeometry):
        d = sc.doc.InstanceDefinitions.FindId(geo.ParentIdefId)
        for o in d.GetObjects():
            pieces(o.Geometry, vus)
        return
    if not isinstance(geo, (rg.Mesh, rg.Brep, rg.Extrusion)):
        return
    vus.append(releve(geo))


def main():
    """Une ligne JSON par entrée, écrite au fur et à mesure : si Rhino s'arrête net (balayage), l'appelant reprend après."""
    with io.open(ENTREES, encoding="utf-8") as f:
        entrees = json.loads(f.read())
    preparer()
    scene = scenes()
    for choix in entrees:
        with io.open(SORTIE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"debut": choix}, ensure_ascii=False) + u"\n")
        r = {"choix": choix}
        try:
            objet, entree, reglages, _regard, _m = scene(choix)
            t = time.time()
            ids = curiosity.poser(objet, entree, **reglages)
            r["temps"] = round(time.time() - t, 3)
            vus = []
            for i in ([ids] if isinstance(ids, System.Guid) else list(ids)):
                o = sc.doc.Objects.FindId(i)
                if o is not None:
                    pieces(o.Geometry, vus)
            r["pieces"] = vus
        except Exception:
            r["echec"] = traceback.format_exc()[-600:]
        with io.open(SORTIE, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False, default=int) + u"\n")


main()
