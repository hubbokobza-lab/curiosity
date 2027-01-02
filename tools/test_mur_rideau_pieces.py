# -*- coding: utf-8 -*-
"""Le vrai générateur de mur-rideau (gdl_mur_rideau.pieces) sur des surfaces ondulées, sans Rhino : une petite doublure
donne les points, vecteurs, plans et surfaces dont il se sert. Contrôle : ce que chaque réglage pose (volumes suivant la
surface, facettes, triangles, blocs), réglages visibles, murs posés avant ; prévoit les faces de rendu.
Lancer : python3 -B tools/test_mur_rideau_pieces.py"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV

sys.meta_path.insert(0, TV.Remplacant())
sys.path[:0] = [TV.RHINO, TV.RACINE]
import Rhino.Geometry as rg


class V3(object):
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.X, self.Y, self.Z = (x.X, x.Y, x.Z) if isinstance(x, V3) else (float(x), float(y), float(z))

    def __add__(self, o):
        return type(self)(self.X + o.X, self.Y + o.Y, self.Z + o.Z)

    def __sub__(self, o):
        return (Vector3d if type(o) is type(self) else type(self))(self.X - o.X, self.Y - o.Y, self.Z - o.Z)

    def __neg__(self):
        return self * -1.0

    def __mul__(self, o):
        if isinstance(o, V3):
            return self.X * o.X + self.Y * o.Y + self.Z * o.Z
        return type(self)(self.X * o, self.Y * o, self.Z * o)

    def __truediv__(self, k):
        return self * (1.0 / k)


class Point3d(V3):
    def DistanceTo(self, o):
        return (self - o).Length


class Vector3d(V3):
    Length = property(lambda s: math.sqrt(s * s))

    def Unitize(self):
        l = self.Length
        if l < 1e-12:
            return False
        self.X, self.Y, self.Z = self.X / l, self.Y / l, self.Z / l
        return True

    def Reverse(self):
        self.X, self.Y, self.Z = -self.X, -self.Y, -self.Z

    @staticmethod
    def CrossProduct(a, b):
        return Vector3d(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X)


class Plane(object):
    def __init__(self, o, x, y):
        self.o, self.x, self.y = o, x, y


Plane.WorldXY = Plane(Point3d(), Vector3d(1, 0, 0), Vector3d(0, 1, 0))
Point3d.Origin = Point3d()


class Transform(object):
    """Seule la pose dans un plan est gardée ; le reste est l'identité."""
    def __init__(self, plan=None):
        self.plan, self.IsIdentity = plan, plan is None

    @staticmethod
    def PlaneToPlane(a, b):
        return Transform(b)

    @staticmethod
    def Multiply(a, b):
        return b if a.IsIdentity else a

    Scale = Translation = staticmethod(lambda *a: Transform())


Transform.Identity = Transform()


class Line(object):
    def __init__(self, a, b):
        self.a, self.b = a, b

    def DistanceTo(self, p, limite):
        d, v = self.b - self.a, p - self.a
        t = max(0.0, min(1.0, (v * d) / (d * d)))
        return (v - d * t).Length


class Interval(object):
    def __init__(self, a, b):
        self.Min, self.Max, self.Length, self.Mid = a, b, b - a, (a + b) / 2.0

    def ParameterAt(self, f):
        return self.Min + self.Length * f

    def NormalizedParameterAt(self, t):
        return (t - self.Min) / self.Length


class Iso(object):
    def __init__(self, srf, d, c):
        self.Domain, L, n = srf.Domain(d), [0.0], 400
        self.n = n
        p = [srf.PointAt(self.Domain.ParameterAt(i / float(n)), c) if d == 0 else srf.PointAt(c, self.Domain.ParameterAt(i / float(n)))
             for i in range(n + 1)]
        for a, b in zip(p, p[1:]):
            L.append(L[-1] + a.DistanceTo(b))
        self.L = L

    def GetLength(self):
        return self.L[-1]

    def NormalizedLengthParameters(self, fs, tol):
        out = []
        for f in fs:
            i = 0
            while i < self.n - 1 and self.L[i + 1] < f * self.L[-1]:
                i += 1
            out.append((i + (f * self.L[-1] - self.L[i]) / (self.L[i + 1] - self.L[i])) / self.n)
        return out


class Surface(object):
    """y = f(x, z) sur 600 x 300 cm, paramétrée de 0 à 1 ; l'extérieur est du côté des y négatifs."""
    def __init__(self, f, plane=False):
        self.f, self.plane = f, plane

    def IsPlanar(self, tol):
        return self.plane

    def Domain(self, d):
        return Interval(0.0, 1.0)

    def PointAt(self, u, v):
        return Point3d(600.0 * u, 100.0 * self.f(6.0 * u, 3.0 * v), 300.0 * v)

    def NormalAt(self, u, v):
        e = 1e-6
        n = Vector3d.CrossProduct(self.PointAt(u + e, v) - self.PointAt(u - e, v), self.PointAt(u, v + e) - self.PointAt(u, v - e))
        n.Unitize()
        return n

    def IsoCurve(self, d, c):
        return Iso(self, d, c)


rg.Point3d, rg.Vector3d, rg.Plane, rg.Transform, rg.Line = Point3d, Vector3d, Plane, Transform, Line
import System


class _Array(object):
    def __getitem__(self, t):
        return list


System.Array = _Array()
import scriptcontext as sc
sc.doc = None
import gdl_core as core
core.unit_factor = lambda doc: 100.0                   # document en centimètres
core.unit_label = lambda doc: "cm"
import gdl_mur_rideau as MR
import mur_rideau_surface as S
MR.R.transformation = lambda vals: Transform()

fautes = []


def controle(ok, texte):
    print(("ok    " if ok else "RATÉ  ") + texte)
    if not ok:
        fautes.append(texte)


COMP = {"Cadre": ["Cadre 27", "Autre cadre 27"], "Panneau": ["Panneau MR 27", u"Panneau Boîte MR 27"], "Porte": ["Porte MR 27"],
        "Fenêtre": ["Fenêtre MR 27"]}
SURF = {"plan": Surface(lambda x, z: 0.0, True), "onde U": Surface(lambda x, z: 0.3 * math.sin(2 * math.pi * x / 3)),
        "onde UV": Surface(lambda x, z: 0.3 * math.sin(2 * math.pi * x / 3) * math.cos(math.pi * z / 3))}


def poser(surface, preset=None, **reglages):
    sp = MR.options_spec(COMP, None, None, preset)
    v = dict(core.defaults_of(sp["tabs"], sp["general"]), largeurs="120", hauteurs="150")
    v.update(reglages)
    out, _d, an = MR.pieces(SURF[surface], v, 100.0, None, v["mode"] == MR.MODE_EPOUSE, MR.R.loi(MR.lois(v)))
    return out, an


def compte(out):
    """{(rôle, genre): nombre} ; genre : volume, bloc posé droit, ou déformé."""
    r = {}
    for _cat, nom, _v, _xf, cle, morph, _e in out:
        g = "volume" if nom.startswith(MR.VOLUME) else "déformé" if morph else "bloc"
        r[cle.split("|")[0], g] = r.get((cle.split("|")[0], g), 0) + 1
    return r


def faces(out):
    return sum(S.faces_prevues(v, 0.1) for _c, nom, v, _x, _r, _m, _e in out if nom.startswith(MR.VOLUME))


sp = MR.options_spec(COMP, None, None)
trame = dict((p.name, p) for p in sp["tabs"][0][1])
controle(not trame["mode"].avance and not trame["forme"].avance, "« Surface courbe » (cadres, panneaux) : visibles, hors réglages avancés")
controle(len(set(p.name for _t, ps in sp["tabs"] for p in ps)) == sum(len(ps) for _t, ps in sp["tabs"]), "aucun réglage en double")

c = compte(poser("plan")[0])
controle(c == {("montant", "bloc"): 8, ("traverse", "bloc"): 5, ("bord", "bloc"): 14, ("panneau", "bloc"): 10}, "plan : composants d'origine, comme avant %s" % c)

for nom in ("onde U", "onde UV"):
    out, an = poser(nom)
    c = compte(out)
    nm = c.get(("montant", "volume"), 0)
    controle(set(g for _r, g in c) == {"volume"} and c["bord", "volume"] == 4 and c["panneau", "volume"] == 2 * (nm + 1)
             and c["traverse", "volume"] == nm + 1 and not an, "%s, suivre la surface : montants d'un seul tenant %s" % (nom, c))
    print("      %s, 6 x 3 m (en plan) : %d volumes, %d faces de rendu prévues" % (nom, len(out), faces(out)))
    n = nm + 1

out, an = poser("onde U", forme=MR.FORME_TRIANGLES)
controle(compte(out)["panneau", "bloc"] == 2 * n and max(d for _q, d, _r, _s in an) < 1e-6, "onde U, facettes : une par maille, toutes planes")
out, an = poser("onde UV", forme=MR.FORME_PLANS)
pire = max(d for _q, d, _r, _s in an)
controle(compte(out)["panneau", "bloc"] == len(an) and pire > 0.5, "onde UV, facettes planes : une par maille, écart %.1f mm" % (pire * 10))
devs = [d for _q, d, _r, _s in an]
t = MR._phrase_ecart(devs, 0.5, 100.0, MR.FORME_PLANS)
controle("triangul" in t and "%.1f mm" % (pire * 10) in t, "la mesure propose la triangulation : %s" % t)
gauches = sum(1 for d in devs if d > 0.5)
# surface très gauche (selle de 2 m sur 6 x 3 m), une seule facette par maille : le panneau passe au milieu de ses quatre coins, et
# l'écart annoncé est bien celui de ce qui est posé. Avant, il partait du premier coin et sortait de plus du double.
SURF["selle"] = Surface(lambda x, z: 2.0 * (x / 6.0) * (z / 3.0) + 0.8 * math.sin(math.pi * x / 6) * math.sin(math.pi * z / 3))
for mode, quoi in ((MR.MODE_FACETTE, {}), (MR.MODE_FACETTE, {"decalage_u": 0.5}), (MR.MODE_SUIVRE, {}), (MR.MODE_SUIVRE, {"panneau_src": "bloc:Cassette"})):
    out, an = poser("selle", mode=mode, forme=MR.FORME_PLANS, largeurs="200", **quoi)
    coins = dict((r, (Q, d, s)) for Q, d, r, s in an)
    ratio, dehors, annonce = 0.0, 0.0, max(s for _q, _d, _r, s in an)
    for _cat, nom, _v, xf, cle, _m, _e in out:
        if not cle.startswith("panneau"):
            continue
        Q, d, sortie = coins[cle]
        z = Vector3d.CrossProduct(xf.plan.x, xf.plan.y)
        z.Unitize()
        e = [abs((q - xf.plan.o) * z) for q in Q]
        ratio = max(ratio, max(e) / d)
        i, j = [int(q) for q in cle.split("|")[1:]]
        c = Point3d(*[sum(getattr(q, a) for q in Q) / 4.0 for a in "XYZ"])
        dehors = max(dehors, max(e), abs((SURF["selle"].PointAt(c.X / 600.0, c.Z / 300.0) - xf.plan.o) * z))
    controle(len(coins) >= 6 and ratio < 1.001 and dehors <= annonce * 1.001, "selle, une facette par maille %s : coins à %.0f mm au plus, "
             "surface à %.0f mm, annoncé %.0f mm" % (quoi, 10 * max(d for _q, d, _r, _s in an), 10 * dehors, 10 * annonce))
sel = dict(core.defaults_of(sp["tabs"], []), largeurs="200", hauteurs="150", mode=MR.MODE_FACETTE, forme=MR.FORME_PLANS)
annonce = max(s for _q, _d, _r, s in poser("selle", mode=MR.MODE_FACETTE, forme=MR.FORME_PLANS, largeurs="200")[1])
t = MR._apercu(SURF["selle"], 100.0).constat(sel)
controle("jusqu'à %.0f mm" % (annonce * 10) in t, "la fenêtre annonce le même chiffre : %s" % t)

# le schéma de la fenêtre d'options est tiré de cette même trame
hab = MR.outils_habillage.mur_rideau(sp, MR._apercu(SURF["selle"], 100.0))
G = MR._apercu(SURF["selle"], 100.0).trame(sel)
dessin = hab["schemas"]["Trame"](sel, 470, 170)
controle(len([p for p in dessin if p[2] == "fil"]) == len(G["montants"]) + len(G["traverses"]) and [p[1] for p in dessin if p[0] == "c"] == ["largeurs", "hauteurs"],
         "schéma de la trame : autant de traits que la trame, travée et rang cotés")
MR.rg.Line.ToNurbsCurve, MR.rg.PolylineCurve = lambda c: c, getattr(MR.rg, "PolylineCurve", None) or list
noms = [x[2] for x in MR._apercu(SURF["selle"], 100.0)(sel)]
controle(set(noms) == set(p for ps in hab["volume"].values() for p in ps) - {"ouvrant"} and noms.count("montant") == len(G["montants"]),
         "aperçu : montants, traverses et bords nommés, pour les montrer en bleu")
serre = dict(sel, largeurs="2")
controle(len(hab["schemas"]["Trame"](serre, 470, 170)) < 10, "schéma d'une trame très serrée : le contour et les cotes seulement")

out, an = poser("onde UV", forme=MR.FORME_TRIANGLES)
controle(compte(out)["panneau", "bloc"] == len(devs) + gauches, "onde UV, triangulées si besoin : %d mailles gauches sur %d coupées en deux" % (gauches, len(devs)))

out, _an = poser("onde UV", panneau_src="bloc:Cassette", montant_src="bloc:Tube")
c = compte(out)
controle(c["panneau", "bloc"] == len(devs) and c["montant", "bloc"] == 2 * nm and c["traverse", "volume"] == n,
         "blocs du dessin : un panneau par maille, un montant par rang, le reste suit la surface %s" % c)
ecart = 0.0
for _cat, nom, _v, xf, cle, _m, _e in out:
    if cle.startswith("panneau"):
        i, j = [int(q) for q in cle.split("|")[1:]]
        z = Vector3d.CrossProduct(xf.plan.x, xf.plan.y)
        a, b, c_, d = [SURF["onde UV"].PointAt((i + p) / float(n), (j + q) / 2.0) for p, q in ((0, 0), (1, 0), (1, 1), (0, 1))]
        N = Vector3d.CrossProduct(c_ - a, d - b)
        ecart = max(ecart, math.degrees(math.acos(min(1.0, z * N / z.Length / N.Length))))
controle(ecart < 5.0, "blocs de panneau : tournés selon le plan moyen de leur maille, à %.1f degrés près" % ecart)

c = compte(poser("onde UV", panneau_gdl=u"gdl:Panneau Boîte MR 27", bord="gdl:Autre cadre 27")[0])
controle(c["panneau", "déformé"] == len(devs) and ("bord", "volume") not in c, "autres composants : déformés sur la surface %s" % c)
# éléments retirés (« Aucun »)
import gdl_repartition as R
for surface, genre in (("plan", "bloc"), ("onde UV", "volume")):
    tout = compte(poser(surface)[0])
    for reglage, role in (("montant_src", "montant"), ("traverse_src", "traverse"), ("panneau_src", "panneau"), ("bord", "bord")):
        out, _an = poser(surface, **{reglage: "" if reglage == "bord" else R.SANS})
        c = compte(out)
        autres = set(r for r, _g in tout if r != role)
        controle(set(r for r, _g in c) == autres and c["panneau", genre] == tout["panneau", genre] if role != "panneau" else
                 set(r for r, _g in c) == autres, "%s, sans %s : le reste est posé %s" % (surface, role, c))
out, _an = poser("onde UV", montant_src=R.SANS)
controle(compte(out)["traverse", "volume"] == 1, "sans montant : la traverse est d'un seul tenant")


def largeurs(role, cle, **reglages):
    return sorted(set(round(v[cle], 3) for _c, _n, v, _x, r, _m, _e in poser("plan", **reglages)[0] if r.startswith(role)))


controle(largeurs("traverse", "ZZYZX") == [1.14] and largeurs("traverse", "ZZYZX", montant_src=R.SANS)[-1] == 1.2,
         "plan, sans montant : traverses bout à bout, plus de vide à la place du montant %s" % largeurs("traverse", "ZZYZX", montant_src=R.SANS))
controle(largeurs("panneau", "A") == [1.17] and largeurs("panneau", "A", montant_src=R.SANS) == [1.18, 1.19],
         "plan, sans montant : panneaux joints à 1 cm %s" % largeurs("panneau", "A", montant_src=R.SANS))
controle(largeurs("panneau", "B", montant_src=R.SANS) == largeurs("panneau", "B"), "sans montant : hauteur des panneaux inchangée")
controle(all(MR._apercu(SURF["plan"], 100.0).constat(dict(core.defaults_of(sp["tabs"], []), panneau_src=x)).startswith(t)
             for x, t in ((R.SANS, "Aucun panneau"), ("", "Surface plane"))), "constat : panneaux retirés")

c = compte(poser("onde UV", porte="gdl:Porte MR 27")[0])
controle(c["porte", "bloc"] == 1 and c["panneau", "volume"] == len(devs) - 1, "porte : plane dans sa maille")
c = compte(poser("onde U", decalage_u=0.5)[0])
controle(set(g for _r, g in c) == {"volume"} and c["traverse", "volume"] == 1, "quinconce : traverse d'un seul tenant, montants coupés %s" % c)
c = compte(poser("onde U", loi_role="panneau", loi_param="echelle_z")[0])
controle(("panneau", "volume") not in c, "panneaux qui varient : composant d'origine")
c = compte(poser("onde U", profondeur=1.6)[0])
controle(("montant", "volume") in c and ("traverse", "bloc") in c, "cadre plus profond que la courbure : traverses droites, avec un message %s" % c)
c = compte(poser("onde UV", trame=MR.TRAME_ARC)[0])
controle(set(g for _r, g in c) == {"volume"}, "trame en longueurs égales : suit aussi")
c = compte(poser("onde U", "Boiseries")[0])
controle(set(g for _r, g in c) == {"bloc"}, "boiseries : pose à facettes par défaut, comme avant")

base = MR._migrer(core.defaults_of(sp["tabs"], sp["general"]), {"largeurs": "150"})
controle((base["mode"], base["forme"], base["trame"]) == (MR.MODE_FACETTE, MR.FORME_TRIANGLES, MR.TRAME_ARC), "mur posé avant : garde sa pose")
if __name__ == "__main__":
    print("%d faute(s)" % len(fautes))
    sys.exit(1 if fautes else 0)
