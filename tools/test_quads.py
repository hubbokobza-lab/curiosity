# -*- coding: utf-8 -*-
"""Part de triangles des maillages que Curiosity écrit lui-même, entrée par entrée du sélecteur, sans ouvrir Rhino.

    python3 -B tools/test_quads.py                    # échoue si une entrée dépasse son seuil (45 s)
    python3 -B tools/test_quads.py --avant c648d1a    # compare aussi à un commit : boîte, aire, volume, arêtes de l'aperçu, images
    python3 -B tools/test_quads.py --seulement MOBILIER2:gueridon

Pour un solide (Brep), le mailleur hors de Rhino est factice : on vérifie seulement qu'il est passé par gdl_maillage_leger.finir, qui
lui donne ses quadrilatères ; leur nombre se mesure dans Rhino (tools/rhino_quads_solides.py). Le banc remplace les balayages, qui ne
marchent pas hors de Rhino (tools/hors_rhino/banc.py). La fenêtre demande la bibliothèque FRA-SUI : sans elle, « hors banc »."""
from __future__ import print_function
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hors_rhino
RACINE = hors_rhino.RACINE
FILS = 6
SEUIL = 8.0    # % de triangles, au plus. Ce qui reste : les bouts de lattes longues, où deux triangles ne font pas un quadrilatère convexe
REDESSINE = {"VEGETATION:": 0.04, "EMPRISE:vegetation": 0.04, "BANQUETTE:Brasserie": 0.001}
# formes redessinées pour se passer de triangles (pointes, fleurs, boutons) : seule la boîte est comparée, à cette part près


def entrees():
    import test_vignettes
    return [e["choix"] for e in test_vignettes.entrees()[1]]


def passer(code, liste, donnees):
    """{choix: relevé} ; un arrêt net de Rhino sur une entrée la marque « arret » et la suite reprend."""
    def part(choix):
        d, out = tempfile.mkdtemp(), {}
        reste = list(choix)
        while reste:
            e, s = os.path.join(d, "entrees.json"), os.path.join(d, "sortie.jsonl")
            with open(e, "w", encoding="utf-8") as f:
                json.dump(reste, f, ensure_ascii=False)
            if os.path.exists(s):
                os.remove(s)
            r = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "banc.py"), code, e, s, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            lignes = [json.loads(l) for l in open(s, encoding="utf-8")] if os.path.exists(s) else []
            if not lignes:
                raise RuntimeError(r.stdout.decode("utf-8", "replace")[-2000:])
            for l in lignes:
                if "choix" in l:
                    out[l["choix"]] = l
            if "debut" in lignes[-1]:
                out[lignes[-1]["debut"]] = {"choix": lignes[-1]["debut"], "arret": True}
            reste = [c for c in reste if c not in out]
        shutil.rmtree(d, ignore_errors=True)
        return out
    os.environ["CURIOSITY_DATA"] = donnees
    hors_rhino.construire()
    res = {}
    with concurrent.futures.ThreadPoolExecutor(FILS) as ex:
        for o in ex.map(part, [liste[i::FILS] for i in range(FILS) if liste[i::FILS]]):
            res.update(o)
    return res


def somme(r):
    """(triangles, quadrilatères) des maillages d'une entrée."""
    m = [p for p in r.get("pieces", ()) if "tri" in p]
    return sum(p["tri"] for p in m), sum(p["quad"] for p in m)


def comparer(a, b, jeu=0.0):
    """Ce qui a changé de forme entre deux relevés de la même entrée. Les solides ne sont pas comparés : hors de Rhino, un onglet
    de corniche ne se coupe pas deux fois pareil."""
    out = []
    pa, pb = a.get("pieces", []), b.get("pieces", [])
    if len(pa) != len(pb):
        return ["%d pièces au lieu de %d" % (len(pb), len(pa))]
    for i, (x, y) in enumerate(zip(pa, pb)):
        if "tri" not in x or "tri" not in y:
            continue
        taille = max(v - u for u, v in zip(x["boite"][:3], x["boite"][3:]))
        if max(abs(u - v) for u, v in zip(x["boite"], y["boite"])) > 0.02 + jeu * taille:
            out.append("pièce %d : boîte %s -> %s" % (i, x["boite"], y["boite"]))
        if not y["valide"]:
            out.append("pièce %d : maillage refusé par Rhino" % i)
        if y["normales"] != y["sommets"]:
            out.append("pièce %d : %d normales pour %d sommets" % (i, y["normales"], y["sommets"]))
        if jeu:
            continue
        for k, nom in (("aire", "aire"), ("volume", "volume")):
            if abs(x[k] - y[k]) > 2e-3 * max(abs(x[k]), 1e-9):
                out.append("pièce %d : %s %.6g -> %.6g" % (i, nom, x[k], y[k]))
        for k, nom in (("ferme", "fermé"), ("vives", "arêtes de l'aperçu")):
            if x[k] != y[k]:
                out.append("pièce %d : %s %s -> %s" % (i, nom, x[k], y[k]))
        if bool(x["texture"]) != bool(y["texture"]) or y["texture"] not in (0, y["sommets"]):
            out.append("pièce %d : textures %d -> %d" % (i, x["texture"], y["texture"]))
    return out


def essai_coins():
    """gdl_quads.coins : une face plane coupée en morceaux retrouve ses coins, et rien d'autre n'est simplifié."""
    import math
    sys.path.insert(0, os.path.join(RACINE, "rhino"))
    import gdl_quads as Q
    n = 400
    arc = [(math.cos(i * 0.2 / n), math.sin(i * 0.2 / n), 0) for i in range(n + 1)] + [(0, 0.2, 0), (0, 0, 0)]
    carre = [(0, 0, 0), (1, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0), (1, 1, 0)]
    cas = [("carré, point sur un côté", carre, [(0, 1, 5), (1, 2, 5), (2, 3, 5), (3, 4, 5), (4, 0, 5)], [0, 2, 3, 4]),
           ("triangle", [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 2, 0)], [(0, 1, 3), (1, 2, 3)], [0, 2, 3]),
           ("arc coupé très fin", arc, [(n + 2, i, i + 1) for i in range(n)] + [(n + 2, n, n + 1)], None),
           ("équerre", [(0, 0, 0), (2, 0, 0), (2, 1, 0), (1, 1, 0), (1, 2, 0), (0, 2, 0)], [(0, 1, 2, 3), (0, 3, 4, 5)], None),
           ("coin rentrant", [(0, 0, 0), (2, 0, 0), (0.5, 0.5, 0), (0, 2, 0)], [(0, 1, 2), (0, 2, 3)], None),
           ("trou", [(0, 0, 0), (3, 0, 0), (3, 3, 0), (0, 3, 0), (1, 1, 0), (2, 1, 0), (2, 2, 0), (1, 2, 0)],
            [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], None)]
    out = []
    for nom, P, F, attendu in cas:
        q = Q.coins(lambda k: P[k], F)
        if (sorted(q) if q else None) != attendu:
            out.append("coins, %s : %s au lieu de %s" % (nom, q, attendu))
    return out


def main():
    if hors_rhino.manque():
        print("test_quads : non passé, introuvable sur ce poste : " + hors_rhino.manque())
        return 0
    arg = sys.argv[1:]
    liste = entrees()
    if "--seulement" in arg:
        liste = [c for c in liste if c.startswith(arg[arg.index("--seulement") + 1])]
    tmp = tempfile.mkdtemp()
    try:
        donnees = os.path.join(tmp, "donnees")       # une copie : le banc n'écrit rien dans les données de l'utilisateur
        source = os.path.expanduser("~/Library/Application Support/Curiosity")
        if os.path.isdir(source):
            subprocess.check_call(["cp", "-cR", source, donnees])
        else:
            os.makedirs(donnees)
        hors_rhino.indexer(donnees)
        apres, avant = passer(RACINE, liste, donnees), {}
        if "--avant" in arg:
            vieux = os.path.join(tmp, "avant")
            os.makedirs(vieux)
            git = subprocess.Popen(["git", "-C", RACINE, "archive", arg[arg.index("--avant") + 1]], stdout=subprocess.PIPE)
            subprocess.check_call(["tar", "-x", "-C", vieux], stdin=git.stdout)
            avant = passer(vieux, liste, donnees)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if "--json" in arg:
        with open(arg[arg.index("--json") + 1], "w", encoding="utf-8") as f:
            json.dump({"avant": avant, "apres": apres}, f, ensure_ascii=False)
    fautes, hors, total, solides = essai_coins(), [], [0, 0, 0, 0], 0
    for c in liste:
        r = apres[c]
        if "arret" in r or "echec" in r:
            hors.append(c)
            if c in avant and "pieces" in avant[c]:
                fautes.append("%s : ne se pose plus : %s" % (c, r.get("echec", "arrêt net")[-200:]))
            continue
        s = [p["passe"] for p in r["pieces"] if "passe" in p]
        solides += len(s)
        if not all(s):
            fautes.append("%s : %d solide(s) sur %d posé(s) sans passer par gdl_maillage_leger.finir" % (c, s.count(False), len(s)))
        t, q = somme(r)
        a = somme(avant[c]) if "pieces" in avant.get(c, {}) else (0, 0)
        total = [x + y for x, y in zip(total, a + (t, q))]
        if t + q and (avant or "--tout" in arg):
            print("%-58s %6d tri %6d quad %5.1f %%  %5.2f s   avant %6d %6d %5.1f %%  %5.2f s" % (
                (c[:58], t, q, 100.0 * t / (t + q), r["temps"]) + a + (100.0 * a[0] / max(1, sum(a)), avant.get(c, {}).get("temps", 0))))
        if t + q and 100.0 * t / (t + q) > (55.0 if "berbere" in c else SEUIL):      # vrais brins : chacun finit en pointe, par un triangle
            fautes.append("%s : %.1f %% de triangles (%d sur %d), seuil %g %%" % (c, 100.0 * t / (t + q), t, t + q, SEUIL))
        if c in avant:
            fautes += ["%s : %s" % (c, x) for x in comparer(avant[c], r, next((v for k, v in REDESSINE.items() if c.startswith(k)), 0.0))[:4]]
    for f in fautes:
        print("FAUTE " + f)
    if hors:
        print("Hors banc (%d) : %s" % (len(hors), ", ".join(hors)))
    print("%d entrées, %d solides, %d triangles et %d quadrilatères%s, %d faute(s)" % (
        len(liste) - len(hors), solides, total[2], total[3], " (avant : %d et %d)" % tuple(total[:2]) if avant else "", len(fautes)))
    return 1 if fautes else 0


if __name__ == "__main__":
    sys.exit(main())
