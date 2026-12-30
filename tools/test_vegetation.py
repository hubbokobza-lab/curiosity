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
    # rien ne dépasse de l'emprise : chaque sujet est à son rayon du bord au moins (buis et pelouse
    # par défaut : 4,44 sujets par m², 0,27 m, rayons réels 0,32 et 0,38 m)
    for r, W, H in ((0.32, 5.0, 3.0), (0.38, 6.0, 4.0)):
        rect = [(0, 0, 0), (W, 0, 0), (W, H, 0), (0, H, 0)]
        for graine in (38, 69, 100):
            m = S.massif(rect, 4.44, 0.27, graine, None, 0.0, None, 0.0, [r])
            assert abs(len(m) - 4.44 * W * H) <= 2, len(m)
            for q in m:
                d = min(q[0], q[1], W - q[0], H - q[1])
                assert d >= r - 1e-6 and abs(q[6] - d) < 1e-6 and q[5] == 0, (q, d)
            # le bord est garni : à 10 cm du contour, chacun des quatre côtés est couvert à 90 % au moins
            # (l'ancien semis, tiré au hasard, en laissait jusqu'au tiers nu)
            for cote in range(4):
                vus = 0
                for i in range(200):
                    t = 0.1 + (i + 0.5) / 200.0 * ((W if cote % 2 == 0 else H) - 0.2)
                    x, y = ((t, 0.1), (W - 0.1, t), (t, H - 0.1), (0.1, t))[cote]
                    if [1 for q in m if (q[0] - x) ** 2 + (q[1] - y) ** 2 <= r * r]:
                        vus += 1
                assert vus >= 180, (r, graine, cote, vus)
    # contour courbe (plus de 24 sommets : interrogé par cases) avec un trou : ni dehors, ni dans le
    # trou, ni à moins de son rayon de l'un ou de l'autre
    c = [(20 + 15 * math.cos(2 * math.pi * i / 240), 12 + 9 * math.sin(2 * math.pi * i / 240)) for i in range(240)]
    trou = [(20 + 3 * math.cos(2 * math.pi * i / 48), 12 + 3 * math.sin(2 * math.pi * i / 48)) for i in range(48)]
    zone = S.Zone([c, trou])
    assert abs(zone.aire() - (math.pi * 15 * 9 - math.pi * 9)) < 1.0, zone.aire()
    assert zone.dedans(10, 12) and not zone.dedans(20, 12) and not zone.dedans(0, 0)
    m = S.semer([c, trou], 1.0, 0.3, 4, None, 0.0, None, 0.0, [0.38])
    assert len(m) > 350, len(m)
    for q in m:
        assert zone.dedans(q[0], q[1]) and zone.bord(q[0], q[1]) >= 0.38 - 1e-6, q
        assert q[6] <= zone.bord(q[0], q[1]) + 1e-6       # la distance rendue ne surestime jamais
    assert len([q for q in m if 3.3 < math.hypot(q[0] - 20, q[1] - 12) < 3.5]) > 20   # le tour du trou est garni
    # emprise trop étroite pour le rayon : des sujets quand même, à 35 % du rayon au moins (à réduire à la pose)
    m = S.massif([(0, 0), (8, 0), (8, 0.5), (0, 0.5)], 4.44, 0.27, 5, None, 0.0, None, 0.0, [0.38])
    assert len(m) >= 10 and min(q[6] for q in m) >= 0.35 * 0.38 - 1e-6, len(m)
    # mélange : chaque essence à son rayon du bord, dans ses proportions ; un arbre (rayon nul) y a son
    # pied seulement, et ne va pas dans le rang de bordure
    m = S.massif(carre, 2.0, 0.3, 5, None, 0.0, None, 0.0, [0.3, 1.0, 0.0], [50, 20, 30])
    assert [len([q for q in m if q[5] == t]) for t in (0, 1, 2)] == [100, 40, 60], len(m)
    assert min(q[6] for q in m if q[5] == 0) >= 0.3 - 1e-6 and min(q[6] for q in m if q[5] == 1) >= 1.0 - 1e-6
    assert len([q for q in m if q[5] == 2 and q[6] < 0.3]) < 30
    # relief avec le contour de la surface : dans une maille à cheval sur le bord, l'altitude vient
    # des coins relevés ; on plante jusqu'au contour, pas au-delà
    g2 = dict(g, bords=[[(0.6, 0.6), (10, 0.6), (10, 10), (0.6, 10)]])
    rel = S.sur_grille(g2, 1.0, 0.3, 5, None, 0.0, [0.2])
    assert len(rel) >= 80 and all(q[0] >= 0.8 - 1e-6 and q[1] >= 0.8 - 1e-6 for q in rel), len(rel)
    assert [q for q in rel if q[0] < 1 and q[1] < 1] and all(abs(q[2] - 0.1 * q[0]) < 0.06 for q in rel)
    assert S.altitude_grille(g, 0.5, 0.5) is None and abs(S.altitude_grille(g, 0.5, 0.5, True) - 0.0667) < 0.01

    # la pose rejouée sur les vrais maillages (ce que fait gdl_vegetation.planter : variante au hasard,
    # rotation, taille variée de 15 %, puis sujet réduit s'il dépasserait) : aucun sommet hors du
    # contour, alors que le rayon réel d'une touffe dépasse l'envergure déclarée
    import random
    for cle, W, H in (("buis", 5.0, 3.0), ("pelouse", 6.0, 4.0)):
        formes = []
        for i in range(4):
            m = V.generer(cle, "intermediaire", 1, i)
            m.mesurer()
            formes.append(([q for mat in m.ordre for q in m.parts[mat][0]], m.rayon))
        r = max(f[1] for f in formes)
        assert r >= V.ESPECES[cle]["envergure"] / 2.0, (cle, r)
        rnd = random.Random(7)
        pire, sujets = 0.0, 0
        for (x, y, _z, _u, _v, _t, bord) in S.massif([(0, 0), (W, 0), (W, H), (0, H)], 4.44, 0.27, 38, None, 0.0,
                                                     None, 0.0, [r]):
            ech, rot = 1.0 + 0.15 * (2 * rnd.random() - 1), 2 * math.pi * rnd.random()
            som, rv = formes[int(rnd.random() * 4) % 4]
            if rv * ech > bord:
                ech = bord / rv
            co, si = math.cos(rot), math.sin(rot)
            sujets += 1
            for q in som:
                px, py = x + ech * (co * q[0] - si * q[1]), y + ech * (si * q[0] + co * q[1])
                pire = max(pire, -px, -py, px - W, py - H)
        assert sujets > 60 and pire <= 1e-6, (cle, sujets, pire)
        print("%s en massif de %g x %g m : %d sujets, rayon réel %.2f m (déclaré %.2f), dépassement %.4f m"
              % (cle, W, H, sujets, r, V.ESPECES[cle]["envergure"] / 2.0, max(0.0, pire)))

    # les six familles ont chacune des essences, et toute essence a sa famille
    for fam, _lab in V.FAMILLES:
        assert V.de_famille(fam), fam
    assert sum(len(V.de_famille(f)) for f, _l in V.FAMILLES) == len(V.ORDRE)

    al = S.le_long([(0, 0, 0), (10, 0, 0), (10, 10, 0)], 2.0)
    assert len(al) == 11, len(al)
    al2 = S.le_long([(0, 0, 0), (10, 0, 0)], 2.0, lambda u, p: 2.0 if u > 0.5 else 1.0)
    assert len(al2) > 6
    # planter() attend sept valeurs par sujet, quel que soit le support (point, ligne, massif)
    al3 = S.le_long([(0, 0, 0), (0, 0, 0)], 2.0)
    assert all(len(q) == 7 for q in al + al2 + al3), "alignement : sept valeurs par sujet"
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
