# -*- coding: utf-8 -*-
"""Planche d'images de l'outil Fenêtre : chaque courbe d'essai sur un mur droit, et quelques-unes sur un mur de 6 m de rayon.

    python3 -B tools/planche_fenetres.py <dossier de sortie>        une page planche.html et ses images

Les pièces sont celles du vrai générateur (RhinoCommon, sans ouvrir Rhino) ; le mur est percé et rendu par Blender. Demande Rhino 9 et Blender."""
from __future__ import division, print_function
import base64
import html
import io
import json
import math
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"


def rouler(p, y0, r):
    """Point développé -> point sur le mur courbe de rayon r (centre en x = 0, y = y0 - r) ; r négatif : l'inverse."""
    if r > 0:
        a, q = p[0] / r, r + p[1] - y0
        return q * math.sin(a), y0 - r + q * math.cos(a), p[2]
    r = -r
    return r * math.atan2(p[0], p[1] - y0 + r), math.hypot(p[0], p[1] - y0 + r) - r + y0, p[2]


def dans_blender(fichier):
    import bmesh
    import bpy
    import mathutils
    with io.open(fichier, encoding="utf-8") as f:
        lot = json.loads(f.read())
    for s in lot["scenes"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", 32, True
        sc.render.threads_mode, sc.render.threads = "FIXED", 2
        sc.render.resolution_x, sc.render.resolution_y = 560, 560
        sc.view_settings.view_transform = "Standard"
        sc.world = bpy.data.worlds.new("m")
        sc.world.use_nodes = True
        fond = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
        fond.inputs[0].default_value, fond.inputs[1].default_value = (0.86, 0.91, 0.97, 1), 0.75

        def matiere(rgb, alpha=1.0, rude=0.45):
            m = bpy.data.materials.new("m")
            m.use_nodes = True
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Base Color"].default_value = [(c / 255.0) ** 2.2 for c in rgb] + [1]
            b.inputs["Roughness"].default_value, b.inputs["Alpha"].default_value = rude, alpha
            return m

        def objet(d, m, rayon=0.0):
            """Maillage des côtés d'une pièce, refermé d'après ses propres bords : le mailleur de Rhino, hors de Rhino, saute les faces découpées.
            rayon : pièce qui suit un mur courbe ; refermée à plat, puis enroulée."""
            b = bmesh.new()
            V = [b.verts.new(rouler(v, s["y0"], -rayon) if rayon else v) for v in d["v"]]
            for f in d["f"]:
                try:
                    b.faces.new([V[i] for i in f])
                except ValueError:                       # face déjà là, ou réduite à un trait
                    pass
            bmesh.ops.remove_doubles(b, verts=b.verts, dist=0.00005)
            bmesh.ops.dissolve_degenerate(b, edges=b.edges, dist=0.00001)
            bords = [e for e in b.edges if e.is_boundary]
            suite, boucles = {}, []
            for e in bords:
                for v in e.verts:
                    suite.setdefault(v, []).append(e.other_vert(v))
            reste = set(suite)
            while reste:
                v = reste.pop()
                L = [v]
                while True:
                    w = next((w for w in suite[L[-1]] if w in reste), None)
                    if w is None:
                        break
                    reste.discard(w)
                    L.append(w)
                boucles.append(L)
            for y in sorted(set(round(L[0].co.y, 3) for L in boucles)):       # une face par profondeur, avec ses trous
                G = [L for L in boucles if round(L[0].co.y, 3) == y]
                plats = [v for L in G for v in L]
                for t in mathutils.geometry.tessellate_polygon([[mathutils.Vector((v.co.x, v.co.z, 0)) for v in L] for L in G]):
                    try:
                        b.faces.new([plats[i] for i in t])
                    except ValueError:
                        pass
            if rayon:
                xs = [v.co.x for v in b.verts]
                x = min(xs) + 0.02
                while x < max(xs):
                    bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(x, 0, 0), plane_no=(1, 0, 0))
                    x += 0.02
                for v in b.verts:
                    v.co = rouler(v.co, s["y0"], rayon)
            bmesh.ops.recalc_face_normals(b, faces=b.faces)
            ouverts = sum(1 for e in b.edges if not e.is_manifold)
            if ouverts:
                print("OUVERT", s["image"], ouverts)
            for f in b.faces:
                f.smooth = True
            for e in b.edges:
                e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.4)
            me = bpy.data.meshes.new("o")
            b.to_mesh(me)
            b.free()
            me.materials.append(m)
            o = bpy.data.objects.new("o", me)
            sc.collection.objects.link(o)
            return o
        plan = s["mur"]
        k = len(plan)
        mur = {"v": [[x, y, z] for z in (s["bas"], s["haut"]) for x, y in plan],
               "f": [list(range(k))[::-1], list(range(k, 2 * k))] + [[i, (i + 1) % k, k + (i + 1) % k, k + i] for i in range(k)]}
        mur = objet(mur, matiere((214, 203, 186), rude=0.9))
        for t in s["trous"]:
            o = objet(t, mur.data.materials[0], s["rayon_trou"])
            m = mur.modifiers.new("t", "BOOLEAN")
            m.operation, m.solver, m.object = "DIFFERENCE", "EXACT", o
            bpy.context.view_layer.update()
            me = bpy.data.meshes.new_from_object(mur.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            mur.modifiers.clear()
            b = bmesh.new()                              # les arêtes vives se perdent dans le booléen
            b.from_mesh(me)
            for e in b.edges:
                e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.4)
            b.to_mesh(me)
            b.free()
            mur.data = me
            bpy.data.objects.remove(o)
        for p in s["pieces"]:
            verre = p["role"] == "vitrage"
            objet(p["maillage"], matiere(p["couleur"], 0.35 if verre else 1.0, 0.05 if verre else 0.45), s["rayon"])
        for nom, rot, force in (("s", s["soleil"], 2.6),):
            l = bpy.data.lights.new(nom, "SUN")
            l.energy, l.angle = force, 0.06
            o = bpy.data.objects.new(nom, l)
            o.rotation_euler = mathutils.Vector(rot).to_track_quat("-Z", "Y").to_euler()
            sc.collection.objects.link(o)
        cam = bpy.data.cameras.new("c")
        cam.lens = 60
        o = bpy.data.objects.new("c", cam)
        o.location = s["oeil"]
        o.rotation_euler = (mathutils.Vector(s["cible"]) - mathutils.Vector(s["oeil"])).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        sc.camera = o
        sc.render.filepath = s["image"]
        bpy.ops.render.render(write_still=True)


def main():
    sys.dont_write_bytecode = True
    sys.path[:0] = [os.path.join(ROOT, "rhino"), ICI]
    import fenetre_contour as C
    import fenetre_mur as M
    import hors_rhino
    from test_fenetre_courbe import COURBES
    sortie = os.path.abspath(sys.argv[1])
    travail = os.path.join(sortie, "travail")
    if not os.path.isdir(travail):
        os.makedirs(travail)
    c = dict(COURBES)
    E = [(n, c[n], "", "plane", "axe") for n in ("rond", "ovale", u"carré arrondi", u"rectangle arrondi", "goutte", "feuille", "galet", "courbe libre", "rectangle", "cintre", "anse",
                                                 u"contour à creux")]
    E += [(n, c[n], "arc 6", ch, pe) for n in ("rond", u"carré arrondi", "goutte", u"contour à creux") for ch, pe in (("plane", "axe"), ("suit", "normal"))]
    VARIANTES = [(n, d) for n in ("courbe libre", u"contour à creux") for d in ("inscrit", "fixe")]
    TITRES = {"inscrit": u"montants entiers", "fixe": u"fixe, sans découpage"}
    E = [e + ("auto",) for e in E] + [(n, c[n], "", "plane", "axe", d) for n, d in VARIANTES]
    L = []
    for i, (n, b, g, ch, pe, dec) in enumerate(E):
        x0, y0, x1, y1 = C.boite(b)
        reg = {"forme": "courbe", "contour": C.coder(C.deplacer(C.orienter(b), -(x0 + x1) / 2, -y0)), "guide": g, "chassis": ch, "percement": pe, "mur": 0.3, "decoupage": dec}
        L.append({"nom": n, "reglages": reg, "image": True})
    parts = []
    for i in range(4):
        e, s = [os.path.join(travail, "%s%d.json" % (q, i)) for q in "es"]
        with io.open(e, "w", encoding="utf-8") as f:
            f.write(u"" + json.dumps({"fenetres": L[i::4], "relues": []}))
        parts.append((s, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "fenetre_courbe.py"), ROOT, e, s])))
    vus = [None] * len(L)
    for i, (s, p) in enumerate(parts):
        if p.wait():
            raise SystemExit("la partie Rhino a échoué")
        with io.open(s, encoding="utf-8") as f:
            vus[i::4] = json.loads(f.read())["fenetres"]
    scenes = []
    for i, (e, v) in enumerate(zip(L, vus)):
        r = M.normaliser(e["reglages"])
        x0, _y, x1, h = C.boite(C.decoder(r["contour"]))
        a, g = max(x1 - x0, h) / 2 + 0.35, M.Guide(r["guide"])
        S = [g.en(-a + 2 * a * j / 160.0) for j in range(161)] if r["guide"] else [((-a, 0), (0, 1)), ((a, 0), (0, 1))]
        q = r["retrait"]
        dehors = [(p[0], p[1] + q) for p, _n in S]
        dedans = [(p[0] - n[0] * r["mur"], p[1] - n[1] * r["mur"] + q) for p, n in S]
        d = 4.3 * a
        suit = 6.0 if e["reglages"]["chassis"] == "suit" else 0.0
        scenes.append({"y0": q, "rayon": suit, "rayon_trou": suit, "mur": dehors + dedans[::-1], "bas": h / 2 - a, "haut": h / 2 + a, "trous": v["trou_maillage"], "pieces": v["pieces"], "image": os.path.join(travail, "%02d.png" % i),
                       "oeil": [-0.42 * d, -0.9 * d, h / 2 + 0.16 * d], "cible": [0, -0.1, h / 2], "soleil": [0.55, 0.6, -0.75]})
    P = []
    for i in range(4):
        f = os.path.join(travail, "b%d.json" % i)
        with io.open(f, "w", encoding="utf-8") as g:
            g.write(u"" + json.dumps({"scenes": scenes[i::4]}))
        P.append(subprocess.Popen([BLENDER, "-b", "--factory-startup", "-noaudio", "-P", os.path.abspath(__file__), "--", f], stdout=subprocess.PIPE, stderr=subprocess.STDOUT))
    for p in P:
        dit = p.communicate()[0].decode("utf-8", "replace")
        print("\n".join(l for l in dit.splitlines() if "OUVERT" in l or "Error" in l or "Traceback" in l))
        if "OUVERT" in dit or "Traceback" in dit or p.returncode:
            raise SystemExit("planche non faite : une pièce est restée ouverte, ou Blender a échoué")
    cartes = []
    for i, (e, v, s) in enumerate(zip(E, vus, scenes)):
        with io.open(s["image"], "rb") as f:
            img = base64.b64encode(f.read()).decode("ascii")
        fixes = []
        for _c, t, raison in v["raisons"]:
            if t == "fixe" and raison and raison not in fixes and raison not in v["solution"]:
                fixes.append(raison)
        titre = e[0][0].upper() + e[0][1:] + (u"" if not e[2] else u", châssis plan" if e[3] == "plane" else u", châssis qui suit le mur") + (u", " + TITRES[e[5]] if e[5] in TITRES else u"")
        dit = u"".join(u"<p class=f>Fixe : %s</p>" % html.escape(x) for x in fixes) + u"".join(u"<p class=n>%s</p>" % html.escape(x) for x in v["constats"])
        cartes.append(u"<figure><img src='data:image/png;base64,%s' alt=''><figcaption><h3>%s</h3><p>%s</p>%s</figcaption></figure>" % (
            img, html.escape(titre), html.escape(v["solution"][0].upper() + v["solution"][1:]), dit))
    page = (u"<!doctype html><html lang=fr><meta charset=utf-8><title>Fenêtre d'après une courbe</title><style>body{margin:32px;font:14px/1.4 -apple-system,Helvetica,sans-serif;color:#222;"
            u"background:#fff}h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:28px 0 12px}div{display:grid;grid-template-columns:repeat(4,1fr);gap:20px}figure{margin:0}img{width:100%%;"
            u"display:block}h3{font-size:15px;margin:8px 0 2px}p{margin:0 0 3px}.f{color:#555}.n{color:#8a4b00}</style><h1>Fenêtre d'après une courbe</h1><p>Vues de l'intérieur. Pièces faites par "
            u"le générateur, sans ouvrir Rhino ; mur percé et rendu par Blender. L'ouverture est celle que l'outil propose sans réglage, sauf en dernière ligne.</p><h2>Mur droit</h2><div>%s</div><h2>Mur de 6 m de "
            u"rayon</h2><div>%s</div><h2>Autres découpages, au choix dans la fenêtre d'options</h2><div>%s</div></html>") % (
        u"".join(cartes[:12]), u"".join(cartes[12:-len(VARIANTES)]), u"".join(cartes[-len(VARIANTES):]))
    with io.open(os.path.join(sortie, "planche.html"), "w", encoding="utf-8") as f:
        f.write(page)
    print("Planche : %d fenêtres, %s" % (len(cartes), os.path.join(sortie, "planche.html")))


if __name__ == "__main__":
    if "--" in sys.argv:
        dans_blender(sys.argv[sys.argv.index("--") + 1])
    else:
        main()
