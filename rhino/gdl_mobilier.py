# -*- coding: utf-8 -*-
"""Mobilier dessiné par Curiosity « dans l'esprit de » : des archétypes, sans modèle ni marque.

Pièces témoins (docs/liste-mobilier.md, priorité 1) :
    chaise bistrot   bois courbé, assise ronde cannée, dossier en arceau   réglage : hauteur d'assise
    fauteuil club    coque basse en fer à cheval, accoudoirs en volute     réglage : largeur
    canapé droit     bas et profond, coussins mous, plinthe de bois       réglage : 2, 3 ou 4 places

Méthode :
- bois courbé : lignes analytiques à courbure continue (droites raccordées à des arcs
  « superellipses », qui partent avec une courbure nulle), échantillonnées finement et habillées
  d'un tube à section variable (repères à rotation minimale) ; les entretoises sont calculées
  pour toucher réellement les pieds, à leur rayon ;
- rembourrés : une cage grossière en quadrangles, lissée en surface de subdivision (SubD) puis
  maillée ; les coussins sont bombés, affaissés et roulés en déplaçant les sommets de la cage.

Géométrie en maillages fermés, en mètres, repère des objets d'Archicad : X largeur (0 à A),
Y profondeur (avant en y = 0), Z hauteur (sol en z = 0). Trois niveaux de détail :
    silhouette     la cage elle-même (quelques dizaines de faces par pièce de tissu)
    intermediaire  surface lissée, maillage moyen
    complet        surface lissée fine, tous les éléments de bois

Pour la disposition dans une emprise : DISPOSABLES (docs/disposition-interface.md).
Pour une fiche dans le sélecteur : spec(cle).

Compatible Rhino 7 (IronPython 2.7) et Rhino 9.
"""
from __future__ import division, print_function, absolute_import
import math
import Rhino.Geometry as rg

ID = "MOBILIER"
PREFIX = ID + ":"
VERSION = "mob4"
DETAILS = [("silhouette", "Silhouette"), ("intermediaire", "Intermédiaire"), ("complet", "Complet")]

BOIS_FONCE = (74, 46, 30)      # hêtre courbé teinté
CANNAGE = (206, 178, 124)
CUIR = (128, 66, 36)           # cuir patiné
PIED_FONCE = (46, 32, 24)
TISSU = (168, 160, 146)        # bouclette écrue
CHENE = (170, 128, 84)

# côtés des tubes, points par mètre le long des bois courbés, densité SubD (0 : la cage)
FINESSE = {
    "silhouette": {"cotes": 6, "densite_lin": 40, "subd": 0},
    "intermediaire": {"cotes": 10, "densite_lin": 120, "subd": 2},
    "complet": {"cotes": 16, "densite_lin": 260, "subd": 3},
}


def _detail(reglages):
    d = (reglages or {}).get("detail") or "intermediaire"
    return d if d in FINESSE else "intermediaire"


# ----------------------------------------------------------------------------
# Outils de maillage
# ----------------------------------------------------------------------------
def _fini(m, souder=True):
    """Soude, calcule les normales et oriente vers l'extérieur."""
    if souder:
        m.Vertices.CombineIdentical(True, True)
    m.Normals.ComputeNormals()
    m.Compact()
    try:
        if m.IsClosed and m.Volume() < 0:
            m.Flip(True, True, True)
    except Exception:
        pass
    return m


def _v(p, q):
    return rg.Vector3d(q.X - p.X, q.Y - p.Y, q.Z - p.Z)


def _unit(v):
    v = rg.Vector3d(v)
    v.Unitize()
    return v


def tube(points, rayons, cotes, ferme=False):
    """Tube le long d'une suite dense de points, rayon variable (liste ou nombre).

    Repères à rotation minimale (double réflexion) : pas de vrille ; sur une boucle fermée,
    le décalage résiduel est réparti tout du long. Bouts fermés si la ligne est ouverte.
    """
    n = len(points)
    if not isinstance(rayons, (list, tuple)):
        rayons = [rayons] * n
    tg = []
    for i in range(n):
        if ferme:
            a, b = points[i - 1], points[(i + 1) % n]
        else:
            a, b = points[max(0, i - 1)], points[min(n - 1, i + 1)]
        tg.append(_unit(_v(a, b)))
    t0 = tg[0]
    ref = rg.Vector3d.ZAxis if abs(t0.Z) < 0.9 else rg.Vector3d.XAxis
    nr = [_unit(rg.Vector3d.CrossProduct(t0, ref))]
    suite = list(range(1, n)) + ([0] if ferme else [])
    for i in suite:
        p0, p1 = points[i - 1], points[i]
        v1 = _v(p0, p1)
        c1 = v1 * v1
        r0, t_0 = nr[-1], tg[i - 1]
        if c1 < 1e-16:
            nr.append(r0)
            continue
        rl = r0 - v1 * (2.0 / c1 * (v1 * r0))
        tl = t_0 - v1 * (2.0 / c1 * (v1 * t_0))
        v2 = tg[i] - tl
        c2 = v2 * v2
        nr.append(_unit(rl - v2 * (2.0 / c2 * (v2 * rl)) if c2 > 1e-16 else rl))
    if ferme:
        fin = nr.pop()                      # repère transporté de retour au départ
        ang = math.atan2(rg.Vector3d.CrossProduct(nr[0], fin) * tg[0], nr[0] * fin)
        for i in range(n):
            phi = -ang * i / float(n)
            b = rg.Vector3d.CrossProduct(tg[i], nr[i])
            nr[i] = nr[i] * math.cos(phi) + b * math.sin(phi)
    m = rg.Mesh()
    for i in range(n):
        N = nr[i]
        Bv = rg.Vector3d.CrossProduct(tg[i], N)
        for j in range(cotes):
            a = 2 * math.pi * j / cotes
            m.Vertices.Add(points[i] + N * (rayons[i] * math.cos(a)) + Bv * (rayons[i] * math.sin(a)))
    seg = n if ferme else n - 1
    for i in range(seg):
        i2 = (i + 1) % n
        for j in range(cotes):
            j2 = (j + 1) % cotes
            m.Faces.AddFace(i * cotes + j, i * cotes + j2, i2 * cotes + j2, i2 * cotes + j)
    if not ferme:
        for i, debut in ((0, True), (n - 1, False)):
            c = m.Vertices.Add(points[i])
            for j in range(cotes):
                a, b = i * cotes + j, i * cotes + (j + 1) % cotes
                if debut:
                    m.Faces.AddFace(c, b, a)
                else:
                    m.Faces.AddFace(c, a, b)
    m = _fini(m, souder=False)
    # coordonnées de texture en mètres : fil le long du tube, en miroir autour (et le long d'une boucle)
    lg = [0.0]
    for i in range(1, n):
        lg.append(lg[-1] + points[i].DistanceTo(points[i - 1]))
    tout = lg[-1] + points[0].DistanceTo(points[-1])
    m.TextureCoordinates.Clear()
    for i in range(n):
        v = min(lg[i], tout - lg[i]) if ferme else lg[i]
        for j in range(cotes):
            m.TextureCoordinates.Add(2 * math.pi * rayons[i] * min(j, cotes - j) / cotes, v)
    if not ferme:
        m.TextureCoordinates.Add(0.0, 0.0)
        m.TextureCoordinates.Add(0.0, lg[-1])
    return m


def anneau(cx, cy, z, R, rayon, cotes, pas):
    """Tore horizontal."""
    pts = [rg.Point3d(cx + R * math.cos(2 * math.pi * i / pas), cy + R * math.sin(2 * math.pi * i / pas), z)
           for i in range(pas)]
    return tube(pts, rayon, cotes, ferme=True)


def boucle_par(points_cles, nb):
    """Courbe fermée lisse (périodique) passant par les points clés, échantillonnée en nb points."""
    crv = rg.Curve.CreateInterpolatedCurve(points_cles, 3, rg.CurveKnotStyle.ChordPeriodic)
    ts = crv.DivideByCount(nb, True)
    return [crv.PointAt(t) for t in ts]


def disque(cx, cy, z0, z1, rayon, cotes):
    return tube([rg.Point3d(cx, cy, z0), rg.Point3d(cx, cy, z1)], rayon, cotes)


def boite(x0, x1, y0, y1, z0, z1):
    return _fini(rg.Mesh.CreateFromBox(rg.BoundingBox(min(x0, x1), min(y0, y1), min(z0, z1),
                                                      max(x0, x1), max(y0, y1), max(z0, z1)), 1, 1, 1))


def cage(x0, x1, y0, y1, z0, z1, nx, ny, nz, deformer=None):
    """Cage en quadrangles d'une boîte, soudée ; deformer(u, v, w) -> (dx, dy, dz), u, v, w de 0 à 1."""
    m = rg.Mesh.CreateFromBox(rg.BoundingBox(x0, y0, z0, x1, y1, z1), nx, ny, nz)
    m.Vertices.CombineIdentical(True, True)
    if deformer is not None:
        for k in range(m.Vertices.Count):
            p = m.Vertices[k]
            u, v, w = (p.X - x0) / (x1 - x0), (p.Y - y0) / (y1 - y0), (p.Z - z0) / (z1 - z0)
            d = deformer(u, v, w)
            m.Vertices.SetVertex(k, p.X + d[0], p.Y + d[1], p.Z + d[2])
    return m


def lisser(m, densite):
    """Cage -> maillage lissé (SubD) ; densité 0 : la cage telle quelle."""
    if densite <= 0:
        return _fini(m.DuplicateMesh())
    sd = rg.SubD.CreateFromMesh(m)
    if sd is None:
        return _fini(m.DuplicateMesh())
    return _fini(rg.Mesh.CreateFromSubD(sd, densite), souder=False)


def _tourner_x(m, angle_deg, y, z):
    """Incline autour d'un axe parallèle à X passant par (y, z) ; angle > 0 : le haut part vers +Y."""
    m.Transform(rg.Transform.Rotation(math.radians(-angle_deg), rg.Vector3d.XAxis, rg.Point3d(0, y, z)))
    return m


def _bosse(t):
    """1 au milieu, 0 aux bords (t de 0 à 1)."""
    return max(0.0, 1.0 - (2.0 * t - 1.0) ** 2)


# ----------------------------------------------------------------------------
# Chaise bistrot
# ----------------------------------------------------------------------------
def _arche(demi, haut, n, nb):
    """Arc « superellipse » de demi-largeur demi et de hauteur haut, de gauche à droite.
    Sa courbure est nulle aux départs : il prolonge sans cassure des montants verticaux."""
    out = []
    for i in range(nb + 1):
        phi = math.pi * (1 - i / float(nb))
        c, s = math.cos(phi), math.sin(phi)
        u = demi * (1 if c >= 0 else -1) * abs(c) ** (2.0 / n)
        v = haut * abs(s) ** (2.0 / n)
        out.append((u, v))
    return out


def chaise_bistrot(dims, reglages):
    """Chaise de bistrot en bois courbé : assise ronde cannée, pieds arrière prolongés en arceau."""
    rg_ = reglages or {}
    det = _detail(rg_)
    f = FINESSE[det]
    c = f["cotes"]
    A = dims["A"]
    hs = float(rg_.get("hauteur_assise") or (dims["ZZYZX"] - 0.42))
    Z = hs + 0.42
    cx = A / 2.0
    rs = min(A / 2.0 - 0.008, 0.205)       # rayon de l'assise
    cy = rs + 0.02
    zc = hs - 0.015                        # axe du cerceau d'assise
    R_cer, r_cer = rs - 0.012, 0.0145
    out = []

    def nb(longueur):
        return max(6, int(longueur * f["densite_lin"]))

    # rayon du bois des pieds arrière : fin au sol, plein à l'assise, un peu plus fin en haut
    def r_arr(z):
        if z <= hs:
            return 0.0105 + 0.0040 * (max(z, 0.0) / hs) ** 0.7
        return 0.0145 - 0.0020 * min(1.0, (z - hs) / (Z - hs))

    # pied arrière à hauteur d'assise : tangent au cerceau (contact réel)
    xs = 0.150 * A / 0.42
    D = R_cer + r_cer + r_arr(zc) - 0.001
    yb = cy + math.sqrt(max(D * D - xs * xs, 0.01))

    def y_arr(z):                          # profil de côté : recul vers le sol et vers le haut
        if z <= zc:
            return yb + 0.060 * ((zc - z) / zc) ** 1.5
        return yb + 0.085 * ((z - zc) / (Z - zc)) ** 1.4

    def x_arr(z):                          # écart du pied (vers l'extérieur en bas)
        if z <= zc:
            return xs + 0.016 * ((zc - z) / zc) ** 1.5
        return xs

    za = hs + 0.17                          # départ de l'arc du dossier
    rt = r_arr(Z)
    arche = _arche(xs, Z - rt - za, 2.6, nb(0.6))

    # pièce cintrée : pied gauche, montant, arc, montant, pied droit
    gauche = []
    k = nb(hs + 0.2)
    for i in range(k + 1):
        z = 0.006 + (za - 0.006) * i / float(k)
        gauche.append((-x_arr(z), z))
    pts2d = gauche[:-1] + [(u, za + v) for u, v in arche] + [(-u, z) for u, z in reversed(gauche[:-1])]
    pts = [rg.Point3d(cx + u, y_arr(z), z) for u, z in pts2d]
    out.append((tube(pts, [r_arr(p.Z) for p in pts], c), BOIS_FONCE, "solid"))

    # assise : cannage tendu dans un cerceau
    if det == "silhouette":
        out.append((disque(cx, cy, hs - 0.03, hs, rs, 16), CANNAGE, "solid"))
    else:
        out.append((disque(cx, cy, hs - 0.022, hs - 0.010, R_cer, max(c * 3, 32)), CANNAGE, "solid"))
        out.append((anneau(cx, cy, zc, R_cer, r_cer, c, nb(2 * math.pi * R_cer)), BOIS_FONCE, "solid"))

    # boucle intérieure du dossier : pieds posés sur le cerceau, même profil que le dossier
    if det != "silhouette":
        xi = 0.085 * A / 0.42
        zi = hs + 0.09
        mont = [(-xi, hs - 0.008 + (zi - hs + 0.008) * i / 8.0) for i in range(8)]
        arc_i = _arche(xi, 0.165, 2.4, nb(0.4))
        p2 = mont + [(u, zi + v) for u, v in arc_i] + [(-u, z) for u, z in reversed(mont)]
        pts = [rg.Point3d(cx + u, y_arr(max(z, zc)) - 0.003, z) for u, z in p2]
        # les pieds de la boucle reposent sur le cerceau : on les ramène sur son axe
        for i in (0, len(pts) - 1):
            p = pts[i]
            dx, dy = p.X - cx, p.Y - cy
            l = math.hypot(dx, dy)
            pts[i] = rg.Point3d(cx + dx / l * R_cer, cy + dy / l * R_cer, zc + r_cer * 0.4)
        out.append((tube(pts, 0.0105, c), BOIS_FONCE, "solid"))

    # pieds avant : droits, évasés, fuselés vers le sol
    haut_av = [(cx + s * 0.122 * A / 0.42, cy - 0.140, hs - 0.024) for s in (-1, 1)]
    bas_av = [(cx + s * 0.152 * A / 0.42, cy - 0.188, 0.004) for s in (-1, 1)]

    def r_av(t):                           # t : 0 au sol, 1 en haut
        return 0.0115 + 0.0045 * t

    for (xh, yh, zh), (xb, yb_, zb) in zip(haut_av, bas_av):
        k = 6
        pts = [rg.Point3d(xb + (xh - xb) * i / float(k), yb_ + (yh - yb_) * i / float(k),
                          zb + (zh - zb) * i / float(k)) for i in range(k + 1)]
        out.append((tube(pts, [r_av(i / float(k)) for i in range(k + 1)], c), BOIS_FONCE, "solid"))

    def axes_pieds(z):
        """Axes des quatre pieds à la hauteur z, avec leur rayon : [(x, y, r)]."""
        t = (z - 0.004) / (hs - 0.024 - 0.004)
        av = [(xb + (xh - xb) * t, yb_ + (yh - yb_) * t, r_av(t))
              for (xh, yh, _zh), (xb, yb_, _zb) in zip(haut_av, bas_av)]
        ar = [(cx + s * x_arr(z), y_arr(z), r_arr(z)) for s in (-1, 1)]
        return av, ar

    def entretoise(z, r_ent):
        """Cercle tangent aux quatre pieds par l'intérieur, à leur rayon. Les quatre pieds forment
        un trapèze symétrique : ils sont sur un même cercle ; on cherche son centre en trois passes
        (contact pris dans la direction du centre)."""
        av, ar = axes_pieds(z)
        pieds = [av[0], ar[0]]                 # côté gauche ; le droit est symétrique
        y0 = (av[0][1] + ar[0][1]) / 2.0
        R = 0.2
        for _ in range(4):
            cont = []
            for x, y, r in pieds:
                dx, dy = cx - x, y0 - y
                l = math.hypot(dx, dy)
                e = r + r_ent - 0.0015          # les deux bois se pénètrent de 1,5 mm
                cont.append((x + dx / l * e, y + dy / l * e))
            (xa, ya_), (xb, yb2) = cont
            a2, b2 = (cx - xa) ** 2, (cx - xb) ** 2
            y0 = (b2 - a2 + yb2 * yb2 - ya_ * ya_) / (2.0 * (yb2 - ya_))
            R = math.sqrt(a2 + (ya_ - y0) ** 2)
        return anneau(cx, y0, z, R, r_ent, c, nb(2 * math.pi * R))

    if det != "silhouette":
        out.append((entretoise(hs - 0.068, 0.011), BOIS_FONCE, "solid"))     # ceinture sous l'assise
        out.append((entretoise(0.215, 0.010), BOIS_FONCE, "solid"))          # cercle des pieds
    return out


# ----------------------------------------------------------------------------
# Fauteuil club
# ----------------------------------------------------------------------------
def _coque(chemin, profils, densite):
    """Cage balayée : un profil (8 points (u, z), u vers l'extérieur) par station du chemin plan ;
    bouts fermés par 4 quadrangles autour d'un centre avancé (bouts arrondis après lissage)."""
    m = rg.Mesh()
    ns, npf = len(chemin), len(profils[0])
    for i, ((x, y), prof) in enumerate(zip(chemin, profils)):
        a, b = chemin[max(0, i - 1)], chemin[min(ns - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        l = math.hypot(tx, ty)
        ox, oy = -ty / l, tx / l               # extérieur : à gauche du sens de marche (U parcouru dans le sens horaire vu de dessus)
        for u, z in prof:
            m.Vertices.Add(x + u * ox, y + u * oy, z)
    for i in range(ns - 1):
        for j in range(npf):
            j2 = (j + 1) % npf
            m.Faces.AddFace(i * npf + j, i * npf + j2, (i + 1) * npf + j2, (i + 1) * npf + j)
    for i, sens in ((0, -1), (ns - 1, 1)):
        a, b = chemin[max(0, i - 1)], chemin[min(ns - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        l = math.hypot(tx, ty)
        pts = [m.Vertices[i * npf + j] for j in range(npf)]
        gx = sum(p.X for p in pts) / npf + sens * tx / l * 0.035
        gy = sum(p.Y for p in pts) / npf + sens * ty / l * 0.035
        gz = sum(p.Z for p in pts) / npf
        cc = m.Vertices.Add(gx, gy, gz)
        for j in range(0, npf, 2):
            q = [i * npf + j, i * npf + (j + 1) % npf, i * npf + (j + 2) % npf]
            if sens < 0:
                m.Faces.AddFace(cc, q[2], q[1], q[0])
            else:
                m.Faces.AddFace(cc, q[0], q[1], q[2])
    m.Vertices.CombineIdentical(True, True)
    return lisser(m, densite)


def fauteuil_club(dims, reglages):
    """Fauteuil club : coque basse en fer à cheval, accoudoirs qui s'enroulent en volute vers
    l'extérieur, dossier légèrement renversé qui monte entre les accoudoirs, coussin d'assise
    gonflé au nez roulé, caisse galbée, petits pieds tournés."""
    rg_ = reglages or {}
    det = _detail(rg_)
    f = FINESSE[det]
    A, B, Z = dims["A"], dims["B"], dims["ZZYZX"]
    aw = 0.20                              # épaisseur de la coque
    z0 = 0.07                              # dessous de la caisse
    ha = 0.58                              # dessus des accoudoirs
    hs = 0.42                              # dessus du coussin
    out = []

    # pieds tournés, légèrement fuselés ; ceux de l'arrière rentrés sous l'arrondi du dos
    cp = 6 if det == "silhouette" else f["cotes"]
    for x, y in ((0.10, 0.13), (A - 0.10, 0.13), (0.19, B - 0.12), (A - 0.19, B - 0.12)):
        # ils montent de 9 cm dans la caisse, dont le dessous est arrondi
        pts = [rg.Point3d(x, y, z0 * i / 3.0) for i in range(4)] + [rg.Point3d(x, y, z0 + 0.09)]
        out.append((tube(pts, [0.017, 0.019, 0.022, 0.024, 0.024], cp), PIED_FONCE, "solid"))

    # chemin en U : montée le long de l'accoudoir gauche, dos en arc large, descente à droite
    R = min(0.30, (A - aw) / 2.0 - 0.02)
    xg, xd, ya, yd = aw / 2.0, A - aw / 2.0, 0.06, B - aw / 2.0 - 0.01
    chemin, role = [], []
    for i in range(3):
        chemin.append((xg, ya + (yd - R - ya) * i / 3.0))
        role.append(("bras", i))
    for i in range(5):
        a = math.radians(180 - 90 * i / 4.0)
        chemin.append((xg + R + R * math.cos(a), yd - R + R * math.sin(a)))
        role.append(("coin", i / 4.0))
    if xd - xg - 2 * R > 0.06:
        chemin.append(((xg + xd) / 2.0, yd))
        role.append(("dos", 1.0))
    for i in range(5):
        a = math.radians(90 - 90 * i / 4.0)
        chemin.append((xd - R + R * math.cos(a), yd - R + R * math.sin(a)))
        role.append(("coin", 1 - i / 4.0))
    for i in range(1, 4):
        chemin.append((xd, yd - R - (yd - R - ya) * i / 3.0))
        role.append(("bras", 3 - i))

    h = aw / 2.0
    profils = []
    for r, t in role:
        if r == "bras":
            haut, recul, volute = ha, 0.0, (0.055 if t == 0 else 0.035 if t == 1 else 0.02)
        else:
            s = t if r == "coin" else 1.0
            s = s * s * (3 - 2 * s)
            haut, recul, volute = ha + (Z - ha) * s, 0.07 * s, 0.02 * (1 - s)
        # 8 points, u vers l'extérieur : le dessus roule vers l'extérieur (volute), la face
        # intérieure se renverse vers l'arrière au dos (recul)
        profils.append([
            (-h + 0.01, z0),
            (h - 0.01, z0),
            (h + 0.005, z0 + (haut - z0) * 0.50),
            (h + volute, haut - 0.045),
            (h * 0.45 + volute * 0.6, haut + 0.015),
            (-h * 0.55 + recul, haut + 0.010),
            (-h - 0.005 + recul, haut - 0.07),
            (-h + recul * 0.3, z0 + (haut - z0) * 0.45),
        ])
    out.append((_coque(chemin, profils, f["subd"]), CUIR, "solid"))

    # caisse galbée sous le coussin (le nez se bombe)
    def galbe(u, v, w):
        return (0.0, -0.012 * _bosse(u) * (1 - v) * _bosse(w), 0.0)
    out.append((lisser(cage(aw - 0.05, A - aw + 0.05, 0.085, B - 0.18, z0 + 0.01, 0.285, 3, 2, 2, galbe), f["subd"]), CUIR, "solid"))

    # coussin d'assise : gonflé au centre, nez roulé vers l'avant, coins qui retombent
    def coussin(u, v, w):
        dz = (0.028 * _bosse(u) * _bosse(v) - 0.010 * (1 - _bosse(u)) * (1 - _bosse(v))) * w
        dy = -0.018 * (1 - v) * _bosse(w) if v < 0.2 else 0.0
        return (0.0, dy, dz)
    out.append((lisser(cage(aw - 0.005, A - aw + 0.005, 0.02, B - aw - 0.02, 0.28, hs - 0.012, 3, 3, 1, coussin), f["subd"]), CUIR, "solid"))
    return out


# ----------------------------------------------------------------------------
# Canapé droit
# ----------------------------------------------------------------------------
PLACE = 0.72      # largeur d'une place
ACC = 0.26        # largeur d'un accoudoir


def largeur_canape(places):
    return int(places) * PLACE + 2 * ACC


def canape_droit(dims, reglages):
    """Canapé bas et profond : plinthe de chêne mince sur pieds fuselés, accoudoirs ronds qui
    s'évasent, gros coussins mous (assise bombée et légèrement affaissée, dossier renversé)."""
    rg_ = reglages or {}
    det = _detail(rg_)
    f = FINESSE[det]
    places = int(rg_.get("places") or max(2, min(4, int(round((dims["A"] - 2 * ACC) / PLACE)))))
    A, B, Z = largeur_canape(places), dims["B"], dims["ZZYZX"]
    hp = 0.11                             # dessous de la plinthe
    ep = 0.035                            # épaisseur de la plinthe
    zb = hp + ep                          # dessus de la plinthe
    ha = 0.56                             # dessus des accoudoirs
    hs = 0.41                             # dessus de l'assise
    yd = B - 0.24                         # avant du dossier fixe
    out = []

    # pieds fuselés, évasés vers l'extérieur ; une paire de plus au milieu dès trois places
    cp = 6 if det == "silhouette" else f["cotes"]
    xs = [0.08, A - 0.08] + ([A / 2.0] if places >= 3 else [])
    for x in xs:
        for y in (0.08, B - 0.08):
            ex = 0.0 if abs(x - A / 2.0) < 0.01 else (-0.018 if x < A / 2.0 else 0.018)
            ey = -0.012 if y < B / 2.0 else 0.012
            pts = [rg.Point3d(x + ex * (1 - i / 5.0), y + ey * (1 - i / 5.0), hp * i / 5.0) for i in range(6)]
            out.append((tube(pts, [0.011, 0.013, 0.015, 0.017, 0.019, 0.020], cp), CHENE, "solid"))
    # plinthe de chêne : un cadre mince qui porte le tout
    out.append((boite(0.0, A, 0.0, B, hp, zb), CHENE, "solid"))

    d = f["subd"]
    # socle rembourré
    out.append((lisser(cage(0.01, A - 0.01, 0.01, B - 0.01, zb, 0.27, 4, 2, 1), d), TISSU, "solid"))

    # accoudoirs : ronds, qui s'évasent vers l'extérieur en haut et s'arrondissent devant
    def bras(sens):
        def dfm(u, v, w):
            ext = u if sens > 0 else 1 - u          # 1 côté extérieur
            dx = sens * 0.03 * ext * w * w           # évasement
            dz = 0.02 * _bosse(u) if w > 0.99 else 0.0
            dy = -0.02 * _bosse(w) if v < 0.01 else 0.0
            return (dx, dy, dz)
        return dfm
    out.append((lisser(cage(0.0, ACC, 0.02, B - 0.01, zb, ha, 2, 3, 2, bras(-1)), d), TISSU, "solid"))
    out.append((lisser(cage(A - ACC, A, 0.02, B - 0.01, zb, ha, 2, 3, 2, bras(1)), d), TISSU, "solid"))
    # dossier fixe bas
    out.append((lisser(cage(ACC - 0.04, A - ACC + 0.04, yd, B - 0.005, zb, 0.54, 4, 1, 2), d), TISSU, "solid"))

    # coussin d'assise : bombé, nez roulé, affaissé là où l'on s'assied
    def assise(u, v, w):
        dz = (0.030 * _bosse(u) * _bosse(v) - 0.012 * _bosse(u) * max(0.0, 0.6 - abs(v - 0.45)) * 1.5) * w
        dz -= 0.008 * (1 - _bosse(u)) * w
        dy = -0.022 * _bosse(w) if v < 0.01 else 0.0
        return (0.0, dy, dz)

    # coussin de dossier : gros oreiller renversé, face gonflée, haut qui retombe vers l'avant
    def dossier(u, v, w):
        dy = -0.04 * _bosse(u) * _bosse(w) * (1 - v)
        dy += -0.03 * (1 - v) if w > 0.99 else 0.0
        dz = -0.018 * (1 - _bosse(u)) if w > 0.99 else 0.0
        return (0.0, dy, dz)

    for i in range(places):
        x0, x1 = ACC + i * PLACE + 0.004, ACC + (i + 1) * PLACE - 0.004
        e = 0.032 if d > 0 else 0.0      # la surface lissée rentre dans la cage : on l'élargit (coussins pressés)
        out.append((lisser(cage(x0 - e, x1 + e, 0.015, yd + 0.03, 0.245, hs, 3, 3, 1, assise), d), TISSU, "solid"))
        dos = cage(x0 - e * 0.5, x1 + e * 0.5, yd - 0.23, yd + 0.02, hs - 0.04, Z, 3, 1, 3, dossier)
        _tourner_x(dos, 13.0, yd, hs - 0.03)
        out.append((lisser(dos, d), TISSU, "solid"))
    return out


# ----------------------------------------------------------------------------
# Catalogue des pièces
# ----------------------------------------------------------------------------
PIECES = {
    "chaise_bistrot": {"nom": "Chaise bistrot", "objet": chaise_bistrot, "famille": "Chaises",
                       "taille": (0.42, 0.50, 0.88), "reglages": {"hauteur_assise": 0.46}},
    "fauteuil_club": {"nom": "Fauteuil club", "objet": fauteuil_club, "famille": "Fauteuils",
                      "taille": (0.90, 0.88, 0.76), "reglages": {}},
    "canape_droit": {"nom": "Canapé droit", "objet": canape_droit, "famille": "Canapés",
                     "taille": (largeur_canape(3), 1.02, 0.80), "reglages": {"places": 3}},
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
    _disposable("canape_droit"),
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


def apercu(construire, values):
    """Pièce allégée pour l'aperçu filaire de la fenêtre d'options (le complet y serait trop lent)."""
    v = dict(values)
    if v.get("detail", "complet") == "complet":
        v["detail"] = "intermediaire"
    return construire(v)


def _habiller(doc, attributs, rgb):
    import gdl_mobilier_pieces
    return gdl_mobilier_pieces.habiller(doc, attributs, rgb)


def spec(cle):
    """Fiche pour le sélecteur : un réglage visible et le niveau de détail."""
    if cle not in PIECES:
        return None
    from gdl_core import P
    p = PIECES[cle]
    if cle == "chaise_bistrot":
        gen = [P("hauteur_assise", "Hauteur d'assise", "length", 0.46, 0.40, 0.80)]
    elif cle == "fauteuil_club":
        gen = [P("A", "Largeur", "length", 0.90, 0.80, 1.10)]
    else:
        gen = [P("places", "Places", "choice", "3", options=[("2", "2 places"), ("3", "3 places"), ("4", "4 places")])]
    gen.append(P("detail", "Niveau de détail", "choice", "complet", options=list(DETAILS)))
    return {
        "id": PREFIX + cle, "name": p["nom"], "dialog_title": "Options : %s" % p["nom"].lower(),
        "general": gen, "tabs": [], "constrain": None, "version": VERSION,
        "build": lambda values: construire(cle, values), "habiller": _habiller,
        "apercu": lambda values: apercu(lambda v: construire(cle, v), values),
        "meta": {"source": "Dessiné par Curiosity", "licence": "Curiosity"},
    }
