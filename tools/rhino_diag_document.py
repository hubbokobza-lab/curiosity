# -*- coding: utf-8 -*-
u"""Diagnostic : scriptcontext.doc est-il le document actif ? Ne change rien dans Rhino.
Écrit travail/revue/cadres/document-<moteur>.txt. Sans « #! python 3 » : IronPython ; pour Python 3,
tools/rhino_diag_document_py3.py."""
from __future__ import print_function
import io, os, sys
import Rhino
import scriptcontext as sc
import rhinoscriptsyntax as rs

MOTEUR = "python3" if sys.version_info[0] >= 3 else "ironpython"
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
L = []
actif = Rhino.RhinoDoc.ActiveDoc
L.append(u"%s, Rhino %s" % (MOTEUR, Rhino.RhinoApp.Version))
L.append(u"document actif : n° %s « %s »" % (actif.RuntimeSerialNumber, actif.Name or u"Sans titre"))
d = sc.doc
if isinstance(d, Rhino.RhinoDoc):
    L.append(u"scriptcontext.doc : n° %s « %s »" % (d.RuntimeSerialNumber, d.Name or u"Sans titre"))
    L.append(u"même document : %s" % (d.RuntimeSerialNumber == actif.RuntimeSerialNumber))
else:
    L.append(u"scriptcontext.doc : %s (pas un document Rhino)" % type(d).__name__)
try:
    for o in Rhino.RhinoDoc.OpenDocuments():
        L.append(u"  ouvert : n° %s « %s », %d objets" % (o.RuntimeSerialNumber, o.Name or u"Sans titre", o.Objects.Count))
except Exception as ex:
    L.append(u"liste des documents ouverts : %s" % ex)
sel = list(actif.Objects.GetSelectedObjects(False, False))
L.append(u"sélection dans l'actif : %d ; vue par rs.SelectedObjects : %d" % (len(sel), len(rs.SelectedObjects() or [])))
if sel:
    L.append(u"premier sélectionné retrouvé dans scriptcontext.doc : %s" % (sc.doc.Objects.FindId(sel[0].Id) is not None))
dos = os.path.join(RACINE, "travail", "revue", "cadres")
if not os.path.isdir(dos):
    os.makedirs(dos)
with io.open(os.path.join(dos, "document-%s.txt" % MOTEUR), "w", encoding="utf-8") as f:
    f.write(u"\n".join(L) + u"\n")
print(u"\n".join(L))
