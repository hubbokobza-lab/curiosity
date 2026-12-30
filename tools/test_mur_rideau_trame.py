# -*- coding: utf-8 -*-
"""Trame du mur-rideau : rythmes, décalages en u et en v, alternance des panneaux, « Pose de la trame », matières.

    python3 -B tools/test_mur_rideau_trame.py            calcul (Python pur), puis pose avec le vrai RhinoCommon (Mac, Rhino 9 installé)
    python3 -B tools/test_mur_rideau_trame.py --calcul   le calcul seulement
    python3 -B tools/test_mur_rideau_trame.py --garde <dossier>   garde les pièces posées en JSON, pour un rendu"""
from __future__ import division, print_function
import collections
import json
import os
import subprocess
import sys
import tempfile
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(ICI, "..", "rhino")]
import mur_rideau_trame as MT

FAUTES = []


def verifie(ok, quoi, detail=""):
    if not ok:
        FAUTES.append(quoi)
    print("%s  %s %s" % ("ok   " if ok else "RATÉ ", quoi, "" if ok else detail))


def calcul():
    for r, _l in MT.RYTHMES:
        for n in (1, 2, 5, 17):
            p = MT.parts(n, r, 0.6, 1.5, 3, "1, 2, 1")
            verifie(len(p) == n and abs(sum(p) / n - 1) < 1e-9 and min(p) > 0, "rythme « %s », %d travées : moyenne tenue" % (r or "régulier", n), p)
    a = MT.parts(40, MT.ALEATOIRE, 0.6, 1.4, 1)
    verifie(min(a) >= 0.6 - 1e-6 and max(a) <= 1.4 + 1e-6 and len(set(round(x, 3) for x in a)) > 20, "aléatoire : dans ses bornes, et varié", a)
    verifie(a == MT.parts(40, MT.ALEATOIRE, 0.6, 1.4, 1) and a != MT.parts(40, MT.ALEATOIRE, 0.6, 1.4, 2), "aléatoire : le même tirage redonne la même trame")
    for L, taille, plancher in ((6.0, 0.8, 0.3), (6.0, 0.8, 0.6), (6.0, 0.4, 0.5), (0.4, 0.3, 0.5)):
        for ry in (MT.ALEATOIRE, MT.ALTERNE, MT.PROGRESSIF):
            pos, _m = MT.rythmer(L, taille, 0.0, ry, plancher=plancher, mini=0.2, maxi=1.8, graine=7)
            l = [L * (b - a) for a, b in zip(pos, pos[1:])]
            verifie(abs(sum(l) - L) < 1e-9 and (len(l) == 1 or min(l) >= plancher - 1e-6), "%s, %g m par %g : aucune travée sous %g m" % (ry, L, taille, plancher), l)
    g = [1]
    for _q in range(5):
        g.append(MT.autre_tirage(g[-1]))
    verifie(len(set(tuple(MT.parts(8, MT.ALEATOIRE, graine=x)) for x in g)) == 6, "« Un autre tirage » donne chaque fois une autre trame")
    verifie([round(x, 3) for x in MT.parts(6, MT.PROPORTIONS, proportions="1, 2, 1")] == [0.75, 1.5, 0.75] * 2, "proportions 1, 2, 1")
    g = MT.parts(6, MT.PROGRESSIF, 0.5, 1.5)
    verifie(all(x < y for x, y in zip(g, g[1:])), "progressif : chaque travée plus large que la précédente")
    verifie(MT.nombres("1 ; 2,5 ; 1") == [1, 2.5, 1] and MT.nombres("abc") == [], "lecture des proportions")
    verifie([MT.type_de({"alternance": "u", "alternance_suite": "A, A, B"}, i, 0) for i in range(6)] == [0, 0, 1] * 2, "alternance A, A, B en u")
    verifie(MT.type_de({"alternance": "damier", "alternance_suite": "A, B"}, 1, 1) == 0 and MT.type_de({"alternance": "damier", "alternance_suite": "A, B"}, 1, 2) == 1, "damier")
    # appareillage croisé : les mailles couvrent le mur, sans trou ni recouvrement, et rien ne file d'un bord à l'autre
    for fu, fv in ((0.5, 0.5), (1 / 3.0, 0.25), (0.95, 0.95)):
        PU, PV = [i / 6.0 for i in range(7)], [j / 5.0 for j in range(6)]
        m, t = MT.croise(PU, PV, fu, fv, 0.01, 0.01)
        R = [(m[i][j], m[i + 1][j], t[i][j], t[i][j + 1]) for i in range(6) for j in range(5)]
        aire = sum((b - a) * (d - c) for a, b, c, d in R)
        croisent = [1 for x in range(len(R)) for y in range(x) if min(R[x][1], R[y][1]) - max(R[x][0], R[y][0]) > 1e-9 and min(R[x][3], R[y][3]) - max(R[x][2], R[y][2]) > 1e-9]
        verifie(all(b - a > 0 and d - c > 0 for a, b, c, d in R), "croisé %.2f, %.2f : mailles valides" % (fu, fv))
        verifie(abs(aire - 1) < 1e-9 or not croisent, "croisé %.2f, %.2f : pas de recouvrement (aire %.4f)" % (fu, fv, aire))
        verifie(abs(aire - 1) < 1e-9, "croisé %.2f, %.2f : pas de trou" % (fu, fv), "aire %.4f, %d recouvrements" % (aire, len(croisent)))
        verifie(all(len(set(l)) > 1 for l in m[1:-1]) and all(len(set(t[i][j] for i in range(6))) > 1 for j in range(1, 5)), "croisé %.2f, %.2f : aucune ligne ne file" % (fu, fv))


def cas():
    L = [{"nom": "courbe", "surface": "courbe", "reglages": {}}]
    H = {"hauteurs": "1000"}
    for s in ("plan", "onde_u", "onde_uv"):
        for n, r in (("temoin", H), ("couche", dict(H, permuter=1)), ("u", dict(H, decalage_u=0.5)), ("v", dict(H, decalage_v=0.5)),
                     ("uv", dict(H, decalage_u=0.5, decalage_v=0.5))):
            L.append({"nom": s + " " + n, "surface": s, "reglages": r})
    for n, r in (("u tiers", {"decalage_u": 1 / 3.0}), ("u libre", {"decalage_u": -1.0, "decalage_u_libre": 0.4}), ("script ancien", {"decalage": 2}),
                 ("rythme", {"rythme_u": "proportions", "proportions_u": "1, 2, 1", "rythme_v": "alterne"}),
                 ("aleatoire", {"rythme_u": "aleatoire", "largeurs": "800", "tirage_u": 4}),
                 ("aleatoire, autres reglages", {"rythme_u": "aleatoire", "largeurs": "800", "tirage_u": 4, "decalage_v": 0.5, "matiere_cadres": "noyer", "profondeur": 0.2,
                                                 "alternance": "u", "panneau_b_src": "plein", "largeur": 0.08}),
                 ("damier", {"alternance": "damier", "matiere_panneau_b": "vitrage_fume", "largeurs": "1000"}),
                 ("trois types", {"alternance": "u", "alternance_suite": "A, B, C", "panneau_b_src": "plein", "panneau_c_src": "aucun",
                                  "largeurs": "1000", "matiere_panneau_b": "chene"}),
                 ("retrait", {"panneau_src": "plein", "epaisseur_plein": 0.06, "retrait_plein": 0.03}),
                 ("bois", {"matiere_cadres": "chene"}), ("laque libre", {"matiere_cadres": "libre", "couleur_cadres": [60, 90, 120]}),
                 ("sans matiere", dict((m, "") for m in ("matiere_cadres", "matiere_panneau")))):
        L.append({"nom": "plan " + n, "surface": "plan", "reglages": dict(H, **r)})
    L.append({"nom": "boiseries", "surface": "plan", "variante": "Boiseries", "reglages": {}})
    L.append({"nom": "boiseries a cadres", "surface": "plan", "variante": "Boiseries", "reglages": {"montant_src": "", "traverse_src": "", "hauteurs": "1000"}})
    neufs = ["joint", "epaisseur_plein", "retrait_plein", "plancher_u", "plancher_v"]
    for n, r in (("boiseries deja posees", {}), ("boiseries deja posees sans montant", {"montant_src": "aucun"})):
        L.append({"nom": n, "surface": "plan", "sans": neufs, "reglages": dict(r, preset="Boiseries", panneau_gdl=u"gdl:Panneau Bo\u00eete MR 27", largeurs="600", hauteurs="2500",
                                                                             largeur=0.05, profondeur=0.03, epaisseur=0.019, mode=2, forme=1)})
    L.append({"nom": "onde_uv plein", "surface": "onde_uv", "reglages": dict(H, panneau_src="plein")})
    for n, r in (("garde-corps", {}), ("garde-corps sans matiere", {"vitrage": ""})):
        L.append({"nom": n, "outil": "garde-corps:Panneaux", "surface": "droite", "reglages": r})
    L.append({"nom": "garde-corps en facettes", "outil": "garde-corps:Barreaux", "surface": "arc", "reglages": {"sur_courbe": "facettes"}})
    return L


def pose(garder):
    import hors_rhino
    if hors_rhino.manque():
        print("Pose NON ESSAYÉE, il manque : %s" % hors_rhino.manque())
        return False
    import test_courbes_ouvertes as TC
    tmp = garder or tempfile.mkdtemp()
    travail = tempfile.mkdtemp()
    code = TC.copier(travail)
    import gdl_sync
    if not gdl_sync.installe():
        print("Pose NON ESSAYÉE : la bibliothèque de pièces n'est pas sur ce poste (ouvrir Curiosity une fois la télécharge).")
        return False
    L, n = cas(), 4
    P = []
    for q in range(n):                 # quatre postes, sur des copies locales
        entree, sortie = os.path.join(tmp, "cas%d.json" % q), os.path.join(tmp, "pose%d.json" % q)
        with open(entree, "w") as f:
            json.dump(L[q::n], f)
        P.append((sortie, subprocess.Popen([sys.executable, "-B", os.path.join(ICI, "hors_rhino.py"), os.path.join(code, "tools", "hors_rhino", "mur_rideau.py"), code, entree, sortie],
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)))
    r = {}
    for sortie, p in P:
        dit = p.communicate()[0].decode("utf-8", "replace")
        if os.path.exists(sortie):
            with open(sortie) as f:
                r.update(json.load(f))
        else:
            print(dit[-1500:])
    juger(L, r)
    return True


def juger(L, r):
    for c in L:
        x = r.get(c["nom"], {"echec": "pas de réponse"})
        if "echec" in x:
            verifie(False, "%s : posé" % c["nom"], x["echec"][-900:])
    bon = lambda n: "pieces" in r.get(n, {})
    roles = lambda n: collections.Counter(p["role"].split("|")[0] for p in r[n]["pieces"])
    forme = lambda n: sorted((p["role"], [round(q, 3) for q in p["boite"]]) for p in r[n]["pieces"])
    verifie(r.get("courbe", {}).get("refus"), "une courbe est refusée : l'outil attend une surface")
    for s in ("plan", "onde_u", "onde_uv"):
        if not all(bon("%s %s" % (s, n)) for n in ("temoin", "couche", "u", "v", "uv")):
            continue
        t = s + " temoin"
        for n in ("couche", "u", "v", "uv"):
            verifie(forme(s + " " + n) != forme(t), "%s, %s : la géométrie change" % (s, n))
            verifie(r[s + " " + n]["apercu"] != r[t]["apercu"], "%s, %s : l'aperçu change" % (s, n))
        cotes = lambda n: set(p[1] for p in r[s + " " + n]["schema"]["dessin"] if p[0] == "c")
        for n in ("couche", "u", "v", "uv"):
            verifie(r[s + " " + n]["schema"]["dessin"] != r[t]["schema"]["dessin"], "%s, %s : le schéma coté change" % (s, n))
            attendu = set(["largeurs", "hauteurs"] + (["decalage_u"] if "u" in n.replace("couche", "") else []) + (["decalage_v"] if "v" in n else []))
            verifie(cotes(n) == attendu, "%s, %s : cotes du schéma" % (s, n), cotes(n))
        verifie(forme(s + " u") != forme(s + " v") and forme(s + " uv") not in (forme(s + " u"), forme(s + " v")), "%s : u, v et les deux sont trois trames" % s)
        verifie(roles(s + " u")["montant"] > roles(t)["montant"], "%s, u : montants coupés à chaque rang" % s, roles(s + " u"))
        verifie(roles(s + " v")["traverse"] >= roles(t)["traverse"], "%s, v : traverses coupées à chaque travée" % s, roles(s + " v"))
        for n in ("u", "v", "uv"):        # panneaux de rive recoupés : rien ne sort du mur
            b = [p["boite"] for p in r[s + " " + n]["pieces"] if p["role"].startswith("panneau")]
            verifie(min(q[0] for q in b) > -0.2 and max(q[3] for q in b) < 6.2 and min(q[2] for q in b) > -0.05 and max(q[5] for q in b) < 3.05,
                    "%s, %s : panneaux dans le mur" % (s, n))
    if bon("plan uv"):
        b = [p["boite"] for p in r["plan uv"]["pieces"] if p["role"].startswith("panneau")]
        aire = sum((q[3] - q[0]) * (q[5] - q[2]) for q in b)
        verifie(15.5 < aire < 18.0, "plan, uv : les panneaux couvrent le mur (%.1f m² sur 18)" % aire)
        croisent = [1 for i in range(len(b)) for j in range(i) if min(b[i][3], b[j][3]) - max(b[i][0], b[j][0]) > 1e-3 and min(b[i][5], b[j][5]) - max(b[i][2], b[j][2]) > 1e-3]
        verifie(not croisent, "plan, uv : aucun panneau n'en recouvre un autre", len(croisent))
    if bon("plan temoin"):
        m = set(r["plan temoin"]["schema"]["masques"])
        verifie(set(["proportions_u", "mini_u", "tirage_v", "decalage_u_libre", "alternance_suite", "panneau_b_src", "couleur_cadres", "mode"]) <= m and
                not m & set(["decalage_u", "decalage_v", "rythme_u", "alternance", "matiere_cadres"]), "réglages sans effet masqués, les autres montrés", sorted(m))
    if bon("plan script ancien") and bon("plan u"):
        verifie(forme("plan script ancien") == forme("plan u"), "script ancien : decalage=2 donne le quinconce en u")
    largeurs = lambda n: sorted(set(round(p["boite"][3] - p["boite"][0], 2) for p in r[n]["pieces"] if p["role"].startswith("panneau")))
    if bon("plan rythme"):
        verifie(len(largeurs("plan rythme")) == 2, "rythme 1, 2, 1 : deux largeurs de panneau", largeurs("plan rythme"))
    if bon("plan aleatoire"):
        verifie(len(largeurs("plan aleatoire")) > 3, "aléatoire : des largeurs variées", largeurs("plan aleatoire"))
    mats = lambda n, role: set(m[3] for p in r[n]["pieces"] if p["role"].split("|")[0] in role for m in p["mats"])
    cadres = ("montant", "traverse", "bord")

    def plein(nom, nu, epaisseur, pieces=None):
        """Panneaux pleins d'un mur plan (extérieur : y négatifs) : au nu voulu, de l'épaisseur voulue, dans l'épaisseur des cadres et dans leur trame."""
        P = pieces or [p for p in r[nom]["pieces"] if p["role"].startswith("panneau")]
        C = [p["boite"] for p in r[nom]["pieces"] if not p["role"].startswith("panneau")]
        verifie(P and all(abs(p["boite"][1] + nu) < 2e-4 and abs(p["boite"][4] - p["boite"][1] - epaisseur) < 2e-4 and len(p["faces"]) == 6 for p in P),
                "%s : panneaux pleins à %g mm devant le plan, épais de %g mm" % (nom, nu * 1000, epaisseur * 1000), P and P[0]["boite"])
        verifie(all(p["boite"][1] > min(c[1] for c in C) + 0.002 and p["boite"][0] > -0.001 and p["boite"][3] < 6.001 and p["boite"][2] > -0.001 and p["boite"][5] < 3.001
                    for p in P), "%s : rien ne dépasse des cadres ni du mur" % nom)
        return P
    if bon("plan aleatoire") and bon("plan aleatoire, autres reglages"):
        axes = lambda n: sorted(set(round((p["boite"][0] + p["boite"][3]) / 2, 3) for p in r[n]["pieces"] if p["role"].startswith("montant")))
        a, b = axes("plan aleatoire"), axes("plan aleatoire, autres reglages")
        verifie(len(a) > 3 and a == b, "rythme aléatoire : mêmes travées quand on change d'autres réglages", (a, b))
    if bon("plan retrait"):
        plein("plan retrait", -0.02, 0.06)
    if bon("onde_uv plein"):
        P = [p for p in r["onde_uv plein"]["pieces"] if p["role"].startswith("panneau")]
        verifie(len(P) == 12 and set(q[3] for p in P for q in p["mats"]) == set([u"Curiosity - Laque claire"]), "surface courbe : panneaux pleins cintrés, en laque", collections.Counter(q[3] for p in P for q in p["mats"]))
    if bon("plan temoin"):
        o = [c for p in r["plan temoin"]["pieces"] if p["role"].startswith("bord") for c in p["coupes"]]
        paires = [1 for a in range(len(o)) for b in range(a) if max(abs(x - y) for x, y in zip(o[a][0], o[b][0])) < 1e-3
                  and sum(x * y for x, y in zip(o[a][1], o[b][1])) < -0.999]
        verifie(len(o) == 8 and len(paires) == 4, "angles du mur : les deux cadres sont coupés sur le même onglet", (len(o), len(paires)))
    if bon("plan temoin"):
        verifie(mats("plan temoin", cadres) == set([u"Curiosity - Aluminium anodisé"]), "défaut : profils en aluminium", mats("plan temoin", cadres))
        verifie(mats("plan temoin", ("panneau",)) == set([u"Curiosity - Vitrage clair"]), "défaut : vitrage en verre", mats("plan temoin", ("panneau",)))
        verifie(all("Curiosity vitrage" in p["calques"] for p in r["plan temoin"]["pieces"] if p["role"].startswith("panneau")), "le vitrage est sur son calque")
    if bon("onde_uv temoin"):
        verifie(mats("onde_uv temoin", ("panneau",)) == set([u"Curiosity - Vitrage clair"]), "panneaux cintrés : en verre aussi", mats("onde_uv temoin", ("panneau",)))
    if bon("plan damier"):
        verifie(mats("plan damier", ("panneau",)) == set([u"Curiosity - Vitrage clair", u"Curiosity - Vitrage fumé"]), "damier : deux verres", mats("plan damier", ("panneau",)))
    if bon("plan trois types"):
        verifie(u"Curiosity - Placage de chêne" in mats("plan trois types", ("panneau",)) or u"Curiosity - Chêne" in mats("plan trois types", ("panneau",)), "panneau B plein, en chêne", mats("plan trois types", ("panneau",)))
        i = set(int(p["role"].split("|")[1]) % 3 for p in r["plan trois types"]["pieces"] if p["role"].startswith("panneau"))
        plein("plan trois types", 0.01, 0.04, [p for p in r["plan trois types"]["pieces"] if p["role"].startswith("panneau") and int(p["role"].split("|")[1]) % 3 == 1])
        verifie(i == set([0, 1]), "panneau C « Aucun » : une travée sur trois est vide", i)
    if bon("plan laque libre"):
        verifie(mats("plan laque libre", cadres) == set([u"Curiosity - Laque 3C5A78"]), "couleur libre", mats("plan laque libre", cadres))
    if bon("plan sans matiere"):
        verifie(mats("plan sans matiere", cadres + ("panneau",)) == set([""]), "sans matière : la couleur d'objet seule", mats("plan sans matiere", cadres + ("panneau",)))
    if bon("garde-corps en facettes"):
        (n, neuf), (_n, ancien) = r["garde-corps en facettes"]["aplomb"]
        verifie(n > 20 and neuf < 0.03, "garde-corps en facettes : barreaux à l'aplomb de la main courante", (n, neuf))
        verifie(ancien > 0.05, "garde-corps posé avant la 0.5.2 : sa main courante ne bouge pas", ancien)
    if bon("garde-corps") and bon("garde-corps sans matiere"):
        m = r["garde-corps"]["pieces"][0]["mats"]
        verre = [q for q in m if q[3] == u"Curiosity - Vitrage clair"]
        verifie(verre and len(verre) < len(m), "garde-corps : la feuille des panneaux est en verre, pas ses attaches ni les poteaux", collections.Counter(q[3] for q in m))
        verifie("Curiosity vitrage" in r["garde-corps"]["pieces"][0]["calques"], "garde-corps : verre sur le calque commun")
        s = r["garde-corps sans matiere"]["pieces"][0]
        verifie(set(q[3] for q in s["mats"]) == set([""]) and s["faces"] == r["garde-corps"]["pieces"][0]["faces"], "garde-corps : le verre ne change pas la géométrie")
        verifie(r["garde-corps"]["rouvert"] == "", "garde-corps déjà posé : rouvert, il garde sa teinte")
    if bon("boiseries"):
        verifie(len(mats("boiseries", cadres + ("panneau",))) == 1 and "ch\u00eane" in list(mats("boiseries", cadres))[0].lower(), "boiseries : en chêne", mats("boiseries", cadres + ("panneau",)))
        P = sorted(plein("boiseries", 0.007, 0.019), key=lambda p: p["boite"][0])
        jeux = [b["boite"][0] - a["boite"][3] for a, b in zip(P, P[1:])]
        verifie(len(P) == 10 and max(abs(x - 0.006) for x in jeux) < 1e-4, "boiseries : dix panneaux, joint creux de 6 mm", jeux)
        verifie(not [p for p in r["boiseries"]["pieces"] if p["role"].startswith(("montant", "traverse"))], "boiseries : pas de cadre entre les panneaux")
    for n in ("boiseries deja posees", "boiseries deja posees sans montant"):
        if bon(n):
            boites = lambda P: sorted((p["role"], tuple(round(x, 4) for x in p["boite"])) for p in P)
            a, b = boites(r[n]["pieces"]), boites(r[n]["refait"])
            verifie(len(a) > 10 and a == b, "%s : une mise à jour ne change rien" % n, [q for q in zip(a, b) if q[0] != q[1]][:2])
            verifie(min(q[1][1] for q in a) < -0.5, "%s : gardent leur vitrine" % n)
    if bon("boiseries a cadres"):
        plein("boiseries a cadres", 0.007, 0.019)


if __name__ == "__main__":
    calcul()
    essayee = True
    if "--calcul" not in sys.argv:
        essayee = pose(sys.argv[sys.argv.index("--garde") + 1] if "--garde" in sys.argv else None)
    print("Trame du mur-rideau : %d faute(s)" % len(FAUTES))
    sys.exit(1 if FAUTES else 0 if essayee else 2)          # 2 : la pose n'a pas été essayée
