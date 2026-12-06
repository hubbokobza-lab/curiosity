#! python 3
# -*- coding: utf-8 -*-
# Revue de la cuisine dans Rhino (document neuf) : tracés droit, en L, en U, trop court, et variantes.
# Pour chaque cas : contrôles géométriques (éléments vides, chevauchements, côté de la pièce, sol,
# plan de travail et crédence), pose dans le document, captures ombrées sous trois angles.
# Lancer : -RunPythonScript, puis le chemin. Rapport : cache/rapport_revue_cuisine.txt ;
# captures : travail/revue/cuisine/.
from __future__ import print_function
import sys, os, traceback, time, json
RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RAPPORT = os.path.join(RACINE, "cache", "rapport_revue_cuisine.txt")
CAPTURES = os.path.join(RACINE, "travail", "revue", "cuisine")
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
sys.path.insert(0, os.path.join(RACINE, "rhino"))
sys.path.insert(0, RACINE)
for m in list(sys.modules):
    if m.startswith("gdl"):
        del sys.modules[m]
out = []


def log(*a):
    out.append(" ".join(str(x) for x in a))
    with open(RAPPORT, "w") as f:
        f.write("\n".join(out))


CAS = [
    ("I", {"courbe": [[0, 0, 0], [3.0, 0, 0]]}),
    ("L", {"courbe": [[0, 0, 0], [3.6, 0, 0], [3.6, -2.4, 0]]}),
    ("U", {"courbe": [[0, -2.4, 0], [0, 0, 0], [3.2, 0, 0], [3.2, -2.4, 0]]}),
    ("L_gauche_sans_hauts", {"courbe": [[0, 0, 0], [3.6, 0, 0], [3.6, 2.4, 0]], "cote": "gauche", "hauts": 0}),
    ("L_prof45", {"courbe": [[0, 0, 0], [3.6, 0, 0], [3.6, -2.4, 0]], "profondeur": 0.45}),
    ("court", {"courbe": [[0, 0, 0], [1.0, 0, 0]]}),
    ("L_court", {"courbe": [[0, 0, 0], [1.4, 0, 0], [1.4, -1.2, 0]]}),
    ("L_mur_08", {"courbe": [[0, 0, 0], [0.8, 0, 0], [0.8, -2.0, 0]]}),
    ("U_etroit", {"courbe": [[0, -2.0, 0], [0, 0, 0], [1.6, 0, 0], [1.6, -2.0, 0]]}),
]
# cache/revue_cuisine_cas.txt (facultatif) : noms des cas à poser, un par ligne
_CHOIX = os.path.join(RACINE, "cache", "revue_cuisine_cas.txt")
if os.path.exists(_CHOIX):
    with open(_CHOIX) as f:
        _noms = [l.strip() for l in f if l.strip()]
    CAS = [c for c in CAS if c[0] in _noms] or CAS

try:
    import scriptcontext as sc
    import Rhino, Rhino.Geometry as rg, Rhino.DocObjects as rdo, System
    import gdl_core as core, gdl_cuisine as K, gdl_cuisine_plan as C, gdl_repartition as R
    doc = sc.doc
    log("document :", doc.Name, "objets :", doc.Objects.Count, "unité :", doc.ModelUnitSystem)
    if not os.path.isdir(CAPTURES):
        os.makedirs(CAPTURES)
    sp = K.spec()
    defauts = core.defaults_of(sp["tabs"], sp["general"])

    def boite_ref(g):
        d = doc.InstanceDefinitions.FindId(g.ParentIdefId)
        b = R.boite(d, 1.0)
        if b.IsValid:
            b.Transform(g.Xform)
        return d, b

    def chevauche(a, b, tol=0.02):
        dx = min(a.Max.X, b.Max.X) - max(a.Min.X, b.Min.X)
        dy = min(a.Max.Y, b.Max.Y) - max(a.Min.Y, b.Min.Y)
        dz = min(a.Max.Z, b.Max.Z) - max(a.Min.Z, b.Min.Z)
        return (dx, dy, dz) if dx > tol and dy > tol and dz > tol else None

    def court(n):
        return (n or "?").split(":")[-1][:40]

    def r2(p):
        return "(%.2f %.2f %.2f)" % (p.X, p.Y, p.Z)

    def cote_piece(pts, c):
        """Distance signée du point c au tracé (positive côté pièce) : celle du segment le plus proche."""
        best = None
        for a, b, L, d in C.segments(pts):
            t = max(0.0, min(L, (c[0] - a[0]) * d[0] + (c[1] - a[1]) * d[1]))
            px, py = a[0] + d[0] * t, a[1] + d[1] * t
            n = C.droite(d)
            dist = ((c[0] - px) ** 2 + (c[1] - py) ** 2) ** 0.5
            s = (c[0] - px) * n[0] + (c[1] - py) * n[1]
            if best is None or dist < best[0]:
                best = (dist, s)
        return best[1]

    kdoc = core.unit_factor(doc)  # unités du document par mètre
    calque = doc.Layers.FindName("REVUE_CUISINE")
    li = calque.Index if calque is not None else doc.Layers.Add("REVUE_CUISINE", System.Drawing.Color.Black)
    defs_avant = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    Y0 = -800.0  # loin des objets des autres sessions (m)
    ox = 0.0
    poses = []
    for nom, var in CAS:
        log("")
        log("=== %s ===" % nom)
        v = dict(defauts)
        v.update(var)
        t0 = time.time()
        v = K.constrain(v)
        pts, z = K.trace(v)
        r = K._reglages(v)
        disp = v["modules"]
        for i, tr in enumerate(disp["troncons"]):
            a, b = C.libre(pts, r["prof"], r["angle"])[i]
            dep = C.depassement(tr, b - a)
            log("tronçon %d (libre %.2f m%s) : %s" % (i + 1, b - a, ", DÉPASSE de %.2f" % dep if dep > 1e-6 else "",
                                                     [(m["type"], m["l"]) for m in tr]))
        log("coins :", [c.get("type") for c in disp["coins"]])
        geo = K.build(v)
        log("build : %d éléments en %.1f s" % (len(geo), time.time() - t0))
        refs, plans, cred, autres = [], [], [], []
        for g, col, k in geo:
            if isinstance(g, rg.InstanceReferenceGeometry):
                d, b = boite_ref(g)
                refs.append((d.Name if d else "?", b, len(d.GetObjects()) if d else 0))
            elif isinstance(g, rg.Brep):
                if not g.IsValid or not g.IsSolid:
                    log("  SOLIDE %s" % ("invalide" if not g.IsValid else "ouvert"))
                (plans if tuple(col) == tuple(K.COUL_PLAN) else cred if tuple(col) == tuple(K.COUL_CREDENCE) else autres).append(g)
        # éléments vides ou sans boîte
        for n, b, cnt in refs:
            if cnt == 0 or not b.IsValid:
                log("  ÉLÉMENT VIDE :", court(n))
        # liste
        for n, b, cnt in refs:
            if b.IsValid:
                c = ((b.Min.X + b.Max.X) / 2, (b.Min.Y + b.Max.Y) / 2)
                log("  %-40s %3d obj  %s -> %s  côté pièce %+.2f" % (court(n), cnt, r2(b.Min), r2(b.Max), cote_piece(pts, c)))
                if cote_piece(pts, c) < 0:
                    log("  DU MAUVAIS CÔTÉ :", court(n))
                if b.Min.Z < z - 0.01:
                    log("  ENTERRÉ :", court(n), "%.3f" % b.Min.Z)
        # chevauchements entre éléments (évier et plaques dans le plan : attendus sur leur meuble)
        dans_plan = ("evier", "cuisson", "evier")
        for i in range(len(refs)):
            for j in range(i + 1, len(refs)):
                (na, ba, _), (nb, bb_, _) = refs[i], refs[j]
                if not (ba.IsValid and bb_.IsValid):
                    continue
                if any(w in (na + nb).lower() for w in ("evier", "évier", "cuisson")):
                    continue
                o = chevauche(ba, bb_)
                if o:
                    log("  CHEVAUCHEMENT %s / %s : %.2f x %.2f x %.2f" % (court(na), court(nb), o[0], o[1], o[2]))
        # plan de travail : morceaux, recouvrements, dessus des meubles bas
        log("  plan de travail : %d morceau(x)" % len(plans), [r2(p.GetBoundingBox(True).Min) + r2(p.GetBoundingBox(True).Max) for p in plans])
        for i in range(len(plans)):
            for j in range(i + 1, len(plans)):
                x = rg.Brep.CreateBooleanIntersection(plans[i], plans[j], 0.001)
                if x and sum(abs(y.GetVolume()) for y in x) > 1e-6:
                    log("  PLAN DE TRAVAIL EN DOUBLE (morceaux %d et %d)" % (i, j))
        aire = 0.0
        for p in plans:
            amp = rg.AreaMassProperties.Compute(p)
            aire += (amp.Area if amp else 0.0)
        log("  plan de travail : surface totale des solides %.2f m2" % aire)
        dessous = z + r["H"]
        for n, b, _ in refs:
            if b.IsValid and b.Min.Z < dessous - 0.1 and b.Max.Z > dessous + 0.005 and b.Max.Z < dessous + 0.3 \
                    and not any(w in n.lower() for w in ("evier", "évier", "cuisson", "colonne", "lave", "frigo")):
                log("  TRAVERSE LE PLAN : %s (haut %.3f, dessous du plan %.3f)" % (court(n), b.Max.Z, dessous))
        log("  crédence : %d morceau(x)" % len(cred), [r2(p.GetBoundingBox(True).Min) + r2(p.GetBoundingBox(True).Max) for p in cred])
        # pose dans le document
        idx, name = core.ensure_definition(doc, sp, v)
        a = rdo.ObjectAttributes()
        core._tag(a, sp, v)
        a.LayerIndex = li
        oid = doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(ox * kdoc, Y0 * kdoc, 0), a)
        bb = doc.Objects.FindId(oid).Geometry.GetBoundingBox(True)
        n0 = C.droite(C.segments(pts)[0][3])
        poses.append((nom, oid, bb, n0))
        ox += 12.0
    doc.Views.Redraw()

    # captures
    view = doc.Views.Find("Perspective", False) or doc.Views.ActiveView
    vp = view.ActiveViewport
    mode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
    if mode is not None:
        vp.DisplayMode = mode
    for nom, oid, bb, n0 in poses:
        c = bb.Center
        dx, dy, dz = bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y, bb.Max.Z - bb.Min.Z
        r_ = max(dx, dy, dz, 1.0)
        # n0 : côté pièce du premier tronçon (en unités du document, même sens)
        angles = {
            "face": (c.X + n0[0] * 2.2 * r_ + 0.3 * r_, c.Y + n0[1] * 2.2 * r_ - 0.2 * r_, c.Z + 0.6 * r_),
            "dessus": (c.X + 0.01, c.Y - 0.01, c.Z + 3.0 * r_),
            "dos_bas": (c.X - n0[0] * 2.2 * r_ - 0.4 * r_, c.Y - n0[1] * 2.2 * r_ + 0.3 * r_, c.Z - 0.15 * r_),
        }
        for an, p in angles.items():
            vp.SetCameraLocations(c, rg.Point3d(*p))
            vp.ZoomBoundingBox(bb)
            view.Redraw()
            cap = Rhino.Display.ViewCapture()
            cap.Width, cap.Height = 1400, 900
            bmp = cap.CaptureToBitmap(view)
            f = os.path.join(CAPTURES, "%s_%s.png" % (nom, an))
            if bmp is not None:
                bmp.Save(f)
                log("capture", f)
    nouv = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in defs_avant]
    log("définitions créées :", len(nouv))
    with open(os.path.join(RACINE, "cache", "revue_cuisine_defs.json"), "w") as f:
        json.dump(nouv, f)
    log("")
    log("OK")
except Exception:
    log(traceback.format_exc())
