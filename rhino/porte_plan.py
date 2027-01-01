# -*- coding: utf-8 -*-
"""Porte dans un mur : réglages, pièces, jeux, sens d'ouverture et largeur de passage. Python pur, sans Rhino.

Repère du bloc : x le long du mur, y vers la face où l'on a cliqué (« la face »), z vers le haut, z = 0 au pied du mur. La menuiserie occupe
y = 0 (côté de la face) à y = -profondeur. Tout sens se lit debout devant la face : la gauche est donc du côté des x positifs.

Les pièces, du mur vers le vantail (noms du métier) :
  huisserie ou bâti   le cadre fixe, deux montants et une traverse haute ; il ne passe pas au sol
  feuillure           le creux du bâti où le vantail vient se loger, épaisseur comprise
  battue              ce qui arrête le vantail au fond de la feuillure
  chambranle          l'encadrement plat ou mouluré qui cache le joint entre le bâti et le mur
  ébrasement          l'habillage de l'épaisseur du mur, quand le bâti ne la couvre pas
  paumelles           les charnières ; leur axe est en saillie, du côté où la porte s'ouvre
  seuil               la pièce du sol d'une porte d'entrée

Chaque pièce est un dictionnaire : role, genre, vantail (None si elle est fixe), et selon le genre
  plaque     contour, trous, a0, a1, axe    un contour tendu de a0 à a1 le long de l'axe ; contour en (x, z) pour y, (x, y) pour z, (y, z) pour x
  barre      rives                          quatre lignes de points qui se correspondent (fenetre_baie)
  tournee    profil [(rayon, y)], centre    pièce ronde d'axe y
  bloc       boite (x0, y0, z0, x1, y1, z1) place d'un bloc du dessin
Un vantail bouge d'un bloc : ("pivote", (x, y), angle signé en radians) ou ("glisse", dx)."""
from __future__ import division, print_function, absolute_import
import bisect
import math
import fenetre_contour as C
import fenetre_formes as F
import fenetre_plan as W
import fenetre_baie as B
import fenetre_mur as M

VERSION = "1"
Refus = W.Refus
TYPES = [("battante", u"Battante"), ("double", u"Battante à deux vantaux"), ("applique", u"Coulissante en applique"), ("galandage", u"Coulissante à galandage"),
         ("passage", u"Passage libre")]
BATTANTES, COULISSANTES = ("battante", "double"), ("applique", "galandage")
USAGES = [("interieur", u"Intérieure"), ("entree", u"D'entrée")]
FORMES = [("rectangle", u"Droite"), ("cintre", u"Plein cintre"), ("anse", u"Anse de panier")]
MAINS = [("gauche", u"À gauche"), ("droite", u"À droite")]
MOUVEMENTS = [("pousse", u"On la pousse"), ("tire", u"On la tire")]
RAILS = [("devant", u"Du côté de la face"), ("derriere", u"De l'autre côté")]
PLACES = [("auto", u"Au nu du côté où elle s'ouvre"), ("face", u"Au nu de la face"), ("axe", u"Au milieu du mur"), ("dos", u"Au nu de l'autre face"), ("libre", u"Retrait réglé")]
LATERAUX = [("aucun", u"Aucun"), ("gauche", u"À gauche"), ("droite", u"À droite"), ("deux", u"Des deux côtés")]
CHAMBRANLES = [("deux", u"Sur les deux faces"), ("face", u"Sur la face"), ("dos", u"Sur l'autre face"), ("aucun", u"Aucun")]
DECORS = [("plan", u"Plan"), ("panneaux", u"À panneaux"), ("vitre", u"Vitré"), ("mivitre", u"Mi-vitré"), ("persienne", u"Persienné"), ("bloc", u"Bloc du dessin")]
REPARTITIONS = [("serrure", u"Traverse à hauteur de serrure"), ("egale", u"Égale")]
POIGNEES = [("bequille", u"Béquille"), ("bouton", u"Bouton"), ("tirage", u"Barre de tirage"), ("cuvette", u"Cuvette"), ("aucune", u"Aucune"), ("bloc", u"Bloc du dessin")]
# Largeurs de vantail courantes (usage du commerce, pas une règle) : code, largeur, hauteur, second vantail
TAILLES = [("63", 0.63, 2.04, 0), ("73", 0.73, 2.04, 0), ("83", 0.83, 2.04, 0), ("93", 0.93, 2.04, 0)]
LIBRE = "libre"

# Quincaillerie et menuiserie : cotes d'usage (m)
AXE = 0.007             # l'axe des paumelles devant le vantail ; c'est aussi leur rayon
HAUT_PAUMELLE = 0.10
ENTRAXE = 0.060         # de la rive du vantail à l'axe de la poignée
JEU_MILIEU = 0.003
FOND = 0.002            # entre le vantail fermé et la battue
RETRAIT_BATTUE = 0.004
PROFIL = 0.07           # profondeur du bâti quand il ne couvre pas tout le mur
MUR_COUVERT = 0.20      # jusqu'à cette épaisseur, l'huisserie fait celle du mur
MONTANT, TRAVERSE, BASSE, INTER = 0.11, 0.11, 0.20, 0.09
PETIT_BOIS, MOULURE = 0.028, 0.020
RECOUVRE = 0.035        # une coulissante en applique déborde du passage de chaque côté
RESTE = 0.018           # ce qu'un vantail à galandage fermé laisse dans la cloison
JEU_CAISSON, JOUE = 0.010, 0.018
SEUIL = 0.020
BATTEMENT = (0.030, 0.008)
MINI_VANTAIL, MINI_HAUT = 0.35, 0.90

DEFAUTS = {"type": "battante", "usage": "interieur", "forme": "rectangle", "contour": "", "taille": "83", "vantail": 0.83, "h_vantail": 2.04, "egaux": True, "semi": 0.43,
           "l": 0.0, "h": 0.0, "main": "gauche", "mouvement": "pousse", "rail": "devant", "angle": 0.0, "ouvre2": False, "course": 0.0,
           "imposte": 0.0, "lateral": "aucun", "l_lateral": 0.35,
           "mur": 0.10, "guide": "", "place": "auto", "retrait": 0.0, "profondeur": 0.0, "bati": 0.045, "feuillure": 0.015, "ep": 0.040, "jeu": 0.003, "jeu_bas": 0.008,
           "chambranle": "deux", "ch_largeur": 0.07, "ch_saillie": 0.015, "ebrasement": True, "seuil": False, "paumelles": 3, "cache": True,
           "decor": "plan", "rangs": 2, "colonnes": 1, "repartition": "serrure", "bloc_vantail": "", "poignee": "bequille", "h_poignee": 1.05, "bloc_poignee": "", "plan2d": True, "local": "",
           "mat_bati": "blanc", "mat_vantail": "blanc", "mat_chambranle": "", "mat_vitrage": "clair", "mat_quincaillerie": "metal"}
# ce que change le passage d'un usage à l'autre
USAGE = {"interieur": {"ep": 0.040, "jeu_bas": 0.008, "seuil": False, "bati": 0.045}, "entree": {"ep": 0.056, "jeu_bas": 0.005, "seuil": True, "bati": 0.060}}


def _signe(main):
    """+1 : côté des x positifs, à gauche quand on regarde la face."""
    return 1 if main == "gauche" else -1


def jeu(reg):
    """Jeu sur les rives : celui demandé, ou ce qu'il faut au coin du vantail le moins large pour tourner sans frotter."""
    if reg["type"] not in BATTANTES:
        return reg["jeu"]
    w = reg["vantail"] if reg["type"] == "battante" or reg["egaux"] else min(reg["vantail"], reg["semi"])
    return max(reg["jeu"], (AXE + reg["ep"]) ** 2 / (2 * max(w, 0.1)) + 7e-4)


def _autour(reg):
    """Largeur de la baie moins celle du vantail (ou du passage)."""
    a = 2 * reg["bati"]
    n = {"aucun": 0, "deux": 2}.get(reg["lateral"], 1) if reg["type"] in BATTANTES else 0
    a += n * (reg["l_lateral"] + reg["bati"])
    if reg["type"] in BATTANTES:
        return a + 2 * jeu(reg)
    return a - {"applique": 2 * RECOUVRE, "galandage": RESTE, "passage": 0.0}[reg["type"]]


def _dessus(reg):
    """Hauteur de la baie moins celle du vantail."""
    t, b = reg["type"], reg["bati"]
    bas = reg["jeu_bas"] + (SEUIL if reg["seuil"] else 0.0)
    if t in BATTANTES:
        return bas + jeu(reg) + b + reg["imposte"]
    return {"applique": bas + b - RECOUVRE, "galandage": bas + b - _prise(reg), "passage": b}[t]


def _prise(reg):
    return 0.45 * reg["bati"]                 # ce qu'un vantail à galandage monte dans la traverse haute


def normaliser(v, matieres=None, change=""):
    """Réglages complets et cohérents. change : le réglage qu'on vient de toucher ; matieres : {réglage: [codes permis]}."""
    import gdl_teintes
    r = dict((c, v.get(c, d)) for c, d in DEFAUTS.items())
    if change == "usage" and r["usage"] in USAGE:
        r.update(USAGE[r["usage"]])
    for c, L in (("type", TYPES), ("usage", USAGES), ("main", MAINS), ("mouvement", MOUVEMENTS), ("rail", RAILS), ("place", PLACES), ("lateral", LATERAUX), ("chambranle", CHAMBRANLES),
                 ("decor", DECORS), ("repartition", REPARTITIONS), ("poignee", POIGNEES)):
        if r[c] not in [q[0] for q in L]:
            r[c] = DEFAUTS[c]
    courbe = r["forme"] == M.COURBE and bool(r["contour"])
    if not courbe and (r["forme"] not in [q[0] for q in FORMES] or r["type"] == "galandage"):
        r["forme"] = "rectangle"
    for c, lo, hi in (("vantail", 0.30, 3.0), ("h_vantail", 0.60, 6.0), ("semi", 0.20, 2.0), ("angle", 0.0, 180.0), ("course", 0.0, 100.0), ("imposte", 0.0, 3.0), ("l_lateral", 0.15, 2.0),
                      ("mur", 0.03, 3.0), ("retrait", 0.0, 2.0), ("profondeur", 0.0, 1.0), ("bati", 0.030, 0.15), ("feuillure", 0.008, 0.030), ("ep", 0.020, 0.10), ("jeu", 0.001, 0.010), ("jeu_bas", 0.0, 0.05),
                      ("ch_largeur", 0.03, 0.30), ("ch_saillie", 0.005, 0.06), ("h_poignee", 0.50, 1.60), ("l", 0.0, 20.0), ("h", 0.0, 10.0)):
        r[c] = min(max(float(r[c] or 0.0), lo), hi)
    for c, lo, hi in (("paumelles", 2, 5), ("rangs", 1, 8), ("colonnes", 1, 6)):
        r[c] = min(max(int(r[c]), lo), hi)
    for c in ("egaux", "ouvre2", "ebrasement", "seuil", "cache", "plan2d"):
        r[c] = bool(r[c])
    r["feuillure"] = min(r["feuillure"], r["bati"] - 0.012)
    if r["type"] not in BATTANTES:
        r["imposte"], r["lateral"] = 0.0, "aucun"
        r["seuil"] = False
    elif 0 < r["imposte"] < r["bati"] + 0.10:            # l'imposte comprend sa traverse
        r["imposte"] = r["bati"] + 0.10
    t = dict((q[0], q[1:]) for q in TAILLES)
    if change == "taille" and r["taille"] in t and not courbe:
        r["vantail"], r["h_vantail"] = t[r["taille"]][:2]
    if courbe:                                            # la courbe commande : le vantail prend ce que le bâti laisse
        b = C.boite(C.decoder(r["contour"]))
        r["l"], r["h"] = b[2] - b[0], b[3] - b[1]
        for _i in range(6):
            w = r["l"] - _autour(r)
            if r["type"] == "double":
                w = (w - JEU_MILIEU) / 2 if r["egaux"] else w - JEU_MILIEU - r["semi"]
            r["vantail"] = max(w, 0.05)
        r["h_vantail"] = r["h"] - _dessus(r)
    else:
        r["contour"] = ""
        r["l"] = r["vantail"] + _autour(r) + (JEU_MILIEU + (r["vantail"] if r["egaux"] else r["semi"]) if r["type"] == "double" else 0.0)
        r["h"] = r["h_vantail"] + _dessus(r)
    r["taille"] = next((q[0] for q in TAILLES if not courbe and abs(q[1] - r["vantail"]) < 1e-4 and abs(q[2] - r["h_vantail"]) < 1e-4), LIBRE)
    for c, L in (matieres or {}).items():
        if r[c] not in L and gdl_teintes.lire(r[c]) is None:
            r[c] = DEFAUTS[c]
    return dict((c, round(x, 6) if isinstance(x, float) else x) for c, x in r.items())


# ----------------------------------------------------------------------------
# Contours
# ----------------------------------------------------------------------------
def rect(x0, y0, x1, y1):
    x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [C.segment(a, b) for a, b in zip(P, P[1:] + P[:1])]


def polygone(P):
    return C.orienter([C.segment(a, b) for a, b in zip(P, P[1:] + P[:1])])


def rond(x, y, r):
    return [C.arc(x, y, r, a, a + 90.0) for a in (0.0, 90.0, 180.0, 270.0)]


def arrondi(x0, y0, x1, y1, r):
    return C.deplacer(F.rectangle_arrondi(x1 - x0, y1 - y0, r), (x0 + x1) / 2, y0)


def rentrer(b, d, pose=False):
    """Le contour b rentré de d, ses côtés appariés aux siens ; pose : son bas ne bouge pas."""
    return B.contour(B.ecarter(b, 0.0, moins=d, pose=pose)) if d else b


def couper(b, axe, val, cote, quoi=u"la porte"):
    L = C.couper([b], axe, val, cote)
    if len(L) != 1:
        raise Refus(u"cette courbe se resserre trop pour %s." % quoi)
    return _souder(B.decouper(C.orienter(B._droits(L[0]))))


def _souder(b):
    """Réunit deux côtés courbes qui se suivent sans angle : une coupe peut laisser un bout d'arc de quelques millimètres, qu'aucun onglet ne supporte."""
    out = []
    for c in b:
        if out and not c.droit and not out[-1].droit and sum(x * y for x, y in zip(out[-1].tan[-1], c.tan[0])) > 0.9995:
            a = out.pop()
            c = C.Cote(list(a.pts) + list(c.pts)[1:], list(a.tan) + list(c.tan)[1:], False, None)
        out.append(c)
    return out


def entre(b, x0=None, x1=None, z0=None, z1=None, quoi=u"la porte"):
    for axe, v, cote in ((0, x0, 1), (0, x1, -1), (1, z0, 1), (1, z1, -1)):
        if v is not None:
            b = couper(b, axe, v, cote, quoi)
    return b


def haut_en(b, x):
    """Hauteur du contour b à l'abscisse x, ou None."""
    S = C.sections(C.points(b), 0, x)
    return S[-1] if S else None


def est_droit(b):
    """Vrai pour un rectangle."""
    return len(b) == 4 and all(c.droit and (abs(c.tan[0][0]) < 1e-6 or abs(c.tan[0][1]) < 1e-6) for c in b)


# ----------------------------------------------------------------------------
# Pièces
# ----------------------------------------------------------------------------
class Atelier(object):
    """Range les pièces à mesure qu'on les fait."""

    def __init__(self):
        self.pieces, self.vantail = [], None

    def _ajouter(self, role, genre, **k):
        self.pieces.append(dict(k, role=role, genre=genre, vantail=self.vantail))

    def plaque(self, role, contour, a0, a1, axe="y", trous=(), fil=None):
        """fil : « v » ou « h », la direction du bois dans une pièce vue de face ; déduite de ses proportions."""
        contour = C.orienter(contour)
        x0, y0, x1, y1 = C.boite(contour)
        a0, a1 = min(a0, a1), max(a0, a1)
        if a1 - a0 < 1e-5 or x1 - x0 < 1e-5 or y1 - y0 < 1e-5:
            return
        ligne = None
        if axe == "y":
            debout = fil == "v" or fil is None and y1 - y0 >= x1 - x0
            m, x, z = (a0 + a1) / 2, (x0 + x1) / 2, (y0 + y1) / 2
            ligne = [(x, m, y0), (x, m, y1)] if debout else [(x0, m, z), (x1, m, z)]
        elif axe == "x":
            ligne = [(a0, (x0 + x1) / 2, (y0 + y1) / 2), (a1, (x0 + x1) / 2, (y0 + y1) / 2)]
        elif axe == "z":
            ligne = [((x0 + x1) / 2, (y0 + y1) / 2, a0), ((x0 + x1) / 2, (y0 + y1) / 2, a1)]
        self._ajouter(role, "plaque", contour=contour, trous=list(trous), a0=a0, a1=a1, axe=axe, fil=ligne)

    def boite(self, role, x0, x1, y0, y1, z0, z1, fil=None):
        self.plaque(role, rect(x0, z0, x1, z1), y0, y1, fil=fil)

    def barre(self, role, rives):
        self._ajouter(role, "barre", rives=rives, fil=rives[0])

    def tournee(self, role, x, z, profil):
        self._ajouter(role, "tournee", centre=(x, z), profil=profil, fil=None)

    def cadre(self, role, b, d0, d1, y0, y1, pose, garder=None):
        """Barres coupées d'onglet le long du contour b, entre d0 et d1 vers l'intérieur ; pose : rien sur son bas. garder : f(côté) -> vrai."""
        A, Z = [B.ecarter(b, 0.0, moins=d, pose=pose) for d in (d0, d1)]
        for c, p, q in zip(b, A, Z):
            if pose and B.base(b, c) or garder is not None and not garder(c):
                continue
            self.barre(role, [[(x, y, z) for x, z in L] for L, y in ((p, y0), (p, y1), (q, y1), (q, y0))])

    def moulure(self, role, b, large, ya, yb, leve=0.004):
        """Petit profil en pente autour d'un panneau ou d'un verre : au nu ya contre le cadre, au nu yb contre le panneau."""
        A, N, Z = [B.ecarter(b, 0.0, moins=d) if d else [list(c.pts) for c in b] for d in (0.0, leve, large)]
        for p, n, q in zip(A, N, Z):
            self.barre(role, [[(x, y, z) for x, z in L] for L, y in ((p, ya), (p, yb), (q, yb), (n, ya))])


def _vitrer(a, b, ym, ep, sens=1, epais=0.006):
    """Un verre au milieu de l'épaisseur et ses parcloses."""
    x0, z0, x1, z1 = C.boite(b)
    if min(x1 - x0, z1 - z0) < 2 * MOULURE + 0.02:
        raise Refus(u"un vitrage de %.0f x %.0f cm est trop petit : réduire le nombre de carreaux." % (100 * (x1 - x0), 100 * (z1 - z0)))
    a.plaque("vitrage", b, ym - epais / 2, ym + epais / 2)
    e = max(ep / 2 - 0.004, epais / 2 + 0.004)
    for s in (1, -1):
        a.moulure("parclose", b, 0.014, ym + s * e, ym + s * epais / 2)


def _petits_bois(a, b, n, m, ym, ep, epais):
    """Quadrillage de n rangs et m colonnes posé des deux côtés du verre."""
    x0, z0, x1, z1 = C.boite(b)
    g = rentrer(b, 0.014)
    u0, w0, u1, w1 = C.boite(g)
    l, h, p = (x1 - x0 - (m - 1) * PETIT_BOIS) / m, (z1 - z0 - (n - 1) * PETIT_BOIS) / n, PETIT_BOIS
    if min(l, h) < 0.05:
        raise Refus(u"des carreaux de %.0f x %.0f cm sont trop petits : réduire leur nombre." % (100 * l, 100 * h))
    X = [(x0 + (i + 1) * l + i * p, x0 + (i + 1) * (l + p)) for i in range(m - 1)]
    Z = [(z0 + (i + 1) * h + i * p, z0 + (i + 1) * (h + p)) for i in range(n - 1)]
    bornes = [u0] + [x for q in X for x in q] + [u1]
    e = max(ep / 2 - 0.006, epais / 2 + 0.003)
    for s in (1, -1):
        ya, yb = ym + s * epais / 2, ym + s * e
        for p0, p1 in X:
            for c in C.bande([g], 0, p0, p1):
                a.plaque("petit_bois", c, ya, yb, fil="v")
        for q0, q1 in Z:
            for p0, p1 in zip(bornes[::2], bornes[1::2]):
                for c in C.bande(C.bande([g], 1, q0, q1), 0, p0 if p0 > u0 else None, p1 if p1 < u1 else None):
                    a.plaque("petit_bois", c, ya, yb, fil="h")


def _hauteurs(z0, z1, n, rep, serrure, t):
    """Rangs d'un vantail à cadre, de bas en haut : [(bas, haut)], séparés par des traverses de hauteur t."""
    libre = z1 - z0 - (n - 1) * t
    if n > 1 and rep == "serrure" and z0 + 0.15 < serrure - t / 2 < z1 - 0.15 - (n - 2) * (t + 0.1):
        bas, reste = serrure - t / 2 - z0, libre - (serrure - t / 2 - z0)
        if n == 2:
            L = [bas, reste]
        elif n == 3:                         # soubassement, frise sous la serrure, grand panneau
            L = [bas - 0.20 - t + 0.0, 0.20, 0]
            if L[0] < 0.2:
                L = [bas, reste / 2, reste / 2]
            else:
                L[2] = libre - L[0] - L[1]
        else:
            k = max(1, int(round((n - 1) * bas / (bas + reste))))
            L = [(bas - (k - 1) * t) / k] * k + [0] * (n - k)
            L[k:] = [(libre - sum(L[:k])) / (n - k)] * (n - k)
    else:
        L = [libre / n] * n
    out, z = [], z0
    for h in L:
        if h < 0.06:
            raise Refus(u"%d rangs de panneaux ne tiennent pas dans ce vantail." % n)
        out.append((z, z + h))
        z += h + t
    return out


def _vantail(a, reg, b, y0, y1, k):
    """Le vantail de contour b, d'épaisseur y0 à y1. k : son rang."""
    a.vantail = k
    ya, yb = min(y0, y1), max(y0, y1)
    ym, ep, d = (ya + yb) / 2, yb - ya, reg["decor"]
    x0, z0, x1, z1 = C.boite(b)
    if d == "bloc" and reg["bloc_vantail"]:
        a._ajouter("vantail", "bloc", bloc="bloc_vantail", boite=(x0, ya, z0, x1, yb, z1), fil=None)
        return
    if d in ("plan", "bloc"):
        a.plaque("vantail", b, ya, yb, fil="v")
        return
    mont = min(MONTANT, 0.24 * (x1 - x0))
    champ = entre(rentrer(b, mont), z0=z0 + BASSE, quoi=u"un vantail à cadre")
    u0, w0, u1, w1 = C.boite(champ)
    if min(u1 - u0, w1 - w0) < 0.10:
        raise Refus(u"ce vantail est trop petit pour un décor à cadre : choisir un vantail plan.")
    if d == "mivitre":
        rangs = _hauteurs(w0, w1, 2, "serrure", reg["h_poignee"], INTER)
    elif d == "vitre":
        rangs = [(w0, w1)]
    else:
        rangs = _hauteurs(w0, w1, reg["rangs"], reg["repartition"], reg["h_poignee"], INTER)
    m = reg["colonnes"] if d in ("panneaux", "mivitre") else 1
    large = (u1 - u0 - (m - 1) * INTER) / m
    if large < 0.08:
        raise Refus(u"%d colonnes de panneaux ne tiennent pas dans ce vantail." % m)
    cases, droit = [], est_droit(b)
    for i, (p, q) in enumerate(rangs):
        verre = d == "vitre" or d == "mivitre" and i > 0
        n = 1 if verre else m
        for j in range(n):
            x = u0 + j * (large + INTER)
            c = entre(champ, x if j else None, x + large if j < n - 1 else None, p if i else None, q if i < len(rangs) - 1 else None, u"ces panneaux")
            cases.append((c, "verre" if verre else "lames" if d == "persienne" else "panneau"))
    if droit:                                    # montants filants, traverses entre eux, comme au tenon
        for p, q in ((x0, u0), (u1, x1)):
            a.boite("vantail", p, q, ya, yb, z0, z1, "v")
        for p, q in [(z0, w0)] + [(s[1], t[0]) for s, t in zip(rangs, rangs[1:])] + [(w1, z1)]:
            a.boite("vantail", u0, u1, ya, yb, p, q, "h")
        for i, (p, q) in enumerate(rangs):
            for j in range(m - 1 if not (d == "mivitre" and i) else 0):
                x = u0 + (j + 1) * large + j * INTER
                a.boite("vantail", x, x + INTER, ya, yb, p, q, "v")
    else:
        a.plaque("vantail", b, ya, yb, trous=[c for c, _g in cases], fil="v")
    for c, genre in cases:
        if genre == "verre":
            e = 0.024 if reg["usage"] == "entree" else 0.006
            e = min(e, ep - 0.014)
            _vitrer(a, c, ym, ep, epais=e)
            n, m2 = reg["rangs"], reg["colonnes"]
            if n * m2 > 1:
                _petits_bois(a, c, n, m2, ym, ep, e)
        elif genre == "panneau":
            _panneau(a, c, ym, ep)
        else:
            _lames(a, c, ym, ep)


def _panneau(a, c, ym, ep):
    """Panneau en feuillure : une table mince, son champ en relief et la moulure du cadre, sur les deux faces."""
    e = ep * 0.36
    a.plaque("panneau", c, ym - e / 2, ym + e / 2, fil="v")
    x0, z0, x1, z1 = C.boite(c)
    large = min(MOULURE, 0.2 * min(x1 - x0, z1 - z0))
    for s in (1, -1):
        a.moulure("moulure", c, large, ym + s * (ep / 2 - 0.002), ym + s * e / 2)
        if min(x1 - x0, z1 - z0) > 0.16:
            a.plaque("panneau", rentrer(c, large + 0.022), ym + s * e / 2, ym + s * (e / 2 + 0.25 * (ep - e) / 2 + 0.002), fil="v")


def _lames(a, c, ym, ep):
    """Lames inclinées à 45°, qui se recouvrent : on ne voit pas au travers."""
    P, (x0, z0, x1, z1) = C.points(c), C.boite(c)
    d, t = ep * 0.42, 0.010                   # demi-profondeur ; épaisseur verticale
    n = max(1, int((z1 - z0) / (1.7 * d)))
    pas = (z1 - z0 - 2 * d - t) / max(n - 1, 1)
    for i in range(n):
        z = z0 + i * pas
        S = [C.sections(P, 1, min(max(z + q, z0 + 1e-5), z1 - 1e-5)) for q in (0.0, 2 * d + t)]
        if any(len(s) < 2 for s in S):
            continue
        u, v = max(s[0] for s in S), min(s[-1] for s in S)
        if v - u > 0.03:
            a.plaque("lame", polygone([(ym - d, z), (ym + d, z + 2 * d), (ym + d, z + 2 * d + t), (ym - d, z + t)]), u, v, axe="x")


# ----------------------------------------------------------------------------
# Poignées
# ----------------------------------------------------------------------------
def _poignee(a, reg, x, s, faces, role="poignee"):
    """x : axe, s : sens de la paumelle vers la rive libre (la béquille regarde la paumelle) ; faces : [(y du parement, sens vers le dehors)]."""
    z, t = reg["h_poignee"], reg["poignee"]
    for y, e in faces:
        if t == "bequille":
            a.plaque(role, rond(x, z, 0.026), y, y + e * 0.008)
            r, n, loin, fin = 0.009, y + e * 0.008, y + e * 0.055, x - s * 0.130
            # de dessus : un col, un coude, la prise ; un seul méplat de 18 mm
            q = [C.arc(x - s * 0.007, loin - e * 0.016, 0.016, *_quart(s, e))]
            P, Q = q[0].pts[0], q[0].pts[-1]
            L = [C.segment((x + s * r, n), P)] + q + [C.segment(Q, (fin, loin)), C.segment((fin, loin), (fin, loin - e * 0.014)), C.segment((fin, loin - e * 0.014), (x - s * r, loin - e * 0.014)),
                                                    C.segment((x - s * r, loin - e * 0.014), (x - s * r, n)), C.segment((x - s * r, n), (x + s * r, n))]
            a.plaque(role, L, z - 0.009, z + 0.009, axe="z")
        elif t == "bouton":
            a.plaque(role, rond(x, z, 0.026), y, y + e * 0.008)
            a.tournee(role, x, z, [(r, y + e * (0.008 + h)) for r, h in ((0.0, 0.0), (0.010, 0.0), (0.010, 0.018), (0.020, 0.024), (0.0265, 0.034), (0.0265, 0.042), (0.020, 0.050), (0.008, 0.053), (0.0, 0.053))])
        elif t == "tirage":
            h = min(0.60, 0.3 * reg["h_vantail"])
            a.plaque(role, rond(x, y + e * 0.055, 0.0125), z - h / 2, z + h / 2, axe="z")
            for q in (z - h / 2 + 0.05, z + h / 2 - 0.05):
                a.plaque(role, rond(x, q, 0.008), y, y + e * 0.0425)
        elif t == "bloc" and reg["bloc_poignee"]:
            a._ajouter(role, "bloc", bloc="bloc_poignee", boite=(x - 0.06, min(y, y + e * 0.06), z - 0.06, x + 0.06, max(y, y + e * 0.06), z + 0.06), face=e, sens=s, fil=None)


def _quart(s, e):
    """Angles du quart de rond extérieur d'une béquille : de la rive libre vers le dehors."""
    return {(1, 1): (0.0, 90.0), (-1, 1): (180.0, 90.0), (1, -1): (0.0, -90.0), (-1, -1): (-180.0, -90.0)}[(s, e)]


CUVETTE = (0.045, 0.140)            # largeur, hauteur


def _cuvette(a, reg, x, ya, yb):
    """Cuvette traversante d'une coulissante : un bord à fleur et un fond au milieu. Rend le contour à évider dans le vantail."""
    z, (l, h), k = reg["h_poignee"], CUVETTE, a.vantail
    trou = arrondi(x - l / 2, z - h / 2, x + l / 2, z + h / 2, 0.45 * l)
    dedans = arrondi(x - l / 2 + 0.003, z - h / 2 + 0.003, x + l / 2 - 0.003, z + h / 2 - 0.003, 0.45 * l - 0.003)
    a.plaque("poignee", trou, ya - 0.001, yb + 0.001, trous=[dedans])
    m = (ya + yb) / 2
    a.plaque("poignee", dedans, m - 0.003, m + 0.003)
    a.vantail = k
    return trou


def _evider(a, k, trou):
    """Ouvre le vantail k au droit d'une cuvette : dans la pièce pleine qu'elle traverse."""
    P = C.points(trou)
    for p in a.pieces:
        if p["vantail"] == k and p["role"] == "vantail" and p["genre"] == "plaque" and p["axe"] == "y" and all(C.dedans(q, C.points(p["contour"])) for q in P) and \
                not any(C.dedans(q, C.points(t)) for t in p["trous"] for q in P):
            p["trous"] = p["trous"] + [trou]
            return True
    return False


# ----------------------------------------------------------------------------
# La porte
# ----------------------------------------------------------------------------
def _trace(reg, x0, x1):
    """(guide, y le plus bas de la face, y le plus haut de l'autre face) du mur sur la largeur de la baie ; 0 à la face, au milieu."""
    g = M.Guide(reg["guide"])
    if g.droit:
        return g, 0.0, -reg["mur"]
    E = []
    for i in range(41):
        s = x0 + (x1 - x0) * i / 40
        (_x, y), (_n, ny) = g.en(s)
        if ny < 0.35:
            raise Refus(u"le mur tourne trop sur la largeur de cette porte.")
        E.append((y, y - reg["mur"] * ny))
    return g, min(q[0] for q in E) - 0.002, max(q[1] for q in E) + 0.002         # les pièces courbes sont faites de cordes


def position(reg):
    """(retrait, profondeur) du bâti : où il est dans le mur. Lève Refus."""
    b = contour_face(reg)
    x0, _z, x1, _h = C.boite(b)
    g, face, dos = _trace(reg, x0, x1)
    place = face - dos                         # ce que le mur offre à un bâti plan
    ouvre = sens(reg)
    if reg["type"] in COULISSANTES and not g.droit:
        raise Refus(u"une porte coulissante demande un mur droit.")
    if reg["type"] in COULISSANTES or reg["type"] == "passage" and g.droit:
        return 0.0, reg["mur"]
    mini = reg["ep"] + FOND + 0.012 if reg["type"] in BATTANTES else 0.03
    if place < mini:
        raise Refus(u"le mur n'a pas l'épaisseur de cette porte : il reste %.0f mm pour un bâti d'au moins %.0f mm." % (1000 * max(place, 0.0), 1000 * mini))
    p = reg["profondeur"] or (reg["mur"] if g.droit and reg["mur"] <= MUR_COUVERT else max(PROFIL, mini))
    p = min(max(p, mini), place)
    lieu = reg["place"]
    if lieu == "auto":
        lieu = "face" if ouvre > 0 or reg["type"] == "passage" else "dos"
    t = {"face": -face, "dos": -dos - p, "axe": (-face - dos - p) / 2}.get(lieu, reg["retrait"])
    if lieu == "libre":
        t = min(max(t, -face), -dos - p) if g.droit else t
    return t, p


def sens(reg):
    """+1 si la porte s'ouvre (ou roule) du côté de la face, -1 de l'autre."""
    if reg["type"] == "applique":
        return 1 if reg["rail"] == "devant" else -1
    return 1 if reg["mouvement"] == "tire" else -1


def contour_face(reg):
    """Contour de la baie, développé le long de la face du mur : ce que gdl_lien et gdl_mur_hote mesurent."""
    return C.orienter(C.decoder(reg["contour"])) if reg["forme"] == M.COURBE else F.prete(reg["forme"], reg["l"], reg["h"])


def _baie(reg, g):
    """Le même dans le plan de la porte, prêt à être découpé ; lève Refus s'il n'a pas un bas droit."""
    b = contour_face(reg)
    if reg["forme"] == M.COURBE:
        C.verifier(b, Refus)
        if not g.droit:
            b = C.transformer(b, lambda s, z: (g.en(s)[0][0], z))
        L = [c for c in b if c.droit and B.base(b, c)]
        if sum(abs(c.pts[0][0] - c.pts[1][0]) for c in L) < 0.4 or not B.pied_franc(b):
            raise Refus(u"le bas de la courbe doit être droit, horizontal, et d'au moins 40 cm : c'est le sol de la porte.")
    return B.decouper(B._droits(b))


def _reg_mur(reg, b, t):
    """Réglages au format de l'outil Fenêtre, pour ses calculs de trou et d'encadrement (fenetre_mur, fenetre_baie)."""
    x0, _z0, x1, z1 = C.boite(b)
    return dict(M.DEFAUTS, forme="rectangle", l=x1 - x0, h=z1, guide=reg["guide"], mur=reg["mur"], retrait=t, au_sol=True, bavette=False, retourne=False)


def calculer(reg):
    """Tout de la porte, d'après des réglages normalisés ; lève Refus. Rend un dictionnaire :
      pieces, mouvements {vantail: mouvement}, retrait, profondeur, guide, baie (contour du trou, vu de face), caisson (x0, x1, y0, y1, z0, z1) ou None
      vantaux     [{"rang", "contour", "y0", "y1", "axe", "s", "l", "angle", "maxi"}]
      passage     {"largeur", "hauteur", "un" : largeur avec un seul vantail ouvert}
      traits      plan du débattement : [("ligne", p, q)] et [("arc", centre, rayon, p, q)], en (x, y)
      constats    [phrases] : ce qui mérite attention ; notes : ce que l'outil a adapté de lui-même"""
    if reg["type"] != "passage" and (reg["vantail"] < MINI_VANTAIL or reg["h_vantail"] < MINI_HAUT):
        raise Refus(u"il ne reste que %.0f x %.0f cm pour le vantail : au moins %.0f x %.0f cm." % (100 * reg["vantail"], 100 * reg["h_vantail"], 100 * MINI_VANTAIL, 100 * MINI_HAUT))
    t, p = position(reg)
    g = M.Guide(reg["guide"])
    b = _baie(reg, g)
    r = {"retrait": t, "profondeur": p, "guide": g, "baie": b, "caisson": None, "mouvements": {}, "vantaux": [], "traits": [], "constats": [], "notes": [], "passage": {}, "sens": sens(reg)}
    r["couvert"] = {True: t < B.FAIBLE and g.droit, False: reg["mur"] - t - p < B.FAIBLE and g.droit}          # le bâti est au nu de cette face
    a = Atelier()
    {"battante": _battante, "double": _battante, "applique": _applique, "galandage": _galandage, "passage": _passage}[reg["type"]](a, reg, r)
    a.vantail = None
    _habiller(a, reg, r)
    r["pieces"] = a.pieces
    return r


def _habiller(a, reg, r):
    """Ébrasement et chambranles, posés sur les faces du mur, courbes comprises (fenetre_baie.tour)."""
    t, p, b = r["retrait"], r["profondeur"], r["baie"]
    f = {"guide": r["guide"], "suit": False, "baie_suit": False, "vide": b, "pose": True, "bavette": [], "ep": p}
    base = _reg_mur(reg, b, t)
    if reg["ebrasement"] and not all(r["couvert"].values()):
        q = B.tour(dict(base, mat_paroi_int="x", mat_paroi_ext="x"), dict(f, baie=b))
        for x in q["barres"]:
            a.barre("ebrasement", x["rives"])
    for avant in (True, False):
        if reg["chambranle"] not in ("deux", "face" if avant else "dos"):
            continue
        d, _mur = _chambranle(reg, r, avant)
        q = B.tour(dict(base, encadrement="ext" if avant else "int", enc_place="autour", enc_largeur=reg["ch_largeur"], enc_saillie=reg["ch_saillie"]), dict(f, baie=rentrer(b, d, True)))
        for x in q["barres"]:
            a.barre("chambranle", x["rives"])


def _battante(a, reg, r):
    b, t, p, o = r["baie"], r["retrait"], r["profondeur"], r["sens"]
    wb, ep, f = reg["bati"], reg["ep"], reg["feuillure"]
    yo = 0.0 if o > 0 else -p                          # nu du côté où elle s'ouvre
    y = lambda d: yo - o * d
    j = jeu(reg)
    a.cadre("bati", b, 0.0, wb, 0.0, -p, True)
    dedans = rentrer(b, wb, True)
    x0, _z0, x1, z1 = C.boite(dedans)
    lat, L = reg["lateral"], reg["l_lateral"]
    k0, k1 = x0, x1
    if lat in ("droite", "deux"):                      # la droite est du côté des x négatifs
        k0 = x0 + L + wb
    if lat in ("gauche", "deux"):
        k1 = x1 - L - wb
    for m0, m1, v0, v1 in ([(k0 - wb, k0, None, k0 - wb)] if k0 > x0 else []) + ([(k1, k1 + wb, k1 + wb, None)] if k1 < x1 else []):
        a.plaque("bati", entre(dedans, m0, m1), 0.0, -p, fil="v")
        v = entre(dedans, v0, v1, quoi=u"un jour latéral")
        u0, _w, u1, _h = C.boite(v)
        a.boite("bati", u0, u1, 0.0, -p, 0.0, 0.10, "h")
        _vitrer(a, entre(v, z0=0.10), -p / 2, min(p, PROFIL), epais=0.024 if reg["usage"] == "entree" else 0.006)
    porte = entre(dedans, k0 if k0 > x0 else None, k1 if k1 < x1 else None)
    if reg["imposte"]:
        zt = z1 - reg["imposte"]
        if zt < MINI_HAUT:
            raise Refus(u"cette imposte ne laisse pas la hauteur d'une porte.")
        a.plaque("bati", entre(porte, z0=zt, z1=zt + wb, quoi=u"une imposte"), 0.0, -p, fil="h")
        _vitrer(a, entre(porte, z0=zt + wb, quoi=u"une imposte"), -p / 2, min(p, PROFIL), epais=0.024 if reg["usage"] == "entree" else 0.006)
        porte = entre(porte, z1=zt)
    k0, _z, k1, kh = C.boite(porte)
    zs = 0.0
    if reg["seuil"]:
        zs = SEUIL
        a.boite("seuil", k0, k1, 0.0, -p, 0.0, zs, "h")
        porte = entre(porte, z0=zs)
    a.cadre("battue", porte, 0.0, f, y(ep + FOND), y(max(p - RETRAIT_BATTUE, ep + FOND + 0.008)), True)
    feuille = entre(rentrer(porte, j, True), z0=zs + reg["jeu_bas"])
    f0, fz, f1, fh = C.boite(feuille)
    cote = _signe(reg["main"])                         # paumelles du vantail de service
    if reg["type"] == "double":
        w2 = (f1 - f0 - JEU_MILIEU) / 2 if reg["egaux"] else reg["semi"]
        if f1 - f0 - JEU_MILIEU - w2 < MINI_VANTAIL or w2 < 0.15:
            raise Refus(u"les deux vantaux ne tiennent pas dans cette baie.")
        xm = f0 + w2 + JEU_MILIEU / 2 if cote > 0 else f1 - w2 - JEU_MILIEU / 2         # milieu du jeu entre les vantaux
        h = JEU_MILIEU / 2
        V = [(entre(feuille, xm + h, None), cote), (entre(feuille, None, xm - h), -cote)] if cote > 0 else [(entre(feuille, None, xm - h), cote), (entre(feuille, xm + h, None), -cote)]
    else:
        V = [(feuille, cote)]
    for k, (c, q) in enumerate(V):
        c0, cz, c1, _ch = C.boite(c)
        s = -q                                         # de la paumelle vers la rive libre
        xr = c1 if q > 0 else c0                       # rive des paumelles
        axe = (xr + q * j / 2, yo + o * AXE)
        _vantail(a, reg, c, y(0.0), y(ep), k)
        v = {"rang": k, "contour": c, "y0": y(0.0), "y1": y(ep), "axe": axe, "s": s, "l": c1 - c0, "angle": 0.0, "maxi": 180}
        r["vantaux"].append(v)
        hp = haut_en(c, xr - q * 0.002)
        n, bas = reg["paumelles"], cz + 0.20
        haut = hp - 0.20
        if haut - bas < 0.3:
            n, bas, haut = 2, cz + 0.12, hp - 0.12
        a.vantail = None
        for i in range(n):
            z = bas + (haut - bas) * i / (n - 1)
            a.plaque("paumelle", rond(axe[0], axe[1], AXE - 2e-4), z - HAUT_PAUMELLE / 2, z + HAUT_PAUMELLE / 2, axe="z")
        a.vantail = k
        libre = c0 if q > 0 else c1
        if k == 0 or reg["poignee"] in ("tirage", "bouton"):
            if reg["poignee"] == "cuvette":
                trou = _cuvette(a, reg, libre - s * ENTRAXE, min(y(0.0), y(ep)), max(y(0.0), y(ep)))
                _evider(a, k, trou)
            else:
                _poignee(a, reg, libre - s * ENTRAXE, s, [(y(0.0), o), (y(ep), -o)])
    if reg["type"] == "double":                        # les battements couvrent le jeu : dehors sur le vantail de service, dedans sur l'autre
        (l, e), G = BATTEMENT, entre(feuille, xm - BATTEMENT[0] / 2, xm + BATTEMENT[0] / 2)
        a.vantail = 0
        a.plaque("battement", G, y(0.0), y(-e), fil="v")
        a.vantail = 1
        G = entre(G, z1=min(C.boite(G)[3], C.boite(rentrer(porte, f, True))[3]) - 0.002)
        a.plaque("battement", G, y(ep), y(ep + e), fil="v")
    a.vantail = None
    _ouvrir(a, reg, r, porte)


def _ouvrir(a, reg, r, porte):
    """Angles, passage libre et traits du plan."""
    o, ep, f = r["sens"], reg["ep"], reg["feuillure"]
    k0, zs, k1, kh = C.boite(porte)
    V = r["vantaux"]
    for v in V:
        v["maxi"] = _butee(reg, r, v)
        v["angle"] = min(reg["angle"], v["maxi"]) if v["rang"] == 0 or reg["ouvre2"] and reg["angle"] >= 25.0 else 0.0
        r["mouvements"][v["rang"]] = ("pivote", v["axe"], o * v["s"] * math.radians(v["angle"]))

    def mange(v):
        """Ce que le vantail ouvert à 90° (ou jusqu'à sa butée) laisse du vide, depuis son côté : abscisse du bord du passage."""
        u0 = jeu(reg) / 2
        th = math.radians(min(90.0, v["maxi"]))
        gros = ep + (BATTEMENT[1] if v["rang"] else 0.0)               # le second vantail porte son battement vers le passage
        d = max(u * math.cos(th) + w * math.sin(th) for u in (u0, u0 + v["l"]) for w in (AXE, AXE + gros))
        bord = (k1 if v["s"] < 0 else k0) + v["s"] * f
        x = v["axe"][0] + v["s"] * d
        return max(x, bord) if v["s"] > 0 else min(x, bord)
    battue = lambda s: k1 - f if s > 0 else k0 + f     # le bord d'en face
    un = abs(battue(V[0]["s"]) - mange(V[0]))
    if len(V) == 1:
        r["passage"] = {"largeur": un, "un": un}
    else:
        autre = V[1]
        rive = autre["axe"][0] + autre["s"] * (jeu(reg) / 2 + autre["l"]) + autre["s"] * (BATTEMENT[0] / 2 + JEU_MILIEU / 2)
        r["passage"] = {"largeur": abs(mange(V[0]) - mange(autre)), "un": abs(rive - mange(V[0]))}
    r["passage"]["hauteur"] = kh - f - zs
    r["passage"]["vide"] = k1 - k0 - 2 * f
    m = min(v["maxi"] for v in V)
    if m < 90:
        r["constats"].append(u"Le vantail bute à %d° : le rapprocher de la face du côté où il s'ouvre pour l'ouvrir en grand." % m)
    elif reg["angle"] > m:
        r["constats"].append(u"Le vantail s'arrête à %d° : il touche le mur ou le chambranle." % m)
    for v in V:
        (ax, ay), s, u0 = v["axe"], v["s"], jeu(reg) / 2
        P = lambda u, w, th: (ax + s * (u * math.cos(th) + w * math.sin(th)), ay + o * (u * math.sin(th) - w * math.cos(th)))
        q = math.pi / 2
        R = [P(u, w, q) for u, w in ((u0, AXE), (u0 + v["l"], AXE), (u0 + v["l"], AXE + ep), (u0, AXE + ep))]
        r["traits"] += [("ligne", m, n) for m, n in zip(R, R[1:] + R[:1])]
        r["traits"].append(("arc", (ax, ay), math.hypot(u0 + v["l"], AXE), P(u0 + v["l"], AXE, 0.0), P(u0 + v["l"], AXE, math.pi / 4), R[1]))


def _butee(reg, r, v, pas=2):
    """Jusqu'où le vantail s'ouvre (degrés), poignée comprise, à 2 ou 4° près en deçà : le mur, l'ébrasement ou le chambranle l'arrêtent."""
    g, b, t, mur, o, p = r["guide"], r["baie"], r["retrait"], reg["mur"], r["sens"], r["profondeur"]
    avant = o > 0
    d, large = _chambranle(reg, r, avant)
    saillie = reg["ch_saillie"] if large else 0.0
    x0, _z, x1, _h = C.boite(b)
    paroi = B.PAROI if reg["ebrasement"] else 0.0
    (ax, ay), s, u0, ep = v["axe"], v["s"], jeu(reg) / 2, reg["ep"]
    P, c, bati = C.points(b), C.boite(v["contour"]), 0.0 if avant else -p
    prise = {"bequille": 0.055, "bouton": 0.061, "tirage": 0.0675, "bloc": 0.06}.get(reg["poignee"], 0.0)
    U = [v["l"] * (i / 50) ** 2 for i in range(51)]                          # serré près des paumelles, où un cintre monte à pic
    haut = lambda u: haut_en(v["contour"], min(max(ax + s * (u0 + u), c[0] + 1e-4), c[2] - 1e-4))
    S = [(u0 + u, w, max(haut(u), haut(n))) for u, n in zip(U, U[1:] + U[-1:]) for w in (AXE, AXE + ep)]
    if prise and (v["rang"] == 0 or reg["poignee"] in ("tirage", "bouton")):
        S += [(u0 + v["l"] - ENTRAXE + q, AXE - prise, reg["h_poignee"]) for q in (-0.13 if reg["poignee"] == "bequille" else -0.027, 0.027)]
    # la face du mur du côté où la porte s'ouvre : y, et pente ; relevée une fois, puis lue entre deux points
    L = []
    if not g.droit:
        for i in range(161):
            (gx, gy), (nx, ny) = g.en((i - 80) * (1.5 * v["l"] + x1 - x0) / 80)
            if ny > 0.2:
                e = 0.0 if avant else mur
                L.append((gx - e * nx, gy - e * ny + t, ny))

    def nu(x):
        if not L:
            return (t if avant else t - mur), 1.0
        k = min(max(bisect.bisect(L, (x,)), 1), len(L) - 1)
        m, n = L[k - 1], L[k]
        f = (x - m[0]) / ((n[0] - m[0]) or 1.0)
        return m[1] + f * (n[1] - m[1]), m[2]
    for a in range(pas, 181, pas):
        k, z = math.cos(math.radians(a)), math.sin(math.radians(a))
        for u, w, h in S:
            x, y = ax + s * (u * k + w * z), ay + o * (u * z - w * k)
            face, pente = nu(x)
            sort = o * (y - face)                       # devant la face du mur
            if x0 + paroi < x < x1 - paroi:             # dans la baie : sous son linteau, ou encore dans la feuillure du bâti
                H = C.sections(P, 0, x)
                if sort >= 0 or H and h < H[-1] - paroi + 1e-4 or o * (y - bati) < 1e-4:
                    bord = large and (x < x0 + d or x > x1 - d or not H or h > H[-1] - d - 2e-3)
                    if not (bord and -1e-4 < sort < saillie / pente - 1e-4):
                        continue
                return max(a - 2 * pas, 0)
            if sort < 0 or large and sort < saillie / pente - 1e-4 and x0 - large - 0.005 < x < x1 + large + 0.005:
                return max(a - 2 * pas, 0)
    return 180


def _chambranle(reg, r, avant):
    """(ce que le chambranle mord sur la baie, ce qu'il couvre du mur) sur une face ; (0, 0) sans chambranle."""
    if reg["chambranle"] not in ("deux", "face" if avant else "dos"):
        return 0.0, 0.0
    if r["couvert"][avant]:                            # il pose sur le bâti et laisse voir un filet
        d = reg["bati"] - (reg["feuillure"] + 0.010 if reg["type"] in BATTANTES else 0.005)
    else:
        d = 0.005 if reg["ebrasement"] else 0.0
    d = min(max(d, 0.0), reg["ch_largeur"] - 0.015)
    return d, reg["ch_largeur"] - d


def _applique(a, reg, r):
    """Le vantail roule devant le mur, pendu à un rail ; il déborde du passage de chaque côté."""
    b, p, o, wb, ep = r["baie"], r["profondeur"], r["sens"], reg["bati"], reg["ep"]
    a.cadre("bati", b, 0.0, wb, 0.0, -p, True)
    x0, _z, x1, zh = C.boite(rentrer(b, wb, True))
    yo = 0.0 if o > 0 else -p
    encadre = reg["chambranle"] in ("deux", "face" if o > 0 else "dos")
    e0 = (reg["ch_saillie"] if encadre else 0.0) + 0.008
    y = lambda d: yo + o * d
    f0, f1, bas, haut = x0 - RECOUVRE, x1 + RECOUVRE, reg["jeu_bas"], zh + RECOUVRE
    q = _signe(reg["main"])
    course = (x1 - x0) + RECOUVRE
    _coulissant(a, reg, r, polygone([(f0, bas), (f1, bas), (f1, haut), (f0, haut)]), y(e0), y(e0 + ep), q, course, [(y(e0 + ep), o)])
    bout = [f0 - 0.02, f1 + 0.02]
    bout[1 if q > 0 else 0] += q * course
    m = e0 + ep / 2
    zr = haut + 0.012
    a.boite("rail", bout[0], bout[1], y(m - 0.015), y(m + 0.015), zr, zr + 0.035)
    a.vantail = 0
    for x in (f0 + 0.12, f1 - 0.12):
        a.boite("rail", x - 0.03, x + 0.03, y(m - 0.006), y(m + 0.006), haut, zr)
    a.vantail = None
    zc = zr + 0.035
    if reg["cache"]:                                    # une planche sur le mur et un bandeau devant : le rail ne se voit plus
        devant = e0 + ep + 0.012
        a.boite("cache", bout[0], bout[1], y(0.0), y(devant + 0.018), zc, zc + 0.018, "h")
        a.boite("cache", bout[0], bout[1], y(devant), y(devant + 0.018), haut - 0.025, zc, "h")
    else:
        n = max(2, int(round((bout[1] - bout[0]) / 0.6)) + 1)
        for i in range(n):
            x = bout[0] + 0.05 + (bout[1] - bout[0] - 0.10) * i / (n - 1)
            a.boite("rail", x - 0.02, x + 0.02, y(0.0), y(m + 0.015), zc, zc + 0.006)
    if bas > 0.004:
        x = (x1 if q > 0 else x0) + q * 0.02
        a.boite("rail", x - 0.015, x + 0.015, y(e0), y(e0 + ep), 0.0, bas - 0.002)       # le guide au sol
    r["passage"] = {"largeur": x1 - x0, "un": x1 - x0, "hauteur": zh, "vide": x1 - x0}
    r["emprise"] = (bout[0], bout[1], zc + 0.02)


def _coulissant(a, reg, r, c, y0, y1, q, course, faces):
    """Un vantail qui glisse de course du côté q ; faces : parements qui peuvent porter une poignée en saillie."""
    f0, bas, f1, _h = C.boite(c)
    _vantail(a, reg, c, y0, y1, 0)
    a.vantail = 0
    x = (f0 if q > 0 else f1) + q * (min(MONTANT, 0.24 * (f1 - f0)) + (RECOUVRE if reg["type"] == "applique" else 0.0)) / 2         # au milieu de ce qu'on voit du montant
    ya, yb = min(y0, y1), max(y0, y1)
    if reg["poignee"] not in ("aucune", "bloc") or reg["poignee"] == "bloc" and not (reg["bloc_poignee"] and faces):
        if reg["poignee"] == "tirage" and faces:
            _poignee(a, reg, x, -q, faces)
        else:
            _evider(a, 0, _cuvette(a, reg, x, ya, yb))
            if reg["poignee"] in ("bequille", "bouton") or reg["poignee"] == "tirage":
                r["notes"].append(u"Poignée remplacée par une cuvette : en saillie, elle empêcherait le vantail de se ranger.")
    elif reg["poignee"] == "bloc":
        _poignee(a, reg, x, -q, faces)
    a.vantail = None
    dx = q * course * reg["course"] / 100.0
    r["mouvements"][0] = ("glisse", dx)
    r["vantaux"].append({"rang": 0, "contour": c, "y0": y0, "y1": y1, "axe": None, "s": -q, "l": f1 - f0, "angle": 0.0, "maxi": 0, "course": q * course})
    g0, g1 = f0 + q * course, f1 + q * course
    P = [(g0, ya), (g1, ya), (g1, yb), (g0, yb)]
    r["traits"] += [("ligne", m, n) for m, n in zip(P, P[1:] + P[:1])]
    m = (ya + yb) / 2 if not faces else (y1 + faces[0][1] * 0.12)
    u, v = (f0 + f1) / 2, (f0 + f1) / 2 + q * 0.5 * course
    r["traits"] += [("ligne", (u, m), (v, m)), ("ligne", (v, m), (v - q * 0.06, m + 0.03)), ("ligne", (v, m), (v - q * 0.06, m - 0.03))]


def _galandage(a, reg, r):
    """Le vantail disparaît dans l'épaisseur du mur : la cloison est évidée, le bâti fendu de ce côté."""
    b, p, wb, ep = r["baie"], r["profondeur"], reg["bati"], reg["ep"]
    if not est_droit(b):
        raise Refus(u"une porte à galandage demande une baie rectangulaire.")
    vide = ep + 2 * JEU_CAISSON
    if p < vide + 2 * JOUE:
        raise Refus(u"le mur est trop mince pour cacher ce vantail : %.0f mm au moins, pour un vantail de %.0f mm." % (1000 * (vide + 2 * JOUE), 1000 * ep))
    q = _signe(reg["main"])
    s0, s1 = -p / 2 + vide / 2, -p / 2 - vide / 2
    fixe = lambda c: abs(c.tan[0][1]) > 0.5 and (c.pts[0][0] < 0) == (q > 0)         # le montant de butée, d'une pièce
    a.cadre("bati", b, 0.0, wb, 0.0, -p, True, fixe)
    for y0, y1 in ((0.0, s0), (s1, -p)):
        a.cadre("bati", b, 0.0, wb, y0, y1, True, lambda c: not fixe(c))
    x0, _z, x1, zh = C.boite(rentrer(b, wb, True))
    B0, _b, B1, hb = C.boite(b)
    prise = _prise(reg)
    bas, haut = reg["jeu_bas"], zh + prise
    w = reg["vantail"]
    f0, f1 = (x0 + 0.001, x0 + 0.001 + w) if q > 0 else (x1 - 0.001 - w, x1 - 0.001)
    course = (x1 - f0 if q > 0 else f1 - x0) - 0.001
    _coulissant(a, reg, r, rect(f0, bas, f1, haut), -p / 2 + ep / 2, -p / 2 - ep / 2, q, course, [])
    fin = (f1 if q > 0 else f0) + q * (course + 0.02)
    r["caisson"] = (min(fin, B1 - 0.01 if q > 0 else B0 + 0.01), max(fin, B1 - 0.01 if q > 0 else B0 + 0.01), s1, s0, 0.0, hb)
    u0, u1 = (x0, fin - 0.005) if q > 0 else (fin + 0.005, x1)
    a.boite("rail", u0, u1, -p / 2 - 0.014, -p / 2 + 0.014, haut + 0.005, hb - 0.001)
    r["passage"] = {"largeur": x1 - x0, "un": x1 - x0, "hauteur": zh, "vide": x1 - x0}
    r["emprise"] = (min(B0, fin), max(B1, fin), hb)


def _passage(a, reg, r):
    b, p, wb = r["baie"], r["profondeur"], reg["bati"]
    a.cadre("bati", b, 0.0, wb, 0.0, -p, True)
    x0, _z, x1, zh = C.boite(rentrer(b, wb, True))
    r["passage"] = {"largeur": x1 - x0, "un": x1 - x0, "hauteur": zh, "vide": x1 - x0}


# ----------------------------------------------------------------------------
# Trou du mur, mots, coupe
# ----------------------------------------------------------------------------
def trou(reg, r, pied=0.0, debords=(0.0, 0.0)):
    """Volumes à retirer du mur : [(contour, y0, y1)], y dans le repère du bloc."""
    q = dict(_reg_mur(reg, r["baie"], r["retrait"]), au_sol=abs(pied or 0.0) < M.SOUS_LE_PIED)           # soulevée, elle garde du mur sous elle
    b, ya, yb = M.baie(q, {"baie": r["baie"], "baie_suit": False, "guide": r["guide"]}, pied, debords)
    out = [(b, ya + r["retrait"], yb + r["retrait"])]
    if r["caisson"]:
        x0, x1, y0, y1, _z0, z1 = r["caisson"]
        out.append((rect(x0, pied - M.SOUS_LE_PIED if q["au_sol"] else 0.0, x1, z1), y0, y1))
    return out


def dire_sens(reg):
    """Le sens d'ouverture en toutes lettres, vu de la face."""
    cote = {"gauche": u"gauche", "droite": u"droite"}[reg["main"]]
    if reg["type"] == "passage":
        return u"passage libre, sans vantail"
    if reg["type"] in COULISSANTES:
        return u"vu de la face, le vantail se range à %s" % cote
    return u"vue de la face, on la %s, paumelles à %s" % (reg["mouvement"], cote)


def porte_dite(reg):
    """« gauche poussant », « droite tirant »… : les paumelles et le geste, lus debout devant la face."""
    return u"%s %s" % (reg["main"], {"pousse": u"poussant", "tire": u"tirant"}[reg["mouvement"]])


def deplacer(mouvement, q):
    """Un point (x, y, z) d'un vantail, une fois le vantail à sa place."""
    if mouvement is None:
        return q
    if mouvement[0] == "glisse":
        return (q[0] + mouvement[1], q[1], q[2])
    (ax, ay), t = mouvement[1:]
    c, s, x, y = math.cos(t), math.sin(t), q[0] - ax, q[1] - ay
    return (ax + c * x - s * y, ay + s * x + c * y, q[2])


def coupe(reg, r, z=None):
    """Plan à la hauteur z (celle de la poignée) : {"mur": [contours], "pieces": [(rôle, vantail, contour)]}, en (x, y) du bloc, vantaux en place."""
    z = reg["h_poignee"] if z is None else z
    g, t, e = r["guide"], r["retrait"], reg["mur"]
    out = []
    for p in r["pieces"]:
        L = []
        if p["genre"] == "plaque" and p["axe"] == "y":
            S = sorted(C.sections(C.points(p["contour"]), 1, z) + [s for q in p["trous"] for s in C.sections(C.points(q), 1, z)])
            L = [[(a, p["a0"]), (b, p["a0"]), (b, p["a1"]), (a, p["a1"])] for a, b in zip(S[::2], S[1::2])]
        elif p["genre"] == "plaque" and p["axe"] == "z" and (p["a0"] <= z <= p["a1"] or p["role"] == "paumelle"):
            L = [C.points(p["contour"])]
        elif p["genre"] == "plaque" and p["axe"] == "x":
            S = C.sections(C.points(p["contour"]), 1, z)
            L = [[(p["a0"], a), (p["a1"], a), (p["a1"], b), (p["a0"], b)] for a, b in zip(S[::2], S[1::2])]
        elif p["genre"] == "barre":
            R = p["rives"]
            for i in range(len(R[0]) - 1):
                h, k = R[0][i][2] - z, R[0][i + 1][2] - z
                if h * k <= 0 and h != k:
                    L.append([(m[i][0] + h / (h - k) * (m[i + 1][0] - m[i][0]), m[i][1] + h / (h - k) * (m[i + 1][1] - m[i][1])) for m in R])
        elif p["genre"] == "tournee" and abs(p["centre"][1] - z) < 0.01:
            x = p["centre"][0]
            L = [[(x + q, y) for q, y in p["profil"]] + [(x - q, y) for q, y in p["profil"][::-1]]]
        elif p["genre"] == "bloc" and p["boite"][2] <= z <= p["boite"][5]:
            x0, y0, _a, x1, y1, _b = p["boite"]
            L = [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]
        m = r["mouvements"].get(p["vantail"]) if p["vantail"] is not None else None
        out += [(p["role"], p["vantail"], [deplacer(m, (x, y, 0.0))[:2] for x, y in q]) for q in L]
    X = C.sections(C.points(r["baie"]), 1, z)
    b0, b1 = (X[0], X[-1]) if X else (0.0, 0.0)
    loin = 0.45
    E = r.get("emprise")
    g0, g1 = min(b0 - loin, E[0] - 0.1 if E else b0), max(b1 + loin, E[1] + 0.1 if E else b1)

    def face(x, zz):                    # point de la face à la profondeur zz, à l'abscisse x
        if g.droit:
            return x, t - zz
        p, q = x - 2.0, x + 2.0
        for _i in range(40):
            m = (p + q) / 2
            (gx, gy), (nx, ny) = g.en(m)
            p, q = (m, q) if gx - zz * nx < x else (p, m)
        (gx, gy), (nx, ny) = g.en(p)
        return gx - zz * nx, gy - zz * ny + t
    file = lambda a, b, zz: [face(a + (b - a) * i / 12, zz) for i in range(13)]
    mur = [file(a, b, 0.0) + file(b, a, e) for a, b in ((g0, b0), (b1, g1))]
    if r["caisson"]:
        x0, x1, y0, y1 = r["caisson"][:4]
        i = 1 if x1 > b1 else 0
        bord, fin, loin_ = (b1, x1, g1) if i else (b0, x0, g0)
        mur[i] = [(bord, t), (loin_, t), (loin_, t - e), (bord, t - e), (bord, y0), (fin, y0), (fin, y1), (bord, y1)]
    return {"mur": mur, "pieces": out}
