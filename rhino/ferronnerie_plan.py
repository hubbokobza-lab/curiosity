# -*- coding: utf-8 -*-
"""Ferronnerie en élévation : un module répété, sans Rhino. En mètres ; x le long du garde-corps, z la hauteur, y l'épaisseur.

Un module se dessine dans un rectangle : sa largeur est le pas, sa hauteur celle de la travée. Trois bandes se superposent : frise basse,
barreaudage, frise haute, séparées par des traverses (ou sommiers). Un motif est une fonction f(L, H, fer) qui rend ses fers dans sa bande.

    r = reglages("anneaux_frise", hauteur=0.90)          un modèle (MODELES) et ses réglages
    t = travee(r, 1.42)            la travée entière : nombre de modules, pas retenu, fers ; ses volutes ne sont pas déformées de plus de 12 %
    plus_grand_vide(t, 0.10)                 les plus grandes sphères qui passent, mesurées sur les fers eux-mêmes
    mailler(t)                     [(sommets, faces)] fermés, en quadrilatères

Un fer : {"p": [(x, z)], "w": largeur vue de face, "e": épaisseur, "f": "rond" | "carre" | "plat", "bouts": 0..1 amincissement, "vrille": tours}
Un ornement : {"k": "pointe" | "boule" | "collier", "x", "z", "w", "e", "h"}
Essai : python3 -B tools/test_ferronnerie.py"""
from __future__ import division, print_function, absolute_import
import heapq
import math
import natif
import tour_plan as T

PI = math.pi
DEFORME = 0.12            # part au-delà de laquelle une volute n'est plus étirée : le reste devient un jour, avec ses attaches
SECTIONS = [("rond", u"Rond"), ("carre", u"Carré"), ("plat", u"Plat")]


def fer(p, w, e=None, f="carre", **k):
    return dict({"p": [(float(a), float(b)) for a, b in p], "w": w, "e": e or w, "f": f, "bouts": 0.0, "vrille": 0.0}, **k)


def orne(k, x, z, w, h=None, e=None):
    return {"k": k, "x": x, "z": z, "w": w, "e": e or w, "h": h or 2.0 * w}


def arc(cx, cz, rx, rz, a0, a1, n=24):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cz + rz * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# ----------------------------------------------------------------------------
# Volutes : la courbure croît vers les bouts, comme un fer roulé ; un tel tracé ne se recoupe jamais
# ----------------------------------------------------------------------------
def spirale(tours=1.15, ventre=0.75, sens=1, p=1.5, n=96):
    """Volute debout dans une boîte de hauteur 1, centrée. sens 1 : en C ; -1 : en S. tours : enroulement de chaque bout ; ventre :
    courbure du milieu. [(x, z)]"""
    b = (2 * PI * tours - ventre) * (p + 1)
    k = n // 2

    def moitie(cote):          # du milieu vers un bout ; le bas d'un C tourne à l'envers du haut, celui d'un S dans le même sens
        a, x, z, q = (PI / 2.0 if cote > 0 else -PI / 2.0), 0.0, 0.0, [(0.0, 0.0)]
        tour = -1.0 if cote > 0 or sens < 0 else 1.0
        for i in range(k):
            da = tour * (ventre + b * ((i + 0.5) / k) ** p) / k
            x += math.cos(a + da / 2.0) / k
            z += math.sin(a + da / 2.0) / k
            a += da
            q.append((x, z))
        return q
    return caler(list(reversed(moitie(-1))) + moitie(1)[1:])


def caler(pts):
    """Tourne le tracé pour que ses deux ventres extrêmes soient à la verticale, puis le met dans une boîte de hauteur 1."""
    meilleur = None
    for i in range(-30, 31):
        a = math.radians(2.0 * i)
        q = [(x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)) for x, z in pts]
        l = max(x for x, _z in q) - min(x for x, _z in q)
        if meilleur is None or l < meilleur[0]:
            meilleur = (l, q)
    q = meilleur[1]
    x0, x1 = min(x for x, _z in q), max(x for x, _z in q)
    z0, z1 = min(z for _x, z in q), max(z for _x, z in q)
    h = z1 - z0
    return [((x - (x0 + x1) / 2.0) / h, (z - (z0 + z1) / 2.0) / h) for x, z in q]


_VOLUTES = {}
VC, VS, VL = (1, 1.2, 1.0), (-1, 1.2, 0.1), (-1, 1.2, 0.1)      # sens, enroulement, ventre : frise en C, frise en S, lyre


def volute(sens, tours, ventre):
    c = (sens, tours, ventre)
    if c not in _VOLUTES:
        _VOLUTES[c] = spirale(tours, ventre, sens)
    return _VOLUTES[c]


def tenir(pts, l, h):
    """Tracé (boîte de hauteur 1) mis dans une case l x h : une seule échelle, puis étiré de DEFORME au plus. Rend (points centrés sur
    l'origine, largeur, hauteur)."""
    w0 = max(x for x, _z in pts) - min(x for x, _z in pts)
    s = min(l / w0, h)
    kx = min(l / (s * w0), 1.0 + DEFORME)
    kz = min(h / s, 1.0 + DEFORME)
    return [(x * s * kx, z * s * kz) for x, z in pts], w0 * s * kx, s * kz


def deplacer(pts, x, z, miroir=False, retourne=False):
    return [((-a if miroir else a) + x, (-b if retourne else b) + z) for a, b in pts]


# ----------------------------------------------------------------------------
# Motifs : f(L, H, r) -> (fers, ornements). Le barreau de rive est en x = 0 ; celui de x = L appartient au module suivant.
# r : largeur w et épaisseur e du fer, sa forme f, celles des volutes (wv, ev)
# ----------------------------------------------------------------------------
def _b(x, z0, z1, r, **k):
    return fer([(x, z0), (x, z1)], r["w"], r["e"] if r["f"] == "plat" else r["w"], r["f"], **k)


def _v(p, r, **k):
    return fer(p, r["wv"], r["ev"], "plat", **dict({"bouts": 0.35}, **k))


def m_vide(L, H, r):
    return [], []


def m_droits(L, H, r):
    return [_b(0, 0, H, r)], []


def m_courts(L, H, r):
    c = min(0.42 * H, 0.45)
    return [_b(0, 0, H, r), _b(L / 2, 0, c, r)], [orne("pointe", L / 2, c, 1.5 * r["w"], 5.5 * r["w"])]


def m_ondules(L, H, r):
    n = max(2, int(round(H / 0.16)))
    a = min(0.17 * L, 0.020)
    p = [(a * math.sin(2 * PI * n * i / (14.0 * n)), H * i / (14.0 * n)) for i in range(14 * n + 1)]
    return [fer(p, r["w"], r["w"], "rond")], []


def m_torsades(L, H, r):
    k = r["w"]
    return [fer([(0, 0), (0, H)], k, k, "carre", vrille=H * 0.62 / (7.0 * k)), _b(L / 2, 0, H, r)], [orne("boule", L / 2, H / 2, 2.6 * k, 3.4 * k)]


def m_arceaux(L, H, r):
    R = L / 2.0
    z = H - R - r["w"] / 2.0
    return [_b(0, 0, z, r), fer(arc(R, z, R, R, PI, 0), r["w"], r["w"], r["f"] if r["f"] != "plat" else "carre")], []


def m_entrecroises(L, H, r):
    z = H - L - r["w"] / 2.0
    f = r["f"] if r["f"] != "plat" else "carre"
    e = 0.62 * r["w"]
    return [_b(0, 0, z, r), fer(arc(L, z, L, L, PI, 0, 36), r["w"], e, f, large=1)], []


def m_ogives(L, H, r):
    """Arcs brisés entrecroisés : chaque arc part d'un barreau et finit sur la traverse haute, au-dessus du milieu suivant."""
    h = min(1.5 * L, 0.5 * H)
    z = H - h
    R = (L * L + h * h) / (2.0 * L)
    a = math.asin(min(1.0, h / R))
    g = [(R - R * math.cos(a * i / 24.0), z + R * math.sin(a * i / 24.0)) for i in range(25)]
    f = r["f"] if r["f"] != "plat" else "carre"
    return [_b(0, 0, z, r), fer(g, r["w"], 0.62 * r["w"], f, large=1), fer([(-x, y) for x, y in g], r["w"], 0.62 * r["w"], f, large=1)], []


def m_anneaux(L, H, r):
    R = min(L, H) / 2.0 - 0.0005
    w = r["w"]
    p = arc(L / 2, H / 2, R - w / 2, R - w / 2, 0, 2 * PI, 40)
    out = [fer(p[:-1], w, r["w"], "carre", ferme=1)]
    if L - 2 * R > 0.012 or H - 2 * R > 0.012:
        out.append(_b(0, 0, H, r))
    return out, []


def m_entrelaces(L, H, r):
    R = H / 2.0 - r["w"] / 2.0
    w = r["w"]
    k = min(1.0 + DEFORME, max(1.0, 0.70 * L / R))
    p = arc(L / 2, H / 2, R * k, R, 0, 2 * PI, 44)
    return [fer(p[:-1], w, 0.5 * w, "carre", ferme=1, large=1)], []


def m_volutes_c(L, H, r):
    """Deux C dos à dos, tenus par un collier."""
    w = r["wv"]
    q, l, h = tenir(volute(*VC), (L - 3 * w) / 2.0, H - w)
    x = L / 2.0
    a = _v(deplacer(q, x + l / 2 + w / 2, H / 2), r)
    b = _v(deplacer(q, x - l / 2 - w / 2, H / 2, True), r)
    return [a, b] + _attaches(x, h + w, H, r) + [_b(0, 0, H, r)], [orne("collier", x, H / 2, 2.6 * w, 2.2 * w, r["ev"] * 1.5)]


def _attaches(x, h, H, r):
    """Tiges qui rejoignent les traverses quand la volute, tenue à sa forme, ne remplit pas la hauteur."""
    d = (H - h) / 2.0
    if d < 0.004:
        return []
    k = r["wv"]
    return [fer([(x, 0), (x, H)], k, r["ev"] * 0.6, "plat")]


def m_volutes_s(L, H, r):
    """Un S par module, en miroir un sur deux si on le demande."""
    w = r["wv"]
    q, l, h = tenir(volute(*VS), L - 2 * w, H - w)
    d = (H - h - w) / 2.0
    out = [_v(deplacer(q, L / 2, H / 2), r)]
    if L - l > 8 * w:
        out.append(_b(0, 0, H, r))
    if d > 0.004:
        out += _attaches(L / 2, h + w, H, r)
    return out, []


def m_coeurs(L, H, r):
    """Deux volutes qui se rejoignent en pointe : un cœur, sur un barreau court."""
    w = r["wv"]
    lc = min(L - 3 * w, 0.95 * H)
    s = lc / 2.0
    # demi-cœur : de la pointe, le fer monte en s'écartant puis s'enroule vers l'intérieur
    n, b = 70, []
    a, x, z = math.radians(38), 0.0, 0.0
    b.append((0.0, 0.0))
    for i in range(n):
        t = (i + 0.5) / n
        c = 0.25 + 12.2 * 3.4 * t ** 3.0 * 0.62
        a += c / n
        x += math.cos(a) / n
        z += math.sin(a) / n
        b.append((x, z))
    x1 = max(q[0] for q in b)
    z1 = max(q[1] for q in b)
    kz = min(H - 1.5 * w, (s / x1) * z1 * (1 + DEFORME)) / z1
    kx = min(s / x1, kz * (1 + DEFORME))
    zb = max(0.75 * w, (H - kz * z1) / 2.0)
    d = [(L / 2 + kx * q[0], zb + kz * q[1]) for q in b]
    g = [(L - q[0], q[1]) for q in d]
    pts = [_v(d, r, bouts=0.0, fin=1), _v(g, r, bouts=0.0, fin=1), _b(0, 0, H, r), fer([(L / 2, 0), (L / 2, H)], w, r["ev"] * 0.6, "plat")]
    return pts, [orne("collier", L / 2, zb + 1.3 * w, 2.8 * w, 2.0 * w, r["ev"] * 1.5)]


def m_losanges(L, H, r):
    n = max(1, int(round(H / (1.7 * L))))
    w, out = r["w"], []
    for i in range(n):
        z0, z1 = H * i / n, H * (i + 1) / n
        out += [fer([(0, z0), (L, z1)], w, 0.5 * w, "carre", large=1), fer([(L, z0), (0, z1)], w, 0.5 * w, "carre", large=1)]
    return out, [orne("boule", L / 2, H * (i + 0.5) / n, 2.4 * w, 2.4 * w) for i in range(n)]


def m_lyres(L, H, r):
    """Lyres : grands S affrontés autour d'un barreau, autant l'un sur l'autre qu'il en faut pour remplir la hauteur."""
    w, x = r["wv"], L / 2.0
    q0 = volute(*VL)
    large = (L - 4 * w - r["w"]) / 2.0
    naturel = large / (max(a for a, _z in q0) - min(a for a, _z in q0))
    n = max(1, int(round(H / (naturel * (1.0 + DEFORME / 2.0)))))
    f, o = [_b(0, 0, H, r), _b(x, 0, H, r)], []
    for i in range(n):
        q, l, h = tenir(q0, large, H / n - w)
        d, zc = l / 2 + r["w"] / 2 + w / 2, H * (i + 0.5) / n
        dessous = i % 2 == 1               # une lyre sur deux est retournée : les grandes boucles se répondent
        f += [_v(deplacer(q, x + d, zc, False, dessous), r), _v(deplacer(q, x - d, zc, True, dessous), r)]
        o += [orne("collier", x, zc + s * (0.5 * h - 0.27 * l), r["w"] + 3.0 * w, 2.0 * w, r["ev"] * 1.5) for s in (-1, 1)]
    return f, o


MOTIFS = {
    "": (u"Aucun", m_vide), "droits": (u"Barreaux droits", m_droits), "courts": (u"Barreaux courts intercalés", m_courts),
    "ondules": (u"Barreaux ondulés", m_ondules), "torsades": (u"Barreaux torsadés", m_torsades), "arceaux": (u"Arceaux", m_arceaux),
    "entrecroises": (u"Arceaux entrecroisés", m_entrecroises), "ogives": (u"Ogives", m_ogives), "anneaux": (u"Anneaux", m_anneaux),
    "entrelaces": (u"Anneaux entrelacés", m_entrelaces), "volutes_c": (u"Volutes en C", m_volutes_c), "volutes_s": (u"Volutes en S", m_volutes_s),
    "coeurs": (u"Cœurs", m_coeurs), "losanges": (u"Losanges", m_losanges), "lyres": (u"Lyres", m_lyres),
}
FRISES = ["", "anneaux", "entrelaces", "volutes_c", "volutes_s", "coeurs", "losanges", "arceaux"]
BARREAUDAGES = ["droits", "courts", "ondules", "torsades", "arceaux", "entrecroises", "ogives", "volutes_c", "volutes_s", "coeurs", "losanges",
                "lyres"]

# clé, nom, (frise haute, sa hauteur), barreaudage, (frise basse, sa hauteur), pas de la frise haute, du barreaudage, de la frise basse
RYTHMES = [("repete", u"Répété, un module après l'autre"), ("intercale", u"Répété, un barreau entre deux modules"),
           ("centre", u"Un seul au milieu, barreaux de part et d'autre")]
DROITS = ("droits", "courts", "ondules", "torsades", "arceaux", "entrecroises", "ogives")          # des barreaux : jamais plus écartés que demandé

MODELES = [
    ("simple", u"Barreaux droits", ("", 0), "droits", ("", 0), .11),
    ("pointes", u"Barreaux courts à pointes", ("", 0), "courts", ("", 0), .115),
    ("arceaux", u"Arceaux", ("", 0), "arceaux", ("", 0), .115),
    ("entrecroises", u"Arceaux entrecroisés", ("", 0), "entrecroises", ("", 0), .115),
    ("ogives", u"Ogives", ("", 0), "ogives", ("", 0), .115),
    ("anneaux_frise", u"Frise d'anneaux", ("anneaux", .115), "droits", ("", 0), .115),
    ("entrelacs", u"Anneaux entrelacés", ("", 0), "droits", ("entrelaces", .16), .115),
    ("volutes_c", u"Frise de volutes en C", ("volutes_c", .20), "droits", ("", 0), .115),
    ("volutes_s", u"Frises de volutes en S", ("volutes_s", .15), "droits", ("volutes_s", .15), .115),
    ("coeurs", u"Cœurs", ("", 0), "droits", ("coeurs", .20), .115),
    ("ondules", u"Barreaux ondulés", ("anneaux", .10), "ondules", ("", 0), .10),
    ("torsades", u"Barreaux torsadés", ("", 0), "torsades", ("", 0), .22),
    ("losanges", u"Losanges", ("", 0), "losanges", ("", 0), .135),
    ("lyres", u"Lyres", ("", 0), "lyres", ("", 0), .22),
]
NOMS = dict((m[0], m[1]) for m in MODELES)
PAS_FRISE = {"anneaux": 1.0, "entrelaces": 0.72, "volutes_c": 1.12, "volutes_s": 0.46, "coeurs": 1.15, "losanges": 0.75, "arceaux": 0.8}


def reglages(cle, **k):
    """Réglages d'un modèle : hauteur entre le dessous de la traverse basse et le dessus de la traverse haute ; tout en mètres."""
    for m in MODELES:
        if m[0] == cle:
            r = {"modele": cle, "hauteur": 0.86, "haut": m[2][0], "h_haut": m[2][1] or 0.12, "milieu": m[3], "bas": m[4][0],
                 "h_bas": m[4][1] or 0.12, "pas": m[5], "f": "carre", "w": 0.014, "e": 0.014, "wv": 0.008, "ev": 0.016, "traverse": 0.010,
                 "traverse_e": 0.030, "miroir": 1, "courbes": None, "rythme": "repete", "rives": 0, "pas_droits": 0.115}
            r.update(k)
            return r
    raise ValueError(u"modèle inconnu : %s" % cle)


def bandes(r):
    """[(nom de la bande, motif, bas, hauteur, pas visé)] du bas vers le haut, et les hauteurs des traverses."""
    t, H = r["traverse"], r["hauteur"]
    hb = min(r["h_bas"], 0.45 * H) if r["bas"] else 0.0
    hh = min(r["h_haut"], 0.45 * H) if r["haut"] else 0.0
    z, out, tr = t, [], [t / 2.0]
    if hb:
        out.append(("bas", r["bas"], z, hb, PAS_FRISE[r["bas"]] * hb))
        tr.append(z + hb + t / 2.0)
        z += hb + t
    zh = H - t - (hh + t if hh else 0.0)
    out.append(("milieu", r["milieu"], z, zh - z, r["pas"]))
    if hh:
        tr.append(zh + t / 2.0)
        out.append(("haut", r["haut"], zh + t, hh, PAS_FRISE[r["haut"]] * hh))
    tr.append(H - t / 2.0)
    return out, tr


class Travee(object):
    """fers, ornements : la travée entière, de x = 0 à longueur ; modules : {bande: (nombre, pas retenu)}."""
    def __init__(self, longueur, hauteur):
        self.longueur, self.hauteur, self.fers, self.ornements, self.modules, self.messages = longueur, hauteur, [], [], {}, []


def travee(r, longueur):
    """La travée entre deux poteaux, de x = 0 à longueur. « rives » : un fer à chaque bout, quand il n'y a pas de poteau."""
    t = Travee(longueur, r["hauteur"])
    ban, trav = bandes(r)
    for z in trav:
        t.fers.append(fer([(0, z), (longueur, z)], r["traverse"], r["traverse_e"], "plat", traverse=1))
    for nom, motif, z0, H, pas in ban:
        libre = nom == "milieu" and bool(r.get("courbes"))
        rythme = r["rythme"] if nom == "milieu" and (libre or motif not in DROITS) else "repete"
        cote = (longueur - min(pas, longueur)) / 2.0
        if rythme == "centre" and cote > 0.02:
            for x in (0.0, longueur - cote):
                n = max(1, int(math.ceil(cote / r["pas_droits"] - 0.02)))
                _repeter(t, r, "droits", z0, H, x, cote, n, False, "repete")
            t.fers += [dict(_b(x, z0, z0 + H, r)) for x in (cote, longueur - cote)]
            _repeter(t, r, motif, z0, H, cote, longueur - 2 * cote, 1, libre, "repete")
            t.modules[nom] = (1, longueur - 2 * cote)
            continue
        n = max(1, int(round(longueur / pas)))
        if motif in DROITS and not libre:
            n = max(1, int(math.ceil(longueur / pas - 0.02)))        # jamais plus ouvert que le pas demandé
        t.modules[nom] = (n, longueur / n)
        _repeter(t, r, motif, z0, H, 0.0, longueur, n, libre, rythme)
    if r["rives"]:
        t.fers += [_b(x, 0.0, r["hauteur"], r) for x in (r["w"] / 2.0, longueur - r["w"] / 2.0)]
    vus, seuls = set(), []                   # deux modules en miroir dessinent chacun le fer de leur jonction : un seul reste
    for f in t.fers:
        b = sorted([tuple(round(c, 4) + 0.0 for c in f["p"][0]), tuple(round(c, 4) + 0.0 for c in f["p"][-1])])
        cle = (tuple(b), len(f["p"]), round(sum(p[0] for p in f["p"]) / len(f["p"]), 4), round(sum(p[1] for p in f["p"]) / len(f["p"]), 4))
        if cle not in vus:
            vus.add(cle)
            seuls.append(f)
    t.fers = seuls
    return t


def _repeter(t, r, motif, z0, H, x0, longueur, n, libre, rythme):
    """n modules côte à côte dans la case qui part de x0. Le fer de rive du premier est le poteau, ou le barreau d'avant."""
    L, x1 = longueur / n, x0 + longueur
    for i in range(-1, n + 1):
        f, o = libre_module(r["courbes"], L, H, r) if libre else MOTIFS[motif][1](L, H, r)
        retourne = bool(r["miroir"]) and i % 2 == 1 and (motif in ("volutes_s",) or libre)
        if rythme == "intercale" and 0 < i < n and not any(abs(x["p"][0][0]) < 1e-9 and abs(x["p"][-1][0]) < 1e-9 and abs(x["p"][-1][1] - x["p"][0][1]) > 0.9 * H
                                                           for x in f):
            t.fers.append(_b(x0 + i * L, z0, z0 + H, r))
        for x in f:
            p = [((L - a if retourne else a) + i * L + x0, b + z0) for a, b in x["p"]]
            if x.get("large") or libre:
                if not 0 <= i < n and libre:
                    continue
                if x.get("ferme") and x0 - 1e-9 <= min(a for a, _b_ in p) and max(a for a, _b_ in p) <= x1 + 1e-9:
                    t.fers.append(dict(x, p=p))
                    continue
                for q in couper(p + p[:1] if x.get("ferme") else p, x0, x1):
                    t.fers.append(dict(x, p=q, ferme=0))
                continue
            if not 0 <= i < n:
                continue             # seuls les arcs larges d'un module voisin débordent dans la travée
            if abs(x["p"][0][0]) < 1e-9 and abs(x["p"][-1][0]) < 1e-9 and i == 0:
                continue
            t.fers.append(dict(x, p=p))
        for x in o if 0 <= i < n else []:
            xx = (L - x["x"] if retourne else x["x"]) + i * L + x0
            t.ornements.append(dict(x, x=xx, z=x["z"] + z0))


def subdiviser(t, pas=0.03):
    """Longs fers couchés coupés en morceaux, pour qu'ils se cintrent avec la courbe. Rend la travée."""
    for f in t.fers:
        p = f["p"] + ([f["p"][0]] if f.get("ferme") else [])
        q = [p[0]]
        for a, b in zip(p, p[1:]):
            k = max(1, int(math.ceil(abs(b[0] - a[0]) / pas)))
            q += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
        f["p"] = q[:-1] if f.get("ferme") else q
    return t


def couper(p, x0, x1):
    """Morceaux d'une ligne entre deux verticales : un arceau large ne dépasse pas les poteaux."""
    out, q = [], []
    for a, b in zip(p, p[1:]):
        if q == [] and x0 - 1e-9 <= a[0] <= x1 + 1e-9:
            q = [a]
        for X in sorted((x0, x1), key=lambda X: abs(X - a[0])):
            if (a[0] - X) * (b[0] - X) < -1e-15:
                s = (X - a[0]) / (b[0] - a[0])
                c = (X, a[1] + s * (b[1] - a[1]))
                if q:
                    out.append(q + [c])
                    q = []
                else:
                    q = [c]
        if q and x0 - 1e-9 <= b[0] <= x1 + 1e-9:
            q.append(b)
        elif q:
            out.append(q)            # sorti juste sur la verticale : le morceau s'arrête là, il n'est pas perdu
            q = []
    if len(q) > 1:
        out.append(q)
    return [m for m in out if sum(math.hypot(v[0] - u[0], v[1] - u[1]) for u, v in zip(m, m[1:])) > 0.004]


def libre_module(courbes, L, H, r):
    """« Mes courbes » : {"l": largeur, "h": hauteur du dessin, "p": [[(x, z)…]…]} mis à la case ; étiré, puisque c'est un dessin libre."""
    kx, kz = L / courbes["l"], H / courbes["h"]
    f = r["f"]
    out = []
    for p in courbes["p"]:
        boucle = len(p) > 3 and math.hypot(p[0][0] - p[-1][0], p[0][1] - p[-1][1]) < 1e-6
        out.append(fer([(x * kx, z * kz) for x, z in (p[:-1] if boucle else p)], r["w"], r["e"] if f == "plat" else r["w"], f, ferme=int(boucle)))
    return out, []


# ----------------------------------------------------------------------------
# Vides : la plus grande sphère qui passe entre les fers
# ----------------------------------------------------------------------------
def _segments(t, pente=0.0):
    out = []
    for f in t.fers:
        p = f["p"] + ([f["p"][0]] if f.get("ferme") else [])
        if len(p) > 60:            # une volute au double du pas s'écarte de moins de 0,2 mm : la mesure va deux fois plus vite
            p = p[::2] + ([p[-1]] if len(p) % 2 == 0 else [])
        for a, b in zip(p, p[1:]):
            out.append((a[0], a[1] + pente * a[0], b[0], b[1] + pente * b[0], f["w"] / 2.0))
    for o in t.ornements:      # une pointe ne compte que pour son fil : elle s'amincit
        z, pointe = o["z"] + pente * o["x"], o["k"] == "pointe"
        out.append((o["x"], z, o["x"], z + (o["h"] if pointe else 0.0), 0.2 * o["w"] if pointe else min(o["w"], o["h"]) / 2.0))
    H, L = t.hauteur, t.longueur
    return out + [(0.0, 0.0, 0.0, H, 0.0), (L, pente * L, L, H + pente * L, 0.0)]      # les deux poteaux, comptés sans épaisseur


def _distances(segs, x, z):
    out = []
    for s in segs:
        ax, az, bx, bz, w = s
        ux, uz = bx - ax, bz - az
        L = ux * ux + uz * uz
        k = 0.0 if L < 1e-18 else ((x - ax) * ux + (z - az) * uz) / L
        k = 0.0 if k < 0 else 1.0 if k > 1 else k
        dx, dz = x - ax - k * ux, z - az - k * uz
        out.append((math.sqrt(dx * dx + dz * dz) - w, s))
    return out


def plus_grand_vide(t, z0=0.0, z1=None, pente=0.0, precision=0.0004):
    """(diamètre, x, z) du plus grand cercle libre dont le centre est entre les hauteurs z0 et z1, comptées depuis le bas de la travée.
    Case par case : une case dont même le meilleur point ne peut battre le record est écartée, les autres sont coupées en quatre."""
    z1 = t.hauteur if z1 is None else z1
    c = natif.moteur("Calcul", 1)              # plugin/Calcul.cs : le même calcul, cent fois plus vite
    if c is not None:
        return tuple(natif.liste(c.PlusGrandVide(natif.reels([q for s in _segments(t, pente) for q in s]), t.longueur, z0, z1, pente, precision)))
    nx, nz = max(1, int(math.ceil(t.longueur / 0.06))), max(1, int(math.ceil((z1 - z0) / 0.06)))
    lx, lz = t.longueur / nx / 2.0, (z1 - z0) / nz / 2.0
    record, tas, tous = [0.0, 0.0, 0.0], [], _segments(t, pente)

    def voir(x, z, a, b, segs):
        D = _distances(segs, x, z + pente * x)
        d = min(D)[0]
        if d > record[0]:
            record[:] = [d, x, z]
        diag = math.hypot(a, b + abs(pente) * a)
        if d + diag > record[0] + precision:
            heapq.heappush(tas, (-d - diag, x, z, a, b, [s for e, s in D if e <= d + 2 * diag]))
    for i in range(nx):
        for j in range(nz):
            voir((2 * i + 1) * lx, z0 + (2 * j + 1) * lz, lx, lz, tous)
    while tas and -tas[0][0] > record[0] + precision:
        _b_, x, z, a, b, segs = heapq.heappop(tas)
        for sx in (-0.5, 0.5):
            for sz in (-0.5, 0.5):
                voir(x + sx * a, z + sz * b, a / 2.0, b / 2.0, segs)
    return 2 * record[0], record[1], record[2]


# ----------------------------------------------------------------------------
# Volumes
# ----------------------------------------------------------------------------
def _balayer(f, finesse):
    """Fer balayé dans le plan de la grille, d'onglet aux angles, bouts fermés."""
    p, ferme = f["p"], f.get("ferme")
    n = len(p)
    if n > 6 and finesse != "complet":
        k = 2 if finesse == "intermediaire" else 3
        p = [q for i, q in enumerate(p) if i % k == 0 or (i == n - 1 and not ferme)]
        n = len(p)
    rond = f["f"] == "rond"
    if f["vrille"]:
        k = max(4, int(f["vrille"] * {"silhouette": 6, "intermediaire": 10, "complet": 16}[finesse]))
        (xa, za), (xb, zb) = p[0], p[-1]
        p = [(xa + (xb - xa) * i / float(k + 2), za + (zb - za) * i / float(k + 2)) for i in range(k + 3)]
        n = len(p)
    cotes = 8 if rond else 4
    S, F = [], []
    long_ = [0.0]
    for a, b in zip(p, p[1:]):
        long_.append(long_[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    for i in range(n):
        a = p[(i - 1) % n] if ferme or i else p[0]
        b = p[(i + 1) % n] if ferme or i < n - 1 else p[-1]
        u = lambda v, w: ((w[0] - v[0]) / (math.hypot(w[0] - v[0], w[1] - v[1]) or 1.0), (w[1] - v[1]) / (math.hypot(w[0] - v[0], w[1] - v[1]) or 1.0))
        t0 = u(a, p[i]) if a != p[i] else u(p[i], b)
        t1 = u(p[i], b) if b != p[i] else t0
        tx, tz = t0[0] + t1[0], t0[1] + t1[1]
        L = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / L, tx / L
        onglet = 1.0 / max(0.5, L / 2.0)
        s = long_[i] / (long_[-1] or 1.0)
        g = 1.0
        if f["bouts"]:
            g = 1.0 - f["bouts"] * abs(2 * s - 1) ** 3
        if f.get("fin"):
            g = 1.0 - 0.35 * s ** 3
        w, e = f["w"] / 2.0 * onglet * g, f["e"] / 2.0
        q = [(math.cos(2 * PI * j / 8.0), math.sin(2 * PI * j / 8.0)) for j in range(8)] if rond else [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        if f["vrille"]:
            m = min(1.0, max(0.0, (s - 0.14) / 0.72))
            c, d = math.cos(2 * PI * f["vrille"] * m), math.sin(2 * PI * f["vrille"] * m)
            q = [(x * c - y * d, x * d + y * c) for x, y in q]
        S += [(p[i][0] + nx * x * w, y * e, p[i][1] + nz * x * w) for x, y in q]
    for i in range(n if ferme else n - 1):
        for j in range(cotes):
            k, i2 = (j + 1) % cotes, (i + 1) % n
            F.append((i * cotes + j, i * cotes + k, i2 * cotes + k, i2 * cotes + j))
    if not ferme:
        for i, inv in ((0, 1), (n - 1, 0)):
            b = i * cotes
            g = [(b, b + 1, b + 2, b + 3)] if cotes == 4 else [(b, b + 1, b + 2, b + 3), (b, b + 3, b + 4, b + 7), (b + 4, b + 5, b + 6, b + 7)]
            F += [tuple(reversed(x)) if inv else x for x in g]
    if T.volume(S, F) < 0:
        F = [tuple(reversed(x)) for x in F]
    return S, F


def _ornement(o, finesse):
    if o["k"] == "collier":
        a, b, c = o["w"] / 2.0, o["e"] / 2.0, o["h"] / 2.0
        S = [(o["x"] + sx * a, sy * b, o["z"] + sz * c) for sz in (-1, 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return S, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if o["k"] == "boule":
        es, z = [T.element("perle", o["h"], o["w"], 0.45 * o["w"])], o["z"] - o["h"] / 2.0
    else:                       # pointe en feuille : bague, renflement, pointe
        es = [T.element("bague", 0.16 * o["h"], o["w"]), T.element("quart", 0.22 * o["h"], 0.6 * o["w"], o["w"], ret=0), T.element("pointe", 0.62 * o["h"], o["w"])]
        z = o["z"]
    S, F = T.mailler(T.piece(es, None, "silhouette" if finesse != "complet" else "intermediaire"), "silhouette")[0]
    return [(x + o["x"], y, h + z) for x, y, h in S], F


def mailler(t, finesse="complet"):
    return [_balayer(f, finesse) for f in t.fers] + [_ornement(o, finesse) for o in t.ornements]
