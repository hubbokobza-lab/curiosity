# -*- coding: utf-8 -*-
"""Les démonstrations de la palette montrent-elles ce que font les outils ? Sans ouvrir Rhino (Mac, Rhino 9 installé).

    python3 -B tools/test_demos.py                         toutes (5 min environ, six essais à la fois)
    python3 -B tools/test_demos.py banquette moulure       celles-là
    … --exiger           un objet qui ne suit pas sa courbe est un défaut, même s'il est dans PAS_ENCORE

Lit la liste DEMOS de tools/demos_palette.py. Pour chacune :
  1. l'objet posé sur la première courbe, puis la courbe remplacée par celle du milieu et celle de la fin : après
     gdl_lien.mettre_a_jour, il est le même que posé à neuf sur cette courbe (mêmes pièces, à 1 mm près) ;
     un outil posé en un point (profil, céramiques) : sa fenêtre rouverte et le point du profil tiré donnent l'objet de l'image ;
  2. chaque type montré à la fin : l'outil le propose dans « Changer de type… », ou le réglage existe dans la fenêtre avec cette
     valeur, et l'objet changé est celui de l'image ;
  3. les réglages de la démonstration qui ne sont pas ceux d'une pose ordinaire, pour mémoire.
Un outil de PAS_ENCORE qui ne suit pas sa courbe est compté à part, ni bon ni mauvais ; dès qu'il la suit, il est contrôlé comme les autres.
Rend 1 s'il y a un défaut, 2 si l'essai n'a pas pu se faire. Le détail de la comparaison : tools/hors_rhino/coherence.py."""
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import demos_palette as D
import hors_rhino
import test_courbes_ouvertes as T

FILS = 6
# outils dont l'objet ne suit pas encore sa courbe (rhino/gdl_lien.py) ; retirer un nom quand son outil la suit
PAS_ENCORE = ()


def main():
    exiger = "--exiger" in sys.argv
    cles = [a for a in sys.argv[1:] if a != "--exiger"] or sorted(D.DEMOS)
    inconnus = [c for c in cles if c not in D.DEMOS]
    if inconnus:
        sys.exit("Démonstration inconnue : %s. Il y a : %s." % (", ".join(inconnus), ", ".join(sorted(D.DEMOS))))
    if hors_rhino.manque():
        print("NON ESSAYÉ : introuvable sur ce poste, " + hors_rhino.manque())
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        code = T.copier(tmp)
        hors_rhino.construire()

        def un(arg):
            cle, genre, k = arg
            E = D.etapes(D.DEMOS[cle])
            base = os.path.join(tmp, "%s-%s-%d" % arg)
            with open(base + ".json", "w", encoding="utf-8") as f:
                json.dump({"etapes": E, "suivi": [k] if genre == "suivi" else [], "types": [k] if genre == "types" else []}, f)
            r = hors_rhino.lancer(os.path.join(code, "tools", "hors_rhino", "coherence.py"), code, base + ".json", base + "-r.json", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if not os.path.exists(base + "-r.json"):
                return arg, {"suivi": [], "types": [], "reglages": [], "arret": r.stdout.decode("utf-8", "replace")[-1500:]}
            with open(base + "-r.json", encoding="utf-8") as f:
                return arg, json.load(f)
        taches = []
        for c in cles:
            E = D.etapes(D.DEMOS[c])
            n = len([e for e in E if "type" not in e])
            taches += [(c, "suivi", n // 2), (c, "suivi", n - 1)] + [(c, "types", i) for i in range(n, len(E))]
        with concurrent.futures.ThreadPoolExecutor(FILS) as ex:
            faits = dict(ex.map(un, taches))
    defauts, attente = [], []
    for c in cles:
        n, dit, attend = len(D.etapes(D.DEMOS[c])) - len(D.DEMOS[c]["types"]), [], False
        for (k, genre, i), r in faits.items():
            if k != c:
                continue
            if "arret" in r:
                defauts.append("%s, %s %d : arrêté net\n%s" % (c, genre, i, r["arret"]))
            elif not r["suivi"] and not r["types"]:
                defauts.append("%s, %s %d : aucun résultat" % (c, genre, i))
            for s in r["suivi"]:
                if s["etat"] == "pas encore" and c in PAS_ENCORE and not exiger:
                    attend = True
                elif s["etat"] != "ok":
                    defauts.append("%s, étape %d sur %d : %s" % (c, s["etape"] + 1, n, s.get("dit") or "l'objet ne suit pas sa courbe"))
                else:
                    dit.append("%s (étape %d)" % ("point tiré" if s.get("geste") else "suit", s["etape"] + 1))
            for t in r["types"]:
                if t["etat"] != "ok":
                    defauts.append("%s, « %s » (%s) : %s" % (c, t["type"], "changement de type" if t["autre"] else "réglage", t.get("dit")))
                else:
                    dit.append("« %s »" % t["type"])
        if attend:
            attente.append(c)
        elif c in PAS_ENCORE and any(d.startswith("suit") for d in dit):
            dit.append("suit sa courbe : à retirer de PAS_ENCORE")
        print("%-12s %s" % (c, ", ".join((["ne suit pas encore sa courbe"] if attend else []) + dit)))
        reg = next((r["reglages"] for (k, _g, _i), r in faits.items() if k == c and r["reglages"]), [])
        if reg:
            print("%-12s   réglé : %s" % ("", " ; ".join("%s %s (défaut : %s)" % (a, json.dumps(b, ensure_ascii=False)[:90], ("%s" % d)[:90]) for a, b, d in reg)))
    print("\n%d défaut(s) ; %d démonstration(s) dont l'objet ne suit pas encore sa courbe%s." % (len(defauts), len(attente), " : " + ", ".join(attente) if attente else ""))
    for d in defauts:
        print("  DÉFAUT " + d)
    return 1 if defauts else 0


if __name__ == "__main__":
    sys.exit(main())
