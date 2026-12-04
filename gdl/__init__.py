# -*- coding: utf-8 -*-
"""Interpréteur d'un sous-ensemble de GDL (Archicad), en Python pur.

Le moteur produit une scène neutre (liste de formes avec matrices) qui ne dépend
ni de Rhino ni d'Archicad : elle se teste en ligne de commande, puis une couche
Rhino la convertit en géométrie.
"""
from __future__ import division, print_function, absolute_import
from .library import Library
from .interp import Interpreter
from .scene import Scene, Shape, bbox_of

__all__ = ["Library", "Interpreter", "Scene", "Shape", "bbox_of"]
