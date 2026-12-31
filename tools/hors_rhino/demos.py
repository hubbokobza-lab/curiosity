# -*- coding: utf-8 -*-
"""Pose un outil sur chaque étape d'une courbe qu'on déforme, hors de Rhino, et rend les maillages (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/demos.py <dossier du code> <demande.json> <sortie.json>

Lancé par tools/demos_palette.py. Demande : {"reglages", "etapes": [{"outil", "points": points de passage de la courbe, en mètres}]}.
Sortie : {"blocs": {clé: {"S": sommets, "F": faces}}, "etapes": [{"courbe": points, "pieces": [[clé, matrice 3 x 4]]}]}, en mètres.

La pose est celle du produit (curiosity.poser). Trois remplacements, hors de Rhino : le balayage de la main courante et de la
lisse (banc.balayer, même section, coupée d'onglet d'un point au suivant), la courbe, relue en 300 segments (ouvertes.suivi_droit),
et le cintrage des panneaux (Cintrage, ici : la même règle, appliquée aux maillages)."""
from __future__ import division, print_function
import io
import json
import os
import sys

DEMANDE, SORTIE = sys.argv[2:4]


def _ouvertes():
    """tools/hors_rhino/ouvertes.py sans sa boucle sur les cas : courbes et doublures."""
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ouvertes.py")
    with io.open(chemin, encoding="utf-8") as f:
        t = f.read()
    ns = {"__name__": "ouvertes", "__file__": chemin}
    exec(compile(t[:t.rindex("\nmain()")].encode("utf-8"), chemin, "exec"), ns)
    return ns


O = _ouvertes()
B, rg, sc, K = O["B"], O["rg"], O["sc"], O["K"]
blocs = {}


def matrice(x):
    return [round(x[i, j] / (K if j == 3 else 1.0), 6) for i in range(3) for j in range(4)]


def maillage(g, k=None):
    """Géométrie -> {"S", "F"} en mètres, ou None. k : unité de la géométrie (celle du document)."""
    k = k or K
    if isinstance(g, (rg.Extrusion, rg.Surface)):
        g = g.ToBrep()
    if isinstance(g, rg.Brep):
        m = rg.Mesh()
        for p in rg.Mesh.CreateFromBrep(g, rg.MeshingParameters.Default) or []:
            m.Append(p)
        g = m
    if not isinstance(g, rg.Mesh):
        return None
    return {"S": [[round(v.X / k, 5), round(v.Y / k, 5), round(v.Z / k, 5)] for v in g.Vertices],
            "F": [[f.A, f.B, f.C] + ([f.D] if f.IsQuad else []) for f in g.Faces]}


def pieces(geo, xf, out):
    """Pièces d'un objet posé, blocs ouverts : un maillage par définition, sa place par occurrence."""
    d = sc.doc.InstanceDefinitions.FindId(geo.ParentIdefId)
    x = rg.Transform.Multiply(xf, geo.Xform)
    for i, o in enumerate(d.GetObjects()):
        if isinstance(o.Geometry, rg.InstanceReferenceGeometry):
            pieces(o.Geometry, x, out)
            continue
        cle = "%s/%d" % (d.Id, i)
        if cle not in blocs:
            blocs[cle] = maillage(o.Geometry)
        if blocs[cle]:
            out.append([cle, matrice(x)])


class Cintrage(object):
    """Remplace gdl_garde_corps_courbe.Cintrage : x de l'élément droit = longueur parcourue sur la courbe (à plat), y = écart à la
    courbe, z gardé. Les faces sont coupées en tranches de PAS avant d'être pliées."""
    PAS = 0.05

    def __init__(self, tr):
        P = [p for p in O["echantillon"](tr.courbe, 200)]
        self.P, self.s = [P[0]], [0.0]
        for p in P[1:]:
            d = p.DistanceTo(self.P[-1])
            if d > 1e-6:
                self.P.append(p)
                self.s.append(self.s[-1] + d)
        self.longueur = self.s[-1]
        self.pose = rg.Transform.Identity           # les pièces sont rendues à leur place
        self.cle = [[round(v, 5) for v in (p.X, p.Y, p.Z)] for p in self.P[::20] + self.P[-1:]]

    def point(self, p):
        i = 1
        while i < len(self.s) - 1 and self.s[i] < p[0]:
            i += 1
        a, b, l = self.P[i - 1], self.P[i], self.s[i] - self.s[i - 1]
        u, v, t = (b.X - a.X) / l, (b.Y - a.Y) / l, p[0] - self.s[i - 1]
        return a.X + u * t - v * p[1], a.Y + v * t + u * p[1], a.Z + p[2]

    def tranche(self, F, x, cote):
        """Partie du polygone F du côté cote (1 : au-delà, -1 : en deçà) du plan x."""
        out = []
        for a, b in zip(F, F[1:] + F[:1]):
            da, db = (a[0] - x) * cote, (b[0] - x) * cote
            if da >= 0:
                out.append(a)
            if da * db < 0:
                t = da / (da - db)
                out.append(tuple(p + (q - p) * t for p, q in zip(a, b)))
        return out

    def pieces(self, geos):
        out = []
        for g, col, kind in geos:
            m = maillage(g, 1.0)
            if m is None:
                raise O["B"]["curiosity"].Erreur("pièce sans maillage")
            r = rg.Mesh()
            for f in m["F"]:
                F = [tuple(m["S"][i]) for i in f]
                x0, x1 = min(p[0] for p in F), max(p[0] for p in F)
                n = max(1, int((x1 - x0) / self.PAS + 0.999))
                for i in range(n):
                    T = F
                    if i > 0:
                        T = self.tranche(T, x0 + (x1 - x0) * i / n, 1)
                    if i < n - 1:
                        T = self.tranche(T, x0 + (x1 - x0) * (i + 1) / n, -1)
                    if len(T) < 3:
                        continue
                    k = [r.Vertices.Add(*self.point(p)) for p in T]
                    if len(k) == 4:
                        r.Faces.AddFace(*k)
                    else:
                        for j in range(1, len(k) - 1):
                            r.Faces.AddFace(k[0], k[j], k[j + 1])
            out.append((r, col, kind))
        return out


def main():
    with io.open(DEMANDE, encoding="utf-8") as f:
        dem = json.loads(f.read())
    B["SOUDER"] = False
    B["preparer"]()
    O["suivi_droit"]()
    import gdl_garde_corps_courbe
    gdl_garde_corps_courbe.Cintrage = Cintrage
    reglages = dict((str(k), v) for k, v in dem["reglages"].items())
    etapes = []
    for e in dem["etapes"]:
        c = O["courbe"]({"type": "spline", "points": e["points"]})
        ids = B["curiosity"].poser(e["outil"], sc.doc.Objects.AddCurve(c), **reglages)
        r = {"courbe": [[round(v / K, 5) for v in (p.X, p.Y, p.Z)] for p in O["echantillon"](c, 160)], "pieces": []}
        for i in ids:
            pieces(sc.doc.Objects.FindId(i).Geometry, rg.Transform.Identity, r["pieces"])
        etapes.append(r)
    with io.open(SORTIE, "w", encoding="utf-8") as f:
        f.write(json.dumps({"blocs": blocs, "etapes": etapes}, ensure_ascii=False) + u"")


main()
