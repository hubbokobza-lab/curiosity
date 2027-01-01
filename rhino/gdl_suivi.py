# -*- coding: utf-8 -*-
"""Végétation, disposition dans une emprise et parterre : suivre les objets du dessin sur lesquels ils sont posés.

S'appuie sur gdl_lien (mêmes clés, même index lu par le plugin), avec ce que ces trois outils ont en plus : plusieurs supports pour un
même objet, supports qui sont des points ou des maillages, et des copies à reconnaître.

  textes(doc, liens, pose)   ce qu'on écrit sur l'objet quand il est d'accord avec ses supports : liens, empreinte, place, traces.
  prendre(...)               le corps de prendre_lien(doc, ids) de chaque module : trouve ce qui n'est plus d'accord et le fait refaire.

Un lien est « identifiant » ou « identifiant|face ». Règles :
  - un support a changé : l'objet est refait avec ses réglages, même identifiant ;
  - la forme ne convient plus : l'objet reste tel quel, une ligne dit pourquoi (une fois), et il est réessayé au changement suivant ;
  - tous les supports sont effacés : l'objet reste ; un seul parmi plusieurs : l'objet garde le dernier tracé de celui-là ;
  - l'objet a été déplacé seul : il revient sur ses supports au changement suivant ;
  - l'objet a été copié avec ses supports : la copie prend les supports copiés ; copié sans eux, il reste où il est et ne bouge plus."""
from __future__ import division, print_function, absolute_import
import hashlib, json
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_core as core
import gdl_lien

CLE_POSE = "Curiosity courbe pose"        # place de l'objet quand il était d'accord avec ses supports
CLE_TRACES = "Curiosity courbe traces"    # quelques points de chaque support à ce moment-là : pour reconnaître sa copie
CLE_SIGNE = "Curiosity courbe objet"      # identifiant de l'objet posé : sa copie garde ce texte sans avoir cet identifiant
_REFUS = {}                               # {objet: empreinte refusée} : dit une fois, pas à chaque mouvement


# ----------------------------------------------------------------------------
# Liens
# ----------------------------------------------------------------------------
def separer(lien):
    """« id|face » -> (Guid ou None, face ou None)"""
    i, _s, f = str(lien).strip().partition("|")
    return gdl_lien._guid(i), (int(f) if f.isdigit() else None)


def objet(doc, lien):
    """Le support de ce lien, ou None s'il a été effacé."""
    g = separer(lien)[0]
    o = doc.Objects.FindId(g) if g is not None else None
    return None if o is None or o.IsDeleted else o


def empreinte(doc, liens):
    os_ = [objet(doc, l) for l in liens]
    t = "+".join(gdl_lien.empreinte(o.Geometry) if o is not None else "absent" for o in os_)
    return hashlib.md5(t.encode("utf-8")).hexdigest()


def trace(g):
    """Quelques points de la géométrie, dans un ordre qu'une copie garde."""
    if isinstance(g, rg.Point):
        pts = [g.Location]
    elif isinstance(g, rg.Curve):
        pts = [g.PointAt(g.Domain.ParameterAt(i / 7.0)) for i in range(8)]
    elif isinstance(g, rg.Mesh):
        n = g.Vertices.Count
        pts = [rg.Point3d(g.Vertices[i]) for i in range(0, n, max(1, n // 8))][:9]
    else:
        b = g if isinstance(g, rg.Brep) else g.ToBrep() if isinstance(g, rg.Surface) else None
        if b is None:
            return []
        pts = [b.Vertices[i].Location for i in range(min(12, b.Vertices.Count))]
        f = b.Faces[0]
        pts.append(f.PointAt(f.Domain(0).Mid, f.Domain(1).Mid))
    return [[round(p.X, 6), round(p.Y, 6), round(p.Z, 6)] for p in pts]


def texte_pose(xf):
    return json.dumps([round(xf[i, j], 9) for i in range(3) for j in range(4)])


def lire_pose(obj):
    """Place notée au dernier accord, ou None."""
    try:
        v = json.loads(obj.Attributes.GetUserString(CLE_POSE) or "")
    except ValueError:
        return None
    xf = rg.Transform.Identity
    for i in range(12):
        xf[i // 4, i % 4] = v[i]
    return xf


def repere(doc, o, angle=0.0):
    """Transformation « déplacer en o (mètres), tourner de angle (degrés) autour de la verticale »."""
    import math
    k = core.unit_factor(doc)
    t = rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k)
    return t * rg.Transform.Rotation(math.radians(angle), rg.Vector3d.ZAxis, rg.Point3d.Origin) if angle else t


def lire_repere(doc, xf):
    """L'inverse de repere : [x, y, z, angle], ou None si l'objet est penché, retourné ou mis à l'échelle."""
    import math
    k = core.unit_factor(doc)
    c, s = xf[0, 0], xf[1, 0]
    droit = ((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))
    if abs(c * c + s * s - 1.0) > 1e-6 or any(abs(xf[i, j] - droit[i][j]) > 1e-6 for i in range(3) for j in range(3)):
        return None
    a = math.degrees(math.atan2(s, c))
    return [xf[0, 3] / k, xf[1, 3] / k, xf[2, 3] / k, round(a, 6) if abs(a) > 1e-6 else 0.0]


def ranger_repere(values, f):
    """Note dans les réglages la place de l'objet : « origine », et « tourne » si son contour a été tourné depuis la pose."""
    values["origine"] = [round(c, 6) for c in f[:3]]
    values.pop("tourne", None)
    if abs(f[3]) > 1e-6:
        values["tourne"] = round(f[3], 6)


def repere_de(values):
    return list(values.get("origine") or [0.0, 0.0, 0.0]) + [float(values.get("tourne") or 0.0)]


def textes(doc, liens, pose):
    """{clé: texte} à écrire sur un objet d'accord avec ses supports ; {} s'il n'en reste aucun. Inscrit les supports à l'index du plugin."""
    liens = [str(l) for l in liens if l]
    os_ = [objet(doc, l) for l in liens]
    if not any(o is not None for o in os_):
        return {}
    for o in os_:
        if o is not None:
            gdl_lien._indexer(doc, o.Id)
    return {gdl_lien.CLE_COURBE: liens[0], gdl_lien.CLE_AUTRES: ";".join(l.partition("|")[0] for l in liens[1:]) or None,
            gdl_lien.CLE_EMPREINTE: empreinte(doc, liens), CLE_POSE: texte_pose(pose),
            CLE_TRACES: json.dumps([trace(o.Geometry) if o is not None else [] for o in os_])}


def signer(doc, oid):
    """L'objet qui vient d'être posé ou refait d'après ses supports est l'original de son lien. Rend oid."""
    o = doc.Objects.FindId(oid) if oid is not None else None
    if o is not None and o.Attributes.GetUserString(CLE_POSE) and o.Attributes.GetUserString(CLE_SIGNE) != str(o.Id):
        a = o.Attributes.Duplicate()
        a.SetUserString(CLE_SIGNE, str(o.Id))
        doc.Objects.ModifyAttributes(o.Id, a, True)
    return oid


def ecrire(doc, attr, liens, pose):
    for c, t in textes(doc, liens, pose).items():
        attr.SetUserString(c, t)


# ----------------------------------------------------------------------------
# Copies
# ----------------------------------------------------------------------------
def bouge(a, b, doc):
    """Vrai si deux places diffèrent d'une façon visible."""
    eps = max(2 * doc.ModelAbsoluteTolerance, 1e-5 * core.unit_factor(doc))
    return any(abs(a[i, j] - b[i, j]) > (eps if j == 3 else 1e-6) for i in range(3) for j in range(4))


def _pareille(doc, g, pts):
    t = trace(g)
    eps = max(10 * doc.ModelAbsoluteTolerance, 1e-4 * core.unit_factor(doc))
    return len(t) == len(pts) and all(abs(a[c] - b[c]) < eps for a, b in zip(t, pts) for c in range(3))


def _deplaces(doc, obj, liens, delta):
    """Les supports de l'objet, retrouvés à la place où delta les aurait portés : les mêmes s'ils ont suivi l'objet, sinon leurs copies.
    None s'il en manque un."""
    try:
        traces = json.loads(obj.Attributes.GetUserString(CLE_TRACES) or "[]")
    except ValueError:
        traces = []
    if len(traces) != len(liens):
        return None
    out, candidats = [], None
    for lien, t in zip(liens, traces):
        if not t:
            return None
        pts = []
        for p in t:
            q = rg.Point3d(p[0], p[1], p[2])
            q.Transform(delta)
            pts.append((q.X, q.Y, q.Z))
        o = objet(doc, lien)
        if o is not None and _pareille(doc, o.Geometry, pts):
            out.append(lien)
            continue
        if candidats is None:
            st = rdo.ObjectEnumeratorSettings()
            st.ObjectTypeFilter = rdo.ObjectType.Curve | rdo.ObjectType.Point | rdo.ObjectType.Surface | rdo.ObjectType.Brep | \
                rdo.ObjectType.Extrusion | rdo.ObjectType.Mesh
            st.HiddenObjects = st.LockedObjects = True
            candidats = list(doc.Objects.GetObjectList(st))
        siens = [str(separer(l)[0]).lower() for l in liens]
        c = next((c for c in candidats if str(c.Id).lower() not in siens and _pareille(doc, c.Geometry, pts)), None)
        if c is None:
            return None
        out.append(str(c.Id) + ("" if separer(lien)[1] is None else "|%d" % separer(lien)[1]))
    return out


def situer(doc, obj, liens, voisins=()):
    """(liens, place de référence, seul). seul : l'objet est une copie faite sans ses supports, il ne les suit pas.
    voisins : autres objets du même outil, pour savoir si celui-ci est l'original ou la copie."""
    pose = lire_pose(obj)
    signe = obj.Attributes.GetUserString(CLE_SIGNE)
    if pose is not None and signe:             # l'identifiant noté dit lequel est l'original, même effacé ou déplacé depuis
        o = doc.Objects.FindId(gdl_lien._guid(signe))
        copie = signe.lower() != str(obj.Id).lower()
        reste = copie and o is not None and not o.IsDeleted
        if not bouge(pose, obj.InstanceXform, doc):
            return liens, pose, reste          # coupé puis collé sur place : c'est lui, sous un autre identifiant
        d = _deplaces(doc, obj, liens, obj.InstanceXform * gdl_lien._inverse(pose))
        if d is not None and d != liens:
            return d, obj.InstanceXform, False
        return liens, pose, reste if d is not None else copie
    if pose is None or not bouge(pose, obj.InstanceXform, doc):
        return liens, pose or obj.InstanceXform, False
    d = _deplaces(doc, obj, liens, obj.InstanceXform * gdl_lien._inverse(pose))
    if d is not None:
        return (liens, pose, False) if d == liens else (d, obj.InstanceXform, False)
    for v in voisins:
        if v.Id != obj.Id and v.Attributes.GetUserString(gdl_lien.CLE_COURBE) == obj.Attributes.GetUserString(gdl_lien.CLE_COURBE):
            p = lire_pose(v)
            if p is not None and not bouge(p, v.InstanceXform, doc):
                return liens, pose, True
    return liens, pose, False


# ----------------------------------------------------------------------------
# Suivre
# ----------------------------------------------------------------------------
def poser_definition(doc, obj, idx, xf, attr):
    """L'objet prend cette définition et cette place, en gardant son identifiant ; son ancien bloc est effacé s'il ne sert plus."""
    ancien = obj.InstanceDefinition
    oid = gdl_lien._remplacer(doc, obj, idx, xf, attr)
    if ancien is not None and ancien.Index != idx:
        core.effacer_bloc(doc, ancien, obj.Attributes.GetUserString(core.USER_ID))
    return oid


def nom_definition(doc, spec, values):
    """Le nom que gdl_core.ensure_definition donnerait à ce bloc."""
    version = spec.get("version", "")
    if spec.get("blocs_sources"):
        import gdl_bloc_source
        version += gdl_bloc_source.cle_empreintes(doc, spec["blocs_sources"](values))
    return core._def_name(spec["id"], values, version)


def refaire_bloc(doc, obj, nom, titre, fabriquer, xf, attr):
    """Donne à l'objet le bloc de ce nom, cette place et ces textes, en gardant son identifiant. fabriquer() -> (géométries, attributs), appelé
    seulement si le bloc n'existe pas. Rend l'identifiant, ou None s'il n'y a rien à poser (l'objet n'a alors pas changé).
    Le bloc d'un objet qui est seul à s'en servir est refait sur place : quand le plugin suit une courbe, l'annulation est coupée, et un bloc
    effacé à ce moment manquerait à l'objet qu'un Ctrl+Z ferait revenir. Rien ne s'accumule non plus dans le fichier."""
    idef = obj.InstanceDefinition
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None and not d.IsDeleted:
        return gdl_lien._remplacer(doc, obj, d.Index, xf, attr)
    geoms, attrs = fabriquer()
    if not geoms:
        return None
    refs = idef.GetReferences(1)
    if (refs is None or len(refs) <= 1) and core.bloc_de_curiosity(idef.Name, obj.Attributes.GetUserString(core.USER_ID)):
        idx = idef.Index
        doc.InstanceDefinitions.ModifyGeometry(idx, geoms, attrs)
        doc.InstanceDefinitions.Modify(idx, nom, titre, True)
    else:
        idx = doc.InstanceDefinitions.Add(nom, titre, rg.Point3d.Origin, geoms, attrs)
        if idx < 0:
            return None
    return gdl_lien._remplacer(doc, obj, idx, xf, attr)


def prendre(doc, curve_ids, ident, liens_de, refaire, nom):
    """Corps de prendre_lien. liens_de(objet) -> liens ; refaire(doc, objet, liens, place de référence) refait l'objet et ses textes, ou lève
    gdl_lien.Refus sans rien avoir changé ; nom : « la végétation », pour les messages."""
    res = {"ok": 0, "regeneres": 0, "refus": [], "orphelins": 0}
    if not curve_ids:
        _REFUS.clear()
    ids = [o.Id for o, _l in gdl_lien.objets_lies(doc, curve_ids) if o.Attributes.GetUserString(core.USER_ID) == ident]
    for oid in ids:
        obj = doc.Objects.FindId(oid)
        if obj is None or obj.IsDeleted:
            continue
        liens = liens_de(obj)
        if not any(objet(doc, l) is not None for l in liens):
            res["orphelins"] += 1
            continue
        voisins = [v for v in (doc.Objects.FindId(i) for i in ids) if v is not None and not v.IsDeleted]
        neufs, pose, seul = situer(doc, obj, liens, voisins)
        e = empreinte(doc, neufs)
        if seul or (neufs == liens and e == obj.Attributes.GetUserString(gdl_lien.CLE_EMPREINTE)):
            res["ok"] += 1
            _REFUS.pop(str(oid), None)
            continue
        if _REFUS.get(str(oid)) == e:
            continue
        try:
            signer(doc, refaire(doc, obj, neufs, pose) or oid)
            _REFUS.pop(str(oid), None)
            res["regeneres"] += 1
        except gdl_lien.Refus as ex:
            _REFUS[str(oid)] = e
            res["refus"].append(u"%s" % ex)
            print(u"Curiosity : %s garde sa forme : %s." % (nom, (u"%s" % ex).rstrip(".")))
    return res
