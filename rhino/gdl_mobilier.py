# -*- coding: utf-8 -*-
"""Mobilier dessiné par Curiosity « dans l'esprit de » : des archétypes, sans modèle ni marque.

Pièces témoins (docs/liste-mobilier.md, priorité 1) :
    chaise bistrot   bois courbé, assise ronde cannée, dossier en arceau   réglage : hauteur d'assise
    fauteuil club    accoudoirs épais arrondis, assise profonde            réglage : largeur
    canapé droit     accoudoirs, coussins d'assise et de dossier séparés  réglage : 2, 3 ou 4 places

Toute la géométrie est en maillages, en mètres, dans le repère des objets d'Archicad :
X largeur (de 0 à A), Y profondeur (avant en y = 0, dos en y = B), Z hauteur (sol en z = 0).
Trois niveaux de détail, comme la végétation :
    silhouette     volumes simples, peu de faces : plans et dispositions chargées
    intermediaire  formes arrondies, sans les petits éléments
    complet        tout le dessin (anneaux, bombé des coussins, arrondis fins)

Pour la disposition dans une emprise : DISPOSABLES (docs/disposition-interface.md).
Pour une fiche dans le sélecteur : spec(cle).

Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg

ID = "MOBILIER"
PREFIX = ID + ":"
VERSION = "mob1"
DETAILS = [("silhouette", "Silhouette"), ("intermediaire", "Intermédiaire"), ("complet", "Complet")]

BOIS_FONCE = (74, 46, 30)      # hêtre courbé teinté
CANNAGE = (206, 178, 124)
CUIR = (138, 74, 40)           # cuir patiné
PIED_FONCE = (46, 32, 24)
TISSU = (156, 150, 141)        # tissu chiné gris chaud
CHENE = (170, 128, 84)

# finesse par niveau : côtés des tubes, pas le long des courbes, subdivisions des arrondis
FINESSE = {
    "silhouette": {"cotes": 5, "pas": 8, "arrondi": 0},
    "intermediaire": {"cotes": 8, "pas": 18, "arrondi": 2},
    "complet": {"cotes": 14, "pas": 48, "arrondi": 5},
}


def _detail(reglages):
    d = (reglages or {}).get("detail") or "intermediaire"
    return d if d in FINESSE else "intermediaire"


# ----------------------------------------------------------------------------
# Maillages de base
# ----------------------------------------------------------------------------
def _fini(m):
    """Soude, calcule les normales et oriente vers l'extérieur."""
    m.Vertices.CombineIdentical(True, True)
    m.Normals.ComputeNormals()
    m.Compact()
    try:
        if m.IsClosed and m.Volume() < 0:
            m.Flip(True, True, True)
    except Exception:
        pass
    return m


def _coords(a0, a1, r, n, milieu=1):
    """Coordonnées le long d'un axe : n pas dans chaque arrondi (angles réguliers), milieu pas au centre."""
    out = []
    for k in range(n + 1):
        al = math.radians(45.0) * (n - k) / n
        out.append(a0 + r - r * math.tan(al))
    for k in range(1, milieu):
        out.append(a0 + r + (a1 - a0 - 2 * r) * k / milieu)
    for k in range(n + 1):
        al = math.radians(45.0) * k / n
        out.append(a1 - r + r * math.tan(al))
    return out


def boite(x0, x1, y0, y1, z0, z1, r=0.0, n=0, bombe=0.0):
    """Boîte aux arêtes arrondies (rayon r, n subdivisions par quart d'arrondi), dessus bombé.

    r = 0 ou n = 0 : boîte droite à 12 triangles. bombe : flèche du dessus au centre (coussins).
    """
    if x0 > x1: x0, x1 = x1, x0
    if y0 > y1: y0, y1 = y1, y0
    if z0 > z1: z0, z1 = z1, z0
    r = min(r, (x1 - x0) / 2.0 - 1e-4, (y1 - y0) / 2.0 - 1e-4, (z1 - z0) / 2.0 - 1e-4)
    if r <= 1e-4 or n <= 0:
        m = rg.Mesh.CreateFromBox(rg.BoundingBox(x0, y0, z0, x1, y1, z1), 1, 1, 1)
        return _fini(m)
    mil = 4 if bombe > 0 else 1
    cx, cy, cz = _coords(x0, x1, r, n, mil), _coords(y0, y1, r, n, mil), _coords(z0, z1, r, n, 1)
    ix, iy, iz = (x0 + r, x1 - r), (y0 + r, y1 - r), (z0 + r, z1 - r)
    m = rg.Mesh()

    def proj(x, y, z):
        qx, qy, qz = min(max(x, ix[0]), ix[1]), min(max(y, iy[0]), iy[1]), min(max(z, iz[0]), iz[1])
        vx, vy, vz = x - qx, y - qy, z - qz
        l = math.sqrt(vx * vx + vy * vy + vz * vz)
        if l < 1e-12:
            return x, y, z
        return qx + vx * r / l, qy + vy * r / l, qz + vz * r / l

    # six faces : (axe normal, valeur, axes du quadrillage, sens à retourner pour la normale sortante)
    faces = [("z", z1, cx, cy, False), ("z", z0, cx, cy, True), ("y", y0, cx, cz, False),
             ("y", y1, cx, cz, True), ("x", x0, cy, cz, True), ("x", x1, cy, cz, False)]
    for axe, val, us, vs, inv in faces:
        base = m.Vertices.Count
        for v in vs:
            for u in us:
                if axe == "z":
                    p = proj(u, v, val)
                elif axe == "y":
                    p = proj(u, val, v)
                else:
                    p = proj(val, u, v)
                m.Vertices.Add(p[0], p[1], p[2])
        nu = len(us)
        for j in range(len(vs) - 1):
            for i in range(nu - 1):
                a = base + j * nu + i
                if inv:
                    m.Faces.AddFace(a, a + nu, a + nu + 1, a + 1)
                else:
                    m.Faces.AddFace(a, a + 1, a + nu + 1, a + nu)
    if bombe > 0:
        mx, my, hx, hy = (x0 + x1) / 2.0, (y0 + y1) / 2.0, (x1 - x0) / 2.0, (y1 - y0) / 2.0
        zc = (z0 + z1) / 2.0
        for k in range(m.Vertices.Count):
            p = m.Vertices[k]
            if p.Z > zc:
                u, v = (p.X - mx) / hx, (p.Y - my) / hy
                f = max(0.0, 1 - u * u) * max(0.0, 1 - v * v)
                m.Vertices.SetVertex(k, p.X, p.Y, p.Z + bombe * f * (p.Z - zc) / (z1 - zc))
    return _fini(m)


def tube(points, rayon, cotes, pas, rayon_fin=None):
    """Tube fermé aux deux bouts, le long d'une courbe lisse passant par les points."""
    if len(points) == 2:
        crv = rg.LineCurve(points[0], points[1])
        pas = 1
    else:
        crv = rg.Curve.CreateInterpolatedCurve(points, 3)
    dom = crv.Domain
    ts = [dom.ParameterAt(i / float(pas)) for i in range(pas + 1)]
    cadres = crv.GetPerpendicularFrames(ts)
    r1 = rayon if rayon_fin is None else rayon_fin
    m = rg.Mesh()
    for i, pl in enumerate(cadres):
        r = rayon + (r1 - rayon) * i / float(pas)
        for j in range(cotes):
            a = 2 * math.pi * j / cotes
            m.Vertices.Add(pl.Origin + pl.XAxis * (r * math.cos(a)) + pl.YAxis * (r * math.sin(a)))
    for i in range(pas):
        for j in range(cotes):
            a, b = i * cotes + j, i * cotes + (j + 1) % cotes
            m.Faces.AddFace(a, b, b + cotes, a + cotes)
    for i, bout in ((0, True), (pas, False)):
        c = m.Vertices.Add(cadres[i].Origin)
        for j in range(cotes):
            a, b = i * cotes + j, i * cotes + (j + 1) % cotes
            if bout:
                m.Faces.AddFace(c, b, a)
            else:
                m.Faces.AddFace(c, a, b)
    return _fini(m)


def anneau(cx, cy, z, rx, ry, rayon, cotes, pas):
    """Anneau horizontal (tore sur une ellipse de demi-axes rx, ry)."""
    m = rg.Mesh()
    for i in range(pas):
        t = 2 * math.pi * i / pas
        px, py = cx + rx * math.cos(t), cy + ry * math.sin(t)
        nx, ny = math.cos(t) / rx, math.sin(t) / ry
        l = math.hypot(nx, ny)
        nx, ny = nx / l, ny / l
        for j in range(cotes):
            b = 2 * math.pi * j / cotes
            m.Vertices.Add(px + rayon * math.cos(b) * nx, py + rayon * math.cos(b) * ny, z + rayon * math.sin(b))
    for i in range(pas):
        for j in range(cotes):
            a = i * cotes + j
            b = i * cotes + (j + 1) % cotes
            c = ((i + 1) % pas) * cotes + (j + 1) % cotes
            d = ((i + 1) % pas) * cotes + j
            m.Faces.AddFace(a, d, c, b)
    return _fini(m)


def profil_arrondi(l, z0, z1, r_haut, r_bas, n):
    """Contour (u, z) d'une section de largeur l (u de -l/2 à l/2), coins du haut arrondis à r_haut."""
    pts = []
    def coin(cu, cz, r, a0, a1):
        k = max(1, n)
        for i in range(k + 1):
            a = math.radians(a0 + (a1 - a0) * i / float(k))
            pts.append((cu + r * math.cos(a), cz + r * math.sin(a)))
    h = l / 2.0
    coin(h - r_bas, z0 + r_bas, r_bas, -90, 0)
    coin(h - r_haut, z1 - r_haut, r_haut, 0, 90)
    coin(-h + r_haut, z1 - r_haut, r_haut, 90, 180)
    coin(-h + r_bas, z0 + r_bas, r_bas, 180, 270)
    return pts


def balayage(chemin, profil, hauteur=None, z0=0.0):
    """Section (u, z) balayée le long d'un chemin plan [(x, y)], u vers la gauche du sens de marche.

    hauteur(i) : hauteur du dessus au i-ème point (le haut du profil est étiré, le bas reste en z0).
    Les deux bouts sont fermés.
    """
    m = rg.Mesh()
    zmax = max(z for _u, z in profil)
    npf = len(profil)
    for i, (x, y) in enumerate(chemin):
        a, b = chemin[max(0, i - 1)], chemin[min(len(chemin) - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        l = math.hypot(tx, ty)
        nx, ny = -ty / l, tx / l
        k = 1.0 if hauteur is None else (hauteur(i) - z0) / (zmax - z0)
        for u, z in profil:
            m.Vertices.Add(x + u * nx, y + u * ny, z0 + (z - z0) * k)
    nc = len(chemin)
    for i in range(nc - 1):
        for j in range(npf):
            a, b = i * npf + j, i * npf + (j + 1) % npf
            m.Faces.AddFace(a, b, b + npf, a + npf)
    for i, debut in ((0, True), (nc - 1, False)):
        cx = sum(m.Vertices[i * npf + j].X for j in range(npf)) / npf
        cy = sum(m.Vertices[i * npf + j].Y for j in range(npf)) / npf
        cz = sum(m.Vertices[i * npf + j].Z for j in range(npf)) / npf
        c = m.Vertices.Add(cx, cy, cz)
        for j in range(npf):
            a, b = i * npf + j, i * npf + (j + 1) % npf
            if debut:
                m.Faces.AddFace(c, b, a)
            else:
                m.Faces.AddFace(c, a, b)
    m = _fini(m)
    m.Unweld(math.radians(40), True)      # arête vive entre la face avant et le dessus roulé
    return m


def fer_a_cheval(x0, x1, y_avant, y_dos, R, pas_droit, pas_coin):
    """Chemin plan en U : montée le long de x0, coin arrondi, dos le long de y_dos, coin, descente le long de x1."""
    pts = []
    for i in range(pas_droit):
        pts.append((x0, y_avant + (y_dos - R - y_avant) * i / float(pas_droit)))
    for i in range(pas_coin + 1):
        a = math.radians(180 - 90 * i / float(pas_coin))
        pts.append((x0 + R + R * math.cos(a), y_dos - R + R * math.sin(a)))
    nd = max(1, pas_droit // 2)
    for i in range(1, nd):
        pts.append((x0 + R + (x1 - x0 - 2 * R) * i / float(nd), y_dos))
    for i in range(pas_coin + 1):
        a = math.radians(90 - 90 * i / float(pas_coin))
        pts.append((x1 - R + R * math.cos(a), y_dos - R + R * math.sin(a)))
    for i in range(1, pas_droit + 1):
        pts.append((x1, y_dos - R - (y_dos - R - y_avant) * i / float(pas_droit)))
    return pts


def disque(cx, cy, z0, z1, rayon, cotes):
    return tube([rg.Point3d(cx, cy, z0), rg.Point3d(cx, cy, z1)], rayon, cotes, 1)


def _tourner_x(m, angle_deg, y, z):
    """Incline autour d'un axe parallèle à X passant par (y, z) ; angle > 0 : le haut part vers +Y."""
    m.Transform(rg.Transform.Rotation(math.radians(-angle_deg), rg.Vector3d.XAxis, rg.Point3d(0, y, z)))
    return m


def _sym(points, cx):
    """Points d'un côté (x < cx), suivis de leur symétrique dans l'ordre inverse."""
    return list(points) + [rg.Point3d(2 * cx - p.X, p.Y, p.Z) for p in reversed(points)]


# ----------------------------------------------------------------------------
# Chaise bistrot
# ----------------------------------------------------------------------------
def chaise_bistrot(dims, reglages):
    """Chaise de bistrot en bois courbé : assise ronde cannée, pieds arrière prolongés en arceau."""
    rg_ = reglages or {}
    f = FINESSE[_detail(rg_)]
    det = _detail(rg_)
    A, B, Z = dims["A"], dims["B"], dims["ZZYZX"]
    hs = float(rg_.get("hauteur_assise") or (Z - 0.42))
    Z = hs + 0.42                         # dossier : 42 cm au-dessus de l'assise
    cx = A / 2.0
    rs = min(A / 2.0 - 0.01, 0.205)       # rayon de l'assise
    cy = rs + 0.02
    sx = A / 0.42                         # le dessin suit la largeur demandée
    out = []
    c, p = f["cotes"], f["pas"]

    # assise : cannage tendu dans un cerceau de bois
    if det == "silhouette":
        out.append((disque(cx, cy, hs - 0.03, hs, rs, 12), CANNAGE, "solid"))
    else:
        out.append((disque(cx, cy, hs - 0.022, hs - 0.010, rs - 0.012, max(c * 3, 24)), CANNAGE, "solid"))
        out.append((anneau(cx, cy, hs - 0.015, rs - 0.012, rs - 0.012, 0.0145, c, p * 2), BOIS_FONCE, "solid"))
        # ceinture sous l'assise
        out.append((anneau(cx, cy, hs - 0.065, rs - 0.030, rs - 0.030, 0.011, c, p * 2), BOIS_FONCE, "solid"))

    # pieds arrière et arceau du dossier : une seule pièce cintrée
    yb = cy + rs * 0.72
    cote = [
        rg.Point3d(cx - 0.168 * sx, B - 0.025, 0.006),
        rg.Point3d(cx - 0.160 * sx, yb + 0.035, hs * 0.45),
        rg.Point3d(cx - 0.150 * sx, yb + 0.005, hs - 0.02),
        rg.Point3d(cx - 0.152 * sx, yb + 0.030, hs + 0.15),
        rg.Point3d(cx - 0.150 * sx, yb + 0.065, Z - 0.13),
        rg.Point3d(cx - 0.105 * sx, yb + 0.080, Z - 0.025),
    ]
    arceau = _sym(cote, cx)
    arceau.insert(len(cote), rg.Point3d(cx, yb + 0.083, Z - 0.0135))
    out.append((tube(arceau, 0.0135, c, p * 3), BOIS_FONCE, "solid"))

    # boucle intérieure du dossier
    if det != "silhouette":
        boucle = [rg.Point3d(cx - 0.085 * sx, yb + 0.012, hs - 0.008),
                  rg.Point3d(cx - 0.092 * sx, yb + 0.035, hs + 0.13),
                  rg.Point3d(cx - 0.060 * sx, yb + 0.050, hs + 0.235)]
        boucle = _sym(boucle, cx)
        boucle.insert(3, rg.Point3d(cx, yb + 0.053, hs + 0.255))
        out.append((tube(boucle, 0.0105, c, p * 2), BOIS_FONCE, "solid"))

    # pieds avant, légèrement évasés, plus fins en bas
    for s in (-1, 1):
        haut = rg.Point3d(cx + s * 0.128 * sx, cy - rs * 0.62, hs - 0.03)
        bas = rg.Point3d(cx + s * 0.160 * sx, cy - rs * 0.86, 0.004)
        out.append((tube([bas, haut], 0.0125, c, 1, 0.0155), BOIS_FONCE, "solid"))

    # cercle d'entretoise entre les quatre pieds
    if det != "silhouette":
        zc = 0.20
        k = zc / (hs - 0.03)
        fy = (cy - rs * 0.86) + ((cy - rs * 0.62) - (cy - rs * 0.86)) * k
        by = (B - 0.025) + ((yb + 0.035) - (B - 0.025)) * zc / (hs * 0.45)
        ccy = (fy + by) / 2.0
        out.append((anneau(cx, ccy, zc, 0.154 * sx, (by - fy) / 2.0 * 1.04, 0.010, c, p * 2), BOIS_FONCE, "solid"))
    return out


# ----------------------------------------------------------------------------
# Fauteuil club
# ----------------------------------------------------------------------------
def fauteuil_club(dims, reglages):
    """Fauteuil club : accoudoirs et dossier d'une seule pièce en fer à cheval, dessus roulé,
    dossier qui monte doucement entre les accoudoirs, coussin d'assise bombé, petits pieds."""
    rg_ = reglages or {}
    f = FINESSE[_detail(rg_)]
    det = _detail(rg_)
    n = f["arrondi"]
    A, B, Z = dims["A"], dims["B"], dims["ZZYZX"]
    aw = min(0.22, A * 0.25)              # épaisseur des accoudoirs et du dossier
    z0 = 0.05                             # dessous de la caisse, sur ses petits pieds
    ha = 0.60                             # dessus des accoudoirs
    hs = 0.43                             # dessus du coussin d'assise
    out = []

    cp = 6 if det == "silhouette" else f["cotes"]
    # pieds avant aux coins, pieds arrière rentrés sous les coins arrondis du dos
    for x, y in ((0.07, 0.07), (A - 0.07, 0.07), (0.17, B - 0.11), (A - 0.17, B - 0.11)):
        out.append((tube([rg.Point3d(x, y, 0.0), rg.Point3d(x, y, z0 + 0.01)], 0.020, cp, 1, 0.026), PIED_FONCE, "solid"))

    if det == "silhouette":
        out.append((boite(0, aw, 0.02, B - 0.02, z0, ha), CUIR, "solid"))
        out.append((boite(A - aw, A, 0.02, B - 0.02, z0, ha), CUIR, "solid"))
        out.append((boite(aw, A - aw, B - aw, B - 0.02, z0, Z), CUIR, "solid"))
        out.append((boite(aw, A - aw, 0.03, B - aw, z0, hs), CUIR, "solid"))
        return out

    # coque : un profil roulé balayé le long d'un U ; le dossier monte de ha à Z au milieu
    R = min(0.24, (A - aw) / 2.0 - 0.02)
    chemin = fer_a_cheval(aw / 2.0, A - aw / 2.0, 0.03, B - 0.02 - aw / 2.0, R,
                          max(3, n * 3), max(3, n * 3))
    prof = profil_arrondi(aw, z0, ha, aw * 0.48, 0.025, max(2, n + 1))
    xs = [p[0] for p in chemin]
    xm, demi = (min(xs) + max(xs)) / 2.0, (max(xs) - min(xs)) / 2.0

    def hauteur(i):
        x, y = chemin[i]
        if y < B - 0.02 - aw / 2.0 - R - 1e-6:
            return ha
        t = 1.0 - abs(x - xm) / demi       # 0 aux coins, 1 au milieu du dos
        t = t * t * (3 - 2 * t)
        return ha + (Z - ha) * t
    out.append((balayage(chemin, prof, hauteur, z0), CUIR, "solid"))
    # caisse et coussin d'assise, engagés dans la coque
    out.append((boite(aw - 0.03, A - aw + 0.03, 0.035, B - aw, z0, 0.30, 0.035, n), CUIR, "solid"))
    bombe = 0.014 if det == "complet" else 0.0
    out.append((boite(aw + 0.004, A - aw - 0.004, 0.012, B - aw - 0.01, 0.30, hs - bombe, 0.045, n, bombe), CUIR, "solid"))
    return out


# ----------------------------------------------------------------------------
# Canapé droit
# ----------------------------------------------------------------------------
PLACE = 0.62      # largeur d'une place
ACC = 0.18        # largeur d'un accoudoir


def largeur_canape(places):
    return int(places) * PLACE + 2 * ACC


def canape_droit(dims, reglages):
    """Canapé droit : accoudoirs pleins, un coussin d'assise et un coussin de dossier par place."""
    rg_ = reglages or {}
    f = FINESSE[_detail(rg_)]
    det = _detail(rg_)
    n = f["arrondi"]
    places = int(rg_.get("places") or max(2, min(4, int(round((dims["A"] - 2 * ACC) / PLACE)))))
    A, B, Z = largeur_canape(places), dims["B"], dims["ZZYZX"]
    hp = 0.14                             # hauteur des pieds
    ha = 0.62                             # dessus des accoudoirs
    hs = 0.45                             # dessus de l'assise
    yd = B - 0.20                         # avant du cadre de dossier
    out = []

    # pieds fuselés en chêne, une paire de plus au milieu dès trois places
    xs = [0.06, A - 0.06] + ([A / 2.0] if places >= 3 else [])
    cp = 6 if det == "silhouette" else f["cotes"]
    for x in xs:
        for y in (0.07, B - 0.07):
            out.append((tube([rg.Point3d(x, y, 0.0), rg.Point3d(x, y, hp + 0.01)], 0.014, cp, 1, 0.020), CHENE, "solid"))

    if det == "silhouette":
        out.append((boite(0, ACC, 0.02, B, hp, ha), TISSU, "solid"))
        out.append((boite(A - ACC, A, 0.02, B, hp, ha), TISSU, "solid"))
        out.append((boite(ACC, A - ACC, yd, B, hp, Z - 0.02), TISSU, "solid"))
        out.append((boite(ACC, A - ACC, 0.02, yd, hp, hs), TISSU, "solid"))
        return out

    # caisse, accoudoirs et cadre de dossier
    out.append((boite(ACC - 0.02, A - ACC + 0.02, 0.03, B, hp, 0.32, 0.03, n), TISSU, "solid"))
    out.append((boite(0, ACC, 0.02, B, hp, ha, 0.055, n), TISSU, "solid"))
    out.append((boite(A - ACC, A, 0.02, B, hp, ha, 0.055, n), TISSU, "solid"))
    out.append((boite(ACC - 0.02, A - ACC + 0.02, yd, B, hp, 0.66, 0.045, n), TISSU, "solid"))

    # coussins, un par place
    bombe = 0.012 if det == "complet" else 0.0
    for i in range(places):
        x0 = ACC + i * PLACE + 0.003
        x1 = ACC + (i + 1) * PLACE - 0.003
        out.append((boite(x0, x1, 0.012, yd + 0.01, 0.32, hs - bombe, 0.042, n, bombe), TISSU, "solid"))
        dos = boite(x0, x1, yd - 0.17, yd + 0.005, hs - 0.02, Z - 0.005, 0.06, n, 0.0)
        out.append((_tourner_x(dos, 9.0, yd, hs - 0.02), TISSU, "solid"))
    return out


# ----------------------------------------------------------------------------
# Catalogue des pièces
# ----------------------------------------------------------------------------
PIECES = {
    "chaise_bistrot": {"nom": "Chaise bistrot", "objet": chaise_bistrot, "famille": "Chaises",
                       "taille": (0.42, 0.50, 0.88), "reglages": {"hauteur_assise": 0.46}},
    "fauteuil_club": {"nom": "Fauteuil club", "objet": fauteuil_club, "famille": "Fauteuils",
                      "taille": (0.86, 0.90, 0.78), "reglages": {}},
    "canape_droit": {"nom": "Canapé droit", "objet": canape_droit, "famille": "Canapés",
                     "taille": (largeur_canape(3), 0.95, 0.84), "reglages": {"places": 3}},
}


def encombrement(dims, reglages):
    """Boîte réelle (le canapé prend la largeur de ses places)."""
    if reglages and reglages.get("places"):
        return (largeur_canape(reglages["places"]), dims["B"], dims["ZZYZX"])
    return (dims["A"], dims["B"], dims["ZZYZX"])


def _disposable(cle, detail="intermediaire", tailles=None, extra=None):
    p = PIECES[cle]
    reg = dict(p["reglages"])
    reg.update(extra or {})
    reg["detail"] = detail
    return {"nom": p["nom"], "objet": p["objet"], "tailles": tailles or [p["taille"]],
            "reglages": reg, "libelle": "%s (%s)" % (p["nom"], p["famille"].lower()),
            "famille": p["famille"], "encombrement": encombrement}


DISPOSABLES = [
    _disposable("chaise_bistrot"),
    _disposable("fauteuil_club"),
    _disposable("canape_droit", tailles=[(largeur_canape(3), 0.95, 0.84)]),
]


def construire(cle, values=None):
    """[(maillage, rgb, kind)] de la pièce à ses réglages (valeurs de la fiche ou par défaut)."""
    p = PIECES[cle]
    v = dict(p["reglages"])
    v.update(values or {})
    A, B, Z = p["taille"]
    A = float(v.get("A") or A)
    if cle == "canape_droit":
        A = largeur_canape(v.get("places") or 3)
    if cle == "chaise_bistrot":
        Z = float(v.get("hauteur_assise") or 0.46) + 0.42
    return p["objet"]({"A": A, "B": B, "ZZYZX": Z}, v)


def spec(cle):
    """Fiche pour le sélecteur : un ou deux réglages visibles et le niveau de détail."""
    if cle not in PIECES:
        return None
    from gdl_core import P
    p = PIECES[cle]
    if cle == "chaise_bistrot":
        gen = [P("hauteur_assise", "Hauteur d'assise", "length", 0.46, 0.40, 0.80)]
    elif cle == "fauteuil_club":
        gen = [P("A", "Largeur", "length", 0.86, 0.75, 1.10)]
    else:
        gen = [P("places", "Places", "choice", "3", options=[("2", "2 places"), ("3", "3 places"), ("4", "4 places")])]
    gen.append(P("detail", "Niveau de détail", "choice", "complet", options=list(DETAILS)))
    return {
        "id": PREFIX + cle, "name": p["nom"], "dialog_title": "Options : %s" % p["nom"].lower(),
        "general": gen, "tabs": [], "constrain": None, "version": VERSION,
        "build": lambda values: construire(cle, values),
        "meta": {"source": "Dessiné par Curiosity", "licence": "Curiosity"},
    }
