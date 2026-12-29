# -*- coding: utf-8 -*-
"""Végétation hors Rhino : plafonds de faces, temps de génération, semis, et planche d'images.

    python3 tools/test_vegetation.py                 contrôle (toutes essences, 3 détails, 4 variantes)
    python3 tools/test_vegetation.py --images DOSSIER [essence…]   une image PNG par essence
                                                     (3 niveaux de détail côte à côte)
"""
from __future__ import division, print_function, absolute_import
import sys, os, time, math, zlib, struct, random
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "rhino"))
import gdl_vegetation_formes as V
import gdl_vegetation_pose as S


def controle():
    ok = True
    print("%-14s %-14s %7s %7s %8s %7s %7s" % ("essence", "détail", "faces", "plafond", "ms", "haut.", "rayon"))
    for cle in V.ORDRE:
        for detail, _l in V.DETAILS:
            pire, temps, h, r = 0, 0.0, 0.0, 0.0
            for var in range(4):
                t0 = time.time()
                m = V.generer(cle, detail, 1, var)
                temps += time.time() - t0
                pire = max(pire, m.nb_faces())
                h, r = max(h, m.hauteur), max(r, m.rayon)
                for nom in m.ordre:
                    S_, F_ = m.parts[nom]
                    assert nom in m.couleurs, (cle, nom)
                    for f in F_:
                        assert all(0 <= i < len(S_) for i in f), (cle, detail, nom)
                        # deux sommets confondus : Rhino juge le maillage invalide et refuse de le copier
                        assert len(set(tuple(round(v, 6) for v in S_[i]) for i in f)) == len(f), (cle, detail, nom, f)
                    for p in S_:
                        assert all(v == v and abs(v) < 1e4 for v in p), (cle, detail, nom)
                        assert p[2] > -0.05, (cle, detail, nom, p)
            maxi = V.plafond(cle, detail)
            if pire > maxi or pire == 0:
                ok = False
            print("%-14s %-14s %7d %7d %8.0f %7.2f %7.2f %s" % (cle, detail, pire, maxi, temps / 4 * 1000, h, r,
                                                             "" if 0 < pire <= maxi else "  <-- HORS PLAFOND"))
    # facteurs extrêmes : le plafond tient toujours
    for cle in V.ORDRE:
        for c, d in ((0.0, 0.3), (2.0, 2.0)):
            for detail, _l in V.DETAILS:
                for saison, _s in V.SAISONS:
                    m = V.generer(cle, detail, 7, 2, c, d, saison)
                    assert m.nb_faces() <= V.plafond(cle, detail)
    # semis
    carre = [(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0)]
    pts = S.massif(carre, 0.5, 0.8, 1, None, 0.0, None, 2.0)
    assert 30 <= len(pts) <= 50, len(pts)
    for i, a in enumerate(pts):
        assert 0 <= a[0] <= 10 and 0 <= a[1] <= 10 and a[2] == 2.0 and 0 <= a[3] <= 1
        for b in pts[:i]:
            assert math.hypot(a[0] - b[0], a[1] - b[1]) >= 0.8 - 1e-9
    # densité modulée : plus de sujets du côté où le facteur monte ; marge tenue
    mod = S.massif(carre, 2.0, 0.2, 3, lambda u, v, p: 0.2 + 1.6 * u, 1.0)
    gauche = len([p for p in mod if p[0] < 5]); droite = len(mod) - gauche
    assert droite > 1.5 * gauche, (gauche, droite)
    assert all(1.0 - 1e-9 <= p[0] <= 9.0 + 1e-9 and 1.0 - 1e-9 <= p[1] <= 9.0 + 1e-9 for p in mod)
    # relief : grille de 11 x 11 points tous les mètres, pente en x, un trou (None) dans un coin
    zg = [0.1 * i for _j in range(11) for i in range(11)]
    zg[0] = None
    g = {"x0": 0.0, "y0": 0.0, "dx": 1.0, "dy": 1.0, "nx": 11, "ny": 11, "z": zg}
    rel = S.sur_grille(g, 1.0, 0.3, 5)
    assert len(rel) > 60 and all(abs(p[2] - 0.1 * p[0]) < 1e-6 for p in rel), len(rel)
    assert not [p for p in rel if p[0] < 1 and p[1] < 1]
    # les six familles ont chacune des essences, et toute essence a sa famille
    for fam, _lab in V.FAMILLES:
        assert V.de_famille(fam), fam
    assert sum(len(V.de_famille(f)) for f, _l in V.FAMILLES) == len(V.ORDRE)

    al = S.le_long([(0, 0, 0), (10, 0, 0), (10, 10, 0)], 2.0)
    assert len(al) == 11, len(al)
    al2 = S.le_long([(0, 0, 0), (10, 0, 0)], 2.0, lambda u, p: 2.0 if u > 0.5 else 1.0)
    assert len(al2) > 6
    print("semis : %d sujets dans 100 m² à 0,5/m² et 0,8 m ; alignement : %d" % (len(pts), len(al)))
    print("OK" if ok else "ÉCHEC")
    return ok


# ----------------------------------------------------------------------------
# Image : petit rendu ombré (tampon de profondeur), sans dépendance
# ----------------------------------------------------------------------------
def _png(chemin, w, h, pix):
    brut = b"".join(b"\x00" + bytes(pix[y * w * 3:(y + 1) * w * 3]) for y in range(h))

    def bloc(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + bloc(b"IDAT", zlib.compress(brut, 6)) + bloc(b"IEND", b""))


def rendre(maillages, chemin, cote=250, lacet=-35.0, tangage=22.0):
    """maillages : liste de Maillage posés côte à côte."""
    w, h = cote * len(maillages), cote
    pix = bytearray([244, 244, 240] * (w * h))
    zb = [1e30] * (w * h)
    cy, sy = math.cos(math.radians(lacet)), math.sin(math.radians(lacet))
    cp, sp = math.cos(math.radians(tangage)), math.sin(math.radians(tangage))
    lum = V._unit((-0.4, -0.5, 0.8))
    ht = max(m.hauteur for m in maillages) or 1.0
    rr = max(m.rayon for m in maillages) or 1.0
    ech = 0.9 * min(cote / (2.0 * rr), cote / (ht * cp + 2 * rr * sp))
    for n, m in enumerate(maillages):
        ox, oy = cote * n + cote / 2.0, cote - 0.06 * cote - rr * sp * ech

        def proj(p):
            x = p[0] * cy - p[1] * sy
            y = p[0] * sy + p[1] * cy
            return (ox + ech * x, oy - ech * (p[2] * cp + y * sp), y * cp - p[2] * sp)
        for nom in m.ordre:
            S_, F_ = m.parts[nom]
            col = m.couleurs[nom]
            P = [proj(p) for p in S_]
            for f in F_:
                tris = [(f[0], f[1], f[2])] if len(f) == 3 else [(f[0], f[1], f[2]), (f[0], f[2], f[3])]
                for a, b, c in tris:
                    nrm = V._unit(V._cross(V._sub(S_[b], S_[a]), V._sub(S_[c], S_[a])))
                    k = 0.45 + 0.55 * abs(V._dot(nrm, lum))
                    rgb = (int(col[0] * k), int(col[1] * k), int(col[2] * k))
                    _tri(pix, zb, w, h, P[a], P[b], P[c], rgb)
    _png(chemin, w, h, pix)


def _tri(pix, zb, w, h, a, b, c, rgb):
    x0 = max(0, int(min(a[0], b[0], c[0])))
    x1 = min(w - 1, int(max(a[0], b[0], c[0])) + 1)
    y0 = max(0, int(min(a[1], b[1], c[1])))
    y1 = min(h - 1, int(max(a[1], b[1], c[1])) + 1)
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-9:
        return
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            l1 = ((b[1] - c[1]) * (x + 0.5 - c[0]) + (c[0] - b[0]) * (y + 0.5 - c[1])) / d
            l2 = ((c[1] - a[1]) * (x + 0.5 - c[0]) + (a[0] - c[0]) * (y + 0.5 - c[1])) / d
            l3 = 1.0 - l1 - l2
            if l1 < 0 or l2 < 0 or l3 < 0:
                continue
            z = l1 * a[2] + l2 * b[2] + l3 * c[2]
            i = y * w + x
            if z >= zb[i]:   # déjà couvert par une face plus proche
                continue
            zb[i] = z
            pix[3 * i], pix[3 * i + 1], pix[3 * i + 2] = rgb


def images(dossier, cles):
    if not os.path.isdir(dossier):
        os.makedirs(dossier)
    for cle in cles or V.ORDRE:
        ms = [V.generer(cle, d, 1, 0) for d, _l in V.DETAILS]
        f = os.path.join(dossier, cle + ".png")
        rendre(ms, f)
        print(f, [m.nb_faces() for m in ms])


if __name__ == "__main__":
    if "--images" in sys.argv:
        i = sys.argv.index("--images")
        images(sys.argv[i + 1], sys.argv[i + 2:])
    else:
        sys.exit(0 if controle() else 1)
