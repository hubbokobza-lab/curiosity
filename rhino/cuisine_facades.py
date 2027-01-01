# -*- coding: utf-8 -*-
"""Cuisine : caissons, façades et prises de main dessinés en code, sans Rhino (Python 3 et IronPython 2.7).

Un meuble est un Lot de morceaux fermés, en quadrilatères : (sommets, faces, matière, pièce). Repère d'un
meuble, le même que celui des meubles de la bibliothèque : origine au pied du mur, côté gauche ; X le long du
mur, la pièce vers -Y, Z vers le haut ; mètres.

Une façade se dessine dans son propre repère (u largeur, v hauteur, w épaisseur, la face vue en w = 0, le dos
en w = e), puis se pose devant le caisson. Modèle de façade et prise de main sont deux réglages de toute la
cuisine ; COMPATIBLE dit lesquels vont ensemble.

    module_bas(l, r, decoupe)   meuble bas : plinthe, caisson, façades, prises de main
    module_haut(l, r)           meuble haut, z = 0 au-dessous du caisson
    module_colonne(l, r, four)  colonne, avec ou sans four
    fileuse(l, r)               panneau qui bouche un jeu
    coin_bas(r), coin_haut(r)   meubles d'angle, sommet du coin à l'origine, murs le long de +X et de -Y
    coin_transition(r, coin)    angle de transition : pièce pleine qui relie deux linéaires, à tout angle
    etagere(l, r)               tablette murale à la place d'un meuble haut

r : réglages en mètres (voir reglages()).
"""
from __future__ import division, print_function, absolute_import
import math
import gdl_cuisine_plan
import gdl_fil
import gdl_teintes

E = 0.019          # épaisseur d'une façade
JEU = 0.003        # joint entre deux façades
VIDE = 0.002       # entre le dos de la façade et le caisson
GORGE = 0.03       # hauteur d'une gorge
JOUR = 0.02        # jour au-dessus d'une façade à prise de main en chant
SOUS = 0.02        # une porte haute sans poignée descend sous son caisson : on la prend par-dessous
PLINTHE = 0.016    # épaisseur de la plinthe
CREUX = 0.012      # profondeur d'une poignée incrustée
MAIN = 1.05        # hauteur de la main, pour la poignée d'une grande porte

RETRAIT = 0.012    # retrait d'un panneau entre ses montants
MONTANT = 0.0125   # demi-largeur d'un montant : deux meubles voisins en font un de 2,5 cm
LEVRE = 0.024      # hauteur d'une lèvre en bois
JOUE = 0.02        # épaisseur d'une joue

FACADES = [("lisse", u"Lisse"), ("montants", u"Panneaux entre montants"), ("cadre", u"À cadre fin"),
           ("cadre_large", u"À cadre"), ("cannelee", u"Cannelée"), ("tasseaux", u"À tasseaux")]
PRISES = [("aucune", u"Aucune (pousse-lâche)"), ("gorge", u"Gorge filante"), ("chant", u"Prise de main en chant"),
          ("cuvette", u"Poignée incrustée ronde"), ("cuvette_longue", u"Poignée incrustée oblongue"),
          ("levre", u"Lèvre en bois filante"), ("patte", u"Patte en chant haut"),
          ("bouton", u"Bouton"), ("barre", u"Barre fine")]
DECOUPES = [("portes", u"Portes"), ("tiroirs", u"Trois tiroirs"), ("casseroliers", u"Deux grands tiroirs"),
            ("tiroir_porte", u"Un tiroir et une porte"), ("niche", u"Niche ouverte")]
# Une poignée incrustée se fraise dans une façade plane : sur un cadre ou des cannelures, elle n'a pas sa place.
COMPATIBLE = {"lisse": ("aucune", "gorge", "chant", "cuvette", "cuvette_longue", "levre", "patte", "bouton", "barre"),
              "montants": ("aucune", "levre", "patte", "bouton", "barre")}
for _f in ("cadre", "cadre_large", "cannelee", "tasseaux"):
    COMPATIBLE[_f] = ("aucune", "gorge", "chant", "patte", "bouton", "barre")
REPLI = {"montants": "levre"}     # prise de main retenue quand celle demandée ne va pas avec la façade
SANS_MAIN = ("aucune", "gorge", "chant", "cuvette", "cuvette_longue", "levre", "patte")   # en haut : porte prise par-dessous
ORIGINE = "origine"   # façades de la bibliothèque : une cuisine posée avant la 0.5.3 les garde

# Teintes et matières : (clé, libellé, couleur). La couleur désigne aussi le matériau de rendu (gdl_matieres).
COMME = "comme"
TEINTES = [
    ("blanc", u"Laque blanche mate", (244, 243, 239)),
    ("creme", u"Laque crème", (231, 224, 208)),
    ("gris", u"Laque gris clair", (199, 199, 193)),
    ("anthracite", u"Laque anthracite", (62, 64, 67)),
    ("noir", u"Laque noire mate", (27, 27, 29)),
    ("sauge", u"Laque vert sauge", (151, 161, 139)),
    ("vert", u"Laque vert profond", (51, 72, 61)),
    ("bleu", u"Laque bleu nuit", (39, 51, 71)),
    ("terracotta", u"Laque terracotta", (177, 99, 71)),
    ("chene_clair", u"Chêne clair", (206, 176, 135)),
    ("chene", u"Chêne", (170, 132, 91)),
    ("noyer", u"Noyer", (112, 78, 56)),
    ("inox", u"Inox brossé", (178, 179, 177)),
]
PLANS = [
    ("quartz", u"Pierre blanche", (240, 239, 234)),
    ("marbre", u"Marbre blanc veiné", (232, 230, 226)),
    ("marbre_noir", u"Marbre noir", (52, 51, 53)),
    ("travertin", u"Travertin", (222, 208, 186)),
    ("pierre_claire", u"Pierre gris clair", (206, 204, 197)),
    ("granit", u"Pierre grise", (121, 121, 118)),
    ("beton", u"Béton ciré", (169, 167, 160)),
    ("inox", u"Inox brossé", (178, 179, 177)),
    ("chene", u"Chêne", (170, 132, 91)),
    ("noyer", u"Noyer", (112, 78, 56)),
    ("stratifie_noir", u"Stratifié noir", (33, 33, 35)),
]
METAUX = [
    ("laiton", u"Laiton satiné", (190, 150, 88)),
    ("inox", u"Inox satiné", (186, 188, 190)),
    ("noir", u"Acier laqué noir", (30, 30, 31)),
]
CAISSON = (226, 223, 215)
ENDUIT = (226, 217, 201)           # hotte maçonnée
FILTRE = (44, 45, 47)              # dessous d'une hotte
LUMIERE = (255, 232, 196)          # bande éclairée d'une hotte
VERRE_NOIR = (21, 22, 24)
SERIGRAPHIE = (104, 106, 109)      # foyers dessinés sur le verre
# Matériaux de rendu propres à la cuisine : (nom, métal, rugosité, opacité, lumière). Les marbres et les
# métaux sont ceux du mobilier.
MATERIAUX = {
    (206, 176, 135): (u"Placage de chêne clair", 0.0, 0.6, 1.0, 0.0),
    (170, 132, 91): (u"Placage de chêne", 0.0, 0.55, 1.0, 0.0),
    (112, 78, 56): (u"Placage de noyer", 0.0, 0.5, 1.0, 0.0),
    (244, 243, 239): (u"Laque blanche mate", 0.0, 0.55, 1.0, 0.0),
    (231, 224, 208): (u"Laque crème", 0.0, 0.5, 1.0, 0.0),
    (199, 199, 193): (u"Laque gris clair", 0.0, 0.5, 1.0, 0.0),
    (62, 64, 67): (u"Laque anthracite", 0.0, 0.5, 1.0, 0.0),
    (27, 27, 29): (u"Laque noire mate", 0.0, 0.6, 1.0, 0.0),
    (151, 161, 139): (u"Laque vert sauge", 0.0, 0.5, 1.0, 0.0),
    (51, 72, 61): (u"Laque vert profond", 0.0, 0.45, 1.0, 0.0),
    (39, 51, 71): (u"Laque bleu nuit", 0.0, 0.45, 1.0, 0.0),
    (177, 99, 71): (u"Laque terracotta", 0.0, 0.5, 1.0, 0.0),
    (240, 239, 234): (u"Pierre blanche", 0.0, 0.3, 1.0, 0.0),
    (206, 204, 197): (u"Pierre gris clair", 0.0, 0.35, 1.0, 0.0),
    (121, 121, 118): (u"Pierre grise", 0.0, 0.4, 1.0, 0.0),
    (169, 167, 160): (u"Béton ciré", 0.0, 0.6, 1.0, 0.0),
    (33, 33, 35): (u"Stratifié noir", 0.0, 0.5, 1.0, 0.0),
    ENDUIT: (u"Enduit à la chaux", 0.0, 0.95, 1.0, 0.0),
    FILTRE: (u"Filtre de hotte", 0.0, 0.5, 1.0, 0.0),
    LUMIERE: (u"Éclairage de hotte", 0.0, 1.0, 1.0, 1.0),
    CAISSON: (u"Caisson de cuisine", 0.0, 0.7, 1.0, 0.0),
    VERRE_NOIR: (u"Verre noir", 0.0, 0.08, 1.0, 0.0),
    SERIGRAPHIE: (u"Sérigraphie", 0.0, 0.4, 1.0, 0.0),
}


# Placages à l'échelle réelle (tools/textures_placage.py) : fichier, côté couvert en mètres, le fil suit le morceau.
TEXTURES = {
    (206, 176, 135): ("placage_chene_clair.jpg", 2.0, "long"),
    (170, 132, 91): ("placage_chene.jpg", 2.0, "long"),
    (112, 78, 56): ("placage_noyer.jpg", 2.0, "long"),
}
# Hottes (formes : cuisine_hottes.py). Deux listes, pour ne proposer que ce qui convient à la place de la plaque.
HOTTES_MUR = [("origine", u"Encastrée"), ("voile", u"Voile d'enduit"), ("coffre", u"Coffre plein"), ("tablette", u"Tablette aspirante"),
              ("plan", u"Dans le plan"), ("aucune", u"Sans hotte")]
HOTTES_ILOT = [("aucune", u"Sans hotte"), ("coupole", u"Coupole"), ("plan", u"Dans le plan")]
MATIERES_HOTTE = [("enduit", u"Enduit à la chaux", ENDUIT)] + METAUX + [t for t in TEINTES if t[0] != "inox" and t[2] not in TEXTURES]
FILS = [("vertical", u"Vertical"), ("horizontal", u"Horizontal")]


def a_un_fil(rgb):
    """Vrai pour un placage de bois, et pour une image choisie par l'utilisateur : le réglage du fil les tourne."""
    return tuple(rgb) in TEXTURES or gdl_teintes.image_de(rgb) is not None


def couleur(liste, cle, defaut=None):
    if gdl_teintes.dynamique(cle):
        return gdl_teintes.rgb(cle, "pierre" if liste is PLANS else "metal" if liste is METAUX else "laque")
    for k, _lab, rgb in liste:
        if k == cle:
            return rgb
    return defaut if defaut is not None else liste[0][2]


GROUPES = [("hauts", u"Meubles hauts"), ("colonnes", u"Colonnes")]    # leur façade et leur teinte, « comme les bas » à défaut


def pour(r, groupe):
    """Réglages d'un groupe de meubles : sa façade, et la prise de main qui va avec."""
    return dict(r, **(r.get("groupes") or {}).get(groupe, {}))


def teinter(lot, groupe):
    """Meuble d'un groupe : façades et prises de main prennent la teinte du groupe."""
    lot.morceaux = [(S, F, mat + "_" + groupe if mat in ("facade", "prise", "gorge") else mat, p) for S, F, mat, p in lot.morceaux]
    return lot


def _modele(facade, prise):
    if facade != ORIGINE and prise not in COMPATIBLE.get(facade, ()):
        prise = REPLI.get(facade, "chant")
    return {"facade": facade, "prise": prise, "retrait": RETRAIT if facade == "montants" else 0.0,
            "mont": MONTANT if facade == "montants" else 0.0}


def hotte_choisie(v):
    """Modèle de hotte de cette cuisine ; « origine » : l'appareil encastré, comme avant ce réglage."""
    if (v.get("facades") or ORIGINE) == ORIGINE:
        return "origine"
    if v.get("ilot") and (not v.get("courbe") or est_ilot(v, [q[:2] for q in v["courbe"]])):
        return v.get("hotte_ilot") or "aucune"
    return v.get("hotte_mur") or "origine"


def sous_les_hauts(r, murs):
    """Hauteur d'une crédence qui monte jusqu'à ce qui la couvre : les meubles hauts, ou la tablette aspirante d'un seul mur."""
    return r["hotte_z"] if r.get("hotte") == "tablette" and murs == 1 else r["ecart"]


def couleurs(v):
    """Couleur de chaque matière d'une cuisine, d'après ses réglages."""
    facade = couleur(TEINTES, v.get("teinte_facades"))
    plan = couleur(PLANS, v.get("teinte_plan"))
    prise = couleur(METAUX, v.get("teinte_prises"), facade) if (v.get("teinte_prises") or COMME) != COMME else facade
    plinthe = couleur(TEINTES, v.get("teinte_plinthe"), facade) if (v.get("teinte_plinthe") or COMME) != COMME else facade
    credence = couleur(PLANS, v.get("teinte_credence"), plan) if (v.get("teinte_credence") or COMME) != COMME else plan
    out = {}
    for g, _lab in GROUPES:         # hauts, colonnes : leur teinte, celle des meubles bas à défaut
        t = v.get("teinte_" + g) or COMME
        out["facade_" + g] = facade if t == COMME else couleur(TEINTES, t, facade)
        out["prise_" + g] = out["facade_" + g] if (v.get("teinte_prises") or COMME) == COMME else prise
        out["gorge_" + g] = out["prise_" + g]
    hotte = {"voile": ENDUIT, "coffre": out["facade_hauts"], "tablette": plan}.get(hotte_choisie(v), couleur(METAUX, "laiton"))
    if (v.get("matiere_hotte") or COMME) != COMME:
        hotte = couleur(MATIERES_HOTTE, v.get("matiere_hotte"), hotte)
    out.update({"hotte": hotte, "filtre": FILTRE, "grille": VERRE_NOIR, "lumiere": LUMIERE, "bague": FILTRE})
    return dict(out, **{"facade": facade, "plan": plan, "prise": prise, "gorge": prise, "plinthe": plinthe, "credence": credence,
            "caisson": CAISSON, "verre": VERRE_NOIR, "foyer": SERIGRAPHIE, "inox": couleur(METAUX, "inox")})


def reglages(v, r=None):
    """Réglages des façades, en mètres, ajoutés à ceux de la cuisine (r : H, ep, prof, ecart, angle)."""
    f = lambda k, d: float(v.get(k) if v.get(k) is not None else d)
    r = dict(r or {})
    for k, d in (("H", 0.9), ("ep", 0.04), ("prof", 0.6), ("ecart", 0.6), ("angle", 1.0)):
        r.setdefault(k, d)
    facade = v.get("facades") or ORIGINE
    prise = v.get("prise") or "aucune"
    r.update(_modele(facade, prise))
    if facade != ORIGINE:
        r["groupes"] = dict((g, _modele(v.get("facades_" + g), prise)) for g, _lab in GROUPES
                            if (v.get("facades_" + g) or COMME) not in (COMME, ORIGINE))
    r["sous_plan"] = facade != ORIGINE and v.get("evier_pose") == "sous_plan"
    r["fil"] = v.get("fil_facades") or "vertical"
    r["plan_bois"] = facade != ORIGINE and couleurs(v)["plan"] in TEXTURES
    r.update({"decoupe": v.get("decoupe") or "portes",
              "hp": max(0.0, f("hauteur_plinthe", 0.1)), "rp": 0.05, "hh": f("hauteur_hauts", 0.7),
              "ph": f("profondeur_hauts", 0.35), "godet": (v.get("teinte_prises") or COMME) != COMME})
    # îlot : linéaire libre ; le tracé est le dos des meubles, la face vue reste du côté « pièce »
    r.update({"ilot": bool(v.get("ilot")) and facade != ORIGINE, "dos": v.get("dos") or "facade",
              "pd": f("profondeur_dos", 0.35), "assises": max(0.0, f("assises", 0.3)),
              "joues": (v.get("joues") or "aucune") if facade != ORIGINE else "aucune",
              "jambage": v.get("jambage") or "aucun",
              "arr_plan": max(0.0, f("rayon_plan", 0.0)), "arr_cred": max(0.0, f("rayon_credence", 0.0)),
              "arr_bouts": (v.get("bouts_arrondis") or "aucun") if facade != ORIGINE else "aucun",
              "arr_angles": bool(v.get("angles_arrondis")) and facade != ORIGINE, "arr_R": max(0.1, f("rayon_meubles", 0.3))})
    r.setdefault("deb", 0.02)
    r["sortant"] = v.get("angle_sortant") or "vif"
    if v.get("angles") == "transition":
        r["angle"] = gdl_cuisine_plan.Transition(r["angle"], max(0.02, f("angle_fileur", 0.05)), saillie(r))
    r.update({"hotte": hotte_choisie(v), "hotte_l": f("largeur_hotte", 0.0), "hotte_z": f("hauteur_hotte", 0.65), "plafond": f("plafond", 0.0),
              "hotte_teinte": (v.get("matiere_hotte") or COMME) != COMME})
    r["zmid"] = r["H"] + r["ep"] + r["ecart"]          # dessous des meubles hauts
    r["Hc"] = r["zmid"] + r["hh"]                      # dessus des colonnes, aligné sur les hauts
    return r


# ----------------------------------------------------------------------------
# Maillages
# ----------------------------------------------------------------------------
def volume(S, F):
    """Volume signé d'un maillage fermé : positif si les faces regardent dehors."""
    t = 0.0
    for f in F:
        a = S[f[0]]
        for i in range(1, len(f) - 1):
            b, c = S[f[i]], S[f[i + 1]]
            t += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                  + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return t / 6.0


def ouvertures(S, F):
    """Nombre d'arêtes qui ne sont pas partagées par deux faces de sens opposés (0 : volume fermé, bien orienté)."""
    vues = {}
    for f in F:
        for i in range(len(f)):
            k = (f[i], f[(i + 1) % len(f)])
            vues[k] = vues.get(k, 0) + 1
    return sum(1 for (a, b), n in vues.items() if n != 1 or vues.get((b, a), 0) != 1)


def orienter(S, F):
    return F if volume(S, F) >= 0 else [tuple(reversed(f)) for f in F]


def boite(x0, x1, y0, y1, z0, z1):
    S = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    return S, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _aire(P):
    return 0.5 * sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))


def _axe(p, q, t, axe):
    """Point (p, q, t) d'un repère dont t est l'axe : t va sur l'axe demandé, p et q sur les deux suivants."""
    c = [0.0, 0.0, 0.0]
    c[axe], c[(axe + 1) % 3], c[(axe + 2) % 3] = t, p, q
    return tuple(c)


def prisme(axe, section, bouts, a0, a1):
    """Section (liste de points (p, q)) tirée le long d'un axe, de a0 à a1. bouts : quadrilatères qui couvrent la
    section, en indices de ses points."""
    n = len(section)
    S = [_axe(p, q, a0, axe) for p, q in section] + [_axe(p, q, a1, axe) for p, q in section]
    F = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    sens = _aire(section) > 0
    if not sens:
        F = [tuple(reversed(f)) for f in F]
    for b in bouts:
        direct = _aire([section[i] for i in b]) > 0
        F.append(tuple(n + i for i in (b if direct else reversed(b))))
        F.append(tuple(reversed(b)) if direct else tuple(b))
    return S, F


def tour(profil, axe=2, n=16, s=0.0, centre=(0.0, 0.0)):
    """Volume de révolution autour d'un axe, ou oblong (s : demi-longueur de la partie droite, le long du premier
    des deux autres axes). profil : [(rayon, cote sur l'axe)], du premier fond au dernier ; les deux fonds sont
    fermés par des quadrilatères autour de leur centre. n : multiple de 4."""
    S, F = [], []
    for rayon, t in profil:
        for j in range(n):
            a = 2.0 * math.pi * j / n
            c = math.cos(a)
            d = s if c > 1e-9 else (-s if c < -1e-9 else 0.0)
            S.append(_axe(centre[0] + d + rayon * c, centre[1] + rayon * math.sin(a), t, axe))
    for k in range(len(profil) - 1):
        for j in range(n):
            a, b = k * n + j, k * n + (j + 1) % n
            F.append((a, b, b + n, a + n))
    for k, envers in ((0, True), (len(profil) - 1, False)):
        S.append(_axe(centre[0], centre[1], profil[k][1], axe))
        c = len(S) - 1
        for j in range(0, n, 2):
            f = (c, k * n + j, k * n + (j + 1) % n, k * n + (j + 2) % n)
            F.append(tuple(reversed(f)) if envers else f)
    return S, orienter(S, F)


# ----------------------------------------------------------------------------
# Façades, dans leur repère : u largeur, v hauteur, w épaisseur (face vue en w = 0)
# ----------------------------------------------------------------------------
def f_lisse(W, h, e=E):
    return boite(0.0, W, 0.0, h, 0.0, e)


def f_cadre(W, h, c, creux=0.006, e=E):
    """Cadre de largeur c autour d'un panneau en retrait."""
    O = [(0.0, 0.0), (W, 0.0), (W, h), (0.0, h)]
    I = [(c, c), (W - c, c), (W - c, h - c), (c, h - c)]
    S = ([(u, v, 0.0) for u, v in O] + [(u, v, 0.0) for u, v in I] + [(u, v, creux) for u, v in I]
         + [(u, v, e) for u, v in O])
    F = [(8, 11, 10, 9), (12, 13, 14, 15)]
    for i in range(4):
        j = (i + 1) % 4
        F += [(i, 4 + i, 4 + j, j), (4 + i, 8 + i, 8 + j, 4 + j), (i, j, 12 + j, 12 + i)]
    return S, F


def f_profil(profil, h, e=E):
    """Profil [(u, w)] (u croissant, w : retrait depuis la face vue) tiré sur la hauteur : cannelures, tasseaux."""
    n = len(profil)
    S = []
    for u, w in profil:
        S += [(u, 0.0, w), (u, h, w), (u, 0.0, e), (u, h, e)]
    F = [(0, 2, 3, 1), (4 * n - 4, 4 * n - 3, 4 * n - 1, 4 * n - 2)]
    for i in range(n - 1):
        a, b = 4 * i, 4 * i + 4
        F += [(a, a + 1, b + 1, b), (a, b, b + 2, a + 2), (a + 1, a + 3, b + 3, b + 1), (a + 2, b + 2, b + 3, a + 3)]
    return S, F


def profil_cannele(W, pas=0.02, creux=0.005, k=3):
    n = max(1, int(round(W / pas)))
    p = W / n
    return [(i * p + j * p / k, creux * (1.0 - math.sin(math.pi * j / k))) for i in range(n) for j in range(k)] + [(W, creux)]


def profil_tasseaux(W, pas=0.045, vide=0.012, relief=0.012, biais=0.001):
    n = max(1, int(round(W / pas)))
    p = W / n
    out = [(0.0, relief)]
    for i in range(n):
        a, b = i * p + vide / 2.0, (i + 1) * p - vide / 2.0
        out += [(a, relief), (a + biais, 0.0), (b - biais, 0.0), (b, relief)]
    return out + [(W, relief)]


def f_chant(W, h, bord="haut", c=0.022, t=0.005, e=E):
    """Façade plane au chant profilé : le dos est taillé en biais sur le bord où l'on glisse les doigts."""
    section = [(0.0, 0.0), (h - c, 0.0), (h, 0.0), (h, t), (h - c, e), (0.0, e)]     # (v, w)
    S, F = prisme(0, section, [(0, 1, 4, 5), (1, 2, 3, 4)], 0.0, W)
    if bord == "bas":
        S = [(u, h - v, w) for u, v, w in S]
    return S, F


_T = (-1.0, -math.tan(math.pi / 8.0), 0.0, math.tan(math.pi / 8.0), 1.0)
_TOUR = [(5, 3), (5, 4), (5, 5), (4, 5), (3, 5), (2, 5), (1, 5), (1, 4), (1, 3), (1, 2), (1, 1), (2, 1), (3, 1),
         (4, 1), (5, 1), (5, 2)]


def place_cuvette(W, h, cu, cv, rayon, s, marge=0.010, bord=0.006):
    """Centre et demi-longueur d'une cuvette ramenés dans la façade ; None si elle n'y tient pas."""
    m = rayon + marge
    if h < 2 * (m + bord) or W < 2 * (m + bord):
        return None
    s = max(0.0, min(s, W / 2.0 - m - bord))
    cu = min(max(cu, s + m + bord), W - s - m - bord)
    cv = min(max(cv, m + bord), h - m - bord)
    return cu, cv, s


def f_cuvette(W, h, cu, cv, rayon, s=0.0, creux=CREUX, e=E, marge=0.010):
    """Façade plane où une cuvette est fraisée : ronde (s = 0) ou oblongue, couchée (s : demi-longueur de sa
    partie droite). Le centre doit laisser la cuvette et sa marge dans la façade (place_cuvette)."""
    m = rayon + marge
    sg = lambda t: s if t > 1e-9 else (-s if t < -1e-9 else 0.0)
    U = [0.0] + [cu + sg(t) + t * m for t in _T] + [W]
    V = [0.0] + [cv + t * m for t in _T] + [h]
    S, F, ix = [], [], {}
    for i in range(7):
        for j in range(7):
            if not (2 <= i <= 4 and 2 <= j <= 4):
                ix[i, j] = len(S)
                S.append((U[i], V[j], 0.0))
    dos = len(S)
    S += [(U[i], V[j], e) for i in range(7) for j in range(7)]
    d = lambda i, j: dos + 7 * i + j
    for i in range(6):
        for j in range(6):
            if not (1 <= i <= 4 and 1 <= j <= 4):
                F.append((ix[i, j], ix[i, j + 1], ix[i + 1, j + 1], ix[i + 1, j]))
            F.append((d(i, j), d(i + 1, j), d(i + 1, j + 1), d(i, j + 1)))
    for i in range(6):
        F += [(ix[i, 0], ix[i + 1, 0], d(i + 1, 0), d(i, 0)), (ix[i, 6], d(i, 6), d(i + 1, 6), ix[i + 1, 6]),
              (ix[0, i], d(0, i), d(0, i + 1), ix[0, i + 1]), (ix[6, i], ix[6, i + 1], d(6, i + 1), d(6, i))]
    bord = len(S)
    for k in range(16):
        a = math.pi * k / 8.0
        c = math.cos(a)
        S.append((cu + sg(c) + rayon * c, cv + rayon * math.sin(a), 0.0))
    for k in range(16):
        S.append((S[bord + k][0], S[bord + k][1], creux))
    S.append((cu, cv, creux))
    for k in range(16):
        l = (k + 1) % 16
        b0, b1 = ix[_TOUR[k]], ix[_TOUR[l]]
        F += [(b0, bord + k, bord + l, b1), (bord + k, bord + 16 + k, bord + 16 + l, bord + l)]
    for k in range(0, 16, 2):
        F.append((bord + 32, bord + 16 + (k + 2) % 16, bord + 16 + k + 1, bord + 16 + k))
    return S, F


def _couche(SF):
    """Façade dessinée couchée, relevée : u et v échangés."""
    S, F = SF
    return [(v, u, w) for u, v, w in S], [tuple(reversed(f)) for f in F]


def godet(cu, cv, rayon, s=0.0, creux=CREUX):
    """Cuvette de métal encastrée dans la poignée incrustée : une collerette à fleur, une paroi, un fond."""
    j = 0.0003
    profil = [(rayon - 0.0025, creux - 0.0025), (rayon - 0.0025, -0.001), (rayon + 0.003, -0.001), (rayon + 0.003, 0.0),
              (rayon - j, j), (rayon - j, creux - j)]
    return tour(profil, 2, 16, s, (cu, cv))


def bouton(cu, cv):
    return tour([(0.007, 0.0), (0.007, -0.012), (0.014, -0.017), (0.014, -0.027)], 2, 16, 0.0, (cu, cv))


def barre(cu, cv, longueur, debout):
    """Barre ronde sur deux entretoises : [maillages]."""
    axe = 1 if debout else 0
    # tour() pose l'axe sur u ou v et les deux autres coordonnées sur les axes suivants : (v, w) ou (w, u)
    centre = (cv, -0.032) if axe == 0 else (-0.032, cu)
    t0 = (cu if axe == 0 else cv) - longueur / 2.0
    out = [tour([(0.005, t0), (0.005, t0 + longueur)], axe, 8, 0.0, centre)]
    for k in (-1.0, 1.0):
        d = k * (longueur / 2.0 - 0.02)
        c = (cu + d, cv) if axe == 0 else (cu, cv + d)
        out.append(tour([(0.004, 0.0), (0.004, -0.030)], 2, 8, 0.0, c))
    return out


# ----------------------------------------------------------------------------
# Lot de morceaux
# ----------------------------------------------------------------------------
class Lot(object):
    """Morceaux d'un meuble : [(sommets, faces, matière, pièce)]. fil : image d'une retombée, suite de celle du plan."""
    fil = None

    def __init__(self):
        self.morceaux = []

    def ajoute(self, SF, matiere, piece):
        S, F = SF
        self.morceaux.append((list(S), orienter(S, F), matiere, piece))

    def boite(self, x0, x1, y0, y1, z0, z1, matiere, piece):
        if x1 - x0 > 1e-6 and y1 - y0 > 1e-6 and z1 - z0 > 1e-6:
            self.ajoute(boite(x0, x1, y0, y1, z0, z1), matiere, piece)

    def devant(self, SF, u0, v0, yf, matiere, piece):
        """Pose un morceau dessiné dans le repère d'une façade : u0, v0 son coin bas gauche, yf sa face vue."""
        S, F = SF
        self.ajoute(([(u0 + u, yf + w, v0 + v) for u, v, w in S], F), matiere, piece)

    def verse(self, autre, quart=0, dx=0.0, dy=0.0, dz=0.0):
        """Reprend les morceaux d'un autre lot, tournés de quart x 90 degrés autour de Z puis déplacés."""
        c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[quart % 4]
        for S, F, mat, piece in autre.morceaux:
            self.morceaux.append(([(dx + c * x - s * y, dy + s * x + c * y, dz + z) for x, y, z in S], F, mat, piece))
        return self

    def faces(self):
        return sum(len(F) for _S, F, _m, _p in self.morceaux)

    def boite_hors_tout(self):
        P = [p for S, _F, _m, _p in self.morceaux for p in S]
        return tuple(min(p[i] for p in P) for i in range(3)), tuple(max(p[i] for p in P) for i in range(3))

    def par_matiere(self):
        """Morceaux réunis par matière et par pièce : [(sommets, faces, matière, pièce)], pour moins d'objets à poser."""
        out, rang = [], {}
        for S, F, mat, piece in self.morceaux:
            k = (mat, piece)
            if k not in rang:
                rang[k] = len(out)
                out.append(([], [], mat, piece))
            S0, F0 = out[rang[k]][0], out[rang[k]][1]
            n = len(S0)
            S0.extend(S)
            F0.extend(tuple(n + i for i in f) for f in F)
        return out


    def habille(self, r, bois, decal=0.0):
        """par_matiere, avec les coordonnées d'image des matières de bois : [(sommets, faces, matière, pièce, UV ou None)].
        bois : matières au veinage orienté ; decal : place du meuble le long de son mur."""
        out, rang = [], {}
        for q, (S, F, mat, piece) in enumerate(self.morceaux):
            UV = None
            if piece == "jambage" and self.fil:
                S, F, UV = plaquer_plan(S, F, self.fil[0], self.fil[1], mat in bois, self.fil[2])
            elif mat in bois:
                sens, cadre = sens_du_fil(r, mat, piece)
                S, F, UV = gdl_fil.poser(S, F, sens, decal, 0.0 if sens else 0.137 * q, cadre)
            k = (mat, piece)
            if k not in rang:
                rang[k] = len(out)
                out.append(([], [], mat, piece, None if UV is None else []))
            S0, F0, _m, _p, UV0 = out[rang[k]]
            n = len(S0)
            S0.extend(S)
            F0.extend(tuple(n + i for i in f) for f in F)
            if UV is not None:
                UV0.extend(UV)
        return out


def sens_du_fil(r, matiere, piece):
    """(sens du fil, largeur du cadre) d'un morceau. Seules les façades se règlent ; tout le reste suit son plus grand
    côté. Colonnes, cannelures et tasseaux : toujours debout."""
    if not matiere.startswith("facade") or piece not in ("facade", "dos", "hotte"):
        return None, 0.0
    groupe = matiere[7:]
    modele = pour(r, groupe).get("facade") if groupe else r.get("facade")
    debout = groupe == "colonnes" or modele in ("cannelee", "tasseaux") or r.get("fil") != "horizontal"
    return gdl_fil.DEBOUT if debout else gdl_fil.COUCHE, {"cadre": 0.018, "cadre_large": 0.06}.get(modele, 0.0) if piece != "hotte" else 0.0


# ----------------------------------------------------------------------------
# Une façade et sa prise de main
# ----------------------------------------------------------------------------
def facade(lot, x0, x1, z0, z1, yf, r, genre="porte", cote="droite", bord="haut", main=None):
    """Façade entre x0 et x1, z0 et z1 (le joint est pris dedans), face vue en yf.
    genre : "porte" ou "tiroir" ; cote : où est la prise de main d'une porte ("gauche", "droite") ;
    bord : bord par lequel on la prend ("haut" pour un meuble bas, "bas" pour un meuble haut) ;
    main : hauteur de la prise de main depuis le sol, quand elle n'est pas au bord (grande porte)."""
    u0, v0 = x0 + JEU / 2.0, z0 + JEU / 2.0
    W, h = x1 - x0 - JEU, z1 - z0 - JEU
    if W < 0.02 or h < 0.02:
        return
    modele, prise = r["facade"], r["prise"]
    tiroir = genre == "tiroir"
    # où est la prise de main
    d = 0.05
    cu = W / 2.0 if tiroir else (W - d if cote == "droite" else d)
    cv = (h - 0.045 if h > 0.12 else h / 2.0) if tiroir else (h - d if bord == "haut" else d)
    if main is not None and not tiroir:
        cv = min(max(main - v0, d), h - d)
    SF = None
    quincaillerie = []
    if modele in ("cadre", "cadre_large"):
        c = 0.018 if modele == "cadre" else 0.06
        if min(W, h) > 2 * c + 0.03:
            SF = f_cadre(W, h, c)
            if modele == "cadre_large" and not tiroir:
                cu = W - c / 2.0 if cote == "droite" else c / 2.0
    elif modele == "cannelee" and W > 0.05:
        SF = f_profil(profil_cannele(W), h)
    elif modele == "tasseaux" and W > 0.06:
        SF = f_profil(profil_tasseaux(W), h)
    elif prise == "chant" and h > 0.06 and main is None:
        SF = f_chant(W, h, bord)
    elif prise in ("cuvette", "cuvette_longue"):
        longue = prise == "cuvette_longue"
        rayon = 0.015 if longue else 0.024
        s = 0.036 if longue else 0.0
        if longue and not tiroir:          # debout sur une porte : dessinée couchée, puis relevée
            cu = W - 0.036 if cote == "droite" else 0.036
            cv = (h - 0.085 if bord == "haut" else 0.085) if main is None else cv
            p = place_cuvette(h, W, cv, cu, rayon, s)
            if p is not None:
                cv, cu, s = p
                SF = _couche(f_cuvette(h, W, cv, cu, rayon, s))
                if r.get("godet"):
                    quincaillerie.append(_couche(godet(cv, cu, rayon, s)))
        else:
            p = place_cuvette(W, h, cu, cv, rayon, s)
            if p is not None:
                cu, cv, s = p
                SF = f_cuvette(W, h, cu, cv, rayon, s)
                if r.get("godet"):
                    quincaillerie.append(godet(cu, cv, rayon, s))
    if SF is None:
        SF = f_lisse(W, h)
    lot.devant(SF, u0, v0, yf, "facade", "facade")
    if prise == "levre":
        s = max(r.get("retrait", 0.0), 0.012)
        v1 = h if bord == "haut" else LEVRE
        quincaillerie.append(boite(0.0, W, v1 - LEVRE, v1, -s, 0.0))
    elif prise == "patte":
        v1 = h if bord == "haut" else 0.003
        a = min(max(cu, 0.03), W - 0.03) if not tiroir else cu
        quincaillerie.append(boite(a - 0.02, a + 0.02, v1 - 0.003, v1, -0.016, 0.0))
        quincaillerie.append(boite(a - 0.02, a + 0.02, v1 - (0.012 if bord == "haut" else -0.009), v1 - (0.0 if bord == "haut" else 0.003), -0.016, -0.013))
    elif prise == "bouton":
        quincaillerie.append(bouton(cu, cv))
    elif prise == "barre":
        if tiroir:
            quincaillerie += barre(cu, cv, max(0.1, min(0.32, 0.5 * W)), False)
        else:
            L = max(0.1, min(0.18, h - 0.06))
            cv = min(max(cv + (-(L / 2.0 - 0.03) if bord == "haut" and main is None else (L / 2.0 - 0.03) if main is None else 0.0),
                         L / 2.0 + 0.02), h - L / 2.0 - 0.02)
            quincaillerie += barre(cu, cv, L, True)
    for q in quincaillerie:
        lot.devant(q, u0, v0, yf, "prise", "prise")


def _portes(lot, x0, x1, z0, z1, yf, r, bord="haut", main=None, cote=None):
    """Une porte, ou deux quand le meuble est large."""
    if x1 - x0 > 0.65:
        xm = (x0 + x1) / 2.0
        facade(lot, x0, xm, z0, z1, yf, r, "porte", "droite", bord, main)
        facade(lot, xm, x1, z0, z1, yf, r, "porte", "gauche", bord, main)
    else:
        facade(lot, x0, x1, z0, z1, yf, r, "porte", cote or "droite", bord, main)


def _gorge(lot, x0, x1, z0, yc, h=GORGE):
    """Profil au fond d'une gorge : une lame devant le caisson."""
    lot.boite(x0, x1, yc - 0.001, yc, z0, z0 + h, "gorge", "gorge")


def _dessus(r):
    """Ce qui est laissé au-dessus des façades basses, sous le plan de travail."""
    return {"gorge": GORGE, "chant": JOUR, "levre": 0.012, "patte": 0.004}.get(r["prise"], 0.0)


def _montants(lot, l, z0, z1, yf, r):
    """Montants apparents de part et d'autre d'un meuble ; rend la place laissée aux panneaux et leur face vue."""
    m = r.get("mont", 0.0)
    if not m:
        return 0.0, l, yf
    for a, b in ((0.0, m), (l - m, l)):
        lot.boite(a, b, yf, yf + r["retrait"] + E, z0, z1, "facade", "montant")
    return m, l - m, yf + r["retrait"]


def _en_haut(r):
    """Réglages d'un meuble haut : sans poignée rapportée, la porte descend sous le caisson et se prend par-dessous."""
    return dict(r, prise="aucune") if r["prise"] in SANS_MAIN else r


def _plinthe(lot, x0, x1, r):
    if r["hp"] > 0.005:
        y = -(r["prof"] - r["rp"])
        lot.boite(x0, x1, y, y + PLINTHE, 0.0, r["hp"], "plinthe", "plinthe")


PARTS = {"tiroirs": (("tiroir", 0.4), ("tiroir", 0.4), ("tiroir", 0.2)),
         "casseroliers": (("tiroir", 0.5), ("tiroir", 0.5)),
         "tiroir_porte": (("porte", 0.8), ("tiroir", 0.2)),
         "portes": (("porte", 1.0),),
         "integre": (("tiroir", 1.0),)}          # une seule façade, prise en haut : lave-vaisselle intégré


CUVE = 0.20         # profondeur d'un évier sous plan
EVIERS = [("pose", u"Posé sur le plan (bibliothèque)"), ("sous_plan", u"Sous plan, cuve en inox")]


def cuve(l, r):
    """Découpe du plan pour un évier sous plan, dans le repère du meuble : (x0, x1, y0, y1)."""
    w, p = min(l - 0.10, 0.70), min(0.40, r["prof"] - 0.17)
    y0 = -r["prof"] + 0.07
    return (l - w) / 2.0, (l + w) / 2.0, y0, y0 + p


def evier_sous_plan(l, r):
    """Cuve en inox accrochée sous le plan, un peu plus grande que sa découpe, bonde et mitigeur ; z = 0 au sol."""
    lot = Lot()
    x0, x1, y0, y1 = cuve(l, r)
    H, e, d = r["H"], 0.002, 0.003
    a, b, c, f = x0 - d, x1 + d, y0 - d, y1 + d
    z = H - CUVE
    lot.boite(a - e, b + e, c - e, f + e, z - e, z, "inox", "evier")
    lot.boite(a - e, a, c - e, f + e, z, H, "inox", "evier")
    lot.boite(b, b + e, c - e, f + e, z, H, "inox", "evier")
    lot.boite(a, b, c - e, c, z, H, "inox", "evier")
    lot.boite(a, b, f, f + e, z, H, "inox", "evier")
    xm, ym, zp = l / 2.0, (y1 - 0.02) / 2.0, H + r["ep"]
    lot.ajoute(tour([(0.045, z), (0.045, z + 0.003)], 2, 16, 0.0, (xm, (y0 + y1) / 2.0)), "inox", "evier")
    lot.ajoute(tour([(0.022, zp), (0.022, zp + 0.008), (0.012, zp + 0.008), (0.012, zp + 0.30)], 2, 12, 0.0, (xm, ym)), "inox", "evier")
    lot.boite(xm - 0.010, xm + 0.010, ym - 0.20, ym + 0.010, zp + 0.30, zp + 0.318, "inox", "evier")
    lot.boite(xm + 0.012, xm + 0.060, ym - 0.005, ym + 0.005, zp + 0.05, zp + 0.06, "inox", "evier")
    return lot


VERRE_POSE = 0.004  # ce qu'une table de cuisson dépasse du plan


def plaque(l, r):
    """Emprise d'une table de cuisson dans un meuble de largeur l : (x0, x1, y0, y1), comme cuve()."""
    w = min(l - 0.02, 0.58 if l < 0.75 else (0.78 if l < 1.0 else 0.88))
    p = min(0.51, r["prof"] - 0.09)
    y0 = -r["prof"] + 0.045
    return (l - w) / 2.0, (l + w) / 2.0, y0, y0 + p


def decoupe_plaque(l, r):
    """Trou du plan sous la table de cuisson, caché par le verre."""
    x0, x1, y0, y1 = plaque(l, r)
    return x0 + 0.015, x1 - 0.015, y0 + 0.015, y1 - 0.015


FENTE = 0.11                      # largeur de l'aspiration dans le plan, au milieu de la table de cuisson


def _anneau(cx, cy, r0, r1, z0, z1, n=32):
    S, F = [], []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        S += [(cx + q * c, cy + q * s, z) for q, z in ((r0, z0), (r1, z0), (r1, z1), (r0, z1))]
        j = (i + 1) % n
        F += [(4 * i + k, 4 * j + k, 4 * j + (k + 1) % 4, 4 * i + (k + 1) % 4) for k in range(4)]
    return S, F


def table_cuisson(l, r):
    """Plaque de verre noir posée sur le plan, son corps dans la découpe (rien ne dépasse dessous), quatre foyers ; z = 0
    au sol."""
    lot = Lot()
    x0, x1, y0, y1 = plaque(l, r)
    a, b, c, f = decoupe_plaque(l, r)
    zp = r["H"] + r["ep"]
    zv = zp + VERRE_POSE
    lot.boite(a + 0.003, b - 0.003, c + 0.003, f - 0.003, r["H"] + 0.001, zp - 0.001, "verre", "plaques")
    lot.boite(x0, x1, y0, y1, zp, zv, "verre", "plaques")
    w, p = x1 - x0, y1 - y0
    if r.get("hotte") == "plan":           # une fente d'aspiration au milieu : les foyers s'écartent
        libre = w / 2.0 - FENTE / 2.0
        for u, v, R in ((-1, 0.30, 0.105), (-1, 0.76, 0.085), (1, 0.30, 0.085), (1, 0.76, 0.105)):
            R = min(R * min(1.0, p / 0.51), libre / 2.0 - 0.010)
            lot.ajoute(_anneau((x0 + x1) / 2.0 + u * (FENTE + libre) / 2.0, y0 + v * p, R - 0.0025, R, zv, zv + 0.0004), "foyer", "plaques")
        return lot
    for u, v, R in ((0.27, 0.34, 0.105), (0.27, 0.77, 0.080), (0.73, 0.34, 0.080), (0.73, 0.77, 0.105)):
        R *= min(1.0, w / 0.58, p / 0.51)
        lot.ajoute(_anneau(x0 + u * w, y0 + v * p, R - 0.0025, R, zv, zv + 0.0004), "foyer", "plaques")
    return lot


def module_bas(l, r, decoupe=None, cote=None, evier=False):
    """Meuble bas de largeur l. decoupe : une des DECOUPES, celle de la cuisine à défaut ; evier : le caisson
    s'arrête sous la cuve d'un évier sous plan."""
    lot = Lot()
    decoupe = decoupe or r["decoupe"]
    H, hp, yf = r["H"], r["hp"], -r["prof"]
    _plinthe(lot, 0.0, l, r)
    if decoupe == "niche":
        _niche(lot, 0.0, l, hp, H, yf, r)
        return lot
    xa, xb, yf = _montants(lot, l, hp, H, yf, r)
    yc = yf + E + VIDE
    if evier:                             # caisson ouvert : fond sous la cuve, côtés, bandeau avant
        zc = max(hp + 0.02, H - CUVE - 0.01)
        lot.boite(0.0, l, yc, 0.0, hp, zc, "caisson", "caisson")
        lot.boite(0.0, 0.018, yc, 0.0, zc, H, "caisson", "caisson")
        lot.boite(l - 0.018, l, yc, 0.0, zc, H, "caisson", "caisson")
        lot.boite(0.018, l - 0.018, yc, yc + 0.018, zc, H, "caisson", "caisson")
        lot.boite(0.018, l - 0.018, -0.018, 0.0, zc, H, "caisson", "caisson")
    else:
        lot.boite(0.0, l, yc, 0.0, hp, H, "caisson", "caisson")
    haut = H - _dessus(r)
    gorge = r["prise"] == "gorge"
    if gorge:
        _gorge(lot, 0.0, l, haut, yc)
    parts = PARTS.get(decoupe, PARTS["portes"])
    entre = _dessus(r)                    # la même prise entre deux tiroirs qu'au-dessus du premier
    libre = haut - hp - entre * (len(parts) - 1)
    z = hp
    for i, (genre, part) in enumerate(parts):
        z1 = haut if i == len(parts) - 1 else z + libre * part
        if genre == "porte":
            _portes(lot, xa, xb, z, z1, yf, r, "haut", None, cote)
        else:
            facade(lot, xa, xb, z, z1, yf, r, "tiroir")
        if gorge and i < len(parts) - 1:
            _gorge(lot, 0.0, l, z1, yc)
        z = z1 + entre
    return lot


def _niche(lot, x0, x1, z0, z1, yf, r, tablettes=1, ep=0.018):
    """Caisson ouvert, dans la teinte des façades : côtés, fond, dessus, dessous, tablettes."""
    for a, b in ((x0, x0 + ep), (x1 - ep, x1)):
        lot.boite(a, b, yf, 0.0, z0, z1, "facade", "niche")
    for a, b in ((z0, z0 + ep), (z1 - ep, z1)):
        lot.boite(x0 + ep, x1 - ep, yf, 0.0, a, b, "facade", "niche")
    lot.boite(x0 + ep, x1 - ep, -ep, 0.0, z0 + ep, z1 - ep, "facade", "niche")
    for i in range(tablettes):
        z = z0 + (z1 - z0) * (i + 1.0) / (tablettes + 1.0)
        lot.boite(x0 + ep, x1 - ep, yf + 0.02, -ep, z - ep / 2.0, z + ep / 2.0, "facade", "niche")


FLANC = 0.018       # côtés d'une colonne et d'un meuble haut, dans la teinte des façades : ils se voient


def _corps(lot, l, y0, z0, z1):
    """Caisson d'un meuble dont les côtés peuvent se voir."""
    lot.boite(FLANC, l - FLANC, y0, 0.0, z0, z1, "caisson", "caisson")
    lot.boite(0.0, FLANC, y0, 0.0, z0, z1, "facade", "joue")
    lot.boite(l - FLANC, l, y0, 0.0, z0, z1, "facade", "joue")


BANDEAU, CORPS_HOTTE = 0.13, 0.20      # hotte encastrée de la bibliothèque : dessus de son bandeau saillant, dessus de son corps


def sur_hotte(l, r):
    """Meuble haut raccourci au-dessus d'une hotte encastrée ; z = 0 au-dessous des meubles hauts voisins, dont il a le dessus
    et la façade. La façade descend au bandeau et cache le corps de la hotte ; le caisson commence au-dessus."""
    lot = Lot()
    hh, r = r["hh"], _en_haut(r)
    xa, xb, yf = _montants(lot, l, BANDEAU, hh, -r["ph"], r)
    if hh - CORPS_HOTTE > 0.05:
        _corps(lot, l, yf + E + VIDE, CORPS_HOTTE + VIDE, hh)
    _portes(lot, xa, xb, BANDEAU, hh, yf, r, "bas")
    return lot


def corps_de_hotte(r):
    """Profondeur du corps de la hotte encastrée, pour qu'il tienne derrière la façade du meuble qui le cache."""
    return round(max(0.1, r["ph"] - (r["retrait"] if r.get("mont") else 0.0) - E - 2 * VIDE), 4)


def module_haut(l, r, decoupe=None):
    """Meuble haut de largeur l ; z = 0 au-dessous du caisson."""
    lot = Lot()
    hh, yf = r["hh"], -r["ph"]
    if decoupe == "niche":
        _niche(lot, 0.0, l, 0.0, hh, yf, r)
        return lot
    r = _en_haut(r)
    sous = SOUS if r["prise"] == "aucune" else 0.0
    xa, xb, yf = _montants(lot, l, -sous, hh, yf, r)
    _corps(lot, l, yf + E + VIDE, 0.0, hh)
    _portes(lot, xa, xb, -sous, hh, yf, r, "bas")
    return lot


def etagere(l, r, ep=0.03):
    """Tablette murale, dans la teinte des façades ; z = 0 au-dessous."""
    lot = Lot()
    lot.boite(0.0, l, -min(r["ph"], 0.25), 0.0, 0.0, ep, "facade", "etagere")
    return lot


FOUR = 0.595       # hauteur d'un four encastré


def module_colonne(l, r, four=False):
    """Colonne : une porte basse et une porte haute, qui se séparent à la hauteur du dessous des meubles hauts ;
    avec un four, une porte basse, le four, une porte haute."""
    lot = Lot()
    hp, Hc, yf = r["hp"], r["Hc"], -r["prof"]
    _plinthe(lot, 0.0, l, r)
    xa, xb, yf = _montants(lot, l, hp, Hc, yf, r)
    yc = yf + E + VIDE
    _corps(lot, l, yc, hp, Hc)
    haut = _en_haut(r)
    g = _dessus(r)
    gorge = r["prise"] == "gorge"
    if four:
        zf = max(hp + 0.3, 0.72)
        if zf + FOUR + 0.1 < Hc:
            _portes(lot, xa, xb, hp, zf - g, yf, r, "haut")
            if gorge:
                _gorge(lot, 0.0, l, zf - g, yc, g)
            j = JEU / 2.0
            lot.boite(xa + j, xb - j, yf, yf + E, zf + j, zf + FOUR - j, "verre", "four")
            lot.boite(xa + j, xb - j, yf - 0.001, yf, zf + FOUR - 0.075, zf + FOUR - j, "inox", "four")
            for S, F in barre(l / 2.0, FOUR - 0.115, l - 0.12, False):
                lot.devant((S, F), 0.0, zf, yf, "inox", "four")
            _portes(lot, xa, xb, zf + FOUR, Hc, yf, haut, "bas")
            return lot
    zm = r["zmid"]
    if zm - hp < 0.4 or Hc - zm < 0.25:
        _portes(lot, xa, xb, hp, Hc, yf, r, "haut", MAIN)
        return lot
    grande = None if r["prise"] in ("aucune", "gorge", "chant", "levre", "patte") else MAIN
    _portes(lot, xa, xb, hp, zm - g / 2.0, yf, r, "haut", grande)
    if gorge:
        _gorge(lot, 0.0, l, zm - g / 2.0, yc, g)
    _portes(lot, xa, xb, zm + g / 2.0, Hc, yf, haut, "bas")
    return lot


def fileuse(l, r):
    """Panneau qui bouche le jeu en bout de linéaire, dans la teinte des façades."""
    lot = Lot()
    _plinthe(lot, 0.0, l, r)
    lot.boite(0.0, l, -r["prof"], -r["prof"] + E, r["hp"], r["H"], "facade", "facade")
    return lot


def _bras(l, r, haut, cote):
    """Un bras de meuble d'angle : la façade qui ferme le coin, de 0 à l, dans le repère d'un meuble."""
    lot = Lot()
    if haut:
        r = _en_haut(r)
        sous = SOUS if r["prise"] == "aucune" else 0.0
        facade(lot, 0.0, l, -sous, r["hh"], -r["ph"] + r.get("retrait", 0.0), r, "porte", cote, "bas")
    else:
        dessus = r["H"] - _dessus(r)
        facade(lot, 0.0, l, r["hp"], dessus, -r["prof"] + r.get("retrait", 0.0), r, "porte", cote, "haut")
        if r["prise"] == "gorge":
            _gorge(lot, 0.0, l, dessus, -r["prof"] + E + VIDE)
    return lot


def rayon_coin(r, haut=False):
    """Rayon de la façade cintrée d'un meuble d'angle ; 0 : coin droit."""
    libre = r["angle"] - (r["ph"] if haut else r["prof"])
    if not r.get("arr_angles") or libre < 0.12:
        return 0.0
    R = min(r["arr_R"], libre)
    return libre if libre - R < 0.12 else R         # pas de façade droite plus étroite que 12 cm à côté


def _coin(r, haut):
    lot = Lot()
    a = r["angle"]
    p = r["ph"] if haut else r["prof"]
    R = rayon_coin(r, haut)
    z0, z1 = (0.0, r["hh"]) if haut else (r["hp"], r["H"])
    c = p - E - VIDE - r.get("retrait", 0.0)   # profondeur du caisson
    lot.boite(0.0, a, -c, 0.0, z0, z1, "caisson", "caisson")
    lot.boite(0.0, c, -a, -c, z0, z1, "caisson", "caisson")
    if R:
        # façade cintrée, creuse vers la pièce, raccordée aux deux façades droites
        def place(u, w):
            t = math.pi / 2.0 + u / R
            return p + R + (R + w) * math.cos(t), -(p + R) + (R + w) * math.sin(t)
        L = R * math.pi / 2.0
        rc = _en_haut(r) if haut else r
        w0 = r.get("retrait", 0.0)
        bas = -(SOUS if haut and rc["prise"] == "aucune" else 0.0) if haut else r["hp"]
        dessus = r["hh"] if haut else r["H"] - _dessus(r)
        facade_cintree(lot, place, L, bas, dessus, rc, w0, "bas" if haut else "haut")
        if not haut:
            if r["prise"] == "gorge":
                _ruban(lot, place, L, w0 + E + VIDE - 0.001, w0 + E + VIDE, dessus, dessus + GORGE, "gorge", "gorge")
            if r["hp"] > 0.005:
                _ruban(lot, place, L, r["rp"], r["rp"] + PLINTHE, 0.0, r["hp"], "plinthe", "plinthe")
                q = p - r["rp"]
                if a - p - R > 0.001:
                    lot.boite(p + R, a, -q, -q + PLINTHE, 0.0, r["hp"], "plinthe", "plinthe")
                    lot.boite(q - PLINTHE, q, -a, -(p + R), 0.0, r["hp"], "plinthe", "plinthe")
        if a - p - R > 0.001:
            lot.verse(_bras(a - p - R, r, haut, "droite"), 0, p + R, 0.0)
            lot.verse(_bras(a - p - R, r, haut, "gauche"), 1, 0.0, -a)
        return lot
    if not haut and r["hp"] > 0.005:
        q = p - r["rp"]
        lot.boite(q - PLINTHE, a, -q, -q + PLINTHE, 0.0, r["hp"], "plinthe", "plinthe")
        lot.boite(q - PLINTHE, q, -a, -q, 0.0, r["hp"], "plinthe", "plinthe")
    if a - p > 0.1:
        # bras sortant : le long de +X, de la profondeur du meuble au bout du coin
        lot.verse(_bras(a - p, r, haut, "droite"), 0, p, 0.0)
        # bras entrant : le long du mur d'où l'on vient (axe -Y), la pièce vers +X
        lot.verse(_bras(a - p, r, haut, "gauche"), 1, 0.0, -a)
    return lot


def coin_bas(r):
    """Meuble bas d'angle : sommet du coin à l'origine, murs le long de +X (sortant) et de -Y."""
    return _coin(r, False)


def coin_haut(r):
    """Meuble haut d'angle, même repère ; z = 0 au-dessous du caisson."""
    return _coin(r, True)


# ----------------------------------------------------------------------------
# Façades cintrées : meuble de bout et meuble d'angle arrondis
# ----------------------------------------------------------------------------
def _ruban(lot, place, L, w0, w1, z0, z1, matiere, piece, n=12):
    """Bande cintrée d'épaisseur w0 à w1. place(u, w) : point (x, y) à la distance u le long de l'arc."""
    S, F = f_profil([(L * i / n, w0) for i in range(n + 1)], z1 - z0, w1)
    lot.ajoute(([place(u, w) + (z0 + v,) for u, v, w in S], F), matiere, piece)


def facade_cintree(lot, place, L, z0, z1, r, w0=0.0, bord="haut", vus=None):
    """Façade qui suit un arc de longueur L. Un cadre ne se cintre pas ici : la façade est alors lisse ; une poignée
    incrustée ne se fraise pas dans une façade courbe : elle s'ouvre en la poussant. vus : abscisses des facettes, quand le tracé a les siennes."""
    j = JEU / 2.0
    W, h = L - JEU, z1 - z0 - JEU
    if W < 0.05 or h < 0.02:
        return
    if r["facade"] == "cannelee":
        profil = profil_cannele(W)
    elif r["facade"] == "tasseaux":
        profil = profil_tasseaux(W)
    else:
        profil = [(u, 0.0) for u in vus or [W * i / 12.0 for i in range(13)]]
    S, F = f_profil(profil, h)
    lot.ajoute(([place(j + u, w0 + w) + (z0 + j + v,) for u, v, w in S], F), "facade", "facade")
    prise = r["prise"]
    if prise == "levre":
        v = z0 + j + (h - LEVRE if bord == "haut" else 0.0)
        s = max(r.get("retrait", 0.0), 0.012)
        S, F = f_profil([(u, -s) for u in vus or [W * i / 12.0 for i in range(13)]], LEVRE, 0.0)
        lot.ajoute(([place(j + u, w0 + w) + (v + vv,) for u, vv, w in S], F), "prise", "prise")
        return
    u0 = W / 2.0
    pieces = []
    if prise == "bouton":
        pieces = [bouton(0.0, h - 0.05 if bord == "haut" else 0.05)]
    elif prise == "patte":
        v1 = h if bord == "haut" else 0.003
        pieces = [boite(-0.02, 0.02, v1 - 0.003, v1, -0.016, 0.004)]
    elif prise == "barre" and h > 0.16:
        T = min(0.18, h - 0.06)
        pieces = barre(0.0, (h - 0.03 - T / 2.0) if bord == "haut" else 0.03 + T / 2.0, T, True)
    # pièces droites : posées dans le plan tangent au milieu de l'arc
    a, b, c = place(j + u0, w0), place(j + u0 + 1e-4, w0), place(j + u0, w0 + 1e-4)
    tu, tw = ((b[0] - a[0]) * 1e4, (b[1] - a[1]) * 1e4), ((c[0] - a[0]) * 1e4, (c[1] - a[1]) * 1e4)
    for S, F in pieces:
        lot.ajoute(([(a[0] + u * tu[0] + w * tw[0], a[1] + u * tu[1] + w * tw[1], z0 + j + v) for u, v, w in S], F), "prise", "prise")


def _rangs(decoupe, r):
    """Rangs de façades d'un meuble bas, de bas en haut : [(genre, z0, z1)]."""
    parts = PARTS.get(decoupe, PARTS["portes"])
    haut, entre = r["H"] - _dessus(r), _dessus(r)
    libre = haut - r["hp"] - entre * (len(parts) - 1)
    z, out = r["hp"], []
    for i, (genre, part) in enumerate(parts):
        z1 = haut if i == len(parts) - 1 else z + libre * part
        out.append((genre, z, z1))
        z = z1 + entre
    return out


def rayon_bout(l, r):
    return max(0.05, min(r["arr_R"], l - 0.15, r["prof"] - 0.05))


def module_bout(l, r, bout="fin", decoupe=None):
    """Meuble bas de bout de linéaire, arrondi du côté libre : façade droite, façade cintrée, retour droit jusqu'au
    mur. bout : "fin" (côté droit) ou "debut" (côté gauche)."""
    R, p = rayon_bout(l, r), r["prof"]
    lot = Lot()
    w0 = r.get("retrait", 0.0) * 0.0        # pas de montants sur un meuble cintré : panneaux à fleur
    wc = w0 + E + VIDE
    L = R * math.pi / 2.0

    def place(u, w):
        t = -math.pi / 2.0 + u / R
        return l - R + (R - w) * math.cos(t), -(p - R) + (R - w) * math.sin(t)
    # caisson : bandes entre l'avant, qui tourne, et le mur
    avant = [(0.0, -(p - wc))] + [place(L * i / 12.0, wc) for i in range(13)]
    n = len(avant)
    S = [(x, y, z) for z in (r["hp"], r["H"]) for x, y in avant] + [(x, 0.0, z) for z in (r["hp"], r["H"]) for x, _y in avant]
    F = [(0, n, 3 * n, 2 * n), (n - 1, 3 * n - 1, 4 * n - 1, 2 * n - 1)]
    for i in range(n - 1):
        F += [(i, i + 1, n + i + 1, n + i), (2 * n + i, 3 * n + i, 3 * n + i + 1, 2 * n + i + 1),
              (i, 2 * n + i, 2 * n + i + 1, i + 1), (n + i, n + i + 1, 3 * n + i + 1, 3 * n + i)]
    lot.ajoute((S, F), "caisson", "caisson")
    if r["hp"] > 0.005:
        rp = min(r["rp"], R - PLINTHE - 0.01)
        lot.boite(0.0, l - R, -(p - rp), -(p - rp) + PLINTHE, 0.0, r["hp"], "plinthe", "plinthe")
        _ruban(lot, place, L, rp, rp + PLINTHE, 0.0, r["hp"], "plinthe", "plinthe")
        lot.boite(l - rp - PLINTHE, l - rp, -(p - R), 0.0, 0.0, r["hp"], "plinthe", "plinthe")
    rf = dict(r, retrait=0.0, mont=0.0)
    decoupe = decoupe or r["decoupe"]
    rangs = _rangs("portes" if decoupe == "niche" else decoupe, r)
    for genre, z0, z1 in rangs:
        if genre == "porte":
            _portes(lot, 0.0, l - R, z0, z1, -p, rf, "haut", None, "droite")
        else:
            facade(lot, 0.0, l - R, z0, z1, -p, rf, "tiroir")
        facade_cintree(lot, place, L, z0, z1, rf)
        j = JEU / 2.0
        lot.boite(l - E, l, -(p - R) + j, 0.0, z0 + j, z1 - j, "facade", "facade")
        if r["prise"] == "gorge":
            _gorge(lot, 0.0, l - R, z1, -p + wc)
            _ruban(lot, place, L, wc - 0.001, wc, z1, z1 + GORGE, "gorge", "gorge")
            lot.boite(l - wc, l - wc + 0.001, -(p - R), 0.0, z1, z1 + GORGE, "gorge", "gorge")
    if bout == "debut":
        lot.morceaux = [([(l - x, y, z) for x, y, z in S], [tuple(reversed(f)) for f in F], m, q) for S, F, m, q in lot.morceaux]
    return lot


def bouts_arrondis(C, pts, mods, r):
    """Meubles de bout à arrondir : {(i, k): (bout, largeur)} ; None pour la fileuse absorbée par son voisin.
    Seul un meuble bas dessiné en code s'arrondit, à un bout libre et sans retombée."""
    out = {}
    if not mods or C.ferme(pts):
        return out
    total = sum(s[2] for s in C.segments(pts))
    bon = lambda p: p["m"]["type"] == "bas" and not p["m"].get("src") and float(p["m"]["l"]) >= 0.3
    for b in ("debut", "fin"):
        if r["arr_bouts"] not in (b, "deux") or r["jambage"] in (b, "deux"):
            continue
        rang = sorted(mods, key=lambda p: p["s0"] if b == "debut" else -p["s1"])
        p = rang[0]
        if abs(p["s0"] if b == "debut" else p["s1"] - total) > 1e-6:
            continue
        l, absorbe = 0.0, None
        if b == "fin" and p["m"]["type"] == "fileuse" and len(rang) > 1 and rang[1]["i"] == p["i"]:
            absorbe, l, p = p, float(p["m"]["l"]), rang[1]
        k = (p["i"], p["k"])
        if bon(p) and k not in out:
            out[k] = (b, float(p["m"]["l"]) + l)
            if absorbe is not None:
                out[absorbe["i"], absorbe["k"]] = None
    return out


# ----------------------------------------------------------------------------
# Angle de transition : pièce pleine entre deux linéaires, à tout angle rentrant ou sortant
# ----------------------------------------------------------------------------
ANGLES = [("transition", u"De transition : pièce pleine, à tout angle"), ("meuble", u"Meuble de rangement (angles droits rentrants)")]
SORTANTS = [("vif", u"À arête vive"), ("coupe", u"En pan coupé"), ("arrondi", u"Arrondi")]
VIF_MAX = math.radians(100.0)      # au-delà, une arête vive ferait une pointe : pan coupé
_SAILLIES = {}


def saillie(r):
    """Ce que la prise de main dépasse de la face des meubles, mesuré sur un meuble à porte et un meuble à tiroirs."""
    if r["facade"] == ORIGINE:
        return 0.045                       # poignées des meubles de la bibliothèque
    k = (r["facade"], r["prise"])
    if k not in _SAILLIES:
        q = dict(r, prof=0.6, H=0.9, hp=0.1)
        _SAILLIES[k] = max(0.0, max(-0.6 - module_bas(0.6, q, d).boite_hors_tout()[0][1] for d in ("portes", "tiroirs")))
    return _SAILLIES[k]


def forme_sortant(r, a):
    """Forme retenue pour un angle sortant de virage a."""
    if abs(a) < gdl_cuisine_plan.SEUIL:
        return "vif"
    return "coupe" if r["sortant"] == "vif" and a > VIF_MAX else r["sortant"]


def rayon_sortant(r, a, p):
    """Rayon de l'arrondi, ou du cercle dont le pan coupé est la corde ; la profondeur p des meubles au plus."""
    if r["sortant"] == "vif":              # pan coupé à la place d'une pointe : d'une façade à l'autre
        return p
    return p if p - min(p, r["arr_R"]) < 0.03 else min(p, r["arr_R"])


def chemin_angle(r, a, r_in, r_out, p, forme=None):
    """Tracé de la face d'un angle de transition, du linéaire entrant au sortant. Rend q -> [(x, y)] : ce tracé ramené
    à la profondeur q (p : la face), à nombre de points constant. Repère : le sommet à l'origine, le mur sortant vers
    +X, la pièce vers -Y. a : virage, positif à gauche (angle sortant)."""
    t = abs(a) / 2.0
    di, ni = (math.cos(a), -math.sin(a)), (-math.sin(a), -math.cos(a))
    A = lambda s, q: (-s * di[0] + q * ni[0], -s * di[1] + q * ni[1])
    B = lambda s, q: (s, -q)
    k = math.tan(t)
    if a < 0:
        a0, b0 = r_in - p * k > 0.002, r_out - p * k > 0.002
        return lambda q: ([A(r_in, q)] if a0 else []) + [A(q * k, q)] + ([B(r_out, q)] if b0 else [])
    forme = forme or forme_sortant(r, a)
    if forme == "vif":
        return lambda q: [A(r_in, q), A(-q * k, q), B(r_out, q)]
    R = rayon_sortant(r, a, p)
    droit = (p - R) * k + min(r_in, r_out) > 0.002       # façade droite de part et d'autre
    if not droit and max(r_in, r_out) > 0.002:             # d'un seul côté : le même tracé, un peu plus serré de l'autre
        R, droit = p - 0.004 / k, True
    cx, cy = -(p - R) * k, -(p - R)
    if forme == "coupe":
        def points(q):
            if droit:
                s = (p - R) * k - (p - q) * math.tan(t / 2.0)
                m = [A(-s, q), B(-s, q)]
            else:                          # le pan va d'un linéaire à l'autre : il s'arrête au bord de leurs meubles
                s = p - (p - q) / math.cos(t)
                m = [A(0.0, s), B(0.0, s)]
            m.insert(1, ((m[0][0] + m[1][0]) / 2.0, (m[0][1] + m[1][1]) / 2.0))
            if droit:
                return [A(r_in, q)] + m + [B(r_out, q)]
            return m
    else:
        n = max(4, 2 * int(math.ceil(a / math.radians(8.0))))
        d0 = math.atan2(ni[1], ni[0])

        def points(q):
            m = [(cx + (R - p + q) * math.cos(d0 + a * i / n), cy + (R - p + q) * math.sin(d0 + a * i / n)) for i in range(n + 1)]
            return [A(r_in, q)] + m + [B(r_out, q)] if droit else m
    return points


def _place_angle(chemin, p):
    """place(u, w) le long d'un tracé d'angle, longueur développée et abscisses de ses sommets, sur la face vue."""
    F = chemin(p)
    U = [0.0]
    for a, b in zip(F, F[1:]):
        U.append(U[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

    def place(u, w):
        i = 0
        while i < len(U) - 2 and u > U[i + 1]:
            i += 1
        k = (u - U[i]) / (U[i + 1] - U[i])
        Q = chemin(p - w)
        return Q[i][0] + (Q[i + 1][0] - Q[i][0]) * k, Q[i][1] + (Q[i + 1][1] - Q[i][1]) * k
    return place, U


def _bandeau(lot, place, U, u0, u1, w0, w1, z0, z1, matiere, piece, motif=None):
    """Pièce qui suit le tracé d'un angle de u0 à u1, entre les profondeurs w0 et w1. motif : relief de la face vue."""
    if u1 - u0 < 0.002 or z1 - z0 < 0.002:
        return
    if motif is None:
        profil = [(u, 0.0) for u in [u0] + [u for u in U if u0 + 1e-4 < u < u1 - 1e-4] + [u1]]
    else:                                   # le relief repart à chaque arête : elle reste nette
        profil, bornes = [], [u0] + [u for u in U if u0 + 0.02 < u < u1 - 0.02] + [u1]
        if len(bornes) > 4:                 # façade cintrée : un seul relief, déroulé
            bornes = [u0, u1]
        for a, b in zip(bornes, bornes[1:]):
            m = [(a + u, w) for u, w in motif(b - a)]
            profil += m[1:] if profil else m
    S, F = f_profil([(u, w0 + w) for u, w in profil], z1 - z0, w1)
    lot.ajoute(([place(u, w) + (z0 + v,) for u, v, w in S], F), matiere, piece)


def _masse(lot, bord, z0, z1, matiere, piece):
    """Prisme plein entre le sommet du mur (l'origine) et un bord d'un nombre pair de côtés, en quadrilatères."""
    P = [(0.0, 0.0)] + bord
    n = len(P)
    S = [(x, y, z) for z in (z0, z1) for x, y in P]
    F = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    for i in range(1, n - 1, 2):
        F += [(0, i + 2, i + 1, i), (n, n + i, n + i + 1, n + i + 2)]
    lot.ajoute((S, F), matiere, piece)


def coin_transition(r, coin, decoupe=None, haut=False):
    """Pièce pleine à un sommet du tracé : fileurs d'un angle rentrant, panneau d'habillage d'un angle sortant. coin : un
    des coins de gdl_cuisine_plan.placements. decoupe : celle des deux meubles voisins quand c'est la même, pour que les
    joints et les gorges filent d'un linéaire à l'autre."""
    lot = Lot()
    a = gdl_cuisine_plan.virage(coin["d_in"], coin["d_out"])
    p = r["ph"] if haut else r["prof"]
    chemin = chemin_angle(r, a, coin["r_in"], coin["r_out"], p)
    if len(chemin(p)) < 2:                  # angle rentrant sans fileur : les façades se touchent
        return lot
    place, U = _place_angle(chemin, p)
    L, j = U[-1], JEU / 2.0
    if L < 0.006:
        return lot
    rf = _en_haut(r) if haut else r
    retrait = rf.get("retrait", 0.0)
    wc = retrait + E + VIDE
    z0, z1 = (0.0, r["hh"]) if haut else (r["hp"], r["H"])
    # corps
    bord = chemin(p - wc)
    k = math.tan(abs(a) / 2.0)
    if a < 0:
        mur = lambda s, sortant: (s, 0.0) if sortant else (-s * math.cos(a), s * math.sin(a))
        bord = [mur(coin["r_in"], False)] + (bord if len(bord) == 3 else [bord[0]]) + [mur(coin["r_out"], True)]
        if len(bord) == 5:
            _masse(lot, bord, z0, z1, "caisson", "caisson")
    elif (len(bord) - 1) % 2 == 0:
        if coin["r_in"] > 1e-4 or coin["r_out"] > 1e-4:      # le jeu repris le long du mur
            bord = [(-coin["r_in"] * math.cos(a), coin["r_in"] * math.sin(a))] + bord + [(coin["r_out"], 0.0)]
        _masse(lot, bord, z0, z1, "caisson", "caisson")
    # façade, joint et prise de main comme les voisins
    sous = SOUS if haut and rf["prise"] == "aucune" else 0.0
    rangs = [("porte", -sous, r["hh"])] if haut else _rangs(decoupe if decoupe in PARTS else "portes", r)
    motif = {"cannelee": profil_cannele, "tasseaux": profil_tasseaux}.get(rf["facade"])
    m = rf.get("mont", 0.0) if L > 0.06 else 0.0
    if m:
        for u0, u1 in ((0.0, m), (L - m, L)):
            _bandeau(lot, place, U, u0, u1, 0.0, retrait + E, z0 - sous, z1, "facade", "montant")
    else:
        m = 0.0
    fin = L > 0.03                          # assez large pour des joints
    for _genre, a0, a1 in rangs:
        u0, u1 = m + (j if fin else 0.0), L - m - (j if fin else 0.0)
        _bandeau(lot, place, U, u0, u1, retrait, retrait + E, a0 + j, a1 - j, "facade", "facade", motif)
        if rf["prise"] == "levre":
            v = a0 + j if haut else a1 - j - LEVRE
            _bandeau(lot, place, U, u0, u1, retrait - max(retrait, 0.012), retrait, v, v + LEVRE, "prise", "prise")
        elif rf["prise"] == "gorge" and not haut:
            _bandeau(lot, place, U, 0.0, L, wc - 0.001, wc, a1, a1 + GORGE, "gorge", "gorge")
    if not haut and r["hp"] > 0.005:
        _bandeau(lot, place, U, 0.0, L, r["rp"], r["rp"] + PLINTHE, 0.0, r["hp"], "plinthe", "plinthe")
    return lot


def plan_angle(r, coin):
    """Plan d'un angle de transition, dans le repère du tracé : (contour, [((x, y), longueur)] des cotes à écrire)."""
    a = gdl_cuisine_plan.virage(coin["d_in"], coin["d_out"])
    p, d, o = r["prof"], coin["d_out"], coin["o"]
    chemin = chemin_angle(r, a, coin["r_in"], coin["r_out"], p)
    F = chemin(p)
    if len(F) < 2:
        return [], []
    mur = [(-coin["r_in"] * math.cos(a), coin["r_in"] * math.sin(a))], [(coin["r_out"], 0.0)]
    T = lambda q: (o[0] + d[0] * q[0] - d[1] * q[1], o[1] + d[1] * q[0] + d[0] * q[1])
    cotes = []
    bouts = [(F[i], F[i + 1]) for i in range(len(F) - 1)]
    if len(F) > 5:                          # arrondi : une seule cote, développée
        cotes.append((T(chemin(p * 0.6)[len(F) // 2]), sum(math.hypot(b[0] - a_[0], b[1] - a_[1]) for a_, b in bouts)))
    else:
        for i, (a_, b) in enumerate(bouts):
            l = math.hypot(b[0] - a_[0], b[1] - a_[1])
            if l > 0.02:
                m = ((a_[0] + b[0]) / 2.0, (a_[1] + b[1]) / 2.0)
                u = ((b[0] - a_[0]) / l, (b[1] - a_[1]) / l)
                e = -0.12 if a < 0 else 0.13           # angle rentrant : dans la pièce, où les cotes s'écartent ; sortant : devant
                cotes.append((T((m[0] + u[1] * e, m[1] - u[0] * e)), l))
    return [T(q) for q in [(0.0, 0.0)] + mur[0] + F + mur[1]], cotes


def decoupe_voisine(r, disp, coin):
    """Découpe commune aux deux meubles qui touchent un coin ; sinon une seule façade sur la hauteur."""
    def de(t, k):
        t = [m for m in t if m["type"] != "fileuse"]
        if not t:
            return None
        m = t[k]
        return {"lave_vaisselle": "integre", "evier": m.get("decoupe") or "portes"}.get(m["type"], m.get("decoupe") or r["decoupe"])
    a, b = de(disp["troncons"][coin["i"]], -1), de(disp["troncons"][coin["j"]], 0)
    return a if a == b or b is None else (b if a is None else None)


def coin_a_hauts(C, disp, coin):
    """Vrai si un meuble haut touche le coin de chaque côté : l'angle de transition se prolonge alors en haut."""
    for t, k in ((disp["troncons"][coin["i"]], -1), (disp["troncons"][coin["j"]], 0)):
        t = [m for m in t if m["type"] != "fileuse"]
        if t and (t[k]["type"] in C.GRAND or (t[k].get("haut") or C.HAUT_DEFAUT.get(t[k]["type"], "haut")) != "haut"):
            return False
    return True


def plan_a_l_angle(r, coin):
    """Ce que le contour du plan de travail fait au sommet d'un angle sortant : ("arrondi", rayon), ("coupe", longueur
    ôtée de chaque côté) ou None."""
    a = gdl_cuisine_plan.virage(coin["d_in"], coin["d_out"])
    if coin["nature"] != "saillant" or coin["m"].get("type") != "transition":
        return None
    forme = forme_sortant(r, a)
    if forme == "vif":
        return None
    R, t = rayon_sortant(r, a, r["prof"]), a / 2.0
    if forme == "arrondi":
        return forme, R + r["deb"]
    return forme, (R + r["deb"] / math.cos(t)) * math.tan(t)


def _couper(contour, coupes, rayons):
    """Contour dont les sommets donnés sont remplacés par un pan coupé, et les rayons aux rangs qui en résultent."""
    out, rang, N = [], {}, len(contour)
    for i, b in enumerate(contour):
        rang[i] = len(out)
        if i not in coupes:
            out.append(b)
            continue
        for a in (contour[i - 1], contour[(i + 1) % N]):
            l = math.hypot(a[0] - b[0], a[1] - b[1])
            k = min(coupes[i], l - 1e-3) / l
            out.append((b[0] + (a[0] - b[0]) * k, b[1] + (a[1] - b[1]) * k))
    return out, dict((rang[i], R) for i, R in rayons.items())


# ----------------------------------------------------------------------------
# Contours arrondis
# ----------------------------------------------------------------------------
def arrondi_au_sommet(a, b, c, rayon):
    """Congé au sommet b : (point sur ab, point sur bc, centre, rayon), rayon réduit à la place disponible."""
    u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
    lu, lv = math.hypot(*u), math.hypot(*v)
    if lu < 1e-9 or lv < 1e-9 or rayon < 1e-6:
        return None
    u, v = (u[0] / lu, u[1] / lu), (v[0] / lv, v[1] / lv)
    demi = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))) / 2.0
    if demi > math.pi / 2.0 - 1e-3 or demi < 1e-3:
        return None
    t = rayon / math.tan(demi)
    k = min(1.0, (min(lu, lv) - 1e-4) / t)
    rayon, t = rayon * k, t * k
    m = (u[0] + v[0], u[1] + v[1])
    lm = math.hypot(*m)
    d = rayon / math.sin(demi)
    return ((b[0] + u[0] * t, b[1] + u[1] * t), (b[0] + v[0] * t, b[1] + v[1] * t),
            (b[0] + m[0] / lm * d, b[1] + m[1] / lm * d), rayon)


def arrondir(contour, rayons, n=12):
    """Contour dont les sommets donnés ({rang: rayon}) sont remplacés par des arcs de n segments."""
    out, N = [], len(contour)
    for i, b in enumerate(contour):
        c = arrondi_au_sommet(contour[i - 1], b, contour[(i + 1) % N], rayons.get(i, 0.0))
        if c is None:
            out.append(b)
            continue
        p, q, o, R = c
        a0 = math.atan2(p[1] - o[1], p[0] - o[0])
        d = math.atan2(q[1] - o[1], q[0] - o[0]) - a0
        d = (d + math.pi) % (2.0 * math.pi) - math.pi
        out += [(o[0] + R * math.cos(a0 + d * j / n), o[1] + R * math.sin(a0 + d * j / n)) for j in range(n + 1)]
    return out


def credence_arrondie(contour, h, rayon, bouts, n=10):
    """Crédence dont l'angle supérieur est arrondi à ses bouts libres. contour : bande au pied du mur (C.bande)."""
    nc = len(contour) // 2
    dos, face = list(contour[:nc]), list(reversed(contour[nc:]))
    seg = lambda P, i, j: math.hypot(P[j][0] - P[i][0], P[j][1] - P[i][1])
    R = min(rayon, h - 0.005)
    for b in bouts:
        i, j = (0, 1) if b == "debut" else (-1, -2)
        R = min(R, (min(seg(dos, i, j), seg(face, i, j)) - 0.005) / (2.0 if len(dos) == 2 and len(bouts) > 1 else 1.0))
    dessus = [h] * nc
    for b in bouts:
        i, j = (0, 1) if b == "debut" else (-1, -2)
        pas = [R * (1.0 - math.cos(math.pi * k / (2.0 * n))) for k in range(n + 1)]
        col = []
        for t in pas:
            f = lambda P: tuple(P[i][q] + (P[j][q] - P[i][q]) * t / seg(P, i, j) for q in (0, 1))
            col.append((f(dos), f(face), h - R + math.sqrt(max(0.0, R * R - (R - t) ** 2))))
        if b == "debut":
            dos, face, dessus = [c[0] for c in col] + dos[1:], [c[1] for c in col] + face[1:], [c[2] for c in col] + dessus[1:]
        else:
            col.reverse()
            dos, face, dessus = dos[:-1] + [c[0] for c in col], face[:-1] + [c[1] for c in col], dessus[:-1] + [c[2] for c in col]
    m = len(dos)
    S = [p + (0.0,) for p in dos] + [p + (0.0,) for p in face] + [p + (z,) for p, z in zip(dos, dessus)] + [p + (z,) for p, z in zip(face, dessus)]
    F = [(0, m, 3 * m, 2 * m), (m - 1, 3 * m - 1, 4 * m - 1, 2 * m - 1)]
    for i in range(m - 1):
        F += [(i, i + 1, m + i + 1, m + i), (2 * m + i, 3 * m + i, 3 * m + i + 1, 2 * m + i + 1),
              (i, 2 * m + i, 2 * m + i + 1, i + 1), (m + i, m + i + 1, 3 * m + i + 1, 3 * m + i)]
    lot = Lot()
    lot.ajoute((S, F), "credence", "credence")
    return lot


# ----------------------------------------------------------------------------
# Îlot : dos habillé et flancs. Plan de travail : contour, jambages, joues
# ----------------------------------------------------------------------------
DOS = [("facade", u"Comme les façades"), ("lisse", u"Panneau lisse"), ("plan", u"Matière du plan de travail"),
       ("meubles", u"Meubles des deux côtés")]
BOUTS = [("aucun", u"Aucun"), ("debut", u"Au début du tracé"), ("fin", u"À la fin du tracé"), ("deux", u"Aux deux bouts")]


def est_ilot(v, pts):
    """Un îlot se dessine sur une ligne droite, avec des façades dessinées."""
    return bool(v.get("ilot")) and (v.get("facades") or ORIGINE) != ORIGINE and len(pts) == 2


def est_libre(v):
    """Un îlot d'après une courbe quelconque (cuisine_ilot)."""
    return bool(v.get("contour"))


def epaisseur_dos(r):
    """Ce que le dos d'un îlot ajoute derrière le tracé."""
    if r["dos"] == "meubles":
        return r["pd"]
    return r["ep"] if r["dos"] == "plan" else E


def dos_ilot(l, r, arrondi=None):
    """Dos d'un îlot derrière un meuble de largeur l, dans le repère du meuble (le dos est vers +Y).
    arrondi : bout arrondi du meuble ("debut", "fin"), repris par les meubles du dos."""
    s = Lot()
    if r["dos"] == "meubles" and arrondi:
        s = module_bout(l, dict(r, prof=r["pd"]), "debut" if arrondi == "fin" else "fin")
    elif r["dos"] == "meubles":
        s = module_bas(l, dict(r, prof=r["pd"]), "portes" if r["decoupe"] == "niche" else None)
    elif r["dos"] == "plan":
        s.boite(0.0, l, -r["ep"], 0.0, 0.0, r["H"], "plan", "dos")
    else:
        rd = dict(r, prise="aucune", prof=E)
        if r["dos"] == "lisse":
            rd.update({"facade": "lisse", "retrait": 0.0, "mont": 0.0})
        xa, xb, yf = _montants(s, l, rd["hp"], rd["H"], -E - rd["retrait"], rd)
        facade(s, xa, xb, rd["hp"], rd["H"], yf, rd)
        _plinthe(s, 0.0, l, rd)
    # demi-tour : ce qui regardait la pièce regarde l'arrière
    out = Lot().verse(s, 2, dx=l)
    out.morceaux = [(S, F, mat, "dos") for S, F, mat, _p in out.morceaux]
    return out


def flanc(r, haute=False):
    """Flanc d'un îlot, sur toute sa profondeur (x de 0 à JOUE)."""
    lot = joue(r, haute)
    lot.boite(0.0, JOUE, 0.0, epaisseur_dos(r), 0.0, r["H"], "facade", "joue")
    return lot


def jambage(r, bout, y0, y1):
    """Retombée du plan de travail jusqu'au sol, coupée d'onglet avec lui. Repère posé au bout du tracé :
    la retombée est avant x = 0 au début, après à la fin ; de y0 à y1 en profondeur."""
    H, ep = r["H"], r["ep"]
    if bout == "debut":
        section = [(0.0, -ep), (0.0, 0.0), (H, 0.0), (H + ep, -ep)]        # (z, x)
    else:
        section = [(0.0, 0.0), (0.0, ep), (H + ep, ep), (H, 0.0)]
    lot = Lot()
    lot.ajoute(prisme(1, section, [(0, 1, 2, 3)], y0, y1), "plan", "jambage")
    return lot


def repere_plan(pts, branche=None):
    """Repère de l'image du plan de travail : (origine du tracé, direction de son plus long segment, ou de la branche
    donnée)."""
    a, b = pts[branche:branche + 2] if branche is not None else max(zip(pts, pts[1:]), key=lambda q: round(math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]), 6))
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    return (pts[0][0], pts[0][1]), ((b[0] - a[0]) / l, (b[1] - a[1]) / l)


def fil_du_plan(p, n, repere, dessus, courbe=False, retombee=None):
    """Place d'un point du plan de travail sur son image, en mètres : (en travers du fil, le long du fil). Le fil suit le
    plus long mur ; l'image se plie sur les chants, où le fil suit l'arête, et descend dans une retombée. n : normale
    sortante de la face ; dessus : altitude du dessus ; courbe : chant arrondi ; retombee : (direction sortante, abscisse
    de sa face vue sur cette direction)."""
    (ox, oy), (dx, dy) = repere
    x, y = p[0] - ox, p[1] - oy
    chute = dessus - p[2]
    if retombee:
        (sx, sy), bord = retombee
        e = bord - (x * sx + y * sy)
        x, y = x + sx * (e + chute), y + sy * (e + chute)
        if abs(n[2]) < 0.7 and abs(n[0] * sx + n[1] * sy) < 0.7:       # chant de la retombée
            x, y = x + n[0] * e, y + n[1] * e
    elif abs(n[2]) < 0.7:
        l = math.hypot(n[0], n[1])
        nx, ny = n[0] / l, n[1] / l
        tx, ty = -ny, nx
        if courbe:                          # chant qui tourne : l'axe le plus proche, sans rupture d'une facette à l'autre
            tx, ty = (dx, dy) if abs(tx * dx + ty * dy) > 0.7 else (-dy, dx)
        c = tx * dx + ty * dy
        if c < -1e-6 or (abs(c) <= 1e-6 and tx * -dy + ty * dx < 0):
            tx, ty = -tx, -ty
        sens = 1.0 if nx * -ty + ny * tx > 0 else -1.0
        return -x * ty + y * tx + sens * chute, x * tx + y * ty
    return -x * dy + y * dx, x * dx + y * dy


def plaquer_plan(S, F, repere, dessus, bois, retombee=None):
    """Morceau du plan de travail, sommets séparés face par face, avec ses coordonnées d'image. bois : le fil de l'image est
    vertical ; les bandes du travertin y sont horizontales."""
    S2, F2, UV = [], [], []
    for f in F:
        P = [S[i] for i in f]
        n = gdl_fil._normale(P)
        large = max(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(P, P[1:] + P[:1]))
        F2.append(tuple(range(len(S2), len(S2) + len(P))))
        S2 += P
        for p in P:
            t, l = fil_du_plan(p, n, repere, dessus, large < 0.08, retombee)
            UV.append((t, l) if bois else (l, t))
    return S2, F2, UV


JOINT_MINI = math.radians(5.0)     # sous cet angle, un plan en bois passe d'un mur à l'autre sans joint


def _joint(pts, i, haut, rayons):
    """Coupe d'onglet d'un contour de plan au sommet i du tracé : (rang côté mur, rang côté pièce, point côté pièce,
    sommet coupé), ou None. Un arrondi ou un pan coupé est partagé en son milieu."""
    v = pts[i]
    w = [k for k, p in enumerate(haut) if math.hypot(p[0] - v[0], p[1] - v[1]) < 1e-6]
    da, db = [((q[0] - p[0]), (q[1] - p[1])) for p, q in ((pts[i - 1], v), (v, pts[i + 1]))]
    da, db = [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in (da, db)]
    if not w or math.acos(max(-1.0, min(1.0, da[0] * db[0] + da[1] * db[1]))) < JOINT_MINI:
        return None
    w = w[0]
    bx, by = da[1] + db[1], -da[0] - db[0]          # bissectrice, côté pièce
    l = math.hypot(bx, by)
    if l < 1e-3:
        return None
    bx, by = bx / l, by / l
    N, best = len(haut), None
    for k in range(N):
        a, b = haut[k], haut[(k + 1) % N]
        if w in (k, (k + 1) % N):
            continue
        ea, eb = [(p[0] - v[0]) * by - (p[1] - v[1]) * bx for p in (a, b)]
        ta, tb = [(p[0] - v[0]) * bx + (p[1] - v[1]) * by for p in (a, b)]
        if abs(ea) < 1e-6:
            c = (ta, k, True)
        elif abs(eb) < 1e-6 or ea * eb > 0:
            continue
        else:
            c = (ta + (tb - ta) * ea / (ea - eb), k, False)
        if c[0] > 1e-6 and (best is None or c[0] < best[0]):
            best = c
    if best is None:
        return None
    t, k, sommet = best
    m = (v[0] + bx * t, v[1] + by * t)
    if sommet:
        c = arrondi_au_sommet(haut[k - 1], haut[k], haut[(k + 1) % N], rayons.get(k, 0.0))
        if c:
            p, q, o, R = c
            x, y = (p[0] + q[0]) / 2.0 - o[0], (p[1] + q[1]) / 2.0 - o[1]
            l = math.hypot(x, y)
            m = (o[0] + x / l * R, o[1] + y / l * R)
    return w, k, m, sommet


def _demi_arrondi(voisin, sommet, m, arc):
    """Sommet et rayon qui donnent la moitié d'un arrondi, du côté du voisin."""
    p, q, o, R = arc
    e = p if (p[0] - voisin[0]) ** 2 + (p[1] - voisin[1]) ** 2 < (q[0] - voisin[0]) ** 2 + (q[1] - voisin[1]) ** 2 else q
    a = math.acos(max(-1.0, min(1.0, ((e[0] - o[0]) * (m[0] - o[0]) + (e[1] - o[1]) * (m[1] - o[1])) / R / R)))
    l = math.hypot(sommet[0] - e[0], sommet[1] - e[1])
    k = R * math.tan(a / 2.0) / l
    return (e[0] + (sommet[0] - e[0]) * k, e[1] + (sommet[1] - e[1]) * k), R


def _coupe_trou(v, m, trou):
    """La coupe d'onglet v-m traverse-t-elle ce trou ?"""
    cote = lambda a, b, p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return any(cote(v, m, a) * cote(v, m, b) <= 0 and cote(a, b, v) * cote(a, b, m) <= 0 for a, b in zip(trou, trou[1:] + trou[:1]))


def dans(p, contour):
    """Point dans un contour fermé."""
    ok = False
    for a, b in zip(contour, contour[1:] + contour[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]):
            ok = not ok
    return ok


def branches_plan(pts, plan, trous=()):
    """Plan de travail en bois coupé d'onglet à chaque angle du tracé, pour que le fil suive chaque mur. plan : (dessus,
    dessous, rayons) de plan_de_travail ; trous : contours des découpes. Rend [(dessus, dessous, rayons, rangs des trous,
    rang du segment suivi)]. Une coupe qui traverserait une découpe n'est pas faite."""
    morceaux = [plan]
    for i in range(1, len(pts) - 1):
        suite = []
        for haut, bas, rayons in morceaux:
            j = _joint(pts, i, haut, rayons)
            if j is None or any(_coupe_trou(pts[i], j[2], list(t)) for t in trous):
                suite.append((haut, bas, rayons))
                continue
            w, k, m, sommet = j
            N = len(haut)
            arc = arrondi_au_sommet(haut[k - 1], haut[k], haut[(k + 1) % N], rayons.get(k, 0.0)) if sommet else None
            for debut, fin, apres in ((w, k, True), (k, w, False)):     # du mur à la pièce, puis de la pièce au mur
                rangs = [debut]
                while rangs[-1] != fin:
                    rangs.append((rangs[-1] + 1) % N)
                if not apres and not sommet:
                    rangs = rangs[1:]                       # le milieu d'un pan coupé remplace le sommet d'avant
                elif sommet:
                    rangs.remove(k)
                h, b = [haut[q] for q in rangs], [bas[q] for q in rangs]
                R = dict((x, rayons[q]) for x, q in enumerate(rangs) if q in rayons)
                ajout = [(m, 0.0)]
                if arc:
                    ajout.append(_demi_arrondi(h[-1] if apres else h[0], haut[k], m, arc))
                if apres:
                    ajout.reverse()
                    R.update((len(h) + x, q[1]) for x, q in enumerate(ajout) if q[1])
                    h, b = h + [q[0] for q in ajout], b + [q[0] for q in ajout]
                else:
                    R = dict((x + len(ajout), q) for x, q in R.items())
                    R.update((x, q[1]) for x, q in enumerate(ajout) if q[1])
                    h, b = [q[0] for q in ajout] + h, [q[0] for q in ajout] + b
                suite.append((h, b, R))
        morceaux = suite
    out = []
    for haut, bas, rayons in morceaux:
        long = []
        for s, (a, b) in enumerate(zip(pts, pts[1:])):
            l = math.hypot(b[0] - a[0], b[1] - a[1])
            dx, dy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
            for p, q in zip(haut, haut[1:] + haut[:1]):     # le côté du contour qui longe ce mur
                u0, u1 = [(x[0] - a[0]) * dx + (x[1] - a[1]) * dy for x in (p, q)]
                if all(abs((x[0] - a[0]) * dy - (x[1] - a[1]) * dx) < 1e-6 for x in (p, q)) and min(u1, l) - max(u0, 0.0) > 1e-6:
                    long.append((min(u1, l) - max(u0, 0.0), -s))
        contour = arrondir(haut, rayons)
        rangs = [n for n, t in enumerate(trous)
                 if len(morceaux) == 1 or dans((sum(p[0] for p in t) / len(t), sum(p[1] for p in t) / len(t)), contour)]
        out.append((haut, bas, rayons, rangs, -max(long)[1] if long else None))
    return out


def _decale(p, d, k):
    return (p[0] + d[0] * k, p[1] + d[1] * k)


def plan_de_travail(C, pts, disp, r):
    """Ce qui couvre et ferme le linéaire. C : gdl_cuisine_plan.
    Rend (plans, lots, credences) : plans [(contour du dessus, contour du dessous, {sommet: rayon})], lots
    [(Lot, origine, direction)] (joues, flancs, dos d'îlot, jambages), credences [(contour, bouts à arrondir)]."""
    segs = C.segments(pts)
    total = sum(s[2] for s in segs)
    mods, coins = C.placements(pts, disp, r["prof"], r["angle"])
    grands = [(p["s0"], p["s1"]) for p in mods if p["m"]["type"] in C.GRAND]
    ilot = r["ilot"] and len(pts) == 2
    ouvert = not C.ferme(pts)
    intervalles = C.intervalles_plan(pts, disp, r["prof"], r["angle"])
    bouts = (("debut", 0.0, pts[0], segs[0][3]), ("fin", total, pts[-1], segs[-1][3]))
    haute = dict((b, any(abs((x if b == "debut" else y) - s) < 1e-6 for x, y in grands)) for b, s, _p, _d in bouts)
    retombe = dict((b, ouvert and r["jambage"] in (b, "deux") and not haute[b] and bool(intervalles)) for b, _s, _p, _d in bouts)
    ronds = bouts_arrondis(C, pts, mods, r)
    rond = dict((x[0], x[1]) for x in ronds.values() if x)
    bord = dict((b, ouvert and not retombe[b] and b not in rond and (ilot or r["joues"] in (b, "deux"))) for b, _s, _p, _d in bouts)
    yb = epaisseur_dos(r) + max(r["assises"], r["deb"]) if ilot else 0.0
    lots = []
    if ilot:
        for p in mods:
            a = ronds.get((p["i"], p["k"]), False)
            if a is not None:
                lots.append((dos_ilot(a[1], r, a[0]) if a and r["dos"] == "meubles" else dos_ilot(float(p["m"]["l"]), r), p["o"], p["d"]))
            elif r["dos"] != "meubles":
                lots.append((dos_ilot(float(p["m"]["l"]), r), p["o"], p["d"]))
    for b, _s, pt, d in bouts:
        if bord[b]:
            o = _decale(pt, d, -JOUE if b == "debut" else 0.0)
            lot = flanc(r, haute[b]) if ilot else joue(r, haute[b])
            lots.append((teinter(lot, "colonnes") if haute[b] else lot, o, d))
        elif retombe[b]:
            lot = jambage(r, b, -(r["prof"] + r["deb"]), yb)
            branche = (0 if b == "debut" else len(pts) - 2) if r["plan_bois"] else None
            (ox, oy), (dx, dy) = repere_plan(pts, branche)          # l'image du plan, dans le repère de la retombée
            sens = -1.0 if b == "debut" else 1.0
            x, y = ox - pt[0], oy - pt[1]
            o = (x * d[0] + y * d[1], y * d[0] - x * d[1])
            lot.fil = ((o, (dx * d[0] + dy * d[1], dy * d[0] - dx * d[1])), r["H"] + r["ep"], ((sens, 0.0), r["ep"] - sens * o[0]))
            lots.append((lot, pt, d))
    plans, credences = [], []
    for s0, s1 in intervalles:
        haut = C.bande(pts, s0, s1, r["prof"] + r["deb"])
        nc = len(haut) // 2
        if ilot:
            n = C.droite(segs[0][3])
            haut[0], haut[nc - 1] = _decale(haut[0], n, -yb), _decale(haut[nc - 1], n, -yb)
        bas = list(haut)
        rayons, libres, coupes = {}, [], {}
        for c in coins:             # angle rentrant : le plan suit la façade cintrée
            forme = plan_a_l_angle(r, c)    # angle sortant de transition : le plan suit son pan coupé ou son arrondi
            for i in range(1, nc - 1) if forme else ():
                if math.hypot(haut[i][0] - c["o"][0], haut[i][1] - c["o"][1]) < 1e-6:
                    (rayons if forme[0] == "arrondi" else coupes)[2 * nc - 1 - i] = forme[1]
            R = rayon_coin(r)
            if R and c["nature"] == "angle" and c["m"].get("type") == "angle":
                for i in range(1, nc - 1):
                    if math.hypot(haut[i][0] - c["o"][0], haut[i][1] - c["o"][1]) < 1e-6:
                        rayons[2 * nc - 1 - i] = max(0.02, R - r["deb"])
        for b, s, _p, d in bouts:
            if abs((s0 if b == "debut" else s1) - s) > 1e-6 or not ouvert:
                continue
            libres.append(b)
            sens = -1.0 if b == "debut" else 1.0
            devant, derriere = (2 * nc - 1, 0) if b == "debut" else (nc, nc - 1)
            if b in rond:
                for i in (devant, derriere):
                    haut[i] = bas[i] = _decale(haut[i], d, sens * r["deb"])
                rayons[devant] = rayon_bout(rond[b], r) + r["deb"]
                if ilot and r["dos"] == "meubles":
                    rayons[derriere] = rayon_bout(rond[b], dict(r, prof=r["pd"])) + r["deb"]
            elif r["arr_plan"] > 1e-4 and not retombe[b]:
                large = r["prof"] + r["deb"] + yb
                rayons[devant] = min(r["arr_plan"], large / 2.0 - 0.001 if ilot else large - 0.001)
                if ilot:
                    rayons[derriere] = rayons[devant]
            for i in ((0, -1) if b == "debut" else (nc - 1, nc)):
                if bord[b]:
                    haut[i] = bas[i] = _decale(haut[i], d, sens * (JOUE + r["deb"]))
                elif retombe[b]:
                    haut[i] = _decale(haut[i], d, sens * r["ep"])
        if coupes:
            bas, _r = _couper(bas, coupes, rayons)
            haut, rayons = _couper(haut, coupes, rayons)
        plans.append((haut, bas, rayons))
        if not ilot:
            credences.append((C.bande(pts, s0, s1, min(r["ep"], 0.02) if r["facade"] != ORIGINE else 0.01),
                              libres if r["arr_cred"] > 1e-4 else []))
    return plans, lots, credences


def joue(r, haute=False, ep=JOUE):
    """Panneau d'extrémité jusqu'au sol, dans la teinte des façades : de x = 0 à ep, sous le plan de travail ou sur
    toute la hauteur d'une colonne."""
    lot = Lot()
    lot.boite(0.0, ep, -r["prof"], 0.0, 0.0, r["Hc"] if haute else r["H"], "facade", "joue")
    return lot
