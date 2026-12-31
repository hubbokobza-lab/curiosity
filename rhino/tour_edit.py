# -*- coding: utf-8 -*-
"""Ce que la fenêtre du tour fait à la pile d'éléments : ajouter, retirer, monter, répéter, retourner, tirer un point du dessin. Sans Rhino.

La pile est {"es": [éléments de tour_plan, du bas vers le haut], "i": rang de l'élément choisi}. Chaque geste rend une pile neuve.
accorder(valeurs, champ changé) tient les réglages ensemble : la hauteur totale est la somme des hauteurs, la section le plus grand diamètre.
Essai : python3 -B tools/test_tour.py --calcul"""
from __future__ import division, print_function, absolute_import
import tour_plan as T

TOURNEE, MOULURE = "revolution", "extrusion"
COURBE = "courbe"                       # modèle « votre courbe »
SUR = {TOURNEE: [(c, n) for c, n, _e in T.MODELES if c != "corniche"], MOULURE: [(c, n) for c, n, _e in T.MOULURES]}
MODELES = [(COURBE, u"Votre courbe")] + SUR[TOURNEE] + SUR[MOULURE]
DEPART = {TOURNEE: "poire", MOULURE: "m_corniche"}
H_MAXI, D_MAXI = 4.0, 1.2


def usage_de(cle):
    return MOULURE if cle in dict(SUR[MOULURE]) else TOURNEE


def pile(cle):
    es = [T.normaliser(e) for e in T.modele(cle)]
    return {"es": es, "i": max(range(len(es)), key=lambda i: es[i]["h"])}


def lire(p):
    """Pile complétée et bornée ; celle du premier modèle si elle est vide ou illisible."""
    try:
        es = [T.normaliser(e) for e in p["es"]]
        for e in es:
            e.update(h=min(H_MAXI, e["h"]), d=min(D_MAXI, e["d"]), d2=min(D_MAXI, e["d2"]))
        if es:
            return {"es": es, "i": max(0, min(len(es) - 1, int(p.get("i") or 0)))}
    except (TypeError, KeyError, ValueError, AttributeError):
        pass
    return pile(DEPART[TOURNEE])


def hauteur(es):
    return sum(e["h"] for e in es)


def section(es):
    return max(max(e["d"], e["d2"]) for e in es)


# ----------------------------------------------------------------------------
# Gestes sur la pile
# ----------------------------------------------------------------------------
NEUF = {"de": .10, "socle": .03, "bague": .012, "filet": .005, "poire": .30, "fuseau": .25, "fut": .30, "renfle": .30, "olive": .04, "perle": .025, "bouton": .05,
        "pointe": .06}


def ajouter(p, t):
    """Un élément du type t au-dessus de celui qui est choisi, à la mesure de la pièce. Un bouton ou une pointe se met toujours en haut."""
    es, i = list(p["es"]), p["i"]
    D = section(es)
    h = NEUF.get(t, .02) * (1.0 if t in T.SOUPLES or t == "de" else min(2.0, max(0.4, D / 0.05)))
    f = {"de": 1.0, "socle": 1.0, "filet": .75, "gorge": .8}.get(t, .9)
    e = T.normaliser(T.element(t, h, D * f, D * f * (.5 if "d2" in T.TYPES[t][1].split() else 1.0)))
    if t in T.FERMANTS:
        if es[-1]["t"] in T.FERMANTS:
            es.pop()
        i = len(es) - 1
    elif es[i]["t"] in T.FERMANTS:
        i -= 1
    es.insert(i + 1, e)
    return {"es": es, "i": i + 1}


def retirer(p):
    if len(p["es"]) < 2:
        return p
    es = [e for j, e in enumerate(p["es"]) if j != p["i"]]
    return {"es": es, "i": min(p["i"], len(es) - 1)}


def deplacer(p, sens):
    """sens : 1 vers le haut, -1 vers le bas. Un bouton ou une pointe reste en haut."""
    es, i, j = list(p["es"]), p["i"], p["i"] + sens
    if not 0 <= j < len(es) or es[i]["t"] in T.FERMANTS or es[j]["t"] in T.FERMANTS:
        return p
    es[i], es[j] = es[j], es[i]
    return {"es": es, "i": j}


def repeter(p):
    """Le même élément une fois de plus, juste au-dessus."""
    es, i = list(p["es"]), p["i"]
    if es[i]["t"] in T.FERMANTS:
        return p
    es.insert(i + 1, dict(es[i]))
    return {"es": es, "i": i + 1}


def retourner(p):
    es, i = list(p["es"]), p["i"]
    if es[i]["t"] in T.FERMANTS:
        return p
    es[i] = dict(es[i], ret=0 if es[i]["ret"] else 1)
    return {"es": es, "i": i}


def milieu(es):
    """Rang de l'élément central : le plus long de ceux qui s'allongent, sinon celui du milieu."""
    s = [i for i, e in enumerate(es) if e["t"] in T.SOUPLES]
    return max(s, key=lambda i: es[i]["h"]) if s else len(es) // 2


def tenir_symetrie(p):
    """La moitié où se trouve l'élément choisi est recopiée de l'autre côté du milieu."""
    es, i = p["es"], p["i"]
    m = milieu(es)
    if i <= m:
        return {"es": T.symetrique(es[:m + 1]), "i": i}
    haut = [e for e in es[m + 1:] if e["t"] not in T.FERMANTS]
    bas = [dict(e, ret=0 if e["ret"] else 1) for e in reversed(haut)]
    return {"es": bas + [dict(es[m])] + haut, "i": len(bas) + 1 + min(len(haut) - 1, i - m - 1) if haut else 0}


def symetriques(es):
    """Vrai si le haut est l'image du bas (au retournement près des éléments qui n'en ont pas l'usage)."""
    k = lambda e: (e["t"], round(e["h"], 5), round(e["d"], 5), round(e["d2"], 5), e["n"], e["decor"])
    return [k(e) for e in es] == [k(e) for e in reversed(es)]


# ----------------------------------------------------------------------------
# Points qu'on tire sur l'élévation
# ----------------------------------------------------------------------------
def poignees(p, q=5):
    """[(nom, rayon, hauteur)] de l'élément choisi : « h » en haut, au milieu ; « d » et « d2 » sur le profil."""
    e = p["es"][p["i"]]
    z0 = hauteur(p["es"][:p["i"]])
    pr = T.profil_element(dict(e, decor="", n=1), e["h"], q)
    out = [("h", 0.0, z0 + e["h"])]
    champs = T.TYPES[e["t"]][1].split()
    for nom in ("d", "d2"):
        if nom in champs:
            R = e[nom] / 2.0
            r, z = min(pr, key=lambda a: (round(abs(a[0] - R), 6), abs(a[1] - (0 if nom == "d" else e["h"]) * (1 if not e["ret"] else -1))))
            out.append((nom, r, z0 + z))
    return out


def tirer(p, nom, r, z, pas=0.0005):
    """Pile après avoir tiré le point « nom » jusqu'à (r, z) ; arrondi au demi-millimètre."""
    es, i = list(p["es"]), p["i"]
    v = z - hauteur(es[:i]) if nom == "h" else 2 * r
    v = round(v / pas) * pas
    es[i] = T.normaliser(dict(es[i], **{nom: min(H_MAXI if nom == "h" else D_MAXI, max(0.001, v))}))
    return {"es": es, "i": i}


# ----------------------------------------------------------------------------
# Réglages de la fenêtre
# ----------------------------------------------------------------------------
DE_LA_BASE = {"de": "carree", "socle": "ronde"}


def accorder(v, change=""):
    """Réglages remis d'accord après le changement du champ « change »."""
    v = dict(v)
    usage = v.get("usage") or TOURNEE
    if change == "usage" or v.get("modele") not in dict(MODELES) or (v["modele"] == COURBE and not v.get("profil")):
        v["modele"] = COURBE if v.get("profil") and v.get("modele") == COURBE else DEPART[usage]
        v["pile"], v["symetrie"] = pile(v["modele"]) if v["modele"] != COURBE else v.get("pile"), 0
        v["bois"] = "peint" if usage == MOULURE else ("chene" if v.get("bois") == "peint" else v.get("bois"))
    elif change == "modele" and v["modele"] != COURBE:
        v["usage"] = usage = usage_de(v["modele"])
        v["pile"], v["symetrie"] = pile(v["modele"]), 0
    p = lire(v.get("pile"))
    es, i = p["es"], p["i"]
    message = u""
    if change == "hauteur":
        avant = section(es)
        es, message = T.etager(es, max(0.01, float(v["hauteur"])))
        es = [dict((k, x) for k, x in e.items() if k != "z") for e in es]
        for k, f in (("section", 1.0), ("saillie", 2.0)):         # demandée en même temps (pose par script) ; un écart d'arrondi de la fenêtre n'en est pas une
            if v.get(k) is not None and abs(f * float(v[k]) - avant) > 1e-3 * f:
                es = T.grossir(es, max(0.002, f * float(v[k])) / section(es))
                break
    elif change in ("section", "saillie"):
        veut = float(v["section"]) if change == "section" else 2 * float(v["saillie"])
        es = T.grossir(es, max(0.002, veut) / section(es))
    elif change in ("base", "tete") and usage == TOURNEE:
        avant = es
        es = T.bouts(es, **{change: v[change]})
        if change == "base":
            i += len(es) - len(avant)
    elif change[:2] == "e_":
        e = dict(es[i])
        if change == "e_t" and v["e_t"] != e["t"]:
            if (v["e_t"] in T.FERMANTS and i < len(es) - 1) or len(es) == 1 and v["e_t"] in T.FERMANTS:
                message = u"Un bouton ou une pointe termine la pièce : le mettre en haut."
            else:
                e["t"] = v["e_t"]
        elif change in ("e_s", "e_s2"):
            e["d" + change[3:]] = 2 * float(v[change])
        elif change in ("e_h", "e_d", "e_d2", "e_n", "e_ret", "e_decor", "e_dn", "e_pas"):
            e[change[2:]] = v[change]
            if change == "e_decor":
                e.update(dn=0, dp=0.0, pas=0.0)
        es = es[:i] + [T.normaliser(e)] + es[i + 1:]
    p = lire({"es": es, "i": i})
    if v.get("symetrie") and change in ("symetrie", "pile", "base", "tete") + tuple(k for k in v if k[:2] == "e_"):
        p = tenir_symetrie(dict(p, i=min(p["i"], milieu(p["es"])) if change == "symetrie" else p["i"]))
    es = p["es"]
    e = es[p["i"]]
    v.update(usage=usage, pile=p, message=message, hauteur=hauteur(es), section=section(es), saillie=section(es) / 2.0,
             base=DE_LA_BASE.get(es[0]["t"], "aucune"), tete=DE_LA_BASE.get(es[-1]["t"], "aucune"), e_t=e["t"], e_h=e["h"], e_d=e["d"], e_d2=e["d2"],
             e_s=e["d"] / 2.0, e_s2=e["d2"] / 2.0, e_n=e["n"], e_ret=e["ret"], e_decor=e["decor"], e_dn=e["dn"] or 8, e_pas=e["pas"] or 5 * e["d"])
    v["symetrie"] = 1 if v.get("symetrie") and symetriques(es) else 0
    return v


def sans_effet(v):
    """Réglages sans effet avec ces valeurs : leurs lignes sont repliées."""
    non, moulure = set(), v.get("usage") == MOULURE
    e = v["pile"]["es"][v["pile"]["i"]]
    champs = T.TYPES[e["t"]][1].split()
    non.update(("base", "tete", "section", "e_d", "e_d2", "e_decor", "e_dn", "e_pas", "symetrie") if moulure else ("saillie", "e_s", "e_s2"))
    for c in ("d2", "n"):
        if c not in champs:
            non.update(("e_" + c, "e_s2") if c == "d2" else ("e_n",))
    if e["t"] in T.FERMANTS:
        non.add("e_ret")
    if e["t"] in ("de", "filet", "socle", "bague", "tore", "perle", "olive", "gorge", "fuseau"):
        non.add("e_ret")                 # pareil dans les deux sens
    if e["t"] not in DECORABLES:
        non.add("e_decor")
    if not e["decor"] or moulure:
        non.update(("e_dn", "e_pas"))
    elif e["decor"] not in ("torsade", "ajouree"):
        non.add("e_pas")
    if v.get("modele") == COURBE:
        non.update(("pile", "hauteur", "section", "saillie", "base", "tete", "symetrie"))
        non.update(k for k in v if k[:2] == "e_")
    return non


DECORABLES = ("fut", "renfle", "poire", "fuseau", "olive", "perle", "tore", "socle", "bouton")
