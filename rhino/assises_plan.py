# -*- coding: utf-8 -*-
"""Places des sièges autour d'un plateau : calcul en Python pur, sans Rhino (essai : tools/test_assises.py).

    places(contour, reglages, pieds) -> {"places": [...], "par_cote": [...], "mode": "cotes" | "contour", "messages": [...]}

contour : points (x, y) en mètres, ou {"pts", "forme"} (pieds_plan.contour) : le bord du plateau.
Un contour à angles (polygone de MAX_COTES côtés au plus) est servi côté par côté : nombre automatique d'après la
largeur d'une place, ou fixé à la main ; un côté peut rester vide (table contre un mur), les bouts d'une table
rectangulaire aussi. Les sièges sont répartis également sur leur côté, et tenus à l'écart des angles pour que deux
sièges de côtés voisins ne se touchent pas. Un contour sans angle (rond, ovale, forme libre) reçoit ses sièges à
intervalles égaux le long du bord.

Une place : {"p": (x, y) où arrive l'avant du siège, "avant": (dx, dy) vers la table, "bord": (x, y) sur le bord,
"cote": numéro du côté (0 pour un contour sans angle), "tire": siège tiré, "recul": distance du bord à l'avant du
siège (négative : glissé sous le plateau), "gene": un pied de table l'a fait déplacer ou reculer}.

pieds : [(x, y, rayon)] des pieds de la table. Un siège qui tomberait sur un pied est glissé le long de son côté
s'il en a la place, sinon reculé jusqu'au pied ; dans les deux cas un message le dit.
"""
from __future__ import division, print_function, absolute_import
import math
import pieds_plan as PL

MAX_COTES = 8          # au-delà, ou pour une courbe, on répartit le long du contour
JEU = 0.05             # entre un siège et un angle, un pied de table ou son voisin
AUTO = -1              # nombre d'un côté : automatique
DEFAUTS = {
    "mode": "auto",        # "auto" : d'après la largeur d'une place ; "main" : cotes (ou nombre, sans angle)
    "place": 0.60,         # largeur d'une place
    "bouts": True,         # sièges en bout d'une table rectangulaire
    "cotes": (),           # mode "main" : nombre par côté (AUTO : automatique, 0 : vide)
    "nombre": 0,           # contour sans angle, mode "main" : nombre de sièges (0 : automatique)
    "depart": 0.0,         # contour sans angle : position du premier siège, en degrés autour du centre
    "recul": -0.10,        # du bord du plateau à l'avant du siège ; négatif : glissé dessous
    "alterne": False,      # un siège sur deux tiré
    "tirage": 0.30,        # de combien un siège tiré recule
    "largeur": 0.48,       # du siège
    "profondeur": 0.52,
}


def reglages(r=None):
    out = dict(DEFAUTS)
    for n, x in (r or {}).items():
        if n in out and x is not None:
            out[n] = x
    out["place"] = max(0.30, float(out["place"]))
    out["largeur"] = max(0.05, float(out["largeur"]))
    out["profondeur"] = max(0.05, float(out["profondeur"]))
    return out


def a_angles(c):
    """Vrai si le contour se sert côté par côté."""
    c = PL.contour(c)
    return c.forme == "polygone" and 3 <= c.n <= MAX_COTES


def bouts(c):
    """Numéros des côtés « en bout » : les deux petits côtés d'un rectangle allongé."""
    c = PL.contour(c)
    if not PL.est_rectangle(c):
        return []
    L = [c.arete(i)[1] for i in range(4)]
    return [i for i in range(4) if L[i] < 0.75 * max(L)]


def _garde(c, i, r):
    """Longueur à laisser libre au sommet i, sur chacun de ses deux côtés, pour que deux sièges ne s'y touchent pas."""
    a = c.virage(i)                       # > 0 : angle saillant (contour dans le sens direct)
    dedans = max(0.0, -r["recul"])        # partie du siège glissée sous le plateau
    dehors = max(0.0, r["recul"] + r["profondeur"] + (r["tirage"] if r["alterne"] else 0.0))
    if a > 1e-6:                          # saillant : les sièges se rencontrent sous le plateau
        interieur = math.pi - a
        g = dedans / math.tan(interieur / 2.0) if interieur > 1e-3 else 0.0
    elif a < -1e-6:                       # rentrant : ils se rencontrent devant le plateau
        exterieur = math.pi + a
        g = dehors / math.tan(exterieur / 2.0) if exterieur > 1e-3 else dehors * 50.0
    else:
        g = 0.0
    return g + JEU


def _cote(c, i, r, voulu, messages):
    """Abscisses (depuis le sommet i) des sièges du côté i."""
    _d, L = c.arete(i)
    g0, g1 = _garde(c, i, r), _garde(c, i + 1, r)
    utile = L - g0 - g1
    w = r["largeur"]
    maxi = int(math.floor((utile + JEU + 1e-9) / (w + JEU))) if utile > 0 else 0     # n sièges et n - 1 jeux
    if voulu == AUTO:
        # d'après la largeur d'une place ; un côté trop court pour une place entière reçoit quand même un siège s'il y tient
        n = min(maxi, max(int(math.floor((utile + 1e-9) / r["place"])), 1)) if utile > 0 else 0
    else:
        n = max(0, int(voulu))
        if n > maxi:
            messages.append(u"Côté %d : %d siège(s) au plus sur %.2f m, au lieu de %d." % (i + 1, maxi, L, n))
            n = maxi
    return [g0 + utile * (j + 0.5) / n for j in range(n)], g0, g1


def _eviter(xs, g0, g1, L, w, obstacles, recul):
    """Glisse le long du côté les sièges qui tombent sur un pied ; rend [(abscisse, recul, gêné)].
    obstacles : [(abscisse, profondeur sous le bord, rayon)] des pieds proches de ce côté."""
    out = []
    dedans = max(0.0, -recul)
    for j, x in enumerate(xs):
        gene, rec = False, recul
        for (xo, prof, ray) in obstacles:
            if prof - ray >= dedans or abs(x - xo) >= w / 2.0 + ray:
                continue
            gene = True
            libre = w / 2.0 + ray + 0.01
            essais = sorted((xo - libre, xo + libre), key=lambda t: abs(t - x))
            pris = None
            for t in essais:
                gauche = (out[-1][0] + w + JEU / 2.0) if out else g0 + w / 2.0
                droite = (xs[j + 1] - w - JEU / 2.0) if j + 1 < len(xs) else L - g1 - w / 2.0
                if gauche - 1e-9 <= t <= droite + 1e-9 and all(abs(t - xo2) >= w / 2.0 + r2 or p2 - r2 >= dedans
                                                                 for xo2, p2, r2 in obstacles):
                    pris = t
                    break
            if pris is not None:
                x = pris
            else:                          # pas la place de glisser : le siège s'arrête devant le pied
                rec = max(rec, -(prof - ray) + 0.01)
        out.append((x, rec, gene))
    return out


def _obstacles(c, i, pieds, portee):
    """Pieds de table proches du côté i : (abscisse le long du côté, profondeur depuis le bord, rayon)."""
    (dx, dy), L = c.arete(i)
    x0, y0 = c.pts[i]
    out = []
    for p in pieds or []:
        u = (p[0] - x0) * dx + (p[1] - y0) * dy
        v = -(p[0] - x0) * dy + (p[1] - y0) * dx       # vers l'intérieur (sens direct)
        ray = p[2] if len(p) > 2 else 0.03
        if -ray <= u <= L + ray and -ray <= v <= portee + ray:
            out.append((u, v, ray))
    return out


def _long(c):
    """Abscisses curvilignes cumulées des sommets, et périmètre."""
    s = [0.0]
    for i in range(c.n):
        s.append(s[-1] + c.arete(i)[1])
    return s, s[-1]


def _au_long(c, s, cumul):
    """Point du contour à l'abscisse s, et normale vers l'intérieur (lissée entre deux côtés d'une courbe)."""
    P = cumul[-1]
    s = s % P
    i = max(0, min(c.n - 1, next((k for k in range(c.n) if cumul[k + 1] > s), c.n - 1)))
    (dx, dy), L = c.arete(i)
    t = (s - cumul[i]) / L if L > 1e-12 else 0.0
    x, y = c.pts[i][0] + dx * L * t, c.pts[i][1] + dy * L * t
    (ax, ay), _l = c.arete(i - 1 if t < 0.5 else i + 1)
    k = abs(t - 0.5)                       # au milieu d'un côté : sa normale ; au sommet : la moyenne des deux
    nx, ny = -(dy * (1 - k) + ay * k), dx * (1 - k) + ax * k
    l = math.hypot(nx, ny) or 1.0
    return (x, y), (nx / l, ny / l), i


def _se_genent(l, r):
    """Vrai si deux sièges de la liste se recouvrent, à leur recul définitif."""
    q = []
    for j, pl in enumerate(l):
        d = pl["recul"] + (r["tirage"] if r["alterne"] and j % 2 == 1 else 0.0)
        q.append(emprise(dict(pl, p=(pl["bord"][0] - pl["avant"][0] * d, pl["bord"][1] - pl["avant"][1] * d)), r["largeur"], r["profondeur"]))
    return any(recouvre(q[i], q[j]) for i in range(len(q)) for j in range(i + 1, len(q)))


def places(c, r=None, pieds=None):
    """Voir l'en-tête du module."""
    c = PL.contour(c)
    r = reglages(r)
    out = {"places": [], "par_cote": [], "mode": "cotes" if a_angles(c) else "contour", "messages": []}
    if c.n < 3 or c.aire() < 1e-6:
        return out
    w, recul = r["largeur"], float(r["recul"])
    genes = 0
    if out["mode"] == "cotes":
        en_bout = bouts(c)
        donnes = list(r["cotes"] or ()) if r["mode"] == "main" else []
        def place(i, x, rec, gene):
            (dx, dy), _L = c.arete(i)
            return {"bord": (c.pts[i][0] + dx * x, c.pts[i][1] + dy * x), "avant": (-dy, dx), "cote": i, "recul": rec, "gene": gene}

        def carre(pl):
            return emprise(dict(pl, p=(pl["bord"][0] - pl["avant"][0] * pl["recul"], pl["bord"][1] - pl["avant"][1] * pl["recul"])),
                           w + JEU, r["profondeur"])

        cotes, voulus, attente = [], [], []
        for i in range(c.n):
            voulu = int(donnes[i]) if i < len(donnes) and donnes[i] is not None else AUTO
            if voulu == AUTO and not r["bouts"] and r["mode"] != "main" and i in en_bout:
                voulu = 0
            avant = len(out["messages"])
            xs, g0, g1 = _cote(c, i, r, voulu, out["messages"])
            _d, L = c.arete(i)
            if not xs and voulu != 0:      # côté trop court entre ses deux gardes d'angle : voir plus bas
                attente.append((i, out["messages"][avant:]))
                del out["messages"][avant:]
            cotes.append([place(i, *t) for t in _eviter(xs, g0, g1, L, w, _obstacles(c, i, pieds, max(0.0, -recul)), recul)])
            voulus.append(voulu)
        # un côté court (le bout d'une table étroite) reçoit quand même un siège, au milieu, s'il ne touche aucun voisin :
        # la garde d'angle suppose des sièges au plus près des deux côtés de l'angle, ce qui est rarement le cas
        for i, messages in attente:
            _d, L = c.arete(i)
            pose = None
            if L >= w + 2 * JEU:
                x, rec, gene = _eviter([L / 2.0], w / 2.0, w / 2.0, L, w, _obstacles(c, i, pieds, max(0.0, -recul)), recul)[0]
                pose = place(i, x, rec, gene)
                moi = carre(pose)
                if any(recouvre(moi, carre(q)) for l in cotes for q in l):
                    pose = None
            if pose is not None:
                cotes[i] = [pose]
                if voulus[i] > 1:
                    out["messages"].append(u"Côté %d : 1 siège au plus sur %.2f m, au lieu de %d." % (i + 1, L, voulus[i]))
            else:
                out["messages"].extend(messages)
        for l in cotes:
            out["par_cote"].append(len(l))
            out["places"].extend(l)
            genes += sum(1 for q in l if q["gene"])
    else:
        cumul, P = _long(c)
        main = r["mode"] == "main" and int(r["nombre"] or 0) > 0
        voulu = int(r["nombre"]) if main else int(math.floor(P / max(r["place"], w + JEU)))
        ctr = c.centre()
        # départ : le point du bord dans la direction donnée depuis le centre
        a0 = math.radians(float(r["depart"] or 0.0))
        s0 = max(range(c.n), key=lambda k: (c.pts[k][0] - ctr[0]) * math.cos(a0) + (c.pts[k][1] - ctr[1]) * math.sin(a0))

        def tour(n):
            l = []
            for j in range(n):
                bord, nrm, i = _au_long(c, cumul[s0] + P * j / n, cumul)
                rec, gene = recul, False
                for p in pieds or []:
                    ray = p[2] if len(p) > 2 else 0.03
                    u = (p[0] - bord[0]) * (-nrm[1]) + (p[1] - bord[1]) * nrm[0]
                    v = (p[0] - bord[0]) * nrm[0] + (p[1] - bord[1]) * nrm[1]
                    if abs(u) < w / 2.0 + ray and v - ray < -rec:
                        rec, gene = max(rec, -(v - ray) + 0.01), True
                l.append({"bord": bord, "avant": nrm, "cote": 0, "recul": rec, "gene": gene})
            return l

        # sous le plateau, les sièges se rapprochent : le tour du bord ne suffit pas à dire combien il en tient
        n = min(voulu, int(math.floor(P / (w + JEU))))
        l = tour(n)
        while n > 1 and _se_genent(l, r):
            n -= 1
            l = tour(n)
        if main and n < voulu:
            out["messages"].append(u"%d siège(s) au plus autour de ce plateau, au lieu de %d." % (n, voulu))
        out["places"] = l
        genes = sum(1 for q in l if q["gene"])
        out["par_cote"] = [n]
    for j, pl in enumerate(out["places"]):
        pl["tire"] = bool(r["alterne"]) and j % 2 == 1
        d = pl["recul"] + (r["tirage"] if pl["tire"] else 0.0)
        pl["recul"] = d
        pl["p"] = (pl["bord"][0] - pl["avant"][0] * d, pl["bord"][1] - pl["avant"][1] * d)
    if genes:
        out["messages"].append(u"%d siège(s) déplacé(s) ou reculé(s) pour ne pas tomber sur un pied de la table." % genes)
    return out


def recouvre(a, b, jeu=1e-6):
    """Deux polygones convexes se recouvrent-ils ? (axes séparateurs)"""
    for q in (a, b):
        for (ax, ay), (bx, by) in zip(q, q[1:] + q[:1]):
            nx, ny = -(by - ay), bx - ax
            l = math.hypot(nx, ny)
            if l < 1e-12:
                continue
            pa, pb = [(x * nx + y * ny) / l for x, y in a], [(x * nx + y * ny) / l for x, y in b]
            if max(pa) - jeu <= min(pb) or max(pb) - jeu <= min(pa):
                return False
    return True


def emprise(pl, largeur, profondeur):
    """Les quatre coins du siège d'une place (son rectangle en plan)."""
    ax, ay = pl["avant"]
    tx, ty = -ay, ax
    x, y = pl["p"]
    return [(x + tx * s * largeur / 2.0 - ax * d, y + ty * s * largeur / 2.0 - ay * d)
            for s, d in ((-1, 0.0), (1, 0.0), (1, profondeur), (-1, profondeur))]
