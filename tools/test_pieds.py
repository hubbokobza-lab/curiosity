# -*- coding: utf-8 -*-
"""Essai hors Rhino du calcul des piètements (rhino/pieds_plan.py) : positions des pieds, pieds
intermédiaires, ceinture sous le plateau et traverse centrale, sur un rectangle, un rond, un ovale,
un L et une grande table de 3 m ; puis les réglages de la fenêtre (gdl_pieds, Rhino simulé).
    python3 -B tools/test_pieds.py"""
from __future__ import division, print_function
import sys, os, math, types
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rhino"))
import pieds_plan as PL

DEFAUTS = []


def ecart(q, P):
    """Distance d'un point au contour fermé P."""
    d = []
    for a, b in zip(P, P[1:] + P[:1]):
        u, v = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((q[0] - a[0]) * u + (q[1] - a[1]) * v) / max(1e-18, u * u + v * v)))
        d.append(math.hypot(q[0] - a[0] - t * u, q[1] - a[1] - t * v))
    return min(d)


def verifier(ok, quoi):
    if not ok:
        DEFAUTS.append(quoi)
        print("DEFAUT  " + quoi)


def rond(rx, ry, n=90):
    return {"pts": [(rx + rx * math.cos(2 * math.pi * i / n), ry + ry * math.sin(2 * math.pi * i / n)) for i in range(n)],
            "forme": "ronde", "z": 0.0}


CONTOURS = [
    ("rectangle 1,60 x 0,80", [(0, 0), (1.6, 0), (1.6, 0.8), (0, 0.8)]),
    ("rond de 1,20", rond(0.6, 0.6)),
    ("ovale 2,00 x 1,00", rond(1.0, 0.5)),
    ("L 2,00 x 1,60", [(0, 0), (2.0, 0), (2.0, 0.7), (0.7, 0.7), (0.7, 1.6), (0, 1.6)]),
    ("grande table 3,00 x 1,00", [(0, 0), (3.0, 0), (3.0, 1.0), (0, 1.0)]),
]
PONCTUELS = [m for m in PL.MODELES if PL.CATALOGUE[m]["genre"] == "ponctuel"]


def aire(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))


def dedans(pt, poly):
    x, y = pt
    r = False
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % len(poly)]
        if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
            r = not r
    return r


def distance_au_bord(pt, poly):
    d = 1e9
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % len(poly)]
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((pt[0] - x0) * dx + (pt[1] - y0) * dy) / (dx * dx + dy * dy)))
        d = min(d, math.hypot(pt[0] - x0 - t * dx, pt[1] - y0 - t * dy))
    return d


def pietement_plan(c, modele, **surcharges):
    """Comme gdl_pieds.pietement, sans la géométrie : (poses, cadre)."""
    ch = PL.choix(modele, surcharges)
    v = PL.valeurs(modele, **dict((n, x) for n, x in surcharges.items() if n in PL.REGLAGES))
    poses = PL.repartir(c, modele, PL._avec_axe(modele, v), v.get("portee"), ch["intermediaires"], v.get("nombre"))
    cad = PL.ceinture(c, modele, v, poses, ch["traverse"]) if ch["cadre"] == "ceinture" else None
    return v, poses, cad


def essai_ceinture():
    print("== Ceinture par défaut, tous les pieds ponctuels, cinq contours")
    for nom, c in CONTOURS:
        C = PL.contour(c)
        for m in PONCTUELS:
            v, poses, cad = pietement_plan(c, m, cadre="ceinture")
            qui = "%s, %s" % (nom, m)
            verifier(len(poses) >= 3, qui + " : moins de trois pieds")
            verifier(cad["pieces"], qui + " : aucune pièce de ceinture (%s)" % "; ".join(cad["messages"]))
            carre = bool(PL.CATALOGUE[m].get("aligne"))
            demi = v["haut"] / 2.0
            for piece in cad["pieces"]:
                pts = piece["pts"]
                verifier(aire(pts) > 1e-5, qui + " : pièce d'aire nulle ou retournée (%.6f)" % aire(pts))
                for p in pts:                            # la pièce reste sous le plateau, au retrait demandé
                    verifier(dedans(p, C.pts) and distance_au_bord(p, C.pts) > v["cadre_retrait"] - 1e-4,
                             qui + " : la ceinture sort du retrait en (%.3f, %.3f)" % p)
                if piece["trou"]:
                    verifier(0 < aire(piece["trou"]) < aire(pts), qui + " : anneau mal formé")
                if carre and piece["role"] == "ceinture":   # s'arrête sur la face des pieds carrés
                    for q in poses:
                        for p in pts:
                            dx, dy = abs(p[0] - q["p"][0]), abs(p[1] - q["p"][1])
                            if C.forme == "polygone" and nom.startswith(("rect", "grande")):
                                verifier(max(dx, dy) > demi - 1e-4, qui + " : la traverse entre dans un pied carré")
            n_tr = len([p for p in cad["pieces"] if p["role"] == "traverse"])
            n_int = len([p for p in poses if p["role"] == "intermediaire"])
            if nom.startswith("grande") and v["portee"] == PL.PORTEE_CADRE:
                verifier(n_int == 2 and n_tr == 1, qui + " : attendu 2 pieds intermédiaires et 1 traverse, vu %d et %d" % (n_int, n_tr))
            if nom.startswith("rectangle") and v["portee"] == PL.PORTEE_CADRE:
                verifier(n_int == 0 and n_tr == 0, qui + " : ni pied intermédiaire ni traverse attendus, vu %d et %d" % (n_int, n_tr))
        v, poses, cad = pietement_plan(c, "rond")
        print("OK      %-26s rond : %d pieds, %d pièces de cadre (%d traverse centrale)" % (
            nom, len(poses), len(cad["pieces"]), len([p for p in cad["pieces"] if p["role"] == "traverse"])))


def essai_intermediaires():
    print("== Pieds intermédiaires")
    grande = CONTOURS[4][1]
    for mode, nombre, attendu in (("auto", None, 6), ("aucun", None, 4), ("nombre", 2, 8), ("nombre", 0, 4)):
        v, poses, cad = pietement_plan(grande, "rond", intermediaires=mode, nombre=nombre)
        verifier(len(poses) == attendu, "table de 3 m, %s %s : %d pieds, attendu %d" % (mode, nombre, len(poses), attendu))
        petits = [p for p in poses if p["role"] == "intermediaire" and (p["p"][0] < 0.2 or p["p"][0] > 2.8)]
        verifier(not petits, "table de 3 m, %s : pied intermédiaire sur un petit côté" % mode)
        print("OK      table de 3 m, %-6s %-4s : %d pieds" % (mode, nombre if nombre is not None else "", len(poses)))
    v, poses, cad = pietement_plan(grande, "rond", intermediaires="aucun", traverse="auto")
    verifier(len([p for p in cad["pieces"] if p["role"] == "traverse"]) == 1, "table de 3 m sans pied intermédiaire : une traverse attendue")
    v, poses, cad = pietement_plan(CONTOURS[0][1], "rond", traverse="une")
    verifier(len([p for p in cad["pieces"] if p["role"] == "traverse"]) == 1, "traverse « toujours » absente sur une petite table")
    v, poses, cad = pietement_plan(grande, "rond", traverse="aucune")
    verifier(not [p for p in cad["pieces"] if p["role"] == "traverse"], "traverse « aucune » posée quand même")
    for mode, attendu in (("auto", 4), ("aucun", 4), ("nombre", 5)):
        v, poses, cad = pietement_plan(CONTOURS[1][1], "rond", intermediaires=mode, nombre=1)
        verifier(len(poses) == attendu, "rond de 1,20, %s : %d pieds, attendu %d" % (mode, len(poses), attendu))
    v, poses, cad = pietement_plan(rond(1.5, 1.5), "rond")
    verifier(len(poses) == 6, "rond de 3 m : %d pieds, attendu 6" % len(poses))


def essai_anciens():
    print("== Objet posé avant le cadre : même résultat qu'avant")
    for nom, c in CONTOURS:
        for m in PL.MODELES:
            ch = PL.choix(m, {}, ancien=True)
            verifier(ch == {"cadre": "aucun", "intermediaires": "auto", "traverse": "aucune"}, "choix d'un ancien objet : %s" % ch)
    # portées d'avant : un objet posé garde la sienne dans ses réglages
    poses = PL.repartir(CONTOURS[0][1], "fuseau", 0.05, 1.20)
    verifier(len(poses) == 6, "fuseau, portée de 1,20 enregistrée : %d pieds, attendu 6 comme avant" % len(poses))
    for m in ("tulipe", "croix", "patin", "plinthe"):
        cad = PL.ceinture(CONTOURS[0][1], m, {})
        verifier(not cad["pieces"] and cad["messages"], "%s : le cadre devrait être sans objet" % m)
        verifier(PL.CATALOGUE[m]["choix"]["cadre"] == "aucun", "%s : cadre proposé par défaut" % m)
    print("OK")


def essai_limites():
    print("== Limites")
    cad = PL.ceinture([(0, 0), (0.3, 0), (0.3, 0.06), (0, 0.06)], "rond", {})
    verifier(not cad["pieces"] and cad["messages"], "contour trop étroit : message attendu")
    cad = PL.ceinture(CONTOURS[0][1], "boule", {"cadre_hauteur": 0.20})
    verifier(abs(cad["hauteur"] - 0.6 * 0.09) < 1e-6 and cad["messages"], "ceinture plus haute que le pied : non ramenée")
    cad = PL.ceinture(CONTOURS[0][1], "rond", {"cadre_retrait": 0.20})
    verifier(cad["messages"], "ceinture loin des pieds : message attendu")
    for m in PONCTUELS:
        d = PL.CATALOGUE[m]["defauts"]
        verifier(abs(d["cadre_retrait"] + d["cadre_epaisseur"] / 2.0 - PL._avec_axe(m, d)) < 1e-4 or d["cadre_retrait"] == 0.0,
                 "%s : ceinture par défaut hors de l'axe des pieds" % m)
        for n in PL.ORDRE_CADRE:
            verifier(PL.borner(n, d[n]) == d[n], "%s : défaut de %s hors bornes ou hors pas (%s)" % (m, n, d[n]))
    print("OK")


def essai_reunir():
    """Pieds massifs : jamais l'un dans l'autre, à tous les retraits, et rien ne change quand ils tiennent."""
    print("== Pieds qui se chevauchent")
    for nom, c in (("ovale", rond(1.0, 0.475)), ("rectangle", [(0, 0), (2.0, 0), (2.0, 0.95), (0, 0.95)]),
                   ("ronde", rond(0.6, 0.6)), ("carrée", [(0, 0), (0.9, 0), (0.9, 0.9), (0, 0.9)])):
        for larg in (0.05, 0.20, 0.35):
            for r in (0.0, 0.1, 0.2, 0.3):
                P = PL.repartir(c, "bloc", r + larg / 2.0)
                Q = PL.reunir(c, P, larg)
                d = min([math.hypot(a["p"][0] - b["p"][0], a["p"][1] - b["p"][1]) for i, a in enumerate(Q) for b in Q[:i]] or [9.0])
                verifier(Q and d >= 1.25 * larg - 1e-6, "%s, %.2f, retrait %.1f : deux pieds à %.3f m" % (nom, larg, r, d))
                m = lambda L, k: sum(x["p"][k] for x in L) / len(L)
                g = PL.contour(c).centre()
                verifier(len(Q) not in (1, 2, 4) or max(abs(m(Q, k) - g[k]) for k in (0, 1)) < 0.03, "%s, %.2f, retrait %.1f : pieds décentrés" % (nom, larg, r))
                if larg == 0.05 and r == 0.0:
                    verifier(Q is P, "%s : pieds déplacés sans chevauchement" % nom)
    Q = PL.reunir([(0, 0), (2.0, 0), (2.0, 0.95), (0, 0.95)], PL.repartir([(0, 0), (2.0, 0), (2.0, 0.95), (0, 0.95)], "bloc", 0.45, 9.0), 0.35)
    verifier(len(Q) == 2 and abs(Q[0]["p"][1] - 0.475) < 1e-6, "table à deux colonnes : %d pieds" % len(Q))
    print("OK")


def essai_fenetre():
    """Réglages de la fenêtre et du pilotage : gdl_pieds chargé avec un Rhino simulé."""
    print("== Réglages de la fenêtre (gdl_pieds, Rhino simulé)")

    class P(object):
        def __init__(self, name, label, kind, default=None, lo=None, hi=None, options=None):
            self.name, self.label, self.kind, self.default, self.lo, self.hi = name, label, kind, default, lo, hi
            self.options, self.avance = options or [], False

    def avance(p):
        p.avance = True
        return p

    rh, geo, core, lib = (types.ModuleType(n) for n in ("Rhino", "Rhino.Geometry", "gdl_core", "gdl_lib"))
    fen = types.ModuleType("gdl_fenetre")       # le champ « Choisir un bloc… » : ici un réglage ordinaire
    fen.choix_bloc = lambda nom, libelle, composants, vignette=None, aucun=None, defaut="": P(nom, libelle, "widget", defaut)
    sys.modules["gdl_fenetre"] = fen
    geo.Curve = type("Curve", (), {})
    rh.Geometry = geo
    core.P, core.avance = P, avance
    lib.version_moteur = lambda: "essai"
    sys.modules.update({"Rhino": rh, "Rhino.Geometry": geo, "gdl_core": core, "gdl_lib": lib})
    import gdl_pieds as G
    for m in PL.MODELES:
        sp = G.spec(m)
        ps = dict((p.name, p) for _t, liste in sp["tabs"] for p in liste)
        tete = [p.name for p in sp["tabs"][0][1] if not p.avance][:2]
        verifier(tete == ["pied_modele", "pied_cadre"], "%s : le cadre n'est pas en tête (%s)" % (m, tete))
        verifier(sp["tabs"][1][1][0].name == "pied_intermediaires", "%s : pieds intermédiaires pas en tête de Répartition" % m)
        for n in PL.ORDRE_CADRE + ["traverse"]:
            verifier(ps["pied_" + n].avance, "%s : pied_%s devrait être un réglage avancé" % (m, n))
        for n in ("cadre_hauteur", "cadre_epaisseur", "cadre_retrait"):
            verifier(ps["pied_" + n].kind == "length", "pied_%s : doit être une longueur (unité affichée par le pilotage)" % n)
        verifier(ps["pied_cadre"].default == PL.CATALOGUE[m]["choix"]["cadre"], "%s : défaut du cadre" % m)
        vals = dict((p.name, p.default) for p in ps.values())
        # objet neuf : le cadre du modèle ; objet ancien (sans état) : aucun cadre à la réouverture
        neuf = sp["constrain"](dict(vals, **{G.ETAT: G.ETAT_ACTUEL}), "")
        verifier(neuf["pied_plateau"] == "plateau" and G.lire_plateau(neuf) is not None, "%s : objet neuf sans plateau" % m)
        v052 = sp["constrain"](dict(vals, **{G.ETAT: 3}), "")       # posé par la 0.5.2 : son cadre, pas de plateau
        verifier(v052["pied_plateau"] == "aucun" and v052["pied_cadre"] == vals["pied_cadre"] and G.lire_plateau(v052) is None,
                 "%s : objet de la 0.5.2, plateau apparu ou cadre perdu" % m)
        v052["pied_plateau"] = "plateau"
        verifier(sp["constrain"](v052, "pied_plateau")["pied_plateau"] == "plateau", "%s : plateau impossible à activer sur un objet de la 0.5.2" % m)
        sans = dict((n, x) for n, x in vals.items() if not n.startswith("pied_plateau"))
        verifier(G.lire_plateau(sans) is None, "%s : objet jamais rouvert, plateau apparu" % m)
        verifier(neuf["pied_cadre"] == PL.CATALOGUE[m]["choix"]["cadre"], "%s : objet neuf, cadre perdu" % m)
        ancien = sp["constrain"](dict(vals), "")
        verifier(ancien["pied_cadre"] == "aucun" and ancien["pied_plateau"] == "aucun" and ancien[G.ETAT] == G.ETAT_ACTUEL, "%s : ancien objet, cadre apparu" % m)
        ancien["pied_cadre"] = "ceinture"
        verifier(sp["constrain"](ancien, "pied_cadre")["pied_cadre"] == "ceinture", "%s : cadre impossible à activer sur un ancien objet" % m)
        modele, lus = G.lire(neuf)
        verifier(lus.get("cadre") == neuf["pied_cadre"] and "intermediaires" in lus and "traverse" in lus, "%s : lire() oublie les options" % m)
    v = dict((p.name, p.default) for _t, liste in G.spec("rond")["tabs"] for p in liste)
    v[G.ETAT] = G.ETAT_ACTUEL
    v["pied_retrait"] = 0.10
    v = G.spec("rond")["constrain"](v, "pied_retrait")
    verifier(abs(v["pied_cadre_retrait"] - (0.10 - 0.0125)) < 1e-6, "la ceinture ne suit pas le retrait des pieds (%s)" % v["pied_cadre_retrait"])
    v["pied_modele"] = "gaine"
    v = G.spec("rond")["constrain"](v, "pied_modele")
    verifier(v["pied_cadre_hauteur"] == 0.06 and v["pied_cadre_retrait"] == 0.034 and v["pied_cadre"] == "ceinture", "changement de modèle : défauts du cadre non repris")
    v["pied_modele"] = "epingle"
    v = G.spec("rond")["constrain"](v, "pied_modele")
    verifier(v["pied_cadre"] == "aucun", "épingle : pas de cadre par défaut attendu")
    print("OK")


def _releve(pl):
    """(fermé et orienté, volume, triangles) d'un maillage de plateau."""
    S, F = pl["sommets"], pl["faces"]
    pos = lambda i: tuple(round(x, 6) for x in S[i])
    aretes, vol = {}, 0.0
    for f in F:
        for k in range(len(f)):
            a = (pos(f[k]), pos(f[(k + 1) % len(f)]))
            aretes[a] = aretes.get(a, 0) + 1
        for k in range(1, len(f) - 1):
            A, B, C = S[f[0]], S[f[k]], S[f[k + 1]]
            vol += (A[0] * (B[1] * C[2] - B[2] * C[1]) - A[1] * (B[0] * C[2] - B[2] * C[0]) + A[2] * (B[0] * C[1] - B[1] * C[0])) / 6.0
    ferme = all(aretes.get((b, a), 0) == n for (a, b), n in aretes.items())
    return ferme, vol, sum(1 for f in F if len(f) == 3)


def essai_plateau():
    print("Plateau : contours, chants, quadrilatères…", end=" ")
    import gdl_quads
    for nom, c in CONTOURS:
        A = abs(aire(PL.contour(c).pts))
        for chant in [x for x, _l in PL.CHANTS]:
            for cote in ([x for x, _l in PL.BISEAUX] if chant == "biseau" else ["dessus"]):
                for debord, angles in ((0.0, 0.0), (0.03, 0.10)):
                    v = {"plateau_chant": chant, "plateau_biseau_cote": cote, "plateau_debord": debord, "plateau_angles": angles}
                    pl = PL.plateau(c, v, 0.0, gdl_quads.reunir_faces)
                    quoi = "%s, chant %s %s, débord %s" % (nom, chant, cote, debord)
                    ferme, vol, tri = _releve(pl)
                    verifier(pl["faces"] and ferme, quoi + " : maillage ouvert ou mal orienté")
                    zs = [s_[2] for s_ in pl["sommets"]]
                    verifier(abs(max(zs)) < 1e-9 and abs(min(zs) + 0.030) < 1e-9, quoi + " : du dessus au dessous %.4f à %.4f" % (max(zs), min(zs)))
                    plein = abs(aire(pl["contour"])) * 0.030
                    verifier(0.80 * plein < vol <= plein + 1e-9, quoi + " : volume %.5f pour %.5f plein" % (vol, plein))
                    if chant == "droit":
                        verifier(abs(vol - plein) < 1e-9, quoi + " : chant droit, volume %.6f au lieu de %.6f" % (vol, plein))
                    if not debord:
                        verifier(abs(abs(aire(pl["contour"])) - A) < 1.5e-3 * A and max(ecart(q, pl["contour"]) for q in PL.contour(c).pts) < 1e-3,
                                 quoi + " : le plateau ne suit pas le contour à 1 mm près")
                    else:
                        verifier(abs(aire(pl["contour"])) > A, quoi + " : le débord n'agrandit pas le plateau")
                    part = 100.0 * tri / len(pl["faces"]) if pl["faces"] else 100.0
                    verifier(part <= 8.0, quoi + " : %.0f %% de triangles" % part)
    rect = CONTOURS[0][1]
    verifier(_releve(PL.plateau(rect, {}, 0.0, gdl_quads.reunir_faces))[2] == 0 and len(PL.plateau(rect, {})["contour"]) == 4, "rectangle : plateau par défaut")
    arr = PL.plateau(rect, {"plateau_angles": 0.10})
    verifier(len(arr["contour"]) == 4 * (PL.ARC + 1) and abs(arr["rayon_plan"] - 0.10) < 1e-9, "rectangle : angles arrondis en plan (%d points)" % len(arr["contour"]))
    verifier(abs(PL.plateau(rect, {"plateau_angles": 0.90})["rayon_plan"] - 0.40) < 1e-9, "rectangle : rayon des angles non limité au demi petit côté")
    verifier(PL.plateau(CONTOURS[3][1], {"plateau_angles": 0.10})["rayon_plan"] == 0.0, "L : angles arrondis alors que ce n'est pas un rectangle")
    verifier(PL.plateau(rect, {"plateau": "aucun"})["faces"] == [], "plateau « aucun » : maillage rendu")
    # chants : mesures retenues
    p, m = PL.profil_chant(0.030, "arrondi", 0.050)
    verifier(abs(m["rayon"] - 0.015) < 1e-9 and len(p) == 2 * PL.ARC + 1, "arrondi : rayon non limité au demi-rond (%s, %d points)" % (m["rayon"], len(p)))
    p, m = PL.profil_chant(0.030, "quart", 0.050)
    verifier(abs(m["rayon"] - 0.030) < 1e-9 and abs(p[-1][0]) < 1e-9 and abs(p[-1][1] + 0.030) < 1e-9, "quart-de-rond : rayon non limité à l'épaisseur")
    p, m = PL.profil_chant(0.030, "biseau", cote="deux", taille=0.050, angle=45.0)
    verifier(m["taille"] < 0.015 and len(p) == 4, "biseau des deux côtés : taille non limitée à la demi-épaisseur")
    p, m = PL.profil_chant(0.030, "biseau", cote="dessus", taille=0.010, angle=30.0)
    verifier(abs(m["recul"] - 0.010 / math.tan(math.radians(30.0))) < 1e-9 and p[0][1] == 0.0 and p[1] == (0.0, -0.010), "biseau du dessus à 30 degrés : %s" % p)
    p, m = PL.profil_chant(0.030, "aminci", taille=0.006, angle=45.0)
    verifier(len(p) == 3 and p[1] == (0.0, -0.006) and abs(p[2][0] - 0.024) < 1e-9 and p[2][1] == -0.030, "chant aminci : %s" % p)
    verifier(PL.epaisseur_utile(0.25, 0.030) == 0.030 and abs(PL.epaisseur_utile(0.05, 0.030) - 0.020) < 1e-9, "épaisseur utile sous une hauteur donnée")
    verifier(PL.couleur_plateau({"plateau_matiere": "noyer"}) == PL.NOYER and PL.couleur_plateau({"plateau_matiere": "libre", "plateau_teinte": [1, 2, 3]}) == (1, 2, 3), "matière et teinte du plateau")
    print("OK")


if __name__ == "__main__":
    essai_plateau()
    essai_ceinture()
    essai_intermediaires()
    essai_anciens()
    essai_limites()
    essai_reunir()
    essai_fenetre()
    print("\nBilan : %d défaut(s)" % len(DEFAUTS))
    sys.exit(1 if DEFAUTS else 0)
