# -*- coding: utf-8 -*-
"""Matières du mur-rideau et des panneaux du garde-corps : listes de choix, matériaux de rendu, calque du vitrage, fil du bois.

Les matériaux sont ceux de gdl_matieres (un matériau par couleur d'objet) ; ce module n'y ajoute que ce qui manque aux façades :
aluminium noir, acier brut, laque rouge, laque d'une couleur libre. Rhino n'est importé qu'à la pose.

Une matière absente des réglages, ou « Sans matière », laisse la pièce comme avant la 0.5.3 (couleur d'objet seule) : c'est ce que
gardent les murs et garde-corps déjà posés."""
from __future__ import division, print_function, absolute_import
import math
import gdl_teintes as T

CALQUE_VITRAGE = u"Curiosity vitrage"         # le même que celui des fenêtres (gdl_menuiserie)
SANS, LIBRE, AUTO = "", "libre", "auto"
METAL_GDL, VERRE_GDL, PLEIN_GDL = (138, 142, 146), (184, 203, 208), (205, 208, 209)       # gdl_scene : cadres, vitrages, panneaux pleins

ALU_NOIR = (44, 44, 46)
ACIER = (150, 153, 156)
LAQUE_ROUGE = (122, 44, 38)
NEUFS = {                      # comme gdl_matieres.MATERIAUX : nom, métal, rugosité, opacité, lumière
    ALU_NOIR: (u"Aluminium anodisé noir", 1.0, 0.42, 1.0, 0.0),
    ACIER: (u"Acier brut", 1.0, 0.45, 1.0, 0.0),
    LAQUE_ROUGE: (u"Laque rouge sombre", 0.0, 0.45, 1.0, 0.0),
}
# code, libellé, couleur (nom dans gdl_matieres, ou triplet)
VITRAGES = [("vitrage", u"Verre clair", "VITRAGE"), ("vitrage_extra", u"Extra-clair", "VITRAGE_EXTRA"), ("vitrage_fume", u"Fumé", "VITRAGE_FUME"),
            ("vitrage_reflechissant", u"Réfléchissant", "VITRAGE_REFLECHISSANT"), ("vitrage_depoli", u"Dépoli", "VITRAGE_DEPOLI")]
METAUX = [("alu", u"Alu naturel", "ALU"), ("alu_bronze", u"Alu bronze", "ALU_BRONZE"), ("alu_noir", u"Alu noir", ALU_NOIR), ("acier", u"Acier brut", ACIER)]
LAQUES = [("laque_blanche", u"Laqué blanc", "LAQUE_BLANCHE"), ("laque_claire", u"Laqué clair", "LAQUE_CLAIRE"),
          ("laque_anthracite", u"Laqué anthracite", "LAQUE_ANTHRACITE"), ("laque_noire", u"Laqué noir", "ACIER_NOIR"),
          ("laque_verte", u"Laqué vert", (51, 72, 61)), ("laque_rouge", u"Laqué rouge", LAQUE_ROUGE)]
BOIS = [("chene_clair", u"Chêne clair", (206, 176, 135)), ("chene", u"Chêne", (170, 132, 91)), ("noyer", u"Noyer", (112, 78, 56))]
PIERRES = [("travertin", u"Travertin", "TRAVERTIN"), ("pierre", u"Pierre claire", (206, 204, 197))]
AUTRE = (LIBRE, u"Couleur libre…", None)
RIEN = (SANS, u"Sans matière", None)
CADRES = METAUX + LAQUES + BOIS + [AUTRE, RIEN]
PANNEAUX = [(AUTO, u"Selon le panneau", None)] + VITRAGES + METAUX[:1] + LAQUES[:1] + LAQUES[2:3] + BOIS + PIERRES + [AUTRE, RIEN]
GARDE_CORPS = VITRAGES + [RIEN]
_TOUS = dict((c[0], c[2]) for c in VITRAGES + METAUX + LAQUES + BOIS + PIERRES)
VERRES = tuple(c[0] for c in VITRAGES)


def _matieres():
    import gdl_matieres as GM
    for rgb, fiche in NEUFS.items():
        GM.MATERIAUX.setdefault(rgb, fiche)
    return GM


def couleur(code, libre=None, genre="laque"):
    """Couleur (et donc matériau) d'une matière ; None : la pièce garde la sienne. libre : [r, v, b] d'une laque au choix (avant la 0.5.7) ;
    genre : ce qu'est une teinte libre ou une image (gdl_teintes.GENRES)."""
    if code == LIBRE:
        _matieres()
        return T.unie(libre or (160, 60, 50))
    if T.dynamique(code):
        _matieres()
        return T.rgb(code, genre)
    v = _TOUS.get(code)
    if v is None:
        return None
    return v if isinstance(v, tuple) else getattr(_matieres(), v)


def _est_verre(rgb):
    return T.est_verre(rgb) or tuple(rgb) in [couleur(c) for c in VERRES]


def table(cadres, panneau, libre_cadres=None, libre_panneau=None):
    """{couleur d'origine: couleur voulue} d'une pièce. Un panneau vitré et ses cadres (porte, fenêtre) reçoivent chacun la leur."""
    out = {}
    c = couleur(cadres, libre_cadres)
    if c:
        out[METAL_GDL] = c
    if panneau == AUTO:
        out[VERRE_GDL], out[PLEIN_GDL] = couleur("vitrage"), couleur("laque_claire")
    else:
        p = couleur(panneau, libre_panneau)
        if p:
            out[VERRE_GDL] = out[PLEIN_GDL] = p
    return out


def habilleur(tab):
    """habiller(doc, attributs, couleur) d'après une table, pour gdl_core.geometries et gdl_repartition.definition."""
    def f(doc, attr, rgb):
        v = tab.get(tuple(int(q) for q in rgb))
        if v is not None:
            poser(doc, attr, v)
        return attr
    return f


def poser(doc, attr, rgb):
    """Couleur, matériau de rendu, et calque commun pour un verre : on masque ou on règle tout le vitrage d'un coup."""
    _matieres().habiller(doc, attr, rgb)
    if _est_verre(rgb):
        i = doc.Layers.FindByFullPath(CALQUE_VITRAGE, -1)
        if i < 0:
            import Rhino
            c = Rhino.DocObjects.Layer()
            c.Name = CALQUE_VITRAGE
            i = doc.Layers.Add(c)
        if i >= 0:
            attr.LayerIndex = i
    return attr


# ----------------------------------------------------------------------------
# Fil du bois
# ----------------------------------------------------------------------------
def le_long(P, N, axe):
    """Coordonnées (en travers, le long) des points P, de normales N, d'une pièce tendue sur la ligne brisée « axe » : la règle de
    gdl_fil.poser, le fil dans la longueur du profil, pour une pièce de biais ou cintrée. Sans Rhino, dans l'unité donnée."""
    S, s = [], 0.0
    for a, b in zip(axe, axe[1:]):
        d = [y - x for x, y in zip(a, b)]
        l = math.sqrt(sum(q * q for q in d))
        if l > 1e-12:
            S.append((a, [q / l for q in d], l, s))
            s += l
    if not S:
        return [(0.0, 0.0)] * len(P)
    out = []
    for p, n in zip(P, N):
        mieux = None
        for i, (a, d, l, s0) in enumerate(S):
            r = [x - y for x, y in zip(p, a)]
            t = sum(x * y for x, y in zip(r, d))
            u = max(t, 0.0) if i else t                # avant le début et après la fin, la pièce dépasse librement
            u = min(u, l) if i < len(S) - 1 else u
            e = [x - u * y for x, y in zip(r, d)]
            q = sum(x * x for x in e)
            if mieux is None or q < mieux[0]:
                mieux = (q, e, d, s0 + u)
        _q, e, d, v = mieux
        c = [d[1] * n[2] - d[2] * n[1], d[2] * n[0] - d[0] * n[2], d[0] * n[1] - d[1] * n[0]]       # en travers, dans la face
        l = math.sqrt(sum(x * x for x in c))
        if l < 0.3:                       # bout de la pièce : le fil est debout, l'image se pose à plat
            c = [d[1], -d[0], 0.0] if abs(d[2]) < 0.9 else [1.0, 0.0, 0.0]
            l = math.sqrt(sum(x * x for x in c))
        out.append((sum(x * y for x, y in zip(e, c)) / l, v))
    return out


def fil(g, attr, k, axe=None):
    """Pose le fil du bois sur une pièce maillée (gdl_maillage_leger.finir), si sa matière en a un. axe : points de sa longueur, dans
    l'unité du document ; sans lui, son plus grand côté (gdl_matieres.coordonner_solide), dans son propre repère."""
    import Rhino.Geometry as rg
    GM = _matieres()
    c = attr.ObjectColor
    rgb = (int(c.R), int(c.G), int(c.B))
    if attr.MaterialIndex < 0 or not GM.oriente(rgb):
        return
    if axe is None:
        if isinstance(g, rg.Brep):
            GM.coordonner_solide(g, rgb, k)
        return
    cu, cv = [q * k for q in GM.cotes(rgb)]
    A = [(p.X, p.Y, p.Z) for p in axe]

    def pose(m, plan=None):
        if m.Normals.Count != m.Vertices.Count:
            m.Normals.ComputeNormals()
        P = [(p.X, p.Y, p.Z) for p in m.Vertices.ToPoint3dArray()]
        N = [plan or (m.Normals[i].X, m.Normals[i].Y, m.Normals[i].Z) for i in range(m.Vertices.Count)]
        return GM.coordonner(m, [(u / cu, v / cv) for u, v in le_long(P, N, A)])
    if isinstance(g, rg.Mesh):
        pose(g)
    elif isinstance(g, rg.Brep):
        for f in g.Faces:
            m = f.GetMesh(rg.MeshType.Render)
            if m is not None:
                n = f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid) if f.IsPlanar(1e-4 * k) else None
                f.SetMesh(rg.MeshType.Render, pose(m, (n.X, n.Y, n.Z) if n is not None else None))


# ----------------------------------------------------------------------------
# Fenêtre d'options (habillage, sans Rhino)
# ----------------------------------------------------------------------------
def pastilles(choix):
    """[(valeur, libellé, None, dessin)] pour images_dans : une pastille de la couleur, un trait vu au travers pour un verre, le fil
    pour un bois. Le style « rgb:r,v,b » est peint par gdl_options.peindre."""
    out = []
    libres = [(T.TEINTE, T.CHOIX[0][1], None), (T.IMAGE, T.CHOIX[1][1], None)]
    for code, lab, _c in [c for c in choix if c[0] not in (LIBRE, SANS)] + libres + [c for c in choix if c[0] == SANS]:
        rgb = couleur(code) if code not in (T.TEINTE, T.IMAGE, SANS, AUTO) else None
        plein = [(2, 2), (64, 2), (64, 46), (2, 46)]
        if code == T.TEINTE:
            d = [("f", [(2 + 15.5 * i, 2), (17.5 + 15.5 * i, 2), (17.5 + 15.5 * i, 46), (2 + 15.5 * i, 46)], "rgb:" + s, None)
                 for i, s in enumerate(("178,64,52", "214,170,72", "78,120,92", "58,88,140"))]
        elif code == T.IMAGE:                # une photo : un ciel, une colline, un soleil
            d = [("f", plein, "rgb:196,214,226", None), ("f", [(2, 46), (2, 34), (20, 20), (36, 34), (48, 26), (64, 38), (64, 46)], "rgb:112,138,98", None),
                 ("f", [(46, 9), (54, 9), (54, 17), (46, 17)], "rgb:240,196,88", None)]
        elif code == AUTO:
            d = [("f", plein, "rgb:%d,%d,%d" % couleur("laque_claire"), None), ("f", [(2, 2), (64, 2), (2, 46)], "rgb:%d,%d,%d" % couleur("vitrage"), None),
                 ("l", [(2, 46), (64, 2)], "fil", None)]
        elif code == SANS:
            d = [("l", plein + plein[:1], "fil", None), ("l", [(2, 46), (64, 2)], "fil", None)]
        else:
            d = [("f", plein, "rgb:%d,%d,%d" % rgb, None)]
            if code in VERRES:
                d += [("l", [(12, 40), (30, 8)], "fil", None), ("l", [(20, 40), (38, 8)], "fil", None)]
            elif code in [b[0] for b in BOIS]:
                d += [("l", [(x, 2), (x + 2, 24), (x, 46)], "rgb:%d,%d,%d" % tuple(int(q * 0.8) for q in rgb), None) for x in (12, 22, 36, 50)]
        out.append((code, lab, None, d))
    return out
