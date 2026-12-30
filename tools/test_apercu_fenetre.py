# -*- coding: utf-8 -*-
"""L'aperçu de l'outil Fenêtre montre-t-il la fenêtre qui sera posée ? Toutes les formes de baie, cas limites compris.

    python3 -B tools/test_apercu_fenetre.py [--page image.svg]      (bibliothèque FRA-SUI dans hsf/)

1. Dessin contre objet : le contour de l'aperçu est le trou et le bord du cadre de l'objet posé ; chaque vantail dessiné entoure
   une vitre et une seule, à distance constante. Vantaux ouverts, l'objet pivote du côté où l'aperçu met la pointe du triangle,
   et ses poignées sont là où elles sont dessinées.
2. Dessin contre écran : les traits que l'aperçu en volume trace (gdl_apercu, vrai RhinoCommon) sont ceux du dessin, angles
   compris. Sauté, et dit, sans Rhino 9 sur le poste."""
from __future__ import division, print_function
import io
import json
import math
import os
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)
sys.path[:0] = [ROOT, os.path.join(ROOT, "rhino"), ICI]
import gdl_menuiserie_plan as M
import essai_fenetre
import hors_rhino
from gdl import Interpreter, Library, matrix
from gdl.scene import local_points, ouvertures

BORD = 0.006        # écart admis sur le contour (corde des arcs, arrondis)
VITRE = 0.06        # retrait de la vitre dans le vantail
POIGNEE = 11.0      # matière des poignées dans l'objet posé
JEU = 0.022         # écart admis sur ce retrait (l'objet FRA-SUI ne centre pas exactement ses montants)


def cas():
    """Réglages essayés : (forme, largeur, hauteur, hauteur des côtés, vantaux, reste)."""
    out = []
    for n, l, h in ((1, 0.8, 1.2), (1, 1.2, 1.25), (2, 1.6, 1.4), (3, 2.4, 2.2)):
        for cadre in (0.05, 0.06, 0.09):
            out.append(("rect", l, h, 0, n, {"cadre": cadre}))
            for f in (0.0, 0.3, 0.6, 9.0):           # flèche, en part de la largeur : nulle, moyenne, plus que le demi-cercle
                out.append(("anse", l, h, h - f * l, n, {"cadre": cadre}))
            for p in ("gauche", "droite"):
                out.append(("trapeze", l, h, 0.75 * h, n, {"cadre": cadre, "pente": p}))
    out += [("anse", 0.3, 0.4, 0.2, 1, {}), ("anse", 0.5, 0.8, 0.6, 1, {}), ("anse", 0.3, 0.4, 0.2, 2, {"cadre": 0.15}), ("anse", 0.4, 0.5, 0.3, 3, {}), ("anse", 6.0, 3.0, 2.4, 3, {}), ("anse", 8.0, 0.6, 0.5, 2, {"cadre": 0.15}),
            ("rect", 0.3, 0.4, 0, 1, {}), ("trapeze", 0.5, 0.8, 0.3, 1, {}), ("rect", 1.6, 1.4, 0, 2, {"meneau": 1})]
    for forme in ("rect", "anse", "trapeze"):          # chaque sens d'ouverture
        for n, l in ((1, 0.9), (2, 1.6), (3, 2.4)):
            for o, _lib in M.ouvertures(forme, n):
                for extra in ({}, {"oscillo": 1}, {"meneau": 1}, {"pente": "droite"}):
                    if not extra or (forme == "rect" and "oscillo" in extra) or (forme == "trapeze" and "pente" in extra) \
                            or (forme == "rect" and o == "francaise" and "meneau" in extra):
                        out.append((forme, l, 1.6, 1.25, n, dict(extra, ouverture=o)))
    return [M.normaliser(dict(r, forme=f, l=l, h=h, petit=p, vantaux=n, mur=0.3)) for f, l, h, p, n, r in out]


def feuilles(lib, r, angle):
    """(matière, points vus de l'intérieur (x, hauteur, profondeur)) de chaque pièce posée, vantaux ouverts de angle."""
    nom, d = M.vers_gdl(dict(r, angle=angle))
    s = Interpreter(lib).run_part(lib.find(nom), overrides=d)
    k = -1 if M.miroir(r) else 1
    out = []
    for f, mats in essai_fenetre.feuilles_monde(s.shapes):
        if f.kind in ("line", "plane"):
            continue
        P = []
        for q in local_points(f):
            q = matrix.apply(f.matrix, q)
            for m in reversed(mats):
                q = matrix.apply(m, q)
            P.append((k * q[0], q[1], q[2]))
        out.append((f.material, P))
    return out


def axe(A, B):
    """x de l'axe vertical autour duquel A est devenu B."""
    i = max(range(len(A)), key=lambda j: math.hypot(A[j][0] - A[0][0], A[j][2] - A[0][2]))
    t = math.atan2(B[i][2] - B[0][2], B[i][0] - B[0][0]) - math.atan2(A[i][2] - A[0][2], A[i][0] - A[0][0])
    c, s = math.cos(t), math.sin(t)
    dx, dz = B[0][0] - (c * A[0][0] - s * A[0][2]), B[0][2] - (s * A[0][0] + c * A[0][2])
    return ((1 - c) * dx - s * dz) / ((1 - c) ** 2 + s * s)


def fautes_sens(lib, r):
    """Paumelles et poignées dessinées là où l'objet pivote et là où il a ses poignées."""
    out = []
    dessin = M.dessin(r)
    pointes = sorted(p[1][0] for p, g in dessin if g == "ouvrant" and len(p) == 3 and p[0][0] == p[2][0]
                     and r["ouverture"] != "coulissant")
    if "angle" not in M.sans_objet(r):
        ferme, ouvert = feuilles(lib, r, 0.0), feuilles(lib, r, 30.0)
        axes = sorted(axe(a, b) for (m, a), (_m, b) in zip(ferme, ouvert)
                      if m == essai_fenetre.VITRE and max(math.hypot(p[0] - q[0], p[2] - q[2]) for p, q in zip(a, b)) > 0.01)
        if len(axes) != len(pointes) or any(abs(a - p) > 0.04 for a, p in zip(axes, pointes)):
            out.append("pivot de l'objet en x = %s, pointes dessinées en x = %s" % ([round(a, 2) for a in axes], [round(p, 2) for p in pointes]))
    posees = []
    for m, P in feuilles(lib, r, 0.0):
        if m == POIGNEE and max(q[1] for q in P) > 0:
            x = (min(q[0] for q in P) + max(q[0] for q in P)) / 2
            if not any(abs(x - y) < 0.02 for y in posees):
                posees.append(x)
    dessinees = sorted(p[0][0] for p, g in dessin if g == "poignee")
    if r["ouverture"] not in ("fixe", "coulissant") and \
            (len(posees) != len(dessinees) or any(abs(a - b) > 0.035 for a, b in zip(sorted(posees), dessinees))):
        out.append("poignées posées en x = %s, dessinées en x = %s" % ([round(a, 2) for a in sorted(posees)], [round(p, 2) for p in dessinees]))
    return out


def distance(q, P):
    """Du point q à la polyligne P."""
    m = 1e9
    for a, b in zip(P, P[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / n)) if n else 0.0
        m = min(m, math.hypot(q[0] - a[0] - t * dx, q[1] - a[1] - t * dy))
    return m


def semer(P, pas=0.04):
    """Points tous les pas le long de P, sommets compris."""
    out = []
    for a, b in zip(P, P[1:]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / pas))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return out + P[-1:]


def ecart(A, B):
    """Plus grande distance entre deux polylignes, dans les deux sens."""
    return max([distance(q, B) for q in semer(A)] + [distance(q, A) for q in semer(B)])


def dedans(q, P):
    n = False
    for a, b in zip(P, P[1:]):
        if (a[1] > q[1]) != (b[1] > q[1]) and q[0] < a[0] + (b[0] - a[0]) * (q[1] - a[1]) / (b[1] - a[1]):
            n = not n
    return n


def pose(lib, r):
    """(trou, bord extérieur du cadre, [vitres]) de l'objet posé, vus de l'intérieur."""
    nom, d = M.vers_gdl(r)
    s = Interpreter(lib).run_part(lib.find(nom), overrides=d, resol=M.facettes(r))
    k = -1 if M.miroir(r) else 1
    cadres, vitres = [], []
    for f, mats in essai_fenetre.feuilles_monde(s.shapes):
        if f.kind not in ("prism", "cprism") or not f.contours:
            continue
        P = []
        for x, y in f.contours[0]:
            q = matrix.apply(f.matrix, (x, y, 0.0))
            for m in reversed(mats):
                q = matrix.apply(m, q)
            P.append((k * q[0], q[1]))
        P.append(P[0])
        if f.material == essai_fenetre.VITRE:
            vitres.append(P)
        elif len(f.contours) > 1:
            cadres.append(P)
    trou = [(k * x, y) for x, y in ouvertures(s, r["mur"], r["retrait"])[0][0]]
    largeur = lambda P: max(q[0] for q in P) - min(q[0] for q in P)
    return trou + trou[:1], max(cadres, key=largeur), vitres


def fautes(r, trou, cadre, vitres):
    out = []
    dessin = M.dessin(r)
    contour = [p for p, g in dessin if g == "contour"][0]
    for nom, P in (("trou", trou), ("cadre", cadre)):
        e = ecart(contour, P)
        if e > BORD:
            out.append("%s à %.0f mm du contour dessiné" % (nom, 1000 * e))
    vantaux = [p for p, g in dessin if g == "vantail"]
    if len(vitres) != len(vantaux):
        out.append("%d vitres pour %d vantaux dessinés" % (len(vitres), len(vantaux)))
    for i, v in enumerate(vantaux):
        siennes = [w for w in vitres if all(dedans(q, v) for q in w)]
        if len(siennes) != 1:
            out.append("vantail %d : %d vitre(s) dedans" % (i + 1, len(siennes)))
            continue
        d = [distance(q, v) for q in semer(siennes[0])]
        if min(d) < VITRE - JEU or max(d) > VITRE + JEU:
            out.append("vantail %d : vitre à %.0f-%.0f mm du bord" % (i + 1, 1000 * min(d), 1000 * max(d)))
    return out


def traits(liste):
    """Traits dessinés par l'aperçu pour chaque réglage, ou None si Rhino manque."""
    if hors_rhino.manque():
        return None
    d = tempfile.mkdtemp()
    e, s = os.path.join(d, "e.json"), os.path.join(d, "s.json")
    with io.open(e, "w", encoding="utf-8") as f:
        f.write(json.dumps(liste))
    p = hors_rhino.lancer(os.path.join(ICI, "hors_rhino", "fenetre.py"), ROOT, e, s, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not os.path.exists(s):
        raise RuntimeError(p.stdout.decode("utf-8", "replace")[-1500:])
    with io.open(s, encoding="utf-8") as f:
        return json.loads(f.read())


def fautes_ecran(r, lignes):
    """Chaque sommet du dessin est touché par un trait, et chaque trait suit le dessin."""
    P = [p for p, _g in M.dessin(r)]
    segs = [[(a, b), (c, d)] for _coul, a, b, c, d in lignes]
    rogne = max(min(distance(q, s) for s in segs) for p in P for q in p)
    hors = max(min(distance(((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2), p) for p in P) for s in segs)
    e = max(rogne, hors)
    return ["traits de l'aperçu à %.0f mm du dessin" % (1000 * e)] if e > 0.001 else []


def page(chemin, liste, objets, ecrans, choix):
    """Image de contrôle : objet posé (noir, vitres bleues) et traits de l'aperçu (orange)."""
    o, cw, ch, cols = [], 300, 320, 4
    for n, i in enumerate(choix):
        r, (trou, cadre, vitres) = liste[i], objets[i]
        k = min(260 / r["l"], 260 / r["h"])
        x0, y0 = (n % cols) * cw + cw / 2, (n // cols) * ch + ch - 15
        for P, c, w in [(cadre, "#222", 3)] + [(v, "#19a7c9", 2) for v in vitres]:
            o.append('<polyline points="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (
                " ".join("%.1f,%.1f" % (x0 + k * x, y0 - k * y) for x, y in P), "#d5eef5" if c != "#222" else "none", c, w))
        segs = [((a, b), (c, d)) for _c, a, b, c, d in ecrans[i]] if ecrans else [s for p, _g in M.dessin(r) for s in zip(p, p[1:])]
        o += ['<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#ff8800" stroke-width="1.4"/>' % (
            x0 + k * a[0], y0 - k * a[1], x0 + k * b[0], y0 - k * b[1]) for a, b in segs]
        o.append('<text x="%d" y="%d" font-size="12" font-family="Helvetica">%s, l %s, h %s, côtés %s</text>' % (
            x0 - cw / 2 + 12, y0 - ch + 32, dict(M.FORMES)[r["forme"]], r["l"], r["h"], r["petit"] if r["forme"] != "rect" else "-"))
    with io.open(chemin, "w", encoding="utf-8") as f:
        f.write(u'<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><rect width="%d" height="%d" fill="white"/>%s</svg>' % (
            2 * (cw * cols, ch * ((len(choix) + cols - 1) // cols)) + ("".join(o),)))


def main():
    hsf = os.path.join(ROOT, "hsf")
    dossiers = [os.path.join(hsf, d) for d in (os.listdir(hsf) if os.path.isdir(hsf) else []) if "FRA-SUI" in d]
    if not dossiers:
        print("test_apercu_fenetre : non passé, bibliothèque FRA-SUI introuvable dans hsf/.")
        return None
    lib, liste = Library(dossiers), cas()
    ecrans = traits(liste)
    if ecrans is None:
        print("Traits de l'aperçu non vérifiés, introuvable sur ce poste : " + hors_rhino.manque())
    mauvais, objets = 0, []
    for i, r in enumerate(liste):
        objets.append(pose(lib, r))
        f = fautes(r, *objets[-1]) + fautes_sens(lib, r) + (fautes_ecran(r, ecrans[i]) if ecrans else [])
        mauvais += bool(f)
        if f:
            print("NON %s l %s h %s côtés %s, %d vantail(aux), cadre %s : %s" % (r["forme"], r["l"], r["h"], r["petit"], r["vantaux"], r["cadre"], " ; ".join(f)))
    if "--page" in sys.argv:
        vus = [i for i, r in enumerate(liste) if r["cadre"] == 0.06]
        page(sys.argv[sys.argv.index("--page") + 1], liste, objets, ecrans, vus)
    print("Aperçu de la fenêtre : %d réglages sur %d fidèles à l'objet posé." % (len(liste) - mauvais, len(liste)))
    return False if mauvais else None if ecrans is None else True


if __name__ == "__main__":
    fait = main()
    sys.exit(2 if fait is None else 0 if fait else 1)      # 2 : rien n'a été vérifié
