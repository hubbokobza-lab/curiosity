# -*- coding: utf-8 -*-
"""Doublure de Rhino.Geometry pour construire les maillages du mobilier hors de Rhino : points, vecteurs, maillages, surfaces
de subdivision. Python pur. Seul ce dont gdl_mobilier* et gdl_matieres se servent y est ; le reste de Rhino, Eto et System
est remplacé par des objets vides. Ne dit rien de ce que Rhino fera d'un maillage : il dit sa forme et son emprise.

    import faux_rhino; faux_rhino.installer()      puis  import gdl_mobilier_pieces"""
import importlib.abc
import importlib.machinery
import math
import os
import sys


class V(object):
    __slots__ = ("X", "Y", "Z")

    def __init__(self, x=0.0, y=0.0, z=0.0):
        if isinstance(x, V):
            x, y, z = x.X, x.Y, x.Z
        self.X, self.Y, self.Z = float(x), float(y), float(z)

    def __iter__(self):
        return iter((self.X, self.Y, self.Z))

    def __repr__(self):
        return "(%.4f, %.4f, %.4f)" % (self.X, self.Y, self.Z)


class Vector3d(V):
    __slots__ = ()

    def __add__(self, o):
        return type(o)(self.X + o.X, self.Y + o.Y, self.Z + o.Z)

    def __sub__(self, o):
        return Vector3d(self.X - o.X, self.Y - o.Y, self.Z - o.Z)

    def __neg__(self):
        return Vector3d(-self.X, -self.Y, -self.Z)

    def __mul__(self, k):
        if isinstance(k, V):
            return self.X * k.X + self.Y * k.Y + self.Z * k.Z
        return Vector3d(self.X * k, self.Y * k, self.Z * k)
    __rmul__ = __mul__

    def __div__(self, k):
        return self * (1.0 / k)
    __truediv__ = __div__

    @property
    def Length(self):
        return math.sqrt(self * self)

    def Unitize(self):
        l = self.Length
        if l < 1e-300:
            return False
        self.X, self.Y, self.Z = self.X / l, self.Y / l, self.Z / l
        return True

    @staticmethod
    def CrossProduct(a, b):
        return Vector3d(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X)


Vector3f = Vector3d
Vector3d.XAxis, Vector3d.YAxis, Vector3d.ZAxis = Vector3d(1, 0, 0), Vector3d(0, 1, 0), Vector3d(0, 0, 1)


class Point3d(V):
    __slots__ = ()

    def __add__(self, o):
        return Point3d(self.X + o.X, self.Y + o.Y, self.Z + o.Z)

    def __sub__(self, o):
        c = Vector3d if isinstance(o, Point3d) else Point3d
        return c(self.X - o.X, self.Y - o.Y, self.Z - o.Z)

    def __mul__(self, k):
        return Point3d(self.X * k, self.Y * k, self.Z * k)

    def DistanceTo(self, o):
        return math.sqrt((self.X - o.X) ** 2 + (self.Y - o.Y) ** 2 + (self.Z - o.Z) ** 2)


Point3f = Point3d
Point3d.Origin = Point3d()


class Point2f(object):
    __slots__ = ("X", "Y")

    def __init__(self, x, y):
        self.X, self.Y = float(x), float(y)


class BoundingBox(object):
    def __init__(self, *a):
        if len(a) == 6:
            self.Min, self.Max = Point3d(*a[:3]), Point3d(*a[3:])
        elif len(a) == 2:
            self.Min, self.Max = Point3d(a[0]), Point3d(a[1])
        else:
            p = list(a[0])
            self.Min = Point3d(min(q.X for q in p), min(q.Y for q in p), min(q.Z for q in p))
            self.Max = Point3d(max(q.X for q in p), max(q.Y for q in p), max(q.Z for q in p))

    @property
    def Diagonal(self):
        return self.Max - self.Min

    @property
    def Center(self):
        return Point3d(*[(a + b) / 2.0 for a, b in zip(self.Min, self.Max)])


class Transform(object):
    def __init__(self, f):
        self.f = f

    @staticmethod
    def Translation(*a):
        v = a[0] if len(a) == 1 else Vector3d(*a)
        return Transform(lambda p: Point3d(p.X + v.X, p.Y + v.Y, p.Z + v.Z))

    @staticmethod
    def Scale(_plan, sx, sy, sz):
        """Plan du monde seulement : l'échelle part de l'origine."""
        return Transform(lambda p: Point3d(p.X * sx, p.Y * sy, p.Z * sz))

    @staticmethod
    def Rotation(angle, axe, centre):
        k = Vector3d(axe)
        k.Unitize()
        c, s = math.cos(angle), math.sin(angle)

        def f(p):
            v = Vector3d(p.X - centre.X, p.Y - centre.Y, p.Z - centre.Z)
            w = v * c + Vector3d.CrossProduct(k, v) * s + k * ((k * v) * (1 - c))
            return Point3d(centre.X + w.X, centre.Y + w.Y, centre.Z + w.Z)
        return Transform(f)


class _Liste(object):
    def __init__(self):
        self.l = []

    @property
    def Count(self):
        return len(self.l)

    def __getitem__(self, i):
        return self.l[i]

    def __iter__(self):
        return iter(self.l)

    def Clear(self):
        self.l = []


class _Sommets(_Liste):
    def __init__(self, m):
        _Liste.__init__(self)
        self.m = m

    def Add(self, *a):
        self.l.append(Point3d(*a))
        return len(self.l) - 1

    def Point3dAt(self, i):
        return self.l[i]

    def SetVertex(self, i, *a):
        self.l[i] = Point3d(*a)

    def ToPoint3dArray(self):
        return list(self.l)

    def ToFloatArray(self):
        return [c for p in self.l for c in (p.X, p.Y, p.Z)]

    def CombineIdentical(self, _n=True, _c=True):
        vus, idx, pts = {}, [], []
        for p in self.l:
            k = (round(p.X, 7), round(p.Y, 7), round(p.Z, 7))
            if k not in vus:
                vus[k] = len(pts)
                pts.append(p)
            idx.append(vus[k])
        self.l = pts
        fs = []
        for f in self.m.Faces.l:
            q = []
            for i in f:
                if idx[i] not in q:
                    q.append(idx[i])
            if len(q) > 2:
                fs.append(tuple(q))
        self.m.Faces.l = fs
        self.m.Normals.Clear()
        self.m.TextureCoordinates.Clear()


class _Face(object):
    def __init__(self, f):
        self.A, self.B, self.C = f[:3]
        self.D = f[-1]
        self.IsQuad = len(f) == 4
        self.IsTriangle = not self.IsQuad


class _Faces(_Liste):
    def AddFace(self, *f):
        if len(f) == 1:
            f = (f[0].A, f[0].B, f[0].C) + ((f[0].D,) if f[0].IsQuad else ())
        self.l.append(tuple(f))
        return len(self.l) - 1

    def __getitem__(self, i):
        return _Face(self.l[i])


    @property
    def TriangleCount(self):
        return sum(len(f) == 3 for f in self.l)

    @property
    def QuadCount(self):
        return sum(len(f) == 4 for f in self.l)

    def ToIntArray(self, _en_triangles):
        return [i for f in self.l for i in (f[0], f[1], f[2], f[-1])]

    def SetFace(self, i, *f):
        self.l[i] = tuple(f)
        return True

    def DeleteFaces(self, indices):
        morts = set(indices)
        self.l = [f for i, f in enumerate(self.l) if i not in morts]
        return len(morts)


class _Normales(_Liste):
    def __init__(self, m):
        _Liste.__init__(self)
        self.m = m

    def Add(self, *a):
        self.l.append(Vector3d(*a))

    def SetNormal(self, i, *a):
        self.l[i] = Vector3d(*a)

    def ComputeNormals(self):
        s = [[0.0, 0.0, 0.0] for _ in self.m.Vertices.l]
        for f, n in zip(self.m.Faces.l, self.m._brutes()):
            for i in f:
                s[i][0] += n.X
                s[i][1] += n.Y
                s[i][2] += n.Z
        self.l = [Vector3d(*q) for q in s]
        for q in self.l:
            q.Unitize()
        return True

    def ComputeFaceNormals(self):
        self.l = self.m._brutes()
        for q in self.l:
            q.Unitize()
        return True


class _Textures(_Liste):
    def Add(self, u, v):
        self.l.append(Point2f(u, v))

    def SetTextureCoordinate(self, i, p):
        self.l[i] = p


class Mesh(object):
    def __init__(self):
        self.Vertices, self.Faces = _Sommets(self), _Faces()
        self.Normals, self.FaceNormals, self.TextureCoordinates = _Normales(self), _Normales(self), _Textures()

    def _brutes(self):
        v, out = self.Vertices.l, []
        for f in self.Faces.l:
            a, b, c, d = v[f[0]], v[f[1]], v[f[2]], v[f[-1]]
            out.append(Vector3d.CrossProduct(c - a, d - b) if len(f) == 4 else Vector3d.CrossProduct(b - a, c - a))
        return out

    def Compact(self):
        pass

    def DuplicateMesh(self):
        m = Mesh()
        m.Vertices.l, m.Faces.l = [Point3d(p) for p in self.Vertices.l], list(self.Faces.l)
        m.Normals.l = [Vector3d(q) for q in self.Normals.l]
        m.TextureCoordinates.l = [Point2f(q.X, q.Y) for q in self.TextureCoordinates.l]
        return m

    def Append(self, o):
        n = self.Vertices.Count
        self.Vertices.l += [Point3d(p) for p in o.Vertices.l]
        self.Faces.l += [tuple(i + n for i in f) for f in o.Faces.l]
        self.Normals.l += [Vector3d(q) for q in o.Normals.l]
        self.TextureCoordinates.l += [Point2f(q.X, q.Y) for q in o.TextureCoordinates.l]

    def Transform(self, x):
        self.Vertices.l = [x.f(p) for p in self.Vertices.l]
        if self.Normals.Count:
            self.Normals.ComputeNormals()
        return True

    def Translate(self, *a):
        return self.Transform(Transform.Translation(*a))

    def Flip(self, *_a):
        self.Faces.l = [f[::-1] for f in self.Faces.l]
        self.Normals.l = [-q for q in self.Normals.l]

    def _aretes(self):
        """{arête sans sens: nombre de faces}, sommets confondus réunis."""
        k = [(round(p.X, 6), round(p.Y, 6), round(p.Z, 6)) for p in self.Vertices.l]
        out = {}
        for f in self.Faces.l:
            q = []
            for i in f:
                if k[i] not in q:
                    q.append(k[i])
            if len(q) < 3:
                continue
            for a, b in zip(q, q[1:] + q[:1]):
                c = (a, b) if a < b else (b, a)
                out[c] = out.get(c, 0) + 1
        return out

    @property
    def IsClosed(self):
        return bool(self.Faces.l) and all(n == 2 for n in self._aretes().values())

    @property
    def IsValid(self):
        return True

    def Volume(self):
        v, s = self.Vertices.l, 0.0
        for f in self.Faces.l:
            for t in ((f[0], f[1], f[2]),) + (((f[0], f[2], f[3]),) if len(f) == 4 else ()):
                a, b, c = [v[i] for i in t]
                s += a.X * (b.Y * c.Z - b.Z * c.Y) + a.Y * (b.Z * c.X - b.X * c.Z) + a.Z * (b.X * c.Y - b.Y * c.X)
        return s / 6.0

    def GetBoundingBox(self, _exact=True):
        return BoundingBox(self.Vertices.l)

    def Unweld(self, angle, _normales=True):
        """Double les sommets des arêtes plus vives que l'angle."""
        brutes = self._brutes()
        for q in brutes:
            q.Unitize()
        autour = {}
        for i, f in enumerate(self.Faces.l):
            for s in f:
                autour.setdefault(s, []).append(i)
        seuil = math.cos(angle)
        pts, nor, tex = [], [], []
        faces = [list(f) for f in self.Faces.l]
        avec = self.TextureCoordinates.Count == self.Vertices.Count
        aire = self._brutes()
        for s in sorted(autour):
            groupes = []                     # faces reliées de proche en proche par une arête douce
            reste = list(autour[s])
            while reste:
                g = [reste.pop()]
                k = 0
                while k < len(g):
                    fa = set(self.Faces.l[g[k]])
                    for o in list(reste):
                        if len(fa & set(self.Faces.l[o])) > 1 and brutes[g[k]] * brutes[o] >= seuil:
                            g.append(o)
                            reste.remove(o)
                    k += 1
                groupes.append(g)
            for g in groupes:
                n = Vector3d()
                for i in g:
                    n = n + aire[i]
                    f = self.Faces.l[i]
                    for j in range(len(f)):
                        if f[j] == s:
                            faces[i][j] = len(pts)
                n = Vector3d(n)
                n.Unitize()
                pts.append(self.Vertices.l[s])
                nor.append(n)
                if avec:
                    tex.append(self.TextureCoordinates.l[s])
        self.Vertices.l, self.Normals.l, self.Faces.l = pts, nor, [tuple(f) for f in faces]
        self.TextureCoordinates.l = tex

    @staticmethod
    def CreateFromBox(bb, nx, ny, nz):
        m = Mesh()
        a, d = tuple(bb.Min), tuple(bb.Diagonal)
        n = (nx, ny, nz)
        for k in range(3):
            i1, i2 = (k + 1) % 3, (k + 2) % 3
            for c in (0, n[k]):
                ind = {}
                for i in range(n[i1] + 1):
                    for j in range(n[i2] + 1):
                        t = [0, 0, 0]
                        t[k], t[i1], t[i2] = c, i, j
                        ind[i, j] = m.Vertices.Add(*[a[q] + d[q] * t[q] / float(n[q]) for q in range(3)])
                for i in range(n[i1]):
                    for j in range(n[i2]):
                        f = (ind[i, j], ind[i + 1, j], ind[i + 1, j + 1], ind[i, j + 1])
                        m.Faces.AddFace(*(f if c else f[::-1]))
        return m

    @staticmethod
    def CreateFromSubD(sd, densite):
        m = sd.m
        for _ in range(max(1, int(densite))):
            m = _catmull(m)
        m = _limite(m)
        m.Normals.ComputeNormals()
        return m


class SubD(object):
    @staticmethod
    def CreateFromMesh(m):
        s = SubD()
        s.m = m
        return s


def _voisins(m):
    aretes, vf, va = {}, {}, {}
    for i, f in enumerate(m.Faces.l):
        for a, b in zip(f, f[1:] + f[:1]):
            k = (a, b) if a < b else (b, a)
            aretes.setdefault(k, []).append(i)
            vf.setdefault(a, []).append(i)
    for k in aretes:
        va.setdefault(k[0], []).append(k)
        va.setdefault(k[1], []).append(k)
    return aretes, vf, va


def _moy(pts):
    n = float(len(pts))
    return Point3d(sum(p.X for p in pts) / n, sum(p.Y for p in pts) / n, sum(p.Z for p in pts) / n)


def _catmull(m):
    v = m.Vertices.l
    aretes, vf, va = _voisins(m)
    cf = [_moy([v[i] for i in f]) for f in m.Faces.l]
    out = Mesh()
    for s, p in enumerate(v):
        fs, es = vf.get(s, []), va.get(s, [])
        bord = [e for e in es if len(aretes[e]) == 1]
        n = float(len(fs))
        if bord or not fs:
            autres = [v[e[0] if e[1] == s else e[1]] for e in bord] or [p]
            q = p * 0.75 + _moy(autres) * 0.25
        else:
            F, R = _moy([cf[i] for i in fs]), _moy([_moy([v[e[0]], v[e[1]]]) for e in es])
            q = F * (1 / n) + R * (2 / n) + p * ((n - 3) / n)
        out.Vertices.Add(q)
    ce = dict((e, out.Vertices.Add(_moy([v[e[0]], v[e[1]]] + ([cf[i] for i in fs] if len(fs) == 2 else []))))
              for e, fs in sorted(aretes.items()))
    for i, f in enumerate(m.Faces.l):
        c = out.Vertices.Add(cf[i])
        k = len(f)
        for j in range(k):
            a, b, z = f[j], f[(j + 1) % k], f[j - 1]
            out.Faces.AddFace(a, ce[(a, b) if a < b else (b, a)], c, ce[(z, a) if z < a else (a, z)])
    return out


def _limite(m):
    """Sommets poussés sur la surface limite."""
    v = m.Vertices.l
    aretes, vf, va = _voisins(m)
    pts = []
    for s, p in enumerate(v):
        fs, es = vf.get(s, []), va.get(s, [])
        if not fs or any(len(aretes[e]) == 1 for e in es):
            pts.append(p)
            continue
        n = float(len(fs))
        q = p * (n * n)
        for e in es:
            q = q + v[e[0] if e[1] == s else e[1]] * 4.0
        for i in fs:
            f = m.Faces.l[i]
            q = q + v[f[(f.index(s) + 2) % len(f)]]
        pts.append(q * (1.0 / (n * (n + 5))))
    m.Vertices.l = pts
    return m


class _Periodique(object):
    """Courbe fermée lisse par des points (Catmull-Rom), à la place de l'interpolée périodique de Rhino."""

    def __init__(self, pts):
        self.p = pts[:-1] if pts[0].DistanceTo(pts[-1]) < 1e-9 else list(pts)

    def DivideByCount(self, n, _bouts):
        return [i / float(n) for i in range(n)]

    def PointAt(self, t):
        n = len(self.p)
        i, u = int(t * n) % n, t * n - int(t * n)
        a, b, c, d = [self.p[(i + k) % n] for k in (-1, 0, 1, 2)]
        return Point3d(*[0.5 * (2 * q + (r - p) * u + (2 * p - 5 * q + 4 * r - s) * u * u + (3 * q - p - 3 * r + s) * u ** 3)
                         for p, q, r, s in zip(a, b, c, d)])


class Curve(object):
    @staticmethod
    def CreateInterpolatedCurve(pts, _degre=3, _style=None):
        return _Periodique(list(pts))


class CurveKnotStyle(object):
    ChordPeriodic = 0


# ----------------------------------------------------------------------------
# Le reste de Rhino, Eto, System : des objets vides
# ----------------------------------------------------------------------------
class _Tableau(object):
    """System.Array[type](liste) rend la liste."""
    def __getitem__(self, _type):
        return list


class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Vide

    def __getitem__(cls, k):
        return Vide

    def __iter__(cls):
        return iter(())

    def __or__(cls, o):
        return Vide
    __ror__ = __and__ = __add__ = __mul__ = __or__


class Vide(metaclass=_Meta):
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Vide

    def __call__(self, *a, **k):
        return Vide()


def _attribut(n):
    if n.startswith("__"):
        raise AttributeError(n)
    return Vide


class _Remplacant(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    NOMS = ("Rhino", "Eto", "System", "clr", "scriptcontext", "rhinoscriptsyntax", "Grasshopper")

    def find_spec(self, nom, chemin=None, cible=None):
        if nom.split(".")[0] in self.NOMS:
            return importlib.machinery.ModuleSpec(nom, self, is_package=True)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        if module.__name__ == "Rhino.Geometry":
            moi = globals()
            for n in ("Vector3d", "Vector3f", "Point3d", "Point3f", "Point2f", "BoundingBox", "Transform", "Mesh", "SubD",
                      "Curve", "CurveKnotStyle"):
                setattr(module, n, moi[n])
        module.__getattr__ = lambda n: {} if n == "sticky" else _attribut(n)


def installer():
    """Met les doublures en place et rhino/ dans le chemin."""
    if not any(isinstance(x, _Remplacant) for x in sys.meta_path):
        sys.meta_path.insert(0, _Remplacant())
    racine = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    for d in (racine, os.path.join(racine, "rhino")):
        if d not in sys.path:
            sys.path.insert(0, d)
    import System
    System.Array = _Tableau()
