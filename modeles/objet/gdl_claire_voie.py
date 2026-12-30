# -*- coding: utf-8 -*-
# D'après le modèle d'objet Curiosity de Bouchaud Architectes. Mention à garder.
# Fichier à copier et adapter pour ses propres objets, à partager sans les vendre ; le reste de Curiosity ne se copie pas (LICENCE.md).
"""Modèle d'objet posé sur une courbe : une claire-voie à lames verticales. À copier et à adapter, voir docs/creer-un-objet.md

Par rapport à un objet posé en un point (gdl_banc.py), ce module a deux fonctions de plus : creer(), qui lit la courbe déjà
dessinée et pose l'objet dessus, et modifier(), qui la relit quand on rouvre l'objet. Le calcul est dans claire_voie_plan.py.
Compatible IronPython 2.7 (Rhino 7) et Python 3 (Rhino 8 et 9)."""
from __future__ import division, print_function, absolute_import
import json
import math
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_core as core
from gdl_core import P, avance
import claire_voie_plan as plan

ID = "CLAIRE-VOIE"        # propre à cet objet, écrit dans chaque objet posé : ne plus le changer ensuite
PREFIX = ID + ":"         # début de ses choix dans le sélecteur
VERSION = "1"             # à augmenter quand la géométrie change à réglages égaux : le bloc est alors refait
CATEGORIE = "Extérieur"   # une des catégories de gdl_catalogue.RANGEMENT
VARIANTES = {"serree": ("Claire-voie serrée", 0.02), "ajouree": ("Claire-voie ajourée", 0.06)}   # clé -> (nom, écart par défaut)
LIEN = "Curiosity Courbe"      # texte utilisateur où l'objet retient l'identifiant de sa courbe
PLACE = "Curiosity Courbe origine"     # et l'endroit où elle était alors (« x,y,z », unités du document)
BOIS = [150, 112, 76]
EXEMPLE = {"trace": {"pts": [[0.0, 0.0], [3.0, 0.0], [3.0, 2.0]], "ferme": False}}     # pour tools/controle_objet.py : une courbe d'essai
AUTRES_TRACES = [             # et d'autres tracés que l'objet doit savoir suivre : droit, boucle à angles, boucle ronde
    {"pts": [[0.0, 0.0], [2.5, 0.0]], "ferme": False},
    {"pts": [[0.0, 0.0], [3.0, 0.0], [3.0, 2.0], [0.0, 2.0]], "ferme": True},
    {"pts": [[1.5 * math.cos(math.pi * i / 24), 1.5 * math.sin(math.pi * i / 24)] for i in range(48)], "ferme": True},
]


# ---- géométrie et fiche
def maillage(faces):
    """Maillage Rhino d'une pièce. Chaque face a ses propres sommets : les arêtes restent vives à l'affichage."""
    m = rg.Mesh()
    for f in faces:
        n = m.Vertices.Count
        for x, y, z in f:
            m.Vertices.Add(x, y, z)
        m.Faces.AddFace(n, n + 1, n + 2, n + 3)
    m.Normals.ComputeNormals()
    return m


def habiller(doc, attributs, rgb):
    """Matériau à la couleur de la pièce : sans lui, elle est blanche en mode Rendu. Le moteur a déjà mis la couleur d'objet."""
    nom = "Curiosity - teinte %d %d %d" % tuple(rgb)
    i = next((m.Index for m in doc.Materials if not m.IsDeleted and m.Name == nom), -1)
    if i < 0:
        m = rdo.Material()
        m.Name, m.DiffuseColor = nom, attributs.ObjectColor
        i = doc.Materials.Add(m)
    attributs.MaterialIndex, attributs.MaterialSource = i, rdo.ObjectMaterialSource.MaterialFromObject


def build(v):
    """Réglages -> [(géométrie en mètres, couleur [r, v, b], nom de la pièce)]. Rappelée à chaque réglage pour l'aperçu."""
    t = v["trace"]
    return [(maillage(f), v["teinte"], nom) for nom, f in plan.claire_voie(t["pts"], t["ferme"], v["hauteur"], v["lame"], v["ecart"])]


def constrain(v, change=""):
    """Accorde les réglages entre eux ; appelée à l'ouverture, puis après chaque changement. change : le réglage modifié, ou ""."""
    v, t = dict(v), v.get("trace")
    if t:                               # absent dans les essais qui ouvrent la fenêtre sans courbe
        v["ecart"] = plan.ecart_mini(t["pts"], t["ferme"], v["lame"], v["ecart"])
    return v


def spec(cle=None):
    """Fiche d'une variante ; sans clé, celle qui sert à rouvrir un objet posé. None si la variante n'existe pas."""
    if cle is None:
        cle = "ajouree"
    if cle not in VARIANTES:
        return None
    nom, ecart = VARIANTES[cle]
    return {
        "id": ID,                       # le même pour toutes les variantes : elles ne diffèrent que par leurs réglages
        "name": nom,
        "dialog_title": "Options : claire-voie",
        "general": [                    # nom, libellé, sorte, défaut, mini, maxi (en mètres)
            P("hauteur", "Hauteur", "length", 1.80, 0.40, 3.00),
            P("lame", "Largeur des lames", "length", 0.07, 0.02, 0.25),
            P("ecart", "Écart entre lames (au plus)", "length", ecart, 0.0, 0.50),
            avance(P("teinte", "Teinte du bois", "color", BOIS)),
        ],
        "tabs": [],
        "constrain": constrain,
        "build": build,
        "habiller": habiller,
        "version": VERSION,
        "creer": creer,                 # l'objet se pose lui-même, au lieu d'être posé en un point par le moteur
        "meta": {"source": "D'après le modèle d'objet Curiosity de Bouchaud Architectes"},
    }


def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(nom, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {"Claires-voies": [(VARIANTES[c][0], PREFIX + c, None, "Essentiel", "Curiosity") for c in ("ajouree", "serree")]}}


# ---- la courbe
def lire_courbe(doc, crv):
    """Courbe du dessin -> (tracé en mètres, origine en unités du document, refus). Le tracé est rangé avec les réglages : il
    doit donc rester fait de listes et de nombres."""
    k = core.unit_factor(doc)
    bb = crv.GetBoundingBox(True)
    if bb.Max.Z - bb.Min.Z > 0.002 * k:
        return None, None, u"la courbe n'est pas à plat : l'aplatir avec la commande ProjectToCPlane, puis recommencer"
    ok, pl = crv.TryGetPolyline()
    if not ok:                          # arc, courbe libre : des segments à moins de 2 mm de la courbe
        pc = crv.ToPolyline(0.002 * k, math.radians(8.0), 0.0, 0.0)
        if pc is None:
            return None, None, u"la courbe ne peut pas être découpée en segments"
        pl = pc.ToPolyline()
    o, pts = pl[0], []
    for p in pl:
        q = [round((p.X - o.X) / k, 5), round((p.Y - o.Y) / k, 5)]
        if not pts or math.hypot(q[0] - pts[-1][0], q[1] - pts[-1][1]) > 1e-4:
            pts.append(q)
    ferme = bool(crv.IsClosed)
    if ferme and len(pts) > 1:
        pts.pop()                       # le dernier point est le premier
    return {"pts": pts, "ferme": ferme}, rg.Point3d(o), plan.refus(pts, ferme)


def _courbe(doc, ident):
    """La courbe du dessin qui porte cet identifiant, ou None si elle n'existe plus."""
    g = rs.coerceguid(ident) if ident else None
    o = doc.Objects.FindId(g) if g else None
    return o.Geometry if o is not None and isinstance(o.Geometry, rg.Curve) else None


def _rejoindre(doc, oid, origine):
    """La courbe a pu être déplacée : l'objet la rejoint, sauf s'il a été mis ailleurs à la main (une copie reste où elle est)."""
    obj = doc.Objects.FindId(oid)
    xf, note = obj.InstanceXform, obj.Attributes.GetUserString(PLACE)
    ici = rg.Point3d(xf.M03, xf.M13, xf.M23)
    avant, tol = rg.Point3d(*[float(c) for c in note.split(",")]) if note else ici, doc.ModelAbsoluteTolerance
    if ici.DistanceTo(origine) > tol and ici.DistanceTo(avant) > tol:
        return oid
    attr = obj.Attributes.Duplicate()
    attr.SetUserString(PLACE, _place(origine))
    doc.Objects.ModifyAttributes(oid, attr, True)
    if ici.DistanceTo(origine) > tol:
        oid = doc.Objects.Transform(oid, rg.Transform.Translation(origine - ici), True)
    return oid


def _place(p):
    return "%.6f,%.6f,%.6f" % (p.X, p.Y, p.Z)


# ---- pose et réouverture
def creer(spec_, cid=None, values=None):
    """Pose l'objet sur une courbe existante. cid et values : courbe et réglages déjà connus (« Changer de type… »). Rend
    l'identifiant de l'objet, ou None (annulé, ou refus expliqué)."""
    doc = sc.doc
    cid = cid or rs.GetObject("Courbe déjà dessinée, à plat", rs.filter.curve, preselect=True)
    if not cid:
        return None
    trace, origine, refus = lire_courbe(doc, _courbe(doc, cid))
    if refus:
        rs.MessageBox(u"Claire-voie impossible : %s." % refus, 0, "Curiosity")
        return None
    v = core.defaults_of(spec_["tabs"], spec_["general"])
    v.update(values or {})
    v["trace"] = trace
    v = core.ask_options(spec_, v, doc)
    if v is None:
        return None
    idx, _nom = core.ensure_definition(doc, spec_, v)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, v)           # identifiant et réglages, écrits sur l'objet : c'est ce qui permet de le rouvrir
    attr.SetUserString(LIEN, str(cid))
    attr.SetUserString(PLACE, _place(origine))
    oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(rg.Vector3d(origine)), attr)
    doc.Views.Redraw()
    return oid


def modifier(oid, choisir_type=None):
    """Rouvre les options d'un objet posé. Sa courbe est relue ; si elle a disparu ou ne convient plus, il garde son tracé.
    choisir_type : donné par la commande Curiosity, pour « Changer de type… ». Rend l'identifiant, None si annulé."""
    doc = sc.doc
    obj, sp = doc.Objects.FindId(oid), spec()
    v = core.defaults_of(sp["tabs"], sp["general"])
    v.update(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS)))
    crv = _courbe(doc, obj.Attributes.GetUserString(LIEN))
    trace, origine, refus = lire_courbe(doc, crv) if crv is not None else (None, None, u"elle n'existe plus")
    if refus:
        print(u"Claire-voie : courbe d'origine inutilisable (%s), l'objet garde son tracé." % refus)
        origine = None
    else:
        v["trace"] = trace
    sp, v, remplace = core.options_ou_type(sp, v, doc, choisir_type)
    if v is None:
        return remplace                 # annulé (None), ou déjà remplacé par un autre outil
    nid = core.remplacer_instance(obj, sp, v) or obj.Id         # None : réglages inchangés
    if origine is not None:
        nid = _rejoindre(doc, nid, origine)
    rs.SelectObject(nid)
    doc.Views.Redraw()
    return nid
