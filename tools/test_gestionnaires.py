# -*- coding: utf-8 -*-
"""Aucun gestionnaire d'événement de rhino/ ne doit laisser sortir une exception (sur Mac, elle ferme Rhino).
Tout « contrôle.Evenement += f » doit s'écrire « contrôle.Evenement += protege(f) » (gdl_garde ; ou son ancien nom
_sans_plantage). Lancer : python3 -B tools/test_gestionnaires.py [dossier ou fichiers]"""
import ast
import glob
import os
import sys
import gc
import weakref

PROTECTIONS = ("protege", "_sans_plantage")
# gestionnaires qui se protègent eux-mêmes : (fichier, fonction locale), à relire si on en ajoute
EXCEPTIONS = {("gdl_menuiserie.py", "g"),
              ("gdl_apercu.py", "f")}      # déjà passé par protege dans configurer(), gardé tel quel pour pouvoir le débrancher


def _nom(n):
    return n.attr if isinstance(n, ast.Attribute) else getattr(n, "id", "")


def controler(source, fichier="<essai>"):
    """[(ligne, texte)] des gestionnaires non protégés."""
    arbre = ast.parse(source)
    lignes = source.split("\n")
    fautes = []
    for n in ast.walk(arbre):
        if isinstance(n, ast.ClassDef):       # surcharge d'un OnClick, OnPaint… : même danger
            for f in n.body:
                if isinstance(f, ast.FunctionDef) and len(f.name) > 2 and f.name[:2] == "On" and f.name[2].isupper():
                    if not any(_nom(getattr(d, "func", d)) in PROTECTIONS for d in f.decorator_list):
                        fautes.append((f.lineno, lignes[f.lineno - 1].strip()))
        if isinstance(n, ast.Call) and _nom(n.func).startswith("add_"):   # forme longue des événements .NET
            if not (n.args and isinstance(n.args[0], ast.Call) and _nom(n.args[0].func) in PROTECTIONS):
                fautes.append((n.lineno, lignes[n.lineno - 1].strip()))
        if not (isinstance(n, ast.AugAssign) and isinstance(n.op, ast.Add) and isinstance(n.target, ast.Attribute)):
            continue
        v = n.value
        if not n.target.attr[:1].isupper() or isinstance(v, (ast.Constant, ast.BinOp, ast.JoinedStr, ast.List, ast.Tuple)):
            continue                           # un nom .NET (majuscule) auquel on ajoute autre chose qu'une valeur
        if isinstance(v, ast.Call) and _nom(v.func) in PROTECTIONS:
            continue
        if isinstance(v, ast.Name) and (os.path.basename(fichier), v.id) in EXCEPTIONS:
            continue
        fautes.append((n.lineno, lignes[n.lineno - 1].strip()))
    return fautes


def _essais():
    """Le contrôle voit bien ce qu'il doit voir."""
    for mauvais in ("b.Click += self._ok", "b.Click += lambda s, e: x()", "t.Elapsed += h", "b.add_Click(h)",
                    "class A(D):\n    def OnPaint(self, e):\n        pass"):
        assert controler(mauvais), mauvais
    for bon in ("b.Click += protege(self._ok)", "b.Click += F._sans_plantage(h, True)", "b.Width += 3", "n += f(x)"):
        assert not controler(bon), bon


def _protection():
    """protege() rattrape vraiment, journalise, et ne lève rien elle-même."""
    import tempfile
    sys.path.insert(0, os.path.join(RACINE, "rhino"))
    sys.dont_write_bytecode = True
    import gdl_garde
    f = os.path.join(tempfile.mkdtemp(), "erreurs.log")
    gdl_garde.journal = lambda: f
    sortie, sys.stdout = sys.stdout, open(os.devnull, "w")
    try:
        assert gdl_garde.protege(lambda a: a + 1)(2) == 3
        assert gdl_garde.protege(lambda s, e: s())(1, 2) is None

        class Fenetre(object):          # fermée : ses gestionnaires ne la tiennent plus, ceux de la fenêtre d'avant marchent
            Children = ()
        exterieure, avant = gdl_garde.marque(), gdl_garde.protege(lambda: 1)
        repere, d = gdl_garde.marque(), Fenetre()
        d.g, vue = gdl_garde.protege(lambda: d), weakref.ref(d)  # noqa: F821 (d effacé plus bas, exprès)
        g = d.g
        assert g() is d and hash(g) != hash(avant)
        gdl_garde.liberer(repere, d)
        assert g() is None and avant() == 1 and hash(gdl_garde.protege(len)) == hash(avant)
        del d
        gc.collect()
        assert vue() is None
        gdl_garde.liberer(exterieure)
    finally:
        sys.stdout.close()
        sys.stdout = sortie
    assert "TypeError" in open(f, encoding="utf-8").read()


RACINE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if __name__ == "__main__":
    _essais()
    _protection()
    cibles = sys.argv[1:] or [os.path.join(RACINE, "rhino")]
    fichiers = [f for c in cibles for f in (sorted(glob.glob(os.path.join(c, "*.py"))) if os.path.isdir(c) else [c])]
    fautes = []
    for f in fichiers:
        with open(f, encoding="utf-8") as s:
            fautes += [(os.path.basename(f),) + x for x in controler(s.read(), f)]
    for f in fautes:
        print("%s:%d  %s" % f)
    if fautes:
        sys.exit("%d gestionnaire(s) d'événement non protégé(s) : écrire « += protege(f) » (gdl_garde)." % len(fautes))
    print("Gestionnaires d'événement : tous protégés (%d fichiers)." % len(fichiers))
