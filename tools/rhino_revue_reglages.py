# -*- coding: utf-8 -*-
u"""Revue des vraies fenêtres d'options (Rhino 8 ou 9). Ne pose aucun objet ; les définitions de bloc que des outils créent en route
sont retirées par identifiant. Travaille dans scriptcontext.doc : un document neuf si on veut ne rien risquer.
  1. Fabrique la fenêtre de chaque outil, sans aperçu ni affichage : chaque onglet s'ouvre, hauteur comparée à celle de l'écran.
  2. Montre quelques fenêtres, onglet par onglet, relève ce qui déborde ou n'a pas de taille, puis les ferme seules : c'est le
     moment de regarder ou de capturer.
     Sans affichage : sc.sticky["curiosity_reglages"] = {"montrer": []} ; plus lent : {"duree": 6}.
Le contenu est contrôlé hors de Rhino par tools/test_fenetres.py ; ici, ce que seul Rhino peut dire : tailles et aspect.
Rapport : reglages.txt à côté du paquet. Lancer : _-RunPythonScript ".../tools/rhino_revue_reglages.py" """
from __future__ import print_function
import io
import os
import sys
import traceback

RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RHINO = os.path.join(RACINE, "rhino")
for _p in (RHINO, RACINE):
    while _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

import Rhino
import scriptcontext as sc
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_habillage

R = sc.sticky.get("curiosity_reglages") or {}
MONTRER = R.get("montrer", ["GARDE-CORPS:Barreaux", "MAIN:GDL_Escalier|quart_balance", "PIEDS:", "MOULURE:", "MUR-RIDEAU:Mur-rideau", "BANQUETTE:Brasserie", "CUISINE:", "CADRE:"])
DUREE = float(R.get("duree", 3.0))      # secondes par onglet
lignes, fautes = [], []


def commande():
    f = os.path.join(RHINO, "gdl.py")
    with io.open(f, encoding="utf-8") as s:
        source = s.read().rstrip()
    ns = {"__name__": "__main__", "__file__": f}
    import gdl_document
    doc = sc.doc
    gdl_document.actif = lambda: doc      # gdl.py remettrait le document actif, qui n'est pas forcément celui de la revue
    exec(compile(source[:-len("main()")].replace("coding: utf-8", ""), f, "exec"), ns)
    return ns


def replis(c):
    return [x for x in c.Children if isinstance(x, ef.Expander)]


def fenetre(core, s, doc):
    return core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], core.defaults_of(s["tabs"], s["general"]),
                              core.unit_factor(doc), core.unit_label(doc), s.get("constrain"), habillage=gdl_habillage.pour(s))


def montrer(core, garde, s, doc):
    """Ouvre la fenêtre, passe d'un onglet à l'autre, relève les tailles affichées, puis ferme."""
    repere = garde.marque()
    w = fenetre(core, s, doc)
    n = [0]

    def releve():
        titre, _ic, page, noms, _vide = w.pages[n[0]]
        lignes.append(u"  %s : page %d x %d dans une zone %d x %d ; fenêtre %d x %d" % (
            titre or u"(sans onglet)", page.Width, page.Height, w.zone.Width, w.zone.Height, w.Width, w.Height))
        voulu = page.GetPreferredSize(ed.SizeF(w.zone.Content.Width, 10000)).Width
        if voulu > w.zone.Content.Width + 1:
            fautes.append(u"%s, %s : contenu coupé, %d pour %d" % (s["dialog_title"], titre, voulu, w.zone.Content.Width))
        if page.Width > w.zone.Width:
            fautes.append(u"%s, %s : plus large que la fenêtre" % (s["dialog_title"], titre))
        for nom in noms:
            c, r = w.ctrl.get(nom), w.rangs.get(nom)
            if c is not None and c.Visible and r.Visible and (c.Width <= 0 or c.Height <= 0):
                fautes.append(u"%s, %s : %s sans taille" % (s["dialog_title"], titre, nom))
        for i, p in enumerate(w.pages):
            if bool(p[2].Visible) != (i == n[0]):
                fautes.append(u"%s : onglets %s et %s montrés ensemble" % (s["dialog_title"], titre, p[0]))

    def tic(sender, e):
        try:
            releve()
            n[0] += 1
            if n[0] < len(w.pages):
                w._ouvrir(n[0])
            else:
                w.Close(False)
        except Exception:
            fautes.append(traceback.format_exc())
            w.Close(False)
    m = ef.UITimer()
    m.Interval = DUREE
    m.Elapsed += garde.protege(tic, muet=True)
    m.Start()
    try:
        w.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
    finally:
        m.Stop()
        w.timer.Stop()
        garde.liberer(repere, w, w.timer, m)      # jamais w.Dispose() : une fenêtre cachée de plus à chaque fois (Mac)
        m.Dispose()


def revue():
    doc = sc.doc
    G = commande()
    core, MR = G["gdl_core"], G["gdl_mur_rideau"]
    import gdl_dispositions
    ecran = ef.Screen.PrimaryScreen.WorkingArea.Height
    lignes.append(u"Écran : %d de haut" % ecran)
    vides = dict((c, []) for c in ("Panneau", "Cadre", "Porte", "Fenêtre"))
    fiches = []
    for e in G["_entrees"]():
        s = G["_spec_du_choix"](e["choix"])
        fiches.append((e["choix"], s if "tabs" in s else MR.options_spec(vides, None, doc, e["choix"].split(":")[1])))
    fiches += [("DISPOSITIONS:" + t, gdl_dispositions.spec(t)) for t in gdl_dispositions.TYPES]
    vus, ouvertes = set(), []
    for choix, s in fiches:
        try:
            cle = (choix.split(":")[0], tuple((t, len(ps)) for t, ps in s["tabs"]), len(s["general"]))
            if cle in vus:
                continue            # même fenêtre qu'un autre type du même outil
            vus.add(cle)
            repere = G["gdl_garde"].marque()
            w = fenetre(core, s, doc)
            ouvertes.append((w, repere))
            for i in range(len(w.pages)):
                w._ouvrir(i)
            r = replis(w)
            h = w.Content.GetPreferredSize(ed.SizeF(10000, 10000)).Height + 24
            lignes.append(u"%s : %d onglet(s), %d de haut%s" % (choix, len(w.pages), h, u"  PLUS HAUT QUE L'ÉCRAN" if h > ecran else u""))
            if not all(x.Expanded for x in r):
                fautes.append(u"%s : « Réglages avancés » replié à l'ouverture" % choix)
        except Exception:
            fautes.append(u"%s : %s" % (choix, traceback.format_exc()))
        finally:
            while ouvertes:
                w, repere = ouvertes.pop()
                w.timer.Stop()
                G["gdl_garde"].liberer(repere, w, w.timer)
    for debut in MONTRER:
        choix, s = next(((c, s) for c, s in fiches if c.startswith(debut)), (None, None))
        if s is None:
            fautes.append(u"%s : pas dans le sélecteur" % debut)
            continue
        lignes.append(u"Montré : %s" % choix)
        montrer(core, G["gdl_garde"], s, doc)


avant = set(d.Id for d in sc.doc.InstanceDefinitions if d is not None and not d.IsDeleted)
try:
    revue()
except Exception:
    fautes.append(traceback.format_exc())
import gdl_core
for _passage in range(4):       # un bloc contenu dans un autre ne part qu'après lui
    for d in [d for d in sc.doc.InstanceDefinitions if d is not None and not d.IsDeleted and d.Id not in avant]:
        gdl_core.effacer_bloc(sc.doc, d)
with io.open(os.path.join(RACINE, "reglages.txt"), "w", encoding="utf-8") as f:
    f.write(u"\n".join(lignes + [u"%d faute(s)" % len(fautes)] + [u"%s" % x for x in fautes]))
print("reglages.txt : %d faute(s)" % len(fautes))
