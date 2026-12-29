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
        neuf = sp["constrain"](dict(vals, **{G.ETAT: 3}), "")
        verifier(neuf["pied_cadre"] == PL.CATALOGUE[m]["choix"]["cadre"], "%s : objet neuf, cadre perdu" % m)
        ancien = sp["constrain"](dict(vals), "")
        verifier(ancien["pied_cadre"] == "aucun" and ancien[G.ETAT] == 3, "%s : ancien objet, cadre apparu" % m)
        ancien["pied_cadre"] = "ceinture"
        verifier(sp["constrain"](ancien, "pied_cadre")["pied_cadre"] == "ceinture", "%s : cadre impossible à activer sur un ancien objet" % m)
        modele, lus = G.lire(neuf)
        verifier(lus.get("cadre") == neuf["pied_cadre"] and "intermediaires" in lus and "traverse" in lus, "%s : lire() oublie les options" % m)
    v = dict((p.name, p.default) for _t, liste in G.spec("rond")["tabs"] for p in liste)
    v[G.ETAT] = 3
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


if __name__ == "__main__":
    essai_ceinture()
    essai_intermediaires()
    essai_anciens()
    essai_limites()
    essai_fenetre()
    print("\nBilan : %d défaut(s)" % len(DEFAUTS))
    sys.exit(1 if DEFAUTS else 0)
