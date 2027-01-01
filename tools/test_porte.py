# -*- coding: utf-8 -*-
"""Essai du calcul de l'outil Porte, sans Rhino : jeux, sens, passage libre, trou, et aucune pièce qui en traverse une autre, porte fermée, entrouverte
et ouverte jusqu'à sa butée.

    python3 -B tools/test_porte.py            (1 min environ)

Les pièces sont remplies de points, et chaque point est cherché dans les autres pièces et dans le mur : ce contrôle ne reprend pas le calcul de
l'outil. Les volumes de Rhino sont contrôlés par tools/test_porte_pose.py."""
from __future__ import division, print_function
import itertools
import math
import multiprocessing
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(ICI, "..", "rhino"), os.path.join(ICI, "..")]
import fenetre_contour as C
import porte_plan as P

EPS = 4e-4
fautes, faits = [], [0]


def controle(ok, message):
    faits[0] += 1
    if not ok and message not in fautes:
        fautes.append(message)


def vers_xyz(axe, u, v, a):
    return {"y": (u, a, v), "z": (u, v, a), "x": (a, u, v)}[axe]


def vers_uva(axe, q):
    x, y, z = q
    return {"y": (x, z, y), "z": (x, y, z), "x": (y, z, x)}[axe]


class Volume(object):
    """Une pièce, qu'on remplit de points et où l'on cherche un point."""

    def __init__(self, p):
        self.p, self.nom = p, p["role"]
        if p["genre"] == "plaque":
            self.P, self.T = C.points(p["contour"]), [C.points(t) for t in p["trous"]]
            x0, z0, x1, z1 = C.boite(p["contour"])
            n = [max(3, min(30, int(d / 0.02))) for d in (x1 - x0, z1 - z0)]
            G = [(x0 + (x1 - x0) * (i + 0.5) / n[0], z0 + (z1 - z0) * (k + 0.5) / n[1]) for i in range(n[0]) for k in range(n[1])]
            e = 6e-4
            G += [(x, z) for x in (x0 + e, x1 - e) for z in [z0 + e + (z1 - z0 - 2 * e) * k / 12 for k in range(13)]]
            G += [(x, z) for z in (z0 + e, z1 - e) for x in [x0 + e + (x1 - x0 - 2 * e) * k / 12 for k in range(13)]]
            G = [q for q in G if self._dans_contour(q)]
            h = p["a1"] - p["a0"]
            A = [p["a0"] + min(6e-4, h / 3), p["a0"] + h / 2, p["a1"] - min(6e-4, h / 3)]
            self.pts = [vers_xyz(p["axe"], u, v, a) for u, v in G for a in A]
            B = [vers_xyz(p["axe"], u, v, a) for u in (x0, x1) for v in (z0, z1) for a in (p["a0"], p["a1"])]
        elif p["genre"] == "barre":
            R, self.pts, self.H = p["rives"], [], []
            pas = max(1, (len(R[0]) - 1) // 24)
            K = list(range(0, len(R[0]) - 1, pas)) + [len(R[0]) - 1]
            for i, j in zip(K, K[1:]):
                A, Z = [r[i] for r in R], [r[j] for r in R]
                self.H.append(self._hexa(A, Z))
                m = 5 if len(R[0]) > 2 else 40
                for s in range(m):
                    S = [tuple(a + (b - a) * (s + 0.5) / m for a, b in zip(p_, q_)) for p_, q_ in zip(A, Z)]
                    for u, v in itertools.product((0.06, 0.5, 0.94), repeat=2):
                        self.pts.append(tuple((1 - v) * ((1 - u) * S[0][c] + u * S[1][c]) + v * ((1 - u) * S[3][c] + u * S[2][c]) for c in range(3)))
            B = [q for r in R for q in r]
        elif p["genre"] == "tournee":
            (x, z), self.pts = p["centre"], []
            for (r0, y0), (r1, y1) in zip(p["profil"], p["profil"][1:]):
                r, y = (r0 + r1) / 2 * 0.95, (y0 + y1) / 2
                self.pts += [(x + r * math.cos(a), y, z + r * math.sin(a)) for a in [i * math.pi / 4 for i in range(8)]]
            m = max(r for r, _y in p["profil"])
            Y = [y for _r, y in p["profil"]]
            B = [(x + a, y, z + b) for a in (-m, m) for b in (-m, m) for y in (min(Y), max(Y))]
        else:
            x0, y0, z0, x1, y1, z1 = p["boite"]
            B = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
            self.pts = []
        self.boite = [(min(q[i] for q in B), max(q[i] for q in B)) for i in range(3)]

    def _dans_contour(self, q, e=0.0):
        if not C.dedans(q, self.P) or any(C.dedans(q, t) for t in self.T):
            return False
        return not e or min(C.distance(q, L) for L in [self.P] + self.T) > e

    def _hexa(self, A, Z):
        m = [sum(q[c] for q in A + Z) / 8 for c in range(3)]
        out = []
        for F in [A, Z] + [[A[i], A[(i + 1) % 4], Z[(i + 1) % 4], Z[i]] for i in range(4)]:
            u, v = [b - a for a, b in zip(F[0], F[2])], [b - a for a, b in zip(F[1], F[3])]
            n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            l = math.sqrt(sum(x * x for x in n))
            if l < 1e-12:
                continue
            n = [x / l for x in n]
            c = [sum(q[k] for q in F) / 4 for k in range(3)]
            if sum(a * (b - d) for a, b, d in zip(n, m, c)) > 0:
                n = [-x for x in n]
            out.append((n, sum(a * b for a, b in zip(n, c))))
        return out

    def contient(self, q):
        if any(x < a + EPS or x > b - EPS for x, (a, b) in zip(q, self.boite)):
            return False
        p = self.p
        if p["genre"] == "plaque":
            u, v, a = vers_uva(p["axe"], q)
            return p["a0"] + EPS < a < p["a1"] - EPS and self._dans_contour((u, v), EPS)
        if p["genre"] == "barre":
            return any(all(sum(a * b for a, b in zip(n, q)) < d - EPS for n, d in H) for H in self.H)
        if p["genre"] == "tournee":
            d = math.hypot(q[0] - p["centre"][0], q[2] - p["centre"][1])
            return any(min(y0, y1) < q[1] < max(y0, y1) and d < min(r0, r1) - EPS for (r0, y0), (r1, y1) in zip(p["profil"], p["profil"][1:]))
        return False


def envers(m, q):
    if m is None:
        return q
    return P.deplacer(("glisse", -m[1]) if m[0] == "glisse" else ("pivote", m[1], -m[2]), q)


def dans_le_mur(reg, r):
    """Fonction (x, y, z) -> vrai si le point est dans la matière du mur, une fois percé."""
    g, t, e = r["guide"], r["retrait"], reg["mur"]
    T = [(C.points(b), y0, y1) for b, y0, y1 in P.trou(reg, r)]

    def f(q):
        x, y, z = q
        y -= t                                  # depuis la face, au milieu
        if g.droit:
            d = -y
        else:
            s = g.r
            d = (abs(s) - math.hypot(x, y + s)) * (1 if s > 0 else -1)
        if not EPS < d < e - EPS or z < 0:
            return False
        return not any(y0 - EPS < q[1] < y1 + EPS and (C.dedans((x, z), b) or C.distance((x, z), b) < EPS) for b, y0, y1 in T)
    return f


def traversees(reg, r, mouvements):
    V = [Volume(p) for p in r["pieces"]]
    M = [mouvements.get(v.p["vantail"]) if v.p["vantail"] is not None else None for v in V]
    mur, out = dans_le_mur(reg, r), set()
    boites = []
    for v, m in zip(V, M):
        Q = [P.deplacer(m, q) for q in itertools.product(*v.boite)]
        boites.append([(min(q[i] for q in Q), max(q[i] for q in Q)) for i in range(3)])
    bouge = len([m for m in M if m is not None and abs(m[-1]) > 1e-9]) > 0
    for i, v in enumerate(V):
        pts = [P.deplacer(M[i], q) for q in v.pts]
        if any(mur(q) for q in pts):
            out.add((v.nom, u"mur"))
        for j, w in enumerate(V):
            if i == j or bouge and v.p["vantail"] == w.p["vantail"] or any(a[1] <= b[0] + EPS or b[1] <= a[0] + EPS for a, b in zip(boites[i], boites[j])):
                continue
            for q in pts:
                if w.contient(envers(M[j], q)):
                    out.add(tuple(sorted((v.nom, w.nom))))
                    break
    return out


CAS = []


def essai(nom, **k):
    CAS.append((nom, k))


def un_cas(q):
    """Une porte, fermée puis à quatre ouvertures. Rend (contrôles faits, fautes)."""
    nom, k = q
    del fautes[:]
    faits[0] = 0
    reg = P.normaliser(k)
    try:
        r = P.calculer(reg)
    except P.Refus as ex:
        return 1, [u"%s : refusée, %s" % (nom, ex)]
    controle(all(v["l"] > 0.1 for v in r["vantaux"]), nom + " : vantail absent")
    poses = [("fermée", dict((v["rang"], None) for v in r["vantaux"]))]
    for part in ((0.06, 0.35, 0.7, 1.0) if reg["type"] in P.BATTANTES else (0.5, 1.0)):
        m = {}
        for v in r["vantaux"]:
            if v["axe"]:
                a = part * v["maxi"]
                m[v["rang"]] = ("pivote", v["axe"], r["sens"] * v["s"] * math.radians(a)) if v["rang"] == 0 or a > 25 else None
            else:
                m[v["rang"]] = ("glisse", part * v["course"])
        if m:
            poses.append(("ouverte à %d %%" % (100 * part), m))
    for quoi, m in poses:
        t = traversees(reg, r, m)
        controle(not t, u"%s, %s : %s" % (nom, quoi, u", ".join(u"%s dans %s" % q for q in sorted(t))))
    return faits[0], list(fautes)


if __name__ == "__main__":
    t0 = time.time()
    base = []
    for t, _l in P.TYPES:
        for main in ("gauche", "droite"):
            for mv in ("pousse", "tire"):
                base.append((u"%s %s %s" % (t, main, mv), dict(type=t, main=main, mouvement=mv, rail="devant" if mv == "tire" else "derriere", mur=0.10)))
    for nom, k in base:
        essai(nom, **k)
    for d, _l in P.DECORS:
        for t in ("battante", "double", "applique", "galandage"):
            essai(u"%s %s" % (t, d), type=t, decor=d, rangs=3, colonnes=2, mur=0.12)
    for f in ("cintre", "anse"):
        for t in ("battante", "double", "applique", "passage"):
            for d in ("panneaux", "vitre", "persienne"):
                essai(u"%s %s %s" % (t, f, d), type=t, forme=f, decor=d, mur=0.15, mouvement="tire")
    for p, _l in P.POIGNEES:
        for t in ("battante", "double", "applique", "galandage"):
            essai(u"%s poignée %s" % (t, p), type=t, poignee=p)
    for u in ("interieur", "entree"):
        for lat in ("aucun", "gauche", "droite", "deux"):
            for imp in (0.0, 0.4):
                for t in ("battante", "double"):
                    essai(u"%s %s latéral %s imposte %s" % (t, u, lat, imp), **dict(P.USAGE[u], type=t, usage=u, lateral=lat, imposte=imp, mur=0.20 if u == "interieur" else 0.35))
    essai(u"imposte cintrée", forme="cintre", type="double", imposte=1.0, h_vantail=2.1, mur=0.4)
    for guide in ("arc 4", "arc -4", "arc 9"):
        for mv in ("pousse", "tire"):
            for t in ("battante", "double", "passage"):
                for f in ("rectangle", "cintre"):
                    essai(u"%s %s, mur courbe %s, %s" % (t, f, guide, mv), type=t, forme=f, guide=guide, mouvement=mv, mur=0.30)
    for lieu in ("face", "axe", "dos"):
        for mur in (0.15, 0.4):
            for eb in (True, False):
                essai(u"place %s, mur %s, ébrasement %s" % (lieu, mur, eb), place=lieu, mur=mur, ebrasement=eb)
    for w in (0.4, 0.63, 1.2):
        essai(u"vantail de %s" % w, vantail=w)
    essai(u"vantaux inégaux", type="double", egaux=False, semi=0.35)

    # passage libre : remesuré sur les pièces du plan, vantail à 90°
    for nom, k in base:
        reg = P.normaliser(dict(k, angle=90.0, ouvre2=True, course=100.0, poignee="aucune" if k["type"] in P.BATTANTES else "cuvette"))
        r = P.calculer(reg)
        X = []
        # un fil tendu à travers la baie, à toute profondeur : ce qui l'arrête
        q = P.coupe(reg, r, 1.3)["pieces"]
        x0, _z, x1, _h = C.boite(r["baie"])
        libre = [x0 + (x1 - x0) * i / 4000 for i in range(4001)]
        for role, _v, poly in q:
            if role in ("bati", "battue", "vantail", "battement", "ebrasement"):
                a, b = min(p[0] for p in poly), max(p[0] for p in poly)
                X.append((a, b))
        libre = [x for x in libre if not any(a <= x <= b for a, b in X)]
        controle(libre and abs(libre[-1] - libre[0] - r["passage"]["largeur"]) < 1.5e-3, u"%s : passage annoncé %.3f, mesuré %.3f" % (nom, r["passage"]["largeur"], libre[-1] - libre[0] if libre else 0))
        controle(r["passage"]["largeur"] < reg["l"], nom + " : passage plus large que le trou")
    # sens : où va la rive libre
    for main, mv in itertools.product(("gauche", "droite"), ("pousse", "tire")):
        reg = P.normaliser(dict(main=main, mouvement=mv, angle=90.0))
        r = P.calculer(reg)
        v = r["vantaux"][0]
        libre = P.deplacer(r["mouvements"][0], (v["axe"][0] + v["s"] * v["l"], 0.0, 1.0))
        controle((libre[1] > 0.5) == (mv == "tire") and (libre[1] < -0.5) == (mv == "pousse"), u"%s %s : la porte s'ouvre du mauvais côté" % (main, mv))
        controle((v["axe"][0] > 0) == (main == "gauche"), u"%s : paumelles du mauvais côté" % main)          # devant la face on regarde vers -y : la gauche est en +x
    # jeux
    for j, jb in ((0.003, 0.008), (0.005, 0.015)):
        reg = P.normaliser(dict(jeu=j, jeu_bas=jb))
        r = P.calculer(reg)
        c = C.boite(r["vantaux"][0]["contour"])
        b = C.boite(r["baie"])
        controle(abs(c[1] - jb) < 1e-6, u"jeu sous la porte : %.4f" % c[1])
        controle(abs((b[2] - reg["bati"]) - c[2] - P.jeu(reg)) < 1e-6 and P.jeu(reg) >= j - 1e-9, u"jeu latéral")
        controle(abs(c[2] - c[0] - reg["vantail"]) < 1e-6 and abs(c[3] - c[1] - reg["h_vantail"]) < 1e-6, u"vantail : %s" % (c,))
    # trou : jusqu'au pied, et le caisson du galandage
    for t, n in (("battante", 1), ("galandage", 2)):
        r = P.normaliser(dict(type=t))
        T = P.trou(r, P.calculer(r))
        controle(len(T) == n and all(C.boite(q[0])[1] < -0.01 for q in T), t + " : trou")
        controle(T[0][1] < -r["mur"] and T[0][2] > 0, t + " : le trou ne traverse pas")
    # réglages : stables, tailles, usage, refus
    for nom, k in base:
        a = P.normaliser(k)
        controle(P.normaliser(a) == a, nom + " : réglages instables")
    a = P.normaliser(dict(taille="93"), change="taille")
    controle(a["vantail"] == 0.93 and a["taille"] == "93", "taille 93")
    controle(P.normaliser(dict(a, vantail=0.9))["taille"] == "libre", "taille libre")
    controle(P.normaliser(dict(usage="entree"), change="usage")["seuil"], "entrée : seuil")
    for k, mot in ((dict(type="galandage", mur=0.07), "mince"), (dict(type="applique", guide="arc 5", mur=0.2), "droit"), (dict(imposte=0.3, lateral="deux", forme="cintre", vantail=0.83), None)):
        try:
            P.calculer(P.normaliser(k))
            controle(mot is None, u"refus attendu : %s" % mot)
        except P.Refus as ex:
            controle(mot is None or mot in u"%s" % ex, u"refus inattendu : %s" % ex)
    # plan du sens : on se tient en bas ; ce qu'on pousse s'éloigne vers le haut, ce qu'on tire descend, et la gauche est à gauche
    import porte_habillage as PH
    milieu = lambda L, i: (min(q[i] for q in L) + max(q[i] for q in L)) / 2
    for main in ("gauche", "droite"):
        for mouvement in ("pousse", "tire"):
            d, _mots = PH.plan(dict(P.DEFAUTS, main=main, mouvement=mouvement), 440.0, 216.0)
            murs, v = [q for f in d if f[2] == "beton" for q in f[1]], [q for f in d if f[3] == "vantail" for q in f[1]]
            controle((milieu(v, 1) < milieu(murs, 1)) == (mouvement == "pousse"), u"plan : porte %s du mauvais côté" % mouvement)
            controle((milieu(v, 0) < milieu(murs, 0)) == (main == "gauche"), u"plan : paumelles à %s, vantail de l'autre côté" % main)
    # une courbe : un cintre décalé, relu comme si l'utilisateur l'avait tracé
    import fenetre_formes as F
    b = F.prete("cintre", 1.1, 2.4)
    for t in ("battante", "double", "applique", "passage"):
        k = dict(type=t, forme="courbe", contour=C.coder(b), mur=0.2, decor="panneaux")
        essai(u"%s d'après une courbe" % t, **k)
        controle(abs(C.boite(P.calculer(P.normaliser(k))["baie"])[2] - 0.55) < 1e-4, t + " : la baie n'est pas la courbe")
    ici = [faits[0]], list(fautes)
    T = multiprocessing.Pool(4)
    R = T.map(un_cas, CAS, 1)
    T.close()
    faits[0] = ici[0][0] + sum(q[0] for q in R)
    fautes[:] = ici[1] + [f for q in R for f in q[1]]
    print("%d contrôles, %d faute(s), %.0f s" % (faits[0], len(fautes), time.time() - t0))
    for f in fautes:
        print("  " + f)
    sys.exit(1 if fautes else 0)
