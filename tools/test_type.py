# -*- coding: utf-8 -*-
"""« Changer de type… » sans Rhino : chaque type du sélecteur est reconnu d'après ses réglages, et passer d'un type à un
autre du même outil garde l'entrée de l'objet (courbe, tracé…) et les dimensions changées, mais prend le style du nouveau.
Lancer : python3 -B tools/test_type.py"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV

cat, liste = TV.entrees()
import gdl_core as core
import gdl_type as T
from importlib import import_module as mod

MODULES = {"GARDE-CORPS": "gdl_garde_corps", "MOULURE": "gdl_moulure", "BANQUETTE": "gdl_banquette", "PIEDS": "gdl_pieds",
           "CADRE": "gdl_cadre", "TAPIS": "gdl_tapis", "TAPIS-ENSEMBLE": "gdl_tapis_ensemble", "EMPRISE": "gdl_disposer", "PARTERRE": "gdl_parterre", "VEGETATION": "gdl_vegetation", "RIDEAU": "gdl_rideau_tissu"}


def fiche(choix):
    o, _s, v = choix.partition(":")
    if o == "MAIN":
        return mod("escalier").spec_variante(v.partition("|")[2])
    if o == "CUISINE":
        return mod("gdl_cuisine")._spec_preset(choix)
    return mod(MODULES[o]).spec(v)


def defauts(s):
    return dict(core.defaults_of(s["tabs"], s["general"]), **(s.get("valeurs_initiales") or {}))


fautes, essais = [], 0
for outil in sorted(MODULES) + ["CUISINE", "MAIN"]:
    choix = [e["choix"] for e in liste if T.prefixe(e["choix"]) == outil]
    fiches = [(c, fiche(c)) for c in choix]
    print("%-12s %d types" % (outil, len(fiches)))
    for c, s in fiches:
        v = dict(defauts(s), trace="ENTREE")
        if outil == "MAIN":
            v["forme"] = c.partition("|")[2]
        essais += 1
        trouve = T.type_actuel(outil, v, fiches)
        if trouve != c:
            fautes.append("%s reconnu comme %s" % (c, trouve))
        pa = T.parametres(s)
        longueur = next((n for n, p in sorted(pa.items()) if p.kind == "length" and isinstance(p.hi, (int, float))
                         and (p.default or 0) * 1.01 < p.hi and p.default), None)
        if longueur:
            v[longueur] = pa[longueur].default * 1.01
        for c2, s2 in fiches:
            if outil == "MAIN" and c2 != c and (c + c2).count("|courbe") + (c + c2).count("|tremie"):
                continue    # entrées différentes (point, ligne de foulée, trémie) : jamais proposé
            essais += 1
            r = T.reprendre(s, v, s2, True)
            if r.get("trace") != "ENTREE":
                fautes.append("%s -> %s : l'entrée est perdue" % (c, c2))
            p2 = T.parametres(s2).get(longueur) if longueur else None
            if p2 is not None and p2.label == pa[longueur].label and T._convient(p2, v[longueur]) and r[longueur] != v[longueur]:
                fautes.append("%s -> %s : %s changé et non repris" % (c, c2, longueur))
            r.pop("trace")
            if outil == "MAIN":
                r.setdefault("forme", v["forme"])
            if T.type_actuel(outil, r, fiches) != c2:
                fautes.append("%s -> %s donne %s" % (c, c2, T.type_actuel(outil, r, fiches)))


def controle(ok, quoi):
    global essais
    essais += 1
    if not ok:
        fautes.append(quoi)


# -- pieds : cadre sous le plateau
G = mod("gdl_pieds")
for a in G.MODELES:
    fa = G.spec(a)
    for b in G.MODELES:
        if a == b:
            continue
        fb = G.spec(b)
        neuf = dict(defauts(fa), **{G.ETAT: G.ETAT_ACTUEL})
        r = T.reprendre(fa, neuf, fb, True)
        controle(r["pied_cadre"] == G.CATALOGUE[b]["choix"]["cadre"] and r[G.ETAT] == G.ETAT_ACTUEL and r["pied_plateau"] == "plateau", "pieds %s -> %s : cadre du modele" % (a, b))
        # retrait changé : la ceinture suit les pieds dans l'ancien modèle, elle doit aussi les suivre dans le nouveau
        v = fa["constrain"](dict(neuf, pied_retrait=0.12), "pied_retrait")
        r = fb["constrain"](T.reprendre(fa, v, fb, True), "")
        controle(r["pied_retrait"] == 0.12, "pieds %s -> %s : retrait perdu" % (a, b))
        if b in G.CADRES:
            controle(abs(r["pied_cadre_retrait"] - G.cadre_dans_l_axe(b, G.lire(r)[1])) < 1e-6, "pieds %s -> %s : ceinture hors de l'axe" % (a, b))
        if a in G.CADRES and b in G.CADRES:
            v = dict(neuf, pied_cadre_retrait=0.25)          # retrait de ceinture voulu par l'utilisateur
            controle(T.reprendre(fa, v, fb, True)["pied_cadre_retrait"] == 0.25, "pieds %s -> %s : retrait de ceinture voulu, perdu" % (a, b))
            if G.CATALOGUE[a]["choix"]["cadre"] == G.CATALOGUE[b]["choix"]["cadre"] == "ceinture":
                controle(T.reprendre(fa, dict(neuf, pied_cadre="aucun"), fb, True)["pied_cadre"] == "aucun", "pieds %s -> %s : cadre refuse, revenu" % (a, b))
        # objet posé avant le cadre : réglages lus comme gdl_core.edit_object, sur les défauts du fuseau
        cur = dict((n, x) for n, x in defauts(fa).items() if n[5:] not in G.ORDRE_CADRE + G.ORDRE_CHOIX)
        r = fb["constrain"](T.reprendre(fa, dict(defauts(G.spec()), **cur), fb, True), "")
        controle(r["pied_cadre"] == G.CATALOGUE[b]["choix"]["cadre"] and r["pied_modele"] == b, "pieds anciens %s -> %s : cadre" % (a, b))

# -- escalier : construction gardée, perron quitté
E = mod("escalier")
formes = [v for _l, v in E.SPEC["variantes"] if v not in ("courbe", "tremie")]
for s, _l in E.ec.CONSTRUCTIONS:
    for f1 in formes:
        for f2 in formes:
            fa, fb = E.spec_variante(f1), E.spec_variante(f2)
            v = E.constrain(dict(defauts(fa), structure=s, ep_voute=0.12, limon=E.ec.JOUR, hauteur=2.95), "structure")
            r = E.constrain(T.reprendre(fa, v, fb, True), "")
            controle(r["forme"] == f2 and r["structure"] == s and r["ep_voute"] == 0.12 and r["limon"] == E.ec.JOUR and r["hauteur"] == 2.95,
                     "escalier %s -> %s : construction %s perdue" % (f1, f2, s))
for depart in (2.95, 0.60):      # perron tiré d'un étage, ou réglé bas dès le départ
    fa = E.spec_variante(formes[0])
    v = E.constrain(dict(defauts(fa), hauteur=depart), "hauteur")
    v = E.constrain(dict(v, forme=E.ep.PERRON), "forme")
    controle(T.type_actuel("MAIN", v, [("MAIN:GDL_Escalier|" + f, E.spec_variante(f)) for f in formes]) is None, "perron reconnu comme un autre type")
    for f2 in formes:
        r = E.constrain(T.reprendre(E.spec_variante(E.ep.PERRON), v, E.spec_variante(f2), True), "")
        controle(r["forme"] == f2 and r["hauteur"] == (2.95 if depart > 1.5 else 2.80) and "_etage" not in r, "perron -> %s : hauteur %s" % (f2, r["hauteur"]))

# -- entrée relue sur l'objet : « id » ou « id|face » d'un volume
import Rhino.Geometry as rg
import gdl_lien
import gdl_mur_rideau as MR


class Forme(object):
    def __init__(self, faces=0):
        self.Faces = type("F", (), {"Count": faces})()


Courbe, Point, Brep, Extrusion = (type(n, (Forme,), {}) for n in ("Curve", "Point", "Brep", "Extrusion"))
Extrusion.ToBrep = lambda self: Brep(self.Faces.Count)
rg.Curve, rg.Point, rg.Brep, rg.Extrusion = Courbe, Point, Brep, Extrusion
gdl_lien._guid = lambda t: t
for lien, forme, outil, attendu, face in (("a", Courbe(), "EMPRISE", T.COURBE, None), ("a", Brep(1), "EMPRISE", T.SURFACE, None),
                                          ("a|5", Brep(6), "EMPRISE", T.SURFACE, 5), ("a|2", Extrusion(6), "EMPRISE", T.SURFACE, 2),
                                          ("a|0", Brep(1), T.MUR, T.SURFACE, None), ("a|3", Brep(6), T.MUR, T.SURFACE, 3),
                                          ("b|3", Brep(6), "EMPRISE", T.PERDUE, None)):
    c = T.Changeur.__new__(T.Changeur)
    objet = type("O", (), {"Geometry": forme})()
    c.doc = type("D", (), {"Objects": type("T", (), {"FindId": staticmethod(lambda g: objet if g == "a" else None)})})()
    c.outil, c.mur, c.valeurs, c.face = outil, outil == T.MUR, {}, None
    cle = MR.MR_SOURCE if c.mur else "Curiosity Emprise"
    a = type("A", (), {"GetUserString": staticmethod(lambda n: lien if n == cle else None)})()
    nature, _o = c._entree(a, core, MR)
    controle((nature, c.face) == (attendu, face), "lien %s : %s, face %s" % (lien, nature, c.face))

# -- dispositions : ce que l'entrée permet
import gdl_disposer as GD
SOL = [(0, 0, 0), (4, 0, 0), (4, 3, 0), (0, 3, 0)]
MUR_ = [(0, 0, 0), (4, 0, 0), (4, 0, 2.5), (0, 0, 2.5)]


def lire(points, ferme):
    def f(doc, oid, face=None, ouverte=False):
        if not ferme and not ouverte:
            raise GD.E.Refus("ouverte")
        return points, [], face
    return f


vrai = GD.lire_emprise
for points, ferme, permis in ((SOL, True, lambda v: v != "appliques"), (MUR_, True, lambda v: True), (SOL[:3], False, lambda v: v == "luminaires_ligne")):
    GD.lire_emprise = lire(points, ferme)
    c = T.Changeur.__new__(T.Changeur)
    c.doc, c.outil, c.mur, c.face, c._vus, c.nature, c.ecart = None, "EMPRISE", False, None, {}, T.COURBE, 0
    c.entree, c.choix = type("O", (), {"Id": "a", "Geometry": Courbe()})(), None
    c.valeurs = {"ouverte": int(not ferme)}
    for v, _l in GD.VARIANTES:
        controle((c.refus("EMPRISE:" + v) is None) == permis(v), "disposition %s sur %s : %s" % (v, "un contour" if ferme else "une courbe ouverte", c.refus("EMPRISE:" + v)))
    c.nature, c.entree, c._vus = T.PERDUE, None, {}      # courbe effacée
    for v, _l in GD.VARIANTES:
        controle(ferme and v != "luminaires_ligne" or (c.refus("EMPRISE:" + v) is None) == (v == "luminaires_ligne" and not ferme),
                 "disposition %s, courbe effacée" % v)
    c.outil, c.nature, c.entree, c._vus = "PARTERRE", T.COURBE, type("O", (), {"Id": "a", "Geometry": Courbe()})(), {}
    controle(c.refus("PARTERRE:parterre") is None and (c.refus("EMPRISE:tables") is None) == ferme, "parterre changé en tables et chaises")
    c.outil = "EMPRISE"
    controle(c.refus("PARTERRE:parterre"), "un parterre sans ligne de scène")
GD.lire_emprise = vrai

# -- luminaires : le type d'un objet posé suit son format ; changé en un autre usage de la même pièce, il en prend le format
GL = mod("gdl_luminaires")
for p_, f, _u, _n in GL.AUTRES:
    base, autre = mod("gdl_mobilier_pieces").spec(p_), GL.spec(GL.PREFIX + p_ + "|" + f)
    v = defauts(base)
    r = T.reprendre(base, v, autre, False)
    controle(r["format"] == f and GL.choix_pose(autre["id"], r) == GL.PREFIX + p_ + "|" + f, "luminaire %s -> %s : format %s" % (p_, f, r["format"]))
    r = T.reprendre(autre, defauts(autre), base, False)
    controle(r["format"] == v["format"] and GL.choix_pose(base["id"], r) == GL.PREFIX + p_, "luminaire %s, de %s à son usage de départ" % (p_, f))
for ident, fam in (("Rivage 22", "luminaires"), ("Plafonnier en papier", "luminaires")):
    controle(GD.famille({"element_a": GD.GEN + ident}) == fam, "disposition de « %s » : %s" % (ident, GD.famille({"element_a": GD.GEN + ident})))
for v, fam in (("cadres", "cadres"), ("vegetation", "vegetation"), ("luminaires", "luminaires"), ("luminaires_grappe", "luminaires"), ("tables", "mobilier"),
               ("salons", "mobilier"), ("contour", "mobilier"), ("vitrines", "mobilier"), ("appliques", "luminaires"), ("luminaires_ligne", "luminaires")):
    controle(GD.famille(defauts(GD.spec(v))) in (fam, None), "disposition %s : famille %s" % (v, GD.famille(defauts(GD.spec(v)))))
    if GD.famille(defauts(GD.spec(v))) is None:
        print("  disposition %s : famille non déterminée (éléments sans origine)" % v)
# grappe : câbles variés, dans les limites de la fiche, l'abat-jour intact
bas, haut = GL.hauteurs("Suspension globe à filets")
controle(bas > 0.3 and GL.hauteurs("Suspension en feutre plissé") is None and GL.hauteurs("Rivage 22") is None, "hauteurs réglables des luminaires")

# -- garde-corps : « Sur une courbe » visible et sur « suivre » pour chaque type ; un objet posé avant garde ses facettes
GC = mod("gdl_garde_corps")
for preset in sorted(GC.PRESETS) + [None]:
    s = GC.spec(preset)
    p = [q for q in s["tabs"][0][1] if q.name == "sur_courbe"]
    controle(len(p) == 1 and not p[0].avance and p[0].default == (GC.SUIVRE if preset else GC.FACETTES),
             "garde-corps %s : réglage « Sur une courbe » absent, replié ou mal réglé" % preset)

print("%d essais, %d fautes" % (essais, len(fautes)))
for f in fautes[:40]:
    print("  " + f)
sys.exit(1 if fautes else 0)
