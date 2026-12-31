# -*- coding: utf-8 -*-
"""Les pièces du tour enregistrées comme blocs, puis employées par le garde-corps, les pieds et la moulure, avec le vrai RhinoCommon.

    python3 -B tools/hors_rhino.py tools/hors_rhino/tour.py <dossier du code>          lancé par tools/test_tour.py --pose

Vérifie : maillages acceptés et fermés, échelle, pied à z = 0 et axe à l'origine ; un balustre plus haut garde ses dés au micron ; un bloc dessiné
s'étire comme avant ; modifier la pièce refait les objets posés ; une retouche à la main est gardée ; un nom déjà pris est refusé.
Les balayages de la moulure ne marchent pas hors de Rhino : seul son profil est contrôlé ici."""
from __future__ import division, print_function
import os
import sys
import traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sans_eto  # noqa: F401
import Rhino
CODE = sys.argv[1]
sys.path[:0] = [os.path.join(CODE, "rhino"), CODE]
import scriptcontext as sc
sc.doc = doc = Rhino.RhinoDoc.CreateHeadless(None)
UNITE = {"cm": (Rhino.UnitSystem.Centimeters, 100.0), "mm": (Rhino.UnitSystem.Millimeters, 1000.0), "m": (Rhino.UnitSystem.Meters, 1.0)}
u = sys.argv[2] if len(sys.argv) > 2 else "cm"
doc.ModelUnitSystem, K = UNITE[u]
doc.ModelAbsoluteTolerance = 1e-5 * K
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import gdl_bloc_source as BS
import gdl_core as core
import gdl_garde_corps as GC
import gdl_moulure as MO
import gdl_pieds as PI
import gdl_repartition as R
import gdl_tour_bloc as B
import tour_plan as T

fautes = []


def dit(ok, quoi):
    print((u"  ok      " if ok else u"  FAUTE   ") + quoi)
    if not ok:
        fautes.append(quoi)


def ferme(m):
    """Maillage fermé une fois ses arêtes vives ressoudées, et tourné vers le dehors."""
    S, F = T.souder([(q.X / K, q.Y / K, q.Z / K) for q in m.Vertices.ToPoint3dArray()],
                    [(f.A, f.B, f.C, f.D) if f.IsQuad else (f.A, f.B, f.C) for f in m.Faces])
    return T.aretes_libres(F) == 0 and T.volume(S, F) > 0


def trouve(nom):
    return doc.InstanceDefinitions.Find(nom)


def boite(d):
    return R.boite(d, K)


def sommets(d):
    return [(p.X / K, p.Y / K, p.Z / K) for o in d.GetObjects() for p in o.Geometry.Vertices.ToPoint3dArray()]


def carres(d):
    """Hauteurs des sommets portés par les dés : ceux qui sont sur la face x = demi-côté, au bas et au haut de la pièce."""
    P = sommets(d)
    m = max(p[0] for p in P)
    return sorted(set(round(p[2], 5) for p in P if abs(p[0] - m) < 1e-6))


def poser(spec, vals):
    v = core.defaults_of(spec["tabs"], spec["general"])
    v.update(vals)
    v = spec["constrain"](v)
    idx, _n = core.ensure_definition(doc, spec, v)
    a = rdo.ObjectAttributes()
    core._tag(a, spec, v)
    return doc.Objects.AddInstanceObject(idx, rg.Transform.Identity, a), v


def enfants(oid, debut=u""):
    return [o for o in doc.Objects.FindId(oid).InstanceDefinition.GetObjects() if isinstance(o, rdo.InstanceObject)
            and (o.InstanceDefinition.Name or u"").startswith(debut)]


try:
    print(u"== Chaque modèle devient un bloc (%s)" % u)
    for cle, nom, _e in T.MODELES:
        if cle == "corniche":
            continue
        s, m = B.enregistrer(doc, nom, B.recette(T.modele(cle)))
        d = trouve(nom)
        gs = [o.Geometry for o in d.GetObjects()]
        bb, faces = boite(d), sum(g.Faces.Count for g in gs)
        h = T.piece(T.modele(cle)).hauteur
        tri = sum(g.Faces.TriangleCount for g in gs)
        dit(s == u"bloc:" + nom and all(g.IsValid and ferme(g) for g in gs) and abs(bb.Min.Z) < 1e-6 and abs(bb.Max.Z - h) < 1e-5 and
            abs(bb.Min.X + bb.Max.X) < 2e-3 and faces <= B.FACES_MAX and B.lire(d) is not None,
            u"%s : %d faces dont %d triangles, %.3f m" % (nom, faces, tri, bb.Max.Z))

    print(u"== Un balustre plus haut garde ses dés")
    d0 = trouve(u"Balustre à poire")
    d1 = B.a_hauteur(doc, d0, 1.10)
    c0, c1 = carres(d0), carres(d1)
    dit(abs(boite(d1).Max.Z - 1.10) < 1e-5, u"il mesure 1,10 m")
    # hauteur du dé du bas et du dé du haut : mêmes cotes, le reste s'allonge
    bas = lambda c: max(z for z in c if z < 0.3)
    haut = lambda c, h: h - min(z for z in c if z > h - 0.3)
    dit(abs(bas(c0) - bas(c1)) < 1e-5 and abs(haut(c0, boite(d0).Max.Z) - haut(c1, 1.10)) < 1e-5, u"dé du bas %.3f, dé du haut %.3f, comme avant" % (bas(c1), haut(c1, 1.10)))
    dit(B.a_hauteur(doc, d0, 0.90) is not None and B.a_hauteur(doc, d0, 1.10).Id == d1.Id, u"la même hauteur reprend la même définition")

    print(u"== Garde-corps")
    boitebrep = rg.Box(rg.Plane.WorldXY, rg.Interval(-0.02 * K, 0.02 * K), rg.Interval(-0.02 * K, 0.02 * K), rg.Interval(0, 0.5 * K)).ToBrep()
    doc.InstanceDefinitions.Add(u"Barre dessinée", "", rg.Point3d.Origin, [boitebrep], [rdo.ObjectAttributes()])
    for src, nom in ((u"bloc:Balustre à poire", u"balustres du tour"), (u"bloc:Barre dessinée", u"bloc dessiné")):
        vals = {"courbe": [[0, 0, 0], [3.0, 0, 0]], "barreau_src": src, "poteau_src": u"bloc:Poteau à bouton", "panneau_src": R.SANS, "main_courante_src": R.SANS,
                "lisse_src": R.SANS, "hauteur": 1.0}
        GC._ranger_courbe(vals, rg.LineCurve(rg.Point3d.Origin, rg.Point3d(3.0 * K, 0, 0)), [rg.Point3d.Origin, rg.Point3d(3.0, 0, 0)], K)
        try:
            oid, v = poser(GC.spec("Barreaux"), vals)
        except Exception:
            print(traceback.format_exc())
            dit(False, nom)
            continue
        tous = enfants(oid)
        bal = [o for o in tous if (o.InstanceDefinition.Name.startswith(u"Curiosity élément Profil Balustre") if "tour" in nom else o.InstanceDefinition.Name == u"Barre dessinée")]
        ech = [o.InstanceXform[2, 2] for o in bal]
        zs = [o.Geometry.GetBoundingBox(True) for o in bal]
        if "tour" in nom:
            garde = oid
            axes = sorted(o.InstanceXform[0, 3] / K for o in bal)
            col = B.largeur_mini(trouve(u"Balustre à poire"))
            pas = max(b - a for a, b in zip(axes, axes[1:]) if b - a < 0.2)
            dit(0.015 < col < 0.03 and pas - col <= 0.1101, u"vide au col de %.1f cm, entraxe %.1f cm, col de %.1f cm" % (100 * (pas - col), 100 * pas, 100 * col))
            dit(len(bal) > 15 and all(abs(e - 1.0) < 1e-9 for e in ech), u"%s : %d posés, aucun n'est étiré" % (nom, len(bal)))
        else:
            dit(len(bal) > 15 and all(abs(e - 1.0) > 0.1 for e in ech), u"%s : %d posés, étirés comme avant" % (nom, len(bal)))

    print(u"== Pieds de table")
    vals = {"contour": {"pts": [[0, 0], [1.6, 0], [1.6, 0.8], [0, 0.8]], "forme": "polygone", "z": 0.0}, "pied_modele": "fuseau", "pied_hauteur": 0.75,
            "pied_plateau": "plateau", "pied_etat": 4}
    s = PI.spec()
    v = PI.contraindre(dict(core.defaults_of(s["tabs"], s["general"]), **dict(vals, pied_source=u"bloc:Pied de table à poire")), "pied_source")
    dit(v["pied_modele"] == "bloc" and v["pied_hauteur"] == 0.75, u"choisir un bloc garde la hauteur de la table")
    table, v = poser(s, v)
    pieds = enfants(table, u"Curiosity élément Profil Pied")
    b = [o.InstanceDefinition for o in pieds]
    dit(len(pieds) == 4 and all(abs(o.InstanceXform[2, 2] - 1.0) < 1e-6 for o in pieds), u"%d pieds, à la hauteur sans étirer" % len(pieds))
    bb = rg.BoundingBox.Empty
    for o in pieds:
        q = boite(o.InstanceDefinition)
        q.Transform(rg.Transform.Scale(rg.Point3d.Origin, K))
        q.Transform(o.InstanceXform)
        bb.Union(q)
    dit(bb.Min.X > -1e-3 * K and bb.Max.X < 1.601 * K and abs(bb.Min.Z + 0.75 * K) < 1e-3 * K, u"sous le plateau, au sol")
    dit(PI.contraindre(dict(v, pied_modele="rond"), "pied_modele")["pied_source"] == "", u"choisir un modèle retire le bloc")

    print(u"== Modifier la pièce refait ce qui l'emploie")
    es = T.grossir(T.modele("double"), 1.1)
    avant = [doc.Objects.FindId(garde).InstanceDefinition.Name, doc.Objects.FindId(table).InstanceDefinition.Name]
    src, m = B.enregistrer(doc, u"Balustre à poire", B.recette(es))
    o = doc.Objects.FindId(garde)
    dit(src and o is not None and o.InstanceDefinition.Name != avant[0] and u"1 objet refait" in m, u"garde-corps refait : %s" % m)
    dit(doc.Objects.FindId(table).InstanceDefinition.Name == avant[1], u"la table, qui ne l'emploie pas, n'a pas bougé")
    noms = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and (d.Name or u"").startswith(u"Curiosity élément Profil Balustre à poire")]
    dit(len(noms) == 1, u"les anciennes tailles sont retirées (%d reste)" % len(noms))
    dit(len(enfants(garde, u"Curiosity élément Profil Balustre")) > 15, u"les nouveaux balustres sont là")

    print(u"== Ce qui appartient à l'utilisateur est gardé")
    src, m = B.enregistrer(doc, u"Barre dessinée", B.recette(es))
    dit(src == "" and trouve(u"Barre dessinée").GetObjects()[0].Geometry.GetType().Name == "Brep", u"nom déjà pris : %s" % m)
    d = trouve(u"Fuseaux et bagues")
    g, a = d.GetObjects()[0].Geometry.Duplicate(), d.GetObjects()[0].Attributes.Duplicate()
    g.Transform(rg.Transform.Scale(rg.Plane.WorldXY, 1.2, 1.0, 1.0))
    doc.InstanceDefinitions.ModifyGeometry(d.Index, [g], [a])
    d = trouve(u"Fuseaux et bagues")
    dit(B.lire(d) is None and B.a_hauteur(doc, d, 1.2) is None, u"bloc retouché à la main : traité comme un bloc dessiné")
    dit(B.enregistrer(doc, u"Fuseaux et bagues", B.recette(es))[0] == "", u"et le tour ne l'écrase pas")

    print(u"== Profil de corniche")
    for cle in ("corniche", "poire"):
        r = B.recette(T.modele(cle), usage=B.EXTRUSION)
        s, m = B.enregistrer(doc, u"Profil " + cle, r)
        d = trouve(u"Profil " + cle)
        g = d.GetObjects()[0].Geometry
        bb = boite(d)
        dit(bool(s) and g.IsValid and ferme(g) and abs(bb.Min.Y) < 1e-6 and abs(bb.Min.Z) < 1e-6 and abs(bb.Max.X - B.ECHANTILLON) < 1e-6 and B.lire(d) is not None,
            u"%s : solide fermé, %.3f de saillie, %.3f de haut" % (cle, bb.Max.Y, bb.Max.Z))
        dit(B.a_hauteur(doc, d, 1.0) is None, u"%s : pas proposé comme balustre refait" % cle)
        segs = MO._profil_du_tour(doc, s)
        import gdl_corniches as CO
        p = CO.ProfilLibre(segs, 1.0)
        fins = [(q[1], q[-1]) if q[0] == "l" else (q[2], q[-1]) for q in p.unite]
        joint = all(abs(a[1][i] - b[0][i]) < 2e-5 for a, b in zip(fins, fins[1:] + fins[:1]) for i in (0, 1))
        dit(joint and len(segs) < 90, u"%s : profil à balayer fermé, %d morceaux" % (cle, len(segs)))
except Exception:
    print(traceback.format_exc())
    fautes.append("exception")
print(u"Bilan : %d faute(s)" % len(fautes))
