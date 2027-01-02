# -*- coding: utf-8 -*-
# ruff: noqa: F821   (noms repris de mur_rideau.py)
"""Ouvrants du mur-rideau, posés avec le vrai RhinoCommon : nombre, place, sens d'ouverture, jeu, bloc du dessin intact, refus, retour.

    python3 -B tools/hors_rhino.py tools/hors_rhino/mur_rideau_ouvrants.py <dossier du code> <sortie.json>

Lancé par tools/test_mur_rideau_ouvrants.py. Mur dans le plan XZ, l'extérieur du côté des y négatifs ; mesures en mètres."""
from __future__ import division, print_function
import io
import json
import os
import sys

CODE, SORTIE = sys.argv[1:3]
chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mur_rideau.py")
with io.open(chemin, encoding="utf-8") as f:
    t = f.read()
sys.argv = [sys.argv[0], CODE, "-", SORTIE]
t = t[:t.rindex("\nmain()")]
exec(compile(t.encode("utf-8") if str is bytes else t, chemin, "exec"))
B["preparer"]()
import gdl_mur_rideau as MR
import mur_rideau_ouvrant as MO
import gdl_ajuste_bloc as AB

doc, faits, fautes = sc.doc, [], []
pave = lambda a, b: rg.Box(rg.BoundingBox(rg.Point3d(*[c * K for c in a]), rg.Point3d(*[c * K for c in b]))).ToBrep()
# bloc en relief : X largeur, Z hauteur, l'extérieur du côté des Y négatifs
doc.InstanceDefinitions.Add("Relief", "", rg.Point3d.Origin, [pave((0, 0, 0), (1, .02, 1)), pave((.3, -.04, .3), (.7, 0, .7))])


def vrai(ok, quoi):
    faits.append(quoi)
    if not ok:
        fautes.append(quoi)


def bloc():
    bb = AB.boite(doc.InstanceDefinitions.Find("Relief"))
    return [round(x, 6) for x in (bb.Min.X, bb.Min.Y, bb.Min.Z, bb.Max.X, bb.Max.Y, bb.Max.Z)], len(doc.InstanceDefinitions.Find("Relief").GetObjects())


def mur(nom=None, L=0.7, H=1.2, avant=None, **reg):
    """{rôle: pièce relevée} d'un mur, et ce que la fenêtre en montre."""
    b = (surface(nom) if nom else rg.PlaneSurface(rg.Plane(rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.ZAxis), rg.Interval(0, L * K), rg.Interval(0, H * K))).ToBrep()
    oid = doc.Objects.AddBrep(b)
    reg = dict((str(n), v) for n, v in reg.items())
    if avant is None:
        ids = curiosity.poser("mur-rideau", oid, **reg)
    else:
        ids = curiosity.modifier(curiosity.poser("mur-rideau", oid, **avant)[0], **reg)
    P = dict((p["role"], p) for p in releve(ids))
    srf = MR.orienter(b.Faces[0], reg.get("inverser"), reg.get("permuter"))
    f = MR._apercu(srf, K, b.Faces[0])
    v = curiosity.core.defaults_of(*(lambda q: (q["tabs"], q["general"]))(curiosity._spec_mur_rideau("")))
    v.update(reg)
    out = {"P": P, "texte": f.texte_ouvrants(v), "schema": schema(f, v), "traits": [q for _c, _r, q in f(v)]}
    for i in list(ids) + [oid]:
        doc.Objects.Delete(i, True)
    return out


def roles(m, r):
    return sorted(n for n in m["P"] if n.split("|")[0] == r)


def serre(a, b, tol=0.0015):
    return abs(a - b) < tol


E = {"largeurs": "%g, %g*, %g" % (.1 * K, .5 * K, .1 * K), "hauteurs": "%g, %g*, %g" % (.1 * K, 1.0 * K, .1 * K)}
NU = dict((n, v.replace("*", "")) for n, v in E.items())


def meme(a, b):
    return sorted(a["P"]) == sorted(b["P"]) and all(a["P"][n]["faces"] == b["P"][n]["faces"] and a["P"][n]["mats"] == b["P"][n]["mats"] for n in a["P"])


def essais():
    nu = mur(largeur=.04, **NU)              # cadres de 4 cm : sans étoile, l'outil retire un montant à moins de deux cadres du bord
    m = mur(**E)
    vrai(len(roles(m, "panneau")) == 9 and roles(m, "chassis") == ["chassis|1|1"] and roles(m, "poignee") == ["poignee|1|1"], "exemple : 9 panneaux, un seul ouvrant, au centre")
    vrai(m["texte"] == u"1 ouvrant, fermé.", "exemple : le constat (%r)" % m["texte"])
    vrai("ouvrant" in m["traits"] and "ouvrant" not in nu["traits"], "l'aperçu dessine l'ouvrant, et seulement lui")
    vrai("ouvrant_type" in str(m["schema"]["dessin"]) and "ouvrant_type" not in str(nu["schema"]["dessin"]), "le schéma marque la case")
    vrai("ouvrant_type" in nu["schema"]["masques"] and "ouvrant_type" not in m["schema"]["masques"], "réglages de l'ouvrant montrés avec les étoiles seulement")
    fin = mur(largeur=.04, **E)
    vrai(all(fin["P"][n]["faces"] == nu["P"][n]["faces"] for n in nu["P"] if n != "panneau|1|1"), "tout le reste du mur est inchangé")
    un, nu = mur(**dict(NU, largeurs=E["largeurs"])), mur(**NU)
    vrai(meme(un, nu) and u"Aucun ouvrant" in un["texte"], "étoiles d'un seul côté : même mur, et c'est dit")
    vrai(meme(mur(avant=E, **NU), nu) and meme(mur(avant=NU, **E), m), "ajouter puis retirer les étoiles")
    # jeu : cadres de 60, axes à 0,1 et 0,6 m
    c = m["P"]["chassis|1|1"]["boite"]
    vrai(serre(c[0], .136) and serre(c[3], .564) and serre(c[2], .136) and serre(c[5], 1.064), "châssis fermé au jeu de 6 mm des cadres : %r" % c)
    p = m["P"]["panneau|1|1"]["boite"]
    vrai(c[0] < p[0] < c[0] + .055 and c[2] < p[2] < c[2] + .055, "le vitrage est pris dans le châssis")
    vrai(c[1] < p[1] and p[4] < c[4], "le châssis enveloppe le vitrage en épaisseur : %r %r" % (c, p))
    h = m["P"]["poignee|1|1"]["boite"]
    vrai(h[1] > c[4] - .001 and h[3] < .136 + .055 and h[0] > .136, "poignée dedans, sur le montant opposé aux paumelles : %r" % h)
    vrai(h[2] + h[5] < 2 * .6, "la béquille pend : %r" % h)
    vrai(m["P"]["chassis|1|1"]["mats"][0] == m["P"]["bord|%s" % roles(m, "bord")[0].split("|", 1)[1]]["mats"][0], "châssis de la matière des cadres")
    # sens d'ouverture : où va le bord libre, où reste l'axe
    for genre, axe, libre in ((MO.GAUCHE, (3, .564), 1), (MO.DROITE, (0, .136), 1), (MO.SOUFFLET, (2, .136), 1), (MO.ITALIENNE, (5, 1.064), -1)):
        o = mur(ouvrant_type=genre, ouvrant_angle=90, **E)
        B_ = [o["P"][n + "|1|1"]["boite"] for n in ("chassis", "panneau", "poignee")]
        a, large = B_[0], .928 if genre in (MO.SOUFFLET, MO.ITALIENNE) else .428
        vrai(serre(a[axe[0]], axe[1], .007), "%s : l'axe reste en place (%r)" % (genre, a))
        vrai(serre(a[4] - a[1], large, .012) and (a[4] > .4 if libre > 0 else a[1] < -.4), "%s : il s'ouvre du bon côté (%r)" % (genre, a))
        vrai(all(q[1] > a[1] - .08 and q[4] < a[4] + .08 for q in B_), "%s : panneau et poignée suivent" % genre)
        vrai(len(B_) == 3 and u"ouvert à 90°" in o["texte"], "%s : le constat" % genre)
        # à 90 degrés, rien dans l'épaisseur du cadre voisin
        k_, s = axe[0], (1 if axe[0] >= 3 else -1)
        vrai(s * (a[k_] - axe[1]) < .0065, "%s : rien n'entre dans le cadre voisin" % genre)
    f = mur(ouvrant_type=MO.FIXE, ouvrant_angle=60, **E)
    vrai(not roles(f, "poignee") and f["P"]["chassis|1|1"]["boite"] == mur(ouvrant_type=MO.FIXE, **E)["P"]["chassis|1|1"]["boite"], "fixe : ni poignée ni angle")
    # panneau plein
    p = mur(panneau_src="plein", **E)
    vrai(len(roles(p, "chassis")) == 1 and "ouvrant_forme" not in p["schema"]["masques"], "plein : un châssis par défaut")
    p = mur(panneau_src="plein", ouvrant_forme=MO.AFFLEURANT, **E)
    q = p["P"]["panneau|1|1"]["boite"]
    vrai(not roles(p, "chassis") and roles(p, "poignee") and serre(q[0], .136) and serre(q[3], .564), "plein affleurant : sans châssis, au jeu (%r)" % q)
    vrai(serre(q[1], p["P"]["panneau|0|0"]["boite"][1], 1e-4), "plein affleurant : au nu des autres")
    # bloc du dessin
    avant = bloc()
    for mode in ("etirer", "proportions"):
        for forme in (MO.CHASSIS, MO.AFFLEURANT):
            b = mur(panneau_src="bloc:Relief", ajustement=mode, ouvrant_forme=forme, ouvrant_angle=0, **E)
            q = b["P"]["panneau|1|1"]["boite"]
            vrai(len(roles(b, "panneau")) == 9 and len(roles(b, "chassis")) == (forme == MO.CHASSIS), "bloc %s %s : ses pièces" % (mode, forme))
            d = .136 if forme == MO.AFFLEURANT else .136 + .055 - .016
            vrai(q[0] > d - .001 and q[3] < .7 - d + .001 and q[2] > d - .001 and q[5] < 1.2 - d + .001, "bloc %s %s : dans son ouverture (%r)" % (mode, forme, q))
            vrai(mode == "proportions" or (serre(q[0], d, .002) and serre(q[3], .7 - d, .002)), "bloc %s %s : il la remplit (%r)" % (mode, forme, q))
    vrai(bloc() == avant, "le bloc de l'utilisateur n'est pas touché")
    b = mur(panneau_src="bloc:Relief", ouvrant_angle=45, **E)
    vrai(b["P"]["panneau|1|1"]["boite"][4] > .2 and len(b["P"]["panneau|1|1"]["faces"]) == 12, "bloc ouvert : entier, tourné avec le châssis")
    # refus, panneau fixe gardé
    r = mur(panneau_src="aucun", **E)
    vrai(not roles(r, "chassis") and "sans panneau" in r["texte"], "aucun panneau : %r" % r["texte"])
    r = mur(L=.3, H=.3, largeurs="%g, %g*, %g" % (.1 * K, .1 * K, .1 * K), hauteurs="%g, %g*, %g" % (.1 * K, .1 * K, .1 * K))
    vrai(not roles(r, "chassis") and len(roles(r, "panneau")) == 9 and "trop petite" in r["texte"], "trop petite : %r" % r["texte"])
    # répétition, décalage, pose couchée
    R = {"largeurs": "%g, %g*" % (1.0 * K, 1.0 * K), "hauteurs": "%g*, %g" % (1.0 * K, 1.0 * K)}
    r = mur("plan", **R)
    vrai(roles(r, "chassis") == ["chassis|%d|%d" % (i, j) for i in (1, 3, 5) for j in (0, 2)], "suite répétée : %r" % roles(r, "chassis"))
    r = mur("plan", decalage_u=0.5, **R)
    vrai(0 < len(roles(r, "chassis")) <= 7 and len(roles(r, "chassis")) == len(roles(r, "poignee")), "décalage : %r, %r" % (roles(r, "chassis"), r["texte"]))
    r = mur("plan", permuter=True, largeurs="%g, %g*, %g" % (1. * K, 1. * K, 1. * K), hauteurs="%g, %g*, %g, %g, %g, %g" % ((1. * K,) * 6))
    c = [r["P"][n]["boite"] for n in roles(r, "chassis")]
    vrai(len(c) == 1 and serre(c[0][2], 1.036) and (serre(c[0][0], 1.036) or serre(c[0][0], 4.036)), "pose couchée : %r" % c)
    # montants retirés : jusqu'au joint ; l'ouvrant garde un jeu
    r = mur(montant_src="aucun", traverse_src="aucun", **E)
    vrai(len(roles(r, "chassis")) == 1, "sans montants : %r" % r["texte"])
    a, b = r["P"]["chassis|1|1"]["boite"], r["P"]["panneau|0|1"]["boite"]
    vrai(a[0] - b[3] > .001 and a[0] - b[3] < .02, "sans montants : jeu de %.1f mm avec le voisin" % (1000 * (a[0] - b[3])))
    # surfaces courbes
    for s in ("onde_u", "onde_uv"):
        for reg in ({}, {"mode": MR.MODE_FACETTE, "forme": MR.FORME_PLANS}, {"mode": MR.MODE_FACETTE, "forme": MR.FORME_TRIANGLES}):
            for mod in (.5, 1.5):
                z = "%g*" % (mod * K)
                r = mur(s, largeurs=z, hauteurs=z, ouvrant_angle=30, **reg)
                cases = lambda m, q: set("|".join(x.split("|")[1:3]) for x in roles(m, q))
                temoin = mur(s, largeurs=z[:-1], hauteurs=z[:-1], **reg)
                n, total = len(roles(r, "chassis")), len(cases(temoin, "panneau"))
                vrai(n == len(roles(r, "poignee")) and (n == total or (n < total and u"%d case" % (total - n) in r["texte"])),
                     "%s %r %g : %d ouvrants sur %d, %s" % (s, reg, mod, n, total, r["texte"]))
                vrai(cases(r, "panneau") == cases(temoin, "panneau"), "%s %r %g : aucune case vide" % (s, reg, mod))
    vrai(not [d for d in doc.Objects if not d.IsDeleted], "rien ne reste dans le dessin")


try:
    essais()
except Exception:
    import traceback
    fautes.append(traceback.format_exc()[-900:])
with io.open(SORTIE, "wb") as f:
    f.write((u"%s" % json.dumps({"faits": faits, "fautes": fautes}, ensure_ascii=False)).encode("utf-8"))
