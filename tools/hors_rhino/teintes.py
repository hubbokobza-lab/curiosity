# -*- coding: utf-8 -*-
# ruff: noqa: F821  (noms définis par banc.py)
"""Teinte libre et image posées pour de bon, réglage par réglage, avec le vrai RhinoCommon ; échelle de l'image mesurée sur chaque maillage.

    python3 -B tools/hors_rhino.py tools/hors_rhino/teintes.py <dossier du code> <essais.json> <sortie.json> <dossier des images>
    python3 -B tools/hors_rhino.py tools/hors_rhino/teintes.py <dossier du code> <essais.json> <sortie.json> --releve
    essais : [[outil, objet, réglage, genre], …] ; --releve : [[objet, {réglage: valeur}], …], relevé de ce qui est posé, pour comparer deux versions

Lancé par tools/test_teintes.py."""
from __future__ import division, print_function
import io
import json
import math
import os
import sys
import traceback

chemin = os.path.join(sys.argv[1], "tools", "hors_rhino", "banc.py")
with io.open(chemin, encoding="utf-8") as f:
    texte = f.read()
ARGS = sys.argv[1:]
sys.argv[1:] = ARGS[:3]
exec(compile(texte[:texte.rindex("\nmain()")], chemin, "exec"), globals())
DOSSIER = ARGS[3]
preparer()
scene = scenes()
doc, K = sc.doc, curiosity.core.unit_factor(sc.doc)
fautes, faits, mesures = [], [0], [0]


def controle(ok, quoi):
    faits[0] += 1
    if not ok:
        fautes.append(quoi)


def objets(geo, a, xf=None):
    """(géométrie, attributs) de chaque pièce posée, blocs ouverts."""
    if isinstance(geo, rg.InstanceReferenceGeometry):
        for o in doc.InstanceDefinitions.FindId(geo.ParentIdefId).GetObjects():
            for q in objets(o.Geometry, o.Attributes):
                yield q
    elif isinstance(geo, (rg.Mesh, rg.Brep, rg.Extrusion)):
        yield geo, a


def poser_fenetre(reglages):
    """Ronde, sur un mur de 30 cm ; le mur n'est pas percé, et BrepFace.ClosestPoint est remplacé : Rhino n'a ni l'un ni l'autre hors de sa fenêtre."""
    import gdl_fenetre_courbe as G
    import gdl_mur
    import gdl_mur_hote
    def face(brep, crv):
        return min(((max(abs(float(str(f.TryGetPlane(1e-6)[1].DistanceTo(p)))) for p in G._echantillons(crv, 16)), i, f) for i, f in G._faces(brep)), key=lambda q: q[:2])[::2]
    gdl_mur.mur_solide, G.face_sous = lambda b, p: (p, rg.Vector3d(0, -1, 0), 0.3 * K), face
    gdl_mur_hote.mettre_a_jour = lambda *a, **k: {}
    mur = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(4 * K, 0.3 * K, 2.8 * K))).ToBrep())
    if "mat_appui" in reglages:      # il faut un bas droit
        return G.poser_sur_courbe(doc, doc.Objects.AddCurve(rg.PolylineCurve([rg.Point3d(x * K, 0, z * K) for x, z in ((1, 0.9), (2.2, 0.9), (2.2, 2.2), (1, 2.2), (1, 0.9))])), reglages, [mur])
    c = rg.Circle(rg.Plane(rg.Point3d(2 * K, 0, 1.5 * K), rg.Vector3d(0, -1, 0)), 0.5 * K).ToNurbsCurve()
    return G.poser_sur_courbe(doc, doc.Objects.AddCurve(c), reglages, [mur])


def poser_porte(reglages):
    """Porte sur le même mur, avec les mêmes remplacements ; IsPointInside manque aussi hors de Rhino."""
    import gdl_porte as G
    poser_fenetre({})                 # met les doublures en place
    for o in list(doc.Objects):
        doc.Objects.Delete(o.Id, True)
    G._dans_le_mur = lambda *a: None
    mur = doc.Objects.AddBrep(rg.Box(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(4 * K, 0.3 * K, 2.8 * K))).ToBrep())
    c = rg.PolylineCurve([rg.Point3d(x * K, 0, z * K) for x, z in ((1, 0), (1.9, 0), (1.9, 2.1), (1, 2.1), (1, 0))])
    return G.poser_sur_courbe(doc, doc.Objects.AddCurve(c), reglages, [mur])


def poser(objet, reglages):
    outil, _s, var = objet.partition(":")
    if outil in ("TOUR", "TERRE"):
        o, entree, reg = {"TOUR": u"profil:", "TERRE": u"ceramique:"}[outil] + var, rg.Point3d(0, 0, 0), {}
    elif outil not in ("FENETRE", "PORTE"):
        o, entree, reg, _r, _m = scene(objet)
    avant = set(q.Id for q in doc.Objects)
    if outil == "FENETRE":
        poser_fenetre(reglages)
    elif outil == "PORTE":
        poser_porte(reglages)
    else:
        curiosity.poser(o, entree, **dict(reg, **reglages))
    return [q for o in doc.Objects if o.Id not in avant for q in objets(o.Geometry, o.Attributes)]


def rendu(g):
    if isinstance(g, rg.Mesh):
        return [g]
    return [m for m in (f.GetMesh(rg.MeshType.Render) for f in g.Faces) if m is not None] if isinstance(g, rg.Brep) else []


def etirement(ms, l, h):
    """Part de la surface où l'image est étirée ou serrée de plus de 45 % : l x h mètres attendus par image. Une face en biais en reçoit une
    projection, d'où la marge (racine de 2)."""
    tout = mauvais = 0.0
    for m, i in [(m, i) for m in ms for i in range(m.Faces.Count)]:
        f = m.Faces[i]
        P = [rg.Point3d(m.Vertices[j]) for j in (f.A, f.B, f.C)]
        T = [m.TextureCoordinates[j] for j in (f.A, f.B, f.C)]
        a, b = (P[1] - P[0]) / K, (P[2] - P[0]) / K
        n = rg.Vector3d.CrossProduct(a, b)
        aire = n.Length
        if aire < 1e-9:
            continue
        # dérivées de la position le long de chaque direction du plan
        x = rg.Vector3d(a)
        x.Unitize()
        y = rg.Vector3d.CrossProduct(n / aire, x)
        d = (a * x) * (b * y)
        u = [((T[1].X - T[0].X) * l, (T[2].X - T[0].X) * l), ((T[1].Y - T[0].Y) * h, (T[2].Y - T[0].Y) * h)]
        J = [(q[0] * (b * y) / d, (q[1] * (a * x) - q[0] * (b * x)) / d) for q in u]
        s2, de = sum(q * q for r in J for q in r), J[0][0] * J[1][1] - J[0][1] * J[1][0]
        r = math.sqrt(max(0.0, s2 * s2 / 4 - de * de))
        grand, petit = math.sqrt(s2 / 2 + r), math.sqrt(max(0.0, s2 / 2 - r))
        tout += aire
        if grand > 1.45 or petit < 0.55:
            mauvais += aire
    return mauvais / tout if tout else 0.0


# ce qu'il faut régler pour qu'un réglage serve ; (outil, réglage) -> réglages
AVEC = {("BANQUETTE", "couleur_coussins"): {"coussins_poses": 1}, ("CADRE", "pp_couleur"): {"pp": 1}, ("TERRE", "coulure"): {"matiere": "gres"},
        ("FENETRE", "mat_encadrement"): {"encadrement": "deux", "enc_place": "autour"}, ("FENETRE", "mat_paroi_int"): {"angle_int": 30.0},
        ("FENETRE", "mat_paroi_ext"): {"angle_ext": 15.0}, ("PORTE", "mat_vitrage"): {"decor": "vitre"}, ("COUSSIN", "tissu_passepoil"): {"passepoil": 1}, ("MAIN", "c_marches"): {"structure": "limons"},
        ("MUR-RIDEAU", "matiere_panneau_b"): {"alternance": "u"}, ("MUR-RIDEAU", "matiere_panneau_c"): {"alternance": "u", "alternance_suite": "C, A"},
        ("CUISINE", "matiere_hotte"): {"hotte_mur": "voile"}, ("TAPIS", "coul_frange"): {"franges": "deux"}}
OBJET = {("GARDE-CORPS", "fer_teinte"): u"GARDE-CORPS:fer_volutes_c"}
# image seule : un rideau et un coussin se froncent, leur tissu est déjà à l'échelle avant les plis
SOUPLES = ("COUSSIN", "RIDEAU")


def proche(a):
    """La teinte d'essai, à un cran près : deux matériaux de même teinte n'ont pas la même couleur d'objet (gdl_teintes._libre)."""
    return max(abs(a.ObjectColor.R - 30), abs(a.ObjectColor.G - 144), abs(a.ObjectColor.B - 200)) <= 9


def variante(objet, nom, teinte):
    import gdl_mobilier_pieces as mp
    sp = mp.spec(objet.partition(":")[2].partition("|")[0])
    for q in [q for _t, L in sp["tabs"] for q in L] + list(sp["general"]):
        if q.kind not in ("choice", "bool") or q.name == nom:
            continue
        for c in [x[0] for x in q.options or ()] or (0, 1):
            try:
                P = poser(objet, {nom: teinte, q.name: c})
            except Exception:
                continue
            if any(proche(a) for _g, a in P):
                return {q.name: c}
    return {}


def essai(outil, objet, nom, genre, photo):
    objet = OBJET.get((outil, nom), objet)
    avec = AVEC.get((outil, nom), {})
    if outil == "TAPIS" and nom[5:].isdigit() and nom != "coul_1":      # au-delà de la première, les laines sont dans l'image du velours
        import gdl_tapis as G
        L = len(G.MO.MODELES["persan_medaillon"]["laines"])
        v = dict(G.reglages("persan_medaillon"), **{nom: [30, 144, 200]})
        controle(int(nom[5:]) > L or (30, 144, 200) in [tuple(c) for c in G.dessin(v, 20).laines], objet + u", " + nom + u" : laine absente du dessin")
        return
    ou = u"%s, %s" % (objet, nom)
    import gdl_teintes as T
    teinte = [30, 144, 200] if genre == "color" else "teinte:1E90C8"
    P = poser(objet, dict(avec, **{nom: teinte}))
    if outil.startswith("MOBILIER") and not any(proche(a) for _g, a in P):
        avec = variante(objet, nom, teinte)      # une matière ne sert parfois qu'avec un certain piètement ou un certain décor
        P = poser(objet, dict(avec, **{nom: teinte}))
    controle(any(proche(a) for _g, a in P), ou + u" : la teinte libre n'est pas posée")
    for _g, a in P:
        if proche(a) and genre != "color":
            m = doc.Materials[a.MaterialIndex] if a.MaterialIndex >= 0 else None
            controle(m is not None and u"1E90C8" in (m.Name or u""), ou + u" : teinte libre sans son matériau")
            break
    if outil == "TAPIS":
        return
    for l, h, code in ((0.8, 0.4, T.image(photo, 80, (200, 90, 40))),):
        P = [(g, a) for g, a in poser(objet, dict(avec, **{nom: code})) if a.MaterialIndex >= 0 and (doc.Materials[a.MaterialIndex].Name or u"").startswith(u"Curiosity - Image motif")]
        controle(P, ou + u" : l'image n'est pas posée")
        if not P:
            continue
        t = doc.Materials[P[0][1].MaterialIndex].GetTexture(rdo.TextureType.PBR_BaseColor)
        controle(t is not None and os.path.isfile(t.FileName), ou + u" : matériau sans son image")
        pire = 0.0
        for g, _a in P:
            ms = rendu(g)
            if [m for m in ms if m.TextureCoordinates.Count != m.Vertices.Count]:
                controle(False, ou + u" : maillage sans coordonnées d'image")
                continue
            b = g.GetBoundingBox(True).Diagonal / K
            e = etirement(ms, l, h) if b.Length > 0.06 else 0.0      # les bouts cachés d'une pièce cintrée, une charnière : invisibles
            if e > pire:
                pire, bb = e, b
            mesures[0] += len(ms)
        controle(pire < (0.5 if outil in SOUPLES else 0.1), ou + u" : image étirée sur %.0f %% d'une pièce de %.2f x %.2f x %.2f m" % ((100 * pire,) + ((bb.X, bb.Y, bb.Z) if pire else (0, 0, 0))))


def absente():
    """Fichier disparu : l'objet se pose avec la couleur de secours."""
    import gdl_teintes as T
    code = T.image(u"/introuvable/été.jpg", 50, (91, 60, 30), 1.0)
    P = poser("CADRE:" + u"Baguette chêne", {"finition": code})
    a = [a for _g, a in P if abs(a.ObjectColor.R - 91) < 9 and abs(a.ObjectColor.G - 60) < 9]
    controle(a, u"image absente : objet refusé, ou sans couleur de secours")
    if a:
        m = doc.Materials[a[0].MaterialIndex]
        controle(u"absente" in m.Name and m.GetTexture(rdo.TextureType.PBR_BaseColor) is None, u"image absente : matériau %s" % m.Name)


def miroir():
    """Un bloc tourné ou en miroir garde les coordonnées de sa pièce : même image, même échelle."""
    import gdl_matieres as GM
    import gdl_teintes as T
    c = T.rgb(T.image(os.path.join(DOSSIER, "motif.png"), 80, (200, 90, 40)), "pierre")
    m = rg.Mesh.CreateFromBox(rg.BoundingBox(rg.Point3d(0, 0, 0), rg.Point3d(1.2 * K, 0.5 * K, 0.9 * K)), 3, 3, 3)
    m = GM.projeter(m, c, K)
    for nom, xf in (("droit", rg.Transform.Identity), ("miroir", rg.Transform.Mirror(rg.Plane.WorldYZ)), ("tourne", rg.Transform.Rotation(0.7, rg.Vector3d(1, 2, 3), rg.Point3d.Origin))):
        q = m.DuplicateMesh()
        q.Transform(xf)
        controle(etirement([q], 0.8, 0.4) < 1e-6, u"bloc %s : image étirée" % nom)


def main_releve():
    """Couleur, matériau, calque et coordonnées d'image de chaque pièce posée, et nom des blocs créés."""
    out, vus = [], set()
    for objet, reg in json.loads(io.open(ARGS[1], encoding="utf-8").read()):
        sys.stderr.write("%s %s\n" % (objet.encode("ascii", "replace"), json.dumps(reg)))
        try:
            L = []
            for g, a in poser(objet, reg):
                n = doc.Materials[a.MaterialIndex].Name if a.MaterialIndex >= 0 else ""
                uv = [round(sum(abs(float(str(t.X))) + abs(float(str(t.Y))) for t in m.TextureCoordinates), 1) for m in rendu(g)[:40]]
                L.append([[int(a.ObjectColor.R), int(a.ObjectColor.G), int(a.ObjectColor.B)], n, doc.Layers[a.LayerIndex].Name, uv])
            noms = set(d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
            out.append([objet, reg, sorted(L, key=repr), sorted(noms - vus)])
            vus |= noms
            for o in list(doc.Objects):      # un coussin tomberait sur les précédents
                doc.Objects.Delete(o.Id, True)
        except Exception:
            out.append([objet, reg, traceback.format_exc()[-300:], []])
    return out


if DOSSIER == "--releve":
    sortie = main_releve()
else:
    L = json.loads(io.open(ARGS[1], encoding="utf-8").read())
    vus = set()
    for outil, objet, nom, genre in L:
        if outil == "AUTRES":
            continue
        try:
            essai(outil, objet, nom, genre, os.path.join(DOSSIER, "motif.png"))
        except Exception:
            controle(False, u"%s, %s : %s" % (objet, nom, traceback.format_exc()[-700:]))
        vus.add((outil, nom))
    absente()
    miroir()
    sortie = {"faits": faits[0], "fautes": fautes, "dit": u"%d réglages posés avec une teinte libre et une image, %d maillages à image mesurés." % (len(vus), mesures[0])}
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"%s" % json.dumps(sortie, ensure_ascii=False, default=int))
