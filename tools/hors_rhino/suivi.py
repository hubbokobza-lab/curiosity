# -*- coding: utf-8 -*-
"""Végétation, disposition dans une emprise et parterre suivent leur contour : avec la vraie annulation de Rhino, sans ouvrir Rhino.

    python3 -B tools/hors_rhino.py tools/hors_rhino/suivi.py <dossier du code> <sortie.json> <vegetation|emprise|parterre>

Lancé par tools/test_suivi.py. Chaque geste est un pas d'annulation ; puis, comme le plugin au repos, gdl_lien.mettre_a_jour est appelé sur les
courbes changées, annulation coupée. L'état comparé est le contenu réel des blocs : place, taille et essence de chaque sujet. Les événements
du plugin, eux, ne partent pas dans un document sans fenêtre : l'essai donne lui-même les objets changés. Une courbe libre y a une longueur
nulle : l'essai s'en tient aux lignes brisées, cercles et surfaces planes."""
from __future__ import division, print_function
import io
import json
import math
import os
import sys
import time
import traceback

CODE, SORTIE, PARTIE = sys.argv[1:4]
chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banc.py")
with io.open(chemin, encoding="utf-8") as f:
    t = f.read()
sys.argv = [sys.argv[0], CODE, "", SORTIE]
B = {"__name__": "banc", "__file__": chemin}
exec(compile(t[:t.rindex("\nmain()")].encode("utf-8") if str is bytes else t[:t.rindex("\nmain()")], chemin, "exec"), B)
B["SOUDER"] = False
rg, sc, curiosity = B["rg"], B["sc"], B["curiosity"]
B["preparer"]()
import Rhino.DocObjects as rdo
import gdl_core as core
import gdl_lien
import gdl_suivi

doc = sc.doc
k = core.unit_factor(doc)
fautes, faits, temps = [], [], {}
n = lambda v, d=3: round(float(str(v)) / k, d)


def faute(t):
    fautes.append(t)


def pts(L):
    return [rg.Point3d(p[0] * k, p[1] * k, (p[2] if len(p) > 2 else 0.0) * k) for p in L]


def poly(L, ferme=True):
    q = pts(L)
    return rg.PolylineCurve(q + q[:1] if ferme else q)


def courbe(L, ferme=True):
    return doc.Objects.AddCurve(poly(L, ferme))


def sujets(oid):
    """Ce qui est vraiment posé, dans le repère du dessin : [(x, y, z, échelle, angle, bloc)]."""
    o = doc.Objects.FindId(oid)
    out = []
    for s in o.InstanceDefinition.GetObjects():
        if not isinstance(s, rdo.InstanceObject):
            continue
        x = o.InstanceXform * s.InstanceXform
        e = math.sqrt(sum(float(str(x[i, 0])) ** 2 for i in range(3)))
        out.append((n(x[0, 3]), n(x[1, 3]), n(x[2, 3]), round(e, 3), round(math.degrees(math.atan2(float(str(x[1, 0])), float(str(x[0, 0])))), 1) % 360, s.InstanceDefinition.Name))
    return sorted(out)


def etat():
    st = rdo.ObjectEnumeratorSettings()
    out = []
    for o in doc.Objects.GetObjectList(st):
        if isinstance(o, rdo.InstanceObject):
            a = o.Attributes
            out.append(["objet", str(o.Id), sujets(o.Id), a.GetUserString(core.USER_PARAMS), a.GetUserString(gdl_lien.CLE_COURBE), a.GetUserString(gdl_lien.CLE_EMPREINTE)])
        else:
            out.append(["support", str(o.Id), gdl_lien.empreinte(o.Geometry)])
    return sorted(out, key=lambda q: q[1])


def pres(a, b):
    """États égaux, au millimètre et au dixième de degré près."""
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(pres(p, q) for p, q in zip(a, b))
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) < 2e-3 or abs(abs(a - b) - 360) < 0.2 or (abs(a) > 1 and abs(a - b) < 0.11)
    return a == b


def suivre(ids):
    avant = doc.UndoRecordingEnabled
    doc.UndoRecordingEnabled = False
    try:
        return gdl_lien.mettre_a_jour(doc, [str(i) for i in ids] if ids else None, False)
    finally:
        doc.UndoRecordingEnabled = avant


def geste(ids, f):
    r = doc.BeginUndoRecord("geste")
    f()
    doc.EndUndoRecord(r)
    t0 = time.time()
    out = suivre(ids)
    out["temps"] = time.time() - t0
    return out


def annuler(ids, touche=None):
    """Ctrl+Z (ou Ctrl+Maj+Z), puis le repos. Lancé par script, Rhino laisse un pas ouvert : il est refermé."""
    (touche or doc.Undo)()
    if doc.CurrentUndoRecordSerialNumber:
        doc.EndUndoRecord(doc.CurrentUndoRecordSerialNumber)
    suivre(ids)


def essai(nom, oid, ids, f, regenere=1, refus=0, verifier=None):
    """Un geste, ce qu'il doit donner, puis Ctrl+Z et Ctrl+Maj+Z, deux fois."""
    try:
        avant = etat()
        r = geste(ids, f)
        temps[nom] = round(r["temps"], 2)
        if r["regeneres"] != regenere or len(r["refus"]) != refus:
            faute(u"%s : %d refait(s), refus %s ; attendu %d et %d" % (nom, r["regeneres"], u" / ".join(r["refus"]), regenere, refus))
        if oid is not None and doc.Objects.FindId(oid) is None:
            faute(u"%s : l'objet a changé d'identifiant" % nom)
        apres = etat()
        if verifier:
            m = verifier()
            if m:
                faute(u"%s : %s" % (nom, m))
        for tour in (1, 2):
            annuler(ids)
            if not pres(etat(), avant):
                faute(u"%s : un Ctrl+Z ne rend pas l'état d'avant (tour %d)" % (nom, tour))
                break
            annuler(ids, doc.Redo)
            if not pres(etat(), apres):
                faute(u"%s : un Ctrl+Maj+Z ne refait pas (tour %d)" % (nom, tour))
                break
        faits.append(nom)
        return r
    except Exception:
        faute(u"%s : %s" % (nom, traceback.format_exc()[-900:]))


def remplace(cid, L, ferme=True):
    return lambda: doc.Objects.Replace(cid, poly(L, ferme))


def tour_(deg, cx, cy):
    return rg.Transform.Rotation(math.radians(deg), rg.Vector3d.ZAxis, pts([(cx, cy)])[0])


def glisse(dx, dy, dz=0.0):
    return rg.Transform.Translation(dx * k, dy * k, dz * k)


def restes(avant, apres, xf=None, tol=0.003):
    """Combien de sujets d'avant sont encore là, au même endroit et avec le même bloc (portés par xf s'il est donné). La taille n'est pas
    comparée : une touffe que le bord tenait petite reprend la sienne quand il s'éloigne."""
    libres, m = {}, 0
    for q in apres:
        libres.setdefault(q[5], []).append(q)
    for p in avant:
        a = pts([p[:3]])[0]
        if xf is not None:
            a.Transform(xf)
        x, y = n(a.X, 5), n(a.Y, 5)
        m += any(abs(q[0] - x) < tol and abs(q[1] - y) < tol for q in libres.get(p[5], ()))
    return m


def dedans(L, x, y):
    c = False
    for (x1, y1), (x2, y2) in zip(L, L[1:] + L[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


R = [(0, 0), (10, 0), (10, 6), (0, 6)]
TIRE = [(0, 0), (10, 0), (14, 8), (0, 6)]
COUPE = [(0, 0), (6, 0), (6, 6), (0, 6)]
MINUSCULE = [(0, 0), (.02, 0), (.02, .02), (0, .02)]


def poser(outil, entree, **r):
    return curiosity.poser(outil, entree, **r)[0]


def vegetation():
    for essence, reg in (("lavande", {}), ("olivier", {"densite": 25.0, "distance": 1.5})):
        c = courbe(R)
        o = poser("vegetation:" + essence, str(c), **reg)
        av = sujets(o)
        print(essence, len(av))
        if len(av) < 5:
            faute(u"%s : %d sujets seulement dans une courbe fermée de 60 m²" % (essence, len(av)))
        if not all(dedans(R, p[0], p[1]) for p in av):
            faute(u"%s : des pieds hors du contour" % essence)

        def tire(L=TIRE):
            ap = sujets(o)
            garde, voulu = restes(av, ap), len([p for p in av if dedans(L, p[0], p[1])])
            print("  gardés %d sur %d encore dedans, %d en tout" % (garde, voulu, len(ap)))
            if L is TIRE and garde < len(av):
                return u"contour agrandi : %d plantes sur %d seulement sont restées en place" % (garde, len(av))
            if L is COUPE and garde < 0.8 * voulu:
                return u"contour réduit : %d plantes gardées sur %d encore dedans" % (garde, voulu)
            a, b = (sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(M, M[1:] + M[:1])) for M in (R, L))
            if abs(len(ap) - len(av) * b / a) > max(2, 0.12 * len(ap)):
                return u"densité changée : %d sujets, %d attendus" % (len(ap), round(len(av) * b / a))
            if not all(dedans(L, p[0], p[1]) for p in ap):
                return u"des pieds hors du contour"
        essai(essence + u", sommet tiré", o, [c], remplace(c, TIRE), verifier=tire)
        annuler([c])
        essai(essence + u", côté rentré", o, [c], remplace(c, COUPE), verifier=lambda: tire(COUPE))
        annuler([c])
        for nom, xf in ((u"déplacé", glisse(7, -3, 0.5)), (u"tourné", tour_(37, 2, 1))):
            av = sujets(o)
            essai(essence + u", contour " + nom, o, [c], lambda: doc.Objects.Transform(c, xf, True), verifier=lambda: None if restes(av, sujets(o), xf) == len(av) else
                  u"%d plantes sur %d ont suivi" % (restes(av, sujets(o), xf), len(av)))
        av = sujets(o)
        essai(essence + u", contour à l'échelle 2", o, [c], lambda: doc.Objects.Transform(c, rg.Transform.Scale(rg.Plane.WorldXY, 2, 2, 1), True),
              verifier=lambda: None if len(sujets(o)) > 3 * len(av) else u"%d sujets, %d avant" % (len(sujets(o)), len(av)))
        # impossible, puis de nouveau possible
        av = sujets(o)
        L0 = doc.Objects.FindId(c).Geometry.Duplicate()
        essai(essence + u", contour ouvert", o, [c], remplace(c, R, False), 0, 1, lambda: None if sujets(o) == av else u"l'objet a changé")
        if suivre([c])["refus"]:
            faute(essence + u" : le refus est redit alors que rien n'a changé")
        essai(essence + u", contour refermé", o, [c], lambda: doc.Objects.Replace(c, L0), 0)
        # déplacée seule : elle revient au changement suivant
        doc.Objects.Transform(o, glisse(0, 30), True)
        if suivre([c])["regeneres"]:
            faute(essence + u" : déplacée seule, elle n'aurait pas dû bouger tout de suite")
        geste([c], lambda: doc.Objects.Transform(c, glisse(1, 0), True))
        if not pres(sujets(o)[0][1], av[0][1]):
            faute(essence + u" : déplacée seule, elle n'est pas revenue sur son contour")
        # courbe effacée
        av = sujets(o)
        doc.Objects.Delete(c, True)
        r = suivre(None)
        if sujets(o) != av or not r["orphelins"]:
            faute(essence + u" : courbe effacée, l'objet devait rester")
        doc.Objects.Delete(o, True)
    copies()
    supports()
    anciennes()


def copies():
    c = courbe(R)
    o = poser("vegetation:lavande", str(c))
    o2, dep = poser("vegetation:buis", str(c)), glisse(20, 0)
    r = essai(u"deux plantations sur la même courbe", o, [c], remplace(c, TIRE), 2)
    seule = doc.Objects.Transform(o, glisse(0, -40), False)
    a0 = sujets(seule)
    c2 = doc.Objects.Transform(c, dep, False)
    o3 = doc.Objects.Transform(o, dep, False)
    geste([c], remplace(c, R))
    if sujets(seule) != a0:
        faute(u"copie sans sa courbe : elle devait rester en place")
    if doc.Objects.FindId(o3).Attributes.GetUserString(gdl_lien.CLE_COURBE).lower() != str(c2).lower():
        faute(u"copie avec sa courbe : elle n'a pas pris la courbe copiée")
    if min(p[0] for p in sujets(o3)) < 19.9:
        faute(u"copie avec sa courbe : elle est revenue sur l'originale")
    a1 = sujets(o)
    r = geste([c2], lambda: doc.Objects.Transform(c2, glisse(0, 5), True))
    if r["regeneres"] != 1 or sujets(o) != a1:
        faute(u"copie : tirer sa courbe a touché l'original (%s)" % r)
    # l'original est effacé : la copie restée sans contour ne prend pas sa place
    c3 = courbe([(x + 60, y) for x, y in R])
    o4 = poser("vegetation:lavande", str(c3))
    orpheline = doc.Objects.Transform(o4, glisse(0, -40), False)
    doc.Objects.Delete(o4, True)
    a2 = sujets(orpheline)
    geste([c3], remplace(c3, [(x + 60, y) for x, y in TIRE]))
    if sujets(orpheline) != a2:
        faute(u"original effacé : la copie est partie sur son contour")
    # l'original est déplacé seul, la copie posée à côté : c'est toujours l'original qui revient
    c4 = courbe([(x + 90, y) for x, y in R])
    o5 = poser("vegetation:lavande", str(c4))
    o6 = doc.Objects.Transform(o5, glisse(0, -40), False)
    doc.Objects.Transform(o5, glisse(0, 40), True)
    a3 = sujets(o6)
    geste([c4], remplace(c4, [(x + 90, y) for x, y in TIRE]))
    if sujets(o6) != a3 or not all(-5 < p[1] < 20 for p in sujets(o5)):
        faute(u"original déplacé, copie à côté : le mauvais des deux a suivi le contour")
    for i in (c3, orpheline, c4, o5, o6):
        doc.Objects.Delete(i, True)
    faits.append(u"copies")
    for i in (o, o2, o3, seule, c, c2):
        doc.Objects.Delete(i, True)


def supports():
    """Contour, ligne, surface, maillage et points dans une même plantation."""
    c, l = courbe(R), courbe([(0, 10), (12, 10)], False)
    f = doc.Objects.AddBrep(rg.Brep.CreateFromCornerPoints(*(pts([(20, 0), (28, 0, 1), (28, 6, 1), (20, 6)]) + [doc.ModelAbsoluteTolerance])))
    p = [doc.Objects.AddPoint(q) for q in pts([(-3, 0), (-3, 3), (-3, 6)])]
    o = poser("vegetation:olivier", [str(i) for i in [c, l, f] + p], densite=20.0, distance=1.5, entraxe=3.0)
    av = sujets(o)

    def autres(garde):
        """Les plantes des supports qui n'ont pas bougé n'ont pas bougé non plus."""
        a = [q for q in av if garde(q)]
        m = restes(a, sujets(o))
        return None if m == len(a) else u"%d plantes sur %d ont changé sur les supports restés en place" % (len(a) - m, len(a))
    essai(u"plusieurs supports, contour tiré", o, [c], remplace(c, TIRE), verifier=lambda: autres(lambda q: q[0] < -1 or q[0] > 19 or q[1] > 9))
    annuler([c])
    essai(u"plusieurs supports, ligne allongée", o, [l], remplace(l, [(0, 10), (15, 10)], False), verifier=lambda: autres(lambda q: q[0] < -1 or q[0] > 19 or q[1] < 9))
    annuler([l])
    essai(u"plusieurs supports, surface déplacée", o, [f], lambda: doc.Objects.Transform(f, glisse(0, -4), True), verifier=lambda: autres(lambda q: q[0] < 19))
    annuler([f])
    essai(u"plusieurs supports, point déplacé", o, [p[1]], lambda: doc.Objects.Transform(p[1], glisse(-2, 0), True),
          verifier=lambda: autres(lambda q: q[0] > -1) or (None if any(abs(q[0] + 5) < 1e-3 and abs(q[1] - 3) < 1e-3 for q in sujets(o)) else u"le sujet n'a pas suivi son point"))
    annuler([p[1]])
    doc.Objects.Delete(p[2], True)
    doc.Objects.Delete(l, True)
    geste([c], remplace(c, TIRE))
    m = autres(lambda q: q[0] < -1 or q[0] > 19 or q[1] > 9)
    if m:
        faute(u"support effacé parmi plusieurs : " + m)
    faits.append(u"support effacé parmi plusieurs")
    for i in [o, c, f] + p[:2]:
        doc.Objects.Delete(i, True)


def delier(o):
    """L'objet tel qu'une version antérieure l'a posé."""
    a = doc.Objects.FindId(o).Attributes.Duplicate()
    v = json.loads(a.GetUserString(core.USER_PARAMS))
    v.pop("suit", None)
    a.SetUserString(core.USER_PARAMS, json.dumps(v, sort_keys=True, ensure_ascii=False))
    d = doc.Objects.FindId(o).InstanceDefinition
    doc.InstanceDefinitions.Modify(d.Index, a.GetUserString(core.USER_ID) + "_0123456789", d.Description, True)
    for q in (gdl_lien.CLE_COURBE, gdl_lien.CLE_AUTRES, gdl_lien.CLE_EMPREINTE, gdl_suivi.CLE_POSE, gdl_suivi.CLE_TRACES):
        a.DeleteUserString(q)
    doc.Objects.ModifyAttributes(o, a, True)


def ancienne(outil, entree, cid, **reg):
    o = poser(outil, entree, **reg)
    delier(o)
    a = sujets(o)
    geste([cid], lambda: doc.Objects.Transform(cid, glisse(0, 1), True))
    if sujets(o) != a:
        faute(outil + u" : posé avant, sans lien, il a bougé")
    geste([cid], lambda: doc.Objects.Transform(cid, glisse(0, -1), True))
    o = curiosity.modifier(o)[0]
    if not doc.Objects.FindId(o).Attributes.GetUserString(gdl_lien.CLE_COURBE):
        faute(outil + u" : options validées, il n'a pas reçu le lien")
    r = geste([cid], lambda: doc.Objects.Transform(cid, glisse(0, 1), True))
    if r["regeneres"] != 1:
        faute(outil + u" : options validées, il ne suit pas (%s)" % r)
    faits.append(outil + u", posé avant")
    doc.Objects.Delete(o, True)


def anciennes():
    c = courbe(R)
    ancienne("vegetation:lavande", str(c), c)
    doc.Objects.Delete(c, True)


def emprise():
    mur = lambda a, h: [(0, 0, 0), (a, 0, 0), (a, 0, h), (0, 0, h)]
    cas = [("vegetation", R, TIRE), ("tables", [(0, 0), (12, 0), (12, 9), (0, 9)], [(0, 0), (12, 0), (16, 12), (0, 9)]),
           ("salons", [(0, 0), (14, 0), (14, 10), (0, 10)], [(0, 0), (14, 0), (18, 13), (0, 10)]),
           ("vitrines", [(0, 0), (8, 0), (8, 6), (0, 6)], [(0, 0), (8, 0), (11, 9), (0, 6)]), ("contour", [(0, 0), (8, 0), (8, 6), (0, 6)], [(0, 0), (8, 0), (11, 9), (0, 6)]),
           ("luminaires", [(0, 0, 3), (8, 0, 3), (8, 6, 3), (0, 6, 3)], [(0, 0, 3), (8, 0, 3), (12, 9, 3), (0, 6, 3)]),
           ("luminaires_grappe", [(0, 0, 3), (4, 0, 3), (4, 3, 3), (0, 3, 3)], [(0, 0, 3), (4, 0, 3), (6, 5, 3), (0, 3, 3)]),
           ("cadres", mur(5, 2.7), mur(7, 2.7)), ("appliques", mur(5, 2.7), mur(8, 2.7)), ("luminaires_ligne", [(0, 0, 3), (6, 0, 3)], [(0, 0, 3), (6, 4, 3)])]
    for v, L, T in cas:
        ferme = v != "luminaires_ligne"
        c = courbe(L, ferme)
        o = poser("emprise:" + v, str(c))
        av = sujets(o)
        print(v, len(av))
        if not av:
            faute(v + u" : rien de posé")

        def tire():
            ap = sujets(o)
            print("   ", len(av), "->", len(ap), "gardés", restes(av, ap))
            if ap == av and v != "luminaires_grappe":       # une grappe a un nombre fixe : agrandir son contour ne lui ajoute rien
                return u"rien n'a changé"
            if v == "vegetation" and restes(av, ap) < len(av):
                return u"%d éléments sur %d seulement sont restés en place" % (restes(av, ap), len(av))
        essai(v + u", point tiré", o, [c], remplace(c, T, ferme), verifier=tire)
        annuler([c])
        for nom, xf in ((u"déplacé", glisse(7, -3, 0.2)), (u"tourné", tour_(37, 2, 1))):
            a2 = sujets(o)
            essai(v + u", contour " + nom, o, [c], lambda: doc.Objects.Transform(c, xf, True), verifier=lambda: None if restes(a2, sujets(o), xf) == len(a2) else
                  u"%d éléments sur %d ont suivi" % (restes(a2, sujets(o), xf), len(a2)))
        a2 = sujets(o)
        X = [(p[0] * .001, p[1] * .001, p[2] * .001 if len(p) > 2 else 0) for p in L]
        if ferme:
            essai(v + u", trop petit", o, [c], remplace(c, X), 0, 1)
            annuler([c])
            if sujets(o) != a2:
                faute(v + u" : refus puis annulation, l'objet a changé")
        if v == "luminaires_grappe":
            geste([c], lambda: doc.Objects.Transform(c, rg.Transform.Scale(rg.Plane(doc.Objects.FindId(c).Geometry.PointAtStart, rg.Vector3d.ZAxis), .8, .8, 1), True))
            if len(sujets(o)) != len(a2):
                faute(u"grappe, contour réduit : %d suspensions, %d avant" % (len(sujets(o)), len(a2)))
        doc.Objects.Delete(o, True)
        doc.Objects.Delete(c, True)
    c = courbe(R)
    ancienne("emprise:vegetation", str(c), c)
    o = poser("emprise:vegetation", str(c))
    c2, o2 = doc.Objects.Transform(c, glisse(20, 0), False), doc.Objects.Transform(o, glisse(20, 0), False)
    geste([c], remplace(c, TIRE))
    if doc.Objects.FindId(o2).Attributes.GetUserString("Curiosity Emprise").lower() != str(c2).lower():
        faute(u"emprise copiée avec sa courbe : elle n'a pas pris la courbe copiée")
    faits.append(u"emprise copiée")
    # palmier, arbuste et graminée dans un haricot : le palmier n'y tient pas, il arrive quand on l'agrandit, sans déplacer les autres
    import gdl_disposer as GD
    haricot = [(0.5 * i, 0.0 if i < 8 or i > 32 else 6.0 * math.sin(math.pi * (0.5 * i - 4) / 12.0)) for i in range(41)] + [(20, 12), (0, 12)]
    noms = sorted(GD.registre())
    trois = [[GD.GEN + next(x for x in noms if e in x.lower()), part] for e, part in (("palmier", 1.0), ("olivier", 2.0), ("stipa", 4.0))]
    c = courbe(haricot)
    o = poser("emprise:vegetation", str(c), coches=trois, densite=0.25, graine=5)
    av = sujets(o)
    par = lambda L: [len([p for p in L if e in p[5].lower()]) for e in ("palmier", "olivier", "stipa")]
    c3 = courbe([(1.8 * x, 1.8 * y) for x, y in haricot])
    neuf = par(sujets(poser("emprise:vegetation", str(c3), coches=trois, densite=0.25, graine=5)))

    def arrive():
        ap = sujets(o)
        print("haricot", par(av), "->", par(ap), "neuf", neuf)
        if par(av)[0]:
            return u"l'essai suppose que le palmier ne tient pas au départ"
        if not par(ap)[0] or any(abs(a - b) > max(1, 0.15 * b) for a, b in zip(par(ap), neuf)):
            return u"%s, une pose neuve donne %s" % (par(ap), neuf)
    grandir = lambda f: lambda: doc.Objects.Transform(c, rg.Transform.Scale(rg.Plane(rg.Point3d(0, 0, 0), rg.Vector3d.ZAxis), f, f, 1), True)
    essai(u"haricot agrandi", o, [c], grandir(1.8), verifier=arrive)
    grand = sujets(o)
    essai(u"haricot rétréci", o, [c], grandir(1 / 1.8), verifier=lambda: None if restes(av, sujets(o)) == len(av) == len(sujets(o)) else u"le premier semis n'est pas revenu")
    essai(u"haricot agrandi de nouveau", o, [c], grandir(1.8), verifier=lambda: None if restes(grand, sujets(o)) == len(grand) == len(sujets(o)) else u"le résultat a changé")


def parterre():
    S, T = [(0, 0), (12, 0), (12, 15), (0, 15)], [(0, 0), (12, 0), (15, 18), (0, 15)]
    c, s, p = courbe(S), courbe([(3, 1), (9, 1)], False), courbe([(5, 8), (5.4, 8), (5.4, 8.4), (5, 8.4)])
    o = poser("parterre", (str(c), str(s)), poteaux=[str(p)])
    av = sujets(o)
    print("parterre", len(av))
    essai(u"parterre, salle tirée", o, [c], remplace(c, T), verifier=lambda: None if len(sujets(o)) > len(av) else u"%d sièges, %d avant" % (len(sujets(o)), len(av)))
    annuler([c])
    essai(u"parterre, scène avancée", o, [s], lambda: doc.Objects.Transform(s, glisse(0, 2), True), verifier=lambda: None if len(sujets(o)) < len(av) else u"%d sièges, %d avant" % (len(sujets(o)), len(av)))
    annuler([s])
    essai(u"parterre, poteau déplacé", o, [p], lambda: doc.Objects.Transform(p, glisse(2, 1), True))
    annuler([p])
    for nom, xf in ((u"déplacés", glisse(7, -3)), (u"tournés", tour_(37, 2, 1))):
        a2 = sujets(o)
        essai(u"parterre, tous " + nom, o, [c, s, p], lambda: [doc.Objects.Transform(i, xf, True) for i in (c, s, p)],
              verifier=lambda: None if restes(a2, sujets(o), xf) == len(a2) else u"%d sièges sur %d ont suivi" % (restes(a2, sujets(o), xf), len(a2)))
    a2 = sujets(o)
    essai(u"parterre, scène fermée", o, [s], remplace(s, [(3, 1), (9, 1), (9, 2)]), 0, 1, lambda: None if sujets(o) == a2 else u"l'objet a changé")
    annuler([s])
    doc.Objects.Delete(s, True)
    suivre(None)
    if sujets(o) != a2:
        faute(u"parterre : ligne de scène effacée, il devait rester")
    doc.Objects.Delete(o, True)
    s = courbe([(3, 1), (9, 1)], False)
    doc.Objects.Replace(c, poly(S))
    ancienne("parterre", (str(c), str(s)), c)


try:
    {"vegetation": vegetation, "emprise": emprise, "parterre": parterre}[PARTIE]()
except Exception:
    faute(traceback.format_exc()[-1500:])
with io.open(SORTIE, "wb") as f:
    f.write(json.dumps({"fautes": fautes, "faits": faits, "temps": temps}, ensure_ascii=False).encode("utf-8"))
print("FAUTES", len(fautes))
