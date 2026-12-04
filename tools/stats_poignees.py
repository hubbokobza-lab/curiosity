# -*- coding: utf-8 -*-
"""Combien d'objets déclarent des poignées éditables ? python3 tools/stats_poignees.py [N échantillon]"""
from __future__ import division, print_function, absolute_import
import os, sys, random, collections, unicodedata
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from gdl import Library, Interpreter
from gdl import poignees as P

HORS = ("escalier", "stair", "fenêtres", "portes", "doors and windows", "garde-corps", "railing", "mur-rideau", "curtain")
lib = Library(["hsf"], cache_file="cache/index.json")
objs = [p for p in lib.objects() if not any(h in unicodedata.normalize("NFC", p.path).lower() for h in HORS)]
n = int(sys.argv[1]) if len(sys.argv) > 1 else len(objs)
random.Random(1).shuffle(objs)
c = collections.Counter()
params = collections.Counter()
for i, part in enumerate(objs[:n]):
    try:
        hs = P.hotspots_objet(Interpreter, lib, part, {})
    except Exception as ex:
        c["erreur"] += 1
        continue
    pr = P.prises(hs)
    decl = set(g["param"] for _p, l in pr for g in l if not (g["param"] == "zzyzx" and any(h.get("src") == "hauteur" for h in hs)))
    kinds = set(g["kind"] for _p, l in pr for g in l)
    c["objets"] += 1
    c["avec poignées déclarées" if decl else "sans poignée déclarée"] += 1
    if P.ANGLE in kinds:
        c["avec angle"] += 1
    if decl - {"a", "b", "zzyzx"}:
        c["avec autres paramètres que A/B/ZZYZX"] += 1
    for p in decl:
        params[p] += 1
    print("%4d %-40s %s" % (i, part.name[:40], ",".join(sorted(decl))), flush=True)
print(dict(c))
print(params.most_common(25))
