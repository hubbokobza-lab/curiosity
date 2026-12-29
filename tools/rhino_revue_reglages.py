# -*- coding: utf-8 -*-
u"""Revue des « Réglages avancés » dans les vraies fenêtres d'options (Rhino 8 ou 9). Ne pose rien et ne touche pas au document.
  1. Fabrique la fenêtre de chaque outil, sans aperçu ni affichage : groupes repliables dépliés, hauteur de la fenêtre comparée
     à celle de l'écran (tout déplié, la fenêtre peut devenir plus haute que lui).
  2. Montre quelques fenêtres, onglet par onglet, puis les ferme seules : c'est le moment de regarder ou de capturer.
     Sans affichage : sc.sticky["curiosity_reglages"] = {"montrer": []} ; plus lent : {"duree": 6}.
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

R = sc.sticky.get("curiosity_reglages") or {}
MONTRER = R.get("montrer", ["BANQUETTE:Brasserie", "MUR-RIDEAU:Mur-rideau", "MAIN:GDL_Escalier|droit", "GARDE-CORPS:Panneaux"])
DUREE = float(R.get("duree", 3.0))      # secondes par onglet
lignes, fautes = [], []


def commande():
    f = os.path.join(RHINO, "gdl.py")
    with io.open(f, encoding="utf-8") as s:
        source = s.read().rstrip()
    ns = {"__name__": "__main__", "__file__": f}
    exec(compile(source[:-len("main()")].replace("coding: utf-8", ""), f, "exec"), ns)
    return ns


def replis(c):
    return [x for x in c.Children if isinstance(x, ef.Expander)]


def fenetre(core, s, doc):
    return core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], core.defaults_of(s["tabs"], s["general"]),
                              core.unit_factor(doc), core.unit_label(doc), s.get("constrain"))


def montrer(core, garde, s, doc):
    """Ouvre la fenêtre, passe d'un onglet à l'autre et relève l'état affiché de chaque repli, puis ferme."""
    w = fenetre(core, s, doc)
    tc = next((x for x in w.Children if isinstance(x, ef.TabControl)), None)
    n = [0]

    def releve():
        page = tc.Pages[n[0]] if tc is not None else w
        etats = [(bool(x.Expanded), x.Height, x.Content.Height) for x in replis(page)]
        lignes.append(u"  %s : replis (déplié, hauteur, hauteur du contenu) %s ; fenêtre %d x %d" % (
            page.Text if tc is not None else u"en-tête", etats, w.Width, w.Height))
        for ouvert, h, hc in etats:
            if not ouvert or h <= hc * 0.9 or hc <= 0:
                fautes.append(u"%s, %s : repli fermé ou contenu invisible" % (s["dialog_title"], page.Text if tc is not None else ""))

    def tic(sender, e):
        try:
            releve()
            n[0] += 1
            if tc is not None and n[0] < tc.Pages.Count:
                tc.SelectedIndex = n[0]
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
        m.Dispose()
        w.timer.Stop()
        w.Dispose()     # une fenêtre non libérée reste en mémoire dans Rhino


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
            w = fenetre(core, s, doc)
            ouvertes.append(w)
            attendus = sum(1 for _t, ps in [("", s["general"])] + list(s["tabs"]) if core.groupes(ps)[1])
            r = replis(w)
            h = w.Content.GetPreferredSize(ed.SizeF(10000, 10000)).Height + 24
            lignes.append(u"%s : %d repli(s), %d de haut%s" % (choix, len(r), h, u"  PLUS HAUT QUE L'ÉCRAN" if h > ecran else u""))
            if len(r) != attendus or not all(x.Expanded for x in r):
                fautes.append(u"%s : %d replis, %d attendus, dépliés %s" % (choix, len(r), attendus, [bool(x.Expanded) for x in r]))
        except Exception:
            fautes.append(u"%s : %s" % (choix, traceback.format_exc()))
        finally:
            while ouvertes:
                w = ouvertes.pop()
                w.timer.Stop()
                w.Dispose()
    for debut in MONTRER:
        choix, s = next(((c, s) for c, s in fiches if c.startswith(debut)), (None, None))
        if s is None:
            fautes.append(u"%s : pas dans le sélecteur" % debut)
            continue
        lignes.append(u"Montré : %s" % choix)
        montrer(core, G["gdl_garde"], s, doc)


try:
    revue()
except Exception:
    fautes.append(traceback.format_exc())
with io.open(os.path.join(RACINE, "reglages.txt"), "w", encoding="utf-8") as f:
    f.write(u"\n".join(lignes + [u"%d faute(s)" % len(fautes)] + [u"%s" % x for x in fautes]))
print("reglages.txt : %d faute(s)" % len(fautes))
