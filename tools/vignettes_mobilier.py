# -*- coding: utf-8 -*-
"""Vignettes du mobilier modelé en code, sans Rhino : géométrie construite avec tools/faux_rhino.py, image rendue par
Blender en arrière-plan, au même cadrage que tools/rhino_vignettes.py (axonométrie, fond blanc, ombre au sol).

    python3 -B tools/vignettes_mobilier.py                       les vignettes manquantes
    python3 -B tools/vignettes_mobilier.py chaise_x table_y      ces pièces-là, refaites
    python3 -B tools/vignettes_mobilier.py "lanterne_papier|plafonnier" luminaires_ligne   un autre usage d'un luminaire, une disposition de luminaires
    … --sortie DOSSIER   ailleurs que dans rhino/vignettes ;  … --reglages pietement=luge,A=0.9   avec ces réglages (ou, pour en voir plusieurs d'un coup, clé:pietement=luge,A=0.9 clé2:…) ;  … --apercu   petit et rapide

Blender est cherché dans /Applications ou par la variable BLENDER."""
import json
import math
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
    for piece in lot["pieces"]:
        d = Vector(piece["regard"]).normalized()
        droite = d.cross(Vector((0, 0, 1))).normalized()
        haut = droite.cross(d)
        faits, pts = [], []
        for m in piece["maillages"]:
            me = bpy.data.meshes.new("x")
            me.from_pydata(m["v"], [], m["f"])
            if m["t"]:
                uv = me.uv_layers.new()
                for l in me.loops:
                    uv.data[l.index].uv = m["t"][l.vertex_index]
            me.polygons.foreach_set("use_smooth", [not m.get("plat")] * len(me.polygons))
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
        ob.hide_render = not piece["sol"]          # suspensions et murs : pas d'ombre au sol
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


def scene_mobilier(t):
    """Une disposition de mobilier posée en un point : [(pièce, réglages, x, y, z, rotation)], placée par gdl_dispositions."""
    import gdl_dispositions as GD
    import gdl_mobilier_pieces as mp
    out = []

    class Pose(GD._Pose):
        def poser(self, role, p, avant, taille=None, recul=False, i=0, j=0, s=0.0, t=0.0):
            nom = GD.R.nature(self.source(role, i, j))[1]
            if not nom:
                return None
            cle, _m, (A, B, Z), reg = mp.a_la_place(nom[len(GD.GEN):], taille)
            d = B / 2.0 if recul else 0.0
            out.append((cle, dict(reg, A=A, B=B, ZZYZX=Z), p.X - avant.X * d, p.Y - avant.Y * d, p.Z,
                        math.degrees(math.atan2(avant.Y, avant.X)) + 90))
            self.plan.append((role, p.X, p.Y, A, B, 0.0))
            return p.Z + Z
    s = GD.spec(t)
    vrai, GD._Pose = GD._Pose, Pose
    try:
        GD.build(t, dict((p.name, p.default) for _t, ps in s["tabs"] for p in ps))
    finally:
        GD._Pose = vrai
    return out


def scene_parterre():
    """Un petit parterre devant une scène bombée, placé par le calcul du vrai outil : (chaises, ligne de scène)."""
    import parterre_plan as PP
    import gdl_mobilier_pieces as mp
    ligne = [(6.0 * math.sin(math.radians(a)), -8.4 + 6.0 * math.cos(math.radians(a))) for a in range(-22, 23, 2)]
    cle, _m, (A, B, Z), reg = mp.a_la_place("Chaise empilable")
    pl = PP.calculer([(-2.9, -4), (2.9, -4), (2.9, 2.0), (-2.9, 2.0)], [], ligne,
                     {"forme": "arc", "recul": 0.9, "largeur": A, "profondeur": B, "entraxe": A + 0.05, "entre_rangs": 0.95, "centrale": 0.9,
                      "laterales": "aucune", "fond": 0.0, "pmr_nombre": "choisi", "nb_pmr": 0})
    return [(cle, dict(reg, A=A, B=B, ZZYZX=Z), s["x"], s["y"], 0.0, s["rotation"]) for s in pl["sieges"]], [(x, y, 0.012) for x, y in ligne]


def rideau():
    """Le rideau du sélecteur : lin, deux vantaux entrouverts, par le vrai outil."""
    import gdl_rideau_tissu as GR
    v = dict(GR.RT.DEFAUT, ouverture=0.35, ligne=[[0, 0], [2.0, 0]], contours=[[[0, 0.01], [2.0, 0.01], [2.0, 2.3], [0, 2.3]]], sol=[[0, 0]])
    return [(m, rgb) for m, rgb, _k in GR.build(v)]


def tour(modele):
    """Une pièce du tour, par le vrai outil. « courbe » : un demi-profil dessiné à la main."""
    import gdl_tour as G
    s = G.spec(modele)
    v = dict((p.name, p.default) for _t, ps in [("", s["general"])] + s["tabs"] for p in ps)
    if modele == G.E.COURBE:
        v.update(modele=modele, profil=[[0.03 + 0.028 * math.sin(i / 40.0 * 5.2 + 0.5) + 0.012 * (1 - i / 40.0), 0.0175 * i] for i in range(41)])
    return [(m, rgb) for m, rgb, _k in G.build(v)]


def scene(cle):
    """Une disposition de luminaires : ([(pièce, réglages, x, y, z, rotation)], [ligne bleue], [pan de mur (4 coins)], regard).
    Places calculées par gdl_emprise, le calcul du vrai outil, sur une géométrie d'exemple."""
    import gdl_emprise as E
    import gdl_luminaires as lu
    import gdl_catalogue as cat
    import random
    import gdl_dispositions as GD
    if cle.startswith("DISPOSITION:"):
        return scene_mobilier(cle.partition(":")[2]), [], [], cat.REGARD
    if cle.startswith("PARTERRE:"):
        places, ligne = scene_parterre()
        return places, ligne, [], cat.REGARD
    if cle == "luminaires_ligne":
        pts = [(0.9 * x, 0.55 * math.sin(x * 1.25), 0.0) for x in [i * 0.1 for i in range(36)]]
        ps = E.ligne(pts, lambda r, i: (0, 0.45, 0.45), 0.72, 0.05, 0.15)
        return [("suspension_dome", {"ZZYZX": 0.9}, x, y, z - 0.9, rot) for _t, x, y, z, rot in ps], pts, [], cat.REGARD
    if cle == "luminaires_grappe":
        n = 40
        pts = [(0.62 * math.cos(2 * math.pi * i / n), 0.62 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        out = []
        for i, (_t, x, y, _rot, _s) in enumerate(E.semis(pts, [1.0], "aleatoire", 8.0, 0.3, 0.05, 3, 7, rayons=[0.135])):
            h = round((1.2 + random.Random(3 * 7919 + i).uniform(-0.4, 0.4)) / 0.05) * 0.05
            out.append(("lampe_lignes", {"format": "suspension", "ZZYZX": h}, x, y, -h, 0.0))
        return out, [(x, y, 0.0) for x, y in pts + pts[:1]], [], cat.REGARD
    if cle == "appliques":
        mur, porte = [(0, 0), (3.6, 0), (3.6, 2.4), (0, 2.4)], [(1.35, 0.0), (2.25, 0.0), (2.25, 2.05), (1.35, 2.05)]
        ps = E.rangee(mur, lambda r, i: (0, 0.29, 0.29), 1.65, 0.7, 0.05, 0.15, trous=[porte])
        pans = [[(a, 0, b), (c, 0, b), (c, 0, d), (a, 0, d)] for a, b, c, d in ((0, 0, 1.35, 2.4), (2.25, 0, 3.6, 2.4), (1.35, 2.05, 2.25, 2.4))]
        lig = [(0, 0), (1.35, 0), (1.35, 2.05), (2.25, 2.05), (2.25, 0), (3.6, 0), (3.6, 2.4), (0, 2.4), (0, 0)]
        return [("rivage_29", {}, x, -0.08, y - 0.145, 0.0) for _t, x, y, _w, _h in ps], [(x, -0.004, y) for x, y in lig], pans, (-0.42, 0.86, -0.22)
    return None


def _filet(pts, r=0.012):
    """Ligne bleue de la géométrie d'entrée, en barres carrées."""
    v, f = [], []
    long_ = [math.sqrt(sum((q[i] - p[i]) ** 2 for i in range(3))) for p, q in zip(pts, pts[1:])]
    dirs = [[(q[i] - p[i]) / (l or 1.0) for i in range(3)] for p, q, l in zip(pts, pts[1:], long_)]
    coude = lambda k: 0 < k < len(dirs) and sum(x * y for x, y in zip(dirs[k - 1], dirs[k])) < 0.9     # barre prolongée aux angles
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        d = [b[i] - a[i] for i in range(3)]
        l = math.sqrt(sum(x * x for x in d)) or 1.0
        d = [x / l for x in d]
        u = (0.0, 1.0, 0.0) if abs(d[2]) > 0.9 else (0.0, 0.0, 1.0)
        w = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
        n = len(v)
        for p, s in ((a, -r if coude(k) else 0.0), (b, r if coude(k + 1) else 0.0)):
            for i, j in ((-r, -r), (r, -r), (r, r), (-r, r)):
                v.append(tuple(p[c] + d[c] * s + w[c] * i + u[c] * j for c in range(3)))
        f += [(n + i, n + (i + 1) % 4, n + 4 + (i + 1) % 4, n + 4 + i) for i in range(4)]
        f += ([(n, n + 1, n + 2, n + 3)] if coude(k) or not k else []) + ([(n + 4, n + 5, n + 6, n + 7)] if coude(k + 1) or k == len(dirs) - 1 else [])
    return v, f


def _pose(pieces, x, y, z, rot):
    """(point -> point posé, normale -> normale tournée) d'une pièce centrée en plan sur sa place, le bas à z ; rot None : telle quelle."""
    if rot is None:
        return tuple, tuple
    pp = [tuple(p) for m, _r, _k in pieces for p in m.Vertices.l]
    cx, cy = [(min(p[i] for p in pp) + max(p[i] for p in pp)) / 2.0 for i in (0, 1)]
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return (lambda p: ((p[0] - cx) * c - (p[1] - cy) * s + x, (p[0] - cx) * s + (p[1] - cy) * c + y, p[2] + z),
            lambda p: (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2]))


def ferronnerie(modele):
    """Une travée d'un mètre, ses deux poteaux et sa main courante."""
    import gdl_ferronnerie as FE
    v, h, L = FE.E.depart(modele), 0.95, 1.05
    if modele == "libre":                    # un module dessiné pour l'image : une vague, un rond, un brin
        import math
        v.update(fer_courbes={"l": 0.12, "h": 0.80, "p": [[(0.06 + 0.045 * math.sin(i * math.pi / 20.0), 0.80 * i / 80.0) for i in range(81)], [(0.0, 0.0), (0.0, 0.80)]] +
                 [[(0.06 + 0.03 * math.cos(a * math.pi / 14), z + 0.03 * math.sin(a * math.pi / 14)) for a in range(29)] for z in (0.2, 0.4, 0.6)]}, fer_pas=0.13)
    pose = lambda q, x, z: [(m, rgb, (lambda p: (p[0] + x, p[1], p[2] + z)), tuple) for m, rgb, _k in q]
    out = pose(FE.executer(FE.MOTIF, {"r": FE.E.reglages(v, h - 0.09), "jeu": 0.015}, {"A": L}), -L / 2, 0.08)
    for x in (-L / 2, L / 2):
        out += pose(FE.executer(FE.POTEAU, None, {"ZZYZX": h}), x, 0.0)
    return out + pose(FE.executer(FE.MAIN, {"ligne": [(-L / 2 - 0.03, 0.0, 0.0), (L / 2 + 0.03, 0.0, 0.0)]}, None), 0.0, h)


def preparer(demandes, sortie):
    """demandes : [(clé, réglages, chemin)] -> dictionnaire lisible par Blender."""
    sys.path.insert(0, ICI)
    import faux_rhino
    faux_rhino.installer()
    import gdl_catalogue as cat
    import gdl_matieres as mt
    import gdl_mobilier as mo
    import gdl_mobilier_pieces as mp
    lot = {"cote": 256 if APERCU else COTE, "passes": 12 if APERCU else 28, "pieces": [], "matieres": {}}
    for cle, reg, chemin in demandes:
        sc_ = scene(cle)
        nue, _s, format_ = cle.partition("|")
        places, filet, pans, regard = ([], [], [], (-0.45, 1.0, -0.22)) if cle.startswith("RIDEAU:") else ([], [], [], cat.REGARD) if cle.startswith(("TOUR:", "TERRE:", "GARDE-CORPS:")) else sc_ or ([(nue, dict(reg, **({"format": format_} if format_ else {})), 0, 0, 0, None)], [], [], cat.REGARD)
        geo, ms = [], []
        for c, r, x, y, z, rot in places:
            pieces = (mp if c in mp.PIECES else mo).construire(c, dict(r, detail=r.get("detail", "complet")))
            place, normale = _pose(pieces, x, y, z, rot)
            geo += [(m, rgb, place, normale) for m, rgb, _k in pieces]
        if cle.startswith("RIDEAU:"):
            geo = [(m, rgb, tuple, tuple) for m, rgb in rideau()]
        if cle.startswith("GARDE-CORPS:"):
            geo = ferronnerie(cle.partition("fer_")[2])
        if cle.startswith("TERRE:"):
            import gdl_terre
            geo = [(m, rgb, tuple, tuple) for m, rgb, _k in gdl_terre.build(gdl_terre.E.accorder({"modele": cle[6:]}, "modele"))]
        if cle.startswith("TOUR:"):
            dos = cle.startswith("TOUR:m_")            # moulure : la saillie vers nous, et un bout court pour lire le profil
            geo = [(m, rgb, (lambda p: (-0.4 * p[0], -p[1], p[2])) if dos else tuple, (lambda q: (-q[0], -q[1], q[2])) if dos else tuple) for m, rgb in tour(cle[5:])]
        for k, rgb, (v, f) in ([("filet", (31, 97, 196), _filet(filet))] if filet else []) + [
                ("mur", (232, 230, 226), ([tuple(p) for p in q], [(0, 1, 2, 3)])) for q in pans]:
            lot["matieres"][k] = {"rgb": rgb, "metal": 0.0, "rugosite": 0.8, "opacite": 1.0, "lumiere": 0.0, "reflet": None, "image": None}
            ms.append({"v": v, "f": f, "n": [], "t": [], "m": k, "plat": True})
        for m, rgb, place, normale in geo:
            rgb = tuple(int(q) for q in rgb)
            k = "%d_%d_%d" % rgb
            if k not in lot["matieres"]:
                _nom, metal, rug, opa, lum = mt.MATERIAUX.get(rgb, ("", 0.0, 0.7, 1.0, 0.0))
                im = mt.TEXTURES.get(rgb, (None,))[0]
                lot["matieres"][k] = {"rgb": rgb, "metal": metal, "rugosite": rug, "opacite": opa, "lumiere": lum,
                                      "reflet": mt.REFLET.get(rgb), "image": os.path.join(mt.IMAGES, im) if im else None}
            ms.append({"v": [place(tuple(p)) for p in m.Vertices.l], "f": m.Faces.l, "n": [normale(tuple(q)) for q in m.Normals.l],
                       "t": [(q.X, q.Y) for q in m.TextureCoordinates.l], "m": k})
        lot["pieces"].append({"cle": cle, "maillages": ms, "sortie": chemin, "regard": regard, "sol": not sc_ or cle.startswith(("DISPOSITION:", "PARTERRE:"))})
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
    import gdl_luminaires as lu
    toutes.update((c + "|" + f, lu.PREFIX + c + "|" + f) for c, f, _u, _n in lu.AUTRES)
    toutes.update((c, "EMPRISE:" + c) for c in ("luminaires_ligne", "luminaires_grappe", "appliques"))
    import gdl_dispositions as GD
    toutes.update((GD.PREFIX + t, GD.PREFIX + t) for t, _n in GD.VARIANTES)      # « DISPOSITION:table_rect »
    toutes["PARTERRE:parterre"] = "PARTERRE:parterre"
    toutes["RIDEAU:rideau"] = "RIDEAU:rideau"
    import gdl_tour
    import gdl_terre
    toutes.update((gdl_terre.PREFIX + c, gdl_terre.PREFIX + c) for c, _n in gdl_terre.E.MODELES)
    import ferronnerie_edit
    toutes.update(("GARDE-CORPS:fer_" + m, "GARDE-CORPS:fer_" + m) for m, _n in ferronnerie_edit.NOMS)
    toutes.update((gdl_tour.PREFIX + c, gdl_tour.PREFIX + c) for c, _n in gdl_tour.variantes())
    chemin = lambda c: os.path.join(sortie or cat.VIGNETTES, cat.fichier(toutes[c]) + ".jpg")
    dem = []
    for n, a in enumerate(arg):              # « clé » ou « clé:réglage=valeur,… » : une seule ouverture de Blender pour tout
        c, _s, r = a.partition(":") if not a.startswith(("DISPOSITION:", "PARTERRE:", "RIDEAU:", "TOUR:", "TERRE:", "GARDE-CORPS:")) else (a, "", "")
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
