# -*- coding: utf-8 -*-
"""Banquette le long d'une courbe : calcul en Python pur (sans Rhino), en mètres.

La courbe est le fond de la banquette (côté mur). Elle arrive découpée en polyligne (Trace) avec
la liste de ses vrais angles (« coins »). La banquette est un objet continu : à chaque abscisse on
calcule la section (socle, caisse, coussin d'assise, dossier, passepoils) avec les réglages évalués
À CETTE ABSCISSE, puis on relie les sections entre elles (balayage). C'est là que les modulateurs
agissent : valeurs(t, i, p) rend les réglages à l'abscisse t (0 au début, 1 à la fin).

    plan(v, valeurs, fin=True) -> {"refus": "", "notes": [...], "pieces": [(nom, couleur, sommets, faces)],
                                   "pieds": [(x, y, hauteur)], "infos": {...}}

Les sommets d'un sommet de polyligne sont posés sur la bissectrice (vecteur d'onglet m : le point à
la distance x du fond est p + x·m), ce qui donne des angles en coupe d'onglet exacts et un décalage
exact le long d'une courbe. Entre deux sommets, p et m sont interpolés : la surface reste le prisme
exact du segment.
"""
from __future__ import division, print_function, absolute_import
import math
from bisect import bisect_right

# Réglages modulables le long de la courbe : (nom, libellé, minimum, maximum, pas ; pas 0 = continu)
MODULABLES = [
    ("hauteur_dossier", "Hauteur du dossier (m)", 0.55, 1.80, 0.0),
    ("profondeur_assise", "Profondeur d'assise (m)", 0.30, 0.90, 0.0),
    ("epaisseur_dossier", "Épaisseur du dossier (m)", 0.04, 0.40, 0.0),
    ("inclinaison", "Inclinaison du dossier (°)", 0.0, 25.0, 0.0),
    ("largeur_motif", "Rythme : largeur des cannelures ou du capitonnage (m)", 0.05, 1.50, 0.0),
    ("relief", "Relief des cannelures ou du capitonnage (m)", 0.0, 0.08, 0.0),
]
BORNES = dict((n, (lo, hi, pas)) for n, _l, lo, hi, pas in MODULABLES)

TOUR_MIN = math.radians(0.1)      # en dessous, un sommet de la polyligne ne compte pas comme un changement de direction
SEUIL_ANGLE = math.radians(60.0)  # coussins réguliers : à partir de là, un coussin d'angle ; en dessous, joint d'onglet
COUTURE = 0.022                   # demi-largeur d'une couture entre deux coussins (m)
SEUIL_COIN = math.radians(10.0)   # au-delà : vrai angle (sinon sommet d'une courbe découpée)
SIFFLET_MIN = 0.04                # part de dossier qui reste au bout d'un sifflet


# ----------------------------------------------------------------------------
# Vecteurs 2D
# ----------------------------------------------------------------------------
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def _mul(a, k):
    return (a[0] * k, a[1] * k)


def _len(a):
    return math.hypot(a[0], a[1])


def _lerp(a, b, f):
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)


def _borne(x, lo, hi):
    return max(lo, min(hi, x))


# ----------------------------------------------------------------------------
# Tracé
# ----------------------------------------------------------------------------
class Trace(object):
    """Polyligne du fond de banquette. cote = 1 : assise à gauche du sens de la courbe ; -1 : à droite."""

    def __init__(self, pts, coins=(), ferme=False, cote=1):
        self.pts = []
        for p in pts:
            q = (float(p[0]), float(p[1]))
            if not self.pts or _len(_sub(q, self.pts[-1])) > 1e-6:
                self.pts.append(q)
        self.ferme = bool(ferme) and len(self.pts) > 2
        if self.ferme and _len(_sub(self.pts[0], self.pts[-1])) < 1e-6:
            self.pts.pop()
        self.cote = 1 if cote >= 0 else -1
        self.coins = set(int(i) for i in coins if 0 <= int(i) < len(self.pts))
        n = len(self.pts)
        self.nseg = n if self.ferme else n - 1
        self.seg_d, self.seg_l, self.s = [], [], [0.0]
        for i in range(self.nseg):
            w = _sub(self.pts[(i + 1) % n], self.pts[i])
            l = _len(w)
            self.seg_l.append(l)
            self.seg_d.append((w[0] / l, w[1] / l))
            self.s.append(self.s[-1] + l)
        self.L = self.s[-1]
        self.m, self.tour, self.tq = [], [], []
        for i in range(n):
            a, b = self.segments_de(i)
            if a is None or b is None:
                d = self.seg_d[b if a is None else a]
                self.m.append(self.normale(d))
                self.tour.append(0.0)
                self.tq.append(0.0)
                continue
            d1, d2 = self.seg_d[a], self.seg_d[b]
            n1, n2 = self.normale(d1), self.normale(d2)
            c = max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1]))
            k = max(0.02, 1.0 + c)
            self.m.append(((n1[0] + n2[0]) / k, (n1[1] + n2[1]) / k))
            ang = math.atan2(d1[0] * d2[1] - d1[1] * d2[0], c) * self.cote
            self.tour.append(ang)                       # > 0 : on tourne vers l'assise (angle rentrant)
            self.tq.append(math.tan(min(abs(ang), math.radians(170.0)) / 2.0))

    def normale(self, d):
        return (-d[1] * self.cote, d[0] * self.cote)

    def segments_de(self, i):
        """(segment qui arrive au sommet i, segment qui en part) ; None au bout d'un tracé ouvert."""
        if self.ferme:
            return (i - 1) % self.nseg, i % self.nseg
        return (i - 1 if i > 0 else None), (i if i < len(self.pts) - 1 else None)

    def en(self, s):
        """(point, vecteur d'onglet, direction) à l'abscisse s."""
        if self.ferme:
            s = s % self.L
        s = _borne(s, 0.0, self.L)
        i = min(max(bisect_right(self.s, s) - 1, 0), self.nseg - 1)
        f = (s - self.s[i]) / self.seg_l[i]
        j = (i + 1) % len(self.pts)
        return _lerp(self.pts[i], self.pts[j], f), _lerp(self.m[i], self.m[j], f), self.seg_d[i]

    def extrait(self, sa, sb):
        """Points de la polyligne entre les abscisses sa et sb (sb peut dépasser L sur un tracé fermé)."""
        out = [self.en(sa)[0]]
        tours = (0, 1) if self.ferme else (0,)
        for k in tours:
            for i in range(len(self.pts)):
                si = self.s[i] + k * self.L
                if sa + 1e-6 < si < sb - 1e-6:
                    out.append(self.pts[i])
        out.append(self.en(sb)[0])
        return out

    def refus(self, D_de_s):
        """Message si la profondeur D ne tient pas du côté de l'assise (rayon trop serré, segment trop
        court entre deux angles, demi-tour), sinon ""."""
        n = len(self.pts)
        for i in range(n):
            if abs(self.tour[i]) > math.radians(150.0):
                return ("angle trop fermé (%d°) à %.2f m du début : une banquette ne peut pas faire demi-tour "
                        "sur un point ; arrondir la courbe" % (round(180 - math.degrees(abs(self.tour[i]))), self.s[i]))
        for i in range(self.nseg):
            a, b = i, (i + 1) % n
            pris = 0.0
            for k in (a, b):
                if self.tour[k] > 0:
                    pris += D_de_s(self.s[k]) * self.tq[k]
            if pris <= 0.97 * self.seg_l[i]:
                continue
            D = max(D_de_s(self.s[a]), D_de_s(self.s[b]))
            if (a in self.coins or self.tour[a] <= 0) and (b in self.coins or self.tour[b] <= 0):
                return ("segment de %.2f m trop court entre deux angles, à %.2f m du début, pour une profondeur "
                        "totale de %.2f m du côté de l'assise ; inverser le côté, réduire la profondeur ou allonger "
                        "ce segment" % (self.seg_l[i], self.s[a], D))
            k = a if self.tour[a] >= self.tour[b] else b
            rayon = self.seg_l[i] / (2.0 * max(1e-9, self.tq[k]))
            return ("rayon de courbure d'environ %.2f m à %.2f m du début, plus serré que la profondeur totale "
                    "de %.2f m du côté de l'assise ; inverser le côté, réduire la profondeur ou adoucir la courbe"
                    % (rayon, self.s[k], D))
        return ""


# ----------------------------------------------------------------------------
# Une courbe relue après retouche : l'assise reste du même côté
# ----------------------------------------------------------------------------
def _reguliers(trace, origine=(0.0, 0.0), n=96):
    """n + 1 points à pas égaux le long d'un tracé {"pts", "ferme"}."""
    t = Trace(trace["pts"], (), trace.get("ferme"), 1)
    out = []
    for k in range(n + 1):
        p = t.en(t.L * k / float(n))[0] if not (t.ferme and k == n) else t.pts[0]
        out.append((p[0] + origine[0], p[1] + origine[1]))
    return out, t.L


def retournee(avant, o_avant, apres, o_apres, tol=0.002):
    """True si la courbe est la même, à la même place, parcourue dans l'autre sens (commande Flip)."""
    if avant.get("ferme") or apres.get("ferme"):
        return False
    a, la = _reguliers(avant, o_avant)
    b, lb = _reguliers(apres, o_apres)
    if abs(la - lb) > tol * 2:
        return False
    return max(_len(_sub(p, q)) for p, q in zip(a, reversed(b))) < tol and _len(_sub(a[0], b[0])) > tol


def miroir(avant, apres):
    """True si le tracé d'après est l'image de celui d'avant dans un miroir (à un déplacement, une rotation et une
    échelle près), False sinon, None si la forme ne permet pas de le dire (ligne droite)."""
    a, la = _reguliers(avant)
    b, lb = _reguliers(apres)
    a = [complex(p[0], p[1]) for p in a]
    b = [complex(p[0], p[1]) for p in b]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    a, b = [x - ma for x in a], [x - mb for x in b]
    na = sum(abs(x) ** 2 for x in a)

    def reste(src):         # écart moyen au mieux, rapporté à la longueur
        c = sum(x.conjugate() * y for x, y in zip(src, b)) / max(na, 1e-12)
        return math.sqrt(sum(abs(y - c * x) ** 2 for x, y in zip(src, b)) / len(b)) / max(lb, 1e-9)
    direct, reflet = reste(a), reste([x.conjugate() for x in a])
    if direct < 1e-4:
        return None if reflet < 1e-4 else False
    return reflet < 1e-4


def reste_en_place(avant, o_avant, apres, o_apres, tol=0.001):
    """True si un sommet au moins n'a pas bougé : la courbe a été déformée, pas passée au miroir."""
    return any(abs(p[0] + o_avant[0] - q[0] - o_apres[0]) < tol and abs(p[1] + o_avant[1] - q[1] - o_apres[1]) < tol
               for p, q in zip(avant["pts"], apres["pts"]))


def cote_garde(inverser, avant, apres, reflet):
    """« Inverser le côté » après une retouche. L'assise reste du même côté de la courbe ; un miroir la retourne avec
    elle ; une courbe qu'on ferme ou qu'on rouvre garde l'assise où elle était (sur une courbe fermée, le tracé est
    relu dans le sens qui met l'assise dedans : apres["retourne"])."""
    inv = bool(inverser)
    fa, fb = bool(avant.get("ferme")), bool(apres.get("ferme"))
    if fa != fb:
        if (apres if fb else avant).get("retourne"):
            inv = not inv
    elif not fa and reflet:
        inv = not inv
    return 1 if inv else 0


def arrondir(tr, rayon, D_de_s):
    """Angles remplacés par des arcs. rayon : celui de la ligne la plus serrée (nez d'assise pour un
    angle rentrant, fond pour un angle sortant). Rend (nouveau tracé, notes)."""
    n = len(tr.pts)
    notes, out, coins = [], [], []
    coins_ronds = set()
    for i in sorted(tr.coins):
        a, b = tr.segments_de(i)
        if a is not None and b is not None:
            coins_ronds.add(i)
    for i in range(n):
        if i not in coins_ronds:
            if i in tr.coins:
                coins.append(len(out))
            out.append(tr.pts[i])
            continue
        a, b = tr.segments_de(i)
        th = abs(tr.tour[i])
        rentrant = tr.tour[i] > 0
        D = D_de_s(tr.s[i])
        R = max(0.02, rayon) + (D if rentrant else 0.0)
        tl = R * tr.tq[i]
        dispo = []
        for seg, autre in ((a, (i - 1) % n), (b, (i + 1) % n)):
            dispo.append(tr.seg_l[seg] * (0.5 if autre in coins_ronds else 1.0) - 0.01)
        if tl > min(dispo):
            tl = max(0.0, min(dispo))
            R2 = tl / max(1e-9, tr.tq[i])
            if (rentrant and R2 < D * 1.03 + 0.01) or R2 < 0.02:
                notes.append("angle à %.2f m du début : pas la place d'un arrondi, coupe d'onglet à la place"
                             % tr.s[i])
                coins.append(len(out))
                out.append(tr.pts[i])
                continue
            notes.append("angle à %.2f m du début : rayon réduit à %.2f m pour tenir entre ses voisins"
                         % (tr.s[i], R2 - (D if rentrant else 0.0)))
            R = R2
        d1, d2 = tr.seg_d[a], tr.seg_d[b]
        sens = 1.0 if (d1[0] * d2[1] - d1[1] * d2[0]) > 0 else -1.0
        t1 = _sub(tr.pts[i], _mul(d1, tl))
        c = _add(t1, _mul((-d1[1] * sens, d1[0] * sens), R))
        nb = max(2, int(math.ceil(math.degrees(th) / 6.0)))
        a0 = math.atan2(t1[1] - c[1], t1[0] - c[0])
        for k in range(nb + 1):
            ang = a0 + sens * th * k / nb
            out.append((c[0] + R * math.cos(ang), c[1] + R * math.sin(ang)))
    return Trace(out, coins, tr.ferme, tr.cote), notes


def biseauter(tr, largeur, D_de_s):
    """Angles remplacés par un pan coupé. largeur : celle du pan sur la ligne la plus courte (nez d'assise
    pour un angle rentrant, fond pour un angle sortant). Rend (nouveau tracé, notes)."""
    n = len(tr.pts)
    notes, out, coins = [], [], []
    vrais = set(i for i in tr.coins if None not in tr.segments_de(i))
    for i in range(n):
        if i not in vrais:
            if i in tr.coins:
                coins.append(len(out))
            out.append(tr.pts[i])
            continue
        a, b = tr.segments_de(i)
        th = abs(tr.tour[i])
        mange = 2.0 * D_de_s(tr.s[i]) * math.tan(th / 4.0) if tr.tour[i] > 0 else 0.0
        cs = max(0.05, math.cos(th / 2.0))
        tl = (max(0.02, largeur) + mange) / (2.0 * cs)
        dispo = []
        for seg, autre in ((a, (i - 1) % n), (b, (i + 1) % n)):
            dispo.append(tr.seg_l[seg] * (0.5 if autre in vrais else 1.0) - 0.01)
        if tl > min(dispo):
            tl = max(0.0, min(dispo))
            reste = 2.0 * tl * cs - mange
            if reste < 0.02:
                notes.append("angle à %.2f m du début : pas la place d'un pan coupé, coupe d'onglet à la place"
                             % tr.s[i])
                coins.append(len(out))
                out.append(tr.pts[i])
                continue
            notes.append("angle à %.2f m du début : pan coupé réduit à %.2f m pour tenir entre ses voisins"
                         % (tr.s[i], reste))
        coins.append(len(out))
        out.append(_sub(tr.pts[i], _mul(tr.seg_d[a], tl)))
        coins.append(len(out))
        out.append(_add(tr.pts[i], _mul(tr.seg_d[b], tl)))
    return Trace(out, coins, tr.ferme, tr.cote), notes


# ----------------------------------------------------------------------------
# Section
# ----------------------------------------------------------------------------
def _couture(phi, pente):
    """1 sur la couture (phi entier), 0 à COUTURE mètres de part et d'autre. pente : dphi/ds."""
    d = abs(phi - round(phi)) / max(1e-9, pente)
    return max(0.0, 1.0 - d / COUTURE)


def cotes(par, k_sif=1.0):
    """Cotes de la section pour ces réglages. k_sif : part du dossier gardée (sifflet)."""
    hs = max(0.0, par["hauteur_socle"])
    ha = max(par["hauteur_assise"], hs + 0.08)
    ec = _borne(par["epaisseur_coussin"], 0.03, ha - hs - 0.03)
    hd = max(par["hauteur_dossier"], ha + 0.12)
    ed = max(0.03, par["epaisseur_dossier"])
    tg = math.tan(math.radians(_borne(par["inclinaison"], 0.0, 35.0)))
    xb = ed + (hd - ha) * tg                  # face avant du dossier, au niveau de l'assise
    hde = ha + (hd - ha) * _borne(k_sif, SIFFLET_MIN, 1.0)
    xt = xb - (hde - ha) * tg                 # face avant du dossier, en tête
    return {"hs": hs, "ha": ha, "ec": ec, "zb": ha - ec, "hd": hd, "hde": hde, "ed": ed, "tg": tg,
            "xb": xb, "xbb": xb + ec * tg, "xt": xt, "D": xb + max(0.2, par["profondeur_assise"]),
            "rn": min(0.035, ec * 0.45), "rt": max(0.004, min(0.03, xt * 0.45, (hde - ha) * 0.45)),
            "rs": par.get("retrait_socle", 0.0), "relief": max(0.0, par["relief"])}


def profondeur(par):
    return cotes(par)["D"]


def profil(par, phi, k_sif, o, pente=1.0):
    """Sections des pièces à une abscisse : {pièce: [(x, z)…]} (x depuis le fond vers la salle).
    o : options fixes (motif_dossier, motif_assise, nd rangs de capitonnage, rangs de la face du dossier,
    appui, passepoil)."""
    c = cotes(par, k_sif)
    hs, ha, zb, hde, tg = c["hs"], c["ha"], c["zb"], c["hde"], c["tg"]
    xb, xbb, xt, D, rn, rt, relief = c["xb"], c["xbb"], c["xt"], c["D"], c["rn"], c["rt"], c["relief"]
    out = {}
    cs, sn = 1.0 / math.sqrt(1.0 + tg * tg), tg / math.sqrt(1.0 + tg * tg)   # normale de la face du dossier
    md, ma = o["motif_dossier"], o["motif_assise"]

    # creux de l'assise (vers l'intérieur du coussin)
    if ma == "coussins":
        creux = relief * _couture(phi, pente)
    elif ma == "cannelures":
        creux = relief * (1.0 - abs(math.sin(math.pi * phi)))
    else:
        creux = 0.0

    # -- socle et caisse
    if o["appui"] != "pieds" and hs > 0.005:
        out["socle"] = [(0.0, 0.0), (D - c["rs"], 0.0), (D - c["rs"], hs), (0.0, hs)]
    out["caisse"] = [(0.0, hs), (D - 0.012, hs), (D - 0.012, zb), (0.0, zb)]

    # -- coussin d'assise : nez arrondi
    cou = [(xbb, zb), (D, zb), (D - creux, ha - rn)]
    for k in (1, 2, 3):
        a = math.radians(30.0 * k)
        cou.append((D - rn + (rn - creux) * math.cos(a), ha - rn + (rn - creux) * math.sin(a)))
    cou.append((xb, ha - creux))
    out["coussin"] = cou

    # -- dossier : fond vertical contre le mur, face avant inclinée, tête arrondie
    ztop = hde - rt
    hfull = max(1e-6, c["hd"] - ha)
    dos = [(0.0, zb), (xbb + _gonfle(md, relief, phi, 0.0, pente) * cs, zb)]
    rangs = [0.0] + list(o["rangs"])
    for g in rangs:
        z = ha + (ztop - ha) * g
        fondu = min(1.0, (1.0 - g) / 0.12)
        r = _gonfle(md, relief, phi, o["nd"] * (z - ha) / hfull, pente) * fondu
        dos.append((xb - (z - ha) * tg + r * cs, z + r * sn))
    for k in (1, 2, 3):
        a = math.radians(30.0 * k)
        dos.append((xt - rt + rt * math.cos(a), ztop + rt * math.sin(a)))
    dos.append((0.0, hde))
    out["dossier"] = dos

    # -- passepoils : nez de l'assise, tête du dossier
    if o["passepoil"]:
        q = math.sqrt(0.5)
        for nom, cx, cz in (("passepoil_assise", D - rn + (rn - creux + 0.003) * q, ha - rn + (rn - creux + 0.003) * q),
                            ("passepoil_dossier", xt - rt + (rt + 0.003) * q, ztop + (rt + 0.003) * q)):
            out[nom] = [(cx + 0.007 * math.cos(math.radians(60.0 * k)), cz + 0.007 * math.sin(math.radians(60.0 * k)))
                        for k in range(6)]
    return out, c


def _gonfle(motif, relief, phi, rho, pente):
    """Gonflement de la face du dossier (vers la salle) au point (phi, rho) du motif."""
    if motif == "cannelures":
        return relief * abs(math.sin(math.pi * phi))
    if motif == "coussins":
        return relief * (1.0 - _couture(phi, pente))
    if motif == "capitonne":
        return relief * abs(math.sin(math.pi * (phi + rho))) * abs(math.sin(math.pi * (phi - rho)))
    return 0.0


# ----------------------------------------------------------------------------
# Triangulation d'un contour (bouts)
# ----------------------------------------------------------------------------
def trianguler(poly):
    """Triangles (indices) d'un polygone simple, par oreilles."""
    n = len(poly)
    if n < 3:
        return []
    aire = sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))
    idx = list(range(n)) if aire > 0 else list(range(n - 1, -1, -1))
    tris = []

    def vect(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    garde = 0
    while len(idx) > 3 and garde < 10000:
        garde += 1
        trouve = False
        m = len(idx)
        for k in range(m):
            ia, ib, ic = idx[(k - 1) % m], idx[k], idx[(k + 1) % m]
            a, b, c = poly[ia], poly[ib], poly[ic]
            if vect(a, b, c) <= 1e-14:
                continue
            dedans = False
            for j in idx:
                if j in (ia, ib, ic):
                    continue
                p = poly[j]
                if vect(a, b, p) >= -1e-14 and vect(b, c, p) >= -1e-14 and vect(c, a, p) >= -1e-14:
                    dedans = True
                    break
            if not dedans:
                tris.append((ia, ib, ic))
                idx.pop(k)
                trouve = True
                break
        if not trouve:   # contour dégénéré : on retire un sommet aligné
            idx.pop(0)
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


# ----------------------------------------------------------------------------
# Pièces (sommets, faces)
# ----------------------------------------------------------------------------
class Pieces(object):
    def __init__(self):
        self.noms, self.p = [], {}

    def piece(self, nom, couleur):
        if nom not in self.p:
            self.noms.append(nom)
            self.p[nom] = (couleur, [], [])
        return self.p[nom]

    def balayer(self, nom, couleur, stations, anneaux, ferme=False):
        """stations : [(p, m)] ; anneaux : une section [(x, z)] par station."""
        _c, V, F = self.piece(nom, couleur)
        ns, nr = len(stations), len(anneaux[0])
        if ns < 2:
            return
        b = len(V)
        for (p, m), an in zip(stations, anneaux):
            for x, z in an:
                V.append((p[0] + x * m[0], p[1] + x * m[1], z))
        for i in range(ns if ferme else ns - 1):
            i2 = (i + 1) % ns
            for j in range(nr):
                j2 = (j + 1) % nr
                F.append((b + i * nr + j, b + i2 * nr + j, b + i2 * nr + j2, b + i * nr + j2))
        if not ferme:
            for i, sens in ((0, 1), (ns - 1, -1)):
                for t in trianguler(anneaux[i]):
                    t = t if sens > 0 else t[::-1]
                    F.append(tuple(b + i * nr + k for k in t))

    def prisme(self, nom, couleur, contour, p0, n, d, ep):
        """Contour [(x, z)] dans le plan (n, Z) passant par p0, extrudé de ep selon d."""
        st = [(p0, n), (_add(p0, _mul(d, ep)), n)]
        self.balayer(nom, couleur, st, [contour, contour])

    def liste(self):
        return [(nom, self.p[nom][0], self.p[nom][1], self.p[nom][2]) for nom in self.noms if self.p[nom][2]]


# ----------------------------------------------------------------------------
# Tronçon : une portion continue de banquette
# ----------------------------------------------------------------------------
class Troncon(object):
    def __init__(self, pts, cote, s0, Lg, ferme=False, t_debut=None, arc_debut=0.0, t_fin=None, arc_fin=0.0,
                 boucle=False):
        """pts : polyligne du tronçon ; s0 : abscisse globale de son début (hors arc de retour) ;
        Lg : longueur de la courbe entière ; arc_debut, arc_fin : longueur des arcs de retour ajoutés,
        sur lesquels les réglages gardent leur valeur t_debut, t_fin."""
        self.tr = Trace(pts, (), ferme, cote)
        self.s0, self.Lg, self.ferme = s0, max(1e-9, Lg), ferme
        self.t_debut, self.arc_debut, self.t_fin, self.arc_fin = t_debut, arc_debut, t_fin, arc_fin
        self.L = self.tr.L
        self.boucle = boucle     # courbe fermée : l'abscisse reboucle après la fin

    def globale(self, s):
        return self.s0 + s - self.arc_debut

    def t(self, s):
        if self.arc_debut and s < self.arc_debut:
            return self.t_debut
        if self.arc_fin and s > self.L - self.arc_fin:
            return self.t_fin
        if self.boucle:
            return (self.globale(s) / self.Lg) % 1.0
        return _borne(self.globale(s) / self.Lg, 0.0, 1.0)

    def abscisses(self, valeurs, motif, uniforme, fin, coutures=False):
        """Abscisses des sections, avec la phase du motif et sa pente à chacune : [(s, phi, dphi/ds)], et
        le nombre de motifs. motif : sections par motif (cannelures, capitonnage) ; coutures : trois
        sections serrées à chaque couture (coussins)."""
        L = self.L
        sommets = list(self.tr.s if not self.ferme else self.tr.s[:-1])
        autres = []
        if uniforme:
            pas = 0.05 if fin else 0.15
            nb = max(1, int(math.ceil(L / pas)))
            autres += [L * k / nb for k in range(1, nb)]
        nb_motifs = 0
        grille, phis = [0.0, L], [0.0, 0.0]
        if motif or coutures:
            nb = max(2, int(math.ceil(L / 0.02)))
            grille = [L * k / nb for k in range(nb + 1)]
            phis = [0.0]
            for k in range(nb):
                w = valeurs(self.t((grille[k] + grille[k + 1]) / 2.0), 0, None)["largeur_motif"]
                phis.append(phis[-1] + (grille[k + 1] - grille[k]) / max(0.03, w))
            nb_motifs = max(1, int(round(phis[-1])))
            k = nb_motifs / phis[-1]
            phis = [x * k for x in phis]

            def abscisse_de(cible):
                j = min(max(bisect_right(phis, cible) - 1, 0), nb - 1)
                f = (cible - phis[j]) / max(1e-12, phis[j + 1] - phis[j])
                return grille[j] + (grille[j + 1] - grille[j]) * _borne(f, 0.0, 1.0)
            if motif:
                sub = motif if fin else max(2, motif // 2)
                while nb_motifs * sub > 2400 and sub > 2:
                    sub //= 2
                autres += [abscisse_de(q / sub) for q in range(1, nb_motifs * sub)]
            if coutures:
                for q in range(nb_motifs + 1):
                    sq = abscisse_de(float(q))
                    autres += [x for x in (sq - COUTURE, sq, sq + COUTURE) if 0.004 < x < L - 0.004]
        tous = sorted([(s, 0) for s in sommets] + [(s, 1) for s in autres])
        out = []
        for s, libre in tous:
            if libre and (any(abs(s - q) < 0.004 for q in sommets) or (out and s - out[-1] < 0.004)
                          or (self.ferme and L - s < 0.004)):
                continue
            out.append(s)

        def phi(s):
            i = min(max(bisect_right(grille, s) - 1, 0), len(grille) - 2)
            pente = (phis[i + 1] - phis[i]) / max(1e-12, grille[i + 1] - grille[i])
            return phis[i] + pente * (s - grille[i]), pente
        return [(s,) + phi(s) for s in out], nb_motifs


# ----------------------------------------------------------------------------
# Plan complet
# ----------------------------------------------------------------------------
MOTIFS_DOSSIER = ("lisse", "cannelures", "capitonne", "coussins")
MOTIFS_ASSISE = ("lisse", "cannelures", "coussins")
ANGLES = ("onglet", "arrondi", "biseau", "bloc", "module", "dossier")
BOUTS = ("droite", "quart", "bloc", "joue", "accoudoir", "retour", "sifflet")
TISSU, STRUCTURE, PASSEPOIL, COUSSINS = "tissu", "structure", "passepoil", "coussins"
COULEUR_PIECE = {"socle": STRUCTURE, "caisse": STRUCTURE, "coussin": TISSU, "dossier": TISSU,
                 "passepoil_assise": PASSEPOIL, "passepoil_dossier": PASSEPOIL, "joue": STRUCTURE,
                 "accoudoir": TISSU, "pieds": STRUCTURE, "boutons": PASSEPOIL, "coussins_poses": COUSSINS}
SIEGE = ("socle", "caisse", "coussin", "passepoil_assise")
DOS = ("dossier", "passepoil_dossier")


def _contour_bout(c, genre, v):
    """Contour (x, z) d'une joue ou d'un accoudoir, d'après les cotes de la section du bout."""
    D, ha, hd = c["D"], c["ha"], c["hd"]
    if genre == "joue":
        d = 0.02
        return [(0.0, 0.0), (D + d, 0.0), (D + d, ha + d), (c["xb"] + c["relief"] + d, ha + d),
                (c["ed"] + c["relief"] + d, hd + d), (0.0, hd + d)]
    hacc = ha + max(0.05, v.get("accoudoir_hauteur", 0.2))
    r = 0.03
    out = [(0.0, 0.0), (D, 0.0), (D, hacc - r)]
    for k in (1, 2, 3):
        a = math.radians(30.0 * k)
        out.append((D - r + r * math.cos(a), hacc - r + r * math.sin(a)))
    if hacc >= hd - 0.04:
        out.append((0.0, hacc))
    else:
        out += [(c["xb"] - (hacc - ha) * c["tg"] + c["relief"], hacc), (c["ed"] + c["relief"], hd), (0.0, hd)]
    return out


def plan(v, valeurs, fin=True):
    """v : réglages fixes et tracé ; valeurs(t, i, p) -> réglages de la section à l'abscisse t."""
    res = {"refus": "", "notes": [], "pieces": [], "pieds": [], "infos": {}, "blocs": []}
    blocs = res["blocs"]   # blocs du dessin à poser : ("angle" | "debut" | "fin", point, direction)
    notes = res["notes"]
    t0 = v.get("trace") or {}
    if len(t0.get("pts") or []) < 2:
        res["refus"] = "aucune courbe"
        return res
    brut = Trace(t0["pts"], t0.get("coins") or (), t0.get("ferme"), -1 if v.get("inverser") else 1)
    if brut.L < 0.4:
        res["refus"] = "courbe trop courte (%.2f m) pour une banquette" % brut.L
        return res
    D_brut = lambda s: profondeur(valeurs(_borne(s / brut.L, 0.0, 1.0), 0, None))
    angle = v.get("angle") if v.get("angle") in ANGLES else "onglet"
    tr = brut
    if angle == "arrondi" and brut.coins:
        tr, n_ = arrondir(brut, v.get("rayon", 0.3), D_brut)
        notes += n_
    elif angle == "biseau" and brut.coins:
        tr, n_ = biseauter(brut, v.get("biseau_largeur", 0.25), D_brut)
        notes += n_
    L = tr.L
    D_de = lambda s: profondeur(valeurs(_borne(s / L, 0.0, 1.0), 0, None))
    res["refus"] = tr.refus(D_de)
    if res["refus"]:
        return res

    md = v.get("motif_dossier") if v.get("motif_dossier") in MOTIFS_DOSSIER else "lisse"
    ma = v.get("motif_assise") if v.get("motif_assise") in MOTIFS_ASSISE else "lisse"
    debut = v.get("debut") if v.get("debut") in BOUTS else "droite"
    fin_ = v.get("fin") if v.get("fin") in BOUTS else "droite"
    if tr.ferme:
        if debut != "droite" or fin_ != "droite":
            notes.append("courbe fermée : pas de début ni de fin, bouts ignorés")
        debut = fin_ = "droite"
    Ls = max(0.05, v.get("sifflet_longueur", 0.6))
    P = Pieces()

    # -- bouts : place prise sur la courbe
    a0, a1 = 0.0, L
    ep_bout = {"joue": max(0.01, v.get("joue_epaisseur", 0.04)), "accoudoir": max(0.04, v.get("accoudoir_largeur", 0.14))}
    par0, par1 = valeurs(0.0, 0, None), valeurs(1.0, 0, None)
    if debut in ep_bout:
        a0 = ep_bout[debut]
    elif debut in ("retour", "quart"):
        a0 = profondeur(par0)
    if fin_ in ep_bout:
        a1 = L - ep_bout[fin_]
    elif fin_ in ("retour", "quart"):
        a1 = L - profondeur(par1)
    if a1 - a0 < 0.3:
        res["refus"] = ("courbe trop courte (%.2f m) pour ces bouts : il reste %.2f m de banquette ; choisir une "
                        "coupe droite ou allonger la courbe" % (L, max(0.0, a1 - a0)))
        return res
    if not tr.ferme:
        for genre, s, sens in ((debut, 0.0, 1.0), (fin_, L, -1.0)):
            if genre not in ep_bout:
                continue
            p, m, d = tr.en(s)
            c = cotes(par0 if sens > 0 else par1)
            if sens < 0:
                p = _sub(p, _mul(d, ep_bout[genre]))
            P.prisme(genre, COULEUR_PIECE[genre], _contour_bout(c, genre, v), p, tr.normale(d), d, ep_bout[genre])

    # -- coupes aux angles
    coupes_tout, coupes_dos, modules = [], [], []
    for i in sorted(tr.coins):
        a, b = tr.segments_de(i)
        if a is None or b is None:
            continue
        sc = tr.s[i]
        if not tr.ferme and not (a0 + 0.05 < sc < a1 - 0.05):
            continue
        # angle sortant : coupe au sommet même (un demi-millimètre de plus de chaque côté, pour que les deux
        # tronçons ne se touchent pas le long d'une arête)
        e = (D_de(sc) * tr.tq[i] if tr.tour[i] > 0 else 0.0) + 0.0005
        if angle == "module":
            coupes_tout.append((sc - e, sc + e))
            modules.append((i, e))
        elif angle == "bloc":       # place du bloc d'angle : ce qu'il occupe avant et après l'angle
            coupes_tout.append((sc - max(e, v.get("angle_bloc_avant", 0.0)), sc + max(e, v.get("angle_bloc_apres", 0.0))))
            blocs.append(("angle", tr.pts[i], tr.seg_d[a]))
        elif angle == "dossier":
            r = max(v.get("retrait_dossier", 0.5), e + 0.02, 0.02)
            coupes_dos.append((sc - r, sc + r))

    def portions(coupes):
        """Intervalles de courbe gardés : [(sa, sb)] ; [(0, L)] fermé si aucune coupe."""
        if not coupes:
            return [(a0, a1)]
        coupes = sorted(coupes)
        out = []
        if tr.ferme:
            for k in range(len(coupes)):
                sa = coupes[k][1]
                sb = coupes[(k + 1) % len(coupes)][0] + (L if k == len(coupes) - 1 else 0.0)
                out.append((sa, sb))
        else:
            cur = a0
            for ca, cb in coupes:
                out.append((cur, ca))
                cur = max(cur, cb)
            out.append((cur, a1))
        return [(sa, sb) for sa, sb in out if sb - sa > 0.05]

    uniforme = bool(v.get("_module")) or debut == "sifflet" or fin_ == "sifflet"   # _module : modulation active
    nd = 1
    rangs = [0.88, 1.0]
    if md == "capitonne":
        c = cotes(valeurs(0.5, 0, None))
        nd = max(1, int(round((c["hd"] - c["ha"]) / max(0.05, 1.15 * valeurs(0.5, 0, None)["largeur_motif"]))))
        nr = nd * (6 if fin else 2)
        rangs = [(k + 1.0) / nr for k in range(nr)]
    o = {"motif_dossier": md, "motif_assise": ma, "nd": nd, "rangs": rangs,
         "appui": v.get("appui", "socle"), "passepoil": bool(v.get("passepoil"))}
    o_lisse = dict(o, motif_dossier="lisse", motif_assise="lisse", rangs=[0.88, 1.0])
    o_reg = dict(o, motif_dossier="lisse" if md == "coussins" else md,     # le joint remplace la couture
                 motif_assise="lisse" if ma == "coussins" else ma)
    formes = res["coussins"] = []     # coussins réguliers : genre (droit, onglet, arc, angle), abscisses, bouts
    nb_motifs_total = [0]
    dos_poses = []

    def sifflet(sg):
        k = 1.0
        if debut == "sifflet":
            k *= _borne(SIFFLET_MIN + (1 - SIFFLET_MIN) * sg / Ls, SIFFLET_MIN, 1.0)
        if fin_ == "sifflet":
            k *= _borne(SIFFLET_MIN + (1 - SIFFLET_MIN) * (L - sg) / Ls, SIFFLET_MIN, 1.0)
        return k

    def fondu_quart(sg, par):
        """Le relief du motif s'efface à l'approche d'un bout en quart de tour : la section qui tourne
        est lisse, et le motif coupé net y laisserait un bord en dents de scie."""
        lf = max(0.10, par.get("largeur_motif", 0.0))
        k = 1.0
        if debut == "quart":
            k = min(k, (sg - a0) / lf)
        if fin_ == "quart":
            k = min(k, (a1 - sg) / lf)
        k = _borne(k, 0.0, 1.0)
        return k * k * (3.0 - 2.0 * k)

    def troncon(sa, sb):
        if tr.ferme and sa == a0 and sb == a1:
            return Troncon(tr.pts, tr.cote, 0.0, L, True, boucle=True)
        pts = tr.extrait(sa, sb)
        kw = {}
        for bout, s, sens in ((debut, sa, 1.0), (fin_, sb, -1.0)):
            if bout != "retour" or abs(s - (a0 if sens > 0 else a1)) > 1e-6:
                continue
            p, _m, d = tr.en(s)
            n = tr.normale(d)
            tb = s / L
            R = profondeur(valeurs(tb, 0, None)) * 1.012 + 0.002
            ctr = _add(p, _mul(n, R))
            arc = []
            nb = 12
            for k in range(1, nb + 1):
                a = math.pi / 2.0 * k / nb
                arc.append(_add(ctr, _add(_mul(n, -R * math.cos(a)), _mul(d, -sens * R * math.sin(a)))))
            if sens > 0:
                pts = arc[::-1] + pts
                kw.update(t_debut=tb, arc_debut=math.pi / 2.0 * R)
            else:
                pts = pts + arc
                kw.update(t_fin=tb, arc_fin=math.pi / 2.0 * R)
        return Troncon(pts, tr.cote, sa, L, False, boucle=tr.ferme, **kw)

    def construire(T, noms, opts, va=None, vb=None):
        """va, vb : vecteur de la première et de la dernière section (joint coupé d'onglet), sinon
        la perpendiculaire à la courbe."""
        motifs = [opts["motif_dossier"] if "dossier" in noms else "lisse",
                  opts["motif_assise"] if "coussin" in noms else "lisse"]
        motif = 8 if ("cannelures" in motifs or "capitonne" in motifs) else 0
        ab, nbm = T.abscisses(valeurs, motif, uniforme, fin, "coussins" in motifs)
        nb_motifs_total[0] += nbm
        stations, sections, der = [], [], None
        for s, phi, pente in ab:
            p, m, _d = T.tr.en(s)
            par = valeurs(T.t(s), int(math.floor(phi + 1e-9)), p)
            if not T.ferme and "quart" in (debut, fin_):
                par = dict(par, relief=par.get("relief", 0.0) * fondu_quart(T.globale(s), par))
            sec, der = profil(par, phi, sifflet(T.globale(s)) if not T.ferme else 1.0, opts, pente)
            stations.append((p, m))
            sections.append(sec)
        if va is not None:
            stations[0] = (stations[0][0], va)
        if vb is not None:
            stations[-1] = (stations[-1][0], vb)
        for nom in noms:
            if nom in sections[0]:
                P.balayer(nom, COULEUR_PIECE[nom], stations, [sec[nom] for sec in sections], T.ferme)
        if "dossier" in noms:
            dos_poses.append((T, ab, nbm))

    # -- coussins réguliers : le garnissage (assise, dossier) est découpé en coussins séparés par un joint.
    #    Portion droite : coussins rectangulaires tous de la même longueur, la plus proche de la longueur
    #    visée qui tombe juste. Angle vif de 60° ou plus : un coussin d'angle (carré à 90°). Angle plus
    #    ouvert (pan coupé) : joint coupé d'onglet. Arc serré (angle arrondi) : un seul coussin d'angle.
    #    Arc ample : coussins égaux à joints rayonnants.
    decoupe = v.get("coussins_decoupe") == "reguliers"
    lc = max(0.25, v.get("coussin_longueur", 0.65))
    jt = _borne(v.get("coussin_joint", 0.01), 0.0, 0.05)
    nb_coussins_assise = [0]
    dos_larges = []

    def decouper(sa, sb):
        """Coussins de la portion [sa, sb] : ("coussin", xa, xb, va, vb, genre) et ("angle", s, i, demi)."""
        n = len(tr.pts)
        som = []
        for k in ((0, 1, 2) if tr.ferme else (0,)):
            for i in range(n):
                si = tr.s[i] + k * L
                if i in tr.coins or abs(tr.tour[i]) > TOUR_MIN:
                    som.append((si, i))
        boucle = tr.ferme and sb - sa > L - 1e-6
        if boucle and som:            # tour complet : on part du sommet qui suit la plus longue ligne droite
            un = [x for x in som if x[0] < L - 1e-9]
            k = max(range(len(un)), key=lambda q: (un[(q + 1) % len(un)][0] - un[q][0]) % L or L)
            sa = un[(k + 1) % len(un)][0]
            sb = sa + L
            som = [x for x in som if sa - 1e-6 <= x[0] < sb - 1e-6]
        else:
            som = [x for x in som if sa + 1e-6 < x[0] < sb - 1e-6]
        groupes = []
        for x in som:
            if (groupes and x[1] not in tr.coins and groupes[-1][-1][1] not in tr.coins
                    and x[0] - groupes[-1][-1][0] < 0.75):
                groupes[-1].append(x)
            else:
                groupes.append([x])
        # ce que chaque groupe occupe : (début, fin, vecteur du joint, élément)
        occ = []
        for g in groupes:
            if len(g) > 1:
                occ.append((g[0][0], g[-1][0], None, ("arc", g)))
                continue
            sc, i = g[0]
            if abs(tr.tour[i]) >= SEUIL_ANGLE:
                e = D_de(sc % L if tr.ferme else sc) * tr.tq[i] if tr.tour[i] > 0 else 0.0
                demi = max(e - jt / 2.0, 0.0005)
                occ.append((sc - demi - jt / 2.0, sc + demi + jt / 2.0, None, ("angle", sc, i, demi)))
            else:
                occ.append((sc, sc, tr.m[i], None))
        out = []
        # un arc absorbe le bout de droite trop court pour un coussin qui le sépare d'un bout ou d'un autre arc
        for q in range(len(occ)):
            ga, gb, vec, el = occ[q]
            if el is None or el[0] != "arc":
                continue
            if not (tr.ferme and sb - sa > L - 1e-6):
                if q == 0 and ga - sa < 0.30:
                    ga = sa
                if q == len(occ) - 1 and sb - gb < 0.30:
                    gb = sb
            if q + 1 < len(occ) and occ[q + 1][3] is not None and occ[q + 1][3][0] == "arc" and occ[q + 1][0] - gb < 0.30:
                gb = occ[q + 1][0]
            occ[q] = (ga, gb, vec, el)
        bornes = [(sa, sa, None, None)] + occ + [(sb, sb, None, None)]
        if boucle and occ:
            g0 = occ[0]
            bornes = occ + [(g0[0] + L, g0[1] + L, g0[2], None)]
        for q in range(len(bornes)):
            ga, gb, _vec, el = bornes[q]
            if el is not None and el[0] == "angle":
                out.append(el)
            elif el is not None:                       # arc
                g = el[1]
                theta = sum(tr.tour[i] for _s, i in g)
                lz = gb - ga
                R = lz / max(1e-9, sum(abs(tr.tour[i]) for _s, i in g))
                Dz = D_de(((ga + gb) / 2.0) % L if tr.ferme else (ga + gb) / 2.0)
                serre = R - Dz if theta > 0 else R
                xa = ga + (0.0 if ga - sa < 1e-9 and not (boucle and occ) else jt / 2.0)
                xb = gb - (0.0 if sb - gb < 1e-9 and not (boucle and occ) else jt / 2.0)
                nb = 1
                if serre >= Dz:
                    lm = lz * max(0.3, 1.0 - (Dz / (2.0 * R) if theta > 0 else -Dz / (2.0 * R)))
                    nb = max(1, int(round((lm + jt) / (lc + jt))))
                un = (xb - xa - (nb - 1) * jt) / nb
                if un > 0.03:
                    for k in range(nb):
                        out.append(("coussin", xa + k * (un + jt), xa + k * (un + jt) + un, None, None, "arc"))
            if q + 1 < len(bornes):                    # ligne droite jusqu'au groupe suivant
                nga, _ngb, nvec, _nel = bornes[q + 1]
                libre_a = q == 0 and not (boucle and occ)
                libre_b = q + 1 == len(bornes) - 1 and not (boucle and occ)
                xa = gb + (0.0 if libre_a else jt / 2.0)
                xb = nga - (0.0 if libre_b else jt / 2.0)
                if xb - xa > 0.03:
                    nb = max(1, int(round((xb - xa + jt) / (lc + jt))))
                    un = (xb - xa - (nb - 1) * jt) / nb
                    for k in range(nb):
                        out.append(("coussin", xa + k * (un + jt), xa + k * (un + jt) + un,
                                    _vec if k == 0 and not libre_a else None,
                                    nvec if k == nb - 1 and not libre_b else None, "droit"))
        return out

    def garnir(sa, sb, noms):
        """Garnissage de la portion [sa, sb] en coussins séparés."""
        if debut == "retour" and abs(sa - a0) < 1e-6:          # l'arc de retour : un coussin à lui seul
            construire(troncon(sa, sa + 0.004), noms, o_reg)
            sa += 0.004 + jt
        fin_arc = None
        if fin_ == "retour" and abs(sb - a1) < 1e-6:
            fin_arc = (sb - 0.004, sb)
            sb -= 0.004 + jt
        for el in decouper(sa, sb):
            if el[0] == "angle":
                _g, sc, i, demi = el
                a, b = tr.segments_de(i)
                C = tr.pts[i]
                st = [(_sub(C, _mul(tr.seg_d[a], demi)), tr.normale(tr.seg_d[a])), (C, tr.m[i]),
                      (_add(C, _mul(tr.seg_d[b], demi)), tr.normale(tr.seg_d[b]))]
                sg = sc % L if tr.ferme else sc
                sec, _c = profil(valeurs(sg / L, 0, C), 0.0, sifflet(sg) if not tr.ferme else 1.0, o_lisse)
                for nom in noms:
                    if nom in sec:
                        P.balayer(nom, COULEUR_PIECE[nom], st, [sec[nom]] * 3)
                formes.append({"genre": "angle", "de": sc, "a": sc, "assise": "coussin" in noms})
            else:
                _g, xa, xb, va, vb, genre = el
                construire(troncon(xa, xb), noms, o_reg, va, vb)
                pa, _m, da = tr.en(xa + 1e-7)
                pb, _m, db = tr.en(xb - 1e-7)
                formes.append({"genre": genre if va is None and vb is None else "onglet", "de": xa, "a": xb,
                               "assise": "coussin" in noms, "pa": pa, "pb": pb, "da": da, "db": db})
            if "coussin" in noms:
                nb_coussins_assise[0] += 1
        if fin_arc:
            construire(troncon(fin_arc[0], fin_arc[1]), noms, o_reg)

    tous = SIEGE + DOS
    STRUCT, GARNI = ("socle", "caisse"), ("coussin", "passepoil_assise")
    if decoupe and angle == "dossier" and coupes_dos:
        for sa, sb in portions([]):
            T = troncon(sa, sb)
            construire(T, STRUCT, o)
            _pieds(res, T, valeurs, v)
            garnir(sa, sb, GARNI)
        for sa, sb in portions(coupes_dos):
            dos_larges.append((troncon(sa, sb), None, 0))
            garnir(sa, sb, DOS)
    elif decoupe:
        for sa, sb in portions(coupes_tout):
            T = troncon(sa, sb)
            construire(T, STRUCT, o)
            _pieds(res, T, valeurs, v)
            dos_larges.append((T, None, 0))
            garnir(sa, sb, GARNI + DOS)
    elif angle == "dossier" and coupes_dos:
        for sa, sb in portions([]):
            T = troncon(sa, sb)
            construire(T, SIEGE, o)
            _pieds(res, T, valeurs, v)
        for sa, sb in portions(coupes_dos):
            construire(troncon(sa, sb), DOS, o)
    else:
        for sa, sb in portions(coupes_tout):
            T = troncon(sa, sb)
            construire(T, tous, o)
            _pieds(res, T, valeurs, v)
        for i, e in modules:   # module d'angle : pièce pleine, sans motif, joints droits
            a, b = tr.segments_de(i)
            C = tr.pts[i]
            st = [(_sub(C, _mul(tr.seg_d[a], e)), tr.normale(tr.seg_d[a])), (C, tr.m[i]),
                  (_add(C, _mul(tr.seg_d[b], e)), tr.normale(tr.seg_d[b]))]
            par = valeurs(tr.s[i] / L, 0, C)
            sec, _c = profil(par, 0.0, 1.0, o_lisse)
            for nom in tous:
                if nom in sec:
                    P.balayer(nom + "_angle", COULEUR_PIECE[nom], st, [sec[nom]] * 3)   # pièce à part

    # -- bouts en quart de tour (la section tourne de 90° autour de la verticale, côté mur, et revient
    #    mourir contre le mur) ; bouts faits d'un bloc du dessin
    if not tr.ferme:
        for bout, s, sens in ((debut, a0, 1.0), (fin_, a1, -1.0)):
            if bout == "quart":
                p, _m, d = tr.en(s)
                nrm = tr.normale(d)
                sec, _c = profil(dict(valeurs(s / L, 0, p), relief=0.0), 0.0, sifflet(s), o, 1.0)
                nb = 10 if fin else 5
                st = []
                for k in range(nb + 1):
                    a = math.pi / 2.0 * k / nb
                    st.append((p, _add(_mul(nrm, math.cos(a)), _mul(d, -sens * math.sin(a)))))
                for nom in tous:
                    if nom in sec:
                        P.balayer(nom + "_bout", COULEUR_PIECE[nom], st, [sec[nom]] * (nb + 1))
            elif bout == "bloc":
                p, _m, d = tr.en(0.0 if sens > 0 else L)
                blocs.append(("debut" if sens > 0 else "fin", p, d))

    # -- boutons du capitonnage
    if md == "capitonne" and v.get("boutons") and fin:
        _boutons(P, dos_poses, valeurs, o, sifflet)

    # -- coussins posés sur l'assise, contre le dossier, répartis le long de la courbe
    nb_coussins = 0
    if v.get("coussins_poses"):
        nb_coussins = _coussins_poses(P, dos_larges if decoupe else dos_poses, valeurs, v, sifflet, fin)

    res["pieces"] = P.liste()
    res["infos"] = {"longueur": L, "motifs": nb_motifs_total[0], "coussins": nb_coussins,
                    "coussins_assise": nb_coussins_assise[0],
                    "sommets": sum(len(p[2]) for p in res["pieces"]),
                    "profondeur": max(D_de(L * k / 20.0) for k in range(21))}
    return res


def _pieds(res, T, valeurs, v):
    """Emplacements des pieds d'un tronçon (appui « pieds ») : [(x, y, hauteur)]."""
    if v.get("appui") != "pieds":
        return
    e = max(0.3, v.get("pieds_entraxe", 0.9))
    marge = 0.08
    if T.L < 2 * marge + 0.05:
        return
    nb = max(1, int(math.ceil((T.L - 2 * marge) / e)))
    for k in range(nb + (0 if T.ferme else 1)):
        s = marge + (T.L - 2 * marge) * k / nb if not T.ferme else T.L * k / nb
        p, m, _d = T.tr.en(s)
        c = cotes(valeurs(T.t(s), 0, p))
        if c["hs"] < 0.02:
            continue
        for x in (0.06, c["D"] - 0.08):
            res["pieds"].append((p[0] + x * m[0], p[1] + x * m[1], c["hs"]))


def _boutons(P, dos_poses, valeurs, o, sifflet):
    """Boutons aux croisements du capitonnage : petits dômes sur la face du dossier."""
    _c, V, F = P.piece("boutons", COULEUR_PIECE["boutons"])
    r, nd = 0.011, o["nd"]
    for T, ab, nbm in dos_poses:
        if not nbm or len(ab) < 2:
            continue
        ss, ph = [a[0] for a in ab], [a[1] for a in ab]
        for q in range(1, 2 * nbm):          # phi = q / 2
            cible = q / 2.0
            j = min(max(bisect_right(ph, cible) - 1, 0), len(ph) - 2)
            f = (cible - ph[j]) / max(1e-12, ph[j + 1] - ph[j])
            s = ss[j] + (ss[j + 1] - ss[j]) * _borne(f, 0.0, 1.0)
            p, m, d = T.tr.en(s)
            c = cotes(valeurs(T.t(s), 0, p), sifflet(T.globale(s)))
            hfull = c["hd"] - c["ha"]
            cs, sn = 1.0 / math.sqrt(1.0 + c["tg"] ** 2), c["tg"] / math.sqrt(1.0 + c["tg"] ** 2)
            for k in range(0, 2 * nd + 1):   # rho = k / 2, même parité que q
                if (k + q) % 2:
                    continue
                z = c["ha"] + hfull * (k / 2.0) / nd
                if z < c["ha"] + 0.04 or z > c["hde"] - c["rt"] - 0.04:
                    continue
                x = c["xb"] - (z - c["ha"]) * c["tg"]
                b = len(V)
                ctr = (p[0] + x * m[0], p[1] + x * m[1], z)
                V.append((ctr[0] + 0.006 * cs * m[0], ctr[1] + 0.006 * cs * m[1], z + 0.006 * sn))
                for a in range(6):
                    ang = math.radians(60.0 * a)
                    u, w = r * math.cos(ang), r * math.sin(ang)   # u le long de la courbe, w sur la face
                    V.append((ctr[0] + u * d[0] - w * c["tg"] * cs * m[0], ctr[1] + u * d[1] - w * c["tg"] * cs * m[1],
                              z + w * cs))
                for a in (0, 2, 4):              # trois faces à quatre côtés plutôt que six triangles
                    F.append((b, b + 1 + a, b + 2 + a, b + 1 + (a + 2) % 6))


def _coussins_poses(P, dos_poses, valeurs, v, sifflet, fin):
    """Coussins libres (éléments répétés, à la différence du reste) : posés sur l'assise, appuyés au
    dossier, à écart régulier sur chaque tronçon de dossier ; aucun à cheval sur un angle, sur un arc
    de retour ou là où le dossier est trop bas. Rend leur nombre."""
    _c, V, F = P.piece("coussins_poses", COULEUR_PIECE["coussins_poses"])
    e = max(0.25, v.get("coussins_entraxe", 0.7))
    w = _borne(v.get("coussins_taille", 0.45), 0.2, 0.9)
    ep = w * 0.3
    n = 8 if fin else 4
    nbc = 0
    for T, _ab, _nbm in dos_poses:
        if T.ferme:
            nb = max(1, int(T.L / e))
            positions = [T.L * (k + 0.5) / nb for k in range(nb)]
        else:
            sa, sb = T.arc_debut + w / 2.0 + 0.06, T.L - T.arc_fin - w / 2.0 - 0.06
            if sb < sa:
                continue
            nb = int((sb - sa) / e)
            positions = [(sa + sb) / 2.0] if nb == 0 else [sa + (sb - sa) * k / nb for k in range(nb + 1)]
        coins = [T.tr.s[i] for i in range(len(T.tr.pts)) if abs(T.tr.tour[i]) >= SEUIL_COIN]
        for s in positions:
            pres = False
            for sc in coins:
                ds = abs(sc - s)
                if T.ferme:
                    ds = min(ds, T.L - ds)
                if ds < w * 0.75:
                    pres = True
            if pres:
                continue
            p, m, d = T.tr.en(s)
            lm = max(1e-9, _len(m))
            m = (m[0] / lm, m[1] / lm)
            c = cotes(valeurs(T.t(s), 0, p), sifflet(T.globale(s)) if not T.ferme else 1.0)
            if c["hde"] - c["ha"] < w * 0.55:
                continue
            cs, sn = 1.0 / math.sqrt(1.0 + c["tg"] ** 2), c["tg"] / math.sqrt(1.0 + c["tg"] ** 2)
            U = (d[0], d[1], 0.0)                                         # le long de la courbe
            W = (-sn * m[0], -sn * m[1], cs)                              # en montant sur la face du dossier
            N = (cs * m[0], cs * m[1], sn)                                # vers la salle
            ang = math.radians(7.0) * math.sin(12.9898 * (nbc + 1))       # léger désordre, toujours le même
            ca, sa_ = math.cos(ang), math.sin(ang)
            U2 = tuple(ca * U[k] + sa_ * W[k] for k in range(3))
            W2 = tuple(-sa_ * U[k] + ca * W[k] for k in range(3))
            monte = w / 2.0 + 0.01 + w / 2.0 * abs(sa_)
            avance = ep / 2.0 + c["relief"] + 0.004
            ctr = (p[0] + c["xb"] * m[0] + monte * W[0] + avance * N[0],
                   p[1] + c["xb"] * m[1] + monte * W[1] + avance * N[1],
                   c["ha"] + monte * W[2] + avance * N[2])
            b = len(V)
            dessus, dessous = {}, {}
            for i in range(n + 1):
                for j in range(n + 1):
                    a_, b_ = -1.0 + 2.0 * i / n, -1.0 + 2.0 * j / n
                    h = ep / 2.0 * math.sqrt(max(0.0, (1.0 - a_ ** 4) * (1.0 - b_ ** 4)))
                    q = tuple(ctr[k] + a_ * w / 2.0 * U2[k] + b_ * w / 2.0 * W2[k] for k in range(3))
                    dessus[(i, j)] = len(V)
                    V.append(tuple(q[k] + h * N[k] for k in range(3)))
                    if 0 < i < n and 0 < j < n:
                        dessous[(i, j)] = len(V)
                        V.append(tuple(q[k] - h * N[k] for k in range(3)))
                    else:
                        dessous[(i, j)] = dessus[(i, j)]
            for i in range(n):
                for j in range(n):
                    F.append((dessus[(i, j)], dessus[(i + 1, j)], dessus[(i + 1, j + 1)], dessus[(i, j + 1)]))
                    F.append((dessous[(i, j)], dessous[(i, j + 1)], dessous[(i + 1, j + 1)], dessous[(i + 1, j)]))
            nbc += 1
    return nbc
