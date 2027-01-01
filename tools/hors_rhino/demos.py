# -*- coding: utf-8 -*-
"""Pose un outil sur chaque étape d'une courbe qu'on déforme, hors de Rhino, et rend les maillages (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/demos.py <dossier du code> <demande.json> <sortie.json>

Lancé par tools/demos_palette.py. Demande : {"etapes": [{"outil", "reglages", "forme" (voir entree), "points": en mètres, "haut"}]}.
Sortie : {"blocs": {clé: {"S": sommets, "F": faces, "P": faces planes découpées, chacune par ses contours}},
"etapes": [{"courbe": points, "pieces": [[clé, matrice 3 x 4]]}], "decor": pièces du mur entier}, en mètres.

La pose est celle du produit (curiosity.poser). Trois remplacements, hors de Rhino : le balayage de la main courante et de la
lisse (banc.balayer, même section, coupée d'onglet d'un point au suivant), la courbe, relue en 300 segments (ouvertes.suivi_droit),
et le cintrage des panneaux (Cintrage, ici : la même règle, appliquée aux maillages). L'escalier est posé en maillages, ceux de son
aperçu. Une courbe libre est relue en ligne brisée
serrée pour les outils qui en demandent la longueur. Le mur d'une fenêtre est percé ici, à l'aplomb de la courbe : pas de booléens
hors de Rhino ; la fenêtre, elle, est celle du produit."""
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


def grille(f, nu=24, nv=24):
    """Face courbe non découpée -> maillage régulier."""
    m, u, v = rg.Mesh(), f.Domain(0), f.Domain(1)
    for i in range(nu + 1):
        for j in range(nv + 1):
            m.Vertices.Add(f.PointAt(u.ParameterAt(i / nu), v.ParameterAt(j / nv)))
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            m.Faces.AddFace(a, a + nv + 1, a + nv + 2, a + 1)
    return m


def maillage(g, k=None):
    """Géométrie -> {"S", "F"} en mètres, ou None. k : unité de la géométrie (celle du document)."""
    k = k or K
    if isinstance(g, (rg.Extrusion, rg.Surface)):
        g = g.ToBrep()
    pans = []
    if isinstance(g, rg.Brep):
        m = rg.Mesh()
        for f in g.Faces:            # face par face : le mailleur, hors de Rhino, saute des faces
            plane = f.IsPlanar(1e-4 * k)
            faits = [] if plane else [p for p in rg.Mesh.CreateFromBrep(f.DuplicateFace(False), rg.MeshingParameters.Default) or [] if p.Faces.Count]
            for p in faits:
                m.Append(p)
            if not plane and not faits:
                m.Append(grille(f))
            for q in O["_face"](f, rg.Transform.Identity) if plane else []:
                if len(q.boucles) > 1 or len(q.boucles[0]) > 4:
                    pans.append(q.boucles)
                else:
                    m.Faces.AddFace(*[m.Vertices.Add(*s) for s in q.boucles[0]])
        g, vues = rg.Mesh(), set()          # des faces découpées dans une même surface donnent plusieurs fois son maillage
        g.Vertices.AddVertices(m.Vertices)
        for f in m.Faces:
            c = frozenset(tuple(round(x, 3) for x in (m.Vertices[i].X, m.Vertices[i].Y, m.Vertices[i].Z)) for i in (f.A, f.B, f.C, f.D))
            if c not in vues:
                vues.add(c)
                g.Faces.AddFace(f)
    if not isinstance(g, rg.Mesh) or not (g.Vertices.Count or pans):
        return None
    return {"P": [[[[round(c / k, 5) for c in s] for s in b] for b in q] for q in pans],
            "S": [[round(v.X / k, 5), round(v.Y / k, 5), round(v.Z / k, 5)] for v in g.Vertices],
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
        if relus is not None and cle in blocs and cle not in relus and "T" not in (blocs[cle] or ()) and "C" not in (blocs[cle] or ()):
            relus.add(cle)                           # un bloc refait sur place garde son identifiant : les étapes d'avant seraient faussées
            if maillage(o.Geometry) != blocs[cle]:
                raise RuntimeError("bloc relu après avoir changé")
        if cle not in blocs:
            blocs[cle] = maillage(o.Geometry)
            if relus is not None:
                relus.add(cle)
            if laines and blocs[cle]:
                laine(blocs[cle], o)
        if blocs[cle]:
            out.append([cle, matrice(x)])


relus = None                    # pendant une étape « suit » : pièces de blocs déjà relues
laines = {}                     # dessin du tapis dont on lit les pièces


def laine(m, o):
    """Clarté des laines d'une pièce de tapis : son image, nouée par l'outil ("U" : où chaque sommet y tombe), ou sa couleur ("C")."""
    gris = lambda c: round((0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255.0, 3)
    if o.Attributes.Name == "Tapis":
        d = laines["dessin"]
        T = o.Geometry.TextureCoordinates
        m["U"] = [[round(T[i].X, 5), round(T[i].Y, 5)] for i in range(T.Count)]
        m["T"] = [d.nx, d.ny, [gris(c) for c in d.laines], "".join("%x" % c for c in d.cases)]
    else:
        c = o.Attributes.ObjectColor
        m["C"] = gris((c.R, c.G, c.B))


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


def serree(c, n=160):
    """Courbe libre -> ligne brisée serrée. Hors de Rhino, la longueur d'une NURBS est nulle, et des outils la demandent."""
    P = O["echantillon"](c, n)
    if c.IsClosed:
        P[-1] = P[0]
    return rg.PolylineCurve(P)


GRILLE = (4, 4)                 # points de contrôle d'une surface libre, en largeur puis en hauteur ; degré 2, comme après « Reconstruire »


def nappe(P):
    """Surface libre d'après sa grille de points de contrôle, son contour, et ses lignes intérieures."""
    nu, nv = GRILLE
    s = rg.NurbsSurface.CreateFromPoints([rg.Point3d(*[v * K for v in p]) for p in P], nu, nv, 2, 2)
    q = lambda a, b: s.PointAt(s.Domain(0).ParameterAt(a), s.Domain(1).ParameterAt(b))
    T = [i / 24 for i in range(25)]
    tour = [q(t, 0) for t in T] + [q(1, t) for t in T[1:]] + [q(1 - t, 1) for t in T[1:]] + [q(0, 1 - t) for t in T[1:]]
    return s, tour, [[q(a, t) for t in T] for a in (0.25, 0.5, 0.75)] + [[q(t, b) for t in T] for b in (0.25, 0.5, 0.75)]


def entree(e):
    """(objet à donner à l'outil, points de la courbe à dessiner) d'une étape."""
    P, forme = e["points"], e["forme"]
    if forme == "point":            # posé en un point ; la courbe est le profil de la pièce, calculé par demos_palette.profils
        return rg.Point3d(0, 0, 0), [rg.Point3d(*[v * K for v in p]) for p in e["trace"]]
    if forme == "nappe":
        return nappe(P)[:2]
    if forme in ("polyligne", "fermee", "porte"):
        c = O["courbe"]({"type": "polyligne", "points": P + (P[:1] if forme in ("fermee", "porte") else [])})
        return c, [c.Point(i) for i in range(c.PointCount)]
    c = O["courbe"]({"type": "spline_fermee" if forme in ("anneau", "mur") else "spline", "points": P})
    E = O["echantillon"](c, 160 if forme == "spline" else 60)
    if forme == "surface":
        h = rg.Vector3d(0, 0, e["haut"] * K)
        return rg.Surface.CreateExtrusion(c, h), E + [p + h for p in E[::-1]] + E[:1]
    return c if forme in ("spline", "mur") else serree(c), E


MUR = (3.0, 0.3, 2.6)           # longueur, épaisseur, hauteur du mur d'une fenêtre ; la façade est en y = 0


def mur(trou=None):
    """Pièce du mur, percé à l'aplomb de la courbe (points, en unités du document) s'il y en a une."""
    l, ep, h = MUR
    T = [[p.X / K, p.Z / K] for p in trou[:-1]] if trou else []
    pan = lambda y: [[[x, y, z] for x, z in b] for b in [[(0, 0), (l, 0), (l, h), (0, h)]] + ([T] if T else [])]
    S = [[x, y, z] for x in (0, l) for y in (0, ep) for z in (0, h)]
    F = [[0, 1, 3, 2], [4, 5, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]]
    for i, (x, z) in enumerate(T):
        n = len(S)
        x2, z2 = T[(i + 1) % len(T)]
        S += [[x, 0, z], [x2, 0, z2], [x2, ep, z2], [x, ep, z]]
        F.append([n, n + 1, n + 2, n + 3])
    cle = "mur%d" % len(blocs)
    blocs[cle] = {"S": S, "F": F, "P": [pan(0), pan(ep)]}
    return [cle, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]]


def fenetre(c, reglages, porte=False):
    """porte : l'outil Porte, à la place. c : la courbe, ou l'identifiant de celle du document. La fenêtre du produit sur un vrai mur ; la recherche de la face est remplacée (tools/hors_rhino/fenetre_courbe.py)."""
    import gdl_fenetre_courbe as G
    import gdl_mur
    l, ep, h = [v * K for v in MUR]
    plan = lambda f: max(abs(f.PointAt(f.Domain(0).ParameterAt(u), f.Domain(1).ParameterAt(v)).Y) for u in (0, 1) for v in (0, 1))
    G.face_sous = lambda b, _c: min(((plan(f), i, f) for i, f in G._faces(b)), key=lambda q: q[:2])[::2]
    gdl_mur.mur_solide = lambda b, p: (p, rg.Vector3d(0, -1, 0), ep)
    m = sc.doc.Objects.AddBrep(rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(l, ep, h))).ToBrep())
    if porte:
        import gdl_porte
        gdl_porte._dans_le_mur = lambda *a: None      # IsPointInside manque hors de Rhino
        return [gdl_porte.poser_sur_courbe(sc.doc, c if isinstance(c, B["System"].Guid) else sc.doc.Objects.AddCurve(c), reglages, [m])]
    return [G.poser_sur_courbe(sc.doc, c if isinstance(c, B["System"].Guid) else sc.doc.Objects.AddCurve(c), dict(G.M.DEFAUTS, **reglages), [m])]


def preparer():
    """Les doublures de ce qui ne marche pas hors de Rhino."""
    B["SOUDER"] = False
    B["preparer"]()
    O["suivi_droit"]()
    import gdl_garde_corps_courbe
    gdl_garde_corps_courbe.Cintrage = Cintrage
    import escalier
    escalier._corps = escalier._facettes        # les volumes de l'aperçu, les mêmes : JoinBreps, hors de Rhino, en perd des faces


def poser(e, c):
    """L'outil de l'étape posé sur c, géométrie ou identifiant d'un objet du document. Rend les identifiants posés."""
    reglages = dict((str(k), v) for k, v in e["reglages"].items())
    if e["forme"] == "porte":
        return fenetre(c, dict({"type": str(e["outil"].partition(":")[2])}, **reglages), True)
    return fenetre(c, reglages) if e["forme"] == "mur" else B["curiosity"].poser(e["outil"], c, **reglages)


def suivre(e):
    """L'outil de l'étape posé sur la courbe de départ (« suit » : ses points), qui prend ensuite celle de l'étape, comme quand on la tire. Rend les identifiants."""
    import gdl_lien
    c = sc.doc.Objects.Add(entree(dict(e, points=e["suit"]))[0])
    ids = poser(e, c)
    if e["points"] == e["suit"]:
        return ids
    sc.doc.Objects.Replace(c, entree(e)[0])
    r = gdl_lien.mettre_a_jour(sc.doc, None, False)
    if r["refus"] or not r["regeneres"]:
        raise RuntimeError("l'objet n'a pas suivi sa courbe : %r" % (r["refus"],))
    return [o.Id for o in sc.doc.Objects if not o.IsDeleted and o.Id != c and
            (isinstance(o.Geometry, rg.InstanceReferenceGeometry) or o.Attributes.GetUserString("Curiosity cuisine"))]      # une cuisine : plusieurs objets


def pieces_de(i):
    """Pièces d'un objet du document : [clé dans blocs, matrice]."""
    o, out = sc.doc.Objects.FindId(i), []
    if isinstance(o.Geometry, rg.InstanceReferenceGeometry):
        import gdl_tapis
        laines.clear()
        if o.Attributes.GetUserString("GDL_ID") == gdl_tapis.ID:
            laines["dessin"] = gdl_tapis.dessin(gdl_tapis.calcul(gdl_tapis.lire(o)))
        pieces(o.Geometry, rg.Transform.Identity, out)
    elif maillage(o.Geometry):
        blocs[str(i)] = maillage(o.Geometry)
        out.append([str(i), [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]])
    return out


def main():
    global relus
    with io.open(DEMANDE, encoding="utf-8") as f:
        dem = json.loads(f.read())
    preparer()
    etapes = []
    for e in dem["etapes"]:
        c, E = entree(e)
        r = {"courbe": [[round(v / K, 5) for v in (p.X, p.Y, p.Z)] for p in E], "pieces": []}
        if e["forme"] == "nappe":
            r["isos"] = [[[round(v / K, 5) for v in (p.X, p.Y, p.Z)] for p in l] for l in nappe(e["points"])[2]]
        if e["forme"] in ("mur", "porte"):
            r["pieces"].append(mur(E))
        relus = set() if e.get("suit") else None
        ids = suivre(e) if e.get("suit") else poser(e, c)
        for i in ids:
            r["pieces"] += pieces_de(i)
        r["messages"] = [u"%s" % m for m in getattr(ids, "messages", ())][-4:]
        etapes.append(r)
        for o in list(sc.doc.Objects):               # le coussin ou le tapis suivant se poserait dessus
            sc.doc.Objects.Delete(o.Id, True)
    decor = [mur()] if dem["etapes"][0]["forme"] in ("mur", "porte") else []
    texte = (u"%s" % json.dumps({"decor": decor, "blocs": blocs, "etapes": etapes}, ensure_ascii=False)).encode("utf-8")
    with io.open(SORTIE, "wb") as f:
        f.write(texte)


main()
