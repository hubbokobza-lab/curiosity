#! python 3
# -*- coding: utf-8 -*-
"""Essai de l'import IFC dans Rhino 8 ou 9, sans aucune fenêtre :
    _-RunPythonScript "<dossier Curiosity>/tools/rhino_essai_ifc.py"
Fabrique l'exemple de test_ifc.py à x = -300 m, l'importe, mesure, puis efface les seuls objets et calques
créés ici (par identifiant). Ne touche ni aux vues ni à l'annulation. Rapport : essai-ifc.txt, dossier temporaire.
IfcOpenShell doit déjà être installé (lancer gdl_ifc.py une fois), ou son dossier donné par CURIOSITY_IFC.
"""
from __future__ import print_function
import os, sys, tempfile, traceback
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for p in (os.path.join(R, "tools"), os.path.join(R, "rhino")):
    if p not in sys.path:
        sys.path.insert(0, p)
if os.environ.get("CURIOSITY_IFC"):
    sys.path.append(os.environ["CURIOSITY_IFC"])
import Rhino
import scriptcontext as sc

lignes = []


def dire(t):
    lignes.append(t)
    print(t)


def verifier(nom, vrai, detail=""):
    dire("%s  %s %s" % ("OK    " if vrai else "ÉCHEC ", nom, detail))


def presents(doc):
    """Objets et calques encore là (Objects.Count compterait aussi les objets effacés)."""
    r = Rhino.DocObjects.ObjectEnumeratorSettings()
    r.HiddenObjects = r.LockedObjects = True
    return (set(str(o.Id) for o in doc.Objects.GetObjectList(r)),
            set(str(c.Id) for c in doc.Layers if not c.IsDeleted))


def essai():
    import gdl_core, gdl_ifc, test_ifc
    doc = sc.doc
    dire("Rhino %s, Python %d.%d, unité %s" % (Rhino.RhinoApp.Version, sys.version_info[0], sys.version_info[1],
                                               doc.ModelUnitSystem))
    chemin = os.path.join(tempfile.mkdtemp(), "essai import IFC.ifc")
    test_ifc.petit(-300000).write(chemin)
    avant = presents(doc)
    for par_etage in (False, True):
        b = gdl_ifc.importer(chemin, par_etage=par_etage)
        try:
            gdl_ifc.rapport(b)
            pose = presents(doc)
            verifier("4 objets de plus dans le document", len(pose[0] - avant[0]) == 4)
            objs = dict((o.Attributes.Name, o) for o in (doc.Objects.FindId(i) for i in b["objets"]))
            verifier("4 objets", len(b["objets"]) == 4, str(sorted(objs)))
            mur = objs["Mur A"]
            k = gdl_core.unit_factor(doc)
            v = Rhino.Geometry.VolumeMassProperties.Compute(mur.Geometry).Volume / k ** 3
            verifier("mur fermé", mur.Geometry.IsClosed)
            verifier("volume du mur percé 2,712 m3", abs(v - 2.712) < 1e-3, "%.4f" % v)
            bb = mur.Geometry.GetBoundingBox(True)
            verifier("place du mur, x = -300 m", abs(bb.Min.X / k + 300) < 1e-3, "%.3f" % (bb.Min.X / k))
            c = mur.Attributes.ObjectColor
            verifier("couleur", (c.R, c.G, c.B) == (204, 102, 51), "%d %d %d" % (c.R, c.G, c.B))
            verifier("propriété", mur.Attributes.GetUserString("Pset_WallCommon.FireRating") == "REI 60")
            verifier("étage", mur.Attributes.GetUserString("Étage") == "RDC")
            dire("       calque : " + doc.Layers[mur.Attributes.LayerIndex].FullPath)
        finally:
            for i in b["objets"]:
                doc.Objects.Delete(i, True)
            for i in reversed(b["calques"]):  # les sous-calques d'abord
                calque = doc.Layers.FindId(i)
                if calque is not None:
                    doc.Layers.Delete(calque.Index, True)
    apres = presents(doc)
    verifier("document rendu comme avant", apres == avant, "%d objets, %d calques" % (len(apres[0]), len(apres[1])))


try:
    essai()
except Exception:
    dire("ÉCHEC\n" + traceback.format_exc())
dire("FIN")
sortie = os.path.join(tempfile.gettempdir(), "essai-ifc.txt")
with open(sortie, "w", encoding="utf-8") as f:
    f.write("\n".join(lignes))
print("Rapport : " + sortie)
