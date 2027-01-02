# -*- coding: utf-8 -*-
"""Fenêtre d'après une courbe : réglages, mur droit ou courbe, contour du châssis et de la baie. Python pur, sans Rhino.

Le contour est rangé développé : s le long de la face extérieure du mur, y vers le haut, depuis le milieu bas de la courbe. Le guide
est la trace en plan de cette face, dans le repère du bloc (x le long du mur, y vers l'extérieur), et passe par (0, 0).

Sur un mur courbe :
  châssis plane    dans un plan, au retrait réglé derrière la façade au milieu de la baie ; le seul qui s'ouvre
  châssis suit     cintré avec son vitrage, à retrait constant ; fixe
  percement axe    les parois de la baie sont parallèles à l'axe de la fenêtre
  percement normal les parois sont perpendiculaires au mur en chaque point

La face qui porte la courbe est la façade. « retourne » fait d'elle le côté de la pièce : la menuiserie fait demi-tour sur place, le trou ne
bouge pas, et le retrait se compte toujours depuis la face de la courbe."""
from __future__ import division, print_function, absolute_import
import bisect
import math
import fenetre_contour as C
import gdl_teintes
import fenetre_formes as F
import fenetre_plan as W
import fenetre_baie as B
import fenetre_petits_bois as PB

VERSION = "3"
RECOUVRE = 0.01         # de combien les volumes retirés dépassent du mur, de chaque côté
SOUS_LE_PIED = 0.02
COURBE = "courbe"       # forme : celle que l'utilisateur a dessinée
CHASSIS = [("plane", u"Plan (il peut s'ouvrir)"), ("suit", u"Suit le mur (cintré, fixe)")]
PERCEMENTS = [("axe", u"Parallèle à l'axe de la fenêtre"), ("normal", u"Perpendiculaire au mur en chaque point")]

DEFAUTS = dict(W.DEFAUTS, forme="rectangle", l=1.2, h=1.35, contour="", guide="", mur=0.30, retourne=False, bavette=True, debord=0.04, au_sol=False, chassis="plane", percement="axe",
               mat_cadre="blanc", mat_vitrage="clair", mat_appui="metal",
               imposte=0.0, allege_vitree=0.0, angle_int=0.0, angle_ext=0.0, appui_plat=True, encadrement="aucun", enc_place="dans", enc_largeur=0.08, enc_saillie=0.02,
               coul_cadre=[96, 112, 104], mat_dehors="", coul_dehors=[60, 64, 68], mat_paroi_int="", mat_paroi_ext="", coul_parois=[214, 196, 170],
               mat_encadrement="blanc", coul_encadrement=[96, 112, 104], imposte_colonnes=1, imposte_rangs=1, allege_colonnes=1, allege_rangs=1)
ENCADREMENTS = [("aucun", u"Aucun"), ("int", u"À l'intérieur"), ("ext", u"À l'extérieur"), ("deux", u"Des deux côtés")]
PLACES = [("dans", u"Dans la baie"), ("autour", u"Autour de la baie")]      # dans : son bord extérieur est la courbe, le châssis tient dans ce qui reste
BOIS = ("chene_clair", "chene", "noyer")            # matières à fil : le cadre est débité, chaque pièce a le sien
CAPOT = 0.012                                       # épaisseur de la matière extérieure d'un cadre à deux matières
CADRES = ("dormant", "montant", "traverse", "remplissage", "ouvrant", "parclose", "battement", "battue", "joint", "petit_bois", "coulisse")
COMPTES = {"colonnes": 8, "rangs": 12, "imposte_colonnes": 12, "imposte_rangs": 8, "allege_colonnes": 12, "allege_rangs": 8}        # carreaux, au plus
TAILLES = {"rectangle": (1.2, 1.35), "cintre": (1.2, 1.6), "anse": (1.2, 1.45), "rond": (1.0, 1.0), "carre_arrondi": (1.1, 1.1), "goutte": (1.0, 1.4),
           "feuille": (0.8, 1.5)}


def normaliser(v, matieres=None):
    """Réglages complets et cohérents. matieres : {réglage: [codes permis]}."""
    r = dict((c, v.get(c, d)) for c, d in DEFAUTS.items())
    if "enc_place" not in v and r["encadrement"] != "aucun":          # posée en 0.5.3, qui le mettait toujours autour : sa forme ne change pas
        r["enc_place"] = "autour"
    if r["forme"] not in [f for f, _n in F.FORMES] and not (r["forme"] == COURBE and r["contour"]):
        r["forme"] = "rectangle"
    r["l"], r["h"] = min(max(float(r["l"]), 0.25), 12.0), min(max(float(r["h"]), 0.25), 8.0)
    if r["forme"] in F.RONDES:
        r["h"] = r["l"]
    if r["forme"] == "feuille":
        r["l"] = min(r["l"], r["h"])
    r["cadre"] = min(max(float(r["cadre"]), 0.03), 0.20)
    r["retrait"] = max(0.0, float(r["retrait"]))
    r["mur"], r["debord"] = float(r["mur"]), min(max(float(r["debord"]), 0.015), 0.15)
    for c, lo, hi in (("imposte", 0.0, 4.0), ("allege_vitree", 0.0, 4.0), ("angle_int", 0.0, B.ANGLE_MAXI), ("angle_ext", 0.0, B.ANGLE_MAXI),
                      ("enc_largeur", 0.02, 0.60), ("enc_saillie", 0.003, 0.20)):
        r[c] = min(max(float(r[c] or 0.0), lo), hi)
    for c in ("coul_cadre", "coul_dehors", "coul_parois", "coul_encadrement"):
        r[c] = [min(max(int(q), 0), 255) for q in gdl_teintes.rgb(r[c] or DEFAUTS[c])]
    for c in ("retourne", "bavette", "au_sol", "appui_plat"):         # au_sol : porte ou baie jusqu'au pied du mur, sans bavette
        r[c] = bool(r[c])
    r["vantaux"] = min(max(int(r["vantaux"]), 1), 8)
    for c, hi in COMPTES.items():
        r[c] = min(max(int(r[c] or 1), 1), hi)
    r["petit_bois"] = min(max(float(r["petit_bois"] or PB.LARGEUR), 0.015), 0.10)
    r["ouverture"], r["rencontre"], r["deux_chassis"] = min(max(float(r["ouverture"] or 0), 0.0), 100.0), max(float(r["rencontre"] or 0), 0.0), bool(r["deux_chassis"])
    r["traverses"], r["rangs_suite"] = u"%s" % r["traverses"], u"%s" % r["rangs_suite"]
    r["choix"] = dict((k, t) for k, t in (r["choix"] or {}).items() if t in W.NOMS)
    for c, L in (("decoupage", W.DECOUPAGES), ("chassis", CHASSIS), ("percement", PERCEMENTS), ("encadrement", ENCADREMENTS), ("enc_place", PLACES), ("placement", PB.PLACEMENTS)):
        if r[c] not in [q[0] for q in L]:
            r[c] = DEFAUTS[c]
    for c, L in (matieres or {}).items():
        if r[c] not in L and gdl_teintes.lire(r[c]) is None:
            r[c] = DEFAUTS[c]
    return dict((c, round(x, 6) if isinstance(x, float) else x) for c, x in r.items())


def contour(reg):
    """Contour développé, dans le sens direct."""
    return C.orienter(C.decoder(reg["contour"])) if reg["forme"] == COURBE else F.prete(reg["forme"], reg["l"], reg["h"])


def hors_tout(reg):
    """Contour développé de la baie : la fenêtre, son imposte et son allège vitrées."""
    b = contour(reg)
    return B.etendre(b, reg["imposte"], reg["allege_vitree"])[0] if reg["imposte"] or reg["allege_vitree"] else b


def exterieur(reg):
    """Vrai s'il y a un encadrement côté rue."""
    return reg["encadrement"] in ("ext", "deux")


def arrete(reg):
    """Vrai si l'encadrement logé dans la baie s'arrête sur son bas, au lieu d'en faire le tour : sur une bavette, ou au sol."""
    return bool(B.loge(reg) and (reg["au_sol"] or exterieur(reg) and reg["bavette"] and bases(hors_tout(reg))) and B.pied_franc(hors_tout(reg)))


def loger(reg):
    """(contour développé de la fenêtre, réglages de ses panneaux, contour développé hors tout, vrai si l'encadrement est plus large par
    endroits), une fois l'encadrement logé dans la baie."""
    b = contour(reg)
    if not B.loge(reg):
        return b, reg, hors_tout(reg), False
    f, n, i, a, large = B.loger(b, reg["enc_largeur"], reg["imposte"], reg["allege_vitree"], arrete(reg))
    return f, dict(reg, imposte=i, allege_vitree=a), n, large


class Guide(object):
    """Trace en plan de la face extérieure. Texte : « » mur droit ; « arc R », R > 0 si le mur est bombé vers l'extérieur ; sinon une ligne codée."""

    def __init__(self, texte):
        self.droit, self.r = not texte, None
        if texte.startswith("arc"):
            self.r = float(texte.split()[1])
        elif texte:
            P, T = [], []
            for c in C.decoder(texte + ";s 0 0 0 0")[:-1]:
                q = c.pts if not c.droit else [(c.pts[0][0] + (c.pts[1][0] - c.pts[0][0]) * i / 20, c.pts[0][1] + (c.pts[1][1] - c.pts[0][1]) * i / 20) for i in range(21)]
                P += q[1 if P else 0:]
                T += (c.tan if not c.droit else [c.tan[0]] * 21)[1 if T else 0:]
            self._poser(P, T)
            i = min(range(len(P)), key=lambda i: P[i][0] ** 2 + P[i][1] ** 2)
            o = self.S[i] + (0 - P[i][0]) * T[i][0] + (0 - P[i][1]) * T[i][1]
            self.S = [s - o for s in self.S]

    def _poser(self, P, T):
        S = [0.0]
        for a, b, u, v in zip(P, P[1:], T, T[1:]):
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            t = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1])))
            S.append(S[-1] + d * (1 + t * t / 24))       # l'arc, un peu plus long que sa corde
        self.P, self.T, self.S = P, T, S

    @classmethod
    def ligne(cls, P, T):
        """Guide le long de points assez serrés et de leurs tangentes ; abscisse 0 au premier."""
        g = cls("")
        g.droit = False
        g._poser(P, T)
        return g

    def projeter(self, x, y):
        """Abscisse du point du guide le plus proche."""
        P, S, T = self.P, self.S, self.T
        i = min(range(len(P)), key=lambda i: (P[i][0] - x) ** 2 + (P[i][1] - y) ** 2)
        s = S[i] + (x - P[i][0]) * T[i][0] + (y - P[i][1]) * T[i][1]
        for _k in range(3):
            (a, b), (nx, ny) = self.en(s)
            s += (x - a) * ny - (y - b) * nx
        return s

    def en(self, s):
        """Point et normale sortante à l'abscisse s ; prolongé tout droit au-delà des bouts."""
        if self.droit:
            return (s, 0.0), (0.0, 1.0)
        if self.r is not None:
            a = s / self.r
            return (self.r * math.sin(a), self.r * (math.cos(a) - 1)), (math.sin(a), math.cos(a))
        S, P, T = self.S, self.P, self.T
        i = min(max(bisect.bisect_right(S, s) - 1, 0), len(S) - 2)
        h = S[i + 1] - S[i]
        t = (s - S[i]) / h
        if t < 0 or t > 1:
            j = i if t < 0 else i + 1
            d = s - S[j]
            return (P[j][0] + d * T[j][0], P[j][1] + d * T[j][1]), (-T[j][1], T[j][0])
        a, b, c, d = (1 + 2 * t) * (1 - t) ** 2, t * (1 - t) ** 2 * h, t * t * (3 - 2 * t), t * t * (t - 1) * h
        p = tuple(a * P[i][k] + b * T[i][k] + c * P[i + 1][k] + d * T[i + 1][k] for k in (0, 1))
        u = (T[i][0] + t * (T[i + 1][0] - T[i][0]), T[i][1] + t * (T[i + 1][1] - T[i][1]))
        l = math.hypot(*u)
        return p, (-u[1] / l, u[0] / l)

    def au_plan(self, s, y):
        """x où la perpendiculaire au mur en s rencontre le plan situé à y (négatif : dans le mur)."""
        (gx, gy), (nx, ny) = self.en(s)
        return gx + (y - gy) / ny * nx


_REFUS = {}                     # derniers refus : chercher la largeur qui irait est long, et la fenêtre d'options redemande plusieurs fois


def calculer(reg):
    """La fenêtre et sa baie, d'après des réglages normalisés. Lève fenetre_plan.Refus.
      fenetre     ce que rend fenetre_plan.fenetre, vu de la pièce
      pieces      les mêmes pièces dans le repère du mur : (x ou s, y, z depuis la face du dormant tournée vers la courbe)
      suit        vrai : les pièces sont développées, à cintrer le long du guide
      bavette     [(contour en plan (x, y du bloc), hauteur du dessous, hauteur du dessus)], à incliner par pente
      pente       fonction (y du bloc) -> hauteur ajoutée
      baie        contour de la baie ; baie_suit : vrai si elle est développée, à cintrer
      vide        bord de la fenêtre dans le plan de la baie, plus petit qu'elle quand un encadrement y est logé ; pose : il s'arrête sur son bas
      constats    [phrases] propres au mur ; angles {compartiment: degrés d'ouverture avant l'embrasure}"""
    cle = repr(sorted(reg.items()))
    if cle not in _REFUS:
        try:
            return _tout(reg)
        except W.Refus as ex:
            if len(_REFUS) > 40:
                _REFUS.clear()
            _REFUS[cle] = u"%s" % ((_trop_large(reg) if B.loge(reg) else None) or ex)
    raise W.Refus(_REFUS[cle])


def _trop_large(reg):
    """Le refus à montrer : celui de la fenêtre sans encadrement, si elle est déjà impossible ; la largeur qui irait, si c'est elle qui gêne ; None
    si elle n'y est pour rien."""
    def va(**k):
        try:
            _tout(dict(reg, **k))
            return True
        except W.Refus:
            return False
    try:
        _tout(dict(reg, encadrement="aucun"))
    except W.Refus as ex:
        return ex
    a, z = 2, int(math.ceil(100 * reg["enc_largeur"] - 1e-6))
    if z <= a or not va(enc_largeur=0.02):
        return None
    while z - a > 1:
        m = (a + z) // 2
        a, z = (m, z) if va(enc_largeur=m / 100.0) else (a, m)
    return W.Refus(u"cette baie est trop petite, ou trop découpée, pour un encadrement de %.0f cm à l'intérieur : %d cm au plus, ou le mettre autour de la baie." % (
        100 * reg["enc_largeur"], a))


def _tout(reg):
    r = _calculer(reg)
    P = [q for p in r["fenetre"]["pieces"] for q in _debiter(reg, p)]
    if reg["retourne"]:
        P = [dict(p, contour=C.miroir(p["contour"]), trous=[C.miroir(t) for t in p["trous"]], z0=W.EP - p["z1"], z1=W.EP - p["z0"],
                  axe=[(-x, y) for x, y in p.get("axe", [])]) for p in P]
    r["pieces"] = P
    r["bavette"], r["pente"] = bavette(reg, r)
    if B.evasee(reg):
        a, z = baie(reg, r)[1:]
        B.anneaux(reg, r, a, z)                # un refus doit venir maintenant
    q = B.tour(reg, r)
    r["barres"], r["faces"] = q["barres"], q["faces"]
    r["constats"] = r["constats"] + q["notes"]
    if reg["allege_vitree"]:
        r["constats"].append(u"Allège vitrée%s : protection contre la chute et vitrage de sécurité à vérifier." % (u" jusqu'au sol" if reg["au_sol"] else u""))
    return r


def _debiter(reg, p):
    """Une pièce du cadre en autant de morceaux que ses matières en demandent : un capot dehors, et des bois coupés d'onglet, chacun avec
    l'« axe » de son fil. Vue de la pièce : la rue est à z = 0."""
    if p["role"] not in CADRES:
        return [p]
    L, d = [dict(p, matiere="mat_cadre")], reg["mat_dehors"]
    if d and d != reg["mat_cadre"] or d == "libre" and reg["coul_dehors"] != reg["coul_cadre"]:
        z = p["z0"] + CAPOT
        if p["z1"] - p["z0"] > 0.03 and p.get("rue") is None:
            L = [dict(p, matiere="mat_dehors", z1=z), dict(p, matiere="mat_cadre", z0=z)]
        elif p.get("rue", p["z0"] + p["z1"] < W.EP):
            L = [dict(p, matiere="mat_dehors")]
    out, bois = [], None
    for q in L:
        if reg[q["matiere"]] not in BOIS:
            out.append(q)
            continue
        if bois is None:
            bois = B.debiter(q["contour"], q["trous"][0]) if len(q["trous"]) == 1 else None
            if bois is None:
                P = C.points(q["contour"])
                x0, y0, x1, y1 = C.boite(q["contour"])
                milieu = [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)] if y1 - y0 >= x1 - x0 else [(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)]
                bois = [(q["contour"], p.get("fil") or (P + P[:1] if q["trous"] else milieu))]
        out += [dict(q, contour=c, trous=[] if len(bois) > 1 else q["trous"], axe=a) for c, a in bois]
    return out


# Bavette : tôle posée sur le bas de la baie, du dormant au-delà de la façade
TOLE, GOUTTE, RELEVE, PENTE = 0.004, 0.03, 0.025, 0.10
BASE_MINI = 0.20                # plus court, un bas horizontal n'en reçoit pas


def bases(b):
    """[(x0, x1)] : les côtés droits et horizontaux du bas d'un contour."""
    y0 = C.boite(b)[1]
    out = []
    for c in b:
        (xa, ya), (xb, yb) = c.pts[0], c.pts[-1]
        if c.droit and max(ya, yb) < y0 + 1e-3 and abs(ya - yb) < 1e-4 and abs(xb - xa) >= BASE_MINI:
            out.append((min(xa, xb), max(xa, xb)))
    return sorted(out)


def a_bavette(reg):
    """Vrai si le bas du contour peut en porter une : un côté horizontal, au-dessus du sol."""
    if reg["au_sol"]:
        return False
    if B.loge(reg) and exterieur(reg):                 # entre les montants de l'encadrement
        try:
            return arrete(dict(reg, bavette=True)) and bool(bases(loger(dict(reg, bavette=True))[2]))
        except W.Refus:
            pass
    return bool(bases(hors_tout(reg)))


def bavette(reg, r):
    if not reg["bavette"] or not a_bavette(reg):
        return [], lambda y: 0.0
    g, t, d = r["guide"], reg["retrait"], reg["debord"]
    u, facade = (-1, reg["mur"]) if reg["retourne"] else (1, 0.0)          # sens de la rue ; profondeur de la façade depuis la face de la courbe
    dos = t + W.EP if reg["retourne"] else t                               # face du dormant, côté rue
    normal = r["suit"] or r["baie_suit"]
    entre = B.loge(reg) and exterieur(reg)                                 # la tôle tient entre les montants de l'encadrement
    tout, ev = r["net"] if entre else hors_tout(reg), [0.0, 0.0, 0.0, 1.0]            # ev : ce que l'embrasure ajoute à chaque bout, sur la façade

    def ecart(s):
        return ev[0] + (ev[1] - ev[0]) * (s - ev[2]) / (ev[3] - ev[2])

    def en(s, z):                         # point du bloc à la profondeur z sous l'abscisse s du mur
        (x, v), (nx, ny) = g.en(s)
        return x - z * nx, v - z * ny + t

    def a_x(x, z):                        # le même, à x donné
        p, q = x - 3.0, x + 3.0
        for _i in range(50):
            m = (p + q) / 2
            p, q = (m, q) if en(m, z)[0] < x else (p, m)
        return en(p, z)

    def bord(s, z):                       # sur le tableau qui part de l'abscisse s
        return en(s + ecart(s), z) if normal or g.droit else a_x(g.en(s)[0][0] + ecart(s), z)

    def fond(s):                          # sur le dormant
        if r["suit"] or g.droit:
            return en(s, dos)
        return (g.au_plan(s, -dos) if normal else g.en(s)[0][0]), t - dos

    def ligne(f, s0, s1):
        n = 1 if g.droit else 24
        P = [f(s0 + (s1 - s0) * i / n) for i in range(n + 1)]
        if C.droite(P, 1e-6):
            return C.segment(P[0], P[-1])
        T = [(P[min(i + 1, n)][0] - P[max(i - 1, 0)][0], P[min(i + 1, n)][1] - P[max(i - 1, 0)][1]) for i in range(n + 1)]
        T[0], T[-1] = [(4 * b[0] - 3 * a[0] - c[0], 4 * b[1] - 3 * a[1] - c[1]) for a, b, c in (P[:3], [(-q[0], -q[1]) for q in P[:-4:-1]])]
        return C.Cote(P, [(a / math.hypot(a, b), b / math.hypot(a, b)) for a, b in T])

    def bande(f, h, s0, s1):              # contour en plan entre deux lignes
        A, B = ligne(f, s0, s1), ligne(h, s1, s0)
        return C.orienter([A, C.segment(A.pts[-1], B.pts[0]), B, C.segment(B.pts[-1], A.pts[0])])
    out, Y, pire = [], [], 0.0
    y0 = C.boite(tout)[1]
    P, tan, paroi = C.points(tout), math.tan(math.radians(reg["angle_ext"])), B.PAROI if reg["mat_paroi_ext"] and not entre else 0.0
    for b0, b1 in bases(tout):
        ev = [0.0, 0.0, b0, b1]
        if tan:
            S = B.decouper(tout)
            i = min(range(len(S)), key=lambda i: abs(S[i].pts[0][0] - b0) + abs(S[i].pts[-1][0] - b1) + abs(S[i].pts[0][1] - y0) + abs(S[i].pts[-1][1] - y0))
            for q, s in ((0, b0), (1, b1)):
                h = max(0.0, u * (bord(s, facade)[1] - fond(s)[1]))
                if entre and r["suit"]:
                    h = max(0.0, u * (dos - facade))
                large = B.ecarter(S, h * tan, True)[i][-q][0] - s
                ev[q] = large
                for _i in range(8 if entre and h > 1e-6 and not g.droit and not r["suit"] else 0):      # sur un mur courbe, l'arête du montant finit où elle rencontre la façade
                    ev[q] = large * max(0.0, u * (bord(s, facade)[1] - fond(s)[1])) / h
        s0, s1 = b0 + paroi, b1 - paroi
        if exterieur(reg):                             # un côté qui penche vers le dedans, comme au pied d'un triangle : la tôle s'arrête avant l'encadrement
            haut, loin = 2.5 * TOLE, 0.02
            if entre:                                  # les montants la bordent jusqu'au châssis, où la pente la relève
                haut, loin = max(haut, TOLE + min(0.4 * reg["cadre"], PENTE * max([0.0] + [u * (bord(s, facade)[1] - fond(s)[1]) for s in (b0, (b0 + b1) / 2, b1)])) + 1e-3), 0.05
            X = C.sections(P, 1, y0 + haut)
            s0 += max([0.0] + [q - b0 for q in X if q - b0 < loin])
            s1 -= max([0.0] + [b1 - q for q in X if b1 - q < loin])
        S = [s0 + (s1 - s0) * i / 24 for i in range(25)]
        fond_ = [u * (bord(s, facade)[1] - fond(s)[1]) for s in S]
        if min(fond_) < -1e-6:            # le dormant sort de la façade
            continue
        Y += [bord(s, facade)[1] for s in S]
        pire = max([pire] + fond_)

        def nez(z):                       # bord de la tôle à la profondeur z, devant la façade
            f = lambda s: bord(s, z)
            if normal or g.droit or entre or not exterieur(reg):
                return f
            serre = []                    # les montants de l'encadrement partent d'équerre au mur : sur un mur creux ils se resserrent devant la tôle
            for s, i in ((s0, 1), (s1, -1)):
                x, p, q = bord(s, facade)[0], s - 3.0, s + 3.0
                for _i in range(50):
                    m = (p + q) / 2
                    p, q = (m, q) if en(m, facade)[0] < x else (p, m)
                serre.append(i * max(0.0, i * (en(p, z)[0] - f(s)[0])))
            return lambda s: a_x(f(s)[0] + serre[0] + (serre[1] - serre[0]) * (s - s0) / (s1 - s0), z) if any(serre) else f(s)
        avant = nez(facade - u * d)
        out.append((bande(fond, avant, s0, s1), 0.0, TOLE))
        out.append((bande(nez(facade - u * (d - TOLE)), avant, s0, s1), -GOUTTE, 0.0))
        for s, i in ((s0, 1), (s1, -1)):
            x = C.sections(P, 1, y0 + TOLE + RELEVE)          # un tableau qui rentre vers le haut ne laisse pas la place d'un relevé
            if max(fond_) > 0.01 and x and min((q - s) * i for q in x if abs(q - s) < 0.1 or q in (x[0], x[-1])) + paroi < 1e-3:
                out.append((C.orienter([C.segment(a, b) for a, b in (lambda q: zip(q, q[1:] + q[:1]))([fond(s), bord(s, facade), bord(s + i * TOLE, facade), fond(s + i * TOLE)])]),
                            TOLE, TOLE + RELEVE))
    if not out:
        return [], lambda y: 0.0
    p = min(PENTE, 0.4 * reg["cadre"] / max(pire, 1e-6))      # le haut de la tôle reste sous l'ouvrant
    y_bas = (max if u > 0 else min)(Y)
    return out, lambda y: y0 + p * u * (y_bas - y)


def retourner_choix(avant, apres):
    """Ouvertures choisies, quand la fenêtre fait demi-tour : chaque compartiment garde la sienne, paumelles du même côté du mur."""
    if not avant["choix"]:
        return {}
    autre = {W.BATTANT_G: W.BATTANT_D, W.BATTANT_D: W.BATTANT_G, W.OSCILLO_G: W.OSCILLO_D, W.OSCILLO_D: W.OSCILLO_G}
    try:
        A, B = [calculer(dict(r, choix={}))["fenetre"]["compartiments"] for r in (avant, apres)]
    except W.Refus:
        return {}
    milieu = lambda q: (lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2))(C.boite(q["boucle"]))
    out = {}
    for q in A:
        if q["cle"] in avant["choix"]:
            x, y = milieu(q)
            t = avant["choix"][q["cle"]]
            out[min(B, key=lambda p: math.hypot(milieu(p)[0] + x, milieu(p)[1] - y))["cle"]] = autre.get(t, t)
    return out


def _vitrer_autour(reg, w):
    """La fenêtre w, vue de la pièce, avec son imposte et son allège : même épaisseur, même cadre, vitrage fixe."""
    if not reg["imposte"] and not reg["allege_vitree"]:
        return w
    T, V, P = B.panneaux(w["contour"], reg["cadre"], reg["imposte"], reg["allege_vitree"])
    pieces_ = list(w["pieces"])

    def piece(role, c, trous, za, zb, k=None):
        pieces_.append({"role": role, "contour": c, "trous": trous, "z0": za, "z1": zb, "compartiment": k})
    for nom in ("imposte", "allege"):
        if nom in P:
            piece("dormant", C.orienter(P[nom]), V[nom], 0.0, W.EP)
            W._vitrer(piece, V[nom], 0.0, W.EP, nom)
    notes = PB.poser(pieces_, lambda k: reg[k + "_colonnes"] if k in P else None, lambda k: PB.rangs(reg[k + "_rangs"]), reg["petit_bois"], W.PARCLOSE)
    return dict(w, pieces=pieces_, contour=T, notes=w["notes"] + [n for n in notes if n not in w["notes"]], solution=w["solution"] + {(1, 0): u", imposte vitrée", (0, 1): u", allège vitrée", (1, 1): u", imposte et allège vitrées"}[
        bool(reg["imposte"]), bool(reg["allege_vitree"])])


def _calculer(reg):
    tel, g = reg, Guide(reg["guide"])
    dev, reg, net, large = loger(reg)
    r = _dans_sa_baie(tel, reg, g, dev, net)
    r["net"], r["pose"] = net, arrete(tel)
    if large:
        r["constats"].append(u"L'encadrement est plus large que demandé par endroits : l'imposte ou l'allège vitrée prolonge une forme en pointe.")
    return r


def _dans_sa_baie(tel, reg, g, dev, net):
    """tel : réglages demandés ; reg : ceux de la fenêtre dans ce que l'encadrement laisse ; dev, net : son contour développé, seule et hors tout."""
    loge = B.loge(reg)
    tourne = C.miroir if reg["retourne"] else lambda b: b          # vu de la pièce, qui est de l'autre côté
    axe = reg["percement"] == "axe" or B.evasee(reg)               # une embrasure évasée remplace le percement perpendiculaire
    if g.droit:
        w = _vitrer_autour(reg, W.fenetre(tourne(dev), reg))
        b = hors_tout(tel) if loge else tourne(w["contour"])
        return {"fenetre": w, "suit": False, "baie": b, "vide": tourne(w["contour"]), "baie_suit": False, "constats": _butees(w, reg, tourne(b)), "guide": g}
    if reg["chassis"] == "suit":
        w = _vitrer_autour(reg, W.fenetre(tourne(dev), reg, u"un châssis cintré ne pivote pas : choisir le châssis plan"))
        axe = reg["percement"] == "axe" and not B.evasee(reg)
        c = u"Percement parallèle à l'axe impossible avec un châssis cintré : la baie est perpendiculaire au mur." if axe else None
        return {"fenetre": w, "suit": True, "baie": hors_tout(tel) if loge else tourne(w["contour"]), "vide": tourne(w["contour"]), "baie_suit": True, "constats": [c] if c else [], "guide": g}
    x0, _y0, x1, _y1 = C.boite(contour(tel))
    for s in (x0, x1):
        if g.en(s)[1][1] < 0.35:
            raise W.Refus(u"le mur tourne trop sur la largeur de cette fenêtre pour un châssis plan : choisir « Suit le mur », ou une fenêtre moins large.")
    aplat = lambda b: C.transformer(b, lambda s, y: (g.en(s)[0][0], y))
    if axe:
        plan = aplat(dev)
    else:                                 # la baie s'évase ou se resserre : le châssis tient dans sa partie étroite
        L = [C.transformer(dev, lambda s, y, z=z: (g.au_plan(s, -reg["retrait"] - z), y)) for z in (0.0, W.EP)]
        plan = min(L, key=lambda b: C.boite(b)[2] - C.boite(b)[0])
    w = _vitrer_autour(reg, W.fenetre(tourne(plan), reg))
    trou = tourne(w["contour"]) if not loge else aplat(hors_tout(tel)) if axe else hors_tout(tel)
    notes = _butees(w, reg, tourne(trou))
    if axe and reg["percement"] != "axe":
        notes.append(u"Embrasure évasée : les parois partent du châssis, et non perpendiculairement au mur.")
    E = [g.en(x0 + (x1 - x0) * i / 40)[0][1] for i in range(41)]
    I = [g.en(x0 + (x1 - x0) * i / 40)[0][1] - reg["mur"] * g.en(x0 + (x1 - x0) * i / 40)[1][1] for i in range(41)]
    dehors, dedans = -reg["retrait"] - min(E), max(I) - (-reg["retrait"] - W.EP)
    fleche = max(E) - min(E)
    if fleche > reg["mur"]:
        notes.append(u"Le mur s'écarte de %.0f cm du châssis plan, plus que son épaisseur (%.0f cm) : préférer « Suit le mur »." % (100 * fleche, 100 * reg["mur"]))
    elif max(dehors, dedans) > 1e-3:
        facade = (dehors > 1e-3) != reg["retourne"]
        notes.append(u"Le châssis plan %s de %.0f cm : %s le retrait, ou « Suit le mur »." % (
            u"sort de la façade" if facade else u"dépasse à l'intérieur", math.ceil(100 * (dehors if dehors > 1e-3 else dedans)),
            u"augmenter" if dehors > 1e-3 else u"réduire"))
    return {"fenetre": w, "suit": False, "baie": trou if axe else hors_tout(tel), "vide": tourne(w["contour"]) if axe else net, "baie_suit": not axe, "constats": notes, "guide": g}


def _butees(w, reg, trou):
    """Un battant ouvert dans l'épaisseur du mur bute contre une embrasure plus basse que lui du côté des paumelles : jusqu'où il s'ouvre."""
    libre = reg["retrait"] if reg["retourne"] else reg["mur"] - reg["retrait"] - W.EP
    dedans = B.loge(reg) and reg["encadrement"] in ("int", "deux")
    libre += reg["enc_saillie"] if dedans else 0.0
    if libre < 0.01:
        return []
    out, P, tan = [], C.points(trou if B.loge(reg) and not dedans else w["contour"]), math.tan(math.radians(reg["angle_int"]))
    for q in w["compartiments"]:
        s = {W.BATTANT_G: "g", W.OSCILLO_G: "g", W.BATTANT_D: "d", W.OSCILLO_D: "d"}.get(q["retenu"])
        if s is None:
            continue
        V, K = W._tourner(C.points(C.decaler(q["boucle"], W.JEU)[0]), s), W._tourner(P, s)
        ax = min(p[0] for p in V)
        coupes = [(x - ax, C.sections(K, 1, y)) for x, y in V[::max(1, len(V) // 60)] for y in [y] if x - ax > 0.02]
        angle = 90
        for a in range(5, 91, 5):
            c, z = math.cos(math.radians(a)), math.sin(math.radians(a))
            if any(d * z < libre and D and not any(u - 1e-4 <= ax + d * c + d * z * tan and ax + d * c - d * z * tan <= v + 1e-4 for u, v in zip(D[::2], D[1::2])) for d, D in coupes):
                angle = a - 5
                break
        q["angle"] = angle
        out.append(angle)
    if min(out or [90]) >= 80:
        return []
    return [u"Ouvert, un battant bute contre l'embrasure à %d° ; pour l'ouvrir en grand, rapprocher le châssis de l'intérieur (retrait de %.0f cm)." % (
        min(out), 0 if reg["retourne"] else 100 * (reg["mur"] - W.EP))]


def baie(reg, r, pied=None, debords=(0.0, 0.0)):
    """Volume à retirer : (contour, y intérieur, y extérieur), y depuis la face extérieure du mur au milieu de la baie.
    pied : hauteur du pied du mur ; une baie qui l'atteint descend dessous."""
    b = r["baie"]
    x0, y0, x1, _y1 = C.boite(b)
    if pied is not None and abs(y0 - pied) < SOUS_LE_PIED:
        out = []
        for c in b:
            if c.droit and abs(c.pts[0][1] - y0) < 1e-6 and abs(c.pts[1][1] - y0) < 1e-6:
                p, q, z = c.pts[0], c.pts[1], pied - SOUS_LE_PIED
                out += [C.segment(p, (p[0], z)), C.segment((p[0], z), (q[0], z)), C.segment((q[0], z), q)]
            else:
                out.append(c)
        b = C._coller([C.Cote(c.pts, c.tan, c.droit, "v%.6f" % c.pts[0][0] if c.droit and abs(c.pts[0][0] - c.pts[1][0]) < 1e-9 else None) for c in out])
    a, z = -reg["mur"] - RECOUVRE, RECOUVRE
    if not r["baie_suit"]:
        g, d = r["guide"], C.boite(hors_tout(reg))
        if B.evasee(reg) and not g.droit:              # la baie s'élargit : le mur est regardé plus loin
            q = max(reg["mur"], reg["retrait"]) * math.tan(math.radians(max(reg["angle_int"], reg["angle_ext"])))
            d = (d[0] - q, d[1], d[2] + q, d[3])
        for i in range(21):
            (_x, y), (_n, ny) = g.en(d[0] + (d[2] - d[0]) * i / 20)
            a, z = min(a, y - reg["mur"] / ny - RECOUVRE), max(z, y + RECOUVRE)
        a, z = a - debords[1], z + debords[0]
    return b, a, z


def coupe(reg, r=None):
    """Plan de la fenêtre dans son mur, à mi-hauteur : {"mur": [contours], "pieces": [(rôle, contour)], "courbe": [points]} ; x le long du mur,
    y vers la face de la courbe, qui est en haut. Lève Refus. r : ce que rend calculer, s'il est déjà connu."""
    r = r or calculer(reg)
    g, e, t = r["guide"], reg["mur"], reg["retrait"]
    b = C.boite(contour(reg))
    y, loin = (b[1] + b[3]) / 2, 0.35 + max([0.0] + [reg["mur"] * math.tan(math.radians(reg[c])) for c in ("angle_int", "angle_ext")]) + (reg["enc_largeur"] if reg["encadrement"] != "aucun" else 0.0)

    def en(s, z):
        (x, v), (nx, ny) = g.en(s)
        return x - z * nx, v - z * ny

    def abscisse(x, z):                       # où la face à la profondeur z passe en x
        p, q = b[0] - loin, b[2] + loin
        for _i in range(40):
            m = (p + q) / 2
            p, q = (m, q) if en(m, z)[0] < x else (p, m)
        return p
    D = C.sections(C.points(r["baie"]), 1, y)
    bords = [(s, s) if r["baie_suit"] or g.droit else (abscisse(s, 0), abscisse(s, e)) for s in D]
    bords = [(b[0] - loin,) * 2] + bords + [(b[2] + loin,) * 2]
    file = lambda s0, s1, z: [en(s0 + (s1 - s0) * i / 24, z) for i in range(25)]
    mur = [file(a0, b0, 0) + file(b1, a1, e) for (a0, a1), (b0, b1) in zip(bords[::2], bords[1::2])]
    if B.evasee(reg):
        N = [[]] + [[en(s, z) if r["suit"] or g.droit else (s, -z) for z in (t, t + W.EP)] for s in D] + [[]]
        J = [C.sections([p for L in r["faces"][q] for p in L[:-1]], 1, y) if q in r["faces"] else None for q in (True, False)]
        if all(q is None or len(q) == len(D) for q in J):
            bords = [bords[0]] + [tuple(q[i] if q is not None else o for q, o in zip(J, v)) for i, v in enumerate(bords[1:-1])] + [bords[-1]]
            mur = [file(a0, b0, 0) + nb + file(b1, a1, e) + na[::-1] for (a0, a1), (b0, b1), na, nb in zip(bords[::2], bords[1::2], N[::2], N[1::2])]
    P = []
    for p in r["pieces"]:
        c = C.points(p["contour"])
        if p["role"] in ("poignee", "paumelle"):       # montrées même si la coupe ne les traverse pas
            S = [min(q[0] for q in c), max(q[0] for q in c)]
        else:
            S = sorted(C.sections(c, 1, y) + [s for q in p["trous"] for s in C.sections(C.points(q), 1, y)])
        for s0, s1 in zip(S[::2], S[1::2]):
            if r["suit"]:
                P.append((p["role"], file(s0, s1, t + p["z0"]) + file(s1, s0, t + p["z1"])))
            else:
                P.append((p["role"], [(s0, -t - p["z0"]), (s1, -t - p["z0"]), (s1, -t - p["z1"]), (s0, -t - p["z1"])]))
    P = [("bavette", [(x, v - t) for x, v in C.points(c)]) for c, h0, _h1 in r["bavette"] if h0 == 0.0] + P
    for q in r["barres"]:
        L = q["rives"]
        for i in range(len(L[0]) - 1):
            h, k = L[0][i][2] - y, L[0][i + 1][2] - y
            if h * k <= 0 and h != k:
                f = h / (h - k)
                P.append((q["role"], [(m[i][0] + f * (m[i + 1][0] - m[i][0]), m[i][1] + f * (m[i + 1][1] - m[i][1]) - t) for m in L]))
    return {"mur": mur, "pieces": P, "courbe": file(bords[1][0], bords[-2][0], 0)}
