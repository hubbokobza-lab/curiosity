# -*- coding: utf-8 -*-
"""Escalier : mains courantes et garde-corps à barreaux (Python pur, testable sans Rhino).

    mode(v, res, cote)      ce qui est dessiné côté JOUR ou côté MUR : AUCUNE, GC (sur garde-corps) ou MURALE (fixée au mur)
    trace(v, res, cote)     la ligne de la main courante et le pied des barreaux, avec les mesures relues par le contrôle
    volumes(v, res)         volumes à dessiner, au format d'escalier_construction (faces en quadrilatères, ou prismes)
    prises, libre, largeur_mini    le passage compté entre mains courantes
    alertes(v, res), respecte(v, res), a_prevoir(v, res)   pour le contrôle et l'onglet « Règlement »

Tracé, « Tendue » (escalier_ligne) : la ligne la plus calme entre la hauteur minimale et la hauteur maximale au-dessus de chaque nez ;
contre une rampe maçonnée, elle est parallèle à son dessus. « Suit chaque marche » : la ligne passe à la hauteur demandée à l'aplomb de chaque nez, là où le nez la croise en plan. Sur un palier elle est de
niveau. Avant le premier nez et après le dernier, elle continue à l'horizontale de la longueur d'un giron.

Le garde-corps a ses barreaux posés sur les marches, sans lisse basse. Une lisse posée sur les nez laisserait dans l'angle de la
marche un vide où passe une sphère de 11 cm : 12 cm pour une marche de 16,5 x 28 (diamètre du cercle inscrit, h + g - racine(h2 + g2)).

Sources, avec nos mots : arrêtés du 24/12/2015 (art. 6.1 et 12), du 20/04/2017 (art. 7-1), du 08/12/2014 (art. 7), du 26/02/2007
(art. 4) ; règlement ERP, CO 37 et CO 51 ; code du travail, R. 4227-10, R. 4216-6 et R. 4216-7 ; NF P01-012 de novembre 2024, 5.2,
6.1 et 6.2 ; NF DTU 36.3 P3, 6.9 (dégagement au mur, écrit pour les escaliers en bois : pris comme conseil pour les autres).
"""
from __future__ import division, print_function, absolute_import
import math
import escalier_construction as ec
import escalier_ligne as el
import escalier_plan as ep
import escalier_retour as er

AUCUNE, GC, MURALE = "aucune", "garde_corps", "mur"
MODES = [(GC, "Sur garde-corps à barreaux"), (MURALE, "Fixée au mur"), (AUCUNE, "Aucune")]
JOUR, MUR = "jour", "mur"
CLE = {JOUR: "mc_jour", MUR: "mc_mur"}
AUTO, OUI, NON = "auto", "oui", "non"
PROLONGES = [(AUTO, "Selon le règlement"), (OUI, "D'un giron"), (NON, "Sans")]
DEFAUTS = dict(mc_jour=GC, mc_mur=MURALE, h_mc=0.90, d_mc=0.04, deg_mc=0.05, ec_mc=0.90, prolonge=AUTO, vide_gc=0.10)
TRACE = ("mc_jour", "mc_mur", "d_mc", "deg_mc")      # réglages qui changent le passage, donc le tracé proposé dans une trémie

BAS, HAUT = 0.80, 1.00            # hauteur d'une main courante, depuis le nez de marche
PALIER_PLUS = 0.10                # un garde-corps passe de 0,90 m sur les nez à 1,00 m sur le palier (NF P01-012, 5.1.4)
VIDE = 0.11                       # une sphère de 11 cm ne passe pas (6.1, 6.2)
JEU_PIED = 0.05                   # vide horizontal en pied (6.1)
RESERVE = 0.10                    # place comptée pour une main courante exigée mais pas dessinée : plaquette FIB
SAILLIE = 0.10                    # CO 37 ; et arrêté du 24/12/2015, art. 12
BARREAU, POTEAU = 0.014, 0.030    # section carrée
BORD = 0.05                       # axe du garde-corps au bord des marches
PARALLELE = 0.03                  # écart admis au parallèle, le long d'une rampe maçonnée : son développé n'est pas le même
SOUS = 0.05                  # la main courante reste au moins 5 cm sous le dessus de la rampe qui la porte
BOUT = 0.08                       # de niveau 8 cm de plus sur la première et la dernière marche, pour arrondir l'angle
RAIDE = 1.7                       # pente maximale de la main courante au collet
CHAPERON = 0.03                   # débord du chaperon d'une rampe maçonnée (escalier_construction.rampe)
SAILLIES = "règlement ERP, CO 37"
DTU = "NF DTU 36.3 P3, 6.9 (escaliers en bois)"
VIDES = "NF P01-012 de novembre 2024, 6.1 et 6.2"
EPS = 1e-9
ACCES = {"individuel": ep.LOGEMENT, "collectif": ep.COMMUNES, "collectif_existant": ep.COMMUNES, "erp": ep.ERP_ACCES, "erp_existant": ep.ERP_EXISTANT}
# largeur demandée entre mains courantes (l'art. 12 et le code du travail mesurent autrement : voir libre)
ENTRE = {"collectif": 1.00, "collectif_existant": 0.80, "erp": 1.20, "erp_existant": 1.00}


def regl(v, nom):
    x = v.get(nom)
    return DEFAUTS[nom] if x is None else x


def fut_fin(res):
    f = (res or {}).get("fut")
    return bool(f) and 2 * f[2] <= 0.40 + ep.TOL


# -- Ce qui est dessiné, et la place prise -------------------------------------------------------------
def _massif(v, cote):
    """(rampe, limon) maçonnés de ce côté : leur épaisseur, ou 0."""
    if v.get("forme") == ep.PERRON or v.get("structure") == ec.LIMONS:
        return 0.0, 0.0
    ou = (ec.JOUR, ec.DEUX) if cote == JOUR else (ec.DEUX,)
    return (v.get("ep_rampe", 0.15) if v.get("rampe") in ou else 0.0, v.get("l_limon", 0.12) if v.get("limon") in ou else 0.0)


def mode(v, res, cote):
    """Ce qui est vraiment dessiné. Un réglage absent (escalier d'avant) vaut « aucune »."""
    m = v.get(CLE[cote]) or AUCUNE
    if m == AUCUNE or v.get("forme") == ep.PERRON or (res or {}).get("perron"):
        return AUCUNE
    if cote == JOUR and (res or {}).get("fut"):                      # autour d'un noyau plein, rien à garder ni place pour la main
        return AUCUNE
    if _massif(v, cote)[0]:                                          # la rampe maçonnée fait garde-corps : la main courante s'y fixe
        return MURALE
    if cote == JOUR and res and res.get("noyau") and (v.get("mur_jour") or res.get("type_tremie") == "demi_fut"):
        return MURALE                                                # mur d'échiffre autour du jour
    return m


def _axe(v, res, cote):
    """(distance de l'axe de la main courante au bord des marches, distance au même bord du mur qui la porte)."""
    m, r = mode(v, res, cote), regl(v, "d_mc") / 2.0
    rampe, limon = _massif(v, cote)
    if m == MURALE:
        if rampe:
            return rampe + CHAPERON + regl(v, "deg_mc") + r, rampe
        jeu = v.get("jeu", 0.0) if cote == MUR and v.get("forme") == ep.TREMIE else 0.0
        return max(r, regl(v, "deg_mc") + r - jeu), -jeu
    if v.get("structure") == ec.LIMONS:
        return max(v.get("ep_limon", 0.05) / 2.0, r), 0.0
    return (limon / 2.0 if limon else BORD), 0.0


def axe_rampe(v, res, cote):
    """Distance au bord du jour de la ligne où l'on mesure une rampe maçonnée : l'axe de sa main courante, sinon sa face."""
    return _axe(v, res, cote)[0] if mode(v, res, cote) == MURALE else v.get("ep_rampe", 0.15)


def prise(v, res, cote):
    """Largeur prise sur le passage de ce côté, main courante comprise."""
    x = max(_massif(v, cote))
    if mode(v, res, cote) != AUCUNE:
        x = max(x, _axe(v, res, cote)[0] + regl(v, "d_mc") / 2.0)
    return x


def exigees(v, res):
    """Côtés où le règlement choisi demande une main courante. En logement, une seule entre deux murs, d'un côté ou de l'autre."""
    k, W = v.get("reglement", "libre"), (res or v)["largeur"]
    if not ep.regle(k) or (res or {}).get("perron"):
        return []
    if k == "individuel":
        return [] if mode(v, res, JOUR) != AUCUNE or max(_massif(v, JOUR)) else [MUR]
    if fut_fin(res):
        return [MUR]
    if k == "travail":
        return [JOUR, MUR] if W - ec.emprise(v) >= 1.40 - ep.TOL else [MUR]
    if k == "erp_existant" and W - _pris(v, res, JOUR) - _pris(v, res, MUR) < ENTRE[k] - ep.TOL and mode(v, res, JOUR) == AUCUNE:
        return [MUR]                                                 # la seconde ferait passer sous 1 m : une seule, au mur
    return [JOUR, MUR]


def _pris(v, res, cote):
    return prise(v, res, cote) if mode(v, res, cote) != AUCUNE else max(_massif(v, cote)) + RESERVE


def libre(v, res):
    """Passage : entre mains courantes (une main courante exigée et pas dessinée compte 10 cm). Logement : entre murs, sauf main
    courante de plus de 10 cm (art. 12). Travail, sans règlement : entre murs, ou entre ce qui est maçonné."""
    k, W = v.get("reglement", "libre"), res["largeur"]
    if k in ENTRE:
        E = exigees(v, res)
        return W - sum(_pris(v, res, c) if c in E else prise(v, res, c) for c in (JOUR, MUR))
    W -= ec.emprise(v)
    if k == "individuel":
        W -= _depasse(v, res)
    return W


def _depasse(v, res):
    """Logement, art. 12 : une main courante qui dépasse de plus de 10 cm se déduit du passage, en entier."""
    return sum(x for x in [prise(v, res, c) - max(_massif(v, c)) for c in (JOUR, MUR)] if x > SAILLIE + ep.TOL)


def libre_net(v, res):
    """Passage entre tout ce qui dépasse des murs."""
    return res["largeur"] - prise(v, res, JOUR) - prise(v, res, MUR)


def exige(v, res):
    """Passage que libre() doit atteindre, ou None sans règlement."""
    k = v.get("reglement", "libre")
    r = ep.regle(k)
    return ENTRE.get(k, r["lmin"]) if r else None


def pour_unites(v, res):
    """Largeur qui compte pour les unités de passage : en ERP une saillie de 10 cm au plus est admise ; au travail, aucune."""
    W, k = res["largeur"], v.get("reglement")
    for c in (JOUR, MUR):
        m, x = max(_massif(v, c)), prise(v, res, c)
        W -= x if k == "travail" or x - m > SAILLIE + ep.TOL else m
    return W


def largeur_mini(v, noyau=False):
    """Largeur entre murs à donner à l'escalier avant de le tracer : jamais moins que la plaquette, qui compte 10 cm par main courante."""
    k = v.get("reglement", "libre")
    r, x = ep.regle(k), ec.emprise(v)
    if not r:
        return None
    w = (r["l_fut"] if noyau and r.get("l_fut") else r["lmin"]) + x
    if k == "individuel":
        w += _depasse(v, {"fut": (0, 0, 0.2)} if noyau else {})
    if k in ENTRE:
        res = {"fut": (0, 0, 0.2)} if noyau else {}
        w = max(w, ENTRE[k] + (0.0 if noyau else _pris(v, res, JOUR)) + _pris(v, res, MUR))
    return w


def largeur_proposee(v):
    """Largeur qu'on propose en choisissant un usage. Au travail, elle garde deux unités de passage entre les mains courantes : la
    règle ne l'exige pas pour l'escalier, mais une saillie n'y est pas admise dans la largeur réglementaire (R. 4216-7)."""
    w = largeur_mini(v)
    if v.get("reglement") == "travail":
        w = max(w, 1.40 + prise(v, None, JOUR) + prise(v, None, MUR))
    return w


def proposer(v):
    """Mains courantes que demande l'usage choisi. Seul change ce qui manque, ou ce que l'usage d'avant avait proposé."""
    k = v.get("reglement", "libre")
    veut = MURALE if k in ENTRE or k == "travail" else AUCUNE
    if v.get("mc_mur", AUCUNE) == AUCUNE and veut == MURALE:
        v["mc_mur"], v["_propose_mc_mur"] = MURALE, 1
    elif veut == AUCUNE and v.get("_propose_mc_mur", 1) and v.get("mc_mur") == MURALE and v.get("mc_jour", AUCUNE) != AUCUNE:
        v["mc_mur"], v["_propose_mc_mur"] = AUCUNE, 1
    if v.get("mc_jour", AUCUNE) == AUCUNE and k in ENTRE:
        v["mc_jour"] = GC
    if "h_mc" in v and ep.regle(k):
        v["h_mc"] = min(HAUT, max(ep.H_GARDE_CORPS if v.get("mc_jour") == GC or v.get("mc_mur") == GC else BAS, v["h_mc"]))
        if v.get("prolonge") == NON:
            v["prolonge"] = AUTO


# -- Le tracé ------------------------------------------------------------------------------------------
def _decale(P, e, sens):
    """Ligne brisée P décalée de e vers les marches (sens : 1 quand elles sont à droite, -1 à gauche). Angles en onglet ; un
    retour sur soi-même (demi-tour sans jour) passe par deux points."""
    out, D = [], [ec._vers(a, b) for a, b in zip(P, P[1:])]
    n = [(d[1] * sens, -d[0] * sens) for d in D]
    for i, p in enumerate(P):
        a, b = max(i - 1, 0), min(i, len(D) - 1)
        c = n[a][0] * n[b][0] + n[a][1] * n[b][1]
        if c < -0.5:
            out += [ec._plus(ec._plus(p, n[a], e), D[a], e), ec._plus(ec._plus(p, n[b], e), D[b], -e)]
        else:
            out.append((p[0] + (n[a][0] + n[b][0]) * e / (1 + c), p[1] + (n[a][1] + n[b][1]) * e / (1 + c)))
    return out


def _croise(q, vers, P, S, mini):
    """Abscisse, sur P, du premier point rencontré en allant de q vers « vers », sans revenir avant mini ; ou None."""
    d, mieux = (vers[0] - q[0], vers[1] - q[1]), None
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        e = (b[0] - a[0], b[1] - a[1])
        D = d[0] * e[1] - d[1] * e[0]
        if abs(D) < 1e-12:
            continue
        w = (a[0] - q[0], a[1] - q[1])
        t, k = (w[0] * e[1] - w[1] * e[0]) / D, (w[0] * d[1] - w[1] * d[0]) / D
        s = S[i] + min(1.0, max(0.0, k)) * (S[i + 1] - S[i])
        if t > -EPS and -1e-6 <= k <= 1 + 1e-6 and s > mini - 1e-6 and (mieux is None or t < mieux[0]):
            mieux = (t, s)
    return mieux[1] if mieux else None


def prolonge(v, m):
    """Vrai si la main courante dépasse d'un giron en bas et en haut."""
    x, k = regl(v, "prolonge"), v.get("reglement", "libre")
    return x == OUI or (x == AUTO and (k in ENTRE or (k == "individuel" and m == MURALE)))


def _contour(v, res, c):
    """(tracé en droites et en arcs que suit la main courante du côté jour, ligne de la rampe qui la porte ou None), ou (None, None)."""
    rampe, limon = _massif(v, JOUR)
    if not ec.tourne(res, v) or rampe and v.get("chaperon", ec.RAMPANT) == ec.REDANS:
        return None, None
    if rampe:
        R, B = ec.ligne_rampe(res, v, c)
        return (B.tours[c], R) if c in B.tours else (None, None)
    K = er.Contour(er.cotes(res["marches"], c), 1 if c == "gauche" else -1, limon or 0.15, v.get("structure") == ec.LIMONS,
                   er.DEMI / 2.0 if limon else 1.5 * _axe(v, res, JOUR)[0])
    return (K, None) if K.tours else (None, None)


class Suivie(object):
    """La main courante portée par une rampe qui tourne : la même ligne, d plus bas, à la même distance partout. De niveau avant le premier nez
    et après le dernier. A : [(abscisse de la main courante, abscisse sur la ligne de la rampe)]."""

    def __init__(self, R, d, A, X):
        self.R, self.d, self.A = R, d, A
        self.a, self.b, self.fin = X[0], X[-1], A[-1][0]
        self.ra, self.rb = min(BOUT, self.a / 2.0), min(BOUT, (self.fin - self.b) / 2.0)
        self.pa, self.pb = max(0.0, R.pente(self._vers(self.a))), max(0.0, R.pente(self._vers(self.b)))
        self.p, self.depasse, self.secours = [0.0] + R.p + [0.0], R.depasse, R.secours
        self.sommets = [(self._de(s), z - d, x) for s, z, x in R.sommets]

    def _vers(self, s, i=0, j=1):
        for x, y in zip(self.A, self.A[1:]):
            if s <= y[i]:
                break
        return x[j] + (y[j] - x[j]) * (s - x[i]) / ((y[i] - x[i]) or 1.0)

    def _de(self, s):
        return self._vers(s, 1, 0)

    def z(self, s):
        f = lambda x: self.R.z(self._vers(x)) - self.d
        if s < self.a:                                               # les angles des deux bouts, arrondis hors des marches
            x = min(self.a - s, 2 * self.ra)
            return f(self.a) - (self.pa * (x - x * x / (4.0 * self.ra)) if self.ra else 0.0)
        if s > self.b:
            x = min(s - self.b, 2 * self.rb)
            return f(self.b) + (self.pb * (x - x * x / (4.0 * self.rb)) if self.rb else 0.0)
        return f(s)

    def points(self):
        out = [0.0, self.fin] + [self._de(s) for s in self.R.points()]
        for a, b in ((self.a - 2 * self.ra, self.a), (self.b, self.b + 2 * self.rb)):
            out = [x for x in out if not a < x < b] + [a + (b - a) * i / 8.0 for i in range(9)]
        return sorted(x for x in out if 0.0 <= x <= self.fin)


def _niveau(res, k):
    """Hauteurs montées au nez k ; le bout d'un palier d'arrivée au niveau de l'étage n'en monte pas une de plus."""
    return min(k + 1, len(res["marches"])) if res.get("palier_arrivee") else k + 1


def trace(v, res, cote):
    """None si rien n'est dessiné, sinon : mode, ligne [(x, y, z)] de l'axe, nez [(s, z du nez, palier)], P et S (plan et abscisses),
    bouts (longueur ajoutée), pieds [(point, sens, z du pied, z du haut, demi-côté)], vide entre barreaux, trop [m au-dessus de h_mc]."""
    m = mode(v, res, cote)
    if m == AUCUNE:
        return None
    jour = ec.cote_jour(res, v)
    c = jour if cote == JOUR else ec.autre(jour)
    M, h, g, H = res["marches"], res["h"], res["giron"], regl(v, "h_mc")
    e, mur = _axe(v, res, cote)
    P = []
    for mc in M:
        for p in mc[c]:
            if not P or ep._dist(P[-1], p) > 1e-4:
                P.append(p)
    if len(P) < 2:                       # ce côté n'est qu'un point (le pivot d'un tournant sans volée) : rien à y accrocher
        return None
    sens = 1 if c == "gauche" else -1
    bout = g + 0.02 if prolonge(v, m) else 0.04                      # 2 cm de plus : un nez en biais mange le bord de la première marche
    u, w = ec._vers(P[0], P[1]), ec._vers(P[-2], P[-1])
    Q = [ec._plus(P[0], u, -bout)] + P + [ec._plus(P[-1], w, bout)]
    L = _decale(Q, e, sens)
    # un côté courbe décalé vers son centre peut se replier : les points qui reculent sont ôtés
    K, R = _contour(v, res, c) if cote == JOUR else (None, None)
    if K:
        A = K.polyligne(e, bout, bout)
        L = [p for p, _s in A]
    P2 = [L[0]]
    for a, b, q in zip(Q, Q[1:], L[1:] if len(L) == len(Q) and not K else []):
        d = ec._vers(a, b)
        if (q[0] - P2[-1][0]) * d[0] + (q[1] - P2[-1][1]) * d[1] > 1e-4:
            P2.append(q)
    if len(L) == len(Q) and not K:
        L = P2
    S = ep._cumul(L)
    # abscisse de chaque nez
    X, i = [], (0, 1) if c == "gauche" else (1, 0)
    lignes = [(mc["av_g"], mc["av_d"]) for mc in M] + [(M[-1]["ar_g"], M[-1]["ar_d"])]
    for k, q in enumerate(lignes):
        s = _croise(q[i[0]], q[i[1]], L, S, X[-1] if X else 0.0)
        X.append(s if s is not None else X[-1] if X else bout)
    X = [min(max(s, 0.0), S[-1]) for s in X]
    plus = PALIER_PLUS if m == GC else 0.0
    pente = h / g
    # hauteurs : à H de chaque nez ; palier de niveau
    Z = [[_niveau(res, k) * h + H] for k in range(len(X))]
    milieu = {}
    for k, mc in enumerate(M):
        if mc["type"] != "palier":
            continue
        s0, s1, z = X[k], X[k + 1], (k + 1) * h + H
        fin = k == len(M) - 1                                       # palier d'arrivée : la suite est de niveau, une hauteur plus haut
        a, b = s0 + plus / pente, s1 - (h - plus) / pente
        if fin and res.get("palier_arrivee"):                       # il est au niveau de l'étage : rien ne monte au bout
            milieu[k], Z[k + 1] = [(min(a, s1), z + plus)], [z + plus]
            continue
        if a < b - 0.02:
            milieu[k] = [(a, z + plus), (b, z + plus)] if plus else [(b, z)]
        elif not fin or b > s0:
            Z[k][0] = max(z, z + h - pente * (s1 - s0))             # palier sans longueur : la main courante coupe au plus court
    for k in range(len(X) - 2, -1, -1):                             # collet étroit : la montée s'étale au lieu de sauter
        if k not in milieu:
            Z[k][0] = max(Z[k][0], Z[k + 1][0] - RAIDE * (X[k + 1] - X[k]))
    ruban, tour = None, None
    if K:                                                            # le retournement : à plat, en hélice, ou autour d'un noyau
        A = [(a, s) for a, (_p, s) in zip(S, A)]
        if R and R.forme != er.NOYAU:
            ruban, tour = Suivie(R, max(ec.sous_rampe(v), SOUS), A, X[:-1] if M[-1]["type"] == "palier" and len(X) > 1 else X), R.forme
        else:
            de = lambda s: next((a[0] + (b[0] - a[0]) * (s - a[1]) / (b[1] - a[1]) for a, b in zip(A, A[1:]) if s <= b[1]), S[-1])
            arcs = [(de(a), de(b)) for a, b in (K.arcs(t, e) for t in K.tours)]
            ks = er.paliers_tournants(M, X, arcs)
            ruban, tour = _tendue(v, res, c, m, X, S[-1], g, h, H, ks, K if R else None, arcs)
    elif ec.tendue(v):
        ruban = _tendue(v, res, c, m, X, S[-1], g, h, H)[0]
    pts = [(0.0, Z[0][0])]
    for k, s in enumerate(X):
        pts.append((s, Z[k][0]))
        pts += milieu.get(k, [])
    pts.append((S[-1], Z[-1][0]))
    prof = []
    for s, z in pts:
        if prof and s < prof[-1][0] + 1e-6:
            prof[-1] = (prof[-1][0], max(z, prof[-1][1]))
        else:
            prof.append((s, z))

    def zmc(s):
        for (a, za), (b, zb) in zip(prof, prof[1:]):
            if s <= b + 1e-12:
                return za + (zb - za) * max(0.0, s - a) / (b - a)
        return prof[-1][1]
    if ruban:                                                        # les angles du plan d'abord, puis ce qu'il faut de points aux raccords
        zmc = ruban.z
        vifs = [s for s, _z, x in ruban.sommets if x < 0.005]
        prof = [(s, zmc(s)) for s in ruban.points() if s in vifs or min(abs(s - x) for x in S) > 0.012]
    en = lambda s: ep.point_a(L, S, s)[0]
    ligne = []
    haut = vifs if ruban else [x[0] for x in prof]                                      # un angle du plan tout contre un nez s'efface devant lui
    for s in sorted(set([x[0] for x in prof] + [s for s in S if min(abs(s - x) for x in haut) > 0.008])):
        p = en(s)
        q = (p[0], p[1], zmc(s))
        if ligne and math.sqrt(sum((x - y) ** 2 for x, y in zip(ligne[-1], q))) < 0.002 and s < S[-1] - EPS:
            continue
        ligne.append(q)
    nez = [(s, _niveau(res, k) * h, k < len(M) and M[k]["type"] == "palier") for k, s in enumerate(X)]
    T = dict(mode=m, cote=cote, c=c, ligne=ligne, P=L, S=S, nez=nez, bout=min(X[0], S[-1] - X[-1]), z=zmc, axe=e, mur=mur, sens=sens,
             trop=[zmc(s) - z - H for s, z, pal in nez if not pal], palier=[zmc((X[k] + X[k + 1]) / 2.0) - (k + 1) * h for k in milieu])
    T["fourchette"] = (min(zmc(s) - z for s, z, _p in nez), max(zmc(s) - z for s, z, _p in nez))
    T["depasse"], T["retour"] = None, tour
    if ruban:
        T["ruban"], T["trop"], T["depasse"] = ruban, [ruban.depasse[0]] if ruban.depasse else [0.0], ruban.depasse
        T["palier"] = [zmc((X[k] + X[k + 1]) / 2.0) - (k + 1) * h for k in range(len(M)) if M[k]["type"] == "palier" and X[k + 1] - X[k] > 0.3]
    if m == GC:
        _barreaux(v, res, T, en)
    return T


def _bornes(m, H):
    """(bas, haut, minimum sur palier) admis au-dessus d'un nez. Un garde-corps ne descend pas sous la hauteur demandée (90 cm) ni, sur un
    palier, sous 1 m ; une main courante au mur va de 80 cm à 1 m, la hauteur demandée est celle qu'elle préfère."""
    if m == GC:
        return H, max(HAUT, H), ec.sur_palier(H)
    return min(BAS, H), max(HAUT, H), min(BAS, H)


def _tendue(v, res, c, m, X, fin, g, h, H, ks=(), noyau=None, arcs=()):
    """(ligne tendue de la main courante, de niveau avant le premier nez et après le dernier ; forme de son retournement).
    ks : paliers où elle tourne ; noyau : tracé de la rampe dont elle contourne le noyau."""
    M = res["marches"]
    nez = [(s, (k + 1) * h, k < len(M) and M[k]["type"] == "palier") for k, s in enumerate(X)]
    bas, haut, palier = _bornes(m, H)
    if len(X) > 1 and M[-1]["type"] == "palier":                     # palier d'arrivée : de niveau, la hauteur suivante est au-delà
        nez.pop()
    long = [k for k in range(len(nez) - 1) if nez[k][2] and nez[k + 1][0] - nez[k][0] > 0.02]
    cible, impose = max(H, palier) if m == GC and long else H, None
    cote = JOUR if c == ec.cote_jour(res, v) else MUR
    if _massif(v, cote)[0] and v.get("chaperon", ec.RAMPANT) != ec.REDANS:
        R, B = ec.ligne_rampe(res, v, c)
        d = ec.sous_rampe(v)
        impose = lambda e: lambda u: (R.z(B.s(c, u)) - d, e, min(e, d - SOUS))
        if noyau:                                                    # elle tourne autour du noyau : libre entre les deux rampes
            impose = lambda e: lambda u: None if [1 for a, b in noyau.bouts if a < u < b] else (R.au(u) - d, e, min(e, d - SOUS))
    plats = [(0.0, X[0]), (nez[-1][0], fin)]
    raide = max([h / max(0.02, nez[i + 1][0] - nez[i][0]) for i in (0, len(nez) - 2)] or [0.0]) if len(nez) > 1 else 0.0
    bout = min(BOUT, 0.05 / max(raide, 0.1))                         # au collet, 8 cm de niveau feraient monter la main courante au-dessus de la rampe
    faire = lambda f, niveau=(), helice=(): el.tendre(el.couloir(nez, fin, g, h, bas, haut, palier, cible, plats, f, 0.0 if m == GC else bout, niveau, helice))
    ks = [k for k in ks if k < len(nez) - 1]
    if ks and not noyau:
        return er.choisir(lambda niveau, helice: faire(None, niveau, helice), ks, v.get("retour"), er.arcs_de(ks, X, arcs))
    if noyau:
        vrai, faire = faire, lambda f: vrai(f, (), ks)
    forme = er.NOYAU if noyau else er.HELICE if arcs else None
    L = faire(impose(HAUT - BAS) if impose else None)                # la même hauteur visée, seulement tenue sous le dessus de la rampe
    for e in ((PARALLELE, 2 * PARALLELE) if impose else ()):         # le parallèle le plus serré qui ne coûte pas plus d'un angle
        K = faire(impose(e))
        if not K.secours and len(K.sommets) <= len(L.sommets) + 1 and not K.depasse:
            return K, forme
    return L, forme


def _barreaux(v, res, T, en):
    """Pieds des barreaux : le même nombre sur les marches de même longueur, chacun posé sur sa marche (ou sur le limon)."""
    h, X, S = res["h"], [x[0] for x in T["nez"]], T["S"]
    cible = max(0.03, regl(v, "vide_gc")) + BARREAU
    limon = v.get("structure") == ec.LIMONS or _massif(v, T["cote"])[1] > 0
    bornes = [(0.0, X[0], 0.0, "sol")] + [(X[k], X[k + 1], (k + 1) * h, mc["type"]) for k, mc in enumerate(res["marches"])] + \
             [(X[-1], S[-1], _niveau(res, len(X) - 1) * h, "sol")]
    pieds, der = [], len(bornes) - 1
    for j, (a, b, z, typ) in enumerate(bornes):
        l = b - a
        if l < BARREAU + 0.004:
            continue
        if typ == "sol":                                             # le poteau du bout est sous la fin de la main courante
            p = min(POTEAU, l / 2.0)
            n = max(1, int(math.ceil((l - p) / cible + 0.5 - 1e-6)))
            q = [p + (l - p) * i / (n - 0.5) for i in range(n)]
            places = [(a + x, i == 0) for i, x in enumerate(q)] if j == 0 else [(b - x, i == 0) for i, x in enumerate(q)][::-1]
        else:
            n = int(math.ceil(l / cible - 1e-6))
            places = [(a + l * (i + 0.5) / n, (typ == "palier" and i in (0, n - 1)) or (j == 1 and i == 0) or (j == der - 1 and i == n - 1))
                      for i in range(n)]
        for s, gros in places:
            zp = z
            if limon and typ != "sol":                               # le barreau descend dans le limon, 2 cm sous son dessus
                zp = (z + (h * (s - a) / l if typ != "palier" else 0.0)) + v.get("d_limon", 0.05) - 0.02
            pieds.append((s, zp, POTEAU / 2.0 if gros else BARREAU / 2.0))
    T["pieds"] = []
    P, Sc = T["P"], S
    for s, zp, d in pieds:
        q, i = ep.point_a(P, Sc, s)
        T["pieds"].append((q, ec._vers(P[i], P[i + 1]), zp, T["z"](s), d, s))
    T["vide"] = max([b[5] - a[5] - a[4] - b[4] for a, b in zip(T["pieds"], T["pieds"][1:])] or [0.0])


# -- Volumes -------------------------------------------------------------------------------------------
_K = 4.0 / 3.0 * (math.sqrt(2.0) - 1.0)
_ARC = [(1.0, 0.0), (1.0, _K), (_K, 1.0)]
_CERCLE = [(x * c - y * s, x * s + y * c) for c, s in ((1, 0), (0, 1), (-1, 0), (0, -1)) for x, y in _ARC]   # 4 arcs cubiques


def _dir(a, b):
    d = [y - x for x, y in zip(a, b)]
    l = math.sqrt(sum(x * x for x in d)) or 1.0
    return [x / l for x in d]


def _ps(a, b):
    return sum(x * y for x, y in zip(a, b))


def tube(L, r, role):
    """Tube rond le long de la ligne L [(x, y, z)], coudes à l'onglet : quatre faces à quatre côtés par tronçon, une à chaque bout."""
    D = [_dir(a, b) for a, b in zip(L, L[1:])]
    d = D[0]
    u = _dir((0, 0, 0), (-d[1], d[0], 0.0)) if abs(d[2]) < 0.99 else [1.0, 0.0, 0.0]
    w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    R = [[tuple(p + r * (x * a + y * b) for p, a, b in zip(L[0], u, w)) for x, y in _CERCLE]]
    for i, p in enumerate(L[1:], 1):
        a = D[i - 1]
        n = [x + y for x, y in zip(a, D[i])] if i < len(D) else a     # plan de l'onglet
        k = _ps(a, n)
        R.append([tuple(x + y * _ps([s - t for s, t in zip(p, q)], n) / k for x, y in zip(q, a)) for q in R[-1]])
    F = []
    for A, B in zip(R, R[1:]):
        for i in range(0, 12, 3):
            J = [(i + j) % 12 for j in range(4)]
            F.append(([[B[j] for j in J], [A[j] for j in J]], 1, 3))
    for A, dehors in ((R[0], False), (R[-1], True)):
        q = lambda i: A[i % 12]
        G = [[None] * 4 for _i in range(4)]
        for j in range(4):
            G[0][j], G[j][3], G[3][3 - j], G[3 - j][0] = q(j), q(3 + j), q(6 + j), q(9 + j)
        for i in (1, 2):
            for j in (1, 2):
                x, y = i / 3.0, j / 3.0
                G[i][j] = tuple((1 - x) * G[0][j][t] + x * G[3][j][t] + (1 - y) * G[i][0][t] + y * G[i][3][t]
                                - (1 - x) * (1 - y) * G[0][0][t] - (1 - x) * y * G[0][3][t] - x * (1 - y) * G[3][0][t] - x * y * G[3][3][t] for t in (0, 1, 2))
        F.append((G[::-1] if dehors else G, 3, 3))
    return {"role": role, "faces": F}


def _carre(p, d, a, b):
    """Rectangle centré en p : demi-côté a le long de d, b en travers."""
    n = (-d[1], d[0])
    return [ec._plus(ec._plus(p, d, x * a), n, y * b) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def supports(v, T):
    """Abscisses des écuyers : à 15 cm des bouts de la volée, puis à l'entraxe demandé au plus."""
    a, b = T["nez"][0][0], T["nez"][-1][0]
    a, b = (a + 0.15, b - 0.15) if b - a > 0.40 else ((a + b) / 2.0,) * 2
    n = max(1, int(math.ceil((b - a) / max(0.20, regl(v, "ec_mc")) - 1e-6)))
    out = [a + (b - a) * i / n for i in range(n + 1)] if b > a else [a]
    for s0, s1 in ((0.0, T["nez"][0][0]), (T["nez"][-1][0], T["S"][-1])):       # la partie qui dépasse a le sien
        if s1 - s0 > 0.15:
            out.append(s0 + 0.10 if s0 == 0.0 else s1 - 0.10)
    return sorted(out)


def _ecuyer(T, s, r):
    """Platine au mur, bras horizontal sous la main courante, tige : la main passe sans lâcher."""
    p, i = ep.point_a(T["P"], T["S"], s)
    d = ec._vers(T["P"][i], T["P"][i + 1])
    n = (-d[1] * T["sens"], d[0] * T["sens"])                        # vers le mur
    l, z, e = T["axe"] - T["mur"], T["z"](s), 0.006
    zb = z - r - 0.05
    q = ec._plus(p, n, l)
    return [{"role": "main", "prisme": _carre(ec._plus(q, n, -0.003), d, 0.025, 0.003), "z0": zb - 0.025, "z1": zb + 0.025},
            {"role": "main", "prisme": _carre(ec._plus(p, n, (l - 0.004 - e) / 2.0), d, e, (l - 0.004 + e) / 2.0), "z0": zb - e, "z1": zb + e},
            {"role": "main", "prisme": _carre(p, d, e, e), "z0": zb, "z1": z}]


def volumes(v, res):
    out, r = [], regl(v, "d_mc") / 2.0
    for cote in (JOUR, MUR):
        T = trace(v, res, cote)
        if not T:
            continue
        L = list(T["ligne"])
        if T["mode"] == MURALE and prolonge(v, MURALE):              # retour au mur : rien n'accroche une manche ni un sac
            for bout in (0, -1):
                a, b = (L[1], L[0]) if bout == 0 else (L[-2], L[-1])
                d = ec._vers(a, b)
                s = T["sens"] * (-1 if bout == 0 else 1)
                q = ec._plus(b, (-d[1] * s, d[0] * s), T["axe"] - T["mur"])
                L.insert(0 if bout == 0 else len(L), (q[0], q[1], b[2]))
        out.append(tube(L, r, "main"))
        if T["mode"] == GC:
            out += [{"role": "main", "prisme": _carre(p, d, c, c), "z0": z0, "z1": z1} for p, d, z0, z1, c, _s in T["pieds"]]
        else:
            for s in supports(v, T):
                out += _ecuyer(T, s, r)
    return out


# -- Contrôle ------------------------------------------------------------------------------------------
_NOM = {JOUR: "côté jour", MUR: "côté mur"}


def _traces(v, res):
    return [T for T in (trace(v, res, c) for c in (JOUR, MUR)) if T]


def alertes(v, res):
    """Écarts des mains courantes et du garde-corps, au format d'escalier_plan.alertes."""
    k, out, L = v.get("reglement", "libre"), [], _traces(v, res)
    r, src = ep.regle(k), ACCES.get(k)

    def dire(cle, nature, source, mesure, limite, texte):
        out.append({"nature": nature, "regle": cle, "mesure": mesure, "limite": limite, "texte": texte, "source": source})
    H, d, deg = regl(v, "h_mc"), regl(v, "d_mc"), regl(v, "deg_mc")
    gc = [T for T in L if T["mode"] == GC]
    if L and src and not BAS - ep.TOL <= H <= HAUT + ep.TOL:
        dire("main courante", ep.TEXTE, src, H, BAS if H < BAS else HAUT, "main courante à %s des nez de marche, entre 80 cm et 1 m" % ep._cm(H))
    if gc and H < ep.H_GARDE_CORPS - ep.TOL:
        dire("garde-corps barreaux", ep.METIER if r else ep.CONSEIL, ep.GARDE_CORPS, H, ep.H_GARDE_CORPS,
             "garde-corps trop bas : %s au-dessus des nez de marche, 90 cm au moins" % ep._cm(H))
    for cote in (JOUR, MUR):
        R = _rampe_tendue(v, res, cote)
        if R and R.depasse:
            dire("rampe au tournant", ep.CONSEIL, ep.ART, max(R.hauteurs), v.get("h_rampe", 0.9) + HAUT - BAS,
                 "%s, à la marche %d, les marches sont trop serrées pour une ligne calme : la rampe y monte %s au-dessus de sa fourchette"
                 % (_NOM[cote], R.depasse[1] + 1, ep._cm(R.depasse[0])))
    if gc and max(T["vide"] for T in gc) >= VIDE - 1e-4:
        x = max(T["vide"] for T in gc)
        dire("vide", ep.METIER if r else ep.CONSEIL, VIDES, x, VIDE, "vide de %s entre barreaux, moins de 11 cm" % ep._cm(x))
    if v.get("forme") == ep.TREMIE and v.get("jeu", 0.0) > JEU_PIED + ep.TOL:
        dire("jeu", ep.METIER if r else ep.CONSEIL, VIDES, v["jeu"], JEU_PIED, "vide de %s entre les marches et le mur, 5 cm au plus" % ep._cm(v["jeu"]))
    x = max([0.0] + [t for T in L for t in T["trop"]])
    serre = [T for T in L if T["depasse"]]
    if serre and src and H <= HAUT:
        T = max(serre, key=lambda T: T["depasse"][0])
        dire("main au tournant", ep.CONSEIL, src, HAUT + T["depasse"][0], HAUT, "%s, aucune ligne nette ne tient sous 1 m : à la marche %d, la main courante "
             "monte %s plus haut" % (_NOM[T["cote"]], T["depasse"][1] + 1, ep._cm(T["depasse"][0])))
    elif L and src and H <= HAUT and H + x > HAUT + 0.005:
        dire("main au tournant", ep.CONSEIL, src, H + x, HAUT, "au collet, la main courante monte à %s d'un nez : les marches y sont trop serrées "
             "pour la tenir à 1 m" % ep._cm(H + x))
    if src and regl(v, "prolonge") == NON and [T for T in L if k in ENTRE or T["mode"] == MURALE]:
        dire("prolongement", ep.TEXTE, src, 0.0, res["giron"], "main courante à prolonger d'un giron au-delà de la première et de la dernière marche")
    if [T for T in L if T["mode"] == MURALE]:
        mini = 0.03 if k in ("individuel", "libre") else 0.05
        if deg < mini - ep.TOL:
            dire("dégagement", ep.CONSEIL, DTU, deg, mini, "main courante à %s du mur : %s au moins pour y passer la main" % (ep._cm(deg), ep._cm(mini)))
    if L and not 0.03 - ep.TOL <= d <= 0.05 + ep.TOL:
        dire("section", ep.CONSEIL, ep.ART, d, 0.03 if d < 0.03 else 0.05, "main courante de %s : 3 à 5 cm tiennent bien en main" % ep._cm(d))
    if k == "travail" and res["largeur"] - ec.emprise(v) >= 1.40 - ep.TOL > pour_unites(v, res):
        dire("saillie", ep.CONSEIL, "code du travail, R. 4216-7 (projets déposés avant 2027)", pour_unites(v, res), 1.40,
             "%s libres entre mains courantes : pour compter deux unités de passage sans saillie, élargir à %s"
             % (ep._cm(pour_unites(v, res)), ep._cm(1.40 + res["largeur"] - pour_unites(v, res))))
    if k in ("erp", "erp_existant"):
        for T in L:
            x = prise(v, res, T["cote"]) - max(_massif(v, T["cote"]))
            if x > SAILLIE + ep.TOL:
                dire("saillie", ep.CONSEIL, SAILLIES, x, SAILLIE, "main courante en saillie de %s : au-delà de 10 cm, elle se déduit des unités de passage" % ep._cm(x))
                break
    dehors = _dehors(v, res, L)
    if dehors:
        dire("prolongement hors cage", ep.CONSEIL, src or ep.ART, dehors[1], 0.0,
             "la main courante prolongée sort de la cage de %s %s : il faut une baie à cet endroit, sinon la retourner sur le mur" % (ep._cm(dehors[1]), dehors[0]))
    return out


def _cote_c(v, res, cote):
    jour = ec.cote_jour(res, v)
    return jour if cote == JOUR else ec.autre(jour)


def _rampe_tendue(v, res, cote):
    """Ligne tendue du dessus de la rampe maçonnée de ce côté, ou None."""
    if not _massif(v, cote)[0] or not ec.tendue(v) or res.get("perron") or v.get("chaperon", ec.RAMPANT) == ec.REDANS:
        return None
    return ec.ligne_rampe(res, v, _cote_c(v, res, cote))[0]


def de_a(a, b):
    """« 0,92 à 0,98 m », ou une seule valeur."""
    m = lambda x: ("%.2f" % x).replace(".", ",")
    return m(a) + " m" if m(a) == m(b) else "%s à %s m" % (m(a), m(b))


def hauteur_rampe(v, res):
    """« de 0,92 à 0,98 m », les deux côtés réunis ; la hauteur du réglage quand la rampe suit chaque nez."""
    H = [x for c in (JOUR, MUR) for R in (_rampe_tendue(v, res, c),) if R for x in R.hauteurs]
    return "de " + (de_a(min(H), max(H)) if H else ep._cm(v.get("h_rampe", 0.9)))


def fourchettes(v, res):
    """Hauteurs réelles au-dessus des nez, de chaque côté : [phrase]."""
    out = []
    for cote in (JOUR, MUR):
        R, T, t = _rampe_tendue(v, res, cote), trace(v, res, cote), []
        if R:
            t.append("rampe %s" % de_a(min(R.hauteurs), max(R.hauteurs)))
        if T:
            t.append("%s %s" % ("main courante" if T["mode"] == MURALE else "garde-corps", de_a(*T["fourchette"])))
        if t:
            n = [len(x.p) - (0 if x is R else 2) for x in (R, (T or {}).get("ruban")) if x][:1]      # sans les bouts de niveau d'une main courante
            out.append("%s : %s%s" % (_majuscule(_NOM[cote]), ", ".join(t), "" if not n else " (une seule pente)" if n[0] == 1 else ""))
    return out


def tourne(v):
    """Vrai si le réglage du retournement a un effet : une ligne tendue, côté jour, dans un escalier qui peut tourner."""
    if not ec.tendue(v) or v.get("forme") in (ep.DROIT, ep.PALIER, ep.PERRON):
        return False
    return v.get("rampe", ec.AUCUN) != ec.AUCUN and v.get("structure") != ec.LIMONS or (v.get("mc_jour") or AUCUNE) != AUCUNE


def retournement(v, res):
    """[phrase] : ce qui est dessiné au retournement, et pourquoi quand ce n'est pas ce qui est demandé."""
    c = _cote_c(v, res, JOUR)
    K, R = _contour(v, res, c)
    if not K:
        return []
    T = None if R else trace(v, res, JOUR)
    forme = R.forme if R else (T or {}).get("retour")
    if not forme or not R and not T:
        return []
    demande, t = v.get("retour"), K.tours[0]
    x = "Retournement %s" % (er.NOM[forme] if forme != er.NOYAU else "sur un noyau")
    d = max([ep._dist(a, b) for mc in res["marches"] if mc["type"] == "palier" for a, b in zip(mc[c][1:], mc[c][2:])] or [0.0]) if v.get("forme") == ep.DEMI else \
        max([ep._longueur(mc[c]) for mc in res["marches"] if mc["type"] == "palier"] or [0.0]) if v.get("forme") == ep.QUART else 0.0
    if d > 0.004:
        x += ", seconde volée décalée de %s" % ep._cm(round(d, 3))
    if R and er.etroit(t) and forme == er.PLAT:
        x += ", un seul mur plein : le jour de %s est trop étroit pour deux" % ep._cm(t["jour"])
    if demande in (er.PLAT, er.HELICE, er.NOYAU) and demande != forme:
        if demande == er.PLAT:
            x += " : à plat, la ligne sortirait de sa fourchette de hauteur"
        elif demande == er.HELICE:
            x += " : en hélice, la rampe se tordrait, il faut %s de jour" % ep._cm(er.JOUR_HELICE)
        else:
            x += " : un noyau demande une rampe maçonnée"
    return [x + "."]


def _a(T, H, tendu):
    """« à 90 cm », ou « de 0,85 à 0,95 m » quand la hauteur varie."""
    if not tendu:
        return "à " + ep._cm(H)
    x = de_a(min(q["fourchette"][0] for q in T), max(q["fourchette"][1] for q in T))
    return ("de " if " à " in x else "à ") + x


def _majuscule(t):
    return t[:1].upper() + t[1:]


def _dehors(v, res, L):
    """(où, longueur) si le prolongement du départ sort du rectangle d'une cage fermée. L'arrivée, elle, est toujours au bord."""
    if v.get("forme") != ep.TREMIE or not v.get("cage_fermee", 1) or not v.get("_tremie"):
        return None
    a, b = v["_tremie"]
    x = max([0.0] + [max(-q[0], q[0] - a, -q[1], q[1] - b) for T in L if T["bout"] > 0.05 for q in (T["ligne"][0],)])
    return ("au départ", x) if x > 0.01 else None


def respecte(v, res, faux):
    """[(phrase, source)] : ce que le dessin respecte. faux : règles non respectées."""
    k, out = v.get("reglement", "libre"), []
    L, src, H = _traces(v, res), ACCES.get(k), regl(v, "h_mc")
    if not L or not ep.regle(k):
        return out
    ou = " et ".join("%s (%s)" % (_NOM[T["cote"]], "sur garde-corps" if T["mode"] == GC else "au mur") for T in L)
    if not set(exigees(v, res)) - set(T["cote"] for T in L):
        out.append(("main courante %s : %s" % ("de chaque côté" if len(L) == 2 else "unique, noyau de 40 cm au plus" if fut_fin(res) else "d'un côté", ou), src or "code du travail, R. 4227-10 et R. 4216-6"))
    if src and "main courante" not in faux:
        out.append(("main courante %s des nez de marche, entre 80 cm et 1 m, continue sur les paliers et dans les tournants"
                    % _a(L, H, ec.tendue(v)), src))
    X = [T for T in L if T["bout"] > 0.05]
    if src and X and "prolongement" not in faux:
        out.append(("main courante prolongée de %s à l'horizontale en bas et en haut%s" % (
            ep._cm(min(T["bout"] for T in X)), ", bouts retournés au mur" if any(T["mode"] == MURALE for T in X) else ""), src))
    G = [T for T in L if T["mode"] == GC]
    if G and "garde-corps barreaux" not in faux:
        pal = min([1.0] + [x for T in G for x in T["palier"]])
        out.append(("garde-corps %s des nez%s" % (_a(G, H, ec.tendue(v)), ", %s sur palier" % ep._m(pal) if any(T["palier"] for T in G) else ""), ep.GARDE_CORPS))
    if G and "vide" not in faux:
        out.append(("%s entre barreaux, moins de 11 cm ; barreaux posés sur les marches ou le limon : aucun vide en pied"
                    % ep._cm(max(T["vide"] for T in G)), VIDES))
    return out


def a_prevoir(v, res):
    """[(phrase, source)] : ce qui reste à faire pour les mains courantes et les garde-corps."""
    k, out = v.get("reglement", "libre"), []
    r, src = ep.regle(k), ACCES.get(k)
    L = _traces(v, res)
    faits = set(T["cote"] for T in L)
    manque = [c for c in exigees(v, res) if c not in faits]
    if manque:
        t = "main courante %s, à ajouter (onglet Rampe)" % " et ".join(_NOM[c] for c in manque)
        if src:
            t += " : de 80 cm à 1 m au-dessus des nez, continue, prolongée à l'horizontale de %s en bas et en haut" % ep._cm(res["giron"])
        out.append((t, src or "code du travail, R. 4227-10 et R. 4216-6"))
    if L and src and any(T["bout"] > 0.05 for T in L):
        out.append(("la main courante dépasse de %s en bas et en haut : garder ces bouts hors des circulations et des portes" % ep._cm(res["giron"]), src))
    if L and src:
        out.append(("main courante rigide, contrastée ou éclairée par rapport au mur qui la porte", src))
    if k in ENTRE and JOUR in faits and any(m["type"] == "palier" for m in res["marches"]):
        out.append(("côté jour, la main courante tourne avec le palier sans s'y prolonger d'un giron : décaler les volées d'une marche si le contrôleur le demande", src))
    if not (r is None and res.get("perron")) and JOUR not in faits and not _massif(v, JOUR)[0] and not res.get("fut"):
        out.append(("côté jour, s'il n'y a pas de mur, un garde-corps : 90 cm à l'aplomb des nez de marche, moins de 11 cm entre barreaux",
                    ep.GARDE_CORPS + " et 6.2"))
    out.append(("à l'arrivée et sur le plancher autour de la trémie, un garde-corps de 1 m (outil Garde-corps)", "NF P01-012 de novembre 2024, 5.1"))
    if any(T["mode"] == GC for T in L):
        out.append(("fixations et résistance du garde-corps", "NF P01-013"))
    return out
