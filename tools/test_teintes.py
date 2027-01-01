# -*- coding: utf-8 -*-
"""Couleurs, finitions et tissus : chaque réglage de chaque outil a pastille, « Teinte libre… » et « Image… », et ce qu'on y choisit est posé.

    python3 -B tools/test_teintes.py [--calcul]        (rend 2 sans Rhino 9 : le matériau et l'image posés ne sont pas essayés)

Un outil nouveau qui oublie gdl_teintes.marquer sur un réglage de matière fait échouer cet essai. Une exception s'écrit dans EXEMPTS, avec sa
raison. Voir docs/teintes.md."""
from __future__ import print_function
import io
import json
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path[:0] = [ICI, os.path.join(RACINE, "rhino")]
fautes, faits = [], [0]


def controle(ok, quoi):
    faits[0] += 1
    if not ok and quoi not in fautes:
        fautes.append(quoi)


def ecrire_image(chemin, l, h, rgb=(200, 90, 40)):
    """PNG uni, écrit sans bibliothèque d'images."""
    import struct
    import zlib
    bloc = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with io.open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", l, h, 8, 2, 0, 0, 0)) +
                bloc(b"IDAT", zlib.compress((b"\0" + bytes(bytearray(rgb)) * l) * h)) + bloc(b"IEND", b""))


# ----------------------------------------------------------------------------
# Ce qui n'est pas une matière, ou pas une matière libre : (outil ou None, réglage) -> raison
# ----------------------------------------------------------------------------
EXEMPTS = {
    ("TAPIS", "harmonie"): "jeu de laines : chaque laine a sa pastille et sa teinte juste dessous",
    ("RIDEAU", "tissu"): "tombé du tissu ; sa couleur, teinte libre et image comprises, est le réglage suivant",
    ("GARDE-CORPS", "fer_f"): "section du fer",
    (None, "sous_face"): "forme des marches", (None, "limon"): "construction du limon", ("CUISINE", "sur_ilot"): "équipement de l'îlot",
    ("RIDEAU", "chute"): "longueur du rideau", ("TAPIS", "alternance"): "ordre des laines", ("VEGETATION", "espece_b"): "essence d'arbre",
    ("VEGETATION", "espece_c"): "essence d'arbre",
    (None, "garniture"): "ce qui est garni, pas de quoi : le tissu et le bois ont leurs réglages",
    (None, "pied"): "forme du piétement", (None, "pietement"): "forme du piétement", (None, "tete"): "forme de la tête de lit",
    (None, "portes"): "sorte de porte : vitrée ou cannée",
}
SANS_IMAGE = {"TAPIS": "un fil n'a qu'une couleur ; l'image d'un tapis est le modèle « Image »"}
NOM = re.compile(r"teinte|couleur|^coul_|mati[eè]re|finition|tissu|m[ée]tal|vitrage|^bois$|coulure|laque|carton|^mat_|_mat$|harmonie|[ée]toffe|acier|pierre", re.I)
OPTION = re.compile(r"ch[êe]ne|noyer|laiton|marbre|travertin|velours|\blin\b|inox|chrom|laqu[ée]|cuir|[ée]mail|teck|rotin", re.I)
# réglages de la construction ou de la mesure, dont le nom ressemble
AUTRES_NOMS = re.compile(r"_src$|^enduit|^retrait|^epaisseur")


def matiere_probable(q):
    if q.kind == "color":
        return True
    if q.kind != "choice" or AUTRES_NOMS.search(q.name):
        return False
    return bool(NOM.search(q.name) or NOM.search(q.label) or sum(1 for o in q.options if OPTION.search(u"%s" % o[1])) >= 2)


def calcul():
    """Codes, teinte saturation luminosité, couleurs réservées."""
    import gdl_teintes as T
    for c in ((0, 0, 0), (255, 255, 255), (12, 200, 87), (160, 82, 45), (128, 128, 128)):
        controle(T.de_tsl(*T.tsl(c)) == c, "TSL : %s ne revient pas" % (c,))
        controle(T.lire(T.teinte(c))["rgb"] == c, "code d'une teinte : %s" % (c,))
    controle(T.lire_hexa("#a52") == (170, 85, 34) and T.lire_hexa("zz") is None and T.lire_hexa("A0522D ") == (160, 82, 45), "code hexadécimal")
    for v in ("chene", "", None, [1, 2, 3], "libre", "teinte"):
        controle(not T.dynamique(v), "« %s » pris pour une teinte libre" % (v,))
    controle(T.lire("image:xx") is None and T.rgb("teinte:", defaut=(1, 2, 3)) == (1, 2, 3), "code abîmé")
    q = T.lire(T.image(u"/été/a|b.jpg", 42.5, (1, 2, 3), 0.75))
    controle((q["largeur"], q["rapport"], q["chemin"], q["rgb"]) == (42.5, 0.75, u"/été/a|b.jpg", (1, 2, 3)), "code d'une image : %s" % q)


def fenetres(dossier):
    """Chaque réglage de chaque outil, par la vraie fabrique de la fenêtre. Rend les essais de pose du vrai Rhino."""
    import test_vignettes as TV
    import faux_eto as FE
    sys.meta_path.insert(0, TV.Remplacant())
    ef, _ed = FE.installer()
    chemin = os.path.join(ICI, "test_reglages.py")
    with io.open(chemin, encoding="utf-8") as f:
        s = f.read()
    R = {"__file__": chemin, "__name__": "fiches"}
    exec(compile(s[:s.index("class Expander")], chemin, "exec"), R)
    core = R["core"]
    import gdl_teintes as T
    import gdl_teintes_fenetre as TF
    photo = os.path.join(dossier, "motif.png")
    ecrire_image(photo, 40, 20)
    vus, champs, essais = {}, 0, []
    for outil, objet, sp in R["fiches"]():
        params = list(sp["general"]) + [q for _t, ps in sp["tabs"] for q in ps]
        anciennes = set(q.matiere.ancien[1] for q in params if getattr(q, "matiere", None) is not None and q.matiere.ancien)
        d = core.OptionsDialog.__new__(core.OptionsDialog)
        d.values = dict((q.name, q.default) for q in params if q.kind != "title")
        for q in params:
            m = getattr(q, "matiere", None)
            if q.kind == "title" or q.name in anciennes or m is None and not matiere_probable(q):
                continue
            ou = "%s, « %s » (%s)" % (objet, q.label, q.name)
            if (outil, q.name) in EXEMPTS or (None, q.name) in EXEMPTS and m is None:
                continue
            vus.setdefault((outil, q.name), []).append(objet)
            champs += 1
            controle(q.kind == "color" or m is not None, ou + " : couleur sans pastille, teinte libre ni image (gdl_teintes.marquer)")
            if q.kind != "color" and m is None:
                continue
            c = d._make(q)
            controle(isinstance(c, TF.ChampTeinte), ou + " : pas le composant commun")
            if not isinstance(c, TF.ChampTeinte):
                continue
            controle(c.valeur() == q.default, ou + " : ouvrir la fenêtre change la valeur")
            familles = [k for k, _l in c.choix]
            controle(T.TEINTE in familles, ou + " : pas de « Teinte libre… »")
            controle(T.IMAGE in familles or outil in SANS_IMAGE, ou + " : pas d'« Image… »")
            if q.kind == "choice":
                sans = [k for k, _l in q.options if not (m.ancien and k == m.ancien[0]) and m.couleur(k) is None]
                # « Comme le dessus », « Automatique », « Sans matière » : pas de couleur à eux. Mobilier : lu en faisant la pièce, voir mobilier()
                controle(len(sans) <= (2 if outil == "MUR-RIDEAU" else 1) or outil.startswith("MOBILIER"), ou + " : sans pastille : %s" % sans)
                for (k, _l), i in zip(c.choix, c.liste.Items):
                    controle(k in (T.TEINTE, T.IMAGE) or getattr(i, "Image", None) is not None, ou + " : « %s » sans pastille dans la liste" % k)
                    if k not in (T.TEINTE, T.IMAGE):
                        c.prendre(k)
                        controle(c.valeur() == k, ou + " : « %s » choisi, %r" % (k, c.valeur()))
            c.prendre(T.TEINTE)
            c.hexa.Text = "1E90C8"
            v = c.valeur()
            controle(v == ([30, 144, 200] if q.kind == "color" else "teinte:1E90C8") and c.pastille.rgb == (30, 144, 200), ou + " : code hexadécimal, %r" % (v,))
            c.curseurs[2][0].Value = 20
            v = c.valeur()
            controle(abs(T.tsl(v if q.kind == "color" else T.lire(v)["rgb"])[2] - 20) < 0.6, ou + " : curseur de luminosité, %r" % (v,))
            if T.IMAGE in familles:
                ef.OpenFileDialog.reponse = photo
                c.prendre(T.IMAGE)
                c._fichier(None, None)
                c.largeur.Value = 80.0
                i = T.lire(c.valeur())
                controle(i and i["nature"] == T.IMAGE and i["largeur"] == 80.0 and abs(i["rapport"] - 0.5) < 1e-3 and c.pastille.chemin == photo,
                         ou + " : image, %r" % (c.valeur(),))
                ef.OpenFileDialog.reponse = None
                avant = c.valeur()
                c._fichier(None, None)
                controle(c.valeur() == avant, ou + " : « Annuler » change l'image")
                c.definir(T.image(os.path.join(dossier, "absente.jpg"), 50, (9, 9, 9), 1.0))
                controle(u"introuvable" in c.nom.Text, ou + " : image absente, rien n'est dit")
            if len(vus[outil, q.name]) <= (3 if outil.startswith("MOBILIER") else 1):
                essais.append([outil, objet, q.name, q.kind])
    outils = sorted(set(o for o, _n in vus))
    print("%d réglages de couleur, de finition ou de tissu, %d différents, dans %d outils :" % (champs, len(vus), len(outils)))
    for o in outils:
        print("   %-12s %s" % (o, ", ".join(sorted(n for p, n in vus if p == o))))
    return essais


def mobilier():
    """Dans un autre Python (tools/faux_rhino) : ce que la pastille montre est posé, une teinte libre et une image aussi."""
    import faux_rhino
    faux_rhino.installer()
    import gdl_mobilier_pieces as mp
    O = mp.outils
    import gdl_teintes as T
    from test_mobilier import variantes
    import gdl_core
    n = 0
    for cle, p in sorted(mp.PIECES.items()):
        if p.get("params") is None:
            continue
        for q in p["params"]:
            r = O.matiere(p, gdl_core.P(q[0], q[1], q[2], q[3], q[4], q[5], options=q[6]))
            if getattr(r, "matiere", None) is None:
                continue
            ou = "%s, %s" % (cle, q[0])
            choix = [v for v in variantes(p) if q[0] not in v]
            for code in [o[0] for o in q[6]] + ["teinte:1E90C8", "image:C86428|80|0.5|/absente.png"]:
                n += 1
                attendu = T.rgb(code, O.GENRE[q[0]]) if T.dynamique(code) else r.matiere.couleur(code)
                if attendu is None:
                    fautes.append("%s : « %s » sans couleur" % (ou, code))
                    continue
                for v in choix:                       # un réglage peut ne servir qu'à un format
                    geo = p["objet"](dict(zip(("A", "B", "ZZYZX"), O.dimensions(p, dict(p["reglages"], **v)))), dict(v, detail="silhouette", **{q[0]: code}))
                    if any(tuple(c) == tuple(attendu) for _m, c, _k in geo):
                        break
                else:
                    fautes.append("%s : « %s » n'est pas posé" % (ou, code))
    print(json.dumps([n, fautes], ensure_ascii=True))


def vrai_rhino(essais, dossier):
    import hors_rhino
    if hors_rhino.manque():
        print("Rhino 9 absent (%s) : matériaux et images posés non essayés." % hors_rhino.manque())
        return False
    e, s = os.path.join(dossier, "essais.json"), os.path.join(dossier, "sortie.json")
    with io.open(e, "w", encoding="utf-8") as f:
        f.write(json.dumps(essais))
    r = subprocess.run([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "teintes.py"), RACINE, e, s, dossier],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(s):
        controle(False, "le banc s'est arrêté : " + r.stdout.decode("utf-8", "replace")[-1500:])
        return True
    with io.open(s, encoding="utf-8") as f:
        q = json.loads(f.read())
    faits[0] += q["faits"]
    fautes.extend(q["fautes"])
    print("Vrai RhinoCommon : %d contrôles ; %s" % (q["faits"], q["dit"]))
    return True


if __name__ == "__main__":
    if sys.argv[1:] == ["--mobilier"]:
        mobilier()
        sys.exit(0)
    calcul()
    with tempfile.TemporaryDirectory() as dossier:
        E = fenetres(dossier)
        r = subprocess.run([sys.executable, "-B", os.path.abspath(__file__), "--mobilier"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            n, f = json.loads(r.stdout.decode().strip().splitlines()[-1])
            faits[0] += n
            fautes.extend(f)
        except (IndexError, ValueError):
            controle(False, "mobilier : " + r.stderr.decode("utf-8", "replace")[-1500:])
        vu = "--calcul" in sys.argv or vrai_rhino(E, dossier)
    for f in fautes[:60]:
        print("  " + f)
    print("Teintes : %d contrôles, %d faute(s)." % (faits[0], len(fautes)))
    sys.exit(1 if fautes else 0 if vu and "--calcul" not in sys.argv else 2)
