# -*- coding: utf-8 -*-
# ruff: noqa: F821   (noms repris de mur_rideau_suit.py)
"""Recouvrement, calage sur les baies, blocs au contour, grands murs et départ « Façade », posés avec le vrai RhinoCommon.

    python3 -B tools/hors_rhino.py tools/hors_rhino/mur_rideau_calepin.py <dossier du code> <sortie.json> <lot>

Lancé par tools/test_mur_rideau_calepin.py, un lot par document. Le mur est dans le plan XZ, l'extérieur du côté des y négatifs ; mesures en mètres."""
from __future__ import division, print_function
import io
import json
import os
import sys
import time
import Rhino
import traceback

CODE, SORTIE, LOT = sys.argv[1:4]
chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mur_rideau_suit.py")
with io.open(chemin, encoding="utf-8") as f:
    t = f.read()
sys.argv = [sys.argv[0], CODE, "-", SORTIE]
t = t[:t.index("\nfor nom, f in (")]
exec(compile(t.encode("utf-8") if str is bytes else t, chemin, "exec"))
import gdl_ajuste_bloc as AB
dits = []
cm = lambda *v: ", ".join("%g" % (x / 100.0 * K) for x in v)
pave = lambda a, b: rg.Box(rg.BoundingBox(rg.Point3d(*[c * K for c in a]), rg.Point3d(*[c * K for c in b]))).ToBrep()
SANS = {"montant_src": "aucun", "traverse_src": "aucun", "bord": "", "panneau_src": "plein"}


def perce(L, H, trous, y=0.0):
    """Mur plan détouré : trous, [(x0, z0, x1, z1)]. Une face d'une extrusion percée, le banc ne sachant pas trouer une face plane."""
    def cadre(x0, z0, x1, z1):
        P = [rg.Point3d(x * K, z * K, 0) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1), (x0, z0))]
        return rg.PolylineCurve(P)
    e = rg.Extrusion.Create(cadre(0, 0, L, H), K, True)
    for q in trous:
        e.AddInnerProfile(cadre(*q))
    b = e.ToBrep()
    f = next(f for f in b.Faces if f.Loops.Count == len(trous) + 1 and f.GetBoundingBox(True).Diagonal.Z < 1e-6 and abs(f.GetBoundingBox(True).Center.Z) < 1e-6)
    b = f.DuplicateFace(False)
    b.Transform(rg.Transform.PlaneToPlane(rg.Plane.WorldXY, rg.Plane(rg.Point3d(0, y * K, 0), rg.Vector3d.XAxis, rg.Vector3d.ZAxis)))
    f = b.Faces[0]
    if f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid).Y > 0:
        b.Flip()
    return b


def dos(b):
    """Aire de la plus grande face plane (m2), par son contour : le banc ne calcule pas les propriétés de masse."""
    pire = 0.0
    for f in b.Faces:
        ok, pl = f.OuterLoop.To3dCurve().TryGetPolyline()
        if ok:
            v = rg.Vector3d.Zero
            for i in range(1, pl.Count - 1):
                v += rg.Vector3d.CrossProduct(pl[i] - pl[0], pl[i + 1] - pl[0])
            pire = max(pire, v.Length / 2.0 / K ** 2)
    return pire


def pieces(m, cintres=False):
    """cintres : le banc n'assemble pas les volumes balayés, leur fermeture ne se juge que dans Rhino. [(rôle, sommets en mètres, aire du dos en m2)] des panneaux."""
    out = []
    for o in MR.pieces_du_mur(doc, m):
        role = o.Attributes.GetUserString(MR.MR_ROLE)
        if not role.startswith("panneau"):
            continue
        L = [o.Geometry] if not isinstance(o, rdo.InstanceObject) else [q.Geometry.Duplicate() for q in o.InstanceDefinition.GetObjects()]
        for g in L:
            if isinstance(o, rdo.InstanceObject):
                g.Transform(o.InstanceXform)
            b = g if isinstance(g, rg.Brep) else g.ToBrep()
            verifie(cintres or b.IsSolid and b.IsValid, "%s : volume fermé" % role)
            out.append((role, [(v.Location.X / K, v.Location.Y / K, v.Location.Z / K) for v in b.Vertices], dos(b)))
    return out


def ecart(P, Q):
    """Distance entre deux pièces convexes de même axe x (positive : séparées), par leurs coupes dans le plan yz et en x."""
    d = max(min(p[0] for p in P) - max(q[0] for q in Q), min(q[0] for q in Q) - max(p[0] for p in P))
    for A in (P, Q):
        h = sorted(set((round(p[1], 7), round(p[2], 7)) for p in A))
        for i in range(len(h)):
            for j in range(i):
                ny, nz = h[i][1] - h[j][1], h[j][0] - h[i][0]
                l = (ny * ny + nz * nz) ** .5
                a, b = [p[1] * ny / l + p[2] * nz / l for p in P], [q[1] * ny / l + q[2] * nz / l for q in Q]
                d = max(d, min(a) - max(b), min(b) - max(a))
    return d


def libres(L, quoi, maxi=None):
    """Aucune pièce n'en traverse une autre."""
    pire, B = 9.0, [(min(p[0] for p in P), max(p[0] for p in P), min(p[2] for p in P), max(p[2] for p in P), P, r) for r, P, _v in L]
    for i, a in enumerate(B):
        for b in B[:i]:
            if a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]:
                pire = min(pire, ecart(a[4], b[4]))
    verifie(pire > -1e-5, u"%s : deux pièces se traversent de %.2f mm" % (quoi, -pire * 1000))
    if maxi is not None:
        verifie(pire < maxi, u"%s : elles reposent l'une sur l'autre (%.2f mm)" % (quoi, pire * 1000))


def recouvrement():
    for dec in (0.0, .5):
        _s, m = poser(plan(1.1, 1.05), **dict(SANS, largeurs=cm(22), hauteurs=cm(10.5), recouvrement=.08, epaisseur_plein=.012, joint=.004, decalage_u=dec))
        L = pieces(m)
        verifie(len(L) == (50 if not dec else 55), u"quinconce %g : %d tuiles" % (dec, len(L)))
        libres(L, u"tuiles, quinconce %g" % dec, .001)
        hauts = sorted(set(round(max(p[2] for p in P if abs(p[1]) < 1e-6), 4) for _r, P, _v in L))
        verifie(len(hauts) == 10 and all(abs(b - a - .105) < 2e-4 for a, b in zip(hauts, hauts[1:])), u"la partie vue est la taille saisie : %s" % hauts)
        longues = [max(p[2] for p in P if abs(p[1]) < 1e-6) - min(p[2] for p in P) for r, P, _v in L if not r.endswith("|0")]
        verifie(all(abs(x - .185) < 1e-4 for x in longues), u"la pièce fait la partie vue plus le recouvrement")
        verifie(min(p[2] for _r, P, _v in L for p in P) > -1e-6, u"le premier rang ne descend pas sous le mur")
    # recouvrement double de la partie vue, rangs inégaux, colonnes décalées
    for nom, reg in ((u"tuile plate", {"hauteurs": cm(9), "recouvrement": .17}), (u"rangs inégaux", {"hauteurs": cm(9, 15, 12), "recouvrement": .05}),
                     (u"colonnes décalées", {"hauteurs": cm(20), "recouvrement": .05, "decalage_v": .5})):
        _s, m = poser(plan(.9, 1.08), **dict(dict(SANS, largeurs=cm(18), epaisseur_plein=.012), **reg))
        libres(pieces(m), nom)
    # bloc du dessin : épaisseur gardée, posé devant des montants
    doc.InstanceDefinitions.Add("Ardoise", "", rg.Point3d.Origin, [pave((0, -.01, 0), (.3, .02, .5))])
    _s, m = poser(plan(1.2, 1.2), **dict(SANS, largeurs=cm(40), hauteurs=cm(30), recouvrement=.1, panneau_src="bloc:Ardoise", montant_src="", decalage_u=.5))
    L = pieces(m)
    libres(L, u"bloc à recouvrement", .001)
    P0 = [p for _r, P, _v in L for p in P]
    montants = [o.Geometry.GetBoundingBox(True) for o in MR.pieces_du_mur(doc, m) if o.Attributes.GetUserString(MR.MR_ROLE).startswith("montant")]
    verifie(montants and min(b.Min.Y for b in montants) / K > max(p[1] for p in P0) - 1e-6, u"les pièces sont devant les montants")
    verifie(doc.InstanceDefinitions.Find("Ardoise").GetObjects()[0].Geometry.GetBoundingBox(True).Diagonal.Y / K - .03 < 1e-9, u"le bloc du dessin n'a pas changé")
    # là où il ne s'applique pas, le mur est celui d'avant, et c'est dit
    for nom, brep, reg in ((u"courbe", onde(), {}), (u"traverses", plan(3, 2), {"traverse_src": ""})):
        reg = dict(dict(SANS, largeurs=cm(60), hauteurs=cm(50), preset="Mur-rideau"), **reg)
        del reg["preset"]
        a, b = poser(brep.DuplicateBrep(), **reg)[1], poser(brep.DuplicateBrep(), recouvrement=.1, **reg)[1]
        f = lambda m: sorted((r, [round(c, 4) for p in P for c in p]) for r, P, _v in pieces(m, True))
        verifie(f(a) == f(b), u"%s : sans effet sur les panneaux" % nom)
        effacer(a, b)
    b = plan(3, 2)
    ap = MR._apercu(MR.orienter(b.Faces[0]), K, b.Faces[0])
    v = curiosity.core.defaults_of(*(lambda q: (q["tabs"], q["general"]))(curiosity._spec_mur_rideau("")))
    dits.append(ap.calepin(dict(v, **dict(SANS, hauteurs=cm(10.5), largeurs=cm(22), recouvrement=.08, epaisseur_plein=.012))))
    verifie(u"18,53 cm" in dits[-1], dits[-1])
    for reg, mot in (({"traverse_src": ""}, u"traverses"), ({"epaisseur_plein": .2}, u"trop épais"), ({"permuter": 1}, u"couchée"), ({"decalage_u": .5, "decalage_v": .5}, u"un seul des deux")):
        dits.append(ap.calepin(dict(v, **dict(dict(SANS, hauteurs=cm(10.5), recouvrement=.08), **reg))))
        verifie(mot in dits[-1], dits[-1])


def apercu():
    """Aperçu de la fenêtre : la trame s'arrête au bord des baies, dont le contour est dessiné ; sans ces réglages, comme avant."""
    b = perce(3, 2.5, [(.8, .7, 1.7, 1.6)])
    f = b.Faces[0]
    v = curiosity.core.defaults_of(*(lambda q: (q["tabs"], q["general"]))(curiosity._spec_mur_rideau("")))
    v = dict(v, **dict(SANS, largeurs=cm(22), hauteurs=cm(10.5)))

    def milieux(**r):
        return [(c.PointAt(c.Domain.Mid), q, c.IsClosed and c.GetBoundingBox(True)) for c, _t, q in MR._apercu(MR.orienter(f), K, f)(dict(v, **r))]
    dedans = lambda p, e: .8 + e < p.X < 1.7 - e and .7 + e < p.Z < 1.6 - e
    L = milieux(calage=1, recouvrement=.05)
    verifie(len(L) > 100 and not [1 for p, _q, _b in L if dedans(p, .001)], u"aperçu : rien dans la baie")
    T = [b for _p, q, b in L if b and q == "bord"]
    verifie(len(T) == 1 and max(abs(a - c) for a, c in zip((T[0].Min.X, T[0].Min.Z, T[0].Max.X, T[0].Max.Z), (.8, .7, 1.7, 1.6))) < 1e-6, u"aperçu : contour de la baie")
    verifie([1 for p, _q, _b in milieux() if dedans(p, .001)], u"aperçu d'un mur ordinaire : inchangé")


BAIES = [(.9, .95, 1.9, 2.15), (2.65, .95, 3.65, 2.15), (1.6, 3.0, 2.6, 4.2)]


TUILES = dict(SANS, largeurs=cm(22), hauteurs=cm(10.5), joint=.004, decalage_u=.5)


def baies(n):
    """Baies alignées, décalées, puis presque alignées : rien dans la baie, rien qui se traverse, tout le mur couvert."""
    trous, reg = (BAIES[:2], BAIES, [(.9, .97, 1.9, 2.15), (2.65, 1.0, 3.65, 2.2)])[n], TUILES
    if True:
        for rec in (0.0, .06):
            _s, m = poser(perce(4.5, 5.0, trous), **dict(reg, calage=1, calage_max=4.0, recouvrement=rec, epaisseur_plein=.012))
            L = pieces(m)
            libres(L, u"baies %d, recouvrement %g" % (n, rec))
            for x0, z0, x1, z1 in trous:
                for r, P, _v in L:
                    A = [p for p in P if x0 + .003 < p[0] < x1 - .003 and z0 + .003 < p[2] < z1 - .003]
                    verifie(not A, u"%s : rien dans la baie %s ; %s" % (r, (x0, z0, x1, z1), [[round(c, 4) for c in p] for p in P]))
            effacer(m)
        # sans recouvrement, les panneaux et leurs joints couvrent tout le mur
        _s, m = poser(perce(4.5, 5.0, trous), **dict(reg, calage=1, calage_max=4.0, joint=.0))
        aire = sum(v for _r, _P, v in pieces(m))
        voulu = 4.5 * 5 - sum((c - a) * (d - b) for a, b, c, d in trous)
        verifie(abs(aire - voulu) < .004 * voulu, u"baies %d : %.3f m2 couverts sur %.3f" % (n, aire, voulu))
        effacer(m)


def calage():
    reg, b = TUILES, perce(4.5, 5.0, BAIES)
    srf = MR.orienter(b.Faces[0])
    v = curiosity.core.defaults_of(*(lambda q: (q["tabs"], q["general"]))(curiosity._spec_mur_rideau("")))
    v.update(dict(reg, calage=1, calage_max=5.0))
    G = MR.grille(srf, v, K, b.Faces[0])
    for c, niv in (("v", (.95, 2.15, 3.0, 4.2)), ("u", (.9, 1.9, 2.65, 3.65, 1.6, 2.6))):
        C = G["calage"][c]
        for x in niv:
            sur = min(abs(p / K - x) for p in C["pos"]) < 1e-5
            verifie(sur == any(abs(q / K - x) < 1e-3 for q in C["cales"]), u"%s : %g calé" % (c, x))
        verifie(all(abs(e[3] - 1) <= .05 + 1e-9 for e in C["echelles"]), u"%s : limite tenue" % c)
    verifie(len(G["calage"]["v"]["cales"]) == 4, u"les quatre hauteurs de baie tombent juste")
    dits.append(MR._apercu(srf, K, b.Faces[0]).calepin(v))
    # le mur suit encore sa surface
    s, m = poser(perce(4.5, 5.0, BAIES[:1]), **dict(reg, calage=1))
    n = cellules(m)
    r = geste(lambda: doc.Objects.Replace(s, perce(4.5, 5.0, BAIES)), s)
    verifie(r["regeneres"] == 1 and cellules(m) != n, u"une baie ajoutée : la trame est refaite")
    avant = photo(m)
    touche(doc.Undo, s)
    verifie(cellules(m) == n, u"annulé : la trame d'avant")
    touche(doc.Redo, s)
    verifie(photo(m) == avant, u"rétabli")
    # sans le réglage, une face percée garde la trame de toujours
    a = MR.grille(srf, dict(v, calage=0), K, b.Faces[0])
    c = MR.grille(srf, dict(v, calage=0), K)
    verifie(a["cellules"] == c["cellules"] and a["calage"] is None, u"sans calage, la trame ne regarde pas les baies")


def blocs():
    doc.InstanceDefinitions.Add("Relief", "", rg.Point3d.Origin, [pave((0, 0, 0), (1, .02, 1)), pave((.3, -.04, .3), (.7, 0, .7))])
    reg = dict(SANS, largeurs=cm(60), hauteurs=cm(50), panneau_src="bloc:Relief")
    trou = [(.8, .7, 1.7, 1.6)]
    a = poser(perce(3, 2.5, trou), **reg)[1]
    b = poser(perce(3, 2.5, trou), bloc_bord="etirer", **reg)[1]
    f = lambda m: sorted((r, [round(c, 4) for p in P for c in p]) for r, P, _v in pieces(m))
    verifie(f(a) == f(b), u"« étirés » : comme avant le réglage")
    # le banc n'a pas de booléens de volumes : le repli doit poser la même chose que « étirés », à peu près, et le dire
    c = poser(perce(3, 2.5, trou), bloc_bord="couper", **reg)[1]
    verifie(set(r for r, _P, _v in pieces(c)) == set(r for r, _P, _v in pieces(a)), u"repli : les mêmes cases")
    vrai_ = MR._couper
    vus = []

    def espion(doc_, idef, xb, coupe, k, memo):
        vus.append(coupe)
        return [(g, a_) for g, a_ in MR._contenu_bloc(idef, xb)]
    MR._couper = espion
    try:
        d = poser(perce(3, 2.5, trou), bloc_bord="couper", **reg)[1]
        e = poser(perce(3, 2.5, trou), outil=u"mur-rideau:Façade", bloc_bord="couper", calage=0, largeurs=cm(60), hauteurs=cm(50), panneau_src="bloc:Relief")[1]
    finally:
        MR._couper = vrai_
    verifie(len(vus) > 8, u"%d cases coupées" % len(vus))
    for coupe in vus:
        for P, Q in zip(coupe["vus"], coupe["taille"]):
            verifie(min(p[0] for p in Q) <= min(p[0] for p in P) + 1e-6 and max(p[1] for p in Q) >= max(p[1] for p in P) - 1e-6, u"l'outil de coupe est plus large que la pièce")
    for m in (d, e):
        L = [o for o in MR.pieces_du_mur(doc, m) if not isinstance(o, rdo.InstanceObject)]
        verifie(L and all(o.Attributes.GetUserString(MR.MR_ID) == m for o in L), u"les morceaux appartiennent au mur")
    verifie(len(doc.InstanceDefinitions.Find("Relief").GetObjects()) == 2, u"le bloc du dessin n'a pas changé")


def leger():
    reg = dict(SANS, largeurs=cm(22), hauteurs=cm(10.5), joint=.004, decalage_u=.5)
    t0 = time.time()
    s, m = poser(plan(11, 8), **reg)
    L = MR.pieces_du_mur(doc, m)
    porteuses = [o for o in L if o.Attributes.GetUserString(MR.MR_PARAMS)]
    dits.append(u"%d pièces, %d portent les réglages, posées en %.1f s" % (len(L), len(porteuses), time.time() - t0))
    verifie(len(L) > 3500 and len(porteuses) == (len(L) + MR.PORTEUSES - 1) // MR.PORTEUSES, dits[-1])
    sans = next(o for o in L if not o.Attributes.GetUserString(MR.MR_PARAMS))
    verifie(MR.reglages_blocs(sans)["joint"] == .004 and curiosity.lire(sans.Id)["reglages"]["joint"] == .004, u"une pièce allégée retrouve les réglages de son mur")
    r = geste(lambda: doc.Objects.Transform(s, va(1), True), s)
    verifie(r["regeneres"] == 1 and len(MR.pieces_du_mur(doc, m)) == len(L), u"un grand mur de pièces simples suit sa surface")
    ids = curiosity.modifier(next(o for o in MR.pieces_du_mur(doc, m) if not o.Attributes.GetUserString(MR.MR_PARAMS)).Id, joint=.006)
    verifie(len(ids) == len(L) and MR.reglages_blocs(doc.Objects.FindId(ids[3]))["joint"] == .006, u"modifié depuis une pièce allégée")
    opt = MR.reglages_blocs(doc.Objects.FindId(ids[0]))
    verifie(MR.plafond(plan(4).Faces[0], opt, K) == MR.PIECES_MAX and MR.plafond(onde().Faces[0], opt, K) == MR.PANNEAUX_MAX and MR.plafond(plan(4).Faces[0], dict(opt, montant_src=""), K) == MR.PANNEAUX_MAX,
            u"le plafond relevé ne vaut que pour des pièces simples")
    porte = lambda o: bool(o.Attributes.GetUserString(MR.MR_PARAMS))
    # un panneau remplacé : tout le mur est refait, les porteuses aussi
    lire_ = MR.reglages_blocs
    MR.reglages_blocs = lambda o: dict(lire_(o), surcharges={"panneau|3|3": "bloc:absent"})
    try:
        ids = [MR._refaire(doc, doc.Objects.FindId(ids[1]))[0]]
    finally:
        MR.reglages_blocs = lire_
    verifie(MR.reglages_blocs(MR.pieces_du_mur(doc, m)[5])["surcharges"], u"remplacement retenu")
    L = MR.pieces_du_mur(doc, m)
    verifie(ids and len([o for o in L if porte(o)]) == (len(L) + MR.PORTEUSES - 1) // MR.PORTEUSES, u"un panneau remplacé : le mur garde ses porteuses")
    # toutes les porteuses effacées
    for o in [o for o in L if porte(o)]:
        doc.Objects.Delete(o.Id, True)
    L = MR.pieces_du_mur(doc, m)
    verifie(L and not [o for o in L if porte(o)] and MR.reglages_blocs(L[0])["joint"] == .006, u"porteuses effacées : réglages retrouvés")
    # enregistré puis relu : les textes du document et les clés sont dans le fichier
    chemin = SORTIE + ".3dm"
    verifie(doc.WriteFile(chemin, Rhino.FileIO.FileWriteOptions()), u"fichier écrit")
    f3 = Rhino.FileIO.File3dm.Read(chemin)
    lus = [o.Attributes.GetUserString(MR.MR_CLE) for o in f3.Objects if o.Attributes.GetUserString(MR.MR_ID) == m]
    verifie(len(lus) == len(L) and len(set(lus)) == 1 and json.loads(f3.Strings.GetValue(MR.MR_ID, lus[0]))["joint"] == .006, u"fichier relu sans porteuses : réglages présents")
    u = doc.BeginUndoRecord("modifier")
    ids = curiosity.modifier(L[0].Id, joint=.008)
    doc.EndUndoRecord(u)
    L = MR.pieces_du_mur(doc, m)
    verifie(len(ids) == len(L) and len([o for o in L if porte(o)]) > 50 and MR.reglages_blocs(L[7])["joint"] == .008, u"mur sans porteuses : modifié, et de nouveau porteur")
    # annulé jusqu'au joint d'avant : la clé mène aux anciens réglages
    avant_ = MR.reglages_blocs(L[7])["joint"]
    touche(doc.Undo, s)
    v = [MR.reglages_blocs(o)["joint"] for o in MR.pieces_du_mur(doc, m)[:200:20]]
    dits.append(u"après annulation : joint %s (avant %s)" % (sorted(set(v)), avant_))
    verifie(set(v) == set([.006]), dits[-1])
    touche(doc.Redo, s)
    # rien nulle part : refus
    seule = MR.pieces_du_mur(doc, m)[1]
    a = seule.Attributes.Duplicate()
    a.SetUserString(MR.MR_ID, "ailleurs")
    a.SetUserString(MR.MR_CLE, "inconnue")
    a.DeleteUserString(MR.MR_PARAMS)
    doc.Objects.ModifyAttributes(seule.Id, a, True)
    verifie(MR._refaire(doc, doc.Objects.FindId(seule.Id))[0] is None, u"réglages introuvables : refus, pas un mur par défaut")
    # petit mur : chaque pièce garde tout, comme avant
    m = poser(plan(3, 2), **reg)[1]
    verifie(all(o.Attributes.GetUserString(MR.MR_PARAMS) for o in MR.pieces_du_mur(doc, m)), u"un mur ordinaire n'est pas allégé")


def facade():
    s, m = poser(perce(4.5, 5.0, BAIES), outil=u"mur-rideau:Façade")
    L = pieces(m)
    libres(L, u"façade")
    verifie(len(L) > 60, u"%d panneaux" % len(L))
    lu = MR.reglages_blocs(MR.pieces_du_mur(doc, m)[0])
    verifie(lu["calage"] and lu["preset"] == u"Façade", u"réglages gardés")
    roles = set(o.Attributes.GetUserString(MR.MR_ROLE).split("|")[0] for o in MR.pieces_du_mur(doc, m))
    verifie(roles == set(["panneau"]), u"ni cadre ni bord : %s" % sorted(roles))
    # joint exact : deux voisins d'un rang
    P = sorted((min(p[0] for p in q), max(p[0] for p in q)) for r, q, _v in L if r.endswith("|0"))
    j = [b[0] - a[1] for a, b in zip(P, P[1:])]
    verifie(j and all(abs(x - .008) < 1e-4 for x in j), u"joint de 8 mm : %s" % [round(x, 4) for x in j[:4]])
    n = len(L)
    ids = curiosity.modifier(MR.pieces_du_mur(doc, m)[0].Id, recouvrement=.05, alternance="damier", panneau_b_src="plein", matiere_panneau_b="travertin")
    libres(pieces(mur(ids[0])), u"façade à recouvrement")
    verifie(abs(len(pieces(mur(ids[0]))) - n) <= 4, u"mêmes cases avec recouvrement")
    m = poser(onde(), outil=u"mur-rideau:Façade")[1]
    verifie(cellules(m) > 50, u"façade courbe : posée sur la surface")


try:
    {"recouvrement": recouvrement, "calage": calage, "calage0": lambda: baies(0), "calage1": lambda: baies(1), "calage2": lambda: baies(2), "apercu": apercu, "blocs": blocs, "leger": leger, "facade": facade}[LOT]()
except Exception:
    fautes.append(traceback.format_exc())
with io.open(SORTIE, "w", encoding="utf-8") as f:
    f.write(u"%s" % json.dumps({"faits": [u"%s" % x for x in faits], "fautes": [u"%s" % x for x in fautes], "dits": [u"%s" % x for x in dits]}, ensure_ascii=False))
