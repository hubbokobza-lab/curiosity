# -*- coding: utf-8 -*-
"""La trame du mur-rideau, sans Rhino : rythme des travées, décalages en u et en v, alternance des panneaux.

u : la direction des travées (« largeurs »), v : celle des rangs (« hauteurs »). Tout est en fractions 0..1 du mur déroulé ;
gdl_mur_rideau.grille en fait des points sur la surface.

Décalages, en fraction de travée ou de rang :
  u seul      un rang sur deux est décalé : les traverses filent, les montants s'arrêtent à chaque rang ;
  v seul      une travée sur deux est décalée : les montants filent, les traverses s'arrêtent à chaque travée ;
  u et v      appareillage croisé : montants et traverses sautent à tour de rôle, un nœud sur deux chacun. Aucun joint ne file d'un bord
              à l'autre, et chaque panneau reste un rectangle (décaler rangs ET travées d'un bloc laisserait des trous)."""
from __future__ import division, print_function, absolute_import
import re

REGULIER, ALTERNE, PROGRESSIF, ALEATOIRE, PROPORTIONS = "", "alterne", "progressif", "aleatoire", "proportions"
RYTHMES = [(REGULIER, "Régulier"), (ALTERNE, "Alterné : large, étroit"), (PROGRESSIF, "Progressif : étroit vers large"),
           (ALEATOIRE, "Aléatoire"), (PROPORTIONS, "Proportions qui se répètent")]
LIBRE = -1.0                        # « Autre valeur » d'un décalage : lue dans <réglage>_libre
DECALAGES = [(0.0, "Aucun"), (0.5, "1/2 (quinconce)"), (1.0 / 3.0, "1/3"), (0.25, "1/4"), (LIBRE, "Autre valeur…")]
UN_SEUL, EN_U, EN_V, DAMIER = "", "u", "v", "damier"
ALTERNANCES = [(UN_SEUL, "Un seul type"), (EN_U, "D'une travée à l'autre"), (EN_V, "D'un rang à l'autre"), (DAMIER, "En damier")]
LETTRES = "ABC"


# ----------------------------------------------------------------------------
# Rythme
# ----------------------------------------------------------------------------
def nombres(texte):
    """« 1, 2, 1 » ou « 1 2 1 » ou « 1;2,5;1 » -> [1.0, 2.0, 1.0] ; ce qui n'est pas un nombre positif est ignoré."""
    t = u"%s" % (texte or u"")
    t = t.replace(",", ".").replace(";", " ") if ";" in t else t.replace(",", " ")
    return [x for x in (float(q) for q in re.findall(r"\d+(?:\.\d+)?", t)) if x > 0]


def _tirage(graine, i):
    """Nombre de 0 à 1 ; le même dans Python 3 et IronPython, pour qu'un mur refait garde sa trame."""
    x = (int(graine) * 1103515245 + (i + 1) * 12345 + 1013904223) % 2147483648
    for _q in range(3):
        x = (x * 1103515245 + 12345) % 2147483648
        x ^= x >> 11
    return (x % 1000003) / 1000003.0


def autre_tirage(graine):
    return int(graine or 0) % 99999 + 1


def parts(n, rythme, mini=0.6, maxi=1.4, graine=1, proportions=""):
    """Largeurs relatives de n travées (moyenne 1). mini, maxi : la plus petite et la plus grande, par rapport à la moyenne."""
    mini, maxi = min(mini, maxi), max(mini, maxi)
    if rythme == ALTERNE:
        p = [mini if i % 2 else maxi for i in range(n)]
    elif rythme == PROGRESSIF:
        p = [mini + (maxi - mini) * (i / (n - 1.0) if n > 1 else 0.5) for i in range(n)]
    elif rythme == ALEATOIRE:
        mini, maxi = min(mini, 1.0), max(maxi, 1.0)
        p = [mini + (maxi - mini) * _tirage(graine, i) for i in range(n)]
        for _q in range(60):               # moyenne ramenée à 1 sans sortir des bornes
            e = 1.0 - sum(p) / n
            if abs(e) < 1e-12:
                break
            p = [min(maxi, max(mini, x + e)) for x in p]
    elif rythme == PROPORTIONS:
        s = nombres(proportions) or [1.0]
        p = [s[i % len(s)] for i in range(n)]
    else:
        p = [1.0] * n
    m = sum(p) / n
    return [x / m for x in p]


def rythmer(L, taille, marge, rythme, plancher=0.0, **q):
    """Divisions (fractions de L) d'une longueur L en travées de largeur moyenne « taille ». Rend (positions, travée moyenne).
    plancher : aucune travée plus étroite, dans l'unité de L, quitte à en poser moins (sauf « proportions », que l'utilisateur écrit)."""
    a = marge / L if L > 0 else 0.0
    lo, hi = a, max(1.0 - a, a + 1e-9)
    n = max(1, int(round(L * (hi - lo) / taille))) if taille > 0 else 1
    n = min(n, 5000)
    if plancher > 0 and rythme != PROPORTIONS:
        n = max(1, min(n, int(L * (hi - lo) / plancher + 1e-9)))
    p = parts(n, rythme, **q)
    bas = min(1.0, plancher * n / (L * (hi - lo))) if plancher > 0 and rythme != PROPORTIONS else 0.0
    if min(p) < bas:                       # contraste réduit autour de la moyenne : l'ordre des travées ne change pas
        c = (1.0 - bas) / (1.0 - min(p))
        p = [1.0 + (x - 1.0) * c for x in p]
    pos, s = [lo], 0.0
    for x in p:
        s += x
        pos.append(lo + (hi - lo) * s / n)
    pos[-1] = hi
    return pos, (hi - lo) / n


# ----------------------------------------------------------------------------
# Suites de tailles
# ----------------------------------------------------------------------------
def lire(texte):
    """« 120, 60*, 60 » -> [(120.0, False), (60.0, True), (60.0, False)] (unités du modèle). Une étoile après un nombre (« 60* » ou
    « 60 * ») le marque comme ouvrant. Séparateurs : virgule suivie d'une espace, espace ou point-virgule ; avec un point-virgule, la
    virgule est décimale."""
    if texte is None:
        return []
    if isinstance(texte, (int, float)):
        return [(float(texte), False)] if texte > 0 else []
    # l'étoile se colle à son nombre, et sépare du suivant : « 10*,50 » n'est pas un nombre à virgule
    t = re.sub(r"[\s*]*\*[\s*]*", "* ", texte.strip()).strip()
    if ";" in t:
        morceaux = [m.replace(",", ".") for m in t.split(";")]
    elif "," in t and " " not in t and t.count(",") == 1 and "." not in t:
        morceaux = [t.replace(",", ".")]            # « 1,5 » : décimale
    else:
        morceaux = t.replace(",", " ").split()
    out = []
    for m in morceaux:
        m = m.strip()
        try:
            v = float(m.rstrip("*"))
        except ValueError:
            continue
        if v > 0:
            out.append((v, m.endswith("*")))
    return out


def tailles(texte, k=1.0):
    """Les nombres seuls d'une suite de tailles."""
    return [v for v, _e in lire(texte)]


def etoiles(texte):
    """« 120, 60*, 60 » -> [False, True, False] ; [] si aucune n'est étoilée."""
    e = [q for _v, q in lire(texte)]
    return e if any(e) else []


def convertir(texte, k):
    """La même suite, nombres multipliés par k, étoiles gardées ; le texte tel quel s'il n'a rien de lisible."""
    return ", ".join("%g%s" % (round(v * k, 6), "*" if e else "") for v, e in lire(texte)) or texte


def modules(L, tailles, marge):
    """Positions (fractions 0..1 de L) des divisions d'une longueur L, marges comprises : la suite
    se répète, puis le tout est mis à l'échelle pour tomber juste. Rend (positions, 1er module)."""
    lo, hi = marge / L if L > 0 else 0.0, 1.0 - (marge / L if L > 0 else 0.0)
    if hi - lo <= 1e-9 or not tailles:
        return [lo, max(hi, lo + 1e-9)], hi - lo
    utile = L * (hi - lo)
    sommes, s, n = [0.0], 0.0, 0
    while s < utile and n < 5000:
        s += tailles[n % len(tailles)]
        sommes.append(s)
        n += 1
    # nombre de modules dont le total est le plus proche de la longueur utile
    N = min(range(1, len(sommes)), key=lambda q: abs(sommes[q] - utile))
    f = (hi - lo) / sommes[N]
    pos = [lo + sommes[q] * f for q in range(N + 1)]
    pos[-1] = hi
    return pos, pos[1] - pos[0]


def travees(L, tailles, marge, opt, sens, k):
    """Divisions d'un côté du mur : la suite de tailles telle quelle, ou un rythme autour de sa moyenne."""
    rythme = opt.get("rythme_" + sens) or REGULIER
    if rythme == REGULIER or not tailles:
        return modules(L, tailles, marge)
    plancher = float(opt.get("plancher_" + sens) or 0.0) * k
    return rythmer(L, sum(tailles) / len(tailles), marge, rythme, mini=opt.get("mini_" + sens, 60) / 100.0, maxi=opt.get("maxi_" + sens, 140) / 100.0,
                      graine=opt.get("tirage_" + sens, 1), proportions=opt.get("proportions_" + sens), plancher=plancher)


# ----------------------------------------------------------------------------
# Étoiles : les cases qui s'ouvrent
#   Une étoile appartient à une taille de la suite, pas à un endroit du mur. Elle la suit donc partout :
#     suite qui se répète   l'étoile se répète avec elle ; la mise à l'échelle n'y change rien ;
#     rythme                la travée n° q prend l'étoile de la taille n° q de la suite, qui tourne en boucle ;
#     « proportions »       de même ; si les proportions ont elles-mêmes des étoiles (« 1, 2*, 1 »), ce sont elles qui comptent ;
#     décalage              la rangée glisse avec ses étoiles ; le morceau qui entre au début prend celle de la taille d'avant dans
#                           la suite, comme si la trame continuait au-delà du bord ;
#     pose couchée          « largeurs » et « hauteurs » changent de sens avec leurs étoiles.
# ----------------------------------------------------------------------------
def etoiles_de(opt, cle, sens):
    """Étoiles de la suite « cle » (largeurs, hauteurs), dans le sens « sens » (u, v), dans l'ordre où elles se répètent."""
    if opt.get("rythme_" + sens) == PROPORTIONS:
        t = u"%s" % (opt.get("proportions_" + sens) or u"")
        if "*" in t:
            t = re.sub(r"\s*\*", "*", t)
            t = t.replace(",", ".").replace(";", " ") if ";" in t else t.replace(",", " ")
            e = [q == "*" for x, q in re.findall(r"(\d+(?:\.\d+)?)(\*?)", t) if float(x) > 0]
            if any(e):
                return e
    return etoiles(opt.get(cle))


def etoilee(e, q):
    """La travée q (-1 : celle d'avant le bord) est-elle étoilée ?"""
    return bool(e) and e[q % len(e)]


def travee_de(lignes, a, b):
    """Numéro de la travée que montre le morceau [a, b] d'une rangée décalée. lignes : début de chaque travée, décalage compris ; -1 : la
    travée d'avant la première ligne. Un morceau à cheval sur deux (une ligne trop serrée est retirée) prend celle qu'il montre le plus."""
    L = [(-1e9, lignes[0])] + list(zip(lignes, list(lignes[1:]) + [1e9]))
    parts_ = [min(b, d) - max(a, c) for c, d in L]
    return max(range(len(L)), key=lambda q: (round(parts_[q], 9), -q)) - 1


# ----------------------------------------------------------------------------
# Décalages
# ----------------------------------------------------------------------------
def fraction(opt, nom):
    """Décalage choisi, de 0 à 0,95 de travée."""
    v = opt.get(nom)
    if v is not None and abs(float(v) - LIBRE) < 1e-9:
        v = opt.get(nom + "_libre")
    v = float(v or 0.0)
    return min(0.95, v) if v > 0.01 else 0.0


def ancien(opt):
    """(n, par colonnes) du décalage « sur n rangs » d'un mur posé avant la 0.5.3, ou None. Il reste en vigueur tant que ses deux
    remplaçants sont absents, ou tels que la reprise les a mis : un mur en tiers successifs n'est pas ramené de force à « un rang sur deux »."""
    n = int(opt.get("decalage") or 1)
    if n < 2:
        return None
    col = opt.get("decalageSens", 0) == 1
    if "decalage_u" in opt or "decalage_v" in opt:
        voulu, autre = ("decalage_v", "decalage_u") if col else ("decalage_u", "decalage_v")
        if fraction(opt, autre) or abs(fraction(opt, voulu) - 1.0 / n) > 1e-3:
            return None
    return n, col


def reprendre(opt):
    """Réglages d'aujourd'hui pour un ancien décalage, là où ils manquent."""
    n = int(opt.get("decalage") or 1)
    if n > 1 and "decalage_u" not in opt and "decalage_v" not in opt:
        col = opt.get("decalageSens", 0) == 1
        connu = [v for v, _l in DECALAGES if abs(v - 1.0 / n) < 1e-9]
        for nom, f in (("decalage_u", 0.0 if col else 1.0 / n), ("decalage_v", 1.0 / n if col else 0.0)):
            opt[nom] = 0.0 if not f else connu[0] if connu else LIBRE
            if f:
                opt[nom + "_libre"] = f
    return opt


def rangee(pos, f, mini):
    """Divisions intérieures d'une rangée décalée : chaque ligne avance de la fraction f de la travée qui la suit. Rien de plus étroit que mini."""
    out = []
    for i in range(len(pos) - 1):
        p = pos[i] + f * (pos[i + 1] - pos[i])
        if p > pos[0] + mini and p < pos[-1] - mini and not (out and p - out[-1] < mini):
            out.append(p)
    return out


def rangees(pos, n, f, mini):
    """Divisions intérieures des n rangées : une sur deux est décalée (la première ne l'est pas)."""
    return [rangee(pos, f if j % 2 else 0.0, mini) for j in range(n)]


def croise(PU, PV, fu, fv, mini_u, mini_v):
    """Appareillage croisé. Rend (m, t) : m[i][j] abscisse du montant i au rang j ; t[i][j] hauteur de la traverse j dans la travée i
    (bords compris). Au nœud (i, j), si i + j est pair le montant saute et la traverse file ; sinon c'est l'inverse."""
    ni, nj = len(PU) - 1, len(PV) - 1

    def saut(P, i, f, mini):
        if not 0 < i < len(P) - 1:
            return 0.0                      # bord du mur
        p = P[i + 1] - P[i]
        return min(f * p, max(0.0, p - mini))
    m = [[PU[i] + (saut(PU, i, fu, mini_u) if (i + j) // 2 % 2 else 0.0) for j in range(nj)] for i in range(ni + 1)]
    t = [[PV[j] + (saut(PV, j, fv, mini_v) if (i + j + 1) // 2 % 2 else 0.0) for j in range(nj + 1)] for i in range(ni)]
    return m, t


def cellules(PU, PV, fu, fv, mini_u, mini_v):
    """Mailles de la trame : [(i, j, u0, v0, u1, v1)] en fractions, i et j comptés comme les panneaux du mur-rideau (type_de)."""
    ni, nj = len(PU) - 1, len(PV) - 1
    if fu > 0 and fv > 0:
        m, t = croise(PU, PV, fu, fv, mini_u, mini_v)
        return [(i, j, m[i][j], t[i][j], m[i + 1][j], t[i][j + 1]) for i in range(ni) for j in range(nj)]
    out = []
    if fv > 0:
        for i, r in enumerate(rangees(PV, ni, fv, mini_v)):
            l = [PV[0]] + r + [PV[-1]]
            out += [(i, q, PU[i], l[q], PU[i + 1], l[q + 1]) for q in range(len(l) - 1)]
        return out
    for j, r in enumerate(rangees(PU, nj, fu, mini_u)):
        l = [PU[0]] + r + [PU[-1]]
        out += [(q, j, l[q], PV[j], l[q + 1], PV[j + 1]) for q in range(len(l) - 1)]
    return out


def montant_saute(i, j):
    return (i + j) % 2 == 0


# ----------------------------------------------------------------------------
# Alternance
# ----------------------------------------------------------------------------
def suite(texte):
    """« A, A, B » -> [0, 0, 1] ; [0] si rien de lisible."""
    return [LETTRES.index(c) for c in (u"%s" % (texte or u"")).upper() if c in LETTRES] or [0]


def type_de(opt, i, j):
    """0, 1 ou 2 : type (A, B, C) du panneau de la travée i, au rang j."""
    a = opt.get("alternance") or UN_SEUL
    if a == UN_SEUL:
        return 0
    s = suite(opt.get("alternance_suite"))
    return s[(i if a == EN_U else j if a == EN_V else i + j) % len(s)]


def types(opt):
    """Types employés par la suite, dans l'ordre : {0}, {0, 1}…"""
    return set([0]) if not opt.get("alternance") else set(suite(opt.get("alternance_suite")))
