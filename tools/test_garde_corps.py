# -*- coding: utf-8 -*-
"""Essai hors Rhino de rhino/garde_corps_plan.py (répartition le long d'une courbe). python3 -B tools/test_garde_corps.py"""
from __future__ import division, print_function
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import garde_corps_plan as GP

proche = lambda a, b, e=1e-9: len(a) == len(b) and all(abs(x - y) <= e for x, y in zip(a, b))

# droite de 5 m, entraxe 1,5 : 4 travées de 1,25
p = GP.poteaux([0, 5.0], 1.5)
assert proche(p, [0, 1.25, 2.5, 3.75, 5.0]), p
# L de 4 + 3 m : un poteau à l'angle, chaque côté réparti séparément
p = GP.poteaux([0, 4.0, 7.0], 1.5)
assert 4.0 in p and max(b - a for a, b in zip(p, p[1:])) <= 1.5 and len(p) == 6, p
# sans poteau à l'angle : la travée qui le contient y est recoupée
p = GP.poteaux([0, 4.0, 7.0], 1.5, sommets=False)
assert 4.0 not in p
t = GP.troncons(p, [0, 4.0, 7.0])
assert any(abs(b - 4.0) < 1e-9 for _a, b in t) and abs(sum(b - a for a, b in t) - 7.0) < 1e-9 and len(t) == 6, t
# longueur juste divisible, au bruit près : pas de travée de trop
assert len(GP.poteaux([0, 4.5 + 1e-12], 1.5)) == 4
# courbe fermée : pas de poteau en double au raccord, mais la dernière travée existe
p = GP.poteaux([0, 6.0], 1.5, ferme=True)
assert proche(p, [0, 1.5, 3.0, 4.5]) and len(GP.troncons(p, [0, 6.0])) == 4
# courbe plus courte que l'entraxe
assert proche(GP.poteaux([0, 0.4], 1.5), [0, 0.4])
# barreaux : jamais sur un poteau, jamais plus écartés que demandé
for L in (0.05, 0.11, 0.3, 1.0, 1.43):
    b = [0.0] + GP.barreaux(0.0, L, 0.11) + [L]
    assert max(y - x for x, y in zip(b, b[1:])) <= 0.11 + 1e-9 and min(y - x for x, y in zip(b, b[1:])) > 0.01, (L, b)
# travées d'un même arc : même forme locale, donc un seul bloc ; courbure inverse : une autre
def arc(a0, a1, r=6.0, n=12):
    q = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    return GP.forme_locale([(3 + r * math.cos(a), r * math.sin(a), 0.2) for a in q], (-math.sin(a0), math.cos(a0)))
assert arc(0.0, 0.2) == arc(1.0, 1.2) == arc(2.9, 3.1)
assert arc(0.0, 0.2) != arc(0.0, 0.21)
assert arc(0.0, 0.2)[0] == [0.0, 0.0, 0.0] and "-0.0" not in repr(arc(0.0, 0.2))
# droites reconnues dans un découpage sans courbe d'origine : droite, arc, droite
assert GP.longs_segments([3.0] + [0.2] * 9 + [2.0]) == [True] + [False] * 9 + [True]
assert GP.longs_segments([4.0]) == [True] and GP.longs_segments([0.2] * 5) == [False] * 5
assert GP.divisions(1.4) == 14 and GP.divisions(0.2) == 8 and GP.divisions(1000) == 400
print("garde_corps_plan : tout passe")
