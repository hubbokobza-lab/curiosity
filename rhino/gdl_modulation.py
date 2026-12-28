# -*- coding: utf-8 -*-
"""Modulation : des modules (LFO, courbe, bruit, attracteur, rampe, pas à pas, formule) qui font
varier n'importe quel paramètre des éléments répétés d'un générateur selon u et v.

Voir docs/modulation.md. Réglage stocké dans values["modulation"] :

    {"actif": 1,
     "modules": [{"nom": "LFO 1", "type": "lfo", "forme": "sinus", "periodes": 3, "axe": "u", ...}],
     "liens":   [{"module": "LFO 1", "role": "poteau", "param": "echelle_z",
                  "profondeur": 0.3, "decalage": 0.0, "min": None, "max": None, "pas": 0,
                  "remplacer": 0, "couleur_a": [..], "couleur_b": [..],
                  "roles": [], "u_min": 0.0, "u_max": 1.0, "un_sur": 1, "depart": 0, "indice": "i"}]}

Un module rend f selon (u, v, i, j, p) : entre 0 et 1, entre -1 et 1 s'il est bipolaire, ou la
valeur de l'expression pour une formule. Un lien ajoute profondeur × f (+ décalage) à la valeur
de base du paramètre (Bitwig) ; « remplacer » ignore la base (ancienne loi de a à b).
Plusieurs liens sur un même paramètre s'additionnent.

Portée d'un lien (dans_portee) : il n'agit que sur son rôle (« role » ; vide : tous les rôles, ou
seulement ceux cochés dans « roles »), entre u_min et u_max, et sur un élément sur « un_sur » à
partir de « depart » (indice i des éléments, ou j des rangées si « indice » vaut "j"). Hors de sa
portée, l'élément garde sa valeur de base. Défaut : tout, comme avant la portée.

u, v : position de l'élément, 0..1 (le long de la courbe, sur la trame) ; i, j : indices ;
p : position en mètres (x, y, z) dans le repère du générateur.

Les lois de gdl_repartition (graphe, sinus, attracteur, aléatoire) sont reprises telles quelles ;
ce fichier n'a besoin de Rhino que pour teinter un bloc (teinter) : l'évaluation tourne en Python
pur (tools/test_modulation.py).
"""
from __future__ import division, print_function, absolute_import
import math, json, random

TYPES = [("lfo", "LFO (oscillation)"), ("courbe", "Courbe dessinée"), ("bruit", "Bruit"),
         ("attracteur", "Attracteur (distance à un point)"), ("rampe", "Rampe selon u et v"),
         ("pas", "Pas à pas (suite de valeurs)"), ("formule", "Formule en u et v"),
         ("euclidien", "Séquenceur euclidien"), ("sequenceur", "Séquenceur à 8 pas"),
         ("courbure", "Courbure de la courbe")]
ORIGINAUX = ("lfo", "courbe", "bruit", "attracteur", "rampe", "pas", "formule")  # convertibles en patch
CADENCES = [("indice", "élément par élément"), ("u", "le long de u"), ("v", "le long de v")]
SENS = [("deux", "Les deux sens"), ("gauche", "Virages à gauche seulement"),
        ("droite", "Virages à droite seulement")]
MODES_SEQ = [("marche", "Marche / arrêt"), ("curseurs", "Curseurs (une valeur par pas)")]
NB_PAS_SEQ = 8
FORMES = [("sinus", "Sinus"), ("triangle", "Triangle"), ("carre", "Carré"), ("scie", "Dents de scie"),
          ("lisse", "Aléatoire lissé")]
RAMPES = [("u", "u (0 → 1)"), ("v", "v (0 → 1)"), ("1-u", "1 − u"), ("diagonale", "Diagonale (u + v) / 2"),
          ("radiale", "Distance au centre")]
AXES = [("u", "selon u"), ("v", "selon v")]
COULEUR = "couleur"                       # cible « Couleur de l'élément » (tout bloc)
NEUTRES = {"rotation": 0.0, "echelle": 1.0, "echelle_x": 1.0, "echelle_y": 1.0, "echelle_z": 1.0,
           "decalage_z": 0.0}             # valeur de base des transformations de gdl_repartition

DEFAUTS = {
    "lfo": {"forme": "sinus", "periodes": 2.0, "axe": "u", "phase": 0.0, "largeur": 0.5, "graine": 1, "bipolaire": 1},
    "courbe": {"points": "0:0 0.5:1 1:0", "axe": "u", "bipolaire": 0},
    "bruit": {"echelle": 0.25, "graine": 1, "octaves": 1, "bipolaire": 1},
    "attracteur": {"x": 0.0, "y": 0.0, "z": 0.0, "rayon": 2.0, "douce": 1, "inverser": 0, "bipolaire": 0},
    "rampe": {"rampe": "u", "bipolaire": 0},
    "pas": {"valeurs": "0 1", "axe": "u", "bipolaire": 0},
    "formule": {"expression": "cos(2*pi*u)"},
    "euclidien": {"pas": 8, "impulsions": 3, "rotation": 0, "cadence": "indice", "repetitions": 1.0},
    "sequenceur": dict([("nombre", 4), ("mode", "marche"), ("cadence", "indice"), ("repetitions", 1.0)]
                       + [("marche%d" % k, 1 if k % 2 else 0) for k in range(1, NB_PAS_SEQ + 1)]
                       + [("valeur%d" % k, round((k - 1) / float(NB_PAS_SEQ - 1), 3)) for k in range(1, NB_PAS_SEQ + 1)]),
    "courbure": {"rayon": 0.0, "sens": "deux", "lissage": 0.0, "inverser": 0},
}
NOMS = {"lfo": "LFO", "courbe": "Courbe", "bruit": "Bruit", "attracteur": "Attracteur", "rampe": "Rampe",
        "pas": "Pas", "formule": "Formule", "euclidien": "Euclidien", "sequenceur": "Séquenceur", "courbure": "Courbure"}


def vide():
    return {"actif": 0, "modules": [], "liens": []}


def lire(v):
    """values["modulation"] (dict ou texte JSON) -> dict complet (jamais None)."""
    if isinstance(v, (str, type(u""))):
        try:
            v = json.loads(v) if v.strip() else None
        except ValueError:
            v = None
    if not isinstance(v, dict):
        return vide()
    out = vide()
    out["actif"] = 1 if v.get("actif") else 0
    out["modules"] = [dict(m) for m in v.get("modules") or [] if isinstance(m, dict)]
    out["liens"] = [dict(l) for l in v.get("liens") or [] if isinstance(l, dict)]
    return out


def nouveau_module(typ, existants=()):
    noms = set(m.get("nom") for m in existants)
    n = 1
    while "%s %d" % (NOMS.get(typ, typ), n) in noms:
        n += 1
    m = {"nom": "%s %d" % (NOMS.get(typ, typ), n), "type": typ}
    m.update(DEFAUTS.get(typ, {}))
    return m


def changer_type(m, typ):
    """Même nom, réglages du nouveau type (les liens qui visent ce module restent branchés)."""
    out = {"nom": m.get("nom"), "type": typ}
    out.update(DEFAUTS.get(typ, {}))
    return out


def nouveau_lien(module, role="", param="echelle_z", bornes=None):
    """Branchement d'un module sur role/param. bornes (dict de cible() / bornes_de()) : mode
    « bornes », le module parcourt [min, max] arrondi au pas ; sinon mode additif (profondeur)."""
    l = {"module": module, "role": role, "param": param, "profondeur": 0.2, "decalage": 0.0,
         "min": None, "max": None, "pas": 0.0, "remplacer": 0,
         "couleur_a": [40, 110, 200], "couleur_b": [230, 150, 40]}
    l.update(PORTEE_TOUT)
    if bornes is not None:
        appliquer_bornes(l, bornes)
    return l


# Portée d'un lien : sur quoi il agit (défaut : tout)
PORTEE_TOUT = {"roles": [], "u_min": 0.0, "u_max": 1.0, "un_sur": 1, "depart": 0, "indice": "i"}
INDICES = [("i", "éléments"), ("j", "rangées")]


def dans_portee(l, role, u=None, i=None, j=None):
    """Le lien l agit-il sur l'élément role (u, i, j) ? Rôle : celui du lien, sinon les rôles cochés
    (l["roles"], vide : tous) ; étendue : u entre u_min et u_max ; un élément sur un_sur à partir de
    depart, compté sur i (ou j). Un indice inconnu (objet continu) ne restreint rien."""
    r = l.get("role")
    if r not in (None, ""):
        if r != role:
            return False
    else:
        roles = l.get("roles")
        if roles and role not in roles:
            return False
    a, b = _f(l, "u_min", 0.0), _f(l, "u_max", 1.0)
    if u is not None and (a > 0.0 or b < 1.0):
        lo, hi = sorted((a, b))
        try:
            if not lo - 1e-9 <= float(u) <= hi + 1e-9:
                return False
        except (TypeError, ValueError):
            pass
    n = int(_f(l, "un_sur", 1.0))
    if n > 1:
        k = j if l.get("indice") == "j" else i
        if k is not None:
            try:
                if (int(k) - int(_f(l, "depart", 0.0))) % n != 0:
                    return False
            except (TypeError, ValueError):
                pass
    return True


def portee_texte(l):
    """Portée du lien en mots (vide : tout)."""
    morceaux = []
    if l.get("role") in (None, "") and l.get("roles"):
        morceaux.append(", ".join(l["roles"]))
    a, b = _f(l, "u_min", 0.0), _f(l, "u_max", 1.0)
    if a > 0.0 or b < 1.0:
        morceaux.append("u de %g à %g" % (a, b))
    n = int(_f(l, "un_sur", 1.0))
    if n > 1:
        morceaux.append("1 %s sur %d (dès %d)" % ("rangée" if l.get("indice") == "j" else "élément", n,
                                                  int(_f(l, "depart", 0.0))))
    return " ; ".join(morceaux)


# ----------------------------------------------------------------------------
# Bornes et pas des réglages modulables (interface des générateurs, docs/modulation-interface.md)
# ----------------------------------------------------------------------------
def cible(nom, libelle, mini=0.0, maxi=1.0, pas=0.0, entier=False, unite=""):
    """Réglage modulable déclaré par un générateur : (nom, libellé, bornes). Le libellé affiché
    reçoit l'unité. pas : arrondi des valeurs (0 : continu) ; entier : valeur entière (pas >= 1)."""
    if entier:
        pas = max(1.0, float(pas or 1.0))
    b = {"min": float(mini), "max": float(maxi), "pas": float(pas or 0.0), "entier": bool(entier),
         "unite": unite or ""}
    return (nom, libelle, b)


# bornes proposées pour les transformations (tout bloc) et la couleur quand le générateur n'en donne pas
BORNES_TRANSFO = {
    "rotation": cible("rotation", "Rotation", -30.0, 30.0, 5.0, unite="°")[2],
    "echelle": cible("echelle", "Échelle", 0.8, 1.2, 0.05)[2],
    "echelle_x": cible("echelle_x", "Échelle en x", 0.8, 1.2, 0.05)[2],
    "echelle_y": cible("echelle_y", "Échelle en y", 0.8, 1.2, 0.05)[2],
    "echelle_z": cible("echelle_z", "Échelle en z", 0.8, 1.2, 0.05)[2],
    "decalage_z": cible("decalage_z", "Décalage vertical", 0.0, 0.1, 0.01, unite="m")[2],
    COULEUR: cible(COULEUR, "Couleur", 0.0, 1.0, 0.0)[2],
}


def bornes_auto(valeur, entier=False):
    """Bornes par défaut d'un réglage dont on ne connaît que la valeur : ±50 % (0 à 1 si nulle)."""
    v = float(valeur or 0.0)
    if entier:
        v = int(round(v))
        return cible("", "", max(0, v // 2), max(1, v + v // 2 + 1 if v else 4), 1, True)[2]
    if abs(v) < 1e-9:
        return cible("", "", 0.0, 1.0, 0.0)[2]
    lo, hi = sorted((0.5 * v, 1.5 * v))
    return cible("", "", lo, hi, 0.0)[2]


def bornes_de(cibles, role, param):
    """Bornes déclarées pour role/param dans la liste cibles du générateur (ou celles des
    transformations, ou None si rien n'est connu)."""
    for r, _lab, params in cibles or []:
        if r != role:
            continue
        for c in params:
            if c[0] == param and len(c) > 2 and c[2]:
                return dict(c[2])
    b = BORNES_TRANSFO.get(param)
    return dict(b) if b else None


def appliquer_bornes(l, b):
    """Met le lien l en mode « bornes » avec les bornes b (min, max, pas, entier, unite)."""
    l["mode"] = "bornes"
    l["min"], l["max"] = float(b.get("min", 0.0)), float(b.get("max", 1.0))
    l["pas"] = float(b.get("pas") or 0.0)
    l["entier"] = 1 if b.get("entier") else 0
    l["unite"] = b.get("unite") or ""
    l["remplacer"] = 1
    return l


def dans_bornes(t, l):
    """t (0 à 1) -> valeur entre min et max du lien, arrondie à son pas (à partir du minimum),
    jamais hors de [min, max]."""
    lo, hi = float(l.get("min") or 0.0), float(l.get("max") if l.get("max") is not None else 1.0)
    t = max(0.0, min(1.0, t)) if _fini(t) else 0.0
    x = lo + (hi - lo) * t
    pas = float(l.get("pas") or 0.0)
    if l.get("entier"):
        pas = max(1.0, pas)
    if pas > 0:
        a, b = sorted((lo, hi))
        x = lo + round((x - lo) / pas) * pas
        while x > b + 1e-9:
            x -= pas
        while x < a - 1e-9:
            x += pas
    if l.get("entier"):
        return int(round(x))
    return round(x, 9)


def normaliser(m, f):
    """Sortie du module ramenée entre 0 et 1 (bipolaire : (f + 1) / 2 ; formule et suite de
    valeurs : bornées à 0..1)."""
    if not _fini(f):
        return 0.0
    if m.get("bipolaire") and (m.get("type") or "lfo") != "formule":
        f = (f + 1.0) / 2.0
    return max(0.0, min(1.0, f))


# ----------------------------------------------------------------------------
# Sources
# ----------------------------------------------------------------------------
def _f(m, n, d=0.0):
    try:
        v = m.get(n)
        return d if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return d


def _bruit1(x, graine):
    """Bruit de valeurs lissé à une dimension, entre 0 et 1."""
    x0 = int(math.floor(x))
    a = random.Random(graine * 1000003 + x0 * 7919).random()
    b = random.Random(graine * 1000003 + (x0 + 1) * 7919).random()
    t = x - x0
    t = t * t * (3 - 2 * t)
    return a + (b - a) * t


def _bruit2(x, y, graine):
    """Bruit de valeurs lissé à deux dimensions, entre 0 et 1."""
    x0, y0 = int(math.floor(x)), int(math.floor(y))
    def h(ix, iy):
        return random.Random(graine * 1000003 + ix * 7919 + iy * 104729).random()
    tx, ty = x - x0, y - y0
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a = h(x0, y0) + (h(x0 + 1, y0) - h(x0, y0)) * tx
    b = h(x0, y0 + 1) + (h(x0 + 1, y0 + 1) - h(x0, y0 + 1)) * tx
    return a + (b - a) * ty


_MATH = dict((n, getattr(math, n)) for n in ("cos", "sin", "tan", "acos", "asin", "atan", "atan2", "sqrt",
                                             "exp", "log", "floor", "ceil", "pi", "e", "fabs", "hypot", "pow"))
_MATH.update({"abs": abs, "min": min, "max": max, "round": round, "tau": 2 * math.pi})
_COMPILES = {}


def formule(expr, u, v, i=0, j=0, p=None, autres=None):
    """Valeur d'une expression en u, v, i, j, x, y, z (et autres : entrées a, b, c d'un module du
    patch), avec les seules fonctions mathématiques et bruit1(x, graine)."""
    expr = (expr or "0").strip() or "0"
    code = _COMPILES.get(expr)
    if code is None:
        code = compile(expr.replace("^", "**"), "<formule>", "eval")
        _COMPILES[expr] = code
    q = p or (0.0, 0.0, 0.0)
    env = dict(_MATH)
    env.update({"u": u, "v": v, "i": i, "j": j, "x": q[0], "y": q[1], "z": q[2], "bruit1": _bruit1})
    env.update(autres or {})
    return float(eval(code, {"__builtins__": {}}, env))


def _R():
    import gdl_repartition as R  # lois de la branche garde-corps (graphe, sinus, attracteur…)
    return R


def euclide(n, k, rotation=0):
    """Motif euclidien : n pas, k impulsions réparties au mieux (Bjorklund), décalé de rotation.
    Liste de 0 et 1 ; même motif que les séquenceurs euclidiens (E(3, 8) = 1 0 0 1 0 0 1 0)."""
    n = max(1, int(n))
    k = max(0, min(n, int(k)))
    if k == 0:
        motif = [0] * n
    else:  # Bjorklund : on répartit les restes, groupe par groupe
        a, b = [[1] for _q in range(k)], [[0] for _q in range(n - k)]
        while len(b) > 1:
            m = min(len(a), len(b))
            a, b = [a[q] + b[q] for q in range(m)], (a[m:] if len(a) > m else b[m:])
        motif = [x for g in a + b for x in g]
    r = int(rotation) % n
    return motif[-r:] + motif[:-r] if r else motif


def _pas_courant(m, nb, u, v, i, j):
    """Numéro de pas (0 .. nb-1) : par indice d'élément (i, ou j si cadence v), ou par position
    continue (u ou v, répétée « repetitions » fois). i None : objet continu, la position est u."""
    cad = m.get("cadence") or "indice"
    if cad == "indice" and i is not None:
        return int(i) % nb
    w = v if cad == "v" else u
    rep = max(1e-9, _f(m, "repetitions", 1.0))
    k = int(math.floor(w * rep * nb + 1e-9))
    if w >= 1.0 - 1e-12 and rep * nb > 0:  # u = 1 : dernier pas, pas un tour de plus
        k = int(math.ceil(rep * nb)) - 1
    return k % nb


# ----------------------------------------------------------------------------
# Courbure de la courbe d'entrée du générateur
# ----------------------------------------------------------------------------
class Courbe(object):
    """Courbure signée d'une polyligne (points [x, y, z] en m, une courbe lisse échantillonnée ou une
    vraie polyligne), en fonction de l'abscisse u (0 à 1, longueur d'arc).
    Courbure discrète : angle de virage θ à chaque sommet, signé dans le plan de la courbe
    (+ à gauche, − à droite, vu du côté de la normale : le haut pour une courbe à plat).
    - lissage L > 0 : somme des θ dans une fenêtre de longueur L centrée en u, divisée par L
      (une polyligne : 0 partout sauf autour des angles, sans lissage) ;
    - lissage 0 : θ / (longueur moyenne des deux segments) interpolé entre les sommets (courbe lisse
      échantillonnée finement)."""

    def __init__(self, pts):
        q = []
        for p in pts or []:
            p = [float(c) for c in list(p)[:3]] + [0.0] * (3 - len(list(p)[:3]))
            if not q or sum((p[n] - q[-1][n]) ** 2 for n in range(3)) > 1e-12:
                q.append(p)
        self.pts = q
        self.ferme = len(q) > 3 and sum((q[0][n] - q[-1][n]) ** 2 for n in range(3)) < 1e-10
        self.s = [0.0]
        for a, b in zip(q, q[1:]):
            self.s.append(self.s[-1] + math.sqrt(sum((b[n] - a[n]) ** 2 for n in range(3))))
        self.longueur = self.s[-1]
        self.n = self._normale()
        self.theta = [0.0] * len(q)
        nb = len(q)
        for k in range(nb):
            if 0 < k < nb - 1:
                a, b, c = q[k - 1], q[k], q[k + 1]
            elif self.ferme and k == 0:
                a, b, c = q[-2], q[0], q[1]
            else:
                continue
            self.theta[k] = self._angle(a, b, c)
        if self.ferme and nb > 1:
            self.theta[-1] = 0.0  # même sommet que le premier : compté une fois
        self._max = {}

    def _normale(self):
        q = self.pts
        if not q or max(p[2] for p in q) - min(p[2] for p in q) < 1e-6:
            return (0.0, 0.0, 1.0)
        nx = ny = nz = 0.0  # Newell (polyligne refermée par la pensée)
        for a, b in zip(q, q[1:] + q[:1]):
            nx += (a[1] - b[1]) * (a[2] + b[2])
            ny += (a[2] - b[2]) * (a[0] + b[0])
            nz += (a[0] - b[0]) * (a[1] + b[1])
        l = math.sqrt(nx * nx + ny * ny + nz * nz)
        if l < 1e-9:
            return (0.0, 0.0, 1.0)
        if nz < 0:
            nx, ny, nz = -nx, -ny, -nz
        return (nx / l, ny / l, nz / l)

    def _angle(self, a, b, c):
        t1 = [b[n] - a[n] for n in range(3)]
        t2 = [c[n] - b[n] for n in range(3)]
        x = [t1[1] * t2[2] - t1[2] * t2[1], t1[2] * t2[0] - t1[0] * t2[2], t1[0] * t2[1] - t1[1] * t2[0]]
        sin_ = sum(x[n] * self.n[n] for n in range(3))
        cos_ = sum(t1[n] * t2[n] for n in range(3))
        return math.atan2(sin_, cos_)

    def signee(self, u, lissage=0.0):
        """Courbure signée (1/m) à l'abscisse u."""
        nb = len(self.pts)
        if nb < 3 or self.longueur <= 0:
            return 0.0
        s = max(0.0, min(1.0, float(u))) * self.longueur
        L = max(0.0, float(lissage or 0.0))
        if L > 0:
            a, b = s - L / 2.0, s + L / 2.0
            if not self.ferme:  # fenêtre gardée sur la courbe
                if a < 0:
                    a, b = 0.0, min(self.longueur, L)
                if b > self.longueur:
                    a, b = max(0.0, self.longueur - L), self.longueur
            tot = 0.0
            for k in range(nb - (1 if self.ferme else 0)):
                sk = self.s[k]
                for d in ((0.0, self.longueur, -self.longueur) if self.ferme else (0.0,)):
                    if a - 1e-9 <= sk + d <= b + 1e-9:
                        tot += self.theta[k]
            return tot / max(1e-9, b - a)
        kap = []
        for k in range(nb):
            l1 = self.s[k] - self.s[k - 1] if k > 0 else (self.longueur - self.s[-2] if self.ferme else 0.0)
            l2 = self.s[k + 1] - self.s[k] if k < nb - 1 else 0.0
            kap.append(self.theta[k] / max(1e-9, (l1 + l2) / 2.0) if self.theta[k] else 0.0)
        for k in range(nb - 1):
            if self.s[k] <= s <= self.s[k + 1]:
                d = self.s[k + 1] - self.s[k]
                t = (s - self.s[k]) / d if d > 0 else 0.0
                return kap[k] * (1 - t) + kap[k + 1] * t
        return kap[-1]

    def valeur(self, u, sens="deux", lissage=0.0):
        k = self.signee(u, lissage)
        if sens == "gauche":
            return max(0.0, k)
        if sens == "droite":
            return max(0.0, -k)
        return abs(k)

    def maximum(self, sens="deux", lissage=0.0, n=400):
        cle = (sens, round(float(lissage or 0.0), 6))
        if cle not in self._max:
            us = [k / float(n) for k in range(n + 1)] + [x / self.longueur for x in self.s if self.longueur > 0]
            self._max[cle] = max([self.valeur(w, sens, lissage) for w in us] or [0.0])
        return self._max[cle]


_COURBES = {}


def courbe_de(pts):
    """Courbe (mise en cache) d'une liste de points ; None si moins de 2 points."""
    if not pts or len(pts) < 2:
        return None
    if isinstance(pts, Courbe):
        return pts
    cle = tuple(tuple(round(float(c), 6) for c in list(p)[:3]) for p in pts)
    c = _COURBES.get(cle)
    if c is None:
        if len(_COURBES) > 32:
            _COURBES.clear()
        c = _COURBES[cle] = Courbe(pts)
    return c


def points_de_courbe(crv, n=200, k=1.0):
    """Points [x, y, z] (en m si k est le facteur d'unités du document) d'une courbe Rhino, pour la
    passer à loi/valeur(courbe=...). Polyligne : ses sommets ; sinon n points à longueur égale."""
    ok, pl = False, None
    try:
        ok, pl = crv.TryGetPolyline()
    except Exception:
        ok = False
    if ok and pl is not None:
        pts = list(pl)
    else:
        ts = crv.DivideByCount(max(2, int(n)), True)
        pts = [crv.PointAt(t) for t in ts]
        if crv.IsClosed and pts:
            pts.append(pts[0])
    return [[p.X / k, p.Y / k, p.Z / k] for p in pts]


def courbure(m, u, courbe):
    """Sortie du module « courbure » : 0 où la courbe est droite, 1 où elle tourne le plus serré (ou
    au rayon de référence m["rayon"], en m)."""
    c = courbe_de(courbe)
    f = 0.0
    if c is not None:
        sens = m.get("sens") or "deux"
        L = max(0.0, _f(m, "lissage", 0.0))
        r = _f(m, "rayon", 0.0)
        ref = 1.0 / r if r > 0 else c.maximum(sens, L)
        f = min(1.0, c.valeur(u, sens, L) / ref) if ref > 1e-12 else 0.0
    return 1.0 - f if m.get("inverser") else f


def source(m, u, v=0.0, i=0, j=0, p=None, courbe=None):
    """Valeur du module m pour un élément (i, j : indices ; None pour un point d'un objet continu).
    courbe : points de la courbe d'entrée du générateur (module « courbure »)."""
    typ = m.get("type") or "lfo"
    if typ == "courbure":
        return courbure(m, u, courbe)
    if typ == "euclidien":
        n = max(1, int(_f(m, "pas", 8)))
        motif = euclide(n, _f(m, "impulsions", 3), _f(m, "rotation", 0))
        return float(motif[_pas_courant(m, n, u, v, i, j)])
    if typ == "sequenceur":
        n = max(1, min(NB_PAS_SEQ, int(_f(m, "nombre", 4))))
        k = _pas_courant(m, n, u, v, i, j) + 1
        if (m.get("mode") or "marche") == "curseurs":
            return max(0.0, min(1.0, _f(m, "valeur%d" % k, 0.0)))
        return 1.0 if m.get("marche%d" % k) else 0.0
    w = v if m.get("axe") == "v" else u
    if typ == "formule":
        try:
            return formule(m.get("expression"), u, v, i if i is not None else 0, j if j is not None else 0, p)
        except Exception:
            return 0.0
    if typ == "lfo":
        x = w * _f(m, "periodes", 1.0) + _f(m, "phase")
        forme = m.get("forme") or "sinus"
        if forme == "sinus":
            # même sinus que gdl_repartition.evaluer, mais 0 période donne bien une constante
            # (evaluer lit « periodes or 1 » : 0 y devient 1)
            f = 0.5 + 0.5 * math.sin(2 * math.pi * x)
        elif forme == "triangle":
            f = 1.0 - abs(2.0 * (x % 1.0) - 1.0)
        elif forme == "carre":
            f = 1.0 if (x % 1.0) < _f(m, "largeur", 0.5) else 0.0
        elif forme == "scie":
            f = x % 1.0
        else:  # aléatoire lissé
            f = _bruit1(x, int(_f(m, "graine", 1)))
    elif typ == "courbe":
        R = _R()
        f = R._interpole(R.graphe(m.get("points")), w)
    elif typ == "bruit":
        e = max(1e-6, _f(m, "echelle", 0.25))
        g = int(_f(m, "graine", 1))
        f, amp, tot = 0.0, 1.0, 0.0
        for o in range(max(1, int(_f(m, "octaves", 1)))):
            f += amp * _bruit2(u / e * 2 ** o, v / e * 2 ** o, g + o)
            tot += amp
            amp *= 0.5
        f /= tot
    elif typ == "attracteur":
        c = [_f(m, "x"), _f(m, "y"), _f(m, "z")]
        q = p if p is not None else (u, v, 0.0)
        d = math.sqrt(sum((q[n] - c[n]) ** 2 for n in range(3)))
        f = min(1.0, d / max(1e-9, _f(m, "rayon", 1.0)))
        if m.get("douce"):
            f = f * f * (3 - 2 * f)
        f = 1.0 - f  # proche du point : 1
        if m.get("inverser"):
            f = 1.0 - f
    elif typ == "rampe":
        r = m.get("rampe") or "u"
        f = {"u": u, "v": v, "1-u": 1.0 - u, "diagonale": (u + v) / 2.0}.get(r)
        if f is None:  # radiale
            f = min(1.0, math.hypot(u - 0.5, v - 0.5) / math.sqrt(0.5))
    elif typ == "pas":
        vals = []
        for t in (m.get("valeurs") or "0 1").replace(",", " ").replace(";", " ").split():
            try:
                vals.append(float(t))
            except ValueError:
                pass
        n = j if m.get("axe") == "v" else i
        if n is None:  # objet continu : la suite parcourue une fois le long de u (ou v)
            w2 = v if m.get("axe") == "v" else u
            n = min(len(vals) - 1, int(w2 * len(vals))) if vals else 0
        return vals[int(n) % len(vals)] if vals else 0.0
    else:
        f = w
    if m.get("bipolaire"):
        f = 2.0 * f - 1.0
    return f


# ----------------------------------------------------------------------------
# Liens
# ----------------------------------------------------------------------------
def _borne(x, l):
    if not (x == x and x not in (float("inf"), float("-inf"))):
        return x  # valeur infinie : garde_fou la remplace
    lo, hi = l.get("min"), l.get("max")
    if lo not in (None, ""):
        x = max(x, float(lo))
    if hi not in (None, ""):
        x = min(x, float(hi))
    pas = _f(l, "pas")
    if pas > 0:
        x = round(x / pas) * pas
    return x


# Garde-fous : une valeur modulée ne doit jamais casser l'élément (échelle nulle ou négative =
# pièce retournée ou écrasée, valeur infinie, décalage démesuré). Les valeurs ramenées dans ces
# limites sont comptées, pour un message en fin de pose (message_bornes).
LIMITES = {"echelle": (0.05, 20.0), "echelle_x": (0.05, 20.0), "echelle_y": (0.05, 20.0),
           "echelle_z": (0.05, 20.0), "decalage_z": (-10.0, 10.0), "rotation": (-36000.0, 36000.0)}
LIBELLES = {"echelle": "échelle", "echelle_x": "échelle en x", "echelle_y": "échelle en y",
            "echelle_z": "échelle en z", "decalage_z": "décalage vertical", "rotation": "rotation",
            "hauteur": "hauteur"}
_bornees = {}


def remettre_bornes():
    _bornees.clear()


def noter_borne(param):
    _bornees[param] = _bornees.get(param, 0) + 1


def message_bornes():
    """Texte des valeurs ramenées dans leurs limites depuis remettre_bornes(), ou ""."""
    if not _bornees:
        return ""
    return "Modulation : valeurs trop fortes ramenées dans les limites (%s)." % ", ".join(
        "%s : %d" % (LIBELLES.get(k, k), n) for k, n in sorted(_bornees.items()))


def _fini(x):
    return x == x and x not in (float("inf"), float("-inf"))


def garde_fou(param, x, limites=None):
    """x ramené dans les limites du paramètre (LIMITES, ou limites = (min, max)) ; noté s'il change."""
    lim = limites or LIMITES.get(param)
    if not _fini(x):
        noter_borne(param)
        x = NEUTRES.get(param, lim[0] if lim else 0.0)
    if lim is not None and not (lim[0] <= x <= lim[1]):
        noter_borne(param)
        x = max(lim[0], min(lim[1], x))
    return x


def _melange(a, b, t):
    t = max(0.0, min(1.0, t)) if _fini(t) else 0.0
    return [int(round(a[k] + (b[k] - a[k]) * t)) for k in range(3)]


def appliquer(mod, role, vals, u, v=0.0, i=0, j=0, p=None, base=None, courbe=None):
    """vals modifiés par les liens de mod qui visent role. base(role, param) -> valeur réglée
    du paramètre quand vals ne la donne pas (défaut du composant GDL) ; transformations : neutre."""
    mod = lire(mod)
    out = dict(vals or {})
    if not mod["actif"]:
        return out
    modules = dict((m.get("nom"), m) for m in mod["modules"])
    apports, couleurs, bornes = {}, {}, {}
    for l in mod["liens"]:
        m = modules.get(l.get("module"))
        param = l.get("param")
        if m is None or not param or not dans_portee(l, role, u, i, j):
            continue
        f = source(m, u, v, i, j, p, courbe)
        if l.get("mode") == "bornes":  # le module parcourt [min, max] (plusieurs liens : t additionnés)
            t = normaliser(m, f)
            if param == COULEUR:
                couleurs[param] = (couleurs.get(param, (0.0, l))[0] + t, l)
                continue
            b = bornes.setdefault(param, [0.0, l])
            b[0] += t
            continue
        x = _f(l, "decalage") + _f(l, "profondeur", 1.0) * f
        if param == COULEUR:
            couleurs[param] = (couleurs.get(param, (0.0, l))[0] + x, l)
            continue
        a = apports.setdefault(param, [0.0, False, []])
        a[0] += x
        a[2].append(l)
        if l.get("remplacer"):
            a[1] = True
    for param, (somme, remplacer, liens) in apports.items():
        if remplacer:
            b = 0.0
        elif param in out:
            b = float(out[param])
        elif param in NEUTRES:
            b = NEUTRES[param]
        else:
            b = float(base(role, param)) if base is not None and base(role, param) is not None else 0.0
        x = b + somme
        for l in liens:
            x = _borne(x, l)
        out[param] = round(garde_fou(param, x), 6)
    for param, (t, l) in bornes.items():
        x = dans_bornes(t, l)
        if param in apports:  # un lien additif s'y ajoute : borné ensuite à [min, max]
            lo, hi = sorted((float(l.get("min") or 0.0), float(l.get("max") or 0.0)))
            x = max(lo, min(hi, x + apports[param][0]))
        out[param] = garde_fou(param, x) if not l.get("entier") else int(garde_fou(param, x))
    for param, (t, l) in couleurs.items():
        out[COULEUR] = _melange(l.get("couleur_a") or [0, 0, 0], l.get("couleur_b") or [255, 255, 255], t)
    return out


def loi(values, loi_existante=None, base=None, courbe=None):
    """f(role, i, j, s, t, vals, p=None) -> vals, même signature que gdl_repartition.loi :
    la loi existante (onglet Variation des anciens réglages) puis la modulation.
    courbe : points [x, y, z] de la courbe d'entrée (module « courbure ») ; par défaut
    values["courbe"] quand c'est une liste de points."""
    if courbe is None:
        c = (values or {}).get("courbe")
        courbe = c if isinstance(c, (list, tuple)) else None
    brut = (values or {}).get("modulation")
    if isinstance(brut, dict) and brut.get("version") == 2:  # patch à la VCV Rack (gdl_patch)
        import gdl_patch
        patch = gdl_patch.Patch(brut)
        actif = patch.patch["actif"]
        appl = lambda role, out, s, t, i, j, q: patch.appliquer(role, out, s, t, i, j, q, base)
    else:
        mod = lire(brut)
        actif = mod["actif"]
        appl = lambda role, out, s, t, i, j, q: appliquer(mod, role, out, s, t, i, j, q, base, courbe)

    def f(role, i, j, s, t, vals, p=None):
        out = loi_existante(role, i, j, s, t, vals, p) if loi_existante else dict(vals or {})
        if not actif:
            return out
        q = (p.X, p.Y, p.Z) if p is not None and hasattr(p, "X") else p
        return appl(role, out, s, t, i, j, q)
    return f


def valeur(values, role, param, u, v=0.0, base=None, p=None, courbe=None):
    """Valeur modulée de role/param au point d'abscisse u (0 à 1) d'un objet CONTINU (banquette :
    profil le long de la courbe), sans indice d'élément : les séquenceurs « élément par élément »
    y avancent avec u. base : valeur réglée du paramètre (rendue telle quelle sans modulation)."""
    f = loi(values, courbe=courbe)
    vals = {} if base is None else {param: base}
    out = f(role, None, None, float(u), float(v), vals, p)
    return out.get(param, base)


def echantillonner(values, role, param, n=32, base=None, v=0.0, courbe=None):
    """[(u, valeur)] en n + 1 points réguliers de 0 à 1 : le profil d'un réglage le long d'un objet
    continu, à interpoler ou à poser en sections."""
    n = max(1, int(n))
    return [(k / float(n), valeur(values, role, param, k / float(n), v, base, None, courbe)) for k in range(n + 1)]


def depuis_loi(loi_):
    """Ancienne loi de l'onglet Variation (gdl_repartition) -> réglage de modulation équivalent
    (lien en mode « remplacer » : de a à b)."""
    if not loi_ or not loi_.get("param"):
        return None
    typ = loi_.get("type") or "lineaire"
    if typ == "graphe":
        m = {"type": "courbe", "points": loi_.get("points") or "0:0 1:1", "axe": loi_.get("axe") or "u"}
    elif typ == "sinus":
        m = {"type": "lfo", "forme": "sinus", "periodes": loi_.get("periodes") or 1.0,
             "phase": loi_.get("phase") or 0.0, "axe": loi_.get("axe") or "u"}
    elif typ == "attracteur":
        c = list(loi_.get("attracteur") or [0, 0, 0]) + [0, 0, 0]
        # ancienne loi : f = d / rayon (0 au point) ; ici 1 au point, d'où inverser
        m = {"type": "attracteur", "x": c[0], "y": c[1], "z": c[2], "rayon": loi_.get("rayon") or 1.0,
             "douce": 0, "inverser": 1}
    elif typ == "aleatoire":
        # tirage fixé par la graine : une suite de valeurs répétée (pas à pas)
        rnd = random.Random(int(loi_.get("graine") or 0))
        m = {"type": "pas", "valeurs": " ".join("%.4f" % rnd.random() for _k in range(64))}
    else:
        m = {"type": "rampe", "rampe": "u"}
    m["nom"] = "Variation"
    m["bipolaire"] = 0
    a = float(loi_.get("a") or 0.0)
    b = float(loi_.get("b") if loi_.get("b") is not None else 1.0)
    l = nouveau_lien("Variation", loi_.get("role") or "", loi_["param"])
    l.update({"profondeur": b - a, "decalage": a, "remplacer": 1, "pas": float(loi_.get("pas") or 0.0)})
    return {"actif": 1, "modules": [m], "liens": [l]}


def resume(mod):
    """Texte court pour le texte utilisateur « Modulation » de l'objet."""
    if isinstance(mod, dict) and mod.get("version") == 2:
        if not mod.get("actif"):
            return ""
        noms = dict((m.get("id"), m.get("nom") or m.get("id")) for m in mod.get("modules") or [])
        return "; ".join("%s.%s -> %s.%s" % (noms.get(c["de"][0], c["de"][0]), c["de"][1],
                                             noms.get(c["vers"][0], c["vers"][0]), c["vers"][1])
                         for c in mod.get("cables") or [] if c.get("de") and c.get("vers"))
    mod = lire(mod)
    if not mod["actif"] or not mod["liens"]:
        return ""
    return "; ".join("%s -> %s%s%s" % (l.get("module"), (l.get("role") + " : ") if l.get("role") else "", l.get("param"),
                                       (" (%s)" % portee_texte(l)) if portee_texte(l) else "")
                     for l in mod["liens"])


# ----------------------------------------------------------------------------
# Couleur d'un élément (Rhino)
# ----------------------------------------------------------------------------
PREFIXE_TEINTE = "Curiosity teinte "


def teinter(doc, defn, rgb):
    """Copie de la définition dont tous les objets prennent la couleur rgb (blocs imbriqués
    teintés aussi). Une définition par (bloc, couleur), réutilisée."""
    import hashlib
    import Rhino.DocObjects as rdo
    from System.Drawing import Color
    rgb = [int(c) for c in rgb]
    nom = "%s%s %02x%02x%02x" % (PREFIXE_TEINTE, hashlib.md5(defn.Name.encode("utf-8")).hexdigest()[:8], rgb[0], rgb[1], rgb[2])
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None:
        return d
    geoms, attrs = [], []
    for o in defn.GetObjects():
        a = o.Attributes.Duplicate()
        a.ObjectColor = Color.FromArgb(rgb[0], rgb[1], rgb[2])
        a.ColorSource = rdo.ObjectColorSource.ColorFromObject
        if isinstance(o, rdo.InstanceObject):
            import Rhino.Geometry as rg
            sous = teinter(doc, o.InstanceDefinition, rgb)
            geoms.append(rg.InstanceReferenceGeometry(sous.Id, o.InstanceXform))
        else:
            geoms.append(o.Geometry.Duplicate())
        attrs.append(a)
    if not geoms:
        return defn
    import Rhino.Geometry as rg
    idx = doc.InstanceDefinitions.Add(nom, "Teinte de %s" % defn.Name, rg.Point3d.Origin, geoms, attrs)
    return doc.InstanceDefinitions[idx] if idx >= 0 else defn
