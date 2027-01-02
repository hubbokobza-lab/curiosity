# -*- coding: utf-8 -*-
# ruff: noqa: F821   (noms repris de mur_rideau_suit.py)
"""Temps de pose, de suivi, et poids d'un grand mur de petites pièces, avec le vrai RhinoCommon et IronPython.

    python3 -B tools/hors_rhino.py tools/hors_rhino/mur_rideau_poids.py <dossier du code> <nombre de pièces> <sortie.json> [profil]

Tuiles de 22 x 10,5 cm, pleines, sans cadre, en quinconce, sur un mur plan puis déplacé, puis étiré. Dans Rhino, les temps diffèrent."""
from __future__ import division, print_function
import io
import json
import os
import sys
import time

CODE, N, SORTIE = sys.argv[1:4]
chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mur_rideau_suit.py")
with io.open(chemin, encoding="utf-8") as f:
    t = f.read()
sys.argv = [sys.argv[0], CODE, "-", SORTIE]
t = t[:t.index("\nfor nom, f in (")]
exec(compile(t.encode("utf-8") if str is bytes else t, chemin, "exec"))
N = int(N)
MR.PANNEAUX_MAX = 10 ** 6
R_ = {"largeurs": "%g" % (.22 * K), "hauteurs": "%g" % (.105 * K), "panneau_src": "plein", "montant_src": "aucun", "traverse_src": "aucun", "bord": "",
      "joint": .005, "decalage_u": .5}
H = round((N / 1.6 * .0231) ** .5 / .105) * .105
L = round(N * .0231 / H / .22) * .22
T_, res = {}, {"mur": [L, H]}


def chrono(nom, f):
    t0 = time.time()
    r = f()
    res[nom] = round(time.time() - t0, 2)
    return r


for mod, nom in ((MR, "pieces"), (MR, "grille"), (MR, "_deposer"), (MR, "_region"), (MR, "_marquer"), (MR, "_valeurs"), (MR, "_table"), (MR, "_spec_habillee"), (MR.core, "ensure_definition"), (MR.core, "_tag"),
                 (MR.core, "_def_name"), (MR, "_calque"), (MR, "_lien"), (MR, "_pieces"), (MR, "_analyse"), (MR.core, "effacer_bloc")):
    def enveloppe(f, nom):
        def g(*a, **q):
            t0 = time.time()
            try:
                return f(*a, **q)
            finally:
                T_[nom] = T_.get(nom, 0.0) + time.time() - t0
        return g
    setattr(mod, nom, enveloppe(getattr(mod, nom), nom))
s, m = chrono("pose", lambda: poser(plan(L, H), **R_))
res["detail"] = dict((c, round(v, 2)) for c, v in T_.items() if v > .05)
res["panneaux"] = cellules(m)
res["definitions"] = len([d for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted])
res["textes"] = sum(len(c) + len(o.Attributes.GetUserString(c) or "") for o in MR.pieces_du_mur(doc, m)[:50] for c in o.Attributes.GetUserStrings().AllKeys) // 50
chrono("suivi, deplace", lambda: res.update(r1=str(geste(lambda: doc.Objects.Transform(s, va(2, 1), True), s))))
chrono("suivi, etire", lambda: res.update(r2=str(geste(lambda: doc.Objects.Replace(s, plan(L + .1, H)), s))))
import Rhino
chemin = SORTIE + ".3dm"
doc.WriteFile(chemin, Rhino.FileIO.FileWriteOptions())
res["Mo"] = round(os.path.getsize(chemin) / 1e6, 2) if os.path.exists(chemin) else None
with io.open(SORTIE, "wb") as f:
    f.write((u"%s" % json.dumps(res)).encode("utf-8"))
