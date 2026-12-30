# -*- coding: utf-8 -*-
# D'après le modèle d'objet Curiosity de Bouchaud Architectes. Mention à garder.
# Fichier à copier et adapter pour ses propres objets, à partager sans les vendre ; le reste de Curiosity ne se copie pas (LICENCE.md).
"""Modèle d'objet posé en un point : un banc à lattes. À copier et à adapter, voir docs/creer-un-objet.md

Le moteur (gdl_core) fait la fenêtre d'options, la pose, l'enregistrement des réglages et la réouverture. Ce module ne donne
que la fiche de l'objet et sa géométrie ; le calcul est dans banc_plan.py, sans Rhino.
Compatible IronPython 2.7 (Rhino 7) et Python 3 (Rhino 8 et 9)."""
from __future__ import division, print_function, absolute_import
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import gdl_core as core
from gdl_core import P, avance
import banc_plan as plan

ID = "BANC"               # propre à cet objet, écrit dans chaque objet posé : ne plus le changer ensuite
PREFIX = ID + ":"         # début de ses choix dans le sélecteur
VERSION = "1"             # à augmenter quand la géométrie change à réglages égaux : le bloc est alors refait
CATEGORIE = "Extérieur"   # une des catégories de gdl_catalogue.RANGEMENT
VARIANTES = {"lattes": "Banc à lattes"}     # clé (sans accent) -> nom montré
BOIS = [176, 132, 88]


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
    return [(maillage(f), v["teinte"], nom) for nom, f in plan.banc(v["longueur"], v["profondeur"], v["hauteur"])]


def spec(cle):
    """Fiche d'une variante : ce que le moteur a besoin de savoir. None si la variante n'existe pas."""
    if cle not in VARIANTES:
        return None
    return {
        "id": PREFIX + cle,             # objet posé en un point : l'identifiant est le choix du sélecteur
        "name": VARIANTES[cle],
        "dialog_title": "Options : banc à lattes",
        "general": [                    # nom, libellé, sorte, défaut, mini, maxi (en mètres)
            P("longueur", "Longueur", "length", 1.60, 0.60, 3.00),
            P("profondeur", "Profondeur", "length", 0.40, 0.25, 0.60),
            P("hauteur", "Hauteur d'assise", "length", 0.45, 0.35, 0.55),
            avance(P("teinte", "Teinte du bois", "color", BOIS)),
        ],
        "tabs": [],                     # [(titre d'onglet, [réglages])] quand il y en a plus de cinq ou six
        "constrain": None,              # aucun réglage ne dépend d'un autre ; exemple dans gdl_claire_voie.py
        "build": build,
        "habiller": habiller,
        "version": VERSION,
        "meta": {"source": "D'après le modèle d'objet Curiosity de Bouchaud Architectes"},
    }


def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(nom, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {"Bancs": [(nom, PREFIX + c, None, "Essentiel", "Curiosity") for c, nom in sorted(VARIANTES.items())]}}
