# -*- coding: utf-8 -*-
"""Images de contrôle des rideaux d'essai, sans Rhino : calcul de rhino/rideau_tissu.py, image par Blender en arrière-plan.

    python3 -B tools/rendu_rideau.py <dossier> [cas[:réglage=valeur,…] …]        tous les cas de tools/rideaux_essai.py sinon
Ne dit rien de ce que Rhino montrera. Blender : /Applications, ou la variable BLENDER."""
import json
import math
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get("BLENDER") or "/Applications/Blender.app/Contents/MacOS/Blender"
TEINTES = {"voilage": (0.93, 0.92, 0.89), "lin": (0.62, 0.55, 0.46), "coton": (0.75, 0.70, 0.62), "velours": (0.05, 0.13, 0.11), "occultant": (0.24, 0.26, 0.30)}


def dans_blender(fichier):
    import bpy
    from mathutils import Vector
    for c in json.load(open(fichier)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene

        def mat(n, rgb, rug=0.95, metal=0.0, alpha=1.0):
            m = bpy.data.materials.new(n)
            m.use_nodes = True
            b = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
            b.inputs["Base Color"].default_value = tuple(rgb) + (1,)
            b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value, b.inputs["Alpha"].default_value = rug, metal, alpha
            return m

        def objet(n, v, f, m, lisse=True):
            me = bpy.data.meshes.new(n)
            me.from_pydata(v, [], f)
            me.materials.append(m)
            for p in me.polygons:
                p.use_smooth = lisse
            sc.collection.objects.link(bpy.data.objects.new(n, me))
        for q in c["mailles"]:
            p = q["partie"]
            m = mat(p, c["rgb"] if p == "tissu" else (0.8, 0.78, 0.72), alpha=0.42 if c["tissu"] == "voilage" and p == "tissu" else 1.0) if p not in ("tringle", "corde") else mat(p, (0.75, 0.66, 0.5)) if p == "corde" else mat(p, (0.75, 0.55, 0.26), 0.3, 1.0)
            objet(p, q["V"], q["F"], m)
        x0, x1, y0, z1 = c["boite"]
        e = 6.0
        objet("sol", [(x0 - e, y0 - e, 0), (x1 + e, y0 - e, 0), (x1 + e, y0 + e, 0), (x0 - e, y0 + e, 0)], [(0, 1, 2, 3)], mat("sol", (0.55, 0.42, 0.30), 0.5), False)
        y = c["mur"]
        objet("mur", [(x0 - e, y, 0), (x1 + e, y, 0), (x1 + e, y, 4), (x0 - e, y, 4)], [(0, 1, 2, 3)], mat("mur", (0.82, 0.81, 0.78)), False)
        w = bpy.data.worlds.new("w")
        sc.world = w
        w.use_nodes = True
        next(q for q in w.node_tree.nodes if q.type == "BACKGROUND").inputs[1].default_value = 0.35
        s = bpy.data.lights.new("s", "AREA")
        s.energy, s.size = 170, 1.2
        o = bpy.data.objects.new("s", s)
        o.location = (x0 - 2.0, y0 - 2.2, 2.9)
        o.rotation_euler = (Vector(((x0 + x1) / 2, y0, 1.2)) - o.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        cam = bpy.data.cameras.new("c")
        o = bpy.data.objects.new("c", cam)
        cible, large = Vector(((x0 + x1) / 2, y0, z1 / 2)), max(z1 * 1.12, (x1 - x0) * 1.15)
        d = Vector(c["regard"]).normalized()
        cam.lens, cam.sensor_width = 50, 36
        o.location = cible - d * (large * 50 / 36)
        if c["zoom"]:
            o.location = Vector(((x0 + x1) / 2 - 0.2, y0, z1 - 0.28)) - d * 1.1
        if c["zoom"] == "sol":
            o.location = Vector(((x0 + x1) / 2 - 0.25, y0, 0.18)) - d * 1.35
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        sc.camera = o
        sc.render.engine = "CYCLES"
        sc.cycles.samples, sc.cycles.use_denoising = int(os.environ.get('ECHANTILLONS', 40)), True
        sc.render.resolution_x = sc.render.resolution_y = int(os.environ.get('PIXELS', 900))
        sc.view_settings.view_transform = "Standard"
        sc.render.filepath = c["sortie"]
        bpy.ops.render.render(write_still=True)


def main():
    sys.path[:0] = [ICI, os.path.join(ICI, "..", "rhino")]
    import rideau_tissu as R
    import rideaux_essai as E
    sortie, lot = os.path.abspath(sys.argv[1]), []
    if not os.path.isdir(sortie):
        os.makedirs(sortie)
    for a in sys.argv[2:] or sorted(E.CAS):
        nom, _s, r = a.partition(":")
        reg = dict(q.split("=") for q in r.split(",") if q)
        zoom, regard = reg.pop("zoom", ""), reg.pop("vue", "")
        for k in reg:
            reg[k] = type(R.DEFAUT[k])(float(reg[k])) if isinstance(R.DEFAUT[k], (int, float)) else reg[k]
        res = E.calculer(nom, R, **reg)
        P = [p for q in res["mailles"] for p in q.V]
        print("%s : %s. %s. %d faces" % (nom, R.annonce(res), R.au_sol(res), sum(len(q.F) for q in res["mailles"])))
        lot.append({"mailles": [{"partie": q.partie, "V": q.V, "F": q.F} for q in res["mailles"]], "tissu": res["reglages"]["tissu"], "rgb": TEINTES[res["reglages"]["tissu"]],
                    "boite": [min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[2] for p in P)], "mur": max(p[1] for p in P) + 0.05,
                    "regard": {"face": (0, 1, 0), "bas": (0.3, 1, -0.75), "sol": (0.35, 1, -0.55), "haut": (0.25, 0.75, -0.6)}.get(regard, (0.42, 1, -0.16)), "zoom": zoom,
                    "sortie": os.path.join(sortie, a.replace(":", "_").replace(",", "_").replace("=", "-") + ".png")})
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(lot, f)
    r = subprocess.run([BLENDER, "-b", "--factory-startup", "-noaudio", "-P", os.path.abspath(__file__), "--", "--blender", f.name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    os.remove(f.name)
    for c in lot:
        if not os.path.exists(c["sortie"]):
            sys.exit(r.stdout.decode("utf-8", "replace")[-3000:])


if "--blender" in sys.argv:
    dans_blender(sys.argv[-1])
elif __name__ == "__main__":
    main()
