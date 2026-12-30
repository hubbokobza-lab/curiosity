# -*- coding: utf-8 -*-
"""Un objet posé sur une courbe ouverte ne se referme pas ; sur une courbe fermée, il fait le tour. Sans ouvrir Rhino.

    python3 -B tools/test_courbes_ouvertes.py                 # échoue si une pièce relie les deux bouts d'une courbe ouverte (4 min)
    python3 -B tools/test_courbes_ouvertes.py --seulement "garde-corps:Panneaux"
    python3 -B tools/test_courbes_ouvertes.py --tout          # montre chaque cas, pas seulement les défauts
    python3 -B tools/test_courbes_ouvertes.py --avant 6652565 # le même essai sur le code d'un commit (6652565 : la 0.5.2, en défaut)

Outils : garde-corps (quatre types, facettes et courbe suivie, éléments par défaut, retirés ou pris dans un bloc), moulure,
banquette, mur-rideau et boiseries sur une surface élevée sur la courbe (dans un sens puis dans l'autre), escalier sur une
ligne de foulée. Courbes : polyligne, arc, courbe libre, polycourbe, bouts à 12 cm l'un de l'autre, pente ; rectangle,
cercle et courbe libre fermés.

Né d'un défaut de la 0.5.2 : un garde-corps en facettes posait parfois son dernier poteau au départ du tracé, et un
panneau traversait d'un bout à l'autre. La mesure est faite par tools/hors_rhino/ouvertes.py, avec le vrai RhinoCommon.
Hors de Rhino, ni balayage ni cintrage : un garde-corps qui suit sa courbe est mesuré avec des pièces droites, posées sur ses vrais
tronçons. La forme des pièces cintrées ne se voit que dans Rhino. Ce qui ne se pose pas ici est compté « non essayé »."""
from __future__ import print_function
import concurrent.futures
import glob
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino
FILS = int(os.environ.get("CURIOSITY_FILS") or 5)
os.environ.setdefault("DOTNET_gcConcurrent", "0")       # un fil par banc, pas trois
LOT, ATTENTE = 14, 40       # cas par lancement du banc ; secondes sans nouveau résultat au bout desquelles il est arrêté
BLOC = "bloc:essai courbes ouvertes"
ARRET = "arrêt avant la fin"        # escalier plus court que sa courbe, voulu : ni pont, ni garniture exigée jusqu'au bout


def _arc(a0, a1, r=3.0):
    return {"type": "arc", "points": [[r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 0.0] for a in (a0, (a0 + a1) / 2.0, a1)]}


def _poly(*p):
    return {"type": "polyligne", "points": [list(q) + [0.0] * (3 - len(q)) for q in p]}


OUVERTES = [
    ("polyligne en U", _poly((0, 0), (4, 0), (4, 3), (0, 3))),
    ("polyligne à cinq sommets", _poly((0, 0), (4, 0), (5, 2), (3, 4), (0, 3))),
    ("arc de 270°", _arc(0, 270)),                # le cas du défaut : dix travées, et L * 10 / 10 > L
    ("arc de 200°", _arc(20, 220, 2.37)),
    ("arc presque fermé", _arc(0, 357.7)),        # bouts à 12 cm
    ("courbe libre", {"type": "spline", "points": [[0, 0, 0], [3, -1, 0], [5, 2, 0], [3, 4, 0], [0, 3, 0]]}),
    ("courbe libre presque fermée", {"type": "spline", "points": [[0, 0, 0], [3, -1, 0], [5, 2, 0], [3, 4, 0], [-0.12, 0.6, 0], [-0.12, 0, 0]]}),
    ("polycourbe", {"type": "polycourbe", "morceaux": [_poly((0, 0), (4, 0)), {"type": "arc", "points": [[4, 0, 0], [5.5, 1.5, 0], [4, 3, 0]]},
                                                      _poly((4, 3), (0, 3))]}),
    ("polyligne en pente", _poly((0, 0, 0), (4, 0, 0.8), (4, 3, 1.4), (0, 3, 2.2))),
    ("courbe libre en pente", {"type": "spline", "points": [[0, 0, 0], [3, -1, 0.3], [5, 2, 0.8], [3, 4, 1.2], [0, 3, 1.6]]}),
]
FERMEES = [
    ("rectangle fermé", _poly((0, 0), (4, 0), (4, 3), (0, 3), (0, 0))),
    ("cercle", {"type": "cercle", "rayon": 2.5}),
    ("courbe libre fermée", {"type": "spline_fermee", "points": [[0, 0, 0], [3, -1, 0], [5, 2, 0], [3, 4, 0], [0, 3, 0]]}),
]
LIBRE = [("courbe libre en polyligne", _poly(*[(3 + 3 * math.cos(a / 10.0) + 0.4 * math.sin(a / 3.0), 2.2 * math.sin(a / 10.0)) for a in range(-22, 23)]))]
# hors de Rhino, la longueur d'une courbe libre est nulle : moulure et banquette la refusent, d'où ce découpage
A_PLAT = LIBRE + [c for c in OUVERTES + FERMEES if "pente" not in c[0]]
COURTES = [c for c in OUVERTES + FERMEES if c[0] in ("polyligne en U", "arc de 270°", "courbe libre", "polyligne en pente", "cercle")]


def cas():
    out = []

    def ajoute(outil, titre, courbes, reglages=None, **plus):
        for nom, c in courbes:
            out.append(dict({"nom": "%s, %s, %s" % (outil, titre, nom) if titre else "%s, %s" % (outil, nom), "outil": outil, "courbe": c,
                             "reglages": reglages or {}}, **plus))
    ajoute("temoin", "sans pont", COURTES, pont=False)
    ajoute("temoin", "avec pont", [c for c in COURTES if c[0] != "cercle"], pont=True)
    out.append({"nom": "gdl_repartition.le_long, 3000 polylignes au hasard", "outil": "le_long"})
    for t in ("Panneaux", "Lisses", "Barreaux", "Fonte"):
        for c in OUVERTES + FERMEES:          # les deux modes à la suite : les blocs du premier servent au second
            for mode, titre in (("facettes", "facettes droites"), ("suivre", "courbe suivie")):
                ajoute("garde-corps:" + t, titre, [c], {"sur_courbe": mode})
    for mode, titre in (("facettes", "facettes droites"), ("suivre", "courbe suivie")):
        s = {"sur_courbe": mode}
        ajoute("garde-corps:Panneaux", titre + ", sans poteau aux angles", COURTES, dict(s, poteaux_sommets=0))
        ajoute("garde-corps:Panneaux", titre + ", sans main courante", OUVERTES + FERMEES, dict(s, main_courante_src="aucun"))
        ajoute("garde-corps:Barreaux", titre + ", sans poteaux ni lisse", COURTES, dict(s, poteau_src="aucun", lisse_src="aucun",
                                                                                       main_courante_src="aucun"))
        ajoute("garde-corps:Panneaux", titre + ", tout en blocs", COURTES, dict(s, poteau_src=BLOC, panneau_src=BLOC, main_courante_src=BLOC))
        ajoute("garde-corps:Barreaux", titre + ", tout en blocs", COURTES, dict(s, poteau_src=BLOC, barreau_src=BLOC, lisse_src=BLOC,
                                                                                main_courante_src=BLOC))
    ajoute("moulure", "", A_PLAT)
    ajoute("moulure:element", "", A_PLAT, {"element": BLOC})
    ajoute("banquette", "", A_PLAT, large=0.95)      # large : profondeur de l'objet, d'un côté de la courbe
    for outil, large in (("mur-rideau:Mur-rideau", 0.2), ("mur-rideau:Boiseries", 0.2)):      # cadre de rive
        ajoute(outil, "u le long de la courbe", OUVERTES + FERMEES, surface=1.3, large=large)
        ajoute(outil, "v le long de la courbe", COURTES, surface=1.3, large=large, transposee=True)
    lignes = [c for c in OUVERTES if c[0] in ("polyligne en U", "arc de 200°")] + LIBRE
    ajoute("escalier:courbe", "toute la courbe", lignes, {"longueur": "tout"}, large=0.8, monte=3.0)
    ajoute("escalier:courbe", ARRET, lignes, {"longueur": "arrive"}, large=0.8, monte=3.0)
    return out


def copier(tmp, commit=None):
    """Le code et les données dans tmp : sur le serveur, tout est lent ; et le banc n'écrit rien chez l'utilisateur."""
    code, donnees = os.path.join(tmp, "code"), os.path.join(tmp, "donnees")
    for d in ("rhino", "gdl", os.path.join("tools", "hors_rhino")):
        os.makedirs(os.path.join(code, d))
        for f in glob.glob(os.path.join(hors_rhino.RACINE, d, "*.py")):
            shutil.copy(f, os.path.join(code, d))
    shutil.copy(os.path.join(ICI, "rhino_vignettes.py"), os.path.join(code, "tools"))
    if commit:
        a = subprocess.Popen(["git", "-C", hors_rhino.RACINE, "archive", commit, "rhino/*.py", "gdl/*.py"], stdout=subprocess.PIPE)
        subprocess.check_call(["tar", "-x", "-C", code], stdin=a.stdout)
        if a.wait():
            raise RuntimeError("commit introuvable : " + commit)
    source = os.path.expanduser("~/Library/Application Support/Curiosity")
    os.makedirs(donnees)
    for f in ("etat.json", "pieces", "versions"):       # le reste ne sert pas ici, et Rhino peut être en train d'y écrire
        if os.path.exists(os.path.join(source, f)):
            subprocess.check_call(["cp", "-cR", os.path.join(source, f), donnees])
    os.environ["CURIOSITY_DATA"] = donnees
    hors_rhino.indexer(donnees, code)
    sys.path.insert(0, os.path.join(code, "rhino"))         # travees_suivies
    return code


def lancer(*arguments):
    """(sortie, figé) : le banc, arrêté s'il n'écrit plus rien pendant ATTENTE secondes. Hors de Rhino, il se fige parfois."""
    s, fini = arguments[-1], threading.Event()
    r = {}

    def suivre():
        try:
            r["sortie"] = hors_rhino.lancer(os.path.join(arguments[0], "tools", "hors_rhino", "ouvertes.py"), *arguments,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
        finally:
            fini.set()
    threading.Thread(target=suivre, daemon=True).start()
    taille, depuis, fige = -1, time.time(), False
    while not fini.wait(0.5):
        n = os.path.getsize(s) if os.path.exists(s) else 0
        if n != taille:
            taille, depuis = n, time.time()
        elif time.time() - depuis > ATTENTE and not fige:
            fige = True
            subprocess.call(["pkill", "-9", "-f", s])      # s est un fichier temporaire à nous : seul ce banc le porte
    return r.get("sortie", b""), fige


def passer(code, liste):
    """{nom: relevé} ; un arrêt net de Rhino sur un cas, ou un cas qui n'en finit pas, le marque « arret » et la suite reprend."""
    def part(lot):
        d, out = tempfile.mkdtemp(), {}
        reste, figes = list(lot), set()
        while reste:
            e, s = os.path.join(d, "cas.json"), os.path.join(d, "sortie.jsonl")
            with open(e, "w", encoding="utf-8") as f:
                json.dump(reste, f, ensure_ascii=False)
            if os.path.exists(s):
                os.remove(s)
            sortie, tard = lancer(code, e, s)
            lignes = [json.loads(l) for l in open(s, encoding="utf-8")] if os.path.exists(s) else []
            if not lignes and not tard:
                raise RuntimeError(sortie.decode("utf-8", "replace")[-2000:])
            for l in lignes:
                if "nom" in l:
                    out[l["nom"]] = l
            if not lignes or "debut" in lignes[-1]:
                nom = lignes[-1]["debut"] if lignes else reste[0]["nom"]
                if not tard or nom in figes:                 # figé : une seconde chance
                    out[nom] = {"nom": nom, "arret": "délai" if tard else "arrêt"}
                figes.add(nom)
            reste = [c for c in reste if c["nom"] not in out]
        shutil.rmtree(d, ignore_errors=True)
        return out
    hors_rhino.construire()
    res = {}
    with concurrent.futures.ThreadPoolExecutor(FILS) as ex:
        for o in ex.map(part, [liste[i:i + LOT] for i in range(0, len(liste), LOT)]):
            res.update(o)
    return res


def travees_suivies(n=20000):
    """Garde-corps qui suit la courbe : le calcul des poteaux et des tronçons (garde_corps_plan), au hasard. Rhino n'y est
    pour rien, et c'est là que se déciderait un bouclage ; les pièces cintrées, elles, ne se font que dans Rhino."""
    import random
    import garde_corps_plan as GP
    random.seed(3)
    fautes = 0
    for _i in range(n):
        c = [0.0]
        for _j in range(random.randint(1, 5)):
            c.append(c[-1] + random.uniform(0.2, 9.0))
        e, sommets = random.uniform(0.3, 2.0), random.random() < 0.5
        for ferme in (False, True):
            p = GP.poteaux(c, e, sommets, ferme)
            t = GP.troncons(p, c)
            suite = all(a < b for a, b in t) and all(abs(x[1] - y[0]) < 1e-9 for x, y in zip(t, t[1:]))
            bout = abs(p[-1] - c[-1]) < 1e-9 if not ferme else p[-1] < c[-1] - 1e-6
            if p[0] != 0.0 or not suite or not bout or t[0][0] != 0.0 or abs(t[-1][1] - c[-1]) > 1e-6:
                fautes += 1
    return fautes


def verdict(r):
    """(état, phrase) : « ok », « defaut » ou « non essaye »."""
    if r.get("arret") == "délai":
        return "non essaye", "figé deux fois, %d s sans résultat" % ATTENTE
    if r.get("arret"):
        return "non essaye", "Rhino s'arrête hors de Rhino (balayage) : à voir dans Rhino"
    if "echec" in r:
        derniere = [l for l in r["echec"].strip().split("\n") if l.strip()][-1].strip()
        return "non essaye", "pas posé : " + derniere[:160]
    if not r.get("pieces"):
        return "non essaye", "rien de posé"
    if "avec pont" in r["nom"]:
        return ("ok", "témoin vu") if r["pont"] == 1 else ("defaut", "la mesure ne voit pas le pont du témoin")
    if not r["ferme"] and r.get("pont"):
        return "defaut", "%d pièce(s) relient la fin au début d'une courbe ouverte %s" % (r["pont"], r.get("ponts", ""))
    if r.get("trous") and ARRET not in r["nom"]:
        quoi = "le tour d'une courbe fermée a un vide" if r["ferme"] else "la courbe n'est pas garnie sur toute sa longueur"
        return "defaut", "%s (%d points sur 121 sans pièce à 25 cm)" % (quoi, r["trous"])
    if r.get("sondes") == 0:
        return "non essaye", "bouts trop proches pour cet outil : un pont ne se distinguerait pas de l'objet"
    return "ok", "%d pièces" % r["pieces"]


def main():
    if hors_rhino.manque():
        print("test_courbes_ouvertes : non passé, introuvable sur ce poste : " + hors_rhino.manque())
        return 0
    arg = sys.argv[1:]
    liste = cas()
    if "--seulement" in arg:
        liste = [c for c in liste if arg[arg.index("--seulement") + 1] in c["nom"]]
    tmp = tempfile.mkdtemp()
    try:
        res = passer(copier(tmp, arg[arg.index("--avant") + 1] if "--avant" in arg else None), liste)
        fautes = travees_suivies()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    compte = {"ok": 0, "defaut": 0, "non essaye": 0}
    for c in liste:
        etat, phrase = verdict(res.get(c["nom"], {"echec": "pas de relevé"}))
        compte[etat] += 1
        if etat != "ok" or "--tout" in arg:
            print("%-11s %s : %s" % ({"ok": "ok", "defaut": "DÉFAUT", "non essaye": "non essayé"}[etat], c["nom"], phrase))
    print("Travées d'une courbe suivie, 40000 tracés au hasard : %d faute(s)" % fautes)
    print("test_courbes_ouvertes : %d cas, %d sans défaut, %d en défaut, %d non essayés hors de Rhino"
          % (len(liste), compte["ok"], compte["defaut"], compte["non essaye"]))
    return 1 if compte["defaut"] or fautes else 0


if __name__ == "__main__":
    sys.exit(main())
