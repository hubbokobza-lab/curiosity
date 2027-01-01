# -*- coding: utf-8 -*-
"""Mur percé par des fenêtres qu'on peut déplacer, modifier ou supprimer : le trou suit.

Le mur d'origine (sans nos trous) est rangé dans l'objet mur lui-même, dans le dictionnaire de ses attributs :
il voyage avec lui (copie, enregistrement, annulation) et n'encombre ni les calques ni la sélection. À chaque
mise à jour, le mur visible est refait : mur d'origine moins les trous de toutes les fenêtres qui s'y trouvent.
    texte « Curiosity Mur »      état au dernier percement (JSON) : sommets témoins, fenêtres et leur position
    dictionnaire « origine »     géométrie d'origine (polysurface ou extrusion)
    dictionnaire « trou0 »…      volumes retirés au dernier percement

Une fenêtre appartient au mur dans lequel elle se trouve (pas de lien par identifiant) : une copie du mur et
de ses fenêtres, ou une fenêtre passée d'un mur à l'autre, se règlent donc sans cas particulier.

  - mur déplacé, tourné, étiré : retrouvé en comparant les sommets témoins ; l'origine reçoit la même
    transformation, et les fenêtres restées en arrière suivent si elle est rigide ;
  - mur retouché à la main, ou percé par un autre outil : nos trous sont rebouchés sur le mur actuel, qui
    devient la nouvelle origine ; si c'est impossible, le mur est laissé tel quel et on le dit ;
  - les trous qui existaient avant la première fenêtre font partie de l'origine : ils restent ;
  - dernière fenêtre retirée : le mur d'origine revient, et ces données sont effacées.
"""
from __future__ import division, print_function, absolute_import
import json
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_core as core
import gdl_mur
import gdl_mur_plan

CLE = "Curiosity Mur"
MAX_SOMMETS = 400
EPAISSEUR_MAX = 1.5   # m : au-delà, un solide traversé par une fenêtre n'est pas pris pour un mur


def _brep(g):
    if isinstance(g, rg.Extrusion):
        return g.ToBrep(True)
    return g if isinstance(g, rg.Brep) else None


# ----------------------------------------------------------------------------
# Données du mur
# ----------------------------------------------------------------------------
def _sommets(brep):
    return [(v.Location.X, v.Location.Y, v.Location.Z) for v in list(brep.Vertices)[:MAX_SOMMETS]]


def lire(obj):
    """{"etat", "origine", "trous"} d'un mur suivi, ou None."""
    txt = obj.Attributes.GetUserString(CLE)
    if not txt:
        return None
    d = obj.Attributes.UserDictionary
    try:
        etat = json.loads(txt)
        origine = d["origine"]
        trous = [d["trou%d" % i] for i in range(int(etat["trous"]))]
    except Exception:
        return None
    return {"etat": etat, "origine": origine, "trous": trous}


def _effacer_cles(attr):
    d = attr.UserDictionary
    for c in list(d.Keys):
        if c == "origine" or c.startswith("trou"):
            d.Remove(c)


def _ecrire(doc, oid, origine, trous, fenetres):
    obj = doc.Objects.FindId(oid)
    brep = _brep(obj.Geometry)
    attr = obj.Attributes.Duplicate()
    _effacer_cles(attr)
    d = attr.UserDictionary
    d.Set("origine", origine)
    for i, t in enumerate(trous):
        d.Set("trou%d" % i, t)
    attr.SetUserString(CLE, json.dumps({"n": brep.Vertices.Count, "sommets": _sommets(brep), "trous": len(trous),
                                        "fenetres": fenetres}, sort_keys=True))
    doc.Objects.ModifyAttributes(oid, attr, True)


def _oublier(doc, oid):
    attr = doc.Objects.FindId(oid).Attributes.Duplicate()
    _effacer_cles(attr)
    attr.DeleteUserString(CLE)
    doc.Objects.ModifyAttributes(oid, attr, True)


# ----------------------------------------------------------------------------
# Transformation subie par le mur depuis le dernier percement
# ----------------------------------------------------------------------------
def _repere_points(pts, ids):
    m = rg.Transform.Identity
    for col, i in enumerate(ids):
        m[0, col], m[1, col], m[2, col], m[3, col] = pts[i][0], pts[i][1], pts[i][2], 1.0
    return m


def _quatre_points(pts):
    """Indices de quatre sommets formant un bon tétraèdre."""
    P = [rg.Point3d(*p) for p in pts]
    a = 0
    b = max(range(len(P)), key=lambda i: P[i].DistanceTo(P[a]))
    u = P[b] - P[a]
    c = max(range(len(P)), key=lambda i: rg.Vector3d.CrossProduct(u, P[i] - P[a]).Length)
    n = rg.Vector3d.CrossProduct(u, P[c] - P[a])
    d = max(range(len(P)), key=lambda i: abs(n * (P[i] - P[a])))
    return (a, b, c, d) if abs(n * (P[d] - P[a])) > 1e-9 else None


def transformation(etat, brep, eps):
    """Transform appliquée au mur depuis `etat`, ou None si sa forme a changé."""
    avant, apres = etat["sommets"], _sommets(brep)
    if etat["n"] != brep.Vertices.Count or len(avant) != len(apres):
        return None
    if all(abs(x - y) < eps for p, q in zip(avant, apres) for x, y in zip(p, q)):
        return rg.Transform.Identity
    ids = _quatre_points(avant)
    if ids is None:
        return None
    ok, inv = _repere_points(avant, ids).TryGetInverse()
    if not ok:
        return None
    t = rg.Transform.Multiply(_repere_points(apres, ids), inv)
    t[3, 0] = t[3, 1] = t[3, 2] = 0.0   # bruit de calcul
    t[3, 3] = 1.0
    for p, q in zip(avant, apres):
        r = rg.Point3d(*p)
        r.Transform(t)
        if r.DistanceTo(rg.Point3d(*q)) > eps:
            return None
    return t


def _rigide(t):
    """Déplacement ou rotation, sans étirement ni symétrie. (Transform.IsRigid refuse un écart de 1e-14 sur
    la dernière ligne : inutilisable ici.)"""
    c = [rg.Vector3d(t[0, j], t[1, j], t[2, j]) for j in range(3)]
    return all(abs(c[i] * c[j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(3) for j in range(3)) \
        and rg.Vector3d.CrossProduct(c[0], c[1]) * c[2] > 0


def _reboucher(mur, donnees, tol):
    """Mur retouché à la main : mur actuel + bouchons de nos trous -> nouvelle origine, ou None.
    Les volumes d'une même fenêtre (feuillures) sont réunis d'abord : ajoutés séparément, leurs faces
    communes font échouer la réunion avec le mur."""
    origine = _brep(donnees["origine"])
    trous = donnees["trous"]
    b, vide = mur, 0.0
    for t in (rg.Brep.CreateBooleanUnion(trous, tol) if len(trous) > 1 else None) or trous:
        for bouchon in rg.Brep.CreateBooleanIntersection(origine, t, tol) or []:
            res = rg.Brep.CreateBooleanUnion([b, bouchon], tol)
            if not res or len(res) != 1 or not res[0].IsValid or not res[0].IsSolid:
                return None
            b, vide = res[0], vide + bouchon.GetVolume()
    b.MergeCoplanarFaces(tol)
    # jamais plus que le mur et ses bouchons ; un trou agrandi à la main garde l'agrandissement
    return b if mur.GetVolume() < b.GetVolume() <= (mur.GetVolume() + vide) * 1.0001 else None


# ----------------------------------------------------------------------------
# Fenêtre dans un mur
# ----------------------------------------------------------------------------
def traversee(brep, xf, k, hauteur, tol, x=0.0):
    """Mur traversé par une fenêtre posée avec xf : (distance à la face extérieure, distance à la face
    intérieure) depuis l'origine du bloc, en mètres ; None si son cadre n'est pas dans la matière. x (m) : à côté de l'axe."""
    p = rg.Point3d(x * k, -0.025 * k, hauteur * k / 2)
    p.Transform(xf)
    o = rg.Point3d(x * k, 0, hauteur * k / 2)
    o.Transform(xf)
    n = rg.Vector3d(0, 1, 0)
    n.Transform(xf)
    if not n.Unitize():
        return None
    bb = brep.GetBoundingBox(True)
    if not bb.Contains(p):
        return None
    lg = bb.Diagonal.Length * 2
    ok, _c, pts = Rhino.Geometry.Intersect.Intersection.CurveBrep(rg.LineCurve(p + n * lg, p - n * lg), brep, tol)
    ds = sorted((q - p) * n for q in (pts or []))
    dehors = [d for d in ds if d > 0]
    dedans = [d for d in ds if d <= 0]
    if not dehors or not dedans or not brep.IsPointInside(p, tol, False):
        return None
    s = (p - o) * n
    return (dehors[0] + s) / k, -(dedans[-1] + s) / k


def _dans_boite(geo, xf, k, hauteur):
    """Tri rapide, avant de convertir en polysurface toutes les extrusions du modèle."""
    p = rg.Point3d(0, -0.025 * k, hauteur * k / 2)
    p.Transform(xf)
    return geo.GetBoundingBox(True).Contains(p)


def murs_suivis(doc):
    return [o for o in (doc.Objects.FindByUserString(CLE, "*", True) or [])
            if not o.IsDeleted and _brep(o.Geometry) is not None]


def _solides(doc):
    st = rdo.ObjectEnumeratorSettings()
    st.ObjectTypeFilter = rdo.ObjectType.Brep | rdo.ObjectType.Extrusion
    st.HiddenObjects = False
    st.LockedObjects = False   # un mur verrouillé ne peut pas être percé
    return [o for o in doc.Objects.GetObjectList(st) if o.Geometry.IsSolid]


def _m16(xf):
    return [round(xf[i, j], 6) for i in range(4) for j in range(4)]


def _proche(a, b, eps):
    return all(abs(x - y) < eps for x, y in zip(a, b))


def mettre_a_jour(doc, outil, dire=None):
    """Remet chaque trou en face de sa fenêtre. outil : module qui connaît les fenêtres,
        fenetres(doc)                       objets blocs posés
        hauteur(obj)                        hauteur de matière à traverser (m)
        ajuster(doc, obj, epaisseur, retrait, pied) -> objet, reconstruit si le mur n'a plus la même épaisseur ; pied : celui du mur, sous le bloc (m)
        demi_largeur(obj)                   de l'axe de la baie à ses tableaux (m)
        volumes(obj, k, pied, debords)      trous dans le repère du bloc (Brep), allongés dans un mur courbe
    Renvoie {"refaits", "orphelines", "echecs", "retouches"}."""
    dire = dire or (lambda t: None)
    k, tol = core.unit_factor(doc), doc.ModelAbsoluteTolerance
    eps = max(10 * tol, 1e-4 * k)
    bilan = {"refaits": 0, "orphelines": [], "echecs": [], "retouches": []}
    murs, lus, en_place = {}, [], set()
    for obj in murs_suivis(doc):
        donnees = lire(obj)
        if donnees is None:
            continue
        brep = _brep(obj.Geometry)
        t = transformation(donnees["etat"], brep, eps)
        lus.append((obj, donnees, brep, t))
        if t is None or t == rg.Transform.Identity:   # ce mur-là n'a pas bougé : ses fenêtres non plus
            en_place.update(donnees["etat"]["fenetres"])
    for obj, donnees, brep, t in lus:
        origine, change = donnees["origine"].Duplicate(), False
        if t is None:
            origine = _reboucher(brep, donnees, tol)
            change = True
            if origine is None:
                bilan["retouches"].append(obj.Id)
                dire(u"Curiosity : ce mur a été retouché et ses trous ne peuvent pas être rebouchés ; il est laissé tel "
                     u"quel. Pour qu'il suive à nouveau, le redessiner plein puis redéplacer ses fenêtres.")
                continue
        elif t != rg.Transform.Identity:
            origine.Transform(t)
            change = True
            if _rigide(t):   # fenêtres restées en arrière : elles suivent
                for oid, v in donnees["etat"]["fenetres"].items():
                    f = doc.Objects.FindId(_guid(oid)) if oid not in en_place else None
                    if f is not None and not f.IsDeleted and _proche(_m16(f.InstanceXform), v["xf"], eps):
                        doc.Objects.Transform(f.Id, t, True)
        murs[obj.Id] = {"origine": origine, "avant": donnees["etat"]["fenetres"], "change": change, "f": []}

    solides = None
    for f in list(outil.fenetres(doc)):
        f = doc.Objects.FindId(f.Id)
        xf, h = f.InstanceXform, outil.hauteur(f)
        hote = None
        for mid, m in murs.items():
            r = traversee(_brep(m["origine"]), xf, k, h, tol)
            if r:
                hote = mid
                break
        if hote is None:
            if solides is None:
                solides = _solides(doc)
            for o in solides:
                if o.Id in murs or o.Id in bilan["retouches"] or not _dans_boite(o.Geometry, xf, k, h):
                    continue
                r = traversee(_brep(o.Geometry), xf, k, h, tol)
                if r and sum(r) <= EPAISSEUR_MAX:
                    hote = o.Id
                    murs[hote] = {"origine": o.Geometry.Duplicate(), "avant": {}, "change": True, "f": []}
                    break
        if hote is None:
            bilan["orphelines"].append(f.Id)
            continue
        pied = _brep(murs[hote]["origine"]).GetBoundingBox(True).Min.Z
        f = outil.ajuster(doc, f, r[0] + r[1], r[0], (pied - xf.M23) / k)
        murs[hote]["f"].append(f)

    for mid, m in murs.items():
        fen = dict((str(f.Id), {"xf": _m16(f.InstanceXform), "def": f.InstanceDefinition.Name}) for f in m["f"])
        memes = set(fen) == set(m["avant"]) and all(
            fen[i]["def"] == m["avant"][i]["def"] and _proche(fen[i]["xf"], m["avant"][i]["xf"], eps) for i in fen)
        if memes and not m["change"]:
            continue
        if not fen:   # plus de fenêtre : le mur d'origine revient
            if doc.Objects.Replace(mid, m["origine"]):
                _oublier(doc, mid)
                bilan["refaits"] += 1
            continue
        plein = _brep(m["origine"])
        brep, trous = plein.DuplicateBrep(), []
        bas = plein.GetBoundingBox(True).Min.Z
        for f in m["f"]:
            xf = f.InstanceXform
            h, x = outil.hauteur(f), outil.demi_largeur(f)
            axe = traversee(plein, xf, k, h, tol)
            bords = [traversee(plein, xf, k, h, tol, s * x) for s in (-1, 1)]
            vols = outil.volumes(f, k, (bas - xf.M23) / k, gdl_mur_plan.debords(axe, bords) if axe else (0.0, 0.0))
            for v in vols:
                v.Transform(xf)
                if v.SolidOrientation == rg.BrepSolidOrientation.Inward:
                    v.Flip()
            res = gdl_mur._soustraire(brep, vols, tol, True) if vols else None
            if res is None:
                bilan["echecs"].append(f.Id)
                continue
            brep = res
            trous.extend(vols)
        if trous:
            brep.MergeCoplanarFaces(tol)
        if doc.Objects.Replace(mid, brep):
            _ecrire(doc, mid, m["origine"], trous, fen)
            bilan["refaits"] += 1
    if bilan["echecs"]:
        dire(u"Curiosity : %d fenêtre(s) ou porte(s) dont le trou n'a pas pu être découpé (hors du mur ?)." % len(bilan["echecs"]))
    if bilan["orphelines"]:
        dire(u"Curiosity : %d fenêtre(s) ou porte(s) hors d'un mur : rien n'est percé." % len(bilan["orphelines"]))
    return bilan


def bas_du_mur(doc, f, hauteur):
    """Altitude du pied du mur qui porte la fenêtre f, ou None."""
    k, tol = core.unit_factor(doc), doc.ModelAbsoluteTolerance
    for obj in murs_suivis(doc):
        d = lire(obj)
        if d is not None and traversee(_brep(d["origine"]), f.InstanceXform, k, hauteur, tol):
            return _brep(d["origine"]).GetBoundingBox(True).Min.Z
    return None


def _guid(t):
    import System
    return System.Guid(t)
