# -*- coding: utf-8 -*-
"""Modèles 3D figés (Poly Haven…) : fiche dans le catalogue, .3dm téléchargé à la pose.

Chaque modèle a une fiche <racine>/maillages/<source>/<catégorie>/<nom>/ (meta.json, vignette.png).
Le .3dm (Rhino 7, textures comprises) est téléchargé la première fois qu'on le pose, puis gardé
dans <dossier des objets>/maillages/. Dans le modèle, un bloc par modèle, nommé « Curiosity - <nom> ».
"""
from __future__ import division, print_function, absolute_import
import os, io, json, math
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_sync

PREFIX = "MAILLAGE:"
USER_ID = "GDL_ID"  # même clé que les objets paramétriques (gdl_core.USER_ID)


def lire_meta(d):
    # lu en binaire puis décodé : Rhino 7 (IronPython 2.7) plante sur les accents en mode texte
    with io.open(os.path.join(d, "meta.json"), "rb") as f:
        return json.loads(f.read().decode("utf-8-sig"))


def _cache():
    c = os.path.join(gdl_sync.dossier(), "maillages")
    if not os.path.isdir(c):
        os.makedirs(c)
    return c


def fichier_3dm(meta, root_dev=None):
    """Chemin local du .3dm, téléchargé au besoin."""
    if root_dev:
        f = os.path.join(root_dev, "travail", "polyhaven", "3dm", meta["fichier"])
        if os.path.exists(f):
            return f
    f = os.path.join(_cache(), meta["fichier"])
    if not os.path.exists(f):
        print("Curiosity : téléchargement de « %s » (%.1f Mo)…" % (meta["nom"], meta.get("taille", 0) / 1e6))
        Rhino.RhinoApp.Wait()
        part = f + ".part"
        gdl_sync._fichier(meta["url"], part)
        if os.path.exists(f):
            os.remove(f)
        os.rename(part, f)
    return f


def nom_bloc(meta):
    return "Curiosity - " + meta["nom"]


def definition(doc, meta, root_dev=None):
    """Index de la définition de bloc du modèle, importée au besoin."""
    nom = nom_bloc(meta)
    idef = doc.InstanceDefinitions.Find(nom)
    if idef is not None and not idef.IsDeleted:
        return idef.Index
    f = fichier_3dm(meta, root_dev)
    # -Insert garde matériaux et textures, et convertit les mètres dans l'unité du modèle
    if not Rhino.RhinoApp.RunScript('_-Insert _File=_Yes _LinkMode=_Embed "%s" _Block 0,0,0 1 0' % f, False):
        return -1
    obj = doc.Objects.MostRecentObject()
    if obj is None or obj.ObjectType != rdo.ObjectType.InstanceReference:
        return -1
    idef = obj.InstanceDefinition
    doc.Objects.Delete(obj, True)
    doc.InstanceDefinitions.Modify(idef.Index, nom, "%s (%s, %s)" % (meta["nom"], meta["source"], meta["licence"]), True)
    return idef.Index


def _attributs(meta, attr=None):
    attr = attr or rdo.ObjectAttributes()
    attr.SetUserString(USER_ID, PREFIX + meta["id"])
    attr.SetUserString("Curiosity Nom", meta["nom"])
    attr.SetUserString("Curiosity Source", meta["source"])
    attr.SetUserString("Curiosity Licence", meta["licence"])
    if meta.get("auteurs"):
        attr.SetUserString("Curiosity Auteurs", ", ".join(meta["auteurs"]))
    if meta.get("page"):
        attr.SetUserString("Curiosity Page", meta["page"])
    return attr


def poser(d, root_dev=None):
    doc = sc.doc
    meta = lire_meta(d)
    idx = definition(doc, meta, root_dev)
    if idx < 0:
        rs.MessageBox("Impossible d'importer « %s »." % meta["nom"])
        return None
    pt = rs.GetPoint("Point d'insertion de « %s » (centre, au sol)" % meta["nom"])
    if pt is None:
        return None
    ang = 0.0
    p2 = rs.GetPoint("Direction (Entrée = sans rotation)", base_point=pt)
    if p2 is not None:
        ang = math.atan2(p2[1] - pt[1], p2[0] - pt[0])
    xf = rg.Transform.Multiply(rg.Transform.Translation(pt[0], pt[1], pt[2]),
                               rg.Transform.Rotation(ang, rg.Vector3d.ZAxis, rg.Point3d.Origin))
    oid = doc.Objects.AddInstanceObject(idx, xf, _attributs(meta))
    doc.Views.Redraw()
    return oid


def remplacer(oid, d, root_dev=None):
    """Remplace l'objet posé oid par le modèle du dossier d, à la même position."""
    doc = sc.doc
    obj = doc.Objects.FindId(oid)
    meta = lire_meta(d)
    idx = definition(doc, meta, root_dev)
    if obj is None or idx < 0:
        return None
    attr = obj.Attributes.Duplicate()
    attr.DeleteAllUserStrings()
    old_def = obj.InstanceDefinition
    new_id = doc.Objects.AddInstanceObject(idx, obj.InstanceXform, _attributs(meta, attr))
    doc.Objects.Delete(obj, True)
    try:
        if old_def is not None and not old_def.InUse(0):
            doc.InstanceDefinitions.Delete(old_def.Index, True, True)
    except Exception:
        pass
    rs.SelectObject(new_id)
    doc.Views.Redraw()
    return new_id
