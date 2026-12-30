# -*- coding: utf-8 -*-
"""Escalier : le règlement point par point, pour l'usage choisi (Python pur, testable sans Rhino).

fiche(v, res, ecarts) -> texte en trois parties : ce qui n'est pas respecté, ce qui l'est, et ce que l'outil ne dessine pas mais
que le texte demande (mains courantes, garde-corps, bandes d'éveil…). Les valeurs et leurs sources sont dans escalier_plan.REGLES.
Rien ici n'empêche de poser un escalier hors norme. Textes lus : docs/generateur-escalier.md, « Règlement ».
"""
from __future__ import division, print_function, absolute_import
import escalier_construction as ec
import escalier_plan as ep

COLLECTIFS, ERPS = ("collectif", "collectif_existant"), ("erp", "erp_existant")
FUT_FIN = 0.40          # diamètre du noyau sous lequel une seule main courante est exigée
_ACCES = {"individuel": ep.LOGEMENT, "collectif": ep.COMMUNES, "collectif_existant": ep.COMMUNES, "erp": ep.ERP_ACCES, "erp_existant": ep.ERP_EXISTANT}
_CHEMINEMENT = {"collectif": "arrêté du 24/12/2015, art. 2", "collectif_existant": "arrêté du 24/12/2015, art. 2",
                "erp": "arrêté du 20/04/2017, art. 2", "erp_existant": "arrêté du 08/12/2014, art. 2"}


def unites(W):
    """Unités de passage d'une largeur (CO 36, R. 4216-5) : 0,90 m pour une, 1,40 m pour deux, puis 0,60 m chacune."""
    if W < 0.90 - ep.TOL:
        return 0
    return 1 if W < 1.40 - ep.TOL else max(2, int((W + ep.TOL) / 0.60))


def _pl(n, mot):
    return "%d %s%s" % (n, mot, "s" if n > 1 else "")


def respecte(v, res, ecarts):
    """[(phrase, source)] : les points contrôlés qui sont respectés."""
    r = ep.regle(v.get("reglement", "libre"))
    if not r:
        return []
    faux = set(x["regle"] for x in ecarts if x["nature"] in ep.BLOQUANTES)
    s, src, h, g = ec.retenue(v, res), r["src"], res["h"], res["giron"]
    marches = res["marches"][:-1] if res.get("perron") else res["marches"]
    W, vol, out = res["largeur"] - ec.emprise(v), ep.volees_de(marches), []

    def dit(cles, phrase, source):
        if not faux.intersection(cles):
            out.append((phrase, source))

    dit(("hauteur", "hauteur mini"), "hauteur de marche %s, %s au plus" % (ep._cm(h), ep._cm(r["hmax"])), src["hmax"][1])
    dit(("giron", "giron maxi"), "giron %s, %s au moins" % (ep._cm(g), ep._cm(r["gmin"])), src["gmin"][1])
    if any(m["type"] == "balancee" for m in marches):
        dit(("giron", "giron tournant", "giron maxi"), "giron des marches tournantes, mesuré %s"
            % ep.ligne_giron(r, W, v.get("mesure_giron") or ep.MESURE_DEFAUT)[1],
            src["gmin"][1] + (" ; ligne de mesure : " + src["gext"][1] if r["gext"] and src["gext"] != src["gmin"] else ""))
        if r["gext"]:
            dit(("giron au mur",), "marches tournantes de moins de 42 cm au mur", src["gext"][1])
    dit(("passage",), "passage %s entre murs, %s au moins" % (ep._cm(W), ep._cm(ep.passage_mini(r, res))), src["lmin"][1])
    dit(("volée courte", "volée"), "volées de %s, 3 au moins%s" % (" et ".join(_pl(k, "marche") for k in sorted(set(vol))),
        ", %d au plus" % r["vmax"] if r["vmax"] else ""), src["vmax"][1] if r["vmax"] else ep.ART)
    if any(m["type"] == "palier" for m in marches):
        dit(("palier",), "paliers aussi larges que l'escalier, plus de 1 m dans le même sens", src["palier"])
    if r.get("bouts"):
        dit(("contremarches",), "contremarche à la première et à la dernière marche", src["bouts"][1])
    if s in ec.AVEC_NEZ and r["nez"] is not None and not ec.sans_contremarche(v, s) and not res.get("perron"):
        dit(("nez",), "nez de marche débordant de %s, 1 cm au plus" % ep._cm(v.get("nez", 0)), src["nez"][1])
    if r.get("recouvre") and ec.sans_contremarche(v, s):
        dit(("recouvrement",), "marches qui se recouvrent de 5 cm", src["recouvre"][1])
    if ec.a_rampe(v, s):
        dit(("garde-corps",), "rampe de %s au-dessus des nez, 90 cm au moins" % ep._cm(v.get("h_rampe", 0.9)), ep.GARDE_CORPS)
    return out


def a_prevoir(v, res):
    """[(phrase, source)] : ce que les textes demandent et que l'outil ne dessine pas."""
    k = v.get("reglement", "libre")
    r = ep.regle(k)
    W, out = res["largeur"] - ec.emprise(v), []
    dit = lambda phrase, source: out.append((phrase, source))
    bal, palier = [any(m["type"] == t for m in res["marches"]) for t in ("balancee", "palier")]
    fut = res.get("fut")
    if r and k == "individuel":
        dit("une main courante au moins entre deux murs, de 80 cm à 1 m au-dessus des nez ; côté vide, le garde-corps en tient lieu", _ACCES[k])
    elif r and k in COLLECTIFS + ERPS:
        une = fut and 2 * fut[2] <= FUT_FIN + ep.TOL or (k == "erp_existant" and W < 1.20 - ep.TOL)
        dit("main courante %s, de 80 cm à 1 m au-dessus des nez, continue, prolongée à l'horizontale de %s au-delà de la première et de la "
            "dernière marche de chaque volée : garder cette place au départ et à l'arrivée"
            % ("unique, sur le mur extérieur" if une else "de chaque côté", ep._cm(res["giron"])), _ACCES[k])
    elif r:
        dit("une rampe ou une main courante%s" % (" de chaque côté (deux unités de passage)" if W >= 1.40 - ep.TOL else ""),
            "code du travail, R. 4227-10 et R. 4216-6")
    if k in ERPS and unites(W) > 4:
        dit("une main courante intermédiaire : plus de quatre unités de passage", "règlement ERP, CO 55")
    if k in ERPS and bal and unites(W) == 1:
        dit("la main courante exigée est côté extérieur", "règlement ERP, CO 56")
    if not ec.a_rampe(v, ec.retenue(v, res)) or v.get("rampe") != ec.DEUX:
        dit("de chaque côté sans mur, un garde-corps : 90 cm à l'aplomb des nez de marche, 1 m sur les paliers et à l'arrivée, moins de 11 cm "
            "entre barreaux (outil Garde-corps)", "NF P01-012 de novembre 2024, 5.1, 5.2 et 6.2")
    if k in COLLECTIFS + ERPS:
        dit("bande d'éveil à 50 cm de la première marche, en haut de l'escalier%s" % (" et sur chaque palier" if k in ERPS and palier else ""), _ACCES[k])
        dit("nez de marche contrastés sur 3 cm et non glissants ; première et dernière contremarches contrastées", _ACCES[k])
        dit("dessous ouvert sur une circulation : fermer ou signaler ce qui est à moins de 2,20 m de haut", _CHEMINEMENT[k])
    elif k == "travail":
        dit("marches non glissantes", ep.TRAVAIL)
    if k in ERPS or k == "travail":
        n = unites(W)
        dit("ce passage compte pour %s ; vérifier le nombre exigé par l'effectif" % (_pl(n, "unité") + " de passage"),
            "règlement ERP, CO 36 et CO 38" if k in ERPS else ep.TRAVAIL_LARGEUR)
    if k == "travail":
        dit("projet déposé à partir du 1er janvier 2027 : le chapitre R. 4216 ne s'applique plus, vérifier les valeurs dans l'arrêté qui le remplace",
            "code de la construction, R. 144-1 et suivants")
    if k == "erp_existant":
        dit("sans travaux qui changent les dimensions de l'escalier, celles d'origine peuvent être gardées", ep.ERP_EXISTANT)
    if k == "collectif_existant":
        dit("ces règles portent sur ce qu'on modifie, pas sur le reste de l'escalier", "arrêté du 26/02/2007, art. 4")
    return out


def fiche(v, res, ecarts):
    r = ep.regle(v.get("reglement", "libre"))
    dur = [(x["texte"], x["source"]) for x in ecarts if x["nature"] in ep.BLOQUANTES]
    doux = [(x["texte"], x["source"]) for x in ecarts if x["nature"] not in ep.BLOQUANTES]
    out = []
    for titre, L in (("N'EST PAS RESPECTÉ (l'escalier se pose quand même)", dur), ("RESPECTÉ", respecte(v, res, ecarts)),
                     ("CONSEILS", doux), ("À PRÉVOIR, NON DESSINÉ", a_prevoir(v, res))):
        if L:
            out.append(titre + "\n" + "\n".join("- %s (%s)" % x for x in L))
    if not r:
        out.insert(0, "Aucun règlement choisi : rien n'est contrôlé.")
    return "\n\n".join(out)
