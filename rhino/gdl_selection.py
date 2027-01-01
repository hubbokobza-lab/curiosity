# -*- coding: utf-8 -*-
"""Lit la sélection et la décrit en mètres pour gdl_propositions (les règles, sans Rhino).

lire(doc) rend un dictionnaire : genre, longueur, fermée ou non, à plat, dressée, posée sur un mur… Rapide même sur une
grosse sélection : au-delà de DETAIL objets, seul leur genre est relevé. pour(doc, entrees) rend les propositions, chacune
confirmée par l'outil lui-même (gdl_type.essai) : rien de proposé n'est refusé ensuite.
Compatible IronPython 2.7."""
from __future__ import division, print_function, absolute_import
import math
import Rhino
import Rhino.DocObjects as rdo
import Rhino.Geometry as rg
import gdl_propositions as P

DETAIL = 40           # objets d'une sélection mesurés un à un
MORCEAUX = 400        # au-delà, on ne cherche pas si la courbe se recoupe : trop long
FACES = 200           # faces d'un volume regardées pour savoir si c'est un mur
MINCE = 1.0           # m : un mur est moins épais
NOMS = {"InstanceReference": u"ce bloc", "Annotation": u"ce texte ou cette cote", "Light": u"cette lumière", "Hatch": u"cette hachure",
        "SubD": u"cette SubD", "TextDot": u"ce repère", "PointSet": u"ce nuage de points", "Grip": u"ces points de contrôle"}
CONSEILS = {"SubD": u"La convertir d'abord en surface (commande ToNURBS).",
            "InstanceReference": u"Un bloc se choisit dans les options d'un outil, comme élément à répéter. " + P.DESSINER}


def _genre(o):
    t = o.ObjectType
    T = rdo.ObjectType
    return (P.COURBE if t == T.Curve else P.POINTS if t == T.Point else P.MAILLAGE if t == T.Mesh else
            P.SURFACE if t in (T.Brep, T.Extrusion, T.Surface) else P.AUTRE)


def _longueur(c):
    n = c.GetLength()
    if n > 0:
        return n
    ts = [c.PointAt(c.Domain.ParameterAt(i / 128.0)) for i in range(129)]
    return sum(a.DistanceTo(b) for a, b in zip(ts, ts[1:]))


def _se_recoupe(doc, c, pl, a_plat):
    if pl is not None and a_plat and pl.Count < 150:       # sans Rhino, et juste
        return P.se_croise([(p.X, p.Y) for p in pl], c.IsClosed)
    try:
        r = rg.Intersect.Intersection.CurveSelf(c, doc.ModelAbsoluteTolerance)
        return r is not None and r.Count > 0
    except Exception:
        return False


def _courbe(doc, o, k):
    c, tol = o.Geometry, doc.ModelAbsoluteTolerance
    bb = c.GetBoundingBox(True)
    dx, dy, dz = [(getattr(bb.Max, a) - getattr(bb.Min, a)) / k for a in "XYZ"]
    ok, pl = c.TryGetPolyline()
    droite = c.IsLinear(1e-4 * k)
    L = _longueur(c) / k
    fermee = bool(c.IsClosed)
    plane, normale = droite, None
    if not droite:
        plane, plan = c.TryGetPlane(1e-3 * k)      # la tolérance de la moulure
        normale = plan.Normal if plane else None
    a_plat = dz <= max(1e-6, min(0.001, tol / k))
    debout = normale is not None and abs(normale.Z) < 0.05
    u = c.PointAtEnd - c.PointAtStart
    s = {"genre": P.COURBE, "longueur": L, "fermee": fermee, "droite": droite, "brisee": bool(ok) or droite, "plane": bool(plane), "a_plat": a_plat,
         "debout": debout, "dressee": debout and fermee, "verticale": droite and abs(u.Z) > 0.98 * u.Length, "dz": dz, "haut": dz,
         "largeur": math.hypot(dx, dy), "z": bb.Min.Z / k, "jour": u.Length / k / L if L > 1e-9 else 1.0,
         "petit": min(dx, dy), "grand": max(dx, dy), "rectangle": False, "recoupe": False, "sur_mur": False, "scene": False}
    s["en_plan"] = L if a_plat else math.sqrt(max(0.0, L * L - dz * dz))     # sûr pour une droite, approché ailleurs
    if debout:
        s["petit"], s["grand"] = sorted((s["largeur"], dz))
    if fermee and ok and plane and c.SpanCount < 40:
        import gdl_cadre
        r, cotes = gdl_cadre.rectangle(c, doc, rg.Vector3d.YAxis)
        if r is not None:
            s["rectangle"] = True
            s["petit"], s["grand"] = sorted(x / k for x in cotes)
    if not droite and not s["rectangle"] and 2 < c.SpanCount <= MORCEAUX and (a_plat or fermee):
        s["recoupe"] = _se_recoupe(doc, c, pl if ok else None, a_plat)
    if fermee and a_plat:
        s["aire"] = P.aire([(p.X / k, p.Y / k) for p in pl]) if ok else 0.7 * s["petit"] * s["grand"]
    if fermee and not a_plat and max(s["largeur"], dz) > 0.25:
        s["refus_fenetre"] = _refus_fenetre(doc, o)
        s["sur_mur"] = s["refus_fenetre"] is None
        s["refus_porte"] = _refus_porte(doc, o)
        s["au_pied"] = s["refus_porte"] is None
    return s


def _refus_fenetre(doc, o, murs=()):
    """Refus de l'outil Fenêtre pour cette courbe, ou None : son mur est cherché et son contour lu, comme à la pose."""
    import gdl_fenetre_courbe as F
    try:
        brep, face, _mur = F.trouver_mur(doc, o.Geometry, murs)
        F.lire_courbe(doc, o.Geometry, brep, face)
    except Exception as ex:
        return u"%s" % ex
    return None


def _refus_porte(doc, o, murs=()):
    """Refus de l'outil Porte pour cette courbe, ou None : en plus, elle descend au pied du mur."""
    import gdl_porte as G
    try:
        brep, face, _mur = G.G.trouver_mur(doc, o.Geometry, murs)
        G._lue(doc, o.Geometry, brep, face)
    except Exception as ex:
        return u"%s" % ex
    return None


def _brep(g):
    return g if isinstance(g, rg.Brep) else g.ToBrep() if hasattr(g, "ToBrep") else None


def _normales(f, n=5):
    u, v = f.Domain(0), f.Domain(1)
    return [f.NormalAt(u.ParameterAt((i + 0.5) / n), v.ParameterAt((j + 0.5) / n)) for i in range(n) for j in range(n)]


def _surface(doc, o, k):
    """Surface d'une seule face, ou volume."""
    g = o.Geometry
    b = _brep(g)
    if b is None or b.Faces.Count < 1:
        return {"genre": P.AUTRE, "quoi": u"cette surface, illisible"}
    bb = b.GetBoundingBox(b.Faces.Count <= FACES)
    dx, dy, dz = [(getattr(bb.Max, a) - getattr(bb.Min, a)) / k for a in "XYZ"]
    s = {"petit": min(dx, dy), "grand": max(dx, dy), "haut": dz, "largeur": math.hypot(dx, dy), "z": bb.Min.Z / k, "dz": dz, "scene": False}
    if b.Faces.Count == 1:
        f = b.Faces[0]
        plane = f.IsPlanar(max(doc.ModelAbsoluteTolerance, 0.001 * k))      # la tolérance de la disposition
        N = _normales(f, 1 if plane else 5)
        debout = all(abs(n.Z) < 0.05 for n in N)
        a_plat = plane and abs(N[0].Z) > 0.9999
        if debout:
            s["petit"], s["grand"] = sorted((s["largeur"], dz))
        elif plane and not a_plat:
            s["petit"], s["grand"] = min(dx, dy) if min(dx, dy) > 1e-6 else dz, max(dx, dy)
        s.update(genre=P.SURFACE, plane=plane, debout=debout, a_plat=a_plat, plantable=not debout and min(dx, dy) > 0.1)
        return s
    solide = bool(b.IsSolid)
    s.update(genre=P.VOLUME, solide=solide, mur=False, dalle=dz <= 1.0 and min(dx, dy) >= 1.5, plantable=dz <= 1.0)
    if not s["dalle"] and dz >= 1.5 and b.Faces.Count <= FACES:
        s["mur"] = _est_un_mur(b, k) if solide else min(dx, dy) < MINCE
    return s


def _est_un_mur(b, k):
    """Volume fermé dont la plus grande face verticale a, derrière elle, moins d'un mètre de matière."""
    import gdl_fenetre_courbe
    import gdl_mur
    faces = [f for _i, f in gdl_fenetre_courbe._faces(b)]
    if not faces:
        return False
    f = max(faces, key=lambda f: f.GetBoundingBox(False).Diagonal.Length)
    ok, u, v = f.ClosestPoint(f.GetBoundingBox(True).Center)
    r = gdl_mur.mur_solide(b, f.PointAt(u, v)) if ok else None
    return r is not None and r[2] < MINCE * k


def _maillage(o, k):
    bb = o.Geometry.GetBoundingBox(False)
    dx, dy, dz = [(getattr(bb.Max, a) - getattr(bb.Min, a)) / k for a in "XYZ"]
    return {"genre": P.MAILLAGE, "plantable": min(dx, dy) > 0.1, "petit": min(dx, dy), "grand": max(dx, dy), "z": bb.Min.Z / k, "haut": dz}


def _un(doc, o, k):
    g = _genre(o)
    if g == P.COURBE:
        return _courbe(doc, o, k)
    if g == P.SURFACE:
        return _surface(doc, o, k)
    if g == P.MAILLAGE:
        return _maillage(o, k)
    if g == P.POINTS:
        return {"genre": P.POINTS, "nombre": 1}
    t = "%s" % o.ObjectType
    return {"genre": P.AUTRE, "quoi": NOMS.get(t, u"cet objet"), "conseil": CONSEILS.get(t)}


def _ensemble(doc, objets, k):
    """Plusieurs objets : salle et ligne de scène, courbes sur des murs, choses à planter."""
    compte = {}
    for o in objets:
        g = _genre(o)
        compte[g] = compte.get(g, 0) + 1
    s = {"genre": P.PLUSIEURS, "nombre": len(objets), "compte": compte, "scene": False, "fenetres": False, "portes": False, "plantable": P.POINTS in compte}
    if len(objets) <= DETAIL:
        import gdl_parterre
        lus = [(o, _genre(o), _un(doc, o, k)) for o in objets]
        for o, g, d in lus:      # une surface à plusieurs faces est un volume
            if d["genre"] == P.VOLUME:
                compte[P.SURFACE] -= 1
                compte[P.VOLUME] = compte.get(P.VOLUME, 0) + 1
        fermees = [d for _o, _g, d in lus if d["genre"] == P.COURBE and d["fermee"]]
        s["plantable"] = s["plantable"] or any(d.get("plantable") or d["genre"] == P.COURBE and not d["verticale"] and not d["dressee"] for _o, _g, d in lus)
        murs = [o for o, _g, d in lus if d["genre"] == P.VOLUME and d["solide"]]
        s["fenetres"] = bool(fermees) and all(d["dressee"] or d["sur_mur"] for d in fermees) and all(
            _refus_fenetre(doc, o, [m.Id for m in murs]) is None for o, _g, d in lus if d["genre"] == P.COURBE and d["fermee"])
        s["portes"] = s["fenetres"] and all(_refus_porte(doc, o, [m.Id for m in murs]) is None for o, _g, d in lus if d["genre"] == P.COURBE and d["fermee"])
        ids = gdl_parterre._trier(doc, [o.Id for o in objets])
        if ids is not None:
            try:
                (salle, face), scene, poteaux = ids
                gdl_parterre.lire(doc, salle, face, scene, poteaux)
                s["scene"] = next(d for o, _g, d in lus if o.Id == salle)["petit"] >= 5.0
            except Exception:
                pass
    else:
        s["plantable"] = s["plantable"] or P.COURBE in compte or P.MAILLAGE in compte or P.SURFACE in compte
    return s


def lire(doc, objets=None):
    """Description de la sélection (ou de ces objets), pour gdl_propositions ; None si elle est vide. "objets" : ceux qui servent."""
    import gdl_core as core
    objets = list(doc.Objects.GetSelectedObjects(False, False) if objets is None else objets)
    if not objets:
        return None
    k = core.unit_factor(doc)
    utiles = [o for o in objets if _genre(o) != P.AUTRE]
    if not utiles:
        s = _un(doc, objets[0], k)
        if len(objets) > 1:
            s["quoi"] = u"ces %d objets (blocs, textes, cotes, lumières…)" % len(objets)
    elif len(utiles) == 1:
        s = _un(doc, utiles[0], k)
    elif all(_genre(o) == P.POINTS for o in utiles):
        s = {"genre": P.POINTS, "nombre": len(utiles)}
    else:
        s = _ensemble(doc, utiles, k)
    s["objets"], s["ignores"] = utiles or objets, len(objets) - len(utiles) if utiles else 0
    s["unite"] = (u"%s" % doc.GetUnitSystemName(True, False, False, False)).lower()
    return s


def essai(doc, s, choix):
    """Refus de l'outil lui-même pour cette sélection, ou None. Une face ou un point à cliquer ensuite n'est pas essayé."""
    import gdl_type as T
    if s["genre"] not in (P.COURBE, P.SURFACE):
        return None
    o = T.prefixe(choix)
    variante = choix.partition("|")[2] if o == "MAIN" else choix.partition(":")[2]
    objet = s["objets"][0]
    if o in ("FENETRE", "PORTE", "PARTERRE", "VEGETATION"):
        return None                      # déjà essayé à la lecture ; la végétation prend tout, et relever un terrain est long
    try:
        if o == "EMPRISE":
            return T._mod("gdl_disposer").refus_pose(doc, objet.Id, None, variante)
        if o == "BANQUETTE":
            return T._mod("gdl_banquette").refus_pose(doc, objet.Geometry, variante)
        if choix.endswith("|courbe"):
            import escalier
            m = escalier.refus_pose(doc, objet.Geometry)
            return m and m.partition(" : ")[0]              # la cause ; ses mesures sont dans la fenêtre de l'outil
        return T.essai(doc, objet, None, T.COURBE if s["genre"] == P.COURBE else T.SURFACE, o, variante)
    except Exception as ex:
        m = u"%s" % ex
        return m if u" " in m else u"cette forme ne lui convient pas"


def pour(doc, entrees, derniers=None, objets=None):
    """Propositions pour la sélection, avec la vignette de chacune ; None si rien n'est sélectionné. entrees : fiches du sélecteur."""
    s = lire(doc, objets)
    if s is None:
        return None
    images = dict((e["choix"], e) for e in entrees)
    r = P.propositions(s, derniers, lambda c: essai(doc, s, c), connus=images)
    for c in r["cartes"]:
        c["entree"] = images.get(c["choix"])
    r["objets"], r["ignores"] = [o.Id for o in s["objets"]], s["ignores"]
    return r
