# -*- coding: utf-8 -*-
"""Ouvrant d'une case du mur-rideau, sans Rhino : contours, épaisseurs, axe, poignée et symbole, en mètres.

Repère de la case, vue de dehors : x vers la droite, y vers le haut, z vers l'extérieur, z = 0 sur le plan des panneaux. L'ouvrant est
toujours plan : un cadre à quatre côtés qui tourne sans se déformer autour d'un axe droit.

Coupe, du montant vers le vitrage : demi-largeur du montant, jeu, profil du châssis, puis le panneau pris dans le châssis comme il l'est
d'ordinaire dans les montants. L'axe est sur l'arête de l'ouvrant, du côté où il s'ouvre : jusqu'à 90 degrés, rien n'entre dans le montant
voisin. Du côté opposé, l'angle de l'ouvrant décrit un arc plus long que sa largeur : le jeu est agrandi si l'épaisseur le demande."""
from __future__ import division, print_function, absolute_import
import math

GAUCHE, DROITE, SOUFFLET, ITALIENNE, FIXE = "francaise_g", "francaise_d", "soufflet", "italienne", "fixe"
TYPES = [(GAUCHE, "À la française, paumelles à gauche"), (DROITE, "À la française, paumelles à droite"),
         (SOUFFLET, "À soufflet : le haut bascule vers l'intérieur"), (ITALIENNE, "À l'italienne : le bas s'écarte vers l'extérieur"),
         (FIXE, "Châssis fixe, sans poignée")]
CHASSIS, AFFLEURANT = "chassis", "affleurant"
FORMES = [(CHASSIS, "Un châssis autour du panneau"), (AFFLEURANT, "Le panneau plein ou le bloc est l'ouvrant")]
JEU, PROFIL = 0.006, 0.055          # ceux de la fenêtre (fenetre_plan : JEU, VANTAIL)
JEU_MAXI = 0.012                    # le jeu n'est pas agrandi au-delà
MINI = 0.20                         # plus petit côté d'un ouvrant

PETITE, COUPEE, TRIANGLE, COURBE, PRISE, VIDE = "petite", "coupee", "triangle", "courbe", "prise", "vide"
RAISONS = {PETITE: "trop petites pour un ouvrant (20 cm au moins)", COUPEE: "découpées par le bord du mur", TRIANGLE: "pliées en deux triangles",
           COURBE: "trop courbes pour un ouvrant plan", PRISE: "déjà prises par une porte ou une fenêtre", VIDE: "sans panneau"}


def retrait(P, d):
    """Quadrilatère (sens direct) rentré de d ; élargi si d est négatif."""
    L = []
    for a, b in zip(P, P[1:] + P[:1]):
        x, y = b[0] - a[0], b[1] - a[1]
        l = math.hypot(x, y) or 1.0
        L.append(((a[0] - y / l * d, a[1] + x / l * d), (x / l, y / l)))
    out = []
    for i in range(len(P)):
        (p, r), (q, s) = L[i - 1], L[i]
        den = r[0] * s[1] - r[1] * s[0]
        if abs(den) < 1e-9:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * s[1] - (q[1] - p[1]) * s[0]) / den
        out.append((p[0] + t * r[0], p[1] + t * r[1]))
    return out


def largeurs(P):
    """Plus petites largeurs du quadrilatère (bas gauche, bas droite, haut droite, haut gauche), entre côtés opposés ; négatives s'il est retourné."""
    def entre(a, b, c, d):                 # distance des points c, d à la droite ab, du côté intérieur
        x, y = b[0] - a[0], b[1] - a[1]
        l = math.hypot(x, y) or 1.0
        return min((x * (q[1] - a[1]) - y * (q[0] - a[0])) / l for q in (c, d))
    return min(entre(P[3], P[0], P[1], P[2]), entre(P[1], P[2], P[3], P[0])), min(entre(P[0], P[1], P[2], P[3]), entre(P[2], P[3], P[0], P[1]))


def ranger(P):
    """(quadrilatère rangé, rangs) : bas gauche, bas droite, haut droite, haut gauche ; P dans le sens direct."""
    i = min(range(4), key=lambda q: P[q][0] + P[q][1])
    return [P[(i + q) % 4] for q in range(4)], [(i + q) % 4 for q in range(4)]


def epaisseur(panneau, capot, fond):
    """(derrière, devant) du châssis qui tient un panneau allant de panneau[0] à panneau[1]. capot, fond : saillie des montants devant et
    derrière le plan. Le châssis reste entre leurs deux faces, sauf si le panneau est plus épais qu'eux."""
    devant = max(panneau[1], min(capot, max(panneau[1] + 0.003, 0.02)))
    return min(panneau[0] - 0.01, max(-0.045, -fond)), devant


def tracer(P, montant, genre, forme, e, jeu=JEU, profil=PROFIL):
    """P : axes des cadres de la case, rangés (ranger). montant : demi-largeur des cadres. e : (derrière, devant) de l'ouvrant.
    Rend {"ext", "int" (None sans châssis), "e", "jeu", "axe" (None si fixe), "poignee", "symbole"}, ou PETITE."""
    l, h = [q - 2 * montant for q in largeurs(P)]
    travers = l if genre in (GAUCHE, DROITE) else h
    if genre != FIXE and travers > 0:
        jeu = max(jeu, min(JEU_MAXI, (e[1] - e[0]) ** 2 / (2 * travers) + 0.001))
    ext = retrait(P, montant + jeu)
    if min(largeurs(ext)) < MINI or (forme == CHASSIS and min(largeurs(ext)) < 2 * profil + 0.05):
        return PETITE
    out = {"ext": ext, "int": retrait(ext, profil) if forme == CHASSIS else None, "e": e, "jeu": jeu, "axe": None, "poignee": None, "symbole": []}
    if genre == FIXE:
        return out
    # vu de dehors, « à gauche » (vu de l'intérieur, comme pour la fenêtre) est à droite
    i = {GAUCHE: 1, DROITE: 3, SOUFFLET: 0, ITALIENNE: 2}[genre]           # côté de l'axe : ext[i] -> ext[i + 1], l'ouvrant à sa gauche
    a, b, c, d = [ext[(i + q) % 4] for q in range(4)]
    z = e[1] if genre == ITALIENNE else e[0]
    # autour de a -> b, l'ouvrant (à gauche) se lève vers z positif ; vers l'intérieur, on tourne autour de b -> a
    out["axe"] = ((a[0], a[1], z), (b[0], b[1], z)) if genre == ITALIENNE else ((b[0], b[1], z), (a[0], a[1], z))
    mi = ((c[0] + d[0]) / 2.0, (c[1] + d[1]) / 2.0)
    x, y = d[0] - c[0], d[1] - c[1]
    L = math.hypot(x, y)
    t = (x / L, y / L)
    r = min(profil, 0.07) / 2.0 if forme == CHASSIS else 0.045
    out["poignee"] = {"centre": (mi[0] - t[1] * r, mi[1] + t[0] * r), "sens": t if genre == GAUCHE else (-t[0], -t[1]), "z": e[0], "place": L / 2.0 - 0.015}
    out["symbole"] = [c, ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0), d]    # comme la fenêtre : la pointe au milieu des paumelles
    return out


def symbole(genre, x0, y0, x1, y1):
    """Symbole d'ouverture dans une case rectangulaire vue de dehors, pour le schéma ; [] si rien ne s'ouvre."""
    xm, ym = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    return {GAUCHE: [(x0, y0), (x1, ym), (x0, y1)], DROITE: [(x1, y0), (x0, ym), (x1, y1)], SOUFFLET: [(x0, y1), (xm, y0), (x1, y1)],
            ITALIENNE: [(x0, y0), (xm, y1), (x1, y0)]}.get(genre, [])


def tourner(p, axe, angle):
    """Point (x, y, z) tourné de angle (degrés) autour de l'axe, dans le sens de l'ouverture."""
    a, b = axe
    l = math.sqrt(sum((q - s) ** 2 for q, s in zip(b, a)))
    k = [(q - s) / l for q, s in zip(b, a)]
    v = [q - s for q, s in zip(p, a)]
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    kv = sum(q * w for q, w in zip(k, v))
    w = (k[1] * v[2] - k[2] * v[1], k[2] * v[0] - k[0] * v[2], k[0] * v[1] - k[1] * v[0])
    return tuple(o + q * c + n * s + m * kv * (1 - c) for o, q, n, m in zip(a, v, w, k))


def phrase(pour_u, pour_v, bilan, genre, angle):
    """Ce que les étoiles donnent, pour la fenêtre et la ligne de commande. bilan : liste d'ouvrants (None) et de raisons ; None : pas calculé."""
    if not pour_u and not pour_v:
        return ""
    if not (pour_u and pour_v):
        a, b = ("largeurs", "hauteurs") if pour_u else ("hauteurs", "largeurs")
        return "Aucun ouvrant : des %s ont une étoile, mais aucune des %s. Il en faut une dans chaque suite." % (a, b)
    n = len([q for q in bilan if q is None])
    t = "Aucun ouvrant" if not n else "1 ouvrant" if n == 1 else "%d ouvrants" % n
    if n:
        t += " fixe" + ("s" if n > 1 else "") if genre == FIXE else ", ouvert%s à %g°" % ("s" if n > 1 else "", angle) if angle else ", fermé" + ("s" if n > 1 else "")
    for r in (PETITE, COUPEE, TRIANGLE, COURBE, PRISE, VIDE):
        m = len([q for q in bilan if q == r])
        if m:
            t += " ; %d case%s étoilée%s sans ouvrant, %s" % (m, "s" if m > 1 else "", "s" if m > 1 else "", RAISONS[r] if m > 1 else _singulier(RAISONS[r]))
    return t + "."


def _singulier(t):
    for a, b in (("petites", "petite"), ("découpées", "découpée"), ("pliées", "pliée"), ("courbes", "courbe"), ("prises", "prise")):
        t = t.replace(a, b)
    return t
