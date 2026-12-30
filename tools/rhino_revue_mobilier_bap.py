# -*- coding: utf-8 -*-
u"""Pose en rangées, une fois chacune, les pièces de mobilier dessinées d'après plans cotés, et contrôle leur boîte.

Loin de l'origine, sur le calque « Curiosity revue mobilier », une rangée par famille, un nom écrit devant chaque pièce.
N'ouvre aucune fenêtre et ne pose aucune question. Chaque objet, bloc, matériau et calque créé est noté dans
curiosity_revue_mobilier.json (dossier temporaire) ; le nettoyage n'efface que ceux-là.

Réglages, par sc.sticky avant de lancer :
    curiosity_revue_mobilier = "poser" (défaut) | "effacer"
    curiosity_revue_familles = ["Luminaires", ...]   ces familles seulement (défaut : toutes)
    curiosity_revue_formats  = True                  une pièce par format, au lieu de la seule valeur par défaut
Lancer :  _-RunPythonScript ".../tools/rhino_revue_mobilier_bap.py"
Rapport : curiosity_revue_mobilier.txt, à côté du .json. Passe par curiosity.poser, donc pas par les fenêtres d'options :
celles-ci se vérifient avec tools/rhino_pose_selecteur.py."""
from __future__ import division, print_function
import io
import json
import os
import sys
import tempfile
import time
import traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
for _p in (os.path.join(RACINE, "rhino"), RACINE):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

import System
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc

CALQUE = "Curiosity revue mobilier"
ORIGINE = (500.0, 500.0)                  # mètres
JEU, RANG, LIGNE = 0.60, 1.20, 30.0       # entre deux pièces, entre deux rangées, longueur d'une rangée
JOURNAL = os.path.join(tempfile.gettempdir(), "curiosity_revue_mobilier.json")
RAPPORT = JOURNAL[:-5] + ".txt"
TOL = 0.006

doc = Rhino.RhinoDoc.ActiveDoc
sc.doc = doc


def lire():
    if not os.path.exists(JOURNAL):
        return {}
    with io.open(JOURNAL, encoding="utf-8") as f:
        return json.load(f)


def ecrire(j):
    t = json.dumps(j, indent=1)
    with io.open(JOURNAL, "w", encoding="utf-8") as f:
        f.write(t if isinstance(t, type(u"")) else t.decode("utf-8"))


def tables():
    """Blocs, matériaux et calques vivants : comparés juste avant et juste après chaque pose, jamais sur la durée du script."""
    return (set(str(d.Id) for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted),
            set(str(m.Id) for m in doc.Materials if m is not None and not m.IsDeleted),
            set(str(c.Id) for c in doc.Layers if c is not None and not c.IsDeleted))


def effacer():
    j = lire()
    if not j:
        print(u"Rien à effacer : aucun journal de revue.")
        return
    if j["document"] != doc.RuntimeSerialNumber:
        print(u"La revue a été posée dans un autre document : l'activer, puis relancer.")
        return
    G = lambda s: System.Guid(s)
    n = 0
    for i in j["objets"]:
        o = doc.Objects.FindId(G(i))
        if o is not None and not o.IsDeleted:
            n += bool(doc.Objects.Delete(o, True))
    for i in j["blocs"]:
        d = doc.InstanceDefinitions.FindId(G(i))
        if d is not None and not d.IsDeleted and not d.GetReferences(1):   # encore employé ailleurs : gardé
            doc.InstanceDefinitions.Delete(d.Index, False, True)
    reste = rdo.ObjectEnumeratorSettings()
    reste.HiddenObjects = reste.LockedObjects = reste.IdefObjects = True
    objets = [o for o in doc.Objects.GetObjectList(reste)]
    mats, cals = set(o.Attributes.MaterialIndex for o in objets), set(o.Attributes.LayerIndex for o in objets)
    for m in [m for m in doc.Materials if m is not None and not m.IsDeleted and str(m.Id) in j["materiaux"] and m.Index not in mats]:
        doc.Materials.DeleteAt(m.Index)
    for c in [c for c in doc.Layers if c is not None and not c.IsDeleted and str(c.Id) in j["calques"] and c.Index not in cals]:
        if c.Index != doc.Layers.CurrentLayerIndex:
            doc.Layers.Delete(c.Index, True)
    os.remove(JOURNAL)
    doc.Views.Redraw()
    print(u"Revue effacée : %d objets." % n)


def variantes(p, tous):
    """[réglages] à poser : ceux par défaut, et au besoin un jeu par format."""
    if tous:
        for q in p["params"]:
            if q[0] == "format":
                return [{"format": k[0]} for k in q[6]]
    return [{}]


def poser():
    if lire():
        print(u"Une revue est déjà posée : l'effacer d'abord (curiosity_revue_mobilier = \"effacer\").")
        return
    import curiosity
    import gdl_mobilier_pieces as mp
    k = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
    familles = sc.sticky.get("curiosity_revue_familles")
    tous = bool(sc.sticky.get("curiosity_revue_formats"))
    j = {"document": doc.RuntimeSerialNumber, "objets": [], "blocs": [], "materiaux": [], "calques": []}
    avant = tables()
    ic = doc.Layers.FindByFullPath(CALQUE, -1)
    if ic < 0:
        c = rdo.Layer()
        c.Name = CALQUE
        ic = doc.Layers.Add(c)
    j["calques"] += list(tables()[2] - avant[2])
    ecrire(j)
    par = {}
    for m in mp.MODULES:
        for cle, p in m.PIECES.items():
            par.setdefault(p["famille"], []).append((p["nom"], cle, p))
    lignes, bons, n, y = [], 0, 0, ORIGINE[1]
    doc.Views.RedrawEnabled = False
    try:
        for fam in sorted(par):
            if familles and fam not in familles:
                continue
            x, fond = ORIGINE[0], 0.0
            for nom, cle, p in sorted(par[fam], key=lambda t: t[1]):
                for reg in variantes(p, tous):
                    v = dict(p["reglages"], **reg)
                    A, B, Z = mp.outils.dimensions(p, v) if p["dims"] else p["taille"]
                    if x > ORIGINE[0] and x + A > ORIGINE[0] + LIGNE:
                        x, y, fond = ORIGINE[0], y + fond + RANG, 0.0
                    n += 1
                    t, a, dit = time.time(), tables(), u""
                    try:
                        ids = curiosity.poser("mobilier:" + cle, (x * k, y * k, 0.0), **reg)
                        j["objets"] += [str(i) for i in ids]
                        bb = rg.BoundingBox.Empty
                        for i in ids:
                            o = doc.Objects.FindId(i)
                            at = o.Attributes.Duplicate()
                            at.LayerIndex = ic
                            doc.Objects.ModifyAttributes(o, at, True)
                            bb.Union(o.Geometry.GetBoundingBox(True))
                        d = [(bb.Max.X - bb.Min.X) / k, (bb.Max.Y - bb.Min.Y) / k, (bb.Max.Z - bb.Min.Z) / k]
                        dit = u"%.3f x %.3f x %.3f" % tuple(d)
                        ok = max(abs(q - r) for q, r in zip(d, (A, B, Z))) <= TOL
                        if not ok:
                            dit += u", attendu %.3f x %.3f x %.3f" % (A, B, Z)
                    except Exception:
                        ok, dit = False, traceback.format_exc().strip().splitlines()[-1]
                        dit = dit if isinstance(dit, type(u"")) else dit.decode("utf-8", "replace")
                    b = tables()
                    for i, c in enumerate(("blocs", "materiaux", "calques")):
                        j[c] += list(b[i] - a[i])
                    at = rdo.ObjectAttributes()
                    at.LayerIndex = ic
                    titre = nom if isinstance(nom, type(u"")) else nom.decode("utf-8")
                    pt = rg.Point3d(x * k, (y - 0.15) * k, 0)
                    j["objets"].append(str(doc.Objects.AddTextDot(rg.TextDot(titre + (u" " + reg["format"] if reg else u""), pt), at)))
                    ecrire(j)
                    bons += ok
                    lignes.append(u"%s %s %s | %s | %.1f s" % (u"OK  " if ok else u"RATÉ", cle, reg.get("format", u""), dit, time.time() - t))
                    x, fond = x + A + JEU, max(fond, B)
            y += fond + 2 * RANG
    finally:
        doc.Views.RedrawEnabled = True
        lignes.append(u"%d sur %d aux cotes (Rhino %s)" % (bons, n, Rhino.RhinoApp.Version))
        with io.open(RAPPORT, "w", encoding="utf-8") as f:
            f.write(u"\n".join(lignes) + u"\n")
        doc.Views.Redraw()
    print(lignes[-1] + u". Rapport : " + RAPPORT)


effacer() if sc.sticky.get("curiosity_revue_mobilier") == "effacer" else poser()
