# -*- coding: utf-8 -*-
"""Ce que partagent les revues de l'outil Pieds dans Rhino (rhino_revue_pieds_cadre.py, rhino_revue_tables.py,
rhino_montrer_tables.py) : chemins, journal, relevé de ce qui est créé et nettoyage par identifiants.

    import revue_commun
    revue_commun.ouvrir("journal.txt", "nom du calque")     # remet tout à zéro : Rhino garde les modules d'un script à l'autre
    revue_commun.passer(principal)                          # joue la revue, puis nettoie

Python 3 et IronPython 2.7 ; ne se lance pas seul."""
from __future__ import division, print_function, absolute_import
import io, os, sys, traceback
RACINE = os.environ.get("CURIOSITY_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.environ.get("CURIOSITY_SORTIE") or os.path.join(os.path.dirname(os.path.dirname(RACINE)), "travail", "revue", "pieds-corniches")
MOTEUR = "ipy" if sys.platform == "cli" else "py3"
ETAT = {"journal": None, "calque": None}
_lignes = []
# ce que la revue a créé, et rien d'autre : identifiants d'objets, de définitions de bloc, calque
CREES = {}


def module_du_code(nom):
    """Vrai pour un module du dossier rhino/ que la revue recharge."""
    return nom.startswith("gdl") or nom in ("pieds_plan", "assises_plan", "outils_habillage")


def ouvrir(journal, calque):
    """Journal et relevé neufs, code de cette branche en tête des chemins, modules relus sur le disque."""
    for d in (os.path.join(RACINE, "rhino"), RACINE):
        if d in sys.path:
            sys.path.remove(d)
        sys.path.insert(0, d)
    for nom in [n for n in sys.modules if module_du_code(n)]:
        del sys.modules[nom]
    if not os.path.isdir(SORTIE):
        os.makedirs(SORTIE)
    ETAT.update(journal=os.path.join(SORTIE, journal), calque=calque)
    del _lignes[:]
    CREES.clear()
    CREES.update(objets=[], defs=[], calque=None, defs_avant=None)


def dire(txt):
    _lignes.append(txt)
    with io.open(ETAT["journal"], "w", encoding="utf-8") as f:
        f.write(u"\n".join(_lignes) + u"\n")


def vivants(doc):
    import Rhino.DocObjects as rdo
    s = rdo.ObjectEnumeratorSettings()
    s.DeletedObjects = False
    s.HiddenObjects = True
    s.LockedObjects = True
    s.IncludeLights = True
    s.IncludeGrips = False
    return len(list(doc.Objects.GetObjectList(s)))


def nettoyer():
    """Retire les objets, blocs et calque notés à la création, et eux seuls."""
    import scriptcontext as sc
    doc = sc.doc
    for oid in reversed(CREES["objets"]):
        o = doc.Objects.FindId(oid)
        if o is not None:
            doc.Objects.Delete(o, True)
    restes = []
    for _passe in range(6):
        for did in list(CREES["defs"]):
            d = doc.InstanceDefinitions.FindId(did)
            if d is None or d.IsDeleted:
                CREES["defs"].remove(did)
            elif not d.InUse(0) and doc.InstanceDefinitions.Delete(d.Index, True, True):
                CREES["defs"].remove(did)
    for did in CREES["defs"]:
        d = doc.InstanceDefinitions.FindId(did)
        restes.append(d.Name if d is not None else str(did))
    avant = CREES.get("mats_avant")          # matières créées par la revue
    if avant is not None and not restes:    # tous les blocs de la revue sont partis : plus rien ne les emploie
        for m in [m for m in doc.Materials if m is not None and not m.IsDeleted and m.Id not in avant and (m.Name or "").startswith("Curiosity - ")]:
            doc.Materials.DeleteAt(m.Index)
    if CREES["calque"] is not None:
        try:
            lay = doc.Layers.FindId(CREES["calque"])
            if lay is not None and not doc.Objects.FindByLayer(lay):
                doc.Layers.Delete(lay.Index, True)
        except Exception:
            dire(u"Calque « %s » non retiré : %s" % (ETAT["calque"], traceback.format_exc().splitlines()[-1]))
    dire(u"Nettoyage : %s objets vivants avant, %d maintenant ; blocs restants : %s" % (
        CREES.get("avant"), vivants(doc), restes))
    if "vue" in CREES:
        va = doc.Views.ActiveView
        apres = (doc.RuntimeSerialNumber, va.ActiveViewport.Name, va.ActiveViewport.CameraLocation,
                 va.ActiveViewport.CameraTarget)
        meme = apres[:2] == CREES["vue"][:2] and apres[2].DistanceTo(CREES["vue"][2]) < 1e-6 \
            and apres[3].DistanceTo(CREES["vue"][3]) < 1e-6
        dire(u"Document, vue active (%s) et cadrage : %s" % (apres[1], u"inchangés" if meme else u"MODIFIÉS"))
    doc.Views.Redraw()


def passer(principal):
    """Joue la revue puis nettoie, sauf si garder.txt est dans le dossier de sortie ; une erreur va dans le journal."""
    try:
        principal()
    except Exception:
        dire(u"ERREUR générale\n%s" % traceback.format_exc())
    try:
        if not os.path.exists(os.path.join(SORTIE, "garder.txt")):
            nettoyer()
    except Exception:
        dire(u"ERREUR nettoyage\n%s" % traceback.format_exc())
    dire(u"FIN")
