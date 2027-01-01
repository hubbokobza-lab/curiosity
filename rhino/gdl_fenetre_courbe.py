# -*- coding: utf-8 -*-
"""Bouton « Fenêtre » : une courbe fermée posée sur un mur devient une fenêtre, quelle que soit sa forme.

Calcul (contour, dormant, ouvrants possibles) : fenetre_plan.py et fenetre_mur.py. Ici : les volumes, la courbe et le mur, la pose. Le trou
est tenu par gdl_mur_hote, avec les fenêtres de l'ancien moteur (gdl_menuiserie), qui restent modifiables. La fenêtre suit sa courbe
par gdl_lien. Aucune bibliothèque Archicad n'est nécessaire."""
from __future__ import division, print_function, absolute_import
import json
import math
import sys
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_core as core
import gdl_finitions as FI
import gdl_lien
import gdl_matieres
import gdl_mur
import gdl_teintes
import gdl_mur_hote
import gdl_menuiserie as ancien
import gdl_menuiserie_plan
import fenetre_contour as C
import fenetre_formes as F
import fenetre_plan as W
import fenetre_mur as M
import fenetre_baie as B

ID = "FENETRE-COURBE"
PREFIX = "FENETRE:"
CATEGORIE = u"Fenêtres"
DERNIERS = "Curiosity derniers réglages de fenêtre d'après courbe"
ALLEGE = 0.9
LOIN = 0.60             # m : une courbe à moins que cela d'un mur y est projetée
MATIERES = dict((c, gdl_menuiserie_plan.MATIERES[c]) for c in ("mat_vitrage", "mat_appui"))
BOIS_PEINT, ENDUIT = (229, 223, 208), (226, 220, 206)
for _rgb, _fiche in ((BOIS_PEINT, (u"Bois peint", 0.0, 0.60, 1.0, 0.0)), (ENDUIT, (u"Enduit", 0.0, 0.95, 1.0, 0.0))):
    gdl_matieres.MATERIAUX.setdefault(_rgb, _fiche)
_TEINTE = (FI.LIBRE, u"Teinte libre", None)
MATIERES["mat_cadre"] = gdl_menuiserie_plan.MATIERES["mat_cadre"] + FI.BOIS + [("bois_peint", u"Bois peint", BOIS_PEINT), _TEINTE]
MATIERES["mat_dehors"] = [("", u"Comme le cadre", None)] + MATIERES["mat_cadre"]
_PAROIS = [("enduit", u"Enduit", ENDUIT)] + FI.PIERRES[1:] + FI.BOIS + [("bois_peint", u"Bois peint", BOIS_PEINT)] + FI.METAUX + [("anthracite", u"Laqué anthracite", "LAQUE_ANTHRACITE"), _TEINTE]
MATIERES["mat_paroi_int"] = MATIERES["mat_paroi_ext"] = [("", u"Comme le mur", None)] + _PAROIS
MATIERES["mat_encadrement"] = [("blanc", u"Laqué blanc", "LAQUE_BLANCHE")] + _PAROIS
TEINTES = {"mat_cadre": "coul_cadre", "mat_dehors": "coul_dehors", "mat_paroi_int": "coul_parois", "mat_paroi_ext": "coul_parois", "mat_encadrement": "coul_encadrement"}
Refus = W.Refus
MOT = u"la fenêtre"


def normaliser(v):
    return M.normaliser(v, dict((c, [q[0] for q in L]) for c, L in MATIERES.items()))


# ----------------------------------------------------------------------------
# Volumes
# ----------------------------------------------------------------------------
def courbe(cote, y):
    """Côté d'un contour -> courbe de Rhino dans le plan vertical situé à y (repère du bloc)."""
    if cote.droit:
        a, b = cote.pts
        return rg.LineCurve(rg.Point3d(a[0], y, a[1]), rg.Point3d(b[0], y, b[1]))
    P, N, _e = C.courbe(cote.pts, cote.tan[0], cote.tan[-1])
    c = rg.NurbsCurve(3, False, 4, len(P))
    for i, p in enumerate(P):
        c.Points.SetPoint(i, rg.Point3d(p[0], y, p[1]))
    for i, u in enumerate(N):
        c.Knots[i] = u
    return c


def ligne(boucle, y):
    out = rg.PolyCurve()
    for c in boucle:
        out.Append(courbe(c, y))
    out.MakeClosed(1e-6)
    return out


def _normale(b, i):
    f = b.Faces[i]
    return f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid)      # NormalAt tient déjà compte de OrientationIsReversed


def dehors(b, axe):
    """Le volume, ses faces tournées vers le dehors : la plus avancée le long de l'axe regarde de ce côté. SolidOrientation se trompe sur une pièce
    mince et courbe, et n'est pas relue après une déformation."""
    L = []
    for i in range(b.Faces.Count):
        f, c = b.Faces[i], getattr(_normale(b, i), axe)
        if abs(c) > 0.7:
            L.append((getattr(f.PointAt(f.Domain(0).Mid, f.Domain(1).Mid), axe), c))
    if L and max(L)[1] < 0:
        b.Flip()
    return b


def solide(boucle, trous, ya, yb):
    """Volume fermé entre y = ya et y = yb, une face par côté du contour, sans facette."""
    e = rg.Extrusion.Create(ligne(boucle, ya), abs(yb - ya), True)
    if e is None:
        return None
    if e.PathTangent.Y * (yb - ya) < 0:
        e = rg.Extrusion.Create(ligne(boucle, ya), -abs(yb - ya), True)
    ok, plan = e.GetProfileTransformation(0.0).TryGetInverse()
    for t in trous:
        c = ligne(t, ya)
        c.Transform(plan)
        if not e.AddInnerProfile(c):
            return None
    b = e.ToBrep(True)
    return b if b is None else dehors(b, "Y")


def cintrer(b, guide, y0, demi):
    """Enroule un volume développé le long du mur : la droite y = y0 du bloc devient la trace du mur."""
    base = rg.LineCurve(rg.Point3d(-demi, y0, 0), rg.Point3d(demi, y0, 0)).ToNurbsCurve()
    if guide.r is not None:
        q = [guide.en(s)[0] for s in (-demi, 0.0, demi)]
        c = rg.ArcCurve(rg.Arc(*[rg.Point3d(x, y + y0, 0) for x, y in q])).ToNurbsCurve()
    else:
        n = 120
        P = [guide.en(-demi + 2 * demi * i / n) for i in range(n + 1)]
        pts, noeuds, _e = C.courbe([p for p, _n in P], (P[0][1][1], -P[0][1][0]), (P[-1][1][1], -P[-1][1][0]))
        c = rg.NurbsCurve(3, False, 4, len(pts))
        for i, p in enumerate(pts):
            c.Points.SetPoint(i, rg.Point3d(p[0], p[1] + y0, 0))
        for i, u in enumerate(noeuds):
            c.Knots[i] = u
    m = rg.Morphs.FlowSpaceMorph(base, c, False)
    m.Tolerance, m.PreserveStructure = 1e-4, False
    i = max(range(b.Faces.Count), key=lambda i: abs(_normale(b, i).Y))      # une des deux grandes faces, vers la rue ou la pièce
    s, plat, c = _normale(b, i).Y > 0, b, None
    # Rhino retourne, en l'ajoutant au dessin, un volume qu'il croit à l'envers ; il se trompe sur les croissants d'une imposte, selon le côté
    # par où il les regarde. Il garde sa première réponse : on la lui demande au besoin sur la pièce tournée, puis on la remet en place.
    for angle in (0.0, math.pi / 2, math.pi):
        c = plat.DuplicateBrep()
        if not m.Morph(c):
            return None
        if (_normale(c, i).Y > 0) != s:
            c.Flip()                           # retourné par l'enroulement
        if angle:
            c.Transform(rg.Transform.Rotation(angle, rg.Vector3d.ZAxis, rg.Point3d.Origin))
        juste = c.SolidOrientation == rg.BrepSolidOrientation.Outward
        if angle:
            c.Transform(rg.Transform.Rotation(-angle, rg.Vector3d.ZAxis, rg.Point3d.Origin))
        if juste:
            break
    return c


def couleur(c, reg, matieres=None, teintes=None):
    """Couleur, donc matériau, du réglage de matière c ; None : comme le reste. matieres, teintes : ceux d'un autre outil (gdl_porte)."""
    if reg[c] == FI.LIBRE:
        return FI.couleur(FI.LIBRE, reg[(teintes or TEINTES)[c]])
    if gdl_teintes.dynamique(reg[c]):
        return FI.couleur(reg[c], genre={"mat_vitrage": "verre", "mat_appui": "metal", "mat_quincaillerie": "metal"}.get(c, "laque"))
    q = dict((m[0], m[2]) for m in (matieres or MATIERES)[c])[reg[c]]
    if q in FI.NEUFS:
        FI._matieres()
    return getattr(gdl_matieres, q) if q is not None and not isinstance(q, tuple) else q


def teinte(role, reg, matiere=None):
    if role in ("poignee", "paumelle"):
        return gdl_matieres.METAL
    return couleur(matiere or {"vitrage": "mat_vitrage", "bavette": "mat_appui"}.get(role, "mat_cadre"), reg)


# ----------------------------------------------------------------------------
# Autour de la fenêtre : volumes tendus entre des lignes qui se correspondent (fenetre_baie)
# ----------------------------------------------------------------------------
def _ligne3(noeuds, P):
    P = [rg.Point3d(*p) for p in P]
    if noeuds is None:
        return rg.LineCurve(P[0], P[1])
    c = rg.NurbsCurve(3, False, 4, len(P))
    for i, p in enumerate(P):
        c.Points.SetPoint(i, p)
    for i, u in enumerate(noeuds):
        c.Knots[i] = u
    return c


def _reglee(noeuds, P, Q):
    """Face réglée entre deux lignes de mêmes noeuds."""
    s = rg.NurbsSurface.Create(3, False, 2 if noeuds is None else 4, 2, len(P), 2)
    for i, (p, q) in enumerate(zip(P, Q)):
        s.Points.SetPoint(i, 0, rg.Point3d(*p))
        s.Points.SetPoint(i, 1, rg.Point3d(*q))
    for i, u in enumerate([0.0, 1.0] if noeuds is None else noeuds):
        s.KnotsU[i] = u
    s.KnotsV[0], s.KnotsV[1] = 0.0, 1.0
    return s


def _fermer(faces):
    L = rg.Brep.JoinBreps(faces, 1e-5) or []
    if len(L) != 1 or not L[0].IsSolid:
        return None
    if L[0].SolidOrientation == rg.BrepSolidOrientation.Inward:
        L[0].Flip()
    return L[0]


def barre(rives):
    """Pièce de section à quatre côtés, tendue le long de ses quatre rives."""
    A = [rg.Point3d(*q[0]) for q in rives]     # le premier bout tourne le dos à la pièce : les faces regardent dehors
    if rg.Vector3d.CrossProduct(A[2] - A[0], A[3] - A[1]) * (rg.Point3d(*rives[0][1]) - A[0]) > 0:
        rives = [rives[i] for i in (0, 3, 2, 1)]
    N, P = B.spline(rives)
    b = rg.Brep()
    S = [[b.Vertices.Add(rg.Point3d(*q[i]), 0.0) for q in P] for i in (0, -1)]              # sommets des deux bouts
    long_ = [b.Edges.Add(S[0][i], S[1][i], b.Curves3D.Add(_ligne3(N, P[i])), 0.0) for i in range(4)]
    bouts = [[b.Edges.Add(q[i], q[(i + 1) % 4], b.Curves3D.Add(_ligne3(None, [P[i][j], P[(i + 1) % 4][j]])), 0.0) for i in range(4)] for q, j in zip(S, (0, -1))]
    faces = [(_reglee(N, P[i], P[(i + 1) % 4]), [(long_[i], False), (bouts[1][i], False), (long_[(i + 1) % 4], True), (bouts[0][i], True)]) for i in range(4)]
    a, z = [q[0] for q in P], [q[-1] for q in P]
    faces.append((_reglee(None, a[:2], [a[3], a[2]]), [(bouts[0][i], False) for i in range(4)]))
    faces.append((_reglee(None, [z[0], z[3]], [z[1], z[2]]), [(bouts[1][i], True) for i in (3, 2, 1, 0)]))
    for s, aretes in faces:                    # chaque face est toute sa surface : quatre bords, dans le sens direct
        u, v = s.Domain(0), s.Domain(1)
        coins = [(u.T0, v.T0), (u.T1, v.T0), (u.T1, v.T1), (u.T0, v.T1)]
        boucle = b.Loops.Add(rg.BrepLoopType.Outer, b.Faces.Add(b.AddSurface(s)))
        for (arete, envers), p, q, iso in zip(aretes, coins, coins[1:] + coins[:1], (rg.IsoStatus.South, rg.IsoStatus.East, rg.IsoStatus.North, rg.IsoStatus.West)):
            t = b.Trims.Add(arete, envers, boucle, b.Curves2D.Add(rg.LineCurve(rg.Point2d(*p), rg.Point2d(*q))))
            t.IsoStatus, t.TrimType = iso, rg.BrepTrimType.Mated
            t.SetTolerances(0.0, 0.0)
    return b if b.IsValid and b.IsSolid else None


def baie_evasee(anneaux, recul):
    """Volume d'une baie dont les parois s'ouvrent : anneaux de fenetre_baie, reculés de recul."""
    faces, bouts = [], (rg.PolyCurve(), rg.PolyCurve())
    for cotes in zip(*[L for _y, L in anneaux]):
        N, P = B.spline([[(x, y + recul, z) for x, z in c] for (y, _L), c in zip(anneaux, cotes)])
        faces += [_reglee(N, a, b).ToBrep() for a, b in zip(P, P[1:])]
        for q, p in zip(bouts, (P[0], P[-1])):
            q.Append(_ligne3(N, p))
    for q, (y, _L) in zip(bouts, (anneaux[0], anneaux[-1])):
        q.MakeClosed(1e-6)
        faces.append(rg.Brep.CreateTrimmedPlane(rg.Plane(rg.Point3d(0, y + recul, 0), rg.Vector3d.YAxis), q))
    return _fermer(faces) if all(q is not None for q in faces) else None


_CALCULS = {}


def calcul(reg):
    """fenetre_mur.calculer, gardé pour les derniers réglages ; lève Refus."""
    cle = json.dumps(reg, sort_keys=True)
    if cle not in _CALCULS:
        if len(_CALCULS) > 40:
            _CALCULS.clear()
        _CALCULS[cle] = M.calculer(reg)
    return _CALCULS[cle]


def _demi(boucle):
    b = C.boite(boucle)
    return max(-b[0], b[2]) + 0.5


def _maigre(P, n=40):
    return P[::max(1, len(P) // n)] + ([P[-1]] if (len(P) - 1) % max(1, len(P) // n) else [])


def _axe(p, r, reg):
    """Ligne du fil d'une pièce, dans le repère du bloc, ou None."""
    A, z = p.get("axe"), (p["z0"] + p["z1"]) / 2
    if not A:
        return None
    if not r["suit"]:
        return [(x, -z, h) for x, h in _maigre(A)]
    if len(A) == 2:
        A = [tuple(a + (b - a) * i / 16 for a, b in zip(*A)) for i in range(17)]
    out = []
    for s, h in _maigre(A):
        (x, y), (nx, ny) = r["guide"].en(s)
        out.append((x - (z + reg["retrait"]) * nx, y - (z + reg["retrait"]) * ny + reg["retrait"], h))
    return out


def pieces(reg, axes=None):
    """[(volume, couleur, rôle)] en mètres, dans le repère du bloc : x le long du mur, y vers l'extérieur, z vers le haut.
    axes : liste où ranger, pour chaque pièce, la ligne du fil de son bois."""
    r, out, rates = calcul(reg), [], 0
    axes = axes if axes is not None else []
    for p in r["pieces"]:
        b = solide(p["contour"], p["trous"], -p["z0"], -p["z1"])
        if b is not None and r["suit"]:
            b = cintrer(b, r["guide"], reg["retrait"], _demi(r["fenetre"]["contour"]))
        if b is None:
            rates += 1
        else:
            out.append((b, teinte(p["role"], reg, p.get("matiere")), p["role"]))
            axes.append(_axe(p, r, reg))
    for p in r["barres"]:
        b = barre(p["rives"])
        if b is None:
            rates += 1
        else:
            c = "mat_encadrement" if p["role"] == "encadrement" else "mat_paroi_ext" if p["exterieur"] else "mat_paroi_int"
            out.append((b, couleur(c, reg), p["role"]))
            axes.append(_maigre(p["rives"][0]))
    if r["bavette"]:
        p = r["pente"](1.0) - r["pente"](0.0)
        t = rg.Transform.Identity                 # (x, hauteur, y en plan) -> bloc, puis la pente : une seule transformation affine
        t[1, 1], t[1, 2], t[2, 1], t[2, 2], t[2, 3] = 0.0, 1.0, 1.0, p, r["pente"](0.0)
        for c, h0, h1 in r["bavette"]:
            b = solide(c, [], h0, h1)
            if b is None or not b.Transform(t):
                rates += 1
                continue
            out.append((dehors(b, "Z"), teinte("bavette", reg), "bavette"))
            axes.append(None)
    if rates:
        print("Curiosity : fenêtre incomplète, %d pièce(s) non dessinée(s)." % rates)
    return out


def _pieces_ou_rien(vals, axes=None):
    try:
        return pieces(normaliser(vals), axes)
    except Refus as ex:
        print(u"Curiosity : %s" % ex)
        return []


def trou(reg, k, pied, debords=(0.0, 0.0)):
    """Volume à retirer du mur, dans le repère du bloc, en unités du document."""
    r = calcul(reg)
    b, ya, yb = M.baie(reg, r, pied, debords)
    if B.evasee(reg):
        bas = C.boite(r["baie"])[1]
        v = baie_evasee(B.anneaux(reg, r, ya, yb, pied - M.SOUS_LE_PIED if pied is not None and abs(bas - pied) < M.SOUS_LE_PIED else None), reg["retrait"])
    else:
        v = solide(b, [], ya + reg["retrait"], yb + reg["retrait"])
    if v is not None and r["baie_suit"] and not r["guide"].droit:
        v = cintrer(v, r["guide"], reg["retrait"], _demi(b))
    if v is None:
        return []
    v.Transform(rg.Transform.Scale(rg.Point3d.Origin, k))
    return [v]


# ----------------------------------------------------------------------------
# De la courbe au mur
# ----------------------------------------------------------------------------
def _faces(brep):
    """Faces verticales d'un mur : [(rang, face)]"""
    out = []
    for f in brep.Faces:
        u, v = f.Domain(0).Mid, f.Domain(1).Mid
        if abs(f.NormalAt(u, v).Z) < 0.02:
            out.append((f.FaceIndex, f))
    return out


def _echantillons(crv, n):
    t = crv.DivideByCount(n, True)
    return [crv.PointAt(x) for x in t] if t else []


def face_sous(brep, crv):
    """(écart moyen, face) : la face verticale du mur sur laquelle la courbe est posée, ou None."""
    pts = _echantillons(crv, 16)
    mieux = None
    for _i, f in _faces(brep):
        d = 0.0
        for p in pts:
            ok, u, v = f.ClosestPoint(p)
            d += p.DistanceTo(f.PointAt(u, v)) if ok else 1e9
        d /= max(1, len(pts))
        if mieux is None or d < mieux[0]:
            mieux = (d, f)
    return mieux


def trouver_mur(doc, crv, choisis=()):
    """(brep, face, id du mur) du mur sur lequel la courbe est posée ; lève Refus. choisis : objets désignés, essayés d'abord et sans limite."""
    k = core.unit_factor(doc)
    boite = crv.GetBoundingBox(True)
    boite.Inflate(LOIN * k)
    suivis = dict((o.Id, o) for o in gdl_mur_hote.murs_suivis(doc))
    lus, mieux = [], None
    for o in choisis:
        o = doc.Objects.FindId(rs.coerceguid(o))
        if o is not None and gdl_mur_hote._brep(o.Geometry) is not None:
            lus.append((o, True))
    if not lus:
        # la boîte approchée d'abord : dans un gros dessin, la boîte exacte de chaque volume prendrait des secondes
        lus = [(o, False) for o in gdl_mur_hote._solides(doc) if all(rg.BoundingBox.Intersection(boite, o.Geometry.GetBoundingBox(x)).IsValid for x in (False, True))]
    for o, force in lus:
        d = gdl_mur_hote.lire(o) if o.Id in suivis else None
        b = gdl_mur_hote._brep(d["origine"] if d else o.Geometry)      # sans nos trous : la courbe entoure peut-être déjà l'un d'eux
        if b is None or not b.IsSolid:
            continue
        r = face_sous(b, crv)
        if r and (force or r[0] < LOIN * k) and (mieux is None or r[0] < mieux[0]):
            mieux = (r[0], b, r[1], o.Id)
    if mieux is None:
        raise Refus(u"cette courbe n'est pas posée sur un mur (volume fermé à face verticale, à moins de %.0f cm)." % (100 * LOIN))
    return mieux[1:]


def _trace(face, z, tol):
    """Trace horizontale de la face, prolongée par sa surface : None si elle est plane ; lève Refus si elle n'est pas verticale partout."""
    if face.IsPlanar(tol):
        return None
    s = face.UnderlyingSurface()
    for sens in (0, 1):
        c = s.IsoCurve(sens, s.Domain(1 - sens).Mid)
        if c is not None and c.GetBoundingBox(True).Diagonal.Z < 10 * tol:
            autre = s.IsoCurve(1 - sens, s.Domain(sens).Mid)
            d = autre.PointAtEnd - autre.PointAtStart
            if autre.IsLinear(10 * tol) and math.hypot(d.X, d.Y) < 10 * tol:
                c.Translate(0, 0, z - c.PointAtStart.Z)
                return c
    raise Refus(u"ce mur n'est pas vertical, ou se courbe dans deux sens : l'outil perce un mur droit, ou courbe en plan seulement.")


def _xy0(v):
    return v[0], v[1], 0.0


def _guide(trace, k):
    """La trace du mur, en mètres. Calculée ici plutôt que par Curve.GetLength et ClosestPoint : vérifiable sans ouvrir Rhino."""
    n, d = 600, trace.Domain
    V = [d.ParameterAt(i / float(n)) for i in range(n + 1)]
    P, T = [trace.PointAt(v) for v in V], [trace.TangentAt(v) for v in V]
    return M.Guide.ligne([(p.X / k, p.Y / k) for p in P], [(t.X, t.Y) for t in T])


def _troncons(crv, tol):
    """La courbe coupée à ses pointes et à ses raccords : [(points 3D, tangentes 3D)]"""
    c = crv.DuplicateCurve()
    morceaux = list(c.DuplicateSegments()) or [c]
    out = []
    for m in morceaux:
        d = m.Domain
        T, t = [d.T0], d.T0
        while True:
            ok, u = m.GetNextDiscontinuity(rg.Continuity.G1_continuous, t, d.T1)
            if not ok or u >= d.T1 or u <= t:
                break
            T.append(u)
            t = u
        T.append(d.T1)
        for a, b in zip(T, T[1:]):
            n = 1 if m.IsLinear(tol) else 1200
            e = (b - a) * 1e-9
            V = [min(max(a + (b - a) * i / n, a + e), b - e) for i in range(n + 1)]
            out.append(([m.PointAt(v) for v in V], [m.TangentAt(v) for v in V]))
    return out


def lire_courbe(doc, crv, brep, face, depuis_interieur=False):
    """Contour développé, guide et repère d'une courbe posée sur une face de mur.
    Rend ({"contour", "guide", "mur"}, point d'origine à la façade, normale extérieure)."""
    tol, k = doc.ModelAbsoluteTolerance, core.unit_factor(doc)
    if not crv.IsClosed and crv.PointAtStart.DistanceTo(crv.PointAtEnd) > 10 * tol:
        raise Refus(u"cette courbe n'est pas fermée.")
    bb = crv.GetBoundingBox(True)
    ok, u, v = face.ClosestPoint(bb.Center)
    r = gdl_mur.mur_solide(brep, face.PointAt(u, v))
    if r is None:
        raise Refus(u"l'épaisseur du mur est introuvable à l'endroit de la courbe.")
    _o, n, e = r
    trace = _trace(face, bb.Min.Z, tol)
    L = _troncons(crv, tol)
    if depuis_interieur:                    # tout se compte depuis l'autre face
        n = -n
    x = rg.Vector3d.CrossProduct(n, rg.Vector3d.ZAxis)
    if trace is None:
        o = face.PointAt(u, v) + (n * e if depuis_interieur else rg.Vector3d(0, 0, 0))
        plat = lambda p: ((p - o) * x / k, p.Z / k)
        dev = [[plat(p) for p in P] for P, _T in L]
    else:
        if depuis_interieur:
            g = trace.Offset(rg.Plane(rg.Point3d(0, 0, bb.Min.Z), rg.Vector3d.ZAxis), e, tol, rg.CurveOffsetCornerStyle.Sharp)
            h = trace.Offset(rg.Plane(rg.Point3d(0, 0, bb.Min.Z), rg.Vector3d.ZAxis), -e, tol, rg.CurveOffsetCornerStyle.Sharp)
            m = face.PointAt(u, v) + n * e
            m.Z = bb.Min.Z
            essais = [c for q in (g, h) for c in (q or [])]
            if not essais:
                raise Refus(u"la face extérieure du mur est introuvable : dessiner la courbe sur la façade.")
            trace = min(essais, key=lambda c: c.PointAt(c.ClosestPoint(m)[1]).DistanceTo(m))
        fermee, g = trace.IsClosed, _guide(trace, k)
        c = bb.Center
        if rg.Vector3d(*_xy0(g.en(g.projeter(c.X / k, c.Y / k))[1])) * n < 0:       # x va vers la droite, vu de l'intérieur
            trace.Reverse()
            g = _guide(trace, k)
        s0, tour = g.projeter(c.X / k, c.Y / k), g.S[-1]

        def plat(p):
            d = g.projeter(p.X / k, p.Y / k) - s0
            if fermee and abs(d) > tour / 2:
                d -= math.copysign(tour, d)
            return d, p.Z / k
        dev, tangentes = [], []
        for P, T in L:
            if len(P) > 400:
                P, T = [Q[::3] + ([Q[-1]] if (len(P) - 1) % 3 else []) for Q in (list(P), list(T))]
            elif len(P) == 2:
                P, T = [P[0] + (P[1] - P[0]) * (i / 24) for i in range(25)], [T[0]] * 25
            dev.append([plat(p) for p in P])
            deux = [(plat(p - t * (0.001 * k)), plat(p + t * (0.001 * k))) for p, t in zip(P, T)]      # la tangente, développée avec le mur
            tangentes.append([(b[0] - a[0], b[1] - a[1]) for a, b in deux])
    cotes = []
    for i, P in enumerate(dev):
        if C.droite(P, 1e-5):
            cotes.append(C.segment(P[0], P[-1]))
            continue
        if trace is None:
            T = [(t * x, t.Z) for t in L[i][1]]
        else:
            T = tangentes[i]
        T = [(a / (math.hypot(a, b) or 1.0), b / (math.hypot(a, b) or 1.0)) for a, b in T]
        cotes.append(C.alleger(P, T))
    boucle = C.orienter(cotes)
    C.verifier(boucle, Refus)
    x0, y0, x1, _y1 = C.boite(boucle)
    s = (x0 + x1) / 2
    boucle = C.deplacer(boucle, -s, -y0)
    guide, demi = "", (x1 - x0) / 2
    if trace is None:
        p = o + x * (s * k)
    else:
        def sur(a):                          # point de la trace à l'abscisse a (m, depuis le milieu de la courbe)
            a += s0 + s
            (u, w), _n = g.en(a % tour if fermee else a)
            return rg.Point3d(u * k, w * k, 0)
        p, q = sur(0.0), sur(demi) - sur(-demi)
        q.Unitize()
        n = rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, q)
        x = q
        ok, arc = trace.TryGetArc(tol)
        if not ok:
            ok, cercle = trace.TryGetCircle(tol)
            arc = rg.Arc(cercle, 2 * math.pi) if ok else None
        if ok:
            c = arc.Center - p
            bombe = c.X * n.X + c.Y * n.Y < 0
            guide = "arc %.6f" % ((1 if bombe else -1) * arc.Radius / k)
        else:
            m, large = 80, demi + 0.6
            P = [sur(-large + 2 * large * i / m) - p for i in range(m + 1)]
            P = [(d * x / k, d * n / k) for d in P]
            T = [(P[min(i + 1, m)][0] - P[max(i - 1, 0)][0], P[min(i + 1, m)][1] - P[max(i - 1, 0)][1]) for i in range(m + 1)]
            guide = C.coder([C.Cote(P, [(a / math.hypot(a, b), b / math.hypot(a, b)) for a, b in T])])
    p = rg.Point3d(p.X, p.Y, y0 * k)
    return {"contour": C.coder(boucle), "guide": guide, "mur": round(e / k, 4), "au_sol": y0 - brep.GetBoundingBox(True).Min.Z / k < M.SOUS_LE_PIED, "sol": y0 - brep.GetBoundingBox(True).Min.Z / k, "l": round(x1 - x0, 6), "h": round(C.boite(boucle)[3], 6)}, p, n


# ----------------------------------------------------------------------------
# Interface attendue par gdl_mur_hote (voir gdl_menuiserie._Moi)
# ----------------------------------------------------------------------------
def est_fenetre(obj):
    return obj is not None and obj.ObjectType == rdo.ObjectType.InstanceReference and obj.Attributes.GetUserString(core.USER_ID) == ID


def reglages(obj):
    return normaliser(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))


def hauteur(obj):
    b = C.boite(M.contour(reglages(obj)))
    return b[3] - b[1]


def demi_largeur(obj):
    b = C.boite(calcul(reglages(obj))["baie"])
    return min(-b[0], b[2])


def volumes(obj, k, pied, debords=(0.0, 0.0)):
    return trou(reglages(obj), k, pied, debords)


def ajuster(doc, obj, epaisseur, retrait, pied=None):
    """La fenêtre a changé de mur, a été enfoncée dans le sien ou descendue au sol : épaisseur, retrait et bavette relus."""
    reg = reglages(obj)
    au_sol = reg["au_sol"] if pied is None else pied > -reg["allege_vitree"] - M.SOUS_LE_PIED
    if abs(reg["mur"] - epaisseur) < 1e-3 and abs(reg["retrait"] - retrait) < 1e-3 and au_sol == reg["au_sol"]:
        return obj
    try:
        return remplacer(doc, obj, normaliser(dict(reg, mur=round(epaisseur, 4), retrait=round(retrait, 4), au_sol=au_sol)))
    except Refus:
        return obj


# ----------------------------------------------------------------------------
# Pose
# ----------------------------------------------------------------------------
def spec(_nom=""):
    import gdl_fenetre_options as O
    general, tabs = O.champs()
    axes = []                                  # des pièces du dernier bloc construit, dans l'ordre : le fil est posé après le maillage

    def construire(vals):
        del axes[:]
        return _pieces_ou_rien(vals, axes)

    def fil(g, attr, k):
        a = axes.pop(0) if axes else None
        if a is not None:
            FI.fil(g, attr, k, [rg.Point3d(*p) * k for p in a])
    return {"id": ID, "name": u"Fenêtre", "dialog_title": u"Fenêtre", "general": general, "tabs": tabs, "constrain": O.contraindre,
            "build": construire, "fil": fil, "habiller": ancien.habiller, "version": M.VERSION, "habillage": O.habillage, "creer": lambda _s: commande()}


def familles():
    return {CATEGORIE: {u"Fenêtre dans un mur": [("", PREFIX, None, "Essentiel", "Curiosity")]}}


def _attributs(attr, s, reg):
    core._tag(attr, s, reg)
    return attr


def repere(p, n, reg, k):
    return gdl_mur.repere(p - n * (reg["retrait"] * k), n)


def poser(doc, reg, p, n, courbe_id=None):
    """Pose une fenêtre sans toucher au mur ; p : milieu bas de la courbe, sur la façade ; n : normale extérieure. Lève Refus."""
    reg = normaliser(reg)
    calcul(reg)                               # un refus doit arriver avant de créer quoi que ce soit
    s = spec()
    idx, _nom = core.ensure_definition(doc, s, reg)
    attr = _attributs(rdo.ObjectAttributes(), s, reg)
    xf = repere(p, n, reg, core.unit_factor(doc))
    if courbe_id is not None:
        gdl_lien.lier(doc, attr, courbe_id)
        attr.SetUserString(POSE, _texte(xf))
    return doc.Objects.AddInstanceObject(idx, xf, attr)


def remplacer(doc, obj, reg):
    """Refait la fenêtre avec d'autres réglages, à la même place et en gardant son identifiant."""
    calcul(reg)
    return refaire_bloc(doc, obj, spec(), reg, ID)


def refaire_bloc(doc, obj, s, reg, ident):
    """Le bloc posé change de définition, à la même place, sous le même identifiant ; l'ancienne est effacée. Commun à la fenêtre et à la porte."""
    avant, oid = obj.InstanceDefinition, obj.Id
    idx, nom = core.ensure_definition(doc, s, reg)
    if nom != avant.Name:
        doc.Objects.ReplaceInstanceObject(oid, idx)
    doc.Objects.ModifyAttributes(oid, _attributs(doc.Objects.FindId(oid).Attributes.Duplicate(), s, reg), True)
    if nom != avant.Name:
        core.effacer_bloc(doc, avant, ident)
    return doc.Objects.FindId(oid)


def poser_sur_courbe(doc, courbe_id, reglages_=None, murs=()):
    """Une courbe fermée sur un mur -> la fenêtre, et le mur percé. Rend l'identifiant ; lève Refus."""
    crv = doc.Objects.FindId(rs.coerceguid(courbe_id)).Geometry
    brep, face, _mur = trouver_mur(doc, crv, murs)
    r = dict(M.DEFAUTS)
    r.update(reglages_ or {})
    lu, p, n = lire_courbe(doc, crv, brep, face, r.pop("depuis_interieur", False))
    r.update(lu, forme=M.COURBE)
    r = _dans_le_mur(brep, r, lu["sol"], p, n, k_=core.unit_factor(doc), tol=doc.ModelAbsoluteTolerance)
    return _en_un_pas(doc, u"Fenêtre", lambda: poser(doc, r, p, n, rs.coerceguid(courbe_id)))


def poser_au_point(doc, reglages_, mur, pt, allege=ALLEGE):
    """Forme prête, centrée au-dessus d'un point de la façade. Lève Refus."""
    k = core.unit_factor(doc)
    brep = gdl_mur_hote._brep(rs.coercegeometry(mur))
    r = normaliser(dict(reglages_, guide=""))
    b = C.boite(M.contour(r))
    ligne_ = rg.Circle(rg.Plane(pt, rg.Vector3d.ZAxis), 0.01 * k).ToNurbsCurve()
    face = face_sous(brep, ligne_)[1]
    ok, u, v = face.ClosestPoint(pt)
    q = face.PointAt(u, v)
    lu = gdl_mur.mur_solide(brep, q)
    if lu is None:
        raise Refus(u"cliquer sur une face verticale du mur.")
    _o, n, e = lu
    # un rectangle de la taille voulue, posé sur la façade, donne le guide
    x = rg.Vector3d.CrossProduct(n, rg.Vector3d.ZAxis)
    z = brep.GetBoundingBox(True).Min.Z + allege * k
    l, h = b[2] - b[0], b[3] - b[1]
    o = rg.Point3d(q.X, q.Y, z)
    P = [o - x * (l * k / 2), o + x * (l * k / 2), o + x * (l * k / 2) + rg.Vector3d(0, 0, h * k), o - x * (l * k / 2) + rg.Vector3d(0, 0, h * k)]
    cadre = rg.PolylineCurve(P + [P[0]])
    lu, p, n = lire_courbe(doc, cadre, brep, face)
    r.update(guide=lu["guide"], mur=lu["mur"], au_sol=lu["au_sol"])
    r = _dans_le_mur(brep, r, lu["sol"], p, n, k, doc.ModelAbsoluteTolerance)
    return _en_un_pas(doc, u"Fenêtre", lambda: poser(doc, r, p, n))


def _dans_le_mur(brep, reglages_, sol, p, n, k_, tol):
    """Réglages normalisés d'une fenêtre dont le bas est à sol (m) du pied du mur ; lève Refus si l'imposte, l'allège ou l'embrasure sortent du
    mur. p, n : comme pour poser. Une fenêtre sans rien de tout cela est acceptée comme elle l'était."""
    reg = normaliser(reglages_)
    if not (reg["imposte"] or reg["allege_vitree"] or B.evasee(reg)):
        return reg
    if reg["allege_vitree"] > sol + M.SOUS_LE_PIED:
        raise Refus(u"l'allège vitrée descend sous le pied du mur : %.0f cm au plus sous cette fenêtre." % (100 * max(sol, 0.0)))
    reg["au_sol"] = sol - reg["allege_vitree"] < M.SOUS_LE_PIED
    r, xf = calcul(reg), repere(p, n, reg, k_)
    b = M.hors_tout(reg)
    for avant, z in ((True, 0.01), (False, reg["mur"] - 0.01)):
        P = [q for L in r["faces"][avant] for q in L] if avant in r["faces"] else C.points(b)
        for quoi, q, dx, dy in ((u"en haut", max(P, key=lambda q: q[1]), 0, -1), (u"en bas", min(P, key=lambda q: q[1]), 0, 1),
                                (u"d'un côté", min(P), 1, 0), (u"d'un côté", max(P), -1, 0)):
            (x, y), (nx, ny) = r["guide"].en(q[0] + dx * 2e-3)
            if quoi == u"en bas" and reg["au_sol"]:
                continue
            m = rg.Point3d((x - z * nx) * k_, (y - z * ny + reg["retrait"]) * k_, (q[1] + dy * 2e-3) * k_)
            m.Transform(xf)
            if not brep.IsPointInside(m, tol, False):
                raise Refus(u"avec ces réglages la baie sort du mur %s : réduire l'imposte, l'allège ou l'angle de l'embrasure." % quoi)
    return reg


def _mur_de(doc, obj):
    """Mur sans nos trous où se trouve une fenêtre posée, ou None."""
    for o in gdl_mur_hote.murs_suivis(doc):
        d = gdl_mur_hote.lire(o)
        if d is not None and gdl_mur_hote.traversee(gdl_mur_hote._brep(d["origine"]), obj.InstanceXform, core.unit_factor(doc), _outil(obj).hauteur(obj), doc.ModelAbsoluteTolerance):
            return gdl_mur_hote._brep(d["origine"])
    return None


def _en_un_pas(doc, titre, f):
    """f() puis la mise à jour des murs, en un seul pas d'annulation."""
    rec = doc.BeginUndoRecord(titre)
    ancien._DEDANS[0] = True
    try:
        out = f()
    finally:
        ancien._DEDANS[0] = False
    try:
        ancien.actualiser(doc)
    finally:
        if rec:
            doc.EndUndoRecord(rec)
    return out


# ----------------------------------------------------------------------------
# La fenêtre suit sa courbe (gdl_lien)
# ----------------------------------------------------------------------------
def relire_courbe(doc, crv, values):
    try:
        brep, face, _mur = trouver_mur(doc, crv)
        lu, p, n = lire_courbe(doc, crv, brep, face)
        reg = _dans_le_mur(brep, dict(values, forme=M.COURBE, **lu), lu["sol"], p, n, core.unit_factor(doc), doc.ModelAbsoluteTolerance)
        calcul(reg)
    except Refus as ex:
        raise gdl_lien.Refus(u"%s" % ex)
    return reg, repere(p, n, reg, core.unit_factor(doc))


def spec_lien(_values):
    return spec()


POSE = "Curiosity courbe pose"      # où était la fenêtre quand elle et sa courbe allaient ensemble
_REFUS = {}                         # {fenêtre: empreinte de la courbe refusée} : dit une fois, pas à chaque mouvement


def _texte(xf):
    return json.dumps([xf[i, j] for i in range(3) for j in range(4)])


def _pose(obj):
    t = obj.Attributes.GetUserString(POSE)
    if not t:
        return None
    xf, v = rg.Transform.Identity, json.loads(t)
    for i in range(12):
        xf[i // 4, i % 4] = v[i]
    return xf


def _bouge(a, b, doc):
    """Vrai si deux poses diffèrent d'une façon visible."""
    eps = max(2 * doc.ModelAbsoluteTolerance, 1e-5 * core.unit_factor(doc))
    return any(abs(a[i, j] - b[i, j]) > (eps if j == 3 else 1e-6) for i in range(3) for j in range(4))


def _outil(obj):
    """Le module qui sait refaire cette ouverture : celui-ci, ou gdl_porte ; None pour tout autre objet."""
    if est_fenetre(obj):
        return sys.modules[__name__]
    import gdl_porte
    return gdl_porte if gdl_porte.est_porte(obj) else None


def _liees(doc):
    """[(fenêtre ou porte, courbe ou None)]"""
    out = []
    for o, lien in gdl_lien.objets_lies(doc):
        if _outil(o) is not None:
            g = gdl_lien._guid(lien)
            c = doc.Objects.FindId(g) if g is not None else None
            out.append((o, c if c is not None and not c.IsDeleted and isinstance(c.Geometry, rg.Curve) else None))
    return out


def a_suivre(doc):
    """Vrai si une fenêtre et sa courbe ne vont plus ensemble. Rapide : appelé au repos, avant d'ouvrir un pas d'annulation."""
    for o, c in _liees(doc):
        if c is None:
            continue
        e = gdl_lien.empreinte(c.Geometry)
        if o.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE) != e and _REFUS.get(str(o.Id)) != e:
            return True
        p = _pose(o)
        if p is None or _bouge(p, o.InstanceXform, doc):
            return True
    return False


def _noter(doc, oid, courbe_id=None):
    """La fenêtre et sa courbe vont ensemble : on le note sur la fenêtre. courbe_id None : le lien est rompu."""
    o = doc.Objects.FindId(oid)
    a = o.Attributes.Duplicate()
    if courbe_id is None:
        for c in (gdl_lien.CLE_COURBE, gdl_lien.CLE_EMPREINTE, POSE):
            a.DeleteUserString(c)
    else:
        gdl_lien.lier(doc, a, courbe_id)
        a.SetUserString(POSE, _texte(o.InstanceXform))
    doc.Objects.ModifyAttributes(oid, a, True)


def _refaire(doc, o, c):
    """La courbe a changé : la fenêtre la suit. Lève gdl_lien.Refus."""
    m = _outil(o)
    reg, xf = m.relire_courbe(doc, c.Geometry, m.reglages(o))
    delta = xf * gdl_lien._inverse(o.InstanceXform)
    m.remplacer(doc, o, reg)
    if _bouge(xf, o.InstanceXform, doc):
        doc.Objects.Transform(o.Id, delta, True)
    _noter(doc, o.Id, c.Id)


def garder_lien(doc, obj, rompre=False):
    """Après un changement de réglages : la place a pu changer, pas la courbe. rompre : une forme prête ne suit plus la courbe."""
    c = gdl_lien._guid(obj.Attributes.GetUserString(gdl_lien.CLE_COURBE) or "")
    c = doc.Objects.FindId(c) if c is not None else None
    if c is not None and obj.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE) == gdl_lien.empreinte(c.Geometry):
        _noter(doc, obj.Id, c.Id)
    if rompre:
        _noter(doc, obj.Id)


def _jumelle(doc, crv, prises):
    """Courbe du dessin, libre, au même endroit que crv : la copie que l'utilisateur a faite avec la fenêtre."""
    eps, a = 10 * doc.ModelAbsoluteTolerance, crv.ToNurbsCurve()
    st = rdo.ObjectEnumeratorSettings()
    st.ObjectTypeFilter = rdo.ObjectType.Curve
    st.HiddenObjects = st.LockedObjects = True
    for o in doc.Objects.GetObjectList(st):
        if str(o.Id).lower() in prises:
            continue
        b = o.Geometry.ToNurbsCurve()
        if a.Points.Count == b.Points.Count and all(a.Points[i].Location.DistanceTo(b.Points[i].Location) < eps for i in range(a.Points.Count)):
            return o.Id
    return None


def suivre(doc):
    """Remet d'accord fenêtres et courbes : la courbe a changé, la fenêtre est refaite ; la fenêtre a été déplacée, sa courbe vient avec elle ;
    la fenêtre a été copiée, la copie reçoit sa propre courbe. Rend le bilan attendu par gdl_lien."""
    res, groupes = {"ok": 0, "regeneres": 0, "refus": [], "orphelins": 0}, {}
    L = _liees(doc)
    prises = set(str(c.Id).lower() for _o, c in L if c is not None)
    for o, c in L:
        if c is None:
            res["orphelins"] += 1
        else:
            groupes.setdefault(str(c.Id), (c, []))[1].append(o)
    for c, objets in groupes.values():
        e, tenue, parties = gdl_lien.empreinte(c.Geometry), False, []
        for o in objets:
            if o.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE) != e:
                tenue = True
                if _REFUS.get(str(o.Id)) == e:
                    continue
                try:
                    _refaire(doc, o, c)
                    _REFUS.pop(str(o.Id), None)
                    res["regeneres"] += 1
                except gdl_lien.Refus as ex:
                    _REFUS[str(o.Id)] = e
                    res["refus"].append(u"%s" % ex)
                    Rhino.RhinoApp.WriteLine(u"Curiosity : %s garde sa forme, %s" % (_outil(o).MOT, ex))
                continue
            p, note = _pose(o), True
            if p is None:                       # posée avant que ce soit noté : là où sa courbe la mettrait
                note = False
                try:
                    p = _outil(o).relire_courbe(doc, c.Geometry, _outil(o).reglages(o))[1]
                except gdl_lien.Refus:
                    p = o.InstanceXform
            if _bouge(p, o.InstanceXform, doc):
                parties.append((o, o.InstanceXform * gdl_lien._inverse(p)))
                continue
            tenue = True
            res["ok"] += 1
            if not note:
                _noter(doc, o.Id, c.Id)
        depart = c.Geometry.Duplicate()
        for o, delta in parties:
            crv = depart.Duplicate()
            crv.Transform(delta)
            if not tenue:                       # déplacée : sa courbe vient avec elle
                tenue = True
                doc.Objects.Transform(c.Id, delta, True)
                n = doc.Objects.FindId(c.Id)
                if n is None or gdl_lien.empreinte(n.Geometry) == e:
                    _noter(doc, o.Id)
                    Rhino.RhinoApp.WriteLine(u"Curiosity : la courbe est verrouillée ; %s ne la suit plus." % _outil(o).MOT)
                    continue
                cid = c.Id
            else:                               # copiée : à chacune sa courbe
                cid = _jumelle(doc, crv, prises)
                if cid is None:
                    a = c.Attributes.Duplicate()
                    a.RemoveFromAllGroups()
                    cid = doc.Objects.AddCurve(crv, a)
                prises.add(str(cid).lower())
            _noter(doc, o.Id, cid)
            res["ok"] += 1
    return res


def prendre_lien(doc, curve_ids=None):
    """Appelé par gdl_lien. Après une retouche de courbe (curve_ids) : au prochain repos, hors du script, pour que ce soit annulable.
    Par CuriosityRegenerer, ou par script : tout de suite."""
    if curve_ids:
        if a_suivre(doc):
            ancien.signaler(doc)
        return None
    _REFUS.clear()
    return (ancien.actualiser(doc) or {}).get("courbes")


# ----------------------------------------------------------------------------
# Commandes
# ----------------------------------------------------------------------------
def _dire(ex):
    rs.MessageBox(u"Fenêtre impossible : %s" % ex, 0, u"Fenêtre")


def dire_solution(reg):
    r = calcul(reg)
    Rhino.RhinoApp.WriteLine(u"Curiosity : fenêtre, %s." % r["fenetre"]["solution"])
    for t in r["fenetre"]["notes"] + r["constats"]:
        Rhino.RhinoApp.WriteLine(u"  " + t)


def commande(choisis=None):
    """Courbe fermée sélectionnée ou désignée : la fenêtre est posée tout de suite. Entrée, sans courbe : une forme prête, à placer au clic."""
    doc = sc.doc
    choisis = list(choisis or rs.SelectedObjects() or [])
    courbes = [o for o in choisis if rs.IsCurve(o) and rs.IsCurveClosed(o)]
    murs = [o for o in choisis if ancien._mur_volume(o) is not None]
    ancien.veiller()
    if not courbes:
        go = Rhino.Input.Custom.GetObject()
        go.SetCommandPrompt(u"Courbe fermée posée sur un mur (Entrée : une forme prête)")
        go.GeometryFilter = rdo.ObjectType.Curve
        go.GeometryAttributeFilter = Rhino.Input.Custom.GeometryAttributeFilter.ClosedCurve
        go.AcceptNothing(True)
        go.EnablePreSelect(False, True)
        go.SubObjectSelect = False
        r = go.GetMultiple(1, 0)
        if r == Rhino.Input.GetResult.Object:
            courbes = [go.Object(i).ObjectId for i in range(go.ObjectCount)]
        elif r == Rhino.Input.GetResult.Nothing:
            return _forme_prete(doc, murs)
        else:
            return
    rs.UnselectAllObjects()
    base = dict((c, v) for c, v in (sc.sticky.get(DERNIERS) or {}).items() if c in ("cadre", "retrait", "chassis", "percement", "mat_cadre", "mat_vitrage", "bavette", "debord", "mat_appui",
        "coul_cadre", "mat_dehors", "coul_dehors", "angle_int", "angle_ext", "appui_plat", "encadrement", "enc_place", "enc_largeur", "enc_saillie", "mat_encadrement", "coul_encadrement",
        "mat_paroi_int", "mat_paroi_ext", "coul_parois"))
    poses, refus = [], []
    for c in courbes:
        try:
            oid = poser_sur_courbe(doc, c, base, murs)
            poses.append(oid)
            dire_solution(reglages(doc.Objects.FindId(oid)))
        except Refus as ex:
            refus.append(u"%s" % ex)
    if poses:
        rs.SelectObjects(poses)
    if refus:
        _dire(u"\n".join(sorted(set(refus))))


def _forme_prete(doc, murs):
    vals = dict(M.DEFAUTS, allege=ALLEGE)
    vals.update(sc.sticky.get(DERNIERS) or {}, retourne=False, imposte=0.0, allege_vitree=0.0)
    vals = core.ask_options(spec(), dict(vals, contour="", guide=""), doc)
    if not vals or vals == core.SWAP:
        return
    sc.sticky[DERNIERS] = dict(vals)
    mur = murs[0] if murs else None
    while mur is None:
        mur = rs.GetObject(u"Mur (volume fermé)", rs.filter.polysurface | rs.filter.extrusion)
        if mur is None:
            return
        if ancien._mur_volume(mur) is None:
            Rhino.RhinoApp.WriteLine(u"Curiosity : ce mur n'est pas un volume fermé, il ne peut pas être percé.")
            mur = None
    rs.UnselectAllObjects()
    while True:
        gp = Rhino.Input.Custom.GetPoint()
        gp.SetCommandPrompt(u"Milieu de la fenêtre, sur la face extérieure du mur (Entrée pour finir)")
        gp.Constrain(gdl_mur_hote._brep(rs.coercegeometry(mur)), -1, -1, False)
        gp.AcceptNothing(True)
        if gp.Get() != Rhino.Input.GetResult.Point:
            return
        try:
            oid = poser_au_point(doc, vals, mur, gp.Point(), vals.get("allege", ALLEGE))
            dire_solution(reglages(doc.Objects.FindId(oid)))
        except Refus as ex:
            Rhino.RhinoApp.WriteLine(u"Curiosity : %s" % ex)


def reglages_poses(doc, obj):
    """Réglages d'une fenêtre posée, allège comprise (mesurée depuis le pied de son mur)."""
    bas = gdl_mur_hote.bas_du_mur(doc, obj, hauteur(obj))
    return dict(reglages(obj), allege=round((obj.InstanceXform.M23 - (bas or 0.0)) / core.unit_factor(doc), 4))


def modifier(oid):
    """Rouvre les réglages d'une fenêtre posée et la refait ; le mur est repercé."""
    doc = sc.doc
    oid = rs.coerceguid(oid)
    ancien.actualiser(doc)
    avant = reglages_poses(doc, doc.Objects.FindId(oid))
    vals = core.ask_options(spec(), dict(avant), doc)
    ancien.veiller()
    if not vals or vals == core.SWAP:
        return
    try:
        appliquer(doc, oid, avant, vals, avant["allege"])
    except Refus as ex:
        _dire(ex)
        return
    rs.SelectObject(oid)
    dire_solution(reglages(doc.Objects.FindId(oid)))


def appliquer(doc, oid, avant, vals, allege=None):
    """Réglages modifiés -> fenêtre refaite, déplacée si l'allège ou le retrait changent, mur repercé. Lève Refus sans rien changer."""
    k = core.unit_factor(doc)
    reg = normaliser(dict(vals, mur=avant["mur"], guide=avant["guide"]))
    calcul(reg)
    posee = doc.Objects.FindId(oid)
    mur = _mur_de(doc, posee) if reg["imposte"] or reg["allege_vitree"] or B.evasee(reg) else None
    if mur is not None:                       # la baie agrandie tient-elle dans le mur ?
        q, n_ = rg.Point3d(0, avant["retrait"] * k, 0), rg.Vector3d(0, 1, 0)
        q.Transform(posee.InstanceXform)
        n_.Transform(posee.InstanceXform)
        n_.Unitize()
        if allege is not None and reg["forme"] != M.COURBE:
            q += rg.Vector3d(0, 0, (vals.get("allege", allege) - allege) * k)
        reg = _dans_le_mur(mur, reg, q.Z / k - mur.GetBoundingBox(True).Min.Z / k, q, n_, k, doc.ModelAbsoluteTolerance)

    def f():
        obj = doc.Objects.FindId(oid)
        n = rg.Vector3d(0, 1, 0)
        n.Transform(obj.InstanceXform)
        n.Unitize()
        d = n * ((avant["retrait"] - reg["retrait"]) * k)
        if allege is not None and reg["forme"] != M.COURBE:
            d += rg.Vector3d(0, 0, (vals.get("allege", allege) - allege) * k)
        if not d.IsTiny(1e-6 * k):
            doc.Objects.Transform(oid, rg.Transform.Translation(d), True)
        obj = remplacer(doc, doc.Objects.FindId(oid), reg)
        garder_lien(doc, obj, avant["forme"] == M.COURBE and reg["forme"] != M.COURBE)
        return oid
    return _en_un_pas(doc, u"Modifier la fenêtre", f)
