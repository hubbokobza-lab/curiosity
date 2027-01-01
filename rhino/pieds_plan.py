# -*- coding: utf-8 -*-
"""Calcul des piètements, sans Rhino : catalogue des pieds, contour, positions des pieds, ceinture
sous le plateau, pieds intermédiaires et traverse centrale. La géométrie est faite par gdl_pieds.py.
Tout est en mètres, dans le plan du contour.   Essai : python3 tools/test_pieds.py

    c = contour([(0, 0), (1.8, 0), (1.8, 0.9), (0, 0.9)])
    poses = repartir(c, "rond", retrait=0.05, portee=1.6, intermediaires="auto")
    cad = ceinture(c, "rond", valeurs("rond"), poses, traverse="auto")   -> {"pieces": [...], "messages": [...]}
"""
from __future__ import division, print_function, absolute_import
import math
import gdl_teintes

CHENE = (196, 160, 112)
NOYER = (112, 76, 50)
MACASSAR = (68, 44, 34)
ORME = (150, 104, 68)
LAQUE = (30, 30, 32)
ACIER = (42, 42, 44)
CHROME = (190, 192, 196)
LAITON = (198, 162, 84)
BLANC = (238, 238, 232)
OCRE = (176, 108, 60)

STYLES = [("annees30", "Années 30"), ("artdeco", "Art déco"), ("japandi", "Japandi"), ("boheme", "Bohème"),
          ("annees50", "Années 50"), ("annees70", "Années 70")]

# nom -> (libellé, genre, minimum, maximum, pas)
REGLAGES = {
    "hauteur": ("Hauteur du pied", "length", 0.03, 1.20, 0.005),
    "haut": ("Section en tête", "length", 0.010, 0.40, 0.001),
    "bas": ("Section au sol", "length", 0.005, 0.80, 0.001),
    "inclinaison": ("Inclinaison (degrés)", "angle", 0.0, 25.0, 1.0),
    "retrait": ("Retrait depuis le bord", "length", 0.0, 0.50, 0.005),
    "portee": ("Portée maximale entre pieds", "length", 0.30, 3.00, 0.05),
    "sabot": ("Hauteur du sabot", "length", 0.0, 0.20, 0.005),
    "bagues": ("Nombre de bagues ou de gradins", "int", 1, 12, 1),
}
ORDRE_REGLAGES = ["hauteur", "haut", "bas", "inclinaison", "sabot", "bagues", "retrait", "portee"]
GEOMETRIQUES = ("hauteur", "haut", "bas", "inclinaison", "sabot", "bagues")

MODELES = ["fuseau", "compas", "sabre", "tourne", "gaine", "gradins", "epingle", "rond", "boule", "bloc",
           "tulipe", "croix", "patin", "plinthe"]

# Cadre sous le plateau. modèle -> (cadre proposé par la commande Pieds, hauteur, épaisseur de la ceinture).
# Ceinture là où c'est l'usage (pied rapporté sous un meuble à ceinture) ; aucun cadre pour les pieds
# vissés directement sous le plateau (épingle), les socles (gradins), les boules et les blocs massifs (pierre, bois
# plein, ou un bloc du dessin) qui portent le plateau sans rien. Même matière que le
# pied : un pied d'acier reçoit un tube, un pied de bois une ceinture de bois.
CADRES = {
    "fuseau": ("ceinture", 0.050, 0.022), "compas": ("ceinture", 0.050, 0.030),
    "sabre": ("ceinture", 0.070, 0.025), "tourne": ("ceinture", 0.050, 0.025),
    "gaine": ("ceinture", 0.060, 0.022), "gradins": ("aucun", 0.040, 0.022),
    "epingle": ("aucun", 0.030, 0.030), "rond": ("ceinture", 0.060, 0.025),
    "boule": ("aucun", 0.030, 0.022), "bloc": ("aucun", 0.080, 0.030),
}
REGLAGES.update({
    "cadre_hauteur": (u"Hauteur de la ceinture", "length", 0.020, 0.30, 0.005),
    "cadre_epaisseur": (u"Épaisseur de la ceinture", "length", 0.008, 0.10, 0.001),
    "cadre_retrait": (u"Retrait de la ceinture depuis le bord", "length", 0.0, 0.60, 0.0005),
    "nombre": (u"Nombre de pieds intermédiaires par grand côté", "int", 0, 8, 1),
})
ORDRE_CADRE = ["cadre_hauteur", "cadre_epaisseur", "cadre_retrait", "nombre"]
ORDRE_REGLAGES = ORDRE_REGLAGES + ORDRE_CADRE
# nom -> (libellé, [(valeur, libellé)], valeur d'un objet posé avant ces réglages)
CHOIX = {
    "cadre": (u"Cadre sous le plateau", [("aucun", u"Aucun"), ("ceinture", u"Ceinture")], "aucun"),
    "intermediaires": (u"Pieds intermédiaires", [("auto", u"Automatiques (selon la portée)"), ("aucun", u"Aucun"),
                                                 ("nombre", u"Nombre imposé")], "auto"),
    "traverse": (u"Traverse centrale", [("auto", u"Automatique (grande portée)"), ("aucune", u"Aucune"),
                                        ("une", u"Toujours")], "aucune"),
}
ORDRE_CHOIX = ["cadre", "intermediaires", "traverse"]
PORTEE_CADRE = 1.60   # avec une ceinture, un pied de plus au-delà de 1,60 m entre deux pieds

# aligne : la section (carrée) reste parallèle aux bords du meuble ; sinon le pied tourne vers sa
# direction d'écartement. Réglages absents de « defauts » : sans effet sur le modèle.
CATALOGUE = {
    "fuseau": {"nom": "Fuseau conique à sabot", "style": ["annees50"], "genre": "ponctuel",
               "reference": "pieds fuselés à sabot de laiton des meubles italiens des années 50 "
                            "(Gio Ponti, Ico Parisi)",
               "defauts": {"hauteur": 0.18, "haut": 0.040, "bas": 0.020, "inclinaison": 8.0, "sabot": 0.035,
                           "retrait": 0.05, "portee": 1.20},
               "couleurs": (NOYER, LAITON)},
    "compas": {"nom": "Compas", "style": ["annees50"], "genre": "ponctuel",
               "reference": "table Compas de Jean Prouvé (1953) : jambe en tôle d'acier pliée, large en tête",
               "defauts": {"hauteur": 0.40, "haut": 0.090, "bas": 0.025, "inclinaison": 14.0,
                           "retrait": 0.08, "portee": 1.60},
               "couleurs": (ACIER, ACIER)},
    "sabre": {"nom": "Sabre", "style": ["annees30"], "genre": "ponctuel", "aligne": True,
              "reference": "pieds sabre d'André Arbus (années 30-40), d'après le klismos grec",
              "defauts": {"hauteur": 0.30, "haut": 0.045, "bas": 0.022, "inclinaison": 12.0,
                          "retrait": 0.045, "portee": 1.20},
              "couleurs": (NOYER, NOYER)},
    "tourne": {"nom": "Tourné à bagues", "style": ["boheme"], "genre": "ponctuel",
               "reference": "tournage en chapelet (« bobbin ») du mobilier anglais du XVIIe siècle",
               "defauts": {"hauteur": 0.20, "haut": 0.050, "bas": 0.036, "inclinaison": 0.0, "bagues": 4,
                           "retrait": 0.04, "portee": 1.00},
               "couleurs": (OCRE, OCRE)},
    "gaine": {"nom": "Gaine à sabot", "style": ["artdeco"], "genre": "ponctuel", "aligne": True,
              "reference": "pieds en gaine à sabot de bronze de Jules Leleu et d'É.-J. Ruhlmann (années 20-30)",
              "defauts": {"hauteur": 0.22, "haut": 0.050, "bas": 0.028, "inclinaison": 0.0, "sabot": 0.040,
                          "retrait": 0.02, "portee": 1.20},
              "couleurs": (MACASSAR, LAITON)},
    "gradins": {"nom": "Gradins", "style": ["artdeco"], "genre": "ponctuel", "aligne": True,
                "reference": "meubles « Skyscraper » de Paul T. Frankl (1926) : socles à ressauts",
                "defauts": {"hauteur": 0.12, "haut": 0.090, "bas": 0.050, "inclinaison": 0.0, "bagues": 3,
                            "retrait": 0.02, "portee": 1.20},
                "couleurs": (LAQUE, LAQUE)},
    "epingle": {"nom": "Épingle en fil d'acier", "style": ["annees50"], "genre": "ponctuel",
                "reference": "pied épingle (« hairpin leg ») de Henry P. Glass, 1941",
                "defauts": {"hauteur": 0.35, "haut": 0.110, "bas": 0.010, "inclinaison": 6.0,
                            "retrait": 0.07, "portee": 1.40},
                "couleurs": (ACIER, ACIER)},
    "rond": {"nom": "Rond droit", "style": ["japandi"], "genre": "ponctuel",
             "reference": "pieds ronds en chêne des buffets de Børge Mogensen (années 50) et de la série "
                          "Hiroshima de Naoto Fukasawa pour Maruni (2008)",
             "defauts": {"hauteur": 0.25, "haut": 0.045, "bas": 0.036, "inclinaison": 4.0,
                         "retrait": 0.05, "portee": 1.20},
             "couleurs": (CHENE, CHENE)},
    "boule": {"nom": "Boule", "style": ["annees30", "boheme"], "genre": "ponctuel",
              "reference": "pieds boule de Jean Royère (canapé Ours polaire, 1947)",
              "defauts": {"hauteur": 0.09, "haut": 0.100, "bas": 0.050, "inclinaison": 0.0,
                          "retrait": 0.06, "portee": 1.00},
              "couleurs": (CHENE, CHENE)},
    "bloc": {"nom": "Bloc massif", "style": ["annees70"], "genre": "ponctuel", "aligne": True,
             "reference": "piètements en orme massif de Pierre Chapo (années 60-70)",
             "defauts": {"hauteur": 0.30, "haut": 0.100, "bas": 0.100, "inclinaison": 0.0,
                         "retrait": 0.0, "portee": 1.80},
             "couleurs": (ORME, ORME)},
    "tulipe": {"nom": "Tulipe (pied central)", "style": ["annees50", "annees70"], "genre": "central",
               "reference": "piètement Pedestal (« Tulip ») d'Eero Saarinen pour Knoll, 1957",
               "defauts": {"hauteur": 0.70, "haut": 0.200, "bas": 0.500},
               "couleurs": (BLANC, BLANC)},
    "croix": {"nom": "Piètement en X", "style": ["annees30", "annees70"], "genre": "lineaire",
              "reference": "piètement en X en fer plat du tabouret Barcelona de Mies van der Rohe (1929), "
                           "repris par la Maison Jansen dans les années 70",
              "defauts": {"hauteur": 0.40, "haut": 0.040, "bas": 0.012, "retrait": 0.05, "portee": 1.80},
              "couleurs": (CHROME, CHROME)},
    "patin": {"nom": "Patin (cadre en fer plat)", "style": ["annees70"], "genre": "lineaire",
              "reference": "piètements en cadre de fer plat chromé de Milo Baughman pour Thayer Coggin (années 70)",
              "defauts": {"hauteur": 0.25, "haut": 0.040, "bas": 0.010, "retrait": 0.04, "portee": 1.80},
              "couleurs": (CHROME, CHROME)},
    "plinthe": {"nom": "Plinthe en retrait", "style": ["artdeco", "annees70"], "genre": "contour",
                "reference": "socles en retrait des meubles de Ruhlmann et des tables de Willy Rizzo (années 70)",
                "defauts": {"hauteur": 0.08, "retrait": 0.04},
                "couleurs": (LAQUE, LAQUE)},
}


# ----------------------------------------------------------------------------
# Catalogue et réglages
# ----------------------------------------------------------------------------
def modeles(style=None):
    """[(cle, nom)] des modèles, filtrés par style (annees30, artdeco, japandi, boheme, annees50, annees70)."""
    return [(c, CATALOGUE[c]["nom"]) for c in MODELES if not style or style in CATALOGUE[c]["style"]]


def reglages(modele):
    """Réglages du modèle : [{"nom", "libelle", "genre", "defaut", "min", "max", "pas"}]."""
    d = CATALOGUE[modele]["defauts"]
    out = []
    for n in ORDRE_REGLAGES:
        if n in d:
            lab, genre, lo, hi, pas = REGLAGES[n]
            out.append({"nom": n, "libelle": lab, "genre": genre, "defaut": d[n], "min": lo, "max": hi, "pas": pas})
    return out


def borner(nom, v):
    """Valeur ramenée dans les bornes du réglage et arrondie à son pas."""
    _lab, genre, lo, hi, pas = REGLAGES[nom]
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = lo
    if v != v:
        v = lo
    v = max(lo, min(hi, v))
    if pas:
        v = round(v / pas) * pas
    v = max(lo, min(hi, v))
    return int(round(v)) if genre == "int" else round(v, 6)


def valeurs(modele, **surcharges):
    """Réglages complets du modèle : ses défauts, puis les surcharges ramenées dans les bornes."""
    if modele not in CATALOGUE:
        raise ValueError("Pied inconnu : %s" % modele)
    v = dict(CATALOGUE[modele]["defauts"])
    for n, x in surcharges.items():
        if n in REGLAGES and x is not None and n in v:
            v[n] = borner(n, x)
    return v


def _avec_axe(modele, v):
    """Distance du bord à l'axe des pieds : le retrait, compté jusqu'à la face pour une section carrée
    (arrondi au pas du retrait, comme le fait repartir)."""
    r = v.get("retrait", 0.0) + (v.get("haut", 0.0) / 2.0 if CATALOGUE[modele].get("aligne") else 0.0)
    return borner("retrait", r)


for _m, (_c, _h, _e) in CADRES.items():
    _d = CATALOGUE[_m]["defauts"]
    _d.update({"cadre_hauteur": _h, "cadre_epaisseur": _e, "nombre": 1})
    _d["cadre_retrait"] = round(max(0.0, _avec_axe(_m, _d) - _e / 2.0), 4)   # ceinture dans l'axe des pieds
    if _c == "ceinture":
        _d["portee"] = max(_d.get("portee", 0.0), PORTEE_CADRE)
    CATALOGUE[_m]["choix"] = {"cadre": _c, "intermediaires": "auto", "traverse": "auto"}
for _m in MODELES:
    CATALOGUE[_m].setdefault("choix", {"cadre": "aucun", "intermediaires": "auto", "traverse": "aucune"})


def choix(modele, vals=None, ancien=False):
    """Options à choix (cadre, intermediaires, traverse) : celles de vals, sinon celles du modèle ;
    ancien=True : sinon celles d'un objet posé avant ces réglages (pas de cadre, pieds automatiques)."""
    out = {}
    for n in ORDRE_CHOIX:
        x = (vals or {}).get(n)
        permis = [k for k, _l in CHOIX[n][1]]
        out[n] = x if x in permis else (CHOIX[n][2] if ancien else CATALOGUE[modele]["choix"][n])
    return out


def cadre_dans_l_axe(modele, vals):
    """Retrait de la ceinture qui la met dans l'axe des pieds, pour ces réglages."""
    v = valeurs(modele, **dict((n, x) for n, x in (vals or {}).items() if n in REGLAGES))
    return round(max(0.0, _avec_axe(modele, v) - v.get("cadre_epaisseur", 0.025) / 2.0), 4)


# ----------------------------------------------------------------------------
# Contour
# ----------------------------------------------------------------------------
class _Contour(object):
    """Polygone (x, y) orienté dans le sens direct, sans point double. forme : polygone | ronde | libre."""
    def __init__(self, pts, forme="polygone", z=0.0):
        out = []
        for p in pts:
            q = (float(p[0]), float(p[1]))
            if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 1e-7:
                out.append(q)
        if len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 1e-7:
            out.pop()
        if self._aire(out) < 0:
            out.reverse()
        self.pts, self.forme, self.z = out, forme, z
        self.n = len(out)

    @staticmethod
    def _aire(p):
        return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))

    def aire(self):
        return self._aire(self.pts)

    def centre(self):
        A = self.aire()
        if abs(A) < 1e-12:
            return (sum(p[0] for p in self.pts) / self.n, sum(p[1] for p in self.pts) / self.n)
        cx = cy = 0.0
        for i in range(self.n):
            (x0, y0), (x1, y1) = self.pts[i], self.pts[(i + 1) % self.n]
            k = x0 * y1 - x1 * y0
            cx += (x0 + x1) * k
            cy += (y0 + y1) * k
        return (cx / (6 * A), cy / (6 * A))

    def arete(self, i):
        """Direction unitaire et longueur du côté qui part du sommet i."""
        (x0, y0), (x1, y1) = self.pts[i % self.n], self.pts[(i + 1) % self.n]
        L = math.hypot(x1 - x0, y1 - y0)
        return ((x1 - x0) / L, (y1 - y0) / L), L

    def virage(self, i):
        """Angle (radians, signé) dont le contour tourne au sommet i."""
        (ax, ay), _l = self.arete(i - 1)
        (bx, by), _l = self.arete(i)
        return math.atan2(ax * by - ay * bx, ax * bx + ay * by)

    def rentre(self, i, d):
        """Sommet i rentré de d par rapport à ses deux côtés, et direction vers l'extérieur (bissectrice)."""
        (ax, ay), _l = self.arete(i - 1)
        (bx, by), _l = self.arete(i)
        n1, n2 = (-ay, ax), (-by, bx)                     # normales vers l'intérieur (sens direct)
        k = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        k = max(k, 0.15)                                  # pointe très aiguë : onglet limité
        mx, my = (n1[0] + n2[0]) / k, (n1[1] + n2[1]) / k
        x, y = self.pts[i % self.n]
        ext = math.atan2(-(n1[1] + n2[1]), -(n1[0] + n2[0])) if math.hypot(mx, my) > 1e-9 else math.atan2(-n1[1], -n1[0])
        return (x + mx * d, y + my * d), ext

    def decale(self, d):
        """Polygone rentré de d (onglets)."""
        return [self.rentre(i, d)[0] for i in range(self.n)]

    def boite_orientee(self):
        """(centre, ex, ey, Lx, Ly) du rectangle englobant aligné sur le plus long côté ; Lx >= Ly."""
        i = max(range(self.n), key=lambda j: self.arete(j)[1])
        if self.forme != "polygone":
            ex = (1.0, 0.0)
        else:
            ex = self.arete(i)[0]
        ey = (-ex[1], ex[0])
        us = [p[0] * ex[0] + p[1] * ex[1] for p in self.pts]
        vs = [p[0] * ey[0] + p[1] * ey[1] for p in self.pts]
        Lx, Ly = max(us) - min(us), max(vs) - min(vs)
        cu, cv = (max(us) + min(us)) / 2.0, (max(vs) + min(vs)) / 2.0
        if Ly > Lx:
            ex, ey, Lx, Ly, cu, cv = ey, (-ex[0], -ex[1]), Ly, Lx, cv, -cu
        c = (cu * ex[0] + cv * ey[0], cu * ex[1] + cv * ey[1])
        return c, ex, ey, Lx, Ly


def contour(c):
    """Contour accepté par repartir, ceinture et pietement -> _Contour. c : liste de points (x, y[, z])
    en mètres ou dictionnaire {"pts", "forme", "z"} (gdl_pieds.contour accepte aussi une courbe Rhino)."""
    if isinstance(c, _Contour):
        return c
    if isinstance(c, dict):
        return _Contour(c.get("pts") or [], c.get("forme") or "polygone", float(c.get("z") or 0.0))
    pts = list(c)
    z = float(pts[0][2]) if pts and len(pts[0]) > 2 else 0.0
    return _Contour(pts, "polygone", z)


# ----------------------------------------------------------------------------
# Répartition
# ----------------------------------------------------------------------------
SEUIL_ANGLE = math.radians(12.0)


def _pose(p, direction, role, aligne, longueur=None, u=0.0):
    if role == "angle" and aligne:
        angle, local = direction - math.pi / 4.0, math.pi / 4.0   # section parallèle aux deux bords
    elif role == "intermediaire" and aligne:
        angle, local = direction - math.pi / 2.0, math.pi / 2.0
    elif role in ("cote", "contour", "centre"):
        angle, local = direction, 0.0
    else:
        angle, local = direction, 0.0
    return {"p": (round(p[0], 6), round(p[1], 6)), "direction": direction, "angle": angle, "local": local,
            "role": role, "longueur": longueur, "u": u}

def repartir(c, modele="fuseau", retrait=None, portee=None, intermediaires="auto", nombre=None):
    """Positions des pieds sous le contour : liste de poses
    {"p": (x, y), "direction": rad (vers l'extérieur), "angle": rad (rotation du pied), "role", "longueur"}.
    intermediaires : "auto" (un pied de plus dès que l'écart entre deux pieds dépasse la portée), "aucun",
    ou "nombre" (nombre de pieds ajoutés sur chaque grand côté ; contour rond : ajoutés au tour).
    Une pose d'angle porte "sommet" (indice du sommet), une pose intermédiaire "arete" et "t"."""
    c = contour(c)
    info = CATALOGUE[modele]
    d = info["defauts"]
    retrait = borner("retrait", d.get("retrait", 0.0) if retrait is None else retrait)
    portee = borner("portee", d.get("portee", 1.2) if portee is None else portee)
    nombre = borner("nombre", 1 if nombre is None else nombre)
    if intermediaires not in ("auto", "aucun", "nombre"):
        intermediaires = "auto"
    genre = info["genre"]
    aligne = bool(info.get("aligne"))
    if c.n < 3:
        return []
    if genre == "central":
        return [_pose(c.centre(), 0.0, "centre", False)]
    if genre == "contour":
        return [_pose(c.centre(), 0.0, "contour", False)]
    if genre == "lineaire":
        ctr, ex, ey, Lx, Ly = c.boite_orientee()
        ep = d.get("haut", 0.04) if modele == "patin" else 2 * d.get("bas", 0.012)
        a = Lx / 2.0 - retrait - ep / 2.0
        if a <= 0:
            a = 0.0
        n = 2 if a > 0 else 1
        if a > 0:
            if intermediaires == "nombre":
                n = 2 + nombre
            elif intermediaires == "auto" and 2 * a > portee:
                n = int(math.ceil(2 * a / portee)) + 1
        out = []
        ang = math.atan2(ey[1], ey[0])
        for i in range(n):
            s = -a + 2 * a * i / (n - 1) if n > 1 else 0.0
            out.append(_pose((ctr[0] + ex[0] * s, ctr[1] + ex[1] * s), ang, "cote", False,
                             max(0.05, Ly - 2 * retrait), i / float(max(1, n - 1))))
        return out
    # ponctuel : angles, puis intermédiaires
    if c.forme == "polygone":
        coins = [i for i in range(c.n) if abs(c.virage(i)) > SEUIL_ANGLE]
    elif c.forme == "ronde":
        coins = []
    else:  # courbe libre : les quatre points les plus proches des angles du rectangle englobant
        ctr, ex, ey, Lx, Ly = c.boite_orientee()
        coins = []
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            q = (ctr[0] + ex[0] * sx * Lx / 2 + ey[0] * sy * Ly / 2, ctr[1] + ex[1] * sx * Lx / 2 + ey[1] * sy * Ly / 2)
            i = min(range(c.n), key=lambda j: math.hypot(c.pts[j][0] - q[0], c.pts[j][1] - q[1]))
            if i not in coins:
                coins.append(i)
        coins.sort()
    longs = [c.arete(i)[1] for i in range(c.n)]
    perim = sum(longs)
    cumul = [0.0]
    for l in longs:
        cumul.append(cumul[-1] + l)

    def sur_le_bord(s):
        """Point à l'abscisse s du contour, rentré de retrait, direction vers l'extérieur, côté et abscisse sur ce côté."""
        s = s % perim
        i = 0
        while i < c.n - 1 and cumul[i + 1] <= s:
            i += 1
        (ex_, ey_), _l = c.arete(i)
        x, y = c.pts[i]
        t = s - cumul[i]
        return (x + ex_ * t - ey_ * retrait, y + ey_ * t + ex_ * retrait), math.atan2(-ex_, ey_), i, t

    out = []
    if not coins:
        n = 3 if perim < 2.0 else 4
        if intermediaires == "auto":
            n = max(n, int(math.ceil(perim / portee)))
        elif intermediaires == "nombre":
            n += nombre
        for k in range(n):
            p, ext, i, t = sur_le_bord(perim * k / n)
            pose = _pose(p, ext, "angle", False, None, k / float(n))
            pose["arete"], pose["t"] = i, t
            out.append(pose)
        return out
    cotes = []
    for a, i in enumerate(coins):
        j = coins[(a + 1) % len(coins)]
        s0, s1 = cumul[i], cumul[j] if j > i else cumul[j] + perim
        if len(coins) == 1:
            s1 = s0 + perim
        cotes.append((i, s0, (s1 - s0) - 2 * retrait))
    grand = max(u for _i, _s, u in cotes)
    for i, s0, utile in cotes:
        p, ext = c.rentre(i, retrait)
        pose = _pose(p, ext, "angle", aligne, None, cumul[i] / perim)
        pose["sommet"] = i
        out.append(pose)
        m = 0
        if intermediaires == "auto" and utile > portee:
            m = int(math.ceil(utile / portee)) - 1
        elif intermediaires == "nombre" and utile >= 0.66 * grand and utile > 0.3:
            m = nombre
        for q in range(1, m + 1):
            s = s0 + retrait + utile * q / (m + 1)
            p, ext, k, t = sur_le_bord(s)
            pose = _pose(p, ext, "intermediaire", aligne, None, (s % perim) / perim)
            pose["arete"], pose["t"] = k, t
            out.append(pose)
    return out


def reunir(c, poses, section):
    """Pieds massifs qui se chevaucheraient, ou se toucheraient presque : un seul à leur place, au milieu. section : leur plus grande
    largeur (m). Les deux plus proches d'abord, jusqu'à ce que tous tiennent côte à côte."""
    ecart = 1.25 * section
    L = [[p["p"][0], p["p"][1], 1, p] for p in poses]
    while len(L) > 1:
        d, i, j = min((math.hypot(L[i][0] - L[j][0], L[i][1] - L[j][1]), i, j) for i in range(len(L)) for j in range(i + 1, len(L)))
        if d >= ecart - 1e-9:
            break
        a, b = L[i], L.pop(j)
        n = a[2] + b[2]
        L[i] = [(a[0] * a[2] + b[0] * b[2]) / n, (a[1] * a[2] + b[1] * b[2]) / n, n, a[3]]
    if len(L) == len(poses):
        return poses
    _ctr, ex, _ey, _Lx, _Ly = contour(c).boite_orientee()
    sens, out = math.atan2(ex[1], ex[0]), []
    for x, y, n, p in L:
        if n > 1:                        # d'équerre avec le meuble : il n'est plus à un angle ni le long d'un côté
            p = dict(_pose((x, y), sens, "centre", False, None, p["u"]), role=p["role"])
        out.append(p)
    return out


# ----------------------------------------------------------------------------
# Ceinture sous le plateau
# ----------------------------------------------------------------------------
def _point(c, q, t, d):
    """Point du côté q, à l'abscisse t depuis son premier sommet, rentré de d."""
    (ex, ey), _l = c.arete(q)
    x, y = c.pts[q % c.n]
    return (x + ex * t - ey * d, y + ey * t + ex * d)


def _bande(c, d0, d1, q0, t0, q1, t1):
    """Polygone de la ceinture entre le côté q0 (abscisse t0, ou None : onglet au premier sommet de q0)
    et le côté q1 (abscisse t1, ou None : onglet au dernier sommet de q1), q1 >= q0 (indices déroulés).
    Faces à d0 et d1 du bord ; onglets aux sommets traversés."""
    ext = [c.rentre(q0, d0)[0] if t0 is None else _point(c, q0, t0, d0)]
    inte = [c.rentre(q0, d1)[0] if t0 is None else _point(c, q0, t0, d1)]
    for k in range(q0 + 1, q1 + 1):
        ext.append(c.rentre(k, d0)[0])
        inte.append(c.rentre(k, d1)[0])
    ext.append(c.rentre(q1 + 1, d0)[0] if t1 is None else _point(c, q1, t1, d0))
    inte.append(c.rentre(q1 + 1, d1)[0] if t1 is None else _point(c, q1, t1, d1))
    return ext + inte[::-1]


def _coupes(pts, ex, ey, u):
    """Traversées du polygone par la droite d'abscisse u le long de ex : [(v0, v1)] le long de ey."""
    vs = []
    n = len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        u0, u1 = x0 * ex[0] + y0 * ex[1], x1 * ex[0] + y1 * ex[1]
        if (u0 <= u) != (u1 <= u):
            k = (u - u0) / (u1 - u0)
            vs.append((x0 + (x1 - x0) * k) * ey[0] + (y0 + (y1 - y0) * k) * ey[1])
    vs.sort()
    return [(vs[i], vs[i + 1]) for i in range(0, len(vs) - 1, 2)]


def ceinture(c, modele, vals=None, poses=None, traverse="auto"):
    """Cadre sous le plateau : traverses reliant les pieds, en retrait du bord.
    vals : réglages du piètement (cadre_hauteur, cadre_epaisseur, cadre_retrait, retrait, haut, portee…).
    poses : celles de repartir (pour s'arrêter sur les pieds à section carrée et placer les traverses
    centrales au droit des pieds intermédiaires). traverse : "auto", "aucune" ou "une".
    Rend {"pieces": [{"pts": polygone (x, y), "trou": polygone ou None, "role": "ceinture" | "traverse"}],
    "hauteur", "epaisseur", "retrait", "messages"} ; les pièces vont du dessous du plateau à -hauteur."""
    c = contour(c)
    info = CATALOGUE[modele]
    out = {"pieces": [], "hauteur": 0.0, "epaisseur": 0.0, "retrait": 0.0, "messages": []}
    if info["genre"] != "ponctuel":
        out["messages"].append(u"Cadre sous le plateau : sans objet pour ce piètement (%s)." % info["nom"])
        return out
    if c.n < 3 or c.aire() < 1e-6:
        return out
    v = valeurs(modele, **dict((n, x) for n, x in (vals or {}).items() if n in REGLAGES))
    h, ep, d0 = v["cadre_hauteur"], v["cadre_epaisseur"], v["cadre_retrait"]
    if h > 0.6 * v["hauteur"]:
        h = round(0.6 * v["hauteur"], 4)
        out["messages"].append(u"Ceinture ramenée à %.0f mm de haut (60 %% de la hauteur du pied)." % (h * 1000))
    d1 = d0 + ep
    ctr, ex, ey, Lx, Ly = c.boite_orientee()
    if 2 * d1 >= min(Lx, Ly) or _Contour._aire(c.decale(d1)) <= 1e-6:
        out["messages"].append(u"Ceinture : contour trop étroit pour ce retrait, aucun cadre posé.")
        return out
    out["hauteur"], out["epaisseur"], out["retrait"] = h, ep, d0
    axe = _avec_axe(modele, v)
    demi = v.get("haut", 0.0) / 2.0
    if abs((d0 + d1) / 2.0 - axe) > max(demi, ep / 2.0) + 1e-6:
        out["messages"].append(u"La ceinture ne passe plus par les pieds : rapprocher son retrait de %.0f mm."
                               % (max(0.0, axe - ep / 2.0) * 1000))
    if poses is None:
        poses = repartir(c, modele, axe, v.get("portee"))
    carre = bool(info.get("aligne"))
    coins = [p for p in poses if p.get("role") == "angle" and "sommet" in p]
    if not coins:                                    # contour rond : un anneau
        out["pieces"].append({"pts": c.decale(d0), "trou": c.decale(d1), "role": "ceinture"})
    else:
        coins.sort(key=lambda p: p["sommet"])
        for a, p in enumerate(coins):
            i = p["sommet"]
            j = coins[(a + 1) % len(coins)]["sommet"]
            if j <= i:
                j += c.n
            if not carre:                            # onglet aux angles, la traverse file à travers les pieds
                out["pieces"].append({"pts": _bande(c, d0, d1, i, None, j - 1, None), "role": "ceinture", "trou": None})
                continue
            # section carrée : la traverse s'arrête sur la face de chaque pied
            (ax, ay), _l = c.arete(i)
            pa = c.rentre(i, axe)[0]
            debut = (i, (pa[0] - c.pts[i % c.n][0]) * ax + (pa[1] - c.pts[i % c.n][1]) * ay + demi)
            (bx, by), lb = c.arete(j - 1)
            pb = c.rentre(j, axe)[0]
            fin = (j - 1, (pb[0] - c.pts[(j - 1) % c.n][0]) * bx + (pb[1] - c.pts[(j - 1) % c.n][1]) * by - demi)
            arrets = []
            for q in poses:
                if q.get("role") == "intermediaire" and "arete" in q:
                    k = q["arete"]
                    while k < i:
                        k += c.n
                    if i <= k <= j - 1:
                        arrets.append((k, q["t"]))
            arrets.sort()
            bornes = [debut]
            for k, t in arrets:
                bornes += [(k, t - demi), (k, t + demi)]
            bornes.append(fin)
            for (q0, t0), (q1, t1) in zip(bornes[0::2], bornes[1::2]):
                if (q1, t1) > (q0, t0 + 0.005):
                    out["pieces"].append({"pts": _bande(c, d0, d1, q0, t0, q1, t1), "role": "ceinture", "trou": None})
    # traverses centrales, en travers du grand sens
    if traverse in ("auto", "une"):
        us = []
        for q in poses:
            if q.get("role") == "intermediaire" and abs(math.cos(q["direction"]) * ey[0] + math.sin(q["direction"]) * ey[1]) > 0.7:
                u = q["p"][0] * ex[0] + q["p"][1] * ex[1]
                if not [x for x in us if abs(x - u) < 0.02]:
                    us.append(u)
        cu = ctr[0] * ex[0] + ctr[1] * ex[1]
        if not us:
            libre = Lx - 2 * axe
            m = int(math.ceil(libre / v["portee"])) - 1 if libre > v["portee"] else 0
            if traverse == "une":
                m = max(m, 1)
            us = [cu - libre / 2.0 + libre * q / (m + 1) for q in range(1, m + 1)]
        dedans = c.decale(d1)
        rentre = max(0.0, axe + demi - d1) if carre else 0.0     # jusqu'à la face du pied intermédiaire
        for u in sorted(us):
            for v0, v1 in _coupes(dedans, ex, ey, u):
                v0, v1 = v0 + rentre, v1 - rentre
                if v1 - v0 < 0.02:
                    continue
                pts = [(u0 * ex[0] + w * ey[0], u0 * ex[1] + w * ey[1])
                       for u0, w in ((u - ep / 2, v0), (u + ep / 2, v0), (u + ep / 2, v1), (u - ep / 2, v1))]
                out["pieces"].append({"pts": pts, "trou": None, "role": "traverse"})
    return out


# ----------------------------------------------------------------------------
# Plateau : contour en plan, profil du chant, maillage en quadrilatères
# ----------------------------------------------------------------------------
MARBRE = (226, 222, 214)
PIERRE = (72, 72, 74)
CHANTS = [("droit", u"Droit"), ("arrondi", u"Arrondi"), ("quart", u"Quart-de-rond"), ("biseau", u"Biseauté"),
          ("aminci", u"Aminci par dessous")]
BISEAUX = [("dessus", u"Dessus"), ("dessous", u"Dessous"), ("deux", u"Dessus et dessous")]
MATIERES = [("chene", u"Chêne", CHENE), ("noyer", u"Noyer", NOYER), ("orme", u"Orme", ORME),
            ("laque_noire", u"Laque noire", LAQUE), ("laque_blanche", u"Laque blanche", BLANC),
            ("marbre", u"Marbre clair", MARBRE), ("pierre", u"Pierre sombre", PIERRE),
            ("libre", u"Teinte au choix", None)]
# nom -> (libellé, genre, défaut, minimum, maximum[, choix])
PLATEAU = {
    "plateau": (u"Plateau", "choice", "plateau", None, None, [("plateau", u"Plateau"), ("aucun", u"Aucun")]),
    "plateau_epaisseur": (u"Épaisseur du plateau", "length", 0.030, 0.006, 0.150),
    "plateau_debord": (u"Débord du plateau au-delà du contour", "length", 0.0, 0.0, 0.400),
    "plateau_angles": (u"Rayon des angles du plateau, en plan (contour rectangulaire)", "length", 0.0, 0.0, 1.000),
    "plateau_chant": (u"Profil du chant", "choice", "droit", None, None, CHANTS),
    "plateau_rayon": (u"Rayon de l'arrondi du chant", "length", 0.010, 0.001, 0.150),
    "plateau_biseau_cote": (u"Biseau", "choice", "dessus", None, None, BISEAUX),
    "plateau_biseau": (u"Taille du biseau (chant restant visible, pour un chant aminci)", "length", 0.006, 0.001, 0.140),
    "plateau_biseau_angle": (u"Angle du biseau avec le dessus (degrés)", "real", 45.0, 10.0, 80.0),
    "plateau_matiere": (u"Matière du plateau", "choice", "chene", None, None, [(c, lab) for c, lab, _rgb in MATIERES]),
    "plateau_teinte": (u"Teinte du plateau", "color", [196, 160, 112], None, None),
}
ORDRE_PLATEAU = ["plateau", "plateau_epaisseur", "plateau_debord", "plateau_angles", "plateau_chant", "plateau_rayon",
                 "plateau_biseau_cote", "plateau_biseau", "plateau_biseau_angle", "plateau_matiere", "plateau_teinte"]
ARC = 6               # segments par quart de rond (chant, angles en plan) : 15 degrés chacun
PIED_MINI = 0.03      # hauteur de pied qui reste sous le plateau, au moins


def _teinte(x, defaut):
    """[r, v, b] entiers de 0 à 255 ; le défaut si x n'est pas une teinte. """
    if x is None:
        return list(defaut)
    try:
        t = []
        for q in list(x)[:3]:
            t.append(max(0, min(255, int(q))))
        if len(t) == 3:
            return t
    except (TypeError, ValueError):
        pass
    return list(defaut)


def valeurs_plateau(vals=None):
    """Réglages complets du plateau (sans préfixe), ramenés dans leurs bornes ; vals : ceux qu'on donne."""
    out = {}
    for n in ORDRE_PLATEAU:
        d = PLATEAU[n]
        x = (vals or {}).get(n)
        if d[1] == "choice":
            out[n] = x if x in [q[0] for q in d[5]] or n == "plateau_matiere" and gdl_teintes.dynamique(x) else d[2]
        elif d[1] == "color":
            out[n] = _teinte(x, d[2])
        else:
            try:
                x = d[2] if x is None else float(x)        # float(None) : erreur interne d'IronPython, pas un TypeError
            except (TypeError, ValueError):
                x = d[2]
            out[n] = max(d[3], min(d[4], x if x == x else d[2]))
    return out


def couleur_plateau(vals=None):
    v = valeurs_plateau(vals)
    rgb = dict((c, col) for c, _l, col in MATIERES).get(v["plateau_matiere"])
    if gdl_teintes.dynamique(v["plateau_matiere"]):
        return gdl_teintes.rgb(v["plateau_matiere"], "bois")
    return tuple(rgb) if rgb else tuple(v["plateau_teinte"])


def epaisseur_utile(hauteur, epaisseur):
    """Épaisseur du plateau, limitée pour qu'il reste PIED_MINI de pied sous lui (la hauteur réglée est celle du dessus)."""
    return max(0.0, min(float(epaisseur), float(hauteur) - PIED_MINI))


def est_rectangle(c):
    c = contour(c)
    return c.forme == "polygone" and c.n == 4 and all(abs(abs(c.virage(i)) - math.pi / 2) < 1e-3 for i in range(4))


def contour_plateau(c, debord=0.0, rayon=0.0):
    """Contour du plateau en plan : l'emprise agrandie du débord, ses angles arrondis du rayon si c'est un rectangle.
    Rend (points, rayon appliqué)."""
    c = contour(c)
    pts = c.decale(-debord) if debord > 1e-9 else list(c.pts)
    if rayon <= 1e-6 or not est_rectangle(c):
        return pts, 0.0
    cc = _Contour(pts)
    r = min(rayon, min(cc.arete(0)[1], cc.arete(1)[1]) / 2.0)
    out = []
    for i in range(cc.n):
        (ax, ay), _l = cc.arete(i - 1)
        (bx, by), _l = cc.arete(i)
        x, y = cc.pts[i]
        ox, oy = x - ax * r + bx * r, y - ay * r + by * r        # centre de l'arc
        a0 = math.atan2(-by, -bx)                                 # du centre vers le départ de l'arc
        for j in range(ARC + 1):
            a = a0 + (math.pi / 2) * j / ARC
            out.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return _Contour(out).pts, r


def profil_chant(epaisseur, chant="droit", rayon=0.010, cote="dessus", taille=0.006, angle=45.0, recul_max=None):
    """Profil du chant, du dessus vers le dessous : [(recul vers l'intérieur, cote sous le dessus <= 0)].
    recul_max : recul permis par le contour (demi-largeur). Rend (profil, mesures retenues)."""
    e = float(epaisseur)
    lim = recul_max if recul_max is not None else 1e9
    m = {"chant": chant, "rayon": 0.0, "taille": 0.0, "recul": 0.0}
    if chant in ("arrondi", "quart"):
        r = max(0.0, min(rayon, e / 2.0 if chant == "arrondi" else e, lim))
        m["rayon"] = r
        haut = [(r * (1 - math.sin(a)), -r * (1 - math.cos(a))) for a in [math.pi / 2 * j / ARC for j in range(ARC + 1)]]
        bas = [(d, -e - z) for d, z in reversed(haut)] if chant == "arrondi" else [(0.0, -e)]
        p = haut + bas
    elif chant in ("biseau", "aminci"):
        t = math.tan(math.radians(max(10.0, min(80.0, angle))))
        if chant == "aminci":
            nez = max(0.003, min(taille, e - 0.002))
            run = min((e - nez) / t, lim)
            m["taille"], m["recul"] = nez, run
            p = [(0.0, 0.0), (0.0, -nez), (run, -e)]
        else:
            a = max(0.0, min(taille, e / 2.0 - 0.0005 if cote == "deux" else e))
            run = min(a / t, lim)
            m["taille"], m["recul"] = a, run
            p = ([(run, 0.0), (0.0, -a)] if cote in ("dessus", "deux") else [(0.0, 0.0)]) + \
                ([(0.0, -e + a), (run, -e)] if cote in ("dessous", "deux") else [(0.0, -e)])
    else:
        m["chant"] = "droit"
        p = [(0.0, 0.0), (0.0, -e)]
    out = []
    for q in p:
        if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 1e-7:
            out.append(q)
    return out, m


def _trianguler(pts):
    """Triangles (indices) d'un polygone simple orienté dans le sens direct, par oreilles ; éventail en dernier recours."""
    idx = list(range(len(pts)))
    tri = []

    def aire2(a, b, c):
        return (pts[b][0] - pts[a][0]) * (pts[c][1] - pts[a][1]) - (pts[b][1] - pts[a][1]) * (pts[c][0] - pts[a][0])

    garde = 0
    while len(idx) > 3 and garde < 4 * len(pts) * len(pts) + 16:
        fait = False
        n = len(idx)
        for k in range(n):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % n]
            garde += 1
            s = aire2(a, b, c)
            if s <= 1e-14:
                if abs(s) <= 1e-14:        # sommet aligné : on le retire sans faire de triangle
                    idx.pop(k)
                    fait = True
                    break
                continue
            if any(aire2(a, b, q) >= -1e-14 and aire2(b, c, q) >= -1e-14 and aire2(c, a, q) >= -1e-14
                   for q in idx if q not in (a, b, c)):
                continue
            tri.append((a, b, c))
            idx.pop(k)
            fait = True
            break
        if not fait:
            break
    if len(idx) == 3:
        tri.append(tuple(idx))
    elif len(idx) > 3:
        tri.extend((idx[0], idx[k], idx[k + 1]) for k in range(1, len(idx) - 1))
    return tri


def _convexe(pts):
    n = len(pts)
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = pts[i - 1], pts[i], pts[(i + 1) % n]
        if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) <= 1e-12:
            return False
    return n >= 3


def en_bandes(c, tol=0.0002):
    """Contour lisse repris en paires de points face à face, de part et d'autre du grand axe : le plateau se maille alors en
    bandes droites en travers, tout en quadrilatères. Points plus serrés où le contour tourne ; écart au contour : tol.
    Rend la liste des points (le i-ième fait face au i-ième à partir de la fin), None si le contour a un angle vif ou si une
    droite en travers le coupe plus de deux fois."""
    n = c.n
    if n < 12 or any(abs(c.virage(i)) > math.radians(25) for i in range(n)):
        return None
    P = [(c.arete(i)[1], (c.pts[i][0] + c.pts[(i + 1) % n][0]) / 2.0, (c.pts[i][1] + c.pts[(i + 1) % n][1]) / 2.0) for i in range(n)]
    t = sum(p[0] for p in P)
    ox, oy = sum(l * x for l, x, _y in P) / t, sum(l * y for l, _x, y in P) / t
    xx, yy, xy = (sum(l * f(x - ox, y - oy) for l, x, y in P) for f in (lambda x, y: x * x, lambda x, y: y * y, lambda x, y: x * y))
    a = 0.5 * math.atan2(2.0 * xy, xx - yy) if math.hypot(2.0 * xy, xx - yy) > 1e-3 * (xx + yy) else 0.0      # le grand axe, même de biais
    ex, ey = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    Q = [((x - ox) * ex[0] + (y - oy) * ex[1], (x - ox) * ey[0] + (y - oy) * ey[1]) for x, y in c.pts]
    i0 = min(range(n), key=lambda i: Q[i])
    Q = Q[i0:] + Q[:i0]
    k = max(range(n), key=lambda i: Q[i])
    chaines = [Q[:k + 1], [Q[0]] + Q[:k - 1:-1]]              # d'un bout à l'autre, par chaque côté
    long_ = Q[k][0] - Q[0][0]
    for ch in chaines:
        if len(ch) < 4 or any(b[0] < a[0] - 1e-5 * long_ for a, b in zip(ch, ch[1:])):
            return None

    def besoin(ch):
        """[(x, points voulus depuis le bout)]"""
        out, t = [(ch[0][0], 0.0)], 0.0
        for i in range(1, len(ch)):
            a, b = ch[i - 1], ch[i]
            l = math.hypot(b[0] - a[0], b[1] - a[1])
            tourne = 0.0
            for p, q, r in ((ch[i - 2] if i > 1 else None, a, b), (a, b, ch[i + 1] if i + 1 < len(ch) else None)):
                if p is not None and r is not None:
                    u, v = (q[0] - p[0], q[1] - p[1]), (r[0] - q[0], r[1] - q[1])
                    tourne += abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])) / 2.0
            t += max(l / 0.25, math.sqrt(l * tourne / (8.0 * tol)), tourne / math.radians(15))
            out.append((b[0], t))
        return out

    def lire(table, x):
        for (x0, v0), (x1, v1) in zip(table, table[1:]):
            if x <= x1:
                return v0 if x1 - x0 < 1e-12 else v0 + (v1 - v0) * (x - x0) / (x1 - x0)
        return table[-1][1]
    B = [besoin(ch) for ch in chaines]
    X = sorted(set(x for b in B for x, _t in b))
    cumul = [(0.0, X[0])]
    for a, b in zip(X, X[1:]):        # le côté le plus exigeant décide
        cumul.append((cumul[-1][0] + max(lire(t, b) - lire(t, a) for t in B), b))
    total = cumul[-1][0]
    m = max(4, int(math.ceil(total)))
    xs = [lire(cumul, total * (i + 0.5) / m) for i in range(m)]       # pas de pointe aux bouts : un petit côté droit
    cotes = [[(x, lire(ch, x)) for x in xs] for ch in chaines]
    if min(h[1] - b[1] for b, h in zip(*cotes)) * (1 if cotes[1][m // 2][1] > cotes[0][m // 2][1] else -1) <= 1e-4 and \
            min(b[1] - h[1] for b, h in zip(*cotes)) <= 1e-4:
        return None
    bas, haut = sorted(cotes, key=lambda q: q[m // 2][1])
    return [(ox + x * ex[0] + y * ey[0], oy + x * ex[1] + y * ey[1]) for x, y in bas + haut[::-1]]


def plateau(c, vals=None, z=0.0, reunir=None):
    """Plateau au-dessus du contour : dessus à la cote z. vals : réglages (sans préfixe), les absents à leur défaut.
    reunir(sommets, faces) : réunit les triangles des deux faces en quadrilatères (gdl_quads.reunir_faces).
    Rend {"sommets": [(x, y, z)], "faces": [indices, par 4 ou 3], "contour", "profil", "epaisseur", "mesures", "messages",
    "ngones": [(première face, nombre de faces)] du dessus et du dessous}."""
    c = contour(c)
    v = valeurs_plateau(vals)
    out = {"sommets": [], "faces": [], "contour": [], "profil": [], "epaisseur": 0.0, "mesures": {}, "messages": [], "ngones": []}
    e = v["plateau_epaisseur"]
    if v["plateau"] != "plateau" or c.n < 3 or c.aire() < 1e-6 or e <= 0.0:
        return out
    bord, r_plan = contour_plateau(c, v["plateau_debord"], v["plateau_angles"])
    bandes = en_bandes(_Contour(bord)) if r_plan <= 0.0 else None
    bord = bandes or bord
    cb = _Contour(bord)
    _ctr, _ex, _ey, Lx, Ly = cb.boite_orientee()
    profil, mesures = profil_chant(e, v["plateau_chant"], v["plateau_rayon"], v["plateau_biseau_cote"], v["plateau_biseau"],
                                   v["plateau_biseau_angle"], max(0.0, min(Lx, Ly) / 2.0 - 0.005))
    if v["plateau_chant"] == "aminci" and abs(mesures["taille"] - v["plateau_biseau"]) > 1e-6:
        out["messages"].append(u"Chant aminci : chant visible ramené à %.0f mm." % (mesures["taille"] * 1000))
    if v["plateau_angles"] > 1e-6 and r_plan <= 0.0:
        out["messages"].append(u"Rayon des angles : sans effet, le contour n'est pas un rectangle.")
    n = cb.n
    S, F = [], []
    anneaux = {}
    for d, dz in profil:
        cle = round(d, 7)
        if cle not in anneaux:
            anneaux[cle] = cb.decale(d) if d > 1e-9 else list(cb.pts)
        S.extend((x, y, z + dz) for x, y in anneaux[cle])
    for j in range(len(profil) - 1):
        a, b = j * n, (j + 1) * n
        F.extend((a + i, b + i, b + (i + 1) % n, a + (i + 1) % n) for i in range(n))
    # dessus et dessous : leurs propres sommets (arête vive avec le chant), triangulés puis réunis en quadrilatères
    for j, sens in ((0, 1), (len(profil) - 1, -1)):
        pts = anneaux[round(profil[j][0], 7)]
        base = len(S)
        S.extend((x, y, z + profil[j][1]) for x, y in pts)
        if bandes or _convexe(pts):          # bandes en travers : que des quadrilatères (un triangle au bout si le nombre est impair)
            m = len(pts)
            T = [(i, i + 1, m - 2 - i, m - 1 - i) for i in range((m - 2) // 2)]
            if m % 2:
                T.append((m // 2 - 1, m // 2, m // 2 + 1))
        else:
            T = _trianguler(pts)
        T = [tuple(base + i for i in (f if sens > 0 else f[::-1])) for f in T]
        T = reunir(S, T) if reunir is not None and not bandes else T
        out["ngones"].append((len(F), len(T)))
        F.extend(T)
    out.update({"sommets": S, "faces": F, "contour": bord, "profil": profil, "epaisseur": e, "mesures": mesures,
                "rayon_plan": r_plan})
    return out
