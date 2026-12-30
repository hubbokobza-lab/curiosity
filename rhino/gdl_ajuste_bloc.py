# -*- coding: utf-8 -*-
"""
gdl_ajuste_bloc : ajuster n'importe quel bloc Rhino à une case ou à une barre.

Petit module sans dépendance aux générateurs (mur-rideau, garde-corps…), IronPython 2.7 et Python 3.

Convention du bloc, celle d'un objet dessiné en vue de face :
    X = largeur, Z = hauteur (ou longueur d'une barre), Y = épaisseur ; Y = 0 est le plan de pose
    (plan des panneaux), le côté Y négatif est l'extérieur (vers l'observateur en vue de face).

Toutes les transformations rendues placent le bloc dans un repère « normalisé » de même convention :
    case  : X de 0 à largeur, Z de 0 à hauteur (coin bas gauche à l'origine), Y du bloc conservé ;
    barre : Z de 0 à longueur, section centrée sur l'axe en X, Y du bloc conservé.
Au générateur de passer de ce repère au sien.
"""
from __future__ import division, print_function, absolute_import
import Rhino
import Rhino.Geometry as rg

ETIRER, PROPORTIONS = "etirer", "proportions"
MODES = [(ETIRER, "Étirer à la taille de la case"), (PROPORTIONS, "Garder ses proportions, centré dans la case")]
CONVENTION = ("Dessiner le bloc debout, vu de face : X = largeur, Z = hauteur, Y = épaisseur. L'épaisseur est gardée, et Y = 0 "
              "se place sur la ligne de pose. X et Z sont mis à la taille voulue, où que soit l'origine du bloc")


def boite(idef):
    """Boîte englobante d'une définition de bloc (blocs imbriqués compris), ou None si vide."""
    bb = rg.BoundingBox.Empty
    for o in idef.GetObjects():
        g = o.Geometry
        if g is not None:
            bb.Union(g.GetBoundingBox(True))
    return bb if bb.IsValid else None


def _echelle(sx, sy, sz):
    return rg.Transform.Scale(rg.Plane.WorldXY, sx, sy, sz)


def _div(a, b):
    return a / b if abs(b) > 1e-12 else 1.0


def case(bb, largeur, hauteur, mode=ETIRER):
    """Transformation qui met le bloc (boîte bb) dans la case largeur x hauteur (repère normalisé).
    ETIRER : X et Z mis à la taille de la case, épaisseur Y conservée.
    PROPORTIONS : une seule échelle (la plus grande qui tient), bloc centré dans la case."""
    d = bb.Diagonal
    if mode == PROPORTIONS:
        s = min(_div(largeur, d.X) if d.X > 1e-12 else 1e30, _div(hauteur, d.Z) if d.Z > 1e-12 else 1e30)
        if s >= 1e29:
            s = 1.0
        t = rg.Transform.Translation(-bb.Center.X, 0.0, -bb.Center.Z)
        x = rg.Transform.Multiply(_echelle(s, s, s), t)
        return rg.Transform.Multiply(rg.Transform.Translation(largeur / 2.0, 0.0, hauteur / 2.0), x)
    t = rg.Transform.Translation(-bb.Min.X, 0.0, -bb.Min.Z)
    return rg.Transform.Multiply(_echelle(_div(largeur, d.X), 1.0, _div(hauteur, d.Z)), t)


def barre(bb, longueur):
    """Transformation qui étire le bloc sur une longueur (repère normalisé : axe Z), section conservée
    et centrée en X. La plus grande des dimensions X et Z du bloc est prise comme sa longueur : un
    profil dessiné couché (selon X) est redressé."""
    d = bb.Diagonal
    xf = rg.Transform.Identity
    if d.X > d.Z:   # dessiné couché : X devient Z (rotation d'un quart de tour autour de Y)
        xf = rg.Transform.Rotation(-1.5707963267948966, rg.Vector3d.YAxis, rg.Point3d.Origin)
        b2 = rg.BoundingBox(bb.Min, bb.Max)
        b2.Transform(xf)
        bb, d = b2, b2.Diagonal
    t = rg.Transform.Translation(-bb.Center.X, 0.0, -bb.Min.Z)
    x = rg.Transform.Multiply(_echelle(1.0, 1.0, _div(longueur, d.Z)), rg.Transform.Multiply(t, xf))
    return x
