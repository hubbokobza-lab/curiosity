# -*- coding: utf-8 -*-
"""Pose des tables avec leurs sièges dans un document sans fenêtre, hors de Rhino, et compare les sièges posés au plan
calculé (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/assises.py <dossier du code>

Lancé par tools/test_assises.py --pose. Vrai RhinoCommon, IronPython : les blocs imbriqués sont bien ceux que Rhino aura."""
from __future__ import division, print_function
import math
import os
import sys

CODE = sys.argv[1]
with open(os.path.join(CODE, "tools", "hors_rhino", "banc.py"), "rb") as f:      # les doublures d'Eto et de os.path du banc
    _t = f.read()
exec(_t[:_t.index(b"CODE, ENTREES, SORTIE")].replace(b"# -*- coding: utf-8 -*-", b""))

import System
import Rhino
import Rhino.Geometry as rg
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = Rhino.RhinoDoc.CreateHeadless(None)
import curiosity
import gdl_pieds as G
import gdl_core as core
import json

fautes = []
SIEGE = "gdl:gen:Chaise bistrot"


def verifier(ok, quoi):
    if not ok:
        fautes.append(quoi)
        print("  FAUTE : " + quoi)


def rectangle(L, l, x0=0.0, y0=0.0):
    k = core.unit_factor(sc.doc)
    P = [rg.Point3d(x * k, y * k, 0) for x, y in ((x0, y0), (x0 + L, y0), (x0 + L, y0 + l), (x0, y0 + l), (x0, y0))]
    return sc.doc.Objects.AddCurve(rg.PolylineCurve(P))


def cercle(r, x0, y0):
    k = core.unit_factor(sc.doc)
    return sc.doc.Objects.AddCurve(rg.Circle(rg.Point3d(x0 * k, y0 * k, 0), r * k).ToNurbsCurve())


def sieges(oid):
    """[(centre x, y en mètres, z du dessous, nom du bloc)] des blocs imbriqués de l'objet posé."""
    k = core.unit_factor(sc.doc)
    o = sc.doc.Objects.FindId(oid)
    d = sc.doc.InstanceDefinitions.FindId(o.Geometry.ParentIdefId)
    out = []
    for q in d.GetObjects():
        if isinstance(q.Geometry, rg.InstanceReferenceGeometry) and \
                not sc.doc.InstanceDefinitions.FindId(q.Geometry.ParentIdefId).Name.startswith("Curiosity Pied"):
            g = q.Geometry.Duplicate()
            g.Transform(o.Geometry.Xform)
            bb = g.GetBoundingBox(True)
            fils = sc.doc.InstanceDefinitions.FindId(q.Geometry.ParentIdefId)
            out.append((bb.Center.X / k, bb.Center.Y / k, bb.Min.Z / k, fils.Name, (bb.Max.X - bb.Min.X) / k, (bb.Max.Y - bb.Min.Y) / k))
    return out, o


def essai(nom, cid, attendu, centre, **reglages):
    reglages.setdefault("pied_hauteur", 0.75)
    ids = curiosity.poser("pieds:fuseau", cid, pied_assise=SIEGE, **reglages)
    oid = ids if isinstance(ids, System.Guid) else list(ids)[0]
    S, o = sieges(oid)
    print("%s : %d sièges posés (%s)" % (nom, len(S), ", ".join(sorted(set(s[3] for s in S)))[:80]))
    verifier(len(S) == attendu, "%s : %d sièges, attendu %d" % (nom, len(S), attendu))
    # le contour est le dessus des pieds sous plateau : le sol est à la hauteur de la table sous lui
    verifier(all(abs(s[2] + reglages["pied_hauteur"]) < 1e-3 for s in S), "%s : sièges non posés au sol (%s)" % (nom, [round(s[2], 4) for s in S]))
    # chaque siège posé est à la place calculée : son centre est à (recul + profondeur / 2) du bord, vers l'extérieur
    import json
    v = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
    plan = G.plan_assises(v, sc.doc)
    ox, oy = centre
    for pl in plan["places"]:
        cx = ox + pl["p"][0] - pl["avant"][0] * plan["profondeur"] / 2.0
        cy = oy + pl["p"][1] - pl["avant"][1] * plan["profondeur"] / 2.0
        proche = min(math.hypot(s[0] - cx, s[1] - cy) for s in S) if S else 9.0
        verifier(proche < 0.01, "%s : aucun siège à la place calculée (%.3f, %.3f), le plus proche à %.3f m" % (nom, cx, cy, proche))
    verifier(len(plan["places"]) == len(S), "%s : %d places calculées pour %d sièges posés" % (nom, len(plan["places"]), len(S)))
    return oid, v


o1, v1 = essai("table de 160 x 80", rectangle(1.60, 0.80, -300.0, 0.0), 6, (-300.0, 0.0))
o2, v2 = essai("contre un mur", rectangle(1.60, 0.80, -300.0, 5.0), 4, (-300.0, 5.0), pied_assise_mode="main", pied_assise_cote3=0)
o3, v3 = essai("table ronde de 120", cercle(0.60, -300.0, 10.0), 5, (-300.6, 9.4), pied_assise_mode="main", pied_assise_nombre=5)
o4, v4 = essai("un sur deux tiré", rectangle(2.40, 1.00, -300.0, 15.0), 8, (-300.0, 15.0), pied_assise_alterne=1)
# sans siège : aucun bloc imbriqué de plus qu'avant
ids = curiosity.poser("pieds:fuseau", rectangle(1.60, 0.80, -300.0, 20.0))
S, _o = sieges(ids if isinstance(ids, System.Guid) else list(ids)[0])
verifier(not [s for s in S if "Chaise" in s[3]], "table sans siège : des chaises posées")
# un bloc du dessin comme siège, puis « Mettre à jour depuis le bloc »
import gdl_bloc_source as BS
k = core.unit_factor(sc.doc)
boite = rg.Mesh.CreateFromBox(rg.BoundingBox(rg.Point3d(-0.2 * k, -0.2 * k, 0), rg.Point3d(0.2 * k, 0.2 * k, 0.45 * k)), 1, 1, 1)
sc.doc.InstanceDefinitions.Add("Tabouret essai", "", rg.Point3d.Origin, [boite], [Rhino.DocObjects.ObjectAttributes()])
ids = curiosity.poser("pieds:fuseau", rectangle(1.60, 0.80, -300.0, 25.0), pied_assise="bloc:Tabouret essai")
ob = ids if isinstance(ids, System.Guid) else list(ids)[0]
S, o = sieges(ob)
T = [s for s in S if s[3] == "Tabouret essai"]
print("bloc du dessin : %d tabourets" % len(T))
verifier(len(T) == 6, "bloc du dessin : %d tabourets, attendu 6" % len(T))
verifier(all(abs(s[4] - 0.4) < 1e-6 or abs(s[5] - 0.4) < 1e-6 for s in T), "bloc du dessin : taille changée")
verifier(G.blocs_sources({"pied_assise": "bloc:Tabouret essai"}) == {"pied_assise": "bloc:Tabouret essai"}, "blocs_sources")
# choisir un siège dans la fenêtre relève une table restée à la hauteur d'un pied de meuble, mais pas une table basse
s = G.spec("fuseau")
v = core.defaults_of(s["tabs"], s["general"])
v.update({"contour": {"pts": [[0, 0], [1.6, 0], [1.6, 0.8], [0, 0.8]], "forme": "polygone"}, "pied_etat": G.ETAT_ACTUEL, "pied_assise": SIEGE})
verifier(abs(s["constrain"](dict(v), "pied_assise")["pied_hauteur"] - 0.74) < 1e-9, "choisir un siège ne relève pas la table")
verifier(abs(s["constrain"](dict(v, pied_hauteur=0.45), "pied_assise")["pied_hauteur"] - 0.45) < 1e-9, "table basse de 45 cm relevée")
verifier(abs(s["constrain"](dict(v), "pied_assise_recul")["pied_hauteur"] - v["pied_hauteur"]) < 1e-9, "hauteur changée par un autre réglage")
verifier(o.Attributes.GetUserString(BS.CLE), "bloc du dessin : pas de relevé du bloc dans l'objet (Mettre à jour depuis le bloc)")

# le bloc est redessiné, plus large : la table se refait à sa place, avec ses réglages et le bloc d'aujourd'hui
avant = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
large = rg.Mesh.CreateFromBox(rg.BoundingBox(rg.Point3d(-0.3 * k, -0.2 * k, 0), rg.Point3d(0.3 * k, 0.2 * k, 0.45 * k)), 1, 1, 1)
idef = sc.doc.InstanceDefinitions.Find("Tabouret essai")
sc.doc.InstanceDefinitions.ModifyGeometry(idef.Index, [large], [Rhino.DocObjects.ObjectAttributes()])
place = o.Geometry.Xform
r, raison = G.refaire_blocs(sc.doc, o)
verifier(r is not None, "Mettre à jour depuis le bloc : refusé (%s)" % raison)
if r is not None:
    S, o = sieges(r)
    apres = json.loads(o.Attributes.GetUserString(core.USER_PARAMS))
    print("bloc redessiné : %d tabourets de %.2f m" % (len(S), max(max(s[4], s[5]) for s in S)))
    verifier(len(S) >= 4 and all(abs(max(s[4], s[5]) - 0.6) < 1e-6 for s in S), "bloc redessiné : sièges d'avant")
    verifier(o.Geometry.Xform == place, "bloc redessiné : la table a bougé")
    verifier(dict(avant) == dict(apres), "bloc redessiné : réglages changés")

# changer de type de pied garde les sièges
for m in ("fuseau", G.MODELES[-1]):
    w = G.changer_type(dict(avant), dict(core.defaults_of(G.spec(m)["tabs"], G.spec(m)["general"]), **avant)) if callable(getattr(G, "changer_type", None)) else None
    verifier(w is None or w.get("pied_assise") == "bloc:Tabouret essai", "changer de type (%s) : siège perdu" % m)

print("Bilan : %d défaut(s)" % len(fautes))
