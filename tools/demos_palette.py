# -*- coding: utf-8 -*-
"""Démonstrations animées de la palette : fabrique rhino/palette/demos/<clé>-clair.png, <clé>-sombre.png et <clé>.txt, sans ouvrir Rhino.

    python3 -B tools/demos_palette.py                      toutes les démonstrations
    python3 -B tools/demos_palette.py garde-corps          celle-là
    … --sortie DOSSIER   ailleurs que dans rhino/palette/demos ;  … --garder DOSSIER   garde la géométrie calculée, et la reprend si elle y est

L'histoire est toujours la même : une courbe tracée, l'objet posé dessus, un point de la courbe qu'on tire, l'objet refait,
puis d'autres types du même outil sur la même courbe (« Changer de type… »). La géométrie
est celle du produit : l'outil est posé par curiosity.poser sur chaque étape de la courbe (tools/hors_rhino/demos.py, vrai
RhinoCommon). Ici, on la projette et on la dessine : une planche d'images de l'objet par thème, clair et
sombre, à deux pixels par point. La courbe, ses points et le curseur sont dessinés par la carte (plugin/PaletteDemo.cs)
d'après le fichier .txt.

Il faut Rhino 9 (Mac) et un Python avec numpy : celui de Blender, ou celui que donne CURIOSITY_NUMPY."""
import glob
import json
import math
import multiprocessing
import os
import struct
import subprocess
import sys
import tempfile
import zlib

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
SORTIE = os.path.join(RACINE, "rhino", "palette", "demos")
L, H = 320, 200                 # taille de l'image dans la carte, en points
NET, FIN = 2, 3                 # pixels par point ; sous-pixels par pixel
ETAPES = 20                     # poses de l'outil pendant qu'on tire le point (la première est l'état de départ)
FILS = 5
COLONNES = 4

# clé du bouton : outil et réglages (curiosity.poser), types montrés à la fin {outil: nom affiché}, points de passage de la courbe en mètres, point qu'on tire et de combien,
# regard (tour et hauteur, en degrés)
DEMOS = {
    "garde-corps": dict(outil="garde-corps:Barreaux", reglages={"sur_courbe": "suivre"},
                        types=[("garde-corps:Panneaux", "Panneaux"), ("garde-corps:Lisses", "Lisses"), ("garde-corps:Fonte", "Fonte")],
                        points=[(0, 0, 0), (1.25, -0.55, 0), (2.7, 0.35, 0), (4.0, -0.25, 0)], tire=1, de=(0.1, -1.0, 0),
                        regard=(-18, 32)),
}

# Par thème : encre des arêtes, face à l'ombre, face éclairée. Contrôlé sur les fonds de carte de plugin/PaletteDemo.cs.
THEMES = (((70, 74, 80), (176, 180, 186), (250, 250, 251)), ((206, 209, 214), (92, 95, 101), (150, 153, 159)))


# ----------------------------------------------------------------------------
# Géométrie : l'outil posé sur chaque étape
# ----------------------------------------------------------------------------
def doux(t):
    return t * t * (3 - 2 * t)


def etapes(d):
    out = []
    for i in range(ETAPES):
        t = i / (ETAPES - 1.0)
        P = [list(p) for p in d["points"]]
        P[d["tire"]] = [a + b * t for a, b in zip(P[d["tire"]], d["de"])]
        out.append({"outil": d["outil"], "points": P})
    return out + [{"outil": o, "points": out[-1]["points"], "type": nom} for o, nom in d["types"]]


def geometrie(cles, tmp):
    """{clé: [étape]} ; une étape : {"courbe", "points", "pieces": [(maillage, matrice)]}. Les poses sont réparties sur FILS processus."""
    import concurrent.futures
    sys.path.insert(0, ICI)
    import hors_rhino
    import test_courbes_ouvertes as T
    if hors_rhino.manque():
        sys.exit("Introuvable sur ce poste : " + hors_rhino.manque())
    code = T.copier(tmp)
    hors_rhino.construire()

    def lot(arg):
        cle, k = arg
        d, base = DEMOS[cle], os.path.join(tmp, "%s-%d" % (cle, k))
        with open(base + ".json", "w", encoding="utf-8") as f:
            json.dump({"reglages": d["reglages"], "etapes": etapes(d)[k::FILS]}, f)
        r = hors_rhino.lancer(os.path.join(code, "tools", "hors_rhino", "demos.py"), code, base + ".json", base + "-r.json",
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if not os.path.exists(base + "-r.json"):
            raise RuntimeError(r.stdout.decode("utf-8", "replace")[-3000:])
        with open(base + "-r.json", encoding="utf-8") as f:
            g = json.load(f)
        return cle, k, [{"courbe": e["courbe"], "pieces": [(g["blocs"][c], x) for c, x in e["pieces"]]} for e in g["etapes"]]
    out = {c: [None] * len(etapes(DEMOS[c])) for c in cles}
    with concurrent.futures.ThreadPoolExecutor(FILS) as ex:
        for cle, k, es in ex.map(lot, [(c, k) for c in cles for k in range(FILS)]):
            out[cle][k::FILS] = es
    for c in cles:
        for e, P in zip(out[c], etapes(DEMOS[c])):
            e.update(P)
    return out


# ----------------------------------------------------------------------------
# Dessin (dans un Python qui a numpy)
# ----------------------------------------------------------------------------
class Vue(object):
    """Axonométrie : mètres -> points de l'image (x à droite, y vers le bas) et profondeur (grande : loin)."""
    def __init__(self, regard, tout):
        import numpy as np
        a, h = [math.radians(v) for v in regard]
        self.x = np.array([math.cos(a), math.sin(a), 0.0])
        self.fond = np.array([-math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), -math.sin(h)])
        self.haut = np.cross(self.x, self.fond)
        q = self.brut(tout)
        lo, hi = q.min(0), q.max(0)
        self.k = min((L - 36) / (hi[0] - lo[0]), (H - 36) / (hi[1] - lo[1]))
        self.o = np.array([L / 2.0, H / 2.0]) - self.k * (lo + hi)[:2] / 2

    def brut(self, S):
        import numpy as np
        S = np.asarray(S, float)
        return np.stack([S @ self.x, -(S @ self.haut), S @ self.fond], 1)

    def __call__(self, S):
        q = self.brut(S)
        q[:, :2] = q[:, :2] * self.k + self.o
        return q


def aretes(S, F, N):
    """Arêtes à dessiner d'un maillage : vives (plus de 30°), de bord, ou de contour (une face vue, l'autre non)."""
    voisins, num, ids = {}, {}, []
    for p in S:
        ids.append(num.setdefault(tuple(round(float(v), 4) for v in p), len(num)))
    for i, f in enumerate(F):
        for a, b in zip(f, f[1:] + f[:1]):
            if ids[a] != ids[b]:
                voisins.setdefault((min(ids[a], ids[b]), max(ids[a], ids[b])), []).append((i, a, b))
    out = []
    for v in voisins.values():
        n = [N[i] for i, _a, _b in v]
        if len(v) != 2 or float(n[0] @ n[1]) < math.cos(math.radians(30)) or (n[0][3] < 0) != (n[1][3] < 0):
            out.append(v[0][1:])
    return out


def dessiner(e, vue):
    """Une étape -> (couverture, encre, clarté), trois plans de L x H points à NET pixels par point, de 0 à 1."""
    import numpy as np
    n = NET * FIN
    w, h = L * n, H * n
    prof, clair, encre = np.full((h, w), 1e9), np.zeros((h, w)), np.zeros((h, w), bool)
    lum = np.array([-0.35, -0.55, 0.76])

    def tri(p, c, trait):
        q = p[:, :2]
        x0, y0 = np.maximum(np.floor(q.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, (w, h))
        if x1 <= x0 or y1 <= y0:
            return
        (ax, ay), (bx, by), (cx, cy) = q
        det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(det) < 1e-9:
            return
        X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        u = ((X - ax) * (cy - ay) - (cx - ax) * (Y - ay)) / det
        v = ((bx - ax) * (Y - ay) - (X - ax) * (by - ay)) / det
        z = p[0, 2] + u * (p[1, 2] - p[0, 2]) + v * (p[2, 2] - p[0, 2])
        vu = (u >= 0) & (v >= 0) & (u + v <= 1) & (z < prof[y0:y1, x0:x1])
        prof[y0:y1, x0:x1][vu] = z[vu]
        clair[y0:y1, x0:x1][vu] = c
        encre[y0:y1, x0:x1][vu] = trait
    lignes = []
    for m, x in e["pieces"]:
        x = np.array(x).reshape(3, 4)
        S = np.array(m["S"]) @ x[:, :3].T + x[:, 3]
        P = vue(S)
        P[:, :2] *= n
        N = []
        for f in m["F"]:
            a = np.cross(S[f[1]] - S[f[0]], S[f[2]] - S[f[0]]) + (np.cross(S[f[2]] - S[f[0]], S[f[3]] - S[f[0]]) if len(f) > 3 else 0)
            a = a / max(1e-12, np.linalg.norm(a))
            N.append(np.append(a, a @ vue.fond))
        for f, a in zip(m["F"], N):
            s = a[:3] if a[3] < 0 else -a[:3]            # face vue de dos : même lumière que de face
            c = 0.5 + 0.5 * float(s @ lum) / float(np.linalg.norm(lum))
            for t in [f[:3]] + ([[f[0], f[2], f[3]]] if len(f) > 3 else []):
                tri(P[t], c, False)
        lignes += [(P[a], P[b]) for a, b in aretes(S, [list(f) for f in m["F"]], N)]
    for a, b in lignes:                                  # un trait : un rectangle fin, à peine devant ses faces
        d = b[:2] - a[:2]
        lg = np.linalg.norm(d)
        if lg < 1e-6:
            continue
        t = np.array([-d[1], d[0]]) / lg * 0.25 * n
        q = np.array([np.append(a[:2] + t, a[2]), np.append(b[:2] + t, b[2]), np.append(b[:2] - t, b[2]), np.append(a[:2] - t, a[2])])
        q[:, 2] -= 0.012
        tri(q[[0, 1, 2]], 0, True)
        tri(q[[0, 2, 3]], 0, True)
    moy = lambda A: A.reshape(H * NET, FIN, L * NET, FIN).mean((1, 3))
    couv = moy((prof < 1e8).astype(float))
    face = moy(np.where((prof < 1e8) & ~encre, clair, 0.0))
    return couv, moy(encre.astype(float)), face


def png(chemin, idx, palette):
    """Image à palette : idx (hauteur, largeur) d'octets, palette [(r, v, b, a)]."""
    import numpy as np
    morceau = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    h, w = idx.shape
    brut = np.concatenate([np.zeros((h, 1), np.uint8), idx.astype(np.uint8)], 1).tobytes()
    comp = zlib.compressobj(9, zlib.DEFLATED, 15, 9)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + morceau(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
                + morceau(b"PLTE", bytes(v for c in palette for v in c[:3])) + morceau(b"tRNS", bytes(c[3] for c in palette))
                + morceau(b"IDAT", comp.compress(brut) + comp.flush()) + morceau(b"IEND", b""))


def planche(cle, es, sortie):
    import numpy as np
    d = DEMOS[cle]
    tout = [p for e in es for p in e["courbe"]]
    for e in es:
        for m, x in e["pieces"]:
            x = np.array(x).reshape(3, 4)
            tout.extend((np.array(m["S"]) @ x[:, :3].T + x[:, 3]).tolist())
    vue = Vue(d["regard"], tout)
    with multiprocessing.Pool(FILS) as p:
        plans = p.starmap(dessiner, [(e, vue) for e in es])
    vus = np.argwhere(sum(p[0] for p in plans) > 0)
    (y0, x0), (y1, x1) = vus.min(0) // NET, vus.max(0) // NET + 1        # au point près : la carte pose l'image sans la décaler
    for theme, (encre, ombre, jour) in zip(("clair", "sombre"), THEMES):
        images = []
        for couv, trait, face in plans:
            c = np.maximum(couv, 1e-9)[..., None]
            f = np.maximum(couv - trait, 1e-9)[..., None]
            s = np.clip((face[..., None] / f - 0.45) / 0.5, 0, 1)
            rgb = (np.array(encre) * trait[..., None] + (np.array(ombre) * (1 - s) + np.array(jour) * s) * (couv - trait)[..., None]) / c
            a = np.round(couv * 7) / 7 * 255                             # huit transparences, seize clartés
            v = np.round(rgb.mean(-1) / 12) * 12
            teinte = np.array(encre) - np.mean(encre)
            p = np.concatenate([np.clip(v[..., None] + teinte, 0, 255), a[..., None]], 2).round().astype(int)
            p[a == 0] = 0
            images.append(p[y0 * NET:y1 * NET, x0 * NET:x1 * NET])
        h, w = images[0].shape[:2]
        lignes = int(math.ceil(len(images) / float(COLONNES)))
        tout = np.zeros((lignes * h, COLONNES * w, 4), int)
        for i, im in enumerate(images):
            y, x = divmod(i, COLONNES)
            tout[y * h:(y + 1) * h, x * w:(x + 1) * w] = im
        code = (tout * np.array([1 << 24, 1 << 16, 1 << 8, 1])).sum(-1)
        pal, idx = np.unique(code, return_inverse=True)
        if len(pal) > 256:
            raise RuntimeError("%s : %d couleurs, 256 au plus" % (cle, len(pal)))
        png(os.path.join(sortie, "%s-%s.png" % (cle, theme)), idx.reshape(code.shape), [((c >> 24) & 255, (c >> 16) & 255, (c >> 8) & 255, c & 255) for c in pal.tolist()])
    nb = lambda S: " ".join("%.1f %.1f" % (x, y) for x, y in vue(S)[:, :2])
    with open(os.path.join(sortie, cle + ".txt"), "w", encoding="utf-8") as f:
        f.write("# Fait par tools/demos_palette.py, lu par plugin/PaletteDemo.cs. Coordonnées en points, dans une image de %d x %d.\n" % (L, H))
        f.write("image %d %d %d %d %d\ntire %d\n" % (x0, y0, x1 - x0, y1 - y0, COLONNES, d["tire"]))
        for e in es:
            f.write("type %s\n" % e["type"] if "type" in e else "courbe %s\npoints %s\n" % (nb(e["courbe"][::4]), nb(e["points"])))
    print("%s : %d étapes, %d Ko" % (cle, len(es), sum(os.path.getsize(os.path.join(sortie, cle + x)) for x in ("-clair.png", "-sombre.png", ".txt")) // 1024))


def python_numpy():
    for p in [os.environ.get("CURIOSITY_NUMPY"), sys.executable] + glob.glob("/Applications/Blender.app/Contents/Resources/*/python/bin/python3.*"):
        if p and subprocess.call([p, "-c", "import numpy"], stderr=subprocess.DEVNULL) == 0:
            return p
    sys.exit("Aucun Python avec numpy : installer Blender, ou donner CURIOSITY_NUMPY.")


def main():
    args = sys.argv[1:]
    option = lambda n: args.pop(args.index(n) + 1) if n in args else None
    sortie, garde = option("--sortie") or SORTIE, option("--garder")
    dessin = option("--dessiner")
    cles = [a for a in args if not a.startswith("--")] or sorted(DEMOS)
    if dessin:
        with open(dessin, encoding="utf-8") as f:
            return planche(cles[0], json.load(f), sortie)
    os.makedirs(sortie, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ou = garde or tmp
        os.makedirs(ou, exist_ok=True)
        fichier = lambda c: os.path.join(ou, c + "-geometrie.json")
        manque = [c for c in cles if not os.path.exists(fichier(c))]
        if manque:
            for c, es in geometrie(manque, tmp).items():
                with open(fichier(c), "w", encoding="utf-8") as f:
                    json.dump(es, f)
        py = python_numpy()
        for c in cles:
            subprocess.check_call([py, "-B", os.path.abspath(__file__), c, "--sortie", sortie, "--dessiner", fichier(c)])


if __name__ == "__main__":
    main()
