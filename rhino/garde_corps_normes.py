# -*- coding: utf-8 -*-
"""Règles de sécurité d'un garde-corps, en Python pur : hauteur exigée, vides, appuis, et le constat affiché.

    m = Mesures(...)            ce qui est dessiné, en mètres, mesuré depuis le tracé
    bilan(m)                    {"exigee": hauteur, "fautes": [phrases], "reserves": [phrases]}
    phrase(b)                   le texte de la fenêtre d'options
    lisses_serrees(...)         hauteurs des lisses d'un garde-corps à lisses, vides et appuis compris
    pas_barreaux(...)           entraxe des barreaux déduit du vide admis

Sources (références et libellés à nous : le texte de l'AFNOR n'est pas reproduit) :
- NF P01-012, édition de novembre 2024 : dépôts d'autorisation depuis le 1er juin 2025, marchés sans autorisation depuis
  le 1er janvier 2026. Articles 5.1.2 à 5.1.4 (hauteur, appuis, dénivelés), 5.2 et 6.2 (escaliers), 6.1 (vides).
  Le texte n'a pas été consulté : chaque valeur est recoupée entre plusieurs présentations publiques de cette édition, dont
  celle du président de la commission de norme. Source et confiance règle par règle : docs/normes-garde-corps.md.
- Code de la construction et de l'habitation, R134-59 : étages des bâtiments d'habitation.
- Arrêté du 20/04/2017, art. 7-1 (ERP neufs), arrêté du 24/12/2015, art. 6-1 (habitation, parties communes) : main courante.
- Code du travail, R4227-10 : rampe ou main courante des escaliers. R4224-5 demande une protection contre les chutes sans
  la chiffrer : la norme sert alors de référence.
Essai : python3 -B tools/test_garde_corps_normes.py
"""
from __future__ import division, print_function, absolute_import
import math

NF = "NF P01-012 (nov. 2024)"
CCH = "CCH R134-59"
SANS, HABITATION, ERP, TRAVAIL = "", "habitation", "erp", "travail"
USAGES = [(HABITATION, "Habitation"), (ERP, "Établissement recevant du public"), (TRAVAIL, "Bureaux, lieux de travail"),
          (SANS, "Sans contrôle")]

# Hauteur de protection selon l'épaisseur (NF P01-012, 5.1.4) : (épaisseur maximale, hauteur)
EPAISSEURS = [(0.25, 1.0), (0.30, 0.975), (0.35, 0.95), (0.40, 0.925), (0.45, 0.90), (0.50, 0.85), (None, 0.80)]
APPUI_BAS, APPUI_HAUT = 0.10, 0.60     # un appui compte entre ces hauteurs (5.1.2)
VIDE_APPUI = 0.05                      # un vide plus petit au-dessus d'une lisse n'y laisse pas poser le pied
VIDE_PIED = 0.10                       # entre barreaux : en dessous, le pied ne passe pas jusqu'à la lisse basse
MARCHE_PRES, MARCHE_HAUT = 1.60, 1.0   # une marche plus loin, ou plus haute qu'un mètre, n'est pas comptée (5.1.3) ; voir marche_proche
SPHERE, SPHERE_HAUT, Z_SPHERE = 0.11, 0.18, 0.80       # vides (6.1) : la grande sphère au-dessus de 0,80 m
# Le vide sous la lisse basse est un vide comme un autre : 11 cm (6.1). Les 5 cm « en pied » de la norme sont l'écart en plan avec
# le nez de dalle, pour une pose en applique : l'outil ne connaît pas la dalle, la note le laisse au dessinateur.
JOUR_NEZ = 0.05                        # escalier sans limon : de la première lisse aux nez de marche, en travers de la pente (6.2)
H_ESCALIER = 0.90                      # à la verticale des nez de marche (5.2)
MC_BAS, MC_HAUT = 0.80, 1.00           # main courante d'escalier, accessibilité
PENTE_ESCALIER = 0.30                  # au-delà, le tracé est lu comme un escalier (perron de 12 x 40 cm) ; en deçà, comme une
                                       # rampe, tenue à la hauteur d'un palier
EPS = 1e-6

# Sections des composants (m), relevées sur les pièces : largeur la plus étroite sur la hauteur (c'est là que le vide est le
# plus grand), profondeur. L'essai les compare aux pièces.
MONTANTS = {"Poteau de garde-corps 27": (0.04, 0.04), "Poteau fer coulé 27": (0.01, 0.03), "Pilastre 27": (0.10, 0.16), "fer_poteau": (0.03, 0.03)}
# lisse intermédiaire : dessous et dessus par rapport à sa ligne, profondeur ; main courante : dessous, profondeur
LISSES = {"Lisse 27": (0.02, 0.02, 0.04), "Lisse profilée 27": (0.05, 0.02, 0.07), "fer_main": (0.012, 0.0, 0.04)}
MAINS_COURANTES = {"Lisse 27": (0.04, 0.04), "Lisse profilée 27": (0.07, 0.07), "fer_main": (0.012, 0.04)}
PROFONDEUR_PANNEAU = 0.025


class Mesures(object):
    """Garde-corps mesuré, en mètres, hauteurs prises depuis le tracé.
    main_courante : (dessous, profondeur) ou None ; lisses : [(bas, haut)] ; panneau : (bas, haut) ou None ;
    barreaux : (vide, bas, haut) ou None ; support : muret ou seuil sous le tracé ; marche : (hauteur, distance) proche ;
    pentes : (plus faible, plus forte) du tracé ; reserves : phrases ajoutées par l'appelant (bloc inconnu…) ;
    motif : ferronnerie {"vides": [(diamètre, hauteur, admis)], "traverses": [dessus], "grimpe": bool}, mesurée sur ses fers."""
    def __init__(self, hauteur, usage=HABITATION, main_courante=None, lisses=(), panneau=None, barreaux=None, epaisseur=0.04,
                 support=0.0, marche=(0.0, 0.0), pentes=(0.0, 0.0), reserves=(), motif=None):
        self.hauteur, self.usage, self.main_courante = hauteur, usage, main_courante
        self.lisses, self.panneau, self.barreaux = sorted(lisses), panneau, barreaux
        self.epaisseur, self.support, self.marche, self.pentes = epaisseur, support, marche, pentes
        self.reserves, self.motif = list(reserves), motif

    escalier = property(lambda s: s.pentes[1] > PENTE_ESCALIER)              # une partie au moins du tracé
    tout_escalier = property(lambda s: s.pentes[0] > PENTE_ESCALIER)         # sans palier


def cm(x):
    return ("%.1f" % (100.0 * x)).replace(".0", "").replace(".", ",") + " cm"


def metres(x):
    t = ("%.3f" % x)
    return (t[:-1] if t.endswith("0") else t).replace(".", ",") + " m"


# ----------------------------------------------------------------------------
# Hauteur
# ----------------------------------------------------------------------------
def hauteur_epaisseur(e, usage):
    """(hauteur, référence) selon l'épaisseur du garde-corps. En habitation, le code ne connaît que deux cas."""
    if usage == HABITATION:
        return (0.80 if e > 0.50 + EPS else 1.0), CCH
    for maxi, h in EPAISSEURS:
        if maxi is None or e <= maxi + EPS:
            return h, NF + ", 5.1.4"


def _pleins(m):
    """Parties pleines sur la hauteur, depuis le tracé, triées et réunies. Des barreaux ferment la hauteur qu'ils couvrent :
    leur vide est jugé à part."""
    q = list(m.lisses)
    if m.panneau:
        q.append(m.panneau)
    if m.barreaux:
        q.append(m.barreaux[1:])
    if m.main_courante:
        q.append((m.hauteur - m.main_courante[0], m.hauteur))
    out = []
    for a, b in sorted(q):
        if out and a <= out[-1][1] + EPS:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def vides(m):
    """[(bas, haut)] des jours sur la hauteur, depuis le tracé ; le premier part de 0 s'il y a un jour en pied."""
    out, z = [], 0.0
    for a, b in _pleins(m):
        if a > z + EPS:
            out.append((z, a))
        z = max(z, b)
    if z < m.hauteur - EPS:
        out.append((z, m.hauteur))
    return out


def appuis(m):
    """[(hauteur au-dessus du sol, nom)] de ce qui sert d'appui pour grimper, entre 10 et 60 cm."""
    out, s = [], m.support
    if APPUI_BAS - EPS <= s < APPUI_HAUT - EPS:
        out.append((s, "le muret de %s" % cm(s)))
    elif EPS < s < APPUI_BAS and m.epaisseur > 0.25 + EPS:       # sous 10 cm : garde-corps épais seulement
        out.append((s, "le seuil de %s" % cm(s)))
    jours = vides(m)
    tops = [(h, "la lisse à %s") for _b, h in m.lisses]
    if m.panneau:
        tops.append((m.panneau[1], "le haut du panneau à %s"))
    ajoure = m.motif and max([v[0] for v in m.motif["vides"]] or [0.0]) >= VIDE_PIED - EPS
    if ajoure:                           # traverse au milieu d'un motif où le pied passe : un appui, comme une lisse entre des barreaux
        tops += [(t, "la traverse à %s") for t in m.motif["traverses"]]
    for t, nom in tops:
        z = t + s
        if not APPUI_BAS - EPS <= z < APPUI_HAUT - EPS:
            continue
        ouvert = any(abs(a - t) < EPS and b - a >= VIDE_APPUI - EPS for a, b in jours)
        if m.barreaux and m.barreaux[0] >= VIDE_PIED - EPS and m.barreaux[1] - EPS <= t < m.barreaux[2]:
            ouvert = True
        if ajoure and t in m.motif["traverses"]:
            ouvert = True
        if ouvert:
            out.append((z, nom % metres(z)))
    return out


def marche_proche(h, x, y):
    """Hauteur exigée devant une marche ou une estrade de hauteur x, à la distance y : h + x tant qu'elle est assez près pour
    qu'on se penche par-dessus depuis son bord, puis 5 cm de moins tous les 5 cm."""
    if x <= EPS or x > MARCHE_HAUT + EPS or y >= MARCHE_PRES - EPS:
        return h
    return max(h, min(h + x, MARCHE_PRES + x - y))


def exigence(m):
    """(hauteur exigée au-dessus du sol fini, raison ou "", référence)."""
    if m.tout_escalier:
        return H_ESCALIER, "à la verticale des nez de marche", NF + ", 5.2"
    h, ref = hauteur_epaisseur(m.epaisseur, m.usage)
    raison = ""
    a = appuis(m)
    if a:
        x, nom = max(a)
        h, raison, ref = h + x, "car %s sert d'appui" % nom, NF + ", 5.1.2 et 5.1.4"
    x, y = m.marche
    hm = marche_proche(hauteur_epaisseur(m.epaisseur, m.usage)[0], x, y)
    if hm > h + EPS:
        h, raison, ref = hm, "à cause de la marche de %s à %s" % (cm(x), metres(y)), NF + ", 5.1.3 et 5.1.4"
    return h, raison, ref


# ----------------------------------------------------------------------------
# Constat
# ----------------------------------------------------------------------------
def bilan(m):
    if m.usage == SANS:
        return {"exigee": None, "fautes": [], "reserves": []}
    fautes, reserves = [], list(m.reserves)
    H, raison, ref = exigence(m)
    h = m.hauteur + m.support
    if h < H - 5e-4:
        fautes.append("hauteur %s, il faut %s%s (%s)" % (metres(h), metres(H), " " + raison if raison else "", ref))
    # vides. Sur un escalier, la sphère passe perpendiculairement à la pente : le jour vertical y est réduit d'autant.
    pente = math.cos(math.atan(m.pentes[0])) if m.tout_escalier else 1.0
    art = "6.2" if m.tout_escalier else "6.1"
    if m.barreaux and m.barreaux[0] >= SPHERE - 1e-4:
        fautes.append("vide de %s entre barreaux, il faut moins de %s (%s, %s)" % (
            cm(m.barreaux[0]), cm(SPHERE), NF, "6.2" if m.escalier else "6.1"))
    for g, z, lim in m.motif["vides"] if m.motif else ():
        if g >= lim - 1e-4:
            fautes.append("vide de %s dans le motif, à %s du sol, il faut moins de %s (%s, %s)" % (cm(g), metres(z), cm(lim), NF, art))
    if m.motif and m.motif["grimpe"]:
        reserves.append("volutes, anneaux ou fers en biais entre 10 et 60 cm du sol : ils peuvent servir d'appui pour grimper (%s, 5.1.2)" % NF)
    pires = {}
    for a, b in vides(m):
        g, z = (b - a) * pente, a + m.support
        lim = SPHERE if z < Z_SPHERE - EPS else SPHERE_HAUT
        if g >= lim - 1e-4:
            if g > pires.get(lim, (0.0,))[0]:
                pires[lim] = g, z, b + m.support
        elif a < EPS and m.support < EPS and m.escalier:
            # sources secondaires seulement, et qui ne disent pas toutes l'édition : à vérifier, pas une faute
            g = (b - a) * math.cos(math.atan(max(m.pentes[0], PENTE_ESCALIER)))
            if g > JOUR_NEZ + 1e-4:
                reserves.append("jour de %s au pied : sans limon, 5 cm au plus jusqu'aux nez de marche (%s, 6.2)" % (cm(g), NF))
    for lim in sorted(pires):
        g, a, b = pires[lim]
        fautes.append("vide de %s entre %s et %s, il faut moins de %s (%s, %s)" % (cm(g), metres(a), metres(b), cm(lim), NF, art))
    if m.escalier:
        _escalier(m, h, fautes, reserves)
    if m.marche[0] > MARCHE_HAUT + EPS and m.marche[1] < MARCHE_PRES:
        reserves.append("un dénivelé de plus d'un mètre demande sa propre protection")
    return {"exigee": H, "fautes": fautes, "reserves": reserves}


ACCES = {ERP: "arrêté du 20/04/2017, art. 7-1", HABITATION: "arrêté du 24/12/2015, art. 6-1", TRAVAIL: "code du travail, R4227-10"}


def _escalier(m, h, fautes, reserves):
    if not m.main_courante:
        fautes.append("escalier sans main courante (%s)" % ACCES[m.usage])
    elif m.usage == ERP and h > MC_HAUT + 5e-4:
        fautes.append("garde-corps de plus de %s : ajouter une main courante entre %s et %s (%s)" % (
            metres(MC_HAUT), metres(MC_BAS), metres(MC_HAUT), ACCES[ERP]))
    reserves.append("escalier : hauteurs prises depuis le tracé, à dessiner sur les nez de marche ; jour avec les marches et "
                    "prolongement de la main courante à vérifier")


def phrase(b, ajout=""):
    """Texte du constat. ajout : ce que l'outil a calculé, dit en premier."""
    if b["exigee"] is None:
        return "Sans contrôle."
    t = [ajout] if ajout else []
    if b["fautes"]:
        t.append("À corriger : " + " ; ".join(b["fautes"]) + ".")
    else:
        t.append("Hauteur, vides et appuis : rien à corriger, %s. Hauteur exigée : %s. Résistance et fixations non vérifiées." % (
            NF, metres(b["exigee"])))
    if b["reserves"]:
        t.append("À vérifier : " + " ; ".join(b["reserves"]) + ".")
    return "\n".join(t)


ALLEGE = 0.90      # CCH R134-59 : partie basse d'une fenêtre d'étage


def allege(bas):
    """Phrase sur les fenêtres d'un mur-rideau dont la partie basse est à cette hauteur (m) du bas du mur, pris pour le sol."""
    t = "Fenêtres à %s du bas du mur" % metres(bas)
    if bas >= 1.0 - 5e-4:
        return t + " : rien à ajouter, si le bas du mur est au sol fini."
    if bas >= ALLEGE - 5e-4:
        return t + " : suffisant en étage d'habitation (%s) ; ailleurs, protection à 1,00 m (%s, 5.1.4)." % (CCH, NF)
    return t + " : en étage, barre d'appui et protection jusqu'à 1,00 m du sol à ajouter (%s ; %s, 5.1.4)." % (CCH, NF)


# ----------------------------------------------------------------------------
# Dessin déduit des règles
# ----------------------------------------------------------------------------
def vide_vise(haut_lisse_basse):
    """Vide à viser entre barreaux : 5 mm sous la limite. Une lisse basse à 10 cm ou plus devient un appui si le vide atteint
    10 cm : on reste alors en dessous."""
    limite = VIDE_PIED if haut_lisse_basse is not None and haut_lisse_basse >= APPUI_BAS - EPS else SPHERE
    return limite - 0.005


def pas_barreaux(barreau, poteau, haut_lisse_basse=None):
    """Entraxe des barreaux (m) pour des largeurs de barreau et de poteau données : ni entre deux barreaux ni contre un poteau
    le vide ne dépasse celui visé."""
    pas = vide_vise(haut_lisse_basse) + min(barreau, (barreau + poteau) / 2.0)
    return math.floor(pas * 1000.0 + 1e-6) / 1000.0


def vide_barreaux(longueurs, espacement, barreau, poteau):
    """Plus grand vide laissé par les barreaux dans des travées de ces longueurs (même calcul que garde_corps_plan.barreaux)."""
    pire = 0.0
    for L in longueurs:
        n = int(L / espacement)
        if L < 0.05:
            continue
        pas = L / (n + 1)
        pire = max(pire, L - poteau if n == 0 else pas - (barreau + poteau) / 2.0, pas - barreau if n > 1 else 0.0)
    return pire


def lisses_serrees(libre, dessous, dessus, support=0.0):
    """Hauteurs des lignes de lisses qui remplissent seules un garde-corps. libre : dessous de la main courante. Jusqu'à 60 cm,
    des vides de moins de 5 cm (pas d'appui) ; au-dessus, des vides égaux de moins de 11 cm, puis 18 cm passé 80 cm."""
    e = dessous + dessus
    z, out = 0.0, []
    zone = min(APPUI_HAUT + 0.005 - support, libre)
    if zone > e:
        n = int(math.ceil(zone / (e + VIDE_APPUI - 0.002) - 1e-9))
        out = [zone * (i + 1) / n - dessus for i in range(n)]
        z = zone
    for n in range(200):
        g = (libre - z - n * e) / (n + 1)
        bas = [z + i * (g + e) + support for i in range(n + 1)]
        if g <= EPS or all(g <= (SPHERE if a < Z_SPHERE - EPS else SPHERE_HAUT) - 0.005 for a in bas):
            break
    if g > EPS:
        out += [z + (i + 1) * (g + e) - dessus for i in range(n)]
    return [round(x, 4) for x in out]


def lisses_egales(n, premiere, libre):
    """n lisses à écart égal, de la première (sa ligne) à la main courante."""
    return [premiere + (libre - premiere) * j / n for j in range(n)]


def lisses_avant(n, premiere, h, main_courante=True):
    """Répartition d'avant la 0.5.3, gardée pour les réglages à la main et les garde-corps déjà posés."""
    fin = h - (h - premiere) / (n + 1) if main_courante else h
    return [premiere + (fin - premiere) * (j / max(1, n - 1)) if n > 1 else premiere for j in range(n)]
