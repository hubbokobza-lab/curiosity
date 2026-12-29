# -*- coding: utf-8 -*-
"""Mur-rideau qui suit une surface, sans Rhino : cadres balayés et panneaux découpés dans des surfaces dont on connaît
l'équation (plan, onde dans un sens, onde dans les deux). Contrôle : volumes fermés, écart à la vraie surface, section et
épaisseur gardées, onglets jointifs, retrait des panneaux ; prévoit les faces de rendu d'un mur de 6 x 3 m.
Lancer : python3 -B tools/test_mur_rideau_surface.py"""
from __future__ import division, print_function
import math, os, sys
ICI = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ICI, "rhino"))
import mur_rideau_surface as S

L, H, TOL = 6.0, 3.0, 5e-4
rates = []


def controle(ok, texte):
    print(("ok    " if ok else "RATÉ  ") + texte)
    if not ok:
        rates.append(texte)


def surface(f):
    """Mur de L x H, y = f(x, z) ; l'extérieur est du côté des y négatifs. pn(x, z) -> (point, normale)."""
    e = 1e-5

    def pn(x, z):
        fx, fz = (f(x + e, z) - f(x - e, z)) / (2 * e), (f(x, z + e) - f(x, z - e)) / (2 * e)
        return (x, f(x, z), z), S.unitaire((fx, -1.0, fz))
    return pn


def aretes_ouvertes(nappes):
    """Bords de nappe qui n'ont pas exactement un jumeau (mêmes points de contrôle, dans un sens ou l'autre)."""
    vus = {}
    for _du, _dv, c in nappes:
        for b in (c[0], c[-1], [l[0] for l in c], [l[-1] for l in c]):
            k = tuple(tuple(round(v, 9) + 0.0 for v in p) for p in b)
            k = min(k, k[::-1])
            vus[k] = vus.get(k, 0) + 1
    return sum(1 for n in vus.values() if n != 2)


def proche(pn, p, x, z):
    """Distance signée (vers l'extérieur) de p à la surface, par la normale : Newton sur (x, z)."""
    for _i in range(30):
        P, N = pn(x, z)
        d = S.moins(p, P)
        r = S.plus(d, N, -S.scal(d, N))
        x, z = x + r[0], z + r[2]
    return S.scal(d, N), S.norme(r)


CAS = [("plan", lambda x, z: 0.0),
       ("onde U", lambda x, z: 0.30 * math.sin(2 * math.pi * x / 3.0)),
       ("onde UV", lambda x, z: 0.30 * math.sin(2 * math.pi * x / 3.0) * math.cos(math.pi * z / 3.0)),
       ("onde UV serrée", lambda x, z: 0.10 * math.sin(2 * math.pi * x / 1.5) * math.sin(2 * math.pi * z / 1.5))]
LARG, ARR, AV, EP, RET = 0.06, 0.10, 0.05, 0.028, 0.015
NX, NZ = 5, 2       # travées de 1,20 m, rangs de 1,50 m
xs = [L * i / NX for i in range(NX + 1)]
zs = [H * j / NZ for j in range(NZ + 1)]

for n in (1, 2, 3, 5, 9):                                   # l'interpolation passe par ses points
    pts = [(math.cos(i), math.sin(i), i * i * 0.1) for i in range(n + 1)]
    c = S.interpoler(pts)
    assert max(S.norme(S.moins(S.evaluer(c, n, float(i)), p)) for i, p in enumerate(pts)) < 1e-9
    assert len(S.noeuds(n)) == len(c) + S.degre(n) - 1

for nom, f in CAS:
    pn = surface(f)
    H2 = LARG / 2.0
    volumes, prevues, points = {"montant": [], "traverse": [], "bord": [], "panneau": []}, {}, 0
    for x in xs[1:-1]:
        volumes["montant"].append(S.cadre(S.Axe(pn, [(x, z) for z in zs]), LARG, ARR, AV, TOL, (H2, H2)))
    for z in zs[1:-1]:
        for x0, x1 in zip(xs, xs[1:]):
            volumes["traverse"].append(S.cadre(S.Axe(pn, [(x0, z), (x1, z)]), LARG, ARR, AV, TOL, (H2, H2)))
    q = [(0, 0), (L, 0), (L, H), (0, H)]
    axes = [S.Axe(pn, [q[i], q[(i + 1) % 4]]) for i in range(4)]
    for i, a in enumerate(axes):
        volumes["bord"].append(S.cadre(a, LARG, ARR, AV, TOL, coupes=(
            S.onglet(a, 0, (axes[i - 1], 1)), S.onglet(a, 1, (axes[(i + 1) % 4], 0)))))
    for x0, x1 in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            volumes["panneau"].append(S.panneau(pn, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], RET, EP, TOL))
    tous = [v for l in volumes.values() for v in l]
    controle(None not in tous, "%s : %d volumes, aucun refusé" % (nom, len(tous)))
    if None in tous:
        continue
    controle(not sum(aretes_ouvertes(v) for v in tous), "%s : tous fermés" % nom)

    # panneaux : faces à une demi-épaisseur de la vraie surface, y compris loin des points de passage
    pire = ret = 0.0
    for v, (x0, z0) in zip(volumes["panneau"], [(x, z) for x in xs[:-1] for z in zs[:-1]]):
        for nappe, d in zip(v[:2], (-EP / 2, EP / 2)):
            for i in range(12):
                for j in range(12):
                    s, t = (i + 0.37) / 12, (j + 0.61) / 12
                    pire = max(pire, abs(proche(pn, S.evaluer_nappe(nappe, s, t), x0 + s * L / NX, z0 + t * H / NZ)[0] - d))
        P = S.evaluer_nappe((v[0]), 0.0, 0.5)               # retrait mesuré au bord gauche, à mi-hauteur
        Q = S.evaluer_nappe((v[1]), 0.0, 0.5)
        M = tuple((a + b) / 2 for a, b in zip(P, Q))
        bord = min(S.norme(S.moins(M, pn(x0, z0 + H / NZ * i / 400.0)[0])) for i in range(401))
        ret = max(ret, abs(bord - RET))
    controle(pire < 2 * TOL, "%s : panneaux à %.2f mm près de la surface" % (nom, pire * 1000))
    controle(ret < 1.5e-3, "%s : retrait des panneaux à %.2f mm près" % (nom, ret * 1000))

    # cadres : la face avant reste à « AV » de la surface sur l'axe, la largeur est gardée
    dl = dp = 0.0
    for role in ("montant", "traverse", "bord"):
        for v in volumes[role]:
            for i in range(1, 20):
                p = [S.evaluer_nappe(v[k], i / 20.0, 0.0) for k in range(4)]
                if role != "bord":                          # onglet : les quatre coins ne sont pas au même pas
                    dl = max(dl, abs(S.norme(S.moins(p[0], p[1])) - LARG), abs(S.norme(S.moins(p[2], p[3])) - LARG))
                    dp = max(dp, abs(S.norme(S.moins(p[1], p[2])) - ARR - AV))
    controle(max(dl, dp) < 2 * TOL, "%s : section gardée à %.2f mm près" % (nom, max(dl, dp) * 1000))

    # onglets : les quatre coins d'un cadre de bord touchent ceux du suivant
    jeu = 0.0
    for i in range(4):
        fin = [S.evaluer_nappe(volumes["bord"][i][k], 1.0, 0.0) for k in range(4)]
        deb = [S.evaluer_nappe(volumes["bord"][(i + 1) % 4][k], 0.0, 0.0) for k in range(4)]
        jeu = max(jeu, max(S.norme(S.moins(a, b)) for a, b in zip(fin, deb)))
    controle(jeu < 2e-3, "%s : onglets du bord, jeu de %.2f mm" % (nom, jeu * 1000))

    for role, l in volumes.items():
        prevues[role] = sum(S.faces_prevues(v, 1e-3) for v in l)
    print("      %s, 6 x 3 m : %d volumes, %d faces de rendu prévues (%s)" % (
        nom, len(tous), sum(prevues.values()), ", ".join("%s %d" % (r, n) for r, n in sorted(prevues.items()))))

# section plus profonde que le rayon de courbure : refusée, pas repliée sur elle-même
pn = surface(lambda x, z: 0.05 * math.sin(2 * math.pi * x / 0.4))
controle(S.cadre(S.Axe(pn, [(0, 1), (2, 1)]), LARG, ARR, AV, TOL) is None, "traverse sur une onde trop serrée : refusée")
controle(S.panneau(surface(lambda x, z: 0.0), [(0, 0), (.03, 0), (.03, 1), (0, 1)], RET, EP, TOL) is None, "maille trop petite : refusée")

print("%d raté(s)" % len(rates))
sys.exit(1 if rates else 0)
