# -*- coding: utf-8 -*-
"""Les vraies fenêtres d'options, construites et manipulées sans Rhino (contrôles factices de faux_eto) : aucun réglage perdu ni montré
deux fois, valeurs rendues telles quelles, onglets, images, lignes repliées, contrôle et phrases sous les champs, unités.
Lancer : python3 -B tools/test_fenetres.py [--page dossier : les fenêtres en pages HTML, à regarder dans un navigateur]"""
import contextlib
import io
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV
import faux_eto as FE

sys.meta_path.insert(0, TV.Remplacant())
FE.installer()
source = io.open(os.path.join(TV.RACINE, "tools", "test_reglages.py"), encoding="utf-8").read()
R = {"__file__": os.path.join(TV.RACINE, "tools", "test_reglages.py"), "__name__": "fiches"}
exec(compile(source[:source.index("class Expander")], "test_reglages", "exec"), R)
fiches = R["fiches"]()          # avant ces imports : elle recharge les modules
import gdl_apercu
import gdl_core as core
import gdl_habillage as H
import gdl_picker

gdl_picker._images = lambda c={}: c
fautes, n_fen, n_clics = [], 0, 0


def controle(ok, quoi):
    if not ok:
        fautes.append(quoi)


class Vue(FE.Panel):
    def set_geometry(self, g):
        pass

    def page(self):
        return '<div class="vue" style="%s">aperçu 3D</div>' % self.boite()


def vue(cote=340):
    v = Vue()
    v.Size = FE.Size(cote, cote)
    return v


gdl_apercu.creer = vue


def ouvrir(s, vals=None, k=100.0, unite="cm", type_=None):
    """Fenêtre d'une fiche, comme gdl_core.ask_options. Les erreurs avalées y sont imprimées : relevées plus bas."""
    vals = dict(core.defaults_of(s["tabs"], s["general"]), **(vals or {}))
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        d = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], vals, k, unite, s["constrain"], lambda v: [], type_, H.pour(s))
    d.messages = sortie
    return d


# ce que la commande ajoute avant d'ouvrir la fenêtre : la ligne de foulée, le rectangle
TRACE = {"MAIN:GDL_Escalier|courbe": {"forme": "courbe", "_foulee": [(0.0, 0.0), (3.0, 0.0), (3.0, 2.4)]},
         "MAIN:GDL_Escalier|tremie": {"forme": "tremie", "_tremie": (4.6, 2.4)}}


def dans(d, f, *a):
    with contextlib.redirect_stdout(d.messages):
        return f(*a)


def visible(d, c, parents):
    while c is not None:
        if not c.Visible:
            return False
        c = parents.get(id(c))
    return True


def montres(d):
    """Noms des réglages dont le champ se voit, onglet ouvert compris."""
    parents = {}

    def descendre(c):
        for e in c.enfants():
            parents[id(e)] = c
            descendre(e)
    descendre(d)
    return [n for n, c in d.ctrl.items() if id(c) in parents and visible(d, c, parents)], parents


def noms(s):
    return [p.name for p in list(s["general"]) + [q for _t, ps in s["tabs"] for q in ps] if p.kind != "title"]


def egales(a, b):
    try:
        return abs(float(a) - float(b)) < 6e-4
    except (TypeError, ValueError):
        return a == b


vues = set()
for outil, objet, s in fiches:
    clef = (outil, objet) if not outil.startswith("MOBILIER") else (outil, tuple(p.name for p in s["general"]))
    if clef in vues:
        continue
    vues.add(clef)
    n_fen += 1
    try:
        d = ouvrir(s, TRACE.get(objet))
    except Exception as ex:
        import traceback
        fautes.append("%s : la fenêtre ne s'ouvre pas : %s" % (objet, traceback.format_exc().splitlines()[-3:]))
        continue
    dehors, parents = montres(d)
    manque = [n for n in noms(s) if n not in d.ctrl]
    controle(not manque, "%s : réglages sans champ : %s" % (objet, manque))
    controle(all(id(c) in parents for c in d.ctrl.values()), "%s : champs hors de la fenêtre (jamais rendus à la fermeture)" % objet)
    places = [n for p in d.pages for n in p[3]]
    controle(len(places) == len(set(places)), "%s : réglage dans deux onglets" % objet)
    # tout onglet s'ouvre, et y montre ses réglages qui ont un effet
    for i, p in enumerate(d.pages):
        dans(d, d._ouvrir, i)
        vus = set(montres(d)[0])
        images = set(d.habits["images_dans"])
        attendus = set(n for n in p[3] if n in d.ctrl) - d.sans - images
        controle(attendus <= vus, "%s, %s : réglages invisibles : %s" % (objet, p[0], sorted(attendus - vus)))
    # la fenêtre rend ce qu'on lui a donné, et recalculer ne change plus rien
    avant = dict(d.values)
    apres = dans(d, d._apply_constrain)
    for n in noms(s):
        controle(egales(avant.get(n), apres.get(n)), "%s : %s change sans qu'on y touche (%r, %r)" % (objet, n, avant.get(n), apres.get(n)))
    # chaque image se choisit
    im = d.habits["images"]
    if im:
        for v, lab, fichier, dessin in im["choix"]:
            controle(dessin or os.path.exists(fichier), "%s : %s sans image" % (objet, lab))
            n_clics += 1
            dans(d, [c for c in d.repetes if c.choix is im["choix"]][0].choisir, v)
            dans(d, d._refresh, None, None)
            controle(im["courant"](d.values) == v, "%s : image « %s » cliquée, montrée : %s" % (objet, lab, im["courant"](d.values)))
            for i in range(len(d.pages)):
                dans(d, d._ouvrir, i)
    # le reste vient de la géométrie de Rhino, absente ici (vignettes filaires des blocs)
    m = [l for l in d.messages.getvalue().splitlines() if l.startswith(("habillage", "fenêtre", "taille"))]
    controle(not m, "%s : %s" % (objet, m[:2]))

# ---- escalier et garde-corps, réglage par réglage
E = dict((c, s) for _o, c, s in fiches)
QB, GC = E["MAIN:GDL_Escalier|quart_balance"], E["GARDE-CORPS:Barreaux"]


def regler(d, nom, v):
    c = d.ctrl[nom]
    if isinstance(c, FE.NumericStepper):
        c.Value = v
    elif isinstance(c, FE.CheckBox):
        c.Checked = v
    else:
        p = [q for q in d._params() if q.name == nom][0]
        c.SelectedIndex = [x for x, _l in p.options].index(v)
    dans(d, d._refresh, None, None)


def phrase(d, nom):
    lab, _n, ligne = d.dits[nom]
    return lab.Text if ligne.Visible else ""


d = ouvrir(QB)
regler(d, "largeur", 110.0)
controle("120 cm au moins" in phrase(d, "largeur"), "escalier de 110 : phrase sous la largeur : %r" % phrase(d, "largeur"))
controle(0 in d.barre.marques, "escalier de 110 : onglet Marches sans repère rouge")
controle(d.bandeau.verdict.c["etat"] == H.FAUTE, "escalier de 110 : verdict %s" % d.bandeau.verdict.c["titre"])
regler(d, "largeur", 120.0)
controle(not phrase(d, "largeur"), "escalier de 120 : la phrase reste")
controle("long_palier" in d.sans and not d.rangs["long_palier"].Visible, "quart balancé : la longueur du palier se voit")
regler(d, "structure", "algerienne")
controle(d.rangs["fleche_mur"].Visible and not d.rangs["ep_paillasse"].Visible, "voûte algérienne : ses réglages ne suivent pas")
regler(d, "reglement", "libre")
controle(d.bandeau.verdict.c["etat"] in (H.NEUTRE,), "sans règlement : verdict %s" % d.bandeau.verdict.c["titre"])
dans(d, d._viser, "giron")
controle(d.actif == "giron" and d.lettres["giron"].vive and not d.lettres["hauteur"].vive, "lettre du giron")

d = ouvrir(GC)
controle(d.bandeau.verdict.c["etat"] == H.OK, "garde-corps à barreaux : %s" % d.bandeau.verdict.c["titre"])
regler(d, "espacement", 16.0)
controle("entre barreaux" in phrase(d, "espacement"), "barreaux à 16 cm : %r" % phrase(d, "espacement"))
controle(d.values["repartition"] == "main", "écart tapé : la répartition ne passe pas à la main")
regler(d, "barreau_src", "aucun" if ("aucun" in [v for v, _l in [p for p in d._params() if p.name == "barreau_src"][0].options]) else
       [v for v, l in [p for p in d._params() if p.name == "barreau_src"][0].options if l == "Aucun"][0])
controle(not d.rangs["espacement"].Visible, "barreaux retirés : leur écart se voit encore")

# ---- unités : une longueur tapée revient intacte au millimètre
for k, u in ((1.0, "m"), (100.0, "cm"), (1000.0, "mm"), (39.3700787, "in"), (3.2808399, "ft")):
    d = ouvrir(QB, {"nb_hauteurs": 17, "ep_paillasse": 0.183, "nez": 0.012}, k, u)
    v = d._collect()
    for n, x in (("ep_paillasse", 0.183), ("giron", 0.28), ("nez", 0.012), ("h_marche", 2.8 / 17)):
        controle(abs(v[n] - x) <= 6e-4 if u in ("m", "cm", "mm") else abs(v[n] - x) < 1.3e-3, "dessin en %s : %s = %s, lu %s" % (u, n, x, v[n]))

if "--page" in sys.argv:
    dossier = sys.argv[sys.argv.index("--page") + 1]

    def etat(s, onglet=0, vals=None, viser=None, regles=(), type_=None):
        d = ouvrir(s, vals, type_=type_)
        for n, v in regles:
            regler(d, n, v)
        dans(d, d._ouvrir, onglet)
        if viser:
            dans(d, d._viser, viser)
        return d
    P = {
        "garde-corps": [(etat(GC, 0, viser="espacement", regles=[("espacement", 16.0)]), "Barreaux trop écartés"), (etat(GC, 1), "Éléments"),
                        (etat(E["GARDE-CORPS:Panneaux"], 0, viser="panneau_bas"), "Panneaux"), (etat(E["GARDE-CORPS:Lisses"], 0), "Lisses")],
        "escalier": [(etat(QB, 0, viser="giron", regles=[("structure", "algerienne"), ("giron", 25.0)]), "Giron trop court"), (etat(QB, 0, viser="largeur", regles=[("largeur", 110.0)]), "Trop étroit"), (etat(QB, 1), "Tournant"), (etat(QB, 2), "Construction"),
                     (etat(QB, 3, regles=[("limon", "jour"), ("rampe", "jour")]), "Rampe"), (etat(QB, 4), "Règlement"),
                     (etat(E["MAIN:GDL_Escalier|demi"], 1), "Demi-tour, tournant"), (etat(E["MAIN:GDL_Escalier|courbe"], 0, TRACE["MAIN:GDL_Escalier|courbe"]), "Sur courbe"),
                     (etat(E["MAIN:GDL_Escalier|tremie"], 1, TRACE["MAIN:GDL_Escalier|tremie"]), "Trémie")],
        "autres": [(etat(E["PIEDS:fuseau"]), "Pieds"), (etat(E["MOULURE:corniche_doucine"], type_="Moulure"), "Moulure, objet posé"), (etat(E["VEGETATION:chene"]), "Végétation"),
                   (etat(E["MUR-RIDEAU:Mur-rideau"]), "Mur-rideau"), (etat(E["CADRE:Baguette chêne"]), "Cadre"), (etat(E["CUISINE:Complète"]), "Cuisine"),
                   (etat(E["MOBILIER2:chaise_coque"]), "Meuble"), (etat(E["BANQUETTE:Brasserie capitonnée"]), "Banquette")]}
    for n, f in P.items():
        with io.open(os.path.join(dossier, n + ".html"), "w", encoding="utf-8") as h:
            h.write(FE.page(f))
print("Fenêtres : %d ouvertes, %d images cliquées, %d faute(s)." % (n_fen, n_clics, len(fautes)))
for f in fautes[:30]:
    print("  " + f)
sys.exit(1 if fautes else 0)
