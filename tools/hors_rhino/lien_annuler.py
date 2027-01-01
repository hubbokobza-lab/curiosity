# -*- coding: utf-8 -*-
# ruff: noqa: F821  (noms définis par le fichier exécuté au-dessus : banc.py ou lien_annuler.py)
"""Objets liés à leur courbe : un geste, UN Ctrl+Z, UN Ctrl+Maj+Z, avec la vraie annulation de Rhino, sans ouvrir Rhino.

    python3 -B tools/hors_rhino.py tools/hors_rhino/lien_annuler.py <dossier du code> <outil>

Lancé par tools/test_lien_annuler.py, un outil à la fois. Après chaque geste, l'essai fait ce que fait le plugin (plugin/Curiosity.cs) : il range
les courbes remplacées, coupe l'enregistrement et lance gdl_lien_maj.py ; puis la veille passe, comme au repos (dans les deux ordres). L'état entier
du document est comparé avant, après, annulé, refait. Les événements d'objets ne partent pas dans un document sans fenêtre : l'essai les donne à la
veille ; ceux d'annulation sont les vrais. Le clavier, le Gumball et l'ordre réel des événements restent à voir dans Rhino."""
from __future__ import division, print_function
import hashlib
import io
import os
import sys
CODE, OUTIL = sys.argv[1:3]
sys.argv[1:] = [CODE, "-", "-"]
ICI = os.path.join(CODE, "tools", "hors_rhino", "banc.py")
exec(compile(open(ICI).read().split("def main(")[0].replace("# -*- coding: utf-8 -*-", ""), ICI, "exec"))
preparer()

import Rhino
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import scriptcontext as sc
import System
import gdl_core as core
import gdl_document
import gdl_lien

doc = sc.doc
doc.ModelUnitSystem = Rhino.UnitSystem.Centimeters
gdl_document.actif = lambda: doc
k = core.unit_factor(doc)
fautes, essais = [], [0]
core.ask_options = lambda s, v, d, *a: s["constrain"](v) if s.get("constrain") else v      # la fenêtre, validée telle quelle


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)
        print("ECHEC : " + (OUTIL + " : " + texte).encode("utf-8"))


pt = lambda x, y, z=0.0: rg.Point3d(x * k, y * k, z * k)
ligne = lambda *P: rg.PolylineCurve([pt(*p) for p in P])
va = lambda x, y=0.0: rg.Transform.Translation(x * k, y * k, 0)
pan = lambda *P: rg.Brep.CreatePlanarBreps(ligne(*(P + P[:1])), 0.01)[0]
ajoute = lambda g: doc.Objects.AddCurve(g) if isinstance(g, rg.Curve) else doc.Objects.AddBrep(g)
n3 = lambda v: round(float(str(v)), 3)


# ----------------------------------------------------------------------------
# Les outils : poser(identifiant de l'entrée) ; formes d'entrée : départ, autre, impossible
# ----------------------------------------------------------------------------
def _escalier(c):
    import escalier as es
    import escalier_plan as ep
    s = es.spec_courbe()
    o, pts = es.lire_foulee(doc, doc.Objects.FindId(c).Geometry)
    v = core.defaults_of(s["tabs"], s["general"])
    v["forme"], v["_foulee"] = ep.COURBE, pts
    v = es.constrain(v, "")
    i, _n = core.definition_propre(doc, s, v)
    a = rdo.ObjectAttributes()
    core._tag(a, s, v)
    gdl_lien.lier(doc, a, c)
    return getattr(gdl_lien, "poser", lambda d, *q: d.Objects.AddInstanceObject(*q))(doc, i, rg.Transform.Translation(rg.Vector3d(o)), a)


def _garde_corps(c):
    import gdl_garde_corps as G
    G.rs.MessageBox = lambda *a: None
    return G.creer(dict(G.spec(), apres_options=lambda v, d: v), c)


def _ilot(c):
    import gdl_cuisine as K
    K.rs.MessageBox = lambda *a: print(a[0])
    return K.creer(K.spec(K.ILOT), c, {})


def _cuisine(c):
    import gdl_cuisine as K
    K.rs.MessageBox = lambda *a: print(a[0])
    return K.creer(K._spec_preset(u"CUISINE:Complète"), c, {})


def _tapis(c):
    import gdl_tapis as T
    plan, q = T.contour_de(doc.Objects.FindId(c).Geometry, doc)
    a = rdo.ObjectAttributes()
    gdl_lien.lier(doc, a, c)
    return T.placer(doc, T.reglages("uni", format="libre", **q), plan, None, a)


def _coussin(c):
    import gdl_coussin as CO
    s = CO.spec()
    if not SOL:
        SOL.append(doc.Objects.AddBrep(rg.Box(rg.BoundingBox(pt(-9, -9, -.2), pt(199, 9, 0))).ToBrep()))
    T, ko = CO.taches_de(doc, [doc.Objects.FindId(c)], [doc.Objects.FindId(SOL[0])], dict(core.defaults_of(s["tabs"], s["general"]), finesse="legere"))
    r = CO.executer(doc, T, False)
    return r["faits"][0]


def _rideau(c):
    import gdl_rideau_tissu as R
    R.rs.MessageBox = lambda *a: print(a[0])
    if not SOL:
        SOL.append(doc.Objects.AddBrep(pan((-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0))))
    return R.creer(R.spec(), (c, None, str(SOL[0])), {"chute": "calculee"})


def _banquette(c):
    import gdl_banquette as Q
    return Q.poser(doc, c, Q.spec(), None, False)


def _mur(c):
    import curiosity
    return curiosity.poser("mur-rideau", c, hauteurs="1.4" if k == 1 else "%g" % (1.4 * k))[0]


def _boiseries(c):
    import curiosity
    return curiosity.poser("mur-rideau:Boiseries", c)[0]


def libre(*tires):
    """Surface de 4 x 4 points de contrôle ; tires : (rang, x, y, z) des points déplacés dans l'espace."""
    P = [pt(1.5 * i, 0, 1.0 * j) for i in range(4) for j in range(4)]
    for r, x, y, z in tires:
        P[r] = P[r] + rg.Vector3d(x * k, y * k, z * k)
    return rg.NurbsSurface.CreateFromPoints(P, 4, 4, 3, 3).ToBrep()


def _curiosity(outil):
    def f(c):
        import curiosity
        return System.Guid(str(curiosity.poser(outil, str(c))[0]))
    return f


def _parterre(c):
    import curiosity
    if not SOL:
        SOL.append(doc.Objects.AddCurve(ligne((3, 1), (9, 1))))
    return System.Guid(str(curiosity.poser("parterre", (str(c), str(SOL[0])))[0]))


def _banquette(c):
    import gdl_banquette as Q
    return Q.poser(doc, c, Q.spec(u"Art déco cannelée"), None, False)


def _tour(c):
    import curiosity
    p = doc.Objects.FindId(c).Geometry.PointAtStart
    return System.Guid(str(curiosity.poser("profil:courbe", str(c), axe=(p.X - .03 * k, p.Y, p.Z))[0]))


SOL = []
rect = lambda a, b: ligne((0, 0), (a, 0), (a, b), (0, b), (0, 0))
SEMES = ("vegetation", "emprise", "parterre")
carre = lambda a, z=0.0: ligne((0, 0, z), (a, 0, z), (a, .5, z), (0, .5, z), (0, 0, z))
OUTILS = {
    "escalier": (_escalier, ligne((0, 0), (2.24, 0), (2.24, 2.24)), ligne((0, 0), (2.8, 0), (2.8, 2.8)), ligne((0, 0), (1.3, 0))),
    "garde-corps": (_garde_corps, ligne((0, 0), (3, 0)), ligne((0, 0), (4, 0), (4, 2)), None),
    "cuisine": (_cuisine, ligne((0, 0), (3.6, 0), (3.6, 2.4)), ligne((0, 0), (4.2, 0), (4.2, 2.4)), ligne((0, 0), (.2, 0))),
    "ilot": (_ilot, ligne((0, 0), (2.7, 0), (2.7, 1.1), (0, 1.1), (0, 0)), ligne((0, 0), (3.6, 0), (3.6, 1.2), (0, 1.2), (0, 0)), ligne((0, 0), (2.7, 0), (2.7, .2), (0, .2), (0, 0))),
    "banquette": (_banquette, ligne((0, 0), (3, 0), (3, 2)), ligne((0, 0), (4, 0), (4, 2.5)), ligne((0, 0), (.2, 0))),
    "tapis": (_tapis, ligne((0, 0), (2, 0), (2, 1.4), (0, 1.4), (0, 0)), ligne((0, 0), (3, 0), (3, 1.4), (0, 1.4), (0, 0)), ligne((0, 0), (2, 0))),
    "coussin": (_coussin, carre(.5, .3), carre(.65, .3), ligne((0, 0, .3), (.5, 0, .3))),
    "rideau": (_rideau, pan((0, 0, .02), (1.8, 0, .02), (1.8, 0, 2.5), (0, 0, 2.5)), pan((0, 0, .02), (2.4, 0, .02), (2.4, 0, 2.5), (0, 0, 2.5)), pan((0, 0, 0), (2, 0, 0), (2, 1, 2.6), (0, 1, 2.6))),
    "banquette": (_banquette, ligne((0, 0), (2.4, 0), (2.4, 2)), ligne((0, 0), (3, 0), (3, 2)), ligne((0, 0), (.1, 0))),
    "mur-rideau": (_mur, libre(), libre((6, 0, -1, 0), (15, .2, 1, .2)), pan((0, 0, 0), (.04, 0, 0), (.04, 0, 3), (0, 0, 3))),
    "boiseries": (_boiseries, libre(), libre((6, 0, -1, 0), (15, .2, 1, .2)), pan((0, 0, 0), (.04, 0, 0), (.04, 0, 3), (0, 0, 3))),
    "vegetation": (_curiosity("vegetation:lavande"), rect(5, 3), ligne((0, 0), (5, 0), (7, 4), (0, 3), (0, 0)), ligne((0, 0), (5, 0), (5, 3))),
    "emprise": (_curiosity("emprise:tables"), rect(9, 7), ligne((0, 0), (9, 0), (12, 9), (0, 7), (0, 0)), rect(.3, .2)),
    "tour": (_tour, ligne((.03, 0, 0), (.05, 0, .3), (.03, 0, .7)), ligne((.03, 0, 0), (.07, 0, .3), (.04, 0, .9)), ligne((.03, 0, 0), (.05, 0, .3), (.03, 0, .7), (.03, 0, 0))),
    "parterre": (_parterre, rect(12, 15), ligne((0, 0), (12, 0), (16, 19), (0, 15), (0, 0)), rect(1, .5)),
}
poser, DEPART, AUTRE, IMPOSSIBLE = OUTILS[OUTIL.partition("-deplace")[0]]


# ----------------------------------------------------------------------------
# Le document, le plugin, le clavier
# ----------------------------------------------------------------------------
def tous():
    st = rdo.ObjectEnumeratorSettings()
    st.HiddenObjects = True
    return list(doc.Objects.GetObjectList(st))


est_objet = lambda o: o.ObjectType == rdo.ObjectType.InstanceReference or bool(o.Attributes.GetUserString(gdl_lien.MARQUE_MUR))     # une pièce de mur peut être un volume


objets = lambda: [o for o in tous() if est_objet(o)]


def boite(g):
    b = g.GetBoundingBox(True)
    return [n3(getattr(p, c) / k) for p in (b.Min, b.Max) for c in "XYZ"]


def etat(courbes=True):
    out = []
    for o in tous():
        if est_objet(o):
            if o.ObjectType != rdo.ObjectType.InstanceReference:
                out.append(["objet", str(o.Id), o.Attributes.GetUserString("Curiosity Mur-rideau Rôle"), boite(o.Geometry), o.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE)])
                continue
            d = o.InstanceDefinition
            G = [] if d is None or d.IsDeleted else sorted(boite(q.Geometry) for q in d.GetObjects())
            out.append(["objet", str(o.Id), [n3(o.InstanceXform[i, j]) for i in range(3) for j in range(4)], boite(o.Geometry), len(G) or "VIDE", hashlib.md5(repr(G)).hexdigest(),
                        hashlib.md5((o.Attributes.GetUserString(core.USER_PARAMS) or "").encode("utf-8")).hexdigest(), o.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE)])
        elif courbes:
            out.append(["entree", str(o.Id), gdl_lien.empreinte(o.Geometry)])
    return sorted(out, key=repr)


def veille():
    import gdl_menuiserie
    return sc.sticky.get(gdl_menuiserie.VEILLE)


refaits, ORDRE = [0], [0]
_vrai = gdl_lien.mettre_a_jour


def _compte(*a, **m):
    r = _vrai(*a, **m)
    refaits[0] += r["regeneres"]
    DERNIER[:] = [r]
    return r


DERNIER = []
gdl_lien.mettre_a_jour = _compte


def plugin(ids):
    """plugin/Curiosity.cs, LienCourbes.Traiter."""
    if not ids:
        return
    doc.Strings.SetString("Curiosity", "courbes_modifiees", ";".join(ids))
    avant, doc.UndoRecordingEnabled = doc.UndoRecordingEnabled, False
    try:
        f = os.path.join(CODE, "rhino", "gdl_lien_maj.py")
        exec(compile(open(f).read().replace("# -*- coding: utf-8 -*-", ""), f, "exec"), {"__name__": "__main__", "__file__": f})
    finally:
        doc.UndoRecordingEnabled = avant


def repos(ids):
    ORDRE[0] += 1
    if ORDRE[0] % 2:
        plugin(ids)
    for _i in (1, 2):
        if veille() is not None:
            veille().faire()
    if not ORDRE[0] % 2:
        plugin(ids)
        if veille() is not None:
            veille().faire()


def entrees():
    suivis = (doc.Strings.GetValue("Curiosity", "courbes_liees") or "").lower()        # un meuble qui porte des coussins est suivi aussi
    return dict((str(o.Id), (o, gdl_lien.empreinte(o.Geometry))) for o in tous() if not est_objet(o) or str(o.Id).lower() in suivis)


def remplacees(avant):
    """Les entrées suivies dont la forme a changé : ce que l'événement « remplacé » dirait au plugin."""
    suivies = (doc.Strings.GetValue("Curiosity", "courbes_liees") or "").lower()
    return [i for i, (o, e) in entrees().items() if i.lower() in suivies and i in avant and avant[i][1] != e]


def geste(f):
    avant, la = entrees(), set(str(o.Id) for o in objets())
    r = doc.BeginUndoRecord("geste")
    out = f()
    ids = remplacees(avant)
    if veille() is not None:
        for i in ids:
            o = doc.Objects.FindId(System.Guid(i))
            veille().remplacer(o, doc, o.Id) if hasattr(veille(), "remplacer") else veille().noter(o, doc)
        for o in objets():
            if str(o.Id) not in la:
                veille().noter(o, doc)         # événement « ajouté »
    doc.EndUndoRecord(r)
    repos(ids)
    return out


def touche(f):
    """Ctrl+Z, Ctrl+Maj+Z ; rien ne doit être recalculé."""
    avant, n = entrees(), refaits[0]
    f()
    if doc.CurrentUndoRecordSerialNumber:
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)
    repos(remplacees(avant))
    verifie(refaits[0] == n, u"un objet est refait pendant une annulation")


def essai(nom, f, combien=1):
    avant, n = etat(), refaits[0]
    geste(f)
    apres = etat()
    verifie(refaits[0] - n == combien, u"%s : %d objet(s) refait(s) au lieu de %d" % (nom, refaits[0] - n, combien))
    verifie(not any("VIDE" in e for e in apres), nom + u" : un objet a perdu son bloc")
    for tour in (1, 2):
        touche(doc.Undo)
        verifie(etat() == avant, u"%s : un Ctrl+Z ne suffit pas (tour %d, %d objets au lieu de %d)" % (nom, tour, len(etat()), len(avant)))
        touche(doc.Redo)
        verifie(etat() == apres, u"%s : un Ctrl+Maj+Z ne suffit pas (tour %d, %d objets au lieu de %d)" % (nom, tour, len(etat()), len(apres)))
    return avant, apres


if OUTIL == "coussin-deplace":
    f = os.path.join(CODE, "tools", "hors_rhino", "coussin_deplacement.py")
    exec(compile(io.open(f, encoding="utf-8").read().replace("# -*- coding: utf-8 -*-", ""), f, "exec"))

S = {}
poser_ = lambda: S.update(o=poser(S["c"]))
vide = etat()
geste(lambda: S.update(c=ajoute(DEPART)))
geste(poser_)
verifie(S["o"] is not None and len(objets()) > 0, u"rien de posé")
pose = etat()

essai(u"courbe seule", lambda: doc.Objects.Replace(S["c"], AUTRE))
essai(u"courbe déplacée", lambda: doc.Objects.Transform(S["c"], va(1, 2), True))


def ensemble():
    for o in objets():
        doc.Objects.Transform(o.Id, va(0, 2), True)
    doc.Objects.Transform(S["c"], va(0, 2), True)
    if OUTIL == "parterre":
        doc.Objects.Transform(SOL[0], va(0, 2), True)        # la scène va avec la salle


a, b = essai(u"courbe et objet ensemble", ensemble)
verifie(len(a) == len(b) and all(n3(y[3][1] - x[3][1]) == 2 for x, y in zip(sorted(e for e in a if e[0] == "objet"), sorted(e for e in b if e[0] == "objet"))) or OUTIL in ("ilot", "cuisine"), u"courbe et objet ensemble : mal placés")

# une autre chose dessinée entre deux gestes, puis tout annulé jusqu'avant la pose, et tout refait
geste(lambda: doc.Objects.AddCurve(ligne((30, 0), (31, 0))))
geste(lambda: doc.Objects.Replace(S["c"], DEPART))
fin, n = etat(), 0
while tous() and n < 12:
    touche(doc.Undo)
    n += 1
    if n == 5:
        verifie(etat() == pose, u"cinq gestes, cinq Ctrl+Z : l'objet posé n'est pas revenu")
verifie(n == 7 and not [e for e in etat() if e[0] == "objet"], u"Ctrl+Z jusqu'avant la pose : %d fois, %d objet(s) restent" % (n, len(objets())))
for _i in range(7):
    touche(doc.Redo)
verifie(etat() == fin, u"tout refait : le dessin de la fin n'est pas revenu")

# deux objets sur la même courbe
geste(poser_)
nb = len(objets())
essai(u"deux objets sur la courbe", lambda: doc.Objects.Replace(S["c"], AUTRE), 2)
verifie(len(objets()) == nb or OUTIL in ("ilot", "cuisine", "mur-rideau", "boiseries"), u"deux objets sur la courbe : %d pièces au lieu de %d" % (len(objets()), nb))

# forme refusée : rien ne change, un Ctrl+Z rend la courbe, un Ctrl+Maj+Z la refuse de nouveau sans rien faire
if IMPOSSIBLE is not None:
    fixe = etat(False)
    essai(u"forme refusée", lambda: doc.Objects.Replace(S["c"], IMPOSSIBLE), 0)
    verifie(etat(False) == fixe, u"forme refusée : l'objet a changé")
    touche(doc.Undo)
    essai(u"après un refus", lambda: doc.Objects.Replace(S["c"], DEPART), 2)

# Échap au milieu d'un calcul long : l'ancien objet reste entier, rien ne repart tout seul, un Ctrl+Z rend la courbe
if OUTIL in ("rideau", "coussin"):
    import gdl_coussin
    import gdl_rideau_tissu
    arrets, vrais = [0], (gdl_rideau_tissu.calcul, gdl_coussin.File.avance)

    def stop(*a):
        arrets[0] += 1
        if OUTIL == "rideau":
            raise gdl_rideau_tissu.RT.Refus(u"calcul arrêté.")
        if a[0].i == 2:                    # le premier coussin est fini, on arrête pendant le second
            raise gdl_coussin.Arret()

    gdl_rideau_tissu.calcul, gdl_coussin.File.avance = stop, stop
    essai(u"Échap", lambda: doc.Objects.Replace(S["c"], AUTRE), 0 if OUTIL == "rideau" else 1)
    n = arrets[0]
    repos([])
    verifie(n > 0 and arrets[0] == n, u"Échap : le calcul repart tout seul")
    gdl_rideau_tissu.calcul, gdl_coussin.File.avance = vrais
    touche(doc.Undo)

# un geste qui entraîne deux de nos pas (une fenêtre et un autre objet sur la même courbe) : toujours un seul Ctrl+Z
avant = etat()
c = [doc.BeginUndoRecord("geste")]
doc.Objects.AddCurve(ligne((40, 0), (41, 0)))
doc.EndUndoRecord(c[0])
for i in (1, 2):
    c.append(doc.BeginUndoRecord("suite"))
    doc.Objects.AddCurve(ligne((40, i), (41, i)))
    doc.EndUndoRecord(c[-1])
    if hasattr(veille(), "apparier"):
        veille().apparier(doc.RuntimeSerialNumber, int(c[-1]), int(c[0]))
apres = etat()
for tour in (1, 2):
    touche(doc.Undo)
    verifie(etat() == avant, u"deux suites pour un geste : un Ctrl+Z ne suffit pas (tour %d)" % tour)
    touche(doc.Redo)
    verifie(etat() == apres, u"deux suites pour un geste : un Ctrl+Maj+Z ne suffit pas (tour %d)" % tour)

# courbe effacée : l'objet reste ; un Ctrl+Z la rend, et elle est suivie de nouveau
fixe = etat(False)
essai(u"courbe effacée", lambda: doc.Objects.Delete(S["c"], True), 0)
verifie(etat(False) == fixe, u"courbe effacée : l'objet a changé")
touche(doc.Undo)
essai(u"courbe rendue, puis tirée", lambda: doc.Objects.Transform(S["c"], va(.5), True), 2)

# copies : l'objet copié seul ne bouge plus ; copiés avec leur entrée, original et copie suivent chacun la leur
if OUTIL in SEMES:
    sur = lambda g: [e for e in etat() if e[1] == str(g)]
    seul, paire, avec = [], [], {}
    geste(lambda: seul.append(doc.Objects.Transform(S["o"], va(0, 60), False)))

    def copie():
        for i in [S["c"]] + SOL:
            avec[str(i)] = doc.Objects.Transform(i, va(60), False)
        paire.append(doc.Objects.Transform(S["o"], va(60), False))
    geste(copie)
    a0, b0 = sur(seul[0]), sur(paire[0])
    # trois : les deux objets de l'original, et la copie, rattachée à sa propre entrée sans bouger
    essai(u"original tiré, copies en place", lambda: doc.Objects.Transform(S["c"], va(0, .5), True), 3)
    verifie(sur(seul[0]) == a0, u"copie seule : elle a bougé avec l'original")
    verifie([e[2:6] for e in sur(paire[0])] == [e[2:6] for e in b0], u"copie avec son entrée : elle a bougé avec l'original")
    o0 = sur(S["o"])
    essai(u"entrée copiée tirée", lambda: doc.Objects.Transform(avec[str(S["c"])], va(0, .5), True), 1)
    verifie(sur(S["o"]) == o0, u"entrée copiée tirée : l'original a bougé")
    verifie(sur(paire[0]) != b0, u"entrée copiée tirée : sa copie n'a pas suivi")
print("%-12s %d essais, %d echec(s)" % (OUTIL, essais[0], len(fautes)))
System.Environment.Exit(1 if fautes else 0)
