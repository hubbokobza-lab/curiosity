# -*- coding: utf-8 -*-
u"""Essai à deux documents (Rhino sur Mac) : scriptcontext.doc mis exprès sur un AUTRE document ouvert, puis
gdl_document.actif() ; un point posé par rhinoscriptsyntax doit arriver dans le document actif et y être retrouvé.
Le script n'ouvre ni ne ferme aucun document : ouvrir d'abord un second document (Fichier > Nouveau), cliquer dans
celui où l'on veut travailler, puis lancer. Le point posé est effacé.
Rapport : travail/revue/cadres/deux-documents-<moteur>.txt. Sans « #! python 3 » : IronPython ; pour Python 3,
tools/rhino_essai_deux_documents_py3.py."""
from __future__ import print_function
import io, os, sys
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RACINE, "rhino"))
import Rhino
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_document

MOTEUR = "python3" if sys.version_info[0] >= 3 else "ironpython"
L = [u"%s, Rhino %s" % (MOTEUR, Rhino.RhinoApp.Version)]
actif = Rhino.RhinoDoc.ActiveDoc
entree = sc.doc
L.append(u"à l'entrée : actif n° %s, scriptcontext.doc %s" % (
    actif.RuntimeSerialNumber, u"n° %s" % entree.RuntimeSerialNumber if isinstance(entree, Rhino.RhinoDoc)
    else type(entree).__name__))
autres = [d for d in Rhino.RhinoDoc.OpenDocuments() if d.RuntimeSerialNumber != actif.RuntimeSerialNumber]
if not autres:
    L.append(u"Un seul document ouvert : ouvrir un second document (Fichier > Nouveau), puis relancer.")
else:
    autre = autres[0]
    try:
        sc.doc = autre                                  # la panne : un autre document que l'actif
        pid = rs.AddPoint((0, 0, -120000))
        L.append(u"sans correction : point posé dans l'actif : %s ; dans l'autre : %s" % (
            actif.Objects.FindId(pid) is not None, autre.Objects.FindId(pid) is not None))
        o = autre.Objects.FindId(pid)
        if o is not None:
            autre.Objects.Delete(o, True, True)
        o = actif.Objects.FindId(pid)
        if o is not None:
            actif.Objects.Delete(o, True, True)
        sc.doc = autre
        gdl_document.actif()
        pid = rs.AddPoint((0, 0, -120000))
        bon = actif.Objects.FindId(pid) is not None and autre.Objects.FindId(pid) is None
        L.append(u"avec gdl_document.actif() : point posé dans l'actif seulement : %s ; retrouvé par rs : %s" % (
            bon, rs.coercerhinoobject(pid) is not None))
        o = actif.Objects.FindId(pid)
        if o is not None:
            actif.Objects.Delete(o, True, True)
        L.append(u"RÉSULTAT : %s" % (u"OK" if bon else u"ÉCHEC"))
    finally:
        gdl_document.actif()
dos = os.path.join(RACINE, "travail", "revue", "cadres")
if not os.path.isdir(dos):
    os.makedirs(dos)
with io.open(os.path.join(dos, "deux-documents-%s.txt" % MOTEUR), "w", encoding="utf-8") as f:
    f.write(u"\n".join(L) + u"\n")
print(u"\n".join(L))
