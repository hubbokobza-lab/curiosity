# -*- coding: utf-8 -*-
"""Palette, sans Rhino : chaque bouton pointe vers une commande du plugin et un outil qui existent, chaque icône est présente
et lisible par la palette, chaque macro désigne un outil, une variante et des réglages réels, et un bouton pose son outil sans
ouvrir le sélecteur. Lancer : python3 -B tools/test_palette.py"""
import glob
import io
import os
import re
import struct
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
DEMO = (".txt", "-clair.png", "-sombre.png")          # les fichiers d'une démonstration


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
    liens = P.aide()
    verifier(len(liens) == 3 and all(re.match(r"^https://(github\.com/hubbokobza-lab/curiosity|www\.youtube\.com/playlist\?list=)", a) and re.match(r"^[A-Za-z]+$", n) for _t, n, a in liens),
             "aide.txt : trois liens attendus, %s" % (liens,))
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


def demos(bs):
    """Démonstrations au survol : fichiers complets, poids, et rien de lu avant que la souris s'arrête sur un bouton."""
    d, total = os.path.join(P.DOSSIER, "demos"), 0
    noms = set(os.listdir(d))
    cles = sorted(f[:-4] for f in noms if f.endswith(".txt"))
    verifier(noms == set(c + x for c in cles for x in DEMO), "demos : fichiers en trop ou manquants : %s" % sorted(noms ^ set(c + x for c in cles for x in DEMO)))
    sans = ("ifc", "catalogue", "modifier", "regenerer", "mise-a-jour", "aide")      # rien à tracer : le nom et la phrase suffisent
    verifier(set(b[0] for b in bs) - set(cles) == set(sans), "demos : boutons sans démonstration : %s" % sorted(set(b[0] for b in bs) - set(cles) ^ set(sans)))
    c = lire("plugin", "PaletteDemo.cs")
    import demos_palette as D
    verifier("Largeur = %d, Hauteur = %d, Net = %d;" % (D.L, D.H, D.NET) in c, "taille des images différente entre PaletteDemo.cs et demos_palette.py")
    for k in cles:
        verifier(k in [b[0] for b in bs], "demos/%s : pas de bouton" % k)
        verifier(k in D.DEMOS, "demos/%s : absent de tools/demos_palette.py" % k)
        ls = [l.split() for l in lire("rhino", "palette", "demos", k + ".txt").splitlines() if l[:1] != "#"]
        v = dict((n, [l[1:] for l in ls if l[0] == n]) for n in ("image", "tire", "courbe", "points", "type", "titre", "plein", "dessus", "seul", "decor", "cases", "grille", "puis", "isos"))
        verifier(all(l[0] in v for l in ls if l), "demos/%s.txt : ligne inconnue" % k)
        n = len(v["courbe"])
        verifier(n > 1 and len(v["points"]) == n and len(v["image"]) == len(v["tire"]) == 1, "demos/%s.txt : étapes incomplètes" % k)
        x, y, l, h, col = [int(a) for a in v["image"][0]]
        verifier(x >= 0 and y >= 0 and x + l <= D.L and y + h <= D.H, "demos/%s : l'image sort de la carte" % k)
        verifier(all(0 <= int(v["tire"][0][0]) < len(p) // 2 for p in v["points"]), "demos/%s : point tiré inconnu" % k)
        verifier(all(0 <= float(a) <= m for s in v["courbe"] + v["points"] for a, m in zip(s, [D.L, D.H] * len(s))), "demos/%s : courbe hors de la carte" % k)
        if v["puis"]:
            verifier(0 <= int(v["puis"][0][0]) < len(v["points"][0]) // 2 and 0 < int(v["puis"][0][1]) < n - 1, "demos/%s : second geste impossible" % k)
        if v["grille"]:
            verifier(len(v["points"][0]) == 2 * int(v["grille"][0][0]) * int(v["grille"][0][1]) and len(v["isos"]) == 1, "demos/%s : grille de points incomplète" % k)
        cases = n + len(v["type"])
        if v["cases"]:                                       # des étapes partagent leur case (objet refait par paliers)
            c2 = [int(a) for a in v["cases"][0]]
            verifier(len(c2) == cases and sorted(set(c2)) == list(range(max(c2) + 1)), "demos/%s : cases mal numérotées" % k)
            cases = max(c2) + 1
        if v["decor"]:                                       # une case de plus, la dernière : ce qui est là avant l'objet
            verifier(int(v["decor"][0][0]) == cases, "demos/%s : le décor n'est pas la dernière case" % k)
            cases += 1
        for theme in DEMO[1:]:
            with open(os.path.join(d, k + theme), "rb") as f:
                w2, h2 = struct.unpack(">II", f.read(24)[16:])
            verifier((w2, h2) == (col * l * D.NET, -(-cases // col) * h * D.NET), "demos/%s%s : planche de %d x %d" % (k, theme, w2, h2))
        poids = sum(os.path.getsize(os.path.join(d, k + x)) for x in DEMO)
        total += poids
        verifier(poids < 300 * 1024, "demos/%s : %d Ko, 300 au plus" % (k, poids // 1024))
    verifier(total < 5 * 1024 * 1024, "demos : %d Ko, 5 Mo au plus" % (total // 1024))
    # attendre, passer, quitter : aucune lecture ; tout est lu à l'ouverture de la carte
    attente = c[c.index("public static void Attendre"):c.index("static void Ouvrir()")]
    verifier(not re.search(r"\b(File|Bitmap|DessinDemo|Palette\.Fichier)\b", attente), "démonstration lue avant l'arrêt de la souris")
    return len(cles)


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
    # chaque famille montre ses objets et ses dispositions ; aucune entrée dans deux familles, aucune disposition sans famille
    montre = dict((b, set(P._u(e["choix"]) for e in P.reduites({"outil": b}, liste))) for b in P.FAMILLES)
    pose = set(P._u(e["choix"]) for e in liste if P._u(e["choix"]).startswith((u"EMPRISE:", u"DISPOSITION:", u"PARTERRE:")))
    attendu = {"cadres": (u"CADRE:Baguette chêne", u"EMPRISE:cadres"), "tapis": (u"TAPIS:berbere_losanges", u"TAPIS:image", u"TAPIS-ENSEMBLE:berberes"), "vegetation": (u"VEGETATION:pelouse", u"EMPRISE:vegetation"),
               "mobilier": (u"MOBILIER2:chaise_coque", u"EMPRISE:tables", u"EMPRISE:salons", u"EMPRISE:contour", u"EMPRISE:vitrines", u"DISPOSITION:table_rect", u"DISPOSITION:lit", u"PARTERRE:parterre"),
               "ceramiques": (u"TERRE:bol", u"TERRE:vase_epaule", u"TERRE:photophore"),
               "luminaires": (u"MOBILIER2:rivage_22", u"MOBILIER2:lanterne_papier|plafonnier", u"EMPRISE:luminaires",
                              u"EMPRISE:luminaires_ligne", u"EMPRISE:luminaires_grappe", u"EMPRISE:appliques")}
    verifier(set(attendu) == set(montre), "familles de la palette : %s" % sorted(montre))
    for b, voulus in attendu.items():
        verifier(set(voulus) <= montre[b], "bouton « %s » : il manque %s" % (b, sorted(set(voulus) - montre[b])))
        verifier(P.choix_direct({"outil": b}, None, {b: voulus[0]}) is None, "bouton « %s » : pose un type sans montrer les autres" % b)
        verifier(all(P.outil_du_choix(c) == b for c in montre[b]), "bouton « %s » : choix attribués à un autre" % b)
        for autre in montre:
            verifier(autre == b or not montre[autre] & montre[b], "« %s » et « %s » montrent les mêmes entrées" % (b, autre))
    verifier(pose <= set().union(*montre.values()), "dispositions sans famille : %s" % sorted(pose - set().union(*montre.values())))
    verifier(set(P._u(e["choix"]) for e in P.reduites({"outil": "dispositions"}, liste)) == pose, "ancienne commande CuriosityDispositions : il manque des dispositions")
    verifier("dispositions" not in [x[0] for x in P.boutons() if x], "un bouton « Dispositions » à part")
    # objet posé, puis clic sur un bouton : seul celui de sa famille rouvre ses options
    for b in P.FAMILLES:
        oui = lambda ident, fam=None: P.concerne({"outil": b}, ident, lambda: fam)
        verifier(all(oui(P.EMPRISE, f) == (f == b) for f in P.FAMILLES) and oui(P.EMPRISE, None), "disposition posée : mal reconnue par « %s »" % b)
        verifier(oui("MOBILIER2:rivage_22") == (b == "luminaires") and oui("MOBILIER2:chaise_coque") == (b == "mobilier"), "meuble ou luminaire posé : mal reconnu par « %s »" % b)
    verifier(P.concerne({"outil": "dispositions"}, P.EMPRISE, lambda: "cadres"), "ancienne commande : ne rouvre plus une disposition")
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
        verifier(P.bouton_macro(m["outil"], m["reglages"]) == m["bouton"], "macro « %s » : rangée sous le mauvais bouton" % m["nom"])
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
    verifier(P.dernier({"outil": "vegetation"}) == "VEGETATION:lavande" and P.dernier({"outil": "pieds"}) is None and P.dernier({}) is None,
             "dernier type d'une famille : non montré d'avance")
    os.remove(P._fichier("palette.json"))
    # macros enregistrées avant la 0.5.3 sous « dispositions » : rangées avec ce qu'elles posent, ici et dans le menu du plugin
    for outil, bouton in (("emprise:cadres", "cadres"), ("emprise:vegetation", "vegetation"), ("emprise:luminaires", "luminaires"),
                          ("emprise:tables", "mobilier"), ("emprise", "mobilier"), ("disposition:lit", "mobilier")):
        with io.open(P.fichier_macros(), "w", encoding="utf-8") as f:
            f.write(u"dispositions | Vieille macro | %s | {}\n" % outil)
        verifier(P.macro("Vieille macro")["bouton"] == bouton, "macro « dispositions | %s » : pas au bouton « %s »" % (outil, bouton))
        cas = re.search(r'case "%s": return "([\w-]+)"' % outil, lire("plugin", "PaletteDonnees.cs"))
        verifier((cas.group(1) if cas else "mobilier") == bouton, "PaletteDonnees.cs : « %s » pas au bouton « %s »" % (outil, bouton))
    verifier(P.reglages_utiles({"a": 1, "b": 2, "_c": 3, "d": [1], "e": None}, {"a": 1, "b": 1}) == {"b": 2}, "réglages d'une macro mal triés")


if __name__ == "__main__":
    bs = boutons_et_commandes()
    demarrage()
    icones(bs)
    nb = demos(bs)
    G = commande()
    outils(G)
    macros(bs)
    parcours(G)
    for f in fautes:
        print(f)
    if fautes:
        sys.exit("%d défaut(s) dans la palette." % len(fautes))
    print("Palette : %d boutons, tous avec leur commande et leur icône ; %d macros livrées ; %d démonstration(s)." % (len(bs), len([l for l in P._lignes(os.path.join(P.DOSSIER, "macros.txt")) if l]), nb))
