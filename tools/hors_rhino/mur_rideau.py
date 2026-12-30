# -*- coding: utf-8 -*-
"""Pose des murs-rideaux hors de Rhino, avec le vrai RhinoCommon, et relève leurs pièces (voir tools/hors_rhino.py).

    python3 -B tools/hors_rhino.py tools/hors_rhino/mur_rideau.py <dossier du code> <cas.json> <sortie.json>

Lancé par tools/test_mur_rideau_trame.py. Un cas : {"nom", "surface": "plan" | "onde_u" | "onde_uv", "reglages", "avant" : réglages
d'une première pose, que « modifier » change ensuite, "ranges" : noms des réglages connus d'un ancien mur}. Rend, par cas : les pièces (rôle, boîte, matière, faces en points), et ce que l'aperçu de la
fenêtre dessine avec les mêmes réglages. L'entrée « courbe » essaie une courbe, que l'outil doit refuser."""
from __future__ import division, print_function
import io
import json
import math
import os
import sys
import traceback

CAS, SORTIE = sys.argv[2:4]


def _banc():
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc.py")
    with io.open(chemin, encoding="utf-8") as f:
        t = f.read()
    t = t[:t.rindex("\nmain()")]
    ns = {"__name__": "banc", "__file__": chemin}
    exec(compile(t.encode("utf-8") if str is bytes else t, chemin, "exec"), ns)
    return ns


B = _banc()
rg, sc, curiosity = B["rg"], B["sc"], B["curiosity"]
K = curiosity.core.unit_factor(sc.doc)
ONDES = {"plan": lambda x, z: 0.0, "onde_u": lambda x, z: 0.3 * math.sin(2 * math.pi * x / 3.0),
         "onde_uv": lambda x, z: 0.3 * math.sin(2 * math.pi * x / 3.0) * math.cos(math.pi * z / 3.0)}


def surface(nom, L=6.0, H=3.0):
    """Mur de 6 x 3 m ; l'extérieur du côté des y négatifs."""
    f = ONDES[nom]
    if nom == "plan":
        return rg.PlaneSurface(rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis), rg.Interval(0, L * K), rg.Interval(0, H * K))
    nu, nv = 25, 13
    P = [rg.Point3d(L * K * i / (nu - 1), f(L * i / (nu - 1), H * j / (nv - 1)) * K, H * K * j / (nv - 1)) for i in range(nu) for j in range(nv)]
    return rg.NurbsSurface.CreateFromPoints(P, nu, nv, 3, 3)


def faces(g, xf):
    """Contours des faces d'une géométrie, en mètres (le maillage des solides ne marche pas hors de Rhino)."""
    out = []
    if isinstance(g, rg.Extrusion):
        g = g.ToBrep()
    if isinstance(g, rg.Mesh):
        for f in g.Faces:
            out.append([rg.Point3d(g.Vertices[i]) for i in ((f.A, f.B, f.C, f.D) if f.IsQuad else (f.A, f.B, f.C))])
    elif isinstance(g, rg.Brep):
        for f in g.Faces:
            s = f.UnderlyingSurface()
            if s.IsPlanar(1e-3 * K):
                pts = []
                for t in f.OuterLoop.Trims:
                    e = t.Edge
                    if e is None:
                        continue
                    n = 1 if e.IsLinear(1e-6 * K) else 8
                    a, b = (e.Domain.Min, e.Domain.Max) if not t.IsReversed() else (e.Domain.Max, e.Domain.Min)
                    pts += [e.PointAt(a + (b - a) * q / n) for q in range(n)]
                out.append(pts)
            else:
                du, dv, n, m = s.Domain(0), s.Domain(1), 12, 4
                q = lambda i, j: s.PointAt(du.ParameterAt(i / n), dv.ParameterAt(j / m))
                out += [[q(i, j), q(i + 1, j), q(i + 1, j + 1), q(i, j + 1)] for i in range(n) for j in range(m)]
    r = []
    for pts in out:
        for p in pts:
            p.Transform(xf)
        r.append([[round(p.X / K, 4), round(p.Y / K, 4), round(p.Z / K, 4)] for p in pts])
    return r


def _matiere(a):
    m = sc.doc.Materials[a.MaterialIndex] if a.MaterialIndex >= 0 else None
    return [int(a.ObjectColor.R), int(a.ObjectColor.G), int(a.ObjectColor.B), m.Name if m is not None else ""]


def dedans(idef, xf):
    """Pièces d'un bloc, blocs imbriqués compris (le garde-corps)."""
    out = []
    for q in idef.GetObjects():
        if isinstance(q, B["rdo"].InstanceObject):
            out += dedans(q.InstanceDefinition, rg.Transform.Multiply(xf, q.InstanceXform))
        elif isinstance(q.Geometry, rg.InstanceReferenceGeometry):
            out += dedans(sc.doc.InstanceDefinitions.FindId(q.Geometry.ParentIdefId), rg.Transform.Multiply(xf, q.Geometry.Xform))
        else:
            out.append((q.Geometry.Duplicate(), q.Attributes, xf))
    return out


def coupes(o):
    """Coupes d'onglet demandées aux bouts d'un cadre : [point, normale côté gardé], en mètres. Hors de Rhino elles ne sont pas faites
    (Brep.Trim) : deux cadres de bord se recouvrent aux angles, et un rendu tiré d'ici y montre des taches noires."""
    if not isinstance(o, B["rdo"].InstanceObject):
        return []
    v = json.loads(o.Attributes.GetUserString(curiosity.core.USER_PARAMS) or "{}")
    r = []
    for n in ("CWFRAME_BOTTOM_CUTPLANE", "CWFRAME_TOP_CUTPLANE"):
        c = v.get(n)
        if not c or abs(c[0]) + abs(c[1]) < 1e-6:          # coupe droite
            continue
        p, q = rg.Point3d(0, 0, -c[3] / c[2] * K), rg.Point3d(c[0], c[1], c[2] - c[3] / c[2] * K)
        p.Transform(o.InstanceXform)
        q.Transform(o.InstanceXform)
        d = q - p
        r.append([[round(p.X / K, 5), round(p.Y / K, 5), round(p.Z / K, 5)], [round(d.X, 5), round(d.Y, 5), round(d.Z, 5)]])
    return r


def releve(ids):
    import gdl_mur_rideau as MR
    out = []
    for i in ids:
        o = sc.doc.Objects.FindId(i)
        if o is None:
            continue
        a, morceaux = o.Attributes, []
        if isinstance(o, B["rdo"].InstanceObject):
            xf = o.InstanceXform
            morceaux = dedans(o.InstanceDefinition, xf)
        else:
            morceaux = [(o.Geometry.Duplicate(), a, rg.Transform.Identity)]
        fs, mats, calques = [], [], []
        for g, at, xf in morceaux:
            m = _matiere(at)
            calques.append(sc.doc.Layers[at.LayerIndex].FullPath)
            for f in faces(g, xf):
                fs.append(f)
                mats.append(m)
        P = [p for f in fs for p in f]
        if P:
            out.append({"role": a.GetUserString(MR.MR_ROLE) or "", "boite": [min(p[q] for p in P) for q in range(3)] + [max(p[q] for p in P) for q in range(3)],
                        "faces": fs, "mats": mats, "coupes": coupes(o), "calque": sc.doc.Layers[a.LayerIndex].FullPath, "calques": sorted(set(calques))})
    return out


def apercu(brep, reglages):
    """Ce que l'aperçu de la fenêtre dessine, ouverte sur les réglages par défaut puis réglée : segments en mètres."""
    import gdl_mur_rideau as MR
    face = brep.Faces[0]
    spec = curiosity._spec_mur_rideau("")
    v = curiosity.core.defaults_of(spec["tabs"], spec["general"])
    srf = MR.orienter(face, v.get("inverser"), v.get("permuter"))
    f = MR._apercu(srf, K, face) if MR._apercu.__code__.co_argcount > 2 else MR._apercu(srf, K)
    v.update(reglages)
    r = []
    for c, _rgb, quoi in f(v):
        a, b = c.PointAtStart, c.PointAtEnd
        r.append([quoi] + [round(x, 3) for x in (a.X, a.Y, a.Z, b.X, b.Y, b.Z)])
    return r, schema(f, v)


def schema(f, v):
    """Le schéma coté de l'onglet Trame, tel que la fenêtre le dessine, et les réglages qu'elle masque."""
    import gdl_mur_rideau as MR
    s = MR.options_spec(MR.composants(), f, sc.doc)
    if "sans_effet" not in s["habillage"](s):
        return None
    h = s["habillage"](s)
    return {"dessin": h["schemas"]["Trame"](v, 470, 170), "masques": sorted(h["sans_effet"](v))}


def aplomb(oid):
    """Garde-corps à barreaux en facettes : plus grand écart en plan, en mètres, entre l'axe d'un barreau et la main courante ;
    tel qu'il est posé, puis avec les réglages d'un garde-corps d'avant la 0.5.2 (sans la courbe exacte)."""
    import gdl_garde_corps as G
    v = json.loads(sc.doc.Objects.FindId(oid).Attributes.GetUserString(curiosity.core.USER_PARAMS))
    out, metres = [], rg.Transform.Scale(rg.Point3d.Origin, K)        # build rend des mètres, faces() attend l'unité du document
    for sans in ((), ("courbe_exacte",)):
        role = {}
        for x in G.build(dict((n, q) for n, q in v.items() if n not in sans)):
            g, r = x[0], x[2]
            if isinstance(g, rg.InstanceReferenceGeometry):
                fs = [f for q, _a, xf in dedans(sc.doc.InstanceDefinitions.FindId(g.ParentIdefId), rg.Transform.Multiply(metres, g.Xform)) for f in faces(q, xf)]
            else:
                fs = faces(g.Duplicate(), metres)
            role.setdefault(r, []).append(fs)
        bords = [(a, b) for fs in role["main_courante"] for f in fs for a, b in zip(f, f[1:] + f[:1])]
        pire = 0.0
        for fs in role["barreau"]:
            P = [p for f in fs for p in f]
            x, y = [(min(p[i] for p in P) + max(p[i] for p in P)) / 2 for i in (0, 1)]
            d = []
            for a, b in bords:
                ux, uy = b[0] - a[0], b[1] - a[1]
                t = max(0.0, min(1.0, ((x - a[0]) * ux + (y - a[1]) * uy) / (ux * ux + uy * uy or 1.0)))
                d.append(math.hypot(a[0] + t * ux - x, a[1] + t * uy - y))
            pire = max(pire, min(d))
        out.append([len(role["barreau"]), pire])
    return out


def main():
    with io.open(CAS, encoding="utf-8") as f:
        cas = json.load(f)
    B["preparer"]()
    res = {}
    for c in cas:
        try:
            if c.get("surface") == "arc":      # garde-corps à barreaux sur un arc ouvert de 2,2 m de rayon
                q = [rg.Point3d(2.2 * K * math.cos(a), 2.2 * K * math.sin(a), 0) for a in (0.0, 2.3, 4.6)]
                oid = sc.doc.Objects.AddCurve(rg.ArcCurve(rg.Arc(q[0], q[1], q[2])))
                res[c["nom"]] = {"pieces": [], "apercu": [], "aplomb": aplomb(curiosity.poser(c["outil"], oid, **dict((str(k), v) for k, v in c["reglages"].items()))[0])}
            elif "outil" in c:                 # garde-corps, sur une droite de 6 m
                oid = sc.doc.Objects.AddCurve(rg.LineCurve(rg.Point3d.Origin, rg.Point3d(6 * K, 0, 0)))
                ids = curiosity.poser(c["outil"], oid, **dict((str(k), v) for k, v in c["reglages"].items()))
                import gdl_garde_corps as G
                rouvert = [p.default for _t, ps in G.spec()["tabs"] for p in ps if p.name == "vitrage"]
                res[c["nom"]] = {"pieces": releve(ids), "apercu": [], "rouvert": rouvert[0]}
            elif c["surface"] == "courbe":
                oid = sc.doc.Objects.AddCurve(rg.LineCurve(rg.Point3d.Origin, rg.Point3d(6 * K, 0, 0)))
                try:
                    curiosity.poser("mur-rideau", oid)
                    res[c["nom"]] = {"refus": None}
                except curiosity.Erreur as ex:
                    res[c["nom"]] = {"refus": True}
            else:
                b = surface(c["surface"]).ToBrep()
                oid = sc.doc.Objects.AddBrep(b)
                reg = dict((str(k), v) for k, v in c["reglages"].items())
                outil = str("mur-rideau" + (":" + c["variante"] if c.get("variante") else ""))
                if "sans" in c:                # mur déjà posé, sans les réglages nommés : une mise à jour ne doit rien y changer
                    import gdl_mur_rideau as MR
                    s = MR.orienter(b.Faces[0], None, None)
                    opt = curiosity.core.defaults_of(*(lambda q: (q["tabs"], q["general"]))(curiosity._spec_mur_rideau("")))
                    opt.update(reg)
                    for n in c["sans"]:
                        opt.pop(n, None)
                    MR.sources(opt)
                    _m, _c, ids = MR.construire(sc.doc, s, opt, "%s|0" % oid, None, b.Faces[0], MR.R.loi(MR.lois(opt)))
                    res[c["nom"]] = {"pieces": releve(ids), "apercu": []}
                    r, raison = MR.refaire_blocs(sc.doc, sc.doc.Objects.FindId(ids[0]))
                    ids = [o.Id for o in MR.pieces_du_mur(sc.doc, sc.doc.Objects.FindId(r).Attributes.GetUserString(MR.MR_ID))]
                    res[c["nom"]]["refait"] = releve(ids)
                    for i in ids:
                        sc.doc.Objects.Delete(i, True)
                    continue
                if "ranges" in c:              # mur déjà posé : ses réglages rangés, tels quels, puis « mettre à jour depuis les blocs »
                    import gdl_mur_rideau as MR
                    s = MR.orienter(b.Faces[0], reg.get("inverser"), reg.get("permuter"))
                    opt = curiosity.core.defaults_of(*(lambda q: (q["tabs"], q["general"]))(curiosity._spec_mur_rideau("")))
                    for n in list(opt):            # ce qu'un mur d'avant la 0.5.3 ne connaît pas
                        if n not in c["ranges"]:
                            del opt[n]
                    opt.update(reg)
                    MR.sources(opt)
                    _m, _c, ids = MR.construire(sc.doc, s, opt, "%s|0" % oid, None, b.Faces[0], MR.R.loi(MR.lois(opt)))
                    res[c["nom"]] = {"pieces": releve(ids), "apercu": []}
                    r, raison = MR.refaire_blocs(sc.doc, sc.doc.Objects.FindId(ids[0]))
                    ids = [o.Id for o in MR.pieces_du_mur(sc.doc, sc.doc.Objects.FindId(r).Attributes.GetUserString(MR.MR_ID))]
                    res[c["nom"]]["refait"] = releve(ids)
                    for i in ids:
                        sc.doc.Objects.Delete(i, True)
                    continue
                if "avant" in c:
                    ids = curiosity.poser(outil, oid, **dict((str(k), v) for k, v in c["avant"].items()))
                    ids = curiosity.modifier(ids[0], **reg)
                else:
                    ids = curiosity.poser(outil, oid, **reg)
                trait, dessin = apercu(b, reg)
                res[c["nom"]] = {"pieces": releve(ids), "apercu": trait, "schema": dessin}
                for i in ids:
                    sc.doc.Objects.Delete(i, True)
        except Exception:
            res[c["nom"]] = {"echec": "%r" % traceback.format_exc()}
    with io.open(SORTIE, "wb") as f:           # ensure_ascii : IronPython échoue sur un nom accentué
        f.write((u"%s" % json.dumps(res, ensure_ascii=False)).encode("utf-8"))


main()
