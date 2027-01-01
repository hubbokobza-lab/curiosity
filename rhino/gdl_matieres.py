# -*- coding: utf-8 -*-
"""Matières du mobilier : couleurs, matériaux de rendu et images, en un seul endroit.

Une pièce ne connaît que la couleur de chacun de ses morceaux. Ce module en déduit :
- le matériau de rendu (MATERIAUX) et son image (TEXTURES), créés par habiller() ;
- les coordonnées de texture, posées par plaquer_tout() à la fin de construire(). Un morceau dont la
  fonction a déjà posé ses coordonnées, en mètres (tubes, bois débité), les garde.
Images dessinées par tools/textures_bois.py et tools/textures_matieres.py ; aucune image extérieure.
Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import io
import os
import Rhino.Geometry as rg
import gdl_quads
import gdl_teintes

CHROME = (196, 200, 204)
CUIR_NOIR = (34, 34, 36)
CAOUTCHOUC = (28, 28, 28)
LAINE = (200, 196, 189)
PLISSE = (198, 172, 226)
CORDON = (242, 238, 246)
BOULE = (150, 92, 46)
METAL = (120, 118, 114)
OPALE = (250, 246, 236)
CHENE_CLAIR = (204, 168, 118)
CERISIER = (205, 158, 108)
NOYER_FONCE = (98, 62, 40)
TISSU_GRIS = (176, 176, 173)
INOX = (178, 179, 177)
ACIER_NOIR = (30, 30, 31)
STRATIFIE = (112, 113, 115)
FEUTRE = (236, 236, 230)
LAITON = (184, 143, 80)
INOX_SATINE = (186, 188, 190)
LAITON_SATINE = (190, 150, 88)                # uni : l'image brossée fait des ondes sur les formes rondes
TRAVERTIN = (222, 208, 186)
NOYER_FIL = (162, 120, 79)                   # bois à texture : une couleur à soi, une image chacun
NOYER_RAMAGES = (164, 122, 80)
BOIS_FONCE = (74, 46, 30)                    # hêtre courbé teinté
CANNAGE = (206, 178, 124)
CUIR = (128, 66, 36)                         # cuir patiné
PIED_FONCE = (46, 32, 24)
TISSU = (168, 160, 146)                      # bouclette écrue
CHENE = (170, 128, 84)
VELOURS = (146, 102, 32)                     # velours ocre
VELOURS_FRONCE = (147, 103, 33)              # le même, une image par coussin, froncée aux coutures
LAQUE_GRISE = (204, 202, 194)
POIGNEE = (118, 116, 110)
COQUE = (228, 224, 214)                      # plastique teinté dans la masse
LIN = (198, 188, 174)
LINGE = (240, 238, 233)                      # draps et oreillers
CUIR_ANTHRACITE = (66, 68, 69)               # cuir satiné
CHENE_BRUT = (172, 141, 104)                 # chêne brossé, un peu gris
TOILE_ECRUE = (226, 217, 203)
PAILLE = (208, 184, 146)                     # corde tressée
TISSU_ANTHRACITE = (74, 76, 80)
VELOURS_TAUPE = (142, 129, 112)
LAQUE_CREME = (216, 202, 172)
LAQUE_ORANGE = (206, 126, 50)
TECK = (226, 189, 140)
TOILE_SABLE = (201, 175, 128)
MARBRE = (232, 230, 226)                     # blanc veiné
MARBRE_NOIR = (52, 51, 53)
VERRE = (214, 226, 224)
VERRE_FUME = (92, 84, 76)
MIROIR = (222, 228, 230)
ROTIN = (190, 146, 94)
RESINE_TRESSEE = (120, 108, 94)              # fil tressé d'extérieur
CORDE_GRISE = (142, 140, 134)
PAPIER = (246, 240, 226)                     # abat-jour de papier ou de lin tendu
ACIER_BLANC = (232, 231, 226)
ACIER_SABLE = (196, 184, 164)
PEAU = (236, 226, 206)                       # peau de mouton
RIVAGE_29 = (224, 216, 208)                  # terrazzo de coquillages des appliques Rivage : une image par modèle,
RIVAGE_22 = (223, 216, 208)                  # le dégradé partant de l'ampoule, et une pour la bague
RIVAGE_20X50 = (226, 217, 209)
RIVAGE_BAGUE = (222, 214, 206)
# menuiseries (gdl_menuiserie)
LAQUE_CLAIRE = (216, 212, 204)
LAQUE_BLANCHE = (241, 240, 236)
LAQUE_ANTHRACITE = (58, 63, 67)
PVC_BLANC = (245, 245, 243)
ALU = (200, 202, 203)
ALU_BRONZE = (96, 82, 68)
VITRAGE = (215, 227, 225)
VITRAGE_EXTRA = (233, 239, 239)
VITRAGE_FUME = (93, 85, 77)
VITRAGE_DEPOLI = (225, 231, 229)
VITRAGE_REFLECHISSANT = (168, 184, 190)      # verre à couche : on voit au travers, il reflète fort (MIROIR, lui, est opaque)
PORCELAINE = (249, 247, 243)
# rideaux (gdl_rideau_tissu)
VOILAGE = (236, 232, 222)                    # on voit au travers
RIDEAU_VERT = (44, 74, 66)
RIDEAU_NUIT = (54, 62, 82)
RIDEAU_TERRE = (166, 92, 66)
RIDEAU_OCRE = (158, 112, 42)                 # uni : l'image du velours ocre fait un damier sur un rideau entier

# Matériaux de rendu, retrouvés par la couleur d'objet (chaque couleur n'a qu'un matériau) :
# nom, métal (0 à 1), rugosité, opacité, lumière propre (0 à 1).
MATERIAUX = {
    CHROME: ("Métal chromé", 1.0, 0.10, 1.0, 0.0),
    INOX: ("Inox brossé", 1.0, 0.34, 1.0, 0.0),
    LAITON: ("Laiton brossé", 1.0, 0.28, 1.0, 0.0),
    INOX_SATINE: ("Inox satiné", 1.0, 0.32, 1.0, 0.0),
    LAITON_SATINE: ("Laiton satiné", 1.0, 0.30, 1.0, 0.0),
    METAL: ("Métal mat", 1.0, 0.50, 1.0, 0.0),
    ACIER_NOIR: ("Acier laqué noir", 0.0, 0.35, 1.0, 0.0),
    CUIR_NOIR: ("Cuir noir", 0.0, 0.92, 1.0, 0.0),
    CAOUTCHOUC: ("Caoutchouc", 0.0, 0.85, 1.0, 0.0),
    LAINE: ("Tissu laine", 0.0, 1.0, 1.0, 0.0),
    TISSU_GRIS: ("Tissu gris", 0.0, 1.0, 1.0, 0.0),
    FEUTRE: ("Feutre", 0.0, 1.0, 1.0, 0.0),
    PLISSE: ("Papier plissé", 0.0, 0.90, 1.0, 0.0),
    CORDON: ("Cordon", 0.0, 0.90, 1.0, 0.0),
    BOULE: ("Céramique vernissée", 0.0, 0.22, 1.0, 0.0),
    OPALE: ("Verre opale", 0.0, 0.30, 1.0, 0.25),
    CHENE_CLAIR: ("Chêne clair", 0.0, 0.65, 1.0, 0.0),
    CERISIER: ("Bois miel", 0.0, 0.50, 1.0, 0.0),
    NOYER_FONCE: ("Noyer foncé", 0.0, 0.48, 1.0, 0.0),
    STRATIFIE: ("Stratifié mat", 0.0, 0.60, 1.0, 0.0),
    TRAVERTIN: ("Travertin", 0.0, 0.65, 1.0, 0.0),
    NOYER_FIL: ("Noyer de fil", 0.0, 0.55, 1.0, 0.0),
    NOYER_RAMAGES: ("Noyer ramageux", 0.0, 0.55, 1.0, 0.0),
    # pièces de gdl_mobilier
    BOIS_FONCE: ("Hêtre teinté", 0.0, 0.38, 1.0, 0.0),
    CANNAGE: ("Cannage", 0.0, 0.80, 1.0, 0.0),
    CUIR: ("Cuir patiné", 0.0, 0.92, 1.0, 0.0),
    PIED_FONCE: ("Bois noirci", 0.0, 0.88, 1.0, 0.0),
    TISSU: ("Bouclette", 0.0, 1.0, 1.0, 0.0),
    VELOURS: ("Velours", 0.0, 1.0, 1.0, 0.0),
    VELOURS_FRONCE: ("Velours froncé", 0.0, 1.0, 1.0, 0.0),
    LAQUE_GRISE: ("Laque gris clair", 0.0, 0.55, 1.0, 0.0),
    POIGNEE: ("Rainure de poignée", 0.0, 0.70, 1.0, 0.0),
    COQUE: ("Coque teintée", 0.0, 0.42, 1.0, 0.0),
    LIN: ("Toile de lin", 0.0, 1.0, 1.0, 0.0),
    LINGE: ("Linge blanc", 0.0, 1.0, 1.0, 0.0),
    CHENE: ("Chêne", 0.0, 0.55, 1.0, 0.0),
    CUIR_ANTHRACITE: ("Cuir anthracite", 0.0, 1.0, 1.0, 0.0),
    CHENE_BRUT: ("Chêne brossé", 0.0, 0.88, 1.0, 0.0),
    TOILE_ECRUE: ("Toile écrue", 0.0, 1.0, 1.0, 0.0),
    VOILAGE: ("Voilage", 0.0, 1.0, 0.62, 0.0),
    RIDEAU_VERT: ("Tissu vert sapin", 0.0, 1.0, 1.0, 0.0),
    RIDEAU_NUIT: ("Tissu bleu nuit", 0.0, 1.0, 1.0, 0.0),
    RIDEAU_TERRE: ("Tissu terre cuite", 0.0, 1.0, 1.0, 0.0),
    RIDEAU_OCRE: ("Tissu ocre", 0.0, 1.0, 1.0, 0.0),
    PAILLE: ("Corde tressée", 0.0, 1.0, 1.0, 0.0),
    TISSU_ANTHRACITE: ("Laine anthracite", 0.0, 1.0, 1.0, 0.0),
    VELOURS_TAUPE: ("Velours taupe", 0.0, 1.0, 1.0, 0.0),
    LAQUE_CREME: ("Laque crème", 0.0, 0.50, 1.0, 0.0),
    LAQUE_ORANGE: ("Laque orange", 0.0, 0.50, 1.0, 0.0),
    TECK: ("Teck", 0.0, 0.85, 1.0, 0.0),
    TOILE_SABLE: ("Toile sable", 0.0, 1.0, 1.0, 0.0),
    MARBRE: ("Marbre blanc", 0.0, 0.30, 1.0, 0.0),
    MARBRE_NOIR: ("Marbre noir", 0.0, 0.28, 1.0, 0.0),
    VERRE: ("Verre clair", 0.0, 0.05, 0.28, 0.0),
    VERRE_FUME: ("Verre fumé", 0.0, 0.05, 0.55, 0.0),
    MIROIR: ("Miroir", 1.0, 0.03, 1.0, 0.0),
    ROTIN: ("Rotin", 0.0, 0.60, 1.0, 0.0),
    RESINE_TRESSEE: ("Résine tressée", 0.0, 0.80, 1.0, 0.0),
    CORDE_GRISE: ("Corde grise", 0.0, 1.0, 1.0, 0.0),
    PAPIER: ("Abat-jour de papier", 0.0, 0.90, 1.0, 0.12),
    ACIER_BLANC: ("Acier laqué blanc", 0.0, 0.40, 1.0, 0.0),
    ACIER_SABLE: ("Acier laqué sable", 0.0, 0.45, 1.0, 0.0),
    PEAU: ("Peau de mouton", 0.0, 1.0, 1.0, 0.0),
    RIVAGE_29: ("Terrazzo de coquillages, Rivage 29", 0.0, 0.62, 1.0, 0.0),
    RIVAGE_22: ("Terrazzo de coquillages, Rivage 22", 0.0, 0.62, 1.0, 0.0),
    RIVAGE_20X50: ("Terrazzo de coquillages, Rivage 20x50", 0.0, 0.62, 1.0, 0.0),
    RIVAGE_BAGUE: ("Terrazzo de coquillages, bague", 0.0, 0.62, 1.0, 0.0),
    PORCELAINE: ("Porcelaine", 0.0, 0.30, 1.0, 0.25),
    LAQUE_CLAIRE: ("Laque claire", 0.0, 0.45, 1.0, 0.0),
    LAQUE_BLANCHE: ("Laque blanche", 0.0, 0.45, 1.0, 0.0),
    LAQUE_ANTHRACITE: ("Laque anthracite", 0.0, 0.45, 1.0, 0.0),
    PVC_BLANC: ("PVC blanc", 0.0, 0.30, 1.0, 0.0),
    ALU: ("Aluminium anodisé", 1.0, 0.38, 1.0, 0.0),
    ALU_BRONZE: ("Aluminium anodisé bronze", 1.0, 0.38, 1.0, 0.0),
    VITRAGE: ("Vitrage clair", 0.0, 0.02, 0.10, 0.0),
    VITRAGE_EXTRA: ("Vitrage extra-clair", 0.0, 0.02, 0.05, 0.0),
    VITRAGE_FUME: ("Vitrage fumé", 0.0, 0.02, 0.45, 0.0),
    VITRAGE_DEPOLI: ("Vitrage dépoli", 0.0, 0.35, 0.35, 0.0),
    VITRAGE_REFLECHISSANT: ("Vitrage réfléchissant", 0.5, 0.02, 0.30, 0.0),
}

# Verres de menuiserie : indice de réfraction, rugosité de ce qu'on voit au travers (dépoli).
VERRES = {VITRAGE: (1.52, 0.0), VITRAGE_EXTRA: (1.52, 0.0), VITRAGE_FUME: (1.52, 0.0), VITRAGE_DEPOLI: (1.52, 0.55),
          VITRAGE_REFLECHISSANT: (1.52, 0.0)}

# Part de reflet, quand elle n'est pas celle de Rhino (0,5) : étoffes mates, cuir satiné.
REFLET = {TOILE_SABLE: 0.0, TISSU_ANTHRACITE: 0.0, VELOURS_TAUPE: 0.0, PAILLE: 0.0, VELOURS: 0.0, VELOURS_FRONCE: 0.0, TOILE_ECRUE: 0.0, CUIR_ANTHRACITE: 0.25}

# Images : fichier, côté réel couvert (en mètres), sens.
# "long" : le fil suit la plus grande dimension du morceau ; "droit" : à la verticale, ou en profondeur à plat.
BOIS = "long"
TEXTURES = {
    # coordonnées posées par gdl_mobilier_luminaires.rivage, déjà de 0 à 1 ; images : tools/textures_rivage.py
    RIVAGE_29: ("rivage_29.jpg", 1.0, None),
    RIVAGE_22: ("rivage_22.jpg", 1.0, None),
    RIVAGE_20X50: ("rivage_20x50.jpg", 1.0, None),
    RIVAGE_BAGUE: ("rivage_bague.jpg", 1.0, None),
    NOYER_FIL: ("noyer_fil.jpg", 1.0, BOIS),
    NOYER_RAMAGES: ("noyer_ramages.jpg", 1.0, BOIS),
    CHENE_CLAIR: ("chene_fil.jpg", 1.0, BOIS),
    CHENE: ("chene_dore_fil.jpg", 1.0, BOIS),
    CERISIER: ("cerisier_fil.jpg", 1.0, BOIS),
    NOYER_FONCE: ("noyer_fonce_fil.jpg", 1.0, BOIS),
    BOIS_FONCE: ("hetre_fil.jpg", 1.0, BOIS),
    PIED_FONCE: ("bois_noirci_fil.jpg", 1.0, BOIS),
    TISSU_GRIS: ("tissu_gris.jpg", 0.50, "droit"),
    LAINE: ("tissu_laine.jpg", 0.50, "droit"),
    TISSU: ("tissu_bouclette.jpg", 0.40, "droit"),
    FEUTRE: ("feutre.jpg", 0.30, "droit"),
    LIN: ("tissu_lin.jpg", 0.50, "droit"),
    VELOURS: ("velours.jpg", 0.45, "droit"),
    VELOURS_FRONCE: ("velours_fronces.jpg", 1.0, "droit"),
    CUIR: ("cuir_patine.jpg", 0.45, "droit"),
    CUIR_NOIR: ("cuir_noir.jpg", 0.40, "droit"),
    CUIR_ANTHRACITE: ("cuir_anthracite.jpg", 0.40, "droit"),
    CHENE_BRUT: ("chene_brut_fil.jpg", 1.0, BOIS),
    TECK: ("teck_fil.jpg", 1.0, BOIS),
    TOILE_SABLE: ("toile_sable.jpg", 0.50, "droit"),
    TOILE_ECRUE: ("toile_ecrue.jpg", 0.50, "droit"),
    PAILLE: ("corde_tressee.jpg", 1.0, "droit"),
    TISSU_ANTHRACITE: ("laine_anthracite.jpg", 0.30, "droit"),
    VELOURS_TAUPE: ("velours_taupe.jpg", 0.45, "droit"),
    CANNAGE: ("cannage.jpg", 0.11, "droit"),
    TRAVERTIN: ("travertin.jpg", 0.80, "droit"),
    MARBRE: ("marbre_blanc.jpg", 1.20, "droit"),
    MARBRE_NOIR: ("marbre_noir.jpg", 1.20, "droit"),
    RESINE_TRESSEE: ("tressage_resine.jpg", 0.20, "droit"),
    ROTIN: ("rotin.jpg", 0.20, BOIS),
    PEAU: ("peau_mouton.jpg", 0.40, "droit"),
    INOX: ("inox_brosse.jpg", 0.25, BOIS),
    LAITON: ("laiton_brosse.jpg", 0.25, BOIS),
}
import cuisine_facades
MATERIAUX.update((k, f) for k, f in cuisine_facades.MATERIAUX.items() if k not in MATERIAUX)   # laques, pierres et caisson de la cuisine
import terre_plan
for _c, _n, _rgb, _r, _o in terre_plan.MATIERES:                    # terres, émaux et verres (gdl_terre) ; le verre clair et le fumé existent déjà
    if _rgb:
        MATERIAUX.setdefault(_rgb, (_n, 0.0, _r, _o, 0.0))
        if _o < 1:
            VERRES[_rgb] = (1.5, _r if _r > 0.1 else 0.0)
for _c, _n, _rgb, _r in terre_plan.COULURES[1:]:
    MATERIAUX.setdefault(_rgb, (u"Coulure, " + _n.lower(), 0.0, _r, 1.0, 0.0))
TEXTURES.update(cuisine_facades.TEXTURES)      # placages à l'échelle réelle
IMAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures_mobilier")
gdl_teintes.brancher(MATERIAUX, TEXTURES, VERRES)      # teintes libres et images personnelles s'inscrivent dans les mêmes tables


# ----------------------------------------------------------------------------
# Coordonnées de texture
# ----------------------------------------------------------------------------
def plaquer(m, sens, endroit=False):
    """Copie du maillage avec l'image projetée, en mètres, sur les trois plans principaux. Chaque face
    prend le plan qui lui fait front ; aux changements de plan les points sont doublés, avec les mêmes
    normales : la forme et son ombrage ne changent pas. endroit : l'image se lit à l'endroit sur les faces opposées aussi."""
    if m.Normals.Count != m.Vertices.Count:
        m.Normals.ComputeNormals()
    if m.FaceNormals.Count != m.Faces.Count:
        m.FaceNormals.ComputeFaceNormals()
    v = 2
    if sens == BOIS:
        b = m.GetBoundingBox(True).Diagonal
        d = (b.X, b.Y, b.Z)
        v = d.index(max(d))
    # pour chaque plan (axe de la normale) : axe en travers de l'image, axe le long
    plans = []
    for a in range(3):
        l = v if a != v else (1 if a == 2 else 2)
        plans.append((3 - a - l, l))
    pts = m.Vertices.ToPoint3dArray()
    nor = [m.Normals[i] for i in range(m.Normals.Count)]
    out = rg.Mesh()
    deja = {}
    for i in range(m.Faces.Count):
        f = m.Faces[i]
        q = m.FaceNormals[i]
        n = (abs(q.X), abs(q.Y), abs(q.Z))
        a = n.index(max(n))
        tr, lo = plans[a]
        e = 1.0
        if endroit and ((a, tr) in ((0, 1), (1, 2), (2, 0))) != ((q.X, q.Y, q.Z)[a] > 0):
            e = -1.0
        s = []
        for k in ((f.A, f.B, f.C, f.D) if f.IsQuad else (f.A, f.B, f.C)):
            c = deja.get((k, a, e))
            if c is None:
                p = pts[k]
                c = deja[k, a, e] = out.Vertices.Add(p)
                out.Normals.Add(nor[k])
                p = (p.X, p.Y, p.Z)
                out.TextureCoordinates.Add(e * p[tr], p[lo])
            s.append(c)
        out.Faces.AddFace(*s)
    return out


def cotes(rgb):
    """Largeur et hauteur réelles, en mètres, d'une image ; (1, 1) sans image. Les nôtres sont carrées."""
    t = TEXTURES.get(tuple(int(q) for q in rgb))
    return (1.0, 1.0) if t is None else (float(t[1]), float(t[1]) * (t[3] if len(t) > 3 else 1.0))


def a_l_echelle(UV, rgb):
    """Coordonnées en mètres ramenées à celles d'une image personnelle ; telles quelles pour les autres."""
    if gdl_teintes.image_de(rgb) is None:
        return UV
    cu, cv = cotes(rgb)
    return [(u / cu, v / cv) for u, v in UV]


def projeter(m, rgb, k=1.0):
    """Copie du maillage avec l'image personnelle de cette couleur, à l'échelle vraie : chaque face la reçoit du plan principal qui lui fait front,
    à l'endroit vue du dehors. Les coordonnées sont dans la pièce : tourner ou retourner son bloc ne l'étire pas. k : unités par mètre."""
    cu, cv = cotes(rgb)
    m = plaquer(m, TEXTURES[tuple(int(q) for q in rgb)][2], True)
    for i in range(m.TextureCoordinates.Count):
        t = m.TextureCoordinates[i]
        m.TextureCoordinates.SetTextureCoordinate(i, rg.Point2f(t.X / (k * cu), t.Y / (k * cv)))
    return m


def poser_image(g, rgb, k=1.0):
    """Image personnelle sur une pièce, maillage ou solide déjà maillé. Un maillage qui a ses coordonnées les garde."""
    if isinstance(g, rg.Brep):
        for f in g.Faces:
            m = f.GetMesh(rg.MeshType.Render)
            if m is not None:
                f.SetMesh(rg.MeshType.Render, projeter(m, rgb, k))
    elif isinstance(g, rg.Mesh) and g.TextureCoordinates.Count != g.Vertices.Count:
        g.CopyFrom(projeter(g, rgb, k))


def poser_images(doc, geoms, attrs, k):
    """Matériau et coordonnées de toutes les pièces à image personnelle ; appelé par gdl_maillage_leger.finir, donc pour tous les outils."""
    for g, a in zip(geoms, attrs):
        c = (a.ObjectColor.R, a.ObjectColor.G, a.ObjectColor.B)
        if gdl_teintes.image_de(c) is not None:
            if a.MaterialIndex < 0:
                habiller(doc, a, c)
            poser_image(g, c, k)


def oriente(rgb):
    """Vrai si l'image de cette couleur a un sens (bois, métal brossé) : à poser morceau par morceau par gdl_fil.poser."""
    image = TEXTURES.get(tuple(int(q) for q in rgb))
    return image is not None and image[2] == BOIS


def coordonner(m, UV):
    """Donne au maillage les coordonnées d'image rendues par gdl_fil.poser, en mètres."""
    m.TextureCoordinates.Clear()
    for u, v in UV:
        m.TextureCoordinates.Add(u, v)
    return m


def coordonner_plan(b, rgb, k, place):
    """Coordonnées d'image d'un plan de travail déjà maillé. place(point en mètres, normale sortante, chant arrondi) rend
    (en travers du fil, le long du fil). Vaut pour toute matière à image : sans cela, Rhino étire l'image sur chaque face."""
    image = TEXTURES.get(tuple(int(q) for q in rgb))
    if image is None:
        return
    sens, (cu, cv) = image[2], cotes(rgb)
    for f in b.Faces:
        m = f.GetMesh(rg.MeshType.Render)
        if m is None:
            continue
        plane = f.IsPlanar(1e-4 * k)
        n = f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid)
        s = -1.0 if f.OrientationIsReversed else 1.0
        n = (n.X * s, n.Y * s, n.Z * s)
        UV = []
        for p in m.Vertices.ToPoint3dArray():
            t, l = place((p.X / k, p.Y / k, p.Z / k), n, not plane)
            UV.append((t / cu, l / cv) if sens == BOIS else (l / cu, t / cv))
        coordonner(m, UV)
        f.SetMesh(rg.MeshType.Render, m)


def coordonner_solide(b, rgb, k):
    """Même règle pour un solide déjà maillé (gdl_maillage_leger.finir) : le fil suit son plus grand côté. k : unités du
    document par mètre."""
    if not oriente(rgb) or gdl_teintes.image_de(rgb):      # une image personnelle est déjà posée (poser_images)
        return
    cote = float(TEXTURES[tuple(int(q) for q in rgb)][1])
    d = b.GetBoundingBox(True).Diagonal
    d = (d.X, d.Y, d.Z)
    v = d.index(max(d))
    for f in b.Faces:
        m = f.GetMesh(rg.MeshType.Render)
        if m is None:
            continue
        n = f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid)
        n = (abs(n.X), abs(n.Y), abs(n.Z))
        a = n.index(max(n))
        lo = v if a != v else (1 if a == 2 else 2)
        tr = 3 - a - lo
        P = [(p.X / k, p.Y / k, p.Z / k) for p in m.Vertices.ToPoint3dArray()]
        coordonner(m, [(p[tr] / cote, p[lo] / cote) for p in P])
        f.SetMesh(rg.MeshType.Render, m)


def plaquer_tout(morceaux):
    """[(maillage, rgb, kind)] prêt à poser : triangles réunis en quadrilatères, coordonnées d'image posées au besoin, puis
    mises à l'échelle. Tout le mobilier passe ici."""
    out = []
    for m, rgb, kind in morceaux:
        gdl_quads.reunir(m)
        image = TEXTURES.get(tuple(int(q) for q in rgb))
        if image is not None:
            sens, (cu, cv) = image[2], cotes(rgb)
            if m.TextureCoordinates.Count != m.Vertices.Count:
                m = plaquer(m, sens, gdl_teintes.image_de(rgb) is not None)
            if cu != 1.0 or cv != 1.0:
                for i in range(m.TextureCoordinates.Count):
                    t = m.TextureCoordinates[i]
                    m.TextureCoordinates.SetTextureCoordinate(i, rg.Point2f(t.X / cu, t.Y / cv))
        out.append((m, rgb, kind))
    return out


# ----------------------------------------------------------------------------
# Matériaux
# ----------------------------------------------------------------------------
_COPIES = {}


def image_locale(nom):
    """Copie de l'image sur le poste, à côté des objets téléchargés : les fichiers Rhino la retrouvent
    sans accès au dossier du module. À défaut, l'image du module.

    Le nom porte l'empreinte du contenu : une image redessinée ne remplace pas celle des anciens fichiers."""
    if nom in _COPIES and os.path.exists(_COPIES[nom]):
        return _COPIES[nom]
    source = os.path.join(IMAGES, nom)
    try:
        import hashlib
        import gdl_sync
        with io.open(source, "rb") as f:
            contenu = f.read()
        d = os.path.join(gdl_sync.dossier(), "textures")
        if not os.path.isdir(d):
            os.makedirs(d)
        base, ext = os.path.splitext(os.path.basename(nom))      # une image personnelle est donnée par son chemin
        copie = os.path.join(d, "%s_%s%s" % (base, hashlib.md5(contenu).hexdigest()[:8], ext))
        if not os.path.exists(copie) or os.path.getsize(copie) != len(contenu):
            with io.open(copie, "wb") as f:
                f.write(contenu)
        _COPIES[nom] = copie
        return copie
    except Exception:
        return source


_DITES, _EMPREINTES = set(), {}
ABSENTE = u" (image absente)"


def _empreinte(chemin):
    """Empreinte du contenu d'une image personnelle : retouchée, elle a un autre matériau. None si elle n'est plus là."""
    try:
        import hashlib
        cle = (chemin, os.path.getmtime(chemin), os.path.getsize(chemin))
        if cle not in _EMPREINTES:
            with io.open(chemin, "rb") as f:
                _EMPREINTES[cle] = hashlib.md5(f.read()).hexdigest()[:6]
        return _EMPREINTES[cle]
    except (IOError, OSError):
        return None


def materiau(doc, rgb):
    """Indice du matériau physique de cette couleur dans le document (créé au besoin), ou -1."""
    fiche = MATERIAUX.get(tuple(int(q) for q in rgb))
    if fiche is None:
        return -1
    import Rhino
    nom, metal, rugosite, opacite, lumiere = fiche
    nom = u"Curiosity - " + (nom if isinstance(nom, type(u"")) else nom.decode("utf-8"))
    perso, image = gdl_teintes.image_de(rgb), TEXTURES.get(tuple(int(q) for q in rgb), (None,))[0]
    if perso is not None:
        empreinte = _empreinte(image)
        if empreinte is None:                # fichier parti : le matériau déjà dans le dessin a encore l'image, sinon la couleur de secours
            if image not in _DITES:
                _DITES.add(image)
                print(u"Curiosity : " + gdl_teintes.manque(gdl_teintes.image(image, perso["largeur"], perso["rgb"], perso["rapport"])))
            for m in doc.Materials:
                if not m.IsDeleted and (m.Name or u"").startswith(nom + u" ") and not m.Name.endswith(ABSENTE):
                    return m.Index
            nom, image = nom + ABSENTE, None
        else:
            nom += u" " + empreinte
    # Rhino recopie ensuite le matériau pour chaque morceau du bloc ; le panneau Matériaux n'en montre qu'un par nom
    for m in doc.Materials:
        if not m.IsDeleted and m.Name == nom:
            return m.Index
    m = Rhino.DocObjects.Material()
    m.Name = nom
    c = [q / 255.0 for q in rgb]
    m.DiffuseColor = _couleur(rgb)
    m.ToPhysicallyBased()
    p = m.PhysicallyBased
    p.BaseColor = Rhino.Display.Color4f(c[0], c[1], c[2], 1.0)
    p.Metallic = metal
    p.Roughness = rugosite
    p.Opacity = opacite
    verre = VERRES.get(tuple(int(q) for q in rgb))
    if verre is not None:
        p.OpacityIOR, p.OpacityRoughness = verre
    reflet = REFLET.get(tuple(int(q) for q in rgb))
    if reflet is not None:
        p.Specular = reflet
    if lumiere:
        p.Emission = Rhino.Display.Color4f(c[0] * lumiere, c[1] * lumiere, c[2] * lumiere, 1.0)
    if image:
        try:
            t = Rhino.DocObjects.Texture()
            t.FileName = image_locale(image)
            m.SetTexture(t, Rhino.DocObjects.TextureType.PBR_BaseColor)
            # Pour un fichier transmis : l'image entre dans la table du document. Rhino la ressort alors
            # dans un dossier propre à chaque ouverture ; sans cela, le bois est noir dès la deuxième.
            doc.Bitmaps.AddBitmap(t.FileName, True)
        except Exception as ex:              # sans image, il reste la couleur unie
            print("texture indisponible : %s" % ex)
    return doc.Materials.Add(m)


def _couleur(rgb):
    from System.Drawing import Color
    return Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))


def habiller(doc, attributs, rgb):
    """Pose couleur d'objet et matériau de rendu sur des attributs d'objet."""
    import Rhino
    attributs.ObjectColor = _couleur(rgb)
    attributs.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
    i = materiau(doc, rgb)
    if i >= 0:
        attributs.MaterialIndex = i
        attributs.MaterialSource = Rhino.DocObjects.ObjectMaterialSource.MaterialFromObject
    return attributs
