# -*- coding: utf-8 -*-
"""Le modèle d'objet (modeles/objet) marche encore, le contrôle voit les fautes qu'il annonce, et le tutoriel dit vrai.

    python3 -B tools/test_modele_objet.py

Sans Rhino, l'étape RhinoCommon du contrôle est sautée et le dit. Une dizaine de secondes."""
from __future__ import print_function
import glob
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(ICI, ".."))
MODELE = os.path.join(RACINE, "modeles", "objet")
TUTORIEL = os.path.join(RACINE, "docs", "creer-un-objet.md")
sys.path.insert(0, ICI)
import controle_objet

# (fichier, texte d'origine, texte fautif, ce que le contrôle doit dire)
PIEGES = [
    ("banc_plan.py", "# D'après le modèle d'objet Curiosity de Bouchaud Architectes", "# Mon objet", "absente de l'en-tête"),
    ("gdl_banc.py", '"source": "D\'après le modèle d\'objet Curiosity de Bouchaud Architectes"', '"source": "Dessin original"', "absente de meta"),
    ("gdl_banc.py", 'nom) for nom, f in plan.banc(', 'f"{nom}") for nom, f in plan.banc(', "f-string"),
    ("gdl_banc.py", '"length", 0.45, 0.35, 0.55', '"length", 45, 0.35, 0.55', "hors de ses bornes"),
    ("gdl_banc.py", '"Extérieur"', '"Jardin"', "catégorie"),
    ("gdl_banc.py", '"length", 0.40,', '"longueur", 0.40,', "inconnue"),
    ("gdl_banc.py", '"id": PREFIX + cle', '"id": ID', "attendu"),
    ("gdl_banc.py", 'ID = "BANC"', 'ID = "BANQUETTE"', "déjà celui de"),
    ("banc_plan.py", "[[a, d, c, b], [e, f, g, h],", "[[a, d, c, b],", "maillage ouvert"),
    ("banc_plan.py", "def pave(x0, x1,", "def pave(x1, x0,", "à l'envers"),
    ("banc_plan.py", "    dessous = hauteur - EPAISSEUR", "    longueur, profondeur, hauteur = 100 * longueur, 100 * profondeur, 100 * hauteur\n    dessous = hauteur - EPAISSEUR", "hors d'échelle"),
    ("banc_plan.py", "import division, ", "import ", "vaut 0 sous IronPython"),
    ("banc_plan.py", "LATTE = 0.07", "import Rhino\nLATTE = 0.07", "n'importe pas Rhino"),
    ("gdl_claire_voie.py", '    v, t = dict(v), v.get("trace")\n', '    v, t = dict(v, hauteur=1.0), v.get("trace")\n', "sans qu'on y touche"),
]


def lire(*p):
    with io.open(os.path.join(RACINE, *p), encoding="utf-8") as f:
        return f.read()


def pieges():
    out = []
    for fichier, avant, apres, attendu in PIEGES:
        d = os.path.join(tempfile.mkdtemp(), "objet")
        shutil.copytree(MODELE, d, ignore=shutil.ignore_patterns("__pycache__"))
        try:
            f = os.path.join(d, fichier)
            with io.open(f, encoding="utf-8") as s:
                t = s.read()
            if t.count(avant) != 1:
                out.append("piège à revoir, texte introuvable dans %s : %s" % (fichier, avant))
                continue
            with io.open(f, "w", encoding="utf-8") as s:
                s.write(t.replace(avant, apres))
            dit = []
            controle_objet.controler(d, dire=dit.append)
            if not any("FAUTE" in l and attendu in l for l in dit):
                out.append("le contrôle ne voit pas « %s » (%s) : %s" % (attendu, fichier, " | ".join(dit)))
        finally:
            shutil.rmtree(os.path.dirname(d))
    return out


def a_part():
    """Le modèle reste hors du plugin publié."""
    out, noms = [], [os.path.basename(f)[:-3] for f in glob.glob(os.path.join(MODELE, "gdl_*.py"))]
    for n in noms:
        if os.path.exists(os.path.join(RACINE, "rhino", n + ".py")) or n in lire("rhino", "gdl.py"):
            out.append("%s est dans le plugin : le modèle ne doit pas paraître dans le sélecteur" % n)
    if "modeles" in lire("tools", "paquet.sh"):
        out.append("tools/paquet.sh met le modèle dans le paquet")
    return out


def tutoriel():
    """Ce que cite docs/creer-un-objet.md existe dans le code."""
    out, t = [], lire("docs", "creer-un-objet.md")
    for p in sorted(set(re.findall(r"(?:modeles|rhino|tools|docs)/[\w./-]+\.(?:py|md|sh)", t))):
        if not os.path.exists(os.path.join(RACINE, p)) and "etagere" not in p:
            out.append("fichier cité mais absent : " + p)
    for p in re.findall(r"\]\(([^)#:]+)\)", t):
        if not os.path.exists(os.path.normpath(os.path.join(RACINE, "docs", p))):
            out.append("lien mort : " + p)
    for e in re.findall(r"for t in ([^;]+);", t)[0].split():
        if not os.path.exists(os.path.join(ICI, e + ".py")):
            out.append("essai cité mais absent : " + e)
    core, partie = lire("rhino", "gdl_core.py"), t[t.index("### Les réglages"):t.index("### Les clés")]
    sortes = set(re.findall(r"^\| `(\w+)`", partie, re.M))
    if sortes != set(controle_objet.SORTES):
        out.append("sortes de réglages : le tutoriel dit %s, le contrôle %s" % (sorted(sortes), sorted(controle_objet.SORTES)))
    dites = set(re.findall(r"kind == \"(\w+)\"", core)) | set(w for g in re.findall(r"kind in \(([^)]*)\)", core) for w in re.findall(r"\"(\w+)\"", g))
    dites.discard("guide")              # une sorte de pièce, pas de réglage
    if dites - sortes:
        out.append("gdl_core connaît une sorte de réglage que le tutoriel ignore : %s" % ", ".join(sorted(dites - sortes)))
    partie = t[t.index("### Les clés"):t.index("### Des formes")]
    code = core + lire("rhino", "gdl.py") + lire("rhino", "gdl_type.py")
    for c in [c for l in re.findall(r"^\| (`.+?) \|", partie, re.M) for c in re.findall(r"`(\w+)`", l)]:
        if not re.search(r"\[\"%s\"\]|get\(\"%s\"|\"%s\" in" % (c, c, c), code):
            out.append("clé de fiche citée, jamais lue par le moteur : " + c)
    import importlib
    cat = importlib.import_module("gdl_catalogue")
    ligne = re.search(r"`CATEGORIE` est l'une de : (.+)\.", t).group(1)
    vraies = [c for _t, cs in cat.RANGEMENT for c in cs if c != cat.SELECTION]
    if ligne.split(" ; ") != vraies:
        out.append("catégories : le tutoriel dit « %s », le catalogue « %s »" % (ligne, " ; ".join(vraies)))
    for f, reperes in (("gdl.py", ("def _spec_du_choix", "def _familles", "for gen in (", "if nom == gdl_menuiserie.ID", "import gdl_type\n",
                                   "if choix.startswith(gdl_mur_rideau.PREFIX)")),
                       ("gdl_type.py", ("OUTILS = {", "sur_courbe = o in (", "def _origine(", "def essai(", "if nature != COURBE")),
                       ("gdl_propositions.py", ("REGLES = [",)),
                       ("gdl_catalogue.py", ("OUTILS = {", "POINT", "COURBE")),
                       ("curiosity.py", ("OUTILS = {", "ORDRE = (", "def _outil_de(", "GDL_Fauteuil2", "def _poser_point(", "def _poser_courbe(")),
                       ("../tools/rhino_vignettes.py", ("def scene(", "def importer_familles(", "noms = ("))):
        out += ["repère de branchement disparu de rhino/%s : %s (étape 7 du tutoriel)" % (f, r.strip()) for r in reperes if r not in lire("rhino", f)]
    return out


def main():
    fautes = []
    r = subprocess.call([sys.executable, "-B", os.path.join(MODELE, "essai.py")])
    fautes += ["modeles/objet/essai.py échoue"] if r else []
    fautes += ["le modèle a %d faute(s)" % n for n in [controle_objet.controler(MODELE)] if n]
    p = pieges()
    print("Pièges : %d posés, %d manqués par le contrôle" % (len(PIEGES), len(p)))
    fautes += p + a_part() + tutoriel()
    for f in fautes:
        print("FAUTE  " + f)
    print("Modèle d'objet et tutoriel : %d faute(s)" % len(fautes))
    return 1 if fautes else 0


if __name__ == "__main__":
    sys.exit(main())
