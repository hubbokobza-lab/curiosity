# -*- coding: utf-8 -*-
"""Planche des hottes de rhino/cuisine_hottes.py, chacune dans une vraie cuisine, sans Rhino (Blender en arrière-plan).

    python3 -B tools/planche_hottes.py [clés…] [--apercu] [--sortie DOSSIER]"""
from __future__ import print_function
import json
import math
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(ICI, "..", "rhino")]
ZP = 2.60           # plafond
APERCU = "--apercu" in sys.argv
ENDUIT, LUMIERE = (226, 217, 201), (255, 232, 196)
LAITON, INOX, NOIR = (190, 150, 88), (186, 188, 190), (30, 30, 31)


def _m(t, l, **kw):
    return dict({"type": t, "l": l, "src": "", "haut": "", "src_haut": "", "epingle": 1}, **kw)


# Pour chaque hotte : sa matière et la cuisine qui lui va
SCENES = {
    "voile": (ENDUIT, {"facades": "cadre", "prise": "bouton", "teinte_prises": "laiton", "teinte_facades": "sauge", "teinte_plan": "marbre", "hauteur_credence": 0.65}),
    "demi_colonne": ((177, 99, 71), {"facades": "lisse", "prise": "cuvette", "teinte_facades": "chene_clair", "teinte_plan": "travertin", "hauteur_credence": 0.1}),
    "coffre": (None, {"facades": "lisse", "prise": "gorge", "teinte_facades": "noyer", "teinte_plan": "marbre_noir", "hauteur_credence": 0.65, "decoupe": "casseroliers"}),
    "feuille": (INOX, {"facades": "lisse", "prise": "chant", "teinte_facades": "bleu", "teinte_plan": "inox", "hauteur_credence": 0.65, "teinte_credence": "inox", "epaisseur": 0.03}),
    "tablette": (None, {"facades": "lisse", "prise": "gorge", "teinte_facades": "chene", "teinte_plan": "marbre", "hauteur_credence": 0.65, "decoupe": "casseroliers"}),
    "coupole": (LAITON, {"facades": "montants", "prise": "levre", "teinte_facades": "noyer", "teinte_plan": "marbre", "decoupe": "casseroliers"}),
    "disque": ((244, 243, 239), {"facades": "cannelee", "prise": "aucune", "teinte_facades": "chene_clair", "teinte_plan": "travertin", "decoupe": "casseroliers"}),
    "barre": (NOIR, {"facades": "lisse", "prise": "gorge", "teinte_facades": "anthracite", "teinte_plan": "beton", "decoupe": "casseroliers"}),
    "plafond": (ENDUIT, {"facades": "lisse", "prise": "aucune", "teinte_facades": "terracotta", "teinte_plan": "travertin", "decoupe": "casseroliers"}),
    "plan": (None, {"facades": "tasseaux", "prise": "aucune", "teinte_facades": "noyer", "teinte_plan": "marbre_noir", "decoupe": "casseroliers"}),
}


def scene(cle):
    import cuisine_facades as CF
    import cuisine_hottes as CH
    import gdl_fil
    import rendu_cuisine as RC
    nom, lieu, _f, L = [(m[1], m[2], m[3], m[4]) for m in CH.MODELES if m[0] == cle][0]
    ilot = lieu != "mur"
    rgb, v = SCENES[cle]
    v = dict({"hauts": 0, "epaisseur": 0.04 if ilot else 0.03, "debord": 0.02}, **v)
    bas = lambda l: _m("bas", l)
    if ilot:
        v.update({"courbe": [(0, 0), (2.7, 0)], "ilot": 1, "assises": 0.3, "jambage": "deux",
                  "modules": {"troncons": [[bas(0.9), _m("plaques", 0.9), bas(0.9)]], "coins": []}})
    else:
        v.update({"courbe": [(0, 0), (3.6, 0)], "evier_pose": "sous_plan",
                  "modules": {"troncons": [[_m("evier", 0.9), bas(0.45), _m("plaques", 0.9), bas(0.45), bas(0.9)]], "coins": []}})
    mailles, pts, r = RC.composer(v)
    x = 1.35 if ilot else 1.8
    x0, x1, y0, y1 = CF.plaque(0.9, r)
    plan = r["H"] + r["ep"]
    q = {"L": L, "z0": plan + CH.DISTANCE, "zp": ZP, "y": (y0 + y1) / 2.0, "a": -x, "b": pts[1][0] - x, "plan": plan}
    coul = dict(CF.couleurs(v), hotte=rgb, filtre=(44, 45, 47), grille=(20, 20, 21), lumiere=LUMIERE, cable=NOIR, bague=LAITON)
    if cle == "plan":
        coul["bague"] = (62, 64, 67)
    for S, F, mat, _p in CH.hotte(cle, q).morceaux:
        c, uv = coul[mat], None
        if c in CF.TEXTURES:
            S, F, uv = gdl_fil.poser(S, F)
        mailles.append({"v": [(a + x, b, c_) for a, b, c_ in S], "f": [list(f) for f in F], "rgb": c, "uv": uv, "fil": 0})
    if ilot:                                   # derrière l'îlot, un mur de colonnes
        fond, _p, _r = RC.composer({"courbe": [(-1.05, 2.6), (3.75, 2.6)], "hauts": 0, "credence": 0, "facades": "lisse", "prise": "aucune",
                                    "teinte_facades": "creme", "teinte_plan": "quartz", "joues": "aucune", "ecart_hauts": 0.72, "hauteur_hauts": 0.92, "epaisseur": 0.04,
                                    "modules": {"troncons": [[_m("colonne", 0.6) for _i in range(8)]], "coins": []}})
        mailles += fond
    decor(CF, mailles, x, plan, cle, ilot, q)
    return mailles, x, ilot


def decor(CF, mailles, x, plan, cle, ilot, q):
    """Quelques objets, pour l'échelle : une casserole, un vase, des bols."""
    def pose(prof, cx, cy, z, rgb):
        S, F = CF.tour([(R, z + h) for R, h in prof], 2, 32, 0.0, (cx, cy))
        mailles.append({"v": S, "f": [list(f) for f in F], "rgb": rgb})
    casserole = [(0.09, 0.0), (0.105, 0.012), (0.105, 0.13), (0.101, 0.13), (0.10, 0.02)]
    vase = [(0.045, 0.0), (0.075, 0.06), (0.08, 0.12), (0.055, 0.20), (0.03, 0.25), (0.034, 0.28), (0.028, 0.28), (0.024, 0.25)]
    bol = [(0.04, 0.0), (0.09, 0.035), (0.12, 0.075), (0.116, 0.075), (0.08, 0.035)]
    pose(casserole, x - 0.17 if cle == "plan" else x + 0.19, q["y"] + 0.10, plan + 0.0045, (62, 64, 67))
    pose(vase, x + 0.95, q["y"] - 0.02, plan, (231, 224, 208))
    pose(bol, x - 0.90 if ilot else x + 1.35, q["y"] - 0.05, plan, (177, 99, 71) if cle not in ("demi_colonne", "plafond") else (244, 243, 239))
    if cle == "tablette":
        z = q["z0"] + 0.11
        pose(vase, x - 1.25, -0.2, z, (62, 64, 67))
        pose(bol, x - 0.85, -0.2, z, (206, 204, 197))
        pose(bol, x + 1.1, -0.2, z, (177, 99, 71))
        for i in range(4):
            pose([(0.03, 0.0), (0.036, 0.09), (0.033, 0.09), (0.028, 0.01)], x + 0.35 + 0.10 * i, -0.17, z, (231, 224, 208))


def preparer(cles, sortie):
    import faux_rhino
    faux_rhino.installer()
    import gdl_matieres as GM
    mats = {}
    for rgb, f in GM.MATERIAUX.items():
        im = GM.TEXTURES.get(rgb)
        mats[",".join(str(c) for c in rgb)] = {"metal": f[1], "rugosite": f[2], "image": os.path.join(GM.IMAGES, im[0]) if im else None,
                                               "cote": im[1] if im else 1.0, "bois": bool(im and im[2] == GM.BOIS)}
    mats[",".join(str(c) for c in ENDUIT)] = {"metal": 0, "rugosite": 0.95, "image": None, "cote": 1, "bois": False, "enduit": True}
    mats[",".join(str(c) for c in LUMIERE)] = {"metal": 0, "rugosite": 1, "image": None, "cote": 1, "bois": False, "lumiere": 9.0}
    mats["247,250,255"] = {"metal": 0, "rugosite": 1, "image": None, "cote": 1, "bois": False, "lumiere": 1.6}
    images = []
    for cle in cles:
        m, x, ilot = scene(cle)
        images.append({"maillages": m, "x": x, "ilot": ilot, "zp": ZP, "pres": False, "taille": (750, 500) if APERCU else (1200, 800),
                       "sortie": os.path.join(sortie, "hotte_%s.png" % cle)})
        if cle == "plan":                       # rien au-dessus : une vue de près, pour voir la fente
            images.append(dict(images[-1], pres=True, sortie=os.path.join(sortie, "hotte_plan_pres.png")))
    return {"passes": 40 if APERCU else 110, "matieres": mats, "images": images}


def dans_blender(fichier):
    import bpy
    from mathutils import Vector
    with open(fichier) as f:
        lot = json.load(f)
    lin = lambda c: [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in [q / 255.0 for q in c]]
    for image in lot["images"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.samples, sc.cycles.use_denoising = lot["passes"], True
        sc.cycles.max_bounces, sc.cycles.diffuse_bounces = 10, 6
        sc.render.threads_mode, sc.render.threads = "FIXED", 5
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Base Contrast"
        sc.view_settings.exposure = 0.42
        sc.render.image_settings.file_format = "PNG"
        monde = bpy.data.worlds.new("m")
        sc.world = monde
        monde.use_nodes = True
        fond = next(n for n in monde.node_tree.nodes if n.type == "BACKGROUND")
        fond.inputs["Color"].default_value, fond.inputs["Strength"].default_value = (0.92, 0.96, 1, 1), 0.5
        mats = {}

        def matiere(rgb, fil, uv):
            fiche = lot["matieres"].get(",".join(str(int(q)) for q in rgb), {"metal": 0, "rugosite": 0.6, "image": None})
            k = (tuple(rgb), fil if fiche["image"] else 0, uv)
            if k in mats:
                return mats[k]
            m = bpy.data.materials.new("m")
            m.use_nodes = True
            nt = m.node_tree
            b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Base Color"].default_value = lin(rgb) + [1]
            b.inputs["Metallic"].default_value = fiche["metal"]
            b.inputs["Roughness"].default_value = max(0.12, fiche["rugosite"])
            if fiche.get("lumiere"):
                b.inputs["Emission Color"].default_value = lin(rgb) + [1]
                b.inputs["Emission Strength"].default_value = fiche["lumiere"]
            if fiche.get("enduit"):
                br, bo = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
                co = nt.nodes.new("ShaderNodeTexCoord")
                br.inputs["Scale"].default_value, br.inputs["Detail"].default_value = 7.0, 6.0
                bo.inputs["Strength"].default_value, bo.inputs["Distance"].default_value = 0.35, 0.01
                nt.links.new(co.outputs["Object"], br.inputs["Vector"])
                nt.links.new(next(s for s in br.outputs if s.type == "VALUE"), bo.inputs["Height"])
                nt.links.new(bo.outputs["Normal"], b.inputs["Normal"])
            if fiche["image"]:
                co, mp, t = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexImage")
                t.image = bpy.data.images.load(fiche["image"], check_existing=True)
                t.projection = "FLAT" if uv else "BOX"
                mp.inputs["Scale"].default_value = (1.0 / fiche["cote"],) * 3
                if fiche["bois"] and not uv:
                    mp.inputs["Rotation"].default_value = {0: (0, 1.5708, 0), 1: (1.5708, 0, 0), 2: (0, 0, 0)}[fil]
                nt.links.new(co.outputs["UV" if uv else "Object"], mp.inputs["Vector"])
                nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
                nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
            mats[k] = m
            return m

        def maille(v, f, rgb, uv=None, fil=2):
            me = bpy.data.meshes.new("x")
            me.from_pydata(v, [], f)
            if uv:
                c = me.uv_layers.new(name="fil")
                for b in me.loops:
                    c.data[b.index].uv = uv[b.vertex_index]
            me.shade_smooth()
            me.set_sharp_from_angle(angle=0.5)
            me.materials.append(matiere(rgb, fil, bool(uv)))
            sc.collection.objects.link(bpy.data.objects.new("x", me))

        for m in image["maillages"]:
            maille(m["v"], m["f"], m["rgb"], m.get("uv"), m.get("fil", 2))
        # la pièce : sol, mur du fond, mur de droite, plafond ; à gauche une baie, derrière l'œil la pièce est ouverte
        x, ilot, zp = image["x"], image["ilot"], image["zp"]
        a, b, y0, y1 = x - 3.4, x + 3.0, -6.0, 2.6 if ilot else 0.0
        mur, sol = (236, 232, 224), (176, 164, 146)
        maille([(a, y0, 0), (b, y0, 0), (b, y1, 0), (a, y1, 0)], [[0, 1, 2, 3]], sol)
        maille([(a, y0, zp), (b, y0, zp), (b, y1, zp), (a, y1, zp)], [[3, 2, 1, 0]], (243, 241, 236))
        maille([(a, y1, 0), (b, y1, 0), (b, y1, zp), (a, y1, zp)], [[0, 1, 2, 3]], mur)
        maille([(b, y0, 0), (b, y1, 0), (b, y1, zp), (b, y0, zp)], [[3, 2, 1, 0]], mur)

        # à gauche, une baie : trumeaux, linteau, châssis noir, et le jour derrière
        def pave(x0, x1, y0_, y1_, z0, z1, rgb):
            v = [(p, q, s) for s in (z0, z1) for p, q in ((x0, y0_), (x1, y0_), (x1, y1_), (x0, y1_))]
            maille(v, [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], rgb)
        ba, bb, bh = -4.6, y1 - 0.75, 2.35
        pave(a - 0.3, a, y0, ba, 0, zp, mur)
        pave(a - 0.3, a, bb, y1 + 0.1, 0, zp, mur)
        pave(a - 0.3, a, ba, bb, bh, zp, mur)
        for i in range(5):
            c = ba + 0.025 + (bb - ba - 0.05) * i / 4.0
            pave(a - 0.20, a - 0.14, c - 0.025, c + 0.025, 0, bh, (30, 30, 31))
        for z in (0.025, bh - 0.025):
            pave(a - 0.20, a - 0.14, ba, bb, z - 0.025, z + 0.025, (30, 30, 31))
        maille([(a - 3, -14, -1), (a - 3, 9, -1), (a - 3, 9, 6), (a - 3, -14, 6)], [[0, 1, 2, 3]], (247, 250, 255))
        jour = sc.collection.objects[-1]
        jour.visible_diffuse = jour.visible_shadow = False

        def aire(p, vers, w, h, puissance, c):
            l = bpy.data.lights.new("l", "AREA")
            l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", w, h, puissance, c
            o = bpy.data.objects.new("l", l)
            o.location = p
            o.rotation_euler = (Vector(vers) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
            o.visible_camera = False
            sc.collection.objects.link(o)
        aire((a + 0.1, -2.4, 1.5), (x, -0.6, 1.1), 3.2, 2.2, 150, (1.0, 0.97, 0.92))
        aire((x + 1.0, y0 + 0.2, 1.7), (x, 0, 1.2), 4.0, 2.0, 45, (0.95, 0.97, 1.0))
        cam = bpy.data.cameras.new("c")
        cam.lens = 31
        o = bpy.data.objects.new("c", cam)
        oeil, cible = ((x + 1.35, -4.35, 1.42), (x + 0.02, 0.0, 1.36)) if not ilot else ((x + 1.55, -4.55, 1.42), (x + 0.02, 0.1, 1.33))
        if image["pres"]:
            oeil, cible, cam.lens = (x + 0.75, -1.75, 1.75), (x + 0.02, -0.33, 0.93), 42
        o.location = oeil
        o.rotation_euler = (Vector((cible[0], cible[1], oeil[2])) - Vector(oeil)).to_track_quat("-Z", "Y").to_euler()
        cam.shift_y = -0.035                  # verticales d'aplomb
        if image["pres"]:
            cam.shift_y = 0.0
            o.rotation_euler = (Vector(cible) - Vector(oeil)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        sc.camera = o
        sc.render.resolution_x, sc.render.resolution_y = image["taille"]
        sc.render.filepath = image["sortie"]
        bpy.ops.render.render(write_still=True)


def main():
    import cuisine_hottes as CH
    import rendu_cuisine as RC
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sortie = os.path.join(ICI, "..", "travail", "hottes")
    if "--sortie" in sys.argv:
        sortie = sys.argv[sys.argv.index("--sortie") + 1]
        args.remove(sortie)
    sortie = os.path.abspath(sortie)
    if not os.path.isdir(sortie):
        os.makedirs(sortie)
    lot = preparer(args or [m[0] for m in CH.MODELES], sortie)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(lot, f)
    try:
        r = subprocess.run([RC.BLENDER, "--background", "--factory-startup", "--python", os.path.abspath(__file__), "--", "--blender", f.name],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    finally:
        os.remove(f.name)
    if r.returncode or not all(os.path.exists(i["sortie"]) for i in lot["images"]):
        print(r.stdout.decode("utf-8", "replace")[-3000:])
        return 1
    print("\n".join(i["sortie"] for i in lot["images"]))
    return 0


if __name__ == "__main__":
    if "--blender" in sys.argv:
        dans_blender(sys.argv[sys.argv.index("--blender") + 1])
    else:
        sys.exit(main())
