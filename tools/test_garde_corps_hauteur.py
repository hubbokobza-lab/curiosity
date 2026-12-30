# -*- coding: utf-8 -*-
"""Ce que gdl_garde_corps.build refait quand la hauteur change, sans Rhino : une petite doublure compte les définitions de
blocs demandées. La main courante et les lisses ne doivent être faites qu'une fois, et posées à la bonne hauteur.
Lancer : python3 -B tools/test_garde_corps_hauteur.py"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_mur_rideau_pieces as TM      # noqa : pose la doublure de Rhino (points, vecteurs) et passe ses propres essais

import Rhino.Geometry as rg
import gdl_core as core
import gdl_garde_corps as GC
import gdl_repartition as R


class Xf(object):
    """Translation suivie ; une autre transformation ne sert pas ici."""
    def __init__(self, z=0.0):
        self.z = z
    Translation = staticmethod(lambda *a: Xf(a[2] if len(a) == 3 else a[0].Z))
    Multiply = staticmethod(lambda a, b: Xf(a.z + b.z))
    Scale = Shear = Rotation = PlaneToPlane = staticmethod(lambda *a: Xf())


Xf.Identity = Xf()
rg.Transform = Xf


class Ligne(object):
    def __init__(self, pts):
        self.pts = pts

    @property
    def Domain(self):
        L = self.GetLength()
        return type("Interval", (), {"Min": 0.0, "Max": L, "ParameterAt": staticmethod(lambda t: t * L)})

    def GetLength(self, *a):
        return sum(a.DistanceTo(b) for a, b in zip(self.pts, self.pts[1:]))

    def LengthParameter(self, s):
        """Paramètre : la longueur elle-même."""
        return True, s

    def _segment(self, s):
        for a, b in zip(self.pts, self.pts[1:]):
            d = a.DistanceTo(b)
            if s <= d + 1e-9:
                break
            s -= d
        return a, b, s / d

    def PointAt(self, s):
        a, b, t = self._segment(s)
        return a + (b - a) * t

    def TangentAt(self, s):
        a, b, _t = self._segment(s)
        v = rg.Vector3d(b - a)
        v.Unitize()
        return v


rg.PolylineCurve = Ligne
rg.Vector3d.VectorAngle = staticmethod(lambda u, v: math.acos(max(-1.0, min(1.0, u * v / u.Length / v.Length))))
R.transformation = lambda vals: Xf()
R.repere = lambda p, d: Xf(p.Z)
GC._Pose.abscisse = lambda self, p: 0.0
GC._epaisseur_mc = lambda doc, src, pose: 0.04
faites, posees = [], []


class Def(object):
    def __init__(self, nom):
        self.nom = nom


def definition(doc, source, executer=None, cle=None, habiller=None):
    nom = "%s %s" % (R.nature(source)[1], R._hash([source, cle]))
    if nom not in faites:
        faites.append(nom)
    return Def(nom)


R.definition = definition
R.reference = lambda d, xf, k: posees.append((d.nom, round(xf.z, 6))) or (d, None, "bloc")


RAYON = (4 + 1.44) / 2.4                 # arc de la passe 2 : 4 m de corde, 1,20 m de flèche
A0 = math.asin(2 / RAYON)
trace = [[RAYON * math.sin(a) + 2, RAYON * math.cos(a) - RAYON + 1.2, 0.0] for a in [A0 * (i / 12.5 - 1) for i in range(26)]]


def essais():
    # poteaux et panneaux dépendent de la hauteur : un poteau, un barreau, et un panneau par largeur (deux ici)
    fautes = 0
    for preset, refaites_max in (("Panneaux", 3), ("Lisses", 1), ("Barreaux", 2), ("Fonte", 2)):
        s = GC.spec(preset)
        v = dict(core.defaults_of(s["tabs"], s["general"]), courbe=trace, sur_courbe=GC.FACETTES)
        del faites[:], posees[:]
        GC.build(dict(v, hauteur=1.0))
        n = len(faites)
        avant = [p for p in posees if p[0].startswith("Lisse")]
        del posees[:]
        GC.build(dict(v, hauteur=1.1))
        apres = [p for p in posees if p[0].startswith("Lisse")]
        neuves = [x for x in faites[n:]]
        ok = (len(neuves) <= refaites_max and not any(x.startswith("Lisse") for x in neuves)
              and max(z for _n, z in avant) == 1.0 and max(z for _n, z in apres) == 1.1 and len(avant) == 1 + v["nb_lisses"] <= len(apres))
        fautes += not ok
        print("%s %-9s facettes : %d pièces distinctes ; hauteur 1,00 -> 1,10 : %d refaite(s) %s ; lisses à %s" % (
            "ok   " if ok else "RATÉ ", preset, n, len(neuves), sorted(set(x.rsplit(" ", 1)[0] for x in neuves)), [z for _n, z in apres]))
    print("%d faute(s)" % fautes)
    sys.exit(1 if fautes else 0)


if __name__ == "__main__":
    essais()
