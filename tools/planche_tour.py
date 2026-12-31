# -*- coding: utf-8 -*-
"""Planche de l'outil Profil et de la ferronnerie, sans Rhino (Blender en arrière-plan) : balustres, céramiques et verres, grilles.

    python3 -B tools/planche_tour.py bois|terre|fer|elements [--sortie DOSSIER] [--apercu]"""
from __future__ import print_function
import json
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get("BLENDER") or "/Applications/Blender.app/Contents/MacOS/Blender"
CHENE, NOYER, FER, SOL, POTEAU = (186, 142, 92), (112, 74, 48), (38, 40, 43), (238, 236, 231), (70, 72, 74)
VERRE, FUME = (232, 242, 240), (120, 108, 96)


def pave(x0, x1, y0, y1, z0, z1):
    S = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return S, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def bouge(m, x=0.0, y=0.0, z=0.0):
    return [(a + x, b + y, c + z) for a, b, c in m[0]], m[1]


def objet(m, rgb, rug=0.5, opacite=1.0, bois=0, haut=None):
    return {"S": m[0], "F": m[1], "rgb": rgb, "rug": rug, "op": opacite, "bois": bois, "haut": haut}


def scene_bois():
    import tour_plan as T
    out, x, pas = [], 0.0, 0.16
    cles = [c for c, _n, _e in T.MODELES if c not in ("table", "table_fuselee", "corniche", "poteau")]
    for i, c in enumerate(cles + ["poteau", "table", "table_fuselee"]):
        p = T.piece(T.modele(c), {"table": 0.72, "table_fuselee": 0.72, "poteau": 1.08}.get(c, 0.90))
        out += [objet(bouge(m, x), CHENE if i % 2 == 0 else NOYER, .42, 1.0, 1) for m in T.mailler(p)]
        x += pas
    return out, (x - pas) / 2.0, 0.54, x + 0.06, 1.22


def scene_elements():
    """Chaque élément seul, entre deux bouts de fût, sur une grille ; l'ordre est celui de tour_plan.ORDRE, puis les décors."""
    import tour_plan as T
    e = T.element
    liste = [e("de", .10, .05), e("socle", .03, .055), e("bague", .014, .056), e("filet", .007, .046), e("tore", .026, .058), e("quart", .026, .056, .034),
             e("conge", .03, .056, .034), e("gorge", .03, .054, .034), e("scotie", .04, .058, .046), e("doucine", .04, .058, .034),
             e("talon", .04, .058, .034), e("perle", .13, .044, .016, n=3), e("olive", .10, .046, .02), e("poire", .17, .056, .024),
             e("fuseau", .17, .050, .022), e("fut", .17, .046, .028), e("renfle", .17, .046, .030), e("bouton", .055, .056, .026), e("pointe", .10, .036),
             e("fut", .17, .048, decor="cannelures"), e("olive", .10, .056, .026, decor="godrons"), e("fut", .17, .046, decor="torsade", dn=2, dp=.42, pas=.11),
             e("fut", .17, .056, decor="ajouree", dn=3, pas=.16), e("fut", .17, .050, decor="pans")]
    out = []
    for i, x in enumerate(liste):
        c, l = i % 12, i // 12
        bas = [] if x["t"] in ("de",) else [e("fut", .02, .026)]
        haut = [] if x["t"] in ("bouton", "pointe") else [e("fut", .02, .026)]
        if x["t"] == "de":
            bas, haut = [e("fut", .02, .036)], [e("fut", .02, .036)]
        p = T.piece(bas + [x] + haut)
        z = (1 - l) * 0.30 + (0.21 - p.hauteur) / 2.0
        out += [objet(bouge(m, c * 0.115, 0, z), CHENE if x is not None else NOYER, .42, 1.0, 1) for m in T.mailler(p)]
    return out, 5.5 * 0.115, 0.255, 12 * 0.115 + 0.02, 0.56


def scene_terre():
    import terre_plan as C
    rangs = [["vase_epaule", "vase_poire", "pied_lampe", "vase_sol", "cruche", "pichet", "vase_boule", "vase_cylindre"],
             ["soliflore", "pot_couvert", "bougeoir", "coupe", "bol_large", "bol", "tasse", "assiette"],
             ["bouteille", "carafe", "vase_verre", "verre_pied", "verre_eau", "photophore"]]
    mats = dict((m[0], m) for m in C.MATIERES)
    out, zs, W = [], [0.92, 0.50, 0.0], 2.05
    for r, z in zip(rangs, zs):
        larg = [max(p[0] for _n, S, _f in C.morceaux(C.valeurs(c), "silhouette") for p in S) - min(p[0] for _n, S, _f in C.morceaux(C.valeurs(c), "silhouette") for p in S) for c in r]
        jeu = (W - sum(larg)) / (len(r) + 1)
        x = jeu
        for c, l in zip(r, larg):
            v = C.valeurs(c)
            _c, _n, rgb, rug, op = mats[v["matiere"]]
            coul = dict((q[0], q[2]) for q in C.COULURES)[v["coulure"]]
            rgb = rgb or (FUME if "fume" in _c else VERRE)
            M = C.morceaux(v)
            x0 = min(p[0] for _k, S, _f in M for p in S)
            for _k, S, F in M:
                out.append(objet(bouge((S, F), x - x0, 0, z), coul if _k == "coulure" else rgb, .14 if _k == "coulure" else rug, op, 0, None))
            x += l + jeu
        out.append(objet(pave(-0.03, W + 0.03, -0.26, 0.26, z - 0.022, z), (214, 206, 194), .8))
    return out, W / 2.0, 0.83, W + 0.16, 1.76


def scene_fer():
    import ferronnerie_plan as G
    out, L, H = [], 1.16, 0.86
    for i, m in enumerate(G.MODELES):
        c, l = i % 5, i // 5
        x, z = c * (L + 0.10), (2 - l) * 1.10
        t = G.travee(G.reglages(m[0], hauteur=H), L - .036)
        out += [objet(bouge(k, x + .018, 0, z + 0.08), FER, .45) for k in G.mailler(t)]
        for xx in (x, x + L):
            out.append(objet(pave(xx - .018, xx + .018, -.018, .018, z, z + H + .10), FER, .45))
        out.append(objet(pave(x - .03, x + L + .03, -.025, .025, z + H + .08, z + H + .11), FER, .45))
    return out, 2.5 * L + 0.20, 1.6, 5 * L + 0.56, 3.36


def rendre(nom, sortie, apercu=False):
    sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
    objets, cx, cz, l, h = globals()["scene_" + nom]()
    px = {"bois": 2200, "terre": 1900, "fer": 2400, "elements": 2000}[nom] // (3 if apercu else 1)
    d = {"objets": objets, "cx": cx, "cz": cz, "l": l, "h": h, "px": px, "ech": 24 if apercu else 64, "sortie": os.path.abspath(sortie), "sol": nom in ("bois",)}
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    json.dump(d, f)
    f.close()
    r = subprocess.run([BLENDER, "--background", "--factory-startup", "--python", os.path.abspath(__file__), "--", "--blender", f.name],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    os.unlink(f.name)
    if not os.path.exists(sortie):
        print(r.stdout.decode("utf-8", "replace")[-3000:])
        return 1
    print("%s : %d faces" % (sortie, sum(len(o["F"]) for o in objets)))
    return 0


def dans_blender(chemin):
    import bpy
    import math
    d = json.load(open(chemin))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    lin = lambda c: tuple((v / 255.0) ** 2.2 for v in c) + (1.0,)
    mats = {}

    def mat(o):
        k = json.dumps([o["rgb"], o["rug"], o["op"], o["bois"], o["haut"]])
        if k in mats:
            return mats[k]
        m = bpy.data.materials.new("m%d" % len(mats))
        m.use_nodes = True
        N, K = m.node_tree.nodes, m.node_tree.links
        b = [n for n in N if n.type == "BSDF_PRINCIPLED"][0]
        ent = dict((s.identifier, s) for s in b.inputs)
        ent["Base Color"].default_value = lin(o["rgb"])
        ent["Roughness"].default_value = o["rug"]
        if o["op"] < 1:
            ent["Transmission Weight"].default_value = 1.0
            ent["IOR"].default_value = 1.45
        if o["bois"]:           # fil le long de z
            t, w, r = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeTexNoise"), N.new("ShaderNodeValToRGB")
            mp = N.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (90, 90, 3)
            K.new(t.outputs["Object"], mp.inputs["Vector"])
            K.new(mp.outputs["Vector"], w.inputs["Vector"])
            K.new(w.outputs[0], r.inputs[0])
            r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .35, .68
            r.color_ramp.elements[0].color = lin([c * .80 for c in o["rgb"]])
            r.color_ramp.elements[1].color = lin(o["rgb"])
            K.new(r.outputs[0], ent["Base Color"])
        if o["haut"]:           # coulure : bord ondulé entre deux hauteurs
            col, z0, z1 = o["haut"]
            g, s, n, ma, r = N.new("ShaderNodeNewGeometry"), N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeTexNoise"), N.new("ShaderNodeMath"), N.new("ShaderNodeMapRange")
            mp = N.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (22, 22, 1.5)
            K.new(g.outputs["Position"], mp.inputs["Vector"])
            K.new(mp.outputs["Vector"], n.inputs["Vector"])
            K.new(g.outputs["Position"], s.inputs[0])
            ma.operation = "MULTIPLY_ADD"
            K.new(n.outputs[0], ma.inputs[0])
            ma.inputs[1].default_value = (z1 - z0) * 2.4
            K.new(s.outputs[2], ma.inputs[2])
            r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = z1 + .9 * (z1 - z0), z1 + 1.0 * (z1 - z0)
            K.new(ma.outputs[0], r.inputs["Value"])
            mx = N.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            K.new(r.outputs[0], mx.inputs[0])
            cs = [i for i in mx.inputs if i.type == "RGBA"]
            cs[0].default_value, cs[1].default_value = lin(o["rgb"]), lin(col)
            K.new([x for x in mx.outputs if x.type == "RGBA"][0], ent["Base Color"])
            ent["Roughness"].default_value = .25
        mats[k] = m
        return m
    for i, o in enumerate(d["objets"]):
        me = bpy.data.meshes.new("o%d" % i)
        me.from_pydata([tuple(p) for p in o["S"]], [], [tuple(f) for f in o["F"]])
        me.materials.append(mat(o))
        ob = bpy.data.objects.new("o%d" % i, me)
        sc.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(32))
        ob.select_set(False)
    if d["sol"]:
        me = bpy.data.meshes.new("sol")
        a = 6.0
        me.from_pydata([(-a, -a, 0), (a, -a, 0), (a, .5, 0), (-a, .5, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(mat({"rgb": (240, 238, 233), "rug": 1, "op": 1, "bois": 0, "haut": None}))
        sc.collection.objects.link(bpy.data.objects.new("sol", me))
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    [n for n in w.node_tree.nodes if n.type == "BACKGROUND"][0].inputs[0].default_value = (1, .985, .96, 1)
    [n for n in w.node_tree.nodes if n.type == "BACKGROUND"][0].inputs[1].default_value = .55
    for nom, loc, e, t in (("cle", (-2.6, -2.6, 2.6), 230, 1.6), ("contre", (3.0, -2.0, 1.4), 40, 2.5)):
        li = bpy.data.lights.new(nom, "AREA")
        li.energy, li.size = e * max(1.0, d["l"] / 2.2) ** 2, t
        ob = bpy.data.objects.new(nom, li)
        ob.location = (d["cx"] + loc[0] * max(1, d["l"] / 2.2), loc[1] * max(1, d["l"] / 2.2), d["cz"] + loc[2] * max(1, d["l"] / 2.2) - .5)
        v = (d["cx"] - ob.location[0], -ob.location[1], d["cz"] - ob.location[2])
        import mathutils
        ob.rotation_euler = mathutils.Vector(v).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(ob)
    c = bpy.data.cameras.new("c")
    c.type, c.ortho_scale = "ORTHO", max(d["l"], d["h"])
    ob = bpy.data.objects.new("c", c)
    ob.location, ob.rotation_euler = (d["cx"], -8, d["cz"] + 0.6), (math.radians(90 - 4.3), 0, 0)
    sc.collection.objects.link(ob)
    sc.camera = ob
    R = sc.render
    R.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = d["ech"], True
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "METAL"
        pr.get_devices()
        for x in pr.devices:
            x.use = x.type == "METAL"
        sc.cycles.device = "GPU"
    except Exception as ex:
        print("processeur", ex)
    R.resolution_x, R.resolution_y = d["px"], int(d["px"] * d["h"] / d["l"])
    R.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    R.image_settings.file_format = "PNG"
    R.filepath = d["sortie"]
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--blender" in sys.argv:
        dans_blender(sys.argv[sys.argv.index("--blender") + 1])
    else:
        dos = sys.argv[sys.argv.index("--sortie") + 1] if "--sortie" in sys.argv else os.path.join(ICI, "..", "travail", "tour")
        if not os.path.isdir(dos):
            os.makedirs(dos)
        noms = [a for a in sys.argv[1:] if a in ("bois", "terre", "fer", "elements")] or ["bois", "terre", "fer", "elements"]
        sys.exit(max(rendre(n, os.path.join(dos, n + ".png"), "--apercu" in sys.argv) for n in noms))
