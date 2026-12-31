#! python 3
# -*- coding: utf-8 -*-
"""Liste « Éléments à disposer » dans la vraie fenêtre d'options (Rhino 9, Mac) : familles repliées et dépliées par un vrai clic, blanc laissé par
les lignes cachées, « tout / rien », « Tout replier », filtre, temps d'ouverture. La fenêtre se ferme seule en quelques secondes ; rien n'est posé.
Les clics sont des événements envoyés à la seule fenêtre, la souris ne bouge pas ; les images sont dessinées par la fenêtre, pas prises à l'écran.

Lancer : _-RunPythonScript "<branche>/tools/rhino_essai_coches.py", dans un document vide. Résultat : travail/revue/coches/."""
from __future__ import division, print_function, absolute_import
import io, os, sys, time, traceback
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (os.path.join(RACINE, "rhino"), RACINE):
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
NOMS = set(f[:-3] for f in os.listdir(os.path.join(RACINE, "rhino")) if f.endswith(".py")) | set(["gdl"])
for n in list(sys.modules):
    if n.split(".")[0] in NOMS:
        del sys.modules[n]
import Rhino
import scriptcontext as sc
import System
import Eto.Forms as ef
import Eto.Drawing as ed
import gdl_core as core
import gdl_disposer as GD
import gdl_garde
import gdl_habillage
SORTIE = os.path.join(RACINE, "travail", "revue", "coches")
if not os.path.isdir(SORTIE):
    os.makedirs(SORTIE)
journal = []


def dire(t):
    print(t)
    journal.append(t)


def vue_native(w):
    return w.ControlObject.ContentView


def image(w, nom):
    import AppKit
    v = vue_native(w)
    rep = v.BitmapImageRepForCachingDisplayInRect(v.Bounds)
    v.CacheDisplay(v.Bounds, rep)
    rep.RepresentationUsingTypeProperties(AppKit.NSBitmapImageFileType.Png).Save(os.path.join(SORTIE, nom + ".png"), True)


def clic(w, c):
    """Un clic gauche au début du contrôle, par la file d'événements de la fenêtre."""
    import AppKit
    import CoreGraphics
    n = w.ControlObject
    p = c.PointToScreen(ed.PointF(8, c.Height / 2.0))
    h, f = AppKit.NSScreen.Screens[0].Frame.Height.Value, n.Frame
    q = CoreGraphics.CGPoint(p.X - f.X.Value, h - p.Y - f.Y.Value)
    for t in (AppKit.NSEventType.LeftMouseDown, AppKit.NSEventType.LeftMouseUp):
        n.SendEvent(AppKit.NSEvent.MouseEvent(t, q, AppKit.NSEventModifierMask(0), 0.0, n.WindowNumber, None, System.IntPtr(0), System.IntPtr(1), 1.0))


def essai():
    s = GD.spec("vegetation")
    v = dict(core.defaults_of(s["tabs"], s["general"]), emprise=[[0, 0, 0], [12, 0, 0], [12, 9, 0], [0, 9, 0]], trous=[])
    doc = sc.doc
    t = time.time()
    repere = gdl_garde.marque()
    w = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], v, core.unit_factor(doc), core.unit_label(doc), s["constrain"], s["build"], None,
                           gdl_habillage.pour(s))
    dire(u"ouverture %.2f s" % (time.time() - t))
    L = next(c for c in w.ctrl.values() if type(c).__name__ == "ListeCoches" or hasattr(c, "entetes"))
    pile = L.entetes[0][1].Parent
    while not isinstance(pile, ef.StackLayout):
        pile = pile.Parent
    fam = {}
    for x in L.lignes:
        fam.setdefault(x[0], []).append((x[5], x[1]))
    import gdl_coches
    listes = [(u"la liste", gdl_coches)]
    avant = os.environ.get("CURIOSITY_COCHES_AVANT")          # une version d'avant de gdl_coches.py, à comparer
    if avant:
        import types
        m0 = types.ModuleType("gdl_coches_avant")
        with io.open(avant, encoding="utf-8") as f:
            exec(compile(f.read(), avant, "exec"), m0.__dict__)
        listes.append((u"la liste d'avant", m0))
    for tour in (1, 2):
        for lab, mod in listes:
            t = time.time()
            mod.ListeCoches().configurer(v.get("coches"), list(fam.items()))
            dire(u"%s, seule : %.2f s" % (lab, time.time() - t))
    dire(u"%d familles, %d éléments, ouvertes : %s" % (len(L.entetes), len(L.lignes), u", ".join(sorted(L.ouvertes))))
    tete = lambda i: L.entetes[i][2]
    vues = lambda: len([x for x in L.lignes if x[4].Visible])

    def etat(quoi):
        tetes = [e for e in L.entetes if e[1].Visible]
        ecarts = [b[1].Location.Y - a[1].Location.Y - a[1].Height for a, b in zip(tetes, tetes[1:])]
        dire(u"%s : %d lignes visibles, pile %d px, blancs entre titres %s ; « %s »" % (quoi, vues(), pile.Height, ecarts, L.tous.Text))
    n0 = [0]

    def etape_clic():
        n0[0] = vues()
        clic(w, tete(1))

    def apres_clic():
        dire(u"clic sur « %s » : %d -> %d lignes visibles" % (tete(1).Text, n0[0], vues()))
        etat(u"une famille cliquée")
        image(w, "2_une_ouverte")
        n0[0] = vues()
        clic(w, tete(1))

    def referme():
        dire(u"second clic : %d -> %d lignes visibles" % (n0[0], vues()))
        L._basculer(L.entetes[2][0])

    def tout_rien():
        etat(u"« tout » sur « %s »" % tete(2).Text)
        L._basculer(L.entetes[2][0])

    def filtre():
        L.filtre.Text = u"oliv"

    def filtre_vu():
        etat(u"filtre « oliv »")
        image(w, "3_filtre")
        L.filtre.Text = u""

    def ouvrir_tout():
        L.ouvertes = set()
        t1 = time.time()
        L._plier_tout(None, None)
        dire(u"tout déplier : %.2f s" % (time.time() - t1))

    def tout_vu():
        etat(u"tout déplié")
        t1 = time.time()
        L._plier_tout(None, None)
        dire(u"tout replier : %.2f s" % (time.time() - t1))

    def page():
        for i in range(len(w.pages)):
            if L.Parent is None or not L.Visible or L.Width <= 1:
                w._ouvrir(i)
        etat(u"au départ")
        image(w, "0_depart")
        if L.ouvertes:
            L._plier_tout(None, None)

    def replie():
        etat(u"tout replié")
        image(w, "1_repliees")
    etapes = [page, replie, etape_clic, apres_clic, referme, tout_rien, filtre, filtre_vu, ouvrir_tout, tout_vu, lambda: w.Close(False)]
    m = ef.UITimer()
    m.Interval = 0.5

    def pas(sender, e):
        try:
            etapes.pop(0)()
        except Exception:
            dire(traceback.format_exc()[-900:])
            if not etapes:
                w.Close(False)
    m.Elapsed += gdl_garde.protege(pas, muet=True)
    m.Start()
    try:
        w.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
    finally:
        m.Stop()
        w.timer.Stop()
        gdl_garde.liberer(repere, w, w.timer, m)
        m.Dispose()


try:
    essai()
except Exception:
    dire(traceback.format_exc())
finally:
    with io.open(os.path.join(SORTIE, "journal.txt"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(journal) + u"\nFIN\n")
