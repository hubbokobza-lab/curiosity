# -*- coding: utf-8 -*-
"""Vignettes des coussins, sans ouvrir Rhino : calcul et maillages par le vrai générateur (tools/hors_rhino.py), image par Blender au
même cadrage que tools/vignettes_mobilier.py.

    python3 -B tools/vignettes_coussins.py [--sortie DOSSIER]        refait les vignettes de rhino/gdl_coussin.py (30 s)"""
from __future__ import division, print_function
import io
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
FORMES = {u"Décor": (0.45, 0.45), u"À passepoil": (0.55, 0.38), u"À bouton": None, u"Galette capitonnée": (0.45, 0.45)}


def calcul(sortie):
    """IronPython, avec RhinoCommon."""
    sys.argv[1:] = [os.path.normpath(os.path.join(ICI, "..")), "", ""]
    chemin = os.path.join(ICI, "hors_rhino", "banc.py")
    with io.open(chemin, encoding="utf-8") as f:
        t = f.read()
    exec(compile(t[:t.rindex("\nmain()")].encode("utf-8"), chemin, "exec"), {"__name__": "banc", "__file__": chemin})
    import gdl_coussin as CO
    import gdl_catalogue as cat
    import gdl_matieres as mt
    lot = {"cote": 512, "passes": 48, "pieces": [], "matieres": {}}
    for nom in CO.ORDRE_PRESETS:
        s, q = CO.spec(nom), FORMES[nom]
        C = [(0.21 * math.cos(math.pi * i / 45), 0.21 * math.sin(math.pi * i / 45)) for i in range(90)] if q is None else \
            [(-q[0] / 2, -q[1] / 2), (q[0] / 2, -q[1] / 2), (q[0] / 2, q[1] / 2), (-q[0] / 2, q[1] / 2)]
        v = dict(CO.core.defaults_of(s["tabs"], []), contour=C, repere=((0, 0, 0.1), (1, 0, 0), (0, 1, 0), (0, 0, 1)), supports=CO.SOL, ordre=1)
        ms = []
        for _n, m, rgb in CO.pieces(CO.calculer(v, CO.Supports(CO.sc.doc, [v])), v, 1.0):
            k = "%d_%d_%d" % tuple(rgb)
            _nom, metal, rug, opa, lum = mt.MATERIAUX.get(tuple(rgb), ("", 0.0, 0.7, 1.0, 0.0))
            im = mt.TEXTURES.get(tuple(rgb), (None,))[0]
            lot["matieres"][k] = {"rgb": rgb, "metal": metal, "rugosite": rug, "opacite": opa, "lumiere": lum, "reflet": mt.REFLET.get(tuple(rgb)),
                                  "image": os.path.join(mt.IMAGES, im) if im else None}
            P, F = CO._triangles(m, CO.rg.Transform.Identity, 1.0)
            T = m.TextureCoordinates
            ms.append({"v": P, "f": F, "n": [(float(a.X), float(a.Y), float(a.Z)) for a in m.Normals], "t": [(float(T[i].X), float(T[i].Y)) for i in range(T.Count)], "m": k})
        lot["pieces"].append({"cle": cat.fichier(CO.PREFIX + nom), "maillages": ms, "sortie": cat.fichier(CO.PREFIX + nom), "regard": (-0.55, 0.80, -0.48), "sol": True})
    import System
    System.IO.File.WriteAllText(sortie, json.dumps(lot))
    sys.stdout.write("PRET\n")
    sys.stdout.flush()


def main():
    import subprocess
    import tempfile
    import vignettes_mobilier as VM
    sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
    import gdl_catalogue as cat
    sortie = sys.argv[sys.argv.index("--sortie") + 1] if "--sortie" in sys.argv else cat.VIGNETTES
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "lot.json")
        r = subprocess.run([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.abspath(__file__), f], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if not os.path.exists(f):
            sys.exit(r.stdout.decode("utf-8", "replace")[-2000:])
        with io.open(f, encoding="utf-8") as h:
            lot = json.load(h)
        noms = [p["sortie"] for p in lot["pieces"]]
        for p in lot["pieces"]:
            p["sortie"] = os.path.join(tmp, p["sortie"] + ".png")
        with io.open(f, "w", encoding="utf-8") as h:
            h.write(json.dumps(lot))
        r = subprocess.run([VM.BLENDER, "-b", "--factory-startup", "-noaudio", "-P", os.path.join(ICI, "vignettes_mobilier.py"), "--", f],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for n in noms:
            png = os.path.join(tmp, n + ".png")
            if not os.path.exists(png):
                sys.exit(r.stdout.decode("utf-8", "replace")[-2000:])
            VM._jpeg(png, os.path.join(sortie, n + ".jpg"))
    print("%d vignettes : %s" % (len(noms), ", ".join(noms)))


if __name__ == "__main__":
    main()
elif __name__ == "<module>":
    calcul(sys.argv[1])
