# -*- coding: utf-8 -*-
"""La fenêtre du tour, ouverte et manipulée sans Rhino (contrôles factices de faux_eto) : choix de départ, clics dans la liste et le dessin, points tirés,
boutons, réglages repliés, symétrie, nom du bloc.   python3 -B tools/test_tour_fenetre.py [--page fichier.html]   (5 s)"""
import contextlib
import io
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV
import faux_eto as FE

sys.meta_path.insert(0, TV.Remplacant())
FE.installer()
sys.path.insert(0, os.path.join(TV.RACINE, "rhino"))
import gdl_apercu
gdl_apercu.creer = lambda cote=340: Vue(cote)
import gdl_core as core
import gdl_habillage as H
import gdl_tour as G
import tour_edit as E
import tour_plan as T

fautes, faits = [], [0]


class Vue(FE.Panel):
    def __init__(self, cote):
        FE.Panel.__init__(self)
        self.Size = FE.Size(cote, cote)

    def souligner(self, noms):
        pass

    def set_geometry(self, g):
        pass

    def page(self):
        return '<div class="vue" style="%s">aperçu en volume</div>' % self.boite()


class Souris(object):
    def __init__(self, x, y, d=0):
        self.Location = type("P", (), {"X": float(x), "Y": float(y)})()
        self.Delta = type("D", (), {"Height": d})()
        self.Handled = False


def dit(ok, quoi):
    faits[0] += 1
    if not ok:
        fautes.append(quoi)
        print("  FAUTE   " + quoi)


def ouvrir(depart=None, k=100.0, **vals):
    s = G.spec(depart)
    v = dict(core.defaults_of(s["tabs"], s["general"]), **vals)
    f = io.StringIO()
    with contextlib.redirect_stdout(f):
        d = core.OptionsDialog(s["dialog_title"], s["general"], s["tabs"], v, k, "cm", s["constrain"], lambda v: [], None, H.pour(s))
    d.sortie = f
    return d


def faire(d, f, *a):
    """Un geste, puis le recalcul que la minuterie de la fenêtre lancerait."""
    with contextlib.redirect_stdout(d.sortie):
        r = f(*a)
        d._refresh(None, None)
    return r


def regler(d, nom, v):
    c = d.ctrl[nom]
    p = dict((q.name, q) for q in d._params())[nom]
    def f():
        if hasattr(c, "prendre"):
            c.prendre(c.famille(v))
        elif p.kind == "choice":
            c.SelectedIndex = [o[0] for o in p.options].index(v)
        elif p.kind == "bool":
            c.Checked = v
        elif p.kind == "string":
            c.Text = v
        else:
            c.Value = v * (d.k if p.kind == "length" else 1)
        d._changed(nom)
    faire(d, f)


A = lambda d: d.ctrl["pile"]
types = lambda d: [e["t"] for e in d.values["pile"]["es"]]


def clic(d, x, y):
    faire(d, A(d)._bas, None, Souris(x, y))
    faire(d, A(d)._lache, None, Souris(x, y))


def bouton(d, cle):
    x, y, l, h = A(d)._case([b[0] for b in O_BOUTONS].index(cle))
    clic(d, x + l / 2, y + h / 2)


import gdl_tour_options
O_BOUTONS = gdl_tour_options.BOUTONS

print("== On choisit d'abord")
d = ouvrir()
dit(d.values["usage"] == "revolution" and d.rangs["base"].Visible and not d.rangs["saillie"].Visible, "départ : pièce tournée")
faire(d, d._appliquer, {"usage": "extrusion"}, "usage")
dit(d.values["modele"] == "m_corniche" and not d.rangs["base"].Visible and d.rangs["saillie"].Visible and d.values["bois"] == "peint", "moulure : profil de corniche, saillies au lieu de diamètres")
dit(not [t for t, _n in A(d).types() if t in ("de", "bouton", "pointe")], "moulure : ni dé, ni bouton à ajouter")
regler(d, "saillie", 0.09)
dit(abs(max(max(e["d"], e["d2"]) for e in d.values["pile"]["es"]) - .18) < 1e-6, "saillie de 9 cm")
faire(d, d._appliquer, {"usage": "revolution"}, "usage")
dit(d.values["modele"] == "poire" and d.values["bois"] == "chene", "retour à la pièce tournée")
regler(d, "modele", "m_plinthe")
dit(d.values["usage"] == "extrusion", "un modèle de moulure change le choix de départ")

print("== Liste, dessin et boutons")
d = ouvrir("poire")
n = len(types(d))
a = A(d)
clic(d, 300, a.TETE + 5)
dit(d.values["pile"]["i"] == n - 1 and d.values["e_t"] == "de", "clic sur la première ligne : le haut de la pièce")
f, _x, b = a._echelle()
clic(d, 6, b - f * .3)
dit(d.values["e_t"] == "poire", "clic sur le dessin : la poire")
bouton(d, "repeter")
dit(types(d).count("poire") == 2, "répéter")
bouton(d, "retirer")
dit(len(types(d)) == n, "retirer")
avant = types(d)
bouton(d, "monter")
bouton(d, "descendre")
dit(types(d) == avant, "monter puis descendre")
x, y, l, h = a._case(5)
a._bouge(None, Souris(x + 5, y + 5))
dit(a.ToolTip == O_BOUTONS[5][1], "le nom d'un bouton se lit au survol")
bouton(d, "retourner")
dit(d.values["e_ret"] == 1, "retourner")
faire(d, a._changer, E.ajouter(a.pile, "perle"))
dit("perle" in types(d) and d.values["e_t"] == "perle", "ajouter une perle, choisie aussitôt")
faire(d, a._changer, E.ajouter(a.pile, "bouton"))
bouton(d, "monter")
dit(types(d)[-1] == "bouton", "le bouton reste en haut")

print("== Points tirés")
for modele in ("poire", "m_corniche"):
    d = ouvrir(modele)
    a = A(d)
    for nom, x, y in list(a.points()):
        x, y = [(q[1], q[2]) for q in a.points() if q[0] == nom][0]
        avant = dict(d.values["pile"]["es"][d.values["pile"]["i"]])
        faire(d, a._bas, None, Souris(x, y))
        prise = a.tire
        dx, dy = (0, -20) if nom == "h" else (-3, 0)
        faire(d, a._bouge, None, Souris(x + dx, y + dy))
        faire(d, a._lache, None, Souris(x + dx, y + dy))
        e = d.values["pile"]["es"][d.values["pile"]["i"]]
        champs = [c for c in ("h", "d", "d2") if abs(e[c] - avant[c]) > 1e-6]
        dit(prise in ("h", "d", "d2") and champs == [prise], "%s, point %s : change %s" % (modele, nom, champs))
        dit(abs(d.values["e_" + prise] - e[prise]) < 1e-9, "%s : le champ suit le point" % modele)
clic(d, 2, 2)

print("== Réglages")
d = ouvrir("poire")
H0 = d.values["hauteur"]
regler(d, "hauteur", 1.1)
es = d.values["pile"]["es"]
dit(abs(sum(e["h"] for e in es) - 1.1) < 1e-6 and abs(es[0]["h"] - .16) < 1e-6 and "gardent leur forme" in d.values["message"], "hauteur : le dé garde ses 16 cm")
regler(d, "section", .06)
dit(abs(E.section(d.values["pile"]["es"]) - .06) < 1e-6 and abs(d.values["hauteur"] - 1.1) < 1e-6, "section seule")
regler(d, "base", "ronde")
dit(types(d)[0] == "socle", "base ronde")
regler(d, "tete", "aucune")
dit(d.values["tete"] == "aucune" and types(d)[-1] != "de", "sans tête")
regler(d, "symetrie", True)
dit(d.values["symetrie"] == 1 and E.symetriques(d.values["pile"]["es"]), "symétrie")
clic(d, 300, A(d).TETE + 5)
regler(d, "e_h", .05)
dit(E.symetriques(d.values["pile"]["es"]) and abs(d.values["pile"]["es"][0]["h"] - .05) < 1e-6, "symétrie tenue en réglant le haut")
i = [e["t"] for e in d.values["pile"]["es"]].index("poire")
faire(d, A(d)._changer, dict(A(d).pile, i=i))
dit(not d.rangs["e_pas"].Visible and d.rangs["e_decor"].Visible, "décor : lisse, pas de pas")
regler(d, "e_decor", "torsade")
dit(d.rangs["e_pas"].Visible and d.values["e_dn"] == 3, "torsade : son pas paraît")
regler(d, "nom", "Balustre é")
dit(d.values["nom"] == "Balustre é", "nom accentué")

print("== Votre courbe")
d = ouvrir("poire", modele="courbe", profil=[[.02, 0], [.03, .2], [.02, .7]])
dit(d.values["modele"] == "courbe" and not d.rangs["pile"].Visible and not d.rangs["hauteur"].Visible and d.rangs["bois"].Visible, "les éléments sont repliés")
dit(ouvrir("poire", modele="courbe").values["modele"] == "poire", "sans courbe : le premier modèle")
for d_ in (ouvrir("poire", k=1000.0), ouvrir("m_cimaise", k=1.0)):
    faire(d_, d_._refresh, None, None)
    v = dict(d_.values)
    faire(d_, d_._refresh, None, None)
    dit(v == d_.values, "un second passage ne change rien")
for c, _n in E.SUR[E.TOURNEE] + E.SUR[E.MOULURE]:
    d = ouvrir(c)
    dit(abs(d.values["hauteur"] - T.piece(T.modele(c)).hauteur) < 1e-6 and d.values["modele"] == c and "fenêtre :" not in d.sortie.getvalue() and "aperçu :" not in d.sortie.getvalue()
        and "habillage" not in d.sortie.getvalue(), "%s : %s" % (c, d.sortie.getvalue()[-300:]))
    p = FE.Graphics()
    A(d)._paint(None, type("E", (), {"Graphics": p})())

if "--page" in sys.argv:
    P = [(ouvrir("poire"), "Pièce tournée"), (ouvrir("m_corniche"), "Moulure")]
    d = ouvrir("poire")
    faire(d, d._ouvrir, 1)
    P.append((d, "Pièce"))
    d = ouvrir("chapelet")
    faire(d, d._ouvrir, 2)
    P.append((d, "Bloc"))
    with io.open(sys.argv[sys.argv.index("--page") + 1], "w", encoding="utf-8") as h:
        h.write(FE.page(P))
# hauteur et section données ensemble (pose par script) : les deux sont tenues ; un arrondi de la fenêtre n'est pas une demande
for c, _n in E.MODELES:
    if c == E.COURBE:
        continue
    v = E.accorder({"modele": c, "usage": E.usage_de(c)}, "modele")
    k = "saillie" if E.usage_de(c) == E.MOULURE else "section"
    haut = dict(v, hauteur=1.3 * v["hauteur"])
    seule = E.accorder(haut, "hauteur")
    a = E.accorder(dict(haut, section=round(v["section"], 3), saillie=round(v["saillie"], 3)), "hauteur")
    dit(abs(a["section"] - seule["section"]) < 1e-9, c + " : section arrondie prise pour une demande")
    b = E.accorder(dict(haut, **{k: 1.5 * v[k]}), "hauteur")
    dit(abs(b[k] - 1.5 * v[k]) < 1e-6 and abs(b["hauteur"] - 1.3 * v["hauteur"]) < 2e-3, c + " : hauteur et section demandées ensemble")
print("%d contrôles, %d faute(s)" % (faits[0], len(fautes)))
sys.exit(1 if fautes else 0)
