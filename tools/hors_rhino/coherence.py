# -*- coding: utf-8 -*-
"""Les outils font-ils ce que montrent les démonstrations de la palette ? Hors de Rhino (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/coherence.py <dossier du code> <demande.json> <sortie.json>

Lancé par tools/test_demos.py. Demande : {"etapes": celles de demos_palette.etapes, "suivi": rangs, "types": rangs}.
Suivi : l'objet est posé sur la première courbe, la courbe est remplacée par celle du rang demandé, gdl_lien.mettre_a_jour est appelé, et
le résultat est comparé à une pose neuve sur la même courbe (un semis et une cuisine gardent ce qu'ils ont : voir rester). Types : l'objet posé est changé par le chemin de l'utilisateur, le vrai
rhino/gdl.py avec l'objet sélectionné, où seuls la fenêtre d'options et le sélecteur sont répondus d'avance.
Deux objets sont les mêmes si leurs pièces vont par deux : mêmes nombres de sommets et de faces, même dessin pour un tapis, même boîte et même centre à ECART près."""
from __future__ import division, print_function
import io
import json
import os
import sys
import traceback

ECART = 0.001                   # mètres
CODE, DEMANDE, SORTIE = sys.argv[1:4]


def _demos():
    """tools/hors_rhino/demos.py sans son lancement : formes, doublures, pose, lecture des pièces."""
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demos.py")
    with io.open(chemin, encoding="utf-8") as f:
        t = f.read()
    ns = {"__name__": "demos", "__file__": chemin}
    exec(compile(t[:t.rindex("\nmain()")].encode("utf-8"), chemin, "exec"), ns)
    return ns


D = _demos()
B, rg, sc, curiosity = D["B"], D["rg"], D["sc"], D["B"]["curiosity"]
core, doc = curiosity.core, sc.doc


def _gdl():
    """rhino/gdl.py sans son lancement. Il recharge tous les modules : à appeler avant de poser les doublures."""
    f = os.path.join(CODE, "rhino", "gdl.py")
    with io.open(f, encoding="utf-8") as h:
        t = h.read().rstrip()
    import gdl_document
    gdl_document.actif = lambda *a: None         # le document reste celui du banc
    ns = {"__name__": "gdl_essai", "__file__": f}
    exec(compile(t[:-len("main()")].encode("utf-8"), f, "exec"), ns)
    ns["_reload"] = lambda m: m                  # la fiche de l'escalier recharge son module : ses doublures s'en iraient
    return ns


G = _gdl()
D["preparer"]()
import rhinoscriptsyntax as rs
import gdl_lien
import gdl_mur_rideau as MR
import gdl_picker
import gdl_type


# ----------------------------------------------------------------------------
# Lire et comparer
# ----------------------------------------------------------------------------
def objets():
    """Identifiants des objets de Curiosity du document (ni courbes, ni surfaces, ni mur)."""
    return [o.Id for o in doc.Objects if not o.IsDeleted and (o.Attributes.GetUserString(MR.MR_ID) or o.Attributes.GetUserString("Curiosity cuisine") or
            isinstance(o.Geometry, rg.InstanceReferenceGeometry) and o.Attributes.GetUserString(core.USER_ID))]


def vider():
    for o in list(doc.Objects):
        doc.Objects.Delete(o.Id, True)
    D["blocs"].clear()


def signature():
    """[(nombres de sommets, de faces, de pans, dessin), (boîte et centre)] de chaque pièce posée, en mètres."""
    D["blocs"].clear()          # un bloc modifié sur place garde son identifiant : ses pièces sont relues
    out = []
    for i in objets():
        for cle, m in D["pieces_de"](i):
            b = D["blocs"][cle]
            P = [p for p in b["S"]] + [p for q in b["P"] for c in q for p in c]
            Q = [[m[4 * r] * p[0] + m[4 * r + 1] * p[1] + m[4 * r + 2] * p[2] + m[4 * r + 3] for r in range(3)] for p in P]
            v = [f(q[r] for q in Q) for f in (min, max) for r in range(3)] + [sum(q[r] for q in Q) / len(Q) for r in range(3)]
            out.append(((len(b["S"]), len(b["F"]), len(b["P"]), hash(repr((b.get("T"), b.get("C"))))), v))      # T, C : dessin et couleur d'un tapis
    return out


def ecart(a, b):
    """Ce qui distingue deux signatures, en français ; None si elles se valent."""
    if not a or not b:
        return u"rien de posé (%d et %d pièces)" % (len(a), len(b))
    libres, seules, pire = {}, 0, 0.0
    for n, v in b:
        libres.setdefault(n, []).append(v)
    for n, v in a:
        L = libres.get(n) or []
        d, j = min([(max(abs(x - y) for x, y in zip(v, w)), j) for j, w in enumerate(L)] or [(1e9, -1)])
        if d <= ECART:
            L.pop(j)
        else:
            seules += 1
            pire = max(pire, d if d < 1e9 else 0.0)
    if not seules and len(a) == len(b):
        return None
    boite = lambda s: [max(v[3 + r] for _n, v in s) - min(v[r] for _n, v in s) for r in range(3)]
    return u"%d pièces au lieu de %d, %d sans pareille%s ; encombrement %s au lieu de %s" % (
        len(a), len(b), seules, u" (la plus loin à %.0f mm)" % (1000 * pire) if pire else u"",
        u" x ".join(u"%.2f" % x for x in boite(a)), u" x ".join(u"%.2f" % x for x in boite(b)))


# ----------------------------------------------------------------------------
# Poser, suivre, changer
# ----------------------------------------------------------------------------
def poser(e):
    vider()
    if e["forme"] == "point":
        D["poser"](e, D["entree"](e)[0])
        return None
    cid = doc.Objects.Add(D["entree"](e)[0])
    D["poser"](e, cid)
    return cid


def tirer(cid, e):
    """La courbe du document prend la forme de l'étape e. Cachée par l'outil (coussins), elle est d'abord réaffichée, comme il faut le faire pour la tirer."""
    o = doc.Objects.FindId(cid)
    if o.IsHidden:
        doc.Objects.Show(cid, True)
    if not doc.Objects.Replace(cid, D["entree"](e)[0]):
        raise RuntimeError("courbe non remplacée")


def neuve(e):
    poser(e)
    return signature()


def appareils():
    """[(type, largeur)] des modules choisis de la cuisine posée, dans l'ordre : ce qu'elle garde quand sa courbe change (cuisine_suivi)."""
    import cuisine_suivi
    for o in doc.Objects:
        if o.Attributes.GetUserString("Curiosity cuisine"):
            v = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
            return [(m["type"], round(float(m["l"]), 3)) for t in v["modules"]["troncons"] for m in t if cuisine_suivi.choisi(m)]
    return None


def rester(e0, milieu, e):
    """Un semis ou une cuisine qui suit sa courbe n'est pas celui d'une pose neuve. Quand la courbe s'agrandit : aucune plante n'a bougé, la cuisine garde ses
    appareils, dans le même ordre ; il y a autant de pièces qu'à neuf à un quart près, dans le même encombrement pour une cuisine ; et passer par une étape
    intermédiaire ne change rien."""
    def passer(*etapes):
        cid = poser(e0)
        s, A = [signature()], [appareils()]
        for x in etapes:
            tirer(cid, x)
            r = gdl_lien.mettre_a_jour(doc, None, False)
            if r["refus"] or not r["regeneres"]:
                return None, u" ; ".join(u"%s" % q for q in r["refus"])
            s.append(signature())
            A.append(appareils())
            if A[-1] != A[0]:
                return None, u"appareils : %s au lieu de %s" % (A[-1], A[0])
        return s, None
    s, faute = passer(e)
    if s is None:
        return {"etat": "refus" if faute else "pas encore", "dit": faute}
    parties = [n for n, v in s[0] if not any(n == m and max(abs(x - y) for x, y in zip(v, w)) <= ECART for m, w in s[1])]
    cuisine = appareils() is not None
    if parties and not cuisine:
        return {"etat": "different", "dit": u"%d pièces sur %d n'ont pas gardé leur place" % (len(parties), len(s[0]))}
    a_neuf = neuve(e)
    n = len(a_neuf)
    boite = lambda q: [g(v[r + d] for _n, v in q) for g, d in ((min, 0), (max, 3)) for r in range(3)]
    if cuisine and max(abs(x - y) for x, y in zip(boite(a_neuf), boite(s[1]))) > ECART:
        return {"etat": "different", "dit": u"l'encombrement n'est pas celui d'une pose neuve"}
    if abs(len(s[1]) - n) > 0.25 * n:
        return {"etat": "different", "dit": u"%d pièces, une pose neuve en a %d" % (len(s[1]), n)}
    t, faute = passer(milieu, e)
    x = ecart(t[-1], s[1]) if t else faute
    return {"etat": "different" if x else "ok", "dit": u"par une étape intermédiaire : " + x if x else None}


def suivre(e0, e):
    """L'objet posé sur e0 suit-il sa courbe jusqu'à e ?"""
    voulu = neuve(e)
    cid = poser(e0)
    avant = signature()
    tirer(cid, e)
    r = gdl_lien.mettre_a_jour(doc, None, False)       # comme CuriosityRegenerer ; avec la courbe, une fenêtre attend le prochain repos de Rhino
    apres = signature()
    if r["refus"]:
        return {"etat": "refus", "dit": u" ; ".join(u"%s" % x for x in r["refus"])}
    if not r["regeneres"] and ecart(apres, avant) is None:
        return {"etat": "pas encore"}
    x = ecart(apres, voulu)
    return {"etat": "different" if x else "ok", "dit": x}


def geste(e0, e):
    """Outil posé en un point : l'objet de l'étape e0, dont on rouvre la fenêtre pour y tirer le point jusqu'à l'étape e, est-il celui de l'image ?"""
    voulu = neuve(e)
    poser(e0)
    if ecart(signature(), voulu) is None:
        return {"etat": "different", "dit": u"le geste ne change rien"}
    faute = changer(objets()[0], e["outil"], dict((str(k), v) for k, v in e["reglages"].items()), False)
    if faute:
        return {"etat": "refus", "dit": faute}
    x = ecart(signature(), voulu)
    return {"etat": "different" if x else "ok", "dit": x}


def changer(oid, outil, reglages, autre):
    """L'objet sélectionné, commande Curiosity. autre : « Changer de type… », puis ce type ; les réglages sont ceux de la fenêtre, puis OK.
    Rend le refus, ou None."""
    fautes, etat = [], {"type": autre}
    spec, var = curiosity._trouver(outil)[2], curiosity._trouver(outil)[1]

    def choix(liste, *a, **k):
        noms = [x["choix"] for x in liste]
        bons = [c for c in noms if gdl_type.prefixe(c) == gdl_type.OUTILS.get(spec["id"], gdl_type.MUR) and c.replace("|", ":").split(":")[-1] == var]
        if not bons:
            fautes.append(u"« %s » n'est pas proposé par « Changer de type… » (%d types le sont)" % (outil, len(noms)))
            return None
        return bons[0]

    vus = []

    def options(s, valeurs, d, type_label=None, blocs=None):
        if etat["type"]:
            if fautes:
                return None
            if not type_label:
                fautes.append(u"pas de bouton « Changer de type… »")
                return None
            etat["type"] = False
            return core.SWAP
        if fautes:
            return None
        rep.reglages = curiosity._verifier(s, reglages, doc, outil)      # chaque réglage existe dans cette fenêtre, avec cette valeur
        vus.append(1)
        return rep.options(s, valeurs, d)
    rep = curiosity._Reponses(selection=[oid], liste=lambda items: items[-1] if u"cuisine" in outil else items[0])
    avant = gdl_picker.pick
    with rep:
        core.ask_options, gdl_picker.pick = options, choix
        try:
            G["main"]()
        except curiosity.Erreur as ex:
            fautes.append(u"%s" % ex)
        finally:
            gdl_picker.pick = avant
    if not fautes and reglages and not vus:      # posé sans ouvrir de fenêtre : les réglages se changent ensuite
        return changer(objets()[0], outil, reglages, False)
    return u" ; ".join(fautes) or None


def changement(base, e):
    """L'objet de base changé comme à la fin de la démonstration, comparé à la pose que montre l'image."""
    if e.get("suit"):
        vider()
        D["suivre"](e)
        voulu = signature()
    else:
        voulu = neuve(e)
    if base.get("suit"):
        vider()
        D["suivre"](base)
    else:
        poser(base)
    faute = changer(objets()[0], e["outil"], dict((str(k), v) for k, v in e["reglages"].items()), e["outil"] != base["outil"])
    if faute:
        return {"etat": "refus", "dit": faute}
    x = ecart(signature(), voulu)
    return {"etat": "different" if x else "ok", "dit": x}


def essai(f, *a):
    try:
        return f(*a)
    except Exception as ex:
        traceback.print_exc()
        return {"etat": "erreur", "dit": u"%s : %s" % (type(ex).__name__, ex)}


def main():
    with io.open(DEMANDE, encoding="utf-8") as f:
        dem = json.loads(f.read())
    E = dem["etapes"]
    n = len([e for e in E if "type" not in e])
    s = curiosity._trouver(E[0]["outil"])[2]
    par = gdl_type.parametres(s)
    r = {"suivi": [], "types": [],
         "reglages": [[k, v, u"%s" % curiosity._fiche(par[k]).get("defaut") if k in par else None] for k, v in E[0]["reglages"].items()]}
    for i in dem["suivi"]:
        if E[i]["forme"] == "point":
            r["suivi"].append(dict(essai(geste, E[0], E[i]), etape=i, geste=1))
            continue
        r["suivi"].append(dict(essai(rester, E[0], E[i // 2], E[i]) if E[i].get("suit") else essai(suivre, E[0], E[i]), etape=i))
    for i in dem["types"]:
        r["types"].append(dict(essai(changement, E[n - 1], E[i]), type=E[i]["type"], autre=E[i]["outil"] != E[0]["outil"]))
    with io.open(SORTIE, "wb") as f:
        f.write((u"%s" % json.dumps(r, ensure_ascii=False)).encode("utf-8"))


main()
