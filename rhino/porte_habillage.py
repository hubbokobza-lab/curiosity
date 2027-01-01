# -*- coding: utf-8 -*-
"""Fenêtre de réglages de la porte : images des types, schémas cotés, plan du sens d'ouverture, passage libre et règles (Python pur, sans Rhino).

Un seuil réglementaire n'est ici que s'il a été lu dans le texte, avec sa source. Textes lus : arrêté du 24 décembre 2015 dans le fac-similé du
Journal officiel du 27 décembre 2015 ; arrêtés du 20 avril 2017 et du 8 décembre 2014 dans des copies préfectorales à jour de septembre 2020.
Aucun des trois ne dit comment mesurer le passage utile : la mesure suivie est celle du guide ministériel sur les établissements existants
(2019), vantail ouvert à 90°, poignée non comprise. Non lus dans une source officielle, donc absents : règlement de sécurité incendie, code du
travail, modifications de l'arrêté de 2015."""
from __future__ import division, print_function, absolute_import
import math
import fenetre_contour as C
import fenetre_mur as M
import gdl_habillage as H
import outils_habillage
import porte_plan as P

_2015 = u"arrêté du 24 décembre 2015, art. %s (version d'origine)"
_2017 = u"arrêté du 20 avril 2017, art. 10"
_2014 = u"arrêté du 8 décembre 2014, art. 10"
# code, libellé, passage du vantail courant, passage en tout (None : pas de seuil), source
LOCAUX = [("", u"Aucune règle affichée", None, None, u""),
          ("logement_entree", u"Logement neuf : porte d'entrée", 0.83, None, _2015 % u"11"),
          ("logement", u"Logement neuf : porte intérieure", 0.77, None, _2015 % u"11"),
          ("communs", u"Immeuble neuf : parties communes", 0.83, None, _2015 % u"8"),
          ("erp", u"Public, neuf : moins de 100 personnes", 0.83, None, _2017),
          ("erp100", u"Public, neuf : 100 personnes ou plus", 0.83, 1.40, _2017),
          ("existant", u"Public, existant : moins de 100 personnes", 0.77, None, _2014),
          ("existant100", u"Public, existant : 100 personnes ou plus", 0.77, 1.20, _2014)]


def cm(x):
    return (u"%.1f" % (100 * x)).replace(u".", u",") + u" cm"


def _phrase(t):
    t = t[:1].upper() + t[1:]
    return t if t.endswith(u".") else t + u"."


def regles(reg, r):
    """[(conforme, phrase, source)] du local choisi ; vide sans règle choisie."""
    q = dict((l[0], l) for l in LOCAUX).get(reg["local"])
    if not q or not q[0]:
        return []
    out = []
    for voulu, lu, quoi in ((q[2], r["passage"]["un"], u"un seul vantail ouvert" if reg["type"] == "double" else u"passage libre"), (q[3], r["passage"]["largeur"], u"toute la porte ouverte")):
        if voulu is not None:
            ok = lu >= voulu - 5e-5
            out.append((ok, u"%s, %s : %s demandés" % (quoi[:1].upper() + quoi[1:], cm(lu), cm(voulu)), q[4]))
    return out


def controle(v):
    """Sous l'aperçu : le passage libre, le sens en toutes lettres, la règle choisie, ce qui a été adapté."""
    reg = P.normaliser(v)
    try:
        r = P.calculer(reg)
    except P.Refus as ex:
        return {"etat": H.IMPOSSIBLE, "titre": u"Porte impossible", "texte": _phrase(u"%s" % ex), "points": [], "jauges": []}
    p, L, points = r["passage"], [_phrase(P.dire_sens(reg))], []
    if reg["type"] == "double":
        L.append(u"Un seul vantail ouvert : %s." % cm(p["un"]))
    L.append(u"Hauteur libre : %s. Trou dans le mur : %s x %s." % (cm(p["hauteur"]), cm(reg["l"]), cm(reg["h"])))
    faux = False
    for ok, t, source in regles(reg, r):
        faux = faux or not ok
        L.append(t + (u" : suffisant." if ok else u" : insuffisant.") + u" Source : %s." % source)
        if not ok:
            points.append({"champ": "vantail", "nature": "faute", "texte": t, "source": source})
    L += [_phrase(t) for t in r["constats"] + r["notes"]]
    return {"etat": H.FAUTE if faux else H.CONSEIL if r["constats"] else H.OK, "titre": u"Passage libre : %s" % cm(p["largeur"]), "texte": u"\n".join(L), "points": points, "jauges": []}


def sans_effet(v):
    """Réglages sans effet sur cette porte : leurs lignes sont repliées."""
    r = P.normaliser(v)
    t, out = r["type"], set()
    vantail, bat = t != "passage", t in P.BATTANTES
    if not bat:
        out |= set(("mouvement", "angle", "ouvre2", "imposte", "lateral", "l_lateral", "place", "retrait", "profondeur", "feuillure", "seuil", "paumelles"))
    if t == "passage":
        out |= set(("main", "ep", "jeu_bas", "decor", "rangs", "colonnes", "repartition", "bloc_vantail", "poignee", "h_poignee", "bloc_poignee", "mat_vantail", "mat_vitrage", "mat_quincaillerie", "plan2d", "usage"))
        if r["guide"]:
            out -= set(("place", "retrait", "profondeur"))
    if t != "double":
        out |= set(("egaux", "semi", "ouvre2"))
    elif r["egaux"]:
        out.add("semi")
    if t != "applique":
        out |= set(("rail", "cache"))
    if t not in P.COULISSANTES:
        out.add("course")
    if t == "galandage":
        out.add("forme")
    if not bat:
        out.add("jeu")
    if r["forme"] == M.COURBE:
        out |= set(("taille", "vantail", "h_vantail"))
    if r["place"] != "libre":
        out.add("retrait")
    if r["lateral"] == "aucun":
        out.add("l_lateral")
    if r["chambranle"] == "aucun":
        out |= set(("ch_largeur", "ch_saillie", "mat_chambranle"))
    d = r["decor"]
    if d != "bloc":
        out.add("bloc_vantail")
    if d in ("plan", "bloc", "persienne"):
        out.add("colonnes")
    if d in ("plan", "bloc"):
        out.add("rangs")
    if d not in ("panneaux", "persienne") or r["rangs"] < 2:
        out.add("repartition")
    if vantail and r["poignee"] != "bloc":
        out.add("bloc_poignee")
    if r["poignee"] == "aucune" and d not in ("mivitre", "panneaux", "persienne"):
        out.add("h_poignee")
    if d not in ("vitre", "mivitre") and not r["imposte"] and r["lateral"] == "aucun":
        out.add("mat_vitrage")
    return out | set(("coul_bati", "coul_vantail", "coul_chambranle", "coul_quincaillerie"))


# ----------------------------------------------------------------------------
# Images des types (case de 66 x 52)
# ----------------------------------------------------------------------------
def croquis(t):
    """Petit plan d'un type : le mur, le vantail, son mouvement."""
    R = outils_habillage.rect
    y0, y1 = 34, 42
    mur = [("f", R(2, y0, 15, y1), "beton", None), ("f", R(51, y0, 64, y1), "beton", None)]

    def quart(x, s, r):
        return ("l", [(x + s * r * math.cos(math.radians(a)), y0 - r * math.sin(math.radians(a))) for a in range(0, 91, 10)], "allee", None)
    if t == "battante":
        return mur + [quart(15, 1, 30), ("l", [(15, y0), (15, 4)], "scene", None)]
    if t == "double":
        return mur + [quart(15, 1, 18), quart(51, -1, 18), ("l", [(15, y0), (15, 16)], "scene", None), ("l", [(51, y0), (51, 16)], "scene", None)]
    fleche = lambda y: [("l", [(20, y), (44, y)], "fil", None), ("l", [(39, y - 4), (44, y), (39, y + 4)], "fil", None)]
    if t == "applique":
        return mur + [("f", R(24, 26, 62, 30), "bois", None)] + fleche(14)
    if t == "galandage":
        return [mur[0], ("f", R(51, y0 - 2, 64, y0), "beton", None), ("f", R(51, y1, 64, y1 + 2), "beton", None), ("f", R(28, 36, 62, 40), "bois", None)] + fleche(20)
    return mur + [("l", [(33, 52), (33, 14)], "fil", None), ("l", [(28, 20), (33, 14), (38, 20)], "fil", None)]


def croquis_decor(d):
    """Petite élévation d'un vantail."""
    R = outils_habillage.rect
    out = [("f", R(20, 2, 46, 50), "bois", None)]
    plein, verre = (lambda *q: ("f", R(*q), "dessus", None)), (lambda *q: ("f", R(*q), "verre", None))
    if d == "panneaux":
        out += [plein(25, 6, 41, 26), plein(25, 31, 41, 45)]
    elif d == "vitre":
        out += [verre(25, 6, 41, 44)]
    elif d == "mivitre":
        out += [verre(25, 6, 41, 27), plein(25, 32, 41, 45)]
    elif d == "persienne":
        out += [("l", [(25, y), (41, y)], "fil", None) for y in range(7, 46, 4)]
    elif d == "bloc":
        out = [("f", R(20, 2, 46, 50), "emprise", None), ("l", [(20, 2), (46, 50)], "fil", None), ("l", [(46, 2), (20, 50)], "fil", None)]
    return out


# ----------------------------------------------------------------------------
# Schémas cotés
# ----------------------------------------------------------------------------
LETTRES = {"vantail": "A", "h_vantail": "B", "semi": "C", "imposte": "D", "l_lateral": "E", "h_poignee": "A", "ep": "B",
           "bati": "A", "ch_largeur": "B", "ch_saillie": "C", "profondeur": "D", "feuillure": "E", "retrait": "F"}
_STYLE = {"vitrage": "verre", "poignee": "metal", "rail": "metal", "paumelle": "metal", "seuil": "metal", "chambranle": "pierre", "vantail": "bois", "panneau": "bois",
          "battement": "bois", "lame": "bois", "petit_bois": "bois"}


def _calcul(v):
    reg = P.normaliser(v)
    try:
        return reg, P.calculer(reg)
    except P.Refus:
        return reg, None


def _face(p):
    """Contour vu de face d'une pièce, ou None."""
    if p["genre"] == "plaque" and p["axe"] == "y":
        return C.points(p["contour"])
    if p["genre"] == "barre":
        R = p["rives"]
        return [(q[0], q[2]) for q in R[0]] + [(q[0], q[2]) for q in reversed(R[2])]
    if p["genre"] == "bloc":
        b = p["boite"]
        return outils_habillage.rect(b[0], b[2], b[3], b[5])
    if p["genre"] == "plaque":
        L = C.points(p["contour"])
        u, w = min(q[0] for q in L), max(q[0] for q in L)
        return outils_habillage.rect(u, p["a0"], w, p["a1"]) if p["axe"] == "z" else outils_habillage.rect(p["a0"], min(q[1] for q in L), p["a1"], max(q[1] for q in L))
    return None


def _vue(p, devant):
    """Vrai si la pièce se voit de la face : ni le chambranle de l'autre côté, ni sa poignée."""
    y = [q[1] for R in p["rives"] for q in R] if p["genre"] == "barre" else [p["a0"], p["a1"]] if p["genre"] == "plaque" and p["axe"] == "y" else [q[1] for q in C.points(p["contour"])] \
        if p["genre"] == "plaque" and p["axe"] == "z" else [0.0]
    return max(y) > devant


def elevation(v, L, H_):
    """La porte vue de la face : on la regarde dans l'axe y, la gauche est donc en +x, et le dessin est retourné."""
    reg, r = _calcul(v)
    if r is None:
        return []
    G = lambda pts: [(-x, z) for x, z in pts]
    formes, milieu = [], -r["profondeur"] / 2 - 0.001
    nu = dict((w["rang"], (w["y0"] + w["y1"]) / 2) for w in r["vantaux"])
    for p in sorted(r["pieces"], key=lambda p: {"bati": 0, "battue": 0, "chambranle": 3, "poignee": 4}.get(p["role"], 1)):
        c = _face(p)
        if c and p["role"] not in ("ebrasement", "battue") and _vue(p, nu.get(p["vantail"], milieu) if p["role"] == "poignee" else milieu if p["role"] == "chambranle" else -9):
            formes.append(("f", G(c[::max(1, len(c) // 80)]), _STYLE.get(p["role"], "dessus"), "vantail" if p["role"] in ("vantail", "panneau", "moulure", "lame", "petit_bois") else p["role"]))
    x0, _z, x1, zh = C.boite(r["baie"])
    formes.append(("l", [(-x1 - 0.35, 0.0), (-x0 + 0.35, 0.0)], "sol", None))
    cotes = []
    for w in r["vantaux"]:
        b = C.boite(w["contour"])
        cotes.append(("semi" if w["rang"] else "vantail", LETTRES["semi" if w["rang"] else "vantail"], (-b[2], 0.0), (-b[0], 0.0), 0, 12))
        if not w["rang"]:
            bord = -C.boite(r["baie"])[2] if not r.get("emprise") else -r["emprise"][1]
            cotes.append(("h_vantail", LETTRES["h_vantail"], (bord, b[1]), (bord, b[3]), -18, 0))
    if not r["vantaux"]:                       # passage libre : les mêmes réglages donnent la largeur et la hauteur entre les bâtis
        p = r["passage"]
        cotes += [("vantail", LETTRES["vantail"], (-p["largeur"] / 2, 0.0), (p["largeur"] / 2, 0.0), 0, 12), ("h_vantail", LETTRES["h_vantail"], (-x1, 0.0), (-x1, p["hauteur"]), -18, 0)]
    if reg["imposte"]:
        cotes.append(("imposte", LETTRES["imposte"], (-x0, zh - reg["bati"] - reg["imposte"]), (-x0, zh - reg["bati"]), 18, 0))
    if reg["lateral"] != "aucun":
        s = 1 if reg["lateral"] in ("gauche", "deux") else -1
        bord = (x1 if s > 0 else x0) - s * reg["bati"]
        cotes.append(("l_lateral", LETTRES["l_lateral"], (-bord, zh), (-bord + s * reg["l_lateral"], zh), 0, -12))
    return outils_habillage.cadrer(formes, cotes, L, H_, 26.0)


def vantail(v, L, H_):
    """Le vantail de service, de face, sa poignée, et son épaisseur à côté."""
    reg, r = _calcul(v)
    if r is None or not r["vantaux"]:
        return []
    w, formes = r["vantaux"][0], []
    b = C.boite(w["contour"])
    for p in r["pieces"]:
        c = _face(p) if p["vantail"] == 0 else None
        if c and p["role"] != "battement":
            formes.append(("f", [(-x, z) for x, z in c[::max(1, len(c) // 80)]], "dessus" if p["role"] == "panneau" else _STYLE.get(p["role"], "dessus"), "vantail" if p["role"] in ("vantail", "panneau", "moulure", "lame", "petit_bois") else p["role"]))
    d = -b[0] + 0.45
    formes += [("f", outils_habillage.rect(d, b[1], d + reg["ep"], b[3]), "bois", "vantail"), ("l", [(-b[2] - 0.3, 0.0), (d + 0.2, 0.0)], "sol", None)]
    cotes = [("h_poignee", LETTRES["h_poignee"], (-b[2], 0.0), (-b[2], reg["h_poignee"]), -16, 0), ("ep", LETTRES["ep"], (d, 0.0), (d + reg["ep"], 0.0), 0, 12)]
    return outils_habillage.cadrer(formes, cotes, L, H_, 30.0)


def _rogner(c, x0, x1):
    """Polygone convexe ou presque, limité à x0 < x < x1."""
    for s, lim in ((1, x0), (-1, x1)):
        out = []
        for m, n in zip(c, c[1:] + c[:1]):
            a, b = s * (m[0] - lim), s * (n[0] - lim)
            if a >= 0:
                out.append(m)
            if a * b < 0:
                out.append((lim, m[1] + (n[1] - m[1]) * a / (a - b)))
        c = out
    return c


def jambage(v, L, H_):
    """Coupe en plan du côté des paumelles : mur, bâti, chambranles, feuillure. La face est en bas, du côté où l'on se tient."""
    reg, r = _calcul(dict(v, angle=0.0, course=0.0, plan2d=False))
    if r is None:
        return []
    q = P.coupe(reg, r, 0.35 if reg["type"] in P.BATTANTES else None)
    X = C.sections(C.points(r["baie"]), 1, 0.35)
    s = 1 if reg["main"] == "gauche" else -1
    bord = X[-1] if s > 0 else X[0]
    large = max(0.14, 0.8 * reg["mur"])
    u0, u1 = sorted((bord - s * (reg["bati"] + 0.5 * large), bord + s * (max(reg["ch_largeur"] if reg["chambranle"] != "aucun" else 0.0, 0.03) + 0.06)))
    G = lambda c: [(-x, -y) for x, y in c]                # vu comme on s'y tient : la gauche à gauche, la face vers soi
    formes = [("f", G(c), "beton", None) for c in [_rogner(c, u0, u1) for c in q["mur"]] if len(c) > 2]
    formes += [("f", G(c), _STYLE.get(n, "dessus"), n) for n, c in [(n, _rogner(c, u0, u1)) for n, _k, c in q["pieces"]] if len(c) > 2]
    t, p, wb = r["retrait"], r["profondeur"], reg["bati"]
    k = lambda x, y: (-x, -y)
    cotes = [("bati", LETTRES["bati"], k(bord, -p), k(bord - s * wb, -p), 0, -26 if reg["chambranle"] in ("deux", "dos") else -12)]
    dedans = u0 if s > 0 else u1
    cotes.append(("profondeur", LETTRES["profondeur"], k(dedans, 0.0), k(dedans, -p), 16 * s, 0))
    if reg["type"] in P.BATTANTES:
        o = r["sens"]
        y = -p + 0.004 if o > 0 else -0.004
        cotes.append(("feuillure", LETTRES["feuillure"], k(bord - s * wb, y), k(bord - s * (wb + reg["feuillure"]), y), 0, -12 if o > 0 else 12))
    for avant in (True, False):
        if reg["chambranle"] in ("deux", "face" if avant else "dos"):
            d, l = P._chambranle(reg, r, avant)
            y = t if avant else t - reg["mur"]
            e = 1 if avant else -1
            cotes.append(("ch_largeur", LETTRES["ch_largeur"], k(bord - s * d, y + e * reg["ch_saillie"]), k(bord + s * l, y + e * reg["ch_saillie"]), 0, 12 * e))
            cotes.append(("ch_saillie", LETTRES["ch_saillie"], k(bord + s * l, y), k(bord + s * l, y + e * reg["ch_saillie"]), -14 * s, 0))
            break
    if reg["place"] == "libre" and t > 1e-4:
        cotes.append(("retrait", LETTRES["retrait"], k(dedans, t), k(dedans, 0.0), 34 * s, 0))
    return outils_habillage.cadrer(formes, cotes, L, H_, 44.0)


def plan(v, L, H_):
    """Plan du sens d'ouverture, vu comme on se tient devant la face : en bas, vous ; la gauche est à gauche.
    Rend (dessin en pixels, [(x, y, texte)])."""
    reg, r = _calcul(dict(v, angle=90.0, course=100.0, ouvre2=True, plan2d=True))
    if r is None:
        return [], [(6.0, 6.0, u"Pas de porte avec ces réglages.")]
    q = P.coupe(reg, r)
    G = lambda c: [(-x, -y) for x, y in c]
    formes = [("f", G(c), "beton", None) for c in q["mur"]]
    formes += [("f", G(c), _STYLE.get(n, "dessus"), n) for n, _k, c in q["pieces"] if n != "poignee"]
    for t in r["traits"]:
        if t[0] == "arc":
            (cx, cy), ray, a, m, b = t[1:]
            u, w, z = [math.atan2(k[1] - cy, k[0] - cx) for k in (a, m, b)]
            d = (z - u + math.pi) % (2 * math.pi) - math.pi
            formes.append(("l", G([(cx + ray * math.cos(u + d * i / 16), cy + ray * math.sin(u + d * i / 16)) for i in range(17)]), "fil", None))
        else:
            formes.append(("l", G([t[1], t[2]]), "fil", None))
    dessin = outils_habillage.cadrer(formes, [], L, H_ - 58.0, 8.0)
    dessin = [(g, [(x, y + 20.0) for x, y in c], s, n) for g, c, s, n in dessin]
    mots = [(6.0, H_ - 34.0, u"LA FACE : vous êtes ici, côté du clic"), (6.0, 2.0, u"L'AUTRE CÔTÉ")]
    if reg["type"] in P.BATTANTES:
        mots.append((6.0, H_ - 18.0, u"Vous la %s, paumelles à %s" % ({"pousse": u"poussez", "tire": u"tirez"}[reg["mouvement"]], reg["main"])))
    elif reg["type"] in P.COULISSANTES:
        mots.append((6.0, H_ - 18.0, u"Le vantail se range à %s" % reg["main"]))
    return dessin, mots


ONGLETS = [(u"Dimensions", "cotes", [("", ["taille", "vantail", "h_vantail", "egaux", "semi", "forme", "usage"]), (u"Vitrages fixes (0 : aucun)", ["imposte", "lateral", "l_lateral"])]),
           (u"Ouverture", "tournant", [("", ["sens", "main", "mouvement", "rail"]), (u"Dans le dessin", ["angle", "ouvre2", "course", "plan2d"])]),
           (u"Vantail", "contour", [("", ["decor", "bloc_vantail", "rangs", "colonnes", "repartition", "ep"]), (u"Poignée", ["poignee", "bloc_poignee", "h_poignee"])]),
           (u"Bâti", "fenetre", [(u"Chambranle", ["chambranle", "ch_largeur", "ch_saillie"]), (u"Bâti (huisserie)", ["bati", "profondeur", "feuillure", "place", "retrait", "ebrasement"]),
                                     (u"Jeux et quincaillerie", ["jeu", "jeu_bas", "seuil", "paumelles", "cache"])]),
           (u"Matières", "aspect", [("", ["mat_vantail", "coul_vantail", "mat_bati", "coul_bati", "mat_chambranle", "coul_chambranle", "mat_vitrage", "mat_quincaillerie", "coul_quincaillerie"])])]
VOLUME = {"vantail": ("vantail", "panneau"), "h_vantail": ("vantail", "panneau"), "chambranle": ("chambranle",), "ch_largeur": ("chambranle",), "ch_saillie": ("chambranle",), "bati": ("bati",), "profondeur": ("bati",),
          "feuillure": ("battue",), "ebrasement": ("ebrasement",), "poignee": ("poignee",), "h_poignee": ("poignee",), "paumelles": ("paumelle",), "seuil": ("seuil",), "cache": ("cache",), "imposte": ("vitrage",),
          "lateral": ("vitrage",), "l_lateral": ("vitrage",)}


def habillage(_fiche=None):
    return {"images": {"nom": "type", "choix": [(t, n, None, croquis(t)) for t, n in P.TYPES], "courant": lambda v: v.get("type")},
            "images_dans": {"decor": [(t, n, None, croquis_decor(t)) for t, n in P.DECORS]},
            "schemas": {u"Dimensions": elevation, u"Vantail": vantail, u"Bâti": jambage}, "lettres": LETTRES, "haut": 220,
            "parties": {"vantail": "vantail", "h_vantail": "vantail", "ep": "vantail", "h_poignee": "poignee", "bati": "bati", "profondeur": "bati", "feuillure": "battue", "ch_largeur": "chambranle", "ch_saillie": "chambranle",
                        "chambranle": "chambranle"},
            "volume": VOLUME, "sans_effet": sans_effet, "controle": controle, "regle": "local", "onglets": ONGLETS,
            "vides": {u"Ouverture": u"Un passage libre n'a pas de vantail : rien ne s'ouvre.", u"Vantail": u"Un passage libre n'a pas de vantail."}}
