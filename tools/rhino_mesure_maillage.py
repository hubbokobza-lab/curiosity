#! python 3
# -*- coding: utf-8 -*-
"""Mesure du remplissage des maillages de végétaux dans Rhino (voie en bloc et voie sommet par sommet).

À lancer par _-RunPythonScript (aucune fenêtre). Trois parties :
1. diagnostic de la voie en bloc, étape par étape, sur le chêne et le palmier (rien n'est posé) ;
2. temps des deux voies, en mémoire, sur toutes les essences au niveau complet ;
3. une plantation réaliste posée deux fois (voie en bloc, puis voie lente), sur un calque à soi, loin
   de l'origine, retirée à la fin.
Journal dans travail/revue/vegetation/mesure_maillage_<moteur>.txt."""
from __future__ import division, print_function, absolute_import
import sys, os, time, io, traceback
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(RACINE, "rhino"), RACINE):
    if d in sys.path:
        sys.path.remove(d)
    sys.path.insert(0, d)
for nom in list(sys.modules):
    if nom.startswith("gdl"):
        del sys.modules[nom]
SORTIE = os.path.join(RACINE, "travail", "revue", "vegetation")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
X0, Y0 = -4000.0, -8000.0


def ecrire(nom, texte):
    with io.open(os.path.join(SORTIE, nom), "w", encoding="utf-8") as f:
        f.write(texte if isinstance(texte, type(u"")) else texte.decode("utf-8"))


def mesure():
    import Rhino
    import Rhino.Geometry as rg
    import Rhino.DocObjects as rdo
    import scriptcontext as sc
    import gdl_core as core
    import gdl_vegetation_formes as V
    import gdl_vegetation as G

    doc = sc.doc
    k = core.unit_factor(doc)
    journal = []

    def dire(t):
        print(t)
        journal.append(t)
    dire(u"Mesure du remplissage des maillages (%s, Python %s, Rhino %s), unité %s" % (
        MOTEUR, sys.version.split()[0], Rhino.RhinoApp.Version, core.unit_label(doc)))

    def lent(sommets, faces):
        me = rg.Mesh()
        for p in sommets:
            me.Vertices.Add(p[0] * k, p[1] * k, p[2] * k)
        for f in faces:
            if len(f) == 3:
                me.Faces.AddFace(f[0], f[1], f[2])
            else:
                me.Faces.AddFace(f[0], f[1], f[2], f[3])
        me.Normals.ComputeNormals()
        me.Compact()
        return me

    # ---- 1. diagnostic de la voie en bloc
    for cle in ("chene", "palmier"):
        m = V.generer(cle, "complet", 1, 0, 1.0, 1.0, "ete")
        for matiere in m.ordre:
            sommets, faces = m.parts[matiere]
            try:
                me = G._mesh_en_bloc(sommets, faces, k)
                ref = lent(sommets, faces)
                dire(u"%s / %s : en bloc OK, %d sommets, %d faces (lent : %d, %d) ; valide %s ; boîtes égales %s" % (
                    cle, matiere, me.Vertices.Count, me.Faces.Count, ref.Vertices.Count, ref.Faces.Count, me.IsValid,
                    me.GetBoundingBox(True).Max.DistanceTo(ref.GetBoundingBox(True).Max) < 1e-3 * k))
            except Exception:
                dire(u"%s / %s : ÉCHEC de la voie en bloc (%d sommets, %d faces)\n%s" % (
                    cle, matiere, len(sommets), len(faces), traceback.format_exc()))
    dire(u"Après le diagnostic : voie en bloc %s" % (u"active" if G._RAPIDE[0] else u"coupée"))

    # ---- 2. temps en mémoire, toutes les essences au niveau complet, 4 variantes
    t_gen = t_bloc = t_lent = 0.0
    n_faces = n_mesh = 0
    echecs = 0
    for cle in V.ORDRE:
        for i in range(4):
            t0 = time.time()
            m = V.generer(cle, "complet", 1, i, 1.0, 1.0, "ete")
            t_gen += time.time() - t0
            for matiere in m.ordre:
                sommets, faces = m.parts[matiere]
                n_faces += len(faces)
                n_mesh += 1
                t0 = time.time()
                try:
                    G._mesh_en_bloc(sommets, faces, k)
                except Exception:
                    echecs += 1
                t_bloc += time.time() - t0
                t0 = time.time()
                lent(sommets, faces)
                t_lent += time.time() - t0
    dire(u"En mémoire, %d essences x 4 variantes au niveau complet : %d maillages, %d faces" % (
        len(V.ORDRE), n_mesh, n_faces))
    dire(u"   calcul des formes (Python pur) : %.2f s" % t_gen)
    dire(u"   remplissage en bloc : %.2f s (%d échecs)" % (t_bloc, echecs))
    dire(u"   remplissage sommet par sommet : %.2f s" % t_lent)
    if t_bloc > 0 and not echecs:
        dire(u"   rapport lent / en bloc : %.1f" % (t_lent / t_bloc))

    # ---- 3. plantation réaliste posée deux fois
    avant_objets = set(o.Id for o in doc.Objects)
    avant_defs = set(d.Id for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted)
    calque = rdo.Layer()
    calque.Name = "mesure vegetation"
    ic = doc.Layers.Add(calque)
    if ic < 0:
        ic = doc.Layers.FindByFullPath("mesure vegetation", -1)
    attr = rdo.ObjectAttributes()
    attr.LayerIndex = ic

    def P3(x, y):
        return rg.Point3d((X0 + x) * k, (Y0 + y) * k, 0.0)

    def nettoyer():
        for o in list(doc.Objects):
            if o.Id not in avant_objets:
                doc.Objects.Delete(o, True)
        for _passe in range(6):
            for d in list(doc.InstanceDefinitions):
                if d is not None and not d.IsDeleted and d.Id not in avant_defs and not d.InUse(0):
                    doc.InstanceDefinitions.Delete(d.Index, True, True)

    def planter(rapide, graine):
        G._RAPIDE[0] = rapide
        G.STATS.clear()
        poly = rg.Polyline([P3(0, 0), P3(80, 0), P3(80, 50), P3(0, 50), P3(0, 0)])
        cid = doc.Objects.AddCurve(poly.ToPolylineCurve(), attr)
        spec = G.spec("chene")
        values = core.defaults_of(spec["tabs"], spec["general"])
        # graine différente à chaque passe : les blocs de variantes sont refaits, pas repris
        values.update({"detail": "complet", "densite": 1.5, "distance": 5.0, "graine": graine,
                       "espece_b": "bouleau", "part_b": 30, "espece_c": "amelanchier", "part_c": 20})
        supports, _refus = G.lire_supports(doc, [cid])
        o = G._origine(supports)
        values["supports"] = G._deplacer(supports, o)
        values = spec["constrain"](values)
        t0 = time.time()
        idx, _defname, bilan = G.definition(doc, spec, values)
        a = attr.Duplicate()
        core._tag(a, spec, values)
        doc.Objects.AddInstanceObject(idx, rg.Transform.Translation(o[0] * k, o[1] * k, o[2] * k), a)
        dt = time.time() - t0
        etat = u"active" if G._RAPIDE[0] else u"coupée"
        dire(u"Plantation %s : %d sujets, %d essences, %d blocs de variantes, %d faces au plus par bloc, %.2f s "
             u"(voie en bloc %s à la fin)" % (u"en bloc" if rapide else u"sommet par sommet", bilan["sujets"],
                                              bilan["essences"], bilan["blocs"], bilan["faces_bloc"], dt, etat))
        nettoyer()
        return dt

    erreur = None
    try:
        a_ = planter(True, 11)
        b_ = planter(False, 12)
        c_ = planter(True, 13)
        d_ = planter(False, 14)
        dire(u"Plantation, moyenne de deux passes : en bloc %.2f s, sommet par sommet %.2f s" % (
            0.5 * (a_ + c_), 0.5 * (b_ + d_)))
    except Exception:
        erreur = traceback.format_exc()
        dire(erreur)
    G._RAPIDE[0] = True
    nettoyer()
    try:
        doc.Layers.Delete(ic, True)
    except Exception as ex:
        dire(u"calque non supprimé : %s" % ex)
    restes = [d.Name for d in doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in avant_defs]
    dire(u"Nettoyage : %d objets avant, %d maintenant ; blocs restants : %s" % (
        len(avant_objets), len([o for o in doc.Objects]), restes))
    doc.Views.Redraw()
    ecrire("mesure_maillage_%s.txt" % MOTEUR, u"\n".join(journal) + u"\n")
    if erreur:
        ecrire("erreur_mesure.txt", erreur)


try:
    if os.path.exists(os.path.join(SORTIE, "erreur_mesure.txt")):
        os.remove(os.path.join(SORTIE, "erreur_mesure.txt"))
    mesure()
except Exception:
    ecrire("erreur_mesure.txt", traceback.format_exc())
    print(traceback.format_exc())
