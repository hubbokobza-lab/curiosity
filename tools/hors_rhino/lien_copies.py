# -*- coding: utf-8 -*-
# ruff: noqa: F821  (noms définis par le fichier exécuté au-dessus : lien_annuler.py)
"""Copies d'objets liés à leur courbe : seul l'original suit la courbe d'origine, une copie faite avec sa courbe suit la sienne, une copie seule ne
bouge plus. Même document et même imitation du plugin que lien_annuler.py. Lancé par tools/test_lien_copies.py, un outil à la fois :

    python3 -B tools/hors_rhino.py tools/hors_rhino/lien_copies.py <dossier du code> <outil>"""
from __future__ import division, print_function
import os
import sys
MOI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lien_annuler.py")
exec(compile(open(MOI).read().split("S = {}\n")[0].replace("# -*- coding: utf-8 -*-", ""), MOI, "exec"))
import math

lien = lambda o: (o.Attributes.GetUserString(gdl_lien.CLE_COURBE) or "").lower() if o.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE) else ""
nes = []


def porteur(ids):
    """L'objet qui porte le lien, parmi ces pièces (un îlot en a plusieurs) ; à défaut la première."""
    L = [doc.Objects.FindId(System.Guid(i)) for i in ids]
    return ([o for o in L if o is not None and lien(o)] or L)[0]


def poses(c):
    la = set(str(o.Id) for o in objets())
    geste(lambda: poser(c))
    return [str(o.Id) for o in objets() if str(o.Id) not in la]


def copier(ids, xf, courbe=None, geste_=geste):
    """Copie ces pièces, et la courbe si on la donne. Rend (pièces, courbe copiée)."""
    la, r = set(str(o.Id) for o in objets()), {}

    def f():
        for i in ids:
            doc.Objects.Transform(System.Guid(i), xf, False)
        if courbe is not None:
            r["c"] = doc.Objects.Transform(courbe, xf, False)
    geste_(f)
    return [str(o.Id) for o in objets() if str(o.Id) not in la], r.get("c")


def vu(filtre):
    """Pièces (blocs et place) dans une bande du dessin, x relevés depuis son bord : de quoi comparer deux exemplaires."""
    x0 = filtre * 20
    out = []
    for o in objets():
        b = boite(o.Geometry)
        if x0 - 6 < (b[0] + b[3]) / 2 < x0 + 10:
            out.append([n3(b[0] - x0), b[1], b[2], n3(b[3] - x0)] + b[4:])
    return sorted(out)


def proches(a, b):
    return len(a) == len(b) and all(abs(x - y) < 2e-3 for p, q in zip(a, b) for x, y in zip(p, q))


def tirer(c, forme, combien, nom):
    n = refaits[0]
    geste(lambda: doc.Objects.Replace(c, forme))
    verifie(refaits[0] - n == combien, u"%s : %d objet(s) refait(s) au lieu de %d" % (nom, refaits[0] - n, combien))


def en(forme, x):
    g = forme.Duplicate()
    g.Transform(va(x))
    return g


# exemplaire 0 : l'original ; 1 : copié seul ; 2 : copié avec sa courbe
C = ajoute(DEPART)
A = poses(C)
depart = vu(0)
B, _c = copier(A, va(20))
D, CD = copier(A, va(40), C)
verifie(proches(vu(1), depart) and proches(vu(2), depart), u"une copie a changé de forme ou de place")
verifie(not lien(porteur(B)), u"copie seule : elle suit encore une courbe")
verifie(lien(porteur(D)) == str(CD).lower(), u"copie avec sa courbe : elle ne suit pas la courbe copiée")
fin = etat()
touche(doc.Undo)
verifie(len(objets()) == 2 * len(A), u"la copie demande plus d'un Ctrl+Z")
touche(doc.Redo)
verifie(etat() == fin, u"la copie demande plus d'un Ctrl+Maj+Z")
D = [str(o.Id) for o in objets() if str(o.Id) not in A + B]

tirer(C, AUTRE, 1, u"courbe d'origine tirée")
grand = vu(0)
verifie(grand != depart, u"l'original n'a pas suivi")
verifie(proches(vu(1), depart), u"la copie seule a bougé ou changé")
verifie(proches(vu(2), depart), u"la copie avec sa courbe a suivi celle d'origine")
tirer(CD, en(AUTRE, 40), 1, u"courbe copiée tirée")
verifie(proches(vu(2), grand), u"la copie n'est pas ce que serait l'original sur la même courbe")
verifie(proches(vu(0), grand) and proches(vu(1), depart), u"courbe copiée tirée : un autre objet a changé")
for f in (doc.Undo, doc.Undo, doc.Redo, doc.Redo):
    touche(f)
verifie(proches(vu(0), grand) and proches(vu(2), grand), u"deux courbes tirées, annulées, refaites : dessin différent")

# un second objet sur la courbe d'origine : les deux suivent, les copies non
E = poses(C)
cuisine = lambda o: o.Attributes.GetUserString("Curiosity cuisine")
SECONDE = cuisine(porteur(E))                  # un îlot refait a de nouvelles pièces : on le retrouve par son nom
tirer(C, DEPART, 2, u"deux objets sur la courbe, deux copies ailleurs")
verifie(proches(vu(1), depart) and proches(vu(2), grand), u"deux objets sur la courbe : une copie a changé")

# l'original déplacé seul revient sur sa courbe ; sa copie faite là ne suit rien
geste(lambda: [doc.Objects.Delete(o.Id, True) for o in objets() if str(o.Id) in E or SECONDE and cuisine(o) == SECONDE])
if OUTIL == "tapis":                           # l'autre tapis était peut-être dessous : la pile redescend, comme après CuriosityRegenerer
    import gdl_tapis
    geste(lambda: gdl_tapis.remettre(doc))
moi = [str(o.Id) for o in objets() if -6 < (boite(o.Geometry)[0] + boite(o.Geometry)[3]) / 2 < 10]
if OUTIL not in ("coussin", "ilot"):           # ces deux-là gardent leur écart avec la courbe
    geste(lambda: [doc.Objects.Transform(System.Guid(i), va(0, 3), True) for i in moi])
    F, _c = copier(moi, va(60))
    la = vu(3)
    tirer(C, AUTRE, 1, u"original déplacé seul")
    verifie(proches(vu(0), grand), u"l'original déplacé seul n'est pas revenu sur sa courbe")
    verifie(la == vu(3), u"la copie d'un original déplacé a bougé")
    tirer(C, DEPART, 1, u"retour")

# déplacé seul, puis ses options validées : l'objet refait a un autre identifiant, il reste l'original
if OUTIL == "garde-corps":
    import json
    import gdl_garde_corps as G
    moi = [o for o in objets() if -6 < (boite(o.Geometry)[0] + boite(o.Geometry)[3]) / 2 < 10][0]
    geste(lambda: doc.Objects.Transform(moi.Id, va(0, 3), True))
    moi = doc.Objects.FindId(moi.Id)
    v, r = json.loads(moi.Attributes.GetUserString(core.USER_PARAMS)), {}
    geste(lambda: r.update(i=core.remplacer_instance(moi, G.spec(), dict(v, hauteur=v["hauteur"] + .1))))
    verifie(r["i"] is not None and lien(doc.Objects.FindId(r["i"])) == str(C).lower(), u"options validées : le lien est perdu")
    tirer(C, AUTRE, 1, u"options validées")
    verifie(boite(doc.Objects.FindId(r["i"]).Geometry)[1] < 1, u"options validées : l'original n'est pas revenu sur sa courbe")
    for _i in range(3):
        touche(doc.Undo)
    verifie(proches(vu(0), depart), u"options validées : trois Ctrl+Z ne rendent pas le départ")

# la copie faite sans que la veille la voie (fichier rouvert), puis la courbe d'origine tirée : reconnue quand même
moi = [str(o.Id) for o in objets() if -6 < (boite(o.Geometry)[0] + boite(o.Geometry)[3]) / 2 < 10]
G, CG = copier(moi, va(80), C, lambda f: f())
tirer(C, AUTRE, 1, u"copie non vue")
verifie(lien(porteur(G)) == str(CG).lower(), u"copie non vue : sa courbe n'est pas reconnue")
tirer(CG, en(AUTRE, 80), 1, u"copie non vue, sa courbe tirée")
verifie(proches(vu(4), grand), u"copie non vue : mal refaite")

# tournée d'un quart de tour avec sa courbe
q = va(100) * rg.Transform.Rotation(math.pi / 2, rg.Vector3d.ZAxis, rg.Point3d.Origin)
moi = [str(o.Id) for o in objets() if -6 < (boite(o.Geometry)[0] + boite(o.Geometry)[3]) / 2 < 10]
H, CH = copier(moi, q, C)
if OUTIL == "coussin":
    verifie(not lien(porteur(H)), u"coussin tourné : il devait être détaché")
else:
    verifie(lien(porteur(H)) == str(CH).lower(), u"copie tournée : sa courbe n'est pas reconnue")
    g = DEPART.Duplicate()
    g.Transform(q)
    tirer(CH, g, 1, u"copie tournée")

# objets posés avant la 0.5.4 : pas de place notée ; l'original est le plus près de la courbe
moi = [str(o.Id) for o in objets() if -6 < (boite(o.Geometry)[0] + boite(o.Geometry)[3]) / 2 < 10]
for i in moi:
    a = doc.Objects.FindId(System.Guid(i)).Attributes.Duplicate()
    a.DeleteUserString("Curiosity courbe place")
    doc.Objects.ModifyAttributes(System.Guid(i), a, True)
I, _c = copier(moi, va(120), None, lambda f: f())
la = vu(6)
tirer(C, DEPART, 1, u"objet d'avant, copié")
verifie(proches(vu(0), depart), u"objet d'avant, copié : l'original n'a pas suivi")
verifie(la == vu(6), u"objet d'avant, copié : la copie a bougé")

# courbe notée par un ancien outil, sans empreinte : la même clé, à la casse près ; rien ne bouge
for o in objets():
    a = o.Attributes.Duplicate()
    a.DeleteUserString(gdl_lien.CLE_COURBE)
    a.DeleteUserString(gdl_lien.CLE_EMPREINTE)
    a.SetUserString("Curiosity Courbe", str(C))
    doc.Objects.ModifyAttributes(o.Id, a, True)
fixe, n = etat(False), refaits[0]
r = gdl_lien.mettre_a_jour(doc)
verifie(etat(False) == fixe and r["regeneres"] == 0, u"CuriosityRegenerer a refait un objet sans empreinte")
geste(lambda: doc.Objects.Replace(C, AUTRE))
verifie(etat(False) == fixe, u"un objet sans empreinte a suivi")
print("%-12s %d essais, %d echec(s)" % (OUTIL, essais[0], len(fautes)))
System.Environment.Exit(1 if fautes else 0)
