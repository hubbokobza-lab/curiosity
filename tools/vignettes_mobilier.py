# -*- coding: utf-8 -*-
"""Vignettes du mobilier modelé en code, sans Rhino : géométrie construite avec tools/faux_rhino.py, image rendue par
Blender en arrière-plan, au même cadrage que tools/rhino_vignettes.py (axonométrie, fond blanc, ombre au sol).

    python3 -B tools/vignettes_mobilier.py                       les vignettes manquantes
    python3 -B tools/vignettes_mobilier.py chaise_x table_y      ces pièces-là, refaites
    … --sortie DOSSIER   ailleurs que dans rhino/vignettes ;  … --reglages pietement=luge,A=0.9   avec ces réglages (ou, pour en voir plusieurs d'un coup, clé:pietement=luge,A=0.9 clé2:…) ;  … --apercu   petit et rapide

Blender est cherché dans /Applications ou par la variable BLENDER."""
import json
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get("BLENDER") or "/Applications/Blender.app/Contents/MacOS/Blender"
COTE, PLEIN = 512, 0.80
APERCU = "--apercu" in sys.argv


def dans_blender(fichier):
    import bpy
    import math
    from mathutils import Matrix, Vector
    with open(fichier) as f:
        lot = json.load(f)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = lot["passes"]
    sc.cycles.use_denoising = True
    sc.render.threads_mode, sc.render.threads = "FIXED", 5      # laisse de la place aux autres : Rhino tourne peut-être à côté
    sc.render.resolution_x = sc.render.resolution_y = lot["cote"]
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    monde = bpy.data.worlds.new("m")
    sc.world = monde
    monde.use_nodes = True
    fond = next(n for n in monde.node_tree.nodes if n.type == "BACKGROUND")
    fond.inputs["Color"].default_value, fond.inputs["Strength"].default_value = (1, 1, 1, 1), 0.66
    sol = bpy.data.lights.new("s", "SUN")
    sol.energy, sol.angle = 1.05, 1.0
    o = bpy.data.objects.new("s", sol)
    o.rotation_euler = (math.radians(38), math.radians(-22), 0)
    sc.collection.objects.link(o)
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    mats = {}

    def lin(c):
        return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

    def matiere(k, fiche):
        if k in mats:
            return mats[k]
        m = bpy.data.materials.new(k)
        m.use_nodes = True
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        c = lin([x / 255.0 for x in fiche["rgb"]]) + [1]
        b.inputs["Base Color"].default_value = c
        b.inputs["Metallic"].default_value = fiche["metal"]
        b.inputs["Roughness"].default_value = max(0.12, fiche["rugosite"])
        if fiche["opacite"] < 1:
            b.inputs["Alpha"].default_value = fiche["opacite"]
        if fiche["reflet"] is not None:
            b.inputs["Specular IOR Level"].default_value = fiche["reflet"]
        if fiche["lumiere"]:
            b.inputs["Emission Color"].default_value = c
            b.inputs["Emission Strength"].default_value = fiche["lumiere"]
        if fiche["image"]:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(fiche["image"], check_existing=True)
            nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        mats[k] = m
        return m
    d = Vector(lot["regard"]).normalized()
    droite = d.cross(Vector((0, 0, 1))).normalized()
    haut = droite.cross(d)
    for piece in lot["pieces"]:
        faits, pts = [], []
        for m in piece["maillages"]:
            me = bpy.data.meshes.new("x")
            me.from_pydata(m["v"], [], m["f"])
            if m["t"]:
                uv = me.uv_layers.new()
                for l in me.loops:
                    uv.data[l.index].uv = m["t"][l.vertex_index]
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            if len(m["n"]) == len(me.vertices):
                me.normals_split_custom_set_from_vertices(m["n"])
            me.materials.append(matiere(m["m"], lot["matieres"][m["m"]]))
            ob = bpy.data.objects.new("x", me)
            sc.collection.objects.link(ob)
            faits.append(ob)
            pts += [Vector(v) for v in m["v"]]
        bas = min(p.z for p in pts)
        t = max((p - pts[0]).length for p in pts) * 8
        me = bpy.data.meshes.new("sol")
        me.from_pydata([(-t, -t, bas), (t, -t, bas), (t, t, bas), (-t, t, bas)], [], [(0, 1, 2, 3)])
        ob = bpy.data.objects.new("sol", me)
        ob.is_shadow_catcher = True
        sc.collection.objects.link(ob)
        faits.append(ob)
        us, vs = [p.dot(droite) for p in pts], [p.dot(haut) for p in pts]
        c = droite * ((max(us) + min(us)) / 2) + haut * ((max(vs) + min(vs)) / 2) + d * (sum(p.dot(d) for p in pts) / len(pts))
        cam.ortho_scale = max(max(us) - min(us), max(vs) - min(vs)) / PLEIN
        co.matrix_world = Matrix.Translation(c - d * t) @ Matrix((droite, haut, -d)).transposed().to_4x4()
        cam.clip_start, cam.clip_end = t * 0.01, t * 4
        sc.render.filepath = piece["sortie"]
        bpy.ops.render.render(write_still=True)
        for ob in faits:
            bpy.data.objects.remove(ob)


def preparer(demandes, sortie):
    """demandes : [(clé, réglages, chemin)] -> dictionnaire lisible par Blender."""
    sys.path.insert(0, ICI)
    import faux_rhino
    faux_rhino.installer()
    import gdl_catalogue as cat
    import gdl_matieres as mt
    import gdl_mobilier as mo
    import gdl_mobilier_pieces as mp
    lot = {"cote": 256 if APERCU else COTE, "passes": 12 if APERCU else 28, "regard": cat.REGARD, "pieces": [], "matieres": {}}
    for cle, reg, chemin in demandes:
        mod = mp if cle in mp.PIECES else mo
        geo = mod.construire(cle, dict(reg, detail=reg.get("detail", "complet")))
        ms = []
        for m, rgb, _k in geo:
            rgb = tuple(int(q) for q in rgb)
            k = "%d_%d_%d" % rgb
            if k not in lot["matieres"]:
                _nom, metal, rug, opa, lum = mt.MATERIAUX.get(rgb, ("", 0.0, 0.7, 1.0, 0.0))
                im = mt.TEXTURES.get(rgb, (None,))[0]
                lot["matieres"][k] = {"rgb": rgb, "metal": metal, "rugosite": rug, "opacite": opa, "lumiere": lum,
                                      "reflet": mt.REFLET.get(rgb), "image": os.path.join(mt.IMAGES, im) if im else None}
            ms.append({"v": [tuple(p) for p in m.Vertices.l], "f": m.Faces.l, "n": [tuple(q) for q in m.Normals.l],
                       "t": [(q.X, q.Y) for q in m.TextureCoordinates.l], "m": k})
        lot["pieces"].append({"cle": cle, "maillages": ms, "sortie": chemin})
    return lot


def _valeur(t):
    try:
        return float(t) if "." in t else int(t)
    except ValueError:
        return t


def rendre(demandes):
    """Rend [(clé, réglages, chemin .jpg)]."""
    with tempfile.TemporaryDirectory() as tmp:
        lot = preparer([(c, r, os.path.join(tmp, "%03d.png" % i)) for i, (c, r, _s) in enumerate(demandes)], tmp)
        f = os.path.join(tmp, "lot.json")
        with open(f, "w") as h:
            json.dump(lot, h)
        r = subprocess.run([BLENDER, "-b", "--factory-startup", "-noaudio", "-P", os.path.abspath(__file__), "--", f],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        for i, (c, _r, s) in enumerate(demandes):
            p = os.path.join(tmp, "%03d.png" % i)
            if not os.path.exists(p):
                sys.exit("Blender n'a pas rendu %s :\n%s" % (c, r.stdout[-3000:]))
            _jpeg(p, s)


def _jpeg(png, jpg):
    """Aplatit sur blanc et range en JPEG, par Blender (aucune autre bibliothèque d'images n'est supposée là)."""
    try:
        from PIL import Image
        im = Image.open(png).convert("RGBA")
        f = Image.new("RGBA", im.size, (255, 255, 255, 255))
        f.alpha_composite(im)
        f.convert("RGB").save(jpg, quality=90)
    except ImportError:
        subprocess.check_call(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "90", png, "--out", jpg],
                              stdout=subprocess.DEVNULL)


def main():
    arg = [a for a in sys.argv[1:] if a != "--apercu"]
    sortie, reg = None, {}
    if "--sortie" in arg:
        i = arg.index("--sortie")
        sortie = arg[i + 1]
        del arg[i:i + 2]
    if "--reglages" in arg:
        i = arg.index("--reglages")
        reg = dict((k, _valeur(v)) for k, v in (q.split("=") for q in arg[i + 1].split(",")))
        del arg[i:i + 2]
    sys.path.insert(0, ICI)
    import faux_rhino
    faux_rhino.installer()
    import gdl_catalogue as cat
    import gdl_mobilier as mo
    import gdl_mobilier_pieces as mp
    toutes = dict((c, m.PREFIX + c) for m in (mo, mp) for c in m.PIECES)
    chemin = lambda c: os.path.join(sortie or cat.VIGNETTES, cat.fichier(toutes[c]) + ".jpg")
    dem = []
    for n, a in enumerate(arg):              # « clé » ou « clé:réglage=valeur,… » : une seule ouverture de Blender pour tout
        c, _s, r = a.partition(":")
        fiche = mp.PIECES.get(c) or {}
        q = dict(reg)
        for k, v in (z.split("=") for z in r.split(",") if z):
            q[k] = v if isinstance((fiche.get("reglages") or {}).get(k), str) else _valeur(v)
        dem.append((c, q, os.path.join(sortie, "%02d_%s.jpg" % (n, a.replace(":", " ").replace("/", "-"))) if r and sortie else chemin(c)))
    dem = dem or [(c, reg, chemin(c)) for c in toutes if not os.path.exists(chemin(c))]
    cles = [d[0] for d in dem]
    if sortie and not os.path.isdir(sortie):
        os.makedirs(sortie)
    if dem:
        rendre(dem)
    print("%d vignette(s) : %s" % (len(cles), ", ".join(cles)))


if __name__ == "__main__":
    if "bpy" in sys.modules or "--" in sys.argv:
        dans_blender(sys.argv[sys.argv.index("--") + 1])
    else:
        main()
