# -*- coding: utf-8 -*-
"""Planche de plans du parterre de sièges, sans Rhino : huit salles, avec leur nombre de places. Les plans sont ceux de la fenêtre.
    python3 -B tools/planche_parterre.py planche.svg"""
import io
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rhino"))
import gdl_plan as GP
import parterre_habillage as PH
import parterre_plan as PP

arc = lambda cx, cy, r, a0, a1, n=24: [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
carre = lambda x, y, c: [(x - c / 2, y - c / 2), (x + c / 2, y - c / 2), (x + c / 2, y + c / 2), (x - c / 2, y + c / 2)]
RECT = [(0, 0), (14, 0), (14, 16), (0, 16)]
SALLES = [
    ("Rectangle, réglages de départ", RECT, [], [(4, 1.5), (10, 1.5)], {}),
    ("Rectangle, scène bombée, arcs en quinconce, 2 allées", RECT, [], arc(7, -4, 6.5, 125, 55), {"forme": "arc", "quinconce": 1, "centrales": 2, "recul": 1.5}),
    ("Rectangle, scène creuse, rangs parallèles", RECT, [], arc(7, 12, 10.5, 245, 295), {"forme": "parallele"}),
    ("En L, deux poteaux", [(0, 0), (18, 0), (18, 9), (10, 9), (10, 18), (0, 18)], [carre(6.8, 6, 0.4), carre(10.5, 6, 0.4)], [(3, 1), (13, 1)], {"centrales": 2}),
    ("Trapèze, allée transversale", [(4, 0), (14, 0), (18, 16), (0, 16)], [], [(6, 1.5), (12, 1.5)], {"forme": "arc", "transversales": 1, "pmr_place": "transversale", "centrales": 2}),
    ("Ronde, scène droite", arc(9, 9, 9, 0, 360, 72)[:-1], [], [(5.5, 2.2), (12.5, 2.2)], {"forme": "arc", "rayon": 5.0}),
    ("Petite salle, 7 rangs de 10", [(0, 0), (8.5, 0), (8.5, 11), (0, 11)], [], [(2, 1), (6.5, 1)], {"nb_rangs": 7, "par_rang": 10, "centrales": 0, "pmr_place": "devant"}),
    ("Grande salle, fauteuils fixes", [(0, 0), (24, 0), (28, 26), (-4, 26)], [], arc(12, -9, 11, 125, 55),
     {"forme": "arc", "largeur": 0.56, "profondeur": 0.66, "entraxe": 0.6, "entre_rangs": 1.1, "centrales": 3, "transversales": 2, "quinconce": 1})]
CHAISE = {"largeur": 0.48, "profondeur": 0.49, "entraxe": 0.53, "entre_rangs": 0.95}
FOND = {"emprise": ("#fff", "#333", 1.6), "trou": ("#777", "#555", 1), "allee": ("#e9f0f5", "#c9d4dd", 0.6), "el0": ("#decdac", "#8a7a5a", 0.6),
        "el3": ("#3b78c4", "#1f4f8f", 0.8), "scene": ("none", "#111", 4)}


def main(sortie):
    W, Ht, col = 460, 440, 4
    nl = (len(SALLES) + col - 1) // col
    o = [u'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" font-family="Helvetica,Arial,sans-serif"><rect width="100%%" height="100%%" fill="#fff"/>' % (W * col, (Ht + 66) * nl + 40)]
    for i, (nom, salle, pots, scene, reg) in enumerate(SALLES):
        pl = PP.calculer(salle, pots, scene, dict(CHAISE, **reg))
        plan = PH.plan(pl, salle, pots)
        plan["cotes"] = []
        x, y = (i % col) * W, (i // col) * (Ht + 66)
        o.append(u'<g transform="translate(%d %d)">' % (x, y))
        for g, pts, style, _p in GP.dessiner(plan, W, Ht):
            f, t, e = FOND[style]
            o.append(u'<%s points="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % ("polygon" if g == "f" else "polyline", " ".join("%.1f,%.1f" % p for p in pts), f, t, e))
        dit = PH.controle(pl)["texte"].partition(". S")[0]
        o.append(u'<text x="24" y="%d" font-size="15">%s</text><text x="24" y="%d" font-size="17" font-weight="700">%s</text><text x="24" y="%d" font-size="11.5" fill="#555">%s</text></g>'
                 % (Ht + 4, nom, Ht + 25, PP.compte(pl), Ht + 42, dit))
        print(u"%s : %s ; %s ; %s" % (nom, PP.compte(pl), dit, [c["texte"] for c in PP.constat(pl) + PP.conseils(pl)] or u"aucune règle signalée"))
    o.append(u'<text x="24" y="%d" font-size="13" fill="#555">Trait noir : scène. Beige : sièges. Bleu : places PMR (emplacement libre). Bleu pâle : allées entre les blocs.</text></svg>' % ((Ht + 66) * nl + 20))
    with io.open(sortie, "w", encoding="utf-8") as f:
        f.write(u"\n".join(o))


if __name__ == "__main__":
    main(sys.argv[1])
