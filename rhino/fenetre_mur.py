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
import fenetre_formes as F
import fenetre_plan as W

VERSION = "1"
RECOUVRE = 0.01         # de combien les volumes retirés dépassent du mur, de chaque côté
SOUS_LE_PIED = 0.02
COURBE = "courbe"       # forme : celle que l'utilisateur a dessinée
CHASSIS = [("plane", u"Plan (il peut s'ouvrir)"), ("suit", u"Suit le mur (cintré, fixe)")]
PERCEMENTS = [("axe", u"Parallèle à l'axe de la fenêtre"), ("normal", u"Perpendiculaire au mur en chaque point")]

DEFAUTS = dict(W.DEFAUTS, forme="rectangle", l=1.2, h=1.35, contour="", guide="", mur=0.30, retourne=False, chassis="plane", percement="axe",
               mat_cadre="blanc", mat_vitrage="clair")
TAILLES = {"rectangle": (1.2, 1.35), "cintre": (1.2, 1.6), "anse": (1.2, 1.45), "rond": (1.0, 1.0), "carre_arrondi": (1.1, 1.1), "goutte": (1.0, 1.4),
           "feuille": (0.8, 1.5)}


def normaliser(v, matieres=None):
    """Réglages complets et cohérents. matieres : {réglage: [codes permis]}."""
    r = dict((c, v.get(c, d)) for c, d in DEFAUTS.items())
    if r["forme"] not in [f for f, _n in F.FORMES] and not (r["forme"] == COURBE and r["contour"]):
        r["forme"] = "rectangle"
    r["l"], r["h"] = min(max(float(r["l"]), 0.25), 12.0), min(max(float(r["h"]), 0.25), 8.0)
    if r["forme"] in F.RONDES:
        r["h"] = r["l"]
    if r["forme"] == "feuille":
        r["l"] = min(r["l"], r["h"])
    r["cadre"] = min(max(float(r["cadre"]), 0.03), 0.20)
    r["retrait"] = max(0.0, float(r["retrait"]))
    r["mur"], r["retourne"] = float(r["mur"]), bool(r["retourne"])
    r["vantaux"] = min(max(int(r["vantaux"]), 1), 8)
    r["traverses"] = u"%s" % r["traverses"]
    r["choix"] = dict((k, t) for k, t in (r["choix"] or {}).items() if t in W.NOMS)
    for c, L in (("decoupage", W.DECOUPAGES), ("chassis", CHASSIS), ("percement", PERCEMENTS)):
        if r[c] not in [q[0] for q in L]:
            r[c] = DEFAUTS[c]
    for c, L in (matieres or {}).items():
        if r[c] not in L:
            r[c] = DEFAUTS[c]
    return dict((c, round(x, 6) if isinstance(x, float) else x) for c, x in r.items())


def contour(reg):
    """Contour développé, dans le sens direct."""
    return C.orienter(C.decoder(reg["contour"])) if reg["forme"] == COURBE else F.prete(reg["forme"], reg["l"], reg["h"])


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


def calculer(reg):
    """La fenêtre et sa baie, d'après des réglages normalisés. Lève fenetre_plan.Refus.
      fenetre     ce que rend fenetre_plan.fenetre, vu de la pièce
      pieces      les mêmes pièces dans le repère du mur : (x ou s, y, z depuis la face du dormant tournée vers la courbe)
      suit        vrai : les pièces sont développées, à cintrer le long du guide
      baie        contour de la baie ; baie_suit : vrai si elle est développée, à cintrer
      constats    [phrases] propres au mur ; angles {compartiment: degrés d'ouverture avant l'embrasure}"""
    r = _calculer(reg)
    P = r["fenetre"]["pieces"]
    if reg["retourne"]:
        P = [dict(p, contour=C.miroir(p["contour"]), trous=[C.miroir(t) for t in p["trous"]], z0=W.EP - p["z1"], z1=W.EP - p["z0"]) for p in P]
    r["pieces"] = P
    return r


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


def _calculer(reg):
    dev, g = contour(reg), Guide(reg["guide"])
    tourne = C.miroir if reg["retourne"] else lambda b: b          # vu de la pièce, qui est de l'autre côté
    if g.droit:
        w = W.fenetre(tourne(dev), reg)
        return {"fenetre": w, "suit": False, "baie": tourne(w["contour"]), "baie_suit": False, "constats": _butees(w, reg), "guide": g}
    if reg["chassis"] == "suit":
        w = W.fenetre(tourne(dev), reg, u"un châssis cintré ne pivote pas : choisir le châssis plan")
        axe = reg["percement"] == "axe"
        c = u"Percement parallèle à l'axe impossible avec un châssis cintré : la baie est perpendiculaire au mur." if axe else None
        return {"fenetre": w, "suit": True, "baie": tourne(w["contour"]), "baie_suit": True, "constats": [c] if c else [], "guide": g}
    x0, y0, x1, y1 = C.boite(dev)
    for s in (x0, x1):
        if g.en(s)[1][1] < 0.35:
            raise W.Refus(u"le mur tourne trop sur la largeur de cette fenêtre pour un châssis plan : choisir « Suit le mur », ou une fenêtre moins large.")
    if reg["percement"] == "axe":
        plan = C.transformer(dev, lambda s, y: (g.en(s)[0][0], y))
    else:                                 # la baie s'évase ou se resserre : le châssis tient dans sa partie étroite
        L = [C.transformer(dev, lambda s, y, z=z: (g.au_plan(s, -reg["retrait"] - z), y)) for z in (0.0, W.EP)]
        plan = min(L, key=lambda b: C.boite(b)[2] - C.boite(b)[0])
    w = W.fenetre(tourne(plan), reg)
    notes = _butees(w, reg)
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
    return {"fenetre": w, "suit": False, "baie": plan if reg["percement"] == "axe" else dev, "baie_suit": reg["percement"] == "normal", "constats": notes, "guide": g}


def _butees(w, reg):
    """Un battant ouvert dans l'épaisseur du mur bute contre une embrasure plus basse que lui du côté des paumelles : jusqu'où il s'ouvre."""
    libre = reg["retrait"] if reg["retourne"] else reg["mur"] - reg["retrait"] - W.EP
    if libre < 0.01:
        return []
    out, P = [], C.points(w["contour"])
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
            if any(d * z < libre and D and not any(u - 1e-4 <= ax + d * c <= v + 1e-4 for u, v in zip(D[::2], D[1::2])) for d, D in coupes):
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
        g, d = r["guide"], C.boite(contour(reg))
        for i in range(21):
            (_x, y), (_n, ny) = g.en(d[0] + (d[2] - d[0]) * i / 20)
            a, z = min(a, y - reg["mur"] / ny - RECOUVRE), max(z, y + RECOUVRE)
        a, z = a - debords[1], z + debords[0]
    return b, a, z


def coupe(reg):
    """Plan de la fenêtre dans son mur, à mi-hauteur : {"mur": [contours], "pieces": [(rôle, contour)], "courbe": [points]} ; x le long du mur,
    y vers la face de la courbe, qui est en haut. Lève Refus."""
    r = calculer(reg)
    g, e, t = r["guide"], reg["mur"], reg["retrait"]
    b = C.boite(contour(reg))
    y, loin = (b[1] + b[3]) / 2, 0.35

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
    return {"mur": mur, "pieces": P, "courbe": file(bords[1][0], bords[-2][0], 0)}
