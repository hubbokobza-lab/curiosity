# -*- coding: utf-8 -*-
"""Céramiques et verres : calcul des pièces, fenêtre manipulée sans Rhino, puis pose et disposition avec le vrai RhinoCommon.

    python3 -B tools/test_terre.py [--calcul] [--page fichier.html]        (30 s ; rend 2 si Rhino 9 manque : la pose n'est pas essayée)

Chaque contrôle est d'abord essayé sur une pièce faussée exprès, qu'il doit refuser."""
from __future__ import print_function, division
import contextlib
import io
import os
import random
import subprocess
import sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(ICI, "..", "rhino"), ICI]
import terre_edit as E
import terre_plan as C
import tour_plan as T

fautes, faits = [], [0]


def dit(ok, quoi):
    faits[0] += 1
    if not ok:
        fautes.append(quoi)
        print("  FAUTE   " + quoi)


def corps(M):
    """Le corps d'un seul tenant : avec une coulure, ses deux morceaux ne ferment qu'ensemble."""
    S, F = [], []
    for n, s, f in M:
        if n in ("corps", "coulure"):
            F += [tuple(a + len(S) for a in q) for q in f]
            S = S + s
    return T.souder(S, F)


def defaut(M):
    for S, F in [corps(M)] + [(s, f) for n, s, f in M if n not in ("corps", "coulure")]:
        if T.aretes_libres(F):
            return "ouvert"
        if T.volume(S, F) <= 0:
            return "retourné"
    return ""


def paroi(v):
    """Plus petite épaisseur entre les deux profils, mesurée hors de l'arrondi de la lèvre."""
    ext, inte = C.dehors(v), C.dedans(v)
    return min(min(C._distance(p, a, b) for a, b in zip(ext, ext[1:])) for p in inte if p[1] < v["hauteur"] - 1e-6)


# ---- 1. le calcul
v = C.valeurs("bol")
S, F = C.morceaux(v)[0][1:]
dit(defaut([("corps", S, F[1:])]) == "ouvert", "contrôle : une pièce percée est vue")
dit(defaut([("corps", S, [tuple(reversed(f)) for f in F])]) == "retourné", "contrôle : une pièce retournée est vue")
for c, nom in E.MODELES:
    v = C.valeurs(c)
    for fin in ("silhouette", "intermediaire", "complet"):
        M = C.morceaux(v, fin)
        dit(defaut(M) == "", "%s, %s : %s" % (nom, fin, defaut(M)))
        n = sum(len(m[2]) for m in M)
        dit(n <= 8000 and sum(1 for m in M for f in m[2] if len(f) == 3) == 0, "%s, %s : %d faces, en quadrilatères" % (nom, fin, n))
    if not v["plein"]:
        dit(paroi(v) >= 0.97 * v["epaisseur"], "%s : paroi de %.2f mm au lieu de %.2f" % (nom, 1000 * paroi(v), 1000 * v["epaisseur"]))
    creux = corps(C.morceaux(v))
    plein = T._fermer([[q] * 56 for q in C.dehors(v)], [[2 * C.PI * j / 56 for j in range(56)]] * len(C.dehors(v)))
    dit(T.volume(*creux) < (0.99 if v["plein"] else 0.60) * T.volume(*plein), "%s : creux" % nom)
    a = C.morceaux(dict(v, irregularites=0.0))[0][1]
    b = C.morceaux(dict(v, irregularites=1.0))[0][1]
    dit(C.morceaux(v) == C.morceaux(v), "%s : même graine, même pièce" % nom)
    r = [((p[0] ** 2 + p[1] ** 2) ** .5, (q[0] ** 2 + q[1] ** 2) ** .5) for p, q in zip(a, b)]
    e = max(abs(x - y) / max(x, 0.01) for x, y in r)
    dit(0.004 < e < 0.03, "%s : irrégularités légères, %.1f %%" % (nom, 100 * e))
    if not v["bec"]:
        k = [round((p[0] ** 2 + p[1] ** 2) ** .5, 7) for p in a[:56]]
        dit(max(k) - min(k) < 1e-6, "%s : à zéro, la pièce est ronde" % nom)
    for m in M:                 # anses : bouts noyés dans la paroi, milieu dehors
        if m[0] == "anse":
            prof, n = C._corps(v), 12
            jeu = [(p[0] ** 2 + p[1] ** 2) ** .5 - C.rayon_a(prof, p[2]) for p in m[1]]
            bouts, N = jeu[:n] + jeu[-2 - n:-2], (len(m[1]) - 2) // n
            dit(max(bouts) < -0.2 * v["epaisseur"] and min(jeu) > -0.8 * v["epaisseur"], "%s : bouts de l'anse dans la paroi (%.1f à %.1f mm)" % (nom, 1000 * min(jeu), 1000 * max(bouts)))
            dit(min(jeu[n * (N // 4):n * (3 * N // 4)]) > 0.004, "%s : l'anse laisse passer les doigts" % nom)
g = random.Random(5)
for i in range(120):
    c = g.choice(E.MODELES)[0]
    v = dict(C.valeurs(c), graine=i + 1, irregularites=g.random(), coulure=g.choice(["", "bleu", "blanc"]), couvercle=g.choice([0, 0, 1]), bouton=g.choice([0, 1]))
    for k in E.PROFIL:
        v[k] *= g.uniform(.6, 1.6)
    v = E.accorder(v)
    if v["jambe"]:
        v["anse"] = ""
    M = C.morceaux(v, "intermediaire")
    dit(defaut(M) == "", "au hasard %d (%s) : %s" % (i, c, defaut(M)))
    dit(v["coulure"] == "" or len(M[1][2]) > 40, "au hasard %d : une coulure visible" % i)

# ---- 2. les réglages et les gestes
v = E.accorder({"modele": "vase_boule"}, "modele")
w = E.accorder(dict(v, h_panse=0.22), "h_panse")
dit(w["z_col"] > w["z_panse"], "une panse montée pousse le col")
w = E.accorder(dict(v, couvercle=1), "couvercle")
w = E.accorder(dict(w, bec=1), "bec")
dit(w["bec"] and not w["couvercle"], "un bec retire le couvercle")
p = v["profil"]
for n, r, z in E.poignees(p):
    q = E.tirer(p, n, r + 0.01, z + 0.01)
    dit(abs(q[n] - p[n] - 0.02) < 1e-9, "tirer %s de 1 cm : 2 cm de diamètre en plus" % n)
    dit(E.tirer(p, n, r, z)[n] == p[n], "tirer %s sur place ne change rien" % n)
dit(abs(E.tirer(p, "levre", .04, .30)["hauteur"] - .30) < 1e-9, "tirer la lèvre règle la hauteur")
for c, _n in E.MODELES:
    v = E.accorder({"modele": c}, "modele")
    dit(all(abs(v[k] - C.valeurs(c)[k]) < 1e-9 for k in E.PROFIL), c + " : le modèle repris tel quel")
    dit(E.accorder(v) == v, c + " : remettre d'accord deux fois ne change rien")
    arrondi = dict(v, **dict((k, round(v[k], 3)) for k in ("h_panse", "h_col", "h_jambe")))
    dit(abs(E.accorder(arrondi)["z_panse"] - v["z_panse"]) < 1e-9, c + " : une hauteur arrondie par la fenêtre ne change pas la forme")
    A, _B, Z = C.taille(C.valeurs(c))
    t = C.taille(E.a_la_taille(c, 1.3 * A, 1.2 * Z))
    dit(abs(t[2] / Z - 1.2) < .05 and abs(t[0] / A - 1.3) < .12, "%s : à la taille demandée par une disposition" % c)

# ---- 3. la fenêtre, sans Rhino
code = """
import contextlib, io, os, sys
sys.path.insert(0, %r)
import test_vignettes as TV, faux_eto as FE
sys.meta_path.insert(0, TV.Remplacant()); FE.installer(); sys.path.insert(0, %r)
import gdl_apercu
class Vue(FE.Panel):
    def __init__(s, c):
        FE.Panel.__init__(s); s.Size = FE.Size(c, c); s.g = None
    def souligner(s, n): pass
    def set_geometry(s, g): s.g = g
    def page(s): return '<div class="vue" style="%%s">aperçu en volume</div>' %% s.boite()
gdl_apercu.creer = lambda cote=340: Vue(cote)
import gdl_core as core, gdl_habillage as H, gdl_terre as G
s = G.spec("pichet"); v = core.defaults_of(s["tabs"], s["general"])
f = io.StringIO()
with contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
    d = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], v, 100.0, "cm", s["constrain"], lambda v: [], None, H.pour(s))
w = d.ctrl["profil"]
class P(object):
    def __init__(s, x, y): s.Location = type("L", (), {"X": float(x), "Y": float(y)})(); s.Handled = False
ok = []
for n, x, y in list(w.points()):
    avant = dict(w.pile)
    w._bas(None, P(x, y)); w._bouge(None, P(x + 12, y)); w._lache(None, P(x + 12, y)); d._refresh(None, None)
    ok.append((n, w.pile[n] > avant[n] + .002, abs(d.values[n] - w.pile[n]) < 1e-3))
page = sys.argv[1] if len(sys.argv) > 1 else ""
if page:
    io.open(page, "w", encoding="utf-8").write(FE.page([(d, "Céramiques et verres")]))
print("GESTES", ok); print("TRACES", f.getvalue()[-600:] if "Traceback" in f.getvalue() else "")
""" % (ICI, os.path.join(ICI, "..", "rhino"))
page = [sys.argv[sys.argv.index("--page") + 1]] if "--page" in sys.argv else []
r = subprocess.run([sys.executable, "-B", "-c", code] + page, capture_output=True, text=True)
lignes = dict(l.split(" ", 1) for l in r.stdout.splitlines() if " " in l)
gestes = eval(lignes.get("GESTES", "[]"))
dit(len(gestes) == 4 and all(a and b for _n, a, b in gestes), "fenêtre : les quatre points tirés règlent la pièce %s %s" % (gestes, r.stderr[-900:]))
dit(not lignes.get("TRACES", "").strip(), "fenêtre : aucune erreur attrapée " + r.stdout[-700:])

# ---- 4. la pose
code2 = 0
if "--calcul" not in sys.argv:
    import hors_rhino
    if hors_rhino.manque():
        print("Pose non essayée : il manque %s." % hors_rhino.manque())
        code2 = 2
    else:
        hors_rhino.construire()
        essais = [(u, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(ICI, "hors_rhino", "terre.py"), os.path.dirname(ICI), u],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)) for u in ("cm", "m")]
        for u, p in essais:
            s = p.communicate()[0].decode("utf-8", "replace")
            dit(s.strip().endswith("\n0 faute(s)"), "pose en %s :\n%s" % (u, "\n".join(l for l in s.splitlines() if not l.startswith("  ok"))))
print("%d contrôles, %d faute(s)." % (faits[0], len(fautes)))
sys.exit(1 if fautes else code2)
