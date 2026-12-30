# -*- coding: utf-8 -*-
"""Palette, sans Rhino : chaque bouton pointe vers une commande du plugin et un outil qui existent, chaque icône est présente
et lisible par la palette, chaque macro désigne un outil, une variante et des réglages réels, et un bouton pose son outil sans
ouvrir le sélecteur. Lancer : python3 -B tools/test_palette.py"""
import glob
import io
import os
import re
import sys
import tempfile
import types
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
os.environ["CURIOSITY_DATA"] = tempfile.mkdtemp()      # jamais le dossier de données du poste
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV                              # doublures de Rhino, contenu du sélecteur

cat, liste = TV.entrees()
import gdl_palette as P

PLUGIN = os.path.join(TV.RACINE, "plugin")
fautes = []


def verifier(ok, texte):
    if not ok:
        fautes.append(texte)


def lire(*chemin):
    with io.open(os.path.join(TV.RACINE, *chemin), encoding="utf-8") as f:
        return f.read()


def commande():
    """rhino/gdl.py sans son lancement (comme dans test_reglages.py)."""
    m = types.ModuleType("commande")
    m.__file__ = os.path.join(TV.RHINO, "gdl.py")
    source = lire("rhino", "gdl.py").rstrip()
    assert source.endswith("\nmain()"), "rhino/gdl.py ne finit plus par main()"
    exec(compile(source[:-len("main()")], m.__file__, "exec"), m.__dict__)
    return m


def boutons_et_commandes():
    source = u"\n".join(lire("plugin", os.path.basename(f)) for f in glob.glob(os.path.join(PLUGIN, "*.cs")))
    commandes = re.findall(r'EnglishName\s*=>\s*"(\w+)"', source)
    verifier(len(commandes) == len(set(commandes)), "deux commandes du même nom dans plugin/")
    cles_cs = dict(re.findall(r'EnglishName => "(\w+)";\s*protected override string Cle => "([\w-]+)"', source))
    categories = [c for _t, cs in cat.colonnes(liste) for c, _n in cs]
    bs = [b for b in P.boutons() if b]
    for b in bs:
        verifier(len(b) == 5 and b[2], "bouton « %s » : ligne incomplète" % b[0])
        verifier(b[1] in commandes, "bouton « %s » : commande %s inconnue du plugin" % (b[0], b[1]))
        verifier(b[1] not in cles_cs or cles_cs[b[1]] == b[0], "commande %s : clé « %s », bouton « %s »" % (b[1], cles_cs.get(b[1]), b[0]))
        verifier(not b[4] or b[4] in categories, "bouton « %s » : catégorie « %s » absente du catalogue" % (b[0], b[4]))
    verifier(set(cles_cs.values()) == set(P.OUTILS), "clés du plugin et de gdl_palette.OUTILS différentes : %s" % sorted(set(cles_cs.values()) ^ set(P.OUTILS)))
    verifier(len(set(b[0] for b in bs)) == len(bs), "deux boutons de même clé")
    verifier('Cle = "%s"' % P.CLE in source, "nom de la demande différent entre Palette.cs et gdl_palette.py")
    for s in re.findall(r'(?:RunPython|ScriptPath)\("([\w.]+)"', source):
        verifier(os.path.exists(os.path.join(TV.RHINO, s)), "plugin : script rhino/%s absent" % s)
    verifier('"$W/rhino/palette"' in lire("tools", "paquet.sh"), "tools/paquet.sh n'embarque pas rhino/palette")
    verifier(os.path.exists(os.path.join(PLUGIN, "palette.ico")), "plugin/palette.ico absent (tools/palette_icone.py)")
    return bs


def demarrage():
    """Le plugin est chargé avec Rhino : rien de lent ne doit s'y glisser."""
    c, p = lire("plugin", "Curiosity.cs"), lire("plugin", "Palette.cs")
    charge = c[c.index("LoadReturnCode OnLoad"):c.index("return LoadReturnCode.Success")]
    charge += p[p.index("public static void Brancher"):p.index("static System.Drawing.Icon Icone")]
    panneau = p[p.index("static string Fichier("):p.index("public static string MesMacros")] + p[p.index("class PalettePanneau"):p.index("protected override void OnPaint(PaintEventArgs e)\n        {\n            try\n            {\n                if (_icone")]
    for nom, code in (("chargement", charge), ("panneau", panneau)):
        code = re.sub(r"//.*", "", code)
        for mot in ("RunPython", "RunScript", "ScriptPath", "DossierDev", "Miroir", "Http", "WebClient", "WebRequest"):
            verifier(mot not in code, "démarrage de Rhino : %s dans le %s" % (mot, nom))
    verifier("Lire(b.Cle)" not in panneau, "icônes lues à la fabrication du panneau")


def icones(bs):
    d = os.path.join(P.DOSSIER, "icones")
    for b in bs:
        verifier(os.path.exists(os.path.join(d, b[0] + ".svg")), "bouton « %s » : pas d'icône" % b[0])
    for f in sorted(os.listdir(d)):
        verifier(f[:-4] in [b[0] for b in bs], "%s : icône sans bouton" % f)
        r = ET.parse(os.path.join(d, f)).getroot()
        verifier(r.get("viewBox") == "0 0 20 20", "%s : la grille n'est pas 0 0 20 20" % f)
        verifier(len(r) > 0 and all(e.tag.endswith("}path") for e in r), "%s : autre chose que des <path>" % f)
        for e in r:
            t = e.get("d") or ""
            verifier(re.match(r"^[MLHVCZ0-9. ]+$", t) and t[:1] == "M", "%s : tracé hors de M L H V C Z absolus" % f)
            for op, v in re.findall(r"([MLHVCZ])([0-9. ]*)", t):
                n, pas = v.split(), {"H": 1, "V": 1, "C": 6, "Z": 0}.get(op, 2)
                verifier(len(n) == 0 if pas == 0 else n and len(n) % pas == 0, "%s : « %s%s » mal formé" % (f, op, v))
                verifier(all(0.7 <= float(x) <= 19.3 for x in n), "%s : trait coupé au bord" % f)


def outils(G):
    choix = set(P._u(e["choix"]) for e in liste)
    for cle, (defaut, ids) in P.OUTILS.items():
        if defaut is None:
            verifier(P.reduites({"outil": cle}, liste), "« %s » : le sélecteur réduit est vide" % cle)
            continue
        verifier(defaut in choix, "« %s » : le type par défaut %s n'est pas dans le catalogue" % (cle, defaut))
        s = G._spec_du_choix(defaut)
        verifier(s and s["id"].startswith(ids), "« %s » : identifiant %s non reconnu" % (cle, s and s["id"]))
        verifier(P.outil_du_choix(defaut) == cle, "« %s » : son choix est attribué à « %s »" % (cle, P.outil_du_choix(defaut)))
    verifier(P.ESCALIER_COURBE in choix and P.ESCALIER_TREMIE in choix, "escalier sur courbe ou en trémie absent du catalogue")
    d = {"outil": "escalier"}
    verifier([P.choix_direct(d, c, {}) for c in (None, "ouverte", "fermee")] ==
             [P.OUTILS["escalier"][0], P.ESCALIER_COURBE, P.ESCALIER_TREMIE], "escalier : la sélection ne décide pas du type")
    verifier(P.choix_direct({"outil": "pieds"}, None, {"pieds": "PIEDS:boule"}) == "PIEDS:boule", "dernier type non repris")
    verifier(P.choix_direct({"outil": "pieds"}, None, {"pieds": "PIEDS:disparu"}, lambda: liste) == P.OUTILS["pieds"][0], "type retiré du catalogue encore posé")
    # tout le végétal au bouton Végétation, dispositions comprises ; rien de végétal au bouton Dispositions
    vegetal = set(P._u(e["choix"]) for e in liste if P._u(e["categorie"]) == u"Végétation")
    montre = [set(P._u(e["choix"]) for e in P.reduites({"outil": b}, liste)) for b in ("vegetation", "dispositions")]
    verifier(P.choix_direct({"outil": "vegetation"}, None, {"vegetation": "VEGETATION:lavande"}) is None, "Végétation pose un type sans montrer les autres")
    verifier(montre[0] == vegetal, "bouton Végétation : %s en trop, %s en moins" % (sorted(montre[0] - vegetal), sorted(vegetal - montre[0])))
    verifier(u"EMPRISE:vegetation" in montre[0] and u"VEGETATION:pelouse" in montre[0], "bouton Végétation : semis ou pelouse absents")
    verifier(not (montre[1] & vegetal) and montre[1], "bouton Dispositions : du végétal (%s) ou plus rien" % sorted(montre[1] & vegetal))
    verifier(all(e["image"] for e in liste if P._u(e["choix"]) in vegetal), "une entrée végétale n'a pas de vignette")
    verifier(P.choix_direct(d, None, {"escalier": P.ESCALIER_TREMIE}) == P.OUTILS["escalier"][0], "escalier en trémie lancé sans rectangle")
    verifier(P.choix_direct({}, "ouverte", {}) is None and P.choix_direct({"catalogue": "Escaliers"}, None, {}) is None, "sélecteur sauté sans bouton d'outil")
    verifier(P.concerne({}, "PIEDS") and P.concerne({"outil": "pieds"}, "PIEDS") and not P.concerne({"outil": "pieds"}, "CADRE")
             and not P.concerne({"catalogue": "Escaliers"}, "GDL_Escalier"), "objet sélectionné : mauvaise décision entre modifier et poser")


def parcours(G):
    """Le vrai main() de rhino/gdl.py : un bouton d'outil pose sans sélecteur, un clic droit ouvre la catégorie."""
    vus = []
    G.gdl_menuiserie.reprendre = lambda doc: None
    G.gdl_lib.pieces_absentes = lambda: None
    G.rs.SelectedObjects = lambda *a, **k: []
    G.rs.Command = lambda c, *a: vus.append(("commande", c)) or True
    G.gdl_picker.pick = lambda l, *a, **k: vus.append(("selecteur", len(l), k.get("categorie"))) or None
    G._spec_du_choix = lambda c: {"creer": lambda s, *a: vus.append(("creer", c))}
    for cle, (defaut, _ids) in sorted(P.OUTILS.items()):
        del vus[:]
        P.demande = lambda cle=cle: {"outil": cle}
        G.main()
        genre = "creer" if defaut else "selecteur"
        verifier(len(vus) == 1 and vus[0][0] == genre and (not defaut or vus[0][1] == defaut), "bouton « %s » : %s" % (cle, vus))
        verifier(defaut or vus[0][1] < len(liste), "bouton « %s » : sélecteur non réduit" % cle)
    for dem, attendu in (({"catalogue": "Escaliers"}, "Escaliers"), ({}, None)):
        del vus[:]
        P.demande = lambda dem=dem: dem
        G.main()
        verifier(vus == [("selecteur", len(liste), attendu)], "sélecteur pour %s : %s" % (dem, vus))


def macros(bs):
    import curiosity
    ms = P.macros()
    verifier(len(ms) == sum(1 for l in lire("rhino", "palette", "macros.txt").splitlines() if l.strip() and l[0] != "#"), "macro livrée illisible")
    verifier(len(set(P.normal(m["nom"]) for m in ms)) == len(ms), "deux macros du même nom")
    for m in ms:
        verifier(m["bouton"] in [b[0] for b in bs if b[4]], "macro « %s » : bouton « %s » inconnu ou sans menu" % (m["nom"], m["bouton"]))
        verifier(P.BOUTON.get(m["outil"].partition(":")[0]) == m["bouton"], "macro « %s » : rangée sous le mauvais bouton" % m["nom"])
        try:
            if m["outil"].startswith("mur-rideau"):      # sa fiche lit les pièces d'Archicad : on contrôle le nom seul
                curiosity._variante(*m["outil"].split(":"))
                noms = [] if not m["reglages"] else None
            else:
                noms = [p.name for p in curiosity._champs(curiosity._trouver(m["outil"])[2])]
            verifier(noms is not None and set(m["reglages"]) <= set(noms), "macro « %s » : réglage inconnu" % m["nom"])
        except curiosity.Erreur as ex:
            fautes.append("macro « %s » : %s" % (m["nom"], ex))
    verifier(set(P.BOUTON) <= set(curiosity.OUTILS), "gdl_palette.BOUTON : outil inconnu de curiosity.py")
    # macro de l'utilisateur : écrite, relue, remplacée sans toucher aux commentaires ; elle l'emporte sur celle du paquet
    n = len(ms)
    P.ajouter({"bouton": "moulure", "nom": u"Ma cimaise | été", "outil": "moulure:cimaise_tore", "reglages": {"echelle": 1.5}})
    P.ajouter({"bouton": "moulure", "nom": u"ma cimaise été", "outil": "moulure:cimaise_tore", "reglages": {"echelle": 2, "x": u"é|b"}})
    P.ajouter({"bouton": "moulure", "nom": u"PLINTHE droite", "outil": "moulure:plinthe_droite", "reglages": {}})
    verifier(len(P.macros()) == n + 1, "macros de l'utilisateur : %d au lieu de %d" % (len(P.macros()), n + 1))
    verifier((P.macro("ma_cimaise_ete") or {}).get("reglages") == {"echelle": 2, "x": u"é|b"}, "macro de l'utilisateur mal relue")
    with io.open(P.fichier_macros(), encoding="utf-8") as f:
        verifier(f.read().startswith(P.ENTETE), "commentaires du fichier de macros perdus")
    P.retenir("PIEDS:boule")
    verifier(P.lire_derniers() == {"pieds": "PIEDS:boule"}, "dernier type non retenu")
    P.retenir("VEGETATION:lavande")
    verifier(P.lire_derniers() == {"pieds": "PIEDS:boule"}, "un type de plante retenu alors que le bouton ouvre le catalogue")
    os.remove(P._fichier("palette.json"))
    verifier(P.reglages_utiles({"a": 1, "b": 2, "_c": 3, "d": [1], "e": None}, {"a": 1, "b": 1}) == {"b": 2}, "réglages d'une macro mal triés")


if __name__ == "__main__":
    bs = boutons_et_commandes()
    demarrage()
    icones(bs)
    G = commande()
    outils(G)
    macros(bs)
    parcours(G)
    for f in fautes:
        print(f)
    if fautes:
        sys.exit("%d défaut(s) dans la palette." % len(fautes))
    print("Palette : %d boutons, tous avec leur commande et leur icône ; %d macros livrées." % (len(bs), len([l for l in P._lignes(os.path.join(P.DOSSIER, "macros.txt")) if l])))
