# -*- coding: utf-8 -*-
"""« Réglages avancés » des fenêtres d'options, sans Rhino : le groupe repliable n'existe que sous de vrais réglages de base,
il est déplié à l'ouverture, aucun réglage ne se perd, et aucun état replié n'est retenu d'une fenêtre à l'autre.
La vraie méthode OptionsDialog._section est appelée pour chaque onglet de chaque outil ; seuls les contrôles Eto sont factices.
Lancer : python3 -B tools/test_reglages.py [-v : liste des onglets]"""
import io
import os
import re
import sys
import types

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vignettes as TV

cat, liste = TV.entrees()
import gdl_core as core


def commande():
    """rhino/gdl.py sans son lancement : le vrai aiguillage choix du sélecteur -> fiche."""
    m = types.ModuleType("commande")
    m.__file__ = os.path.join(TV.RHINO, "gdl.py")
    with io.open(m.__file__, encoding="utf-8") as f:
        source = f.read().rstrip()
    assert source.endswith("\nmain()"), "rhino/gdl.py ne finit plus par main()"
    exec(compile(source[:-len("main()")], m.__file__, "exec"), m.__dict__)
    return m


def fiches():
    """[(outil, objet, fiche)] de toutes les fenêtres d'options, y compris celles d'objets qu'on ne pose plus."""
    G = commande()
    import gdl_corniches
    import gdl_dispositions
    import gdl_mur_rideau as MR
    MR.R._blocs_du_modele = lambda doc: []
    core.unit_factor, core.unit_label = lambda doc: 1.0, lambda doc: "m"
    r = [(e["choix"].split(":")[0], e["choix"], G._spec_du_choix(e["choix"])) for e in liste]
    vides = dict((c, []) for c in ("Panneau", "Cadre", "Porte", "Fenêtre"))
    for n, (o, c, s) in enumerate(r):
        if "tabs" not in s:         # mur-rideau : sa fenêtre est fabriquée à la pose
            assert o == "MUR-RIDEAU", "%s : fenêtre d'options introuvable" % c
            r[n] = (o, c, MR.options_spec(vides, preset=c.split(":")[1]))
    r += [("DISPOSITIONS", t, gdl_dispositions.spec(t)) for t in gdl_dispositions.TYPES]
    r += [("CORNICHES", c, gdl_corniches.spec(c)) for c in gdl_corniches.CATALOGUE]
    return r + [("AUTRES", k, G.spec_of(m)) for k, m in G.REGISTRE.items()]


class Expander(object):
    Expanded = None


class Rangs(object):
    """Tient lieu de DynamicLayout : retient les réglages montrés et les groupes repliables ajoutés."""
    def __init__(self, params):
        self.params, self.replis = params, []

    def AddRow(self, x):
        self.replis.append(x)

    def Add(self, x):
        pass


core.ef.Expander = Expander
dlg = core.OptionsDialog.__new__(core.OptionsDialog)
dlg._rangs = Rangs
fautes, onglets, vus = [], 0, {}


def controle(ok, quoi):
    if not ok:
        fautes.append(quoi)


for outil, objet, s in fiches():
    for titre, params in [("(en-tête)", s["general"])] + list(s["tabs"]):
        onglets += 1
        ou = "%s, onglet %s" % (objet, titre)
        t = dlg._section(params)
        montres = [p for p in t.params if p.kind != "title"]
        controle(len(t.replis) <= 1, "%s : %d groupes repliables" % (ou, len(t.replis)))
        caches = []
        for ex in t.replis:
            caches = ex.Content.params
            controle(ex.Expanded is True, "%s : « Réglages avancés » replié à l'ouverture" % ou)
            controle(montres, "%s : « Réglages avancés » sans réglage de base au-dessus" % ou)
            controle(caches, "%s : groupe repliable vide" % ou)
        controle(sorted(map(id, t.params + caches)) == sorted(map(id, params)), "%s : réglage perdu ou montré deux fois" % ou)
        if not t.replis:            # à plat : dans l'ordre déclaré, et sans la marque « avancé » (curiosity.py la montre aussi)
            controle([p.name for p in t.params] == [p.name for p in params], "%s : ordre changé" % ou)
            controle(not any(p.avance for p in params), "%s : tout y est marqué avancé, retirer la marque" % ou)
        vus.setdefault((outil, titre), set()).add((len(montres), len(caches)))

# la règle elle-même, pour un outil à venir
P, A = core.P, core.avance
a, b, c = A(P("a", "a", "int", 0)), P("t", "t", "title"), P("c", "c", "int", 0)
controle(core.groupes([b, a]) == ([b, a], []), "un titre seul ne fait pas un réglage de base")
controle(core.groupes([a, c]) == ([c], [a]), "base et avancé : deux groupes")
controle(core.groupes([]) == ([], []), "onglet vide")

# aucune autre fenêtre ne fabrique son propre repli ; aucun état n'est écouté ni retenu
for f in sorted(os.listdir(TV.RHINO)):
    if not f.endswith(".py"):
        continue
    with io.open(os.path.join(TV.RHINO, f), encoding="utf-8") as h:
        source = h.read()
    if f != "gdl_modulation_fenetre.py":     # onglet Modulation : caché (MODULATION_VISIBLE)
        controle(source.count("Expander(") == (1 if f == "gdl_core.py" else 0), "%s : groupe repliable hors de gdl_core" % f)
    controle(not re.search(r"ExpandedChanged", source), "%s : état du repli écouté" % f)
import gdl_modulation_fenetre
controle(os.environ.get("CURIOSITY_MODULATION") or not gdl_modulation_fenetre.MODULATION_VISIBLE, "onglet Modulation visible : ses replis sont fermés")

if "-v" in sys.argv:
    for avec in (True, False):
        print("\n%s" % ("Base + « Réglages avancés » dépliés" if avec else "Tout à plat, sans titre ni flèche"))
        for (o, t), n in vus.items():
            if any(x[1] for x in n) == avec and any(sum(x) for x in n):
                print("  %-13s %-36s %s" % (o, t, ", ".join("%d + %d" % x if x[1] else "%d" % x[0] for x in sorted(n))))
print("Réglages : %d onglets, %d avec un groupe repliable, %d faute(s)." % (
    onglets, sum(1 for n in vus.values() if any(x[1] for x in n)), len(fautes)))
for f in fautes[:40]:
    print("  " + f)
sys.exit(1 if fautes else 0)
