# -*- coding: utf-8 -*-
"""« Avec cette courbe » : ce que le sélecteur propose d'après la sélection (docs/propositions.md).

    python3 -B tools/test_propositions.py [--calcul] [--page fichier.html] [formes au hasard, 240 par défaut]

1. les règles seules (gdl_propositions) : ordre, une carte par outil, huit au plus, lignes discrètes, sélection qui ne donne rien ;
2. la page du sélecteur, avec les contrôles factices de faux_eto : clic, clavier, recherche, retour au catalogue ;
3. avec le vrai RhinoCommon : chaque proposition est posée pour de bon, sur des formes types et au hasard. Rien de proposé ne doit
   être refusé (3 min ; --calcul saute cette partie). Rend 2 si elle n'a pas pu être faite."""
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import types

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
import test_vignettes as TV
import faux_eto as FE

sys.meta_path.insert(0, TV.Remplacant())
FE.installer()
cat, liste = TV.entrees()
import gdl_propositions as P
import gdl_picker

fautes, essais = [], [0]


def verifie(ok, texte):
    essais[0] += 1
    if not ok:
        fautes.append(texte)
        print("ÉCHEC : " + texte)


# ---- 1. règles
COURBE = dict(genre=P.COURBE, fermee=False, a_plat=True, plane=True, debout=False, dressee=False, verticale=False, brisee=True, droite=False, recoupe=False,
              longueur=4.0, en_plan=4.0, petit=1.5, grand=2.5, haut=0.0, largeur=2.9, z=0.0, dz=0.0, jour=0.7, sur_mur=False, scene=False, unite=u"mètres")


def s(**k):
    return dict(COURBE, **k)


def ferme(a, b, **k):
    return s(**dict(dict(fermee=True, rectangle=True, petit=min(a, b), grand=max(a, b), longueur=2 * (a + b), en_plan=2 * (a + b), aire=a * b, jour=0.0), **k))


def dresse(a, b, **k):
    return ferme(a, b, **dict(dict(a_plat=False, debout=True, dressee=True, haut=b, largeur=a, dz=b, z=1.0), **k))


def noms(r):
    return [c["choix"].partition(":")[0] if not c["choix"].startswith(("EMPRISE", "MUR-RIDEAU", "MAIN", "CUISINE:Î")) else c["choix"] for c in r["cartes"]]


connus = set(e["choix"] for e in liste)
for r in P.REGLES:
    verifie(r["choix"] in connus, "%s n'est pas dans le catalogue" % r["choix"])
    verifie(set(r["demande"]) <= set(P.CRITERES) and all(set(d) <= set(P.CRITERES) for d, _x in r["sinon"]), "%s : critère inconnu" % r["choix"])
    verifie(len(r["phrase"]) <= 100 and r["phrase"].endswith("."), "%s : phrase trop longue ou sans point" % r["choix"])

ORDRES = [
    ("courbe au sol de 4 m", s(), ["GARDE-CORPS", "BANQUETTE", "CUISINE", "MAIN:GDL_Escalier|courbe", "MOULURE", "VEGETATION"]),
    ("courbe à arcs", s(brisee=False), ["GARDE-CORPS", "BANQUETTE", "MAIN:GDL_Escalier|courbe", "MOULURE", "VEGETATION"]),
    ("ligne de 1,20 m", s(longueur=1.2, en_plan=1.2, droite=True), ["GARDE-CORPS", "BANQUETTE", "CUISINE", "MOULURE", "VEGETATION"]),
    ("ligne au plafond", s(z=2.6), ["MOULURE", "EMPRISE:luminaires_ligne", "GARDE-CORPS"]),
    ("rectangle 0,8 x 1,6 au sol", ferme(0.8, 1.6), ["PIEDS", "TAPIS", "CUISINE:Îlot"]),
    ("trémie 2 x 4", ferme(2, 4), ["MAIN:GDL_Escalier|tremie"]),
    ("salle 6 x 8", ferme(6, 8), ["EMPRISE:tables", "GARDE-CORPS", "EMPRISE:vegetation"]),
    ("rectangle dressé 0,6 x 0,8", dresse(0.6, 0.8), ["CADRE", "MOULURE"]),
    ("rectangle sur un mur", dresse(1.2, 1.4, sur_mur=True), ["FENETRE", "CADRE"]),
    ("rectangle au pied d'un mur", dresse(0.9, 2.1, sur_mur=True, au_pied=True), ["PORTE", "FENETRE"]),
    ("surface verticale", dict(genre=P.SURFACE, plane=True, debout=True, a_plat=False, petit=3.0, grand=5.0, haut=3.0, largeur=5.0, z=0.0, plantable=False, scene=False),
     ["MUR-RIDEAU:Mur-rideau", "RIDEAU", "MUR-RIDEAU:Boiseries", "EMPRISE:appliques", "EMPRISE:cadres"]),
    ("surface ondulée", dict(genre=P.SURFACE, plane=False, debout=True, a_plat=False, petit=3.0, grand=5.0, haut=3.0, largeur=5.0, z=0.0, plantable=False, scene=False),
     ["MUR-RIDEAU:Mur-rideau", "RIDEAU", "MUR-RIDEAU:Boiseries"]),
    ("mur en volume", dict(genre=P.VOLUME, solide=True, mur=True, dalle=False, petit=0.2, grand=5.0, haut=2.7, largeur=5.0, z=0.0, plantable=False, scene=False),
     ["FENETRE", "PORTE", "MUR-RIDEAU:Boiseries"]),
    ("points", dict(genre=P.POINTS, nombre=3), ["VEGETATION"]),
    ("salle et scène", dict(genre=P.PLUSIEURS, nombre=2, compte={P.COURBE: 2}, scene=True, fenetres=False, plantable=True), ["PARTERRE"]),
]
for nom, d, attendu in ORDRES:
    r = P.propositions(d, connus=connus)
    n = noms(r)
    verifie(n[:len(attendu)] == attendu, "%s : %s" % (nom, n))
    verifie(len(n) <= P.MAXI and len(set(n)) == len(n) and r["vide"] is None and r["titre"].startswith("Avec "), "%s : cartes %s" % (nom, n))
    verifie(len(r["presque"]) <= P.PRESQUE, "%s : %s" % (nom, r["presque"]))

# un outil à venir : une ligne, et il prend sa place ; une seconde du même outil ne fait pas de seconde carte
faux = [P.R(u"TAPIS:rond", u"Tapis", u"Un tapis au contour de la courbe.", P._avec(P.CONTOUR, petit=(0.5, 6.0)), 11),
        P.R(u"TAPIS:long", u"Tapis de couloir", u"Un tapis étroit.", P._avec(P.CONTOUR, petit=(0.5, 6.0)), 90)]
n = noms(P.propositions(ferme(1.5, 2.5), regles=P.REGLES + faux))
verifie(n[0] == "TAPIS" and n.count("TAPIS") == 1, "tapis en une ligne : %s" % n)
# refus de l'outil : la carte disparaît, la raison reste
r = P.propositions(s(), essai=lambda c: u"trop serrée" if c.startswith("BANQUETTE") else None)
verifie("BANQUETTE" not in noms(r) and r["presque"] == [u"Banquette : trop serrée."], "refus de l'outil : %s" % r["presque"])
# dernier type posé, s'il existe encore
r = P.propositions(s(), {"GARDE-CORPS": "GARDE-CORPS:Disparu"}, connus=connus)
verifie(r["cartes"][0]["choix"] == "GARDE-CORPS:Panneaux", "type disparu repris")
autre = next(c for c in sorted(connus) if c.startswith("GARDE-CORPS:") and c != "GARDE-CORPS:Panneaux")
verifie(P.propositions(s(), {"GARDE-CORPS": autre}, connus=connus)["cartes"][0]["choix"] == autre, "dernier type non repris")
for nom, d, mot in (("courte", s(longueur=1.2, en_plan=1.2), u"2,50 m de long"), ("presque fermée", s(jour=0.05, petit=1.0, grand=2.0), u"fermer la courbe"),
                    ("pas tout à fait à plat", s(a_plat=False, dz=0.12), u"12 cm"), ("salle sans scène", ferme(9, 12), u"ligne de scène")):
    r = P.propositions(d)
    verifie(any(mot in l for l in r["presque"]), "%s : %s" % (nom, r["presque"]))
for nom, d, mot in (("verticale", s(verticale=True, a_plat=False, droite=True), u"verticale"), ("minuscule", s(longueur=0.004, en_plan=0.004, petit=0.002, grand=0.003), u"4,0 mm"),
                    ("bloc", dict(genre=P.AUTRE, quoi=u"ce bloc"), u"ce bloc"), ("ensemble", dict(genre=P.PLUSIEURS, nombre=2, compte={P.VOLUME: 2}, scene=False), u"un objet à la fois")):
    r = P.propositions(d)
    verifie(not r["cartes"] and mot in r["vide"][0] and len(r["vide"][1]) > 20, "%s : %s" % (nom, r["vide"]))
verifie(P.se_croise([(0, 0), (2, 2), (2, 0), (0, 2), (0, 0)], True) and not P.se_croise([(0, 0), (2, 0), (2, 2), (0, 2), (0, 0)], True), "croisement")

# ---- 2. page du sélecteur
gdl_picker._images = lambda c={"": 0}: c
fiches = dict((e["choix"], e) for e in liste)


def fenetre(d):
    p = P.propositions(d, connus=connus) if d else None
    for c in p["cartes"] if p else ():
        c["entree"] = fiches[c["choix"]]
    w = gdl_picker.Picker(liste, None, u"Poser", propositions=p)
    if p:
        w.props.Size = FE.Size(1196, 660)
        w.props.page()
    return w, p


souris = lambda x, y: types.SimpleNamespace(Location=types.SimpleNamespace(X=x, Y=y), Handled=False)
w, p = fenetre(None)
verifie(w.props is None and w.milieu.Content is w.corps and not hasattr(w, "bascule"), "sans sélection, la fenêtre change")
w._valider()
memoire = []
gdl_picker.ecrire_memoire = lambda *a: memoire.append(a)
pages = []
for nom, d, _a in ORDRES + [("rien", s(verticale=True, a_plat=False, droite=True), 0)]:
    w, p = fenetre(d)
    pages.append((w, nom))
    z = w.props.zones
    verifie(w.sur_selection and len(z) == len(p["cartes"]) and w.ok.Enabled == bool(z), nom + " : page")
    verifie(all(x >= 0 and x + l <= 1196 and y + h <= 660 for x, y, l, h, _c in z), "%s : carte hors de la fenêtre" % nom)
    for l, h in ((796, 430), (1800, 1000)):
        verifie(all(x + a <= l + 1 for x, y, a, b, _c in w.props.placer(l, h)), "%s : carte hors de %d" % (nom, l))
    if not z:
        continue
    x, y, l, h, _c = z[-1]
    w.props.MouseDown(w.props, souris(x + 5, y + 5))
    w.props.MouseUp(w.props, souris(1, 1))
    verifie(w.result is None, nom + " : relâché ailleurs, posé quand même")
    w.props.MouseDown(w.props, souris(x + 5, y + 5))
    w.props.MouseUp(w.props, souris(x + 5, y + 5))
    verifie(w.result == p["cartes"][-1]["choix"] and p.get("pris"), "%s : clic, %s" % (nom, w.result))
verifie(not memoire, "une proposition ne change pas la catégorie retenue")
w, p = fenetre(s())
w.recherche.Text = u"tilleul"
verifie(not w.sur_selection and w.milieu.Content is w.corps and w.entree is not None, "la recherche va dans le catalogue")
w._valider()
verifie(w.result == w.entree["choix"] and not p.get("pris") and memoire, "pose depuis le catalogue")
w.recherche.Text = u""
verifie(w.sur_selection and w.milieu.Content is w.props, "recherche effacée : retour à la sélection")
w.bascule.Click(w.bascule, None)
verifie(not w.sur_selection and w.bascule.Text == u"Avec cette courbe", "tout le catalogue")
w.bascule.Click(w.bascule, None)
for touche, rang in (("Right", 1), ("Down", 4 if len(w.props.zones) > 6 else 4), ("Left", 3)):
    w.props.KeyDown(w.props, types.SimpleNamespace(Key=touche, Handled=False))
    verifie(w.props.courante == rang, "clavier %s : %d" % (touche, w.props.courante))
w.props.KeyDown(w.props, types.SimpleNamespace(Key="Enter", Handled=False))
verifie(w.result == p["cartes"][3]["choix"], "Entrée")
if "--page" in sys.argv:
    del gdl_picker._images
    c = {"": 0}
    gdl_picker._images = lambda: c
    with io.open(sys.argv[sys.argv.index("--page") + 1], "w", encoding="utf-8") as f:
        f.write(FE.page(pages))

# ---- 3. pose avec le vrai RhinoCommon
import hors_rhino
manque = hors_rhino.manque() or ("--calcul" in sys.argv and u"demandé") or None
if manque:
    print("SAUTÉ : pose avec RhinoCommon (%s)" % manque)
else:
    total = next((int(a) for a in sys.argv[1:] if a.isdigit()), 240)
    dossier = tempfile.mkdtemp()
    lances = []
    for i in range(3):
        f = os.path.join(dossier, "%d.json" % i)
        lances.append((f, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "propositions.py"), RACINE, str(total // 3), str(i), f],
                                           stdout=io.open(f + ".log", "w"), stderr=subprocess.STDOUT)))
        time.sleep(2)
    poses = non = 0
    for f, l in lances:
        l.wait()
        r = json.load(io.open(f, encoding="utf-8")) if os.path.exists(f) else {"formes": [], "hasard": []}
        verifie(r.get("fini"), "banc arrêté en route : %s" % f)
        for e in r["formes"] + r["hasard"]:
            verifie("erreur" not in e, "%s : %s" % (e["nom"], e.get("erreur")))
            for a in e["attendus"]:
                verifie(any(c.startswith(a) for c in e.get("cartes", ())), "%s : %s n'est pas proposé (%s)" % (e["nom"], a, e.get("cartes")))
            for c, v in e["poses"].items():
                verifie(not v.startswith("REFUS"), "%s (%s) : %s proposé puis refusé : %s" % (e["nom"], e.get("detail"), c, v))
                non, poses = non + v.startswith("non"), poses + (not v.startswith(("non", "REFUS")))
        for t, (vrai, note) in r.get("groupes", {}).items():
            verifie(all(abs(a - b) < 0.005 for a, b in zip(vrai, note)), "gdl_disposer.TAILLE_GROUPE[%s] : %s au lieu de %s" % (t, note, vrai))
        if r.get("grosse"):
            print("Lecture : " + ", ".join("%s en %s s" % (k, v) for k, v in sorted(r["grosse"].items()) if k != "sur_mur"))
            verifie(r["grosse"]["sur_mur"] and max(v for v in r["grosse"].values()) < 2.0, "grosse sélection : %s" % r["grosse"])
    print("%d propositions posées, %d non jugées hors de Rhino" % (poses, non))
print("%d contrôles, %d échec(s)" % (essais[0], len(fautes)))
sys.exit(1 if fautes else 2 if manque and "--calcul" not in sys.argv else 0)
