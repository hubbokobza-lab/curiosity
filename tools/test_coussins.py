# -*- coding: utf-8 -*-
"""Calcul des coussins (rhino/coussin_plan.py), sans Rhino : couture fermée, volume, épaisseur, tissu qui ne s'étire pas, aucune
traversée du support ni d'un autre coussin, répétition au nombre près, contours refusés ; puis pose des coussins avec le vrai
RhinoCommon (tools/hors_rhino/coussins.py) : blocs, supports imbriqués, recalcul, forme modifiée, matières.

    python3 -B tools/test_coussins.py              tout, plusieurs cas à la fois (1 min) ; IronPython compris si Rhino 9 est là
    python3 -B tools/test_coussins.py --court      les cas en finesse « légère » seulement (15 s)
Rend 1 si un essai échoue, 2 si IronPython n'a pas pu être essayé."""
from __future__ import division, print_function
import math
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "rhino"))
import coussin_plan as C  # noqa: E402
import tissu as T  # noqa: E402

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
CARRE = [(0, 0), (0.45, 0), (0.45, 0.45), (0, 0.45)]
LONG = [(0, 0), (0.6, 0), (0.6, 0.35), (0, 0.35)]
ROND = [(0.24 + 0.24 * math.cos(math.pi * i / 45), 0.24 + 0.24 * math.sin(math.pi * i / 45)) for i in range(90)]
HARICOT = [(0.35 * math.cos(a), 0.2 * math.sin(a) - 0.19 * math.cos(a) ** 2) for a in [math.pi * i / 60 for i in range(120)]]
EQUERRE = [(0, 0), (0.7, 0), (0.7, 0.3), (0.3, 0.3), (0.3, 0.7), (0, 0.7)]
SOL = [(-2, -2, 0), (4, -2, 0), (4, 3, 0), (-2, 3, 0)], [(0, 1, 2, 3)]


def boite(x0, y0, z0, x1, y1, z1):
    P = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return P, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def penche(degres):
    a = math.radians(degres)
    return X, (0.0, math.cos(a), math.sin(a)), (0.0, -math.sin(a), math.cos(a))


SIEGE = [(0, 0, 0, 1.6, 0.85, 0.42), (0, 0.6, 0.42, 1.6, 0.85, 0.9)]     # assise et dossier
# nom -> (boîtes du support, feuille, [(contour, origine, axes, réglages)])
CAS = {
    "carré sur le sol": ([], SOL, [(CARRE, (0, 0, 0.1), (X, Y, Z), {})]),
    "carré, fine": ([], SOL, [(CARRE, (0, 0, 0.1), (X, Y, Z), {"finesse": "fine"})]),
    "rond": ([], SOL, [(ROND, (0, 0, 0.1), (X, Y, Z), {})]),
    "haricot": ([], SOL, [(HARICOT, (0, 0, 0.1), (X, Y, Z), {})]),
    "équerre": ([], SOL, [(EQUERRE, (0, 0, 0.0), (X, Y, Z), {})]),
    "deux adossés": (SIEGE, None, [(CARRE, (0.1, 0.36, 0.46), penche(68), {}), (CARRE, (0.7, 0.36, 0.46), penche(68), {"graine": 4, "bouton": "centre"})]),
    "pile de trois": (SIEGE[:1], None, [(CARRE, (0.5 + 0.03 * i, 0.1, 0.5 + 0.2 * i), (X, Y, Z), {"graine": i + 1, "finesse": "legere"}) for i in range(3)]),
    "capiton": (SIEGE[:1], None, [(LONG, (0.4, 0.1, 0.42), (X, Y, Z), {"bouton": "capiton", "epaisseur": 0.12})]),
    "plan 2 cm dans l'assise": (SIEGE[:1], None, [(CARRE, (0.4, 0.1, 0.40), (X, Y, Z), {"finesse": "legere"})]),
    "plan à l'envers": (SIEGE[:1], None, [(CARRE, (0.9, 0.1, 0.45), ((-1.0, 0.0, 0.0), Y, (0.0, 0.0, -1.0)), {"finesse": "legere"})]),
    "à cheval sur le bord": (SIEGE[:1], None, [(CARRE, (0.4, -0.15, 0.45), (X, Y, Z), {"finesse": "legere"})]),
    "sans support": ([], None, [(CARRE, (0, 0, 1.0), penche(30), {"finesse": "legere"})]),
    "plat et mou": ([], SOL, [(CARRE, (0, 0, 0.05), (X, Y, Z), {"finesse": "legere", "gonflage": 20, "fermete": 0, "plis_couture": 100, "plis_coin": 100})]),
    "très gonflé": ([], SOL, [(CARRE, (0, 0, 0.05), (X, Y, Z), {"finesse": "legere", "gonflage": 100, "fermete": 100, "epaisseur": 0.25, "plis_couture": 0, "plis_coin": 0})]),
}
CASSES = [("papillon", [(0, 0), (1, 1), (1, 0), (0, 1)]), ("trop petit", [(0, 0), (0.05, 0), (0.05, 0.05), (0, 0.05)]),
          ("trop grand", [(0, 0), (4, 0), (4, 4), (0, 4)]), ("deux points", [(0, 0), (1, 0)])]


def dans_maillage(P, F, points):
    """Points à l'intérieur d'un maillage fermé, par comptage des faces au-dessus : rien de commun avec le contact du moteur."""
    pas, cases = 0.02, {}
    for f in F:
        A = [P[i] for i in f]
        for i in range(int(min(p[0] for p in A) // pas), int(max(p[0] for p in A) // pas) + 1):
            for j in range(int(min(p[1] for p in A) // pas), int(max(p[1] for p in A) // pas) + 1):
                cases.setdefault((i, j), []).append(A)
    out = []
    for x, y, z in points:
        x, y, n = x + 1.13e-7, y + 2.71e-7, 0
        for a, b, c in cases.get((int(x // pas), int(y // pas)), []):
            w = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if not w:
                continue
            v = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / w
            t = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / w
            if v >= 0 and t >= 0 and v + t <= 1 and a[2] + v * (b[2] - a[2]) + t * (c[2] - a[2]) > z:
                n += 1
        if n % 2:
            out.append((x, y, z))
    return out


def faire(contour, O, axes, reglages, obstacle):
    res = {}
    for _a in C.calculer(contour, (O,) + tuple(axes), C.regler(reglages), obstacle, res):
        pass
    return res


def signature(res):
    return "%.9f %.9f %d" % (res["volume"], sum(p[0] + 2.0 * p[1] + 3.0 * p[2] for p in res["points"]), len(res["points"]))


def controler(nom):
    """(nom, [défauts], ligne d'état, secondes)"""
    t0, (boites, feuille, liste) = time.time(), CAS[nom]
    support = T.ContactMaillage([boite(*b) for b in boites] + ([feuille] if feuille else [])) if boites or feuille else None
    ko, faits, dit = [], [], []
    for k, (contour, O, axes, reg) in enumerate(liste):
        ob = T.Obstacles(([support] if support else []) + [T.ContactMaillage([f]) for f in faits]) if support else None
        res = faire(contour, O, axes, reg, ob)
        P, F, r = res["points"], res["dessus"] + res["dessous"], C.regler(reg)
        cotes = {}
        for f in F:
            for i in range(3):
                e = (f[i], f[(i + 1) % 3])
                cotes[e] = cotes.get(e, 0) + 1
        if any(n != 1 or (b, a) not in cotes for (a, b), n in cotes.items()):
            ko.append(u"enveloppe pas fermée, ou faces retournées")
        dessus, dessous = [set((f[i], f[(i + 1) % 3]) for f in res[c] for i in range(3)) for c in ("dessus", "dessous")]
        B = res["couture"]
        for a, b in zip(B, B[1:] + B[:1]):
            if not ((a, b) in dessus and (b, a) in dessous or (b, a) in dessus and (a, b) in dessous):
                ko.append(u"couture : une arête n'est pas entre les deux faces")
                break
        if any(not -50 < c < 50 for p in P for c in p):
            ko.append(u"point parti au loin")
        if not res["volume"] > 0.1 * C.volume_plein(res["contour"]):
            ko.append(u"volume %.4f" % res["volume"])
        if res["epaisseur"] > r["epaisseur"] * 1.05:
            ko.append(u"épaisseur gonflée %.3f pour %.3f" % (res["epaisseur"], r["epaisseur"]))
        L = [(T._dist(P[a], P[b]), C._long(res["plat"][a], res["plat"][b])) for a, b in T.aretes(F)[0]]
        etire = sum(a for a, _b in L) / sum(b for _a, b in L)
        if etire > 1.02:
            ko.append(u"tissu étiré de %.1f %%" % (100 * etire - 100))
        essai = list(P) + [tuple(sum(P[i][q] for i in f) / 3.0 for q in range(3)) for f in F]
        for b in boites:
            d = max(min(p[0] - b[0], b[3] - p[0], p[1] - b[1], b[4] - p[1], p[2] - b[2], b[5] - p[2]) for p in essai)
            if d > 0.0005:
                ko.append(u"entre de %.1f mm dans le support" % (1000 * d))
        if feuille and min(p[2] for p in essai) < -0.0005:
            ko.append(u"passe sous le sol de %.1f mm" % (-1000 * min(p[2] for p in essai)))
        for Q, G in faits:
            n = len(dans_maillage(Q, G, essai)) + len(dans_maillage(P, F, Q))
            if n:
                ko.append(u"%d points dans un autre coussin" % n)
        if support and not faits:
            bas = min(p[2] for p in P)
            sol = 0.0 if feuille else 0.42
            if bas > sol + 0.012:
                ko.append(u"ne touche pas son support (%.1f mm)" % (1000 * (bas - sol)))
        faits.append((P, F))
        dit.append(u"%d faces, %.1f l, %.0f mm" % (len(F), 1000 * res["volume"], 1000 * res["epaisseur"]))
    return nom, ko, u" ; ".join(dit), time.time() - t0


def repetition(_=None):
    """Deux calculs de suite donnent le même coussin au nombre près ; une autre graine, un autre coussin de même volume."""
    cas = (CARRE, (0, 0, 0.1), (X, Y, Z))
    S = []
    for g in (1, 1, 2):
        S.append(faire(*(cas + ({"finesse": "legere", "graine": g}, T.ContactMaillage([SOL])))))
    a, b, c = [signature(s) for s in S]
    ko = ([] if a == b else [u"deux calculs identiques diffèrent"]) + ([] if a != c else [u"la graine ne change rien"])
    if abs(S[0]["volume"] / S[2]["volume"] - 1) > 0.08:
        ko.append(u"la graine change le volume de plus de 8 %")
    return ko, a


def refus():
    ko = []
    for nom, c in CASSES:
        try:
            faire(c, (0, 0, 0), (X, Y, Z), {}, None)
            ko.append(u"%s : accepté" % nom)
        except C.Refus:
            pass
    return ko


def ligne(t):
    sys.stdout.write((t if sys.version_info[0] > 2 else t.encode("utf-8")) + "\n")
    sys.stdout.flush()


def tout():
    import multiprocessing as mp
    import subprocess
    court = "--court" in sys.argv
    noms = [n for n in CAS if not court or all(q[3].get("finesse") == "legere" for q in CAS[n][2])]
    noms.sort(key=lambda n: (-("fine" in n), -len(CAS[n][2])))
    faux, t0 = 0, time.time()
    iron = None
    if os.path.exists("/Applications/Rhino 9.app") or os.path.exists("/Applications/RhinoWIP.app"):
        lancer = [sys.executable, "-B", os.path.join(ICI, "hors_rhino.py")]
        iron = subprocess.Popen(lancer + [os.path.abspath(__file__)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        pose = subprocess.Popen(lancer + [os.path.join(ICI, "hors_rhino", "coussins.py")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    bassin = mp.Pool(min(5, max(1, mp.cpu_count() // 2)))
    rep = bassin.apply_async(repetition)
    for nom, ko, dit, t in bassin.imap_unordered(controler, noms):
        faux += bool(ko)
        ligne(u"%-4s %-24s %5.1f s  %s%s" % (u"FAUX" if ko else u"ok", nom, t, dit, u"  << " + u" ; ".join(ko) if ko else u""))
    ko, sig = rep.get()
    bassin.close()
    R = refus()
    faux += bool(ko) + bool(R)
    ligne(u"%-4s répétition %s %s" % (u"FAUX" if ko else u"ok", sig, u" ; ".join(ko)))
    ligne(u"%-4s contours refusés %s" % (u"FAUX" if R else u"ok", u" ; ".join(R)))
    code = 0
    if iron is None:
        ligne(u"IronPython : NON ESSAYÉ (Rhino 9 absent)")
        code = 2
    else:
        s = pose.communicate()[0].decode("utf-8", "replace")
        L = [l for l in s.splitlines() if l.startswith(("OK ", "FAUX "))]
        for l in L:
            ligne(u"  pose  " + l)
        faux += len([l for l in L if l.startswith("FAUX")])
        if not L or not L[-1].endswith("FIN"):
            ligne(u"FAUX pose interrompue\n" + s[-900:])
            faux += 1
        s = iron.communicate()[0].decode("utf-8", "replace")
        m = [l.split(" ", 1)[1].strip() for l in s.splitlines() if l.startswith("SIGNATURE ")]
        if not m:
            ligne(u"IronPython : NON ESSAYÉ\n" + s[-600:])
            code = 2
        else:
            faux += m[0] != sig
            ligne(u"%-4s IronPython : %s" % (u"ok" if m[0] == sig else u"FAUX", m[0]))
    ligne(u"%s en %.0f s" % (u"%d FAUX" % faux if faux else u"tout est bon", time.time() - t0))
    return 1 if faux else code


if __name__ == "__main__":
    sys.exit(tout())
elif __name__ == "<module>":             # IronPython, par tools/hors_rhino.py
    ligne(u"SIGNATURE " + repetition()[1])
